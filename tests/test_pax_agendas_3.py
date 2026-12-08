"""PAX (Absol) agenda batch 3 (T-0125): control tokens on a law plus twelve Absol laws.

One ``PaxCardCase`` per card (R67 §67.8 point 6): the same setup, vote and resolution run once in
an official game and once in a PAX game; each case asserts the official result, the Absol result
and that the two differ. The extra clauses (the token spends, the planet-count vote, the
Committee Formation choice, the Search Warrant / Shared Research / Term Limits details) are proven
by direct tests below through the same ``core`` functions the server and the bot call.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from src.core import (
    active_effects,
    agenda_phase,
    command_tokens,
    hand_limit,
    law_tokens,
    objectives,
    payment,
    rules_hooks,
    secret_objectives,
    strategy_phase,
)
from src.core.game_events import Duration
from src.core.game_state import AgendaStep, GameState, Phase, PlayerState, TacticalStep
from src.core.hooks import agendas_laws as official_laws
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxRun, run_pax_case
from tests.test_pax_agendas_0 import (
    BoundRegistry,
    _against_owners,
    _against_votes,
    _agenda_state,
    _all_for_p1_votes,
    _answer_all_single,
    _by_planet,
    _elect_p1_votes,
    _for_votes,
    _planet_of,
    _resolve,
    _three_planets,
)
from tests.test_pax_ruling_coverage import pax_ruling

# --- Scenario helpers -------------------------------------------------------------------------


def _case(
    component_key: str,
    *,
    setup: Callable[[GameState, StaticDataRegistry], GameState],
    act: Callable[[Any], GameState],
    expect_official: Callable[[PaxRun], None],
    expect_pax: Callable[[PaxRun], None],
    outcome: Callable[[PaxRun], Any],
    partial: bool = False,
    label: str | None = "agenda:confirm",
    visible: bool = True,
) -> PaxCardCase:
    return PaxCardCase(
        component_key=component_key,
        setup=setup,
        act=act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=outcome,
        label=label,
        visible=visible,
        mechanisms=("windows-offers",),
        partial=partial,
    )


def _run(case: PaxCardCase, registry: StaticDataRegistry, pax: StaticDataRegistry) -> None:
    run_pax_case(case, official=registry, pax=pax)


def _setup_card(card: str) -> Callable[[GameState, StaticDataRegistry], GameState]:
    def setup(state: GameState, registry: StaticDataRegistry) -> GameState:
        return _agenda_state(registry, card=card, owners=_by_planet(_three_planets(registry)))

    return setup


def _tokens(run: PaxRun, law: str, pid: str = "p1") -> int:
    return law_tokens.count(run.after, law, pid)


def _law_in_play(state: GameState, law: str, outcome: str = "for") -> GameState:
    state.decks.agenda_laws = {**state.decks.agenda_laws, law: outcome}
    return state


# =========================================================================================
# M3: control tokens on a law (core.law_tokens)
# =========================================================================================


@pax_ruling("C_agendas/agendas/9")
def test_law_tokens_place_discard_and_leave_with_the_law(pax_registry: StaticDataRegistry) -> None:
    """Control tokens on a law are not component limited: no pool, no shortage (user 2026-12-08)."""
    state = GameState(
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2")},
        seating_order=["p1", "p2"],
    )
    state.decks.agenda_laws = {"articles_war": "for"}
    law_tokens.place(state, "articles_war", "p1", 3)
    law_tokens.place(state, "articles_war", "p2", 1)
    assert law_tokens.tokens(state, "articles_war") == {"p1": 3, "p2": 1}
    assert law_tokens.holders(state, "articles_war") == ["p1", "p2"]
    law_tokens.discard(state, "articles_war", "p2")
    assert law_tokens.holders(state, "articles_war") == ["p1"]
    with pytest.raises(ValueError, match="no control token"):
        law_tokens.discard(state, "articles_war", "p2")
    with pytest.raises(ValueError, match="not a law in play"):
        law_tokens.place(state, "checks", "p1", 1)
    with BoundRegistry(pax_registry):
        agenda_phase.remove_law(state, "articles_war")
    # the tokens go back to their players when the law leaves play (gap reading, ticket)
    assert state.decks.agenda_law_tokens == {}
    assert law_tokens.tokens(state, "articles_war") == {}


# =========================================================================================
# Articles of War
# =========================================================================================


def test_articles_of_war_for_places_three_tokens(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_official(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("articles_war") == "for"
        assert _tokens(run, "articles_war") == 0

    def expect_pax(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("articles_war") == "for"
        assert _tokens(run, "articles_war") == 3  # the card says 3 control tokens

    _run(
        _case(
            "agendas:articles_war",
            setup=_setup_card("articles_war"),
            act=_resolve(_for_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _tokens(run, "articles_war"),
        ),
        registry,
        pax_registry,
    )


def test_articles_of_war_token_ignores_the_law_in_one_tactical_action(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(pax_registry, card="x", owners={})
    state.phase = Phase.ACTION
    state = _law_in_play(state, "articles_war")
    law_tokens.place(state, "articles_war", "p1", 3)
    with BoundRegistry(pax_registry):
        # the law strips the printed abilities of every mech ...
        assert official_laws._articles(state, "p2") == frozenset({"mech"})  # noqa: SLF001
        # ... a spend outside a tactical action is refused
        with pytest.raises(ValueError, match="cannot spend"):
            law_tokens.spend_law(state.clone(), "p1", "articles_war")
        state.tactical_step = TacticalStep.MOVEMENT
        assert law_tokens.spendable(state, "p1") == ["articles_war"]
        assert law_tokens.spendable(state, "p2") == []  # no token, no spend
        law_tokens.spend_law(state, "p1", "articles_war")
        assert law_tokens.count(state, "articles_war", "p1") == 2  # 1 token discarded
        # "ignore the effects of this law during that tactical action": for every player
        assert official_laws._articles(state, "p2") == frozenset()  # noqa: SLF001
        assert official_laws._articles(state, "p1") == frozenset()  # noqa: SLF001


def test_articles_of_war_against_swaps_mechs_and_the_top_against_voter_places(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import unit_ops

    owners = _against_owners(pax_registry)
    state = _agenda_state(pax_registry, card="articles_war", owners=owners)
    planet = next(p for p, o in owners.items() if o == "p1")
    with BoundRegistry(pax_registry):
        system = state.systems["101"]
        unit_ops.place_units(state, system, planet, "p1", "mech", 1)
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome in (("p3", "against"), ("p1", "for"), ("p2", "against")):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, outcome, [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        # p1 voted For: its mech is replaced by an infantry
        planet_units = state.systems["101"].planet_units[planet].get("p1", {})
        assert planet_units.get("mech", 0) == 0
        assert planet_units.get("infantry", 0) == 1
        # p2 (the top "Against" voter) is offered to place mechs on a planet it controls
        assert any(o.player_id == "p2" for o in state.pending_offers)


# =========================================================================================
# Checks and Balances
# =========================================================================================


def test_checks_and_balances_for_places_a_token(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_official(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("checks") == "for"
        assert _tokens(run, "checks") == 0

    def expect_pax(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("checks") == "for"
        assert _tokens(run, "checks") == 1  # the card names 1 token

    _run(
        _case(
            "agendas:checks",
            setup=_setup_card("checks"),
            act=_resolve(_for_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _tokens(run, "checks"),
        ),
        registry,
        pax_registry,
    )


def _setup_checks_against(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="checks", owners=_against_owners(registry))
    out.objectives.revealed = ["pub_a", "pub_b"]
    out.objectives.scored = {"pub_a": ["p1", "p2"], "custodians": ["p1"]}
    out.players["p1"].victory_points = 3
    out.players["p1"].scored_secrets = ["make_an_example"]
    out.players["p2"].scored_secrets = ["diversify"]
    out.decks.secret_objective_deck = ["amass_wealth"]
    return out


def test_checks_and_balances_against_clears_tokens_and_returns_secrets(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].scored_secrets == ["make_an_example"]
        assert run.after.objectives.scored["pub_a"] == ["p1", "p2"]

    def expect_pax(run: PaxRun) -> None:
        after = run.after
        # every control token leaves the public objectives (other point records stay) ...
        assert "pub_a" not in after.objectives.scored
        assert after.objectives.scored["custodians"] == ["p1"]
        # ... every scored secret is shuffled back, and nobody gains or loses a point
        assert after.players["p1"].scored_secrets == []
        assert after.players["p2"].scored_secrets == []
        assert sorted(after.decks.secret_objective_deck) == [
            "amass_wealth", "diversify", "make_an_example"
        ]
        assert after.players["p1"].victory_points == 3
        # both halves keep their provenance in the ledger (T-0190): public and secret points
        assert set(after.objectives.point_sources["agendas:checks"]) == {"p1", "p2"}

    _run(
        _case(
            "agendas:checks",
            setup=_setup_checks_against,
            act=_resolve(_against_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: len(run.after.players["p1"].scored_secrets),
        ),
        registry,
        pax_registry,
    )


def test_checks_and_balances_against_keeps_the_vp_provenance(
    pax_registry: StaticDataRegistry,
) -> None:
    """One public and one scored secret objective: the kept points move to the ledger.

    Card text "Players do not gain or lose victory points as a result of this" (RULES.md 51.10):
    the VP stay, the card records go, so ``agendas:checks`` must hold public + secret points and
    the fuzzer's ``recomputed_vp`` must still equal ``victory_points`` (T-0190, fuzz combat
    seed 14: ``p3.victory_points 1 != recomputed 0``).
    """
    state = _agenda_state(pax_registry, card="checks", owners=_against_owners(pax_registry))
    public, secret = "centralize_trade", "ans"  # 2 VP public, 1 VP secret
    state.objectives.revealed = [public]
    objectives.record_public_score(state, "p1", public)
    objectives.award_points(state, "p1", objectives.objective_worth(pax_registry, public))
    state.players["p1"].private.secret_objectives = [secret]
    secret_objectives.score(state, "p1", secret)
    objectives.award_points(state, "p1", objectives.objective_worth(pax_registry, secret))
    before = state.players["p1"].victory_points
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")

    kept = (
        objectives.objective_worth(pax_registry, public)
        + objectives.objective_worth(pax_registry, secret)
    )
    assert state.objectives.point_sources["agendas:checks"] == {"p1": kept}
    assert state.objectives.scored.get(public) is None
    assert state.players["p1"].scored_secrets == []
    assert state.players["p1"].victory_points == before == kept
    from tests.engine import fuzz as fuzzmod  # heavy module: only this test needs the recompute

    assert fuzzmod.recomputed_vp(state, pax_registry) == {
        pid: player.victory_points for pid, player in state.players.items()
    }


def test_checks_and_balances_does_not_ledger_a_plot_only_score(
    pax_registry: StaticDataRegistry,
) -> None:
    """A Firmament token is a scorer WITHOUT a victory point: the ledger mirrors VP only.

    ``make_secret_public`` turns a plotted scored secret into a public objective and records the
    token holder as a scorer too (RULES.md 62.30); the Checks and Balances ledger must not credit
    that player with points they never had.
    """
    state = _agenda_state(pax_registry, card="checks", owners=_against_owners(pax_registry))
    secret = "ans"  # 1 VP, owned and scored by p1
    state.players["p1"].private.secret_objectives = [secret]
    secret_objectives.score(state, "p1", secret)
    objectives.award_points(state, "p1", objectives.objective_worth(pax_registry, secret))
    state.objectives.plot_scored = {secret: ["p2"]}  # p2 scored it without a point
    objectives.make_secret_public(state, secret)
    assert secret in state.objectives.revealed
    assert state.objectives.scored[secret] == ["p1", "p2"]
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")

    worth = objectives.objective_worth(pax_registry, secret)
    assert state.objectives.point_sources["agendas:checks"] == {"p1": worth}
    assert state.players["p2"].victory_points == 0
    from tests.engine import fuzz as fuzzmod

    assert fuzzmod.recomputed_vp(state, pax_registry) == {
        pid: player.victory_points for pid, player in state.players.items()
    }


def _strategy_state(pax_registry: StaticDataRegistry) -> GameState:
    state = _agenda_state(pax_registry, card="x", owners={})
    state.phase = Phase.STRATEGY
    state.agenda = None
    state.speaker_id = "p1"
    state.active_player_id = "p1"
    return _law_in_play(state, "checks")


def test_checks_and_balances_token_keeps_the_chosen_card(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _strategy_state(pax_registry)
    law_tokens.place(state, "checks", "p1", 1)
    with BoundRegistry(pax_registry):
        # without a token the pick is given away (the official clause)
        with pytest.raises(ValueError, match="give the chosen strategy card"):
            strategy_phase.pick_strategy_card(state, pax_registry, "p1", 1)
        # p2 holds no token: nothing to spend
        assert law_tokens.spendable(state, "p2") == []
        assert law_tokens.spendable(state, "p1") == ["checks"]
        law_tokens.spend_law(state, "p1", "checks")
        assert law_tokens.count(state, "checks", "p1") == 0  # the token was discarded
        state = strategy_phase.pick_strategy_card(state, pax_registry, "p1", 1)
        assert state.players["p1"].strategy_cards == [1]  # kept
        assert not law_tokens.keeps_chosen_card(state, "p1")  # the marker is used up


def test_checks_and_balances_token_needs_a_player_without_a_strategy_card(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _strategy_state(pax_registry)
    law_tokens.place(state, "checks", "p1", 1)
    state.players["p1"].strategy_cards = [4]  # already has one
    with BoundRegistry(pax_registry):
        assert law_tokens.spendable(state, "p1") == []
        with pytest.raises(ValueError, match="cannot spend"):
            law_tokens.spend_law(state, "p1", "checks")


# =========================================================================================
# Committee Formation
# =========================================================================================


def _setup_committee(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _setup_card("committee")(state, registry)
    out.players["p1"].private.promissory_notes = ["grn_an", "red_pc"]
    return out


def test_committee_formation_gives_notes_in_vote_order(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def received(run: PaxRun) -> int:
        return len(run.after.players["p2"].private.promissory_notes) + len(
            run.after.players["p3"].private.promissory_notes
        )

    def expect_official(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("committee") == "p1"
        assert received(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("committee") == "p1"
        assert received(run) == 2  # 1 note to each other player who voted for p1
        assert run.after.players["p1"].private.promissory_notes == []

    _run(
        _case(
            "agendas:committee",
            setup=_setup_committee,
            act=_resolve(_all_for_p1_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=received,
        ),
        registry,
        pax_registry,
    )


def test_committee_formation_owner_discards_it_to_elect_without_a_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import rules_hooks, triggers

    state = _agenda_state(pax_registry, card="secret", owners={})  # "secret" elects a player
    state.decks.agenda_laws = {"committee": "p3"}
    state.decks.secret_objective_deck = [
        "form_a_bond", "make_an_example", "amass_wealth", "diversify",
    ]
    state.players["p1"].private.promissory_notes = ["grn_an"]
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        offers = [o for o in state.pending_offers if o.player_id == "p3"]
        assert offers, "the owner is offered Committee Formation before the vote"
        hook = rules_hooks.hook_by_seq(offers[0].hook_seq)
        assert hook is not None and hook.optional
        state = triggers.accept_offer(state, "p3", offers[0].id, {"player": "p1"})
        # the law is discarded and nobody voted
        assert "committee" not in state.decks.agenda_laws
        assert state.agenda is not None and not state.agenda.votes
        assert state.agenda.step is AgendaStep.COUNTED
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_all_single(state, pax_registry)
        # p1 was elected: the Absol "secret" card ran for p1 (2 secrets) ...
        assert len(state.players["p1"].private.secret_objectives) == 2
        # ... and the owner of Committee Formation counts as the top voter for it, so p1 hands
        # its note to p3 ("the other player who cast the most votes").
        assert state.players["p3"].private.promissory_notes == ["grn_an"]


# =========================================================================================
# Enforced Travel Ban
# =========================================================================================


def test_travel_ban_for_places_three_tokens(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_official(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("travel_ban") == "for"
        assert _tokens(run, "travel_ban") == 0

    def expect_pax(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("travel_ban") == "for"
        assert _tokens(run, "travel_ban") == 3

    _run(
        _case(
            "agendas:travel_ban",
            setup=_setup_card("travel_ban"),
            act=_resolve(_for_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _tokens(run, "travel_ban"),
        ),
        registry,
        pax_registry,
    )


def _blocked(state: GameState, pid: str) -> frozenset[str]:
    return rules_hooks.forbidden(rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, pid)


def test_travel_ban_token_lets_the_active_player_ignore_the_law_for_a_turn(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(pax_registry, card="x", owners={})
    state.phase = Phase.ACTION
    state.active_player_id = "p2"
    state = _law_in_play(state, "travel_ban")
    law_tokens.place(state, "travel_ban", "p1", 3)
    with BoundRegistry(pax_registry):
        assert {"ALPHA", "BETA"} <= _blocked(state, "p2")
        assert law_tokens.spendable(state, "p3") == []  # no token, no spend
        law_tokens.spend_law(state, "p1", "travel_ban")  # "at any time": p1 is not active
        assert law_tokens.count(state, "travel_ban", "p1") == 2
        assert _blocked(state, "p2") == frozenset()  # the ACTIVE player ignores the law ...
        assert {"ALPHA", "BETA"} <= _blocked(state, "p1")  # ... and nobody else does
        # "for the duration of their turn": the marker is a TURN effect
        assert active_effects.has_effect(state, "p2", law_tokens.ignore_key("travel_ban"))
        assert any(e.scope == Duration.TURN for e in state.active_effects)


def _wormhole_system(registry: StaticDataRegistry, kind: str) -> str:
    return next(
        sid for sid, system in sorted(registry.systems.items())
        if system.wormholes == [kind] and not system.planets
    )


def test_travel_ban_against_gives_trade_goods_per_wormhole(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        from src.core import unit_ops
        from src.core.game_state import SystemState

        out = _agenda_state(reg, card="travel_ban", owners=_against_owners(reg))
        sid = _wormhole_system(reg, "BETA")
        out.systems["105"] = SystemState(position="105", system_id=sid)
        unit_ops.place_units(out, out.systems["105"], "space", "p2", "destroyer", 1)
        return out

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p2"].trade_goods == 0

    def expect_pax(run: PaxRun) -> None:
        assert run.after.players["p2"].trade_goods == 1  # 1 wormhole where p2 has a unit
        assert run.after.players["p3"].trade_goods == 0  # p3 has no unit on a wormhole

    _run(
        _case(
            "agendas:travel_ban",
            setup=setup,
            act=_resolve(_against_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.players["p2"].trade_goods,
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Executive Sanctions
# =========================================================================================


def _limit(run: PaxRun, pid: str) -> int | None:
    with BoundRegistry(run.registry):
        return hand_limit.action_card_limit(run.after, pid)


def test_executive_sanctions_for_token_holder_keeps_five_cards(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_official(run: PaxRun) -> None:
        assert _limit(run, "p1") == 3
        assert _limit(run, "p2") == 3

    def expect_pax(run: PaxRun) -> None:
        assert _tokens(run, "sanctions") == 1
        assert _limit(run, "p1") == 5  # the token holder
        assert _limit(run, "p2") == 3  # everybody else

    _run(
        _case(
            "agendas:sanctions",
            setup=_setup_card("sanctions"),
            act=_resolve(_for_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _limit(run, "p1"),
        ),
        registry,
        pax_registry,
    )


def test_executive_sanctions_against_top_voter_draws_five(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _agenda_state(reg, card="sanctions", owners=_against_owners(reg))
        out.decks.action_card_deck = [f"c{i}" for i in range(12)]
        return out

    def drawn(run: PaxRun) -> int:
        return len(run.after.players["p2"].private.action_cards)

    def expect_official(run: PaxRun) -> None:
        assert drawn(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert drawn(run) == 5  # the top "Against" voter (p2) draws the card's 5

    _run(
        _case(
            "agendas:sanctions",
            setup=setup,
            act=_resolve(_against_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=drawn,
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Fleet Regulations
# =========================================================================================


def _fleet_cap(run: PaxRun, pid: str) -> int | None:
    with BoundRegistry(run.registry):
        return command_tokens.fleet_token_cap(run.after, pid)


def test_fleet_regulations_for_token_holder_may_keep_five(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _setup_card("regulations")(state, reg)
        for pid in ("p1", "p2", "p3"):
            out.players[pid].fleet_cc = 6
        return out

    def expect_official(run: PaxRun) -> None:
        assert _fleet_cap(run, "p1") == 4
        assert command_tokens.fleet_pool_count(run.after, "p1") == 4  # trimmed

    def expect_pax(run: PaxRun) -> None:
        assert _tokens(run, "regulations") == 1
        assert _fleet_cap(run, "p1") == 5  # the token holder
        assert _fleet_cap(run, "p2") == 4
        assert command_tokens.fleet_pool_count(run.after, "p1") == 5
        assert command_tokens.fleet_pool_count(run.after, "p2") == 4

    _run(
        _case(
            "agendas:regulations",
            setup=setup,
            act=_resolve(_for_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _fleet_cap(run, "p1"),
        ),
        registry,
        pax_registry,
    )


def test_fleet_regulations_against_top_voter_places_two_tokens(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _agenda_state(reg, card="regulations", owners=_against_owners(reg))
        for pid in ("p1", "p2", "p3"):
            out.players[pid].fleet_cc = 1
            out.players[pid].cc_reinf = 6
        return out

    def expect_official(run: PaxRun) -> None:
        assert command_tokens.fleet_pool_count(run.after, "p2") == 2  # 1 each player

    def expect_pax(run: PaxRun) -> None:
        assert command_tokens.fleet_pool_count(run.after, "p2") == 3  # the top voter takes 2
        assert command_tokens.fleet_pool_count(run.after, "p1") == 1  # nobody else gains one

    _run(
        _case(
            "agendas:regulations",
            setup=setup,
            act=_resolve(_against_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: command_tokens.fleet_pool_count(run.after, "p2"),
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Nexus Sovereignty
# =========================================================================================


def _nexus_setup(
    card: str, owners: dict[str, str]
) -> Callable[[GameState, StaticDataRegistry], GameState]:
    def setup(state: GameState, registry: StaticDataRegistry) -> GameState:
        from src.core.game_state import SystemState

        out = _agenda_state(registry, card=card, owners=owners)
        # the nexus tile holds Mallice; p3 controls the planet
        out.systems["103"] = SystemState(
            position="103", system_id="82b", planet_owners={"mallice": "p3"}
        )
        return out

    return setup


def test_nexus_sovereignty_mallice_owner_pays_influence_to_ignore_the_law(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def act(game: Any) -> GameState:
        state = _resolve(_for_votes)(game)
        try:  # an official game has no such spend: the route answers 422
            law_tokens.spend_law(state, "p3", "nexus", {"planets": ["mallice"]})
        except ValueError:
            pass
        return state

    def ignored(run: PaxRun) -> bool:
        return law_tokens.ignores(run.after, "nexus", "p2")

    def expect_official(run: PaxRun) -> None:
        assert not ignored(run)
        assert "mallice" not in run.after.players["p3"].exhausted_planets

    def expect_pax(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("nexus") == "for"
        assert ignored(run)  # the CURRENT ACTIVE player (p2) ignores the law for their turn
        assert not law_tokens.ignores(run.after, "nexus", "p1")
        assert "mallice" in run.after.players["p3"].exhausted_planets  # 1 influence paid

    _run(
        _case(
            "agendas:nexus",
            setup=_nexus_setup("nexus", _by_planet(_three_planets(registry))),
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=ignored,
        ),
        registry,
        pax_registry,
    )


def test_nexus_sovereignty_blocks_wormholes_in_the_nexus_until_ignored(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _nexus_setup("nexus", {})(GameState(), pax_registry)
    state.phase = Phase.ACTION
    state.active_player_id = "p2"
    state = _law_in_play(state, "nexus")
    ctx = {"position": "103", "neighbor": "101"}
    with BoundRegistry(pax_registry):
        assert {"ALPHA", "BETA"} <= rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, "p2", ctx
        )
        # only the Mallice owner may pay, and only for the active player
        assert law_tokens.can_spend_nexus(state, "p3")
        assert not law_tokens.can_spend_nexus(state, "p1")
        law_tokens.spend_law(state, "p3", "nexus", {"planets": ["mallice"]})
        assert rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, "p2", ctx
        ) == frozenset()
        # the payment is spent: no second spend with Mallice exhausted
        assert not law_tokens.can_spend_nexus(state, "p3")


def test_nexus_sovereignty_spend_accepted_with_trade_goods_only(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _nexus_setup("nexus", {})(GameState(), pax_registry)
    state.phase = Phase.ACTION
    state.active_player_id = "p2"
    state = _law_in_play(state, "nexus")
    state.players["p3"].trade_goods = 1
    # exhaust every ready influence planet so only trade goods can pay
    ready = payment.ready_planet_values(state, pax_registry, "p3", "influence")
    state.players["p3"].exhausted_planets = list(
        set(state.players["p3"].exhausted_planets) | set(ready)
    )
    with BoundRegistry(pax_registry):
        assert law_tokens.can_spend_nexus(state, "p3")
        law_tokens.spend_law(state, "p3", "nexus", {"planets": [], "trade_goods": 1})
        assert law_tokens.ignores(state, "nexus", "p2")
        assert not law_tokens.can_spend_nexus(state, "p3")


def test_nexus_sovereignty_against_destroys_a_ship_in_the_nexus(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        from src.core import unit_ops
        from src.core.game_state import SystemState

        out = _nexus_setup("nexus", _against_owners(reg))(state, reg)
        out.systems["106"] = SystemState(position="106", system_id="18")  # Mecatol Rex
        unit_ops.place_units(out, out.systems["103"], "space", "p2", "destroyer", 1)
        unit_ops.place_units(out, out.systems["103"], "space", "p2", "fighter", 1)
        return out

    def ships(run: PaxRun) -> dict[str, int]:
        return dict(run.after.systems["103"].space_units.get("p2", {}))

    def expect_official(run: PaxRun) -> None:
        assert ships(run) == {"destroyer": 1, "fighter": 1}
        assert "GAMMA" in run.after.systems["106"].wormhole_tokens

    def expect_pax(run: PaxRun) -> None:
        assert "GAMMA" in run.after.systems["106"].wormhole_tokens
        # the top "Against" voter (p2) destroys 1 NON-FIGHTER ship in the nexus
        assert ships(run).get("destroyer", 0) == 0
        assert ships(run).get("fighter", 0) == 1

    _run(
        _case(
            "agendas:nexus",
            setup=setup,
            act=_resolve(_against_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: ships(run).get("destroyer", 0),
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Political Censure
# =========================================================================================


def _then_set_speaker(
    votes: Callable[[GameState], list[tuple[str, str, list[str]]]], pid: str
) -> Callable[[Any], GameState]:
    def act(game: Any) -> GameState:
        state = _resolve(votes)(game)
        strategy_phase.set_speaker(state, pid)
        return state

    return act


def test_political_censure_owner_cannot_take_the_speaker_token(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].victory_points == 1
        assert run.after.speaker_id == "p1"  # the official card does not stop the speaker token

    def expect_pax(run: PaxRun) -> None:
        assert run.after.players["p1"].victory_points == 1  # +1 VP, as official
        assert run.after.decks.agenda_laws.get("censure") == "p1"
        assert run.after.speaker_id == "p2"  # "cannot take or receive the speaker token"

    _run(
        _case(
            "agendas:censure",
            setup=_setup_card("censure"),
            act=_then_set_speaker(_elect_p1_votes, "p1"),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.speaker_id,
        ),
        registry,
        pax_registry,
    )


def test_political_censure_elected_speaker_hands_the_token_to_the_other_top_voter(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _setup_card("censure")(state, reg)
        out.speaker_id = "p1"
        out.active_player_id = "p1"
        return out

    def act(game: Any) -> GameState:
        registry_ = game.registry
        state = agenda_phase.reveal_agenda(game.state, registry_, "p1")
        for pid in ("p2", "p3", "p1"):  # vote order from the left of the speaker
            state = agenda_phase.cast_vote(state, registry_, pid, "p1", [_planet_of(state, pid)])
        return agenda_phase.confirm_outcome(state, registry_, "p1")

    def expect_official(run: PaxRun) -> None:
        assert run.after.speaker_id == "p1"

    def expect_pax(run: PaxRun) -> None:
        # p2 cast the most votes (2) for p1 among the others: "the other player who cast the
        # most votes for them takes the speaker token"
        assert run.after.speaker_id == "p2"

    _run(
        _case(
            "agendas:censure",
            setup=setup,
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.speaker_id,
        ),
        registry,
        pax_registry,
    )


def test_political_censure_losing_the_card_loses_the_point(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(pax_registry, card="x", owners={})
    state.decks.agenda_laws = {"censure": "p1"}
    state.players["p1"].victory_points = 2
    with BoundRegistry(pax_registry):
        agenda_phase.remove_law(state, "censure")
    assert state.players["p1"].victory_points == 1
    assert rules_hooks.forbidden(rules_hooks.POINT_ACTION_CARDS_FORBIDDEN, state, "p1") == set()


# =========================================================================================
# Representative Government
# =========================================================================================


def test_representative_government_for_top_voter_takes_the_speaker_token(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_official(run: PaxRun) -> None:
        assert run.after.speaker_id == "p2"

    def expect_pax(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("rep_govt") == "for"
        assert run.after.speaker_id == "p1"  # the player who cast the most votes "For"

    _run(
        _case(
            "agendas:rep_govt",
            setup=_setup_card("rep_govt"),
            act=_resolve(_for_votes),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.speaker_id,
        ),
        registry,
        pax_registry,
    )


def _mecatol(registry: StaticDataRegistry) -> str:
    return next(pid for pid, p in sorted(registry.planets.items()) if p.name == "Mecatol Rex")


def test_representative_government_planets_vote_one_each_mecatol_two(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        planets = _three_planets(reg)
        out = _agenda_state(reg, card="secret", owners=_by_planet(planets))
        mecatol = _mecatol(reg)
        out.systems["101"].planet_owners[mecatol] = "p1"
        out.decks.agenda_laws = {"rep_govt": "for"}
        return out

    def act(game: Any) -> GameState:
        state = agenda_phase.reveal_agenda(game.state, game.registry, "p2")
        state = agenda_phase.abstain(state, game.registry, "p3")
        owned = [p for p, o in state.systems["101"].planet_owners.items() if o == "p1"]
        # official: one vote and no planets; PAX: every exhausted planet is one vote
        return agenda_phase.cast_vote(
            state, game.registry, "p1", "p1", owned if game.is_pax else []
        )

    def votes(run: PaxRun) -> int:
        assert run.after.agenda is not None
        return run.after.agenda.votes["p1"].votes

    def expect_official(run: PaxRun) -> None:
        assert votes(run) == 1  # "each player may cast 1 vote"

    def expect_pax(run: PaxRun) -> None:
        # 1 planet with influence 3 -> 1 vote, Mecatol Rex -> 2 votes ("1 additional vote")
        assert votes(run) == 3

    _run(
        _case(
            "agendas:rep_govt",
            setup=setup,
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=votes,
            label="agenda:vote:p1",
        ),
        registry,
        pax_registry,
    )


def test_representative_government_blocks_additional_votes(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(
        pax_registry, card="secret", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.agenda_laws = {"rep_govt": "for"}
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert agenda_phase.votes_by_planet_count(state, "p1")
        # "Players cannot cast additional votes from other sources" - none is added
        assert agenda_phase.extra_votes(state, pax_registry, "p1", base_votes=3) == 0


def test_representative_government_against_exhausts_cultural_planets_and_bars_politics(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    from src.core import exploration, triggers
    from src.core.game_events import GameEvent, Moment

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _agenda_state(reg, card="rep_govt", owners=_against_owners(reg))
        cultural = next(
            pid for pid in sorted(reg.planets)
            if "cultural" in exploration.planet_traits(reg, pid, None)
            and pid not in out.systems["101"].planet_owners
        )
        out.systems["101"].planet_owners[cultural] = "p2"
        return out

    def act(game: Any) -> GameState:
        state = _resolve(_against_votes)(game)
        out: GameState = state.clone()
        out.phase = Phase.STRATEGY
        triggers.fire(out, GameEvent.PHASE, Moment.START, ctx={"phase": "strategy"})
        return out

    def barred(run: PaxRun, pid: str) -> bool:
        with BoundRegistry(run.registry):
            return 3 in strategy_phase.forbidden_picks(run.after, pid)

    def expect_official(run: PaxRun) -> None:
        assert not barred(run, "p2")

    def expect_pax(run: PaxRun) -> None:
        assert barred(run, "p2") and barred(run, "p3")  # voted "Against"
        assert not barred(run, "p1")  # voted "For"
        cultural = [
            p for p in run.after.players["p2"].exhausted_planets
            if "cultural" in exploration.planet_traits(run.registry, p, run.after)
        ]
        assert cultural, "every cultural planet of an Against voter is exhausted"

    _run(
        _case(
            "agendas:rep_govt",
            setup=setup,
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: barred(run, "p2"),
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Search Warrant (PARTIAL: the token holder taking a discarded secret objective)
# =========================================================================================


def test_search_warrant_other_top_voter_places_a_token(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _setup_card("warrant")(state, reg)
        out.decks.secret_objective_deck = [
            "form_a_bond", "make_an_example", "amass_wealth", "diversify",
        ]
        return out

    def expect_official(run: PaxRun) -> None:
        assert len(run.after.players["p1"].private.secret_objectives) == 2
        assert law_tokens.tokens(run.after, "warrant") == {}

    def expect_pax(run: PaxRun) -> None:
        assert run.after.decks.agenda_laws.get("warrant") == "p1"
        assert len(run.after.players["p1"].private.secret_objectives) == 2  # draws 2
        # p2 cast the most votes for p1 among the non-elected players: its token goes on the card
        assert law_tokens.tokens(run.after, "warrant") == {"p2": 1}

    _run(
        _case(
            "agendas:warrant",
            setup=setup,
            act=_resolve(_all_for_p1_votes, _answer_all_single),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: law_tokens.tokens(run.after, "warrant"),
        ),
        registry,
        pax_registry,
    )


def _warrant_over_limit(pax_registry: StaticDataRegistry) -> GameState:
    """p1 (the elected player) is at 3 scored secrets, so the draw of 2 leaves 2 to return."""
    state = _agenda_state(
        pax_registry, card="warrant", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.secret_objective_deck = [
        "form_a_bond", "make_an_example", "amass_wealth", "diversify",
    ]
    state.players["p1"].scored_secrets = ["score_a", "score_b", "score_c"]
    return state


def _warrant_resolve_and_return(
    pax_registry: StaticDataRegistry,
) -> tuple[GameState, list[str]]:
    """Runs the resolution; the forced return of both drawn cards leaves the holder's offer."""
    state = _warrant_over_limit(pax_registry)
    state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
    for pid, outcome, planets in _all_for_p1_votes(state):
        state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
    state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    held = list(state.players["p1"].private.secret_objectives)
    assert len(held) == 2  # 3 scored + 2 drawn: both drawn cards must be returned
    return state, held


def test_search_warrant_token_holder_may_take_a_returned_secret(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_agendas (Search Warrant): the token holder may take a secret the owner would discard."""
    from src.core import triggers

    with BoundRegistry(pax_registry):
        state, held = _warrant_resolve_and_return(pax_registry)
        offer = next(o for o in state.pending_offers if o.player_id == "p2")
        taken = triggers.accept_offer(state, "p2", offer.id, {"objectives": held})
        assert taken.players["p2"].private.secret_objectives == held
        assert taken.players["p1"].private.secret_objectives == []
        assert not set(held) & set(taken.decks.secret_objective_deck)


def test_search_warrant_every_token_holder_may_take_the_returned_secret(
    pax_registry: StaticDataRegistry,
) -> None:
    """⚠️ ASSUMPTION: several token holders are asked in initiative order from the speaker."""
    from src.core import triggers

    with BoundRegistry(pax_registry):
        state = _warrant_over_limit(pax_registry)
        state.decks.agenda_laws["warrant"] = "p1"  # the resolution puts the law in play
        law_tokens.place(state, "warrant", "p3")
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _all_for_p1_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        held = list(state.players["p1"].private.secret_objectives)
        assert len(held) == 2
        first = next(o for o in state.pending_offers if o.player_id == "p2")
        state = triggers.accept_offer(state, "p2", first.id, {"objectives": [held[0]]})
        assert held[0] in state.players["p2"].private.secret_objectives
        second = next(o for o in state.pending_offers if o.player_id == "p3")
        state = triggers.accept_offer(state, "p3", second.id, {"objectives": [held[1]]})
        assert held[1] in state.players["p3"].private.secret_objectives
        assert state.players["p1"].private.secret_objectives == []


def test_search_warrant_token_holder_may_let_the_secrets_return_to_the_deck(
    pax_registry: StaticDataRegistry,
) -> None:
    """The same pause also allows "take nothing": both cards go back to the shuffled deck."""
    from src.core import triggers

    with BoundRegistry(pax_registry):
        state, held = _warrant_resolve_and_return(pax_registry)
        offer = next(o for o in state.pending_offers if o.player_id == "p2")
        left = triggers.accept_offer(state, "p2", offer.id, {"objectives": []})
        assert left.players["p2"].private.secret_objectives == []
        assert left.players["p1"].private.secret_objectives == []
        assert set(held) <= set(left.decks.secret_objective_deck)


# =========================================================================================
# Shared Research (PARTIAL: one frontier exploration window at a time)
# =========================================================================================


def _on_grid(act: Callable[[Any], GameState]) -> Callable[[Any], GameState]:
    """Runs ``act`` with the game's map bound for ``core`` (the server binds it per request)."""

    def wrapped(game: Any) -> GameState:
        from src.core import board_graph

        board_graph.bind_grid_provider(lambda: game.grid)
        try:
            return act(game)
        finally:
            board_graph.bind_grid_provider(None)

    return wrapped


def _anomaly_state(registry: StaticDataRegistry, card: str, owners: dict[str, str]) -> GameState:
    from src.core import unit_ops
    from src.core.game_state import SystemState

    out = _agenda_state(registry, card=card, owners=owners)
    out.systems["102"] = SystemState(position="102", system_id="42")  # nebula
    out.systems["102"].frontier_token = True
    unit_ops.place_units(out, out.systems["102"], "space", "p1", "destroyer", 1)
    return out


def _shared_explore_answers(
    positions: tuple[str, ...] = ("102",),
) -> Callable[[GameState, StaticDataRegistry], GameState]:
    """Answers the top "For" voter's frontier-token offer with ``positions``."""

    def answers(state: GameState, registry: StaticDataRegistry) -> GameState:
        from src.core import triggers

        mine = [o for o in state.pending_offers if o.player_id == "p1"]
        if not mine:  # the official card never offers the exploration
            return state
        return triggers.accept_offer(state, "p1", mine[0].id, {"positions": list(positions)})

    return answers


def test_shared_research_for_explores_a_frontier_token_in_an_anomaly(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        return _anomaly_state(reg, "shared_research", _by_planet(_three_planets(reg)))

    def expect_official(run: PaxRun) -> None:
        assert run.after.systems["102"].frontier_token  # the official card never explores

    def expect_pax(run: PaxRun) -> None:
        assert not run.after.systems["102"].frontier_token  # the top voter explored it
        assert run.after.exploration is not None
        assert run.after.exploration.player_id == "p1"

    _run(
        _case(
            "agendas:shared_research",
            setup=setup,
            act=_on_grid(_resolve(_for_votes, _shared_explore_answers())),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: run.after.systems["102"].frontier_token,
        ),
        registry,
        pax_registry,
    )


def test_shared_research_active_player_ignores_anomalies_in_a_tactical_action(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def act(game: Any) -> GameState:
        state = _resolve(_for_votes, _shared_explore_answers())(game)
        state.phase = Phase.ACTION
        state.active_player_id = "p1"
        state.tactical_step = TacticalStep.MOVEMENT
        return state

    def ignores(run: PaxRun) -> tuple[bool, bool]:
        with BoundRegistry(run.registry):
            return (
                rules_hooks.permits(rules_hooks.POINT_MOVEMENT_IGNORE_ANOMALIES, run.after, "p1"),
                rules_hooks.permits(rules_hooks.POINT_MOVEMENT_IGNORE_ANOMALIES, run.after, "p2"),
            )

    def expect_official(run: PaxRun) -> None:
        assert ignores(run) == (False, False)

    def expect_pax(run: PaxRun) -> None:
        assert ignores(run) == (True, False)  # only the ACTIVE player, only in a tactical action

    _run(
        _case(
            "agendas:shared_research",
            setup=_setup_card("shared_research"),
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=ignores,
        ),
        registry,
        pax_registry,
    )


def test_shared_research_queues_every_chosen_frontier_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_agendas + card text: "any frontier tokens", explored one after another (the queue)."""
    from src.core import board_graph, state_grid, triggers
    from src.core.game_state import SystemState

    state = _anomaly_state(
        pax_registry, "shared_research", _by_planet(_three_planets(pax_registry))
    )
    state.systems["103"] = SystemState(position="103", system_id="41")  # gravity rift
    state.systems["103"].frontier_token = True
    from src.core import unit_ops

    unit_ops.place_units(state, state.systems["103"], "space", "p1", "destroyer", 1)
    grid = state_grid.grid_from_state(state, pax_registry)
    board_graph.bind_grid_provider(lambda: grid)
    try:
        with BoundRegistry(pax_registry):
            state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
            for pid, outcome, planets in _for_votes(state):
                state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
            state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
            offer = next(o for o in state.pending_offers if o.player_id == "p1")
            assert offer.label == "Shared Research: frontier tokens to explore"
            state = triggers.accept_offer(
                state, "p1", offer.id, {"positions": ["102", "103"]}
            )
            assert state.exploration is not None
            assert sorted(state.exploration.frontier_queue) == ["102", "103"]
            assert state.systems["102"].frontier_token  # opened only after the order is chosen
            assert state.systems["103"].frontier_token
    finally:
        board_graph.bind_grid_provider(None)


def test_shared_research_frontier_token_anomaly_still_affects_movement(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_agendas: an anomaly holding a frontier token is NOT waived by the movement clause."""
    from src.core import board_graph, state_grid
    from src.core.game_state import SystemState

    state = _anomaly_state(
        pax_registry, "shared_research", _by_planet(_three_planets(pax_registry))
    )
    state.decks.agenda_laws["shared_research"] = "for"
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    state.tactical_step = TacticalStep.MOVEMENT
    state.systems["103"] = SystemState(position="103", system_id="41")  # gravity rift, no token
    grid = state_grid.grid_from_state(state, pax_registry)
    board_graph.bind_grid_provider(lambda: grid)
    try:
        with BoundRegistry(pax_registry):

            def waived(pid: str, position: str) -> bool:
                return rules_hooks.permits(
                    rules_hooks.POINT_MOVEMENT_IGNORE_ANOMALIES,
                    state,
                    pid,
                    {"position": position},
                )

            assert waived("p1", "102") is False  # the nebula holds a frontier token
            assert waived("p1", "103") is True  # no token: the active player waives it
            assert waived("p2", "103") is False  # only the ACTIVE player decides
    finally:
        board_graph.bind_grid_provider(None)


def test_shared_research_against_top_for_voter_places_the_others_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import board_graph, state_grid, triggers
    from src.core.game_state import SystemState

    state = _anomaly_state(pax_registry, "shared_research", _against_owners(pax_registry))
    state.systems["102"].frontier_token = False
    # two anomaly systems: the placement is a real choice (one anomaly would be auto-answered)
    state.systems["103"] = SystemState(position="103", system_id="41")  # gravity rift
    for pid in ("p1", "p2", "p3"):
        state.players[pid].cc_reinf = 4
    grid = state_grid.grid_from_state(state, pax_registry)
    board_graph.bind_grid_provider(lambda: grid)
    try:
        with BoundRegistry(pax_registry):
            state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
            for pid, outcome in (("p3", "against"), ("p1", "for"), ("p2", "against")):
                state = agenda_phase.cast_vote(
                    state, pax_registry, pid, outcome, [_planet_of(state, pid)]
                )
            state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
            offers = [o for o in state.pending_offers if o.player_id == "p1"]
            assert offers, "the top For voter places the Against voters' tokens"
            assert len(offers) == 2  # one placement per Against voter (p2, p3)
            where = ("102", "103")
            for index in range(2):
                state = triggers.accept_offer(
                    state, "p1", state.pending_offers[0].id, {"position": where[index]}
                )
            assert not state.pending_offers
            assert state.players["p2"].cc_reinf == 3  # 1 token taken from each Against voter
            assert state.players["p3"].cc_reinf == 3
            assert state.players["p1"].cc_reinf == 4  # the voter For gave nothing
            placed = {
                position: list(state.systems[position].command_tokens)
                for position in where
            }
            assert sorted(sum(placed.values(), [])) == ["p2", "p3"]
    finally:
        board_graph.bind_grid_provider(None)


# =========================================================================================
# Term Limits (an Absol-only law: no official counterpart, so PAX-only tests)
# =========================================================================================

LIMITS = "absol_limits"


def _limits_state(pax_registry: StaticDataRegistry, owners: dict[str, str]) -> GameState:
    state = _agenda_state(pax_registry, card=LIMITS, owners=owners)
    state.decks.action_card_deck = [f"c{i}" for i in range(10)]
    return state


def test_term_limits_for_speaker_places_a_token_and_may_not_take_the_speaker(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _limits_state(pax_registry, _by_planet(_three_planets(pax_registry)))
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome in (("p3", "for"), ("p1", "for"), ("p2", "against")):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, outcome, [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert state.decks.agenda_laws[LIMITS] == "for"
        assert law_tokens.tokens(state, LIMITS) == {"p2": 1}  # the speaker's token
        # "may not take or receive the speaker token": the gift simply does not happen
        strategy_phase.set_speaker(state, "p2")
        assert state.speaker_id == "p2" and law_tokens.tokens(state, LIMITS) == {"p2": 1}
        # a player who takes the token places one of theirs ...
        strategy_phase.set_speaker(state, "p3")
        assert state.speaker_id == "p3"
        assert law_tokens.tokens(state, LIMITS) == {"p2": 1, "p3": 1}
        assert LIMITS in state.decks.agenda_laws
        # ... and once every player's token lies on the card, all of them are removed
        strategy_phase.set_speaker(state, "p1")
        assert state.speaker_id == "p1"
        assert law_tokens.tokens(state, LIMITS) == {}
        # the law stays; the lock is over, so a former speaker may take the token again
        strategy_phase.set_speaker(state, "p2")
        assert state.speaker_id == "p2"


def test_term_limits_against_draws_exhausts_politics_and_collects_notes(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _limits_state(pax_registry, _against_owners(pax_registry))
    state.players["p1"].strategy_cards = [3]  # Politics
    state.players["p2"].private.promissory_notes = ["grn_an"]
    state.players["p3"].private.promissory_notes = ["red_pc"]
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome in (("p3", "against"), ("p1", "for"), ("p2", "against")):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, outcome, [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _answer_all_single(state, pax_registry)
        assert len(state.players["p2"].private.action_cards) == 2  # the top "Against" voter
        assert state.players["p3"].private.action_cards == []
        assert 3 in state.players["p1"].exhausted_strategy_cards  # Politics exhausted
        # each Against voter hands 1 note to the player who voted For
        assert sorted(state.players["p1"].private.promissory_notes) == ["grn_an", "red_pc"]
        assert state.players["p2"].private.promissory_notes == []
        assert state.players["p3"].private.promissory_notes == []


# =========================================================================================
# The spend route and the bot
# =========================================================================================


def _route_case() -> PaxCardCase:
    def setup(state: GameState, registry: StaticDataRegistry) -> GameState:
        out = _agenda_state(registry, card="x", owners={})
        out.phase = Phase.ACTION
        out.agenda = None
        out.active_player_id = "p2"
        out.decks.agenda_laws = {"travel_ban": "for"}
        out.decks.agenda_law_tokens = {"travel_ban": {"p1": 3}}
        return out

    return _case(
        "agendas:travel_ban",
        setup=setup,
        act=lambda game: game.state,
        expect_official=lambda run: None,
        expect_pax=lambda run: None,
        outcome=lambda run: run.mode,
        label=None,
        visible=False,
    )


def test_spend_route_discards_a_token_and_leaves_an_activity_entry(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    from src.api.actor import ACTOR_HEADER
    from tests.pax_kit import paired_games

    with paired_games(_route_case(), with_client=True, official=registry, pax=pax_registry) as (
        _official,
        pax,
    ):
        body = {"player_id": "p1", "law": "travel_ban"}
        # another player cannot spend p1's token
        denied = pax.client.post(
            "/agenda/law-token/spend", json=body, headers={ACTOR_HEADER: "p2"}
        )
        assert denied.status_code in (403, 422)
        # no token -> 422 and the state is untouched
        refused = pax.client.post(
            "/agenda/law-token/spend",
            json={"player_id": "p3", "law": "travel_ban"},
            headers={ACTOR_HEADER: "p3"},
        )
        assert refused.status_code == 422
        ok = pax.client.post(
            "/agenda/law-token/spend", json=body, headers={ACTOR_HEADER: "p1"}
        )
        assert ok.status_code == 200, ok.text
        assert law_tokens.count(pax.app_state, "travel_ban", "p1") == 2
        feed = pax._app.state.ctx.service.activity_feed()  # noqa: SLF001 (the kit's own app)
        rows = {row[1]: row[4] for row in feed}
        assert "agenda:law-token:p1:travel_ban" in rows
        assert rows["agenda:law-token:p1:travel_ban"] is not None  # visible in the Activity feed


def test_bot_is_offered_the_spend_and_the_referee_accepts_it(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    from src.engine import actions as act
    from tests.pax_kit import bot_legal_moves, paired_games

    with paired_games(_route_case(), official=registry, pax=pax_registry) as (official, pax):
        spend = act.LawTokenSpend(player_id="p1", law="travel_ban")
        assert spend not in bot_legal_moves(official, "p1")  # no tokens in an official game
        assert spend in bot_legal_moves(pax, "p1")
        assert act.LawTokenSpend(player_id="p3", law="travel_ban") not in bot_legal_moves(
            pax, "p3"
        )  # a player without a token is offered nothing


# =========================================================================================
# Combo: Dictate Policy (PAX secret objective, T-0109) with an Absol law
# =========================================================================================


def _dictate_policy_state(registry: StaticDataRegistry, owners: dict[str, str]) -> GameState:
    out = _agenda_state(registry, card="articles_war", owners=owners)
    out.decks.agenda_laws = {"minister_commerce": "p3", "conventions": "for"}
    out.players["p1"].private.secret_objectives = ["dp"]
    return out


def _claims(state: GameState) -> list[str]:
    return [c.objective for c in state.players["p1"].private.claimable_objectives]


def test_dictate_policy_counts_an_absol_law_that_resolves_for(
    pax_registry: StaticDataRegistry,
) -> None:
    owners = _by_planet(_three_planets(pax_registry))
    state = _dictate_policy_state(pax_registry, owners)
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert _claims(state) == []  # 2 laws at the start of the agenda: not yet
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    # "A 'For' outcome of a law is resolved and it is the third or later law in play": Articles of
    # War (with its 3 tokens) is the third law and was resolved For.
    assert len(state.decks.agenda_laws) == 3
    assert law_tokens.count(state, "articles_war", "p1") == 3
    assert _claims(state) == ["dp"]


def test_dictate_policy_is_not_met_by_an_absol_law_that_resolves_against(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _dictate_policy_state(pax_registry, _against_owners(pax_registry))
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    assert "articles_war" not in state.decks.agenda_laws
    assert _claims(state) == []

def test_articles_of_war_against_offers_one_placement_per_mech_in_reinforcements(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import triggers
    from src.core.production import reinforcements_left

    state = _agenda_state(pax_registry, card="articles_war", owners=_against_owners(pax_registry))
    with BoundRegistry(pax_registry):
        left = reinforcements_left(state, "p2", "mech")
        assert left is not None and left >= 2
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome in (("p3", "against"), ("p1", "for"), ("p2", "against")):
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, outcome, [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        offers = [o for o in state.pending_offers if o.player_id == "p2"]
        assert len(offers) == left  # "any number of mechs": decline the rest
        planet = _planet_of(state, "p2")
        for offer in offers[:2]:
            state = triggers.accept_offer(state, "p2", offer.id, {"planet": planet})
        assert state.systems["101"].planet_units[planet]["p2"]["mech"] == 2
        assert reinforcements_left(state, "p2", "mech") == left - 2
