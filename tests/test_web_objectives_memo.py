"""T-0809: one objective evaluation per (player, objective) per web-data build."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

import pytest

from src.api import web_data, web_points
from src.core import objective_progress, objectives
from src.core.game_state import (
    GameState,
    ObjectivesState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.map_string import mecatol_system_id
from src.core.registry import StaticDataRegistry

ObjectiveEval = Callable[
    [GameState, StaticDataRegistry, HexGrid, str, str], tuple[int | None, int, bool]
]


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _midgame_fixture(registry: StaticDataRegistry) -> tuple[HexGrid, GameState]:
    """8 players, 10 revealed objectives, status phase, home planets controlled."""
    grid = HexGrid()
    home_positions = ["101", "102", "103", "104", "105", "106", "201", "202"]
    center = registry.systems[mecatol_system_id(registry)]
    grid.place_system(
        "000", center.id, wormholes=list(center.wormholes), anomalies=set(center.anomalies)
    )
    factions = [
        registry.factions[fid]
        for fid in sorted(registry.factions)
        if registry.factions[fid].home_system in registry.systems
        and registry.factions[fid].home_planets
    ][:8]
    for pos, faction in zip(home_positions, factions, strict=True):
        assert faction.home_system is not None
        system_def = registry.systems[faction.home_system]
        grid.place_system(
            pos,
            system_def.id,
            wormholes=list(system_def.wormholes),
            anomalies=set(system_def.anomalies),
        )
    grid.build_edges()
    colors = ["red", "blue", "green", "yellow", "purple", "orange", "pink", "teal"]
    players: dict[str, PlayerState] = {}
    for i, faction in enumerate(factions):
        pid = f"p{i + 1}"
        players[pid] = PlayerState(
            player_id=pid,
            color=colors[i],
            faction=faction.id,
            strategy_cards=[i + 1],
            home_position=home_positions[i],
            trade_goods=2 + i,
            victory_points=i % 4,
        )
    stage1 = objectives.deck_card_ids(registry, "public_stage_1_objective")
    stage2 = objectives.deck_card_ids(registry, "public_stage_2_objective")
    secrets = objectives.deck_card_ids(registry, "secret_objective")
    for i, pid in enumerate(players):
        players[pid].private.secret_objectives = [secrets[i]]
    home_owner = {pos: f"p{i + 1}" for i, pos in enumerate(home_positions)}
    systems: dict[str, SystemState] = {}
    for idx, pos in enumerate(sorted(grid.positions)):
        sid = grid.system_id_at(pos)
        definition = registry.systems.get(sid)
        planets = list(definition.planets) if definition is not None else []
        owners = {
            planet: (
                home_owner[pos]
                if pos in home_owner
                else "p1" if pos == "000" else f"p{((idx + j) % 8) + 1}"
            )
            for j, planet in enumerate(planets)
        }
        systems[pos] = SystemState(
            position=pos,
            system_id=sid,
            planet_owners=owners,
            space_units={f"p{((idx + 2) % 8) + 1}": {"cruiser": 2, "destroyer": 1}},
            planet_units={
                planet: {owner: {"infantry": 1, "pds": 1}} for planet, owner in owners.items()
            },
        )
    state = GameState(
        phase=Phase.STATUS,
        round_number=4,
        active_player_id="p1",
        speaker_id="p1",
        seating_order=[f"p{i + 1}" for i in range(8)],
        players=players,
        systems=systems,
        objectives=ObjectivesState(
            stage1_deck=list(stage1[6:11]),
            stage2_deck=list(stage2[4:9]),
            revealed=[*stage1[:6], *stage2[:4]],
            scored={stage1[0]: ["p1"], stage1[1]: ["p2", "p3"]},
            custom_points={"custodians": 1},
        ),
        status=StatusPhaseState(step=StatusStep.SCORE_OBJECTIVES),
    )
    return grid, state


def _build(
    grid: HexGrid, registry: StaticDataRegistry, state: GameState
) -> dict[str, Any]:
    return web_data.build_web_data(
        grid, registry, state, game_name="t0809", viewing_player="p1", now=1.0
    )


def test_one_build_evaluates_each_player_objective_at_most_once(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    grid, state = _midgame_fixture(registry)
    calls: list[tuple[str, str]] = []
    real_evaluate = objective_progress.evaluate
    real_objectives_evaluate = cast(ObjectiveEval, objectives.__dict__["evaluate"])

    def counting_evaluate(
        state_arg: GameState,
        registry_arg: StaticDataRegistry,
        grid_arg: HexGrid,
        player_id: str,
        objective_id: str,
    ) -> tuple[int | None, int, bool]:
        calls.append((player_id, objective_id))
        return real_evaluate(state_arg, registry_arg, grid_arg, player_id, objective_id)

    def counting_objectives_evaluate(
        state_arg: GameState,
        registry_arg: StaticDataRegistry,
        grid_arg: HexGrid,
        player_id: str,
        objective_id: str,
    ) -> tuple[int | None, int, bool]:
        calls.append((player_id, objective_id))
        return real_objectives_evaluate(
            state_arg, registry_arg, grid_arg, player_id, objective_id
        )

    monkeypatch.setattr(objective_progress, "evaluate", counting_evaluate)
    monkeypatch.setattr(objectives, "evaluate", counting_objectives_evaluate)
    _build(grid, registry, state)
    assert calls, "the build should evaluate objectives"
    duplicates = sorted({key for key in calls if calls.count(key) > 1})
    assert not duplicates, f"objective evaluated more than once in one build: {duplicates}"


def test_memoized_payload_equals_uncached_payload(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    grid, state = _midgame_fixture(registry)
    memoized = _build(grid, registry, state)

    class _UncachedMemo(web_points.ObjectiveMemo):
        def evaluate(
            self, player_id: str, objective_id: str
        ) -> tuple[int | None, int, bool]:
            return objective_progress.evaluate(
                self.state, self.registry, self.grid, player_id, objective_id
            )

        def progress(self, player_id: str, objective_id: str) -> int | None:
            return objective_progress.progress(
                self.state, self.registry, self.grid, player_id, objective_id
            )

        def scoreable_public_objectives(self, player_id: str) -> list[str]:
            return objectives.scoreable_public_objectives(
                self.state, self.registry, self.grid, player_id
            )

        def scoreable_secret_objectives(self, player_id: str) -> list[str]:
            return objectives.scoreable_secret_objectives(
                self.state, self.registry, self.grid, player_id
            )

    monkeypatch.setattr(web_points, "ObjectiveMemo", _UncachedMemo)
    uncached = _build(grid, registry, state)
    assert memoized == uncached


def test_memo_is_fresh_for_each_build_after_a_state_change(
    registry: StaticDataRegistry,
) -> None:
    from src.api.demo_map import build_demo_grid

    grid = build_demo_grid(registry)
    state = GameState(
        phase=Phase.STATUS,
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id=mecatol_system_id(registry),
                space_units={"p1": {"cruiser": 3}},
            )
        },
        objectives=ObjectivesState(revealed=["raise_fleet"]),
        status=StatusPhaseState(step=StatusStep.SCORE_OBJECTIVES),
    )
    first = _build(grid, registry, state)
    entry = next(
        row for row in first["objectives"]["allObjectives"] if row["key"] == "raise_fleet"
    )
    assert entry["factionProgress"]["p1"] == 3

    state.systems["000"].space_units["p1"] = {"cruiser": 5}
    second = _build(grid, registry, state)
    entry = next(
        row for row in second["objectives"]["allObjectives"] if row["key"] == "raise_fleet"
    )
    assert entry["factionProgress"]["p1"] == 5
    status = second["gameState"]["status"]
    assert status is not None
    option = next(o for o in status["publicOptions"]["p1"] if o["key"] == "raise_fleet")
    assert option["progress"] == 5 and option["ready"] is True


def test_memo_for_another_state_or_grid_is_ignored(registry: StaticDataRegistry) -> None:
    grid, state = _midgame_fixture(registry)
    other_state = state.model_copy(deep=True)
    foreign = web_points.ObjectiveMemo(other_state, registry, grid)
    assert web_points.resolve_memo(state, registry, grid, foreign) is not foreign
    wrong_grid = web_points.ObjectiveMemo(state, registry, HexGrid())
    assert web_points.resolve_memo(state, registry, grid, wrong_grid) is not wrong_grid
    matching = web_points.ObjectiveMemo(state, registry, grid)
    assert web_points.resolve_memo(state, registry, grid, matching) is matching
    assert web_points.resolve_memo(state, registry, grid, None) is not None
