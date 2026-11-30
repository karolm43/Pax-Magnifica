"""Construction and Warfare (Thunder's Edge) — rulings ``R_construction.md`` / ``R_warfare.md``.

Source: upstream tirules (official TE text). Engine: ``src/core/strategy_cards/construction.py``,
``src/core/strategy_cards/warfare.py`` (RULES.md 30.11, 30.12). Shared scenario: p1 (Sol) holds the
card, home dock on Jord (101); p2 has a dock on Arinam (102, its home system).
"""

from __future__ import annotations

import pytest

from src.core import (
    action_budget,
    movement,
    production,
    strategic_action,
    tactical,
    timing,
    triggers,
)
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.hooks.factions import xxcha
from src.core.production import ProductionOrder
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling

CONSTRUCTION = 4
WARFARE = 6


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("101", "26")
    grid.place_system("102", "27")
    grid.build_edges()
    return grid


def _state(card: int, *, third: bool = False) -> GameState:
    seating = ["p1", "p2", "p3"] if third else ["p1", "p2"]
    players = {
        "p1": PlayerState(
            player_id="p1", color="red", faction="sol", strategy_cards=[card], trade_goods=20,
            home_position="101",
        ),
        "p2": PlayerState(
            player_id="p2", color="green", faction="sol", home_position="102", trade_goods=20,
        ),
    }
    if third:
        players["p3"] = PlayerState(player_id="p3", color="blue", faction="sol")
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=seating,
        systems={
            "000": SystemState(position="000", system_id="18"),
            "101": SystemState(
                position="101", system_id="26", planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1}}},
            ),
            "102": SystemState(
                position="102", system_id="27", planet_owners={"arinam": "p2"},
                planet_units={"arinam": {"p2": {"spacedock": 1}}},
            ),
        },
        players=players,
    )


def _units(state: GameState, pos: str, planet: str, pid: str) -> dict[str, int]:
    return state.systems[pos].planet_units.get(planet, {}).get(pid, {})


def _tokens_on_board(state: GameState, pid: str) -> int:
    return sum(pid in s.command_tokens for s in state.systems.values())


# ============================================================================ Construction


def _construction_place(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = strategic_action.play_strategy_card(state, registry, "p1", CONSTRUCTION)
    return strategic_action.submit_primary_step(state, registry, "p1", {"option": "structure"})


@ruling("R_construction/rules-reference/1")
def test_construction_is_a_strategic_action_in_the_action_phase(
    registry: StaticDataRegistry,
) -> None:
    state = strategic_action.play_strategy_card(_state(CONSTRUCTION), registry, "p1", CONSTRUCTION)
    assert state.pending_strategy is not None and state.pending_strategy.step == "choose_option"
    assert CONSTRUCTION in state.players["p1"].exhausted_strategy_cards
    other = _state(CONSTRUCTION)
    other.phase = Phase.STATUS
    with pytest.raises(ValueError, match="action phase"):
        strategic_action.play_strategy_card(other, registry, "p1", CONSTRUCTION)


@ruling("R_construction/rules-reference/2")
def test_construction_primary_placements_are_optional(registry: StaticDataRegistry) -> None:
    """„may either place ... Then, that player may place” - both placements can be declined even
    with legal spots available."""
    state = _construction_place(_state(CONSTRUCTION), registry)
    assert strategic_action.step_options(state, registry, "p1") is not None
    state = strategic_action.submit_primary_step(state, registry, "p1", {"planet": None})
    assert state.pending_strategy is not None and state.pending_strategy.step == "place_structure_2"
    state = strategic_action.submit_primary_step(state, registry, "p1", {"planet": None})
    assert state.pending_strategy is None
    assert _units(state, "101", "jord", "p1") == {"spacedock": 1}


@ruling("R_construction/rules-reference/2.1")
def test_construction_structures_on_same_or_different_planets(registry: StaticDataRegistry) -> None:
    state = _state(CONSTRUCTION)
    state.systems["102"].planet_owners["arinam"] = "p1"
    state.systems["102"].planet_units = {}
    state = _construction_place(state, registry)
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"planet": "jord", "structure": "pds"}
    )
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"planet": "arinam", "structure": "spacedock"}
    )
    assert _units(state, "101", "jord", "p1") == {"spacedock": 1, "pds": 1}
    assert _units(state, "102", "arinam", "p1") == {"spacedock": 1}


@ruling("R_construction/rules-reference/2.2")
def test_construction_ignores_command_tokens_in_the_system(registry: StaticDataRegistry) -> None:
    state = _state(CONSTRUCTION)
    state.systems["101"].command_tokens = ["p1"]
    state = _construction_place(state, registry)
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"planet": "jord", "structure": "pds"}
    )
    assert _units(state, "101", "jord", "p1")["pds"] == 1


@ruling("R_construction/rules-reference/3", "R_construction/notes/5")
def test_construction_secondary_clockwise_token_placed_nowhere(
    registry: StaticDataRegistry,
) -> None:
    """Secondary: players to the left of the active player, clockwise; the strategy token is spent
    but lands in no system, no system is activated, and a token already in the system is
    irrelevant."""
    state = _state(CONSTRUCTION, third=True)
    state.active_player_id = "p2"
    state.players["p1"].strategy_cards = []
    state.players["p2"].strategy_cards = [CONSTRUCTION]
    state.systems["101"].command_tokens = ["p1"]  # p1's own token in the target system
    state = strategic_action.play_strategy_card(state, registry, "p2", CONSTRUCTION)
    state = strategic_action.submit_primary_step(state, registry, "p2", {"option": "structure"})
    state = strategic_action.submit_primary_step(state, registry, "p2", {"planet": None})
    state = strategic_action.submit_primary_step(state, registry, "p2", {"planet": None})
    assert state.pending_window is not None
    assert state.pending_window.queue == ["p3", "p1"]
    state = strategic_action.resolve_secondary(state, registry, "p3", execute=False)
    tokens_before = _tokens_on_board(state, "p1")
    state = strategic_action.resolve_secondary(
        state, registry, "p1", execute=True, payload={"planet": "jord", "structure": "pds"}
    )
    assert _units(state, "101", "jord", "p1")["pds"] == 1
    assert state.players["p1"].strategic_cc == 1
    assert _tokens_on_board(state, "p1") == tokens_before
    assert state.active_system is None


@ruling("R_construction/rules-reference/4")
def test_construction_takes_structure_from_reinforcements(registry: StaticDataRegistry) -> None:
    before = production.reinforcements_left(_state(CONSTRUCTION), "p1", "pds")
    state = _construction_place(_state(CONSTRUCTION), registry)
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"planet": "jord", "structure": "pds"}
    )
    assert before is not None
    assert production.reinforcements_left(state, "p1", "pds") == before - 1


def _empty_pds_reinforcements(state: GameState) -> None:
    state.systems["101"].planet_owners.update({"a": "p1", "b": "p1", "c": "p1"})
    for planet in ("a", "b", "c"):
        state.systems["101"].planet_units[planet] = {"p1": {"pds": 2}}


@ruling("R_construction/rules-reference/4.1")
def test_construction_empty_reinforcements_take_from_system_without_own_token(
    registry: StaticDataRegistry,
) -> None:
    state = _state(CONSTRUCTION)
    _empty_pds_reinforcements(state)
    state.systems["102"].planet_owners["arinam"] = "p1"
    state.systems["102"].planet_units = {}
    blocked = state.clone()
    state = _construction_place(state, registry)
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"planet": "arinam", "structure": "pds", "source": "a"}
    )
    assert _units(state, "102", "arinam", "p1") == {"pds": 1}
    assert _units(state, "101", "a", "p1") == {"pds": 1}
    # The source system holds p1's command token - the PDS cannot come from there.
    blocked.systems["101"].command_tokens = ["p1"]
    blocked = _construction_place(blocked, registry)
    with pytest.raises(ValueError, match="reinforcements"):
        strategic_action.submit_primary_step(
            blocked, registry, "p1", {"planet": "arinam", "structure": "pds", "source": "a"}
        )


@ruling("R_construction/notes/1", "R_construction/notes/2")
def test_construction_structure_limits_per_planet(registry: StaticDataRegistry) -> None:
    state = _construction_place(_state(CONSTRUCTION), registry)
    with pytest.raises(ValueError, match="maximum"):
        strategic_action.submit_primary_step(
            state, registry, "p1", {"planet": "jord", "structure": "spacedock"}
        )
    state.systems["101"].planet_units["jord"]["p1"]["pds"] = 2
    with pytest.raises(ValueError, match="maximum"):
        strategic_action.submit_primary_step(
            state, registry, "p1", {"planet": "jord", "structure": "pds"}
        )


@ruling("R_construction/notes/3")
def test_construction_not_on_demilitarized_zone(registry: StaticDataRegistry) -> None:
    state = _construction_place(_state(CONSTRUCTION), registry)
    state.planet_attachments["jord"] = ["dmz"]
    with pytest.raises(ValueError, match="Demilitarized"):
        strategic_action.submit_primary_step(
            state, registry, "p1", {"planet": "jord", "structure": "pds"}
        )
    prompt = strategic_action.step_options(state, registry, "p1")
    assert prompt is not None and "jord" not in prompt["options"]["placeable"]


@ruling("R_construction/notes/4")
def test_construction_placement_is_not_production(registry: StaticDataRegistry) -> None:
    """No cost, no production rules: trade goods untouched, no production counter or grant."""
    state = _construction_place(_state(CONSTRUCTION), registry)
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"planet": "jord", "structure": "pds"}
    )
    assert state.players["p1"].trade_goods == 20
    assert state.production_used == 0 and state.production_grant is None
    assert state.production_placed == {}


# ============================================================================ Warfare


def _warfare_activate(state: GameState, registry: StaticDataRegistry, grid: HexGrid,
                      system: str) -> GameState:
    state = strategic_action.play_strategy_card(state, registry, "p1", WARFARE, grid=grid)
    state = strategic_action.submit_primary_step(state, registry, "p1", {}, grid=grid)
    return strategic_action.submit_primary_step(
        state, registry, "p1", {"system": system}, grid=grid
    )


@ruling("R_warfare/rules-reference/1", "R_warfare/rules-reference/2")
def test_warfare_tactical_action_without_token_and_redistribution(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid()
    state = _state(WARFARE)
    state.systems["102"].command_tokens = ["p1"]
    state = strategic_action.play_strategy_card(state, registry, "p1", WARFARE, grid=grid)
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"tactical": 4, "fleet": 2, "strategic": 2}, grid=grid
    )
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"system": "102"}, grid=grid
    )
    assert state.active_system == "102"  # still counts as activated
    assert state.systems["102"].command_tokens == ["p1"]
    assert state.players["p1"].tactical_cc == 4
    state = tactical.end_tactical_action(state)
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"tactical": 2, "fleet": 4, "strategic": 2}, grid=grid
    )
    assert (state.players["p1"].tactical_cc, state.players["p1"].fleet_cc) == (2, 4)


@ruling("R_warfare/rules-reference/3")
def test_warfare_secondary_uses_every_production_unit_clockwise(
    registry: StaticDataRegistry,
) -> None:
    """Every unit with PRODUCTION in the home system (here Arborec Letani Warriors, no dock)."""
    grid = _grid()
    state = _state(WARFARE, third=True)
    state.players["p2"].faction = "arborec"
    state.systems["102"].planet_units = {"arinam": {"p2": {"infantry": 2}}}
    state = _warfare_activate(state, registry, grid, "000")
    state = tactical.end_tactical_action(state)
    state = strategic_action.submit_primary_step(state, registry, "p1", {}, grid=grid)
    assert state.pending_window is not None and state.pending_window.queue == ["p2", "p3"]
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=True)
    producers = production.producers(state, registry, "p2", "102")
    assert {p.base_type for p in producers} == {"infantry"}
    state = production.produce(
        state, grid, registry, "p2", [ProductionOrder("infantry", 1, zone="arinam")]
    )
    assert _units(state, "102", "arinam", "p2")["infantry"] == 3


@ruling("R_warfare/rules-reference/3.1", "R_warfare/notes/1")
def test_warfare_secondary_does_not_activate_home(registry: StaticDataRegistry) -> None:
    """The token is not placed in the home system, which is not activated - and the secondary
    works even with the player's own token already there."""
    grid = _grid()
    state = _state(WARFARE)
    state.systems["102"].command_tokens = ["p2"]
    state = _warfare_activate(state, registry, grid, "000")
    state = tactical.end_tactical_action(state)
    state = strategic_action.submit_primary_step(state, registry, "p1", {}, grid=grid)
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=True)
    assert state.systems["102"].command_tokens == ["p2"]
    assert state.players["p2"].strategic_cc == 1
    assert state.active_system is None
    assert production.production_system(state) == "102"


def _nullification_setup() -> GameState:
    state = _state(WARFARE)
    state.players["p2"].faction = "xxcha"
    state.players["p2"].technologies = [xxcha.NULLIFICATION]
    state.systems["000"].space_units = {"p1": {"cruiser": 1}, "p2": {"destroyer": 1}}
    return state


@ruling("R_warfare/notes/2")
def test_warfare_rest_resolves_when_turn_is_ended(registry: StaticDataRegistry) -> None:
    """Nullification Field ends p1's turn during the Warfare tactical action: the tactical action
    ends, yet the redistribution after it and the secondaries still resolve; p1 can take no
    further action."""
    grid = _grid()
    state = _warfare_activate(_nullification_setup(), registry, grid, "000")
    xxcha.nullification_field(state, "p2", {"player": "p1", "position": "000"})
    assert state.active_system is None
    assert state.pending_strategy is not None
    assert state.pending_strategy.step == "redistribute_after"
    assert state.active_player_id == "p1"
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"tactical": 2, "fleet": 4, "strategic": 2}, grid=grid
    )
    assert state.players["p1"].fleet_cc == 4
    assert state.pending_window is not None  # secondary window for p2
    assert timing.current_responder(state) == "p2"
    with pytest.raises(ValueError, match="turn was ended"):
        action_budget.require_free_action(state, "p1")


@ruling("R_warfare/notes/2")
def test_warfare_rest_resolves_after_minister_of_peace(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state(WARFARE)
    state.decks.agenda_laws["minister_peace"] = "p2"
    state.systems["000"].space_units = {"p1": {"cruiser": 1}, "p2": {"destroyer": 1}}
    state = _warfare_activate(state, registry, grid, "000")
    offer = next(o for o in triggers.offers_for(state, "p2") if o.label == "Minister of Peace")
    state = triggers.accept_offer(state, "p2", offer.id)
    assert "minister_peace" not in state.decks.agenda_laws
    assert state.active_system is None
    assert state.pending_strategy is not None
    assert state.pending_strategy.step == "redistribute_after"
    state = strategic_action.submit_primary_step(state, registry, "p1", {}, grid=grid)
    assert state.pending_window is not None
    with pytest.raises(ValueError, match="turn was ended"):
        action_budget.require_free_action(state, "p1")


@ruling("R_warfare/notes/3")
def test_warfare_ships_move_into_but_not_out_of_own_token_systems(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid()
    state = _state(WARFARE)
    state.systems["000"].command_tokens = ["p1"]  # the Warfare system holds p1's token
    state.systems["101"].space_units = {"p1": {"cruiser": 1}}
    state.systems["102"].space_units = {"p1": {"cruiser": 1}}
    state.systems["102"].command_tokens = ["p1"]
    state = _warfare_activate(state, registry, grid, "000")
    assert movement.can_move(state, grid, registry, "101", "cruiser", "p1") == (True, "")
    ok, why = movement.can_move(state, grid, registry, "102", "cruiser", "p1")
    assert not ok and "own command token" in why


@ruling("R_warfare/notes/3.1")
def test_warfare_system_ships_may_move_later_that_round(registry: StaticDataRegistry) -> None:
    """No token lands in the Warfare system, so its ships (also ones produced there) may move
    during a later tactical action that round."""
    grid = _grid()
    state = _state(WARFARE)
    state = _warfare_activate(state, registry, grid, "101")
    state.systems["101"].space_units = {"p1": {"cruiser": 1}}  # e.g. produced at Jord's dock
    state = tactical.end_tactical_action(state)
    state = strategic_action.submit_primary_step(state, registry, "p1", {}, grid=grid)
    assert "p1" not in state.systems["101"].command_tokens
    # A later tactical action of p1 that round, into the neighbouring system.
    later = state.clone()
    later.pending_window = None
    later.active_system = "000"
    assert movement.can_move(later, grid, registry, "101", "cruiser", "p1") == (True, "")
