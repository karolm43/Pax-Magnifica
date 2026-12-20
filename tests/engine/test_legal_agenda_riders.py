"""The bot's agenda-rider candidates wait for the agenda's own decisions (R51, T-0780).

``legal_actions`` must agree with ``agenda_phase.choose_rider``: while an agenda decision (an
outside offer, a hand limit, ...) is open, core refuses the rider order, so no ``AgendaRider``
move is generated. Once the decision is answered and settled the order choice is offered.
"""

from __future__ import annotations

from src.core import agenda_phase, hand_limit, step_settle
from src.core.game_state import AgendaStep, GameState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine.action_base import EngineContext
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.pax_kit import bound_registry
from tests.rulings_general.test_rulings_fix_riders import _resolve_vote
from tests.test_reactions_agenda import _play, _revealed

REGISTRY = StaticDataRegistry()


def _riders_state() -> GameState:
    """p3's two successful riders on a For outcome where p1 draws 2 action cards (over limit)."""
    with bound_registry(REGISTRY):
        state = _revealed(
            REGISTRY, ["unconventional"], {"p3": ["imp_rider", "trade_rider"]}
        )
        state.players["p1"].private.action_cards = ["c1", "c2", "c3", "c4", "c5", "c6"]
        state.decks.action_card_deck = ["d1", "d2", "d3"]
        state = _play(state, REGISTRY, "p3", "imp_rider", outcome="for")
        state = _play(state, REGISTRY, "p3", "trade_rider", outcome="for")
        return _resolve_vote(REGISTRY, state, "for")


def _rider_moves(state: GameState, pid: str) -> list[act.AgendaRider]:
    ctx = EngineContext(registry=REGISTRY, grid=HexGrid(), now=0.0)
    with bound_registry(REGISTRY):
        return [
            move
            for move in legal_actions(observe(state, ctx, pid), ctx)
            if isinstance(move, act.AgendaRider)
        ]


def test_bot_offers_rider_choice_only_after_the_agenda_decision_closes() -> None:
    state = _riders_state()
    assert state.agenda is not None and state.agenda.step is AgendaStep.RESOLVED
    assert agenda_phase.rider_chooser(state) == "p3"
    # Another player is over the hand limit: choose_rider refuses, so no AgendaRider move.
    assert hand_limit.action_card_excess(state, "p1") == 1
    assert _rider_moves(state, "p3") == []
    with bound_registry(REGISTRY):
        discarded = hand_limit.discard_excess(state, "p1", "c1")
        settled = step_settle.settle_step(discarded, REGISTRY, 0.0, "test")
    moves = _rider_moves(settled, "p3")
    assert {move.card for move in moves} == {"imp_rider", "trade_rider"}
    with bound_registry(REGISTRY):
        for move in moves:
            # Every candidate is accepted by core (the gate and the generator agree).
            agenda_phase.choose_rider(settled.clone(), REGISTRY, "p3", move.card)
