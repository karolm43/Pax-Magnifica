"""Umowy kroku 3 Trade przy stole transakcji: wskazanie za cenę, wash, dług — RULES.md 47.4."""

from __future__ import annotations

import json

import pytest

from src.core import (
    action_budget,
    action_cards,
    elimination,
    save_migrations,
    skip_flow,
    strategic_action,
    transaction_table,
)
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.transaction import TransactionSide
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.build_edges()
    return grid


def _state() -> GameState:
    """p1 (Trade, aktywny) sąsiaduje z p2 (wspólny system); p3 jest daleko."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", strategy_cards=[5], commodity_value=4
            ),
            "p2": PlayerState(player_id="p2", color="green", commodity_value=3),
            "p3": PlayerState(player_id="p3", color="blue", commodity_value=2),
        },
        systems={
            "000": SystemState(
                position="000", system_id="18",
                space_units={"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
            ),
        },
    )


def _agree(
    state: GameState, holder_side: TransactionSide, player: str, player_side: TransactionSide
) -> GameState:
    grid = _grid()
    state = transaction_table.open_table(state, player, "p1")
    state = transaction_table.set_side(state, grid, "p1", player, holder_side)
    state = transaction_table.set_side(state, grid, player, "p1", player_side)
    state = transaction_table.set_ready(state, grid, "p1", player, True)
    return transaction_table.set_ready(state, grid, player, "p1", True)


def _play(registry: StaticDataRegistry) -> GameState:
    return strategic_action.play_strategy_card(_state(), registry, "p1", 5)


@ruling("R_deals/notes/2.3")
def test_wash_minus_jeden_po_uzupelnieniu(registry: StaticDataRegistry) -> None:
    """Umowa: p2 wskazany za wash −1; po uzupełnieniu stół sam się otwiera, obaj Ready."""
    state = _agree(
        _play(registry), TransactionSide(trade_secondary=True), "p2", TransactionSide(wash=1)
    )
    assert transaction_table.deal_players(state) == ["p2"]
    assert state.transaction_tables == []  # umowa zawarta, nic jeszcze nie przeszło
    # p1 nie zaznacza p2 - umowa i tak go wskazuje.
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"players": []}, grid=_grid()
    )
    assert state.players["p2"].commodities == 3  # darmowe secondary rozstrzygnięte
    table = transaction_table.find_table(state, "p1", "p2")
    assert table is not None and table.prefilled
    # p2 oddaje 3 commodities, p1 oddaje 3 − 1 = 2 TG (ma 3 z primary).
    assert transaction_table.side_of(table, "p2").commodities == 3
    assert transaction_table.side_of(table, "p1").trade_goods == 2
    grid = _grid()
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    state = transaction_table.set_ready(state, grid, "p2", "p1", True)
    # p1: 3 − 2 + 3 (commodities -> TG) = 4; p2: 2 TG, 0 commodities.
    assert state.players["p1"].trade_goods == 4
    assert (state.players["p2"].trade_goods, state.players["p2"].commodities) == (2, 0)


def test_nie_sasiad_placi_dlugiem(registry: StaticDataRegistry) -> None:
    """Nie-sąsiad: wash niemożliwy, cena = żetony długu (przechodzą od razu)."""
    state = _play(registry)
    grid = _grid()
    state = transaction_table.open_table(state, "p1", "p3")
    state = transaction_table.set_side(
        state, grid, "p1", "p3", TransactionSide(trade_secondary=True)
    )
    with pytest.raises(ValueError, match="debt tokens"):
        transaction_table.set_side(state, grid, "p3", "p1", TransactionSide(wash=0))
    state = _agree(
        state, TransactionSide(trade_secondary=True), "p3", TransactionSide(debt_tokens=2)
    )
    assert state.debt_tokens == {"p1": {"p3": {"tg": 2}}}
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"players": []}, grid=grid
    )
    # p3 wskazany umową (darmowe secondary w swojej kolejce, po decyzji p2).
    assert state.pending_window is not None
    assert state.pending_window.context["free"] == "p3"
    assert state.trade_deals == {}  # nic do wymiany po uzupełnieniu


def test_wash_na_dowolnej_stronie_stolu(registry: StaticDataRegistry) -> None:
    """RULES.md 47.4: wash check only needs the Trade holder to be one of the two parties."""
    state = _play(registry)
    grid = _grid()
    state = transaction_table.open_table(state, "p1", "p2")
    # The chosen player can put wash on their own side...
    state = transaction_table.set_side(
        state, grid, "p2", "p1", TransactionSide(wash=1)
    )
    # ...and the holder can put both the free secondary and a wash on their own side too.
    state = transaction_table.set_side(
        state, grid, "p1", "p2", TransactionSide(trade_secondary=True, wash=1)
    )
    state = transaction_table.set_side(
        state, grid, "p2", "p1", TransactionSide(), "p2"
    )
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    state = transaction_table.set_ready(state, grid, "p2", "p1", True)
    assert transaction_table.deal_players(state) == ["p2"]
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"players": []}, grid=grid
    )
    table = transaction_table.find_table(state, "p1", "p2")
    assert table is not None and table.prefilled
    # p2 puts all 3 commodities; p1 3 - 1 = 2 trade goods (the wash from the holder's side).
    assert transaction_table.side_of(table, "p2").commodities == 3
    assert transaction_table.side_of(table, "p1").trade_goods == 2


def test_deal_ready_does_not_demand_future_trade_goods_or_commodities(
    registry: StaticDataRegistry,
) -> None:
    """RULES.md 47.4: trade goods/commodities may arrive only after replenishing."""
    state = _play(registry)
    grid = _grid()
    state.players["p2"].commodities = 0  # will be replenished only after the deal
    state = transaction_table.open_table(state, "p2", "p1")
    state = transaction_table.set_side(
        state, grid, "p1", "p2", TransactionSide(trade_secondary=True)
    )
    state = transaction_table.set_side(
        state, grid, "p2", "p1", TransactionSide(commodities=2, trade_goods=1)
    )
    state = transaction_table.set_ready(state, grid, "p2", "p1", True)
    done = transaction_table.set_ready(state, grid, "p1", "p2", True)
    assert done.transaction_tables == []
    assert transaction_table.deal_players(done) == ["p2"]
    assert done.trade_deals["p2"].player_side["commodities"] == 2
    assert done.trade_deals["p2"].player_side["trade_goods"] == 1


def test_deal_other_component_invalid_blocks_debts_and_free_secondary(
    registry: StaticDataRegistry,
) -> None:
    """RULES.md 47.4: every other component is validated before debts/free secondary."""
    state = _play(registry)
    state.players["p2"].private.promissory_notes = ["blue_ps"]
    grid = _grid()
    state = transaction_table.open_table(state, "p2", "p1")
    state = transaction_table.set_side(
        state,
        grid,
        "p1",
        "p2",
        TransactionSide(trade_secondary=True, debt_tokens=1),
    )
    state = transaction_table.set_side(
        state, grid, "p2", "p1", TransactionSide(promissory_note="blue_ps")
    )
    state = transaction_table.set_ready(state, grid, "p2", "p1", True)
    state = state.clone()
    state.players["p2"].private.promissory_notes = []  # p2 no longer holds the note
    after = transaction_table.set_ready(state, grid, "p1", "p2", True)
    assert after.transaction_tables[0].ready == ["p1"]  # p2's Ready cleared, no error
    assert transaction_table.deal_players(after) == []
    assert after.trade_deals == {}
    assert after.debt_tokens == {}


def test_umowa_tylko_dla_posiadacza_w_kroku_3(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = transaction_table.open_table(_state(), "p1", "p2")
    with pytest.raises(ValueError, match="Trade holder"):
        transaction_table.set_side(state, grid, "p1", "p2", TransactionSide(trade_secondary=True))
    played = transaction_table.open_table(_play(registry), "p1", "p2")
    with pytest.raises(ValueError, match="Trade holder"):
        transaction_table.set_side(played, grid, "p2", "p1", TransactionSide(trade_secondary=True))


@pytest.mark.parametrize(
    "flag",
    [
        TransactionSide(trade_secondary=True),
        TransactionSide(wash=1),
    ],
)
def test_trade_only_flag_clears_when_step_ends_and_table_still_trades(
    registry: StaticDataRegistry, flag: TransactionSide
) -> None:
    """RULES.md 47.1c: a standing Trade flag never locks the table after the step closes."""
    state = _play(registry)
    grid = _grid()
    state.players["p2"].trade_goods = 1
    state = transaction_table.open_table(state, "p1", "p2")
    state = transaction_table.set_side(state, grid, "p1", "p2", flag)
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    table = transaction_table.find_table(state, "p1", "p2")
    assert table is not None and table.ready == ["p1"]
    stamp = table.stamp
    state = strategic_action.submit_primary_step(
        state, registry, "p1", {"players": []}, grid=grid
    )
    table = transaction_table.find_table(state, "p1", "p2")
    assert table is not None
    cleared = transaction_table.side_of(table, "p1")
    assert cleared.trade_secondary is False and cleared.wash is None
    assert table.ready == []
    assert table.stamp == stamp + 1
    assert transaction_table.deal_players(state) == []
    # Both players can edit (partial field request) and complete an ordinary trade.
    state = transaction_table.set_side(
        state,
        grid,
        "p1",
        "p2",
        TransactionSide(trade_goods=2),
        fields=frozenset({"trade_goods"}),
    )
    state = transaction_table.set_side(
        state,
        grid,
        "p2",
        "p1",
        TransactionSide(trade_goods=1),
        fields=frozenset({"trade_goods"}),
    )
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    state = transaction_table.set_ready(state, grid, "p2", "p1", True)
    assert state.transaction_tables == []
    assert (state.players["p1"].trade_goods, state.players["p2"].trade_goods) == (2, 2)


@pytest.mark.parametrize("flag", ["trade_secondary", "wash"])
def test_old_save_with_leftover_trade_flag_recovers(flag: str) -> None:
    """T-0864: an old save's leftover flag does not lock edits and never executes."""
    state = _state()
    state.players["p1"].trade_goods = 2
    state.players["p2"].trade_goods = 1
    grid = _grid()
    state = transaction_table.open_table(state, "p1", "p2")
    state = transaction_table.set_side(state, grid, "p1", "p2", TransactionSide(trade_goods=2))
    state = transaction_table.set_side(state, grid, "p2", "p1", TransactionSide(trade_goods=1))
    table = transaction_table.find_table(state, "p1", "p2")
    assert table is not None
    extra = {"trade_secondary": True} if flag == "trade_secondary" else {"wash": 1}
    table.sides["p1"] = {**table.sides["p1"], **extra}
    raw = json.loads(state.model_dump_json())
    raw.pop("table_stamp_seq", None)  # save written before the monotonic stamp sequence
    loaded = save_migrations.load_state(json.dumps(raw), save_migrations.CURRENT_SAVE_VERSION)
    # Editing another field does not send/validate the leftover flag: the table is not locked.
    loaded = transaction_table.set_side(
        loaded,
        grid,
        "p1",
        "p2",
        TransactionSide(trade_goods=2),
        fields=frozenset({"trade_goods"}),
    )
    loaded = transaction_table.set_side(
        loaded,
        grid,
        "p2",
        "p1",
        TransactionSide(trade_goods=1),
        fields=frozenset({"trade_goods"}),
    )
    loaded = transaction_table.set_ready(loaded, grid, "p1", "p2", True)
    loaded = transaction_table.set_ready(loaded, grid, "p2", "p1", True)
    assert loaded.transaction_tables == []
    assert transaction_table.deal_players(loaded) == []
    assert loaded.trade_deals == {}
    assert (loaded.players["p1"].trade_goods, loaded.players["p2"].trade_goods) == (1, 2)


def _trade_step_table_with_flag(
    registry: StaticDataRegistry, flag: TransactionSide
) -> tuple[GameState, int]:
    state = _play(registry)
    grid = _grid()
    state = transaction_table.open_table(state, "p1", "p2")
    state = transaction_table.set_side(state, grid, "p1", "p2", flag)
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    table = transaction_table.find_table(state, "p1", "p2")
    assert table is not None and table.ready == ["p1"]
    return state, table.stamp


@pytest.mark.parametrize(
    "flag",
    [
        TransactionSide(trade_secondary=True),
        TransactionSide(wash=1),
    ],
)
@pytest.mark.parametrize("way", ["elimination", "skip", "coup"])
def test_trade_flag_and_ready_clear_on_every_real_step_end(
    registry: StaticDataRegistry, way: str, flag: TransactionSide
) -> None:
    """RULES.md 47.1c: every real Trade-step closure clears the flag, Ready and advances stamp."""
    state, stamp = _trade_step_table_with_flag(registry, flag)
    if way == "elimination":
        elimination.eliminate(state, registry, "p1")
        # Real outcome: eliminate() leaves the open table entry in the list (its holder is
        # gone from players), with the flag/Ready cleared and the stamp advanced.
        after = state
        table = transaction_table.find_table(after, "p1", "p2")
        assert table is not None
        cleared = transaction_table.side_of(table, "p1")
        assert cleared.trade_secondary is False and cleared.wash is None
        assert table.ready == []
        assert table.stamp > stamp
    elif way == "skip":
        after = skip_flow.skip_player(state)
        # Real outcome: skip_player resets the turn, which clears every open table; the
        # monotonic sequence still records the clear (the table is gone, no object to inspect).
        assert after.transaction_tables == []
    else:
        # Coup needs the declared-action draft clean; the Trade on_begin marker is internal.
        assert state.pending_strategy is not None
        state.pending_strategy.draft.clear()
        state.players["p2"].private.action_cards = ["coup"]
        after, _implemented = action_cards.play_action_card(
            state, registry, "p2", "coup", actor_id="p2"
        )
        table = transaction_table.find_table(after, "p1", "p2")
        if table is None:
            # If the turn already handed over, reset_turn cleared the open table.
            assert after.transaction_tables == []
        else:
            # Real outcome here: Coup holds the end-of-turn window, so the table entry
            # survives with the flag/Ready cleared and the stamp advanced.
            cleared = transaction_table.side_of(table, "p1")
            assert cleared.trade_secondary is False and cleared.wash is None
            assert table.ready == []
            assert table.stamp > stamp
    assert after.table_stamp_seq > stamp


def test_reset_turn_preserves_stamp_sequence_for_a_reopened_table() -> None:
    """T-0864: reset_turn clears tables but keeps the stamp sequence ahead (old-save shape)."""
    state = transaction_table.open_table(_state(), "p1", "p2")
    raw = json.loads(state.model_dump_json())
    raw.pop("table_stamp_seq", None)  # a save written before the monotonic sequence existed
    loaded = save_migrations.load_state(json.dumps(raw), save_migrations.CURRENT_SAVE_VERSION)
    assert loaded.table_stamp_seq == -1 and loaded.transaction_tables[0].stamp == 0
    old_stamp = loaded.transaction_tables[0].stamp
    action_budget.reset_turn(loaded, "p2")
    assert loaded.transaction_tables == []
    reopened = transaction_table.open_table(loaded, "p1", "p2")
    table = transaction_table.find_table(reopened, "p1", "p2")
    assert table is not None and table.stamp > old_stamp
    with pytest.raises(ValueError, match="The table changed"):
        transaction_table.set_ready(reopened, _grid(), "p1", "p2", True, old_stamp)
