"""Backend dla testów E2E (Playwright): ``uv run python scripts/e2e_server.py [--port 8100]``.

Celowo ODIZOLOWANY od gry użytkownika (``python -m src.api``):
- inny port (domyślnie 8100, nie 8000) i NIE zabija procesów trzymających port,
- historia w SQLite w pamięci (``EventStore()``), katalog zapisów tymczasowy —
  ``saves/`` z partiami użytkownika nie jest czytany ani zapisywany,
- każdy start = pusty stan, więc testy są powtarzalne.

``--seed-saves DIR`` (T-0256): kopiuje zapisane partie wymienione w indeksach snapshotów pod ``DIR``
(``*/index.json``) do tymczasowego katalogu zapisów, żeby sweep decyzyjnych okien mógł wczytać każdy
snapshot przez ``POST /saves/load``. Tymczasowy katalog jest usuwany po zakończeniu, gdy seeding był
włączony (inaczej każdy przebieg zostawiałby setki megabajtów w ``%TEMP%``).

Uruchamiany automatycznie przez ``frontend/playwright.config.ts`` (``webServer``).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

import uvicorn

# Skrypt odpalany ścieżką (nie ``-m``): katalog repo na ``sys.path``, żeby działało ``src.*``.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.api.app import create_app  # noqa: E402
from src.api.bot_runner import (  # noqa: E402
    BotChoiceError,
    BotOverride,
    bot_override_from_cli,
)
from src.core.registry import StaticDataRegistry  # noqa: E402

# Frozen server clock for the seeded window sweep (T-0500). SWEEP_NOW mirrors the dump
# clock the snapshot saves were written with (tests/factions/flow_harness.py:130, also the
# fuzz driver), so a dumped window's age at this ``now`` starts near zero. With
# ``--seed-saves`` every loaded window is additionally re-stamped to this moment
# (AppContext.restamp_windows_on_load) - defensive for saves dumped under another clock -
# and ``now`` never advances, so no reaction pause / held play expires before its shot.
SWEEP_NOW = 1_000_000.0


def indexed_saves(source: Path) -> set[str] | None:
    """The save files the snapshot indexes under ``source`` name, or ``None`` when there are none.

    Only these are seeded: ``POST /saves/load`` ends by listing the whole saves directory
    (``get_saves`` reads every ``.db`` to describe it), and a fuzz folder still holds thousands of
    unindexed files during a re-run — copying them would make every load ~10 s slower.
    """
    indexes = sorted(source.glob("*/index.json"))
    if not indexes:
        return None
    names: set[str] = set()
    for index in indexes:
        try:
            document = json.loads(index.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for entry in (document.get("keys") or {}).values():
            for name in entry.get("files") or ():
                names.add(str(name))
            for variant in entry.get("variants") or ():
                name = variant.get("file")
                if name:
                    names.add(str(name))
    return names


def seed_saves(source: Path, target: Path) -> tuple[int, int]:
    """Copy the snapshot files under ``source`` into ``target`` (flat, names as recorded).

    Returns ``(copied, skipped)``. A file already present with the same bytes is counted as
    skipped; the same name with different bytes is a duplicate snapshot and raises ``ValueError``
    (two indexed saves would overwrite each other in the flat saves directory).
    """
    if not source.is_dir():
        raise ValueError(f"--seed-saves: not a directory: {source}")
    wanted = indexed_saves(source)
    copied = 0
    skipped = 0
    for path in sorted(source.glob("**/*.db")):
        if wanted is not None and path.name not in wanted:
            continue
        destination = target / path.name
        if destination.exists():
            if destination.stat().st_size != path.stat().st_size or (
                destination.read_bytes() != path.read_bytes()
            ):
                raise ValueError(
                    f"--seed-saves: two different snapshots share the name {path.name!r}"
                )
            skipped += 1
            continue
        shutil.copy2(path, destination)
        copied += 1
    return copied, skipped


def main() -> None:
    """Startuje świeży backend (pusty stan, zapis w pamięci) na wskazanym porcie."""
    parser = argparse.ArgumentParser(prog="scripts/e2e_server.py")
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument(
        "--seed-saves",
        type=Path,
        default=None,
        metavar="DIR",
        help=(
            "copy the saved games the snapshot indexes (*/index.json) under DIR name into the "
            "temporary saves directory"
        ),
    )
    parser.add_argument(
        "--bots",
        action="store_true",
        help="run the bot loop, so BOT seats play on their own (the trailer's bot shots, T-0278)",
    )
    parser.add_argument(
        "--bot-workers",
        type=int,
        default=2,
        help=(
            "bot worker processes with --bots (default 2, not every core: the trailer records the "
            "screen with ffmpeg at the same time)"
        ),
    )
    parser.add_argument(
        "--bot",
        metavar="NAME[:key=value,...]",
        default=None,
        help=(
            "bot algorithm for every BOT seat with --bots, passed through bot_override_from_cli "
            "(the same NAME[:key=value,...] syntax as the live server's --bot)"
        ),
    )
    parser.add_argument(
        "--saves-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help=(
            "write the server's saves into DIR instead of a temporary directory (the monkey "
            "harness copies a failing game's save out of it)"
        ),
    )
    args = parser.parse_args()
    if args.bot is not None and not args.bots:
        raise SystemExit("--bot requires --bots (it overrides the bot seats of the running loop).")
    bot_override: BotOverride | None = None
    if args.bot is not None:
        try:
            bot_override = bot_override_from_cli(args.bot)
        except BotChoiceError as exc:
            raise SystemExit(str(exc)) from exc
    seeded = args.seed_saves is not None
    created_temp = args.saves_dir is None
    if args.saves_dir is not None:
        args.saves_dir.mkdir(parents=True, exist_ok=True)
        saves_dir = args.saves_dir
    else:
        saves_dir = Path(tempfile.mkdtemp(prefix="custodian-e2e-"))
    try:
        if args.seed_saves is not None:
            try:
                copied, skipped = seed_saves(args.seed_saves, saves_dir)
            except ValueError as exc:
                raise SystemExit(str(exc)) from exc
            print(
                f"[e2e] Seeded {copied} saved games from {args.seed_saves}"
                + (f" ({skipped} already present)" if skipped else "")
            )
        registry = StaticDataRegistry()
        bot_config = (
            registry.engine_config.bot.model_copy(update={"workers": max(1, args.bot_workers)})
            if args.bots
            else None
        )
        frozen_now = (lambda: SWEEP_NOW) if seeded else None
        app = create_app(
            registry=registry,
            saves_dir=saves_dir,
            bug_reports_dir=saves_dir / "bug_reports",
            bots=args.bots,
            bot_override=bot_override,
            bot_config=bot_config,
            now=frozen_now,
        )
        if seeded:
            # Sweep-only opt-in (T-0500): re-stamp a loaded save's reaction windows to the
            # frozen now. create_app has no such parameter, so the seeded server flips the
            # flag on its AppContext directly; every other server keeps the default (off).
            app.state.ctx.restamp_windows_on_load = True
        print(f"[e2e] Fresh backend on 127.0.0.1:{args.port} (saves: {saves_dir})")
        uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    finally:
        if seeded and created_temp:
            shutil.rmtree(saves_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
