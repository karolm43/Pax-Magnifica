"""The Crimson Rebellion - every faction component (RULES.md 62.28).

Texts in docstrings are quotes from the assets (``catalog.faction_bundle("crimson")``, units
``crimson_flagship`` / ``crimson_mech`` / ``crimson_destroyer`` / ``crimson_destroyer2``,
breakthrough ``crimsonbt``). Rulings: ``docs/rules_tirules/F_rebellion.md``.

Engine points used/added: breach tokens (``core/breaches``, MODIFY ``breaches.tokens``; active ones
are edges of the map graph, ``HexGrid.sync_breaches``), FORBID ``movement.wormholes_unusable`` and
``units.destroyed_in`` (Sundered, read by ``unit_ops.destroy_intruders``), PERMIT
``units.abilities_lost`` (Quietus, read by ``core/unit_abilities``), PERMIT
``invasion.deploy_commit`` + ``invasion.apply_deploy_commit`` (Revenant),
``ProductionGrant.type_limits`` (Subatomic Splicer), ``PlayerState.hero_ships`` (Homesick
Phantom). No "Auto" anywhere (user decision 2026-11-27).

Rules of the TOKENS / the TILE, not of the faction sheet, use a general rule source every player
owns, so they outlive an eliminated Rebellion (incursion/4, the-sorrow/1, sever/3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    board_graph,
    board_reinforcements,
    breaches,
    cooperative,
    economy,
    faction_components,
    faction_tokens,
    invasion,
    leaders,
    limits,
    movement,
    movement_paths,
    production,
    promissory_notes,
    promissory_play,
    rules_hooks,
    triggers,
    unit_abilities,
    unit_ops,
    unit_states,
)
from src.core import offer_inputs as oi
from src.core.combat import breakthrough_flags, player_variant
from src.core.faction_setup import OFF_BOARD_HOME
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, InvasionPhase, ProductionGrant, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.hooks import card_labels
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_BREACH_TOKENS,
    POINT_INVASION_DEPLOY_COMMIT,
    POINT_MOVEMENT_MOVE_VALUE,
    POINT_MOVEMENT_WORMHOLES_BLOCKED,
    POINT_MOVEMENT_WORMHOLES_UNUSABLE,
    POINT_UNIT_ABILITIES_LOST,
    POINT_UNITS_DESTROYED_IN,
    SOURCE_BREAKTHROUGH,
    SOURCE_FACTION,
    SOURCE_LEADER,
    SOURCE_TECHNOLOGY,
    SOURCE_UNIT,
    HookKind,
    HookSource,
    declare_rule_source,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.state_grid import grid_from_state
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

FACTION = "crimson"
SUNDERED = "sundered"
INCURSION = "incursion"
SORROW = "sorrow"
SPLICER = "subatomic"
EXILE2_TECH = "exile2"
AGENT = "crimsonagent"
COMMANDER = "crimsoncommander"
HERO = "crimsonhero"
SEVER = "sever"
FLAGSHIP = "crimson_flagship"
MECH = "crimson_mech"
EXILE = "crimson_destroyer"
EXILE2 = "crimson_destroyer2"
BREAKTHROUGH = "crimsonbt"

HOME_TILE = OFF_BOARD_HOME[FACTION]  # Ahk Creuxx (118)
SWAP_FIRST = f"leaders:{AGENT}:first"
SWAP_SECOND = f"leaders:{AGENT}:second"
SWAP_CARGO = f"leaders:{AGENT}:cargo"
SWAP_AREAS = f"leaders:{AGENT}:swap"  # board FX: the two systems
FRAGMENT_AREAS = f"leaders:{HERO}"  # KeyMoment areas (``crimson_fragment``)
SEVERED = f"promissory_notes:{SEVER}:token"  # {note, from, position}
DEPLOYED = f"units:{MECH}:deployed"  # once per tactical action (revenant/1)
SPLICER_SOURCE = "Subatomic Splicer"

_SPACE = "space"
_NONE = "none"
_GALVANIZED, _PLAIN = "galvanized", "plain"  # Ahk Ravin: which identical ship (RULES.md 62.27)
_GALVANIZED_CARGO = "galvanized:"  # Ahk Ravin cargo input key prefix + ``position|zone|type``
_GAIN, _CONVERT = "gain", "convert"
_DESTROYER, _FLAGSHIP, _MECH = "destroyer", "flagship", "mech"
_EPSILON = "EPSILON"
_EXILE_RANGE = {EXILE: 1, EXILE2: 2}  # "an adjacent system" / "up to 2 systems away"
# The component each Exile's ability belongs to (the upgrade is the technology's text).
_EXILE_COVERS = {EXILE: f"units:{EXILE}", EXILE2: f"technologies:{EXILE2_TECH}"}
_MOVE_BONUS = 1
_CARGO = ("fighter", "infantry", "mech")


def _registry() -> StaticDataRegistry:
    registry: StaticDataRegistry | None = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data is not loaded.")
    return registry


def _grid(state: GameState) -> HexGrid:
    return board_graph.bound_grid() or grid_from_state(state, _registry())


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    return ctx.get("params") or {}


def _decider(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


def _system_option(state: GameState, position: str) -> dict[str, Any]:
    return oi.option(position, card_labels.describe_system(state, _registry(), position))


def _system_name(state: GameState, registry: StaticDataRegistry, position: str) -> str:
    """The system's name (no board position) for player-facing questions."""
    system = state.systems.get(position)
    definition = registry.systems.get(system.system_id) if system is not None else None
    if definition is not None and definition.name:
        return definition.name
    if definition is not None:
        names = [card_labels.planet_name(registry, p) for p in definition.planets]
        if names:
            return " / ".join(names)
    return "Unknown system"


def _has_units(state: GameState, player_id: str, position: str) -> bool:
    system = state.systems.get(position)
    if system is None:
        return False
    zones = [system.space_units, *system.planet_units.values()]
    return any(n > 0 for zone in zones for n in zone.get(player_id, {}).values())


def _has_ships(state: GameState, player_id: str, position: str) -> bool:
    system = state.systems.get(position)
    own = system.space_units.get(player_id, {}) if system is not None else {}
    return any(n > 0 and is_space_unit(bt) for bt, n in own.items())


def rebellion_player(state: GameState) -> str | None:
    """The Rebellion player still in the game."""
    return next((p for p, ps in sorted(state.players.items()) if ps.faction == FACTION), None)


def _rebellion_seated(state: GameState) -> bool:
    """The faction sheet is in play - also after the Rebellion's elimination (the-sorrow/1)."""
    return rebellion_player(state) is not None or any(
        gone.faction == FACTION for gone in state.eliminated_players
    )


# ======================================================================== placing a breach


def source_input(state: GameState, when: oi.Condition | None = None) -> list[dict[str, Any]]:
    """Supply empty: the inactive breach to take from the board - on the MAP (incursion/3)."""
    if breaches.supply_left(state) > 0:
        return []
    options = [_system_option(state, p) for p in breaches.positions(state, breaches.INACTIVE)]
    return [oi.choice("source", "Inactive breach to move here", options, always=True, when=when)]


# HOOK-CANDIDATE (T-0095): the commander unlock is core-coded here, so ``variant_active`` never
# sees it - unlike ``ralnel.ojz_unlock`` it has no ``covers``. Not live today (crimson is not a
# PAX faction); when its PAX version arrives, check ``variants.official_active`` for
# ``leaders:COMMANDER`` before unlocking.
def place_breach(
    state: GameState, position: str, side: str, params: Mapping[str, Any]
) -> bool:
    """Places a breach; unlocks Ahk Siever ("Place a breach token in a system that contains
    another player's unit"). Returns whether the commander was unlocked just now."""
    breaches.place(state, position, side, str(params.get("source") or "") or None)
    owner = rebellion_player(state)
    system = state.systems[position]
    others = set(system.space_units) | {
        pid for by_player in system.planet_units.values() for pid in by_player
    }
    if owner is None or not any(
        pid != owner and _has_units(state, pid, position) for pid in others
    ):
        return False
    if leaders.state_of(state, _registry(), owner, COMMANDER) != leaders.LOCKED:
        return False
    return leaders.unlock(state, _registry(), owner, COMMANDER)


# ============================================================================== Sundered


@register(POINT_MOVEMENT_WORMHOLES_UNUSABLE, HookSource(SOURCE_FACTION, FACTION), HookKind.FORBID,
          covers=f"abilities:{SUNDERED}")
def sundered_wormholes(
    state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> set[str]:
    """Sundered: You cannot use wormholes other than epsilon wormholes.

    Only their ships' movement (sundered/1); systems linked by Wormhole Reconstruction are
    adjacent without using the wormholes (sundered/4)."""
    linked = {t for group in board_graph.linked_wormhole_types(state) for t in group}
    return set(movement_paths.WORMHOLE_TYPES) - {_EPSILON} - linked


_HOME_RULE = declare_rule_source("sundered_home")


@register(POINT_UNITS_DESTROYED_IN, _HOME_RULE, HookKind.FORBID, covers=f"abilities:{SUNDERED}")
def sundered_home(state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> set[str]:
    """Sundered: Other players' units that move or are placed into your home system are destroyed.

    State-based (sundered/5); also after the Rebellion is eliminated (the-sorrow/1)."""
    owner = state.players.get(str(ctx.get("owner")))
    if (owner is not None and owner.faction == FACTION) or not _rebellion_seated(state):
        return set()
    return {pos for pos, system in state.systems.items() if system.system_id == HOME_TILE}


# ============================================================================= Incursion


@register(POINT_BREACH_TOKENS, HookSource(SOURCE_FACTION, FACTION), HookKind.MODIFY,
          covers=f"abilities:{INCURSION}")
def breach_tokens(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
    """The breach tokens come from the Rebellion's reinforcements (``core/breaches``); systems
    that contain active breaches are adjacent (``HexGrid.sync_breaches``)."""
    return breaches.SUPPLY


def _breach_chips(state: GameState, position: str) -> list[dict[str, Any]]:
    system = state.systems.get(position)
    return [
        oi.option(f"{side}:{i}", f"{side.capitalize()} breach",
                  meta={"position": position, "breach": side})
        for side in breaches.SIDES for i in range(breaches.count(system, side))
    ]


def _activated_breach(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and breaches.total(
        state.systems.get(str(ctx.get("position")))
    ) > 0


def incursion_inputs(
    state: GameState, _registry_: Any, _decider_: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """"That breach" is singular: one chip, on the MAP (R62.md:451). ``always`` - it is a "may",
    so even a single breach gets its form."""
    chips = _breach_chips(state, str(ctx.get("position")))
    return [oi.choice("breaches", "Breach to flip", chips, always=True)]


@on_event(
    GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION), optional=True,
    condition=_activated_breach, inputs=incursion_inputs, covers=f"abilities:{INCURSION}",
    label="Incursion: flip the breach",
)
def incursion_flip(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Incursion: When you activate a system that contains a breach, you may flip that breach.

    ONE breach per activation ("that breach", text singular); with several breaches in the system
    the player picks which chip flips. Only the status-phase removal is "any or all" (R62.md:451).
    Offered in the activation window, where the active player resolves first, so it comes before
    every other player's "after a system is activated" ability."""
    position = str(ctx.get("position"))
    raw = _params(ctx).get("breaches")
    picked = [raw] if isinstance(raw, str) else list(raw or ())
    allowed = {o["value"] for o in _breach_chips(state, position)}
    if len(picked) != 1 or str(picked[0]) not in allowed:
        raise ValueError("Choose one breach of the active system to flip.")
    breaches.flip(state, position, str(picked[0]).partition(":")[0])
    ability_notes.note(state, player_id, f"abilities:{INCURSION}",
                       f"flips the breach in system {position}")


_BREACH_RULE = declare_rule_source("breach_removal")


def removable(state: GameState, player_id: str) -> list[str]:
    """Systems with an active breach and the player's ships."""
    return [
        p for p in breaches.positions(state, breaches.ACTIVE) if _has_ships(state, player_id, p)
    ]


def removal_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = [_system_option(state, p) for p in removable(state, decider)]
    return [oi.choice("system", "System to remove an active breach from", options, always=True)]


@on_event(
    GameEvent.PHASE, Moment.END, _BREACH_RULE, where={"phase": "status"}, optional=True,
    condition=lambda state, player_id, _ctx: bool(removable(state, player_id)),
    inputs=removal_inputs, covers=f"abilities:{INCURSION}", label="Remove an active breach",
)
def remove_breach(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Incursion: At the end of the status phase, any player with ships in a system that contains
    an active breach may remove that breach (any or all of several - the offer repeats)."""
    position = str(_params(ctx).get("system") or "")
    if position not in removable(state, player_id):
        raise ValueError("Choose a system with your ships and an active breach.")
    breaches.remove(state, position, breaches.ACTIVE)
    ability_notes.note(state, player_id, f"abilities:{INCURSION}",
                       f"removes the breach in system {position}")
    triggers.repeat_offer(state, player_id, f"abilities:{INCURSION}", ctx)


# =============================================================== The Sorrow / starting breakthrough


@on_event(GameEvent.SETUP, Moment.WHEN, HookSource(SOURCE_FACTION, FACTION),
          covers=f"abilities:{SORROW}", label="The Sorrow: inactive breach")
def the_sorrow(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Sorrow: When you create the game board, place The Sorrow (tile 94) where your home
    system would be placed, and place an inactive breach in it. The Sorrow is not a home system.
    Then, place your home system (tile 118) in your play area. (Tiles: RULES 17.)"""
    position = state.players[player_id].home_position
    if position is not None and board_graph.system_id_at(state, position) != HOME_TILE:
        breaches.place(state, position, breaches.INACTIVE)


@on_event(GameEvent.SETUP, Moment.DURING, HookSource(SOURCE_FACTION, FACTION),
          label="Resonance Generator: starting component",
          condition=lambda _state, _player_id, ctx: not ctx.get("deferred"))
def starting_breakthrough(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Rebellion gains its breakthrough as a starting component, which triggers a
    breakthrough roll during setup (R_breakthroughs notes)."""
    from src.core import expeditions  # local: expeditions imports the hook registry

    expeditions.gain_breakthrough(state, _registry(), _grid(state), player_id)


# ==================================================================== Subatomic Splicer


def splicer_dock(state: GameState, player_id: str) -> str | None:
    """The home system with the player's space dock and no other player's ships (splicer/1)."""
    homes = board_graph.home_positions_by_player(state, _registry()).get(player_id, [])
    for position in homes:
        system = state.systems.get(position)
        if system is None or production.is_blockaded(state, player_id, position):
            continue
        zones = [system.space_units, *system.planet_units.values()]
        if any(zone.get(player_id, {}).get("spacedock", 0) > 0 for zone in zones):
            return position
    return None


def _splicer_mergeable(state: GameState, player_id: str) -> bool:
    grant = state.production_grant
    return grant is None or (grant.source == SPLICER_SOURCE and grant.player_id == player_id)


def _splicer_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    base_type = str(ctx.get("base_type") or "")
    if ctx.get("player") != player_id or not is_space_unit(base_type):
        return False
    player = state.players[player_id]
    unit = player_variant(_registry(), player, base_type)
    return (
        unit is not None and unit.cost is not None
        and splicer_dock(state, player_id) is not None
        and board_reinforcements.can_place(state, player_id, base_type)
        and _splicer_mergeable(state, player_id)
    )


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, HookSource(SOURCE_TECHNOLOGY, SPLICER), optional=True,
    condition=_splicer_ready, covers=f"technologies:{SPLICER}",
    label="Subatomic Splicer: produce the same ship",
)
def subatomic_splicer(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Subatomic Splicer: When one of your ships is destroyed, you may produce a ship of the same
    type at a space dock in your home system (paid - splicer/2; the production window)."""
    base_type, count = str(ctx.get("base_type")), int(ctx.get("count") or 1)
    position = splicer_dock(state, player_id)
    if position is None:
        raise ValueError("You need a space dock in your home system without other players' ships.")
    if not _splicer_mergeable(state, player_id):
        raise ValueError("Another production is still open - finish it first.")
    grant = state.production_grant
    type_limits = dict(grant.type_limits) if grant is not None else {}
    type_limits[base_type] = type_limits.get(base_type, 0) + count
    state.production_grant = ProductionGrant(
        player_id=player_id, position=position, units=sum(type_limits.values()), free=True,
        ships_only=True, allowed_types=sorted(type_limits), type_limits=type_limits,
        source=SPLICER_SOURCE,
    )
    # Public note for the faction signature (RULES.md 64.5): the ship re-forms at the home dock.
    ability_notes.note(state, player_id, f"technologies:{SPLICER}",
                       f"produces a {base_type} at the home dock", position=position)


# ============================================================================ Exile I / II


def exiles_in_range(
    state: GameState, player_id: str, position: str, distance: int
) -> int:
    """The player's destroyers on the board at most ``distance`` systems away (exile/1)."""
    grid = _grid(state)
    reached, frontier = {position}, {position}
    for _ in range(distance):
        frontier = {
            n for p in frontier
            for n in board_graph.neighbors_for_player(state, grid, player_id, p)
        } - reached
        reached |= frontier
    return sum(
        state.systems[p].space_units.get(player_id, {}).get(_DESTROYER, 0)
        for p in reached if p in state.systems
    )


def _exile_ready(state: GameState, player_id: str, ctx: Mapping[str, Any], unit: str) -> bool:
    used = int(ctx.get("exiles_used") or 0)
    return breaches.can_place(state) and used < exiles_in_range(
        state, player_id, str(ctx.get("position")), _EXILE_RANGE[unit]
    )


def _exile_place(
    state: GameState, player_id: str, ctx: Mapping[str, Any], unit: str, side: str
) -> None:
    position = str(ctx.get("position"))
    if not _exile_ready(state, player_id, ctx, unit):
        raise ValueError("You have no Exile in range that can place a breach.")
    unlocked = place_breach(state, position, side, _params(ctx))
    ability_notes.note(state, player_id, _EXILE_COVERS[unit],
                       f"places an {side} breach in system {position}")
    base = {k: v for k, v in ctx.items() if k not in ("params", "accepted", "decider")}
    if unlocked:  # Ahk Siever resolves for this very combat (ahk-siever/2)
        triggers.fire(
            state, GameEvent.COMBAT, Moment.END, ctx=dict(base),
            hook_filter=lambda hook: hook.covers == f"leaders:{COMMANDER}",
        )
    # Every Exile in range has its own ability (R_abilities notes 6.1).
    again = {**base, "exiles_used": int(ctx.get("exiles_used") or 0) + 1}
    triggers.repeat_offer(state, player_id, _EXILE_COVERS[unit], again)


@on_event(
    GameEvent.COMBAT, Moment.END, HookSource(SOURCE_UNIT, EXILE), optional=True,
    condition=lambda s, p, c: _exile_ready(s, p, c, EXILE),
    inputs=lambda s, _r, _d, _c: source_input(s),
    covers=_EXILE_COVERS[EXILE], label="Exile I: place an inactive breach",
)
def exile_one(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Exile I: At the end of any player's combat in this unit's system or an adjacent system, you
    may place 1 inactive breach in that system."""
    _exile_place(state, player_id, ctx, EXILE, breaches.INACTIVE)


def exile_two_inputs(
    state: GameState, _registry_: Any, _decider_: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    sides = [oi.option(side, f"{side.capitalize()} breach") for side in breaches.SIDES]
    return [oi.choice("side", "Breach to place", sides), *source_input(state)]


@on_event(
    GameEvent.COMBAT, Moment.END, HookSource(SOURCE_UNIT, EXILE2), optional=True,
    condition=lambda s, p, c: _exile_ready(s, p, c, EXILE2), inputs=exile_two_inputs,
    covers=_EXILE_COVERS[EXILE2], label="Exile II: place a breach",
)
def exile_two(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Exile II: At the end of any player's combat in this unit's system or up to 2 systems away,
    you may place 1 active or inactive breach in that system."""
    side = str(_params(ctx).get("side") or "")
    if side not in breaches.SIDES:
        raise ValueError("Choose an active or an inactive breach.")
    _exile_place(state, player_id, ctx, EXILE2, side)



# The unit card of Exile II carries the technology's text (``exile_two`` above).
rules_hooks.declare_core_rule(f"units:{EXILE2}")
# Codex 4 previews of these leaders, replaced by the Thunder's Edge versions (faction data).
rules_hooks.declare_superseded(
    "leaders:redcreussagent", "leaders:redcreusscommander", "leaders:redcreusshero",
)


# ============================================================================ Quietus (flagship)


@register(POINT_UNIT_ABILITIES_LOST, HookSource(SOURCE_UNIT, FLAGSHIP), HookKind.PERMIT,
          covers=f"units:{FLAGSHIP}")
def quietus(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Quietus: While this unit is in a system that contains an active breach, other players'
    units in systems with active breaches lose all of their unit abilities."""
    active = breaches.positions(state, breaches.ACTIVE)
    return ctx.get("position") in active and any(
        state.systems[p].space_units.get(player_id, {}).get(_FLAGSHIP, 0) > 0 for p in active
    )


# ============================================================================= Revenant (mech)


def _can_deploy(state: GameState, player_id: str, position: str | None) -> bool:
    left = production.reinforcements_left(state, player_id, _MECH)
    return (
        state.active_player_id == player_id
        and position is not None and state.active_system == position
        and state.tactical_step is TacticalStep.INVASION
        and breaches.has_active(state, position)
        and (left is None or left > 0)
        and not unit_abilities.blocked(state, player_id, position, _registry())
        and not active_effects.has_effect(state, player_id, DEPLOYED)
    )


@register(POINT_INVASION_DEPLOY_COMMIT, HookSource(SOURCE_UNIT, MECH), HookKind.PERMIT,
          covers=f"units:{MECH}")
def revenant_opens_commit(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """... even if you have no units in the system: the Commit Ground Forces step opens."""
    return _can_deploy(state, player_id, str(ctx.get("position")))


@faction_components.window_use("unit", MECH, reserve=True)
def _revenant_window(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    inv = state.invasion
    if inv is None or inv.attacker != player_id or inv.phase is not InvasionPhase.COMMIT:
        return "Revenant deploys during the Commit Ground Forces step of your tactical action."
    if not breaches.has_active(state, inv.position):
        return "The active system contains no active breach."
    if not _can_deploy(state, player_id, inv.position):
        return "Revenant cannot be deployed now (once per tactical action, 1 mech from "\
               "reinforcements)."
    if not invasion.deploy_planets(state, registry):
        return "There is no planet here you can commit ground forces to."
    return None


@register_effect_inputs(f"units:{MECH}")
def revenant_inputs(
    state: GameState, registry: StaticDataRegistry, _player_id: str
) -> list[dict[str, Any]]:
    """The planet on the MAP."""
    options = [
        oi.option(p, card_labels.planet_name(registry, p), ref=("planet", p))
        for p in invasion.deploy_planets(state, registry)
    ]
    return [oi.choice("planet", "Planet to commit the mech to", options, always=True)]


@register_effect(f"units:{MECH}")
def revenant(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Revenant: DEPLOY: During the "Commit Ground Forces" step of your tactical action in a
    system that contains an active breach, you may commit 1 mech, even if you have no units in the
    system (one per tactical action - revenant/1)."""
    reason = _revenant_window(state, registry, player_id)
    if reason is not None:
        raise ValueError(reason)
    planet = str(params.get("planet") or "")
    active_effects.add_effect(
        state, DEPLOYED, Duration.TACTICAL_ACTION, owner=player_id, data={"silent": True}
    )
    invasion.apply_deploy_commit(state, registry, planet, _MECH)
    ability_notes.note(state, player_id, f"units:{MECH}",
                       f"DEPLOY on {card_labels.planet_name(registry, planet)}")


# ============================================================================ Ahk Ravin (agent)


def swap_ships(state: GameState, player_id: str) -> list[tuple[str, str]]:
    """``(position, type)`` of the player's ships in space areas (fighters too - ravin/3)."""
    return [
        (position, bt) for position, system in sorted(state.systems.items())
        for bt, n in sorted(system.space_units.get(player_id, {}).items())
        if n > 0 and is_space_unit(bt)
    ]


def can_swap(state: GameState, player_id: str) -> bool:
    return len({position for position, _bt in swap_ships(state, player_id)}) > 1


def _swappers(state: GameState, owner: str) -> list[str]:
    return [p for p in sorted(state.players) if p != owner and can_swap(state, p)]


# Cooperative agent (RULES.md 54.15): the player whose ships are swapped may ask / pay for it.
# ACTION: requested only during the Rebellion's turn; uses the Rebellion's component action.
cooperative.register_pull_component("leader", AGENT, _swappers, mutual=True, target="player")


@faction_components.blocker("leader", AGENT)
def _ravin_blocker(
    state: GameState, _registry_: StaticDataRegistry, _player_id: str
) -> str | None:
    if not any(can_swap(state, pid) for pid in state.players):
        return "No player has ships in 2 different systems."
    return None


@register_effect_inputs(f"leaders:{AGENT}")
def ravin_inputs(
    state: GameState, registry: StaticDataRegistry, _player_id: str
) -> list[dict[str, Any]]:
    options = [
        oi.option(pid, card_labels.describe_player(state, registry, pid))
        for pid in sorted(state.players) if can_swap(state, pid)
    ]
    return [oi.choice("player", "Whose ships swap?", options)]


@register_effect(f"leaders:{AGENT}")
def ahk_ravin(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Ahk Ravin: ACTION: Exhaust this card to choose 1 player. That player may swap the position
    of 2 of their ships in any systems; they may transport units when they swap."""
    target = str(params.get("player") or "")
    if target not in state.players or not can_swap(state, target):
        raise ValueError("Choose a player with ships in 2 different systems.")
    faction_components.ability_used(state, player_id, SWAP_FIRST, target)


def _mixed(state: GameState, player_id: str, position: str, zone: str, base_type: str) -> int:
    """Galvanized units of a group that also has units without the token (0 = no choice)."""
    states = unit_states.read(state.systems.get(position), zone, player_id, base_type)
    return states.all_galvanized if states.all_galvanized < states.total else 0


def _ship_options(
    state: GameState, player_id: str, ships: list[tuple[str, str]]
) -> list[dict[str, Any]]:
    """One option per ship type in a system; a group with and without galvanize tokens gets one
    option per variant - the owner chooses which identical ship is swapped (RULES.md 62.27)."""
    registry = _registry()
    options: list[dict[str, Any]] = []
    for position, bt in ships:
        name = (
            f"{unit_name(state, registry, player_id, bt)} in "
            f"{_system_name(state, registry, position)}"
        )
        meta = oi.unit_at(state, player_id, bt, position=position, planet=None)
        if not _mixed(state, player_id, position, _SPACE, bt):
            options.append(oi.option(f"{position}|{bt}", name, meta=meta))
            continue
        options += [
            oi.option(f"{position}|{bt}|{_PLAIN}", name, meta={**meta, "galvanized": False}),
            oi.option(f"{position}|{bt}|{_GALVANIZED}", f"{name} (galvanized)",
                      meta={**meta, "galvanized": True}),
        ]
    return options


def _ship(value: Any) -> tuple[str, str]:
    position, _, rest = str(value or "").partition("|")
    return position, rest.partition("|")[0]


def _ship_galvanized(value: Any) -> int | None:
    """The owner's galvanized choice for a swapped ship (None = the group has no choice)."""
    mark = str(value or "").split("|")[2:3]
    return {_GALVANIZED: 1, _PLAIN: 0}.get(mark[0]) if mark else None


def _mine(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id


def first_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """"May": the target declines or picks the first ship on the map."""
    options = [oi.option(_NONE, "Do not swap")]
    options += _ship_options(state, decider, swap_ships(state, decider))
    return [oi.choice("ship", "First ship to swap", options, always=True)]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    where={"ability": SWAP_FIRST}, condition=_mine, decide=True, decider=_decider,
    inputs=first_inputs, label="Ahk Ravin: swap 2 of your ships",
)
def swap_first(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    target, value = str(ctx["target"]), str(_params(ctx).get("ship") or _NONE)
    if value == _NONE:
        return
    if _ship(value) not in swap_ships(state, target):
        raise ValueError("Choose 1 of your ships.")
    _next_swap_step(state, player_id, SWAP_SECOND, {"target": target, "first": value})


def _next_swap_step(
    state: GameState, player_id: str, ability: str, ctx: dict[str, Any]
) -> None:
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "ability": ability, **ctx},
    )


def second_inputs(
    state: GameState, _registry_: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    start = _ship(ctx.get("first"))[0]
    ships = [(p, bt) for p, bt in swap_ships(state, decider) if p != start]
    return [oi.choice("ship", "Swap it with", _ship_options(state, decider, ships),
                      always=True)]


def _capacity(state: GameState, player_id: str, base_type: str) -> int:
    player = state.players[player_id]
    return movement.ship_capacity(
        _registry(), player.faction, player.technologies, base_type,
        *breakthrough_flags(player),
        state=state, player_id=player_id,
    )


def cargo_units(
    state: GameState, player_id: str, ship: tuple[str, str]
) -> list[tuple[str, int]]:
    """``(zone|type, count)`` the swapped ship could transport out of its system."""
    position, base_type = ship
    system = state.systems.get(position)
    if system is None or _capacity(state, player_id, base_type) <= 0:
        return []
    found: list[tuple[str, int]] = []
    zones = [(_SPACE, system.space_units.get(player_id, {}))] + [
        (planet, by.get(player_id, {})) for planet, by in sorted(system.planet_units.items())
    ]
    for zone, units in zones:
        for bt in _CARGO:
            n = units.get(bt, 0)
            if zone != _SPACE and bt == "fighter":
                continue
            if n > 0:
                found.append((f"{zone}|{bt}", n))
    return found


def cargo_groups(
    state: GameState, player_id: str, ship: tuple[str, str]
) -> list[tuple[str, str, int]]:
    """``(zone, type, count)`` the swapped ship can carry; the swapped fighter itself is not
    cargo."""
    position, base_type = ship
    found: list[tuple[str, str, int]] = []
    for key, n in cargo_units(state, player_id, ship):
        zone, _, bt = key.partition("|")
        if zone == _SPACE and bt == base_type == "fighter":
            n -= 1
        if n > 0:
            found.append((zone, bt, n))
    return found


def _galvanized_cargo_max(
    state: GameState, player_id: str, ship: tuple[str, str], zone: str, bt: str,
    ship_mark: int | None,
) -> int:
    """How many of a mixed cargo group may be galvanized, leaving out the swapped fighter."""
    position, base_type = ship
    states = unit_states.read(state.systems.get(position), zone, player_id, bt)
    total, galvanized = states.total, states.all_galvanized
    if zone == _SPACE and bt == base_type == "fighter":
        total -= 1
        if ship_mark == 1:
            galvanized -= 1
    if total <= 0 or galvanized <= 0 or galvanized >= total:
        return 0
    return galvanized


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    where={"ability": SWAP_SECOND}, condition=_mine, decide=True, decider=_decider,
    inputs=second_inputs, label="Ahk Ravin: the second ship",
)
def swap_second(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    target, first = str(ctx["target"]), str(ctx["first"])
    second = str(_params(ctx).get("ship") or "")
    if _ship(second) not in swap_ships(state, target) or _ship(second)[0] == _ship(first)[0]:
        raise ValueError("Choose 1 of your ships in another system.")
    step = {"target": target, "first": first, "second": second}
    if any(cargo_groups(state, target, _ship(s)) for s in (first, second)):
        _next_swap_step(state, player_id, SWAP_CARGO, step)
    else:
        resolve_swap(state, player_id, target, _ship(first), _ship(second), [],
                     galvanized=(_ship_galvanized(first), _ship_galvanized(second)))


def cargo_inputs(
    state: GameState, _registry_: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Transported units: one section per swapped ship with a hold, each group with its place and
    capacity cost from the engine; for a mixed galvanize group also how many are galvanized
    (RULES.md 62.27 - the owner's choice, never automatic)."""
    registry = _registry()
    first, second = _ship(ctx.get("first")), _ship(ctx.get("second"))
    marks = (_ship_galvanized(ctx.get("first")), _ship_galvanized(ctx.get("second")))
    player = state.players[decider]
    dest_of = {first[0]: second[0], second[0]: first[0]}
    dest_names = {p: _system_name(state, registry, p) for p in dest_of}
    units: list[dict[str, Any]] = []
    counts: list[dict[str, Any]] = []
    ships: list[dict[str, Any]] = []
    for ship, mark in zip((first, second), marks, strict=True):
        position, base_type = ship
        capacity = _capacity(state, decider, base_type)
        if capacity <= 0:
            continue
        groups: list[dict[str, Any]] = []
        for zone, bt, n in cargo_groups(state, decider, ship):
            name = unit_name(state, registry, decider, bt)
            place = "Space area" if zone == _SPACE else card_labels.planet_name(registry, zone)
            cost = movement.cargo_capacity_used(
                registry, player.faction, player.technologies, bt, *breakthrough_flags(player)
            )
            meta = oi.unit_at(state, decider, bt, position=position,
                              planet=None if zone == _SPACE else zone)
            units += [
                oi.option(f"{position}|{zone}|{bt}|{i}", name, meta=meta) for i in range(n)
            ]
            groups.append({
                "key": f"{position}|{zone}|{bt}",
                "baseType": bt,
                "name": name,
                "place": place,
                "count": n,
                "cost": cost,
            })
            tokens = _galvanized_cargo_max(state, decider, ship, zone, bt, mark)
            if tokens:
                where = place.lower() if zone == _SPACE else place
                counts.append(oi.number(
                    f"{_GALVANIZED_CARGO}{position}|{zone}|{bt}",
                    f"Galvanized {name} among those transported from {where}", 0, tokens,
                ))
        ships.append({
            "position": position,
            "name": unit_name(state, registry, decider, base_type),
            "destination": dest_of[position],
            "destinationName": dest_names[dest_of[position]],
            "capacity": capacity,
            "groups": groups,
        })
    return [
        oi.unit_moves(
            "cargo", "What the swapped ships take along", units,
            [first[0], second[0]],
            hint="Pick units in the rows, or click them on the map.",
            destination_names=dest_names, cargo_ships=ships,
        ),
        *counts,
    ]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    where={"ability": SWAP_CARGO}, condition=_mine, decide=True, decider=_decider,
    inputs=cargo_inputs, label="Ahk Ravin: transport units",
)
def swap_cargo(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    params = _params(ctx)
    moves = [oi.split_move(str(v))[0] for v in params.get("cargo") or ()]
    tokens = {
        str(k)[len(_GALVANIZED_CARGO):]: int(v) for k, v in params.items()
        if str(k).startswith(_GALVANIZED_CARGO) and v is not None
    }
    resolve_swap(state, player_id, str(ctx["target"]), _ship(ctx["first"]),
                 _ship(ctx["second"]), moves,
                 galvanized=(_ship_galvanized(ctx["first"]), _ship_galvanized(ctx["second"])),
                 cargo_galvanized=tokens)


def resolve_swap(
    state: GameState, player_id: str, target: str, first: tuple[str, str],
    second: tuple[str, str], cargo: list[str], *,
    galvanized: tuple[int | None, int | None] = (None, None),
    cargo_galvanized: Mapping[str, int] | None = None,
) -> None:
    """Swaps the two ships of ``target`` and the units each transports (``position|zone|type|n``).

    A swap is not a move: no rift rolls, no movement rules, no SHIPS_MOVED (ravin/1). Transported
    ground forces stay in the space area (ravin/2). ``galvanized`` = whether each swapped ship is
    a galvanized one, ``cargo_galvanized`` = how many transported units of a ``position|zone|type``
    group are galvanized (the owner's choice, RULES.md 62.27; None / missing = no choice)."""
    registry = _registry()
    if len(set(cargo)) != len(cargo):
        raise ValueError("Each unit can be transported only once.")
    loads: dict[str, dict[str, int]] = {first[0]: {}, second[0]: {}}
    for entry in cargo:
        position, _, rest = entry.partition("|")
        key = rest.rpartition("|")[0]
        if position not in loads:
            raise ValueError("Choose units in the systems of the swapped ships.")
        loads[position][key] = loads[position].get(key, 0) + 1
    player = state.players[target]
    for ship in (first, second):
        available = dict(cargo_units(state, target, ship))
        if ship[1] == "fighter":  # the swapped fighter itself is not cargo
            own = f"{_SPACE}|fighter"
            available[own] = available.get(own, 0) - 1
        load = loads[ship[0]]
        if any(n > available.get(key, 0) for key, n in load.items()):
            raise ValueError("There are not that many units to transport.")
        used = sum(
            n * movement.cargo_capacity_used(
                registry, player.faction, player.technologies, key.rpartition("|")[2],
                *breakthrough_flags(player),
            )
            for key, n in load.items()
        )
        if used > _capacity(state, target, ship[1]):
            raise ValueError(
                f"{unit_name(state, registry, target, ship[1])} cannot transport that many units."
            )
    systems = {ship[0]: state.systems[ship[0]] for ship in (first, second)}
    picks = _swap_picks(state, target, (first, second), galvanized, loads, cargo_galvanized or {})
    for (ship, dest), tokens in zip(((first, second[0]), (second, first[0])), galvanized,
                                    strict=True):
        unit_ops.transfer_units(state, systems[ship[0]], _SPACE, systems[dest], _SPACE, target,
                                ship[1], 1, settle=False, galvanized=tokens)
    for ship, dest in ((first, second[0]), (second, first[0])):
        for key, n in sorted(loads[ship[0]].items()):
            zone, _, bt = key.partition("|")
            unit_ops.transfer_units(state, systems[ship[0]], zone, systems[dest], _SPACE, target,
                                    bt, n, galvanized=picks.get(f"{ship[0]}|{key}"))
    swapped: dict[str, int] = {}
    for _position, base_type in (first, second):
        swapped[base_type] = swapped.get(base_type, 0) + 1
    active_effects.add_effect(
        state, SWAP_AREAS, Duration.TURN, owner=target,
        data={"areas": {first[0]: "crimson_swap_a", second[0]: "crimson_swap_b"},
              "units": swapped, "silent": True},
    )
    ability_notes.note(
        state, player_id, f"leaders:{AGENT}",
        f"swaps {unit_name(state, registry, target, first[1])} (system {first[0]}) and "
        f"{unit_name(state, registry, target, second[1])} (system {second[0]})",
    )


def _swap_picks(
    state: GameState, target: str, ships: tuple[tuple[str, str], tuple[str, str]],
    galvanized: tuple[int | None, int | None], loads: Mapping[str, Mapping[str, int]],
    chosen: Mapping[str, int],
) -> dict[str, int | None]:
    """Validates the galvanized choices BEFORE anything moves; returns them per cargo group.

    Raises:
        ValueError: A choice names galvanized units that are not there (also after the swapped
            ship of the same group left).
    """
    left: dict[tuple[str, str, str], unit_states.States] = {}

    def take(position: str, zone: str, bt: str, count: int, tokens: int | None) -> None:
        group = (position, zone, bt)
        here = left.get(group) or unit_states.read(state.systems[position], zone, target, bt)
        left[group] = here - unit_states.pick(here, count, tokens, galvanized_first=True)

    for ship, tokens in zip(ships, galvanized, strict=True):
        take(ship[0], _SPACE, ship[1], 1, tokens)
    picks: dict[str, int | None] = {}
    for ship in ships:
        for key, n in sorted(loads[ship[0]].items()):
            zone, _, bt = key.partition("|")
            group_key = f"{ship[0]}|{key}"
            tokens = chosen.get(group_key)
            if tokens is not None:
                tokens = min(tokens, n)  # the field is set before the units are counted
            take(ship[0], zone, bt, n, tokens)
            picks[group_key] = tokens
    return picks


# ======================================================================= Ahk Siever (commander)


# Unlock: "Place a breach token in a system that contains another player's unit." - an event,
# checked by ``place_breach`` (every ability that places a breach goes through it).
rules_hooks.declare_core_rule(f"unlocks:{COMMANDER}")


def siever_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = [oi.option(_GAIN, "Gain 1 commodity")]
    if state.players[decider].commodities > 0:
        options.append(oi.option(_CONVERT, "Convert 1 commodity to a trade good"))
    return [oi.choice("pick", "Ahk Siever", options)]


@on_event(
    GameEvent.COMBAT, Moment.END, HookSource(SOURCE_LEADER, COMMANDER), decide=True,
    inputs=siever_inputs, covers=f"leaders:{COMMANDER}",
    label="Ahk Siever: gain or convert 1 commodity",
)
def ahk_siever(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Ahk Siever: At the end of a combat between any players: Gain 1 commodity or convert 1 of
    your commodities to a trade good (every combat, also against neutral units)."""
    if str(_params(ctx).get("pick") or _GAIN) == _CONVERT:
        economy.convert_commodities_to_trade_goods(state, player_id, 1)
        detail = "converts 1 commodity to a trade good"
    else:
        economy.gain_commodities(state, player_id, 1)
        detail = "gains 1 commodity"
    ability_notes.note(state, player_id, f"leaders:{COMMANDER}", detail)


# ======================================================== Homesick Phantom (hero, Fragment Reality)


def _origin_caps(
    state: GameState, player_id: str, position: str, zones: Mapping[str, Any]
) -> dict[str, int]:
    """Produced ships still actually in ``position``'s space area, capped per type."""
    system = state.systems.get(position)
    space = dict((zones or {}).get(_SPACE) or {})
    return {
        str(bt): most for bt, n in sorted(space.items())
        if is_space_unit(str(bt))
        and (most := min(int(n), unit_ops.count_in_zone(system, _SPACE, player_id, str(bt)))) > 0
    }


def produced_ship_origins(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> dict[str, dict[str, int]]:
    """Origin system -> ship type -> eligible produced count (producing + adjacent systems)."""
    origins: dict[str, dict[str, int]] = {}
    source = str(ctx.get("position") or "")
    ships = _origin_caps(state, player_id, source, ctx.get("zones") or {})
    if ships:
        origins[source] = ships
    for position, zones in sorted((ctx.get("adjacent_zones") or {}).items()):
        near = _origin_caps(state, player_id, str(position), zones or {})
        if near:
            origins[str(position)] = near
    return origins


def produced_ships(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> dict[str, int]:
    """Ships just produced that are still in the producing or an adjacent system."""
    totals: dict[str, int] = {}
    for ships in produced_ship_origins(state, player_id, ctx).values():
        for bt, n in ships.items():
            totals[bt] = totals.get(bt, 0) + n
    return totals


def _phantom_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id
        and leaders.is_ready(state, _registry(), player_id, HERO)
        and bool(produced_ships(state, player_id, ctx))
    )


def phantom_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [
        oi.number(f"ships:{bt}", unit_name(state, registry, decider, bt), 0, n,
                  "How many of them go onto this card.")
        for bt, n in produced_ships(state, decider, ctx).items()
    ]


limits.defer_while_offered(f"leaders:{HERO}")


@on_event(
    GameEvent.UNITS_PRODUCED, Moment.AFTER, HookSource(SOURCE_LEADER, HERO), optional=True,
    condition=_phantom_ready, inputs=phantom_inputs, covers=f"leaders:{HERO}",
    label="Homesick Phantom: place ships onto this card",
)
def phantom_store(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Homesick Phantom: When you produce ships You may place any of those ships onto this card
    (only once the hero is unlocked - phantom/1)."""
    params = _params(ctx)
    origins = produced_ship_origins(state, player_id, ctx)
    stored: list[str] = []
    card = dict(state.players[player_id].hero_ships)
    for bt, most in produced_ships(state, player_id, ctx).items():
        n = int(params.get(f"ships:{bt}") or 0)
        if not 0 <= n <= most:
            raise ValueError("Choose only ships you have just produced.")
        if n:
            left = n
            for origin in sorted(origins):
                take = min(left, origins[origin].get(bt, 0))
                if take:
                    unit_ops.take_units(
                        state, state.systems[origin], _SPACE, player_id, bt, take,
                        UnitCause.REMOVED,
                    )
                    left -= take
            card[bt] = card.get(bt, 0) + n
            stored.append(f"{n} {unit_name(state, _registry(), player_id, bt)}")
    state.players[player_id].hero_ships = card
    if stored:
        ability_notes.note(state, player_id, f"leaders:{HERO}",
                           "places " + ", ".join(stored) + " onto this card")


def _fragment_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("kind") == _SPACE
        and player_id in (ctx.get("attacker"), ctx.get("defender"))  # phantom/2
        and leaders.is_ready(state, _registry(), player_id, HERO)
        and any(n > 0 for n in state.players[player_id].hero_ships.values())
    )


@on_event(
    GameEvent.COMBAT, Moment.START, HookSource(SOURCE_LEADER, HERO), optional=True,
    condition=_fragment_ready, covers=f"leaders:{HERO}",
    label="Homesick Phantom: Fragment Reality",
)
def fragment_reality(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Homesick Phantom - Fragment Reality: At the start of a space combat, you may purge this
    card to place all ships from this card into the active system (fleet pool at once, capacity
    at the end of the combat - phantom/3)."""
    position = str(ctx.get("position"))
    ships = {bt: n for bt, n in state.players[player_id].hero_ships.items() if n > 0}
    if not ships:
        raise ValueError("There are no ships on this card.")
    faction_components.pay_cost(state, _registry(), player_id, "leader", HERO, ctx)
    state.players[player_id].hero_ships = {}
    active_effects.add_effect(
        state, FRAGMENT_AREAS, Duration.TURN, owner=player_id,
        data={"areas": {position: "crimson_fragment"}, "silent": True},
    )
    for bt, n in sorted(ships.items()):
        unit_ops.place_units(state, state.systems[position], _SPACE, player_id, bt, n)
    ability_notes.note(state, player_id, f"leaders:{HERO}", "places " + ", ".join(
        f"{n} {unit_name(state, _registry(), player_id, bt)}" for bt, n in sorted(ships.items())
    ) + f" in system {position}")


# ======================================================================== Sever (promissory note)


def _unit_systems(state: GameState, player_id: str) -> list[str]:
    return [p for p in sorted(state.systems) if _has_units(state, player_id, p)]


@promissory_play.action_blocker(SEVER)
def _sever_blocker(
    state: GameState, _registry_: StaticDataRegistry, holder: str
) -> str | None:
    if not _unit_systems(state, holder):
        return "You have no units on the game board."
    return None


@register_effect_inputs(f"promissory_notes:{SEVER}")
def sever_inputs(
    state: GameState, _registry_: StaticDataRegistry, holder: str
) -> list[dict[str, Any]]:
    options = [_system_option(state, p) for p in _unit_systems(state, holder)]
    return [oi.choice("system", "System for the sever token", options, always=True)]


@register_effect(f"promissory_notes:{SEVER}")
def sever(
    state: GameState, _registry_: StaticDataRegistry, holder: str, params: Mapping[str, Any]
) -> None:
    """Sever: ACTION: Place this card faceup in your play area and place the sever token in a
    system that contains your units; wormholes in that system have no effect during movement."""
    position = str(params.get("system") or "")
    if position not in _unit_systems(state, holder):
        raise ValueError("Choose a system that contains your units.")
    owner = str(params.get("__owner"))
    faction_tokens.place(state, owner, faction_tokens.SEVER, position, _SPACE)
    active_effects.add_effect(
        state, SEVERED, Duration.GAME, owner=holder,
        data={"note": str(params.get("__note")), "from": owner, "silent": True},
    )


_SEVER_RULE = declare_rule_source("sever_token")


@register(POINT_MOVEMENT_WORMHOLES_BLOCKED, _SEVER_RULE, HookKind.FORBID,
          covers=f"promissory_notes:{SEVER}")
def sever_token(state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> set[str]:
    """Wormholes in the sever token's system - all of them (sever/2) - have no effect during
    movement, for every player."""
    severed = {
        position for position, system in state.systems.items()
        if faction_tokens.SEVER in system.faction_tokens.get(_SPACE, {})
    }
    ends = {ctx.get("position"), ctx.get("neighbor")}
    return set(movement_paths.WORMHOLE_TYPES) if severed & ends else set()


def _severed_mine(state: GameState, holder: str, _ctx: Mapping[str, Any]) -> bool:
    return bool(active_effects.effects_for(state, holder, SEVERED))


@on_event(
    GameEvent.PHASE, Moment.END, HookSource(rules_hooks.SOURCE_PROMISSORY, SEVER),
    where={"phase": "status"}, condition=_severed_mine, covers=f"promissory_notes:{SEVER}",
    label="Sever returns",
)
def sever_returns(state: GameState, holder: str, _ctx: Mapping[str, Any]) -> None:
    """Remove the sever token and return this card to the Rebellion player at the end of the
    status phase (an eliminated Rebellion: the note leaves the game - sever/3)."""
    for effect in active_effects.effects_for(state, holder, SEVERED):
        for position, system in sorted(state.systems.items()):
            if faction_tokens.SEVER in system.faction_tokens.get(_SPACE, {}):
                faction_tokens.remove(state, position, _SPACE, faction_tokens.SEVER)
        note, owner = str(effect.data["note"]), str(effect.data["from"])
        if note in state.players[holder].promissory_notes_in_play:
            if owner in state.players:
                promissory_notes.return_from_play(state, holder, owner, note)
            else:
                promissory_notes.remove_from_play(state, holder, note)
        active_effects.remove_effect(state, effect.id)


promissory_play.stays_after_elimination(SEVER)


# =============================================================== Resonance Generator (breakthrough)


@register(POINT_MOVEMENT_MOVE_VALUE, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH),
          HookKind.MODIFY, covers=f"breakthroughs:{BREAKTHROUGH}")
def resonance_speed(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """Resonance Generator: During your tactical actions, apply +1 to the move value of each of
    your ships that starts its movement in your home system or in a system that contains an active
    breach (also while this card is exhausted - resonance-generator/1)."""
    start = str(ctx.get("from") or "")
    if not start or state.active_system is None or state.active_player_id != player_id:
        return 0
    homes = board_graph.home_positions_by_player(state, _registry()).get(player_id, [])
    return _MOVE_BONUS if start in homes or breaches.has_active(state, start) else 0


def resonance_targets(state: GameState, player_id: str) -> list[str]:
    """Non-home systems with the player's units, when a breach can be placed at all."""
    if not breaches.can_place(state):
        return []
    return [
        p for p in _unit_systems(state, player_id)
        if not board_graph.is_home_system(state, _registry(), p)
    ]


@faction_components.blocker("breakthrough", BREAKTHROUGH)
def _resonance_blocker(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> str | None:
    if not breaches.positions(state) and not resonance_targets(state, player_id):
        return "There is no breach to flip and no system you can place a breach in."
    return None


@register_effect_inputs(f"breakthroughs:{BREAKTHROUGH}")
def resonance_inputs(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Flip OR place - the system on the MAP; the side only where both sides lie."""
    flips = breaches.positions(state)
    mixed = [
        p for p in flips
        if all(breaches.count(state.systems[p], side) > 0 for side in breaches.SIDES)
    ]
    fields = oi.exclusive_group(
        "mode",
        oi.choice("flip", "Flip a breach",
                  [_system_option(state, p) for p in flips], always=True),
        oi.choice("place", "Place an active breach",
                  [_system_option(state, p) for p in resonance_targets(state, player_id)],
                  always=True),
    )
    if mixed:
        fields.append(oi.choice(
            "side", "Breach to flip",
            [oi.option(side, f"{side.capitalize()} breach") for side in breaches.SIDES],
            when=oi.when_in("flip", *mixed),
        ))
    if any(item["key"] == "place" for item in fields):
        fields += source_input(state, when=oi.when_not_in("place"))
    return fields


@register_effect(f"breakthroughs:{BREAKTHROUGH}")
def resonance_generator(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Resonance Generator: ACTION: Exhaust this card to flip any breach or place an active breach
    in a non-home system that contains your units."""
    flip, place = str(params.get("flip") or ""), str(params.get("place") or "")
    if bool(flip) == bool(place):
        raise ValueError("Flip a breach or place an active breach.")
    if place:
        if place not in resonance_targets(state, player_id):
            raise ValueError("Choose a non-home system that contains your units.")
        place_breach(state, place, breaches.ACTIVE, params)
        detail = f"places an active breach in system {place}"
    else:
        system = state.systems.get(flip)
        sides = [s for s in breaches.SIDES if breaches.count(system, s) > 0]
        side = str(params.get("side") or "") if len(sides) > 1 else next(iter(sides), "")
        if side not in sides:
            raise ValueError("Choose a breach to flip.")
        new_side = breaches.flip(state, flip, side)
        detail = f"flips a breach in system {flip} ({new_side})"
    ability_notes.note(state, player_id, f"breakthroughs:{BREAKTHROUGH}", detail)
