"""What the situations of Ergo (`ergo-situation-v1`) want: their `describe` and their `needs`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from src.adapter.base import WantedTag
from src.common.errors import ClioError, Finding, warning
from src.common.fields import Fields
from src.common.json_io import read_json
from src.metadata.vocabulary import Vocabulary
from src.request.asset_request import AssetRequest

SCHEMA = "ergo-situation-v1"
PATTERN = "*.situation.json"


@dataclass(frozen=True)
class Need:
    asset: str  # "asset:<id>"
    kind: str | None


@dataclass(frozen=True)
class Situation:
    id: str
    summary: str
    tags: tuple[str, ...]
    needs: tuple[Need, ...]


def _read(fields: Fields, vocabulary: Vocabulary, findings: list[Finding]) -> Situation:
    """Only the members Clio uses. Ergo checks the rest."""
    fields.schema(SCHEMA)
    situation_id = fields.string("id")
    describe = fields.object("describe", {})
    tags, unknown = vocabulary.split_known(describe.strings("tags", ()))
    for text in unknown:
        findings.append(
            warning("tag-unknown", situation_id, f"'{text}' is not in the vocabulary, gives no points")
        )
    return Situation(
        id=situation_id,
        summary=describe.text("summary"),
        tags=tuple(tags),
        needs=tuple(
            Need(need.string("asset"), need.string("kind", None))
            for need in fields.objects("needs", [])
        ),
    )


def load_situations(
    folder: Path, vocabulary: Vocabulary
) -> tuple[tuple[Situation, ...], list[Finding]]:
    if not folder.is_dir():
        raise ClioError(folder.name, "the folder of the situations does not exist")
    findings: list[Finding] = []
    found: dict[str, Situation] = {}
    for path in sorted(folder.glob(PATTERN)):
        if not path.resolve().is_relative_to(folder):
            raise ClioError(path.name, "resolves outside the folder")
        situation = _read(Fields(read_json(path, path.name), path.name), vocabulary, findings)
        if situation.id in found:
            raise ClioError(path.name, f"the id '{situation.id}' is used by another file")
        found[situation.id] = situation
    return tuple(found[key] for key in sorted(found)), findings


class SituationAdapter:
    def __init__(self, situations: Iterable[Situation]) -> None:
        self._users: dict[str, list[Situation]] = {}
        for situation in situations:
            for asset in sorted({need.asset for need in situation.needs}):
                self._users.setdefault(asset, []).append(situation)

    def users_of(self, asset: str) -> list[Situation]:
        return self._users.get(asset, [])

    def wanted_tags(self, request: AssetRequest) -> Iterable[WantedTag]:
        """The tags that every situation using the asset has in common.

        A sound shared by day and night must not be drawn to 'night' by one of them. Tags of `must`
        are left out: every candidate has them, so they would only lift all of them over the
        threshold.
        """
        users = self.users_of(request.asset)
        if not users:
            return []
        common = set(users[0].tags).intersection(*(user.tags for user in users[1:]))
        origin = "situation:" + "+".join(user.id for user in users)
        return [
            WantedTag(tag, origin)
            for tag in users[0].tags
            if tag in common and tag not in request.must
        ]
