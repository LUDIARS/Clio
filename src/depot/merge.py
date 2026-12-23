"""Putting a fresh import of one source over what the depot already holds."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from src.depot.item import BY_SOURCE, BY_VLM, Item
from src.depot.store import Depot


@dataclass
class MergeReport:
    source: str
    added: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    gone: list[str] = field(default_factory=list)
    # Items whose contents changed, so what a model saw is no longer what is there.
    vlm_tags_dropped: list[str] = field(default_factory=list)


def _merge_item(old: Item, fresh: Item, report: MergeReport) -> Item:
    """The import owns everything except the marks other taggers left."""
    kept = [mark for mark in old.tags if mark.by != BY_SOURCE]
    if old.hash != fresh.hash and any(mark.by == BY_VLM for mark in kept):
        kept = [mark for mark in kept if mark.by != BY_VLM]
        report.vlm_tags_dropped.append(fresh.id)
    return replace(fresh, tags=tuple(sorted({*fresh.tags, *kept})))


def merge_source(depot: Depot, source: str, fresh: list[Item]) -> tuple[Depot, MergeReport]:
    report = MergeReport(source)
    changed: list[Item] = []
    seen = set()
    for item in fresh:
        seen.add(item.id)
        old = depot.get(item.id)
        if old is None:
            report.added.append(item.id)
            changed.append(item)
            continue
        merged = _merge_item(old, item, report)
        (report.unchanged if merged == old else report.updated).append(item.id)
        changed.append(merged)
    for old in depot:
        # Not deleted: a person's tags would be lost with it. The acquirer leaves it out.
        if old.source == source and old.id not in seen and old.available:
            report.gone.append(old.id)
            changed.append(replace(old, available=False))
    return depot.with_items(changed), report
