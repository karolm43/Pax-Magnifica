"""Fabryka aplikacji FastAPI Custodian Engine — montaż routerów + WebSocket + static.

Backend jest źródłem prawdy; frontend tylko odzwierciedla rozesłany stan. Logika edycji
planszy i reguł żyje w ``src/core`` (czyste funkcje), warstwa ``api`` jest cienka:
endpointy pogrupowane tematycznie w ``src/api/routers/*`` i montowane tutaj. Współdzielone
zależności przekazujemy przez ``AppContext`` na ``app.state.ctx`` (patrz ``api/context.py``).

Struktura warstw i konwencje: docs/ARCHITEKTURA_KODU.md.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import random
import re
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from dataclasses import replace as dataclass_replace
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers, QueryParams
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.websockets import WebSocket, WebSocketDisconnect

from src import config
from src.api import presence
from src.api.accounts import DEFAULT_ACCOUNTS_PATH, SESSION_COOKIE, AccountStore
from src.api.actor import ACTOR_HEADER
from src.api.bot_runner import EXPECTED_SEQ_HEADER, BotOverride, BotRunner
from src.api.connection_manager import ConnectionManager
from src.api.context import (
    DEFAULT_TABLE_ID,
    MAP_META_KEY,
    SEATS_META_KEY,
    UNKNOWN_TABLE_DETAIL,
    AppContext,
    table_optional_request,
)
from src.api.demo_map import build_demo_grid
from src.api.lobby_discovery import LobbyDiscovery
from src.api.playtest_watch import REQUEST_BODY_LIMIT, RequestInfo, current_request
from src.api.routers import (
    accounts as accounts_routes,
)
from src.api.routers import (
    action_cards,
    agenda,
    audio,
    battle,
    board,
    boosts,
    bug_report,
    capacity,
    capture,
    chat,
    clock,
    components,
    decks,
    epilogue,
    exploration,
    faction_components,
    fleet_pool,
    flow,
    frontier_cards,
    game,
    history,
    hold,
    invasion,
    lab,
    lobby_milty,
    offers,
    planet_ability,
    player_undo,
    players,
    production,
    promises,
    promissory,
    reaction_pause,
    reaction_settings,
    records,
    relics,
    rules,
    setup,
    space_cannon,
    stations,
    status,
    strategy,
    tactical,
    technology,
    thunders_edge,
    transactions,
    window,
)
from src.api.routers import network as network_routes
from src.api.routers import (
    tables as tables_routes,
)
from src.api.saves import SaveManager
from src.api.seats import (
    SEAT_TOKEN_HEADER,
    TOKEN_QUERY,
    Identity,
    SeatRegistry,
    current_author,
    current_identity,
)
from src.api.state_service import StateService
from src.api.tables import (
    DEFAULT_CLOSE_TIMEOUT,
    TABLE_CLOSE_CODE,
    TableRegistry,
)
from src.core import card_hold, error_text
from src.core.actor import ActorError
from src.core.event_store import EventStore
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.models import BotConfig
from src.core.registry import StaticDataRegistry

log = logging.getLogger(__name__)

_LOOPBACK = {"127.0.0.1", "::1", "localhost", "::ffff:127.0.0.1", "testclient"}
_TABLE_HUB_PATH = re.compile(r"^/tables/([^/]+)(/|$)")
"""Hub routes naming their target table in the path (T-0835 attempt 2 item 6)."""
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_ACCOUNT_PATHS = re.compile(r"^/(account|admin|tables|lobby-hub)(/|$)")
"""Login/admin/hub routes (T-0832/T-0835): never under a game lock, never
capture-recorded, and table-independent (always resolved on the default table)."""


@dataclass(frozen=True)
class _TableAccess:
    """Table resolution result shared by HTTP and WebSocket (T-0834 item 1)."""

    ctx: AppContext | None
    identity: Identity | None = None
    token: str | None = None
    table_id: str | None = None
    denial: str | None = None
    """``"unauthorized"`` (401 / 4401) or ``"unknown"`` (404 / 4404), else ``None``."""


def _table_ctx_from_request(request: Request) -> AppContext | None:
    """The request's table context, or ``None`` for an unknown table id."""
    tables: TableRegistry | None = getattr(request.app.state, "tables", None)
    if tables is None:
        ctx: AppContext = request.app.state.ctx
        return ctx
    table = tables.entry(tables.request_table_id(request.headers, request.query_params))
    if table is None and table_optional_request(request.method, request.url.path):
        table = tables.default_table
    return None if table is None else table.ctx


def _middleware_ctx(request: Request) -> AppContext | None:
    """Request's table context; account/admin and static data stay table-independent."""
    if _ACCOUNT_PATHS.match(request.url.path) or table_optional_request(
        request.method, request.url.path
    ):
        tables: TableRegistry | None = getattr(request.app.state, "tables", None)
        if tables is not None:
            return tables.default_ctx
        ctx: AppContext = request.app.state.ctx
        return ctx
    return _table_ctx_from_request(request)


def _join_first_response() -> JSONResponse:
    return JSONResponse(
        status_code=401, content={"detail": "Join the game from the lobby first."}
    )


def _open_table(access: _TableAccess) -> AppContext | JSONResponse:
    """The table this request may use, or the refusal to answer with."""
    if access.denial == "unauthorized":
        return _join_first_response()
    if access.denial == "unknown" or access.ctx is None or access.ctx.closing:
        return _unknown_table_response()
    return access.ctx


def _unknown_table_response() -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": UNKNOWN_TABLE_DETAIL})


def _scope_table_ctx(scope: Scope) -> AppContext | None:
    """Table context for a raw ASGI scope (the request-capture middleware)."""
    app = scope["app"]
    tables: TableRegistry | None = getattr(app.state, "tables", None)
    if tables is None:
        ctx: AppContext = app.state.ctx
        return ctx
    headers = Headers(raw=scope.get("headers") or [])
    query = QueryParams(scope.get("query_string") or b"")
    table = tables.entry(tables.request_table_id(headers, query))
    if table is None:
        return tables.default_ctx
    return table.ctx


def _request_body(raw: bytes, *, truncated: bool) -> object:
    """Recorded request body: parsed JSON, raw text, ``None`` or a truncation marker (T-0757)."""
    text = raw.decode("utf-8", errors="replace")
    if truncated:
        return {"_truncated": True, "prefix": text}
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return text


class _PlaytestRequestCapture:
    """ASGI middleware: record the mutating request for playtest reports (T-0757).

    Only reads a body while a ``PlaytestWatch`` is installed. Records at most
    ``REQUEST_BODY_LIMIT`` bytes; replay buffers the messages read so far (bounded in practice
    by the server's chunk size), so the request body is never consumed.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] not in _MUTATING_METHODS
            or _ACCOUNT_PATHS.match(scope["path"])
        ):
            # /account/* and /admin/* bodies carry passwords and invite tokens:
            # they are never recorded into playtest reports (T-0832 attempt 2).
            await self.app(scope, receive, send)
            return
        ctx = _scope_table_ctx(scope)
        if ctx is None or not ctx.service.playtest_watch_active:
            await self.app(scope, receive, send)
            return
        buffered: list[Message] = []
        body = bytearray()
        truncated = False
        while True:
            message = await receive()
            buffered.append(message)
            if message["type"] == "http.request":
                chunk: bytes = message.get("body", b"")
                room = REQUEST_BODY_LIMIT - len(body)
                if len(chunk) > room:
                    body.extend(chunk[:room])
                    truncated = True
                    break
                body.extend(chunk)
                if not message.get("more_body", False):
                    break
            elif message["type"] == "http.disconnect":
                break
        info = RequestInfo(
            method=scope["method"],
            path=scope["path"],
            actor=current_author.get(),
            body=_request_body(bytes(body), truncated=truncated),
        )
        reset = current_request.set(info)
        index = 0

        async def replay_receive() -> Message:
            nonlocal index
            if index < len(buffered):
                message = buffered[index]
                index += 1
                return message
            return await receive()

        try:
            await self.app(scope, replay_receive, send)
        finally:
            current_request.reset(reset)


BODY_LIMIT = 1024 * 1024
"""Bytes of one request body (T-0895); a whole game state is far below this."""
BODY_TIMEOUT = 15.0
"""Seconds one request body may take to arrive."""
REPORT_BODY_LIMIT = 16 * 1024 * 1024
"""``POST /bug-report`` carries a screenshot. The largest real one was 3.45 MB at 2560x1311, so a
full 4K window is about 8.5 MB, 11.4 MB as base64."""
REPORT_BODY_TIMEOUT = 120.0
"""A screenshot over a slow home connection; nothing waits for it meanwhile."""
REFUSED_BODY_TIMEOUT = 5.0
"""Seconds the rest of a refused body is still received (and thrown away) before the connection is
closed. Closed at once, a client that is still sending gets a reset instead of the answer."""


class _BodyLimit:
    """ASGI middleware: receives the whole body, within a size and a time, BEFORE anything else.

    The routes read their body inside the game lock and without a login, so an endless one would
    fill the memory and a slow one would stop the table. Counted while it arrives: the declared
    ``Content-Length`` only refuses sooner. Bug reports are large, so only
    ``bug_report.REPORTS_AT_ONCE`` of them are in memory at the same time (T-0932).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self._reports = 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in _MUTATING_METHODS:
            await self.app(scope, receive, send)
            return
        report = scope["path"] == "/bug-report"
        limit = REPORT_BODY_LIMIT if report else BODY_LIMIT

        more = True

        async def refuse(status: int, detail: str) -> None:
            """The whole answer at once, then the end of the connection."""
            answer = JSONResponse(
                status_code=status, content={"detail": detail}, headers={"Connection": "close"}
            )
            await send(
                {
                    "type": "http.response.start",
                    "status": status,
                    "headers": answer.raw_headers,
                }
            )
            await send(
                {"type": "http.response.body", "body": bytes(answer.body), "more_body": True}
            )
            rest = more
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(REFUSED_BODY_TIMEOUT):
                    while rest:
                        rest = bool((await receive()).get("more_body", False))
            await send({"type": "http.response.body", "body": b""})

        too_large = f"This request is too large (the limit is {limit // 1024} KB)."
        declared = Headers(scope=scope).get("content-length", "")
        if declared.isdecimal() and int(declared) > limit:
            await refuse(413, too_large)
            return
        if report and self._reports >= bug_report.REPORTS_AT_ONCE:
            await refuse(429, bug_report.TOO_MANY_REPORTS)
            return
        # Only an accepted report holds a place, and not while the rest of a refused one drains.
        self._reports += report
        try:
            refusal = await self._receive(scope, receive, send, limit, report=report)
        finally:
            self._reports -= report
        if refusal is not None:
            status, more = refusal
            await refuse(
                status,
                too_large
                if status == 413
                else "This request took too long to arrive. Try again.",
            )

    async def _receive(
        self, scope: Scope, receive: Receive, send: Send, limit: int, *, report: bool
    ) -> tuple[int, bool] | None:
        """The body, then the app. A body that is too large or too slow: the status to refuse it
        with, and whether more of it is still to come."""
        more = True
        chunks = bytearray()
        try:
            async with asyncio.timeout(REPORT_BODY_TIMEOUT if report else BODY_TIMEOUT):
                while more and len(chunks) <= limit:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return None  # the client is gone and nothing has happened yet
                    chunks += message.get("body", b"")
                    more = message.get("more_body", False)
        except TimeoutError:
            return 408, more
        if len(chunks) > limit:
            return 413, more
        whole: Message | None = {"type": "http.request", "body": bytes(chunks), "more_body": False}
        del chunks

        async def replay() -> Message:
            nonlocal whole
            if whole is None:
                return await receive()
            message, whole = whole, None
            return message

        await self.app(scope, replay, send)
        return None


def _is_local(forwarded_for: str | None, client: object) -> bool:
    """Czy żądanie pochodzi z komputera hosta (RULES.md 44.6).

    Przez proxy Vite (``xfwd``) liczy się OSTATNI wpis ``X-Forwarded-For`` — dopisany przez
    proxy adres rzeczywistego klienta (wcześniejsze wpisy klient mógłby podrobić). Bez
    nagłówka: adres połączenia. ``testclient`` = klient testów FastAPI (zawsze lokalny).
    """
    if forwarded_for:
        peer = forwarded_for.split(",")[-1].strip()
    else:
        peer = str(getattr(client, "host", "") or "")
    return peer in _LOOPBACK or peer.startswith("127.")


class _AssetFiles(StaticFiles):
    """``/static`` without the local sound candidates (T-0884): licensed audio that may not be
    passed on as files. The check runs on the real path, so no spelling of the URL (encoded
    characters, ``..``, upper case, a Windows short name) gets around it."""

    def __init__(self, directory: Path) -> None:
        super().__init__(directory=directory)
        self._private = os.path.realpath(directory / "extra" / "sfx" / "ui_candidates")

    def lookup_path(self, path: str) -> tuple[str, os.stat_result | None]:
        full_path, stat_result = super().lookup_path(path)
        if Path(full_path).is_relative_to(self._private):
            return "", None
        return full_path, stat_result


def _restore_grid(store: EventStore) -> HexGrid | None:
    """Mapa zapisanej partii (``AppContext.set_map``); ``None`` = brak zapisu albo błędny zapis."""
    raw = store.get_meta(MAP_META_KEY)
    if not raw:
        return None
    try:
        grid = HexGrid.from_placements(json.loads(raw))
    except (ValueError, KeyError, TypeError):
        return None
    return grid if grid.positions else None


def create_app(
    *,
    registry: StaticDataRegistry | None = None,
    store: EventStore | None = None,
    initial_state: GameState | None = None,
    now: Callable[[], float] | None = None,
    network: bool = False,
    public: bool = False,
    host_token: str | None = None,
    saves_dir: Path | None = None,
    accounts_path: Path | str | None = None,
    bug_reports_dir: Path | None = None,
    lab_dir: Path | None = None,
    bots: bool = False,
    bot_override: BotOverride | None = None,
    bot_config: BotConfig | None = None,
    milty_rng: Callable[[], random.Random] | None = None,
    discovery_port: int | None = None,
    public_port: int = 8000,
    release: bool = False,
    close_timeout: float = DEFAULT_CLOSE_TIMEOUT,
) -> FastAPI:
    """Fabryka aplikacji FastAPI (wstrzykiwalna dla testów).

    Args:
        registry: Rejestr statycznych danych (domyślnie ładowany z assetów).
        store: Magazyn historii (domyślnie SQLite w pamięci).
        initial_state: Stan początkowy (domyślnie pusty ``GameState``).
        now: Źródło czasu (s UNIX) dla zegara szachowego (domyślnie ``time.time``).
        network: Tryb gry sieciowej (RULES.md 44.2): każde żądanie wymaga tokenu miejsca.
        public: Public mode (behind a tunnel, T-0831): loopback is never the host, every
            tokenless request is treated as remote; implies ``network``.
        host_token: Stały token hosta (domyślnie losowy; ``seats.host_token`` po starcie).
        saves_dir: Katalog zapisów (nowa gra = nowy plik, „Load game"); ``None`` = wyłączone.
        accounts_path: SQLite account store (T-0832); default
            ``saves_dir/accounts.sqlite`` (outside the ``*.db`` save glob, same file the
            ``create-admin`` CLI uses) when a saves dir is set, else in-memory.
        bug_reports_dir: Katalog zgłoszeń „Report bug" (na dysku hosta); ``None`` = wyłączone.
        lab_dir: Card lab (T-0281): saves frozen at the "component is usable" moment plus their
            ``index.json``; default ``fuzz_reports/lab`` (git-ignored).
        bots: Boty grają same (``api/bot_runner``, RULES.md 65.7); testy sterują botami ręcznie.
        bot_override: Boty grają wybranym algorytmem (``--bot greedy``): każdy poziom trudności,
            tryb ``process``, parametry z linii poleceń. Plik konfiguracji zostaje bez zmian.
        bot_config: The effective bot settings of this server process (default: the registry's
            ``engine_config.json``). Tests pass an ``inline`` copy, so their bot games never start
            a worker process pool; a live game keeps the file's ``process``.
        milty_rng: Server-side RNG factory for the Milty draft order and bot turns
            (T-0534 attempt 2; default system entropy). Tests inject a seeded one.
        discovery_port: UDP port lobby discovery (RULES.md 44.5b); ``None`` (default,
            every test) = no UDP at all. Ignored in public mode: nothing to find on the LAN.
        public_port: HTTP port advertised in discovery replies (the address guests use).
        release: Shipped bundle mode (``packaging/launcher.py``): the API explorer
            (``/docs``, ``/redoc``, ``/openapi.json``) is not exposed. Development (default)
            keeps it.
        close_timeout: Bounded timeout shared by the game-lock wait and the in-flight HTTP
            drain when closing/stopping a table (T-0834); on timeout the table id is logged,
            sockets close and the store stays open.
    """
    reg = registry if registry is not None else StaticDataRegistry()
    now_fn = now or time.time
    event_store = store if store is not None else EventStore()
    manager = ConnectionManager()
    service = StateService(event_store, manager, initial_state=initial_state, now=now_fn)
    # Accounts (T-0832): login identity only — seat tokens stay the in-game layer.
    # The server entry point passes ``saves_dir``, so the store lands in
    # ``saves/accounts.sqlite`` and survives a restart; tests inject a temp path.
    account_store = AccountStore(
        accounts_path
        if accounts_path is not None
        else (saves_dir / DEFAULT_ACCOUNTS_PATH.name if saves_dir is not None else ":memory:"),
        now=service.now,
    )

    # Miejsca przy stole / lobby — wznowione z pliku partii (RULES.md 44.4). Zapis idzie przez
    # serwis, bo bieżący plik partii zmienia się w trakcie (nowa gra, „Load game").
    seats = SeatRegistry(
        network=network or public,
        public=public,
        host_token=host_token,
        saved=event_store.get_meta(SEATS_META_KEY),
        persist=lambda raw: service.set_meta(SEATS_META_KEY, raw),
        now=service.now,  # one clock for resolve/load/watch expiry (T-0512 attempt 2)
        game_in_progress=bool(service.current_state().players),
        invalid_account_ids=account_store.invalid_account_ids,
    )
    demo_grid = _restore_grid(event_store) or build_demo_grid(reg)

    def restore_grid(saved: EventStore) -> HexGrid:
        """The table's saved map, or the demo grid before the game has one."""
        return _restore_grid(saved) or build_demo_grid(reg)

    # The bot settings of this server process, BEFORE any per-variant registry exists: the
    # command line's overlay (``--bot``) or the file's config. Both the runner and ``/game/new``
    # read this one value, so a game with variant modules gets the same autonomy and weights.
    bot_config = bot_config if bot_config is not None else reg.engine_config.bot
    if bot_override is not None:
        bot_config = bot_override.apply(bot_config)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        tables = app.state.tables
        discovery = app.state.ctx.discovery
        await tables.start()
        # Lobby browser (RULES.md 44.5b): answer UDP queries while the server runs.
        if discovery is not None:
            discovery.start()
        try:
            yield
        finally:
            if discovery is not None:
                discovery.stop()
            await tables.stop()
            # Outstanding metadata drops (attempt 3 item 1): no 200 may be
            # followed by a resurrected row after a shutdown.
            await app.state.hub.drain_drops()
            account_store.close()

    app = FastAPI(
        title="Custodian Engine API",
        version="0.1.0",
        lifespan=lifespan,
        # The player's build is a finished product: no API explorer to stumble into.
        docs_url=None if release else "/docs",
        redoc_url=None if release else "/redoc",
        openapi_url=None if release else "/openapi.json",
    )
    tables = TableRegistry(
        app,
        registry=reg,
        accounts=account_store,
        now=now_fn,
        restore_grid=restore_grid,
        bot_config=bot_config,
        bots=bots,
        network=network,
        public=public,
        host_token=host_token,
        saves_root=saves_dir,
        bug_reports_dir=bug_reports_dir,
        lab_dir=lab_dir,
        milty_rng=milty_rng,
        close_timeout=close_timeout,
        invalid_account_ids=account_store.invalid_account_ids,
    )
    app.state.tables = tables

    async def _resolve_access(
        headers: Mapping[str, str],
        query_params: Mapping[str, str],
        cookies: Mapping[str, str],
        *,
        is_account: bool,
        local: bool,
        optional_table: bool,
    ) -> _TableAccess:
        """One gate for HTTP and WebSocket: table id, account session, seat identity.

        Public mode: an unknown table is indistinguishable from a known table without a
        valid credential (``unauthorized``); a valid account session may get ``unknown``.
        Public static data paths/OPTIONS ignore the table id (``optional_table``); account
        paths always use the default table (T-0832/T-0834).
        """
        token = headers.get(SEAT_TOKEN_HEADER) or query_params.get(TOKEN_QUERY)
        session_cookie = cookies.get(SESSION_COOKIE, "")
        account = (
            await asyncio.to_thread(account_store.resolve_session, session_cookie)
            if session_cookie
            else None
        )
        if is_account or optional_table:
            explicit = None if is_account else tables.request_table_id(headers, query_params)
            table = tables.default_table if explicit is None else tables.entry(explicit)
            if table is None:
                table = tables.default_table
            gate_id: str | None = None
        else:
            table_id = tables.request_table_id(headers, query_params)
            gate_id = table_id
            table = tables.entry(table_id)
            if table is None:
                if public and account is None:
                    return _TableAccess(None, None, token, table_id, "unauthorized")
                return _TableAccess(None, None, token, table_id, "unknown")
        ctx = table.ctx
        table_seats = ctx.seats
        # Hub/account (and optional-static) paths resolve on the DEFAULT table:
        # never prune/persist its seats from those requests (attempt 4 item 3).
        identity = table_seats.resolve(
            token, local=local, prune=not (is_account or optional_table)
        )
        login = account.id if account is not None else None
        if identity is not None and (
            identity.needs_login_of(login)
            or (login is not None and identity.account_id not in (None, login))
        ):
            # Somebody else's seat (T-0884), or an account's seat without its login (T-0932):
            # the token counts for nothing here, the login stays. A seat without an account
            # (LAN, invite link) is not affected.
            token = None
            identity = table_seats.resolve(None, local=local, prune=False)
        raw_identity = identity  # seat/host token only, before any account layering
        # Account session (T-0832): a login identity layered ON the seat identity — a
        # seat token still decides the player, the account adds who is logged in. In
        # public/network mode an account alone is a seatless lobby identity, an admin
        # too: `admin` never means `host` (T-0921). Local play stays login-free.
        # `login_account_id` records the cookie login specifically (attempt 2): a
        # seat token merely linked to an account sets `account_id` (severing /
        # presence) but is NOT a login.
        if account is not None:
            if identity is None and table_seats.network:
                identity = Identity(
                    network=True,
                    account_id=account.id,
                    login_account_id=account.id,
                    admin=account.is_admin,
                )
            elif identity is not None:
                identity = dataclass_replace(
                    identity,
                    account_id=account.id,
                    login_account_id=account.id,
                    admin=account.is_admin,
                )
        if gate_id is not None:
            # Private-table gate (T-0835 attempt 2): ONE shared check for every
            # HTTP route and /ws. Allowed: creator/host/invited/admin accounts
            # (session) and holders of a valid seat/host/bot token of THIS table.
            # Anyone else gets exactly the unknown-table answer — in public mode
            # a caller with no valid credential at all still gets `unauthorized`,
            # so private and missing tables stay indistinguishable there too.
            # Lookup order (attempt 3 item 4): a seat/host/bot token grants access
            # WITHOUT touching the accounts DB; an in-memory public visibility
            # does too. Only a private table with a session account (or an
            # unknown-to-memory table) needs the DB read.
            seat_ok = raw_identity is not None and (
                raw_identity.bot
                or raw_identity.host
                or raw_identity.player_id is not None
                or raw_identity.member_id is not None
            )
            if not seat_ok:
                visibility = tables.table_visibility(gate_id)
                meta = None
                if visibility is None:
                    meta = await asyncio.to_thread(account_store.get_table, gate_id)
                    visibility = meta.visibility if meta is not None else None
                if visibility == "private":
                    if account is None:
                        if public and raw_identity is None:
                            return _TableAccess(ctx, None, token, gate_id, "unauthorized")
                        return _TableAccess(None, None, token, gate_id, "unknown")
                    if meta is None:
                        meta = await asyncio.to_thread(account_store.get_table, gate_id)
                    if meta is None or not meta.visible_to(
                        account.id, is_admin=account.is_admin
                    ):
                        return _TableAccess(None, None, token, gate_id, "unknown")
        if (
            account is not None
            and gate_id is not None
            and identity is not None
            and not identity.spectator
            and tables.table_host(gate_id) == account.id
        ):
            # The table's host account (T-0835) carries seat-layer host rights on
            # its own table, like the host token does — creator first, handed over
            # on leave before the start.
            identity = dataclass_replace(identity, host=True)
        if public and gate_id is not None and identity is None:
            return _TableAccess(ctx, None, token, gate_id, "unauthorized")
        return _TableAccess(ctx, identity, token, gate_id)

    async def _access_for(request: Request) -> _TableAccess:
        cached: _TableAccess | None = getattr(request.state, "table_access", None)
        if cached is not None:
            return cached
        path = request.url.path
        access = await _resolve_access(
            request.headers,
            request.query_params,
            request.cookies,
            is_account=bool(_ACCOUNT_PATHS.match(path)),
            local=not public
            and _is_local(request.headers.get("x-forwarded-for"), request.client),
            optional_table=table_optional_request(request.method, path),
        )
        request.state.table_access = access
        return access

    # SĘDZIA (RULES.md 29): każda nielegalna akcja w ``core`` to ``ValueError``. Routery mapują
    # go na 422 lokalnie; ta siatka bezpieczeństwa robi to samo dla endpointów, które pominęły
    # własny ``try`` (np. God-Mode) — gracz dostaje czytelny powód zamiast HTTP 500.
    @app.exception_handler(ValueError)
    async def _value_error_as_422(_request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    # Autoryzacja aktora (RULES.md 44.1a): ``core/actor.ActorError`` to nie błąd reguł, tylko
    # „nie ty decydujesz" → 403. Jest ``PermissionError``, więc ``except ValueError`` go nie łapią.
    @app.exception_handler(ActorError)
    async def _actor_error_as_403(_request: Request, exc: ActorError) -> JSONResponse:
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    # Błędy walidacji żądania (Pydantic) to lista obiektów - gracz dostaje jedno czytelne zdanie.
    @app.exception_handler(RequestValidationError)
    async def _validation_error_as_422(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": error_text.flatten_validation_errors(exc.errors())},
        )

    # Czytelne błędy: w każdej odpowiedzi 4xx z tekstowym ``detail`` id graczy (p1, p2) zamieniamy
    # na „Frakcja (kolor)". Jedno miejsce, kontrakt kontrakt ``detail: string`` bez zmian.
    @app.middleware("http")
    async def _humanize_error_detail(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        # Hub/account errors carry no player ids, and binding the default
        # context here would load its full state on the loop (attempt 3 item 3).
        if _ACCOUNT_PATHS.match(request.url.path):
            return response
        if response.status_code not in (403, 422) or not response.headers.get(
            "content-type", ""
        ).startswith("application/json"):
            return response
        body = b"".join([chunk async for chunk in response.body_iterator])  # type: ignore[attr-defined]
        headers = {k: v for k, v in response.headers.items() if k.lower() != "content-length"}
        try:
            payload = json.loads(body)
            detail = payload.get("detail") if isinstance(payload, dict) else None
            if isinstance(detail, str):
                ctx = _middleware_ctx(request)
                if ctx is not None:
                    ctx.bind_current_context()
                    payload["detail"] = error_text.humanize(
                        detail, ctx.service.current_state(), ctx.registry
                    )
                    body = json.dumps(payload).encode()
        except (ValueError, AttributeError):
            pass  # nie-JSON albo brak kontekstu gry - oddajemy oryginał
        return Response(
            content=body, status_code=response.status_code, headers=headers,
            media_type="application/json",
        )

    # Bez tokenu w trybie sieciowym wolno pobrać tylko dane statyczne (assety, reguły, frakcje,
    # komponenty) i ``/network/me`` (front sprawdza, czy to gra sieciowa) — nic ze stanu gry.
    # Lobby otwarte: anonim może zobaczyć lobby i do niego dołączyć (dostaje token członka).
    _lobby_paths = re.compile(r"^/lobby(/join|/watch)?$")
    _public_paths = re.compile(
        r"^/(static|components|rules|factions|engine/config|timing-specs|network/me|audio/manifest"
        r"|account|lobbies|tables|lobby-hub|docs|redoc|openapi\.json)(/|$)"
    )

    # Okno hold-play (RULES.md 53.6): gdy zagrana karta czeka na Sabotage, reszta gry stoi - akcje
    # graczy (POST) poza zagraniem karty / pasem / zwolnieniem, God-Mode i Undo/Redo dają 422.
    # ``faction-component/play``: komponent anulujący kartę (Instinct Training, RULES.md 62.9) -
    # resztę komponentów w trakcie okna odrzuca ``core`` (``faction_components``).
    _held_allowed = re.compile(
        r"(^|/)(action-card|reaction-settings|god-mode|undo|redo|history|game/new|map/load|state|pause"
        r"|resume|faction-component/play|boosts/settings|boosts/watch)(/|$)"
    )
    # Routes that are NOT a move in the game (chat, bug report, lobby, seats, saves, lab): never
    # blocked by an open hold-play window (H10 - the allowlist used to cut them off for the whole
    # Sabotage). Loading a save (the lab included, T-0281) replaces the WHOLE game file, like
    # "Load game" - a table operation, not a player's move inside an open window. The rest is
    # still gated by ``_held_allowed``.
    _never_blocked = re.compile(
        r"^/(chat|bug-report|lobby|network|saves|lab|account|admin|tables|lobby-hub)(/|$)"
    )

    @app.middleware("http")
    async def _block_during_held_play(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if (
            request.method == "POST"
            and not _never_blocked.search(request.url.path)
            and not _held_allowed.search(request.url.path)
        ):
            ctx = _middleware_ctx(request)
            if ctx is None:
                return _unknown_table_response()
            ctx.bind_current_context()
            # A window whose fixed time is up was already resolved by ``settle_due`` inside the
            # game lock (RULES.md 54.11): what is left here is a live window -> refuse the action.
            if ctx.service.current_state().held_play is not None:
                return JSONResponse(
                    status_code=422, content={"detail": card_hold.HELD_BLOCK_MESSAGE}
                )
        return await call_next(request)

    # Playtest request capture (T-0757): registered here so, by Starlette's stacking (last added =
    # outermost), it runs just INSIDE ``_seat_identity`` (actor from ``current_author``, set below)
    # and inside ``_game_lock`` (after ``settle_due``); server-initiated presence/settle commits
    # happen outside its ContextVar scope and record ``request.json = null``.
    app.add_middleware(_PlaytestRequestCapture)

    # Pauza ochronna, hold-play i wygasłe boosty (RULES.md 54.10-54.15): zegar serwera dosiada je
    # RAZ (``StateService.settle_due``), wewnątrz locka gry i PRZED walidacją żądania - patrz
    # ``_game_lock``. Dzięki temu 403/422/404 nie tworzą migawek, a niespójny stan nie daje 500.

    # Tożsamość (RULES.md 44.2): token miejsca → ``request.state.identity`` + ``current_identity``
    # (z niej ``StateService.envelope`` rzutuje stan). Middleware dodany PO hold-play, więc działa
    # PRZED nim (Starlette: ostatni dodany = zewnętrzny). Tryb lokalny: zawsze ``LOCAL``.
    @app.middleware("http")
    async def _seat_identity(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        path = request.url.path
        access = await _access_for(request)
        ctx = _open_table(access)
        if isinstance(ctx, JSONResponse):
            return ctx
        # In-flight counting on the TARGET table for hub routes (attempt 2
        # item 6): /tables/{id}/* resolves on the default table for identity,
        # but a close of the target must drain these handlers, never close the
        # store under them. The collection GET /tables reads every table, so it
        # counts on all of them. close_soon() from such a handler still cannot
        # deadlock: the background close waits for this very count to drain.
        counting: list[AppContext] = [ctx]
        hub_match = _TABLE_HUB_PATH.match(path)
        if hub_match is not None:
            # Pending-close tables count too (attempt 4 item 1): a handler for a
            # draining table is exactly what close() must wait for.
            target = tables.entry(hub_match.group(1)) or tables.pending_close(
                hub_match.group(1)
            )
            if target is not None:
                counting = [target.ctx]
        elif path == "/tables":
            counting = [
                entry.ctx
                for entry in (tables.entry(tid) for tid in tables.ids())
                if entry is not None
            ] or [ctx]
        for counting_ctx in counting:
            counting_ctx.begin_request()
        try:
            # Hub/account routes never touch game state: binding the default
            # table's core context here would load its full state JSON on the
            # loop through the registry property (attempt 3 item 3).
            if not _ACCOUNT_PATHS.match(path):
                ctx.bind_current_context()
            table_seats = ctx.seats
            identity = access.identity
            if identity is None:
                lobby_public = table_seats.network and _lobby_paths.search(path)
                if request.method == "OPTIONS" or _public_paths.search(path) or lobby_public:
                    identity = Identity(network=True)  # anonim: tylko dane jawne / dołączenie
                elif table_seats.network:
                    return _join_first_response()
                else:
                    return JSONResponse(
                        status_code=403,
                        content={
                            "detail": "This server is not hosting a network game right now."
                        },
                    )
            request.state.identity = identity
            reset = current_identity.set(identity)
            # Autor kroku historii (Undo gracza, RULES.md 44.7): jak ``actor.get_actor``.
            if identity.network and not identity.bot:
                author = identity.player_id
            else:
                author = (request.headers.get(ACTOR_HEADER) or "").strip() or None
            reset_author = current_author.set(author)
            try:
                response = await call_next(request)
                return response
            finally:
                current_author.reset(reset_author)
                current_identity.reset(reset)
        finally:
            for counting_ctx in counting:
                counting_ctx.end_request()

    # N4 — per-game lock: serializuje mutujące żądania HTTP (POST/PUT/PATCH/DELETE), także
    # mutacje w middleware (``_seat_identity``, ``_expire_reaction_pause``, held-play).
    # Zapobiega wyścigowi człowiek ↔ bot: żądanie bota czeka na lock, a pod lockiem middleware
    # porównuje jego ``X-Expected-Seq`` z bieżącym ``state_seq`` i odrzuca nieaktualny ruch
    # (409), zanim trasa zdąży go zapisać (``BotRunner.step`` liczy wtedy od nowa).
    # GET i WebSocket nie mutują stanu → nie blokowane.
    @app.middleware("http")
    async def _game_lock(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # /account/* and /admin/* (T-0832) mutate only the account store: they run
        # outside the game lock (no settle, no seq check), so scrypt-paced account
        # traffic never queues behind — or blocks — game moves.
        if request.method in _MUTATING_METHODS and not _ACCOUNT_PATHS.match(request.url.path):
            ctx = _open_table(await _access_for(request))
            if isinstance(ctx, JSONResponse):
                return ctx
            path = request.url.path
            # Zegar serwera: hold-play, pauza ochronna i boosty po czasie (RULES.md 54.10-54.15)
            # dosiadają TERAZ, raz, pod lockiem i przed walidacją żądania. ``settle_due`` sam
            # pomija niespójny stan, więc błąd dosiedzenia nie zamienia żądania w HTTP 500.
            # Trasy obsługujące okno same (release/pas/Sabotage) dostają okno jeszcze otwarte.
            settles_window = not _held_allowed.search(path) and not _never_blocked.search(path)
            # Broadcast dopiero po zwolnieniu locka (H10), także po błędzie.
            async with ctx.service.broadcasts_after(ctx.game_lock):
                if ctx.closing:
                    # Table closed while this request waited for its lock (T-0834).
                    return _unknown_table_response()
                # Who asks NOW (T-0932): the person may have lost the seat or the host's
                # rights while this request waited. The route reads the same new answer.
                request.state.table_access = None
                access = await _access_for(request)
                table_now = _open_table(access)
                if isinstance(table_now, JSONResponse):
                    return table_now
                if table_now is not ctx:
                    return _unknown_table_response()
                # Bind this table's registry/grid before settle_due and the route (T-0833).
                ctx.bind_current_context()
                # Freeze refusal FIRST (65.10, T-0840 attempt 3): a bot request arriving
                # while nobody is connected changes nothing — no settle_due, no takeover
                # settle, no seq movement. Its OWN status (423, unused by any route) lets
                # the runner tell "frozen" from a stale seq at once, with no re-ask: the
                # person may already be back by the time it looks again.
                bot_forbidden = (
                    access.identity is not None
                    and access.identity.bot
                    and ctx.seat_takeover.bot_must_wait(ctx, ctx.service.current_state())
                )
                if bot_forbidden:
                    response: Response = JSONResponse(
                        status_code=423,
                        content={
                            "detail": (
                                "The game is frozen while nobody is connected; "
                                "recompute the move."
                            )
                        },
                    )
                else:
                    settled = ctx.service.settle_due(
                        ctx.service.now(),
                        ctx.registry,
                        hold=settles_window,
                        pause=not path.endswith("/reaction-pause/release"),
                    )
                    if settled is not None:
                        # Announced here (T-0895): the route below may refuse the request, and
                        # a released card may have changed the board.
                        await ctx.service.broadcast()
                        await ctx.broadcast_map()
                    # Disconnect hand-over (RULES 65.10): due covers/returns settle here too,
                    # under the same lock and before the request (and its seq check) runs. The
                    # switch announces itself at its commit, so the flush below reaches
                    # everybody even when this request then ends in 4xx/409.
                    await ctx.seat_takeover.settle(ctx, ctx.service.now())
                    expected_seq = request.headers.get(EXPECTED_SEQ_HEADER)
                    if expected_seq is not None and expected_seq != str(
                        ctx.service.current_seq()
                    ):
                        response = JSONResponse(
                            status_code=409,
                            content={"detail": "The game changed; recompute the move."},
                        )
                    else:
                        response = await call_next(request)
            return response
        return await call_next(request)

    # CORS: dev-serwer Vite (5173) łączy się z backendem (8000).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Współdzielony kontekst dla routerów (current_grid podmieniany przy load/new game).
    ctx = AppContext(
        service=service,
        manager=manager,
        registry=reg,
        current_grid=demo_grid,
        seats=seats,
        saves=SaveManager(saves_dir) if saves_dir is not None else None,
        restore_grid=restore_grid,
        bug_reports_dir=bug_reports_dir,
        bot_config=bot_config,
        lab_dir=lab_dir,
        milty_rng=milty_rng,
        content_registries=tables.content_registries,
        content_cache_lock=tables.content_cache_lock,
    )
    app.state.ctx = ctx
    tables.register_default(ctx, store=event_store)
    # Persisted tables come back at startup (T-0835), each on its own save; one
    # missing/corrupt save is logged and skipped inside reopen_persisted.
    tables.reopen_persisted(
        account_store.list_tables(), forget=account_store.delete_table
    )
    app.state.accounts = account_store
    app.state.hub = tables_routes.HubState(now_fn)
    app.state.public = public
    # UDP lobby discovery (RULES.md 44.5b): only when a port was given (never in tests).
    # ``own_ad`` reads the seat registry lazily, so replies always describe the live lobby.
    if discovery_port is not None and not public:
        ctx.discovery = LobbyDiscovery(
            server_id=ctx.server_id,
            http_port=public_port,
            ad=lambda: network_routes.own_ad(ctx),
            listed=lambda: seats.listed,
            port=discovery_port,
        )
    # Zmiana miejsc (obrót linku, kick, nowe lobby, start gry, wczytanie zapisu) unieważnia
    # tożsamości otwartych socketów; ``revalidate`` zamyka je 4401 (RULES.md 44.2).
    manager.set_resolver(seats.resolve)
    seats.on_change = manager.mark_stale
    # Zgodność ze starszymi testami/diagnostyką odwołującymi się do app.state.*.
    app.state.service = service
    app.state.manager = manager
    app.state.registry = reg
    app.state.demo_grid = demo_grid
    app.state.bot_runner = None
    if bots:
        runner = BotRunner(app, ctx, ctx.bot_config, table_id=DEFAULT_TABLE_ID)
        service.add_listener(runner.notify)
        tables.set_runner(DEFAULT_TABLE_ID, runner)
        app.state.bot_runner = runner

    # Routery tematyczne (ARCHITEKTURA_KODU.md §4).
    app.include_router(game.router)
    app.include_router(board.router)
    app.include_router(players.router)
    app.include_router(flow.router)
    app.include_router(setup.router)
    app.include_router(status.router)
    app.include_router(status.objectives_router)
    app.include_router(agenda.router)
    app.include_router(epilogue.router)
    app.include_router(clock.router)
    app.include_router(strategy.router)
    app.include_router(history.router)
    app.include_router(tactical.router)
    app.include_router(space_cannon.router)
    app.include_router(battle.router)
    app.include_router(capacity.router)
    app.include_router(capture.router)
    app.include_router(stations.router)
    app.include_router(fleet_pool.router)
    app.include_router(invasion.router)
    app.include_router(exploration.router)
    app.include_router(thunders_edge.router)
    app.include_router(decks.router)
    app.include_router(production.router)
    app.include_router(transactions.router)
    app.include_router(chat.router)
    app.include_router(promises.router)
    app.include_router(window.router)
    app.include_router(reaction_pause.router)
    app.include_router(reaction_settings.router)
    app.include_router(boosts.router)
    app.include_router(rules.router)
    app.include_router(components.router)
    app.include_router(action_cards.router)
    app.include_router(relics.router)
    app.include_router(planet_ability.router)
    app.include_router(faction_components.router)
    app.include_router(promissory.router)
    app.include_router(frontier_cards.router)
    app.include_router(hold.router)
    app.include_router(player_undo.router)
    app.include_router(offers.router)
    app.include_router(technology.router)
    app.include_router(accounts_routes.router)
    app.include_router(tables_routes.router)
    app.include_router(records.router)
    app.include_router(network_routes.router)
    app.include_router(lobby_milty.router)
    app.include_router(bug_report.router)
    app.include_router(lab.router)
    app.include_router(audio.router)

    # Rewalidacja socketów po zmianie rejestru miejsc (RULES.md 44.2). Ten middleware jest
    # dodany jako ostatni, więc działa już PO zapisaniu tokenów przez route — obrócony link,
    # wyrzucony członek i wczytany zapis zamykają stare sockety kodem 4401.
    _sever_account = re.compile(
        r"^/admin/accounts/(\d+)(/block|/reset-password)?$"
    )

    @app.middleware("http")
    async def _revalidate_sockets(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        sever = _sever_account.match(request.url.path)
        is_sever_call = sever is not None and (
            (sever.group(2) in ("/block", "/reset-password") and request.method == "POST")
            or (sever.group(2) is None and request.method == "DELETE")
        )
        response = await call_next(request)
        # Account severing (T-0832 carry-over, T-0835): a successful block, delete
        # or password reset kills the account's seat tokens and live sockets at
        # every table before this response reaches the client.
        if is_sever_call and sever is not None and 200 <= response.status_code < 300:
            await tables_routes.sever_account_everywhere(app, int(sever.group(1)))
        # Account/hub paths resolve on the default table but must not bind it
        # (full-state load on the loop, attempt 3 item 3); their handlers
        # revalidate the target table's manager themselves.
        if _ACCOUNT_PATHS.match(request.url.path):
            return response
        ctx = _middleware_ctx(request)
        if ctx is not None:
            ctx.bind_current_context()
            await ctx.manager.revalidate_if_stale()
        return response

    # Last added = outermost: before every lock, login and route (T-0895).
    app.add_middleware(_BodyLimit)

    @app.websocket("/ws")
    async def ws_state(websocket: WebSocket) -> None:
        # Gra sieciowa: token w ``?token=`` (przeglądarka nie ustawi nagłówka WebSocketu).
        local = not public and _is_local(
            websocket.headers.get("x-forwarded-for"), websocket.client
        )

        async def who() -> _TableAccess:
            return await _resolve_access(
                websocket.headers,
                websocket.query_params,
                websocket.cookies,
                is_account=False,
                local=local,
                optional_table=False,
            )

        access = await who()
        if access.denial == "unknown":
            # Unknown table: a clean application close (accept first, like 4401).
            await websocket.accept()
            await websocket.close(code=TABLE_CLOSE_CODE)
            return
        table_ctx = access.ctx
        identity = access.identity
        token = access.token
        if (
            access.denial == "unauthorized"
            or table_ctx is None
            or identity is None
        ):
            # Accept first: a close before accept is an HTTP handshake failure
            # (the browser then sees 1006, not the 4401 backoff code).
            await websocket.accept()
            await websocket.close(code=4401)
            return
        if table_ctx.closing:
            # The table started closing between resolution and connect (T-0834
            # item 4): a clean application close, never an unhandled error.
            await websocket.accept()
            await websocket.close(code=TABLE_CLOSE_CODE)
            return
        hub = getattr(app.state, "hub", None)
        if hub is not None and identity.account_id is not None:
            hub.touch(identity.account_id)
        table_ctx.bind_current_context()
        manager = table_ctx.manager
        service = table_ctx.service
        limiter = presence.RateLimit()
        # The seat whose pointer this socket put on the table: its disconnect must clear it
        # (RULES.md 44.8). Kept here, because a dropped client is no longer in the manager.
        announced: str | None = None
        try:
            await manager.connect(
                websocket, identity, token=token if identity.network else None, local=local
            )
            table_ctx.bind_current_context()
            if table_ctx.closing:
                # The close began while accept() was in flight, after the
                # closing check above: this socket registered too late for
                # the close's close_all. Drop it (4404) before any envelope
                # is sent or the (now closed) store is touched (T-0871).
                manager.disconnect(websocket)
                with contextlib.suppress(Exception):
                    await websocket.close(code=TABLE_CLOSE_CODE)
                return
            # Ask again who this is (T-0932): a removal that finished while accept() was in
            # flight has not seen this socket. From here on the manager knows it, so a later
            # one closes it. By the login too, which the manager cannot check.
            access = await who()
            if manager.identity_of(websocket) is None or access.identity is None:
                manager.disconnect(websocket)
                with contextlib.suppress(Exception):
                    await websocket.close(code=4401)
                return
            identity, token = access.identity, access.token
            manager.register(
                websocket, identity, token=token if identity.network else None, local=local
            )
            # Disconnect hand-over (RULES 65.10): presence is read from the manager, this
            # socket included — a covered seat is returned at once, before its first envelope.
            # The settle revalidated before its lock wait; a rotation may have landed DURING
            # that wait, so revalidate once more, directly before the identity is read: the
            # envelope speaks for the identity this socket has NOW, and a revoked link gets
            # the clean 4401 instead of one full envelope of its old seat.
            await table_ctx.seat_takeover.settle_async(table_ctx)
            await manager.revalidate_if_stale()
            live_identity = manager.identity_of(websocket)
            if live_identity is None:
                with contextlib.suppress(Exception):
                    await websocket.close(code=4401)
                return
            await websocket.send_json(service.envelope(live_identity).model_dump(mode="json"))
            while True:
                # Klient nie wysyła komend w tym bloku poza wskazaniem kursora (RULES.md 44.8).
                message = presence.parse(await websocket.receive_text())
                if message is None:
                    continue  # invalid input is ignored, the socket stays open
                if hub is not None and identity.account_id is not None:
                    hub.touch(identity.account_id)
                # The seat comes from the connection as it is NOW (token rotated / seat moved).
                await manager.revalidate_if_stale()
                sender = manager.identity_of(websocket)
                if sender is None or sender.player_id is None:
                    continue  # spectator, lobby member without a seat, local play
                if not limiter.allow(time.monotonic(), free=message.pointer is None):
                    continue  # over the limit; "pointer": null always passes
                announced = sender.player_id if message.pointer is not None else None
                await manager.relay(websocket, message.payload(sender.player_id))
        except WebSocketDisconnect:
            pass
        except Exception:  # noqa: BLE001 - only a closing table closes cleanly
            if not table_ctx.closing:
                log.exception("WebSocket handler failed on a non-closing table")
                raise
            with contextlib.suppress(Exception):
                await websocket.close(code=TABLE_CLOSE_CODE)
        finally:
            manager.disconnect(websocket)
            # The pointer clear goes FIRST: an error or a cancel in the takeover settle
            # below must never leave this player's hand on the other boards (44.8 "Leaving").
            if announced is not None and not manager.has_player(announced):
                # A second live socket of the same seat (StrictMode remount/reconnect) keeps
                # its own pointer (T-0834 item 9).
                await manager.relay(websocket, presence.Presence(None).payload(announced))
            # Disconnect hand-over (RULES 65.10): the settle re-derives presence from the
            # manager (this socket already removed), so the last tab of a seat — and only
            # it — starts that seat's grace clock here.
            if not table_ctx.closing:
                await table_ctx.seat_takeover.settle_async(table_ctx)

    # Static (assety danych JSON).
    if config.ASSETS_DIR.is_dir():
        app.mount(
            "/static", _AssetFiles(config.ASSETS_DIR), name="static"
        )

    return app
