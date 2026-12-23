"""Is the depot still true: the files it names, the tags it uses, the sources it came from."""

from __future__ import annotations

from src.common.errors import Finding, error, warning
from src.depot.item import Item
from src.depot.store import Depot
from src.importer.file_walk import file_hash
from src.metadata.vocabulary import Vocabulary
from src.project.project import Project
from src.resolver.engine import SOURCE_PRODUCED


def _check_file(item: Item, project: Project) -> list[Finding]:
    if item.ref.file is None or not item.available:
        return []
    path = project.assets.resolve(item.ref.file, item.id)
    if not path.is_file():
        return [error("file-missing", item.id, f"'{item.ref.file}' does not exist (import again)")]
    if file_hash(path) != item.hash:
        return [error("file-changed", item.id, f"'{item.ref.file}' has changed (import again)")]
    return []


def check_depot(project: Project, depot: Depot, vocabulary: Vocabulary) -> list[Finding]:
    out: list[Finding] = []
    sources = {source.id for source in project.sources} | {SOURCE_PRODUCED}
    owners: dict[tuple[str, str | None, str | None], str] = {}
    for item in depot:
        out.extend(_check_file(item, project))
        for tag in sorted(item.tag_names() - set(vocabulary.tags)):
            out.append(warning("tag-unknown", item.id, f"'{tag}' is not in the vocabulary, gives no points"))
        if item.source not in sources:
            out.append(warning("source-unknown", item.id, f"the project has no source '{item.source}'"))
        if not item.available:
            continue
        key = (item.kind, item.ref.file, item.ref.name)
        if key in owners:
            out.append(warning("item-twice", item.id, f"is the same thing as '{owners[key]}', so they will tie"))
        owners.setdefault(key, item.id)
    return out
