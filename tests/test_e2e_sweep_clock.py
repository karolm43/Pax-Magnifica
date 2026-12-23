"""Window-sweep clock (T-0500): a seeded e2e server keeps loaded reaction windows open.

With the AppContext ``restamp_windows_on_load`` flag on (set only by
``scripts/e2e_server.py --seed-saves``), loading a save whose pause and held play were
dumped at ``opened_at=1_000_000.0`` re-stamps both to the server's ``now`` - in place, no
new history step - so neither window is expired at the frozen sweep clock. With the flag
off (every production server) the loaded state is byte-for-byte the dumped one.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.context import AppContext
from src.core import reaction_window
from src.core.event_store import EventStore
from src.core.game_state import GameState, HeldPlay, PlayerState, ReactionPause
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import enter_client

DUMPED_AT = 1_000_000.0
NOW = 2_000_000.0


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _dump(path: Path) -> None:
    """One snapshot whose reaction pause and held play both opened at the dump clock."""
    state = GameState(players={p: PlayerState(player_id=p) for p in ("p1", "p2")})
    state.reaction_pause = ReactionPause(
        key="k",
        event="strategic_action",
        moment="when",
        label="a strategic action is announced",
        opened_at=DUMPED_AT,
        eligible=["p2"],
    )
    state.held_play = HeldPlay(
        player_id="p1", card_id="sabotage1", opened_at=DUMPED_AT, eligible=["p2"]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    store = EventStore(path)
    try:
        store.commit(state, label="dump")
    finally:
        store.close()


def _load(registry: StaticDataRegistry, saves: Path, *, restamp: bool) -> AppContext:
    app = create_app(
        registry=registry, store=EventStore(":memory:"), saves_dir=saves, now=lambda: NOW
    )
    ctx: AppContext = app.state.ctx
    ctx.restamp_windows_on_load = restamp
    client: TestClient = enter_client(app)
    res = client.post("/saves/load", json={"name": "dump.db"})
    assert res.status_code == 200, res.text
    return ctx


def test_sweep_flag_restamps_loaded_windows_without_a_history_step(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    saves = tmp_path / "saves"
    _dump(saves / "dump.db")
    ctx = _load(registry, saves, restamp=True)

    state = ctx.service.current_state()
    assert state.reaction_pause is not None
    assert state.reaction_pause.opened_at == NOW
    assert not reaction_window.expired(state, state.reaction_pause, NOW)
    assert state.held_play is not None
    assert state.held_play.opened_at == NOW
    assert not reaction_window.expired(state, state.held_play, NOW)
    # The re-stamp rewrites the loaded snapshot in place: no extra history step.
    assert ctx.service.history_entries() == [(1, "dump", True)]


def test_without_sweep_flag_load_is_unchanged(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    saves = tmp_path / "saves"
    _dump(saves / "dump.db")
    ctx = _load(registry, saves, restamp=False)

    state = ctx.service.current_state()
    assert state.reaction_pause is not None
    assert state.reaction_pause.opened_at == DUMPED_AT
    assert reaction_window.expired(state, state.reaction_pause, NOW)
    assert state.held_play is not None
    assert state.held_play.opened_at == DUMPED_AT
    assert reaction_window.expired(state, state.held_play, NOW)
    assert ctx.service.history_entries() == [(1, "dump", True)]
