"""Visibility layer: ``project_strict`` and its inverse ``fill_hidden`` (RULES.md 43.1a, 65.2).

``fill_hidden`` is the only place that puts sampled hidden cards back into a projected state.
It must never touch a visible card or the viewer's own data, and a wrong count is an error (a
half-filled state would lie about hand and deck sizes).
"""

from __future__ import annotations

import json

import pytest

from src.core import player_fields, strategic_action
from src.core.game_state import (
    ControlType,
    ExplorationState,
    ExploreCurrent,
    GameState,
    HeldCounter,
    HeldPlay,
    PlayerState,
)
from src.core.hex_grid import HexGrid
from src.core.player_fields import assert_classification_complete
from src.core.registry import StaticDataRegistry
from src.core.visibility import (
    HIDDEN_CARD,
    WHEN_FIRED_MARKER,
    fill_hidden,
    project_counts,
    project_for_viewer,
    project_strict,
)
from src.engine.actions import EngineContext
from src.engine.observation import observe


def test_held_play_params_are_private_to_its_player() -> None:
    """T-0915: another player, an observer and a real bot seat see no held-card parameter; its
    player, the full state and a save/load round-trip keep them."""
    state = GameState(
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="hacan", control_type=ControlType.BOT
            ),
            "p3": PlayerState(player_id="p3", color="green", faction="mentak"),
        },
        held_play=HeldPlay(
            player_id="p1",
            card_id="plague",
            params={"planet": "jord"},
            opened_at=1000.0,
            eligible=["p2", "p3"],
            counter=HeldCounter(
                player_id="p2", card_id="sabo1", params={"trade_goods": 1}
            ),
        ),
    )
    owner = project_strict(state, "p1")
    assert owner.held_play is not None and owner.held_play.params == {"planet": "jord"}
    assert owner.held_play.counter is not None and owner.held_play.counter.params == {}
    other = project_strict(state, "p3")
    assert other.held_play is not None and other.held_play.params == {}
    bot = observe(
        state, EngineContext(registry=StaticDataRegistry(), grid=HexGrid()), "p2"
    )
    assert bot.view.held_play is not None and bot.view.held_play.params == {}
    assert bot.view.held_play.counter is not None
    assert bot.view.held_play.counter.params == {"trade_goods": 1}
    observer = project_strict(state, None)
    assert observer.held_play is not None and observer.held_play.params == {}

    loaded = GameState.model_validate_json(state.model_dump_json())
    assert loaded.held_play is not None
    assert loaded.held_play.params == {"planet": "jord"}
    loaded_owner = project_strict(loaded, "p1")
    assert loaded_owner.held_play is not None
    assert loaded_owner.held_play.params == {"planet": "jord"}
    loaded_other = project_strict(loaded, "p3")
    assert loaded_other.held_play is not None
    assert loaded_other.held_play.params == {}


def _waiting_sabotage(held_passed: list[str]) -> GameState:
    """p1's card waits for p2's Sabotage, which waits for p5 (Instinct Training)."""
    pids = ["p1", "p2", "p3", "p4", "p5"]
    return GameState(
        seating_order=pids,
        players={pid: PlayerState(player_id=pid, faction="sol") for pid in pids},
        held_play=HeldPlay(
            player_id="p1",
            card_id="plague",
            opened_at=1000.0,
            eligible=["p5"],
            counter=HeldCounter(
                player_id="p2",
                card_id="sabo1",
                held_eligible=["p2", "p3", "p4", "p5"],
                held_passed=held_passed,
            ),
        ),
    )


@pytest.mark.parametrize("viewer", ["p1", "p2", "p3", "p4", "p5", None])
def test_passes_behind_a_waiting_sabotage_are_private(viewer: str | None) -> None:
    """RULES 54.11 (T-0932): p3 and p4 passed, p5 did not - only they know it themselves."""
    seen = project_strict(_waiting_sabotage(["p3", "p4"]), viewer)
    assert seen.held_play is not None and seen.held_play.counter is not None
    assert seen.held_play.counter.held_passed == ([viewer] if viewer in ("p3", "p4") else [])
    assert seen.held_play.counter.held_eligible == ["p2", "p3", "p4", "p5"]  # public
    if viewer not in ("p3", "p4"):
        nobody_passed = project_strict(_waiting_sabotage([]), viewer)
        assert seen.model_dump_json() == nobody_passed.model_dump_json()


def test_a_state_without_players_is_redacted_too() -> None:
    state = _waiting_sabotage(["p3"])
    assert state.held_play is not None
    state.players = {}
    state.held_play.passed = ["p4"]
    state.held_play.params = {"planet": "jord"}
    state.held_play.closes_after = 7.5
    for seen in (project_strict(state, None), project_for_viewer(state, "p1")):
        held = seen.held_play
        assert held is not None and held.counter is not None
        assert (held.passed, held.counter.held_passed) == ([], [])
        assert (held.params, held.closes_after) == ({}, None)


def test_every_player_field_is_public_or_private() -> None:
    """The guard of ``player_fields``: a new field has to be sorted in before it ships."""
    assert_classification_complete()


def test_a_second_private_field_fails_the_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    """``visibility`` redacts one field: a second name in the list would only look private."""
    monkeypatch.setattr(player_fields, "PRIVATE_FIELDS", frozenset({"private", "plots"}))
    monkeypatch.setattr(player_fields, "PUBLIC_FIELDS", player_fields.PUBLIC_FIELDS - {"plots"})
    with pytest.raises(ValueError, match="exactly one private field"):
        assert_classification_complete()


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


def test_reopened_pause_projection_hides_only_the_marker() -> None:
    """T-0906 privacy on the projected state: whether a play waits, was kept or was taken back,
    a third player sees the same thing - the pending-reopen marker and the queue are cleared,
    while the PUBLIC reopen stamp (a play that resolved in the open) stays identical."""
    from src.core.game_state import QueuedPlay, ReactionPause, WindowReopen

    state = GameState(
        seating_order=["p1", "p2", "p3"],
        players={pid: PlayerState(player_id=pid) for pid in ("p1", "p2", "p3")},
    )
    state.reaction_pause = ReactionPause(
        key="1|k", event="combat", moment="start", label="Start",
        opened_at=100.0, eligible=["p1", "p2", "p3"],
        reopened=True, reopened_after_player_id="p1",
        reopened_after_card_id="mb1", reopened_after_kind="action_card",
    )
    state.pending_window_reopen = WindowReopen(
        key="1|k", player_id="p1", card_id="mb1", kind="action_card"
    )
    state.queued_plays = [
        QueuedPlay(player_id="p2", kind="action_card", item_id="s_retreat1",
                   window_key="1|k", event="combat", moment="start", seq=7)
    ]
    third = project_strict(state, "p3")
    assert third.pending_window_reopen is None
    assert third.queued_plays == []  # p2's waiting play: not even a count
    assert third.reaction_pause is not None and third.reaction_pause.reopened
    assert third.reaction_pause.reopened_after_card_id == "mb1"

    # The server state itself is untouched by projecting.
    assert state.pending_window_reopen is not None and len(state.queued_plays) == 1
    owner = project_strict(state, "p2")
    assert [q.item_id for q in owner.queued_plays] == ["s_retreat1"]


def test_exploration_outcomes_are_public_and_optional_in_old_saves() -> None:
    """T-0906: a resolved exploration card is public, so the explorer, another player and an
    observer read the same outcome - and nothing beyond it. A save from before the field loads
    with an empty list."""
    from src.core import save_migrations

    state = _exploration_state(["abandonedkeel1", "abandonedkeel2"], card_id="abandonedkeel1")
    outcome = {
        "seq": 1, "cardId": "ds", "name": "Dyson Sphere", "deck": "cultural",
        "planet": "tiamat", "position": "000", "player": "p1", "option": "attach",
        "summary": "Attached to the planet.", "fate": "attached",
    }
    state.exploration_outcomes = [outcome]
    state.exploration_outcome_seq = 1
    for viewer in ("p1", "p2", None):
        seen = project_strict(state, viewer)
        assert seen.exploration_outcomes == [outcome]
        assert seen.exploration_outcome_seq == 1
    # The pair still being chosen from is not an outcome: the other player reads no card id.
    assert "abandonedkeel" not in project_strict(state, "p2").model_dump_json()

    old = json.loads(state.model_dump_json())
    del old["exploration_outcomes"], old["exploration_outcome_seq"]
    loaded = save_migrations.load_state(json.dumps(old), None)
    assert loaded.exploration_outcomes == [] and loaded.exploration_outcome_seq == 0
    assert project_strict(loaded, "p2").exploration_outcomes == []


