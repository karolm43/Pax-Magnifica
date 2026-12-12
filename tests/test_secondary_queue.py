"""Queued strategy card secondary decisions (parallel queueing) - RULES.md 30.13."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import strategic_action, timing, visibility
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState, WindowType
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _four() -> GameState:
    """p1 active with Leadership; p2, p3, p4 answer clockwise."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3", "p4"],
        players={
            "p1": PlayerState(player_id="p1", color="red", strategy_cards=[1]),
            "p2": PlayerState(player_id="p2", color="green"),
            "p3": PlayerState(player_id="p3", color="blue"),
            "p4": PlayerState(player_id="p4", color="yellow"),
        },
    )


def _played(registry: StaticDataRegistry) -> GameState:
    """Leadership played, primary still being resolved."""
    return strategic_action.play_strategy_card(_four(), registry, "p1", 1)


def _finish_primary(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = strategic_action.submit_primary_step(state, registry, "p1", {})
    return strategic_action.submit_primary_step(state, registry, "p1", {"tactical": 3})


def test_players_may_queue_while_the_primary_resolves(registry: StaticDataRegistry) -> None:
    state = _played(registry)
    assert strategic_action.queue_order(state) == (1, ["p2", "p3", "p4"])
    options = strategic_action.queue_options(state, registry, "p3")
    assert options is not None and options["ahead"] == ["p2"] and options["queued"] is None
    assert strategic_action.queue_options(state, registry, "p1") is None  # the active player
    with pytest.raises(ValueError, match="not waiting"):
        strategic_action.queue_secondary(state, "p1", execute=False)


def test_queued_decisions_resolve_in_clockwise_order(registry: StaticDataRegistry) -> None:
    state = _played(registry)
    state = strategic_action.queue_secondary(state, "p3", execute=False)
    state = strategic_action.queue_secondary(state, "p4", execute=False)
    state = _finish_primary(state, registry)
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.STRATEGY_SECONDARY
    assert window.current_responder == "p2"  # p2 did not queue: the order is kept
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=False)
    assert state.pending_window is None  # p3 and p4 resolved right after, in order
    assert state.secondary_queue == {}


def test_queue_again_replaces_and_unqueue_withdraws(registry: StaticDataRegistry) -> None:
    state = _played(registry)
    state = strategic_action.queue_secondary(state, "p2", execute=True)
    state = strategic_action.queue_secondary(state, "p2", execute=False)
    assert state.secondary_queue["p2"].execute is False
    withdrawn = strategic_action.cancel_queued_secondary(state, "p2")
    assert withdrawn.secondary_queue == {}
    assert strategic_action.cancel_queued_secondary(withdrawn, "p2") is withdrawn


def test_queued_follow_opens_the_window_normally(registry: StaticDataRegistry) -> None:
    """User decision 2026-11-30 (RULES.md 30.13): a queued Follow resolves nothing by itself -
    the player gets the ordinary secondary window on their turn, no token is spent before."""
    state = strategic_action.queue_secondary(_played(registry), "p2", execute=True)
    tokens = state.players["p2"].strategic_cc
    state = _finish_primary(state, registry)
    window = state.pending_window
    assert window is not None and window.current_responder == "p2"
    assert state.players["p2"].strategic_cc == tokens
    assert "p2" not in state.secondary_queue
    passed = strategic_action.resolve_secondary(state, registry, "p2", execute=False)
    assert passed.pending_window is not None


def test_decisions_with_choices_cannot_be_queued(registry: StaticDataRegistry) -> None:
    with pytest.raises(ValueError, match="on your turn"):
        strategic_action.queue_secondary(
            _played(registry), "p2", execute=True, payload={"tactical": 3}
        )


def test_queue_is_private_until_it_resolves(registry: StaticDataRegistry) -> None:
    state = strategic_action.queue_secondary(_played(registry), "p3", execute=True)
    mine = state.clone()
    visibility.redact_reaction_windows(mine, "p3")
    assert mine.secondary_queue["p3"].execute is True
    theirs = state.clone()
    visibility.redact_reaction_windows(theirs, "p2")
    queued = theirs.secondary_queue["p3"]
    assert queued.hidden and queued.execute is False and queued.payload == {}


def test_new_strategic_action_clears_the_queue(registry: StaticDataRegistry) -> None:
    state = strategic_action.queue_secondary(_played(registry), "p3", execute=False)
    state = _finish_primary(state, registry)
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=False)
    assert state.secondary_queue == {}


def test_nothing_to_queue_outside_a_strategic_action(registry: StaticDataRegistry) -> None:
    assert strategic_action.queue_order(_four()) is None
    with pytest.raises(ValueError, match="No strategy card"):
        strategic_action.queue_secondary(_four(), "p2", execute=False)


def test_api_queue_endpoints(registry: StaticDataRegistry) -> None:
    app = create_app(
        registry=registry, store=EventStore(":memory:"), initial_state=_played(registry)
    )
    client, service = TestClient(app), app.state.service
    options = client.get("/strategy/queue-options", params={"player_id": "p3"}).json()
    assert options["initiative"] == 1 and options["ahead"] == ["p2"]
    body = {"player_id": "p3", "execute": False}
    assert client.post("/strategy/secondary/queue", json=body,
                       headers={"X-Actor-Id": "p3"}).status_code == 200
    assert "p3" in service.current_state().secondary_queue
    assert client.post("/strategy/secondary/unqueue", json=body,
                       headers={"X-Actor-Id": "p3"}).status_code == 200
    assert service.current_state().secondary_queue == {}
    bad = client.post("/strategy/secondary/queue", json={"player_id": "p1", "execute": False},
                      headers={"X-Actor-Id": "p1"})
    assert bad.status_code == 422


# --- Cannot-pay skips of queued decisions (RULES.md 30.1a + 30.13, T-0422) ---


def _tech_state() -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3", "p4"],
        players={
            "p1": PlayerState(player_id="p1", color="red", strategy_cards=[7]),
            "p2": PlayerState(player_id="p2", color="green"),
            "p3": PlayerState(player_id="p3", color="blue"),
            "p4": PlayerState(player_id="p4", color="yellow"),
        },
    )


def _finish_tech_primary(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = strategic_action.submit_primary_step(state, registry, "p1", {"tech": None})
    return strategic_action.submit_primary_step(state, registry, "p1", {"tech": None})


def _skips(state: GameState) -> list[dict[str, object]]:
    return [e for e in state.ability_notes if e.get("secondary_skipped")]


def test_queued_follow_from_a_tokenless_player_is_skipped_with_the_note(
    registry: StaticDataRegistry,
) -> None:
    state = _tech_state()
    state.players["p2"].strategic_cc = 0
    state = strategic_action.play_strategy_card(state, registry, "p1", 7)
    state = strategic_action.queue_secondary(state, "p2", execute=True)
    state = _finish_tech_primary(state, registry)
    window = state.pending_window
    assert window is not None
    assert window.current_responder == "p3"  # p2's queued Follow never opened a prompt
    assert "p2" in window.responded
    assert "p2" not in state.secondary_queue
    skips = _skips(state)
    assert [s["player"] for s in skips] == ["p2"]
    assert skips[0]["detail"] == "cannot_pay:no_strategy_token"


def test_queued_dont_follow_from_a_tokenless_player_keeps_its_behaviour(
    registry: StaticDataRegistry,
) -> None:
    """A queued "Don't follow" passes as today (RULES.md 30.1a) - no cannot-pay note."""
    state = _tech_state()
    state.players["p2"].strategic_cc = 0
    state = strategic_action.play_strategy_card(state, registry, "p1", 7)
    state = strategic_action.queue_secondary(state, "p2", execute=False)
    state = _finish_tech_primary(state, registry)
    window = state.pending_window
    assert window is not None
    assert window.current_responder == "p3"
    assert "p2" in window.responded
    assert _skips(state) == []


def _production_waiting_window(execute: bool) -> GameState:
    """p2 followed and its standalone production just finished (Warfare-style await);
    p3 (tokenless) queued a decision; p4 can pay."""
    state = _tech_state()
    state.players["p3"].strategic_cc = 0
    opened = timing.open_window(
        state, WindowType.STRATEGY_SECONDARY, ["p2", "p3", "p4"],
        context={"initiative": 7, "free": "", "cost": 1},
    )
    opened = strategic_action.queue_secondary(opened, "p3", execute=execute)
    assert opened.pending_window is not None
    opened.pending_window.context = {
        **opened.pending_window.context,
        strategic_action._AWAIT_PRODUCTION_KEY: "p2",
    }
    return opened


def test_queued_dont_follow_after_production_is_a_plain_pass_not_a_skip() -> None:
    """Reviewer SHOULD_FIX (T-0422 attempt 2): the post-production head applies a queued
    "Don't follow" as a pass (RULES.md 30.1a/30.13) - consumed, advanced, NO cannot-pay
    note - instead of popping it into a skip."""
    state = _production_waiting_window(execute=False)
    after = strategic_action.after_standalone_production(state)
    window = after.pending_window
    assert window is not None
    assert window.responded == ["p2", "p3"]  # p2 finished, p3's queued pass applied
    assert window.current_responder == "p4"
    assert "p3" not in after.secondary_queue
    assert _skips(after) == []


def test_queued_follow_after_production_is_skipped_with_the_note() -> None:
    """The same path still skips a queued "Follow" from a tokenless player (30.1a)."""
    state = _production_waiting_window(execute=True)
    after = strategic_action.after_standalone_production(state)
    window = after.pending_window
    assert window is not None
    assert window.responded == ["p2", "p3"]
    assert window.current_responder == "p4"
    assert "p3" not in after.secondary_queue
    skips = _skips(after)
    assert [s["player"] for s in skips] == ["p3"]
    assert skips[0]["detail"] == "cannot_pay:no_strategy_token"
