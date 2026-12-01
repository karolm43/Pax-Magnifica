"""Tests for the HTTP-layer and H10 fixes from the 2026-12-01 code audit.

Covers, one test per fix: the strict-mode observer leak (web_data), the read-only
``GET /network/seats``, non-game POSTs during held-play, settle-only-final
``commit_chain`` (move-batch), the ``owned_sources``/``hooks_at`` memoization and the
``/history/activity`` parse cache.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api import web_data
from src.api.app import create_app
from src.api.connection_manager import ConnectionManager
from src.api.seats import SEAT_TOKEN_HEADER
from src.api.state_service import StateService
from src.core import activity, rules_hooks, step_settle
from src.core.event_store import EventStore
from src.core.game_state import (
    AgendaPhaseState,
    GameState,
    HeldPlay,
    Phase,
    PlayerState,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry

HOST = "host-token-for-tests"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _players(*ids: str) -> dict[str, PlayerState]:
    return {pid: PlayerState(player_id=pid, faction="sol", color="green") for pid in ids}


# --- Observer leak (strict mode must not fall back to the active player) ---------------------


def test_strict_observer_sees_no_covert_agenda(registry: StaticDataRegistry) -> None:
    """H10/web_data: an unseated observer (``viewing_player=None``) must not see the hidden
    Covert Legislation card even when the active player is the speaker."""
    state = GameState(
        phase=Phase.AGENDA,
        speaker_id="p2",
        active_player_id="p2",
        players=_players("p1", "p2", "p3"),
        agenda=AgendaPhaseState(covert_card="conscription"),
    )
    grid = HexGrid()
    observer = web_data.build_web_data(
        grid, registry, state, game_name="x", viewing_player=None, strict=True
    )
    assert observer["gameState"]["agendaCovertCard"] is None
    speaker = web_data.build_web_data(
        grid, registry, state, game_name="x", viewing_player="p2", strict=True
    )
    assert speaker["gameState"]["agendaCovertCard"] is not None
    assert speaker["gameState"]["agendaCovertCard"]["id"] == "conscription"


# --- GET /network/seats is read-only ----------------------------------------------------------


def test_get_network_seats_does_not_create_tokens(registry: StaticDataRegistry) -> None:
    app = create_app(
        registry=registry, store=EventStore(":memory:"), network=True, host_token=HOST
    )
    client = TestClient(app)
    new_game = client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}]},
        headers={SEAT_TOKEN_HEADER: HOST},
    )
    assert new_game.status_code == 200
    read = client.get("/network/seats", headers={SEAT_TOKEN_HEADER: HOST}).json()["seats"]
    assert read and all(seat["token"] == "" for seat in read)
    created = client.post("/network/seats", headers={SEAT_TOKEN_HEADER: HOST}).json()["seats"]
    assert created and all(seat["token"] for seat in created)


# --- Non-game POSTs are not blocked during held-play ------------------------------------------


def test_non_game_posts_not_blocked_during_held_play(registry: StaticDataRegistry) -> None:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players=_players("p1", "p2", "p3"),
        held_play=HeldPlay(player_id="p1", card_id="sabotage1", opened_at=0.0),
    )
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=state,
        now=lambda: 0.0,
    )
    client = TestClient(app)
    # A game action is blocked by the open hold-play window.
    assert client.post("/turn/end", json={"player_id": "p1"}).status_code == 422
    # Chat is not a game mutation: it must pass the middleware (200, not the held-play 422).
    assert client.post("/chat/send", json={"player_id": "p1", "text": "hi"}).status_code == 200


# --- settle-only-final move-batch -------------------------------------------------------------


def test_move_batch_settles_only_the_final_leg(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    rules_hooks.bind_registry(registry)
    settled: list[str] = []
    real_settle = step_settle.settle_step

    def spy(
        state: GameState,
        registry: StaticDataRegistry,
        now: float,
        label: str,
        *,
        before: GameState | None,
    ) -> GameState:
        settled.append(label)
        return real_settle(state, registry, now, label, before=before)

    monkeypatch.setattr(step_settle, "settle_step", spy)
    store = EventStore(":memory:")
    service = StateService(store, ConnectionManager())
    service.replace_state(GameState(round_number=1), label="tactical:move:101:b0", settle=False)
    service.replace_state(GameState(round_number=2), label="tactical:move:102:b0", settle=False)
    service.replace_state(GameState(round_number=3), label="tactical:move:103:b0", settle=True)
    assert settled == ["tactical:move:103:b0"]
    assert store.history_size() == 4  # initial + three legs


# --- owned_sources / hooks_at memoization -----------------------------------------------------


def test_owned_sources_and_hooks_at_are_memoized_in_build_scope() -> None:
    state = GameState(players=_players("p1"))
    point = rules_hooks.POINT_PRODUCTION_COST
    # Outside the scope there is no caching (the state may be mutated in place).
    assert rules_hooks._hook_memo.get() is None
    rules_hooks.owned_sources(state, "p1")
    assert rules_hooks._hook_memo.get() is None
    with rules_hooks.memoize_hooks():
        memo = rules_hooks._hook_memo.get()
        assert memo is not None
        first = rules_hooks.owned_sources(state, "p1")
        assert ("s", id(state), "p1") in memo
        assert rules_hooks.owned_sources(state, "p1") == first
        hooks = rules_hooks.hooks_at(point, state, "p1")
        assert ("h", id(state), "p1", point) in memo
        assert rules_hooks.hooks_at(point, state, "p1") == hooks
    assert rules_hooks._hook_memo.get() is None


def test_owned_sources_not_stale_after_in_place_law_change(registry: StaticDataRegistry) -> None:
    """A law added IN PLACE to the same state object must take effect on the next read."""
    from src.core import production

    rules_hooks.bind_registry(registry)
    state = GameState(players=_players("p1"))
    assert production.dual_production(state, "p1")
    state.decks.agenda_laws = {"conscription": "for"}
    assert not production.dual_production(state, "p1")


# --- /history/activity re-parsing is cached per seq -------------------------------------------


def test_activity_feed_parses_each_entry_once(monkeypatch: pytest.MonkeyPatch) -> None:
    original = activity.Activity.model_validate_json
    parsed: list[object] = []

    def spy(raw: object, *args: object, **kwargs: object) -> object:
        parsed.append(raw)
        return original(raw, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(activity.Activity, "model_validate_json", staticmethod(spy))
    store = EventStore(":memory:")
    service = StateService(store, ConnectionManager())
    store.commit(GameState(round_number=1), label="initial")
    store.commit(
        GameState(round_number=2),
        label="god-mode-patch",
        activity_json='{"kind":"godmode","action":"x"}',
    )
    feed1 = service.activity_feed()
    feed2 = service.activity_feed()
    assert feed1 == feed2
    # Exactly one row carries activity JSON, and it is parsed only once (cached).
    assert parsed.count('{"kind":"godmode","action":"x"}') == 1
