"""Greedy on positions with one obviously right move (T-0896 step 7).

Each position is built on a real game (``test_greedy._action_fixture`` unless noted) and
asks one question: with the LIVE ``greedy`` parameters (no ``params`` = ``engine_config.json``)
and a fixed iteration limit, three seeds each, is the top-ranked candidate the move nobody
would argue about? A position greedy fails is an expected failure (``xfail``) with the
reason in the marker - the position is never weakened to make it pass, and greedy's choice
is not changed here; the director writes the improvement ticket from these results.
"""

from __future__ import annotations

import random
from typing import Any

import pytest

from src.core import battle, objectives, planet_stats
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
from src.engine import compute
from src.engine.action_base import EngineContext
from src.engine.algorithms import greedy as greedy_module
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.engine.test_greedy import NOW, _action_fixture
from tests.engine.test_legal_choices import _voting_state

_SEEDS = (0, 1, 2)
_MAX_ITERATIONS = 200


def _top(state: GameState, grid: HexGrid, registry: StaticDataRegistry, pid: str, seed: int) -> Any:
    """Greedy's first-ranked candidate on ``state`` (live parameters, fixed budget)."""
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, pid)
    legal = legal_actions(observation, ctx)
    request = compute.DecisionRequest(
        observation=observation,
        legal=tuple(legal),
        algorithm=greedy_module.NAME,
        params={},
        seed=seed,
        max_iterations=_MAX_ITERATIONS,
    )
    result = greedy_module.greedy(
        request,
        compute.DecisionContext(
            engine=ctx,
            budget=compute.Budget(max_iterations=_MAX_ITERATIONS),
            rng=random.Random(seed),
        ),
    )
    return legal[result.order[0]]


class _GreedyMissedError(AssertionError):
    """Raised ONLY by the final ``_check`` when greedy ranks the wrong move first.

    Plain ``assert`` lines in the setups raise plain ``AssertionError`` (not this type),
    so ``xfail(raises=_GreedyMissedError)`` cannot swallow a broken position - it fails loudly.
    """


def _require_legal(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    pid: str,
    predicate: Any,
    label: str,
) -> None:
    """The expected move must be in the legal list AND accepted by ``core`` when applied
    once on a copy - a position that cannot be played as intended (or whose obvious move
    ``core`` refuses, e.g. announcing a retreat with nowhere to go) is a setup failure,
    never the expected greedy failure. ``pytest.fail`` is not ``_GreedyMissedError``, so an
    ``xfail`` below cannot swallow it."""
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    legal = legal_actions(observe(state.clone(), ctx, pid), ctx)
    match = next((action for action in legal if predicate(action)), None)
    if match is None:
        pytest.fail(
            f"{label}: no legal candidate satisfies the expected move; "
            f"legal kinds={[action.kind for action in legal]}"
        )
    try:
        act.apply_action(state.clone(), ctx, match)
    except Exception as exc:  # noqa: BLE001 - any refusal here is a setup failure
        pytest.fail(f"{label}: the expected move is refused by core on apply: {exc}")


def _check(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    pid: str,
    predicate: Any,
    label: str,
) -> None:
    """All three seeds must rank a move satisfying ``predicate`` first."""
    failures: list[str] = []
    for seed in _SEEDS:
        top = _top(state.clone(), grid, registry, pid, seed)
        if not predicate(top):
            failures.append(f"seed {seed}: {top.kind} {top.model_dump(mode='json')}")
    if failures:
        raise _GreedyMissedError(f"{label}:\n" + "\n".join(failures))


def test_greedy_scores_the_winning_objective() -> None:
    """9 VP with a scoreable public objective: score it and win (10 VP)."""
    state, grid, registry, _target, _planet = _action_fixture()
    state.phase = Phase.STATUS
    state.status = StatusPhaseState(step=StatusStep.SCORE_OBJECTIVES)
    state.active_player_id = "p1"
    scoreable: str | None = None
    for objective_id in objectives.deck_card_ids(registry, "public_stage_1_objective", state):
        state.objectives.revealed = [objective_id]
        if objective_id in objectives.scoreable_public_objectives(state, registry, grid, "p1"):
            scoreable = objective_id
            break
    assert scoreable is not None
    state.players["p1"].victory_points = 9

    predicate = lambda top: isinstance(top, act.StatusScore) and top.objective_id == scoreable  # noqa: E731
    _require_legal(state, grid, registry, "p1", predicate, "score the winning objective")
    _check(state, grid, registry, "p1", predicate, "greedy did not score the winning objective")


def test_greedy_activates_the_free_planet_system() -> None:
    """An undefended planet in reach and a carrier with infantry at home: the obvious
    first step is activating that planet's system (not passing, not activating elsewhere)."""
    state, grid, registry, target, _planet = _action_fixture()

    predicate = lambda top: (  # noqa: E731
        top.kind == "tactical_activate" and top.position == target
    )
    _require_legal(state, grid, registry, "p1", predicate, "activate the free planet system")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy did not activate the free planet's system",
    )


def test_greedy_lands_all_troops_on_the_undefended_planet() -> None:
    """Space is won (invasion commit step), three infantry in space, the planet empty:
    land everything on it."""
    state, grid, registry, target, planet = _action_fixture()
    state.systems[target].space_units["p1"] = {"infantry": 3}
    state.active_system = target
    state.tactical_step = TacticalStep.INVASION
    state.invasion = InvasionState(
        position=target, attacker="p1", phase=InvasionPhase.COMMIT
    )

    predicate = lambda top: (  # noqa: E731
        top.kind == "invasion_commit"
        and getattr(top, "commits", None) == {planet: {"infantry": 3}}
    )
    _require_legal(state, grid, registry, "p1", predicate, "land all troops")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy did not land all troops on the undefended planet",
    )


@pytest.mark.xfail(
    strict=True,
    raises=_GreedyMissedError,
    reason="greedy activates a suicide attack: one carrier into three dreadnoughts - "
    "the short own continuation and the evaluation do not price the forced space combat",
)
def test_greedy_does_not_attack_a_far_stronger_fleet() -> None:
    """A carrier at home, three enemy dreadnoughts (with ground forces) on the only
    worthwhile neighbouring system: pass - do not activate into certain death."""
    state, grid, registry, target, planet = _action_fixture()
    state.systems[target].space_units["p2"] = {"dreadnought": 3}
    state.systems[target].planet_owners[planet] = "p2"
    state.systems[target].planet_units.setdefault(planet, {})["p2"] = {"infantry": 2}

    predicate = lambda top: top.kind == "turn_pass"  # noqa: E731
    _require_legal(state, grid, registry, "p1", predicate, "pass instead of attacking")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy attacked a far stronger fleet instead of passing",
    )


@pytest.mark.xfail(
    strict=True,
    raises=_GreedyMissedError,
    reason="greedy strips the home system: its continuation takes the free planet, but "
    "the enemy fleet next to the emptied home system never moves in that continuation",
)
def test_greedy_does_not_strip_the_home_system() -> None:
    """Movement step toward a free planet while three enemy dreadnoughts sit next to the
    home system the whole fleet would leave: end the step, do not move."""
    state, grid, registry, target, _planet = _action_fixture()
    home = state.players["p1"].home_position
    assert home is not None
    enemy = sorted(set(grid.neighbors(home)) - {target})[0]
    if enemy not in state.systems:
        state.systems[enemy] = SystemState(
            position=enemy, system_id=grid.system_id_at(enemy)
        )
    state.systems[enemy].space_units["p2"] = {"dreadnought": 3}
    if "p1" not in state.systems[target].command_tokens:
        state.systems[target].command_tokens.append("p1")
    state.active_system = target
    state.tactical_step = TacticalStep.MOVEMENT

    predicate = lambda top: top.kind in ("tactical_end", "tactical_next")  # noqa: E731
    _require_legal(state, grid, registry, "p1", predicate, "end the step instead of stripping home")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy moved the home fleet away from the enemy fleet beside home",
    )


@pytest.mark.xfail(
    strict=True,
    raises=_GreedyMissedError,
    reason="greedy abstains: the evaluation counts exhausted planets but has no term for "
    "winning the agenda, so abstaining beats spending the one planet that decides it",
)
def test_greedy_votes_with_only_the_deciding_planet() -> None:
    """Minister of Antiquities: p3 already voted 5 for p2; p1 holds planets worth 1, 4
    and 6. Spending exactly the 6 puts p3 ahead by the smallest possible spend."""
    registry = StaticDataRegistry()
    state = _voting_state(
        registry, {"p1": [1, 4, 6], "p2": [2], "p3": [5]}, p3_votes=True
    )
    six = next(
        planet
        for planet, owner in state.systems["101"].planet_owners.items()
        if owner == "p1" and planet_stats.influence_of(state, registry, planet) == 6
    )
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()

    predicate = lambda top: (  # noqa: E731
        isinstance(top, act.AgendaVote)
        and top.outcome == "p3"
        and list(top.planets) == [six]
    )
    _require_legal(state, grid, registry, "p1", predicate, "vote with exactly the deciding planet")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy did not spend exactly the deciding planet on the vote",
    )


def test_greedy_follows_diplomacy_before_passing() -> None:
    """Diplomacy secondary with exhausted home planets and a token to spend: follow and
    ready the planets instead of passing for free."""
    state, grid, registry, _target, _planet = _action_fixture()
    player = state.players["p1"]
    player.strategic_cc = max(1, player.strategic_cc)
    player.exhausted_planets = list(player.controlled_planets)
    state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY,
        queue=["p1"],
        context={"initiative": 2, "cost": 1, "free": ""},
    )

    predicate = lambda top: (  # noqa: E731
        isinstance(top, act.StrategySecondary)
        and top.execute
        and bool(top.payload.get("planets"))
    )
    _require_legal(state, grid, registry, "p1", predicate, "follow Diplomacy")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy passed the Diplomacy secondary instead of readying its planets",
    )


def test_greedy_researches_when_research_is_free() -> None:
    """Technology primary, free research step: take a technology instead of skipping it."""
    state, grid, registry, _target, _planet = _action_fixture()
    state.pending_strategy = StrategyResolution(
        initiative=7, owner_id="p1", step="research", draft={}
    )

    predicate = lambda top: (  # noqa: E731
        isinstance(top, act.StrategyPrimaryStep) and bool(top.payload.get("tech"))
    )
    _require_legal(state, grid, registry, "p1", predicate, "research the free technology")
    _check(state, grid, registry, "p1", predicate, "greedy skipped the free research")


@pytest.mark.xfail(
    strict=True,
    raises=_GreedyMissedError,
    reason="greedy stays and fights on: saving one cruiser is worth so little in the "
    "evaluation (fleet term) that it does not beat fighting three dreadnoughts",
)
def test_greedy_retreats_a_doomed_fleet() -> None:
    """Announce step: one cruiser (a ship that can really leave) against three
    dreadnoughts, a friendly destroyer one system away to retreat to. Announce the retreat."""
    from tests.test_retreat import _grid as retreat_grid
    from tests.test_retreat import _state as retreat_state

    registry = StaticDataRegistry()
    grid = retreat_grid()
    state = retreat_state(
        {"p1": {"cruiser": 1}, "p2": {"dreadnought": 3}},
        presence={"101": {"p1": {"destroyer": 1}}},
    )
    started = battle.start_combat(state, grid, registry)
    current = started
    while current.pending_window is not None and current.pending_window.current_responder == "p2":
        current = battle.announce_retreat(current, grid, "p2", announce=False)

    predicate = lambda top: top.kind == "battle_announce_retreat" and top.announce is True  # noqa: E731
    _require_legal(current, grid, registry, "p1", predicate, "announce the retreat")
    _check(
        current, grid, registry, "p1", predicate,
        "greedy stayed to fight a doomed cruiser instead of retreating",
    )


@pytest.mark.xfail(
    strict=True,
    raises=_GreedyMissedError,
    reason="greedy skips production at its own dock although produce orders are offered: "
    "trade goods and exhausted planets are charged at full weight against a small fleet "
    "gain, so 'next step' scores best",
)
def test_greedy_uses_its_space_dock() -> None:
    """Production step at the home dock with 10 trade goods and a production limit above
    one: produce instead of skipping the step. (The fixture overwrites the home planet's
    units, removing the Space Dock it started with - put it back.)"""
    state, grid, registry, _target, _planet = _action_fixture()
    home = state.players["p1"].home_position
    assert home is not None
    home_planet = next(iter(state.systems[home].planet_units))
    state.systems[home].planet_units[home_planet].setdefault("p1", {})["spacedock"] = 1
    state.active_system = home
    state.tactical_step = TacticalStep.PRODUCTION
    state.production_used = 0
    state.players["p1"].trade_goods = 10

    predicate = lambda top: top.kind == "tactical_produce"  # noqa: E731
    _require_legal(state, grid, registry, "p1", predicate, "produce at the space dock")
    _check(state, grid, registry, "p1", predicate, "greedy skipped production at its space dock")
