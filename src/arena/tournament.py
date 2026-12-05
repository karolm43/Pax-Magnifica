"""The match list and the worker pool (T-0010 step 3).

One base seed = one map, one faction line-up and one deck order; it is played once per
rotation of the contestants over the seats, so every contestant sits in every seat equally.
Matches run in ``jobs`` worker processes (one registry per worker) and come back in the
match-list order, never in completion order, so the report does not depend on ``jobs``.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, as_completed

from src.arena import lineup
from src.arena.config import ArenaConfig
from src.arena.match import Match, MatchResult, arena_registry, play_match

Progress = Callable[[MatchResult, int, int], None]
"""``(finished match, finished count, total count)`` for the live progress line."""


def build_matches(config: ArenaConfig) -> list[Match]:
    """The full match list: base seeds x line-ups x seat rotations (T-0010 step 2).

    A line-up starts at contestant 0 normally; when ``players % contestants`` is not zero the
    extra line-ups start from each next contestant, so every contestant holds the same number
    of seats (``ArenaConfig.lineup_starts``).
    """
    config.validate()
    starts = config.lineup_starts()
    contestants = config.contestants
    matches: list[Match] = []
    for index in range(config.games):
        base_seed = config.seed + index
        content_set = config.content_set()
        if config.factions is not None:
            factions = tuple(config.factions)
        else:
            factions = tuple(
                lineup.sample_factions(
                    arena_registry(content_set), random.Random(base_seed), config.players
                )
            )
        for start in starts:
            lineup_order = tuple(
                contestants[(start + seat) % len(contestants)]
                for seat in range(config.players)
            )
            for rotation in range(config.players):
                rotated = tuple(
                    lineup_order[(seat + rotation) % config.players]
                    for seat in range(config.players)
                )
                matches.append(
                    Match(
                        seed=base_seed,
                        start=start,
                        rotation=rotation,
                        factions=factions,
                        contestants=rotated,
                        content_set=content_set,
                    )
                )
    return matches


def run_tournament(
    config: ArenaConfig,
    *,
    on_result: Progress | None = None,
    clock: Callable[[], float] | None = None,
) -> list[MatchResult]:
    """Plays every match and returns the results in the stable match-list order.

    ``jobs <= 1`` runs in this process (honouring an injected ``clock``); otherwise a process
    pool is used and workers read the real clock. ``Ctrl+C`` stops submitting, waits for
    nothing and returns the matches that already finished, so the caller can print them.
    """
    matches = build_matches(config)
    total = len(matches)
    if config.jobs <= 1:
        results: list[MatchResult] = []
        for done, match in enumerate(matches, start=1):
            result = play_match(config, match, clock=clock)
            results.append(result)
            _notify(on_result, result, done, total)
        return results

    collected: dict[int, MatchResult] = {}
    pool = ProcessPoolExecutor(max_workers=config.jobs, initializer=_init_worker)
    try:
        futures = {
            pool.submit(_worker_play, config, match): index
            for index, match in enumerate(matches)
        }
        done = 0
        for future in as_completed(futures):
            result = future.result()
            collected[futures[future]] = result
            done += 1
            _notify(on_result, result, done, total)
    except KeyboardInterrupt:
        pass  # Ctrl+C: the finished matches are still reported by the caller
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return [collected[index] for index in sorted(collected)]


def _notify(
    on_result: Progress | None, result: MatchResult, done: int, total: int
) -> None:
    if on_result is not None:
        on_result(result, done, total)


def _init_worker() -> None:
    """Pool initializer: one static-data registry per worker (spawn-safe module function)."""
    arena_registry()


def _worker_play(config: ArenaConfig, match: Match) -> MatchResult:
    """Worker entry point (module level: picklable by reference under spawn)."""
    return play_match(config, match)


__all__ = ["build_matches", "run_tournament"]
