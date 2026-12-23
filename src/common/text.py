"""Comparing names, tags and descriptions written by different people."""

from __future__ import annotations

import re
import unicodedata

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
# A run of ASCII letters and digits, or a run of other letters: "夜の港harbor" is two words.
_WORD = re.compile(r"[a-z0-9]+|[^\W_\x00-\x7f]+")


def fold(text: str) -> str:
    """One spelling for upper and lower case, full and half width."""
    return unicodedata.normalize("NFKC", text).casefold().strip()


def words(text: str) -> list[str]:
    """The words of a name or a sentence. 'HarborNight_loop' is harbor, night, loop."""
    split = _CAMEL.sub(" ", unicodedata.normalize("NFKC", text))
    return _WORD.findall(split.casefold())
