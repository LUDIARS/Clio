"""C-9: only tags of the vocabulary, and nobody else's marks are touched."""

import unittest

from src.common.errors import ClioError
from src.depot.item import TagMark
from src.depot.store import Depot
from src.metadata.sound_rules import SoundRule, load_sound_rules, sound_tags
from src.metadata.tag_batch import apply_tag_batch, load_tag_batch
from src.metadata.vocabulary import Vocabulary, load_vocabulary
from tests.helpers import VOCABULARY, TempFolder, make_item, write_json


class Words(unittest.TestCase):
    def test_finds_tags_by_whole_words(self) -> None:
        for text, tags in (
            ("harbor_night_loop", {"harbor", "night", "loop"}),
            ("HarborNight", {"harbor", "night"}),
            ("SE/Port-02", {"harbor"}),
            ("the distant engine", {"distant_engine"}),
            ("distant_engine", {"distant_engine"}),
            ("distant thunder", set()),
            ("export holiday nightmare", set()),
            ("", set()),
        ):
            self.assertEqual(VOCABULARY.find_in(text), tags, text)

    def test_finds_japanese_words_anywhere(self) -> None:
        self.assertEqual(VOCABULARY.find_in("夜の港。波が静か"), {"night", "harbor", "waves", "quiet"})
        self.assertEqual(VOCABULARY.find_in("夜のharbor"), {"night", "harbor"})

    def test_a_long_word_is_not_also_the_short_one_inside_it(self) -> None:
        self.assertEqual(VOCABULARY.find_in("夜明けの波"), {"dawn", "waves"})
        self.assertEqual(VOCABULARY.find_in("夜明けと夜"), {"dawn", "night"})

    def test_one_spelling_for_two_tags_is_an_error(self) -> None:
        with self.assertRaisesRegex(ClioError, "stands for both"):
            Vocabulary("1", {"harbor": ("port",), "wine": ("Port",)})


class VocabularyFile(TempFolder):
    def load(self, *tags, **more):
        path = self.folder / "vocabulary.json"
        write_json(path, {"schema": "clio-vocabulary-v1", "version": "1", "tags": list(tags), **more})
        return load_vocabulary(path)

    def test_reads_the_agreed_form(self) -> None:
        got = self.load({"tag": "harbor", "groups": ["place"], "aliases": ["港"]},
                        {"tag": "night", "label": "夜"}, {"tag": "dusk", "label": "夜"})
        self.assertEqual((got.version, got.tags), ("1", ("dusk", "harbor", "night")))
        self.assertEqual((got.canonical("港"), got.canonical("夜")), ("harbor", None))

    def test_errors(self) -> None:
        for tags in (
            [{"tag": "a"}, {"tag": "a"}], [{"tag": "a", "groups": ["plase"]}], [{"tag": "a", "alias": []}],
            [{"tag": ""}], ["a"],
        ):
            with self.assertRaises(ClioError, msg=str(tags)):
                self.load(*tags)
        with self.assertRaises(ClioError):
            self.load(version=1)


class SoundRules(TempFolder):
    RULES = (SoundRule("loop", loop=True), SoundRule("waves", min_seconds=20), SoundRule("not-a-tag", loop=True))

    def tags(self, kind="sound.ambience", name="x", **attributes):
        return sound_tags(kind, name, attributes, self.RULES, VOCABULARY)

    def test_from_name_description_length_and_loop(self) -> None:
        self.assertEqual(self.tags(name="harbor", description="夜", loop=True, seconds=20),
                         {"harbor", "night", "loop", "waves"})

    def test_what_is_not_known_gives_no_tag(self) -> None:
        self.assertEqual(self.tags(), set())
        self.assertEqual(self.tags(loop=False, seconds=19.9), set())

    def test_pictures_are_not_tagged_from_words(self) -> None:
        self.assertEqual(self.tags(kind="look.preset", name="harbor night", loop=True), set())

    def test_the_rules_that_come_with_clio_can_be_read(self) -> None:
        self.assertEqual({rule.tag for rule in load_sound_rules(None)}, {"loop", "oneshot", "short", "long"})

    def test_a_rule_without_a_condition_is_an_error(self) -> None:
        path = self.folder / "rules.json"
        for when in ({}, {"looop": True}):
            write_json(path, {"schema": "clio-sound-tag-rules-v1", "rules": [{"tag": "a", "when": when}]})
            with self.assertRaises(ClioError):
                load_sound_rules(path)


class Batch(TempFolder):
    def apply(self, depot, by, **tags):
        path = self.folder / "batch.json"
        write_json(path, {"schema": "clio-tag-batch-v1", "by": by,
                          "items": [{"id": f"test:{k}", "tags": v} for k, v in tags.items()]})
        return apply_tag_batch(depot, load_tag_batch(path), VOCABULARY)

    def test_replaces_only_the_marks_of_the_same_tagger(self) -> None:
        depot = Depot([make_item("test:a", tags=("night",))])
        depot, _ = self.apply(depot, "human", a=["quiet"])
        depot, _ = self.apply(depot, "vlm", a=["day", "harbor"])
        depot, _ = self.apply(depot, "vlm", a=["harbor"])
        self.assertEqual(set(depot.get("test:a").tags),
                         {TagMark("night", "source"), TagMark("quiet", "human"), TagMark("harbor", "vlm")})

    def test_tags_outside_the_vocabulary_and_unknown_items(self) -> None:
        depot, findings = self.apply(Depot([make_item("test:a")]), "vlm", a=["夜", "spooky"], b=["night"])
        self.assertEqual(depot.get("test:a").tags, (TagMark("night", "vlm"),))
        self.assertEqual([(f.severity, f.code) for f in findings],
                         [("warning", "tag-unknown"), ("error", "tag-no-item")])
        self.assertEqual(len(depot), 1)

    def test_nobody_else_may_tag(self) -> None:
        with self.assertRaisesRegex(ClioError, "by"):
            self.apply(Depot(), "source")
