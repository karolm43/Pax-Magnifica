"""Registry of tables in one server process (T-0834, plan D1 = A).

A table is one game: its own ``AppContext`` (state, event store, save directory, seats,
connections, game lock) and optionally its own bot runner. Every request / WebSocket
belongs to one table; no table named means the default table (local play, the exe) and
behaves exactly as before this module existed.

The transport of the table id: HTTP header ``X-Table-Id`` (then ``?table=``), WebSocket
``?table=``. An unknown id is HTTP 404 / a clean WebSocket close (4404), except on
public static data paths and OPTIONS preflights. Public mode hides whether a table exists
from callers without a valid credential (401 / 4401 for both known and unknown ids).

Two tables never open the same save: a save directory and an ``EventStore`` have one owner
each. Closing a table pauses it: its id can be created again once the store is really closed
and resumes its own save directory (T-0835 reopens tables this way). Non-default tables live
only in this process registry and are not reopened after a server restart until T-0835; the
default table still resumes its save as before.

Closing works within one bounded ``close_timeout``: sockets first (bounded, no lock held),
then an in-flight drain and a game-lock claim; the store shuts only once no counted request
remains. On timeout it logs the table id, leaves the store open and keeps the id plus
save/store ownership held (never closing the store under a live request).
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextlib
import contextvars
import logging
import random
import re
import threading
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI

from src.api import game_records
from src.api.accounts import AccountStore, TableMeta
from src.api.bot_runner import BotRunner
from src.api.connection_manager import CLOSE_TIMEOUT, SEND_TIMEOUT, ConnectionManager
from src.api.context import (
    DEFAULT_TABLE_ID,
    SEATS_META_KEY,
    TABLE_HEADER,
    TABLE_QUERY,
    AppContext,
)
from src.api.saves import SaveManager
from src.api.seats import SeatRegistry
from src.api.state_service import StateService
from src.core.event_store import EventStore
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.models import BotConfig
from src.core.registry import StaticDataRegistry

__all__ = [
    "DEFAULT_TABLE_ID",
    "TABLE_HEADER",
    "TABLE_QUERY",
    "Table",
    "TableRegistry",
    "UnknownTableError",
    "table_id_from",
]

log = logging.getLogger(__name__)

_TABLE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

# Table close close-code for WebSockets (4000-4999 is the application range; mirrors 404).
TABLE_CLOSE_CODE = 4404
# Closing all sockets of a closed table: 1001 "going away".
SOCKET_CLOSE_CODE = 1001
# Bounded wait (seconds) for the game lock and for in-flight HTTP requests during close: longer
# than one flush with a stuck client (its closes, then its sends). A second flush that was queued
# behind it can take the close over this limit; the table then stays pending for the retry.
DEFAULT_CLOSE_TIMEOUT = CLOSE_TIMEOUT + SEND_TIMEOUT + 3.0


class UnknownTableError(LookupError):
    """The requested table id is not in the registry."""


def table_id_from(
    headers: Mapping[str, str], query_params: Mapping[str, str]
) -> str | None:
    """The table id named by a request: header, then query, else ``None`` (default)."""
    header = headers.get(TABLE_HEADER)
    if header is not None and header.strip():
        return header.strip()
    query = query_params.get(TABLE_QUERY)
    if query is not None and query.strip():
        return query.strip()
    return None


@dataclass
class Table:
    """One table's runtime: its context and (when bots are enabled) its runner."""

    id: str
    ctx: AppContext
    runner: BotRunner | None = None
    runner_started: bool = False
    start_task: asyncio.Task[None] | None = None
    save_dir_key: Path | None = None
    store_key: EventStore | None = None
    store_closed: bool = False
    """``True`` once a close really shut the store (T-0871): severing that lost
    the race against that close skips its kick without touching the dead
    store; the check on open drops a deleted/blocked account's entry."""


class TableRegistry:
    """``table_id -> Table`` for one server; the default table is always present."""

    def __init__(
        self,
        app: FastAPI,
        *,
        registry: StaticDataRegistry,
        accounts: AccountStore,
        now: Callable[[], float],
        restore_grid: Callable[[EventStore], HexGrid],
        bot_config: BotConfig,
        bots: bool = False,
        network: bool = False,
        public: bool = False,
        host_token: str | None = None,
        saves_root: Path | None = None,
        bug_reports_dir: Path | None = None,
        lab_dir: Path | None = None,
        milty_rng: Callable[[], random.Random] | None = None,
        close_timeout: float = DEFAULT_CLOSE_TIMEOUT,
        invalid_account_ids: Callable[[Collection[int]], set[int] | None] | None = None,
    ) -> None:
        self.app = app
        self.registry = registry
        self.accounts = accounts
        self.now = now
        self.restore_grid = restore_grid
        self.bot_config = bot_config
        self.bots = bots
        self.network = network
        self.public = public
        self.host_token = host_token
        self.saves_root = saves_root
        self.bug_reports_dir = bug_reports_dir
        self.lab_dir = lab_dir
        self.milty_rng = milty_rng
        self.close_timeout = close_timeout
        # Check-on-open for every table's seats load (T-0871 attempt 3);
        # ``None`` in standalone registries = no account check.
        self.invalid_account_ids = invalid_account_ids
        # Installed by the server entry point (T-0745): playtest watch per table.
        self.watch_factory: Callable[[AppContext], None] | None = None
        # One content-set registry cache shared by every table (T-0834).
        self._content_registries: dict[str, StaticDataRegistry] = {
            registry.content_set: registry
        }
        self._content_lock = threading.Lock()
        self._tables: dict[str, Table] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._running = False
        # Atomic id / save destination reservation (T-0834): a concurrent create of one
        # id or one save path has exactly one winner.
        self._lock = threading.RLock()
        self._reserved: set[str] = set()
        self._reserved_dirs: set[Path] = set()
        self._reserved_stores: set[EventStore] = set()
        self._closing: set[str] = set()
        self._closing_tasks: dict[
            str, asyncio.Task[None] | concurrent.futures.Future[None]
        ] = {}
        # Tables whose close timed out stay reachable here (item 1, T-0834 review):
        # entry() no longer resolves them, but a later close()/close_soon() retries
        # the very same Table object and only then releases id and owners.
        self._pending_close: dict[str, Table] = {}
        # Login account that hosts each table (T-0835): creator first, handed over
        # on leave before the start. In-memory mirror of the accounts DB field.
        self._table_hosts: dict[str, int] = {}
        # Visibility per API table (attempt 3 item 4): set at create/reopen from
        # the DB row and immutable afterwards, so the access gate can skip the
        # accounts DB for seat-token holders and public tables.
        self._table_visibility: dict[str, str] = {}
        self._dir_owner: dict[Path, str] = {}
        self._store_owner: dict[EventStore, str] = {}
        self._record_tasks: set[asyncio.Task[None]] = set()

    # --- Registry reads -----------------------------------------------------------------

    def request_table_id(
        self, headers: Mapping[str, str], query_params: Mapping[str, str]
    ) -> str | None:
        """Explicit table id of a request, or ``None`` when it names no table."""
        return table_id_from(headers, query_params)

    @property
    def default_table(self) -> Table:
        return self._tables[DEFAULT_TABLE_ID]

    @property
    def default_ctx(self) -> AppContext:
        return self._tables[DEFAULT_TABLE_ID].ctx

    @property
    def content_registries(self) -> dict[str, StaticDataRegistry]:
        """Content-set cache shared by the default and every created table."""
        return self._content_registries

    @property
    def content_cache_lock(self) -> threading.Lock:
        """Lock guarding the shared content-set cache build."""
        return self._content_lock

    def ids(self) -> list[str]:
        with self._lock:
            return list(self._tables)

    def entry(self, table_id: str | None) -> Table | None:
        """Table for ``table_id`` (``None`` = default), or ``None`` when unknown."""
        key = DEFAULT_TABLE_ID if table_id is None else table_id
        with self._lock:
            return self._tables.get(key)

    def get(self, table_id: str | None = None) -> AppContext | None:
        """Context for ``table_id`` (``None`` = default), or ``None`` when unknown."""
        table = self.entry(table_id)
        return None if table is None else table.ctx

    def resolve(self, table_id: str | None) -> Table:
        """Table for ``table_id`` (``None`` = default). Raises ``UnknownTableError``."""
        table = self.entry(table_id)
        if table is None:
            raise UnknownTableError(f"Unknown table: {table_id!r}")
        return table

    def runner(self, table_id: str | None = None) -> BotRunner | None:
        """The bot runner of ``table_id`` (``None`` = default), if any."""
        table = self.entry(table_id)
        return None if table is None else table.runner

    # --- Default table (built by ``create_app``) -----------------------------------------

    def register_default(
        self,
        ctx: AppContext,
        runner: BotRunner | None = None,
        *,
        store: EventStore | None = None,
    ) -> None:
        save_dir = ctx.saves.directory if ctx.saves is not None else None
        save_key = save_dir.resolve() if save_dir is not None else None
        with self._lock:
            if DEFAULT_TABLE_ID in self._tables:
                raise ValueError("The default table is already registered.")
            self._tables[DEFAULT_TABLE_ID] = Table(
                id=DEFAULT_TABLE_ID,
                ctx=ctx,
                runner=runner,
                save_dir_key=save_key,
                store_key=store,
            )
            if save_key is not None:
                self._dir_owner[save_key] = DEFAULT_TABLE_ID
            if store is not None:
                self._store_owner[store] = DEFAULT_TABLE_ID

    def set_runner(self, table_id: str, runner: BotRunner | None) -> None:
        self.resolve(table_id).runner = runner

    # --- Table host account (T-0835) ----------------------------------------------------

    def set_table_host(self, table_id: str, account_id: int | None) -> None:
        with self._lock:
            if account_id is None:
                self._table_hosts.pop(table_id, None)
            else:
                self._table_hosts[table_id] = account_id

    def table_host(self, table_id: str) -> int | None:
        with self._lock:
            return self._table_hosts.get(table_id)

    def pending_close(self, table_id: str) -> Table | None:
        """A table whose earlier close timed out, kept for a retry (T-0834 item 1)."""
        with self._lock:
            return self._pending_close.get(table_id)

    def pending_ids(self) -> list[str]:
        with self._lock:
            return list(self._pending_close)

    def set_table_visibility(self, table_id: str, visibility: str | None) -> None:
        with self._lock:
            if visibility is None:
                self._table_visibility.pop(table_id, None)
            else:
                self._table_visibility[table_id] = visibility

    def table_visibility(self, table_id: str) -> str | None:
        with self._lock:
            return self._table_visibility.get(table_id)

    # --- Creating / closing tables ------------------------------------------------------

    def create(
        self,
        table_id: str,
        *,
        initial_state: GameState | None = None,
        store: EventStore | None = None,
        saves_dir: Path | None = None,
        network: bool | None = None,
        public: bool | None = None,
        host_token: str | None = None,
        bots: bool | None = None,
        bot_config: BotConfig | None = None,
    ) -> AppContext:
        """Create a new table with its own context, save directory and optional runner.

        Must run OFF the event loop: it builds synchronously; a running app's bot runner
        is started later on that loop (no blocking, failures are logged). The caller's
        core context binding is left untouched (the build runs in a copied context).

        A table gets its own save directory under ``saves_root / "tables" / table_id``
        unless ``saves_dir`` says otherwise; with no saves root it lives in memory. Its
        ``/game/new`` and ``/saves/load`` act on that directory only. Its playtest/bug
        reports go to ``bug_reports_dir / "tables" / table_id`` (the default table's
        root stays unchanged). A save directory or ``EventStore`` already owned by
        another table is refused. Concurrent creates of one id build one table.

        Raises:
            ValueError: invalid/duplicate/closing id, a save directory/store already
                open, or an already closed/unusable caller store.
        """
        table_id = table_id.strip()
        if not _TABLE_ID.fullmatch(table_id):
            raise ValueError(f"Invalid table id: {table_id!r}")
        if table_id == DEFAULT_TABLE_ID:
            raise ValueError(f"Table already exists: {table_id!r}")
        if store is not None:
            try:
                store.current()
            except Exception as exc:  # noqa: BLE001 - closed/broken caller store
                raise ValueError(
                    "Cannot use a closed or unusable caller save store."
                ) from exc
        save_directory = self._save_directory(table_id, saves_dir)
        save_key = save_directory.resolve() if save_directory is not None else None
        store_key = store
        with self._lock:
            if table_id in self._tables or table_id in self._reserved:
                raise ValueError(f"Table already exists: {table_id!r}")
            if table_id in self._closing or table_id in self._pending_close:
                raise ValueError(f"Table is closing: {table_id!r}")
            if save_key is not None:
                owner = self._dir_owner.get(save_key)
                if owner is not None and owner != table_id:
                    raise ValueError(
                        f"Save directory is already used by table {owner!r}: {save_key}"
                    )
                if save_key in self._reserved_dirs:
                    raise ValueError(f"Save directory is already being opened: {save_key}")
            if store_key is not None:
                owner = self._store_owner.get(store_key)
                if owner is not None and owner != table_id:
                    raise ValueError(f"Save store is already open at table {owner!r}.")
                if store_key in self._reserved_stores:
                    raise ValueError("Save store is already being opened.")
            self._reserved.add(table_id)
            if save_key is not None:
                self._reserved_dirs.add(save_key)
            if store_key is not None:
                self._reserved_stores.add(store_key)

        missing_dirs: list[Path] = []
        if save_directory is not None:
            probe = save_directory
            while not probe.exists() and probe not in missing_dirs:
                missing_dirs.append(probe)
                if probe.parent == probe:
                    break
                probe = probe.parent
        save_manager: SaveManager | None = None
        owned_store: EventStore | None = None
        created_save_path: Path | None = None
        save_name: str | None = None
        runner: BotRunner | None = None
        try:
            if save_directory is not None:
                save_manager = SaveManager(save_directory)
            if store is None:
                if save_manager is not None:
                    path = save_manager.latest()
                    if path is None:
                        path = save_manager.new_path()
                        created_save_path = path
                    save_name = path.name
                    store = EventStore(path)
                else:
                    store = EventStore(":memory:")
                owned_store = store
            resolved_network = self.network if network is None else network
            resolved_public = self.public if public is None else public
            resolved_host = self.host_token if host_token is None else host_token
            resolved_bots = self.bots if bots is None else bots
            resolved_config = bot_config if bot_config is not None else self.bot_config
            reports_dir = self._table_bug_reports_dir(table_id)

            def assemble() -> AppContext:
                nonlocal runner
                ctx = self._build_ctx(
                    store,
                    save_manager=save_manager,
                    save_name=save_name,
                    initial_state=initial_state,
                    network=resolved_network,
                    public=resolved_public,
                    host_token=resolved_host,
                    bot_config=resolved_config,
                    bug_reports_dir=reports_dir,
                )
                if resolved_bots:
                    runner = BotRunner(
                        self.app,
                        ctx,
                        ctx.bot_config,
                        table_id=table_id,
                        max_workers=1,
                    )
                    ctx.service.add_listener(runner.notify)
                ctx.service.add_listener(lambda: self._record_soon(table_id, ctx))
                if self.watch_factory is not None:
                    self.watch_factory(ctx)
                return ctx

            ctx = contextvars.copy_context().run(assemble)
            table = Table(
                id=table_id,
                ctx=ctx,
                runner=runner,
                save_dir_key=save_key,
                store_key=store,
            )
            with self._lock:
                self._tables[table_id] = table
                if save_key is not None:
                    self._dir_owner[save_key] = table_id
                self._store_owner[store] = table_id
        except BaseException:
            if runner is not None:
                self._dispose_runner(runner)
            if owned_store is not None:
                with contextlib.suppress(Exception):
                    owned_store.close()
            if created_save_path is not None:
                with contextlib.suppress(OSError):
                    created_save_path.unlink(missing_ok=True)
            for directory in missing_dirs:
                with contextlib.suppress(OSError):
                    directory.rmdir()
            raise
        finally:
            with self._lock:
                self._reserved.discard(table_id)
                if save_key is not None:
                    self._reserved_dirs.discard(save_key)
                if store_key is not None:
                    self._reserved_stores.discard(store_key)
        if runner is not None and self._running:
            self._schedule_start(table)
        return ctx

    def reopen_persisted(
        self,
        records: Iterable[TableMeta],
        *,
        forget: Callable[[str], object] | None = None,
    ) -> list[str]:
        """Re-open persisted tables at startup (T-0835): one bad save never stops the rest.

        ``records`` are ``accounts.TableMeta`` rows; each table resumes its own save
        directory's latest save (as :meth:`create` does — ``/game/new`` inside a
        table writes a newer file than the recorded ``save_name``). Rows marked
        ``closing`` (attempt 3) are skipped and cleaned up through ``forget``
        (the accounts row; save files stay). A missing or corrupt save is logged
        and that table skipped; the caller still gets every other table back.
        Returns the table ids that were reopened.
        """
        reopened: list[str] = []
        for record in records:
            table_id = str(record.table_id)
            if record.closing:
                log.info("Persisted table %r was closing; dropping its row", table_id)
                if forget is not None:
                    with contextlib.suppress(Exception):
                        forget(table_id)
                continue
            store: EventStore | None = None
            try:
                # The table's own directory, latest save first: /game/new inside
                # the table writes a newer file than the recorded save_name.
                # No save directory (or no saves root) at restart: log and skip —
                # never invent a fresh empty game in place of the missing save
                # (attempt 2); the metadata row stays for the admin to delete.
                if self.saves_root is None:
                    log.error(
                        "Persisted table %r has no saves root to reopen from; skipping",
                        table_id,
                    )
                    continue
                table_dir = self.saves_root / "tables" / table_id
                candidates = sorted(
                    table_dir.glob("*.db"), key=lambda p: p.stat().st_mtime
                ) if table_dir.is_dir() else []
                if not candidates:
                    log.error(
                        "Persisted table %r has no save in %s; skipping it",
                        table_id,
                        table_dir,
                    )
                    continue
                store = EventStore(candidates[-1])
                store.current()
                reopened_ctx = self.create(
                    table_id, store=store, network=True, public=self.public
                )
                reopened_ctx.save_name = candidates[-1].name
            except Exception:  # noqa: BLE001 - one bad table must not stop the server
                log.exception("Could not reopen persisted table %r; skipping it", table_id)
                if store is not None:
                    with contextlib.suppress(Exception):
                        store.close()
                continue
            host_account_id = record.host_account_id
            if host_account_id is not None:
                self.set_table_host(table_id, int(host_account_id))
            self.set_table_visibility(table_id, record.visibility)
            try:
                # The accounts DB knows the host; a save from before T-0884 does not, and
                # its waiting room still holds two seats for them.
                reopened_ctx.seats.set_host_account(host_account_id)
            except Exception:  # noqa: BLE001 - a damaged draft must not stop the server
                log.exception("Could not give table %r its host's seat", table_id)
            # Finished before a restart could write it down (or before T-0841 existed).
            self._record_finished(table_id, reopened_ctx)
            reopened.append(table_id)
        return reopened

    def _record_soon(self, table_id: str, ctx: AppContext) -> None:
        """After every announced change: nothing to do unless the game may have ended.

        The record is written in a thread under the game lock, so undo, a new game or the next
        move waits and never changes the save under it. It counts as an in-flight request:
        closing the table or stopping the server waits for it (bounded by ``close_timeout``;
        a record lost there is written by ``reopen_persisted``).
        """
        if ctx.service.game_over is False:
            return

        async def write() -> None:
            async with ctx.game_lock:
                await asyncio.to_thread(self._record_finished, table_id, ctx)

        def done(task: asyncio.Task[None]) -> None:
            self._record_tasks.discard(task)
            ctx.end_request()

        ctx.begin_request()
        task = asyncio.get_running_loop().create_task(write(), name=f"game-record:{table_id}")
        self._record_tasks.add(task)
        task.add_done_callback(done)

    def _record_finished(self, table_id: str, ctx: AppContext) -> None:
        game_records.record_finished(
            self.accounts, table_id, ctx, host_account_id=self.table_host(table_id)
        )

    @staticmethod
    def _dispose_runner(runner: BotRunner) -> None:
        with contextlib.suppress(Exception):
            runner.executor.close()

    def _save_directory(self, table_id: str, saves_dir: Path | None) -> Path | None:
        if saves_dir is not None:
            return saves_dir
        if self.saves_root is not None:
            return self.saves_root / "tables" / table_id
        return None

    def _table_bug_reports_dir(self, table_id: str) -> Path | None:
        if self.bug_reports_dir is None:
            return None
        return self.bug_reports_dir / "tables" / table_id

    def _build_ctx(
        self,
        store: EventStore,
        *,
        save_manager: SaveManager | None,
        save_name: str | None,
        initial_state: GameState | None,
        network: bool,
        public: bool,
        host_token: str | None,
        bot_config: BotConfig,
        bug_reports_dir: Path | None,
    ) -> AppContext:
        manager = ConnectionManager()
        service = StateService(store, manager, initial_state=initial_state, now=self.now)
        seats = SeatRegistry(
            network=network or public,
            public=public,
            host_token=host_token,
            saved=store.get_meta(SEATS_META_KEY),
            persist=lambda raw: service.set_meta(SEATS_META_KEY, raw),
            now=service.now,
            game_in_progress=bool(service.current_state().players),
            invalid_account_ids=self.invalid_account_ids,
            account_table=True,
        )
        grid = self.restore_grid(store)
        ctx = AppContext(
            service=service,
            manager=manager,
            registry=self.registry,
            current_grid=grid,
            seats=seats,
            saves=save_manager,
            restore_grid=self.restore_grid,
            bug_reports_dir=bug_reports_dir,
            bot_config=bot_config,
            lab_dir=self.lab_dir,
            milty_rng=self.milty_rng,
            content_registries=self._content_registries,
            content_cache_lock=self._content_lock,
        )
        if save_name is not None:
            ctx.save_name = save_name
        manager.set_resolver(seats.resolve)
        seats.on_change = manager.mark_stale
        return ctx

    # --- Lifecycle ----------------------------------------------------------------------

    async def start(self) -> None:
        """Start every table's bot runner (app lifespan); start failures are logged."""
        if self._running:
            return
        with self._lock:
            tables = list(self._tables.values())
        self._loop = asyncio.get_running_loop()
        self._running = True
        for table in tables:
            await self._start_scheduled(table)

    async def stop(self) -> None:
        """Stop all table runners/sockets and close stores; awaits close_soon tasks.

        Uses the same bounded ``close_timeout`` per table as :meth:`close`: on timeout
        it logs the table id and leaves that store open (never under a live request).
        """
        self._running = False
        with self._lock:
            tables = list(self._tables.values())
            # Pending tables not already being closed in the background are stopped
            # here; ones with a tracked handle are awaited through that handle below.
            tables += [
                table
                for table_id, table in self._pending_close.items()
                if table_id not in self._closing_tasks
            ]
            pending = list(self._closing_tasks.values())
        for table in tables:
            table.ctx.closing = True
            if await self._safe_stop(table):
                self._forget_pending(table.id)
        for handle in pending:
            with contextlib.suppress(Exception):
                if isinstance(handle, concurrent.futures.Future):
                    await asyncio.wrap_future(handle)
                else:
                    await handle
        self._loop = None

    def _forget_pending(self, table_id: str) -> None:
        with self._lock:
            self._pending_close.pop(table_id, None)
            self._closing.discard(table_id)
            self._table_hosts.pop(table_id, None)

    async def _safe_stop(self, table: Table) -> bool:
        try:
            return await self._stop_table(table)
        except Exception:  # noqa: BLE001 - a failed close keeps the table pending
            log.exception("Closing table %r failed", table.id)
            return False

    async def close(self, table_id: str) -> None:
        """Close (pause) one table: refuse new resolutions, stop its runner, then wait
        (bounded by ``close_timeout``, shared by the lock and the in-flight drain) for
        in-flight HTTP requests to finish before closing sockets and store.

        Recreating the same id is refused while the close is still running; afterwards
        it resumes its own save directory. Must NOT be called while holding this table's
        game_lock or from a request of this table: use :meth:`close_soon` for a request
        handler (T-0835's DELETE route).

        Timeout decision: the error is logged naming the table, sockets are closed, the
        store stays open and the id plus save/store ownership stay held (never close a
        store under a live request). The table stays reachable through
        :meth:`pending_close`, so a later ``close()`` / ``close_soon()`` retries the
        same table and only then releases the id and its owners (T-0834 item 1). A
        ``close()`` issued while a background close runs joins that close (item 3).
        """
        if table_id == DEFAULT_TABLE_ID:
            raise ValueError("The default table cannot be closed.")
        while True:
            join_handle: asyncio.Task[None] | concurrent.futures.Future[None] | None = None
            table: Table | None = None
            handle: concurrent.futures.Future[None] | None = None
            with self._lock:
                existing = self._closing_tasks.get(table_id)
                if existing is not None and not existing.done():
                    join_handle = existing
                else:
                    table = self._pending_close.get(table_id)
                    if table is None:
                        table = self._tables.pop(table_id, None)
                    if table is None:
                        raise UnknownTableError(f"Unknown table: {table_id!r}")
                    self._pending_close[table_id] = table
                    table.ctx.closing = True
                    self._closing.add(table_id)
                    handle = concurrent.futures.Future()
                    self._closing_tasks[table_id] = handle
            if join_handle is not None:
                with contextlib.suppress(Exception):
                    if isinstance(join_handle, concurrent.futures.Future):
                        await asyncio.wrap_future(join_handle)
                    else:
                        await join_handle
                with self._lock:
                    gone = table_id not in self._pending_close
                if gone:
                    return
                continue  # the joined close timed out: retry it here
            assert table is not None and handle is not None
            try:
                closed = await self._safe_stop(table)
            except BaseException:
                self._finish_close(table_id, handle, closed=False)
                raise
            self._finish_close(table_id, handle, closed=closed)
            return

    def _finish_close(
        self,
        table_id: str,
        handle: concurrent.futures.Future[None] | None,
        *,
        closed: bool,
    ) -> None:
        """Release a finished close and complete its join handle (outside the lock)."""
        with self._lock:
            if closed:
                self._pending_close.pop(table_id, None)
                self._closing.discard(table_id)
                self._table_hosts.pop(table_id, None)
            if handle is not None and self._closing_tasks.get(table_id) is handle:
                self._closing_tasks.pop(table_id, None)
        if handle is not None and not handle.done():
            handle.set_result(None)

    def close_soon(
        self, table_id: str
    ) -> asyncio.Task[None] | concurrent.futures.Future[None]:
        """Supported close path for a request handler on this table (T-0835 DELETE).

        Stops new requests at once and returns immediately; the tracked background task
        waits for this handler's in-flight request to finish (no lock / own-count
        deadlock, bounded by ``close_timeout``) before closing sockets and store. Can be
        called on the server loop or from a sync handler thread while the loop runs;
        ``stop()`` awaits the tracked task. Closing from a handler must not ``await`` the
        returned task.
        """
        if table_id == DEFAULT_TABLE_ID:
            raise ValueError("The default table cannot be closed.")
        try:
            running: asyncio.AbstractEventLoop | None = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        loop = running if running is not None else self._loop
        if loop is None or not loop.is_running():
            raise RuntimeError("close_soon requires the running server event loop.")
        with self._lock:
            existing = self._closing_tasks.get(table_id)
            if existing is not None and not existing.done():
                # A running close() registers its handle the same way (item 3):
                # join it instead of raising UnknownTableError.
                return existing
            table = self._pending_close.get(table_id)
            if table is None:
                table = self._tables.pop(table_id, None)
            if table is None:
                raise UnknownTableError(f"Unknown table: {table_id!r}")
            self._pending_close[table_id] = table
            table.ctx.closing = True
            self._closing.add(table_id)
            # Schedule and register under the lock (item 2): the background task
            # can only finish — and its done callback only drop the handle — after
            # this block releases the lock, so stop() can never miss it.
            coro = self._run_close_soon(table)
            if running is loop:
                handle2: asyncio.Task[None] | concurrent.futures.Future[None] = (
                    loop.create_task(coro, name=f"table-close:{table_id}")
                )
            else:
                handle2 = asyncio.run_coroutine_threadsafe(coro, loop)
            self._closing_tasks[table_id] = handle2

            def _forget(_done: object, tid: str = table_id, h: object = handle2) -> None:
                self._forget_closing(tid, h)  # type: ignore[arg-type]

            handle2.add_done_callback(_forget)
            return handle2

    def _forget_closing(
        self,
        table_id: str,
        handle: asyncio.Task[None] | concurrent.futures.Future[None],
    ) -> None:
        with self._lock:
            if self._closing_tasks.get(table_id) is handle:
                self._closing_tasks.pop(table_id, None)

    async def _run_close_soon(self, table: Table) -> None:
        closed = await self._safe_stop(table)
        if closed:
            self._forget_pending(table.id)

    async def _start_scheduled(self, table: Table) -> None:
        if table.runner is None or table.runner_started:
            return
        try:
            await self._start_runner(table)
        except asyncio.CancelledError:
            table.runner_started = False
            raise
        except Exception:
            table.runner_started = False
            log.exception("Bot runner failed to start for table %s", table.id)

    async def _start_runner(self, table: Table) -> None:
        if table.runner is None or table.runner_started:
            return
        if table.ctx.closing:
            return
        await table.runner.start()
        table.runner_started = True

    async def _stop_table(self, table: Table) -> bool:
        """Bounded close: sockets first (no lock held), then a drained claim
        under the game lock shuts the store; ``False`` on any timeout."""
        start_task = table.start_task
        table.start_task = None
        if start_task is not None and not start_task.done():
            start_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await start_task
        if table.runner is not None:
            table.runner_started = False
            with contextlib.suppress(Exception):
                await table.runner.stop()
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.close_timeout
        # Sockets first, without the game lock (T-0871 attempt 2): a stalled
        # socket close must not hang a severing admin request queued on that
        # lock, so this await stays inside the shared close budget. New
        # attaches are refused on a closing table (4404); a socket that
        # slipped past that check and registers late is re-checked after
        # ``connect`` in the WebSocket handler and closed there.
        try:
            async with asyncio.timeout(max(deadline - loop.time(), 0.0)):
                await table.ctx.manager.close_all(code=SOCKET_CLOSE_CODE)
        except TimeoutError:
            log.error(
                "Table %r close timed out after %.3fs closing sockets; "
                "store left open and ownership held",
                table.id,
                self.close_timeout,
            )
            return False
        # Claim the store close under the game lock: severing kicks under the
        # same lock, so a kick is either saved before this close or finds
        # ``store_closed`` and is skipped (the check on open drops the entry
        # for a deleted/blocked account). The lock is released before every
        # re-drain, so a request queued on it can always finish — no wait cycle.
        claimed = False
        timed_out_on: str | None = None
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                timed_out_on = "in-flight"
                break
            if not await table.ctx.wait_drained(timeout=remaining):
                timed_out_on = "in-flight"
                break
            remaining = deadline - loop.time()
            if not await self._acquire_game_lock(table.ctx, remaining):
                timed_out_on = "game lock"
                break
            if table.ctx.in_flight == 0:
                claimed = True
                break
            table.ctx.game_lock.release()
        if not claimed:
            if timed_out_on == "game lock":
                log.error(
                    "Table %r close timed out after %.3fs waiting for the game lock; "
                    "store left open and ownership held",
                    table.id,
                    self.close_timeout,
                )
            else:
                log.error(
                    "Table %r close timed out after %.3fs waiting for %d in-flight "
                    "request(s); store left open and ownership held",
                    table.id,
                    self.close_timeout,
                    table.ctx.in_flight,
                )
            return False
        try:
            table.ctx.service.close()
            table.store_closed = True
        finally:
            table.ctx.game_lock.release()
        self._release_owners(table)
        return True

    async def _acquire_game_lock(self, ctx: AppContext, timeout: float) -> bool:
        """Acquire ``ctx.game_lock`` within ``timeout``; the caller releases it."""
        if timeout <= 0:
            return False
        try:
            async with asyncio.timeout(timeout):
                await ctx.game_lock.acquire()
        except TimeoutError:
            return False
        return True

    def _release_owners(self, table: Table) -> None:
        with self._lock:
            if (
                table.store_key is not None
                and self._store_owner.get(table.store_key) == table.id
            ):
                self._store_owner.pop(table.store_key, None)
            if (
                table.save_dir_key is not None
                and self._dir_owner.get(table.save_dir_key) == table.id
            ):
                self._dir_owner.pop(table.save_dir_key, None)
            self._table_visibility.pop(table.id, None)

    def _schedule_start(self, table: Table) -> None:
        """Start a runner created while the app is already running (never blocks)."""
        loop = self._loop
        if loop is None or table.runner is None:
            return
        if loop.is_closed():
            log.warning(
                "Bot runner start not scheduled for table %r: event loop is closed",
                table.id,
            )
            return

        async def _start() -> None:
            await self._start_scheduled(table)

        def _spawn() -> None:
            if loop.is_closed() or table.ctx.closing:
                return
            try:
                table.start_task = loop.create_task(_start())
            except RuntimeError:
                log.warning(
                    "Bot runner start failed to schedule for table %r: loop closed",
                    table.id,
                )

        try:
            running: asyncio.AbstractEventLoop | None = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        try:
            if running is loop:
                _spawn()
            else:
                loop.call_soon_threadsafe(_spawn)
        except RuntimeError:
            log.warning(
                "Bot runner start failed to schedule for table %r: event loop is closed",
                table.id,
            )
