"""``python -m src.arena``: play bot algorithms against each other (T-0010 step 5).

    uv run python -m src.arena --bots random,first --games 12 --seed 1 --players 3 --jobs 4

The same command always gives the same winners and VP: every match is seeded and every
decision is limited by iterations. Two caveats are handled here:

- ``PYTHONHASHSEED`` changes Python's string-set iteration order, and ``core`` iterates sets
  in a few places (map/rule helpers), so a run in another process could otherwise play a
  different game (``docs/bot/FUZZER.md`` §10). The CLI re-runs itself once with a fixed
  ``PYTHONHASHSEED``, and the worker processes inherit it.
- A ``--time-limit`` is a soft wall-clock budget: results are not reproducible, and the
  report says so.

Exit codes: 0 = every match counted, 1 = at least one invalid match (or the report could not be
built - the raw results are kept then), 2 = a bad argument.
"""

from __future__ import annotations

import argparse
import inspect
import os
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import cast

from src.arena import report as report_module
from src.arena.config import (
    DEFAULT_GAMES,
    DEFAULT_ITERATIONS,
    DEFAULT_MAX_ROUNDS,
    DEFAULT_OUT,
    DEFAULT_STEP_LIMIT,
    ArenaConfig,
    parse_contestants,
)
from src.arena.match import MatchResult, arena_registry, play_match, replay_document
from src.arena.tournament import run_tournament
from src.core.variants import OFFICIAL, PAX

HASH_SEED = "0"
"""The fixed ``PYTHONHASHSEED`` of every arena process (see the module docstring)."""

_REEXEC_FLAG = "CUSTODIAN_ARENA_REEXEC"
"""Guards against a re-exec loop when the environment refuses the variable."""


def _safe_console() -> None:
    """Never crash on a cp1250/cp1252 console when an error text has non-ASCII characters."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(errors="replace")
        except (OSError, ValueError):
            pass


def _ensure_hash_seed(argv: list[str]) -> None:
    """Re-runs this command with ``PYTHONHASHSEED=0`` when it is not set (determinism)."""
    if os.environ.get("PYTHONHASHSEED") == HASH_SEED:
        return
    if os.environ.get(_REEXEC_FLAG) == "1":
        return
    environment = dict(os.environ)
    environment["PYTHONHASHSEED"] = HASH_SEED
    environment[_REEXEC_FLAG] = "1"
    print(
        f"[arena] PYTHONHASHSEED is not {HASH_SEED}; re-running with it (string-set order is "
        "part of the rules, see docs/bot/FUZZER.md section 10)",
        file=sys.stderr,
        flush=True,
    )
    sys.stdout.flush()
    sys.stderr.flush()
    completed = subprocess.run(
        [sys.executable, "-m", "src.arena", *argv], env=environment, check=False
    )
    raise SystemExit(completed.returncode)


def _algorithm_help() -> dict[str, str]:
    """Registered algorithm names with the first line of their docstring (``--list``)."""
    from src.engine import compute

    names = compute.algorithm_names()
    # ``src/engine`` is out of this ticket's scope and keeps the name -> function map private;
    # ``vars`` reads it without reaching into a private attribute on the object.
    registered = cast(
        Mapping[str, Callable[..., object]], vars(compute).get("_ALGORITHMS", {})
    )
    help_text: dict[str, str] = {}
    for name in sorted(names):
        function = registered.get(name)
        doc = inspect.getdoc(function) if function is not None else None
        help_text[name] = doc.splitlines()[0] if doc else "(no docstring)"
    return help_text


def _print_algorithms() -> None:
    print("Registered algorithms (use a name in --bots; parameters go after a colon):")
    for name, summary in _algorithm_help().items():
        print(f"  {name:<10} {summary}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.arena",
        description="Play complete bot games and report who is better.",
        epilog=(
            "A contestant is 'name', 'label=name' or 'label=name:key=value,key=value'; "
            "separate contestants with ',' or ';' (quote the value in a shell)."
        ),
    )
    parser.add_argument("--bots", metavar="LIST", help="contestants (see --list)")
    parser.add_argument("--games", type=int, default=DEFAULT_GAMES, metavar="N",
                        help=f"base seeds; real matches = games x players "
                             f"(default {DEFAULT_GAMES})")
    parser.add_argument("--seed", type=int, default=1, help="first base seed (default 1)")
    parser.add_argument("--players", type=int, choices=range(3, 7), default=3,
                        help="seats at the table, 3..6 (default 3)")
    parser.add_argument("--factions", metavar="A,B,C", default=None,
                        help="fixed faction ids, one per seat (default: random per base seed)")
    parser.add_argument("--content", choices=("official", "pax"), default="official",
                        help="content set of every match: official or PAX 1.0 "
                             "(default official)")
    parser.add_argument("--max-rounds", type=int, default=DEFAULT_MAX_ROUNDS, metavar="N",
                        help=f"safety cap; ends are ranked by VP (default {DEFAULT_MAX_ROUNDS})")
    parser.add_argument("--vp", type=int, default=10, metavar="N",
                        help="stop when someone reaches N VP (default 10)")
    parser.add_argument("--iterations", type=int, default=DEFAULT_ITERATIONS, metavar="N",
                        help=f"decision budget, reproducible (default {DEFAULT_ITERATIONS})")
    parser.add_argument("--time-limit", type=float, default=None, metavar="S",
                        help="soft wall-clock seconds per decision; NOT reproducible")
    parser.add_argument("--jobs", type=int, default=None, metavar="N",
                        help="worker processes (default: cores - 1)")
    parser.add_argument("--out", type=Path, default=None, metavar="DIR",
                        help=f"output directory (default {DEFAULT_OUT})")
    parser.add_argument("--save-games", action="store_true",
                        help="write every match as a normal save (opens with --save FILE)")
    parser.add_argument("--seen-file", type=Path, default=None, metavar="FILE",
                        help="shared novelty seen file for contestants with novelty > 0: "
                             "read at match start, union written back at match end")
    parser.add_argument("--list", action="store_true", help="list registered algorithms")
    parser.add_argument("--replay", type=Path, default=None, metavar="FILE",
                        help="repeat one match from a report or a failure file")
    parser.add_argument("--no-autonomy", dest="autonomy", action="store_false",
                        help="passive bot seats (the engine decides for them) instead of the "
                             "default full-control seats (RULES.md 65.9)")
    parser.add_argument("--quiet", action="store_true",
                        help="no live progress and no notes (the report still prints)")
    return parser


def _default_jobs() -> int:
    cores = os.cpu_count() or 2
    return max(1, cores - 1)


def _config_from_args(args: argparse.Namespace) -> ArenaConfig:
    """Builds and validates the run; every problem is a ``ValueError`` for exit code 2."""
    if not args.bots:
        raise ValueError("--bots is required (try --list).")
    from src.engine.compute import algorithm_names

    known = algorithm_names()
    contestants = tuple(parse_contestants(args.bots, known_algorithms=known))
    factions: tuple[str, ...] | None = None
    if args.factions:
        factions = tuple(part.strip() for part in args.factions.split(",") if part.strip())
        content_set = PAX if args.content == "pax" else OFFICIAL
        registry = arena_registry(content_set)
        for faction in factions:
            definition = registry.factions.get(faction)
            if definition is None:
                raise ValueError(f"Unknown faction {faction!r}.")
            if not definition.is_playable:
                raise ValueError(f"Faction {faction!r} is not playable.")
    config = ArenaConfig(
        contestants=contestants,
        games=args.games,
        seed=args.seed,
        players=args.players,
        factions=factions,
        max_rounds=args.max_rounds,
        vp=args.vp,
        iterations=args.iterations,
        time_limit=args.time_limit,
        step_limit=DEFAULT_STEP_LIMIT,
        jobs=args.jobs if args.jobs is not None else _default_jobs(),
        out=args.out if args.out is not None else DEFAULT_OUT,
        save_games=args.save_games,
        autonomy=bool(getattr(args, "autonomy", True)),  # replays keep their own config
        content=args.content,
        seen_file=args.seen_file,
    )
    config.validate(known)
    return config


def _progress_printer(quiet: bool) -> Callable[[MatchResult, int, int], None]:
    started = time.perf_counter()

    def progress(result: MatchResult, done: int, total: int) -> None:
        if quiet:
            return
        elapsed = time.perf_counter() - started
        remaining = elapsed / done * (total - done) if done else 0.0
        verdict = "ok" if result.valid else result.reason
        print(
            f"[{done:>3}/{total}] seed {result.seed} line-up {result.start} "
            f"rotation {result.rotation}: "
            f"{(result.winner or '-'):<16} {result.rounds:>2} rounds {result.steps:>4} steps  "
            f"{verdict:<10} eta {remaining:>5.0f}s",
            flush=True,
        )

    return progress


def _report_path(config: ArenaConfig) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return config.out / f"arena_{config.games}g{config.players}p_seed{config.seed}_{stamp}.json"


def _raw_path(config: ArenaConfig) -> Path:
    """Recovery copy of the match results (T-0028): kept only when the report fails."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return config.out / f"raw_{config.games}g{config.players}p_seed{config.seed}_{stamp}.json"


def _publish_report(config: ArenaConfig, results: list[MatchResult], path: Path) -> int:
    """Writes the raw results, then the report; a report crash keeps the raw file (T-0028).

    An eliminated player used to break the aggregation (a seat missing from ``state.players``),
    and a 45-minute tournament lost its whole report. Now the matches are on disk first; if
    building or writing the report fails, the raw file stays and its path is printed.
    """
    raw = report_module.write_raw_results(config, results, _raw_path(config))
    try:
        report = report_module.build_report(config, results)
        text = report_module.render_text(report)
        written = report_module.write_json(report, path)
    except Exception as exc:  # noqa: BLE001 - the results are on disk; never lose them
        print(
            f"arena: the report failed ({type(exc).__name__}: {exc}).",
            file=sys.stderr,
        )
        print(f"arena: the raw match results are kept in {raw}", file=sys.stderr)
        return 1
    print()
    print(text)
    print(f"\nReport: {written}")
    raw.unlink(missing_ok=True)  # the report holds the same matches
    return 1 if report.invalid else 0


def _run(config: ArenaConfig, quiet: bool) -> int:
    lineups = len(config.lineup_starts())
    matches = config.games * config.matches_per_seed()
    print(
        f"Playing {matches} match(es): {config.games} base seed(s) x {lineups} line-up(s) x "
        f"{config.players} seat rotations, {config.players} players, seed {config.seed}, "
        f"jobs {config.jobs}, content {config.content}"
    )
    if config.time_limit is not None:
        print(
            "Note: --time-limit is a wall clock; results are NOT reproducible "
            "(use --iterations for that)."
        )
    interrupted = False
    try:
        results = run_tournament(config, on_result=_progress_printer(quiet))
    except KeyboardInterrupt:
        interrupted = True
        results = []
    code = _publish_report(config, results, _report_path(config))
    if interrupted:
        print("Interrupted: only the matches that finished are reported.")
        return 130
    return code


def _replay(args: argparse.Namespace) -> int:
    assert args.replay is not None
    config, match = replay_document(args.replay)
    if args.out is not None:
        config = replace(config, out=args.out)
    print(
        f"Replaying match seed {match.seed} line-up {match.start} rotation {match.rotation} "
        f"({', '.join(seat.label for seat in match.contestants)})."
    )
    result = play_match(config, match)
    return _publish_report(config, [result], config.out / f"replay_{match.name}.json")


def main(argv: list[str] | None = None) -> int:
    """Entry point; returns the process exit code (see the module docstring)."""
    _safe_console()
    arguments = list(sys.argv[1:] if argv is None else argv)
    args = _parser().parse_args(arguments)
    if args.list:
        _print_algorithms()
        return 0
    _ensure_hash_seed(arguments)
    try:
        if args.replay is not None:
            return _replay(args)
        config = _config_from_args(args)
    except ValueError as exc:
        print(f"arena: {exc}", file=sys.stderr)
        return 2
    return _run(config, args.quiet)


if __name__ == "__main__":
    raise SystemExit(main())
