"""Regression cases promoted from bug reports (T-0283).

A fixture folder (``tests/fixtures/bug_cases/<slug>/``) keeps a state snapshot copied out of a
real report by ``scripts/bug_case.py``. ``load_case`` boots the normal app on that state so a
test written by the fixer can drive the same API the player used::

    from tests.bug_cases.harness import legal_moves, load_case

    def test_card_cannot_be_played() -> None:
        client, state = load_case("warfare-card-stuck")
        with client:
            assert [a.kind for a in legal_moves(client, state, "p1")] == ["turn_pass"]

These tests are state snapshots, not action logs: the bug is reproduced by standing in the
reported state, never by replaying the player's clicks. Automatic playtest reports (T-0745) add
``state_before.json`` (the snapshot one move earlier), loaded with ``load_state``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from scripts.bug_case import AUTO_KINDS
from src.api.app import create_app
from src.core.event_store import EventStore
from src.core.game_state import GameState
from src.engine.actions import Action, EngineContext
from src.engine.legal import legal_actions
from src.engine.observation import observe

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "bug_cases"
"""Committed cases: ``tests/fixtures/bug_cases/<slug>/state.json``."""

NOW = 1_800_000_000.0
"""Fixed server clock: a case with a timed window must not depend on the wall clock."""

SNAPSHOTS = {"state": "state.json", "state_before": "state_before.json"}
"""The two snapshots an automatic playtest report keeps (T-0745): after and before the move."""


def case_slugs(root: Path | None = None) -> list[str]:
    """Folders that hold a case (a ``state.json``), sorted for stable pytest ids."""
    base = FIXTURES if root is None else root
    if not base.is_dir():
        return []
    return sorted(p.name for p in base.iterdir() if (p / "state.json").is_file())


def is_open_auto_case(slug: str, *, root: Path | None = None) -> bool:
    """Whether a fixture is an open automatic playtest report (T-0745/T-0747).

    Such a case is expected to break invariants or stall until the bug is fixed: the generic
    guard in ``test_bug_cases.py`` skips it and the generated strict-xfail test covers it. The
    fixing ticket sets ``"fixed": true`` in the fixture's ``client.json`` (and removes the
    xfail mark), after which the generic checks apply again.

    Only the server kinds ``scripts/bug_case.py --write-test`` can generate (``invariant``,
    ``stall``) are skipped. Client automatic reports (T-0746: ``server-5xx``/``ui-crash``) have
    no state predicate, so they stay under the generic guard like a manual fixture.
    """
    path = (FIXTURES if root is None else root) / slug / "client.json"
    if not path.is_file():
        return False
    try:
        client = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(client, dict) or client.get("auto") is not True:
        return False
    kind = client.get("kind")
    return (
        isinstance(kind, str)
        and kind in AUTO_KINDS
        and client.get("fixed") is not True
    )


def load_state(slug: str, which: str = "state", *, root: Path | None = None) -> GameState:
    """Loads one snapshot of a case: ``which="state"`` (at the report) or ``"state_before"``.

    ``state_before.json`` only exists for automatic playtest reports (T-0745); a hand-made case
    has just ``state.json``. Raises ``FileNotFoundError`` for a missing case or snapshot and
    ``ValueError`` for an unknown ``which``.
    """
    name = SNAPSHOTS.get(which)
    if name is None:
        raise ValueError(f"Unknown snapshot {which!r}: use 'state' or 'state_before'.")
    base = FIXTURES if root is None else root
    path = base / slug / name
    if not path.is_file():
        raise FileNotFoundError(f"No bug case {slug!r}: expected {path}.")
    return GameState.model_validate_json(path.read_text(encoding="utf-8"))


def load_case(slug: str, *, root: Path = FIXTURES) -> tuple[TestClient, GameState]:
    """Boots the app exactly on the case's state; returns ``(client, state)``.

    The client is a normal ``TestClient`` over ``create_app`` (in-memory history, fixed clock):
    use it as a context manager so the store is closed when the test ends. Raises
    ``FileNotFoundError`` for a missing case.
    """
    state = load_state(slug, root=root)
    app = create_app(
        store=EventStore(":memory:"),
        initial_state=state,
        now=lambda: NOW,
    )
    return TestClient(app), state


def app_of(client: TestClient) -> FastAPI:
    """The ``create_app`` instance behind ``load_case`` (typed access to ``app.state.ctx``)."""
    return cast(FastAPI, client.app)


def legal_moves(client: TestClient, state: GameState, player_id: str) -> list[Action]:
    """Legal bot moves of ``player_id`` in ``state``, on the app's own registry and map."""
    ctx = app_of(client).state.ctx
    engine = EngineContext(registry=ctx.registry, grid=ctx.current_grid, now=NOW)
    return legal_actions(observe(state, engine, player_id), engine)
