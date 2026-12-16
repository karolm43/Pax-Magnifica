"""The four PAX 1.1 structure public objectives (T-0650, P22/P23, U4/U5, R67 §67.8).

Each Black Spectrum replacement declares its own evaluator in
``objective_progress._PAX_OBJECTIVES``: the official condition never runs in a PAX game.
Card texts: ``assets/data/public_objectives/black_spectrum.json``.
"""

from __future__ import annotations

import pytest

from src.core import objective_progress
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.test_pax_ruling_coverage import pax_ruling

_COLORS = ("red", "blue", "green", "yellow")
# p1's system 102 is adjacent to 101 and 103; 101 and 103 are not adjacent to each other.
_P1 = "102"
_P2 = "103"
_P3 = "101"
_HOMES = {"p1": "000", "p2": "100", "p3": "200"}


def _system(
    position: str,
    *,
    units: dict[str, dict[str, int]] | None = None,
    planets: dict[str, str] | None = None,
) -> SystemState:
    return SystemState(
        position=position,
        system_id="19",
        space_units=dict(units or {}),
        planet_owners=dict(planets or {}),
    )


def _state(
    systems: list[SystemState],
    *,
    players: tuple[str, ...] = ("p1", "p2", "p3"),
    homes: dict[str, str] | None = None,
) -> GameState:
    player_map = {
        pid: PlayerState(player_id=pid, color=_COLORS[index])
        for index, pid in enumerate(players)
    }
    for pid, position in (homes or _HOMES).items():
        if pid in player_map:
            player_map[pid].home_position = position
    return GameState(
        phase=Phase.STATUS,
        active_player_id="p1",
        seating_order=list(players),
        players=player_map,
        systems={system.position: system for system in systems},
    )


def _structures(pid: str, count: int) -> dict[str, dict[str, int]]:
    return {pid: {"spacedock": count}}


def _progress(state: GameState, registry: StaticDataRegistry, objective_id: str) -> int:
    grid = grid_from_state(state, registry)
    value = objective_progress.progress(state, registry, grid, "p1", objective_id)
    assert value is not None
    return value


def _evaluate(
    state: GameState, registry: StaticDataRegistry, objective_id: str
) -> tuple[int | None, int, bool]:
    return objective_progress.evaluate(
        state, registry, grid_from_state(state, registry), "p1", objective_id
    )


# --- Build Defenses and Construct Massive Cities (P22/U4) -------------------------------------


def _neighbour_board(mine: int, p2: int, p3: int) -> GameState:
    return _state(
        [
            _system(_P1, units=_structures("p1", mine)),
            _system(_P2, units=_structures("p2", p2)),
            _system(_P3, units=_structures("p3", p3)),
        ]
    )


@pax_ruling("C_objectives/build-defenses/1", "C_objectives/build-defenses/2")
def test_build_defenses_met_almost_not_and_strict_neighbour_compare(
    pax_registry: StaticDataRegistry,
) -> None:
    met = _neighbour_board(2, 1, 1)
    assert _progress(met, pax_registry, "build_defenses") == 2
    assert _evaluate(met, pax_registry, "build_defenses") == (2, 2, True)

    # A tie with p3 is not a win: p1 beats p2 only (one of the two required neighbours).
    almost = _neighbour_board(2, 1, 2)
    assert _progress(almost, pax_registry, "build_defenses") == 1
    assert _evaluate(almost, pax_registry, "build_defenses") == (1, 2, False)

    not_met = _neighbour_board(1, 2, 2)
    assert _progress(not_met, pax_registry, "build_defenses") == 0
    assert _evaluate(not_met, pax_registry, "build_defenses") == (0, 2, False)


@pax_ruling("C_objectives/build-defenses/1")
def test_build_defenses_counts_outside_the_counted_players_own_home(
    pax_registry: StaticDataRegistry,
) -> None:
    """Structures in a player's own home system do not count for that player (P22)."""
    state = _neighbour_board(2, 1, 1)
    # Move p1's structures into p1's own home system: p1 then has 0 outside home.
    state.players["p1"].home_position = _P1
    state.systems[_P1] = _system(_P1, units=_structures("p1", 5))
    assert _progress(state, pax_registry, "build_defenses") == 0
    # A neighbour's own home excludes its structures too, but p2's home is 100, so 103 counts.
    state2 = _neighbour_board(2, 1, 1)
    state2.players["p2"].home_position = _P2
    state2.systems[_P2] = _system(_P2, units=_structures("p2", 10))
    # p1 has 2 outside home, p2 has 0 outside its own home, p3 has 1: p1 beats both.
    assert _progress(state2, pax_registry, "build_defenses") == 2


@pax_ruling("C_objectives/build-defenses/2")
def test_build_defenses_needs_two_neighbours(pax_registry: StaticDataRegistry) -> None:
    state = _state(
        [
            _system(_P1, units=_structures("p1", 3)),
            _system(_P2, units=_structures("p2", 1)),
        ],
        players=("p1", "p2"),
    )
    assert _evaluate(state, pax_registry, "build_defenses") == (1, 2, False)


@pax_ruling(
    "C_objectives/construct-massive-cities/1",
    "C_objectives/construct-massive-cities/2",
)
def test_construct_massive_cities_met_almost_not_and_two_weakest_neighbours(
    pax_registry: StaticDataRegistry,
) -> None:
    met = _neighbour_board(5, 2, 2)  # 5 > 2 + 2
    assert _progress(met, pax_registry, "massive_cities") == 1
    assert _evaluate(met, pax_registry, "massive_cities") == (1, 1, True)

    almost = _neighbour_board(4, 2, 2)  # equal to 2 + 2: not strictly more
    assert _progress(almost, pax_registry, "massive_cities") == 0
    assert _evaluate(almost, pax_registry, "massive_cities") == (0, 1, False)

    not_met = _neighbour_board(3, 2, 2)
    assert _progress(not_met, pax_registry, "massive_cities") == 0
    assert _evaluate(not_met, pax_registry, "massive_cities") == (0, 1, False)

    # Three neighbours: the two LOWEST counts are combined, not all three.
    three = _state(
        [
            _system(_P1, units=_structures("p1", 5)),
            _system(_P3, units=_structures("p2", 2)),
            _system(_P2, units=_structures("p3", 2)),
            _system("202", units=_structures("p4", 10)),
        ],
        players=("p1", "p2", "p3", "p4"),
        homes={"p1": "000", "p2": "100", "p3": "200", "p4": "300"},
    )
    assert _progress(three, pax_registry, "massive_cities") == 1


@pax_ruling("C_objectives/construct-massive-cities/2")
def test_construct_massive_cities_needs_two_neighbours(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system(_P1, units=_structures("p1", 5)),
            _system(_P2, units=_structures("p2", 1)),
        ],
        players=("p1", "p2"),
    )
    assert _evaluate(state, pax_registry, "massive_cities") == (0, 1, False)


# --- Improve Infrastructure and Protect the Border (P23/U5) -----------------------------------


def _systems_board(count: int, *, own_home: bool = False) -> GameState:
    positions = ["101", "102", "103", "104", "105", "106"][:count]
    systems = [
        _system(position, units=_structures("p1", 1)) for position in positions
    ]
    homes = {"p1": "101" if own_home else "000", "p2": "200", "p3": "300"}
    return _state(systems, homes=homes)


@pax_ruling("C_objectives/improve-infrastructure/1", "C_objectives/protect-the-border/1")
@pytest.mark.parametrize(
    ("objective_id", "goal"),
    [("infrastructure", 3), ("protect_border", 5)],
)
def test_structure_systems_threshold_met_almost_not(
    objective_id: str,
    goal: int,
    pax_registry: StaticDataRegistry,
) -> None:
    assert objective_progress.threshold(
        objective_id, _state([]), pax_registry
    ) == goal
    met = _systems_board(goal)
    assert _progress(met, pax_registry, objective_id) == goal
    assert _evaluate(met, pax_registry, objective_id) == (goal, goal, True)
    almost = _systems_board(goal - 1)
    assert _progress(almost, pax_registry, objective_id) == goal - 1
    assert _evaluate(almost, pax_registry, objective_id) == (goal - 1, goal, False)
    not_met = _systems_board(1)
    assert _progress(not_met, pax_registry, objective_id) == 1
    assert _evaluate(not_met, pax_registry, objective_id) == (1, goal, False)


@pax_ruling("C_objectives/improve-infrastructure/1", "C_objectives/protect-the-border/1")
@pytest.mark.parametrize("objective_id", ["infrastructure", "protect_border"])
def test_structure_systems_exclude_own_home_count_other_homes_and_count_once(
    objective_id: str, pax_registry: StaticDataRegistry
) -> None:
    systems = [
        _system("101", units=_structures("p1", 2)),  # p1 own home: excluded
        _system("102", units=_structures("p1", 3)),  # one system, three structures: once
        _system("103", units=_structures("p1", 1)),  # p2's home system: counts
        _system("104", units=_structures("p1", 1)),
        _system("105", units=_structures("p1", 1)),
    ]
    state = _state(
        systems,
        homes={"p1": "101", "p2": "103", "p3": "200"},
    )
    assert _progress(state, pax_registry, objective_id) == 4


@pax_ruling("C_objectives/improve-infrastructure/2", "C_objectives/protect-the-border/2")
@pytest.mark.parametrize("objective_id", ["infrastructure", "protect_border"])
def test_floating_factory_counts_as_a_structure_in_its_system(
    objective_id: str, pax_registry: StaticDataRegistry
) -> None:
    """U5: Saar's Floating Factory in space counts as a structure in its system."""
    state = _state(
        [
            _system("102", units=_structures("p1", 1)),
            _system("103", units=_structures("p1", 1)),
            _system("104", units=_structures("p1", 1)),
        ]
    )
    state.players["p1"].faction = "saar"
    value = _progress(state, pax_registry, objective_id)
    assert value == 3


def test_official_structure_cards_are_unchanged(
    registry: StaticDataRegistry,
) -> None:
    """An official game still uses the official structure conditions."""
    state = _neighbour_board(3, 1, 1)
    assert _progress(state, registry, "build_defenses") == 3
    assert _progress(state, registry, "massive_cities") == 3
    # The official cards count structures on controlled planets only (these docks float in space).
    assert _progress(state, registry, "infrastructure") == 0
    assert _progress(state, registry, "protect_border") == 0
