"""The 16 text-only PAX public objectives (T-0108, R67 §67.8).

Each Black Spectrum replacement is FULL PAX logic (``objective_progress._PAX_OBJECTIVES``):
in a PAX game the official evaluator/payment never runs for it, in an official game nothing
changes. Every card has:

- one :class:`tests.pax_kit.PaxCardCase` that scores the card in both games (same state, same
  map) and proves the outcome/threshold differs;
- a met / almost-met / not-met board case over the PAX evaluator.

Card texts: ``assets/data/public_objectives/black_spectrum.json``. Rule: ``docs/rules/R41.md``
(PAX note), ``docs/rules/R67.md`` §67.8.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    board_graph,
    card_amounts,
    objective_events,
    objective_payment,
    objective_progress,
    objectives,
    rules_hooks,
    status_phase,
    technology,
)
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    EliminatedPlayer,
    GameState,
    ObjectivesState,
    Phase,
    PlayerState,
    StatusPhaseState,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.new_game import OFF_BOARD_HEX
from src.core.positions import load_positions
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, run_pax_case
from tests.test_pax_objectives_secret import _anomaly_grid, _dp_agenda_state
from tests.test_pax_objectives_secret import _claims as _secret_claims
from tests.test_pax_objectives_secret import _progress as _secret_progress
from tests.test_pax_objectives_secret import _state as _secret_state
from tests.test_pax_objectives_secret import _system as _secret_system
from tests.test_pax_ruling_coverage import pax_ruling

# --- shared board helpers ---------------------------------------------------------------------

_COLORS = ("red", "blue", "green", "yellow")
_EDGE = ("101", "201", "301", "401", "501")
_PLANETS = (
    "centauri", "abyz", "accoen", "arinam", "arnor", "ashtroth", "atlas", "bakal",
    "bereg", "corneeq", "dalbootha", "everra",
)
# Two technologies in each of the four colours: official Master the Sciences is met.
_TECHS_FOUR_COLORS = ("nm", "dxa", "amd", "gd", "st", "gls", "ps", "md_base")
# Three unit upgrades by unit type: official Develop Weaponry / Revolutionize Warfare are met.
_TECHS_THREE_UPGRADES = ("cr2", "dn2", "dd2")


def _units(base: str, count: int) -> dict[str, dict[str, int]]:
    return {"p1": {base: count}}


def _system(
    position: str,
    system_id: str = "19",
    units: dict[str, dict[str, int]] | None = None,
    planets: dict[str, str] | None = None,
) -> SystemState:
    return SystemState(
        position=position,
        system_id=system_id,
        space_units=dict(units or {}),
        planet_owners=dict(planets or {}),
    )


def _state(
    systems: list[SystemState],
    *,
    players: tuple[str, ...] = ("p1", "p2", "p3"),
    homes: dict[str, str] | None = None,
    fracture: bool = False,
    techs: tuple[str, ...] = (),
) -> GameState:
    player_map = {
        pid: PlayerState(player_id=pid, color=_COLORS[index])
        for index, pid in enumerate(players)
    }
    for pid, position in (homes or {}).items():
        player_map[pid].home_position = position
    player_map["p1"].technologies = list(techs)
    state = GameState(
        phase=Phase.STATUS,
        active_player_id="p1",
        seating_order=list(players),
        players=player_map,
        systems={system.position: system for system in systems},
        objectives=ObjectivesState(),
        status=StatusPhaseState(),
    )
    state.fracture.in_play = fracture
    return state


def _progress(state: GameState, registry: StaticDataRegistry, objective_id: str) -> int:
    grid = grid_from_state(state, registry)
    value = objective_progress.progress(state, registry, grid, "p1", objective_id)
    assert value is not None
    return value


# --- Kit setups: both games can score; the PAX condition/threshold differ --------------------


def _kit_become_legend() -> GameState:
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:5]]
    systems.append(_system("000", "18", _units("cruiser", 1)))
    return _state(systems)


def _kit_command_armada() -> GameState:
    return _state([_system("102", "19", _units("cruiser", 9))])


def _kit_control_borderlands() -> GameState:
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in [*_EDGE, "102"]]
    systems.append(_system("frac1", "43", _units("cruiser", 1)))
    return _state(systems, fracture=True)


def _kit_deep_space() -> GameState:
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:3]]
    systems.append(_system("frac2", "43", _units("cruiser", 1)))
    return _state(systems, fracture=True)


def _kit_develop() -> GameState:
    return _state(
        [
            _system("102", "19", _units("cruiser", 4)),
            _system("103", "19", {"p2": {"cruiser": 1}}),
            _system("101", "19", {"p3": {"cruiser": 1}}),
        ],
        techs=_TECHS_THREE_UPGRADES,
    )


def _kit_diversify() -> GameState:
    return _state(
        [
            _system(
                "102",
                "115",
                planets={
                    "centauri": "p1", "abyz": "p1", "accoen": "p1", "meharxull": "p1",
                },
            )
        ],
        techs=("nm", "dxa", "amd", "gd"),
    )


def _kit_engineer_marvel() -> GameState:
    return _state(
        [
            _system("101", "19", {"p1": {"flagship": 1, "warsun": 1}}),
            _system("000", "18"),
            _system("102", "19", {"p2": {"cruiser": 1}}),
            _system("106", "19", {"p3": {"cruiser": 1}}),
        ]
    )


def _kit_expand_borders() -> GameState:
    return _state(
        [
            _system("101", "115", planets={planet: "p1" for planet in _PLANETS[:7]}),
            _system("frac1", "115", planets={"industrex": "p1"}),
        ],
        fracture=True,
    )


def _kit_intimidate() -> GameState:
    state = _state(
        [
            _system("000", "18"),
            _system("101", "43", _units("cruiser", 1)),
            _system("102", "43", _units("cruiser", 1)),
            _system("103", "43", _units("cruiser", 1)),
            _system("frac2", "43", _units("cruiser", 1)),
        ],
        fracture=True,
    )
    state.systems["000"].ingress_token = True
    return state


def _kit_make_history() -> GameState:
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:3]]
    systems.append(_system("000", "18", _units("cruiser", 1)))
    return _state(systems)


def _kit_master_science() -> GameState:
    return _state(
        [
            _system(
                "102",
                "115",
                _units("cruiser", 1),
                {"centauri": "p1", "abyz": "p1", "accoen": "p1"},
            ),
            _system("103", "115", {"p2": {"cruiser": 1}}),
            _system("101", "115", {"p3": {"cruiser": 1}}),
        ],
        techs=_TECHS_FOUR_COLORS,
    )


def _kit_vast_territories() -> GameState:
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:5]]
    systems.append(_system("frac2", "43", _units("cruiser", 1)))
    return _state(systems, fracture=True)


def _kit_outer_rim() -> GameState:
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:3]]
    systems.append(_system("401", "43", _units("cruiser", 1)))  # p1's own home: counts in PAX
    return _state(systems, homes={"p1": "401"})


def _kit_raise_fleet() -> GameState:
    return _state(
        [
            _system("101", "19", _units("cruiser", 2)),
            _system("102", "19", _units("cruiser", 2)),
            _system("103", "19", _units("cruiser", 5)),
        ]
    )


def _kit_revolutionize() -> GameState:
    return _state(
        [
            _system("102", "19", _units("cruiser", 1)),
            _system("103", "19", {"p2": {"cruiser": 1}}),
            _system("101", "19", {"p3": {"cruiser": 1}}),
        ],
        techs=_TECHS_THREE_UPGRADES,
    )


def _kit_subdue() -> GameState:
    return _state(
        [
            _system("101", "115", planets={planet: "p1" for planet in _PLANETS[:11]}),
            _system("102", "115", {"p2": {"cruiser": 1}}, {"everra": "p1"}),
        ],
        homes={"p2": "102"},
    )


_KIT_STATES = {
    "become_legend": _kit_become_legend,
    "command_armada": _kit_command_armada,
    "control_borderlands": _kit_control_borderlands,
    "deep_space": _kit_deep_space,
    "develop": _kit_develop,
    "diversify": _kit_diversify,
    "engineer_marvel": _kit_engineer_marvel,
    "expand_borders": _kit_expand_borders,
    "intimidate": _kit_intimidate,
    "make_history": _kit_make_history,
    "master_science": _kit_master_science,
    "outer_rim": _kit_outer_rim,
    "raise_fleet": _kit_raise_fleet,
    "revolutionize": _kit_revolutionize,
    "subdue": _kit_subdue,
    "vast_territories": _kit_vast_territories,
}


def _kit_case(objective_id: str) -> PaxCardCase:
    def setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
        prepared = _KIT_STATES[objective_id]()
        prepared.objectives.revealed = [objective_id]
        prepared.decks = state.decks  # keep the content set the kit just set
        return prepared

    def act(game: PaxGame) -> GameState:
        return objectives.score_public(
            game.state, game.registry, game.grid, "p1", objective_id
        )

    def expect(run: PaxRun) -> None:
        definition = objectives.objective_def(run.registry, objective_id)
        assert definition is not None
        assert run.after.players["p1"].victory_points == (definition.points or 1)
        assert "p1" in run.after.objectives.scored.get(objective_id, [])
        assert run.entry is not None

    def outcome(run: PaxRun) -> object:
        return objective_progress.evaluate(
            run.before, run.registry, run.game.grid, "p1", objective_id
        )

    mechanisms: tuple[str, ...] = (
        "objective-progress",
        "objective-score",
        "objective-bot-value",
    )
    if objective_id == "diversify":
        mechanisms = (*mechanisms, "objective-payment")
    return PaxCardCase(
        component_key=f"public_objectives:{objective_id}",
        label=f"status:score:{objective_id}",
        setup=setup,
        act=act,
        expect_official=expect,
        expect_pax=expect,
        outcome=outcome,
        mechanisms=mechanisms,
    )


@pytest.mark.parametrize("objective_id", sorted(_KIT_STATES))
def test_card_through_the_pax_kit(
    objective_id: str,
    registry: StaticDataRegistry,
    pax_registry: StaticDataRegistry,
) -> None:
    result = run_pax_case(
        _kit_case(objective_id), official=registry, pax=pax_registry
    )
    official = objective_progress.evaluate(
        result.official.before,
        registry,
        result.official.game.grid,
        "p1",
        objective_id,
    )
    pax = objective_progress.evaluate(
        result.pax.before, pax_registry, result.pax.game.grid, "p1", objective_id
    )
    assert official != pax


# --- Met / almost-met / not-met boards -------------------------------------------------------

_THRESHOLDS = {
    "become_legend": 5,
    "command_armada": 9,
    "control_borderlands": 6,
    "deep_space": 3,
    "develop": 2,
    "diversify": 4,
    "engineer_marvel": 2,
    "expand_borders": 7,
    "intimidate": 3,
    "make_history": 3,
    "master_science": 1,
    "outer_rim": 4,
    "raise_fleet": 3,
    "revolutionize": 2,
    "subdue": 11,
    "vast_territories": 5,
}


def _met(objective_id: str) -> GameState:
    if objective_id in ("become_legend", "make_history"):
        count = _THRESHOLDS[objective_id]
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:count]])
    if objective_id == "command_armada":
        return _state([_system("102", "19", _units("cruiser", 9))])
    if objective_id == "control_borderlands":
        return _state(
            [_system(pos, "43", _units("cruiser", 1)) for pos in [*_EDGE, "102"]]
        )
    if objective_id in ("deep_space", "vast_territories"):
        count = _THRESHOLDS[objective_id]
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:count]])
    if objective_id == "develop":
        return _state(
            [
                _system("102", "19", _units("cruiser", 4)),
                _system("103", "19", {"p2": {"cruiser": 1}}),
                _system("101", "19", {"p3": {"cruiser": 1}}),
            ]
        )
    if objective_id == "diversify":
        return _state(
            [
                _system(
                    "102",
                    "115",
                    planets={
                        "centauri": "p1", "abyz": "p1", "accoen": "p1",
                        "meharxull": "p1",
                    },
                )
            ]
        )
    if objective_id == "engineer_marvel":
        return _state(
            [
                _system("101", "19", {"p1": {"flagship": 1}}),
                _system("000", "18"),
                _system("102", "19", {"p2": {"cruiser": 1}}),
                _system("106", "19", {"p3": {"cruiser": 1}}),
            ]
        )
    if objective_id == "expand_borders":
        return _state(
            [_system("101", "115", planets={planet: "p1" for planet in _PLANETS[:7]})]
        )
    if objective_id == "intimidate":
        return _state(
            [
                _system("000", "18"),
                _system("101", "43", _units("cruiser", 1)),
                _system("102", "43", _units("cruiser", 1)),
                _system("103", "43", _units("cruiser", 1)),
            ]
        )
    if objective_id == "master_science":
        return _state(
            [
                _system(
                    "102",
                    "115",
                    _units("cruiser", 1),
                    {"centauri": "p1", "abyz": "p1", "accoen": "p1"},
                ),
                _system("103", "115", {"p2": {"cruiser": 1}}),
                _system("101", "115", {"p3": {"cruiser": 1}}),
            ]
        )
    if objective_id == "outer_rim":
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:4]])
    if objective_id == "raise_fleet":
        return _state(
            [
                _system("101", "19", _units("cruiser", 2)),
                _system("102", "19", _units("cruiser", 2)),
                _system("103", "19", _units("cruiser", 5)),
            ]
        )
    if objective_id == "revolutionize":
        return _state(
            [
                _system("102", "19", _units("cruiser", 1)),
                _system("103", "19", {"p2": {"cruiser": 1}}),
                _system("101", "19", {"p3": {"cruiser": 1}}),
            ]
        )
    if objective_id == "subdue":
        return _state(
            [_system("101", "115", planets={planet: "p1" for planet in _PLANETS[:11]})]
        )
    raise AssertionError(objective_id)


def _almost(objective_id: str) -> GameState:
    if objective_id in ("become_legend", "make_history"):
        count = _THRESHOLDS[objective_id] - 1
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:count]])
    if objective_id == "command_armada":
        return _state([_system("102", "19", _units("cruiser", 8))])
    if objective_id == "control_borderlands":
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:5]])
    if objective_id in ("deep_space", "vast_territories"):
        count = _THRESHOLDS[objective_id] - 1
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:count]])
    if objective_id == "develop":
        return _state(
            [
                _system("102", "19", _units("cruiser", 3)),
                _system("103", "19", {"p2": {"cruiser": 4}}),
                _system("101", "19", {"p3": {"cruiser": 1}}),
            ]
        )
    if objective_id == "diversify":
        return _state(
            [
                _system(
                    "102",
                    "115",
                    planets={"centauri": "p1", "abyz": "p1", "accoen": "p1"},
                )
            ]
        )
    if objective_id == "engineer_marvel":
        # A tie with p3: p1 beats only p2, so one neighbor short of the two required.
        return _state(
            [
                _system("101", "19", {"p1": {"flagship": 1}}),
                _system("000", "18"),
                _system("102", "19", {"p2": {"cruiser": 1}}),
                _system("106", "19", {"p3": {"flagship": 1}}),
            ]
        )
    if objective_id == "expand_borders":
        return _state(
            [_system("101", "115", planets={planet: "p1" for planet in _PLANETS[:6]})]
        )
    if objective_id == "intimidate":
        return _state(
            [
                _system("000", "18"),
                _system("101", "43", _units("cruiser", 1)),
                _system("102", "43", _units("cruiser", 1)),
            ]
        )
    if objective_id == "master_science":
        # 2 readied planets against a combined total of 2.
        return _state(
            [
                _system(
                    "102", "115", _units("cruiser", 1),
                    {"centauri": "p1", "abyz": "p1"},
                ),
                _system("103", "115", {"p2": {"cruiser": 1}}, {"accoen": "p2"}),
                _system("101", "115", {"p3": {"cruiser": 1}}, {"arinam": "p3"}),
            ]
        )
    if objective_id == "outer_rim":
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:3]])
    if objective_id == "raise_fleet":
        return _state(
            [
                _system("101", "19", _units("cruiser", 2)),
                _system("102", "19", _units("cruiser", 2)),
            ]
        )
    if objective_id == "revolutionize":
        # Four players: p1 has 2 neighbours, beats only one of them (1 < 2).
        return _state(
            [
                _system("102", "19", _units("cruiser", 1)),
                _system("203", "19", {"p2": {"cruiser": 1}}),
                _system("103", "19", {"p3": {"cruiser": 1}}),
                _system("104", "19", {"p4": {"cruiser": 1}}),
            ],
            players=("p1", "p2", "p3", "p4"),
        )
    if objective_id == "subdue":
        return _state(
            [_system("101", "115", planets={planet: "p1" for planet in _PLANETS[:10]})]
        )
    raise AssertionError(objective_id)


def _not_met(objective_id: str) -> GameState:
    if objective_id in ("become_legend", "make_history"):
        return _state([_system("101", "43", _units("cruiser", 1))])
    if objective_id == "command_armada":
        return _state([_system("102", "19", _units("cruiser", 5))])
    if objective_id == "control_borderlands":
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:4]])
    if objective_id in ("deep_space", "vast_territories"):
        return _state([_system("101", "43", _units("cruiser", 1))])
    if objective_id == "develop":
        return _state(
            [
                _system("102", "19", _units("cruiser", 2)),
                _system("103", "19", {"p2": {"cruiser": 3}}),
                _system("101", "19", {"p3": {"cruiser": 3}}),
            ]
        )
    if objective_id == "diversify":
        return _state(
            [_system("102", "115", planets={"centauri": "p1", "abyz": "p1"})]
        )
    if objective_id == "engineer_marvel":
        return _state(
            [
                _system("101", "19", {"p1": {"cruiser": 1}}),
                _system("000", "18"),
                _system("102", "19", {"p2": {"cruiser": 1}}),
                _system("106", "19", {"p3": {"cruiser": 1}}),
            ]
        )
    if objective_id == "expand_borders":
        return _state(
            [_system("101", "115", planets={planet: "p1" for planet in _PLANETS[:5]})]
        )
    if objective_id == "intimidate":
        return _state([_system("000", "18")])
    if objective_id == "master_science":
        return _state(
            [
                _system("102", "115", _units("cruiser", 1), {"centauri": "p1"}),
                _system(
                    "103", "115", {"p2": {"cruiser": 1}},
                    {"abyz": "p2", "accoen": "p2"},
                ),
                _system(
                    "101", "115", {"p3": {"cruiser": 1}},
                    {"arinam": "p3", "arnor": "p3"},
                ),
            ]
        )
    if objective_id == "outer_rim":
        return _state([_system("101", "43", _units("cruiser", 1))])
    if objective_id == "raise_fleet":
        return _state([_system("101", "19", _units("cruiser", 2))])
    if objective_id == "revolutionize":
        # p1 and p2 share a system: equal neighbour counts, nobody is beaten.
        return _state(
            [
                _system("102", "19", {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}}),
            ]
        )
    if objective_id == "subdue":
        return _state(
            [_system("101", "115", planets={planet: "p1" for planet in _PLANETS[:9]})]
        )
    raise AssertionError(objective_id)


@pytest.mark.parametrize("objective_id", sorted(_THRESHOLDS))
def test_met_board_scores(
    objective_id: str, pax_registry: StaticDataRegistry
) -> None:
    value = _progress(_met(objective_id), pax_registry, objective_id)
    assert value >= _THRESHOLDS[objective_id], (objective_id, value)


@pytest.mark.parametrize("objective_id", sorted(_THRESHOLDS))
def test_almost_met_board_is_one_short(
    objective_id: str, pax_registry: StaticDataRegistry
) -> None:
    value = _progress(_almost(objective_id), pax_registry, objective_id)
    assert value == _THRESHOLDS[objective_id] - 1, (objective_id, value)


@pytest.mark.parametrize("objective_id", sorted(_THRESHOLDS))
def test_not_met_board_is_below(
    objective_id: str, pax_registry: StaticDataRegistry
) -> None:
    value = _progress(_not_met(objective_id), pax_registry, objective_id)
    assert value < _THRESHOLDS[objective_id], (objective_id, value)


# --- Details fixed by the card text (the rulings in `## Decisions for review`) ---------------


def test_become_legend_ignores_mecatol_and_any_home(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system("000", "18", _units("cruiser", 1)),  # Mecatol Rex: not "legendary"
            _system("102", "43", _units("cruiser", 1)),  # anomaly
            _system("103", "43", _units("cruiser", 1)),  # anomaly, but p1's home
        ]
    )
    state.players["p1"].home_position = "103"
    assert _progress(state, pax_registry, "become_legend") == 1


@pax_ruling("C_objectives/control-the-borderlands/5")
def test_control_borderlands_excludes_fracture_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in [*_EDGE, "102"]]
    systems.append(_system("frac1", "43", _units("cruiser", 1)))
    state = _state(systems, fracture=True)
    assert _progress(state, pax_registry, "control_borderlands") == 6
    assert objective_progress.threshold("control_borderlands", state, pax_registry) == 6


def test_expand_borders_counts_other_players_home_planets_but_not_fracture(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system("101", "115", planets={planet: "p1" for planet in _PLANETS[:7]}),
            _system("102", "115", {"p2": {"cruiser": 1}}, {"everra": "p1"}),
            _system("frac1", "115", planets={"industrex": "p1"}),
        ],
        homes={"p2": "102"},
        fracture=True,
    )
    # 7 open planets + p2's home planet; the Fracture planet is excluded (and p1's home empty).
    assert _progress(state, pax_registry, "expand_borders") == 8


def test_engineer_marvel_counts_an_eliminated_players_home(
    pax_registry: StaticDataRegistry,
) -> None:
    """R_elimination notes/35-36: an eliminated player's home stays a home for game effects."""
    state = _state(
        [
            _system("103", "19", {"p1": {"flagship": 1}}),
            _system("104", "19"),
            _system("102", "19", {"p2": {"cruiser": 1}}),
        ]
    )
    state.systems["104"].space_units = {"p3": {"cruiser": 1}}
    state.eliminated_players = [EliminatedPlayer(player_id="p9", home_position="104")]
    grid = grid_from_state(state, pax_registry)
    assert grid.are_adjacent("103", "104")
    value = objective_progress.progress(
        state, pax_registry, grid, "p1", "engineer_marvel"
    )
    assert value == 2


_TEXT_THRESHOLD_IDS = frozenset(
    {
        "become_legend",
        "control_borderlands",
        "deep_space",
        "develop",
        "expand_borders",
        "intimidate",
        "make_history",
        "outer_rim",
        "revolutionize",
        "subdue",
        "vast_territories",
    }
)


def test_thresholds_read_from_the_pax_card_text(pax_registry: StaticDataRegistry) -> None:
    """Where the card has exactly one number, the threshold is data, not a Python constant."""
    state = _state([])
    for objective_id in sorted(_TEXT_THRESHOLD_IDS):
        from_text = card_amounts.single_number_from_text(pax_registry, objective_id)
        assert from_text == _THRESHOLDS[objective_id], objective_id
        assert (
            objective_progress.threshold(objective_id, state, pax_registry) == from_text
        ), objective_id


def test_pax_1_1_card_texts_for_the_five_changed_objectives(
    pax_registry: StaticDataRegistry,
) -> None:
    expected = {
        "make_history": (
            "Have units in 3 non-home systems that contain legendary planets or anomalies "
            "and that do not contain other players' units."
        ),
        "become_legend": (
            "Have units in 5 non-home systems that contain legendary planets or anomalies "
            "and that do not contain other players' units."
        ),
        "control_borderlands": (
            "Have units in 6 non-Fracture systems that are on the edge of the game board "
            "and that do not contain other players' units."
        ),
        "outer_rim": (
            "Have units in 4 non-Fracture systems that are on the edge of the game board "
            "and that do not contain other players' units."
        ),
        "engineer_marvel": (
            "Have more flagships and war suns in systems that are adjacent to Mecatol Rex "
            "or to other players' home systems than each of 2 of your neighbors."
        ),
    }
    for objective_id, text in expected.items():
        definition = objectives.objective_def(pax_registry, objective_id)
        assert definition is not None
        assert definition.texts["text"] == text, objective_id


def test_master_science_ignores_ocean_cards(pax_registry: StaticDataRegistry) -> None:
    state = _state(
        [
            _system("102", "115", _units("cruiser", 1), {"centauri": "p1"}),
            _system("103", "115", {"p2": {"cruiser": 1}}),
            _system("101", "115", {"p3": {"cruiser": 1}}),
        ]
    )
    state.players["p1"].ocean_cards = ["ocean1"]
    # one planet; the ocean card is spent like a planet card but is not a planet (R62.26)
    assert _progress(state, pax_registry, "master_science") == 1


def test_master_science_counts_coexistence(pax_registry: StaticDataRegistry) -> None:
    state = _state(
        [
            _system(
                "102",
                "115",
                {"p1": {"cruiser": 1}},
                {"centauri": "p2", "abyz": "p1"},
            ),
            _system("103", "115", {"p2": {"cruiser": 1}}),
            _system("101", "115", {"p3": {"cruiser": 1}}),
        ]
    )
    state.systems["102"].planet_units["centauri"] = {"p1": {"infantry": 1}}
    # p1: 1 controlled planet + 1 coexisting planet (R_coexistence notes/36);
    # p2: 1 planet; p3: 0 → min pair 1, progress 2 - 1 = 1 (without coexistence it would be 0).
    assert _progress(state, pax_registry, "master_science") == 1


def test_outer_rim_counts_neutral_units_as_another_players(
    pax_registry: StaticDataRegistry,
) -> None:
    """R_neutral_units notes/19: neutral units are another player's for game effects."""
    units = {"p1": {"cruiser": 1}, NEUTRAL_PLAYER_ID: {"cruiser": 1}}
    state = _state(
        [
            _system("101", "43", _units("cruiser", 1)),
            _system("201", "43", _units("cruiser", 1)),
            _system("301", "43", units),
        ]
    )
    assert _progress(state, pax_registry, "outer_rim") == 2


def test_diversify_payment_exhausts_three_traits_and_one_specialty(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system(
                "102",
                "115",
                planets={
                    "centauri": "p1", "abyz": "p1", "accoen": "p1", "meharxull": "p1",
                },
            )
        ],
        techs=("nm", "dxa", "amd", "gd"),
    )
    state.objectives.revealed = ["diversify"]
    state.status = StatusPhaseState()
    paid = objectives.score_public(
        state, pax_registry, grid_from_state(state, pax_registry), "p1", "diversify"
    )
    assert sorted(paid.players["p1"].exhausted_planets) == [
        "abyz", "accoen", "centauri", "meharxull",
    ]


def test_diversify_rejects_three_trait_planets_without_the_extra_specialty(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system(
                "102",
                "115",
                planets={"centauri": "p1", "abyz": "p1", "accoen": "p1"},
            )
        ],
        techs=("nm", "dxa", "amd", "gd"),
    )
    state.objectives.revealed = ["diversify"]
    with pytest.raises(ValueError, match="requirements not met"):
        objectives.score_public(
            state, pax_registry, grid_from_state(state, pax_registry), "p1", "diversify"
        )


def test_diversify_rejects_a_bad_explicit_planet_choice(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system(
                "102",
                "115",
                planets={
                    "centauri": "p1", "abyz": "p1", "accoen": "p1", "meharxull": "p1",
                    "arinam": "p1",
                },
            )
        ],
        techs=("nm", "dxa", "amd", "gd"),
    )
    payment = objective_payment.ObjectivePayment(
        planets=["centauri", "abyz", "accoen", "arinam"]
    )
    with pytest.raises(ValueError, match="technology specialty"):
        objective_payment.pay_for_objective(
            state, pax_registry, grid_from_state(state, pax_registry), "p1",
            "diversify", payment,
        )


def test_official_cards_keep_their_own_evaluators(
    registry: StaticDataRegistry,
) -> None:
    """An official game never reads the PAX declaration table (R67 §67.8 point 2)."""
    state = _kit_become_legend()
    assert _progress(state, registry, "become_legend") == 6  # Mecatol counts, threshold 4
    assert _progress(_kit_command_armada(), registry, "command_armada") == 9  # threshold 8
    assert _progress(_kit_diversify(), registry, "diversify") == 2  # tech colours, not planets


# --- PAX ruling points of C_objectives (T-0377, headings objectives..engineer-a-marvel) ---------
#
# Every test below body-checks the cited point(s) through the real PAX evaluator / event /
# payment paths (the same boards as ``tests/test_pax_objectives_secret.py`` for event secrets).


@pytest.fixture
def bound_pax(pax_registry: StaticDataRegistry):  # type: ignore[no-untyped-def]
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax_registry)
    yield pax_registry
    rules_hooks.bind_registry(previous)


def _secret_combat_end(
    state: GameState,
    winner: str = "p1",
    *,
    kind: str = "space",
    defender: str = "p2",
    grid: HexGrid | None = None,
) -> ActiveCombat:
    combat = ActiveCombat(
        kind=kind, position="000", attacker="p1", defender=defender, step=CombatStep.ROLL
    )
    state.active_combat = combat
    objective_events.on_combat_end(state, grid, combat, winner)
    return combat


@pax_ruling("C_objectives/objectives/1")
def test_replaced_objective_scores_by_pax_text_only(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Same board, two content sets: Mecatol counts officially, never in PAX (board of 3+1)."""
    state = _state(
        [_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:3]]
        + [_system("000", "18", _units("cruiser", 1))]
    )
    assert _progress(state, registry, "become_legend") == 4  # official threshold met
    assert _progress(state, pax_registry, "become_legend") == 3  # PAX: Mecatol never counts
    assert objective_progress.threshold("become_legend", state, registry) == 4
    assert objective_progress.threshold("become_legend", state, pax_registry) == 5
    state.objectives.revealed = ["become_legend"]
    with pytest.raises(ValueError, match="requirements not met"):
        objectives.score_public(
            state, pax_registry, grid_from_state(state, pax_registry),
            "p1", "become_legend",
        )
    # The kit board (the five PAX systems + Mecatol) scores in PAX at the PAX threshold only.
    kit = _kit_become_legend()
    assert _progress(kit, registry, "become_legend") == 6
    assert _progress(kit, pax_registry, "become_legend") == 5


@pax_ruling("C_objectives/objectives/2", "C_objectives/command-an-armada/1")
def test_non_home_means_every_home_your_home_means_only_yours(
    pax_registry: StaticDataRegistry,
) -> None:
    """Command an Armada ("non-home") vs Control the Borderlands ("your home system")."""
    for homes, expected in (
        ({"p1": "102"}, 0),
        ({"p2": "102"}, 0),
        ({}, 9),
    ):
        state = _state([_system("102", "19", _units("cruiser", 9))], homes=homes)
        assert _progress(state, pax_registry, "command_armada") == expected, homes
    eliminated = _state([_system("102", "19", _units("cruiser", 9))])
    eliminated.eliminated_players = [EliminatedPlayer(player_id="p9", home_position="102")]
    assert _progress(eliminated, pax_registry, "command_armada") == 0
    # PAX 1.1: Control the Borderlands no longer excludes any home, your own included.
    assert _progress(
        _state([_system("101", "43", _units("cruiser", 1))], homes={"p2": "101"}),
        pax_registry, "control_borderlands",
    ) == 1
    assert _progress(
        _state([_system("101", "43", _units("cruiser", 1))], homes={"p1": "101"}),
        pax_registry, "control_borderlands",
    ) == 1
    # Expand Borders ("outside of ... your home system"): only the scorer's own home is out.
    planets = {"centauri": "p1"}
    assert _progress(
        _state(
            [_system("102", "115", planets=planets)],
            homes={"p1": "102"},
        ),
        pax_registry, "expand_borders",
    ) == 0
    assert _progress(
        _state(
            [_system("102", "115", planets=planets)],
            homes={"p2": "102"},
        ),
        pax_registry, "expand_borders",
    ) == 1


@pax_ruling("C_objectives/objectives/3")
def test_fracture_is_ordinary_except_where_the_card_excludes_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """Command an Armada has no Fracture exclusion: the system counts as ordinary (and is edge)."""
    state = _state([_system("frac1", "19", _units("cruiser", 9))], fracture=True)
    grid = grid_from_state(state, pax_registry)
    assert grid.is_edge("frac1")  # at the board edge, yet ordinary for this card
    assert _progress(state, pax_registry, "command_armada") == 9
    assert _progress(state, pax_registry, "control_borderlands") == 0  # "non-Fracture" card


@pax_ruling("C_objectives/objectives/4")
def test_space_dock_ii_treated_home_planet_is_still_outside_home(
    bound_pax: StaticDataRegistry,
) -> None:
    """The PAX Space Dock II treats its planet as home, but scoring reads the true home only."""
    state = _state(
        [_system("102", "19", planets={"wellon": "p1"})],
        homes={"p1": "101"},
        techs=("sd2",),
    )
    state.systems["102"].planet_units["wellon"] = {"p1": {"spacedock": 1}}
    state.active_player_id = "p1"
    assert board_graph.treated_home_planets(state, bound_pax, "p1") == {"wellon"}
    assert board_graph.home_positions_by_player(state, bound_pax)["p1"] == ["101"]
    assert _progress(state, bound_pax, "expand_borders") == 1  # wellon counts as outside home


@pax_ruling("C_objectives/objectives/5")
def test_tyrants_lament_is_a_ship_but_never_a_flagship(
    bound_pax: StaticDataRegistry,
) -> None:
    """Flagship-naming objectives ignore the Tyrant; ship-naming ones count it."""
    def board(unit: str) -> GameState:
        return _state(
            [
                _system("101", "19", {"p1": {unit: 1}}),
                _system("000", "18"),
                _system("102", "19", {"p2": {"cruiser": 1}}),
                _system("106", "19", {"p3": {"cruiser": 1}}),
            ]
        )

    assert _progress(board("tyrantslament"), bound_pax, "engineer_marvel") == 0
    for flagship_like in ("flagship", "warsun"):
        assert _progress(board(flagship_like), bound_pax, "engineer_marvel") == 2, flagship_like
    # Unveil Flagship (event secret): the relic plus 3 fighters is not a flagship offer.
    state = _secret_state([_secret_system("000")], phase=Phase.ACTION, secret="uf")
    state.systems["000"].space_units["p1"] = {"tyrantslament": 1, "fighter": 3}
    _secret_combat_end(state)
    assert _secret_claims(state) == []
    # ...but as a (non-fighter) ship it does count for Demonstrate Your Power.
    state = _secret_state([_secret_system("000")], phase=Phase.ACTION, secret="dyp")
    state.systems["000"].space_units["p1"] = {"cruiser": 4, "tyrantslament": 1}
    _secret_combat_end(state)
    assert _secret_claims(state) == ["dyp"]


@pax_ruling("C_objectives/adapt-new-strategies/1")
def test_ans_counts_a_valefar_copy_while_it_copies(bound_pax: StaticDataRegistry) -> None:
    """Assimilate a faction technology: it counts; releasing the copy loses the count."""
    state = _secret_state(
        [_secret_system("101", planets={"faunus": "p1", "tinnes": "p1"})],
        homes={"p1": "000"},
        techs=("vax", "pfa"),
    )
    assert _secret_progress(state, bound_pax, "ans") == 1  # only pfa is an owned faction tech
    technology.assimilate(state, "p1", "vax", "bio")  # copies Arborec's BIOTIC technology
    assert _secret_progress(state, bound_pax, "ans") == 2
    technology.release_assimilated(state, "p1", "vax")
    assert _secret_progress(state, bound_pax, "ans") == 1


@pax_ruling("C_objectives/adapt-new-strategies/2")
def test_ans_specialty_must_match_a_faction_technology_colour(
    bound_pax: StaticDataRegistry,
) -> None:
    """A copied technology keeps the colour of the card it copies (BIOTIC faunus matches bio)."""
    planets = {"faunus": "p1", "meer": "p1"}  # biotic + warfare specialties
    unmatched = _secret_state(
        [_secret_system("101", planets=planets)], homes={"p1": "000"}, techs=("bio", "pfa")
    )
    assert _secret_progress(unmatched, bound_pax, "ans") == 1  # meer's warfare matches nothing
    copied = _secret_state(
        [_secret_system("101", planets=planets)], homes={"p1": "000"}, techs=("vax", "nes")
    )
    technology.assimilate(copied, "p1", "vax", "bio")  # nes is WARFARE; the copy adds BIOTIC
    assert _secret_progress(copied, bound_pax, "ans") == 2


@pax_ruling("C_objectives/adapt-new-strategies/3")
def test_ans_unit_upgrade_technologies_never_match_a_specialty(
    bound_pax: StaticDataRegistry,
) -> None:
    """A unit upgrade has no colour: adding Cruiser II changes nothing for ANS."""

    def board(techs: tuple[str, ...]) -> GameState:
        return _secret_state(
            [_secret_system("101", planets={"faunus": "p1", "meer": "p1"})],
            homes={"p1": "000"},
            techs=techs,
        )

    assert _secret_progress(board(("bio", "pfa")), bound_pax, "ans") == 1
    assert _secret_progress(board(("bio", "pfa", "cr2")), bound_pax, "ans") == 1


@pax_ruling("C_objectives/amass-wealth/1")
def test_amass_wealth_is_spent_in_the_status_phase_with_trade_goods(
    pax_registry: StaticDataRegistry,
) -> None:
    """Scored through the status-phase step; trade goods may pay as influence or resources."""
    state = _state([_system("101", "19", planets={"centauri": "p1"})])
    state.players["p1"].trade_goods = 15
    state.objectives.revealed = ["amass_wealth"]
    assert state.phase is Phase.STATUS and state.status is not None
    out = status_phase.score_objective(
        state, pax_registry, grid_from_state(state, pax_registry),
        "p1", "public", "amass_wealth",
        payment=objective_payment.ObjectivePayment(trade_goods=15),
    )
    assert out.players["p1"].trade_goods == 0  # 15 TG paid the whole 5+5+5
    assert out.players["p1"].exhausted_planets == []
    assert "p1" in (out.status.scored_public if out.status else [])


@pax_ruling("C_objectives/become-a-legend/1")
def test_become_legend_one_unit_of_any_kind_is_enough(
    pax_registry: StaticDataRegistry,
) -> None:
    for unit in ("cruiser", "infantry", "spacedock"):
        state = _state([_system("101", "43", {"p1": {unit: 1}})])
        assert _progress(state, pax_registry, "become_legend") == 1, unit


@pax_ruling("C_objectives/become-a-legend/7")
def test_become_legend_other_players_units_disqualify_the_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX 1.1 (P20): a system holding another player's unit counts for neither player."""
    state = _state(
        [
            _system(
                "101", "97",
                {"p1": {"cruiser": 1}, "p2": {"infantry": 1}},
                planets={"faunus": "p3"},
            )
        ]
    )
    grid = grid_from_state(state, pax_registry)
    assert objective_progress.progress(state, pax_registry, grid, "p1", "become_legend") == 0
    assert objective_progress.progress(state, pax_registry, grid, "p2", "become_legend") == 0


@pax_ruling("C_objectives/become-a-legend/3")
def test_become_legend_legendary_and_anomaly_count_the_system_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """One system with both an anomaly and a legendary planet (Mirage added / Nano-Forge) is one."""
    mirage = _system("101", "43", {"p1": {"cruiser": 1}})
    mirage.added_planets = ["mirage"]
    assert _progress(_state([mirage]), pax_registry, "become_legend") == 1
    nano = _system("101", "43", {"p1": {"cruiser": 1}})
    nano.added_planets = ["wellon"]
    state = _state([nano])
    state.planet_attachments = {"wellon": ["nanoforge"]}
    assert _progress(state, pax_registry, "become_legend") == 1


@pax_ruling("C_objectives/become-a-legend/4", "C_objectives/brave-the-void/1")
def test_a_dimensional_tear_system_is_an_anomaly(bound_pax: StaticDataRegistry) -> None:
    """A Vuil'raith Dimensional Tear (its dock) makes the system a gravity rift anomaly."""
    state = _state(
        [_system("101", "19", {"p1": {"cruiser": 1, "spacedock": 1}})],
        homes={"p1": "000"},
    )
    state.players["p1"].faction = "cabal"
    grid = grid_from_state(state, bound_pax)
    assert grid.anomalies_at("101")  # the tear is an anomaly on the map layer
    assert _progress(state, bound_pax, "become_legend") == 1
    bare = _state(
        [_system("101", "19", {"p1": {"cruiser": 1, "spacedock": 1}})],
        homes={"p1": "000"},
    )
    assert _progress(bare, bound_pax, "become_legend") == 0
    # Brave the Void scores in that same tear system (space combat, 3 ground forces in space).
    event = _secret_state([_secret_system("000")], phase=Phase.ACTION, secret="btv")
    event.players["p2"].faction = "cabal"
    event.systems["000"].space_units["p1"] = {"infantry": 3}
    event.systems["000"].space_units["p2"] = {"spacedock": 1}
    _secret_combat_end(event, grid=grid_from_state(event, bound_pax))
    assert _secret_claims(event) == ["btv"]


@pax_ruling("C_objectives/become-a-legend/5")
def test_become_legend_excludes_mecatol_and_every_home(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system("000", "18", _units("cruiser", 1)),  # Mecatol Rex: never counts
            _system("101", "43", _units("cruiser", 1)),  # anomaly in p1's home
            _system("102", "43", _units("cruiser", 1)),  # anomaly in p2's home
            _system("103", "43", _units("cruiser", 1)),  # anomaly in an eliminated home
            _system("104", "43", _units("cruiser", 1)),  # the only qualifying system
        ],
        homes={"p1": "101", "p2": "102"},
    )
    state.eliminated_players = [EliminatedPlayer(player_id="p9", home_position="103")]
    assert _progress(state, pax_registry, "become_legend") == 1


@pax_ruling("C_objectives/become-a-legend/6")
def test_become_legend_counts_mecatol_while_affirmation_is_for(
    bound_pax: StaticDataRegistry,
) -> None:
    systems = [_system("000", "18", _units("cruiser", 1))]
    assert _progress(_state(systems), bound_pax, "become_legend") == 0
    for_law = _state(systems)
    for_law.decks.agenda_laws = {"absol_affirmation": "for"}
    assert _progress(for_law, bound_pax, "become_legend") == 1
    home = _state(systems, homes={"p2": "000"})
    home.decks.agenda_laws = {"absol_affirmation": "for"}
    assert _progress(home, bound_pax, "become_legend") == 0  # still a home system: excluded


@pax_ruling("C_objectives/become-the-gatekeeper/1")
def test_btgk_only_ships_count(pax_registry: StaticDataRegistry) -> None:
    def board(alpha_units: dict[str, int]) -> GameState:
        return _secret_state(
            [
                _secret_system("101", {"p1": alpha_units}, wormholes=("ALPHA",)),
                _secret_system("102", {"p1": {"cruiser": 1}}, wormholes=("BETA",)),
            ],
            homes={"p1": "000"},
        )

    assert _secret_progress(board({"cruiser": 1}), pax_registry, "btgk") == 2
    assert _secret_progress(board({"infantry": 1}), pax_registry, "btgk") == 1
    assert _secret_progress(board({"spacedock": 1}), pax_registry, "btgk") == 1


@pax_ruling("C_objectives/become-the-gatekeeper/2")
def test_btgk_quantum_entanglement_does_not_replace_the_second_ship(
    bound_pax: StaticDataRegistry,
) -> None:
    """Alpha and beta are adjacent (the Creuss wormhole link), yet a ship must sit in each."""
    state = _secret_state(
        [
            _secret_system("101", _units("cruiser", 1), wormholes=("ALPHA",)),
            _secret_system("401", wormholes=("BETA",)),
        ],
        homes={"p1": "000"},
    )
    state.players["p1"].faction = "ghost"
    grid = grid_from_state(state, bound_pax)
    # Quantum Entanglement treats the alpha and beta systems as adjacent for the Creuss...
    assert "401" in board_graph.extra_adjacent_for_player(state, "p1", "101", grid)
    # ...but adjacency alone earns nothing: a ship must actually sit in the beta system.
    assert _secret_progress(state, bound_pax, "btgk") == 1


@pax_ruling("C_objectives/become-the-gatekeeper/3")
def test_btgk_alpha_and_beta_must_be_different_systems(pax_registry: StaticDataRegistry) -> None:
    """Ships only in the Wormhole Nexus (both wormholes, one system) do not qualify."""
    nexus = _secret_state(
        [_secret_system("101", _units("cruiser", 1), wormholes=("ALPHA", "BETA"))],
        homes={"p1": "000"},
    )
    assert _secret_progress(nexus, pax_registry, "btgk") == 1
    split = _secret_state(
        [
            _secret_system("101", _units("cruiser", 1), wormholes=("ALPHA",)),
            _secret_system("102", _units("cruiser", 1), wormholes=("BETA",)),
        ],
        homes={"p1": "000"},
    )
    assert _secret_progress(split, pax_registry, "btgk") == 2


@pax_ruling("C_objectives/brave-the-void/2")
def test_btv_needs_a_won_space_combat_and_three_ground_forces(
    bound_pax: StaticDataRegistry,
) -> None:
    def board() -> GameState:
        state = _secret_state([_secret_system("000")], phase=Phase.ACTION, secret="btv")
        state.systems["000"].space_units["p1"] = {"infantry": 3}
        return state

    met = board()
    _secret_combat_end(met, grid=_anomaly_grid())
    assert _secret_claims(met) == ["btv"]
    lost = board()
    _secret_combat_end(lost, winner="p2", grid=_anomaly_grid())
    assert _secret_claims(lost) == []
    ground = board()
    _secret_combat_end(ground, kind="ground", grid=_anomaly_grid())
    assert _secret_claims(ground) == []
    few = _secret_state([_secret_system("000")], phase=Phase.ACTION, secret="btv")
    few.systems["000"].space_units["p1"] = {"infantry": 2}
    _secret_combat_end(few, grid=_anomaly_grid())
    assert _secret_claims(few) == []


@pax_ruling("C_objectives/brave-the-void/3")
def test_btv_a_neutral_force_is_not_a_player(bound_pax: StaticDataRegistry) -> None:
    state = _secret_state([_secret_system("000")], phase=Phase.ACTION, secret="btv")
    state.systems["000"].space_units["p1"] = {"infantry": 3}
    _secret_combat_end(state, defender=NEUTRAL_PLAYER_ID, grid=_anomaly_grid())
    assert _secret_claims(state) == []


@pax_ruling("C_objectives/centralize-galactic-trade/1")
def test_centralize_trade_spends_trade_goods_in_the_status_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state([_system("101", "19")])
    state.players["p1"].trade_goods = 15
    state.objectives.revealed = ["centralize_trade"]
    assert _progress(state, pax_registry, "centralize_trade") == 15
    out = status_phase.score_objective(
        state, pax_registry, grid_from_state(state, pax_registry),
        "p1", "public", "centralize_trade",
    )
    assert out.players["p1"].trade_goods == 0
    assert "p1" in (out.status.scored_public if out.status else [])


@pax_ruling("C_objectives/control-the-borderlands/1")
def test_control_borderlands_one_unit_of_any_kind_and_shared_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system("101", "43", {"p1": {"cruiser": 1}}),
            _system("201", "43", {"p1": {"infantry": 1}}),
            _system("301", "43", {"p1": {"spacedock": 1}}),
            _system("401", "43", {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}}),
        ]
    )
    grid = grid_from_state(state, pax_registry)
    # PAX 1.1: the shared system 401 counts for neither player (P20).
    assert objective_progress.progress(state, pax_registry, grid, "p1", "control_borderlands") == 3
    assert objective_progress.progress(state, pax_registry, grid, "p2", "control_borderlands") == 0


@pax_ruling("C_objectives/control-the-borderlands/2", "C_objectives/control-the-borderlands/7")
def test_control_borderlands_homes_gate_and_nexus_on_the_edge(
    pax_registry: StaticDataRegistry,
) -> None:
    """Another player's home counts; the Creuss Gate is no home; Nexus/Creuss home are edge."""
    units = {"p1": {"cruiser": 1}}
    state = _state(
        [
            _system("101", "43", units),  # p2's home system: counts for p1
            _system("102", "17", units),  # the Creuss Gate tile: not a home system
            SystemState(position="tl", system_id="82b", space_units=units),  # Wormhole Nexus
            SystemState(position="tr", system_id="51", space_units=units),  # Creuss home
        ],
        homes={"p2": "101"},
    )
    state.players["p1"].faction = "ghost"  # the Creuss: true home is tile 51, not the gate
    grid = grid_from_state(state, pax_registry)
    grid.place_system("tl", "82b", hex_override=OFF_BOARD_HEX["tl"])
    grid.place_system("tr", "51", hex_override=OFF_BOARD_HEX["tr"])
    grid.build_edges()
    assert grid.is_edge("tl") and grid.is_edge("tr")  # both lie on the board edge
    # Gate, Nexus, another home and p1's own Creuss home ("tr") all count (PAX 1.1 own home).
    assert (
        objective_progress.progress(state, pax_registry, grid, "p1", "control_borderlands") == 4
    )


@pax_ruling("C_objectives/control-the-borderlands/3")
def test_control_borderlands_hyperlane_edges_and_designated_ring_three(
    pax_registry: StaticDataRegistry,
) -> None:
    """A side touching only a hyperlane tile is no edge; the alternate setup designates Ring 3."""
    coords = load_positions()

    def hyperlane_grid() -> HexGrid:
        grid = HexGrid()
        grid.place_system("000", "19", hex_override=coords["000"])
        for position in ("101", "102", "103", "104", "105", "106"):
            grid.place_system(position, "83a", hex_override=coords[position])
        grid.build_edges()
        return grid

    centre = _state([_system("000", "19", _units("cruiser", 1))])
    grid = hyperlane_grid()
    assert not grid.is_edge("000")
    assert objective_progress.progress(centre, pax_registry, grid, "p1", "control_borderlands") == 0
    # Designated edge (7/8-player alternate setup): only Ring 3 (and homes/specials) are edge.
    board = _state(
        [
            _system("101", "43", _units("cruiser", 1)),  # Ring 1: geometric edge, not designated
            _system("301", "43", _units("cruiser", 1)),  # Ring 3: designated edge
        ]
    )
    assert _progress(board, pax_registry, "control_borderlands") == 2  # geometric edge
    board.board_edge_ring = 3
    assert _progress(board, pax_registry, "control_borderlands") == 1


@pax_ruling("C_objectives/control-the-borderlands/4")
def test_control_borderlands_ruling_excludes_fracture_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in [*_EDGE, "102"]]
    systems.append(_system("frac1", "43", _units("cruiser", 1)))
    state = _state(systems, fracture=True)
    assert _progress(state, pax_registry, "control_borderlands") == 6  # not 7


@pax_ruling("C_objectives/demonstrate-your-power/1")
def test_dyp_counts_units_that_are_ships_only_for_this_combat(
    bound_pax: StaticDataRegistry,
) -> None:
    """The Alastor's chosen ground forces and a Z-Grav Eidolon mech both count as ships."""
    alastor = _secret_state([_secret_system("000")], phase=Phase.ACTION, secret="dyp")
    alastor.systems["000"].space_units["p1"] = {"cruiser": 3, "infantry": 2}
    combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2", step=CombatStep.ROLL,
        ground_as_ships={"p1": {"infantry": 2}},
    )
    alastor.active_combat = combat
    objective_events.on_combat_end(alastor, HexGrid(), combat, "p1")
    assert _secret_claims(alastor) == ["dyp"]
    eidolon = _secret_state([_secret_system("000")], phase=Phase.ACTION, secret="dyp")
    eidolon.players["p1"].faction = "naaz"
    eidolon.systems["000"].space_units["p1"] = {"cruiser": 4, "mech": 1}
    eidolon.active_system = "000"
    _secret_combat_end(eidolon)
    assert _secret_claims(eidolon) == ["dyp"]


@pax_ruling("C_objectives/demonstrate-your-power/2")
def test_dyp_needs_the_win_against_a_player_and_five_non_fighters(
    bound_pax: StaticDataRegistry,
) -> None:
    def board(ships: dict[str, int]) -> GameState:
        state = _secret_state([_secret_system("000")], phase=Phase.ACTION, secret="dyp")
        state.systems["000"].space_units["p1"] = ships
        return state

    met = board({"cruiser": 5})
    _secret_combat_end(met)
    assert _secret_claims(met) == ["dyp"]
    few = board({"cruiser": 4, "fighter": 5})  # fighters never count towards the five
    _secret_combat_end(few)
    assert _secret_claims(few) == []
    lost = board({"cruiser": 5})
    _secret_combat_end(lost, winner="p2")
    assert _secret_claims(lost) == []
    neutral = board({"cruiser": 5})
    _secret_combat_end(neutral, defender=NEUTRAL_PLAYER_ID)
    assert _secret_claims(neutral) == []


@pax_ruling("C_objectives/demonstrate-your-power/3")
def test_dyp_one_objective_per_combat_closes_the_other(bound_pax: StaticDataRegistry) -> None:
    """Two objectives met in one combat are both offered; scoring one closes the other."""
    state = _secret_state([_secret_system("000", system_id="42")], phase=Phase.ACTION)
    state.players["p1"].private.secret_objectives = ["dyp", "btv"]
    state.systems["000"].space_units["p1"] = {"cruiser": 5, "infantry": 3}
    _secret_combat_end(state, grid=grid_from_state(state, bound_pax))
    assert sorted(objective_events.claimable(state, bound_pax, "p1")) == ["btv", "dyp"]
    scored = objective_events.claim(state, bound_pax, "p1", "dyp")
    assert scored.players["p1"].victory_points == 1
    assert objective_events.claimable(scored, bound_pax, "p1") == []
    with pytest.raises(ValueError, match="already scored an objective during or after this combat"):
        objective_events.claim(scored, bound_pax, "p1", "btv")


@pax_ruling("C_objectives/develop-weaponry/1")
def test_develop_needs_two_neighbours_beaten_strictly(pax_registry: StaticDataRegistry) -> None:
    met = _met("develop")  # p1: 4 cruisers; each neighbour: 1
    assert _progress(met, pax_registry, "develop") == 2
    beaten_once = _almost("develop")  # p1: 3; p2: 4 (not beaten); p3: 1
    assert _progress(beaten_once, pax_registry, "develop") == 1
    equal = _state(
        [
            _system("102", "19", _units("cruiser", 3)),
            _system("103", "19", {"p2": {"cruiser": 3}}),  # equal is not strictly fewer
            _system("101", "19", {"p3": {"cruiser": 1}}),
        ]
    )
    assert _progress(equal, pax_registry, "develop") == 1


@pax_ruling("C_objectives/develop-weaponry/2")
def test_develop_counts_non_fighters_on_the_whole_board_including_home(
    pax_registry: StaticDataRegistry,
) -> None:
    """Ships in the home system count; fighters anywhere do not."""
    state = _state(
        [
            _system("102", "19", _units("cruiser", 4)),  # p1's home system
            _system("103", "19", {"p2": {"cruiser": 1, "fighter": 10}}),
            _system("101", "19", {"p3": {"fighter": 10}}),
        ],
        homes={"p1": "102"},
    )
    assert _progress(state, pax_registry, "develop") == 2


@pax_ruling("C_objectives/dictate-policy/1")
def test_dictate_policy_is_offered_before_the_riders(
    bound_pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The claim exists when rider handling begins (``agenda_riders.withhold``), i.e. after the
    law ("For" recorded) and before any rider is collected or resolved."""
    from src.core import agenda_phase, agenda_riders  # noqa: PLC0415 - spy target module

    state = _dp_agenda_state(bound_pax)
    seen: dict[str, list[str]] = {}
    original = agenda_riders.withhold

    def spy(work: GameState, registry: StaticDataRegistry) -> object:
        seen["claims"] = [
            c.objective for c in work.players["p1"].private.claimable_objectives
        ]
        return original(work, registry)

    monkeypatch.setattr(agenda_riders, "withhold", spy)
    agenda_phase._resolve(state, bound_pax, "for", by_speaker=True)  # noqa: SLF001
    assert seen["claims"] == ["dp"]
    assert "conventions" in state.decks.agenda_laws  # the law itself resolved first


@pax_ruling("C_objectives/dictate-policy/2")
def test_dictate_policy_needs_a_for_outcome_of_the_third_law(
    bound_pax: StaticDataRegistry,
) -> None:
    def board(laws: dict[str, str], for_outcome: bool) -> list[str]:
        state = _secret_state(
            [SystemState(position="000", system_id="19")], phase=Phase.ACTION, secret="dp"
        )
        state.decks.agenda_laws = laws
        objective_events.on_laws_changed(state, for_outcome=for_outcome)
        return _secret_claims(state)

    three_for = {"a": "for", "b": "for", "c": "for"}
    assert board(three_for, True) == ["dp"]
    assert board(three_for, False) == []  # an "Against" outcome never counts
    assert board({"a": "for", "b": "for"}, True) == []  # only two laws in play


@pax_ruling("C_objectives/dictate-policy/3")
def test_dictate_policy_has_no_agenda_start_offer(bound_pax: StaticDataRegistry) -> None:
    state = _secret_state(
        [SystemState(position="000", system_id="19")], phase=Phase.ACTION, secret="dp"
    )
    state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
    objective_events.on_laws_changed(state)  # agenda start: PAX Dictate Policy stays silent
    assert _secret_claims(state) == []


@pax_ruling("C_objectives/diversify-research/1")
def test_diversify_specialty_planet_is_a_fourth_distinct_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """Three trait planets whose only specialty sits on one of them do not meet the card."""
    three = _state(
        [_system("102", "115", planets={"centauri": "p1", "abyz": "p1", "wellon": "p1"})]
    )  # cultural + hazardous + industrial(with the only specialty: wellon, CYBERNETIC)
    assert _progress(three, pax_registry, "diversify") == 3
    four = _state(
        [
            _system(
                "102", "115",
                planets={
                    "centauri": "p1", "abyz": "p1", "wellon": "p1", "arinam": "p1",
                },
            )
        ]
    )  # arinam supplies INDUSTRIAL, freeing wellon as the fourth (specialty) planet
    assert _progress(four, pax_registry, "diversify") == 4


@pax_ruling("C_objectives/diversify-research/2")
def test_diversify_planets_must_be_controlled_and_readied(pax_registry: StaticDataRegistry) -> None:
    planets = {"centauri": "p1", "abyz": "p1", "accoen": "p1", "meharxull": "p1"}
    exhausted = _state([_system("102", "115", planets=planets)])
    exhausted.players["p1"].exhausted_planets = ["meharxull"]  # the specialty planet is spent
    assert _progress(exhausted, pax_registry, "diversify") < 4
    # A coexisting player does not control the planet for this card (cannot exhaust it).
    coexisting = _state(
        [_system("102", "115", planets={**planets, "centauri": "p2"})]
    )
    coexisting.systems["102"].planet_units["centauri"] = {"p1": {"infantry": 1}}
    assert _progress(coexisting, pax_registry, "diversify") < 4
    # Ocean (and relic) pseudo-planets are never in the ready-planet pool Diversify reads.
    ocean = _state(
        [_system("102", "115", planets={"centauri": "p1", "abyz": "p1", "meharxull": "p1"})]
    )
    ocean.players["p1"].ocean_cards = ["ocean1"]
    pool = objective_progress.controlled_ready_planets(ocean, pax_registry, "p1")
    assert pool == ["abyz", "centauri", "meharxull"]
    assert _progress(ocean, pax_registry, "diversify") < 4


@pax_ruling("C_objectives/diversify-research/3")
def test_diversify_a_planet_keeps_its_traits_from_attachments(
    pax_registry: StaticDataRegistry,
) -> None:
    """Terraform gives the traitless Nestphar every trait, completing the three-trait set."""
    planets = {"centauri": "p1", "abyz": "p1", "nestphar": "p1", "meharxull": "p1"}
    bare = _state([_system("102", "115", planets=planets)])
    assert _progress(bare, pax_registry, "diversify") == 2
    attached = _state([_system("102", "115", planets=planets)])
    attached.planet_attachments = {"nestphar": ["terraform"]}
    assert "INDUSTRIAL" in objective_progress.planet_traits(attached, pax_registry, "nestphar")
    assert _progress(attached, pax_registry, "diversify") == 4


@pax_ruling("C_objectives/diversify-research/4")
def test_diversify_payment_exhausts_exactly_the_four_chosen_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """Scoring exhausts precisely the planned four; a non-fitting explicit choice is refused."""
    state = _state(
        [
            _system(
                "102", "115",
                planets={
                    "centauri": "p1", "abyz": "p1", "accoen": "p1",
                    "meharxull": "p1", "arinam": "p1",
                },
            )
        ],
        techs=("nm", "dxa", "amd", "gd"),
    )
    state.objectives.revealed = ["diversify"]
    state.status = StatusPhaseState()
    paid = objectives.score_public(
        state, pax_registry, grid_from_state(state, pax_registry), "p1", "diversify"
    )
    assert sorted(paid.players["p1"].exhausted_planets) == [
        "abyz", "accoen", "centauri", "meharxull",
    ]
    bad = objective_payment.ObjectivePayment(
        planets=["centauri", "abyz", "accoen", "arinam"]  # arinam has no specialty
    )
    with pytest.raises(ValueError, match="technology specialty"):
        objective_payment.pay_for_objective(
            state, pax_registry, grid_from_state(state, pax_registry), "p1",
            "diversify", bad,
        )


@pax_ruling("C_objectives/engineer-a-marvel/1")
def test_engineer_marvel_adjacent_to_mecatol_or_another_home(
    pax_registry: StaticDataRegistry,
) -> None:
    """Flagship/war sun next to Mecatol or another (even eliminated) player's home counts."""
    mecatol = _state(
        [
            _system("101", "19", {"p1": {"flagship": 1}}),
            _system("000", "18"),
            _system("102", "19", {"p2": {"cruiser": 1}}),
            _system("106", "19", {"p3": {"cruiser": 1}}),
        ]
    )
    assert _progress(mecatol, pax_registry, "engineer_marvel") == 2
    warsun_home = _state(
        [
            _system("101", "19", {"p1": {"warsun": 1}}),
            _system("102", "19", {"p2": {"cruiser": 1}}),
            _system("106", "19", {"p3": {"cruiser": 1}}),
        ],
        homes={"p2": "102"},
    )
    assert _progress(warsun_home, pax_registry, "engineer_marvel") == 2
    own_home = _state(
        [
            _system("101", "19", {"p1": {"flagship": 1}}),
            _system("102", "19", {"p2": {"cruiser": 1}}),
            _system("106", "19", {"p3": {"cruiser": 1}}),
        ],
        homes={"p1": "102"},
    )
    assert _progress(own_home, pax_registry, "engineer_marvel") == 0
    far = _state(
        [
            _system("301", "19", {"p1": {"flagship": 1}}),
            _system("201", "19", {"p2": {"cruiser": 1}}),
            _system("302", "19", {"p3": {"cruiser": 1}}),
            _system("000", "18"),
        ]
    )
    assert _progress(far, pax_registry, "engineer_marvel") == 0


@pax_ruling("C_objectives/engineer-a-marvel/2", "C_objectives/objectives/6")
def test_engineer_marvel_needs_two_neighbours_strictly_beaten(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX 1.1 (P21/U4): strictly above each of 2 neighbors; fewer than 2 is not scorable."""
    one_neighbour = _state(
        [
            _system("101", "19", {"p1": {"flagship": 1}}),
            _system("000", "18"),
            _system("102", "19", {"p2": {"cruiser": 1}}),
        ]
    )
    value, threshold, scoreable = objective_progress.evaluate(
        one_neighbour,
        pax_registry,
        grid_from_state(one_neighbour, pax_registry),
        "p1",
        "engineer_marvel",
    )
    assert value == 1 and threshold == 2
    assert scoreable is False  # fewer than 2 neighbors is not scorable (U4)
    tie = _almost("engineer_marvel")
    value, threshold, scoreable = objective_progress.evaluate(
        tie,
        pax_registry,
        grid_from_state(tie, pax_registry),
        "p1",
        "engineer_marvel",
    )
    assert value == 1 and threshold == 2
    assert scoreable is False  # a tie with a neighbor is not a win
    met = _met("engineer_marvel")
    assert _progress(met, pax_registry, "engineer_marvel") == 2
    assert objective_progress.evaluate(
        met, pax_registry, grid_from_state(met, pax_registry), "p1", "engineer_marvel"
    )[2]


@pax_ruling(
    "C_objectives/objectives/7",
    "C_objectives/make-history/6",
    "C_objectives/control-the-borderlands/6",
    "C_objectives/populate-the-outer-rim/7",
)
@pytest.mark.parametrize(
    "objective_id", ["become_legend", "make_history", "control_borderlands", "outer_rim"]
)
@pytest.mark.parametrize(
    "blocker",
    [
        {"space_units": {"p2": {"cruiser": 1}}},
        {
            "planet_owners": {"centauri": "p1"},
            "planet_units": {"centauri": {"p2": {"infantry": 1}}},
        },
        {
            "planet_owners": {"centauri": "p1"},
            "planet_units": {"centauri": {"p2": {"pds": 1}}},
        },
        {
            "planet_owners": {"centauri": "p1"},
            "planet_units": {
                "centauri": {"p1": {"infantry": 1}, "p2": {"infantry": 1}}
            },
        },
    ],
    ids=["ship", "ground", "structure", "coexisting"],
)
def test_other_players_units_disqualify_a_counted_system(
    objective_id: str, blocker: dict[str, Any], pax_registry: StaticDataRegistry
) -> None:
    clean = _state([_system("101", "43", _units("cruiser", 1))])
    assert _progress(clean, pax_registry, objective_id) == 1, objective_id
    state = _state(
        [
            SystemState(
                position="101",
                system_id="43",
                space_units=dict(blocker.get("space_units", {"p1": {"cruiser": 1}})),
                planet_owners=dict(blocker.get("planet_owners", {})),
                planet_units=dict(blocker.get("planet_units", {})),
            )
        ]
    )
    assert _progress(state, pax_registry, objective_id) == 0, (objective_id, blocker)
