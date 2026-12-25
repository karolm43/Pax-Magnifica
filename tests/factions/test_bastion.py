"""The Last Bastion - every faction component (RULES.md 62.27) and rulings F_bastion.

Scenarios through the real API: ``test_flows_bastion.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.core import (
    battle,
    battle_units,
    board_graph,
    card_hold,
    control,
    exploration,
    galvanize,
    leaders,
    offers,
    planet_stats,
    production,
    rules_hooks,
    space_cannon,
    triggers,
    unit_ops,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    WindowType,
)
from src.core.hooks.factions import bastion, nekro
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.core.unit_ops import UnitCause
from tests.factions.completeness import missing_components
from tests.pax_kit import bound_registry
from tests.rulings import ruling

# 101 = Bastion home (92: Ordinian 0/0, Revelation 1/2), 102 = Wellon (19, 1/2),
# 103 = New Albion 1/1 / Starpoint 3/1 (27), 104 = Thibah (21, p2 home), 105 = Tar'mann (22).
HOME, ARENA, EAST, RIVAL, FAR = "101", "102", "103", "104", "105"
ORDINIAN, REVELATION, WELLON, ALBION, STARPOINT = (
    "ordinian", "revelation", "wellon", "newalbion", "starpoint"
)
THIBAH, TARMANN = "thibah", "tarmann"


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
    """p1 = Last Bastion (active), p2 = rival on Thibah, optional p3 on Tar'mann."""
    p1 = PlayerState(player_id="p1", color="red", faction="bastion", home_position=HOME,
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
            HOME: SystemState(position=HOME, system_id="92",
                              planet_owners={ORDINIAN: "p1", REVELATION: "p1"},
                              planet_units={ORDINIAN: {"p1": {"infantry": 1}}}),
            ARENA: SystemState(position=ARENA, system_id="19"),
            EAST: SystemState(position=EAST, system_id="27"),
            RIVAL: SystemState(position=RIVAL, system_id="21", planet_owners={THIBAH: "p2"},
                               planet_units={THIBAH: {"p2": {"infantry": 1}}}),
            FAR: SystemState(position=FAR, system_id="22"),
        },
    )
    p1.controlled_planets = [ORDINIAN, REVELATION]
    p2.controlled_planets = [THIBAH]
    for player in state.players.values():
        player.cc_reinf = 8
    state.rng_seed = 7
    return state


def _own(state: GameState, position: str, planet: str, pid: str,
         units: dict[str, int] | None = None) -> None:
    system = state.systems[position]
    system.planet_owners[planet] = pid
    system.planet_units.setdefault(planet, {})[pid] = dict(units or {"infantry": 1})
    if planet not in state.players[pid].controlled_planets:
        state.players[pid].controlled_planets.append(planet)


def _galv(state: GameState, position: str, zone: str, pid: str, base_type: str, n: int) -> None:
    galvanize.galvanize(state, position, zone, pid, base_type, n)


def _offers(state: GameState, pid: str, label: str) -> list[Any]:
    return [o for o in triggers.offers_for(state, pid) if label in o.label]


def _inputs(state: GameState, offer: Any) -> list[dict[str, Any]]:
    """The form of an offer as the engine computes it now (``hook.inputs``)."""
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    return list(hook.inputs(state, rules_hooks.bound_registry(), offer.player_id, offer.ctx))


def _accept(state: GameState, pid: str, label: str, params: dict[str, Any] | None = None
            ) -> GameState:
    offer = _offers(state, pid, label)[0]
    return triggers.accept_offer(state, pid, offer.id, params)


def _ground_combat(state: GameState, *, mine: int = 2, theirs: int = 2) -> GameState:
    """Ground combat on Wellon (102): p1 attacks with infantry, p2 defends."""
    system = state.systems[ARENA]
    system.planet_owners[WELLON] = "p2"
    state.players["p2"].controlled_planets.append(WELLON)
    system.space_units = {"p1": {"carrier": 1}}
    system.planet_units = {WELLON: {"p1": {"infantry": mine}, "p2": {"infantry": theirs}}}
    state.active_system = ARENA
    state.invasion = InvasionState(position=ARENA, attacker="p1",
                                   phase=InvasionPhase.GROUND_COMBAT)
    state.active_combat = ActiveCombat(kind="ground", position=ARENA, planet=WELLON,
                                       attacker="p1", defender="p2", step=CombatStep.ROLL)
    return state


def test_bastion_ma_komplet_komponentow(registry: StaticDataRegistry) -> None:
    assert missing_components(registry, "bastion") == []


# ============================================================================== Galvanize


@ruling("abilities:galvanize#1", "F_bastion/galvanize/1")
def test_galvanize_places_one_token_from_the_bastion_supply(registry: StaticDataRegistry) -> None:
    state = _state()
    system = state.systems[ARENA]
    system.space_units = {"p1": {"cruiser": 2}}
    assert galvanize.supply_left(state) == galvanize.SUPPLY
    assert galvanize.galvanize(state, ARENA, "space", "p1", "cruiser") == 1
    assert galvanize.count(system, "space", "p1", "cruiser") == 1
    galvanize.galvanize(state, ARENA, "space", "p1", "cruiser")
    with pytest.raises(ValueError, match="already galvanized"):  # "if it does not have one"
        galvanize.galvanize(state, ARENA, "space", "p1", "cruiser")
    # Reinforcements empty: no token comes from the board (galvanize/1).
    state.systems[FAR].space_units = {"p2": {"destroyer": 9}}
    galvanize.galvanize(state, FAR, "space", "p2", "destroyer", galvanize.SUPPLY - 2)
    assert galvanize.supply_left(state) == 0
    system.space_units["p1"]["cruiser"] = 3
    with pytest.raises(ValueError, match="no galvanize tokens left"):
        galvanize.galvanize(state, ARENA, "space", "p1", "cruiser")
    # Without the Last Bastion nobody owns the tokens.
    state.players["p1"].faction = "sol"
    state.systems[FAR].space_units = {}
    assert galvanize.supply_left(state) == 0


@ruling("abilities:galvanize#2", "F_bastion/galvanize/2")
def test_galvanized_units_roll_one_more_die_for_combat_and_abilities(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    system = state.systems[ARENA]
    system.space_units = {"p1": {"destroyer": 2, "dreadnought": 1}}
    system.planet_units = {WELLON: {"p1": {"pds": 1}}}
    system.planet_owners[WELLON] = "p1"
    _galv(state, ARENA, "space", "p1", "destroyer", 1)
    _galv(state, ARENA, WELLON, "p1", "pds", 1)
    grid = grid_from_state(state, registry)
    units = {u.base_type: u for u in battle_units.combat_units(
        state, grid, registry, kind="space", position=ARENA, planet=None, player_id="p1",
    )}
    assert units["destroyer"].total_dice == 2 + 1  # mandatory extra die (galvanize/2)
    assert units["dreadnought"].total_dice == 1
    shooters = space_cannon._system_shooters(state, registry, "p1", ARENA)
    assert next(s for s in shooters if s.base_type == "pds").total_dice == 1 + 1
    # BOMBARDMENT: the galvanized dreadnought rolls 2 dice.
    _galv(state, ARENA, "space", "p1", "dreadnought", 1)
    state.active_system = ARENA
    _own(state, ARENA, WELLON, "p2", {"infantry": 1})
    state.invasion = InvasionState(position=ARENA, attacker="p1", phase=InvasionPhase.BOMBARDMENT)
    from src.core import invasion_bombard

    groups = {g.base_type: g for g in invasion_bombard.bombard_groups(state, registry)}
    assert groups["dreadnought"].total_dice == 2


def test_galvanized_unit_rolls_one_more_afb_die(registry: StaticDataRegistry) -> None:
    state = _state()
    system = state.systems[ARENA]
    system.space_units = {"p1": {"destroyer": 1}, "p2": {"fighter": 3}}
    _galv(state, ARENA, "space", "p1", "destroyer", 1)
    state.active_system = ARENA
    state.active_combat = ActiveCombat(kind="space", position=ARENA, attacker="p1",
                                       defender="p2", step=CombatStep.AFB)
    grid = grid_from_state(state, registry)
    after = battle.resolve_afb(state, grid, registry)
    combat = after.active_combat
    assert combat is not None
    entry = next(e for e in combat.log if e.get("phase") == "AFB")["rolls"]["p1"][0]
    assert len(entry["dice"]) == 2 + 1  # Destroyer I: AFB 9 (x2) + galvanized


@ruling("F_bastion/galvanize/4")
def test_tokens_outlive_the_bastion(registry: StaticDataRegistry) -> None:
    state = _state()
    system = state.systems[ARENA]
    system.space_units = {"p2": {"cruiser": 1}}
    galvanize.galvanize(state, ARENA, "space", "p2", "cruiser")
    state.players["p1"].faction = None  # eliminated: the faction sheet is gone
    grid = grid_from_state(state, registry)
    unit = battle_units.combat_units(
        state, grid, registry, kind="space", position=ARENA, planet=None, player_id="p2",
    )[0]
    assert unit.total_dice == 2  # still rolls the additional die
    assert galvanize.on_board(state) == 1


def test_tokens_move_with_units_and_return_when_destroyed(registry: StaticDataRegistry) -> None:
    state = _state()
    src, dest = state.systems[ARENA], state.systems[FAR]
    src.space_units = {"p1": {"cruiser": 3}}
    _galv(state, ARENA, "space", "p1", "cruiser", 1)
    unit_ops.transfer_units(state, src, "space", dest, "space", "p1", "cruiser", 1)
    assert galvanize.count(dest, "space", "p1", "cruiser") == 1  # the galvanized one moves first
    assert galvanize.count(src, "space", "p1", "cruiser") == 0
    _galv(state, ARENA, "space", "p1", "cruiser", 1)
    unit_ops.remove_units(state, src, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
    assert galvanize.count(src, "space", "p1", "cruiser") == 1  # plain units are lost first
    unit_ops.remove_units(state, src, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
    assert galvanize.count(src, "space", "p1", "cruiser") == 0
    assert galvanize.supply_left(state) == galvanize.SUPPLY - 1  # the token went back
    src.space_units["p1"] = {"cruiser": 1}
    assert galvanize.count(src, "space", "p1", "cruiser") == 0  # no phantom token


# =============================================================================== Liberate


def _gain(state: GameState, position: str, planet: str, *, exhausted: bool = True,
          previous: str | None = "p2") -> GameState:
    work = state.clone()
    if previous is not None:
        _own(work, position, planet, previous, {})
    control.set_planet_control(work, position, planet, "p1", exhausted=exhausted)
    return work


@ruling("abilities:liberate#1")
def test_liberate_readies_the_planet_with_enough_infantry(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[ARENA].planet_units[WELLON] = {"p1": {"infantry": 1}}
    work = _gain(state, ARENA, WELLON)
    assert WELLON not in work.players["p1"].exhausted_planets  # exhausted, then readied
    assert work.systems[ARENA].planet_units[WELLON]["p1"] == {"infantry": 1}
    note = [n for n in work.ability_notes if n["component"] == "abilities:liberate"][-1]
    assert note["units"] == {}  # readied only, nothing placed (RULES.md 64.5)


@ruling("abilities:liberate#2", "F_bastion/liberate/2")
def test_liberate_places_infantry_otherwise(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[EAST].planet_units[STARPOINT] = {"p1": {"infantry": 1, "mech": 2}}
    work = _gain(state, EAST, STARPOINT)  # 3 resources > 1 infantry (mechs do not count)
    assert STARPOINT in work.players["p1"].exhausted_planets
    assert work.systems[EAST].planet_units[STARPOINT]["p1"] == {"infantry": 2, "mech": 2}
    note = [n for n in work.ability_notes if n["component"] == "abilities:liberate"][-1]
    assert note["units"] == {"infantry": 1}  # RULES.md 64.5


@ruling("F_bastion/liberate/1", "F_bastion/liberate/1.1")
def test_liberate_before_or_after_exploring(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[EAST].planet_units[STARPOINT] = {"p1": {"infantry": 1}}
    if not exploration.explorable(registry, STARPOINT, state):
        pytest.skip("Starpoint has no trait in this data set")
    work = _gain(state, EAST, STARPOINT, previous=None)
    offer = _offers(work, "p1", "Liberate")
    assert offer
    options = {o["value"] for o in _inputs(work, offer[0])[0]["options"]}
    assert options == {"now", "after_explore"}
    later = _accept(work, "p1", "Liberate", {"order": "after_explore"})
    assert later.systems[EAST].planet_units[STARPOINT]["p1"] == {"infantry": 1}  # waits
    assert later.ability_notes == []  # T-0926: only the order was chosen, Liberate comes later
    # The exploration added infantry: Liberate uses the new value (liberate/1.1).
    later.systems[EAST].planet_units[STARPOINT]["p1"]["infantry"] = 3
    triggers.fire(later, GameEvent.PLANET_EXPLORED, Moment.AFTER, subject="p1",
                  ctx={"player": "p1", "planet": STARPOINT, "position": EAST})
    assert STARPOINT not in later.players["p1"].exhausted_planets
    assert [n["component"] for n in later.ability_notes] == ["abilities:liberate"]
    now = _accept(work, "p1", "Liberate", {"order": "now"})
    assert now.systems[EAST].planet_units[STARPOINT]["p1"] == {"infantry": 2}


# ======================================================================= Phoenix Standard


def _ended_combat(state: GameState) -> GameState:
    system = state.systems[ARENA]
    system.space_units = {"p1": {"cruiser": 1, "infantry": 2}, "p2": {}}
    state.active_system = ARENA
    state.active_combat = ActiveCombat(kind="space", position=ARENA, attacker="p1",
                                       defender="p2", step=CombatStep.DONE, winner="p1")
    return state


@ruling("abilities:phoenixstandard#1")
def test_phoenix_standard_galvanizes_a_participant(registry: StaticDataRegistry) -> None:
    state = _ended_combat(_state())
    ctx = {"kind": "space", "position": ARENA, "attacker": "p1", "defender": "p2",
           "winner": "p1", "planet": ""}
    triggers.fire(state, GameEvent.COMBAT, Moment.END, ctx=ctx)
    offer = _offers(state, "p1", "Phoenix Standard")[0]
    values = [o["value"] for o in _inputs(state, offer)[0]["options"]]
    assert values == [f"{ARENA}|space|cruiser"]  # ships only - infantry did not fight
    work = _accept(state, "p1", "Phoenix Standard", {"unit": values[0]})
    assert galvanize.count(work.systems[ARENA], "space", "p1", "cruiser") == 1


@ruling("abilities:phoenixstandard#1", "promissory_notes:raisethestandard#1")
def test_structures_did_not_participate_in_a_ground_combat(
    registry: StaticDataRegistry,
) -> None:
    state = _ground_combat(_state())
    state.systems[ARENA].planet_units[WELLON]["p1"].update({"pds": 1, "spacedock": 1, "mech": 1})
    assert bastion.participants(state, "p1")[1] == [
        (WELLON, "infantry", 2), (WELLON, "mech", 1),
    ]


# ============================================================================ Proxima


@ruling("technologies:proxima#1", "F_bastion/proxima-targeting-vi/1")
def test_proxima_cancels_bombardment_hits_after_doubling(registry: StaticDataRegistry) -> None:
    from src.core import invasion_bombard

    state = _state()
    state.players["p1"].technologies = ["proxima"]
    _own(state, ARENA, WELLON, "p1", {"infantry": 2, "pds": 1})
    _galv(state, ARENA, WELLON, "p1", "infantry", 2)
    assert invasion_bombard.cancelled_hits(state, WELLON, "p1", ARENA, 4) == 2
    assert invasion_bombard.cancelled_hits(state, WELLON, "p1", ARENA, 1) == 1
    state.players["p1"].technologies = []
    assert invasion_bombard.cancelled_hits(state, WELLON, "p1", ARENA, 4) == 0


@ruling("F_bastion/proxima-targeting-vi/4")
def test_other_players_galvanized_units_do_not_cancel(registry: StaticDataRegistry) -> None:
    from src.core import invasion_bombard

    state = _state()
    _own(state, ARENA, WELLON, "p2", {"infantry": 2})
    _galv(state, ARENA, WELLON, "p2", "infantry", 2)
    assert invasion_bombard.cancelled_hits(state, WELLON, "p2", ARENA, 3) == 0


@ruling("technologies:proxima#2", "technologies:proxima#3", "F_bastion/proxima-targeting-vi/3",
        "F_bastion/galvanize/3")
def test_proxima_rolls_against_both_sides_at_round_start(registry: StaticDataRegistry) -> None:
    state = _ground_combat(_state(), mine=3, theirs=3)
    state.players["p1"].technologies = ["proxima"]
    _galv(state, ARENA, WELLON, "p1", "infantry", 1)
    state.systems[ARENA].planet_units[WELLON]["p1"]["pds"] = 1
    _galv(state, ARENA, WELLON, "p1", "pds", 1)  # does not fight: does not cancel (galvanize/3)
    ctx = {"kind": "ground", "attacker": "p1", "defender": "p2", "position": ARENA,
           "planet": WELLON, "round": 1}
    assert bastion._proxima_ready(state, "p1", ctx)
    bastion.proxima_targeting(state, "p1", ctx)
    combat = state.active_combat
    assert combat is not None
    first, second = combat.log[-2], combat.log[-1]
    assert first["label"] == "Proxima Targeting VI" and first["target"] == "enemy"
    assert second["target"] == "own"
    assert len(first["rolls"]["p1"][0]["dice"]) == 3 == len(second["rolls"]["p1"][0]["dice"])
    own_produced = sum(1 for d in second["rolls"]["p1"][0]["dice"] if d >= 8)
    assert second["hits"]["p1"] == max(0, own_produced - 1)  # 1 participating galvanized unit
    # The battle window reads the target and the cancelled hits from the log (T-0156).
    assert first.get("cancelled", 0) == 0
    assert second.get("cancelled", 0) == min(own_produced, 1)
    assert combat.start_hits.get("p2", 0) == first["hits"]["p1"]
    assert combat.start_hits.get("p1", 0) == second["hits"]["p1"]


@ruling("technologies:proxima#1", "C_technology/x89-bacterial-weapon-omega-omega/2")
def test_proxima_reports_cancelled_hits_after_a_hit_doubler(
    registry: StaticDataRegistry,
) -> None:
    """X-89 doubles the hits, so the dice alone would say 0 cancelled; the log says 1 (T-0156)."""
    state = _ground_combat(_state(), mine=3, theirs=3)
    state.rng_seed = 4  # the own roll shows 8, 3, 1: one hit, doubled to 2
    state.players["p1"].technologies = ["proxima", "x89c4"]  # X-89 Bacterial Weapon ΩΩ
    _galv(state, ARENA, WELLON, "p1", "infantry", 1)
    bastion.proxima_targeting(state, "p1", {"kind": "ground"})
    combat = state.active_combat
    assert combat is not None
    enemy, own = combat.log[-2], combat.log[-1]
    assert enemy["target"] == "enemy" and own["target"] == "own"
    assert own["cancelled"] == 1  # 2 doubled hits, 1 galvanized unit cancels 1
    assert own["hits"]["p1"] == 1


def test_proxima_hits_are_assigned_before_the_roll(registry: StaticDataRegistry) -> None:
    state = _ground_combat(_state(), mine=3, theirs=3)
    combat = state.active_combat
    assert combat is not None
    battle.add_round_start_hits(state, "p2", 2)
    combat.step = CombatStep.TRIGGERS
    combat.resume = "round_start"
    grid = grid_from_state(state, registry)
    after = battle.resume_after_triggers(state, grid, registry)
    assert after.active_combat is not None
    assert after.active_combat.round_start_assign
    assert after.active_combat.step is CombatStep.ASSIGN
    assert after.pending_window is not None
    assert after.pending_window.window_type is WindowType.COMBAT_ASSIGN_HITS


def test_proxima_round_start_hits_do_not_mark_round_end_bombardment(
    registry: StaticDataRegistry,
) -> None:
    state = _ground_combat(_state(), mine=3, theirs=3)
    state.players["p1"].technologies = ["proxima"]
    state.rng_seed = 5  # both rolls hit once
    bastion.proxima_targeting(state, "p1", {"kind": "ground"})
    combat = state.active_combat
    assert combat is not None
    assert combat.start_hits.get("p2", 0) == 1
    assert combat.start_hits.get("p1", 0) == 1
    assert combat.round_end_bombardment == []
    combat.step = CombatStep.TRIGGERS
    combat.resume = "round_start"
    grid = grid_from_state(state, registry)
    after = battle.resume_after_triggers(state, grid, registry)
    assert after.active_combat is not None
    assert after.active_combat.round_start_assign
    assert after.active_combat.step is CombatStep.ASSIGN
    assert after.active_combat.round_end_bombardment == []


def test_proxima_needs_an_open_planet(registry: StaticDataRegistry) -> None:
    state = _ground_combat(_state())
    state.players["p1"].technologies = ["proxima"]
    state.systems[ARENA].planet_units[WELLON]["p2"]["pds"] = 1  # PLANETARY SHIELD
    ctx = {"kind": "ground", "attacker": "p1", "defender": "p2"}
    assert not bastion._proxima_ready(state, "p1", ctx)


@ruling("F_bastion/proxima-targeting-vi/2")
def test_proxima_takes_bombardment_extra_dice(registry: StaticDataRegistry) -> None:
    state = _ground_combat(_state(), mine=3, theirs=3)
    state.players["p1"].technologies = ["proxima", "ps"]  # Plasma Scoring
    bastion.proxima_targeting(state, "p1", {"kind": "ground"})
    combat = state.active_combat
    assert combat is not None
    assert len(combat.log[-2]["rolls"]["p1"][0]["dice"]) == 4  # 3 + Plasma Scoring


# ============================================================================ Helios


@ruling("units:bastion_spacedock#1", "units:bastion_spacedock#2", "units:bastion_spacedock#3",
        "F_bastion/4x41c-helios/2")
def test_helios_one_raises_resources_and_production(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[HOME].planet_units[REVELATION] = {"p1": {"spacedock": 1}}
    assert planet_stats.resources_of(state, registry, REVELATION) == 1 + 1
    state.players["p1"].technologies = []
    value = production._unit_production_value(
        state, registry, state.players["p1"], "spacedock", REVELATION
    )
    assert value == 2 + 2  # modified resource value + 2 (helios 2)
    assert registry.units["bastion_spacedock"].capacity_value == 3  # 3 fighters (data)


@ruling("technologies:helios2#1", "technologies:helios2#2", "technologies:helios2#3",
        "F_bastion/4x41c-helios/1")
def test_helios_two_replaces_the_bonus(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].technologies = ["helios2"]
    state.systems[HOME].planet_units[REVELATION] = {"p1": {"spacedock": 1}}
    assert planet_stats.resources_of(state, registry, REVELATION) == 1 + 2  # not +3
    value = production._unit_production_value(
        state, registry, state.players["p1"], "spacedock", REVELATION
    )
    assert value == 3 + 4
    assert registry.units["bastion_spacedock2"].capacity_value == 3


# ============================================================================== The Egeiro


@ruling("units:bastion_flagship#1", "F_bastion/the-egeiro/1", "F_bastion/the-egeiro/2")
def test_egeiro_bonus_per_liberated_system(registry: StaticDataRegistry) -> None:
    state = _state()
    assert bastion.the_egeiro(state, "p1", {"base_type": "flagship"}) == 0  # home only
    _own(state, EAST, ALBION, "p1")
    _own(state, EAST, STARPOINT, "p1")  # two planets in one system: once (egeiro 1)
    _own(state, ARENA, WELLON, "p1")
    assert bastion.the_egeiro(state, "p1", {"base_type": "flagship"}) == 2
    _own(state, EAST, STARPOINT, "p2")  # others' planets in the system do not matter (2)
    assert bastion.the_egeiro(state, "p1", {"base_type": "flagship"}) == 2
    assert bastion.the_egeiro(state, "p1", {"base_type": "cruiser"}) == 0


# ============================================================================ A3 Valiance


@ruling("units:bastion_mech#1")
def test_valiance_galvanizes_infantry_when_a_galvanized_mech_dies(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    system = state.systems[ARENA]
    _own(state, ARENA, WELLON, "p1", {"mech": 2, "infantry": 4})
    _galv(state, ARENA, WELLON, "p1", "mech", 1)
    unit_ops.remove_units(state, system, WELLON, "p1", "mech", 1, UnitCause.DESTROYED)
    assert not _offers(state, "p1", "A3 Valiance")  # the plain mech died first
    unit_ops.remove_units(state, system, WELLON, "p1", "mech", 1, UnitCause.DESTROYED)
    offer = _offers(state, "p1", "A3 Valiance")[0]
    assert _inputs(state, offer)[0]["max"] == 3
    with pytest.raises(ValueError, match="out of range"):
        _accept(state, "p1", "A3 Valiance", {f"infantry:{WELLON}": 4})
    work = _accept(state, "p1", "A3 Valiance", {f"infantry:{WELLON}": 3})
    assert galvanize.count(work.systems[ARENA], WELLON, "p1", "infantry") == 3


# ============================================================================== Dame Briar


@ruling("leaders:bastionagent#1", "F_bastion/dame-briar/1")
def test_dame_briar_galvanizes_another_unit_of_that_player(registry: StaticDataRegistry) -> None:
    state = _state()
    system = state.systems[ARENA]
    system.space_units = {"p1": {"fighter": 2, "carrier": 1}, "p2": {"cruiser": 1}}
    unit_ops.remove_units(state, system, "space", "p1", "fighter", 1, UnitCause.DESTROYED)
    offer = _offers(state, "p1", "Dame Briar")[0]
    values = {o["value"] for o in _inputs(state, offer)[0]["options"]}
    assert values == {f"{ARENA}|space|carrier", f"{ARENA}|space|fighter"}  # any type (1)
    work = _accept(state, "p1", "Dame Briar", {"unit": f"{ARENA}|space|carrier"})
    assert galvanize.count(work.systems[ARENA], "space", "p1", "carrier") == 1
    assert work.players["p1"].leader_states.get("bastionagent") == "exhausted"
    # Another player's loss: a cooperative effect that player may request (RULES.md 54.15).
    other = _state()
    other.systems[ARENA].space_units = {"p2": {"fighter": 2, "carrier": 1}}
    unit_ops.remove_units(other, other.systems[ARENA], "space", "p2", "fighter", 1,
                          UnitCause.DESTROYED)
    assert any(b.covers == "leaders:bastionagent" for b in other.boosts)


# ========================================================================== Nip and Tuck


@ruling("leaders:bastioncommander#unlock")
def test_nip_and_tuck_unlock(registry: StaticDataRegistry) -> None:
    state = _state()
    predicate = leaders.unlock_predicate(registry, "bastioncommander")
    assert predicate is not None
    state.systems[ARENA].space_units = {"p1": {"cruiser": 2}, "p2": {"fighter": 1}}
    _galv(state, ARENA, "space", "p1", "cruiser", 2)
    assert not predicate(state, registry, "p1")
    _galv(state, ARENA, "space", "p2", "fighter", 1)  # any player's units count
    assert predicate(state, registry, "p1")


@ruling("leaders:bastioncommander#1", "F_bastion/nip-and-tuck/1")
def test_nip_and_tuck_stops_sabotage_only(registry: StaticDataRegistry) -> None:
    state = _state(other="xxcha")
    state.players["p2"].private.action_cards = ["sabo1"]
    state.decks.action_card_deck = ["sabo2"]
    assert card_hold.eligible_players(state, "p1", "dp1") == ["p2"]
    state.players["p1"].leader_states["bastioncommander"] = "unlocked"
    assert card_hold.sabotage_immune(state, "p1", "dp1")
    assert card_hold.eligible_players(state, "p1", "dp1") == []  # no Sabotage window
    # Other cancels still work: Instinct Training (ready, strategy token).
    state.players["p2"].technologies = ["it"]
    state.players["p2"].strategic_cc = 1
    assert card_hold.eligible_players(state, "p1", "dp1") == card_hold.cancellers(
        state, "p1", "dp1"
    )


@ruling("leaders:bastioncommander#2", "F_bastion/nip-and-tuck/2")
def test_nip_and_tuck_blocks_new_assimilator_tokens(registry: StaticDataRegistry) -> None:
    state = _state(other="nekro")
    state.players["p2"].technologies = ["vax", "vay"]
    state.players["p2"].breakthrough_unlocked = True
    state.players["p1"].technologies = ["proxima"]
    assert nekro.assimilable_techs(state, registry, "p2", ["p1"]) == {"proxima": "p1"}
    assert nekro.z_targets(state, "p2", ["p1"]) == ["p1"]
    state.players["p2"].assimilated = {"vax": "helios2"}  # placed before the unlock
    state.players["p1"].leader_states["bastioncommander"] = "unlocked"
    assert nekro.assimilable_techs(state, registry, "p2", ["p1"]) == {}
    assert nekro.z_targets(state, "p2", ["p1"]) == []
    assert state.players["p2"].assimilated == {"vax": "helios2"}  # it stays (2)


# ============================================================================ Lyra Keen


def _apollo_state() -> GameState:
    state = _state(third="letnev")
    state.players["p1"].leader_states["bastionhero"] = "unlocked"
    system = state.systems[ARENA]
    system.space_units = {"p1": {"cruiser": 2}, "p2": {"dreadnought": 2, "infantry": 1},
                          "p3": {"fighter": 2}}
    _own(state, ARENA, WELLON, "p2", {"infantry": 2, "pds": 1})
    _galv(state, ARENA, "space", "p1", "cruiser", 2)
    return state


@ruling("leaders:bastionhero#unlock")
def test_lyra_keen_unlock(registry: StaticDataRegistry) -> None:
    predicate = leaders.unlock_predicate(registry, "bastionhero")
    assert predicate is not None  # the shared "3 scored objectives" condition


_APOLLO = "F_bastion/lyra-keen-entity-4x41a-apollo"


@ruling("leaders:bastionhero#1", "leaders:bastionhero#2", f"{_APOLLO}/1", f"{_APOLLO}/2",
        f"{_APOLLO}/3", f"{_APOLLO}/4", f"{_APOLLO}/4.1", f"{_APOLLO}/4.2", f"{_APOLLO}/4.3")
def test_apollo_rolls_for_every_rival_unit(registry: StaticDataRegistry) -> None:
    state = _apollo_state()
    system = state.systems[ARENA]
    # Nebula / Morale Boost modifiers do not count: the printed combat value (Cruiser I: 7).
    unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
    offer = _offers(state, "p1", "Apollo")
    assert offer
    targets = bastion.apollo_targets(state, "p1", ARENA)
    assert len(targets) == 2 + 1 + 2 + 2 + 1  # ships, carried and planet forces, structure
    work = _accept(state, "p1", "Apollo")
    roll = work.table_roll
    assert roll is not None and roll["hitsOn"] == 7 and len(roll["dice"]) == len(targets)
    hits = sum(1 for d in roll["dice"] if d >= 7)
    before = sum(1 for _ in targets)
    after = len(bastion.apollo_targets(work, "p1", ARENA))
    assert before - after == hits  # each die destroys its own unit; no SUSTAIN DAMAGE (3)
    assert work.players["p1"].leader_states.get("bastionhero") == "purged"
    assert any(e.data.get("areas") == {ARENA: "bastion_apollo"} for e in work.active_effects)


def test_apollo_notatka_ma_system_ofiare_i_zniszczone_jednostki(
    registry: StaticDataRegistry,
) -> None:
    """RULES.md 64.4: the hero entry names where it rolled, the rival and the destroyed types."""
    state = _apollo_state()
    system = state.systems[ARENA]
    system.space_units.pop("p3", None)
    system.space_units["p2"] = {"dreadnought": 2, "infantry": 1}
    system.planet_units = {WELLON: {"p2": {"infantry": 2, "pds": 1}}}
    before = len(bastion.apollo_targets(state, "p1", ARENA))
    bastion.entity_apollo(state, "p1", {
        "player": "p1", "base_type": "cruiser", "zone": "space", "position": ARENA,
        "galvanized": 1, "assigned": False,
    })
    after = len(bastion.apollo_targets(state, "p1", ARENA))
    note = state.ability_notes[-1]
    assert note["component"] == "leaders:bastionhero"
    assert note["position"] == ARENA
    assert note["victim"] == "p2"
    assert sum(note["lost"].values()) == before - after > 0


def test_apollo_asks_x89_for_a_ground_force_its_dice_hit(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: a planet's ground force asks the point; the roll summary names the real losses.

    Apollo rolls one die per rival unit, so the test looks for the first seed whose dice hit the
    planet's infantry. X-89 keeps ceil(n / 2) of the planned infantry and the roll summary is
    rewritten from the board (the roll itself is recorded before the answer).
    """
    ctx = {"player": "p1", "base_type": "cruiser", "zone": "space", "position": ARENA,
           "galvanized": 1, "assigned": False}
    accepted = before = after = None
    for seed in range(1, 80):
        state = _apollo_state()
        state.systems[ARENA].space_units.pop("p3", None)
        state.systems[ARENA].space_units["p2"] = {"dreadnought": 2, "infantry": 1}
        state.systems[ARENA].planet_units = {WELLON: {"p2": {"infantry": 2, "pds": 1}}}
        state.players["p2"].technologies = ["x89c4"]
        state.rng_seed = seed
        grid = grid_from_state(state, pax_registry)
        before = len(bastion.apollo_targets(state, "p1", ARENA))
        with bound_registry(pax_registry):
            candidate = state.clone()
            bastion.entity_apollo(candidate, "p1", ctx)
            if not _offers(candidate, "p2", "X-89"):
                continue
            paused = candidate.pending_destruction
            assert paused is not None and paused.planet == WELLON
            planned = sum(loss.count for loss in paused.losses)
            offer = _offers(candidate, "p2", "X-89")[0]
            (form,) = offers.offer_view(candidate, pax_registry, offer)["inputs"]
            assert (form["min"], form["max"]) == (-(-planned // 2), -(-planned // 2))
            accepted = offers.accept(
                candidate, grid, pax_registry, "p2", offer.id,
                {"survivors": [o["value"] for o in form["options"]][:form["min"]]},
            )
            after = len(bastion.apollo_targets(accepted, "p1", ARENA))
            break
    assert accepted is not None, "no seed made Apollo hit the planet's infantry"
    assert before is not None and after is not None
    assert accepted.pending_destruction is None
    kept = planned - form["min"]
    assert accepted.systems[ARENA].planet_units[WELLON]["p2"]["infantry"] == 2 - kept
    assert before - after > 0
    assert accepted.table_roll is not None
    assert accepted.table_roll["summary"] == f"{before - after} unit(s) destroyed"
    assert f"{before - after} unit(s) destroyed" in accepted.ability_notes[-1]["detail"]


def test_apollo_needs_a_galvanized_unit_with_a_combat_value(registry: StaticDataRegistry) -> None:
    state = _apollo_state()
    system = state.systems[ARENA]
    system.space_units["p1"]["carrier"] = 1
    unit_ops.remove_units(state, system, "space", "p1", "carrier", 1, UnitCause.DESTROYED)
    assert not _offers(state, "p1", "Apollo")  # not galvanized
    _own(state, HOME, REVELATION, "p1", {"pds": 1})
    _galv(state, HOME, REVELATION, "p1", "pds", 1)
    state.systems[HOME].space_units = {"p2": {"cruiser": 1}}
    unit_ops.remove_units(state, state.systems[HOME], REVELATION, "p1", "pds", 1,
                          UnitCause.DESTROYED)
    assert not _offers(state, "p1", "Apollo")  # ⚠️ ASSUMPTION: a PDS has no combat value


# ===================================================================== Raise the Standard


@ruling("promissory_notes:raisethestandard#1", "promissory_notes:raisethestandard#2")
def test_raise_the_standard(registry: StaticDataRegistry) -> None:
    state = _ended_combat(_state())
    state.systems[ARENA].space_units = {"p1": {}, "p2": {"destroyer": 2}}
    state.active_combat = ActiveCombat(kind="space", position=ARENA, attacker="p1",
                                       defender="p2", step=CombatStep.DONE, winner="p2")
    assert bastion.participants(state, "p2")[1] == [("space", "destroyer", 2)]
    bastion.raise_the_standard(state, registry, "p2", {"unit": f"{ARENA}|space|destroyer"})
    assert galvanize.count(state.systems[ARENA], "space", "p2", "destroyer") == 1
    assert bastion._raise_condition(state, registry, "p3", None) is not None  # type: ignore[arg-type]


# ================================================================================ The Icon


@ruling("breakthroughs:bastionbt#1")
def test_the_icon_places_the_produced_ships_elsewhere(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].breakthrough_unlocked = True
    home = state.systems[HOME]
    home.space_units = {"p1": {"carrier": 1, "cruiser": 2, "fighter": 2}}
    target = state.systems[EAST]
    target.command_tokens = ["p1"]
    _own(state, EAST, ALBION, "p1", {"infantry": 1})
    state.systems[ARENA].command_tokens = ["p1"]  # no ground forces: not a target
    ctx = {"player": "p1", "position": HOME,
           "zones": {"space": {"carrier": 1, "cruiser": 1, "fighter": 1},
                     ORDINIAN: {"infantry": 1}}}
    assert bastion.icon_targets(state, "p1", HOME) == [EAST]
    target.space_units = {"p2": {"destroyer": 1}}
    assert bastion.icon_targets(state, "p1", HOME) == []  # another player's ships
    target.space_units = {}
    bastion.the_icon(state, "p1", {**ctx, "params": {"system": EAST}})
    assert state.systems[EAST].space_units["p1"] == {"carrier": 1, "cruiser": 1, "fighter": 1}
    assert state.systems[HOME].space_units["p1"] == {"cruiser": 1, "fighter": 1}
    assert state.players["p1"].breakthrough_exhausted
    assert not bastion._icon_ready(state, "p1", ctx)
    # RULES.md 62.27/64.5: the moment names the ships that really moved.
    effect = next(e for e in state.active_effects if e.key == bastion.ICON_RALLY)
    assert effect.data["units"] == {"carrier": 1, "cruiser": 1, "fighter": 1}


def test_the_icon_moves_a_ship_produced_in_an_adjacent_system(
    registry: StaticDataRegistry,
) -> None:
    """T-0804: an adjacent-only produced ship is taken from its real system, not the home one."""
    state = _state()
    state.players["p1"].breakthrough_unlocked = True
    state.systems[HOME].space_units = {"p1": {"carrier": 1}}
    state.systems[EAST].command_tokens = ["p1"]
    _own(state, EAST, ALBION, "p1", {"infantry": 1})
    state.systems[RIVAL].space_units = {"p1": {"destroyer": 1}}
    ctx = {"player": "p1", "position": HOME, "zones": {"space": {}},
           "adjacent_zones": {RIVAL: {"space": {"destroyer": 1}}}}
    assert bastion._icon_ready(state, "p1", ctx)
    bastion.the_icon(state, "p1", {**ctx, "params": {"system": EAST}})
    assert state.systems[EAST].space_units["p1"]["destroyer"] == 1
    assert state.systems[RIVAL].space_units.get("p1", {}).get("destroyer", 0) == 0
    assert state.systems[HOME].space_units["p1"] == {"carrier": 1}
    assert state.players["p1"].breakthrough_exhausted
    effect = next(e for e in state.active_effects if e.key == bastion.ICON_RALLY)
    assert effect.data["units"] == {"destroyer": 1}


def _apollo_in_combat(registry: StaticDataRegistry) -> tuple[GameState, Any]:
    """Ground combat on Wellon (Bastion defends), both sides hit once; the Bastion assigns first
    and loses its galvanized infantry."""
    from src.core import timing

    state = _state()
    state.players["p1"].leader_states["bastionhero"] = "unlocked"
    state.active_player_id = "p2"
    system = state.systems[ARENA]
    system.planet_owners[WELLON] = "p1"
    system.space_units = {"p2": {"carrier": 1}}
    system.planet_units = {WELLON: {"p1": {"infantry": 1}, "p2": {"infantry": 3}}}
    _galv(state, ARENA, WELLON, "p1", "infantry", 1)
    state.active_system = ARENA
    state.invasion = InvasionState(position=ARENA, attacker="p2",
                                   phase=InvasionPhase.GROUND_COMBAT)
    state.active_combat = ActiveCombat(
        kind="ground", position=ARENA, planet=WELLON, attacker="p2", defender="p1",
        step=CombatStep.ASSIGN, pending_hits={"p1": 1, "p2": 1},
        log=[{"round": 1, "phase": "COMBAT", "rolls": {}, "hits": {}, "losses": {},
              "sustained": {}}],
    )
    state = timing.open_window(state, WindowType.COMBAT_ASSIGN_HITS, ["p1", "p2"],
                               context={"position": ARENA})
    grid = grid_from_state(state, registry)
    state = battle.assign_combat_hits(state, grid, registry, "p1", sustain={},
                                      destroy={"infantry": 1}, destroy_damaged={})
    return state, grid


@ruling("F_bastion/lyra-keen-entity-4x41a-apollo/5")
def test_apollo_waits_for_the_opponents_assignment(registry: StaticDataRegistry) -> None:
    state, grid = _apollo_in_combat(registry)
    assert _offers(state, "p1", "Apollo")
    with pytest.raises(ValueError, match="first finishes assigning"):
        _accept(state, "p1", "Apollo")
    state = battle.assign_combat_hits(state, grid, registry, "p2", sustain={},
                                      destroy={"infantry": 1}, destroy_damaged={})
    work = _accept(state, "p1", "Apollo")
    roll = work.table_roll
    assert roll is not None
    assert len(roll["dice"]) == 2 + 1  # only the units left after the assignment (+ carrier)


@ruling("F_bastion/lyra-keen-entity-4x41a-apollo/5.1")
def test_apollo_after_a_direct_hit_resolves_at_once(registry: StaticDataRegistry) -> None:
    state, _grid = _apollo_in_combat(registry)
    # The same loss NOT caused by the Bastion's own assignment (a Direct Hit): no waiting.
    ctx = {"player": "p1", "base_type": "infantry", "zone": WELLON, "position": ARENA,
           "count": 1, "assigned": False, "galvanized": 1}
    work = state.clone()
    bastion.entity_apollo(work, "p1", ctx)
    roll = work.table_roll
    assert roll is not None and len(roll["dice"]) == 3 + 1  # every unit still there


@ruling("F_bastion/lyra-keen-entity-4x41a-apollo/5.2")
def test_space_cannon_destroyed_by_apollo_does_not_fire(registry: StaticDataRegistry) -> None:
    state = _apollo_state()
    state.active_system = ARENA
    state.active_player_id = "p1"
    grid = grid_from_state(state, registry)
    before = {s.base_type for s in space_cannon.offense_shooters(state, grid, registry, "p2")}
    assert "pds" in before
    unit_ops.remove_units(state, state.systems[ARENA], WELLON, "p2", "pds", 1,
                          UnitCause.DESTROYED)  # e.g. by Apollo before p2's roll
    after = {s.base_type for s in space_cannon.offense_shooters(state, grid, registry, "p2")}
    assert "pds" not in after  # shooters are read when that player rolls


def test_web_data_shows_galvanize_tokens(registry: StaticDataRegistry) -> None:
    """Map badges: ``unitStates`` = [healthy, damaged, galvanized, galvanized + damaged]; the
    player panel shows the Bastion's token supply (RULES.md 62.27)."""
    from src.api import web_players, web_tiles

    entities = web_tiles._entities_from_counts(
        {"p1": {"cruiser": 3, "dreadnought": 2}}, {"p1": "red"},
        {"p1": {"dreadnought": 1}}, {"p1": {"cruiser": 1, "dreadnought": 2}},
    )["red"]
    by_id = {e["entityId"]: e for e in entities}
    assert by_id["ca"]["unitStates"] == [2, 0, 1, 0]
    assert by_id["dn"]["unitStates"] == [0, 0, 1, 1]
    overlap = web_tiles._entities_from_counts(
        {"p1": {"dreadnought": 3}}, {"p1": "red"}, {"p1": {"dreadnought": 1}},
        {"p1": {"dreadnought": 1}}, {"p1": {"dreadnought": 1}},
    )["red"]
    assert overlap[0]["unitStates"] == [2, 0, 0, 1]  # the same ship, not two different ones
    state = _state()
    state.systems[ARENA].space_units = {"p2": {"cruiser": 1}}
    _galv(state, ARENA, "space", "p2", "cruiser", 1)
    assert web_players._galvanize_supply(state, registry, "p1") == galvanize.SUPPLY - 1
    assert web_players._galvanize_supply(state, registry, "p2") == 0


@ruling("abilities:phoenixstandard#1")
def test_phoenix_standard_asks_damaged_or_undamaged(registry: StaticDataRegistry) -> None:
    from src.core import unit_states

    state = _ended_combat(_state())
    system = state.systems[ARENA]
    system.space_units["p1"] = {"dreadnought": 3}
    unit_states.write(system, "space", "p1", "dreadnought", unit_states.States(1, 1, 1, 0))
    triggers.fire(state, GameEvent.COMBAT, Moment.END, ctx={
        "kind": "space", "position": ARENA, "attacker": "p1", "defender": "p2",
        "winner": "p1", "planet": ""})
    options = _inputs(state, _offers(state, "p1", "Phoenix Standard")[0])[0]["options"]
    base = f"{ARENA}|space|dreadnought"
    assert [o["value"] for o in options] == [base, f"{base}|damaged"]
    assert [o["meta"]["damaged"] for o in options] == [False, True]
    assert not any(o["meta"]["galvanized"] for o in options)
    work = _accept(state, "p1", "Phoenix Standard", {"unit": f"{base}|damaged"})
    assert unit_states.read(
        work.systems[ARENA], "space", "p1", "dreadnought"
    ) == unit_states.States(1, 0, 1, 1)
