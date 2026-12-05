"""PAX 1.0 Alliance notes: one version per faction, the official note for the rest (R67.6).

The ten Black Spectrum Alliance entries all point at the generic ``<color>_an`` template in the
asset data. They are NOT errata: each is a separate component under its own id, and the seat of
that faction receives it instead of the colour template. A faction without a BSP version keeps
the official Alliance (text and official effect). An official game is untouched.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from src.core import (
    chronicle,
    game_setup,
    promissory_notes,
    promissory_play,
    reaction_pause,
    rules_hooks,
    variants,
)
from src.core.components import ComponentCategory
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, PlayerState
from src.core.reaction_cards import OpenWindow
from src.core.registry import StaticDataRegistry

DATA = Path("assets/data/promissory_notes/black_spectrum.json")
GENERIC_ALLIANCE = "<color>_an"


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


def _bsp_notes() -> dict[str, dict[str, Any]]:
    raw: object = json.loads(DATA.read_text(encoding="utf-8"))
    assert isinstance(raw, list)
    notes: dict[str, dict[str, Any]] = {}
    for entry in raw:
        if isinstance(entry, dict) and isinstance(entry.get("alias"), str):
            notes[entry["alias"]] = entry
    return notes


def _faction_notes() -> dict[str, str]:
    manifest = variants.pax_manifest()
    assert manifest is not None
    return dict(manifest.faction_notes[ComponentCategory.PROMISSORY_NOTE][GENERIC_ALLIANCE])


def _state(seats: dict[str, tuple[str, str]]) -> GameState:
    return GameState(
        players={
            player_id: PlayerState(player_id=player_id, color=color, faction=faction)
            for player_id, (color, faction) in seats.items()
        }
    )


def _alliance_notes(hand: list[str]) -> list[str]:
    return [note for note in hand if note.endswith("_an") or "_alliance" in note]


def test_pax_alliance_follows_the_owner_faction(pax: StaticDataRegistry) -> None:
    state = _state(
        {"p1": ("red", "letnev"), "p2": ("blue", "sol"), "p3": ("green", "hacan")}
    )
    dealt = game_setup.deal_promissory_notes(state, pax)
    bsp = _bsp_notes()

    letnev = dealt.players["p1"].private.promissory_notes
    sol = dealt.players["p2"].private.promissory_notes
    hacan = dealt.players["p3"].private.promissory_notes

    assert _alliance_notes(letnev) == ["bsp_letnev_alliance"]
    assert _alliance_notes(sol) == ["bsp_sol_alliance"]
    assert _alliance_notes(hacan) == ["green_an"]

    # The text and the identity are the BSP ones for the ten factions.
    name, text = promissory_play.note_text(dealt, pax, "bsp_letnev_alliance")
    assert name == bsp["bsp_letnev_alliance"]["name"]
    assert text == bsp["bsp_letnev_alliance"]["text"]
    name, sol_text = promissory_play.note_text(dealt, pax, "bsp_sol_alliance")
    assert name == bsp["bsp_sol_alliance"]["name"]
    assert sol_text == bsp["bsp_sol_alliance"]["text"]
    assert text != sol_text

    # A faction without a BSP version keeps the official Alliance text.
    official_card = pax.catalog.get(ComponentCategory.PROMISSORY_NOTE, GENERIC_ALLIANCE)
    assert official_card is not None
    name, text = promissory_play.note_text(dealt, pax, "green_an")
    assert name == "Alliance"
    assert text == (official_card.texts.get("text") or "").replace("<color>", "green")

    # Owner resolution: the faction version belongs to the player of that faction.
    assert promissory_play.resolve(dealt, pax, "bsp_letnev_alliance") == (
        "bsp_letnev_alliance",
        "p1",
    )
    assert promissory_play.resolve(dealt, pax, "green_an") == (GENERIC_ALLIANCE, "p3")


def test_every_faction_alliance_text_is_distinct(pax: StaticDataRegistry) -> None:
    by_faction = _faction_notes()
    bsp = _bsp_notes()
    texts: list[str] = []
    for index, (faction, own_id) in enumerate(sorted(by_faction.items())):
        color = f"c{index}"
        state = _state({"p1": (color, faction)})
        hand = game_setup.common_promissory_hand(pax, color, faction)
        assert own_id in hand
        assert f"{color}_an" not in hand
        assert pax.catalog.get(ComponentCategory.PROMISSORY_NOTE, own_id) is not None
        name, text = promissory_play.note_text(state, pax, own_id)
        assert name == bsp[own_id]["name"]
        assert text == bsp[own_id]["text"]
        texts.append(text)
    # No colour shares another faction's Alliance text.
    assert len(by_faction) == 10
    assert len(set(texts)) == 10


def test_variant_data_carries_each_faction_alliance(pax: StaticDataRegistry) -> None:
    bsp = _bsp_notes()
    entries = pax.variant_entries
    for own_id in _faction_notes().values():
        entry = entries[f"promissory_notes:{own_id}"]
        assert entry.get("name") == bsp[own_id]["name"]
        assert entry.get("text") == bsp[own_id]["text"]
    # Not an in-place errata: the official colour template stays official.
    assert "promissory_notes:<color>_an" not in pax.variant_replaced


def test_official_alliance_effect_stays_where_there_is_no_faction_version(
    pax: StaticDataRegistry, official: StaticDataRegistry
) -> None:
    rules_hooks.bind_registry(pax)
    try:
        # Factions without a BSP version keep the official Alliance and its official effect.
        assert rules_hooks.effect_for(f"promissory_notes:{GENERIC_ALLIANCE}") is not None
        # A faction version has no coded effect yet (manual until T-0077 / P5).
        assert rules_hooks.effect_for("promissory_notes:bsp_letnev_alliance") is None
    finally:
        rules_hooks.bind_registry(official)


def _pause_state(alliance_owner: str) -> GameState:
    """``alliance_owner`` seated with the Mahact; another seat holds any note."""
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="purple", faction="mahact"),
            "p2": PlayerState(player_id="p2", color="red", faction=alliance_owner),
            "p3": PlayerState(player_id="p3", color="green", faction="sol"),
        }
    )
    state.players["p3"].private.promissory_notes = ["green_ps"]
    return state


def test_uncoded_pax_alliance_does_not_open_a_reaction_pause(
    pax: StaticDataRegistry, official: StaticDataRegistry
) -> None:
    window = OpenWindow(GameEvent.COMBAT_WON, Moment.AFTER, {})
    state = _pause_state("mentak")
    points = set(reaction_pause.PAUSE_POINTS[(GameEvent.COMBAT_WON, Moment.AFTER)])

    rules_hooks.bind_registry(official)
    assert reaction_pause.eligible_players(state, official, window) == []

    rules_hooks.bind_registry(pax)
    try:
        # bsp_mentak_alliance reacts at combat.won/after in its text but has no coded effect.
        assert promissory_play.faction_note_owners(state, pax, points) == set()
        assert reaction_pause.eligible_players(state, pax, window) == []
    finally:
        rules_hooks.bind_registry(official)


def test_coded_official_faction_note_still_opens_the_agenda_pause(
    official: StaticDataRegistry,
) -> None:
    window = OpenWindow(GameEvent.AGENDA_REVEALED, Moment.AFTER, {})
    state = _pause_state("xxcha")  # Political Favor reacts at agenda.revealed
    rules_hooks.bind_registry(official)
    assert "p3" in reaction_pause.eligible_players(state, official, window)


def test_mahact_cannot_receive_a_pax_faction_alliance(
    pax: StaticDataRegistry, official: StaticDataRegistry
) -> None:
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="purple", faction="mahact"),
            "p2": PlayerState(player_id="p2", color="red", faction="letnev"),
        }
    )
    promissory_notes.set_hand(state, "p2", ["bsp_letnev_alliance", "red_an"])
    rules_hooks.bind_registry(pax)
    try:
        assert promissory_notes.can_receive(state, "p1", "bsp_letnev_alliance") is False
        assert promissory_notes.can_receive(state, "p1", "red_an") is False
        with pytest.raises(ValueError, match="Alliance"):
            promissory_notes.transfer(state, "p2", "p1", "bsp_letnev_alliance")
        assert promissory_notes.giveable(state, "p2", "p1") == []
    finally:
        rules_hooks.bind_registry(official)


def test_chronicle_recognises_a_pax_faction_alliance(
    pax: StaticDataRegistry, official: StaticDataRegistry
) -> None:
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="purple", faction="mahact"),
            "p2": PlayerState(player_id="p2", color="red", faction="letnev"),
        }
    )
    state.players["p1"].promissory_notes_in_play = ["bsp_letnev_alliance"]
    rules_hooks.bind_registry(pax)
    try:
        assert chronicle.pact_between(state, "p1", "p2") == "Alliance"
        state.players["p1"].promissory_notes_in_play = ["bsp_sol_alliance"]
        assert chronicle.pact_between(state, "p1", "p2") is None  # Sol is not seated
    finally:
        rules_hooks.bind_registry(official)
    state.players["p1"].promissory_notes_in_play = ["red_an"]
    assert chronicle.pact_between(state, "p1", "p2") == "Alliance"


def test_official_game_keeps_the_official_alliance_for_every_colour(
    official: StaticDataRegistry,
) -> None:
    seats = {"p1": ("red", "letnev"), "p2": ("blue", "sol"), "p3": ("green", "hacan")}
    dealt = game_setup.deal_promissory_notes(_state(seats), official)
    official_card = official.catalog.get(ComponentCategory.PROMISSORY_NOTE, GENERIC_ALLIANCE)
    assert official_card is not None
    for player_id, (color, _faction) in seats.items():
        hand = dealt.players[player_id].private.promissory_notes
        assert _alliance_notes(hand) == [f"{color}_an"]
        name, text = promissory_play.note_text(dealt, official, f"{color}_an")
        assert name == "Alliance"
        assert text == (official_card.texts.get("text") or "").replace("<color>", color)
    assert official.variant_entries == {}
    assert official.variant_replaced == {}
