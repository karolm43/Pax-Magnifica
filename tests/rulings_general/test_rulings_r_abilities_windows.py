"""R_abilities: "cannot" arbitration, window interleaving / reopening, re-trigger guard, "a player".

Engine: ``rules_hooks.register_cannot`` / ``cannot_verdict`` (rules-reference/6, 6.1),
``triggers`` REACTION window (notes/7, 8.2, 8.4), card target pools (notes/5). RULES.md 54.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Mapping
from typing import Any

import pytest

from src.core import card_hold, rules_hooks, triggers
from src.core.components import ComponentCategory
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, Phase
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind
from tests.rulings import ruling
from tests.test_triggers import LAW
from tests.test_triggers import _state as trig_state

_POINT = "test.cannot"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    yield


def _claim(*, persistent: bool, enabling: bool, applies: bool = True) -> None:
    rules_hooks.register_cannot(_POINT, LAW, persistent=persistent, enabling=enabling)(
        lambda _s, _p, _c: applies
    )


# ===================================================================== "cannot" (6, 6.1)


@ruling("R_abilities/rules-reference/6")
def test_cannot_is_absolute_over_a_permit() -> None:
    state = trig_state()
    with rules_hooks.temporary_hooks():
        rules_hooks.register(_POINT, LAW, HookKind.PERMIT)(lambda *_a: True)
        assert rules_hooks.cannot_verdict(_POINT, state) is None  # no "cannot": rules decide
        assert rules_hooks.cannot_allows(_POINT, state, default=True)
        _claim(persistent=False, enabling=False)
        # A PERMIT ("you may") cannot override a "cannot", whoever owns it.
        assert rules_hooks.permits(_POINT, state, "p1")
        assert rules_hooks.cannot_allows(_POINT, state, default=True) is False
        # "Cannot" claims are not ordinary FORBID values.
        assert rules_hooks.forbidden(_POINT, state, "p1") == frozenset()


@ruling("R_abilities/rules-reference/6")
def test_a_claim_that_does_not_apply_is_no_verdict() -> None:
    state = trig_state()
    with rules_hooks.temporary_hooks():
        _claim(persistent=True, enabling=False, applies=False)
        assert rules_hooks.cannot_verdict(_POINT, state) is None


@pytest.mark.parametrize(
    ("first", "second", "allowed"),
    [
        # persistent over one-time, whatever the role
        ((True, True), (False, False), True),
        ((True, False), (False, True), False),
        # same persistence: enabling over cancel
        ((True, True), (True, False), True),
        ((False, True), (False, False), True),
    ],
)
@ruling("R_abilities/rules-reference/6.1")
def test_cannot_precedence(
    first: tuple[bool, bool], second: tuple[bool, bool], allowed: bool
) -> None:
    for order in ((first, second), (second, first)):  # registration order does not matter
        state = trig_state()
        with rules_hooks.temporary_hooks():
            for persistent, enabling in order:
                _claim(persistent=persistent, enabling=enabling)
            assert rules_hooks.cannot_verdict(_POINT, state) is allowed


@ruling("R_abilities/rules-reference/6")
def test_black_market_dealings_cannot_be_canceled() -> None:
    """"This card cannot be canceled": no hold window opens - no Sabotage, Watcher or Instinct
    Training gets a chance (the central arbiter, not a local check)."""
    state = trig_state()
    state.decks.action_card_deck = ["sabo1"]
    for pid in ("p2", "p3"):
        state.players[pid].private.action_cards = ["sabo2"]
    assert card_hold.cannot_be_canceled(state, "p1", "blackmarketdealing")
    assert card_hold.eligible_players(state, "p1", "blackmarketdealing") == []
    assert not card_hold.cannot_be_canceled(state, "p1", "plag1")
    assert card_hold.eligible_players(state, "p1", "plag1") == ["p2", "p3"]


# ================================================================= REACTION window (8.x, 7)


def _first(state: GameState, pid: str) -> str:
    return next(o.id for o in state.pending_offers if o.player_id == pid)


def _responder(state: GameState) -> str | None:
    return state.pending_window.current_responder if state.pending_window else None


def _recorder(log: list[str], label: str) -> Callable[[GameState, str, Mapping[str, Any]], None]:
    def record(_s: GameState, pid: str, _c: Mapping[str, Any]) -> None:
        log.append(f"{pid}{label}")
    return record


def _own(pid: str) -> Callable[[GameState, str, Mapping[str, Any]], bool]:
    def condition(_s: GameState, owner: str, _c: Mapping[str, Any]) -> bool:
        return owner == pid
    return condition


@ruling("R_abilities/notes/8.2")
def test_alice_bob_cheng_interleaving() -> None:
    """Alice (active) wants 4 abilities, Bob 1, Cheng 2: Alice #1; Bob #1; Cheng #1; Alice #2;
    Cheng #2; Alice #3; Alice #4."""
    state = trig_state(phase=Phase.ACTION, active_player_id="p1")
    for pid, card in {"p1": 1, "p2": 2, "p3": 3}.items():
        state.players[pid].strategy_cards = [card]
    log: list[str] = []
    wants = {"p1": "1234", "p2": "1", "p3": "12"}
    with rules_hooks.temporary_hooks():
        for pid, labels in wants.items():
            for label in labels:
                rules_hooks.on_event(
                    GameEvent.TURN, Moment.START, LAW, optional=True, label=label,
                    covers=f"test:{pid}{label}", condition=_own(pid),
                )(_recorder(log, label))
        triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1")
        while state.pending_window is not None:
            responder = _responder(state)
            assert responder is not None
            state = triggers.accept_offer(state, responder, _first(state, responder))
    assert log == ["p11", "p21", "p31", "p12", "p32", "p13", "p14"]


@ruling("R_abilities/notes/8.4", "R_abilities/notes/8.3")
def test_a_player_who_declined_may_resolve_after_another_player_resolves() -> None:
    state = trig_state(phase=Phase.ACTION, active_player_id="p1")
    for pid, card in {"p1": 1, "p2": 2, "p3": 3}.items():
        state.players[pid].strategy_cards = [card]
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.START, LAW, optional=True, covers="test:x"
        )(_recorder(log, "x"))
        triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1")
        state = triggers.decline_offer(state, "p1", _first(state, "p1"))
        state = triggers.decline_offer(state, "p2", _first(state, "p2"))
        assert _responder(state) == "p3"
        state = triggers.accept_offer(state, "p3", _first(state, "p3"))
        # p3 resolved after p1 and p2 declined: both may resolve after all, in order from p3.
        assert _responder(state) == "p1"
        assert sorted(o.player_id for o in state.pending_offers) == ["p1", "p2"]
        state = triggers.accept_offer(state, "p1", _first(state, "p1"))
        state = triggers.decline_offer(state, "p2", _first(state, "p2"))
        # Nobody resolved after p2's second decline: the window closes (8.3).
    assert state.pending_window is None and not state.pending_offers
    assert not state.declined_offers
    assert log == ["p3x", "p1x"]


@ruling("R_abilities/notes/8.4")
def test_own_resolution_does_not_reopen_own_decline() -> None:
    state = trig_state(phase=Phase.ACTION, active_player_id="p1")
    for pid, card in {"p1": 1, "p2": 2, "p3": 3}.items():
        state.players[pid].strategy_cards = [card]
    with rules_hooks.temporary_hooks():
        for label in ("A", "B"):
            rules_hooks.on_event(
                GameEvent.TURN, Moment.START, LAW, optional=True, label=label,
                covers=f"test:{label}", condition=_own("p1"),
            )(lambda *_a: None)
        triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1")
        state = triggers.decline_offer(state, "p1", _first(state, "p1"))
        state = triggers.accept_offer(state, "p1", _first(state, "p1"))
    assert state.pending_window is None and not state.pending_offers


@ruling("R_abilities/notes/7")
def test_an_ability_is_not_triggered_again_inside_the_window_it_creates() -> None:
    state = trig_state()
    runs: list[str] = []

    def again(work: GameState, pid: str, _c: Mapping[str, Any]) -> None:
        runs.append(pid)
        triggers.fire(work, GameEvent.TURN, Moment.START)  # the same timing event again

    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.START, LAW, covers="test:again", condition=_own("p1")
        )(again)
        triggers.fire(state, GameEvent.TURN, Moment.START)  # no "recursion too deep" error
    assert runs == ["p1"]  # skipped inside the window it created


@ruling("R_abilities/notes/7")
def test_an_optional_ability_does_not_offer_itself_inside_its_own_window() -> None:
    state = trig_state()
    with rules_hooks.temporary_hooks():
        def nested(work: GameState, _pid: str, _c: Mapping[str, Any]) -> None:
            triggers.fire(work, GameEvent.TURN, Moment.END, open_window=False)

        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, covers="test:nested",
            condition=_own("p1"),
        )(nested)
        triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1")
        state = triggers.accept_offer(state, "p1", _first(state, "p1"))
    assert not state.pending_offers  # the nested event offered nothing to the same ability


# ========================================================================= "a player" (5)


_ANOTHER = re.compile(r"\b(another|other) player", re.I)
_A_PLAYER = re.compile(r"\b(a|any|1) player\b", re.I)


@ruling("R_abilities/notes/5")
def test_a_player_includes_the_resolver_and_another_player_excludes_them(
    registry: StaticDataRegistry,
) -> None:
    """Audit of every card form with a player choice: wording "another player" never offers the
    resolving player; plain "a player" / "1 player" (with no "another") always does."""
    state = trig_state()
    players = set(state.players)
    checked = 0
    for key in rules_hooks.all_input_keys():
        kind, _, card_id = key.partition(":")
        fn = rules_hooks.inputs_for(key)
        try:
            component = registry.catalog.get(ComponentCategory(kind), card_id)
        except ValueError:
            continue  # not a catalog component
        try:
            fields = fn(state.clone(), registry, "p1") if fn is not None else []
        except (ValueError, KeyError, AttributeError, TypeError, IndexError):
            continue  # the form needs a richer state than the generic one
        text = " ".join(component.texts.values()) if component is not None else ""
        if not text:
            continue
        for field in fields:
            values = [o.get("value") for o in field.get("options") or []]
            if not values or not all(isinstance(v, str) and v in players for v in values):
                continue
            checked += 1
            if _ANOTHER.search(text) and not _A_PLAYER.search(_ANOTHER.sub("", text)):
                assert "p1" not in values, (key, field["key"])
            elif _A_PLAYER.search(text) and not _ANOTHER.search(text):
                assert "p1" in values, (key, field["key"])
    assert checked >= 5  # the audit really looked at player choices
