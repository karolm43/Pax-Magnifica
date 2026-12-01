"""Transactions, promissory notes and reinforcements - ``R_transactions``,
``R_promissory_notes``, ``R_reinforcements`` point by point.

Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
statuses without a test live in ``tests/rulings_status.json``.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import (
    agenda_phase,
    board_reinforcements,
    economy,
    elimination,
    neighbors,
    production,
    promissory_notes,
    promissory_play,
    rules_hooks,
    transaction,
    transaction_table,
    visibility,
)
from src.core.game_state import (
    ActiveCombat,
    AgendaStep,
    GameState,
    Phase,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.transaction import TransactionSide
from tests.rulings import ruling
from tests.test_elimination import _state as elim_state
from tests.test_promissory_play import _activate, _rows
from tests.test_promissory_play import _state as pn_state
from tests.test_transaction import _grid as tx_grid
from tests.test_transaction import _state as tx_state
from tests.test_transaction_agenda import _state as agenda_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    yield


def _note_state() -> GameState:
    """p1 (red, active) and p2 (blue) not neighbours; p2 holds p1's notes."""
    state = pn_state()
    state.players["p1"].private.promissory_notes = []
    state.players["p2"].private.promissory_notes = ["red_cf"]
    return state


def _adjacent(state: GameState) -> HexGrid:
    """p1 and p2 share system 101 (a carrier each): they are neighbours."""
    state.systems["101"].space_units = {
        "p1": {"carrier": 1},
        "p2": {"carrier": 1},
    }
    grid = HexGrid()
    grid.place_system("101", "20")
    grid.build_edges()
    return grid


# =================================================================== transactions (1 - 5)


@ruling("R_transactions/rules-reference/1")
def test_one_transaction_with_each_neighbour_per_turn() -> None:
    state = tx_state()
    state.systems["000"].space_units["p3"] = {"cruiser": 1}  # p3 also a neighbour
    done = transaction.resolve_transaction(
        state, tx_grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    assert done.players["p1"].transacted_with == ["p2"]
    assert transaction.can_transact_with(done, tx_grid(), "p1", "p3")
    with pytest.raises(ValueError, match="already made a transaction"):
        transaction.resolve_transaction(
            done, tx_grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
        )
    second = transaction.resolve_transaction(
        done, tx_grid(), "p3", TransactionSide(trade_goods=1), TransactionSide()
    )
    assert second.players["p1"].transacted_with == ["p2", "p3"]


@ruling("R_transactions/rules-reference/1.1", "R_transactions/notes/4.2")
def test_a_transaction_is_possible_during_combat_with_the_opponent() -> None:
    state = tx_state()
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2"
    )
    # They are neighbours only in the active system - still fine.
    done = transaction.resolve_transaction(
        state, tx_grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    assert done.players["p2"].trade_goods == 2


@ruling("R_transactions/rules-reference/2")
def test_a_transaction_exchanges_trade_goods_commodities_notes_and_fragments() -> None:
    state = tx_state()
    done = transaction.resolve_transaction(
        state, tx_grid(), "p2",
        give=TransactionSide(
            trade_goods=2, commodities=1, promissory_note="red_ceasefire"
        ),
        receive=TransactionSide(
            commodities=2, promissory_note="blue_ps", relic_fragments=("crf1",)
        ),
    )
    p1, p2 = done.players["p1"], done.players["p2"]
    assert (p1.trade_goods, p1.commodities) == (3, 1)  # received commodities became TG
    assert (p2.trade_goods, p2.commodities) == (4, 0)
    assert p1.private.promissory_notes == ["blue_ps"]
    assert p2.private.promissory_notes == ["blue_sftt", "red_ceasefire"]
    assert (p1.relic_fragments, p2.relic_fragments) == (["crf1"], [])


@ruling("R_transactions/rules-reference/3", "R_transactions/notes/2")
def test_only_trade_goods_commodities_notes_and_relic_fragments_change_hands() -> None:
    state = tx_state()
    with pytest.raises(ValueError, match="Action cards"):
        transaction.resolve_transaction(
            state, tx_grid(), "p2",
            give=TransactionSide(action_cards=("sabotage1",)),
            receive=TransactionSide(),
        )
    with pytest.raises(ValueError, match="Relics and secret objectives"):
        transaction.resolve_transaction(
            state, tx_grid(), "p2", give=TransactionSide(relics=("emelpar",)),
            receive=TransactionSide(),
        )
    with pytest.raises(ValueError, match="Relics and secret objectives"):
        transaction.resolve_transaction(
            state, tx_grid(), "p2", give=TransactionSide(secret_objectives=("dts",)),
            receive=TransactionSide(),
        )
    # Relic fragments are tradable (the fragments themselves, not relics).
    done = transaction.resolve_transaction(
        state, tx_grid(), "p2", TransactionSide(),
        receive=TransactionSide(relic_fragments=("crf1",)),
    )
    assert done.players["p1"].relic_fragments == ["crf1"]


@ruling("R_transactions/rules-reference/3.1")
def test_the_hacan_may_exchange_action_cards_in_a_transaction() -> None:
    state = tx_state()
    state.players["p1"].faction = "hacan"  # Arbiters
    state.players["p2"].private.action_cards = ["sabotage1"]
    assert transaction.action_cards_allowed(state, "p1", "p2")
    done = transaction.resolve_transaction(
        state, tx_grid(), "p2", TransactionSide(),
        receive=TransactionSide(action_cards=("sabotage1",)),
    )
    assert "sabotage1" in done.players["p1"].private.action_cards


@ruling("R_transactions/rules-reference/4")
def test_a_transaction_does_not_have_to_be_even() -> None:
    state = tx_state()
    done = transaction.resolve_transaction(
        state, tx_grid(), "p2", TransactionSide(trade_goods=2), TransactionSide()
    )
    assert (done.players["p1"].trade_goods, done.players["p2"].trade_goods) == (1, 3)


@ruling("R_transactions/rules-reference/4.1")
def test_both_players_agree_before_the_components_exchange() -> None:
    state = tx_state()
    grid = tx_grid()
    state = transaction_table.open_table(state, "p1", "p2")
    state = transaction_table.set_side(
        state, grid, "p1", "p2", TransactionSide(trade_goods=1)
    )
    assert state.players["p1"].trade_goods == 3  # nothing moves when a side is placed
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    assert state.players["p1"].trade_goods == 3  # one Ready is not agreement
    done = transaction_table.set_ready(state, grid, "p2", "p1", True)
    assert done.players["p1"].trade_goods == 2  # both agreed -> exchanged exactly once
    assert done.transaction_tables == []
    with pytest.raises(ValueError, match="already made a transaction"):
        transaction.resolve_transaction(
            done, grid, "p2", TransactionSide(trade_goods=1), TransactionSide()
        )


@ruling("R_transactions/rules-reference/5")
def test_a_transaction_can_be_part_of_a_deal() -> None:
    state = tx_state()
    grid = tx_grid()
    state = transaction_table.open_table(state, "p1", "p2")
    state = transaction_table.set_side(
        state, grid, "p1", "p2", TransactionSide(trade_goods=2)
    )
    state = transaction_table.set_side(
        state, grid, "p2", "p1", TransactionSide(commodities=2)
    )
    state = transaction_table.set_ready(state, grid, "p1", "p2", True)
    done = transaction_table.set_ready(state, grid, "p2", "p1", True)
    assert (done.players["p1"].trade_goods, done.players["p2"].commodities) == (3, 0)
    assert done.players["p1"].transacted_with == ["p2"]  # a real transaction happened


@ruling("R_transactions/rules-reference/6", "R_transactions/rules-reference/6.1")
def test_one_agenda_transaction_with_every_player_without_neighbours() -> None:
    state = agenda_state()
    assert not transaction.reachable(state, tx_grid(), "p1", "p3")
    done = transaction.resolve_transaction(
        state, tx_grid(), "p3", TransactionSide(trade_goods=1), TransactionSide(), "p1"
    )
    assert done.players["p1"].trade_goods == 2
    for player, partner in (("p1", "p3"), ("p3", "p1")):
        assert not transaction.components_allowed(done, tx_grid(), player, partner)
        with pytest.raises(ValueError, match="during this agenda"):
            transaction.resolve_transaction(
                done, tx_grid(), partner, TransactionSide(trade_goods=1),
                TransactionSide(), player,
            )
    assert transaction.components_allowed(done, tx_grid(), "p1", "p2")  # another pair


@ruling("R_transactions/notes/1")
def test_no_transactions_in_the_strategy_or_status_phase() -> None:
    for phase in (Phase.STRATEGY, Phase.STATUS):
        state = tx_state()
        state.phase = phase
        with pytest.raises(ValueError, match="action phase"):
            transaction.resolve_transaction(
                state, tx_grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
            )


@ruling("R_transactions/notes/1.1")
def test_a_granted_transaction_works_outside_the_action_phase() -> None:
    for phase in (Phase.STRATEGY, Phase.STATUS):
        state = tx_state()
        state.phase = phase
        transaction.grant_pair(state, "p1", "p2", "Temporal Command Suite")
        assert transaction.components_allowed(state, tx_grid(), "p1", "p2")
        done = transaction.resolve_transaction(
            state, tx_grid(), "p2", TransactionSide(trade_goods=2), TransactionSide(),
            "p1",
        )
        assert done.players["p2"].trade_goods == 3
        assert done.players["p1"].transacted_with == []  # the grant is extra, not the per-turn one


@ruling("R_transactions/notes/3")
def test_captured_ships_may_be_returned_in_a_transaction() -> None:
    state = tx_state()
    state.players["p1"].captured_units = {"p2": {"cruiser": 1}}
    done = transaction.resolve_transaction(
        state, tx_grid(), "p2", TransactionSide(captured_units=("cruiser",)),
        TransactionSide(),
    )
    assert done.players["p1"].captured_units == {}
    with pytest.raises(ValueError, match="Captured fighters"):
        transaction.resolve_transaction(
            state, tx_grid(), "p2", TransactionSide(captured_units=("fighter",)),
            TransactionSide(),
        )


@ruling("R_transactions/notes/4")
def test_becoming_neighbours_on_your_turn_allows_a_transaction() -> None:
    state = tx_state()
    grid = tx_grid()
    assert not transaction.can_transact_with(state, grid, "p1", "p3")
    state.systems["000"].space_units["p3"] = {"cruiser": 1}
    assert transaction.can_transact_with(state, grid, "p1", "p3")


@ruling("R_transactions/notes/4.1")
def test_ceasing_to_be_neighbours_does_not_reset_the_transaction() -> None:
    state = tx_state()
    grid = tx_grid()
    state = transaction.resolve_transaction(
        state, grid, "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    del state.systems["000"].space_units["p2"]  # no longer neighbours
    assert not neighbors.neighbors_of("p1", state, grid)
    state.systems["000"].space_units["p2"] = {"cruiser": 1}  # neighbours again
    assert not transaction.can_transact_with(state, grid, "p1", "p2")


@ruling("R_transactions/notes/4.1.1")
def test_temporal_command_suite_allows_a_second_transaction_with_the_same_player() -> None:
    state = tx_state()
    grid = tx_grid()
    state = transaction.resolve_transaction(
        state, grid, "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    assert not transaction.can_transact_with(state, grid, "p1", "p2")
    transaction.grant_pair(state, "p1", "p2", "Temporal Command Suite")
    assert transaction.granted_pair(state, "p1", "p2")
    done = transaction.resolve_transaction(
        state, grid, "p2", TransactionSide(trade_goods=1), TransactionSide(), "p1"
    )
    assert done.players["p2"].trade_goods == 3
    assert done.players["p1"].transacted_with == ["p2"]  # still one regular transaction
    assert not transaction.granted_pair(done, "p1", "p2")  # the grant was used up


@ruling("R_transactions/notes/4.3")
def test_commodities_received_cannot_be_given_back_in_the_same_transaction() -> None:
    state = tx_state()
    state.players["p1"].commodities = 0
    with pytest.raises(ValueError, match="cannot give 1 commodities"):
        transaction.resolve_transaction(
            state, tx_grid(), "p2", TransactionSide(commodities=1),
            TransactionSide(commodities=2),
        )


@ruling("R_transactions/notes/5")
def test_extra_actions_do_not_allow_a_second_transaction() -> None:
    state = tx_state()
    grid = tx_grid()
    state = transaction.resolve_transaction(
        state, grid, "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    state.players["p1"].took_action_this_turn = False  # a granted extra action, not a new turn
    state.players["p1"].actions_this_turn = 2
    assert not transaction.can_transact_with(state, grid, "p1", "p2")


@ruling("R_transactions/notes/6")
def test_a_replaced_agenda_allows_another_agenda_transaction(
    registry: StaticDataRegistry,
) -> None:
    state = agenda_state(AgendaStep.RESOLVED, "miscount")
    state.decks.agenda_laws = {"conscription": "for"}
    assert state.agenda is not None
    state.agenda.revote_law = "conscription"
    done = transaction.resolve_transaction(
        state, tx_grid(), "p3", TransactionSide(trade_goods=1), TransactionSide(), "p1"
    )
    assert not transaction.components_allowed(done, tx_grid(), "p1", "p3")
    revote = agenda_phase.continue_agenda(done, registry, "p2")
    assert revote.agenda is not None and revote.agenda.agenda_id == "conscription"
    assert transaction.components_allowed(revote, tx_grid(), "p1", "p3")


# ================================================================== promissory notes (1 - 7)


@ruling("R_promissory_notes/rules-reference/1")
def test_a_note_in_hand_is_played_by_following_its_text(
    registry: StaticDataRegistry,
) -> None:
    state = _note_state()
    state.systems["101"].space_units["p2"] = {"carrier": 1}
    _activate(state, "101")
    name, text = promissory_play.note_text(state, registry, "red_cf")
    assert name == "Ceasefire" and text
    done, implemented = promissory_play.play(state, registry, "p2", "red_cf")
    assert implemented is True
    assert promissory_play.ceasefire_blocks(done, "p1")  # the ability text was resolved


@ruling("R_promissory_notes/rules-reference/1.1")
def test_a_note_is_not_mandatory_when_received() -> None:
    state = _note_state()
    state.players["p1"].private.promissory_notes = ["red_ta"]
    promissory_notes.transfer(state, "p1", "p2", "red_ta")
    assert "red_ta" in state.players["p2"].private.promissory_notes  # stays in hand
    assert state.players["p2"].promissory_notes_in_play == []


@ruling("R_promissory_notes/rules-reference/2")
def test_a_player_cannot_play_their_own_note(registry: StaticDataRegistry) -> None:
    state = _note_state()
    state.players["p2"].private.promissory_notes = ["blue_cf"]
    assert _rows(state, registry, "p2")["blue_cf"]["playable"] is False
    with pytest.raises(ValueError, match="own promissory note"):
        promissory_play.play(state, registry, "p2", "blue_cf")


@ruling("R_promissory_notes/rules-reference/3")
def test_a_note_returns_after_its_ability_has_been_resolved(
    registry: StaticDataRegistry,
) -> None:
    state = _note_state()
    state.systems["101"].space_units["p2"] = {"carrier": 1}
    _activate(state, "101")
    done, _implemented = promissory_play.play(state, registry, "p2", "red_cf")
    assert promissory_play.ceasefire_blocks(done, "p1")  # the effect exists...
    assert "red_cf" in done.players["p1"].private.promissory_notes  # ...and only then returned


@ruling("R_promissory_notes/rules-reference/4")
def test_a_returned_note_can_be_given_again_in_a_later_transaction(
    registry: StaticDataRegistry,
) -> None:
    state = _note_state()
    state.systems["101"].space_units["p2"] = {"carrier": 1}
    _activate(state, "101")
    played, _implemented = promissory_play.play(state, registry, "p2", "red_cf")
    assert "red_cf" in played.players["p1"].private.promissory_notes
    grid = _adjacent(played)
    done = transaction.resolve_transaction(
        played, grid, "p2", TransactionSide(promissory_note="red_cf"), TransactionSide()
    )
    assert "red_cf" in done.players["p2"].private.promissory_notes


@ruling("R_promissory_notes/rules-reference/4.1")
def test_a_note_in_hand_is_not_subject_to_its_own_return_condition() -> None:
    state = _note_state()
    state.players["p1"].private.promissory_notes = ["red_sftt"]
    state.systems["101"].planet_units["pl"] = {"p1": {"infantry": 1}}
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    triggers.fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert "red_sftt" in state.players["p1"].private.promissory_notes
    assert state.players["p2"].promissory_notes_in_play == []


@ruling("R_promissory_notes/rules-reference/5")
def test_one_note_per_transaction_even_when_it_belongs_to_another_player() -> None:
    state = agenda_state()
    state.players["p2"].private.promissory_notes = ["red_cf", "blue_ps"]
    # p2 trades a note that originally belonged to p1: a single note changes hands.
    done = transaction.resolve_transaction(
        state, tx_grid(), "p3", TransactionSide(promissory_note="red_cf"),
        TransactionSide(), "p2",
    )
    assert done.players["p3"].private.promissory_notes == ["red_cf"]
    assert done.players["p2"].private.promissory_notes == ["blue_ps"]
    # A second note in the same agenda against the same player would need another transaction.
    with pytest.raises(ValueError, match="during this agenda"):
        transaction.resolve_transaction(
            done, tx_grid(), "p3", TransactionSide(promissory_note="blue_ps"),
            TransactionSide(), "p2",
        )


@ruling("R_promissory_notes/rules-reference/5.1")
def test_a_note_in_the_play_area_cannot_be_traded() -> None:
    state = tx_state()
    state.players["p1"].private.promissory_notes = []
    state.players["p1"].promissory_notes_in_play = ["red_ceasefire"]
    with pytest.raises(ValueError, match="play area"):
        transaction.resolve_transaction(
            state, tx_grid(), "p2", TransactionSide(promissory_note="red_ceasefire"),
            TransactionSide(),
        )


@ruling("R_promissory_notes/rules-reference/6")
def test_other_players_hands_of_notes_are_hidden() -> None:
    state = _note_state()
    state.players["p1"].private.promissory_notes = ["blue_ps"]
    projected = visibility.project_for_viewer(state, "p1")
    assert projected.players["p1"].private.promissory_notes == ["blue_ps"]
    assert projected.players["p2"].private.promissory_notes == []
    assert projected.players["p2"].hidden_card_counts["promissory_notes"] == 1


@ruling(
    "R_promissory_notes/rules-reference/7",
    "R_promissory_notes/rules-reference/7.1",
)
def test_elimination_boxes_the_players_notes_and_returns_other_players_notes(
    registry: StaticDataRegistry,
) -> None:
    state = elim_state()
    state.players["p1"].private.promissory_notes = ["red_ta", "blue_cf"]
    state.players["p2"].private.promissory_notes = ["red_cf"]
    state.players["p3"].promissory_notes_in_play = ["red_sftt"]
    elimination.eliminate(state, registry, "p1")
    assert "p1" not in state.players
    # p2's own note came back to p2; p1's note left the game.
    assert state.players["p2"].private.promissory_notes == ["blue_cf"]
    # Notes matching the eliminated player leave the play area too.
    assert state.players["p3"].promissory_notes_in_play == []


@ruling("R_promissory_notes/notes/1")
def test_the_number_of_notes_in_a_hand_is_public() -> None:
    state = _note_state()
    state.players["p2"].private.promissory_notes = ["red_cf", "blue_ps"]
    projected = visibility.project_for_viewer(state, "p1")
    assert projected.players["p2"].hidden_card_counts["promissory_notes"] == 2


@ruling("R_promissory_notes/notes/3")
def test_the_traded_note_itself_stays_hidden_from_the_table() -> None:
    state = tx_state()
    state.players["p1"].private.promissory_notes = []
    done = transaction.resolve_transaction(
        state, tx_grid(), "p2", TransactionSide(), TransactionSide(promissory_note="blue_ps")
    )
    assert done.last_transaction == ["p1", "p2"]  # players only, no note id
    # The trade itself is public (notes/3.1); the note's id never enters the chronicle.
    assert set(done.chronicle.deals[-1]) == {
        "round", "a", "b", "a_gave", "b_gave", "note"
    }
    projected = visibility.project_for_viewer(done, "p3")
    assert projected.players["p1"].private.promissory_notes == []
    assert projected.players["p1"].hidden_card_counts["promissory_notes"] == 1


@ruling("R_promissory_notes/notes/3.2")
def test_alliance_and_support_are_placed_in_play_immediately(
    registry: StaticDataRegistry,
) -> None:
    state = _note_state()
    for note in ("red_an", "red_sftt"):
        state.players["p1"].private.promissory_notes = [note]
        state.players["p2"].private.promissory_notes = []
        state.players["p2"].promissory_notes_in_play = []
        promissory_notes.transfer(state, "p1", "p2", note)
        assert state.players["p2"].promissory_notes_in_play == [note]
        assert note not in state.players["p2"].private.promissory_notes
        template = promissory_play.resolve(state, registry, note)[0]
        assert promissory_play.note_def(registry, template).play_immediately


@ruling("R_promissory_notes/notes/4")
def test_a_note_received_during_its_window_may_be_played_immediately(
    registry: StaticDataRegistry,
) -> None:
    state = _note_state()
    state.players["p1"].private.promissory_notes = ["red_ta"]
    state.players["p2"].private.promissory_notes = []
    state.players["p1"].commodities = 3
    economy.replenish_commodities(state, "p1")  # the Trade Agreement window is open now
    promissory_notes.transfer(state, "p1", "p2", "red_ta")  # received inside the window
    assert _rows(state, registry, "p2")["red_ta"]["playable"] is True
    before = state.players["p2"].trade_goods
    done, _implemented = promissory_play.play(state, registry, "p2", "red_ta")
    assert done.players["p1"].commodities == 0
    assert done.players["p2"].trade_goods == before + 4  # all of p1's commodities became TG


@ruling("R_promissory_notes/notes/5")
def test_returning_a_note_to_its_owner_is_not_a_transaction(
    registry: StaticDataRegistry,
) -> None:
    state = _note_state()
    state.systems["101"].space_units["p2"] = {"carrier": 1}
    _activate(state, "101")
    grid = HexGrid()
    grid.place_system("101", "20")
    grid.build_edges()
    assert not transaction.reachable(state, grid, "p1", "p2")  # not neighbours
    done, _implemented = promissory_play.play(state, registry, "p2", "red_cf")
    assert "red_cf" in done.players["p1"].private.promissory_notes  # returned regardless
    assert done.players["p2"].transacted_with == []  # not a transaction


# ========================================================================= reinforcements (3)


@ruling("R_reinforcements/rules-reference/1")
def test_components_in_the_reinforcements_are_limited() -> None:
    state = tx_state()
    state.systems["000"].space_units["p1"] = {}
    full = production.reinforcements_left(state, "p1", "carrier")
    assert full == 4  # the plastic limit from the data
    state.systems["000"].space_units["p1"] = {"carrier": 3}
    assert production.reinforcements_left(state, "p1", "carrier") == 1
    state.systems["000"].space_units["p1"] = {"carrier": 4}
    assert production.reinforcements_left(state, "p1", "carrier") == 0
    # Fighters and infantry are substitute tokens - never limited.
    assert production.reinforcements_left(state, "p1", "fighter") is None
    assert production.reinforcements_left(state, "p1", "infantry") is None


@ruling("R_reinforcements/notes/1")
def test_an_empty_reinforcement_may_be_taken_from_a_system_without_your_token() -> None:
    state = tx_state()
    state.systems["000"].command_tokens = ["p1"]
    state.systems["202"] = SystemState(
        position="202", system_id="20", space_units={"p1": {"carrier": 4}}
    )
    assert production.reinforcements_left(state, "p1", "carrier") == 0
    assert board_reinforcements.board_sources(state, "p1", "carrier") == ["202|space"]
    assert board_reinforcements.can_place(state, "p1", "carrier")
    # A system with the player's command token is not a legal source...
    state.systems["000"].space_units["p1"] = {"carrier": 1}
    with pytest.raises(ValueError, match="command token"):
        board_reinforcements.take_from_board(state, "p1", "carrier", "000|space")
    # ...but the unit on the board can be picked up into the reinforcements.
    state.systems["000"].space_units["p1"] = {}
    board_reinforcements.take_from_board(state, "p1", "carrier", "202|space")
    assert production.reinforcements_left(state, "p1", "carrier") == 1


@ruling("R_reinforcements/notes/2")
def test_command_tokens_are_not_part_of_the_reinforcements() -> None:
    state = tx_state()
    state.systems["000"].space_units["p1"] = {}
    before = production.reinforcements_left(state, "p1", "carrier")
    state.players["p1"].fleet_cc = 16  # every command token on the command sheet
    state.players["p1"].tactical_cc = 16
    state.players["p1"].strategic_cc = 16
    assert production.reinforcements_left(state, "p1", "carrier") == before
    assert not board_reinforcements.needs_board_source(state, "p1", "carrier")
