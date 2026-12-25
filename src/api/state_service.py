"""StateService — spina GameState, EventStore i rozsyłanie przez WebSocket.

Jest jedynym miejscem mutującym stan gry w warstwie API: każda zmiana (nadpisanie,
patch God-Mode, undo, redo) jest commitowana do ``EventStore`` i rozsyłana do
klientów WebSocket jako ``StateEnvelope``. Dzięki temu backend pozostaje źródłem
prawdy, a frontend tylko odzwierciedla rozesłany stan.
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from src.api.connection_manager import ConnectionManager
from src.api.playtest_watch import PlaytestWatch
from src.api.schemas import GodModePatch, HistoryInfo, StateEnvelope
from src.api.seats import Identity, current_author, current_identity
from src.core import (
    activity,
    card_hold,
    cooperative,
    reaction_pause,
    reaction_window,
    rules_hooks,
    step_settle,
)
from src.core.event_store import EventStore, SnapshotDraft
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from src.core.visibility import project_strict

log = logging.getLogger(__name__)

# Jeden wpis feedu aktywności: ``(seq, label, is_current, created_at, wpis)``.
_ActivityEntry = tuple[int, str, bool, float | None, activity.Activity | None]
# Parsed entry without ``is_current`` (that flag depends on the current history pointer).
_ParsedActivity = tuple[int, str, float | None, activity.Activity | None]


@dataclass
class _Outgoing:
    """What the clients still have to be told."""

    changed: bool = False
    seq: int | None = None
    """History position for the change signal, read while the store was certainly open."""
    players: set[str] = field(default_factory=set)
    """Players whose own windows get a private change signal (T-0906)."""
    map: bool = False
    messages: list[dict[str, object]] = field(default_factory=list)
    """Chat signals."""

    def __bool__(self) -> bool:
        return bool(self.changed or self.players or self.map or self.messages)

    def add(self, later: _Outgoing) -> None:
        self.changed = self.changed or later.changed
        self.seq = later.seq if later.seq is not None else self.seq
        self.players |= later.players
        self.map = self.map or later.map
        self.messages += later.messages


class StateService:
    """Fasada operacji na stanie gry z historią i rozsyłaniem."""

    def __init__(
        self,
        store: EventStore,
        manager: ConnectionManager,
        initial_state: GameState | None = None,
        now: Callable[[], float] = time.time,
    ) -> None:
        self._store = store
        self._manager = manager
        # Źródło czasu rzeczywistego dla zegara szachowego (RULES.md 58); testy podmieniają.
        self._now = now
        # Słuchacze rozesłania stanu (runner bota budzi się po każdej zmianie widocznej dla graczy).
        self._listeners: list[Callable[[], None]] = []
        # Marked during a request, held back until the game lock is free (H10) ...
        self._pending = _Outgoing()
        # ... and handed over then, waiting for its turn to be sent. Two steps, so a queued flush
        # never takes the signals of the move that holds the game lock right now.
        self._outbox = _Outgoing()
        # The map view belongs to ``AppContext``, which installs this (T-0895).
        self.send_map: Callable[[], Awaitable[None]] | None = None
        # The game lock is held by ``broadcasts_after``, which flushes right after it.
        self._deferring = False
        # One flush at a time, so a slow client never gets an older map last. Order of the locks:
        # a flush never waits for the game lock.
        self._flush_lock = asyncio.Lock()
        self._flushes: set[asyncio.Task[None]] = set()
        # Activity feed cache: ``(store, seqs, parsed entries)`` - parses JSON only for
        # history rows not seen yet instead of re-parsing the whole feed on every read
        # (H10). Tagged with the store so a read racing ``swap_store`` cannot poison the
        # new game's feed.
        self._activity_cache: (
            tuple[EventStore, tuple[int, ...], tuple[_ParsedActivity, ...]] | None
        ) = None
        # Playtest mode (T-0745): called after every committed snapshot, only when installed.
        self._playtest_watch: PlaytestWatch | None = None
        # Has the current state a winner? Known for free after a commit; ``None`` = not known
        # (start, undo / redo / goto, another save), read the state to find out (T-0841).
        self.game_over: bool | None = None
        # Zapewnij, że historia ma co najmniej jedną migawkę (stan bazowy).
        if self._store.current() is None:
            self._store.commit(initial_state or GameState(), label="initial")

    # --- Odczyt ---------------------------------------------------------

    def current_state(self) -> GameState:
        """Zwraca bieżący stan gry (nigdy None — historia jest inicjalizowana)."""
        state = self._store.current()
        if state is None:  # pragma: no cover — niemożliwe po inicjalizacji
            state = GameState()
            self._store.commit(state, label="initial")
        return state

    def history_info(self) -> HistoryInfo:
        """Buduje informację o dostępności Undo/Redo i rozmiarze historii."""
        return HistoryInfo(
            can_undo=self._store.can_undo(),
            can_redo=self._store.can_redo(),
            history_size=self._store.history_size(),
        )

    def envelope(self, identity: Identity | None = None) -> StateEnvelope:
        """Koperta dla klienta: stan W JEGO PROJEKCJI + metadane historii (RULES.md 44.3).

        ``identity`` pominięte → tożsamość bieżącego żądania (``current_identity``). Tryb lokalny
        i host-operator dostają pełny stan; gracz sieciowy — ``project_strict`` ze swojego miejsca.
        Dzięki temu KAŻDA odpowiedź akcji (wszystkie zwracają kopertę) jest bezpieczna.
        """
        who = identity if identity is not None else current_identity.get()
        state = self.current_state()
        if not who.sees_everything:
            state = project_strict(state, who.player_id)
        return StateEnvelope(state=state, history=self.history_info())

    # --- Mutacje --------------------------------------------------------

    def recent_chain(self, limit: int) -> list[tuple[int, str, GameState]]:
        """Ostatnie ``limit`` migawek do bieżącej włącznie (hold-rewind): ``(seq, label, stan)``."""
        return self._store.recent_chain(limit)

    def recent_steps(self, limit: int) -> list[tuple[int, str, str | None, GameState]]:
        """Ostatnie ``limit`` migawek z autorami kroków (Undo gracza, RULES.md 44.7)."""
        return self._store.recent_steps(limit)

    def undo_snapshot(
        self, limit: int
    ) -> tuple[
        int | None,
        list[tuple[int, str, str | None]],
        GameState | None,
        Callable[[int], GameState | None],
    ]:
        """Consistent (seq, metas, state) from one store-lock hold + a loader for older states.

        The loader is bound to the store the snapshot was read from: after "Load game" or a new
        game the same ``seq`` names a step of another game (T-0887 attempt 4). ``None`` = gone,
        also as the ``seq`` / state of a read whose store was swapped out and closed under it.
        """
        store = self._store

        def load(seq: int) -> GameState | None:
            try:
                return store.load(seq)
            except sqlite3.ProgrammingError:
                if self._store is store:
                    raise
                return None  # the replaced game's file is already closed

        try:
            return (*store.undo_snapshot(limit), load)
        except sqlite3.ProgrammingError:
            if self._store is store:
                raise
            return None, [], None, load

    def replace_state(
        self,
        state: GameState,
        label: str = "replace",
        *,
        branch_from: int | None = None,
        settle: bool = True,
    ) -> StateEnvelope:
        """Nadpisuje cały stan (God-Mode) i commituje nową migawkę.

        ``branch_from`` (hold-rewind, RULES.md 53.7): migawka, od której historia się rozgałęzia
        (późniejsze kroki są odrzucane jednym atomowym zapisem, jak przy Undo + nowa akcja).

        ``settle=False`` commits the snapshot RAW, skipping the post-step rules
        (``step_settle``). Used by ``/tactical/move-batch`` for the intermediate legs of a flight
        plan: limits are settled on the FINAL state only (H10), while every leg still gets its own
        snapshot (Activity feed + flight replay per leg).
        """
        # Koniec gry po progu VP z DOWOLNEGO źródła (nie tylko punktowania celów).
        before = (
            self._store.load(branch_from) if branch_from is not None else self._store.current()
        )
        draft, after = self._draft(state, label, settle=settle, before=before)
        self._store.commit_many([draft], branch_from=branch_from)
        self.game_over = after.winner_id is not None
        self._watch_playtest(before, after)
        return self.envelope()

    def amend_history(
        self, change: Callable[[GameState], GameState], *, holding: str
    ) -> int:
        """Private bookkeeping on every stored snapshot (``EventStore.amend_matching``).

        Used by the take-back route (T-0906): the play must be gone from the whole history,
        or Undo, redo, Hold or a loaded save would bring it back. No history step, no Activity
        entry and NO settlement: rules, clock and boosts only move in a step players can see.
        The caller signals the change with :meth:`signal_player`, never :meth:`broadcast`.
        Returns the number of rewritten snapshots.
        """
        return self._store.amend_matching(change, holding=holding)

    def _draft(
        self, state: GameState, label: str, *, settle: bool, before: GameState | None
    ) -> tuple[SnapshotDraft, GameState]:
        """Stan po regułach „po każdym kroku" + gotowa migawka do zapisu (bez zapisu).

        Wspólne dla pojedynczego ``replace_state`` i dla transakcji ``commit_many``: wszystkie
        reguły (i ich ``ValueError``) biegną PRZED pierwszym zapisem, więc nieudany krok nie
        zostawia połowy historii.
        """
        if settle:
            # Reguły „po każdym kroku” (koniec gry, Nexus, limity, liderzy, pauza reakcji, zegar
            # szachowy) leżą w core - ta sama ścieżka dla bota (RULES.md 65.1).
            after = step_settle.settle_step(
                state, rules_hooks.bound_registry(), self._now(), label, before=before
            )
        else:
            after = state
        entry = activity.derive_activity(label, before, after)
        draft = SnapshotDraft(
            state=after,
            label=label,
            activity_json=entry.model_dump_json() if entry else None,
            author=current_author.get(),
        )
        return draft, after

    def commit_many(
        self,
        steps: Sequence[tuple[GameState, str]],
        *,
        settle: bool | Sequence[bool] = True,
        meta: Mapping[str, str] | None = None,
    ) -> StateEnvelope:
        """Commituje KILKA migawek w jednej transakcji (wszystko albo nic).

        ``steps`` = ``(stan, etykieta)`` w kolejności. ``settle`` = czy dosiedzieć dany krok:
        bool dla wszystkich albo lista per krok (flight plan: limity liczone tylko na ostatnim
        odcinku). Każdy krok widzi jako ``before`` stan po poprzednim kroku.

        Reguły kroków biegną PRZED zapisem: ``ValueError`` któregoś kroku zostawia historię
        (i ``meta``, np. mapę) bez zmian.

        Raises:
            ValueError: Krok nielegalny wg reguł „po każdym kroku".
        """
        before = self._store.current()
        previous = before
        after: GameState | None = None
        drafts: list[SnapshotDraft] = []
        for index, (state, label) in enumerate(steps):
            do_settle = settle if isinstance(settle, bool) else settle[index]
            draft, after = self._draft(state, label, settle=do_settle, before=before)
            before = after
            drafts.append(draft)
        self._store.commit_many(drafts, meta=meta)
        if after is not None:
            self.game_over = after.winner_id is not None
            self._watch_playtest(previous, after)
        return self.envelope()

    def set_playtest_watch(self, watch: PlaytestWatch | None) -> None:
        """Install (or remove) the playtest watcher called after every committed snapshot."""
        self._playtest_watch = watch

    @property
    def playtest_watch_active(self) -> bool:
        """Whether a playtest watcher is installed (T-0757 request-capture gate)."""
        return self._playtest_watch is not None

    def _watch_playtest(self, before: GameState | None, after: GameState) -> None:
        """Run the playtest watchdog on a fresh snapshot (T-0745); never fail the move."""
        watch = self._playtest_watch
        if watch is None:
            return
        try:
            watch.after_commit(before, after)
        except Exception:  # noqa: BLE001 — a broken watcher must not break the player's move
            log.warning("Playtest watcher failed; the move still succeeded", exc_info=True)

    def replace_store_with(
        self,
        store: EventStore,
        steps: Sequence[tuple[GameState, str]] = (),
        *,
        settle: bool | Sequence[bool] = True,
        meta: Mapping[str, str] | None = None,
    ) -> EventStore:
        """Przełącza bieżący plik partii ATOMOWO: najpierw zapis do ``store``, potem podmiana.

        Nowa gra zapisuje stan, mapę i miejsca do NOWEGO pliku jedną transakcją; dopiero po
        jej powodzeniu plik staje się bieżący. Nieudany zapis zostawia bieżącą partię
        nietkniętą (wołający zamyka nieużywany ``store``). Pusty magazyn dostaje migawkę
        ``initial``, jak dotąd.

        Returns:
            Poprzedni magazyn (wołający go zamyka).
        """
        before = store.current()
        drafts: list[SnapshotDraft] = []
        if before is None:
            before = GameState()
            drafts.append(SnapshotDraft(before, "initial"))
        for index, (state, label) in enumerate(steps):
            do_settle = settle if isinstance(settle, bool) else settle[index]
            draft, before = self._draft(state, label, settle=do_settle, before=before)
            drafts.append(draft)
        store.commit_many(drafts, meta=meta)
        return self.swap_store(store)

    def swap_store(self, store: EventStore) -> EventStore:
        """Przełącza bieżący plik partii (nowa gra / „Load game"); zwraca poprzedni magazyn."""
        previous, self._store = self._store, store
        self.game_over = None
        if self._store.current() is None:
            self._store.commit(GameState(), label="initial")
        # Feed aktywności jest cache'owany per ``seq`` - numery nowego pliku zaczynają się od
        # nowa, więc stary wpis cache mógłby podmienić wpisy innej partii.
        self._activity_cache = None
        return previous

    def close(self) -> None:
        """Zamyka bieżący plik partii (koniec procesu)."""
        self._store.close()

    def get_meta(self, key: str) -> str | None:
        """Metadana partii z pliku zapisu (mapa, miejsca) — patrz ``EventStore.get_meta``."""
        return self._store.get_meta(key)

    def set_meta(self, key: str, value: str) -> None:
        """Trwały zapis metadanej partii (przeżywa restart serwera, RULES.md 44.4)."""
        self._store.set_meta(key, value)

    def now(self) -> float:
        """Bieżący czas (s UNIX) ze źródła serwisu — dla zegara szachowego."""
        return self._now()

    def settle_due(
        self,
        now: float,
        registry: StaticDataRegistry,
        *,
        hold: bool = True,
        pause: bool = True,
    ) -> StateEnvelope | None:
        """Dosiada skutki, których czas minął wg zegara SERWERA (hold-play, pauza, boosty).

        Wołane przez warstwę HTTP RAZ, wewnątrz locka gry, przed walidacją żądania: upływ
        czasu nie zależy od tego, kto (i czy w ogóle skutecznie) wysłał żądanie. Żądanie
        odrzucone (403/422/404) nie tworzy więc własnej migawki, a niespójny stan po God-Mode
        nie zamienia żądania w HTTP 500 — nieudane dosiedzenie po prostu czeka na następne.

        ``hold`` / ``pause``: trasy, które SAME obsługują dane okno (zwolnienie, pas,
        Sabotage; ``/reaction-pause/release``) wyłączają jego automatyczne dosiedzenie,
        żeby okno było jeszcze otwarte, gdy endpoint je czyta.

        Returns:
            Kopertę ostatniej nowej migawki, gdy coś dosiadło; ``None``, gdy nic nie było due.
        """
        state = self.current_state()
        envelope: StateEnvelope | None = None
        if hold and state.held_play is not None and reaction_window.expired(
            state, state.held_play, now
        ):
            try:
                released = card_hold.resolve(state, registry)
            except ValueError:
                pass  # spójność przywróci gracz / God-Mode; nie wywracamy żądania
            else:
                envelope = self.replace_state(released, label="action-card:held-release")
                state = self.current_state()
        if pause and state.reaction_pause is not None and reaction_window.expired(
            state, state.reaction_pause, now
        ):
            try:
                resumed = reaction_pause.release(state, now)
            except ValueError:
                pass
            else:
                envelope = self.replace_state(resumed, label="reaction-pause:release")
                state = self.current_state()
        try:
            lapsed = cooperative.expire(state, now)
        except ValueError:
            lapsed = state
        if lapsed is not state:
            envelope = self.replace_state(lapsed, label="boost:expire")
        return envelope

    def current_seq(self) -> int | None:
        """Numer bieżącej migawki historii."""
        return self._store.current_seq()

    def activity_feed(self) -> list[_ActivityEntry]:
        """Chronological feed: ``(seq, label, is_current, created_at, entry)``.

        Entry JSON parsing is cached incrementally by ``seq`` (H10): history entries are
        immutable, so re-running ``model_validate_json`` on every read is pure cost
        (``/history/activity`` has ``staleTime: 0`` and is refetched after every action).
        Undo/Goto only moves ``current_seq`` (``is_current`` is recomputed on every read),
        while a commit after Undo truncates the history tail - when the stored rows no
        longer extend the cached prefix, the cache is rebuilt from scratch.
        """
        store = self._store
        current = store.current_seq()
        rows = store.activity_rows()
        cache = self._activity_cache
        cached_parsed: tuple[_ParsedActivity, ...] = ()
        if cache is not None and cache[0] is store:
            cached_seqs, cached_parsed = cache[1], cache[2]
            if len(rows) >= len(cached_parsed) and all(
                row[0] == seq for row, seq in zip(rows, cached_seqs, strict=False)
            ):
                if len(rows) == len(cached_parsed):
                    return [
                        (seq, label, seq == current, created_at, entry)
                        for seq, label, created_at, entry in cached_parsed
                    ]
                parsed = cached_parsed
                pending = rows[len(cached_parsed) :]
            else:
                parsed = ()
                pending = rows
        else:
            parsed = ()
            pending = rows
        parsed += tuple(
            (
                seq,
                label,
                created_at,
                activity.Activity.from_stored(raw) if raw else None,
            )
            for seq, label, created_at, raw in pending
        )
        if self._store is store:
            self._activity_cache = (store, tuple(row[0] for row in parsed), parsed)
        return [
            (seq, label, seq == current, created_at, entry)
            for seq, label, created_at, entry in parsed
        ]

    def apply_patch(self, patch: GodModePatch) -> StateEnvelope:
        """Nakłada częściowy patch God-Mode na bieżący stan.

        Pola ``None`` są pomijane; podane nadpisują odpowiednie sekcje. Wynik jest
        walidowany przez ``GameState`` (błędne dane → ``ValidationError``), a dopiero
        poprawny stan trafia do historii.
        """
        data = self.current_state().model_dump()
        patch_data = patch.model_dump(exclude_none=True)
        data.update(patch_data)
        new_state = GameState.model_validate(data)
        return self.replace_state(new_state, label="god-mode-patch")

    def history_entries(self) -> list[tuple[int, str, bool]]:
        """Lista migawek historii: ``(seq, label, is_current)``."""
        return self._store.history()

    def goto(self, seq: int) -> StateEnvelope:
        """Przeskakuje do wskazanej migawki historii (undo/redo do punktu)."""
        self._store.goto(seq)
        self.game_over = None
        return self.envelope()

    def undo(self) -> StateEnvelope:
        """Cofa do poprzedniej migawki (jeśli możliwe)."""
        self._store.undo()
        self.game_over = None
        return self.envelope()

    def current_label(self) -> str | None:
        """Etykieta bieżącej migawki (``None``, gdy historia pusta)."""
        for _seq, label, is_current in self._store.history():
            if is_current:
                return label
        return None

    def redo(self) -> StateEnvelope:
        """Ponawia do następnej migawki (jeśli możliwe)."""
        self._store.redo()
        self.game_over = None
        return self.envelope()

    # --- Rozsyłanie -----------------------------------------------------

    def add_listener(self, listener: Callable[[], None]) -> None:
        """Rejestruje wywołanie po każdym ``broadcast`` (np. ``BotRunner.notify``)."""
        self._listeners.append(listener)

    async def broadcast(self) -> None:
        """Zleca rozesłanie sygnału zmiany stanu (H10).

        Rzeczywiste wysłanie jest odroczone do :meth:`flush_broadcast`, które middleware
        ``_game_lock`` woła PO zwolnieniu blokady gry — broadcast nie trzyma wtedy globalnego
        locka. Ładunek to tani sygnał ``{"type": "changed", "seq": N}`` zamiast pełnej
        projekcji stanu: frontend traktuje wiadomość jako „coś się zmieniło" i refetchuje
        web-data (``useBackendPush``), więc per-widzowa projekcja była zbędnym kosztem
        (~150 ms × liczba klientów na każdą akcję).
        """
        self._pending.changed = True

    @asynccontextmanager
    async def broadcasts_after(self, game_lock: asyncio.Lock) -> AsyncIterator[None]:
        """Holds the game lock; what is broadcast inside goes out right after it.

        Also after an error: what was committed before it is announced. The deferral starts and
        ends under the lock, so it always belongs to the request that holds it, and a request
        that gives up waiting touches nothing.
        """
        await game_lock.acquire()
        self._deferring = True
        try:
            yield
        finally:
            self._deferring = False
            game_lock.release()
            await self.flush_broadcast()

    async def broadcast_map(self) -> None:
        """Marks the map for the flush after the lock; outside ``broadcasts_after`` sends it now.

        The game lock itself does not tell: joining, severing and the game record hold it and
        flush nothing, so a route outside the lock middleware could wait for them forever.
        """
        self._pending.map = True
        if not self._deferring:
            await self.flush_broadcast()

    async def broadcast_message(self, payload: dict[str, object]) -> None:
        """The same for a message that is public as it is (the chat signal)."""
        self._pending.messages.append(payload)
        if not self._deferring:
            await self.flush_broadcast()

    def signal_player(self, player_id: str) -> None:
        """Queue the change signal for ONE player's own windows (T-0906 attempt 3).

        For a change only that player can see: a signal to everybody would tell the table
        that, and when, something private happened. Bots are not woken - nothing they see
        changed.
        """
        self._pending.players.add(player_id)

    async def flush_broadcast(self) -> None:
        """Wysyła zlecone: sygnał zmiany, mapę, czat (idempotentne; poza lockiem gry).

        Never raises: what cannot be sent is logged and goes out with the next flush, and the
        answer of the request stays what it is. The sending is a task of its own, kept here: a
        request that is cancelled meanwhile has committed its move, so the others still hear it.
        """
        ready, self._pending = self._pending, _Outgoing()
        if not ready:
            return
        if ready.changed or ready.players:
            # Now, before any wait: the table may close (and its store with it) meanwhile.
            ready.seq = self.current_seq()
        self._outbox.add(ready)
        if ready.changed:
            for listener in self._listeners:
                try:
                    listener()
                except Exception:  # noqa: BLE001 - one listener must not silence the table
                    log.exception("A listener of the change signal failed")
        task = asyncio.create_task(self._send_outbox())
        self._flushes.add(task)
        task.add_done_callback(self._flushes.discard)
        await asyncio.shield(task)

    async def _send_outbox(self) -> None:
        """One flush: everything that waits, side by side, in ``CLOSE_TIMEOUT`` + ``SEND_TIMEOUT``
        at most. Its parts may arrive in any order; the next flush starts after the last of them."""
        async with self._flush_lock:
            box, self._outbox = self._outbox, _Outgoing()
            changed = {"type": "changed", "seq": box.seq}
            parts: list[tuple[_Outgoing, Awaitable[None]]] = []
            if box.changed:
                everybody = _Outgoing(changed=True, seq=box.seq)
                parts.append((everybody, self._manager.broadcast_json(changed)))
            else:
                parts += [
                    (
                        _Outgoing(players={player_id}, seq=box.seq),
                        self._manager.send_to_player(player_id, changed),
                    )
                    for player_id in sorted(box.players)
                ]
            if box.map and self.send_map is not None:
                parts.append((_Outgoing(map=True), self.send_map()))
            parts += [
                (_Outgoing(messages=[message]), self._manager.broadcast_json(message))
                for message in box.messages
            ]
            results = await asyncio.gather(*(send for _, send in parts), return_exceptions=True)
            unsent = _Outgoing()
            for (part, _), result in zip(parts, results, strict=True):
                if isinstance(result, BaseException):
                    log.error("Broadcast failed, kept for the next one: %s", part, exc_info=result)
                    unsent.add(part)
            unsent.add(self._outbox)
            self._outbox = unsent
