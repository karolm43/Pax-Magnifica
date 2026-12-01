"""Bot scoring actions (audit B2): ``status_score`` and ``objective_claim`` match HTTP.

Without them a bot seat could never earn VP from objectives. The generator offers them, the
referee (``apply_action``) and the HTTP route produce the same state, and every actor-bearing
POST route is either mapped to a catalog action or listed as exempt (route coverage gate).
"""

from __future__ import annotations

import pytest

from src.core import objective_events
from src.core.game_state import Phase, StatusStep
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.engine.driver import BotTable
from tests.engine.test_passive_games import FOUR


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _in_scoring(state: object) -> bool:
    status = getattr(state, "status", None)
    return (
        getattr(state, "phase", None) is Phase.STATUS
        and status is not None
        and status.step is StatusStep.SCORE_OBJECTIVES
    )


def test_status_score_is_offered_first_and_matches_http(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, FOUR)
    table.run(until_round=9, stop=_in_scoring)
    state = table.state.clone()
    pid = state.active_player_id
    assert pid is not None
    state.objectives.revealed = ["trade_routes"]  # Spend 5 trade goods
    state.players[pid].trade_goods = 5
    table.inject(state)
    ctx = table.ctx()

    candidates = legal_actions(observe(table.state, ctx, pid), ctx)

    first = candidates[0]
    assert isinstance(first, act.StatusScore)
    assert (first.objective_kind, first.objective_id) == ("public", "trade_routes")
    assert candidates[-1].kind == "status_finish_scoring"
    before = table.state.players[pid].victory_points
    assert table.check(first) == []
    after = table.state
    assert after.players[pid].victory_points == before + 1
    # One public objective per phase: it is not offered again.
    again = legal_actions(observe(after, ctx, pid), ctx)
    assert [a.kind for a in again] == ["status_finish_scoring"]


def test_objective_claim_is_offered_off_turn_and_matches_http(
    registry: StaticDataRegistry,
) -> None:
    table = BotTable(registry, FOUR)
    table.run(until_round=9, stop=lambda s: s.phase is Phase.ACTION)
    state = table.state.clone()
    other = next(p for p in state.seating_order if p != state.active_player_id)
    state.players[other].private.secret_objectives = ["btv"]
    assert objective_events.offer_secret_if_held(state, other, "btv")
    table.inject(state)
    ctx = table.ctx()

    candidates = legal_actions(observe(table.state, ctx, other), ctx)

    first = candidates[0]
    assert isinstance(first, act.ObjectiveClaim)
    assert first.objective_id == "btv"
    before = table.state.players[other].victory_points
    assert table.check(first) == []
    assert table.state.players[other].victory_points == before + 1
    after = legal_actions(observe(table.state, ctx, other), ctx)
    assert not any(a.kind == "objective_claim" for a in after)
