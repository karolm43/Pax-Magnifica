"""Lobby browser and LAN discovery (RULES.md 44.5b): names, ``GET /lobbies``, leave, UDP.

The UDP tests use real sockets on loopback, so they never depend on a LAN.
"""

from __future__ import annotations

import json
import socket
import threading
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api import lobby_discovery
from src.api.app import create_app
from src.api.lobby_discovery import (
    MAX_PACKET,
    PROTOCOL,
    PROTOCOL_VERSION,
    LobbyAd,
    LobbyDiscovery,
    LobbyReply,
    build_ad,
    encode_query,
    encode_reply,
    is_query,
    parse_reply,
)
from src.api.seats import MAX_NAME, SEAT_TOKEN_HEADER, SeatRegistry
from src.core.event_store import EventStore
from src.core.registry import StaticDataRegistry

HOST = "host-token-for-tests"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}  # another computer (LAN / ZeroTier) via proxy


def _app(registry: StaticDataRegistry) -> FastAPI:
    return create_app(registry=registry, store=EventStore(":memory:"), host_token=HOST)


def _slot(name: str, control: str = "HUMAN") -> dict[str, object]:
    return {"name": name, "controlType": control, "factionId": "", "color": "", "seat": None}


def _as(token: str) -> dict[str, str]:
    return {SEAT_TOKEN_HEADER: token, **REMOTE}


def _free_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


# --- Lobby facts (name, host name, listed) --------------------------------------------------


def test_open_lobby_carries_name_and_host(registry: StaticDataRegistry) -> None:
    app = _app(registry)
    client = TestClient(app)
    res = client.post(
        "/lobby/open",
        json={"name": "  Friday   night ", "host_name": " Karol  K ", "listed": False},
    )
    assert res.status_code == 200, res.text
    view = res.json()
    assert (view["name"], view["host_name"], view["listed"]) == (
        "Friday night",
        "Karol K",
        False,
    )
    assert client.get("/lobby").json()["name"] == "Friday night"

    # Saved with the seats: a resumed match keeps the lobby facts.
    restored = SeatRegistry(saved=app.state.ctx.seats.to_json(), now=time.time)
    assert (restored.lobby_name, restored.host_name, restored.listed) == (
        "Friday night",
        "Karol K",
        False,
    )

    # ``null`` keeps the stored value.
    client.post("/lobby/open", json={"name": None, "listed": True})
    view = client.get("/lobby").json()
    assert (view["name"], view["listed"]) == ("Friday night", True)

    # Long names are cut, never rejected.
    client.post("/lobby/open", json={"name": "x" * (MAX_NAME + 20)})
    assert client.get("/lobby").json()["name"] == "x" * MAX_NAME

    # Name fallbacks: "<host>'s lobby", then "Open lobby".
    client.post("/lobby/open", json={"reset": True, "host_name": "Karol"})
    assert client.get("/lobby").json()["name"] == "Karol's lobby"
    client.post("/lobby/open", json={"reset": True})
    view = client.get("/lobby").json()
    assert (view["name"], view["host_name"], view["listed"]) == ("Open lobby", "", True)


# --- GET /lobbies ----------------------------------------------------------------------------


def test_lobbies_lists_own_lobby(registry: StaticDataRegistry) -> None:
    app = _app(registry)
    client = TestClient(app)
    client.post("/lobby/open", json={"name": "Friday", "host_name": "Karol"})

    host = client.get("/lobbies").json()
    assert host["scanned"] is False  # no discovery port configured: nothing to scan
    assert len(host["lobbies"]) == 1
    entry = host["lobbies"][0]
    assert entry["own"] is True and entry["url"] is None
    assert (entry["name"], entry["host_name"]) == ("Friday", "Karol")
    assert (entry["players"], entry["capacity"], entry["bots"]) == (1, None, 0)
    assert entry["status"] == "open"
    assert entry["id"] == app.state.ctx.server_id
    # T-0471 detail fields exist (empty) before the game starts.
    assert entry["vps_to_win"] is None
    assert entry["map_kind"] == "default"
    assert entry["round"] is None and entry["phase"] is None
    assert entry["last_move_at"] is None
    assert entry["seats"] == [] and entry["spectators"] == 0
    # T-0512: tags come from the drafted/running game, not the server's global
    # sources — no draft factions picked yet, so no tags yet.
    assert entry["tags"] == []

    remote = client.get("/lobbies", headers=REMOTE).json()
    assert [listing["own"] for listing in remote["lobbies"]] == [True]

    draft = {
        "slots": [_slot("Host"), _slot(""), _slot(""), _slot("", "BOT")],
        "mapString": "",
        "step": 0,
    }
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    entry = client.get("/lobbies").json()["lobbies"][0]
    assert (entry["players"], entry["capacity"], entry["bots"]) == (1, 3, 1)
    assert entry["status"] == "open"

    for name in ("Ania", "Bartek"):
        assert client.post("/lobby/join", json={"name": name}, headers=REMOTE).status_code == 200
    entry = client.get("/lobbies").json()["lobbies"][0]
    assert (entry["players"], entry["capacity"], entry["status"]) == (3, 3, "full")

    players = [{"faction_id": "sol"}, {"faction_id": "arborec"}, {"faction_id": "hacan"}]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    assert client.post("/lobby/seat").status_code == 200
    entry = client.get("/lobbies").json()["lobbies"][0]
    assert entry["status"] == "in_game"
    # T-0471: the running game's details ride along.
    assert entry["vps_to_win"] == 10
    assert entry["seats"] == [{"kind": "human"}] * 3
    assert isinstance(entry["round"], int) and entry["phase"]
    assert entry["last_move_at"] and "T" in entry["last_move_at"]


def test_unlisted_lobby_is_not_advertised(registry: StaticDataRegistry) -> None:
    app = _app(registry)
    client = TestClient(app)
    client.post("/lobby/open", json={"name": "Hidden", "listed": False})
    ctx = app.state.ctx
    port = _free_udp_port()
    responder = LobbyDiscovery(
        server_id="host-server",
        http_port=8000,
        ad=lambda: build_ad(ctx.seats, ctx.server_id),
        listed=lambda: ctx.seats.listed,
        port=port,
    )
    responder.start()
    try:
        assert _scanner(port, "other-server").scan() == []

        # A remote client connected to this server still sees it: they have the link.
        remote = client.get("/lobbies", headers=REMOTE).json()
        assert [listing["name"] for listing in remote["lobbies"]] == ["Hidden"]
        assert remote["lobbies"][0]["own"] is True

        assert client.post("/lobby/open", json={"listed": True}).status_code == 200
        found = _scanner(port, "other-server").scan()
        assert [reply.ad.name for reply in found] == ["Hidden"]
    finally:
        responder.stop()


def test_closed_lobby_gives_empty_list_to_remote(registry: StaticDataRegistry) -> None:
    client = TestClient(_app(registry))
    res = client.get("/lobbies", headers=REMOTE)
    assert res.status_code == 200
    assert res.json() == {"scanned": False, "lobbies": []}


class _FakeDiscovery:
    """Stands in for ``LobbyDiscovery`` to prove who may scan."""

    def __init__(self) -> None:
        self.calls = 0

    def scan(self, timeout: float = 0.6) -> list[LobbyReply]:
        self.calls += 1
        return [
            LobbyReply(
                ad=LobbyAd(
                    id="friend",
                    name="Friday night",
                    host_name="Ann",
                    players=2,
                    capacity=4,
                    bots=1,
                    status="open",
                ),
                address="10.0.0.7",
                port=8000,
            )
        ]


def test_remote_caller_never_triggers_a_scan(registry: StaticDataRegistry) -> None:
    app = _app(registry)
    client = TestClient(app)
    client.post("/lobby/open", json={"name": "Mine"})
    fake = _FakeDiscovery()
    app.state.ctx.discovery = fake

    remote = client.get("/lobbies", headers=REMOTE).json()
    assert fake.calls == 0
    assert remote["scanned"] is False
    assert [listing["own"] for listing in remote["lobbies"]] == [True]

    host = client.get("/lobbies").json()
    assert fake.calls == 1
    assert host["scanned"] is True
    assert [listing["own"] for listing in host["lobbies"]] == [True, False]
    assert host["lobbies"][1]["url"] == "http://10.0.0.7:8000"


# --- POST /lobby/leave -----------------------------------------------------------------------


def test_leave_frees_the_seat_and_name(registry: StaticDataRegistry) -> None:
    client = TestClient(_app(registry))
    client.post("/lobby/open", json={"name": "Friday"})
    draft = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0}
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    ania = _as(joined["token"])
    assert client.get("/lobby", headers=ania).json()["draft"]["slots"][1]["name"] == "Ania"

    res = client.post("/lobby/leave", headers=ania)
    assert res.status_code == 200, res.text
    assert res.json() == {"left": True}

    assert client.get("/network/me", headers=ania).json()["authenticated"] is False
    assert client.get("/state", headers=ania).status_code == 401
    view = client.get("/lobby").json()
    assert view["members"] == []
    assert view["draft"]["owners"] == ["host", None]
    assert view["draft"]["slots"][1]["name"] == ""


def test_host_cannot_leave(registry: StaticDataRegistry) -> None:
    client = TestClient(_app(registry))
    client.post("/lobby/open")
    res = client.post("/lobby/leave")
    assert res.status_code == 422
    assert res.json()["detail"] == "The host closes the lobby instead."


def test_seated_member_cannot_leave(registry: StaticDataRegistry) -> None:
    client = TestClient(_app(registry))
    client.post("/lobby/open")
    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    ania = _as(joined["token"])
    players = [{"faction_id": "sol"}, {"faction_id": "arborec"}]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    assignments = {"assignments": {"p1": "host", "p2": joined["member_id"]}}
    assert client.post("/lobby/assign", json=assignments).status_code == 200

    res = client.post("/lobby/leave", headers=ania)
    assert res.status_code == 422
    assert res.json()["detail"] == "The game has already started - your seat is kept."


# --- Wire protocol ---------------------------------------------------------------------------


def _raw_reply(**overrides: object) -> bytes:
    payload: dict[str, object] = {
        "protocol": PROTOCOL,
        "version": PROTOCOL_VERSION,
        "kind": "reply",
        "id": "srv-1",
        "name": "Friday",
        "host_name": "Karol",
        "players": 2,
        "capacity": 4,
        "bots": 1,
        "status": "open",
        "port": 8000,
    }
    payload.update(overrides)
    return json.dumps(payload).encode()


GARBAGE: list[bytes] = [
    b"",
    b"not json",
    b"[]",
    b"null",
    b'{"protocol": "someone-else", "version": 1, "kind": "reply"}',
    _raw_reply(version=99),
    _raw_reply(version=True),
    _raw_reply(kind="query"),
    _raw_reply(id=""),
    _raw_reply(id=5),
    _raw_reply(name=None),
    _raw_reply(host_name=[]),
    _raw_reply(players="2"),
    _raw_reply(players=True),
    _raw_reply(capacity="many"),
    _raw_reply(status="closed"),
    _raw_reply(port=0),
    _raw_reply(port=70000),
    _raw_reply(port="8000"),
    b"x" * (MAX_PACKET + 1),
]


@pytest.mark.parametrize("data", GARBAGE)
def test_parse_reply_rejects_garbage(data: bytes) -> None:
    assert parse_reply(data, "10.0.0.5") is None


def test_parse_reply_clamps_counts_and_strips_text() -> None:
    data = _raw_reply(
        players=99,
        bots=-4,
        capacity=42,
        name="  Evil\u0000\n  Lobby ",
        status="full",
    )
    reply = parse_reply(data, "10.0.0.5")
    assert reply is not None
    assert (reply.ad.players, reply.ad.bots, reply.ad.capacity) == (8, 0, 8)
    assert reply.ad.name == "Evil Lobby"
    assert reply.ad.status == "full"


def test_reply_round_trips_listing_details() -> None:
    """T-0471: the detail fields (tags, seats, round, phase, ...) survive the wire."""
    ad = LobbyAd(
        id="srv-9",
        name="Friday",
        host_name="Karol",
        players=2,
        capacity=4,
        bots=1,
        status="in_game",
        vps_to_win=14,
        map_kind="custom",
        tags=("pok", "pax"),
        round_number=4,
        phase="STATUS",
        last_move_at="2026-12-13T10:20:30+00:00",
        seats=("human", "bot", "open"),
        spectators=3,
    )
    reply = parse_reply(encode_reply(ad, 8123), "10.0.0.5")
    assert reply is not None
    assert reply.port == 8123
    assert reply.ad == ad


def test_reply_without_details_uses_defaults() -> None:
    """T-0471: a reply from an older server (no detail fields) still lists."""
    reply = parse_reply(_raw_reply(), "10.0.0.5")
    assert reply is not None
    assert reply.ad.vps_to_win is None
    assert reply.ad.map_kind == "default"
    assert reply.ad.tags == ()
    assert reply.ad.round_number is None
    assert reply.ad.phase is None
    assert reply.ad.last_move_at is None
    assert reply.ad.seats == ()
    assert reply.ad.spectators == 0


def test_parse_reply_tolerates_malformed_details() -> None:
    """T-0471: bad optional detail fields degrade to defaults; the lobby still lists."""
    data = _raw_reply(
        vps_to_win="12",
        map_kind="weird",
        tags="pok",
        round=True,
        phase=5,
        last_move_at="",
        seats=[{"kind": "bot"}, {"kind": "evil"}, 42, "open"],
        spectators="many",
    )
    reply = parse_reply(data, "10.0.0.5")
    assert reply is not None
    assert reply.ad.vps_to_win is None
    assert reply.ad.map_kind == "default"
    assert reply.ad.tags == ()
    assert reply.ad.round_number is None
    assert reply.ad.phase is None
    assert reply.ad.last_move_at is None
    assert reply.ad.seats == ("bot", "open")
    assert reply.ad.spectators == 0


def test_build_ad_details_from_draft_and_caller() -> None:
    """T-0471: map kind/seat kinds fall back to the draft; caller details win."""
    seats = SeatRegistry(network=True, now=time.time)
    seats.set_draft(
        {
            "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
            "mapString": "random",
            "step": 0,
            "pax": True,
        }
    )
    ad = build_ad(seats, "srv-1")
    assert ad is not None
    assert ad.map_kind == "random"
    assert ad.seats == ("human", "open", "bot")
    assert ad.tags == ("pax",)
    assert ad.spectators == 0

    detailed = build_ad(
        seats,
        "srv-1",
        vps_to_win=12,
        round_number=3,
        phase="ACTION",
        last_move_at="2026-12-13T10:00:00+00:00",
        tags=["pok", "pax", "bogus"],
        seat_kinds=["human", "bot", "bogus", "open"],
    )
    assert detailed is not None
    assert (detailed.vps_to_win, detailed.round_number, detailed.phase) == (12, 3, "ACTION")
    assert detailed.last_move_at == "2026-12-13T10:00:00+00:00"
    assert detailed.tags == ("pok", "pax")
    assert detailed.seats == ("human", "bot", "open")


def test_build_ad_caller_map_kind_wins_over_draft() -> None:
    """T-0512: the game-aware caller (``listing_details``) supplies ``map_kind``;
    only when it passes none does ``build_ad`` fall back to the draft."""
    seats = SeatRegistry(network=True, now=time.time)
    seats.set_draft(
        {"slots": [_slot("Host"), _slot("")], "mapString": "random", "step": 0}
    )
    ad = build_ad(seats, "srv-1", map_kind="custom")
    assert ad is not None and ad.map_kind == "custom"
    fallback = build_ad(seats, "srv-1")
    assert fallback is not None and fallback.map_kind == "random"
    bogus = build_ad(seats, "srv-1", map_kind="weird")
    assert bogus is not None and bogus.map_kind == "default"


def test_reply_address_comes_from_the_sender() -> None:
    data = _raw_reply(address="1.2.3.4", host="evil.example", url="http://6.6.6.6:9")
    reply = parse_reply(data, "10.147.17.9")
    assert reply is not None
    assert (reply.address, reply.port) == ("10.147.17.9", 8000)


def test_encoded_reply_carries_no_secrets(registry: StaticDataRegistry) -> None:
    seats = SeatRegistry(network=True, now=time.time)
    seats.set_lobby_info(name="Friday", host_name="Karol")
    member = seats.join("Ania")
    seats.bind({"p1": "host", "p2": member.member_id})
    ad = build_ad(seats, "srv-1")
    assert ad is not None
    assert ad.status == "in_game"

    data = encode_reply(ad, 8000)
    text = data.decode()
    assert is_query(encode_query())
    assert not is_query(data)
    for secret in (
        member.token,
        member.member_id,
        seats.host_token,
        seats.existing_seat_tokens(["p2"])["p2"],
        "p2",
    ):
        assert secret not in text


def test_lifespan_starts_and_stops_discovery(registry: StaticDataRegistry) -> None:
    """The real server answers while it runs, advertises its public port, and goes quiet."""
    port = _free_udp_port()
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        host_token=HOST,
        discovery_port=port,
        public_port=5173,
    )
    assert app.state.ctx.discovery is not None
    with TestClient(app) as client:
        opened = client.post("/lobby/open", json={"name": "Live", "host_name": "Karol"})
        assert opened.status_code == 200
        found = _scanner(port, "other-server").scan()
        assert [reply.ad.name for reply in found] == ["Live"]
        assert found[0].port == 5173
    assert _scanner(port, "other-server").scan() == []


def test_public_server_opens_no_discovery_port(registry: StaticDataRegistry) -> None:
    port = _free_udp_port()
    app = create_app(
        registry=registry, store=EventStore(":memory:"), public=True, discovery_port=port
    )
    with TestClient(app):
        assert app.state.ctx.discovery is None
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("127.0.0.1", port))  # still free


def test_scan_finds_another_server_on_loopback() -> None:
    port = _free_udp_port()
    ad = LobbyAd(
        id="friend",
        name="Friday",
        host_name="Ann",
        players=2,
        capacity=4,
        bots=1,
        status="open",
    )
    responder = LobbyDiscovery("friend", 8000, lambda: ad, lambda: True, port=port)
    responder.start()
    try:
        found = _scanner(port, "scanner").scan()
        assert [reply.ad.name for reply in found] == ["Friday"]
        assert found[0].port == 8000

        # The scanned server's own id is dropped, so nobody lists themselves twice.
        assert _scanner(port, "friend").scan() == []
    finally:
        responder.stop()


# --- Robustness against hostile / broken packets (Windows WSAEMSGSIZE) -----------------------


def test_responder_survives_an_oversized_packet() -> None:
    """One 3000-byte datagram must not switch the responder off (WSAEMSGSIZE on Windows)."""
    port = _free_udp_port()
    ad = LobbyAd(
        id="friend", name="Friday", host_name="Ann", players=1, capacity=3, bots=0, status="open"
    )
    responder = LobbyDiscovery("friend", 8000, lambda: ad, lambda: True, port=port)
    responder.start()
    try:
        assert _answers(port)  # alive before the junk arrives
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.sendto(b"x" * 3000, ("127.0.0.1", port))
        assert _answers(port)  # ... and still answering afterwards
    finally:
        responder.stop()


def test_scan_ignores_an_oversized_datagram() -> None:
    """An oversized packet on a probe socket must not lose that interface's real reply."""
    port = _free_udp_port()
    ad = LobbyAd(
        id="noisy", name="Noisy", host_name="", players=1, capacity=None, bots=0, status="open"
    )
    reply = encode_reply(ad, 8000)
    stop = threading.Event()
    ready = threading.Event()
    thread = threading.Thread(
        target=_noisy_answerer, args=(port, reply, stop, ready), daemon=True
    )
    thread.start()
    try:
        assert ready.wait(2.0)
        found = _scanner(port, "scanner").scan()
        assert [entry.ad.name for entry in found] == ["Noisy"]
    finally:
        stop.set()
        thread.join(timeout=1.0)


def test_concurrent_scans_gather_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two tabs asking at the same moment flood the network once, not twice."""
    discovery = _scanner(_free_udp_port(), "scanner")
    reply = LobbyReply(
        ad=LobbyAd(
            id="friend", name="Friday", host_name="Ann", players=1, capacity=None, bots=0,
            status="open",
        ),
        address="10.0.0.7",
        port=8000,
    )
    gathers: list[int] = []

    def fake_gather(timeout: float = 0.6) -> list[LobbyReply]:
        gathers.append(1)
        time.sleep(0.1)  # a real gather waits for replies
        return [reply]

    monkeypatch.setattr(discovery, "_gather", fake_gather)

    def worker() -> None:
        results.append(discovery.scan())

    results: list[list[LobbyReply]] = []
    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(gathers) == 1
    assert [len(found) for found in results] == [1, 1]


def test_deeply_nested_json_is_not_ours() -> None:
    nested = b"[" * 500 + b"]" * 500
    assert len(nested) <= MAX_PACKET
    assert is_query(nested) is False
    assert parse_reply(nested, "10.0.0.5") is None


class _RecursiveJSON:
    """Stands in for ``json`` on interpreters where the decoder hits its recursion guard."""

    @staticmethod
    def loads(_data: object) -> object:
        raise RecursionError("maximum recursion depth exceeded")


def test_recursion_error_from_json_is_not_ours(monkeypatch: pytest.MonkeyPatch) -> None:
    query = encode_query()
    monkeypatch.setattr(lobby_discovery, "json", _RecursiveJSON)
    assert is_query(query) is False
    assert parse_reply(b'{"protocol": 1}', "10.0.0.5") is None


def _noisy_answerer(
    port: int, reply: bytes, stop: threading.Event, ready: threading.Event
) -> None:
    """Answers every query with an oversized datagram first, then a valid reply."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", port))
        sock.settimeout(0.1)
        ready.set()
        while not stop.is_set():
            try:
                _, sender = sock.recvfrom(MAX_PACKET + 1)
            except OSError:
                continue
            try:
                sock.sendto(b"x" * 3000, sender)
                sock.sendto(reply, sender)
            except OSError:
                continue


def _answers(port: int, timeout: float = 2.0) -> bool:
    """Send queries until the responder answers one (it may still be starting)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.settimeout(0.1)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                sock.sendto(encode_query(), ("127.0.0.1", port))
                data, _ = sock.recvfrom(MAX_PACKET + 1)
            except ConnectionResetError:
                continue
            except OSError:
                continue
            if parse_reply(data, "127.0.0.1") is not None:
                return True
    return False


def _scanner(port: int, server_id: str) -> LobbyDiscovery:
    """A scanner that advertises nothing (it only sends queries)."""
    return LobbyDiscovery(
        server_id=server_id,
        http_port=1,
        ad=lambda: None,
        listed=lambda: False,
        port=port,
    )
