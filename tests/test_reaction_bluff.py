"""What a window tells the others, bots in windows (54.11), "unless something changes" (54.13)."""

from __future__ import annotations

import json

import pytest

from src.api import web_game
from src.core import (
    bot_seat,
    card_hold,
    reaction_pause,
    reaction_prefs,
    reaction_window,
    visibility,
)
from src.core.game_state import ControlType, GameState, Phase, PlayerState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine.actions import EngineContext
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.test_card_hold import _industrial, _own, _play, _state
from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _agenda(registry: StaticDataRegistry, p1_hand: list[str] | None = None) -> GameState:
    """Revealed agenda: p1 holds a rider (asked), p3 holds a card that does not fit (auto-pass)."""
    hands = {"p1": p1_hand or ["lead_rider"], "p3": ["salvage"]}
    state = _revealed(registry, [LAW, DIRECTIVE], hands)
    state.decks.action_card_deck = ["lead_rider"]  # keeps the window live for every hand
    state.rng_seed = 42
    return state


def _bot(state: GameState, pid: str, *, autonomous: bool = True) -> None:
    state.players[pid].control_type = ControlType.BOT
    state.players[pid].bot_autonomy = autonomous


# --- nothing leaves the server --------------------------------------------------------------------


def test_payload_never_carries_the_moment_or_foreign_passes(registry: StaticDataRegistry) -> None:
    pause = _agenda(registry)
    reaction_pause.sync(pause, registry, now=100.0)
    pause = reaction_pause.pass_pause(reaction_pause.ask_for_time(pause, "p3"), "p1")
    card, planets = _industrial(registry)
    base = _state([card], ["sabo1"])
    base.rng_seed = 42
    _own(base, planets)
    base.players["p3"].private.action_cards = ["fs1"]
    held = card_hold.ask_for_time(_play(base, registry, card), "p3")
    held = card_hold.pass_hold(held, registry, "p2")

    for state, clicked in ((pause, "p1"), (held, "p2")):
        window = state.reaction_pause or state.held_play
        assert window is not None and window.closes_after is not None
        assert window.passed == ["p3", clicked] and window.answered == [clicked]
        for viewer in ("p1", "p2", "p3", None):
            seen = visibility.project_strict(state, viewer)
            shown = seen.reaction_pause or seen.held_play
            assert shown is not None and shown.closes_after is None
            assert set(shown.passed) | set(shown.answered) <= {viewer}
            asked = ["p3"] if viewer == "p3" else []
            assert [pid for pid in shown.extended_by if pid] == asked
            payload = web_game._reaction_pause(seen) or web_game._held_play(seen, registry)
            assert payload is not None
            assert str(window.closes_after) not in json.dumps(payload)
            assert set(payload["passed"]) | set(payload["answered"]) <= {viewer}
            assert payload["extensions"] == 1 and payload["askedForTime"] == asked


def test_human_seat_count_counts_only_active_humans(registry: StaticDataRegistry) -> None:
    state = _agenda(registry)  # p1, p2, p3 all HUMAN by default
    assert bot_seat.human_seat_count(state) == 3
    state.players["p2"].control_type = ControlType.BOT
    assert bot_seat.human_seat_count(state) == 2
    # Elimination deletes the player from ``players``: simply absent from the count (T-0510).
    del state.players["p3"]
    assert bot_seat.human_seat_count(state) == 1


# --- bots in a network window ---------------------------------------------------------------------


@pytest.mark.parametrize("p1_hand", [["lead_rider"], ["salvage"]])
def test_autonomous_bot_does_not_change_the_timing(
    registry: StaticDataRegistry, p1_hand: list[str]
) -> None:
    """p1 is a bot with or without a playable card; of the people only p3 is asked. The window
    is the same, and p3's own click brings the close to the same moment either way."""
    state = _agenda(registry, p1_hand)
    _bot(state, "p1")
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None
    assert pause.passed == (["p3"] if p1_hand == ["lead_rider"] else ["p1", "p3"])
    assert pause.closes_after == reaction_window.close_moment(state, pause.key)
    bot_only = reaction_pause.pass_pause(state, "p1")
    assert bot_only.reaction_pause is not None
    assert bot_only.reaction_pause.closes_after == pause.closes_after
    clicked = reaction_pause.pass_pause(state, "p3")
    assert clicked.reaction_pause is not None  # no instant close: it would skip the bot's play
    assert clicked.reaction_pause.closes_after == reaction_window.COMBAT_MIN_SECONDS


def test_bot_clicks_pass_also_when_the_engine_passed_for_it(registry: StaticDataRegistry) -> None:
    """The table sees the pass commits, so a silent bot would show an empty hand."""
    for hand in (["lead_rider"], ["salvage"]):
        state = _agenda(registry, hand)
        _bot(state, "p1")
        reaction_pause.sync(state, registry, now=100.0)
        ctx = EngineContext(registry=registry, grid=HexGrid(), now=100.0)
        offered = {a.kind for a in legal_actions(observe(state, ctx, "p1"), ctx)}
        assert "reaction_pause_pass" in offered, hand
        state = reaction_pause.pass_pause(state, "p1")
        offered = {a.kind for a in legal_actions(observe(state, ctx, "p1"), ctx)}
        assert "reaction_pause_pass" not in offered  # once


# --- bots only ------------------------------------------------------------------------------------


def test_bots_only_game_never_waits(registry: StaticDataRegistry) -> None:
    passive = _agenda(registry)
    for pid in ("p1", "p2", "p3"):
        _bot(passive, pid, autonomous=False)
    reaction_pause.sync(passive, registry, now=100.0)
    assert passive.reaction_pause is None

    autonomous = _agenda(registry)
    for pid in ("p1", "p2", "p3"):
        _bot(autonomous, pid)
    reaction_pause.sync(autonomous, registry, now=100.0)
    assert autonomous.reaction_pause is not None and autonomous.reaction_pause.passed == ["p3"]
    assert reaction_pause.pass_pause(autonomous, "p1").reaction_pause is None


# --- "unless something changes" ------------------------------------------------------------------


def _three() -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2", "p3")},
    )


def test_conditional_pre_pass_lapses_on_another_players_move() -> None:
    state = reaction_prefs.update(
        _three(), "p2", declare={reaction_prefs.SABOTAGE: reaction_prefs.UNTIL_TURN},
        unless_changes=True,
    )
    assert reaction_prefs.declares_pass(state, "p2", reaction_prefs.SABOTAGE)
    reaction_prefs.note_change(state, "p2", "played an action card")  # own move: still live
    assert reaction_prefs.declares_pass(state, "p2", reaction_prefs.SABOTAGE)
    reaction_prefs.note_change(state, "p1", "played an action card")
    assert not reaction_prefs.declares_pass(state, "p2", reaction_prefs.SABOTAGE)
    reaction_prefs.prune(state)
    prefs = state.players["p2"].private.reaction_prefs
    assert prefs.passes == {}
    assert [(n.category, n.actor, n.reason) for n in prefs.notices] == [
        (reaction_prefs.SABOTAGE, "p1", "played an action card")
    ]
    cleared = reaction_prefs.update(state, "p2", clear_notices=True)
    assert cleared.players["p2"].private.reaction_prefs.notices == []


def test_plain_pre_pass_ignores_moves() -> None:
    state = reaction_prefs.update(
        _three(), "p2", declare={reaction_prefs.SABOTAGE: reaction_prefs.UNTIL_TURN}
    )
    reaction_prefs.note_change(state, "p1", "played an action card")
    assert reaction_prefs.declares_pass(state, "p2", reaction_prefs.SABOTAGE)


def test_always_is_never_conditional() -> None:
    state = reaction_prefs.update(
        _three(), "p2", declare={reaction_prefs.SABOTAGE: reaction_prefs.UNTIL_ALWAYS},
        unless_changes=True,
    )
    reaction_prefs.note_change(state, "p1", "used an agent")
    assert reaction_prefs.declares_pass(state, "p2", reaction_prefs.SABOTAGE)


def test_forgotten_moves_cancel_conservatively() -> None:
    """More moves than the log keeps: the engine cannot tell who made the forgotten ones, so the
    conditional pre-pass lapses (asking again is the safe side)."""
    state = reaction_prefs.update(
        _three(), "p2", declare={reaction_prefs.ALL: reaction_prefs.UNTIL_ROUND},
        unless_changes=True,
    )
    for _ in range(40):
        reaction_prefs.note_change(state, "p2", "x")
    assert not reaction_prefs.declares_pass(state, "p2", reaction_prefs.SABOTAGE)


def test_auto_hits_policy_is_validated() -> None:
    state = reaction_prefs.update(_three(), "p2", auto_hits=reaction_prefs.AUTO_HITS_CHEAP)
    assert state.players["p2"].private.reaction_prefs.auto_hits == "cheap"
    with pytest.raises(ValueError, match="policy"):
        reaction_prefs.update(state, "p2", auto_hits="everything")
