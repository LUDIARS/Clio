"""Typed access to the members of a JSON object, with errors that name the member."""

from __future__ import annotations

import math
from typing import Any, Iterable

from src.common.errors import ClioError

_REQUIRED: Any = object()


class Fields:
    def __init__(self, value: Any, where: str) -> None:
        if not isinstance(value, dict):
            raise ClioError(where, "must be a JSON object")
        self.raw: dict[str, Any] = value
        self.where = where

    def fail(self, name: str, message: str) -> ClioError:
        return ClioError(self.where, f"'{name}' {message}")

    def has(self, name: str) -> bool:
        return name in self.raw

    def unknown(self, known: Iterable[str]) -> list[str]:
        return sorted(set(self.raw) - set(known))

    def only(self, known: Iterable[str]) -> None:
        """Refuse members nobody reads: a misspelt one would silently do nothing."""
        extra = self.unknown(known)
        if extra:
            raise self.fail(extra[0], "is not a known member")

    def schema(self, expected: str) -> None:
        found = self.raw.get("schema")
        if found != expected:
            raise ClioError(self.where, f"schema is {found!r}, expected '{expected}'")

    def _get(self, name: str, default: Any) -> Any:
        if name in self.raw:
            return self.raw[name]
        if default is _REQUIRED:
            raise self.fail(name, "is missing")
        return default

    def string(self, name: str, default: Any = _REQUIRED) -> Any:
        value = self._get(name, default)
        if name in self.raw and (not isinstance(value, str) or not value.strip()):
            raise self.fail(name, "must be a string that is not empty")
        return value

    def text(self, name: str) -> str:
        """Free text for people: may be absent or empty."""
        value = self._get(name, "")
        if not isinstance(value, str):
            raise self.fail(name, "must be a string")
        return value

    def boolean(self, name: str, default: Any = _REQUIRED) -> Any:
        value = self._get(name, default)
        if name in self.raw and not isinstance(value, bool):
            raise self.fail(name, "must be true or false")
        return value

    def number(self, name: str, default: Any = _REQUIRED, minimum: float = 0) -> Any:
        value = self._get(name, default)
        if name not in self.raw:
            return value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise self.fail(name, "must be a number")
        if not math.isfinite(value) or value < minimum:
            raise self.fail(name, f"must be {minimum} or more")
        return value

    def strings(self, name: str, default: Any = _REQUIRED) -> tuple[str, ...]:
        value = self._get(name, default)
        if name not in self.raw:
            return tuple(value)
        if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
            raise self.fail(name, "must be a list of strings that are not empty")
        return tuple(value)

    def object(self, name: str, default: Any = _REQUIRED) -> "Fields":
        return Fields(self._get(name, default), f"{self.where}: {name}")

    def objects(self, name: str, default: Any = _REQUIRED) -> list["Fields"]:
        value = self._get(name, default)
        if not isinstance(value, list):
            raise self.fail(name, "must be a list")
        return [Fields(v, f"{self.where}: {name}[{i}]") for i, v in enumerate(value)]
