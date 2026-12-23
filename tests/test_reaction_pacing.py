"""Reaction windows: component/agent muting, per-combat pass, close moment (54.11-54.12)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api import web_game
from src.api.app import create_app
from src.core import (
    action_cards,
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


# --- nobody is AFK (54.12 e) --------------------------------------------------------------------


def test_timeouts_never_pass_for_a_silent_player(registry: StaticDataRegistry) -> None:
    """A window waits for nobody, so silence costs nothing: still asked next time (54.12 e).
    An old save's AFK fields load by being dropped."""
    from src.core.game_state import ReactionPrefs

    prefs = ReactionPrefs.model_validate({"afk_strikes": 9, "responded": True})
    assert not hasattr(prefs, "afk_strikes")
    state = _agenda(registry, ["imp_rider"])
    for number in range(4):
        reaction_pause.sync(state, registry, now=1000.0 * number)
        assert state.reaction_pause is not None and state.reaction_pause.passed == []
        state = reaction_pause.release(state, 1000.0 * number + 999)
        state.reaction_pause_seen = []


# --- network: one secret close moment per window ------------------------------------------------


@pytest.mark.parametrize(
    ("combat", "low", "high", "mean_low", "mean_high"),
    [(False, 4.0, 20.0, 7.0, 9.0), (True, 3.0, 10.0, 4.5, 5.5)],
)
def test_close_moments_over_many_windows(
    combat: bool, low: float, high: float, mean_low: float, mean_high: float
) -> None:
    state = _state([], [])
    state.rng_seed = 7
    if combat:
        _combat(state)
    moments = [reaction_window.close_moment(state, f"w{n}") for n in range(2000)]
    assert all(low <= moment <= high for moment in moments)
    assert mean_low <= sum(moments) / len(moments) <= mean_high
    assert len(set(moments)) > 300  # it really varies


def _opened(registry: StaticDataRegistry, p3_hand: list[str]) -> GameState:
    state = _agenda(registry, p3_hand)
    state.rng_seed = 42
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    return state


def test_hands_change_neither_the_moment_nor_any_release_answer(
    registry: StaticDataRegistry,
) -> None:
    states = [_opened(registry, hand) for hand in (["salvage"], ["imp_rider"])]
    windows = [state.reaction_pause for state in states]
    assert windows[0] is not None and windows[1] is not None
    assert windows[0].passed != windows[1].passed  # the engine knows the difference
    answers = [
        [reaction_pause.try_release(state, 100.0 + tick / 4)[1] for tick in range(90)]
        for state in states
    ]
    assert answers[0] == answers[1]
    assert True in answers[0] and False in answers[0]

    card, planets = _industrial(registry)
    held = []
    for hand in (["sabo1"], ["fs1"]):
        state = _state([card], hand)
        state.rng_seed = 42
        _own(state, planets)
        held.append(_play(state, registry, card))
    answers = [
        [
            card_hold.try_release(state, registry, "p1", now=NOW + tick / 4)[1]
            for tick in range(90)
        ]
        for state in held
    ]
    assert answers[0] == answers[1]
    assert True in answers[0] and False in answers[0]


def test_replayed_step_gives_the_same_window(registry: StaticDataRegistry) -> None:
    """Undo, then the same play later on the clock: the same close moment."""
    before = _agenda(registry, ["salvage"])
    before.rng_seed = 42
    pauses = []
    for now in (100.0, 555.0):
        state = before.clone()
        reaction_pause.sync(state, registry, now=now)
        assert state.reaction_pause is not None
        pauses.append(state.reaction_pause.closes_after)
    assert pauses[0] is not None and pauses[0] == pauses[1]

    card, planets = _industrial(registry)
    base = _state([card], ["sabo1"])
    base.rng_seed = 42
    _own(base, planets)
    holds = []
    for now in (100.0, 555.0):
        held = action_cards.play_action_card(base, registry, "p1", card, {}, now=now)[0].held_play
        assert held is not None
        holds.append(held.closes_after)
    assert holds[0] is not None and holds[0] == holds[1]


def test_new_game_is_seeded_before_its_first_window(registry: StaticDataRegistry) -> None:
    app = create_app(registry=registry, store=EventStore(":memory:"))
    players = [{"faction_id": "hacan"}, {"faction_id": "sol"}]
    assert TestClient(app).post("/game/new", json={"players": players}).status_code == 200
    assert app.state.service.current_state().rng_seed != 0


# --- network: what closes a window sooner --------------------------------------------------------


def test_engine_pass_never_shortens_a_window(registry: StaticDataRegistry) -> None:
    state = _opened(registry, ["salvage"])  # the engine passes for p3
    assert state.reaction_pause is not None and state.reaction_pause.passed == ["p3"]
    moment = state.reaction_pause.closes_after
    state = reaction_pause.pass_pause(state, "p1")
    assert state.reaction_pause is not None  # a close here would say "p3 had nothing"
    assert state.reaction_pause.closes_after == moment
    assert reaction_pause.pass_pause(state, "p3").reaction_pause is None  # both clicked


def test_declared_pass_never_shortens_a_window(registry: StaticDataRegistry) -> None:
    state = _opened(registry, ["imp_rider"])
    assert state.reaction_pause is not None
    moment = state.reaction_pause.closes_after
    for pid in ("p1", "p3"):
        state = reaction_window.set_auto_pass(state, pid, True)
    state = reaction_window.settle_answered(state, registry)
    assert state.reaction_pause is not None and state.reaction_pause.closes_after == moment


def test_passive_bots_only_window_closes_at_once(registry: StaticDataRegistry) -> None:
    """No eligible person and only passive bots asked (public seats): nobody can answer, so the
    network window closes at once instead of waiting out its moment (54.11)."""
    # p2 and p3 are people (network), but only p1 is eligible and it is a passive bot.
    state = _agenda(registry, [])
    assert reaction_pause.would_pause_stay(state, registry) is True  # p1 is a person here
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].bot_autonomy = False
    assert reaction_pause.would_pause_stay(state, registry) is False
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None


def test_autonomous_bot_only_window_gets_the_floor(registry: StaticDataRegistry) -> None:
    """An autonomous bot among the eligible keeps the window - but only to the 3 s floor, so
    its hand still cannot be read from the timing (54.11)."""
    # p2 and p3 are people (network), but only p1 is eligible and it is an autonomous bot.
    state = _agenda(registry, [])
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].bot_autonomy = True
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    assert state.reaction_pause.closes_after == reaction_window.COMBAT_MIN_SECONDS


def test_sabotage_window_needs_every_click(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    state.players["p3"].private.action_cards = ["fs1"]
    held = card_hold.pass_hold(_play(state, registry, card), registry, "p2")
    assert held.held_play is not None
    with pytest.raises(ValueError, match="already passed"):
        card_hold.pass_hold(held, registry, "p2")
    done = card_hold.pass_hold(held, registry, "p3")
    assert done.held_play is None and done.players["p1"].trade_goods == 3


# --- solo: no clock ------------------------------------------------------------------------------


def _solo(state: GameState, *, autonomous: bool) -> GameState:
    for pid in ("p2", "p3"):
        state.players[pid].control_type = ControlType.BOT
        state.players[pid].bot_autonomy = autonomous
    return state


def test_solo_window_waits_for_the_person(registry: StaticDataRegistry) -> None:
    state = _solo(_agenda(registry, ["salvage"]), autonomous=False)
    clock = [100.0]
    app = create_app(
        registry=registry, store=EventStore(":memory:"), initial_state=GameState(),
        now=lambda: clock[0],
    )
    client, service = TestClient(app), app.state.service
    service.replace_state(state, label="agenda:reveal")
    clock[0] += 600.0
    probe = client.post("/reaction-pause/release", json={"actor_id": "p1"})
    assert probe.status_code == 200 and probe.json()["released"] is False
    current = service.current_state()
    assert current.reaction_pause is not None
    payload = web_game._reaction_pause(current)
    assert payload is not None and payload["pauseSeconds"] is None  # no clock to show
    with pytest.raises(ValueError, match="no time limit"):
        reaction_pause.ask_for_time(current, "p1")
    done = client.post("/reaction-pause/pass", json={"actor_id": "p1"})
    assert done.status_code == 200, done.text
    assert service.current_state().reaction_pause is None


def test_solo_window_without_a_card_does_not_stop_the_game(registry: StaticDataRegistry) -> None:
    state = _solo(_revealed(registry, [LAW, DIRECTIVE], {"p1": ["salvage"]}), autonomous=False)
    state.decks.action_card_deck = ["lead_rider"]  # the public filter opens the window
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None
    assert state.reaction_pause_seen  # it did open


def test_solo_window_left_to_a_stuck_bot_ends(registry: StaticDataRegistry) -> None:
    state = _solo(_agenda(registry, ["imp_rider"]), autonomous=True)
    reaction_pause.sync(state, registry, now=100.0)
    state = reaction_pause.pass_pause(state, "p1")
    assert state.reaction_pause is not None and state.reaction_pause.passed == ["p1"]
    assert not reaction_pause.try_release(state, 100.0 + reaction_window.MAX_SECONDS - 1)[1]
    assert reaction_pause.try_release(state, 100.0 + reaction_window.MAX_SECONDS)[1]
