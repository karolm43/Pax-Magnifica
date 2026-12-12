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
    activity,
    agenda_phase,
    agenda_tally,
    board_graph,
    command_tokens,
    economy,
    exploration,
    production,
    promissory_play,
    rules_hooks,
    status_phase,
    strategic_action,
    technology,
    triggers,
)
from src.core.components import ComponentCategory
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    SystemState,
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
    previous = board_graph._PROVIDER  # noqa: SLF001 (the demo provider is restored below)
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
        accepted = triggers.accept_offer(
            state, "p1", offer.id, {"target": f"planet:{planet}"}
        )
    assert accepted.exploration is not None
    assert accepted.exploration.player_id == "p1"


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
