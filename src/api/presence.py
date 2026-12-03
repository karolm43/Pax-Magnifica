"""Presence over the board: what the other players point at and hold (RULES.md 44.8).

The server passes short-lived messages between the WebSocket connections of the seats: no game
state, no event store, no snapshot, no Activity entry, no HTTP route. Losing a message is
harmless. Text -> ``Presence`` only; every message that does not match the contract in 44.8
(bad JSON, unknown key, wrong kind, out-of-range number, bad id, too long) parses to ``None``
and the socket stays open.

Pure module: no FastAPI import and no clock of its own (``RateLimit`` receives ``now`` from the
caller), so the limits are testable without sleeping.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass

MESSAGE_TYPE = "presence"
"""Value of the ``type`` field in both directions."""

MAX_TEXT = 2048
"""Longest accepted client text, in characters (44.8 "Limits")."""

MAX_COORD = 20_000.0
"""Largest accepted absolute board coordinate (unscaled units from the tile centre)."""

MAX_TILE = 8
"""Longest accepted ``tile`` value: map positions are letters and digits only."""

MAX_ID = 16
"""Longest accepted held-piece id (``cv``, ``tactic``, async unit ids)."""

MAX_HELD = 12
"""At most this many held pieces in one message."""

MIN_COUNT = 1
"""Smallest accepted ``count`` of a held piece."""

MAX_COUNT = 99
"""Largest accepted ``count`` of a held piece."""

MESSAGES_PER_SECOND = 30.0
"""Sustained rate of presence messages per connection (44.8 "Limits")."""

BURST = 10
"""Messages a connection may send back to back before the rate limit bites."""

_TILE_RE = re.compile(rf"[A-Za-z0-9]{{1,{MAX_TILE}}}")
_ID_RE = re.compile(rf"[a-z0-9_]{{1,{MAX_ID}}}")

_HELD_KINDS = frozenset({"unit", "token"})
"""Only public pieces: a ship from the pool and the command token from the tactic pool."""

_TOP_KEYS = frozenset({"type", "pointer", "held"})
_POINTER_KEYS = frozenset({"tile", "x", "y"})
_HELD_KEYS = frozenset({"kind", "id", "count"})


@dataclass(frozen=True)
class Pointer:
    """Where the pointer is: a map tile, or free coordinates when it is over no tile.

    ``x``/``y`` are unscaled board units from the centre of ``tile``; with ``tile is None``
    they are a vector from the lattice pivot of the unrotated board.
    """

    tile: str | None
    x: float
    y: float


@dataclass(frozen=True)
class HeldPiece:
    """A piece held over the board: a unit (``id`` = async id) or the tactic token."""

    kind: str
    id: str
    count: int


@dataclass(frozen=True)
class Presence:
    """One presence message: the pointer (``None`` = left the map) and the held pieces."""

    pointer: Pointer | None
    held: tuple[HeldPiece, ...] = ()

    def payload(self, player_id: str) -> dict[str, object]:
        """The relayed message; ``player`` is the sender's seat, ``type`` is the first key."""
        return {
            "type": MESSAGE_TYPE,
            "player": player_id,
            "pointer": _pointer_payload(self.pointer),
            "held": [
                {"kind": piece.kind, "id": piece.id, "count": piece.count}
                for piece in self.held
            ],
        }


def parse(text: str) -> Presence | None:
    """Client text -> ``Presence``; ``None`` for anything that is not a valid message.

    The message carries no identity: ``player`` is not an accepted key at all, so a client
    cannot claim somebody else's seat (44.8).
    """
    if len(text) > MAX_TEXT:
        return None
    try:
        raw: object = json.loads(text)
    except ValueError:
        return None
    if not isinstance(raw, dict) or set(raw) != _TOP_KEYS:
        return None
    if raw.get("type") != MESSAGE_TYPE:
        return None
    pointer_ok, pointer = _parse_pointer(raw.get("pointer"))
    if not pointer_ok:
        return None
    held = _parse_held(raw.get("held"))
    if held is None:
        return None
    return Presence(pointer=pointer, held=held)


def _pointer_payload(pointer: Pointer | None) -> dict[str, object] | None:
    if pointer is None:
        return None
    return {"tile": pointer.tile, "x": pointer.x, "y": pointer.y}


def _parse_pointer(raw: object) -> tuple[bool, Pointer | None]:
    """``(valid, pointer)`` — the flag separates an invalid pointer from ``"pointer": null``."""
    if raw is None:
        return True, None
    if not isinstance(raw, dict) or set(raw) != _POINTER_KEYS:
        return False, None
    tile = raw.get("tile")
    if tile is not None and (not isinstance(tile, str) or not _TILE_RE.fullmatch(tile)):
        return False, None
    x = _finite(raw.get("x"))
    y = _finite(raw.get("y"))
    if x is None or y is None:
        return False, None
    return True, Pointer(tile=tile, x=x, y=y)


def _finite(raw: object) -> float | None:
    """A finite number within ±``MAX_COORD``; ``None`` for ``NaN``, booleans, text, overflow.

    An ``int`` is range-checked BEFORE ``float``: a huge JSON integer (thousands of digits)
    would raise ``OverflowError`` in the conversion and kill the socket (44.8: invalid input is
    ignored, the socket stays open).
    """
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return None
    if isinstance(raw, int):
        if abs(raw) > MAX_COORD:
            return None
        return float(raw)
    if not math.isfinite(raw) or abs(raw) > MAX_COORD:
        return None
    return raw


def _parse_held(raw: object) -> tuple[HeldPiece, ...] | None:
    """``None`` = invalid list; an empty list is a valid "empty hand"."""
    if not isinstance(raw, list) or len(raw) > MAX_HELD:
        return None
    pieces: list[HeldPiece] = []
    for entry in raw:
        piece = _parse_piece(entry)
        if piece is None:
            return None
        pieces.append(piece)
    return tuple(pieces)


def _parse_piece(raw: object) -> HeldPiece | None:
    if not isinstance(raw, dict) or set(raw) != _HELD_KEYS:
        return None
    kind = raw.get("kind")
    ident = raw.get("id")
    count = raw.get("count")
    if not isinstance(kind, str) or kind not in _HELD_KINDS:
        return None
    if not isinstance(ident, str) or not _ID_RE.fullmatch(ident):
        return None
    if isinstance(count, bool) or not isinstance(count, int):
        return None
    if not MIN_COUNT <= count <= MAX_COUNT:
        return None
    return HeldPiece(kind=kind, id=ident, count=count)


class RateLimit:
    """Token bucket per connection: ``MESSAGES_PER_SECOND`` sustained, ``BURST`` at once.

    ``now`` comes from the caller (monotonic seconds), so the class holds no clock and tests
    need not sleep. ``free`` messages (``"pointer": null``) always pass and cost no token.
    """

    def __init__(self, *, rate: float = MESSAGES_PER_SECOND, burst: int = BURST) -> None:
        self._rate = rate
        self._burst = float(burst)
        self._tokens = float(burst)
        self._last: float | None = None

    def allow(self, now: float, *, free: bool = False) -> bool:
        """``True`` = relay it; ``False`` = over the limit, drop this one (44.8)."""
        if free:
            return True
        if self._last is not None:
            elapsed = max(0.0, now - self._last)  # a clock going backwards adds nothing
            self._tokens = min(self._burst, self._tokens + elapsed * self._rate)
        self._last = now
        if self._tokens < 1.0:
            return False
        self._tokens -= 1.0
        return True
