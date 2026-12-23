import unittest
from dataclasses import replace

from src.common.errors import ClioError
from src.common.paths import Root
from src.depot.item import TagMark
from src.depot.merge import merge_source
from src.depot.store import Depot, load_depot, save_depot
from src.project.kinds import default_kinds
from tests.helpers import TempFolder, make_item, read_json_file, write_json


class File(TempFolder):
    def setUp(self) -> None:
        super().setUp()
        self.path = self.folder / "depot.json"

    def load(self) -> Depot:
        return load_depot(self.path, Root(self.folder / "assets"), default_kinds())

    def test_what_is_written_is_read_back(self) -> None:
        items = [make_item("test:b", tags=("night",)), make_item("test:a", available=False)]
        save_depot(self.path, Depot(items))
        self.assertEqual(list(self.load()), [items[1], items[0]])

    def test_the_version_follows_the_contents_only(self) -> None:
        a, b = make_item("test:a"), make_item("test:b")
        version = Depot([a, b]).version()
        self.assertEqual(Depot([b, a]).version(), version)
        self.assertNotEqual(Depot([a, replace(b, license="cc0")]).version(), version)
        save_depot(self.path, Depot([a, b]))
        write_json(self.path, read_json_file(self.path))  # other spaces, same value
        self.assertEqual(self.load().version(), version)

    def test_a_broken_depot_is_not_used(self) -> None:
        good = make_item("test:a").to_json()
        for change in (
            {"ref": {"file": "../outside.wav"}},
            {"ref": {"file": "/etc/passwd"}},
            {"ref": {"file": "a.wav", "name": "a"}},
            {"ref": {}},
            {"kind": "sound.unheard"},
            {"tags": [{"tag": "night", "by": "someone"}]},
            {"attributes": {"loop": "yes"}},
            {"attributes": {"seconds": -1}},
            {"extra": 1},
        ):
            write_json(self.path, {"schema": "clio-depot-v1", "items": [{**good, **change}]})
            with self.assertRaises(ClioError, msg=str(change)):
                self.load()
        write_json(self.path, {"schema": "clio-depot-v1", "items": [good, good]})
        with self.assertRaisesRegex(ClioError, "twice"):
            self.load()


class Merge(unittest.TestCase):
    def test_importing_again_keeps_what_people_and_models_added(self) -> None:
        old = replace(make_item(tags=("night", "day")), tags=(
            TagMark("day", "source"), TagMark("night", "human"), TagMark("quiet", "vlm")))
        depot, report = merge_source(Depot([old]), "test", [make_item(tags=("harbor",), license="cc0")])
        self.assertEqual(depot.get("test:a").tags, (
            TagMark("harbor", "source"), TagMark("night", "human"), TagMark("quiet", "vlm")))
        self.assertEqual((depot.get("test:a").license, report.updated), ("cc0", ["test:a"]))

    def test_new_contents_take_off_the_tags_of_the_model_only(self) -> None:
        old = replace(make_item(), tags=(TagMark("night", "human"), TagMark("quiet", "vlm")))
        depot, report = merge_source(Depot([old]), "test", [make_item(hash="sha256:1")])
        self.assertEqual(depot.get("test:a").tags, (TagMark("night", "human"),))
        self.assertEqual(report.vlm_tags_dropped, ["test:a"])

    def test_a_thing_that_is_gone_is_kept_aside_and_can_come_back(self) -> None:
        old = replace(make_item(), tags=(TagMark("night", "human"),))
        other = make_item("other:a", source="other")
        depot, report = merge_source(Depot([old, other]), "test", [])
        self.assertEqual((depot.get("test:a").available, report.gone), (False, ["test:a"]))
        self.assertTrue(depot.get("other:a").available)
        depot, report = merge_source(depot, "test", [])
        self.assertEqual(report.gone, [])
        depot, _ = merge_source(depot, "test", [make_item()])
        self.assertEqual(depot.get("test:a"), old)
