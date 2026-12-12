"""Visibility layer: ``project_strict`` and its inverse ``fill_hidden`` (RULES.md 43.1a, 65.2).

``fill_hidden`` is the only place that puts sampled hidden cards back into a projected state.
It must never touch a visible card or the viewer's own data, and a wrong count is an error (a
half-filled state would lie about hand and deck sizes).
"""

from __future__ import annotations

import pytest

from src.core import strategic_action
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    PlayerState,
)
from src.core.visibility import (
    HIDDEN_CARD,
    WHEN_FIRED_MARKER,
    fill_hidden,
    project_counts,
    project_strict,
)


def test_when_fired_marker_matches_strategic_action() -> None:
    assert WHEN_FIRED_MARKER == strategic_action._WHEN_FIRED


def _projected() -> GameState:
    state = GameState(
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1"),
            "p2": PlayerState(player_id="p2"),
        },
    )
    state.decks.action_card_deck = [HIDDEN_CARD, HIDDEN_CARD]
    state.decks.secret_objective_deck = [HIDDEN_CARD]
    state.decks.agenda_deck = [HIDDEN_CARD, HIDDEN_CARD]
    state.decks.relic_deck = [HIDDEN_CARD]
    state.decks.exploration_deck = {"cultural": [HIDDEN_CARD]}
    state.objectives.stage1_deck = [HIDDEN_CARD]
    state.objectives.stage2_deck = [HIDDEN_CARD, HIDDEN_CARD]
    state.players["p2"].hidden_card_counts = {
        "action_cards": 1,
        "secret_objectives": 1,
        "secret_candidates": 1,
        "promissory_notes": 1,
        "agenda_peek": 0,
        "agenda_peek_bottom": 0,
        "revealed_secrets": 0,
        "muted_cards": 0,
        "muted_offers": 0,
        "plot_hand": 0,
        "plot_identities": 0,
    }
    return state


def _hands() -> dict[str, dict[str, list[str]]]:
    return {
        "p2": {
            "action_cards": ["a1"],
            "secret_objectives": ["s1"],
            "secret_candidates": ["s2"],
            "promissory_notes": ["n1"],
        }
    }


def _decks() -> dict[str, list[str]]:
    return {
        "action_card_deck": ["a2", "a3"],
        "secret_objective_deck": ["s3"],
        "agenda_deck": ["g1", "g2"],
        "relic_deck": ["r1"],
        "stage1_deck": ["o1"],
        "stage2_deck": ["o2", "o3"],
        "exploration_deck:cultural": ["e1"],
    }


def test_fill_hidden_puts_cards_back_without_mutating_the_projection() -> None:
    projected = _projected()
    before = projected.model_dump(mode="json")

    result = fill_hidden(projected, hands=_hands(), decks=_decks(), rng_seed=7)

    assert projected.model_dump(mode="json") == before
    assert result is not projected
    assert result.players["p2"].private.action_cards == ["a1"]
    assert result.players["p2"].private.secret_objectives == ["s1"]
    assert result.players["p2"].private.secret_candidates == ["s2"]
    assert result.players["p2"].private.promissory_notes == ["n1"]
    assert result.players["p1"].private.action_cards == []  # the viewer is never filled
    assert result.decks.action_card_deck == ["a2", "a3"]
    assert result.decks.secret_objective_deck == ["s3"]
    assert result.decks.agenda_deck == ["g1", "g2"]
    assert result.decks.relic_deck == ["r1"]
    assert result.decks.exploration_deck == {"cultural": ["e1"]}
    assert result.objectives.stage1_deck == ["o1"]
    assert result.objectives.stage2_deck == ["o2", "o3"]
    assert result.rng_seed == 7


def test_fill_hidden_keeps_visible_deck_entries() -> None:
    projected = _projected()
    projected.decks.action_card_deck = ["visible_card", HIDDEN_CARD]

    result = fill_hidden(
        projected, hands={}, decks={"action_card_deck": ["drawn_card"]}, rng_seed=1
    )

    assert result.decks.action_card_deck == ["visible_card", "drawn_card"]


def test_fill_hidden_rejects_wrong_counts() -> None:
    hands = _hands()
    hands["p2"]["action_cards"] = ["a1", "a2"]

    with pytest.raises(ValueError, match="You gave 2 cards for a hand of 1"):
        fill_hidden(_projected(), hands=hands, decks={}, rng_seed=1)


def test_fill_hidden_rejects_a_hand_that_is_not_hidden() -> None:
    hands = _hands()
    hands["p1"] = {
        "action_cards": [],
        "secret_objectives": [],
        "secret_candidates": [],
        "promissory_notes": [],
    }

    with pytest.raises(ValueError, match="no hidden hands"):
        fill_hidden(_projected(), hands=hands, decks={}, rng_seed=1)


def test_fill_hidden_rejects_a_missing_hand_list() -> None:
    hands = _hands()
    del hands["p2"]["promissory_notes"]

    with pytest.raises(ValueError, match="Some hidden hands are missing"):
        fill_hidden(_projected(), hands=hands, decks={}, rng_seed=1)


def test_fill_hidden_rejects_unknown_decks_and_bad_cards() -> None:
    with pytest.raises(ValueError, match="One of the deck names is not known"):
        fill_hidden(_projected(), hands={}, decks={"no_such_deck": []}, rng_seed=1)
    with pytest.raises(ValueError, match="hidden places"):
        fill_hidden(_projected(), hands={}, decks={"action_card_deck": ["only_one"]}, rng_seed=1)
    with pytest.raises(ValueError, match="real cards"):
        fill_hidden(
            _projected(), hands={}, decks={"action_card_deck": ["", "a3"]}, rng_seed=1
        )


def test_fill_hidden_round_trips_the_projected_counts() -> None:
    flat = GameState(
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1"),
            "p2": PlayerState(player_id="p2"),
        },
    )
    flat.players["p2"].private.action_cards = ["a1", "a2"]
    flat.players["p2"].private.secret_objectives = ["s1"]
    flat.players["p2"].private.promissory_notes = ["n1"]
    projected = project_strict(flat, "p1")
    counts = projected.players["p2"].hidden_card_counts
    hands = {
        "p2": {
            "action_cards": ["x1", "x2"],
            "secret_objectives": ["x3"],
            "secret_candidates": [],
            "promissory_notes": ["x4"],
        }
    }

    result = fill_hidden(projected, hands=hands, decks={}, rng_seed=3)

    assert project_counts(result.players["p2"].private) == counts


def _exploration_state(candidates: list[str], card_id: str) -> GameState:
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1"),
            "p2": PlayerState(player_id="p2"),
        },
    )
    state.exploration = ExplorationState(
        player_id="p1",
        position="101",
        current=ExploreCurrent(
            planet="lodor", deck="industrial", card_id=card_id, candidates=candidates
        ),
    )
    return state


def test_distant_suns_pair_is_only_the_explorers_view() -> None:
    """User decision 2026-12-09: during the choice both drawn cards are the explorer's alone.

    ``card_id`` is one of the candidates while the pair is pending, so it is hidden with them. Once
    the player commits, the chosen card is public (R_exploration notes/2) and the unchosen one sits
    in the exploration discard pile, which stays public.
    """
    state = _exploration_state(
        ["abandonedkeel1", "abandonedkeel2"], card_id="abandonedkeel1"
    )

    own = project_strict(state, "p1")
    assert own.exploration is not None and own.exploration.current is not None
    assert own.exploration.current.card_id == "abandonedkeel1"
    assert own.exploration.current.candidates == ["abandonedkeel1", "abandonedkeel2"]

    watcher = project_strict(state, "p2")
    assert watcher.exploration is not None and watcher.exploration.current is not None
    assert watcher.exploration.current.card_id == HIDDEN_CARD
    assert watcher.exploration.current.candidates == [HIDDEN_CARD, HIDDEN_CARD]
    assert "abandonedkeel1" not in watcher.model_dump_json()
    # The projection never mutates the game state.
    assert state.exploration is not None and state.exploration.current is not None
    assert state.exploration.current.card_id == "abandonedkeel1"

    # The player picks the second card: it is public, the other one lands in the public discard.
    committed = state.clone()
    assert committed.exploration is not None and committed.exploration.current is not None
    committed.exploration.current.candidates = []
    committed.exploration.current.card_id = "abandonedkeel2"
    committed.decks.exploration_discard["industrial"] = ["abandonedkeel1"]
    after = project_strict(committed, "p2")
    assert after.exploration is not None and after.exploration.current is not None
    assert after.exploration.current.card_id == "abandonedkeel2"
    assert after.decks.exploration_discard == {"industrial": ["abandonedkeel1"]}



