"""Simulation parity with and without the T-0900 caches (covered_components + hook memo + index).

On several positions (action phase, invasion, open fight, agenda/reaction window;
official and PAX) the legal list, the state after every legal move, and ``greedy``'s
``_lookahead`` value for it must be exactly the same, with the new caches and with them
disabled (uncached bodies, no memo scopes, index rebuilt by a full walk on every read).
Each position carries a component whose hook is asked REPEATEDLY inside one memo scope
and decides part of the outcome (movement bonuses, commit-from-planets, Antimass
retreats, a planet-value swap in the vote, Quash in the agenda window), so a stale memo
entry changes the answer, so a stale entry makes this test red on every position.
No test here measures seconds - speed is the bench's job
(``src/arena/bench.py``, ``greedy cpu`` column).
"""

from __future__ import annotations

import contextlib
import random
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from src.arena import bench
from src.core import faction_components, planet_stats, rules_hooks
from src.core.game_state import GameState, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.hooks.technologies import ANTIMASS_ALIAS
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, HookSource
from src.core.variants import PAX
from src.engine import simulate
from src.engine.action_base import EngineContext
from src.engine.algorithms import greedy as greedy_algo
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.engine.test_greedy import NOW, _action_fixture, _fill_controlled
from tests.engine.test_legal_choices import _voting_state


@contextmanager
def _without_caches() -> Iterator[None]:
    """Disable ALL T-0900 caches: no memo scopes, covered recomputed, index off.

    The index stand-in rebuilds the by-point dict by a full registry walk on EVERY read
    (the pre-T-0900 shape), so a stale index entry cannot hide in the baseline either.
    """
    real_memoize = rules_hooks.memoize_hooks
    real_covered = rules_hooks.covered_components
    real_index = rules_hooks._hooks_by_point

    def uncached_index() -> dict[str, tuple[Any, ...]]:
        built: dict[str, list[Any]] = {}
        for hook in rules_hooks._REGISTRY:
            built.setdefault(hook.point, []).append(hook)
        return {point: tuple(hooks) for point, hooks in built.items()}

    rules_hooks.memoize_hooks = lambda *states: contextlib.nullcontext()  # type: ignore[assignment]
    rules_hooks.covered_components = lambda registry=None: (
        rules_hooks._covered_components_uncached(registry)
    )
    rules_hooks._hooks_by_point = uncached_index
    try:
        yield
    finally:
        rules_hooks.memoize_hooks = real_memoize
        rules_hooks.covered_components = real_covered
        rules_hooks._hooks_by_point = real_index


def _register_move_bonus() -> None:
    """A +1 movement hook for the holder of the test technology (decisive when asked twice
    inside one memo scope: the second answer must still be +1). Caller owns the tech."""
    src = HookSource(rules_hooks.SOURCE_TECHNOLOGY, "t0900tech")
    rules_hooks.register(
        rules_hooks.POINT_MOVEMENT_MOVE_VALUE, src, HookKind.MODIFY
    )(lambda _s, _p, _c: 1)


def _apply_dump(table_state: GameState, grid: HexGrid, registry: Any, action: Any) -> Any:
    """State dump after applying ``action`` on a clone, or the refusal (type + message)."""
    table = simulate.Table(state=table_state.clone(), grid=grid, registry=registry, now=NOW)
    try:
        table.apply(action)
    except Exception as exc:  # noqa: BLE001 - a refusal is an outcome to compare, not a failure
        return ("rejected", type(exc).__name__, str(exc))
    return table.state.model_dump(mode="json")


def _position_outcomes(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, pid: str
) -> tuple[Any, ...]:
    """(legal list, playability rows, [(state after move, _lookahead value)]). One mode.

    The playability rows are part of the outcome because ``covered_components`` feeds
    their ``implemented`` flags (that is its only effect on anything a bot sees): a wrong
    covered set flips passive components to not-implemented and the rows differ.
    """
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    rows = faction_components.playability(state, registry, pid)
    observation = observe(state, ctx, pid)
    legal = legal_actions(observation, ctx)
    assert legal, "the position must offer moves"
    legal_dump = [action.model_dump(mode="json") for action in legal]
    # The shared bench setup: same determinize/settings/odds-cache a real decision uses.
    table, weights, continuation, odds_cache, draw_share, earlier_share = bench.greedy_pass_setup(
        observation, ctx, seed=3
    )
    base = table.state
    outcomes: list[Any] = []
    for action in legal:
        value = greedy_algo._lookahead(
            table, action, pid, weights, continuation, random.Random(0),
            odds_cache, draw_share, earlier_share,
        )
        outcomes.append((_apply_dump(base, grid, registry, action), value))
    return legal_dump, rows, outcomes


def _assert_parity(state: GameState, grid: HexGrid, registry: StaticDataRegistry, pid: str) -> None:
    with _without_caches():
        without = _position_outcomes(state, grid, registry, pid)
    with_caches = _position_outcomes(state, grid, registry, pid)
    assert with_caches == without


def test_parity_action_phase_official() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    state.players["p1"].technologies.append("t0900tech")
    with rules_hooks.temporary_hooks():
        _register_move_bonus()
        _assert_parity(state, grid, registry, "p1")


def test_parity_invasion_official() -> None:
    """Movement step of an invasion: two ship types with cargo, a defended planet waiting.

    The movement bonus hook is asked per ship type and per destination inside the
    tactical-move listing (and again on the invasion continuation), so a stale second
    answer changes the move candidates. Commit-from-planets stays registered as the
    invasion-specific permit the continuation's probe asks about.
    """
    state, grid, registry, target, planet = _action_fixture()
    home = state.players["p1"].home_position
    assert home is not None
    state.systems[home].space_units["p1"] = {"carrier": 1, "destroyer": 1}
    state.systems[target].planet_owners[planet] = "p2"
    state.systems[target].planet_units.setdefault(planet, {})["p2"] = {"infantry": 2}
    if "p1" not in state.systems[target].command_tokens:
        state.systems[target].command_tokens.append("p1")
    state.active_system = target
    state.tactical_step = TacticalStep.MOVEMENT
    state.players["p1"].technologies.append("t0900tech")
    src = HookSource(rules_hooks.SOURCE_TECHNOLOGY, "t0900tech")
    with rules_hooks.temporary_hooks():
        _register_move_bonus()
        rules_hooks.register(
            rules_hooks.POINT_INVASION_COMMIT_FROM_PLANETS, src, HookKind.PERMIT
        )(lambda _s, _p, _c: True)
        _assert_parity(state, grid, registry, "p1")


def test_parity_open_fight_official() -> None:
    from tests.test_retreat import _grid as retreat_grid
    from tests.test_retreat import _state as retreat_state

    registry = StaticDataRegistry()
    grid = retreat_grid()
    # Movement step into the asteroid field (103) held by an enemy fleet: entering it
    # needs the Antimass permit, asked per ship type (cruiser, destroyer) and per route
    # inside the tactical-move listing - a stale second answer drops the destroyer (or
    # the whole move) from the candidates the bot's continuation then plays into combat.
    state = retreat_state(
        {"p1": {"cruiser": 1, "destroyer": 1}},
        presence={"103": {"p2": {"dreadnought": 3}}},
    )
    state.players["p1"].technologies = [ANTIMASS_ALIAS]
    state.players["p1"].faction = "sol"
    state.systems["103"].command_tokens.append("p1")
    state.active_system = "103"
    state.tactical_step = TacticalStep.MOVEMENT
    _assert_parity(state, grid, registry, "p1")


def test_parity_agenda_reaction_window_official() -> None:
    """Votes whose settlement opens reaction (Sabotage) pauses: eligible_players runs.

    Decisive components: p2 is the Xxcha player holding Quash (the agenda-window
    component user), and p1's 6-influence planet has its values swapped by a hook -
    ``planet_stats`` asks the swap hook once per planet during the vote listing, so a
    stale second answer changes the vote candidates themselves.
    """
    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1, 4, 6], "p2": [2], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    for player in state.players.values():
        player.private.action_cards = ["sabo1", "distinguished"]
        player.trade_goods = 3
    state.players["p2"].faction = "xxcha"  # Quash holder (needs a strategy token)
    state.players["p2"].strategic_cc = 1
    state.players["p1"].faction = "sol"
    state.players["p1"].technologies.append("t0900tech")
    # ``planet_stats`` only consults the swap hook while some lasting effect is in play.
    from src.core import active_effects
    from src.core.game_events import Duration

    active_effects.add_effect(state, "tests:t0900_swap_gate", Duration.PHASE, owner="p1")
    six = next(
        planet
        for planet, owner in state.systems["101"].planet_owners.items()
        if owner == "p1" and planet_stats.influence_of(state, registry, planet) == 6
    )
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    src = HookSource(rules_hooks.SOURCE_TECHNOLOGY, "t0900tech")
    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            rules_hooks.POINT_PLANET_SWAP_VALUES, src, HookKind.FORBID
        )(lambda _s, _p, _c: {six})
        _assert_parity(state, grid, registry, "p1")


def test_parity_action_phase_pax() -> None:
    played = bench.position(1, bench.THREE, 11, PAX)
    state = played.state
    pid = state.active_player_id or next(iter(state.players))
    state.players[pid].technologies.append("t0900tech")
    with rules_hooks.temporary_hooks():
        _register_move_bonus()
        _assert_parity(state, played.grid, played.registry, pid)
