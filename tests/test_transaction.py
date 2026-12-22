"""Testy transakcji między graczami i żetonów długu — RULES.md 47.

Reguła (tirules2.com → ``docs/rules_tirules/R_transactions.md``): aktywny gracz robi do jednej
transakcji z każdym sąsiadem w turze; oddaje TG/commodities (+1 notka), dostaje TG/commodities/
fragmenty (+1 notka); commodity staje się u odbiorcy trade goodem.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    action_budget,
    active_effects,
    deals,
    debt,
    game_setup,
    rules_hooks,
    save_migrations,
    transaction,
    transaction_table,
    turn_flow,
)
from src.core.game_events import Duration
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TransactionTable,
    TurnEndWindow,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.transaction import TransactionSide


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18")
    for pos in ("101", "102"):
        grid.place_system(pos, "20")
    grid.build_edges()
    return grid


def _state() -> GameState:
    """p1 (aktywny) sąsiaduje z p2 (ten sam system); p3 jest daleko (brak obecności)."""
    # ``commodity_value`` is the maximum (R_commodities/rules-reference/2): the post-step settle
    # returns any excess, so a hand-built state holds commodities AT or BELOW its value (T-0273).
    p1 = PlayerState(
        player_id="p1", color="red", trade_goods=3, commodities=2, commodity_value=2
    )
    p1.private.promissory_notes = ["red_ceasefire"]
    p2 = PlayerState(
        player_id="p2", color="blue", trade_goods=1, commodities=2, commodity_value=2
    )
    p2.relic_fragments = ["crf1"]
    p2.private.promissory_notes = ["blue_sftt", "blue_ps"]
    p3 = PlayerState(player_id="p3", color="green")
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={"p1": p1, "p2": p2, "p3": p3},
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                space_units={"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
            ),
        },
    )


def test_transaction_moves_goods_and_converts_commodities() -> None:
    state = _state()
    new = transaction.resolve_transaction(
        state,
        _grid(),
        "p2",
        give=TransactionSide(trade_goods=2, commodities=1, promissory_note="red_ceasefire"),
        receive=TransactionSide(
            commodities=2, promissory_note="blue_ps", relic_fragments=("crf1",)
        ),
    )
    p1, p2 = new.players["p1"], new.players["p2"]
    # p1: 3-2 TG + 2 przyjęte commodities (-> TG); commodities 2-1.
    assert (p1.trade_goods, p1.commodities) == (3, 1)
    # p2: 1 + 2 + 1 = 4 TG (commodity od p1 -> TG); oddał 2 commodities.
    assert (p2.trade_goods, p2.commodities) == (4, 0)
    assert p1.private.promissory_notes == ["blue_ps"]
    assert p2.private.promissory_notes == ["blue_sftt", "red_ceasefire"]
    assert p1.relic_fragments == ["crf1"] and p2.relic_fragments == []
    assert p1.transacted_with == ["p2"]
    # Czysta funkcja: wejście bez zmian.
    assert state.players["p1"].trade_goods == 3


def test_one_transaction_per_neighbor_per_turn() -> None:
    first = transaction.resolve_transaction(
        _state(), _grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    with pytest.raises(ValueError, match="already made a transaction"):
        transaction.resolve_transaction(
            first, _grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
        )


def test_non_neighbor_rejected() -> None:
    with pytest.raises(ValueError, match="neighbor"):
        transaction.resolve_transaction(
            _state(), _grid(), "p3", TransactionSide(trade_goods=1), TransactionSide()
        )


def test_cannot_give_more_than_owned() -> None:
    with pytest.raises(ValueError, match="trade goods"):
        transaction.resolve_transaction(
            _state(), _grid(), "p2", TransactionSide(trade_goods=9), TransactionSide()
        )
    with pytest.raises(ValueError, match="relic fragment"):
        transaction.resolve_transaction(
            _state(), _grid(), "p2", TransactionSide(), TransactionSide(relic_fragments=("x",))
        )
    with pytest.raises(ValueError, match="promissory note"):
        transaction.resolve_transaction(
            _state(),
            _grid(),
            "p2",
            TransactionSide(promissory_note="blue_ps"),
            TransactionSide(),
        )


def test_empty_and_wrong_phase_and_wrong_player_rejected() -> None:
    with pytest.raises(ValueError, match="empty"):
        transaction.resolve_transaction(
            _state(), _grid(), "p2", TransactionSide(), TransactionSide()
        )
    state = _state()
    state.phase = Phase.STRATEGY
    with pytest.raises(ValueError, match="action phase"):
        transaction.resolve_transaction(
            state, _grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
        )
    with pytest.raises(ValueError, match="not p2's turn"):
        transaction.resolve_transaction(
            _state(), _grid(), "p1", TransactionSide(trade_goods=1), TransactionSide(), "p2"
        )


def test_allowed_during_open_timing_window_and_after_pass() -> None:
    """Transakcję wolno rozstrzygnąć w dowolnym momencie tury (także w trakcie walki)."""
    state = _state()
    state.players["p1"].passed = True
    new = transaction.resolve_transaction(
        state, _grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    assert new.players["p2"].trade_goods == 2


def test_new_turn_resets_transacted_with() -> None:
    state = transaction.resolve_transaction(
        _state(), _grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    state.players["p1"].took_action_this_turn = True
    state.players["p1"].strategy_cards = [1]
    state.players["p2"].strategy_cards = [2]
    state.players["p3"].strategy_cards = [3]
    after = turn_flow.end_turn(state, "p1")
    assert after.players["p1"].transacted_with == ["p2"]  # reset dopiero w jego NASTĘPNEJ turze
    assert after.players["p2"].transacted_with == []


def test_debt_tokens_give_and_return() -> None:
    state = _state()
    state = debt.give_debt_tokens(state, "p1", "p2", 3)
    state = debt.give_debt_tokens(state, "p1", "p2", 1)
    assert state.debt_tokens == {"p2": {"p1": {"tg": 4}}}
    state = debt.return_debt_tokens(state, "p2", "p1", 3)
    assert debt.held_tokens(state, "p2", "p1") == 1
    state = debt.return_debt_tokens(state, "p2", "p1", 1)
    assert state.debt_tokens == {}


def test_debt_tokens_validation_and_no_neighbor_needed() -> None:
    state = _state()
    # p3 nie jest sąsiadem p1 — obietnice i tak działają (nie reguła TI4).
    assert debt.give_debt_tokens(state, "p1", "p3", 2).debt_tokens == {
        "p3": {"p1": {"tg": 2}}
    }
    with pytest.raises(ValueError, match="only 0 held"):
        debt.return_debt_tokens(state, "p2", "p1", 1)
    with pytest.raises(ValueError, match="at least 1"):
        debt.give_debt_tokens(state, "p1", "p2", 0)
    with pytest.raises(ValueError, match="different players"):
        debt.give_debt_tokens(state, "p1", "p1", 1)
    with pytest.raises(ValueError, match="That player is not in this game"):
        debt.give_debt_tokens(state, "p1", "zzz", 1)


# ------------------------------- endpoint ------------------------------------


@pytest.fixture
def client() -> TestClient:
    from src.core.event_store import EventStore

    app = create_app(
        registry=StaticDataRegistry(), store=EventStore(":memory:"), initial_state=_state()
    )
    return TestClient(app)


def _sit(client: TestClient, player: str, partner: str) -> None:
    body = {"player_id": player, "partner_id": partner}
    assert client.post("/transactions/table/open", json=body).status_code == 200


def _put(
    client: TestClient,
    player: str,
    partner: str,
    *,
    target_player_id: str | None = None,
    **side: object,
) -> int:
    body: dict[str, object] = {"player_id": player, "partner_id": partner, "side": side}
    if target_player_id is not None:
        body["target_player_id"] = target_player_id
    return int(client.post("/transactions/table/side", json=body).status_code)


def _table_stamp(client: TestClient, player: str, partner: str) -> int:
    data = client.get("/api/public/game/g/web-data").json()
    table = next(
        (
            t
            for t in data["gameState"]["transactionTables"]
            if {t["opener"], t["partner"]} == {player, partner}
        ),
        None,
    )
    return int(table["stamp"]) if table is not None else 0


def _ready(
    client: TestClient,
    player: str,
    partner: str,
    ready: bool = True,
    stamp: int | None = None,
) -> int:
    body = {
        "player_id": player,
        "partner_id": partner,
        "ready": ready,
        "stamp": _table_stamp(client, player, partner) if stamp is None else stamp,
    }
    return int(client.post("/transactions/table/ready", json=body).status_code)


def _tg(client: TestClient, color: str) -> int:
    data = client.get("/api/public/game/g/web-data").json()
    return int(next(p for p in data["playerData"] if p["color"] == color)["tg"])


def test_stol_wymiana_po_dwoch_ready(client: TestClient) -> None:
    """RULES.md 47.1b: każdy kładzie swoje, dwa Ready = wymiana; zmiana zdejmuje Ready."""
    # Stół otwiera SĄSIAD aktywnego („either player may initiate”).
    _sit(client, "p2", "p1")
    assert _put(client, "p1", "p2", trade_goods=2) == 200
    assert _put(client, "p2", "p1", commodities=1) == 200
    # Widok p1: jego strona i to, co POŁOŻYŁ partner (nie jego ręka).
    view = client.get("/transactions/state?player=p1").json()
    table = view["tables"][0]
    assert table["partner"] == "p2" and table["components"] is True
    assert table["mine"]["tradeGoods"] == 2 and table["theirs"]["commodities"] == 1
    assert _ready(client, "p1", "p2") == 200
    # Zmiana stołu zdejmuje Ready obu.
    assert _put(client, "p2", "p1", commodities=2) == 200
    table = client.get("/transactions/state?player=p1").json()["tables"][0]
    assert table["myReady"] is False
    assert _ready(client, "p2", "p1") == 200
    assert _tg(client, "red") == 3  # jedno Ready - nic nie przeszło
    assert _ready(client, "p1", "p2") == 200
    # p1: 3 - 2 + 2 (commodities od p2 -> TG); p2: 1 + 2.
    assert (_tg(client, "red"), _tg(client, "blue")) == (3, 3)
    assert client.get("/transactions/state?player=p1").json()["tables"] == []
    # Druga transakcja z tym samym partnerem w turze — komponentów nie da się położyć.
    _sit(client, "p1", "p2")
    assert _put(client, "p1", "p2", trade_goods=1) == 422


def test_transactions_state_with_stale_active_player_is_200(client: TestClient) -> None:
    """API schema fuzz (T-0754): an active_player_id missing from players is no active player."""
    service = client.app.state.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    state.active_player_id = "ghost"
    service.replace_state(state, label="test:stale-active")
    resp = client.get("/transactions/state?player=p1")
    assert resp.status_code == 200, resp.text
    assert resp.json()["partners"]


def test_table_side_without_table_is_422(client: TestClient) -> None:
    """T-0751: side edit of a table that is gone -> 422 with the message, state unchanged."""
    before = client.get("/api/public/game/g/web-data").json()
    resp = client.post(
        "/transactions/table/side",
        json={"player_id": "p1", "partner_id": "p2", "side": {"debt_tokens": 1}},
    )
    assert resp.status_code == 422
    assert resp.json()["detail"] == "There is no transaction table with this player."
    assert client.get("/api/public/game/g/web-data").json() == before


def test_stol_tylko_wlasne_rzeczy_i_tylko_strona(client: TestClient) -> None:
    _sit(client, "p1", "p2")
    # Nie da się położyć cudzej notki ani więcej TG, niż się ma.
    assert _put(client, "p1", "p2", promissory_note="blue_ps") == 422
    assert _put(client, "p1", "p2", trade_goods=9) == 422
    # Kłaść może tylko strona stołu (aktor = gracz z treści).
    resp = client.post(
        "/transactions/table/side",
        json={"player_id": "p1", "partner_id": "p2", "side": {"trade_goods": 1}},
        headers={"X-Actor-Id": "p2"},
    )
    assert resp.status_code == 403
    # Zamknięcie stołu - nic nie przechodzi.
    body = {"player_id": "p2", "partner_id": "p1"}
    assert client.post("/transactions/table/close", json=body).status_code == 200
    assert client.get("/transactions/state?player=p1").json()["tables"] == []


def test_stol_z_nie_sasiadem_tylko_dlug(client: TestClient) -> None:
    """RULES.md 47.1b/47.3: dług na stole bez sąsiedztwa, bez zużycia limitu transakcji."""
    _sit(client, "p1", "p3")
    assert _put(client, "p1", "p3", trade_goods=1) == 422
    assert _put(client, "p1", "p3", debt_tokens=2) == 200
    assert _ready(client, "p1", "p3") == 200
    assert _ready(client, "p3", "p1") == 200
    data = client.get("/api/public/game/g/web-data").json()
    p3 = next(p for p in data["playerData"] if p["color"] == "green")
    assert p3["debtTokens"] == {"red": {"tg": 2, "commodities": 0}}
    assert data["gameState"]["transactionTables"] == []


def test_stol_dlug_i_komponenty_razem(client: TestClient) -> None:
    _sit(client, "p1", "p2")
    assert _put(client, "p1", "p2", trade_goods=1) == 200
    assert _put(client, "p2", "p1", debt_tokens=3) == 200
    _ready(client, "p1", "p2")
    _ready(client, "p2", "p1")
    data = client.get("/api/public/game/g/web-data").json()
    p1 = next(p for p in data["playerData"] if p["color"] == "red")
    assert p1["debtTokens"] == {"blue": {"tg": 3, "commodities": 0}}
    assert p1["transactedWith"] == ["blue"]
    # Debt kinds are stored under the kind key, public totals stay plain counts.
    state = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert state.debt_tokens == {"p1": {"p2": {"tg": 3}}}


def test_stol_jawna_tylko_para() -> None:
    from src.core import transaction_table

    state = transaction_table.open_table(_state(), "p1", "p2")
    state = transaction_table.set_side(
        state, _grid(), "p1", "p2", TransactionSide(promissory_note="red_ceasefire")
    )
    assert state.transaction_tables[0].sides["p1"]["promissory_note"] == "red_ceasefire"
    # Stół ginie z nową turą.
    action_budget.reset_turn(state, "p2")
    assert state.transaction_tables == []


def test_bot_ocenia_stol_po_ready_czlowieka() -> None:
    from src.core import transaction_table
    from src.core.game_state import ControlType

    state = _state()
    state.players["p2"].control_type = ControlType.BOT
    state = transaction_table.open_table(state, "p1", "p2")
    gift = transaction_table.set_side(state, _grid(), "p1", "p2", TransactionSide(trade_goods=1))
    done = transaction_table.set_ready(gift, _grid(), "p1", "p2", True)
    assert done.players["p2"].trade_goods == 2  # prezent przyjęty
    assert done.transaction_tables == []


def test_endpoint_debt_tokens_return(client: TestClient) -> None:
    ok = client.post("/debt/give", json={"issuer_id": "p1", "holder_id": "p3", "count": 3})
    assert ok.status_code == 200
    back = client.post("/debt/return", json={"issuer_id": "p1", "holder_id": "p3", "count": 5})
    assert back.status_code == 422
    done = client.post("/debt/return", json={"issuer_id": "p1", "holder_id": "p3", "count": 3})
    assert done.status_code == 200


def test_silver_flame_may_be_exchanged_without_black_market_dealings(
    registry: StaticDataRegistry,
) -> None:
    """The Silver Flame: „may be exchanged as part of a transaction”; inne relikty - nie."""
    import src.core.hooks  # noqa: F401 - rejestracja hooków reliktów

    state = _state()
    state.players["p1"].relics = ["thesilverflame", "emelpar"]
    assert transaction.tradable_relics(state, "p1", "p2") == ["thesilverflame"]
    with pytest.raises(ValueError, match="Black Market Dealings"):
        transaction.resolve_transaction(
            state, _grid(), "p2", give=TransactionSide(relics=("emelpar",)),
            receive=TransactionSide(trade_goods=1),
        )
    new = transaction.resolve_transaction(
        state, _grid(), "p2", give=TransactionSide(relics=("thesilverflame",)),
        receive=TransactionSide(trade_goods=1),
    )
    assert new.players["p2"].relics == ["thesilverflame"]
    assert new.players["p1"].relics == ["emelpar"]


def _client_with(state: GameState) -> TestClient:
    from src.core.event_store import EventStore

    app = create_app(
        registry=StaticDataRegistry(), store=EventStore(":memory:"), initial_state=state
    )
    return TestClient(app)


def _stamp(client: TestClient) -> int:
    data = client.get("/api/public/game/g/web-data").json()
    return int(data["gameState"]["transactionTables"][0]["stamp"])


def test_any_edit_clears_both_ready_and_edit_racing_ready() -> None:
    """RULES.md 47.1c: every side edit clears both Ready flags (also one racing a Ready)."""
    grid = _grid()
    state = transaction_table.open_table(_state(), "p1", "p2")
    state = transaction_table.set_side(state, grid, "p1", "p2", TransactionSide(trade_goods=1))
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    assert state.transaction_tables[0].ready == ["p1"]
    # Edit AFTER the Ready click: both flags cleared (including the ready one).
    edited = transaction_table.set_side(
        state, grid, "p2", "p1", TransactionSide(commodities=1), "p1",
        frozenset({"commodities"}),
    )
    assert edited.transaction_tables[0].ready == []
    # Edit BEFORE the Ready click: the click confirms the edited table only.
    reedited = transaction_table.set_side(
        edited, grid, "p2", "p1", TransactionSide(commodities=2), "p1",
        frozenset({"commodities"}),
    )
    assert reedited.transaction_tables[0].ready == []
    readied = transaction_table.set_ready(reedited, grid, "p2", "p1", True)
    assert readied.transaction_tables[0].ready == ["p2"]
    assert transaction_table.side_of(readied.transaction_tables[0], "p1").commodities == 2
    # Even a state carrying both flags loses both on an edit.
    both = readied.clone()
    both.transaction_tables[0].ready = ["p1", "p2"]
    cleared = transaction_table.set_side(
        both, grid, "p1", "p2", TransactionSide(trade_goods=2)
    )
    assert cleared.transaction_tables[0].ready == []


def test_exchange_runs_exactly_once_on_two_ready_double_click_and_two_clients() -> None:
    """Two Ready exchange once: double clicks and two clients never exchange twice."""
    client = _client_with(_state())
    _sit(client, "p1", "p2")
    assert _put(client, "p1", "p2", trade_goods=1) == 200
    assert _put(client, "p2", "p1", commodities=1) == 200
    # Double click on the same Ready: idempotent while the table still waits.
    assert _ready(client, "p1", "p2") == 200
    assert _ready(client, "p1", "p2") == 200
    # Two clients (two seats, separate connections) click Ready: the exchange runs once.
    other_client = TestClient(client.app)
    assert _ready(client, "p1", "p2") == 200
    assert _ready(other_client, "p2", "p1") == 200
    # p1 gave 1 TG, received 1 commodity -> TG; p2 gave 1 commodity, received 1 TG.
    assert (_tg(client, "red"), _tg(client, "blue")) == (3, 2)
    # A repeated Ready after the table is gone is a 422 and moves nothing.
    assert _ready(client, "p1", "p2") == 422
    assert _ready(client, "p2", "p1") == 422
    assert (_tg(client, "red"), _tg(client, "blue")) == (3, 2)


def test_requested_missing_note_only_tells_the_player_who_clicked_ready() -> None:
    """A requested note the partner lacks is refused at their Ready; no leak elsewhere."""
    state = _state()
    state.players["p2"].private.promissory_notes = ["blue_ps", "red_ceasefire"]
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    catalog = transaction_table.note_catalog(state, "p2")
    missing = next(n for n in catalog if n not in state.players["p2"].private.promissory_notes)
    client = _client_with(state)
    _sit(client, "p1", "p2")
    # Requester edits the partner's column: a catalogue note is allowed without checking hand.
    assert _put(client, "p1", "p2", target_player_id="p2", promissory_note=missing) == 200
    assert _ready(client, "p1", "p2") == 200
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    seq_before = service.current_seq()
    # The partner clicks Ready: only their own 422 names the note.
    resp = client.post(
        "/transactions/table/ready",
        json={
            "player_id": "p2",
            "partner_id": "p1",
            "ready": True,
            "stamp": _table_stamp(client, "p2", "p1"),
        },
    )
    assert resp.status_code == 422
    assert resp.json()["detail"] == f"You do not hold {missing} - remove it to continue."
    assert service.current_seq() == seq_before  # nothing committed, no broadcast
    # Public web-data (and its transaction tables) carries no note id.
    data = client.get("/api/public/game/g/web-data").json()
    assert missing not in json.dumps(data["gameState"]["transactionTables"])
    assert missing not in json.dumps(data)
    # Activity feed has no leak either.
    feed = client.get("/history/activity").json()
    assert missing not in json.dumps(feed["entries"])
    # Requester's table view shows the request and the static catalogue, never the real hand.
    view = client.get("/transactions/state?player=p1").json()["tables"][0]
    assert view["theirs"]["promissoryNote"] == missing
    assert view["partnerNoteCatalog"] == catalog
    assert "red_ceasefire" not in json.dumps(view)  # p2's foreign hand note stays hidden
    # The partner's own removal (counter) edits the table and clears Ready.
    assert _put(client, "p2", "p1", promissory_note=None) == 200
    assert client.get("/transactions/state?player=p1").json()["tables"][0]["myReady"] is False


def test_websocket_payload_after_failed_ready_carries_no_note() -> None:
    """The change broadcast stays a bare seq signal; a failed Ready sends nothing."""
    state = _state()
    state.players["p2"].private.promissory_notes = []
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    missing = transaction_table.note_catalog(state, "p2")[0]
    client = _client_with(state)
    service = client.app.state.ctx.service  # type: ignore[attr-defined]

    def take_changed(ws: object, seq: int) -> None:
        for _ in range(8):
            pushed = ws.receive_json()  # type: ignore[attr-defined]
            assert missing not in json.dumps(pushed)
            if pushed.get("type") == "changed" and pushed.get("seq") == seq:
                return
        raise AssertionError(f"no changed broadcast for seq {seq}")

    with client.websocket_connect("/ws") as ws:
        initial = ws.receive_json()
        assert missing not in json.dumps(initial)
        _sit(client, "p1", "p2")
        take_changed(ws, service.current_seq())
        _put(client, "p1", "p2", target_player_id="p2", promissory_note=missing)
        take_changed(ws, service.current_seq())
        resp = client.post(
            "/transactions/table/ready",
            json={
                "player_id": "p2",
                "partner_id": "p1",
                "ready": True,
                "stamp": _table_stamp(client, "p2", "p1"),
            },
        )
        assert resp.status_code == 422
        seq_after_fail = service.current_seq()
        # No broadcast for the rejected Ready: the next valid commit is the one we trigger.
        assert _ready(client, "p1", "p2") == 200
        assert service.current_seq() == seq_after_fail + 1
        take_changed(ws, service.current_seq())


def test_catalogue_never_depends_on_the_hand() -> None:
    """Catalogue = partner colour's common notes + faction notes, never their hand."""
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    state = _state()
    state.players["p2"].faction = "hacan"
    state.players["p2"].private.promissory_notes = ["blue_sftt", "red_ceasefire", "convoys"]
    expected = list(game_setup.common_promissory_note_ids(registry, "blue"))
    faction = registry.factions.get("hacan")
    assert faction is not None
    expected.extend(n for n in faction.promissory_notes if n not in expected)
    catalog = transaction_table.note_catalog(state, "p2")
    assert catalog == expected
    assert "red_ceasefire" not in catalog  # a foreign note in hand is not requestable
    other = state.clone()
    other.players["p2"].private.promissory_notes = []
    assert transaction_table.note_catalog(other, "p2") == catalog
    # The API state view exposes the same catalogue for the viewer.
    client = _client_with(state)
    _sit(client, "p1", "p2")
    view = client.get("/transactions/state?player=p1").json()["tables"][0]
    assert view["partnerNoteCatalog"] == expected


def test_stamp_changes_on_every_edit_and_carries_no_content() -> None:
    """Public stamp is a content-free counter: changes per edit, not a thumbprint of sides."""
    client = _client_with(_state())
    _sit(client, "p1", "p2")
    stamps = [_stamp(client)]
    assert _put(client, "p1", "p2", trade_goods=1) == 200
    stamps.append(_stamp(client))
    assert _put(client, "p1", "p2", trade_goods=2) == 200
    stamps.append(_stamp(client))
    assert _put(client, "p1", "p2", target_player_id="p2", promissory_note="blue_sftt") == 200
    stamps.append(_stamp(client))
    assert all(b > a for a, b in zip(stamps, stamps[1:], strict=False))
    data = client.get("/api/public/game/g/web-data").json()
    tables = data["gameState"]["transactionTables"]
    assert "blue_sftt" not in json.dumps(tables)
    # Same number of edits with different content -> same stamp (old crc32 would differ).
    grid = _grid()
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    one = transaction_table.set_side(
        transaction_table.open_table(_state(), "p1", "p2"),
        grid, "p1", "p2", TransactionSide(promissory_note="red_ceasefire"),
    )
    two_state = _state()
    two_state.players["p1"].private.promissory_notes = ["red_ceasefire", "blue_sftt"]
    two = transaction_table.set_side(
        transaction_table.open_table(two_state, "p1", "p2"),
        grid, "p1", "p2", TransactionSide(promissory_note="blue_sftt"),
    )
    assert one.transaction_tables[0].stamp == two.transaction_tables[0].stamp == 1


def test_one_note_per_side_in_total_and_both_swap() -> None:
    """Each side carries at most one promissory note; the last edit replaces it."""
    grid = _grid()
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    state = _state()
    state.players["p1"].private.promissory_notes = ["red_ceasefire", "red_an"]
    state.players["p2"].private.promissory_notes = ["blue_sftt", "blue_ps"]
    state = transaction_table.open_table(state, "p1", "p2")
    state = transaction_table.set_side(
        state, grid, "p1", "p2", TransactionSide(promissory_note="red_ceasefire")
    )
    state = transaction_table.set_side(
        state, grid, "p1", "p2",
        TransactionSide(promissory_note="blue_sftt"), "p2",
        frozenset({"promissory_note"}),
    )
    table = state.transaction_tables[0]
    assert transaction_table.side_of(table, "p1").promissory_note == "red_ceasefire"
    assert transaction_table.side_of(table, "p2").promissory_note == "blue_sftt"
    # Another request replaces the previous note (one per side in total).
    state = transaction_table.set_side(
        state, grid, "p1", "p2",
        TransactionSide(promissory_note="blue_ps"), "p2",
        frozenset({"promissory_note"}),
    )
    table = state.transaction_tables[0]
    assert transaction_table.side_of(table, "p2").promissory_note == "blue_ps"
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    done = transaction_table.set_ready(state, grid, "p2", "p1", True)
    assert done.players["p1"].private.promissory_notes == ["red_an", "blue_ps"]
    assert done.players["p2"].private.promissory_notes == ["blue_sftt", "red_ceasefire"]


def test_promise_rows_become_debt_tokens_with_kinds_and_promise_only_table() -> None:
    """RULES.md 47.1c: promise-only table is not a transaction; promises -> debt tokens."""
    grid = _grid()
    assert not TransactionSide(promised_tg=3).has_components()
    assert not TransactionSide(promised_commodities=2).is_empty()
    assert transaction.side_value(TransactionSide(promised_tg=3, promised_commodities=2)) == 0
    with pytest.raises(ValueError, match="negative"):
        transaction_table.set_side(
            transaction_table.open_table(_state(), "p1", "p2"),
            grid, "p1", "p2", TransactionSide(promised_tg=-1),
        )
    # Works in the strategy phase and with a non-neighbor: not a transaction.
    state = _state()
    state.phase = Phase.STRATEGY
    state = transaction_table.open_table(state, "p1", "p3")
    state = transaction_table.set_side(
        state, grid, "p1", "p3",
        TransactionSide(promised_tg=2, promised_commodities=3),
    )
    state = transaction_table.set_side(
        state, grid, "p3", "p1", TransactionSide(debt_tokens=1)
    )
    state = transaction_table.set_ready(state, grid, "p1", "p3", True)
    done = transaction_table.set_ready(state, grid, "p3", "p1", True)
    assert done.transaction_tables == []
    assert done.debt_tokens == {
        "p3": {"p1": {"tg": 2, "commodities": 3}},
        "p1": {"p3": {"tg": 1}},
    }
    assert done.players["p1"].transacted_with == []
    assert done.players["p3"].transacted_with == []


def test_debt_kinds_and_old_saves_load_as_tg() -> None:
    """Debt tokens have kinds tg / commodities; pre-T-0864 saves load every count as tg."""
    state = _state()
    state = debt.give_debt_tokens(state, "p1", "p2", 3, "tg")
    state = debt.give_debt_tokens(state, "p1", "p2", 2, "commodities")
    assert debt.held_tokens(state, "p2", "p1", "tg") == 3
    assert debt.held_tokens(state, "p2", "p1", "commodities") == 2
    state = debt.return_debt_tokens(state, "p2", "p1", 1, "commodities")
    assert debt.held_tokens(state, "p2", "p1", "commodities") == 1
    assert debt.held_tokens(state, "p2", "p1", "tg") == 3
    with pytest.raises(ValueError, match="Unknown debt token kind"):
        debt.give_debt_tokens(state, "p1", "p2", 1, "planets")
    with pytest.raises(ValueError, match="only 1 held"):
        debt.return_debt_tokens(state, "p2", "p1", 2, "commodities")
    # Old save (schema 3) stores a bare count -> it loads as the tg kind.
    raw = json.loads(_state().model_dump_json())
    raw["debt_tokens"] = {"p2": {"p1": 4}}
    loaded = save_migrations.load_state(json.dumps(raw), 3)
    assert loaded.debt_tokens == {"p2": {"p1": {"tg": 4}}}
    assert debt.held_tokens(loaded, "p2", "p1", "tg") == 4


def test_save_and_resume_with_an_open_table() -> None:
    """An open table (sides, promises, requested note, stamp, Ready) survives save/load."""
    grid = _grid()
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    state = _state()
    state.players["p1"].private.promissory_notes = ["red_ceasefire"]
    state.players["p2"].private.promissory_notes = ["blue_ps"]
    state = transaction_table.open_table(state, "p1", "p2")
    state = transaction_table.set_side(
        state, grid, "p1", "p2",
        TransactionSide(trade_goods=1, promised_tg=2, promised_commodities=1),
    )
    state = transaction_table.set_side(
        state, grid, "p1", "p2",
        TransactionSide(promissory_note="blue_ps"), "p2",
        frozenset({"promissory_note"}),
    )
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    stamp = state.transaction_tables[0].stamp
    loaded = save_migrations.load_state(
        state.model_dump_json(), save_migrations.CURRENT_SAVE_VERSION
    )
    table = loaded.transaction_tables[0]
    assert table.stamp == stamp and table.ready == ["p1"]
    assert transaction_table.side_of(table, "p1").promised_tg == 2
    assert transaction_table.side_of(table, "p2").promissory_note == "blue_ps"
    done = transaction_table.set_ready(loaded, grid, "p2", "p1", True)
    assert done.transaction_tables == []
    assert done.players["p1"].private.promissory_notes == ["red_ceasefire", "blue_ps"]
    assert done.debt_tokens == {"p2": {"p1": {"tg": 2, "commodities": 1}}}
    # An old open table without the new fields still loads (stamp 0, promise fields 0).
    raw = json.loads(state.model_dump_json())
    raw["transaction_tables"][0].pop("stamp")
    raw["transaction_tables"][0]["sides"]["p1"].pop("promised_tg")
    raw["transaction_tables"][0]["sides"]["p1"].pop("promised_commodities")
    old_loaded = save_migrations.load_state(json.dumps(raw), 3)
    assert old_loaded.transaction_tables[0].stamp == 0
    assert transaction_table.side_of(old_loaded.transaction_tables[0], "p1").promised_tg == 0


def test_trades_inside_held_end_of_turn_window_and_table_cleared_on_handover() -> None:
    """Transactions stay legal while the held end-of-turn window is open (T-0863)."""
    grid = _grid()
    state = _state()
    state.turn_end_window = TurnEndWindow(
        ended_player="p1", next_player="p2", held=True
    )
    state.turn_ended_early = True
    assert transaction.components_allowed(state, grid, "p1", "p2")
    state = transaction_table.open_table(state, "p1", "p2")
    state = transaction_table.set_side(
        state, grid, "p1", "p2", TransactionSide(trade_goods=1)
    )
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    done = transaction_table.set_ready(state, grid, "p2", "p1", True)
    assert done.players["p2"].trade_goods == 2
    # A table left open when the turn hands over is cleared.
    open_state = transaction_table.open_table(_state(), "p1", "p2")
    open_state = transaction_table.set_side(
        open_state, grid, "p1", "p2", TransactionSide(trade_goods=2)
    )
    open_state.players["p1"].took_action_this_turn = True
    open_state.players["p1"].strategy_cards = [1]
    open_state.players["p2"].strategy_cards = [2]
    open_state.players["p3"].strategy_cards = [3]
    handed = turn_flow.end_turn(open_state, "p1")
    assert handed.transaction_tables == []


def _invalid_side_case(kind: str) -> tuple[GameState, str]:
    state = _state()
    registry = StaticDataRegistry()
    rules_hooks.bind_registry(registry)
    rules_hooks.ensure_loaded()
    item_id = ""
    if kind == "note":
        item_id = "blue_an"  # in the blue catalogue, not in p2's hand
        side = TransactionSide(promissory_note=item_id)
    elif kind == "fragment":
        item_id = "crf2"
        side = TransactionSide(relic_fragments=(item_id,))
    elif kind == "action_card":
        item_id = "sabo1"
        state.players["p2"].faction = "hacan"
        side = TransactionSide(action_cards=(item_id,))
    elif kind == "relic":
        item_id = "thesilverflame"
        side = TransactionSide(relics=(item_id,))
    else:
        item_id = "t1"
        active_effects.add_effect(
            state, "action_cards:blackmarketdealing", Duration.TURN, owner="p2"
        )
        side = TransactionSide(secret_objectives=(item_id,))
    state.transaction_tables = [
        TransactionTable(
            opener="p1",
            partner="p2",
            sides={"p2": side.to_dict()},
            ready=["p2"],
            stamp=3,
        )
    ]
    return state, item_id


@pytest.mark.parametrize("kind", ["note", "fragment", "action_card", "relic", "secret"])
def test_other_side_invalid_at_execute_drops_their_ready_without_leak(kind: str) -> None:
    """RULES.md 47.1c procedure: another side's invalid item is never named to the clicker."""
    state, item_id = _invalid_side_case(kind)
    client = _client_with(state)
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    with client.websocket_connect("/ws") as ws:
        _ = ws.receive_json()  # initial state
        resp = client.post(
            "/transactions/table/ready",
            json={
                "player_id": "p1",
                "partner_id": "p2",
                "ready": True,
                "stamp": 3,
            },
        )
        assert resp.status_code == 200, resp.text
        payload = resp.json()
        assert "detail" not in payload
        table = payload["state"]["transaction_tables"][0]
        assert table["ready"] == ["p1"]
        assert "does not hold" not in resp.text and "cannot trade" not in resp.text
        # Web-data / feed / WebSocket carry no reason or item name in the new commit.
        data = client.get("/api/public/game/g/web-data").json()
        public_tables = data["gameState"]["transactionTables"]
        assert public_tables[0]["ready"] == ["p1"]
        assert item_id not in json.dumps(public_tables)
        feed = client.get("/history/activity").json()["entries"]
        assert item_id not in json.dumps(feed[-1:])
        for _ in range(4):
            pushed = ws.receive_json()
            assert "does not hold" not in json.dumps(pushed)
            if pushed.get("type") == "changed" and pushed.get("seq") == service.current_seq():
                assert item_id not in json.dumps(pushed)
                break
        # Table stays open; nothing was exchanged.
        assert client.get("/transactions/state?player=p1").json()["tables"]


def test_stale_ready_is_refused_neutrally_and_never_executes() -> None:
    """Ready carries the web-data stamp; a stale stamp (edit racing Ready) sets nothing."""
    client = _client_with(_state())
    other_client = TestClient(client.app)
    _sit(client, "p1", "p2")
    assert _put(client, "p1", "p2", trade_goods=1) == 200
    assert _put(client, "p2", "p1", commodities=1) == 200
    stale = _table_stamp(client, "p1", "p2")
    assert _put(client, "p1", "p2", trade_goods=2) == 200  # edit increments the stamp
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    seq_before = service.current_seq()
    resp = other_client.post(
        "/transactions/table/ready",
        json={
            "player_id": "p2",
            "partner_id": "p1",
            "ready": True,
            "stamp": stale,
        },
    )
    assert resp.status_code == 422
    assert resp.json()["detail"] == "The table changed - refresh and try again."
    assert service.current_seq() == seq_before  # nothing committed/broadcast
    view = client.get("/transactions/state?player=p2").json()["tables"][0]
    assert view["myReady"] is False
    # Other player already Ready: a stale Ready still does nothing and breaks no exchange.
    assert _ready(client, "p1", "p2") == 200
    resp = other_client.post(
        "/transactions/table/ready",
        json={
            "player_id": "p2",
            "partner_id": "p1",
            "ready": True,
            "stamp": stale,
        },
    )
    assert resp.status_code == 422
    view = client.get("/transactions/state?player=p1").json()["tables"][0]
    assert view["myReady"] is True and view["theirReady"] is False
    assert (_tg(client, "red"), _tg(client, "blue")) == (3, 1)  # no exchange


def test_owner_edits_while_requested_note_stands_and_removes_it() -> None:
    """RULES.md 47.1c: only Ready is refused while an unheld request stands on your side."""
    state = _state()
    state.players["p2"].private.promissory_notes = ["blue_ps"]
    rules_hooks.bind_registry(StaticDataRegistry())
    missing = "blue_an"  # in p2's blue catalogue, not in the hand
    client = _client_with(state)
    _sit(client, "p1", "p2")
    assert _put(client, "p1", "p2", target_player_id="p2", promissory_note=missing) == 200
    # The owner can edit other fields while the request stands (partial merge keeps the note).
    assert _put(client, "p2", "p1", trade_goods=1) == 200
    view = client.get("/transactions/state?player=p2").json()["tables"][0]
    assert view["mine"]["tradeGoods"] == 1
    assert view["mine"]["promissoryNote"] == missing
    resp = client.post(
        "/transactions/table/ready",
        json={
            "player_id": "p2",
            "partner_id": "p1",
            "ready": True,
            "stamp": _table_stamp(client, "p2", "p1"),
        },
    )
    assert resp.status_code == 422
    assert resp.json()["detail"] == f"You do not hold {missing} - remove it to continue."
    assert _put(client, "p2", "p1", promissory_note=None) == 200
    assert _ready(client, "p2", "p1") == 200


def test_partner_edit_merges_fields_and_preserves_owner_deal_terms(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RULES.md 47.1c: field-set merge; deal terms stay owner-only and survive partner edits."""
    def noop(state: GameState, _reg: Any, giver: str, _partner: str, _term: Any) -> GameState:
        return state.clone()

    rules_hooks.ensure_loaded()
    monkeypatch.setitem(deals._KINDS, "test_noop", noop)
    rules_hooks.bind_registry(StaticDataRegistry())
    client = _client_with(_state())
    _sit(client, "p1", "p2")
    assert _put(client, "p1", "p2", deal_terms=[{"kind": "test_noop"}]) == 200
    # Partner edits a request field: the owner's deal terms survive and do not block the edit.
    assert _put(
        client, "p2", "p1", target_player_id="p1", trade_goods=1
    ) == 200
    table = client.get("/transactions/state?player=p1").json()["tables"][0]
    assert table["mine"]["tradeGoods"] == 1
    assert table["mine"]["dealTerms"] == [{"kind": "test_noop"}]
    # A crafted request that omits terms does not delete them.
    assert _put(client, "p2", "p1", target_player_id="p1", commodities=1) == 200
    table = client.get("/transactions/state?player=p1").json()["tables"][0]
    assert table["mine"]["tradeGoods"] == 1 and table["mine"]["commodities"] == 1
    assert table["mine"]["dealTerms"] == [{"kind": "test_noop"}]
    # Partners cannot write deal terms (or any other non-request field).
    resp = client.post(
        "/transactions/table/side",
        json={
            "player_id": "p2",
            "partner_id": "p1",
            "target_player_id": "p1",
            "side": {"deal_terms": [{"kind": "test_noop"}]},
        },
    )
    assert resp.status_code == 422
    assert resp.json()["detail"] == transaction_table.PARTNER_FIELDS_MESSAGE


def test_stale_window_field_edits_do_not_wipe_fresh_edits() -> None:
    """Two clients edit different fields from stale views: both survive (per-field last edit)."""
    client = _client_with(_state())
    other_client = TestClient(client.app)
    _sit(client, "p1", "p2")
    assert _put(client, "p1", "p2", trade_goods=1) == 200
    # Client B edits commodities; client A (stale, without commodities) edits trade goods.
    assert _put(other_client, "p1", "p2", commodities=2) == 200
    assert _put(client, "p1", "p2", trade_goods=2) == 200
    table = client.get("/transactions/state?player=p1").json()["tables"][0]
    assert table["mine"]["tradeGoods"] == 2 and table["mine"]["commodities"] == 2
    # Same for a partner editing the other column.
    assert _put(client, "p1", "p2", target_player_id="p2", promised_tg=1) == 200
    assert _put(
        other_client, "p1", "p2", target_player_id="p2", promised_commodities=2
    ) == 200
    table = client.get("/transactions/state?player=p1").json()["tables"][0]
    assert table["theirs"]["promisedTg"] == 1
    assert table["theirs"]["promisedCommodities"] == 2


def test_partner_may_only_edit_request_fields_with_same_refusal_text() -> None:
    """RULES.md 47.1c: partner edits are limited to TG/commodities/promises/one catalogue note."""
    rules_hooks.bind_registry(StaticDataRegistry())
    rules_hooks.ensure_loaded()
    states = []
    for holds in (False, True):
        state = _state()
        state.players["p2"].private.action_cards = ["sabo1"] if holds else []
        states.append(state)
    details = []
    for state in states:
        client = _client_with(state)
        _sit(client, "p1", "p2")
        resp = client.post(
            "/transactions/table/side",
            json={
                "player_id": "p1",
                "partner_id": "p2",
                "target_player_id": "p2",
                "side": {"action_cards": ["sabo1"]},
            },
        )
        assert resp.status_code == 422
        details.append(resp.json()["detail"])
        assert "sabo1" not in resp.json()["detail"]
    assert details[0] == details[1]
    assert details[0] == transaction_table.PARTNER_FIELDS_MESSAGE
    # Even clearing a disallowed field is refused with the same text.
    client = _client_with(states[0])
    _sit(client, "p1", "p2")
    for field, value in (
        ("relics", []),
        ("secret_objectives", []),
        ("debt_tokens", 0),
    ):
        resp = client.post(
            "/transactions/table/side",
            json={
                "player_id": "p1",
                "partner_id": "p2",
                "target_player_id": "p2",
                "side": {field: value},
            },
        )
        assert resp.status_code == 422
        assert resp.json()["detail"] == transaction_table.PARTNER_FIELDS_MESSAGE


def test_commodity_debts_split_and_http_return() -> None:
    """RULES.md 47.3: web-data exposes debt kinds; commodity debts can be returned over HTTP."""
    client = _client_with(_state())
    assert client.post(
        "/debt/give",
        json={"issuer_id": "p1", "holder_id": "p2", "count": 2, "kind": "commodities"},
    ).status_code == 200
    assert client.post(
        "/debt/give",
        json={"issuer_id": "p1", "holder_id": "p2", "count": 3, "kind": "tg"},
    ).status_code == 200
    data = client.get("/api/public/game/g/web-data").json()
    p2 = next(p for p in data["playerData"] if p["color"] == "blue")
    assert p2["debtTokens"] == {"red": {"tg": 3, "commodities": 2}}
    first = client.post(
        "/debt/return",
        json={"issuer_id": "p1", "holder_id": "p2", "count": 1, "kind": "commodities"},
    )
    assert first.status_code == 200
    state = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert state.debt_tokens["p2"]["p1"] == {"tg": 3, "commodities": 1}
    last = client.post(
        "/debt/return",
        json={"issuer_id": "p1", "holder_id": "p2", "count": 1, "kind": "commodities"},
    )
    assert last.status_code == 200
    state = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert state.debt_tokens["p2"]["p1"] == {"tg": 3}


def test_restart_with_open_table_requests_and_promises(
    tmp_path: Path, registry: StaticDataRegistry
) -> None:
    """A table with requests and promises written to a real save file resumes in a new app."""
    from src.core.event_store import EventStore

    state = _state()
    state.players["p2"].private.promissory_notes = ["blue_ps"]
    rules_hooks.bind_registry(registry)
    path = tmp_path / "game.db"
    store = EventStore(path)
    first = TestClient(
        create_app(registry=registry, store=store, initial_state=state)
    )
    _sit(first, "p1", "p2")
    assert _put(first, "p1", "p2", trade_goods=1, promised_tg=2, promised_commodities=1) == 200
    assert _put(first, "p1", "p2", target_player_id="p2", promissory_note="blue_ps") == 200
    assert _ready(first, "p1", "p2") == 200
    stamp = _table_stamp(first, "p1", "p2")
    store.close()

    store2 = EventStore(path)
    second = TestClient(create_app(registry=registry, store=store2))
    table = second.get("/transactions/state?player=p2").json()["tables"][0]
    assert table["mine"]["promissoryNote"] == "blue_ps"
    assert table["theirs"]["promisedTg"] == 2
    assert second.get("/api/public/game/g/web-data").json()["gameState"][
        "transactionTables"
    ][0]["stamp"] == stamp
    resp = second.post(
        "/transactions/table/ready",
        json={
            "player_id": "p2",
            "partner_id": "p1",
            "ready": True,
            "stamp": stamp,
        },
    )
    assert resp.status_code == 200, resp.text
    done = second.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert done.transaction_tables == []
    assert done.players["p1"].private.promissory_notes == ["red_ceasefire", "blue_ps"]
    assert done.debt_tokens == {"p2": {"p1": {"tg": 2, "commodities": 1}}}
    store2.close()


def test_stol_relikt_przez_api_przechodzi() -> None:
    """The table API carries relics (The Silver Flame "may be exchanged as part of a
    transaction"): the relic put down is shown on the table and changes hands on two Ready."""
    from src.core.event_store import EventStore

    state = _state()
    state.players["p1"].relics = ["thesilverflame", "emelpar"]
    client = TestClient(create_app(
        registry=StaticDataRegistry(), store=EventStore(":memory:"), initial_state=state
    ))
    _sit(client, "p1", "p2")
    assert _put(client, "p1", "p2", relics=["emelpar"]) == 422
    assert _put(client, "p1", "p2", relics=["thesilverflame"]) == 200
    view = client.get("/transactions/state?player=p2").json()["tables"][0]
    assert view["theirs"]["relics"] == ["thesilverflame"]
    assert isinstance(view["dealTermOffers"], list)
    assert _ready(client, "p1", "p2") == 200 and _ready(client, "p2", "p1") == 200
    after = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert after.players["p2"].relics == ["thesilverflame"]
    assert after.players["p1"].relics == ["emelpar"]


def test_closed_and_reopened_table_never_matches_the_old_stamp() -> None:
    """T-0864: a reopened table gets a new public stamp; a delayed Ready is refused."""
    client = _client_with(_state())
    _sit(client, "p1", "p2")
    old_stamp = _table_stamp(client, "p1", "p2")
    closed = client.post(
        "/transactions/table/close", json={"player_id": "p1", "partner_id": "p2"}
    )
    assert closed.status_code == 200
    _sit(client, "p2", "p1")
    data = client.get("/api/public/game/g/web-data").json()
    public = data["gameState"]["transactionTables"][0]
    assert set(public) == {"opener", "partner", "ready", "prefilled", "stamp"}
    new_stamp = int(public["stamp"])
    # A delayed Ready from the old table carries old_stamp and must not confirm the new one.
    resp = client.post(
        "/transactions/table/ready",
        json={
            "player_id": "p2",
            "partner_id": "p1",
            "ready": True,
            "stamp": old_stamp,
        },
    )
    assert resp.status_code == 422
    assert resp.json()["detail"] == "The table changed - refresh and try again."
    assert new_stamp != old_stamp and new_stamp > old_stamp
    view = client.get("/transactions/state?player=p2").json()["tables"][0]
    assert view["myReady"] is False
