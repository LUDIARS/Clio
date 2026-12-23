"""Importing the sources of a project into its depot."""

from __future__ import annotations

from src.common.errors import ClioError, Finding, error, warning
from src.depot.item import BY_SOURCE, Item, TagMark
from src.depot.merge import MergeReport, merge_source
from src.depot.store import Depot
from src.importer import folder, look_preset, sonus  # noqa: F401  (each registers its type)
from src.importer.base import Collected, Draft, importer_for
from src.metadata.sound_rules import SoundRule, sound_tags
from src.metadata.vocabulary import Vocabulary
from src.project.project import Project, Source


def _to_item(
    source: Source,
    draft: Draft,
    rules: tuple[SoundRule, ...],
    vocabulary: Vocabulary,
    findings: list[Finding],
) -> Item:
    item_id = f"{source.id}:{draft.key}"
    known, unknown = vocabulary.split_known(draft.tags)
    for text in unknown:
        findings.append(warning("tag-unknown", item_id, f"'{text}' is not in the vocabulary, left out"))
    tags = {*known, *sound_tags(draft.kind, draft.name, draft.attributes, rules, vocabulary)}
    return Item(
        id=item_id,
        kind=draft.kind,
        name=draft.name,
        ref=draft.ref,
        source=source.id,
        license=draft.license or source.license,
        hash=draft.hash,
        tags=tuple(sorted(TagMark(tag, BY_SOURCE) for tag in tags)),
        attributes=draft.attributes,
    )


def _unique(source: Source, collected: Collected) -> list[Draft]:
    seen: dict[str, Draft] = {}
    for draft in collected.drafts:
        if draft.key in seen:
            collected.findings.append(
                error("item-twice", f"{source.id}:{draft.key}", "is given twice, the first is kept")
            )
        else:
            seen[draft.key] = draft
    return list(seen.values())


def import_sources(
    project: Project,
    depot: Depot,
    vocabulary: Vocabulary,
    rules: tuple[SoundRule, ...],
    only: str | None = None,
) -> tuple[Depot, list[MergeReport], list[Finding]]:
    """Import every source, or only the named one. Problems with one asset are findings."""
    sources = [s for s in project.sources if only is None or s.id == only]
    if only is not None and not sources:
        raise ClioError("project", f"there is no source '{only}'")
    reports: list[MergeReport] = []
    findings: list[Finding] = []
    for source in sources:
        collected = importer_for(source)(source, project)
        drafts = _unique(source, collected)
        findings.extend(collected.findings)
        items = [_to_item(source, draft, rules, vocabulary, findings) for draft in drafts]
        depot, report = merge_source(depot, source.id, items)
        reports.append(report)
    return depot, reports, findings
