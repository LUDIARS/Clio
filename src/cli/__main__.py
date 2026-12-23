"""`python -m src.cli <command> --project <file>`.

Data goes to stdout, everything said to a person goes to stderr.
Exit codes: 0 done, 1 something is wrong with the files, 2 the command line is wrong.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from src.clio import Clio
from src.common.errors import ClioError, Finding, has_errors
from src.common.json_io import write_if_changed
from src.resolver.engine import RESOLVED
from src.shortage.report import AUDIENCE_TEXT, AUDIENCES

EXIT_OK = 0
EXIT_ERROR = 1


def _say(text: str) -> None:
    print(text, file=sys.stderr)


def _finish(findings: list[Finding]) -> int:
    for finding in findings:
        _say(str(finding))
    return EXIT_ERROR if has_errors(findings) else EXIT_OK


def _import(clio: Clio, args: argparse.Namespace) -> int:
    reports, findings = clio.import_assets(args.source)
    for r in reports:
        _say(
            f"{r.source}: {len(r.added)} added, {len(r.updated)} updated, "
            f"{len(r.unchanged)} unchanged, {len(r.gone)} gone"
        )
        for item in r.vlm_tags_dropped:
            _say(f"{item}: its contents changed, so the tags of the model were taken off")
    return _finish(findings)


def _tag(clio: Clio, args: argparse.Namespace) -> int:
    return _finish(clio.tag(args.file))


def _resolve(clio: Clio, args: argparse.Namespace) -> int:
    resolution = clio.resolve()
    if args.dry_run:
        sys.stdout.buffer.write(resolution.data)
    else:
        written = clio.write_lock(resolution)
        _say(f"{clio.project.lock.name}: {'written' if written else 'unchanged'}")
    counts = Counter(row.state for row in resolution.rows.values())
    kept = sum(row.is_kept for row in resolution.rows.values())
    _say(", ".join(f"{n} {state}" for state, n in sorted(counts.items())) + f" ({kept} kept as chosen)")
    for asset, row in resolution.rows.items():
        if row.state != RESOLVED:
            why = resolution.outcomes[asset].why if asset in resolution.outcomes else None
            _say(f"  {asset}: {row.state}" + (f" ({why})" if why and not row.is_kept else ""))
    return _finish(resolution.findings)


def _shortages(clio: Clio, args: argparse.Namespace) -> int:
    data = clio.shortages(args.audience)
    if args.out is None:
        sys.stdout.buffer.write(data)
    else:
        write_if_changed(args.out, data, str(args.out))
    return EXIT_OK


def _check(clio: Clio, args: argparse.Namespace) -> int:
    findings = clio.check()
    if not findings:
        _say("ok")
    return _finish(findings)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m src.cli", description="Clio: abstract assets to real ones")
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, run, text: str) -> argparse.ArgumentParser:
        command = commands.add_parser(name, help=text, description=text)
        command.add_argument("--project", type=Path, required=True, help="the project file")
        command.set_defaults(run=run)
        return command

    add("import", _import, "read the sources into the depot").add_argument(
        "--source", help="only the source with this id"
    )
    add("tag", _tag, "put tags from a model or a person into the depot").add_argument(
        "--file", type=Path, required=True, help="a clio-tag-batch-v1 file"
    )
    add("resolve", _resolve, "write the lock file").add_argument(
        "--dry-run", action="store_true", help="print it instead of writing it"
    )
    shortages = add("shortages", _shortages, "list what is missing in the lock file")
    shortages.add_argument(
        "--audience", choices=AUDIENCES, default=AUDIENCE_TEXT,
        help="text: no pictures (default). shots: with the paths of the pictures",
    )
    shortages.add_argument("--out", type=Path, help="write to this file instead of stdout")
    add("check", _check, "check the files, and that the lock is up to date")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return args.run(Clio(args.project), args)
    except ClioError as problem:
        _say(f"error: {problem}")
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
