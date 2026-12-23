from src.common.errors import ClioError
from src.project.kinds import default_kinds
from src.project.project import load_project
from tests.helpers import ExampleProject, TempFolder, write_json


class ProjectFile(TempFolder):
    def load(self, **more):
        (self.folder / "assets").mkdir(exist_ok=True)
        value = {"schema": "clio-project-v1", "assets": "assets", "depot": "d.json", "vocabulary": "v.json",
                 "requests": "r", "lock": "l.json", "licenses": ["owned"], **more}
        write_json(self.folder / "p.json", {k: v for k, v in value.items() if v is not None})
        return load_project(self.folder / "p.json")

    def test_defaults(self) -> None:
        project = self.load()
        self.assertEqual((project.threshold, project.situations, project.sources), (20, None, ()))
        self.assertEqual(project.lock, self.folder / "l.json")

    def test_a_game_can_add_kinds(self) -> None:
        kinds = self.load(kinds={"sound.se": {"maker": "sound_synthesis"}, "video.cut": {}}).kinds
        self.assertEqual((kinds.maker("sound.se"), kinds.maker("video.cut"), kinds.maker("sound.sfx")),
                         ("sound_synthesis", "human", "sound_synthesis"))
        self.assertNotIn("sound.se", default_kinds())

    def test_errors(self) -> None:
        source = {"id": "a", "type": "folder", "path": "assets"}
        for more in (
            {"assets": "none"}, {"assets": "../assets"}, {"lock": "../lock.json"}, {"depot": "/d.json"},
            {"licenses": None}, {"licenses": []}, {"licenses": ["owned", "unknown"]}, {"threshold": 0},
            {"treshold": 5}, {"kinds": {"Sound": {}}}, {"kinds": {"sound.x": {"maker": "nobody"}}},
            {"sources": [source, source]}, {"sources": [{**source, "id": "A b"}]}, {"schema": "x"},
        ):
            with self.assertRaises(ClioError, msg=str(more)):
                self.load(**more)


class Kinds(ExampleProject):
    def test_the_makers_of_the_design(self) -> None:
        kinds = default_kinds()
        for kind, maker in (
            ("sound.sfx", "sound_synthesis"), ("sound.ambience", "sound_synthesis"),
            ("look.preset", "look_tuning"), ("image.backdrop", "art_production"),
            ("vfx.effect", "art_production"), ("sound.music", "human"),
        ):
            self.assertEqual(kinds.maker(kind), maker)

    def test_an_unknown_source_type_is_an_error(self) -> None:
        self.edit(self.project_file, lambda p: p["sources"][0].update(type="cloud"))
        with self.assertRaisesRegex(ClioError, "cloud"):
            self.clio().import_assets()
