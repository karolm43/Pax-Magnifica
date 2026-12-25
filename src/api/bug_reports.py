"""Zgłoszenia błędów z UI („Report bug") — zapis na dysk HOSTA.

Każdy gracz (także gość w grze sieciowej) wysyła z przeglądarki zrzut ekranu + opis; backend
odkłada je w katalogu raportów na komputerze, na którym działa serwer. Jeden raport = jeden
podkatalog ``<data>_<czas>_<gracz>/`` z plikami:

- ``report.md``    — opis gracza + kontekst (kto, runda, faza, aktywny gracz, zapis partii,
  przeglądarka) i ostatnie kroki historii (``seq``, etykieta, autor),
- ``screenshot.png`` — zrzut widoku gracza (gdy przeglądarka go zrobiła),
- ``client.json``  — surowe dane klienta (adres, rozmiar okna, ostatnie błędy konsoli),
- ``state.json``   — PEŁNY ``GameState`` z chwili zgłoszenia (do odtworzenia sytuacji),
- ``history.json`` — ostatnie kroki historii: co gracz zrobił przed kliknięciem „Report bug".

T-0283: raport można wczytać z powrotem (``POST /bug-report/{id}/load``) i promować do stałego
fixture'a regresyjnego (``scripts/bug_case.py``). ``state.json`` to migawka, nie dziennik akcji;
``state.db`` powstaje leniwie przy pierwszym wczytaniu (normalny zapis ``EventStore``, ta sama
ścieżka migracji co „Load game") — mapa nie jest częścią ``GameState``, więc wczytany raport
stoi na mapie demonstracyjnej.

To warstwa I/O ``api/`` (jak ``saves.py``), nie reguła gry — ``core/`` zostaje nietknięte.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.core.event_store import EventStore
from src.core.game_state import GameState

_PNG_PREFIX = "data:image/png;base64,"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_SCREENSHOT_BYTES = 25 * 1024 * 1024
"""Górny limit zdekodowanego zrzutu (duży monitor 4K z DPR 2 to kilka–kilkanaście MB)."""

REPORT_FILE = "report.md"
STATE_FILE = "state.json"
HISTORY_FILE = "history.json"
SCREENSHOT_FILE = "screenshot.png"
SAVE_FILE = "state.db"
"""A normal ``EventStore`` save built from ``state.json`` the first time the report is loaded."""

HISTORY_LIMIT = 20
"""How many history steps a report keeps: what the player did just before the click."""

DESCRIPTION_HEAD = 160
"""Description characters listed by ``GET /bug-report`` (the full text stays in report.md)."""


@dataclass(frozen=True)
class BugReportInput:
    """Dane zgłoszenia z przeglądarki (po walidacji schematu)."""

    description: str
    screenshot: str | None
    client: dict[str, Any]


@dataclass(frozen=True)
class BugReportSummary:
    """One report as listed by ``GET /bug-report``: id, who reported, head of the description."""

    report_id: str
    reporter: str | None
    description: str


def _slug(text: str) -> str:
    """Bezpieczny fragment nazwy katalogu (litery, cyfry, ``-``)."""
    cleaned = re.sub(r"[^A-Za-z0-9-]+", "-", text).strip("-")
    return cleaned[:40] or "anon"


def decode_png(data_url: str) -> bytes:
    """Dekoduje ``data:image/png;base64,...``; zły format => ``ValueError``."""
    if not data_url.startswith(_PNG_PREFIX):
        raise ValueError("Screenshot must be a PNG data URL.")
    try:
        raw = base64.b64decode(data_url[len(_PNG_PREFIX) :], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Screenshot is not valid base64.") from exc
    if not raw.startswith(_PNG_MAGIC):
        raise ValueError("Screenshot is not a PNG image.")
    if len(raw) > MAX_SCREENSHOT_BYTES:
        raise ValueError("Screenshot is too large.")
    return raw


def _reporter_label(state: GameState, actor: str | None) -> str:
    """Kto zgłasza: ``p1 (The Federation of Sol)`` / ``host``."""
    if actor is None:
        return "host"
    player = state.players.get(actor)
    faction = player.faction if player is not None else None
    return f"{actor} ({faction})" if faction else actor


def history_rows(steps: Iterable[tuple[int, str, str | None]]) -> list[dict[str, Any]]:
    """History steps as the ``history.json`` rows (``seq``, label, author), oldest first."""
    return [
        {"seq": seq, "label": label, "author": author} for seq, label, author in steps
    ]


def _report_markdown(
    *,
    created: datetime,
    reporter: str,
    state: GameState,
    save_name: str | None,
    report: BugReportInput,
    history: Sequence[tuple[int, str, str | None]],
) -> str:
    client = report.client
    viewport = client.get("viewport") or {}
    errors = client.get("consoleErrors") or []
    lines = [
        f"# Bug report — {created:%Y-%m-%d %H:%M:%S} UTC",
        "",
        f"- **Reporter:** {reporter}",
        f"- **Round / phase / active player:** {state.round_number} / {state.phase}"
        f" / {state.active_player_id or '—'}",
        f"- **Save file:** {save_name or '—'}",
        f"- **Page:** {client.get('url', '—')}",
        f"- **Window:** {viewport.get('width', '?')}×{viewport.get('height', '?')}"
        f" (DPR {viewport.get('dpr', '?')})",
        f"- **Browser:** {client.get('userAgent', '—')}",
        f"- **Screenshot:** {SCREENSHOT_FILE if report.screenshot else 'none (capture failed)'}",
        "",
        "## Description",
        "",
        report.description.strip() or "_(empty)_",
    ]
    if errors:
        lines += ["", "## Recent console errors", "", "```"]
        lines += [str(e) for e in errors]
        lines += ["```"]
    lines += ["", f"## Recent history (last {HISTORY_LIMIT})", ""]
    if history:
        lines += [
            f"- {seq}: {label} — {author or '—'}" for seq, label, author in history
        ]
    else:
        lines.append("_(no history)_")
    lines.append("")
    return "\n".join(lines)


def write_bug_report(
    root: Path,
    *,
    state: GameState,
    actor: str | None,
    report: BugReportInput,
    now: float,
    save_name: str | None = None,
    history: Sequence[tuple[int, str, str | None]] = (),
) -> Path:
    """Zapisuje zgłoszenie w nowym podkatalogu ``root``; zwraca jego ścieżkę.

    ``history`` = ostatnie kroki historii (``StateService.recent_steps``) w kolejności od
    najstarszego: trafiają do ``report.md`` i ``history.json``, żeby po fakcie było widać, co
    gracz zrobił przed kliknięciem. Zrzut jest dekodowany PRZED utworzeniem katalogu — zły
    zrzut => ``ValueError`` i nic nie zostaje na dysku.
    """
    png = decode_png(report.screenshot) if report.screenshot else None
    created = datetime.fromtimestamp(now, tz=UTC)
    base = f"{created:%Y-%m-%d_%H-%M-%S}_{_slug(actor or 'host')}"
    root.mkdir(parents=True, exist_ok=True)
    suffix = 1
    while True:
        folder = root / (base if suffix == 1 else f"{base}_{suffix}")
        try:
            folder.mkdir()
        except FileExistsError:
            suffix += 1
            continue
        break

    reporter = _reporter_label(state, actor)
    (folder / REPORT_FILE).write_text(
        _report_markdown(
            created=created,
            reporter=reporter,
            state=state,
            save_name=save_name,
            report=report,
            history=history,
        ),
        encoding="utf-8",
    )
    if png is not None:
        (folder / SCREENSHOT_FILE).write_bytes(png)
    (folder / "client.json").write_text(
        json.dumps({"reporter": reporter, **report.client}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (folder / STATE_FILE).write_text(state.model_dump_json(indent=2), encoding="utf-8")
    (folder / HISTORY_FILE).write_text(
        json.dumps(history_rows(history), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return folder


def find_report(root: Path, report_id: str) -> Path:
    """Folder of the report ``report_id`` directly under ``root``.

    Raises:
        ValueError: the id would leave the reports folder (``..``, a separator).
        FileNotFoundError: no such report folder.
    """
    if not report_id or report_id in (".", "..") or "/" in report_id or "\\" in report_id:
        raise ValueError(f"Invalid bug report id: {report_id!r}")
    folder = (root / report_id).resolve()
    if folder.parent != root.resolve():
        raise ValueError(f"Invalid bug report id: {report_id!r}")
    if not folder.is_dir():
        raise FileNotFoundError(f"No bug report {report_id!r}.")
    return folder


def read_report(folder: Path) -> BugReportSummary:
    """Summary of one report folder for ``GET /bug-report`` (missing files are tolerated).

    A report is a folder with ``report.md``; captures from before T-0283 have no
    ``history.json`` and no state save, and still list.
    """
    reporter: str | None = None
    description = ""
    path = folder / REPORT_FILE
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if line.startswith("- **Reporter:**"):
                reporter = line.split("**Reporter:**", 1)[1].strip() or None
                break
        head = text.split("## Description", 1)
        if len(head) == 2:
            body: list[str] = []
            for line in head[1].splitlines():
                if line.startswith("## "):
                    break
                body.append(line)
            description = " ".join(" ".join(body).split())[:DESCRIPTION_HEAD]
    return BugReportSummary(report_id=folder.name, reporter=reporter, description=description)


def list_reports(root: Path) -> list[BugReportSummary]:
    """Every report under ``root``, newest first (folder names start with the timestamp)."""
    if not root.is_dir():
        return []
    folders = sorted(
        (p for p in root.iterdir() if p.is_dir() and (p / REPORT_FILE).is_file()),
        key=lambda p: p.name,
        reverse=True,
    )
    return [read_report(folder) for folder in folders]


def state_save(folder: Path) -> Path:
    """Path to a normal save of the report's state (what ``AppContext.load_copy`` opens).

    ``state.json`` is the snapshot a human reads; the save is built from it on the FIRST load
    and kept next to it (``state.db``), so a later load only copies it;
    nobody plays in this file itself.

    Raises:
        FileNotFoundError: the report has no ``state.json``.
        ValueError: ``state.json`` is unreadable or not a ``GameState``.
    """
    source = folder / STATE_FILE
    if not source.is_file():
        raise FileNotFoundError(f"Bug report {folder.name!r} has no {STATE_FILE}.")
    save = folder / SAVE_FILE
    if save.is_file():
        return save
    try:
        state = GameState.model_validate_json(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        # Without the validator's text: it quotes values of the state (hands, private deals).
        raise ValueError(f"Cannot read {source.name} of {folder.name!r}.") from exc
    temp = folder / f"{SAVE_FILE}.tmp"
    temp.unlink(missing_ok=True)
    store = EventStore(temp)
    try:
        store.commit(state, label=f"bug-report:{folder.name}")
    finally:
        store.close()
    temp.replace(save)
    return save
