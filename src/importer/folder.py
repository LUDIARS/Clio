"""Source type `folder`: the files of an asset folder."""

from __future__ import annotations

from pathlib import PurePosixPath

from src.common.errors import ClioError, error, warning
from src.importer.base import Collected, Draft, importer
from src.importer.file_walk import FoundFile, file_hash, source_folder, walk_files
from src.importer.kind_rules import KindRules, read_kind_rules
from src.importer.note import SUFFIX, read_note
from src.importer.wav_info import read_wav_info
from src.depot.item import Ref
from src.project.project import Project, Source


def _draft(file: FoundFile, rules: KindRules, project: Project) -> Draft | None:
    path = PurePosixPath(file.relative)
    note = read_note(project.assets, file.relative, project.kinds)
    name = note.name or path.stem
    kind = note.kind or rules.kind_of({"path": file.relative, "name": name})
    if kind is None:
        return None
    attributes = {}
    if path.suffix.lower() == ".wav":
        info = read_wav_info(file.path, file.relative)
        attributes = {"seconds": info.seconds, "loop": info.loop}
    return Draft(
        key=file.relative,
        kind=kind,
        name=name,
        ref=Ref(file=file.relative),
        hash=file_hash(file.path),
        attributes={**attributes, **note.attributes},
        tags=note.tags,
        license=note.license,
    )


@importer("folder")
def collect(source: Source, project: Project) -> Collected:
    source.only("include", "exclude", "kind", "kinds")
    rules = read_kind_rules(source, project.kinds, keys=("path", "name"))
    files, findings = walk_files(
        source_folder(source, project),
        project.assets,
        include=source.fields.strings("include", ("*",)),
        exclude=(*source.fields.strings("exclude", ()), "*" + SUFFIX),
    )
    out = Collected(findings=findings)
    for file in files:
        try:
            draft = _draft(file, rules, project)
        except ClioError as problem:
            out.findings.append(error("asset-unreadable", problem.where, problem.message))
            continue
        if draft is None:
            out.findings.append(warning("kind-unknown", file.relative, "no rule gives its kind, left out"))
        else:
            out.drafts.append(draft)
    return out
