"""The kinds of assets, and who makes one of each when it is missing."""

from __future__ import annotations

import re
from pathlib import Path

from src.common.errors import ClioError
from src.common.fields import Fields
from src.common.json_io import read_json

KINDS_FILE = Path(__file__).resolve().parents[2] / "config" / "kinds.json"

MAKERS = ("sound_synthesis", "look_tuning", "art_production", "human")

_KIND = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+")


class Kinds:
    def __init__(self, makers: dict[str, str]) -> None:
        self._makers = makers

    def __contains__(self, kind: str) -> bool:
        return kind in self._makers

    def maker(self, kind: str) -> str:
        """An unknown kind goes to a person: nothing is ever sent out by accident."""
        return self._makers.get(kind, "human")

    def require(self, kind: str, where: str) -> str:
        if kind not in self._makers:
            raise ClioError(where, f"the kind '{kind}' is not known (add it to 'kinds' in the project)")
        return kind

    def with_more(self, table: Fields) -> "Kinds":
        return Kinds({**self._makers, **_read_table(table)})


def _read_table(table: Fields) -> dict[str, str]:
    out: dict[str, str] = {}
    for kind in table.raw:
        if not _KIND.fullmatch(kind):
            raise table.fail(kind, "is not a kind (write it like 'sound.ambience')")
        entry = table.object(kind)
        entry.only(["maker"])
        maker = entry.string("maker", "human")
        if maker not in MAKERS:
            raise entry.fail("maker", f"must be one of {', '.join(MAKERS)}")
        out[kind] = maker
    return out


def default_kinds() -> Kinds:
    fields = Fields(read_json(KINDS_FILE, "config/kinds.json"), "config/kinds.json")
    fields.schema("clio-kinds-v1")
    fields.only(["schema", "kinds"])
    return Kinds(_read_table(fields.object("kinds")))
