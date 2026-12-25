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
from src.core.game_state import (
    AgendaStep,
    ControlType,
    GameState,
    Phase,
    PlayerState,
    TacticalStep,
)
from src.core.hooks import agendas_laws as official_laws
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxRun, run_pax_case
from tests.test_exploration import _choice_card_id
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
    """Answers the top "For" voter's frontier-token offer with ``positions`` and picks the first
    one on the map (T-0929: a person picks every token, also the only one)."""

    def answers(state: GameState, registry: StaticDataRegistry) -> GameState:
        from src.core import triggers

        mine = [o for o in state.pending_offers if o.player_id == "p1"]
        if not mine:  # the official card never offers the exploration
            return state
        state = triggers.accept_offer(state, "p1", mine[0].id, {"positions": list(positions)})
        assert state.systems[positions[0]].frontier_token  # nothing is drawn before the pick
        order = next(o for o in state.pending_offers if o.player_id == "p1")
        assert order.mandatory and order.label == "Explore the frontier tokens in your order"
        return triggers.accept_offer(state, "p1", order.id, {"position": positions[0]})

    return answers


def test_shared_research_for_explores_a_frontier_token_in_an_anomaly(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _anomaly_state(reg, "shared_research", _by_planet(_three_planets(reg)))
        # A card with a choice stays open; one with nothing to choose resolves itself (T-0906).
        out.decks.exploration_deck["frontier"] = [_choice_card_id(reg, "frontier")]
        return out

    def expect_official(run: PaxRun) -> None:
        assert run.after.systems["102"].frontier_token  # the official card never explores

    def expect_pax(run: PaxRun) -> None:
        assert not run.after.systems["102"].frontier_token  # the top voter explored it
        assert run.after.exploration is not None
        assert run.after.exploration.player_id == "p1"
        current = run.after.exploration.current
        assert current is not None and current.deck == "frontier"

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


def test_shared_research_bot_top_voter_explores_without_a_click(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0929 attempt 4: a bot top voter names the token and the agenda goes on by itself - no map
    pick, no draw and no Done that nobody would click; the card is explored once."""
    from src.core import board_graph, state_grid, triggers, turn_flow

    state = _anomaly_state(
        pax_registry, "shared_research", _by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].control_type = ControlType.BOT
    state.decks.exploration_deck["frontier"] = ["urf1"]  # a fragment: nothing to choose
    grid = state_grid.grid_from_state(state, pax_registry)
    board_graph.bind_grid_provider(lambda: grid)
    try:
        with BoundRegistry(pax_registry):
            state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
            for pid, outcome, planets in _for_votes(state):
                state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
            state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
            offer = next(o for o in state.pending_offers if o.player_id == "p1")
            state = triggers.accept_offer(state, "p1", offer.id, {"positions": ["102"]})
            assert state.exploration is None and not state.pending_offers
            assert [e["cardId"] for e in state.exploration_outcomes] == ["urf1"]
            assert turn_flow.agenda_decisions_reason(state) is None
    finally:
        board_graph.bind_grid_provider(None)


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


# =========================================================================================
# T-0370: PAX ruling points, Minister of Exploration ... Prophecy of Ixth (+ Research /3)
# =========================================================================================


def _minister_state(pax_registry: StaticDataRegistry, card: str) -> GameState:
    """A PAX state with ``card`` in play as a law owned by p1 (no agenda being voted on)."""
    state = _agenda_state(pax_registry, card="x", owners={})
    state.decks.agenda_laws = {card: "p1"}
    return state


@pax_ruling("C_agendas/minister-of-exploration/1")
def test_minister_exploration_extra_token_from_reinforcements_owner_chooses_pool(
    pax_registry: StaticDataRegistry,
) -> None:
    """The extra Leadership-secondary token leaves reinforcements and goes to the chosen pool."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    def pools(state: GameState, pid: str) -> tuple[int, int, int, int]:
        player = state.players[pid]
        return (
            player.tactical_cc, player.fleet_cc, player.strategic_cc, player.cc_reinf,
        )

    state = _minister_state(pax_registry, "minister_exploration")
    with BoundRegistry(pax_registry):
        before = pools(state, "p1")
        triggers.fire(
            state, GameEvent.STRATEGIC_ACTION, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "ability": "secondary", "initiative": 1},
        )
        offers = [o for o in state.pending_offers if o.player_id == "p1"]
        assert offers, "the owner is offered the additional token"
        out = triggers.accept_offer(state, "p1", offers[0].id, {"pools": ["fleet"]})
        # reinforcements -1, the CHOSEN pool (fleet) +1, the other pools untouched
        assert pools(out, "p1") == (before[0], before[1] + 1, before[2], before[3] - 1)
        # a non-owner following Leadership gets no such offer ...
        other = _minister_state(pax_registry, "minister_exploration")
        triggers.fire(
            other, GameEvent.STRATEGIC_ACTION, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "ability": "secondary", "initiative": 1},
        )
        assert not [o for o in other.pending_offers if o.player_id == "p2"]
        # ... and neither does the owner when reinforcements are empty (nothing to take from)
        empty = _minister_state(pax_registry, "minister_exploration")
        empty.players["p1"].cc_reinf = 0
        triggers.fire(
            empty, GameEvent.STRATEGIC_ACTION, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "ability": "secondary", "initiative": 1},
        )
        assert not empty.pending_offers


@pax_ruling("C_agendas/minister-of-exploration/2")
def test_minister_exploration_explores_frontier_or_own_planet_only_when_a_target_exists(
    pax_registry: StaticDataRegistry,
) -> None:
    """After a tactical action: frontier token or a planet holding the owner's units (only then)."""
    from src.core import exploration, triggers
    from src.core.game_events import GameEvent, Moment
    from src.core.game_state import SystemState

    def fire(state: GameState) -> None:
        triggers.fire(
            state, GameEvent.TACTICAL_ACTION, Moment.END, subject="p1",
            ctx={"position": "101", "player": "p1"},
        )

    state = _minister_state(pax_registry, "minister_exploration")
    state.phase = Phase.ACTION
    planet = next(
        p for p in sorted(pax_registry.planets)
        if exploration.planet_traits(pax_registry, p, state)
    )
    state.systems["101"] = SystemState(
        position="101", system_id="1",
        planet_owners={planet: "p1"},
        planet_units={planet: {"p1": {"infantry": 1}}},
        space_units={"p1": {"destroyer": 1}},
    )
    state.systems["101"].frontier_token = True
    with BoundRegistry(pax_registry):
        fire(state)
        offers = [o for o in state.pending_offers if o.player_id == "p1"]
        assert offers, "a frontier token and an own planet both exist"
        hook = rules_hooks.hook_by_seq(offers[0].hook_seq)
        assert hook is not None and hook.inputs is not None
        inputs = hook.inputs(state, pax_registry, "p1", offers[0].ctx)
        targets = {o["value"] for item in inputs for o in item.get("options", [])}
        assert targets == {"frontier", f"planet:{planet}"}
        out = triggers.accept_offer(state, "p1", offers[0].id, {"target": "frontier"})
        assert out.exploration is not None and out.exploration.player_id == "p1"
        assert not out.systems["101"].frontier_token
        # no frontier token and no unit of the owner in the active system: no offer at all
        bare = _minister_state(pax_registry, "minister_exploration")
        bare.phase = Phase.ACTION
        fire(bare)
        assert not bare.pending_offers


@pax_ruling("C_agendas/minister-of-industry/1")
def test_minister_industry_plus4_on_every_dock_including_pax_variants(
    pax_registry: StaticDataRegistry,
) -> None:
    """PRODUCTION +4 on every space dock of the owner, the PAX dock variants included."""
    from src.core import production
    from src.core.game_state import SystemState
    from src.core.unit_catalog import is_space_dock

    def per_unit(base_type: str) -> int:
        state = _minister_state(pax_registry, "minister_industry")
        state.phase = Phase.ACTION
        planet = next(iter(sorted(pax_registry.planets)))
        state.systems["101"] = SystemState(
            position="101", system_id="1",
            planet_owners={planet: "p1"},
            planet_units={planet: {"p1": {base_type: 1}}},
        )
        with BoundRegistry(pax_registry):
            producers = production.producers(state, pax_registry, "p1", "101")
        mine = [p for p in producers if p.base_type == base_type]
        assert mine, f"{base_type} must produce"
        return mine[0].per_unit

    def base_value(base_type: str) -> int:
        state = _minister_state(pax_registry, "minister_industry")
        state.decks.agenda_laws = {}
        state.phase = Phase.ACTION
        planet = next(iter(sorted(pax_registry.planets)))
        state.systems["101"] = SystemState(
            position="101", system_id="1",
            planet_owners={planet: "p1"},
            planet_units={planet: {"p1": {base_type: 1}}},
        )
        with BoundRegistry(pax_registry):
            producers = production.producers(state, pax_registry, "p1", "101")
        return [p for p in producers if p.base_type == base_type][0].per_unit

    for base_type in ("spacedock", "plenaryorbital"):
        assert is_space_dock(base_type, pax_registry)
        assert per_unit(base_type) == base_value(base_type) + 4
        # a non-owner dock gains nothing
        state = _minister_state(pax_registry, "minister_industry")
        state.decks.agenda_laws = {"minister_industry": "p1"}
        planet = next(iter(sorted(pax_registry.planets)))
        state.systems["101"] = SystemState(
            position="101", system_id="1",
            planet_owners={planet: "p2"},
            planet_units={planet: {"p2": {base_type: 1}}},
        )
        with BoundRegistry(pax_registry):
            assert production.producers(state, pax_registry, "p2", "101")[0].per_unit == (
                base_value(base_type)
            )


def _peace_state(pax_registry: StaticDataRegistry) -> GameState:
    """p1 owns Minister of Peace; p2 activates system 101, which holds p3's infantry."""
    state = _agenda_state(
        pax_registry, card="minister_peace", owners=_by_planet(_three_planets(pax_registry))
    )
    state.phase = Phase.ACTION
    state.active_player_id = "p2"
    state.decks.agenda_laws = {"minister_peace": "p1"}
    state.players["p1"].strategic_cc = 1
    state.players["p1"].private.promissory_notes = ["p3_ps"]
    planet = _planet_of(state, "p3")
    state.systems["101"].planet_units = {planet: {"p3": {"infantry": 1}}}
    state.active_system = "101"
    return state


def _peace_offers(state: GameState) -> list[Any]:
    return [o for o in state.pending_offers if "Minister of Peace" in o.label]


@pax_ruling("C_agendas/minister-of-peace/3")
def test_minister_peace_owner_needs_no_units_any_other_players_unit_is_enough(
    pax_registry: StaticDataRegistry,
) -> None:
    """The owner p1 has no unit in the activated system; p3's unit alone triggers the offer."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = _peace_state(pax_registry)
    # the owner truly has nothing in 101, and the active player p2 has nothing either
    assert not state.systems["101"].space_units.get("p1")
    assert not state.systems["101"].planet_units.get(_planet_of(state, "p3"), {}).get("p1")
    with BoundRegistry(pax_registry):
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"position": "101", "player": "p2"},
        )
        offers = _peace_offers(state)
        assert [o.player_id for o in offers] == ["p1"]
        # only the active player's own units in the system: no offer
        only_active = _peace_state(pax_registry)
        planet = _planet_of(only_active, "p3")
        only_active.systems["101"].planet_units = {planet: {"p2": {"infantry": 1}}}
        triggers.fire(
            only_active, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"position": "101", "player": "p2"},
        )
        assert not _peace_offers(only_active)


@pax_ruling("C_agendas/minister-of-peace/4")
def test_minister_peace_offer_needs_strategy_token_and_giveable_note_and_law_stays(
    pax_registry: StaticDataRegistry,
) -> None:
    """No strategy token or no giveable note -> no offer; resolving keeps the law in play."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    def fire(state: GameState) -> None:
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"position": "101", "player": "p2"},
        )

    with BoundRegistry(pax_registry):
        no_token = _peace_state(pax_registry)
        no_token.players["p1"].strategic_cc = 0
        fire(no_token)
        assert not _peace_offers(no_token)
        no_note = _peace_state(pax_registry)
        no_note.players["p1"].private.promissory_notes = []
        fire(no_note)
        assert not _peace_offers(no_note)
        ready = _peace_state(pax_registry)
        fire(ready)
        offers = _peace_offers(ready)
        assert offers
        out = _answer_all_single(ready, pax_registry)
        assert out.decks.agenda_laws.get("minister_peace") == "p1"  # the law stays in play
        assert out.players["p1"].strategic_cc == 0  # the strategy token was spent
        assert "p3_ps" in out.players["p2"].private.promissory_notes


@pax_ruling("C_agendas/minister-of-peace/1")
def test_minister_peace_resolution_leaves_no_after_activation_window(
    pax_registry: StaticDataRegistry,
) -> None:
    """Once resolved, no "after you activate" / "after another activates" window survives."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = _peace_state(pax_registry)
    with BoundRegistry(pax_registry):
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"position": "101", "player": "p2"},
        )
        out = _answer_all_single(state, pax_registry)
        # the tactical action is over: there is no activated system left to react to
        assert out.active_system is None
        assert out.tactical_step is None
        assert out.turn_ended_early is True
        assert not [
            o for o in out.pending_offers if o.event == GameEvent.SYSTEM_ACTIVATED.value
        ]


@pax_ruling("C_agendas/minister-of-peace/2")
def test_minister_peace_active_player_may_still_end_turn_abilities(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """"At the end of your turn" abilities still fire when the active player ends their turn."""
    from src.core import triggers, turn_flow
    from src.core.game_events import GameEvent, Moment

    state = _peace_state(pax_registry)
    with BoundRegistry(pax_registry):
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"position": "101", "player": "p2"},
        )
        out = _answer_all_single(state, pax_registry)
        fired: list[tuple[str, str]] = []
        real = triggers.fire

        def spy(st: GameState, event: GameEvent, moment: Moment, **kw: Any) -> Any:
            fired.append((event.value, moment.value))
            return real(st, event, moment, **kw)

        monkeypatch.setattr(triggers, "fire", spy)
        ended = turn_flow.end_turn(out, "p2")
        assert (GameEvent.TURN.value, Moment.END.value) in fired
        assert ended.active_player_id != "p2"  # the turn really ended afterwards


@pax_ruling("C_agendas/minister-of-policy/1")
def test_minister_policy_deal_replaces_random_draw_and_extras_follow(
    pax_registry: StaticDataRegistry,
) -> None:
    """Players+1 pool: owner keeps 2, one to each other; a >1-draw player draws the extra."""
    from src.core import status_phase, triggers
    from src.core.components import ComponentCategory
    from src.core.game_events import GameEvent, Moment
    from src.core.game_state import StatusPhaseState, StatusStep

    cards = sorted(pax_registry.catalog.all(ComponentCategory.ACTION_CARD))[:6]
    state = _minister_state(pax_registry, "minister_policy")
    state.phase = Phase.STATUS
    state.decks.action_card_deck = list(cards)
    state.decks.action_card_discard = []
    state.status = StatusPhaseState(step=StatusStep.SCORE_OBJECTIVES)
    state.players["p2"].technologies = ["nm"]  # Neural Motivator: draws 2 in the status phase
    with BoundRegistry(pax_registry):
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER,
            ctx={"ability": status_phase.ACTION_CARD_DEAL, "step": "DRAW_ACTION_CARDS"},
        )
        offer = next(
            o
            for o in state.pending_offers
            if o.label == "Minister of Policy: deal the action cards"
        )
        pool = list(state.decks.action_card_deck[:4])  # 3 players + 1
        out = triggers.accept_offer(
            state, "p1", offer.id, {"deal": [f"{pool[0]}>p2", f"{pool[1]}>p3"]}
        )
    assert set(out.players["p1"].private.action_cards) == set(pool[2:])  # owner keeps 2
    assert out.players["p3"].private.action_cards == [pool[1]]
    # p2: the dealt card plus its normal extra draw (the deck's fifth card), as normal
    assert set(out.players["p2"].private.action_cards) == {pool[0], cards[4]}
    assert out.decks.action_card_deck == cards[5:]


@pax_ruling("C_agendas/minister-of-sciences/1")
def test_minister_sciences_secondary_without_command_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """The owner follows the Technology secondary without spending a command token."""
    from src.core import strategic_action, technology

    def free_tech(state: GameState) -> str:
        for tech in technology.tech_pool(state, pax_registry, "p1").values():
            if tech.faction or technology.UNIT_UPGRADE in tech.types:
                continue
            if not technology.prerequisites(tech):
                return str(tech.id)
        raise AssertionError("no zero-prerequisite technology")

    state = _minister_state(pax_registry, "minister_sciences")
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    state.players["p1"].strategic_cc = 1
    with BoundRegistry(pax_registry):
        assert rules_hooks.permits(
            rules_hooks.POINT_STRATEGY_SECONDARY_FREE, state, "p1", {"initiative": 7}
        )
        assert not rules_hooks.permits(
            rules_hooks.POINT_STRATEGY_SECONDARY_FREE, state, "p2", {"initiative": 7}
        )
        assert not rules_hooks.permits(
            rules_hooks.POINT_STRATEGY_SECONDARY_FREE, state, "p1", {"initiative": 1}
        )
        state = state.clone()
        strategic_action.begin_strategize_secondary(state, "p1", 7)
        out = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True, payload={"tech": free_tech(state)}
        )
        out = _answer_all_single(out, pax_registry)
    assert out.players["p1"].strategic_cc == 1  # no command token was spent
    assert out.players["p1"].technologies  # the research happened


@pax_ruling("C_agendas/minister-of-sciences/2")
def test_minister_sciences_no_resources_covers_both_technology_abilities(
    pax_registry: StaticDataRegistry,
) -> None:
    """No-resources applies to the secondary (4) and to the primary's paid research (6)."""
    from src.core.strategy_cards.base import CardContext
    from src.core.strategy_cards.technology import research_options

    state = _minister_state(pax_registry, "minister_sciences")
    with BoundRegistry(pax_registry):
        assert rules_hooks.permits(rules_hooks.POINT_TECHNOLOGY_SC_FREE, state, "p1")
        assert not rules_hooks.permits(rules_hooks.POINT_TECHNOLOGY_SC_FREE, state, "p2")
        ctx = CardContext(registry=pax_registry)
        # the secondary's research cost (4 resources) and the primary's second research (6)
        assert research_options(state, ctx, "p1", 4)["cost"] == 0
        assert research_options(state, ctx, "p1", 6)["cost"] == 0
        # a player without the law still pays both
        assert research_options(state, ctx, "p2", 4)["cost"] == 4
        assert research_options(state, ctx, "p2", 6)["cost"] == 6


@pax_ruling("C_agendas/minister-of-war/1")
def test_minister_war_action_uses_the_turn_action_and_is_once_per_round(
    pax_registry: StaticDataRegistry,
) -> None:
    """ACTION exhausts the card (round marker) and consumes the turn's action."""
    from src.core import action_budget, triggers
    from src.core.game_events import GameEvent, Moment

    state = _minister_state(pax_registry, "minister_war")
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    state.players["p1"].strategic_cc = 1
    state.systems["101"].command_tokens = ["p1"]
    with BoundRegistry(pax_registry):
        triggers.fire(
            state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"}
        )
        offers = [o for o in state.pending_offers if o.player_id == "p1"]
        assert offers
        out = _answer_all_single(state, pax_registry)
        assert "p1" not in out.systems["101"].command_tokens  # the token was lifted
        assert out.players["p1"].strategic_cc == 0  # 1 strategy token spent
        # the component action used this turn's action
        assert out.players["p1"].took_action_this_turn is True
        assert action_budget.actions_left(out, "p1") == 0
        with pytest.raises(ValueError, match="already took an action"):
            action_budget.require_free_action(out, "p1")
        # exhausted for the round: a fresh turn start in the same round offers nothing
        triggers.fire(
            out, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"}
        )
        assert not [o for o in out.pending_offers if o.player_id == "p1"]


# --- Miscount Disclosed helpers (PAX) -------------------------------------------------------


def _abstain_all(state: GameState, registry: StaticDataRegistry) -> GameState:
    while (voter := agenda_phase.current_voter(state)) is not None:
        state = agenda_phase.abstain(state, registry, voter)
    return state


def _agenda_finish(
    state: GameState, registry: StaticDataRegistry, outcome: str | None = None
) -> GameState:
    state = _abstain_all(state, registry)
    if state.agenda is not None and state.agenda.step is AgendaStep.TIEBREAK:
        state = agenda_phase.decide_tie(
            state, registry, "p2", outcome or state.agenda.tied[0]
        )
    if state.agenda is not None and state.agenda.step is AgendaStep.COUNTED:
        state = agenda_phase.confirm_outcome(state, registry, "p2")
    return state


def _agenda_counted(
    state: GameState, registry: StaticDataRegistry, outcome: str | None = None
) -> GameState:
    state = _abstain_all(state, registry)
    if state.agenda is not None and state.agenda.step is AgendaStep.TIEBREAK:
        state = agenda_phase.decide_tie(
            state, registry, "p2", outcome or state.agenda.tied[0]
        )
    assert state.agenda is not None and state.agenda.step is AgendaStep.COUNTED
    return state


def _card_playable(state: GameState, registry: StaticDataRegistry, pid: str, card: str) -> bool:
    from src.core import action_cards

    rows = action_cards.playability(state, registry, pid)
    row = next((r for r in rows if r["card_id"] == card), None)
    return bool(row["playable"]) if row is not None else False


def _play_card(
    state: GameState, registry: StaticDataRegistry, pid: str, card: str, **params: Any
) -> GameState:
    from src.core import action_cards

    new, implemented = action_cards.play_action_card(state, registry, pid, card, params)
    assert implemented, card
    return new


def _miscount_state(
    pax_registry: StaticDataRegistry,
    law: str = "conscription",
    outcome: str = "for",
    *,
    deck: list[str] | None = None,
) -> GameState:
    """Miscount with ``law`` the only law in play; a second system carries the revote planets."""
    from src.core.game_state import SystemState
    from tests.test_pax_agendas_0 import _planet_by_influence

    used: set[str] = set()
    first = {
        _planet_by_influence(pax_registry, 3, used): "p1",
        _planet_by_influence(pax_registry, 2, used): "p2",
        _planet_by_influence(pax_registry, 1, used): "p3",
    }
    state = _agenda_state(pax_registry, card="miscount", owners=first)
    state.decks.agenda_laws = {law: outcome}
    state.decks.agenda_deck = ["miscount", *(deck or ["mutiny", "secret"])]
    second = {
        _planet_by_influence(pax_registry, 2, used): "p1",
        _planet_by_influence(pax_registry, 3, used): "p2",
        _planet_by_influence(pax_registry, 1, used): "p3",
    }
    state.systems["102"] = SystemState(position="102", system_id="115", planet_owners=second)
    return state


def _revote_planet(state: GameState, pid: str) -> str:
    return next(p for p, o in state.systems["102"].planet_owners.items() if o == pid)


def _miscount_to_revote(
    pax_registry: StaticDataRegistry, law: str = "conscription", outcome: str = "for"
) -> GameState:
    """Elect ``law`` on Miscount Disclosed and continue into its revote."""
    state = _miscount_state(pax_registry, law, outcome)
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in list(state.agenda.vote_order):  # type: ignore[union-attr]
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, law, [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = agenda_phase.continue_agenda(state, pax_registry, "p2")
    assert state.agenda is not None and state.agenda.agenda_id == law
    return state


@pax_ruling("C_agendas/miscount-disclosed/1")
def test_miscount_single_law_only_outcome_speaker_decides_riders_playable(
    pax_registry: StaticDataRegistry,
) -> None:
    """One law in play: only it (or abstain) may be voted; no votes -> the speaker decides."""
    state = _miscount_state(pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert out.agenda is not None and out.agenda.outcomes == ["conscription"]
        with pytest.raises(ValueError):
            agenda_phase.cast_vote(out, pax_registry, "p3", "for", [_planet_of(out, "p3")])
        out.players["p3"].private.action_cards = ["trade_rider"]
        assert _card_playable(out, pax_registry, "p3", "trade_rider")  # riders may still be played
        out = _play_card(out, pax_registry, "p3", "trade_rider", outcome="conscription")
        out = _agenda_finish(out, pax_registry, "conscription")
        assert out.agenda is not None and out.agenda.tied == []
        # with no votes cast at all the speaker must pick the (only) law, nothing else
        state2 = _miscount_state(pax_registry)
        out2 = agenda_phase.reveal_agenda(state2, pax_registry, "p2")
        out2 = _abstain_all(out2, pax_registry)
        assert out2.agenda is not None and out2.agenda.tied == ["conscription"]
        with pytest.raises(ValueError):
            agenda_phase.decide_tie(out2, pax_registry, "p2", "for")
        out2 = agenda_phase.decide_tie(out2, pax_registry, "p2", "conscription")
        assert out2.agenda is not None and out2.agenda.pending_outcome == "conscription"


@pax_ruling("C_agendas/miscount-disclosed/2")
def test_miscount_elected_law_stays_in_play_during_the_revote(
    pax_registry: StaticDataRegistry,
) -> None:
    """The elected law remains in play (and in force) while it is being voted on again."""
    from src.core import rules_hooks

    out = _miscount_to_revote(pax_registry, "conscription")
    assert out.decks.agenda_laws == {"conscription": "for"}
    with BoundRegistry(pax_registry):
        # its For effect is still active during the revote: 1 unit per 2 TG instead of per 1
        assert rules_hooks.modify(
            rules_hooks.POINT_PRODUCTION_UNITS_PER_COST, out, "p1", 2
        ) == 1


@pax_ruling("C_agendas/miscount-disclosed/3")
def test_miscount_riders_resolve_then_riders_on_the_elected_law(
    pax_registry: StaticDataRegistry,
) -> None:
    """Riders on Miscount resolve after election; the law is then treated as revealed for riders."""
    state = _miscount_state(pax_registry)
    state.players["p3"].private.action_cards = ["trade_rider", "trade_rider"]
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        out = _play_card(out, pax_registry, "p3", "trade_rider", outcome="conscription")
        out = _agenda_finish(out, pax_registry, "conscription")
        assert out.players["p3"].trade_goods == 5  # the Miscount rider resolved first
        out = agenda_phase.continue_agenda(out, pax_registry, "p2")
        assert out.agenda is not None and out.agenda.agenda_id == "conscription"
        assert _card_playable(out, pax_registry, "p3", "trade_rider")  # treated as revealed
        out = _play_card(out, pax_registry, "p3", "trade_rider", outcome="against")
        out = _agenda_finish(out, pax_registry, "against")
        assert out.players["p3"].trade_goods == 10


@pax_ruling("C_agendas/miscount-disclosed/4")
def test_miscount_veto_and_quash_on_the_elected_law_discard_and_replace_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """Veto and Quash may be played on the elected law; it is discarded and replaced."""
    from src.core import faction_components

    out = _miscount_to_revote(pax_registry, "conscription")
    out.players["p1"].private.action_cards = ["veto"]
    with BoundRegistry(pax_registry):
        assert _card_playable(out, pax_registry, "p1", "veto")
        out = _play_card(out, pax_registry, "p1", "veto")
        assert "conscription" not in out.decks.agenda_laws
        assert out.agenda is not None and out.agenda.agenda_id == "mutiny"  # replaced
    # Quash (Xxcha) does the same on a PAX revote
    out2 = _miscount_to_revote(pax_registry, "conscription")
    out2.players["p1"].faction = "xxcha"
    with BoundRegistry(pax_registry):
        assert faction_components.block_reason(out2, pax_registry, "p1", "ability", "quash") is None
        out2, implemented = faction_components.play(
            out2, pax_registry, "p1", "ability", "quash"
        )
        assert implemented
        assert "conscription" not in out2.decks.agenda_laws
        assert out2.agenda is not None and out2.agenda.agenda_id == "mutiny"


@pax_ruling("C_agendas/miscount-disclosed/5")
def test_miscount_classified_without_candidates_is_discarded_and_replaced(
    pax_registry: StaticDataRegistry,
) -> None:
    """Classified elected, no other secret objective electable: discarded and replaced."""
    state = _miscount_state(pax_registry, "classified", "s8", deck=["mutiny"])
    state.objectives.revealed = ["s8"]
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in list(out.agenda.vote_order):  # type: ignore[union-attr]
            out = agenda_phase.cast_vote(
                out, pax_registry, pid, "classified", [_planet_of(out, pid)]
            )
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        out = agenda_phase.continue_agenda(out, pax_registry, "p2")
        assert out.agenda is not None and out.agenda.agenda_id == "classified"
        assert out.agenda.unresolvable
        out = agenda_phase.discard_unresolvable(out, pax_registry, "p2")
        assert "classified" not in out.decks.agenda_laws
        assert "classified" in out.decks.agenda_discard
        out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        assert out.agenda is not None and out.agenda.agenda_id == "mutiny"
        assert out.agenda.agenda_number == 1


@pax_ruling("C_agendas/miscount-disclosed/6")
def test_miscount_planets_not_readied_and_revote_keeps_second_agenda_slot(
    pax_registry: StaticDataRegistry,
) -> None:
    """No readying between the votes; the revote is not the second agenda (three votes possible)."""
    state = _miscount_state(pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        planet = _planet_of(out, "p3")
        for pid in list(out.agenda.vote_order):  # type: ignore[union-attr]
            out = agenda_phase.cast_vote(
                out, pax_registry, pid, "conscription", [_planet_of(out, pid)]
            )
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        out = agenda_phase.continue_agenda(out, pax_registry, "p2")
        assert planet in out.players["p3"].exhausted_planets  # not readied between the votes
        assert out.agenda is not None and out.agenda.agenda_number == 1
        out = _agenda_finish(out, pax_registry, "for")
        out = agenda_phase.continue_agenda(out, pax_registry, "p2")
        assert out.agenda is not None and out.agenda.step is AgendaStep.REVEAL
        assert out.agenda.agenda_number == 2  # a third agenda vote happens in this phase
        assert planet in out.players["p3"].exhausted_planets


@pax_ruling("C_agendas/miscount-disclosed/7")
def test_miscount_deadly_plot_after_either_vote(pax_registry: StaticDataRegistry) -> None:
    """Deadly Plot after the Miscount vote keeps the law; after the revote it discards it."""
    # after the vote on Miscount Disclosed itself
    state = _miscount_state(pax_registry)
    state.decks.agenda_laws = {"conscription": "for", "sanctions": "for"}
    state.players["p3"].private.action_cards = ["deadly_plot", "trade_rider"]
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        out = _play_card(out, pax_registry, "p3", "trade_rider", outcome="sanctions")
        out = _agenda_counted(out, pax_registry, "conscription")
        assert _card_playable(out, pax_registry, "p3", "deadly_plot")
        out = _play_card(out, pax_registry, "p3", "deadly_plot")
        assert out.decks.agenda_laws["conscription"] == "for"  # the law stays, no revote
        out = agenda_phase.continue_agenda(out, pax_registry, "p2")
        assert out.agenda is not None and out.agenda.step is AgendaStep.REVEAL
    # after the vote on the elected law
    out2 = _miscount_to_revote(pax_registry, "conscription")
    out2.players["p3"].private.action_cards = ["deadly_plot"]
    with BoundRegistry(pax_registry):
        out2 = agenda_phase.cast_vote(
            out2, pax_registry, "p3", "against", [_revote_planet(out2, "p3")]
        )
        out2 = agenda_phase.cast_vote(
            out2, pax_registry, "p1", "for", [_revote_planet(out2, "p1")]
        )
        out2 = agenda_phase.cast_vote(
            out2, pax_registry, "p2", "for", [_revote_planet(out2, "p2")]
        )
        assert out2.agenda is not None and out2.agenda.step is AgendaStep.COUNTED
        assert _card_playable(out2, pax_registry, "p3", "deadly_plot")
        out2 = _play_card(out2, pax_registry, "p3", "deadly_plot")
        assert "conscription" not in out2.decks.agenda_laws
        assert "conscription" in out2.decks.agenda_discard


@pax_ruling("C_agendas/miscount-disclosed/8")
def test_miscount_transaction_may_be_made_again_during_the_revote(
    pax_registry: StaticDataRegistry,
) -> None:
    """A transaction made during Miscount Disclosed does not block one during the revote."""
    state = _miscount_state(pax_registry)
    with BoundRegistry(pax_registry):
        out = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        out.players["p1"].transacted_with = ["p3"]  # made while voting on Miscount
        out.players["p3"].transacted_with = ["p1"]
        for pid in list(out.agenda.vote_order):  # type: ignore[union-attr]
            out = agenda_phase.cast_vote(
                out, pax_registry, pid, "conscription", [_planet_of(out, pid)]
            )
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        out = agenda_phase.continue_agenda(out, pax_registry, "p2")
        assert out.players["p1"].transacted_with == []  # one more transaction per pair allowed
        assert out.players["p3"].transacted_with == []


@pax_ruling("C_agendas/miscount-disclosed/9")
def test_miscount_extra_votes_go_to_the_top_miscount_voter(
    pax_registry: StaticDataRegistry,
) -> None:
    """1 extra vote per player in the revote goes to whoever cast the most votes on Miscount."""
    out = _miscount_to_revote(pax_registry, "conscription")  # p1 cast 3, the most, for the law
    with BoundRegistry(pax_registry):
        assert agenda_phase.extra_votes(out, pax_registry, "p1", base_votes=0) == 3
        assert agenda_phase.extra_votes(out, pax_registry, "p2", base_votes=0) == 0
        assert agenda_phase.extra_votes(out, pax_registry, "p3", base_votes=0) == 0
        # and the extra votes really swing the revote: p1's 2 ballot votes + 3 extra against
        by = {pid: _revote_planet(out, pid) for pid in ("p1", "p2", "p3")}
        out = agenda_phase.cast_vote(out, pax_registry, "p3", "against", [by["p3"]])
        out = agenda_phase.cast_vote(out, pax_registry, "p1", "against", [by["p1"]])
        out = agenda_phase.cast_vote(out, pax_registry, "p2", "for", [by["p2"]])
        out = agenda_phase.confirm_outcome(out, pax_registry, "p2")
        assert out.decks.agenda_laws.get("conscription") != "for"


# --- Mutiny ---------------------------------------------------------------------------------


def _mutiny_state(
    pax_registry: StaticDataRegistry, owners: dict[str, str]
) -> GameState:
    state = _agenda_state(pax_registry, card="mutiny", owners=owners)
    state.players["p2"].strategy_cards = [3]  # Politics (exhausted by a For outcome)
    return state


@pax_ruling("C_agendas/mutiny/1")
def test_mutiny_points_are_awarded_in_speaker_order(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whichever outcome resolves, VP move in speaker order (p2 speaker: p2, p3, p1)."""
    from src.core import objectives

    order: list[str] = []
    real = objectives.award_points

    def spy(st: GameState, pid: str, points: int, **kw: Any) -> None:
        order.append(pid)
        real(st, pid, points, **kw)

    monkeypatch.setattr(objectives, "award_points", spy)
    state = _mutiny_state(
        pax_registry, _by_planet(_three_planets(pax_registry))
    )
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    # For: p1 (top For voter) took the speaker token first, so the For voters are paid in
    # the (new) speaker order p1, p2, p3 -> p1 then p3 (p2 voted Against, gains nothing)
    assert order == ["p1", "p3"]
    # Against: the For voter loses its point (speaker order from p2: the only loser is p1)
    from src.core.hooks import agendas_pax_1

    losses: list[str] = []
    real_lose = agendas_pax_1.lose_points  # type: ignore[attr-defined]

    def lose_spy(st: GameState, pid: str, amount: int, **kw: Any) -> None:
        losses.append(pid)
        real_lose(st, pid, amount, **kw)

    monkeypatch.setattr(agendas_pax_1, "lose_points", lose_spy)
    state2 = _mutiny_state(pax_registry, _against_owners(pax_registry))
    state2.players["p1"].victory_points = 1
    with BoundRegistry(pax_registry):
        state2 = agenda_phase.reveal_agenda(state2, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state2):
            state2 = agenda_phase.cast_vote(state2, pax_registry, pid, outcome, planets)
        state2 = agenda_phase.confirm_outcome(state2, pax_registry, "p2")
    assert losses == ["p1"]


@pax_ruling("C_agendas/mutiny/2")
def test_mutiny_unanimity_ignores_a_player_who_could_not_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    """A player with no votes is not counted for "all players voted For"."""
    by_player = _three_planets(pax_registry)
    del by_player["p3"]  # p3 owns no planet: it cannot vote and must abstain
    state = _mutiny_state(pax_registry, _by_planet(by_player))
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert agenda_phase.current_voter(state) == "p3"
        state = agenda_phase.abstain(state, pax_registry, "p3")
        state = agenda_phase.cast_vote(state, pax_registry, "p1", "for", [_planet_of(state, "p1")])
        state = agenda_phase.cast_vote(state, pax_registry, "p2", "for", [_planet_of(state, "p2")])
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    assert state.agenda is not None and state.agenda.resolved_outcome == "for"
    # p1 (top For voter, new speaker) got its For point AND the unanimous point; p3 nothing
    assert state.players["p1"].victory_points == 2
    assert state.players["p2"].victory_points == 1
    assert state.players["p3"].victory_points == 0


@pax_ruling("C_agendas/mutiny/3")
def test_mutiny_unanimous_speaker_is_the_player_who_took_the_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """The "speaker" gaining the extra point is the top For voter, who took the token."""
    state = _mutiny_state(pax_registry, _by_planet(_three_planets(pax_registry)))
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")  # p2 starts as speaker
        for pid in list(state.agenda.vote_order):  # type: ignore[union-attr]
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "for", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    assert state.speaker_id == "p1"  # p1 cast the most For votes and took the token
    # p1: 1 for voting For + 1 as the (new) speaker; the old speaker p2 gets only its For point
    assert state.players["p1"].victory_points == 2
    assert state.players["p2"].victory_points == 1
    assert state.players["p3"].victory_points == 1


@pax_ruling("C_agendas/mutiny/4")
def test_mutiny_other_top_against_excludes_speaker_and_empty_hand_gives_no_note(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against, nobody For: speaker + other-top-Against gain; a note-less For voter gives none."""
    # other top Against voter excludes the speaker (p2, who has the most Against votes here)
    state = _mutiny_state(pax_registry, _against_owners(pax_registry))
    with BoundRegistry(pax_registry):
        # everyone Against (p2 speaker has 3, p1 has 2, p3 has 1)
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in list(state.agenda.vote_order):  # type: ignore[union-attr]
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "against", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    assert state.players["p2"].victory_points == 1  # the speaker
    assert state.players["p1"].victory_points == 1  # the OTHER top Against voter (not p2 again)
    assert state.players["p3"].victory_points == 0
    # a For voter with no note in hand gives none (and still loses the point)
    state2 = _mutiny_state(pax_registry, _against_owners(pax_registry))
    state2.players["p1"].victory_points = 2
    assert state2.players["p1"].private.promissory_notes == []
    with BoundRegistry(pax_registry):
        state2 = agenda_phase.reveal_agenda(state2, pax_registry, "p2")
        for pid, outcome, planets in _against_votes(state2):  # p1 For, p2/p3 Against
            state2 = agenda_phase.cast_vote(state2, pax_registry, pid, outcome, planets)
        state2 = agenda_phase.confirm_outcome(state2, pax_registry, "p2")
        state2 = _answer_all_single(state2, pax_registry)
    assert state2.players["p1"].victory_points == 1  # lost 1 VP
    assert state2.players["p2"].private.promissory_notes == []  # speaker received no note


# --- New Constitution -----------------------------------------------------------------------


def _constitution_state(
    pax_registry: StaticDataRegistry, owners: dict[str, str]
) -> GameState:
    state = _agenda_state(pax_registry, card="constitution", owners=owners)
    state.decks.agenda_laws = {"checks": "for", "regulations": "for"}
    state.decks.agenda_deck = ["constitution", "regulations", "checks"]
    return state


@pax_ruling("C_agendas/new-constitution/1")
def test_new_constitution_revealed_law_not_in_play_during_the_revote(
    pax_registry: StaticDataRegistry,
) -> None:
    """The revealed law enters play only if the revote resolves it For."""
    state = _constitution_state(pax_registry, _by_planet(_three_planets(pax_registry)))
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert state.decks.agenda_laws == {}  # old laws discarded, the new one not yet in play
        state = agenda_phase.continue_agenda(state, pax_registry, "p1")
        assert state.agenda is not None and state.agenda.agenda_id == "checks"
        assert "checks" not in state.decks.agenda_laws  # not a law in play during the vote
        for pid in list(state.agenda.vote_order):
            state = agenda_phase.abstain(state, pax_registry, pid)
        state = agenda_phase.decide_tie(state, pax_registry, "p1", "for")
        state = agenda_phase.confirm_outcome(state, pax_registry, "p1")
    assert state.decks.agenda_laws == {"checks": "for"}  # only now, after a For revote


@pax_ruling("C_agendas/new-constitution/2")
def test_new_constitution_other_revealed_agendas_shuffle_back(
    pax_registry: StaticDataRegistry,
) -> None:
    """Agendas revealed while searching for a law are shuffled back into the agenda deck."""
    state = _agenda_state(
        pax_registry, card="constitution", owners=_by_planet(_three_planets(pax_registry))
    )
    state.decks.agenda_laws = {"checks": "for"}
    # from the bottom: "mutiny" (a directive), then the law "checks"; "regulations" stays put
    state.decks.agenda_deck = ["constitution", "regulations", "checks", "mutiny"]
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _for_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
    assert state.agenda is not None and state.agenda.revote_law == "checks"
    assert "mutiny" in state.decks.agenda_deck  # shuffled back, not discarded
    assert "checks" not in state.decks.agenda_deck  # the revealed law was taken out to be voted


@pax_ruling("C_agendas/new-constitution/3")
def test_new_constitution_against_giver_chooses_receiver_and_note_or_gives_none(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: each Against voter/abstainer picks receiver + note; an empty hand gives none."""
    from src.core import triggers
    from src.core.game_state import SystemState
    from tests.test_pax_agendas_0 import _planet_by_influence

    with BoundRegistry(pax_registry):
        # A: the Against giver (p3, 5 votes from two planets) chooses receiver AND note:
        # p2 is a For voter, p1 is the other For voter - the gift goes to p2, not p1.
        used: set[str] = set()
        owners_a = {
            _planet_by_influence(pax_registry, 3, used): "p3",
            _planet_by_influence(pax_registry, 2, used): "p1",
            _planet_by_influence(pax_registry, 1, used): "p2",
        }
        state = _agenda_state(pax_registry, card="constitution", owners=owners_a)
        extra_p3 = _planet_by_influence(pax_registry, 2, used)
        state.systems["102"] = SystemState(
            position="102", system_id="115", planet_owners={extra_p3: "p3"}
        )
        state.players["p3"].private.promissory_notes = ["red_pc"]
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        p3_planets = [_planet_of(state, "p3"), extra_p3]
        state = agenda_phase.cast_vote(state, pax_registry, "p3", "against", p3_planets)
        state = agenda_phase.cast_vote(
            state, pax_registry, "p1", "for", [_planet_of(state, "p1")]
        )
        state = agenda_phase.cast_vote(
            state, pax_registry, "p2", "for", [_planet_of(state, "p2")]
        )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert state.agenda is not None and state.agenda.resolved_outcome == "against"
        offer = next(o for o in state.pending_offers if o.player_id == "p3")
        state = triggers.accept_offer(state, "p3", offer.id, {"gift": "p2|red_pc"})
        assert state.players["p2"].private.promissory_notes == ["red_pc"]
        assert state.players["p1"].private.promissory_notes == []
        assert state.players["p3"].private.promissory_notes == []
        # B: an abstainer with a note gives it; an Against voter with an empty hand gives none.
        # p2 (infl 3) Against, p1 (infl 2) For, p3 (infl 1) abstains holding a note.
        state_b = _agenda_state(
            pax_registry, card="constitution", owners=_against_owners(pax_registry)
        )
        state_b.players["p3"].private.promissory_notes = ["red_pc"]
        assert state_b.players["p2"].private.promissory_notes == []
        state_b = agenda_phase.reveal_agenda(state_b, pax_registry, "p2")
        state_b = agenda_phase.abstain(state_b, pax_registry, "p3")
        state_b = agenda_phase.cast_vote(
            state_b, pax_registry, "p1", "for", [_planet_of(state_b, "p1")]
        )
        state_b = agenda_phase.cast_vote(
            state_b, pax_registry, "p2", "against", [_planet_of(state_b, "p2")]
        )
        state_b = agenda_phase.confirm_outcome(state_b, pax_registry, "p2")
        assert state_b.agenda is not None and state_b.agenda.resolved_outcome == "against"
        # the empty-handed Against voter p2 was asked for nothing; the abstainer p3's single
        # legal gift (only receiver p1, only note red_pc) is the one transfer that happened
        assert not [o for o in state_b.pending_offers if o.player_id == "p2"]
        if state_b.pending_offers:  # a multi-option form would wait; a single gift resolves
            state_b = triggers.accept_offer(
                state_b,
                "p3",
                next(o for o in state_b.pending_offers if o.player_id == "p3").id,
                {"gift": "p1|red_pc"},
            )
        assert state_b.players["p1"].private.promissory_notes == ["red_pc"]
        assert state_b.players["p3"].private.promissory_notes == []


# --- Nexus Sovereignty ruling points --------------------------------------------------------


def _nexus_grid_state(pax_registry: StaticDataRegistry) -> tuple[GameState, Any]:
    """Alpha wormhole system 101 linked ONLY by wormhole to the nexus system 103."""
    from src.core.game_state import SystemState
    from src.core.hex_grid import HexGrid

    grid = HexGrid()
    for position, system_id in (("101", "39"), ("103", "82b")):  # alpha <-> Mallice Nexus
        definition = pax_registry.systems[system_id]
        grid.place_system(
            position, system_id, wormholes=list(definition.wormholes),
            anomalies=set(definition.anomalies),
        )
    grid.build_edges()
    assert grid.link_kind("101", "103") == "wormhole"
    state = _agenda_state(pax_registry, card="nexus", owners={})
    state.phase = Phase.ACTION
    state.agenda = None
    state.active_player_id = "p1"
    state.active_system = "101"
    state.decks.agenda_laws = {"nexus": "for"}
    state.systems["101"] = SystemState(
        position="101", system_id="39", space_units={"p1": {"cruiser": 1}}
    )
    state.systems["103"] = SystemState(
        position="103", system_id="82b", planet_owners={"mallice": "p2"},
        planet_units={"mallice": {"p2": {"pds": 1}}}, command_tokens=["p1"],
    )
    return state, grid


@pax_ruling("C_agendas/nexus-sovereignty/1")
def test_nexus_sovereignty_does_not_affect_the_creuss_player(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Creuss (ghost) player moves through the nexus wormholes despite the law."""
    from src.core import movement

    state, grid = _nexus_grid_state(pax_registry)
    with BoundRegistry(pax_registry):
        assert movement.wormhole_link_blocked(grid, state, "p1", "101", "103") is True
        state.players["p1"].faction = "ghost"  # The Ghosts of Creuss
        assert movement.wormhole_link_blocked(grid, state, "p1", "101", "103") is False
        assert not rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, "p1",
            {"position": "101", "neighbor": "103"},
        )
        # another player is still blocked by the same law
        assert movement.wormhole_link_blocked(grid, state, "p2", "103", "101") is True


@pax_ruling("C_agendas/nexus-sovereignty/2")
def test_nexus_sovereignty_blocks_retreat_through_nexus_wormholes(
    pax_registry: StaticDataRegistry,
) -> None:
    """Outside the movement step (a retreat), nexus alpha/beta wormholes still have no effect."""
    from src.core import movement, retreat

    state, grid = _nexus_grid_state(pax_registry)
    # p1 controls Mallice in the nexus (a retreat presence there), p2 has no ship in space there
    state.systems["103"].planet_owners = {"mallice": "p1"}
    state.systems["103"].planet_units = {"mallice": {"p1": {"infantry": 1}}}
    with BoundRegistry(pax_registry):
        assert "103" not in retreat.retreat_destinations(state, grid, "101", "p1")
        assert movement.wormhole_link_blocked(grid, state, "p1", "101", "103") is True
        state.decks.agenda_laws = {}
        assert movement.wormhole_link_blocked(grid, state, "p1", "101", "103") is False
        assert "103" in retreat.retreat_destinations(state, grid, "101", "p1")


@pax_ruling("C_agendas/nexus-sovereignty/3")
def test_nexus_sovereignty_deep_space_cannon_and_neighbours_use_wormholes(
    pax_registry: StaticDataRegistry,
) -> None:
    """DSC still shoots through the wormhole in Space Cannon Offense; players stay neighbours."""
    from src.core import neighbors, space_cannon

    state, grid = _nexus_grid_state(pax_registry)
    pds2 = next(
        u.required_tech_id for u in pax_registry.units.values()
        if u.base_type == "pds" and u.deep_space_cannon and u.required_tech_id and not u.faction
    )
    state.players["p2"].technologies = [pds2]  # p2's PDS II sits on Mallice, in the nexus
    with BoundRegistry(pax_registry):
        shooters = space_cannon.offense_shooters(state, grid, pax_registry, "p2")
        assert [s.position for s in shooters if s.remote] == ["103"]
        assert neighbors.neighbors_of("p1", state, grid) == {"p2"}


@pax_ruling("C_agendas/nexus-sovereignty/4")
def test_nexus_sovereignty_mallice_controller_spends_influence_at_any_time(
    pax_registry: StaticDataRegistry,
) -> None:
    """Mallice's controller pays 1 influence (not being active) so the active player ignores it."""
    state = _nexus_setup("nexus", {})(GameState(), pax_registry)
    state.phase = Phase.ACTION
    state.active_player_id = "p2"
    state = _law_in_play(state, "nexus")
    with BoundRegistry(pax_registry):
        # only Mallice's controller (p3) may pay, and paying works while p2 is active
        assert law_tokens.can_spend_nexus(state, "p3")
        assert not law_tokens.can_spend_nexus(state, "p1")
        law_tokens.spend_law(state, "p3", "nexus", {"planets": ["mallice"]})
        assert "mallice" in state.players["p3"].exhausted_planets  # 1 influence paid
        assert law_tokens.ignores(state, "nexus", "p2")  # the ACTIVE player ignores the law
        assert not law_tokens.ignores(state, "nexus", "p1")
        assert not law_tokens.can_spend_nexus(state, "p3")  # Mallice is spent: no second spend


# --- Political Censure ruling points --------------------------------------------------------


@pax_ruling("C_agendas/political-censure/1")
def test_political_censure_elected_player_may_play_confusing_before_resolution(
    pax_registry: StaticDataRegistry,
) -> None:
    """The elected player may play Confusing Legal Text before the card resolves."""
    state = _agenda_state(
        pax_registry, card="censure", owners=_by_planet(_three_planets(pax_registry))
    )
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _elect_p1_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        assert state.agenda is not None and state.agenda.pending_outcome == "p1"
        state.players["p1"].private.action_cards = ["confusing"]
        # before resolution p1 is not the owner yet, so the ban does not apply
        assert _card_playable(state, pax_registry, "p1", "confusing")
        state = _play_card(state, pax_registry, "p1", "confusing", player="p2")
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert state.decks.agenda_laws.get("censure") == "p2"  # the text changed the election


@pax_ruling("C_agendas/political-censure/2")
def test_political_censure_via_miscount_moves_the_point_to_the_new_owner(
    pax_registry: StaticDataRegistry,
) -> None:
    """Miscount elects the card: the previous owner loses 1 VP, the new owner gains 1."""
    state = _miscount_state(pax_registry, "censure", "p1")
    state.players["p1"].victory_points = 1  # the point from the previous election
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in list(state.agenda.vote_order):  # type: ignore[union-attr]
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "censure", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = agenda_phase.continue_agenda(state, pax_registry, "p2")
        state = agenda_phase.cast_vote(
            state, pax_registry, "p3", "p3", [_revote_planet(state, "p3")]
        )
        state = _agenda_finish(state, pax_registry, "p3")
    assert state.decks.agenda_laws.get("censure") == "p3"
    assert state.players["p1"].victory_points == 0  # previous owner lost the point
    assert state.players["p3"].victory_points == 1  # new owner gained it


@pax_ruling("C_agendas/political-censure/3")
def test_political_censure_owner_stays_silenced_during_a_revote(
    pax_registry: StaticDataRegistry,
) -> None:
    """While the law is voted on again it stays in play: the owner still cannot play actions."""
    from src.core import action_cards

    state = _miscount_state(pax_registry, "censure", "p1")
    state.players["p1"].victory_points = 1
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid in list(state.agenda.vote_order):  # type: ignore[union-attr]
            state = agenda_phase.cast_vote(
                state, pax_registry, pid, "censure", [_planet_of(state, pid)]
            )
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = agenda_phase.continue_agenda(state, pax_registry, "p2")
        assert state.decks.agenda_laws.get("censure") == "p1"  # still in play during the revote
        assert action_cards.forbidden_reason(state, "p1") is not None
        assert action_cards.forbidden_reason(state, "p3") is None


@pax_ruling("C_agendas/political-censure/4")
def test_political_censure_blocks_action_cards_only_and_no_self_discard(
    pax_registry: StaticDataRegistry,
) -> None:
    """Action cards are blocked, strategy cards are not; the owner cannot discard it themselves."""
    from src.core import action_cards, strategic_action
    from src.core.hooks.agendas_common import agenda_source

    state = _minister_state(pax_registry, "censure")
    state.phase = Phase.ACTION
    state.agenda = None
    state.active_player_id = "p1"
    state.players["p1"].strategy_cards = [3]
    with BoundRegistry(pax_registry):
        assert action_cards.forbidden_reason(state, "p1") is not None
        started = strategic_action.play_strategy_card(state, pax_registry, "p1", 3)
        assert started.pending_strategy is not None or started.pending_window is not None
        # no hook of this law gives its owner an optional discard of the card itself
        own = [h for h in rules_hooks._REGISTRY if h.source == agenda_source("censure")]  # noqa: SLF001
        assert own and not any(h.optional for h in own)


@pax_ruling("C_agendas/political-censure/5")
def test_political_censure_speaker_token_gift_blocked_and_elected_speaker_passes_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """"Cannot take or receive": a gift does not happen; an elected speaker passes it on."""
    # a gift/take of the token by the censured owner simply does not happen
    state = _minister_state(pax_registry, "censure")
    with BoundRegistry(pax_registry):
        strategy_phase.set_speaker(state, "p1")
        assert state.speaker_id == "p2"  # unchanged: p1 may not take or receive it
        strategy_phase.set_speaker(state, "p3")
        assert state.speaker_id == "p3"
    # an elected speaker passes the token to the other top voter
    state2 = _agenda_state(
        pax_registry, card="censure", owners=_by_planet(_three_planets(pax_registry))
    )
    state2.speaker_id = "p1"
    state2.active_player_id = "p1"
    with BoundRegistry(pax_registry):
        state2 = agenda_phase.reveal_agenda(state2, pax_registry, "p1")
        for pid in ("p2", "p3", "p1"):
            state2 = agenda_phase.cast_vote(
                state2, pax_registry, pid, "p1", [_planet_of(state2, pid)]
            )
        state2 = agenda_phase.confirm_outcome(state2, pax_registry, "p1")
    # p2 cast the most votes (2) for p1 among the others and takes the token instead
    assert state2.speaker_id == "p2"


# --- Prophecy of Ixth ruling points ---------------------------------------------------------


@pax_ruling("C_agendas/prophecy-of-ixth/1")
def test_prophecy_non_production_unit_effect_does_not_return_the_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """Units produced without a unit using PRODUCTION do not make the owner return the card."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment
    from src.core.hooks.card_helpers import place_from_reinforcements

    state = _minister_state(pax_registry, "prophecy")
    system = state.systems["101"]
    system.space_units = {"p1": {"carrier": 1}}
    with BoundRegistry(pax_registry):
        place_from_reinforcements(state, system, "space", "p1", "fighter", 1)
        assert state.decks.agenda_laws.get("prophecy") == "p1"  # not a PRODUCTION use: stays
        # using PRODUCTION with fewer than 2 fighters does return it (to the common area)
        triggers.fire(
            state, GameEvent.PRODUCTION_USED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "units": {"fighter": 1}},
        )
        assert state.decks.agenda_laws.get("prophecy") == "for"


@pax_ruling("C_agendas/prophecy-of-ixth/2")
def test_prophecy_common_area_and_taking_it_with_four_fighters(
    pax_registry: StaticDataRegistry,
) -> None:
    """In the common play area (a law with no owner) 4+ produced fighters take the card."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = _minister_state(pax_registry, "prophecy")
    state.decks.agenda_laws = {"prophecy": "for"}  # common play area: in play, ownerless
    with BoundRegistry(pax_registry):
        triggers.fire(
            state, GameEvent.PRODUCTION_USED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "units": {"fighter": 3}},
        )
        assert not [o for o in state.pending_offers if o.player_id == "p2"]  # 3 is not enough
        triggers.fire(
            state, GameEvent.PRODUCTION_USED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "units": {"fighter": 4}},
        )
        offers = [o for o in state.pending_offers if o.player_id == "p2"]
        assert offers, "producing 4+ fighters offers taking the card from the common area"
        state = triggers.accept_offer(state, "p2", offers[0].id, {})
    assert state.decks.agenda_laws.get("prophecy") == "p2"


@pax_ruling("C_agendas/prophecy-of-ixth/3")
def test_prophecy_hit_redirection_only_while_owners_fighters_are_in_the_combat(
    pax_registry: StaticDataRegistry,
) -> None:
    """Fighter hits must go to non-fighters only while the owner's fighters are in that system."""
    state = _minister_state(pax_registry, "prophecy")
    state.systems["101"].space_units = {"p1": {"fighter": 2}, "p2": {"fighter": 1}}
    with BoundRegistry(pax_registry):
        point = rules_hooks.POINT_COMBAT_HITS_TO_NON_FIGHTERS
        assert rules_hooks.forbidden(point, state, "p1", {"position": "101"}) == {"fighter"}
        # a non-owner's fighters are not redirected
        assert rules_hooks.forbidden(point, state, "p2", {"position": "101"}) == set()
        # no owner fighters in the combat system: no redirection there...
        assert rules_hooks.forbidden(point, state, "p1", {"position": "102"}) == set()
        # ...and once they leave, the redirection stops
        state.systems["101"].space_units = {"p2": {"fighter": 1}}
        assert rules_hooks.forbidden(point, state, "p1", {"position": "101"}) == set()


# --- Research Grant Reallocation /3 (user ruling 2026-12-12) --------------------------------


@pax_ruling("C_agendas/research-grant-reallocation/3")
def test_research_grant_elected_player_may_research_nothing(
    pax_registry: StaticDataRegistry,
) -> None:
    """The elected player may decline: they forfeit only their own free research."""
    from src.core import triggers

    state = _agenda_state(
        pax_registry, card="grant_reallocation", owners=_by_planet(_three_planets(pax_registry))
    )
    state.players["p1"].trade_goods = 3
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        for pid, outcome, planets in _elect_p1_votes(state):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        exhausted_before = list(state.players["p1"].exhausted_planets)  # after the vote
        offers = [o for o in state.pending_offers if o.player_id == "p1"]
        assert len(offers) == 1 and "Research Grant" in offers[0].label
        state = triggers.accept_offer(state, "p1", offers[0].id, {"research": {"tech": None}})
    assert state.players["p1"].technologies == []  # researched nothing
    assert state.players["p1"].trade_goods == 3  # nothing was paid
    assert state.players["p1"].exhausted_planets == exhausted_before  # nothing was exhausted
    assert not state.pending_offers  # no technology: nobody is offered the copy either
