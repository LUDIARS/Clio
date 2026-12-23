"""The shortages (`clio-shortages-v1`): every abstract asset nothing in the depot fits."""

from __future__ import annotations

from typing import Any

from src.adapter.situation import SituationAdapter
from src.common.json_io import pretty_bytes
from src.lockfile.assets_lock import LockRow
from src.project.kinds import Kinds
from src.resolver.engine import MISSING, Outcome
from src.shortage.redact import Redactor

SCHEMA = "clio-shortages-v1"
AUDIENCE_TEXT = "text"  # may read about the scene, may not see it
AUDIENCE_SHOTS = "shots"  # may see the pictures of the scene
AUDIENCES = (AUDIENCE_TEXT, AUDIENCE_SHOTS)
MAX_NEAR = 5


def _base(row: LockRow, kinds: Kinds, situations: SituationAdapter) -> dict[str, Any]:
    kind = row.raw.get("kind", "")
    return {
        "asset": row.asset,
        "kind": kind,
        "maker": kinds.maker(kind),
        "used_in": [
            {"situation": user.id, "summary": user.summary} for user in situations.users_of(row.asset)
        ],
    }


def _wish(outcome: Outcome) -> dict[str, Any]:
    request = outcome.request
    return {
        "intent": request.intent,
        "tags": {"must": list(request.must), "want": list(request.want)},
        "constraints": request.constraints_raw,
    }


def _for_insiders(outcome: Outcome) -> dict[str, Any]:
    nearest = sorted(outcome.rejected, key=lambda r: (len(r.reasons), r.item.id))[:MAX_NEAR]
    return {
        "evidence": list(outcome.request.evidence),
        "near": [{"item": r.item.id, "reasons": list(r.reasons)} for r in nearest],
    }


def build_shortages(
    rows: dict[str, LockRow],
    outcomes: dict[str, Outcome],
    kinds: Kinds,
    situations: SituationAdapter,
    audience: str,
) -> dict[str, Any]:
    """`outcomes`, by asset, say what was wanted. A row nothing asks for any more has none."""
    shortages = []
    for asset in sorted(rows):
        row = rows[asset]
        if row.state != MISSING:
            continue
        entry = _base(row, kinds, situations)
        outcome = outcomes.get(asset)
        if outcome is None:
            entry["request_gone"] = True
        else:
            entry.update(_wish(outcome))
            if audience == AUDIENCE_SHOTS:
                entry.update(_for_insiders(outcome))
            elif outcome.request.evidence:
                entry["evidence_withheld"] = len(outcome.request.evidence)
        shortages.append(entry)
    return {"schema": SCHEMA, "audience": audience, "shortages": shortages}


def shortage_bytes(report: dict[str, Any], picture_paths: set[str]) -> bytes:
    if report["audience"] == AUDIENCE_SHOTS:
        return pretty_bytes(report)
    redactor = Redactor(picture_paths)
    data = pretty_bytes(redactor.clean(report))
    redactor.verify(data.decode("utf-8"))
    return data
