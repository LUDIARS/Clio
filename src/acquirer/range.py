"""The range: which real things may be considered for an abstract asset. No points here."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from src.depot.item import Item
from src.request.asset_request import AssetRequest, Constraints


@dataclass(frozen=True)
class Rejected:
    item: Item
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class InRange:
    accepted: tuple[Item, ...]
    # Items of the right kind that did not pass. The other kinds are not worth telling.
    rejected: tuple[Rejected, ...]


def _number(value: float) -> str:
    return f"{value:g}"


def _constraint_reasons(item: Item, constraints: Constraints) -> Iterable[str]:
    """What is not known does not satisfy a constraint."""
    loop = item.attributes.get("loop")
    if constraints.loop is not None and loop is not constraints.loop:
        found = "not known" if loop is None else str(loop).lower()
        yield f"loop is {found}, wanted {str(constraints.loop).lower()}"
    seconds = item.attributes.get("seconds")
    if constraints.min_seconds is not None and (seconds is None or seconds < constraints.min_seconds):
        found = "not known" if seconds is None else _number(seconds)
        yield f"seconds is {found}, wanted {_number(constraints.min_seconds)} or more"
    if constraints.max_seconds is not None and (seconds is None or seconds > constraints.max_seconds):
        found = "not known" if seconds is None else _number(seconds)
        yield f"seconds is {found}, wanted {_number(constraints.max_seconds)} or less"


def _license_allowed(item: Item, constraints: Constraints, licenses: frozenset[str]) -> bool:
    if item.license not in licenses:
        return False
    return constraints.license is None or item.license in constraints.license


def _reasons(item: Item, request: AssetRequest, licenses: frozenset[str]) -> tuple[str, ...]:
    reasons = []
    if not item.available:
        reasons.append("is gone from its source")
    lacking = [tag for tag in request.must if tag not in item.tag_names()]
    if lacking:
        reasons.append(f"has no tag {', '.join(lacking)}")
    reasons.extend(_constraint_reasons(item, request.constraints))
    if not _license_allowed(item, request.constraints, licenses):
        reasons.append(f"the license '{item.license}' may not be used")
    return tuple(reasons)


def acquire_range(
    items: Iterable[Item], request: AssetRequest, licenses: frozenset[str]
) -> InRange:
    accepted: list[Item] = []
    rejected: list[Rejected] = []
    for item in items:
        if item.kind != request.kind:
            continue
        reasons = _reasons(item, request, licenses)
        if reasons:
            rejected.append(Rejected(item, reasons))
        else:
            accepted.append(item)
    return InRange(tuple(accepted), tuple(rejected))
