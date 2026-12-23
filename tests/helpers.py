"""A small project in a temporary folder, and short ways to make items and requests."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any

from src.clio import Clio
from src.common.fields import Fields
from src.depot.item import Item, Ref, TagMark
from src.metadata.vocabulary import Vocabulary
from src.project.kinds import default_kinds
from src.request.asset_request import AssetRequest, read_request

REPOSITORY = Path(__file__).resolve().parents[1]
EXAMPLE = REPOSITORY / "examples" / "night_harbor"

VOCABULARY = Vocabulary(
    "test",
    {
        "outdoor": (),
        "harbor": ("port", "港"),
        "night": ("夜",),
        "dawn": ("夜明け",),
        "day": ("昼",),
        "quiet": ("calm", "静か"),
        "waves": ("波",),
        "loop": (),
        "distant_engine": ("distant engine",),
    },
)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(value, ensure_ascii=False).encode("utf-8"))


def read_json_file(path: Path) -> Any:
    return json.loads(path.read_bytes())


def make_item(
    item_id: str = "test:a",
    kind: str = "sound.ambience",
    tags: tuple[str, ...] = (),
    name: str = "a",
    by: str = "source",
    **more: Any,
) -> Item:
    values: dict[str, Any] = {
        "ref": Ref(file=item_id.replace(":", "/") + ".wav"),
        "source": "test",
        "license": "owned",
        "hash": "sha256:0",
        "attributes": {"loop": True, "seconds": 30},
        **more,
    }
    return Item(id=item_id, kind=kind, name=name, tags=tuple(TagMark(t, by) for t in tags), **values)


def request_json(request_id: str = "harbor-night/ambience", **more: Any) -> dict[str, Any]:
    return {
        "schema": "clio-asset-request-v1",
        "id": request_id,
        "kind": "sound.ambience",
        "intent": "",
        "tags": {"must": [], "want": []},
        **more,
    }


def make_request(
    request_id: str = "harbor-night/ambience",
    must: tuple[str, ...] = (),
    want: tuple[str, ...] = (),
    **more: Any,
) -> AssetRequest:
    value = request_json(request_id, tags={"must": list(must), "want": list(want)}, **more)
    return read_request(Fields(value, "request"), default_kinds(), VOCABULARY, [])


class TempFolder(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name).resolve()


class ExampleProject(TempFolder):
    """A copy of the example that a test may change."""

    def setUp(self) -> None:
        super().setUp()
        self.root = self.folder / "night_harbor"
        shutil.copytree(EXAMPLE, self.root)
        self.project_file = self.root / "clio.project.json"
        self.lock_file = self.root / "situation" / "assets.lock.json"
        self.requests = self.root / "situation" / "situations" / "assets"

    def clio(self, *adapters: Any) -> Clio:
        return Clio(self.project_file, adapters)

    def rows(self) -> dict[str, dict[str, Any]]:
        return {row["asset"]: row for row in read_json_file(self.lock_file)["entries"]}

    def edit(self, path: Path, change) -> None:
        value = read_json_file(path)
        change(value)
        write_json(path, value)

    def resolve(self) -> dict[str, dict[str, Any]]:
        clio = self.clio()
        clio.write_lock(clio.resolve())
        return self.rows()
