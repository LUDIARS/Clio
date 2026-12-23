"""Tags for sounds, from words: the name, the description, the length, and whether it loops.

Nothing here listens to the sound. A person does that.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.common.fields import Fields
from src.common.json_io import read_json
from src.metadata.vocabulary import Vocabulary

SCHEMA = "clio-sound-tag-rules-v1"
DEFAULT_RULES_FILE = (
    Path(__file__).resolve().parents[2] / "config" / "metadata" / "sound_tag_rules.json"
)
SOUND_PREFIX = "sound."


@dataclass(frozen=True)
class SoundRule:
    tag: str
    loop: bool | None = None
    min_seconds: float | None = None
    max_seconds: float | None = None

    def holds(self, attributes: dict[str, Any]) -> bool:
        """A condition on something that is not known does not hold."""
        if self.loop is not None and attributes.get("loop") is not self.loop:
            return False
        if self.min_seconds is None and self.max_seconds is None:
            return True
        seconds = attributes.get("seconds")
        if seconds is None:
            return False
        above = self.min_seconds is None or seconds >= self.min_seconds
        below = self.max_seconds is None or seconds <= self.max_seconds
        return above and below


def load_sound_rules(path: Path | None) -> tuple[SoundRule, ...]:
    """The rules of the project, or the ones that come with Clio."""
    path = path or DEFAULT_RULES_FILE
    fields = Fields(read_json(path, path.name), path.name)
    fields.schema(SCHEMA)
    fields.only(["schema", "rules"])
    rules = []
    for entry in fields.objects("rules"):
        entry.only(["tag", "when"])
        when = entry.object("when")
        when.only(["loop", "min_seconds", "max_seconds"])
        if not when.raw:
            raise entry.fail("when", "needs at least one condition")
        rules.append(
            SoundRule(
                tag=entry.string("tag"),
                loop=when.boolean("loop", None),
                min_seconds=when.number("min_seconds", None),
                max_seconds=when.number("max_seconds", None),
            )
        )
    return tuple(rules)


def sound_tags(
    kind: str,
    name: str,
    attributes: dict[str, Any],
    rules: tuple[SoundRule, ...],
    vocabulary: Vocabulary,
) -> set[str]:
    if not kind.startswith(SOUND_PREFIX):
        return set()
    found = vocabulary.find_in(name) | vocabulary.find_in(attributes.get("description", ""))
    for rule in rules:
        tag = vocabulary.canonical(rule.tag)
        if tag is not None and rule.holds(attributes):
            found.add(tag)
    return found
