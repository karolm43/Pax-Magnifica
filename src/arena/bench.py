"""Bot benchmark: what one decision costs on seeded positions (T-0017, ``docs/bot/PLAN.md``).

``uv run python -m src.arena.bench`` builds seeded games (``core.new_game.create_game``, the
same factory the arena uses), plays each one forward with the passive policy (first candidate)
and prints, for a real position of round 1, 3 and 6 with 3 and 6 players:

* ``observe`` - ``engine.observation.observe`` (the strict projection a bot may see);
* ``legal`` (active seat) and ``legal`` (waiting seat) - ``engine.legal.legal_actions``;
* ``apply`` - ``engine.actions.apply_and_settle`` of the default candidate;
* ``determinize`` - ``engine.simulate.determinize`` (a private state for a playout).

``legal`` is printed twice, ``cold`` (no hook memo scope, ``legal_actions(..., cache=False)``)
and ``warm`` (the default). Both numbers come from the SAME position in the same run: other
agents load the machine, so only the ratio means anything.

The clock lives here, not in ``src/engine`` (which may not import ``time``), and a benchmark is
never part of ``pytest`` (``src/engine/CLAUDE.md`` "Tests & QA").
"""

from __future__ import annotations

import functools
import random
import statistics
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, cast

from src.arena.match import Seat, arena_registry, arena_variants
from src.core.game_state import GameState, Phase
from src.core.new_game import NewGameOptions, create_game
from src.core.setup_service import PlayerSetupInput
from src.engine import simulate
from src.engine.actions import EngineContext, apply_and_settle
from src.engine.legal import legal_actions
from src.engine.observation import observe

PASSIVE: simulate.Policy = lambda _player_id, legal: legal  # noqa: E731 - the passive bot
"""Take the generator's first (safe default) candidate, falling through the rest on failure."""

THREE: tuple[str, ...] = ("xxcha", "letnev", "jolnar")
SIX: tuple[str, ...] = ("sol", "letnev", "hacan", "jolnar", "arborec", "mentak")

ROUNDS: tuple[int, ...] = (1, 3, 6)
REPEATS = 3
"""Measures per operation; the MEDIAN is reported (a single sample is noise on a busy machine)."""

_SEEK_STEPS = 4000
"""Safety cap while playing forward to the next interesting position."""


@dataclass(frozen=True)
class Sample:
    """Times (seconds) of one position, per operation."""

    round: int
    players: int
    phase: str
    observe: float
    legal_cold: float
    legal_warm: float
    waiting: float
    apply: float
    determinize: float
    candidates: int

    @property
    def speedup(self) -> float:
        return self.legal_cold / self.legal_warm if self.legal_warm else 0.0


def table(factions: Sequence[str], seed: int) -> simulate.Table:
    """A ready game (map, factions, decks) for ``seed`` - exactly what the arena plays."""
    registry = arena_registry()
    variant_ids, agenda_variant = arena_variants()
    seats = [
        Seat(player_id=f"p{index + 1}", faction_id=faction, name=f"bench-{index + 1}")
        for index, faction in enumerate(factions)
    ]
    options = NewGameOptions(
        players=cast("Sequence[PlayerSetupInput]", seats),
        random_map=True,
        variant_ids=variant_ids,
        agenda_variant=agenda_variant,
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


def position(round_number: int, factions: Sequence[str], seed: int) -> simulate.Table:
    """Plays ``factions`` forward to the first action-phase position of ``round_number``."""
    played = table(factions, seed)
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


def measure(
    played: simulate.Table, clock: Callable[[], float] = time.perf_counter
) -> Sample:
    """Times the four operations on one position (the median of ``REPEATS`` runs)."""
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
    return Sample(
        round=state.round_number,
        players=len(seats),
        phase=state.phase.value,
        observe=_best(observe_times),
        legal_cold=_best(cold),
        legal_warm=_best(warm),
        waiting=_best(waiting_times),
        apply=_best(apply_times),
        determinize=_best(det_times),
        candidates=candidates,
    )


_HEADER = (
    f"{'round':>5} {'seats':>5} {'phase':<7} {'cand':>4} "
    f"{'observe':>9} {'legal cold':>11} {'legal warm':>11} {'x':>5} "
    f"{'waiting':>9} {'apply':>9} {'determinize':>12}"
)


def _row(sample: Sample) -> str:
    return (
        f"{sample.round:>5} {sample.players:>5} {sample.phase:<7} {sample.candidates:>4} "
        f"{sample.observe * 1000:>9.2f} {sample.legal_cold * 1000:>11.2f} "
        f"{sample.legal_warm * 1000:>11.2f} {sample.speedup:>4.1f}x "
        f"{sample.waiting * 1000:>9.2f} {sample.apply * 1000:>9.2f} "
        f"{sample.determinize * 1000:>12.2f}"
    )


def run(seeds: dict[int, int] | None = None) -> list[Sample]:
    """Measures every (players, round) position; times in the table are MILLISECONDS."""
    offsets = seeds or {3: 11, 6: 12}
    print(_HEADER)
    samples: list[Sample] = []
    for factions, seed_offset in ((THREE, offsets[3]), (SIX, offsets[6])):
        for index, round_number in enumerate(ROUNDS):
            played = position(round_number, factions, seed_offset + index)
            sample = measure(played)
            samples.append(sample)
            print(_row(sample), flush=True)
    return samples


def main() -> None:
    """Entry point: ``uv run python -m src.arena.bench``."""
    print(
        "ms per operation, median of "
        f"{REPEATS} runs; 'cold' = no hook memo, 'warm' = the default "
        "(same position, same run - only the ratio is meaningful on a busy machine)"
    )
    run()


if __name__ == "__main__":
    main()
