"""LAN / ZeroTier lobby discovery (RULES.md 44.5b) — no central server.

Every server with an open, listed lobby answers a UDP broadcast query with its public
facts and HTTP port. Nothing else travels over UDP: no tokens, no member ids, no game
state. The address of a lobby is always the packet source, never a field of the payload.

The module is stdlib only (``socket``, ``threading``, ``json``) and pure where it can be:
``build_ad``, ``encode_*``, ``parse_reply`` and ``is_query`` are plain functions shared by
the ``GET /lobbies`` route and the responder thread.
"""

from __future__ import annotations

import errno
import json
import select
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, cast

from src.api import lobby_draft
from src.api.seats import MAX_NAME, SeatRegistry

DISCOVERY_PORT = 47800
"""UDP port of the lobby browser (one port for every server on the network)."""

PROTOCOL = "pax-magnifica-lobby"
PROTOCOL_VERSION = 1
MAX_PACKET = 1024
"""Packets larger than this are ignored (malformed or foreign traffic)."""

MAX_SLOTS = 8
"""Facts clamped on the wire: TI4 seats at most eight players."""

CACHE_TTL = 2.0
"""Seconds a scan result is reused, so several browser tabs do not flood the network."""

Status = Literal["open", "full", "in_game"]
STATUSES: frozenset[str] = frozenset({"open", "full", "in_game"})

MAP_KINDS: frozenset[str] = frozenset({"default", "random", "custom"})
"""Listing ``map_kind`` values (T-0471): the setup wizard's map modes."""
TAGS: frozenset[str] = frozenset({"pok", "thunders_edge", "pax"})
"""Content-set labels a listing may carry (T-0471)."""
SeatKind = Literal["human", "bot", "open"]
"""Per-seat listing kinds (T-0471): a seated human, a bot, or a still-open seat."""
SEAT_KINDS: frozenset[str] = frozenset({"human", "bot", "open"})

_QUERY_KIND = "query"
_REPLY_KIND = "reply"


@dataclass(frozen=True)
class LobbyAd:
    """Public facts of one lobby (what travels over UDP, nothing private).

    The T-0471 detail fields default to "unknown", so ads built by older code
    (and replies from older servers) stay valid.
    """

    id: str
    name: str
    host_name: str
    players: int
    capacity: int | None
    bots: int
    status: str
    vps_to_win: int | None = None
    map_kind: str = "default"
    tags: tuple[str, ...] = ()
    round_number: int | None = None
    phase: str | None = None
    last_move_at: str | None = None
    """ISO timestamp of the last committed move; ``None`` before the game starts."""
    seats: tuple[SeatKind, ...] = ()
    """One kind per seat (``human`` / ``bot`` / ``open``), in seat order."""
    spectators: int = 0


@dataclass(frozen=True)
class LobbyReply:
    """A validated reply from another server: its facts and where they came from."""

    ad: LobbyAd
    address: str
    port: int


# --- Pure helpers -------------------------------------------------------------------------


def _text(raw: object) -> str | None:
    """Whitespace-normalised text without control characters, cut to ``MAX_NAME``.

    ``None`` for a non-string (wrong type); an empty string for empty text.
    """
    if not isinstance(raw, str):
        return None
    visible = "".join(ch for ch in raw if ch >= " " and ch != "\x7f")
    return " ".join(visible.split())[:MAX_NAME]


def _count(raw: object) -> int | None:
    """Wire count clamped to ``0..MAX_SLOTS``; ``None`` for a wrong type."""
    if not isinstance(raw, int) or isinstance(raw, bool):
        return None
    return max(0, min(int(raw), MAX_SLOTS))


def _big_count(raw: object, *, ceiling: int) -> int | None:
    """Optional wire count (VP target, round, spectators) clamped to ``0..ceiling``."""
    if not isinstance(raw, int) or isinstance(raw, bool):
        return None
    return max(0, min(int(raw), ceiling))


def _map_kind(raw: object) -> str:
    return raw if isinstance(raw, str) and raw in MAP_KINDS else "default"


def _tags(raw: object) -> tuple[str, ...]:
    """Content-set labels, filtered to the known set and de-duplicated (order kept)."""
    if not isinstance(raw, (list, tuple)):
        return ()
    seen: list[str] = []
    for entry in raw:
        if isinstance(entry, str) and entry in TAGS and entry not in seen:
            seen.append(entry)
    return tuple(seen)


def _seat_kinds(raw: object) -> tuple[SeatKind, ...]:
    """Per-seat kinds in seat order (repeats kept — one entry per seat)."""
    if not isinstance(raw, (list, tuple)):
        return ()
    kinds: list[SeatKind] = []
    for entry in raw:
        kind = entry.get("kind") if isinstance(entry, dict) else entry
        if isinstance(kind, str) and kind in SEAT_KINDS:
            kinds.append(cast(SeatKind, kind))
        if len(kinds) >= MAX_SLOTS:
            break
    return tuple(kinds)


def _short_text(raw: object, *, limit: int) -> str | None:
    """Optional short wire text (phase, timestamp): cleaned, cut, ``None`` when empty."""
    text = _text(raw) if isinstance(raw, str) else None
    if not text:
        return None
    return text[:limit]


def display_name(name: str | None, host_name: str | None) -> str:
    """Advertised lobby name: stored name, else ``"<host>'s lobby"``, else ``"Open lobby"``."""
    clean = _text(name) if name else ""
    if clean:
        return clean
    host = _text(host_name) if host_name else ""
    return f"{host}'s lobby" if host else "Open lobby"


def _human_slot(slot: object) -> bool:
    return isinstance(slot, dict) and slot.get("controlType", "HUMAN") != "BOT"


def draft_map_kind(draft: dict[str, Any] | None) -> str:
    """Map mode from the draft ``mapString`` (wizard modes: empty / random / custom)."""
    raw = str(draft.get("mapString") or "").strip() if draft else ""
    if raw == "random":
        return "random"
    return "custom" if raw else "default"


_draft_map_kind = draft_map_kind


def _draft_seat_kinds(draft: dict[str, Any] | None) -> tuple[SeatKind, ...]:
    """Seat kinds from the draft: bot slots, owned human slots, still-open human slots."""
    if draft is None:
        return ()
    owners = draft.get("owners") or []
    kinds: list[SeatKind] = []
    for index, slot in enumerate(draft.get("slots") or []):
        if not _human_slot(slot):
            kinds.append("bot")
        elif index < len(owners) and owners[index] is not None:
            kinds.append("human")
        else:
            kinds.append("open")
    return tuple(kinds[:MAX_SLOTS])


def build_ad(
    seats: SeatRegistry,
    server_id: str,
    *,
    vps_to_win: int | None = None,
    round_number: int | None = None,
    phase: str | None = None,
    last_move_at: str | None = None,
    tags: Any = None,
    seat_kinds: Any = None,
    map_kind: str | None = None,
) -> LobbyAd | None:
    """``_build_ad_snapshot`` under the seat registry's lock (T-0512).

    The UDP responder calls this from its own thread while HTTP writers mutate
    the registry; holding the same lock yields one consistent snapshot
    instead of a half-updated lobby.
    """
    with seats.lock:
        return _build_ad_snapshot(
            seats,
            server_id,
            vps_to_win=vps_to_win,
            round_number=round_number,
            phase=phase,
            last_move_at=last_move_at,
            tags=tags,
            seat_kinds=seat_kinds,
            map_kind=map_kind,
        )


def _build_ad_snapshot(
    seats: SeatRegistry,
    server_id: str,
    *,
    vps_to_win: int | None = None,
    round_number: int | None = None,
    phase: str | None = None,
    last_move_at: str | None = None,
    tags: Any = None,
    seat_kinds: Any = None,
    map_kind: str | None = None,
) -> LobbyAd | None:
    """Public facts of this server's lobby; ``None`` when no network game is open.

    Shared by ``GET /lobbies`` and the UDP responder, so both always agree. The
    game-state details (T-0471) are supplied by the caller, who owns the state;
    ``map_kind``, the draft-derived seat kinds and the PAX tag fall back to the
    lobby draft when the caller does not pass them.
    """
    if not seats.network:
        return None
    host_name = _text(seats.host_name) or ""
    name = display_name(seats.lobby_name, host_name)
    players = 1  # the host always takes a human seat once a lobby exists
    capacity: int | None = None
    bots = 0
    draft = seats.draft_view()
    if lobby_draft.milty_preparing(draft):
        # T-0599 attempt 2: a prepared-but-unaccepted Milty lobby is neither
        # advertised nor listed (this snapshot feeds both the UDP responder
        # and the own-server entry of ``GET /lobbies``).
        return None
    if draft is not None:
        slots = draft.get("slots") or []
        owners = draft.get("owners") or []
        human = [index for index, slot in enumerate(slots) if _human_slot(slot)]
        bots = len(slots) - len(human)
        capacity = len(human)
        players = sum(1 for index in human if index < len(owners) and owners[index] is not None)
    status: Status
    if seats.in_game:
        status = "in_game"
    elif capacity is not None and players >= capacity:
        status = "full"
    else:
        status = "open"
    kinds = _seat_kinds(seat_kinds) if seat_kinds is not None else _draft_seat_kinds(draft)
    if tags is not None:
        clean_tags = _tags(tags)
    else:
        clean_tags = _tags(["pax"] if draft and draft.get("pax") else [])
    return LobbyAd(
        id=_text(server_id) or str(server_id),
        name=name,
        host_name=host_name,
        players=players,
        capacity=capacity,
        bots=bots,
        status=status,
        vps_to_win=_big_count(vps_to_win, ceiling=999),
        map_kind=_map_kind(map_kind) if map_kind is not None else _draft_map_kind(draft),
        tags=clean_tags,
        round_number=_big_count(round_number, ceiling=999),
        phase=_short_text(phase, limit=20),
        last_move_at=_short_text(last_move_at, limit=40),
        seats=kinds,
        spectators=max(0, min(seats.spectator_count(), 999)),
    )


def _packet(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _header(raw: object) -> dict[str, Any] | None:
    """Payload with the right protocol marker, or ``None`` (strict, never raises)."""
    if not isinstance(raw, dict):
        return None
    if raw.get("protocol") != PROTOCOL:
        return None
    version = raw.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version != PROTOCOL_VERSION:
        return None
    return raw


def encode_query() -> bytes:
    """The broadcast/reply query every lobby server answers."""
    return _packet(
        {"protocol": PROTOCOL, "version": PROTOCOL_VERSION, "kind": _QUERY_KIND}
    )


def is_query(data: bytes) -> bool:
    """Is this UDP packet our query? Malformed traffic is simply not ours."""
    if not data or len(data) > MAX_PACKET:
        return False
    try:
        payload = json.loads(data)
    except (ValueError, TypeError, RecursionError):
        return False  # deeply nested JSON (bounded by MAX_PACKET) is not ours either
    header = _header(payload)
    return header is not None and header.get("kind") == _QUERY_KIND


def encode_reply(ad: LobbyAd, http_port: int) -> bytes:
    """Public reply packet: lobby facts plus the HTTP port. No tokens, no player ids."""
    capacity = None if ad.capacity is None else _count(ad.capacity)
    return _packet(
        {
            "protocol": PROTOCOL,
            "version": PROTOCOL_VERSION,
            "kind": _REPLY_KIND,
            "id": _text(ad.id) or "",
            "name": _text(ad.name) or "",
            "host_name": _text(ad.host_name) or "",
            "players": _count(ad.players),
            "capacity": capacity,
            "bots": _count(ad.bots),
            "status": ad.status if ad.status in STATUSES else "open",
            "vps_to_win": _big_count(ad.vps_to_win, ceiling=999),
            "map_kind": _map_kind(ad.map_kind),
            "tags": list(_tags(ad.tags)),
            "round": _big_count(ad.round_number, ceiling=999),
            "phase": _short_text(ad.phase, limit=20),
            "last_move_at": _short_text(ad.last_move_at, limit=40),
            "seats": list(_seat_kinds(ad.seats)),
            "spectators": _big_count(ad.spectators, ceiling=999) or 0,
            "port": int(http_port),
        }
    )


def parse_reply(data: bytes, sender_ip: str) -> LobbyReply | None:
    """Validate a reply packet; ``None`` for anything malformed (never raises).

    The address always comes from the packet source (``sender_ip``); address-like fields
    in the payload are ignored.
    """
    if not data or len(data) > MAX_PACKET:
        return None
    try:
        payload = json.loads(data)
    except (ValueError, TypeError, RecursionError):
        return None  # deeply nested JSON is simply not a reply
    header = _header(payload)
    if header is None or header.get("kind") != _REPLY_KIND:
        return None
    lobby_id = _text(header.get("id"))
    if not lobby_id:
        return None
    host_name = _text(header.get("host_name"))
    name = _text(header.get("name"))
    if host_name is None or name is None:
        return None
    players = _count(header.get("players"))
    bots = _count(header.get("bots"))
    if players is None or bots is None:
        return None
    capacity = None if header.get("capacity") is None else _count(header.get("capacity"))
    if header.get("capacity") is not None and capacity is None:
        return None
    status = header.get("status")
    if not isinstance(status, str) or status not in STATUSES:
        return None
    port = header.get("port")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        return None
    address = str(sender_ip or "").strip()
    if not address:
        return None
    # The T-0471 detail fields are optional: a reply from an older server (or
    # with a malformed detail) still lists, just without that detail.
    return LobbyReply(
        ad=LobbyAd(
            id=lobby_id,
            name=name or display_name(None, host_name),
            host_name=host_name,
            players=players,
            capacity=capacity,
            bots=bots,
            status=status,
            vps_to_win=_big_count(header.get("vps_to_win"), ceiling=999),
            map_kind=_map_kind(header.get("map_kind")),
            tags=_tags(header.get("tags")),
            round_number=_big_count(header.get("round"), ceiling=999),
            phase=_short_text(header.get("phase"), limit=20),
            last_move_at=_short_text(header.get("last_move_at"), limit=40),
            seats=_seat_kinds(header.get("seats")),
            spectators=_big_count(header.get("spectators"), ceiling=999) or 0,
        ),
        address=address,
        port=int(port),
    )


def local_addresses() -> list[str]:
    """IPv4 addresses of this computer (LAN, ZeroTier, Tailscale…) — never loopback."""
    found: set[str] = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.add(str(info[4][0]))
    except OSError:
        pass
    return sorted(address for address in found if not address.startswith("127."))


def _broadcast_targets(address: str) -> list[str]:
    """Where to send the query from one local address (its /24 broadcast plus loopback)."""
    if address.startswith("127."):
        return ["127.0.0.1"]
    subnet = address.rsplit(".", 1)[0] + ".255" if address.count(".") == 3 else None
    return ["255.255.255.255"] + ([subnet] if subnet else [])


def _is_oversized(exc: OSError) -> bool:
    """Is this ``recvfrom`` error the "datagram larger than the buffer" one?

    Windows reports it as ``WSAEMSGSIZE`` (10040); BSD/Linux as ``EMSGSIZE``.
    """
    return getattr(exc, "winerror", None) == 10040 or exc.errno == errno.EMSGSIZE


# --- Responder + scanner ------------------------------------------------------------------


class LobbyDiscovery:
    """The UDP side of the lobby browser: answer queries (thread) and scan the network.

    ``ad`` returns the lobby facts to advertise (``None`` = nothing to say), ``listed``
    whether this lobby may be advertised at all. Both are called lazily, so the responder
    always answers with the current lobby.
    """

    def __init__(
        self,
        server_id: str,
        http_port: int,
        ad: Callable[[], LobbyAd | None],
        listed: Callable[[], bool],
        port: int = DISCOVERY_PORT,
    ) -> None:
        self.server_id = server_id
        self.http_port = http_port
        self.port = port
        self._ad = ad
        self._listed = listed
        self._socket: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()
        self._cache: tuple[float, list[LobbyReply]] | None = None
        self._cache_lock = threading.Lock()

    # --- responder ---------------------------------------------------------------------

    def start(self) -> None:
        """Bind the discovery port and answer queries in a daemon thread.

        ``SO_REUSEADDR`` lets two servers on one computer both answer. A failed bind
        prints one line and leaves the game running — discovery is a convenience only.
        """
        if self._thread is not None and self._thread.is_alive():
            return
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("", self.port))
                sock.settimeout(0.2)
            except OSError:
                sock.close()
                raise
        except OSError as exc:
            print(f"[discovery] UDP port {self.port} unavailable ({exc}); discovery is off.")
            return
        self._socket = sock
        self._stopping.clear()
        self._thread = threading.Thread(
            target=self._serve, name="lobby-discovery", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """Stop answering and release the port (idempotent)."""
        self._stopping.set()
        sock, self._socket = self._socket, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)

    def _serve(self) -> None:
        sock = self._socket
        while sock is not None and not self._stopping.is_set():
            try:
                data, sender = sock.recvfrom(MAX_PACKET + 1)
            except TimeoutError:
                continue
            except ConnectionResetError:
                continue  # Windows: ICMP port unreachable from an earlier reply
            except OSError as exc:
                if self._stopping.is_set():
                    break  # ``stop()`` closed the socket; nothing left to do
                # Windows raises WSAEMSGSIZE when the datagram is bigger than the buffer:
                # one oversized packet from anyone must not switch discovery off. Any other
                # socket error is transient: wait a little instead of spinning.
                if not _is_oversized(exc):
                    self._stopping.wait(0.05)
                continue
            if not is_query(data):
                continue
            try:
                ad = self._ad()
                if ad is None or not self._listed():
                    continue
                sock.sendto(encode_reply(ad, self.http_port), sender)
            except OSError:
                continue
            except Exception:  # noqa: BLE001 — a daemon thread must survive a bad caller
                continue

    # --- scanner -----------------------------------------------------------------------

    def scan(self, timeout: float = 0.6) -> list[LobbyReply]:
        """Ask every local network for lobbies; results cached for ``CACHE_TTL`` seconds.

        The lock spans the cache check *and* the gather: two browser tabs asking at the same
        moment run one scan, and the second one reuses its fresh result.
        """
        with self._cache_lock:
            cached = self._cache
            if cached is not None and time.monotonic() - cached[0] < CACHE_TTL:
                return list(cached[1])
            found = self._gather(timeout)
            self._cache = (time.monotonic(), found)
            return list(found)

    def _gather(self, timeout: float) -> list[LobbyReply]:
        query = encode_query()
        probes: list[socket.socket] = []
        try:
            for address in [*local_addresses(), "127.0.0.1"]:
                sock = self._open_probe(address)
                if sock is None:
                    continue
                probes.append(sock)
                for target in _broadcast_targets(address):
                    try:
                        sock.sendto(query, (target, self.port))
                    except OSError:
                        continue  # one interface cannot broadcast — the others still can
            return self._collect(probes, timeout)
        finally:
            for sock in probes:
                try:
                    sock.close()
                except OSError:
                    pass

    @staticmethod
    def _open_probe(address: str) -> socket.socket | None:
        """A broadcast-capable UDP socket bound to one local address (``None`` on failure)."""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        except OSError:
            return None
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind((address, 0))
        except OSError:
            sock.close()
            return None
        return sock

    def _collect(self, probes: list[socket.socket], timeout: float) -> list[LobbyReply]:
        found: dict[str, LobbyReply] = {}
        alive = list(probes)
        deadline = time.monotonic() + timeout
        while alive:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            ready, _, _ = select.select(alive, [], [], remaining)
            if not ready:
                break
            for sock in ready:
                try:
                    data, (ip, _port) = sock.recvfrom(MAX_PACKET + 1)
                except ConnectionResetError:
                    continue  # Windows: ICMP port unreachable
                except TimeoutError:
                    continue
                except OSError as exc:
                    if _is_oversized(exc):
                        continue  # oversized datagram: ignore it, keep this interface alive
                    alive.remove(sock)  # the socket itself is broken
                    continue
                reply = parse_reply(data, str(ip))
                if reply is None or reply.ad.id == self.server_id:
                    continue
                previous = found.get(reply.ad.id)
                if previous is not None and (
                    not previous.address.startswith("127.")
                    or reply.address.startswith("127.")
                ):
                    continue  # the real LAN address wins over loopback
                found[reply.ad.id] = reply
        return sorted(
            found.values(),
            key=lambda reply: (reply.ad.status != "open", reply.ad.name.lower(), reply.ad.id),
        )
