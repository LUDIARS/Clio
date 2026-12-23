from src.importer.look_preset import collect
from tests.helpers import write_json
from tests.test_folder_importer import NOTE, SourceFolder


class Look(SourceFolder):
    type = "look"

    def test_reads_presets(self) -> None:
        self.put("look/night.look", "\ufefflut=x\r\nexposure=-0.6\r\n\r\n".encode())
        self.put("look/night.png")
        write_json(self.assets / "look/night.look.clio.json", {**NOTE, "tags": ["night"]})
        out = collect(*self.make())
        (draft,) = out.drafts
        self.assertEqual((draft.kind, draft.name, draft.ref.file, draft.tags),
                         ("look.preset", "night", "look/night.look", ("night",)))
        self.assertEqual(draft.attributes, {"keys": ["exposure", "lut"]})
        self.assertEqual(out.findings, [])

    def test_a_broken_preset_is_told_and_left_out(self) -> None:
        for name, data in (("a", b""), ("b", b"exposure"), ("c", b"=1"), ("d", b"\xff=1"), ("e", b"x=1")):
            self.put(f"{name}.look", data)
        out = collect(*self.make())
        self.assertEqual([d.name for d in out.drafts], ["e"])
        self.assertEqual([f.where for f in out.findings], ["a.look", "b.look", "c.look", "d.look"])
