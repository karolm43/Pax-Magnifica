"""Bot valuation of relic pseudo-planets (``src/engine/evaluate.py``, RULES.md 59/65).

Fast unit test of the ``planets_value`` term - not the slow multi-round engine simulation
(``tests/engine/``). The Triad is spent like a planet card, so the bot values it like one.
"""

from __future__ import annotations

import pytest

from src.core import planet_stats, relic_forge, variants
from src.core.game_state import GameState, Phase, PlayerState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine.action_base import EngineContext
from src.engine.evaluate import (
    exhausted_planets_value,
    planets_value,
    value,
    weights_from,
)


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


def test_exhausted_planet_lowers_the_value_by_the_configured_share(
    registry: StaticDataRegistry,
) -> None:
    """An exhausted planet keeps its ``planets`` value and adds the negative share once."""
    weights = weights_from(registry.engine_config.bot.algorithm_params["greedy"])
    ready = GameState(
        players={
            "p1": PlayerState(
                player_id="p1",
                faction="sol",
                controlled_planets=["jord"],
            )
        }
    )
    exhausted = ready.clone()
    exhausted.players["p1"].exhausted_planets = ["jord"]
    ctx = EngineContext(registry=registry, grid=HexGrid())
    stats = planet_stats.planet_stats(ready, registry, "jord")
    assert stats is not None
    share = float(stats.resources + stats.influence)

    assert exhausted_planets_value(exhausted, ctx, "p1") == share
    assert planets_value(exhausted, ctx, "p1") == planets_value(ready, ctx, "p1")
    assert value(exhausted, ctx, "p1", weights) < value(ready, ctx, "p1", weights)
    assert value(exhausted, ctx, "p1", weights) - value(ready, ctx, "p1", weights) == (
        weights["exhausted_planets"] * share
    )


def test_forging_a_relic_scores_positive_with_shipped_weights(
    registry: StaticDataRegistry,
) -> None:
    """Three fragments -> one relic gains relics - 3 * relic_fragments, at least +5 shipped."""
    weights = weights_from(registry.engine_config.bot.algorithm_params["greedy"])
    expected = weights["relics"] - 3 * weights["relic_fragments"]
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(
                player_id="p1",
                faction="sol",
                relic_fragments=["crf1", "crf2", "crf3"],
            )
        },
    )
    ctx = EngineContext(registry=registry, grid=HexGrid())
    before = value(state, ctx, "p1", weights)

    after_state = relic_forge.forge(state, registry, "p1", ["crf1", "crf2", "crf3"])
    after = value(after_state, ctx, "p1", weights)

    assert after > before
    assert after - before == pytest.approx(expected)
    assert expected >= 5.0
