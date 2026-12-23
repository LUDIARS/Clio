"""C-5, C-10: the file Ergo reads, and the rows that must not change."""

import json
from pathlib import Path

from src.adapter.base import WantedTag
from src.common.errors import ClioError
from src.common.paths import Root
from src.depot.item import Ref
from src.depot.store import Depot
from src.lockfile.assets_lock import MAX_CANDIDATES, MAX_ENTRIES, load_lock, lock_bytes, merge_rows, read_lock
from src.resolver.engine import resolve_request
from tests.helpers import TempFolder, make_item, make_request, read_json_file

DATA = Path(__file__).resolve().parent / "data"
SCHEMA = "ergo-situation-assets-lock-v1"
WANTED = (WantedTag("night", "request"),)


def outcome(*items, request_id="harbor-night/ambience", **request):
    return resolve_request(make_request(request_id, **request), Depot(items), WANTED, frozenset({"owned"}), 10)


def entries(rows) -> list:
    return json.loads(lock_bytes(rows, {}))["entries"]


class Form(TempFolder):
    def read(self, *rows):
        return read_lock({"schema": SCHEMA, "entries": list(rows)}, "lock", Root(self.folder))

    def test_reads_the_example_of_ergo_and_writes_the_same_rows(self) -> None:
        """The file is a copy of examples/situation_stage/data/situation/assets.lock.json."""
        rows = load_lock(DATA / "ergo_example.lock.json", Root(self.folder))
        before = read_json_file(DATA / "ergo_example.lock.json")
        self.assertEqual(len(rows), 5)
        self.assertEqual(entries(merge_rows(rows, [])), sorted(before["entries"], key=lambda r: r["asset"]))

    def test_a_row_has_the_members_of_the_example_of_ergo(self) -> None:
        item = make_item("t:a", tags=("night", "harbor"), ref=Ref(file="audio/a.wav"))
        (row,) = entries(merge_rows({}, [outcome(item)]))
        example = read_json_file(DATA / "ergo_example.lock.json")["entries"][0]
        self.assertEqual([name for name in row if name != "clio"], list(example))
        self.assertEqual({name: row[name] for name in example}, {
            "asset": "asset:harbor-night/ambience", "kind": "sound.ambience", "state": "resolved",
            "file": "audio/a.wav", "tags": ["harbor", "night"], "by": "auto"})

    def test_the_three_forms_of_the_design(self) -> None:
        named = make_item("t:s", tags=("night",), ref=Ref(name="state:harbor_calm"))
        (row,) = entries(merge_rows({}, [outcome(named)]))
        self.assertEqual((row["name"], "file" in row), ("state:harbor_calm", False))
        (row,) = entries(merge_rows({}, [outcome()]))
        self.assertEqual(row, {"asset": "asset:harbor-night/ambience", "kind": "sound.ambience", "state": "missing"})
        (row,) = entries(merge_rows({}, [outcome(make_item("t:a"))]))
        self.assertEqual((row["state"], "file" in row, "by" in row), ("ambiguous", False, False))

    def test_the_account_is_in_the_row(self) -> None:
        (row,) = entries(merge_rows({}, [outcome(make_item("t:a", name="harbor", tags=("night",)))]))
        self.assertEqual(row["clio"], {"item": "t:a", "score": {
            "total": 12, "tags": [{"tag": "night", "points": 10, "from": "request"}],
            "name": {"match": "part", "parts": ["harbor"], "points": 2}}})

    def test_an_undecided_row_lists_the_best_candidates(self) -> None:
        items = [make_item(f"t:{n:02}", tags=("night",)) for n in range(12)]
        (row,) = entries(merge_rows({}, [outcome(*items)]))
        self.assertEqual((row["clio"]["why"], row["clio"]["candidate_count"]), ("tie", 12))
        self.assertEqual([c["item"] for c in row["clio"]["candidates"]], [i.id for i in items[:MAX_CANDIDATES]])

    def test_broken_rows_are_errors(self) -> None:
        good = {"asset": "asset:a", "state": "resolved", "file": "a.wav", "by": "human"}
        self.assertEqual(list(self.read(good)), ["asset:a"])
        for rows in (
            [good, good], [{**good, "state": "done"}], [{**good, "by": "me"}], [{**good, "name": "a"}],
            [{k: v for k, v in good.items() if k != "file"}], [{k: v for k, v in good.items() if k != "by"}],
            [{**good, "file": "../a.wav"}], [{**good, "file": "C:/a.wav"}], [{"state": "missing"}],
        ):
            with self.assertRaises(ClioError, msg=str(rows)):
                self.read(*rows)
        with self.assertRaises(ClioError):
            read_lock({"schema": "x", "entries": []}, "lock", Root(self.folder))

    def test_no_more_rows_than_ergo_reads(self) -> None:
        rows = self.read(*({"asset": f"asset:{n}", "state": "missing"} for n in range(MAX_ENTRIES + 1)))
        with self.assertRaisesRegex(ClioError, "4096"):
            lock_bytes(rows, {})


class Kept(TempFolder):
    def merge(self, old_row, *items):
        old = read_lock({"schema": SCHEMA, "entries": [old_row]}, "lock", Root(self.folder))
        return entries(merge_rows(old, [outcome(*items)]))

    def test_rows_of_a_person_or_an_ai_stay_to_the_letter(self) -> None:
        better = make_item("t:a", tags=("night",))
        for by in ("human", "ai"):
            for state, more in (("resolved", {"name": "state:x"}), ("missing", {}), ("ambiguous", {})):
                row = {"state": state, "by": by, **more, "asset": "asset:harbor-night/ambience", "mine": 1.0}
                (kept,) = self.merge(row, better)
                self.assertEqual(list(kept.items()), list(row.items()))

    def test_a_kept_row_stays_when_nothing_asks_for_it(self) -> None:
        row = {"asset": "asset:old", "state": "resolved", "by": "human", "file": "a.wav"}
        self.assertEqual([r["asset"] for r in self.merge(row)], ["asset:harbor-night/ambience", "asset:old"])

    def test_automatic_rows_follow_the_depot(self) -> None:
        row = {"asset": "asset:harbor-night/ambience", "state": "resolved", "by": "auto", "file": "old.wav"}
        self.assertEqual(self.merge(row, make_item("t:a", tags=("night",)))[0]["file"], "t/a.wav")
        self.assertEqual(self.merge(row)[0]["state"], "missing")
        undecided = {"asset": "asset:harbor-night/ambience", "state": "missing"}
        self.assertEqual(self.merge(undecided, make_item("t:a", tags=("night",)))[0]["state"], "resolved")
        gone = {"asset": "asset:old", "state": "resolved", "by": "auto", "file": "a.wav"}
        self.assertEqual([r["asset"] for r in self.merge(gone)], ["asset:harbor-night/ambience"])
