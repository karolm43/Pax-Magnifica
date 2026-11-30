"""Full deck setup and pile tracking (RULES.md 46.4, user decision 2026-11-30)."""

from __future__ import annotations

import random

import pytest

from src.api import web_objectives
from src.core import deck_piles, objectives
from src.core.game_state import GameState, PlayerState
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _setup(registry: StaticDataRegistry, seed: int = 7) -> GameState:
    state = GameState(
        seating_order=["p1", "p2"],
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2")},
    )
    return objectives.setup_objectives(state, registry, random.Random(seed))


def test_setup_shuffles_every_deck(registry: StaticDataRegistry) -> None:
    state = _setup(registry)
    decks = state.decks
    assert decks.agenda_deck_seeded and decks.relic_deck_seeded
    for deck, kind in (
        (decks.agenda_deck, "agenda"),
        (decks.relic_deck, "relic"),
        (decks.action_card_deck, "action_card"),
    ):
        full = objectives.deck_card_ids(registry, kind, state)
        assert sorted(deck) == sorted(full) and deck != full
    assert decks.secret_objective_deck
    assert state.objectives.stage1_deck and state.objectives.stage2_deck
    again = _setup(registry)  # seedable
    assert again.decks.agenda_deck == decks.agenda_deck
    assert again.decks.relic_deck == decks.relic_deck


def test_card_pool_reports_the_piles_without_order(registry: StaticDataRegistry) -> None:
    state = _setup(registry)
    gone = state.decks.agenda_deck.pop(0)
    state.decks.agenda_discard.append(gone)
    pool = web_objectives.card_pool_counts(state, registry)
    assert pool["agendaDeck"] == sorted(state.decks.agenda_deck)
    assert pool["agendaDeckSize"] == len(state.decks.agenda_deck)
    assert pool["agendaDiscard"] == [gone] and pool["agendaDiscardSize"] == 1
    assert pool["relicDeckSize"] == len(state.decks.relic_deck)
    assert pool["secretObjectiveDeckSize"] == len(state.decks.secret_objective_deck)
    assert "secretObjectiveDeck" not in pool  # would give away other hands
    assert pool["publicStage1DeckSize"] == len(state.objectives.stage1_deck)


def test_debug_moves_agenda_and_relic_cards(registry: StaticDataRegistry) -> None:
    state = _setup(registry)
    for attr in ("agenda", "relic"):
        card = getattr(state.decks, f"{attr}_deck")[-1]
        top = deck_piles.move_card(state, registry, card, "top")
        assert getattr(top.decks, f"{attr}_deck")[0] == card
        purged = deck_piles.move_card(state, registry, card, "purged")
        assert card in purged.decks.purged
        assert card not in getattr(purged.decks, f"{attr}_deck")
