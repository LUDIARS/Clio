"""C-12: every missing row, and no picture path for someone who may not see the pictures."""

import json
import unittest

from src.common.errors import ClioError
from src.shortage.redact import PLACEHOLDER, Redactor
from tests.helpers import ExampleProject


class Redact(unittest.TestCase):
    def test_takes_out_paths_wherever_they_are(self) -> None:
        redactor = Redactor(["shots/001840.png", "画面/夜 の港.PNG", "shots/frame12"])
        for text in (
            "shots/001840.png を見て", "見本は001840.pngです", "画面/夜 の港.PNG", "see shots/frame12",
            "C:\\work\\shots\\x.JPG", "other/unknown.webp", "clip.mp4、x",
        ):
            clean = redactor.clean(text)
            self.assertIn(PLACEHOLDER, clean)
            redactor.verify(clean)
            for part in ("shots", "001840", "夜 の港", "frame12", ".JPG", ".webp", "mp4"):
                self.assertNotIn(part, clean)

    def test_leaves_other_text_alone(self) -> None:
        redactor = Redactor(["shots/night"])
        value = {"intent": "夜の波。3.5 秒", "tags": ["night"], "n": 2, "ok": True}
        self.assertEqual(redactor.clean(value), value)

    def test_verify_refuses_what_is_left(self) -> None:
        with self.assertRaises(ClioError):
            Redactor([]).verify('"a.png"')


class Shortages(ExampleProject):
    def shortages(self, audience: str) -> dict:
        return json.loads(self.clio().shortages(audience))

    def test_all_the_missing_rows_and_only_those(self) -> None:
        self.edit(self.requests / "harbor-night__look.asset.json", lambda r: r["tags"].update(must=["dawn"]))
        self.edit(self.requests / "rain__loop.asset.json", lambda r: r.update(constraints={"min_seconds": 900}))
        self.resolve()
        self.edit(self.lock_file, lambda d: d["entries"].append({"asset": "asset:old", "state": "missing", "by": "human"}))
        missing = sorted(asset for asset, row in self.rows().items() if row["state"] == "missing")
        self.assertEqual(len(missing), 4)
        for audience in ("text", "shots"):
            got = self.shortages(audience)["shortages"]
            self.assertEqual([entry["asset"] for entry in got], missing)
            self.assertEqual({entry["asset"]: entry["maker"] for entry in got}, {
                "asset:harbor-night/crane": "sound_synthesis", "asset:harbor-night/look": "look_tuning",
                "asset:rain/loop": "sound_synthesis", "asset:old": "human"})
            self.assertTrue(got[-2]["request_gone"])

    def test_what_a_maker_needs_is_there(self) -> None:
        (entry,) = self.shortages("shots")["shortages"]
        self.assertEqual(entry["intent"], "遠くで動くクレーンのきしみ")
        self.assertEqual(entry["tags"], {"must": ["crane"], "want": ["night"]})
        self.assertEqual(entry["constraints"], {"loop": False, "max_seconds": 6})
        self.assertEqual(entry["used_in"], [{"situation": "harbor-night", "summary": "夜の港。人は 1 人、静か"}])
        self.assertEqual(entry["evidence"], ["shots/001840.png", "shots/001902.png"])
        self.assertEqual(entry["near"], [{"item": "sonus:event:SE/Gull", "reasons": ["has no tag crane"]}])

    def test_the_text_for_others_has_no_picture_path(self) -> None:
        crane = self.requests / "harbor-night__crane.asset.json"
        self.edit(crane, lambda r: r.update(intent="shots/001840.png の左のクレーン。001902.pngも"))
        situation = self.root / "situation" / "situations" / "harbor-night.situation.json"
        self.edit(situation, lambda s: s["describe"].update(summary="夜の港 (shots/000001.jpg)"))
        text = self.clio().shortages("text").decode()
        for part in ("shots", ".png", ".jpg", "001840", "001902", "near"):
            self.assertNotIn(part, text)
        (entry,) = json.loads(text)["shortages"]
        self.assertEqual(entry["evidence_withheld"], 2)
        self.assertIn("の左のクレーン", entry["intent"])
