"""Planner bot (T-0897, R65 65.11): plans an action and keeps to the plan.

Positions are the greedy fixture (``test_greedy._action_fixture``): a free planet next to
home, one carrier and one infantry. Budgets here are fixed ITERATION limits or deadlines on
injected fake clocks (never a wall clock), so the decisions are reproducible on any machine.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Callable
from typing import Any

import pytest

from src.core import agenda_phase, battle, planet_stats, system_planets
from src.core.combat import resolve_unit_variant
from src.core.game_state import (
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    StatusPhaseState,
    StatusStep,
    StrategyResolution,
    SystemState,
    TacticalStep,
    TimingWindow,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine import actions_tactical as act_t
from src.engine import compute, prescore
from src.engine import plan as plan_module
from src.engine.action_base import EngineContext
from src.engine.actions import Action, apply_and_settle
from src.engine.algorithms import greedy as greedy_module
from src.engine.algorithms import planner as planner_module
from src.engine.legal import legal_actions
from src.engine.observation import Observation, observe
from tests.engine.test_greedy import NOW, _action_fixture, _controlled, _fill_controlled
from tests.engine.test_greedy_positions import _leadership_state, _parking_probe_state
from tests.engine.test_legal_choices import _voting_state

_ITERATIONS = 40


def _decide(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    *,
    seed: int = 0,
    iterations: int = _ITERATIONS,
    memory: Any = None,
    params: dict[str, Any] | None = None,
) -> tuple[EngineContext, Observation, list[Action], compute.DecisionResult]:
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = legal_actions(observation, ctx)
    request = compute.DecisionRequest(
        observation=observation,
        legal=tuple(legal),
        algorithm=planner_module.NAME,
        params=dict(params or {}),
        seed=seed,
        max_iterations=iterations,
        placements=tuple(grid.to_placements()),
        memory=memory,
    )
    result = planner_module.planner(
        request,
        compute.DecisionContext(
            engine=ctx,
            budget=compute.Budget(max_iterations=iterations),
            rng=random.Random(seed),
        ),
    )
    return ctx, observation, legal, result


def _play_fixture(
    *, seed: int = 0, iterations: int = _ITERATIONS, steps: int = 12
) -> tuple[GameState, HexGrid, StaticDataRegistry, str, str, list[str], list[int]]:
    state, grid, registry, target, planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    memory: Any = None
    reasons: list[str] = []
    spent: list[int] = []
    for _ in range(steps):
        if _controlled(state, planet):
            break
        ctx, _obs, legal, result = _decide(
            state, grid, registry, seed=seed, iterations=iterations, memory=memory
        )
        moves = result.moves(legal)
        assert moves, "the bot has a move in its action phase"
        reasons.append(result.reason or "")
        spent.append(result.iterations)
        state = apply_and_settle(state, ctx, moves[0])
        memory = result.memory
    return state, grid, registry, target, planet, reasons, spent


# --- The plan is made and kept --------------------------------------------------------------------


def test_planner_takes_the_free_planet_following_its_plan() -> None:
    state, _grid, _registry, _target, planet, reasons, spent = _play_fixture(seed=0)

    assert _controlled(state, planet)
    assert planet in state.players["p1"].controlled_planets
    assert reasons[0].startswith("new plan"), reasons
    assert "; best rejected: " in reasons[0] and "(value " in reasons[0], reasons[0]
    followed = [index for index, reason in enumerate(reasons) if reason.startswith("followed")]
    assert followed, reasons  # later decisions carried the plan out, not a fresh search
    assert all(spent[index] == 0 for index in followed)  # following a plan spends nothing


def test_planner_in_a_worker_process_follows_its_plan() -> None:
    """The same loop through a process Executor: memory and plan cross the pickle boundary."""
    state, grid, registry, _target, planet = _action_fixture()
    executor = compute.Executor("process", workers=1, registry=registry)
    memory: Any = None
    reasons: list[str] = []

    async def scenario() -> Any:
        nonlocal state, memory
        ctx = EngineContext(registry=registry, grid=grid, now=NOW)
        for _ in range(10):
            if _controlled(state, planet):
                break
            observation = observe(state, ctx, "p1")
            legal = legal_actions(observation, ctx)
            request = compute.DecisionRequest(
                observation=observation,
                legal=tuple(legal),
                algorithm=planner_module.NAME,
                seed=0,
                max_iterations=_ITERATIONS,
                placements=tuple(grid.to_placements()),
                memory=memory,
            )
            result = await executor.run_async(request)
            assert not result.fallback, result.error
            reasons.append(result.reason or "")
            state = apply_and_settle(state, ctx, result.moves(legal)[0])
            memory = result.memory
        return state

    try:
        final = asyncio.run(scenario())
    finally:
        executor.close()

    assert _controlled(final, planet)
    assert any(reason.startswith("followed plan") for reason in reasons), reasons


def test_a_changed_board_voids_the_plan_and_replans() -> None:
    state, grid, registry, target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    _c, _o, legal, first = _decide(state, grid, registry, seed=0)
    state = apply_and_settle(state, ctx, legal[first.order[0]])
    assert first.memory is not None
    state.systems[target].space_units["p2"] = {"destroyer": 1}  # a new enemy unit appears

    _c2, _o2, _l2, result2 = _decide(state, grid, registry, seed=0, memory=first.memory)

    assert (result2.reason or "").startswith("plan void: the board changed"), result2.reason
    assert result2.order  # the game goes on with a fresh decision


# --- Prescore order alone (step 4): the right move is among the first five ------------------------


def _top5(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, pid: str = "p1"
) -> list[Action]:
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, pid)
    legal = legal_actions(observation, ctx)
    order = prescore.order(tuple(legal), observation, ctx)
    assert order[0] == 0  # the safe default is always tried first
    assert sorted(order) == list(range(len(legal)))
    return [legal[index] for index in order[:5]]


def _full_order(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, pid: str = "p1"
) -> tuple[list[Action], list[int]]:
    """(legal candidates, their full prescore order) for prescore-decided assertions."""
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, pid)
    legal = legal_actions(observation, ctx)
    return legal, prescore.order(tuple(legal), observation, ctx)


def _assert_top5(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    predicate: Callable[[Action], bool],
    label: str,
    pid: str = "p1",
) -> None:
    top = _top5(state, grid, registry, pid)
    assert any(predicate(action) for action in top), (
        f"{label}: none of {[a.kind for a in top]} is the right move"
    )


def test_prescore_ranks_the_obvious_moves_first() -> None:
    state, grid, registry, target, _planet = _action_fixture()
    _assert_top5(
        state, grid, registry,
        lambda a: a.kind == "tactical_activate" and a.position == target,
        "activate the free planet system",
    )
    # Prescore-decided: right after the safe default, the target activation comes first
    # (the planet value ranks it above every other activation, generator order aside).
    legal, order = _full_order(state, grid, registry)
    second = legal[order[1]]
    assert second.kind == "tactical_activate" and second.position == target


def test_prescore_on_the_greedy_positions() -> None:
    # Score the winning objective.
    state, grid, registry, _t, _p = _action_fixture()
    state.phase = Phase.STATUS
    state.status = StatusPhaseState(step=StatusStep.SCORE_OBJECTIVES)
    state.active_player_id = "p1"
    from src.core import objectives

    scoreable = None
    for oid in objectives.deck_card_ids(registry, "public_stage_1_objective", state):
        state.objectives.revealed = [oid]
        if oid in objectives.scoreable_public_objectives(state, registry, grid, "p1"):
            scoreable = oid
            break
    assert scoreable is not None
    _assert_top5(
        state, grid, registry,
        lambda a: isinstance(a, act.StatusScore) and a.objective_id == scoreable,
        "score the objective",
    )

    # Land all troops on the undefended planet.
    state, grid, registry, target, planet = _action_fixture()
    state.systems[target].space_units["p1"] = {"infantry": 3}
    state.active_system = target
    state.tactical_step = TacticalStep.INVASION
    state.invasion = InvasionState(position=target, attacker="p1", phase=InvasionPhase.COMMIT)
    _assert_top5(
        state, grid, registry,
        lambda a: a.kind == "invasion_commit"
        and getattr(a, "commits", None) == {planet: {"infantry": 3}},
        "land all troops",
    )

    # Do not attack a far stronger fleet: the pass (index 0) is in the first five.
    state, grid, registry, target, planet = _action_fixture()
    state.systems[target].space_units["p2"] = {"dreadnought": 3}
    state.systems[target].planet_owners[planet] = "p2"
    state.systems[target].planet_units.setdefault(planet, {})["p2"] = {"infantry": 2}
    _assert_top5(state, grid, registry, lambda a: a.kind == "turn_pass", "pass, not attack")
    # Prescore-decided: the strong fleet's system ranks BELOW every other activation
    # (planet value minus its defenders), so the search spends its tries elsewhere first.
    legal, order = _full_order(state, grid, registry)
    activation_positions = [
        getattr(legal[index], "position", None)
        for index in order
        if legal[index].kind == "tactical_activate"
    ]
    assert activation_positions[-1] == target

    # Do not strip home: ending the step is among the first five.
    state, grid, registry, target, _planet = _action_fixture()
    home = state.players["p1"].home_position
    assert home is not None
    enemy = sorted(set(grid.neighbors(home)) - {target})[0]
    if enemy not in state.systems:
        state.systems[enemy] = SystemState(position=enemy, system_id=grid.system_id_at(enemy))
    state.systems[enemy].space_units["p2"] = {"dreadnought": 3}
    if "p1" not in state.systems[target].command_tokens:
        state.systems[target].command_tokens.append("p1")
    state.active_system = target
    state.tactical_step = TacticalStep.MOVEMENT
    _assert_top5(
        state, grid, registry,
        lambda a: a.kind in ("tactical_end", "tactical_next"),
        "end the step, keep the home fleet",
    )

    # Leave home when no enemy is near: a cargo move is in the first five.
    state, grid, registry, target, _planet = _action_fixture()
    if "p1" not in state.systems[target].command_tokens:
        state.systems[target].command_tokens.append("p1")
    state.active_system = target
    state.tactical_step = TacticalStep.MOVEMENT
    _assert_top5(
        state, grid, registry,
        lambda a: a.kind == "tactical_move" and bool(getattr(a, "cargo", None)),
        "move with cargo to the free planet",
    )

    # Attack one destroyer with three dreadnoughts staged next door.
    state, grid, registry, target, planet = _action_fixture()
    home = state.players["p1"].home_position
    assert home is not None
    staging = sorted(set(grid.neighbors(target)) - {home})[-1]
    for neighbour in sorted(grid.neighbors(staging)):
        if neighbour == target:
            continue
        neighbour_planets = system_planets.planets_of_system(state, registry, neighbour, grid)
        system = state.systems.get(neighbour)
        free_planets = [
            p for p in neighbour_planets if system is None or p not in system.planet_owners
        ]
        if not free_planets:
            continue
        if system is None:
            system = SystemState(position=neighbour, system_id=grid.system_id_at(neighbour))
            state.systems[neighbour] = system
        system.destroyed_planets = [*system.destroyed_planets, *free_planets]
    if staging not in state.systems:
        state.systems[staging] = SystemState(position=staging, system_id=grid.system_id_at(staging))
    state.systems[staging].space_units["p1"] = {"dreadnought": 3}
    state.systems[home].space_units["p1"] = {}
    state.players["p1"].strategic_cc = 0
    state.systems[target].space_units["p2"] = {"destroyer": 1}
    state.systems[target].planet_owners[planet] = "p2"
    state.systems[target].planet_units.setdefault(planet, {})["p2"] = {"infantry": 2}
    _assert_top5(
        state, grid, registry,
        lambda a: a.kind == "tactical_activate" and a.position == target,
        "attack the lone destroyer",
    )


def test_prescore_on_votes_secondaries_research_and_production() -> None:
    # The deciding 6-planet vote (Minister of Antiquities shape).
    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1, 4, 6], "p2": [2], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    six = next(
        p for p, o in state.systems["101"].planet_owners.items()
        if o == "p1" and planet_stats.influence_of(state, registry, p) == 6
    )
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    _assert_top5(
        state, grid, registry,
        lambda a: isinstance(a, act.AgendaVote) and a.outcome == "p1" and list(a.planets) == [six],
        "deciding vote",
    )

    # Diplomacy secondary before passing.
    state, grid, registry, _t, _p = _action_fixture()
    player = state.players["p1"]
    player.strategic_cc = max(1, player.strategic_cc)
    player.exhausted_planets = list(player.controlled_planets)
    state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY, queue=["p1"],
        context={"initiative": 2, "cost": 1, "free": ""},
    )
    _assert_top5(
        state, grid, registry,
        lambda a: isinstance(a, act.StrategySecondary)
        and a.execute
        and bool(a.payload.get("planets")),
        "follow Diplomacy",
    )

    # Free research.
    state, grid, registry, _t, _p = _action_fixture()
    state.pending_strategy = StrategyResolution(
        initiative=7, owner_id="p1", step="research", draft={}
    )
    _assert_top5(
        state, grid, registry,
        lambda a: isinstance(a, act.StrategyPrimaryStep) and bool(a.payload.get("tech")),
        "research when free",
    )

    # Produce at the space dock.
    state, grid, registry, _t, _p = _action_fixture()
    home = state.players["p1"].home_position
    assert home is not None
    home_planet = next(iter(state.systems[home].planet_units))
    state.systems[home].planet_units[home_planet].setdefault("p1", {})["spacedock"] = 1
    state.active_system = home
    state.tactical_step = TacticalStep.PRODUCTION
    state.production_used = 0
    state.players["p1"].trade_goods = 10
    _assert_top5(state, grid, registry, lambda a: a.kind == "tactical_produce", "produce")
    # Prescore-decided: the first produce variant in the order is the costliest bundle.
    legal, order = _full_order(state, grid, registry)

    def _cost(action: Action) -> float:
        player = state.players["p1"]
        total = 0.0
        for item in getattr(action, "orders", ()) or ():
            unit = resolve_unit_variant(
                registry, player.faction, list(player.technologies), item.base_type
            )
            total += item.count * (float(unit.cost) if unit and unit.cost else 0.0)
        return total

    produces = [index for index in order if legal[index].kind == "tactical_produce"]
    assert produces
    assert _cost(legal[produces[0]]) >= max(
        _cost(a) for a in legal if a.kind == "tactical_produce"
    )

    # Buy a token with spare influence, and buy none when an objective needs the planets.
    state, grid, registry = _leadership_state([])
    _assert_top5(
        state, grid, registry,
        lambda a: isinstance(a, act.StrategyPrimaryStep)
        and bool(a.payload.get("planets") or a.payload.get("trade_goods")),
        "buy a token",
    )
    state, grid, registry = _leadership_state(["sway_council"])
    # Prescore-decided: it still ranks a spending variant first (its spend score) — the
    # simulation, not the prescore, must refuse it, which the greedy position test covers.
    legal, order = _full_order(state, grid, registry)
    first_step = legal[order[1]]
    assert isinstance(first_step, act.StrategyPrimaryStep)
    assert first_step.payload.get("planets") or first_step.payload.get("trade_goods")

    # Abstain when no vote changes the result: prescore's first VOTE variant is the only
    # vote for the seat itself (its own-outcome bonus), even though abstaining is index 0.
    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1], "p2": [2], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    legal, order = _full_order(state, grid, registry)
    first_vote = next(legal[index] for index in order if legal[index].kind == "agenda_vote")
    only_planet = next(p for p, o in state.systems["101"].planet_owners.items() if o == "p1")
    assert isinstance(first_vote, act.AgendaVote)
    assert first_vote.outcome == "p1" and list(first_vote.planets) == [only_planet]

    # Parking beside the rival's home never beats the free planet.
    state, grid, registry, target = _parking_probe_state()
    _assert_top5(
        state, grid, registry,
        lambda a: a.kind == "tactical_activate" and a.position == target,
        "take the free planet, not the parking spot",
    )


def test_prescore_on_retreat_executive_forced_and_production_skip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The remaining test_greedy_positions positions, where prescore has an opinion."""
    from tests.test_retreat import _grid as retreat_grid
    from tests.test_retreat import _state as retreat_state

    # Retreat a doomed fleet: prescore's first retreat variant announces the retreat.
    registry = StaticDataRegistry()
    grid = retreat_grid()
    state = retreat_state(
        {"p1": {"cruiser": 1}, "p2": {"dreadnought": 3}},
        presence={"101": {"p1": {"destroyer": 1}}},
    )
    current = battle.start_combat(state, grid, registry)
    while current.pending_window is not None and current.pending_window.current_responder == "p2":
        current = battle.announce_retreat(current, grid, "p2", announce=False)
    legal, _order = _full_order(current, grid, registry)
    stay, retreat = (a for a in legal if a.kind == "battle_announce_retreat")
    assert getattr(stay, "announce", None) is False
    assert getattr(retreat, "announce", None) is True
    # Prescore-decided: with the generator's stay-first order reversed behind a pinned
    # index 0, the announce bonus puts the retreat before staying (identity would not).
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(current, ctx, "p1")
    synthetic = (act.TurnPass(player_id="p1"), stay, retreat)
    synthetic_order = prescore.order(synthetic, observation, ctx)
    assert synthetic_order == [0, 2, 1]

    # Deciding vote under Executive Order (p2 decides, p1 opened the agenda).
    registry = StaticDataRegistry()
    used: set[str] = set()
    from tests.engine.test_legal_choices import _planet_by_influence

    owners: dict[str, str] = {}
    for pid, values in {"p1": [2], "p2": [6], "p3": [5]}.items():
        for value in values:
            owners[_planet_by_influence(registry, value, used)] = pid
    state = GameState(
        phase=Phase.ACTION,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p3",
        active_player_id="p1",
        custodians_removed=True,
        players={p: _player(p) for p in ("p1", "p2", "p3")},
    )
    state.decks.agenda_deck = ["minister_antiquities"]
    state.decks.agenda_deck_seeded = True
    state.systems["101"] = SystemState(position="101", system_id="1", planet_owners=owners)
    state = agenda_phase.open_executive_agenda(state, registry, "p1")
    _fill_controlled(state)
    six = next(p for p, o in owners.items() if o == "p2")
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    legal, order = _full_order(state, grid, registry, pid="p2")
    first_vote = next(legal[index] for index in order if legal[index].kind == "agenda_vote")
    assert isinstance(first_vote, act.AgendaVote)
    assert first_vote.outcome == "p2" and list(first_vote.planets) == [six]

    # A forced required outcome: prescore's required-outcome bonus puts a vote for the
    # required outcome first among votes even when it cannot win outright.
    monkeypatch.setattr(
        agenda_phase,
        "required_outcomes",
        lambda _state, pid: frozenset({"p1"}) if pid == "p1" else frozenset(),
    )
    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1, 4], "p2": [2], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    legal, order = _full_order(state, grid, registry)
    first_vote = next(legal[index] for index in order if legal[index].kind == "agenda_vote")
    assert isinstance(first_vote, act.AgendaVote) and first_vote.outcome == "p1"

    # Production that breaks a scoreable objective: prescore still ranks the costliest
    # bundle first (its opinion); skipping is index 0 and the simulation must refuse it.
    from src.core.card_amounts import spend_amount

    state, grid, registry, _t, _p = _action_fixture()
    home = state.players["p1"].home_position
    assert home is not None
    home_planet = next(iter(state.systems[home].planet_units))
    state.systems[home].planet_units[home_planet].setdefault("p1", {})["spacedock"] = 1
    state.active_system = home
    state.tactical_step = TacticalStep.PRODUCTION
    state.production_used = 0
    state.objectives.revealed = ["monument"]
    jord_resources = planet_stats.resources_of(state, registry, home_planet)
    state.players["p1"].trade_goods = spend_amount(registry, "monument") - jord_resources
    legal, order = _full_order(state, grid, registry)
    first_produce = next(legal[index] for index in order if legal[index].kind == "tactical_produce")
    player = state.players["p1"]

    def bundle_cost(action: Action) -> float:
        total = 0.0
        for item in getattr(action, "orders", ()) or ():
            unit = resolve_unit_variant(
                registry, player.faction, list(player.technologies), item.base_type
            )
            total += item.count * (float(unit.cost) if unit is not None and unit.cost else 0.0)
        return total

    assert bundle_cost(first_produce) == max(
        bundle_cost(a) for a in legal if a.kind == "tactical_produce"
    )
    assert legal[0].kind == "tactical_next"  # the skip stays the safe default


def _player(pid: str) -> Any:
    from src.core.game_state import PlayerState

    return PlayerState(player_id=pid, color=pid)


# --- Search: prescore reach, mean over luck, deadline, determinism --------------------------------


def test_a_good_move_last_on_the_list_is_found_with_a_small_budget() -> None:
    state, grid, registry, target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    generated = legal_actions(observation, ctx)
    target_activation = next(
        a for a in generated if a.kind == "tactical_activate" and a.position == target
    )
    # The good move stands LAST on the list (the safe default stays first, as generated).
    legal = tuple([a for a in generated if a != target_activation] + [target_activation])
    request = compute.DecisionRequest(
        observation=observation, legal=legal, algorithm=planner_module.NAME, seed=0,
        max_iterations=2,
    )
    result = planner_module.planner(
        request,
        compute.DecisionContext(
            engine=ctx, budget=compute.Budget(max_iterations=2), rng=random.Random(0)
        ),
    )
    top = legal[result.order[0]]
    assert top.kind == "tactical_activate" and top.position == target

    greedy_request = compute.DecisionRequest(
        observation=observation, legal=legal, algorithm="greedy", seed=0, max_iterations=2,
    )
    greedy_result = greedy_module.greedy(
        greedy_request,
        compute.DecisionContext(
            engine=ctx, budget=compute.Budget(max_iterations=2), rng=random.Random(0)
        ),
    )
    greedy_top = legal[greedy_result.order[0]]
    assert not (greedy_top.kind == "tactical_activate" and greedy_top.position == target)


def test_a_rare_lucky_try_loses_to_the_safe_gain_on_the_mean(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Candidate values are MEANS over rounds: one lucky try (100, then 0s) must not beat a
    solid 40 in every round — three seeds."""
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    safe = act.TurnPass(player_id="p1")
    lucky = act.SetupSecret(player_id="p1", objective_id="lucky")
    fillers = (
        act.TurnEnd(player_id="p1"),
        act.PhaseNext(player_id="p1"),
        act.RoundNext(player_id="p1"),
        act.TacticalEnd(player_id="p1"),
        act_t.TacticalActivate(player_id="p1", position="a"),
        act_t.TacticalActivate(player_id="p1", position="b"),
        act.SetupSecret(player_id="p1", objective_id="other"),
    )
    legal = (safe, lucky, *fillers)
    scripts: dict[int, list[float]] = {id(safe): [40.0] * 64, id(lucky): [100.0] + [0.0] * 63}
    calls: dict[int, int] = {}

    def fake_lookahead(_table: Any, action: Any, *_args: Any, **_kwargs: Any) -> float:
        values = scripts.setdefault(id(action), [0.0] * 64)
        index = calls.get(id(action), 0)
        calls[id(action)] = index + 1
        return values[min(index, len(values) - 1)]

    monkeypatch.setattr(greedy_module, "lookahead", fake_lookahead)
    for seed in (0, 1, 2):
        calls.clear()
        request = compute.DecisionRequest(
            observation=observation, legal=legal, algorithm=planner_module.NAME, seed=seed,
            max_iterations=40,
        )
        result = planner_module.planner(
            request,
            compute.DecisionContext(
                engine=ctx, budget=compute.Budget(max_iterations=40), rng=random.Random(seed)
            ),
        )
        assert result.order[0] == 0, (seed, result.order)  # the safe candidate, on its mean


def _scripted_legal() -> tuple[Action, ...]:
    return (
        act.SetupSecret(player_id="p1", objective_id="a"),
        act.SetupSecret(player_id="p1", objective_id="b"),
        act.SetupSecret(player_id="p1", objective_id="c"),
        act.SetupSecret(player_id="p1", objective_id="d"),
    )


def test_the_search_spends_the_whole_budget_on_two_finalists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """10 candidates: halving 10→5→3→2 spends ~18, then the finalists keep taking rounds
    until the budget is spent (the old stop-at-one search used only ~21 of 200)."""
    state, grid, registry, _t, _p = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = (
        act.TurnPass(player_id="p1"),
        act.TurnEnd(player_id="p1"),
        act.PhaseNext(player_id="p1"),
        act.RoundNext(player_id="p1"),
        act.TacticalEnd(player_id="p1"),
        act_t.TacticalActivate(player_id="p1", position="a"),
        act_t.TacticalActivate(player_id="p1", position="b"),
        act_t.TacticalActivate(player_id="p1", position="c"),
        act.SetupSecret(player_id="p1", objective_id="x"),
        act.SetupSecret(player_id="p1", objective_id="y"),
    )
    scores = {id(action): float(100 - 10 * i) for i, action in enumerate(legal)}

    def fake(_table: Any, action: Any, *_args: Any, **_kwargs: Any) -> float:
        return scores[id(action)]

    monkeypatch.setattr(greedy_module, "lookahead", fake)
    result = planner_module.planner(
        compute.DecisionRequest(
            observation=observation, legal=legal, algorithm=planner_module.NAME, seed=0,
            max_iterations=35,
        ),
        compute.DecisionContext(
            engine=ctx, budget=compute.Budget(max_iterations=35), rng=random.Random(0)
        ),
    )
    assert result.iterations == 35  # the budget was fully spent, finalists taking rounds
    assert result.error is None and not result.fallback


def test_the_plan_comes_from_the_best_try_not_the_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """Candidate A's tries are worth 5, 50, 6: the kept plan is the 50 try's sequence."""
    state, grid, registry, _t, _p = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = _scripted_legal()[:2]
    scripts: dict[str, list[float]] = {"a": [5.0, 50.0, 6.0], "b": [20.0, 20.0, 20.0]}
    calls: dict[str, int] = {}
    captured: list[Any] = []

    def fake(_table: Any, action: Any, *_args: Any, **_kwargs: Any) -> float:
        name = action.objective_id
        n = calls.get(name, 0)
        calls[name] = n + 1
        record = _args[-1] if _args else _kwargs.get("record")
        if record is not None:
            record.append(f"{name}-try{n + 1}")
        return scripts[name][min(n, len(scripts[name]) - 1)]

    def fake_build(_pid: str, trace: Any, _context: Any) -> None:
        captured.append(trace)
        return None

    monkeypatch.setattr(greedy_module, "lookahead", fake)
    monkeypatch.setattr(planner_module, "_build_plan", fake_build)
    result = planner_module.planner(
        compute.DecisionRequest(
            observation=observation, legal=legal, algorithm=planner_module.NAME, seed=0,
            max_iterations=6,
        ),
        compute.DecisionContext(
            engine=ctx, budget=compute.Budget(max_iterations=6), rng=random.Random(0)
        ),
    )

    assert getattr(legal[result.order[0]], "objective_id", None) == "a"  # mean 61/3 > 20
    assert captured and captured[0][1] == ["a-try2"]  # the best try, not the first


def test_a_cut_candidate_cannot_overtake_the_finalists_after_a_bad_later_round(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """C's lone first-round 95 is the best mean overall, but C was cut in round 1;
    finalists always rank before cut candidates, whatever later dice do to them."""
    state, grid, registry, _t, _p = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = _scripted_legal()
    scripts: dict[str, list[float]] = {
        "a": [100.0, 0.0, 0.0, 0.0, 0.0],
        "b": [99.0, 0.0, 0.0, 0.0, 0.0],
        "c": [95.0],
        "d": [0.0],
    }
    calls: dict[str, int] = {}

    def fake(_table: Any, action: Any, *_args: Any) -> float:
        name = action.objective_id
        n = calls.get(name, 0)
        calls[name] = n + 1
        return scripts[name][min(n, len(scripts[name]) - 1)]

    monkeypatch.setattr(greedy_module, "lookahead", fake)
    result = planner_module.planner(
        compute.DecisionRequest(
            observation=observation, legal=legal, algorithm=planner_module.NAME, seed=0,
            max_iterations=12,
        ),
        compute.DecisionContext(
            engine=ctx, budget=compute.Budget(max_iterations=12), rng=random.Random(0)
        ),
    )

    top_two = [getattr(legal[index], "objective_id", None) for index in result.order[:2]]
    assert top_two == ["a", "b"]
    assert "c" not in top_two


def test_all_candidates_of_a_round_share_one_determinization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every candidate of a round is tried on the SAME hidden cards and dice seed; the
    next round draws fresh ones."""
    state, grid, registry, _t, _p = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = _scripted_legal()
    seen: list[tuple[int, int]] = []

    def fake(table: Any, _action: Any, *_args: Any) -> float:
        seen.append((id(table.state), table.state.rng_seed))
        return 1.0

    monkeypatch.setattr(greedy_module, "lookahead", fake)
    planner_module.planner(
        compute.DecisionRequest(
            observation=observation, legal=legal, algorithm=planner_module.NAME, seed=0,
            max_iterations=8,
        ),
        compute.DecisionContext(
            engine=ctx, budget=compute.Budget(max_iterations=8), rng=random.Random(0)
        ),
    )

    assert len(seen) == 8
    assert len({seed for _id, seed in seen[:4]}) == 1  # round 1: one shared seed/board
    assert len({item[0] for item in seen[:4]}) == 1
    assert len({seed for _id, seed in seen[4:6]}) == 1  # round 2 (the finalists)
    assert seen[4] != seen[0]  # fresh draw per round
    assert len({seed for _id, seed in seen[6:8]}) == 1
    assert seen[6] != seen[4]


def test_a_deadline_stops_after_any_number_of_tries_without_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = (act.TurnPass(player_id="p1"),) * 6
    scores = [1.0, 5.0, 3.0, 2.0, 9.0, 9.0]
    calls = {"n": 0}

    def fake_lookahead(_table: Any, _action: Any, *_args: Any, **_kwargs: Any) -> float:
        value = scores[min(calls["n"], len(scores) - 1)]
        calls["n"] += 1
        return value

    monkeypatch.setattr(greedy_module, "lookahead", fake_lookahead)
    ticks = {"now": 0.0}

    def clock() -> float:
        ticks["now"] += 0.25
        return ticks["now"]

    request = compute.DecisionRequest(
        observation=observation, legal=legal, algorithm=planner_module.NAME, seed=1
    )
    result = planner_module.planner(
        request,
        compute.DecisionContext(
            engine=ctx, budget=compute.Budget(deadline_s=1.0, clock=clock), rng=random.Random(1)
        ),
    )

    assert not result.fallback and result.error is None
    assert 1 <= result.iterations < len(legal)
    assert sorted(result.order) == list(range(len(legal)))
    tried = scores[: result.iterations]
    assert result.order[0] == tried.index(max(tried))  # best of what was actually tried

    # Zero tries: an already-expired budget still answers with the prescore order.
    zero = planner_module.planner(
        compute.DecisionRequest(
            observation=observation, legal=legal, algorithm=planner_module.NAME, seed=1
        ),
        compute.DecisionContext(
            engine=ctx,
            budget=compute.Budget(deadline_s=0.0, clock=lambda: 100.0),
            rng=random.Random(1),
        ),
    )
    assert zero.iterations == 0 and not zero.fallback and zero.error is None
    assert zero.order == tuple(prescore.order(legal, observation, ctx))


def test_a_plan_is_built_after_the_search_deadline_under_the_live_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Live shape: no iteration limit, only a deadline. The search stops at the 85% soft
    limit, but finishing (building the plan) may run to the later limit, so a plan still
    stands — and the next decision follows it."""
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = legal_actions(observation, ctx)
    now = [0.0]
    real_lookahead = greedy_module.lookahead

    def timed_lookahead(table: Any, action: Any, *args: Any, **kwargs: Any) -> float:
        value = real_lookahead(table, action, *args, **kwargs)
        now[0] += 0.3  # each simulated candidate costs 0.3 s of the 1 s deadline
        return value

    monkeypatch.setattr(greedy_module, "lookahead", timed_lookahead)
    budget = compute.Budget(deadline_s=1.0, clock=lambda: now[0])
    result = planner_module.planner(
        compute.DecisionRequest(
            observation=observation, legal=tuple(legal), algorithm=planner_module.NAME, seed=0,
            deadline_s=1.0,  # max_iterations stays None, as on the server
        ),
        compute.DecisionContext(engine=ctx, budget=budget, rng=random.Random(0)),
    )

    assert budget.expired  # the search ended on the soft deadline
    assert not budget.finishing_expired  # ...but finishing a plan was still allowed
    assert result.memory is not None, result.reason
    assert (result.reason or "").startswith("new plan"), result.reason

    applied = apply_and_settle(state, ctx, result.moves(legal)[0])
    _c, _o, _l, second = _decide(applied, grid, registry, seed=0, memory=result.memory)
    assert (second.reason or "").startswith("followed plan"), second.reason


def test_a_clock_past_the_finishing_limit_after_replay_gives_a_shortened_plan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The clock passes the 95% finishing limit after steps were already replayed: the
    shortened plan stands (first step + one more), and the next decision follows it."""
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = legal_actions(observation, ctx)
    now = [0.0]
    real_lookahead = greedy_module.lookahead
    real_fingerprint = plan_module.fingerprint

    def timed_lookahead(table: Any, action: Any, *args: Any, **kwargs: Any) -> float:
        value = real_lookahead(table, action, *args, **kwargs)
        now[0] += 0.3  # each simulated candidate costs 0.3 s of the 1 s deadline
        return value

    def advancing_fingerprint(s: Any) -> Any:
        result = real_fingerprint(s)
        now[0] += 0.03  # replaying a step takes time; the limit passes mid-build
        return result

    monkeypatch.setattr(greedy_module, "lookahead", timed_lookahead)
    monkeypatch.setattr(plan_module, "fingerprint", advancing_fingerprint)
    budget = compute.Budget(deadline_s=1.0, clock=lambda: now[0])
    result = planner_module.planner(
        compute.DecisionRequest(
            observation=observation, legal=tuple(legal), algorithm=planner_module.NAME, seed=0,
            deadline_s=1.0,  # max_iterations stays None, as on the server
        ),
        compute.DecisionContext(engine=ctx, budget=budget, rng=random.Random(0)),
    )

    # Search stopped at 0.9; replay fingerprinted two steps (0.90 -> 0.93 -> 0.96) and
    # stopped at the 95% limit, leaving a two-step plan: one step in the memory.
    assert budget.finishing_expired
    assert result.memory is not None, result.reason
    assert len(result.memory.steps) == 1, result.memory
    assert (result.reason or "").startswith("new plan"), result.reason

    applied = apply_and_settle(state, ctx, result.moves(legal)[0])
    _c, _o, _l, second = _decide(applied, grid, registry, seed=0, memory=result.memory)
    assert (second.reason or "").startswith("followed plan"), second.reason


def test_a_deadline_without_a_clock_still_stops_after_the_finalist_round(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A deadline with no clock never expires, so it bounds nothing: the unlimited guard must
    still stop after the finalists' first round instead of looping forever."""
    state, grid, registry, _t, _p = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = _scripted_legal()[:2]
    values = {"a": 5.0, "b": 1.0}

    calls = {"n": 0}

    def fake(_table: Any, action: Any, *_args: Any) -> float:
        calls["n"] += 1
        if calls["n"] > 2:  # the fixed path needs exactly one round of the two finalists
            raise AssertionError("lookahead called again: the search should have stopped")
        return values[action.objective_id]

    monkeypatch.setattr(greedy_module, "lookahead", fake)
    result = planner_module.planner(
        compute.DecisionRequest(
            observation=observation, legal=legal, algorithm=planner_module.NAME, seed=0,
            deadline_s=10.0,  # max_iterations stays None
        ),
        compute.DecisionContext(
            engine=ctx,
            budget=compute.Budget(deadline_s=10.0),  # no clock: expired is always False
            rng=random.Random(0),
        ),
    )

    assert result.iterations == 2  # one round of the two finalists, then it stopped
    assert result.order[0] == 0 and not result.fallback and result.error is None


def _final(
    samples: list[dict[int, float]], sizes: list[int], finalists: list[int], prescored: list[int]
) -> tuple[tuple[int, ...], float | None, int | None, float]:
    position = {index: place for place, index in enumerate(prescored)}
    return planner_module._final_order(
        samples, sizes, finalists, prescored, position, len(prescored)
    )


def test_final_order_when_every_try_was_rejected() -> None:
    order, best_value, best_rejected, rejected_value = _final(
        [{0: float("-inf"), 1: float("-inf")}], [2], [0, 1], [0, 1]
    )

    assert order == (0, 1)  # the prescore order stands; nothing was ever scored
    assert best_value is None and best_rejected is None and rejected_value == 0.0


def test_final_order_ranks_a_rejected_finalist_before_cut_candidates() -> None:
    order, best_value, best_rejected, rejected_value = _final(
        [{0: 10.0, 1: float("-inf"), 2: 5.0, 3: 0.0}], [4], [0, 1], [0, 1, 2, 3]
    )

    assert order == (0, 1, 2, 3)  # finalists (even rejected) before every cut candidate
    assert best_value == 10.0
    assert best_rejected == 2 and rejected_value == 5.0


def test_final_order_with_one_legal_move() -> None:
    order, best_value, best_rejected, rejected_value = _final([{0: 42.0}], [1], [0], [0])

    assert order == (0,)
    assert best_value == 42.0 and best_rejected is None and rejected_value == 0.0


def test_a_one_step_plan_leaves_no_memory_and_says_no_plan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A built plan with a single step is consumed by the move being returned: no memory
    remains, so the reason says "no plan", not "new plan" (arena counters key on the
    followed/void prefixes, which this does not touch)."""
    state, grid, registry, _t, _p = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = _scripted_legal()[:2]
    values = {"a": 10.0, "b": 1.0}

    def fake(_table: Any, action: Any, *args: Any) -> float:
        record = args[-1] if args else None
        if record is not None:
            record.append(action)
        return values[action.objective_id]

    def one_step_plan(player_id: str, trace: Any, _context: Any) -> Any:
        step = plan_module.PlanStep(action=trace[1][0], before=())
        return plan_module.ActionPlan(
            player_id=player_id, round_number=state.round_number, system=None, steps=(step,)
        )

    monkeypatch.setattr(greedy_module, "lookahead", fake)
    monkeypatch.setattr(planner_module, "_build_plan", one_step_plan)
    result = planner_module.planner(
        compute.DecisionRequest(
            observation=observation, legal=legal, algorithm=planner_module.NAME, seed=0,
            max_iterations=4,
        ),
        compute.DecisionContext(
            engine=ctx, budget=compute.Budget(max_iterations=4), rng=random.Random(0)
        ),
    )

    assert result.memory is None
    assert (result.reason or "").startswith("no plan:"), result.reason
    assert "new plan" not in (result.reason or "")


def test_same_observation_memory_and_seed_give_same_decision_even_with_other_hidden_cards() -> None:
    state, grid, registry, _target, planet = _action_fixture()
    _ctx, _obs, legal_first, first = _decide(state, grid, registry, seed=3)
    again_ctx, _o2, _l2, second = _decide(state.clone(), grid, registry, seed=3)
    assert first.order == second.order
    assert first.reason == second.reason
    assert [s.action for s in (first.memory.steps if first.memory else ())] == [
        s.action for s in (second.memory.steps if second.memory else ())
    ]

    # The memory is the plan after its first step, so it is valid for the board AFTER that
    # step is applied — use it there, not on the board it was planned from.
    assert first.memory is not None
    applied = apply_and_settle(state, _ctx, legal_first[first.order[0]])
    _c4, _o4, _l4, fourth = _decide(applied, grid, registry, seed=3, memory=first.memory)
    assert (fourth.reason or "").startswith("followed plan"), fourth.reason  # valid for this board

    hidden = applied.clone()
    deck = hidden.decks.action_card_deck
    deck[0], deck[1] = deck[1], deck[0]  # the hidden deck order differs; every pool is unchanged
    assert hidden.decks.action_card_deck[:2] != applied.decks.action_card_deck[:2]
    hidden.rng_seed = 999983
    _c3, _o3, _l3, third = _decide(hidden, grid, registry, seed=3, memory=first.memory)
    assert third.order == fourth.order
    assert third.reason == fourth.reason


def test_damaged_memory_replans_instead_of_stalling() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    for damaged in ("junk", {"not": "a plan"}, 42):
        _ctx, _obs, legal, result = _decide(
            state, grid, registry, seed=0, iterations=6, memory=damaged
        )
        assert result.order and sorted(result.order) == list(range(len(legal)))
        assert (result.reason or "").startswith("plan void: damaged memory"), result.reason


def test_an_all_bot_planner_game_passes_rounds_without_a_fallback() -> None:
    import tempfile
    from pathlib import Path

    from src.arena.config import ArenaConfig, Contestant
    from src.arena.match import VALID_REASONS, play_match
    from src.arena.tournament import build_matches

    with tempfile.TemporaryDirectory() as tmp:
        config = ArenaConfig(
            contestants=(Contestant("planner", "planner"),),
            games=1,
            seed=1,
            players=3,
            max_rounds=2,
            iterations=6,
            step_limit=500,
            jobs=1,
            out=Path(tmp),
        )
        (match,) = build_matches(config)[:1]
        result = play_match(config, match)

    assert result.reason in VALID_REASONS, result.detail
    stats = result.stats["planner"]
    assert stats.errors == 0 and stats.fallbacks == 0, stats.examples
    assert stats.planned_decisions > 0  # the plan was actually followed during the game
    assert stats.rejected_generated == 0, stats.examples
