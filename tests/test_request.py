import unittest

from src.common.errors import ClioError
from src.common.fields import Fields
from src.project.kinds import default_kinds
from src.request.asset_request import load_requests, read_request
from tests.helpers import VOCABULARY, TempFolder, request_json, write_json

# The example of the integrated design, 4.2.
FROM_THE_DESIGN = {
    "schema": "clio-asset-request-v1",
    "id": "harbor-night/ambience",
    "kind": "sound.ambience",
    "intent": "夜の港の環境音。波と、遠くの船のエンジン",
    "tags": {"must": ["outdoor", "harbor"], "want": ["quiet", "night", "waves"]},
    "constraints": {"loop": True, "min_seconds": 20, "license": ["owned", "cc0"]},
    "bind": {"channel": "sound", "key": "ambience.bed"},
    "evidence": ["shots/001840.png"],
    "origin": "vlm",
}


class Read(unittest.TestCase):
    def read(self, value, findings=None):
        return read_request(
            Fields(value, "r"), default_kinds(), VOCABULARY, findings if findings is not None else []
        )

    def test_reads_the_example_of_the_design_without_a_word(self) -> None:
        findings: list = []
        request = self.read(FROM_THE_DESIGN, findings)
        self.assertEqual(findings, [])
        self.assertEqual(request.asset, "asset:harbor-night/ambience")
        self.assertEqual((request.must, request.want), (("outdoor", "harbor"), ("quiet", "night", "waves")))
        self.assertEqual(request.constraints.license, {"owned", "cc0"})

    def test_other_spellings_become_the_tag(self) -> None:
        request = self.read(request_json(tags={"must": ["港", "Port"], "want": ["ＮＩＧＨＴ"]}))
        self.assertEqual((request.must, request.want), (("harbor",), ("night",)))

    def test_a_wanted_tag_outside_the_vocabulary_is_told(self) -> None:
        findings: list = []
        request = self.read(request_json(tags={"want": ["night", "nihgt"]}), findings)
        self.assertEqual((request.want, [f.code for f in findings]), (("night",), ["tag-unknown"]))

    def test_errors(self) -> None:
        for more, message in (
            ({"schema": "x"}, "schema"),
            ({"kind": "sound.ambiance"}, "kind"),
            ({"tags": {"must": ["harbour"]}}, "vocabulary"),
            ({"tags": {"should": []}}, "should"),
            ({"constraints": {"min_second": 3}}, "min_second"),
            ({"constraints": {"min_seconds": 9, "max_seconds": 3}}, "more than"),
            ({"constraints": {"loop": 1}}, "loop"),
            ({"evidence": ["../a.png"]}, "inside"),
            ({"id": "Harbor"}, "id"),
            ({"id": "a//b"}, "id"),
            ({"id": "../a"}, "id"),
            ({"id": "a" * 201}, "id"),
        ):
            with self.assertRaisesRegex(ClioError, message, msg=str(more)):
                self.read(request_json(**more))


class Load(TempFolder):
    def load(self):
        return load_requests(self.folder, default_kinds(), VOCABULARY)[0]

    def test_reads_every_file_by_the_id_inside(self) -> None:
        write_json(self.folder / "z__b.asset.json", request_json("a/b"))
        write_json(self.folder / "deep" / "x.json", request_json("c"))
        self.assertEqual(list(self.load()), ["a/b", "c"])

    def test_two_files_with_one_id(self) -> None:
        write_json(self.folder / "1.json", request_json("a"))
        write_json(self.folder / "2.json", request_json("a"))
        with self.assertRaisesRegex(ClioError, "another file"):
            self.load()

    def test_no_folder(self) -> None:
        with self.assertRaisesRegex(ClioError, "does not exist"):
            load_requests(self.folder / "none", default_kinds(), VOCABULARY)
