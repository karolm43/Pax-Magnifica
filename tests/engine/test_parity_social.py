"""Parity for the social actions of an autonomous seat (T-0011, RULES.md 65.9).

Every new kind in ``engine.actions_social`` is applied twice on the same crafted state: through
the catalog (``apply_and_settle``) and through the HTTP route the person's UI uses
(``tests.engine.driver.BotTable.check``). The states must be identical (RULES.md 65.1).

The scenarios are built by injecting a small, explicit state (like God-Mode) and then letting
the driver compare the two paths - the generator is exercised separately in
``tests/test_bot_seat.py`` and the full-game test.
"""

from __future__ import annotations

import pytest

from src.core import cooperative
from src.core.game_state import BoostOffer, ReactionPause
from src.core.registry import StaticDataRegistry
from src.engine import actions_social as soc
from tests.engine.driver import BotTable
from tests.engine.test_passive_games import FOUR


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _table(registry: StaticDataRegistry) -> BotTable:
    return BotTable(registry, FOUR)


def _autonomous(table: BotTable, *player_ids: str) -> None:
    state = table.state.clone()
    for pid in player_ids:
        state.players[pid].bot_autonomy = True
    table.inject(state)


def _action_phase(table: BotTable, active: str = "p1") -> None:
    from src.core.game_state import Phase

    state = table.state.clone()
    state.phase = Phase.ACTION
    state.active_player_id = active
    table.inject(state)


# --- Transaction table -------------------------------------------------------------------------


def test_table_open_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)

    assert table.check(soc.TableOpen(player_id="p1", partner_id="p2")) == []
    assert [t.opener for t in table.state.transaction_tables] == ["p1"]


def test_table_side_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    assert table.check(soc.TableOpen(player_id="p1", partner_id="p2")) == []

    side = soc.SocialSide(debt_tokens=1)
    assert table.check(soc.TableSide(player_id="p1", partner_id="p2", side=side)) == []
    assert table.state.transaction_tables[0].sides["p1"]["debt_tokens"] == 1


def test_table_side_editing_partner_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    assert table.check(soc.TableOpen(player_id="p1", partner_id="p2")) == []
    side = soc.SocialSide(promised_tg=2, promised_commodities=1)
    assert table.check(
        soc.TableSide(player_id="p1", partner_id="p2", side=side, target_player_id="p2")
    ) == []
    saved = table.state.transaction_tables[0].sides["p2"]
    assert saved["promised_tg"] == 2 and saved["promised_commodities"] == 1


def test_table_ready_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    _autonomous(table, "p2")  # the partner does not decide for itself in core
    assert table.check(soc.TableOpen(player_id="p1", partner_id="p2")) == []
    assert table.check(
        soc.TableSide(
            player_id="p1", partner_id="p2", side=soc.SocialSide(debt_tokens=1)
        )
    ) == []

    stamp = table.state.transaction_tables[0].stamp
    assert table.check(
        soc.TableReady(player_id="p1", partner_id="p2", stamp=stamp)
    ) == []
    assert table.state.transaction_tables[0].ready == ["p1"]


def test_table_close_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    assert table.check(soc.TableOpen(player_id="p1", partner_id="p2")) == []

    assert table.check(soc.TableClose(player_id="p1", partner_id="p2")) == []
    assert table.state.transaction_tables == []


# --- Debt tokens --------------------------------------------------------------------------------


def test_debt_give_and_return_match_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    assert table.check(soc.DebtGive(player_id="p1", holder_id="p2", count=2)) == []
    assert table.state.debt_tokens["p2"]["p1"] == {"tg": 2}

    assert table.check(soc.DebtReturn(player_id="p2", issuer_id="p1", count=1)) == []
    assert table.state.debt_tokens["p2"]["p1"] == {"tg": 1}


# --- Boosts -----------------------------------------------------------------------------------


def test_boost_request_and_withdraw_match_http(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    row = {
        "id": "bo1", "owner": "p2", "source": "leaders:x", "name": "X", "text": "",
        "kind": "leader", "mode": "ask", "price": None, "free": False,
        "payable": False, "pending": None,
    }
    monkeypatch.setattr(cooperative, "_find", lambda *args, **kwargs: row)
    table = _table(registry)
    _autonomous(table, "p2")  # an autonomous owner is asked instead of the engine accepting

    assert table.check(soc.BoostRequest(player_id="p1", boost_id="bo1")) == []
    offers = [offer for offer, _deal in cooperative.deals(table.state)]
    assert len(offers) == 1
    assert offers[0].player_id == "p2"

    assert table.check(soc.BoostWithdraw(player_id="p1", offer_id=offers[0].id)) == []
    assert cooperative.deals(table.state) == []


def test_boost_request_keeps_boost_matches_http(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-0577: a boost request commits under the keep label ``boost:request:<...>`` so a
    pending BoostOffer survives on both paths (the engine used to prune it under ``bot:...``)."""
    row = {
        "id": "bo1", "owner": "p2", "source": "leaders:x", "name": "X", "text": "",
        "kind": "leader", "mode": "ask", "price": None, "free": False,
        "payable": False, "pending": None,
    }
    monkeypatch.setattr(cooperative, "_find", lambda *args, **kwargs: row)
    table = _table(registry)
    _autonomous(table, "p2")
    state = table.state.clone()
    state.boosts = [
        BoostOffer(
            id="bo1", owner="p2", covers="leaders:x", beneficiaries=["p1"],
            hook_seq=1, event="turn", moment="end", ctx={}, label="X",
        )
    ]
    table.inject(state)

    assert table.check(soc.BoostRequest(player_id="p1", boost_id="bo1")) == []
    assert [b.id for b in table.state.boosts] == ["bo1"]


# --- Reaction pause and epilogue ---------------------------------------------------------------


def test_reaction_pause_pass_keeps_boost_matches_http(registry: StaticDataRegistry) -> None:
    """T-0577: passing a pause commits under the keep label ``reaction-pause:pass:<player>``
    so a pending BoostOffer survives on both paths."""
    table = _table(registry)
    state = table.state.clone()
    state.boosts = [
        BoostOffer(
            id="bo1", owner="p2", covers="leaders:x", beneficiaries=["p1"],
            hook_seq=1, event="turn", moment="end", ctx={}, label="X",
        )
    ]
    state.reaction_pause = ReactionPause(
        key="test", event="agenda.revealed", moment="after", label="Agenda revealed",
        opened_at=table.clock[0], eligible=["p1", "p2"],
    )
    table.inject(state)

    assert table.check(soc.ReactionPausePass(player_id="p1")) == []
    assert [b.id for b in table.state.boosts] == ["bo1"]


def test_reaction_pause_pass_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    state = table.state.clone()
    state.reaction_pause = ReactionPause(
        key="test", event="agenda.revealed", moment="after", label="Agenda revealed",
        opened_at=table.clock[0], eligible=["p1", "p2"],
    )
    table.inject(state)

    # The crafted pause is not a real open window, so the post-step settlement drops it; the
    # contract here is only that both paths produce the same state.
    assert table.check(soc.ReactionPausePass(player_id="p1")) == []


def test_epilogue_vote_matches_http(registry: StaticDataRegistry) -> None:
    table = _table(registry)
    _autonomous(table, "p1")  # the engine must not have voted for the seat already
    state = table.state.clone()
    state.winner_id = "p2"
    table.inject(state)

    assert table.check(soc.EpilogueVote(player_id="p1", choice="honorable")) == []
    assert table.state.epilogue is not None
    assert table.state.epilogue.votes["p1"] == "honorable"
