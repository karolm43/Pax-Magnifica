"""Legendarne planety (RULES.md 60): karty zdolności, oferty, ACTION Avernus, dary Custodia Vigilia.

Plus przejęcie planety w The Fracture dające relikt (RULES.md 50) także bez jawnego rejestru.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

import pytest

from src.api.demo_map import build_demo_grid
from src.core import (
    board_graph,
    command_tokens,
    component_action,
    control,
    exhaust,
    legendary_planets,
    planet_abilities,
    production,
    rules_hooks,
    space_cannon,
    status_phase,
    triggers,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, PendingOffer, Phase, PlayerState, SystemState
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state, sync_layers
from src.core.unit_catalog import is_space_unit
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True, scope="module")
def _grid(registry: StaticDataRegistry) -> Iterator[None]:
    grid = build_demo_grid(registry)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid)
    yield
    board_graph.bind_grid_provider(previous)


def _state(registry: StaticDataRegistry, *, owned: tuple[str, ...] = ()) -> GameState:
    """p1 (aktywny, kontroluje planety ``owned`` w systemie 101) i p2; talie niepuste."""
    grid = build_demo_grid(registry)
    systems = {
        pos: SystemState(position=pos, system_id=grid.system_id_at(pos))
        for pos in sorted(grid.positions)
    }
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", home_position="103",
                commodities=2, commodity_value=3, tactical_cc=3, fleet_cc=3, strategic_cc=2,
                cc_reinf=4,
            ),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="arborec", home_position="105",
                commodity_value=2, cc_reinf=4,
            ),
        },
        systems=systems,
    )
    state.decks.action_card_deck = ["a1", "a2", "a3"]
    for planet in owned:
        systems["101"].planet_owners[planet] = "p1"
        state.players["p1"].controlled_planets.append(planet)
    return state


def _end_turn_offer(state: GameState, player: str = "p1") -> str:
    triggers.fire(state, GameEvent.TURN, Moment.END, subject=player, ctx={"player": player})
    assert len(state.pending_offers) == 1
    return state.pending_offers[0].id


def _offer_inputs(
    state: GameState, offer_id: str, registry: StaticDataRegistry
) -> list[dict[str, Any]]:
    """The inputs the engine validates the answer against (T-0862 shape checks)."""
    offer = next(o for o in state.pending_offers if o.id == offer_id)
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    return hook.inputs(state, registry, offer.player_id, offer.ctx)


def _pass_offer(state: GameState, player: str = "p1") -> str:
    ctx = {"player": player}
    triggers.fire(state, GameEvent.PLAYER_PASSED, Moment.WHEN, subject=player, ctx=ctx)
    assert len(state.pending_offers) == 1
    return state.pending_offers[0].id


# ------------------------------------------------------------------------------------ pokrycie


def test_every_legendary_planet_is_covered(registry: StaticDataRegistry) -> None:
    covered = rules_hooks.covered_components()
    ids = [p for p, d in registry.planets.items() if d.legendary_ability_name]
    assert ids
    missing = [p for p in ids if f"planets:{p}" not in covered]
    assert not missing, missing


def test_controller_owns_the_ability_card_as_hook_source(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("mallice",))
    sources = rules_hooks.owned_sources(state, "p1")
    assert rules_hooks.HookSource(rules_hooks.SOURCE_PLANET, "mallice") in sources
    others = rules_hooks.owned_sources(state, "p2")
    assert not any(s.kind == rules_hooks.SOURCE_PLANET for s in others)


# ------------------------------------------------------------- kontrola, wyczerpanie, gotowość


def test_ability_card_travels_with_planet_and_keeps_exhaustion(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("mallice",))
    exhaust.exhaust_legendary(state, "p1", "mallice")
    control.set_planet_control(state, "101", "mallice", "p2", registry)
    assert "mallice" not in state.players["p1"].exhausted_legendaries
    assert "mallice" in state.players["p2"].exhausted_legendaries  # zostaje wyczerpana
    control.set_planet_control(state, "101", "mallice", None, registry)
    control.set_planet_control(state, "101", "mallice", "p1", registry)
    assert "mallice" not in state.players["p1"].exhausted_legendaries  # z talii: gotowa


def test_legendary_card_is_independent_of_planet_card(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("mallice",))
    exhaust.exhaust_legendary(state, "p1", "mallice")
    exhaust.ready_planets(state, "p1", ["mallice"])
    assert "mallice" in state.players["p1"].exhausted_legendaries
    exhaust.ready_all_legendaries(state, "p1")
    assert not state.players["p1"].exhausted_legendaries


def test_status_phase_readies_ability_cards(registry: StaticDataRegistry) -> None:
    from src.core.game_state import StatusPhaseState

    state = _state(registry, owned=("mallice",))
    state.status = StatusPhaseState()
    exhaust.exhaust_legendary(state, "p1", "mallice")
    done = status_phase.finalize_status(state, registry)
    assert not done.players["p1"].exhausted_legendaries


# ------------------------------------------------------------------------- oferty na koniec tury


def test_mallice_offers_at_end_of_turn_and_exhausts_the_card(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("mallice",))
    offer_id = _end_turn_offer(state)
    done = triggers.accept_offer(state, "p1", offer_id, {"mode": "trade_goods"})
    assert done.players["p1"].trade_goods == 2
    assert "mallice" in done.players["p1"].exhausted_legendaries
    # wyczerpana karta nie daje drugiej oferty
    triggers.fire(done, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    assert not done.pending_offers


def test_mallice_converts_all_commodities(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("mallice",))
    offer_id = _end_turn_offer(state)
    done = triggers.accept_offer(state, "p1", offer_id, {"mode": "convert"})
    assert (done.players["p1"].commodities, done.players["p1"].trade_goods) == (0, 2)


def test_decline_keeps_the_card_ready(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("mallice",))
    offer_id = _end_turn_offer(state)
    done = triggers.decline_offer(state, "p1", offer_id)
    assert not done.players["p1"].exhausted_legendaries


def test_other_players_turn_end_does_not_offer(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("mallice",))
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p2", ctx={"player": "p2"})
    assert not state.pending_offers


def test_flight_academy_places_fighters_in_a_system_with_own_ships(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("mirage",))
    state.systems["102"].space_units["p1"] = {"carrier": 1}
    offer_id = _end_turn_offer(state)
    with pytest.raises(ValueError, match="valid option"):
        triggers.accept_offer(state, "p1", offer_id, {"position": "103", "count": 2})
    done = triggers.accept_offer(state, "p1", offer_id, {"position": "102", "count": 2})
    assert done.systems["102"].space_units["p1"] == {"carrier": 1, "fighter": 2}


@ruling("C_legendary_planets/the-atrament-primor/1")
def test_atrament_places_infantry_on_a_controlled_planet(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("primor",))
    state.systems["101"].planet_owners["primor"] = "p1"
    offer_id = _end_turn_offer(state)
    done = triggers.accept_offer(state, "p1", offer_id, {"planet": "primor", "count": 2})
    assert done.systems["101"].planet_units["primor"]["p1"] == {"infantry": 2}


def test_hopes_end_draws_a_card_or_places_a_mech(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("hopesend",))
    offer_id = _end_turn_offer(state)
    drawn = triggers.accept_offer(state, "p1", offer_id, {"choice": "card"})
    assert len(drawn.players["p1"].private.action_cards) == 1
    placed = triggers.accept_offer(state, "p1", offer_id, {"choice": "mech:hopesend"})
    assert placed.systems["101"].planet_units["hopesend"]["p1"] == {"mech": 1}


def test_hopes_end_with_empty_mech_reinforcements_moves_one_from_the_board(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("hopesend",))
    # 4 mechy to limit plastiku: wszystkie na planszy, więc rezerwa jest pusta.
    state.systems["102"].planet_owners["x"] = "p1"
    state.systems["102"].planet_units["x"] = {"p1": {"mech": 4}}
    offer_id = _end_turn_offer(state)
    with pytest.raises(ValueError, match="mech on the board"):
        triggers.accept_offer(state, "p1", offer_id, {"choice": "mech:hopesend", "from": ""})
    done = triggers.accept_offer(
        state, "p1", offer_id, {"choice": "mech:hopesend", "from": "102|x"}
    )
    assert done.systems["102"].planet_units["x"]["p1"] == {"mech": 3}
    assert done.systems["101"].planet_units["hopesend"]["p1"] == {"mech": 1}


def test_galactic_council_discards_then_draws_a_secret(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("mrte",))
    state.players["p1"].private.secret_objectives = ["sec_a"]
    state.decks.secret_objective_deck = ["sec_b"]
    offer_id = _end_turn_offer(state)
    done = triggers.accept_offer(state, "p1", offer_id, {"objective": "sec_a"})
    hand = done.players["p1"].private.secret_objectives
    assert len(hand) == 1 and hand[0] in {"sec_a", "sec_b"}
    assert "mrte" in done.players["p1"].exhausted_legendaries


def test_galactic_council_needs_an_unscored_secret(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("mrte",))
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    assert not state.pending_offers  # C_legendary_planets: bez tajnego celu nie wyczerpasz


@ruling("C_legendary_planets/the-acropolis-emelpar/1")
def test_acropolis_readies_another_component_of_any_player(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("emelpar",))
    state.players["p2"].exhausted_technologies = ["sc"]
    state.players["p2"].technologies = ["sc"]
    offer_id = _end_turn_offer(state)
    done = triggers.accept_offer(
        state, "p1", offer_id, {"kind": "tech", "tech": "tech|p2|sc"}
    )
    assert done.players["p2"].exhausted_technologies == []
    assert "emelpar" in done.players["p1"].exhausted_legendaries


def test_hopes_end_mech_options_carry_planet_refs(registry: StaticDataRegistry) -> None:
    """T-0862: the mech options classify as a map pick (planet ``ref``), the draw stays a chip."""
    state = _state(registry, owned=("hopesend",))
    offer_id = _end_turn_offer(state)
    inputs = _offer_inputs(state, offer_id, registry)
    choice = next(i for i in inputs if i["key"] == "choice")
    by_value = {o["value"]: o for o in choice["options"]}
    assert by_value["mech:hopesend"]["meta"]["ref"] == {"kind": "planet", "id": "hopesend"}
    assert "ref" not in by_value["card"].get("meta", {})


def test_hopes_end_board_mech_sources_carry_planet_refs(
    registry: StaticDataRegistry,
) -> None:
    """Empty mech reserve: the ``from`` options point at their planets on the map too."""
    state = _state(registry, owned=("hopesend",))
    state.systems["102"].planet_owners["x"] = "p1"
    state.systems["102"].planet_units["x"] = {"p1": {"mech": 4}}
    offer_id = _end_turn_offer(state)
    inputs = _offer_inputs(state, offer_id, registry)
    from_field = next(i for i in inputs if i["key"] == "from")
    option = next(o for o in from_field["options"] if o["value"] == "102|x")
    assert option["meta"]["ref"] == {"kind": "planet", "id": "x"}
    assert option["meta"]["position"] == "102"


def test_acropolis_splits_into_single_kind_fields(registry: StaticDataRegistry) -> None:
    """T-0862: kind first, then one dependent field per kind; planets carry a planet ref."""
    state = _state(registry, owned=("emelpar",))
    state.players["p2"].exhausted_planets = ["x"]
    state.players["p2"].exhausted_technologies = ["sc"]
    state.players["p2"].technologies = ["sc"]
    offer_id = _end_turn_offer(state)
    inputs = _offer_inputs(state, offer_id, registry)
    by_key = {i["key"]: i for i in inputs}
    kinds = {o["value"] for o in by_key["kind"]["options"]}
    assert {"planet", "tech"} <= kinds
    assert by_key["planet"]["when"] == {"key": "kind", "in": ["planet"]}
    planet_option = by_key["planet"]["options"][0]
    assert planet_option["value"] == "planet|p2|x"
    assert planet_option["meta"]["ref"] == {"kind": "planet", "id": "x"}
    assert by_key["tech"]["when"] == {"key": "kind", "in": ["tech"]}
    assert by_key["tech"]["options"][0]["meta"]["ref"] == {"kind": "tech", "id": "sc"}
    done = triggers.accept_offer(
        state, "p1", offer_id, {"kind": "planet", "planet": "planet|p2|x"}
    )
    assert done.players["p2"].exhausted_planets == []


def test_acropolis_single_kind_skips_the_kind_picker(registry: StaticDataRegistry) -> None:
    """T-0862 attempt 2: one available kind -> just that (unconditional) field."""
    state = _state(registry, owned=("emelpar",))
    state.players["p2"].exhausted_technologies = ["sc"]
    state.players["p2"].technologies = ["sc"]
    offer_id = _end_turn_offer(state)
    inputs = _offer_inputs(state, offer_id, registry)
    assert [i["key"] for i in inputs] == ["tech"]
    assert "when" not in inputs[0]
    done = triggers.accept_offer(state, "p1", offer_id, {"tech": "tech|p2|sc"})
    assert done.players["p2"].exhausted_technologies == []


def test_acropolis_effect_still_accepts_the_old_combined_target(
    registry: StaticDataRegistry,
) -> None:
    """Old saves/effect calls answer one combined ``target``; the effect still resolves it."""
    from src.core.hooks import planets_legendary

    state = _state(registry, owned=("emelpar",))
    state.players["p2"].exhausted_planets = ["x"]
    planets_legendary._acropolis(  # noqa: SLF001
        state, registry, "p1", "emelpar", {"target": "planet|p2|x"}
    )
    assert state.players["p2"].exhausted_planets == []


# ---------------------------------------------------------------------------- oferty przy pasie


def test_hyperion_draws_a_card_and_a_command_token_when_passing(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("ordinian",))
    offer_id = _pass_offer(state)
    done = triggers.accept_offer(state, "p1", offer_id, {"pool": "fleet"})
    player = done.players["p1"]
    assert len(player.private.action_cards) == 1
    assert (player.fleet_cc, player.cc_reinf) == (4, 3)


def test_pass_abilities_do_not_fire_at_end_of_turn(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("ordinian",))
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    assert not state.pending_offers


def test_salvage_yard_puts_a_discarded_card_on_the_planet_card(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("garbozia",))
    state.decks.action_card_discard = ["sabotage"]
    offer_id = _pass_offer(state)
    done = triggers.accept_offer(state, "p1", offer_id, {"card": "sabotage"})
    assert done.legendary_cards["garbozia"] == ["sabotage"]
    assert done.decks.action_card_discard == []


def test_maxis_control_takes_an_empty_planet_and_explores_it(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("faunus",))
    offer_id = _pass_offer(state)
    offer = state.pending_offers[0]
    assert offer.id == offer_id
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    options = hook.inputs(state, registry, "p1", offer.ctx)[0]["options"]
    planet = options[0]["value"]
    done = triggers.accept_offer(state, "p1", offer_id, {"planet": planet})
    assert planet in done.players["p1"].controlled_planets
    assert "faunus" in done.players["p1"].exhausted_legendaries


# ------------------------------------------------------------------------------- punkty zwycięstwa


def test_styx_gives_and_takes_a_victory_point(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    control.set_planet_control(state, "101", "styx", "p1", registry)
    assert state.players["p1"].victory_points == 1
    control.set_planet_control(state, "101", "styx", "p2", registry)
    assert state.players["p1"].victory_points == 0
    assert state.players["p2"].victory_points == 1
    # Rejestr źródeł VP (panel „Other points"): punkt przeszedł z p1 do p2.
    assert state.objectives.point_sources["planets:styx"] == {"p2": 1}


# -------------------------------------------------------------------------------- Custodia Vigilia


def test_custodian_favour_gives_mecatol_space_cannon_and_production(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("custodiavigilia",))
    state.systems["101"].planet_owners["mr"] = "p1"
    state.players["p1"].controlled_planets.append("mr")
    shooters = space_cannon.zone_shooters(state, registry, "p1", "101", "mr")
    assert [(s.hits_on, s.total_dice) for s in shooters] == [(5, 1)]
    producers = production.producers(state, registry, "p1", "101")
    assert [(p.zone, p.value) for p in producers] == [("mr", 3)]
    # bez kontroli Mecatol Rex nie ma darów
    state.systems["101"].planet_owners.pop("mr")
    assert not space_cannon.zone_shooters(state, registry, "p1", "101", "mr")
    assert not production.producers(state, registry, "p1", "101")


def test_custodian_favour_gives_command_tokens_when_another_player_scores_imperial_vp(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("custodiavigilia",))
    triggers.fire(
        state, GameEvent.IMPERIAL_VICTORY_POINT, Moment.AFTER, subject="p2", ctx={"player": "p2"}
    )
    offer = state.pending_offers[0]
    assert offer.mandatory and offer.player_id == "p1"
    done = triggers.accept_offer(
        state, "p1", offer.id, {"pools": ["tactical", "strategic"]}
    )
    player = done.players["p1"]
    assert (player.tactical_cc, player.strategic_cc) == (4, 3)
    assert command_tokens.reinforcements(done, "p1") == 2


def test_custodian_favour_ignores_own_imperial_vp(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("custodiavigilia",))
    triggers.fire(
        state, GameEvent.IMPERIAL_VICTORY_POINT, Moment.AFTER, subject="p1", ctx={"player": "p1"}
    )
    assert not state.pending_offers


# ------------------------------------------------------------------- Avernus / Jupiter / Tempesta


def test_nucleus_is_an_action_that_places_units_in_a_war_sun_system(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("avernus",))
    assert planet_abilities.is_action_planet(registry, "avernus")
    rows = {r["planet_id"]: r for r in planet_abilities.playability(state, registry, "p1")}
    assert not rows["avernus"]["playable"]  # bez war suna
    state.systems["102"].space_units["p1"] = {"warsun": 1}
    rows = {r["planet_id"]: r for r in planet_abilities.playability(state, registry, "p1")}
    assert rows["avernus"]["playable"]
    assert rows["avernus"]["implemented"]
    done = component_action.play_component_action(
        state, "p1", planet_abilities.component_id("avernus"),
        params={"position": "102", "unit": "fighters"},
    )
    assert done.systems["102"].space_units["p1"] == {"warsun": 1, "fighter": 2}
    assert "avernus" in done.players["p1"].exhausted_legendaries
    assert done.players["p1"].took_action_this_turn
    # nie zużywa żetonu dowodzenia
    assert (done.players["p1"].strategic_cc, done.players["p1"].cc_reinf) == (2, 4)
    # Na kolejną turę karta nadal jest wyczerpana.
    next_turn = done.clone()
    next_turn.players["p1"].took_action_this_turn = False
    with pytest.raises(ValueError, match="exhausted"):
        component_action.play_component_action(
            next_turn, "p1", planet_abilities.component_id("avernus"),
            params={"position": "102", "unit": "fighters"},
        )


def test_jupiter_brain_gives_an_extra_action_after_the_turn(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("thundersedge",))
    state.players["p1"].took_action_this_turn = True
    state.speaker_id = "p1"
    # Odtwarzamy stan tuż po end_turn: pauza po turze p1, aktywny p2.
    from src.core.game_state import TurnEndWindow

    state.turn_end_window = TurnEndWindow(ended_player="p1", ended_passed=False, next_player="p2")
    state.active_player_id = "p2"
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    offer = state.pending_offers[0]
    done = triggers.accept_offer(state, "p1", offer.id, {})
    assert done.active_player_id == "p1"
    assert done.bonus_turn is not None and done.bonus_turn.not_a_turn is False
    assert "thundersedge" in done.players["p1"].exhausted_legendaries


def test_jupiter_brain_after_passing_is_still_the_players_turn(
    registry: StaticDataRegistry,
) -> None:
    """User decision 2026-11-26 (RULES.md 53.10): the "not considered your turn" rules of Puppets
    on a String (no transactions, Minister of Peace) do not apply to Jupiter Brain."""
    from src.core import action_budget
    from src.core.game_state import TurnEndWindow

    state = _state(registry, owned=("thundersedge",))
    state.players["p1"].took_action_this_turn = True
    state.players["p1"].passed = True
    state.speaker_id = "p1"
    state.turn_end_window = TurnEndWindow(ended_player="p1", ended_passed=True, next_player="p2")
    state.active_player_id = "p2"
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    done = triggers.accept_offer(state, "p1", state.pending_offers[0].id, {})
    assert done.bonus_turn is not None and done.bonus_turn.not_a_turn is False
    assert done.players["p1"].passed is True
    assert not action_budget.outside_turn(done, "p1")


@pytest.mark.parametrize(("ended_passed", "pass_in_bonus"), [
    (True, False),   # passed, ended the turn, THEN accepted Jupiter Brain (arena seed 2)
    (False, True),   # ended a normal turn, accepted, passed during the bonus action (seed 1)
    (False, False),  # ended a normal turn, accepted, does nothing
])
def test_jupiter_brain_bonus_turn_can_be_ended_without_an_action(
    registry: StaticDataRegistry, ended_passed: bool, pass_in_bonus: bool
) -> None:
    """``turn_flow.end_turn`` closes the bonus action even with nothing left to do.

    Jupiter Brain (``assets/planets/thundersedge.json``): "You may exhaust this card at the end
    of your turn to perform an action" - the action is optional, and the extra action is "a
    normal part of the player's turn, even after passing" (R53 53.10). The "one action or pass"
    judge belongs to the player's real turn, which is over - otherwise a player with no legal
    action can never end the bonus turn (arena seed 1/2 stalls).
    """
    from src.core import turn_flow
    from src.core.game_state import TurnEndWindow

    state = _state(registry, owned=("thundersedge",))
    state.players["p1"].took_action_this_turn = True
    state.players["p1"].passed = ended_passed
    state.speaker_id = "p1"
    state.turn_end_window = TurnEndWindow(
        ended_player="p1", ended_passed=ended_passed, next_player="p2"
    )
    state.active_player_id = "p2"
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    done = triggers.accept_offer(state, "p1", state.pending_offers[0].id, {})
    assert done.bonus_turn is not None and done.bonus_turn.player == "p1"
    assert done.players["p1"].took_action_this_turn is False
    if pass_in_bonus:
        done = turn_flow.pass_turn(done, "p1")
        assert done.players["p1"].passed is True

    after = turn_flow.end_turn(done, "p1", registry=registry)

    assert after.bonus_turn is None
    assert after.active_player_id == "p2"
    if not pass_in_bonus:
        # "after the action, the ``passed`` flag returns to its pre-bonus state" (R60 60.4).
        assert after.players["p1"].passed is ended_passed


# ------------------------------------------------------------------------------ Fracture -> relikt


def test_fracture_planet_gives_a_relic_without_explicit_registry(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry)
    state.systems["frac1"] = SystemState(position="frac1", system_id="fracture1")
    state.decks.relic_deck = ["codex", "shard"]
    control.set_planet_control(state, "frac1", "some_planet", "p1")  # bez registry
    assert len(state.players["p1"].relics) == 1
    # planeta już kontrolowana przez innego gracza => zmiana kontrolera nie daje reliktu
    control.set_planet_control(state, "frac1", "some_planet", "p2")
    assert state.players["p2"].relics == []


def test_legendary_helpers(registry: StaticDataRegistry) -> None:
    state = _state(registry, owned=("mallice",))
    assert legendary_planets.legendary_planets_of(state, registry, "p1") == ["mallice"]
    assert legendary_planets.is_ready(state, "p1", "mallice")
    assert not legendary_planets.is_ready(state, "p2", "mallice")


def test_ionian_fuel_refinery_adds_one_to_the_boosted_ship_for_the_action(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("tempesta",))
    triggers.fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "position": "102"},
    )
    offer = state.pending_offers[0]
    done = triggers.accept_offer(state, "p1", offer.id, {})
    args = (rules_hooks.POINT_MOVEMENT_MOVE_VALUE, done, "p1", 1)
    assert rules_hooks.modify(*args, {"tempesta": True}) == 2
    assert rules_hooks.modify(*args, {"tempesta": False, "boost": True}) == 1
    assert "tempesta" in done.players["p1"].exhausted_legendaries


# ------------------------------------------------- DS legendaries (R60 60.7, T-0551)


@contextmanager
def _pax_game(pax_registry: StaticDataRegistry) -> Iterator[StaticDataRegistry]:
    """Bind the PAX registry and its demo grid for this test (restored by the autouse fixtures)."""
    rules_hooks.bind_registry(pax_registry)
    board_graph.bind_grid_provider(lambda: build_demo_grid(pax_registry))
    yield pax_registry


def _planetless(pax_registry: StaticDataRegistry, position: str) -> bool:
    grid = build_demo_grid(pax_registry)
    definition = pax_registry.systems.get(grid.system_id_at(position))
    return definition is not None and not definition.planets


def test_silence_places_a_cruiser_with_own_ships_and_exhausts(
    pax_registry: StaticDataRegistry,
) -> None:
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("silence",))
        state.systems["102"].space_units["p1"] = {"carrier": 1}
        offer_id = _end_turn_offer(state)
        done = triggers.accept_offer(state, "p1", offer_id, {"position": "102"})
        assert done.systems["102"].space_units["p1"] == {"carrier": 1, "cruiser": 1}
        assert "silence" in done.players["p1"].exhausted_legendaries
        # Wyczerpana karta nie daje drugiej oferty w tej rundzie.
        triggers.fire(done, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
        assert not done.pending_offers


def test_silence_rejects_a_system_without_own_ships(pax_registry: StaticDataRegistry) -> None:
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("silence",))
        state.systems["102"].space_units["p1"] = {"carrier": 1}
        offer_id = _end_turn_offer(state)
        with pytest.raises(ValueError, match="valid option"):
            triggers.accept_offer(state, "p1", offer_id, {"position": "103"})


def test_silence_gives_no_offer_when_cruiser_reinforcements_are_empty(
    pax_registry: StaticDataRegistry,
) -> None:
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("silence",))
        # Wszystkie cruisery na planszy: rezerwa pusta (R60 60.7: placement, normalne limity).
        state.systems["102"].space_units["p1"] = {"cruiser": 99}
        triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
        assert not state.pending_offers


def test_ds_legendaries_give_no_offer_in_the_official_registry(
    registry: StaticDataRegistry,
) -> None:
    """Planety DS są tylko w rejestrze PAX (źródło uncharted_space): w grze oficjalnej ich
    karty zdolności nie istnieją, więc koniec tury nie daje oferty (T-0551)."""
    rules_hooks.bind_registry(registry)
    assert "silence" not in registry.planets
    state = _state(registry, owned=("silence",))
    state.systems["102"].space_units["p1"] = {"carrier": 1}
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    assert not state.pending_offers


def test_echo_places_a_frontier_token_in_a_planetless_system(
    pax_registry: StaticDataRegistry,
) -> None:
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("echo",))
        planetless = next(p for p in sorted(state.systems) if _planetless(pax_registry, p))
        with_planets = next(p for p in sorted(state.systems) if not _planetless(pax_registry, p))
        offer_id = _end_turn_offer(state)
        # System z planetami nie jest legalnym celem.
        with pytest.raises(ValueError, match="valid option"):
            triggers.accept_offer(state, "p1", offer_id, {"position": with_planets})
        done = triggers.accept_offer(state, "p1", offer_id, {"position": planetless})
        assert done.systems[planetless].frontier_token is True
        assert "echo" in done.players["p1"].exhausted_legendaries


def test_echo_rejects_a_system_that_already_has_a_frontier_token(
    pax_registry: StaticDataRegistry,
) -> None:
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("echo",))
        # The demo board has one planetless system; add a second empty tile to the state.
        empty_tile = next(
            sid for sid, definition in sorted(pax_registry.systems.items())
            if not definition.planets and (definition.name or "").lower() != "hyperlane"
        )
        state.systems["107"] = SystemState(position="107", system_id=empty_tile)
        on_board = next(p for p in sorted(state.systems) if _planetless(pax_registry, p))
        planetless = sorted([on_board, "107"])
        state.systems[planetless[0]].frontier_token = True
        offer_id = _end_turn_offer(state)
        with pytest.raises(ValueError, match="valid option"):
            triggers.accept_offer(state, "p1", offer_id, {"position": planetless[0]})
        done = triggers.accept_offer(state, "p1", offer_id, {"position": planetless[1]})
        assert done.systems[planetless[1]].frontier_token is True


def test_echo_allows_a_station_only_system_but_not_a_real_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """A system whose only "planet" is a space station has no planet, so Echo may place a
    frontier token there (R_space_stations.md:25 "space stations are not planets", :30 a
    frontier token is placed in such a system at setup); a system with a real planet may not."""
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("echo",))
        with_planets = next(p for p in sorted(state.systems) if not _planetless(pax_registry, p))
        # The Watchtower tile (117): its single planet entry is a space station, not a planet.
        state.systems["108"] = SystemState(position="108", system_id="117")
        offer_id = _end_turn_offer(state)
        with pytest.raises(ValueError, match="valid option"):
            triggers.accept_offer(state, "p1", offer_id, {"position": with_planets})
        done = triggers.accept_offer(state, "p1", offer_id, {"position": "108"})
        assert done.systems["108"].frontier_token is True
        assert "echo" in done.players["p1"].exhausted_legendaries


def _old_domna_moves(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> list[tuple[str, str, str]]:
    """The pre-T-0603 full scan, kept as the equivalence oracle for the optimized moves."""
    grid = board_graph.bound_grid() or grid_from_state(state, registry)
    moves: list[tuple[str, str, str]] = []
    for source in sorted(state.systems):
        ships = {
            base_type: count
            for base_type, count in state.systems[source].space_units.get(pid, {}).items()
            if count > 0 and is_space_unit(base_type)
        }
        if not ships:
            continue
        destinations = [
            destination
            for destination in board_graph.board_positions(state)
            if destination != source
            and board_graph.are_adjacent_for_player(state, grid, pid, source, destination)
        ]
        for base_type in sorted(ships):
            for destination in destinations:
                if destination in state.purged_systems:
                    continue
                dest_system = state.systems.get(destination)
                if dest_system is None:
                    if destination not in grid.positions:
                        continue
                elif any(
                    other != pid
                    and other != NEUTRAL_PLAYER_ID
                    and any(n > 0 and is_space_unit(bt) for bt, n in by_type.items())
                    for other, by_type in dest_system.space_units.items()
                ):
                    continue
                moves.append((source, base_type, destination))
    return moves


def test_domna_move_list_matches_the_old_full_scan_on_a_varied_board(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-0603: the candidate pass equals the old full scan (wormholes, a player adjacency
    hook, neutral ships, an enemy system, a purged system, a grid-only destination) and
    confirms far fewer pairs than the old O(sources x board positions) scan."""
    from src.core.hooks import planets_legendary

    with _pax_game(pax_registry), rules_hooks.temporary_hooks():
        @rules_hooks.register(
            rules_hooks.POINT_ADJACENCY_EXTRA_FOR_PLAYER,
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol"),
            rules_hooks.HookKind.FORBID,
        )
        def _extra(_s: GameState, _p: str, ctx: Mapping[str, Any]) -> set[str]:
            # One-directional on purpose: the old are_adjacent_for_player read both ends,
            # so the optimized candidate pass must include the reverse direction too.
            return {"105"} if ctx["position"] == "103" else set()

        state = _state(pax_registry, owned=("domna",))
        del state.systems["000"]  # on the board grid, but not in state.systems
        state.systems["101"].space_units["p1"] = {"cruiser": 1, "carrier": 1}
        state.systems["103"].space_units["p1"] = {"destroyer": 1}
        state.systems["105"].space_units["p1"] = {"cruiser": 1}
        state.systems["102"].space_units["p2"] = {"destroyer": 1}
        state.systems["104"].space_units[NEUTRAL_PLAYER_ID] = {"destroyer": 1}
        state.purged_systems.append("106")
        state.systems["101"].wormhole_tokens = ["ALPHA"]
        state.systems["104"].wormhole_tokens = ["ALPHA"]
        grid = build_demo_grid(pax_registry)
        sync_layers(grid, state, pax_registry)
        board_graph.bind_grid_provider(lambda: grid)

        old_moves = _old_domna_moves(state, pax_registry, "p1")
        new_moves = planets_legendary._domna_moves(  # noqa: SLF001
            state, pax_registry, "p1"
        )
        assert new_moves == old_moves
        assert ("101", "cruiser", "104") in new_moves  # wormhole + neutral ships allowed
        assert ("101", "cruiser", "000") in new_moves  # grid-only destination
        assert ("103", "destroyer", "105") in new_moves  # forward extra adjacency
        assert ("105", "cruiser", "103") in new_moves  # reverse extra adjacency
        assert not any(dest == "102" for _, _, dest in new_moves)  # enemy ships
        assert not any(dest == "106" for _, _, dest in new_moves)  # purged system

        calls = 0
        original = board_graph.are_adjacent_for_player

        def _counting(*args: Any, **kwargs: Any) -> bool:
            nonlocal calls
            calls += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(board_graph, "are_adjacent_for_player", _counting)
        assert planets_legendary._domna_moves(  # noqa: SLF001
            state, pax_registry, "p1"
        ) == old_moves
        sources = sum(1 for s in state.systems.values() if s.space_units.get("p1"))
        full_scan_calls = sources * (len(board_graph.board_positions(state)) - 1)
        assert calls < full_scan_calls


def _domna_params(source: str, ship: str, destination: str) -> dict[str, str]:
    """T-0862 split answer: source system -> ship -> destination system."""
    return {
        "source": source,
        f"ship_{source}": ship,
        f"dest_{source}_{ship}": destination,
    }


def test_domna_moves_one_ship_to_an_adjacent_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """Tylko jeden statek się rusza: carrier i jego ładunek zostają (R60 60.7)."""
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("domna",))
        grid = build_demo_grid(pax_registry)
        source = "101"
        destination = sorted(grid.neighbors(source) - {source})[0]
        state.systems[source].space_units["p1"] = {"carrier": 1, "cruiser": 1, "infantry": 2}
        offer_id = _end_turn_offer(state)
        done = triggers.accept_offer(
            state, "p1", offer_id, _domna_params(source, "cruiser", destination)
        )
        assert done.systems[source].space_units["p1"] == {"carrier": 1, "infantry": 2}
        assert done.systems[destination].space_units["p1"] == {"cruiser": 1}
        assert "domna" in done.players["p1"].exhausted_legendaries


def test_domna_inputs_split_source_ship_destination(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0862: source and destination are system fields (map), the ship is a chip field."""
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("domna",))
        grid = build_demo_grid(pax_registry)
        source = "101"
        destination = sorted(grid.neighbors(source) - {source})[0]
        state.systems[source].space_units["p1"] = {"cruiser": 1}
        offer_id = _end_turn_offer(state)
        inputs = _offer_inputs(state, offer_id, pax_registry)
        by_key = {i["key"]: i for i in inputs}
        assert by_key["source"]["options"][0]["meta"] == {"position": source}
        assert by_key[f"ship_{source}"]["when"] == {"key": "source", "in": [source]}
        assert [o["value"] for o in by_key[f"ship_{source}"]["options"]] == ["cruiser"]
        dest_key = f"dest_{source}_cruiser"
        assert by_key[dest_key]["when"] == {
            "key": f"ship_{source}", "in": ["cruiser"]
        }
        dest_option = next(
            o for o in by_key[dest_key]["options"] if o["value"] == destination
        )
        assert dest_option["meta"] == {"position": destination}


def test_domna_effect_still_accepts_the_old_combined_move(
    pax_registry: StaticDataRegistry,
) -> None:
    """Old saves/effect calls answer one combined ``move``; the effect still resolves it."""
    from src.core.hooks import planets_legendary

    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("domna",))
        grid = build_demo_grid(pax_registry)
        source = "101"
        destination = sorted(grid.neighbors(source) - {source})[0]
        state.systems[source].space_units["p1"] = {"cruiser": 1}
        planets_legendary._domna(  # noqa: SLF001
            state, pax_registry, "p1", "domna",
            {"move": f"{source}|cruiser|{destination}"},
        )
        assert state.systems[source].space_units.get("p1", {}) == {}
        assert state.systems[destination].space_units["p1"] == {"cruiser": 1}


def test_domna_rejects_enemy_ships_at_the_destination_and_non_adjacent_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("domna",))
        grid = build_demo_grid(pax_registry)
        source = "101"
        adjacent = sorted(grid.neighbors(source) - {source})
        enemy_held, far = adjacent[0], next(
            p for p in sorted(state.systems) if p != source and p not in adjacent
        )
        state.systems[source].space_units["p1"] = {"cruiser": 1}
        state.systems[enemy_held].space_units["p2"] = {"destroyer": 1}
        offer_id = _end_turn_offer(state)
        with pytest.raises(ValueError, match="valid option"):
            triggers.accept_offer(
                state, "p1", offer_id, _domna_params(source, "cruiser", enemy_held)
            )
        with pytest.raises(ValueError, match="valid option"):
            triggers.accept_offer(state, "p1", offer_id, _domna_params(source, "cruiser", far))


def test_domna_allows_a_destination_with_only_neutral_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    """Neutral (Guardian) ships are not "another player's ships" - there is no neutral
    player (R_neutral_units notes; ``core/neutral``), so a system holding only neutral
    ships is a legal Fractal Gate destination (T-0551 attempt 2)."""
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("domna",))
        grid = build_demo_grid(pax_registry)
        source = "101"
        destination = sorted(grid.neighbors(source) - {source})[0]
        state.systems[source].space_units["p1"] = {"cruiser": 1}
        state.systems[destination].space_units[NEUTRAL_PLAYER_ID] = {"destroyer": 1}
        offer_id = _end_turn_offer(state)
        done = triggers.accept_offer(
            state, "p1", offer_id, _domna_params(source, "cruiser", destination)
        )
        assert done.systems[destination].space_units["p1"] == {"cruiser": 1}
        assert done.systems[destination].space_units[NEUTRAL_PLAYER_ID] == {"destroyer": 1}
        assert "domna" in done.players["p1"].exhausted_legendaries


def test_domna_adjacency_includes_wormholes(pax_registry: StaticDataRegistry) -> None:
    """Dwa systemy niesąsiadujące geometrycznie, połączone żetonem wormhole ALPHA, są
    legalnym celem Fractal Gate (R60 60.7: adjacency incl. wormholes, R2)."""
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("domna",))
        grid = build_demo_grid(pax_registry)
        source, destination = "101", "104"
        assert destination not in grid.neighbors(source)
        state.systems[source].space_units["p1"] = {"destroyer": 1}
        # Wszystkie geometryczne sąsiednie systemy trzyma rywal: bez wormhole'a nie ma celu.
        for neighbor in grid.neighbors(source):
            state.systems[neighbor].space_units["p2"] = {"destroyer": 1}
        triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
        assert not state.pending_offers
        state.systems[source].wormhole_tokens = ["ALPHA"]
        state.systems[destination].wormhole_tokens = ["ALPHA"]
        board_graph.bind_grid_provider(None)
        offer_id = _end_turn_offer(state)
        done = triggers.accept_offer(
            state, "p1", offer_id, _domna_params(source, "destroyer", destination)
        )
        assert done.systems[destination].space_units["p1"] == {"destroyer": 1}
        assert not done.systems[source].space_units.get("p1")


def test_domna_offer_survives_a_save_load_round_trip(pax_registry: StaticDataRegistry) -> None:
    """Oferta w trakcie (zapis gry) wraca po wczytaniu i da się ją przyjąć."""
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("domna",))
        grid = build_demo_grid(pax_registry)
        source = "101"
        destination = sorted(grid.neighbors(source) - {source})[0]
        state.systems[source].space_units["p1"] = {"cruiser": 1}
        offer_id = _end_turn_offer(state)
        restored = GameState.model_validate_json(state.model_dump_json())
        assert [o.id for o in restored.pending_offers] == [offer_id]
        done = triggers.accept_offer(
            restored, "p1", offer_id, _domna_params(source, "cruiser", destination)
        )
        assert done.systems[destination].space_units["p1"] == {"cruiser": 1}


def test_aeurex_mechanica_places_a_ship_matching_an_owned_upgrade(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry, owned=("industrex",))
    state.players["p1"].technologies = ["cv2"]
    state.systems["102"].space_units["p1"] = {"carrier": 1}
    offer_id = _pass_offer(state)
    with pytest.raises(ValueError, match="valid option"):
        triggers.accept_offer(state, "p1", offer_id, {"ship": "cruiser", "position": "102"})
    done = triggers.accept_offer(state, "p1", offer_id, {"ship": "carrier", "position": "102"})
    assert done.systems["102"].space_units["p1"] == {"carrier": 2}


# ------------------------------------------- DS legendaries Prism / Tarrock (R60 60.7, T-0552)


def test_prism_purges_one_technology_and_gains_same_prerequisite_count(
    pax_registry: StaticDataRegistry,
) -> None:
    """Mystic Library: purge ``md`` (1 prerequisite, warfare) -> gain ``sr`` (1, propulsion).

    Any colour and prerequisites ignored (R60 60.7): the player owns no propulsion technology.
    """
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("prism",))
        state.players["p1"].technologies = ["md"]
        offer_id = _end_turn_offer(state)
        done = triggers.accept_offer(
            state, "p1", offer_id, {"purged": "md", "gained_md": "sr"}
        )
        assert done.players["p1"].technologies == ["sr"]
        assert "md" in done.players["p1"].purged_technologies
        assert "prism" in done.players["p1"].exhausted_legendaries


def test_prism_refuses_a_different_prerequisite_count(pax_registry: StaticDataRegistry) -> None:
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("prism",))
        state.players["p1"].technologies = ["md"]  # 1 prerequisite
        offer_id = _end_turn_offer(state)
        with pytest.raises(ValueError, match="valid option"):  # ``ps`` has 0 prerequisites
            triggers.accept_offer(state, "p1", offer_id, {"purged": "md", "gained_md": "ps"})
        with pytest.raises(ValueError, match="valid option"):  # ``da`` has 2
            triggers.accept_offer(state, "p1", offer_id, {"purged": "md", "gained_md": "da"})


def test_prism_refuses_faction_and_unit_upgrade_technologies(
    pax_registry: StaticDataRegistry,
) -> None:
    """``sc`` is a faction technology and ``cv2`` a unit upgrade: neither may be purged, and
    neither may be gained (a unit upgrade of the same count is never offered)."""
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("prism",))
        state.players["p1"].technologies = ["md", "sc", "cv2"]
        offer_id = _end_turn_offer(state)
        for purged in ("sc", "cv2"):
            with pytest.raises(ValueError, match="valid option"):
                triggers.accept_offer(state, "p1", offer_id, {"purged": purged})
        # Gaining a faction technology (``sc`` is unowned here) or a unit upgrade is refused.
        state2 = _state(pax_registry, owned=("prism",))
        state2.players["p1"].technologies = ["da"]  # 2 prerequisites, warfare
        offer2 = _end_turn_offer(state2)
        for gained in ("sc", "cv2"):
            with pytest.raises(ValueError, match="valid option"):
                triggers.accept_offer(
                    state2, "p1", offer2, {"purged": "da", "gained_da": gained}
                )


def test_prism_refuses_an_owned_technology_and_prerequisites_are_ignored(
    pax_registry: StaticDataRegistry,
) -> None:
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("prism",))
        state.players["p1"].technologies = ["md", "sr"]  # both 1 prerequisite
        offer_id = _end_turn_offer(state)
        with pytest.raises(ValueError, match="valid option"):  # ``sr`` already owned
            triggers.accept_offer(state, "p1", offer_id, {"purged": "md", "gained_md": "sr"})
        # Prerequisites ignored: ``td`` (cybernetic, 2) is gained over the purged ``da``
        # (warfare, 2) although the player owns no cybernetic technology at all.
        state2 = _state(pax_registry, owned=("prism",))
        state2.players["p1"].technologies = ["da"]
        offer2 = _end_turn_offer(state2)
        done = triggers.accept_offer(
            state2, "p1", offer2, {"purged": "da", "gained_da": "td"}
        )
        assert done.players["p1"].technologies == ["td"]


def test_prism_gives_no_offer_without_a_legal_pair(pax_registry: StaticDataRegistry) -> None:
    """Only a faction technology owned -> nothing may be purged, so no offer appears."""
    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("prism",))
        state.players["p1"].technologies = ["sc"]
        triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
        assert not state.pending_offers


def _tarrock_agenda_state(
    pax_registry: StaticDataRegistry,
    *,
    kind: str = "for_against",
    outcomes: tuple[str, ...] = ("for", "against"),
    predicted: str = "for",
    agenda_id: str = "revolution",
    hand: tuple[str, ...] = (),
    scored: tuple[str, ...] = (),
) -> GameState:
    """A voting agenda with p1 predicting ``predicted``, ready to resolve."""
    from src.core.game_state import AgendaPhaseState, AgendaStep

    state = _state(pax_registry, owned=("tarrock",))
    state.phase = Phase.AGENDA
    state.seating_order = ["p1", "p2"]
    state.speaker_id = "p1"
    state.custodians_removed = True
    state.decks.agenda_deck = [agenda_id, "secret"]
    state.decks.agenda_deck_seeded = True
    state.decks.secret_objective_deck = ["sec_a", "sec_b"]
    state.players["p1"].private.secret_objectives = list(hand)
    state.players["p1"].scored_secrets = list(scored)
    state.agenda = AgendaPhaseState(
        step=AgendaStep.VOTE,
        agenda_id=agenda_id,
        kind=kind,
        outcomes=list(outcomes),
        vote_order=["p2", "p1"],
        tarrock_predictions={"p1": predicted},
    )
    return state


def _abstain_all_and_resolve(
    state: GameState, registry: StaticDataRegistry, outcome: str
) -> GameState:
    from src.core import agenda_phase

    done = agenda_phase.abstain(state, registry, "p2")
    done = agenda_phase.abstain(done, registry, "p1")
    done = agenda_phase.decide_tie(done, registry, "p1", outcome)
    if done.agenda is not None and done.agenda.step.value == "COUNTED":
        done = agenda_phase.confirm_outcome(done, registry, "p1")
    return done


def test_tarrock_correct_prediction_draws_a_secret_objective(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import agenda_phase

    with _pax_game(pax_registry):
        state = _tarrock_agenda_state(pax_registry)
        done = _abstain_all_and_resolve(state, pax_registry, "for")
        assert done.agenda is not None and done.agenda.resolved_outcome == "for"
        assert done.players["p1"].private.secret_objectives == ["sec_a"]
        assert done.agenda.tarrock_predictions == {}  # checked and cleared at resolution
        assert done.decks.secret_objective_deck == ["sec_b"]
        _ = agenda_phase


def test_tarrock_wrong_prediction_draws_nothing(pax_registry: StaticDataRegistry) -> None:
    with _pax_game(pax_registry):
        state = _tarrock_agenda_state(pax_registry)
        done = _abstain_all_and_resolve(state, pax_registry, "against")
        assert done.players["p1"].private.secret_objectives == []
        assert done.agenda is not None and done.agenda.tarrock_predictions == {}


def test_tarrock_discarded_agenda_draws_nothing_and_clears_the_prediction(
    pax_registry: StaticDataRegistry,
) -> None:
    """The agenda is discarded with no outcome (unresolvable): nothing is drawn."""
    from src.core import agenda_phase

    with _pax_game(pax_registry):
        state = _tarrock_agenda_state(pax_registry)
        assert state.agenda is not None
        state.agenda.unresolvable = True
        done = agenda_phase.discard_unresolvable(state, pax_registry, "p1")
        assert done.players["p1"].private.secret_objectives == []
        assert done.agenda is not None and done.agenda.tarrock_predictions == {}


def test_tarrock_offer_right_after_the_agenda_is_revealed(
    pax_registry: StaticDataRegistry,
) -> None:
    """Revealing the agenda offers the Tarrock controller the prediction; accepting it
    exhausts the card and records the prediction on the agenda state."""
    from src.core import agenda_phase
    from src.core.game_state import AgendaPhaseState

    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("tarrock",))
        state.phase = Phase.AGENDA
        state.seating_order = ["p1", "p2"]
        state.speaker_id = "p1"
        state.custodians_removed = True
        state.decks.agenda_deck = ["revolution", "secret"]
        state.decks.agenda_deck_seeded = True
        state.agenda = AgendaPhaseState()
        revealed = agenda_phase.reveal_agenda(state, pax_registry, "p1")
        assert revealed.agenda is not None and revealed.agenda.outcomes == ["for", "against"]
        offer = next((o for o in revealed.pending_offers if o.player_id == "p1"), None)
        assert offer is not None, revealed.pending_offers
        assert offer.label.startswith("Council Black Site"), offer.label
        done = triggers.accept_offer(revealed, "p1", offer.id, {"outcome": "for"})
        assert done.agenda is not None
        assert done.agenda.tarrock_predictions == {"p1": "for"}
        assert "tarrock" in done.players["p1"].exhausted_legendaries
        # The prediction round-trips through a save mid-agenda.
        restored = GameState.model_validate_json(done.model_dump_json())
        assert restored.agenda is not None
        assert restored.agenda.tarrock_predictions == {"p1": "for"}


def _tarrock_return_offer(state: GameState) -> PendingOffer:
    """The pending mandatory over-limit return offer for p1 (labelled Council Black Site)."""
    matches = [
        o for o in state.pending_offers
        if o.player_id == "p1" and o.label.startswith("Council Black Site: return")
    ]
    assert len(matches) == 1, [(o.id, o.label, o.mandatory) for o in state.pending_offers]
    assert matches[0].mandatory
    return matches[0]


def test_tarrock_at_the_limit_must_return_a_secret_objective(
    pax_registry: StaticDataRegistry,
) -> None:
    """At the limit (R_objective_cards:48) the correct prediction draws, then the player
    MUST CHOOSE an unscored secret objective to return; returning a hand secret keeps the
    drawn one."""
    with _pax_game(pax_registry):
        state = _tarrock_agenda_state(pax_registry, hand=("s1", "s2", "s3"))
        done = _abstain_all_and_resolve(state, pax_registry, "for")
        # The drawn card is in hand (4 > limit 3) and the return decision is open.
        assert done.players["p1"].private.secret_objectives == ["s1", "s2", "s3", "sec_a"]
        offer = _tarrock_return_offer(done)
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        options = hook.inputs(done, pax_registry, "p1", offer.ctx)[0]["options"]
        assert {o["value"] for o in options} == {"s1", "s2", "s3", "sec_a"}
        # Return a hand secret: the drawn one stays, the returned one is in the deck.
        settled = triggers.accept_offer(done, "p1", offer.id, {"objectives": ["s1"]})
        assert settled.players["p1"].private.secret_objectives == ["s2", "s3", "sec_a"]
        assert "s1" in settled.decks.secret_objective_deck
        assert not [e for e in settled.active_effects if e.key == "agendas:tarrock:return"]


def test_tarrock_at_the_limit_may_return_the_drawn_secret(
    pax_registry: StaticDataRegistry,
) -> None:
    """The player may instead return the secret objective just drawn."""
    with _pax_game(pax_registry):
        state = _tarrock_agenda_state(pax_registry, hand=("s1", "s2", "s3"))
        done = _abstain_all_and_resolve(state, pax_registry, "for")
        offer = _tarrock_return_offer(done)
        settled = triggers.accept_offer(done, "p1", offer.id, {"objectives": ["sec_a"]})
        assert settled.players["p1"].private.secret_objectives == ["s1", "s2", "s3"]
        assert "sec_a" in settled.decks.secret_objective_deck


def test_tarrock_all_scored_returns_the_drawn_secret(
    pax_registry: StaticDataRegistry,
) -> None:
    """Three scored secrets (R_objective_cards:59): the player may draw a fourth but must
    immediately return it. The drawn card is the only unscored secret in hand, so there is
    exactly one legal answer and the engine applies it at once - no decision, hand back to
    empty, drawn card shuffled into the deck."""
    with _pax_game(pax_registry):
        state = _tarrock_agenda_state(pax_registry, scored=("x1", "x2", "x3"))
        done = _abstain_all_and_resolve(state, pax_registry, "for")
        assert done.players["p1"].private.secret_objectives == []
        assert done.players["p1"].scored_secrets == ["x1", "x2", "x3"]
        assert "sec_a" in done.decks.secret_objective_deck
        assert not done.pending_offers
        assert not [e for e in done.active_effects if e.key == "agendas:tarrock:return"]


def test_tarrock_player_outcome_has_no_ref(pax_registry: StaticDataRegistry) -> None:
    """Elect Player outcomes are player ids: the prediction offer builds and every player
    option carries no component ref (the label already names the player)."""
    from src.core.hooks import planets_legendary

    with _pax_game(pax_registry):
        state = _tarrock_agenda_state(
            pax_registry, kind="player", outcomes=("p1", "p2"), predicted="p1",
            agenda_id="execution",
        )
        assert state.agenda is not None
        # No prediction yet: the real offer condition must not suppress this offer.
        state.agenda.tarrock_predictions = {}
        assert planets_legendary._tarrock_condition(  # noqa: SLF001
            state, "p1", {}
        )
        inputs = planets_legendary._tarrock_inputs(  # noqa: SLF001
            state, pax_registry, "p1", {}
        )
        options = inputs[0]["options"]
        assert {o["value"] for o in options} == {"p1", "p2"}
        assert all(o.get("meta", {}).get("ref") is None for o in options), options


def test_tarrock_planet_outcome_keeps_planet_ref(pax_registry: StaticDataRegistry) -> None:
    from src.core.hooks import planets_legendary

    with _pax_game(pax_registry):
        state = _tarrock_agenda_state(
            pax_registry, kind="planet_non_home", outcomes=("mallice", "hopesend"),
            predicted="mallice", agenda_id="disarmament",
        )
        inputs = planets_legendary._tarrock_inputs(  # noqa: SLF001
            state, pax_registry, "p1", {}
        )
        options = inputs[0]["options"]
        assert {o["value"]: o.get("meta", {}).get("ref") for o in options} == {
            "mallice": {"kind": "planet", "id": "mallice"},
            "hopesend": {"kind": "planet", "id": "hopesend"},
        }


def test_tarrock_elect_prediction_pays_on_match_only(pax_registry: StaticDataRegistry) -> None:
    """Elect-planet agenda (``disarmament``): the prediction is a candidate id - electing
    the predicted planet draws, electing another draws nothing (R60 60.7 "a candidate")."""
    with _pax_game(pax_registry):
        state = _tarrock_agenda_state(
            pax_registry, kind="planet_non_home", outcomes=("mallice", "hopesend"),
            predicted="mallice", agenda_id="disarmament",
        )
        done = _abstain_all_and_resolve(state, pax_registry, "mallice")
        assert done.players["p1"].private.secret_objectives == ["sec_a"]
        state2 = _tarrock_agenda_state(
            pax_registry, kind="planet_non_home", outcomes=("mallice", "hopesend"),
            predicted="mallice", agenda_id="disarmament",
        )
        done2 = _abstain_all_and_resolve(state2, pax_registry, "hopesend")
        assert done2.players["p1"].private.secret_objectives == []
