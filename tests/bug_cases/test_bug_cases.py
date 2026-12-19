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

from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.bug_cases.harness import (
    FIXTURES,
    app_of,
    case_slugs,
    is_open_auto_case,
    legal_moves,
    load_case,
)
from tests.engine.fuzz import check_invariants

HERE = Path(__file__).resolve()
TESTS = HERE.parents[1]
"""Repository ``tests/`` folder: specific-case assertions may live anywhere under it."""


def open_auto_skip_reason(slug: str, root: Path = FIXTURES) -> str | None:
    """Skip text for an open automatic bug fixture, or ``None`` when the checks apply."""
    if not is_open_auto_case(slug, root=root):
        return None
    return (
        f"{slug}: open automatic bug report (client.json auto=true, no fixed flag) - the "
        'generated strict-xfail test covers it; set "fixed": true in client.json after '
        "fixing the bug and removing the xfail mark"
    )


def check_case_loads(slug: str, root: Path = FIXTURES) -> None:
    """The snapshot boots the app, keeps the fuzz invariants and is served by the app."""
    client, state = load_case(slug, root=root)
    with client:
        problems = check_invariants(state)
        assert not problems, f"{slug}: broken state: {problems}"
        served = app_of(client).state.ctx.service.current_state()
        assert served == state, f"{slug}: the server does not stand in the reported state"


def check_case_offers_move(slug: str, root: Path = FIXTURES) -> None:
    """No case is a dead position: at least one seat has a legal action right now."""
    client, state = load_case(slug, root=root)
    with client:
        moves = {pid: legal_moves(client, state, pid) for pid in state.players}
        assert any(moves.values()), (
            f"{slug}: nobody can act (round {state.round_number}, phase {state.phase}, "
            f"active {state.active_player_id!r}) - the case is a stall, not a regression test"
        )


def _naming_sources(extra_sources: Sequence[str] = ()) -> list[str]:
    """Every test module under ``tests/`` except this generic one, plus ``extra_sources``."""
    sources: list[str] = []
    for path in TESTS.rglob("*.py"):
        resolved = path.resolve()
        if resolved == HERE:
            continue
        if not (path.name.startswith("test_") or path.name.endswith("_test.py")):
            continue
        sources.append(path.read_text(encoding="utf-8", errors="replace"))
    sources.extend(extra_sources)
    return sources


def check_cases_named(slugs: Sequence[str], sources: Sequence[str]) -> None:
    """A fixture folder must be named by the test that proves the reported bug is fixed."""
    missing = [slug for slug in slugs if not any(slug in text for text in sources)]
    assert not missing, (
        "bug-case fixtures with no specific test naming them: "
        + ", ".join(missing)
        + " - add a test under tests/ that calls load_case(<slug>) and asserts the fix"
    )


def run_generic_guard(
    root: Path = FIXTURES, *, extra_sources: Sequence[str] = ()
) -> list[str]:
    """Runs the generic checks over every case under ``root``; returns skipped open auto slugs.

    Open automatic bug reports (``client.json`` with ``auto: true`` and no ``fixed: true``) are
    expected to break invariants or stall, so the state/move checks skip them; they still must be
    named by a specific test (the generated strict-xfail test). ``extra_sources`` lets a tmp
    promotion name its cases in a generated test outside ``tests/``.
    """
    slugs = case_slugs(root)
    check_cases_named(slugs, _naming_sources(extra_sources))
    skipped: list[str] = []
    for slug in slugs:
        if is_open_auto_case(slug, root=root):
            skipped.append(slug)
            continue
        check_case_loads(slug, root=root)
        check_case_offers_move(slug, root=root)
    return skipped


@pytest.mark.parametrize("slug", case_slugs(), ids=case_slugs())
def test_every_case_loads_without_breaking_invariants(slug: str) -> None:
    """The snapshot boots the app, keeps the fuzz invariants and is the state the server serves."""
    reason = open_auto_skip_reason(slug)
    if reason is not None:
        pytest.skip(reason)
    check_case_loads(slug)


@pytest.mark.parametrize("slug", case_slugs(), ids=case_slugs())
def test_every_case_offers_a_move_to_whoever_must_act(slug: str) -> None:
    """No case is a dead position: at least one seat has a legal action right now."""
    reason = open_auto_skip_reason(slug)
    if reason is not None:
        pytest.skip(reason)
    check_case_offers_move(slug)


def test_every_case_is_named_in_a_specific_test() -> None:
    """A fixture folder must be named by the test that proves the reported bug is fixed."""
    check_cases_named(case_slugs(), _naming_sources())
