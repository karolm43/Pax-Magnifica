"""Lobby hub and tables over HTTP (T-0835, docs/plans/online-beta.md).

A logged-in account creates a public/private table, invites accounts, joins and
leaves it, and uses the global lobby hub (chat + who is online). Joining links the
account to a seat-registry member on that table (``seats.Member.account_id``), so
re-joining — second browser, double click, reconnect — returns the same seat token.
Privacy is enforced in the one shared access gate in ``app.py``
(``_resolve_access``): an uninvited account gets the unknown-table answer on
every route of a private table, not just these.

Table metadata lives in the accounts DB (``accounts.TableMeta``); the game itself
lives in the table's own save directory. These routes are table-independent: they
never take a game's lock in middleware and never commit to the default (or any)
table's state — but handlers that touch one table hold that table's game lock for
the check-and-teardown, and count as in flight on it (app middleware), so a close
can never shut the store under them. The metadata row is deleted only once the
table is really closed, so a timed-out close can be retried through DELETE.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from src.api.accounts import (
    Account,
    AccountError,
    AccountNotFoundError,
    AccountStore,
    TableMeta,
)
from src.api.actor import AccountOnly, identity_of
from src.api.context import (
    DEFAULT_TABLE_ID,
    UNKNOWN_TABLE_DETAIL,
    AppContext,
)
from src.api.tables import Table, TableRegistry, UnknownTableError
from src.core import chat as core_chat

router = APIRouter(tags=["tables"])

log = logging.getLogger(__name__)

ONLINE_WINDOW_SECONDS = 60.0
"""A hub/table WebSocket (or hub visit) this long ago still counts as online."""
HUB_CHAT_LIMIT = 200
"""Retained lobby-hub messages; older ones drop off (seq keeps counting up)."""
HUB_CHAT_RATE_LIMIT = 30
"""Max hub-chat posts per account per ``HUB_CHAT_RATE_WINDOW_SECONDS``."""
HUB_CHAT_RATE_WINDOW_SECONDS = 60.0
MAX_OPEN_TABLES_PER_ACCOUNT = 3
"""Open tables one non-admin account may create (attempt 2 item 9)."""


class HubState:
    """In-process lobby-hub state: presence stamps and the bounded hub chat."""

    def __init__(self, now: Callable[[], float]) -> None:
        self._now = now
        self._lock = threading.Lock()
        self._presence: dict[int, float] = {}
        self._messages: list[HubMessage] = []
        self._seq = 0
        self._post_times: dict[int, list[float]] = {}
        self._account_locks: dict[int, asyncio.Lock] = {}
        self._drop_tasks: set[asyncio.Task[None]] = set()

    def account_lock(self, account_id: int) -> asyncio.Lock:
        """Per-account create lock (attempt 3 item 2): cap check + create atomic."""
        return self._account_locks.setdefault(account_id, asyncio.Lock())

    def track_drop(self, task: asyncio.Task[None]) -> None:
        self._drop_tasks.add(task)
        task.add_done_callback(self._drop_tasks.discard)

    async def drain_drops(self) -> None:
        """Await outstanding metadata-drop tasks (app shutdown, attempt 3)."""
        loop = asyncio.get_running_loop()
        while True:
            self._drop_tasks = {t for t in self._drop_tasks if not t.done()}
            pending = [t for t in self._drop_tasks if t.get_loop() is loop]
            if not pending:
                return
            await asyncio.gather(*pending, return_exceptions=True)

    def touch(self, account_id: int) -> None:
        with self._lock:
            self._presence[account_id] = self._now()

    def forget(self, account_id: int) -> None:
        with self._lock:
            self._presence.pop(account_id, None)
            self._post_times.pop(account_id, None)

    def online_ids(self) -> list[int]:
        """Account ids seen within ``ONLINE_WINDOW_SECONDS`` (expired pruned)."""
        now = self._now()
        with self._lock:
            expired = [
                account_id
                for account_id, seen in self._presence.items()
                if now - seen > ONLINE_WINDOW_SECONDS
            ]
            for account_id in expired:
                del self._presence[account_id]
            return sorted(self._presence)

    def post(self, account_id: int, sender: str, text: str) -> HubMessage:
        """Append one message, or raise ``ValueError`` over the per-account rate.

        The rate limit runs on the injected clock (``now``), counted in a sliding
        window; rejected posts record nothing. Text is stored raw — clients escape.
        """
        now = self._now()
        with self._lock:
            times = [
                t for t in self._post_times.get(account_id, [])
                if now - t <= HUB_CHAT_RATE_WINDOW_SECONDS
            ]
            if len(times) >= HUB_CHAT_RATE_LIMIT:
                self._post_times[account_id] = times
                raise ValueError("You are posting too fast; wait a moment.")
            times.append(now)
            self._post_times[account_id] = times
            self._seq += 1
            message = HubMessage(seq=self._seq, sender=sender, text=text, at=now)
            self._messages.append(message)
            del self._messages[: max(0, len(self._messages) - HUB_CHAT_LIMIT)]
            return message

    def messages_after(self, after: int = 0) -> list[HubMessage]:
        with self._lock:
            return [m for m in self._messages if m.seq > after]


@dataclass(frozen=True)
class HubMessage:
    seq: int
    sender: str
    text: str
    at: float


# --- Views --------------------------------------------------------------------


class TableMemberView(BaseModel):
    member_id: str
    name: str
    account_id: int | None = None
    player_id: str | None = None


class TableView(BaseModel):
    table_id: str
    name: str
    visibility: str
    state: str
    closing: bool = False
    """Durably closing (attempt 4 item 2): listed only for creator/host/admin."""
    creator_account_id: int | None = None
    host_account_id: int | None = None
    created_at: float
    save_name: str | None = None
    invited_account_ids: list[int] = Field(default_factory=list)
    members: list[TableMemberView] = Field(default_factory=list)


class CreateTableRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=64)
    visibility: Literal["public", "private"] = "public"


class InviteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: int | None = None
    nick: str | None = None


class JoinResponse(BaseModel):
    table_id: str
    account_id: int
    """The account that joined, so the browser knows whose seat token this is."""
    member_id: str
    name: str
    token: str
    player_id: str | None = None
    spectator: bool = False
    host: bool = False


class LeaveResponse(BaseModel):
    left: bool = True
    table_id: str
    host_account_id: int | None = None


class HubChatMessage(BaseModel):
    seq: int
    sender: str
    text: str
    at: float


class HubChatResponse(BaseModel):
    messages: list[HubChatMessage] = Field(default_factory=list)


class HubChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str


class OnlineEntry(BaseModel):
    account_id: int
    nick: str
    admin: bool = False


class OnlineResponse(BaseModel):
    online: list[OnlineEntry] = Field(default_factory=list)


class Ok(BaseModel):
    ok: bool = True


# --- Shared helpers -------------------------------------------------------------


def _store(request: Request) -> AccountStore:
    store: AccountStore = request.app.state.accounts
    return store


def _tables(request: Request) -> TableRegistry:
    tables: TableRegistry = request.app.state.tables
    return tables


def _hub(request: Request) -> HubState:
    hub: HubState = request.app.state.hub
    return hub


def _login_id(request: Request) -> int | None:
    """The session-cookie account id (never a merely linked seat token)."""
    return identity_of(request).login_account_id


def _account(request: Request) -> Account:
    """Sync-route account lookup (threadpool handlers only)."""
    store = _store(request)
    login_id = _login_id(request)
    account = store.get_account(login_id) if login_id else None
    if account is None or account.blocked:
        raise HTTPException(status_code=401, detail="Log in first.")
    _hub(request).touch(account.id)
    return account


async def _account_async(request: Request) -> Account:
    """Async-route account lookup; the SQLite read runs off the event loop."""
    login_id = _login_id(request)
    account = (
        await asyncio.to_thread(_store(request).get_account, login_id)
        if login_id
        else None
    )
    if account is None or account.blocked:
        raise HTTPException(status_code=401, detail="Log in first.")
    _hub(request).touch(account.id)
    return account


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail=UNKNOWN_TABLE_DETAIL)


def _visible_meta(store: AccountStore, account: Account, table_id: str) -> TableMeta:
    """Sync variant (threadpool routes): invisible answers exactly like missing."""
    meta = store.get_table(table_id)
    if meta is None or not meta.visible_to(account.id, is_admin=account.is_admin):
        raise _not_found()
    return meta


async def _visible_meta_async(
    store: AccountStore, account: Account, table_id: str
) -> TableMeta:
    meta = await asyncio.to_thread(store.get_table, table_id)
    if meta is None or not meta.visible_to(account.id, is_admin=account.is_admin):
        raise _not_found()
    return meta


def _entry(tables: TableRegistry, table_id: str) -> Table:
    entry = tables.entry(table_id)
    if entry is None or entry.ctx.closing:
        raise _not_found()
    return entry


def _phase_of(ctx: AppContext) -> tuple[bool, bool]:
    """(started, finished) from the full state — call OFF the event loop."""
    state = ctx.service.current_state()
    return (
        ctx.seats.game_started or bool(state.players),
        state.winner_id is not None,
    )


async def _phase_async(ctx: AppContext) -> tuple[bool, bool]:
    """Phase without a full-state JSON load on the event loop (attempt 3 item 3)."""
    return await asyncio.to_thread(_phase_of, ctx)


async def _started_async(ctx: AppContext) -> bool:
    if ctx.seats.game_started:
        return True
    started, _finished = await _phase_async(ctx)
    return started


def _live_state(meta: TableMeta, entry: Table | None) -> str:
    if entry is None or entry.ctx.closing:
        return "waiting"
    try:
        state = entry.ctx.service.current_state()
    except Exception:  # noqa: BLE001 - a closing table's store may already be shut
        return "waiting"
    if state.winner_id is not None:
        return "finished"
    if entry.ctx.seats.game_started or state.players:
        return "playing"
    return "waiting"


def _view(meta: TableMeta, tables: TableRegistry) -> TableView:
    entry = tables.entry(meta.table_id)
    members: list[TableMemberView] = []
    save_name = meta.save_name
    if entry is not None:
        save_name = entry.ctx.save_name or save_name
        for member in entry.ctx.seats.members():
            members.append(
                TableMemberView(
                    member_id=member.member_id,
                    name=member.name,
                    account_id=member.account_id,
                    player_id=entry.ctx.seats.member_seat(member.member_id),
                )
            )
    return TableView(
        table_id=meta.table_id,
        name=meta.name,
        visibility=meta.visibility,
        state=_live_state(meta, entry),
        closing=meta.closing or tables.pending_close(meta.table_id) is not None,
        creator_account_id=meta.creator_account_id,
        host_account_id=meta.host_account_id,
        created_at=meta.created_at,
        save_name=save_name,
        invited_account_ids=list(meta.invited_account_ids),
        members=members,
    )


def _schedule_meta_drop(
    loop: asyncio.AbstractEventLoop,
    tables: TableRegistry,
    store: AccountStore,
    table_id: str,
    handle: asyncio.Task[None] | object,
    hub: HubState | None = None,
) -> None:
    """Delete the metadata row only once the table is really closed (item 4).

    A close that timed out keeps its pending table and its row, so DELETE can be
    retried; the scheduled drop re-checks that nothing is pending any more. The
    task is tracked in the hub so app shutdown awaits it (attempt 3 item 1).
    """

    async def _drop() -> None:
        with contextlib.suppress(Exception):
            if isinstance(handle, asyncio.Future):
                await handle
            else:
                await asyncio.wrap_future(handle)  # type: ignore[arg-type]
        if tables.pending_close(table_id) is None and tables.entry(table_id) is None:
            await asyncio.to_thread(store.delete_table, table_id)

    task = loop.create_task(_drop(), name=f"table-meta-drop:{table_id}")
    if hub is not None:
        hub.track_drop(task)


def _begin_close(
    loop: asyncio.AbstractEventLoop,
    tables: TableRegistry,
    store: AccountStore,
    table_id: str,
    hub: HubState | None = None,
) -> None:
    """Start (or join/retry) the background close; never awaited by the caller."""
    with contextlib.suppress(UnknownTableError, RuntimeError, ValueError):
        handle = tables.close_soon(table_id)
        _schedule_meta_drop(loop, tables, store, table_id, handle, hub)


def _hosts(tables: TableRegistry, table_id: str, ctx: AppContext, account_id: int) -> bool:
    """Whether the account hosts the table NOW: the caller holds the game lock. Asked before
    it, a hand-over that was still running would be missed (T-0932)."""
    return account_id in (tables.table_host(table_id), ctx.seats.host_account_id)


async def _handover(
    store: AccountStore, tables: TableRegistry, table_id: str, ctx: AppContext
) -> None:
    """The next account at the table hosts, after ``_end_host_rights`` (caller holds the game
    lock); members whose account is missing or blocked are skipped (attempt 3 item 6).

    In a running game only a seated member follows, because a host without a seat sees every
    card, and first all links without an account are renewed: the old host knows them (R44
    44.5b, T-0932). The empty-table case is the caller's (it also tears the table down)."""
    started = await _started_async(ctx)
    if started:
        await asyncio.to_thread(ctx.seats.renew_open_links)
    listed = await asyncio.to_thread(store.get_table, table_id) is not None
    nxt: int | None = None
    for member in await asyncio.to_thread(ctx.seats.members):
        if member.account_id is None:
            continue
        if started and ctx.seats.member_seat(member.member_id) is None:
            continue
        successor = await asyncio.to_thread(store.get_account, member.account_id)
        if successor is None or successor.blocked:
            continue
        if listed:
            try:
                await asyncio.to_thread(store.set_table_host, table_id, successor.id)
            except AccountNotFoundError:
                continue  # deleted since the line above
        nxt = successor.id
        break
    tables.set_table_host(table_id, nxt)
    await asyncio.to_thread(ctx.seats.set_host_account, nxt)


async def _end_host_rights(store: AccountStore, tables: TableRegistry, table_id: str) -> None:
    """Nobody hosts from here on. BEFORE the host's seat goes (T-0932): their login without a
    seat is a host who sees every card. In the database too, or a crash would bring them back."""
    tables.set_table_host(table_id, None)
    meta = await asyncio.to_thread(store.get_table, table_id)
    if meta is not None and meta.host_account_id is not None:
        await asyncio.to_thread(store.set_table_host, table_id, None)


async def remove_host(app: object, table_id: str, ctx: AppContext, member_id: str) -> None:
    """The host removes themselves (``/lobby/kick``; caller holds the game lock)."""
    store: AccountStore = app.state.accounts  # type: ignore[attr-defined]
    tables: TableRegistry = app.state.tables  # type: ignore[attr-defined]
    await _end_host_rights(store, tables, table_id)
    await asyncio.to_thread(ctx.seats.remove, member_id)
    await _handover(store, tables, table_id, ctx)
    await ctx.service.broadcast()  # the next host's browser asks again who it is


async def sever_account_everywhere(app: object, account_id: int) -> None:
    """Block/delete/reset severing (T-0832 carry-over): kill seat tokens + sockets.

    Called by the app middleware after a successful admin block/delete/reset, so
    the HTTP response only returns once every table dropped the account. The
    empty-check, hand-over and close initiation all happen under each table's
    game lock (attempt 2 item 5), so a concurrent join cannot slip a token onto
    a vanishing table.
    """
    store: AccountStore = app.state.accounts  # type: ignore[attr-defined]
    tables: TableRegistry = app.state.tables  # type: ignore[attr-defined]
    hub: HubState | None = getattr(app.state, "hub", None)  # type: ignore[attr-defined]
    if hub is not None:
        hub.forget(account_id)
    loop = asyncio.get_running_loop()
    # Live tables plus closing/pending ones (attempt 3 item 6): a pending table's
    # seat registry is still writable, and kicking there is what makes the
    # account's token dead when the save is later reopened.
    all_ids = list(dict.fromkeys([*tables.ids(), *tables.pending_ids()]))
    for table_id in all_ids:
        try:
            await _sever_at_table(loop, store, tables, hub, table_id, account_id)
        except Exception:  # noqa: BLE001 - one table must not stop the others
            log.exception("Severing account %s at table %r failed", account_id, table_id)


async def _sever_at_table(
    loop: asyncio.AbstractEventLoop,
    store: AccountStore,
    tables: TableRegistry,
    hub: HubState | None,
    table_id: str,
    account_id: int,
) -> None:
    entry = tables.entry(table_id)
    pending = tables.pending_close(table_id)
    table = entry if entry is not None else pending
    if table is None:
        return
    ctx = table.ctx
    kicked = was_host = False
    # Count this severing on the pending table itself (attempt 4 item 1): the
    # close drain then cannot shut the store while the kick persists its seat
    # removal, so the kick is never silently lost to a racing close. The final
    # store close claims the same game lock (T-0871): a sever that finds
    # ``store_closed`` skips the kick without touching the dead store — for a
    # deleted/blocked account the check on open drops the entry from the save
    # (a password reset keeps the account valid, so that one severing of an
    # already-closed store is a known limit; see T-0871).
    ctx.begin_request()
    try:
        async with ctx.game_lock:
            was_host = _hosts(tables, table_id, ctx, account_id)
            if was_host:
                await _end_host_rights(store, tables, table_id)
            if not table.store_closed:
                kicked = await asyncio.to_thread(ctx.seats.kick_account, account_id)
            # Close the account's sockets (4401) once, here under the lock, before
            # any table close below can race it with the table-close code.
            await ctx.manager.close_for_account(account_id)
            if entry is None or table.store_closed:
                # Closing/pending: the kick above (skipped when already shut —
                # the check on open handles deleted/blocked). Memory and DB
                # already name no host; the save of an open store follows.
                if was_host and not table.store_closed:
                    await asyncio.to_thread(ctx.seats.set_host_account, None)
                return
            if await _started_async(ctx):
                # The game goes on: the next seated person hosts (T-0932) and a bot
                # covers the seat after the grace (RULES 65.10).
                if was_host:
                    await _handover(store, tables, table_id, ctx)
                    await ctx.service.broadcast()
            elif kicked or was_host:
                if not ctx.seats.members():
                    await _end_host_rights(store, tables, table_id)
                    await asyncio.to_thread(ctx.seats.set_host_account, None)
                    if table_id != DEFAULT_TABLE_ID:
                        if await asyncio.to_thread(store.get_table, table_id) is not None:
                            await asyncio.to_thread(store.mark_table_closing, table_id)
                        _begin_close(loop, tables, store, table_id, hub)
                elif was_host:
                    await _handover(store, tables, table_id, ctx)
        if not ctx.closing:
            await ctx.service.flush_broadcast()  # still counted, so the store stays open
    finally:
        ctx.end_request()
    if kicked or was_host:
        await ctx.manager.revalidate_if_stale()


# --- Tables ---------------------------------------------------------------------


@router.get("/tables", dependencies=[AccountOnly], response_model=list[TableView])
def get_tables(request: Request) -> list[TableView]:
    """Tables visible to the caller: public ones plus their private invites."""
    account = _account(request)
    tables = _tables(request)
    views: list[TableView] = []
    for meta in _store(request).list_tables_visible(account.id, is_admin=account.is_admin):
        # The lobby lists OPEN tables: a closing-marked, pending or unopened
        # table is hidden — except that whoever may retry its DELETE (creator
        # or current host, attempt 4 item 2) still sees it, marked closing.
        # The admin sees every row for diagnosis and retry.
        retryable = account.id in (meta.creator_account_id, meta.host_account_id)
        if (
            tables.entry(meta.table_id) is None or meta.closing
        ) and not (account.is_admin or (meta.closing and retryable)):
            continue
        views.append(_view(meta, tables))
    return views


@router.post(
    "/tables", dependencies=[AccountOnly], response_model=TableView, status_code=201
)
async def post_table(body: CreateTableRequest, request: Request) -> TableView:
    """Create a table (any logged-in account); the creator is its first host.

    Building a table is synchronous file/registry work, so it runs off the event
    loop (``asyncio.to_thread``); its bot runner starts on the loop afterwards.
    The cap check and the create are atomic per account (attempt 3 item 2): the
    per-account lock serialises counts, and a table is charged to its current
    HOST while it holds resources (open, finished, or still closing) — handing
    a table over moves the charge to the new host, never refused by the cap.
    """
    account = await _account_async(request)
    store = _store(request)
    tables = _tables(request)
    hub = _hub(request)
    name = (body.name or "").strip() or f"{account.nick}'s table"
    table_id = secrets.token_urlsafe(9)
    async with hub.account_lock(account.id):
        if not account.is_admin:
            metas = await asyncio.to_thread(store.list_tables)
            charged = sum(
                1
                for meta in metas
                # Without a host the creator pays: removing oneself must not free the slot.
                if account.id == (meta.host_account_id or meta.creator_account_id)
                and (
                    tables.entry(meta.table_id) is not None
                    or tables.pending_close(meta.table_id) is not None
                )
            )
            if charged >= MAX_OPEN_TABLES_PER_ACCOUNT:
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"You already host {MAX_OPEN_TABLES_PER_ACCOUNT} open tables; "
                        "delete or finish one before creating another."
                    ),
                )
        try:
            ctx = await asyncio.to_thread(
                tables.create, table_id, network=True, public=tables.public
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        tables.set_table_visibility(table_id, body.visibility)
        await asyncio.to_thread(ctx.seats.set_host_account, account.id)
        try:
            meta = await asyncio.to_thread(
                store.create_table,
                table_id,
                name=name,
                creator_account_id=account.id,
                visibility=body.visibility,
                save_name=ctx.save_name,
            )
        except AccountError as exc:
            tables.set_table_visibility(table_id, None)
            with contextlib.suppress(Exception):
                tables.close_soon(table_id)
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
        tables.set_table_host(table_id, account.id)
        return await asyncio.to_thread(_view, meta, tables)


@router.post(
    "/tables/{table_id}/invite", dependencies=[AccountOnly], response_model=TableView
)
def post_invite(table_id: str, body: InviteRequest, request: Request) -> TableView:
    """Invite an account (by id or nick) to a table; the host, or its creator who sits there."""
    account = _account(request)
    store = _store(request)
    meta = _visible_meta(store, account, table_id)
    entry = _tables(request).entry(table_id)
    at_table = entry is not None and any(
        member.account_id == account.id for member in entry.ctx.seats.members()
    )
    if account.id != meta.host_account_id and not (
        account.id == meta.creator_account_id and at_table
    ):
        raise HTTPException(status_code=403, detail="Only the table host can invite.")
    if (body.account_id is None) == (body.nick is None):
        raise HTTPException(
            status_code=422, detail="Give exactly one of account_id or nick."
        )
    target = (
        store.get_account(body.account_id)
        if body.account_id is not None
        else store.get_by_nick(body.nick or "")
    )
    if target is None:
        raise HTTPException(status_code=404, detail="No such account.")
    if target.blocked:
        raise HTTPException(status_code=422, detail="That account is blocked.")
    try:
        invited = store.invite_to_table(table_id, target.id)
    except AccountError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return _view(invited, _tables(request))


@router.post(
    "/tables/{table_id}/join", dependencies=[AccountOnly], response_model=JoinResponse
)
async def post_join(table_id: str, request: Request) -> JoinResponse:
    """Join a table: link the account to its seat member and return the seat token.

    Re-joining returns the same member/token (second browser, double click,
    reconnect). After the start a seated account gets its seat back; a new one
    watches as a spectator instead of taking a second seat.
    """
    account = await _account_async(request)
    store = _store(request)
    tables = _tables(request)
    await _visible_meta_async(store, account, table_id)
    entry = _entry(tables, table_id)
    ctx = entry.ctx
    async with ctx.game_lock:
        if ctx.closing:
            raise _not_found()
        account = await _account_async(request)  # blocked while this waited (T-0932)?
        seats = ctx.seats
        # Full-state read off the event loop (attempt 3 item 3), lock still held.
        state = await asyncio.to_thread(ctx.service.current_state)
        member = next(
            (m for m in seats.members() if m.account_id == account.id), None
        )
        spectator = False
        if member is None and seats.game_started:
            if state.winner_id is not None:
                raise HTTPException(
                    status_code=422, detail="The game has ended at this table."
                )
            try:
                member = await asyncio.to_thread(
                    seats.watch,
                    account.nick,
                    now=ctx.service.now(),
                    account_id=account.id,
                )
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            spectator = True
        elif member is None:
            stale = await asyncio.to_thread(seats.member_for_account, account.id)
            if stale is not None:
                await asyncio.to_thread(seats.kick, stale.member_id)
            try:
                member = await asyncio.to_thread(
                    seats.join, account.nick, account_id=account.id
                )
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        result = JoinResponse(
            table_id=table_id,
            account_id=account.id,
            member_id=member.member_id,
            name=member.name,
            token=member.token,
            player_id=seats.member_seat(member.member_id),
            spectator=spectator,
            host=tables.table_host(table_id) == account.id,
        )
    await ctx.manager.revalidate_if_stale()
    return result


@router.post(
    "/tables/{table_id}/leave", dependencies=[AccountOnly], response_model=LeaveResponse
)
async def post_leave(table_id: str, request: Request) -> LeaveResponse:
    """Leave a table. Before the start the seat frees, the host hands over (even
    when the host never took a seat), and an emptied table closes — all decided
    and initiated under the game lock. After the start the seat and its sockets
    are kept, so coming back returns the same seat; leaving twice is a no-op."""
    account = await _account_async(request)
    store = _store(request)
    tables = _tables(request)
    await _visible_meta_async(store, account, table_id)
    entry = _entry(tables, table_id)
    ctx = entry.ctx
    loop = asyncio.get_running_loop()
    kicked = False
    async with ctx.game_lock:
        if ctx.closing:
            raise _not_found()
        started = await _started_async(ctx)
        member = ctx.seats.member_for_account(account.id)
        was_host = _hosts(tables, table_id, ctx, account.id)
        if not started and (member is not None or was_host):
            if was_host:
                await _end_host_rights(store, tables, table_id)
            if member is not None:
                await asyncio.to_thread(ctx.seats.kick, member.member_id)
                kicked = True
                # Close the leaver's sockets (4401) inside the lock, before a possible
                # empty-table close below can race it with the table-close code.
                await ctx.manager.close_for_account(account.id)
            if not ctx.seats.members():
                # Nobody is left, also when the host never took a seat. Mark closing
                # durably BEFORE answering (item 1), then begin the close - all
                # under the lock.
                await _end_host_rights(store, tables, table_id)
                await asyncio.to_thread(ctx.seats.set_host_account, None)
                await asyncio.to_thread(store.mark_table_closing, table_id)
                _begin_close(loop, tables, store, table_id, _hub(request))
            elif was_host:
                await _handover(store, tables, table_id, ctx)
        host_account_id = tables.table_host(table_id)
    if kicked:
        # Pre-start only (closed above, under the lock): a started game's seat
        # and socket stay put (item 13).
        await ctx.manager.revalidate_if_stale()
    return LeaveResponse(left=True, table_id=table_id, host_account_id=host_account_id)


@router.delete("/tables/{table_id}", dependencies=[AccountOnly], response_model=Ok)
async def delete_table(table_id: str, request: Request) -> Ok:
    """Delete a table: the creator before the start or while nobody hosts it (it
    counts against their cap, T-0932), its host once finished, or an admin at any
    time (attempt 3 item 2 — a finished table keeps its store
    open and counts against its host's cap, so the host must be able to free it).

    Closing goes through ``close_soon`` (never ``await close()``): a handler on
    the table's own game lock would deadlock against itself (T-0834 item 5).
    The row is marked closing durably BEFORE answering and drops only once the
    close really finished, so a timed-out close can be retried by DELETE again
    (attempts 2–3) and a restart never resurrects a deleted table.
    """
    account = await _account_async(request)
    store = _store(request)
    tables = _tables(request)
    hub = _hub(request)
    meta = await asyncio.to_thread(store.get_table, table_id)
    if meta is None or not meta.visible_to(account.id, is_admin=account.is_admin):
        raise _not_found()
    entry = tables.entry(table_id)
    pending = tables.pending_close(table_id)
    is_creator = meta.creator_account_id == account.id

    def is_host(row: TableMeta) -> bool:
        return account.id in (row.host_account_id, tables.table_host(table_id))

    def may_retry(row: TableMeta) -> bool:
        return account.is_admin or is_creator or is_host(row)

    def may_delete(row: TableMeta, started: bool, finished: bool) -> bool:
        hostless = row.host_account_id is None and tables.table_host(table_id) is None
        return (
            account.is_admin
            or (is_creator and (hostless or not started))
            or (is_host(row) and finished)
        )

    refused = HTTPException(
        status_code=403,
        detail=(
            "Only the creator before the start or while nobody hosts it, the host "
            "of a closing or finished table, or an admin, can delete this table."
        ),
    )
    retry = pending is not None or meta.closing
    if retry:
        # Retry of a closing table (attempt 4 items 1–2): creator, current host
        # or admin — and no phase read at all, since the pending table's store
        # may be finishing its close underneath us. A second DELETE while the
        # first close is still draining joins it and answers 200, never 500.
        authorized = may_retry(meta)
    else:
        if entry is not None:
            try:
                started, finished = await _phase_async(entry.ctx)
            except Exception:  # noqa: BLE001 - store closed under the phase read
                started, finished = False, False
        else:
            started, finished = False, False  # never opened: only the row remains
        authorized = may_delete(meta, started, finished)
    if not authorized:
        raise refused
    loop = asyncio.get_running_loop()
    if entry is not None:
        async with entry.ctx.game_lock:
            if not entry.ctx.closing:
                # Again under the lock (T-0895): the game may have started, an undo may have
                # reopened a finished one or the host may have changed while this request waited.
                now = await asyncio.to_thread(store.get_table, table_id)
                if now is None:
                    raise _not_found()
                if not (
                    may_retry(now) if retry else may_delete(now, *await _phase_async(entry.ctx))
                ):
                    raise refused
                await asyncio.to_thread(store.mark_table_closing, table_id)
                _begin_close(loop, tables, store, table_id, hub)
    elif pending is not None:
        await asyncio.to_thread(store.mark_table_closing, table_id)
        _begin_close(loop, tables, store, table_id, hub)  # retry the timed-out close
    else:
        # Never opened (missing/corrupt save): the row is all there is to delete.
        await asyncio.to_thread(store.delete_table, table_id)
    return Ok()


# --- Lobby hub: online list + chat ----------------------------------------------


@router.get("/lobby-hub/online", dependencies=[AccountOnly], response_model=OnlineResponse)
def get_online(request: Request) -> OnlineResponse:
    """Accounts with a live lobby/table WebSocket (or hub visit) in the last minute."""
    _account(request)
    store = _store(request)
    online: list[OnlineEntry] = []
    for account_id in _hub(request).online_ids():
        account = store.get_account(account_id)
        if account is not None and not account.blocked:
            online.append(
                OnlineEntry(
                    account_id=account.id,
                    nick=account.nick,
                    admin=account.is_admin,
                )
            )
    return OnlineResponse(online=online)


def _chat_response(messages: list[HubMessage]) -> HubChatResponse:
    return HubChatResponse(
        messages=[
            HubChatMessage(seq=m.seq, sender=m.sender, text=m.text, at=m.at) for m in messages
        ]
    )


@router.get(
    "/lobby-hub/chat", dependencies=[AccountOnly], response_model=HubChatResponse
)
def get_hub_chat(
    request: Request, after: int = Query(default=0, ge=0)
) -> HubChatResponse:
    """Recent hub chat (bounded history), optionally only after ``after``."""
    _account(request)
    return _chat_response(_hub(request).messages_after(after))


@router.post(
    "/lobby-hub/chat", dependencies=[AccountOnly], response_model=HubChatResponse
)
def post_hub_chat(body: HubChatRequest, request: Request) -> HubChatResponse:
    """Post one hub chat line (trimmed, 1..500 chars like the in-game chat)."""
    account = _account(request)
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="The message is empty.")
    if len(text) > core_chat.MAX_LENGTH:
        raise HTTPException(
            status_code=422,
            detail=f"The message is too long (max {core_chat.MAX_LENGTH} characters).",
        )
    hub = _hub(request)
    try:
        hub.post(account.id, account.nick, text)
    except ValueError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    return _chat_response(hub.messages_after(0))


__all__ = [
    "HUB_CHAT_LIMIT",
    "HUB_CHAT_RATE_LIMIT",
    "HUB_CHAT_RATE_WINDOW_SECONDS",
    "MAX_OPEN_TABLES_PER_ACCOUNT",
    "ONLINE_WINDOW_SECONDS",
    "HubMessage",
    "HubState",
    "remove_host",
    "router",
    "sever_account_everywhere",
]
