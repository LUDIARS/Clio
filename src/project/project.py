"""The project file (`clio-project-v1`): where everything is, and the choices of one game."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from src.common.errors import ClioError
from src.common.fields import Fields
from src.common.json_io import read_json
from src.common.paths import Root
from src.project.kinds import Kinds, default_kinds

SCHEMA = "clio-project-v1"
DEFAULT_THRESHOLD = 20  # two wanted tags: with one, a daytime sound gets into a night scene
UNKNOWN_LICENSE = "unknown"

_MEMBERS = (
    "schema", "assets", "depot", "vocabulary", "requests", "situations", "lock",
    "licenses", "threshold", "sound_tag_rules", "kinds", "sources",
)
_SOURCE_COMMON = ("id", "type", "path", "license")
_SOURCE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


@dataclass(frozen=True)
class Source:
    """One place real things are imported from. `fields` holds what only its importer reads."""

    id: str
    type: str
    path: str
    license: str
    fields: Fields

    def only(self, *more: str) -> None:
        self.fields.only((*_SOURCE_COMMON, *more))


@dataclass(frozen=True)
class Project:
    root: Root
    assets: Root
    depot: Path
    vocabulary: Path
    requests: Path
    situations: Path | None
    lock: Path
    licenses: frozenset[str]
    threshold: float
    sound_tag_rules: Path | None
    kinds: Kinds
    sources: tuple[Source, ...]


def _read_source(fields: Fields) -> Source:
    source_id = fields.string("id")
    if not _SOURCE_ID.fullmatch(source_id):
        raise fields.fail("id", "must be lower case letters, digits and '-'")
    return Source(
        id=source_id,
        type=fields.string("type"),
        path=fields.string("path"),
        license=fields.string("license", UNKNOWN_LICENSE),
        fields=fields,
    )


def load_project(path: Path) -> Project:
    where = path.name
    fields = Fields(read_json(path, where), where)
    fields.schema(SCHEMA)
    fields.only(_MEMBERS)
    root = Root(path.parent)

    def inside(name: str) -> Path:
        return root.resolve(fields.string(name), f"{where}: {name}")

    def inside_or_none(name: str) -> Path | None:
        return inside(name) if fields.has(name) else None

    assets = inside("assets")
    if not assets.is_dir():
        raise fields.fail("assets", "is not a folder")
    licenses = frozenset(fields.strings("licenses"))
    if not licenses or UNKNOWN_LICENSE in licenses:
        raise fields.fail("licenses", f"must name the licenses that may be used, without '{UNKNOWN_LICENSE}'")
    sources = tuple(_read_source(source) for source in fields.objects("sources", []))
    ids = [source.id for source in sources]
    if len(set(ids)) != len(ids):
        raise ClioError(where, "two sources have the same id")
    kinds = default_kinds()
    if fields.has("kinds"):
        kinds = kinds.with_more(fields.object("kinds"))
    return Project(
        root=root,
        assets=Root(assets),
        depot=inside("depot"),
        vocabulary=inside("vocabulary"),
        requests=inside("requests"),
        situations=inside_or_none("situations"),
        lock=inside("lock"),
        licenses=licenses,
        threshold=fields.number("threshold", DEFAULT_THRESHOLD, minimum=1),
        sound_tag_rules=inside_or_none("sound_tag_rules"),
        kinds=kinds,
        sources=sources,
    )
