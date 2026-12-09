"""Specific assertion for the ``example-action-phase`` case (T-0283).

This is the template a fixer follows after running
``uv run python scripts/bug_case.py <report_dir> <slug>``: name the folder here (or in any other
test under ``tests/``) and assert what must hold in the reported state. The generic checks in
``test_bug_cases.py`` then find this test through the folder name.
"""

from __future__ import annotations

from tests.bug_cases.harness import legal_moves, load_case

SLUG = "example-action-phase"


def test_example_action_phase_gives_the_active_player_a_pass() -> None:
    """p1 acts in round 3: the only legal move of an empty ACTION turn is a pass (no stall)."""
    client, state = load_case(SLUG)
    with client:
        assert state.round_number == 3
        assert state.active_player_id == "p1"
        assert [action.kind for action in legal_moves(client, state, "p1")] == ["turn_pass"]
        assert legal_moves(client, state, "p2") == []
