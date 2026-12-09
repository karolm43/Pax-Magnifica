"""Every promoted bug-report case passes the generic checks (T-0283).

Two layers, and both must stay true for every folder under ``tests/fixtures/bug_cases/``:

1. the generic checks below — the state loads, holds the fuzz invariants and some seat can act
   (a case where nobody can move would hide the bug behind a stall);
2. a SPECIFIC assertion written by whoever fixed the bug. The last test here enforces it: a
   fixture folder nobody names in a test is dead weight, and the fix could regress silently.

A case is a state snapshot, not an action log: fixing a report means standing in that exact
state and asserting what must hold there.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.bug_cases.harness import (
    app_of,
    case_slugs,
    legal_moves,
    load_case,
)
from tests.engine.fuzz import check_invariants

HERE = Path(__file__).resolve()
TESTS = HERE.parents[1]
"""Repository ``tests/`` folder: specific-case assertions may live anywhere under it."""


@pytest.mark.parametrize("slug", case_slugs(), ids=case_slugs())
def test_every_case_loads_without_breaking_invariants(slug: str) -> None:
    """The snapshot boots the app, keeps the fuzz invariants and is the state the server serves."""
    client, state = load_case(slug)
    with client:
        problems = check_invariants(state)
        assert not problems, f"{slug}: broken state: {problems}"
        served = app_of(client).state.ctx.service.current_state()
        assert served == state, f"{slug}: the server does not stand in the reported state"


@pytest.mark.parametrize("slug", case_slugs(), ids=case_slugs())
def test_every_case_offers_a_move_to_whoever_must_act(slug: str) -> None:
    """No case is a dead position: at least one seat has a legal action right now."""
    client, state = load_case(slug)
    with client:
        moves = {pid: legal_moves(client, state, pid) for pid in state.players}
        assert any(moves.values()), (
            f"{slug}: nobody can act (round {state.round_number}, phase {state.phase}, "
            f"active {state.active_player_id!r}) - the case is a stall, not a regression test"
        )


def _naming_sources() -> dict[Path, str]:
    """Every test module under ``tests/`` except this generic one, as text."""
    sources: dict[Path, str] = {}
    for path in TESTS.rglob("*.py"):
        resolved = path.resolve()
        if resolved == HERE:
            continue
        if not (path.name.startswith("test_") or path.name.endswith("_test.py")):
            continue
        sources[path] = path.read_text(encoding="utf-8", errors="replace")
    return sources


def test_every_case_is_named_in_a_specific_test() -> None:
    """A fixture folder must be named by the test that proves the reported bug is fixed."""
    missing = [
        slug
        for slug in case_slugs()
        if not any(slug in text for text in _naming_sources().values())
    ]
    assert not missing, (
        "bug-case fixtures with no specific test naming them: "
        + ", ".join(missing)
        + " - add a test under tests/ that calls load_case(<slug>) and asserts the fix"
    )
