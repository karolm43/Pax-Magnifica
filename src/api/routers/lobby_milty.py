"""Milty lobby endpoints (R44.5c/44.5d, T-0534): generate, accept, start, ban, pick.

- ``POST /lobby/milty/generate`` (host) is STATELESS: the proposal is returned
  to the host only and stored nowhere, so no lobby view, broadcast or log can
  leak it to a guest before acceptance.
- ``POST /lobby/milty/accept`` (host) validates the proposal against the
  lobby's registry and stores it in the lobby draft under the server-only
  ``milty`` key (``lobby_draft.SERVER_MILTY_KEY`` patch). A second accept is
  refused — a new lobby is needed to change the accepted draft.
- ``POST /lobby/milty/start`` (host) needs all six seats filled, draws the
  snake order, then runs bot seats at once.
- ``POST /lobby/milty/ban`` / ``pick`` (lobby party): the seat's own player,
  or the host for any seat; bot turns chain immediately after each action.

Lobby state follows the existing lobby persistence pattern: the draft (with
``milty`` inside) lives in ``SeatRegistry`` and is persisted with the seats
JSON in the save file, so a restart mid-draft resumes and saves without
Milty fields still load.
"""

from __future__ import annotations

import copy
import random
from dataclasses import replace
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from src.api.actor import HostOnly, LobbyParty, identity_of
from src.api.context import AppContext, get_ctx
from src.api.lobby_draft import (
    SERVER_MILTY_KEY,
    DraftPermissionError,
    milty_config_of,
    milty_draft_of,
    milty_settings_of,
)
from src.api.routers.network import LobbyView, _append_system, _ensure_game_not_started, _lobby
from src.core import faction_deal, variants
from src.core.actor import ActorError
from src.core.milty_draft import (
    MiltyDraft,
    bot_action,
    create_draft,
    current_turn,
    draw_factions,
    reroll_factions,
)
from src.core.milty_draft import (
    ban as draft_ban,
)
from src.core.milty_draft import (
    pick as draft_pick,
)
from src.core.milty_draft import (
    start as draft_start,
)
from src.core.milty_slices import (
    SLICE_SIZE,
    SliceSettings,
    generate_slices,
    max_slice_count,
    reroll_slice,
    slice_features,
    slice_value,
    tile_pool,
    validate_slices,
)
from src.core.registry import StaticDataRegistry
from src.core.setup_service import variant_mentor

router = APIRouter(tags=["network"])

SEAT_COUNT = 6
_GAME_STARTED_DETAIL = "The game has already started, so the Milty draft is locked."


class GenerateRequest(BaseModel):
    """Preview request. The settings fields are echoed by the creator UI for
    convenience, but once a lobby draft exists the STORED ``miltySettings``
    are authoritative: a differing body value is refused (T-0534 attempt 2).
    They only take effect before any draft exists (pre-open preview)."""

    model_config = ConfigDict(extra="forbid")

    sliceCount: int | None = None  # noqa: N815
    factionCount: int | None = None  # noqa: N815
    bans: bool | None = None
    sliceSettings: dict[str, Any] | None = None  # noqa: N815
    pax: bool | None = None
    factionPool: list[str] | None = None  # noqa: N815
    slices: list[list[str]] | None = None
    factions: list[str] | None = None
    reroll: str | None = None
    index: int | None = None
    seed: int | None = None
    """Optional test seed for the preview only; start/bots use server RNG."""


class GenerateResponse(BaseModel):
    slices: list[dict[str, Any]]
    factions: list[str]
    maxSliceCount: int  # noqa: N815
    seed: int | None = None


class AcceptRequest(BaseModel):
    """Accepted proposal: flat config fields, or the same under ``config``."""

    model_config = ConfigDict(extra="forbid")

    config: dict[str, Any] | None = None
    sliceCount: int | None = None  # noqa: N815
    factionCount: int | None = None  # noqa: N815
    bans: bool | None = None
    sliceSettings: dict[str, Any] | None = None  # noqa: N815
    slices: list[list[str]]
    factions: list[str]
    pax: bool | None = None
    factionPool: list[str] | None = None  # noqa: N815


class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed: int | None = None
    """Ignored (T-0534 attempt 2): the snake order is drawn from the
    server-side RNG so the host cannot brute-force it. Kept for wire
    compatibility with clients that still send it."""


class BanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    factionId: str  # noqa: N815
    seat: int | None = None


class PickRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str
    value: str | int
    seat: int | None = None


# --- helpers -------------------------------------------------------------------


def _settings(raw: dict[str, Any] | None) -> SliceSettings:
    return SliceSettings.from_dict(raw or {})


def _rng(ctx: AppContext, seed: int | None = None) -> random.Random:
    """Server RNG for a Milty call: an explicit test seed (generate only),
    else the app-injected factory, else system entropy. The draft START
    never passes a client seed (attempt 2: no brute-forcing the order)."""
    if seed is not None:
        return random.Random(seed)
    factory = ctx.milty_rng
    return factory() if factory is not None else random.Random()


def _resolve_settings(
    draft: dict[str, Any] | None,
    body_slice_count: Any,
    body_faction_count: Any,
    body_bans: Any,
    body_slice_settings: Any,
) -> tuple[int, int, bool, SliceSettings, dict[str, Any]]:
    """The settings for generate/accept: the draft's stored copy wins.

    With a lobby draft, a body-supplied setting that differs from the stored
    ``miltySettings`` is refused (they were fixed when the lobby opened);
    identical echoes are ignored. Without any draft (pre-open preview) the
    body's values, or the defaults, are used.
    """
    stored = milty_settings_of(draft)
    if body_slice_settings is not None and not isinstance(body_slice_settings, dict):
        raise ValueError("sliceSettings must be an object")
    if draft is None:
        slice_count = stored["sliceCount"] if body_slice_count is None else body_slice_count
        faction_count = (
            stored["factionCount"] if body_faction_count is None else body_faction_count
        )
        bans = stored["bans"] if body_bans is None else body_bans
        settings = (
            SliceSettings.from_dict(stored["sliceSettings"])
            if body_slice_settings is None
            else _settings(body_slice_settings)
        )
        return slice_count, faction_count, bans, settings, stored
    for name, supplied, kept in (
        ("sliceCount", body_slice_count, stored["sliceCount"]),
        ("factionCount", body_faction_count, stored["factionCount"]),
        ("bans", body_bans, stored["bans"]),
    ):
        if supplied is not None and supplied != kept:
            raise ValueError(
                f"The {name} is fixed for this lobby (stored Milty settings); "
                "the body value differs."
            )
    if body_slice_settings is not None:
        supplied_settings = _settings(body_slice_settings).to_dict()
        if supplied_settings != stored["sliceSettings"]:
            raise ValueError(
                "The sliceSettings are fixed for this lobby (stored Milty settings); "
                "the body value differs."
            )
    return (
        stored["sliceCount"],
        stored["factionCount"],
        stored["bans"],
        SliceSettings.from_dict(stored["sliceSettings"]),
        stored,
    )


def _registry(
    ctx: AppContext, draft: dict[str, Any] | None, pax_override: bool | None
) -> StaticDataRegistry:
    """The lobby's registry (its fixed PAX choice wins over the request's)."""
    if draft is not None and pax_override is not None and bool(pax_override) != bool(
        draft.get("pax")
    ):
        raise ValueError("PAX is fixed for this lobby and cannot be changed here.")
    pax = bool(pax_override) if pax_override is not None else bool(draft and draft.get("pax"))
    return ctx.registry_for(variants.PAX if pax else variants.OFFICIAL)


def _effective_pool(
    draft: dict[str, Any] | None, body_pool: list[str] | None
) -> list[str] | None:
    """The faction pool: the draft's fixed pool wins; a differing body pool refuses."""
    draft_pool = draft.get("factionPool") if draft else None
    if draft_pool is not None and body_pool is not None and list(body_pool) != list(draft_pool):
        raise ValueError("The faction pool is fixed for this lobby.")
    if draft_pool is not None:
        return list(draft_pool)
    return list(body_pool) if body_pool is not None else None


def _slice_view(
    tiles: list[str] | tuple[str, ...], registry: StaticDataRegistry, settings: SliceSettings
) -> dict[str, Any]:
    value = slice_value(list(tiles), registry, settings).to_dict()
    return {
        "tiles": list(tiles),
        "value": value["total"],
        **value,
        "features": slice_features(list(tiles), registry).to_dict(),
    }


def _validate_factions_supplied(
    registry: StaticDataRegistry, factions: list[str], pool: list[str] | None
) -> None:
    if len(set(factions)) != len(factions):
        raise ValueError("The factions must not repeat a faction id.")
    playable = set(faction_deal.playable_faction_ids(registry))
    unknown = [fid for fid in factions if fid not in playable]
    if unknown:
        raise ValueError(f"Faction {unknown[0]!r} is not playable in this lobby.")
    if pool is not None:
        outside = [fid for fid in factions if fid not in set(pool)]
        if outside:
            raise ValueError(f"Faction {outside[0]!r} is not in the lobby's faction pool.")
    # One per faction family, and never a variant together with its mentor —
    # the same rules the generation deal enforces (R28 via faction_deal).
    family_owner: dict[str, str] = {}
    for fid in factions:
        family = registry.faction_family(registry.factions[fid])
        if family in family_owner:
            raise ValueError(
                f"Factions {family_owner[family]!r} and {fid!r} belong to the same "
                "faction family; a Milty pool holds one faction per family."
            )
        family_owner[family] = fid
    supplied = set(factions)
    for fid in factions:
        mentor = variant_mentor(registry, fid)
        if mentor is not None and mentor in supplied:
            raise ValueError(
                f"Faction {fid!r} is a variant of {mentor!r}, which is also in the "
                "pool; a variant is never dealt together with its mentor."
            )


def _validate_echoed_slices(
    registry: StaticDataRegistry,
    slices: list[list[str]],
    settings: SliceSettings,
    expected_count: int | None = None,
) -> list[tuple[str, ...]]:
    """Structural checks for client-echoed slices, then the full settings
    validation (``validate_slices``). Raises ``ValueError`` with the first
    violation, like ``reroll_slice`` does for the slice it replaces."""
    if expected_count is not None and len(slices) != expected_count:
        raise ValueError(
            f"sliceCount is {expected_count} but {len(slices)} slices were given."
        )
    pool_tiles = set(tile_pool(registry)["blue"]) | set(tile_pool(registry)["red"])
    seen: set[str] = set()
    normalised: list[tuple[str, ...]] = []
    for tiles in slices:
        if len(tiles) != SLICE_SIZE:
            raise ValueError(f"A slice has exactly {SLICE_SIZE} tiles.")
        for tile in tiles:
            if tile not in pool_tiles:
                raise ValueError(f"Tile {tile!r} is not in the lobby's tile pool.")
            if tile in seen:
                raise ValueError(f"Tile {tile!r} appears in more than one slice.")
            seen.add(tile)
        normalised.append(tuple(tiles))
    problems = validate_slices(registry, normalised, settings)
    if problems:
        raise ValueError(problems[0])
    return normalised


def _stored_milty(draft: dict[str, Any] | None) -> dict[str, Any] | None:
    if draft is None or not isinstance(draft.get("milty"), dict):
        return None
    stored: dict[str, Any] = copy.deepcopy(draft["milty"])
    return stored


def _persist_milty(
    ctx: AppContext, request: Request, stored: dict[str, Any], draft_obj: MiltyDraft
) -> None:
    """Write the (possibly advanced) draft through the server-only patch key."""
    updated = {**copy.deepcopy(stored), "draft": draft_obj.to_dict()}
    try:
        ctx.seats.patch_draft(
            replace(identity_of(request), host=True),
            {SERVER_MILTY_KEY: True, "milty": updated},
        )
    except DraftPermissionError as exc:
        raise ActorError(str(exc)) from exc


def _event_for(entry: Any) -> tuple[str, dict[str, Any]]:
    if entry.action == "ban":
        return "milty_ban", {"seat": entry.seat, "factionId": entry.value}
    if entry.action == "start":
        return "milty_draft_started", {}
    return "milty_pick", {"seat": entry.seat, "kind": entry.action, "value": entry.value}


def _run_bot_turns(
    slots: list[dict[str, Any]], draft_obj: MiltyDraft, rng: random.Random
) -> tuple[MiltyDraft, list[tuple[str, dict[str, Any]]]]:
    """Bot seats act at once (random legal) until a human's turn or ``done``."""
    events: list[tuple[str, dict[str, Any]]] = []
    for _ in range(100):
        turn = current_turn(draft_obj)
        if turn is None:
            break
        seat, _action = turn
        if seat >= len(slots) or slots[seat].get("controlType", "HUMAN") != "BOT":
            break
        draft_obj = bot_action(draft_obj, seat, rng)
        events.append(_event_for(draft_obj.history[-1]))
    return draft_obj, events


def _load_milty(
    draft: dict[str, Any] | None,
) -> tuple[dict[str, Any], MiltyDraft] | None:
    stored = _stored_milty(draft)
    if stored is None:
        return None
    loaded = milty_draft_of(draft)
    if loaded is None:  # pragma: no cover - stored presence checked above
        return None
    return stored, loaded


def _authorize_seat(request: Request, draft: dict[str, Any], seat: int) -> None:
    """The seat's own player, or the host for any seat (R44.5d).

    Raises ``ActorError`` (-> 403) for anyone else; an out-of-range seat is a
    rule error (-> 422 in the caller). Turn order itself is core's check.
    """
    if isinstance(seat, bool) or not isinstance(seat, int) or not 0 <= seat < SEAT_COUNT:
        raise ValueError(f"seat must be a seat index 0..{SEAT_COUNT - 1}, got {seat!r}")
    identity = identity_of(request)
    if not identity.network or identity.host:
        return
    owners: list[Any] = draft.get("owners") or []
    owner = owners[seat] if seat < len(owners) else None
    if identity.member_id is None or owner != identity.member_id:
        raise ActorError("You can only act for your own seat in the Milty draft.")


def _finish(
    ctx: AppContext,
    request: Request,
    stored: dict[str, Any],
    draft_obj: MiltyDraft,
    events: list[tuple[str, dict[str, Any]]],
) -> LobbyView:
    _persist_milty(ctx, request, stored, draft_obj)
    for code, params in events:
        _append_system(ctx, code, params)
    return _lobby(request, ctx)


# --- generate (host-only, stateless preview) -----------------------------------


@router.post("/lobby/milty/generate", dependencies=[HostOnly], response_model=GenerateResponse)
def post_milty_generate(
    body: GenerateRequest, request: Request, ctx: AppContext = Depends(get_ctx)
) -> GenerateResponse:
    """Host preview: generate / reroll slices or factions (nothing stored)."""
    _ensure_game_not_started(ctx, _GAME_STARTED_DETAIL)
    draft = ctx.seats.draft_view()
    if draft is not None and not ctx.seats.network:
        # T-0599: the lobby is closed, so this draft is a leftover from an
        # earlier lobby (persisted in the save; ``close`` keeps the draft).
        # It must not refuse the preview for a NEW Milty lobby, so it reads
        # exactly like "no draft yet" (body settings, pre-open preview). A
        # LIVE lobby's draft stays authoritative below: its stored
        # ``miltySettings`` win and an accepted draft stays fixed.
        draft = None
    if draft is not None and isinstance(draft.get("milty"), dict):
        raise HTTPException(
            status_code=422,
            detail="The Milty draft has already been accepted and is fixed for this lobby.",
        )
    if body.reroll not in (None, "all", "slice", "factions"):
        raise HTTPException(
            status_code=422, detail=f"Unknown reroll operation: {body.reroll!r}."
        )
    try:
        if draft is not None and draft.get("lobbyType") != "milty":
            raise ValueError("This lobby is not a Milty lobby.")
        slice_count, faction_count, bans, settings, _stored = _resolve_settings(
            draft, body.sliceCount, body.factionCount, body.bans, body.sliceSettings
        )
        registry = _registry(ctx, draft, body.pax)
        pool = _effective_pool(draft, body.factionPool)
        rng = _rng(ctx, body.seed)
        maximum = max_slice_count(registry, settings)
        if body.reroll == "slice":
            if not body.slices:
                raise ValueError("Rerolling one slice needs the current slices.")
            if body.index is None:
                raise ValueError("Rerolling one slice needs a slice index.")
            new_slices: list[tuple[str, ...]] = reroll_slice(
                registry, rng, body.slices, body.index, settings
            )
            _validate_echoed_slices(registry, [list(t) for t in new_slices], settings)
            if body.factions is not None:
                _validate_factions_supplied(registry, body.factions, pool)
                factions = list(body.factions)
            else:
                factions = draw_factions(registry, rng, faction_count, bans, pool)
        elif body.reroll == "factions":
            factions = reroll_factions(registry, rng, faction_count, bans, pool)
            if body.slices:
                new_slices = _validate_echoed_slices(registry, body.slices, settings, slice_count)
            else:
                new_slices = generate_slices(registry, rng, slice_count, settings)
        else:
            if slice_count < SEAT_COUNT:
                raise ValueError(
                    f"A Milty draft needs at least {SEAT_COUNT} slices, got {slice_count}."
                )
            new_slices = generate_slices(registry, rng, slice_count, settings)
            factions = draw_factions(registry, rng, faction_count, bans, pool)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return GenerateResponse(
        slices=[_slice_view(tiles, registry, settings) for tiles in new_slices],
        factions=factions,
        maxSliceCount=maximum,
        seed=body.seed,
    )


# --- accept ----------------------------------------------------------------------


@router.post("/lobby/milty/accept", dependencies=[HostOnly], response_model=LobbyView)
async def post_milty_accept(
    body: AcceptRequest, request: Request, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Accept the host's proposal into the lobby (once; then it is fixed)."""
    _ensure_game_not_started(ctx, _GAME_STARTED_DETAIL)
    draft = ctx.seats.draft_view()
    if draft is None:
        raise HTTPException(status_code=422, detail="The host has not set up the game yet.")
    config_raw: dict[str, Any] = dict(body.config or {})

    def cfg(flat: Any, key: str) -> Any:
        return flat if flat is not None else config_raw.get(key)

    # Body settings are only an echo of the creator's stored settings: the
    # draft's ``miltySettings`` (fixed at open) are authoritative and a
    # differing body value is refused (attempt 2), so a tampered client
    # cannot loosen the slice limits here.
    supplied_slice_count = cfg(body.sliceCount, "sliceCount")
    supplied_faction_count = cfg(body.factionCount, "factionCount")
    supplied_bans = cfg(body.bans, "bans")
    supplied_settings = cfg(body.sliceSettings, "sliceSettings")
    pax_raw = cfg(body.pax, "pax")
    pool_raw = cfg(body.factionPool, "factionPool")
    try:
        if draft.get("lobbyType") != "milty":
            raise ValueError("This lobby is not a Milty lobby.")
        if isinstance(draft.get("milty"), dict):
            raise ValueError(
                "A Milty draft has already been accepted for this lobby; "
                "start a new lobby to change it."
            )
        slots: list[dict[str, Any]] = draft.get("slots") or []
        if len(slots) != SEAT_COUNT:
            raise ValueError(
                f"A Milty lobby has exactly {SEAT_COUNT} seats, got {len(slots)}."
            )
        slice_count, faction_count, bans, settings, stored_settings = _resolve_settings(
            draft,
            supplied_slice_count,
            supplied_faction_count,
            supplied_bans,
            supplied_settings,
        )
        if pax_raw is not None and not isinstance(pax_raw, bool):
            raise ValueError("pax must be a boolean")
        registry = _registry(ctx, draft, pax_raw if isinstance(pax_raw, bool) else None)
        if pool_raw is not None and not isinstance(pool_raw, list):
            raise ValueError("factionPool must be a list of faction ids or null")
        pool = list(pool_raw) if isinstance(pool_raw, list) else None
        effective_pool = _effective_pool(draft, pool)
        # Slices: count in range, then the full settings validation — the
        # same rules generation uses (value range and optimal minima, tier
        # composition, per-slice wormhole/legendary caps, whole-draft
        # wormhole/legendary/quality limits), via ``validate_slices``.
        maximum = max_slice_count(registry, settings)
        if slice_count > maximum:
            raise ValueError(
                f"Cannot accept {slice_count} slices from the active tile pool "
                f"(maximum {maximum})."
            )
        normalised_slices = _validate_echoed_slices(
            registry, body.slices, settings, slice_count
        )
        # Factions: playable, unique, subset of any pool, exact count, and
        # the family/mentor rules generation enforces.
        expected_factions = faction_count + (SEAT_COUNT if bans else 0)
        if len(body.factions) != expected_factions:
            raise ValueError(
                f"The faction pool must hold {expected_factions} factions "
                f"({faction_count} plus {'6 bans' if bans else 'no bans'}), "
                f"got {len(body.factions)}."
            )
        _validate_factions_supplied(registry, list(body.factions), effective_pool)
        draft_obj = create_draft(normalised_slices, body.factions, bans)
        slice_values = [_slice_view(tiles, registry, settings) for tiles in normalised_slices]
        stored: dict[str, Any] = {
            "draft": draft_obj.to_dict(),
            "config": {
                **copy.deepcopy(stored_settings),
                "pax": registry.content_set == variants.PAX,
                "factionPool": effective_pool,
            },
            "sliceValues": slice_values,
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _persist_milty(ctx, request, stored, draft_obj)
    _append_system(
        ctx,
        "milty_accepted",
        {"sliceCount": slice_count, "factionCount": faction_count, "bans": bans},
    )
    return _lobby(request, ctx)


# --- start -----------------------------------------------------------------------


@router.post("/lobby/milty/start", dependencies=[HostOnly], response_model=LobbyView)
async def post_milty_start(
    request: Request, body: StartRequest | None = None, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Start the draft (all six seats filled), then run the bot turns."""
    _ensure_game_not_started(ctx, _GAME_STARTED_DETAIL)
    draft = ctx.seats.draft_view()
    try:
        loaded = _load_milty(draft)
        if loaded is None:
            raise ValueError("No Milty draft has been accepted for this lobby yet.")
        stored, draft_obj = loaded
        slots: list[dict[str, Any]] = (draft or {}).get("slots") or []
        owners: list[Any] = (draft or {}).get("owners") or []
        if len(slots) != SEAT_COUNT:
            raise ValueError(f"A Milty lobby has exactly {SEAT_COUNT} seats, got {len(slots)}.")
        empty = [
            index + 1
            for index, slot in enumerate(slots)
            if slot.get("controlType", "HUMAN") != "BOT"
            and (index >= len(owners) or owners[index] is None)
        ]
        if empty:
            raise ValueError(
                "Empty seats: " + ", ".join(str(seat) for seat in empty)
                + ". Fill every seat (a player or a bot) before starting the draft."
            )
        # The stored settings govern the draft (bans especially): the
        # accepted draft was built from them, so a mismatch is damaged data.
        if draft_obj.bans_enabled != milty_settings_of(draft)["bans"]:
            raise ValueError("The accepted Milty draft disagrees with the lobby settings.")
        if milty_config_of(draft).get("bans", draft_obj.bans_enabled) != draft_obj.bans_enabled:
            raise ValueError("The accepted Milty draft disagrees with the lobby settings.")
        # Server-side RNG only (attempt 2): any client seed in the body is
        # deliberately ignored so the host cannot brute-force the order.
        _ = body
        rng = _rng(ctx)
        started = draft_start(draft_obj, rng)
        advanced, bot_events = _run_bot_turns(slots, started, rng)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    events = [("milty_draft_started", {"order": list(started.order)}), *bot_events]
    return _finish(ctx, request, stored, advanced, events)


# --- ban / pick --------------------------------------------------------------------


@router.post("/lobby/milty/ban", dependencies=[LobbyParty], response_model=LobbyView)
async def post_milty_ban(
    body: BanRequest, request: Request, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Ban one faction for the seat whose turn it is; bots then act at once."""
    _ensure_game_not_started(ctx, _GAME_STARTED_DETAIL)
    draft = ctx.seats.draft_view()
    try:
        loaded = _load_milty(draft)
        if loaded is None:
            raise ValueError("No Milty draft has been accepted for this lobby yet.")
        stored, draft_obj = loaded
        turn = current_turn(draft_obj)
        if turn is None:
            raise ValueError(f"The draft is not waiting for a ban (phase {draft_obj.phase!r}).")
        seat = body.seat if body.seat is not None else turn[0]
        _authorize_seat(request, draft or {}, seat)
        acted = draft_ban(draft_obj, seat, body.factionId)
        events = [_event_for(acted.history[-1])]
        slots: list[dict[str, Any]] = (draft or {}).get("slots") or []
        advanced, bot_events = _run_bot_turns(slots, acted, _rng(ctx))
        events.extend(bot_events)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _finish(ctx, request, stored, advanced, events)


@router.post("/lobby/milty/pick", dependencies=[LobbyParty], response_model=LobbyView)
async def post_milty_pick(
    body: PickRequest, request: Request, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Pick a slice / faction / position for the seat whose turn it is."""
    _ensure_game_not_started(ctx, _GAME_STARTED_DETAIL)
    draft = ctx.seats.draft_view()
    try:
        loaded = _load_milty(draft)
        if loaded is None:
            raise ValueError("No Milty draft has been accepted for this lobby yet.")
        stored, draft_obj = loaded
        turn = current_turn(draft_obj)
        if turn is None:
            raise ValueError(f"The draft is not waiting for a pick (phase {draft_obj.phase!r}).")
        seat = body.seat if body.seat is not None else turn[0]
        _authorize_seat(request, draft or {}, seat)
        acted = draft_pick(draft_obj, seat, body.kind, body.value)
        events = [_event_for(acted.history[-1])]
        slots: list[dict[str, Any]] = (draft or {}).get("slots") or []
        advanced, bot_events = _run_bot_turns(slots, acted, _rng(ctx))
        events.extend(bot_events)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _finish(ctx, request, stored, advanced, events)

