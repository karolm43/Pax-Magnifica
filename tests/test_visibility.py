"""Visibility layer: ``project_strict`` and its inverse ``fill_hidden`` (RULES.md 43.1a, 65.2).

``fill_hidden`` is the only place that puts sampled hidden cards back into a projected state.
It must never touch a visible card or the viewer's own data, and a wrong count is an error (a
half-filled state would lie about hand and deck sizes).
"""

from __future__ import annotations

import pytest

from src.core import strategic_action
from src.core.game_state import GameState, PlayerState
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

    with pytest.raises(ValueError, match="action_cards"):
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

    with pytest.raises(ValueError, match="misses hands"):
        fill_hidden(_projected(), hands=hands, decks={}, rng_seed=1)


def test_fill_hidden_rejects_unknown_decks_and_bad_cards() -> None:
    with pytest.raises(ValueError, match="unknown decks"):
        fill_hidden(_projected(), hands={}, decks={"no_such_deck": []}, rng_seed=1)
    with pytest.raises(ValueError, match="hidden places"):
        fill_hidden(_projected(), hands={}, decks={"action_card_deck": ["only_one"]}, rng_seed=1)
    with pytest.raises(ValueError, match="real card ids"):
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



