"""Reaction-window pacing: component/agent muting, per-combat pass, AFK decay, quick jitter."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    card_hold,
    faction_components,
    reaction_pause,
    reaction_prefs,
    reaction_window,
    visibility,
)
from src.core.event_store import EventStore
from src.core.game_state import ActiveCombat, ControlType, GameState
from src.core.registry import StaticDataRegistry
from tests.test_card_hold import NOW, _industrial, _own, _play, _state
from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

AGENT = faction_components.effect_key(faction_components.LEADER, "naaluagent")


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _combat(state: GameState, position: str = "27") -> None:
    state.active_combat = ActiveCombat(
        kind="space", position=position, attacker="p1", defender="p2"
    )


def _agenda(registry: StaticDataRegistry, p3_hand: list[str]) -> GameState:
    return _revealed(registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": p3_hand})


def _fake_agent(monkeypatch: pytest.MonkeyPatch, owner: str) -> None:
    """``owner`` has a faction agent with a usable (non-standing) window."""

    def available(state: GameState, registry: Any, ids: list[str]) -> list[dict[str, Any]]:
        if owner not in ids:
            return []
        return [{
            "player_id": owner, "kind": faction_components.LEADER, "component_id": "naaluagent",
            "name": "Agent", "text": "", "standing": False,
        }]

    monkeypatch.setattr(faction_components, "available_now", available)


# --- component / agent muting ------------------------------------------------------------------


def test_component_counts_as_reaction_until_muted(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_agent(monkeypatch, "p2")
    state = _state([], [])
    assert reaction_window.has_playable_reaction(state, registry, "p2")
    muted = reaction_prefs.update(state, "p2", mute_components={AGENT: "always"})
    assert not reaction_window.has_playable_reaction(muted, registry, "p2")
    assert "p2" in reaction_window.auto_passers(muted, registry, ["p2"])
    # the (public) eligible list stays complete - the mute is private
    assert reaction_window.window_component_users(muted, registry, ["p2"]) == ["p2"]


def test_component_mute_expires_by_scope(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_agent(monkeypatch, "p2")
    state = reaction_prefs.update(_state([], []), "p2", mute_components={AGENT: "round"})
    assert reaction_prefs.is_component_muted(state, "p2", AGENT)
    state.round_number += 1
    assert not reaction_prefs.is_component_muted(state, "p2", AGENT)
    assert reaction_window.has_playable_reaction(state, registry, "p2")
    reaction_prefs.prune(state)
    assert state.players["p2"].private.reaction_prefs.muted_components == {}


def test_component_mute_for_combat_ends_with_combat(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_agent(monkeypatch, "p2")
    state = _state([], [])
    _combat(state)
    state = reaction_prefs.update(state, "p2", mute_components={AGENT: "combat"})
    assert not reaction_window.has_playable_reaction(state, registry, "p2")
    state.active_combat = None
    assert reaction_window.has_playable_reaction(state, registry, "p2")


def test_component_unmute_and_bad_scope() -> None:
    state = reaction_prefs.update(_state([], []), "p2", mute_components={AGENT: "turn"})
    state = reaction_prefs.update(state, "p2", mute_components={AGENT: None})
    assert state.players["p2"].private.reaction_prefs.muted_components == {}
    with pytest.raises(ValueError):
        reaction_prefs.update(state, "p2", mute_components={AGENT: "agenda"})


def test_component_mutes_are_private() -> None:
    state = reaction_prefs.update(_state([], []), "p2", mute_components={AGENT: "always"})
    seen = visibility.project_for_viewer(state, "p1")
    assert seen.players["p2"].private.reaction_prefs.muted_components == {}
    own = visibility.project_for_viewer(state, "p2")
    assert AGENT in own.players["p2"].private.reaction_prefs.muted_components


def test_component_mute_does_not_change_public_eligible(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_agent(monkeypatch, "p2")
    state = _agenda(registry, [])
    plain = reaction_pause.eligible_players(state, registry, _key_window(state))
    muted = reaction_prefs.update(state, "p2", mute_components={AGENT: "always"})
    assert reaction_pause.eligible_players(muted, registry, _key_window(muted)) == plain
    assert "p2" in plain


def _key_window(state: GameState) -> Any:
    return reaction_pause._key_windows(state)[0]


# --- pass for this combat ----------------------------------------------------------------------


def test_combat_pass_applies_only_to_that_combat() -> None:
    state = _state([], [])
    _combat(state, "27")
    state = reaction_prefs.update(state, "p2", declare={"combat": "combat"})
    assert reaction_prefs.declares_pass(state, "p2", "combat")
    _combat(state, "28")  # a different combat gets a different stamp
    assert not reaction_prefs.declares_pass(state, "p2", "combat")
    reaction_prefs.prune(state)
    assert state.players["p2"].private.reaction_prefs.passes == {}


def test_combat_pass_for_all_categories_ends_with_combat() -> None:
    state = _state([], [])
    _combat(state)
    state = reaction_prefs.update(state, "p2", declare={"all": "combat"})
    assert reaction_prefs.declares_pass(state, "p2", "sabotage")
    state.active_combat = None
    assert not reaction_prefs.declares_pass(state, "p2", "combat")


def test_combat_pass_without_combat_is_dead() -> None:
    state = reaction_prefs.update(_state([], []), "p2", declare={"combat": "combat"})
    assert not reaction_prefs.declares_pass(state, "p2", "combat")


# --- AFK decay ---------------------------------------------------------------------------------


def _open(registry: StaticDataRegistry) -> GameState:
    state = _agenda(registry, ["imp_rider"])
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    return state


def _expire(state: GameState) -> GameState:
    assert state.reaction_pause is not None
    return reaction_pause.release(state, state.reaction_pause.opened_at + 999)


def _strikes(state: GameState, pid: str) -> int:
    return state.players[pid].private.reaction_prefs.afk_strikes


def test_timeout_without_reaction_is_a_strike(registry: StaticDataRegistry) -> None:
    state = _expire(_open(registry))
    assert _strikes(state, "p1") == 1 and _strikes(state, "p3") == 1
    assert _strikes(state, "p2") == 0  # was never asked


def test_pass_and_more_time_are_not_afk(registry: StaticDataRegistry) -> None:
    state = _open(registry)
    state = reaction_pause.pass_pause(state, "p1")
    state = reaction_pause.ask_for_time(state, "p3")
    state = _expire(state)
    assert _strikes(state, "p1") == 0 and _strikes(state, "p3") == 0


def test_engine_auto_pass_is_not_afk(registry: StaticDataRegistry) -> None:
    state = _agenda(registry, ["salvage"])  # p3 has no matching card -> engine passes for them
    reaction_pause.sync(state, registry, now=100.0)
    state = _expire(state)
    assert _strikes(state, "p3") == 0 and _strikes(state, "p1") == 1


def test_activity_in_window_without_pass_is_not_afk(registry: StaticDataRegistry) -> None:
    state = _open(registry)
    assert reaction_prefs.mark_active(state, "p1")  # e.g. played a card, never clicked Pass
    state = _expire(state)
    assert _strikes(state, "p1") == 0 and _strikes(state, "p3") == 1


def test_engine_passes_for_afk_player(registry: StaticDataRegistry) -> None:
    state = _agenda(registry, ["imp_rider"])
    state.players["p3"].private.reaction_prefs.afk_strikes = reaction_prefs.AFK_STRIKES
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    assert "p3" in state.reaction_pause.passed  # despite holding a rider
    assert "p1" not in state.reaction_pause.passed


def test_below_threshold_player_is_still_asked(registry: StaticDataRegistry) -> None:
    state = _agenda(registry, ["imp_rider"])
    state.players["p3"].private.reaction_prefs.afk_strikes = reaction_prefs.AFK_STRIKES - 1
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None and "p3" not in state.reaction_pause.passed


def test_any_action_brings_afk_player_back(registry: StaticDataRegistry) -> None:
    state = _agenda(registry, ["imp_rider"])
    state.players["p3"].private.reaction_prefs.afk_strikes = reaction_prefs.AFK_STRIKES
    assert reaction_prefs.is_afk(state, "p3")
    assert reaction_prefs.mark_active(state, "p3")
    assert not reaction_prefs.is_afk(state, "p3")
    assert not reaction_prefs.mark_active(state, "p3")  # idempotent: nothing to store
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None and "p3" not in state.reaction_pause.passed


def test_repeated_timeouts_reach_afk(registry: StaticDataRegistry) -> None:
    state = _expire(_open(registry))
    reaction_prefs.window_opened(state, ["p3"])
    state.players["p3"].private.reaction_prefs.afk_strikes += 1
    assert reaction_prefs.is_afk(state, "p3")


def test_sabotage_window_timeout_counts(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    state = _play(state, registry, card)
    assert state.held_play is not None
    done = card_hold.release(state, registry, "p1", now=NOW + 999)
    assert _strikes(done, "p2") == 1


def test_afk_state_is_private() -> None:
    state = _state([], [])
    state.players["p2"].private.reaction_prefs.afk_strikes = 5
    seen = visibility.project_for_viewer(state, "p1")
    assert _strikes(seen, "p2") == 0


def test_api_successful_post_resets_afk() -> None:
    """A player's successful UI request is "I'm back"; a rejected one is not (audit 2026-12-01)."""
    state = _state([], [])
    state.players["p2"].private.reaction_prefs.afk_strikes = reaction_prefs.AFK_STRIKES
    app = create_app(store=EventStore(), initial_state=state, now=lambda: NOW)
    client = TestClient(app)
    res = client.post(
        "/chat/send", json={"player_id": "p2", "text": "hi"}, headers={"X-Actor-Id": "p2"}
    )
    assert res.status_code == 200
    assert _strikes(app.state.service.current_state(), "p2") == 0


# --- quick windows + jitter --------------------------------------------------------------------


def test_quick_without_jitter_closes_immediately(registry: StaticDataRegistry) -> None:
    state = _agenda(registry, [])
    state.quick_reaction_windows = True
    # Explicit: without this pin the T-0332 default jitter (8.0) keeps the window
    # until its bluff moment instead of closing at once.
    state.reaction_jitter_seconds = 0.0
    state.players["p1"].private.auto_pass_reactions = True
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None


def test_quick_with_jitter_shortens_instead_of_closing(registry: StaticDataRegistry) -> None:
    """Bluff auto-pass (54.13): the window closes at a private moment, the public length stays."""
    state = _agenda(registry, [])
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 2.0
    state.players["p1"].private.auto_pass_reactions = True
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and reaction_window.all_passed(pause)
    assert pause.seconds == reaction_window.window_seconds(state)  # public length unchanged
    assert pause.closes_after is not None and 0.5 <= pause.closes_after <= 2.0
    assert pause.closes_after == pause.auto_pass_at["p1"]
    assert not reaction_pause.expired(pause, 100.0 + 0.4)
    assert reaction_pause.expired(pause, 100.0 + 2.0)


def test_jitter_ignored_without_quick(registry: StaticDataRegistry) -> None:
    state = _agenda(registry, [])
    state.quick_reaction_windows = False  # explicit: quick defaults ON since T-0332
    state.reaction_jitter_seconds = 2.0
    state.players["p1"].private.auto_pass_reactions = True
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    assert state.reaction_pause.seconds == reaction_window.window_seconds(state)


def test_jitter_range_is_validated() -> None:
    state = _state([], [])
    assert reaction_window.configure_jitter(state, 1.5).reaction_jitter_seconds == 1.5
    for bad in (-0.1, reaction_window.MAX_JITTER_SECONDS + 0.5):
        with pytest.raises(ValueError):
            reaction_window.configure_jitter(state, bad)


def test_last_manual_pass_with_jitter_keeps_window(registry: StaticDataRegistry) -> None:
    state = _agenda(registry, [])
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 1.0
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    state = reaction_pause.pass_pause(state, "p1")
    # Only manual passes: the players' own choice reveals nothing - the window ends at once (54.13).
    assert state.reaction_pause is None


# --- autonomous-bot bluff passes in a Sabotage hold (T-0338 steps 1 and 3) ----------------------


def _bot_seat(state: GameState, pid: str) -> None:
    state.players[pid].control_type = ControlType.BOT
    state.players[pid].bot_autonomy = True


def test_autonomous_bot_held_pass_lands_at_bluff_moment_regardless_of_hand(
    registry: StaticDataRegistry,
) -> None:
    """T-0338 step 1 (hold mirror): a bot answering via ``pass_hold`` is scheduled.

    Sole eligible p2, same (seed, hold key, player): closes_after is identical
    whether p2 held a playable Sabotage (answered itself) or nothing playable
    (engine auto-passed it at open) - timing independent of hand contents."""
    card, planets = _industrial(registry)

    playable = _state([card], ["sabo1"])
    _own(playable, planets)
    playable.quick_reaction_windows = True
    playable.reaction_jitter_seconds = 8.0
    playable.rng_seed = 42
    _bot_seat(playable, "p2")
    held = _play(playable, registry, card)
    assert held.held_play is not None and held.held_play.passed == []  # bot is asked
    expected = round(
        min(
            held.held_play.seconds,
            reaction_window.bluff_offset(playable, card_hold.hold_key(held.held_play), "p2"),
        ),
        2,
    )
    answered = card_hold.pass_hold(held, registry, "p2")
    assert answered.held_play is not None  # not resolved at 0.0 s
    assert answered.held_play.auto_pass_at == {"p2": expected}
    assert answered.held_play.closes_after == expected > 0.0
    assert not card_hold.expired(answered.held_play, NOW + 1.0)
    assert card_hold.expired(answered.held_play, NOW + expected)

    empty = _state([card], ["fs1"])  # no Sabotage: engine auto-pass at open
    _own(empty, planets)
    empty.quick_reaction_windows = True
    empty.reaction_jitter_seconds = 8.0
    empty.rng_seed = 42
    _bot_seat(empty, "p2")
    held_empty = _play(empty, registry, card)
    assert held_empty.held_play is not None and held_empty.held_play.passed == ["p2"]
    assert held_empty.held_play.closes_after == expected  # identical despite different hand

    # A person's manual held pass still resolves at once (unchanged semantics).
    human = _state([card], ["sabo1"])
    _own(human, planets)
    human.quick_reaction_windows = True
    human.reaction_jitter_seconds = 8.0
    human.rng_seed = 42
    done = card_hold.pass_hold(_play(human, registry, card), registry, "p2")
    assert done.held_play is None and done.players["p1"].trade_goods == 3


def test_counter_cancel_reschedules_restored_passes_without_stale_moments(
    registry: StaticDataRegistry,
) -> None:
    """T-0338 step 3: cancelling a counter Sabotage by component restores the
    original window; its passes are re-scheduled under the new hold key and no
    stale counter-window moment (or early-close) survives."""
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    state.players["p3"].private.action_cards = ["fs1"]  # engine auto-pass at open
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    held = _play(state, registry, card)
    assert held.held_play is not None
    assert held.held_play.eligible == ["p2", "p3"]
    assert held.held_play.passed == ["p3"]
    # p2's Sabotage waits for a component cancel (p3) - a fresh counter window.
    countered = card_hold.begin_counter(
        held, registry, "p2", "sabo1", {}, ["p3"], now=NOW + 1.0
    )
    assert countered.held_play is not None and countered.held_play.counter is not None
    # Simulate any stale moment left over from the counter window.
    countered.held_play.auto_pass_at = {"p3": 0.5}
    countered.held_play.closes_after = 0.5

    card_hold.cancel_by_component(countered)  # MUTATES countered

    restored = countered.held_play
    assert restored is not None and restored.counter is None
    assert restored.eligible == ["p2", "p3"] and restored.passed == ["p3"]
    expected = round(
        min(
            restored.seconds,
            reaction_window.bluff_offset(countered, card_hold.hold_key(restored), "p3"),
        ),
        2,
    )
    assert restored.auto_pass_at == {"p3": expected}  # re-scheduled, not the stale 0.5
    assert restored.auto_pass_at["p3"] != 0.5 and restored.auto_pass_at["p3"] > 0.0
    assert restored.closes_after is None  # no stale early close survives


def test_enabling_quick_mid_hold_schedules_recorded_passes(
    registry: StaticDataRegistry,
) -> None:
    """T-0338 step 2 (hold): enabling quick via the API while a Sabotage window is
    open re-schedules its recorded engine pass instead of resolving at 0.0 s."""
    card, planets = _industrial(registry)
    state = _state([card], ["fs1"])  # p2 engine-passed at open (no Sabotage)
    _own(state, planets)
    state.quick_reaction_windows = False  # bluffing off at open
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    held = _play(state, registry, card)
    assert held.held_play is not None and held.held_play.passed == ["p2"]
    assert held.held_play.auto_pass_at == {}

    app = create_app(store=EventStore(), initial_state=held, now=lambda: NOW)
    client = TestClient(app)
    res = client.post("/reaction-settings/quick", json={"enabled": True})
    assert res.status_code == 200, res.text
    current = app.state.service.current_state()
    assert current.held_play is not None  # not resolved at 0.0 s
    expected = round(
        min(
            current.held_play.seconds,
            reaction_window.bluff_offset(
                current, card_hold.hold_key(current.held_play), "p2"
            ),
        ),
        2,
    )
    assert current.held_play.auto_pass_at == {"p2": expected}
    assert current.held_play.closes_after == expected > 0.0


def test_manual_only_hold_resolves_at_once_on_quick_toggle(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 (provenance, hold): a manual Sabotage-window pass gets no bluff
    moment on a host toggle - enabling quick resolves the held card at once."""
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])  # p2 asked (playable Sabotage), human
    _own(state, planets)
    state.quick_reaction_windows = False  # bluffing off at open and at the pass
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    held = _play(state, registry, card)
    assert held.held_play is not None and held.held_play.passed == []
    held = card_hold.pass_hold(held, registry, "p2")  # manual pass, quick off: stays open
    assert held.held_play is not None and held.held_play.auto_pass_at == {}

    app = create_app(store=EventStore(), initial_state=held, now=lambda: NOW)
    client = TestClient(app)
    res = client.post("/reaction-settings/quick", json={"enabled": True})
    assert res.status_code == 200, res.text
    current = app.state.service.current_state()
    assert current.held_play is None  # resolved at once - no moment was scheduled
    assert current.players["p1"].trade_goods == 3


def test_mixed_manual_and_bot_hold_schedules_only_the_bot_on_toggle(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 (provenance, hold): the toggle schedules only the autonomous
    bot's pass; the human's manual pass in the same window gets no moment."""
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    state.players["p3"].private.action_cards = ["sabo2"]
    state.quick_reaction_windows = False  # bluffing off at open and at both answers
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    _bot_seat(state, "p2")
    held = _play(state, registry, card)
    assert held.held_play is not None and held.held_play.eligible == ["p2", "p3"]
    assert held.held_play.passed == []  # both asked (playable Sabotage each)
    held = card_hold.pass_hold(held, registry, "p2")  # autonomous bot answer, bluffing off
    held = card_hold.pass_hold(held, registry, "p3")  # human manual pass
    assert held.held_play is not None and held.held_play.passed == ["p2", "p3"]
    assert held.held_play.auto_pass_at == {}

    app = create_app(store=EventStore(), initial_state=held, now=lambda: NOW)
    client = TestClient(app)
    res = client.post("/reaction-settings/quick", json={"enabled": True})
    assert res.status_code == 200, res.text
    current = app.state.service.current_state()
    assert current.held_play is not None  # closes at the bot's bluff moment
    expected = round(
        min(
            current.held_play.seconds,
            reaction_window.bluff_offset(
                current, card_hold.hold_key(current.held_play), "p2"
            ),
        ),
        2,
    )
    assert current.held_play.auto_pass_at == {"p2": expected}  # p3 (manual) has none
    assert current.held_play.closes_after == expected > 0.0


def test_counter_cancel_schedules_only_engine_restored_passes(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 (provenance, counter cancel): re-scheduling the restored window
    schedules the engine auto-pass (p3, no Sabotage) but NOT the human's manual
    pass (p2, held a playable Sabotage and clicked pass themselves)."""
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    state.players["p3"].private.action_cards = ["fs1"]  # engine auto-pass at open
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 8.0
    state.rng_seed = 42
    held = _play(state, registry, card)
    assert held.held_play is not None and held.held_play.passed == ["p3"]
    held = card_hold.pass_hold(held, registry, "p2")  # human manual pass (sabo in hand)
    assert held.held_play is not None and held.held_play.passed == ["p3", "p2"]
    assert "p2" not in held.held_play.auto_pass_at  # manual: no moment at pass time

    countered = card_hold.begin_counter(
        held, registry, "p3", "fs1", {}, ["p2"], now=NOW + 1.0
    )
    assert countered.held_play is not None and countered.held_play.counter is not None
    card_hold.cancel_by_component(countered)  # MUTATES countered

    restored = countered.held_play
    assert restored is not None and restored.counter is None
    assert restored.eligible == ["p2", "p3"] and restored.passed == ["p3", "p2"]
    expected = round(
        min(
            restored.seconds,
            reaction_window.bluff_offset(countered, card_hold.hold_key(restored), "p3"),
        ),
        2,
    )
    assert restored.auto_pass_at == {"p3": expected}  # only the engine pass; p2 none
    assert restored.closes_after is None
