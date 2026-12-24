"""EventStore — Snapshot Stack (Memento) w SQLite z obsługą Undo/Redo.

Każda zatwierdzona zmiana stanu zapisuje pełną, lekką migawkę ``GameState``
(serializowaną do JSON) wraz z metadanymi akcji. Wskaźnik ``current`` wskazuje
aktywną migawkę; ``undo``/``redo`` przesuwają go po stosie. Nowy ``commit`` po
cofnięciu obcina gałąź "redo" (klasyczna semantyka historii edycji).

Model ten gwarantuje bezbłędne cofanie dowolnej zmiany, w tym ręcznych korekt
w trybie God-Mode.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from src.core import save_migrations
from src.core.game_state import GameState

MAP_META_KEY = "map"
"""Meta key of a saved game's map placements (``HexGrid.to_placements``).

``core`` owns the key because a save is written by ``EventStore``; ``src/api/context.py``
keeps its own constant (same value — guarded by ``tests/engine/test_arena.py``), and the
arena writes saves without importing the API.
"""


@dataclass(frozen=True)
class SnapshotDraft:
    """One snapshot of a :meth:`EventStore.commit_many` transaction (not yet written)."""

    state: GameState
    label: str
    activity_json: str | None = None
    author: str | None = None


class EventStore:
    """Stos migawek stanu gry oparty na SQLite.

    Backend API (FastAPI/Uvicorn) obsługuje żądania w wielu wątkach (synchroniczne
    endpointy trafiają do threadpoola). Dlatego połączenie SQLite tworzymy z
    ``check_same_thread=False`` i serializujemy dostęp blokadą — pojedynczy
    ``EventStore`` jest bezpieczny do użycia współbieżnego.
    """

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        try:
            self._init_schema()
        except sqlite3.DatabaseError:
            self._conn.close()  # plik nie jest bazą — nie trzymaj go otwartego (Windows: blokada)
            raise

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                seq        INTEGER PRIMARY KEY AUTOINCREMENT,
                label      TEXT NOT NULL,
                state_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pointer (
                id      INTEGER PRIMARY KEY CHECK (id = 0),
                current INTEGER
            );
            INSERT OR IGNORE INTO pointer (id, current) VALUES (0, NULL);
            CREATE TABLE IF NOT EXISTS meta (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        self._migrate_snapshots()
        self._conn.commit()

    def _migrate_snapshots(self) -> None:
        """Dokłada kolumny feedu aktywności do starszych baz (idempotentnie)."""
        columns = {
            str(row["name"])
            for row in self._conn.execute("PRAGMA table_info(snapshots)").fetchall()
        }
        if "created_at" not in columns:
            self._conn.execute("ALTER TABLE snapshots ADD COLUMN created_at REAL")
        if "activity_json" not in columns:
            self._conn.execute("ALTER TABLE snapshots ADD COLUMN activity_json TEXT")
        if "author" not in columns:  # kto wykonał krok (Undo gracza, RULES.md 44.7)
            self._conn.execute("ALTER TABLE snapshots ADD COLUMN author TEXT")
        if "schema_version" not in columns:  # wersja modelu zapisu (migracje, save_migrations)
            self._conn.execute("ALTER TABLE snapshots ADD COLUMN schema_version INTEGER")

    # --- Zapis / historia ----------------------------------------------

    def commit(
        self,
        state: GameState,
        label: str = "commit",
        activity_json: str | None = None,
        branch_from: int | None = None,
        author: str | None = None,
    ) -> int:
        """Zapisuje migawkę stanu jako nową pozycję bieżącą.

        Jeśli bieżąca pozycja nie jest ostatnią (po jednym lub wielu ``undo``),
        wszystkie migawki po niej są usuwane (obcięcie gałęzi redo).

        ``activity_json`` to opcjonalny wpis feedu aktywności (``core.activity``),
        zapisany razem z migawką, by feed przeżył restart i szedł za Undo/Redo.

        ``branch_from`` (hold-rewind, RULES.md 53.7): zamiast bieżącej pozycji historia jest
        obcinana PO wskazanej migawce, a nowa migawka staje się jej następnikiem - jeden
        atomowy zapis rozgałęziający historię (bez pośredniego ``goto``).

        ``author`` = ``player_id`` gracza, którego żądanie wykonało krok (``None`` = host,
        bot, tryb zaufany, operacja techniczna) - Undo gracza cofa tylko własne kroki.

        Returns:
            Numer sekwencyjny (``seq``) zapisanej migawki.

        Raises:
            KeyError: ``branch_from`` nie istnieje.
        """
        return self.commit_many(
            [SnapshotDraft(state, label, activity_json, author)], branch_from=branch_from
        )[0]

    def commit_many(
        self,
        drafts: Sequence[SnapshotDraft],
        *,
        branch_from: int | None = None,
        meta: Mapping[str, str] | None = None,
    ) -> list[int]:
        """Zapisuje KILKA migawek (i opcjonalne metadane) w JEDNEJ transakcji SQLite.

        Wszystko albo nic: jeśli którykolwiek ``state.model_dump_json()`` / zapis się nie uda,
        baza wraca do stanu sprzed wywołania (historia, wskaźnik ``current`` i metadane bez
        zmian). Używane przez ścieżki wielo-migawkowe (flight plan) i przez nową grę, gdzie
        stan i mapa muszą wejść razem.

        ``branch_from``: jak w :meth:`commit` — obcięcie historii przed zapisem. ``meta``:
        metadane partii zapisane w tej samej transakcji (mapa, miejsca).

        Returns:
            Numery sekwencyjne zapisanych migawek, w kolejności.
        """
        with self._lock:
            try:
                current = self._current_seq()
                if branch_from is not None:
                    if not self._exists(branch_from):
                        raise KeyError(f"No snapshot with seq={branch_from}")
                    current = branch_from
                if current is not None:
                    self._conn.execute("DELETE FROM snapshots WHERE seq > ?", (current,))
                seqs: list[int] = []
                for draft in drafts:
                    cursor = self._conn.execute(
                        "INSERT INTO snapshots"
                        " (label, state_json, created_at, activity_json, author, schema_version)"
                        " VALUES (?, ?, ?, ?, ?, ?)",
                        (
                            draft.label,
                            draft.state.model_dump_json(),
                            time.time(),
                            draft.activity_json,
                            draft.author,
                            save_migrations.CURRENT_SAVE_VERSION,
                        ),
                    )
                    seqs.append(int(cursor.lastrowid or 0))
                if seqs:
                    self._set_current(seqs[-1])
                for key, value in (meta or {}).items():
                    self._conn.execute(
                        "INSERT INTO meta (key, value) VALUES (?, ?) "
                        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                        (key, value),
                    )
                self._conn.commit()
            except BaseException:
                self._conn.rollback()
                raise
            return seqs

    def amend_current(self, state: GameState) -> bool:
        """Rewrites the CURRENT snapshot's state in place (T-0500).

        Same ``seq``, label and ``created_at`` - no new history step, earlier snapshots
        untouched. Used by the window-sweep server to re-stamp a loaded save's reaction
        windows without changing its history. Returns ``False`` when there is no current
        snapshot; a failed write rolls back, leaving the snapshot as it was.
        """
        with self._lock:
            seq = self._current_seq()
            if seq is None:
                return False
            try:
                self._conn.execute(
                    "UPDATE snapshots SET state_json = ?, schema_version = ? WHERE seq = ?",
                    (state.model_dump_json(), save_migrations.CURRENT_SAVE_VERSION, seq),
                )
                self._conn.commit()
            except BaseException:
                self._conn.rollback()
                raise
            return True

    def amend_matching(
        self, change: Callable[[GameState], GameState], *, holding: str
    ) -> int:
        """Rewrites in place EVERY snapshot that ``change`` alters (T-0906 attempt 3).

        One transaction over the whole line, the redo steps included: all of it or nothing.
        Only ``state_json`` is written - ``seq``, label, author, ``created_at``, the Activity
        entry and the pointer stay. ``change`` returns the SAME object for a snapshot it
        leaves alone. ``holding`` names a list of ``GameState`` that is not empty in every
        affected snapshot; SQLite skips the others, so a long history is not parsed here.

        Returns the number of rewritten snapshots.
        """
        with self._lock:
            rewritten = 0
            try:
                rows = self._conn.execute(
                    "SELECT seq, state_json, schema_version FROM snapshots"
                    " WHERE json_array_length(state_json, ?) > 0 ORDER BY seq ASC",
                    (f"$.{holding}",),
                ).fetchall()
                for row in rows:
                    state = self._parse(row["state_json"], row["schema_version"])
                    amended = change(state)
                    if amended is state:
                        continue
                    self._conn.execute(
                        "UPDATE snapshots SET state_json = ?, schema_version = ? WHERE seq = ?",
                        (
                            amended.model_dump_json(),
                            save_migrations.CURRENT_SAVE_VERSION,
                            int(row["seq"]),
                        ),
                    )
                    rewritten += 1
                self._conn.commit()
            except BaseException:
                self._conn.rollback()
                raise
            return rewritten

    def current(self) -> GameState | None:
        """Zwraca stan na bieżącej pozycji wskaźnika (lub None, gdy pusty)."""
        with self._lock:
            seq = self._current_seq()
            if seq is None:
                return None
            return self._load(seq)

    def undo(self) -> GameState | None:
        """Cofa do poprzedniej migawki. Zwraca nowy stan bieżący lub None."""
        with self._lock:
            seq = self._current_seq()
            if seq is None:
                return None
            prev = self._conn.execute(
                "SELECT seq FROM snapshots WHERE seq < ? ORDER BY seq DESC LIMIT 1",
                (seq,),
            ).fetchone()
            if prev is None:
                return None  # Jesteśmy na najstarszej migawce — brak cofania.
            self._set_current(int(prev["seq"]))
            self._conn.commit()
            return self._load(int(prev["seq"]))

    def redo(self) -> GameState | None:
        """Ponawia do następnej migawki. Zwraca nowy stan bieżący lub None."""
        with self._lock:
            seq = self._current_seq()
            if seq is None:
                return None
            nxt = self._conn.execute(
                "SELECT seq FROM snapshots WHERE seq > ? ORDER BY seq ASC LIMIT 1",
                (seq,),
            ).fetchone()
            if nxt is None:
                return None  # Jesteśmy na najnowszej migawce — brak ponawiania.
            self._set_current(int(nxt["seq"]))
            self._conn.commit()
            return self._load(int(nxt["seq"]))

    def can_undo(self) -> bool:
        with self._lock:
            seq = self._current_seq()
            if seq is None:
                return False
            row = self._conn.execute(
                "SELECT 1 FROM snapshots WHERE seq < ? LIMIT 1", (seq,)
            ).fetchone()
            return row is not None

    def can_redo(self) -> bool:
        with self._lock:
            seq = self._current_seq()
            if seq is None:
                return False
            row = self._conn.execute(
                "SELECT 1 FROM snapshots WHERE seq > ? LIMIT 1", (seq,)
            ).fetchone()
            return row is not None

    def history_size(self) -> int:
        """Łączna liczba migawek w historii."""
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM snapshots"
            ).fetchone()
            return int(row["n"])

    def history(self) -> list[tuple[int, str, bool]]:
        """Lista migawek: ``(seq, label, is_current)`` w kolejności chronologicznej."""
        with self._lock:
            current = self._current_seq()
            rows = self._conn.execute(
                "SELECT seq, label FROM snapshots ORDER BY seq ASC"
            ).fetchall()
            return [
                (int(r["seq"]), str(r["label"]), int(r["seq"]) == current)
                for r in rows
            ]

    def activity_rows(self) -> list[tuple[int, str, float | None, str | None]]:
        """Migawki z danymi feedu: ``(seq, label, created_at, activity_json)``."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT seq, label, created_at, activity_json FROM snapshots ORDER BY seq ASC"
            ).fetchall()
            return [
                (
                    int(r["seq"]),
                    str(r["label"]),
                    None if r["created_at"] is None else float(r["created_at"]),
                    None if r["activity_json"] is None else str(r["activity_json"]),
                )
                for r in rows
            ]

    def current_seq(self) -> int | None:
        """Numer bieżącej migawki (None, gdy historia pusta)."""
        with self._lock:
            return self._current_seq()

    def goto(self, seq: int) -> GameState | None:
        """Przeskakuje wskaźnik na wskazaną migawkę (undo/redo do punktu).

        Nie obcina historii — pozwala wrócić i ponowić. Zwraca stan lub None,
        gdy ``seq`` nie istnieje.
        """
        with self._lock:
            row = self._conn.execute(
                "SELECT seq FROM snapshots WHERE seq = ?", (seq,)
            ).fetchone()
            if row is None:
                return None
            self._set_current(seq)
            self._conn.commit()
            return self._load(seq)

    def load(self, seq: int) -> GameState | None:
        """Odczyt stanu migawki ``seq`` BEZ zmiany wskaźnika (None, gdy nie istnieje)."""
        with self._lock:
            if not self._exists(seq):
                return None
            return self._load(seq)

    def recent_chain(self, limit: int) -> list[tuple[int, str, GameState]]:
        """Ostatnie ``limit`` migawek aż do bieżącej włącznie: ``(seq, label, stan)`` rosnąco.

        To liniowa droga od przeszłości do teraźniejszości (migawki za wskaźnikiem - gałąź
        "redo" - nie wchodzą). Odczyt bez zmiany wskaźnika.
        """
        with self._lock:
            current = self._current_seq()
            if current is None:
                return []
            rows = self._conn.execute(
                "SELECT seq, label, state_json, schema_version FROM snapshots WHERE seq <= ?"
                " ORDER BY seq DESC LIMIT ?",
                (current, max(1, limit)),
            ).fetchall()
            return [
                (
                    int(r["seq"]),
                    str(r["label"]),
                    self._parse(r["state_json"], r["schema_version"]),
                )
                for r in reversed(rows)
            ]

    def undo_snapshot(
        self, limit: int
    ) -> tuple[int | None, list[tuple[int, str, str | None]], GameState | None]:
        """Consistent (current seq, newest step metas, current state) under ONE lock hold.

        The player-Undo poll reads outside the game lock: seq, state and metas must come from
        the same instant or a concurrent commit pairs a new label with an old state (T-0887
        attempt 3). Metas are the newest ``limit`` steps, ascending; their last seq is the
        current seq by construction. States beyond the current one load lazily by seq.
        """
        with self._lock:
            current = self._current_seq()
            if current is None:
                return None, [], None
            rows = self._conn.execute(
                "SELECT seq, label, author FROM snapshots"
                " WHERE seq <= ? ORDER BY seq DESC LIMIT ?",
                (current, max(1, limit)),
            ).fetchall()
            metas = [
                (
                    int(r["seq"]),
                    str(r["label"]),
                    None if r["author"] is None else str(r["author"]),
                )
                for r in reversed(rows)
            ]
            return current, metas, self._load(current)

    def recent_steps(self, limit: int) -> list[tuple[int, str, str | None, GameState]]:
        """Jak :meth:`recent_chain`, z autorem kroku: ``(seq, label, author, stan)`` rosnąco."""
        with self._lock:
            current = self._current_seq()
            if current is None:
                return []
            rows = self._conn.execute(
                "SELECT seq, label, author, state_json, schema_version FROM snapshots"
                " WHERE seq <= ? ORDER BY seq DESC LIMIT ?",
                (current, max(1, limit)),
            ).fetchall()
            return [
                (
                    int(r["seq"]),
                    str(r["label"]),
                    None if r["author"] is None else str(r["author"]),
                    self._parse(r["state_json"], r["schema_version"]),
                )
                for r in reversed(rows)
            ]

    # --- Metadane partii (poza historią stanu, RULES.md 44.4) -----------

    def get_meta(self, key: str) -> str | None:
        """Wartość metadanej partii (np. mapa, miejsca przy stole) albo ``None``.

        Metadane NIE są migawkami: nie cofa ich Undo i nie trafiają do klientów — to dane
        procesu potrzebne do wznowienia partii z pliku po restarcie serwera.
        """
        with self._lock:
            row = self._conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
            return None if row is None else str(row["value"])

    def set_meta(self, key: str, value: str) -> None:
        """Zapisuje (nadpisuje) metadaną partii — trwale, od razu."""
        with self._lock:
            self._conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _exists(self, seq: int) -> bool:
        return (
            self._conn.execute("SELECT 1 FROM snapshots WHERE seq = ?", (seq,)).fetchone()
            is not None
        )

    # --- Wewnętrzne -----------------------------------------------------

    def _current_seq(self) -> int | None:
        row = self._conn.execute(
            "SELECT current FROM pointer WHERE id = 0"
        ).fetchone()
        if row is None or row["current"] is None:
            return None
        return int(row["current"])

    def _set_current(self, seq: int) -> None:
        self._conn.execute(
            "UPDATE pointer SET current = ? WHERE id = 0", (seq,)
        )

    def _load(self, seq: int) -> GameState:
        row = self._conn.execute(
            "SELECT state_json, schema_version FROM snapshots WHERE seq = ?", (seq,)
        ).fetchone()
        if row is None:
            raise KeyError(f"No snapshot with seq={seq}")
        return self._parse(row["state_json"], row["schema_version"])

    @staticmethod
    def _parse(state_json: str, version: int | None) -> GameState:
        """Czyta migawkę przez migracje schematu (``None`` = zapis sprzed wersjonowania)."""
        return save_migrations.load_state(state_json, version)
