"""Bluff auto-pass and "unless something changes" pre-passes - RULES.md 54.13."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    bot_seat,
    card_hold,
    reaction_pause,
    reaction_prefs,
    reaction_window,
    visibility,
)
from src.core.event_store import EventStore
from src.core.game_state import ControlType, GameState, Phase, PlayerState
from src.core.registry import StaticDataRegistry
from tests.test_card_hold import _industrial, _own, _play, _state
from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _agenda(registry: StaticDataRegistry) -> GameState:
    """Revealed agenda: p1 holds a rider (asked), p3 holds a card that does not fit (auto-pass)."""
    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["salvage"]})
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    return state


# --- defaults -------------------------------------------------------------------------------------


def test_default_window_is_10_seconds() -> None:
    assert reaction_window.DEFAULT_SECONDS == 10
    assert GameState().reaction_window_seconds == 10
    assert reaction_window.configure(GameState(), 60).reaction_window_seconds == 60


# --- bluff auto-pass -----------------------------------------------------------------------------


def test_bluff_offset_is_private_random_and_never_zero() -> None:
    state = GameState(quick_reaction_windows=True, reaction_jitter_seconds=8.0, rng_seed=7)
    offsets = {reaction_window.bluff_offset(state, f"w{i}", "p1") for i in range(40)}
    assert len(offsets) > 30  # random per window
    assert all(8.0 * reaction_window.BLUFF_MIN_FRACTION <= t <= 8.0 for t in offsets)
    # Deterministic for (seed, window, player): Undo / replay give the same moment.
    assert reaction_window.bluff_offset(state, "w1", "p1") == reaction_window.bluff_offset(
        state, "w1", "p1"
    )
    other_seed = state.model_copy(update={"rng_seed": 8})
    assert reaction_window.bluff_offset(other_seed, "w1", "p1") != reaction_window.bluff_offset(
        state, "w1", "p1"
    )


def test_auto_passer_lands_at_a_scheduled_moment(registry: StaticDataRegistry) -> None:
    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.passed == ["p3"]
    assert set(pause.auto_pass_at) == {"p3"}
    assert 2.0 <= pause.auto_pass_at["p3"] <= 8.0
    assert pause.closes_after is None  # p1 still decides
    state = reaction_pause.pass_pause(state, "p1")
    pause = state.reaction_pause
    assert pause is not None  # everyone passed - but not at 0.0 s
    assert pause.closes_after == pause.auto_pass_at["p3"]
    assert pause.seconds == reaction_window.window_seconds(state)  # public length unchanged
    assert not reaction_pause.expired(pause, 100.0 + 1.0)
    assert reaction_pause.expired(pause, 100.0 + pause.closes_after)


def test_without_quick_windows_nothing_is_scheduled(registry: StaticDataRegistry) -> None:
    state = _agenda(registry)
    state.quick_reaction_windows = False
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.auto_pass_at == {} and pause.closes_after is None


def _bot_agenda(registry: StaticDataRegistry, p1_hand: list[str]) -> GameState:
    """Revealed agenda where only p1 is eligible; p1 is an autonomous bot seat."""
    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": p1_hand})
    # A rider in the deck (outside the discard) makes the agenda window live in
    # BOTH hand scenarios - with no matching card anywhere no pause opens at all.
    state.decks.action_card_deck = ["lead_rider"]
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].bot_autonomy = True
    return state


def test_autonomous_bot_pass_lands_at_bluff_moment_regardless_of_hand(
    registry: StaticDataRegistry,
) -> None:
    """T-0338 step 1: an autonomous bot answering via ``pass_pause`` is scheduled.

    Same (seed, window key, player) => same closes_after whether the bot held a
    playable card (answered itself through ``pass_pause``) or held nothing playable
    (engine auto-passed it at open) - timing must not depend on hand contents."""
    # Hand WITH a playable rider: the bot is asked, then answers itself.
    playable = _bot_agenda(registry, ["lead_rider"])
    reaction_pause.sync(playable, registry, now=100.0)
    pause = playable.reaction_pause
    assert pause is not None and pause.passed == []  # autonomous bot is not auto-passed
    key = pause.key
    expected = round(
        min(pause.seconds, reaction_window.bluff_offset(playable, key, "p1")), 2
    )
    answered = reaction_pause.pass_pause(playable, "p1")
    pause = answered.reaction_pause
    assert pause is not None  # everyone passed - but not at 0.0 s
    assert pause.auto_pass_at == {"p1": expected}
    assert pause.closes_after == expected and pause.closes_after > 0.0
    assert not reaction_pause.expired(pause, 100.0 + 1.0)
    assert reaction_pause.expired(pause, 100.0 + pause.closes_after + 0.1)

    # Hand WITHOUT a playable card: auto-passed at open, same deterministic moment.
    empty = _bot_agenda(registry, ["salvage"])
    reaction_pause.sync(empty, registry, now=100.0)
    pause_empty = empty.reaction_pause
    assert pause_empty is not None and pause_empty.passed == ["p1"]
    assert pause_empty.key == key
    assert pause_empty.closes_after == expected  # identical despite different hand

    # A person's own manual pass schedules nothing and closes at once (unchanged).
    human = _bot_agenda(registry, ["lead_rider"])
    human.players["p1"].control_type = ControlType.HUMAN
    human.players["p1"].bot_autonomy = False
    reaction_pause.sync(human, registry, now=100.0)
    assert reaction_pause.pass_pause(human, "p1").reaction_pause is None


def test_autonomous_bot_bluff_schedule_is_redacted(registry: StaticDataRegistry) -> None:
    state = _bot_agenda(registry, ["lead_rider"])
    reaction_pause.sync(state, registry, now=100.0)
    state = reaction_pause.pass_pause(state, "p1")
    assert state.reaction_pause is not None and state.reaction_pause.auto_pass_at
    for viewer in ("p1", "p2", "p3", None):
        seen = state.clone()
        visibility.redact_reaction_windows(seen, viewer)
        assert seen.reaction_pause is not None
        assert seen.reaction_pause.auto_pass_at == {} and seen.reaction_pause.closes_after is None


def test_bluff_schedule_is_redacted(registry: StaticDataRegistry) -> None:
    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    state = reaction_pause.pass_pause(state, "p1")
    for viewer in ("p1", "p2", "p3", None):
        seen = state.clone()
        visibility.redact_reaction_windows(seen, viewer)
        assert seen.reaction_pause is not None
        assert seen.reaction_pause.auto_pass_at == {} and seen.reaction_pause.closes_after is None


def test_held_bluff_schedule_is_redacted(registry: StaticDataRegistry) -> None:
    """Attempt-2 nit: the Sabotage hold's schedule is redacted exactly like the pause's."""
    card, planets = _industrial(registry)
    state = _state([card], ["fs1"])  # p2 engine auto-passed at open (no Sabotage)
    _own(state, planets)
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    held = _play(state, registry, card)
    assert held.held_play is not None
    assert held.held_play.auto_pass_at and held.held_play.closes_after is not None
    for viewer in ("p1", "p2", "p3", None):
        seen = held.clone()
        visibility.redact_reaction_windows(seen, viewer)
        assert seen.held_play is not None
        assert seen.held_play.auto_pass_at == {} and seen.held_play.closes_after is None


# --- solo game: no bluff schedule (54.13, decision 2026-12-12, T-0421) ---------------------------


def _solo_agenda(
    registry: StaticDataRegistry, *, p1_hand: list[str], p3_hand: list[str]
) -> GameState:
    """Revealed agenda with exactly one human seat (p1); p2/p3 are passive bots."""
    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": p1_hand, "p3": p3_hand})
    state.decks.action_card_deck = ["lead_rider"]  # keeps the agenda window live
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    state.players["p1"].control_type = ControlType.HUMAN
    for pid in ("p2", "p3"):
        state.players[pid].control_type = ControlType.BOT
        state.players[pid].bot_autonomy = False
    return state


def test_human_seat_count_counts_only_active_humans(registry: StaticDataRegistry) -> None:
    state = _agenda(registry)  # p1, p2, p3 all HUMAN by default
    assert bot_seat.human_seat_count(state) == 3
    state.players["p2"].control_type = ControlType.BOT
    assert bot_seat.human_seat_count(state) == 2
    state.players["p3"].control_type = ControlType.BOT
    assert bot_seat.human_seat_count(state) == 1
    # T-0510: elimination deletes the player from ``players`` (no separate filter),
    # so an eliminated human is simply absent from the count: 2 -> 1 on ``del``.
    state.players["p3"].control_type = ControlType.HUMAN
    assert bot_seat.human_seat_count(state) == 2
    del state.players["p3"]
    assert bot_seat.human_seat_count(state) == 1


def test_solo_pause_with_nothing_to_play_closes_at_open(registry: StaticDataRegistry) -> None:
    """(a) One human, no matching card: the pause is dropped in the opening sync."""
    state = _solo_agenda(registry, p1_hand=["salvage"], p3_hand=["salvage"])
    assert bot_seat.human_seat_count(state) == 1
    assert not reaction_window.bluffing(state)
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None  # closed at once - no closes_after schedule


def test_solo_pause_with_matching_card_waits_for_human(registry: StaticDataRegistry) -> None:
    """(b) One human holding a matching card keeps the full window until they answer."""
    state = _solo_agenda(registry, p1_hand=["lead_rider"], p3_hand=["salvage"])
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.passed == ["p3"]  # bot auto-passed at once
    assert pause.auto_pass_at == {} and pause.closes_after is None  # no bluff schedule
    assert pause.seconds == reaction_window.window_seconds(state)
    answered = reaction_pause.pass_pause(state, "p1")
    assert answered.reaction_pause is None  # closes on the human's pass, at once


def test_solo_quick_off_keeps_fixed_length(registry: StaticDataRegistry) -> None:
    """Solo with quick windows OFF: the fixed length (54.11) still applies."""
    state = _solo_agenda(registry, p1_hand=["salvage"], p3_hand=["salvage"])
    state.quick_reaction_windows = False
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None  # not dropped at open - host chose the fixed length
    assert pause.auto_pass_at == {} and pause.closes_after is None
    assert pause.seconds == reaction_window.window_seconds(state)


def _solo_hold(
    registry: StaticDataRegistry, p2_hand: list[str]
) -> tuple[str, GameState]:
    """Sabotage hold with exactly one human seat (p1, the card player); p2 autonomous bot."""
    card, planets = _industrial(registry)
    state = _state([card], p2_hand)
    _own(state, planets)
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    state.players["p1"].control_type = ControlType.HUMAN
    state.players["p2"].control_type = ControlType.BOT
    state.players["p2"].bot_autonomy = True
    state.players["p3"].control_type = ControlType.BOT
    state.players["p3"].bot_autonomy = False
    return card, state


def test_solo_sabotage_hold_autonomous_bot_pass_closes_at_once(
    registry: StaticDataRegistry,
) -> None:
    """(c) Solo hold: the autonomous bot's pass resolves the held card at once."""
    card, state = _solo_hold(registry, ["sabo1"])  # bot holds a playable Sabotage
    assert bot_seat.human_seat_count(state) == 1
    held = _play(state, registry, card)
    assert held.held_play is not None and held.held_play.passed == []  # bot is asked
    done = card_hold.pass_hold(held, registry, "p2")
    assert done.held_play is None  # resolved now - no bluff moment

    card, empty = _solo_hold(registry, ["fs1"])  # bot holds nothing playable
    held_empty = _play(empty, registry, card)
    assert held_empty.held_play is None  # auto-pass at open resolves at once


def test_two_human_seats_keep_the_bluff_schedule(registry: StaticDataRegistry) -> None:
    """(d) 2+ humans: bluff behaviour is unchanged (regression boundary of T-0421)."""
    state = _agenda(registry)
    state.players["p2"].control_type = ControlType.BOT  # p1 and p3 stay human
    assert bot_seat.human_seat_count(state) == 2
    assert reaction_window.bluffing(state)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.passed == ["p3"]
    assert set(pause.auto_pass_at) == {"p3"} and pause.auto_pass_at["p3"] > 0.0
    answered = reaction_pause.pass_pause(state, "p1")
    assert answered.reaction_pause is not None  # held to the bluff moment, as before
    assert answered.reaction_pause.closes_after == answered.reaction_pause.auto_pass_at["p3"]


# --- bots-only game: no bluff delay at all (T-0510, R54 54.13) ------------------------------------


def _bots_only_agenda(
    registry: StaticDataRegistry,
    *,
    p1_hand: list[str],
    p3_hand: list[str],
    autonomous: bool = False,
) -> GameState:
    """Revealed agenda where every seat is a BOT (arena / playtest harness: no human)."""
    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": p1_hand, "p3": p3_hand})
    state.decks.action_card_deck = ["lead_rider"]  # keeps the agenda window live
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    for pid in ("p1", "p2", "p3"):
        state.players[pid].control_type = ControlType.BOT
        state.players[pid].bot_autonomy = autonomous
    return state


def test_bots_only_game_closes_reaction_window_without_bluff_delay(
    registry: StaticDataRegistry,
) -> None:
    """T-0510: with zero human seats there is nobody to hide a hand from, so no
    bluff moment is scheduled - passive bots close at open, an autonomous bot's
    own pass closes at once (the old ``human_seat_count != 1`` gate scheduled a
    bluff delay here, keeping the window open for seconds)."""
    # Passive bots: everyone is engine-passed at open and the window closes then.
    passive = _bots_only_agenda(
        registry, p1_hand=["lead_rider"], p3_hand=["salvage"]
    )
    assert bot_seat.human_seat_count(passive) == 0
    assert not reaction_window.bluffing(passive)
    reaction_pause.sync(passive, registry, now=100.0)
    assert passive.reaction_pause is None  # closed at open - no closes_after schedule

    # Autonomous bots answer themselves; their pass still closes at once.
    autonomous = _bots_only_agenda(
        registry, p1_hand=["lead_rider"], p3_hand=["salvage"], autonomous=True
    )
    assert bot_seat.human_seat_count(autonomous) == 0
    assert not reaction_window.bluffing(autonomous)
    reaction_pause.sync(autonomous, registry, now=100.0)
    pause = autonomous.reaction_pause
    assert pause is not None and pause.passed == ["p3"]  # p1 (autonomous) is asked
    assert pause.auto_pass_at == {} and pause.closes_after is None  # no bluff schedule
    answered = reaction_pause.pass_pause(autonomous, "p1")
    assert answered.reaction_pause is None  # resolved now - not held to a bluff moment

    # Autonomous bot with nothing playable: auto-pass at open closes at once.
    empty = _bots_only_agenda(
        registry, p1_hand=["salvage"], p3_hand=["salvage"], autonomous=True
    )
    reaction_pause.sync(empty, registry, now=100.0)
    assert empty.reaction_pause is None


# --- host toggles mid-window (T-0338 step 2) ------------------------------------------------------


def _client(state: GameState) -> TestClient:
    return TestClient(create_app(store=EventStore(), initial_state=state, now=lambda: 100.0))


def test_enabling_quick_mid_window_schedules_recorded_passes(
    registry: StaticDataRegistry,
) -> None:
    """Quick OFF at open: engine passes recorded with no moments. Enabling quick via
    the API must schedule them (same keys) so the close is never at 0.0 s."""
    state = _agenda(registry)
    state.quick_reaction_windows = False  # bluffing off at open
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.passed == ["p3"] and pause.auto_pass_at == {}
    client = _client(state)
    res = client.post("/reaction-settings/quick", json={"enabled": True})
    assert res.status_code == 200, res.text
    current = client.app.state.service.current_state()  # type: ignore[attr-defined]
    pause = current.reaction_pause
    assert pause is not None and pause.passed == ["p3"]  # p1 still deciding
    expected = round(
        min(pause.seconds, reaction_window.bluff_offset(current, pause.key, "p3")), 2
    )
    assert pause.auto_pass_at == {"p3": expected}
    # The last (manual) answer now closes at the scheduled bluff moment, not 0.0 s.
    done = reaction_pause.pass_pause(current, "p1")
    assert done.reaction_pause is not None
    assert done.reaction_pause.closes_after == expected > 0.0


def test_raising_jitter_mid_window_schedules_recorded_passes(
    registry: StaticDataRegistry,
) -> None:
    """Jitter 0 at open (conscious instant opt-out), then the host raises it."""
    state = _agenda(registry)
    state.reaction_jitter_seconds = 0.0
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.passed == ["p3"] and pause.auto_pass_at == {}
    client = _client(state)
    res = client.post("/reaction-settings/jitter", json={"seconds": 8.0})
    assert res.status_code == 200, res.text
    current = client.app.state.service.current_state()  # type: ignore[attr-defined]
    pause = current.reaction_pause
    assert pause is not None
    expected = round(
        min(pause.seconds, reaction_window.bluff_offset(current, pause.key, "p3")), 2
    )
    assert pause.auto_pass_at == {"p3": expected}


def test_enabling_quick_with_everyone_passed_does_not_close_at_zero(
    registry: StaticDataRegistry,
) -> None:
    """All engine-passed while quick was off: enabling quick must not resolve the
    window at 0.0 s; it lands at the latest deterministic bluff moment."""
    state = _agenda(registry)
    state.quick_reaction_windows = False
    state.players["p1"].private.auto_pass_reactions = True  # p1 engine-passed too
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and set(pause.passed) == {"p1", "p3"} and pause.auto_pass_at == {}
    key = pause.key
    client = _client(state)
    res = client.post("/reaction-settings/quick", json={"enabled": True})
    assert res.status_code == 200, res.text
    current = client.app.state.service.current_state()  # type: ignore[attr-defined]
    pause = current.reaction_pause
    assert pause is not None  # still open - not closed at 0.0 s
    expected = max(
        round(min(pause.seconds, reaction_window.bluff_offset(current, key, pid)), 2)
        for pid in ("p1", "p3")
    )
    assert pause.closes_after == expected > 0.0


def test_manual_only_window_closes_at_once_on_quick_toggle(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 (provenance): passes a person clicked themselves get NO bluff
    moment on a host toggle - an all-manual window closes at once (54.13), it
    does not stay open for seconds with moments for the manual passers."""
    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["lead_rider"]}
    )
    state.quick_reaction_windows = False  # bluffing off: manual passes do not close yet
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None and state.reaction_pause.passed == []
    state = reaction_pause.pass_pause(state, "p1")  # human manual passes
    state = reaction_pause.pass_pause(state, "p3")
    pause = state.reaction_pause
    assert pause is not None and pause.passed == ["p1", "p3"] and pause.auto_pass_at == {}
    client = _client(state)
    res = client.post("/reaction-settings/quick", json={"enabled": True})
    assert res.status_code == 200, res.text
    current = client.app.state.service.current_state()  # type: ignore[attr-defined]
    assert current.reaction_pause is None  # closed at once - no moment was scheduled


def test_mixed_manual_and_bot_window_schedules_only_the_bot_on_toggle(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 (provenance): in a mixed window the host toggle schedules only
    the engine (autonomous bot) pass; the human's manual pass gets no moment."""
    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["lead_rider"]}
    )
    state.quick_reaction_windows = False  # bluffing off at open and at both answers
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].bot_autonomy = True
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None and state.reaction_pause.passed == []
    state = reaction_pause.pass_pause(state, "p1")  # autonomous bot answer (bluffing off)
    state = reaction_pause.pass_pause(state, "p3")  # human manual pass
    pause = state.reaction_pause
    assert pause is not None and pause.passed == ["p1", "p3"] and pause.auto_pass_at == {}
    key = pause.key
    client = _client(state)
    res = client.post("/reaction-settings/quick", json={"enabled": True})
    assert res.status_code == 200, res.text
    current = client.app.state.service.current_state()  # type: ignore[attr-defined]
    pause = current.reaction_pause
    assert pause is not None  # closes at the bot's bluff moment, not at 0.0 s
    expected = round(
        min(pause.seconds, reaction_window.bluff_offset(current, key, "p1")), 2
    )
    assert pause.auto_pass_at == {"p1": expected}  # only the bot; p3 (manual) has none
    assert pause.closes_after == expected > 0.0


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
