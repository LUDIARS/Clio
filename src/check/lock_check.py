"""Does the lock file fit the requests, the situations and the files."""

from __future__ import annotations

from src.adapter.situation import Situation
from src.common.errors import Finding, error, warning
from src.lockfile.assets_lock import LockRow
from src.project.project import Project
from src.request.asset_request import AssetRequest


def _check_kept(row: LockRow, request: AssetRequest | None, project: Project) -> list[Finding]:
    """Resolving again never touches these, so a person has to hear when they no longer fit."""
    out: list[Finding] = []
    if request is None:
        out.append(warning("request-gone", row.asset, f"chosen by {row.by}, but no request asks for it"))
    elif row.raw.get("kind") not in (None, request.kind):
        out.append(error("kind-differs", row.asset,
                         f"is '{row.raw['kind']}' in the lock and '{request.kind}' in the request"))
    file = row.raw.get("file")
    if file is not None and not project.assets.resolve(file, row.asset).is_file():
        out.append(error("file-missing", row.asset, f"'{file}' does not exist"))
    return out


def check_lock(
    project: Project,
    current: dict[str, LockRow],
    fresh: dict[str, LockRow],
    requests: dict[str, AssetRequest],
) -> list[Finding]:
    """`fresh`: the table resolving now would give."""
    by_asset = {request.asset: request for request in requests.values()}
    out: list[Finding] = []
    for asset, row in current.items():
        if row.is_kept:
            out.extend(_check_kept(row, by_asset.get(asset), project))
    for asset in sorted(set(current) | set(fresh)):
        old, new = current.get(asset), fresh.get(asset)
        # Ergo Studio drops the member 'clio' when it saves; the choice itself is what counts.
        if old is None or new is None or old.for_ergo() != new.for_ergo():
            out.append(error("lock-stale", asset, "the lock is out of date (resolve again)"))
    return out


def check_needs(
    situations: tuple[Situation, ...], requests: dict[str, AssetRequest]
) -> list[Finding]:
    by_asset = {request.asset: request for request in requests.values()}
    out: list[Finding] = []
    for situation in situations:
        for need in situation.needs:
            request = by_asset.get(need.asset)
            if request is None:
                out.append(warning("request-missing", situation.id, f"needs '{need.asset}', which has no request"))
            elif need.kind not in (None, request.kind):
                out.append(error("kind-differs", situation.id,
                                 f"needs '{need.asset}' as '{need.kind}', the request says '{request.kind}'"))
    return out
