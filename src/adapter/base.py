"""The preference adapter: where the wanted tags of an abstract asset come from.

An adapter names tags. It gives no points, so that points are counted in one place only
(`src/resolver/score.py`). The taste of a game is one more adapter, handed to `Clio`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Protocol

from src.request.asset_request import AssetRequest


@dataclass(frozen=True)
class WantedTag:
    tag: str  # as the vocabulary spells it
    origin: str  # who wants it; written into the lock file


class PreferenceAdapter(Protocol):
    def wanted_tags(self, request: AssetRequest) -> Iterable[WantedTag]: ...


class RequestAdapter:
    """The `want` tags of the abstract asset itself."""

    def wanted_tags(self, request: AssetRequest) -> Iterable[WantedTag]:
        return [WantedTag(tag, "request") for tag in request.want]


def gather_wanted_tags(
    adapters: Iterable[PreferenceAdapter], request: AssetRequest
) -> tuple[WantedTag, ...]:
    """Each tag once. The first adapter that names it is the origin that is kept."""
    out: dict[str, WantedTag] = {}
    for adapter in adapters:
        for wanted in adapter.wanted_tags(request):
            out.setdefault(wanted.tag, wanted)
    return tuple(out.values())
