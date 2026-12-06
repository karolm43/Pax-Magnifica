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
    relic_actions,
    relic_cards,
    relics,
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
from src.core.objectives import deck_card_ids
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxGame, run_pax_case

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


def _freelancers_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="explores:frln1",
        setup=_freelancers_setup,
        act=_freelancers_act,
        label="exploration:resolve:produce",
        expect_official=lambda run: _check(
            run.after.production_grant is not None
            and run.after.production_grant.cost_delta == 0.0,
            "official Freelancers: no cost reduction",
        ),
        expect_pax=lambda run: _check(
            run.after.production_grant is not None
            and run.after.production_grant.cost_delta == -1.0,
            "PAX Freelancers: cost reduced by 1",
        ),
        outcome=lambda run: (
            run.after.production_grant.cost_delta if run.after.production_grant else None
        ),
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
        return _accept_first(game.state, "p1", {"cards": [card]})
    return game.state


def _codex_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:codex",
        setup=_codex_setup,
        act=_codex_act,
        label="turn:pass",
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


def _dominus_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["dominusorb"]
    state.systems["000"].space_units["p1"] = {"cruiser": 1}
    return state


def _dominus_act(game: PaxGame) -> GameState:
    _fire(game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
    return game.state


def _dominus_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:dominusorb",
        setup=_dominus_setup,
        act=_dominus_act,
        label="tactical:activate:000",
        expect_official=lambda run: _check(
            not _has_effect(run.after, "relics:dominusorb:move"),
            "official Dominus Orb: no +1 move clause",
        ),
        expect_pax=lambda run: _check(
            _has_effect(run.after, "relics:dominusorb:move"),
            "PAX Dominus Orb: +1 move effect after activation",
        ),
        outcome=lambda run: _has_effect(run.after, "relics:dominusorb:move"),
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


def _emphidia_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:emphidia",
        setup=_emphidia_setup,
        act=_emphidia_act,
        label="tactical:activate:000",
        expect_official=lambda run: _check(
            "emphidia" in run.after.players["p1"].exhausted_relics,
            "official Emphidia: exhausts to explore",
        ),
        expect_pax=lambda run: _check(
            "emphidia" not in run.after.players["p1"].exhausted_relics,
            "PAX Emphidia: explores without exhausting",
        ),
        outcome=lambda run: "emphidia" in run.after.players["p1"].exhausted_relics,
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


# --- The Prophet's Tears ----------------------------------------------------------------------


def _tears_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["prophetstears"]
    return state


def _tears_act(game: PaxGame) -> GameState:
    if not relic_actions.is_action_relic(game.registry, "prophetstears"):
        return game.state  # official text has no ACTION
    techs = [
        tech.id
        for tech in technology.tech_pool(game.state, game.registry, "p1").values()
        if tech.id not in game.state.players["p1"].technologies
    ][:2]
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


@pytest.mark.parametrize("card", sorted(CASES))
def test_each_card(
    card: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    run_pax_case(CASES[card](), official=registry, pax=pax_registry)
