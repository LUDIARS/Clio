"""Reading a Sonus project: one JSON object per file (Sonus `spec/interface/project-format.md`).

Only what Clio needs is looked at. Checking the whole project is the job of `sonus-build`.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.common.errors import ClioError, Finding, error
from src.common.fields import Fields
from src.common.json_io import read_json
from src.common.paths import Root
from src.importer.file_walk import walk_files

# A ducking may have no name, and nothing here refers to one.
_NAMELESS_TYPES = ("ducking",)


@dataclass(frozen=True)
class SonusObject:
    type: str
    name: str
    guid: str
    file: str
    fields: Fields


def _guid(text: str) -> str:
    return text.strip("{}").lower()


class SonusObjects:
    def __init__(self) -> None:
        self._by_type: dict[str, list[SonusObject]] = {}
        self._by_key: dict[tuple[str, str], SonusObject] = {}

    def add(self, item: SonusObject) -> None:
        for key in ((item.type, item.guid), (item.type, item.name)):
            other = self._by_key.get(key)
            if other is not None:
                raise ClioError(item.file, f"the same {item.type} name or guid as {other.file}")
        self._by_key[(item.type, item.guid)] = item
        self._by_key[(item.type, item.name)] = item
        self._by_type.setdefault(item.type, []).append(item)

    def of_type(self, object_type: str) -> list[SonusObject]:
        return self._by_type.get(object_type, [])

    def find(self, object_type: str, reference: str, where: str) -> SonusObject:
        """A reference is a GUID or a name of the wanted type."""
        found = self._by_key.get((object_type, reference)) or self._by_key.get(
            (object_type, _guid(reference))
        )
        if found is None:
            raise ClioError(where, f"unknown {object_type} '{reference}'")
        return found


def read_objects(root: Root, exclude: tuple[str, ...]) -> tuple[SonusObjects, list[Finding]]:
    files, findings = walk_files(root.folder, root, include=("*.json",), exclude=exclude)
    objects = SonusObjects()
    projects = 0
    for file in files:
        try:
            fields = Fields(read_json(file.path, file.relative), file.relative)
            object_type = fields.string("type")
            projects += object_type == "project"
            if object_type in _NAMELESS_TYPES:
                continue
            objects.add(
                SonusObject(
                    type=object_type,
                    name=fields.string("name"),
                    guid=_guid(fields.string("guid")),
                    file=file.relative,
                    fields=fields,
                )
            )
        except ClioError as problem:
            findings.append(error("sonus-object", problem.where, problem.message))
    if projects > 1:
        findings.append(error("sonus-object", root.folder.name, "holds more than one project object"))
    return objects, findings
