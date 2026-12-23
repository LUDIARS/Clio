import os
import unittest

from src.common.errors import ClioError
from src.common.json_io import read_json
from src.common.paths import Root, is_contained_relative_path
from tests.helpers import TempFolder


class ContainedPath(unittest.TestCase):
    def test_accepts_paths_inside(self) -> None:
        for path in ("a.wav", "audio/a.wav", "音/夜 の港.wav", "a..b/c.", "a" * 512):
            self.assertTrue(is_contained_relative_path(path), path)

    def test_refuses_everything_that_could_leave(self) -> None:
        for path in (
            "", "/a", "a/", "a//b", ".", "..", "../a", "a/../b", "a/./b", "C:/a", "a\\b", "..\\a",
            "a\nb", "a\0b", "a" * 513, "港" * 171,
        ):
            self.assertFalse(is_contained_relative_path(path), repr(path))


class RootFolder(TempFolder):
    def test_gives_the_file_below_the_folder(self) -> None:
        self.assertEqual(Root(self.folder).resolve("a/b.wav", "x"), self.folder / "a" / "b.wav")

    def test_refuses_a_path_outside(self) -> None:
        with self.assertRaisesRegex(ClioError, "not a path inside"):
            Root(self.folder).resolve("../a.wav", "x")

    @unittest.skipIf(os.name == "nt", "making links needs a privilege on Windows")
    def test_refuses_a_link_that_leads_outside(self) -> None:
        inside = self.folder / "inside"
        inside.mkdir()
        (self.folder / "secret.wav").write_bytes(b"x")
        (inside / "link.wav").symlink_to(self.folder / "secret.wav")
        with self.assertRaisesRegex(ClioError, "resolves outside"):
            Root(inside).resolve("link.wav", "x")

    @unittest.skipIf(os.name == "nt", "making links needs a privilege on Windows")
    def test_a_link_in_a_circle_is_an_error(self) -> None:
        (self.folder / "loop").symlink_to(self.folder / "loop")
        with self.assertRaises(ClioError):
            # Whether resolving or reading notices it depends on the version of Python.
            read_json(Root(self.folder).resolve("loop/a.json", "x"), "x")
