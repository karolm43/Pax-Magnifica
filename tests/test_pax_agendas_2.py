"""PAX (Absol) agenda batch 2 (T-0124): ministers, Crisis Pact, Arbiter, Political Secret.

One ``PaxCardCase`` per card (R67 §67.8 point 6): the same setup and act run once in an official
game and once in a PAX game; each case asserts the official result, the Absol result and that
the two differ. The extra clauses (the M7 political-secret vote, the paid Arbiter swap, the
Crisis primary, the ministers' triggers) are proven by direct tests below through the same
``core`` functions the server calls.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from src.core import (
    active_effects,
    agenda_phase,
    command_tokens,
    promissory_play,
    rules_hooks,
    strategic_action,
    technology,
    triggers,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, Phase, PlayerState
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxRun, run_pax_case
from tests.test_pax_agendas_0 import (
    BoundRegistry,
    _agenda_state,
    _all_for_p1_votes,
    _answer_all_single,
    _by_planet,
    _planet_of,
    _three_planets,
)

STRATEGY_NAMES = {
    "Imperial": 8,
    "Trade": 5,
    "Leadership": 1,
    "Construction": 4,
    "Diplomacy": 2,
    "Politics": 3,
    "Technology": 7,
    "Warfare": 6,
}
SECONDARY_LABEL = "strategy:secondary:p1:exec"


# --- Scenario helpers -------------------------------------------------------------------------


def _law_state(state: GameState, card: str, owner: str = "p1") -> GameState:
    """The owner-law in play (official and PAX) for the free-secondary cases."""
    state.decks.agenda_laws = {card: owner}
    state.phase = Phase.ACTION
    state.active_player_id = owner
    state.players[owner].strategic_cc = 1
    state.players[owner].cc_reinf = 5
    return state


def _act_secondary(
    initiative: int,
    payload: dict[str, Any] | None = None,
    player: str = "p1",
) -> Callable[[Any], GameState]:
    """Act: open the strategy card's secondary for ``player``, follow it, answer card offers."""

    def act(game: Any) -> GameState:
        registry = game.registry
        state = game.state.clone()
        strategic_action.begin_strategize_secondary(state, player, initiative)
        state = strategic_action.resolve_secondary(
            state, registry, player, execute=True, payload=payload or {}
        )
        return _answer_all_single(state, registry)

    return act


def _case(
    component_key: str,
    *,
    setup: Callable[[GameState, StaticDataRegistry], GameState],
    act: Callable[[Any], GameState],
    expect_official: Callable[[PaxRun], None],
    expect_pax: Callable[[PaxRun], None],
    outcome: Callable[[PaxRun], Any],
    partial: bool = False,
    visible: bool = True,
    label: str | None = "agenda:confirm",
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


def _tactical(state: GameState, pid: str) -> int:
    return command_tokens.pool_count(state, pid, "tactical")


def _strategic(state: GameState, pid: str) -> int:
    return command_tokens.pool_count(state, pid, "strategic")


def _agenda_planet(registry: StaticDataRegistry, influence: int) -> str:
    from src.core.planet_stats import influence_of

    empty = GameState()
    for pid in sorted(registry.planets):
        if influence_of(empty, registry, pid) == influence:
            return pid
    raise AssertionError(f"no planet with influence {influence}")


def _free_tech(registry: StaticDataRegistry, state: GameState) -> str:
    """A technology with no prerequisites (researchable without a starting technology)."""
    for tech in technology.tech_pool(state, registry, "p1").values():
        if tech.faction or technology.UNIT_UPGRADE in tech.types:
            continue
        if not technology.prerequisites(tech):
            return str(tech.id)
    raise AssertionError("no zero-prerequisite technology")


# =========================================================================================
# Minister of Antiquities - PARTIAL (the relic-instead-of-scoring clause)
# =========================================================================================


def _setup_antiquities(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry, card="minister_antiquities", owners=_by_planet(_three_planets(registry))
    )
    return out


def _antiquities_act(game: Any) -> GameState:
    state = agenda_phase.reveal_agenda(game.state, game.registry, "p2")
    return _conclude(state, _all_for_p1_votes(state))


def test_minister_antiquities_relic_instead_of_the_law(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def relics(run: PaxRun) -> int:
        return len(run.after.players["p1"].relics)

    def expect_official(run: PaxRun) -> None:
        assert relics(run) == 1  # the official directive draws 1 relic
        assert "minister_antiquities" not in run.after.decks.agenda_laws

    def expect_pax(run: PaxRun) -> None:
        assert relics(run) == 0  # the Absol text grants the law, not a relic
        assert run.after.decks.agenda_laws.get("minister_antiquities") == "p1"

    _run(
        _case(
            "agendas:minister_antiquities",
            setup=_setup_antiquities,
            act=_antiquities_act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=relics,
            partial=True,
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Free secondary of each minister (the M4 permit) + the minister-specific clauses
# =========================================================================================


def _setup_free_law(card: str) -> Callable[[GameState, StaticDataRegistry], GameState]:
    def setup(state: GameState, registry: StaticDataRegistry) -> GameState:
        out = _agenda_state(
            registry, card=card, owners=_by_planet(_three_planets(registry))
        )
        return _law_state(out, card)

    return setup


def test_minister_commerce_free_trade_secondary(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_official(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 0  # the official minister does not follow for free

    def expect_pax(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 1  # the Absol text follows Trade without a token

    _run(
        _case(
            "agendas:minister_commerce",
            setup=_setup_free_law("minister_commerce"),
            act=_act_secondary(5),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _strategic(run.after, "p1"),
            label=SECONDARY_LABEL,
        ),
        registry,
        pax_registry,
    )


def test_minister_policy_free_politics_secondary(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_official(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 0

    def expect_pax(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 1

    _run(
        _case(
            "agendas:minister_policy",
            setup=_setup_free_law("minister_policy"),
            act=_act_secondary(3),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _strategic(run.after, "p1"),
            partial=True,  # the status-phase deal is declared
            label=SECONDARY_LABEL,
        ),
        registry,
        pax_registry,
    )


def test_minister_sciences_free_technology_secondary(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def act(game: Any) -> GameState:
        tech = _free_tech(game.registry, game.state)
        return _act_secondary(7, {"tech": tech})(game)

    def expect_official(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 0
        assert run.after.players["p1"].technologies  # the official no-resources clause still works

    def expect_pax(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 1
        assert run.after.players["p1"].technologies  # the research happened for free

    _run(
        _case(
            "agendas:minister_sciences",
            setup=_setup_free_law("minister_sciences"),
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: (_strategic(run.after, "p1"), run.after.players["p1"].technologies),
            label=SECONDARY_LABEL,
        ),
        registry,
        pax_registry,
    )


def test_minister_industry_free_construction_secondary(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def act(game: Any) -> GameState:
        planet = _agenda_planet(game.registry, 3)
        return _act_secondary(
            4, {"planet": planet, "structure": "spacedock"}
        )(game)

    def expect_official(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 0

    def expect_pax(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 1

    _run(
        _case(
            "agendas:minister_industry",
            setup=_setup_free_law("minister_industry"),
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _strategic(run.after, "p1"),
            label=SECONDARY_LABEL,
        ),
        registry,
        pax_registry,
    )


def test_minister_exploration_extra_leadership_token(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def act(game: Any) -> GameState:
        planet = _agenda_planet(game.registry, 3)
        return _act_secondary(
            1, {"planets": [planet], "tactical": 1, "fleet": 0, "strategic": 0}
        )(game)

    def expect_official(run: PaxRun) -> None:
        assert _tactical(run.after, "p1") == 4  # 3 + 1 bought with influence

    def expect_pax(run: PaxRun) -> None:
        assert _tactical(run.after, "p1") == 5  # + 1 additional token from the law

    _run(
        _case(
            "agendas:minister_exploration",
            setup=_setup_free_law("minister_exploration"),
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _tactical(run.after, "p1"),
            label=SECONDARY_LABEL,
        ),
        registry,
        pax_registry,
    )


def _setup_peace(state: GameState, registry: StaticDataRegistry) -> GameState:
    owners = _by_planet(_three_planets(registry))
    out = _agenda_state(registry, card="minister_peace", owners=owners)
    out.phase = Phase.ACTION
    out.active_player_id = "p2"
    out.decks.agenda_laws = {"minister_peace": "p1"}
    out.players["p1"].strategic_cc = 1
    out.players["p1"].private.promissory_notes = ["p3_ps"]  # owned by p3 (not a play-area note)
    planet = _planet_of(out, "p3")
    out.systems["101"].planet_units = {planet: {"p3": {"infantry": 1}}}
    return out


def test_minister_peace_token_and_note_instead_of_discard(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def act(game: Any) -> GameState:
        state = game.state.clone()
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"position": "101", "player": "p2"},
        )
        return _answer_all_single(state, game.registry)

    def law(run: PaxRun) -> bool:
        return "minister_peace" in run.after.decks.agenda_laws

    def expect_official(run: PaxRun) -> None:
        assert law(run) is False  # the official card is discarded on use

    def expect_pax(run: PaxRun) -> None:
        assert law(run) is True  # the Absol law stays; the token + note were paid
        assert _strategic(run.after, "p1") == 0
        assert "p3_ps" in run.after.players["p2"].private.promissory_notes

    _run(
        _case(
            "agendas:minister_peace",
            setup=_setup_peace,
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=law,
            visible=False,
            label=None,
        ),
        registry,
        pax_registry,
    )


def _setup_war(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry, card="minister_war", owners=_by_planet(_three_planets(registry))
    )
    out.phase = Phase.ACTION
    out.active_player_id = "p1"
    out.decks.agenda_laws = {"minister_war": "p1"}
    out.players["p1"].strategic_cc = 1
    out.systems["101"].command_tokens = ["p1"]
    return out


def test_minister_war_component_action(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def act(game: Any) -> GameState:
        state = game.state.clone()
        triggers.fire(
            state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"}
        )
        return _answer_all_single(state, game.registry)

    def board_token(run: PaxRun) -> bool:
        return "p1" in run.after.systems["101"].command_tokens

    def expect_official(run: PaxRun) -> None:
        assert board_token(run) is True  # the official ACTION is offered after an action

    def expect_pax(run: PaxRun) -> None:
        assert board_token(run) is False  # the Absol ACTION lifted it
        assert _strategic(run.after, "p1") == 0

    _run(
        _case(
            "agendas:minister_war",
            setup=_setup_war,
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=board_token,
            visible=False,
            label=None,
        ),
        registry,
        pax_registry,
    )



# =========================================================================================
# Galician Crisis Pact - free secondary + the top voter's paid primary
# =========================================================================================


def _conclude(
    state: GameState,
    votes: list[tuple[str, str, list[str]]],
    speaker: str = "p2",
) -> GameState:
    """Cast ``votes`` on the already revealed agenda and confirm the outcome."""
    registry = rules_hooks.bound_registry()
    assert registry is not None
    for pid, outcome, planets in votes:
        state = agenda_phase.cast_vote(state, registry, pid, outcome, planets)
    return agenda_phase.confirm_outcome(state, registry, speaker)


def _crisis_game(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry, card="crisis", owners=_by_planet(_three_planets(registry))
    )
    return out


def _crisis_votes(state: GameState) -> list[tuple[str, str, list[str]]]:
    return [
        ("p3", "3", [_planet_of(state, "p3")]),
        ("p1", "1", [_planet_of(state, "p1")]),
        ("p2", "2", [_planet_of(state, "p2")]),
    ]


def _resolve_crisis_secondaries(state: GameState, registry: StaticDataRegistry) -> GameState:
    while state.pending_window is not None:
        responder = state.pending_window.current_responder
        if responder is None:
            break
        state = strategic_action.resolve_secondary(
            state, registry, responder, execute=False
        )
    return _answer_all_single(state, registry)


def test_crisis_pact_top_voter_buys_the_primary(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        out = _crisis_game(state, reg)
        out.players["p1"].strategic_cc = 1
        return out

    def act(game: Any) -> GameState:
        state = agenda_phase.reveal_agenda(game.state, game.registry, "p2")
        state = _conclude(state, _crisis_votes(state))
        return _resolve_crisis_secondaries(state, game.registry)

    def primary(run: PaxRun) -> int:
        pending = run.after.pending_strategy
        return pending.initiative if pending is not None else 0

    def expect_official(run: PaxRun) -> None:
        assert primary(run) == 0  # no primary for the top voter in the official text

    def expect_pax(run: PaxRun) -> None:
        assert primary(run) == 1  # Leadership's primary
        assert _strategic(run.after, "p1") == 0

    _run(
        _case(
            "agendas:crisis",
            setup=setup,
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=primary,
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Imperial Arbiter - notes in vote order + the paid end-of-strategy swap
# =========================================================================================


def _setup_arbiter(state: GameState, registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(
        registry, card="arbiter", owners=_by_planet(_three_planets(registry))
    )
    out.phase = Phase.STRATEGY
    out.decks.agenda_laws = {"arbiter": "p1"}
    for pid, cards in (("p1", [2, 4]), ("p2", [1, 5]), ("p3", [3, 6])):
        out.players[pid].strategy_cards = list(cards)
    out.players["p1"].strategic_cc = 1
    out.players["p1"].trade_goods = 1
    return out


def _fire_strategy_chosen(state: GameState) -> GameState:
    out = state.clone()
    triggers.fire(
        out, GameEvent.STRATEGY_CARD_CHOSEN, Moment.AFTER, subject="p3",
        ctx={"player": "p3", "initiative": 8},
    )
    return out


def test_arbiter_paid_swap_and_notes(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        return _setup_arbiter(state, reg)

    def act(game: Any) -> GameState:
        state = _fire_strategy_chosen(game.state)
        if game.is_pax:
            offer = state.pending_offers[0]
            planet = next(
                planet
                for planet, owner in state.systems["101"].planet_owners.items()
                if owner == "p1"
            )
            state = triggers.accept_offer(
                state,
                offer.player_id,
                offer.id,
                {
                    "mine": "2",
                    "influence": 1,
                    "swap": "1|p2",
                    "planets": [planet],
                    "trade_goods": 0,
                },
            )
        return _answer_all_single(state, game.registry)

    def law(run: PaxRun) -> bool:
        return "arbiter" in run.after.decks.agenda_laws

    def expect_official(run: PaxRun) -> None:
        assert law(run) is False  # the official card is discarded on use
        assert run.after.players["p1"].strategy_cards == [1, 4]

    def expect_pax(run: PaxRun) -> None:
        assert law(run) is True  # the Absol law stays in play
        assert run.after.players["p1"].strategy_cards == [1, 4]  # 2 swapped for p2's 1
        assert _strategic(run.after, "p1") == 0  # the strategy token + 1 influence were paid

    _run(
        _case(
            "agendas:arbiter",
            setup=setup,
            act=act,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=law,
            label="strategy:pick:p3:8",
        ),
        registry,
        pax_registry,
    )


def test_arbiter_gives_notes_in_vote_order(pax_registry: StaticDataRegistry) -> None:
    out = _agenda_state(
        pax_registry, card="arbiter", owners=_by_planet(_three_planets(pax_registry))
    )
    out.players["p1"].private.promissory_notes = ["p2_ps", "p3_ps"]
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        state = _conclude(state, _all_for_p1_votes(state))
        state = _answer_all_single(state, pax_registry)
    got = set(state.players["p2"].private.promissory_notes) | set(
        state.players["p3"].private.promissory_notes
    )
    assert got == {"p2_ps", "p3_ps"}
    assert state.players["p1"].private.promissory_notes == []


# =========================================================================================
# Absol's Political Secret - the M7 vote with the giver's planets
# =========================================================================================


def _setup_political_secret(state: GameState, registry: StaticDataRegistry) -> GameState:
    giver_planet = _agenda_planet(registry, 3)
    out = _agenda_state(
        registry, card="minister_antiquities", owners={giver_planet: "p2"}
    )
    out.players["p1"].private.promissory_notes = ["p2_ps"]  # p2 owns this colour
    return out


def _act_political_secret(game: Any) -> GameState:
    registry = game.registry
    state = agenda_phase.reveal_agenda(game.state, registry, "p2")
    state = agenda_phase.abstain(state, registry, "p3")  # p1 votes next
    rows = {row["note_id"]: row for row in promissory_play.playability(state, registry, "p1")}
    if rows.get("p2_ps") is not None and rows["p2_ps"]["playable"]:
        state, _implemented = promissory_play.play(state, registry, "p1", "p2_ps")
        state = state
    planets = [
        row["planet"]
        for row in agenda_phase.voting_planets(state, registry, "p1")
        if not row["exhausted"]
    ]
    if planets:
        return agenda_phase.cast_vote(state, registry, "p1", "p2", planets)
    return agenda_phase.abstain(state, registry, "p1")


def test_political_secret_votes_with_the_givers_planets(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def votes(run: PaxRun) -> int:
        agenda = run.after.agenda
        if agenda is None or "p1" not in agenda.votes:
            return 0
        return agenda.votes["p1"].votes

    def expect_official(run: PaxRun) -> None:
        assert votes(run) == 0  # the official note reacts at the reveal, not at the vote
        assert "p1" in run.after.agenda.abstained  # type: ignore[union-attr]

    def expect_pax(run: PaxRun) -> None:
        assert votes(run) == 3  # p2's 3-influence planet cast as p1's votes
        giver = _planet_of(run.after, "p2")
        assert giver in run.after.players["p2"].exhausted_planets
        assert giver not in run.after.players["p1"].exhausted_planets
        assert "p2_ps" in run.after.players["p2"].private.promissory_notes

    _run(
        _case(
            "promissory_notes:<color>_ps",
            setup=_setup_political_secret,
            act=_act_political_secret,
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=votes,
            label="agenda:vote:p1",
        ),
        registry,
        pax_registry,
    )


# =========================================================================================
# Free secondary of all eight ministers (one permit per strategy card)
# =========================================================================================


def test_every_minister_free_secondary_is_owner_and_card_scoped(
    pax_registry: StaticDataRegistry,
) -> None:
    pairs = list(STRATEGY_NAMES.items())
    for name, initiative in pairs:
        card = next(
            card
            for card, strategy in (
                ("minister_antiquities", "Imperial"),
                ("minister_commerce", "Trade"),
                ("minister_exploration", "Leadership"),
                ("minister_industry", "Construction"),
                ("minister_peace", "Diplomacy"),
                ("minister_policy", "Politics"),
                ("minister_sciences", "Technology"),
                ("minister_war", "Warfare"),
            )
            if strategy == name
        )
        state = GameState(
            phase=Phase.ACTION,
            players={
                "p1": PlayerState(player_id="p1", color="red"),
                "p2": PlayerState(player_id="p2", color="blue"),
            },
        )
        state.decks.agenda_laws = {card: "p1"}
        with BoundRegistry(pax_registry):
            assert strategic_action.secondary_without_token(state, "p1", initiative), card
            assert not strategic_action.secondary_without_token(state, "p2", initiative), card
            other = 1 if initiative != 1 else 2
            assert not strategic_action.secondary_without_token(state, "p1", other), card


def test_free_secondary_needs_the_owner_law(pax_registry: StaticDataRegistry) -> None:
    state = GameState(players={"p1": PlayerState(player_id="p1", color="red")})
    with BoundRegistry(pax_registry):
        assert not strategic_action.secondary_without_token(state, "p1", 8)


# =========================================================================================
# M7 - the vote itself (cap, marker, exhaustion side)
# =========================================================================================


def _ps_vote_state(pax_registry: StaticDataRegistry) -> GameState:
    giver_planet = _agenda_planet(pax_registry, 3)
    out = _agenda_state(
        pax_registry, card="minister_antiquities", owners={giver_planet: "p2"}
    )
    active_effects.add_effect(
        out,
        agenda_phase.PAX_POLITICAL_SECRET,
        Duration.AGENDA,
        owner="p1",
        data={"giver": "p2"},
    )
    # Put the state one step before p1's vote (p3 first, p1 second).
    out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
    out = agenda_phase.abstain(out, pax_registry, "p3")
    return out


def test_political_secret_planet_cap(pax_registry: StaticDataRegistry) -> None:
    from src.core.planet_stats import influence_of

    out = _ps_vote_state(pax_registry)
    giver = _planet_of(out, "p2")
    extra = [
        planet
        for planet in sorted(pax_registry.planets)
        if planet != giver
        and planet not in out.systems["101"].planet_owners
        and influence_of(GameState(), pax_registry, planet) > 0
    ][:3]
    out.systems["101"].planet_owners.update({planet: "p2" for planet in extra})
    with BoundRegistry(pax_registry), pytest.raises(ValueError, match="at most 3"):
        agenda_phase.cast_vote(out, pax_registry, "p1", "p2", [giver, *extra])


def test_political_secret_marker_is_spent_by_the_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    out = _ps_vote_state(pax_registry)
    giver = _planet_of(out, "p2")
    with BoundRegistry(pax_registry):
        voted = agenda_phase.cast_vote(out, pax_registry, "p1", "p2", [giver])
        assert agenda_phase.pax_political_secret_giver(voted, "p1") is None
        assert agenda_phase.pax_political_secret_giver(voted, "p2") is None
        assert voted.players["p2"].exhausted_planets == [giver]


def test_political_secret_planet_needs_the_marker(pax_registry: StaticDataRegistry) -> None:
    giver_planet = _agenda_planet(pax_registry, 3)
    out = _agenda_state(
        pax_registry, card="minister_antiquities", owners={giver_planet: "p2"}
    )
    out = agenda_phase.reveal_agenda(out, pax_registry, "p2")
    out = agenda_phase.abstain(out, pax_registry, "p3")
    with BoundRegistry(pax_registry):
        with pytest.raises(ValueError, match="cannot give votes"):
            agenda_phase.cast_vote(out, pax_registry, "p1", "p2", [giver_planet])
        active_effects.add_effect(
            out,
            agenda_phase.PAX_POLITICAL_SECRET,
            Duration.AGENDA,
            owner="p1",
            data={"giver": "p2"},
        )
        voted = agenda_phase.cast_vote(out, pax_registry, "p1", "p2", [giver_planet])
        assert voted.agenda is not None
        assert voted.agenda.votes["p1"].votes > 0
