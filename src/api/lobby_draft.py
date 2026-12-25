"""Wspólny szkic kreatora nowej gry — lobby na żywo (RULES.md 44.5a).

Szkic to stan kreatora współdzielony przez hosta i gości::

    {"slots": [...], "owners": [...], "mapString": str, "step": int,
     "pax": bool, "paxShardCopies": int, "version": int,
     "factionPool": list[str] | None, "drawTwo": bool,
     "factionOffers": {seat: [faction_id, ...]},
     "vpsToWin": 10 | 12 | 14, "speakerIndex": int | None, "undoPolicy": str,
     "clockPreset": str, "lobbyType": "random" | "milty",
     "factionMode": "choose" | "random",
     "miltySettings": {"sliceCount": int, "factionCount": int, "bans": bool,
                       "sliceSettings": {...camelCase SliceSettings keys...}},
     "chessClock": {"total_minutes": int, "increment_seconds": int} | None}

- ``slots`` — pola jak ``SetupSlot`` we froncie (nazwa, człowiek/bot, frakcja, technologie,
  kolor, miejsce…). Serwer zna tylko klucze potrzebne do pilnowania reguł lobby.
- ``owners`` — kto steruje slotem: ``"host"``, ``member_id`` gościa albo ``None`` (bot /
  wolne miejsce dla dołączającego).

Host zmienia wszystko; gość — tylko pola SWOJEGO slotu (``GUEST_FIELDS``). Frakcja, kolor
i miejsce przy stole nie mogą się powtórzyć. Czyste funkcje na kopiach — rejestr (``seats``)
zapisuje wynik dopiero, gdy wszystko jest poprawne.
"""

from __future__ import annotations

import copy
from typing import Any

from src.core import milty_draft as core_milty
from src.core import variants
from src.core.milty_slices import SliceSettings

RANDOM_FACTION = "__random__"  # jak ``RANDOM_FACTION`` w kreatorze frontu
SERVER_DEAL_KEY = "__serverDeal"
"""Internal marker on the deal endpoint's patch (``True``): the only patch allowed
to carry ``factionOffers``. Never sent by clients — the router rejects the key."""
SERVER_MILTY_KEY = "__serverMilty"
"""Internal marker on the Milty endpoints' patch (``True``): the only patch allowed
to carry ``milty`` (T-0534). Never sent by clients — the router rejects the key
and a client PUT/PATCH cannot set or change the accepted Milty draft."""
GUEST_FIELDS = frozenset({"factionId", "color", "seat", "name"})
"""Pola slotu, które gość może zmieniać (tylko w swoim slocie)."""

# Host-only lobby house settings (T-0467/T-0468/T-0473): validated here, carried in the
# draft so every guest sees the host's choices live. Ranges mirror
# ``api/schemas/setup.py`` (``NewGameRequest`` / ``ChessClockConfig``).
VP_OPTIONS = (10, 12, 14)
UNDO_POLICIES = frozenset({"everyone", "host", "off"})
CLOCK_PRESETS = frozenset({"off", "blitz", "standard", "relaxed", "custom"})
DEFAULT_VPS_TO_WIN = 10
DEFAULT_UNDO_POLICY = "everyone"
DEFAULT_CLOCK_PRESET = "off"

# Lobby types and the Random lobby's faction mode (R44.5c, T-0533). Milty's own
# options arrive in later tickets; here the type is only recorded (and fixed).
LOBBY_TYPES = frozenset({"random", "milty"})
FACTION_MODES = frozenset({"choose", "random"})
DEFAULT_LOBBY_TYPE = "random"
DEFAULT_FACTION_MODE = "choose"

# Stored Milty creator settings (R44.5c/44.5d, T-0534 attempt 2): written by the
# host's PUT when the lobby is created in the creator and fixed from then on.
# The Milty endpoints read ONLY this stored copy, never body-supplied settings.
DEFAULT_MILTY_SLICE_COUNT = 7
DEFAULT_MILTY_FACTION_COUNT = 9
MILTY_SETTINGS_KEYS = frozenset({"sliceCount", "factionCount", "bans", "sliceSettings"})

FIXED_AFTER_OPEN = frozenset(
    {
        "lobbyType",
        "factionMode",
        "pax",
        "paxShardCopies",
        "factionPool",
        "drawTwo",
        "miltySettings",
    }
)
"""Draft fields frozen once the lobby opened (R44.5c): a PUT/PATCH that changes one
(or the player count) once a draft exists is refused; ``/lobby/open {reset}`` starts
clean. Re-sending the same value is not a change and stays legal (idempotent retry)."""


def fixed_message(field: str) -> str:
    """The refusal for a fixed-field change (api -> 422)."""
    if field == "playerCount":
        return "The player count is fixed when the lobby opened."
    return f"The {field} is fixed when the lobby opened."

MAX_MAP_STRING_LENGTH = 1000
"""Cap on the draft ``mapString`` (T-0512): a real board is a few hundred
characters; anything longer is a malformed or hostile payload, not a map."""

Draft = dict[str, Any]


def shard_copies(raw: object) -> int:
    """Shard of the Throne copies from the manifest range (``None`` = its default).

    Raises: ``ValueError`` for a wrong type or a value outside ``pax.json``.
    """
    if raw is None:
        value: int | None = None
    elif isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError("PAX Shard of the Throne copies must be a number.")
    else:
        value = raw
    try:
        return variants.validate_shard_copies(value)
    except variants.VariantConfigError as exc:
        raise ValueError(str(exc)) from exc


class DraftPermissionError(PermissionError):
    """Gość próbuje zmienić coś poza swoim slotem (``api/`` → 403)."""


def clean_pool(raw: object) -> list[str] | None:
    """Host's random faction pool: ``None`` = all playable, else distinct ids.

    Raises: ``ValueError`` for a wrong shape or an empty list (``null`` means all).
    """
    if raw is None:
        return None
    if (
        not isinstance(raw, list)
        or not raw
        or not all(isinstance(item, str) and item.strip() for item in raw)
    ):
        raise ValueError(
            "The faction pool must be a non-empty list of faction ids (null = all playable)."
        )
    return list(dict.fromkeys(str(item) for item in raw))


def clean_bool(raw: object, field: str) -> bool:
    """A draft boolean field (missing = ``False``). Raises: ``ValueError``."""
    if raw is None:
        return False
    if not isinstance(raw, bool):
        raise ValueError(f"The draft field {field!r} must be true or false.")
    return raw


def clean_lobby_type(raw: object) -> str:
    """Lobby type (R44.5c, T-0533): ``"random"`` (default) or ``"milty"``."""
    if raw is None:
        return DEFAULT_LOBBY_TYPE
    if not isinstance(raw, str) or raw not in LOBBY_TYPES:
        raise ValueError("The lobby type must be 'random' or 'milty'.")
    return raw


def clean_faction_mode(raw: object) -> str:
    """Random-lobby faction mode (R44.5c): players choose (default) or all random."""
    if raw is None:
        return DEFAULT_FACTION_MODE
    if not isinstance(raw, str) or raw not in FACTION_MODES:
        raise ValueError("The faction mode must be 'choose' or 'random'.")
    return raw


def clean_milty_settings(raw: object) -> dict[str, Any]:
    """The stored Milty creator settings, normalised to the full shape.

    ``{"sliceCount", "factionCount", "bans", "sliceSettings"}`` with the
    R44.5d defaults for anything missing (older drafts carry no key at all,
    so reads of them get the defaults). ``sliceSettings`` is normalised
    through ``SliceSettings`` (unknown keys and bad ranges are refused).
    Raises ``ValueError``.
    """
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError("The Milty settings must be an object.")
    unknown = sorted(set(raw) - MILTY_SETTINGS_KEYS)
    if unknown:
        raise ValueError(f"Unknown Milty setting(s): {', '.join(unknown)}")
    slice_count = _clean_int(raw.get("sliceCount", DEFAULT_MILTY_SLICE_COUNT), "miltySliceCount")
    if slice_count < 6:
        raise ValueError("The Milty slice count must be at least 6.")
    faction_count = _clean_int(
        raw.get("factionCount", DEFAULT_MILTY_FACTION_COUNT), "miltyFactionCount"
    )
    if faction_count < 6:
        raise ValueError("The Milty faction count must be at least 6.")
    bans = clean_bool(raw.get("bans", False), "miltyBans")
    settings_raw = raw.get("sliceSettings")
    if settings_raw is not None and not isinstance(settings_raw, dict):
        raise ValueError("The Milty sliceSettings must be an object.")
    return {
        "sliceCount": slice_count,
        "factionCount": faction_count,
        "bans": bans,
        "sliceSettings": SliceSettings.from_dict(settings_raw or {}).to_dict(),
    }


def _clean_fixed(field: str, raw: object) -> object:
    """The cleaned value of a ``FIXED_AFTER_OPEN`` field (missing = its default)."""
    if field == "lobbyType":
        return clean_lobby_type(raw)
    if field == "factionMode":
        return clean_faction_mode(raw)
    if field == "pax":
        return bool(raw)
    if field == "paxShardCopies":
        return shard_copies(raw)
    if field == "factionPool":
        return clean_pool(raw)
    if field == "drawTwo":
        return clean_bool(raw, "drawTwo")
    if field == "miltySettings":
        return clean_milty_settings(raw)
    raise KeyError(field)  # pragma: no cover - field comes from FIXED_AFTER_OPEN


def _fixed_current(draft: Draft, field: str) -> object:
    """A fixed field's current value in ``draft`` (older drafts lack the new keys)."""
    return _clean_fixed(field, draft.get(field))


def _check_fixed_unchanged(previous: Draft, candidate: Draft) -> None:
    """Refuse a PUT that changes a fixed field (or the count) of a live draft.

    ``previous`` is the stored draft; ``candidate`` was just cleaned by
    ``new_draft``. Same values (a retried identical PUT) pass. Raises ``ValueError``.
    """
    for field in sorted(FIXED_AFTER_OPEN):
        if candidate.get(field) != _fixed_current(previous, field):
            raise ValueError(fixed_message(field))
    previous_slots = previous.get("slots") or []
    if len(candidate["slots"]) != len(previous_slots):
        raise ValueError(fixed_message("playerCount"))
    if isinstance(previous.get("milty"), dict):
        # T-0534: once a Milty draft is accepted it decides every slot's faction
        # and home position; a client PUT re-sending the same values is fine.
        for index, slot in enumerate(candidate["slots"]):
            before_slot = previous_slots[index] if index < len(previous_slots) else {}
            for field in ("factionId", "seat"):
                if slot.get(field) != before_slot.get(field):
                    raise ValueError(
                        f"The {field} of a seat is fixed by the Milty draft."
                    )
    if _fixed_current(previous, "lobbyType") == "milty":
        # Map and first speaker are editable after opening for Random ONLY
        # (R44.5c); a Milty draft carries the neutral defaults and keeps them.
        if candidate.get("mapString") != clean_map_string(previous.get("mapString")):
            raise ValueError("The mapString is fixed for a Milty lobby.")
        if candidate.get("speakerIndex") != clean_speaker_index(
            previous.get("speakerIndex"), len(previous_slots) or 1
        ):
            raise ValueError("The speakerIndex is fixed for a Milty lobby.")


def clean_offers(raw: object, slot_count: int) -> dict[str, list[str]]:
    """Server-dealt offers ``{seat index: [faction ids]}``. Raises: ``ValueError``."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("The faction offers are invalid.")
    offers: dict[str, list[str]] = {}
    for key, value in raw.items():
        try:
            index = int(key)
        except (TypeError, ValueError) as exc:
            raise ValueError("The faction offers are invalid.") from exc
        if not 0 <= index < slot_count or not isinstance(value, list):
            raise ValueError("The faction offers are invalid.")
        if not all(isinstance(item, str) for item in value):
            raise ValueError("The faction offers are invalid.")
        offers[str(index)] = list(value)
    return offers


def _clean_int(raw: object, field: str) -> int:
    """An int draft field (bools are not ints here). Raises: ``ValueError``."""
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError(f"The draft field {field!r} must be a number.")
    return raw


def clean_vps_to_win(raw: object) -> int:
    """VP target of the game (10 official, 12/14 house options, T-0467)."""
    if raw is None:
        return DEFAULT_VPS_TO_WIN
    value = _clean_int(raw, "vpsToWin")
    if value not in VP_OPTIONS:
        raise ValueError("The victory-point target must be 10, 12 or 14.")
    return value


def clean_map_string(raw: object) -> str:
    """The draft ``mapString``: text, bounded (T-0512). Raises: ``ValueError``."""
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise ValueError("The map string must be text.")
    if len(raw) > MAX_MAP_STRING_LENGTH:
        raise ValueError(
            f"The map string is too long (max {MAX_MAP_STRING_LENGTH} characters)."
        )
    return raw


def clean_speaker_index(
    raw: object, slot_count: int, *, clamp_high: bool = False
) -> int | None:
    """First speaker: index into the seating order (T-0512), or ``None`` = random (T-0467).

    ``clamp_high`` (a fresh full draft, T-0512): a fixed speaker past the last
    seat is clamped to the last seat instead of blocking the PUT when the host
    shrinks the player count with a stale ``speakerIndex`` still attached.
    """
    if raw is None:
        return None
    value = _clean_int(raw, "speakerIndex")
    if clamp_high and slot_count > 0 and value >= slot_count:
        return slot_count - 1
    if not 0 <= value < slot_count:
        raise ValueError(
            f"speaker_index {value} is out of range for {slot_count} players."
        )
    return value


def clean_undo_policy(raw: object) -> str:
    """Who may undo in the game: everyone / host / off (T-0468)."""
    if raw is None:
        return DEFAULT_UNDO_POLICY
    if not isinstance(raw, str) or raw not in UNDO_POLICIES:
        raise ValueError("The undo policy must be 'everyone', 'host' or 'off'.")
    return raw


def clean_clock_preset(raw: object) -> str:
    """Time-limit preset id (R58 lobby presets, T-0473); the values ride ``chessClock``."""
    if raw is None:
        return DEFAULT_CLOCK_PRESET
    if not isinstance(raw, str) or raw not in CLOCK_PRESETS:
        raise ValueError(
            "The clock preset must be 'off', 'blitz', 'standard', 'relaxed' or 'custom'."
        )
    return raw


def clean_chess_clock(raw: object) -> dict[str, int] | None:
    """Resolved clock ``{total_minutes, increment_seconds}`` or ``None`` (Off), R58.1 ranges."""
    if raw is None:
        return None
    if not isinstance(raw, dict) or set(raw) - {"total_minutes", "increment_seconds"}:
        raise ValueError("The chess clock must have total_minutes and increment_seconds.")
    total = raw.get("total_minutes")
    if total is None:
        raise ValueError("The chess clock must have total_minutes and increment_seconds.")
    minutes = _clean_int(total, "chessClock.total_minutes")
    seconds_raw = raw.get("increment_seconds", 0)
    seconds = _clean_int(seconds_raw, "chessClock.increment_seconds")
    if not 1 <= minutes <= 1440:
        raise ValueError("The chess clock total minutes must be between 1 and 1440.")
    if not 0 <= seconds <= 3600:
        raise ValueError("The chess clock increment must be between 0 and 3600 seconds.")
    return {"total_minutes": minutes, "increment_seconds": seconds}


def new_draft(raw: Draft, previous_version: int, previous: Draft | None = None) -> Draft:
    """Pełny szkic od hosta (start lobby / zmiana liczby graczy). Raises: ``ValueError``.

    ``previous`` is the stored draft when one exists (the seats registry passes it):
    a PUT that changes a ``FIXED_AFTER_OPEN`` field or the player count is then
    refused (R44.5c). ``None`` (a fresh lobby) imposes no freeze.
    """
    slots = raw.get("slots")
    if not isinstance(slots, list) or not slots or not all(isinstance(s, dict) for s in slots):
        raise ValueError("The draft has no player slots.")
    owners = raw.get("owners")
    owner_list = list(owners) if isinstance(owners, list) else []
    owner_list = (owner_list + [None] * len(slots))[: len(slots)]
    draft: Draft = {
        "slots": copy.deepcopy(slots),
        "owners": owner_list,
        "mapString": clean_map_string(raw.get("mapString")),
        "step": int(raw.get("step") or 0),
        "pax": bool(raw.get("pax")),
        # The PAX choice is the host's and every guest sees it (T-0084); guests may not patch it.
        "paxShardCopies": shard_copies(raw.get("paxShardCopies")),
        # Host's random-pool limit and "draw two" toggle (R28 house options,
        # T-0469). Offers are written only by the server deal, never by a PUT.
        "factionPool": clean_pool(raw.get("factionPool")),
        "drawTwo": clean_bool(raw.get("drawTwo"), "drawTwo"),
        "factionOffers": {},
        # Host-only lobby house settings (T-0473), validated like the other host keys.
        "vpsToWin": clean_vps_to_win(raw.get("vpsToWin")),
        "speakerIndex": clean_speaker_index(
            raw.get("speakerIndex"), len(slots), clamp_high=True
        ),
        "undoPolicy": clean_undo_policy(raw.get("undoPolicy")),
        "clockPreset": clean_clock_preset(raw.get("clockPreset")),
        "chessClock": clean_chess_clock(raw.get("chessClock")),
        # Lobby type + Random faction mode (R44.5c, T-0533); absent = defaults, so
        # older clients/drafts round-trip unchanged.
        "lobbyType": clean_lobby_type(raw.get("lobbyType")),
        "factionMode": clean_faction_mode(raw.get("factionMode")),
        # Milty creator settings (T-0534 attempt 2): the creator writes them
        # with this PUT; absent = defaults. Fixed after open like the other
        # FIXED_AFTER_OPEN fields, and the only copy the Milty endpoints read.
        "miltySettings": clean_milty_settings(raw.get("miltySettings")),
        "version": previous_version + 1,
    }
    if previous is not None and isinstance(previous.get("milty"), dict):
        # The accepted Milty draft is server-only state (T-0534): a client PUT
        # can neither set it (fresh lobby: ``raw`` is ignored) nor change it.
        draft["milty"] = copy.deepcopy(previous["milty"])
    if draft["lobbyType"] == "milty":
        # Milty has no faction mode, map choice or first speaker of its own here
        # (R44.5c; the draft decides map/speaker later): normalize to the neutral
        # defaults instead of forcing random factions or honouring Random-only keys.
        draft["factionMode"] = DEFAULT_FACTION_MODE
        draft["mapString"] = ""
        draft["speakerIndex"] = None
    if draft["factionMode"] == "random" and draft["drawTwo"]:
        # Random factions are dealt at start; there is nothing to deal two of.
        raise ValueError("Draw two cannot be combined with random factions.")
    if previous is not None:
        _check_fixed_unchanged(previous, draft)
    if draft["lobbyType"] == "random" and draft["factionMode"] == "random":
        # Random faction mode (R44.5c): every seat is dealt at random at start;
        # no seat carries a concrete pick. An old stored ``startingTech`` key is
        # left untouched (tolerated, ignored by the lobby; T-0595).
        for slot in draft["slots"]:
            slot["factionId"] = RANDOM_FACTION
    check_unique(draft)
    return draft


def slot_of(draft: Draft, who: str | None) -> int | None:
    """Indeks slotu sterowanego przez ``who`` (``"host"`` / ``member_id``)."""
    owners: list[str | None] = draft["owners"]
    return owners.index(who) if who is not None and who in owners else None


def project_offers(draft: Draft, who: str | None) -> Draft:
    """A copy of ``draft`` whose ``factionOffers`` carry only ``who``'s own seat.

    Draw-two offers are secret per seat until the game starts (T-0511): the
    host is a player like any other here, and spectators / unseated callers
    (``who`` owns no slot) get no offers at all. The stored draft is untouched.

    The view additionally publishes ``factionPicked`` — per dealt seat, whether
    that seat has picked one of its offers (a bare boolean, no faction ids):
    the room needs it to name unpicked seats now that other seats' offers are
    hidden, and the picked faction itself is public draft state (R28).
    """
    view = copy.deepcopy(draft)
    offers: dict[str, list[str]] = view.get("factionOffers") or {}
    slots: list[Draft] = view.get("slots") or []
    picked: dict[str, bool] = {}
    for key, offer in offers.items():
        try:
            index = int(key)
        except (TypeError, ValueError):
            continue
        if 0 <= index < len(slots):
            picked[str(index)] = slots[index].get("factionId") in offer
    view["factionPicked"] = picked
    mine = slot_of(view, who)
    view["factionOffers"] = (
        {str(mine): list(offers[str(mine)])}
        if mine is not None and str(mine) in offers
        else {}
    )
    project_milty_into(view)
    return view


def milty_preparing(draft: Draft | None) -> bool:
    """A Milty lobby that exists but is not accepted yet (T-0599 attempt 2).

    The creator opens the lobby unlisted and PUTs the Milty draft BEFORE the
    first generate (so a leftover earlier lobby cannot refuse it), but R44
    44.5c opens the lobby to guests only after accept: while the draft is
    Milty with no accepted ``milty`` key, joins are refused and the lobby is
    left out of listings/discovery ads.
    """
    return (
        draft is not None
        and draft.get("lobbyType") == "milty"
        and not isinstance(draft.get("milty"), dict)
    )


def milty_draft_of(draft: Draft | None) -> core_milty.MiltyDraft | None:
    """The accepted Milty draft stored in ``draft`` (server shape), or ``None``.

    The stored shape is ``{"draft": MiltyDraft dict, "config": {...},
    "sliceValues": [...]}`` (T-0534); ``config``/``sliceValues`` are optional
    here so a hand-restored older blob still parses its draft. Raises
    ``ValueError`` when a present ``milty`` is malformed.
    """
    if not draft or not isinstance(draft.get("milty"), dict):
        return None
    stored = draft["milty"]
    raw = stored.get("draft")
    if not isinstance(raw, dict):
        raise ValueError("The stored Milty draft is damaged.")
    return core_milty.MiltyDraft.from_dict(raw)


def milty_settings_of(draft: Draft | None) -> dict[str, Any]:
    """The draft's stored Milty creator settings (defaults for older drafts)."""
    return clean_milty_settings(draft.get("miltySettings") if draft else None)


def milty_config_of(draft: Draft | None) -> dict[str, Any]:
    """The accepted Milty config stored beside the draft (``{}`` when absent)."""
    if not draft or not isinstance(draft.get("milty"), dict):
        return {}
    config = draft["milty"].get("config")
    return copy.deepcopy(config) if isinstance(config, dict) else {}


def project_milty_into(view: Draft) -> None:
    """Replace the stored ``milty`` of a lobby-view copy with its public shape.

    The accepted draft is public to every lobby member (R44.5d): slices with
    values/features, the faction pool, bans, picks, order, current turn and
    phase, plus the assembled ``miltyMap`` preview string. Before acceptance
    there is no ``milty`` key at all, so the host's generate preview (a
    stateless response, never stored) cannot leak through any lobby view.
    Raises ``ValueError`` on a damaged stored draft.
    """
    stored = view.get("milty")
    if stored is None:
        return
    if not isinstance(stored, dict) or not isinstance(stored.get("draft"), dict):
        raise ValueError("The stored Milty draft is damaged.")
    draft = core_milty.MiltyDraft.from_dict(stored["draft"])
    slice_values = stored.get("sliceValues")
    if not isinstance(slice_values, list):
        slice_values = [{"tiles": list(tiles)} for tiles in draft.slices]
    turn = core_milty.current_turn(draft)
    legal = core_milty.legal_actions(draft, turn[0]).to_dict() if turn else None
    public: dict[str, Any] = {
        "version": draft.version,
        "phase": draft.phase,
        "slices": copy.deepcopy(slice_values),
        "factions": list(draft.factions),
        "bansEnabled": draft.bans_enabled,
        "banned": {str(seat): faction_id for seat, faction_id in draft.banned},
        "remainingFactions": list(core_milty.remaining_factions(draft)),
        "picks": [seat_picks.to_dict() for seat_picks in draft.picks],
        "order": list(draft.order),
        "currentTurn": ({"seat": turn[0], "action": turn[1]} if turn else None),
        "legalActions": legal,
        "history": [entry.to_dict() for entry in draft.history],
        "config": copy.deepcopy(stored.get("config") or {}),
        "mapString": core_milty.assemble_map_string(draft),
    }
    view["milty"] = public
    view["miltyMap"] = public["mapString"]


def check_draw_two_picks(draft: Draft, factions: list[str | None]) -> None:
    """Start guard (T-0511 attempt 2): with a draw-two deal live, every HUMAN
    seat's starting ``factions[index]`` must be one of its dealt offers.

    ``factions`` is the start request's per-seat faction ids (request order =
    draft slot order in the lobby flow). Raises ``ValueError`` (api → 422)
    naming the first seat that has not picked. No deal live → no-op.
    """
    if not draft.get("drawTwo"):
        return
    offers: dict[str, list[str]] = draft.get("factionOffers") or {}
    if not offers:
        return
    slots: list[Draft] = draft.get("slots") or []
    for index, slot in enumerate(slots):
        if slot.get("controlType", "HUMAN") == "BOT":
            continue  # bots take their first offer at deal time (server-side)
        offer = offers.get(str(index))
        if not offer:
            continue
        faction = factions[index] if index < len(factions) else None
        if faction in (None, "", RANDOM_FACTION) or faction not in offer:
            name = str(slot.get("name") or "").strip() or f"Player {index + 1}"
            raise ValueError(f"{name} has not picked a faction yet.")


def apply_patch(draft: Draft, who: str, is_host: bool, patch: Draft) -> Draft:
    """Zmiana szkicu (na kopii). Raises: ``ValueError`` (reguły), ``DraftPermissionError``."""
    result = copy.deepcopy(draft)
    if not is_host and set(patch) - {"slots"}:
        raise DraftPermissionError("Only the host changes the map, the steps and the player order.")
    if is_host and "mapString" in patch:
        map_value = clean_map_string(patch["mapString"])
        if _fixed_current(result, "lobbyType") == "milty" and map_value != clean_map_string(
            result.get("mapString")
        ):
            # Editable after opening for Random only (R44.5c, T-0533 attempt 2).
            raise ValueError("The mapString is fixed for a Milty lobby.")
        result["mapString"] = map_value
    if is_host and "step" in patch:
        result["step"] = int(patch["step"])
    # Fixed-after-open fields (R44.5c): a draft exists by construction here, so a
    # changed value is refused; re-sending the current value is a harmless no-op.
    if is_host and "lobbyType" in patch:
        value = clean_lobby_type(patch["lobbyType"])
        if value != _fixed_current(result, "lobbyType"):
            raise ValueError(fixed_message("lobbyType"))
        result["lobbyType"] = value
    if is_host and "factionMode" in patch:
        value = clean_faction_mode(patch["factionMode"])
        if value != _fixed_current(result, "factionMode"):
            raise ValueError(fixed_message("factionMode"))
        result["factionMode"] = value
    if is_host and "pax" in patch:
        pax_value = bool(patch["pax"])
        if pax_value != _fixed_current(result, "pax"):
            raise ValueError(fixed_message("pax"))
        result["pax"] = pax_value
    if is_host and "paxShardCopies" in patch:
        shard_value = shard_copies(patch["paxShardCopies"])
        if shard_value != _fixed_current(result, "paxShardCopies"):
            raise ValueError(fixed_message("paxShardCopies"))
        result["paxShardCopies"] = shard_value
    if is_host and "factionPool" in patch:
        pool = clean_pool(patch["factionPool"])
        if pool != _fixed_current(result, "factionPool"):
            raise ValueError(fixed_message("factionPool"))
        result["factionPool"] = pool
    if is_host and "drawTwo" in patch:
        draw_two_value = clean_bool(patch["drawTwo"], "drawTwo")
        if draw_two_value != _fixed_current(result, "drawTwo"):
            raise ValueError(fixed_message("drawTwo"))
        result["drawTwo"] = draw_two_value
    if is_host and "miltySettings" in patch:
        milty_value = clean_milty_settings(patch["miltySettings"])
        if milty_value != _fixed_current(result, "miltySettings"):
            raise ValueError(fixed_message("miltySettings"))
        result["miltySettings"] = milty_value
    if is_host and "vpsToWin" in patch:
        result["vpsToWin"] = clean_vps_to_win(patch["vpsToWin"])
    if "milty" in patch:
        # The accepted Milty draft is written ONLY by the Milty endpoints,
        # which mark their internal patch with ``SERVER_MILTY_KEY`` (T-0534);
        # the HTTP draft PATCH never carries the marker.
        if not (is_host and patch.get(SERVER_MILTY_KEY) is True):
            raise ValueError("The Milty draft is managed by the server and cannot be patched.")
        stored = patch["milty"]
        if not isinstance(stored, dict) or set(stored) - {"draft", "config", "sliceValues"}:
            raise ValueError("The stored Milty draft is damaged.")
        if not isinstance(stored.get("draft"), dict):
            raise ValueError("The stored Milty draft is damaged.")
        result["milty"] = copy.deepcopy(stored)
    if is_host and "speakerIndex" in patch:
        speaker_value = clean_speaker_index(patch["speakerIndex"], len(result["slots"]))
        if (
            _fixed_current(result, "lobbyType") == "milty" or isinstance(result.get("milty"), dict)
        ) and speaker_value != result.get("speakerIndex"):
            raise ValueError("The speakerIndex is fixed for a Milty lobby.")
        result["speakerIndex"] = speaker_value
    if is_host and "undoPolicy" in patch:
        result["undoPolicy"] = clean_undo_policy(patch["undoPolicy"])
    if is_host and "clockPreset" in patch:
        result["clockPreset"] = clean_clock_preset(patch["clockPreset"])
    if is_host and "chessClock" in patch:
        result["chessClock"] = clean_chess_clock(patch["chessClock"])
    if "factionOffers" in patch:
        # Offers are secret per seat and written ONLY by the server deal
        # endpoint, which marks its internal patch with ``SERVER_DEAL_KEY``.
        # The HTTP draft PATCH never carries the marker (the router rejects
        # ``factionOffers`` outright), so neither the host nor a guest can
        # rewrite another seat's offers through a draft patch.
        if not (is_host and patch.get(SERVER_DEAL_KEY) is True):
            raise ValueError("Faction offers are dealt by the server and cannot be patched.")
        result["factionOffers"] = clean_offers(patch["factionOffers"], len(result["slots"]))
    if is_host and "swap" in patch:
        if isinstance(result.get("milty"), dict):
            raise ValueError("The seats are fixed by the Milty draft and cannot be swapped.")
        _swap_players(result, patch["swap"])
    changes = patch.get("slots") or {}
    if not isinstance(changes, dict):
        raise ValueError("Invalid slot changes.")
    mine = slot_of(result, who)
    slots: list[Draft] = result["slots"]
    owners: list[str | None] = result["owners"]
    for key, fields in changes.items():
        index = int(key)
        if not 0 <= index < len(slots) or not isinstance(fields, dict):
            raise ValueError(f"Invalid slot {key}.")
        if not is_host:
            if index != mine:
                raise DraftPermissionError("You can only change your own seat.")
            if set(fields) - GUEST_FIELDS:
                raise DraftPermissionError("You can only change your faction, color and seat.")
        if isinstance(result.get("milty"), dict):
            # T-0534: the accepted draft decides faction and home position;
            # re-sending the same value stays legal (idempotent retry).
            for field in ("factionId", "seat"):
                if field in fields and fields[field] != slots[index].get(field):
                    raise ValueError(f"The {field} of a seat is fixed by the Milty draft.")
        slots[index].update(fields)
        if "factionId" in fields:
            # Random faction mode (R44.5c, Random lobby only): no seat picks —
            # the game start draws. A Milty lobby has no faction mode.
            chosen_random = fields.get("factionId")
            if (
                _fixed_current(result, "lobbyType") == "random"
                and clean_faction_mode(result.get("factionMode")) == "random"
                and chosen_random not in (None, "", RANDOM_FACTION)
            ):
                raise ValueError("Factions are random in this lobby and cannot be picked.")
            # With a server deal live, a seat may only pick one of its own offers
            # (clearing it, or the random marker, always allowed).
            offers = result.get("factionOffers") or {}
            chosen = fields.get("factionId")
            if (
                offers
                and chosen not in (None, "", RANDOM_FACTION)
                and str(chosen) not in offers.get(str(index), [])
            ):
                raise ValueError("That faction was not dealt to your seat.")
        if fields.get("controlType") == "BOT" and owners[index] not in (None, "host"):
            owners[index] = None  # slot zamieniony na bota — gość czeka na wolne miejsce
    check_unique(result)
    result["version"] = int(draft.get("version", 0)) + 1
    return result


def _swap_players(draft: Draft, pair: Any) -> None:
    """Zamiana numerów dwóch graczy (host): sloty RAZEM z właścicielami (kto tam siedzi).

    Miejsce przy stole, kolor i frakcja jadą ze slotem, więc osoba zostaje przy swoim
    miejscu — zmienia się tylko jej numer gracza (gracz 1 = mówca na start).
    Raises: ``ValueError``.
    """
    if not isinstance(pair, list) or len(pair) != 2:
        raise ValueError("Swap needs two player numbers.")
    i, j = int(pair[0]), int(pair[1])
    slots: list[Draft] = draft["slots"]
    owners: list[str | None] = draft["owners"]
    if not (0 <= i < len(slots) and 0 <= j < len(slots)):
        raise ValueError("Invalid players to swap.")
    slots[i], slots[j] = slots[j], slots[i]
    owners[i], owners[j] = owners[j], owners[i]
    offers = draft.get("factionOffers")
    if isinstance(offers, dict):
        first, second = offers.get(str(i)), offers.get(str(j))
        if second is None:
            offers.pop(str(i), None)
        else:
            offers[str(i)] = second
        if first is None:
            offers.pop(str(j), None)
        else:
            offers[str(j)] = first


def normalize_owners(
    draft: Draft, members: dict[str, str], host_name: str | None = None
) -> None:
    """Porządkuje właścicieli (w miejscu): host na 1. wolnym, goście na wolnych slotach-ludziach.

    ``members`` = ``{member_id: imię}``. Właściciele spoza lobby są zdejmowani; gość bez
    slotu dostaje pierwsze wolne miejsce człowieka (z jego imieniem). Brak miejsc — czeka.
    ``host_name`` = the host's account at a table; it names the host's slot while that is empty.
    """
    slots: list[Draft] = draft["slots"]
    owners: list[str | None] = draft["owners"]
    for i, owner in enumerate(owners):
        if owner is not None and owner != "host" and owner not in members:
            owners[i] = None
            slots[i]["name"] = ""  # a left or kicked guest does not stay on the card
    if "host" not in owners and owners and owners[0] is None:
        owners[0] = "host"
    if host_name and "host" in owners:
        host_slot = slots[owners.index("host")]
        host_slot["name"] = host_slot.get("name") or host_name
    for member_id, name in members.items():
        if member_id in owners:
            continue
        free = next(
            (
                i
                for i, slot in enumerate(slots)
                if owners[i] is None and slot.get("controlType", "HUMAN") == "HUMAN"
            ),
            None,
        )
        if free is None:
            break
        owners[free] = member_id
        slots[free]["name"] = name


# Host-only settings fields surfaced in the lobby log (T-0470): draft field ->
# (system ``code``, params key). Aliases from the new-game setup (``schemas/setup.py``)
# are listed too, so a field logs as soon as the draft starts carrying it.
SETTING_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("mapString", "map_changed", "mapString"),
    ("pax", "pax_changed", "pax"),
    ("paxShardCopies", "pax_shard_copies_changed", "paxShardCopies"),
    ("factionPool", "faction_pool_changed", "factionPool"),
    ("drawTwo", "draw_two_changed", "drawTwo"),
    ("vpsToWin", "vps_changed", "vpsToWin"),
    ("victoryPoints", "vps_changed", "victoryPoints"),
    ("vps", "vps_changed", "vps"),
    ("speakerIndex", "speaker_changed", "speakerIndex"),
    ("speaker", "speaker_changed", "speaker"),
    ("undoPolicy", "undo_policy_changed", "undoPolicy"),
    ("clockPreset", "clock_preset_changed", "clockPreset"),
    ("chessClock", "clock_changed", "chessClock"),
)


def settings_events(before: Draft | None, after: Draft | None) -> list[dict[str, Any]]:
    """System entries for host-only draft fields that changed (T-0470 lobby log).

    Pure diff of two draft snapshots: one entry per changed field, identical
    consecutive entries coalesced (a single PATCH yields at most one entry per
    field). No draft yet (``before is None``) is setup, not a change → no entries.
    Entry shape: ``{"kind": "system", "code": ..., "params": {...}}``.
    """
    if before is None or after is None:
        return []
    events: list[dict[str, Any]] = []

    def emit(code: str, params: dict[str, Any]) -> None:
        entry = {"kind": "system", "code": code, "params": params}
        if not events or events[-1] != entry:
            events.append(entry)

    before_slots = before.get("slots")
    after_slots = after.get("slots")
    if isinstance(before_slots, list) and isinstance(after_slots, list):
        if len(before_slots) != len(after_slots):
            emit("player_count_changed", {"playerCount": len(after_slots)})
    for field, code, param in SETTING_FIELDS:
        if (field in before or field in after) and before.get(field) != after.get(field):
            emit(code, {param: copy.deepcopy(after.get(field))})
    return events


def check_unique(draft: Draft) -> None:
    """Frakcja, kolor i miejsce przy stole — każde najwyżej raz. Raises: ``ValueError``."""
    for key, label in (("factionId", "faction"), ("color", "color"), ("seat", "seat")):
        seen: set[str] = set()
        for slot in draft["slots"]:
            value = slot.get(key)
            if value in (None, "", RANDOM_FACTION):
                continue
            if str(value) in seen:
                raise ValueError(f"That {label} is already taken.")
            seen.add(str(value))
