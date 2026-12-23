"""Source type `look`: presets saved by the look tab of Ergo Studio (`.look`, lines of `name=value`)."""

from __future__ import annotations

from pathlib import PurePosixPath

from src.common.errors import ClioError, error
from src.depot.item import Ref
from src.importer.base import Collected, Draft, importer
from src.importer.file_walk import FoundFile, file_hash, source_folder, walk_files
from src.importer.note import read_note
from src.project.project import Project, Source

KIND = "look.preset"


def _read_keys(file: FoundFile) -> list[str]:
    """The names the preset sets. The values stay in the file."""
    try:
        text = file.path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        raise ClioError(file.relative, "cannot be read as UTF-8 text") from None
    keys = set()
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        name, equals, _ = line.partition("=")
        if not equals or not name.strip():
            raise ClioError(file.relative, f"line {number} is not 'name=value'")
        keys.add(name.strip())
    if not keys:
        raise ClioError(file.relative, "sets nothing")
    return sorted(keys)


def _draft(file: FoundFile, project: Project) -> Draft:
    note = read_note(project.assets, file.relative, project.kinds)
    return Draft(
        key=file.relative,
        kind=note.kind or KIND,
        name=note.name or PurePosixPath(file.relative).stem,
        ref=Ref(file=file.relative),
        hash=file_hash(file.path),
        attributes={"keys": _read_keys(file), **note.attributes},
        tags=note.tags,
        license=note.license,
    )


@importer("look")
def collect(source: Source, project: Project) -> Collected:
    source.only("exclude")
    files, findings = walk_files(
        source_folder(source, project),
        project.assets,
        include=("*.look",),
        exclude=source.fields.strings("exclude", ()),
    )
    out = Collected(findings=findings)
    for file in files:
        try:
            out.drafts.append(_draft(file, project))
        except ClioError as problem:
            out.findings.append(error("asset-unreadable", problem.where, problem.message))
    return out
