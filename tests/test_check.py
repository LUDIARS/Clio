from tests.helpers import ExampleProject


class Check(ExampleProject):
    def codes(self) -> list[tuple[str, str, str]]:
        return [(f.severity, f.code, f.where) for f in self.clio().check()]

    def test_the_example_is_clean(self) -> None:
        self.assertEqual(self.codes(), [])

    def test_a_lock_that_is_out_of_date(self) -> None:
        (self.requests / "rain__loop.asset.json").unlink()
        self.edit(self.lock_file, lambda d: d["entries"].pop(1))
        self.assertEqual(self.codes(), [
            ("warning", "request-missing", "rain"),
            ("error", "lock-stale", "asset:harbor-night/ambience"),
            ("error", "lock-stale", "asset:rain/loop"),
        ])

    def test_a_save_by_ergo_studio_is_not_out_of_date(self) -> None:
        """Studio writes only the members it knows."""
        def drop(lock) -> None:
            lock.pop("clio")
            for row in lock["entries"]:
                row.pop("clio", None)

        self.edit(self.lock_file, drop)
        self.assertEqual(self.codes(), [])

    def test_files_that_changed_or_went_away(self) -> None:
        audio = self.root / "assets" / "audio"
        (audio / "ferry_horn.wav").unlink()
        (audio / "rain_soft.wav").write_bytes(b"other")
        self.assertEqual(self.codes(), [
            ("error", "file-missing", "audio:audio/ferry_horn.wav"),
            ("error", "file-changed", "audio:audio/rain_soft.wav"),
            ("error", "file-missing", "asset:ferry/horn"),
        ])

    def test_a_choice_of_a_person_that_no_longer_fits(self) -> None:
        horn = self.requests / "ferry__horn.asset.json"
        self.edit(horn, lambda r: r.update(kind="sound.sfx"))
        self.assertEqual(self.codes(), [
            ("error", "kind-differs", "ferry-arrival"), ("error", "kind-differs", "asset:ferry/horn")])
        horn.unlink()
        self.assertEqual(self.codes(), [
            ("warning", "request-missing", "ferry-arrival"), ("warning", "request-gone", "asset:ferry/horn")])

    def test_the_depot(self) -> None:
        def change(depot) -> None:
            first = depot["items"][0]
            twin = {**first, "id": "old:twin", "source": "old", "tags": list(first["tags"])}
            first["tags"].append({"tag": "spooky", "by": "human"})
            depot["items"].append(twin)

        self.edit(self.root / "clio" / "depot.json", change)
        self.assertEqual(self.codes(), [
            ("warning", "tag-unknown", "audio:audio/ferry_horn.wav"),
            ("warning", "source-unknown", "old:twin"),
            ("warning", "item-twice", "old:twin"),
        ])
