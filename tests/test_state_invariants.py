"""Runtime state invariants + the single writer of ``pending_window`` (audit 2026-12-01, 4)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from src.core import invariants, timing
from src.core.game_state import (
    GameState,
    PlayerState,
    SystemState,
    TimingWindow,
    WindowType,
)


def _window(kind: WindowType) -> TimingWindow:
    return TimingWindow(window_type=kind, queue=["p1"])


def _state() -> GameState:
    state = GameState(players={"p1": PlayerState(player_id="p1", color="red")})
    state.systems["101"] = SystemState(
        position="101", system_id="27", planet_owners={"alpha": "p1"}
    )
    state.players["p1"].controlled_planets = ["alpha"]
    return state


def test_healthy_state_has_no_violations() -> None:
    assert invariants.state_violations(_state()) == []


def test_planet_mirror_drift_is_reported() -> None:
    state = _state()
    state.players["p1"].controlled_planets = []  # God-Mode style drift
    state.offboard_planets = {"ghost": "p1"}
    problems = invariants.planet_mirror_violations(state)
    assert any("alpha" in p for p in problems)
    assert any("ghost" in p for p in problems)
    state.players["p1"].controlled_planets = ["alpha", "ghost", "extra"]
    assert any("extra" in p for p in invariants.planet_mirror_violations(state))


def test_negative_resources_are_reported() -> None:
    state = _state()
    state.players["p1"].trade_goods = -1
    assert any("trade_goods" in p for p in invariants.state_violations(state))


def test_closing_a_limit_window_restores_the_suspended_one() -> None:
    state = _state()
    state.pending_window = _window(WindowType.COMBAT_ASSIGN_HITS)
    held = timing.interrupt(state, WindowType.CAPACITY, ["p1"])
    assert held.suspended_window is not None
    assert invariants.state_violations(held) == []
    timing.set_pending_window(held, None)
    assert held.pending_window is not None
    assert held.pending_window.window_type is WindowType.COMBAT_ASSIGN_HITS
    assert held.suspended_window is None


def test_orphaned_suspended_window_is_a_violation() -> None:
    state = _state()
    state.suspended_window = _window(WindowType.COMBAT_ASSIGN_HITS)
    assert timing.window_invariant_violations(state)


def test_non_limit_window_cannot_be_written_over_a_suspended_one() -> None:
    state = _state()
    state.pending_window = _window(WindowType.COMBAT_ASSIGN_HITS)
    held = timing.interrupt(state, WindowType.CAPACITY, ["p1"])
    with pytest.raises(ValueError, match="suspended"):
        timing.set_pending_window(held, _window(WindowType.COMBAT_ASSIGN_HITS))


def test_pending_window_has_a_single_writer() -> None:
    """No module in ``src`` assigns ``pending_window`` except ``timing`` (its own writers)."""
    root = Path(__file__).resolve().parents[1] / "src"
    pattern = re.compile(r"\.pending_window\s*=(?!=)")
    offenders = [
        f"{path.relative_to(root)}:{n}"
        for path in root.rglob("*.py")
        if path.name != "timing.py"
        for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1)
        if pattern.search(line) and not line.lstrip().startswith("#")
    ]
    assert offenders == [], f"write pending_window through timing.set_pending_window: {offenders}"
