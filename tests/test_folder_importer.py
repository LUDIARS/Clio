import os
import unittest

from src.common.errors import ClioError
from src.importer.folder import collect
from src.project.project import load_project
from tests.helpers import TempFolder, write_json
from tests.wav_maker import wav_bytes

NOTE = {"schema": "clio-asset-note-v1"}


class SourceFolder(TempFolder):
    """A project with one source. `make` writes the project file."""

    type = "folder"

    def setUp(self) -> None:
        super().setUp()
        self.assets = self.folder / "assets"
        self.assets.mkdir()

    def put(self, path: str, data: bytes = b"x") -> None:
        file = self.assets / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)

    def make(self, **source):
        write_json(self.folder / "p.json", {
            "schema": "clio-project-v1", "assets": "assets", "depot": "d.json", "vocabulary": "v.json",
            "requests": "r", "lock": "l.json", "licenses": ["owned"],
            "sources": [{"id": "s", "type": self.type, "path": "assets", **source}],
        })
        project = load_project(self.folder / "p.json")
        return project.sources[0], project


class Folder(SourceFolder):
    def collect(self, **source):
        return collect(*self.make(**{"kind": "sound.ambience", **source}))

    def test_reads_files_in_order_with_their_length(self) -> None:
        self.put("b.wav", wav_bytes(2, loop=True))
        self.put("a/c.ogg")
        self.put(".hidden/x.wav")
        self.put(".x.wav")
        out = self.collect()
        self.assertEqual([(d.key, d.name, d.ref.file) for d in out.drafts],
                         [("a/c.ogg", "c", "a/c.ogg"), ("b.wav", "b", "b.wav")])
        self.assertEqual([d.attributes for d in out.drafts], [{}, {"seconds": 2.0, "loop": True}])
        self.assertEqual(out.findings, [])

    def test_the_note_beside_a_file_says_more(self) -> None:
        self.put("a.ogg")
        write_json(self.assets / "a.ogg.clio.json", {
            **NOTE, "name": "Waves", "kind": "sound.sfx", "license": "cc0", "tags": ["night"],
            "description": "波", "loop": True, "seconds": 21})
        (draft,) = self.collect().drafts
        self.assertEqual((draft.name, draft.kind, draft.license, draft.tags), ("Waves", "sound.sfx", "cc0", ("night",)))
        self.assertEqual(draft.attributes, {"description": "波", "loop": True, "seconds": 21})

    def test_the_first_rule_that_matches_gives_the_kind(self) -> None:
        for name in ("se/horn.bin", "se/amb_x.bin", "z.bin"):
            self.put(name)
        rules = [{"match": {"path": "se/*", "name": "amb_*"}, "kind": "sound.ambience"},
                 {"match": {"path": "se/*"}, "kind": "sound.sfx"}]
        source, project = self.make(kinds=rules)
        out = collect(source, project)
        self.assertEqual([(d.name, d.kind) for d in out.drafts], [("amb_x", "sound.ambience"), ("horn", "sound.sfx")])
        self.assertEqual([(f.code, f.where) for f in out.findings], [("kind-unknown", "z.bin")])

    def test_include_and_exclude(self) -> None:
        for name in ("a.wav.bak", "b.bin", "tmp/c.bin"):
            self.put(name)
        out = self.collect(include=["*.bin"], exclude=["tmp/*"])
        self.assertEqual([d.key for d in out.drafts], ["b.bin"])

    def test_a_broken_file_does_not_stop_the_others(self) -> None:
        self.put("bad.wav", b"RIFF")
        self.put("bad_note.bin")
        write_json(self.assets / "bad_note.bin.clio.json", {**NOTE, "secnods": 1})
        self.put("good.wav", wav_bytes(1))
        out = self.collect()
        self.assertEqual([d.key for d in out.drafts], ["good.wav"])
        self.assertEqual([(f.severity, f.where) for f in out.findings],
                         [("error", "bad.wav"), ("error", "bad_note.bin.clio.json")])

    @unittest.skipIf(os.name == "nt", "making links needs a privilege on Windows")
    def test_links_out_of_the_asset_folder_are_not_read(self) -> None:
        (self.folder / "secret").mkdir()
        (self.folder / "secret" / "s.bin").write_bytes(b"s")
        write_json(self.folder / "secret" / "note.json", {**NOTE, "name": "leaked"})
        (self.assets / "link.bin").symlink_to(self.folder / "secret" / "s.bin")
        (self.assets / "dir").symlink_to(self.folder / "secret")
        self.put("a.bin")
        (self.assets / "a.bin.clio.json").symlink_to(self.folder / "secret" / "note.json")
        out = self.collect()
        self.assertEqual(out.drafts, [])
        self.assertEqual([(f.code, f.where) for f in out.findings],
                         [("path-outside", "link.bin"), ("asset-unreadable", "a.bin.clio.json")])

    def test_wrong_settings_stop_the_import(self) -> None:
        (self.folder / "elsewhere").mkdir()
        for source in ({"path": "none"}, {"path": "../x"}, {"path": "elsewhere"}, {"kind": "sound.x"},
                       {"kidn": "sound.sfx"}, {"kinds": [{"match": {}, "kind": "sound.sfx"}]},
                       {"kinds": [{"match": {"bus": "x"}, "kind": "sound.sfx"}]}):
            with self.assertRaises(ClioError, msg=str(source)):
                self.collect(**source)
