import json
import subprocess
import sys

from tests.helpers import REPOSITORY, ExampleProject


class Commands(ExampleProject):
    def run_clio(self, command: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "src.cli", command, "--project", str(self.project_file), *args],
            cwd=REPOSITORY, capture_output=True, encoding="utf-8", timeout=60,
        )

    def test_the_whole_way(self) -> None:
        before = self.lock_file.read_bytes()
        for command, *args in (
            ("import",), ("import", "--source", "audio"),
            ("tag", "--file", str(self.root / "clio" / "look_tags.json")), ("resolve",), ("check",),
        ):
            done = self.run_clio(command, *args)
            self.assertEqual((done.returncode, done.stdout), (0, ""), done.stderr)
        self.assertEqual(self.lock_file.read_bytes(), before)

    def test_dry_run_prints_and_does_not_write(self) -> None:
        self.lock_file.unlink()
        done = self.run_clio("resolve", "--dry-run")
        self.assertEqual(done.returncode, 0)
        self.assertEqual(len(json.loads(done.stdout)["entries"]), 7)
        self.assertFalse(self.lock_file.exists())

    def test_shortages_hide_the_pictures_unless_asked(self) -> None:
        self.assertNotIn(".png", self.run_clio("shortages").stdout)
        out = self.folder / "s.json"
        done = self.run_clio("shortages", "--audience", "shots", "--out", str(out))
        self.assertEqual((done.returncode, done.stdout), (0, ""))
        self.assertIn("shots/001840.png", out.read_text(encoding="utf-8"))

    def test_exit_codes(self) -> None:
        self.assertEqual(self.run_clio("resolve", "--fast").returncode, 2)
        self.assertEqual(self.run_clio("import", "--source", "none").returncode, 1)
        (self.root / "assets" / "audio" / "bad.wav").write_bytes(b"x")
        done = self.run_clio("import")
        self.assertEqual(done.returncode, 1)
        self.assertIn("error: audio/bad.wav: is not a WAV file", done.stderr)
        (self.root / "clio" / "vocabulary.json").write_text("{")
        done = self.run_clio("check")
        self.assertEqual(done.returncode, 1)
        self.assertNotIn("Traceback", done.stderr)
