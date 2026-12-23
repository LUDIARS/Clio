"""Clio: from the abstract assets of a game to the real things it has.

This runs while a game is being made. The game itself only reads the lock file.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from src.adapter.base import PreferenceAdapter, RequestAdapter, gather_wanted_tags
from src.adapter.situation import Situation, SituationAdapter, load_situations
from src.check.depot_check import check_depot
from src.check.lock_check import check_lock, check_needs
from src.common.errors import Finding
from src.depot.merge import MergeReport
from src.depot.store import Depot, load_depot, save_depot
from src.importer.run import import_sources
from src.lockfile.assets_lock import LockRow, load_lock, lock_bytes, merge_rows, save_lock
from src.metadata.sound_rules import load_sound_rules
from src.metadata.tag_batch import apply_tag_batch, load_tag_batch
from src.metadata.vocabulary import load_vocabulary
from src.project.project import load_project
from src.request.asset_request import AssetRequest, load_requests
from src.resolver.engine import Outcome, resolve_request
from src.shortage.report import build_shortages, shortage_bytes


@dataclass(frozen=True)
class Resolution:
    """What resolving gives: the table, and how each request came out."""

    rows: dict[str, LockRow]
    outcomes: dict[str, Outcome]  # by asset
    data: bytes  # the lock file
    findings: list[Finding]


@dataclass(frozen=True)
class _Wishes:
    requests: dict[str, AssetRequest]
    situations: tuple[Situation, ...]
    findings: list[Finding]


class Clio:
    def __init__(self, project_file: Path, adapters: Iterable[PreferenceAdapter] = ()) -> None:
        """`adapters`: more preferences of one game, after the request and the situations."""
        self.project = load_project(project_file)
        self.vocabulary = load_vocabulary(self.project.vocabulary)
        self._more_adapters = tuple(adapters)

    def depot(self) -> Depot:
        return load_depot(self.project.depot, self.project.assets, self.project.kinds)

    def import_assets(self, only: str | None = None) -> tuple[list[MergeReport], list[Finding]]:
        """Read the sources into the depot. One bad asset does not stop the others."""
        depot = self.depot() if self.project.depot.exists() else Depot()
        rules = load_sound_rules(self.project.sound_tag_rules)
        depot, reports, findings = import_sources(self.project, depot, self.vocabulary, rules, only)
        save_depot(self.project.depot, depot)
        return reports, findings

    def tag(self, batch_file: Path) -> list[Finding]:
        """Put tags from a model or a person into the depot."""
        depot, findings = apply_tag_batch(self.depot(), load_tag_batch(batch_file), self.vocabulary)
        save_depot(self.project.depot, depot)
        return findings

    def resolve(self) -> Resolution:
        """Work out the lock file without writing it."""
        return self._resolve(self._wishes(), self.depot())

    def write_lock(self, resolution: Resolution) -> bool:
        return save_lock(self.project.lock, resolution.data)

    def shortages(self, audience: str) -> bytes:
        """The missing rows of the lock file as it is now."""
        wishes = self._wishes()
        report = build_shortages(
            rows=load_lock(self.project.lock, self.project.assets),
            outcomes=self._resolve(wishes, self.depot()).outcomes,
            kinds=self.project.kinds,
            situations=SituationAdapter(wishes.situations),
            audience=audience,
        )
        pictures = {path for request in wishes.requests.values() for path in request.evidence}
        return shortage_bytes(report, pictures)

    def check(self) -> list[Finding]:
        wishes = self._wishes()
        depot = self.depot()
        fresh = self._resolve(wishes, depot)
        current = load_lock(self.project.lock, self.project.assets)
        return [
            *wishes.findings,
            *check_depot(self.project, depot, self.vocabulary),
            *check_needs(wishes.situations, wishes.requests),
            *check_lock(self.project, current, fresh.rows, wishes.requests),
        ]

    def _wishes(self) -> _Wishes:
        project = self.project
        requests, findings = load_requests(project.requests, project.kinds, self.vocabulary)
        situations: tuple[Situation, ...] = ()
        if project.situations is not None:
            situations, more = load_situations(project.situations, self.vocabulary)
            findings = [*findings, *more]
        return _Wishes(requests, situations, findings)

    def _resolve(self, wishes: _Wishes, depot: Depot) -> Resolution:
        project = self.project
        adapters = [RequestAdapter(), SituationAdapter(wishes.situations), *self._more_adapters]
        outcomes = {
            request.asset: resolve_request(
                request,
                depot,
                gather_wanted_tags(adapters, request),
                project.licenses,
                project.threshold,
            )
            for request in wishes.requests.values()
        }
        rows = merge_rows(load_lock(project.lock, project.assets), outcomes.values())
        versions = {
            "depot": depot.version(),
            "vocabulary": self.vocabulary.version,
            "threshold": project.threshold,
        }
        return Resolution(rows, outcomes, lock_bytes(rows, versions), wishes.findings)
