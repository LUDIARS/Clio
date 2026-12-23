"""C-1, C-2: what must never become a candidate."""

import unittest

from src.acquirer.range import acquire_range
from tests.helpers import make_item, make_request

LICENSES = frozenset({"owned", "cc0"})


class Range(unittest.TestCase):
    def reasons(self, item, request) -> tuple[str, ...]:
        found = acquire_range([item], request, LICENSES)
        self.assertEqual(found.accepted, ())
        self.assertEqual(len(found.rejected), 1)
        return found.rejected[0].reasons

    def assert_accepted(self, item, request) -> None:
        self.assertEqual(acquire_range([item], request, LICENSES).accepted, (item,))

    def test_another_kind_is_out_though_every_tag_fits(self) -> None:
        request = make_request(must=("harbor",), want=("night", "quiet"))
        item = make_item(kind="look.preset", tags=("harbor", "night", "quiet"))
        found = acquire_range([item], request, LICENSES)
        self.assertEqual((found.accepted, found.rejected), ((), ()))

    def test_every_must_tag_is_needed(self) -> None:
        request = make_request(must=("harbor", "night"))
        self.assert_accepted(make_item(tags=("harbor", "night", "day")), request)
        self.assertEqual(self.reasons(make_item(tags=("harbor",)), request), ("has no tag night",))
        self.assertEqual(self.reasons(make_item(), request), ("has no tag harbor, night",))

    def test_loop(self) -> None:
        for wanted in (True, False):
            request = make_request(constraints={"loop": wanted})
            self.assert_accepted(make_item(attributes={"loop": wanted}), request)
            self.assertIn("loop is", self.reasons(make_item(attributes={"loop": not wanted}), request)[0])
            self.assertIn("not known", self.reasons(make_item(attributes={}), request)[0])

    def test_length_includes_both_ends(self) -> None:
        request = make_request(constraints={"min_seconds": 20, "max_seconds": 30})
        for seconds in (20, 25.5, 30):
            self.assert_accepted(make_item(attributes={"seconds": seconds}), request)
        for seconds in (19.999, 30.001):
            self.assertEqual(len(self.reasons(make_item(attributes={"seconds": seconds}), request)), 1)
        self.assertEqual(len(self.reasons(make_item(attributes={}), request)), 2)

    def test_a_license_must_be_allowed_by_the_project_and_the_request(self) -> None:
        self.assert_accepted(make_item(license="cc0"), make_request())
        only_owned = make_request(constraints={"license": ["owned", "cc-by"]})
        self.assert_accepted(make_item(license="owned"), only_owned)
        for item, request in (
            (make_item(license="unknown"), make_request()),
            (make_item(license="cc0"), only_owned),
            (make_item(license="cc-by"), only_owned),
            (make_item(license="owned"), make_request(constraints={"license": []})),
        ):
            self.assertIn("may not be used", self.reasons(item, request)[0])

    def test_a_thing_gone_from_its_source_is_out(self) -> None:
        self.assertIn("gone", self.reasons(make_item(available=False), make_request())[0])

    def test_all_reasons_are_told(self) -> None:
        request = make_request(must=("harbor",), constraints={"loop": False, "max_seconds": 1})
        self.assertEqual(len(self.reasons(make_item(license="x"), request)), 4)
