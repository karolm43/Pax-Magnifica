"""Rewalidacja tożsamości socketów po zmianie miejsc (RULES.md 44.2, 44.3).

Bez tego obrócony link, wyrzucony członek lobby albo wczytany zapis nie odcinałby otwartego
WebSocketu: klient dostawałby dalej WŁASNĄ projekcję stanu (ręka, sekrety), a po „Load game"
stary socket z etykietą ``p2`` czytałby rękę ``p2`` nowej partii.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, MutableMapping
from typing import Any, cast

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect

from src.api import connection_manager
from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.api.connection_manager import ConnectionManager
from src.api.seats import LOCAL, Identity
from src.api.tables import DEFAULT_CLOSE_TIMEOUT, TABLE_HEADER
from src.core.game_state import GameState, Phase, PlayerState


class FakeSocket:
    """Minimalny WebSocket: zapisuje ``accept``/``close``/``send_json``."""

    def __init__(self) -> None:
        self.accepted = False
        self.closed: int | None = None
        self.sent: list[object] = []

    async def accept(self) -> None:
        self.accepted = True

    async def close(self, code: int = 1000) -> None:
        self.closed = code

    async def send_json(self, payload: object) -> None:
        self.sent.append(payload)


class StuckSocket(FakeSocket):
    """A sleeping laptop as uvicorn sees it: nothing goes out, not even a close, until it reads."""

    def __init__(self) -> None:
        super().__init__()
        self.awake = asyncio.Event()

    async def close(self, code: int = 1000) -> None:
        await self.awake.wait()
        await super().close(code)

    async def send_json(self, payload: object) -> None:
        await self.awake.wait()
        await super().send_json(payload)


class BrokenSocket(FakeSocket):
    """Closing it fails with something else than the ``RuntimeError`` of a closed socket."""

    async def close(self, code: int = 1000) -> None:
        raise OSError("connection reset")


def _types(socket: FakeSocket) -> list[object]:
    return [cast(dict[str, object], message)["type"] for message in socket.sent]


def _running_app(**extra: Any) -> Any:
    return create_app(
        **extra,
        initial_state=GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            speaker_id="p1",
            players={
                "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
                "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
            },
        )
    )


def _manager(resolve: Callable[..., Identity | None]) -> ConnectionManager:
    manager = ConnectionManager()
    manager.set_resolver(resolve)
    return manager


async def _until(predicate: Callable[[], bool], *, timeout: float = 30.0) -> None:
    """Let the loop run (no fixed sleep) until ``predicate`` is true; wide guard with a message."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not predicate():
        if loop.time() > deadline:
            raise AssertionError(f"condition not reached within {timeout:g}s")
        await asyncio.sleep(0)


def test_revalidate_closes_a_rotated_seat_token() -> None:
    """Stary token (po ``rotate``) nie jest już ważny → socket zamknięty kodem 4401."""

    def resolve(token: str | None, *, local: bool = False) -> Identity | None:
        return Identity(network=True, player_id="p1") if token == "new" else None

    async def scenario() -> tuple[FakeSocket, int]:
        manager = _manager(resolve)
        socket = FakeSocket()
        await manager.connect(
            cast(WebSocket, socket), Identity(network=True, player_id="p1"), token="old"
        )
        manager.mark_stale()
        await manager.revalidate_if_stale()
        return socket, manager.connection_count

    socket, count = asyncio.run(scenario())
    assert socket.closed == 4401
    assert count == 0


def test_revalidate_closes_a_kicked_member() -> None:
    """Kick usuwa token członka → jego socket nie dostaje już nic."""
    valid = {"tok"}

    def resolve(token: str | None, *, local: bool = False) -> Identity | None:
        return Identity(network=True, member_id="m1") if token in valid else None

    async def scenario() -> tuple[FakeSocket, int]:
        manager = _manager(resolve)
        socket = FakeSocket()
        await manager.connect(
            cast(WebSocket, socket), Identity(network=True, member_id="m1"), token="tok"
        )
        valid.clear()  # kick
        manager.mark_stale()
        await manager.revalidate()
        return socket, manager.connection_count

    socket, count = asyncio.run(scenario())
    assert socket.closed == 4401
    assert count == 0


def test_broadcast_never_reaches_a_stale_identity() -> None:
    """Rewalidacja dzieje się PRZED zbudowaniem ładunku — wygasły socket nic nie dostaje."""

    def resolve(token: str | None, *, local: bool = False) -> Identity | None:
        return None

    async def scenario() -> FakeSocket:
        manager = _manager(resolve)
        socket = FakeSocket()
        await manager.connect(
            cast(WebSocket, socket), Identity(network=True, player_id="p1"), token="gone"
        )
        manager.mark_stale()
        await manager.broadcast_each(lambda identity: {"player": identity.player_id})
        return socket

    socket = asyncio.run(scenario())
    assert socket.sent == []
    assert socket.closed == 4401


def test_identity_is_updated_when_the_seat_moves() -> None:
    """Ten sam token, inne miejsce (np. nowy start z lobby) → nowa projekcja, bez zamykania."""
    seat = {"player": "p1"}

    def resolve(token: str | None, *, local: bool = False) -> Identity | None:
        return Identity(network=True, player_id=seat["player"]) if token == "tok" else None

    async def scenario() -> FakeSocket:
        manager = _manager(resolve)
        socket = FakeSocket()
        await manager.connect(
            cast(WebSocket, socket), Identity(network=True, player_id="p1"), token="tok"
        )
        seat["player"] = "p2"
        manager.mark_stale()
        await manager.broadcast_each(lambda identity: {"player": identity.player_id})
        return socket

    socket = asyncio.run(scenario())
    assert socket.closed is None
    assert socket.sent == [{"player": "p2"}]


def test_local_connections_survive_a_seat_change() -> None:
    """Tryb lokalny: brak tokenu, tożsamość ``LOCAL`` — zmiana miejsc nic nie zamyka."""

    def resolve(token: str | None, *, local: bool = False) -> Identity | None:
        return LOCAL if local else None

    async def scenario() -> FakeSocket:
        manager = _manager(resolve)
        socket = FakeSocket()
        await manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        manager.mark_stale()
        await manager.broadcast_each(lambda identity: {"view": identity.view_key})
        return socket

    socket = asyncio.run(scenario())
    assert socket.closed is None
    assert socket.sent == [{"view": "*"}]


def test_rotating_a_seat_token_closes_the_open_socket_in_the_app() -> None:
    """End-to-end: obrót tokenu przez rejestr + dowolne żądanie zamyka stary socket."""
    app = create_app(network=True, host_token="host-token")
    seats = app.state.ctx.seats
    token = seats.seat_tokens(["p1"])["p1"]
    client = TestClient(app)
    with client.websocket_connect(f"/ws?token={token}") as socket:
        socket.receive_json()  # pierwsza koperta stanu
        seats.rotate("p1")  # stary link przestaje działać
        client.get("/network/me")  # middleware flushuje rewalidację
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    assert closed.value.code == 4401


def test_unknown_seat_token_is_rejected_with_4401_after_accept() -> None:
    """An unknown token gets a real 4401 close (after accept), with no state first.

    A close before ``accept()`` is sent as an HTTP handshake failure, so a browser
    only sees 1006 and keeps its fast reconnect loop instead of the 4401 backoff.
    The remote header makes the caller non-local, so ``seats.resolve`` returns
    ``None`` rather than the host identity.
    """
    app = create_app(network=True, host_token="host-token")
    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(
        "/ws?token=unknown-token", headers={"X-Forwarded-For": "10.147.17.5"}
    ) as socket:
        socket.receive_json()  # must disconnect, not deliver a state envelope
    assert closed.value.code == 4401


def test_unknown_token_accept_precedes_the_4401_close_at_asgi_level() -> None:
    """The ASGI message order is accept-then-close; a pre-accept close becomes a 403.

    ``TestClient`` preserves code 4401 even for a close sent before ``accept()``,
    but uvicorn turns that into an HTTP handshake failure and a browser only sees
    1006. Driving the app as raw ASGI exposes the ordering the browser depends on.
    """
    app = create_app(network=True, host_token="host-token")
    sent: list[dict[str, Any]] = []
    calls = 0

    async def receive() -> dict[str, Any]:
        nonlocal calls
        calls += 1
        if calls == 1:
            return {"type": "websocket.connect"}
        return {"type": "websocket.disconnect", "code": 1000}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(dict(message))

    scope: dict[str, Any] = {
        "type": "websocket",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "ws",
        "path": "/ws",
        "raw_path": b"/ws",
        "query_string": b"token=unknown-token",
        "root_path": "",
        "headers": [(b"host", b"testserver"), (b"x-forwarded-for", b"10.147.17.5")],
        "client": ("10.147.17.5", 1234),
        "server": ("testserver", 80),
    }
    asyncio.run(app(scope, receive, send))
    assert [message["type"] for message in sent] == ["websocket.accept", "websocket.close"]
    assert sent[1]["code"] == 4401


# --- a client that stopped reading (T-0895) -------------------------------------------------


def test_a_move_returns_while_one_client_never_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    """The others get the signal and the map, the game lock is free while messages go out."""
    monkeypatch.setattr(connection_manager, "SEND_TIMEOUT", 0.1)

    async def scenario() -> None:
        app = _running_app()
        ctx = app.state.ctx
        locked: list[bool] = []

        class Watching(FakeSocket):
            async def send_json(self, payload: object) -> None:
                locked.append(ctx.game_lock.locked())
                await super().send_json(payload)

        asleep, awake = StuckSocket(), Watching()
        for socket in (asleep, awake):
            await ctx.manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            moved = await asyncio.wait_for(
                client.post("/turn/pass", headers={ACTOR_HEADER: "p1"}), timeout=30.0
            )
        assert moved.status_code == 200, moved.text
        assert locked == [False, False]
        assert _types(awake) == ["changed", "map"]
        assert ctx.manager.connection_count == 1  # the sleeping one is out

    asyncio.run(scenario())


def test_a_dropped_client_is_told_as_soon_as_it_reads_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The lost message must not go unnoticed: the close waits for the client, nobody else does."""
    monkeypatch.setattr(connection_manager, "SEND_TIMEOUT", 0.01)
    monkeypatch.setattr(connection_manager, "CLOSE_TIMEOUT", 0.01)

    async def scenario() -> None:
        manager = ConnectionManager()
        asleep = StuckSocket()
        await manager.connect(cast(WebSocket, asleep), LOCAL, local=True)
        await asyncio.wait_for(manager.broadcast_json({"type": "changed"}), timeout=30.0)
        assert manager.connection_count == 0
        await asyncio.sleep(0.05)  # far over both limits
        assert asleep.closed is None
        asleep.awake.set()
        await _until(lambda: asleep.closed is not None)
        assert asleep.sent == []
        assert asleep.closed == connection_manager.SLOW_CLIENT_CODE

    asyncio.run(scenario())


def test_a_map_from_outside_the_lock_middleware_is_sent() -> None:
    """Also while somebody holds the lock who sends nothing after it (join, game record)."""

    async def scenario() -> None:
        ctx = _running_app().state.ctx
        socket = FakeSocket()
        await ctx.manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        await ctx.broadcast_map()
        assert _types(socket) == ["map"]
        async with ctx.game_lock:
            await ctx.broadcast_map()
        assert _types(socket) == ["map", "map"]
        # Inside the middleware the map waits for the end of the lock.
        async with ctx.service.broadcasts_after(ctx.game_lock):
            await ctx.broadcast_map()
            assert len(socket.sent) == 2
        assert _types(socket) == ["map", "map", "map"]

    asyncio.run(scenario())


def test_a_request_that_gives_up_waiting_does_not_open_the_lock_for_messages() -> None:
    """A browser that leaves while queueing must not make the current move send under the lock."""

    async def scenario() -> None:
        app = _running_app()
        ctx = app.state.ctx
        socket = FakeSocket()
        await ctx.manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        async with (
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client,
            ctx.service.broadcasts_after(ctx.game_lock),
        ):
            queued = asyncio.create_task(client.post("/turn/pass", headers={ACTOR_HEADER: "p1"}))
            await _until(lambda: bool(ctx.game_lock._waiters))
            queued.cancel()
            await asyncio.wait([queued], timeout=30.0)
            await ctx.broadcast_map()
            assert socket.sent == []
        assert _types(socket) == ["map"]

    asyncio.run(scenario())


MAPS = ("18 19 20 21 22 23 24", "18 25 26 27 28 29 30")


def test_a_second_move_during_a_stuck_send_brings_the_newest_map_last(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Attempt 2: one flush at a time; a client that is slow once must not end on the old map."""
    # The test holds the send itself; keep the server's drop limit far above the test's guards.
    monkeypatch.setattr(connection_manager, "SEND_TIMEOUT", 60.0)

    async def scenario() -> None:
        app = _running_app()
        ctx = app.state.ctx
        started = asyncio.Event()
        release_slow = asyncio.Event()
        second_map = asyncio.Event()
        locked: list[bool] = []
        maps_loaded = 0
        set_map = ctx.set_map

        def watch_map(grid: Any) -> None:
            nonlocal maps_loaded
            set_map(grid)
            maps_loaded += 1
            if maps_loaded == 2:
                second_map.set()

        monkeypatch.setattr(ctx, "set_map", watch_map)

        class SlowOnce(FakeSocket):
            async def send_json(self, payload: object) -> None:
                locked.append(ctx.game_lock.locked())
                if not started.is_set():
                    started.set()
                    await release_slow.wait()  # held by the test, not a clock
                locked.append(ctx.game_lock.locked())
                await super().send_json(payload)

        socket = SlowOnce()
        await ctx.manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = asyncio.create_task(client.post("/map/load", json={"map_string": MAPS[0]}))
            await asyncio.wait_for(started.wait(), timeout=30.0)
            second = asyncio.create_task(
                client.post("/map/load", json={"map_string": MAPS[1]})
            )
            await asyncio.wait_for(second_map.wait(), timeout=30.0)
            await _until(
                lambda: not ctx.game_lock.locked()
                and (second.done() or bool(ctx.service._flush_lock._waiters))
            )
            assert not second.done()  # its flush waits behind the stuck first send
            release_slow.set()
            first_response, second_response = await asyncio.wait_for(
                asyncio.gather(first, second), timeout=30.0
            )
            assert first_response.status_code == second_response.status_code == 200
        shown = [cast(dict[str, Any], message)["tiles"] for message in socket.sent]
        assert len(shown) == 2 and shown[0] != shown[1]
        assert shown[-1] == second_response.json()["tiles"]
        assert not any(locked)

    asyncio.run(scenario())


def test_the_end_of_one_flush_does_not_open_the_lock_of_the_next_move() -> None:
    """Attempt 2: the deferral belongs to the request that holds the game lock."""

    async def scenario() -> None:
        ctx = _running_app().state.ctx
        stuck, awake = StuckSocket(), FakeSocket()
        for socket in (stuck, awake):
            await ctx.manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        first = asyncio.create_task(ctx.broadcast_map())
        await _until(lambda: bool(awake.sent))
        assert _types(awake) == ["map"] and not first.done()
        queued = asyncio.create_task(ctx.broadcast_map())
        await _until(lambda: bool(ctx.service._flush_lock._waiters))
        async with ctx.service.broadcasts_after(ctx.game_lock):
            await ctx.service.broadcast()
            await ctx.service.broadcast_message({"type": "chat", "seq": 1})
            stuck.awake.set()
            await asyncio.wait_for(asyncio.gather(first, queued), timeout=30.0)
            await ctx.broadcast_map()
            assert _types(awake) == ["map", "map"]  # nothing of the move that holds the lock
        assert set(_types(awake)[2:]) == {"changed", "map", "chat"}

    asyncio.run(scenario())


def test_chat_lines_go_out_after_the_lock_and_in_order() -> None:
    """Attempt 2: a sleeping client must not hold the table through the chat either."""

    async def scenario() -> None:
        app = _running_app()
        ctx = app.state.ctx
        locked: list[bool] = []

        class Watching(FakeSocket):
            async def send_json(self, payload: object) -> None:
                locked.append(ctx.game_lock.locked())
                await super().send_json(payload)

        socket = Watching()
        await ctx.manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            for text in ("one", "two", "three"):
                line = await client.post(
                    "/chat/send",
                    json={"player_id": "p1", "text": text},
                    headers={ACTOR_HEADER: "p1"},
                )
                assert line.status_code == 200, line.text
        assert socket.sent == [{"type": "chat", "seq": seq} for seq in (1, 2, 3)]
        assert not any(locked)

    asyncio.run(scenario())


def test_a_cancelled_move_is_still_announced() -> None:
    """Attempt 3: its commit is in the game, so the others hear it although its request is gone."""

    async def scenario() -> None:
        app = _running_app()
        ctx = app.state.ctx
        stuck, awake = StuckSocket(), FakeSocket()
        for socket in (stuck, awake):
            await ctx.manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        first = asyncio.create_task(ctx.broadcast_map())
        await _until(lambda: ctx.service._flush_lock.locked())
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            moving = asyncio.create_task(client.post("/turn/pass", headers={ACTOR_HEADER: "p1"}))
            await _until(lambda: bool(ctx.service._flush_lock._waiters))
            seq = ctx.service.current_seq()
            moving.cancel()
            await asyncio.wait([moving], timeout=30.0)
            assert moving.cancelled()
        assert _types(awake) == ["map"]
        stuck.awake.set()
        await asyncio.wait_for(first, timeout=30.0)
        await _until(lambda: not ctx.service._flushes)
        assert {"type": "changed", "seq": seq} in awake.sent
        assert sorted(map(str, _types(awake))) == ["changed", "map", "map"]

    asyncio.run(scenario())


@pytest.mark.parametrize("broken", ["map", "listener", "revalidate"])
def test_a_failing_part_of_a_flush_stops_nothing_else(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, broken: str
) -> None:
    """Attempt 3: the request keeps its answer, the others their messages, the log the error; the
    failed part goes out with the next flush."""

    async def scenario() -> None:
        app = _running_app()
        ctx = app.state.ctx
        awake = FakeSocket()
        await ctx.manager.connect(cast(WebSocket, awake), LOCAL, local=True)
        real_map, real_revalidate = ctx.service.send_map, ctx.manager.revalidate_if_stale
        failing = True

        async def send_map() -> None:
            if broken == "map" and failing:
                raise RuntimeError("no map")
            await real_map()

        async def revalidate() -> None:
            # Only the first call: the change signal. The map after it finds a working registry.
            nonlocal failing
            if broken == "revalidate" and failing:
                failing = False
                raise RuntimeError("no seats")
            await real_revalidate()

        def listener() -> None:
            if broken == "listener" and failing:
                raise RuntimeError("no bot")

        monkeypatch.setattr(ctx.service, "send_map", send_map)
        ctx.service.add_listener(listener)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            # From inside the flush only: the middleware revalidates after the answer as well.
            async with ctx.service.broadcasts_after(ctx.game_lock):
                await ctx.service.broadcast()
                await ctx.broadcast_map()
                await ctx.service.broadcast_message({"type": "chat", "seq": 1})
                monkeypatch.setattr(ctx.manager, "revalidate_if_stale", revalidate)
            missing = {"map": {"map"}, "listener": set(), "revalidate": {"changed"}}[broken]
            assert set(_types(awake)) == {"changed", "map", "chat"} - missing
            assert any(record.exc_info for record in caplog.records)
            awake.sent.clear()
            if broken != "map":
                failing = False
            moved = await client.post("/turn/pass", headers={ACTOR_HEADER: "p1"})
            assert moved.status_code == 200, moved.text
            assert "changed" in _types(awake)
            failing = False
            awake.sent.clear()
            await ctx.service.broadcast_message({"type": "chat", "seq": 2})
            assert set(_types(awake)) == ({"chat", "map"} if broken == "map" else {"chat"})

    asyncio.run(scenario())


def test_a_table_closes_during_a_stuck_flush(monkeypatch: pytest.MonkeyPatch) -> None:
    """Attempt 2: the limits fit together, so a sleeping client never leaves a table half closed."""
    longest_flush = connection_manager.CLOSE_TIMEOUT + connection_manager.SEND_TIMEOUT
    assert longest_flush < DEFAULT_CLOSE_TIMEOUT
    # The same proportions, ten times faster.
    monkeypatch.setattr(connection_manager, "CLOSE_TIMEOUT", connection_manager.CLOSE_TIMEOUT / 10)
    monkeypatch.setattr(connection_manager, "SEND_TIMEOUT", connection_manager.SEND_TIMEOUT / 10)

    async def scenario() -> None:
        app = _running_app(close_timeout=DEFAULT_CLOSE_TIMEOUT / 10)
        tables = app.state.tables
        ctx = await asyncio.to_thread(
            tables.create, "stuck", initial_state=app.state.ctx.service.current_state()
        )
        stuck, awake = StuckSocket(), FakeSocket()
        for socket in (stuck, awake):
            await ctx.manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            moving = asyncio.create_task(
                client.post("/turn/pass", headers={ACTOR_HEADER: "p1", TABLE_HEADER: "stuck"})
            )
            await _until(lambda: bool(awake.sent))
            assert not moving.done()
            table = tables.entry("stuck")
            await asyncio.wait_for(tables.close("stuck"), timeout=30.0)
            assert table.store_closed and tables.pending_close("stuck") is None
            assert (await asyncio.wait_for(moving, timeout=30.0)).status_code == 200
        assert _types(awake) == ["changed", "map"]

    asyncio.run(scenario())


@pytest.mark.parametrize("again", ["the same way", "dropped as slow"])
def test_one_socket_is_closed_once_at_a_time(
    monkeypatch: pytest.MonkeyPatch, again: str
) -> None:
    monkeypatch.setattr(connection_manager, "CLOSE_TIMEOUT", 0.01)

    async def scenario() -> None:
        calls = 0

        class Counting(StuckSocket):
            async def close(self, code: int = 1000) -> None:
                nonlocal calls
                calls += 1
                await super().close(code)

        manager = ConnectionManager()
        socket = Counting()
        await manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        await manager.close_all(code=1001)
        if again == "the same way":
            await manager.connect(cast(WebSocket, socket), LOCAL, local=True)
            await manager.close_all(code=1001)
        else:
            manager._drop(cast(WebSocket, socket))
        await _until(lambda: bool(manager._closing))
        socket.awake.set()
        await _until(lambda: socket.closed is not None and manager._closing == {})
        assert (calls, socket.closed) == (1, 1001)
        assert manager._closing == {}

    asyncio.run(scenario())


def test_no_map_is_built_for_a_closing_table() -> None:
    """The request is over when the map goes out, so the store may be shut already."""

    async def scenario() -> None:
        ctx = _running_app().state.ctx
        socket = FakeSocket()
        await ctx.manager.connect(cast(WebSocket, socket), LOCAL, local=True)
        ctx.closing = True
        ctx.service.close()
        await ctx.broadcast_map()
        assert socket.sent == []

    asyncio.run(scenario())


@pytest.mark.parametrize("path", ["revalidate", "account", "all"])
def test_a_stuck_close_does_not_hold_the_others(
    monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    """Three closing paths: one hangs, one fails, the third is still closed, within the limit."""
    monkeypatch.setattr(connection_manager, "CLOSE_TIMEOUT", 0.05)

    async def scenario() -> None:
        manager = _manager(lambda token, *, local=False: None)
        stuck, broken, last = StuckSocket(), BrokenSocket(), FakeSocket()
        for socket in (stuck, broken, last):
            await manager.connect(
                cast(WebSocket, socket),
                Identity(network=True, member_id="m1", account_id=7),
                token="old",
            )
        if path == "revalidate":
            closing = manager.revalidate()
        elif path == "account":
            closing = manager.close_for_account(7)
        else:
            closing = manager.close_all()
        await asyncio.wait_for(closing, timeout=30.0)
        assert last.closed == (1001 if path == "all" else 4401)
        assert manager.connection_count == 0
        stuck.awake.set()
        await _until(lambda: stuck.closed is not None)
        assert stuck.closed == last.closed  # told later, not forgotten

    asyncio.run(scenario())
