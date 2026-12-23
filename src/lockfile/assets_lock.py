"""The lock file (`ergo-situation-assets-lock-v1`), read by Ergo.

The members Ergo knows keep the names and the meaning it gives them. What only Clio knows is under
one member, `clio`, which the reader of Ergo skips.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from src.common.errors import ClioError
from src.common.fields import Fields
from src.common.json_io import pretty_bytes, read_json, write_if_changed
from src.common.paths import Root
from src.resolver.engine import RESOLVED, STATES, Candidate, Outcome

SCHEMA = "ergo-situation-assets-lock-v1"
MAX_ENTRIES = 4096  # the reader of Ergo refuses more
MAX_BYTES = 4 * 1024 * 1024  # and a larger file
MAX_CANDIDATES = 8  # enough for a person to choose from

BY_AUTO = "auto"
DECIDED_BY = (BY_AUTO, "human", "ai")
ERGO_MEMBERS = ("asset", "kind", "state", "file", "name", "tags", "by")


@dataclass(frozen=True)
class LockRow:
    """One row, with the members exactly as they are in the file."""

    asset: str
    state: str
    by: str | None
    raw: dict[str, Any]

    @property
    def is_kept(self) -> bool:
        """A person or an AI decided it: resolving again leaves it alone."""
        return self.by is not None and self.by != BY_AUTO

    def for_ergo(self) -> dict[str, Any]:
        return {name: self.raw[name] for name in ERGO_MEMBERS if name in self.raw}


def _read_row(fields: Fields, assets: Root) -> LockRow:
    asset = fields.string("asset")
    state = fields.string("state")
    if state not in STATES:
        raise fields.fail("state", f"must be one of {', '.join(STATES)}")
    by = fields.string("by", None)
    if by is not None and by not in DECIDED_BY:
        raise fields.fail("by", f"must be one of {', '.join(DECIDED_BY)}")
    fields.string("kind", None)
    fields.strings("tags", ())
    if state == RESOLVED:
        if by is None:
            # Writing over it could undo the choice of a person.
            raise fields.fail("by", f"is missing: say who chose '{asset}'")
        if fields.has("file") == fields.has("name"):
            raise ClioError(fields.where, f"'{asset}' needs either 'file' or 'name'")
    fields.string("name", None)
    if fields.has("file"):
        assets.resolve(fields.string("file"), f"{fields.where}: {asset}")
    return LockRow(asset, state, by, fields.raw)


def read_lock(value: Any, where: str, assets: Root) -> dict[str, LockRow]:
    fields = Fields(value, where)
    fields.schema(SCHEMA)
    rows: dict[str, LockRow] = {}
    for entry in fields.objects("entries"):
        row = _read_row(entry, assets)
        if row.asset in rows:
            raise ClioError(where, f"'{row.asset}' is listed twice")
        rows[row.asset] = row
    return rows


def load_lock(path: Path, assets: Root) -> dict[str, LockRow]:
    """The rows by asset. No file is an empty table: nothing has been resolved yet."""
    if not path.exists():
        return {}
    return read_lock(read_json(path, path.name), path.name, assets)


def _candidate_json(candidate: Candidate) -> dict[str, Any]:
    return {
        "item": candidate.item.id,
        **candidate.item.ref.to_json(),
        "score": candidate.score.to_json(),
    }


def row_of(outcome: Outcome) -> LockRow:
    raw: dict[str, Any] = {
        "asset": outcome.request.asset,
        "kind": outcome.request.kind,
        "state": outcome.state,
    }
    chosen = outcome.chosen
    if chosen is not None:
        raw.update(chosen.item.ref.to_json())
        raw["tags"] = sorted(chosen.item.tag_names())
        raw["by"] = BY_AUTO
        raw["clio"] = {"item": chosen.item.id, "score": chosen.score.to_json()}
    elif outcome.candidates:
        raw["clio"] = {
            "why": outcome.why,
            "candidate_count": len(outcome.candidates),
            "candidates": [_candidate_json(c) for c in outcome.candidates[:MAX_CANDIDATES]],
        }
    return LockRow(outcome.request.asset, outcome.state, raw.get("by"), raw)


def merge_rows(old: dict[str, LockRow], outcomes: Iterable[Outcome]) -> dict[str, LockRow]:
    """The new table. Rows a person or an AI decided stay, even when nothing asks for them now."""
    rows = {asset: row for asset, row in old.items() if row.is_kept}
    for outcome in outcomes:
        rows.setdefault(outcome.request.asset, row_of(outcome))
    return dict(sorted(rows.items()))


def lock_bytes(rows: dict[str, LockRow], versions: dict[str, Any]) -> bytes:
    """`versions`: what the automatic rows were decided from."""
    if len(rows) > MAX_ENTRIES:
        raise ClioError("lock", f"more than {MAX_ENTRIES} rows")
    data = pretty_bytes(
        {"schema": SCHEMA, "clio": versions, "entries": [rows[asset].raw for asset in sorted(rows)]}
    )
    if len(data) > MAX_BYTES:
        raise ClioError("lock", f"larger than {MAX_BYTES} bytes")
    return data


def save_lock(path: Path, data: bytes) -> bool:
    return write_if_changed(path, data, path.name)
