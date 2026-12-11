"""Guard (T-0319): no disabled-only action-card alias outside ``assets/``.

Tests, engine code, scripts and the frontend may reference only action cards
from a game the player can start (official sources or PAX). An alias that
exists solely in a disabled homebrew deck must fail at once with file, line
and alias instead of passing for weeks without testing anything.
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

from src.audit.card_sources import (
    ALLOWED,
    VOCABULARY,
    Leak,
    disabled_only_action_card_ids,
    find_leaks,
)

ROOT: Path = Path(__file__).resolve().parent.parent


@cache
def _repo_leaks() -> tuple[Leak, ...]:
    """All disabled-only alias occurrences in this tree (scanned once)."""
    return tuple(find_leaks(ROOT))


def test_no_disabled_action_card_alias_outside_assets() -> None:
    """Every remaining occurrence outside ``assets/`` must be allowlisted."""
    unexpected = sorted(
        f"{leak.path}:{leak.line} {leak.alias}"
        for leak in _repo_leaks()
        if (leak.path, leak.alias) not in ALLOWED
    )
    assert not unexpected, (
        "Disabled-only action-card aliases outside assets "
        "(official replacement or an ALLOWED entry with a reason):\n" + "\n".join(unexpected)
    )


def test_allowlist_is_not_stale() -> None:
    """Every ALLOWED entry still occurs; an unused entry fails."""
    seen = {(leak.path, leak.alias) for leak in _repo_leaks()}
    stale = sorted(set(ALLOWED) - seen)
    assert not stale, "ALLOWED entries that no longer occur (remove them):\n" + "\n".join(
        f"{path} {alias}" for path, alias in stale
    )


def test_vocabulary_is_not_stale() -> None:
    """Every VOCABULARY word is still a disabled-only alias, else it is useless."""
    disabled = disabled_only_action_card_ids()
    stale = sorted(set(VOCABULARY) - disabled)
    assert not stale, (
        "VOCABULARY entries that are no longer disabled-only aliases "
        "(remove them):\n" + "\n".join(stale)
    )


def test_vocabulary_words_are_not_card_like() -> None:
    """No VOCABULARY key looks like a card id (digit or a deck suffix)."""
    deck_suffix = re.compile(r"(_acd\d*|_ds|_pax|_bsp|_\d+)$")
    card_like = sorted(
        word
        for word in VOCABULARY
        if any(char.isdigit() for char in word) or deck_suffix.search(word)
    )
    assert not card_like, (
        "VOCABULARY keys that look like card ids (digit / deck suffix such as "
        "_acd2, _ds, 2); card-like ids belong in per-file ALLOWED:\n" + "\n".join(card_like)
    )


def test_disabled_set_is_not_empty_and_excludes_official() -> None:
    """The disabled set is real: homebrew aliases in, official/PAX aliases out."""
    disabled = disabled_only_action_card_ids()
    assert disabled, "disabled-only action-card set must not be empty"
    assert "bounty" in disabled
    assert "sabotage1_acd2" in disabled
    assert "sabo1" not in disabled
    assert "bsp_bribery" not in disabled


def test_detects_a_planted_leak(tmp_path: Path) -> None:
    """A planted alias in a Python and a TSX file yields exactly two leaks."""
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "planted.py").write_text('card = "bounty"\n', encoding="utf-8")
    tsx_dir = tmp_path / "frontend" / "src"
    tsx_dir.mkdir(parents=True)
    (tsx_dir / "planted.tsx").write_text('export const card = "bounty";\n', encoding="utf-8")

    leaks = find_leaks(tmp_path)

    assert [(leak.path, leak.line, leak.alias) for leak in leaks] == [
        ("frontend/src/planted.tsx", 1, "bounty"),
        ("tests/planted.py", 1, "bounty"),
    ]
