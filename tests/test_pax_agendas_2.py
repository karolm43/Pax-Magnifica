"""PAX (Absol) agenda batch 2 (T-0124): ministers, Crisis Pact, Arbiter, Political Secret.

One ``PaxCardCase`` per card (R67 §67.8 point 6): the same setup and act run once in an official
game and once in a PAX game; each case asserts the official result, the Absol result and that
the two differ. The extra clauses (the M7 political-secret vote, the paid Arbiter swap, the
Crisis primary, the ministers' triggers) are proven by direct tests below through the same
``core`` functions the server calls.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest

from src.core import (
    action_cards,
    active_effects,
    activity,
    agenda_phase,
    agenda_tally,
    board_graph,
    command_tokens,
    economy,
    exploration,
    hand_limit,
    law_tokens,
    movement,
    neighbors,
    production,
    promissory_play,
    retreat,
    rules_hooks,
    space_cannon,
    status_phase,
    strategic_action,
    tactical,
    technology,
    triggers,
)
from src.core.components import ComponentCategory
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    AgendaStep,
    GameState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.planet_stats import influence_of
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
from tests.test_pax_ruling_coverage import pax_ruling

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
            label=SECONDARY_LABEL,
        ),
        registry,
        pax_registry,
    )


def _policy_deal_state(
    pax_registry: StaticDataRegistry, deck: list[str], discard: list[str]
) -> GameState:
    """Three players, p1 owns Minister of Policy, status step 3 is about to deal."""
    out = _agenda_state(pax_registry, card="minister_policy", owners={})
    out.phase = Phase.STATUS
    out.rng_seed = 1234
    out.decks.agenda_laws = {"minister_policy": "p1"}
    out.decks.action_card_deck = list(deck)
    out.decks.action_card_discard = list(discard)
    out.status = StatusPhaseState(step=StatusStep.SCORE_OBJECTIVES)
    return out


def _fire_policy_deal(state: GameState) -> GameState:
    """Offer the deal exactly as ``status_phase._after_scoring`` does (mutates ``state``)."""
    triggers.fire(
        state,
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        ctx={"ability": status_phase.ACTION_CARD_DEAL, "step": "DRAW_ACTION_CARDS"},
    )
    return state


def _policy_offer(state: GameState) -> Any:
    return next(
        offer
        for offer in state.pending_offers
        if offer.label == "Minister of Policy: deal the action cards"
    )


@pax_ruling("C_agendas/minister-of-policy/2")
def test_minister_policy_reshuffles_discard_into_a_short_deck(
    pax_registry: StaticDataRegistry,
) -> None:
    """User ruling 2026-12-12: a deck that cannot deal players + 1 shuffles the discard in first."""
    cards = sorted(pax_registry.catalog.all(ComponentCategory.ACTION_CARD))[:6]
    # 3 players need 4; the deck holds 1, the discard pile the rest.
    state = _policy_deal_state(pax_registry, deck=cards[:1], discard=cards[1:5])
    before = state.clone()
    with BoundRegistry(pax_registry):
        _fire_policy_deal(state)
        # The reshuffle happened before the pool was shown, and the feed reports it in this diff.
        facts = activity.public_card_facts(before, state)
        assert [(f.type, f.value) for f in facts if f.type == "deck_reshuffled"] == [
            ("deck_reshuffled", "action card")
        ]
        assert state.decks.action_card_discard == []
        assert set(state.decks.action_card_deck) == set(cards[:5])
        offer = _policy_offer(state)
        # No fallback form: the only input is the deal of the reshuffled pool.
        view_inputs = _policy_deal_view_inputs(state, pax_registry, offer)
        assert set(view_inputs) == {"deal"}
        assert "take" not in view_inputs
        assert {o["value"] for o in view_inputs["deal"]["sources"]} <= set(cards[:5])
        pool = list(state.decks.action_card_deck[:4])
        done = triggers.accept_offer(
            state,
            "p1",
            offer.id,
            {"deal": [f"{pool[0]}>p2", f"{pool[1]}>p3"]},
        )
    assert done.players["p2"].private.action_cards == [pool[0]]
    assert done.players["p3"].private.action_cards == [pool[1]]
    assert set(done.players["p1"].private.action_cards) == set(pool[2:])
    assert len(done.players["p1"].private.action_cards) == 2
    assert done.decks.action_card_deck == state.decks.action_card_deck[4:]
    assert done.decks.action_card_discard == []
    assert done.status is not None and done.status.step is StatusStep.REDISTRIBUTE


def _policy_deal_view_inputs(
    state: GameState, registry: StaticDataRegistry, offer: Any
) -> dict[str, Any]:
    from src.core import offers as offers_mod

    view = offers_mod.offer_view(state, registry, offer)
    return {item["key"]: item for item in view["inputs"]}


@pax_ruling("C_agendas/minister-of-policy/2")
def test_minister_policy_deals_what_exists_when_deck_and_discard_are_too_short(
    pax_registry: StaticDataRegistry,
) -> None:
    """Still short after the reshuffle: deal every remaining card and note it (user ruling)."""
    cards = sorted(pax_registry.catalog.all(ComponentCategory.ACTION_CARD))[:6]
    # 3 players need 4 cards; deck + discard together hold only 3.
    state = _policy_deal_state(pax_registry, deck=cards[:1], discard=cards[1:3])
    with BoundRegistry(pax_registry):
        _fire_policy_deal(state)
        assert state.decks.action_card_discard == []
        assert set(state.decks.action_card_deck) == set(cards[:3])
        offer = _policy_offer(state)
        view_inputs = _policy_deal_view_inputs(state, pax_registry, offer)
        assert set(view_inputs) == {"deal"}
        assert view_inputs["deal"]["min"] == view_inputs["deal"]["max"] == 2
        pool = list(state.decks.action_card_deck)
        done = triggers.accept_offer(
            state,
            "p1",
            offer.id,
            {"deal": [f"{pool[0]}>p2", f"{pool[1]}>p3"]},
        )
    # Every existing card was dealt: one to each other player, the owner keeps the rest.
    assert done.players["p2"].private.action_cards == [pool[0]]
    assert done.players["p3"].private.action_cards == [pool[1]]
    assert done.players["p1"].private.action_cards == pool[2:]
    assert done.decks.action_card_deck == [] and done.decks.action_card_discard == []
    assert done.status is not None and done.status.step is StatusStep.REDISTRIBUTE
    assert any(
        "too short" in str(entry.get("detail") or "")
        for entry in done.ability_notes
        if entry.get("component") == "agendas:minister_policy"
    ), done.ability_notes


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


def test_minister_industry_production_bonus_on_a_real_producer(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The law's +4 reaches the real PRODUCTION producer (not only the hook return value)."""

    def state_for(reg: StaticDataRegistry) -> GameState:
        out = _agenda_state(reg, card="minister_industry", owners={})
        planet = next(
            planet
            for planet in sorted(reg.planets)
            if influence_of(GameState(), reg, planet) > 0
        )
        out.phase = Phase.ACTION
        out.decks.agenda_laws = {"minister_industry": "p1"}
        out.systems["101"] = SystemState(
            position="101",
            system_id="1",
            planet_owners={planet: "p1"},
            planet_units={planet: {"p1": {"spacedock": 1}}},
        )
        return out

    with BoundRegistry(registry):
        official = production.producers(state_for(registry), registry, "p1", "101")
    with BoundRegistry(pax_registry):
        pax = production.producers(state_for(pax_registry), pax_registry, "p1", "101")
    assert len(official) == 1 and len(pax) == 1
    assert pax[0].per_unit == official[0].per_unit + 4


def test_minister_commerce_trade_goods_per_neighbour(
    pax_registry: StaticDataRegistry,
) -> None:
    """The official replenish clause is re-registered for PAX and counts neighbours."""
    out = _agenda_state(pax_registry, card="minister_commerce", owners={})
    out.phase = Phase.ACTION
    out.decks.agenda_laws = {"minister_commerce": "p1"}
    out.players["p1"].commodities = 0
    out.players["p1"].commodity_value = 4
    out.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"cruiser": 1}}
    )
    out.systems["101"] = SystemState(
        position="101", system_id="20", space_units={"p2": {"cruiser": 1}}
    )
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("101", "20")
    grid.build_edges()
    previous = board_graph.grid_provider()  # noqa: SLF001 (the demo provider is restored below)
    board_graph.bind_grid_provider(lambda: grid)
    try:
        with BoundRegistry(pax_registry):
            economy.replenish_commodities(out, "p1")
    finally:
        board_graph.bind_grid_provider(previous)
    assert out.players["p1"].trade_goods == 1  # p2 is the only neighbour


def test_minister_exploration_post_tactical_exploration(
    pax_registry: StaticDataRegistry,
) -> None:
    """The post-tactical offer really opens an exploration window for the owner."""
    out = _agenda_state(pax_registry, card="minister_exploration", owners={})
    out.phase = Phase.ACTION
    out.decks.agenda_laws = {"minister_exploration": "p1"}
    planet = next(
        planet
        for planet in sorted(pax_registry.planets)
        if exploration.planet_traits(pax_registry, planet, out)
    )
    out.systems["101"] = SystemState(
        position="101",
        system_id="1",
        planet_owners={planet: "p1"},
        planet_units={planet: {"p1": {"infantry": 1}}},
    )
    with BoundRegistry(pax_registry):
        state = out.clone()
        triggers.fire(
            state, GameEvent.TACTICAL_ACTION, Moment.END, subject="p1",
            ctx={"position": "101", "player": "p1"},
        )
        offer = next(
            offer
            for offer in state.pending_offers
            if "Minister of Exploration" in offer.label
        )
        # T-0862: the planet option carries a planet ref, so it picks on the map.
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        inputs = hook.inputs(state, pax_registry, "p1", offer.ctx)
        planet_option = next(
            o
            for field in inputs
            for o in field.get("options", [])
            if o["value"] == f"planet:{planet}"
        )
        assert planet_option["meta"]["ref"] == {"kind": "planet", "id": planet}
        accepted = triggers.accept_offer(
            state, "p1", offer.id, {"target": f"planet:{planet}"}
        )
    # T-0906: the Minister exploration opened for p1 - still open, or self-resolved.
    assert (accepted.exploration is not None and accepted.exploration.player_id == "p1") or any(
        e["player"] == "p1" for e in accepted.exploration_outcomes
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


def _resolve_crisis_window(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Answer every responder of the free-secondary window with PAS; stop when it closes."""
    while (
        state.pending_window is not None
        and state.pending_window.window_type is WindowType.STRATEGY_SECONDARY
    ):
        responder = state.pending_window.current_responder
        if responder is None:
            break
        state = strategic_action.resolve_secondary(
            state, registry, responder, execute=False
        )
    return state


def _resolve_crisis_secondaries(state: GameState, registry: StaticDataRegistry) -> GameState:
    return _answer_all_single(_resolve_crisis_window(state, registry), registry)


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


def _setup_crisis_tie(registry: StaticDataRegistry) -> GameState:
    out = _agenda_state(registry, card="crisis", owners={})
    empty = GameState()
    three = [
        planet
        for planet in sorted(registry.planets)
        if influence_of(empty, registry, planet) == 3
    ][:2]
    one = next(
        planet
        for planet in sorted(registry.planets)
        if influence_of(empty, registry, planet) == 1
    )
    out.systems["101"].planet_owners = {
        three[0]: "p1", three[1]: "p2", one: "p3",
    }
    out.players["p1"].strategic_cc = 1
    return out


@pax_ruling("C_agendas/galactic-crisis-pact/7")
def test_crisis_top_voter_who_follows_gets_no_primary(
    pax_registry: StaticDataRegistry,
) -> None:
    """Buying the primary is an ALTERNATIVE to the free secondary, never both."""
    out = _crisis_game(GameState(rng_seed=2026), pax_registry)
    out.players["p1"].strategic_cc = 1
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        state = _conclude(state, _crisis_votes(state))
        while state.pending_window is not None:
            responder = state.pending_window.current_responder
            assert responder is not None
            if responder == "p1":
                state = strategic_action.resolve_secondary(
                    state, pax_registry, "p1", execute=True, payload={}
                )
            else:
                state = strategic_action.resolve_secondary(
                    state, pax_registry, responder, execute=False
                )
        assert not [
            offer
            for offer in state.pending_offers
            if "Galactic Crisis Pact" in offer.label
        ]
        assert state.pending_strategy is None
        # The marker lived only for its own window - it must not leak into a later agenda.
        assert not [
            effect
            for effect in state.active_effects
            if effect.key == "agendas:crisis:pax_pact"
        ]


def test_crisis_tie_goes_to_the_speaker(pax_registry: StaticDataRegistry) -> None:
    """A tied "most votes" for the elected card is the speaker's call (R67 67.7)."""
    out = _setup_crisis_tie(pax_registry)
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, outcome, planets in (
            ("p3", "2", [_planet_of(state, "p3")]),
            ("p1", "1", [_planet_of(state, "p1")]),
            ("p2", "1", [_planet_of(state, "p2")]),
        ):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert any("most votes" in offer.label for offer in state.pending_offers)
        state = _answer_all_single(state, pax_registry)  # speaker picks p1
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _resolve_crisis_window(state, pax_registry)
        primary = [
            offer
            for offer in state.pending_offers
            if "resolve the primary" in offer.label
        ]
        assert len(primary) == 1 and primary[0].player_id == "p1"
        state = _answer_all_single(state, pax_registry)
        assert state.pending_strategy is not None
        assert state.pending_strategy.owner_id == "p1"


def _crisis_warfare_grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("101", "20")
    grid.build_edges()
    return grid


def test_crisis_pact_warfare_primary_runs_with_its_owner_active(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0718 (RULES.md 51.9, 30.11): Galactic Crisis Pact elects Warfare - the top voter is
    the active player for the primary and its tactical action, moves, ends the action and
    redistributes; another player cannot play Flank Speed; the speaker is active again and the
    agenda continues. The saved active player survives a save/load mid-action."""
    out = _agenda_state(
        pax_registry, card="crisis", owners=_by_planet(_three_planets(pax_registry))
    )
    out.players["p1"].strategic_cc = 1  # the top voter buys the primary
    out.players["p1"].private.action_cards = ["fs4"]  # the top voter holds Flank Speed
    out.players["p2"].private.action_cards = ["fs4"]  # the speaker holds Flank Speed
    out.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"destroyer": 1}}
    )
    grid = _crisis_warfare_grid()
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        for pid, outcome, planets in (
            ("p3", "3", [_planet_of(state, "p3")]),
            ("p1", "6", [_planet_of(state, "p1")]),  # Warfare, 3 votes: p1 is the top voter
            ("p2", "8", [_planet_of(state, "p2")]),
        ):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _resolve_crisis_secondaries(state, pax_registry)
        pending = state.pending_strategy
        assert pending is not None
        assert (pending.initiative, pending.owner_id, pending.step) == (
            6, "p1", "redistribute_before",
        )
        assert state.active_player_id == "p1"  # the primary's owner, not the speaker
        assert state.strategy_restore_active == "p2"
        # Redistribute, then activate a system (the Warfare primary steps).
        state = strategic_action.submit_primary_step(state, pax_registry, "p1", {}, grid=grid)
        state = strategic_action.submit_primary_step(
            state, pax_registry, "p1", {"system": "101"}, grid=grid
        )
        assert state.pending_strategy is not None
        assert state.pending_strategy.step == "tactical_action"
        assert state.active_system == "101" and state.tactical_step is TacticalStep.MOVEMENT
        assert state.active_player_id == "p1"
        # Another player cannot play Flank Speed during the top voter's tactical action.
        rows = action_cards.playability(state, pax_registry, "p2")
        assert next(r for r in rows if r["card_id"] == "fs4")["playable"] is False
        with pytest.raises(ValueError):
            action_cards.play_action_card(state, pax_registry, "p2", "fs4", {})
        assert "fs4" in state.players["p2"].private.action_cards
        assert not any(
            effect.key == "action_cards:fs4" for effect in state.active_effects
        )
        # Positive case: the active top voter can play Flank Speed during the action.
        rows = action_cards.playability(state, pax_registry, "p1")
        assert next(r for r in rows if r["card_id"] == "fs4")["playable"] is True
        state, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "fs4", {}
        )
        assert implemented
        assert any(
            effect.key == "action_cards:fs4" and effect.owner == "p1"
            for effect in state.active_effects
        )
        # Move with the owner's ships, then round-trip the state mid-action.
        state = movement.move_fleet(
            state, grid, pax_registry, "000", {"destroyer": 1}, {}, "p1"
        )
        assert state.systems["101"].space_units["p1"]["destroyer"] == 1
        loaded = GameState.model_validate_json(state.model_dump_json())
        assert loaded.active_player_id == "p1"
        assert loaded.strategy_restore_active == "p2"
        assert loaded.pending_strategy is not None
        assert loaded.pending_strategy.step == "tactical_action"
        assert loaded.systems["101"].space_units["p1"]["destroyer"] == 1
        old_raw = json.loads(state.model_dump_json())
        old_raw.pop("strategy_restore_active")  # a save from before the field existed
        old = GameState.model_validate_json(json.dumps(old_raw))
        assert old.strategy_restore_active is None
        state = loaded
        # End the tactical action and redistribute: the speaker is active again.
        state = tactical.end_action(state, pax_registry)
        assert state.active_system is None and state.tactical_step is None
        assert state.pending_strategy is not None
        assert state.pending_strategy.step == "redistribute_after"
        assert state.active_player_id == "p1"
        state = strategic_action.submit_primary_step(state, pax_registry, "p1", {}, grid=grid)
        assert state.pending_strategy is None
        assert state.strategy_restore_active is None
        assert state.active_player_id == "p2"
        # The agenda continues as usual with the speaker active (a second agenda is revealed).
        state = agenda_phase.continue_agenda(state, pax_registry, "p2")
        assert state.phase is Phase.AGENDA
        assert state.active_player_id == "p2"
        assert state.agenda is not None
        assert state.agenda.agenda_number == 2 and state.agenda.step is AgendaStep.REVEAL


def test_crisis_pact_warfare_primary_under_executive_order_switches_active(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0718 review: a Crisis Pact primary resolved inside an Executive Order agenda runs in
    ACTION with the executive player active - keying the switch on the active player still makes
    the top voter active and restores the executive player when the primary ends."""
    out = _agenda_state(
        pax_registry, card="crisis", owners=_by_planet(_three_planets(pax_registry))
    )
    out.agenda = None
    out.phase = Phase.ACTION
    out.active_player_id = "p2"  # the Executive Order player (the speaker of this agenda)
    out.players["p1"].strategic_cc = 1
    grid = _crisis_warfare_grid()
    with BoundRegistry(pax_registry):
        state = agenda_phase.open_executive_agenda(out.clone(), pax_registry, "p2")
        assert state.agenda is not None and state.agenda.executive == "p2"
        for pid, outcome, planets in (
            ("p3", "3", [_planet_of(state, "p3")]),
            ("p1", "6", [_planet_of(state, "p1")]),
        ):
            state = agenda_phase.cast_vote(state, pax_registry, pid, outcome, planets)
        # The executive player's planets vote with their resources too (RULES.md 62.25) - abstain
        # so the top voter for Warfare is p1.
        state = agenda_phase.abstain(state, pax_registry, "p2")
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        state = _resolve_crisis_secondaries(state, pax_registry)
        pending = state.pending_strategy
        assert pending is not None
        assert (pending.initiative, pending.owner_id, pending.step) == (
            6, "p1", "redistribute_before",
        )
        assert state.active_player_id == "p1"  # the top voter, not the executive player
        assert state.strategy_restore_active == "p2"
        state = strategic_action.submit_primary_step(state, pax_registry, "p1", {}, grid=grid)
        state = strategic_action.submit_primary_step(
            state, pax_registry, "p1", {"system": "101"}, grid=grid
        )
        assert state.pending_strategy is not None
        assert state.pending_strategy.step == "tactical_action"
        assert state.active_player_id == "p1"
        state = tactical.end_action(state, pax_registry)
        assert state.pending_strategy is not None
        assert state.pending_strategy.step == "redistribute_after"
        state = strategic_action.submit_primary_step(state, pax_registry, "p1", {}, grid=grid)
        assert state.pending_strategy is None
        assert state.strategy_restore_active is None
        assert state.active_player_id == "p2"  # the executive player is active again
        state = agenda_phase.continue_agenda(state, pax_registry, "p2")
        assert state.agenda is None
        assert state.phase is Phase.ACTION
        assert state.active_player_id == "p2"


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
        queue = next(
            effect
            for effect in state.active_effects
            if effect.key == agenda_tally.GIVE_NOTES_KEY
        )
        # p2 cast 2 votes, p3 cast 1: most votes first.
        assert queue.data["queue"] == ["p2", "p3"]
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


def test_several_political_secrets_use_their_own_giver(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two notes from different givers: 3 planets of EACH giver in the same vote."""
    out = _agenda_state(pax_registry, card="minister_antiquities", owners={})
    planets = [
        planet
        for planet in sorted(pax_registry.planets)
        if influence_of(GameState(), pax_registry, planet) > 0
    ][:7]
    out.systems["101"].planet_owners = {
        **{planet: "p2" for planet in planets[:4]},
        **{planet: "p3" for planet in planets[4:7]},
    }
    out.players["p1"].private.promissory_notes = ["p2_ps", "p3_ps"]
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        state = agenda_phase.abstain(state, pax_registry, "p3")
        state, _ = promissory_play.play(state, pax_registry, "p1", "p2_ps")
        state, _ = promissory_play.play(state, pax_registry, "p1", "p3_ps")
        assert agenda_phase.pax_political_secret_givers(state, "p1") == ["p2", "p3"]
        rows = agenda_phase.voting_planets(state, pax_registry, "p1")
        p2_planets = [row["planet"] for row in rows if row.get("owner") == "p2"]
        p3_planets = [row["planet"] for row in rows if row.get("owner") == "p3"]
        assert len(p2_planets) == 4 and len(p3_planets) == 3
        voted = agenda_phase.cast_vote(
            state, pax_registry, "p1", "p2", [*p2_planets[:3], *p3_planets[:3]]
        )
        assert sorted(voted.players["p2"].exhausted_planets) == sorted(p2_planets[:3])
        assert sorted(voted.players["p3"].exhausted_planets) == sorted(p3_planets)
        with pytest.raises(ValueError, match="at most 3"):
            agenda_phase.cast_vote(state, pax_registry, "p1", "p2", p2_planets[:4])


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


# =========================================================================================
# T-0369 (W3-AG-3): Enforced Travel Ban, Executive Sanctions, Fleet Regulations
# =========================================================================================

_ALPHA_SYSTEM, _BETA_SYSTEM = "39", "40"


def _wormhole_grid(
    registry: StaticDataRegistry, pairs: list[tuple[str, str]]
) -> HexGrid:
    grid = HexGrid()
    for position, system_id in pairs:
        definition = registry.systems[system_id]
        grid.place_system(
            position, system_id, wormholes=list(definition.wormholes),
            anomalies=set(definition.anomalies),
        )
    grid.build_edges()
    return grid


def _travel_state(
    registry: StaticDataRegistry, *, laws: dict[str, str] | None = None
) -> GameState:
    """p1's cruiser in an alpha system (101); the other alpha system (104) is the target."""
    out = _agenda_state(registry, card="travel_ban", owners={})
    out.phase = Phase.ACTION
    out.agenda = None
    out.active_player_id = "p1"
    out.active_system = "104"
    out.tactical_step = TacticalStep.MOVEMENT
    out.systems = {
        "101": SystemState(
            position="101", system_id=_ALPHA_SYSTEM, space_units={"p1": {"cruiser": 1}}
        ),
        "104": SystemState(position="104", system_id=_ALPHA_SYSTEM),
    }
    out.decks.agenda_laws = dict(laws if laws is not None else {"travel_ban": "for"})
    return out


@pax_ruling("C_agendas/enforced-travel-ban/1")
def test_travel_ban_does_not_affect_the_creuss_player(
    pax_registry: StaticDataRegistry,
) -> None:
    """The PAX ban stops a normal player at the wormhole; the Creuss player sails through."""
    grid = _wormhole_grid(pax_registry, [("101", _ALPHA_SYSTEM), ("104", _ALPHA_SYSTEM)])
    state = _travel_state(pax_registry)
    with BoundRegistry(pax_registry):
        assert movement.route_error(state, grid, ["101", "104"], "p1", "cruiser") is not None
        state.players["p1"].faction = "ghost"
        assert movement.route_error(state, grid, ["101", "104"], "p1", "cruiser") is None
        assert not rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, "p1", {"position": "101"}
        )


@pax_ruling("C_agendas/enforced-travel-ban/2")
def test_travel_ban_blocks_only_normal_wormhole_adjacency(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only the map wormhole link dies: Lost Star Chart adjacency still carries the ship, but
    the PAX Wormhole Reconstruction swap gains nothing under the ban (user ruling 2026-12-08)."""
    import src.core.hooks.reactions_tactical  # noqa: F401 - registers the Lost Star Chart effect

    grid = _wormhole_grid(pax_registry, [("101", _ALPHA_SYSTEM), ("104", _BETA_SYSTEM)])
    state = _travel_state(pax_registry)
    state.systems["104"].system_id = _BETA_SYSTEM
    with BoundRegistry(pax_registry):
        # Alpha-beta: only a Created-adjacency effect (Lost Star Chart) joins the pair.
        assert movement.route_error(state, grid, ["101", "104"], "p1", "cruiser") is not None
        active_effects.add_effect(state, "action_cards:lost_star", Duration.TURN, owner="p1")
        assert rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_ALPHA_BETA_ADJACENT, state, "p1"
        )
        assert movement.route_error(state, grid, ["101", "104"], "p1", "cruiser") is None
        # The PAX Reconstruction swap treats alpha as beta "during movement", so the ban
        # (which kills both types in movement) keeps blocking even with Reconstruction in play.
        state.active_effects = []
        state.decks.agenda_laws = {"travel_ban": "for", "wormhole_recon": "for"}
        assert not rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_ALPHA_BETA_ADJACENT, state, "p1"
        )
        assert movement.route_error(state, grid, ["101", "104"], "p1", "cruiser") is not None


@pax_ruling("C_agendas/enforced-travel-ban/3")
def test_travel_ban_blocks_a_retreat_through_wormholes(
    pax_registry: StaticDataRegistry,
) -> None:
    """Movement outside the movement step (a combat retreat) cannot use the wormhole either."""
    grid = _wormhole_grid(pax_registry, [("101", _ALPHA_SYSTEM), ("104", _ALPHA_SYSTEM)])
    state = _travel_state(pax_registry)
    with BoundRegistry(pax_registry):
        assert "101" not in retreat.retreat_destinations(state, grid, "104", "p1")
        assert movement.wormhole_link_blocked(grid, state, "p1", "104", "101")
        state.decks.agenda_laws = {}
        assert not movement.wormhole_link_blocked(grid, state, "p1", "104", "101")
        assert "101" in retreat.retreat_destinations(state, grid, "104", "p1")


@pax_ruling("C_agendas/enforced-travel-ban/4")
def test_travel_ban_keeps_space_cannon_and_neighbours_through_wormholes(
    pax_registry: StaticDataRegistry,
) -> None:
    """Deep Space Cannon shoots through the wormhole; wormhole neighbours stay neighbours."""
    grid = _wormhole_grid(pax_registry, [("101", "26"), ("104", _ALPHA_SYSTEM)])
    state = _travel_state(pax_registry)
    planet = next(iter(pax_registry.systems["26"].planets))
    state.systems["101"] = SystemState(
        position="101", system_id="26", planet_owners={planet: "p2"},
        planet_units={planet: {"p2": {"pds": 1}}},
    )
    state.systems["104"].space_units = {"p1": {"cruiser": 1}}
    pds2 = next(
        u.required_tech_id for u in pax_registry.units.values()
        if u.base_type == "pds" and u.deep_space_cannon and u.required_tech_id and not u.faction
    )
    assert pds2 is not None
    state.players["p2"].technologies = [pds2]
    with BoundRegistry(pax_registry):
        shooters = space_cannon.offense_shooters(state, grid, pax_registry, "p2")
        assert [s.position for s in shooters if s.remote] == ["101"]
        # Neighbours: p2's cruiser in 104 is a wormhole hop from p1's 101.
        pair = _travel_state(pax_registry)
        pair.systems["104"].space_units = {"p2": {"cruiser": 1}}
        pair_grid = _wormhole_grid(
            pax_registry, [("101", _ALPHA_SYSTEM), ("104", _ALPHA_SYSTEM)]
        )
        assert neighbors.neighbors_of("p1", pair, pair_grid) == {"p2"}


def _sanctions_state(
    registry: StaticDataRegistry, *, holder: str | None = "p1"
) -> GameState:
    out = _agenda_state(registry, card="sanctions", owners={})
    out.decks.agenda_laws = {"sanctions": "for"}
    if holder is not None:
        law_tokens.place(out, "sanctions", holder, 1)
    return out


@pax_ruling("C_agendas/executive-sanctions/1")
def test_executive_sanctions_do_not_affect_the_yssaril_player(
    pax_registry: StaticDataRegistry,
) -> None:
    """Crafty stays unlimited under the PAX law; the holder keeps 5, everyone else 3."""
    state = _sanctions_state(pax_registry)
    state.players["p2"].faction = "yssaril"
    with BoundRegistry(pax_registry):
        assert hand_limit.action_card_limit(state, "p1") == 5
        assert hand_limit.action_card_limit(state, "p2") is None  # Yssaril: unaffected
        assert hand_limit.action_card_limit(state, "p3") == 3


@pax_ruling("C_agendas/executive-sanctions/2")
def test_executive_sanctions_neural_motivator_stacks_on_the_new_baseline(
    pax_registry: StaticDataRegistry,
) -> None:
    """Neural Motivator (+2) counts from the law's baseline: 7 for the holder, 5 for another."""
    state = _sanctions_state(pax_registry)
    state.players["p1"].technologies = ["nm"]  # Neural Motivator, token holder
    state.players["p2"].technologies = ["nm"]
    with BoundRegistry(pax_registry):
        assert hand_limit.action_card_limit(state, "p1") == 7
        assert hand_limit.action_card_limit(state, "p2") == 5
        assert hand_limit.action_card_limit(state, "p3") == 3


@pax_ruling("C_agendas/fleet-regulations/1")
def test_fleet_regulations_trim_tokens_back_to_reinforcements_and_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    """On resolution the excess fleet tokens return to reinforcements (never another pool) and
    the ships above the new fleet-pool limit open the removal window."""
    from src.core import fleet_pool, limits

    out = _agenda_state(
        pax_registry, card="regulations", owners=_by_planet(_three_planets(pax_registry))
    )
    out.players["p1"].fleet_cc = 6
    out.players["p1"].cc_reinf = 1
    out.systems["101"].space_units = {"p1": {"dreadnought": 6}}  # fits 6, not the trimmed 5
    tactical_before = out.players["p1"].tactical_cc
    strategic_before = out.players["p1"].strategic_cc
    votes = [
        ("p3", "for", [_planet_of(out, "p3")]),
        ("p1", "for", [_planet_of(out, "p1")]),
        ("p2", "for", [_planet_of(out, "p2")]),
    ]
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        state = _conclude(state, votes)
        # p1 cast the most "For" votes, so p1 is the holder (cap 5); one token returns.
        assert command_tokens.fleet_pool_count(state, "p1") == 5
        assert command_tokens.reinforcements(state, "p1") == 2
        assert state.players["p1"].tactical_cc == tactical_before
        assert state.players["p1"].strategic_cc == strategic_before
        assert fleet_pool.players_with_excess(state, "101") == ["p1"]
        out2 = limits.enforce_limits(state, pax_registry)
        assert out2.pending_window is not None
        assert out2.pending_window.window_type is WindowType.FLEET_POOL
        # Answering the window with the excess ship actually removes it (back to the
        # 5 the trimmed fleet pool can hold), and the window closes.
        done = fleet_pool.resolve_fleet_pool(out2, pax_registry, "p1", {"dreadnought": 1})
    assert done.systems["101"].space_units["p1"] == {"dreadnought": 5}
    assert done.pending_window is None


@pax_ruling("C_agendas/fleet-regulations/2")
def test_fleet_regulations_do_not_stop_letnev_armada(
    pax_registry: StaticDataRegistry,
) -> None:
    """A non-holder Letnev at the cap of 4 still holds 6 non-fighter ships through Armada."""
    from src.core import fleet_pool

    state = _agenda_state(pax_registry, card="regulations", owners={})
    state.decks.agenda_laws = {"regulations": "for"}
    law_tokens.place(state, "regulations", "p2", 1)  # p1 is not the holder: cap 4
    state.players["p1"].faction = "letnev"
    state.players["p1"].fleet_cc = 4
    state.systems["101"].space_units = {"p1": {"dreadnought": 6}}
    with BoundRegistry(pax_registry):
        assert command_tokens.fleet_token_cap(state, "p1") == 4
        report = fleet_pool.fleet_report(state, "101", "p1", pax_registry)
        assert report.pool == 6  # 4 fleet tokens + Armada's 2
        assert fleet_pool.players_with_excess(state, "101") == []


@pax_ruling("C_agendas/fleet-regulations/3")
def test_fleet_regulations_mahact_edict_at_the_limit_returns_a_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """Edict adds the fifth token over the cap, then one token returns to reinforcements."""
    state = _agenda_state(pax_registry, card="regulations", owners={})
    state.decks.agenda_laws = {"regulations": "for"}
    state.players["p1"].faction = "mahact"
    state.players["p1"].fleet_cc = 4
    state.players["p2"].cc_reinf = 8
    with BoundRegistry(pax_registry):
        assert command_tokens.fleet_token_cap(state, "p1") == 4
        triggers.fire(
            state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
            ctx={
                "player": "p1", "winner": "p1", "attacker": "p1", "defender": "p2",
                "position": "101",
            },
        )
        assert state.players["p1"].foreign_fleet_tokens == ["p2"]  # added despite the cap
        assert command_tokens.fleet_pool_count(state, "p1") == 5
        assert command_tokens.reinforcements(state, "p2") == 7
        offer = next(o for o in state.pending_offers if "Fleet Regulations" in o.label)
        done = triggers.accept_offer(state, "p1", offer.id, {"token": "p2"})
    assert done.players["p1"].foreign_fleet_tokens == []
    assert command_tokens.fleet_pool_count(done, "p1") == 4
    assert command_tokens.reinforcements(done, "p2") == 8  # the returned token went back


# =========================================================================================
# T-0369: Galactic Crisis Pact secondaries (costs, skips, eligibility)
# =========================================================================================


def _crisis_window_state(
    registry: StaticDataRegistry, elect: str
) -> GameState:
    """Crisis Pact with ``elect`` elected; p1 abstained (its planet stays ready), the
    secondary window is waiting for p1 (speaker order p2, p3 already passed)."""
    out = _agenda_state(
        registry, card="crisis", owners=_by_planet(_three_planets(registry))
    )
    out.players["p1"].strategic_cc = 1
    out.players["p1"].cc_reinf = 5
    out.players["p1"].trade_goods = 10
    out.players["p1"].commodities = 4
    with BoundRegistry(registry):
        state = agenda_phase.reveal_agenda(out, registry, "p2")
        state = agenda_phase.cast_vote(state, registry, "p3", elect, [_planet_of(state, "p3")])
        state = agenda_phase.abstain(state, registry, "p1")
        state = agenda_phase.cast_vote(state, registry, "p2", elect, [_planet_of(state, "p2")])
        state = agenda_phase.confirm_outcome(state, registry, "p2")
        assert state.phase is Phase.AGENDA
        assert state.pending_window is not None
        assert state.pending_window.window_type is WindowType.STRATEGY_SECONDARY
        for pid in ("p2", "p3"):
            if state.pending_window.current_responder == pid:
                state = strategic_action.resolve_secondary(state, registry, pid, execute=False)
    return state


def _ready_at_agenda_end(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Close out the agenda like the official rulings test: planets ready, technologies do not."""
    state.pending_window = None
    state.pending_offers = []
    assert state.agenda is not None
    state.agenda.agenda_number = 2
    state.agenda.step = AgendaStep.RESOLVED
    return agenda_phase.continue_agenda(state, registry, "p2")


@pax_ruling("C_agendas/galactic-crisis-pact/1", "C_agendas/galactic-crisis-pact/2")
def test_crisis_leadership_secondary_immediately_in_the_agenda_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    """Leadership elected: the free secondary resolves now (agenda phase, speaker order),
    spending influence for the extra token, which comes from reinforcements."""
    state = _crisis_window_state(pax_registry, "1")
    with BoundRegistry(pax_registry):
        assert state.pending_window is not None
        assert state.pending_window.queue == ["p2", "p3", "p1"]
        planet = _planet_of(state, "p1")
        done = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True,
            payload={"planets": [planet], "tactical": 1, "fleet": 0, "strategic": 0},
        )
    assert done.phase is Phase.AGENDA  # resolved during the agenda phase, not later
    assert _tactical(done, "p1") == 4  # 3 + 1 bought with influence
    assert _strategic(done, "p1") == 1  # no command token paid for the free secondary
    assert command_tokens.reinforcements(done, "p1") == 4  # the token came from reinforcements
    assert done.players["p1"].exhausted_planets == [planet]  # the influence was paid


@pax_ruling("C_agendas/galactic-crisis-pact/3")
def test_crisis_secondaries_still_pay_their_costs_and_planets_ready(
    pax_registry: StaticDataRegistry,
) -> None:
    """Leadership/Technology costs are still paid on the free secondary (only the token is
    waived), Warfare's production is not free, and planets used ready at the agenda's end."""
    # Leadership: influence paid through the exhausted planet, readied at the phase's end.
    state = _crisis_window_state(pax_registry, "1")
    planet = _planet_of(state, "p1")
    with BoundRegistry(pax_registry):
        done = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True,
            payload={"planets": [planet], "tactical": 1, "fleet": 0, "strategic": 0},
        )
        assert done.players["p1"].exhausted_planets == [planet]
        ready = _ready_at_agenda_end(done, pax_registry)
    assert ready.players["p1"].exhausted_planets == []
    # Technology: 4 resources still spent (paid in trade goods here).
    state = _crisis_window_state(pax_registry, "7")
    with BoundRegistry(pax_registry):
        tech = _free_tech(pax_registry, state)
        done = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True,
            payload={"tech": tech, "trade_goods": 4},
        )
    assert tech in done.players["p1"].technologies
    assert done.players["p1"].trade_goods == 6  # 10 - 4 resources of research cost
    # Warfare: the secondary opens a production grant that is not free.
    state = _crisis_window_state(pax_registry, "6")
    state.players["p1"].home_position = "101"
    state.systems["101"].planet_units = {planet: {"p1": {"spacedock": 1}}}
    with BoundRegistry(pax_registry):
        done = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True, payload={}
        )
    assert done.production_grant is not None
    assert done.production_grant.free is False


@pax_ruling("C_agendas/galactic-crisis-pact/4")
def test_crisis_technology_specialty_skip_and_planet_readies(
    pax_registry: StaticDataRegistry,
) -> None:
    """Elected Technology: a specialty planet may be exhausted to ignore a prerequisite,
    and that planet readies at the end of the agenda phase."""
    state = _crisis_window_state(pax_registry, "7")
    spec_planet, colors = next(
        (p, d.tech_specialties) for p, d in sorted(pax_registry.planets.items())
        if d.tech_specialties
    )
    state.systems["101"].planet_owners = {
        **state.systems["101"].planet_owners, spec_planet: "p1"
    }
    color = colors[0].upper()
    pool = technology.tech_pool(state, pax_registry, "p1")
    tech = next(
        t for t in sorted(pool.values(), key=lambda t: t.id)
        if technology.prerequisites(t) == {color: 1} and not t.faction
    )
    with BoundRegistry(pax_registry):
        done = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True,
            payload={"tech": tech.id, "trade_goods": 4, "skips": [spec_planet]},
        )
        assert tech.id in done.players["p1"].technologies
        assert spec_planet in done.players["p1"].exhausted_planets
        ready = _ready_at_agenda_end(done, pax_registry)
    assert spec_planet not in ready.players["p1"].exhausted_planets


@pax_ruling("C_agendas/galactic-crisis-pact/5")
def test_crisis_aida_skip_on_a_unit_upgrade_does_not_ready(
    pax_registry: StaticDataRegistry,
) -> None:
    """AIDA may be exhausted to ignore a unit upgrade's prerequisite; the technology
    itself does not ready at the agenda's end (unlike the planet)."""
    state = _crisis_window_state(pax_registry, "7")
    pool = technology.tech_pool(state, pax_registry, "p1")
    upgrade = donor = None
    for cand in sorted(pool.values(), key=lambda t: t.id):
        prereq = technology.prerequisites(cand)
        if (
            technology.UNIT_UPGRADE in cand.types and not cand.faction
            and len(prereq) == 1 and list(prereq.values()) == [2]
        ):
            color = next(iter(prereq))
            donor = next(
                (
                    t for t in sorted(pool.values(), key=lambda t: t.id)
                    if not technology.prerequisites(t) and color in t.types and not t.faction
                ),
                None,
            )
            if donor is not None:
                upgrade = cand
                break
    assert upgrade is not None and donor is not None
    state.players["p1"].technologies = [technology.AIDA, donor.id]
    with BoundRegistry(pax_registry):
        done = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True,
            payload={
                "tech": upgrade.id, "trade_goods": 4,
                "skips": [technology.AIDA_SKIP],
            },
        )
        assert upgrade.id in done.players["p1"].technologies
        assert technology.AIDA in done.players["p1"].exhausted_technologies
        ready = _ready_at_agenda_end(done, pax_registry)
    assert technology.AIDA in ready.players["p1"].exhausted_technologies


@pax_ruling("C_agendas/galactic-crisis-pact/6")
def test_crisis_card_held_by_political_stability_is_electable(
    pax_registry: StaticDataRegistry,
) -> None:
    """A strategy card held only because of Political Stability may be elected: with
    Leadership in p1's hand the vote for "1" still elects it, and the holder is offered
    (and resolves) the Leadership secondary in the crisis window."""
    out = _agenda_state(
        pax_registry, card="crisis", owners=_by_planet(_three_planets(pax_registry))
    )
    out.players["p1"].strategy_cards = [1]  # Leadership, held via Political Stability
    out.players["p1"].cc_reinf = 5
    with BoundRegistry(pax_registry):
        state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
        # The PS hold is intact at reveal - this is what makes "1" electable here (the
        # anti-vacuity check removes this setup line and the test must fail).
        assert state.players["p1"].strategy_cards == [1]
        assert state.agenda is not None and "1" in state.agenda.outcomes
        state = agenda_phase.cast_vote(state, pax_registry, "p3", "1", [_planet_of(state, "p3")])
        state = agenda_phase.abstain(state, pax_registry, "p1")
        state = agenda_phase.cast_vote(state, pax_registry, "p2", "1", [_planet_of(state, "p2")])
        state = agenda_phase.confirm_outcome(state, pax_registry, "p2")
        assert state.pending_window is not None
        assert state.pending_window.window_type is WindowType.STRATEGY_SECONDARY
        assert state.pending_window.context["initiative"] == 1
        assert "p1" in state.pending_window.queue  # the holder is offered the secondary
        for pid in ("p2", "p3"):
            if state.pending_window.current_responder == pid:
                state = strategic_action.resolve_secondary(state, pax_registry, pid, execute=False)
        planet = _planet_of(state, "p1")
        done = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True,
            payload={"planets": [planet], "tactical": 1, "fleet": 0, "strategic": 0},
        )
    assert _tactical(done, "p1") == 4  # the elected Leadership secondary resolved for p1
    assert done.players["p1"].strategy_cards == [1]


# =========================================================================================
# T-0369: Homeland Defense Act (extra PDS on a placement of 2+), Imperial Arbiter, Incentive
# =========================================================================================


@pax_ruling("C_agendas/homeland-defense-act/2")
def test_homeland_defense_extra_pds_on_a_placement_of_two(
    pax_registry: StaticDataRegistry,
) -> None:
    """The extra PDS is offered on a placement of more than one PDS too, once, for that planet
    (the PAX card does not lift the two-PDS limit, so the offer is what the ruling promises)."""
    from src.core import unit_ops

    state = _agenda_state(
        pax_registry, card="defense_act", owners=_by_planet(_three_planets(pax_registry))
    )
    planet = _planet_of(state, "p1")
    state.decks.agenda_laws = {"defense_act": "for"}
    with BoundRegistry(pax_registry):
        unit_ops.place_units(state, state.systems["101"], planet, "p1", "pds", 2)
        offers = [o for o in state.pending_offers if o.player_id == "p1"]
    assert len(offers) == 1, "one placement of 2 PDS draws one additional-PDS offer"
    assert offers[0].ctx.get("zone") == planet  # on the same planet that was placed on


@pax_ruling("C_agendas/imperial-arbiter/1")
def test_arbiter_owner_chooses_which_of_their_cards_swaps(
    pax_registry: StaticDataRegistry,
) -> None:
    """In a three-player game the swap form offers both of the owner's cards to swap out."""
    from src.core import offers as offers_mod

    state = _setup_arbiter(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        fired = _fire_strategy_chosen(state)
        offer = fired.pending_offers[0]
        view = offers_mod.offer_view(fired, pax_registry, offer)
    inputs = {item["key"]: item for item in view["inputs"]}
    assert {o["value"] for o in inputs["mine"]["options"]} == {"2", "4"}
    assert {o["value"] for o in inputs["swap"]["options"]} == {"1|p2", "3|p3"}


@pax_ruling("C_agendas/imperial-arbiter/2")
def test_arbiter_law_stays_and_works_once_per_strategy_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    """After a paid swap the PAX law remains in play, but it offers no second swap this phase."""
    state = _setup_arbiter(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        fired = _fire_strategy_chosen(state)
        offer = fired.pending_offers[0]
        planet = _planet_of(fired, "p1")
        done = triggers.accept_offer(
            fired, offer.player_id, offer.id,
            {"mine": "2", "influence": 1, "swap": "1|p2", "planets": [planet], "trade_goods": 0},
        )
        assert done.decks.agenda_laws.get("arbiter") == "p1"  # the law stays in play
        assert done.players["p1"].strategy_cards == [1, 4]
        done = _answer_all_single(done, pax_registry)
        done.players["p1"].strategic_cc = 1
        done.players["p1"].trade_goods = 5
        again = _fire_strategy_chosen(done)
    assert not [o for o in again.pending_offers if "Arbiter" in o.label]
    assert again.decks.agenda_laws.get("arbiter") == "p1"


@pax_ruling("C_agendas/imperial-arbiter/3")
def test_arbiter_overpaying_with_a_rich_planet_and_the_spend_cap(
    pax_registry: StaticDataRegistry,
) -> None:
    """Paying the declared influence with a higher-influence planet is legal; the amount
    actually spent (the declared 1) still caps the target card's initiative."""
    state = _setup_arbiter(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        fired = _fire_strategy_chosen(state)
        offer = fired.pending_offers[0]
        planet = _planet_of(fired, "p1")  # influence 3, declared spend 1
        done = triggers.accept_offer(
            fired, offer.player_id, offer.id,
            {"mine": "2", "influence": 1, "swap": "1|p2", "planets": [planet], "trade_goods": 0},
        )
        assert done.players["p1"].strategy_cards == [1, 4]  # initiative 1 within the cap of 1
        assert planet in done.players["p1"].exhausted_planets
        with pytest.raises(ValueError, match="no higher than the influence spent"):
            triggers.accept_offer(
                fired, offer.player_id, offer.id,
                {
                    "mine": "2", "influence": 1, "swap": "3|p3",
                    "planets": [planet], "trade_goods": 0,
                },
            )


@pax_ruling("C_agendas/imperial-arbiter/3")
def test_arbiter_swap_accepts_initiative_below_the_influence_spent(
    pax_registry: StaticDataRegistry,
) -> None:
    """The card text allows initiative "equal to or less than" the influence spent:
    spending 3 influence takes p2's initiative-1 card (the map summary's old
    "equal to the influence spent" wording would refuse this)."""
    state = _setup_arbiter(GameState(), pax_registry)
    with BoundRegistry(pax_registry):
        fired = _fire_strategy_chosen(state)
        offer = fired.pending_offers[0]
        planet = _planet_of(fired, "p1")  # influence 3
        done = triggers.accept_offer(
            fired, offer.player_id, offer.id,
            {"mine": "2", "influence": 3, "swap": "1|p2", "planets": [planet], "trade_goods": 0},
        )
    assert done.players["p1"].strategy_cards == [1, 4]  # initiative 1 < 3 spent: accepted
    assert done.players["p2"].strategy_cards == [2, 5]
    assert planet in done.players["p1"].exhausted_planets
    assert done.players["p1"].strategic_cc == 0  # the strategy token was spent too


def _incentive_flow_state(
    registry: StaticDataRegistry, *, trade_goods: int, antiquities: bool = False
) -> GameState:
    """Incentive Program revealed (stage I = Amass Wealth), p1 the top "For" voter."""
    out = _agenda_state(
        registry, card="incentive", owners=_by_planet(_three_planets(registry))
    )
    out.decks.action_card_deck = ["bribery", "hack", "salvage", "veto", "overrule"]
    out.objectives.stage1_deck = ["amass_wealth"]
    out.players["p1"].trade_goods = trade_goods
    if antiquities:
        out.decks.agenda_laws = {"minister_antiquities": "p1"}
        out.decks.relic_deck = ["absol_dynamiscore"]
        out.decks.relic_deck_seeded = True
    with BoundRegistry(registry):
        state = agenda_phase.reveal_agenda(out, registry, "p2")
        state = agenda_phase.cast_vote(state, registry, "p3", "for", [_planet_of(state, "p3")])
        state = agenda_phase.cast_vote(state, registry, "p1", "for", [_planet_of(state, "p1")])
        state = agenda_phase.abstain(state, registry, "p2")
        return agenda_phase.confirm_outcome(state, registry, "p2")


@pax_ruling("C_agendas/incentive-program/2")
def test_incentive_program_scoring_pays_normally_in_the_agenda_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    """Scoring through Incentive uses normal requirements and payment (Amass Wealth: 5
    resources, 5 influence, 5 trade goods); the agenda phase does not block the score."""
    state = _incentive_flow_state(pax_registry, trade_goods=20)
    with BoundRegistry(pax_registry):
        offer = state.pending_offers[0]
        done = triggers.accept_offer(state, offer.player_id, offer.id, {"take": "score"})
    assert done.players["p1"].victory_points == 1
    assert "amass_wealth" in done.objectives.scored
    # All money components come out of the purse (p1's only planet was exhausted voting):
    # 5 resources + 5 influence + 5 trade goods = 15 trade goods paid.
    assert done.players["p1"].trade_goods == 5
    assert done.players["p1"].private.action_cards == []


# =========================================================================================
# T-0369: Ixthian Artifact research/destruction, Judicial Abolishment
# =========================================================================================


@pax_ruling("C_agendas/ixthian-artifact/1")
def test_ixthian_research_prerequisites_first_technology_counts(
    pax_registry: StaticDataRegistry,
) -> None:
    """Agenda research still needs prerequisites, but the first researched technology may
    satisfy the second one's prerequisite (either order in the answer)."""
    from src.core.hooks import agendas_directives

    state = _agenda_state(pax_registry, card="artifact", owners={})
    first_id = _free_tech(pax_registry, state)
    pool = technology.tech_pool(state, pax_registry, "p1")
    first = pool[first_id]
    color = next(iter(first.types))
    second = next(
        t for t in sorted(pool.values(), key=lambda t: t.id)
        if technology.prerequisites(t) == {color: 1} and not t.faction
    )
    with BoundRegistry(pax_registry):
        with pytest.raises(ValueError, match="prerequisites"):
            agendas_directives.research_chosen(state, "p1", [second.id])
        agendas_directives.research_chosen(state, "p1", [second.id, first_id])
    assert {first_id, second.id} <= set(state.players["p1"].technologies)


@pax_ruling("C_agendas/ixthian-artifact/2")
def test_ixthian_research_specialty_skip_planet_readies(
    pax_registry: StaticDataRegistry,
) -> None:
    """A specialty planet may be exhausted to ignore a prerequisite in agenda research;
    the planet readies at the end of the agenda phase."""
    from src.core.hooks import agendas_directives

    state = _agenda_state(pax_registry, card="artifact", owners={})
    spec_planet, colors = next(
        (p, d.tech_specialties) for p, d in sorted(pax_registry.planets.items())
        if d.tech_specialties
    )
    state.systems["102"] = SystemState(
        position="102", system_id="2", planet_owners={spec_planet: "p1"}
    )
    color = colors[0].upper()
    pool = technology.tech_pool(state, pax_registry, "p1")
    tech = next(
        t for t in sorted(pool.values(), key=lambda t: t.id)
        if technology.prerequisites(t) == {color: 1} and not t.faction
    )
    with BoundRegistry(pax_registry):
        agendas_directives.research_chosen(state, "p1", [tech.id], [spec_planet])
        assert tech.id in state.players["p1"].technologies
        assert spec_planet in state.players["p1"].exhausted_planets
        ready = _ready_at_agenda_end(state, pax_registry)
    assert spec_planet not in ready.players["p1"].exhausted_planets


@pax_ruling("C_agendas/ixthian-artifact/3")
def test_ixthian_research_aida_skip_does_not_ready(
    pax_registry: StaticDataRegistry,
) -> None:
    """AIDA may be exhausted to ignore a unit upgrade's prerequisite in agenda research;
    the technology does not ready at the agenda's end (a planet readied at the same time does)."""
    from src.core.hooks import agendas_directives

    state = _agenda_state(pax_registry, card="artifact", owners={})
    pool = technology.tech_pool(state, pax_registry, "p1")
    upgrade = donor = None
    for cand in sorted(pool.values(), key=lambda t: t.id):
        prereq = technology.prerequisites(cand)
        if (
            technology.UNIT_UPGRADE in cand.types and not cand.faction
            and len(prereq) == 1 and list(prereq.values()) == [2]
        ):
            color = next(iter(prereq))
            donor = next(
                (
                    t for t in sorted(pool.values(), key=lambda t: t.id)
                    if not technology.prerequisites(t) and color in t.types and not t.faction
                ),
                None,
            )
            if donor is not None:
                upgrade = cand
                break
    assert upgrade is not None and donor is not None
    state.players["p1"].technologies = [technology.AIDA, donor.id]
    with BoundRegistry(pax_registry):
        agendas_directives.research_chosen(state, "p1", [upgrade.id], [technology.AIDA_SKIP])
        assert upgrade.id in state.players["p1"].technologies
        assert technology.AIDA in state.players["p1"].exhausted_technologies
        ready = _ready_at_agenda_end(state, pax_registry)
    assert technology.AIDA in ready.players["p1"].exhausted_technologies


def _artifact_disaster_state(pax_registry: StaticDataRegistry) -> tuple[GameState, Any]:
    """A PAX agenda state on the demo map: Mecatol Rex at "000", seed 2026 = the disaster roll."""
    from src.api.demo_map import build_demo_grid

    grid = build_demo_grid(pax_registry)
    state = _agenda_state(
        pax_registry, card="artifact", owners=_by_planet(_three_planets(pax_registry))
    )
    state.systems["000"] = SystemState(
        position="000", system_id=grid.system_id_at("000")
    )
    state.rng_seed = 2026
    return state, grid


def _run_artifact_for(state: GameState, registry: StaticDataRegistry) -> GameState:
    votes = [
        ("p3", "for", [_planet_of(state, "p3")]),
        ("p1", "for", [_planet_of(state, "p1")]),
        ("p2", "for", [_planet_of(state, "p2")]),
    ]
    return _conclude(agenda_phase.reveal_agenda(state, registry, "p2"), votes)


@pax_ruling("C_agendas/ixthian-artifact/4", "C_agendas/ixthian-artifact/5")
def test_ixthian_disaster_neighbour_losses_all_at_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """Three or fewer units next to Mecatol are all destroyed (no pick), more than three
    destroy exactly 3 by choice - and every loss is scheduled simultaneously at the roll."""
    from tests.pax_kit import bound_map_grid

    state, grid = _artifact_disaster_state(pax_registry)
    state.systems["000"].space_units = {"p3": {"cruiser": 1}}
    state.systems["101"].space_units = {"p1": {"cruiser": 2}}  # <= 3: everything goes
    state.systems["102"] = SystemState(
        position="102", system_id=grid.system_id_at("102"),
        space_units={"p2": {"cruiser": 5}},  # > 3: pick 3 to destroy
    )
    with BoundRegistry(pax_registry), bound_map_grid(grid):
        out = _run_artifact_for(state, pax_registry)
    # Simultaneous: within the single outcome resolution Mecatol itself is cleared, the
    # <=3 neighbour loses everything and the >3 neighbour loses exactly 3 - no answers
    # from the test are needed for any of it to have happened.
    assert out.systems["000"].space_units.get("p3") in (None, {})
    assert out.systems["101"].space_units.get("p1") in (None, {})
    assert out.systems["102"].space_units["p2"] == {"cruiser": 2}


@pax_ruling("C_agendas/ixthian-artifact/6")
def test_ixthian_quantum_adds_no_mecatol_neighbours_hil_colish_ones_do(
    pax_registry: StaticDataRegistry,
) -> None:
    """Quantum Entanglement adds no systems next to Mecatol Rex, but the Hil Colish flagship
    in the Mecatol system makes the Creuss home system and the Creuss Gate adjacent to it:
    their neighbours' cruisers die in the disaster, the alpha system's cruiser survives."""
    from src.core import state_grid
    from tests.pax_kit import bound_map_grid

    state = _agenda_state(
        pax_registry, card="artifact", owners=_by_planet(_three_planets(pax_registry))
    )
    state.rng_seed = 2026  # the disaster roll on the Absol card
    state.players["p1"].faction = "ghost"
    state.systems["000"] = SystemState(  # Mecatol Rex, Hil Colish in orbit (a delta carrier)
        position="000", system_id="112", space_units={"p1": {"ghost_flagship": 1}}
    )
    state.systems["105"] = SystemState(  # Creuss Gate (delta)
        position="105", system_id="17", space_units={"p2": {"cruiser": 1}}
    )
    state.systems["106"] = SystemState(  # Creuss home system (delta)
        position="106", system_id="51", space_units={"p3": {"cruiser": 1}}
    )
    state.systems["107"] = SystemState(  # an alpha system - Quantum Entanglement's territory
        position="107", system_id="39", space_units={"p1": {"cruiser": 1}}
    )
    grid = state_grid.grid_from_state(state, pax_registry)
    with BoundRegistry(pax_registry), bound_map_grid(grid):
        out = _run_artifact_for(state, pax_registry)
        out = _answer_all_single(out, pax_registry)
    assert out.systems["105"].space_units.get("p2") in (None, {})  # adjacent via the delta
    assert out.systems["106"].space_units.get("p3") in (None, {})  # adjacent via the delta
    assert out.systems["107"].space_units["p1"] == {"cruiser": 1}  # Quantum adds nothing


def _judicial_state(
    registry: StaticDataRegistry, *, can_pay: bool, law_in_play: bool
) -> GameState:
    """Speaker p2 with a 3-influence planet; optionally 3 trade goods and a law in play."""
    from tests.test_pax_agendas_1 import _free_planet

    used: set[str] = set()
    rich = _free_planet(registry, 3, used)
    filler = _free_planet(registry, 1, used)
    out = _agenda_state(registry, card="abolishment", owners={rich: "p2", filler: "p1"})
    out.decks.agenda_laws = (
        {"abolishment": "for", "regulations": "for"} if law_in_play else {}
    )
    out.players["p2"].trade_goods = 3 if can_pay else 0
    return out


@pax_ruling("C_agendas/judicial-abolishment/1")
def test_judicial_abolishment_offer_only_when_speaker_can_pay_and_a_law_is_in_play(
    pax_registry: StaticDataRegistry,
) -> None:
    """The For offer is the speaker's at the agenda phase's start, shown only with 6 influence
    payable and a law in play."""
    with BoundRegistry(pax_registry):
        for can_pay, law_in_play, expected in (
            (True, True, True),
            (False, True, False),
            (True, False, False),
        ):
            state = _judicial_state(
                pax_registry, can_pay=can_pay, law_in_play=law_in_play
            )
            triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "agenda"})
            offers = [o for o in state.pending_offers if o.player_id == "p2"]
            assert bool(offers) is expected, (can_pay, law_in_play)


@pax_ruling("C_agendas/judicial-abolishment/3")
def test_judicial_abolishment_non_laws_return_to_the_bottom_and_give_up_notes(
    pax_registry: StaticDataRegistry,
) -> None:
    """Non-law cards passed over return to the bottom of the deck shuffled among themselves;
    with no law in the deck the search stops with a public note."""

    def run_against(deck: list[str]) -> GameState:
        out = _agenda_state(
            pax_registry, card="abolishment", owners=_by_planet(_three_planets(pax_registry))
        )
        out.decks.agenda_laws = {"checks": "for"}
        out.decks.agenda_deck = list(deck)
        votes = [
            ("p3", "against", [_planet_of(out, "p3")]),
            ("p1", "against", [_planet_of(out, "p1")]),
            ("p2", "against", [_planet_of(out, "p2")]),
        ]
        with BoundRegistry(pax_registry):
            state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
            state = _conclude(state, votes)
            return _answer_all_single(state, pax_registry)

    # Bottom of the deck: constitution, mutiny (non-laws), then the regulations law.
    found = run_against(["abolishment", "regulations", "mutiny", "constitution"])
    assert found.decks.agenda_laws.get("regulations") is not None
    assert set(found.decks.agenda_deck[-2:]) == {"mutiny", "constitution"}

    gave_up = run_against(["abolishment", "mutiny", "constitution"])
    assert "regulations" not in gave_up.decks.agenda_laws
    assert set(gave_up.decks.agenda_deck) == {"mutiny", "constitution"}
    assert any(
        note.get("component") == "agendas:abolishment"
        for note in gave_up.ability_notes
    ), gave_up.ability_notes


# =========================================================================================
# T-0369: Minister of Antiquities / Commerce, Minister of Policy deal extras
# =========================================================================================


@pax_ruling("C_agendas/minister-of-antiquities/1")
def test_minister_antiquities_relic_without_meeting_an_objective(
    pax_registry: StaticDataRegistry,
) -> None:
    """The owner draws a relic instead of a public score with no objective left to score,
    or with a revealed objective whose requirements they do not meet (and no home planets held)."""

    def make(revealed: list[str]) -> GameState:
        out = _agenda_state(pax_registry, card="minister_antiquities", owners={})
        out.phase = Phase.STATUS
        out.active_player_id = "p1"
        out.status = StatusPhaseState(step=StatusStep.SCORE_OBJECTIVES)
        out.decks.agenda_laws = {"minister_antiquities": "p1"}
        out.decks.relic_deck = ["absol_dynamiscore"]
        out.decks.relic_deck_seeded = True
        out.objectives.revealed = list(revealed)
        return out

    for revealed in ([], ["amass_wealth"]):
        state = make(revealed)
        with BoundRegistry(pax_registry):
            done = status_phase.relic_instead_of_score(state, pax_registry, "p1")
        assert "absol_dynamiscore" in done.players["p1"].relics
        assert done.status is not None and done.status.scored_public == ["p1"]
        assert done.players["p1"].victory_points == 0


@pax_ruling("C_agendas/minister-of-antiquities/2")
def test_minister_antiquities_incentive_relic_still_draws_the_cards(
    pax_registry: StaticDataRegistry,
) -> None:
    """Through Incentive Program, an owner who takes the relic and does not meet the revealed
    objective's requirements still draws the action cards."""
    from src.core import offers as offers_mod

    state = _incentive_flow_state(pax_registry, trade_goods=0, antiquities=True)
    with BoundRegistry(pax_registry):
        offer = state.pending_offers[0]
        view = offers_mod.offer_view(state, pax_registry, offer)
        options = {
            option["value"]
            for item in view["inputs"] for option in item.get("options", [])
        }
        assert "relic" in options
        done = triggers.accept_offer(state, offer.player_id, offer.id, {"take": "relic"})
    assert "absol_dynamiscore" in done.players["p1"].relics
    assert len(done.players["p1"].private.action_cards) == 2
    assert done.players["p1"].victory_points == 0


@pax_ruling("C_agendas/minister-of-antiquities/3")
def test_minister_antiquities_free_imperial_secondary(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The owner's free Imperial secondary is the strategy card's secondary, token-free."""

    def expect_official(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 0  # the official minister pays the token

    def expect_pax(run: PaxRun) -> None:
        assert _strategic(run.after, "p1") == 1  # the Absol law follows Imperial for free

    _run(
        _case(
            "agendas:minister_antiquities",
            setup=_setup_free_law("minister_antiquities"),
            act=_act_secondary(8),
            expect_official=expect_official,
            expect_pax=expect_pax,
            outcome=lambda run: _strategic(run.after, "p1"),
            label=SECONDARY_LABEL,
        ),
        registry,
        pax_registry,
    )


def _commerce_pax_state(
    registry: StaticDataRegistry, *, commodities: int = 0
) -> tuple[GameState, HexGrid]:
    grid = _wormhole_grid(registry, [("101", "19"), ("102", "20")])
    out = _agenda_state(registry, card="minister_commerce", owners={})
    out.phase = Phase.ACTION
    out.decks.agenda_laws = {"minister_commerce": "p1"}
    out.players["p1"].commodities = commodities
    out.players["p1"].commodity_value = 3
    out.systems = {
        "101": SystemState(position="101", system_id="19", space_units={"p1": {"cruiser": 1}}),
        "102": SystemState(
            position="102", system_id="20",
            space_units={"p2": {"cruiser": 1}, "p3": {"cruiser": 1}},
        ),
    }
    return out, grid


@pax_ruling(
    "C_agendas/minister-of-commerce/1", "C_agendas/minister-of-commerce/3"
)
def test_minister_commerce_replenish_triggers_once_fixed_gain_never(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Any replenish pays all neighbours in ONE trade-goods gain; a fixed commodity gain
    does not trigger the card at all."""
    gains: list[int] = []
    real = economy.gain_trade_goods

    def spy(st: GameState, pid: str, amount: int, *, cause: str = "") -> None:
        gains.append(amount)
        real(st, pid, amount, cause=cause)

    monkeypatch.setattr(economy, "gain_trade_goods", spy)
    state, grid = _commerce_pax_state(pax_registry)
    board_graph.bind_grid_provider(lambda: grid)
    with BoundRegistry(pax_registry):
        economy.gain_commodities(state, "p1", 3)  # a fixed gain, filled to the value
        assert gains == [] and state.players["p1"].trade_goods == 0
        state.players["p1"].commodities = 0
        economy.replenish_commodities(state, "p1")  # gains == [2]: both neighbours, together
    assert gains == [2]
    assert state.players["p1"].trade_goods == 2


@pax_ruling("C_agendas/minister-of-commerce/2")
def test_minister_commerce_pays_even_at_full_commodities(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Already at the commodity value, a replenish still pays the owner their trade goods."""
    gains: list[int] = []
    real = economy.gain_trade_goods

    def spy(st: GameState, pid: str, amount: int, *, cause: str = "") -> None:
        gains.append(amount)
        real(st, pid, amount, cause=cause)

    monkeypatch.setattr(economy, "gain_trade_goods", spy)
    state, grid = _commerce_pax_state(pax_registry, commodities=3)
    board_graph.bind_grid_provider(lambda: grid)
    with BoundRegistry(pax_registry):
        economy.replenish_commodities(state, "p1")
    assert gains == [2]
    assert state.players["p1"].trade_goods == 2
    assert state.players["p1"].commodities == 3


@pax_ruling("C_agendas/minister-of-policy/1")
def test_minister_policy_deal_replaces_the_draw_and_extra_draws_follow(
    pax_registry: StaticDataRegistry,
) -> None:
    """The deal replaces the random draw for everyone (players + 1 pool, owner keeps 2,
    one each to the others); a player who may draw more (Neural Motivator) draws the extra."""
    cards = sorted(pax_registry.catalog.all(ComponentCategory.ACTION_CARD))[:6]
    state = _policy_deal_state(pax_registry, deck=cards, discard=[])
    state.players["p2"].technologies = ["nm"]  # Neural Motivator:status draw of 2
    with BoundRegistry(pax_registry):
        _fire_policy_deal(state)
        offer = _policy_offer(state)
        view_inputs = _policy_deal_view_inputs(state, pax_registry, offer)
        assert len(view_inputs["deal"]["sources"]) == 4  # one per player plus one
        pool = list(state.decks.action_card_deck[:4])
        done = triggers.accept_offer(
            state, "p1", offer.id, {"deal": [f"{pool[0]}>p2", f"{pool[1]}>p3"]}
        )
    assert set(done.players["p1"].private.action_cards) == set(pool[2:])
    assert done.players["p3"].private.action_cards == [pool[1]]
    # p2 received one dealt card plus its normal extra draw (the deck's fifth card).
    assert set(done.players["p2"].private.action_cards) == {pool[0], cards[4]}
    assert done.decks.action_card_deck == cards[5:]
