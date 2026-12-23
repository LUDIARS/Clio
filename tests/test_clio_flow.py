"""From the sources to the lock file, on the example. C-6, C-7, C-9, C-13."""

import ast
import os
import shutil
import socket
from unittest import mock

from src.adapter.base import WantedTag
from src.common.errors import ClioError
from tests.helpers import EXAMPLE, REPOSITORY, ExampleProject, read_json_file, write_json

GENERATED = ("clio/depot.json", "situation/assets.lock.json")
NETWORK_MODULES = {"socket", "ssl", "http", "urllib", "asyncio", "ftplib", "smtplib", "xmlrpc", "socketserver"}


class Flow(ExampleProject):
    def rebuild(self) -> None:
        """Everything again from the sources; only the row a person chose is there before."""
        (self.root / "clio" / "depot.json").unlink()
        lock = read_json_file(self.lock_file)
        write_json(self.lock_file, {"schema": lock["schema"], "entries": [
            row for row in lock["entries"] if row.get("by") == "human"]})
        clio = self.clio()
        _, findings = clio.import_assets()
        findings += clio.tag(self.root / "clio" / "look_tags.json")
        self.assertEqual(findings, [])
        clio.write_lock(clio.resolve())

    def test_the_example_comes_out_byte_for_byte(self) -> None:
        self.rebuild()
        for name in GENERATED:
            self.assertEqual((self.root / name).read_bytes(), (EXAMPLE / name).read_bytes(), name)

    def test_what_the_example_shows(self) -> None:
        rows = self.rows()
        self.assertEqual({asset: row["state"] for asset, row in rows.items()}, {
            "asset:ferry/horn": "resolved",
            "asset:harbor-night/ambience": "resolved",
            "asset:harbor-night/crane": "missing",
            "asset:harbor-night/look": "resolved",
            "asset:harbor-night/mix": "resolved",
            "asset:harbor-night/music": "resolved",
            "asset:rain/loop": "ambiguous",
        })
        self.assertEqual(rows["asset:harbor-night/ambience"]["file"], "audio/harbor_night_waves.wav")
        self.assertEqual(rows["asset:harbor-night/music"]["name"], "state:harbor_calm")
        self.assertEqual(rows["asset:harbor-night/mix"]["name"], "snapshot:NightQuiet")

    def test_the_order_of_files_on_disk_does_not_matter(self) -> None:
        real_walk, real_rglob = os.walk, type(self.root).rglob

        def walk_backwards(top, *args, **kwargs):
            for parent, folders, files in real_walk(top, *args, **kwargs):
                folders.sort(reverse=True)
                files.sort(reverse=True)
                yield parent, folders, files

        with mock.patch("os.walk", walk_backwards), mock.patch.object(
            type(self.root), "rglob", lambda path, glob: reversed(sorted(real_rglob(path, glob)))
        ):
            self.rebuild()
        self.assertEqual(self.lock_file.read_bytes(), (EXAMPLE / GENERATED[1]).read_bytes())

    def test_resolving_twice_changes_nothing(self) -> None:
        clio = self.clio()
        self.assertFalse(clio.write_lock(clio.resolve()))

    def test_the_place_of_the_project_is_not_in_the_files(self) -> None:
        moved = self.folder / "somewhere else"
        shutil.move(self.root, moved)
        self.root, self.lock_file = moved, moved / "situation" / "assets.lock.json"
        self.project_file = moved / "clio.project.json"
        self.rebuild()
        self.assertEqual(self.lock_file.read_bytes(), (EXAMPLE / GENERATED[1]).read_bytes())

    def test_an_automatic_row_changes_with_the_depot_and_a_human_one_does_not(self) -> None:
        for name in ("harbor_night_waves.wav", "ferry_horn.wav"):
            (self.root / "assets" / "audio" / name).unlink()
        self.clio().import_assets()
        rows = self.resolve()
        # The daytime market has waves too, but a sound for the night is not chosen on that alone.
        ambience = rows["asset:harbor-night/ambience"]
        self.assertEqual((ambience["state"], ambience["clio"]["why"]), ("ambiguous", "below_threshold"))
        self.assertEqual(ambience["clio"]["candidates"][0]["file"], "audio/harbor_day_market.wav")
        self.assertEqual(rows["asset:ferry/horn"], {
            "asset": "asset:ferry/horn", "kind": "sound.se", "state": "resolved",
            "file": "audio/ferry_horn.wav", "tags": ["ferry"], "by": "human"})

    def test_the_tags_of_a_person_survive_an_import(self) -> None:
        batch = self.folder / "batch.json"
        item = "audio:audio/rain_soft.wav"
        write_json(batch, {"schema": "clio-tag-batch-v1", "by": "human", "items": [{"id": item, "tags": ["quiet"]}]})
        self.edit(self.project_file, lambda p: p.update(threshold=10))
        clio = self.clio()
        clio.tag(batch)
        clio.import_assets()
        self.assertIn("quiet", clio.depot().get(item).tag_names())
        self.assertEqual(self.resolve()["asset:rain/loop"]["file"], "audio/rain_soft.wav")

    def test_the_taste_of_a_game_gives_points_and_is_named(self) -> None:
        class Taste:
            def wanted_tags(self, request):
                return [WantedTag("loop", "taste")]

        row = self.clio(Taste()).resolve().rows["asset:rain/loop"].raw
        self.assertEqual(row["clio"]["candidates"][0]["score"]["tags"],
                         [{"tag": "loop", "points": 10, "from": "taste"}])

    def test_nothing_goes_to_the_network(self) -> None:
        def refuse(*args, **kwargs):
            raise AssertionError("the network was used")

        with mock.patch.object(socket, "socket", refuse), mock.patch.object(socket, "getaddrinfo", refuse):
            self.rebuild()
            self.clio().shortages("shots")
            self.clio().check()

    def test_no_code_here_can_reach_the_network(self) -> None:
        for path in (REPOSITORY / "src").rglob("*.py"):
            if "network" in path.relative_to(REPOSITORY / "src").parts:
                continue  # the P2P transfer, which this part does not use
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
                for name in names:
                    self.assertNotIn(name.split(".")[0], NETWORK_MODULES, path.name)
                    self.assertFalse(name.startswith("src.network"), path.name)

    def test_a_path_outside_stops_everything_and_nothing_is_written(self) -> None:
        depot = self.root / "clio" / "depot.json"
        good = self.lock_file.read_bytes()
        self.edit(depot, lambda d: d["items"][0].update(ref={"file": "../clio.project.json"}))
        with self.assertRaisesRegex(ClioError, "not a path inside"):
            self.clio().resolve()
        shutil.copy(EXAMPLE / "clio" / "depot.json", depot)
        self.edit(self.lock_file, lambda d: d["entries"][0].update(file="../../x"))
        with self.assertRaisesRegex(ClioError, "not a path inside"):
            self.resolve()
        self.lock_file.write_bytes(good)
        self.edit(self.requests / "rain__loop.asset.json", lambda r: r.update(kind="sound.rain"))
        with self.assertRaises(ClioError):
            self.resolve()
        self.assertEqual(self.lock_file.read_bytes(), good)
