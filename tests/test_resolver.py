"""C-3, C-4: how points are counted, and when a thing is put in without asking."""

import unittest

from src.adapter.base import RequestAdapter, WantedTag, gather_wanted_tags
from src.depot.store import Depot
from src.resolver.engine import resolve_request
from src.resolver.score import score_item
from tests.helpers import make_item, make_request

LICENSES = frozenset({"owned"})


def total(item, *want: str, hint: str = "x") -> int:
    return score_item(item, tuple(WantedTag(tag, "request") for tag in want), hint).total


class Points(unittest.TestCase):
    def test_ten_for_each_wanted_tag(self) -> None:
        item = make_item(tags=("harbor", "night", "loop"))
        self.assertEqual(total(item, "harbor"), 10)
        self.assertEqual(total(item, "harbor", "night", "quiet"), 20)
        self.assertEqual(total(item, "quiet"), 0)

    def test_the_same_tag_from_two_taggers_counts_once(self) -> None:
        item = make_item(tags=("night",))
        both = make_item(tags=("night",), by="human").tags + item.tags
        self.assertEqual(total(make_item(tags=()), "night"), 0)
        self.assertEqual(score_item(type(item)(**{**item.__dict__, "tags": both}),
                                    (WantedTag("night", "request"),), "x").total, 10)

    def test_a_tag_repeated_in_the_request_counts_once(self) -> None:
        request = make_request(want=("night", "Night", "夜", "ｎｉｇｈｔ", "night"))
        wanted = gather_wanted_tags([RequestAdapter()], request)
        self.assertEqual(wanted, (WantedTag("night", "request"),))
        self.assertEqual(score_item(make_item(tags=("night",)), wanted, "x").total, 10)

    def test_the_whole_name_is_five(self) -> None:
        for name in ("harbor-night ambience", "Harbor_Night.Ambience", "harbor-night/ambience"):
            self.assertEqual(total(make_item(name=name), hint="harbor-night/ambience"), 5, name)

    def test_a_part_of_the_name_is_two_each(self) -> None:
        hint = "harbor-night/ambience"
        self.assertEqual(total(make_item(name="harbor_loop"), hint=hint), 2)
        self.assertEqual(total(make_item(name="night at the HARBOR"), hint=hint), 4)
        self.assertEqual(total(make_item(name="rain"), hint=hint), 0)

    def test_a_part_repeated_in_the_hint_counts_once(self) -> None:
        self.assertEqual(total(make_item(name="rain_b"), hint="rain/rain"), 2)

    def test_a_single_letter_is_not_a_part(self) -> None:
        self.assertEqual(total(make_item(name="alarm"), hint="a/b"), 0)

    def test_the_account_adds_up(self) -> None:
        score = score_item(
            make_item(name="harbor_loop", tags=("night", "waves")),
            (WantedTag("night", "request"), WantedTag("waves", "situation:s")),
            "harbor/x",
        )
        self.assertEqual(
            score.to_json(),
            {
                "total": 22,
                "tags": [
                    {"tag": "night", "points": 10, "from": "request"},
                    {"tag": "waves", "points": 10, "from": "situation:s"},
                ],
                "name": {"match": "part", "parts": ["harbor"], "points": 2},
            },
        )


class States(unittest.TestCase):
    def resolve(self, *items, want=("night", "quiet"), threshold: float = 10, **request):
        asked = make_request("x/y", want=want, **request)
        wanted = gather_wanted_tags([RequestAdapter()], asked)
        return resolve_request(asked, Depot(items), wanted, LICENSES, threshold)

    def test_a_single_best_over_the_threshold_goes_in(self) -> None:
        out = self.resolve(make_item("t:a", tags=("night",)), make_item("t:b", tags=("night", "quiet")))
        self.assertEqual((out.state, out.chosen.item.id, out.why), ("resolved", "t:b", None))

    def test_exactly_the_threshold_is_enough(self) -> None:
        one = make_item(tags=("night",))
        self.assertEqual(self.resolve(one, threshold=10).state, "resolved")
        below = self.resolve(one, threshold=11)
        self.assertEqual((below.state, below.why, below.chosen), ("ambiguous", "below_threshold", None))

    def test_a_tie_is_left_to_a_person(self) -> None:
        out = self.resolve(make_item("t:b", tags=("night",)), make_item("t:a", tags=("quiet",)))
        self.assertEqual((out.state, out.why, out.chosen), ("ambiguous", "tie", None))
        self.assertEqual([c.item.id for c in out.candidates], ["t:a", "t:b"])

    def test_a_tie_further_down_does_not_matter(self) -> None:
        out = self.resolve(
            make_item("t:a", tags=("night",)), make_item("t:b", tags=("night",)),
            make_item("t:c", tags=("night", "quiet")),
        )
        self.assertEqual(out.chosen.item.id, "t:c")

    def test_the_only_candidate_with_no_points_is_not_put_in(self) -> None:
        self.assertEqual(self.resolve(make_item(), want=()).why, "below_threshold")

    def test_nothing_in_range_is_missing(self) -> None:
        self.assertEqual(self.resolve().state, "missing")
        out = self.resolve(make_item(tags=("night", "quiet")), constraints={"loop": False})
        self.assertEqual((out.state, len(out.rejected)), ("missing", 1))

    def test_a_thing_made_on_request_waits_for_a_person(self) -> None:
        made = make_item("produced:a", tags=("night", "quiet"), source="produced")
        self.assertEqual(self.resolve(made).why, "needs_adoption")
        better = self.resolve(made, make_item("t:b", tags=("night",)))
        self.assertEqual((better.state, better.why), ("ambiguous", "needs_adoption"))
