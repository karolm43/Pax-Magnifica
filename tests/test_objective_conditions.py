"""Condition tests for the objectives the gate listed as untested (T-0503).

One boundary per objective on the official registry: a board one short of the
card text is not scoreable, the same board plus the missing piece is, plus the
exclusions the text names (fighters are not counted by the fleet objectives,
unit upgrades have no color, two mechs on one planet count once, control of
Mecatol Rex alone does not score Occupy the Seat of the Empire, ...).

Thresholds are read from ``objective_progress.threshold`` (the card text via
the registry), never typed here; planet ids and technology ids are picked
from the registry catalog. The compliance sweep credits these tests through
``OBJECTIVE_COVERS`` below (the same explicit mapping pattern as
``ARCHETYPE_COVERS`` in ``tests/test_exploration.py``).
"""

from __future__ import annotations

import pytest

from src.core import objective_progress, rules_hooks
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.legendary_planets import MECATOL_PLANETS
from src.core.planet_stats import is_legendary
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _state(**systems: SystemState) -> GameState:
    return GameState(
        phase=Phase.STATUS,
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems=dict(systems),
    )


def _evaluate(
    state: GameState, registry: StaticDataRegistry, objective_id: str
) -> tuple[int | None, int, bool]:
    return objective_progress.evaluate(state, registry, HexGrid(), "p1", objective_id)


def _goal(registry: StaticDataRegistry, objective_id: str) -> int:
    goal = objective_progress.threshold(objective_id, _state(), registry)
    assert goal > 0, objective_id
    return goal


def _trait_planets(registry: StaticDataRegistry, trait: str) -> list[str]:
    return sorted(
        planet.id
        for planet in registry.planets.values()
        if planet.planet_type == trait or trait in (planet.planet_types or ())
    )


def _controlled_state(planet_ids: list[str]) -> GameState:
    return _state(
        a=SystemState(
            position="a",
            system_id="x",
            planet_owners=dict.fromkeys(planet_ids, "p1"),
        )
    )


def _techs_by_color(registry: StaticDataRegistry) -> dict[str, list[str]]:
    return {
        color: sorted(
            tech.id
            for tech in registry.technologies.values()
            if color in tech.types and "UNITUPGRADE" not in tech.types
        )
        for color in objective_progress._MAIN_TECH_COLORS
    }


def _tech_state(registry: StaticDataRegistry, counts: dict[str, int]) -> GameState:
    by_color = _techs_by_color(registry)
    technologies: list[str] = []
    for color, amount in counts.items():
        technologies.extend(by_color[color][:amount])
    state = _state()
    state.players["p1"].technologies = technologies
    return state


def _structures_state(
    registry: StaticDataRegistry, pds: int, space_docks: int = 0
) -> GameState:
    planets = sorted(registry.planets)[: pds + space_docks]
    planet_units: dict[str, dict[str, dict[str, int]]] = {
        planet_id: {"p1": {"pds": 1}} for planet_id in planets[:pds]
    }
    for planet_id in planets[pds:]:
        planet_units[planet_id] = {"p1": {"spacedock": 1}}
    return _state(
        a=SystemState(position="a", system_id="x", planet_units=planet_units)
    )


# Parametrized objective ids, shared with OBJECTIVE_COVERS below (T-0503 attempt 2):
# the mapping derives its keys from these tuples, so removing an id here removes
# both the case and its sweep credit - the two can never drift apart.
_STRUCTURE_OBJECTIVES = ("build_defenses", "massive_cities")
_FLEET_OBJECTIVES = ("raise_fleet", "command_armada")
_SAME_TRAIT_OBJECTIVES = ("corner", "unify_colonies")
_TECH_COLOR_OBJECTIVES = ("diversify", "master_science")
# (objective_id, trait, a different trait that must not count toward it)
_TRAIT_OBJECTIVES = (
    ("faa", "CULTURAL", "HAZARDOUS"),
    ("mp", "INDUSTRIAL", "CULTURAL"),
    ("mrm", "HAZARDOUS", "INDUSTRIAL"),
)


# --- public objectives -------------------------------------------------------


@pytest.mark.parametrize("objective_id", _STRUCTURE_OBJECTIVES)
def test_structure_objective_threshold(
    registry: StaticDataRegistry, objective_id: str
) -> None:
    """Have N or more structures: N-1 structures do not score, N do (a space dock counts)."""
    goal = _goal(registry, objective_id)
    below = _structures_state(registry, pds=goal - 1)
    value, threshold, scoreable = _evaluate(below, registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False
    # The missing structure may be a space dock: structures are PDS + space docks.
    at = _structures_state(registry, pds=goal - 1, space_docks=1)
    value, threshold, scoreable = _evaluate(at, registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


@pytest.mark.parametrize("objective_id", _FLEET_OBJECTIVES)
def test_nonfighter_fleet_threshold(
    registry: StaticDataRegistry, objective_id: str
) -> None:
    """Have N or more non-fighter ships in 1 system: fighters never count toward N."""
    goal = _goal(registry, objective_id)

    def fleet(cruisers: int) -> GameState:
        return _state(
            a=SystemState(
                position="a",
                system_id="x",
                space_units={"p1": {"cruiser": cruisers, "fighter": 9}},
            )
        )

    value, threshold, scoreable = _evaluate(fleet(goal - 1), registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False  # 9 fighters in the same system do not make up the gap
    value, threshold, scoreable = _evaluate(fleet(goal), registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


@pytest.mark.parametrize("objective_id", _SAME_TRAIT_OBJECTIVES)
def test_same_trait_control_threshold(
    registry: StaticDataRegistry, objective_id: str
) -> None:
    """Control N planets that each have the same trait: split traits do not add up."""
    goal = _goal(registry, objective_id)
    cultural = _trait_planets(registry, "CULTURAL")
    hazardous = _trait_planets(registry, "HAZARDOUS")
    below = _controlled_state(cultural[: goal - 1] + hazardous[: goal - 1])
    value, threshold, scoreable = _evaluate(below, registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False  # 2 x (N-1) planets, but no single trait reaches N
    at = _controlled_state(cultural[:goal] + hazardous[: goal - 1])
    value, threshold, scoreable = _evaluate(at, registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


@pytest.mark.parametrize("objective_id", _TECH_COLOR_OBJECTIVES)
def test_two_techs_per_color_threshold(
    registry: StaticDataRegistry, objective_id: str
) -> None:
    """Own 2 technologies in each of N colors: one color short, or 2nd tech missing, fails."""
    goal = _goal(registry, objective_id)
    colors = list(objective_progress._MAIN_TECH_COLORS)
    below_counts = dict.fromkeys(colors[: goal - 1], 2)
    below_counts[colors[goal - 1]] = 1  # the next color has only its first technology
    below_counts[colors[0]] = 3  # an surplus in one color does not fill another color
    value, threshold, scoreable = _evaluate(
        _tech_state(registry, below_counts), registry, objective_id
    )
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False
    at_counts = dict.fromkeys(colors[:goal], 2)
    value, threshold, scoreable = _evaluate(
        _tech_state(registry, at_counts), registry, objective_id
    )
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


def test_engineer_a_marvel_threshold(registry: StaticDataRegistry) -> None:
    """Your flagship or a war sun on the game board: ordinary ships do not count."""
    objective_id = "engineer_marvel"
    goal = _goal(registry, objective_id)
    assert goal == 1
    ordinary = _state(
        a=SystemState(
            position="a",
            system_id="x",
            space_units={"p1": {"cruiser": 2, "dreadnought": 1}},
        )
    )
    value, threshold, scoreable = _evaluate(ordinary, registry, objective_id)
    assert (value, threshold) == (0, goal)
    assert scoreable is False
    for unit in ("flagship", "warsun"):
        marvel = _state(
            a=SystemState(
                position="a",
                system_id="x",
                space_units={"p1": {unit: 1}},
            )
        )
        value, threshold, scoreable = _evaluate(marvel, registry, objective_id)
        assert (value, threshold) == (1, goal)
        assert scoreable is True


# --- secret objectives -------------------------------------------------------


def test_cut_supply_lines_threshold(registry: StaticDataRegistry) -> None:
    """1+ ships in the same system as another player's space dock: your own dock is nothing."""
    objective_id = "csl"
    goal = _goal(registry, objective_id)
    assert goal == 1
    planet = sorted(registry.planets)[0]
    own_dock = _state(
        a=SystemState(
            position="a",
            system_id="x",
            planet_owners={planet: "p1"},
            planet_units={planet: {"p1": {"spacedock": 1}}},
            space_units={"p1": {"cruiser": 1}},
        )
    )
    value, threshold, scoreable = _evaluate(own_dock, registry, objective_id)
    assert (value, threshold) == (0, goal)
    assert scoreable is False
    other_dock = _state(
        a=SystemState(
            position="a",
            system_id="x",
            planet_owners={planet: "p2"},
            planet_units={planet: {"p2": {"spacedock": 1}}},
            space_units={"p1": {"cruiser": 1}},
        )
    )
    value, threshold, scoreable = _evaluate(other_dock, registry, objective_id)
    assert (value, threshold) == (1, goal)
    assert scoreable is True
    # Ground forces in the system are not ships in it.
    infantry_only = _state(
        a=SystemState(
            position="a",
            system_id="x",
            planet_owners={planet: "p2"},
            planet_units={planet: {"p2": {"spacedock": 1}}},
            space_units={"p1": {"infantry": 2}},
        )
    )
    assert _evaluate(infantry_only, registry, objective_id)[2] is False


def test_establish_a_perimeter_threshold(registry: StaticDataRegistry) -> None:
    """Have 4 PDS units on the game board: a space dock is a structure, but not a PDS."""
    objective_id = "eap"
    goal = _goal(registry, objective_id)
    below = _structures_state(registry, pds=goal - 1, space_docks=1)
    value, threshold, scoreable = _evaluate(below, registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False  # 3 PDS + 1 space dock = 4 structures, still only 3 PDS
    at = _structures_state(registry, pds=goal)
    value, threshold, scoreable = _evaluate(at, registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


@pytest.mark.parametrize(
    ("objective_id", "trait", "other_trait"),
    _TRAIT_OBJECTIVES,
)
def test_trait_control_threshold(
    registry: StaticDataRegistry, objective_id: str, trait: str, other_trait: str
) -> None:
    """Control N planets of one trait: N planets of another trait do not count."""
    goal = _goal(registry, objective_id)
    target = _trait_planets(registry, trait)
    other = [
        planet_id
        for planet_id in _trait_planets(registry, other_trait)
        if planet_id not in target
    ]
    below = _controlled_state(target[: goal - 1] + other[:goal])
    value, threshold, scoreable = _evaluate(below, registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False
    at = _controlled_state(target[:goal] + other[:goal])
    value, threshold, scoreable = _evaluate(at, registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


def test_fuel_the_war_machine_threshold(registry: StaticDataRegistry) -> None:
    """Have 3 space docks on the game board."""
    objective_id = "fwm"
    goal = _goal(registry, objective_id)
    below = _structures_state(registry, pds=0, space_docks=goal - 1)
    value, threshold, scoreable = _evaluate(below, registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False
    at = _structures_state(registry, pds=0, space_docks=goal)
    value, threshold, scoreable = _evaluate(at, registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


def test_gather_a_mighty_fleet_threshold(registry: StaticDataRegistry) -> None:
    """Have 5 dreadnoughts on the game board."""
    objective_id = "gamf"
    goal = _goal(registry, objective_id)

    def fleet(dreadnoughts: int) -> GameState:
        return _state(
            a=SystemState(
                position="a",
                system_id="x",
                space_units={"p1": {"dreadnought": dreadnoughts, "cruiser": 3}},
            )
        )

    value, threshold, scoreable = _evaluate(fleet(goal - 1), registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False
    value, threshold, scoreable = _evaluate(fleet(goal), registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


def test_master_the_laws_of_physics_threshold(registry: StaticDataRegistry) -> None:
    """Own 4 technologies of the same color: unit upgrades have no color and never count."""
    objective_id = "mlp"
    goal = _goal(registry, objective_id)
    color = objective_progress._MAIN_TECH_COLORS[0]
    unit_upgrades = sorted(
        tech.id
        for tech in registry.technologies.values()
        if "UNITUPGRADE" in tech.types
    )
    below = _tech_state(registry, {color: goal - 1})
    below.players["p1"].technologies += unit_upgrades[:2]
    value, threshold, scoreable = _evaluate(below, registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False  # 3 of a color + 2 unit upgrades is still only 3 of a color
    at = _tech_state(registry, {color: goal})
    at.players["p1"].technologies += unit_upgrades[:2]
    value, threshold, scoreable = _evaluate(at, registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


def test_mechanize_the_military_threshold(registry: StaticDataRegistry) -> None:
    """Have 1 mech on each of 4 planets: 2 mechs on one planet count once."""
    objective_id = "mtm"
    goal = _goal(registry, objective_id)
    planets = sorted(registry.planets)[:goal]

    def mechs(per_planet: list[int]) -> GameState:
        return _state(
            a=SystemState(
                position="a",
                system_id="x",
                planet_units={
                    planet_id: {"p1": {"mech": count}}
                    for planet_id, count in zip(planets, per_planet, strict=True)
                    if count > 0
                },
            )
        )

    # Two mechs on the first planet still count as that one planet only: 3 planets with mechs.
    below = mechs([2] + [1] * (goal - 2) + [0])
    value, threshold, scoreable = _evaluate(below, registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False
    at = mechs([1] * goal)
    value, threshold, scoreable = _evaluate(at, registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


def test_occupy_the_seat_of_the_empire_threshold(registry: StaticDataRegistry) -> None:
    """Control Mecatol Rex and have 3+ ships in its system: control alone is not enough."""
    objective_id = "ose"
    goal = _goal(registry, objective_id)
    mecatol = next(
        planet_id
        for planet_id in sorted(registry.planets)
        if planet_id in MECATOL_PLANETS
    )
    # The Mecatol system tile (18 / 112) carries the planet in its definition.
    system_id = registry.planets[mecatol].tile_id or "18"

    def seat(cruisers: int) -> GameState:
        return _state(
            a=SystemState(
                position="a",
                system_id=system_id,
                planet_owners={mecatol: "p1"},
                space_units={"p1": {"cruiser": cruisers}} if cruisers else {},
            )
        )

    value, threshold, scoreable = _evaluate(seat(0), registry, objective_id)
    assert (value, threshold) == (0, goal)
    assert scoreable is False  # Mecatol controlled, no ships in its system yet
    value, threshold, scoreable = _evaluate(seat(goal - 1), registry, objective_id)
    assert (value, threshold) == (goal - 1, goal)
    assert scoreable is False
    value, threshold, scoreable = _evaluate(seat(goal), registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True


def test_seize_an_icon_threshold(registry: StaticDataRegistry) -> None:
    """Control a legendary planet: a plain planet is not a legend."""
    objective_id = "sai"
    goal = _goal(registry, objective_id)
    assert goal == 1
    empty = _state()
    legendary = next(
        planet_id
        for planet_id in sorted(registry.planets)
        if is_legendary(empty, registry, planet_id)
    )
    plain = next(
        planet_id
        for planet_id in sorted(registry.planets)
        if not is_legendary(empty, registry, planet_id)
    )
    value, threshold, scoreable = _evaluate(
        _controlled_state([plain]), registry, objective_id
    )
    assert (value, threshold) == (0, goal)
    assert scoreable is False
    value, threshold, scoreable = _evaluate(
        _controlled_state([legendary]), registry, objective_id
    )
    assert (value, threshold) == (1, goal)
    assert scoreable is True


# --- space stations and docks (R_space_stations notes/13-14, T-0808) ---------


def test_stake_your_claim_ignores_another_players_space_station(
    registry: StaticDataRegistry,
) -> None:
    """Another player's space station is not a planet controlled in the system."""
    state = _state(
        a=SystemState(
            position="a",
            system_id="111",  # Tarana / Oluz Station
            planet_owners={"tarana": "p1", "oluzstation": "p2"},
        )
    )
    value, threshold, scoreable = _evaluate(state, registry, "syc")
    assert (value, threshold) == (0, 1)
    assert scoreable is False
    # Another player's real planet in the same system still qualifies.
    shared = _state(
        a=SystemState(
            position="a",
            system_id="x",
            planet_owners={"tarana": "p1", "jord": "p2"},
        )
    )
    value, threshold, scoreable = _evaluate(shared, registry, "syc")
    assert (value, threshold) == (1, 1)
    assert scoreable is True


def test_explore_deep_space_counts_a_station_only_system(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """A station-only tile contains no planets (R_space_stations notes/13-14)."""
    state = _state(
        a=SystemState(
            position="a",
            system_id="117",  # The Watchtower: a space station and no planets
            space_units={"p1": {"cruiser": 1}},
        )
    )
    value, threshold, scoreable = _evaluate(state, registry, "deep_space")
    assert (value, threshold) == (1, 3)
    assert scoreable is False
    pax_value, _pax_threshold, _pax_scoreable = _evaluate(
        state, pax_registry, "deep_space"
    )
    assert pax_value == 1


def test_fuel_the_war_machine_counts_plenary_orbital_without_bound_registry(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX fwm uses the unit catalog, not a bound-registry fallback to ``spacedock``."""
    state = _state(
        a=SystemState(
            position="a",
            system_id="x",
            planet_units={"jord": {"p1": {"plenaryorbital": 1}}},
        ),
        b=SystemState(
            position="b",
            system_id="x",
            planet_units={"meer": {"p1": {"plenaryorbital": 1}}},
        ),
        c=SystemState(
            position="c",
            system_id="x",
            planet_units={"abyz": {"p1": {"plenaryorbital": 1}}},
        ),
    )
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(None)
    try:
        assert rules_hooks.bound_registry() is None
        value, threshold, scoreable = _evaluate(state, pax_registry, "fwm")
    finally:
        rules_hooks.bind_registry(previous)
    assert (value, threshold) == (3, 3)
    assert scoreable is True


def test_push_boundaries_threshold(registry: StaticDataRegistry) -> None:
    """Push Boundaries: more controlled planets than 2 neighbours; one planet fewer fails."""
    objective_id = "push_boundaries"
    goal = _goal(registry, objective_id)
    assert goal == 2

    def board(p1_planets: dict[str, str]) -> GameState:
        return GameState(
            phase=Phase.STATUS,
            players={
                "p1": PlayerState(player_id="p1", color="red"),
                "p2": PlayerState(player_id="p2", color="blue"),
                "p3": PlayerState(player_id="p3", color="green"),
            },
            systems={
                "a": SystemState(
                    position="a",
                    system_id="x",
                    planet_owners={**p1_planets, "jord": "p2"},
                ),
                "b": SystemState(
                    position="b",
                    system_id="x",
                    planet_owners={"fria": "p3"},
                    space_units={"p1": {"cruiser": 1}},
                ),
            },
        )

    at = board({"abyz": "p1", "meer": "p1"})
    value, threshold, scoreable = _evaluate(at, registry, objective_id)
    assert (value, threshold) == (goal, goal)
    assert scoreable is True
    below = board({"abyz": "p1"})
    value, threshold, scoreable = _evaluate(below, registry, objective_id)
    assert (value, threshold) == (0, goal)
    assert scoreable is False


# Explicit attribution for the compliance sweep (T-0503): test function name ->
# the objective component keys it proves. A name that is not a test function in
# this module is stale and fails loudly in ``archetype_covers()``.
OBJECTIVE_COVERS: dict[str, tuple[str, ...]] = {
    "test_structure_objective_threshold": tuple(
        f"public_objectives:{objective_id}" for objective_id in _STRUCTURE_OBJECTIVES
    ),
    "test_nonfighter_fleet_threshold": tuple(
        f"public_objectives:{objective_id}" for objective_id in _FLEET_OBJECTIVES
    ),
    "test_same_trait_control_threshold": tuple(
        f"public_objectives:{objective_id}" for objective_id in _SAME_TRAIT_OBJECTIVES
    ),
    "test_two_techs_per_color_threshold": tuple(
        f"public_objectives:{objective_id}" for objective_id in _TECH_COLOR_OBJECTIVES
    ),
    "test_engineer_a_marvel_threshold": ("public_objectives:engineer_marvel",),
    "test_cut_supply_lines_threshold": ("secret_objectives:csl",),
    "test_establish_a_perimeter_threshold": ("secret_objectives:eap",),
    "test_trait_control_threshold": tuple(
        f"secret_objectives:{case[0]}" for case in _TRAIT_OBJECTIVES
    ),
    "test_fuel_the_war_machine_threshold": ("secret_objectives:fwm",),
    "test_gather_a_mighty_fleet_threshold": ("secret_objectives:gamf",),
    "test_master_the_laws_of_physics_threshold": ("secret_objectives:mlp",),
    "test_mechanize_the_military_threshold": ("secret_objectives:mtm",),
    "test_occupy_the_seat_of_the_empire_threshold": ("secret_objectives:ose",),
    "test_seize_an_icon_threshold": ("secret_objectives:sai",),
}
