"""The way in for tags from outside (`clio-tag-batch-v1`): a model that saw the picture, or a person.

Clio does not call a model. It only takes the answer.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from src.common.errors import Finding, error, warning
from src.common.fields import Fields
from src.common.json_io import read_json
from src.depot.item import BY_HUMAN, BY_VLM, Item, TagMark
from src.depot.store import Depot
from src.metadata.vocabulary import Vocabulary

SCHEMA = "clio-tag-batch-v1"


@dataclass(frozen=True)
class TagBatch:
    by: str
    tags: dict[str, tuple[str, ...]]  # item id -> tags


def load_tag_batch(path: Path) -> TagBatch:
    where = path.name
    fields = Fields(read_json(path, where), where)
    fields.schema(SCHEMA)
    fields.only(["schema", "by", "items"])
    by = fields.string("by")
    if by not in (BY_VLM, BY_HUMAN):
        raise fields.fail("by", f"must be {BY_VLM} or {BY_HUMAN}")
    tags: dict[str, tuple[str, ...]] = {}
    for entry in fields.objects("items"):
        entry.only(["id", "tags"])
        item_id = entry.string("id")
        if item_id in tags:
            raise entry.fail("id", f"'{item_id}' is listed twice")
        tags[item_id] = entry.strings("tags")
    return TagBatch(by, tags)


def apply_tag_batch(
    depot: Depot, batch: TagBatch, vocabulary: Vocabulary
) -> tuple[Depot, list[Finding]]:
    """Each listed item gets these tags in place of the ones the same tagger gave it before."""
    findings: list[Finding] = []
    changed: list[Item] = []
    for item_id, texts in batch.tags.items():
        item = depot.get(item_id)
        if item is None:
            findings.append(error("tag-no-item", item_id, "is not in the depot"))
            continue
        known, unknown = vocabulary.split_known(texts)
        for text in unknown:
            findings.append(
                warning("tag-unknown", item_id, f"'{text}' is not in the vocabulary, left out")
            )
        others = [mark for mark in item.tags if mark.by != batch.by]
        marks = {*others, *(TagMark(tag, batch.by) for tag in known)}
        changed.append(replace(item, tags=tuple(sorted(marks))))
    return depot.with_items(changed), findings
