import unittest

from src.adapter.base import RequestAdapter, WantedTag, gather_wanted_tags
from src.adapter.situation import Need, Situation, SituationAdapter, load_situations
from src.common.errors import ClioError
from tests.helpers import VOCABULARY, TempFolder, make_request, write_json


def situation(name: str, *tags: str, asset: str = "asset:harbor/amb") -> Situation:
    return Situation(name, "", tags, (Need(asset, None),))


class Wanted(unittest.TestCase):
    def wanted(self, request, *situations: Situation):
        return gather_wanted_tags([RequestAdapter(), SituationAdapter(situations)], request)

    def test_the_tags_of_the_situation_are_added(self) -> None:
        got = self.wanted(make_request("harbor/amb", want=("waves",)), situation("s", "night", "waves"))
        self.assertEqual(got, (WantedTag("waves", "request"), WantedTag("night", "situation:s")))

    def test_only_what_all_the_situations_share(self) -> None:
        got = self.wanted(
            make_request("harbor/amb"), situation("d", "harbor", "day"), situation("n", "night", "harbor")
        )
        self.assertEqual(got, (WantedTag("harbor", "situation:d+n"),))

    def test_must_tags_give_no_points(self) -> None:
        request = make_request("harbor/amb", must=("harbor",))
        self.assertEqual(self.wanted(request, situation("s", "harbor")), ())

    def test_a_situation_that_does_not_need_the_asset_has_no_say(self) -> None:
        self.assertEqual(self.wanted(make_request("harbor/amb"), situation("s", "night", asset="asset:x")), ())

    def test_the_taste_of_a_game_is_one_more_adapter(self) -> None:
        class Taste:
            def wanted_tags(self, request):
                return [WantedTag("quiet", "taste"), WantedTag("waves", "taste")]

        got = gather_wanted_tags([RequestAdapter(), Taste()], make_request(want=("waves",)))
        self.assertEqual(got, (WantedTag("waves", "request"), WantedTag("quiet", "taste")))


class Load(TempFolder):
    def put(self, file: str, **more) -> None:
        write_json(self.folder / f"{file}.situation.json", {"schema": "ergo-situation-v1", "id": file, **more})

    def test_reads_describe_and_needs(self) -> None:
        self.put("b", describe={"summary": "夜", "tags": ["Night", "spooky"]},
                 needs=[{"id": "amb", "asset": "asset:x", "kind": "sound.ambience"}], channels={})
        self.put("a")
        (self.folder / "other.json").write_text("not read")
        found, findings = load_situations(self.folder, VOCABULARY)
        self.assertEqual([s.id for s in found], ["a", "b"])
        self.assertEqual((found[1].tags, found[1].needs), (("night",), (Need("asset:x", "sound.ambience"),)))
        self.assertEqual([f.code for f in findings], ["tag-unknown"])

    def test_problems_are_errors(self) -> None:
        with self.assertRaises(ClioError):
            load_situations(self.folder / "none", VOCABULARY)
        self.put("a", needs=[{"id": "amb"}])
        with self.assertRaisesRegex(ClioError, "asset"):
            load_situations(self.folder, VOCABULARY)
        self.put("a")
        write_json(self.folder / "z.situation.json", {"schema": "ergo-situation-v1", "id": "a"})
        with self.assertRaisesRegex(ClioError, "another file"):
            load_situations(self.folder, VOCABULARY)
