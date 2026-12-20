"""Characterization tests for the combat hit-assignment window openers, the hit-target parser
and the hit-target requirement check (T-0812).

They pin the current behaviour before the openers and the parser fold into one helper each.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import battle, damage, rules_hooks
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.pax_kit import bound_registry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("101", "20")
    grid.build_edges()
    return grid


def _state(space: dict[str, dict[str, int]] | None = None) -> GameState:
    center = SystemState(position="000", system_id="18")
    for pid, by_type in (space or {}).items():
        center.space_units[pid] = dict(by_type)
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        seating_order=["p1", "p2"],
        players={pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2")},
        systems={"000": center},
        rng_seed=1,
    )


def _combat_state(
    space: dict[str, dict[str, int]] | None = None,
    *,
    step: CombatStep = CombatStep.ROLL,
) -> tuple[GameState, ActiveCombat]:
    state = _state(space)
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2", step=step
    )
    combat = state.active_combat
    assert combat is not None
    return state, combat


def _empty_required_hits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(battle, "required_hits", lambda *args, **kwargs: 0)


def _recording_continuation(
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    marker: GameState,
    calls: list[tuple[GameState, HexGrid, StaticDataRegistry]],
) -> None:
    def continuation(state: GameState, grid: HexGrid, registry: StaticDataRegistry) -> GameState:
        calls.append((state, grid, registry))
        return marker

    monkeypatch.setattr(battle, name, continuation)


# --------------------------------------------------------------- the 5 window openers


def test_open_start_assign_opens_window_defender_first(registry: StaticDataRegistry) -> None:
    state, combat = _combat_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    combat.start_hits = {"p1": 1, "p2": 2}
    after = battle._open_start_assign(state, _grid(), registry)
    opened = after.active_combat
    assert opened is not None
    window = after.pending_window
    assert window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
    assert window.queue == ["p2", "p1"]  # defender before attacker
    assert window.context == {"position": "000"}
    assert opened.step is CombatStep.ASSIGN
    assert opened.start_assign is True
    assert opened.pending_hits == {"p1": 1, "p2": 2}
    assert opened.start_hits == {}


def test_open_start_assign_empty_queue_clears_and_continues(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    state, combat = _combat_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    combat.start_hits = {"p1": 1}
    combat.card_hits = {"p1": 3}
    combat.hit_targets = {"p1": {"types": ["cruiser"], "count": 1}}
    grid = _grid()
    marker = state.clone()
    calls: list[tuple[GameState, HexGrid, StaticDataRegistry]] = []
    _empty_required_hits(monkeypatch)
    _recording_continuation(monkeypatch, "_after_start", marker, calls)

    assert battle._open_start_assign(state, grid, registry) is marker
    assert len(calls) == 1
    assert calls[0][0] is state and calls[0][1] is grid and calls[0][2] is registry
    assert combat.start_assign is False
    assert combat.pending_hits == {}
    assert combat.card_hits == {}
    assert combat.start_hits == {}
    # hit_targets is NOT cleared by this empty path.
    assert combat.hit_targets == {"p1": {"types": ["cruiser"], "count": 1}}
    assert state.pending_window is None


def test_open_assign_opens_window_defender_first(registry: StaticDataRegistry) -> None:
    state, combat = _combat_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    combat.pending_hits = {"p1": 1, "p2": 2}
    after = battle._open_assign(state, _grid(), registry)
    opened = after.active_combat
    assert opened is not None
    window = after.pending_window
    assert window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
    assert window.queue == ["p2", "p1"]  # defender before attacker
    assert window.context == {"position": "000"}
    assert opened.step is CombatStep.ASSIGN
    assert opened.start_assign is False
    assert opened.pending_hits == {"p1": 1, "p2": 2}


def test_open_assign_empty_queue_clears_nothing_and_continues(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    state, combat = _combat_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    combat.pending_hits = {"p1": 2}
    combat.card_hits = {"p1": 1}
    combat.hit_targets = {"p1": {"types": ["cruiser"], "count": 1}}
    grid = _grid()
    marker = state.clone()
    calls: list[tuple[GameState, HexGrid, StaticDataRegistry]] = []
    _empty_required_hits(monkeypatch)
    _recording_continuation(monkeypatch, "_after_losses", marker, calls)

    assert battle._open_assign(state, grid, registry) is marker
    assert len(calls) == 1
    assert calls[0][0] is state and calls[0][1] is grid and calls[0][2] is registry
    assert combat.step is CombatStep.ROLL
    assert combat.pending_hits == {"p1": 2}
    assert combat.card_hits == {"p1": 1}
    assert combat.hit_targets == {"p1": {"types": ["cruiser"], "count": 1}}
    assert state.pending_window is None


def test_open_round_end_assign_opens_window_defender_first(
    registry: StaticDataRegistry,
) -> None:
    state, combat = _combat_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    combat.round_end_hits = {"p1": 1, "p2": 2}
    after = battle._open_round_end_assign(state, _grid(), registry)
    opened = after.active_combat
    assert opened is not None
    window = after.pending_window
    assert window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
    assert window.queue == ["p2", "p1"]  # defender before attacker
    assert window.context == {"position": "000"}
    assert opened.step is CombatStep.ASSIGN
    assert opened.round_end_assign is True
    assert opened.pending_hits == {"p1": 1, "p2": 2}
    assert opened.round_end_hits == {}


def test_open_round_end_assign_empty_queue_clears_and_continues(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    state, combat = _combat_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    combat.round_end_hits = {"p1": 1}
    combat.round_end_bombardment = ["p1"]
    combat.card_hits = {"p1": 2}
    combat.hit_targets = {"p1": {"types": ["cruiser"], "count": 1}}
    grid = _grid()
    marker = state.clone()
    calls: list[tuple[GameState, HexGrid, StaticDataRegistry]] = []
    _empty_required_hits(monkeypatch)
    _recording_continuation(monkeypatch, "_finish_round", marker, calls)

    assert battle._open_round_end_assign(state, grid, registry) is marker
    assert len(calls) == 1
    assert calls[0][0] is state and calls[0][1] is grid and calls[0][2] is registry
    assert combat.round_end_assign is False
    assert combat.round_end_hits == {}
    assert combat.round_end_bombardment == []
    assert combat.pending_hits == {}
    assert combat.card_hits == {}
    assert combat.hit_targets == {}
    assert state.pending_window is None


def test_open_round_start_assign_opens_window_defender_first(
    registry: StaticDataRegistry,
) -> None:
    state, combat = _combat_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    combat.start_hits = {"p1": 1, "p2": 2}
    with bound_registry(registry):
        opened = battle._open_round_start_assign(state, _grid())
    assert opened is True
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
    assert window.queue == ["p2", "p1"]  # defender before attacker
    assert window.context == {"position": "000"}
    assert combat.step is CombatStep.ASSIGN
    assert combat.round_start_assign is True
    assert combat.pending_hits == {"p1": 1, "p2": 2}
    assert combat.start_hits == {}


def test_open_round_start_assign_empty_queue_clears_and_returns_false(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    state, combat = _combat_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    combat.start_hits = {"p1": 1}
    combat.card_hits = {"p1": 2}
    combat.hit_targets = {"p1": {"types": ["cruiser"], "count": 1}}
    _empty_required_hits(monkeypatch)
    with bound_registry(registry):
        assert battle._open_round_start_assign(state, _grid()) is False
    assert combat.round_start_assign is False
    assert combat.pending_hits == {}
    assert combat.card_hits == {}
    assert combat.start_hits == {}
    # hit_targets is NOT cleared by this empty path.
    assert combat.hit_targets == {"p1": {"types": ["cruiser"], "count": 1}}
    assert combat.step is CombatStep.ROLL
    assert state.pending_window is None


def test_open_round_start_assign_without_registry_clears_and_returns_false(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    state, combat = _combat_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    combat.start_hits = {"p1": 1}
    combat.card_hits = {"p1": 2}
    combat.hit_targets = {"p1": {"types": ["cruiser"], "count": 1}}
    monkeypatch.setattr(rules_hooks, "bound_registry", lambda: None)
    assert battle._open_round_start_assign(state, _grid()) is False
    assert combat.round_start_assign is False
    assert combat.start_hits == {}
    assert combat.pending_hits == {}
    assert combat.card_hits == {}
    assert combat.hit_targets == {"p1": {"types": ["cruiser"], "count": 1}}
    assert combat.step is CombatStep.ROLL


def test_apply_afb_opens_window_defender_first(registry: StaticDataRegistry) -> None:
    state, combat = _combat_state(
        {"p1": {"fighter": 1, "cruiser": 1}, "p2": {"fighter": 1, "cruiser": 1}},
        step=CombatStep.AFB,
    )
    combat.afb = {"p1": [{"hits": 1}], "p2": [{"hits": 1}]}
    after = battle._apply_afb(state, _grid(), registry)
    opened = after.active_combat
    assert opened is not None
    window = after.pending_window
    assert window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
    assert window.queue == ["p2", "p1"]  # defender before attacker
    assert window.context == {"position": "000"}
    assert opened.step is CombatStep.ASSIGN
    assert opened.afb_assign is True
    assert opened.pending_hits == {"p1": 1, "p2": 1}
    assert opened.card_hits == {}
    assert opened.hit_targets["p1"]["types"] == ["fighter"]
    assert opened.hit_targets["p2"]["types"] == ["fighter"]


def test_apply_afb_empty_queue_clears_and_continues(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    state, combat = _combat_state(
        {"p1": {"fighter": 1}, "p2": {"fighter": 1}}, step=CombatStep.AFB
    )
    combat.afb = {"p1": [{"hits": 1}], "p2": [{"hits": 1}]}
    combat.card_hits = {"p1": 1}
    grid = _grid()
    marker = state.clone()
    calls: list[tuple[GameState, HexGrid, StaticDataRegistry]] = []
    _empty_required_hits(monkeypatch)
    _recording_continuation(monkeypatch, "_after_losses", marker, calls)

    assert battle._apply_afb(state, grid, registry) is marker
    assert len(calls) == 1
    assert calls[0][0] is state and calls[0][1] is grid and calls[0][2] is registry
    assert combat.afb_assign is False
    assert combat.pending_hits == {}
    assert combat.card_hits == {}
    # hit_targets is NOT cleared by this empty path.
    assert set(combat.hit_targets) == {"p1", "p2"}
    assert combat.hit_targets["p2"]["types"] == ["fighter"]
    assert combat.step is CombatStep.AFB
    assert state.pending_window is None


# ------------------------------------------------------------------- hit-target parser


def _bare_combat() -> ActiveCombat:
    return ActiveCombat(kind="space", position="000", attacker="p1", defender="p2")


def test_add_hit_target_fresh_plain_write_shape() -> None:
    combat = _bare_combat()
    battle._add_hit_target(combat, "p2", ["dreadnought"], 2, "Test", damaged=False, chooser="p1")
    assert combat.hit_targets["p2"] == {
        "types": ["dreadnought"],
        "count": 2,
        "label": "Test",
        "plain_types": ["dreadnought"],
        "plain_count": 2,
        "plain_damaged": False,
        "per_type": None,
        "damaged": False,
        "chooser": "p1",
    }


def test_add_hit_target_fresh_defaults() -> None:
    combat = _bare_combat()
    battle._add_hit_target(combat, "p2", ["fighter"], 1, "")
    assert combat.hit_targets["p2"] == {
        "types": ["fighter"],
        "count": 1,
        "label": "this effect",
        "plain_types": ["fighter"],
        "plain_count": 1,
        "plain_damaged": None,
        "per_type": None,
    }


def test_add_hit_target_reads_legacy_plain_keys_and_merges() -> None:
    combat = _bare_combat()
    combat.hit_targets = {
        "p2": {"types": ["dreadnought"], "count": 2, "damaged": True, "label": "Old"}
    }
    battle._add_hit_target(combat, "p2", ["cruiser"], 1, "")
    assert combat.hit_targets["p2"] == {
        "types": ["cruiser", "dreadnought"],
        "count": 3,
        "label": "Old",
        "plain_types": ["cruiser", "dreadnought"],
        "plain_count": 3,
        "plain_damaged": True,
        "per_type": None,
    }


def test_add_hit_target_writes_and_merges_per_type() -> None:
    combat = _bare_combat()
    battle._add_hit_target(
        combat, "p2", ["dreadnought"], 1, "Typed", per_type={"dreadnought:damaged": 1}
    )
    assert combat.hit_targets["p2"] == {
        "types": ["dreadnought"],
        "count": 1,
        "label": "Typed",
        "plain_types": [],
        "plain_count": 0,
        "plain_damaged": None,
        "per_type": {"dreadnought:damaged": 1},
    }
    battle._add_hit_target(combat, "p2", ["fighter"], 2, "")
    assert combat.hit_targets["p2"] == {
        "types": ["dreadnought", "fighter"],
        "count": 3,
        "label": "Typed",
        "plain_types": ["fighter"],
        "plain_count": 2,
        "plain_damaged": None,
        "per_type": {"dreadnought:damaged": 1},
    }


def test_add_hit_target_legacy_entry_with_per_type_starts_empty_plain_part() -> None:
    combat = _bare_combat()
    combat.hit_targets = {
        "p2": {
            "types": ["cruiser"],
            "count": 1,
            "damaged": True,
            "label": "L",
            "per_type": {"cruiser": 1},
        }
    }
    battle._add_hit_target(combat, "p2", ["fighter"], 1, "")
    assert combat.hit_targets["p2"] == {
        "types": ["cruiser", "fighter"],
        "count": 2,
        "label": "L",
        "plain_types": ["fighter"],
        "plain_count": 1,
        "plain_damaged": True,
        "per_type": {"cruiser": 1},
    }


# --------------------------------------------- hit-target requirement check (parser consumers)


def _target_units(
    registry: StaticDataRegistry, units: dict[str, int], damaged: dict[str, int] | None = None
) -> tuple[dict[str, Any], ActiveCombat]:
    state = _state({"p2": units})
    for base_type, count in (damaged or {}).items():
        damage.set_damaged(state.systems["000"], "space", "p2", base_type, count)
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2"
    )
    combat = state.active_combat
    assert combat is not None
    by_type = {u.base_type: u for u in battle.side_units(state, _grid(), registry, "p2")}
    return by_type, combat


def _check(
    combat: ActiveCombat,
    units: dict[str, Any],
    target: dict[str, Any],
    plan: tuple[dict[str, int], dict[str, int], dict[str, int]],
    *,
    required: int = 1,
    cancels: int = 1,
) -> None:
    combat.hit_targets = {"p2": target}
    battle._check_hit_targets(combat, "p2", units, plan, required, cancels)


def _raise_check(
    combat: ActiveCombat,
    units: dict[str, Any],
    target: dict[str, Any],
    plan: tuple[dict[str, int], dict[str, int], dict[str, int]],
    match: str,
    *,
    required: int = 1,
    cancels: int = 1,
) -> None:
    with pytest.raises(ValueError, match=match):
        _check(combat, units, target, plan, required=required, cancels=cancels)


def test_check_hit_targets_plain_legacy_keys(registry: StaticDataRegistry) -> None:
    units, combat = _target_units(registry, {"dreadnought": 2}, {"dreadnought": 1})
    target = {"types": ["dreadnought"], "count": 2, "label": "L"}
    _check(combat, units, target, ({}, {"dreadnought": 1}, {"dreadnought": 1}), required=2)
    _raise_check(
        combat,
        units,
        target,
        ({}, {"dreadnought": 1}, {}),
        "Assign 2 hit\\(s\\) from L to the Dreadnought.",
        required=2,
    )


def test_check_hit_targets_plain_count_none_defaults_to_zero(
    registry: StaticDataRegistry,
) -> None:
    units, combat = _target_units(registry, {"dreadnought": 2}, {"dreadnought": 1})
    target = {
        "plain_types": ["dreadnought"],
        "plain_count": None,
        "types": ["dreadnought"],
        "count": 1,
        "label": "L",
    }
    # None is an explicit 0, not the legacy "count" fallback.
    _check(combat, units, target, ({}, {}, {}), required=1)


def test_check_hit_targets_plain_damaged_undamaged_any(registry: StaticDataRegistry) -> None:
    units, combat = _target_units(registry, {"dreadnought": 2}, {"dreadnought": 1})

    damaged = {
        "plain_types": ["dreadnought"], "plain_count": 1, "plain_damaged": True, "label": "D"
    }
    _check(combat, units, damaged, ({}, {}, {"dreadnought": 1}))
    _raise_check(
        combat, units, damaged, ({}, {"dreadnought": 1}, {}),
        "Assign 1 hit\\(s\\) from D to the damaged Dreadnought.",
    )

    undamaged = {
        "plain_types": ["dreadnought"], "plain_count": 1, "plain_damaged": False, "label": "U"
    }
    _check(combat, units, undamaged, ({"dreadnought": 1}, {}, {}))
    _raise_check(
        combat, units, undamaged, ({}, {}, {"dreadnought": 1}),
        "Assign 1 hit\\(s\\) from U to the undamaged Dreadnought.",
    )

    any_state = {
        "plain_types": ["dreadnought"], "plain_count": 2, "plain_damaged": None, "label": "A"
    }
    _check(combat, units, any_state, ({}, {"dreadnought": 1}, {"dreadnought": 1}), required=2)
    _raise_check(
        combat, units, any_state, ({}, {"dreadnought": 1}, {}),
        "Assign 2 hit\\(s\\) from A to the Dreadnought.", required=2,
    )


def test_check_hit_targets_per_type_damaged_undamaged_any(
    registry: StaticDataRegistry,
) -> None:
    units, combat = _target_units(registry, {"dreadnought": 2}, {"dreadnought": 1})

    damaged = {
        "per_type": {"dreadnought:damaged": 1},
        "types": ["dreadnought"], "count": 1, "label": "D",
    }
    _check(combat, units, damaged, ({}, {}, {"dreadnought": 1}))
    _raise_check(
        combat, units, damaged, ({}, {"dreadnought": 1}, {}),
        "Assign 1 hit\\(s\\) from D to the damaged Dreadnought.",
    )

    undamaged = {
        "per_type": {"dreadnought:undamaged": 1},
        "types": ["dreadnought"], "count": 1, "label": "U",
    }
    _check(combat, units, undamaged, ({"dreadnought": 1}, {}, {}))
    _raise_check(
        combat, units, undamaged, ({}, {}, {"dreadnought": 1}),
        "Assign 1 hit\\(s\\) from U to the undamaged Dreadnought.",
    )

    any_state = {"per_type": {"dreadnought": 1}, "types": ["dreadnought"], "count": 1,
                 "label": "A"}
    _check(combat, units, any_state, ({}, {}, {"dreadnought": 1}))
    _raise_check(
        combat, units, any_state, ({}, {}, {}),
        "Assign 1 hit\\(s\\) from A to the Dreadnought.",
    )


def test_check_hit_targets_legacy_damaged_ignored_when_plain_damaged_present(
    registry: StaticDataRegistry,
) -> None:
    units, combat = _target_units(registry, {"dreadnought": 2}, {"dreadnought": 1})
    target = {
        "types": ["dreadnought"], "count": 1, "damaged": True, "plain_damaged": None,
        "label": "L",
    }
    # The explicit plain_damaged=None wins over the legacy damaged=True ("any").
    _check(combat, units, target, ({}, {"dreadnought": 1}, {}))
