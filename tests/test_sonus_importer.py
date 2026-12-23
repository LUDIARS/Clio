"""C-7, C-8: events, states, snapshots and buses, which have no file of their own."""

from src.common.errors import ClioError
from src.importer.sonus import collect
from tests.helpers import write_json
from tests.test_folder_importer import SourceFolder
from tests.wav_maker import wav_bytes


def guid(number: int) -> str:
    return f"c1100000-0000-4000-8000-{number:012x}"


class Sonus(SourceFolder):
    type = "sonus"

    def setUp(self) -> None:
        super().setUp()
        self.sonus = self.folder / "sonus"
        self.count = 0
        self.object("project", "Test")
        self.object("bus", "Master", master=True)

    def object(self, object_type: str, name: str, **more) -> str:
        """Writes one object and gives its guid."""
        self.count += 1
        file = f"{object_type}/{name.replace('/', '_')}.json"
        write_json(self.sonus / file, {"type": object_type, "guid": guid(self.count), "name": name, **more})
        return guid(self.count)

    def collect(self, **source):
        return collect(*self.make(path="sonus", **source))

    def drafts(self, **source):
        out = self.collect(**source)
        self.assertEqual(out.findings, [])
        return {draft.key: draft for draft in out.drafts}

    def asset(self, name: str, seconds: float, **more) -> str:
        (self.sonus / "audio").mkdir(exist_ok=True)
        (self.sonus / "audio" / f"{name}.wav").write_bytes(wav_bytes(seconds))
        return self.object("asset", name, file=f"audio/{name}.wav", **more)

    def test_every_sort_of_thing_becomes_a_draft(self) -> None:
        self.object("playlist", "PL")
        self.object("event", "SE/Horn", tracks=[])
        self.object("event", "Music/Harbor", music={"states": [
            {"name": "harbor_calm", "playlist": "PL", "notes": "夜"}, {"name": "harbor_bright", "playlist": "PL"}]})
        self.object("snapshot", "NightQuiet", notes={"any": "thing"})
        self.object("category", "SE")
        self.object("ducking", "D")
        got = self.drafts()
        self.assertEqual(
            {key: (d.kind, d.ref.name, d.ref.file) for key, d in got.items()},
            {
                "event:Music/Harbor": ("sound.music_event", "event:Music/Harbor", None),
                "event:SE/Horn": ("sound.sfx", "event:SE/Horn", None),
                "state:Music/Harbor/harbor_calm": ("sound.music", "state:harbor_calm", None),
                "state:Music/Harbor/harbor_bright": ("sound.music", "state:harbor_bright", None),
                "snapshot:NightQuiet": ("sound.snapshot", "snapshot:NightQuiet", None),
                "bus:Master": ("sound.bus", "bus:Master", None),
            },
        )
        self.assertEqual(got["state:Music/Harbor/harbor_calm"].attributes,
                         {"event": "Music/Harbor", "loop": True, "description": "夜"})
        self.assertNotIn("description", got["snapshot:NightQuiet"].attributes)

    def test_a_reference_is_a_guid_or_a_name(self) -> None:
        bus = self.object("bus", "Ambience", parent="Master")
        self.object("event", "A", bus="{" + bus.upper() + "}")
        self.object("event", "B", bus="Ambience")
        self.object("event", "C", bus="Master")
        got = self.drafts(kinds=[{"match": {"bus": "Amb*"}, "kind": "sound.ambience"}])
        self.assertEqual([got[f"event:{n}"].kind for n in "ABC"], ["sound.ambience", "sound.ambience", "sound.sfx"])

    def test_length_and_loop_of_an_event(self) -> None:
        self.asset("a", 2)
        self.object("asset", "voice", languages={"ja": "audio/a.wav"})
        clip = {"asset": "a"}
        for name, clips, expected in (
            ("once", [clip], {"loop": False, "seconds": 2.0}),
            ("three", [{**clip, "loopCount": 3}], {"loop": False, "seconds": 6.0}),
            ("endless", [{**clip, "loopCount": 0}], {"loop": True, "seconds": 2.0}),
            ("choice", [clip, clip], {"loop": False}),
            ("pitched", [{**clip, "pitchCents": 100}], {"loop": False}),
            ("nested", [{"event": "once"}], {}),
            ("synth", [{"synth": {"kind": "noise"}}], {}),
            ("mixed", [{"event": "once"}, {**clip, "loopCount": 0}], {"loop": True}),
            ("spoken", [{"asset": "voice"}], {"loop": False}),
            ("empty", [], {}),
        ):
            self.object("event", name, tracks=[{"clips": clips}])
            attributes = dict(self.drafts()[f"event:{name}"].attributes)
            attributes.pop("guid")
            self.assertEqual(attributes, expected, name)

    def test_a_playlist_that_ends_is_not_a_loop(self) -> None:
        self.object("playlist", "PL", loopCount=1)
        self.object("event", "M", music={"states": [{"name": "s", "playlist": "PL"}]})
        self.assertIs(self.drafts()["state:M/s"].attributes["loop"], False)

    def test_broken_objects_are_told_and_the_others_kept(self) -> None:
        self.object("event", "no-bus", bus="Nowhere")
        self.object("event", "no-asset", tracks=[{"clips": [{"asset": "none"}]}])
        self.object("event", "no-playlist", music={"states": [{"name": "s", "playlist": "none"}]})
        self.object("asset", "out", file="../../secret.wav")
        self.object("event", "outside", tracks=[{"clips": [{"asset": "out"}]}])
        self.object("event", "good")
        write_json(self.sonus / "x" / "same_name.json", {"type": "event", "guid": guid(900), "name": "good"})
        write_json(self.sonus / "x" / "ids.json", {"ids": []})
        (self.sonus / "x" / "bad.json").write_text("{")
        out = self.collect()
        self.assertEqual([d.key for d in out.drafts], ["event:good", "bus:Master"])
        messages = " ".join(str(f) for f in out.findings)
        for part in ("unknown bus 'Nowhere'", "unknown asset 'none'", "unknown playlist 'none'",
                     "'../../secret.wav' is not a path inside", "same event name", "'type' is missing", "bad.json"):
            self.assertIn(part, messages)
        self.assertEqual(len(out.findings), 7)

    def test_built_files_can_be_left_out(self) -> None:
        write_json(self.sonus / "build" / "ids.json", {"ids": []})
        self.assertEqual(self.collect(exclude=["build/*"]).findings, [])

    def test_the_folder_must_exist(self) -> None:
        with self.assertRaisesRegex(ClioError, "not a folder"):
            collect(*self.make(path="none"))
