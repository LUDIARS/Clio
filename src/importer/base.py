"""What every importer gives back, and the list of the ones that exist.

To take in another kind of source, write one function and register it:

    @importer("my-type")
    def collect(source: Source, project: Project) -> Collected: ...
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from src.common.errors import ClioError, Finding
from src.depot.item import Ref
from src.project.project import Project, Source


@dataclass(frozen=True)
class Draft:
    """A real thing as its source describes it. Tags are not checked yet."""

    key: str  # unique inside the source, and the same on the next import
    kind: str
    name: str
    ref: Ref
    hash: str
    attributes: dict[str, Any] = field(default_factory=dict)
    tags: tuple[str, ...] = ()
    license: str | None = None  # None: the license of the source


@dataclass
class Collected:
    drafts: list[Draft] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)


Collect = Callable[[Source, Project], Collected]

_IMPORTERS: dict[str, Collect] = {}


def importer(source_type: str) -> Callable[[Collect], Collect]:
    def register(collect: Collect) -> Collect:
        if source_type in _IMPORTERS:
            raise ValueError(f"the source type '{source_type}' is registered twice")
        _IMPORTERS[source_type] = collect
        return collect

    return register


def importer_for(source: Source) -> Collect:
    collect = _IMPORTERS.get(source.type)
    if collect is None:
        known = ", ".join(sorted(_IMPORTERS))
        raise ClioError(f"source '{source.id}'", f"the type '{source.type}' is not one of {known}")
    return collect
