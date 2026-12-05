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

import pytest

from src.core import card_amounts, objective_payment, objective_progress, objectives
from src.core.game_state import (
    EliminatedPlayer,
    GameState,
    ObjectivesState,
    Phase,
    PlayerState,
    StatusPhaseState,
    SystemState,
)
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, run_pax_case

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
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:5]]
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
    systems.append(
        _system("401", "43", {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    )
    return _state(systems)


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
    "control_borderlands": 5,
    "deep_space": 3,
    "develop": 2,
    "diversify": 4,
    "engineer_marvel": 1,
    "expand_borders": 7,
    "intimidate": 2,
    "make_history": 3,
    "master_science": 1,
    "outer_rim": 3,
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
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:5]])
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
        return _state([_system("101", "19", {"p1": {"flagship": 1}}), _system("000", "18")])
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
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:3]])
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
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:4]])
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
        # Flagship sits IN Mecatol Rex: not adjacent to it, and no other home is around.
        return _state([_system("000", "18", {"p1": {"flagship": 1}})])
    if objective_id == "expand_borders":
        return _state(
            [_system("101", "115", planets={planet: "p1" for planet in _PLANETS[:6]})]
        )
    if objective_id == "intimidate":
        return _state(
            [_system("000", "18"), _system("101", "43", _units("cruiser", 1))]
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
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:2]])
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
        return _state([_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:3]])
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
        return _state([_system("000", "18")])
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


def test_control_borderlands_excludes_fracture_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    systems = [_system(pos, "43", _units("cruiser", 1)) for pos in _EDGE[:5]]
    systems.append(_system("frac1", "43", _units("cruiser", 1)))
    state = _state(systems, fracture=True)
    assert _progress(state, pax_registry, "control_borderlands") == 5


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
    state = _state([_system("103", "19", {"p1": {"flagship": 1}}), _system("104", "19")])
    state.eliminated_players = [EliminatedPlayer(player_id="p9", home_position="104")]
    grid = grid_from_state(state, pax_registry)
    assert grid.are_adjacent("103", "104")
    value = objective_progress.progress(
        state, pax_registry, grid, "p1", "engineer_marvel"
    )
    assert value == 1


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
