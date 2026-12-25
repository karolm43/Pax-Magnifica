"""Testy feedu aktywności (``core.activity``) i endpointu ``/history/activity``."""

from __future__ import annotations

import json
from typing import Any, Literal

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    ability_notes,
    battle,
    debt,
    economy,
    promises,
    promissory_play,
    settle_labels,
    step_settle,
    triggers,
    turn_flow,
    variants,
)
from src.core.activity import Activity, ActivityFact, derive_activity, public_card_facts
from src.core.event_store import EventStore
from src.core.game_events import Duration
from src.core.game_state import (
    ActiveCombat,
    ActiveEffect,
    AgendaPhaseState,
    AgendaStep,
    AgendaVote,
    CombatStep,
    GameState,
    MoveCargo,
    MoveLoss,
    MoveRecord,
    Phase,
    PlayerState,
    PlotCard,
    PromiseTerms,
    StatusPhaseState,
    StatusStep,
    SystemState,
    TacticalStep,
    TurnEndWindow,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine.action_base import EngineContext
from src.engine.actions_tactical import TacticalNext
from tests.pax_kit import bound_registry
from tests.rulings import ruling
from tests.setup_helpers import ApiClientFactory


def _state() -> GameState:
    return GameState(
        round_number=2,
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )


def test_strategy_pick_names_actor_and_card() -> None:
    after = _state()
    entry = derive_activity("strategy:pick:p2:3", _state(), after)
    assert entry is not None
    assert (entry.kind, entry.action) == ("strategy", "strategy.pick")
    assert entry.actor_id == "p2"
    assert entry.subject == "3"


def test_seat_cover_and_return_named_in_feed() -> None:
    """Disconnect hand-over (R65.10): both switches are visible feed entries."""
    from src.core import bot_seat

    before = _state()
    covered_state = bot_seat.cover_seat(before, "p2")
    entry = derive_activity("seat-covered:p2", before, covered_state)
    assert entry is not None
    assert (entry.kind, entry.action, entry.actor_id) == ("turn", "seat_covered_by_bot", "p2")

    back = bot_seat.uncover_seat(covered_state, "p2")
    entry = derive_activity("seat-returned:p2", covered_state, back)
    assert entry is not None
    assert (entry.kind, entry.action, entry.actor_id) == ("turn", "seat_returned", "p2")


def test_turn_pass_actor_is_previous_active_player() -> None:
    before = _state()
    after = _state()
    after.active_player_id = "p2"
    entry = derive_activity("turn:pass", before, after)
    assert entry is not None
    assert entry.actor_id == "p1"
    assert entry.target_id == "p2"


def test_skip_player_shows_turn_handover() -> None:
    """God-Mode „Skip player": w feedzie jak zwykłe przekazanie tury."""
    after = _state()
    after.active_player_id = "p2"
    entry = derive_activity("turn:skip-player", _state(), after)
    assert entry is not None
    assert (entry.action, entry.actor_id, entry.target_id) == ("turn.next", "p1", "p2")


def _tactical(step: TacticalStep | None, moved: bool = False) -> GameState:
    state = _state()
    state.tactical_step = step
    state.tactical_moved = moved
    return state


@pytest.mark.parametrize(
    ("step", "moved", "value", "skipped"),
    [
        (TacticalStep.MOVEMENT, True, "moved", "SPACE_COMBAT,INVASION,PRODUCTION"),
        (TacticalStep.MOVEMENT, False, "not_moved", "SPACE_COMBAT,INVASION,PRODUCTION"),
        (TacticalStep.INVASION, True, "moved", "PRODUCTION"),
        (TacticalStep.PRODUCTION, True, "moved", None),
    ],
)
def test_last_step_tells_that_the_tactical_action_ended(
    step: TacticalStep, moved: bool, value: str, skipped: str | None
) -> None:
    """T-0881: the closing "next step" is one entry with the ships and the steps passed over."""
    entry = derive_activity("tactical:step", _tactical(step, moved), _state())
    assert entry is not None
    assert (entry.action, entry.actor_id) == ("tactical.end", "p1")
    assert [(f.type, f.value, f.detail) for f in entry.facts] == [
        ("tactical_finished", value, skipped)
    ]


@pytest.mark.parametrize("label", ["tactical:end", "turn:end"])
def test_a_chosen_end_of_the_action_names_no_skipped_steps(label: str) -> None:
    """T-0881: the player left the steps by choice, so nothing says that they were empty."""
    entry = derive_activity(label, _tactical(TacticalStep.MOVEMENT), _state())
    assert entry is not None
    facts = [(f.value, f.detail) for f in entry.facts if f.type == "tactical_finished"]
    assert facts == [("not_moved", None)]


def test_a_running_or_undone_action_did_not_finish() -> None:
    """T-0881: no line between two steps, and none for an undone activation."""
    between = _tactical(TacticalStep.INVASION)
    assert derive_activity("tactical:step", _tactical(TacticalStep.MOVEMENT), between) is None
    undone = derive_activity("player-undo:p1", _tactical(TacticalStep.MOVEMENT), _state())
    assert undone is None or all(f.type != "tactical_finished" for f in undone.facts)


@pytest.mark.parametrize(("moved", "ships"), [(True, "moved"), (False, "not_moved")])
@pytest.mark.parametrize(
    ("action", "skipped"),
    [
        (TacticalNext(player_id="p1"), "SPACE_COMBAT,INVASION,PRODUCTION"),
        (act.TacticalEnd(player_id="p1"), None),
        (act.TurnEnd(player_id="p1"), None),
    ],
)
def test_a_bot_ends_the_tactical_action_like_a_player(
    registry: StaticDataRegistry, action: act.Action, skipped: str | None, moved: bool, ships: str
) -> None:
    """T-0881: the real bot action under its own label, so a renamed kind fails here."""
    before = _tactical(TacticalStep.MOVEMENT, moved)
    before.active_system = "101"
    before.systems["101"] = SystemState(position="101", system_id="77")
    before.players["p1"].took_action_this_turn = True
    with bound_registry(registry):
        after = act.apply_action(before, EngineContext(registry, HexGrid()), action)
    assert after.tactical_step is None
    label = act.step_label(action, before=before, after=after, registry=registry)
    entry = derive_activity(label, before, after)
    assert entry is not None
    assert (entry.action, entry.actor_id) == ("tactical.end", "p1")
    assert [(f.value, f.detail) for f in entry.facts if f.type == "tactical_finished"] == [
        (ships, skipped)
    ]


def test_ships_lost_to_a_rift_did_not_arrive() -> None:
    """T-0881: every ship was destroyed on the way - "moved" would be a lie."""
    before = _tactical(TacticalStep.MOVEMENT, moved=True)
    before.tactical_none_arrived = True
    entry = derive_activity("tactical:step", before, _state())
    assert entry is not None
    assert [f.value for f in entry.facts if f.type == "tactical_finished"] == ["none_arrived"]


@pytest.mark.parametrize(
    "label",
    [
        "phase:skip",
        "turn:skip-player",
        "player-undo:p1",
        "invasion:advance",  # Nullification Field: the forced ground combat is over
        "tactical:activate:p1:101",  # Minister of Peace, Nullification Field
        "offer:accept:of7",
        "bot:tactical_activate",
        "bot:invasion_next",
        "bot:offer_accept",
    ],
)
def test_an_action_ended_by_force_is_not_called_finished(label: str) -> None:
    """T-0881: skips, undo and effects that end the turn clear the step, nobody finished it."""
    after = _state()
    after.active_player_id = "p2"
    entry = derive_activity(label, _tactical(TacticalStep.MOVEMENT, moved=True), after)
    assert entry is None or entry.action != "tactical.end"
    assert entry is None or all(f.type != "tactical_finished" for f in entry.facts)


def test_internal_step_without_effect_is_hidden() -> None:
    assert derive_activity("tactical:step", _state(), _state()) is None


def test_a_lapsed_mandatory_offer_is_one_line() -> None:
    """T-0268: a dropped mandatory offer reaches the feed as `offer_lapsed`, never as a use."""
    before = _state()
    after = _state()
    ability_notes.lapsed(after, "p2", "agendas:rearmament", "its condition no longer holds")
    entry = derive_activity("offer:accept:of7", before, after)
    assert entry is not None
    assert [(f.type, f.player_id, f.value, f.detail) for f in entry.facts] == [
        ("offer_lapsed", "p2", "agendas:rearmament", "its condition no longer holds")
    ]


def test_internal_step_with_effect_surfaces_facts() -> None:
    before = _state()
    after = _state()
    after.players["p1"].technologies = ["neural_motivator"]
    entry = derive_activity("strategy:primary-step:p1", before, after)
    assert entry is not None
    assert entry.kind == "misc"
    assert [(f.type, f.player_id, f.value) for f in entry.facts] == [
        ("tech", "p1", "neural_motivator")
    ]


def test_research_names_the_technology() -> None:
    """T-0274: a research committed by a quiet step still reads "researched Gravity Drive"."""
    before = _state()
    after = _state()
    after.players["p1"].technologies = ["gd"]
    entry = derive_activity("strategy:primary-step:p1", before, after)
    assert entry is not None
    assert (entry.kind, entry.action, entry.actor_id, entry.subject) == (
        "misc", "tech.research", "p1", "gd"
    )
    # The entry keeps the commit's own round/phase (T-0274 review).
    assert (entry.round, entry.phase) == (after.round_number, after.phase.value)


def test_a_technology_from_another_route_is_gained_not_researched() -> None:
    """T-0274 review: a relic/agenda/note technology is gained; only a research route says so."""
    before = _state()
    after = _state()
    after.players["p2"].technologies = ["gd"]
    entry = derive_activity("relic:thecrownofemphidia", before, after)
    assert entry is not None
    assert (entry.action, entry.actor_id, entry.subject) == ("tech.gained", "p2", "gd")


def test_technology_ability_names_the_technology() -> None:
    """T-0274: using a technology's ability outside an action names that technology."""
    entry = derive_activity("technology:ability:pa", _state(), _state())
    assert entry is not None
    assert (entry.action, entry.actor_id, entry.subject) == ("tech.ability", "p1", "pa")


def test_technology_ability_belongs_to_the_player_who_exhausted_it() -> None:
    """T-0274 review: the fact's player, not the active player, is the one who used it."""
    before = _state()
    after = _state()
    after.players["p2"].exhausted_technologies = ["pa"]
    entry = derive_activity("technology:ability:pa", before, after)
    assert entry is not None
    assert (entry.action, entry.actor_id, entry.subject) == ("tech.ability", "p2", "pa")


def test_component_action_names_the_played_action_card() -> None:
    """T-0274: ``component-action:other`` resolves the component from its public facts."""
    before = _state()
    before.players["p1"].private.action_cards = ["sabotage", "secret_card"]
    after = before.clone()
    after.players["p1"].private.action_cards = ["secret_card"]
    after.decks.action_card_discard = ["sabotage"]
    entry = derive_activity("component-action:other", before, after)
    assert entry is not None
    assert (entry.action, entry.subject, entry.detail) == (
        "tactical.component", "sabotage", "action_card"
    )
    assert "secret_card" not in entry.model_dump_json()


def test_component_action_keeps_the_legendary_planet_id() -> None:
    """A legendary planet ACTION sends ``planet:<id>`` and the feed keeps the whole component id."""
    entry = derive_activity("component-action:planet:primor", _state(), _state())
    assert entry is not None
    assert (entry.action, entry.subject) == ("tactical.component", "planet:primor")


def test_tactical_capture_keeps_subject_planet_and_detail_position() -> None:
    """Contract for the frontend reader (T-0769): subject = planet, detail = system position."""
    entry = derive_activity("capture:101:lodor", _state(), _state())
    assert entry is not None
    assert (entry.action, entry.subject, entry.detail) == ("tactical.capture", "lodor", "101")


def test_a_drawn_action_card_never_appears_in_the_feed() -> None:
    """R_action_cards/notes/3: a drawn card is hidden; only the count is public."""
    from src.core import card_draw

    before = _state()
    before.decks.action_card_deck = ["sabotage", "direct_hit"]
    after = before.clone()
    card_draw.draw_action_cards(after, "p1", 1)
    entry = derive_activity("decks:draw", before, after)
    assert entry is not None
    dumped = entry.model_dump_json()
    assert "sabotage" not in dumped
    assert "direct_hit" not in dumped
    assert [(f.type, f.player_id, f.value, f.delta) for f in entry.facts] == [
        ("hand", "p1", "action_cards", 1)
    ]


def test_lie_in_wait_pick_reaches_feed_as_hand_counts_only(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 3: answering the Lie in Wait pick reaches the Activity feed as hand-count
    changes (+2 for the taker, -1 for each neighbour) - no taken card id or name anywhere."""
    from src.core import action_cards, rules_hooks, triggers

    rules_hooks.bind_registry(registry)
    players = {
        pid: PlayerState(player_id=pid, color=color, faction="sol", strategy_cards=[index])
        for index, (pid, color) in enumerate((("p1", "red"), ("p2", "blue"), ("p3", "green")), 1)
    }
    players["p3"].private.action_cards = ["lieinwait"]
    players["p1"].private.action_cards = ["sabo1", "fs1"]
    players["p2"].private.action_cards = ["dh1", "fs2"]
    before = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1",
        seating_order=["p1", "p2", "p3"], players=players,
        systems={"000": SystemState(
            position="000", system_id="18",
            space_units={pid: {"cruiser": 1} for pid in ("p1", "p2", "p3")},
        )},
    )
    before.last_transaction = ["p1", "p2"]
    played, _implemented = action_cards.play_action_card(before, registry, "p3", "lieinwait")
    offer = played.pending_offers[0]
    after = triggers.accept_offer(played, "p3", offer.id, {"card_p1": "sabo1", "card_p2": "dh1"})
    entry = derive_activity("offer:accept:of1", played, after)
    assert entry is not None
    hand_facts = {
        (f.player_id, f.value, f.delta) for f in entry.facts if f.type == "hand"
    }
    assert ("p3", "action_cards", 2) in hand_facts
    assert ("p1", "action_cards", -1) in hand_facts
    assert ("p2", "action_cards", -1) in hand_facts
    dumped = entry.model_dump_json()
    for leaked in ("sabo1", "Sabotage", "dh1", "Direct Hit"):
        assert leaked not in dumped


def _damaged_state(damaged: int) -> GameState:
    state = _state()
    state.systems["000"] = SystemState(
        position="000",
        system_id="18",
        space_units={"p1": {"dreadnought": 1}},
        damaged_units={"space": {"p1": {"dreadnought": damaged}}} if damaged else {},
    )
    return state


def test_a_repair_leaves_a_fact() -> None:
    """T-0110: Duranium Armor's repair is visible in the feed, not only in the board state."""
    before = _damaged_state(1)
    after = _damaged_state(0)
    entry = derive_activity("offer:accept:of7", before, after)
    assert entry is not None
    repaired = [f for f in entry.facts if f.type == "repaired"]
    assert len(repaired) == 1
    fact = repaired[0]
    assert (fact.player_id, fact.value, fact.detail, fact.position, fact.delta) == (
        "p1", "dreadnought", "space", "000", 1
    )


def test_a_destroyed_damaged_unit_is_not_a_repair() -> None:
    before = _damaged_state(1)
    after = _damaged_state(0)
    after.systems["000"].space_units = {}
    entry = derive_activity("offer:accept:of7", before, after)
    assert entry is not None
    assert [f for f in entry.facts if f.type == "repaired"] == []


def test_status_phase_bulk_repair_has_no_facts() -> None:
    """Like bulk readying, ``repair_all`` in the status phase is not a feed entry."""
    before = _damaged_state(1)
    after = _damaged_state(0)
    before.phase = Phase.STATUS
    after.phase = Phase.STATUS
    entry = derive_activity("status:repair", before, after)
    assert entry is None or [f for f in entry.facts if f.type == "repaired"] == []


def test_an_exhausted_technology_leaves_a_fact() -> None:
    before = _state()
    before.players["p1"].technologies = ["da"]
    after = _state()
    after.players["p1"].technologies = ["da"]
    after.players["p1"].exhausted_technologies = ["da"]
    entry = derive_activity("offer:accept:of8", before, after)
    assert entry is not None
    exhaust = [f for f in entry.facts if f.type == "tech_exhausted"]
    assert len(exhaust) == 1
    assert (exhaust[0].player_id, exhaust[0].value) == ("p1", "da")


def test_a_readied_technology_leaves_a_fact() -> None:
    """Super-Dreadnought II (PAX): a single technology readied during play (T-0113)."""
    before = _state()
    before.players["p1"].technologies = ["gd"]
    before.players["p1"].exhausted_technologies = ["gd"]
    after = _state()
    after.players["p1"].technologies = ["gd"]
    entry = derive_activity("invasion:next", before, after)
    assert entry is not None
    readied = [f for f in entry.facts if f.type == "tech_readied"]
    assert len(readied) == 1
    assert (readied[0].player_id, readied[0].value) == ("p1", "gd")


def test_status_phase_bulk_ready_is_not_a_stream_of_facts() -> None:
    before = _state()
    before.phase = Phase.STATUS
    before.players["p1"].exhausted_technologies = ["gd", "da"]
    after = _state()
    after.phase = Phase.STATUS
    entry = derive_activity("status:ready", before, after)
    assert entry is None or not [f for f in entry.facts if f.type == "tech_readied"]


def test_supernova_effect_leaves_one_supernova_fact() -> None:
    """Prototype War Sun II (PAX): the chosen system is a supernova for the action (T-0113)."""
    from src.core import active_effects, map_anomalies
    from src.core.game_events import Duration

    before = _state()
    after = before.clone()
    active_effects.add_effect(
        after, map_anomalies.SUPERNOVA_EFFECT, Duration.TACTICAL_ACTION, owner="p1",
        data={"position": "101", "silent": True},
    )
    entry = derive_activity("battle:assign:p1", before, after)
    assert entry is not None
    facts = [(f.type, f.player_id, f.position) for f in entry.facts]
    assert ("supernova", "p1", "101") in facts
    assert not [f for f in entry.facts if f.type == "effect"]  # one specific fact


def test_tech_lost_fact_when_technology_returned() -> None:
    before = _state()
    before.players["p1"].technologies = ["neural_motivator"]
    after = _state()
    after.players["p1"].technologies = ["hyper_metabolism"]
    entry = derive_activity("component-use:leader:jolnarhero", before, after)
    assert entry is not None
    facts = {(f.type, f.value) for f in entry.facts}
    assert ("tech", "hyper_metabolism") in facts
    assert ("tech_lost", "neural_motivator") in facts


def test_ability_note_becomes_fact() -> None:
    from src.core import ability_notes

    before = _state()
    after = _state()
    ability_notes.note(after, "p1", "abilities:analytical", "ignored 1 prerequisite(s) of X")
    entry = derive_activity("strategy:secondary:p1", before, after)
    assert entry is not None
    assert ("ability_used", "p1", "abilities:analytical") in {
        (f.type, f.player_id, f.value) for f in entry.facts
    }


def test_secondary_skip_becomes_strategy_secondary_entry() -> None:
    """T-0422 (RULES.md 30.1a): a cannot-pay skip in a commit whose label names nothing of
    its own (the primary-step commit that opened the window) is the entry itself."""
    from src.core import strategic_action

    before = _state()
    after = _state()
    strategic_action._record_secondary_skip(after, "p2", 7, "no_strategy_token")
    entry = derive_activity("strategy:primary-step:p1", before, after)
    assert entry is not None
    assert entry.kind == "strategy"
    assert entry.action == "strategy.secondary"
    assert entry.actor_id == "p2"
    assert entry.subject == "7"
    assert entry.detail == "cannot_pay:no_strategy_token"
    assert ("secondary_skipped", "p2", "7", "no_strategy_token") in {
        (f.type, f.player_id, f.value, f.detail) for f in entry.facts
    }


def test_secondary_skip_rides_under_the_previous_respondents_entry() -> None:
    """T-0422: a skip recorded while the previous respondent's commit closes rides there
    as a fact (seat order), without replacing that respondent's own entry."""
    from src.core import strategic_action

    before = _state()
    after = _state()
    strategic_action._record_secondary_skip(after, "p2", 7, "no_strategy_token")
    entry = derive_activity("strategy:secondary:p1:pass", before, after)
    assert entry is not None
    assert entry.action == "strategy.secondary"
    assert entry.actor_id == "p1"
    assert entry.detail == "pass"
    assert ("secondary_skipped", "p2") in {
        (f.type, f.player_id) for f in entry.facts
    }


def test_ability_note_carries_public_system() -> None:
    """RULES.md 64.5: a signature needs the system; a note without one stays position-less."""
    from src.core import ability_notes

    before = _state()
    after = _state()
    ability_notes.note(after, "p1", "abilities:star_forge", "2 fighters", position="105")
    ability_notes.note(after, "p1", "abilities:mitosis", "1 infantry")
    entry = derive_activity("component.use:star_forge:p1", before, after)
    assert entry is not None
    spots = {
        f.value: f.position for f in entry.facts if f.type == "ability_used"
    }
    assert spots == {"abilities:star_forge": "105", "abilities:mitosis": None}


def test_ability_note_carries_public_planet() -> None:
    """RULES.md 64.5: the planet inside the system is where the mark is drawn (R64 64.5)."""
    from src.core import ability_notes

    before = _state()
    after = _state()
    ability_notes.note(after, "p1", "abilities:orbital_drop", "2 infantry on arinam",
                       position="105", planet="arinam")
    ability_notes.note(after, "p1", "abilities:mitosis", "1 infantry", position="105")
    assert after.ability_notes[-1].get("planet") is None
    entry = derive_activity("component.use:orbital_drop:p1", before, after)
    assert entry is not None
    places = {
        f.value: (f.position, f.planet) for f in entry.facts if f.type == "ability_used"
    }
    assert places == {
        "abilities:orbital_drop": ("105", "arinam"),
        "abilities:mitosis": ("105", None),
    }


def test_ability_note_carries_the_units_it_placed() -> None:
    """RULES.md 64.5: `units` = base types with counts; `{}` = nothing placed, absent = old save."""
    from src.core import ability_notes

    before = _state()
    after = _state()
    ability_notes.note(after, "p1", "abilities:star_forge", "2 fighters", position="105",
                       units={"fighter": 2})
    ability_notes.note(after, "p1", "abilities:liberate", "readies arinam", position="105",
                       planet="arinam", units={})
    ability_notes.note(after, "p1", "abilities:mitosis", "1 infantry", position="105",
                       planet="arinam")
    assert after.ability_notes[-1].get("units") is None
    entry = derive_activity("component.use:star_forge:p1", before, after)
    assert entry is not None
    placed = {
        f.value: (f.units, f.planet) for f in entry.facts if f.type == "ability_used"
    }
    assert placed == {
        "abilities:star_forge": ({"fighter": 2}, None),
        "abilities:liberate": ({}, "arinam"),
        "abilities:mitosis": (None, "arinam"),
    }


def test_ability_note_carries_the_remote_source_system() -> None:
    """PAX Trrakan (T-0235): the fact is about the active system; the units' system is separate."""
    from src.core import ability_notes

    before = _state()
    after = _state()
    ability_notes.note(after, "p1", "leaders:argentcommander", "ANTI-FIGHTER BARRAGE",
                       position="102", source_position="103")
    ability_notes.note(after, "p1", "abilities:mitosis", "1 infantry", position="102")
    entry = derive_activity("battle:afb", before, after)
    assert entry is not None
    places = {
        f.value: (f.position, f.source_position) for f in entry.facts
        if f.type == "ability_used"
    }
    assert places == {
        "leaders:argentcommander": ("102", "103"),
        "abilities:mitosis": ("102", None),
    }


def test_ability_note_carries_public_victim() -> None:
    """RULES.md 64.5: `victim` = the player the effect took a piece from; absent = old save."""
    from src.core import ability_notes

    before = _state()
    after = _state()
    ability_notes.note(after, "p1", "abilities:indoctrination", "replaced 1 infantry",
                       position="105", planet="arinam", units={"infantry": 1}, victim="p2")
    ability_notes.note(after, "p1", "abilities:mitosis", "1 infantry", position="105")
    assert after.ability_notes[-1].get("victim") is None
    entry = derive_activity("component.use:indoctrination:p1", before, after)
    assert entry is not None
    victims = {
        f.value: f.victim for f in entry.facts if f.type == "ability_used"
    }
    assert victims == {"abilities:indoctrination": "p2", "abilities:mitosis": None}


def test_sleeper_cell_placement_note_carries_the_ships_it_took() -> None:
    """T-0172: a hero's LATER note (not its purge) reports the ships it placed and the wrecks it
    took from the rival - every field reaches the feed fact, so the feed and the battle drawing
    agree on the batch."""
    from src.core import ability_notes
    from src.core.hooks.factions import mentak

    before = _state()
    after = _state()
    ability_notes.note(after, "p1", "leaders:mentakhero", "Sleeper Cell: ships taken",
                       position="105", units={"destroyer": 2}, victim="p2",
                       lost={"destroyer": 2}, marker=mentak.SLEEPER_TAKEN)
    entry = derive_activity("offer.accept", before, after)
    assert entry is not None
    (fact,) = [f for f in entry.facts if f.type == "ability_used"]
    assert (fact.value, fact.detail) == ("leaders:mentakhero", "Sleeper Cell: ships taken")
    assert (fact.position, fact.victim) == ("105", "p2")
    assert (fact.units, fact.lost) == ({"destroyer": 2}, {"destroyer": 2})
    # The marker routes this LATER note to the hero scene; other hero notes carry none (T-0172).
    assert fact.marker == mentak.SLEEPER_TAKEN


def test_hero_planet_facts_carry_the_infantry_count() -> None:
    """RULES.md 64.4: the Yin hero's entry names the planets AND how many infantry landed there."""
    from src.core import active_effects
    from src.core.game_events import Duration

    before = _state()
    before.players["p1"].leader_states["yinhero"] = "unlocked"
    after = _state()
    after.players["p1"].leader_states["yinhero"] = "purged"
    active_effects.add_effect(after, "leaders:yinhero:drop", Duration.TURN, owner="p1",
                              data={"hero_units": {"arinam": 2, "meer": 1}, "silent": True})
    entry = derive_activity("component-use:leader:yinhero:p1", before, after)
    assert entry is not None
    assert [(f.value, f.delta) for f in entry.facts if f.type == "hero_planet"] == [
        ("arinam", 2), ("meer", 1),
    ]
    # The fact carrier stays out of the feed (its own hero_planet facts are the public record).
    assert not [f for f in entry.facts if f.type == "effect"]


def test_ability_note_carries_the_units_it_destroyed() -> None:
    """RULES.md 64.5: `lost` = base types destroyed/captured, `victim` their owner; absent = old."""
    from src.core import ability_notes

    before = _state()
    after = _state()
    ability_notes.note(after, "p1", "technologies:exo2", "destroyed 1 ship", position="105",
                       victim="p2", lost={"cruiser": 1})
    ability_notes.note(after, "p1", "abilities:mitosis", "1 infantry", position="105")
    assert after.ability_notes[-1].get("lost") is None
    entry = derive_activity("component.use:exo2:p1", before, after)
    assert entry is not None
    took = {
        f.value: (f.lost, f.victim) for f in entry.facts if f.type == "ability_used"
    }
    assert took == {
        "technologies:exo2": ({"cruiser": 1}, "p2"),
        "abilities:mitosis": (None, None),
    }


def test_hero_ship_facts_name_the_ships_that_moved() -> None:
    """RULES.md 64.4: the L1Z1X hero's entry names the ships it really moved (base type + count)."""
    from src.core import active_effects
    from src.core.game_events import Duration

    before = _state()
    before.players["p1"].leader_states["l1z1xhero"] = "unlocked"
    after = _state()
    after.players["p1"].leader_states["l1z1xhero"] = "purged"
    active_effects.add_effect(after, "leaders:l1z1xhero:warp", Duration.TURN, owner="p1",
                              data={"hero_ships": {"flagship": 1, "dreadnought": 2},
                                    "silent": True})
    entry = derive_activity("component-use:leader:l1z1xhero:p1", before, after)
    assert entry is not None
    assert [(f.value, f.delta) for f in entry.facts if f.type == "hero_ship"] == [
        ("dreadnought", 2), ("flagship", 1),
    ]
    # The fact carrier stays out of the feed (its hero_ship facts are the public record).
    assert not [f for f in entry.facts if f.type == "effect"]


def test_pillage_widoczny_w_feedzie() -> None:
    """Pillage (RULES.md 62.8): fakt ``ability_used`` z celem i przepływ TG obu graczy."""
    from src.core.game_state import SystemState
    from src.core.hooks.factions import mentak

    StaticDataRegistry()  # wiąże rejestr dla hooków (nazwa frakcji w opisie)
    before = _state()
    before.players["p1"].faction = "mentak"
    before.players["p2"].trade_goods = 3
    before.systems = {
        "000": SystemState(position="000", system_id="18", space_units={"p1": {"cruiser": 1}}),
        "101": SystemState(position="101", system_id="20", space_units={"p2": {"cruiser": 1}}),
    }
    after = before.clone()
    mentak.pillage_on_gain(after, "p1", {"player": "p2", "params": {"take": "trade_good"}})
    entry = derive_activity("offer:accept:of1", before, after)
    assert entry is not None
    facts = {(f.type, f.player_id, f.value, f.detail, f.delta) for f in entry.facts}
    pillage = ("ability_used", "p1", "abilities:pillage", "against The Federation of Sol", None)
    assert pillage in facts
    assert ("tg", "p2", None, None, -1) in facts
    assert ("tg", "p1", None, None, 1) in facts

def test_vp_and_planet_facts_from_diff() -> None:
    before = _state()
    after = _state()
    after.players["p1"].victory_points = 1
    after.players["p1"].controlled_planets = ["jord"]
    entry = derive_activity("status:score:x", before, after)
    assert entry is not None
    types = {(f.type, f.value, f.delta) for f in entry.facts}
    assert ("vp", None, 1) in types
    assert ("planet_gained", "jord", None) in types


def test_return_own_captured_units_in_feed() -> None:
    entry = derive_activity("captured:return-own:p1:1 Cruiser (Arborec)", _state(), _state())
    assert entry is not None and entry.kind == "economy"
    assert entry.action == "capture.return_own" and entry.actor_id == "p1"
    assert entry.detail == "1 Cruiser (Arborec)"


def test_station_commodity_conversion_in_feed() -> None:
    """Exhausting a space station to convert commodities (R_space_stations notes/6)."""
    before = _state()
    before.players["p1"].commodities = 3
    after = _state()
    after.players["p1"].trade_goods = 3
    entry = derive_activity("station:convert:p1:oluzstation:3", before, after)
    assert entry is not None and entry.kind == "economy"
    assert entry.action == "station.convert"
    assert (entry.actor_id, entry.subject) == ("p1", "oluzstation")
    facts = {(f.type, f.player_id): f.delta for f in entry.facts}
    assert facts[("tg", "p1")] == 3
    assert facts[("commodities", "p1")] == -3


def test_commodities_returned_by_the_value_cap_in_feed() -> None:
    """The excess a lower commodity value returns is visible (T-0273).

    The cap returns the excess in the step that lowered the value; the before/after diff has to
    show that loss, otherwise the feed hides a real effect of the law/relic change.
    """
    before = _state()
    before.players["p1"].commodity_value = 2
    before.players["p1"].commodities = 3
    after = before.clone()
    economy.settle_commodities(after)
    assert after.players["p1"].commodities == 2
    entry = derive_activity("turn:start:p2", before, after)
    assert entry is not None
    facts = {(f.type, f.player_id): f.delta for f in entry.facts}
    assert facts[("commodities", "p1")] == -1


def test_godmode_without_effect_is_hidden() -> None:
    assert derive_activity("god-mode-patch", _state(), _state()) is None


def test_pax_artifact_attaches_to_mecatol_rex_in_the_feed() -> None:
    """Ixthian Artifact Against (T-0123): the card sits on Mecatol Rex and the feed names it."""
    after = _state()
    after.planet_attachments["mr"] = ["artifact"]
    entry = derive_activity("agenda:confirm", _state(), after)
    assert entry is not None
    facts = {(f.type, f.value, f.detail) for f in entry.facts}
    assert ("attached", "artifact", "mr") in facts


def test_pax_revealed_law_enters_play_in_the_feed() -> None:
    """Judicial Abolishment Against: the revealed law entering play is a feed fact."""
    after = _state()
    after.decks.agenda_laws = {"regulations": "for"}
    entry = derive_activity("agenda:confirm", _state(), after)
    assert entry is not None
    facts = {(f.type, f.value, f.detail) for f in entry.facts}
    assert ("law_enacted", "regulations", "for") in facts


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture
def client(api_client: ApiClientFactory, registry: StaticDataRegistry) -> TestClient:
    return api_client(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=_state())
    )


def test_activity_endpoint_lists_players_and_entries(client: TestClient) -> None:
    client.post("/turn/pass")
    data = client.get("/history/activity").json()
    assert data["players"]["p1"]["faction"] == "arborec"
    actions = [e["activity"]["action"] for e in data["entries"]]
    assert "turn.pass" in actions
    assert all(e["created_at"] is not None for e in data["entries"])


def test_played_action_card_is_public_but_hand_stays_hidden() -> None:
    before = _state()
    before.players["p1"].private.action_cards = ["sabotage", "secret_card"]
    after = _state()
    after.players["p1"].private.action_cards = ["secret_card"]
    after.decks.action_card_discard = ["sabotage"]
    entry = derive_activity("component-action:other", before, after)
    assert entry is not None
    played = [f for f in entry.facts if f.type == "action_card"]
    assert [(f.player_id, f.value) for f in played] == [("p1", "sabotage")]
    assert "secret_card" not in entry.model_dump_json()


def test_discarded_action_card_is_not_shown_as_played() -> None:
    """Odrzucenie do limitu ręki (RULES.md 53.8) to „discarded”, nie „played”."""
    from src.core import card_draw

    before = _state()
    before.players["p1"].private.action_cards = ["sabotage", "secret_card"]
    after = before.clone()
    card_draw.discard_chosen_action_cards(after, "p1", ["sabotage"])
    entry = derive_activity("action-card:discard-excess:sabotage", before, after)
    assert entry is not None
    facts = [(f.type, f.player_id, f.value) for f in entry.facts if "action_card" in f.type]
    assert facts == [("action_card_discarded", "p1", "sabotage")]


def test_card_taken_from_discard_is_public() -> None:
    """Reverse Engineer: the card taken from the discard pile is public; the hand stays hidden."""
    before = _state()
    before.decks.action_card_deck = ["hidden_deck_card"]
    before.decks.action_card_discard = ["sabotage", "directhit"]
    before.players["p2"].private.action_cards = ["reverse_engineer", "secret_card"]
    after = before.clone()
    after.players["p2"].private.action_cards = ["secret_card", "directhit"]
    after.decks.action_card_discard = ["sabotage", "reverse_engineer"]
    entry = derive_activity("action-card:play:reverse_engineer", before, after)
    assert entry is not None
    facts = [(f.type, f.player_id, f.value) for f in entry.facts if "action_card" in f.type]
    assert facts == [
        ("action_card", "p2", "reverse_engineer"),
        ("action_card_taken", "p2", "directhit"),
    ]
    assert "secret_card" not in entry.model_dump_json()


def test_card_taken_from_discard_with_empty_deck_is_public() -> None:
    """Reverse Engineer with an empty action deck still reports the take and the played card."""
    before = _state()
    before.decks.action_card_deck = []
    before.decks.action_card_discard = ["sabotage", "directhit"]
    before.players["p2"].private.action_cards = ["reverse_engineer", "secret_card"]
    after = before.clone()
    after.players["p2"].private.action_cards = ["secret_card", "directhit"]
    after.decks.action_card_discard = ["sabotage", "reverse_engineer"]
    entry = derive_activity("action-card:play:reverse_engineer", before, after)
    assert entry is not None
    facts = [(f.type, f.player_id, f.value) for f in entry.facts if "action_card" in f.type]
    assert facts == [
        ("action_card", "p2", "reverse_engineer"),
        ("action_card_taken", "p2", "directhit"),
    ]
    assert "secret_card" not in entry.model_dump_json()


def test_reshuffled_discard_is_not_reported_as_taken() -> None:
    before = _state()
    before.decks.action_card_discard = ["sabotage"]
    after = before.clone()
    after.decks.action_card_discard = []
    after.players["p1"].private.action_cards = ["sabotage"]  # reshuffled, then drawn
    entry = derive_activity("action-card:draw", before, after)
    assert entry is None or not any(f.type == "action_card_taken" for f in entry.facts)


def test_invasion_entry_names_both_explored_planets_cards_and_attachments() -> None:
    """An invasion that explores after establishing control carries the public exploration
    facts of every planet in that commit: planet and card for each, a kept fragment, an
    attached card. Every player derives the same public entry."""
    from src.core.game_state import InvasionState
    from src.core.visibility import project_strict

    before = _state()
    after = before.clone()
    after.invasion = InvasionState(position="101", attacker="p1")
    first = _outcome(1, "crf1", planet="lodor", summary="Attached.")
    second = {**_outcome(2, "aw1", planet="meer", summary="Gained 1 TG."), "position": "102"}
    after.exploration_outcomes = [first, second]
    after.exploration_outcome_seq = 2
    after.players["p1"].relic_fragments = ["crf1"]
    after.planet_attachments["lodor"] = ["artifact"]
    entry = derive_activity("invasion:next", before, after)
    assert entry is not None
    assert (entry.action, entry.actor_id) == ("invasion.establish", "p1")
    facts = [(f.type, f.value, f.planet, f.position, f.detail) for f in entry.facts]
    assert [fact for fact in facts if fact[0] == "explore_card"] == [
        ("explore_card", "crf1", "lodor", "101", "cultural"),
        ("explore_card", "aw1", "meer", "102", "cultural"),
    ]
    assert [fact for fact in facts if fact[0] == "card_revealed"] == [
        ("card_revealed", "crf1", "lodor", "101", "drawn"),
        ("card_revealed", "aw1", "meer", "102", "drawn"),
    ]
    assert ("relic_fragment", "crf1", None, None, None) in facts
    assert ("attached", "artifact", None, None, "lodor") in facts
    watcher = derive_activity(
        "invasion:next", project_strict(before, "p2"), project_strict(after, "p2")
    )
    assert watcher is not None
    assert watcher.model_dump_json() == entry.model_dump_json()


def test_revealed_exploration_card_is_listed() -> None:
    from src.core.game_state import ExplorationState, ExploreCurrent

    before = _state()
    after = _state()
    after.exploration = ExplorationState(
        player_id="p1",
        position="101",
        current=ExploreCurrent(planet="jord", deck="cultural", card_id="cultural_card"),
    )
    entry = derive_activity("exploration:draw:jord", before, after)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "explore_card")
    assert (fact.value, fact.detail, fact.player_id) == ("cultural_card", "cultural", "p1")
    assert (fact.planet, fact.position) == ("jord", "101")


@ruling("R_exploration/notes/2")
def test_exploration_draw_names_the_card_and_reveals_it_to_watchers() -> None:
    """R_exploration/notes/2: before resolving, every exploration card is revealed to all players.

    The draw entry carries the card as its subject (the planet in ``detail``) and a
    ``card_revealed`` fact, which is what feeds the card-reveal banner on every client.
    """
    from src.core.game_state import ExplorationState, ExploreCurrent
    from src.core.visibility import project_strict

    before = _state()
    after = before.clone()
    after.exploration = ExplorationState(
        player_id="p1",
        position="101",
        current=ExploreCurrent(planet="lodor", deck="industrial", card_id="abandonedkeel1"),
    )
    entry = derive_activity("exploration:draw:lodor", before, after)
    assert entry is not None
    assert (entry.action, entry.subject, entry.detail, entry.actor_id) == (
        "explore.draw", "abandonedkeel1", "lodor", "p1"
    )
    revealed = [f for f in entry.facts if f.type == "card_revealed"]
    assert [(f.player_id, f.value, f.detail) for f in revealed] == [
        ("p1", "abandonedkeel1", "drawn")
    ]
    # A watcher's projection yields the same public entry: nothing about the card is redacted.
    watcher = derive_activity(
        "exploration:draw:lodor",
        project_strict(before, "p2"),
        project_strict(after, "p2"),
    )
    assert watcher is not None
    assert watcher.model_dump_json() == entry.model_dump_json()


@ruling("R_exploration/notes/2")
def test_distant_suns_draw_names_no_card_until_the_player_chooses() -> None:
    """The pair is the explorer's own look: the entry names the planet, never one of the cards.

    What the OTHER players may see in the pending pair (``ExploreCurrent.candidates``) is an open
    rules question - ``## Question`` in T-0274 - so this pins only the entry's shape.
    """
    from src.core.game_state import ExplorationState, ExploreCurrent

    before = _state()
    after = before.clone()
    after.exploration = ExplorationState(
        player_id="p1",
        position="101",
        current=ExploreCurrent(
            planet="lodor", deck="industrial", card_id="abandonedkeel1",
            candidates=["abandonedkeel1", "abandonedkeel2"],
        ),
    )
    entry = derive_activity("exploration:draw:lodor", before, after)
    assert entry is not None
    assert (entry.subject, entry.detail) == (None, "lodor")
    # No fact names either drawn card while the pair is pending (the choice is the player's); the
    # raw state's ``candidates`` visibility is the open question in ``## Question``.
    assert not [f for f in entry.facts if f.type in ("explore_card", "card_revealed")]
    # The card the player commits to is revealed right then (R_exploration/notes/2).
    chosen = after.clone()
    assert chosen.exploration is not None
    chosen.exploration.current = ExploreCurrent(
        planet="lodor", deck="industrial", card_id="abandonedkeel2"
    )
    picked = derive_activity("exploration:choose:abandonedkeel2", after, chosen)
    assert picked is not None
    named = [f for f in picked.facts if f.type in ("explore_card", "card_revealed")]
    assert [(f.type, f.value) for f in named] == [
        ("explore_card", "abandonedkeel2"),
        ("card_revealed", "abandonedkeel2"),
    ]


def test_explore_resolve_names_card_and_summary() -> None:
    from src.core.game_state import ExplorationState

    before = _state()
    after = _state()
    after.exploration = ExplorationState(
        player_id="p1",
        position="101",
        log=[{"cardId": "c1", "summary": "Gained 1 TG.", "fate": "discarded"}],
    )
    entry = derive_activity("exploration:resolve:x", before, after)
    assert entry is not None
    assert (entry.subject, entry.detail, entry.actor_id) == ("c1", "Gained 1 TG.", "p1")


def _outcome(seq: int, card: str, planet: str = "lodor", summary: str = "Attached.") -> dict:  # type: ignore[type-arg]
    return {
        "seq": seq, "player": "p1", "position": "101", "planet": planet,
        "deck": "cultural", "cardId": card, "name": card, "option": "attach",
        "summary": summary, "fate": "attached",
    }


def test_self_resolved_exploration_card_leaves_feed_facts() -> None:
    """T-0906 attempt 2: a card that drew, resolved and finished in ONE commit leaves no
    ``exploration`` for the feed - the GameState-level outcomes carry the same facts the
    manual flow produced (card revealed, planet, result), for draw and resolve labels."""
    before = _state()
    after = _state()
    after.exploration_outcomes = [_outcome(1, "ds")]
    after.exploration_outcome_seq = 1

    drawn = derive_activity("exploration:draw:lodor", before, after)
    assert drawn is not None
    assert (drawn.subject, drawn.detail, drawn.actor_id) == ("ds", "lodor", "p1")
    named = [(f.type, f.value) for f in drawn.facts if f.type in ("explore_card", "card_revealed")]
    assert named == [("explore_card", "ds"), ("card_revealed", "ds")]
    revealed = next(f for f in drawn.facts if f.type == "card_revealed")
    assert revealed.planet == "lodor" and revealed.position == "101"

    resolved = derive_activity("exploration:resolve:x", before, after)
    assert resolved is not None
    assert (resolved.subject, resolved.detail, resolved.actor_id) == ("ds", "Attached.", "p1")


def test_self_resolved_frontier_card_names_frontier() -> None:
    """A frontier card (no planet) reads as "frontier" in the draw headline, as before."""
    before = _state()
    after = _state()
    after.exploration_outcomes = [_outcome(1, "ion", planet="", summary="Ion Storm placed.")]
    after.exploration_outcome_seq = 1
    drawn = derive_activity("exploration:draw:frontier", before, after)
    assert drawn is not None
    assert (drawn.subject, drawn.detail) == ("ion", "frontier")


def test_several_self_resolved_cards_each_get_their_facts() -> None:
    """Several cards in one commit each get their reveal facts; the headline names the last."""
    before = _state()
    after = _state()
    after.exploration_outcomes = [
        _outcome(1, "c1"), _outcome(2, "c2", planet="meer", summary="Gained 1 TG.")
    ]
    after.exploration_outcome_seq = 2
    entry = derive_activity("exploration:resolve:x", before, after)
    assert entry is not None
    named = [(f.type, f.value) for f in entry.facts if f.type in ("explore_card", "card_revealed")]
    assert named == [
        ("explore_card", "c1"), ("card_revealed", "c1"),
        ("explore_card", "c2"), ("card_revealed", "c2"),
    ]
    assert (entry.subject, entry.detail) == ("c2", "Gained 1 TG.")


def test_manual_resolve_does_not_repeat_the_reveal_facts(
    registry: StaticDataRegistry,
) -> None:
    """T-0929: the human draw and resolve are separate commits; the card is revealed once at
    draw, and the resolve commit must not emit the reveal facts a second time."""
    from src.core import exploration
    from tests.test_exploration import _CULT, _choice_card_id

    card = _choice_card_id(registry, "cultural")
    base = _state()
    base.systems["000"] = SystemState(position="000", system_id="107")
    base.decks.exploration_deck["cultural"] = [card]
    opened = exploration.begin_exploration(base, registry, "p1", "000", [_CULT])
    drawn = exploration.draw(opened, registry, _CULT)

    draw_entry = derive_activity(f"exploration:draw:{_CULT}", opened, drawn)
    assert draw_entry is not None
    named = [
        (fact.type, fact.player_id, fact.value)
        for fact in draw_entry.facts
        if fact.type in ("explore_card", "card_revealed")
    ]
    assert named == [
        ("explore_card", "p1", card),
        ("card_revealed", "p1", card),
    ]
    assert (draw_entry.subject, draw_entry.detail, draw_entry.actor_id) == (
        card,
        _CULT,
        "p1",
    )

    option = next(o for o in exploration.options_for(drawn, registry) if o.enabled)
    param = option.params[0][0] if option.params else None
    resolved = exploration.resolve(drawn, registry, option.id, param)
    resolve_entry = derive_activity(f"exploration:resolve:{option.id}", drawn, resolved)
    assert resolve_entry is not None
    assert not [
        fact
        for fact in resolve_entry.facts
        if fact.type in ("explore_card", "card_revealed")
    ]
    assert (resolve_entry.subject, resolve_entry.actor_id) == (card, "p1")


def test_resource_unit_and_table_facts_from_diff() -> None:
    from src.core.game_state import SystemState

    before = _state()
    after = _state()
    before.systems["101"] = SystemState(position="101", system_id="27")
    after.systems["101"] = SystemState(
        position="101", system_id="27", space_units={"p1": {"cruiser": 2}}, command_tokens=["p1"]
    )
    after.players["p1"].commodities = 2
    after.players["p1"].tactical_cc = 2
    after.players["p1"].relics = ["the_crown_of_emphidia"]
    after.players["p1"].private.action_cards = ["a", "b"]
    after.decks.agenda_laws["minister_of_policy"] = "p2"

    entry = derive_activity("tactical:produce:101", before, after)
    assert entry is not None
    got = {(f.type, f.player_id, f.value, f.delta) for f in entry.facts}
    assert ("units", "p1", "cruiser", 2) in got
    assert ("commodities", "p1", None, 2) in got
    assert ("cc", "p1", "tactical_cc", -1) in got
    assert ("hand", "p1", "action_cards", 2) in got
    assert ("system_token", "p1", "101", None) in got
    assert ("relic", "p1", "the_crown_of_emphidia", None) in got
    assert ("law_enacted", None, "minister_of_policy", None) in got


def test_uzycie_lidera_i_purge_w_feedzie() -> None:
    """RULES.md 61.3: użycie komponentu frakcji + zmiana stanu lidera (purge) jako fakt."""
    before = _state()
    after = _state()
    after.players["p1"].leader_states = {"arborechero": "purged"}
    entry = derive_activity("component-use:leader:arborechero", before, after)
    assert entry is not None
    assert entry.action == "component.use"
    assert entry.subject == "arborechero" and entry.detail == "leader"
    facts = [(f.type, f.value, f.detail) for f in entry.facts]
    assert ("leader", "arborechero", "purged") in facts


def test_zagrana_notka_w_feedzie() -> None:
    """RULES.md 61.2: zagrana notka jest jawna (aktor = grający, nie aktywny gracz)."""
    entry = derive_activity("promissory:p2:green_cf", _state(), _state())
    assert entry is not None
    assert entry.action == "promissory.play"
    assert entry.actor_id == "p2" and entry.subject == "green_cf"


def test_stol_transakcji_w_feedzie() -> None:
    """RULES.md 47.1b: usiadł / umowa / wstał w feedzie; kładzenie rzeczy i Ready - nie."""
    opened = derive_activity("transaction-table:opened:p2:p1", _state(), _state())
    assert opened is not None
    assert (opened.action, opened.actor_id, opened.target_id) == (
        "transaction.opened", "p2", "p1"
    )
    agreed = derive_activity("transaction-table:agreed:p1:p2", _state(), _state())
    assert agreed is not None and agreed.action == "transaction.agreed"
    closed = derive_activity("transaction-table:closed:p1:p2", _state(), _state())
    assert closed is not None and closed.action == "transaction.closed"
    assert derive_activity("transaction-table:side:p1:p2", _state(), _state()) is None


def test_promise_adds_a_debt_fact() -> None:
    """RULES.md 47.1c: promise rows exchanged at the table surface as debt facts (kinds)."""
    before = _state()
    after = before.clone()
    after.debt_tokens = {"p2": {"p1": {"tg": 2, "commodities": 1}}}
    entry = derive_activity("transaction-table:agreed:p1:p2", before, after)
    assert entry is not None
    facts = [
        (f.player_id, f.value, f.detail, f.delta)
        for f in entry.facts
        if f.type == "debt"
    ]
    assert facts == [
        ("p1", "p2", "commodities", 1),
        ("p1", "p2", "tg", 2),
    ]


@pytest.mark.parametrize("private", [False, True])
def test_promise_entries_public_and_private(private: bool) -> None:
    """RULES.md 47.9: given, kept, broken; a private one names the two players and no content."""
    detail = "private" if private else None
    start = _state()
    given = promises.give(
        start, "p1", "p2", PromiseTerms(text="no attack", tg=2), private=private
    )
    entry = derive_activity(
        settle_labels.deal_step("promise", "give", "p1", "p2", private=private), start, given
    )
    assert entry is not None
    assert (entry.action, entry.actor_id, entry.target_id, entry.detail) == (
        "promise.give", "p1", "p2", detail
    )
    facts = {(f.type, f.player_id, f.value, f.detail, f.delta) for f in entry.facts}
    assert facts == (set() if private else {
        ("promise", "p1", "p2", "no attack", None), ("debt", "p1", "p2", "tg", 2)
    })
    results: tuple[Literal["kept", "broken"], ...] = ("kept", "broken")
    for result in results:
        closed = promises.close(given, "p2", 1, result)
        label = settle_labels.deal_step("promise", result, "p2", "p1", private=private)
        entry = derive_activity(label, given, closed)
        assert entry is not None
        assert (entry.action, entry.actor_id, entry.target_id, entry.detail) == (
            f"promise.{result}", "p2", "p1", detail
        )
        told = {f.type for f in entry.facts}
        # Broken: the tokens stay, so there is no debt fact.
        assert told == (
            set() if private else {"promise", "debt"} if result == "kept" else {"promise"}
        )


@pytest.mark.parametrize("private", [False, True])
@pytest.mark.parametrize(
    ("kind", "verb"),
    [
        ("promise", "give"), ("promise", "kept"), ("promise", "broken"), ("promise", "reveal"),
        ("promise", "settle"), ("proposal", "create"), ("proposal", "change"),
        ("proposal", "agree"), ("proposal", "decline"),
    ],
)
def test_every_deal_label_names_the_two_players(
    kind: Literal["promise", "proposal"], verb: str, private: bool
) -> None:
    label = settle_labels.deal_step(kind, verb, "p2", "p1", private=private)
    entry = derive_activity(label, _state(), _state())
    assert entry is not None
    assert (entry.kind, entry.action) == ("economy", f"{kind}.{verb}")
    assert (entry.actor_id, entry.target_id) == ("p2", "p1")
    assert entry.detail == ("private" if private else None)
    assert entry.facts == []


def test_revealed_and_settled_private_promise() -> None:
    """RULES.md 47.9: showing it tells the text, paying it back by hand tells nothing."""
    state = promises.give(
        _state(), "p1", "p2", PromiseTerms(text="no attack", tg=2), private=True
    )
    settled = debt.return_debt_tokens(state, "p2", "p1", 1, private=True)
    entry = derive_activity(
        settle_labels.deal_step("promise", "settle", "p2", "p1", private=True), state, settled
    )
    assert entry is not None and entry.facts == []
    broken = promises.close(state, "p2", 1, "broken")
    shown = promises.reveal(broken, "p2", 1)
    entry = derive_activity(
        settle_labels.deal_step("promise", "reveal", "p2", "p1", private=False), broken, shown
    )
    assert entry is not None
    assert [(f.type, f.player_id, f.value, f.detail, f.delta) for f in entry.facts] == [
        ("promise", "p1", "p2", "no attack", None)
    ]


def test_transakcja_w_agendzie_aktor_z_etykiety() -> None:
    """RULES.md 47.5: w agendzie stroną nie jest aktywny - aktor z etykiety commitu."""
    entry = derive_activity("transaction:p1:p3", _state(), _state())
    assert entry is not None
    assert (entry.action, entry.actor_id, entry.target_id) == ("transaction", "p3", "p1")


def _battle_states() -> tuple[GameState, GameState]:
    """Walka kosmiczna p1 vs p2 w systemie 101: przed przypisaniem strat p2 i po nim."""
    from src.core.game_state import ActiveCombat, SystemState

    before = _state()
    before.systems["101"] = SystemState(
        position="101", system_id="27",
        space_units={"p1": {"cruiser": 2}, "p2": {"destroyer": 2}},
    )
    before.active_combat = ActiveCombat(
        kind="space", position="101", attacker="p1", defender="p2", round=2
    )
    after = before.clone()
    after.systems["101"].space_units["p2"] = {"destroyer": 1}
    return before, after


def test_straty_w_rundzie_walki_maja_nazwe_bitwy() -> None:
    before, after = _battle_states()
    entry = derive_activity("battle:assign:p2", before, after)
    assert entry is not None
    assert (entry.kind, entry.action) == ("combat", "combat.losses")
    assert (entry.actor_id, entry.target_id) == ("p2", "p1")
    assert (entry.subject, entry.detail) == ("space", "101")
    assert ("units", "p2", "destroyer", -1) in {
        (f.type, f.player_id, f.value, f.delta) for f in entry.facts
    }


def test_rzut_bez_skutku_nie_trafia_do_feedu() -> None:
    before, _ = _battle_states()
    assert derive_activity("battle:roll", before, before.clone()) is None


def test_zamkniecie_walki_daje_podsumowanie() -> None:
    before, _ = _battle_states()
    assert before.active_combat is not None
    before.active_combat.log = [
        {"round": 1, "phase": "COMBAT", "losses": {"p2": {"destroyer": 1}}},
        {"round": 2, "phase": "COMBAT", "losses": {"p1": {"cruiser": 1}, "p2": {"destroyer": 1}}},
    ]
    before.active_combat.winner = "p1"
    before.active_combat.outcome = "winner"
    after = before.clone()
    after.active_combat = None
    entry = derive_activity("battle:close", before, after)
    assert entry is not None
    assert entry.action == "combat.end"
    assert (entry.subject, entry.detail) == ("space", "101")
    got = {(f.type, f.player_id, f.value, f.delta, f.detail) for f in entry.facts}
    assert ("battle_result", "p1", None, 2, "winner") in got
    assert ("units", "p2", "destroyer", -2, None) in got
    assert ("units", "p1", "cruiser", -1, None) in got


def test_zamkniecie_walki_z_odwrotem_daje_fakt_battle_retreat() -> None:
    """T-0561: a Skilled Retreat draw carries one ``battle_retreat`` fact per retreated player."""
    before, _ = _battle_states()
    assert before.active_combat is not None
    before.active_combat.log = [
        {"round": 1, "phase": "COMBAT", "losses": {"p1": {"cruiser": 1}, "p2": {"destroyer": 1}}},
    ]
    before.active_combat.winner = None
    before.active_combat.outcome = "draw"
    # Two retreated players, inserted out of order: facts come out sorted by player.
    before.active_combat.retreated = {"p2": "000", "p1": "102"}
    after = before.clone()
    after.active_combat = None
    entry = derive_activity("battle:close", before, after)
    assert entry is not None
    assert entry.action == "combat.end"
    retreats = [(f.player_id, f.value) for f in entry.facts if f.type == "battle_retreat"]
    assert retreats == [("p1", "102"), ("p2", "000")]


def test_rider_pokazuje_przewidziany_wynik() -> None:
    """RULES.md 51.6: zagrany rider jest jawny - feed mówi, NA JAKI wynik go zagrano."""
    from src.core.game_state import ActiveEffect

    before = _state()
    before.phase = Phase.AGENDA
    before.players["p1"].private.action_cards = ["trade_rider"]
    after = _state()
    after.phase = Phase.AGENDA
    after.decks.action_card_discard = ["trade_rider"]
    after.active_effects = [
        ActiveEffect(id="fx1", key="action_cards:trade_rider", scope="agenda", owner="p1",
                     data={"outcome": "for"})
    ]
    entry = derive_activity("action-card:play:trade_rider", before, after)
    assert entry is not None
    riders = [(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "rider"]
    assert riders == [("p1", "trade_rider", "for")]


def test_rider_settled_pokazuje_kolejnosc_i_trafienie() -> None:
    """R_agenda_phase notes/8-9: rozstrzygnięty rider to linia feedu (delta 1 = trafiony)."""
    from src.core.game_state import AgendaPhaseState

    def agenda(*riders: dict[str, object]) -> AgendaPhaseState:
        return AgendaPhaseState(
            agenda_id="regulations",
            resolved_outcome="for",
            history=[
                {"number": 1, "agenda": "regulations", "outcome": "for", "riders": list(riders)}
            ],
        )

    before = _state()
    before.phase = Phase.AGENDA
    before.agenda = agenda()
    after = _state()
    after.phase = Phase.AGENDA
    after.agenda = agenda(
        {"player": "p1", "card": "trade_rider", "predicted": "for", "correct": True},
        {"player": "p2", "card": "imp_rider", "predicted": "against", "correct": False},
    )
    entry = derive_activity("agenda:rider:p1", before, after)
    assert entry is not None
    assert (entry.kind, entry.action, entry.actor_id) == ("scoring", "agenda.rider", "p1")
    settled = [
        (f.player_id, f.value, f.detail, f.delta) for f in entry.facts
        if f.type == "rider_settled"
    ]
    assert settled == [
        ("p1", "trade_rider", "for", 1),
        ("p2", "imp_rider", "against", 0),
    ]


def test_wejscie_fracture_jako_fakt() -> None:
    """RULES.md 64: wejście The Fracture do gry to fakt feedu (kluczowy moment dla wszystkich)."""
    before = _state()
    after = _state()
    after.fracture.in_play = True
    after.fracture.entered_by = "p2"
    entry = derive_activity("expedition:breakthrough:p2", before, after)
    assert entry is not None
    assert ("fracture_entered", "p2") in {(f.type, f.player_id) for f in entry.facts}
    # Fracture już w grze -> brak ponownego faktu.
    again = derive_activity("expedition:breakthrough:p2", after, after.model_copy(deep=True))
    assert again is None or all(f.type != "fracture_entered" for f in again.facts)


def test_breakthrough_unlock_names_the_card(registry: StaticDataRegistry) -> None:
    """Gaining a breakthrough carries the card id in ``value`` (T-0105) — feed and scene name it."""
    from src.core import rules_hooks

    rules_hooks.bind_registry(registry)
    before = _state()
    after = _state()
    after.players["p2"].breakthrough_unlocked = True  # p2 = Sol
    entry = derive_activity("expedition:breakthrough:p2", before, after)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "breakthrough_unlocked")
    assert (fact.player_id, fact.value) == ("p2", "solbt")


def test_component_use_by_non_active_player() -> None:
    """Quash / Instinct Training używa gracz nieaktywny: aktorem jest on (RULES.md 62.9)."""
    before = _state()
    after = _state()
    entry = derive_activity("component-use:ability:quash:p2", before, after)
    assert entry is not None and entry.actor_id == "p2"


def test_bohater_dolaczony_do_planety_ma_sprawce_i_fakt_attached() -> None:
    """Geoform (Ul the Progenitor) nie purge'uje karty - scena bohatera (RULES.md 64) startuje
    z faktu ``attached`` i sprawcy wpisu."""
    before = _state()
    after = _state()
    after.planet_attachments["elysium"] = ["titanshero"]
    entry = derive_activity("component-use:leader:titanshero", before, after)
    assert entry is not None
    assert entry.actor_id == "p1"
    facts = {(f.type, f.value, f.detail) for f in entry.facts}
    assert ("attached", "titanshero", "elysium") in facts


def _system(position: str, **kw: object) -> SystemState:
    return SystemState(position=position, system_id="2" + position[-1], **kw)  # type: ignore[arg-type]


def test_obszar_bohatera_zetony_i_jednostki() -> None:
    """Użycie bohatera dopisuje fakty ``area`` (miejsce efektu na planszy, RULES.md 64.4)."""
    before = _state()
    before.players["p1"].leader_states["solhero"] = "unlocked"
    before.systems["101"] = _system("101", command_tokens=["p1"])
    before.systems["102"] = _system("102", space_units={"p2": {"fighter": 2}})
    after = _state()
    after.players["p1"].leader_states["solhero"] = "purged"
    after.systems["101"] = _system("101")
    after.systems["102"] = _system("102", space_units={"p1": {"dreadnought": 1}})
    entry = derive_activity("component-use:leader:solhero:p1", before, after)
    assert entry is not None
    areas = {(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "area"}
    assert areas == {("p1", "101", "token_removed"), ("p2", "102", "loss"), ("p1", "102", "gain")}


def test_bez_bohatera_brak_faktow_obszaru() -> None:
    before = _state()
    before.systems["102"] = _system("102")
    after = _state()
    after.systems["102"] = _system("102", space_units={"p1": {"dreadnought": 1}})
    entry = derive_activity("tactical:produce", before, after)
    assert entry is None or not [f for f in entry.facts if f.type == "area"]


def test_ruch_floty_i_desant_maja_cel_i_liczby() -> None:
    """Ruch i desant nie zmieniają sum jednostek — osobne fakty ``moved`` i ``landed``."""
    before = _state()
    after = _state()
    def system(pos: str, cruisers: int = 0) -> SystemState:
        units = {"p1": {"cruiser": cruisers}} if cruisers else {}
        return SystemState(position=pos, system_id="27", space_units=units)

    before.systems["101"], before.systems["102"] = system("101", 2), system("102")
    after.systems["101"], after.systems["102"] = system("101", 1), system("102", 1)
    after.active_system = "102"
    move = derive_activity("tactical:move:101", before, after)
    assert move is not None
    assert [(f.type, f.value, f.delta, f.detail) for f in move.facts if f.type == "moved"] == [
        ("moved", "cruiser", 1, "102")
    ]

    land_before = _state()
    land_after = _state()
    land_after.active_system = "102"
    land_before.systems["102"] = SystemState(position="102", system_id="28")
    land_after.systems["102"] = SystemState(
        position="102", system_id="28", planet_units={"lodor": {"p1": {"infantry": 3}}}
    )
    land = derive_activity("invasion:commit", land_before, land_after)
    assert land is not None
    assert [(f.value, f.delta, f.detail) for f in land.facts if f.type == "landed"] == [
        ("infantry", 3, "lodor")
    ]


def test_ruch_floty_niesie_trase_i_ladunek_do_odtworzenia_lotu() -> None:
    """``tactical.move`` carries the route (``move_route``) and cargo (``carried``) of the move,
    so every client can replay the physical flight; another player's stale record is ignored."""
    before = _state()
    after = _state()
    before.systems["202"] = SystemState(
        position="202", system_id="27", space_units={"p1": {"carrier": 1, "infantry": 2}}
    )
    after.systems["202"] = SystemState(position="202", system_id="27")
    after.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"carrier": 1, "infantry": 2}}
    )
    after.active_system = "000"
    after.last_move = MoveRecord(
        player_id="p1", route=["202", "101", "000"], hops=["lane", "wormhole"],
        anomalies={"101": ["GRAVITY_RIFT"]}, ships={"carrier": 1},
        cargo=[MoveCargo(base_type="infantry", count=2, from_position="202")],
    )
    entry = derive_activity("tactical:move:202", before, after)
    assert entry is not None
    route = [f for f in entry.facts if f.type == "move_route"]
    assert [(f.player_id, f.route, f.hops, f.anomalies) for f in route] == [
        ("p1", ["202", "101", "000"], ["lane", "wormhole"], {"101": ["GRAVITY_RIFT"]})
    ]
    assert [(f.value, f.delta, f.detail) for f in entry.facts if f.type == "carried"] == [
        ("infantry", 2, "space")
    ]

    after.last_move = after.last_move.model_copy(update={"player_id": "p2"})
    other = derive_activity("tactical:move:202", before, after)
    assert other is not None
    assert not [f for f in other.facts if f.type in ("move_route", "carried")]


def test_ruch_floty_niesie_straty_w_gravity_rift() -> None:
    """Ships (and their cargo) a gravity rift removed on the move become ``rift_lost`` facts
    naming the rift system, so clients replay them being swallowed there."""
    before = _state()
    after = _state()
    before.systems["202"] = SystemState(
        position="202", system_id="27", space_units={"p1": {"carrier": 2, "fighter": 1}}
    )
    after.systems["202"] = SystemState(position="202", system_id="27")
    after.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"carrier": 1}}
    )
    after.active_system = "000"
    after.last_move = MoveRecord(
        player_id="p1", route=["202", "101", "000"], hops=["lane", "lane"],
        anomalies={"101": ["GRAVITY_RIFT"]}, ships={"carrier": 1},
        lost=[
            MoveLoss(base_type="carrier", count=1, at="101"),
            MoveLoss(base_type="fighter", count=1, at="101"),
        ],
    )
    entry = derive_activity("tactical:move:202", before, after)
    assert entry is not None
    assert [(f.value, f.delta, f.detail) for f in entry.facts if f.type == "rift_lost"] == [
        ("carrier", 1, "101"),
        ("fighter", 1, "101"),
    ]


def test_ruch_floty_niesie_uzycie_gravity_drive() -> None:
    """A ship type that spent Gravity Drive on the move becomes a ``gravity_drive`` fact, so
    clients replay the ship with its gravity field."""
    before = _state()
    after = _state()
    before.systems["202"] = SystemState(
        position="202", system_id="27", space_units={"p1": {"cruiser": 1}}
    )
    after.systems["202"] = SystemState(position="202", system_id="27")
    after.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"cruiser": 1}}
    )
    after.active_system = "000"
    after.last_move = MoveRecord(
        player_id="p1", route=["202", "101", "000"], hops=["lane", "lane"],
        ships={"cruiser": 1}, boosted=["cruiser"],
    )
    entry = derive_activity("tactical:move:202", before, after)
    assert entry is not None
    assert [(f.player_id, f.value) for f in entry.facts if f.type == "gravity_drive"] == [
        ("p1", "cruiser")
    ]


def test_dominus_orb_move_fact_names_its_source() -> None:
    """The PAX Dominus Orb rides the shared one-ship boost; its fact names the relic, not Gravity
    Drive (T-0120 review)."""
    from src.core import active_effects

    before = _state()
    after = _state()
    after.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"cruiser": 1}}
    )
    after.active_system = "000"
    after.last_move = MoveRecord(
        player_id="p1", route=["202", "101", "000"], hops=["lane", "lane"],
        ships={"cruiser": 1}, boosted=["cruiser"],
    )
    active_effects.add_effect(
        after, "relics:dominusorb:move", Duration.TACTICAL_ACTION, owner="p1"
    )
    entry = derive_activity("tactical:move:202", before, after)
    assert entry is not None
    facts = [f for f in entry.facts if f.type == "gravity_drive"]
    assert [(f.value, f.detail) for f in facts] == [("cruiser", "relics:dominusorb")]


def test_bulk_relic_ready_emits_one_fact_per_relic() -> None:
    """The status phase readies every relic: each one is a ``relic`` / ``ready`` fact."""
    before = _state()
    before.players["p1"].relics = ["codex", "obsidian"]
    before.players["p1"].exhausted_relics = ["codex", "obsidian"]
    after = _state()
    after.players["p1"].relics = ["codex", "obsidian"]
    entry = derive_activity("phase:next", before, after)
    assert entry is not None
    ready = [
        f.value for f in entry.facts if f.type == "relic" and f.detail == "ready"
    ]
    assert ready == ["codex", "obsidian"]


def test_purging_an_exhausted_relic_is_lost_without_a_ready_fact() -> None:
    before = _state()
    before.players["p1"].relics = ["codex"]
    before.players["p1"].exhausted_relics = ["codex"]
    after = _state()
    entry = derive_activity("relic:codex", before, after)
    assert entry is not None
    relic_facts = [f for f in entry.facts if f.type == "relic"]
    assert [(f.value, f.detail) for f in relic_facts] == [("codex", "lost")]


def test_forgotten_give_reaches_the_feed_at_both_ends() -> None:
    """T-0246: giving The Forgotten away is a lost/gained pair; the receiver gets it exhausted."""
    before = _state()
    before.players["p1"].relics = ["sigma_forgotten"]
    before.players["p1"].exhausted_relics = ["sigma_forgotten"]
    after = before.clone()
    after.players["p1"].relics = []
    after.players["p1"].exhausted_relics = []
    after.players["p2"].relics = ["sigma_forgotten"]
    after.players["p2"].exhausted_relics = ["sigma_forgotten"]
    entry = derive_activity("relic:sigma_forgotten", before, after)
    assert entry is not None
    facts = [
        (f.player_id, f.value, f.detail)
        for f in entry.facts
        if f.type == "relic"
    ]
    assert facts == [
        ("p1", "sigma_forgotten", "lost"),
        ("p2", "sigma_forgotten", "gained"),
        ("p2", "sigma_forgotten", "exhausted"),
    ]


def test_second_shard_copy_is_its_own_gain_fact_with_a_copy_number() -> None:
    """T-0245: two Shard of the Throne copies are two cards - gaining the second is visible."""
    before = _state()
    before.players["p1"].relics = ["shard"]
    before.players["p1"].relic_copies = {"shard": [1]}
    after = before.clone()
    after.players["p1"].relics = ["shard", "shard"]
    after.players["p1"].relic_copies = {"shard": [1, 3]}
    entry = derive_activity("decks:draw-relic", before, after)
    assert entry is not None
    gained = [f for f in entry.facts if f.type == "relic" and f.detail == "gained"]
    assert [(f.value, f.copy_number) for f in gained] == [("shard", 3)]


def test_shard_transfer_names_the_same_copy_at_both_ends() -> None:
    before = _state()
    before.players["p1"].relics = ["shard"]
    before.players["p1"].relic_copies = {"shard": [2]}
    after = before.clone()
    after.players["p1"].relics = []
    after.players["p1"].relic_copies = {}
    after.players["p2"].relics = ["shard"]
    after.players["p2"].relic_copies = {"shard": [2]}
    entry = derive_activity("control:planet-gained", before, after)
    assert entry is not None
    moved = [
        (f.player_id, f.value, f.detail, f.copy_number)
        for f in entry.facts
        if f.type == "relic"
    ]
    assert moved == [("p1", "shard", "lost", 2), ("p2", "shard", "gained", 2)]


def test_strzal_space_cannon_niesie_grupy_rzutow_do_odtworzenia() -> None:
    """``spacecannon.fire`` carries one ``cannon_shot`` per roll group (shooter system and zone,
    target player, hits) so every client can replay the volley; a pass carries none."""
    import json

    before = _state()
    after = _state()
    after.active_system = "000"
    entry_log = {
        "roller": "p1", "target": "p2", "hits": 2, "passed": False, "destroyed": {},
        "rolls": [
            {"baseType": "pds", "zone": "lodor", "position": "000", "hits": 2, "dice": [9, 10]},
            {"baseType": "pds", "zone": "space", "position": "101", "hits": 0, "dice": [3]},
        ],
    }
    after.space_cannon_log = json.dumps([entry_log])
    fired = derive_activity("space-cannon:fire:p1", before, after)
    assert fired is not None
    shots = [f for f in fired.facts if f.type == "cannon_shot"]
    assert [(f.player_id, f.value, f.detail, f.delta, f.dice, f.route) for f in shots] == [
        ("p1", "p2", "lodor", 2, 2, ["000", "000"]),
        ("p1", "p2", "space", 0, 1, ["101", "000"]),
    ]

    after.space_cannon_log = json.dumps([{**entry_log, "passed": True}])
    passed = derive_activity("space-cannon:fire:p1", before, after)
    assert passed is not None
    assert not [f for f in passed.facts if f.type == "cannon_shot"]


def test_straty_neutralnych_w_feedzie_maja_fakty_jednostek() -> None:
    """Neutral units have no ``state.players`` entry, yet losses of neutral ships/ground forces
    are visible effects (Space Cannon and Bombardment outside combat, R_neutral_units notes/10.1):
    the ``units`` fact names the ``neutral`` owner, so the feed shows what the speaker destroyed."""
    before = _state()
    before.systems["000"] = SystemState(
        position="000", system_id="18",
        space_units={"neutral": {"destroyer": 1, "cruiser": 1}},
    )
    after = _state()
    after.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"neutral": {"destroyer": 1}}
    )
    after.active_system = "000"
    entry = derive_activity("space-cannon:assign:neutral", before, after)
    assert entry is not None
    assert (entry.kind, entry.action) == ("combat", "spacecannon.losses")
    assert [
        (f.type, f.player_id, f.value, f.delta) for f in entry.facts if f.type == "units"
    ] == [("units", "neutral", "cruiser", -1)]


def test_creuss_wormhole_token_facts_carry_the_system() -> None:
    """Creuss wormhole token placed / moved (RULES.md 62.19): facts name the system position, so
    the feed and the board effect (KeyMoment ``wormhole``) know where it opened and left."""
    before = _state()
    before.systems = {
        "101": SystemState(position="101", system_id="19",
                           faction_tokens={"space": {"creussalpha": "p1"}}),
        "102": SystemState(position="102", system_id="20"),
    }
    after = before.model_copy(deep=True)
    after.systems["101"].faction_tokens = {}
    after.systems["102"].faction_tokens = {"space": {"creussalpha": "p1"}}
    entry = derive_activity("component:wg", before, after)
    assert entry is not None
    found = {(f.type, f.value, f.detail, f.position) for f in entry.facts
             if f.type.startswith("faction_token")}
    assert found == {
        ("faction_token", "creussalpha", "space", "102"),
        ("faction_token_removed", "creussalpha", "space", "101"),
    }


def test_multiverse_shift_frontier_w_feedzie_i_obszar() -> None:
    """Multiverse Shift (RULES.md 62.20): one counted fact + areas frontier / explore."""
    from src.core.game_state import ExplorationState, ExploreCurrent

    before = _state()
    before.players["p1"].leader_states["empyreanhero"] = "unlocked"
    before.systems["101"] = _system("101")
    before.systems["102"] = _system("102")
    before.systems["103"] = SystemState(position="103", system_id="47", frontier_token=True)
    after = _state()
    after.players["p1"].leader_states["empyreanhero"] = "purged"
    after.systems["101"] = SystemState(position="101", system_id="27", frontier_token=True)
    after.systems["102"] = SystemState(position="102", system_id="27", frontier_token=True)
    after.systems["103"] = SystemState(position="103", system_id="47")
    after.exploration = ExplorationState(
        player_id="p1", position="103", frontier_queue=["102"],
        current=ExploreCurrent(planet="", deck="frontier", card_id="urf1"),
    )
    entry = derive_activity("component-use:leader:empyreanhero:p1", before, after)
    assert entry is not None
    assert [f.delta for f in entry.facts if f.type == "frontier_tokens"] == [2]
    areas = {(f.value, f.detail) for f in entry.facts if f.type == "area"}
    expected = {("101", "frontier"), ("102", "frontier"), ("103", "explore"), ("102", "explore")}
    assert expected <= areas


def test_void_tether_na_granicy_w_feedzie() -> None:
    """A Void Tether is a faction token in the border zone ``border:<other>`` (RULES.md 62.20)."""
    before = _state()
    before.systems["101"] = _system("101")
    after = _state()
    after.systems["101"] = _system("101")
    after.systems["101"].faction_tokens = {"border:102": {"voidtether": "p1"}}
    entry = derive_activity("offers:accept", before, after)
    assert entry is not None
    found = [(f.type, f.value, f.detail, f.position) for f in entry.facts
             if f.type == "faction_token"]
    assert found == [("faction_token", "voidtether", "border:102", "101")]


def test_nomad_time_warp_obszar_i_trade_goods_na_agencie() -> None:
    """Time Warp names its systems on the ACTION entry - its own effect is the in-play marker and
    the use, and the round-end purge adds no areas (RULES.md 62.21); Artuno's trade goods on the
    card are a ``leader_tg`` fact."""
    from src.core import faction_components, rules_hooks

    registry = StaticDataRegistry()
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(registry)
    try:
        state = GameState(
            round_number=2,
            phase=Phase.ACTION,
            active_player_id="p1",
            seating_order=["p1", "p2"],
            players={
                "p1": PlayerState(player_id="p1", faction="nomad", color="green"),
                "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
            },
            systems={
                # 101: the flagship's system also holds a Nomad command token (the flagship wins
                # the label); 102: only a command token - the other Time Warp area.
                "101": SystemState(
                    position="101", system_id="53",
                    command_tokens=["p1"], space_units={"p1": {"flagship": 1}},
                ),
                "102": SystemState(
                    position="102", system_id="46", command_tokens=["p1"],
                ),
            },
        )
        state.players["p1"].leader_states = {"nomadhero": "unlocked"}
        before = state.clone()
        after, _implemented = faction_components.play(
            state, registry, "p1", "leader", "nomadhero"
        )
    finally:
        rules_hooks.bind_registry(previous)
    entry = derive_activity("component-use:leader:nomadhero:p1", before, after)
    assert entry is not None
    areas = {(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "area"}
    assert areas == {("p1", "101", "time_warp"), ("p1", "102", "time_warp_token")}
    stash = _state()
    stash.players["p1"].leader_trade_goods = {"nomadagentartuno": 3}
    entry = derive_activity("offers:accept", _state(), stash)
    assert entry is not None
    assert [(f.value, f.delta) for f in entry.facts if f.type == "leader_tg"] == [
        ("nomadagentartuno", 3)
    ]


def test_yssaril_kyver_obszar_i_notatka_bez_kart() -> None:
    """Kyver names every rival home system (``areas`` of its effect - KeyMoment board FX); the
    looks of So Ata / Mageon Implants are ability notes that never name a card (RULES.md 62.22)."""
    from src.core import ability_notes, active_effects
    from src.core.game_events import Duration

    before = _state()
    before.players["p1"].leader_states["yssarilhero"] = "unlocked"
    after = _state()
    after.players["p1"].leader_states["yssarilhero"] = "purged"
    active_effects.add_effect(after, "leaders:yssarilhero:guild_of_spies", Duration.TURN,
                              owner="p1", data={"areas": {"104": "kyver"}, "shown": {}})
    entry = derive_activity("component-use:leader:yssarilhero:p1", before, after)
    assert entry is not None
    areas = {(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "area"}
    assert areas == {("p1", "104", "kyver")}
    looked = _state()
    looked.players["p2"].private.action_cards = ["sabotage1"]
    seen = looked.clone()
    ability_notes.note(seen, "p1", "leaders:yssarilcommander", "looks at Sol's action cards")
    entry = derive_activity("offers:accept", looked, seen)
    assert entry is not None
    notes = [f for f in entry.facts if f.type == "ability_used"]
    assert [(f.value, f.detail) for f in notes] == [
        ("leaders:yssarilcommander", "looks at Sol's action cards")
    ]
    assert all("sabotage" not in str(f.model_dump()) for f in entry.facts)


def test_boost_request_feed(registry: StaticDataRegistry) -> None:
    """RULES.md 54.15: a boost request is public table talk - who asked whom, for what, paying."""
    from src.core import rules_hooks
    from tests.test_cooperative import _activated, _request

    rules_hooks.bind_registry(registry)
    before = _activated(registry)
    after = _request(before, registry, tg=2)
    boost_id = before.boosts[0].id
    entry = derive_activity(f"boost:request:p2:{boost_id}:2", before, after)
    assert entry is not None and entry.action == "boost.request"
    assert (entry.actor_id, entry.target_id, entry.subject, entry.detail) == (
        "p2", "p1", "saaragent", "2"
    )
    assert derive_activity("boost:request:p2:nope:0", before, before) is None


def test_boost_request_points_at_the_requesters_own_deal() -> None:
    """Two pending requests for one boost id: the label's requester picks its own deal."""
    from src.core.game_state import PendingOffer

    before = _state()
    after = before.clone()
    after.pending_offers = [
        PendingOffer(
            id="of1", player_id="p2", event="boost", moment="request", hook_seq=0,
            ctx={"__deal": {
                "boost": "b1", "requester": "p1", "owner": "p2",
                "source": "leaders:otherleader",
            }},
        ),
        PendingOffer(
            id="of2", player_id="p1", event="boost", moment="request", hook_seq=0,
            ctx={"__deal": {
                "boost": "b1", "requester": "p2", "owner": "p1",
                "source": "leaders:saaragent",
            }},
        ),
    ]
    entry = derive_activity("boost:request:p2:b1:2", before, after)
    assert entry is not None
    assert (entry.action, entry.actor_id, entry.target_id, entry.subject) == (
        "boost.request", "p2", "p1", "saaragent"
    )


def test_nekro_devour_world_obszar_planeta_i_notatki() -> None:
    """Devour World names the system (``area`` nekro_devour) and the planet (``hero_planet``) for
    the KeyMoment board FX; Valefar copies / Propagation are ability notes (RULES.md 62.24)."""
    from src.core import ability_notes, active_effects
    from src.core.game_events import Duration

    before = _state()
    before.players["p1"].leader_states["nekrohero"] = "unlocked"
    after = _state()
    after.players["p1"].leader_states["nekrohero"] = "purged"
    active_effects.add_effect(after, "leaders:nekrohero:devour", Duration.TURN, owner="p1",
                              data={"areas": {"105": "nekro_devour"}, "planets": ["wellon"]})
    ability_notes.note(after, "p1", "technologies:vax", "copies Advanced Carrier II (Sol)")
    entry = derive_activity("component-use:leader:nekrohero:p1", before, after)
    assert entry is not None
    areas = {(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "area"}
    assert ("p1", "105", "nekro_devour") in areas
    assert [f.value for f in entry.facts if f.type == "hero_planet"] == ["wellon"]
    notes = [(f.value, f.detail) for f in entry.facts if f.type == "ability_used"]
    assert ("technologies:vax", "copies Advanced Carrier II (Sol)") in notes


# ------------------------------------------------------------------ Council Keleres (62.25)


def test_keleres_executive_agenda_i_puste_prawa() -> None:
    """Executive Order opens an agenda in the action phase; Law's Order blanks every law;
    Xander lets a player spend commodities - each has its own fact, not a generic "effect"."""
    from src.core.game_state import ActiveEffect, AgendaPhaseState

    before = _state()
    after = _state()
    after.agenda = AgendaPhaseState(executive="p1", agenda_id="mutiny")
    after.active_effects = [
        ActiveEffect(id="fx1", key="abilities:laws_order", scope="turn", owner=None,
                     data={"laws_blank": True, "by": "p1"}),
        ActiveEffect(id="fx2", key="leaders:keleresagent:commodities", scope="game",
                     owner="p2", data={"commodities_as_trade_goods": True}),
        ActiveEffect(id="fx3", key="technologies:asn:used", scope="turn", owner="p1",
                     data={"silent": True}),
    ]
    entry = derive_activity("tactical:component-action", before, after)
    assert entry is not None
    facts = {(f.type, f.player_id, f.value) for f in entry.facts}
    assert ("executive_agenda", "p1", "mutiny") in facts
    assert ("laws_blanked", "p1", "abilities:laws_order") in facts
    assert ("commodities_as_tg", "p2", "leaders:keleresagent:commodities") in facts
    assert not [f for f in entry.facts if f.type == "effect"]  # all three are not generic


def test_keleres_rider_jako_rider() -> None:
    from src.core.game_state import ActiveEffect, AgendaPhaseState

    before = _state()
    before.phase = Phase.AGENDA
    after = _state()
    after.phase = Phase.AGENDA
    after.agenda = AgendaPhaseState(agenda_id="regulations")
    after.active_effects = [
        ActiveEffect(id="fx1", key="promissory_notes:ridera:prediction", scope="agenda",
                     owner="p2", data={"outcome": "for"}),
    ]
    entry = derive_activity("promissory:play:ridera", before, after)
    assert entry is not None
    riders = [(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "rider"]
    assert riders == [("p2", "ridera", "for")]


def test_ocean_cards_coexistence_and_dive_are_public_facts() -> None:
    """Deepwrought (RULES.md 62.26): new ocean cards, where coexistence began, the mech's dive."""
    before, after = _state(), _state()
    before.players["p1"].ocean_cards = ["ocean2"]
    after.players["p1"].ocean_cards = ["ocean1"]
    after.players["p1"].ocean_planets = ["102:wellon"]
    after.active_effects = [ActiveEffect(
        id="fx1", key="units:deepwrought_mech:move", owner="p1", scope=Duration.TURN,
        data={"areas": {"102": "eanautic_from", "101": "eanautic_to"}, "silent": True},
    )]
    entry = derive_activity("offers:accept:p1", before, after)
    assert entry is not None
    facts = [(f.type, f.value, f.detail, f.position) for f in entry.facts if f.type != "effect"]
    assert facts == [
        ("coexisting", "wellon", None, "102"),
        ("ocean_card", "ocean1", "gained", None),
        ("ocean_card", "ocean2", "discarded", None),
        ("eanautic_dive", "102", "101", None),
    ]


def test_galvanize_tokens_and_icon_rally_are_public_facts() -> None:
    """Last Bastion (RULES.md 62.27): new galvanize tokens (not moved ones) and The Icon's rally;
    Apollo names its system for the hero board FX."""
    from src.core.game_state import SystemState

    before, after = _state(), _state()
    before.systems = {"102": SystemState(position="102", system_id="19",
                                         space_units={"p2": {"cruiser": 2}}),
                      "103": SystemState(position="103", system_id="27")}
    after.systems = {k: v.model_copy(deep=True) for k, v in before.systems.items()}
    after.systems["102"].galvanized_units = {"space": {"p2": {"cruiser": 1}}}
    after.active_effects = [ActiveEffect(
        id="fx1", key="breakthroughs:bastionbt:rally", owner="p1", scope=Duration.TURN,
        data={"areas": {"101": "icon_from", "103": "icon_to"}, "units": {"cruiser": 1},
              "silent": True},
    )]
    entry = derive_activity("offers:accept:p1", before, after)
    assert entry is not None
    facts = [(f.type, f.player_id, f.value, f.detail, f.position, f.delta)
             for f in entry.facts if f.type in ("galvanized", "icon_rally")]
    assert facts == [
        ("galvanized", "p2", "cruiser", "space", "102", 1),
        ("icon_rally", "p1", "101", "103", None, None),
    ]
    icon = next(f for f in entry.facts if f.type == "icon_rally")
    assert icon.units == {"cruiser": 1}  # the produced ships (RULES.md 62.27)
    # The token moves with its unit: no new "galvanized" fact.
    moved = after.model_copy(deep=True)
    moved.active_effects = []
    moved.systems["102"].space_units["p2"]["cruiser"] = 1
    moved.systems["103"].space_units = {"p2": {"cruiser": 1}}
    moved.systems["102"].galvanized_units = {}
    moved.systems["103"].galvanized_units = {"space": {"p2": {"cruiser": 1}}}
    entry = derive_activity("tactical:move", after, moved)
    assert entry is None or not [f for f in entry.facts if f.type == "galvanized"]


def test_apollo_names_its_system() -> None:
    from src.core import active_effects

    before = _state()
    before.players["p1"].leader_states["bastionhero"] = "unlocked"
    after = _state()
    after.players["p1"].leader_states["bastionhero"] = "purged"
    active_effects.add_effect(after, "leaders:bastionhero", Duration.TURN, owner="p1",
                              data={"areas": {"102": "bastion_apollo"}, "silent": True})
    entry = derive_activity("offers:accept:p1", before, after)
    assert entry is not None
    areas = {(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "area"}
    assert ("p1", "102", "bastion_apollo") in areas


def test_deck_reshuffle_is_reported() -> None:
    """Every effect is visible (RULES.md 34): the discard pile going back into the deck."""
    before = GameState()
    before.decks.relic_discard = ["r1", "r2"]
    after = before.clone()
    after.decks.relic_discard = []
    after.decks.relic_deck = ["r2"]  # r1 was drawn right away
    facts = public_card_facts(before, after)
    assert [(f.type, f.value) for f in facts if f.type == "deck_reshuffled"] == [
        ("deck_reshuffled", "relic")
    ]


def test_destruction_prevention_fact_names_the_planet_and_count() -> None:
    """X-89 PAX clause 2 (T-0226a): the one point's trace becomes one Activity fact."""
    from src.core import active_effects, destruction
    from src.core.game_events import Duration
    from src.core.game_state import GameState, PlayerState

    before = GameState(players={"p1": PlayerState(player_id="p1")})
    after = before.clone()
    active_effects.add_effect(
        after, destruction.PREVENTED, Duration.TURN, owner="p1",
        data={
            "player": "p1", "position": "101", "planet": "mr", "count": 2,
            "units": {"infantry": 2}, "silent": True,
        },
    )
    entry = derive_activity("offer:accept:of1", before, after)
    assert entry is not None
    found = [f for f in entry.facts if f.type == "destruction_prevented"]
    assert len(found) == 1
    fact = found[0]
    assert (fact.type, fact.player_id, fact.value, fact.position, fact.delta) == (
        "destruction_prevented", "p1", "mr", "101", 2,
    )
    assert fact.units == {"infantry": 2}
    # An old trace is not repeated.
    assert derive_activity("offer:accept:of1", after, after) is None


def test_shielding_ship_rescue_fact_names_the_system(
    pax_registry: Any,
) -> None:
    """T-0242 review: a saved ship's fact carries the system, never the zone ``"space"``."""
    from src.core import activity, offers
    from tests.pax_kit import bound_registry
    from tests.test_relics import _combat_pause, _shielding_offer

    state, grid = _combat_pause(pax_registry)
    before = state.clone()
    with bound_registry(pax_registry):
        offer = _shielding_offer(state)
        pick = offers.offer_view(state, pax_registry, offer)["inputs"][0]["options"][0]["value"]
        accepted = offers.accept(
            state, grid, pax_registry, "p1", offer.id, {"survivors": [pick]}
        )
        entry = activity.derive_activity("offer:accept:of1", before, accepted)
    assert entry is not None
    found = [fact for fact in entry.facts if fact.type == "destruction_prevented"]
    assert len(found) == 1
    fact = found[0]
    assert (fact.value, fact.position, fact.delta) == (None, "101", 1)
    assert fact.units == {"destroyer": 1}


def test_crimson_facts_breaches_sundered_swap() -> None:
    """Crimson Rebellion (RULES.md 62.28): breach placed / flipped / removed, destroyed
    intruders and Ahk Ravin's swap - each with the systems the board effects aim at."""
    from src.core import active_effects, activity, breaches, unit_ops
    from src.core.game_events import Duration
    from src.core.game_state import GameState, PlayerState, SystemState

    before = GameState(
        players={"p1": PlayerState(player_id="p1"), "p2": PlayerState(player_id="p2")},
        systems={
            "101": SystemState(position="101", system_id="26", breaches_inactive=1),
            "102": SystemState(position="102", system_id="20", breaches_active=1),
        },
    )

    def facts(after: GameState) -> list[tuple[str, str | None, str | None, int | None]]:
        entry = derive_activity("offer:accept:of1", before, after)
        return [
            (f.type, f.value, f.position, f.delta)
            for f in (entry.facts if entry is not None else [])
        ]

    flipped = before.clone()
    breaches.flip(flipped, "101", breaches.INACTIVE)
    assert facts(flipped) == [("breach_flipped", "active", "101", 1)]
    changed = before.clone()
    breaches.remove(changed, "102", breaches.ACTIVE)
    changed.systems["103"] = SystemState(position="103", system_id="22", breaches_inactive=2)
    assert facts(changed) == [
        ("breach_removed", "active", "102", 1), ("breach_placed", "inactive", "103", 2),
    ]
    assert facts(before.clone()) == []
    effects = before.clone()
    active_effects.add_effect(
        effects, unit_ops.INTRUDERS_DESTROYED, Duration.TURN,
        data={"position": "101", "victim": "p2", "count": 3,
              "units": {"infantry": 2, "destroyer": 1}, "silent": True},
    )
    active_effects.add_effect(
        effects, activity.SWAP_EFFECT, Duration.TURN, owner="p2",
        data={"areas": {"101": "crimson_swap_a", "102": "crimson_swap_b"},
              "units": {"cruiser": 1, "destroyer": 1}, "silent": True},
    )
    entry = derive_activity("offer:accept:of1", before, effects)
    assert entry is not None
    found = {f.type: f for f in entry.facts}
    assert (found["sundered"].player_id, found["sundered"].position) == ("p2", "101")
    assert found["sundered"].delta == 3
    assert found["sundered"].units == {"infantry": 2, "destroyer": 1}
    assert (found["crimson_swap"].value, found["crimson_swap"].detail) == ("101", "102")
    assert found["crimson_swap"].units == {"cruiser": 1, "destroyer": 1}
    # The effect keys in ``activity`` and the faction module are the same.
    from src.core.hooks.factions import crimson

    assert crimson.SWAP_AREAS == activity.SWAP_EFFECT


def test_ralnel_facts_survival_landings_dispatch_skimmer() -> None:
    """Ral Nel (RULES.md 62.29): Survival Instinct moves, structures landed, Last Dispatch and a
    card that went onto Data Skimmer instead of the discard pile (played by its owner)."""
    from src.core import active_effects, activity
    from src.core.game_events import Duration
    from src.core.game_state import GameState, PlayerState

    before = GameState(players={
        "p1": PlayerState(player_id="p1", faction="ralnel"), "p2": PlayerState(player_id="p2"),
    })
    before.players["p2"].private.action_cards = ["sabo1"]
    after = before.clone()
    active_effects.add_effect(after, activity.SURVIVAL_EFFECT, Duration.TURN, owner="p1",
                              data={"moves": [["103", "102", 2]], "silent": True})
    active_effects.add_effect(after, activity.LANDED_EFFECT, Duration.TURN, owner="p1",
                              data={"landings": [["space", "vefutii", "102", 1]], "silent": True})
    active_effects.add_effect(after, activity.DISPATCH_EFFECT, Duration.TURN, owner="p1",
                              data={"unit": "cruiser", "victim": "p2", "position": "104",
                                    "silent": True})
    entry = derive_activity("offer:accept:of1", before, after)
    assert entry is not None
    found = {f.type: f for f in entry.facts}
    survival = found["survival_instinct"]
    assert (survival.value, survival.detail, survival.delta) == ("102", "103", 2)
    landed = found["structures_landed"]
    assert (landed.value, landed.position, landed.detail, landed.delta) == (
        "vefutii", "102", "space", 1,
    )
    dispatch = found["last_dispatch"]
    assert (dispatch.value, dispatch.detail, dispatch.position) == ("cruiser", "p2", "104")
    played = before.clone()
    played.players["p2"].private.action_cards = []
    played.players["p1"].skimmed_action_cards = ["sabo1"]
    cards = [(f.type, f.player_id, f.value, f.detail) for f in public_card_facts(before, played)]
    assert ("action_card", "p2", "sabo1", None) in cards
    assert ("skimmed", "p1", "sabo1", "p2") in cards
    # The faction module records its moves under the key ``activity`` reads.
    from src.core.hooks.factions import ralnel

    assert ralnel.ALARUM_USES != activity.SURVIVAL_EFFECT  # distinct effect keys
    assert "SURVIVAL_EFFECT" in vars(ralnel)


def test_politics_agenda_placement_is_public_without_card_ids() -> None:
    """R_politics/notes/2.1: the feed shows which pile each viewed card went to."""
    from src.core.activity import derive_activity
    from src.core.game_state import AgendaPlacement

    before = _state()
    after = before.clone()
    after.agenda_placement = AgendaPlacement(
        seq=1, owner_id="p1", piles=["top", "bottom"]
    )
    entry = derive_activity("strategy:primary-step:p1", before, after)
    assert entry is not None
    assert [
        (f.type, f.player_id, f.value, f.delta)
        for f in entry.facts
        if f.type == "agenda_placement"
    ] == [
        ("agenda_placement", "p1", "top", 1),
        ("agenda_placement", "p1", "bottom", 1),
    ]


def test_a_traded_promissory_note_is_public_but_not_by_name() -> None:
    """R_promissory_notes/notes/3.1: the trade itself is public; the note may stay hidden."""
    from src.core.activity import derive_activity

    before = _state()
    after = before.clone()
    after.chronicle.deals.append(
        {"round": 2, "a": "p1", "b": "p2", "a_gave": 0, "b_gave": 0, "note": True}
    )
    entry = derive_activity("transaction:p2:p1", before, after)
    assert entry is not None and entry.action == "transaction"
    fact = next(f for f in entry.facts if f.type == "promissory_traded")
    assert (fact.player_id, fact.detail, fact.value) == ("p1", "p2", None)


def test_pax_hidden_emergency_session_reaches_the_feed(pax_registry: StaticDataRegistry) -> None:
    """T-0191: the Emergency Session a hidden Covert draw places is announced in the feed."""
    from src.core import agenda_phase

    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
        agenda=AgendaPhaseState(),
    )
    state.decks.agenda_deck = [
        agenda_phase.COVERT_LEGISLATION, "absol_emergency1", "conscription",
    ]
    state.decks.agenda_deck_seeded = True
    state.decks.content_set = variants.PAX
    with bound_registry(pax_registry):
        before = state.clone()
        after = agenda_phase.reveal_agenda(state, pax_registry, "p2")
    entry = derive_activity("agenda:reveal", before, after)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "ability_used")
    assert (fact.player_id, fact.value) == ("p2", "agendas:absol_emergency1")


# --- PAX agenda decisions (T-0122) -------------------------------------------------------------


def _pax_agenda_state() -> GameState:
    """p1 has the most votes; p2 and p3 tie for "the other top voter" (Absol Archived Secret)."""
    return GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
        agenda=AgendaPhaseState(
            agenda_id="secret",
            kind="player",
            outcomes=["p1"],
            step=AgendaStep.COUNTED,
            pending_outcome="p1",
            vote_order=["p3", "p1", "p2"],
            votes={
                "p3": AgendaVote(outcome="p1", votes=1),
                "p1": AgendaVote(outcome="p1", votes=3),
                "p2": AgendaVote(outcome="p1", votes=1),
            },
        ),
    )


def test_pax_speaker_tie_decision_is_in_the_feed(pax_registry: StaticDataRegistry) -> None:
    from src.core import agenda_tally, triggers

    state = _pax_agenda_state()
    with bound_registry(pax_registry):
        before = state.clone()
        assert agenda_tally.ask_top_voter(state, pax_registry, "secret", "p2")
        offer = state.pending_offers[0]
        after = triggers.accept_offer(state, "p2", offer.id, {"top0": "p3"})
    entry = derive_activity(f"offer:accept:{offer.id}", before, after)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "ability_used")
    assert fact.player_id == "p3"
    assert fact.victim == "p3"
    assert fact.value == "agendas:secret"


def test_pax_note_giving_is_in_the_feed(pax_registry: StaticDataRegistry) -> None:
    from src.core import agenda_tally, triggers

    state = _pax_agenda_state()
    state.players["p1"].private.promissory_notes = ["grn_an", "red_pc"]
    with bound_registry(pax_registry):
        before = state.clone()
        agenda_tally.queue_notes(state, "secret", "p1", ["p3", "p2"])
        offer = state.pending_offers[0]
        after = triggers.accept_offer(state, "p1", offer.id, {"note": "red_pc"})
    entry = derive_activity(f"offer:accept:{offer.id}", before, after)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "ability_used")
    assert (fact.player_id, fact.victim, fact.value) == ("p1", "p3", "agendas:secret")
    assert any(f.type == "hand" and f.player_id == "p3" for f in entry.facts)


def test_pax_incentive_choice_answer_reaches_the_feed(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0130: the top voter's score-or-draw answer leaves a public hand-count fact."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = _state()
    state.decks.action_card_deck = ["bribery", "hack", "salvage"]
    before = state.clone()
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
            ctx={"ability": "agendas:incentive:choice", "player": "p1",
                 "card": "lead", "outcome": "for", "draw_count": 2},
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        after = triggers.accept_offer(state, "p1", offer.id, {"take": "draw"})
    entry = derive_activity(f"offer:accept:{offer.id}", before, after)
    assert entry is not None
    assert ("hand", "p1", "action_cards", 2) in {
        (fact.type, fact.player_id, fact.value, fact.delta) for fact in entry.facts
    }


def test_pax_incentive_choice_score_reaches_the_feed(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0130: answering "score" leaves the public objective-scored fact."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        active_player_id="p1",
        players={"p1": PlayerState(player_id="p1", color="p1")},
    )
    state.objectives.revealed.append("lead")
    before = state.clone()
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
            ctx={"ability": "agendas:incentive:choice", "player": "p1",
                 "card": "lead", "outcome": "for", "draw_count": 2},
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        after = triggers.accept_offer(state, "p1", offer.id, {"take": "score"})
    entry = derive_activity(f"offer:accept:{offer.id}", before, after)
    assert entry is not None
    assert ("objective_scored", "p1", "lead") in {
        (fact.type, fact.player_id, fact.value) for fact in entry.facts
    }


# --- PAX capture effects (T-0112) -------------------------------------------------------------


def _pax_capture_state() -> GameState:
    return GameState(
        round_number=2,
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", faction="obsidian", color="purple",
                              home_position="104"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue",
                              home_position="105"),
        },
        systems={
            "101": SystemState(
                position="101", system_id="26", planet_owners={"lodor": "p2"},
                planet_units={"lodor": {"p2": {"infantry": 2, "pds": 1}}},
            ),
            "102": SystemState(position="102", system_id="64"),
        },
    )


def test_pax_seethe_capture_reaches_the_feed(pax_registry: StaticDataRegistry) -> None:
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = _pax_capture_state()
    state.players["p1"].plots = [PlotCard(identifier=1, tokens=["p2"], plot="seethe")]
    before = state.clone()
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "ability": "obsidian:seethe_reveal", "target": "p1",
                 "puppet": "p2"},
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", offer.id, {"planet": "lodor"})
    entry = derive_activity("faction:ability:obsidian:seethe_reveal", before, state)
    assert entry is not None
    fact = next(
        f for f in entry.facts
        if f.type == "ability_used" and f.value == "genericcards:seethe"
    )
    assert (fact.lost, fact.victim, fact.position) == ({"infantry": 2}, "p2", "101")


def test_pax_self_assembly_capture_reaches_the_feed(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import triggers, unit_ops
    from src.core.unit_ops import UnitCause

    state = _pax_capture_state()
    state.players["p1"].technologies = ["sar"]
    state.systems["102"].space_units = {"p1": {"cruiser": 1}}
    before = state.clone()
    with bound_registry(pax_registry):
        unit_ops.remove_units(
            state, state.systems["102"], "space", "p1", "cruiser", 1, UnitCause.DESTROYED
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", offer.id, {})
    entry = derive_activity("battle:destroy:102", before, state)
    assert entry is not None
    fact = next(
        f for f in entry.facts
        if f.type == "ability_used" and f.value == "technologies:sar"
    )
    assert (fact.lost, fact.victim, fact.position) == ({"cruiser": 1}, "p1", "102")


def test_pax_readied_planet_reaches_the_feed(pax_registry: StaticDataRegistry) -> None:
    from src.core import control

    state = _pax_capture_state()
    state.players["p1"].technologies = ["inf2"]
    state.systems["101"].planet_units["lodor"]["p1"] = {"infantry": 4}
    state.players["p1"].exhausted_planets = ["lodor"]
    before = state.clone()
    with bound_registry(pax_registry):
        control.set_planet_control(state, "101", "lodor", "p1", pax_registry, exhausted=True)
    entry = derive_activity("tactical:invasion:next", before, state)
    assert entry is not None
    fact = next(
        f for f in entry.facts
        if f.type == "ability_used" and f.value == "technologies:inf2"
    )
    assert (fact.planet, fact.position) == ("lodor", "101")
    assert "lodor" not in state.players["p1"].exhausted_planets


def test_tech_exhausted_and_tech_readied_facts_from_the_pax_batch() -> None:
    """T-0111 review: PAX exhaust / ready windows leave the two visible technology facts."""
    before = _state()
    before.players["p1"].technologies = ["hm", "pi"]
    before.players["p1"].exhausted_technologies = ["pi"]
    after = before.clone()
    after.players["p1"].exhausted_technologies = ["hm"]
    entry = derive_activity("offer:accept:of1", before, after)
    assert entry is not None
    facts = {(fact.type, fact.player_id, fact.value) for fact in entry.facts}
    assert facts == {
        ("tech_exhausted", "p1", "hm"),
        ("tech_readied", "p1", "pi"),
    }


def test_thalnos_roll_reaches_the_feed(pax_registry: StaticDataRegistry) -> None:
    state = _state()
    state.active_system = "101"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.systems["101"] = SystemState(
        position="101", system_id="27",
        space_units={"p1": {"carrier": 1}, "p2": {"cruiser": 1}},
    )
    state.players["p1"].relics = ["thalnos"]
    with bound_registry(pax_registry):
        before = battle.start_combat(state, HexGrid(), pax_registry).clone()
        assert before.active_combat is not None
        offer = next(o for o in before.pending_offers if o.player_id == "p1")
        before = triggers.accept_offer(before, "p1", offer.id, {"dice": 2})
        before = battle.resume_after_triggers(before, HexGrid(), pax_registry)
        after = battle.roll_round(before, HexGrid(), pax_registry)
    entry = derive_activity("battle:roll", before, after)
    assert entry is not None
    assert ("ability_used", "p1", "relics:thalnos") in {
        (f.type, f.player_id, f.value) for f in entry.facts
    }


def test_pax_prophets_tears_passive_use_is_noted_without_exhaust_fact(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Prophet's Tears: the passive ignore is a visible note; never an exhausted fact."""
    from src.core import technology

    state = _state()
    state.decks.content_set = variants.PAX
    state.players["p1"].relics = ["prophetstears"]
    with bound_registry(pax_registry):
        tech_id = next(
            t.id for t in technology.tech_pool(state, pax_registry, "p1").values()
            if sum(
                technology.missing_prerequisites(
                    state, pax_registry, "p1", t
                ).values()
            ) == 1
        )
        before = state.clone()
        plan = technology.plan_research(
            state, pax_registry, "p1", tech_id, ["relic:prophetstears"]
        )
        after = state.clone()
        technology.apply_research(after, "p1", plan)
    entry = derive_activity("strategy:primary-step:p1", before, after)
    assert entry is not None
    facts = {(f.type, f.player_id, f.value, f.detail) for f in entry.facts}
    assert (
        "ability_used",
        "p1",
        "relics:prophetstears",
        "ignored 1 prerequisite",
    ) in facts
    assert not [
        f for f in entry.facts
        if f.type == "relic" and f.value == "prophetstears"
    ]
    assert after.players["p1"].exhausted_relics == []



def test_pax_promissory_note_play_reaches_the_feed() -> None:
    """A PAX note played through ``promissory_play`` is a visible feed entry (T-0119)."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    state = _state()
    state.players["p2"].faction = "nekro"
    state.players["p3"] = PlayerState(player_id="p3", faction="arborec", color="green")
    state.seating_order = ["p1", "p2", "p3"]
    state.active_combat = ActiveCombat(
        position="101", attacker="p1", defender="p3", kind="space", step=CombatStep.ROLL
    )
    state.players["p1"].private.promissory_notes = ["antivirus"]
    with bound_registry(registry):
        before = state.clone()
        after, _implemented = promissory_play.play(state, registry, "p1", "antivirus")
    entry = derive_activity("promissory:p1:antivirus", before, after)
    assert entry is not None
    assert (entry.kind, entry.action) == ("tactical", "promissory.play")
    assert entry.actor_id == "p1"
    assert any(f.type == "ability_used" for f in entry.facts)


def test_purging_a_relic_unit_card_takes_the_unit_off_the_board(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0186: purging Tyrant's Lament removes the ship, and the feed shows both leaving play."""
    from src.core import relics

    state = _state()
    state.players["p1"].relics = ["absol_tyrantslament"]
    state.systems["101"] = SystemState(
        position="101", system_id="27", space_units={"p1": {"tyrantslament": 1}},
    )
    before = state.clone()
    with bound_registry(pax_registry):
        relics.purge_relic(state, "p1", "absol_tyrantslament", registry=pax_registry)
    entry = derive_activity("offer:accept:of7", before, state)
    assert entry is not None
    facts = {(fact.type, fact.player_id, fact.value) for fact in entry.facts}
    assert ("units", "p1", "tyrantslament") in facts
    assert ("relic", "p1", "absol_tyrantslament") in facts
    lost = next(f for f in entry.facts if f.type == "units")
    assert lost.delta == -1


def test_placing_a_relic_next_to_the_board_is_not_a_loss() -> None:
    """T-0187 review: Luxarch Treatise leaves the play area (``placed_relics``), it is not lost."""
    before = _state()
    before.players["p1"].relics = ["absol_luxarchtreatise"]
    after = _state()
    after.players["p1"].placed_relics = ["absol_luxarchtreatise"]
    entry = derive_activity("tactical:activate:000", before, after)
    assert entry is not None
    relic_facts = [(f.value, f.detail) for f in entry.facts if f.type == "relic"]
    assert relic_facts == [("absol_luxarchtreatise", "placed")]

def test_purging_a_placed_relic_is_visible() -> None:
    """T-0187 review: the end-of-action purge of a card next to the board reaches the feed."""
    before = _state()
    before.players["p1"].placed_relics = ["absol_luxarchtreatise"]
    after = _state()
    entry = derive_activity("tactical:end", before, after)
    assert entry is not None
    relic_facts = [(f.value, f.detail) for f in entry.facts if f.type == "relic"]
    assert relic_facts == [("absol_luxarchtreatise", "purged")]


def test_pax_pool_strategy_card_exhaustion_is_visible() -> None:
    """T-0189: an agenda-exhausted pool card reaches the feed, with its returned trade goods."""
    from src.core import exhaust

    before = _state()
    before.decks.content_set = variants.PAX
    before.strategy_card_tg = {3: 2}
    after = before.clone()
    exhaust.exhaust_pool_strategy_card(after, 3)  # the call the Absol agenda makes
    entry = derive_activity("agenda:confirm", before, after)
    assert entry is not None
    facts = {(f.type, f.player_id, f.value, f.detail) for f in entry.facts}
    assert ("strategy_card_exhausted", None, "3", "trade_goods") in facts


def test_pax_pool_strategy_card_readying_is_visible() -> None:
    """T-0189: the status step 6 readying of a pool card reaches the feed."""
    from src.core import exhaust

    before = _state()
    before.decks.content_set = variants.PAX
    before.exhausted_pool_strategy_cards = [3]
    after = before.clone()
    exhaust.ready_all_pool_strategy_cards(after)
    entry = derive_activity("phase:next", before, after)
    assert entry is not None
    facts = {(f.type, f.player_id, f.value, f.detail) for f in entry.facts}
    assert ("strategy_card_readied", None, "3", None) in facts


# --- PAX Assail and Enervate (T-0201) ---------------------------------------------------------


def _pax_plot_state(plot: str, puppet: str = "p2") -> GameState:
    """The Obsidian with ``plot`` revealed for ``puppet`` and both flagships on the board."""
    state = GameState(
        round_number=2,
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", faction="obsidian", color="purple",
                              home_position="104"),
            "p2": PlayerState(player_id="p2", faction="mentak", color="blue",
                              home_position="105", strategy_cards=[1]),
        },
        systems={
            "101": SystemState(position="101", system_id="26"),
            "102": SystemState(position="102", system_id="64"),
        },
    )
    state.players["p1"].plots = [PlotCard(identifier=1, tokens=[puppet], plot=plot)]
    state.systems["101"].space_units = {
        "p1": {"flagship": 1}, "p2": {"flagship": 1},
    }
    return state


def test_pax_assail_flagship_copy_reaches_the_feed(pax_registry: StaticDataRegistry) -> None:
    """T-0201: the start-of-turn copy of a puppeted flagship ability is a public note."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = _pax_plot_state("assail")
    before = state.clone()
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"},
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", offer.id, {"puppet": "p2"})
    entry = derive_activity("turn:start:p1", before, state)
    assert entry is not None
    fact = next(
        f for f in entry.facts
        if f.type == "ability_used" and f.value == "abilities:marionettes"
    )
    assert "copies" in (fact.detail or "")
    # The effect is bookkeeping (`silent`): the note is the only feed line for the copy.
    assert not any(f.type == "effect" for f in entry.facts), entry.facts


def test_pax_enervate_reveal_reaches_the_feed(pax_registry: StaticDataRegistry) -> None:
    """T-0201: performing a puppeted player's strategy card is a public note."""
    from src.core import triggers
    from src.core.game_events import GameEvent, Moment

    state = _pax_plot_state("enervate")
    before = state.clone()
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "ability": "pax_enervate_reveal", "target": "p1",
                 "puppet": "p2"},
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", offer.id, {"initiative": 1})
    entry = derive_activity("faction:ability:pax_enervate_reveal", before, state)
    assert entry is not None
    fact = next(
        f for f in entry.facts
        if f.type == "ability_used" and f.value == "abilities:marionettes"
    )
    assert "Enervate" in (fact.detail or "")


def test_pax_integrated_economy_adjacent_placement_reaches_the_feed(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0206: ``production.produce`` places a produced unit in an ADJACENT system and the feed
    still reports the unit. The "units" fact is board-wide (no ``position``), so the placement is
    visible as a fact of the production, not as a location."""
    from src.core import production
    from src.core.game_state import ProductionGrant

    grid = HexGrid()
    grid.place_system("000", "19")  # Wellon
    grid.place_system("101", "102")  # Andeara
    grid.build_edges()
    home = SystemState(position="000", system_id="19")
    home.planet_units["wellon"] = {"p1": {"spacedock": 1, "pds": 1}}
    home.planet_owners["wellon"] = "p1"
    near = SystemState(
        position="101", system_id="102", space_units={"p1": {"fighter": 1}}
    )
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", technologies=["ie"], trade_goods=6,
                home_position="000",
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={"000": home, "101": near},
        production_grant=ProductionGrant(
            player_id="p1", position="000", standalone=True, source="Integrated Economy"
        ),
        rng_seed=1,
    )
    state.decks.content_set = variants.PAX
    before = state.clone()
    with bound_registry(pax_registry):
        after = production.produce(
            state, grid, pax_registry, "p1",
            [production.ProductionOrder("destroyer", 1)],
            adjacent=[production.AdjacentPlacement("101", "destroyer", 1)],
        )
    assert after.systems["101"].space_units["p1"]["destroyer"] == 1
    entry = derive_activity("tactical:produce:000", before, after)
    assert entry is not None and entry.action == "tactical.produce"
    units = [f for f in entry.facts if f.type == "units"]
    assert [(f.player_id, f.value, f.delta) for f in units] == [("p1", "destroyer", 1)]
    # The diff fact has no position: the feed shows the unit, not where it was placed.
    assert all(f.position is None for f in units)

# --- T-0199: PAX Maw of Worlds and Lightrail Ordnance reach the feed ---------------------------


def test_maw_substitution_is_in_the_feed(pax_registry: StaticDataRegistry) -> None:
    """Accepting Maw's offer: the relic is exhausted and the card it paid for is readied."""
    from src.core import exhaust

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", relics=["mawofworlds"], technologies=["amd"]
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
    )
    with bound_registry(pax_registry):
        exhaust.exhaust_technology(state, "p1", "amd")
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        before = state.clone()  # the accept is its own request: the cost is already paid
        after = triggers.accept_offer(state, "p1", offer.id, {})
        entry = derive_activity(f"offer:accept:{offer.id}", before, after)
    assert entry is not None
    facts = {(f.type, f.value, f.detail) for f in entry.facts}
    assert ("relic", "mawofworlds", "exhausted") in facts, facts
    assert ("tech_readied", "amd", None) in facts, facts


def test_lightrail_purge_is_in_the_feed(pax_registry: StaticDataRegistry) -> None:
    """The at-any-time route: relic lost plus the dock and the ships it destroyed."""
    from src.core import relic_actions

    planet = "hercalor"
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", relics=["lightrailordnance"]
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="107",
                planet_units={planet: {"p1": {"spacedock": 1}}},
                space_units={"p1": {"cruiser": 1}, "p2": {"destroyer": 1}},
            )
        },
    )
    before = state.clone()
    with bound_registry(pax_registry):
        relic_actions.run_any_time_effect(
            state, pax_registry, "p1", "lightrailordnance",
            {"dock": f"000|{planet}|spacedock"},
        )
        entry = derive_activity("relic:lightrailordnance", before, state)
    assert entry is not None
    facts = {(f.type, f.value, f.detail) for f in entry.facts}
    assert ("relic", "lightrailordnance", "lost") in facts, facts
    unit_facts = {
        (f.player_id, f.value, f.delta) for f in entry.facts if f.type == "units"
    }
    assert ("p1", "spacedock", -1) in unit_facts, unit_facts
    assert ("p1", "cruiser", -1) in unit_facts, unit_facts
    assert ("p2", "destroyer", -1) in unit_facts, unit_facts


def test_pax_tactical_bombardment_exhausts_a_planet_in_the_feed() -> None:
    """T-0204: the card's exhausted planet is a feed fact, keyed to the planet's owner."""
    import random

    from src.core import action_cards as cards

    registry = StaticDataRegistry(content_set=variants.PAX)
    before = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            "000": SystemState(
                position="000", system_id="18",
                space_units={"p1": {"dreadnought": 1}},
                planet_owners={"pl": "p2"}, planet_units={"pl": {"p2": {"infantry": 1}}},
            )
        },
        rng_seed=next(
            s for s in range(1, 600) if random.Random(f"{s}:0").randint(1, 10) >= 5
        ),
    )
    before.players["p1"].private.action_cards = ["tactical"]
    before.decks.content_set = variants.PAX
    with bound_registry(registry):
        after, _implemented = cards.play_action_card(
            before, registry, "p1", "tactical", {"position": "000"}
        )
    entry = derive_activity("action-card:tactical", before, after)
    assert entry is not None
    exhausted = [f for f in entry.facts if f.type == "planet_exhausted"]
    assert [(f.player_id, f.value) for f in exhausted] == [("p2", "pl")]


def test_pax_confusing_legal_text_role_is_in_the_feed() -> None:
    """T-0204: the declared top voter is a feed fact with the outcome it ranks first."""
    from src.core import action_cards as cards

    registry = StaticDataRegistry(content_set=variants.PAX)
    before = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        players={
            pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2", "p3")
        },
        agenda=AgendaPhaseState(
            step=AgendaStep.COUNTED,
            agenda_number=1,
            agenda_id="revolution",
            kind="for_against",
            outcomes=["for", "against"],
            vote_order=["p3", "p1", "p2"],
            votes={
                "p1": AgendaVote(outcome="for", votes=1),
                "p2": AgendaVote(outcome="for", votes=5),
                "p3": AgendaVote(outcome="against", votes=2),
            },
            pending_outcome="for",
        ),
    )
    before.decks.content_set = variants.PAX
    before.players["p1"].private.action_cards = ["confusing"]
    with bound_registry(registry):
        after, _implemented = cards.play_action_card(
            before, registry, "p1", "confusing", {}
        )
    entry = derive_activity("action-card:confusing", before, after)
    assert entry is not None
    roles = [f for f in entry.facts if f.type == "role_declared"]
    assert [(f.player_id, f.value, f.detail) for f in roles] == [("p1", "proponent", "for")]
    assert not [f for f in entry.facts if f.type == "rider"]


def test_law_token_spend_actor_is_the_spender_not_the_active_player() -> None:
    """A PAX law-token spend by a non-active player is credited to the spender."""
    before = _state()
    before.active_player_id = "p1"
    before.decks.agenda_laws = {"travel_ban": "for"}
    before.decks.agenda_law_tokens = {"travel_ban": {"p2": 1}}
    after = before.clone()
    after.decks.agenda_law_tokens = {}
    ability_notes.note(after, "p2", "agendas:travel_ban", "discards a control token on the law")
    entry = derive_activity("agenda:law-token:p2:travel_ban", before, after)
    assert entry is not None
    assert (entry.kind, entry.action, entry.actor_id) == ("misc", "update", "p2")


def test_pax_confusing_legal_text_ranks_a_player_who_voted_otherwise_in_the_feed() -> None:
    """T-0222: the new text treats a player who voted for another outcome as the top voter."""
    from src.core import action_cards as cards
    from src.core import agenda_tally

    registry = StaticDataRegistry(content_set=variants.PAX)
    before = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        players={
            pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2", "p3")
        },
        agenda=AgendaPhaseState(
            step=AgendaStep.COUNTED,
            agenda_number=1,
            agenda_id="revolution",
            kind="for_against",
            outcomes=["for", "against"],
            vote_order=["p3", "p1", "p2"],
            votes={
                "p1": AgendaVote(outcome="against", votes=4),
                "p2": AgendaVote(outcome="for", votes=5),
                "p3": AgendaVote(outcome="against", votes=3),
            },
            pending_outcome="for",
        ),
    )
    before.decks.content_set = variants.PAX
    before.players["p1"].private.action_cards = ["confusing"]
    with bound_registry(registry):
        after, _implemented = cards.play_action_card(
            before, registry, "p1", "confusing", {}
        )
    assert agenda_tally.top_voter(after, "for") == "p1"
    entry = derive_activity("action-card:confusing", before, after)
    assert entry is not None
    roles = [f for f in entry.facts if f.type == "role_declared"]
    assert [(f.player_id, f.value, f.detail) for f in roles] == [("p1", "proponent", "for")]


# --- T-0196: the three Absol agendas that used to be text only ----------------------------


def _recon_state() -> GameState:
    state = _state()
    state.decks.content_set = variants.PAX
    state.decks.agenda_laws = {"wormhole_recon": "for"}
    state.players["p2"].commodity_value = 4
    state.systems["101"] = SystemState(position="101", system_id="39")  # alpha wormhole
    state.systems["104"] = SystemState(position="104", system_id="40")  # beta wormhole
    return state


def test_pax_recon_commodity_reaches_the_feed(pax_registry: StaticDataRegistry) -> None:
    """Wormhole Reconstruction: the token holder's commodity is an ``ability_used`` fact."""
    from src.core import law_tokens
    from src.core.game_events import GameEvent, Moment

    state = _recon_state()
    with bound_registry(pax_registry):
        law_tokens.place(state, "wormhole_recon", "p2", 1)
        before = state.clone()
        triggers.fire(
            state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p1",
            ctx={
                "player": "p1", "from": "101", "position": "104",
                "route": ["101", "104"], "mover": "p1",
            },
            open_window=False,
        )
    entry = derive_activity("offer:accept:recon-commodity", before, state)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "ability_used")
    assert (fact.player_id, fact.value) == ("p2", "agendas:wormhole_recon")
    assert ("commodities", "p2", 1) in {
        (f.type, f.player_id, f.delta) for f in entry.facts
    }


def test_pax_recon_placed_token_names_its_system_and_owner(
    pax_registry: StaticDataRegistry,
) -> None:
    """Wormhole Reconstruction "Against": the placement shows the system and whose token it is."""
    from src.core import active_effects, offer_inputs, rules_hooks
    from src.core.game_events import Duration, GameEvent, Moment

    state = _recon_state()
    state.systems["103"] = SystemState(position="103", system_id="40")
    with bound_registry(pax_registry):
        active_effects.add_effect(
            state, "agendas:wormhole_recon:pax:tokens", Duration.PHASE,
            data={"order": ["p1"], "index": 0, "chooser": "p2"},
        )
        before = state.clone()
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p2",
            ctx={"ability": "agendas:wormhole_recon:pax:place_a", "player": "p2",
                 "owner": "p1"},
            open_window=False,
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p2")
        inputs = rules_hooks.hook_by_seq(offer.hook_seq).inputs(  # type: ignore[union-attr, misc]
            state, pax_registry, "p2", offer.ctx
        )
        state = triggers.accept_offer(
            state, "p2", offer.id, offer_inputs.single_params(inputs)
        )
    entry = derive_activity(f"offer:accept:{offer.id}", before, state)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "ability_used")
    assert (fact.player_id, fact.value, fact.position, fact.victim) == (
        "p2", "agendas:wormhole_recon", "101", "p1"
    )
    assert ("system_token", "p1", "101") in {
        (f.type, f.player_id, f.value) for f in entry.facts
    }


def test_pax_unconventional_measures_exhausted_card_reaches_the_feed(
    pax_registry: StaticDataRegistry,
) -> None:
    """Unconventional Measures "Against": the exhausted strategy card is a public fact."""
    from src.core.hooks import agendas_pax_5

    state = _state()
    state.decks.content_set = variants.PAX
    state.strategy_card_tg[3] = 2
    with bound_registry(pax_registry):
        before = state.clone()
        agendas_pax_5.measures_against_exhaust(
            state, "p1", {"params": {"card": "3"}}
        )
    assert 3 in state.exhausted_pool_strategy_cards
    assert state.strategy_card_tg.get(3, 0) == 0
    entry = derive_activity("offer:accept:measures-exhaust", before, state)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "ability_used")
    assert (fact.player_id, fact.value) == ("p1", "agendas:unconventional")


def test_pax_claire_gibson_landing_reaches_the_feed(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Claire Gibson: each landed infantry group is an ``ability_used`` fact naming its
    planet and the count (RULES.md 64.5)."""
    from src.core.game_events import GameEvent, Moment

    state = _state()
    state.decks.content_set = variants.PAX
    state.players["p1"].faction = "sol"
    state.players["p1"].leader_states = {"solcommander": "unlocked"}
    state.systems["101"] = SystemState(position="101", system_id="18")
    state.systems["102"] = SystemState(
        position="102", system_id="76",  # Rigel I/II/III
        space_units={"p1": {"carrier": 1, "infantry": 2}},
        planet_owners={"rigeli": "p1", "rigelii": "p1"},
    )
    state.last_move = MoveRecord(
        player_id="p1", route=["101", "102"], hops=["lane"], ships={"carrier": 1},
        cargo=[MoveCargo(base_type="infantry", count=2, from_zone="space",
                         from_position="101")],
    )
    with bound_registry(pax_registry):
        before = state.clone()
        triggers.fire(
            state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "from": "101", "position": "102", "kind": "tactical",
                 "mover": "p1", "route": ["101", "102"], "ships": {"carrier": 1}},
            open_window=False,
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", offer.id, {
            "planet1": "102|rigeli", "planet2": "102|rigelii",
        })
    entry = derive_activity(f"offer:accept:{offer.id}", before, state)
    assert entry is not None
    facts = [f for f in entry.facts if f.type == "ability_used"]
    assert [
        (f.player_id, f.value, f.position, f.planet, f.units) for f in facts
    ] == [
        ("p1", "leaders:solcommander", "102", "rigeli", {"infantry": 1}),
        ("p1", "leaders:solcommander", "102", "rigelii", {"infantry": 1}),
    ]
    assert not state.systems["102"].space_units["p1"].get("infantry")


# --- T-0276: an automatic transition is a feed fact of the commit that closed the phase ---------


def _closed_action() -> GameState:
    """Everyone passed and the last turn was handed to the speaker (auto ACTION -> STATUS)."""
    return GameState(
        phase=Phase.ACTION,
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2], passed=True),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4], passed=True),
        },
        turn_end_window=TurnEndWindow(ended_player="p2", next_player=None),
    )


def _closed_status() -> GameState:
    """Status steps 1-7 done (auto STATUS -> a new round)."""
    return GameState(
        phase=Phase.STATUS,
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2], passed=True),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4], passed=True),
        },
        status=StatusPhaseState(step=StatusStep.COMPLETE),
    )


def test_automatic_phase_advance_is_a_feed_fact(registry: StaticDataRegistry) -> None:
    """T-0276: the transition happens inside the closing commit, so the entry carries the fact."""
    before = _closed_action()
    after = step_settle.settle_step(before, registry, 100.0, "turn:end", before=before)
    assert after.phase is Phase.STATUS
    entry = derive_activity("turn:end", before, after)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "phase_started")
    assert (fact.value, fact.detail) == ("STATUS", None)


def test_automatic_new_round_is_a_feed_fact(registry: StaticDataRegistry) -> None:
    """A new round renders as "Round N begins" (``detail`` = the round)."""
    before = _closed_status()
    after = step_settle.settle_step(
        before, registry, 100.0, "status:redistribute:p2", before=before
    )
    assert after.phase is Phase.STRATEGY and after.round_number == before.round_number + 1
    entry = derive_activity("status:redistribute:p2", before, after)
    assert entry is not None
    fact = next(f for f in entry.facts if f.type == "phase_started")
    assert (fact.value, fact.detail) == ("STRATEGY", str(after.round_number))


def _held_closed(
    *, active_after: str, after_phase: Phase = Phase.ACTION,
) -> tuple[GameState, GameState]:
    """Before = held window of p1; after = its hand-over in an offer-answer commit."""
    before = GameState(
        phase=Phase.ACTION,
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2], passed=True),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4], passed=True),
        },
        turn_end_window=TurnEndWindow(
            ended_player="p1", ended_passed=True, next_player="p2", held=True
        ),
    )
    after = before.clone()
    after.phase = after_phase
    after.active_player_id = active_after
    after.turn_end_window = TurnEndWindow(
        ended_player="p1", ended_passed=True, next_player=None if active_after == "p1" else "p2"
    )
    return before, after


def test_held_handover_is_a_turn_end_fact_exactly_once() -> None:
    """T-0863 attempt 2 fix 1: the hand-over commit (label = the offer answer, not
    ``turn:end``) carries the ``turn.end`` entry - and the opening click carries none."""
    before, after = _held_closed(active_after="p2")
    opening = derive_activity("turn:end", after.clone(), before)  # before=handed, after=held
    assert opening is None or opening.action != "turn.end"
    entry = derive_activity("offers:decline:p1:of1", before, after)
    assert entry is not None and entry.action == "turn.end"
    assert entry.actor_id == "p1" and entry.target_id == "p2"


def test_held_handover_same_player_stays_is_still_a_turn_end_fact() -> None:
    """All others passed: the hand-over leaves the ending player (speaker) active - the fact
    must not vanish just because ``active_player_id`` did not change."""
    before, after = _held_closed(active_after="p1")
    entry = derive_activity("offers:decline:p1:of1", before, after)
    assert entry is not None and entry.action == "turn.end"
    assert entry.actor_id == "p1"


def test_bonus_action_from_a_held_window_is_not_a_turn_end_until_handover() -> None:
    """Item 5: starting a bonus action (Jupiter Brain / Puppets) from the held window clears
    the held window but is NOT the hand-over: exactly one ``turn.end`` fact, at the real end."""
    held = _state()
    held.turn_end_window = TurnEndWindow(
        ended_player="p1", next_player="p2", held=True
    )
    bonus = held.clone()
    turn_flow.begin_bonus_action(bonus, "p1")
    assert bonus.bonus_turn is not None and bonus.turn_end_window is None
    opening = derive_activity("offers:accept:ofJ", held, bonus)
    assert opening is None or opening.action != "turn.end"
    handed = turn_flow.end_turn(bonus, "p1")
    assert handed.active_player_id == "p2"
    real = derive_activity("turn:end", bonus, handed)
    assert real is not None and real.action == "turn.end"
    assert real.actor_id == "p1" and real.target_id == "p2"


def test_speaker_ends_phase_handover_keeps_turn_end_and_phase_facts() -> None:
    """The last held window closes and the phase advances in the same settle: one entry,
    action ``turn.end``, carrying the ``phase_started`` fact."""
    before, after = _held_closed(active_after="p1", after_phase=Phase.STATUS)
    entry = derive_activity("offers:decline:p1:of1", before, after)
    assert entry is not None and entry.action == "turn.end"
    assert any(f.type == "phase_started" and f.value == "STATUS" for f in entry.facts)


def test_phase_next_keeps_its_own_entry_and_no_duplicate_fact() -> None:
    """The dedicated flow labels already say "phase begins" - no extra fact."""
    before = _closed_action()
    after = before.clone()
    after.phase = Phase.STATUS
    entry = derive_activity("phase:next", before, after)
    assert entry is not None and entry.action == "phase.start"
    assert not any(f.type == "phase_started" for f in entry.facts)


def test_heroes_are_purged_at_the_end_of_the_round_in_the_feed() -> None:
    """T-0302: Darktalon Treilla and Ahk-Syl Siven stay near the board for the whole game round
    and the round-end purge reaches the Activity feed (RULES.md 62.2, 62.21)."""
    from src.core import faction_components, leaders, rules_hooks
    from src.core.game_events import GameEvent, Moment

    registry = StaticDataRegistry()
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(registry)
    try:
        state = GameState(
            round_number=1,
            phase=Phase.ACTION,
            active_player_id="p1",
            seating_order=["p1", "p2"],
            players={
                "p1": PlayerState(player_id="p1", color="green", faction="nomad"),
                "p2": PlayerState(player_id="p2", color="red", faction="letnev"),
            },
        )
        state.players["p1"].leader_states = {"nomadhero": leaders.UNLOCKED}
        state.players["p2"].leader_states = {"letnevhero": leaders.UNLOCKED}
        played, _ = faction_components.play(state, registry, "p1", "leader", "nomadhero")
        played.active_player_id = "p2"  # each ACTION is its owner's turn action
        played, _ = faction_components.play(played, registry, "p2", "leader", "letnevhero")
        # Both cards are in play until the round ends: not purged by the ACTION itself.
        assert played.players["p1"].leader_states["nomadhero"] == leaders.UNLOCKED
        assert played.players["p2"].leader_states["letnevhero"] == leaders.UNLOCKED
        after = played.clone()
        triggers.fire(after, GameEvent.ROUND, Moment.END, ctx={"round": after.round_number})
    finally:
        rules_hooks.bind_registry(previous)
    entry = derive_activity("round:next", played, after)
    assert entry is not None
    purged = {
        (fact.player_id, fact.value) for fact in entry.facts
        if fact.type == "leader" and fact.detail == leaders.PURGED
    }
    assert purged == {("p1", "nomadhero"), ("p2", "letnevhero")}


# --- T-0333: a grouped pass record at the settled close of a reaction pause ----------------------


def _pause_state(passed: list[str], eligible: list[str]) -> GameState:
    """A state with an open reaction pause (``passed`` = who is recorded as passed so far)."""
    from src.core.game_state import ReactionPause

    state = _state()
    state.players["p3"] = PlayerState(player_id="p3", faction="ghost", color="white")
    state.seating_order = ["p1", "p2", "p3"]
    state.reaction_pause = ReactionPause(
        key="2|agenda.revealed|after|{}",
        event="agenda.revealed",
        moment="after",
        label="After the agenda is revealed",
        opened_at=100.0,
        seconds=5.0,
        eligible=list(eligible),
        passed=list(passed),
    )
    return state


def test_reactions_passed_grouped_only_at_close_and_no_auto_manual_split() -> None:
    """T-0333: nothing while the window is open; at release ONE grouped ``reactions.passed``
    entry names every passer the same way - engine auto-pass and manual pass alike."""
    from src.core import reaction_pause

    # p1 was engine-auto-passed at open, p2 passes manually below; p3 never answered (T-0346:
    # the timeout counts as a pass for p3 too - who is missing must never reveal a hand).
    opened = _pause_state(["p1"], ["p1", "p2", "p3"])
    still_open = reaction_pause.pass_pause(opened, "p2")
    assert still_open.reaction_pause is not None  # p1 and p3 have not clicked
    open_entry = derive_activity("reaction-pause:pass:p2", opened, still_open)
    assert open_entry is None or not any(
        f.type == "reactions_passed" for f in open_entry.facts
    )

    closed = reaction_pause.release(still_open, now=120.0)
    assert closed.reaction_pause is None
    entry = derive_activity("reaction-pause:release", still_open, closed)
    assert entry is not None
    assert (entry.kind, entry.action) == ("turn", "reactions.passed")
    assert entry.subject == "After the agenda is revealed"
    facts = [f for f in entry.facts if f.type == "reactions_passed"]
    assert [(f.player_id, f.detail) for f in facts] == [
        ("p1", "After the agenda is revealed"),
        ("p2", "After the agenda is revealed"),
        ("p3", "After the agenda is revealed"),
    ]
    # No hand leak: the three passes (auto, manual, timeout) are indistinguishable in the
    # facts - same type, same fields, no marker of how the pass arose.
    shapes = [
        {k: v for k, v in f.model_dump().items() if k != "player_id"} for f in facts
    ]
    assert shapes[0] == shapes[1] == shapes[2]
    assert "auto" not in entry.model_dump_json().lower()
    # Exactly once: the next commit finds no new trace (the seq watermark has moved past it).
    following = derive_activity("reaction-pause:release", closed, closed.clone())
    assert following is None or not any(
        f.type == "reactions_passed" for f in following.facts
    )


def test_reactions_passed_excludes_a_player_who_played_a_card() -> None:
    """T-0333 + T-0316/T-0353 attempts 1-3: a player who QUEUES a card in the pause is
    excluded from the grouped record at expiry (the resolver's own facts); the other
    (auto-)passer stays listed. Attempt 3/blocker 1: pass-THEN-play in the same pause is
    refused (``ValueError`` - a declined player comes back only after another resolution,
    R_abilities:73, and nothing resolves inside a protective pause), so that ordering now
    leaves the player IN the pass record with the card still in hand.

    Since T-0316 the play inside the pause is QUEUED (54.17): the card stays in hand until the
    pause ends and the settle resolves it. T-0353/4b: queueing no longer marks the player as
    having played (only the actual resolution does), so the exclusion now comes from the
    resolving settle's own ``queued_played`` fact in the release commit (T-0346 keeps that one
    filter; direct plays are already excluded via ``pause.played`` at record time).
    """
    from src.core import action_cards, reaction_pause, step_settle
    from tests.test_reaction_pause import _agenda

    registry = StaticDataRegistry()
    rider_params = {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2}

    def opened_agenda() -> GameState:
        state = _agenda(registry)  # p1 holds a playable rider, p3 a non-fitting card
        reaction_pause.sync(state, registry, now=100.0)
        assert state.reaction_pause is not None
        assert state.reaction_pause.eligible == ["p1", "p3"]
        assert state.reaction_pause.passed == ["p3"]  # engine auto-pass at open
        return state

    # Pass (commit 1) then play the rider while the window is still open: REFUSED
    # (attempt 3/blocker 1) - the card stays in hand, nothing queues, no commit happens.
    opened = opened_agenda()
    passed_then_played = reaction_pause.pass_pause(opened, "p1")
    assert passed_then_played.reaction_pause is not None
    assert passed_then_played.reaction_pause.passed == ["p3", "p1"]
    play_entry = derive_activity("reaction-pause:pass:p1", opened, passed_then_played)
    assert play_entry is None or not any(
        f.type == "reactions_passed" for f in play_entry.facts
    )
    with pytest.raises(ValueError, match="already passed"):
        action_cards.play_action_card(
            passed_then_played, registry, "p1", "lead_rider", rider_params
        )
    # The refused play changed nothing; at expiry p1 is a plain passer in the record.
    closed = reaction_pause.release(passed_then_played, now=120.0)
    entry = derive_activity("reaction-pause:release", passed_then_played, closed)
    assert entry is not None and entry.action == "reactions.passed"
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p1", "p3"]
    assert not any(f.type == "queued_played" for f in entry.facts)

    # Queue the rider FIRST (the queue answers the window): the settling release resolves
    # it, and the grouped record excludes the resolver by its resolution facts.
    opened = opened_agenda()
    played_state, implemented = action_cards.play_action_card(
        opened, registry, "p1", "lead_rider", rider_params
    )
    assert implemented
    assert played_state.players["p1"].private.action_cards == ["lead_rider"]
    assert [q.item_id for q in played_state.queued_plays] == ["lead_rider"]
    assert "lead_rider" not in played_state.decks.action_card_discard
    reaction_pause.sync(played_state, registry, now=101.0)  # the commit's settle keeps it open
    pause = played_state.reaction_pause
    assert pause is not None and pause.played == [] and "p1" in pause.passed
    closed = reaction_pause.release(played_state, now=120.0)
    settled = step_settle.settle_step(closed, registry, 120.0, "reaction-pause:release")
    assert settled.players["p1"].private.action_cards == []
    assert "lead_rider" in settled.decks.action_card_discard
    assert settled.queued_plays == []
    entry = derive_activity("reaction-pause:release", played_state, settled)
    assert entry is not None
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p3"]
    assert any(
        f.type == "queued_played" and f.player_id == "p1" and f.value == "lead_rider"
        for f in entry.facts
    )

    # Play first, then pass: attempt 2 - the queue itself answers the window, so a second
    # pass is refused ("already passed"); the exclusion is unchanged either way.
    opened = opened_agenda()
    played_first, implemented = action_cards.play_action_card(
        opened, registry, "p1", "lead_rider", rider_params
    )
    assert implemented
    assert [q.item_id for q in played_first.queued_plays] == ["lead_rider"]  # queued (T-0316)
    assert played_first.reaction_pause is not None
    assert "p1" in played_first.reaction_pause.passed  # queue counted as the answer
    assert played_first.reaction_pause.played == []
    with pytest.raises(ValueError, match="already passed"):
        reaction_pause.pass_pause(played_first, "p1")
    passed_after = played_first
    closed = reaction_pause.release(passed_after, now=120.0)
    settled = step_settle.settle_step(closed, registry, 120.0, "reaction-pause:release")
    entry = derive_activity("reaction-pause:release", passed_after, settled)
    assert entry is not None
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p3"]


def test_reactions_passed_settle_once_when_everybody_clicked() -> None:
    """The grouped record rides the commit that closes the window: the last person's click, or
    the preferences path (``settle_answered``) - never the clicks before it."""
    from src.core import reaction_pause, reaction_window
    from src.core.game_state import ControlType

    state = _pause_state(["p1"], ["p1", "p2"])  # p1 was passed by the engine
    first = reaction_pause.pass_pause(state, "p2")
    assert first.reaction_pause is not None  # p1 has not clicked (54.11)
    open_entry = derive_activity("reaction-pause:pass:p2", state, first)
    assert open_entry is None or not any(
        f.type == "reactions_passed" for f in open_entry.facts
    )
    closed = reaction_pause.pass_pause(first, "p1")
    assert closed.reaction_pause is None
    entry = derive_activity("reaction-pause:pass:p1", first, closed)
    assert entry is not None
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p1", "p2"]

    solo = _pause_state(["p1", "p2"], ["p1", "p2"])
    for pid in list(solo.players)[1:]:
        solo.players[pid].control_type = ControlType.BOT
    settled = reaction_window.settle_answered(solo, StaticDataRegistry())
    assert settled.reaction_pause is None
    entry = derive_activity("reaction-settings:auto-pass", solo, settled)
    assert entry is not None
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p1", "p2"]


def test_reactions_passed_when_sync_opens_and_closes_in_one_commit() -> None:
    """T-0333: a pause that opens and closes inside ``sync`` (solo, all engine-auto-passed)
    still leaves exactly one grouped fact - riding the opening commit's entry."""
    from src.core import reaction_pause
    from src.core.game_state import ControlType
    from tests.test_reaction_pause import _agenda

    registry = StaticDataRegistry()
    base = _agenda(registry)
    for pid in ("p2", "p3"):
        base.players[pid].control_type = ControlType.BOT
    for pid in ("p1", "p3"):
        base.players[pid].private.auto_pass_reactions = True
    before = base.clone()
    after = base.clone()
    reaction_pause.sync(after, registry, now=100.0)
    assert after.reaction_pause is None  # opened and settled inside the same sync
    entry = derive_activity("agenda:reveal", before, after)
    assert entry is not None
    facts = [f for f in entry.facts if f.type == "reactions_passed"]
    assert {f.player_id for f in facts} == {"p1", "p3"}
    assert all(f.detail == facts[0].detail and f.detail for f in facts)


def test_reactions_passed_published_in_seating_not_pass_order() -> None:
    """T-0333 attempt 3: ``passed`` order encodes how each pass arose (auto-passers are
    written at window open, manual passes appended later), so publishing it would leak who
    held a playable reaction. The grouped record always follows the pause's eligible
    (seating) order — for a mixed auto/manual window and for any manual permutation."""
    from src.core import reaction_pause
    from tests.test_reaction_pause import _agenda

    registry = StaticDataRegistry()

    # Seating [p1, p3]: p3 is engine-auto-passed at open (salvage does not fit), p1 passes
    # manually afterwards — internal passed order is [p3, p1], published must be [p1, p3].
    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    assert state.reaction_pause.eligible == ["p1", "p3"]
    assert state.reaction_pause.passed == ["p3"]  # auto-pass written first, at open
    passed = reaction_pause.pass_pause(state, "p1")  # manual pass appended later
    assert passed.reaction_pause is not None and passed.reaction_pause.passed == ["p3", "p1"]
    closed = reaction_pause.release(passed, now=120.0)
    entry = derive_activity("reaction-pause:release", passed, closed)
    assert entry is not None
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p1", "p3"]

    # All-manual passes in exact reverse seating order publish seating order too.
    synthetic = _pause_state([], ["p1", "p2", "p3"])
    for pid in ("p3", "p2"):
        synthetic = reaction_pause.pass_pause(synthetic, pid)
    assert synthetic.reaction_pause is not None
    assert synthetic.reaction_pause.passed == ["p3", "p2"]
    closed = reaction_pause.pass_pause(synthetic, "p1")  # the last click closes it (54.11)
    assert closed.reaction_pause is None
    entry = derive_activity("reaction-pause:pass:p1", synthetic, closed)
    assert entry is not None
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == [
        "p1",
        "p2",
        "p3",
    ]


def test_reactions_passed_window_passing_lists_all_non_players() -> None:
    """T-0346(a): when the window passes (``sync`` closes a pause whose window is gone) the
    grouped record is still ``eligible`` minus ``played`` - the silent holder (p3, never in the
    private ``passed`` list) is listed exactly like the auto-passer (p1), and the player who
    played (p2) is not."""
    from src.core import reaction_pause

    state = _pause_state(["p1"], ["p1", "p2", "p3"])
    assert state.reaction_pause is not None
    state.reaction_pause.played = ["p2"]  # p2 played a card in this window
    # p1 auto-passed at open (in ``passed``), p3 held a playable card and never answered.
    before = state.clone()
    reaction_pause.sync(state, StaticDataRegistry(), now=101.0)
    assert state.reaction_pause is None  # the window is gone: sync closed the pause
    entry = derive_activity("reaction-pause:release", before, state)
    assert entry is not None and entry.action == "reactions.passed"
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p1", "p3"]


def test_reactions_passed_excludes_faction_component_user() -> None:
    """T-0346(b): a player who used a faction component in the pause (the use resolves at once
    because its window is outside the pause's group, T-0353/7) is marked ``played`` and stays
    out of the grouped record at expiry; the silent eligible players are listed."""
    from src.core import faction_components, reaction_pause
    from src.core.game_state import ReactionPause
    from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

    registry = StaticDataRegistry()
    state = _revealed(registry, [LAW, DIRECTIVE], {"p3": ["salvage"]})
    state.players["p1"].faction = "xxcha"  # Quash belongs to the Xxcha
    state.players["p1"].strategic_cc = 2
    state.reaction_pause = ReactionPause(
        key="synthetic", event="strategy.action", moment="when", label="Strategic action",
        subject="p1", opened_at=100.0, eligible=["p1", "p2", "p3"], seconds=5.0,
    )
    used, implemented = faction_components.play(state, registry, "p1", "ability", "quash")
    assert implemented
    assert used.queued_plays == []  # resolved at once, not queued
    assert used.reaction_pause is not None and used.reaction_pause.played == ["p1"]

    closed = reaction_pause.release(used, now=120.0)
    entry = derive_activity("reaction-pause:release", used, closed)
    assert entry is not None and entry.action == "reactions.passed"
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p2", "p3"]


def test_reactions_passed_excludes_promissory_note_player() -> None:
    """T-0346(c): a player who played a promissory note in the pause (resolving at once because
    its window is outside the pause's group) is marked ``played`` and stays out of the grouped
    record at expiry."""
    from src.core import reaction_pause
    from src.core.game_state import ReactionPause
    from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

    registry = StaticDataRegistry()
    state = _revealed(registry, [LAW, DIRECTIVE], {"p3": ["salvage"]})
    state.players["p1"].faction = "xxcha"  # Political Favor's owner
    state.players["p2"].private.promissory_notes = ["favor"]
    state.reaction_pause = ReactionPause(
        key="synthetic", event="strategy.action", moment="when", label="Strategic action",
        subject="p1", opened_at=100.0, eligible=["p1", "p2", "p3"], seconds=5.0,
    )
    played, _implemented = promissory_play.play(state, registry, "p2", "favor", {})
    assert played.queued_plays == []  # resolved at once, not queued
    assert played.reaction_pause is not None and played.reaction_pause.played == ["p2"]

    closed = reaction_pause.release(played, now=120.0)
    entry = derive_activity("reaction-pause:release", played, closed)
    assert entry is not None and entry.action == "reactions.passed"
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p1", "p3"]


def test_reactions_passed_record_independent_of_hands() -> None:
    """T-0346(d) hand-independence regression: two pauses that differ only in whether a silent
    player holds a playable card (their private ``passed`` lists differ) publish the IDENTICAL
    grouped record - both list every eligible non-player."""
    from src.core import reaction_pause
    from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

    def record(p3_hand: list[str]) -> tuple[list[str | None], list[str]]:
        registry = StaticDataRegistry()
        state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": p3_hand})
        reaction_pause.sync(state, registry, now=100.0)
        assert state.reaction_pause is not None
        assert state.reaction_pause.eligible == ["p1", "p3"]
        private_passed = list(state.reaction_pause.passed)
        closed = reaction_pause.release(state, now=120.0)
        entry = derive_activity("reaction-pause:release", state, closed)
        assert entry is not None and entry.action == "reactions.passed"
        return (
            [f.player_id for f in entry.facts if f.type == "reactions_passed"],
            private_passed,
        )

    holder_record, holder_passed = record(["lead_rider"])  # p1 and p3 both hold a playable card
    empty_record, empty_passed = record(["salvage"])  # p3's card does not fit the window
    assert holder_passed != empty_passed  # the private lists really differ (setup is not vacuous)
    assert holder_record == empty_record == ["p1", "p3"]


def test_reactions_passed_keeps_passer_with_action_card_fact_in_same_commit() -> None:
    """T-0346: an ``action_card`` fact in the closing commit does NOT drop a passer. The record
    already excludes everyone in ``pause.played``; a card played in the same commit but outside
    the pause (e.g. the play that opened the window) leaves its player a plain passer in this
    pause - the old fact filter wrongly dropped them."""
    label = "After the agenda is revealed"
    before = _pause_state([], ["p1", "p2"])
    before.players["p2"].private.action_cards = ["mb1"]
    after = before.clone()
    after.players["p2"].private.action_cards = []
    after.decks.action_card_discard = ["mb1"]  # p2's card lies face up: its fact names p2
    after.ability_note_seq = 1
    after.ability_notes = [
        {
            "seq": "1", "player": "p1", "component": "reactions:passed", "detail": label,
            "reactions_passed": True, "label": label, "passed": ["p1", "p2"],
        }
    ]
    entry = derive_activity("reaction-pause:release", before, after)
    assert entry is not None and entry.action == "reactions.passed"
    assert any(
        f.type == "action_card" and f.player_id == "p2" for f in entry.facts
    )  # the same-commit card fact really is present (setup is not vacuous)
    assert [f.player_id for f in entry.facts if f.type == "reactions_passed"] == ["p1", "p2"]


def _agenda_vote_state(*, blocked: list[str], abstained: list[str]) -> GameState:
    state = _state()
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(
        agenda_id="regulations", blocked=list(blocked), abstained=list(abstained)
    )
    return state


def test_pax_unable_voter_is_could_not_vote_not_abstained() -> None:
    """T-0418 / PAX 8.14b: a pass landing in ``agenda.blocked`` (T-0413) is not an abstention."""
    before = _agenda_vote_state(blocked=[], abstained=[])
    after = _agenda_vote_state(blocked=["p1"], abstained=[])
    assert after.agenda is not None and "p1" in after.agenda.blocked
    assert after.agenda.abstained == []  # setup is not vacuous: p1 never abstained
    entry = derive_activity("agenda:abstain:p1", before, after)
    assert entry is not None
    assert (entry.kind, entry.action, entry.actor_id) == (
        "scoring", "agenda.cannot_vote", "p1"
    )


def test_official_zero_vote_pass_stays_abstained() -> None:
    """T-0418: an official-game pass (``agenda.abstained``) keeps the abstain line."""
    before = _agenda_vote_state(blocked=[], abstained=[])
    after = _agenda_vote_state(blocked=[], abstained=["p1"])
    assert after.agenda is not None and after.agenda.abstained == ["p1"]
    entry = derive_activity("agenda:abstain:p1", before, after)
    assert entry is not None
    assert (entry.kind, entry.action, entry.actor_id) == (
        "scoring", "agenda.abstain", "p1"
    )


# --- Official/PAX Assail +1 in the feed (T-0448) ----------------------------------------------


def _assail_combat_entry(registry: StaticDataRegistry, *, with_plot: bool) -> Any:
    """One space combat round: the Obsidian's 2 cruisers against p2's cruiser."""
    state = _state()
    state.players["p1"].faction = "obsidian"
    if with_plot:
        state.players["p1"].plots = [PlotCard(identifier=1, tokens=["p2"], plot="assail")]
    state.active_system = "101"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.rng_seed = 11
    state.systems["101"] = SystemState(
        position="101", system_id="27",
        space_units={"p1": {"cruiser": 2}, "p2": {"cruiser": 1}},
    )
    with bound_registry(registry):
        before = battle.start_combat(state, HexGrid(), registry).clone()
        assert before.active_combat is not None
        assert before.active_combat.step is CombatStep.ROLL
        after = battle.roll_round(before, HexGrid(), registry)
    # ``None`` = the round produced no feed facts at all (the non-puppeted case below).
    return derive_activity("battle:roll", before, after)


def test_official_assail_bonus_reaches_the_feed_once_per_roll_group(
    registry: StaticDataRegistry,
) -> None:
    """T-0448: 2 cruisers = 1 roll group = exactly 1 ``genericcards:assail`` fact (not per die)."""
    entry = _assail_combat_entry(registry, with_plot=True)
    facts = [
        f for f in (entry.facts if entry is not None else [])
        if f.type == "ability_used" and f.value == "genericcards:assail"
    ]
    assert len(facts) == 1, facts
    assert facts[0].player_id == "p1"
    assert (facts[0].detail or "").startswith("+1 to 2 combat rolls against ")


def test_pax_assail_bonus_reaches_the_feed_once_per_roll_group(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0448: the PAX Assail reuses the same MODIFY hook, so it gets the same feed note."""
    entry = _assail_combat_entry(pax_registry, with_plot=True)
    facts = [
        f for f in (entry.facts if entry is not None else [])
        if f.type == "ability_used" and f.value == "genericcards:assail"
    ]
    assert len(facts) == 1, facts
    assert facts[0].player_id == "p1"
    assert (facts[0].detail or "").startswith("+1 to 2 combat rolls against ")


def test_assail_no_feed_note_against_a_non_puppeted_player(
    registry: StaticDataRegistry,
) -> None:
    """T-0448: without a revealed Assail on the opponent there is no Assail fact at all."""
    entry = _assail_combat_entry(registry, with_plot=False)
    # The identical setup WITH the plot yields the fact (tests above), so a ``None`` entry
    # here (no facts produced) or an entry without the fact both prove the gate.
    assert entry is None or not any(
        f.type == "ability_used" and f.value == "genericcards:assail"
        for f in entry.facts
    )


def test_harrow_assail_bonus_reaches_the_feed(registry: StaticDataRegistry) -> None:
    """T-0448 review: Harrow's in-combat Bombardment (``combat_bombardment.roll``) notes
    Assail once per rolled group - here the dreadnought's single die."""
    from src.core import combat_bombardment
    from tests.factions.test_l1z1x import _harrow_state

    state = _harrow_state()
    state.players["p1"].faction = "obsidian"
    state.players["p1"].plots = [PlotCard(identifier=1, tokens=["p2"], plot="assail")]
    before = state.clone()
    with bound_registry(registry):
        combat_bombardment.roll(state, registry, "p1")
    entry = derive_activity("misc:update", before, state)
    facts = [
        f for f in (entry.facts if entry is not None else [])
        if f.type == "ability_used" and f.value == "genericcards:assail"
    ]
    assert len(facts) == 1, facts
    assert facts[0].player_id == "p1"
    assert (facts[0].detail or "").startswith("+1 to 1 Bombardment roll against ")


def test_pax_tactical_bombardment_assail_bonus_reaches_the_feed(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0448 review: PAX Tactical Bombardment notes Assail per target owner - only the
    puppeted p2 (not p3) gets the fact, for the single die rolled."""
    from src.core import action_cards as cards
    from tests.test_pax_action_cards import _die_seed, _tactical_mixed_owner_state

    before = _tactical_mixed_owner_state(_die_seed(4))
    with bound_registry(pax_registry):
        after, _implemented = cards.play_action_card(
            before, pax_registry, "p1", "tactical", {"position": "000"}
        )
    entry = derive_activity("action-card:tactical", before, after)
    facts = [
        f for f in (entry.facts if entry is not None else [])
        if f.type == "ability_used" and f.value == "genericcards:assail"
    ]
    assert len(facts) == 1, facts
    assert facts[0].player_id == "p1"
    assert (facts[0].detail or "").startswith("+1 to 1 Bombardment roll against ")


def test_exploration_draw_reveal_carries_the_explored_planet() -> None:
    """T-0487 (PT-18): the exploration ``card_revealed`` fact names its planet and system,
    so the banner and the Activity line can say where the card was drawn."""
    from src.core.game_state import ExplorationState, ExploreCurrent

    before = _state()
    after = before.clone()
    after.exploration = ExplorationState(
        player_id="p1",
        position="101",
        current=ExploreCurrent(planet="lodor", deck="industrial", card_id="abandonedkeel1"),
    )
    entry = derive_activity("exploration:draw:lodor", before, after)
    assert entry is not None
    revealed = [f for f in entry.facts if f.type == "card_revealed"]
    assert [(f.value, f.planet, f.position) for f in revealed] == [
        ("abandonedkeel1", "lodor", "101")
    ]


def test_frontier_draw_reveal_carries_position_and_no_planet() -> None:
    """T-0487: a frontier exploration has no planet (``planet=""`` in state) - the fact
    carries the system position only, never an empty planet id."""
    from src.core.game_state import ExplorationState, ExploreCurrent

    before = _state()
    after = before.clone()
    after.exploration = ExplorationState(
        player_id="p1",
        position="42",
        current=ExploreCurrent(planet="", deck="frontier", card_id="urf1"),
    )
    entry = derive_activity("exploration:draw:frontier", before, after)
    assert entry is not None
    revealed = [f for f in entry.facts if f.type == "card_revealed"]
    assert [(f.value, f.planet, f.position) for f in revealed] == [("urf1", None, "42")]


def test_silence_use_is_one_legendary_ability_line() -> None:
    """T-0551: Silence's cruiser placement names the planet, the ship and the system."""
    before = _state()
    before.systems["102"] = SystemState(position="102", system_id="46")
    before.systems["102"].space_units["p1"] = {"carrier": 1}
    after = before.clone()
    after.systems["102"].space_units["p1"] = {"carrier": 1, "cruiser": 1}
    after.players["p1"].exhausted_legendaries = ["silence"]
    entry = derive_activity("offer:accept:of1", before, after)
    assert entry is not None
    found = [f for f in entry.facts if f.type == "legendary_ability"]
    assert [(f.player_id, f.value, f.detail, f.position, f.units) for f in found] == [
        ("p1", "silence", "cruiser", "102", {"cruiser": 1})
    ]


def test_echo_use_is_one_legendary_ability_line() -> None:
    """T-0551: Echo's frontier token names the planet and the system it landed in."""
    before = _state()
    before.systems["103"] = SystemState(position="103", system_id="47")
    after = before.clone()
    after.systems["103"].frontier_token = True
    after.players["p1"].exhausted_legendaries = ["echo"]
    entry = derive_activity("offer:accept:of1", before, after)
    assert entry is not None
    found = [f for f in entry.facts if f.type == "legendary_ability"]
    assert [(f.player_id, f.value, f.detail, f.position) for f in found] == [
        ("p1", "echo", "frontier_token", "103")
    ]


def test_domna_use_is_one_legendary_ability_line() -> None:
    """T-0551: Domna's ship move nets to zero in unit totals - the line names both systems."""
    before = _state()
    before.systems["102"] = SystemState(position="102", system_id="46")
    before.systems["102"].space_units["p1"] = {"cruiser": 1}
    before.systems["103"] = SystemState(position="103", system_id="47")
    after = before.clone()
    after.systems["102"].space_units["p1"] = {}
    after.systems["103"].space_units["p1"] = {"cruiser": 1}
    after.players["p1"].exhausted_legendaries = ["domna"]
    entry = derive_activity("offer:accept:of1", before, after)
    assert entry is not None
    found = [f for f in entry.facts if f.type == "legendary_ability"]
    assert [
        (f.player_id, f.value, f.detail, f.source_position, f.position, f.units) for f in found
    ] == [("p1", "domna", "cruiser", "102", "103", {"cruiser": 1})]


def test_prism_use_is_one_legendary_ability_line() -> None:
    """T-0552: Prism's swap names the purged and gained technologies in one line."""
    before = _state()
    before.players["p1"].technologies = ["md"]
    after = before.clone()
    after.players["p1"].technologies = ["sr"]
    after.players["p1"].exhausted_legendaries = ["prism"]
    entry = derive_activity("offer:accept:of1", before, after)
    assert entry is not None
    found = [f for f in entry.facts if f.type == "legendary_ability"]
    assert [(f.player_id, f.value, f.detail) for f in found] == [
        ("p1", "prism", "md|sr")
    ]


def test_tarrock_prediction_is_public_in_the_feed() -> None:
    """T-0552: the aloud prediction lands in the feed with the predicted outcome."""
    from src.core.game_state import AgendaPhaseState, AgendaStep

    before = _state()
    before.agenda = AgendaPhaseState(
        step=AgendaStep.VOTE, agenda_id="revolution", kind="for_against",
        outcomes=["for", "against"],
    )
    after = before.clone()
    assert after.agenda is not None
    after.agenda.tarrock_predictions = {"p1": "for"}
    after.players["p1"].exhausted_legendaries = ["tarrock"]
    entry = derive_activity("offer:accept:of1", before, after)
    assert entry is not None
    found = [f for f in entry.facts if f.type == "legendary_ability"]
    assert [(f.player_id, f.value, f.detail) for f in found] == [
        ("p1", "tarrock", "for")
    ]
    # No resolution yet: no result fact rides along.
    assert not [f for f in entry.facts if f.type == "tarrock_result"]


def test_tarrock_result_correct_and_wrong() -> None:
    """T-0552: the resolution commit settles the prediction - delta 1 drew a secret."""
    from src.core.game_state import AgendaPhaseState, AgendaStep

    def settled(outcome: str) -> list[ActivityFact]:
        before = _state()
        before.agenda = AgendaPhaseState(
            step=AgendaStep.COUNTED, agenda_id="revolution", kind="for_against",
            outcomes=["for", "against"], tarrock_predictions={"p1": "for"},
        )
        after = before.clone()
        assert after.agenda is not None
        after.agenda.tarrock_predictions = {}
        after.agenda.resolved_outcome = outcome
        entry = derive_activity("agenda:confirm:p1", before, after)
        assert entry is not None
        return [f for f in entry.facts if f.type == "tarrock_result"]

    assert [(f.player_id, f.value, f.detail, f.delta) for f in settled("for")] == [
        ("p1", "tarrock", "for", 1)
    ]
    assert [(f.player_id, f.value, f.detail, f.delta) for f in settled("against")] == [
        ("p1", "tarrock", "for", 0)
    ]


def test_tarrock_over_limit_return_is_its_own_feed_entry() -> None:
    """T-0552 attempt 2: the resolution commit announced the draw (hand +1); answering the
    mandatory return offer is a separate entry (hand -1) through the existing hand facts."""
    before = _state()
    before.players["p1"].private.secret_objectives = ["s1", "s2", "s3", "sec_a"]
    after = before.clone()
    after.players["p1"].private.secret_objectives = ["s2", "s3", "sec_a"]
    entry = derive_activity("offer:accept:of2", before, after)
    assert entry is not None
    found = [
        f for f in entry.facts
        if f.type == "hand" and f.value == "secret_objectives"
    ]
    assert [(f.player_id, f.delta) for f in found] == [("p1", -1)]


# --- T-0583: whose turn and which tactical step an entry belongs to ----------------------------


def test_activation_entry_carries_turn_player_and_activation_step() -> None:
    """T-0583: the activating commit belongs to p1's turn and the Activation step."""
    before = _state()
    after = before.clone()
    after.tactical_step = TacticalStep.MOVEMENT  # activation starts the step machine
    entry = derive_activity("tactical:activate:000", before, after)
    assert entry is not None
    assert entry.action == "tactical.activate"
    assert entry.turn_player == "p1"
    assert entry.step == "ACTIVATION"


def test_movement_commit_carries_movement_step() -> None:
    """T-0583: a movement commit runs in the Movement step of the current turn."""
    before = _state()
    before.tactical_step = TacticalStep.MOVEMENT
    after = before.clone()
    entry = derive_activity("tactical:move:101", before, after)
    assert entry is not None
    assert (entry.turn_player, entry.step) == ("p1", "MOVEMENT")


def test_strategy_phase_pick_has_no_turn_player_or_step() -> None:
    """T-0583: outside the action phase there is no turn holder and no tactical step."""
    before = _state()
    before.phase = Phase.STRATEGY
    after = before.clone()
    entry = derive_activity("strategy:pick:p2:3", before, after)
    assert entry is not None
    assert (entry.turn_player, entry.step) == (None, None)


def test_another_players_secondary_belongs_to_the_turn_holders_turn() -> None:
    """T-0583: p2's secondary during p1's turn keeps actor p2 but turn_player p1."""
    before = _state()  # ACTION phase, p1's turn
    after = before.clone()
    entry = derive_activity("strategy:secondary:p2:3", before, after)
    assert entry is not None
    assert (entry.actor_id, entry.turn_player) == ("p2", "p1")


def test_combat_entry_also_carries_turn_player_and_step() -> None:
    """T-0583: the battle/invasion entry path fills the same shared fields."""
    before = _state()
    before.tactical_step = TacticalStep.SPACE_COMBAT
    before.active_combat = ActiveCombat(
        kind="space", position="101", attacker="p1", defender="p2"
    )
    after = before.clone()
    after.active_combat = None
    entry = derive_activity("battle:close", before, after)
    assert entry is not None
    assert (entry.action, entry.turn_player, entry.step) == (
        "combat.end", "p1", "SPACE_COMBAT"
    )


def test_old_activity_entry_without_turn_or_step_loads_from_save(tmp_path: Any) -> None:
    """T-0583: an old snapshot whose activity JSON lacks the new keys loads with None defaults."""
    from src.api.connection_manager import ConnectionManager
    from src.api.state_service import StateService

    legacy = (
        '{"kind":"turn","action":"turn.pass","actor_id":"p1","target_id":"p2",'
        '"subject":null,"detail":null,"round":2,"phase":"ACTION","facts":[]}'
    )
    path = tmp_path / "legacy.save"
    store = EventStore(path)
    store.commit(_state(), label="turn:pass", activity_json=legacy)
    store.close()
    reopened = EventStore(path)
    try:
        rows = StateService(reopened, ConnectionManager()).activity_feed()
        assert len(rows) == 1
        loaded = rows[0][4]
        assert loaded is not None
        assert (loaded.kind, loaded.action, loaded.round, loaded.phase) == (
            "turn", "turn.pass", 2, "ACTION"
        )
        assert (loaded.turn_player, loaded.step) == (None, None)
        dumped = loaded.model_dump()
        assert dumped["turn_player"] is None and dumped["step"] is None
    finally:
        reopened.close()


def test_fact_type_is_closed() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ActivityFact.model_validate({"type": "no_such_fact_type"})


def test_from_stored_drops_unknown_fact_type() -> None:
    raw = json.dumps(
        {
            "kind": "misc",
            "action": "update",
            "facts": [
                {"type": "vp", "player_id": "p1", "delta": 1},
                {"type": "stale_fact_type", "player_id": "p1"},
            ],
        }
    )
    entry = Activity.from_stored(raw)
    assert entry.action == "update"
    assert [(f.type, f.player_id, f.delta) for f in entry.facts] == [("vp", "p1", 1)]


def test_from_stored_maps_unknown_action_to_update() -> None:
    raw = json.dumps({"kind": "turn", "action": "game.new"})
    entry = Activity.from_stored(raw)
    assert (entry.kind, entry.action) == ("turn", "update")


# --- T-0593: setup HOME commit and automatic Custodians / Stage I reveal in the feed ---------


def _setup_game(api_client: ApiClientFactory, registry: StaticDataRegistry) -> TestClient:
    client = api_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post(
        "/game/new", json={"players": [{"faction_id": "winnu"}, {"faction_id": "sol"}]}
    ).status_code == 200
    return client


def _choose_secret(client: TestClient, player_id: str) -> None:
    state = client.get("/state").json()["state"]
    candidate = state["players"][player_id]["private"]["secret_candidates"][0]
    resp = client.post(
        "/setup/secret", json={"player_id": player_id, "objective_id": candidate}
    )
    assert resp.status_code == 200, resp.text


def test_setup_home_commit_reports_placement_and_starting_tech(
    api_client: ApiClientFactory, registry: StaticDataRegistry
) -> None:
    client = _setup_game(api_client, registry)
    _choose_secret(client, "p1")
    resp = client.post(
        "/setup/home",
        json={
            "player_id": "p1",
            "placement": {"winnu": {"infantry": 2, "pds": 1, "spacedock": 1}},
            "starting_tech": ["nm"],
        },
    )
    assert resp.status_code == 200, resp.text
    entries = [e["activity"] for e in client.get("/history/activity").json()["entries"]]
    entry = next(a for a in entries if a["action"] == "setup.home")
    assert entry["actor_id"] == "p1"
    placement = [
        (f["player_id"], f["value"], f["units"])
        for f in entry["facts"]
        if f["type"] == "setup_placement"
    ]
    assert placement == [("p1", "winnu", {"infantry": 2, "pds": 1, "spacedock": 1})]
    techs = [
        (f["player_id"], f["value"])
        for f in entry["facts"]
        if f["type"] == "tech"
    ]
    assert techs == [("p1", "nm")]
    # Setup is still in progress: no automatic Custodians / reveal yet.
    assert not any(f["type"] == "custodians_placed" for f in entry["facts"])
    assert not any(f["type"] == "objective_revealed" for f in entry["facts"])


def test_last_setup_commit_reports_custodians_and_revealed_objectives(
    api_client: ApiClientFactory, registry: StaticDataRegistry
) -> None:
    client = _setup_game(api_client, registry)
    _choose_secret(client, "p1")
    assert client.post(
        "/setup/home",
        json={
            "player_id": "p1",
            "placement": {"winnu": {"infantry": 2, "pds": 1, "spacedock": 1}},
            "starting_tech": ["nm"],
        },
    ).status_code == 200
    _choose_secret(client, "p2")
    resp = client.post(
        "/setup/home",
        json={"player_id": "p2", "placement": {"jord": {"infantry": 5, "spacedock": 1}}},
    )
    assert resp.status_code == 200, resp.text
    state = client.get("/state").json()["state"]
    assert state["setup"] is None
    entries = [e["activity"] for e in client.get("/history/activity").json()["entries"]]
    entry = next(
        a
        for a in entries
        if a["action"] == "setup.home" and a["actor_id"] == "p2"
    )
    facts = entry["facts"]
    assert [
        (f["value"], f["units"]) for f in facts if f["type"] == "setup_placement"
    ] == [("jord", {"infantry": 5, "spacedock": 1})]
    assert any(f["type"] == "custodians_placed" for f in facts)
    revealed = [f["value"] for f in facts if f["type"] == "objective_revealed"]
    assert len(revealed) == 2
    assert set(revealed) == set(state["objectives"]["revealed"])



# --- T-0650: PAX Destroy Heretical Works scoring names the exhausted planet -------------------


def test_pax_destroy_heretical_works_scoring_entry_names_exhausted_planet() -> None:
    before = _state()
    before.phase = Phase.STATUS
    before.players["p1"].private.secret_objectives = ["dhw"]
    before.players["p1"].relic_fragments = ["crf1", "hrf1"]
    after = before.clone()
    after.players["p1"].private.secret_objectives = []
    after.players["p1"].scored_secrets = ["dhw"]
    after.players["p1"].relic_fragments = []
    after.players["p1"].exhausted_planets = ["centauri"]
    entry = derive_activity("status:score:dhw", before, after)
    assert entry is not None
    facts = [(fact.type, fact.player_id, fact.value) for fact in entry.facts]
    assert ("secret_scored", "p1", "dhw") in facts
    assert ("planet_exhausted", "p1", "centauri") in facts



# --- T-0651: PAX Hack Election and Overrule facts --------------------------------------------


def test_pax_hack_election_votes_moved_in_the_feed() -> None:
    """T-0651: Hack Election's effect is one votes_moved fact for the voter."""
    from src.core import action_cards as cards
    from tests.test_pax_action_cards import _hack_vote_state, _tactical_state

    registry = StaticDataRegistry(content_set=variants.PAX)
    before = _hack_vote_state(_tactical_state(1))
    with bound_registry(registry):
        after, implemented = cards.play_action_card(
            before, registry, "p1", "hack", {"outcome": "p1"}
        )
    assert implemented
    entry = derive_activity("action-card:hack", before, after)
    assert entry is not None
    moved = [fact for fact in entry.facts if fact.type == "votes_moved"]
    assert [(fact.player_id, fact.value, fact.detail, fact.delta) for fact in moved] == [
        ("p2", "p1", "p2", 5)
    ]


def test_pax_overrule_performed_in_the_feed() -> None:
    """T-0651: Overrule names the strategy card ability it performed for the gained planet."""
    from src.core import action_cards as cards
    from tests.test_pax_action_cards import _overrule_gain_state, _tactical_state

    registry = StaticDataRegistry(content_set=variants.PAX)
    before = _overrule_gain_state(_tactical_state(1), home_for_previous=True)
    with bound_registry(registry):
        after, implemented = cards.play_action_card(
            before, registry, "p1", "overrule", {"initiative": 5}
        )
    assert implemented
    entry = derive_activity("action-card:overrule", before, after)
    assert entry is not None
    found = [fact for fact in entry.facts if fact.type == "overrule_performed"]
    assert [
        (fact.player_id, fact.value, fact.detail, fact.planet, fact.position)
        for fact in found
    ] == [("p1", "5", "primary", "pl", "000")]


# --- T-0652: PAX Lucky Shot and Ancient Burial Sites facts -----------------------------------


def test_pax_lucky_shot_destroyed_units_in_the_feed() -> None:
    """T-0652: Lucky Shot's destroyed target is a ``units`` fact for its owner."""
    from src.core import action_cards as cards
    from tests.test_pax_lucky_shot_burial_sites import _lucky_state

    registry = StaticDataRegistry(content_set=variants.PAX)
    before = _lucky_state(dice=[6])
    before.systems["000"].space_units = {"p1": {"cruiser": 1}}
    with bound_registry(registry):
        after, implemented = cards.play_action_card(
            before, registry, "p2", "lucky",
            {"target_0": "000|space|p1|cruiser"},
        )
    assert implemented
    entry = derive_activity("action-card:lucky", before, after)
    assert entry is not None
    units = [fact for fact in entry.facts if fact.type == "units"]
    assert [(fact.player_id, fact.value, fact.delta) for fact in units] == [
        ("p1", "cruiser", -1)
    ]


def test_pax_ancient_burial_sites_exhausted_planets_in_the_feed() -> None:
    """T-0652: Ancient Burial Sites names each newly exhausted planet and its owner."""
    from src.core import action_cards as cards
    from tests.test_pax_lucky_shot_burial_sites import (
        _abs_state,
        _planets_with_trait,
    )

    registry = StaticDataRegistry(content_set=variants.PAX)
    cultural = _planets_with_trait(registry, "cultural")
    before = _abs_state(registry, {cultural[0]: "p1", cultural[1]: "p2"})
    with bound_registry(registry):
        after, implemented = cards.play_action_card(
            before, registry, "p1", "abs", {"trait": "cultural"}
        )
    assert implemented
    entry = derive_activity("action-card:abs", before, after)
    assert entry is not None
    exhausted = [fact for fact in entry.facts if fact.type == "planet_exhausted"]
    assert sorted((fact.player_id, fact.value) for fact in exhausted) == [
        ("p1", cultural[0]),
        ("p2", cultural[1]),
    ]


# --- T-0653: PAX general technology facts -----------------------------------------------------


def test_pax_antimass_reroll_reaches_the_feed(pax_registry: StaticDataRegistry) -> None:
    """PAX Antimass Deflectors: accepting the reroll exhausts the card and notes the reroll."""
    from tests.test_pax_tech_generic_a import _amd_roll, _amd_roll_state, _antimass_offer

    with bound_registry(pax_registry):
        state = _amd_roll(_amd_roll_state("43"), pax_registry)
        offer = _antimass_offer(state)
        assert offer is not None
        before = state.clone()
        after = triggers.accept_offer(state, "p2", offer.id, {"dice": ["0:0"]})
        entry = derive_activity(f"offer:accept:{offer.id}", before, after)
    assert entry is not None
    facts = [(fact.type, fact.player_id, fact.value, fact.detail) for fact in entry.facts]
    assert ("tech_exhausted", "p2", "amd", None) in facts
    assert (
        "ability_used",
        "p2",
        "technologies:amd",
        "rerolled 1 of the attacker's dice",
    ) in facts


def test_pax_light_wave_exhaust_and_ready_reach_the_feed(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Light/Wave Deflector: the exhaust and the post-movement ready are both visible."""
    from src.core import movement as movement_core
    from src.core.game_events import GameEvent, Moment
    from tests.test_pax_tech_generic_a import _lwd_fire_state, _lwd_ready_offer, _lwd_state

    with bound_registry(pax_registry):
        state, _grid = _lwd_state(trade_goods=1)
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": "201"},
        )
        offer = next(
            o for o in state.pending_offers
            if o.player_id == "p1" and "exhaust" in o.label
        )
        before = state.clone()
        after = triggers.accept_offer(state, "p1", offer.id, {})
        entry = derive_activity(f"offer:accept:{offer.id}", before, after)
        assert entry is not None
        assert (
            "tech_exhausted", "p1", "lwd"
        ) in {(f.type, f.player_id, f.value) for f in entry.facts}

        ready_state = _lwd_fire_state(("101",), trade_goods=1)
        movement_core.fire_ships_moved(
            ready_state, "p1", "201", "000", {"cruiser": 1},
            route=["000", "101", "201"],
        )
        ready = _lwd_ready_offer(ready_state)
        assert ready is not None
        ready_before = ready_state.clone()
        readied = triggers.accept_offer(
            ready_state, "p1", ready.id, {"planets": [], "trade_goods": 1}
        )
        ready_entry = derive_activity(f"offer:accept:{ready.id}", ready_before, readied)
    assert ready_entry is not None
    assert (
        "tech_readied", "p1", "lwd"
    ) in {(f.type, f.player_id, f.value) for f in ready_entry.facts}


def test_pax_integrated_economy_action_reaches_the_feed(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Integrated Economy ACTION: exhausts the card and notes the resource spend."""
    from src.core import technology_abilities

    state = _state()
    state.active_system = "000"
    state.systems["000"] = SystemState(
        position="000", system_id="19",
        planet_owners={"wellon": "p1"},
        planet_units={"wellon": {"p1": {"spacedock": 1}}},
    )
    state.players["p1"].technologies = ["ie"]
    state.players["p1"].trade_goods = 2
    state.players["p1"].home_position = "000"
    before = state.clone()
    with bound_registry(pax_registry):
        technology_abilities.run_action_effect(
            state, pax_registry, "p1", "ie",
            {"unit": "000|wellon|spacedock", "planets": [], "trade_goods": 2},
        )
        entry = derive_activity("component-action:ie", before, state)
    assert entry is not None
    assert (entry.action, entry.subject) == ("tactical.component", "ie")
    facts = [(fact.type, fact.player_id, fact.value, fact.detail) for fact in entry.facts]
    assert ("tech_exhausted", "p1", "ie", None) in facts
    assert (
        "ability_used",
        "p1",
        "technologies:ie",
        "spends 2 resources to use PRODUCTION",
    ) in facts


def test_pax_dacxive_placement_reaches_the_feed(pax_registry: StaticDataRegistry) -> None:
    """PAX Dacxive: the placement from reinforcements is an ability note with its planet."""
    from src.core import unit_ops

    state = _state()
    state.active_system = "000"
    state.systems["000"] = SystemState(
        position="000", system_id="19",
        planet_units={"wellon": {"p1": {"infantry": 1}}},
        planet_owners={"wellon": "p2"},
    )
    state.players["p1"].technologies = ["dxa"]
    state.players["p1"].actions_this_turn = 1
    state.players["p1"].took_action_this_turn = True
    with bound_registry(pax_registry):
        unit_ops.remove_units(
            state, state.systems["000"], "wellon", "p1", "infantry", 1,
            unit_ops.UnitCause.DESTROYED,
        )
        offer = next(
            o for o in state.pending_offers
            if o.player_id == "p1" and "Dacxive" in o.label
        )
        before = state.clone()
        after = triggers.accept_offer(state, "p1", offer.id, {})
        entry = derive_activity(f"offer:accept:{offer.id}", before, after)
    assert entry is not None
    fact = next(
        f for f in entry.facts
        if f.type == "ability_used" and f.value == "technologies:dxa"
    )
    assert (fact.player_id, fact.position, fact.planet, fact.units) == (
        "p1", "000", "wellon", {"infantry": 1}
    )


# --- T-0907: the component that was really used (Ssruu, RULES.md 62.22) ----------------------


def _component_facts(entry: Activity | None) -> list[tuple[str, str | None, str | None]]:
    assert entry is not None
    return [
        (f.type, f.player_id, f.via) for f in entry.facts if f.type in ("effect", "ability_used")
    ]


def _mendosa_entries(registry: StaticDataRegistry) -> tuple[Activity | None, Activity | None]:
    """The feed entry of Ssruu used as Captain Mendosa, and of the same agent as a deal (54.15)."""
    from src.core import offers
    from src.core.state_grid import grid_from_state
    from tests import test_cooperative as coop
    from tests.factions.test_saar import RIVAL

    with bound_registry(registry):
        state = coop._yssaril_activated(registry)
        copied = offers.accept(
            state, grid_from_state(state, registry), registry, "p2", coop._ssruu_copy(state).id,
            {"ship": f"{RIVAL}|dreadnought"},
        )
        asked = coop._request(state, registry)
        dealt = coop._accept(asked, registry, "p1")
        return (derive_activity("offer:accept", state, copied),
                derive_activity("offer:accept", asked, dealt))


def test_borrowed_agent_note_names_the_leader_really_used(registry: StaticDataRegistry) -> None:
    copied, _ = _mendosa_entries(registry)
    assert _component_facts(copied) == [
        ("effect", "p2", "yssarilagent"), ("ability_used", "p2", "yssarilagent"),
    ]


def test_requested_deal_on_the_owners_agent_never_says_ssruu(
    registry: StaticDataRegistry,
) -> None:
    """54.15 g: the Yssaril only asked; the Saar exhausted their own Captain Mendosa."""
    _, dealt = _mendosa_entries(registry)
    assert _component_facts(dealt) == [("effect", "p2", None), ("ability_used", "p1", None)]
    assert dealt is not None and "yssarilagent" not in dealt.model_dump_json()


def test_stored_entry_without_via_loads() -> None:
    """A save from before T-0907 has no ``via``: it reads as the component itself."""
    entry = Activity.from_stored(json.dumps({
        "kind": "tactical", "action": "component.use", "subject": "saaragent",
        "facts": [{"type": "ability_used", "player_id": "p1", "value": "leaders:saaragent"}],
    }))
    assert entry.via is None and entry.facts[0].via is None


def test_face_down_note_id_never_reaches_a_rivals_feed() -> None:
    """The hover needs an id, and a face-down note has none: neither the entry nor what a third
    player's strict projection derives carries it."""
    from src.core import transaction
    from src.core.visibility import project_strict
    from tests.test_transaction import _grid as tx_grid
    from tests.test_transaction import _state as tx_state

    before = tx_state()
    after = transaction.resolve_transaction(
        before, tx_grid(), "p2", transaction.TransactionSide(),
        transaction.TransactionSide(promissory_note="blue_ps"),
    )
    entries = [
        derive_activity("transaction:p2:p1", before, after),
        derive_activity(
            "transaction:p2:p1", project_strict(before, "p3"), project_strict(after, "p3")
        ),
    ]
    for entry in entries:
        assert entry is not None and "blue_ps" not in entry.model_dump_json()
    full = entries[0]
    assert full is not None
    assert [(f.value, f.via) for f in full.facts if f.type == "promissory_traded"] == [(None, None)]


def test_the_reveal_of_the_speaker_is_an_entry_of_its_own(registry: StaticDataRegistry) -> None:
    """T-0944: "<speaker> revealed <objective>"; the last "Done scoring" names no objective."""
    from src.core import status_phase
    from tests import test_status_phase as status_t

    scoring = status_t._enter_status(status_t._state(registry))
    for pid in ("p1", "p2"):
        scoring = status_phase.finish_scoring(scoring, registry, pid)
    waiting = status_phase.finish_scoring(scoring, registry, "p3")
    done = derive_activity("status:finish-scoring", scoring, waiting)
    hidden = waiting.objectives.stage1_deck[0]
    assert done is not None and hidden not in done.model_dump_json()

    after = status_phase.reveal(waiting, registry, "p2")
    entry = derive_activity("status:reveal", waiting, after)
    assert entry is not None
    assert (entry.action, entry.actor_id, entry.subject) == ("objective.reveal", "p2", hidden)
    assert [f.value for f in entry.facts if f.type == "objective_revealed"] == [hidden]
