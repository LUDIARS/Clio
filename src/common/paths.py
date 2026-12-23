"""Paths that stay inside a folder. Nothing outside it is ever opened."""

from __future__ import annotations

from pathlib import Path

from src.common.errors import ClioError

MAX_PATH_BYTES = 512


def is_contained_relative_path(path: str) -> bool:
    """The same rule as the reader of the lock file in Ergo (`is_contained_relative_path`)."""
    if not path or len(path.encode("utf-8", "surrogatepass")) > MAX_PATH_BYTES:
        return False
    for part in path.split("/"):  # a leading or trailing '/' gives an empty part
        if part in ("", ".", ".."):
            return False
        if any(c in "\\:" or ord(c) < 0x20 for c in part):
            return False
    return True


class Root:
    """A folder, and the only way to turn a relative path into a file below it."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder.resolve()

    def resolve(self, relative: str, where: str) -> Path:
        """The real path, after following links. The file does not have to exist."""
        if not is_contained_relative_path(relative):
            raise ClioError(where, f"'{relative}' is not a path inside the folder")
        try:
            full = (self.folder / relative).resolve()
        except (OSError, RuntimeError):  # a link that points at itself
            raise ClioError(where, f"'{relative}' cannot be resolved") from None
        if not full.is_relative_to(self.folder):
            raise ClioError(where, f"'{relative}' resolves outside the folder")
        return full

    def relative(self, path: Path) -> str:
        """The path as it is written in files. `path` must be below the folder, links unfollowed."""
        return path.relative_to(self.folder).as_posix()
