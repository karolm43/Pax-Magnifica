"""PAX 1.0 Alliance is the official note (R67.6, corrected 2026-12-05).

In PAX every faction receives the official ``<color>_an`` Alliance with its official effect: the
holder may use the owner's commander ability and the note returns under the official rules. The
ten Black Spectrum ``bsp_<faction>_alliance`` entries are reminders of the BSP commander texts,
not cards - they are never dealt and have no code of their own. An official game is untouched.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from src.core import (
    chronicle,
    game_setup,
    promissory_notes,
    promissory_play,
    rules_hooks,
    triggers,
    variants,
)
from src.core.components import ComponentCategory
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, PlayerState, SystemState
from src.core.hooks import promissory_generic
from src.core.registry import StaticDataRegistry

LEADER_DATA = Path("assets/data/leaders/black_spectrum.json")
GENERIC_ALLIANCE = "<color>_an"
PAX_FACTIONS = (
    "arborec",
    "argent",
    "ghost",
    "l1z1x",
    "letnev",
    "mentak",
    "muaat",
    "sol",
    "winnu",
    "xxcha",
)


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture
def bound(pax: StaticDataRegistry, official: StaticDataRegistry) -> Iterator[None]:
    """Binds the PAX registry for the test and restores the official one afterwards."""
    rules_hooks.bind_registry(pax)
    yield
    rules_hooks.bind_registry(official)


def _entries(path: Path) -> dict[str, dict[str, Any]]:
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(raw, list)
    return {
        entry["id"]: entry
        for entry in raw
        if isinstance(entry, dict) and isinstance(entry.get("id"), str)
    }


def _state(seats: dict[str, tuple[str, str]]) -> GameState:
    return GameState(
        players={
            player_id: PlayerState(player_id=player_id, color=color, faction=faction)
            for player_id, (color, faction) in seats.items()
        }
    )


def _alliance_notes(hand: list[str]) -> list[str]:
    return [note for note in hand if note.endswith("_an") or "_alliance" in note]


# --- Every faction gets the official Alliance -------------------------------------------------


def test_every_faction_deals_the_official_alliance(pax: StaticDataRegistry) -> None:
    """All ten BSP factions and a control faction hold ``<color>_an``, never a BSP note."""
    for index, faction in enumerate((*PAX_FACTIONS, "hacan")):
        color = f"c{index}"
        dealt = game_setup.deal_promissory_notes(_state({"p1": (color, faction)}), pax)
        hand = dealt.players["p1"].private.promissory_notes
        assert _alliance_notes(hand) == [f"{color}_an"], faction


def test_the_bsp_alliance_entries_are_not_cards_in_pax(
    pax: StaticDataRegistry,
) -> None:
    manifest = variants.pax_manifest()
    assert manifest is not None
    chosen = manifest.cards[ComponentCategory.PROMISSORY_NOTE]
    assert not [note_id for note_id in chosen if note_id.endswith("_alliance")]
    for entry_id in (
        "bsp_arborec_alliance",
        "bsp_argent_alliance",
        "bsp_ghost_alliance",
        "bsp_l1z1x_alliance",
        "bsp_letnev_alliance",
        "bsp_mentak_alliance",
        "bsp_muaat_alliance",
        "bsp_sol_alliance",
        "bsp_winnu_alliance",
        "bsp_xxcha_alliance",
    ):
        assert pax.catalog.get(ComponentCategory.PROMISSORY_NOTE, entry_id) is None
    # The official template stays the official component: no in-place errata of `<color>_an`.
    assert f"promissory_notes:{GENERIC_ALLIANCE}" not in pax.variant_replaced
    # The per-faction note mechanism of T-0076 is gone, not left as an empty helper.
    assert not hasattr(pax.variant_plan, "faction_notes")
    assert not hasattr(manifest, "faction_notes")


# --- The official effect grants the PAX commander ---------------------------------------------


def test_pax_alliance_grants_the_owners_pax_commander(
    pax: StaticDataRegistry, official: StaticDataRegistry, bound: None
) -> None:
    state = _state({"p1": ("red", "letnev"), "p2": ("blue", "hacan")})
    promissory_notes.set_hand(state, "p1", ["red_an"])
    promissory_notes.transfer(state, "p1", "p2", "red_an")
    assert "red_an" in state.players["p2"].promissory_notes_in_play

    # Locked commander: the Alliance grants nothing yet.
    assert promissory_generic.alliance_commanders(state, "p2") == []
    state.players["p1"].leader_states = {"letnevcommander": "unlocked"}

    # The officer id is the official component id; in PAX its text is the BSP commander.
    assert promissory_generic.alliance_commanders(state, "p2") == ["letnevcommander"]
    bsp = _entries(LEADER_DATA)["bsp_letnevcommander"]
    assert pax.leaders["letnevcommander"].ability_text == bsp["abilityText"]
    assert pax.leaders["letnevcommander"].ability_text != (
        official.leaders["letnevcommander"].ability_text
    )
    source = rules_hooks.HookSource(rules_hooks.SOURCE_LEADER, "letnevcommander")
    assert source in rules_hooks.owned_sources(state, "p2")


def test_pax_alliance_returns_on_activation_with_structures_only(
    pax: StaticDataRegistry, bound: None
) -> None:
    state = _state({"p1": ("red", "letnev"), "p2": ("blue", "hacan")})
    state.systems = {
        "101": SystemState(position="101", system_id="19"),
        "102": SystemState(position="102", system_id="20"),
    }
    promissory_notes.set_hand(state, "p1", ["red_an"])
    promissory_notes.transfer(state, "p1", "p2", "red_an")

    # A system without the owner's units does not return the note.
    triggers.fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
        ctx={"player": "p2", "position": "102"},
    )
    assert "red_an" in state.players["p2"].promissory_notes_in_play

    # A structure alone is enough: a PDS on a planet of the owner returns the note.
    state.systems["101"].planet_units["primor"] = {"p1": {"pds": 1}}
    triggers.fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert "red_an" in state.players["p1"].private.promissory_notes
    assert "red_an" not in state.players["p2"].promissory_notes_in_play


# --- Hubris and the chronicle see the official note -------------------------------------------


def test_pax_hubris_forbids_and_purges_the_official_alliance(
    pax: StaticDataRegistry, bound: None
) -> None:
    state = _state({"p1": ("purple", "mahact"), "p2": ("red", "letnev")})
    promissory_notes.set_hand(state, "p2", ["red_an", "red_ps"])
    assert promissory_notes.can_receive(state, "p1", "red_an") is False
    with pytest.raises(ValueError, match="Alliance"):
        promissory_notes.transfer(state, "p2", "p1", "red_an")
    assert promissory_notes.giveable(state, "p2", "p1") == ["red_ps"]

    # Hubris purges the owner's own Alliance at setup.
    promissory_notes.set_hand(state, "p1", ["purple_an", "purple_ps"])
    triggers.fire(state, GameEvent.SETUP, Moment.DURING)
    assert state.players["p1"].private.promissory_notes == ["purple_ps"]
    assert "purple_an" in state.decks.purged


def test_pax_chronicle_recognises_the_official_alliance(
    pax: StaticDataRegistry, official: StaticDataRegistry
) -> None:
    state = _state({"p1": ("purple", "mahact"), "p2": ("red", "letnev")})
    state.players["p1"].promissory_notes_in_play = ["red_an"]
    rules_hooks.bind_registry(pax)
    try:
        assert chronicle.pact_between(state, "p1", "p2") == "Alliance"
    finally:
        rules_hooks.bind_registry(official)


# --- An official game is unchanged -------------------------------------------------------------


def test_official_game_keeps_the_official_alliance_for_every_colour(
    official: StaticDataRegistry,
) -> None:
    seats = {"p1": ("red", "letnev"), "p2": ("blue", "sol"), "p3": ("green", "hacan")}
    dealt = game_setup.deal_promissory_notes(_state(seats), official)
    official_card = official.catalog.get(
        ComponentCategory.PROMISSORY_NOTE, GENERIC_ALLIANCE
    )
    assert official_card is not None
    for player_id, (color, _faction) in seats.items():
        hand = dealt.players[player_id].private.promissory_notes
        assert _alliance_notes(hand) == [f"{color}_an"]
        name, text = promissory_play.note_text(dealt, official, f"{color}_an")
        assert name == "Alliance"
        assert text == (official_card.texts.get("text") or "").replace("<color>", color)
    assert official.variant_entries == {}
    assert official.variant_replaced == {}
