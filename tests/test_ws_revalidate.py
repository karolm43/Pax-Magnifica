"""Rewalidacja tożsamości socketów po zmianie miejsc (RULES.md 44.2, 44.3).

Bez tego obrócony link, wyrzucony członek lobby albo wczytany zapis nie odcinałby otwartego
WebSocketu: klient dostawałby dalej WŁASNĄ projekcję stanu (ręka, sekrety), a po „Load game"
stary socket z etykietą ``p2`` czytałby rękę ``p2`` nowej partii.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import cast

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
