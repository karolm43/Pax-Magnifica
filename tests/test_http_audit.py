"""Tests for the HTTP-layer and H10 fixes from the 2026-12-01 code audit.

Covers, one test per fix: the strict-mode observer leak (web_data), the read-only
``GET /network/seats``, non-game POSTs during held-play, settle-only-final
``commit_chain`` (move-batch), the ``owned_sources``/``hooks_at`` memoization and the
``/history/activity`` parse cache.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from src.api import web_data
from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.api.connection_manager import ConnectionManager
from src.api.demo_map import build_demo_grid
from src.api.seats import SEAT_TOKEN_HEADER
from src.api.state_service import StateService
from src.core import (
    activity,
    map_anomalies,
    rules_hooks,
    step_settle,
)
from src.core.event_store import EventStore, SnapshotDraft
from src.core.game_state import (
    AgendaPhaseState,
    GameState,
    HeldPlay,
    Phase,
    PlayerState,
    ReactionPause,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import enter_client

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
    client = enter_client(app)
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
    client = enter_client(app)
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
    with rules_hooks.memoize_hooks(state):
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


# --- current_grid: one immutable grid per current_seq ------------------------------------------


def _two_distant_positions(grid: HexGrid) -> tuple[str, str]:
    """Two positions that are NOT adjacent on the plain board (joined only by a wormhole)."""
    positions = sorted(p for p in grid.positions if p != "000")
    for index, first in enumerate(positions):
        for second in positions[index + 1:]:
            if not grid.are_adjacent(first, second):
                return first, second
    raise AssertionError("demo map has no two non-adjacent systems")


def _wormhole_state(grid: HexGrid, pair: tuple[str, str], wormholes: list[str]) -> GameState:
    a, b = pair
    systems = {
        a: SystemState(position=a, system_id=grid.system_id_at(a), wormhole_tokens=wormholes),
        b: SystemState(position=b, system_id=grid.system_id_at(b), wormhole_tokens=wormholes),
    }
    return GameState(round_number=1, systems=systems)


def test_current_grid_is_cached_per_seq_and_survives_later_states(
    registry: StaticDataRegistry,
) -> None:
    """H10: the grid is a per-``current_seq`` copy, so an old snapshot (hold-rewind) keeps the
    adjacency it had when it was taken, even after the live state lost its wormhole tokens."""
    grid = build_demo_grid(registry)
    pair = _two_distant_positions(grid)
    a, b = pair
    state = _wormhole_state(grid, pair, ["ALPHA"])
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    ctx = app.state.ctx
    with_wormhole = ctx.current_grid
    assert with_wormhole.are_adjacent(a, b)
    assert ctx.current_grid is with_wormhole  # same state -> the cached copy, no rebuild

    plain = state.clone()
    for position in pair:
        plain.systems[position].wormhole_tokens = []
    ctx.service.replace_state(plain, label="test:grid")

    without = ctx.current_grid
    assert without is not with_wormhole
    assert not without.are_adjacent(a, b)
    assert with_wormhole.are_adjacent(a, b)  # the old grid was not re-synced in place


def test_edge_rebuild_never_touches_the_grid_a_reader_holds(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``build_edges`` clears every edge first: it must run on a copy, never on the shared grid."""
    grid = build_demo_grid(registry)
    pair = _two_distant_positions(grid)
    state = _wormhole_state(grid, pair, ["ALPHA"])
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    ctx = app.state.ctx
    held = ctx.current_grid
    assert held.are_adjacent(*pair)

    seen: list[bool] = []
    real_sync = map_anomalies.sync_grid

    def spy(current: HexGrid, current_state: GameState) -> None:
        # Mid-sync of the NEXT state: the grid this reader holds must still be intact.
        seen.append(held.are_adjacent(*pair))
        real_sync(current, current_state)

    monkeypatch.setattr(map_anomalies, "sync_grid", spy)
    plain = state.clone()
    for position in pair:
        plain.systems[position].wormhole_tokens = []
    ctx.service.replace_state(plain, label="test:grid")
    fresh = ctx.current_grid
    assert not fresh.are_adjacent(*pair)
    assert seen == [True]


# --- settle_due: one settlement path inside the game lock -------------------------------------


def _rejected_request_state() -> GameState:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", faction="sol", color="green"),
            "p2": PlayerState(player_id="p2", faction="arborec", color="blue"),
        },
    )
    return state


def test_rejected_requests_create_no_snapshot(
    registry: StaticDataRegistry,
) -> None:
    """403/422/404 must not write any snapshot (H10)."""
    app = create_app(
        registry=registry, store=EventStore(":memory:"), initial_state=_rejected_request_state()
    )
    client = enter_client(app)
    service = app.state.service
    size = service.history_info().history_size

    forbidden = client.post("/turn/end", headers={ACTOR_HEADER: "p2"})  # not p2's turn
    assert forbidden.status_code == 403
    assert service.history_info().history_size == size
    # 422 (a rejected move) is just as snapshot-free.
    rejected = client.post(
        "/tactical/move",
        json={"faction": "sol", "fromPosition": "101", "baseType": "carrier", "count": 1},
        headers={ACTOR_HEADER: "p1"},
    )
    assert rejected.status_code == 422
    assert service.history_info().history_size == size
    # A 404 (unknown route) is not a player action either.
    missing = client.post("/no-such-route", headers={ACTOR_HEADER: "p2"})
    assert missing.status_code == 404
    assert service.history_info().history_size == size
    # The AFK bookkeeping is gone (54.12 e): no prefs field records presence any more.
    prefs = service.current_state().players["p2"].private.reaction_prefs
    assert not hasattr(prefs, "afk_strikes") and not hasattr(prefs, "responded")


def test_successful_request_writes_no_extra_snapshot(registry: StaticDataRegistry) -> None:
    """A successful action writes exactly its own snapshot - no "I'm back" bookkeeping (54.12 e)."""
    app = create_app(
        registry=registry, store=EventStore(":memory:"), initial_state=_rejected_request_state()
    )
    client = enter_client(app)
    service = app.state.service
    size = service.history_info().history_size
    assert (
        client.post(
            "/chat/send", json={"player_id": "p1", "text": "hi"}, headers={ACTOR_HEADER: "p1"}
        ).status_code
        == 200
    )
    labels = [label for _seq, label, _current in service.history_entries()]
    assert service.history_info().history_size == size  # chat writes none, presence wrote one
    assert not any("presence" in label for label in labels)


def test_expired_reaction_pause_settles_once_even_for_a_rejected_request(
    registry: StaticDataRegistry,
) -> None:
    """The server clock settles due windows before auth: one snapshot, labelled, no 500."""
    state = _rejected_request_state()
    state.reaction_pause = ReactionPause(
        key="k1",
        event="strategic_action",
        moment="when",
        label="a strategic action is announced",
        opened_at=0.0,
        eligible=["p2"],
    )
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=state,
        now=lambda: 100_000.0,
    )
    client = enter_client(app)
    service = app.state.service
    before = service.history_info().history_size
    assert client.post("/turn/end", headers={ACTOR_HEADER: "p2"}).status_code == 403
    labels = [label for _seq, label, _current in service.history_entries()]
    assert labels[before:] == ["reaction-pause:release"]
    assert service.current_state().reaction_pause is None


def test_settle_due_skips_an_inconsistent_window_instead_of_500(
    registry: StaticDataRegistry,
) -> None:
    """A held window whose card cannot resolve is skipped, not turned into HTTP 500."""
    state = _rejected_request_state()
    state.held_play = HeldPlay.model_construct(
        player_id="p1", card_id="no-such-card", opened_at=0.0, seconds=1.0
    )
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=state,
        now=lambda: 100_000.0,
    )
    client = enter_client(app)
    res = client.post("/turn/end", headers={ACTOR_HEADER: "p1"})
    assert res.status_code < 500


# --- commit_many: multi-snapshot paths are one transaction ------------------------------------


def test_commit_many_writes_nothing_when_a_step_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = EventStore(":memory:")
    service = StateService(store, ConnectionManager())
    start = service.current_seq()

    def boom(*_args: object, **_kwargs: object) -> GameState:
        raise ValueError("settle failed")

    monkeypatch.setattr(step_settle, "settle_step", boom)
    with pytest.raises(ValueError, match="settle failed"):
        service.commit_many(
            [
                (GameState(round_number=2), "tactical:move:101:b0"),
                (GameState(round_number=3), "tactical:move:102:b0"),
            ],
            settle=[False, True],
        )
    assert service.current_seq() == start
    assert store.history_size() == 1  # only the initial snapshot


def test_event_store_commit_many_rolls_the_transaction_back() -> None:
    store = EventStore(":memory:")
    broken = cast(Any, object())  # model_dump_json() raises inside the insert loop
    with pytest.raises(AttributeError):
        store.commit_many(
            [SnapshotDraft(GameState(), "a"), SnapshotDraft(broken, "b")],
            meta={"map": "x"},
        )
    assert store.history_size() == 0
    assert store.current_seq() is None
    assert store.get_meta("map") is None


def test_setup_player_failure_leaves_state_and_map_untouched(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(registry=registry, store=EventStore(":memory:"))
    client = enter_client(app)
    ctx = app.state.ctx
    position = "101"
    tile_before = ctx.current_grid.system_id_at(position)
    seq_before = ctx.service.current_seq()

    def boom(*_args: object, **_kwargs: object) -> GameState:
        raise ValueError("settle failed")

    monkeypatch.setattr(step_settle, "settle_step", boom)
    res = client.post(
        "/setup/player",
        json={
            "player_id": "p1",
            "faction_id": "sol",
            "color": "red",
            "home_position": position,
        },
    )
    assert res.status_code == 422
    assert ctx.service.current_seq() == seq_before
    assert ctx.current_grid.system_id_at(position) == tile_before


def test_new_game_failure_keeps_the_current_save_and_state(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    saves = tmp_path / "saves"
    app = create_app(registry=registry, store=EventStore(":memory:"), saves_dir=saves)
    client = enter_client(app)
    first = [{"faction_id": "sol"}, {"faction_id": "arborec"}]
    assert client.post("/game/new", json={"players": first}).status_code == 200
    state_before = client.get("/state").json()["state"]
    files_before = sorted(p.name for p in saves.iterdir())
    assert files_before

    def boom(*_args: object, **_kwargs: object) -> GameState:
        raise ValueError("settle failed")

    monkeypatch.setattr(step_settle, "settle_step", boom)
    res = client.post("/game/new", json={"players": [{"faction_id": "hacan"}]})
    assert res.status_code == 422
    assert client.get("/state").json()["state"] == state_before
    assert sorted(p.name for p in saves.iterdir()) == files_before


# --- one shared commit helper in the routers (no local copies) --------------------------------


def test_routers_share_the_commit_helper() -> None:
    routers = Path(__file__).resolve().parents[1] / "src" / "api" / "routers"
    offenders = sorted(
        path.name
        for path in routers.glob("*.py")
        if "async def _commit" in path.read_text(encoding="utf-8")
    )
    assert not offenders, f"local _commit copies left: {offenders}"
