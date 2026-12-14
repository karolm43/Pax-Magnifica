"""Milty draft state: faction pool, bans, snake picks, bot picks, map assembly.

Pure ``state -> state`` functions (R44 44.5d): nothing here mutates its input -
every transition returns a new frozen :class:`MiltyDraft`. Randomness always
comes from a caller-injected ``random.Random``; there is no ``time`` and no
global random in this module. Authorization (who may act for a seat) is an
``api/`` concern: core functions take the acting *seat* explicitly, so the API
layer can let a seat's own player act, or the host act for any seat, without
core knowing about actors, tokens or lapses. A seat changing occupant keeps
its picks because picks are keyed by seat index, never by player.

Draft shape (R44 44.5d): 6 seats only. With bans on, each seat in the drawn
order bans one faction from a pool of ``faction_count + 6``, leaving exactly
``faction_count``. Then a snake of 18 picks (order, reversed order, order):
each pick takes one thing the seat does not have yet - a slice, a faction or
a position 1-6. Position 1 is the speaker; positions map to home slots
``301, 304, 307, 310, 313, 316`` in order.

Serialised drafts carry a ``version`` (currently 1). A future version bump
must either migrate old dicts or refuse them and have the lobby start a fresh
draft - this is pre-game state, so resetting it is always safe.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from src.core import faction_deal
from src.core.home_slots import HOME_SLOT_COLORS_6P
from src.core.milty_slices import SLICE_SIZE, slice_positions
from src.core.positions import ordered_positions
from src.core.registry import StaticDataRegistry

__all__ = [
    "DRAFT_SCHEMA_VERSION",
    "HOME_POSITIONS",
    "SEAT_COUNT",
    "DraftAction",
    "LegalActions",
    "MiltyDraft",
    "SeatPicks",
    "SeatResult",
    "assemble_map_string",
    "ban",
    "bot_action",
    "create_draft",
    "current_turn",
    "draw_factions",
    "legal_actions",
    "new_draft",
    "pick",
    "remaining_factions",
    "reroll_factions",
    "result",
    "speaker_seat",
    "start",
]

SEAT_COUNT = 6
"""Milty is a 6-player draft only (R44 44.5d); every seat count is checked."""

HOME_POSITIONS: tuple[str, ...] = tuple(sorted(HOME_SLOT_COLORS_6P))
"""Home slots in draft-position order: position 1 -> ``301``, ..., 6 -> ``316``."""

_PHASES = ("waiting", "banning", "picking", "done")
_PICK_KINDS = ("slice", "faction", "position")
_BAN_COUNT = SEAT_COUNT
_MAP_TOKEN_COUNT = 36

DRAFT_SCHEMA_VERSION = 1
"""Serialised draft version written by ``to_dict``.

``from_dict`` accepts a missing ``version`` as version 1 (drafts written before
the key existed). Any other version is refused: a future bump must migrate old
dicts or reset the (pre-game) lobby draft.
"""

_DRAFT_DICT_KEYS = frozenset(
    {
        "version",
        "slices",
        "factions",
        "bansEnabled",
        "phase",
        "order",
        "banned",
        "picks",
        "history",
    }
)
# "version" is the one optional key: absent means version 1 (see above).
_REQUIRED_DICT_KEYS = _DRAFT_DICT_KEYS - {"version"}


def _checked_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    return value


def _checked_seat(value: Any, name: str = "seat") -> int:
    seat = _checked_int(name, value)
    if not 0 <= seat < SEAT_COUNT:
        raise ValueError(f"{name} must be a seat index 0..{SEAT_COUNT - 1}, got {seat}")
    return seat


def _checked_str(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} must be a non-empty string")
    return value


# --- Faction pool -------------------------------------------------------------


def draw_factions(
    registry: StaticDataRegistry,
    rng: random.Random,
    count: int,
    bans: bool,
    pool: Sequence[str] | None = None,
) -> list[str]:
    """Draw the Milty faction pool: ``count`` factions, plus 6 when bans are on.

    Families and the mentor rule are exactly the draw-two deal's
    (``faction_deal.deal_offers``): one id per family, a variant never dealt
    together with its mentor, families weighted equally. ``pool`` optionally
    restricts the playable factions (the host's R28 pool); ``None`` draws from
    every playable faction of the active sources.

    Raises:
        ValueError: ``count`` below 6, bans not a boolean, or the pool cannot
            supply that many distinct families under the family/mentor rules.
    """
    wanted = _checked_int("count", count)
    if wanted < SEAT_COUNT:
        raise ValueError(
            f"A Milty draft needs at least {SEAT_COUNT} factions (one per seat), "
            f"got {wanted}."
        )
    if not isinstance(bans, bool):
        raise ValueError("bans must be a boolean")
    need = wanted + (_BAN_COUNT if bans else 0)
    source = (
        faction_deal.playable_faction_ids(registry) if pool is None else list(pool)
    )
    offers = faction_deal.deal_offers(source, 1, need, rng, registry)
    return list(offers[0])


def reroll_factions(
    registry: StaticDataRegistry,
    rng: random.Random,
    count: int,
    bans: bool,
    pool: Sequence[str] | None = None,
) -> list[str]:
    """Reroll the faction pool - the same draw as :func:`draw_factions` (R44 44.5d)."""
    return draw_factions(registry, rng, count, bans, pool)


# --- Draft state ---------------------------------------------------------------


@dataclass(frozen=True)
class SeatPicks:
    """What one seat holds so far; each field is ``None`` until picked."""

    slice_index: int | None = None
    faction_id: str | None = None
    position: int | None = None

    def has(self, kind: str) -> bool:
        """Whether the seat already holds ``kind`` (``slice``/``faction``/``position``)."""
        if kind == "slice":
            return self.slice_index is not None
        if kind == "faction":
            return self.faction_id is not None
        if kind == "position":
            return self.position is not None
        raise ValueError(f"Unknown pick kind: {kind!r}")

    @property
    def is_complete(self) -> bool:
        return (
            self.slice_index is not None
            and self.faction_id is not None
            and self.position is not None
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "slice": self.slice_index,
            "faction": self.faction_id,
            "position": self.position,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> SeatPicks:
        """Strict camelCase dict -> ``SeatPicks``. Raises ``ValueError``."""
        if not isinstance(raw, Mapping):
            raise ValueError("picks entries must be objects with slice/faction/position")
        known = {"slice", "faction", "position"}
        unknown = sorted(set(raw) - known)
        if unknown:
            raise ValueError(f"Unknown pick field(s): {', '.join(unknown)}")
        missing = sorted(known - set(raw))
        if missing:
            raise ValueError(f"Missing pick field(s): {', '.join(missing)}")
        slice_value = raw["slice"]
        if slice_value is not None:
            slice_value = _checked_int("slice", slice_value)
            if slice_value < 0:
                raise ValueError("slice must not be negative")
        faction_value = raw["faction"]
        if faction_value is not None:
            faction_value = _checked_str("faction", faction_value)
        position_value = raw["position"]
        if position_value is not None:
            position_value = _checked_int("position", position_value)
            if not 1 <= position_value <= SEAT_COUNT:
                raise ValueError(f"position must be 1..{SEAT_COUNT}")
        return cls(
            slice_index=slice_value,
            faction_id=faction_value,
            position=position_value,
        )


@dataclass(frozen=True)
class DraftAction:
    """One recorded draft step, in the order it happened.

    ``action`` is ``start`` (``seat``/``value`` are ``None``), ``ban`` (value is
    a faction id) or a pick kind (``slice`` -> slice index, ``faction`` ->
    faction id, ``position`` -> 1..6).
    """

    action: str
    seat: int | None = None
    value: str | int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"action": self.action, "seat": self.seat, "value": self.value}

    @classmethod
    def from_dict(cls, raw: Any) -> DraftAction:
        """Strict dict -> ``DraftAction``. Raises ``ValueError``."""
        if not isinstance(raw, Mapping):
            raise ValueError("history entries must be objects with action/seat/value")
        known = {"action", "seat", "value"}
        unknown = sorted(set(raw) - known)
        if unknown:
            raise ValueError(f"Unknown history field(s): {', '.join(unknown)}")
        missing = sorted(known - set(raw))
        if missing:
            raise ValueError(f"Missing history field(s): {', '.join(missing)}")
        action = _checked_str("action", raw["action"])
        if action not in ("start", "ban", *_PICK_KINDS):
            raise ValueError(f"Unknown history action: {action!r}")
        seat_raw = raw["seat"]
        seat = None if seat_raw is None else _checked_seat(seat_raw)
        value_raw = raw["value"]
        if action == "start":
            if seat is not None or value_raw is not None:
                raise ValueError("history 'start' entries carry no seat or value")
            value: str | int | None = None
        elif action == "ban" or action == "faction":
            if seat is None:
                raise ValueError(f"history {action!r} entries need a seat")
            value = _checked_str("value", value_raw)
        elif action == "slice":
            if seat is None:
                raise ValueError("history 'slice' entries need a seat")
            value = _checked_int("value", value_raw)
            if value < 0:
                raise ValueError("value (slice index) must not be negative")
        else:  # position
            if seat is None:
                raise ValueError("history 'position' entries need a seat")
            value = _checked_int("value", value_raw)
            if not 1 <= value <= SEAT_COUNT:
                raise ValueError(f"value (position) must be 1..{SEAT_COUNT}")
        return cls(action=action, seat=seat, value=value)


@dataclass(frozen=True)
class MiltyDraft:
    """Serialisable Milty draft state for the 6 seats (R44 44.5d).

    ``slices`` are the accepted slices (tile ids in slot order, from
    ``milty_slices``); ``factions`` is the drawn pool *before* bans. ``banned``
    holds ``(seat, faction_id)`` pairs in ban order; ``picks`` holds one
    :class:`SeatPicks` per seat index (0..5) - a seat changing occupant keeps
    its picks because they are keyed by seat, not by player. Construct through
    :func:`create_draft` (or this dataclass with the first three fields), then
    drive it with :func:`start`, :func:`ban`, :func:`pick`, :func:`bot_action`.
    """

    slices: tuple[tuple[str, ...], ...]
    factions: tuple[str, ...]
    bans_enabled: bool
    phase: str = "waiting"
    order: tuple[int, ...] = ()
    banned: tuple[tuple[int, str], ...] = ()
    picks: tuple[SeatPicks, ...] = ()
    history: tuple[DraftAction, ...] = ()
    version: int = DRAFT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        checked_version = _checked_int("version", self.version)
        if checked_version != DRAFT_SCHEMA_VERSION:
            raise ValueError(
                f"Unsupported MiltyDraft version {checked_version}; "
                f"expected {DRAFT_SCHEMA_VERSION} (a pre-game draft can be reset)"
            )
        slices = _normalised_slices(self.slices)
        factions = _normalised_factions(self.factions, self.bans_enabled)
        phase = self.phase
        if phase not in _PHASES:
            raise ValueError(f"phase must be one of {_PHASES}, got {phase!r}")
        order = _normalised_order(self.order, phase)
        banned = _normalised_banned(self.banned, factions, phase, self.bans_enabled)
        picks = _normalised_picks(
            self.picks, slices, set(factions), {fid for _, fid in banned}, phase
        )
        history = _normalised_history(self.history, slices, set(factions))
        _validate_history_prefix(
            factions=factions,
            bans_enabled=self.bans_enabled,
            phase=phase,
            order=order,
            banned=banned,
            picks=picks,
            history=history,
            slice_count=len(slices),
        )
        object.__setattr__(self, "slices", slices)
        object.__setattr__(self, "factions", factions)
        object.__setattr__(self, "order", order)
        object.__setattr__(self, "banned", banned)
        object.__setattr__(self, "picks", picks)
        object.__setattr__(self, "history", history)

    def to_dict(self) -> dict[str, Any]:
        """CamelCase dict form; survives ``json.dumps``/``json.loads`` exactly."""
        return {
            "version": self.version,
            "slices": [list(slice_tiles) for slice_tiles in self.slices],
            "factions": list(self.factions),
            "bansEnabled": self.bans_enabled,
            "phase": self.phase,
            "order": list(self.order),
            # Insertion order is ban order, and JSON round-trips preserve it.
            "banned": {str(seat): faction_id for seat, faction_id in self.banned},
            "picks": [seat_picks.to_dict() for seat_picks in self.picks],
            "history": [entry.to_dict() for entry in self.history],
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> MiltyDraft:
        """Strict inverse of :meth:`to_dict`.

        Raises:
            ValueError: On unknown or missing keys (an older/partial dict is
                refused by name instead of being silently half-loaded), on an
                unsupported ``version``, on a history that is not exactly a
                legal ban/snake prefix, or on any value that does not fit the
                state invariants.

        A missing ``version`` key is accepted as version 1 (the choice for
        drafts written before the key existed); any other version value is
        refused - a pre-game draft can simply be reset.
        """
        if not isinstance(raw, Mapping):
            raise ValueError("MiltyDraft must be loaded from an object")
        unknown = sorted(set(raw) - _DRAFT_DICT_KEYS)
        if unknown:
            raise ValueError(f"Unknown MiltyDraft field(s): {', '.join(unknown)}")
        missing = sorted(_REQUIRED_DICT_KEYS - set(raw))
        if missing:
            raise ValueError(f"Missing MiltyDraft field(s): {', '.join(missing)}")
        version = _checked_int("version", raw.get("version", DRAFT_SCHEMA_VERSION))
        if version != DRAFT_SCHEMA_VERSION:
            raise ValueError(
                f"Unsupported MiltyDraft version {version}; "
                f"expected {DRAFT_SCHEMA_VERSION} (a pre-game draft can be reset)"
            )
        bans_enabled = raw["bansEnabled"]
        if not isinstance(bans_enabled, bool):
            raise ValueError("bansEnabled must be a boolean")
        phase = _checked_str("phase", raw["phase"])
        return cls(
            slices=_slices_from_dict(raw["slices"]),
            factions=_factions_from_dict(raw["factions"]),
            bans_enabled=bans_enabled,
            phase=phase,
            order=_order_from_dict(raw["order"]),
            banned=_banned_from_dict(raw["banned"]),
            picks=_picks_from_dict(raw["picks"]),
            history=_history_from_dict(raw["history"]),
            version=version,
        )


def _normalised_slices(
    slices: Sequence[Sequence[str]],
) -> tuple[tuple[str, ...], ...]:
    if isinstance(slices, (str, bytes)) or not isinstance(slices, Sequence):
        raise ValueError("slices must be a sequence of slices")
    if len(slices) < SEAT_COUNT:
        raise ValueError(
            f"A Milty draft needs at least {SEAT_COUNT} slices (one per seat), "
            f"got {len(slices)}."
        )
    normalised: list[tuple[str, ...]] = []
    seen: set[str] = set()
    for index, slice_tiles in enumerate(slices):
        if isinstance(slice_tiles, (str, bytes)) or not isinstance(slice_tiles, Sequence):
            raise ValueError(f"slices[{index}] must be a sequence of tile ids")
        if len(slice_tiles) != SLICE_SIZE:
            raise ValueError(
                f"slices[{index}] has {len(slice_tiles)} tiles, expected {SLICE_SIZE}"
            )
        tiles = tuple(_checked_str(f"slices[{index}] tile", tile) for tile in slice_tiles)
        for tile in tiles:
            if tile in seen:
                raise ValueError(f"Duplicate tile in slices: {tile!r}")
            seen.add(tile)
        normalised.append(tiles)
    return tuple(normalised)


def _normalised_factions(factions: Sequence[str], bans_enabled: bool) -> tuple[str, ...]:
    if not isinstance(bans_enabled, bool):
        raise ValueError("bansEnabled must be a boolean")
    if isinstance(factions, (str, bytes)) or not isinstance(factions, Sequence):
        raise ValueError("factions must be a sequence of faction ids")
    pool = tuple(_checked_str("faction", faction_id) for faction_id in factions)
    if len(set(pool)) != len(pool):
        raise ValueError("factions must not repeat a faction id")
    # After the bans exactly `faction count` factions remain, and every seat
    # needs one, so the remainder may never drop below the seat count.
    remaining = len(pool) - (_BAN_COUNT if bans_enabled else 0)
    if remaining < SEAT_COUNT:
        raise ValueError(
            f"The faction pool leaves only {remaining} factions after bans, "
            f"but {SEAT_COUNT} seats each need one."
        )
    return pool


def _normalised_order(order: Sequence[int], phase: str) -> tuple[int, ...]:
    if isinstance(order, (str, bytes)) or not isinstance(order, Sequence):
        raise ValueError("order must be a sequence of seat indices")
    seats = tuple(_checked_seat(seat, "order entry") for seat in order)
    if phase == "waiting":
        if seats:
            raise ValueError("order must be empty while the draft is waiting")
    elif sorted(seats) != list(range(SEAT_COUNT)):
        raise ValueError(
            f"order must be a permutation of the {SEAT_COUNT} seats 0..{SEAT_COUNT - 1}"
        )
    return seats


def _normalised_banned(
    banned: Sequence[tuple[int, str]],
    factions: tuple[str, ...],
    phase: str,
    bans_enabled: bool,
) -> tuple[tuple[int, str], ...]:
    if isinstance(banned, (str, bytes)) or not isinstance(banned, Sequence):
        raise ValueError("banned must be a sequence of (seat, faction) pairs")
    pairs: list[tuple[int, str]] = []
    seen_seats: set[int] = set()
    seen_factions: set[str] = set()
    pool = set(factions)
    for entry in banned:
        if not isinstance(entry, (tuple, list)) or len(entry) != 2:
            raise ValueError("banned entries must be (seat, faction) pairs")
        seat = _checked_seat(entry[0])
        faction_id = _checked_str("banned faction", entry[1])
        if faction_id not in pool:
            raise ValueError(f"Banned faction {faction_id!r} is not in the faction pool")
        if seat in seen_seats:
            raise ValueError(f"Seat {seat} banned more than one faction")
        if faction_id in seen_factions:
            raise ValueError(f"Faction {faction_id!r} was banned twice")
        seen_seats.add(seat)
        seen_factions.add(faction_id)
        pairs.append((seat, faction_id))
    if bans_enabled:
        if phase == "banning" and len(pairs) >= _BAN_COUNT:
            raise ValueError("the ban round is complete; phase should be picking")
        if phase in ("picking", "done") and len(pairs) != _BAN_COUNT:
            raise ValueError(
                f"expected {_BAN_COUNT} bans before picking, got {len(pairs)}"
            )
        if phase == "waiting" and pairs:
            raise ValueError("no bans may exist while the draft is waiting")
    elif pairs:
        raise ValueError("bans exist but bans are disabled for this draft")
    return tuple(pairs)


def _normalised_picks(
    picks: Sequence[SeatPicks],
    slices: tuple[tuple[str, ...], ...],
    pool: set[str],
    banned_factions: set[str],
    phase: str,
) -> tuple[SeatPicks, ...]:
    if isinstance(picks, (str, bytes)) or not isinstance(picks, Sequence):
        raise ValueError("picks must be a sequence of SeatPicks, one per seat")
    if len(picks) == 0:
        normalised = tuple(SeatPicks() for _ in range(SEAT_COUNT))
    elif len(picks) == SEAT_COUNT:
        normalised = tuple(picks)
    else:
        raise ValueError(
            f"picks must hold exactly {SEAT_COUNT} seats, got {len(picks)} "
            "(Milty is a 6-player draft)"
        )
    for seat_picks in normalised:
        if not isinstance(seat_picks, SeatPicks):
            raise ValueError("picks entries must be SeatPicks")
    taken_slices: dict[int, int] = {}
    taken_factions: dict[str, int] = {}
    taken_positions: dict[int, int] = {}
    for seat, seat_picks in enumerate(normalised):
        if seat_picks.slice_index is not None:
            checked = _checked_int("slice pick", seat_picks.slice_index)
            if not 0 <= checked < len(slices):
                raise ValueError(f"Seat {seat} picked slice {checked}, which does not exist")
            if checked in taken_slices:
                raise ValueError(f"Slice {checked} was picked by two seats")
            taken_slices[checked] = seat
        if seat_picks.faction_id is not None:
            faction_id = _checked_str("faction pick", seat_picks.faction_id)
            if faction_id not in pool:
                raise ValueError(f"Seat {seat} picked {faction_id!r}, not in the pool")
            if faction_id in banned_factions:
                raise ValueError(f"Seat {seat} picked banned faction {faction_id!r}")
            if faction_id in taken_factions:
                raise ValueError(f"Faction {faction_id!r} was picked by two seats")
            taken_factions[faction_id] = seat
        if seat_picks.position is not None:
            position = _checked_int("position pick", seat_picks.position)
            if not 1 <= position <= SEAT_COUNT:
                raise ValueError(f"Seat {seat} picked position {position}, must be 1..6")
            if position in taken_positions:
                raise ValueError(f"Position {position} was picked by two seats")
            taken_positions[position] = seat
    if phase == "waiting" and any(
        seat_picks.slice_index is not None
        or seat_picks.faction_id is not None
        or seat_picks.position is not None
        for seat_picks in normalised
    ):
        raise ValueError("no picks may exist while the draft is waiting")
    if phase == "banning" and (
        taken_slices or taken_factions or taken_positions
    ):
        raise ValueError("no picks may exist before the picking phase")
    if phase == "done" and not all(seat_picks.is_complete for seat_picks in normalised):
        raise ValueError("a done draft needs a slice, faction and position for every seat")
    return normalised


def _normalised_history(
    history: Sequence[DraftAction],
    slices: tuple[tuple[str, ...], ...],
    pool: set[str],
) -> tuple[DraftAction, ...]:
    if isinstance(history, (str, bytes)) or not isinstance(history, Sequence):
        raise ValueError("history must be a sequence of DraftAction entries")
    for entry in history:
        if not isinstance(entry, DraftAction):
            raise ValueError("history entries must be DraftAction")
        if entry.seat is not None:
            _checked_seat(entry.seat)
        if entry.action == "start":
            if entry.seat is not None or entry.value is not None:
                raise ValueError("history 'start' entries carry no seat or value")
        elif entry.action in ("ban", "faction"):
            if entry.seat is None:
                raise ValueError(f"history {entry.action!r} entries need a seat")
            if not isinstance(entry.value, str) or entry.value not in pool:
                raise ValueError(f"history {entry.action!r} value {entry.value!r} is not pooled")
        elif entry.action == "slice":
            if entry.seat is None:
                raise ValueError("history 'slice' entries need a seat")
            if not isinstance(entry.value, int) or isinstance(entry.value, bool):
                raise ValueError("history 'slice' value must be an integer index")
            if not 0 <= entry.value < len(slices):
                raise ValueError(f"history 'slice' value {entry.value} does not exist")
        elif entry.action == "position":
            if entry.seat is None:
                raise ValueError("history 'position' entries need a seat")
            if not isinstance(entry.value, int) or isinstance(entry.value, bool):
                raise ValueError("history 'position' value must be an integer")
            if not 1 <= entry.value <= SEAT_COUNT:
                raise ValueError(f"history 'position' value {entry.value} must be 1..{SEAT_COUNT}")
        else:
            raise ValueError(f"Unknown history action: {entry.action!r}")
    return tuple(history)


def _validate_history_prefix(
    *,
    factions: tuple[str, ...],
    bans_enabled: bool,
    phase: str,
    order: tuple[int, ...],
    banned: tuple[tuple[int, str], ...],
    picks: tuple[SeatPicks, ...],
    history: tuple[DraftAction, ...],
    slice_count: int,
) -> None:
    """Replay ``history`` and require it to be exactly this draft's past.

    The bans must follow the draft order, then the picks must follow the
    snake (order, reversed order, order) with one new kind per pick, and the
    replayed bans/picks/phase must equal the stored ones. A draft whose
    fields merely look plausible (unique picks, plausible phase) but whose
    history is not a legal prefix is refused here instead of soft-locking
    later - e.g. ``current_turn`` would otherwise point at a seat that
    already holds everything.

    Raises:
        ValueError: On any illegal step or disagreement with the stored state.
    """
    pool = set(factions)
    if not history:
        if (
            phase != "waiting"
            or order
            or banned
            or any(
                seat_picks.slice_index is not None
                or seat_picks.faction_id is not None
                or seat_picks.position is not None
                for seat_picks in picks
            )
        ):
            raise ValueError(
                "history is empty but the draft is not a fresh waiting draft; "
                "history must be exactly a legal prefix of the draft"
            )
        return
    if history[0].action != "start":
        raise ValueError("history must begin with a single 'start' entry")
    replay_phase = "banning" if bans_enabled else "picking"
    replay_banned: list[tuple[int, str]] = []
    replay_picks: list[SeatPicks] = [SeatPicks() for _ in range(SEAT_COUNT)]
    snake = order + tuple(reversed(order)) + order
    for index, entry in enumerate(history[1:], start=1):
        where = f"history[{index}]"
        if replay_phase == "done":
            raise ValueError(f"{where}: action after the draft is done")
        if entry.action == "start":
            raise ValueError(f"{where}: duplicate 'start' in history")
        if replay_phase == "banning":
            if entry.action != "ban":
                raise ValueError(
                    f"{where}: {entry.action!r} during the ban round, expected 'ban'"
                )
            expected_seat = order[len(replay_banned)]
            if entry.seat != expected_seat:
                raise ValueError(
                    f"{where}: ban by seat {entry.seat}, but the draft order "
                    f"expects seat {expected_seat} to ban next"
                )
            if entry.value in {faction_id for _, faction_id in replay_banned}:
                raise ValueError(f"{where}: faction {entry.value!r} banned twice")
            assert isinstance(entry.value, str)  # normalised above
            replay_banned.append((expected_seat, entry.value))
            if len(replay_banned) == _BAN_COUNT:
                replay_phase = "picking"
            continue
        # replay_phase == "picking"
        if entry.action not in _PICK_KINDS:
            raise ValueError(
                f"{where}: {entry.action!r} during picking, "
                "expected one of slice/faction/position"
            )
        pick_count = sum(
            (seat_picks.slice_index is not None)
            + (seat_picks.faction_id is not None)
            + (seat_picks.position is not None)
            for seat_picks in replay_picks
        )
        expected_seat = snake[pick_count]
        if entry.seat != expected_seat:
            raise ValueError(
                f"{where}: pick by seat {entry.seat}, but the snake order "
                f"expects seat {expected_seat} to pick next"
            )
        seat_picks = replay_picks[expected_seat]
        if seat_picks.has(entry.action):
            raise ValueError(
                f"{where}: seat {expected_seat} already has a {entry.action} "
                "(one kind per pick)"
            )
        if entry.action == "slice":
            if not isinstance(entry.value, int) or isinstance(entry.value, bool):
                raise ValueError(f"{where}: slice value must be an integer index")
            if not 0 <= entry.value < slice_count:
                raise ValueError(f"{where}: slice {entry.value} does not exist")
            if any(p.slice_index == entry.value for p in replay_picks):
                raise ValueError(f"{where}: slice {entry.value} already taken")
            replay_picks[expected_seat] = replace(
                seat_picks, slice_index=entry.value
            )
        elif entry.action == "faction":
            if not isinstance(entry.value, str) or entry.value not in pool:
                raise ValueError(f"{where}: faction {entry.value!r} is not in the pool")
            if entry.value in {faction_id for _, faction_id in replay_banned}:
                raise ValueError(f"{where}: faction {entry.value!r} has been banned")
            if any(p.faction_id == entry.value for p in replay_picks):
                raise ValueError(f"{where}: faction {entry.value!r} already taken")
            replay_picks[expected_seat] = replace(
                seat_picks, faction_id=entry.value
            )
        else:  # position
            if not isinstance(entry.value, int) or isinstance(entry.value, bool):
                raise ValueError(f"{where}: position value must be an integer")
            if not 1 <= entry.value <= SEAT_COUNT:
                raise ValueError(f"{where}: position {entry.value} must be 1..{SEAT_COUNT}")
            if any(p.position == entry.value for p in replay_picks):
                raise ValueError(f"{where}: position {entry.value} already taken")
            replay_picks[expected_seat] = replace(
                seat_picks, position=entry.value
            )
        if all(seat_picks.is_complete for seat_picks in replay_picks):
            replay_phase = "done"
    if replay_phase != phase:
        raise ValueError(
            f"phase {phase!r} disagrees with history: replaying the history "
            f"reaches {replay_phase!r}"
        )
    if tuple(replay_banned) != banned:
        raise ValueError(
            "banned disagrees with history: the bans must follow the draft order "
            "exactly as recorded in history"
        )
    if tuple(replay_picks) != picks:
        raise ValueError(
            "picks disagree with history: the picks must follow the snake order "
            "exactly as recorded in history"
        )


def _slices_from_dict(raw: Any) -> tuple[tuple[str, ...], ...]:
    if not isinstance(raw, list):
        raise ValueError("slices must be a list of tile lists")
    result: list[tuple[str, ...]] = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, list) or not all(isinstance(tile, str) for tile in entry):
            raise ValueError(f"slices[{index}] must be a list of tile ids")
        result.append(tuple(entry))
    return tuple(result)


def _factions_from_dict(raw: Any) -> tuple[str, ...]:
    if not isinstance(raw, list) or not all(isinstance(fid, str) for fid in raw):
        raise ValueError("factions must be a list of faction ids")
    return tuple(raw)


def _order_from_dict(raw: Any) -> tuple[int, ...]:
    if not isinstance(raw, list):
        raise ValueError("order must be a list of seat indices")
    return tuple(raw)


def _banned_from_dict(raw: Any) -> tuple[tuple[int, str], ...]:
    if isinstance(raw, Mapping):
        items: list[Any] = list(raw.items())
    elif isinstance(raw, list):
        items = raw
    else:
        raise ValueError("banned must be an object mapping seat -> faction")
    pairs: list[tuple[int, str]] = []
    for item in items:
        if isinstance(item, (tuple, list)) and len(item) == 2:
            seat_raw, faction_id = item[0], item[1]
        elif isinstance(raw, Mapping):
            # Mapping.items() already yielded (seat, faction) pairs above.
            seat_raw, faction_id = item
        else:
            raise ValueError("banned entries must be (seat, faction) pairs")
        if isinstance(seat_raw, str):
            try:
                seat: Any = int(seat_raw)
            except ValueError:
                raise ValueError(f"banned seat key {seat_raw!r} is not a seat index") from None
            if str(seat) != seat_raw:
                raise ValueError(f"banned seat key {seat_raw!r} is not a seat index")
        else:
            seat = seat_raw
        pairs.append((seat, faction_id))
    return tuple(pairs)


def _picks_from_dict(raw: Any) -> tuple[SeatPicks, ...]:
    if not isinstance(raw, list):
        raise ValueError("picks must be a list with one entry per seat")
    return tuple(SeatPicks.from_dict(entry) for entry in raw)


def _history_from_dict(raw: Any) -> tuple[DraftAction, ...]:
    if not isinstance(raw, list):
        raise ValueError("history must be a list of action objects")
    return tuple(DraftAction.from_dict(entry) for entry in raw)


def create_draft(
    slices: Sequence[Sequence[str]],
    factions: Sequence[str],
    bans_enabled: bool,
    seat_count: int = SEAT_COUNT,
) -> MiltyDraft:
    """A fresh ``waiting`` draft over accepted ``slices`` and the faction pool.

    Raises:
        ValueError: ``seat_count`` other than 6 (Milty is 6 players only), or
            the slices/factions do not fit a draft (see ``MiltyDraft``).
    """
    checked = _checked_int("seat_count", seat_count)
    if checked != SEAT_COUNT:
        raise ValueError(
            f"A Milty draft has exactly {SEAT_COUNT} seats, got {checked}."
        )
    # Validate through the normalisers first (they raise ValueError, not
    # TypeError) so a None / non-sequence argument gets a clear message
    # instead of blowing up while iterating it here.
    normalised_slices = _normalised_slices(slices)
    normalised_factions = _normalised_factions(factions, bans_enabled)
    return MiltyDraft(
        slices=normalised_slices,
        factions=normalised_factions,
        bans_enabled=bans_enabled,
    )


new_draft = create_draft
"""Alias for :func:`create_draft`."""


# --- Turn flow -----------------------------------------------------------------


def start(draft: MiltyDraft, rng: random.Random) -> MiltyDraft:
    """Draw the draft order (random permutation of seats 0-5) and open the draft.

    Only from ``waiting``. The phase becomes ``banning`` with bans on, else
    ``picking``.
    """
    if draft.phase != "waiting":
        raise ValueError(f"A draft can only be started from waiting, not {draft.phase!r}")
    order = list(range(SEAT_COUNT))
    rng.shuffle(order)
    return replace(
        draft,
        phase="banning" if draft.bans_enabled else "picking",
        order=tuple(order),
        history=draft.history + (DraftAction(action="start"),),
    )


def _snake_order(draft: MiltyDraft) -> tuple[int, ...]:
    return draft.order + tuple(reversed(draft.order)) + draft.order


def _pick_count(draft: MiltyDraft) -> int:
    return sum(
        (seat_picks.slice_index is not None)
        + (seat_picks.faction_id is not None)
        + (seat_picks.position is not None)
        for seat_picks in draft.picks
    )


def current_turn(draft: MiltyDraft) -> tuple[int, str] | None:
    """``(seat, "ban" | "pick")`` whose turn it is, or ``None`` when not acting."""
    if draft.phase == "banning":
        index = len(draft.banned)
        if index >= len(draft.order):
            return None
        return (draft.order[index], "ban")
    if draft.phase == "picking":
        count = _pick_count(draft)
        snake = _snake_order(draft)
        if count >= len(snake):
            return None
        return (snake[count], "pick")
    return None


def remaining_factions(draft: MiltyDraft) -> tuple[str, ...]:
    """The faction pool minus the banned factions, in pool order."""
    banned = {faction_id for _, faction_id in draft.banned}
    return tuple(fid for fid in draft.factions if fid not in banned)


@dataclass(frozen=True)
class LegalActions:
    """Options for one seat right now; empty tuples when a kind is unavailable.

    ``ban`` holds faction ids during the ban round; ``slice``/``faction``/
    ``position`` hold slice indices, remaining faction ids and positions 1..6
    during picking. Kinds the seat already holds are empty.
    """

    ban: tuple[str, ...] = ()
    slice: tuple[int, ...] = field(default_factory=tuple)
    faction: tuple[str, ...] = ()
    position: tuple[int, ...] = ()

    def is_empty(self) -> bool:
        return not (self.ban or self.slice or self.faction or self.position)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ban": list(self.ban),
            "slice": list(self.slice),
            "faction": list(self.faction),
            "position": list(self.position),
        }


def legal_actions(draft: MiltyDraft, seat: int) -> LegalActions:
    """Legal options for ``seat`` (empty unless it is that seat's turn)."""
    checked = _checked_seat(seat)
    turn = current_turn(draft)
    if turn is None or turn[0] != checked:
        return LegalActions()
    if turn[1] == "ban":
        banned = {faction_id for _, faction_id in draft.banned}
        return LegalActions(
            ban=tuple(fid for fid in draft.factions if fid not in banned)
        )
    seat_picks = draft.picks[checked]
    taken_slices = {
        picks.slice_index for picks in draft.picks if picks.slice_index is not None
    }
    taken_factions = {
        picks.faction_id for picks in draft.picks if picks.faction_id is not None
    }
    taken_positions = {
        picks.position for picks in draft.picks if picks.position is not None
    }
    return LegalActions(
        slice=()
        if seat_picks.slice_index is not None
        else tuple(
            index for index in range(len(draft.slices)) if index not in taken_slices
        ),
        faction=()
        if seat_picks.faction_id is not None
        else tuple(
            fid for fid in remaining_factions(draft) if fid not in taken_factions
        ),
        position=()
        if seat_picks.position is not None
        else tuple(
            position
            for position in range(1, SEAT_COUNT + 1)
            if position not in taken_positions
        ),
    )


def ban(draft: MiltyDraft, seat: int, faction_id: str) -> MiltyDraft:
    """Ban one pooled faction for ``seat`` (its turn in the ban round only)."""
    checked_seat = _checked_seat(seat)
    faction = _checked_str("faction", faction_id)
    if draft.phase != "banning":
        raise ValueError(f"Bans happen in the banning phase, not {draft.phase!r}")
    turn = current_turn(draft)
    if turn is None or turn[0] != checked_seat:
        raise ValueError(f"It is not seat {checked_seat}'s turn to ban")
    if faction not in draft.factions:
        raise ValueError(f"Faction {faction!r} is not in the draft pool")
    if faction in {fid for _, fid in draft.banned}:
        raise ValueError(f"Faction {faction!r} has already been banned")
    banned = draft.banned + ((checked_seat, faction),)
    return replace(
        draft,
        phase="picking" if len(banned) == _BAN_COUNT else "banning",
        banned=banned,
        history=draft.history
        + (DraftAction(action="ban", seat=checked_seat, value=faction),),
    )


def pick(
    draft: MiltyDraft, seat: int, kind: str, value: str | int
) -> MiltyDraft:
    """Take one slice / faction / position for ``seat`` on its snake turn.

    The caller decides who may act for the seat (the seat's player, or the
    host for any seat) - core only checks that it is that seat's turn and the
    pick is legal.
    """
    checked_seat = _checked_seat(seat)
    if kind not in _PICK_KINDS:
        raise ValueError(f"kind must be one of {_PICK_KINDS}, got {kind!r}")
    if draft.phase != "picking":
        raise ValueError(f"Picks happen in the picking phase, not {draft.phase!r}")
    turn = current_turn(draft)
    if turn is None or turn[0] != checked_seat:
        raise ValueError(f"It is not seat {checked_seat}'s turn to pick")
    seat_picks = draft.picks[checked_seat]
    if seat_picks.has(kind):
        raise ValueError(f"Seat {checked_seat} already has a {kind}")
    if kind == "slice":
        index = _checked_int("slice", value)
        if not 0 <= index < len(draft.slices):
            raise ValueError(f"Slice {index} does not exist")
        if any(p.slice_index == index for p in draft.picks):
            raise ValueError(f"Slice {index} has already been taken")
        updated = replace(seat_picks, slice_index=index)
    elif kind == "faction":
        faction_id = _checked_str("faction", value)
        if faction_id not in draft.factions:
            raise ValueError(f"Faction {faction_id!r} is not in the draft pool")
        if faction_id in {fid for _, fid in draft.banned}:
            raise ValueError(f"Faction {faction_id!r} has been banned")
        if any(p.faction_id == faction_id for p in draft.picks):
            raise ValueError(f"Faction {faction_id!r} has already been taken")
        updated = replace(seat_picks, faction_id=faction_id)
    else:  # position
        position = _checked_int("position", value)
        if not 1 <= position <= SEAT_COUNT:
            raise ValueError(f"position must be 1..{SEAT_COUNT}, got {position}")
        if any(p.position == position for p in draft.picks):
            raise ValueError(f"Position {position} has already been taken")
        updated = replace(seat_picks, position=position)
    picks = (
        draft.picks[:checked_seat] + (updated,) + draft.picks[checked_seat + 1 :]
    )
    done = all(seat_picks.is_complete for seat_picks in picks)
    return replace(
        draft,
        phase="done" if done else "picking",
        picks=picks,
        history=draft.history
        + (DraftAction(action=kind, seat=checked_seat, value=value),),
    )


def bot_action(draft: MiltyDraft, seat: int, rng: random.Random) -> MiltyDraft:
    """One random legal ban or pick for a bot seat, chosen with ``rng``."""
    checked_seat = _checked_seat(seat)
    turn = current_turn(draft)
    if turn is None:
        raise ValueError(f"No bot action is due while the draft is {draft.phase!r}")
    if turn[0] != checked_seat:
        raise ValueError(f"It is not seat {checked_seat}'s turn")
    legal = legal_actions(draft, checked_seat)
    if turn[1] == "ban":
        if not legal.ban:
            raise ValueError(f"Seat {checked_seat} has no faction left to ban")
        return ban(draft, checked_seat, rng.choice(legal.ban))
    options: list[tuple[str, str | int]] = []
    options.extend(("slice", index) for index in legal.slice)
    options.extend(("faction", faction_id) for faction_id in legal.faction)
    options.extend(("position", position) for position in legal.position)
    if not options:
        raise ValueError(f"Seat {checked_seat} has no legal pick")
    kind, value = rng.choice(options)
    return pick(draft, checked_seat, kind, value)


# --- Result and map -------------------------------------------------------------


@dataclass(frozen=True)
class SeatResult:
    """One finished seat: its faction, home slot, slice and draft position."""

    seat: int
    faction_id: str
    home_position: str
    slice_index: int
    position: int


def result(draft: MiltyDraft) -> list[SeatResult]:
    """Per-seat results in seat order. Only for a ``done`` draft."""
    if draft.phase != "done":
        raise ValueError(f"The draft result exists only when done, not {draft.phase!r}")
    results: list[SeatResult] = []
    for seat, seat_picks in enumerate(draft.picks):
        # A done draft was validated complete in MiltyDraft.__post_init__.
        assert seat_picks.slice_index is not None
        assert seat_picks.faction_id is not None
        assert seat_picks.position is not None
        results.append(
            SeatResult(
                seat=seat,
                faction_id=seat_picks.faction_id,
                home_position=HOME_POSITIONS[seat_picks.position - 1],
                slice_index=seat_picks.slice_index,
                position=seat_picks.position,
            )
        )
    return results


def speaker_seat(draft: MiltyDraft) -> int:
    """The seat holding position 1. Only for a ``done`` draft."""
    for seat_result in result(draft):
        if seat_result.position == 1:
            return seat_result.seat
    raise ValueError("No seat holds position 1")  # pragma: no cover - validated state


def assemble_map_string(
    draft: MiltyDraft,
    slices: Sequence[Sequence[str]] | None = None,
) -> str:
    """The 36-token map string: home slots ``"0"``, each picked slice laid out.

    A seat contributes its slice tiles on ``slice_positions(home)`` once it
    holds both a position and a slice, so this also serves the live preview
    mid-draft: positions nothing was picked for stay ``"0"``. ``slices``
    defaults to the draft's own slices; passing the same list is accepted.
    """
    effective: Sequence[Sequence[str]] = draft.slices if slices is None else slices
    tokens: dict[str, str] = {
        position: "0" for position in ordered_positions()[:_MAP_TOKEN_COUNT]
    }
    for home in HOME_POSITIONS:
        tokens[home] = "0"
    for seat_picks in draft.picks:
        if seat_picks.position is None or seat_picks.slice_index is None:
            continue
        if not 0 <= seat_picks.slice_index < len(effective):
            raise ValueError(f"Slice {seat_picks.slice_index} does not exist")
        tiles = effective[seat_picks.slice_index]
        if len(tiles) != SLICE_SIZE:
            raise ValueError(
                f"Slice {seat_picks.slice_index} has {len(tiles)} tiles, "
                f"expected {SLICE_SIZE}"
            )
        home = HOME_POSITIONS[seat_picks.position - 1]
        for board_position, tile in zip(slice_positions(home), tiles, strict=True):
            if tokens[board_position] != "0":
                raise ValueError(
                    f"Two slices overlap at {board_position} on the assembled map"
                )
            tokens[board_position] = _checked_str("tile", tile)
    return " ".join(
        tokens[position] for position in ordered_positions()[:_MAP_TOKEN_COUNT]
    )
