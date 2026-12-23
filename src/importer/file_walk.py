"""Listing the files of a source, never leaving the folder they must stay in."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

from src.common.errors import ClioError, Finding, error
from src.common.paths import Root
from src.project.project import Project, Source

_BLOCK = 1024 * 1024


@dataclass(frozen=True)
class FoundFile:
    relative: str  # from the root it was listed under
    path: Path  # after following links


def source_folder(source: Source, project: Project) -> Path:
    folder = project.root.resolve(source.path, f"source '{source.id}': path")
    if not folder.is_dir():
        raise ClioError(f"source '{source.id}'", f"'{source.path}' is not a folder")
    return folder


def walk_files(
    folder: Path, root: Root, include: tuple[str, ...], exclude: tuple[str, ...]
) -> tuple[list[FoundFile], list[Finding]]:
    """The files below `folder`, by path. Patterns look at the path from `folder`.

    Hidden files and folders are left out, and folders reached by a link are not entered. A file
    that is a link out of `root` is not read: it is a finding.
    """
    if not folder.is_relative_to(root.folder):
        raise ClioError(folder.name, "the folder is outside the asset folder")
    found: list[FoundFile] = []
    findings: list[Finding] = []
    for parent, folders, files in os.walk(folder):
        folders[:] = [name for name in folders if not name.startswith(".")]
        for name in files:
            path = Path(parent) / name
            inner = path.relative_to(folder).as_posix()
            if name.startswith(".") or not any(fnmatchcase(inner, p) for p in include):
                continue
            if any(fnmatchcase(inner, p) for p in exclude):
                continue
            relative = root.relative(path)
            try:
                found.append(FoundFile(relative, root.resolve(relative, relative)))
            except ClioError as problem:
                findings.append(error("path-outside", relative, problem.message))
    found.sort(key=lambda f: f.relative)
    findings.sort(key=lambda f: f.where)
    return found, findings


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as data:
            while block := data.read(_BLOCK):
                digest.update(block)
    except OSError as problem:
        raise ClioError(path.name, f"cannot be read: {problem.strerror or problem}") from None
    return "sha256:" + digest.hexdigest()
