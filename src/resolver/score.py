"""Counting the points of one real thing, and keeping the account of them.

The weights are those of `ergo_resource` in Ergo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from src.adapter.base import WantedTag
from src.common.text import fold
from src.depot.item import Item

POINTS_PER_TAG = 10
POINTS_NAME_EXACT = 5
POINTS_PER_NAME_PART = 2
MIN_NAME_PART = 2  # letters; a single one is found in almost any name

_DIVIDERS = re.compile(r"[\s/_.\-]+")


@dataclass(frozen=True)
class Score:
    tags: tuple[WantedTag, ...]
    name_exact: bool
    name_parts: tuple[str, ...]

    @property
    def name_points(self) -> int:
        return POINTS_NAME_EXACT if self.name_exact else POINTS_PER_NAME_PART * len(self.name_parts)

    @property
    def total(self) -> int:
        return POINTS_PER_TAG * len(self.tags) + self.name_points

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "total": self.total,
            "tags": [
                {"tag": wanted.tag, "points": POINTS_PER_TAG, "from": wanted.origin}
                for wanted in self.tags
            ],
        }
        if self.name_exact:
            out["name"] = {"match": "exact", "points": self.name_points}
        elif self.name_parts:
            out["name"] = {"match": "part", "parts": list(self.name_parts), "points": self.name_points}
        return out


def _parts(text: str) -> list[str]:
    return [part for part in _DIVIDERS.split(fold(text)) if part]


def score_item(item: Item, wanted: tuple[WantedTag, ...], name_hint: str) -> Score:
    """`wanted` holds each tag once (see `gather_wanted_tags`)."""
    names = item.tag_names()
    tags = tuple(w for w in wanted if w.tag in names)
    hint = _parts(name_hint)
    if hint and hint == _parts(item.name):
        return Score(tags, name_exact=True, name_parts=())
    name = fold(item.name)
    parts = tuple(p for p in dict.fromkeys(hint) if len(p) >= MIN_NAME_PART and p in name)
    return Score(tags, name_exact=False, name_parts=parts)
