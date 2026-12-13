"""Wspólny szkic kreatora nowej gry — lobby na żywo (RULES.md 44.5a).

Szkic to stan kreatora współdzielony przez hosta i gości::

    {"slots": [...], "owners": [...], "mapString": str, "step": int,
     "pax": bool, "paxShardCopies": int, "version": int,
     "factionPool": list[str] | None, "drawTwo": bool,
     "factionOffers": {seat: [faction_id, ...]}}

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
GUEST_FIELDS = frozenset({"factionId", "startingTech", "color", "seat", "name"})
"""Pola slotu, które gość może zmieniać (tylko w swoim slocie)."""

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
        "mapString": str(raw.get("mapString") or ""),
        "step": int(raw.get("step") or 0),
        "pax": bool(raw.get("pax")),
        # The PAX choice is the host's and every guest sees it (T-0084); guests may not patch it.
        "paxShardCopies": shard_copies(raw.get("paxShardCopies")),
        # Host's random-pool limit and "draw two" toggle (R28 house options,
        # T-0469). Offers are written only by the server deal, never by a PUT.
        "factionPool": clean_pool(raw.get("factionPool")),
        "drawTwo": clean_bool(raw.get("drawTwo"), "drawTwo"),
        "factionOffers": {},
        "version": previous_version + 1,
    }
    check_unique(draft)
    return draft


def slot_of(draft: Draft, who: str | None) -> int | None:
    """Indeks slotu sterowanego przez ``who`` (``"host"`` / ``member_id``)."""
    owners: list[str | None] = draft["owners"]
    return owners.index(who) if who is not None and who in owners else None


def apply_patch(draft: Draft, who: str, is_host: bool, patch: Draft) -> Draft:
    """Zmiana szkicu (na kopii). Raises: ``ValueError`` (reguły), ``DraftPermissionError``."""
    result = copy.deepcopy(draft)
    if not is_host and set(patch) - {"slots"}:
        raise DraftPermissionError("Only the host changes the map, the steps and the player order.")
    if is_host and "mapString" in patch:
        result["mapString"] = str(patch["mapString"] or "")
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
    if is_host and "factionOffers" in patch:
        # Written by the server deal endpoint (host identity); guests never reach
        # here — any top-level patch key from a guest is rejected above.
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
