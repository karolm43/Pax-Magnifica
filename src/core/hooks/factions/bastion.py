"""The Last Bastion - every faction component (RULES.md 62.27).

Texts in docstrings are quotes from the assets (``catalog.faction_bundle("bastion")``, units
``bastion_flagship`` / ``bastion_mech`` / ``bastion_spacedock`` / ``bastion_spacedock2``,
breakthrough ``bastionbt``). Rulings: ``docs/rules_tirules/F_bastion.md`` (cross-checked:
``R_bombardment``, ``R_exploration``, ``C_technology``, ``F_nekro``, ``F_empyrean``).

Engine points used/added: galvanize tokens (``core/galvanize``, MODIFY ``galvanize.tokens``; the
extra die is read by combat / AFB / SPACE CANNON / BOMBARDMENT groups), ``bombardment.cancel_hits``
and round-start hits (``battle.add_round_start_hits``, ``combat_bombardment.fixed_roll``) for
Proxima Targeting VI, ``planet.resource_bonus`` (Helios), ``action_cards.sabotage_immune`` and
``technology.assimilator_protected`` (Nip and Tuck), ``control.set_planet_control(exhausted=)`` and
``triggers.allow_before_exploration`` (Liberate), the end-of-combat reaction window (Raise the
Standard). No "Auto" anywhere (user decision 2026-11-27).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    battle,
    board_graph,
    capacity,
    combat_bombardment,
    cooperative,
    destruction,
    exhaust,
    faction_components,
    fleet_pool,
    galvanize,
    leaders,
    limits,
    planet_stats,
    promissory_play,
    rules_hooks,
    ship_roles,
    triggers,
    unit_abilities,
    unit_ops,
    unit_states,
    variants,
)
from src.core import offer_inputs as oi
from src.core.combat import resolve_unit_variant
from src.core.dice import DIE_SIDES, next_rng, record_table_roll
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import CombatStep, GameState, WindowType
from src.core.reaction_cards import OpenWindow
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_ACTION_CARD_SABOTAGE_IMMUNE,
    POINT_BOMBARDMENT_CANCEL_HITS,
    POINT_COMBAT_ROLL_MODIFIER,
    POINT_GALVANIZE_TOKENS,
    POINT_HOME_TREATED_PLANETS,
    POINT_PLANET_RESOURCE_BONUS,
    POINT_TECHNOLOGY_ASSIMILATOR_PROTECTED,
    SOURCE_BREAKTHROUGH,
    SOURCE_FACTION,
    SOURCE_LEADER,
    SOURCE_TECHNOLOGY,
    SOURCE_UNIT,
    HookKind,
    HookSource,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.state_grid import grid_from_state
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

FACTION = "bastion"
LIBERATE = "liberate"
GALVANIZE = "galvanize"
PHOENIX = "phoenixstandard"
PROXIMA = "proxima"
HELIOS2 = "helios2"
AGENT = "bastionagent"
COMMANDER = "bastioncommander"
HERO = "bastionhero"
RAISE = "raisethestandard"
FLAGSHIP = "bastion_flagship"
MECH = "bastion_mech"
DOCK = "bastion_spacedock"
BREAKTHROUGH = "bastionbt"

LIBERATE_LATER = f"abilities:{LIBERATE}:after_explore"  # effect data: planet, position
APOLLO_AREAS = f"leaders:{HERO}"  # KeyMoment areas (``bastion_apollo``)
ICON_RALLY = f"breakthroughs:{BREAKTHROUGH}:rally"  # board FX: from / to systems
_NOW, _LATER = "now", "after_explore"
_SPACE = "space"
_DAMAGED = "damaged"
_INFANTRY = "infantry"
_GROUND = ("infantry", "mech")
_COMMANDER_GALVANIZED = 3  # "There are 3 galvanized units on the game board"
_VALIANCE_INFANTRY = 3  # "galvanize up to 3 of your infantry"
_PROXIMA_HITS_ON, _PROXIMA_DICE = 8, 3  # "BOMBARDMENT 8 (x3)"
_HELIOS = {DOCK: 1, HELIOS2: 2}  # "The resource value of this planet is increased by 1 / 2"


def _registry() -> StaticDataRegistry:
    registry: StaticDataRegistry | None = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data is not loaded.")
    return registry


def _planet(planet: str) -> str:
    found = _registry().planets.get(planet)
    return found.name if found is not None else planet


def _adopt(dst: GameState, src: GameState) -> None:
    dst.adopt(src)


def _where(zone: str) -> str:
    return "space" if zone == _SPACE else _planet(zone)


def unit_options(
    state: GameState, owner: str, position: str, units: list[tuple[str, str, int]]
) -> list[dict[str, Any]]:
    """Unit chips ``position|zone|type`` (unit sprite + place, no "X #n" list); a damaged unit is
    its own chip (``...|damaged``) - the player chooses which of the identical units it is."""
    registry = _registry()
    options: list[dict[str, Any]] = []
    for zone, base_type, _free in units:
        states = unit_states.read(state.systems.get(position), zone, owner, base_type)
        name = f"{unit_name(state, registry, owner, base_type)} - {_where(zone)}"
        meta = oi.unit_at(state, owner, base_type, position=position,
                          planet=None if zone == _SPACE else zone)
        value = f"{position}|{zone}|{base_type}"
        if states.plain:
            options.append(oi.option(
                value, name, meta={**meta, "damaged": False, "galvanized": False}))
        if states.damaged:
            options.append(oi.option(
                f"{value}|{_DAMAGED}", f"{name} (damaged)",
                meta={**meta, "damaged": True, "galvanized": False}))
    return options


def _parse_unit(value: Any) -> tuple[str, str, str, bool]:
    parts = str(value or "").split("|")
    if len(parts) not in (3, 4) or (len(parts) == 4 and parts[3] != _DAMAGED):
        raise ValueError("Choose a unit.")
    return parts[0], parts[1], parts[2], len(parts) == 4


def _galvanize_chosen(
    state: GameState, owner: str, value: Any, allowed: list[tuple[str, str, int]], position: str,
) -> tuple[str, str]:
    where, zone, base_type, damaged = _parse_unit(value)
    if where != position or not any(z == zone and bt == base_type for z, bt, _ in allowed):
        raise ValueError("Choose one of the units that can be galvanized.")
    states = unit_states.read(state.systems.get(position), zone, owner, base_type)
    if not (states.damaged if damaged else states.plain):
        raise ValueError("Choose one of the units that can be galvanized.")
    galvanize.galvanize(state, position, zone, owner, base_type, damaged=damaged)
    return zone, base_type


# ========================================================================== Galvanize (ability)


@register(POINT_GALVANIZE_TOKENS, HookSource(SOURCE_FACTION, FACTION), HookKind.MODIFY,
          covers=f"abilities:{GALVANIZE}")
def galvanize_tokens(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
    """Galvanize: When a game effect instructs a player to galvanize a unit: They place a galvanize
    token beneath it if it does not have one. Galvanized units roll 1 additional die for combat
    rolls and unit abilities.

    The tokens come from the Bastion's reinforcements (F_bastion galvanize/1); placing, moving and
    the extra die are the central ``core/galvanize`` (they outlive the Bastion - galvanize/4)."""
    return galvanize.SUPPLY


# =========================================================================== Liberate (ability)


def _explorable_now(state: GameState, ctx: Mapping[str, Any]) -> bool:
    """The planet was uncontrolled, so it is (or is about to be) explored (liberate/1)."""
    from src.core import exploration  # local: exploration -> hooks

    planet = str(ctx.get("planet") or "")
    return ctx.get("previous") is None and bool(ctx.get("position")) and exploration.explorable(
        _registry(), planet, state
    )


def liberate_inputs(
    state: GameState, _registry_: Any, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Before / after exploring - only when the planet is explored (liberate/1); manual."""
    if not _explorable_now(state, ctx):
        return []
    planet = _planet(str(ctx.get("planet")))
    return [oi.choice("order", f"Liberate {planet}", [
        oi.option(_NOW, "Resolve Liberate now (before exploring)"),
        oi.option(_LATER, "Resolve Liberate after exploring the planet"),
    ], always=True)]


def resolve_liberate(state: GameState, player_id: str, position: str, planet: str) -> None:
    """Ready the planet if it contains a number of your infantry equal to or greater than that
    planet's resource value; otherwise, place 1 infantry on that planet. Current values (Helios,
    exploration attachments - liberate/1.1); mechs do not count (liberate/2)."""
    system = state.systems.get(position)
    player = state.players.get(player_id)
    if system is None or player is None or system.planet_owners.get(planet) != player_id:
        return  # control already lost again
    infantry = unit_ops.count_in_zone(system, planet, player_id, _INFANTRY)
    resources = planet_stats.resources_of(state, _registry(), planet)
    if infantry >= resources:
        if planet in player.exhausted_planets:
            exhaust.ready_planets(state, player_id, [planet])
        ability_notes.note(
            state, player_id, f"abilities:{LIBERATE}",
            f"readies {_planet(planet)} ({infantry} infantry, {resources} resources)",
            position=position, planet=planet, units={},
        )
        return
    unit_ops.place_units(state, system, planet, player_id, _INFANTRY, 1, UnitCause.PLACED)
    ability_notes.note(state, player_id, f"abilities:{LIBERATE}",
                       f"places 1 infantry on {_planet(planet)}", position=position,
                       planet=planet, units={_INFANTRY: 1})


def _gained_on_board(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(ctx.get("position"))


@on_event(
    GameEvent.PLANET_CONTROL_GAINED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
    decide=True, condition=_gained_on_board, inputs=liberate_inputs,
    covers=f"abilities:{LIBERATE}", label="Liberate",
)
def liberate(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Liberate: When you gain control of a planet: Ready that planet if it contains a number of
    your infantry equal to or greater than that planet's resource value; otherwise, place 1
    infantry on that planet.

    A planet that is explored: the player picks before / after exploring (F_bastion liberate/1).
    "After" waits for the exploration (``PLANET_EXPLORED``); a planet that is not being explored
    after all resolves at once."""
    from src.core import exploration  # local: exploration -> hooks

    planet, position = str(ctx.get("planet")), str(ctx.get("position"))
    order = str((ctx.get("params") or {}).get("order") or _NOW)
    ex = state.exploration
    exploring = ex is not None and ex.player_id == player_id and (
        planet in ex.queue or planet in ex.pending_gain
        or (ex.current is not None and ex.current.planet == planet)
    )
    if order == _LATER and (exploring or exploration.explorable(_registry(), planet, state)):
        active_effects.add_effect(
            state, LIBERATE_LATER, Duration.TURN, owner=player_id,
            data={"planet": planet, "position": position, "silent": True,
                  triggers.NOTED_LATER: f"abilities:{LIBERATE}"},
        )
        return
    resolve_liberate(state, player_id, position, planet)


triggers.allow_before_exploration(f"abilities:{LIBERATE}")


def _liberate_waiting(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return any(
        e.key == LIBERATE_LATER and e.owner == player_id
        and e.data.get("planet") == ctx.get("planet")
        for e in state.active_effects
    )


@on_event(
    GameEvent.PLANET_EXPLORED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
    condition=_liberate_waiting, covers=f"abilities:{LIBERATE}", label="Liberate (after exploring)",
)
def liberate_after_explore(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Liberate resolved after exploring the planet - with the new values (liberate/1.1)."""
    planet = str(ctx.get("planet"))
    for effect in [e for e in state.active_effects
                   if e.key == LIBERATE_LATER and e.owner == player_id
                   and e.data.get("planet") == planet]:
        active_effects.remove_effect(state, effect.id)
        resolve_liberate(state, player_id, str(effect.data.get("position")), planet)


# =========================================== Phoenix Standard (ability) / Raise the Standard (PN)


def _combat_zone(kind: str, planet: str) -> str:
    return _SPACE if kind == _SPACE else planet


def participants(state: GameState, player_id: str) -> tuple[str, list[tuple[str, str, int]]]:
    """``(position, [(zone, type, units without a token)])`` of the player's units that
    participated in the finished combat and are still there. The battle engine says who fights
    (``battle.side_units``), so a PDS or space dock on the planet did not participate, while e.g.
    a Hel-Titan did."""
    combat = state.active_combat
    if combat is None or player_id not in (combat.attacker, combat.defender):
        return "", []
    registry = _registry()
    grid = board_graph.bound_grid() or grid_from_state(state, registry)
    zone = _combat_zone(combat.kind, combat.planet or "")
    fought = {
        (z, unit.base_type)
        for unit in battle.side_units(state, grid, registry, player_id) if not unit.shield
        for z in ([z for z, _ in unit.zones] or [unit.zone or zone])
    }
    found = [
        (z, bt, n) for z, bt, n in galvanize.groups(state, combat.position, player_id)
        if (z, bt) in fought
    ]
    return combat.position, found


def _phoenix_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        player_id in (ctx.get("attacker"), ctx.get("defender"))
        and galvanize.supply_left(state) > 0
        and bool(participants(state, player_id)[1])
    )


def phoenix_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    position, units = participants(state, decider)
    return [oi.choice("unit", "Unit to galvanize", unit_options(state, decider, position, units))]


@on_event(
    GameEvent.COMBAT, Moment.END, HookSource(SOURCE_FACTION, FACTION), optional=True,
    condition=_phoenix_ready, inputs=phoenix_inputs, covers=f"abilities:{PHOENIX}",
    label="Phoenix Standard: galvanize a unit",
)
def phoenix_standard(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Phoenix Standard: At the end of combat: You may galvanize 1 of your units that
    participated."""
    position, units = participants(state, player_id)
    if not units:
        raise ValueError("None of your units that participated can be galvanized.")
    _galvanize_chosen(state, player_id, (ctx.get("params") or {}).get("unit"), units, position)


promissory_play.any_subject(RAISE)


@promissory_play.condition(RAISE)
def _raise_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> str | None:
    if galvanize.supply_left(state) <= 0:
        return "There are no galvanize tokens left in the Last Bastion's reinforcements."
    if not participants(state, player_id)[1]:
        return "None of your units that participated in this combat can be galvanized."
    return None


@register_effect_inputs(f"promissory_notes:{RAISE}")
def raise_inputs(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    position, units = participants(state, player_id)
    return [oi.choice("unit", "Unit to galvanize", unit_options(state, player_id, position, units))]


@register_effect(f"promissory_notes:{RAISE}")
def raise_the_standard(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Raise the Standard: At the end of a combat: Galvanize 1 of your units that participated.
    Then, return this card to the Last Bastion player (``promissory_play`` returns it)."""
    position, units = participants(state, player_id)
    if not units:
        raise ValueError("None of your units that participated can be galvanized.")
    _galvanize_chosen(state, player_id, params.get("unit"), units, position)


# ================================================================ Proxima Targeting VI (tech)


def _proxima_cancels(state: GameState, player_id: str, planet: str, position: str) -> int:
    """Galvanized units of the player present on the planet: in an ongoing combat there only the
    ones participating (ground forces - F_bastion galvanize/3)."""
    system = state.systems.get(position)
    if system is None:
        return 0
    combat = state.active_combat
    fighting = combat is not None and combat.position == position and combat.planet == planet
    units = system.planet_units.get(planet, {}).get(player_id, {})
    return sum(
        galvanize.count(system, planet, player_id, bt) for bt in units
        if not fighting or bt in _GROUND
    )


@register(POINT_BOMBARDMENT_CANCEL_HITS, HookSource(SOURCE_TECHNOLOGY, PROXIMA), HookKind.MODIFY,
          covers=f"technologies:{PROXIMA}")
def proxima_cancel(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """Proxima Targeting VI: Cancel 1 hit produced by BOMBARDMENT rolls made against your ground
    forces for each of your galvanized units present (after X-89 doubles them - ruling 1; only
    the owner of the technology cancels - ruling 4)."""
    return _proxima_cancels(state, player_id, str(ctx.get("planet")), str(ctx.get("position")))


def _opponent(state: GameState, player_id: str) -> str:
    combat = state.active_combat
    if combat is None:
        return ""
    return combat.defender if combat.attacker == player_id else combat.attacker


def _own_ground(state: GameState, player_id: str) -> int:
    combat = state.active_combat
    if combat is None or not combat.planet:
        return 0
    system = state.systems.get(combat.position)
    units = system.planet_units.get(combat.planet, {}).get(player_id, {}) if system else {}
    return sum(n for bt, n in units.items() if bt in _GROUND)


def _combat_position(state: GameState) -> str | None:
    return state.active_combat.position if state.active_combat is not None else None


def _proxima_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("kind") == "ground"
        and player_id in (ctx.get("attacker"), ctx.get("defender"))
        and combat_bombardment.ground_combat(state) is not None
        # Quietus: an effect that uses BOMBARDMENT is shut down too (R_abilities notes/12.1).
        and not unit_abilities.lost(state, player_id, _combat_position(state))
        and combat_bombardment.target_open(state, _registry(), player_id)
    )


@on_event(
    GameEvent.COMBAT_ROUND, Moment.START, HookSource(SOURCE_TECHNOLOGY, PROXIMA), optional=True,
    condition=_proxima_ready, covers=f"technologies:{PROXIMA}",
    label="Proxima Targeting VI: BOMBARDMENT 8 (x3)",
)
def proxima_targeting(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Proxima Targeting VI: At the start of a round of ground combat you may resolve BOMBARDMENT
    8 (x3) against your opponent's ground forces; if you do, make an identical roll against your
    own ground forces.

    Bombardment extra dice (Plasma Scoring, Argent commander - ruling 2) join both rolls
    ("identical"); the hits are assigned before the round's Roll Dice step (RULES.md 62.27)."""
    if not _proxima_ready(state, player_id, {"kind": "ground", "attacker": player_id}):
        raise ValueError("The planet cannot be bombarded now.")
    opponent = _opponent(state, player_id)
    sources = combat_bombardment.extra_sources(state, player_id)
    dice = _PROXIMA_DICE + sum(extra.dice for extra in sources)
    label = "Proxima Targeting VI"
    hits = combat_bombardment.fixed_roll(
        state, player_id, opponent, _PROXIMA_HITS_ON, dice, label=label
    )
    battle.add_round_start_hits(state, opponent, hits)
    if _own_ground(state, player_id):
        own = combat_bombardment.fixed_roll(
            state, player_id, player_id, _PROXIMA_HITS_ON, dice, label=f"{label} (own forces)"
        )
        battle.add_round_start_hits(state, player_id, own)
    ability_notes.note(
        state, player_id, f"technologies:{PROXIMA}", f"{hits} bombardment hits",
        position=_combat_position(state), victim=opponent,
    )


# ======================================================== 4X41C "Helios" V1 / V2 (space dock)


def _helios_bonus(state: GameState, player_id: str, ctx: Mapping[str, Any], level: int) -> int:
    planet = str(ctx.get("planet") or "")
    for system in state.systems.values():
        if system.planet_owners.get(planet) != player_id:
            continue
        has_dock = system.planet_units.get(planet, {}).get(player_id, {}).get("spacedock", 0) > 0
        return level if has_dock else 0
    return 0


@register(POINT_PLANET_RESOURCE_BONUS, HookSource(SOURCE_UNIT, DOCK), HookKind.MODIFY,
          covers=f"units:{DOCK}")
def helios_one(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """4X41C "Helios" V1: This unit's PRODUCTION value is equal to 2 more than the resource value of
    this planet. The resource value of this planet is increased by 1. Up to 3 fighters in this
    system do not count against your ships' capacity. (PRODUCTION / capacity from the data; V2
    replaces V1 - the bonuses do not stack, helios 1.)"""
    if HELIOS2 in state.players[player_id].technologies:
        return 0
    return _helios_bonus(state, player_id, ctx, _HELIOS[DOCK])


def helios_two(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """4X41C "Helios" V2: the resource value of this planet is increased by 2.

    PRODUCTION and capacity come from the unit data: +4 / 3 fighters official, +5 / 4 fighters
    PAX (the PAX card text, R67 §67.8).
    """
    return _helios_bonus(state, player_id, ctx, _HELIOS[HELIOS2])


for _helios_variant in (None, variants.BLACK_SPECTRUM):
    register(POINT_PLANET_RESOURCE_BONUS, HookSource(SOURCE_TECHNOLOGY, HELIOS2),
             HookKind.MODIFY, covers=f"technologies:{HELIOS2}",
             variant=_helios_variant)(helios_two)


@register(POINT_HOME_TREATED_PLANETS, HookSource(SOURCE_TECHNOLOGY, HELIOS2), HookKind.FORBID,
          covers=f"technologies:{HELIOS2}", variant=variants.BLACK_SPECTRUM)
def helios_two_home(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> set[str]:
    """4X41C "Helios" V2 PAX: this space dock and this planet count as the owner's home."""
    return board_graph.dock_home_planets(state, _registry(), player_id)


rules_hooks.declare_data_driven("units:bastion_spacedock2", variant=variants.BLACK_SPECTRUM)


# =========================================================================== The Egeiro (flagship)


def liberated_systems(state: GameState, player_id: str) -> int:
    """Non-home systems that contain a planet the player controls (each once - egeiro 1, 2)."""
    homes = {
        pos for positions in board_graph.home_positions_by_player(state, _registry()).values()
        for pos in positions
    }
    return sum(
        1 for position, system in state.systems.items()
        if position not in homes and player_id in system.planet_owners.values()
    )


@register(POINT_COMBAT_ROLL_MODIFIER, HookSource(SOURCE_UNIT, FLAGSHIP), HookKind.MODIFY,
          covers=f"units:{FLAGSHIP}")
def the_egeiro(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """The Egeiro: Apply +1 to the result of each of this unit's combat rolls for each non-home
    system that contains a planet you control."""
    if ctx.get("base_type") != "flagship":
        return 0
    return liberated_systems(state, player_id)


# ======================================================================= A3 Valiance (mech)


def _valiance_zones(state: GameState, player_id: str, position: str) -> list[tuple[str, int]]:
    return [
        (zone, free) for zone, bt, free in galvanize.groups(state, position, player_id)
        if bt == _INFANTRY
    ]


def _valiance_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id
        and ctx.get("base_type") == "mech"
        and int(ctx.get("galvanized") or 0) > 0
        and galvanize.supply_left(state) > 0
        and bool(_valiance_zones(state, player_id, str(ctx.get("position"))))
    )


def _valiance_cap(state: GameState) -> int:
    return min(_VALIANCE_INFANTRY, galvanize.supply_left(state))


def valiance_inputs(
    state: GameState, _registry_: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Infantry to galvanize per zone (up to 3 in total) - manual numbers."""
    cap = _valiance_cap(state)
    return [
        oi.number(f"infantry:{zone}", f"Infantry to galvanize - {_where(zone)}", 0,
                  min(free, cap), f"Up to {cap} in total.")
        for zone, free in _valiance_zones(state, decider, str(ctx.get("position")))
    ]


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, HookSource(SOURCE_UNIT, MECH),
    decide=True, condition=_valiance_ready, inputs=valiance_inputs, covers=f"units:{MECH}",
    label="A3 Valiance: galvanize infantry",
)
def a3_valiance(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """A3 Valiance: When this unit is destroyed, if it was galvanized, galvanize up to 3 of your
    infantry in its system."""
    position = str(ctx.get("position"))
    params = ctx.get("params") or {}
    zones = dict(_valiance_zones(state, player_id, position))
    picks = {zone: int(params.get(f"infantry:{zone}") or 0) for zone in zones}
    if any(n < 0 or n > zones[z] for z, n in picks.items()) or sum(picks.values()) > (
        _valiance_cap(state)
    ):
        raise ValueError(f"Galvanize up to {_valiance_cap(state)} of your infantry in the system.")
    for zone, n in sorted(picks.items()):
        if n:
            galvanize.galvanize(state, position, zone, player_id, _INFANTRY, n)


# ========================================================================= Dame Briar (agent)


def _briar_units(state: GameState, ctx: Mapping[str, Any]) -> list[tuple[str, str, int]]:
    owner = str(ctx.get("player") or "")
    if owner not in state.players:
        return []
    return galvanize.groups(state, str(ctx.get("position") or ""), owner)


def _briar_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        leaders.is_ready(state, _registry(), player_id, AGENT)
        and galvanize.supply_left(state) > 0
        and bool(_briar_units(state, ctx))
    )


def briar_inputs(
    state: GameState, _registry_: Any, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    owner, position = str(ctx.get("player")), str(ctx.get("position"))
    return [oi.choice("unit", "Unit to galvanize",
                      unit_options(state, owner, position, _briar_units(state, ctx)))]


cooperative.register_pull(f"leaders:{AGENT}")


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT), optional=True,
    condition=_briar_ready, inputs=briar_inputs, covers=f"leaders:{AGENT}",
    label="Dame Briar: galvanize a unit",
)
def dame_briar(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Dame Briar: When a player's unit is destroyed: You may exhaust this card to galvanize
    another of that player's units in the destroyed unit's system (any type - ruling 1)."""
    owner, position = str(ctx.get("player")), str(ctx.get("position"))
    units = _briar_units(state, ctx)
    if not units:
        raise ValueError("That player has no unit there that can be galvanized.")
    faction_components.pay_cost(state, _registry(), player_id, "leader", AGENT, {"target": owner})
    _galvanize_chosen(state, owner, (ctx.get("params") or {}).get("unit"), units, position)


# ======================================================================= Nip and Tuck (commander)


@leaders.register_unlock_condition("There are 3 galvanized units on the game board")
def _three_galvanized(state: GameState, _registry_: StaticDataRegistry, _player_id: str) -> bool:
    return galvanize.on_board(state) >= _COMMANDER_GALVANIZED


@register(POINT_ACTION_CARD_SABOTAGE_IMMUNE, HookSource(SOURCE_LEADER, COMMANDER), HookKind.PERMIT,
          covers=f"leaders:{COMMANDER}")
def nip_and_tuck_sabotage(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Nip and Tuck: Your action cards cannot be canceled by "Sabotage" action cards (other cancels
    still work - ruling 1)."""
    return True


@register(POINT_TECHNOLOGY_ASSIMILATOR_PROTECTED, HookSource(SOURCE_LEADER, COMMANDER),
          HookKind.PERMIT, covers=f"leaders:{COMMANDER}")
def nip_and_tuck_assimilator(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Nip and Tuck: The Nekro Virus cannot place assimilator tokens on your components (tokens
    placed before stay - ruling 2)."""
    return True


# ======================================================== Lyra Keen - Entity 4X41A "Apollo" (hero)


def apollo_value(state: GameState, player_id: str, base_type: str) -> int | None:
    """The destroyed galvanized unit's printed combat value (no modifiers - ruling 1)."""
    player = state.players[player_id]
    unit = resolve_unit_variant(
        _registry(), player.faction, player.technologies, base_type,
        player.breakthrough_unlocked, player.breakthrough_flipped,
    )
    return unit.combat_hits_on if unit is not None else None


def apollo_targets(state: GameState, player_id: str, position: str) -> list[tuple[str, str, str]]:
    """``[(owner, zone, type)]`` - one entry per unit of other players in the system (every zone,
    structures included - ruling 4)."""
    system = state.systems.get(position)
    if system is None:
        return []
    found: list[tuple[str, str, str]] = []
    zones = [(_SPACE, system.space_units)] + [
        (planet, by_player) for planet, by_player in sorted(system.planet_units.items())
    ]
    for zone, by_player in zones:
        for owner in sorted(by_player):
            if owner == player_id:
                continue
            for base_type, n in sorted(by_player[owner].items()):
                found += [(owner, zone, base_type)] * max(0, n)
    return found


def _opponent_still_assigning(state: GameState, player_id: str, position: str) -> bool:
    """The combat's hit-assignment window still waits for another player in this system."""
    combat, window = state.active_combat, state.pending_window
    return (
        combat is not None and combat.position == position
        and combat.step is CombatStep.ASSIGN
        and window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
        and any(pid != player_id for pid in window.queue[window.cursor:])
    )


def _apollo_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id
        and int(ctx.get("galvanized") or 0) > 0
        and apollo_value(state, player_id, str(ctx.get("base_type"))) is not None
        and leaders.is_ready(state, _registry(), player_id, HERO)
        and bool(apollo_targets(state, player_id, str(ctx.get("position"))))
    )


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, HookSource(SOURCE_LEADER, HERO), optional=True,
    condition=_apollo_ready, covers=f"leaders:{HERO}",
    label='Lyra Keen: Entity 4X41A "Apollo"',
)
def entity_apollo(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Lyra Keen - Entity 4X41A "Apollo" - Intelligence Unshackled: When one of your galvanized
    units is destroyed: You may purge this card to roll 1 die for each unit in its system that
    belongs to another player; if the result is equal to or greater than the galvanized unit's
    combat value, destroy that unit.

    Each die belongs to its unit (ruling 2); SUSTAIN DAMAGE cannot prevent it (3). A table roll
    with physical dice; the board effect aims at the system (area ``bastion_apollo``)."""
    position, base_type = str(ctx.get("position")), str(ctx.get("base_type"))
    if ctx.get("assigned") and _opponent_still_assigning(state, player_id, position):
        # Lost to the Bastion's own hit assignment: the opponent first finishes assigning the hits
        # the Bastion produced (ruling 5); a Direct Hit loss resolves at once (5.1).
        raise ValueError("Your opponent first finishes assigning the hits you produced.")
    value = apollo_value(state, player_id, base_type)
    targets = apollo_targets(state, player_id, position)
    if value is None or not targets:
        raise ValueError("There is nothing for Apollo to destroy.")
    faction_components.pay_cost(state, _registry(), player_id, "leader", HERO, ctx)
    rng = next_rng(state)
    dice = [rng.randint(1, DIE_SIDES) for _ in targets]
    doomed: dict[tuple[str, str, str], int] = {}
    for die, target in zip(dice, targets, strict=True):
        if die >= value:
            doomed[target] = doomed.get(target, 0) + 1
    record_table_roll(
        state, player_id, "hero", 'Entity 4X41A "Apollo"', dice, hits_on=value,
        summary=f"{sum(doomed.values())} unit(s) destroyed",
    )
    active_effects.add_effect(
        state, APOLLO_AREAS, Duration.TURN, owner=player_id,
        data={"areas": {position: "bastion_apollo"}, "silent": True},
    )
    system = state.systems[position]
    doomed_rows = [
        [owner, zone, unit, n,
         unit_ops.count_in_zone(system, zone, owner, unit)]
        for (owner, zone, unit), n in sorted(doomed.items())
    ]
    _apollo_run(state, {
        "player": player_id,
        "position": position,
        "doomed": doomed_rows,
        "dice": len(dice),
        "value": value,
        "owners": len({owner for owner, _zone, _unit, _n, _before in doomed_rows}),
    })


# --- T-0240: X-89 at the hero's destruction -----------------------------------------------------

_APOLLO_TAG = "bastion_apollo"


def _apollo_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Destroys the units Apollo's dice hit; a ground force on a planet asks X-89 first (T-0240).

    ``done`` = ``"owner|zone|unit"`` entries already resolved (the paused one included), so the
    continuation destroys the rest after the answer. The note and the roll's summary are written
    once the whole effect is over and read the real board (a unit X-89 saved is not a kill).
    """
    player_id = str(resume.get("player") or "")
    position = str(resume.get("position") or "")
    doomed = [
        (str(row[0]), str(row[1]), str(row[2]), int(row[3]), int(row[4]))
        for row in resume.get("doomed") or ()
    ]
    done = [str(key) for key in resume.get("done") or ()]
    paused = str(resume.get("paused") or "")
    if paused and paused not in done:  # the pause's removals ran before this continuation
        done.append(paused)
    for owner, zone, unit, count, _before in doomed:
        key = f"{owner}|{zone}|{unit}"
        if key in done:
            continue
        system = state.systems.get(position)
        if system is None:
            return False
        count = min(count, unit_ops.count_in_zone(system, zone, owner, unit))
        if count <= 0:
            done.append(key)
            continue
        step = {
            "tag": _APOLLO_TAG,
            "player": player_id,
            "position": position,
            "doomed": [list(row) for row in doomed],
            "done": list(done),
            "paused": key,
            "dice": resume.get("dice"),
            "value": resume.get("value"),
        }
        if zone != _SPACE and unit in ship_roles.ground_types(state, owner):
            if destruction.destroy(
                state, position, zone, owner, {unit: count}, resume=step
            ):
                return True
        elif zone == _SPACE:
            # Metali Void Shielding (T-0242): a non-fighter ship the dice hit may be kept.
            if destruction.destroy(
                state, position, "space", owner, {unit: count}, resume=step, ships=True
            ):
                return True
        else:
            unit_ops.remove_units(state, system, zone, owner, unit, count, UnitCause.DESTROYED)
        done.append(key)
    _apollo_tail(state, resume, doomed)
    return False


def _apollo_tail(
    state: GameState,
    resume: Mapping[str, Any],
    doomed: list[tuple[str, str, str, int, int]],
) -> None:
    """Names the hero's real losses and the roll's real count (after an X-89 answer too)."""
    player_id = str(resume.get("player") or "")
    position = str(resume.get("position") or "")
    system = state.systems.get(position)
    lost: dict[str, int] = {}
    owners: set[str] = set()
    destroyed = 0
    for owner, zone, unit, _count, before in doomed:
        left = unit_ops.count_in_zone(system, zone, owner, unit)
        gone = max(0, before - left)
        if not gone:
            continue
        owners.add(owner)
        destroyed += gone
        lost[unit] = lost.get(unit, 0) + gone
    value = resume.get("value")
    dice = int(resume.get("dice") or 0)
    summary = f"{destroyed} unit(s) destroyed"
    _rewrite_hero_roll(state, summary)
    ability_notes.note(
        state, player_id, f"leaders:{HERO}",
        f"rolls {dice} dice (hit on {value}+): {destroyed} unit(s) destroyed",
        position=position, victim=next(iter(owners)) if len(owners) == 1 else None,
        lost=lost,
    )


def _rewrite_hero_roll(state: GameState, summary: str) -> None:
    """Rewrites the roll's summary: the dice were recorded before the X-89 answer."""
    for roll in (state.table_roll, state.table_rolls[-1] if state.table_rolls else None):
        if (
            isinstance(roll, dict)
            and roll.get("kind") == "hero"
            and roll.get("seq") == state.table_roll_seq
        ):
            roll["summary"] = summary


@destruction.register_continuation(_APOLLO_TAG)
def _continue_apollo(
    state: GameState, _grid: Any, _registry_: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes Apollo after an X-89 owner's answer (T-0240)."""
    _apollo_run(state, resume)
    return state


# ========================================================================= The Icon (breakthrough)


def _space_ships(zones: Mapping[str, Any]) -> dict[str, int]:
    space = dict((zones or {}).get(_SPACE) or {})
    return {str(bt): int(n) for bt, n in space.items() if int(n) > 0 and is_space_unit(str(bt))}


def produced_ship_origins(ctx: Mapping[str, Any]) -> dict[str, dict[str, int]]:
    """Origin system -> ship type -> produced count (producing system + adjacent placements)."""
    origins: dict[str, dict[str, int]] = {}
    source = str(ctx.get("position") or "")
    ships = _space_ships(ctx.get("zones") or {})
    if ships:
        origins[source] = ships
    for position, zones in sorted((ctx.get("adjacent_zones") or {}).items()):
        near = _space_ships(zones or {})
        if near:
            origins[str(position)] = near
    return origins


def produced_ships(ctx: Mapping[str, Any]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for ships in produced_ship_origins(ctx).values():
        for bt, n in ships.items():
            totals[bt] = totals.get(bt, 0) + n
    return totals


def icon_targets(state: GameState, player_id: str, source: str) -> list[str]:
    """Systems with 1 of your command tokens, at least 1 of your ground forces and no other
    player's ships (not the producing system)."""
    found: list[str] = []
    for position, system in sorted(state.systems.items()):
        if position == source or player_id not in system.command_tokens:
            continue
        ground = any(
            n > 0 and not is_space_unit(bt)
            and bt in _GROUND for bt, n in system.space_units.get(player_id, {}).items()
        ) or any(
            n > 0 and bt in _GROUND
            for by_player in system.planet_units.values()
            for bt, n in by_player.get(player_id, {}).items()
        )
        foreign = any(
            n > 0 and is_space_unit(bt)
            for pid, units in system.space_units.items() if pid != player_id
            for bt, n in units.items()
        )
        if ground and not foreign:
            found.append(position)
    return found


def _icon_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id
        and not state.players[player_id].breakthrough_exhausted
        and bool(produced_ships(ctx))
        and bool(icon_targets(state, player_id, str(ctx.get("position"))))
    )


limits.defer_while_offered(f"breakthroughs:{BREAKTHROUGH}")


def icon_inputs(
    state: GameState, _registry_: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The destination system on the MAP (no list)."""
    options = [oi.option(p, f"System {p}") for p in icon_targets(state, decider,
                                                                str(ctx.get("position")))]
    return [oi.choice("system", "System to place the ships in", options, always=True)]


@on_event(
    GameEvent.UNITS_PRODUCED, Moment.AFTER, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH),
    optional=True, condition=_icon_ready, inputs=icon_inputs,
    covers=f"breakthroughs:{BREAKTHROUGH}", label="The Icon: place the ships elsewhere",
)
def the_icon(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The Icon: When you produce ships, you may exhaust this card to place those ships in a system
    that contains 1 of your command tokens, at least 1 of your ground forces, and no other
    player's ships. (Capacity and fleet pool are checked there.)"""
    source = str(ctx.get("position"))
    target = str((ctx.get("params") or {}).get("system") or "")
    if target not in icon_targets(state, player_id, source):
        raise ValueError("Choose a system with your command token and ground forces and no other "
                         "player's ships.")
    ships = produced_ships(ctx)
    faction_components.pay_cost(state, _registry(), player_id, "breakthrough", BREAKTHROUGH, ctx)
    dest = state.systems[target]
    moved_ships: dict[str, int] = {}
    for origin, by_type in sorted(produced_ship_origins(ctx).items()):
        src = state.systems.get(origin)
        if src is None:
            continue
        for base_type, n in sorted(by_type.items()):
            # New ships carry no token: plain units leave (``take_units``), no token moves along.
            moved = min(n, unit_ops.count_in_zone(src, _SPACE, player_id, base_type))
            if not moved:
                continue
            if origin != target:
                unit_ops.take_units(state, src, _SPACE, player_id, base_type, moved,
                                    UnitCause.MOVED)
                unit_ops.place_units(state, dest, _SPACE, player_id, base_type, moved,
                                     UnitCause.MOVED)
            moved_ships[base_type] = moved_ships.get(base_type, 0) + moved
    active_effects.add_effect(
        state, ICON_RALLY, Duration.TURN, owner=player_id,
        data={"areas": {source: "icon_from", target: "icon_to"}, "units": moved_ships,
              "silent": True},
    )
    ability_notes.note(state, player_id, f"breakthroughs:{BREAKTHROUGH}",
                       "places " + ", ".join(
                           f"{n} {unit_name(state, _registry(), player_id, bt)}"
                           for bt, n in sorted(ships.items())
                       ) + f" in system {target}")
    checked = capacity.open_capacity_check(state, _registry(), target)
    _adopt(state, fleet_pool.open_fleet_pool_check(checked, target))

