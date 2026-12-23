"""Deciding the kind of a real thing from the rules of its source."""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase

from src.project.kinds import Kinds
from src.project.project import Source


@dataclass(frozen=True)
class KindRules:
    """The first rule whose patterns all match wins, then the default."""

    rules: tuple[tuple[dict[str, str], str], ...]
    default: str | None

    def kind_of(self, facts: dict[str, str]) -> str | None:
        for patterns, kind in self.rules:
            if all(fnmatchcase(facts.get(key, ""), glob) for key, glob in patterns.items()):
                return kind
        return self.default


def read_kind_rules(
    source: Source, kinds: Kinds, keys: tuple[str, ...], default: str | None = None
) -> KindRules:
    """`keys`: what a rule of this importer can look at."""
    rules = []
    for entry in source.fields.objects("kinds", []):
        entry.only(["match", "kind"])
        match = entry.object("match")
        match.only(keys)
        if not match.raw:
            raise entry.fail("match", "needs at least one pattern")
        patterns = {key: match.string(key) for key in match.raw}
        rules.append((patterns, kinds.require(entry.string("kind"), entry.where)))
    chosen = source.fields.string("kind", default)
    if chosen is not None:
        kinds.require(chosen, source.fields.where)
    return KindRules(tuple(rules), chosen)
