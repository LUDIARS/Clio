import unittest
from pathlib import Path

from src.common.errors import ClioError
from src.common.fields import Fields
from src.common.json_io import content_hash, parse_json, pretty_bytes, read_json, write_if_changed
from tests.helpers import TempFolder


class Parse(unittest.TestCase):
    def test_skips_a_byte_order_mark(self) -> None:
        self.assertEqual(parse_json(b'\xef\xbb\xbf{"a": 1}', "x"), {"a": 1})

    def test_reads_escaped_letters(self) -> None:
        self.assertEqual(parse_json(b'"\\u6e2f\\ud83d\\ude00"', "x"), "港😀")

    def test_refuses_what_is_not_strict_json(self) -> None:
        for data in (b"{", b'{"a":1,"a":2}', b'{"a":NaN}', b"[Infinity]", b'"\xff"', b'"\\ud83d"', b"", b"[" * 200000):
            with self.assertRaises(ClioError, msg=data[:20]):
                parse_json(data, "x")

    def test_a_missing_file_is_an_error(self) -> None:
        with self.assertRaisesRegex(ClioError, "cannot be read"):
            read_json(Path("no-such-folder") / "nothing.json", "nothing.json")


class Write(TempFolder):
    def test_bytes_are_utf8_with_lf(self) -> None:
        self.assertEqual(pretty_bytes({"b": "港", "a": []}), '{\n  "b": "港",\n  "a": []\n}\n'.encode())

    def test_the_hash_ignores_the_order_of_members(self) -> None:
        self.assertEqual(content_hash({"a": 1, "b": 2}), content_hash({"b": 2, "a": 1}))
        self.assertNotEqual(content_hash([1, 2]), content_hash([2, 1]))

    def test_an_unchanged_file_is_not_written(self) -> None:
        path = self.folder / "new" / "a.json"
        self.assertTrue(write_if_changed(path, b"1", "a"))
        before = path.stat().st_mtime_ns
        self.assertFalse(write_if_changed(path, b"1", "a"))
        self.assertEqual(path.stat().st_mtime_ns, before)
        self.assertTrue(write_if_changed(path, b"2", "a"))
        self.assertEqual([p.name for p in path.parent.iterdir()], ["a.json"])

    def test_a_folder_in_the_way_is_an_error(self) -> None:
        (self.folder / "a.json").mkdir()
        with self.assertRaisesRegex(ClioError, "cannot be written"):
            write_if_changed(self.folder / "a.json", b"1", "a")
        self.assertEqual([p.name for p in self.folder.iterdir()], ["a.json"])


class Members(unittest.TestCase):
    def test_wrong_types_name_the_member(self) -> None:
        fields = Fields({"s": 1, "b": "yes", "n": True, "l": ["a", 1], "e": " ", "neg": -1}, "file")
        for read in (
            lambda: fields.string("s"), lambda: fields.string("e"), lambda: fields.string("gone"),
            lambda: fields.boolean("b"), lambda: fields.number("n"), lambda: fields.number("neg"),
            lambda: fields.strings("l"), lambda: fields.object("s"), lambda: fields.objects("s"),
            lambda: fields.only(["s"]), lambda: fields.schema("x"),
        ):
            with self.assertRaisesRegex(ClioError, "file"):
                read()

    def test_null_is_not_the_same_as_absent(self) -> None:
        with self.assertRaises(ClioError):
            Fields({"a": None}, "file").string("a", None)
        self.assertIsNone(Fields({}, "file").string("a", None))
