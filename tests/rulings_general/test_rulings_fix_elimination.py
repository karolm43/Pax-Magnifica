"""Elimination: the faction-specific components (``R_elimination`` 10.5, 10.6 and 11).

When the Mahact is eliminated, other players' command tokens on its faction sheet go back to
their owners' reinforcements (10.5). When a player holding a token on the Mahact's sheet is
eliminated, the token stays in play and so does their unlocked commander - Imperia keeps it
usable (10.6). Units captured by the eliminated player return to their original owners'
reinforcements (11).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import (
    capture,
    command_tokens,
    elimination,
    faction_components,
    leaders,
    production,
    rules_hooks,
)
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hooks.factions import mentak
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling

MAHACT_HOME, MENTAK_HOME, PLANET_SYSTEM = "101", "102", "103"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    yield


def _state() -> GameState:
    """p1 = the Mahact, p2 = Mentak; both are eliminable (home system only, no units, no
    planets). p3 holds a planet, so the board is not empty after one elimination."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p3",
        speaker_id="p3",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", color="purple", faction="mahact",
                              home_position=MAHACT_HOME),
            "p2": PlayerState(player_id="p2", color="red", faction="mentak",
                              home_position=MENTAK_HOME),
            "p3": PlayerState(player_id="p3", color="green", faction="sol",
                              controlled_planets=["abyz"]),
        },
        systems={
            MAHACT_HOME: SystemState(position=MAHACT_HOME, system_id="52"),
            MENTAK_HOME: SystemState(position=MENTAK_HOME, system_id="19"),
            PLANET_SYSTEM: SystemState(
                position=PLANET_SYSTEM, system_id="20", planet_owners={"abyz": "p3"},
                planet_units={"abyz": {"p3": {"infantry": 1}}},
            ),
        },
    )


@ruling("R_elimination/rules-reference/10.5")
def test_eliminated_holder_returns_foreign_command_tokens(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    p1 = state.players["p1"]
    p1.fleet_cc = 1
    p1.foreign_fleet_tokens = ["p2"]
    state.players["p2"].cc_reinf = 3
    assert command_tokens.fleet_pool_count(state, "p1") == 2  # own + the Mentak token

    elimination.eliminate(state, registry, "p1")

    assert "p1" not in state.players
    assert state.players["p2"].cc_reinf == 4  # back to its OWNER's reinforcements
    assert [e.player_id for e in state.eliminated_players] == ["p1"]


@ruling("R_elimination/rules-reference/10.6")
def test_eliminated_owners_token_and_commander_stay_in_play(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    p1 = state.players["p1"]
    p1.foreign_fleet_tokens = ["p2"]
    state.players["p2"].leader_states = {mentak.COMMANDER: leaders.LOCKED}
    assert mentak.COMMANDER not in faction_components.borrowed_commanders(state, "p1")

    state.players["p2"].leader_states = {mentak.COMMANDER: leaders.UNLOCKED}
    assert mentak.COMMANDER in faction_components.borrowed_commanders(state, "p1")
    pool = command_tokens.fleet_pool_count(state, "p1")

    elimination.eliminate(state, registry, "p2")

    # The token stays in the Mahact's fleet pool and keeps working (Imperia).
    assert state.players["p1"].foreign_fleet_tokens == ["p2"]
    assert command_tokens.fleet_pool_count(state, "p1") == pool
    assert state.eliminated_players[-1].unlocked_commanders == [mentak.COMMANDER]
    assert mentak.COMMANDER in faction_components.borrowed_commanders(state, "p1")
    sources = rules_hooks.owned_sources(state, "p1")
    assert rules_hooks.HookSource(rules_hooks.SOURCE_LEADER, mentak.COMMANDER) in sources

    # A later effect returning the token sends it to the game box; the commander goes with it.
    command_tokens.return_foreign_fleet_token(state, "p1", "p2")
    assert state.players["p1"].foreign_fleet_tokens == []
    assert mentak.COMMANDER not in faction_components.borrowed_commanders(state, "p1")


@ruling("R_elimination/rules-reference/11")
def test_captured_units_return_to_their_owners(registry: StaticDataRegistry) -> None:
    state = _state()
    p1 = state.players["p1"]
    # The Mahact holds 2 Mentak cruisers, one of its own destroyers and a fighter token.
    p1.captured_units = {"p2": {"cruiser": 2}, "p1": {"destroyer": 1}}
    p1.captured_tokens = {"fighter": 1}
    before = production.reinforcements_left(state, "p2", "cruiser")
    assert before is not None

    back = capture.return_all(state, "p1")

    assert back == {"p2": {"cruiser": 2}}
    assert production.reinforcements_left(state, "p2", "cruiser") == before + 2
    assert p1.captured_units == {} and p1.captured_tokens == {}

    # End to end: the eliminated player's sheet takes nothing off the board with it.
    p1.captured_units = {"p2": {"destroyer": 1}}
    with_capture = production.reinforcements_left(state, "p2", "destroyer")
    elimination.eliminate(state, registry, "p1")
    assert production.reinforcements_left(state, "p2", "destroyer") == (with_capture or 0) + 1

    # Units captured from a player who was already eliminated go to the box, not to a pool.
    elimination.eliminate(state, registry, "p3")
    state.players["p2"].captured_units = {"p3": {"carrier": 1}}
    assert capture.return_all(state, "p2") == {}
    assert state.players["p2"].captured_units == {}
