"""Gra sieciowa: kim jestem, lobby, zaproszenia, zapisy partii (RULES.md 44.2, 44.4, 44.6).

- Host (komputer z serwerem) otwiera lobby (``/lobby/open``) — od tej chwili inni mogą wejść
  na adres hosta (np. ZeroTier) i dołączyć imieniem (``/lobby/join`` → token członka).
- Przy starcie gry host przypisuje członków do miejsc (``/lobby/assign``).
- Zapisy: lista plików (``/saves``) i wczytanie (``/saves/load``) — tylko host.

Tokeny żyją w ``AppContext.seats`` i w metadanych pliku partii, nigdy w ``GameState``.
"""

from __future__ import annotations

import copy
import random
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from src.api.actor import HostOnly, LobbyParty, ModeratorOnly, PublicJoin, identity_of
from src.api.context import AppContext, get_ctx
from src.api.lobby_discovery import (
    LobbyAd,
    build_ad,
    display_name,
    draft_map_kind,
    local_addresses,
)
from src.api.lobby_draft import (
    RANDOM_FACTION,
    SERVER_DEAL_KEY,
    SERVER_MILTY_KEY,
    DraftPermissionError,
    project_offers,
    settings_events,
)
from src.api.routers.tables import remove_host
from src.api.schemas import ActivityEntry, ActivityFeed, ActivityPlayer
from src.core import bot_seat, faction_deal, variants
from src.core import chat as core_chat
from src.core.actor import ActorError
from src.core.messages import UNKNOWN_PLAYER_MESSAGE

router = APIRouter(tags=["network"])


# --- Kim jestem ---------------------------------------------------------------------------


class NetworkMe(BaseModel):
    """Tożsamość klienta: tryb gry i rola."""

    network: bool
    authenticated: bool
    player_id: str | None = None
    host: bool = False
    member_id: str | None = None
    name: str | None = None
    spectator: bool = False
    """``True`` when watching a running game without a seat (T-0471): read-only."""
    account: bool = False
    """``True`` when logged in with an account (T-0832); says nothing about seats."""
    admin: bool = False
    """``True`` when the logged-in account is an admin account (T-0832)."""
    public: bool = False
    """``True`` while the server runs in public mode (T-0831/T-0837): login
    is required for game routes; absent/false keeps local play unchanged."""
    lobby_open: bool = False
    """``True`` while others can find or join this server's lobby or game; a running solo
    game keeps network mode, but is no open lobby (T-0932)."""


def _solo_running(ctx: AppContext) -> bool:
    """One person against bots, nobody else at the table (R44 44.5b, T-0932): not a lobby.
    A public server and a table with an account host are shared by nature."""
    seats = ctx.seats
    if seats.public or seats.host_account_id is not None or not seats.game_started:
        return False
    if seats.members() or seats.spectators():
        return False
    return bot_seat.person_seat_count(ctx.service.current_state()) == 1


@router.get("/network/me", response_model=NetworkMe)
def get_me(request: Request, ctx: AppContext = Depends(get_ctx)) -> NetworkMe:
    """Kim jest ten klient (publiczne: anonim w sieci → ``authenticated=False``)."""
    identity = identity_of(request)
    is_public = bool(getattr(request.app.state, "public", False))
    if not identity.network:
        return NetworkMe(
            network=False,
            authenticated=True,
            host=True,
            account=identity.login_account_id is not None,
            admin=identity.admin,
            public=is_public,
        )
    member = next(
        (m for m in ctx.seats.members() if m.member_id == identity.member_id), None
    )
    watcher = next(
        (m for m in ctx.seats.spectators() if m.member_id == identity.member_id), None
    )
    # `authenticated` keeps its game-token meaning (host / seat / lobby member /
    # spectator): frontend push/start flows read it as "has a game token". The
    # account login is reported separately (T-0832 attempt 3).
    authenticated = (
        identity.host
        or identity.player_id is not None
        or member is not None
        or watcher is not None
    )
    found = member or watcher
    return NetworkMe(
        network=ctx.seats.network,
        authenticated=authenticated,
        player_id=identity.player_id,
        host=identity.host,
        member_id=identity.member_id,
        name=found.name if found is not None else None,
        spectator=identity.spectator,
        # "Logged in" means the session cookie (T-0835 attempt 2); a seat token
        # merely linked to an account does not count.
        account=identity.login_account_id is not None,
        admin=identity.admin,
        public=is_public,
        lobby_open=ctx.seats.network and not _solo_running(ctx),
    )


# --- Lobby --------------------------------------------------------------------------------


class LobbyMember(BaseModel):
    member_id: str
    name: str
    player_id: str | None = None


class LobbyView(BaseModel):
    """Stan lobby: czy otwarte, kto dołączył, czy gra już ma graczy (adresy — tylko host)."""

    open: bool
    name: str
    """Advertised lobby name (RULES.md 44.5b): fallback ``"<host>'s lobby"`` / ``"Open lobby"``."""
    host_name: str
    listed: bool
    members: list[LobbyMember]
    game_started: bool
    addresses: list[str] = Field(default_factory=list)
    save_name: str | None = None
    draft: dict[str, Any] | None = None
    """Wspólny szkic kreatora (``lobby_draft``) — sloty, właściciele, mapa, krok."""
    you: str | None = None
    """Kim jest pytający w szkicu: ``"host"`` albo ``member_id`` (gość)."""
    chat_seq: int = 0
    """Highest lobby-chat seq so far (T-0470): poll ``GET /lobby/chat?after=<chat_seq>``."""
    spectators: int = 0
    """How many seatless watchers a running game has (T-0471); never players/bots."""
    milty: dict[str, Any] | None = None
    """The ACCEPTED Milty draft, public to every lobby member (T-0534).

    ``None`` until the host accepts a generated proposal: the generate
    preview is a stateless host-only response and is never stored here.
    The same public shape also rides ``draft["milty"]``.
    """
    miltyMap: str | None = None  # noqa: N815
    """Map preview assembled from the draft's picks (``assemble_map_string``)."""


# --- Lobby chat + settings log (T-0470, on ``core.chat.ChatLog`` since T-0513) -------------
#
# One chat store for lobby and game (T-0513): the lobby log is a ``ChatLog``
# (one per lobby) persisted under ``LOBBY_CHAT_META_KEY`` in the save-file meta,
# like the in-game chat (``routers/chat.py``). Entries are ``ChatMessage``s:
# player lines carry ``kind="chat"``; system lines carry ``kind="system"`` plus
# a stable ``code`` + ``params`` and no ``sender``/``text``. The store envelope
# is ``ChatLog``'s own ``{"seq", "messages"}`` JSON — identical to the pre-T-0513
# lobby envelope, so an existing lobby log migrates on load (the next save adds
# the ``ChatMessage`` fields ``to``/``voice``/``kind``/``code``/``params``).
# ``seq`` is the log's high-water mark: it survives trimming to the last
# ``LOBBY_CHAT_LIMIT`` messages and clearing, so a polling client's ``after``
# (and ``LobbyView.chat_seq``) never goes backwards.

LOBBY_CHAT_META_KEY = "lobby_chat"
LOBBY_CHAT_LIMIT = 200


def _lobby_log(ctx: AppContext) -> core_chat.ChatLog:
    log, _corrupted = core_chat.ChatLog.parse(
        ctx.service.get_meta(LOBBY_CHAT_META_KEY), require_envelope=True
    )
    return log


def _lobby_log_corrupted(ctx: AppContext) -> bool:
    _log, corrupted = core_chat.ChatLog.parse(
        ctx.service.get_meta(LOBBY_CHAT_META_KEY), require_envelope=True
    )
    return corrupted


def _ensure_clean_lobby_log(ctx: AppContext) -> None:
    """409 (never 500) on a damaged lobby log; the host resets it (T-0512)."""
    if _lobby_log_corrupted(ctx):
        raise HTTPException(
            status_code=409,
            detail="The lobby data is damaged. The host can reset the lobby and start fresh.",
        )


def _ensure_game_not_started(ctx: AppContext, detail: str) -> None:
    """409 once THIS lobby's game started: join/chat/draft edits are closed (T-0512).

    Keyed on the lobby lifecycle flag (set by POST /game/new, cleared by
    /lobby/open), not on raw ``players`` — a warm server holding a previous
    game must still let the host draft the next lobby (attempt 2).
    """
    if ctx.seats.game_started:
        raise HTTPException(status_code=409, detail=detail)


def _save_lobby_log(ctx: AppContext, log: core_chat.ChatLog) -> None:
    ctx.service.set_meta(LOBBY_CHAT_META_KEY, log.to_json())


def _append_lobby_log(
    ctx: AppContext, entries: list[dict[str, Any]]
) -> list[core_chat.ChatMessage]:
    """Append ``entries`` (``kind``/``sender``/``text``/``code``/``params``) via ``ChatLog``."""
    if not entries:
        return []
    log = _lobby_log(ctx)
    now = ctx.service.now()
    created: list[core_chat.ChatMessage] = []
    for entry in entries:
        log = core_chat.append_entry(
            log,
            sender=entry.get("sender"),
            text=entry.get("text"),
            at=now,
            kind=str(entry.get("kind") or "chat"),
            code=entry.get("code"),
            params=entry.get("params") or {},
            limit=LOBBY_CHAT_LIMIT,
        )
        created.append(log.messages[-1])
    _save_lobby_log(ctx, log)
    return created


def _append_system(ctx: AppContext, code: str, params: dict[str, Any]) -> None:
    _append_lobby_log(
        ctx, [{"kind": "system", "sender": None, "text": None, "code": code, "params": params}]
    )


def _append_settings_events(
    ctx: AppContext, before: dict[str, Any] | None, after: dict[str, Any] | None
) -> None:
    _append_lobby_log(ctx, settings_events(before, after))


def _clear_lobby_log(ctx: AppContext) -> None:
    """Drop the lobby log (game started / fresh lobby); the seq high-water mark stays."""
    _save_lobby_log(ctx, _lobby_log(ctx).cleared())


def _lobby_sender(ctx: AppContext, request: Request) -> str:
    """Display name of a lobby party (host / joined member); strangers → 403.

    Local mode is the host computer (trusted, as everywhere in ``api/``); in
    network mode a member token resolves to ``member_id`` and the host to
    ``host``. An anonymous remote caller never reaches here (middleware 401).
    Raises: ``ActorError`` (403).
    """
    identity = identity_of(request)
    if not identity.network or identity.host:
        return ctx.seats.host_name or "Host"
    member = next(
        (m for m in ctx.seats.members() if m.member_id == identity.member_id), None
    )
    if member is not None:
        return member.name
    if identity.player_id is not None:
        return identity.player_id
    raise ActorError("Join the lobby first.")


class LobbyChatMessage(BaseModel):
    """One lobby-log entry: a chat line or a system line (``code`` + ``params``)."""

    seq: int
    kind: str
    sender: str | None = None
    text: str | None = None
    code: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    at: float


class LobbyChatResponse(BaseModel):
    messages: list[LobbyChatMessage] = Field(default_factory=list)


def _lobby_chat_response(ctx: AppContext, after: int = 0) -> LobbyChatResponse:
    return LobbyChatResponse(
        messages=[
            LobbyChatMessage(
                seq=m.seq,
                kind=m.kind,
                sender=m.sender,
                text=m.text,
                code=m.code,
                params=m.params,
                at=m.at,
            )
            for m in _lobby_log(ctx).messages
            if m.seq > after
        ]
    )


class LobbyChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str


@router.get("/lobby/chat", response_model=LobbyChatResponse)
def get_lobby_chat(
    request: Request,
    after: int = Query(default=0, ge=0),
    ctx: AppContext = Depends(get_ctx),
) -> LobbyChatResponse:
    """Lobby log entries after ``after`` (lobby members only; poll on ``chat_seq`` growth)."""
    _ensure_clean_lobby_log(ctx)
    _lobby_sender(ctx, request)
    return _lobby_chat_response(ctx, after)


@router.post("/lobby/chat", dependencies=[LobbyParty], response_model=LobbyChatResponse)
async def post_lobby_chat(
    body: LobbyChatRequest, request: Request, ctx: AppContext = Depends(get_ctx)
) -> LobbyChatResponse:
    """A lobby member posts a chat line (trimmed, 1..500 chars, like the in-game chat)."""
    _ensure_clean_lobby_log(ctx)
    _ensure_game_not_started(
        ctx, "The game has already started, so lobby chat is closed."
    )
    sender = _lobby_sender(ctx, request)
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="The message is empty.")
    if len(text) > core_chat.MAX_LENGTH:
        raise HTTPException(
            status_code=422,
            detail=f"The message is too long (max {core_chat.MAX_LENGTH} characters).",
        )
    _append_lobby_log(
        ctx,
        [{"kind": "chat", "sender": sender, "text": text, "code": None, "params": {}}],
    )
    return _lobby_chat_response(ctx)


def _lobby(request: Request, ctx: AppContext) -> LobbyView:
    _ensure_clean_lobby_log(ctx)
    ctx.seats.prune_expired_spectators(now=ctx.service.now())
    identity = identity_of(request)
    if identity.spectator:
        ctx.seats.touch_spectator(identity.member_id, now=ctx.service.now())
    seats = ctx.seats
    # Draw-two offers are secret per seat (T-0511): every lobby view — GET and
    # the views returned by mutating endpoints alike — carries only the
    # caller's own offers. The host is a player like any other here; a
    # spectator or an unseated caller owns no slot and gets none.
    who = "host" if identity.host or not identity.network else identity.member_id
    raw_draft = seats.draft_view()
    try:
        draft = project_offers(raw_draft, who) if raw_draft is not None else None
    except ValueError as exc:
        # A damaged stored Milty draft (older/hand-edited save): never a 500.
        raise HTTPException(
            status_code=409,
            detail="The lobby data is damaged. The host can reset the lobby and start fresh.",
        ) from exc
    return LobbyView(
        open=seats.network,
        name=display_name(seats.lobby_name, seats.host_name),
        host_name=seats.host_name or "",
        listed=seats.listed,
        members=[
            LobbyMember(
                member_id=m.member_id, name=m.name, player_id=seats.member_seat(m.member_id)
            )
            for m in seats.members()
        ],
        game_started=seats.game_started,
        addresses=local_addresses() if identity.host or not identity.network else [],
        save_name=ctx.save_name,
        draft=draft,
        you=who,
        chat_seq=_lobby_log(ctx).last_seq,
        spectators=ctx.seats.spectator_count(),
        milty=draft.get("milty") if draft is not None else None,
        miltyMap=draft.get("miltyMap") if draft is not None else None,
    )


@router.get("/lobby", response_model=LobbyView)
def get_lobby(request: Request, ctx: AppContext = Depends(get_ctx)) -> LobbyView:
    """Lobby (publiczne, gdy otwarte: dołączający widzi, kto już jest)."""
    return _lobby(request, ctx)


class OpenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reset: bool = False
    """``True`` = nowe lobby („Play"): bez starych gości, miejsc i szkicu."""
    name: str | None = None
    """Lobby name (``null`` keeps the stored one; whitespace-normalised, cut to ``MAX_NAME``)."""
    host_name: str | None = None
    """Host's display name in the lobby browser (``null`` keeps the stored one)."""
    listed: bool | None = None
    """Advertise the lobby over UDP discovery (``null`` keeps the stored value)."""


@router.post("/lobby/open", dependencies=[HostOnly], response_model=LobbyView)
async def post_lobby_open(
    request: Request, body: OpenRequest | None = None, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Host otwiera grę sieciową: inni mogą dołączyć z adresu tego komputera."""
    if body is not None and body.reset:
        ctx.seats.reset_lobby()
        _clear_lobby_log(ctx)
    # A fresh lobby lifecycle: any previous game's started-lock lifts here
    # (reset already clears it; a plain open on a warm server does too).
    ctx.seats.clear_game_started()
    if body is not None:
        ctx.seats.set_lobby_info(
            name=body.name, host_name=body.host_name, listed=body.listed
        )
    ctx.seats.set_network(True)
    return _lobby(request, ctx)


class DraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    draft: dict[str, Any]


@router.put("/lobby/draft", dependencies=[HostOnly], response_model=LobbyView)
async def put_lobby_draft(
    body: DraftRequest, request: Request, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Host wysyła pełny szkic kreatora (start lobby, zmiana liczby graczy)."""
    _ensure_game_not_started(
        ctx, "The game has already started, so the lobby draft is locked."
    )
    before = copy.deepcopy(ctx.seats.draft_view())
    try:
        ctx.seats.set_draft(body.draft)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _append_settings_events(ctx, before, ctx.seats.draft_view())
    return _lobby(request, ctx)


@router.patch("/lobby/draft", dependencies=[LobbyParty], response_model=LobbyView)
async def patch_lobby_draft(
    patch: dict[str, Any], request: Request, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Zmiana szkicu na żywo: host — wszystko, gość — swoja frakcja, kolor, miejsce."""
    _ensure_game_not_started(
        ctx, "The game has already started, so the lobby draft is locked."
    )
    if SERVER_DEAL_KEY in patch or "factionOffers" in patch:
        # Only POST /lobby/deal-factions writes the offers (T-0511); neither the
        # host nor a guest may rewrite them through the draft PATCH, and the
        # internal deal marker is not a client-sendable key at all.
        raise HTTPException(
            status_code=422, detail="Faction offers are dealt by the server."
        )
    if SERVER_MILTY_KEY in patch or "milty" in patch or "miltyMap" in patch:
        # Only the Milty endpoints write the accepted draft (T-0534).
        raise HTTPException(
            status_code=422, detail="The Milty draft is managed by the server."
        )
    before = copy.deepcopy(ctx.seats.draft_view())
    try:
        ctx.seats.patch_draft(identity_of(request), patch)
    except DraftPermissionError as exc:
        raise ActorError(str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _append_settings_events(ctx, before, ctx.seats.draft_view())
    return _lobby(request, ctx)


class DealFactionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed: int | None = None
    """Seed for the server RNG (tests); ``null`` deals from system entropy."""


@router.post("/lobby/deal-factions", dependencies=[HostOnly], response_model=LobbyView)
async def post_lobby_deal_factions(
    request: Request, body: DealFactionsRequest | None = None, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Host deals "draw two" offers (R28 house option, T-0469): validates the pool,
    deals with the server RNG, stores the offers in the draft (version bumped by
    the patch) and clears any ``factionId`` that is no longer offered."""
    _ensure_game_not_started(
        ctx, "The game has already started, so the lobby draft is locked."
    )
    draft = ctx.seats.draft_view()
    if draft is None:
        raise HTTPException(status_code=422, detail="The host has not set up the game yet.")
    if not draft.get("drawTwo"):
        raise HTTPException(
            status_code=422, detail="Turn on draw two before dealing the factions."
        )
    registry = ctx.registry
    pool_raw = draft.get("factionPool")
    pool = list(pool_raw) if pool_raw else faction_deal.playable_faction_ids(registry)
    seat_count = len(draft["slots"])
    seed = body.seed if body is not None else None
    rng = random.Random(seed) if seed is not None else random.Random()
    try:
        faction_deal.validate_pool(
            pool, registry, seat_count, faction_deal.DRAW_TWO_OFFERS_PER_SEAT
        )
        offers_list = faction_deal.deal_offers(
            pool, seat_count, faction_deal.DRAW_TWO_OFFERS_PER_SEAT, rng, registry
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    patch: dict[str, Any] = {
        SERVER_DEAL_KEY: True,
        "factionOffers": {str(i): list(offer) for i, offer in enumerate(offers_list)},
    }
    slots_patch: dict[str, dict[str, Any]] = {}
    for index, slot in enumerate(draft["slots"]):
        picked = slot.get("factionId")
        if slot.get("controlType", "HUMAN") == "BOT":
            if picked not in offers_list[index]:
                # Bots take their first offer (T-0473), now server-side: no
                # client may read a bot seat's offers (T-0511), so the pick
                # cannot happen in the room UI. The picked faction itself is
                # public draft state.
                slots_patch[str(index)] = {
                    "factionId": offers_list[index][0],
                }
        elif picked and picked != RANDOM_FACTION and picked not in offers_list[index]:
            slots_patch[str(index)] = {"factionId": ""}
    if slots_patch:
        patch["slots"] = slots_patch
    try:
        ctx.seats.patch_draft(replace(identity_of(request), host=True), patch)
    except DraftPermissionError as exc:
        raise ActorError(str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _append_system(ctx, "factions_dealt", {})
    return _lobby(request, ctx)


@router.post("/lobby/seat", dependencies=[HostOnly], response_model=LobbyView)
async def post_lobby_seat(request: Request, ctx: AppContext = Depends(get_ctx)) -> LobbyView:
    """Po utworzeniu gry: właściciele slotów szkicu siadają na swoich miejscach (``p{i+1}``)."""
    ctx.seats.bind_from_draft()
    _clear_lobby_log(ctx)  # the game starts: the lobby log is dropped (T-0470)
    if request.app.state.bot_runner is None and _solo_running(ctx):
        # ``--no-bots``: the person answers for the bot seats too, which only local mode allows.
        # With bots the game stays in network mode: local mode would send their hands along.
        ctx.seats.set_network(False)
    await ctx.service.broadcast()
    return _lobby(request, ctx)


@router.post("/lobby/close", dependencies=[HostOnly], response_model=LobbyView)
async def post_lobby_close(request: Request, ctx: AppContext = Depends(get_ctx)) -> LobbyView:
    """Host zamyka grę sieciową: znów tylko ten komputer (dołączeni zachowują tokeny)."""
    ctx.seats.set_network(False)
    return _lobby(request, ctx)


class JoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str


class JoinResponse(BaseModel):
    member_id: str
    name: str
    token: str
    spectator: bool = False
    """``True`` for a watch token (T-0471): the holder has no seat and can never act."""


@router.post("/lobby/join", dependencies=[PublicJoin], response_model=JoinResponse)
async def post_lobby_join(
    body: JoinRequest, request: Request, ctx: AppContext = Depends(get_ctx)
) -> JoinResponse:
    """Dołączenie do lobby imieniem → token członka (front zapamiętuje go w karcie)."""
    _ensure_clean_lobby_log(ctx)
    _ensure_game_not_started(
        ctx,
        "The game has already started — joining the lobby is closed. "
        "You can watch the running game instead.",
    )
    try:
        # A logged-in account links to the member (T-0835) so table re-join and
        # account severing find the same seat; anonymous joins stay unlinked.
        member = ctx.seats.join(body.name, account_id=identity_of(request).account_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _append_system(ctx, "member_joined", {"name": member.name})
    return JoinResponse(member_id=member.member_id, name=member.name, token=member.token)


class WatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    token: str | None = None
    """An existing watch token being re-sent (reconnect): returns that same spectator."""


@router.post("/lobby/watch", dependencies=[PublicJoin], response_model=JoinResponse)
async def post_lobby_watch(
    body: WatchRequest, request: Request, ctx: AppContext = Depends(get_ctx)
) -> JoinResponse:
    """Watch a running game without a seat (T-0471) → a spectator token.

    Works only while a game is running; the token resolves to a seatless
    spectator identity, which every action guard refuses and which web-data
    projects as an observer (no hands, no secret objectives). Spectators do
    not count toward seats or bots.
    """
    state = ctx.service.current_state()
    if not state.players:
        raise HTTPException(
            status_code=422,
            detail="The game has not started yet — watching opens once it is running.",
        )
    if state.winner_id is not None:
        raise HTTPException(
            status_code=422, detail="The game has ended — watching is closed."
        )
    try:
        # Linked like in ``post_lobby_join``: blocking the account ends the watching too.
        watcher = ctx.seats.watch(
            body.name,
            token=body.token,
            now=ctx.service.now(),
            account_id=identity_of(request).account_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JoinResponse(
        member_id=watcher.member_id, name=watcher.name, token=watcher.token, spectator=True
    )


@router.post("/lobby/kick/{member_id}", dependencies=[ModeratorOnly], response_model=LobbyView)
async def post_lobby_kick(
    member_id: str, request: Request, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Usuwa gracza z lobby (jego link/token przestaje działać); także admin u kogoś (T-0921)."""
    kicked = next((m for m in ctx.seats.members() if m.member_id == member_id), None)
    identity = identity_of(request)
    if kicked is not None and identity.network and not identity.host:
        # An admin at somebody else's table (T-0921): closing it is the tool against the host,
        # blocking the account the one against a player of a running game.
        if kicked.account_id is not None and kicked.account_id == ctx.seats.host_account_id:
            raise ActorError("An admin cannot remove the host. Close the table instead.")
        if ctx.seats.game_started or ctx.seats.member_seat(member_id) is not None:
            raise HTTPException(
                status_code=409,
                detail="The game has already started, so an admin can only remove spectators.",
            )
    if (
        kicked is not None
        and kicked.account_id is not None
        and kicked.account_id == ctx.seats.host_account_id
    ):
        # Hosts who remove themselves (T-0932): the answer already speaks to a stranger.
        table_id = request.app.state.tables.request_table_id(request.headers, request.query_params)
        await remove_host(request.app, table_id, ctx, member_id)
        request.state.identity = replace(identity, host=False, player_id=None, member_id=None)
    else:
        ctx.seats.remove(member_id)
    if kicked is not None:
        _append_system(ctx, "member_kicked", {"name": kicked.name})
    return _lobby(request, ctx)


class LeaveResponse(BaseModel):
    left: bool = True


@router.post("/lobby/leave", dependencies=[LobbyParty], response_model=LeaveResponse)
async def post_lobby_leave(
    request: Request, ctx: AppContext = Depends(get_ctx)
) -> LeaveResponse:
    """A guest leaves the lobby: their seat and name are freed (RULES.md 44.5b)."""
    identity = identity_of(request)
    leaving = next((m for m in ctx.seats.members() if m.member_id == identity.member_id), None)
    try:
        ctx.seats.leave(identity)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if leaving is not None:
        _append_system(ctx, "member_left", {"name": leaving.name})
    return LeaveResponse(left=True)


# --- Lobby browser (LAN / ZeroTier discovery, RULES.md 44.5b) -----------------------------


class SeatKindSummary(BaseModel):
    """One seat in a listing (T-0471): who steers it — a human, a bot, or nobody yet."""

    kind: Literal["human", "bot", "open"]


class LobbyListing(BaseModel):
    """One lobby in the browser: public facts plus where it lives."""

    id: str
    name: str
    host_name: str
    players: int
    capacity: int | None = None
    bots: int = 0
    status: str
    url: str | None = None
    """``http://<ip>:<port>`` of another server; ``None`` for this server's own lobby."""
    own: bool = False
    vps_to_win: int | None = None
    """VP target of the running game (T-0467); ``None`` before the game starts."""
    map_kind: str = "default"
    """``"default" | "random" | "custom"`` (the setup wizard's map modes)."""
    tags: list[str] = Field(default_factory=list)
    """Content-set labels: ``pok``, ``thunders_edge``, ``pax``."""
    round: int | None = None
    phase: str | None = None
    last_move_at: str | None = None
    """ISO timestamp of the last committed move; ``None`` before the game starts."""
    seats: list[SeatKindSummary] = Field(default_factory=list)
    spectators: int = 0


class LobbiesResponse(BaseModel):
    scanned: bool
    """Did this request scan the network? Only the host / local mode ever does."""
    lobbies: list[LobbyListing] = Field(default_factory=list)


def _listing_tags(ctx: AppContext, state: Any) -> list[str]:
    """Content-set labels from the drafted/running game itself (T-0512).

    Not the server's global enabled-sources list: a ``pok`` /
    ``thunders_edge`` tag is earned by a seat of the drafted (or running)
    game whose faction comes from that source in the game's registry, and
    ``pax`` by the drafted PAX choice or the running game's content set.
    """
    draft = ctx.seats.draft_view()
    if state.players:
        registry = ctx.registry_for(state.decks.content_set)
        faction_ids = [player.faction for player in state.players.values()]
        is_pax = state.decks.content_set == variants.PAX
    else:
        registry = ctx.registry_for(state.decks.content_set)
        faction_ids = [
            slot.get("factionId") for slot in (draft or {}).get("slots") or []
        ]
        is_pax = bool(draft is not None and draft.get("pax"))
    sources = {
        registry.factions[fid].source for fid in faction_ids if fid in registry.factions
    }
    tags: list[str] = []
    if "pok" in sources:
        tags.append("pok")
    if "thunders_edge" in sources:
        tags.append("thunders_edge")
    if is_pax:
        tags.append("pax")
    return tags


def _last_move_at(ctx: AppContext) -> str | None:
    """ISO time of the current snapshot's commit (the last move), from the feed rows."""
    for _seq, _label, is_current, created_at, _entry in reversed(ctx.service.activity_feed()):
        if is_current:
            if created_at is None:
                return None
            return datetime.fromtimestamp(created_at, tz=UTC).isoformat()
    return None


def listing_details(ctx: AppContext) -> dict[str, Any]:
    """Game-state details for ``build_ad`` (T-0471), shared by ``GET /lobbies``
    and the UDP discovery responder (wired in ``app.py``).

    Before a game starts only the content tags are known; once players exist
    the VP target, round, phase, last-move time and per-seat kinds come from
    the live state.
    """
    ctx.seats.prune_expired_spectators(now=ctx.service.now())
    state = ctx.service.current_state()
    # Map kind + tags come from the drafted/running game (T-0512): the draft
    # that produced the game stays attached after the start, and the draft
    # PATCH lock (game started) keeps it from drifting away from the game.
    details: dict[str, Any] = {
        "tags": _listing_tags(ctx, state),
        "map_kind": draft_map_kind(ctx.seats.draft_view()),
    }
    if not state.players:
        return details
    details.update(
        vps_to_win=state.vps_to_win,
        round_number=state.round_number,
        phase=str(getattr(state.phase, "value", state.phase)),
        last_move_at=_last_move_at(ctx),
        seat_kinds=[
            "bot"
            if str(getattr(player.control_type, "value", player.control_type)).upper() == "BOT"
            else "human"
            for player in state.players.values()
        ],
    )
    return details


def own_ad(ctx: AppContext) -> LobbyAd | None:
    """What this server advertises, for ``GET /lobbies`` and UDP alike; ``None`` = nothing open."""
    if _solo_running(ctx):
        return None
    return build_ad(ctx.seats, ctx.server_id, **listing_details(ctx))


def _listing(ad: LobbyAd, *, url: str | None, own: bool) -> LobbyListing:
    return LobbyListing(
        id=ad.id,
        name=ad.name,
        host_name=ad.host_name,
        players=ad.players,
        capacity=ad.capacity,
        bots=ad.bots,
        status=ad.status,
        url=url,
        own=own,
        vps_to_win=ad.vps_to_win,
        map_kind=ad.map_kind,
        tags=list(ad.tags),
        round=ad.round_number,
        phase=ad.phase,
        last_move_at=ad.last_move_at,
        seats=[SeatKindSummary(kind=kind) for kind in ad.seats],
        spectators=ad.spectators,
    )


@router.get("/lobbies", response_model=LobbiesResponse)
def get_lobbies(request: Request, ctx: AppContext = Depends(get_ctx)) -> LobbiesResponse:
    """Lobby browser: this server's lobby first, then the lobbies of the local network.

    Public (also with the lobby closed): a remote caller never triggers a UDP scan and
    gets ``[]``; only the host / local mode scans (RULES.md 44.5b).
    """
    identity = identity_of(request)
    ad = own_ad(ctx)
    lobbies: list[LobbyListing] = []
    if ad is not None:
        lobbies.append(_listing(ad, url=None, own=True))
    scanned = False
    if not identity.network or identity.host:
        discovery = ctx.discovery
        if discovery is not None:
            scanned = True
            for reply in discovery.scan():
                lobbies.append(
                    _listing(
                        reply.ad,
                        url=f"http://{reply.address}:{reply.port}",
                        own=False,
                    )
                )
    return LobbiesResponse(scanned=scanned, lobbies=lobbies)


class AssignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assignments: dict[str, str]
    """``{player_id: member_id | "host"}`` — kto siedzi na którym miejscu nowej gry."""


@router.post("/lobby/assign", dependencies=[HostOnly], response_model=LobbyView)
async def post_lobby_assign(
    body: AssignRequest, request: Request, ctx: AppContext = Depends(get_ctx)
) -> LobbyView:
    """Start gry z lobby: przypisuje członków do miejsc (każdy gra pod swoim tokenem)."""
    players = ctx.service.current_state().players
    unknown = [pid for pid in body.assignments if pid not in players]
    if unknown:
        raise HTTPException(status_code=422, detail="One of those players is not in this game.")
    try:
        ctx.seats.bind(body.assignments)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _clear_lobby_log(ctx)  # the game starts: the lobby log is dropped (T-0470)
    await ctx.service.broadcast()
    return _lobby(request, ctx)


# --- Zaproszenia (linki miejsc) -----------------------------------------------------------


class SeatInvite(BaseModel):
    """Miejsce przy stole z tokenem zaproszenia (widzi tylko host)."""

    player_id: str
    name: str
    faction: str | None = None
    color: str | None = None
    token: str
    is_host_seat: bool = False
    link_renewed: bool = False
    """The link was replaced when the host changed and nobody has used it yet (T-0932)."""


class SeatsResponse(BaseModel):
    network: bool
    host_seat: str | None = None
    host_home: str | None = None
    """Miejsce hosta z lobby — powrót z trybu testowego „gram za wszystkich"."""
    seats: list[SeatInvite]


class HostSeatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    player_id: str | None = None


def _seats(ctx: AppContext, *, create: bool = True) -> SeatsResponse:
    state = ctx.service.current_state()
    tokens: dict[str, str] = {}
    if ctx.seats.network:
        tokens = (
            ctx.seats.seat_tokens(list(state.players))
            if create
            else ctx.seats.existing_seat_tokens(list(state.players))
        )
    seats = [
        SeatInvite(
            player_id=pid,
            name=p.display_name or p.faction or pid,
            faction=p.faction,
            color=p.color,
            token=tokens.get(pid, ""),
            is_host_seat=pid == ctx.seats.host_seat,
            link_renewed=pid in ctx.seats.renewed_links and bot_seat.is_human_seat(p),
        )
        for pid, p in state.players.items()
    ]
    return SeatsResponse(
        network=ctx.seats.network,
        host_seat=ctx.seats.host_seat,
        host_home=ctx.seats.host_home,
        seats=seats,
    )


@router.get("/network/seats", dependencies=[HostOnly], response_model=SeatsResponse)
def get_seats(ctx: AppContext = Depends(get_ctx)) -> SeatsResponse:
    """Zaproszenia: token każdego miejsca (odczyt bez skutków ubocznych — H10).

    Brakujące tokeny NIE są tu tworzone; utwórz je jawnie ``POST /network/seats``.
    """
    return _seats(ctx, create=False)


@router.post("/network/seats", dependencies=[HostOnly], response_model=SeatsResponse)
def post_seats(ctx: AppContext = Depends(get_ctx)) -> SeatsResponse:
    """Tworzy brakujące tokeny miejsc (jawne, idempotentne) i zwraca zaproszenia."""
    return _seats(ctx, create=True)


@router.post(
    "/network/seats/{player_id}/rotate", dependencies=[HostOnly], response_model=SeatsResponse
)
def post_rotate(player_id: str, ctx: AppContext = Depends(get_ctx)) -> SeatsResponse:
    """Nowy token miejsca — stary link przestaje działać (np. trafił do złej osoby)."""
    if player_id not in ctx.service.current_state().players:
        raise HTTPException(status_code=422, detail=UNKNOWN_PLAYER_MESSAGE)
    ctx.seats.rotate(player_id)
    return _seats(ctx)


@router.post("/network/host-seat", dependencies=[HostOnly], response_model=SeatsResponse)
def post_host_seat(request: HostSeatRequest, ctx: AppContext = Depends(get_ctx)) -> SeatsResponse:
    """Host siada jako gracz (widzi wtedy tylko swoje) albo wraca do roli operatora (``None``)."""
    players = ctx.service.current_state().players
    if request.player_id is not None and request.player_id not in players:
        raise HTTPException(status_code=422, detail=UNKNOWN_PLAYER_MESSAGE)
    ctx.seats.set_host_seat(request.player_id)
    return _seats(ctx)


# --- Zapisy partii ------------------------------------------------------------------------


class SaveEntry(BaseModel):
    name: str
    modified: float
    round_number: int | None = None
    phase: str | None = None
    players: list[str] = Field(default_factory=list)
    broken: bool = False
    current: bool = False


class SavesResponse(BaseModel):
    enabled: bool
    saves: list[SaveEntry]


class LoadSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str


@router.get("/saves", dependencies=[HostOnly], response_model=SavesResponse)
def get_saves(ctx: AppContext = Depends(get_ctx)) -> SavesResponse:
    """Zapisane partie (od najnowszej) do menu „Load game"."""
    if ctx.saves is None:
        return SavesResponse(enabled=False, saves=[])
    return SavesResponse(
        enabled=True,
        saves=[
            SaveEntry(**vars(info), current=info.name == ctx.save_name)
            for info in ctx.saves.list()
        ],
    )


class SaveStoryPlayer(BaseModel):
    """One player's public line in a save's story (no hands or other secrets)."""

    id: str
    name: str
    faction_id: str | None = None
    color: str | None = None
    victory_points: int = 0
    is_bot: bool = False


class SaveStoryResponse(BaseModel):
    """A save's story preview: standings plus the recent activity feed.

    ``activity`` is the exact ``ActivityFeed`` shape ``/history/activity`` serves, so the
    frontend Chronicle builder runs on it unchanged.
    """

    name: str
    broken: bool = False
    round_number: int | None = None
    phase: str | None = None
    vps_to_win: int | None = None
    players: list[SaveStoryPlayer] = Field(default_factory=list)
    activity: ActivityFeed = Field(default_factory=ActivityFeed)


@router.get("/saves/{name}/story", dependencies=[HostOnly], response_model=SaveStoryResponse)
def get_save_story(name: str, ctx: AppContext = Depends(get_ctx)) -> SaveStoryResponse:
    """Preview a saved game's story without loading it into the running game (host only)."""
    if ctx.saves is None:
        raise HTTPException(status_code=404, detail="Save not found")
    story = ctx.saves.story(name)
    if story is None:
        raise HTTPException(status_code=404, detail="Save not found")
    return SaveStoryResponse(
        name=story.name,
        broken=story.broken,
        round_number=story.round_number,
        phase=story.phase,
        vps_to_win=story.vps_to_win,
        players=[
            SaveStoryPlayer(
                id=player.id,
                name=player.name,
                faction_id=player.faction_id,
                color=player.color,
                victory_points=player.victory_points,
                is_bot=player.is_bot,
            )
            for player in story.players
        ],
        activity=ActivityFeed(
            current_seq=story.current_seq,
            entries=[
                ActivityEntry(
                    seq=entry.seq,
                    is_current=entry.seq == story.current_seq,
                    created_at=entry.created_at,
                    activity=entry.activity,
                )
                for entry in story.entries
            ],
            players={
                player.id: ActivityPlayer(
                    faction=player.faction_id,
                    color=player.color,
                    display_name=player.name,
                    is_bot=player.is_bot,
                )
                for player in story.players
            },
        ),
    )


@router.post("/saves/load", dependencies=[HostOnly], response_model=SavesResponse)
async def post_load_save(
    body: LoadSaveRequest, ctx: AppContext = Depends(get_ctx)
) -> SavesResponse:
    """Wczytuje partię z pliku: stan, historia Undo, mapa i miejsca graczy (ich linki działają)."""
    try:
        ctx.load_save(body.name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await ctx.service.broadcast()
    await ctx.broadcast_map()
    return get_saves(ctx)
