"""Technology, unit upgrades and units - rulings of ``R_technology``, ``R_technology_sc``,
``R_unit_upgrades`` and ``R_units`` (``docs/rules_tirules/``).

Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
statuses without a test live in ``tests/rulings_status.json``. Base engine tests are in
``tests/test_technology.py`` / ``tests/test_production.py`` - the helpers are reused here.
"""

from __future__ import annotations

import pytest

from src.core import (
    elimination,
    exhaust,
    movement,
    production,
    rules_hooks,
    strategic_action,
    technology,
)
from src.core.combat import resolve_unit_variant
from src.core.game_state import GameState, Phase, PlayerState, SystemState, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.hooks.factions import nekro
from src.core.objective_progress import View
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import (
    ASYNC_ID_BY_BASE_TYPE,
    PLACEMENT_BY_BASE_TYPE,
    UNIT_CAP_BY_ASYNC_ID,
    Placement,
    placement_of,
)
from src.core.unit_ops import UnitCause
from tests.rulings import ruling
from tests.test_movement import _line_grid, _state_with_destroyer_at
from tests.test_production import _grid as prod_grid
from tests.test_production import _state_with_dock_on_jord
from tests.test_technology import _first, _specialty_planet
from tests.test_technology import _state as research_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


# ============================================================== technology cards and ownership


@ruling("R_technology/rules-reference/1")
def test_a_gained_technology_is_owned_and_usable(registry: StaticDataRegistry) -> None:
    grid = _line_grid([("000", "18", {"ASTEROID_FIELD"}), ("101", "20", set())])
    state = _state_with_destroyer_at("101", "000")
    assert not movement.can_move(state, grid, registry, "101", "destroyer", "p1")[0]
    gained = technology.gain_technology(state, registry, "p1", "amd")
    assert "amd" in gained.players["p1"].technologies
    assert technology.owned_cards(gained, "p1") == ["amd"]
    # The card's ability works at once: Antimass Deflectors allows entering the asteroid field.
    assert movement.can_move(gained, grid, registry, "101", "destroyer", "p1")[0]


@ruling("R_technology/rules-reference/2", "R_technology/rules-reference/4")
def test_unowned_technologies_stay_in_the_deck_and_are_visible(
    registry: StaticDataRegistry,
) -> None:
    state = research_state(registry, [], [])
    pool = technology.tech_pool(state, registry, "p1")
    assert "gd" in pool and "gd" not in state.players["p1"].technologies
    # The whole deck can be looked through at any time - no research window is open.
    assert state.pending_window is None
    rows = {row["id"]: row for row in technology.tree_view(state, registry, "p1")}
    assert len(rows) == len(pool) and rows["gd"]["status"] in ("locked", "available")


@ruling(
    "R_technology/rules-reference/3",
    "R_technology/rules-reference/9",
    "R_technology/rules-reference/9.1",
)
def test_research_gains_the_card_from_the_deck(registry: StaticDataRegistry) -> None:
    state = research_state(registry, [], [])
    tier0 = _first(registry, "WARFARE", 0)
    done = technology.research(state, registry, "p1", tier0)
    assert done.players["p1"].technologies == [tier0]  # from the deck into the play area
    assert state.players["p1"].technologies == []  # the input state is not mutated
    # A unit upgrade goes onto the faction sheet: every unit of that type is the upgraded one.
    warfare = [
        tech.id
        for tech in technology.generic_pool(registry).values()
        if technology.tech_color(tech) == "WARFARE"
    ]
    armed = research_state(registry, warfare[:2], [])
    upgraded = technology.research(armed, registry, "p1", "dd2")
    destroyer = resolve_unit_variant(
        registry, "sol", upgraded.players["p1"].technologies, "destroyer"
    )
    assert destroyer is not None and destroyer.id == "destroyer2"


@ruling("R_technology/rules-reference/5", "R_technology/notes/2")
def test_gaining_a_technology_ignores_prerequisites(registry: StaticDataRegistry) -> None:
    state = research_state(registry, [], [])
    card = registry.technologies["dd2"]
    assert technology.missing_prerequisites(state, registry, "p1", card).total() == 2
    gained = technology.gain_technology(state, registry, "p1", "dd2")
    assert "dd2" in gained.players["p1"].technologies


@ruling(
    "R_technology/rules-reference/6",
    "R_technology/rules-reference/6.1",
    "R_unit_upgrades/rules-reference/1",
    "R_unit_upgrades/rules-reference/2",
    "R_unit_upgrades/rules-reference/3",
    "R_unit_upgrades/rules-reference/4",
)
def test_a_unit_upgrade_covers_the_unit_on_the_faction_sheet(
    registry: StaticDataRegistry,
) -> None:
    upgrade = registry.technologies["cr2"]
    base = resolve_unit_variant(registry, None, [], "cruiser")
    upgraded = resolve_unit_variant(registry, None, ["cr2"], "cruiser")
    assert base is not None and upgraded is not None
    assert upgrade.name == "Cruiser II" and base.name == "Cruiser I"  # same name, higher numeral
    assert technology.upgraded_base_type(upgrade) == "cruiser"
    assert upgraded.id != base.id and upgraded.base_type == "cruiser"
    # The white arrows: the sheet's attributes are replaced by the printed ones.
    # a lower combat number hits more often; the movement value goes up
    assert (upgraded.combat_hits_on or 0) < (base.combat_hits_on or 0)
    assert (upgraded.move_value or 0) > (base.move_value or 0)
    # Every generic upgrade line shares its unit's name (War Sun has no numeral on the sheet).
    for tech in technology.generic_pool(registry).values():
        if technology.UNIT_UPGRADE not in tech.types or tech.id == "ws":
            continue
        unit = resolve_unit_variant(
            registry, None, [], technology.upgraded_base_type(tech) or ""
        )
        assert unit is not None
        assert tech.name.rsplit(" ", 1)[0] == unit.name.rsplit(" ", 1)[0]


@ruling(
    "R_technology/rules-reference/7",
    "R_technology/rules-reference/7.1",
    "R_technology/rules-reference/7.2",
    "R_technology/rules-reference/7.3",
    "R_technology/rules-reference/11.2",
)
def test_technology_colours_and_prerequisites(registry: StaticDataRegistry) -> None:
    pool = technology.generic_pool(registry)
    coloured = [tech for tech in pool.values() if technology.UNIT_UPGRADE not in tech.types]
    assert {technology.tech_color(tech) for tech in coloured} == set(technology.COLORS)
    assert set(technology.COLORS) == {"BIOTIC", "CYBERNETIC", "PROPULSION", "WARFARE"}
    assert set(technology.PREREQ_COLOR.values()) == set(technology.COLORS)
    upgrades = [tech for tech in pool.values() if technology.UNIT_UPGRADE in tech.types]
    assert all(technology.tech_color(tech) is None for tech in upgrades)
    # A unit upgrade has no colour and satisfies no prerequisite.
    state = research_state(registry, ["cr2"], [])
    assert technology.owned_colors(state, registry, "p1")["PROPULSION"] == 0
    tier1 = _first(registry, "BIOTIC", 1)
    with pytest.raises(ValueError, match="missing 1× biotic"):
        technology.research(state, registry, "p1", tier1)
    # Any technology of the matching colour satisfies a prerequisite symbol.
    state.players["p1"].technologies = [_first(registry, "BIOTIC", 0), "cr2"]
    assert technology.missing_prerequisites(
        state, registry, "p1", registry.technologies[tier1]
    ).total() == 0


@ruling(
    "R_technology/rules-reference/8",
    "R_technology/rules-reference/8.1",
    "R_technology/rules-reference/11",
    "R_technology/rules-reference/11.1",
)
def test_each_prerequisite_symbol_needs_one_matching_technology(
    registry: StaticDataRegistry,
) -> None:
    card = registry.technologies["pds2"]
    assert card.requirements == "RY"  # the symbols printed on the lower-left of the card
    assert set(card.requirements or "") <= set(technology.PREREQ_COLOR)
    assert technology.prerequisites(card) == {"WARFARE": 1, "CYBERNETIC": 1}
    state = research_state(registry, [], [])
    assert technology.missing_prerequisites(state, registry, "p1", card) == {
        "WARFARE": 1,
        "CYBERNETIC": 1,
    }
    state.players["p1"].technologies = [_first(registry, "WARFARE", 0)]
    assert technology.missing_prerequisites(state, registry, "p1", card) == {"CYBERNETIC": 1}
    with pytest.raises(ValueError, match="Prerequisites not met"):
        technology.research(state, registry, "p1", "pds2")
    state.players["p1"].technologies = [
        _first(registry, "WARFARE", 0),
        _first(registry, "CYBERNETIC", 0),
    ]
    assert "pds2" in technology.research(state, registry, "p1", "pds2").players["p1"].technologies


@ruling("R_technology/rules-reference/11.3", "R_technology/rules-reference/13")
def test_prerequisites_can_be_ignored_by_a_technology_or_specialty(
    registry: StaticDataRegistry,
) -> None:
    # AI Development Algorithm ignores one prerequisite of a unit upgrade.
    state = research_state(registry, ["aida", "amd"], [])
    state.players["p1"].faction = "hacan"  # no faction Carrier II replacing the generic one
    card = registry.technologies["cv2"]
    assert technology.missing_prerequisites(state, registry, "p1", card) == {"PROPULSION": 1}
    done = technology.research(state, registry, "p1", "cv2", [technology.AIDA_SKIP])
    assert "cv2" in done.players["p1"].technologies
    assert "aida" in done.players["p1"].exhausted_technologies
    # An already exhausted planet cannot ignore a prerequisite.
    green = _specialty_planet(registry, "BIOTIC")
    spent = research_state(registry, [], [green])
    spent.players["p1"].exhausted_planets = [green]
    assert technology.specialty_planets(spent, registry, "p1") == {}
    with pytest.raises(ValueError, match="not a ready planet"):
        technology.plan_research(spent, registry, "p1", _first(registry, "BIOTIC", 1), [green])


@ruling("R_technology/rules-reference/10", "R_technology/notes/3", "R_unit_upgrades/notes/1")
def test_faction_technologies_and_replaced_generic_upgrades(
    registry: StaticDataRegistry,
) -> None:
    state = research_state(registry, [], [])
    assert state.players["p1"].faction == "sol"
    pool = technology.tech_pool(state, registry, "p1")
    assert "so2" in pool  # own faction technology
    assert "lw2" not in pool  # another faction's technology
    assert "inf2" not in pool  # generic upgrade replaced by the faction one (Spec Ops II)
    with pytest.raises(ValueError, match="not in your technology deck"):
        technology.plan_research(state, registry, "p1", "lw2", [])
    with pytest.raises(ValueError, match="not in your technology deck"):
        technology.gain_technology(state, registry, "p1", "inf2")


def _card_state() -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", strategy_cards=[7], trade_goods=10
            ),
            "p2": PlayerState(player_id="p2", color="green", faction="hacan", trade_goods=10),
            "p3": PlayerState(player_id="p3", color="blue", faction="xxcha", trade_goods=10),
        },
        rng_seed=1,
    )


@ruling(
    "R_technology/rules-reference/3.1",
    "R_technology/notes/5",
    "R_technology_sc/rules-reference/1",
    "R_technology_sc/rules-reference/2",
    "R_technology_sc/rules-reference/3",
)
def test_technology_card_primary_and_secondary(registry: StaticDataRegistry) -> None:
    tier0 = _first(registry, "BIOTIC", 0)
    tier1 = _first(registry, "BIOTIC", 1)
    state = strategic_action.play_strategy_card(_card_state(), registry, "p1", 7)
    assert state.pending_strategy is not None and state.pending_strategy.step == "research"
    first = strategic_action.submit_primary_step(state, registry, "p1", {"tech": tier0})
    assert first.players["p1"].technologies == [tier0]  # the first one is free
    # The first technology researched satisfies a prerequisite of the second one.
    second = strategic_action.submit_primary_step(
        first, registry, "p1", {"tech": tier1, "trade_goods": 6}
    )
    assert second.players["p1"].technologies == [tier0, tier1]
    assert second.players["p1"].trade_goods == 4  # six resources spent
    window = second.pending_window
    assert window is not None and window.queue == ["p2", "p3"]  # clockwise from the active player
    done = strategic_action.resolve_secondary(
        second,
        registry,
        "p2",
        execute=True,
        payload={"tech": _first(registry, "PROPULSION", 0), "trade_goods": 4},
    )
    assert done.players["p2"].strategic_cc == 1  # one command token from the strategy pool
    assert done.players["p2"].trade_goods == 6  # four resources spent


@ruling("R_technology/notes/4")
def test_an_exhausted_technology_still_satisfies_prerequisites(
    registry: StaticDataRegistry,
) -> None:
    tier0 = _first(registry, "BIOTIC", 0)
    tier1 = _first(registry, "BIOTIC", 1)
    state = research_state(registry, [tier0], [])
    state.players["p1"].exhausted_technologies = [tier0]
    assert technology.owned_colors(state, registry, "p1")["BIOTIC"] == 1
    assert technology.missing_prerequisites(
        state, registry, "p1", registry.technologies[tier1]
    ).total() == 0


@ruling("R_technology/notes/6")
def test_a_returned_technology_is_gained_readied(registry: StaticDataRegistry) -> None:
    state = research_state(registry, ["nm"], [])
    exhaust.exhaust_technology(state, "p1", "nm")
    technology.return_technology(state, "p1", "nm")
    assert state.players["p1"].technologies == []
    assert state.players["p1"].exhausted_technologies == []
    regained = technology.research(state, registry, "p1", "nm")
    assert regained.players["p1"].technologies == ["nm"]
    assert regained.players["p1"].exhausted_technologies == []


# ================================================================== Valefar Assimilator (Nekro)


@ruling("R_technology/rules-reference/14", "R_units/notes/2", "R_unit_upgrades/rules-reference/5")
def test_basic_units_are_not_technologies(registry: StaticDataRegistry) -> None:
    assert "carrier" not in registry.technologies and "mech" not in registry.technologies
    muaat_warsun = next(
        unit
        for unit in registry.units.values()
        if unit.base_type == "warsun" and unit.faction == "muaat" and unit.required_tech_id is None
    )
    assert muaat_warsun.id not in registry.technologies  # the printed unit is not a technology
    variant = resolve_unit_variant(registry, "muaat", [], "warsun")
    assert variant is not None and variant.id == muaat_warsun.id
    assert variant.base_type == "warsun"  # ... but it counts as a war sun
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="nekro", technologies=["vax", "vay"]
            ),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="sol", technologies=["ac2", "nm"]
            ),
        }
    )
    # Valefar Assimilator can only copy a faction technology - never a base unit, mech or generic.
    assert set(nekro.assimilable_techs(state, registry, "p1", ["p2"])) == {"ac2"}


@ruling("R_technology/rules-reference/15")
def test_an_eliminated_players_assimilated_technology_stays_in_play(
    registry: StaticDataRegistry,
) -> None:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p2",
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="nekro", technologies=["vax"]),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="sol", technologies=["ac2"],
                home_position="000",
            ),
        },
        systems={"000": SystemState(position="000", system_id="18")},
    )
    technology.assimilate(state, "p1", "vax", "ac2")
    elimination.eliminate(state, registry, "p2")
    assert "p2" not in state.players
    assert "ac2" in state.players["p1"].technologies  # not removed from the game
    carrier = resolve_unit_variant(registry, "nekro", state.players["p1"].technologies, "carrier")
    assert carrier is not None and carrier.id == "sol_carrier2"


def _nekro_saar_state(planets: dict[str, str]) -> GameState:
    return GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="nekro", technologies=["vax"]),
            "p2": PlayerState(player_id="p2", color="blue", faction="saar", technologies=["ffac2"]),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                space_units={"p1": {"spacedock": 1}},
                planet_owners=dict(planets),
            )
        },
    )


@ruling("R_technology/rules-reference/16")
def test_losing_the_floating_factory_token_lands_the_docks(
    registry: StaticDataRegistry,
) -> None:
    landed = _nekro_saar_state({"jord": "p1"})
    technology.assimilate(landed, "p1", "vax", "ffac2")
    technology.release_assimilated(landed, "p1", "vax")
    assert landed.systems["000"].space_units == {}
    assert landed.systems["000"].planet_units["jord"]["p1"] == {"spacedock": 1}
    # No eligible planet: the dock returns to the reinforcements.
    returned = _nekro_saar_state({})
    technology.assimilate(returned, "p1", "vax", "ffac2")
    technology.release_assimilated(returned, "p1", "vax")
    assert returned.systems["000"].space_units == {}
    assert returned.systems["000"].planet_units == {}
    assert production.reinforcements_left(returned, "p1", "spacedock") == 3


@ruling("R_technology/rules-reference/17")
def test_losing_the_war_sun_token_returns_the_war_suns(
    registry: StaticDataRegistry,
) -> None:
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="nekro", technologies=["vax"]),
            "p2": PlayerState(player_id="p2", color="blue", faction="muaat", technologies=["pws2"]),
        },
        systems={
            "000": SystemState(position="000", system_id="18", space_units={"p1": {"warsun": 1}})
        },
    )
    technology.assimilate(state, "p1", "vax", "pws2")
    technology.release_assimilated(state, "p1", "vax")
    assert state.systems["000"].space_units.get("p1", {}).get("warsun", 0) == 0
    # With the standard War Sun upgrade the war suns stay on the board.
    state.players["p1"].technologies.append("ws")
    technology.assimilate(state, "p1", "vax", "pws2")
    state.systems["000"].space_units = {"p1": {"warsun": 1}}
    technology.release_assimilated(state, "p1", "vax")
    assert state.systems["000"].space_units["p1"]["warsun"] == 1


@ruling("R_technology/rules-reference/18", "R_unit_upgrades/rules-reference/1.1")
def test_nekro_reuses_its_token_for_the_same_unit_type(registry: StaticDataRegistry) -> None:
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="nekro", technologies=["vax", "vay"]
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol", technologies=["so2"]),
            "p3": PlayerState(
                player_id="p3", color="green", faction="mahact", technologies=["cl2"]
            ),
        }
    )
    technology.assimilate(state, "p1", "vax", "so2")
    assert nekro._same_type_token(state, registry, "p1", "cl2") == "vax"  # noqa: SLF001
    technology.assimilate(state, "p1", "vax", "cl2")
    assert state.players["p1"].assimilated == {"vax": "cl2"}
    assert "so2" not in state.players["p1"].technologies  # the previous upgrade is removed
    infantry = resolve_unit_variant(registry, "nekro", state.players["p1"].technologies, "infantry")
    # The same unit type, even though the names do not match.
    assert infantry is not None and infantry.id == "mahact_infantry2"


@ruling("R_technology/rules-reference/19")
def test_a_copied_technology_counts_for_objectives(registry: StaticDataRegistry) -> None:
    state = GameState(
        phase=Phase.STATUS,
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="nekro", technologies=["vax"]),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="sardakk", technologies=["vpw"]
            ),
        },
    )
    technology.assimilate(state, "p1", "vax", "vpw")
    view = View(state, registry, HexGrid(), "p1")
    assert view.tech_types("vpw") == ["WARFARE"]  # the copied card's type
    assert view.color_counts()["WARFARE"] == 1  # ... and its colour


# ========================================================================================= units


@ruling("R_units/rules-reference/1")
def test_there_are_three_types_of_units(registry: StaticDataRegistry) -> None:
    ships = {"fighter", "destroyer", "cruiser", "carrier", "dreadnought", "flagship", "warsun",
             "tyrantslament"}
    ground = {"infantry", "mech"}
    structures = {"pds", "spacedock", "plenaryorbital"}
    assert {bt for bt in PLACEMENT_BY_BASE_TYPE if placement_of(bt) is Placement.SPACE} == ships
    assert {
        bt for bt in PLACEMENT_BY_BASE_TYPE if placement_of(bt) is Placement.PLANET
    } == ground | structures
    assert ships | ground | structures == set(PLACEMENT_BY_BASE_TYPE)


@ruling(
    "R_units/rules-reference/2",
    "R_units/rules-reference/2.1",
    "R_units/rules-reference/2.2",
    "R_units/rules-reference/2.3",
    "R_units/rules-reference/2.4",
    "R_units/rules-reference/2.5",
    "R_units/rules-reference/2.6",
    "R_units/rules-reference/2.7",
    "R_units/rules-reference/2.8",
    "R_units/rules-reference/2.9",
    "R_units/rules-reference/2.10",
    "R_units/rules-reference/2.11",
)
def test_the_plastic_component_limits(registry: StaticDataRegistry) -> None:
    state = GameState(players={"p1": PlayerState(player_id="p1", color="red")})
    caps = {
        "spacedock": 3,
        "pds": 6,
        "destroyer": 8,
        "cruiser": 8,
        "warsun": 2,
        "carrier": 4,
        "dreadnought": 5,
        "flagship": 1,
        "mech": 4,
    }
    for base_type, cap in caps.items():
        assert UNIT_CAP_BY_ASYNC_ID[ASYNC_ID_BY_BASE_TYPE[base_type]] == cap
        assert production.reinforcements_left(state, "p1", base_type) == cap
    # Fighters and infantry are tokens (see notes/1.1): their plastic count is only the supply.
    assert UNIT_CAP_BY_ASYNC_ID["gf"] == 12 and UNIT_CAP_BY_ASYNC_ID["ff"] == 10
    assert production.reinforcements_left(state, "p1", "infantry") is None
    assert production.reinforcements_left(state, "p1", "fighter") is None


@ruling("R_units/rules-reference/3")
def test_units_are_on_the_board_or_in_the_reinforcements(
    registry: StaticDataRegistry,
) -> None:
    state = GameState(players={"p1": PlayerState(player_id="p1", color="red")})
    state.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"cruiser": 2}}
    )
    assert production.deployed_count(state, "p1", "cruiser") == 2
    assert production.reinforcements_left(state, "p1", "cruiser") == 6  # 8 - 2 on the board


@ruling("R_units/notes/1", "R_units/notes/1.1")
def test_units_are_component_limited(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord(trade_goods=100)
    state.systems["000"].space_units["p1"] = {"flagship": 1}
    assert production.reinforcements_left(state, "p1", "flagship") == 0
    with pytest.raises(ValueError, match="Not enough flagship in reinforcements"):
        production.produce(
            state, prod_grid(), registry, "p1", [production.ProductionOrder("flagship", 1)]
        )
    # Fighters and infantry are semi-limited: a token from the supply instead of a plastic piece.
    assert production.reinforcements_left(state, "p1", "fighter") is None
    assert production.reinforcements_left(state, "p1", "infantry") is None


@ruling("R_units/notes/4")
def test_units_leave_the_board_only_through_a_game_effect(
    registry: StaticDataRegistry,
) -> None:
    from src.core import unit_ops

    state = GameState(players={"p1": PlayerState(player_id="p1", color="red")})
    state.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"cruiser": 2}}
    )
    # Removal is a game effect with its own cause (destroyed / removed / moved).
    unit_ops.remove_units(
        state, state.systems["000"], "space", "p1", "cruiser", 1, UnitCause.REMOVED
    )
    assert production.deployed_count(state, "p1", "cruiser") == 1
    # The one voluntary way back: fill empty reinforcements while producing (placed at once).
    board = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.PRODUCTION,
        players={"p1": PlayerState(player_id="p1", color="red", faction="sol", trade_goods=100)},
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1}}},
            ),
            "101": SystemState(
                position="101", system_id="20", planet_units={"x": {"p1": {"cruiser": 8}}}
            ),
        },
        rng_seed=1,
    )
    assert production.reinforcements_left(board, "p1", "cruiser") == 0
    with pytest.raises(ValueError, match="Not enough cruiser in reinforcements"):
        production.produce(
            board, prod_grid(), registry, "p1", [production.ProductionOrder("cruiser", 1)]
        )
    taken = production.produce(
        board,
        prod_grid(),
        registry,
        "p1",
        [production.ProductionOrder("cruiser", 1, sources=("101|x",))],
    )
    assert taken.systems["000"].space_units["p1"]["cruiser"] == 1
    assert taken.systems["101"].planet_units["x"]["p1"]["cruiser"] == 7
