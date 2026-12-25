"""The Deepwrought Scholarate - every faction component (RULES.md 62.26) and rulings F_deepwrought.

Scenarios through the real API: ``test_flows_deepwrought.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.core import (
    agenda_phase,
    board_graph,
    elimination,
    exhaust,
    faction_components,
    invasion,
    movement,
    movement_paths,
    objective_progress,
    oceans,
    offers,
    payment,
    research_offer,
    rules_hooks,
    technology,
    triggers,
)
from src.core.activity import derive_activity
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hooks.factions import deepwrought
from src.core.objectives import planet_owners
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.factions.completeness import missing_components
from tests.rulings import ruling

# 101 = Deepwrought home (95: Ikatena), 102 = Wellon (19), 103 = New Albion / Starpoint (27),
# 104 = Thibah (21, p2 home), 105 = Tar'mann (22), 000 = Mecatol.
HOME, ARENA, EAST, RIVAL, FAR = "101", "102", "103", "104", "105"
IKATENA, WELLON, ALBION, STARPOINT = "ikatena", "wellon", "newalbion", "starpoint"
THIBAH, TARMANN = "thibah", "tarmann"
AGENT_GRANT = "grant:leaders:deepwroughtagent"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    yield
    board_graph.bind_grid_provider(previous)


def _state(other: str = "sol", third: str = "") -> GameState:
    """p1 = Deepwrought (active), p2 = rival on Thibah, optional p3."""
    p1 = PlayerState(player_id="p1", color="red", faction="deepwrought", home_position=HOME,
                     strategy_cards=[4])
    p2 = PlayerState(player_id="p2", color="blue", faction=other, home_position=RIVAL,
                     strategy_cards=[2])
    players = {"p1": p1, "p2": p2}
    if third:
        players["p3"] = PlayerState(player_id="p3", color="green", faction=third,
                                    home_position=FAR, strategy_cards=[6])
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1",
        seating_order=list(players), players=players,
        systems={
            "000": SystemState(position="000", system_id="18"),
            HOME: SystemState(position=HOME, system_id="95", planet_owners={IKATENA: "p1"},
                              planet_units={IKATENA: {"p1": {"infantry": 1}}}),
            ARENA: SystemState(position=ARENA, system_id="19"),
            EAST: SystemState(position=EAST, system_id="27"),
            RIVAL: SystemState(position=RIVAL, system_id="21", planet_owners={THIBAH: "p2"},
                               planet_units={THIBAH: {"p2": {"infantry": 1}}}),
            FAR: SystemState(position=FAR, system_id="22"),
        },
    )
    p1.controlled_planets = [IKATENA]
    p2.controlled_planets = [THIBAH]
    for player in state.players.values():
        player.cc_reinf = 8
    return state


def _own(state: GameState, position: str, planet: str, pid: str,
         units: dict[str, int] | None = None) -> None:
    system = state.systems[position]
    system.planet_owners[planet] = pid
    system.planet_units.setdefault(planet, {})[pid] = dict(units or {"infantry": 1})
    if planet not in state.players[pid].controlled_planets:
        state.players[pid].controlled_planets.append(planet)


def _guest(state: GameState, position: str, planet: str, pid: str = "p1",
           units: dict[str, int] | None = None) -> None:
    system = state.systems[position]
    system.planet_units.setdefault(planet, {})[pid] = dict(units or {"infantry": 1})
    system.coexisting.setdefault(planet, []).append(pid)


def _offers(state: GameState, pid: str, label: str) -> list[Any]:
    return [o for o in triggers.offers_for(state, pid) if label in o.label]


def _accept(state: GameState, pid: str, label: str, params: dict[str, Any] | None = None
            ) -> GameState:
    offer = _offers(state, pid, label)[0]
    return triggers.accept_offer(state, pid, offer.id, params)


def _commit(state: GameState, attacker: str, position: str, planet: str) -> GameState:
    """An invasion at the COMMIT step with ``attacker``'s infantry landing on ``planet``."""
    work = state.clone()
    work.active_player_id = attacker
    work.active_system = position
    work.tactical_step = TacticalStep.INVASION
    system = work.systems[position]
    system.space_units.setdefault(attacker, {})["infantry"] = 1
    work.invasion = InvasionState(position=position, attacker=attacker, phase=InvasionPhase.COMMIT)
    registry = rules_hooks.bound_registry()
    return invasion.commit_ground_forces(work, registry, {planet: {"infantry": 1}})


def _grid(state: GameState, registry: StaticDataRegistry) -> Any:
    return grid_from_state(state, registry)


def test_deepwrought_ma_komplet_komponentow(registry: StaticDataRegistry) -> None:
    assert missing_components(registry, "deepwrought") == []


# ---------------------------------------------------------------------------- Research Team


@ruling("F_deepwrought/research-team/1", "abilities:researchteam#1")
def test_research_team_for_both_sides(registry: StaticDataRegistry) -> None:
    state = _state()
    _own(state, ARENA, WELLON, "p2")
    attacking = _commit(state, "p1", ARENA, WELLON)
    assert _offers(attacking, "p1", "Research Team")
    state = _state()
    _own(state, ARENA, WELLON, "p1")
    defending = _commit(state, "p2", ARENA, WELLON)
    assert _offers(defending, "p1", "Research Team")
    state = _state()
    _own(state, ARENA, WELLON, "p2")
    _guest(state, ARENA, WELLON)  # already coexisting: not offered again
    assert not _offers(_commit(state, "p2", ARENA, WELLON), "p1", "Research Team")


def test_starting_research_follow_up_leaves_one_note_per_research(
    registry: StaticDataRegistry,
) -> None:
    """T-0926: the second starting-research decision notes only its own ability use, never
    the offer label as a second sentence."""
    state = _state()
    triggers.fire(state, GameEvent.SETUP, Moment.DURING, subject="p1", ctx={"player": "p1"})
    first = _offers(state, "p1", "starting research")[0]
    once = triggers.accept_offer(state, "p1", first.id, {"technology": "nm"})
    assert [n.get("component") for n in once.ability_notes] == ["abilities:researchteam"]
    second = _offers(once, "p1", "starting research")[0]
    inputs = offers.offer_view(once, registry, second)["inputs"]
    tech = inputs[0]["options"][0]["value"]
    done = triggers.accept_offer(once, "p1", second.id, {"technology": tech})
    assert [n.get("component") for n in done.ability_notes] == [
        "abilities:researchteam", "abilities:researchteam",
    ]
    entry = derive_activity(f"offer:accept:{second.id}", once, done)
    assert entry is not None
    used = [(f.player_id, f.value, f.detail) for f in entry.facts if f.type == "ability_used"]
    assert len(used) == 1
    assert used[0][:2] == ("p1", "abilities:researchteam")
    assert used[0][2] and used[0][2].startswith("starts with ")


@ruling("F_deepwrought/research-team/2", "F_deepwrought/research-team/3")
def test_research_team_as_defender_skips_the_combat_and_loses_control(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    _own(state, ARENA, WELLON, "p1", {"infantry": 1, "pds": 1})
    work = _accept(_commit(state, "p2", ARENA, WELLON), "p1", "Research Team",
                   {"choice": "coexist"})
    assert invasion.combat_planets(work, registry) == []  # not fought this activation
    assert work.invasion is not None
    work.invasion.phase = InvasionPhase.ESTABLISH
    invasion._establish_control(work, registry)
    system = work.systems[ARENA]
    assert system.planet_owners[WELLON] == "p2"
    assert system.planet_units[WELLON]["p1"] == {"infantry": 1, "pds": 1}  # structures stay
    assert "p1" in system.coexisting[WELLON]


@ruling("F_deepwrought/research-team/3")
def test_invader_may_end_another_coexistence(registry: StaticDataRegistry) -> None:
    state = _state(third="letnev")
    _own(state, ARENA, WELLON, "p1")
    _guest(state, ARENA, WELLON, "p3")
    work = _accept(_commit(state, "p2", ARENA, WELLON), "p1", "Research Team",
                   {"choice": "coexist"})
    assert invasion.combat_planets(work, registry) == []
    work = _accept(work, "p2", "Coexisting player", {"choice": "end"})
    assert invasion.combat_planets(work, registry) == [WELLON]


def test_attacker_coexisting_takes_no_control(registry: StaticDataRegistry) -> None:
    state = _state()
    _own(state, ARENA, WELLON, "p2")
    work = _accept(_commit(state, "p1", ARENA, WELLON), "p1", "Research Team",
                   {"choice": "coexist"})
    assert invasion.combat_planets(work, registry) == []
    assert work.invasion is not None
    work.invasion.phase = InvasionPhase.ESTABLISH
    invasion._establish_control(work, registry)
    system = work.systems[ARENA]
    assert system.planet_owners[WELLON] == "p2" and system.coexisting[WELLON] == ["p1"]
    assert work.invasion.results[0]["outcome"] == "coexisting"


@ruling("F_deepwrought/research-team/1")
def test_research_team_decline_is_asked_once_per_planet_per_invasion(
    registry: StaticDataRegistry,
) -> None:
    """User decision 2026-12-16 (RULES.md 40.1 I7b): a declined coexist choice is remembered for
    the planet for the rest of the invasion - later commits fight, the next invasion asks again."""
    state = _state()
    _own(state, ARENA, WELLON, "p2")
    declined = _accept(
        _commit(state, "p1", ARENA, WELLON), "p1", "Research Team", {"choice": "fight"}
    )
    assert declined.invasion is not None
    assert (WELLON, "p1") in declined.invasion.coexist_declined
    assert WELLON not in declined.invasion.coexist_planets
    # Second commit to the same planet in the same invasion: no prompt, combat happens there.
    work = declined.clone()
    work.systems[ARENA].space_units.setdefault("p1", {})["infantry"] = 1
    second = invasion.commit_ground_forces(
        work, registry, {WELLON: {"infantry": 1}}
    )
    assert not _offers(second, "p1", "Research Team")
    advanced = invasion.advance(second, _grid(second, registry), registry)
    assert advanced.invasion is not None
    assert advanced.invasion.phase is InvasionPhase.GROUND_COMBAT
    assert invasion.combat_planets(advanced, registry) == [WELLON]
    # A new invasion of the same system asks again.
    fresh = declined.clone()
    fresh.invasion = InvasionState(position=ARENA, attacker="p1", phase=InvasionPhase.COMMIT)
    fresh.systems[ARENA].space_units.setdefault("p1", {})["infantry"] = 1
    next_invasion = invasion.commit_ground_forces(
        fresh, registry, {WELLON: {"infantry": 1}}
    )
    assert _offers(next_invasion, "p1", "Research Team")
    # The defender declining is remembered too.
    defended = _state()
    _own(defended, ARENA, WELLON, "p1")
    defense_declined = _accept(
        _commit(defended, "p2", ARENA, WELLON), "p1", "Research Team", {"choice": "fight"}
    )
    work = defense_declined.clone()
    work.systems[ARENA].space_units.setdefault("p2", {})["infantry"] = 1
    second_defense = invasion.commit_ground_forces(
        work, registry, {WELLON: {"infantry": 1}}
    )
    assert not _offers(second_defense, "p1", "Research Team")
    assert invasion.combat_planets(second_defense, registry) == [WELLON]


def test_already_coexisting_attacker_may_fight_or_stay(registry: StaticDataRegistry) -> None:
    state = _state()
    _own(state, ARENA, WELLON, "p2")
    _guest(state, ARENA, WELLON)
    committed = _commit(state, "p1", ARENA, WELLON)
    stay = _accept(committed, "p1", "Coexisting forces", {"choice": "coexist"})
    assert invasion.combat_planets(stay, registry) == []
    fight = _accept(committed, "p1", "Coexisting forces", {"choice": "fight"})
    assert invasion.combat_planets(fight, registry) == [WELLON]


# ------------------------------------------------------------------------------- Oceanbound


@ruling("abilities:oceanbound#1", "abilities:oceanbound#2", "F_deepwrought/oceanbound/2",
        "leaders:deepwroughtcommander#unlock")
def test_ocean_cards_follow_coexisting_planets(registry: StaticDataRegistry) -> None:
    state = _state()
    assert not deepwrought._aello_unlocked(state, registry, "p1")
    planets = [(ARENA, WELLON), (EAST, ALBION), (EAST, STARPOINT), (FAR, TARMANN),
               (RIVAL, THIBAH)]
    for position, planet in planets:
        _own(state, position, planet, "p2")
        _guest(state, position, planet)
    _own(state, HOME, IKATENA, "p2")
    _guest(state, HOME, IKATENA)  # a 6th coexisting planet: only 5 cards exist
    oceans.sync(state)
    assert sorted(state.players["p1"].ocean_cards) == list(oceans.OCEAN_CARDS)
    assert deepwrought._aello_unlocked(state, registry, "p1")
    state.players["p1"].exhausted_planets = ["ocean2"]
    oceans.sync(state)  # all in play: nothing is gained or readied
    assert state.players["p1"].exhausted_planets == ["ocean2"]
    for position, planet in planets[:5]:
        del state.systems[position].planet_units[planet]["p1"]
    oceans.sync(state)
    assert len(state.players["p1"].ocean_cards) == 1
    assert "ocean2" not in state.players["p1"].ocean_cards  # exhausted ones go first
    assert state.players["p1"].exhausted_planets == []


@ruling("F_deepwrought/oceanbound/1", "F_deepwrought/oceanbound/1.1",
        "F_deepwrought/oceanbound/3", "F_deepwrought/oceanbound/4")
def test_oceans_are_spent_and_vote_but_are_not_planets(registry: StaticDataRegistry) -> None:
    state = _state()
    _own(state, ARENA, WELLON, "p2")
    _guest(state, ARENA, WELLON)
    oceans.sync(state)
    ready = payment.ready_planet_values(state, registry, "p1", "resources")
    assert ready["ocean1"] == 1
    assert payment.ready_planet_values(state, registry, "p1", "influence")["ocean1"] == 1
    votes = agenda_phase.voting_planets(state, registry, "p1")
    assert any(r["planet"] == "ocean1" for r in votes)
    # Not a planet: invisible to everything that reads planets (objectives, attachments).
    assert "ocean1" not in planet_owners(state)
    assert "ocean1" not in state.players["p1"].controlled_planets
    view = objective_progress.View(state, registry, _grid(state, registry), "p1")
    assert WELLON in view.owned and "ocean1" not in view.owned  # coexisting counts
    assert "ocean1" in payment.ready_planet_values(
        state, registry, "p1", "resources"
    )  # ... but it pays "spend" objectives
    state.players["p1"].exhausted_planets = ["ocean1"]
    exhaust.ready_all_planets(state, "p1")  # end of the agenda phase
    assert state.players["p1"].exhausted_planets == []


# ------------------------------------------------------------- technologies and promissory


@ruling("technologies:hydrothermal#1")
def test_hydrothermal_mining(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].technologies = ["hydrothermal"]
    state.players["p1"].ocean_cards = ["ocean1", "ocean2"]
    triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
    assert state.players["p1"].trade_goods == 2


@ruling("technologies:radical#1", "F_deepwrought/radical-advancement/1",
        "F_deepwrought/radical-advancement/2", "F_deepwrought/radical-advancement/3")
def test_radical_advancement(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].technologies = ["radical", "amd"]
    pairs = deepwrought.radical_pairs(state, registry, "p1")
    for old, options in pairs.items():
        old_tech = registry.technologies[old]
        for new in options:
            tech = registry.technologies[new]
            assert set(tech.types) & set(old_tech.types)
            assert len(tech.requirements or "") == len(old_tech.requirements or "") + 1
    # Radical Advancement itself (biotic, 1 prerequisite) may become a biotic with 2.
    assert any(len(registry.technologies[t].requirements or "") == 2 for t in pairs["radical"])
    new = pairs["amd"][0]
    before = len(state.pending_offers)
    technology.replace_technology(state, "p1", "amd", new)  # not a gain: no triggers
    assert "amd" not in state.players["p1"].technologies
    assert new in state.players["p1"].technologies
    assert len(state.pending_offers) == before
    assert not state.last_research
    # Antimass replaced: no more entries into asteroid fields.
    assert not rules_hooks.permits(rules_hooks.POINT_MOVEMENT_ENTER_ASTEROIDS, state, "p1")


@ruling("promissory_notes:shareknowledge#1", "promissory_notes:shareknowledge#2",
        "promissory_notes:shareknowledge#3", "F_deepwrought/share-knowledge/1",
        "F_deepwrought/share-knowledge/2")
def test_share_knowledge_lifecycle_and_elimination(registry: StaticDataRegistry) -> None:
    state = _state(third="letnev")
    state.players["p1"].technologies = ["amd", "radical"]
    state.players["p2"].private.promissory_notes = ["shareknowledge"]
    assert deepwrought.shareable(state, registry, "p2") == ["amd"]  # no faction techs
    played = state.clone()
    deepwrought.share_knowledge(
        played, registry, "p2",
        {"technology": "amd", "__note": "shareknowledge", "__owner": "p1"},
    )
    played.players["p2"].private.promissory_notes = []
    played.players["p2"].promissory_notes_in_play = ["shareknowledge"]
    assert "amd" in played.players["p2"].technologies
    assert rules_hooks.permits(rules_hooks.POINT_MOVEMENT_ENTER_ASTEROIDS, played, "p2")
    elimination.eliminate(played, registry, "p1")
    assert played.players["p2"].promissory_notes_in_play == ["shareknowledge"]
    assert "amd" in played.players["p2"].technologies
    triggers.fire(played, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
    assert played.players["p2"].promissory_notes_in_play == []
    assert "amd" not in played.players["p2"].technologies
    assert not rules_hooks.permits(rules_hooks.POINT_MOVEMENT_ENTER_ASTEROIDS, played, "p2")


# ------------------------------------------------------------------------------ the leaders


def _researching(state: GameState, player_id: str) -> None:
    research_offer.begin(state, player_id, "deepwrought_test", 0)


research_offer.register_decision("deepwrought_test", "Test research", "leaders:deepwroughtagent")


def _use_agent(state: GameState, registry: StaticDataRegistry) -> GameState:
    work = state.clone()
    deepwrought.doctor_carrina(work, registry, "p1", {})
    return work


@ruling("leaders:deepwroughtagent#1", "leaders:deepwroughtagent#2",
        "F_deepwrought/doctor-carrina/1", "F_deepwrought/doctor-carrina/3")
def test_doctor_carrina(registry: StaticDataRegistry) -> None:
    state = _state()
    _own(state, ARENA, WELLON, "p2")
    _own(state, EAST, ALBION, "p2", {"infantry": 0})  # a planet without their units
    _researching(state, "p2")
    work = _use_agent(state, registry)
    # A fulfilled prerequisite may be ignored; a technology without prerequisites has none.
    work.players["p2"].technologies = ["nm"]
    assert technology.plan_research(work, registry, "p2", "dxa", [AGENT_GRANT]).grants
    with pytest.raises(ValueError):
        technology.plan_research(work, registry, "p2", "amd", [AGENT_GRANT])
    assert [p for _pos, p in deepwrought.carrina_planets(work, registry, "p1", "p2")] == [WELLON]
    # Off-board planet cards are no "non-home planet": only planets on the board (user decision
    # 2026-11-30); the home planet Thibah (with units) is excluded above too.
    offboard = work.clone()
    offboard.offboard_planets = {"custodiavigilia": "p2"}
    offboard.players["p2"].controlled_planets.append("custodiavigilia")
    assert [p for _pos, p in deepwrought.carrina_planets(offboard, registry, "p1", "p2")] == [
        WELLON
    ]
    # Not used: no infantry.
    unused = work.clone()
    technology.apply_research(unused, "p2", technology.plan_research(
        unused, registry, "p2", "amd", []))
    assert not _offers(unused, "p1", "Doctor Carrina")
    assert not technology.granted_ignores(unused, "p2")
    work.pending_offers, work.pending_window = [], None  # the research window is answered
    technology.apply_research(work, "p2", technology.plan_research(
        work, registry, "p2", "dxa", [AGENT_GRANT]))
    done = _accept(work, "p1", "Doctor Carrina", {"planet": WELLON})
    assert done.systems[ARENA].planet_units[WELLON]["p1"] == {"infantry": 1}
    assert done.systems[ARENA].coexisting[WELLON] == ["p1"]


@ruling("F_deepwrought/doctor-carrina/2")
def test_doctor_carrina_not_for_the_nekro(registry: StaticDataRegistry) -> None:
    state = _state("nekro")
    _researching(state, "p2")
    with pytest.raises(ValueError):
        deepwrought.doctor_carrina(state, registry, "p1", {})


def _unlock_aello(state: GameState) -> None:
    state.players["p1"].leader_states["deepwroughtcommander"] = "unlocked"


@ruling("leaders:deepwroughtcommander#1", "leaders:deepwroughtcommander#2",
        "F_deepwrought/aello/1", "F_deepwrought/aello/2", "F_deepwrought/aello/3.2",
        "F_deepwrought/aello/3.4")
def test_aello_discount(registry: StaticDataRegistry) -> None:
    state = _state()
    _unlock_aello(state)
    assert technology.cost_discounts(state, "p2") == ["p1"]
    assert technology.cost_discounts(state, "p1") == []  # not on your own research
    state.players["p2"].trade_goods = 4
    state.players["p1"].commodities = 1
    plain = state.clone()
    technology.pay_research(plain, registry, "p2", 4, [], 4)
    assert not _offers(plain, "p1", "Aello") and plain.players["p2"].trade_goods == 0
    work = state.clone()
    assert technology.pay_research(work, registry, "p2", 4, [], 3, discounts=["p1"]) == 3
    assert work.players["p2"].trade_goods == 1
    work = _accept(work, "p1", "Aello", {"pick": "convert"})
    assert work.players["p1"].commodities == 0 and work.players["p1"].trade_goods == 1
    # Influence and other currencies are never reduced: only research resource payments read it.
    with pytest.raises(ValueError):
        technology.pay_research(state.clone(), registry, "p2", 4, [], 3, discounts=["p2"])


@ruling("F_deepwrought/aello/3", "F_deepwrought/aello/3.1", "F_deepwrought/aello/3.3",
        "F_deepwrought/aello/3.5")
def test_aello_through_alliance(registry: StaticDataRegistry) -> None:
    state = _state(third="letnev")
    _unlock_aello(state)
    state.players["p3"].promissory_notes_in_play = ["red_an"]  # p1's Alliance
    assert technology.cost_discounts(state, "p2") == ["p1", "p3"]
    assert technology.cost_discounts(state, "p1") == ["p3"]  # each may use the other's
    assert technology.cost_discounts(state, "p3") == ["p1"]
    state.players["p2"].trade_goods = 2
    technology.pay_research(state, registry, "p2", 4, [], 2, discounts=["p1", "p3"])
    assert state.players["p2"].trade_goods == 0
    assert _offers(state, "p1", "Aello") and _offers(state, "p3", "Aello")


@ruling("leaders:deepwroughthero#1", "leaders:deepwroughthero#2", "leaders:deepwroughthero#3",
        "leaders:deepwroughthero#unlock", "F_deepwrought/ta-zern-wave-function-collapse/1",
        "F_deepwrought/ta-zern-wave-function-collapse/2")
def test_wave_function_collapse(registry: StaticDataRegistry) -> None:
    state = _state(third="letnev")
    state.players["p1"].technologies = ["nm", "radical"]
    state.players["p2"].technologies = ["nm"]  # e.g. borrowed through Share Knowledge
    state.players["p3"].technologies = ["amd"]
    deepwrought.wave_function_collapse(state, registry, "p1", {"technology": "nm"})
    for pid in ("p1", "p2", "p3"):
        assert "nm" not in state.players[pid].technologies
        assert "nm" in state.players[pid].purged_technologies
        assert "nm" not in technology.tech_pool(state, registry, pid)
    # The Deepwrought owned it too, so they research again (in initiative order: p1 first).
    assert _offers(state, "p1", "Wave Function Collapse")
    assert not _offers(state, "p3", "Wave Function Collapse")
    state = _accept(state, "p1", "Wave Function Collapse", {"research": {"tech": "amd"}})
    assert "amd" in state.players["p1"].technologies
    assert _offers(state, "p2", "Wave Function Collapse")
    areas = next(e for e in state.active_effects
                 if e.key == "leaders:deepwroughthero").data["areas"]
    assert areas == {HOME: "deepwroughtwave", RIVAL: "deepwroughtwave"}


@ruling("F_deepwrought/ta-zern-wave-function-collapse/3")
@pytest.mark.parametrize(
    "research_payload",
    [{"tech": "amd"}, {}],
    ids=["named-tech", "no-tech"],
)
def test_wave_function_collapse_nekro_gains_tokens(
    registry: StaticDataRegistry, research_payload: dict[str, Any]
) -> None:
    state = _state("nekro")
    state.players["p1"].technologies = ["radical"]
    state.players["p2"].technologies = ["nm"]
    deepwrought.wave_function_collapse(state, registry, "p1", {"technology": "nm"})
    state = _accept(state, "p2", "Wave Function Collapse", {"research": research_payload})
    assert "amd" not in state.players["p2"].technologies
    assert _offers(state, "p2", "Propagation")


def test_wave_function_collapse_valefar_loses_copy(registry: StaticDataRegistry) -> None:
    """The Valefar Assimilator token is not purged, but when the card it copies is purged it
    loses the copy until the Nekro places it again (user decision 2026-11-30); a copy is not an
    owned technology, so nothing is researched or gained for it."""
    state = _state("nekro")
    state.players["p1"].technologies = ["radical"]
    state.players["p2"].technologies = ["vax", "vay", "radical"]
    state.players["p2"].assimilated = {"vax": "radical"}
    deepwrought.wave_function_collapse(state, registry, "p1", {"technology": "radical"})
    nekro_player = state.players["p2"]
    assert nekro_player.technologies == ["vax", "vay"]
    assert nekro_player.assimilated == {}
    assert "vax" not in nekro_player.purged_technologies
    assert not _offers(state, "p2", "Wave Function Collapse")
    assert any(n["player"] == "p2" and n["component"] == "technologies:vax"
               and (n["detail"] or "").startswith("loses its copy") for n in state.ability_notes)


# ------------------------------------------------------------------------------------ units


def _activated(state: GameState, position: str) -> GameState:
    work = state.clone()
    work.active_system = position
    return work


@ruling("units:deepwrought_flagship#1", "units:deepwrought_flagship#2",
        "F_deepwrought/d-w-s-luminous/1")
def test_luminous_moves_through_own_systems(registry: StaticDataRegistry) -> None:
    state = _state()
    grid = _grid(state, registry)
    source, middle = next(
        (a, b) for a in sorted(state.systems) for b in sorted(grid.neighbors(a))
        if b in state.systems and a != b
        and any(c in state.systems and c != a and c not in grid.neighbors(a)
                for c in grid.neighbors(b))
    )
    target = next(c for c in sorted(grid.neighbors(middle))
                  if c in state.systems and c != source and c not in grid.neighbors(source))
    state.systems[source].space_units = {"p1": {"flagship": 1}}
    state.systems[middle].space_units = {"p2": {"cruiser": 1}}
    blocked = _activated(state, target)
    ok, _ = movement.can_move(blocked, grid, registry, source, "flagship", "p1",
                              route=[source, middle, target])
    assert not ok  # no own units there: move 1, and the rival ships block
    state.systems[middle].planet_units = {"x": {"p1": {"infantry": 1}}}
    open_ = _activated(state, target)
    ok, reason = movement.can_move(open_, grid, registry, source, "flagship", "p1",
                                   route=[source, middle, target])
    assert ok, reason
    ok, reason = movement.can_move(open_, grid, registry, source, "flagship", "p1")
    assert ok, reason
    ok, _ = movement.can_move(open_, grid, registry, source, "cruiser", "p1",
                              route=[source, middle, target])
    assert not ok  # only the flagship


@ruling("F_deepwrought/d-w-s-luminous/2")
def test_aerie_hololattice_blocks_the_luminous(registry: StaticDataRegistry) -> None:
    state = _state("argent")
    state.players["p2"].technologies = ["ah"]
    _own(state, ARENA, WELLON, "p2", {"pds": 1})
    state.systems[ARENA].planet_units[WELLON]["p1"] = {"infantry": 1}
    assert movement_paths.passage_blocked(state, ARENA, "p1")


@ruling("units:deepwrought_mech#1")
def test_eanautic(registry: StaticDataRegistry) -> None:
    state = _state()
    _own(state, ARENA, WELLON, "p2")
    _guest(state, ARENA, WELLON, units={"mech": 1, "infantry": 2})
    state.active_player_id = "p2"
    triggers.fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
                  ctx={"player": "p2", "position": ARENA})
    done = _accept(state, "p1", "Eanautic", {
        "planet": WELLON, f"mech_{WELLON}": 1, f"infantry_{WELLON}": 1, "destination": IKATENA,
    })
    assert done.systems[ARENA].planet_units[WELLON]["p1"] == {"infantry": 1}
    assert done.systems[HOME].planet_units[IKATENA]["p1"] == {"infantry": 2, "mech": 1}


# ------------------------------------------------------------------------------ breakthrough


def _select(state: GameState, registry: StaticDataRegistry) -> GameState:
    work = state.clone()
    deepwrought.visionaria_select(work, registry, "p1", {})
    return work


@ruling("breakthroughs:deepwroughtbt#1", "breakthroughs:deepwroughtbt#2",
        "breakthroughs:deepwroughtbt#3", "F_deepwrought/visionaria-select/1",
        "F_deepwrought/visionaria-select/2", "F_deepwrought/visionaria-select/3",
        "F_deepwrought/visionaria-select/4")
def test_visionaria_select(registry: StaticDataRegistry) -> None:
    state = _state(third="letnev")
    state.players["p1"].technologies = ["amd"]
    for pid, note in (("p2", "blue_cf"), ("p3", "green_cf")):
        state.players[pid].trade_goods = 3
        state.players[pid].private.promissory_notes = [note]
    work = _select(state, registry)  # one participant at a time, in turn order: p3, then p2
    assert not _offers(work, "p2", "Visionaria")
    work = _accept(work, "p3", "take part", {"note": "green_cf"})
    assert work.players["p3"].trade_goods == 0
    assert "green_cf" in work.players["p1"].private.promissory_notes
    work = _accept(work, "p3", "Visionaria Select: research", {"research": {"tech": "nm"}})
    assert "nm" in work.players["p3"].technologies and "nm" in work.players["p1"].technologies
    work = _accept(work, "p2", "take part", {"note": "blue_cf"})
    owned = list(work.players["p1"].technologies)
    work = _accept(work, "p2", "Visionaria Select: research", {"research": {"tech": "amd"}})
    assert "amd" in work.players["p2"].technologies
    assert work.players["p1"].technologies == owned  # already owned (select 4)
    declined = _accept(_select(state, registry), "p3", "take part", {"note": "decline"})
    assert declined.players["p3"].trade_goods == 3 and _offers(declined, "p2", "take part")


@ruling("F_deepwrought/visionaria-select/5")
def test_visionaria_select_nekro(registry: StaticDataRegistry) -> None:
    state = _state("nekro")
    state.players["p2"].trade_goods = 3
    state.players["p2"].private.promissory_notes = ["blue_cf"]
    work = _accept(_select(state, registry), "p2", "take part", {"note": "blue_cf"})
    work = _accept(work, "p2", "Visionaria Select: research", {"research": {"tech": "nm"}})
    assert "nm" not in work.players["p1"].technologies
    assert "nm" not in work.players["p2"].technologies


def test_select_blocked_without_participants(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].breakthrough_unlocked = True
    assert faction_components.block_reason(
        state, registry, "p1", "breakthrough", "deepwroughtbt"
    )


@ruling("R_exhausted/notes/1.1", "R_readied/notes/2.1")
def test_exhausted_ocean_cards_ready_at_the_end_of_the_agenda_phase(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    state.players["p1"].ocean_cards = ["ocean1"]
    exhaust.exhaust_planets(state, "p1", ["ocean1"])
    assert "ocean1" not in payment.ready_planet_values(state, registry, "p1", "resources")
    exhaust.ready_all_planets(state, "p1")  # the "ready planets" step of the agenda phase
    assert "ocean1" in payment.ready_planet_values(state, registry, "p1", "resources")


@ruling("F_nekro/valefar-assimilator/10.6")
def test_nekro_copy_of_radical_advancement(registry: StaticDataRegistry) -> None:
    state = _state("nekro")
    state.players["p2"].technologies = ["vax", "radical", "amd"]
    state.players["p2"].assimilated = {"vax": "radical"}
    pairs = deepwrought.radical_pairs(state, registry, "p2")
    assert "radical" not in pairs  # the copy is not a card of theirs
    new = pairs["amd"][0]
    triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
    done = _accept(state, "p2", "Radical Advancement", {"old": "amd", "new_amd": new})
    assert new in done.players["p2"].technologies and "amd" not in done.players["p2"].technologies
    assert not _offers(done, "p2", "Propagation")  # no research: no command tokens


@ruling("F_deepwrought/aello/3.6")
def test_aello_with_the_mahact_imperia(registry: StaticDataRegistry) -> None:
    state = _state("sol", third="mahact")
    _unlock_aello(state)
    state.players["p3"].foreign_fleet_tokens = ["p1"]  # Imperia: borrows Aello
    state.players["p2"].promissory_notes_in_play = ["red_an"]  # Alliance of the Deepwrought
    # The Deepwrought, the Alliance holder and the Mahact: each may use the two others.
    assert technology.cost_discounts(state, "p1") == ["p2", "p3"]
    assert technology.cost_discounts(state, "p2") == ["p1", "p3"]
    state.players["p3"].foreign_fleet_tokens = ["p1"]
    state.players["p3"].promissory_notes_in_play = []
    assert technology.cost_discounts(state, "p3") == ["p1", "p2"]
