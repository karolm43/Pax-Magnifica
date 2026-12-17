"""A PAX card carries its own timing window, never the official one copied over (T-0210).

A PAX entry used to keep the replaced official card's ``abilityWindow`` while the real PAX
window sat at the start of ``abilityText``. The UI then printed the official window as the
section label and the PAX one as the first line of the text (two windows), and every reader of
the window field - ``components.build_timing_specs``, ``audit.timing_catalog``, the faction
component form - saw the official time.

The guard derives the PAX card list from ``assets/config/pax.json`` and reads the card text from
``assets/data`` (the only source of card wording): a PAX entry that HAS a window field must not
repeat a timing clause at the start of its text. ``KNOWN_WINDOWS`` pins every entry this ticket
fixed, so a silent revert of one of them fails here by name.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest

from src import config
from src.core import faction_components, variants
from src.core.components import ComponentCategory, ComponentRef
from src.core.game_events import classify_window
from src.core.registry import StaticDataRegistry
from src.core.timing_spec import TriggerKind, classify_trigger

#: Window field per data category (only these categories carry a timing window in the data;
#: promissory note texts start with their window on purpose - ``promissory_play`` reads it).
WINDOW_FIELD = {"leaders": "abilityWindow", "action_cards": "window"}
TEXT_FIELD = {"leaders": "abilityText", "action_cards": "text"}

#: Every entry this ticket fixed: the card's own window (``None`` = the card has no single
#: window of use, so the official leftover was removed). All other PAX leaders are listed in the
#: Result as unchanged because their window already matched the card.
KNOWN_WINDOWS: dict[str, str | None] = {
    "bsp_arboreccommander": (
        "After 1 or more other players place a command token in a system that contains 1 or "
        "more of your units with PRODUCTION:"
    ),
    "bsp_ghostagent": (
        "After a player activates a system that contains a non-delta, non-epsilon wormhole:"
    ),
    "bsp_l1z1xagent": (
        "After a player's BOMBARDMENT roll destroys 1 or more ground forces:"
    ),
    "bsp_letnevagent": "Before a player makes combat rolls:",
    "bsp_letnevcommander": "At the start of a space combat:",
    "bsp_mentakagent": "After the PILLAGE faction ability is used against another player:",
    "bsp_mentakcommander": "After you win a space combat:",
    "bsp_mentakhero": "At the start of a space combat:",
    "bsp_sardakkagent": "At the end of a player's tactical action:",
    "bsp_sardakkhero": "After the Move Ships step of your tactical action:",
    "bsp_solagent": "At the start of a ground combat round:",
    "bsp_winnucommander": "During combat:",
    "bsp_winnuhero": (
        "After you perform the secondary ability of another player's strategy card during "
        "their strategic action:"
    ),
    "bsp_xxchaagent": "At any time:",
    "bsp_l1z1xcommander": None,
    "bsp_solcommander": None,
    "bsp_xxchacommander": None,
}

I48S_WINDOW = "After a player's BOMBARDMENT roll destroys 1 or more ground forces:"


def _card_files(category: str) -> Iterator[dict[str, Any]]:
    for path in sorted((config.DATA_DIR / category).glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        for entry in raw if isinstance(raw, list) else [raw]:
            if isinstance(entry, dict):
                yield entry


def _entry_id(entry: dict[str, Any]) -> str | None:
    value = entry.get("id") or entry.get("alias")
    return value if isinstance(value, str) else None


def _pax_entries() -> Iterator[tuple[str, str, dict[str, Any]]]:
    """``(category, source, raw entry)`` for every windowed card of ``assets/config/pax.json``.

    A category without a window field (agendas, technologies, units, ...) cannot carry the
    copied-official-window bug and is not part of this guard.
    """
    manifest = variants.pax_manifest()
    assert manifest is not None, "PAX 1.0 content set requires assets/config/pax.json"
    for category, cards in manifest.cards.items():
        if category.value not in WINDOW_FIELD:
            continue
        by_source: dict[tuple[str, str], dict[str, Any]] = {}
        for entry in _card_files(category.value):
            entry_id = _entry_id(entry)
            source = entry.get("source")
            if entry_id is None or not isinstance(source, str):
                continue
            by_source[(entry_id, source)] = entry
        for entry_id, source in cards.items():
            found = by_source.get((entry_id, source))
            assert found is not None, f"{category.value}:{entry_id} is missing from {source}"
            yield category.value, source, found


def _leading_window(text: str) -> str | None:
    """The window clause printed at the very start of a card text, or ``None``.

    A printed window is its own line ending with ``:`` (``After a player activates a system:``,
    ``At any time:``). A sentence that merely starts with a time word (``During the Move Ships
    step, your ships may ...``) is the card's effect, not a window label.
    """
    first = text.split("\n", 1)[0].strip()
    if not first.endswith(":"):
        return None
    if classify_window(first) is not None:
        return first
    return first if classify_trigger(first) is not TriggerKind.UNCLASSIFIED else None


def _text(entry: dict[str, Any], category: str) -> str:
    return str(entry.get(TEXT_FIELD[category]) or "")


def test_the_guard_sees_the_pax_card_list() -> None:
    """Sanity: the guard reads the live manifest, not a hand-written list (paranoia check)."""
    seen = {(category, _entry_id(entry)) for category, _source, entry in _pax_entries()}
    assert ("leaders", "bsp_l1z1xagent") in seen
    assert len(seen) > 30


def test_no_pax_card_repeats_its_window_in_the_text() -> None:
    """The regression the ticket fixes: the PAX window must live in the field, once.

    Fails for a card that keeps the official ``abilityWindow`` (or any field) while its text
    starts with the card's own window - the UI then shows two windows and the engine reads the
    wrong time.
    """
    offenders: list[str] = []
    for category, _source, entry in _pax_entries():
        entry_id = _entry_id(entry)
        if entry.get(WINDOW_FIELD[category]) is None:
            continue
        leading = _leading_window(_text(entry, category))
        if leading is not None:
            offenders.append(f"{category}:{entry_id} -> {leading!r}")
    assert offenders == [], (
        "A PAX card repeats its timing window at the start of its text; move it into "
        f"{WINDOW_FIELD['leaders']}/{WINDOW_FIELD['action_cards']} (T-0210): {offenders}"
    )


@pytest.mark.parametrize(("entry_id", "window"), sorted(KNOWN_WINDOWS.items()))
def test_a_fixed_pax_card_carries_the_window_printed_on_the_card(
    entry_id: str, window: str | None
) -> None:
    """Every entry the ticket fixed keeps exactly the window it was given (no silent revert)."""
    entry = next(
        entry
        for category, _source, entry in _pax_entries()
        if category == "leaders" and _entry_id(entry) == entry_id
    )
    assert entry.get("abilityWindow") == window


def test_i48s_shows_one_window_and_uses_the_pax_time() -> None:
    """Done-when: I48S shows one window, and the engine reader sees the PAX time (BOMBARDMENT)."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    leader = registry.leaders["l1z1xagent"]  # the PAX version lives under the replaced id

    assert leader.ability_window == I48S_WINDOW
    assert not (leader.ability_text or "").startswith(I48S_WINDOW)
    assert faction_components.describe(registry, "leader", "l1z1xagent")[1].count(
        I48S_WINDOW
    ) == 1

    spec = registry.catalog.timing_spec(
        ComponentRef(ComponentCategory.LEADER, "l1z1xagent")
    )
    assert spec is not None
    assert spec.raw_text == I48S_WINDOW
    assert spec.source_field == "abilityWindow"
    assert spec.trigger is TriggerKind.AFTER

    # The official window ("After a player activates a system:") is gone from the PAX card.
    assert "after a player activates a system" not in (
        f"{leader.ability_window} {leader.ability_text}"
    ).lower()


def test_the_removed_official_windows_leave_no_timing_spec() -> None:
    """A PAX card with no single window of use gets no timing spec (Sol/2RAM/Qanoj)."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    for leader_id in ("solcommander", "l1z1xcommander", "xxchacommander"):
        ref = ComponentRef(ComponentCategory.LEADER, leader_id)
        assert registry.leaders[leader_id].ability_window is None, leader_id
        assert registry.catalog.timing_spec(ref) is None, leader_id


def test_the_pax_window_reaches_the_api_payload() -> None:
    """The component form (what the popover renders) prints one window for I48S."""
    from src.core.game_state import GameState, Phase, PlayerState

    registry = StaticDataRegistry(content_set=variants.PAX)
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={"p1": PlayerState(player_id="p1", color="red", faction="l1z1x")},
    )
    info = faction_components.form(state, registry, "p1", "leader", "l1z1xagent")
    text = str(info["text"])
    assert text.startswith(I48S_WINDOW)
    assert text.count(I48S_WINDOW) == 1
