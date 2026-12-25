"""Plays during a protective pause are queued and resolve in rule order (RULES.md 54.17, T-0316).

Covers: queueing in the grouped combat round-start pause (active player first), the one-pending-
play-per-player rule with its private notice, WHEN before AFTER in the merged agenda pause
(Veto beating a rider queued by the speaker), a window that disappears returning the rest of the
queue to hand, privacy (projection + web-data), reserved-card exclusions (playability, hand
limit, transactions, Hold candidates), Sabotage answering a resolved queued card, ordering
helpers per phase, and the bot behaviour (queued card leaves legal plays, the seat passes).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from src.core import (
    action_cards,
    battle,
    board_graph,
    card_draw,
    card_hold,
    cooperative,
    hand_limit,
    offers,
    queued_plays,
    reaction_pause,
    rules_hooks,
    step_settle,
    transaction,
    visibility,
)
from src.core.activity import derive_activity
from src.core.game_state import (
    ControlType,
    DecksState,
    GameState,
    Phase,
    PlayerState,
    QueuedPlay,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed
from tests.test_reactions_combat import _state as _combat_state

RIDER_PARAMS = {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _grid() -> HexGrid:
    grid = HexGrid()
    tiles = (("000", "18"), ("101", "20"), ("102", "21"), ("103", "22"), ("104", "23"))
    for position, tile in tiles:
        grid.place_system(position, tile, anomalies=set())
    grid.build_edges()
    return grid


@pytest.fixture(autouse=True)
def _bind() -> None:
    board_graph.bind_grid_provider(lambda: _grid())


def _combat_pause(registry: StaticDataRegistry, **hands: list[str]) -> GameState:
    """Round-1 space combat paused before AFB (the grouped pause point, T-0312)."""
    state = _combat_state(
        {"destroyer": 2}, {"cruiser": 1},
        hand1=hands.get("hand1", ["mb1"]), hand2=hands.get("hand2", ["s_retreat1"]),
    )
    started = battle.start_combat(state, _grid(), registry)
    started.decks.action_card_deck = ["mb1", "sabo1", "s_retreat1"]  # Sabotage is possible (53.6)
    reaction_pause.sync(started, registry, now=100.0)
    assert started.reaction_pause is not None
    return started


def _end_pause(state: GameState, registry: StaticDataRegistry, now: float) -> GameState:
    """Let the open pause elapse and run the REAL settle path (T-0353/10).

    The release commit settles through ``step_settle.settle_step`` - the same drain the
    server runs - instead of hand-calling ``resolve_next`` + ``sync``.
    """
    before = state
    if state.reaction_pause is not None:
        state = reaction_pause.release(state, now=now)
    return step_settle.settle_step(
        state, registry, now, "reaction-pause:release", before=before
    )


def _release_hold(state: GameState, registry: StaticDataRegistry, now: float) -> GameState:
    """Expire the Sabotage hold and settle, exactly like the held-release route."""
    released = card_hold.release(state, registry, "p1", now=now)
    return step_settle.settle_step(
        released, registry, now, "action-card:held-release", before=state
    )


def _play(
    state: GameState, registry: StaticDataRegistry, pid: str, card: str, **params: object
) -> GameState:
    new, implemented = action_cards.play_action_card(state, registry, pid, card, params)
    assert implemented
    return new


def test_combat_pause_resolves_active_player_first_with_a_pause_between(
    registry: StaticDataRegistry,
) -> None:
    """Defender queues Skilled Retreat first, attacker Morale Boost second - in the SAME pause.

    Rule order (action phase: initiative from the active player) resolves Morale Boost first.
    Its resolution waits in the Sabotage hold (the defender's hand count is public, T-0353/3):
    NO new pause opens during the hold (T-0353/5); when the hold releases and the effect
    lands, a fresh pause opens before the retreat resolves and ends the combat in a draw.
    """
    state = _combat_pause(registry)

    state = _play(state, registry, "p2", "s_retreat1", destination="101")  # defender clicks first
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]
    assert "s_retreat1" in state.players["p2"].private.action_cards  # still in hand (reserved)
    assert state.active_combat is not None and state.active_combat.step.value == "AFB"

    state = _play(state, registry, "p1", "mb1")
    assert {q.item_id for q in state.queued_plays} == {"mb1", "s_retreat1"}

    state = _end_pause(state, registry, now=120.0)
    # Morale Boost (active player) resolved FIRST despite being queued second - into the hold.
    assert state.held_play is not None and state.held_play.card_id == "mb1"
    assert state.reaction_pause is None  # no new pause while the hold stands (T-0353/5)
    assert "action_cards:mb1" not in {e.key for e in state.active_effects}  # effect not landed
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]  # still pending

    state = _release_hold(state, registry, now=146.0)
    # The effect landed; THEN the new pause opened - before the retreat resolves.
    assert "action_cards:mb1" in {e.key for e in state.active_effects}
    assert state.decks.action_card_discard == ["mb1"]
    assert state.reaction_pause is not None  # a fresh pause for the same window
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]  # still pending
    assert state.active_combat is not None and state.active_combat.step.value == "AFB"

    state = _end_pause(state, registry, now=171.0)
    assert state.queued_plays == []
    assert state.decks.action_card_discard == ["mb1", "s_retreat1"]
    assert state.systems["101"].space_units["p2"] == {"cruiser": 1}
    assert state.active_combat is not None and state.active_combat.outcome == "draw"


def test_second_play_in_the_same_pause_is_refused_without_a_commit(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 3/blocker 2: one pending queued play per player (A6, 2026-12-11).

    The second play raises ``ValueError`` (HTTP 422, no commit, no state change) carrying the
    notice text; the card stays in hand. Only after the first play resolved (and a new pause
    opened) can the player queue the second card.
    """
    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p1": ["lead_rider", "imp_rider"], "p3": ["salvage"]},
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None

    state = _play(state, registry, "p1", "lead_rider", **RIDER_PARAMS)
    assert [q.item_id for q in state.queued_plays] == ["lead_rider"]

    with pytest.raises(ValueError, match="not queued"):
        _play(state, registry, "p1", "imp_rider", **RIDER_PARAMS)
    assert [q.item_id for q in state.queued_plays] == ["lead_rider"]  # unchanged, no commit
    assert "imp_rider" in state.players["p1"].private.action_cards  # stays in hand

    state = _end_pause(state, registry, now=120.0)
    assert state.decks.action_card_discard == ["lead_rider"]  # the first rider resolved
    assert state.reaction_pause is not None  # fresh pause: the player may queue the second card

    state = _play(state, registry, "p1", "imp_rider", **RIDER_PARAMS)
    assert [q.item_id for q in state.queued_plays] == ["imp_rider"]
    state = _end_pause(state, registry, now=145.0)
    # p3 holds a card and there is a discard pile now, so this one waits for a Sabotage first.
    assert state.held_play is not None and state.held_play.card_id == "imp_rider"
    state = _release_hold(state, registry, now=170.0)
    assert state.decks.action_card_discard == ["lead_rider", "imp_rider"]


def test_agenda_when_play_resolves_before_an_afterspeaker_rider(
    registry: StaticDataRegistry,
) -> None:
    """Moment priority beats phase order: the speaker's AFTER rider queued first still waits
    behind a later player's WHEN Veto. The Veto replaces the agenda, so the rider's window is
    gone and the rider returns to hand with a notice (the rest of the queue goes with it).
    """
    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p2": ["lead_rider"], "p1": ["veto"]},
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    assert state.speaker_id == "p2"  # speaker resolves FIRST in the agenda phase ...

    state = _play(state, registry, "p2", "lead_rider", **RIDER_PARAMS)  # speaker, AFTER card
    state = _play(state, registry, "p1", "veto")  # WHEN card by the last player in speaker order

    state = _end_pause(state, registry, now=120.0)
    assert state.decks.action_card_discard == ["veto"]  # WHEN resolved first
    assert state.agenda is not None and state.agenda.agenda_id == DIRECTIVE
    assert "lead_rider" in state.players["p2"].private.action_cards  # returned to hand
    assert state.queued_plays == []
    notices = state.players["p2"].private.reaction_prefs.notices
    assert any("returned to your hand" in notice.reason for notice in notices)


def test_faction_component_use_in_the_pause_is_queued(registry: StaticDataRegistry) -> None:
    """A faction component used "during" the pause window (Quash, WHEN an agenda is revealed)
    is validated, then QUEUED like a card: no token spent and no agenda discarded until the
    pause ends and the queue resolves it."""
    from src.core import faction_components

    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p3": ["salvage"]},
    )
    state.players["p1"].faction = "xxcha"  # Quash belongs to the Xxcha
    assert state.players["p1"].strategic_cc >= 1
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    tokens_before = state.players["p1"].strategic_cc

    state, implemented = faction_components.play(state, registry, "p1", "ability", "quash")
    assert implemented
    assert [(q.kind, q.item_id) for q in state.queued_plays] == [("component", "ability:quash")]
    # The entry carries Quash's OWN moment (WHEN, from its catalog timing spec), not the
    # agenda pause's AFTER moment.
    assert state.queued_plays[0].moment == "when"
    assert state.agenda is not None and state.agenda.agenda_id == LAW  # nothing discarded yet
    assert state.players["p1"].strategic_cc == tokens_before  # cost not paid yet

    state = _end_pause(state, registry, now=120.0)
    assert state.queued_plays == []
    assert state.agenda is not None and state.agenda.agenda_id == DIRECTIVE  # Quash resolved
    assert state.players["p1"].strategic_cc == tokens_before - 1


def test_component_deal_queued_resolved_and_taken_back_notes(
    registry: StaticDataRegistry,
) -> None:
    """T-0926: a component deal accepted during a pause queues without a use note; its
    resolution notes the play once (the hook's own note + ``queued_played``); a taken-back
    play leaves no note behind."""
    rules_hooks.bind_registry(registry)
    state = _combat_state({"cruiser": 1}, {"cruiser": 1}, hand1=[], hand2=[])
    state.players["p1"].faction = "sol"
    state.players["p2"].faction = "sol"
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="nomad")
    state.seating_order = ["p1", "p2", "p3"]
    state.players["p3"].leader_states = {"nomadagentthundarian": "unlocked"}
    state.decks = DecksState(action_card_deck=[])
    started = battle.start_combat(state, _grid(), registry)
    rolled = battle.roll_round(started, _grid(), registry)
    watched = cooperative.set_watch(rolled, "p3", "combat")
    reaction_pause.sync(watched, registry, now=100.0)
    assert watched.reaction_pause is not None and watched.reaction_pause.eligible == ["p3"]

    grid = grid_from_state(watched, registry)
    row = next(
        r for r in cooperative.available(watched, registry, grid, "p1")
        if r["source"] == "leaders:nomadagentthundarian"
    )
    asked = cooperative.request(watched, registry, grid, "p1", row["id"], now=105.0)
    offer = cooperative.deals(asked)[0][0]
    assert offer.player_id == "p3"
    accepted = offers.accept(
        asked, grid_from_state(asked, registry), registry, "p3", offer.id, {}
    )
    assert [(q.kind, q.item_id, q.player_id) for q in accepted.queued_plays] == [
        ("component", "leader:nomadagentthundarian", "p3")
    ]
    accept_entry = derive_activity(f"offer:accept:{offer.id}", asked, accepted)
    assert accept_entry is not None
    assert [f.value for f in accept_entry.facts if f.type == "ability_used"] == []
    assert not [
        n for n in accepted.ability_notes
        if n.get("component") == "leaders:nomadagentthundarian"
    ]

    taken_back = queued_plays.take_back(accepted, "p3")
    assert taken_back.queued_plays == []
    assert not [
        n for n in taken_back.ability_notes
        if n.get("component") == "leaders:nomadagentthundarian"
    ]
    taken_entry = derive_activity("reaction-pause:take-back", accepted, taken_back)
    assert taken_entry is None or not [
        f for f in taken_entry.facts if f.type in ("ability_used", "queued_played")
    ]

    settled = _end_pause(accepted, registry, now=120.0)
    assert settled.queued_plays == []
    entry = derive_activity("reaction-pause:release", accepted, settled)
    assert entry is not None
    used = [(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "ability_used"]
    assert used == [
        ("p3", "leaders:nomadagentthundarian", "combat dice rolled again in system 000")
    ]
    queued = [(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "queued_played"]
    assert queued == [("p3", "leader:nomadagentthundarian", "component")]


def test_quick_close_cannot_strand_the_rest_of_the_queue(
    registry: StaticDataRegistry,
) -> None:
    """Regression (reviewer T-0316 attempt 2): solo, the re-pause
    after Morale Boost closes inside the same settle - Skilled Retreat must still resolve
    in that settle, never stranded behind the AFB roll its pause was protecting."""
    state = _combat_state({"destroyer": 2}, {"cruiser": 1}, hand1=["mb1"], hand2=["s_retreat1"])
    started = battle.start_combat(state, _grid(), registry)
    started.decks.action_card_deck = ["mb1", "sabo1", "s_retreat1"]
    reaction_pause.sync(started, registry, now=100.0)
    assert started.reaction_pause is not None

    state = _play(started, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")
    assert len(state.queued_plays) == 2
    # Attempt 2/blocker 1: each queue ANSWERED the pause, so the second queue already
    # closed it - no release step remains, the settle drains directly.
    assert state.reaction_pause is None
    state.players["p2"].control_type = ControlType.BOT  # one person left: nobody to wait for

    settled = step_settle.settle_step(state, registry, 105.0, "reaction-pause:release")
    # BOTH plays resolved inside the one settle, in rule order...
    assert settled.queued_plays == []
    assert settled.decks.action_card_discard == ["mb1", "s_retreat1"]
    assert settled.systems["101"].space_units["p2"] == {"cruiser": 1}
    assert settled.active_combat is not None and settled.active_combat.outcome == "draw"
    # ...so the protected AFB step can no longer run ahead of the retreat.
    with pytest.raises(ValueError):
        battle.resolve_afb(settled, _grid(), registry)


def test_interleave_one_play_per_player_per_pass(registry: StaticDataRegistry) -> None:
    """R_abilities interleave (ticket step 7): Alice (speaker, first) tries two plays in the
    first pause - the second is refused with a notice; Bob and Cheng queue one each. Resolution:
    Alice#1, Bob#1, Cheng#1. Alice queues #2 only in a later pause, and it resolves LAST."""
    state = _revealed(
        registry, [LAW, DIRECTIVE],
        {"p2": ["lead_rider", "lead_rider"], "p3": ["imp_rider"], "p1": ["sanction"]},
    )
    # Riders block their voter; a fourth voter who never acts keeps the agenda window open
    # through all four resolutions (else the third rider would end the voting).
    from src.core.game_state import PlayerState

    state.players["p4"] = PlayerState(player_id="p4", color="p4")
    state.seating_order = [*state.seating_order, "p4"]
    assert state.agenda is not None
    state.agenda.vote_order = [*state.agenda.vote_order, "p4"]
    state.decks.action_card_discard = ["sabo1", "sabo2", "sabo3", "sabo4"]  # no Sabotage holds
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    # Agenda resolution order from the speaker p2: [p2 (Alice), p3 (Bob), p1 (Cheng)].

    state = _play(state, registry, "p2", "lead_rider", **RIDER_PARAMS)  # Alice #1
    with pytest.raises(ValueError, match="not queued"):
        _play(state, registry, "p2", "lead_rider", **RIDER_PARAMS)  # Alice tries #2 now
    assert [q.item_id for q in state.queued_plays] == ["lead_rider"]
    assert state.players["p2"].private.action_cards == ["lead_rider", "lead_rider"]  # both stay
    state = _play(state, registry, "p3", "imp_rider", outcome="for")  # Bob #1
    state = _play(state, registry, "p1", "sanction", outcome="for")  # Cheng #1
    assert len(state.queued_plays) == 3

    def riders(done: GameState) -> list[str]:
        played = {"lead_rider", "imp_rider", "sanction"}
        return [c for c in done.decks.action_card_discard if c in played]

    state = _end_pause(state, registry, now=120.0)  # Alice #1 resolves; fresh pause opens
    assert riders(state) == ["lead_rider"]
    assert state.reaction_pause is not None

    state = _play(state, registry, "p2", "lead_rider", **RIDER_PARAMS)  # Alice queues #2 NOW
    assert [(q.player_id, q.ordinal) for q in state.queued_plays if q.player_id == "p2"] == [
        ("p2", 1)
    ]

    state = _end_pause(state, registry, now=145.0)  # Bob #1 (ordinal 0) before Alice #2
    assert riders(state) == ["lead_rider", "imp_rider"]
    state = _end_pause(state, registry, now=170.0)  # Cheng #1
    assert riders(state) == ["lead_rider", "imp_rider", "sanction"]
    state = _end_pause(state, registry, now=195.0)  # Alice #2 resolves LAST
    assert riders(state) == ["lead_rider", "imp_rider", "sanction", "lead_rider"]
    assert state.queued_plays == []
    assert state.queued_play_passes == {} and state.queued_play_chain == ""  # chain drained+reset


def test_random_discard_and_steal_can_hit_reserved_cards(
    registry: StaticDataRegistry,
) -> None:
    """T-0353/6: reserved cards stay in the random pools (excluding them leaks the reservation
    and changes the RNG range). A hit queued card fails its re-check with a truthful notice -
    never a false "returned to your hand"."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    state = _play(state, registry, "p1", "mb1")
    state = _play(state, registry, "p2", "s_retreat1", destination="101")

    chosen = card_draw.discard_random_action_cards(state, "p1", 3)
    assert chosen == ["mb1"]  # the only card in hand is the reserved Morale Boost - and it hits
    assert state.players["p1"].private.action_cards == []

    stolen = card_draw.take_random_action_card(state, "p2", "p1")
    assert stolen == "s_retreat1"  # the reserved retreat was NOT skipped
    assert "s_retreat1" not in state.players["p2"].private.action_cards

    state = _end_pause(state, registry, now=120.0)
    assert state.queued_plays == []
    for pid in ("p1", "p2"):
        reasons = [n.reason for n in state.players[pid].private.reaction_prefs.notices]
        assert any("did not resolve" in reason for reason in reasons)
        assert not any("returned to your hand" in reason for reason in reasons)


def test_first_n_discard_can_hit_reserved_and_notice_stays_truthful(
    registry: StaticDataRegistry,
) -> None:
    """T-0353/6: ``discard_action_cards`` (engine-chosen first-N) no longer skips reserved
    cards - filtering them would leak the reservation. A reserved card the player explicitly
    discards as a chosen cost is likewise honoured, and the return notice must then not claim
    the card is back in hand."""
    state = _combat_pause(registry, hand1=["mb1", "salvage", "imp_rider"], hand2=[])
    state = _play(state, registry, "p1", "mb1")

    discarded = card_draw.discard_action_cards(state, "p1", 2)
    assert discarded == ["mb1", "salvage"]  # first-N in hand order, reserved card included
    assert state.players["p1"].private.action_cards == ["imp_rider"]

    state = _end_pause(state, registry, now=120.0)
    assert state.queued_plays == []
    reasons = [n.reason for n in state.players["p1"].private.reaction_prefs.notices]
    assert any("did not resolve" in reason for reason in reasons)
    assert not any("returned to your hand" in reason for reason in reasons)

    # The player explicitly discards the reserved card as a chosen cost: honoured, not filtered.
    state = _combat_pause(registry, hand1=["mb1", "salvage"], hand2=[])
    state = _play(state, registry, "p1", "mb1")
    card_draw.discard_chosen_action_cards(state, "p1", ["mb1"])
    assert state.players["p1"].private.action_cards == ["salvage"]

    state = _end_pause(state, registry, now=120.0)
    assert state.queued_plays == []
    reasons = [n.reason for n in state.players["p1"].private.reaction_prefs.notices]
    assert any("did not resolve" in reason for reason in reasons)
    assert not any("returned to your hand" in reason for reason in reasons)


def test_component_return_notice_never_claims_a_hand(registry: StaticDataRegistry) -> None:
    """A component queued play that becomes illegal (Quash without a strategy token at
    resolution) returns with a truthful notice - a component is never "in hand"."""
    from src.core import faction_components

    state = _revealed(registry, [LAW, DIRECTIVE], {"p3": ["salvage"]})
    state.players["p1"].faction = "xxcha"
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    state, _implemented = faction_components.play(state, registry, "p1", "ability", "quash")
    assert [q.kind for q in state.queued_plays] == ["component"]

    state.players["p1"].strategic_cc = 0  # Quash needs a strategy token: illegal at resolution
    state = _end_pause(state, registry, now=120.0)
    assert state.queued_plays == []
    reasons = [n.reason for n in state.players["p1"].private.reaction_prefs.notices]
    assert any("did not resolve" in reason and "available again" in reason for reason in reasons)
    assert not any("returned to your hand" in reason for reason in reasons)


def test_play_outside_a_pause_resolves_at_once(registry: StaticDataRegistry) -> None:
    """No protective pause open: today's behaviour is unchanged (the card resolves now)."""
    state = _combat_state({"destroyer": 2}, {"cruiser": 1}, hand1=["mb1"], hand2=[])
    started = battle.start_combat(state, _grid(), registry)
    assert started.reaction_pause is None  # never synced: no pause protects this window
    played = _play(started, registry, "p1", "mb1")
    assert played.queued_plays == []
    assert "action_cards:mb1" in {e.key for e in played.active_effects}
    assert "mb1" not in played.players["p1"].private.action_cards


def test_reserved_card_is_excluded_everywhere(registry: StaticDataRegistry) -> None:
    """While queued, the card stays in hand but is out of playability, hand-limit choices and
    transactions (RULES.md 54.17). Sabotage eligibility stays public-hand based (T-0353/3)."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    state = _play(state, registry, "p1", "mb1")

    row = next(r for r in action_cards.playability(state, registry, "p1") if r["card_id"] == "mb1")
    assert not row["playable"] and "Queued" in row["reason"]
    # Attempt 3/blocker 2 + attempt 4/fix 8: with a play pending, every other card that
    # would itself queue (window in the pause group) is unplayable too (reason).
    state.players["p1"].private.action_cards = ["mb1", "s_retreat1"]
    other = next(
        r for r in action_cards.playability(state, registry, "p1")
        if r["card_id"] == "s_retreat1"
    )
    assert not other["playable"] and "already have a play queued" in (other["reason"] or "")

    state.players["p1"].private.action_cards = ["mb1", *(["salvage"] * 7)]  # over the limit of 7
    with pytest.raises(ValueError, match="queued"):
        hand_limit.discard_excess(state, "p1", "mb1")

    with pytest.raises(ValueError, match="queued"):
        transaction.validate_side(
            state, "p1", "p2", transaction.TransactionSide(action_cards=("mb1",)), "You",
        )

    # The other player's only card is their queued retreat: STILL a Sabotage Hold candidate
    # (eligibility reads the public hand count, never the reservation - T-0353/3).
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    assert card_hold.eligible_players(state, "p1", "mb1") == ["p2"]


def test_playability_after_answering_shows_the_answered_reason(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 5/nit 5: after passing in the pause, a would-queue card shows the private
    answered reason instead of offering a drag that would 422."""
    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["salvage"]})
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    state = reaction_pause.pass_pause(state, "p1")

    row = next(
        r for r in action_cards.playability(state, registry, "p1")
        if r["card_id"] == "lead_rider"
    )
    assert not row["playable"]
    assert row["reason"] == queued_plays.ANSWERED_REASON


def test_held_release_offered_only_to_an_eligible_passed_seat(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 8/fix 2 repro: a queued Morale Boost resolves into a Sabotage hold with
    ``held.eligible == ['p2']`` - the holder p1 is NOT offered held_release before
    expiry; the eligible seat that passed IS (core arbitrates true expiry)."""
    from src.engine import actions as act
    from src.engine.legal import legal_actions
    from src.engine.observation import observe

    state = _combat_pause(registry, hand1=["mb1"], hand2=["sabo1", "s_retreat1"])
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")
    state = _end_pause(state, registry, now=120.0)
    assert state.held_play is not None and state.held_play.eligible == ["p2"]
    ctx = act.EngineContext(registry=registry, grid=_grid(), now=121.0)

    holder_kinds = [a.kind for a in legal_actions(observe(state, ctx, "p1"), ctx)]
    assert "held_release" not in holder_kinds
    # p2 (eligible, sabotage in hand) is offered the pass before expiry, not the release.
    p2_kinds = [a.kind for a in legal_actions(observe(state, ctx, "p2"), ctx)]
    assert "held_pass" in p2_kinds and "held_release" not in p2_kinds
    # Attempt 9/fix 3: even after p2 answered, no release is offered before the publicly
    # visible expiry bound (opened_at + seconds); once the clock passes it, it appears.
    state.held_play.passed = [*state.held_play.passed, "p2"]
    p2_kinds = [a.kind for a in legal_actions(observe(state, ctx, "p2"), ctx)]
    assert "held_release" not in p2_kinds
    ctx_late = act.EngineContext(registry=registry, grid=_grid(), now=146.0)
    p2_kinds = [a.kind for a in legal_actions(observe(state, ctx_late, "p2"), ctx_late)]
    assert "held_release" in p2_kinds


def test_queue_outcome_true_only_for_a_new_entry(registry: StaticDataRegistry) -> None:
    """Attempt 4/fix 2: ``queue_outcome`` is true only when a NEW queue entry appeared -
    a pending entry unchanged (e.g. a standing component use resolving today) is False,
    so its public label is never hidden under the pass label."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    state = _play(state, registry, "p1", "mb1")
    assert queued_plays.queue_outcome(
        state, state.clone(), "p1", queued_plays.COMPONENT, "ability:quash"
    ) is False
    queued = _play(state, registry, "p2", "s_retreat1", destination="101")
    assert queued_plays.queue_outcome(
        state, queued, "p2", queued_plays.ACTION_CARD, "s_retreat1"
    ) is True


def test_drain_waits_for_the_released_holds_post_effect_pause(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 4/fix 4: after a hold releases, the drain opens the RELEASED hold's window
    pause before resolving the next entry - even when that entry belongs to a newer
    window (decided from the released key, not from ``ordered(work)[0]``)."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    assert state.reaction_pause is not None
    released_key = state.reaction_pause.key
    state.reaction_pause = None
    state.queued_plays = [
        QueuedPlay(
            player_id="p2", kind="action_card", item_id="s_retreat1",
            params={"destination": "101"}, window_key="newer-window",
            event="combat.round", moment="start", seq=5,
        )
    ]
    state.queued_play_seq = 5
    state.reaction_pause_seen = ["newer-window"]  # released key deliberately absent
    state.released_hold_window_key = released_key

    drained = queued_plays.drain(state, registry, 105.0)
    assert drained.reaction_pause is not None
    assert drained.reaction_pause.key == released_key  # the held window's pause
    assert [q.item_id for q in drained.queued_plays] == ["s_retreat1"]  # newer entry waits
    assert drained.released_hold_window_key == ""  # consumed


def test_drain_empty_queue_consumes_the_released_hold_key(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 5/nit 4: the empty-queue early return also clears the released-hold key,
    so it cannot linger into a later settle and trigger a stale sync."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=[])
    assert state.reaction_pause is not None
    state.released_hold_window_key = state.reaction_pause.key
    drained = queued_plays.drain(state, registry, 105.0)
    assert drained.released_hold_window_key == ""


def test_drain_empty_queue_opens_no_pause_during_a_hold(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 6 (reviewer nit): the empty-queue early return must not sync-open a pause
    while a Sabotage hold stands (e.g. a counter release leaving ``held_play`` set) -
    the same guard as the non-empty drain path."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    assert state.reaction_pause is not None
    window_key = state.reaction_pause.key
    state = _play(state, registry, "p1", "mb1")
    state = _end_pause(state, registry, now=120.0)
    assert state.held_play is not None and state.queued_plays == []
    assert state.reaction_pause is None
    # A released-hold key for the (still live) grouped window, forgotten from seen: an
    # unguarded sync would open its pause right now, during the hold.
    state.released_hold_window_key = window_key
    state.reaction_pause_seen = [k for k in state.reaction_pause_seen if k != window_key]

    drained = queued_plays.drain(state, registry, 106.0)
    assert drained.reaction_pause is None
    assert drained.released_hold_window_key == ""


def test_pending_play_does_not_block_sabotage_during_the_hold(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 4/fix 8: with a play pending, ``playability`` still shows Sabotage playable
    during the Sabotage hold (no pause stands, so the new play would not queue) - and the
    engine does not auto-pass the pending player in the hold."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["sabo1", "s_retreat1"])
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")
    state = _end_pause(state, registry, now=120.0)
    assert state.held_play is not None and state.held_play.card_id == "mb1"
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]  # p2 still pending

    row = next(
        r for r in action_cards.playability(state, registry, "p2") if r["card_id"] == "sabo1"
    )
    assert row["playable"], row
    assert row["reason"] is None
    assert "p2" not in (state.held_play.passed if state.held_play else [])


def test_salvage_yard_card_counts_for_pause_eligibility(registry: StaticDataRegistry) -> None:
    """Attempt 4/fix 9: yard contents are public - a holder with an empty hand but a
    playable-type yard card is eligible in the protective pause (count only)."""
    state = _combat_pause(registry, hand1=[], hand2=["s_retreat1"])
    state.players["p1"].controlled_planets = ["garbozia"]
    state.legendary_cards["garbozia"] = ["mb1"]
    # Recompute eligibility as sync would at open: p1 has no hand cards, only the yard card.
    from src.core import reaction_pause as rp

    windows = rp._key_windows(state)  # noqa: SLF001 - white-box eligibility check
    assert windows
    assert "p1" in rp.eligible_players(state, registry, windows[0])


def test_sabotage_eligibility_identical_with_and_without_a_reserved_card(
    registry: StaticDataRegistry,
) -> None:
    """T-0353/3: the Sabotage window opens identically whether the only card is reserved
    (queued) or plain - the table cannot infer a queued play from eligibility."""
    reserved = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    reserved = _play(reserved, registry, "p2", "s_retreat1", destination="101")
    plain = _combat_pause(registry, hand1=["mb1"], hand2=["salvage"])
    assert card_hold.eligible_players(reserved, "p1", "mb1") == ["p2"]
    assert card_hold.eligible_players(reserved, "p1", "mb1") == card_hold.eligible_players(
        plain, "p1", "mb1"
    )


def test_sabotage_still_answers_a_resolved_queued_card(registry: StaticDataRegistry) -> None:
    """Order (T-0353/5): hold first - a queued action card resolving after the pause waits in
    the Sabotage hold (53.6) with NO new pause open; Sabotage cancels it before its effect
    lands, and the retreat queued behind it resolves in the settling cycle after."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["sabo1", "s_retreat1"])
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")

    state = _end_pause(state, registry, now=120.0)
    assert state.held_play is not None and state.held_play.card_id == "mb1"  # waiting for Sabotage
    assert state.reaction_pause is None  # no second pause during the hold
    assert "action_cards:mb1" not in {e.key for e in state.active_effects}

    cancelled, _ = action_cards.play_action_card(state, registry, "p2", "sabo1", {}, now=121.0)
    assert cancelled.held_play is None
    assert "action_cards:mb1" not in {e.key for e in cancelled.active_effects}
    assert "mb1" in cancelled.decks.action_card_discard

    # Attempt 4/fix 1 (director): the cancellation drops the window key, so the settling
    # cycle opens a fresh pause for that window BEFORE the retreat behind it resolves.
    assert [q.item_id for q in cancelled.queued_plays] == ["s_retreat1"]
    state = step_settle.settle_step(
        cancelled, registry, 106.0, "action-card:play", before=cancelled
    )
    assert state.reaction_pause is not None  # post-cancellation pause for the same window
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]  # retreat still waits
    state = _end_pause(state, registry, now=170.0)
    assert state.queued_plays == []
    assert state.systems["101"].space_units["p2"] == {"cruiser": 1}


def test_instinct_training_cancel_of_a_held_queued_card_reopens_the_pause(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 4/fix 1: Instinct Training cancelling a held queued play drops the window
    key too - the next settle opens a fresh pause for that window (effect never landed)."""
    from src.core import faction_components

    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    state.players["p2"].faction = "xxcha"  # Instinct Training is the Xxcha technology
    state.players["p2"].technologies = ["it"]  # Instinct Training ready
    state.players["p2"].strategic_cc = 2
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")

    state = _end_pause(state, registry, now=120.0)
    assert state.held_play is not None and state.held_play.card_id == "mb1"
    assert state.held_play.queued_pause_key  # born from a queued play

    cancelled, _ = faction_components.play(state, registry, "p2", "technology", "it")
    assert cancelled.held_play is None
    assert "action_cards:mb1" not in {e.key for e in cancelled.active_effects}

    state = step_settle.settle_step(
        cancelled, registry, 106.0, "faction-component:play", before=cancelled
    )
    assert state.reaction_pause is not None  # fresh pause for the cancelled card's window
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]
    state = _end_pause(state, registry, now=170.0)
    assert state.systems["101"].space_units["p2"] == {"cruiser": 1}


def test_ordering_helpers_per_phase() -> None:
    """``ordered``: WHEN before AFTER, then the phase's ``resolution_order`` (54.17)."""

    def entry(pid: str, moment: str, seq: int) -> QueuedPlay:
        return QueuedPlay(
            player_id=pid, kind="action_card", item_id=f"{pid}-{seq}", window_key="k",
            event="agenda.revealed", moment=moment, seq=seq,
        )

    agenda = GameState(phase=Phase.AGENDA, seating_order=["p1", "p2", "p3"], speaker_id="p2")
    agenda.players = {pid: agenda.players.get(pid) or _player(pid) for pid in ("p1", "p2", "p3")}
    agenda.queued_plays = [entry("p2", "after", 1), entry("p1", "when", 2)]
    assert [q.player_id for q in queued_plays.ordered(agenda)] == ["p1", "p2"]  # WHEN wins

    status = GameState(phase=Phase.STATUS, seating_order=["p1", "p2", "p3"], speaker_id="p1")
    status.players = {pid: _player(pid, card) for pid, card in (("p1", 3), ("p2", 1), ("p3", 2))}
    status.queued_plays = [
        entry("p1", "after", 1), entry("p3", "after", 2), entry("p2", "after", 3)
    ]
    assert [q.player_id for q in queued_plays.ordered(status)] == ["p2", "p3", "p1"]  # initiative

    action = GameState(
        phase=Phase.ACTION, seating_order=["p1", "p2", "p3"], active_player_id="p2",
    )
    action.players = {pid: _player(pid, card) for pid, card in (("p1", 1), ("p2", 2), ("p3", 3))}
    action.queued_plays = [
        entry("p1", "after", 1), entry("p3", "after", 2), entry("p2", "after", 3)
    ]
    assert [q.player_id for q in queued_plays.ordered(action)] == ["p2", "p3", "p1"]  # from active


def _player(pid: str, strategy_card: int | None = None):  # type: ignore[no-untyped-def]
    from src.core.game_state import PlayerState

    player = PlayerState(player_id=pid, color=pid)
    if strategy_card is not None:
        player.strategy_cards = [strategy_card]
    return player


def test_queue_is_private_in_projection_and_web_data(registry: StaticDataRegistry) -> None:
    """Nobody sees another player's queued play - not even its existence (43.4, 54.17)."""
    from src.api.web_game import _build_game_state, _queued_plays

    state = _combat_pause(registry)
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")

    assert [q.seq for q in state.queued_plays] == [1, 2]  # unprojected state keeps real seqs
    mine = visibility.project_strict(state, "p1")
    assert [q.item_id for q in mine.queued_plays] == ["mb1"]
    # The kept entry's seq is the GLOBAL enqueue counter: zeroed on every projection, so the
    # second queuer cannot learn that a play preceded theirs.
    assert [q.seq for q in mine.queued_plays] == [0]
    assert _queued_plays(mine, registry) == [
        {"kind": "action_card", "id": "mb1", "name": "Morale Boost"}
    ]
    built = _build_game_state(mine, registry, _grid())["queuedPlays"]
    assert built == _queued_plays(mine, registry)
    # Bookkeeping (seq/chain/passes) is server-only: cleared for EVERY projected viewer,
    # owner included - it would otherwise leak that plays are queued and which window drains.
    assert (mine.queued_play_seq, mine.queued_play_chain, mine.queued_play_passes) == (0, "", {})

    theirs = visibility.project_strict(state, "p2")
    assert [q.item_id for q in theirs.queued_plays] == ["s_retreat1"]
    assert [q.seq for q in theirs.queued_plays] == [0]
    assert "mb1" not in str(_queued_plays(theirs, registry))
    assert (theirs.queued_play_seq, theirs.queued_play_chain, theirs.queued_play_passes) == (
        0,
        "",
        {},
    )

    # The non-strict viewer route (local play) carries the same redaction.
    viewer = visibility.project_for_viewer(state, "p2")
    assert [q.item_id for q in viewer.queued_plays] == ["s_retreat1"]
    assert [q.seq for q in viewer.queued_plays] == [0]
    assert (viewer.queued_play_seq, viewer.queued_play_chain, viewer.queued_play_passes) == (
        0,
        "",
        {},
    )

    nobody = visibility.project_all_redacted(state)
    assert nobody.queued_plays == []
    assert (nobody.queued_play_seq, nobody.queued_play_chain, nobody.queued_play_passes) == (
        0,
        "",
        {},
    )
    spectator = visibility.project_strict(state, None)
    assert spectator.queued_plays == []
    assert (
        spectator.queued_play_seq,
        spectator.queued_play_chain,
        spectator.queued_play_passes,
    ) == (0, "", {})


def test_solo_web_data_carries_the_persons_play_never_the_bots(
    registry: StaticDataRegistry,
) -> None:
    """T-0908: a local game of one person against bots, in the BOT's turn. The document the UI
    reads is the person's: their waiting play (with Take back), their passes - never the bot's."""
    state = _combat_pause(registry)
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].bot_autonomy = True
    assert state.active_player_id == "p1"
    state = _play(state, registry, "p1", "mb1")
    client = _api_client(registry, state, [101.0])

    def view() -> Any:
        return client.get("/api/public/game/local/web-data").json()["gameState"]

    assert view()["queuedPlays"] == []  # only the bot has a play waiting
    assert view()["reactionPause"]["passed"] == []
    # The person plays too: they see their own and take back their own, the bot's stays.
    resp = client.post("/action-card/play", json={
        "player_id": "p2", "card_id": "s_retreat1", "actor_id": "p2",
        "params": {"destination": "101"},
    })
    assert resp.status_code == 200, resp.text
    current = client.get("/state").json()["state"]
    assert "p2" in {q["player_id"] for q in current["queued_plays"]}
    assert [q["id"] for q in view()["queuedPlays"]] == ["s_retreat1"]
    resp = client.post("/reaction-pause/take-back", json={"actor_id": "p2"})
    assert resp.status_code == 200, resp.text
    left = client.get("/state").json()["state"]["queued_plays"]
    assert "p2" not in {q["player_id"] for q in left}
    assert view()["queuedPlays"] == []


def test_a_bots_play_is_sent_to_nobody_with_two_people_at_one_server(
    registry: StaticDataRegistry,
) -> None:
    """T-0908: with several people the local perspective is the active player - here a bot."""
    from src.api.web_game import _queued_plays

    state = _combat_pause(registry)
    state = _play(state, registry, "p1", "mb1")
    mine = visibility.project_for_viewer(state, "p1")
    assert [row["id"] for row in _queued_plays(mine, registry)] == ["mb1"]
    mine.players["p1"].control_type = ControlType.BOT
    assert _queued_plays(mine, registry) == []


def test_empty_state_projections_clear_the_queue_itself() -> None:
    """No-players branches return a bare clone - the queue list itself (fabricated entries
    included) and its bookkeeping are cleared there too, on every projection route."""
    fabricated = QueuedPlay(
        player_id="ghost", kind="action_card", item_id="mb1", window_key="k",
        event="combat", moment="start", seq=7,
    )
    empty = GameState(queued_plays=[fabricated], queued_play_seq=7,
                      queued_play_chain="k", queued_play_passes={"ghost": 1})
    for projected in (
        visibility.project_for_viewer(empty, "ghost"),
        visibility.project_all_redacted(empty),
        visibility.project_strict(empty, None),
        visibility.project_strict(empty, "ghost"),
    ):
        assert projected.queued_plays == []
        assert (
            projected.queued_play_seq,
            projected.queued_play_chain,
            projected.queued_play_passes,
        ) == (0, "", {})
    assert empty.queued_plays[0].seq == 7  # the input state is never mutated


def test_queued_plays_web_names_for_promissory_and_component(
    registry: StaticDataRegistry,
) -> None:
    """The ``queuedPlays`` contract resolves display names for every kind, not just cards."""
    from src.api.web_game import _queued_plays
    from src.core.game_state import QueuedPlay

    state = _combat_pause(registry, hand1=["mb1"], hand2=[])
    state.queued_plays = [
        QueuedPlay(
            player_id="p1", kind="promissory", item_id="acq", window_key="k",
            event="combat", moment="start", seq=1,
        ),
        QueuedPlay(
            player_id="p1", kind="component", item_id="ability:quash", window_key="k",
            event="agenda.revealed", moment="when", seq=2,
        ),
    ]
    mine = visibility.project_strict(state, "p1")
    assert _queued_plays(mine, registry) == [
        {"kind": "promissory", "id": "acq", "name": "Acquiescence"},
        {"kind": "component", "id": "ability:quash", "name": "Quash"},
    ]
    theirs = visibility.project_strict(state, "p2")
    assert _queued_plays(theirs, registry) == []


def test_bot_with_a_queued_play_has_already_answered_the_pause(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2/blocker 1: queueing counts as answering - the bot seat is in ``passed`` and
    is offered no second pass (no second answer/commit follows in the same window)."""
    from src.engine import actions as act
    from src.engine.legal import legal_actions
    from src.engine.observation import observe

    state = _combat_pause(registry, hand1=["mb1", "imp_rider"], hand2=["s_retreat1"])
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].bot_autonomy = True

    queued, _ = action_cards.play_action_card(state, registry, "p1", "mb1", {}, now=101.0)
    assert [q.item_id for q in queued.queued_plays] == ["mb1"]
    # p2, the only person asked, has not clicked: the pause stays (54.11).
    assert queued.reaction_pause is not None and "p1" in queued.reaction_pause.answered

    ctx = act.EngineContext(registry=registry, grid=_grid(), now=101.0)
    candidates = legal_actions(observe(queued, ctx, "p1"), ctx)
    assert all(a.kind != "reaction_pause_pass" for a in candidates)


def test_bot_seat_queued_play_resolves_in_a_real_drain_cycle(
    registry: StaticDataRegistry,
) -> None:
    """T-0353/10: a bot seat's queued play resolves through the real settle/drain path."""

    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"]})
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].bot_autonomy = True
    state.decks.action_card_discard = ["sabo1", "sabo2", "sabo3", "sabo4"]  # no hold intervenes
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None

    state = _play(state, registry, "p1", "lead_rider", **RIDER_PARAMS)
    assert [q.item_id for q in state.queued_plays] == ["lead_rider"]

    state = _end_pause(state, registry, now=120.0)
    assert state.queued_plays == []
    assert "lead_rider" in state.decks.action_card_discard
    assert state.players["p1"].private.action_cards == []


def test_salvage_yard_card_queues_unborrowed_and_returns_to_the_yard(
    registry: StaticDataRegistry,
) -> None:
    """T-0353/2: queueing from the Salvage Yard touches neither the public yard nor the hand;
    an illegal resolution leaves the card ON the yard (not in hand, not discarded)."""
    state = _combat_pause(registry, hand1=["salvage"], hand2=["s_retreat1"])
    state.players["p1"].controlled_planets = ["garbozia"]
    state.legendary_cards["garbozia"] = ["mb1"]
    # The engine auto-pass ignores yard cards; clear it so p1 is "still to answer" here.
    assert state.reaction_pause is not None
    state.reaction_pause.passed = [pid for pid in state.reaction_pause.passed if pid != "p1"]

    state = _play(state, registry, "p1", "mb1")
    assert state.legendary_cards.get("garbozia") == ["mb1"]  # yard untouched at queue time
    assert state.players["p1"].private.action_cards == ["salvage"]  # hand unchanged
    assert [q.item_id for q in state.queued_plays] == ["mb1"]
    assert state.queued_plays[0].from_yard is True  # server-side field, never client params

    state.players["p1"].controlled_planets = []  # Garbozia lost: illegal at resolution
    state = _end_pause(state, registry, now=120.0)
    assert state.queued_plays == []
    assert state.legendary_cards.get("garbozia") == ["mb1"]  # back on the yard, not in hand
    assert state.players["p1"].private.action_cards == ["salvage"]
    assert "mb1" not in state.decks.action_card_discard
    reasons = [n.reason for n in state.players["p1"].private.reaction_prefs.notices]
    assert any("did not resolve" in reason and "Salvage Yard" in reason for reason in reasons)


def test_salvage_yard_card_borrows_only_at_resolution(registry: StaticDataRegistry) -> None:
    """T-0353/2: a legal queued yard play borrows at resolution (into the Sabotage hold here)
    and is purged when the effect lands - never discarded, never left in hand."""
    state = _combat_pause(registry, hand1=["salvage"], hand2=["s_retreat1"])
    state.players["p1"].controlled_planets = ["garbozia"]
    state.legendary_cards["garbozia"] = ["mb1"]
    assert state.reaction_pause is not None
    state.reaction_pause.passed = [pid for pid in state.reaction_pause.passed if pid != "p1"]

    state = _play(state, registry, "p1", "mb1")
    assert state.legendary_cards.get("garbozia") == ["mb1"]

    state = _end_pause(state, registry, now=120.0)
    assert state.queued_plays == []
    # borrowed at resolution, now waiting in the hold:
    assert state.held_play is not None and state.held_play.card_id == "mb1"
    assert not state.legendary_cards.get("garbozia")
    assert state.players["p1"].private.action_cards == ["salvage"]

    state = _release_hold(state, registry, now=146.0)
    assert "action_cards:mb1" in {e.key for e in state.active_effects}
    assert state.players["p1"].private.action_cards == ["salvage"]
    assert "mb1" not in state.decks.action_card_discard  # purged, never discarded


def test_returned_play_stays_visible_and_opens_no_second_pause(
    registry: StaticDataRegistry,
) -> None:
    """T-0353/4: a play that returns unused (a) opens NO second pause for its window and
    (b) stays visible in the grouped pass record - queueing never marked the player played,
    and no ``queued_played`` fact names the returned card."""
    from src.core.activity import derive_activity

    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["salvage"]},
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    pause_key = state.reaction_pause.key
    assert "p1" in state.reaction_pause.eligible

    # Attempt 3/blocker 1: pass-then-play is refused - so queue FIRST (the queue itself
    # counts as the answer), which is also what makes the returned play a visible "pass".
    state = _play(state, registry, "p1", "lead_rider", **RIDER_PARAMS)
    assert [q.item_id for q in state.queued_plays] == ["lead_rider"]
    assert state.reaction_pause is not None and state.reaction_pause.played == []  # T-0353/4b
    assert "p1" in state.reaction_pause.passed  # answered by queueing (attempt 2/blocker 1)

    card_draw.discard_chosen_action_cards(state, "p1", ["lead_rider"])  # gone before resolution
    before_release = state

    # Unit-level (before any sync can re-add the key): the failed resolution itself must
    # restore the window key, or the next sync would open a second pause for nothing.
    released = reaction_pause.release(state, now=120.0)
    returned = queued_plays.resolve_next(released, registry, 105.0)
    assert pause_key in returned.reaction_pause_seen
    assert returned.queued_plays == []

    settled = _end_pause(state, registry, now=120.0)
    assert settled.queued_plays == []
    assert settled.reaction_pause is None  # no second pause for the returned play's window
    assert pause_key in settled.reaction_pause_seen  # key restored (T-0353/4a)
    reasons = [n.reason for n in settled.players["p1"].private.reaction_prefs.notices]
    assert any("did not resolve" in reason for reason in reasons)

    entry = derive_activity("reaction-pause:release", before_release, settled)
    assert entry is not None
    assert "p1" in [f.player_id for f in entry.facts if f.type == "reactions_passed"]
    assert not any(
        f.type == "queued_played" and f.player_id == "p1" for f in entry.facts
    )


def test_component_use_outside_the_pause_group_resolves_at_once(
    registry: StaticDataRegistry,
) -> None:
    """T-0353/7: a window use whose own window is NOT in the open pause's group resolves as
    today (no queue), even while a protective pause stands open."""
    from src.core import faction_components
    from src.core.game_state import ReactionPause

    state = _revealed(registry, [LAW, DIRECTIVE], {"p3": ["salvage"]})
    state.players["p1"].faction = "xxcha"
    state.players["p1"].strategic_cc = 2
    # A synthetic strategic-action pause: its group is only (strategy.action, when), while
    # Quash's own window is (agenda.revealed, when) - outside the group.
    state.reaction_pause = ReactionPause(
        key="synthetic", event="strategy.action", moment="when", label="Strategic action",
        subject="p1", opened_at=100.0, eligible=["p1"], seconds=5.0,
    )
    tokens_before = state.players["p1"].strategic_cc

    state, implemented = faction_components.play(state, registry, "p1", "ability", "quash")
    assert implemented
    assert state.queued_plays == []  # resolved today, not queued
    assert state.agenda is not None and state.agenda.agenda_id == DIRECTIVE
    assert state.players["p1"].strategic_cc == tokens_before - 1


def test_instead_trigger_maps_to_the_when_moment() -> None:
    """T-0353/9 (user decision 2026-12-11): INSTEAD queues at WHEN (R_abilities: replacing
    an event is typical of "when"); no-spec/DURING keeps the pause fallback."""
    from types import SimpleNamespace

    from src.core import faction_components
    from src.core.timing_spec import TimingSpec, TriggerKind

    spec = TimingSpec(
        raw_text="Instead of being destroyed", trigger=TriggerKind.INSTEAD, phase_raw=None,
        phase=None, play_timing=None, play_timing_agrees=None, source_field="window",
        effect_text=None, window_type=None,
    )
    fake_registry = SimpleNamespace(
        catalog=SimpleNamespace(timing_spec=lambda ref: spec)
    )
    assert (
        faction_components.component_moment(fake_registry, "ability", "x", "after")  # type: ignore[arg-type]
        == "when"
    )
    assert (
        faction_components.component_moment(fake_registry, "ability", "x", "when")  # type: ignore[arg-type]
        == "when"
    )


def _api_client(registry: StaticDataRegistry, state: GameState, clock: list[float]):  # type: ignore[no-untyped-def]
    from fastapi.testclient import TestClient

    from src.api.app import create_app
    from src.core.event_store import EventStore

    return TestClient(
        create_app(
            registry=registry, store=EventStore(":memory:"),
            initial_state=state, now=lambda: clock[0],
        )
    )


def _committed_labels(client: object) -> list[str]:
    """The server-side commit labels, before ``/history`` drops the player from a pass."""
    service = client.app.state.service  # type: ignore[attr-defined]
    return [label for _seq, label, _current in service.history_entries()]


def _activity_facts(client: object) -> list[dict]:  # type: ignore[type-arg]
    entries = client.get("/history/activity").json()["entries"]  # type: ignore[attr-defined]
    return [fact for entry in entries for fact in entry["activity"]["facts"]]


def test_promissory_play_via_api_is_silent_until_it_resolves(registry: StaticDataRegistry) -> None:
    """T-0353/1: a promissory note queued in a protective pause appears in NO other player's
    Activity and NO ``/history`` label at queue time; the resolving settle names it."""
    state = _revealed(registry, [LAW, DIRECTIVE], {"p3": ["salvage"]})
    state.players["p1"].faction = "xxcha"  # Political Favor's owner
    state.players["p1"].strategic_cc = 2
    state.players["p2"].private.promissory_notes = ["favor"]
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    clock = [100.0]
    client = _api_client(registry, state, clock)

    resp = client.post("/promissory/play", json={
        "player_id": "p2", "note_id": "favor", "actor_id": "p2", "params": {},
    })
    assert resp.status_code == 200, resp.text
    labels = [e["label"] for e in client.get("/history").json()["entries"]]
    # Attempt 2/blocker 1: the queue commit carries exactly the player's pass label; the
    # public history shows it like any pass, without the player (T-0885).
    assert _committed_labels(client)[-1] == "reaction-pause:pass:p2"
    assert labels[-1] == "reaction-pause:pass"
    assert not any("favor" in label for label in labels)
    assert not any(fact.get("value") == "favor" for fact in _activity_facts(client))
    # Attempt 2/blocker 2: queueing did not mark the player as having played.
    current = client.get("/state").json()["state"]
    assert current["reaction_pause"]["played"] == []
    assert "p2" in current["reaction_pause"]["passed"]  # but counts as answered (blocker 1)

    clock[0] = 120.0
    resp = client.post("/reaction-pause/release", json={"actor_id": "p1"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["released"] is True  # T-0449
    labels = [e["label"] for e in client.get("/history").json()["entries"]]
    assert not any("favor" in label for label in labels)  # history never names it either
    assert any(
        fact.get("type") == "queued_played" and fact.get("value") == "favor"
        and fact.get("player_id") == "p2"
        for fact in _activity_facts(client)
    )
    current = client.get("/state").json()["state"]
    assert current["agenda"]["agenda_id"] == DIRECTIVE  # Political Favor vetoed LAW


def test_component_play_via_api_is_silent_until_it_resolves(registry: StaticDataRegistry) -> None:
    """T-0353/1: a faction component queued in a protective pause is announced by neither
    Activity nor ``/history`` at queue time; the resolving settle names it."""
    # p3 holds a rider and has not clicked: Quash waits for the end of the pause.
    state = _revealed(registry, [LAW, DIRECTIVE], {"p3": ["lead_rider"]})
    state.players["p1"].faction = "xxcha"  # Quash belongs to the Xxcha
    state.players["p1"].strategic_cc = 2
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    clock = [100.0]
    client = _api_client(registry, state, clock)

    resp = client.post("/faction-component/play", json={
        "player_id": "p1", "kind": "ability", "component_id": "quash",
        "actor_id": "p1", "params": {},
    })
    assert resp.status_code == 200, resp.text
    labels = [e["label"] for e in client.get("/history").json()["entries"]]
    assert _committed_labels(client)[-1] == "reaction-pause:pass:p1"
    assert labels[-1] == "reaction-pause:pass"  # public: no player (T-0885)
    assert not any("quash" in label for label in labels)
    assert not any(
        "quash" in str(fact.get("value")) for fact in _activity_facts(client)
    )
    current = client.get("/state").json()["state"]
    assert current["agenda"]["agenda_id"] == LAW  # nothing discarded yet
    assert current["players"]["p1"]["strategic_cc"] == 2  # cost not paid yet

    clock[0] = 120.0
    resp = client.post("/reaction-pause/release", json={"actor_id": "p1"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["released"] is True  # T-0449
    assert any(
        fact.get("type") == "queued_played" and fact.get("value") == "ability:quash"
        and fact.get("player_id") == "p1"
        for fact in _activity_facts(client)
    )
    current = client.get("/state").json()["state"]
    assert current["agenda"]["agenda_id"] == DIRECTIVE  # Quash resolved
    assert current["players"]["p1"]["strategic_cc"] == 1


def test_component_resolving_today_keeps_its_named_label_with_a_pending_play(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2/should-fix 3: a component use OUTSIDE the open pause's group resolves at
    once and commits under its normal named label - even when the player already has a
    queued play pending (``queue_outcome`` alone would mislabel it as a queue)."""
    from src.core.game_state import ReactionPause

    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"]})
    state.players["p1"].faction = "xxcha"
    state.players["p1"].strategic_cc = 2
    state.reaction_pause = ReactionPause(
        key="synthetic", event="strategy.action", moment="when", label="Strategic action",
        subject="p1", opened_at=100.0, eligible=["p1"], seconds=5.0,
    )
    state.queued_plays = [
        QueuedPlay(
            player_id="p1", kind="action_card", item_id="lead_rider", params=RIDER_PARAMS,
            window_key="synthetic", event="agenda.revealed", moment="after", seq=1,
        )
    ]
    state.queued_play_seq = 1
    client = _api_client(registry, state, [100.0])

    resp = client.post("/faction-component/play", json={
        "player_id": "p1", "kind": "ability", "component_id": "quash",
        "actor_id": "p1", "params": {},
    })
    assert resp.status_code == 200, resp.text
    labels = [e["label"] for e in client.get("/history").json()["entries"]]
    assert labels[-1] == "component-use:ability:quash:p1"  # named label kept
    current = client.get("/state").json()["state"]
    assert current["agenda"]["agenda_id"] == DIRECTIVE  # resolved today, not queued


def _assert_same_public_view(left: object, right: object, actor: str = "p1") -> None:
    """Byte-identity of the public surface: ``/history`` (labels + seqs), Activity entries,
    and the OTHER players' projections (the actor's own view legitimately shows their queue)."""
    import json

    left_history = left.get("/history").json()["entries"]  # type: ignore[attr-defined]
    right_history = right.get("/history").json()["entries"]  # type: ignore[attr-defined]
    assert json.dumps(right_history, sort_keys=True) == json.dumps(left_history, sort_keys=True)
    left_activity = left.get("/history/activity").json()["entries"]  # type: ignore[attr-defined]
    right_activity = right.get("/history/activity").json()["entries"]  # type: ignore[attr-defined]
    assert json.dumps(right_activity, sort_keys=True) == json.dumps(left_activity, sort_keys=True)
    for pid in (p for p in ("p1", "p2", "p3") if p != actor):
        projected_left = visibility.project_strict(
            GameState.model_validate(left.get("/state").json()["state"]), pid  # type: ignore[attr-defined]
        )
        projected_right = visibility.project_strict(
            GameState.model_validate(right.get("/state").json()["state"]), pid  # type: ignore[attr-defined]
        )
        assert projected_right.model_dump_json() == projected_left.model_dump_json()


def test_queue_is_byte_identical_to_a_pass_for_other_players(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2/blocker 1 + attempt 3/should-fix 4 (Done-when): a queued play is externally
    indistinguishable from that player's pass, for every route - another player's
    projection, the Activity feed and ``/history`` (labels AND seq pattern) are
    byte-identical between the pass game and the queue game until resolution. Pass-then-play
    and a refused second play are 422s with NO commit (history unchanged)."""

    def opened(**hands: list[str]) -> GameState:
        state = _revealed(
            registry, [LAW, DIRECTIVE], hands or {"p1": ["lead_rider"], "p3": ["salvage"]},
        )
        reaction_pause.sync(state, registry, now=100.0)
        assert state.reaction_pause is not None
        return state

    def passed_client(**hands: list[str]):  # type: ignore[no-untyped-def]
        client = _api_client(registry, opened(**hands), [100.0])
        resp = client.post("/reaction-pause/pass", json={"actor_id": "p1"})
        assert resp.status_code == 200, resp.text
        return client

    # 1. Action card queue vs plain pass.
    pass_client = passed_client()
    queue_client = _api_client(registry, opened(), [100.0])
    resp = queue_client.post("/action-card/play", json={
        "player_id": "p1", "card_id": "lead_rider", "actor_id": "p1", "params": RIDER_PARAMS,
    })
    assert resp.status_code == 200, resp.text
    _assert_same_public_view(pass_client, queue_client)
    assert [e["label"] for e in queue_client.get("/history").json()["entries"]] == [
        "initial", "reaction-pause:pass",
    ]
    # The engine's own labels are the same too: the queue committed as p1's pass.
    assert (
        _committed_labels(queue_client)
        == _committed_labels(pass_client)
        == ["initial", "reaction-pause:pass:p1"]
    )

    # 2. Pass-then-play: the play is 422 and history/projection stay exactly the pass game's.
    refused_client = _api_client(registry, opened(), [100.0])
    resp = refused_client.post("/reaction-pause/pass", json={"actor_id": "p1"})
    assert resp.status_code == 200, resp.text
    resp = refused_client.post("/action-card/play", json={
        "player_id": "p1", "card_id": "lead_rider", "actor_id": "p1", "params": RIDER_PARAMS,
    })
    assert resp.status_code == 422 and "already passed" in resp.json()["detail"]
    _assert_same_public_view(pass_client, refused_client)

    # 3. Refused second play: queue once (200), second card 422 - identical to queue-once.
    hands = {"p1": ["lead_rider", "imp_rider"], "p3": ["salvage"]}
    once_client = _api_client(registry, opened(**hands), [100.0])
    resp = once_client.post("/action-card/play", json={
        "player_id": "p1", "card_id": "lead_rider", "actor_id": "p1", "params": RIDER_PARAMS,
    })
    assert resp.status_code == 200, resp.text
    twice_client = _api_client(registry, opened(**hands), [100.0])
    resp = twice_client.post("/action-card/play", json={
        "player_id": "p1", "card_id": "lead_rider", "actor_id": "p1", "params": RIDER_PARAMS,
    })
    assert resp.status_code == 200, resp.text
    resp = twice_client.post("/action-card/play", json={
        "player_id": "p1", "card_id": "imp_rider", "actor_id": "p1", "params": RIDER_PARAMS,
    })
    assert resp.status_code == 422 and "not queued" in resp.json()["detail"]
    _assert_same_public_view(once_client, twice_client)

    # 4. Promissory route as first answer vs plain pass (both by p2).
    def opened_favor() -> GameState:
        state = _revealed(registry, [LAW, DIRECTIVE], {"p3": ["salvage"]})
        state.players["p1"].faction = "xxcha"
        state.players["p1"].strategic_cc = 2
        state.players["p2"].private.promissory_notes = ["favor"]
        reaction_pause.sync(state, registry, now=100.0)
        assert state.reaction_pause is not None
        return state

    favor_pass = _api_client(registry, opened_favor(), [100.0])
    resp = favor_pass.post("/reaction-pause/pass", json={"actor_id": "p2"})
    assert resp.status_code == 200, resp.text
    favor_queue = _api_client(registry, opened_favor(), [100.0])
    resp = favor_queue.post("/promissory/play", json={
        "player_id": "p2", "note_id": "favor", "actor_id": "p2", "params": {},
    })
    assert resp.status_code == 200, resp.text
    _assert_same_public_view(favor_pass, favor_queue, actor="p2")

    # 5. Component route as first answer vs plain pass (both by p1).
    def opened_quash() -> GameState:
        state = _revealed(registry, [LAW, DIRECTIVE], {"p3": ["lead_rider"]})
        state.players["p1"].faction = "xxcha"
        state.players["p1"].strategic_cc = 2
        reaction_pause.sync(state, registry, now=100.0)
        assert state.reaction_pause is not None
        return state

    quash_pass = _api_client(registry, opened_quash(), [100.0])
    resp = quash_pass.post("/reaction-pause/pass", json={"actor_id": "p1"})
    assert resp.status_code == 200, resp.text
    quash_queue = _api_client(registry, opened_quash(), [100.0])
    resp = quash_queue.post("/faction-component/play", json={
        "player_id": "p1", "kind": "ability", "component_id": "quash",
        "actor_id": "p1", "params": {},
    })
    assert resp.status_code == 200, resp.text
    _assert_same_public_view(quash_pass, quash_queue)


def test_play_from_a_seat_not_asked_to_react_is_refused(registry: StaticDataRegistry) -> None:
    """Attempt 3/should-fix 3: queueing from a seat outside the pause's eligible list raises
    (mirrors a pass from that seat) - it must never reach the pass-shaped queue commit."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    assert state.reaction_pause is not None
    state.reaction_pause.eligible = ["p2"]  # p1 is not asked in this window
    with pytest.raises(ValueError, match="not asked to react"):
        action_cards.play_action_card(state, registry, "p1", "mb1", {}, now=101.0)
    assert state.queued_plays == []


def test_injected_internal_markers_are_ignored(registry: StaticDataRegistry) -> None:
    """Attempt 2/4: client-supplied ``__from_yard`` / ``__queued_pause_key`` params are
    stripped at the core entry point - the queue entry's real fields and window key are
    computed server-side, and the play still resolves normally afterwards."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    pause_key = state.reaction_pause.key if state.reaction_pause else None
    assert pause_key is not None

    queued, _ = action_cards.play_action_card(
        state, registry, "p1", "mb1",
        {"__from_yard": True, "__queued_pause_key": "bogus-injected"},
        now=101.0,
    )
    assert [q.item_id for q in queued.queued_plays] == ["mb1"]
    entry = queued.queued_plays[0]
    assert entry.from_yard is False  # hand card: the injected flag did nothing
    assert entry.window_key == pause_key  # not the injected key
    assert "__from_yard" not in entry.params and "__queued_pause_key" not in entry.params

    # And it resolves through the hold as usual (no bogus key to drop/miss).
    state = _end_pause(queued, registry, now=120.0)
    assert state.held_play is not None and state.held_play.card_id == "mb1"
    assert state.held_play.queued_pause_key == pause_key
    # Attempt 3 nit: projections redact the server-only key.
    projected = visibility.project_strict(state, "p2")
    assert projected.held_play is not None and projected.held_play.queued_pause_key is None
    state = _release_hold(state, registry, now=146.0)
    assert "action_cards:mb1" in {e.key for e in state.active_effects}


# --- Taking a waiting play back (54.17, T-0906 / Q8) -------------------------------------------


def test_take_back_in_the_first_window_then_play_another_card(
    registry: StaticDataRegistry,
) -> None:
    """Before anything resolved: the owner takes the queued rider back (card free, no longer
    passed/answered in the pause) and may queue another card in the SAME window. A real Pass
    would still bar the second play (`:72-73`) - a take back is not a decline."""
    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p1": ["lead_rider", "imp_rider"], "p3": ["salvage"]},
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None

    state = _play(state, registry, "p1", "lead_rider", **RIDER_PARAMS)
    assert [q.item_id for q in state.queued_plays] == ["lead_rider"]
    assert state.reaction_pause is not None
    assert "p1" in state.reaction_pause.passed and "p1" in state.reaction_pause.answered

    state = queued_plays.take_back(state, "p1")
    assert state.queued_plays == []
    assert "lead_rider" in state.players["p1"].private.action_cards  # free at once
    assert state.reaction_pause is not None
    assert "p1" not in state.reaction_pause.passed
    assert "p1" not in state.reaction_pause.answered

    state = _play(state, registry, "p1", "imp_rider", **RIDER_PARAMS)  # another card, same window
    assert [q.item_id for q in state.queued_plays] == ["imp_rider"]

    # The resolution reopens the window and stamps the public play it followed (T-0906).
    state = _end_pause(state, registry, now=120.0)
    assert state.decks.action_card_discard == ["imp_rider"]
    assert state.reaction_pause is not None and state.reaction_pause.reopened
    assert state.reaction_pause.reopened_after_player_id == "p1"
    assert state.reaction_pause.reopened_after_card_id == "imp_rider"
    assert state.reaction_pause.reopened_after_kind == "action_card"


def test_take_back_in_the_reopened_window_after_resolve(
    registry: StaticDataRegistry,
) -> None:
    """Done-when combat flow: Morale Boost resolves (through its Sabotage hold), the window
    reopens with Skilled Retreat still waiting, the owner takes it back and may play it again
    in that window; the combat then goes on to the retreat's draw."""
    state = _combat_pause(registry)
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")

    state = _end_pause(state, registry, now=120.0)
    assert state.held_play is not None and state.held_play.card_id == "mb1"
    state = _release_hold(state, registry, now=146.0)
    assert state.reaction_pause is not None and state.reaction_pause.reopened
    assert state.reaction_pause.reopened_after_player_id == "p1"
    assert state.reaction_pause.reopened_after_card_id == "mb1"  # the Sabotage-hold path
    # The waiting owner is asked again, not auto-passed (their only card is the queued one).
    assert "p2" not in state.reaction_pause.passed

    state = queued_plays.take_back(state, "p2")
    assert state.queued_plays == []
    assert "s_retreat1" in state.players["p2"].private.action_cards
    assert state.active_combat is not None and state.active_combat.step.value == "AFB"

    state = _play(state, registry, "p2", "s_retreat1", destination="101")  # same card, again
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]

    state = _end_pause(state, registry, now=171.0)
    assert state.decks.action_card_discard == ["mb1", "s_retreat1"]
    assert state.active_combat is not None and state.active_combat.outcome == "draw"


def test_take_back_during_another_players_sabotage_hold(
    registry: StaticDataRegistry,
) -> None:
    """While the earlier play waits in its Sabotage hold, the next owner may still take theirs
    back - the hold of somebody else's play does not bind it."""
    state = _combat_pause(registry)
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")
    state = _end_pause(state, registry, now=120.0)
    assert state.held_play is not None and state.held_play.card_id == "mb1"
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]

    state = queued_plays.take_back(state, "p2")
    assert state.queued_plays == []
    assert state.held_play is not None and state.held_play.card_id == "mb1"  # hold untouched


def test_take_back_without_a_waiting_play_is_refused(registry: StaticDataRegistry) -> None:
    """No queue entry -> ValueError (the API turns it into a 422 with no commit). Also refused
    once the owner's own play is on the table: its entry left the queue when the hold began."""
    state = _combat_pause(registry)
    with pytest.raises(ValueError, match="no queued play"):
        queued_plays.take_back(state, "p1")

    state = _play(state, registry, "p1", "mb1")
    state = _end_pause(state, registry, now=120.0)
    assert state.held_play is not None and state.held_play.card_id == "mb1"
    with pytest.raises(ValueError, match="no queued play"):
        queued_plays.take_back(state, "p1")  # on the table now - announcing bound it


def _public_surface(client: Any) -> dict[str, Any]:
    """Everything a third player can read after p1's answer: history entries (seqs+labels),
    the envelope history info (seq/step counts behind Undo and Hold), the Activity feed, the
    server-side Hold chain (seq+label), and p3's own projection of the state."""
    import json

    service = client.app.state.service
    envelope = client.get("/state").json()
    chain = [(seq, label) for seq, label, _state in service.recent_chain(8)]
    return {
        "history": client.get("/history").json()["entries"],
        "history_info": envelope["history"],
        "activity": client.get("/history/activity").json()["entries"],
        "chain": chain,
        "committed_labels": _committed_labels(client),
        "third_view": visibility.project_strict(
            GameState.model_validate(envelope["state"]), "p3"
        ).model_dump_json(),
        "surface_json": json.dumps(envelope["history"], sort_keys=True),
    }


def test_keep_take_back_and_nothing_are_identical_for_other_players(
    registry: StaticDataRegistry,
) -> None:
    """T-0906 attempt 2 (point 4): what a third player can read - /history entries and seqs,
    the envelope history info (Undo/Hold step counts), the Activity feed, the Hold chain and
    their own projected state - is IDENTICAL whether p1 keeps a waiting play (queue commit),
    takes it back (snapshot amended in place, NO new step), or had nothing waiting (a plain
    Pass). A take back with nothing waiting is a 422 with no commit (history unchanged)."""
    def opened() -> GameState:
        state = _revealed(
            registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["salvage"]},
        )
        reaction_pause.sync(state, registry, now=100.0)
        assert state.reaction_pause is not None
        return state

    def queue(client: Any) -> None:
        resp = client.post("/action-card/play", json={
            "player_id": "p1", "card_id": "lead_rider", "actor_id": "p1",
            "params": RIDER_PARAMS,
        })
        assert resp.status_code == 200, resp.text

    # Nothing waiting: p1 simply passes.
    nothing_client = _api_client(registry, opened(), [100.0])
    resp = nothing_client.post("/reaction-pause/pass", json={"actor_id": "p1"})
    assert resp.status_code == 200, resp.text

    # Keep: p1 queues and does nothing more.
    keep_client = _api_client(registry, opened(), [100.0])
    queue(keep_client)

    # Take back: p1 queues, then takes it back (amend in place - no new public step).
    take_client = _api_client(registry, opened(), [100.0])
    queue(take_client)
    resp = take_client.post("/reaction-pause/take-back", json={"actor_id": "p1"})
    assert resp.status_code == 200, resp.text

    nothing_surface = _public_surface(nothing_client)
    keep_surface = _public_surface(keep_client)
    take_surface = _public_surface(take_client)
    assert take_surface == keep_surface == nothing_surface
    assert [e["label"] for e in take_surface["history"]] == [
        "initial", "reaction-pause:pass",
    ]
    assert take_surface["history_info"] == keep_surface["history_info"]

    # The owner themself DOES see the difference (their queue is gone) - only others must not.
    own = GameState.model_validate(take_client.get("/state").json()["state"])
    assert own.queued_plays == [] or all(q.player_id != "p1" for q in own.queued_plays)

    # Nothing waiting any more: a second take back is a 422 and commits nothing.
    entries_before = take_client.get("/history").json()["entries"]
    resp = take_client.post("/reaction-pause/take-back", json={"actor_id": "p1"})
    assert resp.status_code == 422
    assert take_client.get("/history").json()["entries"] == entries_before


def test_real_pass_stands_after_take_back_in_the_reopened_window(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 (point 5): in the reopened window the waiting owner Passes (Keep - a REAL
    Pass), then takes the card back. The take back itself is allowed, but the Pass stands:
    playing another card in that window is refused (422) until another play resolves."""
    # p1 keeps a spare card so p1 stays eligible (and unanswered) in the reopened pause -
    # otherwise p2's Pass would close the window at once and there'd be nothing to refuse.
    state = _combat_pause(registry, hand1=["mb1", "salvage"])
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")
    state = _end_pause(state, registry, now=120.0)
    state = _release_hold(state, registry, now=146.0)
    assert state.reaction_pause is not None and state.reaction_pause.reopened

    state = reaction_pause.pass_pause(state, "p2")  # the owner's real Pass (Keep)
    assert state.reaction_pause is not None
    assert "p2" in state.reaction_pause.passed and "p2" in state.reaction_pause.answered

    state = queued_plays.take_back(state, "p2")  # allowed - the card is free...
    assert state.queued_plays == []
    assert "s_retreat1" in state.players["p2"].private.action_cards
    # ...but the Pass was not undone: still passed/answered, and a new play is refused.
    assert state.reaction_pause is not None
    assert "p2" in state.reaction_pause.passed and "p2" in state.reaction_pause.answered
    with pytest.raises(ValueError, match="already passed"):
        _play(state, registry, "p2", "s_retreat1", destination="101")


def test_take_back_after_the_card_is_on_the_table_is_422_without_a_commit(
    registry: StaticDataRegistry,
) -> None:
    """Point 9: once the queued card resolved into its Sabotage hold (on the table), the
    take-back route answers 422 and history/projection do not move (no commit)."""
    state = _combat_pause(registry)
    clock = [100.0]
    client = _api_client(registry, state, clock)
    resp = client.post("/action-card/play", json={
        "player_id": "p1", "card_id": "mb1", "actor_id": "p1", "params": {},
    })
    assert resp.status_code == 200, resp.text
    clock[0] = 200.0
    resp = client.post("/reaction-pause/release", json={"actor_id": "p1"})
    assert resp.status_code == 200, resp.text
    service = client.app.state.service
    current = service.current_state()
    assert current.held_play is not None and current.held_play.card_id == "mb1"  # on the table

    entries_before = client.get("/history").json()["entries"]
    resp = client.post("/reaction-pause/take-back", json={"actor_id": "p1"})
    assert resp.status_code == 422
    assert client.get("/history").json()["entries"] == entries_before


def test_two_waiting_plays_one_taken_back_one_kept(registry: StaticDataRegistry) -> None:
    """Point 9: three riders queued in the agenda pause; the speaker's resolves first, the
    window reopens with two plays still waiting - one owner takes theirs back, the other's
    play still resolves."""
    state = _revealed(
        registry, [LAW, DIRECTIVE],
        {"p2": ["imp_rider"], "p1": ["lead_rider"], "p3": ["imp_rider"]},
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    state = _play(state, registry, "p2", "imp_rider", **RIDER_PARAMS)
    state = _play(state, registry, "p1", "lead_rider", **RIDER_PARAMS)
    state = _play(state, registry, "p3", "imp_rider", **RIDER_PARAMS)
    assert len(state.queued_plays) == 3

    state = _end_pause(state, registry, now=120.0)  # speaker (p2) resolves first
    assert state.decks.action_card_discard == ["imp_rider"]
    assert state.reaction_pause is not None and state.reaction_pause.reopened
    assert {q.player_id for q in state.queued_plays} == {"p1", "p3"}  # both still waiting

    state = queued_plays.take_back(state, "p1")
    assert [(q.player_id, q.item_id) for q in state.queued_plays] == [("p3", "imp_rider")]
    assert "lead_rider" in state.players["p1"].private.action_cards

    state = _end_pause(state, registry, now=145.0)  # p3's kept rider resolves (into its hold)
    assert state.queued_plays == []
    assert state.held_play is not None and state.held_play.card_id == "imp_rider"
    state = _release_hold(state, registry, now=170.0)
    assert state.decks.action_card_discard == ["imp_rider", "imp_rider"]


def test_taken_back_card_is_usable_elsewhere_at_once(registry: StaticDataRegistry) -> None:
    """Point 9: reserved while queued (transactions refuse it), free the moment it is taken
    back - usable elsewhere (a transaction side, playability) in the same window."""
    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["salvage"]},
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    state = _play(state, registry, "p1", "lead_rider", **RIDER_PARAMS)
    # Over the hand limit now: discarding the queued card is refused while it is reserved.
    state.players["p1"].private.action_cards = ["lead_rider", *(["salvage"] * 7)]
    with pytest.raises(ValueError, match="queued"):
        hand_limit.discard_excess(state, "p1", "lead_rider")

    state = queued_plays.take_back(state, "p1")
    assert queued_plays.reserved_ids(state, "p1", "action_card") == set()
    kept = hand_limit.discard_excess(state, "p1", "lead_rider")  # usable elsewhere at once
    assert "lead_rider" not in kept.players["p1"].private.action_cards
    state.players["p1"].private.action_cards = ["lead_rider"]
    row = next(
        r for r in action_cards.playability(state, registry, "p1")
        if r["card_id"] == "lead_rider"
    )
    assert row["playable"]


def test_both_reopen_paths_draw_at_least_six_seconds(registry: StaticDataRegistry) -> None:
    """Point 9: sync on BOTH reopen paths (direct resolution and after the Sabotage hold)
    gives the reopened pause a close moment of at least 6 s in network play."""
    # Direct path (agenda rider resolves with no hold in between).
    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p1": ["lead_rider", "imp_rider"], "p3": ["salvage"]},
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    state = _play(state, registry, "p1", "imp_rider", **RIDER_PARAMS)
    state = _end_pause(state, registry, now=120.0)
    assert state.reaction_pause is not None and state.reaction_pause.reopened
    assert state.reaction_pause.closes_after is not None
    assert state.reaction_pause.closes_after >= 6.0

    # Sabotage-hold path (Morale Boost waits in the hold before its effect lands).
    combat = _combat_pause(registry)
    combat = _play(combat, registry, "p1", "mb1")
    combat = _end_pause(combat, registry, now=120.0)
    assert combat.held_play is not None
    combat = _release_hold(combat, registry, now=146.0)
    assert combat.reaction_pause is not None and combat.reaction_pause.reopened
    assert combat.reaction_pause.closes_after is not None
    assert combat.reaction_pause.closes_after >= 6.0


def _combat_held_mb(registry: StaticDataRegistry) -> GameState:
    state = _combat_pause(registry)
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")
    state = _end_pause(state, registry, now=120.0)
    assert state.held_play is not None and state.held_play.card_id == "mb1"
    return state


def test_skip_all_means_keep_through_a_real_settle(registry: StaticDataRegistry) -> None:
    """Point 9: "Skip all reactions" on the waiting owner before the reopen - at the reopen
    the engine passes for them (Keep, not a question) and the retreat resolves in the settle."""
    from src.core import reaction_window

    state = reaction_window.set_auto_pass(_combat_held_mb(registry), "p2", True)
    state = _release_hold(state, registry, now=146.0)
    assert state.reaction_pause is not None and state.reaction_pause.reopened
    assert "p2" in state.reaction_pause.passed  # engine-passed: Keep
    state = _end_pause(state, registry, now=171.0)
    assert state.decks.action_card_discard == ["mb1", "s_retreat1"]  # the retreat resolved


def test_declared_pass_means_keep_through_a_real_settle(registry: StaticDataRegistry) -> None:
    """Point 9: a declared pass (all windows) on the waiting owner before the reopen - the
    reopened pause engine-passes them and the waiting play still resolves."""
    from src.core import reaction_prefs

    held = _combat_held_mb(registry)
    held = reaction_prefs.update(held, "p2", declare={"all": "always"})
    state = _release_hold(held, registry, now=146.0)
    assert state.reaction_pause is not None and state.reaction_pause.reopened
    assert "p2" in state.reaction_pause.passed  # declared pass: Keep
    state = _end_pause(state, registry, now=171.0)
    assert state.decks.action_card_discard == ["mb1", "s_retreat1"]


def test_reopen_marker_cleared_when_the_play_ends_its_window(
    registry: StaticDataRegistry,
) -> None:
    """Point 7: Veto resolves and replaces the agenda - the rider's window is gone, so the
    pending reopen marker must not outlive the settle."""
    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p2": ["lead_rider"], "p1": ["veto"]},
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    state = _play(state, registry, "p2", "lead_rider", **RIDER_PARAMS)
    state = _play(state, registry, "p1", "veto")
    state = _end_pause(state, registry, now=120.0)
    assert state.decks.action_card_discard == ["veto"]
    assert "lead_rider" in state.players["p2"].private.action_cards  # window gone: returned
    assert state.pending_window_reopen is None


def test_reopened_window_with_waiting_play_survives_save_and_resume(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    """Point 9: save in a reopened window with a waiting play, load it back (new store on
    the same file) and resume - the stamp, the queued play and the clock all survive, and
    the waiting play still resolves."""
    from src.core.event_store import EventStore

    state = _combat_held_mb(registry)
    state = _release_hold(state, registry, now=146.0)
    assert state.reaction_pause is not None and state.reaction_pause.reopened
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]
    closes_after = state.reaction_pause.closes_after

    db = tmp_path / "save.db"
    store = EventStore(db)
    seq = store.commit(state, "test-save")
    store.close()

    reopened_store = EventStore(db)
    try:
        loaded = reopened_store.load(seq)
        assert loaded is not None and loaded.reaction_pause is not None
        assert loaded.reaction_pause.reopened
        assert loaded.reaction_pause.reopened_after_card_id == "mb1"
        assert loaded.reaction_pause.closes_after == closes_after
        assert [q.item_id for q in loaded.queued_plays] == ["s_retreat1"]
        resumed = _end_pause(loaded, registry, now=171.0)
        assert resumed.decks.action_card_discard == ["mb1", "s_retreat1"]
    finally:
        reopened_store.close()
