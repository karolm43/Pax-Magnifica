"""Rider settlement order (``R_agenda_phase/notes/9``).

A player who predicted SEVERAL riders successfully resolves them one at a time, in the order
that player chooses, and every other player may resolve an ability between each. The engine
queues the successful predictions after the agenda effect (``AgendaPhaseState.pending_riders``,
``core/agenda_riders.py``) and asks that player with ``agenda_phase.choose_rider`` - the
``POST /agenda/rider`` endpoint in the API. A player with one (or no) successful rider needs no
choice and is settled immediately, exactly as before.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import agenda_phase, rules_hooks, timing
from src.core.game_state import AgendaStep, GameState, WindowType
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling
from tests.test_reactions_agenda import LAW, _play, _resolve_for, _revealed


@pytest.fixture(scope="module")
def registry() -> Iterator[StaticDataRegistry]:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    yield reg


def _confirmed(state: GameState, registry: StaticDataRegistry) -> GameState:
    """The speaker's COUNTED pause (uniform, ``PAUSE_BEFORE_RESOLUTION_ALWAYS``) confirmed."""
    if state.agenda is not None and state.agenda.step is AgendaStep.COUNTED:
        return agenda_phase.confirm_outcome(state, registry, "p2")
    return state


def _three_successes(registry: StaticDataRegistry) -> GameState:
    """p1 played three riders, all predicting the winning outcome ("for")."""
    state = _revealed(registry, [LAW], {"p1": ["imp_rider", "trade_rider", "lead_rider"]})
    state = _play(state, registry, "p1", "imp_rider", outcome="for")
    state = _play(state, registry, "p1", "trade_rider", outcome="for")
    state = _play(
        state, registry, "p1", "lead_rider", outcome="for", tactical=1, fleet=1, strategic=1
    )
    return _confirmed(_resolve_for(state, registry), registry)


@ruling("R_agenda_phase/notes/9")
def test_player_chooses_the_order_of_their_successful_riders(
    registry: StaticDataRegistry,
) -> None:
    state = _three_successes(registry)
    assert state.agenda is not None and state.agenda.step is AgendaStep.RESOLVED
    assert state.agenda.resolved_outcome == "for"
    # The choice is p1's: all three predictions are successful and nothing is rewarded yet.
    assert agenda_phase.rider_chooser(state) == "p1"
    assert [r.card for r in agenda_phase.rider_options(state)] == [
        "imp_rider", "trade_rider", "lead_rider",
    ]
    assert state.players["p1"].victory_points == 0
    assert state.players["p1"].trade_goods == 0
    # The speaker cannot move on while the order is being chosen.
    with pytest.raises(ValueError, match="order of their successful riders"):
        agenda_phase.continue_agenda(state, registry, "p2")

    # One at a time: the second rider resolves first, two are still waiting.
    first = agenda_phase.choose_rider(state, registry, "p1", "trade_rider")
    assert first.players["p1"].trade_goods == 5
    assert first.players["p1"].victory_points == 0
    assert [r.card for r in agenda_phase.rider_options(first)] == ["imp_rider", "lead_rider"]
    # Another player cannot answer p1's choice, and only p1's own successful riders are offered.
    with pytest.raises(ValueError, match="choice"):
        agenda_phase.choose_rider(first, registry, "p3", "imp_rider")
    with pytest.raises(ValueError, match="successful riders"):
        agenda_phase.choose_rider(first, registry, "p1", "war_rider")

    second = agenda_phase.choose_rider(first, registry, "p1", "lead_rider")
    # The last successful rider needs no more choices and resolves by itself.
    assert second.players["p1"].victory_points == 1
    assert agenda_phase.rider_chooser(second) is None
    assert second.agenda is not None and not second.agenda.pending_riders
    assert [r["card"] for r in second.agenda.history[-1]["riders"]] == [
        "trade_rider", "lead_rider", "imp_rider",
    ]
    # Only now the speaker may continue.
    assert agenda_phase.continue_agenda(second, registry, "p2").agenda is not None


@ruling("R_agenda_phase/notes/9")
def test_only_successful_predictions_need_an_order(registry: StaticDataRegistry) -> None:
    """One hit and one miss: there is no order to choose, both notes are still recorded."""
    state = _revealed(registry, [LAW], {"p1": ["imp_rider", "trade_rider"]})
    state = _play(state, registry, "p1", "imp_rider", outcome="for")
    state = _play(state, registry, "p1", "trade_rider", outcome="against")
    done = _confirmed(_resolve_for(state, registry), registry)
    assert agenda_phase.rider_chooser(done) is None
    assert done.agenda is not None and not done.agenda.pending_riders
    assert done.players["p1"].victory_points == 1
    assert done.players["p1"].trade_goods == 0
    notes = done.agenda.history[-1]["riders"]
    assert [(n["card"], n["correct"]) for n in notes] == [
        ("imp_rider", True), ("trade_rider", False),
    ]


@ruling("R_agenda_phase/notes/9")
def test_single_successful_rider_is_settled_without_a_choice(
    registry: StaticDataRegistry,
) -> None:
    state = _revealed(registry, [LAW], {"p1": ["imp_rider"]})
    state = _play(state, registry, "p1", "imp_rider", outcome="for")
    done = _confirmed(_resolve_for(state, registry), registry)
    assert agenda_phase.rider_chooser(done) is None
    assert done.players["p1"].victory_points == 1


@ruling("R_agenda_phase/notes/9")
def test_other_players_react_between_two_riders(registry: StaticDataRegistry) -> None:
    """Each other player may resolve an ability between two riders: an open window goes first."""
    state = _three_successes(registry)
    open_window = timing.open_window(state, WindowType.REACTION, ["p3"])
    with pytest.raises(ValueError, match="react between two riders"):
        agenda_phase.choose_rider(open_window, registry, "p1", "trade_rider")
    # Once the window is gone the chooser goes on with their order.
    assert agenda_phase.choose_rider(
        timing.close_window(open_window), registry, "p1", "trade_rider"
    ).players["p1"].trade_goods == 5
