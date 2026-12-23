"""One real thing in the depot."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.common.errors import ClioError
from src.common.fields import Fields
from src.common.paths import Root
from src.project.kinds import Kinds

BY_SOURCE = "source"
BY_VLM = "vlm"
BY_HUMAN = "human"
TAGGERS = (BY_SOURCE, BY_VLM, BY_HUMAN)

_MEMBERS = (
    "id", "kind", "name", "ref", "tags", "attributes", "source", "license", "hash", "available",
)


@dataclass(frozen=True, order=True)
class TagMark:
    """A tag and who put it there. Each tagger keeps its own marks."""

    tag: str
    by: str


@dataclass(frozen=True)
class Ref:
    """Where the real thing is: a file below the asset folder, or a name inside a project."""

    file: str | None = None
    name: str | None = None

    def to_json(self) -> dict[str, str]:
        return {"file": self.file} if self.file is not None else {"name": self.name or ""}


@dataclass(frozen=True)
class Item:
    id: str
    kind: str
    name: str
    ref: Ref
    source: str
    license: str
    hash: str
    tags: tuple[TagMark, ...] = ()
    # loop, seconds, description, and whatever else the importer knows. An unknown one is absent.
    attributes: dict[str, Any] = field(default_factory=dict)
    available: bool = True

    def tag_names(self) -> frozenset[str]:
        return frozenset(mark.tag for mark in self.tags)

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "kind": self.kind,
            "name": self.name,
            "ref": self.ref.to_json(),
            "tags": [{"tag": mark.tag, "by": mark.by} for mark in sorted(set(self.tags))],
            "attributes": {key: self.attributes[key] for key in sorted(self.attributes)},
            "source": self.source,
            "license": self.license,
            "hash": self.hash,
        }
        if not self.available:
            out["available"] = False
        return out


def _read_ref(fields: Fields, assets: Root) -> Ref:
    fields.only(["file", "name"])
    if fields.has("file") == fields.has("name"):
        raise ClioError(fields.where, "needs either 'file' or 'name'")
    if fields.has("name"):
        return Ref(name=fields.string("name"))
    file = fields.string("file")
    assets.resolve(file, fields.where)
    return Ref(file=file)


def _read_mark(fields: Fields) -> TagMark:
    fields.only(["tag", "by"])
    by = fields.string("by")
    if by not in TAGGERS:
        raise fields.fail("by", f"must be one of {', '.join(TAGGERS)}")
    return TagMark(fields.string("tag"), by)


def _read_attributes(fields: Fields) -> dict[str, Any]:
    fields.boolean("loop", None)
    fields.number("seconds", None)
    fields.string("description", None)
    return dict(fields.raw)


def read_item(fields: Fields, assets: Root, kinds: Kinds) -> Item:
    fields.only(_MEMBERS)
    return Item(
        id=fields.string("id"),
        kind=kinds.require(fields.string("kind"), fields.where),
        name=fields.string("name"),
        ref=_read_ref(fields.object("ref"), assets),
        source=fields.string("source"),
        license=fields.string("license"),
        hash=fields.string("hash"),
        tags=tuple(sorted({_read_mark(mark) for mark in fields.objects("tags", [])})),
        attributes=_read_attributes(fields.object("attributes", {})),
        available=fields.boolean("available", True),
    )
