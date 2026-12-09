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
reported state, never by replaying the player's clicks.
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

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


def case_slugs(root: Path = FIXTURES) -> list[str]:
    """Folders that hold a case (a ``state.json``), sorted for stable pytest ids."""
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if (p / "state.json").is_file())


def load_case(slug: str, *, root: Path = FIXTURES) -> tuple[TestClient, GameState]:
    """Boots the app exactly on the case's state; returns ``(client, state)``.

    The client is a normal ``TestClient`` over ``create_app`` (in-memory history, fixed clock):
    use it as a context manager so the store is closed when the test ends. Raises
    ``FileNotFoundError`` for a missing case.
    """
    path = root / slug / "state.json"
    if not path.is_file():
        raise FileNotFoundError(f"No bug case {slug!r}: expected {path}.")
    state = GameState.model_validate_json(path.read_text(encoding="utf-8"))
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
