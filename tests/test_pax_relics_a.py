"""PAX exploration cards and relics A (T-0120): one ``PaxCardCase`` per card.

Every case runs once in an official game and once in a PAX game (R67 §67.8 point 6): the
official result is the old one, the PAX result is the Absol/Black Spectrum text. The card data
comes from ``assets/data`` through the registry; nothing here hardcodes a card's numbers.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    exploration,
    movement,
    production,
    relic_actions,
    relic_cards,
    relics,
    rules_hooks,
    technology,
    triggers,
    variants,
)
from src.core.components import ComponentCategory, ExplorationDef
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.hooks import relics_actions
from src.core.objectives import deck_card_ids
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, run_pax_case

# --- Scenario helpers -------------------------------------------------------------------------


def _base_state(registry: StaticDataRegistry) -> GameState:
    """p1 controls tiamat/hercalor/lazulrex (tile 107); p2 controls Jord (tile 01)."""
    p1_planets = list(registry.systems["107"].planets)
    p2_planets = list(registry.systems["01"].planets)
    p1_system = SystemState(position="000", system_id="107")
    for planet in p1_planets:
        p1_system.planet_owners[planet] = "p1"
        p1_system.planet_units[planet] = {"p1": {"infantry": 1}}
    p2_system = SystemState(position="001", system_id="01")
    for planet in p2_planets:
        p2_system.planet_owners[planet] = "p2"
        p2_system.planet_units[planet] = {"p2": {"infantry": 1}}
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.MOVEMENT,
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
    state.players["p1"].controlled_planets = list(p1_planets)
    state.players["p2"].controlled_planets = list(p2_planets)
    return state


def _planets(state: GameState, position: str) -> list[str]:
    return list(state.systems[position].planet_owners)


def _explorable_planet(
    state: GameState, registry: StaticDataRegistry, positions: tuple[str, ...], trait: str
) -> tuple[str, str]:
    for position in positions:
        for planet in _planets(state, position):
            if not trait or trait in exploration.planet_traits(registry, planet, state):
                return position, planet
    raise AssertionError(f"no {trait} planet in {positions}")


def _with_explore_card(
    state: GameState, registry: StaticDataRegistry, card_id: str, planet: str, position: str
) -> GameState:
    card = registry.catalog.get(ComponentCategory.EXPLORATION, card_id)
    assert isinstance(card, ExplorationDef)
    deck = (card.type or "").lower()
    exploration.seed_deck(state, registry, deck)
    state.decks.exploration_deck[deck].remove(card_id)
    state.exploration = ExplorationState(
        player_id="p1",
        position=position,
        planet_positions={planet: position},
        current=ExploreCurrent(planet=planet, deck=deck, card_id=card_id),
    )
    return state


def _first_option(state: GameState, registry: StaticDataRegistry, *, skip: str) -> str:
    for option in exploration.options_for(state, registry):
        if option.enabled and option.id != skip:
            return option.id
    raise AssertionError("no enabled exploration option")


def _fire(state: GameState, event: GameEvent, moment: Moment, player: str) -> None:
    triggers.fire(state, event, moment, subject=player, ctx={"player": player})


def _accept_first(state: GameState, player: str, params: dict[str, Any]) -> GameState:
    offer = state.pending_offers[0]
    return triggers.accept_offer(state, player, offer.id, params)


def _accept_component_offer(
    state: GameState, player: str, component_key: str, params: dict[str, Any]
) -> GameState:
    """Accept the first offer of ``player`` owned by the hook covering ``component_key``."""
    for offer in state.pending_offers:
        if offer.player_id != player:
            continue
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        if hook is not None and rules_hooks.hook_component_key(hook) == component_key:
            return triggers.accept_offer(state, player, offer.id, params)
    return state


# --- Abandoned Warehouses ---------------------------------------------------------------------


def _warehouses_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    position, planet = _explorable_planet(
        state, registry, ("000",), "industrial"
    )
    return _with_explore_card(state, registry, "aw1", planet, position)


def _warehouses_act(game: PaxGame) -> GameState:
    option = _first_option(game.state, game.registry, skip="skip")
    return exploration.resolve(game.state, game.registry, option)


def _warehouses_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="explores:aw1",
        setup=_warehouses_setup,
        act=_warehouses_act,
        label="exploration:resolve:resolve",
        expect_official=lambda run: _check(
            run.after.players["p1"].trade_goods == 0,
            "official Abandoned Warehouses: no trade good",
        ),
        expect_pax=lambda run: _check(
            run.after.players["p1"].trade_goods == 1,
            "PAX Abandoned Warehouses: 1 trade good",
        ),
        outcome=lambda run: run.after.players["p1"].trade_goods,
    )


# --- Demilitarized Zone -----------------------------------------------------------------------


def _dmz_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    position, planet = _explorable_planet(
        state, registry, ("000",), "cultural"
    )
    state.systems[position].planet_units[planet] = {"p1": {"infantry": 2, "pds": 1}}
    return _with_explore_card(state, registry, "dmz", planet, position)


def _dmz_destination(state: GameState) -> str:
    planets = _planets(state, "000")
    return planets[1] if len(planets) > 1 else planets[0]


def _dmz_act(game: PaxGame) -> GameState:
    option = "attach" if _uses_official(game) else "attach_space"
    return exploration.resolve(
        game.state, game.registry, option, param=_dmz_destination(game.state)
    )


def _dmz_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="explores:dmz",
        setup=_dmz_setup,
        act=_dmz_act,
        label="exploration:resolve:attach",
        expect_official=lambda run: _check(
            not any(
                units
                for units in run.after.systems["000"].planet_units.values()
                if units.get("p1", {}).get("pds")
            ),
            "official Demilitarized Zone: structures return to reinforcements",
        ),
        expect_pax=lambda run: _check(
            _units_on(run.after, _dmz_destination(run.after), "p1", "pds") == 1,
            "PAX Demilitarized Zone: units move to another controlled planet",
        ),
        outcome=lambda run: _units_on(
            run.after, _dmz_destination(run.after), "p1", "pds"
        ),
    )


# --- Freelancers ------------------------------------------------------------------------------


def _freelancers_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    system = state.systems["000"]
    planet = next(iter(system.planet_owners))
    return _with_explore_card(state, registry, "frln1", planet, "000")


def _freelancers_act(game: PaxGame) -> GameState:
    return exploration.resolve(game.state, game.registry, "produce")


def _freelancers_cost(run: PaxRun) -> float:
    return production.order_cost(
        run.after, run.registry, "p1", [production.ProductionOrder("infantry", 1)]
    )


def _freelancers_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="explores:frln1",
        setup=_freelancers_setup,
        act=_freelancers_act,
        label="exploration:resolve:produce",
        expect_official=lambda run: _check(
            _freelancers_cost(run) == 1.0,
            "official Freelancers: infantry still costs 1",
        ),
        expect_pax=lambda run: _check(
            _freelancers_cost(run) == 0.0,
            "PAX Freelancers: the granted unit costs 1 less",
        ),
        outcome=_freelancers_cost,
    )


# --- The Obsidian -----------------------------------------------------------------------------


def _obsidian_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p2"].relics = ["obsidian"]
    state.decks.secret_objective_deck = [
        "form_a_bond", "make_an_example", "amass_wealth",
    ]
    return state


def _obsidian_act(game: PaxGame) -> GameState:
    relics.transfer(game.state, "p2", "p1", "obsidian")
    return game.state


def _obsidian_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:obsidian",
        setup=_obsidian_setup,
        act=_obsidian_act,
        label="relic:obsidian",
        expect_official=lambda run: _check(
            len(run.after.players["p1"].private.secret_objectives) == 1,
            "official Obsidian: 1 secret objective",
        ),
        expect_pax=lambda run: _check(
            len(run.after.players["p1"].private.secret_objectives) == 1,
            "PAX Obsidian: 1 secret objective (identical reprint)",
        ),
        outcome=lambda run: len(run.after.players["p1"].private.secret_objectives),
        same_in_both=True,
    )


# --- Dynamis Core -----------------------------------------------------------------------------


def _dynamis_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["dynamiscore"]
    state.players["p1"].commodities = 5
    return state


def _dynamis_act(game: PaxGame) -> GameState:
    new_state, _implemented = relic_cards.play_relic(
        game.state, game.registry, "p1", "dynamiscore"
    )
    return new_state


def _dynamis_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:dynamiscore",
        setup=_dynamis_setup,
        act=_dynamis_act,
        label="relic:dynamiscore",
        mechanisms=("playability", "relic-playability", "bot-legal-moves"),
        expect_official=lambda run: _check(
            run.after.players["p1"].trade_goods == 5,  # commodity value 3 + 2
            "official Dynamis Core: TG equal to the commodity value",
        ),
        expect_pax=lambda run: _check(
            run.after.players["p1"].trade_goods == 6,  # 2 x printed 3
            "PAX Dynamis Core: TG equal to double the printed commodity value",
        ),
        outcome=lambda run: run.after.players["p1"].trade_goods,
    )


# --- The Codex --------------------------------------------------------------------------------


def _codex_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["codex"]
    hand = deck_card_ids(registry, "action_card")[:2]
    state.decks.action_card_deck = list(deck_card_ids(registry, "action_card"))
    for card in hand:
        state.decks.action_card_deck.remove(card)
    state.players["p1"].private.action_cards = list(hand)
    return state


def _codex_act(game: PaxGame) -> GameState:
    _fire(game.state, GameEvent.TURN, Moment.END, "p1")
    if game.state.pending_offers:
        card = game.state.players["p1"].private.action_cards[0]
        return _accept_component_offer(
            game.state, "p1", "relics:codex", {"cards": [card]}
        )
    return game.state


def _codex_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:codex",
        setup=_codex_setup,
        act=_codex_act,
        label="turn:pass",
        mechanisms=("playability", "relic-playability", "bot-legal-moves"),
        expect_official=lambda run: _check(
            "codex" not in run.after.players["p1"].exhausted_relics,
            "official Codex: no end-of-turn clause",
        ),
        expect_pax=lambda run: _check(
            "codex" in run.after.players["p1"].exhausted_relics,
            "PAX Codex: exhausted by the end-of-turn swap",
        ),
        outcome=lambda run: "codex" in run.after.players["p1"].exhausted_relics,
    )


# --- Dominus Orb ------------------------------------------------------------------------------


def _dominus_grid() -> HexGrid:
    """000 -> 101 -> 201: a dreadnought (move 1) can reach 201 only with the +1."""
    grid = HexGrid()
    for position, system_id in (("000", "18"), ("101", "20"), ("201", "27")):
        grid.place_system(position, system_id, anomalies=set())
    grid.build_edges()
    return grid


def _dominus_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["dominusorb"]
    state.systems = {
        "000": SystemState(
            position="000", system_id="18", space_units={"p1": {"dreadnought": 1}}
        ),
        "101": SystemState(position="101", system_id="20"),
        "201": SystemState(position="201", system_id="27"),
    }
    state.active_system = "201"
    return state


def _dominus_act(game: PaxGame) -> GameState:
    _fire(game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
    return game.state


def _dominus_reaches(run: PaxRun) -> bool:
    ok, _reason = movement.can_move(
        run.after, _dominus_grid(), run.registry, "000", "dreadnought", "p1", boost=True
    )
    return ok


def _dominus_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:dominusorb",
        setup=_dominus_setup,
        act=_dominus_act,
        label="tactical:activate:201",
        expect_official=lambda run: _check(
            not _has_effect(run.after, "relics:dominusorb:move")
            and not _dominus_reaches(run),
            "official Dominus Orb: no +1 move clause",
        ),
        expect_pax=lambda run: _check(
            _has_effect(run.after, "relics:dominusorb:move") and _dominus_reaches(run),
            "PAX Dominus Orb: the one-ship +1 makes the dreadnought reach the system",
        ),
        outcome=_dominus_reaches,
    )


# --- The Crown of Emphidia --------------------------------------------------------------------


def _emphidia_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["emphidia"]
    position, planet = _explorable_planet(state, registry, ("000",), "")
    state.systems[position].planet_units[planet] = {"p1": {"infantry": 1}}
    return state


def _first_offer_params(state: GameState, registry: StaticDataRegistry) -> dict[str, Any]:
    from src.core import offer_inputs, rules_hooks

    offer = state.pending_offers[0]
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    inputs = (
        hook.inputs(state, registry, offer.player_id, offer.ctx)
        if hook is not None and hook.inputs is not None
        else []
    )
    return offer_inputs.single_params(inputs)


def _emphidia_act(game: PaxGame) -> GameState:
    _fire(game.state, GameEvent.TACTICAL_ACTION, Moment.END, "p1")
    if game.state.pending_offers:
        return _accept_first(
            game.state, "p1", _first_offer_params(game.state, game.registry)
        )
    return game.state


def _emphidia_explored(run: PaxRun) -> bool:
    ex = run.after.exploration
    return (
        ex is not None
        and ex.player_id == "p1"
        and ex.current is not None
        and ex.current.planet in run.after.players["p1"].controlled_planets
    )


def _emphidia_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:emphidia",
        setup=_emphidia_setup,
        act=_emphidia_act,
        label="tactical:activate:000",
        expect_official=lambda run: _check(
            "emphidia" in run.after.players["p1"].exhausted_relics
            and _emphidia_explored(run),
            "official Emphidia: exhausts to explore a controlled planet",
        ),
        expect_pax=lambda run: _check(
            "emphidia" not in run.after.players["p1"].exhausted_relics
            and _emphidia_explored(run),
            "PAX Emphidia: explores without exhausting",
        ),
        outcome=lambda run: "emphidia" in run.after.players["p1"].exhausted_relics,
    )


def _emphidia_tomb_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.phase = Phase.STATUS
    state.players["p1"].relics = ["emphidia"]
    planet = _planets(state, "000")[0]
    state.planet_attachments[planet] = ["toe"]
    return state


def _emphidia_tomb_act(game: PaxGame) -> GameState:
    triggers.fire(
        game.state, GameEvent.PHASE, Moment.START, subject="p1",
        ctx={"player": "p1", "phase": "status"},
    )
    if game.state.pending_offers:
        return _accept_component_offer(game.state, "p1", "relics:emphidia", {})
    return game.state


def _emphidia_tomb_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:emphidia",
        setup=_emphidia_tomb_setup,
        act=_emphidia_tomb_act,
        label="phase:next",
        expect_official=lambda run: _check(
            run.after.players["p1"].victory_points == 0
            and "emphidia" in run.after.players["p1"].relics,
            "official Emphidia: the Tomb clause runs at the END of the status phase",
        ),
        expect_pax=lambda run: _check(
            run.after.players["p1"].victory_points == 1
            and "emphidia" not in run.after.players["p1"].relics,
            "PAX Emphidia: purges for 1 VP at the START of the status phase",
        ),
        outcome=lambda run: run.after.players["p1"].victory_points,
    )


# --- Heart of Ixth ----------------------------------------------------------------------------


def _heart_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["heartofixth"]
    state.players["p1"].exhausted_relics = ["heartofixth"]
    return state


def _heart_act(game: PaxGame) -> GameState:
    _fire(game.state, GameEvent.TURN, Moment.END, "p1")
    return game.state


def _heart_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:heartofixth",
        setup=_heart_setup,
        act=_heart_act,
        label="turn:pass",
        expect_official=lambda run: _check(
            "heartofixth" in run.after.players["p1"].exhausted_relics,
            "official Heart of Ixth: no end-of-turn ready",
        ),
        expect_pax=lambda run: _check(
            "heartofixth" not in run.after.players["p1"].exhausted_relics,
            "PAX Heart of Ixth: ready at the end of the turn",
        ),
        outcome=lambda run: "heartofixth" in run.after.players["p1"].exhausted_relics,
    )


# --- JR-XS455-O -------------------------------------------------------------------------------


def _jr_target(state: GameState) -> str:
    return next(
        planet
        for planet, owner in state.systems["001"].planet_owners.items()
        if owner == "p2"
    )


def _jr_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["titanprototype"]
    planet = _jr_target(state)
    state.systems["001"].planet_units[planet] = {"p2": {"pds": 1, "spacedock": 1}}
    return state


def _jr_act(game: PaxGame) -> GameState:
    planet = _jr_target(game.state)
    params = {
        "player": "p2",
        "placement_p2": "none",
        "planet": planet,
        f"answer_{planet}": "decline",
    }
    new_state, _implemented = relic_cards.play_relic(
        game.state, game.registry, "p1", "titanprototype", params
    )
    return new_state


def _jr_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:titanprototype",
        setup=_jr_setup,
        act=_jr_act,
        label="relic:titanprototype",
        mechanisms=("playability", "relic-playability", "bot-legal-moves"),
        expect_official=lambda run: _check(
            run.after.players["p2"].trade_goods == 1,
            "official JR-XS455-O: decline gives 1 trade good",
        ),
        expect_pax=lambda run: _check(
            run.after.players["p2"].trade_goods == 2,
            "PAX JR-XS455-O: decline gives 1 TG per structure",
        ),
        outcome=lambda run: run.after.players["p2"].trade_goods,
    )


def test_jr_missing_answer_is_rejected(pax_registry: StaticDataRegistry) -> None:
    """T-0120 review: no implicit decline; the controller's answer must be in the form."""
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _jr_setup(GameState(), pax_registry)
        planet = _jr_target(state)
        with pytest.raises(ValueError):
            relic_cards.play_relic(
                state, pax_registry, "p1", "titanprototype", {"planet": planet}
            )
    finally:
        rules_hooks.bind_registry(None)


# --- The Prophet's Tears ----------------------------------------------------------------------


def _tears_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["prophetstears"]
    return state


def _tears_act(game: PaxGame) -> GameState:
    if not relic_actions.is_action_relic(game.registry, "prophetstears"):
        return game.state  # official text has no ACTION
    info = relic_actions.form(game.state, game.registry, "p1", "prophetstears")
    techs = info["inputs"][0]["options"][0]["value"]
    new_state, _implemented = relic_cards.play_relic(
        game.state, game.registry, "p1", "prophetstears", {"technologies": techs}
    )
    return new_state


def _tears_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:prophetstears",
        setup=_tears_setup,
        act=_tears_act,
        label="relic:prophetstears",
        mechanisms=("playability", "relic-playability", "bot-legal-moves"),
        expect_official=lambda run: _check(
            len(run.after.players["p1"].technologies) == 0,
            "official Prophet's Tears: no ACTION",
        ),
        expect_pax=lambda run: _check(
            len(run.after.players["p1"].technologies) == 2
            and "prophetstears" not in run.after.players["p1"].relics,
            "PAX Prophet's Tears: research 2 technologies and purge",
        ),
        outcome=lambda run: len(run.after.players["p1"].technologies),
    )


def _tears_passive_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["prophetstears"]
    state.decks.action_card_deck = list(deck_card_ids(registry, "action_card"))
    return state


def _tears_passive_act(game: PaxGame) -> GameState:
    triggers.fire(
        game.state, GameEvent.TECHNOLOGY_RESEARCH, Moment.WHEN, subject="p1",
        ctx={"player": "p1", "technology": "sar", "unit_upgrade": False},
    )
    if game.state.pending_offers:
        return _accept_component_offer(
            game.state, "p1", "relics:prophetstears", {}
        )
    return game.state


def _tears_passive_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:prophetstears",
        setup=_tears_passive_setup,
        act=_tears_passive_act,
        label="tech:research",
        expect_official=lambda run: _check(
            "prophetstears" in run.after.players["p1"].exhausted_relics
            and len(run.after.players["p1"].private.action_cards)
            == len(run.before.players["p1"].private.action_cards) + 1,
            "official Prophet's Tears: exhaust to draw 1 action card",
        ),
        expect_pax=lambda run: _check(
            "prophetstears" in run.after.players["p1"].exhausted_relics
            and len(run.after.players["p1"].private.action_cards)
            == len(run.before.players["p1"].private.action_cards) + 1,
            "PAX Prophet's Tears: the passive draw clause fires",
        ),
        outcome=lambda run: len(run.after.players["p1"].private.action_cards),
        same_in_both=True,
    )


def _tears_faction_act(game: PaxGame) -> GameState:
    triggers.fire(
        game.state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
        ctx={
            "player": "p1",
            "ability": technology.RESEARCH_REPLACED,
            "target": "p1",
            "technology": "sar",
        },
    )
    if game.state.pending_offers:
        return _accept_component_offer(
            game.state, "p1", "relics:prophetstears", {}
        )
    return game.state


def _tears_faction_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:prophetstears",
        setup=_tears_passive_setup,
        act=_tears_faction_act,
        label="faction:ability",
        expect_official=lambda run: _check(
            "prophetstears" not in run.after.players["p1"].exhausted_relics,
            "official Prophet's Tears: no faction-ability clause",
        ),
        expect_pax=lambda run: _check(
            "prophetstears" in run.after.players["p1"].exhausted_relics,
            "PAX Prophet's Tears: a faction ability replacing research draws a card",
        ),
        outcome=lambda run: "prophetstears" in run.after.players["p1"].exhausted_relics,
    )


# --- The Prophet's Tears: the ACTION is real research (T-0187) --------------------------------


def _tears_locked_tech(state: GameState, registry: StaticDataRegistry) -> str:
    """A technology of the player's deck that its prerequisites do not allow yet."""
    owned = set(state.players["p1"].technologies)
    allowed = {t.id for t in technology.researchable_techs(state, registry, "p1")}
    for tech in technology.tech_pool(state, registry, "p1").values():
        if tech.id not in owned and tech.id not in allowed:
            return tech.id
    raise AssertionError("no technology with unmet prerequisites in the deck")


def test_prophets_tears_action_is_two_normal_researches(
    pax_registry: StaticDataRegistry,
) -> None:
    """Prerequisites apply, the card is purged first (its own clause is gone), no card is drawn."""
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _base_state(pax_registry)
        state.players["p1"].relics = ["prophetstears"]
        state.players["p1"].technologies = list(
            pax_registry.factions["sol"].starting_tech
        )
        state.decks.action_card_deck = list(deck_card_ids(pax_registry, "action_card"))
        hand = len(state.players["p1"].private.action_cards)
        info = relic_actions.form(state, pax_registry, "p1", "prophetstears")
        pairs = [option["value"] for option in info["inputs"][0]["options"]]
        locked = _tears_locked_tech(state, pax_registry)
        assert all(locked not in pair.split("+") for pair in pairs), (
            "a technology whose prerequisites are unmet is not offered"
        )
        techs = pairs[0].split("+")
        new_state, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "prophetstears", {"technologies": pairs[0]}
        )
        assert implemented
        assert all(tech in new_state.players["p1"].technologies for tech in techs)
        assert "prophetstears" not in new_state.players["p1"].relics
        assert [row["technology"] for row in new_state.last_research] == techs
        assert len(new_state.players["p1"].private.action_cards) == hand
        # A technology with unmet prerequisites is rejected even if the client sends it.
        with pytest.raises(ValueError):
            relic_cards.play_relic(
                state, pax_registry, "p1", "prophetstears",
                {"technologies": [techs[0], locked]},
            )
    finally:
        rules_hooks.bind_registry(None)


def test_prophets_tears_offers_only_pairs_that_resolve(
    pax_registry: StaticDataRegistry,
) -> None:
    """Every offered PAIR is legal together (one Tiamat CYBERNETIC specialty cannot cover two).

    Review T-0187: the form may not offer a choice the effect rejects.
    """
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _base_state(pax_registry)  # p1 controls tiamat (CYBERNETIC x2), ready
        state.players["p1"].relics = ["prophetstears"]
        info = relic_actions.form(state, pax_registry, "p1", "prophetstears")
        pairs = [option["value"] for option in info["inputs"][0]["options"]]
        assert pairs
        # Order matters: Transit Diodes (a yellow technology) satisfies the second tech's
        # prerequisite, so the reverse order of the same pair is not legal (review T-0187).
        assert "td+pi" in pairs, pairs
        assert "td+gls" in pairs, pairs
        for pair in pairs:
            techs = pair.split("+")
            new_state, implemented = relic_cards.play_relic(
                state, pax_registry, "p1", "prophetstears",
                {"technologies": pair},
            )
            assert implemented, pair
            assert all(tech in new_state.players["p1"].technologies for tech in techs), pair
    finally:
        rules_hooks.bind_registry(None)


def test_prophets_tears_effect_accepts_both_pair_shapes(
    pax_registry: StaticDataRegistry,
) -> None:
    """The effect takes the form's "td+pi" string and a two-item list (review T-0187)."""
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _base_state(pax_registry)
        state.players["p1"].relics = ["prophetstears"]
        pair = ["td", "pi"]
        for shape in ("td+pi", pair):
            work = state.clone()
            relics_actions.prophetstears_pax(
                work, pax_registry, "p1", {"technologies": shape}
            )
            assert all(tech in work.players["p1"].technologies for tech in pair)
            assert "prophetstears" in work.decks.purged
    finally:
        rules_hooks.bind_registry(None)


def test_prophets_tears_action_ignores_propagation(pax_registry: StaticDataRegistry) -> None:
    """C_relics [C]: a faction ability cannot replace these two researches (Nekro), and per
    F_nekro.md 40 the forced research never fires an "after a player researches" ability."""
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _base_state(pax_registry)
        state.players["p1"].faction = "nekro"
        state.players["p1"].relics = ["prophetstears"]
        assert technology.research_replaced(state, "p1")
        info = relic_actions.form(state, pax_registry, "p1", "prophetstears")
        techs = info["inputs"][0]["options"][0]["value"].split("+")
        new_state, _implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "prophetstears", {"technologies": "+".join(techs)}
        )
    finally:
        rules_hooks.bind_registry(None)
    assert all(tech in new_state.players["p1"].technologies for tech in techs)
    assert new_state.last_research == []  # no "after a player researches" trace for Nekro


# --- helpers ----------------------------------------------------------------------------------


def _units_on(state: GameState, planet: str, player: str, base_type: str) -> int:
    for system in state.systems.values():
        count = system.planet_units.get(planet, {}).get(player, {}).get(base_type, 0)
        if count:
            return int(count)
    return 0


def _has_effect(state: GameState, key: str) -> bool:
    return any(effect.key == key for effect in state.active_effects)


def _uses_official(game: PaxGame) -> bool:
    return game.registry.content_set == variants.OFFICIAL


def _check(condition: bool, message: str) -> None:
    assert condition, message


CASES = {
    "aw1": _warehouses_case,
    "dmz": _dmz_case,
    "frln1": _freelancers_case,
    "obsidian": _obsidian_case,
    "dynamiscore": _dynamis_case,
    "codex": _codex_case,
    "dominusorb": _dominus_case,
    "emphidia": _emphidia_case,
    "heartofixth": _heart_case,
    "titanprototype": _jr_case,
    "prophetstears": _tears_case,
}

# Extra clauses of the same cards (R67 67.8 point 6: each clause gets a real effect path).
EXTRA_CASES = {
    "emphidia_tomb": _emphidia_tomb_case,
    "prophetstears_passive": _tears_passive_case,
    "prophetstears_faction": _tears_faction_case,
}

# Every key registered in this ticket: the PAX registration must use the entry's manifest source.
PAX_KEYS = (
    "explores:aw1",
    "explores:dmz",
    "explores:frln1",
    "relics:obsidian",
    "relics:dynamiscore",
    "relics:codex",
    "relics:dominusorb",
    "relics:emphidia",
    "relics:heartofixth",
    "relics:titanprototype",
    "relics:prophetstears",
)


@pytest.mark.parametrize("card", sorted(CASES))
def test_each_card(
    card: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    run_pax_case(CASES[card](), official=registry, pax=pax_registry)


@pytest.mark.parametrize("case", sorted(EXTRA_CASES))
def test_extra_clause(
    case: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    run_pax_case(EXTRA_CASES[case](), official=registry, pax=pax_registry)


@pytest.mark.parametrize("key", PAX_KEYS)
def test_registration_uses_the_entry_source(
    key: str, pax_registry: StaticDataRegistry
) -> None:
    """No PAX registration may use a literal source (the Prophet's Tears bug, T-0120 review)."""
    source = pax_registry.variant_replaced[key]
    rules_hooks.ensure_loaded()
    hooks = [
        hook
        for hook in rules_hooks.all_hooks()
        if hook.variant is not None
        and rules_hooks.hook_component_key(hook) == key
    ]
    if key == "relics:titanprototype":
        # JR-XS455-O has no event hook of its own: blocker + agent + effect/inputs.
        assert (source, "titanprototype") in relic_actions._VARIANT_BLOCKERS  # noqa: SLF001
        assert (source, "titanprototype") in relic_actions._VARIANT_AGENT_RELICS  # noqa: SLF001
        assert (source, key) in rules_hooks._VARIANT_EFFECTS  # noqa: SLF001
        assert (source, key) in rules_hooks._VARIANT_INPUTS  # noqa: SLF001
    else:
        assert hooks or key.startswith("explores:"), key
        assert {hook.variant for hook in hooks} <= {source}, key
    if key.startswith("explores:"):
        card = pax_registry.catalog.get(ComponentCategory.EXPLORATION, key.partition(":")[2])
        assert isinstance(card, ExplorationDef)
        name = (card.name or "").lower()
        assert exploration.variant_attach_registered(source, name) or (
            source, name
        ) in exploration._VARIANT_INSTANT  # noqa: SLF001
    assert variants.pax_registered(pax_registry, key)


def test_prophets_tears_ignore_prerequisite_is_registered(pax_registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _base_state(pax_registry)
        state.players["p1"].relics = ["prophetstears"]
        assert "prophetstears" in technology.ignore_prerequisite_relics(state, "p1")
    finally:
        rules_hooks.bind_registry(None)
