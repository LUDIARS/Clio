"""Resolving one abstract asset: put in a real thing only when there is no doubt."""

from __future__ import annotations

from dataclasses import dataclass

from src.acquirer.range import Rejected, acquire_range
from src.adapter.base import WantedTag
from src.depot.item import Item
from src.depot.store import Depot
from src.request.asset_request import AssetRequest
from src.resolver.score import Score, score_item

RESOLVED = "resolved"
AMBIGUOUS = "ambiguous"
MISSING = "missing"
STATES = (RESOLVED, AMBIGUOUS, MISSING)

WHY_TIE = "tie"
WHY_BELOW = "below_threshold"
WHY_ADOPTION = "needs_adoption"

# Things made on request arrive under this source. A person listens or looks before they are used.
SOURCE_PRODUCED = "produced"


@dataclass(frozen=True)
class Candidate:
    item: Item
    score: Score


@dataclass(frozen=True)
class Outcome:
    request: AssetRequest
    state: str
    candidates: tuple[Candidate, ...]  # best first; the first one is the choice when resolved
    rejected: tuple[Rejected, ...]
    why: str | None = None  # why it is ambiguous

    @property
    def chosen(self) -> Candidate | None:
        return self.candidates[0] if self.state == RESOLVED else None


def _doubt(candidates: list[Candidate], threshold: float) -> str | None:
    best = candidates[0]
    if best.score.total < threshold:
        return WHY_BELOW
    if len(candidates) > 1 and candidates[1].score.total == best.score.total:
        return WHY_TIE
    if best.item.source == SOURCE_PRODUCED:
        return WHY_ADOPTION
    return None


def resolve_request(
    request: AssetRequest,
    depot: Depot,
    wanted: tuple[WantedTag, ...],
    licenses: frozenset[str],
    threshold: float,
) -> Outcome:
    in_range = acquire_range(depot, request, licenses)
    candidates = [Candidate(item, score_item(item, wanted, request.id)) for item in in_range.accepted]
    # The id only fixes the order of the list; it never decides a tie.
    candidates.sort(key=lambda c: (-c.score.total, c.item.id))
    if not candidates:
        return Outcome(request, MISSING, (), in_range.rejected)
    why = _doubt(candidates, threshold)
    state = RESOLVED if why is None else AMBIGUOUS
    return Outcome(request, state, tuple(candidates), in_range.rejected, why)
