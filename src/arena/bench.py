"""Bot benchmark: what one decision costs on seeded positions (T-0017, ``docs/bot/PLAN.md``).

``uv run python -m src.arena.bench`` builds seeded games (``core.new_game.create_game``, the
same factory the arena uses), plays each one forward with the passive policy (first candidate)
and prints, for a real position of round 1, 3 and 6 with 3 and 6 players:

* ``observe`` - ``engine.observation.observe`` (the strict projection a bot may see);
* ``legal`` (active seat) and ``legal`` (waiting seat) - ``engine.legal.legal_actions``;
* ``apply`` - ``engine.actions.apply_and_settle`` of the default candidate;
* ``determinize`` - ``engine.simulate.determinize`` (a private state for a playout);
* ``greedy`` (T-0900) - one simulated move of ``greedy`` (``_lookahead`` of one candidate
  on the active seat, live settings), the MEAN CPU time over every candidate and several
  activations, setup of the pass (determinize + settings) included in the timed time. This
  is the number the bot feels: ``apply`` times only the default (usually cheap) candidate,
  so it understates a simulation by an order of magnitude.

``--content official|pax`` (default official) builds every position on that content set and the
table reports it per position, so a PAX regression cannot hide behind an official number (T-0079).

``legal`` is printed twice, ``cold`` (no hook memo scope, ``legal_actions(..., cache=False)``)
and ``warm`` (the default). Both numbers come from the SAME position in the same run: other
agents load the machine, so only the ratio means anything.

The clock lives here, not in ``src/engine`` (which may not import ``time``), and a benchmark is
never part of ``pytest`` (``src/engine/CLAUDE.md`` "Tests & QA").
"""

from __future__ import annotations

import argparse
import functools
import random
import statistics
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, cast

from src.arena.config import CONTENT_CHOICES
from src.arena.match import Seat, arena_registry
from src.core.game_state import GameState, Phase
from src.core.new_game import NewGameOptions, create_game
from src.core.setup_service import PlayerSetupInput
from src.core.variants import OFFICIAL, PAX
from src.engine import evaluate, simulate
from src.engine.actions import EngineContext, apply_and_settle
from src.engine.algorithms import greedy as greedy_algo
from src.engine.legal import legal_actions
from src.engine.observation import observe

PASSIVE: simulate.Policy = lambda _player_id, legal: legal  # noqa: E731 - the passive bot
"""Take the generator's first (safe default) candidate, falling through the rest on failure."""

THREE: tuple[str, ...] = ("xxcha", "letnev", "jolnar")
SIX: tuple[str, ...] = ("sol", "letnev", "hacan", "jolnar", "arborec", "mentak")

ROUNDS: tuple[int, ...] = (1, 3, 6)
REPEATS = 3
"""Measures per operation; the MEDIAN is reported (a single sample is noise on a busy machine)."""

GREEDY_REPEATS = 2
"""Activations of the greedy column; each activation simulates every candidate once, so
the reported MEAN (per simulated move) averages ``GREEDY_REPEATS * candidates`` calls."""

_SEEK_STEPS = 4000
"""Safety cap while playing forward to the next interesting position."""


@dataclass(frozen=True)
class Sample:
    """Times (seconds) of one position, per operation."""

    round: int
    players: int
    phase: str
    content_set: str
    observe: float
    legal_cold: float
    legal_warm: float
    waiting: float
    apply: float
    determinize: float
    greedy: float
    candidates: int

    @property
    def speedup(self) -> float:
        return self.legal_cold / self.legal_warm if self.legal_warm else 0.0


def table(
    factions: Sequence[str], seed: int, content_set: str = OFFICIAL
) -> simulate.Table:
    """A ready game (map, factions, decks) for ``seed`` on ``content_set`` - as the arena plays."""
    registry = arena_registry(content_set)
    seats = [
        Seat(player_id=f"p{index + 1}", faction_id=faction, name=f"bench-{index + 1}")
        for index, faction in enumerate(factions)
    ]
    options = NewGameOptions(
        players=cast("Sequence[PlayerSetupInput]", seats),
        random_map=True,
        content_set=content_set,
    )
    state, grid = create_game(registry, options, random.Random(seed))
    state.rng_seed = seed + 1  # dice/decisions inside the playout stay reproducible
    state.rng_counter = 0
    return simulate.Table(state=state, grid=grid, registry=registry)


def _waiting_to_act(state: GameState) -> bool:
    """A position where the active player has real work: an action phase, no open window."""
    if state.phase is not Phase.ACTION or state.winner_id is not None:
        return False
    active = state.active_player_id
    if active is None or active not in state.players:
        return False
    if state.players[active].tactical_cc <= 0:
        return False
    if state.pending_window is not None or state.pending_offers:
        return False
    return not (
        state.active_combat is not None
        or state.invasion is not None
        or state.exploration is not None
        or state.held_play is not None
        or state.reaction_pause is not None
    )


def position(
    round_number: int,
    factions: Sequence[str],
    seed: int,
    content_set: str = OFFICIAL,
) -> simulate.Table:
    """Plays ``factions`` forward to the first action-phase position of ``round_number``."""
    played = table(factions, seed, content_set)
    simulate.playout(
        played,
        PASSIVE,
        max_steps=_SEEK_STEPS,
        stop=lambda state: state.round_number >= round_number,
    )
    simulate.playout(played, PASSIVE, max_steps=_SEEK_STEPS, stop=_waiting_to_act)
    return played


def _best(times: list[float]) -> float:
    return statistics.median(times) if times else 0.0


def _timed(clock: Callable[[], float], action: Callable[..., Any], *args: Any) -> float:
    start = clock()
    action(*args)
    return clock() - start


def greedy_pass_setup(
    observation: Any, ctx: EngineContext, *, seed: int = 7
) -> tuple[simulate.Table, dict[str, float], int, dict[tuple[Any, ...], Any], float, float]:
    """The setup of one simulated ``greedy`` pass, shared by the bench and the parity test.

    Determinizes the observation into a private table and reads the live ``greedy``
    settings exactly as a real decision does: weights, continuation, and the shared
    per-decision odds cache with its draw/agenda shares. Returns
    ``(table, weights, continuation, odds_cache, draw_share, earlier_agenda_share)``.
    """
    settings = ctx.registry.engine_config.bot.algorithm_params.get(greedy_algo.NAME, {})
    table = simulate.Table(
        state=simulate.determinize(observation, ctx, random.Random(seed)),
        grid=ctx.grid,
        registry=ctx.registry,
        now=observation.now,
    )
    return (
        table,
        evaluate.weights_from(settings),
        max(0, int(settings.get("continuation", 0))),
        {},
        float(settings.get("combat_draw_share", 0.5)),
        float(settings.get("agenda_earlier_spend_share", 0.25)),
    )


def _greedy_pass(
    played: simulate.Table, observation: Any, legal: Sequence[Any], player_id: str
) -> None:
    """One activation: ``_lookahead`` of every candidate once (T-0900).

    The determinized table, settings (weights, continuation) and RNG seed are the same for
    every activation, so the pass is the same work the bot does for one sample of a decision.
    The caller divides by the candidate count: the column is the MEAN time of ONE simulated
    move (one ``_lookahead``), the unit the 2 s/10 s budgets are spent in. The timed pass
    INCLUDES this setup (determinize + settings), as a real decision pays it too.
    """
    ctx = played.context()
    table, weights, continuation, odds_cache, draw_share, earlier = greedy_pass_setup(
        observation, ctx
    )
    rng = random.Random(7)
    for action in legal:
        greedy_algo._lookahead(
            table, action, player_id, weights, continuation, rng,
            odds_cache, draw_share, earlier,
        )


def measure(
    played: simulate.Table, clock: Callable[[], float] = time.perf_counter
) -> Sample:
    """Times the operations on one position (the median of ``REPEATS`` runs).

    The ``greedy`` column additionally includes the setup of each pass (determinize +
    settings, see :func:`greedy_pass_setup`) in its timed time.
    """
    state = played.state
    ctx: EngineContext = played.context()
    seats = [pid for pid in state.seating_order if pid in state.players]
    active = state.active_player_id or seats[0]
    waiting = next((pid for pid in seats if pid != active), active)
    observe_times: list[float] = []
    cold: list[float] = []
    warm: list[float] = []
    waiting_times: list[float] = []
    apply_times: list[float] = []
    det_times: list[float] = []
    greedy_times: list[float] = []
    candidates = 0
    for _ in range(REPEATS):
        observation = observe(state, ctx, active)
        observe_times.append(_timed(clock, observe, state, ctx, active))
        cold.append(
            _timed(
                clock, functools.partial(legal_actions, observation, ctx, cache=False)
            )
        )
        warm.append(_timed(clock, legal_actions, observation, ctx))
        warm_list = legal_actions(observation, ctx)
        candidates = len(warm_list)
        waiting_observation = observe(state, ctx, waiting)
        waiting_times.append(_timed(clock, legal_actions, waiting_observation, ctx))
        det_times.append(
            _timed(clock, simulate.determinize, observation, ctx, random.Random(7))
        )
        if warm_list:
            try:
                apply_times.append(
                    _timed(clock, apply_and_settle, state, ctx, warm_list[0])
                )
            except ValueError:  # a rejected default is a generator bug, not a timing
                pass
    # The greedy column: CPU time (other agents load this machine, and only the
    # old/new ratio in turns means anything), mean per simulated move over several
    # identical activations of the whole candidate list.
    greedy_legal = legal_actions(observation, ctx) if warm_list else []
    if greedy_legal:
        for _ in range(GREEDY_REPEATS):
            total = _timed(
                time.process_time, _greedy_pass, played, observation, greedy_legal, active
            )
            greedy_times.append(total / len(greedy_legal))
    return Sample(
        round=state.round_number,
        players=len(seats),
        phase=state.phase.value,
        content_set=state.decks.content_set,
        observe=_best(observe_times),
        legal_cold=_best(cold),
        legal_warm=_best(warm),
        waiting=_best(waiting_times),
        apply=_best(apply_times),
        determinize=_best(det_times),
        greedy=statistics.fmean(greedy_times) if greedy_times else 0.0,
        candidates=candidates,
    )


_HEADER = (
    f"{'content':<10} {'round':>5} {'seats':>5} {'phase':<7} {'cand':>4} "
    f"{'observe':>9} {'legal cold':>11} {'legal warm':>11} {'x':>5} "
    f"{'waiting':>9} {'apply':>9} {'determinize':>12} {'greedy cpu':>11}"
)


def _row(sample: Sample) -> str:
    return (
        f"{sample.content_set:<10} {sample.round:>5} {sample.players:>5} {sample.phase:<7} "
        f"{sample.candidates:>4} "
        f"{sample.observe * 1000:>9.2f} {sample.legal_cold * 1000:>11.2f} "
        f"{sample.legal_warm * 1000:>11.2f} {sample.speedup:>4.1f}x "
        f"{sample.waiting * 1000:>9.2f} {sample.apply * 1000:>9.2f} "
        f"{sample.determinize * 1000:>12.2f} {sample.greedy * 1000:>11.2f}"
    )


def _content_summary(samples: Sequence[Sample]) -> list[str]:
    """Median timings per content set (a PAX run and an official run must be compared apart)."""
    groups: dict[str, list[Sample]] = {}
    for sample in samples:
        groups.setdefault(sample.content_set, []).append(sample)
    lines: list[str] = []
    for content_set in sorted(groups):
        group = groups[content_set]
        medians = {
            name: statistics.median([getattr(sample, name) for sample in group]) * 1000
            for name in ("observe", "legal_cold", "legal_warm", "waiting", "apply", "greedy")
        }
        lines.append(
            f"  {content_set}: {len(group)} position(s), median observe "
            f"{medians['observe']:.2f} ms, legal cold {medians['legal_cold']:.2f} ms, "
            f"legal warm {medians['legal_warm']:.2f} ms, waiting {medians['waiting']:.2f} ms, "
            f"apply {medians['apply']:.2f} ms, greedy cpu {medians['greedy']:.2f} ms"
        )
    return lines


def run(
    seeds: dict[int, int] | None = None, content: str = "official"
) -> list[Sample]:
    """Measures every (players, round) position on ``content``; times are MILLISECONDS."""
    if content not in CONTENT_CHOICES:
        raise ValueError(f"--content must be one of {', '.join(CONTENT_CHOICES)}.")
    content_set = PAX if content == "pax" else OFFICIAL
    offsets = seeds or {3: 11, 6: 12}
    print(_HEADER)
    samples: list[Sample] = []
    for factions, seed_offset in ((THREE, offsets[3]), (SIX, offsets[6])):
        for index, round_number in enumerate(ROUNDS):
            played = position(round_number, factions, seed_offset + index, content_set)
            sample = measure(played)
            samples.append(sample)
            print(_row(sample), flush=True)
    summary = _content_summary(samples)
    if summary:
        print("Median per content set:")
        for line in summary:
            print(line)
    return samples


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.arena.bench",
        description="Measure the cost of one bot decision on seeded positions.",
    )
    parser.add_argument("--content", choices=CONTENT_CHOICES, default="official",
                        help="content set of every position: official or PAX 1.0 "
                             "(default official)")
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Entry point: ``uv run python -m src.arena.bench [--content official|pax]``."""
    args = _parser().parse_args(list(argv) if argv is not None else None)
    print(
        "ms per operation, median of "
        f"{REPEATS} runs; 'cold' = no hook memo, 'warm' = the default "
        "(same position, same run - only the ratio is meaningful on a busy machine); "
        f"'greedy cpu' = mean CPU time of one greedy simulated move (_lookahead), "
        f"mean over all candidates x {GREEDY_REPEATS} activations (T-0900); "
        f"content {args.content}"
    )
    run(content=args.content)


if __name__ == "__main__":
    main()
