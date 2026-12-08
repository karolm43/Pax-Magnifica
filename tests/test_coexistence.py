"""Coexistence (block I4): ``core/coexistence.py`` + invasion (RULES.md 40.1 I7b, R_coexistence)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import battle, coexistence, invasion
from src.core.event_store import EventStore
from src.core.game_state import (
    GameState,
    InvasionPhase,
    InvasionState,
    PlayerState,
    TacticalStep,
)
from src.core.invasion import BombardAssignment
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling
from tests.test_invasion import _PL1
from tests.test_invasion import _grid as inv_grid
from tests.test_invasion import _state as inv_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _three_players() -> GameState:
    """p1 invades; p2 controls the planet; p3 coexists on it by choice (with a PDS)."""
    state = inv_state(
        {"p1": {"carrier": 1, "infantry": 2}},
        {_PL1: {"p2": {"infantry": 1}, "p3": {"infantry": 1, "pds": 1}}},
        {_PL1: "p2"},
    )
    state.players["p3"] = PlayerState(player_id="p3", color="p3")
    state.seating_order = ["p1", "p2", "p3"]
    coexistence.choose(state, "000", _PL1, "p3")
    return state


def test_choose_marks_the_player_and_partners_are_symmetric() -> None:
    state = _three_players()
    assert coexistence.peaceful(state, "000", _PL1) == {"p3"}
    assert coexistence.coexisting_players(state, "000", _PL1) == ["p3"]
    assert coexistence.partners(state, "p3") == {"p2"}
    assert coexistence.partners(state, "p2") == {"p3"}
    # The controller choosing to coexist hands the planet over (R_coexistence 2.2 - see
    # tests/rulings_general/test_rulings_r_control.py).
    coexistence.choose(state, "000", _PL1, "p2")
    assert state.systems["000"].planet_owners[_PL1] == "p3"
    assert coexistence.peaceful(state, "000", _PL1) == {"p2"}


@ruling("R_coexistence/notes/14", "R_coexistence/notes/15")
def test_invader_fights_the_controller_and_the_coexisting_player_remains(
    registry: StaticDataRegistry,
) -> None:
    grid = inv_grid()
    state = invasion.begin_invasion(_three_players(), grid, registry)
    assert state.invasion is not None and state.invasion.phase is InvasionPhase.COMMIT
    state = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 2}})
    assert invasion.combat_planets(state, registry) == [_PL1]
    state = invasion.advance(state, grid, registry)  # Space Cannon Defense (none) -> combat
    started = battle.start_combat(state, grid, registry, _PL1)
    assert started.active_combat is not None and started.active_combat.defender == "p2"
    # p1 wins: p2's units are gone; Establish Control keeps p3 (and its PDS) coexisting.
    won = state.clone()
    del won.systems["000"].planet_units[_PL1]["p2"]
    assert won.invasion is not None
    won.invasion.combat_results = {_PL1: {"attacker": "p1", "defender": "p2", "winner": "p1"}}
    invasion._establish_control(won, registry)
    assert won.systems["000"].planet_owners[_PL1] == "p1"
    assert won.systems["000"].planet_units[_PL1]["p3"] == {"infantry": 1, "pds": 1}
    assert coexistence.peaceful(won, "000", _PL1) == {"p3"}


def _three_players_sharing_the_planet() -> GameState:
    """p1 invades; p2 controls the planet; p3 merely shares it (not coexisting by choice)."""
    state = inv_state(
        {"p1": {"carrier": 1, "infantry": 2}},
        {_PL1: {"p2": {"infantry": 1}, "p3": {"infantry": 1, "pds": 1}}},
        {_PL1: "p2"},
    )
    state.players["p3"] = PlayerState(player_id="p3", color="p3")
    state.seating_order = ["p1", "p2", "p3"]
    return state


def _in_ground_combat_step(state: GameState, attacker: str) -> GameState:
    state.invasion = InvasionState(
        position="000", attacker=attacker, phase=InvasionPhase.GROUND_COMBAT
    )
    state.active_system = "000"
    state.active_player_id = attacker
    state.tactical_step = TacticalStep.INVASION
    return state


@ruling("R_coexistence/notes/14")
def test_forced_ground_combat_fights_the_controller_not_every_sharer(
    registry: StaticDataRegistry,
) -> None:
    """With several players' ground forces there, the forced combat is against the controller.

    The other coexisting players stay out until the attacker declares an additional combat
    (notes 15); without the choice the three-sided combat was refused by core (fuzz late seed
    4421).
    """
    state = _three_players_sharing_the_planet()
    state.systems["000"].planet_units[_PL1]["p1"] = {"infantry": 2}  # committed
    state = _in_ground_combat_step(state, "p1")

    started = battle.start_combat(state, inv_grid(), registry, _PL1)

    assert started.active_combat is not None
    assert started.active_combat.defender == "p2"  # the planet's controller
    assert "p3" not in (started.active_combat.attacker, started.active_combat.defender)


@ruling("R_coexistence/notes/12", "R_coexistence/notes/16")
def test_controller_may_start_a_combat_against_the_coexisting_player(
    registry: StaticDataRegistry,
) -> None:
    state = _in_ground_combat_step(_three_players(), "p2")
    assert invasion.combat_planets(state, registry) == []  # nothing is forced
    assert invasion.optional_combats(state, registry) == {_PL1: ["p3"]}
    declared = invasion.declare_combat(state, registry, _PL1, "p3")
    assert invasion.combat_planets(declared, registry) == [_PL1]
    assert coexistence.peaceful(declared, "000", _PL1) == set()
    started = battle.start_combat(declared, inv_grid(), registry, _PL1)
    assert started.active_combat is not None and started.active_combat.defender == "p3"


@ruling("R_coexistence/notes/13")
def test_coexisting_player_may_start_a_combat_against_the_controller(
    registry: StaticDataRegistry,
) -> None:
    state = _in_ground_combat_step(_three_players(), "p3")
    assert invasion.combat_planets(state, registry) == []
    assert invasion.optional_combats(state, registry) == {_PL1: ["p2"]}
    with pytest.raises(ValueError, match="may not start"):
        invasion.declare_combat(state, registry, _PL1, "p1")
    declared = invasion.declare_combat(state, registry, _PL1, "p2")
    assert invasion.combat_planets(declared, registry) == [_PL1]


@ruling("R_coexistence/notes/4")
def test_committing_to_a_coexisting_planet_starts_no_combat(
    registry: StaticDataRegistry,
) -> None:
    state = _three_players()
    assert coexistence.fighting(state, "000", _PL1, "p3", ["p2"]) == []
    state = _in_ground_combat_step(state, "p3")
    assert state.invasion is not None
    state.invasion.committed = {_PL1: {"infantry": 1}}
    assert invasion.combat_planets(state, registry) == []
    invasion._establish_control(state, registry)
    assert state.systems["000"].planet_owners[_PL1] == "p2"
    assert coexistence.peaceful(state, "000", _PL1) == {"p3"}


@ruling("R_coexistence/notes/15")
def test_invader_may_start_an_additional_combat_after_winning(
    registry: StaticDataRegistry,
) -> None:
    grid = inv_grid()
    state = invasion.begin_invasion(_three_players(), grid, registry)
    state = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 2}})
    state = invasion.advance(state, grid, registry)  # -> Space Cannon Defense (p3's PDS)
    state = invasion.defense_pass(state, registry, _PL1)
    if state.invasion is not None and state.invasion.phase is InvasionPhase.SPACE_CANNON_DEFENSE:
        state = invasion.advance(state, grid, registry)
    assert invasion.optional_combats(state, registry) == {}  # not before winning
    assert state.invasion is not None
    del state.systems["000"].planet_units[_PL1]["p2"]
    state.invasion.combat_results = {_PL1: {"attacker": "p1", "defender": "p2", "winner": "p1"}}
    assert invasion.optional_combats(state, registry) == {_PL1: ["p3"]}
    # Declining is just moving on: the coexisting player stays.
    done = invasion.advance(state, grid, registry)
    assert done.systems["000"].planet_units[_PL1]["p3"] == {"infantry": 1, "pds": 1}
    declared = invasion.declare_combat(state, registry, _PL1, "p3")
    assert invasion.combat_planets(declared, registry) == [_PL1]
    assert declared.invasion is not None and declared.invasion.conquered == [_PL1]


@ruling("R_coexistence/notes/11", "R_coexistence/notes/11.1")
def test_bombardment_on_a_coexisting_planet_requires_the_target(
    registry: StaticDataRegistry,
) -> None:
    """User decision 2026-11-30: no "Auto" - the bombarding player names whose units are hit."""
    grid = inv_grid()
    state = _three_players()
    state.systems["000"].space_units["p1"]["dreadnought"] = 2
    del state.systems["000"].planet_units[_PL1]["p3"]["pds"]
    state = invasion.begin_invasion(state, grid, registry)
    with pytest.raises(ValueError, match="Choose whose units"):
        invasion.bombard(state, grid, registry, [BombardAssignment("dreadnought", _PL1, 2)])
    done = invasion.bombard(
        state,
        grid,
        registry,
        [
            BombardAssignment("dreadnought", _PL1, 1, "p2"),
            BombardAssignment("dreadnought", _PL1, 1, "p3"),
        ],
    )
    assert done.invasion is not None
    assert {e["defender"] for e in done.invasion.log if e["phase"] == "BOMBARDMENT"} == {"p2", "p3"}


@ruling("R_coexistence/notes/12")
def test_api_controller_declares_the_combat(registry: StaticDataRegistry) -> None:
    state = _in_ground_combat_step(_three_players(), "p2")
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    view = client.get("/tactical/invasion").json()
    assert list(view["optionalCombats"]) == [_PL1] and view["combatPlanets"] == []
    bad = client.post("/tactical/invasion/declare", json={"planet": _PL1, "target": "p1"})
    assert bad.status_code == 422
    ok = client.post("/tactical/invasion/declare", json={"planet": _PL1, "target": "p3"})
    assert ok.status_code == 200, ok.text
    assert client.get("/tactical/invasion").json()["combatPlanets"] == [_PL1]
def test_a_hel_titan_pds_is_never_an_exposed_structure() -> None:
    """T-0240: a structure-ground-force defends its planet (tirules C_agendas.md, Compensated
    Disarmament): an isolated Hel-Titan PDS is NOT destroyed as an exposed structure (R_pds/4)."""
    from src.core import rules_hooks, ship_roles

    rules_hooks.bind_registry(StaticDataRegistry(content_set="pax-1.0"))
    try:
        state = _three_players()
        del state.systems["000"].planet_units[_PL1]["p3"]["infantry"]
        state.players["p3"].faction = "titans"  # its PDS (Hel-Titan) is a ground force now
        assert "pds" in ship_roles.ground_types(state, "p3")
        destroyed = coexistence.destroy_exposed_structures(state, "000", _PL1)
        assert destroyed.get("p3") is None
        assert state.systems["000"].planet_units[_PL1]["p3"].get("pds") == 1
        # Without the upgrade the same PDS is a plain structure and is destroyed as before.
        state.players["p3"].faction = "sol"
        gone = coexistence.destroy_exposed_structures(state, "000", _PL1)
        assert gone == {"p3": {"pds": 1}}
    finally:
        rules_hooks.bind_registry(StaticDataRegistry())


