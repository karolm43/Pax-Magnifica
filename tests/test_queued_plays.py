"""Plays during a protective pause are queued and resolve in rule order (RULES.md 54.17, T-0316).

Covers: queueing in the grouped combat round-start pause (active player first), the one-pending-
play-per-player rule with its private notice, WHEN before AFTER in the merged agenda pause
(Veto beating a rider queued by the speaker), a window that disappears returning the rest of the
queue to hand, privacy (projection + web-data), reserved-card exclusions (playability, hand
limit, transactions, Hold candidates), Sabotage answering a resolved queued card, ordering
helpers per phase, and the bot behaviour (queued card leaves legal plays, the seat passes).
"""

from __future__ import annotations

import pytest

from src.core import (
    action_cards,
    battle,
    board_graph,
    card_draw,
    card_hold,
    hand_limit,
    queued_plays,
    reaction_pause,
    step_settle,
    transaction,
    visibility,
)
from src.core.game_state import GameState, Phase, QueuedPlay
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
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


def _full_length(state: GameState) -> GameState:
    """Deterministic full-length pauses: 5 s, quick closing off."""
    state.quick_reaction_windows = False
    state.reaction_window_seconds = 5
    return state


def _combat_pause(registry: StaticDataRegistry, **hands: list[str]) -> GameState:
    """Round-1 space combat paused before AFB (the grouped pause point, T-0312)."""
    state = _full_length(_combat_state(
        {"destroyer": 2}, {"cruiser": 1},
        hand1=hands.get("hand1", ["mb1"]), hand2=hands.get("hand2", ["s_retreat1"]),
    ))
    started = battle.start_combat(state, _grid(), registry)
    started.decks.action_card_deck = ["mb1", "sabo1", "s_retreat1"]  # Sabotage is possible (53.6)
    reaction_pause.sync(started, registry, now=100.0)
    assert started.reaction_pause is not None
    return started


def _end_pause(state: GameState, registry: StaticDataRegistry, now: float) -> GameState:
    """Let the open pause elapse, resolve the next queued play, and re-sync (the settle cadence)."""
    if state.reaction_pause is not None:
        state = reaction_pause.release(state, now=now)
    state = queued_plays.resolve_next(state, registry, now)
    reaction_pause.sync(state, registry, now)
    return state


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

    Rule order (action phase: initiative from the active player) resolves Morale Boost first,
    a new pause opens, then Skilled Retreat resolves and ends the combat in a draw.
    """
    state = _combat_pause(registry)

    state = _play(state, registry, "p2", "s_retreat1", destination="101")  # defender clicks first
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]
    assert "s_retreat1" in state.players["p2"].private.action_cards  # still in hand (reserved)
    assert state.active_combat is not None and state.active_combat.step.value == "AFB"

    state = _play(state, registry, "p1", "mb1")
    assert {q.item_id for q in state.queued_plays} == {"mb1", "s_retreat1"}

    state = _end_pause(state, registry, now=105.0)
    # Morale Boost (active player) resolved FIRST despite being queued second.
    assert "action_cards:mb1" in {e.key for e in state.active_effects}
    assert state.decks.action_card_discard == ["mb1"]
    assert [q.item_id for q in state.queued_plays] == ["s_retreat1"]  # still pending
    assert state.reaction_pause is not None  # a fresh pause for the same window
    assert state.active_combat is not None and state.active_combat.step.value == "AFB"

    state = _end_pause(state, registry, now=110.0)
    assert state.queued_plays == []
    assert state.decks.action_card_discard == ["mb1", "s_retreat1"]
    assert state.systems["101"].space_units["p2"] == {"cruiser": 1}
    assert state.active_combat is not None and state.active_combat.outcome == "draw"


def test_second_play_in_the_same_pause_is_refused_with_a_notice(
    registry: StaticDataRegistry,
) -> None:
    """A6 (user decision 2026-12-11): one pending queued play per player.

    The second card stays in hand with a private notice; only after the first play resolved
    (and a new pause opened) can the player queue the second card.
    """
    state = _full_length(_revealed(
        registry, [LAW, DIRECTIVE], {"p1": ["lead_rider", "imp_rider"]},
    ))
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None

    state = _play(state, registry, "p1", "lead_rider", **RIDER_PARAMS)
    assert [q.item_id for q in state.queued_plays] == ["lead_rider"]

    refused = _play(state, registry, "p1", "imp_rider", **RIDER_PARAMS)
    assert [q.item_id for q in refused.queued_plays] == ["lead_rider"]  # nothing new queued
    assert "imp_rider" in refused.players["p1"].private.action_cards  # stays in hand
    notices = refused.players["p1"].private.reaction_prefs.notices
    assert any("not queued" in notice.reason for notice in notices)

    state = _end_pause(refused, registry, now=105.0)
    assert state.decks.action_card_discard == ["lead_rider"]  # the first rider resolved
    assert state.reaction_pause is not None  # fresh pause: the player may queue the second card

    state = _play(state, registry, "p1", "imp_rider", **RIDER_PARAMS)
    assert [q.item_id for q in state.queued_plays] == ["imp_rider"]
    state = _end_pause(state, registry, now=110.0)
    assert state.decks.action_card_discard == ["lead_rider", "imp_rider"]


def test_agenda_when_play_resolves_before_an_afterspeaker_rider(
    registry: StaticDataRegistry,
) -> None:
    """Moment priority beats phase order: the speaker's AFTER rider queued first still waits
    behind a later player's WHEN Veto. The Veto replaces the agenda, so the rider's window is
    gone and the rider returns to hand with a notice (the rest of the queue goes with it).
    """
    state = _full_length(_revealed(
        registry, [LAW, DIRECTIVE], {"p2": ["lead_rider"], "p1": ["veto"]},
    ))
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    assert state.speaker_id == "p2"  # speaker resolves FIRST in the agenda phase ...

    state = _play(state, registry, "p2", "lead_rider", **RIDER_PARAMS)  # speaker, AFTER card
    state = _play(state, registry, "p1", "veto")  # WHEN card by the last player in speaker order

    state = _end_pause(state, registry, now=105.0)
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

    state = _full_length(_revealed(
        registry, [LAW, DIRECTIVE], {"p3": ["salvage"]},
    ))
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

    state = _end_pause(state, registry, now=105.0)
    assert state.queued_plays == []
    assert state.agenda is not None and state.agenda.agenda_id == DIRECTIVE  # Quash resolved
    assert state.players["p1"].strategic_cc == tokens_before - 1


def test_quick_close_cannot_strand_the_rest_of_the_queue(
    registry: StaticDataRegistry,
) -> None:
    """Regression (reviewer T-0316 attempt 2): with quick windows and jitter 0 the re-pause
    after Morale Boost quick-closes inside the same settle - Skilled Retreat must still resolve
    in that settle, never stranded behind the AFB roll its pause was protecting."""
    state = _combat_state({"destroyer": 2}, {"cruiser": 1}, hand1=["mb1"], hand2=["s_retreat1"])
    state.quick_reaction_windows = True
    state.reaction_jitter_seconds = 0.0  # an all-passed window closes at once, no bluff moment
    state.reaction_window_seconds = 5
    started = battle.start_combat(state, _grid(), registry)
    started.decks.action_card_deck = ["mb1", "sabo1", "s_retreat1"]
    reaction_pause.sync(started, registry, now=100.0)
    assert started.reaction_pause is not None

    state = _play(started, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")
    assert len(state.queued_plays) == 2

    released = reaction_pause.release(state, now=105.0)
    settled = step_settle.settle_step(released, registry, 105.0, "reaction-pause:release")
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
    state = _full_length(_revealed(
        registry, [LAW, DIRECTIVE],
        {"p2": ["lead_rider", "lead_rider"], "p3": ["imp_rider"], "p1": ["sanction"]},
    ))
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
    refused = _play(state, registry, "p2", "lead_rider", **RIDER_PARAMS)  # Alice tries #2 now
    assert [q.item_id for q in refused.queued_plays] == ["lead_rider"]
    assert refused.players["p2"].private.action_cards == ["lead_rider", "lead_rider"]  # both stay
    assert any(
        "not queued" in n.reason
        for n in refused.players["p2"].private.reaction_prefs.notices
    )
    state = _play(refused, registry, "p3", "imp_rider", outcome="for")  # Bob #1
    state = _play(state, registry, "p1", "sanction", outcome="for")  # Cheng #1
    assert len(state.queued_plays) == 3

    def riders(done: GameState) -> list[str]:
        played = {"lead_rider", "imp_rider", "sanction"}
        return [c for c in done.decks.action_card_discard if c in played]

    state = _end_pause(state, registry, now=105.0)  # Alice #1 resolves; fresh pause opens
    assert riders(state) == ["lead_rider"]
    assert state.reaction_pause is not None

    state = _play(state, registry, "p2", "lead_rider", **RIDER_PARAMS)  # Alice queues #2 NOW
    assert [(q.player_id, q.ordinal) for q in state.queued_plays if q.player_id == "p2"] == [
        ("p2", 1)
    ]

    state = _end_pause(state, registry, now=110.0)  # Bob #1 (ordinal 0) before Alice #2
    assert riders(state) == ["lead_rider", "imp_rider"]
    state = _end_pause(state, registry, now=115.0)  # Cheng #1
    assert riders(state) == ["lead_rider", "imp_rider", "sanction"]
    state = _end_pause(state, registry, now=120.0)  # Alice #2 resolves LAST
    assert riders(state) == ["lead_rider", "imp_rider", "sanction", "lead_rider"]
    assert state.queued_plays == []
    assert state.queued_play_passes == {} and state.queued_play_chain == ""  # chain drained+reset


def test_random_discard_and_steal_skip_reserved_cards(
    registry: StaticDataRegistry,
) -> None:
    """A queued (reserved) card is invisible to random discard/steal pools, so the queued play
    can still resolve - and its "returned to your hand" notice stays truthful."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1", "salvage"])
    state = _play(state, registry, "p1", "mb1")
    state = _play(state, registry, "p2", "s_retreat1", destination="101")

    chosen = card_draw.discard_random_action_cards(state, "p1", 3)
    assert chosen == []  # the only card in hand is the reserved Morale Boost
    assert state.players["p1"].private.action_cards == ["mb1"]

    stolen = card_draw.take_random_action_card(state, "p2", "p1")
    assert stolen == "salvage"  # the reserved retreat was skipped
    assert "s_retreat1" in state.players["p2"].private.action_cards


def test_first_n_discard_skips_reserved_and_notice_stays_truthful(
    registry: StaticDataRegistry,
) -> None:
    """``discard_action_cards`` (engine-chosen first-N) skips reserved cards; a reserved card
    the player explicitly discards as a chosen cost is NOT silently filtered, and the
    return-to-hand notice must then not claim the card is back in hand."""
    state = _combat_pause(registry, hand1=["mb1", "salvage", "imp_rider"], hand2=[])
    state = _play(state, registry, "p1", "mb1")

    discarded = card_draw.discard_action_cards(state, "p1", 2)
    assert discarded == ["salvage", "imp_rider"]  # engine-chosen pool skipped the reserved mb1
    assert state.players["p1"].private.action_cards == ["mb1"]

    # The player explicitly discards the reserved card as a chosen cost: honoured, not filtered.
    card_draw.discard_chosen_action_cards(state, "p1", ["mb1"])
    assert state.players["p1"].private.action_cards == []

    state = _end_pause(state, registry, now=105.0)
    assert state.queued_plays == []
    reasons = [n.reason for n in state.players["p1"].private.reaction_prefs.notices]
    assert any("did not resolve" in reason for reason in reasons)
    assert not any("returned to your hand" in reason for reason in reasons)


def test_component_return_notice_never_claims_a_hand(registry: StaticDataRegistry) -> None:
    """A component queued play that becomes illegal (Quash without a strategy token at
    resolution) returns with a truthful notice - a component is never "in hand"."""
    from src.core import faction_components

    state = _full_length(_revealed(registry, [LAW, DIRECTIVE], {"p3": ["salvage"]}))
    state.players["p1"].faction = "xxcha"
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    state, _implemented = faction_components.play(state, registry, "p1", "ability", "quash")
    assert [q.kind for q in state.queued_plays] == ["component"]

    state.players["p1"].strategic_cc = 0  # Quash needs a strategy token: illegal at resolution
    state = _end_pause(state, registry, now=105.0)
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
    """While queued, the card stays in hand but is out of playability, discards, transactions
    and the Sabotage Hold candidates (RULES.md 54.17)."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["s_retreat1"])
    state = _play(state, registry, "p1", "mb1")

    row = next(r for r in action_cards.playability(state, registry, "p1") if r["card_id"] == "mb1")
    assert not row["playable"] and "Queued" in row["reason"]

    state.players["p1"].private.action_cards = ["mb1", *(["salvage"] * 7)]  # over the limit of 7
    with pytest.raises(ValueError, match="queued"):
        hand_limit.discard_excess(state, "p1", "mb1")

    with pytest.raises(ValueError, match="queued"):
        transaction.validate_side(
            state, "p1", "p2", transaction.TransactionSide(action_cards=("mb1",)), "You",
        )

    # The other player's only card is their queued retreat: no Sabotage Hold candidate.
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    assert card_hold.eligible_players(state, "p1", "mb1") == []


def test_sabotage_still_answers_a_resolved_queued_card(registry: StaticDataRegistry) -> None:
    """A queued action card resolving after the pause goes through the Sabotage hold (53.6):
    the defender's Sabotage cancels Morale Boost before its effect lands."""
    state = _combat_pause(registry, hand1=["mb1"], hand2=["sabo1", "s_retreat1"])
    state = _play(state, registry, "p2", "s_retreat1", destination="101")
    state = _play(state, registry, "p1", "mb1")

    state = _end_pause(state, registry, now=105.0)
    assert state.held_play is not None and state.held_play.card_id == "mb1"  # waiting for Sabotage
    assert "action_cards:mb1" not in {e.key for e in state.active_effects}

    cancelled, _ = action_cards.play_action_card(state, registry, "p2", "sabo1", {}, now=106.0)
    assert cancelled.held_play is None
    assert "action_cards:mb1" not in {e.key for e in cancelled.active_effects}
    assert "mb1" in cancelled.decks.action_card_discard

    # The retreat is still queued behind the hold; it resolves in the next cycle.
    assert [q.item_id for q in cancelled.queued_plays] == ["s_retreat1"]
    state = _end_pause(cancelled, registry, now=115.0)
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


def test_bot_with_a_queued_play_passes_and_offers_nothing_else(
    registry: StaticDataRegistry,
) -> None:
    """An autonomous bot seat that queued its card: legal plays shrink to the pause pass."""
    from src.core.game_state import ControlType
    from src.engine import actions as act
    from src.engine.legal import legal_actions
    from src.engine.observation import observe

    state = _combat_pause(registry, hand1=["mb1", "imp_rider"], hand2=["salvage"])
    state.players["p1"].control_type = ControlType.BOT
    state.players["p1"].bot_autonomy = True

    queued, _ = action_cards.play_action_card(state, registry, "p1", "mb1", {}, now=101.0)
    assert [q.item_id for q in queued.queued_plays] == ["mb1"]

    ctx = act.EngineContext(registry=registry, grid=_grid(), now=101.0)
    candidates = legal_actions(observe(queued, ctx, "p1"), ctx)
    assert candidates, "the bot seat must still be able to pass the pause"
    assert all(a.kind == "reaction_pause_pass" for a in candidates)
