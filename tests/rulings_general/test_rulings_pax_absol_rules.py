"""PAX Absol rule changes (``docs/rules_pax/R_absol_rules.md``) - ruling by ruling.

Every test runs on the PAX content set (``variants.PAX``) through the real ``core`` path, so an
official-set proof never stands in for a PAX point. Several scenarios reuse the agenda helpers of
``tests/test_pax_agendas_0.py`` / ``_4`` (the same pattern those files use between themselves);
the assertions here are the Absol clauses of R_absol_rules, not the card effects.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    agenda_phase,
    agenda_tally,
    exhaust,
    rules_hooks,
    status_phase,
    strategic_action,
    strategy_phase,
    tactical,
    triggers,
    turn_flow,
    variants,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    AgendaVote,
    GameState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.pax_kit import bound_registry
from tests.test_pax_agendas_0 import (
    _abstain_all_then,
    _against_owners,
    _against_votes,
    _agenda_state,
    _all_against_then_confirm,
    _answer_all_single,
    _by_planet,
    _planet_by_influence,
    _planet_of,
    _play_ballots,
    _setup_equality,
    _setup_secret_note,
    _three_planets,
)
from tests.test_pax_agendas_4 import _resolve_current
from tests.test_pax_ruling_coverage import pax_ruling


def _pax(state: GameState) -> GameState:
    """Marks a hand-built state as a PAX game (the Absol rules read the content set)."""
    state.decks.content_set = variants.PAX
    return state


def _action_state(
    players: int, cards: dict[str, list[int]], active: str = "p1"
) -> GameState:
    ids = [f"p{index}" for index in range(1, players + 1)]
    return _pax(
        GameState(
            phase=Phase.ACTION,
            seating_order=ids,
            speaker_id="p2" if players > 1 else ids[0],
            active_player_id=active,
            players={
                pid: PlayerState(
                    player_id=pid, color=pid, strategy_cards=list(cards.get(pid, []))
                )
                for pid in ids
            },
        )
    )


def _pick_state(players: int = 3, *, speaker: str = "p1") -> GameState:
    ids = [f"p{index}" for index in range(1, players + 1)]
    return _pax(
        GameState(
            phase=Phase.STRATEGY,
            seating_order=ids,
            speaker_id=speaker,
            active_player_id=speaker,
            players={pid: PlayerState(player_id=pid, color=pid) for pid in ids},
        )
    )


def _complete_picks(
    state: GameState, registry: StaticDataRegistry, sequence: list[tuple[str, int]]
) -> GameState:
    for player_id, initiative in sequence:
        state = strategy_phase.pick_strategy_card(state, registry, player_id, initiative)
    return state


# ==================================================================== 3 Action Phase


@pax_ruling("R_absol_rules/3-action-phase/1")
def test_cannot_pass_until_every_strategy_card_is_exhausted() -> None:
    """3.4/3.4a: in a three- and a four-player game both chosen cards must be exhausted."""
    for players in (3, 4):
        state = _action_state(players, {"p1": [3, 5]})
        assert strategy_phase.pick_count(state) == 2  # both seated sizes choose two cards
        with pytest.raises(ValueError, match="Cannot pass before"):
            turn_flow.pass_turn(state, "p1")  # neither card played yet
        state.players["p1"].exhausted_strategy_cards = [3]
        with pytest.raises(ValueError, match="Cannot pass before"):
            turn_flow.pass_turn(state, "p1")  # one of two is still not enough
        state.players["p1"].exhausted_strategy_cards = [3, 5]
        passed = turn_flow.pass_turn(state, "p1")
        assert passed.players["p1"].passed


# ==================================================================== 5 Active System


def _luxarch_state(registry: StaticDataRegistry) -> GameState:
    """p1 holds Luxarch Treatise and already has a command token in system 000 (PAX)."""
    p1_planets = list(registry.systems["107"].planets)
    p2_planets = list(registry.systems["01"].planets)
    p1_system = SystemState(position="000", system_id="107")
    for planet in p1_planets:
        p1_system.planet_owners[planet] = "p1"
    p2_system = SystemState(position="001", system_id="01")
    for planet in p2_planets:
        p2_system.planet_owners[planet] = "p2"
    state = _pax(
        GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            seating_order=["p1", "p2"],
            players={
                "p1": PlayerState(
                    player_id="p1", color="red", faction="sol", home_position="000",
                    commodity_value=3,
                ),
                "p2": PlayerState(
                    player_id="p2", color="blue", faction="arborec", home_position="001",
                    commodity_value=2,
                ),
            },
            systems={"000": p1_system, "001": p2_system},
        )
    )
    state.players["p1"].relics = ["absol_luxarchtreatise"]
    state.systems["000"].command_tokens = ["p1"]
    state.players["p1"].tactical_cc = 2
    state.players["p1"].cc_reinf = 3
    return state


@pax_ruling("R_absol_rules/5-active-system/1")
def test_activation_with_an_own_token_still_spends_from_the_tactics_pool(
    pax_registry: StaticDataRegistry,
) -> None:
    """5.2a: Luxarch lets p1 activate its own-token system, but the token still comes out of
    the tactics pool and goes back to reinforcements instead of being placed."""
    state = _luxarch_state(pax_registry)
    # Without the relic the activation is simply illegal.
    bare = _luxarch_state(pax_registry)
    bare.players["p1"].relics = []
    with bound_registry(pax_registry), pytest.raises(
        ValueError, match="already contains your command token"
    ):
        tactical.activate_system(bare, HexGrid(), "000")
    with bound_registry(pax_registry):
        after = tactical.activate_system(state, HexGrid(), "000")
    assert after.active_system == "000"  # the system is activated ...
    assert after.players["p1"].tactical_cc == 1  # ... by a token spent from the tactics pool
    assert after.players["p1"].cc_reinf == 4  # ... returned to reinforcements
    assert after.systems["000"].command_tokens == ["p1"]  # no second token is placed
    assert "absol_luxarchtreatise" in after.players["p1"].exhausted_relics


# ==================================================================== 8 Agenda Phase


@pax_ruling("R_absol_rules/8-agenda-phase/1")
def test_emergency_sessions_resolve_one_at_a_time_after_the_second_agenda(
    pax_registry: StaticDataRegistry,
) -> None:
    """8.3a: after the second agenda, each Emergency Session copy in the common play area
    grants its agenda, one copy at a time, until every copy has resolved."""
    state = _agenda_state(
        pax_registry, card="absol_emergency1", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.agenda_deck = [
        "absol_emergency1", "absol_emergency2", "economic_equality", "plowshares",
        "mutiny", "conscription", "conventions",
    ]
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert state.agenda is not None
        assert state.agenda.agenda_id == "economic_equality"  # sessions are not agendas
        assert agenda_phase.agendas_this_phase(state) == 4  # two base + one per copy
        copies = [
            e for e in state.active_effects if e.key == agenda_phase.EMERGENCY_SESSION_KEY
        ]
        assert len(copies) == 2  # both copies wait in the common play area
        for number in (1, 2, 3):
            if state.agenda.step is AgendaStep.REVEAL:
                state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
            state = _resolve_current(state, pax_registry)
            state = _answer_all_single(
                agenda_phase.continue_agenda(state, pax_registry, "p2"), pax_registry
            )
            assert state.agenda is not None
            if number < 3:
                # Still another agenda to come: the second session has not run yet at
                # number 2, and the phase is certainly not complete.
                assert state.agenda.step is AgendaStep.REVEAL
                assert state.agenda.agenda_number == number + 1
        # The fourth agenda was the second session's: only now does the phase complete.
        assert state.agenda is not None
        if state.agenda.step is AgendaStep.REVEAL:
            state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = _resolve_current(state, pax_registry)
        state = _answer_all_single(
            agenda_phase.continue_agenda(state, pax_registry, "p2"), pax_registry
        )
        assert state.agenda is not None
        assert state.agenda.step is AgendaStep.COMPLETE
        assert {"absol_emergency1", "absol_emergency2"} <= set(state.decks.agenda_discard)
        assert not any(
            e.key == agenda_phase.EMERGENCY_SESSION_KEY for e in state.active_effects
        )


@pax_ruling("R_absol_rules/8-agenda-phase/2")
def test_abstaining_casts_no_votes_but_the_outcome_still_affects_the_abstainer(
    pax_registry: StaticDataRegistry,
) -> None:
    """8.14a: abstaining counts for no outcome, yet the resolved outcome still hits the
    abstainer (here: Anti-Intellectual Revolution "For" makes every "For" voter and every
    abstainer return a most-prerequisites technology)."""
    owners = _by_planet(_three_planets(pax_registry))
    state = _agenda_state(pax_registry, card="revolution", owners=owners)
    state.players["p1"].technologies = ["gd", "dxa", "amd"]
    state.players["p3"].technologies = ["gd", "amd"]
    state.players["p2"].technologies = ["da"]
    with bound_registry(pax_registry):
        state = _play_ballots(
            state, pax_registry, {"p3": "abstain", "p1": "for", "p2": "against"}
        )
        assert state.agenda is not None
        assert state.agenda.abstained == ["p3"]
        assert "p3" not in state.agenda.votes  # no votes cast for any outcome
        assert agenda_phase.totals(state.agenda)["for"] == 3  # only p1's planet counted
        choices = {"p1": "dxa", "p3": "gd"}
        for _ in range(10):
            if not state.pending_offers:
                break
            offer = state.pending_offers[0]
            if offer.player_id in choices:
                state = triggers.accept_offer(
                    state, offer.player_id, offer.id, {"tech": choices[offer.player_id]}
                )
            else:  # pragma: no cover - unexpected offer in this scenario
                state = _answer_all_single(state, pax_registry)
    assert state.players["p3"].technologies == ["amd"]  # the abstainer was affected
    assert state.players["p2"].technologies == ["da"]  # the "Against" voter was not


@pax_ruling("R_absol_rules/8-agenda-phase/5")
def test_a_player_who_cannot_vote_is_not_counted_among_the_voting_players(
    pax_registry: StaticDataRegistry,
) -> None:
    """8.16a: a player who cannot vote or has no votes is not counted among the players
    voting on the agenda - the read behind every "all players voted X" clause is
    ``counted_voters``. (The 8.14b abstainer half is the test below.)"""
    planets = _three_planets(pax_registry)
    # p3 owns no planet at all: max votes 0, so even its recorded pass does not count.
    p1_p2 = _by_planet({k: v for k, v in planets.items() if k != "p3"})
    state = _agenda_state(pax_registry, card="revolution", owners=p1_p2)
    with bound_registry(pax_registry):
        state = _play_ballots(state, pax_registry, {"p3": "abstain", "p1": "for", "p2": "for"})
    assert state.agenda is not None
    assert agenda_phase.max_votes(state, pax_registry, "p3") == 0
    assert agenda_phase.counted_voters(state, pax_registry) == ["p1", "p2"]

    # A blocked player is skipped outright and never lands in ``abstained``.
    state = _agenda_state(pax_registry, card="revolution", owners=_by_planet(planets))
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert state.agenda is not None
        state.agenda.blocked = ["p1"]
        state = agenda_phase.cast_vote(state, pax_registry, "p3", "for", [_planet_of(state, "p3")])
        assert agenda_phase.current_voter(state) == "p2"  # p1 (blocked) is skipped, not asked
        state = agenda_phase.cast_vote(state, pax_registry, "p2", "for", [_planet_of(state, "p2")])
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert agenda_phase.counted_voters(state, pax_registry) == ["p3", "p2"]
    assert state.agenda is not None
    assert "p1" not in state.agenda.abstained
    assert agenda_phase.voters_for(state, "for") == ["p3", "p2"]


def _answer_revolution_offers(
    state: GameState, registry: StaticDataRegistry, choices: dict[str, str]
) -> GameState:
    """Answers every Revolution return offer with the tied technology that player chooses."""
    for _ in range(10):
        if not state.pending_offers:
            break
        offer = state.pending_offers[0]
        if offer.player_id in choices:
            state = triggers.accept_offer(
                state, offer.player_id, offer.id, {"tech": choices[offer.player_id]}
            )
        else:  # pragma: no cover - unexpected offer in this scenario
            state = _answer_all_single(state, registry)
    return state


@pax_ruling("R_absol_rules/8-agenda-phase/3", "R_absol_rules/agenda-phase/1")
def test_a_no_votes_player_is_not_an_abstainer_for_outcome_effects(
    pax_registry: StaticDataRegistry,
) -> None:
    """8.14b and the Agenda Phase FAQ, the clause itself: a player with no votes to cast is
    NOT considered to have abstained - so no abstainer effect reaches them and they are not
    in the ``abstained`` list the outcome hooks read. Control first: an able abstainer with
    votes to cast IS affected by Revolution "For" (returns its best technology today)."""
    from src.core import active_effects
    from src.core.game_events import Duration

    planets = _three_planets(pax_registry)

    # Control: p3 owns a voting planet and chooses to abstain -> the effect reaches p3.
    state = _agenda_state(pax_registry, card="revolution", owners=_by_planet(planets))
    state.players["p1"].technologies = ["gd", "dxa", "amd"]
    state.players["p3"].technologies = ["gd", "amd"]
    state.players["p2"].technologies = ["da"]
    with bound_registry(pax_registry):
        state = _play_ballots(
            state, pax_registry, {"p3": "abstain", "p1": "for", "p2": "against"}
        )
        state = _answer_revolution_offers(state, pax_registry, {"p1": "dxa", "p3": "gd"})
    assert state.players["p3"].technologies == ["amd"]  # able abstainer: affected (control)

    # Unable: p3 owns no planet (max votes 0). Same ballots, same technologies - but 8.14b
    # says p3 did not abstain, so Revolution "For" must leave p3's technologies alone.
    p1_p2 = _by_planet({k: v for k, v in planets.items() if k != "p3"})
    state = _agenda_state(pax_registry, card="revolution", owners=p1_p2)
    state.players["p1"].technologies = ["gd", "dxa", "amd"]
    state.players["p3"].technologies = ["gd", "amd"]
    state.players["p2"].technologies = ["da"]
    with bound_registry(pax_registry):
        state = _play_ballots(
            state, pax_registry, {"p3": "abstain", "p1": "for", "p2": "against"}
        )
        state = _answer_revolution_offers(state, pax_registry, {"p1": "dxa", "p3": "gd"})
    assert state.players["p3"].technologies == ["gd", "amd"]  # no abstainer effect reached p3
    assert state.agenda is not None
    assert "p3" not in state.agenda.abstained  # not in the list the hooks read

    # Unable the other way (8.16b unused): p1 holds Absol's Political Secret from p2 but
    # abstains without using it. p3 (able) abstains and is affected; p1 must not be.
    giver_planet = _planet_by_influence(pax_registry, 3, set())
    p3_planet = _planet_by_influence(pax_registry, 1, {giver_planet})
    state = _agenda_state(
        pax_registry, card="revolution", owners={giver_planet: "p2", p3_planet: "p3"}
    )
    active_effects.add_effect(
        state, agenda_phase.PAX_POLITICAL_SECRET, Duration.AGENDA,
        owner="p1", data={"giver": "p2"},
    )
    state.players["p1"].technologies = ["gd", "amd"]
    state.players["p3"].technologies = ["gd", "amd"]
    state.players["p2"].technologies = ["da"]
    with bound_registry(pax_registry):
        state = _play_ballots(
            state, pax_registry, {"p3": "abstain", "p1": "abstain", "p2": "for"}
        )
        state = _answer_revolution_offers(state, pax_registry, {"p1": "gd", "p3": "gd"})
    assert state.players["p3"].technologies == ["amd"]  # able abstainer: affected (control)
    assert state.players["p1"].technologies == ["gd", "amd"]  # unused secret: not affected
    assert state.agenda is not None
    assert "p1" not in state.agenda.abstained


def test_official_unable_voter_is_still_an_abstainer(registry: StaticDataRegistry) -> None:
    """Official control for 8.14b: the Absol carve-out is PAX-only. In an official game a
    player with no votes who passes is still recorded as having abstained (R_agenda_phase:
    casting zero votes is the same as abstaining), so abstainer outcome effects reach them."""
    planets = _three_planets(registry)
    p1_p2 = _by_planet({k: v for k, v in planets.items() if k != "p3"})
    state = _agenda_state(registry, card="revolution", owners=p1_p2)
    with bound_registry(registry):
        state = _play_ballots(
            state, registry, {"p3": "abstain", "p1": "for", "p2": "against"}
        )
    assert state.agenda is not None
    assert state.agenda.abstained == ["p3"]  # official: the pass is an abstention
    assert "p3" not in state.agenda.blocked


@pax_ruling("R_absol_rules/8-agenda-phase/4", "R_absol_rules/agenda-phase/2")
def test_all_abstain_makes_the_speaker_the_top_voter(
    pax_registry: StaticDataRegistry,
) -> None:
    """8.14c (and the FAQ's second clause): when everybody abstains, the speaker is
    considered to have cast the most votes for the resolved outcome - so Economic
    Equality "Against" doubles the speaker's trade goods as its top "Against" voter."""
    state = _setup_equality(GameState(), pax_registry)
    with bound_registry(pax_registry):
        after = _abstain_all_then(state, pax_registry, "against")
    assert after.agenda is not None
    assert after.agenda.deemed_top_voter == {"against": "p2"}
    assert agenda_tally.top_voter(after, "against") == "p2"
    assert after.players["p2"].trade_goods == 8  # 4 doubled by the top-voter clause
    assert after.players["p1"].trade_goods == 0


@pax_ruling("R_absol_rules/8-agenda-phase/6")
def test_vote_despite_being_unable_counts_only_if_the_effect_is_used(
    pax_registry: StaticDataRegistry,
) -> None:
    """8.16b: Absol's Political Secret lets a planet-less holder vote with the giver's
    planets; used, the holder is a voting player, unused they count as unable."""
    from src.core import active_effects
    from src.core.game_events import Duration

    def ps_state() -> GameState:
        giver_planet = _planet_by_influence(pax_registry, 3, set())
        out = _agenda_state(pax_registry, card="secret", owners={giver_planet: "p2"})
        active_effects.add_effect(
            out, agenda_phase.PAX_POLITICAL_SECRET, Duration.AGENDA,
            owner="p1", data={"giver": "p2"},
        )
        return out

    # Used: p1 votes with p2's planet and is counted.
    state = ps_state()
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = agenda_phase.abstain(state, pax_registry, "p3")
        assert agenda_phase.max_votes(state, pax_registry, "p1") > 0
        giver_planet = _planet_of(state, "p2")
        state = agenda_phase.cast_vote(state, pax_registry, "p1", "p2", [giver_planet])
        assert agenda_phase.voters_for(state, "p2") == ["p1"]
        assert "p1" in agenda_phase.counted_voters(state, pax_registry)
        assert state.players["p2"].exhausted_planets == [giver_planet]

    # Not used: p1 abstains, the note's window is spent, and p1 counts as unable (8.16b
    # counted half - the 8.14b abstainer-effect half of "unused" is asserted by
    # test_a_no_votes_player_is_not_an_abstainer_for_outcome_effects above).
    state = ps_state()
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        state = agenda_phase.abstain(state, pax_registry, "p3")
        state = agenda_phase.abstain(state, pax_registry, "p1")
        assert agenda_phase.pax_political_secret_giver(state, "p1") is None
        assert agenda_phase.max_votes(state, pax_registry, "p1") == 0
        state = agenda_phase.cast_vote(
            state, pax_registry, "p2", "p2", [_planet_of(state, "p2")]
        )
        assert "p1" not in agenda_phase.counted_voters(state, pax_registry)
        assert agenda_phase.voters_for(state, "p2") == ["p2"]


@pax_ruling("R_absol_rules/8-agenda-phase/7", "R_absol_rules/agenda-phase/2")
def test_a_tie_for_an_effect_is_broken_by_the_speaker(
    pax_registry: StaticDataRegistry,
) -> None:
    """8.18a (and the FAQ's first clause): several players tied for an effect - here the
    "other top voter" of Secret - the speaker is asked and the speaker's choice is what
    the effect reads afterwards."""
    state = _pax(
        GameState(
            phase=Phase.AGENDA,
            seating_order=["p1", "p2", "p3"],
            speaker_id="p2",
            active_player_id="p2",
            agenda=AgendaPhaseState(
                agenda_id="secret",
                kind="player",
                outcomes=["p1", "p2", "p3"],
                vote_order=["p3", "p1", "p2"],
                step=AgendaStep.COUNTED,
                pending_outcome="p1",
                votes={
                    "p3": AgendaVote(outcome="p1", votes=1),
                    "p1": AgendaVote(outcome="p1", votes=5),
                    "p2": AgendaVote(outcome="p1", votes=1),
                },
            ),
            players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
        )
    )
    with bound_registry(pax_registry):
        questions = agenda_tally.tie_questions(state, "secret", pax_registry, "p1")
        assert [q["leaders"] for q in questions] == [["p3", "p2"]]  # a real tie to break
        assert agenda_tally.ask_top_voter(state, pax_registry, "secret", "p2") is True
        offer = state.pending_offers[0]
        assert offer.player_id == "p2"  # the speaker is the one asked
        # p2 is the NON-first leader: neither voting order nor the default first leader.
        answered = triggers.accept_offer(state, "p2", offer.id, {"top0": "p2"})
        assert agenda_tally.other_top_voter_for(answered, "p1") == "p2"


@pax_ruling("R_absol_rules/8-agenda-phase/8")
def test_the_speaker_performs_an_action_nobody_voted_for(
    pax_registry: StaticDataRegistry,
) -> None:
    """8.18b: a clause that needs a player who voted for a different outcome, when nobody
    cast votes for that outcome, is performed by the speaker instead."""
    # Everyone voted "Against": the "For" read has no voter, so the speaker (p2) stands in.
    state = _setup_equality(GameState(), pax_registry)
    with bound_registry(pax_registry):
        after = _all_against_then_confirm(state, pax_registry)
    assert after.agenda is not None and after.agenda.resolved_outcome == "against"
    assert agenda_tally.top_voter(after, "for") == "p2"

    # The same fallback inside a real effect: everybody abstains, p1 is elected by Secret,
    # and the note meant for the "other top voter" goes to the speaker instead.
    state = _setup_secret_note(GameState(), pax_registry)
    with bound_registry(pax_registry):
        after = _answer_all_single(
            _abstain_all_then(state, pax_registry, "p1"), pax_registry
        )
    assert len(after.players["p1"].private.secret_objectives) == 2
    assert after.players["p2"].private.promissory_notes == ["grn_an"]


@pax_ruling("R_absol_rules/8-agenda-phase/9")
def test_exhausting_a_strategy_card_returns_its_trade_goods_first(
    pax_registry: StaticDataRegistry,
) -> None:
    """8.23: Clandestine Operations "Against" exhausts Politics - its 3 trade goods go back
    to the supply (not to the holder) and the card is exhausted."""
    politics = next(
        int(c.initiative)
        for c in pax_registry.strategy_card_set()
        if (c.name or "").strip().lower() == "politics"
    )
    state = _agenda_state(
        pax_registry, card="cladenstine", owners=_against_owners(pax_registry)
    )
    state.players["p1"].strategy_cards = [politics]
    state.strategy_card_tg = {politics: 3}
    with bound_registry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    assert state.strategy_card_tg.get(politics, 0) == 0  # returned to the supply ...
    assert state.players["p1"].trade_goods == 0  # ... not to the holder
    assert state.players["p1"].exhausted_strategy_cards == [politics]  # then exhausted


# ==================================================================== 73 Relics


def _accept_relic_offer(
    state: GameState, player: str, component: str, params: dict[str, Any]
) -> GameState:
    for offer in state.pending_offers:
        if offer.player_id != player:
            continue
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        if hook is not None and rules_hooks.hook_component_key(hook) == component:
            return triggers.accept_offer(state, player, offer.id, params)
    raise AssertionError(f"no {component} offer for {player}")


@pax_ruling("R_absol_rules/73-relics/1")
def test_relic_units_are_additional_and_deploy_as_the_card_says(
    pax_registry: StaticDataRegistry,
) -> None:
    """73.4: the relic units are their own unit types, in addition to (never replacing) the
    player's normal units, and each card's text says how its unit reaches the board -
    the Plenary Orbital deploys when its system is activated, the Tyrant's Lament at the
    end of the owner's turn. (The physical "unused colour" instruction has no engine
    stock: reinforcements are per-player counts, not coloured pieces.)"""
    from src.core.components import ComponentCategory

    plenary = pax_registry.catalog.get(ComponentCategory.RELIC, "absol_plenaryorbital")
    tyrant = pax_registry.catalog.get(ComponentCategory.RELIC, "absol_tyrantslament")
    assert plenary is not None and tyrant is not None
    assert "DEPLOY" in str(plenary.texts.get("text", "")) and "activate" in str(
        plenary.texts.get("text", "")
    )
    assert "DEPLOY" in str(tyrant.texts.get("text", "")) and "end of your turn" in str(
        tyrant.texts.get("text", "")
    )
    # Distinct unit types, not replacements of the dock / dreadnought types.
    assert pax_registry.units["plenaryorbital"].base_type != "spacedock"
    assert pax_registry.units["tyrantslament"].base_type != "dreadnought"

    # Plenary Orbital: deploying it leaves the owner's normal space dock in place.
    state = _luxarch_state(pax_registry)
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planets = list(state.systems["000"].planet_owners)
    state.systems["000"].planet_units[planets[0]] = {"p1": {"spacedock": 1}}
    state.active_system = "000"
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": "000"},
        )
        state = _accept_relic_offer(
            state, "p1", "relics:absol_plenaryorbital", {"planet": planets[1]}
        )
    assert state.systems["000"].planet_units[planets[1]]["p1"]["plenaryorbital"] == 1
    assert state.systems["000"].planet_units[planets[0]]["p1"]["spacedock"] == 1  # untouched

    # Tyrant's Lament: deploying it leaves the owner's normal ships in place.
    state = _luxarch_state(pax_registry)
    state.players["p1"].relics = ["absol_tyrantslament"]
    state.systems["000"].space_units["p1"] = {"destroyer": 1}
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"}
        )
        state = _accept_relic_offer(
            state, "p1", "relics:absol_tyrantslament", {"position": "000"}
        )
    assert state.systems["000"].space_units["p1"]["tyrantslament"] == 1
    assert state.systems["000"].space_units["p1"]["destroyer"] == 1  # untouched


# ==================================================================== 81 Status Phase


@pax_ruling("R_absol_rules/81-status-phase/1", "R_absol_rules/agenda-phase/4")
def test_status_phase_readies_exhausted_pool_strategy_cards(
    pax_registry: StaticDataRegistry,
) -> None:
    """81.6a / FAQ: a strategy card exhausted in the common play area during the agenda
    phase readies in status step 6, together with every other component."""
    state = _pax(
        GameState(
            phase=Phase.AGENDA,
            seating_order=["p1", "p2", "p3"],
            speaker_id="p1",
            active_player_id="p1",
            players={pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2", "p3")},
        )
    )
    exhaust.exhaust_pool_strategy_card(state, 7)  # exhausted during the agenda phase
    assert exhaust.pool_strategy_card_exhausted(state, 7)
    # Other components are exhausted too and ready in the same step.
    state.players["p1"].exhausted_planets = ["someplanet"]
    state.players["p1"].exhausted_strategy_cards = [1]
    state.phase = Phase.STATUS
    state.status = StatusPhaseState(step=StatusStep.COMPLETE)
    with bound_registry(pax_registry):
        out = status_phase.finalize_status(state, pax_registry)
    assert out.exhausted_pool_strategy_cards == []
    assert out.players["p1"].exhausted_strategy_cards == []
    assert out.players["p1"].exhausted_planets == []


# ==================================================================== 84 Strategy Phase


@pax_ruling("R_absol_rules/84-strategy-phase/1", "R_absol_rules/agenda-phase/3")
def test_an_exhausted_pool_card_may_be_chosen_but_not_played(
    pax_registry: StaticDataRegistry,
) -> None:
    """84.1d / FAQ: an exhausted strategy card may be selected; it keeps its initiative
    value (it places its holder in the turn order) but cannot be used for a strategic
    action while exhausted."""
    state = _pick_state()
    state.exhausted_pool_strategy_cards = [3]
    with bound_registry(pax_registry):
        state = strategy_phase.pick_strategy_card(state, pax_registry, "p1", 3)
    assert state.players["p1"].strategy_cards == [3]  # chosen ...
    assert state.players["p1"].exhausted_strategy_cards == [3]  # ... and still exhausted
    assert state.exhausted_pool_strategy_cards == []  # the marker moved to the holder
    # Its initiative value still counts: with p2 on 1 and p3 on 5, p1 (on 3) sits between.
    state.players["p2"].strategy_cards = [1]
    state.players["p3"].strategy_cards = [5]
    assert turn_flow.turn_order(state) == ["p2", "p1", "p3"]
    # But no strategic action with it this round.
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    with bound_registry(pax_registry), pytest.raises(ValueError, match="already played"):
        strategic_action.play_strategy_card(state, pax_registry, "p1", 3)


@pax_ruling("R_absol_rules/84-strategy-phase/2", "R_absol_rules/agenda-phase/3")
def test_no_trade_good_lands_on_an_exhausted_unchosen_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """84.2b / FAQ: the speaker places no trade good on an unchosen strategy card that is
    exhausted; its ready neighbour still gets one."""
    sequence = [("p1", 1), ("p2", 2), ("p3", 3), ("p1", 4), ("p2", 5), ("p3", 6)]
    state = _pick_state()
    state.exhausted_pool_strategy_cards = [7]
    with bound_registry(pax_registry):
        out = _complete_picks(state, pax_registry, sequence)
    assert out.strategy_card_tg.get(7, 0) == 0  # exhausted unchosen card: nothing placed
    assert out.strategy_card_tg.get(8, 0) == 1  # ready unchosen card: the usual trade good
    # Contrast: with no exhausted marker both unchosen cards receive a trade good.
    with bound_registry(pax_registry):
        plain = _complete_picks(_pick_state(), pax_registry, sequence)
    assert plain.strategy_card_tg.get(7, 0) == 1
    assert plain.strategy_card_tg.get(8, 0) == 1
