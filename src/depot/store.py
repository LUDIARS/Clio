"""The depot file (`clio-depot-v1`): the ledger of every real thing that could be used."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from src.common.errors import ClioError
from src.common.fields import Fields
from src.common.json_io import content_hash, pretty_bytes, read_json, write_if_changed
from src.common.paths import Root
from src.depot.item import Item, read_item
from src.project.kinds import Kinds

SCHEMA = "clio-depot-v1"


class Depot:
    def __init__(self, items: Iterable[Item] = ()) -> None:
        self._items: dict[str, Item] = {}
        for item in sorted(items, key=lambda i: i.id):
            if item.id in self._items:
                raise ClioError("depot", f"the item '{item.id}' is listed twice")
            self._items[item.id] = item

    def __iter__(self):
        """In the order of the ids, whatever order they were given in."""
        return iter(self._items.values())

    def __len__(self) -> int:
        return len(self._items)

    def get(self, item_id: str) -> Item | None:
        return self._items.get(item_id)

    def with_items(self, items: Iterable[Item]) -> "Depot":
        """A depot in which these items replace the ones with the same id."""
        return Depot({**self._items, **{item.id: item for item in items}}.values())

    def to_json(self) -> dict[str, Any]:
        return {"schema": SCHEMA, "items": [item.to_json() for item in self]}

    def version(self) -> str:
        return content_hash(self.to_json())


def load_depot(path: Path, assets: Root, kinds: Kinds) -> Depot:
    where = path.name
    fields = Fields(read_json(path, where), where)
    fields.schema(SCHEMA)
    fields.only(["schema", "items"])
    return Depot(read_item(item, assets, kinds) for item in fields.objects("items"))


def save_depot(path: Path, depot: Depot) -> bool:
    return write_if_changed(path, pretty_bytes(depot.to_json()), path.name)
