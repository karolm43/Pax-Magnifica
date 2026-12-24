"""Greedy on positions with one obviously right move (T-0896 step 7, T-0899 fixes).

Each position is built on a real game (``test_greedy._action_fixture`` unless noted) and
asks one question: with the LIVE ``greedy`` parameters (no ``params`` = ``engine_config.json``)
and a fixed iteration limit, three seeds each, is the top-ranked candidate the move nobody
would argue about? Every position must pass (no ``xfail`` left, T-0899): a greedy failure
raises ``_GreedyMissedError`` from the final check only, so setup errors still fail loudly.
"""

from __future__ import annotations

import random
from typing import Any

import pytest

from src.core import agenda_phase, battle, objectives, planet_stats, system_planets
from src.core.card_amounts import spend_amount
from src.core.game_state import (
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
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
from tests.engine.test_greedy import NOW, _action_fixture, _fill_controlled
from tests.engine.test_legal_choices import _planet_by_influence, _voting_state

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
    assert result.error is None, result.error  # every agenda play-out reached its outcome
    return legal[result.order[0]]


class _GreedyMissedError(AssertionError):
    """Raised ONLY by the final ``_check`` when greedy ranks the wrong move first.

    Plain ``assert`` lines in the setups raise plain ``AssertionError`` (not this type),
    so a broken position fails with its own setup message, not as a greedy miss.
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
    never the expected greedy failure. ``pytest.fail`` is not ``_GreedyMissedError``."""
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


def test_greedy_does_not_attack_a_far_stronger_fleet() -> None:
    """A carrier at home, three enemy dreadnoughts (with ground forces) on the neighbouring
    planet system: do not activate that system (T-0899 corrected expectation - building at
    the home dock may be just as good as passing; the mistake is the attack)."""
    state, grid, registry, target, planet = _action_fixture()
    state.systems[target].space_units["p2"] = {"dreadnought": 3}
    state.systems[target].planet_owners[planet] = "p2"
    state.systems[target].planet_units.setdefault(planet, {})["p2"] = {"infantry": 2}

    _require_legal(
        state, grid, registry, "p1",
        lambda top: top.kind == "turn_pass",  # noqa: E731
        "pass instead of attacking",
    )
    _check(
        state, grid, registry, "p1",
        lambda top: not (top.kind == "tactical_activate" and top.position == target),  # noqa: E731
        "greedy attacked a far stronger fleet",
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


def test_greedy_votes_with_only_the_deciding_planet() -> None:
    """Minister of Antiquities: p3 already voted 5 for p2; p1 holds planets worth 1, 4
    and 6. Electing itself with exactly the 6 wins (6 > 5) for the smallest spend -
    the elected player gains the relic, so outcome ``p1`` is the right move (T-0899
    corrected expectation; voting p3 would hand p2's rival the same relic)."""
    registry = StaticDataRegistry()
    state = _voting_state(
        registry, {"p1": [1, 4, 6], "p2": [2], "p3": [5]}, p3_votes=True
    )
    _fill_controlled(state)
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
        and top.outcome == "p1"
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


# --- T-0899 new positions, each with its opposite above ------------------------------------------


def _leadership_state(
    revealed: list[str],
) -> tuple[GameState, HexGrid, StaticDataRegistry]:
    """Leadership primary (spend-influence step): Jord (2 influence) plus two ready
    0-resource/3-influence planets - 6 influence to spare, no trade goods."""
    state, grid, registry, _target, _planet = _action_fixture()
    home = state.players["p1"].home_position
    assert home is not None
    spare = [
        planet
        for planet in sorted(registry.planets)
        if registry.planets[planet].resources == 0
        and registry.planets[planet].influence == 3
        and registry.planets[planet].faction_homeworld is None
    ][:2]
    assert len(spare) == 2
    for planet in spare:
        state.systems[home].planet_owners[planet] = "p1"
        state.players["p1"].controlled_planets.append(planet)
    state.players["p1"].trade_goods = 0
    state.objectives.revealed = revealed
    state.pending_strategy = StrategyResolution(
        initiative=1, owner_id="p1", step="spend_influence", draft={}
    )
    return state, grid, registry


def test_greedy_buys_a_command_token_with_spare_influence() -> None:
    """Leadership with ready planets holding 6 influence to spare and no objective
    riding on them: buy at least one token instead of buying none."""
    state, grid, registry = _leadership_state([])

    predicate = lambda top: (  # noqa: E731
        isinstance(top, act.StrategyPrimaryStep)
        and bool(top.payload.get("planets") or top.payload.get("trade_goods"))
    )
    _require_legal(state, grid, registry, "p1", predicate, "buy a command token")
    _check(state, grid, registry, "p1", predicate, "greedy bought no command token")


def test_greedy_does_not_buy_a_token_needed_for_an_objective_now() -> None:
    """Same planets, but the revealed sway_council objective (spend 8 influence)
    is exactly met by the ready planets: exhausting one for a token drops the
    progress, so buy nothing."""
    state, grid, registry = _leadership_state(["sway_council"])

    predicate = lambda top: (  # noqa: E731
        isinstance(top, act.StrategyPrimaryStep)
        and not top.payload.get("planets")
        and not top.payload.get("trade_goods")
    )
    _require_legal(state, grid, registry, "p1", predicate, "buy no token")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy spent the planets a scoreable objective needs on a token",
    )


def test_greedy_takes_a_free_planet_worth_one() -> None:
    """A free 1-resource/0-influence planet next to home and two tactic tokens in
    hand: take the planet instead of passing (the planet beats the token spent)."""
    state, grid, registry, target, _planet = _action_fixture()
    planet = next(
        planet
        for planet in sorted(registry.planets)
        if registry.planets[planet].resources == 1
        and registry.planets[planet].influence == 0
        and registry.planets[planet].faction_homeworld is None
    )
    state.systems[target].added_planets = [planet]
    state.players["p1"].tactical_cc = 2

    predicate = lambda top: (  # noqa: E731
        top.kind == "tactical_activate" and top.position == target
    )
    _require_legal(state, grid, registry, "p1", predicate, "activate the 1/0 planet")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy passed on a free 1/0 planet with tactic tokens to spare",
    )


def test_greedy_attacks_one_destroyer_with_three_dreadnoughts() -> None:
    """Three dreadnoughts staged next to a planet guarded by a single destroyer:
    attack it (the opposite of the far-stronger-fleet position). The staging
    system's other neighbours hold no free planet worth activating instead, and
    no strategy token is left for an Orbital Drop on the home planet."""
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
            planet_id
            for planet_id in neighbour_planets
            if system is None or planet_id not in system.planet_owners
        ]
        if not free_planets:
            continue
        if system is None:
            system = SystemState(
                position=neighbour, system_id=grid.system_id_at(neighbour)
            )
            state.systems[neighbour] = system
        system.destroyed_planets = [
            *system.destroyed_planets,
            *(p for p in free_planets if p not in system.destroyed_planets),
        ]
    if staging not in state.systems:
        state.systems[staging] = SystemState(
            position=staging, system_id=grid.system_id_at(staging)
        )
    state.systems[staging].space_units["p1"] = {"dreadnought": 3}
    state.systems[home].space_units["p1"] = {}
    state.players["p1"].strategic_cc = 0
    state.systems[target].space_units["p2"] = {"destroyer": 1}
    state.systems[target].planet_owners[planet] = "p2"
    state.systems[target].planet_units.setdefault(planet, {})["p2"] = {"infantry": 2}

    predicate = lambda top: (  # noqa: E731
        top.kind == "tactical_activate" and top.position == target
    )
    _require_legal(state, grid, registry, "p1", predicate, "attack the lone destroyer")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy did not attack one destroyer with three dreadnoughts",
    )


def test_greedy_leaves_home_when_no_enemy_is_near() -> None:
    """Movement step toward the free planet with NO enemy fleet beside home (the
    opposite of the strip-home position): move the carrier with its infantry."""
    state, grid, registry, target, _planet = _action_fixture()
    if "p1" not in state.systems[target].command_tokens:
        state.systems[target].command_tokens.append("p1")
    state.active_system = target
    state.tactical_step = TacticalStep.MOVEMENT

    predicate = lambda top: top.kind == "tactical_move" and bool(getattr(top, "cargo", None))  # noqa: E731
    _require_legal(state, grid, registry, "p1", predicate, "move to the free planet")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy stayed home although no enemy is near and a free planet waits",
    )


def test_greedy_abstains_when_no_vote_of_its_changes_the_result() -> None:
    """p3 already voted 5 for p2; p1 holds only a 1-influence planet, so no vote
    p1 can cast changes the outcome: abstain instead of spending the planet."""
    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1], "p2": [2], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()

    predicate = lambda top: isinstance(top, act.AgendaAbstain)  # noqa: E731
    _require_legal(state, grid, registry, "p1", predicate, "abstain on a decided vote")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy spent a planet on a vote that changes nothing",
    )


# --- T-0899 rework: scale probes and agenda corners -----------------------------------------------


def _parking_probe_state() -> tuple[GameState, HexGrid, StaticDataRegistry, str]:
    """The reviewer probe (T-0899 rework 2): p2's REAL home (three planets) defended
    by one destroyer and no ground forces, three dreadnoughts staged two systems away
    with an empty system beside that home, p2 leading by 1 VP."""
    state, grid, registry, target, _planet = _action_fixture()
    home = state.players["p1"].home_position
    rival_home = state.players["p2"].home_position
    assert home is not None and rival_home is not None
    state.players["p2"].victory_points = 1
    beside, staging = next(
        (e, s0)
        for e in sorted(grid.neighbors(rival_home))
        if not system_planets.planets_of_system(state, registry, e, grid)
        for s0 in sorted(grid.neighbors(e))
        if s0 != rival_home and s0 not in grid.neighbors(rival_home)
    )
    for position in (beside, staging, rival_home):
        state.systems.setdefault(
            position, SystemState(position=position, system_id=grid.system_id_at(position))
        )
    state.systems[rival_home].space_units = {"p2": {"destroyer": 1}}
    for planet in list(state.systems[rival_home].planet_units):
        state.systems[rival_home].planet_units[planet] = {}
    state.systems[staging].space_units["p1"] = {"dreadnought": 3}
    return state, grid, registry, target


def test_greedy_takes_the_free_planet_not_the_rival_parking_spot() -> None:
    """Parking three dreadnoughts beside p2's real home must never beat taking
    the free planet system (a pass must fail too): the home-threat term counts
    only for the deciding seat, so menacing a rival pays nothing."""
    state, grid, registry, target = _parking_probe_state()

    predicate = lambda top: (  # noqa: E731
        top.kind == "tactical_activate" and top.position == target
    )
    _require_legal(state, grid, registry, "p1", predicate, "activate the free planet system")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy did not take the free planet (parking beside the rival's home won)",
    )


def test_greedy_votes_decidingly_under_executive_order() -> None:
    """Executive Order by p1 (not the round's speaker p3): p2 votes first and
    holds the deciding 6-planet. Voting it for itself wins the relic - the agenda
    must resolve through the Executive Order speaker (p1), not the round speaker.
    (Round speaker p3 also keeps the all-abstain tiebreak outcome off p2.)"""
    registry = StaticDataRegistry()
    used: set[str] = set()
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
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
    )
    state.decks.agenda_deck = ["minister_antiquities"]
    state.decks.agenda_deck_seeded = True
    state.systems["101"] = SystemState(position="101", system_id="1", planet_owners=owners)
    state = agenda_phase.open_executive_agenda(state, registry, "p1")
    _fill_controlled(state)
    six = next(planet for planet, owner in owners.items() if owner == "p2")
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()

    predicate = lambda top: (  # noqa: E731
        isinstance(top, act.AgendaVote)
        and top.outcome == "p2"
        and list(top.planets) == [six]
    )
    _require_legal(state, grid, registry, "p2", predicate, "deciding Executive Order vote")
    _check(
        state, grid, registry, "p2", predicate,
        "greedy did not spend the deciding planet under Executive Order",
    )


def test_greedy_votes_its_required_outcome_when_forced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Genetic Recombination on the deciding bot itself (``required_outcomes``
    for p1 = {p1}): abstaining is forbidden, so the bot must spend exactly the
    deciding 6-planet on its required outcome."""
    monkeypatch.setattr(
        agenda_phase,
        "required_outcomes",
        lambda state, pid: frozenset({"p1"}) if pid == "p1" else frozenset(),
    )
    registry = StaticDataRegistry()
    state = _voting_state(
        registry, {"p1": [1, 4, 6], "p2": [2], "p3": [5]}, p3_votes=True
    )
    _fill_controlled(state)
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
        and top.outcome == "p1"
        and list(top.planets) == [six]
    )
    _require_legal(state, grid, registry, "p1", predicate, "vote the required outcome")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy did not cast its forced deciding vote",
    )


def test_greedy_skips_production_that_would_break_a_scoreable_objective() -> None:
    """Production step at the dock, but the revealed monument objective (spend
    resources) is exactly met by Jord's ready resources plus the trade goods:
    producing would exhaust Jord and break the objective, so skip the step."""
    state, grid, registry, _target, _planet = _action_fixture()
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
    assert state.players["p1"].trade_goods >= 0

    predicate = lambda top: top.kind == "tactical_next"  # noqa: E731
    _require_legal(
        state, grid, registry, "p1",
        lambda top: top.kind == "tactical_produce",  # noqa: E731
        "produce at the space dock (the road not taken)",
    )
    _require_legal(state, grid, registry, "p1", predicate, "skip production")
    _check(
        state, grid, registry, "p1", predicate,
        "greedy produced although the resources score an objective now",
    )
