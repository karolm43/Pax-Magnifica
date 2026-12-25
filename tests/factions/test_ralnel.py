"""The Ral Nel Consortium - every faction component (RULES.md 62.29) and rulings F_ral_nel.

Scenarios through the real API: ``test_flows_ralnel.py``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.core import (
    active_effects,
    board_graph,
    capacity,
    card_draw,
    elimination,
    floating_structures,
    leaders,
    movement,
    offers,
    production,
    retreat,
    rules_hooks,
    space_cannon,
    step_settle,
    triggers,
    turn_flow,
)
from src.core.combat import resolve_unit_variant
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hooks.factions import ralnel
from src.core.movement import CargoPickup
from src.core.reaction_cards import OpenWindow
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_PDS_DISABLED,
    POINT_UNIT_SUSTAIN_LOST,
    HookKind,
    declare_rule_source,
    register,
)
from src.core.state_grid import grid_from_state
from tests.factions.completeness import missing_components
from tests.pax_kit import bound_registry
from tests.rulings import ruling

# Mecatol 18, Lodor 26, Vefut II 20, Tar'mann 22, Ral Nel home 93 (Mez / Rep), Jord 01 (p2 home).
# Ring 1: 101-102-103-104-105 are neighbours in a row, every one touches Mecatol.
MECATOL, LODOR, VEFUT, TARMANN, HOME, JORD = "000", "101", "102", "103", "104", "105"
CARDS = ["abs", "assassin", "blitz", "bribery", "brilliance", "bunker", "confounding"]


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


def _state(other: str = "sol") -> GameState:
    """p1 = Ral Nel (active, home 104), p2 = rival (home 105)."""
    p1 = PlayerState(player_id="p1", color="green", faction="ralnel", home_position=HOME,
                     controlled_planets=["mez", "rep"], strategy_cards=[4])
    p2 = PlayerState(player_id="p2", color="blue", faction=other, home_position=JORD,
                     controlled_planets=["jord"], strategy_cards=[2])
    tiles = {MECATOL: "18", LODOR: "26", VEFUT: "20", TARMANN: "22", HOME: "93", JORD: "01"}
    systems = {p: SystemState(position=p, system_id=tile) for p, tile in tiles.items()}
    systems[HOME].planet_owners = {"mez": "p1", "rep": "p1"}
    systems[JORD].planet_owners = {"jord": "p2"}
    systems[JORD].planet_units = {"jord": {"p2": {"infantry": 2}}}
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1", seating_order=["p1", "p2"],
        players={"p1": p1, "p2": p2}, systems=systems, round_number=2,
    )
    for player in state.players.values():
        player.cc_reinf = 8
    state.decks.action_card_deck = list(CARDS)
    state.rng_seed = 7
    return state


def _ships(state: GameState, position: str, pid: str, **units: int) -> None:
    state.systems[position].space_units[pid] = dict(units)


def _ground(state: GameState, position: str, planet: str, pid: str, owner: bool = True,
            **units: int) -> None:
    state.systems[position].planet_units.setdefault(planet, {})[pid] = dict(units)
    if owner:
        state.systems[position].planet_owners[planet] = pid


def _offers(state: GameState, pid: str, label: str) -> list[Any]:
    return [o for o in triggers.offers_for(state, pid) if label in o.label]


def _inputs(state: GameState, offer: Any) -> list[dict[str, Any]]:
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    return list(hook.inputs(state, rules_hooks.bound_registry(), offer.player_id, offer.ctx))


def _accept(state: GameState, pid: str, label: str, params: dict[str, Any] | None = None
            ) -> GameState:
    return triggers.accept_offer(state, pid, _offers(state, pid, label)[0].id, params)


def _options(inputs: list[dict[str, Any]], key: str) -> list[Any]:
    return [o["value"] for item in inputs if item["key"] == key for o in item["options"]]


def _effect(key: str, state: GameState, registry: StaticDataRegistry, pid: str,
            params: dict[str, Any]) -> GameState:
    work = state.clone()
    fn = rules_hooks.effect_for(key)
    assert fn is not None
    fn(work, registry, pid, params)
    return work


def _inputs_of(key: str, state: GameState, registry: StaticDataRegistry, pid: str
               ) -> list[dict[str, Any]]:
    fn = rules_hooks.inputs_for(key)
    assert fn is not None
    return list(fn(state, registry, pid))


def test_ral_nel_has_every_component(registry: StaticDataRegistry) -> None:
    assert missing_components(registry, "ralnel") == []


# ======================================================================== Survival Instinct


def _activated(state: GameState, activator: str = "p2", position: str = VEFUT) -> GameState:
    work = state.clone()
    work.active_player_id = activator
    work.active_system = position
    triggers.fire(work, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject=activator,
                  ctx={"player": activator, "position": position})
    return work


@ruling("abilities:survivalinstinct#1")
def test_survival_instinct_moves_up_to_two_ships(registry: StaticDataRegistry) -> None:
    state = _state()
    _ships(state, VEFUT, "p1", carrier=1)
    _ships(state, LODOR, "p1", destroyer=2, cruiser=1, infantry=2)
    _ships(state, TARMANN, "p1", dreadnought=1)
    state.systems[TARMANN].command_tokens = ["p1"]  # "do not contain your command tokens"
    work = _activated(state)
    inputs = _inputs(work, _offers(work, "p1", "Survival Instinct")[0])
    sources = {str(v).split("|")[0] for v in _options(inputs, "moves")}
    assert sources == {LODOR}  # not Tar'mann (token), ships only (no infantry options)
    assert all("infantry" not in str(v) for v in _options(inputs, "moves"))
    with pytest.raises(ValueError, match="up to 2"):
        _accept(work, "p1", "Survival Instinct", {"moves": [
            f"{LODOR}|destroyer|0>{VEFUT}", f"{LODOR}|destroyer|1>{VEFUT}",
            f"{LODOR}|cruiser|0>{VEFUT}",
        ]})
    done = _accept(work, "p1", "Survival Instinct", {"moves": [
        f"{LODOR}|destroyer|0>{VEFUT}", f"{LODOR}|cruiser|0>{VEFUT}",
    ]})
    assert done.systems[VEFUT].space_units["p1"] == {"carrier": 1, "destroyer": 1, "cruiser": 1}
    assert done.systems[LODOR].space_units["p1"] == {"destroyer": 1, "infantry": 2}


def test_survival_instinct_only_after_another_players_activation(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    _ships(state, VEFUT, "p1", carrier=1)
    _ships(state, LODOR, "p1", destroyer=1)
    assert not _offers(_activated(state, "p1"), "p1", "Survival Instinct")
    empty = _state()
    _ships(empty, LODOR, "p1", destroyer=1)  # no Ral Nel ships in the active system
    assert not _offers(_activated(empty), "p1", "Survival Instinct")


# ========================================================================== Miniaturization


@ruling("abilities:miniaturization#2", "abilities:miniaturization#3")
def test_structures_ride_any_ship_without_capacity(registry: StaticDataRegistry) -> None:
    state = _state()
    state.active_system = VEFUT
    state.systems[VEFUT].command_tokens = ["p1"]
    _ships(state, LODOR, "p1", destroyer=1)  # no capacity at all
    _ground(state, LODOR, "lodor", "p1", pds=1)
    state.systems[LODOR].space_units["p1"]["spacedock"] = 1
    grid = grid_from_state(state, registry)
    moved = movement.move_fleet(
        state, grid, registry, LODOR, {"destroyer": 1},
        [CargoPickup("pds", 1, from_zone="lodor"), CargoPickup("spacedock", 1)], "p1",
        route=[LODOR, VEFUT],
    )
    assert moved.systems[VEFUT].space_units["p1"] == {"destroyer": 1, "pds": 1, "spacedock": 1}
    cargo = movement.route_cargo(state, registry, [LODOR, VEFUT], "p1")
    assert {(c.base_type, c.capacity_used) for c in cargo} >= {("pds", 0), ("spacedock", 0)}
    # Another faction cannot.
    other = _state()
    other.players["p1"].faction = "sol"
    other.active_system = VEFUT
    other.systems[VEFUT].command_tokens = ["p1"]
    _ships(other, LODOR, "p1", carrier=1)
    _ground(other, LODOR, "lodor", "p1", pds=1)
    with pytest.raises(ValueError, match="cannot be transported"):
        movement.move_fleet(other, grid_from_state(other, registry), registry, LODOR,
                            {"carrier": 1}, [CargoPickup("pds", 1, from_zone="lodor")], "p1",
                            route=[LODOR, VEFUT])


@ruling("abilities:miniaturization#4")
def test_structures_in_space_have_no_abilities(registry: StaticDataRegistry) -> None:
    state = _state()
    _ships(state, VEFUT, "p1", carrier=1, pds=1, spacedock=1)
    shooters = space_cannon._system_shooters(state, registry, "p1", VEFUT)
    assert not [s for s in shooters if s.base_type == "pds"]
    assert production.producers(state, registry, "p1", VEFUT) == []
    report = capacity.capacity_report(state, registry, VEFUT, "p1")
    assert report.general == 4  # the carrier only - the dock's fighter room is gone
    # On a planet the same structures keep their abilities.
    _ground(state, HOME, "mez", "p1", pds=1, spacedock=1)
    assert [s for s in space_cannon._system_shooters(state, registry, "p1", HOME)
            if s.base_type == "pds"]
    assert production.producers(state, registry, "p1", HOME)


def _tactical_end(state: GameState) -> GameState:
    work = state.clone()
    triggers.fire(work, GameEvent.TACTICAL_ACTION, Moment.END, subject="p1",
                  ctx={"player": "p1", "position": VEFUT, "gained": []})
    return work


@ruling("abilities:miniaturization#1", "F_ral_nel/miniaturization/1")
def test_miniaturization_places_structures_at_the_end_of_the_tactical_action(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    _ships(state, HOME, "p1", cruiser=1, pds=2, spacedock=1)
    _ground(state, HOME, "mez", "p1", pds=1)
    _ships(state, LODOR, "p1", pds=1)  # no planet of mine in Lodor: stays
    work = _tactical_end(state)
    values = _options(_inputs(work, _offers(work, "p1", "Miniaturization")[0]), "structures")
    assert all(str(v).startswith(f"{HOME}|space|") for v in values)
    assert f"{HOME}|space|pds|0>mez" in values  # 1 PDS there - room for one more
    with pytest.raises(ValueError, match="cannot hold"):
        _accept(work, "p1", "Miniaturization", {"structures": [
            f"{HOME}|space|pds|0>mez", f"{HOME}|space|pds|1>mez",
        ]})
    done = _accept(work, "p1", "Miniaturization", {"structures": [
        f"{HOME}|space|pds|0>mez", f"{HOME}|space|pds|1>rep", f"{HOME}|space|spacedock|0>rep",
    ]})
    assert done.systems[HOME].space_units["p1"] == {"cruiser": 1}
    assert done.systems[HOME].planet_units["mez"]["p1"] == {"pds": 2}
    assert done.systems[HOME].planet_units["rep"]["p1"] == {"pds": 1, "spacedock": 1}
    assert not _offers(_tactical_end(_state()), "p1", "Miniaturization")


@ruling("F_ral_nel/miniaturization/2")
def test_structures_in_space_stay_until_blockaded(registry: StaticDataRegistry) -> None:
    state = _state()
    _ships(state, VEFUT, "p1", pds=1, spacedock=1)  # the ships left: the structures stay
    assert floating_structures.destroy_blockaded(state.clone(), VEFUT) == {}
    _ships(state, VEFUT, "p2", cruiser=1)
    state.systems[VEFUT].space_units["p1"] = {"pds": 1, "spacedock": 1}
    work = state.clone()
    movement.fire_ships_moved(work, "p2", VEFUT, LODOR, {"cruiser": 1})
    assert not work.systems[VEFUT].space_units.get("p1")  # ⚠️ ASSUMPTION: destroyed


# ============================================================================= Nanomachines


def _nano_state() -> GameState:
    state = _state()
    state.players["p1"].technologies = ["nanomachines"]
    return state


@ruling("technologies:nanomachines#1", "F_ral_nel/nanomachines/1")
def test_nanomachines_places_a_pds(registry: StaticDataRegistry) -> None:
    state = _nano_state()
    inputs = _inputs_of("technologies:nanomachines", state, registry, "p1")
    assert _options(inputs, "mode") == ["pds", "repair"]  # no action card: no third mode
    assert set(_options(inputs, "planet")) == {"mez", "rep"}
    done = _effect("technologies:nanomachines", state, registry, "p1",
                   {"mode": "pds", "planet": "mez"})
    assert done.systems[HOME].planet_units["mez"]["p1"] == {"pds": 1}
    assert done.ability_notes[-1]["position"] == HOME  # RULES.md 64.5
    assert "nanomachines" in done.players["p1"].exhausted_technologies
    with pytest.raises(ValueError, match="exhausted"):
        _effect("technologies:nanomachines", done, registry, "p1", {"mode": "repair"})


@ruling("F_ral_nel/nanomachines/2")
def test_nanomachines_pds_from_the_board(registry: StaticDataRegistry) -> None:
    state = _nano_state()
    _ground(state, LODOR, "lodor", "p1", pds=5)  # all 6 PDS on the board
    _ships(state, VEFUT, "p1", pds=1)
    state.systems[VEFUT].command_tokens = ["p1"]  # not from a system with my token
    inputs = _inputs_of("technologies:nanomachines", state, registry, "p1")
    assert _options(inputs, "source") == [f"{LODOR}|lodor"]
    done = _effect("technologies:nanomachines", state, registry, "p1",
                   {"mode": "pds", "planet": "mez", "source": f"{LODOR}|lodor"})
    assert done.systems[LODOR].planet_units["lodor"]["p1"] == {"pds": 4}
    assert done.systems[HOME].planet_units["mez"]["p1"] == {"pds": 1}


@ruling("technologies:nanomachines#2", "F_ral_nel/nanomachines/3")
def test_nanomachines_repairs_every_damaged_unit(registry: StaticDataRegistry) -> None:
    state = _nano_state()
    _ships(state, VEFUT, "p1", dreadnought=2)
    _ships(state, LODOR, "p1", flagship=1)
    _ships(state, LODOR, "p2", dreadnought=1)
    state.systems[VEFUT].damaged_units = {"space": {"p1": {"dreadnought": 2}}}
    state.systems[LODOR].damaged_units = {"space": {"p1": {"flagship": 1},
                                                    "p2": {"dreadnought": 1}}}
    done = _effect("technologies:nanomachines", state, registry, "p1", {"mode": "repair"})
    assert not done.systems[VEFUT].damaged_units.get("space", {}).get("p1")
    assert not done.systems[LODOR].damaged_units["space"].get("p1")
    assert done.systems[LODOR].damaged_units["space"]["p2"] == {"dreadnought": 1}
    # Allowed with nothing damaged (ruling 3).
    assert _effect("technologies:nanomachines", _nano_state(), registry, "p1",
                   {"mode": "repair"}).players["p1"].exhausted_technologies == ["nanomachines"]


@ruling("technologies:nanomachines#3", "F_ral_nel/nanomachines/4", "F_ral_nel/nanomachines/5")
def test_nanomachines_discards_then_draws(registry: StaticDataRegistry) -> None:
    state = _nano_state()
    state.players["p1"].private.action_cards = ["sabo1"]
    inputs = _inputs_of("technologies:nanomachines", state, registry, "p1")
    assert "swap" in _options(inputs, "mode") and _options(inputs, "card") == ["sabo1"]
    done = _effect("technologies:nanomachines", state, registry, "p1",
                   {"mode": "swap", "card": "sabo1"})
    assert done.players["p1"].private.action_cards == [CARDS[0]]
    assert done.decks.action_card_discard == ["sabo1"]  # discarded BEFORE the draw
    with pytest.raises(ValueError, match="Choose one"):
        _effect("technologies:nanomachines", _nano_state(), registry, "p1", {"mode": "swap"})


# =============================================================================== Linkships


def _cannon_state(linkships: int, tech: bool = False, **structures: int) -> GameState:
    state = _state()
    state.active_system = VEFUT
    if tech:
        state.players["p1"].technologies = ["linkship2"]
    _ships(state, VEFUT, "p1", destroyer=linkships, **structures)
    _ships(state, VEFUT, "p2", cruiser=2)
    return state


def _linked(
    state: GameState, registry: StaticDataRegistry
) -> list[space_cannon.SpaceCannonShooter]:
    grid = grid_from_state(state, registry)
    return [s for s in space_cannon.offense_shooters(state, grid, registry, "p1")
            if s.borrowed]


@ruling("units:ralnel_destroyer#1", "units:ralnel_destroyer#2")
def test_linkship_one_triggers_each_structure_once(registry: StaticDataRegistry) -> None:
    shots = _linked(_cannon_state(2, pds=1), registry)
    assert [(s.count, s.hits_on, s.dice_per_unit, s.borrowed) for s in shots] == [
        (1, 6, 1, "pds")
    ]
    shots = _linked(_cannon_state(2, pds=2), registry)
    assert sum(s.count for s in shots) == 2
    assert _linked(_cannon_state(2), registry) == []  # no structure in its space area


@ruling("technologies:linkship2#2", "technologies:linkship2#3", "F_ral_nel/linkship/3")
def test_linkship_two_shares_one_structure(registry: StaticDataRegistry) -> None:
    shots = _linked(_cannon_state(3, tech=True, pds=1), registry)
    assert [(s.count, s.dice_per_unit) for s in shots] == [(3, 1)]  # one die per Linkship


@ruling("technologies:linkship2#1")
def test_linkship_two_statistics_from_the_data(registry: StaticDataRegistry) -> None:
    unit = resolve_unit_variant(registry, "ralnel", ["linkship2"], "destroyer")
    assert unit is not None and unit.id == "ralnel_destroyer2"
    assert (unit.cost, unit.combat_hits_on, unit.move_value, unit.afb_hits_on,
            unit.afb_die_count) == (1.0, 8, 4, 6, 3)


@ruling("F_ral_nel/linkship/1")
def test_linkship_never_fires_into_adjacent_systems(registry: StaticDataRegistry) -> None:
    state = _cannon_state(0)
    state.players["p1"].technologies = ["pds2"]
    _ships(state, LODOR, "p1", destroyer=2, pds=1)  # adjacent to the active system
    assert _linked(state, registry) == []
    # Not in Space Cannon Defense either: the Linkship is not on the planet.
    defended = _cannon_state(2, pds=1)
    assert not [s for s in space_cannon.zone_shooters(defended, registry, "p1", VEFUT, "vefutii")]


@ruling("F_ral_nel/linkship/2")
def test_linkship_uses_an_experimental_battlestation_dock(registry: StaticDataRegistry) -> None:
    state = _cannon_state(1, spacedock=1)
    dock = space_cannon.SpaceCannonShooter(
        player_id="p1", base_type="spacedock", unit_id="spacedock", name="Space Dock I",
        count=1, hits_on=5, dice_per_unit=3, position=VEFUT, zone="space", deep=False,
    )
    space_cannon.defer_dock_shot(state, dock)
    grid = grid_from_state(state, registry)
    shooters = space_cannon.offense_shooters(state, grid, registry, "p1")
    assert not [s for s in shooters if s.base_type == "spacedock"]  # no abilities in space
    assert [(s.hits_on, s.dice_per_unit) for s in shooters if s.borrowed] == [(5, 3)]


def test_linkship_cannot_use_a_disabled_pds(registry: StaticDataRegistry) -> None:
    with rules_hooks.temporary_hooks():
        source = declare_rule_source("test_disable_ralnel")
        register(POINT_PDS_DISABLED, source, HookKind.PERMIT)(
            lambda _s, pid, ctx: pid == "p2" and ctx.get("victim") == "p1"
        )
        assert _linked(_cannon_state(1, pds=1), registry) == []


# ==================================================================== Last Dispatch (flagship)


def _retreated(state: GameState, ships: dict[str, int], kind: str = "retreat") -> GameState:
    work = state.clone()
    movement.fire_ships_moved(work, "p1", LODOR, VEFUT, ships, kind=kind)
    return work


@ruling("units:ralnel_flagship#1", "F_ral_nel/last-dispatch/1", "F_ral_nel/last-dispatch/2",
        "F_ral_nel/last-dispatch/3")
def test_last_dispatch_destroys_a_ship_without_sustain_damage(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    _ships(state, VEFUT, "p2", cruiser=1, dreadnought=1)
    state.systems[VEFUT].damaged_units = {"space": {"p2": {"dreadnought": 1}}}
    _ships(state, LODOR, "p1", flagship=1)
    work = _retreated(state, {"flagship": 1})
    values = _options(_inputs(work, _offers(work, "p1", "Last Dispatch")[0]), "ship")
    assert values == ["p2|cruiser"]  # a damaged dreadnought still has SUSTAIN DAMAGE
    done = _accept(work, "p1", "Last Dispatch", {"ship": "p2|cruiser"})
    assert done.systems[VEFUT].space_units["p2"] == {"dreadnought": 1}
    assert not _offers(_retreated(state, {"cruiser": 1}), "p1", "Last Dispatch")


@ruling("F_ral_nel/last-dispatch/2.1")
def test_last_dispatch_hits_a_unit_that_lost_sustain_damage(registry: StaticDataRegistry) -> None:
    state = _state()
    _ships(state, VEFUT, "p2", dreadnought=1)
    _ships(state, LODOR, "p1", flagship=1)
    with rules_hooks.temporary_hooks():
        source = declare_rule_source("test_publicize_ralnel")
        register(POINT_UNIT_SUSTAIN_LOST, source, HookKind.FORBID)(
            lambda _s, _pid, _ctx: {"dreadnought"}
        )
        work = _retreated(state, {"flagship": 1})
        assert _options(_inputs(work, _offers(work, "p1", "Last Dispatch")[0]), "ship") == [
            "p2|dreadnought"
        ]


@ruling("F_ral_nel/last-dispatch/4", "F_ral_nel/last-dispatch/4.1")
def test_skilled_retreat_is_not_a_retreat(registry: StaticDataRegistry) -> None:
    state = _state()
    state.active_system = VEFUT
    _ships(state, VEFUT, "p1", flagship=1)
    _ships(state, VEFUT, "p2", cruiser=1)
    work = state.clone()
    grid = grid_from_state(work, registry)
    retreat.retreat_in_place(work, grid, registry, VEFUT, "p1", LODOR, None, None,
                             destinations=[LODOR])
    assert work.systems[LODOR].space_units["p1"] == {"flagship": 1}
    assert not _offers(work, "p1", "Last Dispatch")  # Skilled Retreat moves this way


# ============================================================================== Alarum (mech)


def _round_end(state: GameState, planet: str = "mez", round_: int = 1) -> GameState:
    work = state.clone()
    triggers.fire(work, GameEvent.COMBAT_ROUND, Moment.END, ctx={
        "kind": "ground", "round": round_, "position": HOME, "planet": planet,
        "attacker": "p2", "defender": "p1", "phase": "combat", "sustained": {},
    })
    return work


@ruling("units:ralnel_mech#1", "F_ral_nel/alarum/1")
def test_alarum_brings_ground_forces_from_adjacent_systems(registry: StaticDataRegistry) -> None:
    state = _state()
    _ground(state, HOME, "mez", "p1", mech=1)
    _ground(state, HOME, "mez", "p2", owner=False, infantry=2)
    _ground(state, HOME, "rep", "p1", infantry=3)  # the active system itself: not a source
    _ground(state, TARMANN, "tarmann", "p1", infantry=2, mech=1)
    work = _round_end(state)
    values = _options(_inputs(work, _offers(work, "p1", "Alarum")[0]), "forces")
    assert {str(v).rsplit("|", 2)[0] for v in values} == {f"{TARMANN}|tarmann"}
    with pytest.raises(ValueError):
        _accept(work, "p1", "Alarum", {"forces": [
            f"{TARMANN}|tarmann|infantry|0", f"{TARMANN}|tarmann|infantry|1",
            f"{TARMANN}|tarmann|mech|0",
        ]})
    done = _accept(work, "p1", "Alarum", {"forces": [
        f"{TARMANN}|tarmann|infantry|0", f"{TARMANN}|tarmann|infantry|1",
    ]})
    assert done.systems[HOME].planet_units["mez"]["p1"] == {"mech": 1, "infantry": 2}
    assert not _offers(done, "p1", "Alarum")  # one Alarum, used this round


@ruling("F_ral_nel/alarum/2")
def test_alarum_moved_in_cannot_use_its_ability_this_round(registry: StaticDataRegistry) -> None:
    state = _state()
    _ground(state, HOME, "mez", "p1", mech=2)
    _ground(state, TARMANN, "tarmann", "p1", infantry=1, mech=1)
    work = _round_end(state)
    done = _accept(work, "p1", "Alarum", {"forces": [f"{TARMANN}|tarmann|mech|0"]})
    # The second Alarum that was there may still use its ability ...
    assert _offers(done, "p1", "Alarum")
    done = _accept(done, "p1", "Alarum", {"forces": [f"{TARMANN}|tarmann|infantry|0"]})
    # ... but the one that just arrived may not.
    assert not _offers(done, "p1", "Alarum")
    assert done.systems[HOME].planet_units["mez"]["p1"] == {"mech": 3, "infantry": 1}


def test_alarum_asks_x89_for_the_gravity_rift_losses(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: a rift loss asks the point; the force X-89 keeps still arrives (transfer follows).

    The roll is seeded, so the test looks for the first seed that removes at least one of the two
    infantry from the rift. Whatever the answer, the survivors are moved: the effect's own tail
    (the uses record, the note, the next offer) runs once, after the answer.
    """
    grid_state = None
    for seed in range(1, 80):
        state = _state()
        state.systems[TARMANN].system_id = "41"  # a gravity rift
        _ground(state, HOME, "mez", "p1", mech=1)
        _ground(state, TARMANN, "tarmann", "p1", infantry=2)
        state.players["p1"].technologies = ["x89c4"]
        state.rng_seed = seed
        grid = grid_from_state(state, pax_registry)
        with bound_registry(pax_registry):
            work = _round_end(state)
            done = _accept(work, "p1", "Alarum", {"forces": [
                f"{TARMANN}|tarmann|infantry|0", f"{TARMANN}|tarmann|infantry|1",
            ]})
            if not _offers(done, "p1", "X-89"):
                continue
            paused = done.pending_destruction
            assert paused is not None and paused.planet == "tarmann"
            gone = paused.losses[0].count
            offer = _offers(done, "p1", "X-89")[0]
            (form,) = _inputs(done, offer)
            assert form["min"] == form["max"] == -(-gone // 2)
            accepted = offers.accept(
                done, grid, pax_registry, "p1", offer.id,
                {"survivors": [o["value"] for o in form["options"]][:form["min"]]},
            )
            grid_state = accepted
            break
    assert grid_state is not None, "no seed produced a gravity rift loss"
    destroyed = gone - form["min"]  # the owner keeps every survivor the form granted
    left = grid_state.systems[TARMANN].planet_units["tarmann"].get("p1", {})
    assert left.get("infantry", 0) == destroyed
    assert grid_state.systems[HOME].planet_units["mez"]["p1"]["infantry"] == 2 - destroyed
    assert grid_state.systems[HOME].planet_units["mez"]["p1"]["mech"] == 1
    uses = active_effects.effects_for(grid_state, "p1", ralnel.ALARUM_USES)
    assert len(uses) == 1, "the uses record is written once, after the answer"
    assert uses[0].data["used"] == 1 and uses[0].data["arrived"] == 0
    assert not _offers(grid_state, "p1", "Alarum")  # the one mech has used its ability


@pytest.mark.parametrize("keep", [True, False])
def test_alarum_paused_by_x89_leaves_one_note_after_the_answer(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry, keep: bool
) -> None:
    """T-0926: Alarum writes its own note when it resumes; the shared rule adds no generic one,
    neither while X-89 waits nor after its owner used or declined it."""
    from src.core import offers

    def notes(state: GameState) -> list[str]:
        return [
            n["detail"] for n in state.ability_notes if n["component"] == f"units:{ralnel.MECH}"
        ]

    for seed in range(1, 80):
        state = _state()
        state.systems[TARMANN].system_id = "41"  # a gravity rift
        _ground(state, HOME, "mez", "p1", mech=1)
        _ground(state, TARMANN, "tarmann", "p1", infantry=2)
        state.players["p1"].technologies = ["x89c4"]
        state.rng_seed = seed
        grid = grid_from_state(state, pax_registry)
        with bound_registry(pax_registry):
            paused = _accept(_round_end(state), "p1", "Alarum", {"forces": [
                f"{TARMANN}|tarmann|infantry|0", f"{TARMANN}|tarmann|infantry|1",
            ]})
            if paused.pending_destruction is None:
                continue
            assert notes(paused) == []
            offer = _offers(paused, "p1", "X-89")[0]
            if keep:
                (form,) = _inputs(paused, offer)
                done = offers.accept(
                    paused, grid, pax_registry, "p1", offer.id,
                    {"survivors": [o["value"] for o in form["options"]][:form["min"]]},
                )
            else:
                done = offers.decline(paused, grid, pax_registry, "p1", offer.id)
        assert done.pending_destruction is None
        assert len(notes(done)) == 1 and notes(done)[0], "one note, the mech's own"
        return
    raise AssertionError("no seed produced a gravity rift loss")


def test_alarum_offers_itself_again_after_an_x89_answer(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: the uses record (and the next Alarum) wait for the answer - the context survives.

    Two mechs on the planet: after the first Alarum and the X-89 answer the second mech may still
    use its ability, so the offer comes back (``triggers.repeat_offer`` with the stored context).
    """
    from src.core import offers

    grid_state = None
    for seed in range(1, 80):
        state = _state()
        state.systems[TARMANN].system_id = "41"  # a gravity rift
        _ground(state, HOME, "mez", "p1", mech=2)
        _ground(state, TARMANN, "tarmann", "p1", infantry=2, mech=1)
        state.players["p1"].technologies = ["x89c4"]
        state.rng_seed = seed
        grid = grid_from_state(state, pax_registry)
        with bound_registry(pax_registry):
            work = _round_end(state)
            done = _accept(work, "p1", "Alarum", {"forces": [
                f"{TARMANN}|tarmann|infantry|0", f"{TARMANN}|tarmann|infantry|1",
            ]})
            if not _offers(done, "p1", "X-89"):
                continue
            offer = _offers(done, "p1", "X-89")[0]
            (form,) = _inputs(done, offer)
            grid_state = offers.accept(
                done, grid, pax_registry, "p1", offer.id,
                {"survivors": [o["value"] for o in form["options"]][:form["min"]]},
            )
            break
    assert grid_state is not None, "no seed produced a gravity rift loss"
    again = _offers(grid_state, "p1", "Alarum")
    assert again, "the second mech may still use Alarum after the answer"
    assert again[0].ctx.get("position") == HOME and again[0].ctx.get("planet") == "mez"


# ======================================================================= Kan Kip Rel (agent)


@ruling("leaders:ralnelagent#1", "leaders:ralnelagent#2", "F_ral_nel/kan-kip-rel/1",
        "F_ral_nel/kan-kip-rel/2")
def test_kan_kip_rel_gives_one_of_the_drawn_cards(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].private.action_cards = ["counterstroke"] * 6  # at the hand limit
    done = _effect("leaders:ralnelagent", state, registry, "p1", {})
    offer = _offers(done, "p1", "Kan Kip Rel")[0]
    assert offer.mandatory
    inputs = _inputs(done, offer)
    assert _options(inputs, "card") == CARDS[:2]  # never another card from the hand
    assert _options(inputs, "player") == ["p2"]
    with pytest.raises(ValueError, match="drew"):
        _accept(done, "p1", "Kan Kip Rel", {"card": "counterstroke", "player": "p2"})
    given = _accept(done, "p1", "Kan Kip Rel", {"card": CARDS[1], "player": "p2"})
    assert given.players["p2"].private.action_cards == [CARDS[1]]
    assert sorted(given.players["p1"].private.action_cards) == sorted(
        ["counterstroke"] * 6 + [CARDS[0]]
    )


def test_kan_kip_rel_offer_lapses_when_the_drawn_cards_are_gone(
    registry: StaticDataRegistry,
) -> None:
    """A mandatory give whose cards disappeared can not block the game for ever.

    A later effect may take the drawn cards away (the hand-limit discard is blocked first - see
    ``test_hand_limit``); if it still happens, ``step_settle`` drops the offer instead of leaving
    a required choice with an empty card form (fuzz siege seed 427).
    """
    state = _state()
    state.players["p1"].private.action_cards = ["counterstroke"] * 6
    done = _effect("leaders:ralnelagent", state, registry, "p1", {})
    offer = _offers(done, "p1", "Kan Kip Rel")[0]
    hand = done.players["p1"].private.action_cards
    drawn = [card for card in hand if card in CARDS[:2]]
    assert drawn
    done.players["p1"].private.action_cards = [c for c in hand if c not in drawn]

    settled = step_settle.settle_step(done, registry, 0.0, "discard_excess")

    assert all(o.id != offer.id for o in settled.pending_offers)


def test_kan_kip_rel_receiver_named_up_front(registry: StaticDataRegistry) -> None:
    """A cooperative deal (RULES.md 54.15) names the receiver when the agent is used."""
    state = _state(other="sol")
    assert _options(_inputs_of("leaders:ralnelagent", state, registry, "p1"), "player") == [
        "later", "p2",
    ]
    done = _effect("leaders:ralnelagent", state, registry, "p1", {"player": "p2"})
    inputs = _inputs(done, _offers(done, "p1", "Kan Kip Rel")[0])
    assert _options(inputs, "player") == ["p2"]
    with pytest.raises(ValueError):
        _effect("leaders:ralnelagent", state, registry, "p1", {"player": "p1"})


@ruling("F_ral_nel/kan-kip-rel/3")
def test_kan_kip_rel_used_by_the_yssaril(registry: StaticDataRegistry) -> None:
    state = _state(other="yssaril")
    done = _effect("leaders:ralnelagent", state, registry, "p2", {})
    assert len(done.players["p2"].private.action_cards) == 3  # Scheming: 1 additional card
    inputs = _inputs(done, _offers(done, "p2", "Kan Kip Rel")[0])
    assert sorted(_options(inputs, "card")) == sorted(CARDS[:3])


# ==================================================================== Watchful Ojz (commander)


def _passed_last(state: GameState) -> GameState:
    state.players["p2"].passed = True
    state.players["p1"].exhausted_strategy_cards = [4]
    return turn_flow.pass_turn(state, "p1")


@ruling("leaders:ralnelcommander#unlock")
def test_ojz_unlocks_for_the_last_player_to_pass(registry: StaticDataRegistry) -> None:
    done = _passed_last(_state())
    assert leaders.state_of(done, registry, "p1", "ralnelcommander") == leaders.UNLOCKED
    first = _state()
    first.players["p1"].exhausted_strategy_cards = [4]
    first = turn_flow.pass_turn(first, "p1")  # p2 still in the round
    assert leaders.state_of(first, registry, "p1", "ralnelcommander") == leaders.LOCKED


def _declared(state: GameState) -> GameState:
    work = state.clone()
    triggers.fire(work, GameEvent.RETREAT_DECLARED, Moment.AFTER, subject="p1",
                  ctx={"player": "p1", "position": VEFUT})
    return work


@ruling("leaders:ralnelcommander#1", "leaders:ralnelcommander#2", "F_ral_nel/watchful-ojz/2")
def test_watchful_ojz_retreats_two_ships_at_once(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].leader_states = {"ralnelcommander": "unlocked"}
    _ships(state, VEFUT, "p1", cruiser=2, carrier=1)
    _ships(state, VEFUT, "p2", dreadnought=2)
    _ships(state, MECATOL, "p2", cruiser=1)  # another player's ships: not a destination
    _ground(state, TARMANN, "tarmann", "p2", infantry=2)  # their planet is allowed
    work = _declared(state)
    inputs = _inputs(work, _offers(work, "p1", "Watchful Ojz")[0])
    targets = {str(v).split(">")[1] for v in _options(inputs, "moves")}
    assert TARMANN in targets and LODOR in targets and MECATOL not in targets
    with pytest.raises(ValueError, match="one adjacent system"):
        _accept(work, "p1", "Watchful Ojz", {"moves": [
            f"{VEFUT}|cruiser|0>{TARMANN}", f"{VEFUT}|cruiser|1>{LODOR}",
        ]})
    tokens = work.players["p1"].cc_reinf
    done = _accept(work, "p1", "Watchful Ojz", {"moves": [
        f"{VEFUT}|cruiser|0>{TARMANN}", f"{VEFUT}|cruiser|1>{TARMANN}",
    ]})
    assert done.systems[TARMANN].space_units["p1"] == {"cruiser": 2}
    assert done.systems[VEFUT].space_units["p1"] == {"carrier": 1}
    assert "p1" in done.systems[TARMANN].command_tokens
    assert done.players["p1"].cc_reinf == tokens - 1


@ruling("F_ral_nel/watchful-ojz/1", "F_ral_nel/watchful-ojz/3")
def test_watchful_ojz_needs_a_declared_retreat(registry: StaticDataRegistry) -> None:
    """Offered by the retreat announcement itself (before any Intercept window) - and a retreat
    can only be announced with an eligible system (``battle.announce_retreat``)."""
    state = _state()
    state.players["p1"].leader_states = {"ralnelcommander": "unlocked"}
    state.active_system = VEFUT
    _ships(state, VEFUT, "p1", cruiser=1)
    _ships(state, VEFUT, "p2", cruiser=1)
    grid = grid_from_state(state, registry)
    assert not retreat.retreat_destinations(state, grid, VEFUT, "p1")  # nowhere to retreat
    assert _offers(_declared(state), "p1", "Watchful Ojz")  # the hook itself is the "when"


# ====================================================== Director Nel (hero, Signal Intrusion)


@ruling("leaders:ralnelhero#1", "leaders:ralnelhero#2", "F_ral_nel/director-nel-signal-intrusion/1",
        "F_ral_nel/director-nel-signal-intrusion/2")
def test_signal_intrusion_unpasses_the_ral_nel(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].leader_states = {"ralnelhero": "unlocked"}
    work = _passed_last(state)  # the Ral Nel themself passed last
    tokens = (work.players["p1"].tactical_cc, work.players["p1"].fleet_cc)
    done = _accept(work, "p1", "Director Nel", {"pools": ["tactical", "fleet"]})
    p1 = done.players["p1"]
    assert not p1.passed and p1.leader_states["ralnelhero"] == "purged"
    assert (p1.tactical_cc, p1.fleet_cc) == (tokens[0] + 1, tokens[1] + 1)
    assert p1.private.action_cards == [CARDS[0]]
    after = turn_flow.end_turn(done, "p1", registry=registry)
    assert after.active_player_id == "p1"  # the Ral Nel takes more turns


@ruling("leaders:ralnelhero#unlock")
def test_director_nel_unlocks_with_three_scored_objectives(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].scored_secrets = ["cl", "ce"]
    leaders.refresh_unlocks(state, registry)
    assert leaders.state_of(state, registry, "p1", "ralnelhero") == leaders.LOCKED
    state.players["p1"].scored_secrets = ["cl", "ce", "pe"]
    leaders.refresh_unlocks(state, registry)
    assert leaders.state_of(state, registry, "p1", "ralnelhero") == leaders.UNLOCKED


@ruling("F_ral_nel/director-nel-signal-intrusion/3", "F_ral_nel/director-nel-signal-intrusion/4",
        "C_objectives/prove-endurance/2")
def test_prove_endurance_after_unpassing(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].leader_states = {"ralnelhero": "unlocked"}
    state.players["p1"].private.secret_objectives = ["pe"]
    state.players["p2"].private.secret_objectives = ["pe"]
    state.players["p2"].exhausted_strategy_cards = [2]
    state.players["p1"].passed = True
    state.active_player_id = "p2"
    work = turn_flow.pass_turn(state, "p2")  # p2 passes last: they may score it ...
    assert [c.objective for c in work.players["p2"].private.claimable_objectives] == ["pe"]
    done = _accept(work, "p1", "Director Nel", {"pools": ["tactical", "tactical"]})
    assert not done.players["p1"].passed  # ... and the hero still resolves
    done.active_player_id = "p1"
    done.players["p1"].took_action_this_turn = False
    done.players["p1"].exhausted_strategy_cards = [4]
    again = turn_flow.pass_turn(done, "p1")  # the Ral Nel passes last again
    assert [c.objective for c in again.players["p1"].private.claimable_objectives] == ["pe"]


# =================================================================== Nano-Link Permit (PN)


def _nanolink_state() -> GameState:
    state = _state()
    state.active_player_id = "p2"
    state.active_system = VEFUT
    _ground(state, VEFUT, "vefutii", "p2", infantry=1)
    _ground(state, LODOR, "lodor", "p2", pds=1)
    _ships(state, LODOR, "p2", spacedock=1)
    _ground(state, TARMANN, "tarmann", "p2", pds=1)
    state.systems[TARMANN].command_tokens = ["p2"]
    state.players["p2"].private.promissory_notes = ["nanolink"]
    return state


@ruling("promissory_notes:nanolink#1", "promissory_notes:nanolink#2",
        "F_ral_nel/nanolink-permit/1", "F_ral_nel/nanolink-permit/2")
def test_nano_link_moves_structures_onto_the_active_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _nanolink_state()
    window = OpenWindow(GameEvent.SYSTEM_ACTIVATED, Moment.AFTER,
                        {"player": "p2", "position": VEFUT})
    condition = ralnel._nanolink_condition
    assert condition(state, registry, "p2", window) is None
    values = _options(_inputs_of("promissory_notes:nanolink", state, registry, "p2"),
                      "structures")
    assert {str(v).split("|")[0] for v in values} == {LODOR}  # Tar'mann holds my token
    done = _effect("promissory_notes:nanolink", state, registry, "p2", {"structures": [
        f"{LODOR}|lodor|pds|0>vefutii", f"{LODOR}|space|spacedock|0>vefutii",
    ]})
    assert done.systems[VEFUT].planet_units["vefutii"]["p2"] == {
        "infantry": 1, "pds": 1, "spacedock": 1,
    }
    # They can use their abilities in this tactical action (ruling 1).
    assert space_cannon.zone_shooters(done, registry, "p2", VEFUT, "vefutii")


# ================================================================= Data Skimmer (breakthrough)


def _skimmer() -> GameState:
    state = _state()
    state.players["p1"].breakthrough_unlocked = True
    state.players["p2"].private.action_cards = ["abs", "blitz", "bunker"]
    state.players["p1"].private.action_cards = ["assassin"]
    return state


@ruling("breakthroughs:ralnelbt#1", "F_ral_nel/data-skimmer/1", "F_ral_nel/data-skimmer/2",
        "F_ral_nel/data-skimmer/3")
def test_data_skimmer_takes_other_players_discards(registry: StaticDataRegistry) -> None:
    state = _skimmer()
    card_draw.discard_specific_action_cards(state, "p2", ["abs"])  # played / any discard
    card_draw.discard_chosen_action_cards(state, "p2", ["blitz"])  # hand limit, objectives
    card_draw.discard_specific_action_cards(state, "p1", ["assassin"])  # the Ral Nel's own
    assert state.players["p1"].skimmed_action_cards == ["abs", "blitz"]
    assert state.decks.action_card_discard == ["assassin"]  # not in the discard pile
    state.players["p1"].passed = True  # "if you have not passed"
    card_draw.discard_specific_action_cards(state, "p2", ["bunker"])
    assert state.decks.action_card_discard == ["assassin", "bunker"]
    status = _skimmer()
    status.phase = Phase.STATUS  # only during the action phase
    card_draw.discard_specific_action_cards(status, "p2", ["abs"])
    assert status.decks.action_card_discard == ["abs"]


@ruling("breakthroughs:ralnelbt#2")
def test_data_skimmer_when_passing(registry: StaticDataRegistry) -> None:
    state = _skimmer()
    state.players["p1"].skimmed_action_cards = ["abs", "blitz"]
    state.players["p1"].exhausted_strategy_cards = [4]
    work = turn_flow.pass_turn(state, "p1")
    offer = _offers(work, "p1", "Data Skimmer")[0]
    assert offer.mandatory and _options(_inputs(work, offer), "card") == ["abs", "blitz"]
    done = _accept(work, "p1", "Data Skimmer", {"card": "blitz"})
    assert done.players["p1"].private.action_cards == ["assassin", "blitz"]
    assert done.players["p1"].skimmed_action_cards == []
    assert done.decks.action_card_discard == ["abs"]


@ruling("F_ral_nel/data-skimmer/4")
def test_data_skimmer_cards_discarded_on_elimination(registry: StaticDataRegistry) -> None:
    state = _skimmer()
    state.players["p1"].skimmed_action_cards = ["abs", "blitz"]
    elimination.eliminate(state, registry, "p1")
    assert {"abs", "blitz"} <= set(state.decks.action_card_discard)
