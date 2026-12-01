"""Space stations are not planets - ``R_space_stations`` notes 9-14 (plus the rulings that
depend on them: ``R_agenda_phase`` 10.2 and ``R_elimination`` notes/1).

One shared predicate, ``planet_stats.is_space_station``, covers BOTH data shapes: the Prophecy of
Kings station (``planet_type == 'SPACESTATION'``) and the Thunder's Edge stations
(``planet_type`` None, ``planet_types == ['SPACESTATION']``). These tests pin it where the
engine must NOT treat a station as a planet: the elected planet of an agenda, attachments,
structures, objective planet counts, frontier tokens (a station is not a planet) and elimination.
Readied/exhausted stations and their votes live in ``test_rulings_exhaust_ready.py`` /
``test_rulings_agenda_phase.py``.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import (
    agenda_phase,
    elimination,
    exploration,
    game_setup,
    objective_progress,
    rules_hooks,
)
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards import common as structure_card
from tests.rulings import ruling

STATION = "oluzstation"  # Thunder's Edge station: planet_type None, planet_types ['SPACESTATION']
POK_STATION = "loststation"  # Prophecy of Kings station: planet_type 'SPACESTATION'
PLANET = "jord"  # any real (non-station) planet
STATION_TILE = "111"  # Tarana / Oluz Station - a tile with a planet AND a station
WATCHTOWER_TILE = "117"  # The Watchtower - a station-only tile (R_space_stations notes/14)
HOME = "000"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    yield


def _state(*, stations: tuple[str, ...] = (), planets: tuple[str, ...] = ()) -> GameState:
    """p1 controls exactly ``planets`` + ``stations`` in system '101'; its home system is empty."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        speaker_id="p1",
        players={
            "p1": PlayerState(
                player_id="p1",
                color="red",
                home_position=HOME,
                controlled_planets=[*planets, *stations],
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            HOME: SystemState(position=HOME, system_id="01"),
            "101": SystemState(
                position="101",
                system_id=STATION_TILE,
                planet_owners=dict.fromkeys((*planets, *stations), "p1"),
            ),
        },
    )


# ================================================================ Elect Planet (agenda outcomes)


@ruling("R_space_stations/notes/9", "R_agenda_phase/rules-reference/10.2")
def test_a_space_station_can_never_be_elected(registry: StaticDataRegistry) -> None:
    """Its influence votes, but a station is not a planet: no Elect Planet outcome offers it."""
    state = _state(stations=(STATION,), planets=(PLANET,))
    for kind in ("planet", "planet_non_home", "planet_non_home_not_mecatol"):
        outcomes = agenda_phase.candidate_outcomes(state, registry, kind)
        assert STATION not in outcomes
        assert PLANET in outcomes  # real planets are still electable
    # The station is still a controlled planet CARD for voting (notes/9 first sentence).
    assert STATION in state.players["p1"].controlled_planets


# ================================================================ Attachments (notes/10)


@ruling("R_space_stations/notes/10")
def test_a_space_station_accepts_no_attachment() -> None:
    """Nano-Forge / Terraform / exploration attachments never land on a station."""
    state = _state(stations=(STATION, POK_STATION), planets=(PLANET,))
    for station in (STATION, POK_STATION):  # both data shapes are rejected
        with pytest.raises(ValueError, match="space station"):
            exploration.attach_to_planet(state, station, "nanoforge")
    assert not state.planet_attachments  # nothing was attached
    exploration.attach_to_planet(state, PLANET, "nanoforge")
    assert state.planet_attachments[PLANET] == ["nanoforge"]


# ================================================================ Structures (notes/12)


@ruling("R_space_stations/notes/12")
def test_a_space_station_accepts_no_structure(registry: StaticDataRegistry) -> None:
    state = _state(stations=(STATION,), planets=(PLANET,))
    problem = structure_card.structure_problem(state, "p1", STATION, "pds")
    assert problem is not None and "space station" in problem
    with pytest.raises(ValueError, match="space station"):
        structure_card.place_structure(state, "p1", STATION, "pds")
    assert not state.systems["101"].planet_units.get(STATION)
    # The offer lists no structure for the station, only for the real planet.
    placeable = structure_card.placeable_structures(state, "p1")
    assert STATION not in placeable
    assert "pds" in placeable[PLANET]


# ================================================================ Objectives (notes/13)


@ruling("R_space_stations/notes/13")
def test_a_space_station_does_not_count_as_a_planet_for_objectives(
    registry: StaticDataRegistry,
) -> None:
    state = _state(stations=(STATION,), planets=(PLANET,))
    # The PoK station has no system tile; it can only sit on an off-board planet card (God-Mode).
    state.offboard_planets[POK_STATION] = "p1"
    view = objective_progress.View(state, registry, HexGrid(), "p1")
    for station in (STATION, POK_STATION):
        assert station not in view.controlled and station not in view.owned
    assert PLANET in view.controlled and PLANET in view.owned
    # A player holding only stations counts as having no planets at all.
    only_stations = _state(stations=(STATION,))
    empty = objective_progress.View(only_stations, registry, HexGrid(), "p1")
    assert empty.controlled == [] and empty.owned == []


# ================================================================ Frontier tokens (notes/14)


@ruling("R_space_stations/notes/14")
def test_a_station_only_system_gets_a_frontier_token(
    registry: StaticDataRegistry,
) -> None:
    grid = HexGrid()
    grid.place_system("101", WATCHTOWER_TILE)
    grid.build_edges()
    state = game_setup.place_frontier_tokens(GameState(phase=Phase.ACTION), grid, registry)
    assert state.systems["101"].frontier_token is True  # The Watchtower has no planets
    # A tile with a real planet (Tarana) still gets no frontier token, station or not.
    mixed = HexGrid()
    mixed.place_system("102", STATION_TILE)
    mixed.build_edges()
    plain = game_setup.place_frontier_tokens(GameState(phase=Phase.ACTION), mixed, registry)
    assert not plain.systems.get("102") or not plain.systems["102"].frontier_token


# ================================================================ Elimination (elimination notes/1)


@ruling("R_elimination/notes/1", "R_space_stations/notes/11")
def test_controlling_only_a_space_station_does_not_prevent_elimination(
    registry: StaticDataRegistry,
) -> None:
    state = _state(stations=(STATION,))
    assert elimination.meets_conditions(state, registry, "p1") is True  # eliminated
    # Real planet control (recorded on the system AND on the player) still keeps the player in.
    with_planet = _state(stations=(STATION,), planets=(PLANET,))
    assert elimination.meets_conditions(with_planet, registry, "p1") is False
    players_only = _state(stations=(STATION,))
    players_only.systems["101"].planet_owners.pop(STATION)
    players_only.players["p1"].controlled_planets.append(PLANET)  # only the player list says so
    assert elimination.meets_conditions(players_only, registry, "p1") is False
