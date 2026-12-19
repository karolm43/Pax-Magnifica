"""Promotes a bug report into a permanent regression fixture (T-0283, T-0747).

Usage::

    uv run python scripts/bug_case.py bug_reports/2026-11-11_21-12-40_p1 warfare-card-stuck

Copies into ``tests/fixtures/bug_cases/<slug>/`` the state snapshot (``state.json``), the
history (``history.json``) and the report text (``report.md``), plus ``state_before.json``,
``client.json`` and ``request.json`` when the report has them - NEVER the screenshot (large, not
needed in the repository). For a hand-made report, add a test that names this folder (the guard
``tests/bug_cases/test_bug_cases.py`` requires it), e.g.::

    from tests.bug_cases.harness import legal_moves, load_case

    def test_warfare_card_stuck() -> None:
        client, state = load_case("warfare-card-stuck")
        ...

An automatic playtest report (T-0745: ``client.json`` with ``"auto": true`` and
``"kind": "invariant" | "stall"``) can also get its regression test in one command with
``--write-test``: one function is appended to ``tests/bug_cases/test_auto_cases.py`` that stands
in the reported state and asserts the breach is gone, marked ``xfail(strict=True)`` until the
fixing ticket removes the mark. Client automatic reports (T-0746: ``server-5xx``/``ui-crash``)
have no state predicate; promote them without ``--write-test``.

A fixture is a state snapshot, not an action log: we replay the state, never the clicks.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

# Skrypt odpalany ścieżką (nie ``-m``): katalog repo na ``sys.path``, żeby działało ``src.*``.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.game_state import GameState

REPO = Path(__file__).resolve().parent.parent
FIXTURES = REPO / "tests" / "fixtures" / "bug_cases"
"""Where promoted cases live (committed; created on demand)."""

AUTO_TEST_FILE = REPO / "tests" / "bug_cases" / "test_auto_cases.py"
"""Default target of ``--write-test``: generated strict-xfail tests for automatic reports."""

COPIES = (
    "state.json",
    "state_before.json",
    "client.json",
    "history.json",
    "request.json",
    "report.md",
)
"""Files a fixture keeps: snapshots, report metadata, history, request and report text."""

REPRO_BODY_LIMIT = 400
"""Characters of the request body shown in the generated test's reproduction comment."""

AUTO_KINDS = ("invariant", "stall")
"""Server breach kinds of an automatic playtest report (``src/api/playtest_watch.py``).

The only kinds ``--write-test`` can generate; shared with ``tests/bug_cases/harness.py`` so a
client automatic report (T-0746: ``server-5xx``/``ui-crash``) stays under the generic guard.
"""

_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
"""A folder name: lowercase letters, digits and ``-`` (readable in a test and in git)."""

AUTO_TEST_HEADER = '''"""Automatic regression tests promoted from playtest bug reports (T-0747).

Written by ``scripts/bug_case.py --write-test``: each function stands in the reported state and
asserts the breach is gone. The strict xfail marks an open bug; the fixing ticket removes the mark
and sets ``"fixed": true`` in the fixture's ``client.json`` (until then the generic guard in
``test_bug_cases.py`` skips the open automatic report).
"""

from __future__ import annotations

import pytest
'''


def _check_state(source: Path) -> None:
    """Validates a snapshot file as a ``GameState``; raises ``ValueError`` when unreadable."""
    try:
        GameState.model_validate_json(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read {source}: {exc}") from exc


def _read_json_dict(path: Path) -> dict[str, object] | None:
    """Parsed JSON object at ``path``; ``None`` when missing, unreadable or not an object."""
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _auto_client(folder: Path) -> dict[str, object] | None:
    """The ``client.json`` dict of an automatic report (``auto: true``), else ``None``."""
    client = _read_json_dict(folder / "client.json")
    if client is None or client.get("auto") is not True:
        return None
    return client


def auto_kind(folder: Path) -> str | None:
    """Breach kind of an automatic playtest report, or ``None`` for a normal/hand-made report."""
    client = _auto_client(folder)
    if client is None:
        return None
    kind = client.get("kind")
    return kind if isinstance(kind, str) and kind in AUTO_KINDS else None


def _test_name(slug: str) -> str:
    return "test_auto_" + slug.replace("-", "_")


def _read_request(folder: Path) -> dict[str, object] | None:
    """The ``request.json`` dict of an automatic report (T-0757), or ``None``."""
    return _read_json_dict(folder / "request.json")


def _one_line(value: object) -> str:
    return " ".join(str(value).split())


def _request_note(request: dict[str, object] | None) -> str:
    """Indented comment naming the request that produced the report (T-0757), when present."""
    if request is None:
        return ""
    method = _one_line(request.get("method") or "?")
    path = _one_line(request.get("path") or "?")
    actor = _one_line(request.get("actor") or "host")
    body = json.dumps(request.get("body"), ensure_ascii=False, sort_keys=True)
    if len(body) > REPRO_BODY_LIMIT:
        body = body[:REPRO_BODY_LIMIT] + "…"
    return f"    # Reproduce: {method} {path} (actor {actor}), body {body}\n"


def auto_test_entry(
    slug: str,
    kind: str,
    *,
    has_before: bool = False,
    request: dict[str, object] | None = None,
) -> str:
    """Python source of the strict-xfail regression test for one automatic report.

    The report carries the two snapshots and display-only history labels, not the move between
    them (``api/playtest_watch.py`` writes no action). The test therefore stands in the reported
    ``state.json``; the docstring states that limitation when ``state_before.json`` exists.
    When ``request.json`` is present, the request that caused the report is kept as a
    reproduction comment (T-0757).
    """
    name = _test_name(slug)
    if kind == "invariant":
        check = "    Asserts that the runtime invariants hold in the reported state.\n"
        body = (
            "    from src.core.invariants import state_violations\n"
            "    from tests.bug_cases.harness import load_state\n"
            "\n"
            f'    state = load_state("{slug}")\n'
            "    assert state_violations(state) == []\n"
        )
    elif kind == "stall":
        check = "    Asserts that some player has a blocking wait reason in the reported state.\n"
        body = (
            "    from src.core.actor import describe_wait_reasons\n"
            "    from src.core.registry import StaticDataRegistry\n"
            "    from tests.bug_cases.harness import load_state\n"
            "\n"
            f'    state = load_state("{slug}")\n'
            "    reasons = describe_wait_reasons(state, StaticDataRegistry())\n"
            "    assert any(reason.blocking for reason in reasons)\n"
        )
    else:
        raise ValueError(f"Unknown automatic report kind {kind!r}.")
    if has_before:
        note = (
            "    The report keeps ``state_before.json`` but not the move between the snapshots,\n"
            "    so a fix in that move that prevents this state cannot flip the test to XPASS;\n"
            f'    use ``load_state("{slug}", "state_before")`` to inspect the previous state.\n'
        )
    else:
        note = (
            "    The report carries no move to replay, so this test guards the reported state\n"
            "    directly; a fix in the move that produced it cannot flip the test to XPASS.\n"
        )
    repro = _request_note(request)
    return (
        f'@pytest.mark.xfail(strict=True, reason="{slug}: open bug")\n'
        f"def {name}() -> None:\n"
        f'    """Automatic playtest bug report ``{slug}`` ({kind}): expected to fail until fixed.\n'
        "\n"
        f"{check}"
        "\n"
        f"{note}"
        '    """\n'
        f"{repro}"
        f"{body}"
    )


def _continues_entry(line: str) -> bool:
    """Whether ``line`` is part of a generated test body (indented or blank)."""
    return not line.strip() or line[:1] in (" ", "\t")


def _find_entry(lines: list[str], slug: str) -> tuple[int, int] | None:
    """Line range ``[start, end)`` of the generated test for ``slug`` in ``lines``."""
    marker = f'@pytest.mark.xfail(strict=True, reason="{slug}: open bug")'
    definition = f"def {_test_name(slug)}() -> None:"
    for index in range(len(lines) - 1):
        if lines[index].rstrip("\r\n") != marker:
            continue
        if lines[index + 1].rstrip("\r\n") != definition:
            continue
        end = index + 2
        while end < len(lines) and _continues_entry(lines[end]):
            end += 1
        while end > index + 2 and not lines[end - 1].strip():
            end -= 1
        return index, end
    return None


def ensure_auto_test(
    path: Path,
    slug: str,
    kind: str,
    *,
    has_before: bool = False,
    request: dict[str, object] | None = None,
) -> bool:
    """Writes the generated test for ``slug``; ``False`` when the file already matches.

    Keyed on slug + kind (and the before-snapshot/request notes): re-promoting the same case
    with another report kind or request replaces the stale function instead of leaving two
    definitions behind.
    """
    entry = auto_test_entry(slug, kind, has_before=has_before, request=request)
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(AUTO_TEST_HEADER + "\n\n" + entry, encoding="utf-8", newline="\n")
        return True
    existing = path.read_text(encoding="utf-8")
    lines = existing.splitlines(keepends=True)
    found = _find_entry(lines, slug)
    if found is None:
        text = existing.rstrip("\n") + "\n\n\n" + entry
    else:
        start, end = found
        if "".join(lines[start:end]) == entry:
            return False
        text = "".join(lines[:start]) + entry + "".join(lines[end:])
    path.write_text(text, encoding="utf-8", newline="\n")
    return True


def promote(
    report_dir: Path,
    slug: str,
    *,
    root: Path = FIXTURES,
    force: bool = False,
    write_test: bool = False,
    test_file: Path = AUTO_TEST_FILE,
) -> Path:
    """Copies the report at ``report_dir`` to ``root/<slug>``; returns the fixture folder.

    With ``write_test`` an automatic playtest report also gets a strict-xfail test appended to
    ``test_file`` (one function per case).

    Raises:
        ValueError: bad slug, missing/unreadable ``state.json`` (or ``state_before.json``), an
            existing folder without ``force``, ``write_test`` on a non-automatic report, or
            ``write_test`` on a client automatic report (promote it without ``--write-test``);
            nothing is written before every check passes.
    """
    if not _SLUG.fullmatch(slug):
        raise ValueError(
            f"Invalid case name {slug!r}: use lowercase letters, digits and '-', up to 64 chars."
        )
    source = report_dir / "state.json"
    if not source.is_file():
        raise ValueError(f"{report_dir} is not a bug report: no state.json.")
    _check_state(source)
    before = report_dir / "state_before.json"
    if before.is_file():
        _check_state(before)
    kind = auto_kind(report_dir)
    if write_test and kind is None:
        if _auto_client(report_dir) is not None:
            raise ValueError(
                f"{report_dir} is a client automatic bug report: client auto reports have no "
                "state predicate; promote without --write-test."
            )
        raise ValueError(
            f"{report_dir} is not an automatic bug report: client.json must have "
            '\'auto\': true and \'kind\': "invariant" or "stall"; write the test by hand.'
        )
    target = root / slug
    if target.exists() and not force:
        raise ValueError(f"{target} already exists; pass --force to overwrite it.")
    target.mkdir(parents=True, exist_ok=True)
    for name in COPIES:
        copy = report_dir / name
        if copy.is_file():
            shutil.copy2(copy, target / name)
    if write_test:
        assert kind is not None
        ensure_auto_test(
            test_file,
            slug,
            kind,
            has_before=before.is_file(),
            request=_read_request(report_dir),
        )
    return target


def main(argv: list[str] | None = None) -> int:
    """CLI: ``bug_case.py <report_dir> <slug> [--root DIR] [--force] [--write-test]``."""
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
    parser.add_argument(
        "--write-test",
        action="store_true",
        help="append a strict-xfail regression test for an automatic playtest report",
    )
    parser.add_argument(
        "--test-file",
        type=Path,
        default=AUTO_TEST_FILE,
        metavar="PATH",
        help="where --write-test appends the test (default: tests/bug_cases/test_auto_cases.py)",
    )
    args = parser.parse_args(argv)
    try:
        target = promote(
            args.report_dir,
            args.slug,
            root=args.root,
            force=args.force,
            write_test=args.write_test,
            test_file=args.test_file,
        )
    except ValueError as exc:
        print(f"[bug-case] {exc}", file=sys.stderr)
        return 2
    print(f"[bug-case] Fixture written to {target}")
    if args.write_test:
        print(f"[bug-case] Regression test ensured in {args.test_file}")
    else:
        print(f"[bug-case] Now add a test that names {args.slug!r} (tests/bug_cases/).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
