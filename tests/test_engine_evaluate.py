"""Bot valuation of relic pseudo-planets (``src/engine/evaluate.py``, RULES.md 59/65).

Fast unit test of the ``planets_value`` term - not the slow multi-round engine simulation
(``tests/engine/``). The Triad is spent like a planet card, so the bot values it like one.
"""

from __future__ import annotations

from src.core import variants
from src.core.game_state import GameState, PlayerState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine.action_base import EngineContext
from src.engine.evaluate import planets_value


def test_planets_value_counts_the_triad(registry: StaticDataRegistry) -> None:
    """Jord (4 res + 2 inf) plus The Triad (3 + two fragment types = 5) = 6 + 10."""
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1",
                faction="sol",
                controlled_planets=["jord"],
                relics=["thetriad"],
                relic_fragments=["crf1", "hrf1"],
            )
        }
    )
    ctx = EngineContext(registry=registry, grid=HexGrid())

    assert planets_value(state, ctx, "p1") == 16.0


def test_planets_value_keeps_an_exhausted_triad(registry: StaticDataRegistry) -> None:
    """The planet term counts the owned card, ready or spent (no readiness filter)."""
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1",
                faction="sol",
                controlled_planets=["jord"],
                relics=["thetriad"],
                exhausted_relics=["thetriad"],
            )
        }
    )
    ctx = EngineContext(registry=registry, grid=HexGrid())

    assert planets_value(state, ctx, "p1") == 12.0  # Jord 6 + Triad 3+3


def test_planets_value_counts_a_vote_only_pseudo_planet_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Syncretone has no resource value: only its influence (players) counts."""
    assert pax_registry.content_set == variants.PAX
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1",
                faction="sol",
                controlled_planets=["jord"],
                relics=["absol_syncretone"],
            ),
            "p2": PlayerState(player_id="p2", faction="hacan"),
        }
    )
    ctx = EngineContext(registry=pax_registry, grid=HexGrid())

    assert planets_value(state, ctx, "p1") == 8.0  # Jord 6 + Syncretone influence 2
