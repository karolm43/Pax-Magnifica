"""Wspólny szkic kreatora nowej gry — lobby na żywo (RULES.md 44.5a).

Szkic to stan kreatora współdzielony przez hosta i gości::

    {"slots": [...], "owners": [...], "mapString": str, "step": int,
     "pax": bool, "paxShardCopies": int, "version": int,
     "factionPool": list[str] | None, "drawTwo": bool,
     "factionOffers": {seat: [faction_id, ...]},
     "vpsToWin": 10 | 12 | 14, "speakerIndex": int | None, "undoPolicy": str,
     "clockPreset": str,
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

from src.core import variants

RANDOM_FACTION = "__random__"  # jak ``RANDOM_FACTION`` w kreatorze frontu
SERVER_DEAL_KEY = "__serverDeal"
"""Internal marker on the deal endpoint's patch (``True``): the only patch allowed
to carry ``factionOffers``. Never sent by clients — the router rejects the key."""
GUEST_FIELDS = frozenset({"factionId", "startingTech", "color", "seat", "name"})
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


def new_draft(raw: Draft, previous_version: int) -> Draft:
    """Pełny szkic od hosta (start lobby / zmiana liczby graczy). Raises: ``ValueError``."""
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
        "version": previous_version + 1,
    }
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
    return view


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
        result["mapString"] = clean_map_string(patch["mapString"])
    if is_host and "step" in patch:
        result["step"] = int(patch["step"])
    if is_host and "pax" in patch:
        result["pax"] = bool(patch["pax"])
    if is_host and "paxShardCopies" in patch:
        result["paxShardCopies"] = shard_copies(patch["paxShardCopies"])
    if is_host and "factionPool" in patch:
        pool = clean_pool(patch["factionPool"])
        if pool != result.get("factionPool"):
            result["factionPool"] = pool
            result["factionOffers"] = {}  # a new pool invalidates the dealt offers
    if is_host and "drawTwo" in patch:
        result["drawTwo"] = clean_bool(patch["drawTwo"], "drawTwo")
        if not result["drawTwo"]:
            result["factionOffers"] = {}  # toggling draw-two off clears the offers
    if is_host and "vpsToWin" in patch:
        result["vpsToWin"] = clean_vps_to_win(patch["vpsToWin"])
    if is_host and "speakerIndex" in patch:
        result["speakerIndex"] = clean_speaker_index(
            patch["speakerIndex"], len(result["slots"])
        )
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
        slots[index].update(fields)
        if "factionId" in fields:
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


def normalize_owners(draft: Draft, members: dict[str, str]) -> None:
    """Porządkuje właścicieli (w miejscu): host na 1. wolnym, goście na wolnych slotach-ludziach.

    ``members`` = ``{member_id: imię}``. Właściciele spoza lobby są zdejmowani; gość bez
    slotu dostaje pierwsze wolne miejsce człowieka (z jego imieniem). Brak miejsc — czeka.
    """
    slots: list[Draft] = draft["slots"]
    owners: list[str | None] = draft["owners"]
    for i, owner in enumerate(owners):
        if owner is not None and owner != "host" and owner not in members:
            owners[i] = None
            slots[i]["name"] = ""  # a left or kicked guest does not stay on the card
    if "host" not in owners and owners and owners[0] is None:
        owners[0] = "host"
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
