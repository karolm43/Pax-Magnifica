"""PAX exploration cards and relics A (T-0120): one ``PaxCardCase`` per card.

Every case runs once in an official game and once in a PAX game (R67 §67.8 point 6): the
official result is the old one, the PAX result is the Absol/Black Spectrum text. The card data
comes from ``assets/data`` through the registry; nothing here hardcodes a card's numbers.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    exhaust,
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
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bound_registry, run_pax_case
from tests.test_exploration import draw_by_hand
from tests.test_pax_ruling_coverage import pax_ruling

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
        accepted = _accept_first(
            game.state, "p1", _first_offer_params(game.state, game.registry)
        )
        # T-0929: the relic is used (and, officially, exhausted) first; then the player draws.
        assert accepted.exploration is not None
        official = game.registry.content_set != variants.PAX
        assert ("emphidia" in accepted.players["p1"].exhausted_relics) is official
        return draw_by_hand(accepted, game.registry, "p1", accepted.exploration.queue[0])
    return game.state


def _emphidia_explored(run: PaxRun) -> bool:
    # T-0906: the explored card may already have resolved itself (exploration finished) -
    # its outcome entry (explorer + controlled planet) proves the explore either way.
    ex = run.after.exploration
    if (
        ex is not None
        and ex.player_id == "p1"
        and ex.current is not None
        and ex.current.planet in run.after.players["p1"].controlled_planets
    ):
        return True
    return any(
        e["player"] == "p1" and e["planet"] in run.after.players["p1"].controlled_planets
        for e in run.after.exploration_outcomes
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
            "prophetstears" not in run.after.players["p1"].exhausted_relics
            and len(run.after.players["p1"].private.action_cards)
            == len(run.before.players["p1"].private.action_cards) + 1,
            "PAX Prophet's Tears: the passive draw clause fires without exhausting",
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
            "prophetstears" not in run.after.players["p1"].exhausted_relics
            and len(run.after.players["p1"].private.action_cards)
            == len(run.before.players["p1"].private.action_cards),
            "official Prophet's Tears: no faction-ability clause",
        ),
        expect_pax=lambda run: _check(
            "prophetstears" not in run.after.players["p1"].exhausted_relics
            and len(run.after.players["p1"].private.action_cards)
            == len(run.before.players["p1"].private.action_cards) + 1,
            "PAX Prophet's Tears: a faction ability replacing research draws a card",
        ),
        outcome=lambda run: len(run.after.players["p1"].private.action_cards),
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


# --- The Prophet's Tears (PAX): passive never exhausts (T-0657) ------------------------------


def _one_missing_tech(
    state: GameState, registry: StaticDataRegistry, player_id: str = "p1"
) -> str:
    owned = set(state.players[player_id].technologies)
    for tech in technology.tech_pool(state, registry, player_id).values():
        if tech.id in owned:
            continue
        if sum(
            technology.missing_prerequisites(state, registry, player_id, tech).values()
        ) == 1:
            return tech.id
    raise AssertionError("no technology with exactly one missing prerequisite")


def test_prophets_tears_pax_passive_ignores_prerequisite_without_exhausting_twice(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two researches in one round each ignore 1 prerequisite; the relic is never exhausted."""
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _tears_passive_setup(GameState(), pax_registry)
        for _ in range(2):
            tech_id = _one_missing_tech(state, pax_registry)
            plan = technology.plan_research(
                state, pax_registry, "p1", tech_id, ["relic:prophetstears"]
            )
            assert plan.passive_relics == ("prophetstears",)
            assert plan.exhaust_relics == ()
            technology.apply_research(state, "p1", plan)
            assert tech_id in state.players["p1"].technologies
            assert "prophetstears" not in state.players["p1"].exhausted_relics
            # One research = one use: the prerequisite ignore withdraws the draw offer.
            assert not [
                o for o in state.pending_offers
                if o.player_id == "p1" and "Prophet" in o.label
            ]
    finally:
        rules_hooks.bind_registry(None)


def test_pax_prophets_tears_is_a_passive_relic_skip_in_the_research_view(
    pax_registry: StaticDataRegistry,
) -> None:
    """The view flags the PAX Tears as passive, so the second research of one window may
    offer its ignore again (the official card exhausts and is not flagged)."""
    from src.core.strategy_cards.technology import research_view

    rules_hooks.bind_registry(pax_registry)
    try:
        state = _tears_passive_setup(GameState(), pax_registry)
        view = research_view(state, pax_registry, "p1", 0)
        assert "prophetstears" in view["relic_skips"]
        assert view["passive_relic_skips"] == ["prophetstears"]
    finally:
        rules_hooks.bind_registry(None)


def test_prophets_tears_pax_passive_draws_twice_without_exhausting(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two researches in one round each draw 1 action card; the relic is never exhausted."""
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _tears_passive_setup(GameState(), pax_registry)
        for _ in range(2):
            owned = set(state.players["p1"].technologies)
            free = next(
                t.id for t in technology.tech_pool(state, pax_registry, "p1").values()
                if t.id not in owned
                and sum(
                    technology.missing_prerequisites(
                        state, pax_registry, "p1", t
                    ).values()
                ) == 0
            )
            state = technology.research(state, pax_registry, "p1", free)
            offer = next(
                o for o in state.pending_offers
                if o.player_id == "p1" and "Prophet" in o.label
            )
            state = triggers.accept_offer(state, "p1", offer.id, {})
            assert "prophetstears" not in state.players["p1"].exhausted_relics
        assert len(state.players["p1"].private.action_cards) == 2
    finally:
        rules_hooks.bind_registry(None)


def test_prophets_tears_pax_passive_works_while_exhausted(
    pax_registry: StaticDataRegistry,
) -> None:
    """An exhausted relic still ignores 1 prerequisite and draws 1 card; it stays exhausted."""
    rules_hooks.bind_registry(pax_registry)
    try:
        state = _tears_passive_setup(GameState(), pax_registry)
        state.players["p1"].exhausted_relics = ["prophetstears"]
        assert "prophetstears" in technology.ignore_prerequisite_relics(state, "p1")
        tech_id = _one_missing_tech(state, pax_registry)
        plan = technology.plan_research(
            state, pax_registry, "p1", tech_id, ["relic:prophetstears"]
        )
        assert plan.passive_relics == ("prophetstears",)
        assert plan.exhaust_relics == ()
        technology.apply_research(state, "p1", plan)
        assert tech_id in state.players["p1"].technologies
        assert state.players["p1"].exhausted_relics == ["prophetstears"]
        assert not [
            o for o in state.pending_offers
            if o.player_id == "p1" and "Prophet" in o.label
        ]

        drawn = _tears_passive_setup(GameState(), pax_registry)
        drawn.players["p1"].exhausted_relics = ["prophetstears"]
        owned = set(drawn.players["p1"].technologies)
        free = next(
            t.id for t in technology.tech_pool(drawn, pax_registry, "p1").values()
            if t.id not in owned
            and sum(
                technology.missing_prerequisites(drawn, pax_registry, "p1", t).values()
            ) == 0
        )
        after = technology.research(drawn, pax_registry, "p1", free)
        offer = next(
            o for o in after.pending_offers
            if o.player_id == "p1" and "Prophet" in o.label
        )
        done = triggers.accept_offer(after, "p1", offer.id, {})
        assert len(done.players["p1"].private.action_cards) == 1
        assert done.players["p1"].exhausted_relics == ["prophetstears"]
    finally:
        rules_hooks.bind_registry(None)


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


# --- T-0383: C_relics relics ... nano-forge (PAX ruling points) ---------------------------------
# Every test below runs on the PAX content set (``pax_registry`` bound) and asserts the point
# through the real core path; an official-set proof alone would not cover a PAX point.


def _accept_label(state: GameState, player: str, label: str) -> GameState:
    for offer in state.pending_offers:
        if offer.player_id == player and label.lower() in offer.label.lower():
            return triggers.accept_offer(state, player, offer.id, {})
    return state


def _decline_all(state: GameState) -> GameState:
    guard = 0
    while state.pending_offers and guard < 20:
        guard += 1
        offer = state.pending_offers[0]
        state = triggers.decline_offer(state, offer.player_id, offer.id)
    return state


def _rolled_pax(
    pax_registry: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
    *,
    held: list[str],
    space_units: dict[str, dict[str, int]],
    dice: int,
    thalnos_dice: int | None = None,
) -> tuple[GameState, HexGrid]:
    """A PAX space combat rolled with fixed dice (both sides), before hits are assigned."""
    with bound_registry(pax_registry):
        return _rolled_pax_inner(
            pax_registry, monkeypatch, held=held, space_units=space_units,
            dice=dice, thalnos_dice=thalnos_dice,
        )


def _rolled_pax_inner(
    pax_registry: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
    *,
    held: list[str],
    space_units: dict[str, dict[str, int]],
    dice: int,
    thalnos_dice: int | None = None,
) -> tuple[GameState, HexGrid]:
    from src.core import battle

    state = _base_state(pax_registry)
    state.active_system = "000"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.systems["000"].space_units = space_units
    state.players["p1"].relics = list(held)
    grid = HexGrid()
    state = battle.start_combat(state, grid, pax_registry)
    if thalnos_dice is not None and state.pending_offers:
        state = _accept_component_offer(state, "p1", "relics:thalnos", {"dice": thalnos_dice})
    state = _decline_all(state)
    try:
        state = battle.resume_after_triggers(state, grid, pax_registry)
    except ValueError:
        pass
    try:
        state = battle.resolve_afb(state, grid, pax_registry)
    except ValueError:
        pass
    try:
        state = battle.resume_after_triggers(state, grid, pax_registry)
    except ValueError:
        pass
    monkeypatch.setattr(
        battle, "roll_dice", lambda st, count, sides=10: (st, [dice] * count)
    )
    return battle.roll_round(state, grid, pax_registry), grid


@pax_ruling("C_relics/relics/1")
def test_exhausted_relic_passive_works_but_exhaust_ability_is_blocked(
    pax_registry: StaticDataRegistry,
) -> None:
    """An exhausted Circlet still ignores anomalies (no exhaust needed); an exhausted Heart
    of Ixth gives no die adjustment (its ability needs the exhaust)."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["circletofthevoid", "heartofixth"]
    state.players["p1"].exhausted_relics = ["circletofthevoid", "heartofixth"]
    with bound_registry(pax_registry):
        assert rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_IGNORE_ANOMALIES_KEEP_RIFT, state, "p1"
        )
        assert rules_hooks.forbidden(rules_hooks.POINT_DIE_ADJUST, state, "p1") == frozenset()
        state.players["p1"].exhausted_relics = []
        assert "heartofixth" in rules_hooks.forbidden(
            rules_hooks.POINT_DIE_ADJUST, state, "p1"
        )


@pax_ruling("C_relics/relics/2")
def test_relic_unit_is_additional_and_not_produced(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Plenary Orbital deploys alongside a normal space dock (nothing is replaced) and
    neither relic unit can be produced like a normal unit of its type."""
    from src.core import production
    from src.core.production import ProductionOrder

    state = _base_state(pax_registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_plenaryorbital"]
    dock_planet, deploy_planet = _planets(state, "000")[:2]
    state.systems["000"].planet_units[dock_planet] = {"p1": {"spacedock": 1}}
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept_component_offer(
            state, "p1", "relics:absol_plenaryorbital", {"planet": deploy_planet}
        )
        units = state.systems["000"].planet_units
        assert units[dock_planet]["p1"]["spacedock"] == 1  # the normal dock stays
        assert units[deploy_planet]["p1"]["plenaryorbital"] == 1  # the relic unit is added
        for unit_type in ("plenaryorbital", "tyrantslament"):
            with pytest.raises(ValueError):
                production.validate_production(
                    state,
                    HexGrid(),
                    pax_registry,
                    "p1",
                    [ProductionOrder(unit_type, 1)],
                )


@pax_ruling("C_relics/dominus-orb/1")
def test_dominus_purge_does_not_extend_the_move(pax_registry: StaticDataRegistry) -> None:
    """Even after the purge, a ship without the +1 cannot reach a system two steps away."""
    state = _dominus_setup(_base_state(pax_registry), pax_registry)
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept_first(state, "p1", {})  # accept the purge offer
        assert "dominusorb" in state.decks.purged
        ok, _reason = movement.can_move(
            state, _dominus_grid(), pax_registry, "000", "dreadnought", "p1", boost=False
        )
        assert not ok  # move 1 still cannot cover the 2-system route


@pax_ruling("C_relics/dominus-orb/2")
def test_dominus_move_bonus_survives_the_purge(pax_registry: StaticDataRegistry) -> None:
    """The card is purged last: after accepting the purge, the +1 move still works."""
    state = _dominus_setup(_base_state(pax_registry), pax_registry)
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept_first(state, "p1", {})
        assert "dominusorb" in state.decks.purged
        assert _has_effect(state, "relics:dominusorb:move")
        ok, _reason = movement.can_move(
            state, _dominus_grid(), pax_registry, "000", "dreadnought", "p1", boost=True
        )
        assert ok


@pax_ruling("C_relics/dominus-orb/3")
def test_dominus_move_bonus_is_mandatory(pax_registry: StaticDataRegistry) -> None:
    """No "may": the +1 effect is in play from the activation itself; declining the purge
    offer does not decline the bonus."""
    state = _dominus_setup(_base_state(pax_registry), pax_registry)
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        # The mandatory +1 needs no offer: only the optional purge is offered.
        assert _has_effect(state, "relics:dominusorb:move")
        assert [o.label for o in state.pending_offers] == [
            "Dominus Orb: purge to move units out of systems with your command tokens"
        ]
        offer = state.pending_offers[0]
        state = triggers.decline_offer(state, "p1", offer.id)
        assert _has_effect(state, "relics:dominusorb:move")
        ok, _reason = movement.can_move(
            state, _dominus_grid(), pax_registry, "000", "dreadnought", "p1", boost=True
        )
        assert ok


@pax_ruling("C_relics/dominus-orb/4")
def test_dominus_move_bonus_applies_to_the_tyrant(pax_registry: StaticDataRegistry) -> None:
    """The +1 is a relic effect, so the Tyrant's Lament gains it over a 3-system route."""
    grid = HexGrid()
    for position, system_id in (("000", "18"), ("101", "20"), ("201", "27"), ("301", "28")):
        grid.place_system(position, system_id, anomalies=set())
    grid.build_edges()
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["dominusorb", "absol_tyrantslament"]
    state.systems = {
        "000": SystemState(
            position="000", system_id="18", space_units={"p1": {"tyrantslament": 1}}
        ),
        "101": SystemState(position="101", system_id="20"),
        "201": SystemState(position="201", system_id="27"),
        "301": SystemState(position="301", system_id="28"),
    }
    state.active_system = "301"
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        ok_boosted, _ = movement.can_move(
            state, grid, pax_registry, "000", "tyrantslament", "p1", boost=True
        )
        ok_plain, _ = movement.can_move(
            state, grid, pax_registry, "000", "tyrantslament", "p1", boost=False
        )
        assert ok_boosted and not ok_plain  # move 2 + the relic's +1 = the 3-system route


@pax_ruling("C_relics/dynamis-core/1")
def test_dynamis_purge_returns_excess_commodities(pax_registry: StaticDataRegistry) -> None:
    """After the purge the commodity value drops and the excess returns to the supply."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["dynamiscore"]
    state.players["p1"].commodities = 5  # above the printed value 3, legal while held
    with bound_registry(pax_registry):
        new_state, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "dynamiscore"
        )
    assert implemented
    assert new_state.players["p1"].commodities == 3
    assert "dynamiscore" in new_state.decks.purged


@pax_ruling("C_relics/dynamis-core/3")
def test_dynamis_pax_amount_uses_the_printed_value(pax_registry: StaticDataRegistry) -> None:
    """The purge is the cost and the amount is read from the printed value (3): PAX gains
    2 x 3 = 6 trade goods, not the passive-boosted value, whatever the order."""
    from src.core import economy

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["dynamiscore"]
    state.players["p1"].commodities = 5
    with bound_registry(pax_registry):
        assert economy.commodity_value(state, "p1") == 5  # printed 3 + the card's +2
        new_state, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "dynamiscore"
        )
    assert implemented
    assert new_state.players["p1"].trade_goods == 6  # double the PRINTED value
    assert new_state.players["p1"].commodities == 3  # excess returned after the purge


@pax_ruling("C_relics/dynamis-core/2")
def test_neuraloop_purging_dynamis_returns_excess(
    pax_registry: StaticDataRegistry,
) -> None:
    """Neuraloop purging Dynamis Core has the same loss effect: excess commodities go back."""
    from src.core.hooks import relics_events
    from src.core.objectives import deck_card_ids as _deck_ids

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["dynamiscore", "neuraloop"]
    state.players["p1"].commodities = 5
    deck = _deck_ids(pax_registry, "public_stage_1_objective")
    state.objectives.revealed = [deck[0]]
    state.objectives.stage1_deck = [deck[1]]
    state.objectives.stage2_deck = []
    state.decks.secret_objective_deck = []
    with bound_registry(pax_registry):
        relics_events.neuraloop(
            state,
            "p1",
            {"objective": deck[0], "params": {"relic": "relic:dynamiscore"}},
        )
    assert state.players["p1"].commodities == 3
    assert "dynamiscore" in state.decks.purged


@pax_ruling("C_relics/heart-of-ixth/1")
def test_heart_d10_zero_side_is_ten(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A rolled 10 (the "0" side) sits at the top of the 1-10 range: +1 is refused, -1 works."""
    from src.core import battle_rerolls

    state, grid = _rolled_pax(
        pax_registry,
        monkeypatch,
        held=["heartofixth"],
        space_units={"p1": {"carrier": 2}, "p2": {"carrier": 2}},
        dice=10,
    )
    with bound_registry(pax_registry):
        assert state.active_combat is not None
        assert state.active_combat.rolls["p2"][0]["dice"][0] == 10
        with pytest.raises(ValueError, match="between 1 and 10"):
            battle_rerolls.adjust_die_with_relic(
                state, grid, pax_registry, "p1", target="p2", entry_index=0, die_index=0, delta=1
            )
        adjusted = battle_rerolls.adjust_die_with_relic(
            state, grid, pax_registry, "p1", target="p2", entry_index=0, die_index=0, delta=-1
        )
    assert adjusted.active_combat is not None
    assert adjusted.active_combat.rolls["p2"][0]["dice"][0] == 9


@pax_ruling("C_relics/heart-of-ixth/2")
def test_heart_end_of_turn_ready_allows_a_second_use(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The PAX end-of-turn ready makes the card usable again in the same game round."""
    from src.core import battle_rerolls

    state, grid = _rolled_pax(
        pax_registry,
        monkeypatch,
        held=["heartofixth"],
        space_units={"p1": {"carrier": 2}, "p2": {"carrier": 2}},
        dice=10,
    )
    with bound_registry(pax_registry):
        first = battle_rerolls.adjust_die_with_relic(
            state, grid, pax_registry, "p1", target="p2", entry_index=0, die_index=0, delta=-1
        )
        assert first.players["p1"].exhausted_relics == ["heartofixth"]
        _fire(first, GameEvent.TURN, Moment.END, "p1")
        assert first.players["p1"].exhausted_relics == []  # readied at the end of the turn
        second = battle_rerolls.adjust_die_with_relic(
            first, grid, pax_registry, "p1", target="p2", entry_index=0, die_index=1, delta=-1
        )
    assert second.active_combat is not None
    assert second.active_combat.rolls["p2"][0]["dice"] == [9, 9]
    assert second.players["p1"].exhausted_relics == ["heartofixth"]


@pax_ruling("C_relics/heart-of-ixth/3")
def test_heart_adjusts_opponent_and_thalnos_dice(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """"After any die is rolled": the opponent's combat die and a Crown of Thalnos die."""
    from src.core import battle_rerolls

    # Opponent's combat roll (also the mechanics heart-of-ixth/1 relies on).
    state, grid = _rolled_pax(
        pax_registry,
        monkeypatch,
        held=["heartofixth"],
        space_units={"p1": {"carrier": 2}, "p2": {"carrier": 2}},
        dice=10,
    )
    with bound_registry(pax_registry):
        adjusted = battle_rerolls.adjust_die_with_relic(
            state, grid, pax_registry, "p1", target="p2", entry_index=0, die_index=0, delta=-1
        )
    assert adjusted.active_combat is not None
    assert adjusted.active_combat.rolls["p2"][0]["dice"][0] == 9

    # A die rolled on The Crown of Thalnos (PAX placement).
    state, grid = _rolled_pax(
        pax_registry,
        monkeypatch,
        held=["thalnos", "heartofixth"],
        space_units={"p1": {"carrier": 1}, "p2": {"cruiser": 1}},
        dice=6,
        thalnos_dice=1,
    )
    with bound_registry(pax_registry):
        assert state.active_combat is not None
        rolls = state.active_combat.rolls["p1"]
        crown_index = next(i for i, entry in enumerate(rolls) if entry.get("crownDice"))
        adjusted = battle_rerolls.adjust_die_with_relic(
            state, grid, pax_registry, "p1",
            target="p1", entry_index=crown_index, die_index=0, delta=-1,
        )
    assert adjusted.active_combat is not None
    entry = adjusted.active_combat.rolls["p1"][crown_index]
    assert entry["dice"] == [5]  # the rolled 6, minus 1
    assert "heartofixth" in adjusted.players["p1"].exhausted_relics


@pax_ruling("C_relics/heart-of-ixth/4")
def test_heart_may_adjust_a_tyrant_roll(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A relic is neither the owner's faction ability nor a technology: the +/-1 may be
    applied to a Tyrant's Lament roll."""
    from src.core import battle_rerolls

    state, grid = _rolled_pax(
        pax_registry,
        monkeypatch,
        held=["absol_tyrantslament", "heartofixth"],
        space_units={"p1": {"tyrantslament": 1}, "p2": {"cruiser": 1}},
        dice=5,
    )
    with bound_registry(pax_registry):
        assert state.active_combat is not None
        assert state.active_combat.rolls["p1"][0]["baseType"] == "tyrantslament"
        adjusted = battle_rerolls.adjust_die_with_relic(
            state, grid, pax_registry, "p1", target="p1", entry_index=0, die_index=0, delta=1
        )
    assert adjusted.active_combat is not None
    assert adjusted.active_combat.rolls["p1"][0]["dice"][0] == 6


@pax_ruling("C_relics/jr-xs455-o/1")
def test_jr_is_an_agent_ssruu_and_tcs(pax_registry: StaticDataRegistry) -> None:
    """PAX JR-XS455-O is an agent: Ssruu (Yssaril) copies it, using the copy exhausts Ssruu
    (not the relic), and Temporal Command Suite readies Ssruu."""
    from src.core import leaders
    from src.core.hooks.factions import nomad, yssaril

    state = _jr_setup(_base_state(pax_registry), pax_registry)
    state.players["p1"].faction = "yssaril"
    state.players["p1"].leader_states = {}
    state.players["p1"].relics = []  # _jr_setup gives p1 the relic; the copy needs it absent
    titan = "titanprototype"
    state.players["p2"].relics = [titan]
    state.players["p2"].exhausted_relics = [titan]  # even exhausted, Ssruu may copy it
    state.players["p2"].technologies.append(nomad.TCS)
    with bound_registry(pax_registry):
        assert relic_actions.is_agent_relic(titan) is True
        assert relic_actions.relic_proxies(state, "p1") == {titan: yssaril.AGENT}
        planet = _jr_target(state)
        after, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", titan,
            {"planet": planet, f"answer_{planet}": "decline"},
        )
        assert implemented
        assert after.players["p1"].leader_states[yssaril.AGENT] == leaders.EXHAUSTED
        assert after.players["p2"].relics == [titan]  # the relic itself is untouched
        readied = _accept_label(after, "p2", "Temporal Command Suite")
        assert leaders.is_ready(readied, pax_registry, "p1", yssaril.AGENT)


@pax_ruling("C_relics/jr-xs455-o/2")
def test_jr_pax_offers_only_controlled_planets_and_controller_decides(
    pax_registry: StaticDataRegistry,
) -> None:
    """The PAX form offers only planets with a controller; that controller's decline pays
    the controller, not the relic's owner."""
    state = _jr_setup(_base_state(pax_registry), pax_registry)
    free_planet = pax_registry.systems["20"].planets[0]
    state.systems["002"] = SystemState(position="002", system_id="20")
    assert free_planet not in state.systems["002"].planet_owners
    planet = _jr_target(state)
    with bound_registry(pax_registry):
        form = relic_actions.form(state, pax_registry, "p1", "titanprototype")
        offered = [o["value"] for o in form["inputs"][0]["options"]]
        assert planet in offered and free_planet not in offered
        after, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "titanprototype",
            {"planet": planet, f"answer_{planet}": "decline"},
        )
    assert implemented
    assert after.players["p2"].trade_goods == 2  # controller gains (pds + space dock)
    assert after.players["p1"].trade_goods == 0  # the owner gains nothing


@pax_ruling("C_relics/jr-xs455-o/3")
def test_jr_cannot_place_the_plenary(pax_registry: StaticDataRegistry) -> None:
    """A Deploy placement comes from reinforcements; the Plenary Orbital (its own DEPLOY)
    is never among JR's structure answers."""
    state = _jr_setup(_base_state(pax_registry), pax_registry)
    planet = _jr_target(state)
    with bound_registry(pax_registry):
        form = relic_actions.form(state, pax_registry, "p1", "titanprototype")
        answers = {
            inp["key"]: [o["value"] for o in inp["options"]]
            for inp in form["inputs"]
            if inp["key"].startswith("answer_")
        }
        assert all("plenaryorbital" not in values for values in answers.values())
        with pytest.raises(ValueError):
            relic_cards.play_relic(
                state, pax_registry, "p1", "titanprototype",
                {"planet": planet, f"answer_{planet}": "plenaryorbital"},
            )


@pax_ruling("C_relics/jr-xs455-o/4")
def test_jr_decline_counts_the_plenary_as_a_structure(
    pax_registry: StaticDataRegistry,
) -> None:
    """"1 trade good for each structure" counts the Plenary Orbital on the planet."""
    state = _jr_setup(_base_state(pax_registry), pax_registry)
    planet = _jr_target(state)
    state.systems["001"].planet_units[planet] = {
        "p2": {"pds": 1, "spacedock": 1, "plenaryorbital": 1}
    }
    state.players["p2"].relics = ["absol_plenaryorbital"]
    with bound_registry(pax_registry):
        after, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "titanprototype",
            {"planet": planet, f"answer_{planet}": "decline"},
        )
    assert implemented
    assert after.players["p2"].trade_goods == 3  # pds + space dock + Plenary Orbital


@pax_ruling("C_relics/lightrail-ordnance/1")
def test_lightrail_pax_fires_in_offense_and_defense(pax_registry: StaticDataRegistry) -> None:
    """The granted Space Cannon is usable in both steps: offense (system shooters) and
    defense (zone shooters on the dock's planet)."""
    from src.core import space_cannon

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["lightrailordnance"]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"spacedock": 1}}
    with bound_registry(pax_registry):
        offense = space_cannon._system_shooters(state, pax_registry, "p1", "000")  # noqa: SLF001
        defense = space_cannon.zone_shooters(state, pax_registry, "p1", "000", planet)
    for shooters in (offense, defense):
        granted = [s for s in shooters if s.base_type == "spacedock"]
        assert granted and granted[0].hits_on == 5 and granted[0].dice_per_unit == 2
        assert granted[0].deep  # may fire against adjacent systems


@pax_ruling("C_relics/lightrail-ordnance/2")
def test_lightrail_grant_includes_the_plenary(pax_registry: StaticDataRegistry) -> None:
    """"Your space docks" includes the Plenary Orbital (countsAs spacedock): it gains
    SPACE CANNON 5 (x2), deep, in offense and defense."""
    from src.core import space_cannon

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["lightrailordnance", "absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    with bound_registry(pax_registry):
        offense = space_cannon._system_shooters(state, pax_registry, "p1", "000")  # noqa: SLF001
        defense = space_cannon.zone_shooters(state, pax_registry, "p1", "000", planet)
    for shooters in (offense, defense):
        granted = [s for s in shooters if s.base_type == "plenaryorbital"]
        assert granted and granted[0].hits_on == 5 and granted[0].dice_per_unit == 2
        assert granted[0].deep  # usable against ships adjacent to its system


@pax_ruling("C_relics/lightrail-ordnance/3")
def test_lightrail_purge_destroys_plenary_and_all_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    """The purge is the owner's own relic: it destroys the Plenary (and purges its card)
    and every ship in the system, Tyrant's Lament included."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = [
        "lightrailordnance",
        "absol_plenaryorbital",
        "absol_tyrantslament",
    ]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1, "infantry": 1}}
    state.systems["000"].space_units = {
        "p1": {"cruiser": 1, "tyrantslament": 1},
        "p2": {"destroyer": 1},
    }
    with bound_registry(pax_registry):
        relic_actions.run_any_time_effect(
            state, pax_registry, "p1", "lightrailordnance",
            {"dock": f"000|{planet}|plenaryorbital"},
        )
    assert not state.systems["000"].planet_units[planet].get("p1", {}).get("plenaryorbital")
    assert state.systems["000"].space_units == {}  # every ship, Tyrant's Lament included
    assert "lightrailordnance" in state.decks.purged
    assert "absol_plenaryorbital" in state.decks.purged  # the dock's card goes with it
    assert "absol_tyrantslament" in state.decks.purged


@pax_ruling("C_relics/luxarch-treatise/1")
def test_luxarch_activates_a_system_with_an_own_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """The exhaust clause is an exception to the ban on activating your own-token system."""
    from src.core import tactical

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_luxarchtreatise"]
    state.systems["000"].command_tokens = ["p1"]
    with bound_registry(pax_registry):
        after = tactical.activate_system(state, HexGrid(), "000")
    assert after.active_system == "000"


@pax_ruling("C_relics/luxarch-treatise/2")
def test_luxarch_activation_returns_the_token_to_reinforcements(
    pax_registry: StaticDataRegistry,
) -> None:
    """The activation spends a tactics-pool token, returned to reinforcements instead of
    being placed in the system."""
    from src.core import tactical

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_luxarchtreatise"]
    state.systems["000"].command_tokens = ["p1"]
    state.players["p1"].tactical_cc = 2
    state.players["p1"].cc_reinf = 3
    with bound_registry(pax_registry):
        after = tactical.activate_system(state, HexGrid(), "000")
    assert after.players["p1"].tactical_cc == 1  # spent from the tactics pool
    assert after.players["p1"].cc_reinf == 4  # returned to reinforcements
    assert after.systems["000"].command_tokens == ["p1"]  # no second token placed
    assert "absol_luxarchtreatise" in after.players["p1"].exhausted_relics


def _luxarch_placed_state(pax_registry: StaticDataRegistry) -> GameState:
    state = _base_state(pax_registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_luxarchtreatise"]
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        return _accept_component_offer(state, "p1", "relics:absol_luxarchtreatise", {})


@pax_ruling("C_relics/luxarch-treatise/3")
def test_luxarch_fleet_exemption_ends_with_the_action(
    pax_registry: StaticDataRegistry,
) -> None:
    """The fleet-pool exemption lasts only for that action: at its end the card is purged,
    the limit applies again and the excess ships must be removed."""
    from src.core import fleet_pool, limits

    state = _luxarch_placed_state(pax_registry)
    state.systems["000"].space_units = {"p1": {"cruiser": 3}}
    state.players["p1"].fleet_cc = 1
    with bound_registry(pax_registry):
        assert rules_hooks.permits(rules_hooks.POINT_FLEET_POOL_UNLIMITED, state, "p1")
        triggers.fire(state, GameEvent.TACTICAL_ACTION, Moment.END, ctx={"player": "p1"})
        assert "absol_luxarchtreatise" in state.decks.purged
        assert not rules_hooks.permits(rules_hooks.POINT_FLEET_POOL_UNLIMITED, state, "p1")
        state = limits.enforce_limits(state, pax_registry)
        assert state.pending_window is not None
        assert state.pending_window.current_responder == "p1"
        after = fleet_pool.resolve_fleet_pool(state, pax_registry, "p1", {"cruiser": 2})
    assert after.systems["000"].space_units["p1"]["cruiser"] == 1


@pax_ruling("C_relics/luxarch-treatise/4")
def test_luxarch_combat_bonus_applies_to_the_tyrant(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The +2 is a relic effect: Tyrant's Lament rolls (3 on) hit with the bonus."""
    from src.core import battle

    state = _base_state(pax_registry)
    state.active_system = "000"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.systems["000"].space_units = {"p1": {"tyrantslament": 1}, "p2": {"cruiser": 1}}
    state.players["p1"].relics = ["absol_tyrantslament", "absol_luxarchtreatise"]
    grid = HexGrid()
    with bound_registry(pax_registry):
        state = battle.start_combat(state, grid, pax_registry)
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept_component_offer(state, "p1", "relics:absol_luxarchtreatise", {})
        assert _has_effect(state, "relics:absol_luxarchtreatise:combat")
        state = _decline_all(state)
        try:
            state = battle.resume_after_triggers(state, grid, pax_registry)
        except ValueError:
            pass
        try:
            state = battle.resolve_afb(state, grid, pax_registry)
        except ValueError:
            pass
        try:
            state = battle.resume_after_triggers(state, grid, pax_registry)
        except ValueError:
            pass
        monkeypatch.setattr(
            battle, "roll_dice", lambda st, count, sides=10: (st, [3] * count)
        )
        state = battle.roll_round(state, grid, pax_registry)
    assert state.active_combat is not None
    entry = next(e for e in state.active_combat.rolls["p1"] if e["baseType"] == "tyrantslament")
    assert entry["modifier"] == 2 and entry["hits"] == 3  # dice 3 + 2 >= hitsOn 5


@pax_ruling("C_relics/luxarch-treatise/5")
def test_luxarch_placed_next_to_board_is_out_of_play(
    pax_registry: StaticDataRegistry,
) -> None:
    """Placed next to the board the card leaves play: Neuraloop cannot purge it, and the
    end-of-action purge takes it from placed_relics."""
    from src.core.hooks import relics_events

    state = _luxarch_placed_state(pax_registry)
    assert state.players["p1"].relics == []
    assert state.players["p1"].placed_relics == ["absol_luxarchtreatise"]
    state.players["p1"].relics = ["neuraloop"]
    with bound_registry(pax_registry):
        inputs = relics_events.neuraloop_inputs(state, pax_registry, "p1", {})
        options = [o["value"] for o in inputs[0]["options"]]
        assert "relic:absol_luxarchtreatise" not in options
        triggers.fire(state, GameEvent.TACTICAL_ACTION, Moment.END, ctx={"player": "p1"})
    assert "absol_luxarchtreatise" in state.decks.purged
    assert state.players["p1"].placed_relics == []


def _maw_offer_state(pax_registry: StaticDataRegistry) -> GameState:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["mawofworlds"]
    state.players["p1"].technologies = ["amd"]
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "agenda"})
    assert state.pending_offers, "the Maw agenda-phase offer did not fire"
    return state


@pax_ruling("C_relics/maw-of-worlds/1", "C_relics/maw-of-worlds/5")
def test_maw_grants_without_prereqs_for_exactly_prereq_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """Prerequisites are the price, not a check: Fighter II (2 prerequisites the player
    does not meet) is granted for exactly 2 exhausted planets, and refused for 1."""
    from src.core import technology

    tech_id = "ff2"  # BIOTIC + PROPULSION prerequisites; p1 owns neither colour of tech
    state = _maw_offer_state(pax_registry)
    with bound_registry(pax_registry):
        pool = technology.tech_pool(state, pax_registry, "p1")
        assert sum(technology.prerequisites(pool[tech_id]).values()) == 2
        assert not technology.plan_with_skips(state, pax_registry, "p1", tech_id, [])
        assert len(_planets(state, "000")) == 2  # both ready planets are the price
        with pytest.raises(ValueError, match="exactly as many prerequisites"):
            _accept_component_offer(
                state.clone(), "p1", "relics:mawofworlds",
                {"planets": _planets(state, "000")[:1], "technology": tech_id},
            )
        after = _accept_component_offer(
            state, "p1", "relics:mawofworlds",
            {"planets": _planets(state, "000"), "technology": tech_id},
        )
    assert tech_id in after.players["p1"].technologies
    assert set(_planets(after, "000")) <= set(after.players["p1"].exhausted_planets)


@pax_ruling("C_relics/maw-of-worlds/2")
def test_maw_exhausted_planets_ready_at_agenda_end(pax_registry: StaticDataRegistry) -> None:
    """The planets exhausted for the Maw purge are readied at the end of the agenda phase."""
    from src.core import agenda_phase

    state = _maw_offer_state(pax_registry)
    with bound_registry(pax_registry):
        after = _accept_component_offer(
            state, "p1", "relics:mawofworlds",
            {"planets": _planets(state, "000"), "technology": "ff2"},
        )
        assert after.players["p1"].exhausted_planets
        agenda_phase._ready_all_planets(after)  # noqa: SLF001 - the agenda-end ready step
    assert after.players["p1"].exhausted_planets == []


@pax_ruling("C_relics/maw-of-worlds/3")
def test_maw_cannot_stand_in_for_an_exhausted_card(pax_registry: StaticDataRegistry) -> None:
    """The other card must be ready and able to be exhausted: an already-exhausted
    technology announces nothing, and an exhausted Maw offers no swap."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["mawofworlds"]
    state.players["p1"].technologies = ["amd"]
    with bound_registry(pax_registry):
        state.players["p1"].exhausted_technologies = ["amd"]  # already exhausted
        exhaust.exhaust_technology(state, "p1", "amd")  # no new exhaustion happens
        assert state.pending_offers == []
        assert "mawofworlds" not in state.players["p1"].exhausted_relics
        # Maw itself exhausted: exhausting a ready technology offers no swap.
        state.players["p1"].exhausted_technologies = []
        state.players["p1"].exhausted_relics = ["mawofworlds"]
        exhaust.exhaust_technology(state, "p1", "amd")
        assert state.pending_offers == []
        assert state.players["p1"].exhausted_technologies == ["amd"]


@pax_ruling("C_relics/maw-of-worlds/4")
def test_maw_swap_pays_first_then_offers(pax_registry: StaticDataRegistry) -> None:
    """The engine exhausts (announces) the technology first; accepting the offer readies
    it again and exhausts Maw instead."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["mawofworlds"]
    state.players["p1"].technologies = ["amd"]
    with bound_registry(pax_registry):
        exhaust.exhaust_technology(state, "p1", "amd")
        assert state.players["p1"].exhausted_technologies == ["amd"]  # cost paid first
        labels = [o.label for o in state.pending_offers]
        assert labels == ["Maw of Worlds: exhaust this card instead"]
        after = _accept_component_offer(state, "p1", "relics:mawofworlds", {})
    assert after.players["p1"].exhausted_technologies == []
    assert after.players["p1"].exhausted_relics == ["mawofworlds"]


@pax_ruling("C_relics/maw-of-worlds/6")
def test_maw_does_not_exhaust_the_triad(pax_registry: StaticDataRegistry) -> None:
    """The Triad is not a planet: it is never among the planets Maw may exhaust."""
    state = _maw_offer_state(pax_registry)
    state.players["p1"].relics = ["mawofworlds", "thetriad"]
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "agenda"})
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        inputs = hook.inputs(state, pax_registry, "p1", offer.ctx)
        planet_options = [o["value"] for o in inputs[0]["options"]]
        assert "relic:thetriad" not in planet_options
        after = _accept_component_offer(
            state, "p1", "relics:mawofworlds",
            {"planets": _planets(state, "000"), "technology": "ff2"},
        )
    assert "thetriad" not in after.players["p1"].exhausted_relics
    assert "relic:thetriad" not in after.players["p1"].exhausted_planets


def _nano_planet(pax_registry: StaticDataRegistry, state: GameState) -> str:
    return relics_actions.nanoforge_planets(state, pax_registry, "p1")[0]


@pax_ruling("C_relics/nano-forge/1")
def test_nano_planet_is_legendary_for_objectives_shard_and_winnu(
    pax_registry: StaticDataRegistry,
) -> None:
    """The attached planet is legendary for Make History, for the Shard transfer and for
    the Winnu commander's combat bonus system."""
    from src.core import control, leaders, objective_progress
    from src.core.planet_stats import is_legendary
    from src.core.state_grid import grid_from_state

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["nanoforge", "shard"]
    state.players["p1"].victory_points = 1
    # A non-home planet in its own system: the PAX Make History never counts home systems.
    free_planet = pax_registry.systems["20"].planets[0]
    state.systems["002"] = SystemState(
        position="002",
        system_id="20",
        planet_owners={free_planet: "p1"},
        planet_units={free_planet: {"p1": {"infantry": 1}}},
    )
    state.players["p1"].controlled_planets.append(free_planet)
    planet = free_planet
    assert planet in relics_actions.nanoforge_planets(state, pax_registry, "p1")
    with bound_registry(pax_registry):
        before = objective_progress.progress(
            state, pax_registry, grid_from_state(state, pax_registry), "p1", "make_history"
        )
        after = relic_cards.play_relic(
            state, pax_registry, "p1", "nanoforge", {"planet": planet}
        )[0]
        assert is_legendary(after, pax_registry, planet)
        gained = objective_progress.progress(
            after, pax_registry, grid_from_state(after, pax_registry), "p1", "make_history"
        )
        assert before is not None and gained is not None and gained > before
        # Winnu commander: +2 in a system with a legendary planet (not home, not Mecatol).
        winnu_state = after.clone()
        winnu_state.players["p1"].faction = "winnu"
        winnu_state.players["p1"].home_position = "001"
        winnu_state.players["p1"].leader_states = {"winnucommander": leaders.UNLOCKED}
        assert (
            rules_hooks.modify(
                rules_hooks.POINT_COMBAT_ROLL_MODIFIER, winnu_state, "p1", 0,
                {"position": "002", "kind": "space"},
            )
            == 2
        )
        # Shard transfer: another player gaining the Nano-Forge planet takes the Shard.
        control.set_planet_control(after, "002", planet, "p2", pax_registry)
        assert after.players["p2"].relics == ["shard"]
        assert after.players["p1"].victory_points == 0
        assert after.players["p2"].victory_points == 1


@pax_ruling("C_relics/nano-forge/2")
def test_neuraloop_may_purge_the_attached_nanoforge(pax_registry: StaticDataRegistry) -> None:
    """Neuraloop may purge the attached Nano-Forge: the planet loses +2/+2 and legendary."""
    from src.core.hooks import relics_events
    from src.core.objectives import deck_card_ids as _deck_ids
    from src.core.planet_stats import is_legendary, planet_stats

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["neuraloop"]
    planet = _planets(state, "000")[0]
    state.planet_attachments[planet] = ["nanoforge"]
    deck = _deck_ids(pax_registry, "public_stage_1_objective")
    state.objectives.revealed = [deck[0]]
    state.objectives.stage1_deck = [deck[1]]
    state.objectives.stage2_deck = []
    state.decks.secret_objective_deck = []
    with bound_registry(pax_registry):
        before = planet_stats(state, pax_registry, planet)
        assert before is not None and is_legendary(state, pax_registry, planet)
        inputs = relics_events.neuraloop_inputs(state, pax_registry, "p1", {})
        offered = [o["value"] for o in inputs[0]["options"]]
        assert f"attached:{planet}" in offered
        relics_events.neuraloop(
            state, "p1", {"objective": deck[0], "params": {"relic": f"attached:{planet}"}}
        )
        after = planet_stats(state, pax_registry, planet)
    assert after is not None
    assert after.resources == before.resources - 2 and after.influence == before.influence - 2
    assert not is_legendary(state, pax_registry, planet)
    assert "nanoforge" in state.decks.purged


@pax_ruling("C_relics/nano-forge/3")
def test_triad_cannot_be_attached(pax_registry: StaticDataRegistry) -> None:
    """The Triad is not a planet, so Nano-Forge can never attach to it."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["nanoforge", "thetriad"]
    with bound_registry(pax_registry):
        assert "relic:thetriad" not in relics_actions.nanoforge_planets(state, pax_registry, "p1")
        with pytest.raises(ValueError):
            relic_cards.play_relic(
                state, pax_registry, "p1", "nanoforge", {"planet": "relic:thetriad"}
            )


@pax_ruling("C_relics/nano-forge/4")
def test_nanoforge_corresponding_card_is_printed_on_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """RECONSTRUCTION MATRIX is printed on the Nano-Forge card itself: attaching creates
    no separate legendary ability card (no planet hook source appears)."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["nanoforge"]
    planet = _nano_planet(pax_registry, state)
    with bound_registry(pax_registry):
        card = relic_actions.relic_def(pax_registry, "nanoforge")
        assert "RECONSTRUCTION MATRIX" in (card.texts.get("text") or "")
        after, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "nanoforge", {"planet": planet}
        )
        assert implemented
        assert after.planet_attachments[planet] == ["nanoforge"]
        assert rules_hooks.HookSource(
            rules_hooks.SOURCE_PLANET, planet
        ) not in rules_hooks.owned_sources(after, "p1")


@pax_ruling("C_relics/nano-forge/5")
def test_stellar_converter_may_destroy_a_nano_planet_without_transfer(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Stellar Converter may target legendary planets: a Nano-Forge planet holding a
    Shard-leadership is destroyed, and the Shard does not transfer (no control gained)."""
    from src.core.hooks import card_targets_economy as targets
    from src.core.legendary_planets import MECATOL_PLANETS

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["stellarconverter"]
    homes = targets.home_planet_ids(state, pax_registry)
    target: tuple[str, str] | None = None
    for system_id, system in pax_registry.systems.items():
        for planet in system.planets:
            if planet not in homes and planet not in MECATOL_PLANETS and len(system.planets) == 1:
                target = (system_id, planet)
                break
        if target is not None:
            break
    assert target is not None
    _system_id, planet = target
    state.systems["002"] = SystemState(position="002", system_id=_system_id)
    state.systems["002"].planet_owners[planet] = "p2"
    state.systems["002"].space_units["p1"] = {"dreadnought": 1}  # BOMBARDMENT, same system
    state.systems["002"].planet_units[planet] = {"p2": {"infantry": 1}}
    state.planet_attachments[planet] = ["nanoforge"]  # legendary via the attachment
    state.players["p2"].relics = ["shard"]
    state.players["p2"].victory_points = 1
    with bound_registry(pax_registry):
        after, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "stellarconverter", {"planet": planet}
        )
    assert implemented
    assert planet in after.systems["002"].destroyed_planets
    assert after.players["p2"].relics == ["shard"]  # no transfer on destruction
    assert after.players["p1"].victory_points == 0
    assert after.players["p2"].victory_points == 1


@pax_ruling("C_relics/nano-forge/6")
def test_reconstruction_exhausts_the_relic_not_the_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """RECONSTRUCTION MATRIX (through a real attach): exhausting the planet offers the
    ready; accepting exhausts the Nano-Forge card, readies the planet, and the card
    readies again in the status phase with the other relics."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["nanoforge"]
    planet = _nano_planet(pax_registry, state)
    with bound_registry(pax_registry):
        state, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "nanoforge", {"planet": planet}
        )
        assert implemented
        assert state.players["p1"].relics == []  # detached: the card lives on the planet
        exhaust.exhaust_planets(state, "p1", [planet])
        assert planet in state.players["p1"].exhausted_planets
        assert state.pending_offers, "RECONSTRUCTION MATRIX was not offered"
        state = _accept_component_offer(state, "p1", "relics:nanoforge", {"planet": planet})
        assert planet not in state.players["p1"].exhausted_planets  # planet readied
        assert "nanoforge" in state.players["p1"].exhausted_relics  # the CARD is exhausted
        exhaust.ready_all_relics(state, "p1")  # the status-phase ready step
    assert state.players["p1"].exhausted_relics == []
