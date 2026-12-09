"""Promuje zgłoszenie błędu do stałego fixture'a regresyjnego (T-0283).

Użycie::

    uv run python scripts/bug_case.py bug_reports/2026-11-11_21-12-40_p1 warfare-card-stuck

Kopiuje do ``tests/fixtures/bug_cases/<slug>/`` migawkę stanu (``state.json``), historię
(``history.json``) i tekst raportu (``report.md``) — BEZ zrzutu ekranu (duży, niepotrzebny w
repozytorium). Potem dopisz test, który nazywa ten folder (strażnik w
``tests/bug_cases/test_bug_cases.py`` tego wymaga), np.::

    from tests.bug_cases.harness import legal_moves, load_case

    def test_warfare_card_stuck() -> None:
        client, state = load_case("warfare-card-stuck")
        ...

Fixture to migawka stanu, nie dziennik akcji: odtwarzamy stan, nie powtarzamy kliknięć.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

# Skrypt odpalany ścieżką (nie ``-m``): katalog repo na ``sys.path``, żeby działało ``src.*``.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.game_state import GameState

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "bug_cases"
"""Where promoted cases live (committed; created on demand)."""

COPIES = ("state.json", "history.json", "report.md")
"""Files a fixture keeps: the state snapshot, what happened before, the report text."""

_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
"""A folder name: lowercase letters, digits and ``-`` (readable in a test and in git)."""


def promote(
    report_dir: Path, slug: str, *, root: Path = FIXTURES, force: bool = False
) -> Path:
    """Copies the report at ``report_dir`` to ``root/<slug>``; returns the fixture folder.

    Raises:
        ValueError: bad slug, missing/unreadable ``state.json``, or an existing folder without
            ``force``; nothing is written before every check passes.
    """
    if not _SLUG.fullmatch(slug):
        raise ValueError(
            f"Invalid case name {slug!r}: use lowercase letters, digits and '-', up to 64 chars."
        )
    source = report_dir / "state.json"
    if not source.is_file():
        raise ValueError(f"{report_dir} is not a bug report: no state.json.")
    try:
        GameState.model_validate_json(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read {source}: {exc}") from exc
    target = root / slug
    if target.exists() and not force:
        raise ValueError(f"{target} already exists; pass --force to overwrite it.")
    target.mkdir(parents=True, exist_ok=True)
    for name in COPIES:
        copy = report_dir / name
        if copy.is_file():
            shutil.copy2(copy, target / name)
    return target


def main(argv: list[str] | None = None) -> int:
    """CLI: ``bug_case.py <report_dir> <slug> [--root DIR] [--force]``."""
    parser = argparse.ArgumentParser(prog="scripts/bug_case.py", description=__doc__)
    parser.add_argument("report_dir", type=Path, help="report folder from bug_reports/")
    parser.add_argument("slug", help="fixture name (lowercase letters, digits, '-')")
    parser.add_argument(
        "--root",
        type=Path,
        default=FIXTURES,
        metavar="DIR",
        help="fixtures root (default: tests/fixtures/bug_cases)",
    )
    parser.add_argument(
        "--force", action="store_true", help="overwrite an existing fixture folder"
    )
    args = parser.parse_args(argv)
    try:
        target = promote(args.report_dir, args.slug, root=args.root, force=args.force)
    except ValueError as exc:
        print(f"[bug-case] {exc}", file=sys.stderr)
        return 2
    print(f"[bug-case] Fixture written to {target}")
    print(f"[bug-case] Now add a test that names {args.slug!r} (tests/bug_cases/).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
