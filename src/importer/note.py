"""The note beside a file (`<file>.clio.json`): what the file itself cannot say."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.common.fields import Fields
from src.common.json_io import read_json
from src.common.paths import Root
from src.project.kinds import Kinds

SCHEMA = "clio-asset-note-v1"
SUFFIX = ".clio.json"


@dataclass(frozen=True)
class Note:
    name: str | None = None
    kind: str | None = None
    license: str | None = None
    tags: tuple[str, ...] = ()
    attributes: dict[str, Any] = field(default_factory=dict)


def read_note(root: Root, file: str, kinds: Kinds) -> Note:
    """The note of a file below `root`, or an empty one when there is none."""
    where = file + SUFFIX
    path = root.resolve(where, where)
    if not path.exists():
        return Note()
    fields = Fields(read_json(path, where), where)
    fields.schema(SCHEMA)
    fields.only(
        ["schema", "name", "kind", "license", "tags", "description", "loop", "seconds"]
    )
    kind = fields.string("kind", None)
    if kind is not None:
        kinds.require(kind, where)
    known = {
        "description": fields.string("description", None),
        "loop": fields.boolean("loop", None),
        "seconds": fields.number("seconds", None),
    }
    return Note(
        name=fields.string("name", None),
        kind=kind,
        license=fields.string("license", None),
        tags=fields.strings("tags", ()),
        attributes={key: value for key, value in known.items() if value is not None},
    )
