"""Strict-xfail tests for the finds of T-0912 (report: docs/audit/hidden_bugs/REPORT.md).

Numbering matches the report. C-2/C-3 are additional gates of the Mirror
Computing family already in the 2026-12-24 backlog (QUEUE.md) - listed there as
known, not counted as new finds; they carry tests here because the gates are
backend Python like the rest of the hunt.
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


# --- C-1: breakthrough unit variants keep their stats only in combat -------------------------
# Central: combat.player_variant (src/core/combat.py:154-162) resolves the player's
# variant with breakthrough_unlocked/flipped. Second calculations resolve without
# the flags, so a Corsair (Mentak breakthrough cruiser, capacity 2 on its card,
# assets/data/breakthroughs/te_breakthroughs.json:196 and
# assets/data/units/te_units.json:345) counts as the Cruiser II under it
# (capacity 1). Asserted through capacity_report - the move/capacity check a
# real move goes through, with state and player - so a fix at any of the
# flag-dropping sites turns this green.
@pytest.mark.xfail(
    strict=True,
    reason="C-1: capacity_report resolves the cruiser variant without the "
    "breakthrough flags (src/core/capacity.py:104 via _ship_capacity_total), "
    "so a Corsair with 2 infantry of cargo reports excess capacity; "
    "combat.player_variant is correct",
)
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


# --- C-2: Enigmatic Device playability gate counts a Mirror trade good as 1 -------------------
# Ruling: Mirror Computing text (assets technologies mc) "each trade good is worth
# 2 resources or influence instead of 1"; payment.trade_good_value is the central
# value (src/core/payment.py:81-89). The gate adds the raw count instead.
@pytest.mark.xfail(
    strict=True,
    reason="C-2 (Mirror family, known backlog): frontier_cards.can_pay "
    "(src/core/hooks/frontier_cards.py:52) adds affordable_trade_goods without "
    "trade_good_value, so 3 ready resources + 2 TG reads 5 < 6 although the "
    "research payment itself would accept 3 + 2*2 = 7",
)
def test_enigmatic_device_gate_counts_mirror_trade_goods_at_two() -> None:
    # industrilex = 2 resources, abaddon = 1 resource (ready_planet_values).
    state = _mirror_state(("industrex", "abaddon"), trade_goods=2)
    assert payment.trade_good_value(state, "p1") == 2  # central value, control
    assert sum(payment.ready_planet_values(state, REGISTRY, "p1", "resources").values()) == 3
    assert frontier_cards.can_pay(state, REGISTRY, "p1") is True


# --- C-3: Reveal Prototype gate counts a Mirror trade good as 1 -------------------------------
@pytest.mark.xfail(
    strict=True,
    reason="C-3 (Mirror family, known backlog): reactions_combat._can_pay "
    "(src/core/hooks/reactions_combat.py:713) has the same missing "
    "trade_good_value factor, so 2 ready resources + 1 TG reads 3 < 4 although "
    "the research payment would accept 2 + 1*2 = 4",
)
def test_reveal_prototype_gate_counts_mirror_trade_goods_at_two() -> None:
    state = _mirror_state(("industrex",), trade_goods=1)  # industrilex = 2 resources
    assert payment.trade_good_value(state, "p1") == 2
    assert _reveal_can_pay(state, REGISTRY, "p1") is True


# --- D-1 (PAX): queue_notes reserves the first giveable note for earlier receivers -------------
# agenda_tally.queue_notes (src/core/agenda_tally.py:450-457) schedules receivers
# before any answer, discarding options[0] per receiver. The fresh form
# (note_choice, agenda_tally.py:418) then lets the giver choose any giveable note,
# so a later receiver whose only giveable note was reserved for an earlier one is
# never scheduled - although after the earlier answer that note is still there.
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


@pytest.mark.xfail(
    strict=True,
    reason="D-1 (PAX): queue_notes reserves red_cf for p3 (options[0]) and drops "
    "p2, whose only giveable note is red_cf; when p1 then legally gives grn_an "
    "to p3, red_cf is still in hand but p2 is never offered it "
    "(src/core/agenda_tally.py:450-457)",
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
        assert effect.data["queue"] == ["p3", "p2"]  # both receivers scheduled
        first = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", first.id, {"note": "grn_an"})
        assert state.players["p3"].private.promissory_notes == ["grn_an"]
        second = state.pending_offers[0]
        state = triggers.accept_offer(state, "p1", second.id, {"note": "red_cf"})
        assert state.players["p2"].private.promissory_notes == ["red_cf"]
