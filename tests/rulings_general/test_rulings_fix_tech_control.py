"""Ruling gaps fixed in the tech/control stream.

Covers:

- ``R_technology/rules-reference/12.1`` + ``R_planets/rules-reference/4.1`` - one exhaustion of
  a planet with two technology specialties ignores both matching prerequisite symbols;
- ``R_pds/rules-reference/4`` + ``R_space_dock/rules-reference/4`` - a structure without its
  owner's ground forces on a planet holding another player's units is destroyed (control itself
  stays with the structure-only player - the tested Thunder's Edge 4.1/4.2 variant);
- ``R_expedition/notes/6.3`` - Thunder's Edge placement fallback: empty system, then a
  printed-wormhole system, then a supernova;
- ``R_status_phase/notes/1.2`` - "Wild, Wild Galaxy" lifts the home-system requirement for public
  objectives (active galactic event, ``GameState.galactic_event``).
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import pytest

from src.core import coexistence, control, expeditions, objectives, rules_hooks, technology
from src.core.components import ComponentCategory
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid, position_to_hex
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


def _players() -> dict[str, PlayerState]:
    return {
        "p1": PlayerState(player_id="p1", color="red", faction="sol"),
        "p2": PlayerState(player_id="p2", color="blue", faction="hacan"),
    }


# --------------------------------------------------------- two technology specialties (TE)


def _planet_with(registry: StaticDataRegistry, specs: tuple[str, ...]) -> str:
    """Planet whose printed technology specialties are exactly ``specs`` (data-driven)."""
    for planet in registry.planets.values():
        if tuple(s.upper() for s in (planet.tech_specialties or [])) == specs:
            return planet.id
    raise AssertionError(f"No planet with specialties {specs}")


def _tech_needing(state: GameState, registry: StaticDataRegistry, need: Counter[str]) -> str:
    """A researchable technology of the player's pool with exactly these prerequisites."""
    for tech in technology.tech_pool(state, registry, "p1").values():
        if technology.is_unresearchable(tech):
            continue
        if technology.prerequisites(tech) == need:
            return tech.id
    raise AssertionError(f"No researchable technology needing {dict(need)}")


def _research_state(registry: StaticDataRegistry, planets: list[str]) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        systems={
            "101": SystemState(
                position="101", system_id="26", planet_owners={p: "p1" for p in planets}
            )
        },
        players=_players(),
    )


def _research_window(state: GameState, registry: StaticDataRegistry) -> dict[str, Any]:
    from src.core.strategy_cards.technology import research_view

    return research_view(state, registry, "p1", 0)


@ruling("R_technology/rules-reference/12.1", "R_planets/rules-reference/4.1")
def test_one_exhaustion_covers_both_specialties(registry: StaticDataRegistry) -> None:
    planet = _planet_with(registry, ("WARFARE", "CYBERNETIC"))  # Olergodt in the data
    state = _research_state(registry, [planet])
    tech_id = _tech_needing(state, registry, Counter({"WARFARE": 1, "CYBERNETIC": 1}))
    done = technology.research(state, registry, "p1", tech_id, [planet])
    assert tech_id in done.players["p1"].technologies
    assert done.players["p1"].exhausted_planets == [planet]
    # The window tells the UI one colour option per specialty (two symbols from one planet).
    window = _research_window(state, registry)
    assert len(window["specialty_options"][planet]) == 2


@ruling("R_technology/rules-reference/12.1", "R_planets/rules-reference/4.1")
def test_both_specialties_of_one_colour_cover_two_symbols(registry: StaticDataRegistry) -> None:
    planet = _planet_with(registry, ("CYBERNETIC", "CYBERNETIC"))  # Tiamat in the data
    state = _research_state(registry, [planet])
    tech_id = _tech_needing(state, registry, Counter({"CYBERNETIC": 2}))
    done = technology.research(state, registry, "p1", tech_id, [planet])
    assert tech_id in done.players["p1"].technologies


@ruling("R_technology/rules-reference/12.1", "R_planets/rules-reference/4.1")
def test_a_single_specialty_covers_one_symbol_only(registry: StaticDataRegistry) -> None:
    planet = _planet_with(registry, ("CYBERNETIC",))
    state = _research_state(registry, [planet])
    tech_id = _tech_needing(state, registry, Counter({"CYBERNETIC": 2}))
    with pytest.raises(ValueError, match="Prerequisites not met"):
        technology.research(state, registry, "p1", tech_id, [planet])
    # The engine also reports the technology as locked in the UI tree (not skippable).
    rows = {row["id"]: row for row in technology.tree_view(state, registry, "p1")}
    assert rows[tech_id]["status"] == "locked"


# -------------------------------------------------- exposed structures (R_pds / R_space_dock)


def _planet_state(
    units: dict[str, dict[str, int]], owner: str = "p1"
) -> GameState:
    return GameState(
        players=_players(),
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": owner},
                planet_units={"jord": units},
            )
        },
    )


@ruling("R_pds/rules-reference/4")
def test_pds_without_ground_forces_is_destroyed() -> None:
    state = _planet_state({"p2": {"pds": 1}, "p1": {"infantry": 1}}, owner="p2")
    heir = control.settle_planet(state, "000", "jord")
    # Thunder's Edge 4.1: the PDS-only player still keeps control of the planet.
    assert heir is None
    assert state.systems["000"].planet_owners["jord"] == "p2"
    assert state.systems["000"].planet_units["jord"].get("p2", {}) == {}


@ruling("R_space_dock/rules-reference/4")
def test_space_dock_without_ground_forces_is_destroyed() -> None:
    state = _planet_state({"p1": {"spacedock": 1}, "p2": {"infantry": 2}})
    assert control.settle_planet(state, "000", "jord") is None
    # Thunder's Edge 4.2: the structure-only player keeps control.
    assert state.systems["000"].planet_owners["jord"] == "p1"
    assert state.systems["000"].planet_units["jord"].get("p1", {}) == {}


@ruling("R_pds/rules-reference/4", "R_space_dock/rules-reference/4")
def test_structures_survive_own_ground_forces_and_neutral_units() -> None:
    own = _planet_state({"p1": {"pds": 1, "spacedock": 1, "infantry": 1}, "p2": {"infantry": 1}})
    assert coexistence.destroy_exposed_structures(own, "000", "jord") == {}
    neutral = _planet_state(
        {"p1": {"pds": 1}, NEUTRAL_PLAYER_ID: {"infantry": 2}}
    )
    assert coexistence.destroy_exposed_structures(neutral, "000", "jord") == {}


@ruling("R_pds/rules-reference/4")
def test_only_the_exposed_players_structure_is_destroyed() -> None:
    state = _planet_state(
        {"p1": {"pds": 1, "infantry": 1}, "p2": {"pds": 1, "spacedock": 1}}
    )
    destroyed = coexistence.destroy_exposed_structures(state, "000", "jord")
    assert destroyed == {"p2": {"pds": 1, "spacedock": 1}}
    assert state.systems["000"].planet_units["jord"]["p1"] == {"pds": 1, "infantry": 1}


# --------------------------------------------------------------- Thunder's Edge placement fallback


def _grid(registry: StaticDataRegistry, tiles: list[tuple[str, str]]) -> HexGrid:
    grid = HexGrid()
    for position, system_id in tiles:
        definition = registry.systems[system_id]
        grid.place_system(
            position,
            system_id,
            wormholes=list(definition.wormholes),
            anomalies=set(definition.anomalies),
            hex_override=position_to_hex(position),
        )
    grid.build_edges()
    return grid


def _grid_state(grid: HexGrid) -> GameState:
    return GameState(
        players=_players(),
        systems={
            position: SystemState(position=position, system_id=grid.system_id_at(position))
            for position in grid.positions
        },
    )


def _system_with(registry: StaticDataRegistry, kind: str) -> str:
    """A planet-less system tile of the data for a placement tier: empty / wormhole / supernova."""
    for system in sorted(registry.systems.values(), key=lambda s: s.id):
        if not system.id.isdigit() or system.planets or system.anomalies:
            continue
        if "hyperlane" in (system.name or "").lower():
            continue
        if kind == "empty" and not system.wormholes:
            return system.id
        if kind == "wormhole" and system.wormholes:
            return system.id
    if kind == "supernova":
        for system in sorted(registry.systems.values(), key=lambda s: s.id):
            if not system.id.isdigit() or system.planets or system.wormholes:
                continue
            if "SUPERNOVA" in system.anomalies:
                return system.id
    raise AssertionError(f"No {kind} system in the data")


@ruling("R_expedition/notes/6.3")
def test_empty_system_wins_over_wormhole_and_supernova(registry: StaticDataRegistry) -> None:
    grid = _grid(registry, [
        ("000", _system_with(registry, "empty")),
        ("101", _system_with(registry, "wormhole")),
        ("102", _system_with(registry, "supernova")),
    ])
    assert expeditions.thunders_edge_targets(_grid_state(grid), registry, grid) == ["000"]


@ruling("R_expedition/notes/6.3")
def test_wormhole_system_is_the_first_fallback(registry: StaticDataRegistry) -> None:
    planet_system = next(
        system.id for system in sorted(registry.systems.values(), key=lambda s: s.id)
        if system.id.isdigit() and system.planets and not system.wormholes and not system.anomalies
        and "hyperlane" not in (system.name or "").lower()
    )
    grid = _grid(
        registry,
        [
            ("000", planet_system),
            ("101", _system_with(registry, "wormhole")),
            ("102", _system_with(registry, "supernova")),
        ],
    )
    assert expeditions.thunders_edge_targets(_grid_state(grid), registry, grid) == ["101"]


@ruling("R_expedition/notes/6.3")
def test_supernova_is_the_last_fallback(registry: StaticDataRegistry) -> None:
    planet_system = next(
        system.id for system in sorted(registry.systems.values(), key=lambda s: s.id)
        if system.id.isdigit() and system.planets and not system.wormholes and not system.anomalies
        and "hyperlane" not in (system.name or "").lower()
    )
    grid = _grid(
        registry,
        [("000", planet_system), ("102", _system_with(registry, "supernova"))],
    )
    assert expeditions.thunders_edge_targets(_grid_state(grid), registry, grid) == ["102"]


# ------------------------------------------------- active galactic event (status phase)


def _home_state(event: str | None) -> GameState:
    """Sol player controlling none of their home planets."""
    return GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="hacan"),
        },
        systems={"101": SystemState(position="101", system_id="26")},
        galactic_event=event,
    )


@ruling("R_status_phase/notes/1.2", "C_events/wild-wild-galaxy/1")
def test_wild_wild_galaxy_lifts_the_home_system_requirement(
    registry: StaticDataRegistry,
) -> None:
    assert objectives.controls_home_planets(_home_state(None), registry, "p1") is False
    for player_id in ("p1", "p2"):  # the event applies to every player at the table
        assert objectives.controls_home_planets(
            _home_state("wild_wild_galaxy"), registry, player_id
        ) is True


@ruling("C_events/wild-wild-galaxy/2")
def test_nova_seed_home_system_supernova_still_scores(registry: StaticDataRegistry) -> None:
    from src.core import tile_swap

    faction = registry.factions["sol"]
    home_planets = list(faction.home_planets)
    home_tile = next(
        system.id for system in registry.systems.values()
        if set(home_planets) <= set(system.planets)
    )
    state = _home_state(None)
    state.systems["100"] = SystemState(
        position="100",
        system_id=home_tile,
        planet_owners={planet: "p1" for planet in home_planets},
    )
    assert objectives.controls_home_planets(state, registry, "p1") is True
    tile_swap.replace_tile(state, registry, "100", "81")  # Nova Seed: a supernova home system
    assert objectives.controls_home_planets(state, registry, "p1") is False
    scored = state.clone()
    scored.galactic_event = "wild_wild_galaxy"
    assert objectives.controls_home_planets(scored, registry, "p1") is True


@ruling("R_status_phase/notes/1.2")
def test_another_event_keeps_the_home_system_requirement(
    registry: StaticDataRegistry,
) -> None:
    # Galactic Events are excluded from the game (assets/excluded_components.json, T-0260),
    # so the card is not in the catalog; the engine still enforces an event a host sets in
    # ``GameState.galactic_event`` - the requirement stays for a different event.
    assert (
        registry.catalog.get(ComponentCategory.GALACTIC_EVENT, "dangerous_wilds") is None
    )
    assert objectives.controls_home_planets(
        _home_state("dangerous_wilds"), registry, "p1"
    ) is False
