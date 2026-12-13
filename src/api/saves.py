"""Pliki zapisów partii (RULES.md 44.4): katalog ``saves/``, jedna partia = jeden plik SQLite.

Nowa gra z kreatora zaczyna NOWY plik (``game-RRRRMMDD-GGMMSS.db``), więc stare partie
zostają nietknięte i można je wczytać z menu („Load game"). Plik to ``EventStore``: migawki
stanu + historia Undo + metadane (mapa, miejsca/lobby). Ten moduł tylko wylicza i opisuje
pliki — przełączanie bieżącej partii robi ``AppContext.switch_store``.
"""

from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

from src.core import save_migrations
from src.core.activity import Activity
from src.core.event_store import EventStore
from src.core.game_state import ControlType

_NAME = re.compile(r"^[A-Za-z0-9._-]+\.db$")


@dataclass
class SaveStoryPlayer:
    """One player's public line in a save's story (no hands or other secrets)."""

    id: str
    name: str
    faction_id: str | None = None
    color: str | None = None
    victory_points: int = 0
    is_bot: bool = False


@dataclass
class SaveStoryEntry:
    """One activity-feed entry of a save, in ``ActivityFeed`` entry shape."""

    seq: int
    created_at: float | None
    activity: Activity


@dataclass
class SaveStory:
    """A saved game's story preview, read without loading it into the live game."""

    name: str
    broken: bool = False
    round_number: int | None = None
    phase: str | None = None
    vps_to_win: int | None = None
    players: list[SaveStoryPlayer] = field(default_factory=list)
    entries: list[SaveStoryEntry] = field(default_factory=list)
    current_seq: int | None = None


@dataclass
class SaveInfo:
    """Opis pliku zapisu do listy „Load game"."""

    name: str
    modified: float
    round_number: int | None = None
    phase: str | None = None
    players: list[str] = field(default_factory=list)
    broken: bool = False


class SaveManager:
    """Katalog zapisów: lista, ścieżki, nowa nazwa."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)

    def path(self, name: str) -> Path:
        """Ścieżka zapisu o nazwie z listy. Raises: ``ValueError`` (zła nazwa / brak pliku)."""
        if not _NAME.match(name):
            raise ValueError(f"Invalid save name: {name!r}")
        path = self.directory / name
        if not path.is_file():
            raise ValueError(f"Save not found: {name}")
        return path

    def new_path(self) -> Path:
        """Ścieżka na nową partię (unikalna, z datą)."""
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = self.directory / f"game-{stamp}.db"
        n = 2
        while path.exists():
            path = self.directory / f"game-{stamp}-{n}.db"
            n += 1
        return path

    def latest(self) -> Path | None:
        """Ostatnio zmieniany zapis (wznowienie po starcie serwera)."""
        files = sorted(self.directory.glob("*.db"), key=lambda p: p.stat().st_mtime)
        return files[-1] if files else None

    def list(self) -> list[SaveInfo]:
        """Zapisy od najnowszego, z rundą/fazą/graczami (nieczytelne oznaczone ``broken``)."""
        infos: list[SaveInfo] = []
        for path in self.directory.glob("*.db"):
            info = SaveInfo(name=path.name, modified=path.stat().st_mtime)
            try:
                store = EventStore(path)
                try:
                    state = store.current()
                finally:
                    store.close()
            except Exception:  # noqa: BLE001 — opis listy nie może wywrócić menu
                info.broken = True
            else:
                if state is not None:
                    info.round_number = state.round_number
                    info.phase = str(state.phase.value)
                    info.players = [
                        p.display_name or p.faction or pid for pid, p in state.players.items()
                    ]
            infos.append(info)
        return sorted(infos, key=lambda i: i.modified, reverse=True)

    def story(self, name: str, limit: int = 400) -> SaveStory | None:
        """Read a save's story (players, standings, round, recent activity) read-only.

        ``None`` for an unknown or invalid name (the router answers 404). A file that exists
        but cannot be read as a save returns ``SaveStory(broken=True)`` — old saves go through
        the same schema migrations as a load, so an older format is not "broken" merely for
        being old. The file is opened SQLite read-only (``mode=ro``): no schema initialisation,
        no writes, and no lock is held past this call — the running game is never touched.
        Only public facts leave this method: player id/name/faction/color/VP and the persisted
        activity entries (the same feed ``/history/activity`` serves); hands and secret
        objectives inside the saved state are never copied out.
        """
        if not _NAME.match(name):
            return None
        path = self.directory / name
        if not path.is_file() or path.resolve().parent != self.directory.resolve():
            return None
        story = SaveStory(name=name)
        try:
            conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            try:
                pointer = conn.execute(
                    "SELECT current FROM pointer WHERE id = 0"
                ).fetchone()
                if pointer is None or pointer["current"] is None:
                    return story  # a valid, empty save (no snapshots yet)
                current_seq = int(pointer["current"])
                columns = {
                    str(row["name"])
                    for row in conn.execute("PRAGMA table_info(snapshots)").fetchall()
                }
                version_col = "schema_version" if "schema_version" in columns else "NULL"
                state_row = conn.execute(
                    f"SELECT state_json, {version_col} AS schema_version FROM snapshots"
                    " WHERE seq = ?",
                    (current_seq,),
                ).fetchone()
                if state_row is None:
                    raise sqlite3.DatabaseError(f"save {name!r} has no current snapshot")
                state = save_migrations.load_state(
                    str(state_row["state_json"]), state_row["schema_version"]
                )
                story.current_seq = current_seq
                story.round_number = state.round_number
                story.phase = str(state.phase.value)
                story.vps_to_win = state.vps_to_win
                story.players = [
                    SaveStoryPlayer(
                        id=pid,
                        name=player.display_name or player.faction or pid,
                        faction_id=player.faction,
                        color=player.color,
                        victory_points=player.victory_points,
                        is_bot=player.control_type is ControlType.BOT,
                    )
                    for pid, player in state.players.items()
                ]
                if limit > 0 and "activity_json" in columns:
                    created_col = "created_at" if "created_at" in columns else "NULL"
                    rows = conn.execute(
                        f"SELECT seq, {created_col} AS created_at, activity_json FROM snapshots"
                        " WHERE seq <= ? AND activity_json IS NOT NULL"
                        " ORDER BY seq DESC LIMIT ?",
                        (current_seq, limit),
                    ).fetchall()
                    for row in reversed(rows):
                        try:
                            entry = Activity.model_validate_json(str(row["activity_json"]))
                        except Exception:  # noqa: BLE001 — one stale row must not hide the story
                            continue
                        story.entries.append(
                            SaveStoryEntry(
                                seq=int(row["seq"]),
                                created_at=(
                                    None
                                    if row["created_at"] is None
                                    else float(row["created_at"])
                                ),
                                activity=entry,
                            )
                        )
            finally:
                conn.close()
        except Exception:  # noqa: BLE001 — an unreadable save is reported, never raised
            return SaveStory(name=name, broken=True)
        return story
