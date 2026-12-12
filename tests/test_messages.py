"""Player-facing error wording (T-0087): names instead of raw ids.

A rule error reaches the player as the HTTP 422 detail, so it names factions,
cards and systems the player can see. It never carries a raw player id
(``p1``), a card id, an internal code, or a Python list repr.
"""

from __future__ import annotations

import pathlib
import re

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    agenda_phase,
    board_edit,
    card_draw,
    command_tokens,
    extra_dice,
    messages,
    visibility,
)
from src.core.components import ComponentCategory
from src.core.event_store import EventStore
from src.core.game_state import (
    AgendaPhaseState,
    GameState,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.planet_stats import influence_of
from src.core.registry import StaticDataRegistry

PLAYER_ID = re.compile(r"\bp\d+\b")


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _state() -> GameState:
    return GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="arborec"),
        }
    )


def test_player_name_uses_faction_and_colour(registry: StaticDataRegistry) -> None:
    name = messages.player_name(_state(), registry, "p2")
    assert name == f"{registry.factions['arborec'].name} (blue)"
    assert not PLAYER_ID.search(name)


def test_player_name_of_a_stranger_is_plain_words() -> None:
    assert messages.player_name(_state(), None, "p99") == "that player"


def test_action_card_name_uses_the_card_name(registry: StaticDataRegistry) -> None:
    card = registry.catalog.get(ComponentCategory.ACTION_CARD, "sabo1")
    assert card is not None
    assert messages.action_card_name(registry, "sabo1") == card.name
    assert messages.action_card_name(registry, "no_such_card") == "that action card"


def test_system_name_uses_the_system_planets(registry: StaticDataRegistry) -> None:
    definition = next(s for s in registry.systems.values() if s.planets)
    planet = registry.planets[definition.planets[0]]
    state = _state()
    state.systems["18"] = SystemState(position="18", system_id=definition.id)
    text = messages.system_name(state, registry, "18")
    assert planet.name in text


def test_unknown_player_has_one_plain_form() -> None:
    with pytest.raises(ValueError) as excinfo:
        command_tokens.pool_count(_state(), "p99", "tactical")
    assert str(excinfo.value) == messages.UNKNOWN_PLAYER_MESSAGE
    assert not PLAYER_ID.search(str(excinfo.value))


def test_missing_action_card_names_the_card(registry: StaticDataRegistry) -> None:
    card = registry.catalog.get(ComponentCategory.ACTION_CARD, "sabo1")
    assert card is not None
    with pytest.raises(ValueError) as excinfo:
        card_draw.discard_specific_action_cards(_state(), "p1", ["sabo1"])
    assert str(excinfo.value) == f"You do not have {card.name} in your hand."
    assert "sabo1" not in str(excinfo.value)


def test_duplicate_command_token_names_player_and_system(
    registry: StaticDataRegistry,
) -> None:
    definition = next(s for s in registry.systems.values() if s.planets)
    planet = registry.planets[definition.planets[0]]
    system = SystemState(
        position="18", system_id=definition.id, command_tokens=["p1"]
    )
    state = _state()
    state.systems["18"] = system
    with pytest.raises(ValueError) as excinfo:
        command_tokens.place_token(state, system, "p1")
    text = str(excinfo.value)
    assert registry.factions["sol"].name in text
    assert planet.name in text
    assert not PLAYER_ID.search(text)


def _agenda_state(registry: StaticDataRegistry) -> GameState:
    """Agenda phase with speaker p2, so p3 votes first (as in test_agenda_phase)."""
    state = GameState(
        phase=Phase.AGENDA,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="arborec"),
            "p3": PlayerState(player_id="p3", color="green", faction="hacan"),
        },
        agenda=AgendaPhaseState(),
    )
    state.decks.agenda_deck = ["revolution", "secret"]
    state.decks.agenda_deck_seeded = True
    planets = [
        pid for pid in sorted(registry.planets) if influence_of(state, registry, pid) >= 1
    ][:3]
    state.systems["101"] = SystemState(
        position="101",
        system_id="1",
        planet_owners={planets[0]: "p1", planets[1]: "p2", planets[2]: "p3"},
    )
    return state


def test_vote_out_of_turn_names_the_voter(registry: StaticDataRegistry) -> None:
    state = agenda_phase.reveal_agenda(_agenda_state(registry), registry, "p2")
    with pytest.raises(ValueError) as excinfo:
        agenda_phase.cast_vote(state, registry, "p1", "for", [])
    text = str(excinfo.value)
    assert registry.factions["hacan"].name in text
    assert "turn to vote" in text
    assert not PLAYER_ID.search(text)


def test_fill_hidden_unknown_player_is_plain() -> None:
    with pytest.raises(ValueError) as excinfo:
        visibility.fill_hidden(
            _state(), hands={"p99": {"action_cards": []}}, decks={}, rng_seed=1
        )
    assert str(excinfo.value) == messages.UNKNOWN_PLAYER_MESSAGE


def test_board_edit_unknown_unit_is_plain() -> None:
    with pytest.raises(ValueError) as excinfo:
        board_edit.base_type_for_async("no_such_unit")
    assert str(excinfo.value) == "That unit type is not known."
    assert "no_such_unit" not in str(excinfo.value)


def test_extra_dice_unknown_source_is_plain() -> None:
    with pytest.raises(ValueError) as excinfo:
        extra_dice.assign([], {}, {"made_up_source": "auto"})
    assert str(excinfo.value) == "That extra dice source is not known."
    assert "made_up_source" not in str(excinfo.value)


def test_window_router_unknown_type_is_plain(registry: StaticDataRegistry) -> None:
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=_state())
    )
    response = client.post("/window/open", json={"window_type": "NONSENSE"})
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail == "That window type is not known."
    assert "NONSENSE" not in detail


# The old wordings from the 2026-12-05 audit. A raise/detail line in core or in
# a router must not carry any of them; docstrings may still mention the cases.
FORBIDDEN = (
    "Unknown player",
    "Unknown asyncId",
    "Unknown baseType",
    "Unknown window type",
    "Unknown expedition slice",
    "Illegal Space Cannon target",
    "fill_hidden:",
    "No extra dice from:",
    "the action card {card_id}",
    "Unknown command token pool",
    "Unknown action card",
    "Unknown way to pay the command token",
)


def test_no_old_error_wording_in_raise_lines() -> None:
    root = pathlib.Path(__file__).parent.parent
    offenders: list[str] = []
    for base in (root / "src" / "core", root / "src" / "api" / "routers"):
        for path in sorted(base.rglob("*.py")):
            for number, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), start=1
            ):
                if not any(
                    marker in line
                    for marker in ("raise ValueError", "raise HTTPException", "detail=")
                ):
                    continue
                for wording in FORBIDDEN:
                    if wording in line:
                        offenders.append(f"{path.relative_to(root)}:{number}: {wording}")
    assert offenders == []
