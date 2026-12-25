"""Relay of pointers and held pieces between seats (RULES.md 44.8, tickets T-0020/T-0024).

Nothing here is game state: a presence message changes no snapshot, writes no event and makes
no broadcast. The server only checks the contract (limits, keys, kinds), takes ``player`` from
the connection's seat and passes the message to the other sockets.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Iterator
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket

from src.api import connection_manager, presence
from src.api.app import create_app
from src.api.connection_manager import ConnectionManager
from src.api.context import AppContext
from src.api.seats import SEAT_TOKEN_HEADER, Identity
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState
from src.core.registry import StaticDataRegistry

HOST = "presence-host-token"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}  # gracz z innego komputera (przez proxy)

POINTER: dict[str, object] = {"tile": "302", "x": 12.5, "y": -40.0}
HELD: list[dict[str, object]] = [
    {"kind": "unit", "id": "cv", "count": 2},
    {"kind": "token", "id": "tactic", "count": 1},
]


def _message(**overrides: object) -> dict[str, object]:
    """Valid client message with the given fields replaced."""
    return {"type": "presence", "pointer": POINTER, "held": HELD, **overrides}


def _relayed(player_id: str, pointer: object = POINTER, held: object = HELD) -> dict[str, object]:
    """What the other seats must receive for the message above."""
    return {"type": "presence", "player": player_id, "pointer": pointer, "held": held}


def _state() -> GameState:
    return GameState(
        round_number=2,
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        rng_seed=12345,
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )


# --- parse / payload ------------------------------------------------------------------------


def test_limits_match_the_contract() -> None:
    """The numbers of 44.8 "Limits" are named constants, so the app and the tests share them."""
    assert presence.MAX_TEXT == 2048
    assert presence.MAX_COORD == 20_000.0
    assert presence.MAX_TILE == 8
    assert presence.MAX_HELD == 12
    assert (presence.MIN_COUNT, presence.MAX_COUNT) == (1, 99)
    assert (presence.MESSAGES_PER_SECOND, presence.BURST) == (30.0, 10)


def test_parse_accepts_the_contract_example() -> None:
    """The example of 44.8 round-trips: tile pointer and two held pieces."""
    message = presence.parse(json.dumps(_message()))
    assert message is not None
    assert message.pointer == presence.Pointer(tile="302", x=12.5, y=-40.0)
    assert message.held == (
        presence.HeldPiece(kind="unit", id="cv", count=2),
        presence.HeldPiece(kind="token", id="tactic", count=1),
    )


def test_parse_accepts_a_null_pointer_without_held_pieces() -> None:
    """``"pointer": null`` = the pointer left the map; nothing is held then."""
    message = presence.parse(json.dumps(_message(pointer=None, held=[])))
    assert message is not None
    assert message.pointer is None and message.held == ()


def test_parse_accepts_free_coordinates_without_a_tile() -> None:
    """``tile: null`` = over no tile; ``x``/``y`` = vector from the lattice pivot."""
    message = presence.parse(json.dumps(_message(pointer={"tile": None, "x": -1, "y": 2})))
    assert message is not None
    assert message.pointer == presence.Pointer(tile=None, x=-1.0, y=2.0)


def test_payload_puts_type_first_and_player_from_the_argument() -> None:
    message = presence.parse(json.dumps(_message()))
    assert message is not None
    payload = message.payload("p2")
    assert list(payload)[0] == "type"
    assert payload == _relayed("p2")


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("not json at all", id="broken-json"),
        pytest.param("[]", id="not-an-object"),
        # Valid JSON, over the size limit: the length alone drops it.
        pytest.param(json.dumps(_message()) + " " * 3000, id="3kb"),
        pytest.param(json.dumps(_message(player="p1")), id="player-key"),
        pytest.param(json.dumps(_message(type="presence2")), id="unknown-type"),
        pytest.param(json.dumps(_message(extra=1)), id="unknown-top-key"),
        pytest.param(json.dumps(_message(pointer={"tile": "302", "x": 1})), id="pointer-no-y"),
        pytest.param(
            json.dumps(_message(pointer={"tile": "302", "x": 1, "y": 2, "z": 3})),
            id="unknown-pointer-key",
        ),
        pytest.param(
            json.dumps(_message(pointer={"tile": "302", "x": float("nan"), "y": 2})), id="nan"
        ),
        pytest.param(
            json.dumps(_message(pointer={"tile": "302", "x": float("inf"), "y": 2})),
            id="infinity",
        ),
        pytest.param(
            json.dumps(_message(pointer={"tile": "302", "x": 20_001, "y": 0})), id="huge-x"
        ),
        pytest.param(
            json.dumps(_message(pointer={"tile": None, "x": int("9" * 1500), "y": 0})),
            id="huge-int-x",
        ),
        pytest.param(
            json.dumps(_message(pointer={"tile": "302", "x": "12", "y": 0})), id="text-x"
        ),
        pytest.param(
            json.dumps(_message(pointer={"tile": "302-1", "x": 1, "y": 0})), id="bad-tile"
        ),
        pytest.param(
            json.dumps(_message(pointer={"tile": "t" * 9, "x": 1, "y": 0})), id="long-tile"
        ),
        pytest.param(json.dumps(_message(held="cv")), id="held-not-a-list"),
        pytest.param(
            json.dumps(
                _message(held=[{"kind": "unit", "id": "cv", "count": 1}] * (presence.MAX_HELD + 1))
            ),
            id="13-held",
        ),
        pytest.param(
            json.dumps(_message(held=[{"kind": "card", "id": "cv", "count": 1}])), id="card-kind"
        ),
        pytest.param(
            json.dumps(_message(held=[{"kind": "unit", "id": "CV", "count": 1}])), id="bad-id"
        ),
        pytest.param(
            json.dumps(_message(held=[{"kind": "unit", "id": "cv", "count": 0}])), id="count-0"
        ),
        pytest.param(
            json.dumps(_message(held=[{"kind": "unit", "id": "cv", "count": 100}])),
            id="count-100",
        ),
        pytest.param(
            json.dumps(_message(held=[{"kind": "unit", "id": "cv", "count": 1, "x": 0}])),
            id="unknown-held-key",
        ),
    ],
)
def test_parse_rejects_invalid_input(text: str) -> None:
    assert presence.parse(text) is None


# --- RateLimit ------------------------------------------------------------------------------


def test_rate_limit_allows_a_burst_then_refills_with_the_injected_clock() -> None:
    """The bucket is driven by ``now``: no sleeping, the limit is exact."""
    limiter = presence.RateLimit(rate=10.0, burst=2)
    assert all(limiter.allow(0.0) for _ in range(2))
    assert limiter.allow(0.0) is False
    assert limiter.allow(0.05) is False  # half a token since the last attempt
    assert limiter.allow(0.11) is True  # 1.1 tokens
    assert limiter.allow(0.11) is False  # 0.1 token left


def test_rate_limit_never_holds_more_than_the_burst() -> None:
    limiter = presence.RateLimit()
    for _ in range(presence.BURST):
        assert limiter.allow(0.0)
    limiter.allow(60.0)  # a minute of silence refills at most BURST tokens
    allowed = sum(limiter.allow(60.0) for _ in range(presence.BURST + 5))
    assert allowed == presence.BURST - 1


def test_rate_limit_free_messages_always_pass_and_cost_nothing() -> None:
    limiter = presence.RateLimit()
    for _ in range(presence.BURST):
        assert limiter.allow(0.0)
    assert limiter.allow(0.0) is False
    assert all(limiter.allow(0.0, free=True) for _ in range(50))
    assert limiter.allow(0.0) is False  # still empty: the null pointers were free


def test_rate_limit_ignores_a_clock_going_backwards() -> None:
    limiter = presence.RateLimit()
    for _ in range(presence.BURST):
        assert limiter.allow(10.0)
    assert limiter.allow(0.0) is False


# --- ConnectionManager.relay ----------------------------------------------------------------


class FakeSocket:
    """Minimal WebSocket: records ``accept``/``close``/``send_json`` (cf. test_ws_revalidate)."""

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


class SlowSocket(FakeSocket):
    """A client that stopped reading: the send never completes."""

    async def send_json(self, payload: object) -> None:
        await asyncio.Event().wait()


class BrokenSocket(FakeSocket):
    """A client whose connection is already gone."""

    async def send_json(self, payload: object) -> None:
        raise RuntimeError("socket closed")


RELAY_PAYLOAD: dict[str, object] = {
    "type": "presence",
    "player": "p1",
    "pointer": None,
    "held": [],
}


async def _relay_to(others: list[FakeSocket]) -> ConnectionManager:
    """Connects ``others`` plus an extra sender, then relays one message from that sender."""
    manager = ConnectionManager()
    sender = FakeSocket()
    for socket in [sender, *others]:
        await manager.connect(cast(WebSocket, socket), Identity(network=True, player_id="p1"))
    await manager.relay(cast(WebSocket, sender), RELAY_PAYLOAD)
    return manager


def test_relay_sends_to_every_connection_except_the_sender() -> None:
    first, second = FakeSocket(), FakeSocket()

    async def scenario() -> tuple[list[object], list[object], int]:
        manager = ConnectionManager()
        sender = FakeSocket()
        for socket in (sender, first, second):
            await manager.connect(cast(WebSocket, socket), Identity(network=True, player_id="p1"))
        await manager.relay(cast(WebSocket, sender), RELAY_PAYLOAD)
        return sender.sent, first.sent, manager.connection_count

    sent_to_sender, sent_to_first, count = asyncio.run(scenario())
    assert sent_to_sender == []
    assert sent_to_first == [RELAY_PAYLOAD]
    assert second.sent == [RELAY_PAYLOAD]
    assert count == 3


def test_relay_skips_a_slow_client_but_keeps_it_connected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One slow client must not block the others or the sender's receive loop."""
    monkeypatch.setattr(connection_manager, "RELAY_TIMEOUT", 0.01)
    slow, fast = SlowSocket(), FakeSocket()
    manager = asyncio.run(_relay_to([slow, fast]))
    assert fast.sent == [RELAY_PAYLOAD]  # delivered despite the frozen neighbour
    assert slow.sent == [] and slow.closed is None  # skipped, still connected
    assert manager.connection_count == 3


def test_relay_drops_a_broken_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(connection_manager, "RELAY_TIMEOUT", 0.01)
    broken, fast = BrokenSocket(), FakeSocket()
    manager = asyncio.run(_relay_to([broken, fast]))
    assert fast.sent == [RELAY_PAYLOAD]
    assert manager.connection_count == 2


def test_identity_of_reports_the_current_identity() -> None:
    """A seat move (new lobby / load game) is visible to ``identity_of`` after revalidation."""
    seat = {"player": "p1"}

    def resolve(token: str | None, *, local: bool = False) -> Identity | None:
        return Identity(network=True, player_id=seat["player"]) if token == "tok" else None

    async def scenario() -> tuple[Identity | None, Identity | None, Identity | None]:
        manager = ConnectionManager()
        manager.set_resolver(resolve)
        socket = cast(WebSocket, FakeSocket())
        await manager.connect(socket, Identity(network=True), token="tok")
        before = manager.identity_of(socket)
        seat["player"] = "p2"
        manager.mark_stale()
        await manager.revalidate()
        after = manager.identity_of(socket)
        manager.disconnect(socket)
        return before, after, manager.identity_of(socket)

    before, after, gone = asyncio.run(scenario())
    assert before == Identity(network=True)
    assert after == Identity(network=True, player_id="p2")
    assert gone is None


# --- app: the /ws receive loop --------------------------------------------------------------


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture
def app(registry: StaticDataRegistry) -> FastAPI:
    return create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=_state(),
        network=True,
        host_token=HOST,
    )


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    # One shared portal for every socket of the test: relays cross connections.
    with TestClient(app) as test_client:
        yield test_client


def _ctx(app: FastAPI) -> AppContext:
    return cast(AppContext, app.state.ctx)


def _seats(client: TestClient) -> dict[str, str]:
    res = client.post("/network/seats", headers={SEAT_TOKEN_HEADER: HOST})
    assert res.status_code == 200
    return {seat["player_id"]: seat["token"] for seat in res.json()["seats"]}


def _spy_relay(monkeypatch: pytest.MonkeyPatch, manager: ConnectionManager) -> list[object]:
    """Records every relay the socket loop asks for, then sends as usual."""
    relayed: list[object] = []
    original = manager.relay

    async def spy(sender: WebSocket, payload: object) -> None:
        relayed.append(payload)
        await original(sender, payload)

    monkeypatch.setattr(manager, "relay", spy)
    return relayed


def test_a_pointer_with_two_held_pieces_reaches_the_other_seat(client: TestClient) -> None:
    tokens = _seats(client)
    with (
        client.websocket_connect(f"/ws?token={tokens['p1']}") as a,
        client.websocket_connect(f"/ws?token={tokens['p2']}") as b,
    ):
        a.receive_json()  # first state envelope
        b.receive_json()
        a.send_json(_message())
        assert b.receive_json() == _relayed("p1")


def test_the_sender_does_not_receive_its_own_presence(
    client: TestClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    tokens = _seats(client)
    relayed = _spy_relay(monkeypatch, _ctx(app).manager)
    with (
        client.websocket_connect(f"/ws?token={tokens['p1']}") as a,
        client.websocket_connect(f"/ws?token={tokens['p2']}") as b,
    ):
        a.receive_json()
        b.receive_json()
        a.send_json(_message())
        assert b.receive_json() == _relayed("p1")
        # The sender's window stays quiet: its own message is not queued for it. A later state
        # change arrives as the usual ``changed``/``map`` pair, with nothing in between.
        client.post("/turn/pass", headers={SEAT_TOKEN_HEADER: tokens["p1"]})
        assert a.receive_json()["type"] == "changed"
        assert a.receive_json()["type"] == "map"
        assert relayed == [_relayed("p1")]  # one send, to B only


def test_player_field_comes_from_the_seat_never_from_the_message(
    client: TestClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    tokens = _seats(client)
    relayed = _spy_relay(monkeypatch, _ctx(app).manager)
    with (
        client.websocket_connect(f"/ws?token={tokens['p1']}") as a,
        client.websocket_connect(f"/ws?token={tokens['p2']}") as b,
    ):
        a.receive_json()
        b.receive_json()
        a.send_json(_message(player="p2"))  # unknown key -> invalid, nobody hears it
        assert relayed == []
        a.send_json(_message())  # the same socket still works, with A's own seat
        assert b.receive_json() == _relayed("p1")
        assert relayed == [_relayed("p1")]


def test_a_spectator_without_a_seat_relays_nothing(
    client: TestClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    tokens = _seats(client)
    # A running game refuses /lobby/join (409); the seatless member token is the watch path.
    joined = client.post("/lobby/watch", json={"name": "Ola"}, headers=REMOTE)
    assert joined.status_code == 200, joined.text
    member_token = joined.json()["token"]
    relayed = _spy_relay(monkeypatch, _ctx(app).manager)
    with (
        client.websocket_connect(f"/ws?token={member_token}", headers=REMOTE) as guest,
        client.websocket_connect(f"/ws?token={tokens['p2']}") as b,
    ):
        guest.receive_json()
        b.receive_json()
        guest.send_json(_message(pointer=None, held=[]))
        guest.send_json(_message())
    assert relayed == []


def test_a_local_connection_without_a_seat_relays_nothing(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    local_app = create_app(
        registry=registry, store=EventStore(":memory:"), initial_state=_state()
    )
    relayed = _spy_relay(monkeypatch, _ctx(local_app).manager)
    with TestClient(local_app) as local:
        with local.websocket_connect("/ws") as a, local.websocket_connect("/ws") as b:
            a.receive_json()
            b.receive_json()
            a.send_json(_message(pointer=None, held=[]))
            a.send_json(_message())
    assert relayed == []


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("garbage", id="broken-json"),
        pytest.param(json.dumps(_message()) + " " * 3000, id="3kb"),
        pytest.param(
            json.dumps(_message(pointer={"tile": "302", "x": float("nan"), "y": 0})), id="nan"
        ),
        pytest.param(
            json.dumps(
                _message(held=[{"kind": "unit", "id": "cv", "count": 1}] * (presence.MAX_HELD + 1))
            ),
            id="13-held",
        ),
        pytest.param(
            json.dumps(_message(held=[{"kind": "unit", "id": "12-cv", "count": 1}])), id="bad-id"
        ),
        pytest.param(
            json.dumps(_message(held=[{"kind": "unit", "id": "cv", "count": 0}])), id="count-0"
        ),
        pytest.param(
            json.dumps(_message(pointer={"tile": None, "x": int("9" * 1500), "y": 0})),
            id="huge-int-x",
        ),
    ],
)
def test_invalid_input_is_ignored_and_the_socket_keeps_working(
    client: TestClient, text: str
) -> None:
    tokens = _seats(client)
    with (
        client.websocket_connect(f"/ws?token={tokens['p1']}") as a,
        client.websocket_connect(f"/ws?token={tokens['p2']}") as b,
    ):
        a.receive_json()
        b.receive_json()
        a.send_text(text)
        a.send_json(_message())
        # Only the valid message was relayed: the first thing B hears is A's pointer.
        assert b.receive_json() == _relayed("p1")


def test_rate_limit_drops_the_excess_but_a_null_pointer_always_passes(
    client: TestClient,
) -> None:
    tokens = _seats(client)
    with (
        client.websocket_connect(f"/ws?token={tokens['p1']}") as a,
        client.websocket_connect(f"/ws?token={tokens['p2']}") as b,
    ):
        a.receive_json()
        b.receive_json()
        for _ in range(60):
            a.send_json(_message())
        a.send_json(_message(pointer=None, held=[]))
        pointers = 0
        while b.receive_json()["pointer"] is not None:
            pointers += 1
            assert pointers <= 100, "the null pointer never arrived"
        # The burst passes whole, the excess is dropped (a slow machine may refill a few).
        assert presence.BURST <= pointers <= presence.BURST + 5
        # A dropped message leaves the socket working.
        a.send_json(_message(pointer=None, held=[]))
        assert b.receive_json()["pointer"] is None


def test_closing_a_seat_clears_its_pointer_for_the_others(client: TestClient) -> None:
    tokens = _seats(client)
    with client.websocket_connect(f"/ws?token={tokens['p1']}") as a:
        a.receive_json()
        with client.websocket_connect(f"/ws?token={tokens['p2']}") as b:
            b.receive_json()
            a.send_json(_message())
            assert b.receive_json() == _relayed("p1")
            a.close()
            assert b.receive_json() == _relayed("p1", pointer=None, held=[])


def test_the_pointer_of_a_dropped_client_is_cleared(
    client: TestClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-0895: a client dropped as too slow is out of the manager before its socket ends."""
    monkeypatch.setattr(connection_manager, "SEND_TIMEOUT", 0.05)
    tokens = _seats(client)
    manager = _ctx(app).manager
    relayed = _spy_relay(monkeypatch, manager)
    cleared = _relayed("p1", pointer=None, held=[])
    with client.websocket_connect(f"/ws?token={tokens['p2']}") as b:
        b.receive_json()
        with client.websocket_connect(f"/ws?token={tokens['p1']}") as a:
            a.receive_json()
            a.send_json(_message())
            assert b.receive_json() == _relayed("p1")
            asleep = next(
                socket
                for socket, connection in manager._connections.items()
                if connection.identity.player_id == "p1"
            )

            async def stuck(_payload: object, mode: str = "text") -> None:
                await asyncio.Event().wait()

            monkeypatch.setattr(asleep, "send_json", stuck)
            moved = client.post("/turn/pass", headers={SEAT_TOKEN_HEADER: tokens["p1"]})
            assert moved.status_code == 200, moved.text
            assert manager.identity_of(asleep) is None  # dropped by the send limit
            assert [b.receive_json()["type"] for _ in range(2)] == ["changed", "map"]
            a.close()
            for _ in range(300):  # the socket's own task clears it; never wait on B for nothing
                if cleared in relayed:
                    break
                time.sleep(0.01)
            assert relayed == [_relayed("p1"), cleared]
            assert b.receive_json() == cleared


def test_presence_writes_no_event_and_no_state_broadcast(
    client: TestClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx = _ctx(app)
    tokens = _seats(client)
    seq_before = ctx.service.current_seq()
    history_before = ctx.service.history_info()
    broadcasts: list[object] = []
    original_json = ctx.manager.broadcast_json
    original_each = ctx.manager.broadcast_each

    async def spy_json(payload: object) -> None:
        broadcasts.append(payload)
        await original_json(payload)

    async def spy_each(build: Any) -> None:
        broadcasts.append("each")
        await original_each(build)

    monkeypatch.setattr(ctx.manager, "broadcast_json", spy_json)
    monkeypatch.setattr(ctx.manager, "broadcast_each", spy_each)
    with (
        client.websocket_connect(f"/ws?token={tokens['p1']}") as a,
        client.websocket_connect(f"/ws?token={tokens['p2']}") as b,
    ):
        a.receive_json()
        b.receive_json()
        a.send_json(_message())
        assert b.receive_json() == _relayed("p1")
    assert broadcasts == []
    assert ctx.service.current_seq() == seq_before
    assert ctx.service.history_info() == history_before
