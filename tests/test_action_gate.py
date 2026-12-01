"""Bramy czasowe akcji: produkcja i ruch tylko w swoim kroku i tylko gdy stół czeka.

Reguły: RULES.md 29.2 (okna reakcji), 33.2 (produkcja w kroku PRODUCTION), 38 (ruch w kroku
MOVEMENT), 42.1 (nadwyżka puli), 54.10 (pauza reakcji). Bramy żyją w ``core/timing``
(``require_ready_for_action`` / ``require_tactical_step``) i wołają je ``production.produce``
oraz ``movement.move_fleet`` — wcześniej obie funkcje sprawdzały wyłącznie okna limitów.
"""

from __future__ import annotations

import pytest

from src.core import movement, production, timing
from src.core.game_state import (
    GameState,
    HeldPlay,
    Phase,
    PlayerState,
    ReactionPause,
    StrategyResolution,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.production import ProductionOrder
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _grid(*specs: tuple[str, str]) -> HexGrid:
    grid = HexGrid()
    for position, system_id in specs:
        grid.place_system(position, system_id)
    grid.build_edges()
    return grid


def _production_state(step: TacticalStep | None = TacticalStep.PRODUCTION) -> GameState:
    """p1 z dokiem na Jord (res 4, PRODUCTION 2) w aktywnym systemie 000, 6 TG na zapłatę."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=step,
        players={
            "p1": PlayerState(player_id="p1", faction="sol", trade_goods=6),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1}}},
            )
        },
    )


def _movement_state(step: TacticalStep | None = TacticalStep.MOVEMENT) -> GameState:
    """p1 z dwoma niszczycielami w 101; aktywny system 000 (sąsiednie)."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=step,
        players={"p1": PlayerState(player_id="p1", faction="sol")},
        systems={
            "101": SystemState(
                position="101",
                system_id="20",
                space_units={"p1": {"destroyer": 2}},
            )
        },
    )


# --- Produkcja -------------------------------------------------------------------------------


def test_production_allowed_during_production_step(registry: StaticDataRegistry) -> None:
    grid = _grid(("000", "18"))
    state = _production_state()
    after = production.produce(state, grid, registry, "p1", [ProductionOrder("destroyer", 1)])
    assert after.systems["000"].space_units["p1"]["destroyer"] == 1


@pytest.mark.parametrize(
    "step",
    [
        TacticalStep.MOVEMENT,
        TacticalStep.SPACE_CANNON,
        TacticalStep.SPACE_COMBAT,
        TacticalStep.INVASION,
    ],
)
def test_production_rejected_outside_production_step(
    registry: StaticDataRegistry, step: TacticalStep
) -> None:
    grid = _grid(("000", "18"))
    state = _production_state(step)
    with pytest.raises(ValueError, match="only possible during the production step"):
        production.produce(state, grid, registry, "p1", [ProductionOrder("destroyer", 1)])


def test_production_rejected_while_a_window_is_open(registry: StaticDataRegistry) -> None:
    grid = _grid(("000", "18"))
    state = timing.open_window(_production_state(), WindowType.REACTION, ["p2"], context={})
    with pytest.raises(ValueError, match="timing window is open"):
        production.produce(state, grid, registry, "p1", [ProductionOrder("destroyer", 1)])


def test_production_rejected_while_a_card_waits_for_reactions(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(("000", "18"))
    state = _production_state()
    state.held_play = HeldPlay.model_construct(player_id="p1", card_id="sabotage1")
    with pytest.raises(ValueError, match="timing window"):
        production.produce(state, grid, registry, "p1", [ProductionOrder("destroyer", 1)])


def test_production_rejected_during_the_reaction_pause(registry: StaticDataRegistry) -> None:
    grid = _grid(("000", "18"))
    state = _production_state()
    state.reaction_pause = ReactionPause(
        key="r1:agenda", event="agenda.revealed", moment="AFTER", label="agenda", opened_at=0.0
    )
    with pytest.raises(ValueError, match="Players may react now"):
        production.produce(state, grid, registry, "p1", [ProductionOrder("destroyer", 1)])


# --- Ruch ------------------------------------------------------------------------------------


def _move(state: GameState, grid: HexGrid, registry: StaticDataRegistry) -> GameState:
    return movement.move_fleet(state, grid, registry, "101", {"destroyer": 1}, {}, "p1")


def test_movement_allowed_during_movement_step(registry: StaticDataRegistry) -> None:
    grid = _grid(("000", "18"), ("101", "20"))
    after = _move(_movement_state(), grid, registry)
    assert after.systems["101"].space_units["p1"]["destroyer"] == 1
    assert after.systems["000"].space_units["p1"]["destroyer"] == 1


@pytest.mark.parametrize(
    "step",
    [
        TacticalStep.SPACE_CANNON,
        TacticalStep.SPACE_COMBAT,
        TacticalStep.INVASION,
        TacticalStep.PRODUCTION,
    ],
)
def test_movement_rejected_outside_movement_step(
    registry: StaticDataRegistry, step: TacticalStep
) -> None:
    grid = _grid(("000", "18"), ("101", "20"))
    with pytest.raises(ValueError, match="only possible during the movement step"):
        _move(_movement_state(step), grid, registry)


def test_movement_rejected_while_a_window_is_open(registry: StaticDataRegistry) -> None:
    grid = _grid(("000", "18"), ("101", "20"))
    state = timing.open_window(_movement_state(), WindowType.REACTION, ["p2"], context={})
    with pytest.raises(ValueError, match="timing window is open"):
        _move(state, grid, registry)


# --- Brama wspólna ---------------------------------------------------------------------------


def test_require_ready_for_action_blocks_an_unresolved_primary() -> None:
    state = _movement_state()
    state.pending_strategy = StrategyResolution(initiative=1, owner_id="p1", step="pick")
    with pytest.raises(ValueError, match="Finish resolving the strategy card"):
        timing.require_ready_for_action(state)


def test_require_ready_for_action_accepts_a_waiting_table() -> None:
    timing.require_ready_for_action(_movement_state())  # nie rzuca
