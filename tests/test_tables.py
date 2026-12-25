"""Several tables in one server (T-0834, plan D1 = A).

Every request / WebSocket belongs to one table: moves, chat, feed, presence, seats,
connections, game locks, saves, bots, playtest watch and LAN discovery never cross. No
table named = the default table, behaving exactly as before.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import threading
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal, cast

import httpx2 as httpx
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.api import __main__ as main_module
from src.api import bot_runner as bot_runner_module
from src.api import tables as tables_module
from src.api.accounts import SESSION_COOKIE
from src.api.app import create_app
from src.api.bot_runner import BotRunner
from src.api.context import (
    DEFAULT_TABLE_ID,
    TABLE_HEADER,
    TABLE_QUERY,
    UNKNOWN_TABLE_DETAIL,
    AppContext,
    get_ctx,
)
from src.api.lobby_discovery import LobbyDiscovery, LobbyReply
from src.api.playtest_watch import PlaytestWatch
from src.api.schemas import StateEnvelope
from src.api.seats import SEAT_TOKEN_HEADER, Identity
from src.api.tables import TABLE_CLOSE_CODE, UnknownTableError
from src.core import board_graph, rules_hooks, variants
from src.core.event_store import EventStore
from src.core.game_state import ControlType, DecksState, GameState, Phase, PlayerState
from src.core.hex_grid import HexGrid
from src.core.models import BotConfig
from src.core.registry import StaticDataRegistry
from src.engine.actions import Action
from tests.setup_helpers import ApiClientFactory

HOST = "host-token-default"
T2_HOST = "host-token-table-2"
T2 = "table-2"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}
PASSWORD = "correct horse battery"
ContentSet = Literal["official", "pax-1.1"]


def _state(
    *,
    content_set: ContentSet = variants.OFFICIAL,
    round_number: int = 2,
) -> GameState:
    return GameState(
        round_number=round_number,
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
        decks=DecksState(content_set=content_set),
    )


def _with_afk(state: GameState) -> GameState:
    # A private prefs marker (the AFK fields are gone, 54.12 e): acting on one table must not
    # touch another table's state.
    prefs = state.players["p1"].private.reaction_prefs
    prefs.only_involved = True
    return state


def _invalid_state(round_number: int, content_set: ContentSet = variants.OFFICIAL) -> GameState:
    state = _state(content_set=content_set, round_number=round_number)
    state.players["p1"].commodities = -1
    return state


def _make_app(
    registry: StaticDataRegistry,
    *,
    initial_state: GameState | None = None,
    network: bool = False,
    public: bool = False,
    saves_dir: Path | None = None,
    bug_reports_dir: Path | None = None,
    accounts_path: Path | None = None,
    bots: bool = False,
    bot_config: BotConfig | None = None,
    discovery_port: int | None = None,
    now: Callable[[], float] | None = None,
    host_token: str | None = HOST,
) -> FastAPI:
    return create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=initial_state if initial_state is not None else _state(),
        network=network,
        public=public,
        host_token=host_token,
        saves_dir=saves_dir,
        bug_reports_dir=bug_reports_dir,
        accounts_path=accounts_path,
        bots=bots,
        bot_config=bot_config,
        now=now,
        discovery_port=discovery_port,
        public_port=5173,
    )


def _add_table(
    app: FastAPI,
    table_id: str = T2,
    *,
    initial_state: GameState | None = None,
    store: EventStore | None = None,
    network: bool | None = None,
    public: bool | None = None,
    host_token: str | None = T2_HOST,
    bots: bool | None = None,
    bot_config: BotConfig | None = None,
) -> AppContext:
    ctx: AppContext = app.state.tables.create(
        table_id,
        initial_state=initial_state
        if initial_state is not None
        else _state(content_set=variants.PAX, round_number=7),
        store=store if store is not None else EventStore(":memory:"),
        network=network,
        public=public,
        host_token=host_token,
        bots=bots,
        bot_config=bot_config,
    )
    return ctx


def _ctx(app: FastAPI, table_id: str | None = None) -> AppContext:
    ctx: AppContext | None = app.state.tables.get(table_id)
    assert ctx is not None
    return ctx


def _tokens(client: TestClient, table_id: str | None, host_token: str) -> dict[str, str]:
    headers = {SEAT_TOKEN_HEADER: host_token}
    if table_id is not None:
        headers[TABLE_HEADER] = table_id
    res = client.post("/network/seats", headers=headers)
    assert res.status_code == 200, res.text
    return {seat["player_id"]: seat["token"] for seat in res.json()["seats"]}


async def _yield_until(predicate: Callable[[], bool], *, timeout: float = 30.0) -> None:
    """Let the loop run (no fixed sleep) until ``predicate`` is true or time out."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not predicate():
        if loop.time() > deadline:
            raise AssertionError(f"condition not reached within {timeout:g}s")
        await asyncio.sleep(0)


async def _within[T](what: str, awaitable: Awaitable[T], *, timeout: float = 30.0) -> T:
    """Await an event-driven operation, with a wide guard so a broken one fails, not hangs."""
    try:
        return await asyncio.wait_for(awaitable, timeout=timeout)
    except TimeoutError as exc:
        raise AssertionError(f"{what} did not finish within {timeout:g}s") from exc


async def _entered(started: threading.Event, what: str) -> None:
    """Wait for a route to enter; the pool thread itself is bounded too, not just the await."""
    if not await _within(what, asyncio.to_thread(started.wait, 20.0)):
        raise AssertionError(f"{what} did not happen within 20s")


def _watch(ctx: AppContext, root: Path) -> PlaytestWatch:
    return PlaytestWatch(
        root=root,
        registry=lambda: ctx.registry,
        save_name=lambda: ctx.save_name,
        now=ctx.service.now,
        history=lambda limit: [
            (seq, label, author)
            for seq, label, author, _snapshot in ctx.service.recent_steps(limit)
        ],
    )


# --- Unknown table, transport, default unchanged ---------------------------------------------


def test_unknown_table_is_404_and_websocket_closes_cleanly(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    app = _make_app(registry)
    _add_table(app)
    client = api_client(app)

    assert client.get("/state").json()["state"]["round_number"] == 2
    assert (
        client.get("/state", headers={TABLE_HEADER: T2}).json()["state"]["round_number"] == 7
    )
    assert client.get(f"/state?{TABLE_QUERY}={T2}").json()["state"]["round_number"] == 7
    # Header wins over the query param.
    assert (
        client.get(f"/state?{TABLE_QUERY}=missing", headers={TABLE_HEADER: T2}).json()[
            "state"
        ]["round_number"]
        == 7
    )
    unknown = client.get("/state", headers={TABLE_HEADER: "missing"})
    assert unknown.status_code == 404
    assert unknown.json() == {"detail": UNKNOWN_TABLE_DETAIL}
    assert client.get(f"/state?{TABLE_QUERY}=missing").status_code == 404
    assert client.post("/turn/pass", headers={TABLE_HEADER: "missing"}).status_code == 404

    with (
        pytest.raises(WebSocketDisconnect) as closed,
        client.websocket_connect(f"/ws?{TABLE_QUERY}=missing") as socket,
    ):
        socket.receive_json()
    assert closed.value.code == TABLE_CLOSE_CODE


def test_websocket_uses_the_named_table(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    app = _make_app(registry)
    _add_table(app)
    client = api_client(app)
    with client.websocket_connect(f"/ws?{TABLE_QUERY}={T2}") as socket:
        first = socket.receive_json()
    assert first["state"]["round_number"] == 7


def test_default_table_without_table_id_is_the_default_table(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    app = _make_app(registry)
    _add_table(app)
    client = api_client(app)
    no_header = client.get("/state").json()["state"]
    explicit = client.get("/state", headers={TABLE_HEADER: DEFAULT_TABLE_ID}).json()["state"]
    assert no_header == explicit
    assert no_header["round_number"] == 2
    assert client.post("/god-mode/patch", json={"round_number": 3}).status_code == 200
    assert client.get("/state").json()["state"]["round_number"] == 3
    assert _ctx(app, T2).service.current_state().round_number == 7


# --- Seat tokens -----------------------------------------------------------------------------


def test_seat_token_of_one_table_is_refused_at_another(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    app = _make_app(registry, network=True)
    _add_table(app, network=True)
    client = api_client(app)
    tokens1 = _tokens(client, None, HOST)
    tokens2 = _tokens(client, T2, T2_HOST)

    def as_seat(token: str, table_id: str | None = None) -> dict[str, str]:
        headers = {SEAT_TOKEN_HEADER: token, **REMOTE}
        if table_id is not None:
            headers[TABLE_HEADER] = table_id
        return headers

    assert client.get("/state", headers=as_seat(tokens1["p1"])).status_code == 200
    assert client.get("/state", headers=as_seat(tokens2["p1"], T2)).status_code == 200
    assert client.get("/state", headers=as_seat(tokens1["p1"], T2)).status_code == 401
    assert client.get("/state", headers=as_seat(tokens2["p1"])).status_code == 401
    with (
        pytest.raises(WebSocketDisconnect) as closed,
        client.websocket_connect(
            f"/ws?{TABLE_QUERY}={T2}&token={tokens1['p1']}", headers=REMOTE
        ) as socket,
    ):
        socket.receive_json()
    assert closed.value.code == 4401


# --- Isolation: move, chat, feed, presence, WebSocket ---------------------------------------


def test_move_chat_feed_and_presence_are_isolated(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    app = _make_app(registry, initial_state=_with_afk(_state(round_number=2)))
    t2_ctx = _add_table(
        app, initial_state=_with_afk(_state(content_set=variants.PAX, round_number=7))
    )
    client = api_client(app)
    t2_before = t2_ctx.service.current_state()
    t2_feed_before = client.get("/history/activity", headers={TABLE_HEADER: T2}).json()

    moved = client.post("/turn/pass", headers={"X-Actor-Id": "p1"})
    assert moved.status_code == 200, moved.text

    default_state = _ctx(app).service.current_state()
    assert default_state.players["p1"].passed is True
    default_prefs = default_state.players["p1"].private.reaction_prefs
    assert default_prefs.only_involved is True  # the marker itself is untouched by the move
    t2_state = t2_ctx.service.current_state()
    assert t2_state.round_number == 7
    assert t2_state.players["p1"].passed is False
    t2_prefs = t2_state.players["p1"].private.reaction_prefs
    assert t2_prefs.only_involved is True
    assert t2_before.players["p1"].passed is False

    default_feed = client.get("/history/activity").json()
    t2_feed = client.get("/history/activity", headers={TABLE_HEADER: T2}).json()
    assert len(default_feed["entries"]) > len(t2_feed_before["entries"])
    assert t2_feed == t2_feed_before

    sent = client.post(
        "/chat/send",
        json={"player_id": "p1", "text": "hello from the default table"},
        headers={"X-Actor-Id": "p1"},
    )
    assert sent.status_code == 200, sent.text
    assert client.get("/chat?player=p1").json()["messages"][0]["text"] == (
        "hello from the default table"
    )
    assert client.get("/chat?player=p1", headers={TABLE_HEADER: T2}).json()["messages"] == []

    sent_t2 = client.post(
        "/chat/send",
        json={"player_id": "p1", "text": "hello from table two"},
        headers={TABLE_HEADER: T2, "X-Actor-Id": "p1"},
    )
    assert sent_t2.status_code == 200, sent_t2.text
    t2_messages = client.get("/chat?player=p1", headers={TABLE_HEADER: T2}).json()["messages"]
    assert [m["text"] for m in t2_messages] == ["hello from table two"]
    default_messages = client.get("/chat?player=p1").json()["messages"]
    assert [m["text"] for m in default_messages] == ["hello from the default table"]


def test_websocket_broadcast_is_isolated_and_binds_its_table_context(
    registry: StaticDataRegistry,
    api_client: ApiClientFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = _make_app(registry)
    t2_ctx = _add_table(app)
    default_ctx = _ctx(app)
    client = api_client(app)
    default_calls: list[object] = []
    t2_calls: list[object] = []
    for ctx, calls in ((default_ctx, default_calls), (t2_ctx, t2_calls)):
        original = ctx.manager.broadcast_json

        async def spy(payload: object, *, _original: Callable[[object], Any] = original,
                      _calls: list[object] = calls) -> None:
            _calls.append(payload)
            await _original(payload)

        monkeypatch.setattr(ctx.manager, "broadcast_json", spy)

    seen_envelopes: list[tuple[object, bool]] = []
    original_envelope = t2_ctx.service.envelope

    def spy_envelope(identity: Identity | None = None) -> StateEnvelope:
        seen_envelopes.append(
            (rules_hooks.bound_registry(), board_graph.bound_grid() is not None)
        )
        return original_envelope(identity)

    monkeypatch.setattr(t2_ctx.service, "envelope", spy_envelope)

    with (
        client.websocket_connect("/ws") as ws1,
        client.websocket_connect(f"/ws?{TABLE_QUERY}={T2}") as ws2,
    ):
        assert ws1.receive_json()["state"]["round_number"] == 2
        assert ws2.receive_json()["state"]["round_number"] == 7
        assert seen_envelopes == [(t2_ctx.registry, True)]

        moved = client.post("/turn/pass", headers={"X-Actor-Id": "p1"})
        assert moved.status_code == 200, moved.text
        assert ws1.receive_json()["type"] == "changed"
        assert ws1.receive_json()["type"] == "map"
        assert default_calls
        assert t2_calls == []

        before_default_calls = len(default_calls)
        chatted = client.post(
            "/chat/send",
            json={"player_id": "p1", "text": "only table two"},
            headers={TABLE_HEADER: T2, "X-Actor-Id": "p1"},
        )
        assert chatted.status_code == 200, chatted.text
        assert ws2.receive_json() == {"type": "chat", "seq": 1}
        assert len(t2_calls) == 1
        assert len(default_calls) == before_default_calls


# --- Core context per request / per table lock ----------------------------------------------


def test_official_and_pax_tables_bind_their_own_core_context(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    app = _make_app(registry)
    _add_table(app)

    @app.get("/test/bound")
    def bound(ctx: AppContext = Depends(get_ctx)) -> dict[str, object]:
        grid = board_graph.bound_grid()
        bound_registry = rules_hooks.bound_registry()
        return {
            "bound": getattr(bound_registry, "content_set", None),
            "ctx": ctx.registry.content_set,
            "grid": grid is not None and grid.positions == ctx.current_grid.positions,
        }

    client = api_client(app)
    assert client.get("/test/bound").json() == {
        "bound": variants.OFFICIAL,
        "ctx": variants.OFFICIAL,
        "grid": True,
    }
    assert client.get("/test/bound", headers={TABLE_HEADER: T2}).json() == {
        "bound": variants.PAX,
        "ctx": variants.PAX,
        "grid": True,
    }


def test_per_table_game_lock_does_not_block_another_table(
    registry: StaticDataRegistry,
) -> None:
    app = _make_app(registry)
    _add_table(app)
    entered = asyncio.Event()
    release = asyncio.Event()
    events: list[str] = []

    @app.post("/test/slow")
    async def slow(ctx: AppContext = Depends(get_ctx)) -> dict[str, object]:
        events.append(f"enter:{ctx.registry.content_set}")
        entered.set()
        await release.wait()
        events.append("exit")
        return {"round": ctx.service.current_state().round_number}

    async def scenario() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            slow_task = asyncio.create_task(client.post("/test/slow"))
            await entered.wait()
            other_task = asyncio.create_task(
                client.post(
                    "/turn/pass",
                    headers={TABLE_HEADER: T2, "X-Actor-Id": "p1"},
                )
            )
            release_wait = asyncio.create_task(release.wait())
            done, _pending = await asyncio.wait(
                {other_task, release_wait}, return_when=asyncio.FIRST_COMPLETED
            )
            if other_task not in done:
                release.set()
                await slow_task
                raise AssertionError("table 2 waited on table 1's game lock")
            release_wait.cancel()
            res = await other_task
            assert res.status_code == 200, res.text
            assert not slow_task.done()
            release.set()
            slow_res = await slow_task
            assert slow_res.status_code == 200
            assert slow_res.json() == {"round": 2}

    try:
        asyncio.run(scenario())
    finally:
        _ctx(app).service.close()
        _ctx(app, T2).service.close()
    assert events == [
        f"enter:{variants.OFFICIAL}",
        "exit",
    ]


# --- Bots -----------------------------------------------------------------------------------


def test_one_bot_runner_per_table_and_self_posts_carry_table_id(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = registry.engine_config.bot.model_copy(
        update={"executor": "inline", "move_delay_s": 0.0, "combat_round_gap_s": 0.0}
    )
    app = _make_app(registry, bots=True, bot_config=config)
    bot_state = _state(content_set=variants.PAX, round_number=7)
    bot_state.players["p1"].control_type = ControlType.BOT
    bot_state.players["p1"].difficulty = "EASY"
    t2_ctx = _add_table(app, initial_state=bot_state)
    default_runner = app.state.bot_runner
    t2_runner = app.state.tables.runner(T2)
    assert default_runner is not None and t2_runner is not None
    assert default_runner is not t2_runner
    assert default_runner.table_id == DEFAULT_TABLE_ID
    assert t2_runner.table_id == T2
    assert default_runner.ctx is _ctx(app)
    assert t2_runner.ctx is t2_ctx

    posted: list[dict[str, str]] = []

    async def fake_post(
        _app: FastAPI, _path: str, _body: object, headers: dict[str, str]
    ) -> tuple[int, bytes]:
        posted.append(dict(headers))
        return 200, b"{}"

    monkeypatch.setattr(bot_runner_module, "asgi_post", fake_post)
    monkeypatch.setattr(bot_runner_module, "request_for", lambda _action: ("/turn/pass", {}))
    action = cast(Action, SimpleNamespace(player_id="p1", kind="turn_pass"))

    async def post_both() -> None:
        assert await default_runner._post(action, 1)  # noqa: SLF001
        assert await t2_runner._post(action, 1)  # noqa: SLF001

    try:
        asyncio.run(post_both())
        assert [headers[TABLE_HEADER] for headers in posted] == [DEFAULT_TABLE_ID, T2]
        assert posted[0][SEAT_TOKEN_HEADER] == _ctx(app).seats.bot_token
        assert posted[1][SEAT_TOKEN_HEADER] == t2_ctx.seats.bot_token

        seen: list[tuple[object, bool]] = []

        def spy_legal(_obs: Any, _ctx: Any) -> list[Action]:
            seen.append(
                (rules_hooks.bound_registry(), board_graph.bound_grid() is not None)
            )
            return []

        monkeypatch.setattr(bot_runner_module, "legal_actions", spy_legal)

        async def step_t2() -> None:
            rules_hooks.bind_registry(None)
            board_graph.bind_grid_provider(None)
            assert await t2_runner.step() is False

        asyncio.run(step_t2())
        assert seen == [(t2_ctx.registry, True)]
    finally:
        asyncio.run(default_runner.stop())
        asyncio.run(t2_runner.stop())


def test_closing_a_table_stops_runner_and_sockets_and_forgets_it(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    config = registry.engine_config.bot.model_copy(
        update={"executor": "inline", "move_delay_s": 0.0, "combat_round_gap_s": 0.0}
    )
    app = _make_app(registry, bots=True, bot_config=config)
    t2_ctx = _add_table(app)
    runner = app.state.tables.runner(T2)
    assert runner is not None
    client = api_client(app)
    with client.websocket_connect(f"/ws?{TABLE_QUERY}={T2}") as socket:
        assert socket.receive_json()["state"]["round_number"] == 7
        assert runner._task is not None  # noqa: SLF001
        assert t2_ctx.manager.connection_count == 1
        assert client.portal is not None
        client.portal.call(app.state.tables.close, T2)
        assert app.state.tables.get(T2) is None
        assert app.state.tables.ids() == [DEFAULT_TABLE_ID]
        assert runner._task is None  # noqa: SLF001
        assert t2_ctx.manager.connection_count == 0
        with pytest.raises(WebSocketDisconnect):
            socket.receive_json()
    assert client.get("/state", headers={TABLE_HEADER: T2}).status_code == 404
    with pytest.raises(UnknownTableError):
        asyncio.run(app.state.tables.close(T2))
    with pytest.raises(ValueError):
        asyncio.run(app.state.tables.close(DEFAULT_TABLE_ID))


# --- Saves ----------------------------------------------------------------------------------


def test_each_table_has_its_own_saves_and_game_new_load_stay_in_that_table(
    registry: StaticDataRegistry,
    tmp_path: Path,
    api_client: ApiClientFactory,
) -> None:
    saves = tmp_path / "saves"
    app = _make_app(registry, saves_dir=saves, initial_state=_state(round_number=2))
    t2_ctx: AppContext = app.state.tables.create(
        T2, initial_state=_state(round_number=9)
    )
    client = api_client(app)
    default_players = [{"faction_id": "sol"}, {"faction_id": "arborec"}]
    t2_players = [{"faction_id": "hacan"}, {"faction_id": "sol"}, {"faction_id": "arborec"}]

    assert client.post("/game/new", json={"players": default_players}).status_code == 200
    default_saves_before = {
        entry["name"]
        for entry in client.get("/saves").json()["saves"]
    }
    assert default_saves_before
    assert (
        client.post(
            "/game/new", json={"players": t2_players}, headers={TABLE_HEADER: T2}
        ).status_code
        == 200
    )

    default_saves = client.get("/saves").json()
    t2_saves = client.get("/saves", headers={TABLE_HEADER: T2}).json()
    assert default_saves["enabled"] is True and t2_saves["enabled"] is True
    default_names = {entry["name"] for entry in default_saves["saves"]}
    assert default_names == default_saves_before  # table two's new game is not here
    assert len(default_names) == len(list(saves.glob("*.db")))
    t2_names = {entry["name"] for entry in t2_saves["saves"]}
    assert len(t2_names) == len(list((saves / "tables" / T2).glob("*.db")))
    assert any(entry["current"] for entry in t2_saves["saves"])

    assert len(_ctx(app).service.current_state().players) == 2
    assert len(t2_ctx.service.current_state().players) == 3

    # Distinctly named valid saves in each directory to prove cross-load refusal.
    default_cross = saves / "cross-default.db"
    default_store = EventStore(default_cross)
    default_store.commit(_state(round_number=3), label="test")
    default_store.close()
    t2_cross = saves / "tables" / T2 / "cross-table-two.db"
    t2_store = EventStore(t2_cross)
    t2_store.commit(_state(content_set=variants.PAX, round_number=11), label="test")
    t2_store.close()
    default_name = next(iter(default_names))
    assert (
        client.post("/saves/load", json={"name": t2_cross.name}).status_code == 422
    )
    assert (
        client.post(
            "/saves/load", json={"name": default_cross.name}, headers={TABLE_HEADER: T2}
        ).status_code
        == 422
    )
    assert len(t2_ctx.service.current_state().players) == 3

    loaded = client.post(
        "/saves/load", json={"name": t2_cross.name}, headers={TABLE_HEADER: T2}
    )
    assert loaded.status_code == 200, loaded.text
    assert t2_ctx.service.current_state().round_number == 11
    assert len(_ctx(app).service.current_state().players) == 2
    assert {
        entry["name"] for entry in client.get("/saves").json()["saves"]
    } == default_names | {default_cross.name}
    assert default_name


def test_server_restart_resumes_the_default_table_save_as_today(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(main_module, "SAVES_DIR", tmp_path / "saves")
    monkeypatch.setattr(main_module, "BUG_REPORTS_DIR", tmp_path / "bug_reports")
    monkeypatch.setattr(main_module, "LAB_DIR", tmp_path / "lab")
    args = main_module.build_parser().parse_args(["--no-bots"])
    players = [{"faction_id": "sol"}, {"faction_id": "arborec"}]

    first = main_module.build_server_app(args, public_port=5173)
    with TestClient(first) as client:
        assert client.post("/game/new", json={"players": players}).status_code == 200
        assert client.post("/god-mode/patch", json={"round_number": 4}).status_code == 200
        before = client.get("/state").json()["state"]

    second = main_module.build_server_app(args, public_port=5173)
    with TestClient(second) as client:
        assert client.get("/state").json()["state"] == before
        assert client.get("/state").json()["state"]["round_number"] == 4


# --- Account / admin routes -----------------------------------------------------------------


def test_account_and_admin_routes_are_table_independent_off_lock_and_commit_nothing(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    app = _make_app(
        registry,
        accounts_path=tmp_path / "accounts.sqlite",
        initial_state=_with_afk(_state(round_number=2)),
    )
    t2_ctx = _add_table(app, initial_state=_with_afk(_state(round_number=7)))
    default_ctx = _ctx(app)
    default_seq = default_ctx.service.current_seq()
    t2_seq = t2_ctx.service.current_seq()
    invite_token: list[str] = []

    async def scenario() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            async with default_ctx.game_lock, t2_ctx.game_lock:
                bad_login = await _within(
                    "the bad login",
                    client.post(
                        "/account/login",
                        json={"nick": "Nobody", "password": "wrong wrong"},
                        headers={TABLE_HEADER: T2, "X-Actor-Id": "p1"},
                    ),
                )
                assert bad_login.status_code == 401
                invited = await _within(
                    "the invite",
                    client.post(
                        "/admin/invites",
                        json={},
                        headers={TABLE_HEADER: "missing", "X-Actor-Id": "p1"},
                    ),
                )
                assert invited.status_code == 201, invited.text
                invite_token.append(str(invited.json()["token"]))

            assert default_ctx.service.current_seq() == default_seq
            assert t2_ctx.service.current_seq() == t2_seq

            registered = await client.post(
                "/account/register",
                json={
                    "invite_token": invite_token[0],
                    "nick": "Alice",
                    "password": PASSWORD,
                },
                headers={TABLE_HEADER: T2},
            )
            assert registered.status_code == 201, registered.text
            me = await client.get("/account/me", headers={TABLE_HEADER: "missing"})
            assert me.status_code == 200, me.text
            assert me.json()["nick"] == "Alice"

    asyncio.run(scenario())
    assert default_ctx.service.current_seq() == default_seq
    assert t2_ctx.service.current_seq() == t2_seq
    for ctx in (default_ctx, t2_ctx):
        prefs = ctx.service.current_state().players["p1"].private.reaction_prefs
        assert prefs.only_involved is True


# --- Playtest watch / request capture -------------------------------------------------------


def test_playtest_watch_and_request_capture_use_the_request_table(
    registry: StaticDataRegistry,
    tmp_path: Path,
    api_client: ApiClientFactory,
) -> None:
    app = _make_app(registry)
    t2_ctx = _add_table(app)
    default_ctx = _ctx(app)
    t2_reports = tmp_path / "t2_reports"
    default_reports = tmp_path / "default_reports"
    # Only table two is watched at first: the capture gate must read its service.
    t2_ctx.service.set_playtest_watch(_watch(t2_ctx, t2_reports))
    client = api_client(app)

    broken_t2 = _invalid_state(8, variants.PAX)
    res_t2 = client.put(
        "/state",
        json=broken_t2.model_dump(mode="json"),
        headers={TABLE_HEADER: T2, "X-Actor-Id": "p2"},
    )
    assert res_t2.status_code == 200, res_t2.text
    t2_folders = sorted(p for p in t2_reports.iterdir() if p.is_dir())
    assert len(t2_folders) == 1
    request_t2 = json.loads((t2_folders[0] / "request.json").read_text(encoding="utf-8"))
    assert request_t2["method"] == "PUT"
    assert request_t2["path"] == "/state"
    assert request_t2["actor"] == "p2"
    assert request_t2["body"]["round_number"] == 8
    assert not default_reports.exists()

    default_ctx.service.set_playtest_watch(_watch(default_ctx, default_reports))
    broken_default = _invalid_state(9)
    res_default = client.put(
        "/state",
        json=broken_default.model_dump(mode="json"),
        headers={"X-Actor-Id": "p1"},
    )
    assert res_default.status_code == 200, res_default.text
    default_folders = sorted(p for p in default_reports.iterdir() if p.is_dir())
    assert len(default_folders) == 1
    request_default = json.loads(
        (default_folders[0] / "request.json").read_text(encoding="utf-8")
    )
    assert request_default["actor"] == "p1"
    assert request_default["body"]["round_number"] == 9
    assert len([p for p in t2_reports.iterdir() if p.is_dir()]) == 1


def test_build_server_app_installs_playtest_watch_on_new_tables(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(main_module, "SAVES_DIR", tmp_path / "saves")
    monkeypatch.setattr(main_module, "BUG_REPORTS_DIR", tmp_path / "bug_reports")
    monkeypatch.setattr(main_module, "LAB_DIR", tmp_path / "lab")
    args = main_module.build_parser().parse_args(
        ["--no-bots", "--save", str(tmp_path / "game.db")]
    )
    app = main_module.build_server_app(args, public_port=5173)
    ctx2 = _add_table(app)
    try:
        assert _ctx(app).service.playtest_watch_active is True
        assert ctx2.service.playtest_watch_active is True
    finally:
        _ctx(app).service.close()
        ctx2.service.close()


# --- LAN discovery --------------------------------------------------------------------------


def _free_udp_port() -> int:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _scan(port: int) -> list[LobbyReply]:
    scanner = LobbyDiscovery(
        server_id="scanner",
        http_port=1,
        ad=lambda: None,
        listed=lambda: False,
        port=port,
    )
    return scanner.scan()


def test_lan_discovery_advertises_only_the_default_table(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    port = _free_udp_port()
    app = _make_app(registry, discovery_port=port)
    _add_table(app)
    client = api_client(app)
    assert client.post("/lobby/open", json={"name": "Default table"}).status_code == 200
    assert (
        client.post(
            "/lobby/open", json={"name": "Second table"}, headers={TABLE_HEADER: T2}
        ).status_code
        == 200
    )
    assert client.get("/lobby", headers={TABLE_HEADER: T2}).json()["name"] == "Second table"
    found = _scan(port)
    assert [reply.ad.name for reply in found] == ["Default table"]


# --- Public mode ----------------------------------------------------------------------------


def test_public_mode_table_oracle_and_credentials(
    registry: StaticDataRegistry,
    api_client: ApiClientFactory,
    tmp_path: Path,
) -> None:
    """Unknown and known tables are indistinguishable without a valid credential."""
    app = _make_app(
        registry, public=True, accounts_path=tmp_path / "accounts.sqlite"
    )
    _add_table(app)
    anon = api_client(app)
    admin = api_client(app)
    app.state.accounts.create_admin("Root", PASSWORD)
    login = admin.post(
        "/account/login", json={"nick": "Root", "password": PASSWORD}
    )
    assert login.status_code == 200, login.text
    admin_cookie = admin.cookies.get(SESSION_COOKIE)
    assert admin_cookie
    cookie_header = {"Cookie": f"{SESSION_COOKIE}={admin_cookie}"}

    def assert_same_http(
        headers_for: Callable[[str], dict[str, str]], expected: int, detail: str | None = None
    ) -> None:
        known = anon.get("/state", headers={TABLE_HEADER: T2, **headers_for(T2)})
        unknown = anon.get("/state", headers={TABLE_HEADER: "missing", **headers_for("missing")})
        assert known.status_code == unknown.status_code == expected
        assert known.json() == unknown.json()
        if detail is not None:
            assert known.json()["detail"] == detail

    assert_same_http(lambda _: {}, 401, "Join the game from the lobby first.")
    assert_same_http(
        lambda _: {SEAT_TOKEN_HEADER: "garbage"},
        401,
        "Join the game from the lobby first.",
    )
    assert_same_http(
        lambda _: {"Cookie": f"{SESSION_COOKIE}=garbage"},
        401,
        "Join the game from the lobby first.",
    )

    # Missing/garbage credentials on public paths and POSTs too.
    for method, path in (("GET", "/network/me"), ("POST", "/turn/pass")):
        for header_value in ({}, {SEAT_TOKEN_HEADER: "garbage"}):
            for table_id in (T2, "missing"):
                res = anon.request(
                    method,
                    path,
                    headers={TABLE_HEADER: table_id, **header_value},
                )
                assert res.status_code == 401, (method, path, table_id, res.text)

    # WebSocket: same close code for known and unknown without a valid credential.
    for table_id in (T2, "missing"):
        for query, headers in (
            ("", {}),
            ("&token=garbage", {}),
            ("", {**cookie_header, "Cookie": f"{SESSION_COOKIE}=garbage"}),
        ):
            with (
                pytest.raises(WebSocketDisconnect) as closed,
                anon.websocket_connect(
                    f"/ws?{TABLE_QUERY}={table_id}{query}", headers=headers
                ) as socket,
            ):
                socket.receive_json()
            assert closed.value.code == 4401, (table_id, query, headers)

    # A valid seat token works on its table; it cannot validate an unknown table.
    assert anon.get(
        "/state", headers={TABLE_HEADER: T2, SEAT_TOKEN_HEADER: T2_HOST}
    ).json()["state"]["round_number"] == 7
    assert anon.get(
        "/state", headers={TABLE_HEADER: "missing", SEAT_TOKEN_HEADER: T2_HOST}
    ).status_code == 401
    with anon.websocket_connect(f"/ws?{TABLE_QUERY}={T2}&token={T2_HOST}") as socket:
        assert socket.receive_json()["state"]["round_number"] == 7
    with (
        pytest.raises(WebSocketDisconnect) as closed,
        anon.websocket_connect(f"/ws?{TABLE_QUERY}=missing&token={T2_HOST}") as socket,
    ):
        socket.receive_json()
    assert closed.value.code == 4401

    # A valid account session gets the known table and 404 for an unknown one.
    assert admin.get("/state", headers={TABLE_HEADER: T2}).status_code == 200
    unknown = admin.get("/state", headers={TABLE_HEADER: "missing"})
    assert unknown.status_code == 404
    assert unknown.json() == {"detail": UNKNOWN_TABLE_DETAIL}
    with admin.websocket_connect(
        f"/ws?{TABLE_QUERY}={T2}", headers=cookie_header
    ) as socket:
        assert socket.receive_json()["state"]["round_number"] == 7
    with (
        pytest.raises(WebSocketDisconnect) as closed,
        admin.websocket_connect(
            f"/ws?{TABLE_QUERY}=missing", headers=cookie_header
        ) as socket,
    ):
        socket.receive_json()
    assert closed.value.code == TABLE_CLOSE_CODE


# --- Rework items (attempt 2) ---------------------------------------------------------------


def test_unknown_table_does_not_404_static_paths_or_options(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    app = _make_app(registry)
    _add_table(app)
    client = api_client(app)
    unknown = {TABLE_HEADER: "missing"}
    for path in ("/factions", "/rules", "/components", "/engine/config"):
        res = client.get(path, headers=unknown)
        assert res.status_code == 200, (path, res.status_code, res.text)
    preflight = client.options(
        "/state",
        headers={
            **unknown,
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight.status_code != 404, preflight.text
    assert preflight.status_code < 500


def test_close_waits_for_in_flight_request_and_refuses_queued(
    registry: StaticDataRegistry,
) -> None:
    app = _make_app(
        registry,
        initial_state=_state(round_number=2),
    )
    t2_ctx = _add_table(app, initial_state=_state(round_number=7))
    entered = asyncio.Event()
    release = asyncio.Event()
    events: list[str] = []

    @app.post("/test/slow")
    async def slow(ctx: AppContext = Depends(get_ctx)) -> dict[str, int]:
        events.append("enter")
        entered.set()
        await release.wait()
        events.append("exit")
        return {"round": ctx.service.current_state().round_number}

    @app.post("/test/queued")
    async def queued() -> dict[str, bool]:
        events.append("queued")
        return {"ok": True}

    async def scenario() -> tuple[int, int, int]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            in_flight = asyncio.create_task(
                client.post("/test/slow", headers={TABLE_HEADER: T2})
            )
            await entered.wait()
            queued_task = asyncio.create_task(
                client.post("/test/queued", headers={TABLE_HEADER: T2})
            )
            await _yield_until(
                lambda: bool(getattr(t2_ctx.game_lock, "_waiters", None))
            )
            closing = asyncio.create_task(app.state.tables.close(T2))
            await _yield_until(lambda: t2_ctx.closing)
            assert not closing.done()
            assert not queued_task.done()
            release.set()
            first = await in_flight
            assert first.status_code == 200, first.text
            assert first.json() == {"round": 7}
            refused = await queued_task
            await closing
            return first.status_code, refused.status_code, first.json()["round"]

    try:
        first_status, refused_status, round_number = asyncio.run(scenario())
    finally:
        _ctx(app).service.close()
    assert (first_status, refused_status, round_number) == (200, 404, 7)
    assert events == ["enter", "exit"]
    assert app.state.tables.get(T2) is None
    assert t2_ctx.closing is True
    assert t2_ctx.manager.connection_count == 0


def test_close_drains_slow_threadpool_get_and_refuses_late_requests(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    """Item 1/4: a GET reading the store blocks close until it finishes; reopen is refused."""
    app = _make_app(
        registry,
        initial_state=_state(round_number=2),
        saves_dir=tmp_path / "saves",
    )
    t2_ctx = app.state.tables.create(T2, initial_state=_state(round_number=7))
    started = threading.Event()
    release = threading.Event()

    @app.get("/test/slow-read")
    def slow_read(ctx: AppContext = Depends(get_ctx)) -> dict[str, int]:
        started.set()
        assert release.wait()
        return {"round": ctx.service.current_state().round_number}

    async def scenario() -> tuple[int, int, bool]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            slow_get = asyncio.create_task(
                client.get("/test/slow-read", headers={TABLE_HEADER: T2})
            )
            try:
                await _entered(started, "the slow GET to start")
                closing = asyncio.create_task(app.state.tables.close(T2))
                await _yield_until(lambda: t2_ctx.closing)
                await _yield_until(lambda: t2_ctx.in_flight == 1)
                assert not closing.done()
                late = await _within(
                    "the late GET", client.get("/state", headers={TABLE_HEADER: T2})
                )
                assert late.status_code == 404
                with pytest.raises(ValueError, match="closing"):
                    app.state.tables.create(T2, initial_state=_state())
                release.set()
                got = await _within("the slow GET to return", slow_get)
                assert got.status_code == 200, got.text
                assert got.json() == {"round": 7}
                await _within("the close to finish", closing)
                return got.status_code, got.json()["round"], app.state.tables.get(T2) is None
            finally:
                started.set()
                release.set()

    try:
        got_status, got_round, gone = asyncio.run(scenario())
    finally:
        started.set()
        release.set()
        _ctx(app).service.close()
    assert (got_status, got_round, gone) == (200, 7, True)
    assert t2_ctx.closing is True
    assert t2_ctx.in_flight == 0
    assert not any(owner == T2 for owner in app.state.tables._dir_owner.values())
    assert not any(owner == T2 for owner in app.state.tables._store_owner.values())


def test_close_timeout_logs_table_and_never_closes_store_under_a_writer(
    registry: StaticDataRegistry,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Item 2: a shared bounded timeout logs the table, leaves the store open."""
    app = _make_app(
        registry,
        initial_state=_state(round_number=2),
        saves_dir=tmp_path / "saves",
    )
    t2_ctx = app.state.tables.create(T2, initial_state=_state(round_number=7))
    app.state.tables.close_timeout = 0.05
    started = threading.Event()
    release = threading.Event()

    @app.get("/test/slow-read")
    def slow_read(ctx: AppContext = Depends(get_ctx)) -> dict[str, int]:
        started.set()
        assert release.wait()
        return {"round": ctx.service.current_state().round_number}

    async def scenario() -> tuple[int, int, bool]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            slow_get = asyncio.create_task(
                client.get("/test/slow-read", headers={TABLE_HEADER: T2})
            )
            try:
                await _entered(started, "the slow GET to start")
                closing = asyncio.create_task(app.state.tables.close(T2))
                await _within("the close to finish", closing)
                assert app.state.tables.get(T2) is None
                assert t2_ctx.closing is True
                assert t2_ctx.in_flight == 1
                with pytest.raises(ValueError, match="closing"):
                    app.state.tables.create(T2, initial_state=_state())
                release.set()
                got = await _within("the slow GET to return", slow_get)
                assert got.status_code == 200, got.text
                store_still_open = t2_ctx.service.current_state().round_number
                return got.status_code, got.json()["round"], store_still_open == 7
            finally:
                started.set()
                release.set()

    try:
        with caplog.at_level(logging.ERROR, logger="src.api.tables"):
            result = asyncio.run(scenario())
    finally:
        _ctx(app).service.close()
        t2_ctx.service.close()
    assert result == (200, 7, True)
    assert t2_ctx.in_flight == 0
    assert any(owner == T2 for owner in app.state.tables._dir_owner.values())
    assert any(owner == T2 for owner in app.state.tables._store_owner.values())
    assert any(
        "table-2" in rec.getMessage() and "timed out" in rec.getMessage()
        for rec in caplog.records
    )


def test_close_soon_from_a_mutating_handler_on_the_same_table(
    registry: StaticDataRegistry, tmp_path: Path, api_client: ApiClientFactory
) -> None:
    """Item 3: a DELETE-style handler closes its own table without deadlocking."""
    app = _make_app(registry, saves_dir=tmp_path / "saves")
    t2_ctx = app.state.tables.create(T2, initial_state=_state(round_number=7))
    close_handles: list[object] = []

    @app.post("/test/close-self")
    async def close_self(ctx: AppContext = Depends(get_ctx)) -> dict[str, int]:
        close_handles.append(app.state.tables.close_soon(T2))
        return {"round": ctx.service.current_state().round_number}

    async def _wait_handle(handle: object) -> None:
        assert isinstance(handle, asyncio.Future)
        await handle

    client = api_client(app)
    try:
        res = client.post("/test/close-self", headers={TABLE_HEADER: T2})
        assert res.status_code == 200, res.text
        assert res.json() == {"round": 7}
        assert close_handles
        assert client.portal is not None
        client.portal.call(_wait_handle, close_handles[0])
        assert app.state.tables.get(T2) is None
        assert t2_ctx.closing is True
        assert t2_ctx.in_flight == 0
        resumed = app.state.tables.create(T2)
        assert resumed.service.current_state().round_number == 7
    finally:
        if app.state.tables.get(T2) is None:
            with contextlib.suppress(Exception):
                t2_ctx.service.close()


def test_schedule_start_loop_closed_is_logged_not_raised(
    registry: StaticDataRegistry,
    api_client: ApiClientFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    config = registry.engine_config.bot.model_copy(
        update={"executor": "inline", "move_delay_s": 0.0, "combat_round_gap_s": 0.0}
    )
    app = _make_app(registry, bots=True, bot_config=config)
    api_client(app)
    tables = app.state.tables
    original_loop = tables._loop  # noqa: SLF001

    class _ClosingLoop:
        def is_closed(self) -> bool:
            return False

        def is_running(self) -> bool:
            return False

        def call_soon_threadsafe(self, _callback: Callable[[], None]) -> None:
            raise RuntimeError("Event loop is closed")

    tables._loop = cast(Any, _ClosingLoop())  # noqa: SLF001
    try:
        with caplog.at_level(logging.WARNING, logger="src.api.tables"):
            ctx = _add_table(app, bots=True, bot_config=config)
        assert ctx is _ctx(app, T2)
        assert tables.entry(T2) is not None
    finally:
        tables._loop = original_loop  # noqa: SLF001
    assert any(
        "table-2" in rec.getMessage() and "event loop is closed" in rec.getMessage()
        for rec in caplog.records
    )


def test_concurrent_create_of_one_id_builds_one_table(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _make_app(registry)
    original = tables_module.TableRegistry._build_ctx
    build_started = threading.Event()
    build_release = threading.Event()
    saw_error = threading.Event()

    def slow_build(self: Any, *args: Any, **kwargs: Any) -> AppContext:
        build_started.set()
        assert build_release.wait(timeout=30)
        result: AppContext = original(self, *args, **kwargs)
        return result

    monkeypatch.setattr(tables_module.TableRegistry, "_build_ctx", slow_build)
    barrier = threading.Barrier(2)
    results: list[AppContext] = []
    errors: list[BaseException] = []

    def worker() -> None:
        barrier.wait(timeout=30)
        try:
            results.append(app.state.tables.create(T2, initial_state=_state()))
        except BaseException as exc:  # noqa: BLE001 - recorded for the assertion
            errors.append(exc)
            saw_error.set()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    try:
        assert build_started.wait(timeout=30)
        assert saw_error.wait(timeout=30)  # the loser is refused while the winner builds
        build_release.set()
        for thread in threads:
            thread.join(timeout=30)
    finally:
        build_release.set()
        for thread in threads:
            thread.join(timeout=30)
    try:
        assert len(results) == 1
        assert len(errors) == 1
        assert isinstance(errors[0], ValueError)
        assert app.state.tables.ids() == [DEFAULT_TABLE_ID, T2]
        assert app.state.tables.get(T2) is results[0]
    finally:
        for ctx in (results[0] if results else None, _ctx(app)):
            if ctx is not None:
                ctx.service.close()


def test_create_leaves_the_callers_core_binding_alone(
    registry: StaticDataRegistry,
) -> None:
    app = _make_app(registry)
    default_ctx = _ctx(app)
    caller_registry = default_ctx.registry
    sentinel_grid = HexGrid()
    board_graph.bind_grid_provider(lambda: sentinel_grid)
    rules_hooks.bind_registry(caller_registry)
    ctx2 = _add_table(app)
    try:
        assert rules_hooks.bound_registry() is caller_registry
        assert board_graph.bound_grid() is sentinel_grid
        assert ctx2.registry_for(variants.PAX).content_set == variants.PAX
    finally:
        ctx2.service.close()
        default_ctx.service.close()


def test_failed_create_cleans_up_and_releases_reservations(
    registry: StaticDataRegistry,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = _make_app(registry)
    tables = app.state.tables
    saves_dir = tmp_path / "saves" / "tables" / "t2"
    process_config = registry.engine_config.bot.model_copy(
        update={"executor": "process", "workers": 2}
    )
    real_runner = cast(Callable[..., BotRunner], BotRunner)
    created: list[BotRunner] = []

    def recording_runner(*args: Any, **kwargs: Any) -> BotRunner:
        runner = real_runner(*args, **kwargs)
        created.append(runner)
        return runner

    monkeypatch.setattr("src.api.tables.BotRunner", recording_runner)

    def boom(_ctx: AppContext) -> None:
        raise RuntimeError("watch boom")

    tables.watch_factory = boom
    try:
        with pytest.raises(RuntimeError, match="watch boom"):
            tables.create(
                T2,
                initial_state=_state(),
                saves_dir=saves_dir,
                bots=True,
                bot_config=process_config,
            )
        assert tables.get(T2) is None
        assert not saves_dir.exists()
        assert len(created) == 1
        pool = getattr(created[0].executor, "_pool", "missing")
        assert pool is None

        caller_store = EventStore(":memory:")
        with pytest.raises(RuntimeError, match="watch boom"):
            tables.create("table-3", store=caller_store, initial_state=_state())
        assert tables.get("table-3") is None
        assert caller_store.current() is not None  # still open, the caller's store
        caller_store.commit(_state(round_number=3), label="still-open")
        caller_store.close()

        # The failed ids are free again.
        tables.watch_factory = None
        recovered = tables.create(
            T2,
            initial_state=_state(),
            saves_dir=saves_dir,
            bots=False,
        )
        recovered.service.close()
        assert tables.get(T2) is recovered
    finally:
        tables.watch_factory = None
        _ctx(app).service.close()


def test_runner_starts_after_lifespan_without_blocking(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    config = registry.engine_config.bot.model_copy(
        update={"executor": "inline", "move_delay_s": 0.0, "combat_round_gap_s": 0.0}
    )
    app = _make_app(registry, bots=True, bot_config=config)
    client = api_client(app)
    ctx2 = _add_table(app, bots=True, bot_config=config)
    entry = app.state.tables.entry(T2)
    assert entry is not None and entry.runner is not None
    assert client.portal is not None
    for _ in range(1000):
        if entry.runner_started:
            break
        client.portal.call(asyncio.sleep, 0)
    assert entry.runner_started is True
    assert entry.runner._task is not None  # noqa: SLF001
    assert entry.start_task is not None  # the scheduled start task is kept
    assert ctx2.service.current_state().round_number == 7


def test_runner_start_failure_is_logged_not_fatal(
    registry: StaticDataRegistry,
    api_client: ApiClientFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    config = registry.engine_config.bot.model_copy(
        update={"executor": "inline", "move_delay_s": 0.0, "combat_round_gap_s": 0.0}
    )
    app = _make_app(registry)
    client = api_client(app)
    assert client.portal is not None
    real_runner = cast(Callable[..., BotRunner], BotRunner)

    def failing_runner(*args: Any, **kwargs: Any) -> BotRunner:
        runner = real_runner(*args, **kwargs)

        async def boom() -> None:
            raise RuntimeError("runner boom")

        monkeypatch.setattr(runner, "start", boom)
        return runner

    monkeypatch.setattr("src.api.tables.BotRunner", failing_runner)
    with caplog.at_level(logging.ERROR, logger="src.api.tables"):
        _add_table(app, bots=True, bot_config=config)
        for _ in range(1000):
            if any("runner boom" in rec.getMessage() for rec in caplog.records):
                break
            client.portal.call(asyncio.sleep, 0)
    entry = app.state.tables.entry(T2)
    assert entry is not None
    assert entry.runner_started is False
    assert any(
        "Bot runner failed to start" in rec.getMessage()
        for rec in caplog.records
    )


def test_two_tables_never_open_same_save_and_reports_are_per_table(
    registry: StaticDataRegistry,
    tmp_path: Path,
    api_client: ApiClientFactory,
) -> None:
    saves = tmp_path / "saves"
    reports = tmp_path / "bug_reports"
    app = _make_app(
        registry,
        initial_state=_state(round_number=2),
        saves_dir=saves,
        bug_reports_dir=reports,
    )
    default_ctx = _ctx(app)
    assert default_ctx.saves is not None
    assert default_ctx.saves.directory.resolve() == saves.resolve()
    assert default_ctx.bug_reports_dir == reports
    t2_ctx = app.state.tables.create(
        T2, initial_state=_state(content_set=variants.PAX, round_number=7)
    )
    assert t2_ctx.saves is not None
    assert t2_ctx.saves.directory.resolve() == (saves / "tables" / T2).resolve()
    assert t2_ctx.bug_reports_dir == reports / "tables" / T2

    with pytest.raises(ValueError, match="Save directory"):
        app.state.tables.create("table-dir", saves_dir=saves)
    with pytest.raises(ValueError, match="Save directory"):
        app.state.tables.create(
            "table-dir-2", saves_dir=saves / "tables" / T2
        )
    shared_store = EventStore(":memory:")
    try:
        first = app.state.tables.create(
            "table-store-1", store=shared_store, initial_state=_state()
        )
        assert first is not None
        with pytest.raises(ValueError, match="Save store"):
            app.state.tables.create(
                "table-store-2", store=shared_store, initial_state=_state()
            )
        shared_store.commit(_state(round_number=4), label="still-open")
    finally:
        first_ctx = app.state.tables.get("table-store-1")
        if first_ctx is not None:
            first_ctx.service.close()
        else:
            shared_store.close()

    default_ctx.service.set_playtest_watch(
        _watch(default_ctx, default_ctx.bug_reports_dir or reports)
    )
    t2_ctx.service.set_playtest_watch(_watch(t2_ctx, t2_ctx.bug_reports_dir or reports))
    client = api_client(app)
    broken_default = _invalid_state(8)
    broken_t2 = _invalid_state(9, variants.PAX)
    assert (
        client.put(
            "/state",
            json=broken_default.model_dump(mode="json"),
            headers={"X-Actor-Id": "p1"},
        ).status_code
        == 200
    )
    assert (
        client.put(
            "/state",
            json=broken_t2.model_dump(mode="json"),
            headers={TABLE_HEADER: T2, "X-Actor-Id": "p2"},
        ).status_code
        == 200
    )
    default_folders = [
        p for p in reports.iterdir() if p.is_dir() and p.name != "tables"
    ]
    t2_folders = [
        p for p in (reports / "tables" / T2).iterdir() if p.is_dir()
    ]
    assert len(default_folders) == 1
    assert len(t2_folders) == 1
    default_request = json.loads(
        (default_folders[0] / "request.json").read_text(encoding="utf-8")
    )
    t2_request = json.loads((t2_folders[0] / "request.json").read_text(encoding="utf-8"))
    assert default_request["actor"] == "p1"
    assert t2_request["actor"] == "p2"
    assert t2_request["body"]["round_number"] == 9


def test_server_host_token_is_used_by_tables_without_their_own(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    app = _make_app(registry, network=True, host_token=HOST)
    ctx2 = _add_table(app, host_token=None)
    assert ctx2.seats.host_token == HOST
    client = api_client(app)
    res = client.get(
        "/state",
        headers={TABLE_HEADER: T2, SEAT_TOKEN_HEADER: HOST, **REMOTE},
    )
    assert res.status_code == 200, res.text
    assert res.json()["state"]["round_number"] == 7
    # The explicit per-table token still exists separately.
    explicit = _add_table(app, table_id="table-own", host_token=T2_HOST)
    assert explicit.seats.host_token == T2_HOST


def test_admin_has_host_rights_only_at_the_table_they_host(
    registry: StaticDataRegistry,
    tmp_path: Path,
    api_client: ApiClientFactory,
) -> None:
    app = _make_app(
        registry,
        public=True,
        accounts_path=tmp_path / "accounts.sqlite",
    )
    _add_table(app)
    app.state.accounts.create_admin("Root", PASSWORD)
    admin = api_client(app)
    assert (
        admin.post(
            "/account/login", json={"nick": "Root", "password": PASSWORD}
        ).status_code
        == 200
    )
    for table_id in (None, T2):
        headers = {} if table_id is None else {TABLE_HEADER: table_id}
        me = admin.get("/network/me", headers=headers).json()
        assert (me["host"], me["admin"], me["account"]) == (False, True, True)
        assert admin.get("/network/seats", headers=headers).status_code == 403
    app.state.tables.set_table_host(T2, app.state.accounts.get_by_nick("Root").id)
    assert admin.get("/network/me", headers={TABLE_HEADER: T2}).json()["host"] is True
    assert admin.get("/network/seats", headers={TABLE_HEADER: T2}).status_code == 200
    assert admin.get("/network/seats").status_code == 403  # the default table stays foreign

    _, invite = app.state.accounts.create_invite()
    guest = api_client(app)
    registered = guest.post(
        "/account/register",
        json={"invite_token": invite, "nick": "Alice", "password": PASSWORD},
    )
    assert registered.status_code == 201, registered.text
    for table_id in (None, T2):
        headers = {} if table_id is None else {TABLE_HEADER: table_id}
        me = guest.get("/network/me", headers=headers).json()
        assert (me["host"], me["admin"], me["account"]) == (False, False, True)
        assert guest.get("/network/seats", headers=headers).status_code == 403


def test_invalid_duplicate_and_reopened_table_ids(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    saves = tmp_path / "saves"
    app = _make_app(registry, saves_dir=saves)
    tables = app.state.tables
    default_ctx = _ctx(app)
    try:
        for bad in ("", "bad id", "../evil", "a" * 65, "default", "ząb"):
            with pytest.raises(ValueError):
                tables.create(bad)
        closed_store = EventStore(":memory:")
        closed_store.close()
        with pytest.raises(ValueError, match="closed"):
            tables.create("closed-store", store=closed_store)
        ctx2 = tables.create(
            T2, initial_state=_state(round_number=7)
        )
        with pytest.raises(ValueError, match="already exists"):
            tables.create(T2, initial_state=_state())
        with pytest.raises(ValueError, match="already exists"):
            tables.create(DEFAULT_TABLE_ID)
        ctx2.service.replace_state(_state(round_number=8), label="test:move")
        save_dir = ctx2.saves.directory if ctx2.saves is not None else None
        assert save_dir is not None

        asyncio.run(tables.close(T2))
        assert tables.get(T2) is None
        resumed = tables.create(T2)
        try:
            assert tables.get(T2) is resumed
            assert resumed.service.current_state().round_number == 8
            assert resumed.saves is not None
            assert resumed.saves.directory.resolve() == save_dir.resolve()
        finally:
            resumed.service.close()
    finally:
        default_ctx.service.close()


def test_two_sockets_for_one_seat_keep_the_live_pointer(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    app = _make_app(registry, network=True)
    client = api_client(app)
    tokens = _tokens(client, None, HOST)
    p1, p2 = tokens["p1"], tokens["p2"]
    default_ctx = _ctx(app)
    presence_message = {
        "type": "presence",
        "pointer": {"tile": "302", "x": 1.0, "y": 2.0},
        "held": [],
    }
    expected = {
        "type": "presence",
        "player": "p1",
        "pointer": {"tile": "302", "x": 1.0, "y": 2.0},
        "held": [],
    }
    leaving: dict[str, object] = {
        "type": "presence",
        "player": "p1",
        "pointer": None,
        "held": [],
    }

    def wait_connections(count: int) -> None:
        async def wait() -> None:
            await _yield_until(
                lambda: default_ctx.manager.connection_count == count
            )

        assert client.portal is not None
        client.portal.call(wait)

    with client.websocket_connect(f"/ws?token={p2}") as other:
        with client.websocket_connect(f"/ws?token={p1}") as new:
            with client.websocket_connect(f"/ws?token={p1}") as old:
                for socket in (old, new, other):
                    socket.receive_json()
                old.send_json(presence_message)
                assert other.receive_json() == expected
                assert new.receive_json() == expected
                # Explicit close + wait INSIDE the with: leaving the with block
                # sends disconnect and cancels the handler at once, which can
                # cancel its finally before it finishes (attempt 5). No leaving
                # message follows: the next things received below are the chat.
                old.close()
                wait_connections(2)
            # Old socket closed; the new p1 socket is still live (StrictMode remount).
            chat = client.post(
                "/chat/send",
                json={"player_id": "p2", "text": "after remount"},
                headers={SEAT_TOKEN_HEADER: p2},
            )
            assert chat.status_code == 200, chat.text
            assert other.receive_json()["type"] == "chat"
            assert new.receive_json()["type"] == "chat"
            new.send_json(presence_message)
            assert other.receive_json() == expected
            # The last p1 socket closes: its pointer clears for the other seats,
            # received here, inside the with, like test_presence.py does it.
            new.close()
            assert other.receive_json() == leaving
            wait_connections(1)


def test_shared_content_registry_cache_and_per_table_bot_worker_cap(
    registry: StaticDataRegistry,
) -> None:
    config = registry.engine_config.bot.model_copy(
        update={"executor": "inline", "workers": 4, "move_delay_s": 0.0}
    )
    app = _make_app(registry, bots=True, bot_config=config)
    ctx2 = _add_table(app, initial_state=_state(content_set=variants.PAX), bots=True)
    ctx3 = _add_table(
        app,
        table_id="table-3",
        initial_state=_state(content_set=variants.PAX),
        bots=False,
    )
    default_runner = app.state.bot_runner
    t2_runner = app.state.tables.runner(T2)
    assert default_runner is not None and t2_runner is not None
    assert default_runner.workers == 4
    assert t2_runner.workers == 1
    try:
        assert ctx2.registry is ctx3.registry
        assert ctx2.registry is not _ctx(app).registry
        assert ctx2.registry_for(variants.OFFICIAL) is _ctx(app).registry_for(
            variants.OFFICIAL
        )
    finally:
        asyncio.run(default_runner.stop())
        asyncio.run(t2_runner.stop())
        for ctx in (ctx2, ctx3, _ctx(app)):
            ctx.service.close()


# --- Carried over from the T-0834 reviews (T-0835) --------------------------------------


def test_close_timeout_can_be_retried_and_then_releases_id_and_owners(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    """Item 1: a timed-out close keeps the table reachable; a retry finishes it."""
    app = _make_app(
        registry, initial_state=_state(round_number=2), saves_dir=tmp_path / "saves"
    )
    t2_ctx = app.state.tables.create(T2, initial_state=_state(round_number=7))
    app.state.tables.close_timeout = 0.05
    started = threading.Event()
    release = threading.Event()

    @app.get("/test/slow-read-retry")
    def slow_read(ctx: AppContext = Depends(get_ctx)) -> dict[str, int]:
        started.set()
        assert release.wait()
        return {"round": ctx.service.current_state().round_number}

    async def scenario() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            slow_get = asyncio.create_task(
                client.get("/test/slow-read-retry", headers={TABLE_HEADER: T2})
            )
            try:
                await _entered(started, "the slow GET to start")
                await _within("the first close to time out", app.state.tables.close(T2))
                assert app.state.tables.get(T2) is None
                pending = app.state.tables.pending_close(T2)
                assert pending is not None and pending.ctx is t2_ctx
                release.set()
                done = await _within("the slow GET to return", slow_get)
                assert done.status_code == 200, done.text
                await _within("the retry close to finish", app.state.tables.close(T2))
                assert app.state.tables.pending_close(T2) is None
                assert app.state.tables.ids() == [DEFAULT_TABLE_ID]
                assert not any(
                    owner == T2 for owner in app.state.tables._dir_owner.values()  # noqa: SLF001
                )
                assert not any(
                    owner == T2 for owner in app.state.tables._store_owner.values()  # noqa: SLF001
                )
                resumed = app.state.tables.create(T2)
                assert resumed.service.current_state().round_number == 7
                resumed.service.close()
            finally:
                started.set()
                release.set()

    try:
        asyncio.run(scenario())
    finally:
        started.set()
        release.set()
        _ctx(app).service.close()
        if app.state.tables.get(T2) is not None:
            _ctx(app, T2).service.close()


def test_close_soon_drops_its_handle_and_stop_awaits_in_flight_close(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    """Item 2: the tracked handle is registered under the lock and dropped when done."""
    app = _make_app(registry, saves_dir=tmp_path / "saves")
    t2_ctx = app.state.tables.create(T2, initial_state=_state(round_number=7))
    entered = asyncio.Event()
    release = asyncio.Event()

    @app.get("/test/slow-close-soon")
    async def slow(ctx: AppContext = Depends(get_ctx)) -> dict[str, int]:
        entered.set()
        await release.wait()
        return {"round": ctx.service.current_state().round_number}

    async def scenario() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            slow_get = asyncio.create_task(
                client.get("/test/slow-close-soon", headers={TABLE_HEADER: T2})
            )
            await entered.wait()
            handle = app.state.tables.close_soon(T2)
            # Registered before stop() could snapshot: stop sees and awaits it.
            assert app.state.tables._closing_tasks[T2] is handle  # noqa: SLF001
            stopping = asyncio.create_task(app.state.tables.stop())
            await _yield_until(lambda: t2_ctx.closing)
            release.set()
            done = await slow_get
            assert done.status_code == 200, done.text
            await stopping
            if isinstance(handle, asyncio.Future):
                await handle
            else:
                await asyncio.wrap_future(handle)
            assert app.state.tables._closing_tasks == {}  # noqa: SLF001
            assert app.state.tables.pending_close(T2) is None

    try:
        asyncio.run(scenario())
    finally:
        release.set()
        with contextlib.suppress(Exception):
            _ctx(app).service.close()


def test_close_soon_joins_a_running_close_and_close_joins_close_soon(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    """Item 3: close_soon during close() joins it; close() during close_soon too."""
    app = _make_app(registry, saves_dir=tmp_path / "saves")
    t2_ctx = app.state.tables.create(T2, initial_state=_state(round_number=7))
    t3_ctx = app.state.tables.create("table-3", initial_state=_state(round_number=9))
    entered = asyncio.Event()
    release = asyncio.Event()

    @app.get("/test/slow-join")
    async def slow(ctx: AppContext = Depends(get_ctx)) -> dict[str, int]:
        entered.set()
        await release.wait()
        return {"round": ctx.service.current_state().round_number}

    async def scenario() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            slow_get = asyncio.create_task(
                client.get("/test/slow-join", headers={TABLE_HEADER: T2})
            )
            await entered.wait()
            closing = asyncio.create_task(app.state.tables.close(T2))
            await _yield_until(lambda: t2_ctx.closing)
            joined = app.state.tables.close_soon(T2)  # must not raise UnknownTableError
            release.set()
            done = await slow_get
            assert done.status_code == 200, done.text
            await closing
            if isinstance(joined, asyncio.Future):
                await joined
            else:
                await asyncio.wrap_future(joined)
            assert app.state.tables.pending_close(T2) is None

            # Reverse direction: close() joins a background close_soon().
            soon = app.state.tables.close_soon("table-3")
            await app.state.tables.close("table-3")
            if isinstance(soon, asyncio.Future):
                await soon
            assert app.state.tables.pending_close("table-3") is None
            assert app.state.tables.ids() == [DEFAULT_TABLE_ID]

    try:
        asyncio.run(scenario())
    finally:
        release.set()
        with contextlib.suppress(Exception):
            t3_ctx.service.close()
        _ctx(app).service.close()


def test_websocket_connecting_while_table_closes_gets_a_clean_close_code(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    """Item 4: no unhandled error; the socket closes with the table code (4404)."""
    app = _make_app(registry)
    t2_ctx = _add_table(app, network=True)
    client = api_client(app)
    t2_ctx.closing = True
    with (
        pytest.raises(WebSocketDisconnect) as closed,
        client.websocket_connect(
            f"/ws?{TABLE_QUERY}={T2}&token={T2_HOST}", headers=REMOTE
        ) as socket,
    ):
        socket.receive_json()
    assert closed.value.code == TABLE_CLOSE_CODE
    t2_ctx.service.close()
    _ctx(app).service.close()


def test_websocket_error_on_a_non_closing_table_is_logged_and_reraised(
    registry: StaticDataRegistry,
    api_client: ApiClientFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Item 10 (attempt 2): the broad WS except closes 4404 only while the table
    is closing; otherwise the error surfaces instead of being swallowed."""
    app = _make_app(registry)
    t2_ctx = _add_table(app, network=True)
    client = api_client(app)

    def boom(_identity: Identity | None = None) -> Any:
        raise RuntimeError("envelope boom")

    monkeypatch.setattr(t2_ctx.service, "envelope", boom)
    with caplog.at_level(logging.ERROR, logger="src.api.app"):
        with pytest.raises(RuntimeError, match="envelope boom"):
            with client.websocket_connect(
                f"/ws?{TABLE_QUERY}={T2}&token={T2_HOST}", headers=REMOTE
            ) as socket:
                socket.receive_json()
    assert any("non-closing table" in rec.getMessage() for rec in caplog.records)
    t2_ctx.service.close()
    _ctx(app).service.close()


def test_reopened_tables_get_the_playtest_watch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Item 11 (attempt 2): watch_factory is installed by build_server_app AFTER
    reopen_persisted built the tables, so reopened tables get the watch too."""
    monkeypatch.setattr(main_module, "SAVES_DIR", tmp_path / "saves")
    monkeypatch.setattr(main_module, "BUG_REPORTS_DIR", tmp_path / "bug_reports")
    monkeypatch.setattr(main_module, "LAB_DIR", tmp_path / "lab")
    args = main_module.build_parser().parse_args(["--no-bots", "--public"])

    first = main_module.build_server_app(args, public_port=5173)
    with TestClient(first) as client:
        store = first.state.accounts
        store.create_admin("Root", PASSWORD)
        _account, session = store.login("Root", PASSWORD)
        client.cookies.set(SESSION_COOKIE, session)
        created = client.post("/tables", json={"name": "Watched table"})
        assert created.status_code == 201, created.text
        table_id = created.json()["table_id"]

    second = main_module.build_server_app(args, public_port=5173)
    try:
        reopened = second.state.tables.get(table_id)
        assert reopened is not None
        assert reopened.service.playtest_watch_active is True
        assert _ctx(second).service.playtest_watch_active is True
    finally:
        _ctx(second).service.close()
        reopened = second.state.tables.get(table_id)
        if reopened is not None:
            reopened.service.close()
