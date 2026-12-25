"""Regression tests for the finds of T-0912 (report: docs/audit/hidden_bugs/REPORT.md).

Numbering matches the report. C-1/C-2/C-3 and D-1 are fixed and are normal tests now.
"""

from __future__ import annotations

import pytest

from src.core import (
    agenda_tally,
    capacity,
    payment,
    triggers,
    variants,
)
from src.core.combat import player_variant
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    AgendaVote,
    ControlType,
    GameState,
    Phase,
    PlayerState,
    SystemState,
)
from src.core.hooks import frontier_cards
from src.core.hooks.reactions_combat import _can_pay as _reveal_can_pay
from src.core.registry import StaticDataRegistry
from tests.pax_kit import bound_registry

REGISTRY = StaticDataRegistry()


def _mirror_state(planet_ids: tuple[str, ...], trade_goods: int) -> GameState:
    """p1 (Mentak, Mirror Computing) owning the given ready planets."""
    return GameState(
        phase=Phase.ACTION,
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="mentak",
                trade_goods=trade_goods, technologies=["mc"],
            )
        },
        systems={
            "101": SystemState(
                position="101", system_id="18",
                planet_owners={planet: "p1" for planet in planet_ids},
            )
        },
    )


# --- C-1 (fixed by T-0914): breakthrough unit variants keep their stats only in combat ---------
# FIXED: capacity_report now resolves the player's variant through
# combat.player_variant / breakthrough_flags (src/core/combat.py), so a Corsair
# (Mentak breakthrough cruiser, capacity 2 on its card,
# assets/data/breakthroughs/te_breakthroughs.json:196 and
# assets/data/units/te_units.json:345) no longer counts as the Cruiser II under it
# (capacity 1). Asserted through capacity_report - the move/capacity check a
# real move goes through, with state and player. The full regression set is
# tests/test_breakthrough_units.py.
def test_corsair_capacity_ignores_breakthrough() -> None:
    player = PlayerState(
        player_id="p1", color="red", faction="mentak",
        technologies=["cr2"], breakthrough_unlocked=True,
    )
    variant = player_variant(REGISTRY, player, "cruiser")
    assert variant is not None and variant.id == "mentak_cruiser3"
    assert variant.capacity_value == 2  # the Corsair card's printed capacity
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={"p1": player},
        systems={
            "101": SystemState(
                position="101", system_id="35",
                space_units={"p1": {"cruiser": 1, "infantry": 2}},
            )
        },
    )
    report = capacity.capacity_report(state, REGISTRY, "101", "p1")
    assert report.general == 2
    assert report.excess == 0


# --- C-2 (fixed by T-0913): Enigmatic Device playability gate counts a Mirror trade good as 2 --
# Ruling: Mirror Computing text (assets technologies mc) "each trade good is worth
# 2 resources or influence instead of 1"; payment.trade_good_value is the central
# value (src/core/payment.py:81-89). The gate now multiplies by that value.
def test_enigmatic_device_gate_counts_mirror_trade_goods_at_two() -> None:
    # industrilex = 2 resources, abaddon = 1 resource (ready_planet_values).
    state = _mirror_state(("industrex", "abaddon"), trade_goods=2)
    assert payment.trade_good_value(state, "p1") == 2  # central value, control
    assert sum(payment.ready_planet_values(state, REGISTRY, "p1", "resources").values()) == 3
    assert frontier_cards.can_pay(state, REGISTRY, "p1") is True


# --- C-3 (fixed by T-0913): Reveal Prototype gate counts a Mirror trade good as 2 --------------
def test_reveal_prototype_gate_counts_mirror_trade_goods_at_two() -> None:
    state = _mirror_state(("industrex",), trade_goods=1)  # industrilex = 2 resources
    assert payment.trade_good_value(state, "p1") == 2
    assert _reveal_can_pay(state, REGISTRY, "p1") is True


# --- D-1 (PAX, fixed by T-0915): notes in card order, decided at each turn's hand ----------
# agenda_tally.queue_notes used to reserve each earlier receiver's first giveable note before
# any answer; now who still gets a note is read against the hand when it is their turn.
def _queue_state() -> GameState:
    return GameState(
        phase=Phase.AGENDA,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        agenda=AgendaPhaseState(
            agenda_id="secret",
            kind="player",
            outcomes=["p1", "p2"],
            vote_order=["p3", "p1", "p2"],
            step=AgendaStep.COUNTED,
            pending_outcome="p1",
            votes={
                "p3": AgendaVote(outcome="p1", votes=3),
                "p1": AgendaVote(outcome="p1", votes=5),
                "p2": AgendaVote(outcome="p2", votes=1),
            },
        ),
        players={
            "p1": PlayerState(player_id="p1", color="p1"),
            # Mahact's Hubris (src/core/hooks/factions/mahact.py:440-445): other
            # players cannot give the Mahact player an Alliance note.
            "p2": PlayerState(player_id="p2", color="p2", faction="mahact"),
            "p3": PlayerState(player_id="p3", color="p3"),
        },
    )


def test_second_receiver_not_dropped_by_first_receivers_reserved_note() -> None:
    state = _queue_state()
    # Hand order matters: red_cf first (Hubris blocks grn_an for p2 only).
    state.players["p1"].private.promissory_notes = ["red_cf", "grn_an"]
    pax_registry = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax_registry):
        agenda_tally.queue_notes(state, "seed_empire", "p1", ["p3", "p2"])
        effect = next(
            e for e in state.active_effects if e.key == agenda_tally.GIVE_NOTES_KEY
        )
        assert effect.data["queue"] == ["p3", "p2"]  # both receivers in card order
        first = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", first.id, {"note": "grn_an"})
        assert state.players["p3"].private.promissory_notes == ["grn_an"]
        second = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", second.id, {"note": "red_cf"})
        assert state.players["p2"].private.promissory_notes == ["red_cf"]
        assert not state.pending_offers


def test_three_receivers_fewer_notes_and_mahact_receiver_skip_in_card_order() -> None:
    state = _queue_state()
    state.seating_order = ["p1", "p2", "p3", "p4"]
    state.players["p4"] = PlayerState(player_id="p4", color="p4")
    state.players["p1"].private.promissory_notes = ["red_cf", "grn_an"]
    pax_registry = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax_registry):
        agenda_tally.queue_notes(state, "seed_empire", "p1", ["p3", "p2", "p4"])
        assert len(state.pending_offers) == 2  # at most one per note in hand
        first = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", first.id, {"note": "grn_an"})
        assert state.players["p3"].private.promissory_notes == ["grn_an"]
        # The next answer sees the hand as it is then: Mahact p2 can now take red_cf
        # (it is not an Alliance note), in card order before p4; no note is left for p4.
        second = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", second.id, {"note": "red_cf"})
    assert state.players["p2"].private.promissory_notes == ["red_cf"]
    assert not state.players["p4"].private.promissory_notes
    assert not state.pending_offers
    assert not [e for e in state.active_effects if e.key == agenda_tally.GIVE_NOTES_KEY]


def test_mahact_receiver_skipped_when_only_alliance_note_left() -> None:
    state = _queue_state()
    state.seating_order = ["p1", "p2", "p3", "p4"]
    state.players["p4"] = PlayerState(player_id="p4", color="p4")
    state.players["p1"].private.promissory_notes = ["grn_an", "red_cf"]  # Alliance first
    pax_registry = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax_registry):
        agenda_tally.queue_notes(state, "seed_empire", "p1", ["p3", "p2", "p4"])
        first = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", first.id, {"note": "red_cf"})
        assert state.players["p3"].private.promissory_notes == ["red_cf"]
        # Only the Alliance note is left: Mahact p2 is skipped, p4 gets it in card order.
        second = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", second.id, {"note": "grn_an"})
    assert not state.players["p2"].private.promissory_notes
    assert state.players["p4"].private.promissory_notes == ["grn_an"]
    assert not state.pending_offers
    assert not [e for e in state.active_effects if e.key == agenda_tally.GIVE_NOTES_KEY]


@pytest.mark.parametrize("control_type", [ControlType.HUMAN, ControlType.BOT])
def test_leftover_note_offer_is_dropped_and_queue_ends(control_type: ControlType) -> None:
    """The second offer is left over once Mahact p2 cannot receive the remaining Alliance note:
    it must lapse (no question without a choice) and the note queue must be gone."""
    from src.core import offer_inputs, offers

    state = _queue_state()
    state.players["p1"].control_type = control_type
    state.players["p1"].private.promissory_notes = ["red_cf", "grn_an"]
    pax_registry = StaticDataRegistry(content_set=variants.PAX)
    with bound_registry(pax_registry):
        agenda_tally.queue_notes(state, "seed_empire", "p1", ["p3", "p2"])
        assert len(state.pending_offers) == 2  # one per note in hand
        # Nothing can be given now: the offer's form must be unanswerable, not an empty answer.
        probe = state.clone()
        probe.players["p1"].private.promissory_notes.clear()
        view = offers.offer_view(probe, pax_registry, probe.pending_offers[0])
        assert not offer_inputs.has_legal_answer(view["inputs"])
        first = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", first.id, {"note": "red_cf"})
    assert state.players["p3"].private.promissory_notes == ["red_cf"]
    assert not state.players["p2"].private.promissory_notes
    assert not state.pending_offers
    assert not [e for e in state.active_effects if e.key == agenda_tally.GIVE_NOTES_KEY]


def test_pax_affirmation_and_defense_note_forms_never_ask_without_a_choice() -> None:
    """T-0915 rework: both one-off PAX note offers return the unanswerable form when the giver
    has no note to give (never the answerable empty list)."""
    from src.core import offer_inputs
    from src.core.hooks import agendas_pax_4

    state = _queue_state()
    pax_registry = StaticDataRegistry(content_set=variants.PAX)
    for inputs in (
        agendas_pax_4._affirmation_note_inputs(state, pax_registry, "p1", {"receiver": "p3"}),
        agendas_pax_4._defense_note_choice_inputs(
            state, pax_registry, "p1", {"receiver": "p3"}
        ),
    ):
        assert inputs
        assert not offer_inputs.has_legal_answer(inputs)
