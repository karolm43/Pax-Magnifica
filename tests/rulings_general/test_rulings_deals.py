"""R_deals - binding deal terms on the transaction table (RULES.md 47.7, ``core.deals``).

Faction terms through their own tests: Slumberstate Computing sleeper (``test_titans.py``),
Creuss IFF via the API (``test_flows_ghost.py``). Statuses without a test:
``tests/rulings_status.json``.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

import pytest

from src.core import deals, economy, rules_hooks, transaction_table
from src.core.game_state import ControlType, GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.transaction import TransactionSide, bot_accepts
from tests.rulings import ruling

GIFT = "test_gift"  # test-only term: the giver hands 1 trade good to the partner right now


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _gift_term(registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    rules_hooks.bind_registry(registry)

    def gift(
        state: GameState, _registry: Any, giver: str, partner: str, _term: Mapping[str, Any]
    ) -> GameState:
        if state.players[giver].trade_goods < 1:
            raise ValueError("No trade good to give.")
        new_state = state.clone()
        economy.give_to_player(new_state, giver, partner, trade_goods=1, cause="deal")
        return new_state

    rules_hooks.ensure_loaded()
    monkeypatch.setitem(deals._KINDS, GIFT, gift)
    yield


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.build_edges()
    return grid


def _state() -> GameState:
    """p1 (active) and p2 share a system (neighbors); p3 is far away."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            pid: PlayerState(player_id=pid, color=color, trade_goods=2)
            for pid, color in (("p1", "red"), ("p2", "green"), ("p3", "blue"))
        },
        systems={
            "000": SystemState(
                position="000", system_id="18",
                space_units={"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
            ),
        },
    )


def _gift() -> TransactionSide:
    return TransactionSide(deal_terms=({"kind": GIFT},))


def _agree(state: GameState, a: str, a_side: TransactionSide, b: str,
           b_side: TransactionSide) -> GameState:
    grid = _grid()
    state = transaction_table.open_table(state, a, b)
    state = transaction_table.set_side(state, grid, a, b, a_side)
    state = transaction_table.set_side(state, grid, b, a, b_side)
    state = transaction_table.set_ready(state, grid, a, b, True)
    return transaction_table.set_ready(state, grid, b, a, True)


@ruling("R_deals/rules-reference/1")
def test_umowa_bez_sasiedztwa_transakcja_tylko_z_sasiadem() -> None:
    """A deal works with anyone; a deal that includes a transaction needs neighbors."""
    state = _agree(_state(), "p1", _gift(), "p3", TransactionSide(debt_tokens=1))
    assert (state.players["p1"].trade_goods, state.players["p3"].trade_goods) == (1, 3)
    assert state.debt_tokens == {"p1": {"p3": 1}}  # p1 holds a debt token of p3
    table = transaction_table.open_table(_state(), "p1", "p3")
    with pytest.raises(ValueError, match="only debt tokens"):
        transaction_table.set_side(
            table, _grid(), "p1", "p3",
            TransactionSide(trade_goods=1, deal_terms=_gift().deal_terms),
        )
    # With a neighbor the deal may include a transaction (terms first, then the exchange).
    state = _agree(_state(), "p1", _gift(), "p2", TransactionSide(trade_goods=2))
    assert (state.players["p1"].trade_goods, state.players["p2"].trade_goods) == (3, 1)
    assert state.players["p1"].transacted_with == ["p2"]


@ruling("R_deals/rules-reference/3", "R_deals/notes/3")
def test_wiazace_warunki_wykonane_po_dwoch_ready() -> None:
    grid = _grid()
    state = transaction_table.open_table(_state(), "p1", "p3")
    state = transaction_table.set_side(state, grid, "p1", "p3", _gift())
    state = transaction_table.set_ready(state, grid, "p1", "p3", True)
    assert state.players["p3"].trade_goods == 2  # nothing until both Ready
    state = transaction_table.set_ready(state, grid, "p3", "p1", True)
    assert state.players["p3"].trade_goods == 3  # the player must adhere: performed by the engine
    assert state.transaction_tables == []


@ruling("R_deals/notes/1")
def test_tylko_to_co_gracz_moze_wykonac_bez_umowy() -> None:
    """A term must be performable right now even without the deal taking place: a trade good the
    giver would only receive in the same deal does not count; if it can no longer be performed
    at Ready, nothing happens."""
    state = _state()
    state.players["p1"].trade_goods = 0
    table = transaction_table.open_table(state, "p1", "p2")
    table = transaction_table.set_side(table, _grid(), "p2", "p1", TransactionSide(trade_goods=2))
    with pytest.raises(ValueError, match="No trade good"):
        transaction_table.set_side(table, _grid(), "p1", "p2", _gift())
    # Placed while possible, impossible at Ready -> the whole exchange is aborted.
    grid = _grid()
    state = transaction_table.open_table(_state(), "p1", "p3")
    state = transaction_table.set_side(state, grid, "p1", "p3", _gift())
    state = transaction_table.set_ready(state, grid, "p1", "p3", True)
    state.players["p1"].trade_goods = 0
    with pytest.raises(ValueError, match="No trade good"):
        transaction_table.set_ready(state, grid, "p3", "p1", True)


@ruling(
    "R_deals/rules-reference/2", "R_deals/rules-reference/4", "R_deals/notes/2",
    "R_deals/notes/2.2", "R_deals/notes/2.4", "R_deals/notes/2.5",
)
def test_niewiazace_warunki_poza_silnikiem() -> None:
    """Terms that cannot be resolved immediately are non-binding: the table refuses them (they
    stay table talk) - binding status follows from the terms themselves."""
    table = transaction_table.open_table(_state(), "p1", "p2")
    for kind, reason in deals.NON_BINDING.items():
        with pytest.raises(ValueError) as err:
            transaction_table.set_side(
                table, _grid(), "p1", "p2", TransactionSide(deal_terms=({"kind": kind},))
            )
        assert str(err.value) == reason
    assert "later votes" in deals.NON_BINDING["future"]
    assert "Space Cannon" in deals.NON_BINDING["future"]
    assert "after dice" in deals.NON_BINDING["future"]
    with pytest.raises(ValueError, match="Unknown deal term"):
        transaction_table.set_side(
            table, _grid(), "p1", "p2", TransactionSide(deal_terms=({"kind": "promise"},))
        )
    assert {"promissory", "sleeper"} <= set(deals.term_kinds())


@ruling("R_deals/rules-reference/3.1")
def test_karta_akcji_nie_moze_byc_czescia_wiazacej_umowy() -> None:
    table = transaction_table.open_table(_state(), "p1", "p2")
    with pytest.raises(ValueError, match="action card"):
        transaction_table.set_side(
            table, _grid(), "p1", "p2",
            TransactionSide(deal_terms=({"kind": "action_card", "card": "sabotage"},)),
        )


@ruling("F_mentak/pillage/6.1")
def test_rezygnacja_z_pillage_przed_transakcja_niewiazaca() -> None:
    table = transaction_table.open_table(_state(), "p1", "p2")
    with pytest.raises(ValueError, match="Pillage"):
        transaction_table.set_side(
            table, _grid(), "p1", "p2", TransactionSide(deal_terms=({"kind": "pillage_waiver"},))
        )


@ruling("R_movement/notes/7")
def test_umowa_nie_daje_przelotu_przez_cudze_statki() -> None:
    table = transaction_table.open_table(_state(), "p1", "p2")
    with pytest.raises(ValueError, match="move through a system"):
        transaction_table.set_side(
            table, _grid(), "p2", "p1",
            TransactionSide(deal_terms=({"kind": "passage", "position": "000"},)),
        )


@ruling("R_deals/notes/2.1", "F_jol_nar/research-agreement/3")
def test_notka_przed_wymiana_niewiazaca() -> None:
    """A deal about how / when a note will be played, before it is exchanged, is non-binding
    (Research Agreement is still in the Jol-Nar hand); a note cannot be both given and played."""
    state = _state()
    state.players["p2"].faction = "jolnar"
    state.players["p2"].private.promissory_notes = ["ra"]
    table = transaction_table.open_table(state, "p1", "p2")
    term = {"kind": deals.PROMISSORY, "note": "ra"}
    with pytest.raises(ValueError, match="non-binding"):
        transaction_table.set_side(table, _grid(), "p1", "p2",
                                   TransactionSide(deal_terms=(term,)))
    with pytest.raises(ValueError, match="both give away and play"):
        transaction_table.set_side(
            table, _grid(), "p2", "p1",
            TransactionSide(promissory_note="ra", deal_terms=(term,)),
        )


def test_bot_nie_zobowiazuje_sie_do_warunkow() -> None:
    """⚠️ ASSUMPTION (RULES.md 47.7): a bot never commits to perform a deal term (AI layer later);
    a term it receives counts like a promissory note."""
    assert not bot_accepts(TransactionSide(trade_goods=5), _gift())
    assert bot_accepts(_gift(), TransactionSide(trade_goods=2))
    state = _state()
    state.players["p3"].control_type = ControlType.BOT
    grid = _grid()
    state = transaction_table.open_table(state, "p1", "p3")
    state = transaction_table.set_side(state, grid, "p3", "p1", _gift())  # (God-Mode-ish setup)
    state = transaction_table.set_ready(state, grid, "p1", "p3", True)
    assert transaction_table.find_table(state, "p1", "p3") is not None  # bot did not accept


def test_edytor_umowy_proponuje_tylko_wykonalne_notki(monkeypatch: pytest.MonkeyPatch) -> None:
    """Deal-term editor (RULES.md 47.7): a note in hand is offered only when it passes the dry
    run right now (R_deals notes 1 / 3.1); a blocked note is not listed."""
    from src.core import promissory_play

    state = _state()
    state.players["p1"].private.promissory_notes = ["ok_note", "blocked_note"]

    def fake_play(st: GameState, _reg: Any, pid: str, note: str, _params: Any) -> Any:
        if note == "blocked_note":
            raise ValueError("Not now.")
        return st.clone(), True

    monkeypatch.setattr(promissory_play, "play", fake_play)
    offers = [o for o in deals.term_offers(state, "p1", "p2") if o["kind"] == deals.PROMISSORY]
    assert [o["term"] for o in offers] == [{"kind": deals.PROMISSORY, "note": "ok_note"}]
    assert offers[0]["label"].startswith("Play ") and offers[0]["ref"] == ["promissory", "ok_note"]
    assert deals.term_offers(state, "p1", "nobody") == []


# ------------------------------------------------- decision-moment terms (notes 3.2, 3.4)


def _cannon_state(registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch) -> GameState:
    """Space Cannon Offense in 000: p2 (PDS) decides now; p1 (active, ships) is the target."""
    from src.core import board_graph, space_cannon
    from tests import test_space_cannon as sc

    grid = sc._grid()
    monkeypatch.setattr(board_graph, "bound_grid", lambda: grid)
    state = sc._state(pds={"p2": 1}, ships={"p1": {"destroyer": 1}})
    opened = space_cannon.open_offense(state, grid, registry)
    assert opened.pending_window is not None and opened.pending_window.current_responder == "p2"
    return opened


def _agree_terms(state: GameState, giver: str, term: dict[str, Any], partner: str) -> GameState:
    return _agree(state, giver, TransactionSide(deal_terms=(term,)), partner,
                  TransactionSide(debt_tokens=0))


@ruling("R_deals/notes/3.2")
def test_space_cannon_deal_binding_at_the_decision(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not using Space Cannon, agreed at the moment the player decides, is binding: the engine
    makes the decision for them on agreement."""
    from src.core import space_cannon

    state = _cannon_state(registry, monkeypatch)
    offers = [o for o in deals.term_offers(state, "p2", "p1") if o["kind"] == "space_cannon"]
    assert [o["term"] for o in offers] == [
        {"kind": "space_cannon", "fire": False},
        {"kind": "space_cannon", "fire": True, "target": "p1"},
    ]
    after = _agree(state, "p2", TransactionSide(deal_terms=({"kind": "space_cannon",
                                                              "fire": False},)),
                   "p1", TransactionSide(debt_tokens=1))
    log = space_cannon.read_log(after)
    assert log and log[-1]["roller"] == "p2" and log[-1]["passed"] is True
    assert after.debt_tokens == {"p2": {"p1": 1}}  # the exchange happened after the term
    # Firing at the agreed target is performed the same way (dice by the engine).
    fired = _agree(state, "p2", TransactionSide(deal_terms=({"kind": "space_cannon", "fire": True,
                                                              "target": "p1"},)),
                   "p1", TransactionSide(debt_tokens=1))
    entry = space_cannon.read_log(fired)[-1]
    assert entry["roller"] == "p2" and entry["target"] == "p1" and entry["passed"] is False


@ruling("R_deals/notes/2.2")
def test_space_cannon_deal_before_the_decision_refused(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Before the decision (no Space Cannon step, or not the giver's turn in it) the same deal is
    non-binding: the table refuses the term and the editor does not offer it."""
    table = transaction_table.open_table(_state(), "p1", "p2")
    with pytest.raises(ValueError, match="moment you decide"):
        transaction_table.set_side(table, _grid(), "p2", "p1", TransactionSide(
            deal_terms=({"kind": "space_cannon", "fire": False},)))
    assert not [o for o in deals.term_offers(_state(), "p2", "p1") if o["kind"] == "space_cannon"]
    state = _cannon_state(registry, monkeypatch)
    # p1 is not deciding: only p2 is the current responder.
    assert not [o for o in deals.term_offers(state, "p1", "p2") if o["kind"] == "space_cannon"]
    with pytest.raises(ValueError, match="not your Space Cannon decision"):
        deals.validate(state, "p1", "p2", [{"kind": "space_cannon", "fire": False}])
    # Two contradictory decisions cannot both be performed (the second one is no longer "now").
    with pytest.raises(ValueError, match="moment you decide|not your Space Cannon"):
        deals.validate(state, "p2", "p1", [{"kind": "space_cannon", "fire": False},
                                           {"kind": "space_cannon", "fire": True,
                                            "target": "p1"}])


def _vote_state(registry: StaticDataRegistry) -> tuple[GameState, str]:
    """A "For/Against" agenda revealed; p3 votes first (speaker p2)."""
    from src.core import agenda_phase
    from src.core.components import ComponentCategory
    from tests import test_agenda_phase as ag

    card = next(
        agenda_id
        for agenda_id, a in sorted(registry.catalog.all(ComponentCategory.AGENDA).items())
        if agenda_phase.classify_target(getattr(a, "target", None)) == "for_against"
    )
    state = agenda_phase.reveal_agenda(ag._state(registry, [card]), registry, "p2")
    assert agenda_phase.current_voter(state) == "p3"
    return state, card


@ruling("R_deals/notes/3.4")
def test_vote_deal_binding_when_about_to_vote(registry: StaticDataRegistry) -> None:
    """A deal to vote a certain way, made when the player is about to cast their votes, is
    binding: on agreement the engine casts them (all ready planets with influence)."""
    from src.core import agenda_phase

    state, card = _vote_state(registry)
    offers = [o for o in deals.term_offers(state, "p3", "p1") if o["kind"] == "vote"]
    labels = [o["label"] for o in offers]
    assert labels == ["Abstain from voting now", "Cast all your votes now for For",
                      "Cast all your votes now for Against"]
    term = {"kind": "vote", "agenda": card, "outcome_kind": "for_against", "outcome": "against"}
    assert term in [o["term"] for o in offers]
    ready = [row["planet"] for row in agenda_phase.voting_planets(state, registry, "p3")
             if not row["exhausted"] and int(row["influence"]) > 0]
    after = _agree_terms(state, "p3", term, "p1")
    assert after.agenda is not None
    vote = after.agenda.votes["p3"]
    assert vote.outcome == "against" and sorted(vote.planets) == sorted(ready)
    assert agenda_phase.current_voter(after) == "p1"
    # Abstaining is the same kind of decision.
    abstained = _agree_terms(state, "p3", {"kind": "vote", "agenda": card, "abstain": True}, "p1")
    assert abstained.agenda is not None and "p3" in abstained.agenda.abstained


@ruling("R_deals/notes/2.4")
def test_vote_deal_before_the_players_turn_refused(registry: StaticDataRegistry) -> None:
    """Not yet that player's opportunity to vote = non-binding: refused, not offered; a deal
    about another agenda never executes on this one."""
    state, card = _vote_state(registry)
    term = {"kind": "vote", "agenda": card, "outcome": "for"}
    assert not [o for o in deals.term_offers(state, "p1", "p3") if o["kind"] == "vote"]
    with pytest.raises(ValueError, match="about to cast them"):
        deals.validate(state, "p1", "p3", [term])
    with pytest.raises(ValueError, match="different agenda"):
        deals.validate(state, "p3", "p1", [{**term, "agenda": "some_other_agenda"}])
    with pytest.raises(ValueError, match="about to cast them"):
        deals.validate(_state(), "p3", "p1", [term])  # not even the agenda phase
