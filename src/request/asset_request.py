"""An abstract asset (`clio-asset-request-v1`): what a situation wants, not a real thing."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from src.common.errors import ClioError, Finding, warning
from src.common.fields import Fields
from src.common.json_io import read_json
from src.common.paths import is_contained_relative_path
from src.metadata.vocabulary import Vocabulary
from src.project.kinds import Kinds

SCHEMA = "clio-asset-request-v1"
ASSET_PREFIX = "asset:"  # how a situation and the lock file write the id

_MEMBERS = ("schema", "id", "kind", "intent", "tags", "constraints", "bind", "evidence", "origin")
_PART = "[a-z0-9][a-z0-9_-]*"
_ID = re.compile(f"{_PART}(/{_PART})*")
_MAX_ID = 200


@dataclass(frozen=True)
class Constraints:
    loop: bool | None = None
    min_seconds: float | None = None
    max_seconds: float | None = None
    license: frozenset[str] | None = None  # None: whatever the project allows


@dataclass(frozen=True)
class AssetRequest:
    id: str
    kind: str
    intent: str
    must: tuple[str, ...]
    want: tuple[str, ...]
    constraints: Constraints
    constraints_raw: dict
    evidence: tuple[str, ...]

    @property
    def asset(self) -> str:
        return ASSET_PREFIX + self.id


def _read_constraints(fields: Fields) -> Constraints:
    # An unknown constraint is refused: leaving it out would let in what it was meant to keep out.
    fields.only(["loop", "min_seconds", "max_seconds", "license"])
    out = Constraints(
        loop=fields.boolean("loop", None),
        min_seconds=fields.number("min_seconds", None),
        max_seconds=fields.number("max_seconds", None),
        license=frozenset(fields.strings("license")) if fields.has("license") else None,
    )
    if out.min_seconds is not None and out.max_seconds is not None:
        if out.min_seconds > out.max_seconds:
            raise fields.fail("min_seconds", "is more than 'max_seconds'")
    return out


def _read_tags(
    fields: Fields, vocabulary: Vocabulary, findings: list[Finding]
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    fields.only(["must", "want"])
    must, unknown_must = vocabulary.split_known(fields.strings("must", ()))
    if unknown_must:
        # Nothing could ever match it, and a slip of the pen would look like a missing asset.
        raise fields.fail("must", f"'{unknown_must[0]}' is not in the vocabulary")
    want, unknown_want = vocabulary.split_known(fields.strings("want", ()))
    for text in unknown_want:
        findings.append(
            warning("tag-unknown", fields.where, f"'{text}' is not in the vocabulary, gives no points")
        )
    return tuple(must), tuple(want)


def read_request(
    fields: Fields, kinds: Kinds, vocabulary: Vocabulary, findings: list[Finding]
) -> AssetRequest:
    fields.schema(SCHEMA)
    for name in fields.unknown(_MEMBERS):
        findings.append(warning("member-unknown", fields.where, f"'{name}' is not read by Clio"))
    request_id = fields.string("id")
    if len(request_id) > _MAX_ID or not _ID.fullmatch(request_id):
        raise fields.fail("id", "must be lower case parts divided by '/', like 'harbor-night/ambience'")
    evidence = fields.strings("evidence", ())
    for path in evidence:
        if not is_contained_relative_path(path):
            raise fields.fail("evidence", f"'{path}' is not a path inside the folder")
    must, want = _read_tags(fields.object("tags", {}), vocabulary, findings)
    constraints = fields.object("constraints", {})
    return AssetRequest(
        id=request_id,
        kind=kinds.require(fields.string("kind"), fields.where),
        intent=fields.text("intent"),
        must=must,
        want=want,
        constraints=_read_constraints(constraints),
        constraints_raw=constraints.raw,
        evidence=evidence,
    )


def load_requests(
    folder: Path, kinds: Kinds, vocabulary: Vocabulary
) -> tuple[dict[str, AssetRequest], list[Finding]]:
    """Every `*.json` below the folder, one request each, by the id in the file."""
    if not folder.is_dir():
        raise ClioError(folder.name, "the folder of the requests does not exist")
    findings: list[Finding] = []
    requests: dict[str, AssetRequest] = {}
    for path in sorted(folder.rglob("*.json"), key=lambda p: p.relative_to(folder).as_posix()):
        where = path.relative_to(folder).as_posix()
        if not path.resolve().is_relative_to(folder):
            raise ClioError(where, "resolves outside the folder")
        request = read_request(Fields(read_json(path, where), where), kinds, vocabulary, findings)
        if request.id in requests:
            raise ClioError(where, f"the id '{request.id}' is used by another file")
        requests[request.id] = request
    return dict(sorted(requests.items())), findings
