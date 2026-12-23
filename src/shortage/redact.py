"""Taking picture paths out of text that goes to someone who may not see the pictures."""

from __future__ import annotations

import re
from typing import Any, Iterable

from src.common.errors import ClioError

PLACEHOLDER = "(画面は省略)"

# Anything that ends like the name of a picture or a film. It may take a few letters too many in a
# language without spaces; leaving a path in would be worse.
_PICTURE = re.compile(
    r"[^\s、。「」『』()（）\"'<>|]*\.(?:png|jpe?g|webp|bmp|gif|tga|tiff?|exr|hdr|avif|mp4|webm|mov)"
    r"(?![A-Za-z0-9])",
    re.IGNORECASE,
)


class Redactor:
    def __init__(self, paths: Iterable[str]) -> None:
        """`paths`: every picture any request names, whatever its ending."""
        known = set(paths)
        # The file name alone gives it away too. One without a dot could be any word.
        known |= {name for path in known if "." in (name := path.rsplit("/", 1)[-1])}
        self._known = sorted(known, key=lambda path: (-len(path), path))

    def _clean_text(self, text: str) -> str:
        for path in self._known:
            text = text.replace(path, PLACEHOLDER)
        return _PICTURE.sub(PLACEHOLDER, text)

    def clean(self, value: Any) -> Any:
        if isinstance(value, str):
            return self._clean_text(value)
        if isinstance(value, list):
            return [self.clean(entry) for entry in value]
        if isinstance(value, dict):
            return {key: self.clean(entry) for key, entry in value.items()}
        return value

    def verify(self, text: str) -> None:
        """The last look before it is handed out."""
        if _PICTURE.search(text) or any(path in text for path in self._known):
            raise ClioError("shortages", "a picture path is still in the text, nothing was written")
