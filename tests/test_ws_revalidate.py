"""Rewalidacja tożsamości socketów po zmianie miejsc (RULES.md 44.2, 44.3).

Bez tego obrócony link, wyrzucony członek lobby albo wczytany zapis nie odcinałby otwartego
WebSocketu: klient dostawałby dalej WŁASNĄ projekcję stanu (ręka, sekrety), a po „Load game"
stary socket z etykietą ``p2`` czytałby rękę ``p2`` nowej partii.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, MutableMapping
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect

from src.api.app import create_app
from src.api.connection_manager import ConnectionManager
from src.api.seats import LOCAL, Identity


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


def _manager(resolve: Callable[..., Identity | None]) -> ConnectionManager:
    manager = ConnectionManager()
    manager.set_resolver(resolve)
    return manager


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
