"""Wspólny kontekst aplikacji dla routerów (współdzielone zależności).

Routery (``api/routers/*``) nie mają dostępu do zmiennych domknięcia fabryki
``create_app``. Zamiast tego trzymamy współdzielone obiekty w jednym ``AppContext``
na ``app.state.ctx``; router pobiera go zależnością ``get_ctx``. ``current_grid`` to
bieżąca mapa (podmieniana przy ``/map/load`` i ``/game/new``), więc jest własnością
kontekstu.

Odczyt ``current_grid`` synchronizuje warstwy zależne od stanu (wormhole z żetonów,
breaches, The Fracture, zamienione kafle...) ze stanem — dzięki temu mapa jest zawsze
spójna ze stanem, także po Undo/Redo. Każdy ``current_seq`` dostaje WŁASNĄ kopię siatki
(cache per seq): ``build_edges`` najpierw czyści wszystkie krawędzie, więc wspólna,
mutowalna siatka mogłaby pokazać współbieżnemu czytelnikowi graf bez krawędzi (H10).
Aby zmienić samą mapę (np. dołożenie kafelka domowego), router pracuje na kopii
(``current_grid.copy()``) i podmienia ją przez ``set_map`` po udanym commicie.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import random
import re
import secrets
import shutil
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import HTTPException, Request

from src.api.connection_manager import ConnectionManager
from src.api.saves import SaveManager
from src.api.seat_takeover import SeatTakeover
from src.api.seats import SeatRegistry
from src.api.serializers import build_map_view
from src.api.state_service import StateService
from src.core import (
    board_graph,
    rules_hooks,
    state_grid,
    variants,
)
from src.core.event_store import EventStore
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.models import BotConfig
from src.core.registry import StaticDataRegistry

if TYPE_CHECKING:
    from src.api.lobby_discovery import LobbyDiscovery

DEFAULT_TABLE_ID = "default"
"""Id of the main table: no table named means this one (local play, the exe)."""

TABLE_HEADER = "X-Table-Id"
"""HTTP transport of the table id (header wins over the query param)."""

TABLE_QUERY = "table"
"""Query transport of the table id (HTTP fallback and the WebSocket, T-0834)."""

UNKNOWN_TABLE_DETAIL = "Unknown table."
"""404 detail for a table id the registry does not know (HTTP and WebSocket close)."""

TABLE_OPTIONAL_PATHS = re.compile(
    r"^/(static|components|rules|factions|engine/config|timing-specs|audio/manifest"
    r"|docs|redoc|openapi\.json)(/|$)"
)
"""Public static data and OPTIONS preflights never fail because a table id is unknown."""


def table_optional_request(method: str, path: str) -> bool:
    """Whether an unknown table id is ignored (static data, OPTIONS) or 404s."""
    return method == "OPTIONS" or bool(TABLE_OPTIONAL_PATHS.match(path))

SEATS_META_KEY = "seats"
"""Klucz metadanej partii: miejsca, lobby i tokeny (``SeatRegistry.to_json``)."""

MAP_META_KEY = "map"
"""Klucz metadanej partii: rozstawione kafelki (``HexGrid.to_placements``)."""

DEFAULT_LAB_DIR = Path("fuzz_reports/lab")
"""Card lab (T-0281): saves frozen at the "component is usable" moment, git-ignored."""


class AppContext:
    """Współdzielone zależności warstwy API (jedna instancja na aplikację)."""

    def __init__(
        self,
        service: StateService,
        manager: ConnectionManager,
        registry: StaticDataRegistry,
        current_grid: HexGrid,
        seats: SeatRegistry | None = None,
        saves: SaveManager | None = None,
        restore_grid: Callable[[EventStore], HexGrid] | None = None,
        bug_reports_dir: Path | None = None,
        bot_config: BotConfig | None = None,
        lab_dir: Path | None = None,
        milty_rng: Callable[[], random.Random] | None = None,
        content_registries: dict[str, StaticDataRegistry] | None = None,
        content_cache_lock: threading.Lock | None = None,
    ) -> None:
        self.service = service
        # The bot settings of THIS server process: the file's ``BotConfig``, or the command
        # line's overlay (``--bot``). ONE source for the bot runner and for ``/game/new`` - a
        # per-variant registry loads the file again, so it must not be asked about autonomy.
        self.bot_config = bot_config if bot_config is not None else registry.engine_config.bot
        # Miejsca przy stole / tokeny (RULES.md 44.2); tryb lokalny = rejestr bez tokenów.
        # One clock: the registry's presence/expiry runs on the service clock (T-0512).
        self.seats = seats if seats is not None else SeatRegistry(now=service.now)
        # Pliki zapisów (RULES.md 44.4); ``None`` = bez katalogu (testy, pamięć).
        self.saves = saves
        # Katalog zgłoszeń „Report bug" na dysku hosta; ``None`` = wyłączone (testy, pamięć).
        self.bug_reports_dir = bug_reports_dir
        # Card lab (T-0281): katalog zapisów „karta jest używalna" + ``index.json``.
        self.lab_dir = lab_dir if lab_dir is not None else DEFAULT_LAB_DIR
        # Server-side RNG factory for the Milty draft (T-0534 attempt 2): the
        # snake order and bot turns must not be client-seeded. ``None`` =
        # system entropy per call; tests inject a seeded factory here.
        self.milty_rng = milty_rng
        # Window-sweep server only (T-0500): when True, a loaded save's reaction pause /
        # held play is re-stamped to now on load, so a window dumped with an old
        # ``opened_at`` does not expire before its screenshot. Default off (production
        # loads unchanged); only scripts/e2e_server.py --seed-saves turns it on.
        self.restamp_windows_on_load = False
        self._restore_grid = restore_grid
        self.save_name: str | None = None
        # Bumped on every new game and every loaded save (T-0897): the bot runner keys its
        # per-seat memories on it, so a memory never survives into another game — also on a
        # server without a save directory, where the store identity never changes.
        self.game_epoch = 0
        self.manager = manager
        service.send_map = self._send_map
        # The copy a test situation is played on (``load_copy``); removed with the next one or
        # at the end of the process.
        self._situation_dir: tempfile.TemporaryDirectory[str] | None = None
        # Disconnect hand-over (RULES 65.10, T-0840): per-table presence + grace clocks,
        # fed by the WebSocket hooks in ``app.py`` and settled under the game lock.
        self.seat_takeover = SeatTakeover()
        # Random id of this server process (lobby browser, RULES.md 44.5b): stable while it
        # runs, so a scan can drop its own reply. Not a token — it never grants access.
        self.server_id = secrets.token_hex(8)
        # UDP lobby discovery (``api/lobby_discovery.py``); ``None`` = no network scanning
        # (tests, servers built without a discovery port).
        self.discovery: LobbyDiscovery | None = None
        # N4 — per-game lock: serializuje wszystkie mutacje stanu (replace_state, undo, redo…).
        # Zapobiega wyścigowi człowiek ↔ bot (lost update), gdy dwa żądania POST trafiają
        # jednocześnie: drugie czeka na zwolnienie locka, widzi nowy seq i liczy ruch od nowa.
        # Lock tworzony tutaj, bo StateService nie jest async. Middleware ``_game_lock``
        # w app.py trzyma go na czas całego mutującego żądania HTTP (POST/PUT/PATCH/DELETE).
        self.game_lock: asyncio.Lock = asyncio.Lock()
        # Rejestr danych bez zestawu treści + rejestry per zestaw (budowane leniwie, raz na
        # zestaw). ``registry`` zwraca rejestr BIEŻĄCEJ gry.
        self._base_registry = registry
        # Tables of one server share one content-set cache (T-0834); ``None`` keeps the
        # context standalone (tests/scripts).
        self._content_registries: dict[str, StaticDataRegistry] = (
            content_registries
            if content_registries is not None
            else {registry.content_set: registry}
        )
        self._content_cache_lock = content_cache_lock or threading.Lock()
        # Set by ``TableRegistry.close``/``close_soon`` before draining requests: a
        # request arriving after this is refused with the unknown-table answer (T-0834).
        self.closing = False
        # HTTP requests currently bound to this table (reads included; WebSockets do not
        # count). ``TableRegistry`` drains them before closing the store (T-0834).
        self._in_flight = 0
        self._drained_waiters: list[asyncio.Future[None]] = []
        self._grid = current_grid
        # Cache siatki zsynchronizowanej ze stanem: ``(seq, grid)``. Nowy wpis na każdy
        # ``current_seq`` — czytelnicy nigdy nie widzą grafu w trakcie ``build_edges`` (H10).
        self._grid_cache: tuple[int | None, HexGrid] | None = None
        self.bind_current_context()

    @property
    def in_flight(self) -> int:
        """HTTP requests bound to this table that have not finished yet (T-0834)."""
        return self._in_flight

    def begin_request(self) -> None:
        """Mark one HTTP request in flight (called from the request middleware)."""
        self._in_flight += 1

    def end_request(self) -> None:
        """Finish an HTTP request; wakes ``wait_drained`` when the last one leaves."""
        self._in_flight = max(0, self._in_flight - 1)
        if self._in_flight == 0 and self._drained_waiters:
            waiters, self._drained_waiters = self._drained_waiters, []
            for waiter in waiters:
                if not waiter.done():
                    waiter.set_result(None)

    async def wait_drained(self, *, timeout: float) -> bool:
        """Wait at most ``timeout`` seconds for all in-flight HTTP requests to finish.

        Returns ``True`` when drained (also with none in flight), ``False`` on timeout.
        """
        if self._in_flight == 0:
            return True
        if timeout <= 0:
            return False
        waiter: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._drained_waiters.append(waiter)
        try:
            async with asyncio.timeout(timeout):
                await waiter
        except TimeoutError:
            with contextlib.suppress(ValueError):
                self._drained_waiters.remove(waiter)
            return False
        return True

    def bind_current_context(self) -> None:
        """Bind this table's registry and grid provider in the current task context (T-0833).

        Core reads both through ``ContextVar``s. ``get_ctx`` and the mutating-request
        middleware call this once per request, so two tables sharing one process never read
        each other's binding; construction also binds for callers that use the context
        directly.
        """
        # Every call gets a COPY of the grid: faction hooks (``cabal._grid``) synchronize
        # anomalies of their state on the passed grid, and mutating the ``current_grid`` cache
        # would break the catalogue and HTTP paths (T-0028: ``last_move.anomalies``).
        board_graph.bind_grid_provider(lambda: self.current_grid.copy())
        rules_hooks.bind_registry(self.registry)

    @property
    def registry(self) -> StaticDataRegistry:
        """Rejestr danych bieżącej gry: dane aktywnych źródeł + jej zestaw treści.

        Zestaw (``GameState.decks.content_set``) nakłada erraty i nowe komponenty PAX
        (``core/variants.py``). Hooki (``rules_hooks``) czytają ten sam rejestr - wiążemy go
        przy zmianie.
        """
        state = self.service.current_state()
        registry = self.registry_for(state.decks.content_set)
        if rules_hooks.bound_registry() is not registry:
            rules_hooks.bind_registry(registry)
        return registry

    def registry_for(
        self, content_set: str | tuple[str, ...] | list[str]
    ) -> StaticDataRegistry:
        """Rejestr dla zestawu treści (cache). Raises: ``VariantConfigError``.

        A legacy module-id sequence (arena, T-0079) maps to PAX when non-empty.
        """
        if not isinstance(content_set, str):
            content_set = variants.PAX if content_set else variants.OFFICIAL
        key = variants.validate_content_set(content_set)
        with self._content_cache_lock:
            found = self._content_registries.get(key)
            if found is None:
                found = StaticDataRegistry(
                    enabled_sources=sorted(self._base_registry.enabled_sources),
                    content_set=key,
                )
                self._content_registries[key] = found
        return found

    @property
    def current_grid(self) -> HexGrid:
        """Bieżąca mapa, zsynchronizowana z żetonami wormhole ze stanu gry.

        Zwraca NIEMUTOWALNĄ DLA CZYTELNIKA kopię per ``current_seq``: synchronizacja warstw
        stanu przebiega na kopii, więc równoległy odczyt nigdy nie trafi na graf z wyczyszczonymi
        krawędziami (``HexGrid.build_edges``), a trzymana stara migawka nie zależy od
        dzisiejszych wormholi (hold-rewind). Ta sama kopia wraca dla tego samego ``seq``.
        """
        state = self.service.current_state()
        seq = self.service.current_seq()
        if self._grid_cache is not None and self._grid_cache[0] == seq:
            return self._grid_cache[1]
        grid = self._grid.copy()
        # Every state-driven map layer (tokens, breaches, Fracture, tile swaps, anomalies...) -
        # the same list ``simulate.Table`` uses (T-0028).
        state_grid.sync_layers(grid, state, self.registry)
        self._grid_cache = (seq, grid)
        return grid

    @current_grid.setter
    def current_grid(self, grid: HexGrid) -> None:
        self._grid = grid
        self._grid_cache = None

    def start_new_save(
        self,
        state: GameState | None = None,
        *,
        label: str = "game:new",
        grid: HexGrid | None = None,
    ) -> None:
        """Nowa gra = nowy plik zapisu (stare partie zostają do wczytania).

        Stan, mapa i rejestr miejsc wchodzą do NOWEGO pliku JEDNĄ transakcją; dopiero po jej
        udanym zapisie plik staje się bieżący. Nieudany start zostawia bieżącą partię (w pamięci
        i na dysku) nietkniętą. Bez katalogu zapisów zostaje jeden magazyn w pamięci.
        """
        meta = self.map_meta(grid)
        if self.saves is None:
            if state is not None:
                self.service.commit_many([(state, label)], meta=meta)
                self.game_epoch += 1
                self.seat_takeover.reset()
            if grid is not None:
                self._grid = grid
                self._grid_cache = None
            return
        path = self.saves.new_path()
        store = EventStore(path)
        try:
            previous = self.service.replace_store_with(
                store, [(state, label)] if state is not None else [], meta=meta
            )
        except BaseException:
            store.close()
            path.unlink(missing_ok=True)  # porzucony, niedokończony plik nie trafia do listy
            raise
        # Bump before closing the previous store: a failing close must not leave the old
        # epoch on the new game (T-0897).
        self.game_epoch += 1
        previous.close()
        self.seat_takeover.reset()
        self.save_name = path.name
        # Lobby już jest w nowym pliku (meta w tej samej transakcji); ponowny zapis tylko ogłasza
        # zmianę (``on_change`` → rewalidacja socketów, RULES.md 44.2), tak jak przed refaktorem.
        self.seats.persist_now()
        if grid is not None:
            self._grid = grid
            self._grid_cache = None

    def map_meta(self, grid: HexGrid | None = None) -> dict[str, str]:
        """Metadane partii do zapisania RAZEM ze stanem (miejsca i — gdy podana — mapa).

        Podawane jako ``meta=`` do ``StateService.commit_many``: mapa i stan wchodzą w jednej
        transakcji, więc nieudany commit nie zostawia nowej mapy przy starym stanie.
        """
        meta = {SEATS_META_KEY: self.seats.to_json()}
        meta[MAP_META_KEY] = json.dumps((grid if grid is not None else self._grid).to_placements())
        return meta

    def load_save(self, name: str) -> None:
        """„Load game": przełącza na wskazany plik — stan, historia, mapa i miejsca graczy.

        Tryb sieciowy (lobby) zostaje taki, jaki jest teraz. Raises: ``ValueError``.
        """
        if self.saves is None:
            raise ValueError("Saves are not enabled on this server.")
        self.load_state_file(self.saves.path(name))

    def load_state_file(self, path: Path) -> None:
        """Wczytuje zapis z DOWOLNEJ ścieżki (normalny zapis, zapis labu, T-0281).

        Ta sama ścieżka migracji co „Load game": stan, historia, mapa i miejsca graczy.
        Tryb sieciowy (lobby) zostaje taki, jaki jest teraz. Raises: ``ValueError``.
        """
        store: EventStore | None = None
        try:
            store = EventStore(path)
            store.current()  # nieczytelny zapis → błąd, bieżąca partia zostaje
        except Exception as exc:
            if store is not None:
                store.close()
            raise ValueError(f"Cannot load {path.name}: {exc}") from exc
        network = self.seats.network
        previous = self.service.swap_store(store)
        # The loaded game is live from here: bump the epoch before any later step that can
        # fail (the previous store's close, grid/seats restore), so bot memories never
        # survive into it (T-0897).
        self.game_epoch += 1
        previous.close()
        if self.restamp_windows_on_load:
            self._restamp_loaded_windows(store)
        self.save_name = path.name
        if self._restore_grid is not None:
            self._grid = self._restore_grid(store)
            self._grid_cache = None
        self.seats.load(
            store.get_meta(SEATS_META_KEY),
            game_in_progress=bool(self.service.current_state().players),
        )
        # The loaded save may seat different tokens under the live sockets: their stored
        # identities are stale from here (seats.load only fires on_change when it persists).
        self.manager.mark_stale()
        if self.seats.network != network:
            self.seats.set_network(network)
        self.seat_takeover.reset()

    def load_copy(self, path: Path) -> None:
        """Opens a test situation (lab save, bug report) on a fresh copy (T-0895).

        Every step and every change of seats is written into the open file, so the original would
        remember the last game. The copy lives outside the saves folder: it is never listed under
        "Load game" and, like the original before, not resumed after a restart.
        Raises: ``ValueError``.
        """
        folder = tempfile.TemporaryDirectory(
            prefix="custodian-situation-", ignore_cleanup_errors=True
        )
        try:
            self.load_state_file(shutil.copyfile(path, Path(folder.name) / path.name))
        except BaseException:
            folder.cleanup()
            raise
        previous, self._situation_dir = self._situation_dir, folder
        if previous is not None:
            previous.cleanup()

    def _restamp_loaded_windows(self, store: EventStore) -> None:
        """Re-open a loaded reaction pause / held play at ``now`` (sweep server, T-0500).

        ``seconds`` / ``closes_after`` are offsets from ``opened_at``, so re-stamping
        that one field re-bases the whole window. The current snapshot is amended in place
        (``EventStore.amend_current``): same ``seq``/label, no history step, so the sweep
        does not grow the loaded game's history.
        """
        state = self.service.current_state()
        if state.reaction_pause is None and state.held_play is None:
            return
        now = self.service.now()
        restamped = state.clone()
        if restamped.reaction_pause is not None:
            restamped.reaction_pause.opened_at = now
        if restamped.held_play is not None:
            restamped.held_play.opened_at = now
        store.amend_current(restamped)

    def set_map(self, grid: HexGrid) -> None:
        """Podmienia mapę i zapisuje ją w pliku partii (wznowienie po restarcie)."""
        self._grid = grid
        self._grid_cache = None
        self.save_map()

    def save_map(self) -> None:
        """Zapisuje bieżące rozstawienie kafelków w pliku partii (RULES.md 44.4).

        Siatka heksów nie jest częścią ``GameState`` — bez tego zapisu restart serwera
        przywróciłby stan gry na mapie demonstracyjnej. Wołać po każdej zmianie siatki
        (np. kafelek domowy dokładanego gracza), najlepiej przez ``set_map``.
        """
        self.service.set_meta(MAP_META_KEY, json.dumps(self._grid.to_placements()))

    async def broadcast_map(self) -> None:
        """Zleca rozesłanie świeżego widoku mapy (z jednostkami) po zwolnieniu locka gry."""
        await self.service.broadcast_map()

    async def _send_map(self) -> None:
        """Buduje i wysyła mapę (``StateService.flush_broadcast``)."""
        if self.closing:
            return  # the request is over, so nothing keeps the store open any more
        view = build_map_view(self.current_grid, self.registry, self.service.current_state())
        await self.manager.broadcast_json(
            {"type": "map", **view.model_dump(mode="json")}
        )


async def get_ctx(request: Request) -> AppContext:
    """Zależność FastAPI: zwraca ``AppContext`` stołu z żądania (nagłówek, ``?table=``,
    domyślny) i wiąże go w kontekście bieżącego zadania (``ContextVar`` w ``core``; dwie
    tabele w procesie nie mieszają się, T-0833/T-0834). Nieznany stół → 404."""
    tables = getattr(request.app.state, "tables", None)
    if tables is None:
        ctx: AppContext = request.app.state.ctx
    else:
        table = tables.entry(
            tables.request_table_id(request.headers, request.query_params)
        )
        if table is None and table_optional_request(request.method, request.url.path):
            table = tables.default_table
        if table is None:
            raise HTTPException(status_code=404, detail=UNKNOWN_TABLE_DETAIL)
        ctx = table.ctx
    ctx.bind_current_context()
    return ctx
