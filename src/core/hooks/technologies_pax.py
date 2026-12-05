"""PAX versions of the ten generic technologies (R67 §67.8, T-0110).

A PAX game replaces these cards in place, so the official hooks are off and every shared clause
comes back as a registration for the replacement source (``variant=PAX``). Clauses whose text is
unchanged reuse the official function; only the difference is new code.

Cards: Antimass Deflectors, Graviton Laser System (core path in ``space_cannon``), Plasma Scoring,
Neural Motivator, Magen Defense Grid (rewritten), Sarween Tools, Duranium Armor, Assault Cannon,
Gravity Drive, Transit Diodes.

Gaps recorded in the ticket's ``## Decisions for review``: Sarween Tools' exhaust clause (needs a
production-form toggle), the PLANETARY SHIELD half of Graviton Laser System, and the Antimass
combo gates stay ownership reads because the PAX text keeps the clause.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    active_effects,
    board_graph,
    damage,
    exhaust,
    payment,
    rules_hooks,
    tech_effects,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.combat import resolve_unit_variant
from src.core.direct_move import GROUND_FORCES
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState
from src.core.hooks import technologies as official
from src.core.hooks import technologies_actions as actions
from src.core.hooks import technologies_combat as combat_hooks
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_BOMBARDMENT_EXTRA_DICE,
    POINT_COMBAT_AFB_EXTRA_DICE,
    POINT_COMBAT_DIRECT_HIT_IMMUNE,
    POINT_COMBAT_EXTRA_DICE,
    POINT_COMBAT_ROLL_MODIFIER,
    POINT_HAND_LIMIT,
    POINT_HOME_TREATED_PLANETS,
    POINT_MOVEMENT_ENTER_ASTEROIDS,
    POINT_MOVEMENT_MOVE_VALUE,
    POINT_PRODUCTION_COST,
    POINT_SPACE_CANNON_EXTRA_DICE,
    POINT_SPACE_CANNON_ROLL_MODIFIER,
    POINT_SPACE_CANNON_SHOOTER_MODIFIER,
    POINT_STATUS_ACTION_CARDS,
    SOURCE_EFFECT,
    SOURCE_TECHNOLOGY,
    HookKind,
    HookSource,
    on_event,
    register,
)
from src.core.tech_effects import TechContexts
from src.core.unit_catalog import is_space_unit

PAX = variants.BLACK_SPECTRUM

ANTIMASS = "amd"
GRAVITON = "gls"
PLASMA_SCORING = "ps"
NEURAL_MOTIVATOR = "nm"
MAGEN = "md"
SARWEEN = "st"
DURANIUM = "da"
ASSAULT_CANNON = "asc"
GRAVITY_DRIVE = "gd"
TRANSIT_DIODES = "td"
SD2 = "sd2"

# Effect keys (SOURCE_EFFECT) - the scopes expire with the round / tactical action.
ANTIMASS_RETREAT = "pax_amd_retreat"
ASSAULT_ROUND = "pax_asc_round"
_GRAVITY_RIFT = "GRAVITY_RIFT"
_SUPERNOVA = "SUPERNOVA"
_GROUND = GROUND_FORCES
_WAR_SUN = "warsun"
_FIGHTER = "fighter"


def _src(alias: str) -> HookSource:
    return HookSource(SOURCE_TECHNOLOGY, alias)


def _ready(state: GameState, player_id: str, alias: str) -> bool:
    player = state.players.get(player_id)
    return (
        player is not None
        and alias in player.technologies
        and alias not in player.exhausted_technologies
    )


def _participant(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return player_id in (ctx.get("attacker"), ctx.get("defender"))


def _opponent(player_id: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["defender"] if ctx.get("attacker") == player_id else ctx["attacker"])


def _unit(state: GameState, player_id: str, base_type: str) -> Any:
    """The player's unit variant (``None`` when the registry is not bound)."""
    registry = rules_hooks.bound_registry()
    player = state.players.get(player_id)
    if registry is None or player is None:
        return None
    return resolve_unit_variant(
        registry,
        player.faction,
        player.technologies,
        base_type,
        player.breakthrough_unlocked,
        player.breakthrough_flipped,
    )


# --- Shared clause: register the official function for the PAX version -------------------------


def _same_clause(
    point: str, alias: str, kind: HookKind, fn: Any
) -> None:
    register(point, _src(alias), kind, covers=f"technologies:{alias}", variant=PAX)(fn)


# --- Antimass Deflectors ----------------------------------------------------------------------


_same_clause(
    POINT_MOVEMENT_ENTER_ASTEROIDS, ANTIMASS, HookKind.PERMIT,
    official.antimass_enter_asteroids,
)
_same_clause(
    POINT_SPACE_CANNON_ROLL_MODIFIER, ANTIMASS, HookKind.MODIFY,
    official.antimass_space_cannon,
)


@on_event(
    GameEvent.RETREAT_DECLARED,
    Moment.AFTER,
    _src(ANTIMASS),
    condition=lambda _s, pid, ctx: ctx.get("player") == pid,
    covers=f"technologies:{ANTIMASS}",
    label="Antimass Deflectors: retreat penalty",
    variant=PAX,
)
def antimass_retreat_penalty(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Antimass PAX: announcing a retreat gives the opponent -2 to each combat roll this round.

    The penalty is a combat-round effect owned by the OPPONENT, so only their rolls see it.
    """
    if ctx.get("kind") not in (None, "space"):
        return
    opponent = _retreat_opponent(state, player_id, ctx)
    if opponent is None or opponent == player_id:
        return
    active_effects.add_effect(
        state, ANTIMASS_RETREAT, Duration.COMBAT_ROUND, owner=opponent,
        data={"by": player_id},
    )


def _retreat_opponent(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> str | None:
    """The other side of the combat: the event context, else the active combat."""
    if ctx.get("attacker") is not None and ctx.get("defender") is not None:
        return _opponent(player_id, ctx)
    combat = state.active_combat
    if combat is None:
        return None
    return combat.defender if combat.attacker == player_id else combat.attacker


@register(
    POINT_COMBAT_ROLL_MODIFIER,
    HookSource(SOURCE_EFFECT, ANTIMASS_RETREAT),
    HookKind.MODIFY,
)
def antimass_retreat_roll(
    _state: GameState, _player_id: str, ctx: Mapping[str, Any]
) -> int:
    """-2 to the opponent's combat rolls in the round in which the Antimass player retreated."""
    return -2 if ctx.get("kind", "space") == "space" else 0


# --- Graviton Laser System --------------------------------------------------------------------
# The +1 and the assignment rule live in ``core/space_cannon`` (the single Space Cannon roll
# point); this module only makes the PAX version exhaustable there.

# The official declaration in ``technologies_actions`` says the effect is a player option in the
# base rule. The PAX version is one too, so it needs its own declaration (the official one is off).
rules_hooks.declare_player_option(f"technologies:{GRAVITON}", variant=PAX)

# Partial: the PLANETARY SHIELD SUSTAIN DAMAGE clause has no hit-assignment model for structures
# (T-0110 follow-up). The +1 and the non-fighter assignment are coded in ``space_cannon``.
rules_hooks.declare_partial(
    f"technologies:{GRAVITON}",
    "PLANETARY SHIELD units gain SUSTAIN DAMAGE: no structure hit-assignment model yet",
    variant=PAX,
)


# --- Plasma Scoring ---------------------------------------------------------------------------


def _one_more_die(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
    return 1


for _point in (
    POINT_SPACE_CANNON_EXTRA_DICE,
    POINT_BOMBARDMENT_EXTRA_DICE,
    POINT_COMBAT_AFB_EXTRA_DICE,
):
    # PAX text: "when your units make a roll for a unit ability" - AFB, Space Cannon and
    # Bombardment (combat rolls are not a unit ability - F_argent, Trrakan Aun Zulok).
    register(
        _point, _src(PLASMA_SCORING), HookKind.MODIFY,
        covers=f"technologies:{PLASMA_SCORING}", variant=PAX,
    )(_one_more_die)


# --- Neural Motivator -------------------------------------------------------------------------


_same_clause(
    POINT_STATUS_ACTION_CARDS, NEURAL_MOTIVATOR, HookKind.MODIFY,
    official.neural_motivator_cards,
)


@register(
    POINT_HAND_LIMIT, _src(NEURAL_MOTIVATOR), HookKind.MODIFY,
    covers=f"technologies:{NEURAL_MOTIVATOR}", variant=PAX,
)
def neural_motivator_hand_limit(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> int:
    """Neural Motivator PAX: the action-card hand limit is increased by 2 (7 -> 9)."""
    return 2


# --- Magen Defense Grid -----------------------------------------------------------------------


@register(
    POINT_SPACE_CANNON_SHOOTER_MODIFIER, _src(MAGEN), HookKind.MODIFY,
    covers=f"technologies:{MAGEN}", variant=PAX,
)
def magen_space_cannon(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> int:
    """Magen PAX: +1 to the owner's Space Cannon rolls against units in the same system."""
    return 1


@register(
    POINT_COMBAT_DIRECT_HIT_IMMUNE, _src(MAGEN), HookKind.PERMIT,
    covers=f"technologies:{MAGEN}", variant=PAX,
)
def magen_war_sun(
    _state: GameState, _player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Magen PAX: opponent action cards cannot damage or destroy the owner's war suns."""
    return ctx.get("base_type") == _WAR_SUN


def _planetary_shield_units(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> int:
    """The player's units with PLANETARY SHIELD on the ground-combat planet."""
    system = state.systems.get(str(ctx.get("position") or ""))
    planet = str(ctx.get("planet") or "")
    if system is None or not planet:
        return 0
    units = system.planet_units.get(planet, {}).get(player_id, {})
    total = 0
    for base_type, count in units.items():
        unit = _unit(state, player_id, base_type)
        if count > 0 and unit is not None and unit.planetary_shield:
            total += count
    return total


def _magen_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if ctx.get("kind") != "ground" or not _participant(state, player_id, ctx):
        return False
    return _planetary_shield_units(state, player_id, ctx) > 0


@on_event(
    GameEvent.COMBAT,
    Moment.START,
    _src(MAGEN),
    condition=_magen_ready,
    covers=f"technologies:{MAGEN}",
    label="Magen Defense Grid: hits",
    variant=PAX,
)
def magen_hits(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Magen PAX: at the start of ground combat each PLANETARY SHIELD unit produces 1 hit.

    The hits are produced untyped; the hit owner assigns them in the normal ASSIGN step. One
    ``hit_targets`` entry cannot represent several different specific units, and N typed hits
    produced an impossible plan with two shields (T-0110 follow-up review): the normal ASSIGN
    step keeps every plan legal.
    """
    from src.core import battle  # local: battle imports the technology hooks

    opponent = _opponent(player_id, ctx)
    hits = _planetary_shield_units(state, player_id, ctx)
    if hits > 0:
        battle.add_start_hits(state, opponent, hits, label="Magen Defense Grid")


# --- Sarween Tools ----------------------------------------------------------------------------


_same_clause(
    POINT_PRODUCTION_COST, SARWEEN, HookKind.MODIFY, official.sarween_tools_cost
)


# --- Duranium Armor ---------------------------------------------------------------------------


def _pay_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, cost: int, hint: str
) -> list[dict[str, Any]]:
    """A resources payment (ready planets + trade goods) for one optional cost."""
    return payment.payment_inputs(
        state, registry, player_id, "resources", cost, hint=hint
    )


def _can_pay(
    state: GameState, registry: StaticDataRegistry, player_id: str, cost: int
) -> bool:
    return payment.can_pay(state, registry, player_id, "resources", cost)


def _pay(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    params: Mapping[str, Any],
    cost: int,
) -> None:
    payment.pay_cost(state, registry, player_id, params, "resources", cost)


def _pax_repairable(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> list[str]:
    """Damaged participating units; unlike the official card, a unit that used SUSTAIN DAMAGE
    this round stays repairable - it just costs 1 resource."""
    return combat_hooks._repairable(  # noqa: SLF001
        state, player_id, {**ctx, "sustained": {}}
    )


def _duranium_used(player_id: str, base_type: str, ctx: Mapping[str, Any]) -> int:
    return int(ctx.get("sustained", {}).get(player_id, {}).get(base_type, 0))


def _duranium_free(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> list[str]:
    """Repairable units that did not use SUSTAIN DAMAGE: the repair is free."""
    return [
        bt for bt in _pax_repairable(state, player_id, ctx)
        if _duranium_used(player_id, bt, ctx) == 0
    ]


def _duranium_paid(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> list[str]:
    """Repairable units that used SUSTAIN DAMAGE: the repair costs 1 resource."""
    return [
        bt for bt in _pax_repairable(state, player_id, ctx)
        if _duranium_used(player_id, bt, ctx) > 0
    ]


def _duranium_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if ctx.get("phase") != "combat" or not _participant(state, player_id, ctx):
        return False
    if _duranium_free(state, player_id, ctx):
        return True
    registry = rules_hooks.bound_registry()
    return (
        bool(_duranium_paid(state, player_id, ctx))
        and registry is not None
        and _can_pay(state, registry, player_id, 1)
    )


def duranium_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Which damaged unit to repair; the payment appears only when no free repair exists."""
    free = _duranium_free(state, player_id, ctx)
    repairable = free or _duranium_paid(state, player_id, ctx)
    inputs = [
        oi.choice(
            "unit",
            "Damaged unit to repair",
            [combat_hooks._unit_option(state, player_id, bt) for bt in repairable],  # noqa: SLF001
        )
    ]
    if free:
        return inputs
    return inputs + _pay_inputs(
        state, registry, player_id, 1,
        "1 resource: the unit used SUSTAIN DAMAGE this combat round.",
    )


@on_event(
    GameEvent.COMBAT_ROUND,
    Moment.END,
    _src(DURANIUM),
    where={"phase": "combat"},
    condition=_duranium_ready,
    covers=f"technologies:{DURANIUM}",
    label="Duranium Armor: repair",
    optional=True,
    inputs=duranium_inputs,
    variant=PAX,
)
def duranium_armor(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Duranium Armor PAX: may repair one unit; pay 1 resource if it used SUSTAIN DAMAGE."""
    registry = rules_hooks.bound_registry()
    system = state.systems.get(str(ctx["position"]))
    unit = ctx.get("params", {}).get("unit")
    if registry is None or system is None or unit is None:
        return
    used = int(ctx.get("sustained", {}).get(player_id, {}).get(unit, 0))
    if used > 0:
        _pay(state, registry, player_id, ctx.get("params", {}), 1)
    zone = "space" if ctx["kind"] == "space" else str(ctx["planet"])
    damage.set_damaged(
        system, zone, player_id, unit,
        damage.damaged_count(system, zone, player_id, unit) - 1,
    )


# --- Assault Cannon ---------------------------------------------------------------------------


on_event(
    GameEvent.COMBAT,
    Moment.START,
    _src(ASSAULT_CANNON),
    condition=combat_hooks._assault_cannon_ready,  # noqa: SLF001
    covers=f"technologies:{ASSAULT_CANNON}",
    label="Assault Cannon",
    inputs=combat_hooks.assault_cannon_inputs,
    decide=True,
    decider=combat_hooks._assault_cannon_victim,  # noqa: SLF001
    variant=PAX,
)(combat_hooks.assault_cannon)


def _assault_types(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> list[str]:
    """Non-fighter, non-ground-force types the player has in the space combat."""
    system = state.systems.get(str(ctx.get("position") or ""))
    if system is None:
        return []
    units = system.space_units.get(player_id, {})
    return [
        bt for bt, n in sorted(units.items())
        if n > 0 and bt != _FIGHTER and is_space_unit(bt)
    ]


def _asc_round_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("kind") == "space"
        and _participant(state, player_id, ctx)
        and _ready(state, player_id, ASSAULT_CANNON)
        and bool(_assault_types(state, player_id, ctx))
    )


def assault_round_inputs(
    state: GameState, _registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [
        oi.choice(
            "unit_type", "Unit type that rolls twice this round",
            [
                combat_hooks._unit_option(state, player_id, bt)  # noqa: SLF001
                for bt in _assault_types(state, player_id, ctx)
            ],
        )
    ]


@on_event(
    GameEvent.COMBAT_ROUND,
    Moment.START,
    _src(ASSAULT_CANNON),
    condition=_asc_round_ready,
    covers=f"technologies:{ASSAULT_CANNON}",
    label="Assault Cannon: roll twice",
    optional=True,
    inputs=assault_round_inputs,
    variant=PAX,
)
def assault_cannon_round(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Assault Cannon PAX: exhaust to make one unit type roll twice this combat round."""
    choice = str(ctx.get("params", {}).get("unit_type") or "")
    if choice not in _assault_types(state, player_id, ctx):
        raise ValueError("Choose a unit type in the active system.")
    exhaust.exhaust_technology(state, player_id, ASSAULT_CANNON)
    active_effects.add_effect(
        state, ASSAULT_ROUND, Duration.COMBAT_ROUND, owner=player_id,
        data={"base_type": choice},
    )


@register(POINT_COMBAT_EXTRA_DICE, HookSource(SOURCE_EFFECT, ASSAULT_ROUND), HookKind.MODIFY)
def assault_round_extra_dice(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Doubles the dice of the chosen type: one extra die per die it normally rolls."""
    if ctx.get("kind") != "space":
        return 0
    base_type = str(ctx.get("base_type") or "")
    if not any(
        e.data.get("base_type") == base_type
        for e in active_effects.effects_for(state, player_id, ASSAULT_ROUND)
    ):
        return 0
    unit = _unit(state, player_id, base_type)
    return int((unit.combat_die_count or 1) if unit is not None else 1)


# --- Gravity Drive ----------------------------------------------------------------------------


@register(
    POINT_MOVEMENT_MOVE_VALUE, _src(GRAVITY_DRIVE), HookKind.MODIFY,
    covers=f"technologies:{GRAVITY_DRIVE}", variant=PAX,
)
def gravity_drive_move(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Gravity Drive PAX: +1 to one ship's move, but only while the card is ready (exhausted)."""
    return 1 if ctx.get("boost") and _ready(state, player_id, GRAVITY_DRIVE) else 0


@on_event(
    GameEvent.SHIPS_MOVED,
    Moment.AFTER,
    _src(GRAVITY_DRIVE),
    condition=lambda s, pid, ctx: (
        ctx.get("player") == pid
        and bool(s.gravity_drive_used)
        and _ready(s, pid, GRAVITY_DRIVE)
    ),
    covers=f"technologies:{GRAVITY_DRIVE}",
    label="Gravity Drive: exhaust",
    variant=PAX,
)
def gravity_drive_exhaust(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Gravity Drive PAX: using the +1 exhausts the card."""
    exhaust.exhaust_technology(state, player_id, GRAVITY_DRIVE)


def _anomaly_route(state: GameState, ctx: Mapping[str, Any]) -> bool:
    """Did the move start, pass or end in a gravity rift, supernova or wormhole system?"""
    registry = rules_hooks.bound_registry()
    if registry is None:
        return False
    from src.core import state_grid  # local: avoids a heavy import at module load

    grid = state_grid.grid_from_state(state, registry)
    positions = {str(ctx.get("from") or ""), str(ctx.get("position") or "")}
    route = ctx.get("route") or []
    if isinstance(route, (list, tuple)):
        positions.update(str(p) for p in route)
    wormholes = grid.all_wormhole_positions()
    return any(
        position
        and (
            grid.anomalies_at(position) & {_GRAVITY_RIFT, _SUPERNOVA}
            or position in wormholes
        )
        for position in positions
    )


def _gravity_ready_again(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    registry = rules_hooks.bound_registry()
    return (
        ctx.get("player") == player_id
        and bool(state.gravity_drive_used)  # the +1 was used in this tactical action
        and GRAVITY_DRIVE in state.players[player_id].exhausted_technologies
        and registry is not None
        and _can_pay(state, registry, player_id, 1)
        and _anomaly_route(state, ctx)
    )


def gravity_ready_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return _pay_inputs(
        state, registry, player_id, 1,
        "Spend 1 resource to ready Gravity Drive after moving through an anomaly.",
    )


@on_event(
    GameEvent.SHIPS_MOVED,
    Moment.AFTER,
    _src(GRAVITY_DRIVE),
    condition=_gravity_ready_again,
    covers=f"technologies:{GRAVITY_DRIVE}",
    label="Gravity Drive: ready for 1 resource",
    optional=True,
    inputs=gravity_ready_inputs,
    variant=PAX,
)
def gravity_drive_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Gravity Drive PAX: after an anomaly move, pay 1 resource to ready the exhausted card."""
    registry = rules_hooks.bound_registry()
    if registry is None:
        return
    _pay(state, registry, player_id, ctx.get("params", {}), 1)
    exhaust.ready_technology(state, player_id, GRAVITY_DRIVE)


# --- Transit Diodes ---------------------------------------------------------------------------


# First clause: identical to the official text - reuse the official hooks for the PAX version.
for _event, _moment, _where, _condition, _covers in (
    (GameEvent.TURN, Moment.START, None, actions._td_turn_start, None),  # noqa: SLF001
    (
        GameEvent.PHASE, Moment.START, {"phase": "action"},
        actions._td_first_turn, f"technologies:{TRANSIT_DIODES}",  # noqa: SLF001
    ),
):
    on_event(
        _event, _moment, _src(TRANSIT_DIODES), optional=True, where=_where,
        condition=_condition, covers=_covers, label="Transit Diodes: move ground forces",
        inputs=actions.transit_diodes_inputs, variant=PAX,
    )(actions.transit_diodes)


def _td_ground_units(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> dict[str, int]:
    system = state.systems.get(str(ctx.get("position") or ""))
    planet = str(ctx.get("planet") or "")
    if system is None or not planet:
        return {}
    return {
        bt: n
        for bt, n in system.planet_units.get(planet, {}).get(player_id, {}).items()
        if bt in _GROUND and n > 0
    }


def _has_structure(state: GameState, player_id: str, units: Mapping[str, int]) -> bool:
    for base_type, count in units.items():
        if count <= 0:
            continue
        unit = _unit(state, player_id, base_type)
        if unit is not None and unit.is_structure:
            return True
    return False


def _td_structure_targets(
    state: GameState, player_id: str, *, exclude: tuple[str, str] | None = None
) -> list[tuple[str, str]]:
    """(system, planet) the player controls and that contains one of their structures.

    ``exclude`` drops the planet the ground combat is on: moving the forces there changes
    nothing, so that planet is never a legal answer.
    """
    found: list[tuple[str, str]] = []
    for position, system in sorted(state.systems.items()):
        for planet, owner in sorted(system.planet_owners.items()):
            if owner != player_id:
                continue
            if exclude is not None and (position, planet) == exclude:
                continue
            units = system.planet_units.get(planet, {}).get(player_id, {})
            if _has_structure(state, player_id, units):
                found.append((position, planet))
    return found


def _td_combat_place(ctx: Mapping[str, Any]) -> tuple[str, str]:
    return (str(ctx.get("position") or ""), str(ctx.get("planet") or ""))


def _td_combat_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("kind") == "ground"
        and _participant(state, player_id, ctx)
        and _ready(state, player_id, TRANSIT_DIODES)
        and bool(_td_ground_units(state, player_id, ctx))
        and bool(_td_structure_targets(state, player_id, exclude=_td_combat_place(ctx)))
    )


def td_combat_inputs(
    state: GameState, registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [
        oi.choice(
            "planet", "Planet with your structure to move your ground forces to",
            [
                oi.option(
                    f"{position}|{planet}",
                    f"{registry.planets[planet].name if planet in registry.planets else planet}"
                    f" ({position})",
                )
                for position, planet in _td_structure_targets(
                    state, player_id, exclude=_td_combat_place(ctx)
                )
            ],
        )
    ]


@on_event(
    GameEvent.COMBAT_ROUND,
    Moment.START,
    _src(TRANSIT_DIODES),
    condition=_td_combat_ready,
    covers=f"technologies:{TRANSIT_DIODES}",
    label="Transit Diodes: leave the ground combat",
    optional=True,
    inputs=td_combat_inputs,
    variant=PAX,
)
def transit_diodes_combat(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Transit Diodes PAX: before the round's dice, move all your ground forces in the combat
    to one planet you control that contains a structure."""
    source_position = str(ctx["position"])
    source_planet = str(ctx["planet"])
    raw = str(ctx.get("params", {}).get("planet") or "")
    dest_position, _, dest_planet = raw.partition("|")
    if (dest_position, dest_planet) not in _td_structure_targets(
        state, player_id, exclude=(source_position, source_planet)
    ):
        raise ValueError(
            "Choose another planet you control that contains a structure."
        )
    units = _td_ground_units(state, player_id, ctx)
    exhaust.exhaust_technology(state, player_id, TRANSIT_DIODES)
    source = state.systems[source_position]
    dest = state.systems.get(dest_position)
    if dest is None:
        return
    for base_type, count in sorted(units.items()):
        unit_ops.transfer_units(
            state, source, source_planet, dest, dest_planet, player_id, base_type, count,
        )
    from src.core import control  # local: keeps the module import graph small

    control.recompute_from_units(state, dest_position, dest_planet)


# --- Space Dock II ----------------------------------------------------------------------------


@register(
    POINT_HOME_TREATED_PLANETS,
    _src(SD2),
    HookKind.FORBID,
    covers=f"technologies:{SD2}",
    variant=PAX,
)
def space_dock_two_home(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> set[str]:
    """Space Dock II PAX: this space dock and this planet count as the owner's home system.

    The clause lives in the unit's PAX ability text (``board_graph.dock_home_planets``), so the
    hook is a registration of the card and the rule has ONE consumer (R67.7).
    """
    registry = rules_hooks.bound_registry()
    if registry is None:
        return set()
    return board_graph.dock_home_planets(state, registry, player_id)


# The dock's numbers (PRODUCTION +5, 4 fighters) and the unit cover card come from the data.
rules_hooks.declare_data_driven("units:spacedock2", variant=PAX)


# --- UI window indicators (R67 §67.8 points 3 and 7) ------------------------------------------


tech_effects.register_contexts(
    "amd", TechContexts(("movement", "spaceCannon", "combat")), variant=PAX
)
tech_effects.register_contexts(
    "gls", TechContexts(("spaceCannon", "combat"), exhausts=True), variant=PAX
)
tech_effects.register_contexts(
    "ps", TechContexts(("spaceCannon", "invasion", "combat")), variant=PAX
)
tech_effects.register_contexts("nm", TechContexts(("status",)), variant=PAX)
tech_effects.register_contexts(
    "md", TechContexts(("spaceCannon", "combat", "invasion")), variant=PAX
)
tech_effects.register_contexts("st", TechContexts(("production",)), variant=PAX)
tech_effects.register_contexts("sd2", TechContexts(("production",)), variant=PAX)
tech_effects.register_contexts("da", TechContexts(("combat",)), variant=PAX)
tech_effects.register_contexts(
    "asc", TechContexts(("combat",), exhausts=True), variant=PAX
)
tech_effects.register_contexts(
    "gd", TechContexts(("movement",), exhausts=True), variant=PAX
)
tech_effects.register_contexts(
    "td", TechContexts(("turn", "combat"), exhausts=True), variant=PAX
)
