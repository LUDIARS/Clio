"""Reading and writing JSON files: strict on the way in, the same bytes on the way out."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from src.common.errors import ClioError

MAX_JSON_BYTES = 32 * 1024 * 1024


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"the member '{key}' appears twice")
        out[key] = value
    return out


def _reject_constant(text: str) -> Any:
    raise ValueError(f"{text} is not JSON")


def parse_json(data: bytes, where: str) -> Any:
    try:
        text = data.decode("utf-8-sig")
        value = json.loads(
            text, object_pairs_hook=_reject_duplicates, parse_constant=_reject_constant
        )
        if "\\u" in text:
            # Half of a surrogate pair can be written as an escape, and could never be saved again.
            json.dumps(value, ensure_ascii=False).encode("utf-8")
        return value
    except RecursionError:
        raise ClioError(where, "nested too deeply") from None
    except ValueError as problem:  # bad UTF-8, bad JSON, and the rejections above
        raise ClioError(where, f"not valid JSON: {problem}") from None


def read_json(path: Path, where: str) -> Any:
    try:
        if path.stat().st_size > MAX_JSON_BYTES:
            raise ClioError(where, f"larger than {MAX_JSON_BYTES} bytes")
        data = path.read_bytes()
    except OSError as problem:
        raise ClioError(where, f"cannot be read: {problem.strerror or problem}") from None
    return parse_json(data, where)


def pretty_bytes(value: Any) -> bytes:
    """The bytes of a file: UTF-8, LF, members in the order they were put in."""
    text = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
    return (text + "\n").encode("utf-8")


def content_hash(value: Any) -> str:
    """A hash of the value itself: spaces and the order of members do not change it."""
    text = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_if_changed(path: Path, data: bytes, where: str) -> bool:
    """Replace the file in one step. Returns False when it already held these bytes."""
    try:
        if path.is_file() and path.read_bytes() == data:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        try:
            with os.fdopen(handle, "wb") as out:
                out.write(data)
            # mkstemp makes the file private to its owner; a project file is an ordinary file.
            os.chmod(temporary, path.stat().st_mode & 0o777 if path.exists() else 0o644)
            os.replace(temporary, path)
        except BaseException:
            os.unlink(temporary)
            raise
    except OSError as problem:
        raise ClioError(where, f"cannot be written: {problem.strerror or problem}") from None
    return True
