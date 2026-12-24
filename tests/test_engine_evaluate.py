"""Bot valuation of relic pseudo-planets (``src/engine/evaluate.py``, RULES.md 59/65).

Fast unit test of the ``planets_value`` term - not the slow multi-round engine simulation
(``tests/engine/``). The Triad is spent like a planet card, so the bot values it like one.
"""

from __future__ import annotations

import pytest

from src.core import planet_stats, relic_forge, variants
from src.core.game_state import (
    ActiveCombat,
    GameState,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from src.engine.action_base import EngineContext
from src.engine.evaluate import (
    command_tokens_value,
    evaluate,
    exhausted_planets_value,
    home_threat_value,
    open_combat_losses,
    planets_value,
    relic_fragments_value,
    relics_value,
    value,
    weights_from,
)


def test_planets_value_counts_the_triad(registry: StaticDataRegistry) -> None:
    """Jord (flat 1 + 4 res + 2 inf) plus The Triad (3 + two fragment types = 5) = 7 + 10."""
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

    assert planets_value(state, ctx, "p1") == 17.0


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

    assert planets_value(state, ctx, "p1") == 13.0  # Jord (1+6) + Triad 3+3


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

    assert planets_value(state, ctx, "p1") == 9.0  # Jord (1+6) + Syncretone influence 2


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
    # Exhaustion is charged at the planet's better value (resources OR influence).
    share = float(max(stats.resources, stats.influence))

    assert exhausted_planets_value(exhausted, ctx, "p1") == share
    assert planets_value(exhausted, ctx, "p1") == planets_value(ready, ctx, "p1")
    assert value(exhausted, ctx, "p1", weights) < value(ready, ctx, "p1", weights)
    assert value(exhausted, ctx, "p1", weights) - value(ready, ctx, "p1", weights) == (
        pytest.approx(weights["exhausted_planets"] * share)
    )


def test_command_tokens_count_the_pools_only(registry: StaticDataRegistry) -> None:
    """Reinforcements do not count: moving one into a pool raises the value, and
    spending a pool token on the board lowers it (T-0899)."""
    weights = weights_from(registry.engine_config.bot.algorithm_params["greedy"])
    ctx = EngineContext(registry=registry, grid=HexGrid())
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1",
                faction="sol",
                tactical_cc=2,
                fleet_cc=0,
                strategic_cc=0,
                cc_reinf=3,
            )
        }
    )

    assert command_tokens_value(state, ctx, "p1") == 2.0
    before = value(state, ctx, "p1", weights)

    bought = state.clone()
    bought.players["p1"].cc_reinf -= 1
    bought.players["p1"].tactical_cc += 1
    assert value(bought, ctx, "p1", weights) - before == pytest.approx(
        weights["command_tokens"]
    )

    spent = state.clone()
    spent.players["p1"].tactical_cc -= 1
    assert before - value(spent, ctx, "p1", weights) == pytest.approx(
        weights["command_tokens"]
    )


def test_building_a_unit_beats_its_cost_with_shipped_weights(
    registry: StaticDataRegistry,
) -> None:
    """Real ``value()`` change (T-0899 rework): paying 3 trade goods for a carrier
    (cost 3) raises the position - a built unit is worth slightly more than it costs."""
    weights = weights_from(registry.engine_config.bot.algorithm_params["greedy"])
    ctx = EngineContext(registry=registry, grid=HexGrid())
    before = GameState(
        players={"p1": PlayerState(player_id="p1", faction="sol", trade_goods=10)},
        systems={"301": SystemState(position="301", system_id="1")},
    )
    built = before.clone()
    built.players["p1"].trade_goods -= 3
    built.systems["301"].space_units["p1"] = {"carrier": 1}

    gain = value(built, ctx, "p1", weights) - value(before, ctx, "p1", weights)
    assert gain == pytest.approx(3 * weights["fleet"] - 3 * weights["trade_goods"])
    assert gain > 0


def test_buying_a_token_beats_its_cost_with_shipped_weights(
    registry: StaticDataRegistry,
) -> None:
    """Real ``value()`` change: spending 3 trade goods on a command token in a pool
    raises the position (the token term counts the pools only)."""
    weights = weights_from(registry.engine_config.bot.algorithm_params["greedy"])
    ctx = EngineContext(registry=registry, grid=HexGrid())
    before = GameState(
        players={
            "p1": PlayerState(
                player_id="p1", faction="sol", trade_goods=10, tactical_cc=1, cc_reinf=5
            )
        }
    )
    bought = before.clone()
    bought.players["p1"].trade_goods -= 3
    bought.players["p1"].cc_reinf -= 1
    bought.players["p1"].tactical_cc += 1

    gain = value(bought, ctx, "p1", weights) - value(before, ctx, "p1", weights)
    assert gain == pytest.approx(weights["command_tokens"] - 3 * weights["trade_goods"])
    assert gain > 0


def test_taking_a_one_zero_planet_beats_the_token_spent_on_it(
    registry: StaticDataRegistry,
) -> None:
    """Real ``value()`` change: controlling a free 1/0 planet (flat 1 + 1 resource)
    is worth more than one pool token - the token used to activate its system."""
    weights = weights_from(registry.engine_config.bot.algorithm_params["greedy"])
    ctx = EngineContext(registry=registry, grid=HexGrid())
    planet = next(
        planet
        for planet in sorted(registry.planets)
        if registry.planets[planet].resources == 1
        and registry.planets[planet].influence == 0
        and registry.planets[planet].faction_homeworld is None
    )
    before = GameState(
        players={"p1": PlayerState(player_id="p1", faction="sol", tactical_cc=2)}
    )
    taken = before.clone()
    taken.players["p1"].controlled_planets.append(planet)
    token_spent = before.clone()
    token_spent.players["p1"].tactical_cc -= 1

    planet_gain = value(taken, ctx, "p1", weights) - value(before, ctx, "p1", weights)
    token_cost = value(before, ctx, "p1", weights) - value(token_spent, ctx, "p1", weights)
    assert planet_gain == pytest.approx(2 * weights["planets"])
    assert planet_gain > token_cost


def _home_state() -> tuple[GameState, EngineContext]:
    """p1's home system 301 (Jord) beside empty 201, for the home-threat term."""
    grid = HexGrid()
    grid.place_system("301", "1")
    grid.place_system("201", "64")
    grid.build_edges()
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1", faction="sol", home_position="301",
                controlled_planets=["jord"],
            ),
            "p2": PlayerState(player_id="p2", faction="hacan"),
        },
        systems={
            "301": SystemState(
                position="301", system_id="1", planet_owners={"jord": "p1"}
            ),
            "201": SystemState(position="201", system_id="64"),
        },
    )
    return state, EngineContext(registry=StaticDataRegistry(), grid=grid)


def _config_weights(ctx: EngineContext) -> dict[str, float]:
    return weights_from(ctx.registry.engine_config.bot.algorithm_params["greedy"])


def test_home_threat_is_a_bounded_share_of_the_homes_worth() -> None:
    """Jord is worth 6: undefended is the full -6, ship-defended at most a quarter
    (-1.5), ground-only three quarters (-4.5), matched defence nothing."""
    state, ctx = _home_state()
    weights = _config_weights(ctx)
    state.systems["201"].space_units["p2"] = {"dreadnought": 3}
    assert home_threat_value(state, ctx, "p1", weights) == -6.0  # nothing at home

    state.systems["301"].space_units["p1"] = {"carrier": 1}
    assert home_threat_value(state, ctx, "p1", weights) == -1.5  # ships present: cap 1/4 of 6

    state.systems["301"].space_units["p1"] = {}
    state.systems["301"].planet_units["jord"] = {"p1": {"infantry": 1}}
    assert home_threat_value(state, ctx, "p1", weights) == -4.5  # ground only: cap 3/4 of 6

    state.systems["301"].planet_units["jord"] = {"p1": {"spacedock": 1}}
    assert home_threat_value(state, ctx, "p1", weights) == -6.0  # a dock is not a defence

    state.systems["301"].space_units["p1"] = {"dreadnought": 3}
    state.systems["301"].planet_units["jord"] = {}
    assert home_threat_value(state, ctx, "p1", weights) == 0.0  # defence matches the fleet

    state.systems["301"].space_units["p1"] = {}
    state.systems["201"].space_units = {NEUTRAL_PLAYER_ID: {"dreadnought": 3}}
    assert home_threat_value(state, ctx, "p1", weights) == 0.0  # neutrals are nobody's fleet


def test_structures_have_no_printed_cost(registry: StaticDataRegistry) -> None:
    """Why a dock or a PDS is no defence in ``home_threat`` without any filter: 0 cost."""
    structures = [u for u in registry.units.values() if u.base_type in {"spacedock", "pds"}]

    assert structures
    assert not [u for u in structures if u.cost]


def test_the_home_share_caps_come_from_the_weights_of_a_direct_caller() -> None:
    """``weights_from`` carries the caps to every caller of ``evaluate``; settings without them
    (an older configuration) leave the share uncapped: (12 - 3) / 12 of the worth 6."""
    state, ctx = _home_state()
    state.systems["201"].space_units["p2"] = {"dreadnought": 3}
    state.systems["301"].space_units["p1"] = {"carrier": 1}
    only_threat = {"home_threat": 1.0}

    capped = weights_from({**only_threat, "home_defended_share_cap": 0.5})

    assert evaluate(state, ctx, "p1", capped) == -3.0
    assert evaluate(state, ctx, "p1", weights_from(only_threat)) == -4.5
    assert evaluate(state, ctx, "p1", only_threat) == -4.5


def test_home_threat_counts_an_enemy_in_the_home_and_stops_at_a_lost_home() -> None:
    """An enemy fleet already inside the home system threatens it like a neighbour;
    once the home planet itself is lost the term is 0 (nothing left to defend)."""
    state, ctx = _home_state()
    weights = _config_weights(ctx)
    state.systems["301"].space_units["p1"] = {"carrier": 1}
    state.systems["301"].space_units["p2"] = {"dreadnought": 3}
    assert home_threat_value(state, ctx, "p1", weights) == -1.5

    lost = state.clone()
    lost.systems["301"].planet_owners["jord"] = "p2"
    lost.players["p1"].controlled_planets = []
    assert home_threat_value(lost, ctx, "p1", weights) == 0.0


def _fight_state(*, second_system: bool = False) -> tuple[GameState, EngineContext]:
    """One cruiser against three dreadnoughts in system 101 (and optionally a
    second fight in 102)."""
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.place_system("102", "2")
    grid.build_edges()
    systems = {
        "101": SystemState(
            position="101", system_id="1",
            space_units={"p1": {"cruiser": 1}, "p2": {"dreadnought": 3}},
        )
    }
    if second_system:
        systems["102"] = SystemState(
            position="102", system_id="2",
            space_units={"p1": {"cruiser": 1}, "p2": {"dreadnought": 1}},
        )
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", faction="sol"),
            "p2": PlayerState(player_id="p2", faction="hacan"),
        },
        systems=systems,
    )
    return state, EngineContext(registry=StaticDataRegistry(), grid=grid)


def test_open_combat_losses_price_the_likely_loser() -> None:
    """A cruiser against three dreadnoughts: p1 loses the cruiser with ~certainty."""
    state, ctx = _fight_state()
    weights = weights_from(ctx.registry.engine_config.bot.algorithm_params["greedy"])

    losses = open_combat_losses(state, ctx, weights)

    assert losses["p1"] == pytest.approx(1.0 * 2 * weights["fleet"], abs=0.15)
    assert losses.get("p2", 0.0) < 0.1


def test_open_combat_losses_skip_a_retreating_side_only_in_its_combat() -> None:
    """Announcing a retreat exempts the space zone of that combat only; the same
    player's identical fight in another system is still priced."""
    state, ctx = _fight_state(second_system=True)
    weights = weights_from(ctx.registry.engine_config.bot.algorithm_params["greedy"])
    plain = open_combat_losses(state, ctx, weights)
    state.active_combat = ActiveCombat(
        kind="space", position="101", attacker="p1", defender="p2", retreating=["p1"]
    )

    losses = open_combat_losses(state, ctx, weights)

    assert losses["p1"] < plain["p1"]  # the 101 fight dropped out
    assert losses["p1"] > 0.0  # the 102 fight is still priced


def test_open_combat_losses_ignore_coexistence_but_price_an_invasion() -> None:
    """Ground units sharing a planet are not a fight; inside an open invasion the
    same units are priced (``core/coexistence.py`` decides, not mere presence)."""
    state, ctx = _fight_state()
    weights = weights_from(ctx.registry.engine_config.bot.algorithm_params["greedy"])
    state.systems["101"].space_units = {}
    state.systems["101"].planet_owners = {"jord": "p1"}
    state.systems["101"].planet_units = {
        "jord": {"p1": {"infantry": 2}, "p2": {"infantry": 2}}
    }

    assert open_combat_losses(state, ctx, weights) == {}

    state.invasion = InvasionState(position="101", attacker="p2")
    losses = open_combat_losses(state, ctx, weights)
    assert losses["p1"] > 0.0
    assert losses["p2"] > 0.0


def test_open_combat_losses_price_declared_fights_only_for_the_invader() -> None:
    """A declared ground combat against a coexisting player is priced; a second
    planet whose two sides are not the invader is not (the invasion is elsewhere)."""
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", faction="sol"),
            "p2": PlayerState(player_id="p2", faction="hacan"),
            "p3": PlayerState(player_id="p3", faction="arborec"),
        },
        systems={
            "101": SystemState(
                position="101",
                system_id="1",
                planet_owners={"jord": "p1", "arretze": "p1"},
                planet_units={
                    "jord": {"p1": {"infantry": 2}, "p2": {"infantry": 2}},
                    "arretze": {"p1": {"infantry": 2}, "p3": {"infantry": 2}},
                },
                coexisting={"jord": ["p1"]},
            )
        },
    )
    ctx = EngineContext(registry=StaticDataRegistry(), grid=grid)
    weights = weights_from(ctx.registry.engine_config.bot.algorithm_params["greedy"])
    state.invasion = InvasionState(position="101", attacker="p2")

    losses = open_combat_losses(state, ctx, weights)
    assert losses == {}  # p1 coexists by choice and was not declared against

    state.invasion.declared = {"jord": ["p1"]}
    losses = open_combat_losses(state, ctx, weights)
    assert losses["p1"] > 0.0  # the declared fight on jord is priced
    assert losses["p2"] > 0.0
    assert "p3" not in losses  # arretze's pair is not the invader's fight


def test_forging_a_relic_scores_positive_with_shipped_weights() -> None:
    """Three fragments -> one relic gains relics - 3 * relic_fragments, at least +5 shipped.

    A fresh registry (not the shared session fixture): another test in the same
    worker may have created a PAX registry, whose hooks rebind the global registry
    ``core`` reads and would change what this forge grants.
    """
    registry = StaticDataRegistry()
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
    # The relic/fragment terms move exactly as expected; other terms (a spendable
    # pseudo-planet in the planets term) may add on top, never below.
    assert relics_value(after_state, ctx, "p1") - relics_value(state, ctx, "p1") == 1.0
    assert (
        relic_fragments_value(after_state, ctx, "p1")
        - relic_fragments_value(state, ctx, "p1")
        == -3.0
    )
    assert after - before >= expected
    assert expected >= 5.0
