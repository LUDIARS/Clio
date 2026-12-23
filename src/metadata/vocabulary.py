"""The vocabulary file (`clio-vocabulary-v1`): the only tags that exist.

Ergo checks the values of its observation cards against the same file, by `groups`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.common.errors import ClioError
from src.common.fields import Fields
from src.common.json_io import read_json
from src.common.text import fold, words

SCHEMA = "clio-vocabulary-v1"

# The members of an observation card a tag can be a value of.
GROUPS = (
    "setting", "place", "time", "weather", "activity", "light_level", "light_source",
    "light_tone", "subject", "mood", "sound_source",
)


@dataclass(frozen=True)
class _Spelling:
    """One way to write a tag in a sentence."""

    tag: str
    folded: str
    words: tuple[str, ...]

    @property
    def is_ascii(self) -> bool:
        return self.folded.isascii()


class Vocabulary:
    def __init__(self, version: str, spellings: dict[str, tuple[str, ...]]) -> None:
        """`spellings`: each tag, with its other spellings."""
        self.version = version
        self.tags = tuple(sorted(spellings))
        self._by_text: dict[str, str] = {}
        found: list[_Spelling] = []
        for tag in self.tags:
            for text in (tag, *spellings[tag]):
                key = fold(text)
                other = self._by_text.setdefault(key, tag)
                if other != tag:
                    raise ClioError("vocabulary", f"'{text}' stands for both '{other}' and '{tag}'")
                found.append(_Spelling(tag, key, tuple(words(text))))
        # Longest first, so that a long word is not also read as the short one inside it.
        self._spellings = sorted(set(found), key=lambda s: (-len(s.folded), s.folded))

    def canonical(self, text: str) -> str | None:
        """The tag this text stands for, or None when the vocabulary does not have it."""
        return self._by_text.get(fold(text))

    def split_known(self, texts: tuple[str, ...]) -> tuple[list[str], list[str]]:
        """(tags without repeats, texts that are not in the vocabulary), in the given order."""
        known: list[str] = []
        unknown: list[str] = []
        for text in texts:
            tag = self.canonical(text)
            if tag is None:
                unknown.append(text)
            elif tag not in known:
                known.append(tag)
        return known, unknown

    def find_in(self, text: str) -> set[str]:
        """The tags named in a piece of text.

        ASCII spellings must match whole words. Other scripts have no gaps between words, so
        there a spelling matches anywhere, and the letters it matched are used up.
        """
        return self._find_words(words(text)) | self._find_substrings(fold(text))

    def _find_words(self, text: list[str]) -> set[str]:
        found = set()
        left: list[str | None] = list(text)
        for spelling in self._spellings:
            size = len(spelling.words)
            if not spelling.is_ascii or size == 0:
                continue
            for start in range(len(left) - size + 1):
                if tuple(left[start : start + size]) == spelling.words:
                    left[start : start + size] = [None] * size
                    found.add(spelling.tag)
        return found

    def _find_substrings(self, text: str) -> set[str]:
        found = set()
        for spelling in self._spellings:
            if not spelling.is_ascii and spelling.folded in text:
                text = text.replace(spelling.folded, "\0")
                found.add(spelling.tag)
        return found


def load_vocabulary(path: Path) -> Vocabulary:
    where = path.name
    fields = Fields(read_json(path, where), where)
    fields.schema(SCHEMA)
    fields.only(["schema", "version", "tags"])
    spellings: dict[str, tuple[str, ...]] = {}
    for entry in fields.objects("tags"):
        entry.only(["tag", "groups", "aliases", "label"])
        entry.string("label", None)  # for people to read; two tags may share one, so not matched
        tag = entry.string("tag")
        if tag in spellings:
            raise entry.fail("tag", f"'{tag}' is listed twice")
        for group in entry.strings("groups", ()):
            if group not in GROUPS:
                raise entry.fail("groups", f"'{group}' is not one of {', '.join(GROUPS)}")
        spellings[tag] = entry.strings("aliases", ())
    return Vocabulary(fields.string("version"), spellings)
