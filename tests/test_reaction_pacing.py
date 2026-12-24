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


# --- reopened windows: the 6 s floor and the waiting owner (54.17, T-0906) ----------------------


def test_reopened_close_moment_floor_over_many_seeds(registry: StaticDataRegistry) -> None:
    """A reopened network window draws 6 s to today's maximum (combat 6-10, else 6-20) with
    today's skew; the first-window draw is unchanged (some seeds still give under 6 s), and
    the draw is identical with and without a waiting play (it reads only seed/key/seq)."""
    from src.core.game_state import QueuedPlay

    key = "3|agenda_revealed|after|{}"
    for in_combat in (False, True):
        low_seen = False
        for seed in range(1, 301):
            state = _agenda(registry, [])
            state.rng_seed = seed * 7919
            state.situation_seq = seed
            if in_combat:
                _combat(state)
            first = reaction_window.close_moment(state, key)
            reopened = reaction_window.close_moment(state, key, reopened=True)
            low_seen = low_seen or first < 6.0
            if in_combat:
                assert 6.0 <= reopened <= reaction_window.COMBAT_MAX_SECONDS
                assert 3.0 <= first <= reaction_window.COMBAT_MAX_SECONDS
            else:
                assert 6.0 <= reopened <= reaction_window.MAX_SECONDS
                assert 4.0 <= first <= reaction_window.MAX_SECONDS
            # A waiting play (or its absence) cannot move the draw either way.
            state.queued_plays = [
                QueuedPlay(player_id="p1", kind="action_card", item_id="lead_rider",
                           window_key=key, event="agenda_revealed", moment="after", seq=1)
            ]
            assert reaction_window.close_moment(state, key, reopened=True) == reopened
            assert reaction_window.close_moment(state, key) == first
        assert low_seen  # the floor really raises draws that used to come out under 6 s


def test_waiting_owner_not_auto_passed_but_declared_pass_means_keep(
    registry: StaticDataRegistry,
) -> None:
    """54.17/T-0906: in a reopened window the human owner of the waiting play is not passed by
    the engine (even with no other playable card) - except by their own declared pass or
    "Skip all reactions". A bot owner keeps today's auto-pass."""
    from src.core.game_state import QueuedPlay

    state = _agenda(registry, [])
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    key = state.reaction_pause.key
    # p1's only card is the queued (reserved) one: without the exemption it auto-passes.
    state.queued_plays = [
        QueuedPlay(player_id="p1", kind="action_card", item_id="lead_rider",
                   window_key=key, event="agenda_revealed", moment="after", seq=1)
    ]
    assert "p1" not in reaction_window.auto_passers(
        state, registry, ["p1"], window_key=key
    )
    skipped = state.clone()
    skipped.players["p1"].private.auto_pass_reactions = True
    assert "p1" in reaction_window.auto_passers(skipped, registry, ["p1"], window_key=key)
    declared = reaction_prefs.update(
        state.clone(), "p1", declare={"all": "always"}
    )
    assert "p1" in reaction_window.auto_passers(declared, registry, ["p1"], window_key=key)
    bot = state.clone()
    bot.players["p1"].control_type = ControlType.BOT
    bot.players["p1"].bot_autonomy = True
    assert "p1" in reaction_window.auto_passers(bot, registry, ["p1"], window_key=key)


def test_solo_reopened_window_waits_for_the_waiting_owner(
    registry: StaticDataRegistry,
) -> None:
    """Solo (54.17/T-0906): the reopened window stays open for the human owner of the waiting
    play even when nobody holds another card - without the exemption `sync` would settle it
    at once and resolve the play before the owner could answer."""
    from src.core.game_state import QueuedPlay

    state = _solo(_revealed(registry, [LAW, DIRECTIVE], {"p1": ["salvage"]}), autonomous=False)
    state.decks.action_card_deck = ["lead_rider"]  # the public filter opens the window
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None  # first window: nobody can react, settles at once
    key = state.reaction_pause_seen[0]  # the agenda-revealed window sync saw first
    state.reaction_pause_seen = []
    state.queued_plays = [
        QueuedPlay(player_id="p1", kind="action_card", item_id="lead_rider",
                   window_key=key, event="agenda_revealed", moment="after", seq=1)
    ]
    reaction_pause.sync(state, registry, now=200.0)
    assert state.reaction_pause is not None  # stays open for the owner...
    assert "p1" not in state.reaction_pause.passed  # ...who has not been passed for


def test_old_save_without_reopen_fields_loads() -> None:
    """T-0906 fields default: a save written before them loads with reopened=False/no marker,
    and a new save round-trips the values."""
    registry = StaticDataRegistry()
    opened = _agenda(registry, ["salvage"])
    reaction_pause.sync(opened, registry, now=100.0)
    assert opened.reaction_pause is not None
    raw = opened.model_dump()
    assert raw["reaction_pause"] is not None
    for field in ("reopened", "reopened_after_player_id", "reopened_after_card_id",
                  "reopened_after_kind"):
        raw["reaction_pause"].pop(field, None)
    raw.pop("pending_window_reopen", None)
    loaded = GameState.model_validate(raw)
    assert loaded.pending_window_reopen is None
    assert loaded.reaction_pause is not None and loaded.reaction_pause.reopened is False
    assert loaded.reaction_pause.reopened_after_card_id is None
    # Round-trip of the new fields.
    opened.reaction_pause.reopened = True
    opened.reaction_pause.reopened_after_card_id = "mb1"
    again = GameState.model_validate(opened.model_dump())
    assert again.reaction_pause is not None and again.reaction_pause.reopened_after_card_id == "mb1"


def test_take_back_restores_the_secret_moment_after_shortening(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 (point 6): with an autonomous bot asked too, all-answered clicks shorten the
    window to the 3 s floor. A take back makes the owner undecided again, so the window's
    OWN secret moment comes back - More time extensions kept."""
    from src.core import action_cards, queued_plays
    from src.core import reaction_pause as rp

    state = _revealed(
        registry, [LAW, DIRECTIVE],
        {"p1": ["lead_rider"], "p2": ["salvage"], "p3": ["salvage"]},
    )
    state.players["p3"].control_type = ControlType.BOT
    state.players["p3"].bot_autonomy = True
    rp.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    key = state.reaction_pause.key
    own_moment = reaction_window.close_moment(state, key)

    state = rp.ask_for_time(state, "p2")  # More time: +10 s on the secret moment
    queued, implemented = action_cards.play_action_card(
        state, registry, "p1", "lead_rider",
        {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2},
    )
    assert implemented
    state = rp.pass_pause(queued, "p2")  # every person has now answered (queue counts)
    assert state.reaction_pause is not None
    assert state.reaction_pause.closes_after == reaction_window.COMBAT_MIN_SECONDS  # shortened

    state = queued_plays.take_back(state, "p1")
    assert state.reaction_pause is not None
    assert "p1" not in state.reaction_pause.answered  # undecided again
    assert state.reaction_pause.closes_after == own_moment + reaction_window.WAIT_EXTENSION_SECONDS


def test_undo_and_hold_rewind_keep_the_reopened_clock() -> None:
    """Point 9: the reopened window's close moment is snapshot data - Undo/redo and the Hold
    chain hand back the very same ``closes_after`` (recompute would drift with seqs)."""
    from src.core.event_store import EventStore
    from src.core.game_state import ReactionPause

    pause = ReactionPause(
        key="1|k", event="agenda_revealed", moment="after", label="Agenda",
        opened_at=100.0, eligible=["p1"], closes_after=7.25, reopened=True,
    )
    store = EventStore(":memory:")
    first = _state([], [])
    first.reaction_pause = pause
    seq1 = store.commit(first, "initial")
    later = first.clone()
    assert later.reaction_pause is not None
    later.reaction_pause.closes_after = 17.25  # e.g. restored after a take back
    seq2 = store.commit(later, "reaction-pause:pass:p1")

    chain = store.recent_chain(2)
    assert [seq for seq, _label, _s in chain] == [seq1, seq2]
    first_pause = chain[0][2].reaction_pause
    assert first_pause is not None and first_pause.closes_after == 7.25
    undone = store.undo()
    assert undone is not None and undone.reaction_pause is not None
    assert undone.reaction_pause.closes_after == 7.25 and undone.reaction_pause.reopened
    redone = store.redo()
    assert redone is not None and redone.reaction_pause is not None
    assert redone.reaction_pause.closes_after == 17.25
    store.close()
