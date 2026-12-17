"""PAX versions of the generic technologies (R67 §67.8, T-0110 and T-0111).

A PAX game replaces these cards in place, so the official hooks are off and every shared clause
comes back as a registration for the replacement source (``variant=PAX``). Clauses whose text is
unchanged reuse the official function; only the difference is new code.

Cards (T-0110): Antimass Deflectors, Graviton Laser System (core path in ``space_cannon``), Plasma
Scoring, Neural Motivator, Magen Defense Grid (rewritten), Sarween Tools, Duranium Armor, Assault
Cannon, Gravity Drive, Transit Diodes.
Cards (T-0111): Scanlink Drone Network, Psychoarchaeology, Predictive Intelligence, Dacxive
Animators, Sling Relay, Integrated Economy, Fleet Logistics, X-89 Bacterial Weapon, Hyper
Metabolism.

Gaps recorded in the tickets' ``## Decisions for review``: Sarween Tools' exhaust clause and X-89's
"half are not destroyed" clause stay un-automated (partial); the Antimass combo gates stay
ownership reads because the PAX text keeps the clause. Graviton's PLANETARY SHIELD SUSTAIN DAMAGE
is the ``combat.planetary_shield_sustain`` hook read by ``battle_units.hit_shields``; Integrated
Economy's fresh placement is the ``adjacent`` field of ``production.produce``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    battle_rerolls,
    board_graph,
    command_tokens,
    damage,
    destruction,
    direct_move,
    exhaust,
    fleet_pool,
    movement,
    movement_paths,
    payment,
    planet_stats,
    rules_hooks,
    ship_roles,
    tech_effects,
    technology,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.combat import resolve_unit_variant
from src.core.direct_move import GROUND_FORCES
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, ProductionGrant, TacticalStep
from src.core.hooks import technologies as official
from src.core.hooks import technologies_actions as actions
from src.core.hooks import technologies_choices as choices
from src.core.hooks import technologies_combat as combat_hooks
from src.core.hooks import technologies_passive as passive
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_BOMBARDMENT_EXTRA_DICE,
    POINT_COMBAT_AFB_EXTRA_DICE,
    POINT_COMBAT_BONUS_DICE,
    POINT_COMBAT_DIRECT_HIT_IMMUNE,
    POINT_COMBAT_EXTRA_DICE,
    POINT_COMBAT_PLANETARY_SHIELD,
    POINT_COMBAT_ROLL_MODIFIER,
    POINT_EXPLORATION_EXTRA_DRAW,
    POINT_HAND_LIMIT,
    POINT_HOME_TREATED_PLANETS,
    POINT_MOVEMENT_ENTER_ASTEROIDS,
    POINT_MOVEMENT_MOVE_VALUE,
    POINT_MOVEMENT_PASS_FOREIGN_SHIPS,
    POINT_PRODUCTION_COST,
    POINT_SPACE_CANNON_EXTRA_DICE,
    POINT_SPACE_CANNON_SHOOTER_MODIFIER,
    POINT_STATUS_ACTION_CARDS,
    POINT_TECHNOLOGY_READY_COST,
    POINT_TECHNOLOGY_SPECIALTY_FREE,
    POINT_TURN_ACTIONS,
    SOURCE_EFFECT,
    SOURCE_TECHNOLOGY,
    HookKind,
    HookSource,
    on_event,
    register,
    register_ability,
    register_ability_inputs,
    register_effect,
    register_effect_inputs,
)
from src.core.tech_effects import TechContexts
from src.core.unit_catalog import is_space_unit

PAX = variants.BLACK_SPECTRUM

ANTIMASS = "amd"
LIGHT_WAVE = official.LIGHT_WAVE_ALIAS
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
SCANLINK = "sdn"
PSYCHOARCHAEOLOGY = "pa"
PREDICTIVE = "pi"
DACXIVE = "dxa"
SLING_RELAY = "sr"
INTEGRATED = "ie"
FLEET_LOGISTICS = "fl"
X89 = "x89c4"
HYPER = "hm"

# Effect keys (SOURCE_EFFECT) - the scopes expire with the round / tactical action.
ANTIMASS_RETREAT = "pax_amd_retreat"
ASSAULT_ROUND = "pax_asc_round"
LIGHT_WAVE_MOVEMENT = "technologies:lwd:movement"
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


# Asteroid movement is the shared clause and stays passive (works while exhausted).
_same_clause(
    POINT_MOVEMENT_ENTER_ASTEROIDS, ANTIMASS, HookKind.PERMIT,
    official.antimass_enter_asteroids,
)
# PAX 1.1 (P9): the Space Cannon -1 is gone from the card (official only).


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
    """Antimass PAX: announcing a retreat gives the opponent -1 to each combat roll this round.

    The penalty is a combat-round effect owned by the OPPONENT, so only their rolls see it.
    It is passive and keeps working while the card is exhausted.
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
    """-1 to the opponent's combat rolls in the round in which the Antimass player retreated."""
    return -1 if ctx.get("kind", "space") == "space" else 0


def _anomaly_or_wormhole(state: GameState, position: str) -> bool:
    """Is the system an anomaly by the current game state or contains any wormhole?"""
    registry = rules_hooks.bound_registry()
    if registry is None or not position:
        return False
    from src.core import state_grid  # local: avoids a heavy import at module load

    grid = state_grid.grid_from_state(state, registry)
    return bool(grid.anomalies_at(position)) or position in grid.all_wormhole_positions()


def _combat_dice_options(
    state: GameState, owner: str
) -> list[dict[str, Any]]:
    """One option per combat die of ``owner`` in the current round."""
    combat = state.active_combat
    if combat is None:
        return []
    options: list[dict[str, Any]] = []
    for index, entry in enumerate(combat.rolls.get(owner, [])):
        name = str(entry.get("name", entry.get("baseType", "")))
        hits_on = int(entry.get("hitsOn") or 0)
        modifier = int(entry.get("modifier", 0))
        for die, value in enumerate(entry.get("dice", [])):
            hit = int(value) + modifier >= hits_on
            options.append(
                oi.option(
                    f"{index}:{die}",
                    f"{name}: {value} ({'hit' if hit else 'miss'})",
                    meta=oi.die_meta(int(value), hits_on, str(entry.get("baseType", ""))),
                )
            )
    return options


def _amd_reroll_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Defender's Antimass PAX reroll: space combat, after the attacker's combat roll,
    in an anomaly or a wormhole system, card ready, at least one attacker die."""
    combat = state.active_combat
    if combat is None or combat.kind != "space":
        return False
    if ctx.get("kind") != "combat":
        return False
    if combat.defender != player_id or ctx.get("player") != combat.attacker:
        return False
    if not _ready(state, player_id, ANTIMASS):
        return False
    return _anomaly_or_wormhole(state, combat.position)


def antimass_reroll_inputs(
    state: GameState, _registry: Any, _player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Up to 2 of the attacker's combat dice, chosen after seeing the roll."""
    combat = state.active_combat
    options = _combat_dice_options(state, combat.attacker) if combat is not None else []
    return [
        oi.multi(
            "dice", "Attacker's dice to reroll (up to 2)", options,
            1, max(1, min(2, len(options))),
        )
    ]


@on_event(
    GameEvent.COMBAT_ROLL,
    Moment.AFTER,
    _src(ANTIMASS),
    optional=True,
    condition=_amd_reroll_ready,
    inputs=antimass_reroll_inputs,
    covers=f"technologies:{ANTIMASS}",
    label="Antimass Deflectors: reroll up to 2 attacker dice",
    variant=PAX,
)
def antimass_reroll(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Antimass PAX: exhaust to reroll up to 2 of the attacker's combat rolls.

    Combat rolls only (never ANTI-FIGHTER BARRAGE or another unit ability); once per exhaust.
    """
    combat = state.active_combat
    if combat is None or combat.kind != "space" or combat.defender != player_id:
        raise ValueError("There is no space combat roll by an attacker against you.")
    attacker = combat.attacker
    raw = ctx.get("params", {}).get("dice") or []
    chosen: set[tuple[int, int]] = set()
    for item in raw:
        left, sep, right = str(item).partition(":")
        if not sep:
            raise ValueError(f"Unknown die: {item}")
        try:
            chosen.add((int(left), int(right)))
        except ValueError as exc:
            raise ValueError(f"Unknown die: {item}") from exc
    if not chosen or len(chosen) > 2:
        raise ValueError("Choose 1 or 2 of the attacker's dice to reroll.")
    position = combat.position
    exhaust.exhaust_technology(state, player_id, ANTIMASS)
    battle_rerolls.reroll_combat_dice(
        state, attacker, chosen, "antimass", "Antimass Deflectors", roller=player_id,
    )
    ability_notes.note(
        state, player_id, f"technologies:{ANTIMASS}",
        f"rerolled {len(chosen)} of the attacker's dice",
        position=position,
    )


# --- Light/Wave Deflector (PAX 1.1, P5) -------------------------------------------------------


def _lwd_has_movable_ships(state: GameState, player_id: str) -> bool:
    """At least one of the player's ships stands outside the active system."""
    for position, system in state.systems.items():
        if position == state.active_system:
            continue
        if any(
            count > 0 and is_space_unit(base_type)
            for base_type, count in system.space_units.get(player_id, {}).items()
        ):
            return True
    return False


def _lwd_exhaust_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """The movement-panel offer: own activation, Movement step, card ready, ships to move."""
    return (
        ctx.get("player") == player_id
        and state.active_player_id == player_id
        and state.tactical_step is TacticalStep.MOVEMENT
        and _ready(state, player_id, LIGHT_WAVE)
        and _lwd_has_movable_ships(state, player_id)
    )


@on_event(
    GameEvent.SYSTEM_ACTIVATED,
    Moment.AFTER,
    _src(LIGHT_WAVE),
    optional=True,
    condition=_lwd_exhaust_ready,
    covers=f"technologies:{LIGHT_WAVE}",
    label="Light/Wave Deflector: exhaust for this movement",
    variant=PAX,
)
def light_wave_exhaust(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> None:
    """Light/Wave Deflector PAX: exhaust for this movement; ships may pass foreign ships."""
    if not _ready(state, player_id, LIGHT_WAVE):
        raise ValueError("Light/Wave Deflector is not ready.")
    exhaust.exhaust_technology(state, player_id, LIGHT_WAVE)
    active_effects.add_effect(
        state, LIGHT_WAVE_MOVEMENT, Duration.TACTICAL_ACTION, owner=player_id,
        data={"silent": True},
    )


def _light_wave_movement_active(state: GameState, player_id: str) -> bool:
    """Is the card's exhausted permit for the current movement in force?"""
    return active_effects.has_effect(state, player_id, LIGHT_WAVE_MOVEMENT)


@register(
    POINT_MOVEMENT_PASS_FOREIGN_SHIPS,
    _src(LIGHT_WAVE),
    HookKind.PERMIT,
    covers=f"technologies:{LIGHT_WAVE}",
    variant=PAX,
)
def light_wave_pax_pass(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """Light/Wave Deflector PAX: pass other players' ships only in the exhausted movement."""
    return _light_wave_movement_active(state, player_id)


def _lwd_passed_systems(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> list[str]:
    """Distinct systems containing other players' ships that the ships moved through."""
    route = ctx.get("route")
    if not isinstance(route, (list, tuple)) or len(route) < 2:
        route = [str(ctx.get("from") or ""), str(ctx.get("position") or "")]
    passed: list[str] = []
    for node in route[1:-1]:
        position = str(node)
        if position and position not in passed and movement_paths._ships_of_other_players(  # noqa: SLF001
            state, position, player_id
        ):
            passed.append(position)
    return passed


def _lwd_ready_condition(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    if ctx.get("player") != player_id:
        return False
    player = state.players.get(player_id)
    if (
        player is None
        or LIGHT_WAVE not in player.exhausted_technologies
        or not active_effects.has_effect(state, player_id, LIGHT_WAVE_MOVEMENT)
    ):
        return False
    cost = len(_lwd_passed_systems(state, player_id, ctx))
    if cost == 0:
        return True
    registry = rules_hooks.bound_registry()
    return registry is not None and _can_pay(state, registry, player_id, cost)


def light_wave_ready_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    cost = len(_lwd_passed_systems(state, player_id, ctx))
    if cost <= 0:
        return []
    return _pay_inputs(
        state, registry, player_id, cost,
        f"Spend {cost} resource(s) to ready Light/Wave Deflector "
        f"({cost} passed system(s) with other players' ships).",
    )


@on_event(
    GameEvent.SHIPS_MOVED,
    Moment.AFTER,
    _src(LIGHT_WAVE),
    optional=True,
    condition=_lwd_ready_condition,
    covers=f"technologies:{LIGHT_WAVE}",
    label="Light/Wave Deflector: ready for 1 resource per passed system",
    inputs=light_wave_ready_inputs,
    variant=PAX,
)
def light_wave_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Light/Wave Deflector PAX: after the movement, ready it by normal payment."""
    registry = rules_hooks.bound_registry()
    cost = len(_lwd_passed_systems(state, player_id, ctx))
    if cost:
        if registry is None:
            return
        _pay(state, registry, player_id, ctx.get("params", {}), cost)
    exhaust.ready_technology(state, player_id, LIGHT_WAVE)
    active_effects.remove_by_key(state, LIGHT_WAVE_MOVEMENT, owner=player_id)


@on_event(
    GameEvent.SHIPS_MOVED,
    Moment.AFTER,
    _src(LIGHT_WAVE),
    condition=lambda s, pid, ctx: (
        ctx.get("player") == pid
        and active_effects.has_effect(s, pid, LIGHT_WAVE_MOVEMENT)
    ),
    variant=PAX,
)
def light_wave_end_movement(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> None:
    """Light/Wave Deflector PAX: the permit covers exactly one movement (one SHIPS_MOVED event).

    Runs after the ready offer hook has captured this movement, so a declined (or accepted)
    ready answer leaves no permit behind for a second move in the same tactical action.
    """
    active_effects.remove_by_key(state, LIGHT_WAVE_MOVEMENT, owner=player_id)


# --- Graviton Laser System --------------------------------------------------------------------
# The +1 and the assignment rule live in ``core/space_cannon`` (the single Space Cannon roll
# point); this module only makes the PAX version exhaustable there.

# The official declaration in ``technologies_actions`` says the effect is a player option in the
# base rule. The PAX version is one too, so it needs its own declaration (the official one is off).
rules_hooks.declare_player_option(f"technologies:{GRAVITON}", variant=PAX)


@register(
    POINT_COMBAT_PLANETARY_SHIELD, _src(GRAVITON), HookKind.PERMIT,
    covers=f"technologies:{GRAVITON}", variant=PAX,
)
def graviton_planetary_shield(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """Graviton PAX: your units with PLANETARY SHIELD gain SUSTAIN DAMAGE, and with it they cancel
    a hit produced against any of your units in that system (``battle_units.hit_shields``)."""
    return True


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
    state: GameState, _player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Magen PAX: +1 to the owner's Space Cannon rolls against units in the same system.

    A shooter firing from another system (a deep-space-cannon PDS next door) gets nothing
    (C_technology magen-defense-grid 3); ``roll_cannon`` passes the shooter's own position.
    """
    return 1 if str(ctx.get("position") or "") == str(state.active_system or "") else 0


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


_MAGEN_DAMAGED = ":damaged"  # an option value for a damaged instance (as Magen ΩΩ)


def _magen_hit_options(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The opponent's ground forces to aim a hit at: one option per type and damage state.

    The same list Magen Defense Grid ΩΩ offers (``technologies_combat.magen_inputs``): the owner
    of the technology names a SPECIFIC unit, so a damaged mech is a different target than an
    undamaged one (C_technology).
    """
    opponent = _opponent(player_id, ctx)
    options: list[dict[str, Any]] = []
    for (base_type, hurt), count in combat_hooks._magen_targets(
        state, player_id, ctx
    ).items():
        option = combat_hooks._unit_option(state, opponent, base_type, count)
        option["meta"]["damaged"] = hurt
        if hurt:
            option["value"] = option["id"] = f"{base_type}{_MAGEN_DAMAGED}"
            option["label"] = f"{option['label']} (damaged)"
        options.append(option)
    return options


def magen_hit_inputs(
    state: GameState, _registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """PAX Magen Defense Grid: one target field per hit, answered by the technology's owner."""
    hits = _planetary_shield_units(state, player_id, ctx)
    fields: list[dict[str, Any]] = []
    for hit in range(1, hits + 1):
        label = (
            "Opponent's ground force you assign the hit to"
            if hits == 1
            else f"Opponent's ground force you assign hit {hit} to"
        )
        fields.append(oi.choice(
            f"target_{hit}", label, _magen_hit_options(state, player_id, ctx),
            "Each PLANETARY SHIELD unit produces 1 hit; assign it to 1 of your opponent's "
            "ground forces.",
            # Druga klauzula obowiązkowa: gracz ją WIDZI, nawet gdy cel jest jeden (jak ΩΩ).
            always=True,
        ))
    return fields


@on_event(
    GameEvent.COMBAT,
    Moment.START,
    _src(MAGEN),
    condition=_magen_ready,
    covers=f"technologies:{MAGEN}",
    label="Magen Defense Grid: hits",
    inputs=magen_hit_inputs,
    decide=True,
    variant=PAX,
)
def magen_hits(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Magen PAX: at the start of ground combat each PLANETARY SHIELD unit produces 1 hit.

    The technology's owner picks which opposing ground force takes each hit (type and damage
    state), exactly as Magen Defense Grid ΩΩ does (``technologies_combat.magen_hit``): the typed
    requirement goes into ``hit_targets`` and the target's owner only decides there whether it
    cancels the hit with SUSTAIN DAMAGE (``battle.add_start_hits(..., per_type=, chooser=)``).
    """
    from src.core import battle  # local: battle imports the technology hooks

    opponent = _opponent(player_id, ctx)
    hits = _planetary_shield_units(state, player_id, ctx)
    if hits <= 0:
        return
    targets = combat_hooks._magen_targets(state, player_id, ctx)
    params = ctx.get("params") or {}
    per_type: dict[str, int] = {}
    for hit in range(1, hits + 1):
        raw = str(params.get(f"target_{hit}") or "")
        hurt = raw.endswith(_MAGEN_DAMAGED)
        base_type = raw[: -len(_MAGEN_DAMAGED)] if hurt else raw
        if (base_type, hurt) not in targets:
            raise ValueError("Choose 1 of your opponent's ground forces in this combat.")
        key = f"{base_type}:{'damaged' if hurt else 'undamaged'}"
        per_type[key] = per_type.get(key, 0) + 1
    battle.add_start_hits(
        state, opponent, hits, per_type=per_type, chooser=player_id,
        label="Magen Defense Grid",
    )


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


def _assault_round_matches(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    base_type = str(ctx.get("base_type") or "")
    return any(
        e.data.get("base_type") == base_type
        for e in active_effects.effects_for(state, player_id, ASSAULT_ROUND)
    )


def _other_modify_sum(
    point: str, state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> int:
    """The MODIFY sum of every hook at ``point`` except Assault Cannon's own round effect."""
    own = HookSource(SOURCE_EFFECT, ASSAULT_ROUND)
    return sum(
        int(hook.fn(state, player_id, ctx))
        for hook in rules_hooks.hooks_at(point, state, player_id)
        if hook.kind is HookKind.MODIFY and hook.source != own
    )


@register(POINT_COMBAT_EXTRA_DICE, HookSource(SOURCE_EFFECT, ASSAULT_ROUND), HookKind.MODIFY)
def assault_round_extra_dice(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Rolls twice: one extra die per die the unit normally rolls, bonus dice included
    (C_technology assault-cannon 6) - the unit's base dice plus any extra dice other
    effects grant it, so the total doubles."""
    if ctx.get("kind") != "space" or not _assault_round_matches(state, player_id, ctx):
        return 0
    unit = _unit(state, player_id, str(ctx.get("base_type") or ""))
    base_dice = int((unit.combat_die_count or 1) if unit is not None else 1)
    return base_dice + _other_modify_sum(POINT_COMBAT_EXTRA_DICE, state, player_id, ctx)


@register(POINT_COMBAT_BONUS_DICE, HookSource(SOURCE_EFFECT, ASSAULT_ROUND), HookKind.MODIFY)
def assault_round_bonus_dice(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Bonus dice roll twice too: matching the other bonus-dice grants for the group."""
    if ctx.get("kind") != "space" or not _assault_round_matches(state, player_id, ctx):
        return 0
    return _other_modify_sum(POINT_COMBAT_BONUS_DICE, state, player_id, ctx)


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


# --- Scanlink Drone Network -------------------------------------------------------------------


# First clause: identical to the official text - reuse the official offer and effect.
on_event(
    GameEvent.SYSTEM_ACTIVATED,
    Moment.AFTER,
    _src(SCANLINK),
    optional=True,
    condition=actions._scanlink_ready,  # noqa: SLF001
    covers=f"technologies:{SCANLINK}",
    label="Scanlink Drone Network: explore a planet",
    inputs=actions.scanlink_inputs,
    variant=PAX,
)(actions.scanlink)


def _planet_structure_count(state: GameState, player_id: str, planet: str) -> int:
    """The player's structures on ``planet`` (the planet's zone, whichever system holds it)."""
    for system in state.systems.values():
        units = system.planet_units.get(planet, {}).get(player_id, {})
        if not units:
            continue
        return sum(
            count for base_type, count in units.items()
            if count > 0 and _has_structure(state, player_id, {base_type: count})
        )
    return 0


def _scanlink_extra_ok(state: GameState, player_id: str, planet: str) -> bool:
    return (
        _ready(state, player_id, SCANLINK)
        and _planet_structure_count(state, player_id, planet) >= 2
    )


@register(
    POINT_EXPLORATION_EXTRA_DRAW, _src(SCANLINK), HookKind.PERMIT,
    covers=f"technologies:{SCANLINK}", variant=PAX,
)
def scanlink_extra_draw(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Scanlink PAX: exploring a planet with 2+ of your structures may draw 1 additional card."""
    return _scanlink_extra_ok(state, player_id, str(ctx.get("planet") or ""))


@register(
    POINT_EXPLORATION_EXTRA_DRAW, _src(SCANLINK), HookKind.PERSISTENT,
    covers=f"technologies:{SCANLINK}", variant=PAX,
)
def scanlink_extra_draw_cost(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Scanlink PAX: the additional card exhausts the card (commit before the draw).

    Only when Scanlink's own permit is what allows that extra draw: another free source (Naaz-
    Rokha Distant Suns, ``hooks/factions/naaz.py``) leaves the card ready (T-0111 review).
    """
    if not ctx.get("extra"):
        return
    planet = str(ctx.get("planet") or "")
    if _scanlink_extra_ok(state, player_id, planet) and not _other_extra_draw_permit(
        state, player_id, ctx
    ):
        exhaust.exhaust_technology(state, player_id, SCANLINK)


def _other_extra_draw_permit(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Does another card allow this extra draw without paying Scanlink's exhaust cost?"""
    return any(
        hook.kind is HookKind.PERMIT
        and hook.source != _src(SCANLINK)
        and bool(hook.fn(state, player_id, ctx))
        for hook in rules_hooks.hooks_at(POINT_EXPLORATION_EXTRA_DRAW, state, player_id)
    )


# --- Psychoarchaeology ------------------------------------------------------------------------


# First clause: identical to the official text ("use specialties without exhausting planets").
_same_clause(
    POINT_TECHNOLOGY_SPECIALTY_FREE, PSYCHOARCHAEOLOGY, HookKind.PERMIT,
    passive.psychoarchaeology_specialties,
)


def _specialty_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, Counter[str]]:
    """``{planet: {color: count}}`` on the player's controlled planets (Tiamat counts 2)."""
    player = state.players.get(player_id)
    if player is None:
        return {}
    found: dict[str, Counter[str]] = {}
    for planet in player.controlled_planets:
        stats = planet_stats.planet_stats(state, registry, planet)
        colors: Counter[str] = Counter()
        for specialty in (stats.tech_specialties or []) if stats else []:
            colors[specialty.upper()] += 1
        if colors:
            found[planet] = colors
    return found


def _matching_specialties(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> Counter[str]:
    """How many specialties of each color the player controls (prerequisite limit)."""
    counts: Counter[str] = Counter()
    for colors in _specialty_planets(state, registry, player_id).values():
        counts.update(colors)
    return counts


def _pa_ready_planets(state: GameState, player_id: str) -> list[str]:
    """Any ready planet the player controls, with or without a technology specialty."""
    player = state.players.get(player_id)
    if player is None:
        return []
    exhausted = set(player.exhausted_planets)
    return sorted({planet for planet in player.controlled_planets if planet not in exhausted})


def _pa_targets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str, str]]:
    """``(planet, technology, color)`` the PAX ability can resolve now."""
    player = state.players.get(player_id)
    if player is None or PSYCHOARCHAEOLOGY not in player.technologies:
        return []
    if PSYCHOARCHAEOLOGY in player.exhausted_technologies:
        return []
    planets = _pa_ready_planets(state, player_id)
    if not planets:
        return []
    matching = _matching_specialties(state, registry, player_id)
    found: list[tuple[str, str, str]] = []
    for tech_id in sorted(player.technologies):
        if tech_id not in player.exhausted_technologies:
            continue  # only an exhausted technology can be chosen (P7)
        if tech_id == PSYCHOARCHAEOLOGY:
            continue  # never itself: it is exhausted as the cost of this very ability
        tech = registry.technologies.get(tech_id)
        color = technology.tech_color(tech) if tech is not None else None
        if tech is None or color is None:
            continue
        # 1 matching-colour specialty per prerequisite, minimum 1; every controlled planet
        # (exhausted ones and the planet paid as the cost included) counts its specialties.
        required = max(technology.prerequisites(tech).get(color, 0), 1)
        if matching[color] < required:
            continue
        if not payment.can_ready_tech(state, registry, player_id, tech_id):
            continue  # PAX Hyper Metabolism is offered only when its cost can be paid
        for planet in planets:
            found.append((planet, tech_id, color))
    return found


@register_ability_inputs(PSYCHOARCHAEOLOGY, variant=PAX)
def psychoarchaeology_pax_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Any ready planet the player controls and one exhausted technology to ready."""
    targets = _pa_targets(state, registry, player_id)
    options = []
    for planet, tech_id, color in targets:
        planet_name = registry.planets[planet].name if planet in registry.planets else planet
        tech = registry.technologies.get(tech_id)
        options.append(
            oi.option(
                f"{planet}|{tech_id}",
                f"{planet_name} ({color.title()}) - ready {tech.name if tech else tech_id}",
                meta={"planet": planet, "technology": tech_id},
            )
        )
    inputs = [
        oi.choice("target", "Planet to exhaust and technology to ready", options)
    ]
    # A costly target (PAX Hyper Metabolism) shows its payment only when chosen.
    blocks: dict[int, list[str]] = {}
    for planet, tech_id, _color in targets:
        cost = exhaust.ready_cost(state, player_id, tech_id)
        if cost:
            blocks.setdefault(cost, []).append(f"{planet}|{tech_id}")
    for _cost, values in sorted(blocks.items()):
        tech_ids = [value.partition("|")[2] for value in values]
        inputs += payment.ready_payment_inputs(
            state, registry, player_id, tech_ids,
            when=oi.when_in("target", *values),
        )
    return inputs


@register_ability(PSYCHOARCHAEOLOGY, variant=PAX)
def psychoarchaeology_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Psychoarchaeology PAX: exhaust the card and 1 ready planet to ready 1 exhausted
    technology whose colour has 1 matching specialty per prerequisite (minimum 1).

    This counts as using those specialties for SYNERGY and other game effects; the ready card
    needs no separate payment.
    """
    if state.phase.name != "ACTION" or state.active_player_id != player_id:
        raise ValueError("Psychoarchaeology can be used only during your own turn.")
    if (
        state.pending_window is not None
        or state.pending_offers
        or state.pending_strategy is not None
        or state.active_combat is not None
        or state.exploration is not None
        or state.production_grant is not None
    ):
        raise ValueError("Finish resolving the current ability first.")
    raw = str(params.get("target") or "")
    planet, _, tech_id = raw.partition("|")
    if (planet, tech_id) not in {(p, t) for p, t, _c in _pa_targets(state, registry, player_id)}:
        raise ValueError(
            "Choose a ready planet you control and an exhausted technology with matching "
            "specialties."
        )
    cost = payment.pay_ready_cost(state, registry, player_id, params, tech_id)
    exhaust.exhaust_technology(state, player_id, PSYCHOARCHAEOLOGY)
    exhaust.exhaust_planets(state, player_id, [planet])
    exhaust.ready_technology(state, player_id, tech_id, paid=cost)


# --- Predictive Intelligence ------------------------------------------------------------------


# First clause: identical to the official text - reuse the official offer and effect.
on_event(
    GameEvent.TURN,
    Moment.END,
    _src(PREDICTIVE),
    optional=True,
    condition=lambda s, pid, ctx: ctx.get("player") == pid and _ready(s, pid, PREDICTIVE),
    covers=f"technologies:{PREDICTIVE}",
    label="Predictive Intelligence: redistribute command tokens",
    inputs=actions.predictive_intelligence_inputs,
    variant=PAX,
)(actions.predictive_intelligence)


# The second clause (1 vote per structure, exhausted up front, readied on a resolved outcome)
# lives in ``agenda_phase.cast_vote`` / ``_resolve``: the vote form is not a hook offer.

# --- Dacxive Animators ------------------------------------------------------------------------


def _dxa_marker_key() -> str:
    return f"technologies:{DACXIVE}"


def _dxa_action_id(state: GameState, player_id: str) -> int:
    """The current game action's counter (the active player's; own turns for fallback)."""
    actor = state.active_player_id or player_id
    player = state.players.get(actor) or state.players.get(player_id)
    return int(player.actions_this_turn) if player is not None else 0


def _dxa_used(state: GameState, player_id: str) -> bool:
    """Was the effect already resolved in this action (once per action in total)?"""
    action = _dxa_action_id(state, player_id)
    actor = state.active_player_id or player_id
    return any(
        int(effect.data.get("action", -1)) == action
        and str(effect.data.get("actor", "")) == actor
        for effect in active_effects.effects_for(state, player_id, _dxa_marker_key())
    )


def _dxa_mark(state: GameState, player_id: str) -> None:
    active_effects.add_effect(
        state, _dxa_marker_key(), Duration.TURN, owner=player_id,
        data={
            "action": _dxa_action_id(state, player_id),
            "actor": state.active_player_id or player_id,
            "silent": True,
        },
    )


def _dxa_available(state: GameState, player_id: str) -> bool:
    from src.core import production  # local: production imports the hooks package

    if (
        DACXIVE not in state.players[player_id].technologies
        or _dxa_used(state, player_id)
    ):
        return False
    left = production.reinforcements_left(state, player_id, "infantry")
    return left is None or left > 0


def _dxa_win_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    planet = str(ctx.get("planet") or "")
    return (
        choices._won_ground_combat(state, player_id, ctx)  # noqa: SLF001
        and planet not in ("", "space")
        and state.systems.get(str(ctx.get("position") or "")) is not None
        and _dxa_available(state, player_id)
    )


def _dxa_place(
    state: GameState, player_id: str, system: Any, planet: str
) -> None:
    unit_ops.place_units(state, system, planet, player_id, "infantry", 1)
    _dxa_mark(state, player_id)
    ability_notes.note(
        state, player_id, f"technologies:{DACXIVE}",
        "places 1 infantry from reinforcements", position=system.position, planet=planet,
        units={"infantry": 1},
    )


@on_event(
    GameEvent.COMBAT_WON,
    Moment.AFTER,
    _src(DACXIVE),
    optional=True,
    condition=_dxa_win_ready,
    covers=f"technologies:{DACXIVE}",
    label="Dacxive Animators: place 1 infantry",
    variant=PAX,
)
def dacxive_pax_win(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Dacxive PAX: after winning a ground combat place 1 infantry from reinforcements on that
    planet (once per action in total, shared with the destroyed-infantry clause)."""
    system = state.systems.get(str(ctx.get("position") or ""))
    planet = str(ctx.get("planet") or "")
    if system is None:
        return
    _dxa_place(state, player_id, system, planet)


def _dxa_destroyed_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id  # "YOUR infantry": not another player's loss
        and ctx.get("base_type") == "infantry"
        and ctx.get("zone") not in (None, "space")
        and int(ctx.get("count") or 0) > 0
        and _dxa_available(state, player_id)
        and (state.systems.get(str(ctx.get("position") or "")) is not None)
    )


@on_event(
    GameEvent.UNIT_DESTROYED,
    Moment.AFTER,
    _src(DACXIVE),
    optional=True,
    condition=_dxa_destroyed_ready,
    covers=f"technologies:{DACXIVE}",
    label="Dacxive Animators: place 1 infantry",
    variant=PAX,
)
def dacxive_pax_destroyed(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Dacxive PAX: when your infantry on a planet is destroyed, place 1 infantry from
    reinforcements on it (once per action in total, one trigger per destruction event)."""
    system = state.systems.get(str(ctx.get("position") or ""))
    planet = str(ctx.get("zone") or "")
    if system is None:
        return
    _dxa_place(state, player_id, system, planet)


# --- Sling Relay ------------------------------------------------------------------------------


def _sr_grant(player_id: str, position: str, *, doubled: bool) -> ProductionGrant:
    """Sling Relay PAX: 1 ship; an adjacent placement costs double."""
    return ProductionGrant(
        player_id=player_id, position=position, units=1, free=True, ships_only=True,
        source="Sling Relay", mandatory=True,
        cost_multiplier=2.0 if doubled else 1.0,
    )


def _sr_adjacent(state: GameState, player_id: str, position: str) -> list[str]:
    """Adjacent systems that contain the player's units or a planet the player controls."""
    from src.core import production  # local: production imports the hooks package

    grid = board_graph.bound_grid()
    if grid is None:
        return []
    found: list[str] = []
    for dest in sorted(board_graph.neighbors_for_player(state, grid, player_id, position)):
        system = state.systems.get(dest)
        if system is None:
            continue
        own_planets = any(owner == player_id for owner in system.planet_owners.values())
        if production.has_units_at(state, player_id, dest) or own_planets:
            found.append(dest)
    return found


def _sr_options(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    from src.core import production  # local: production imports the hooks package

    options: list[dict[str, Any]] = []
    for position in actions._dock_systems(state, player_id):  # noqa: SLF001
        if production.producible_ships(state, registry, player_id, _sr_grant(
            player_id, position, doubled=False
        )):
            options.append(oi.option(position, f"System {position} (your space dock)"))
        for dest in _sr_adjacent(state, player_id, position):
            if not production.producible_ships(state, registry, player_id, _sr_grant(
                player_id, dest, doubled=True
            )):
                continue
            options.append(
                oi.option(
                    f"{position}>{dest}",
                    f"System {position} - place in adjacent system {dest} (cost doubled)",
                    meta={"position": position, "adjacent": dest},
                )
            )
    return [oi.choice("system", "System to produce the ship in", options)]


@register_effect_inputs(f"technologies:{SLING_RELAY}", variant=PAX)
def sling_relay_pax_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    return _sr_options(state, registry, player_id)


@register_effect(f"technologies:{SLING_RELAY}", variant=PAX)
def sling_relay_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Sling Relay PAX: exhaust to produce 1 ship at a dock, or in an adjacent system that has
    your units or a planet you control (then the ship's cost is doubled)."""
    from src.core import production  # local: production imports the hooks package

    if not _ready(state, player_id, SLING_RELAY):
        raise ValueError("Sling Relay is not ready.")
    if state.production_grant is not None:
        raise ValueError("Another production is still open - finish it first.")
    raw = str(params.get("system") or "")
    dock, _, dest = raw.partition(">")
    if dock not in actions._dock_systems(state, player_id):  # noqa: SLF001
        raise ValueError("Choose a system that contains one of your space docks.")
    if dest and dest not in _sr_adjacent(state, player_id, dock):
        raise ValueError(
            "Choose an adjacent system that contains your units or a planet you control."
        )
    position = dest or dock
    grant = _sr_grant(player_id, position, doubled=bool(dest))
    if not production.producible_ships(state, registry, player_id, grant):
        raise ValueError(
            "Sling Relay: no ship can be produced there now (resources, trade goods, "
            "reinforcements or blockade)."
        )
    exhaust.exhaust_technology(state, player_id, SLING_RELAY)
    state.production_grant = grant


# --- Integrated Economy -----------------------------------------------------------------------


def _ie_units(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, tuple[str, Any]]:
    """``"position|zone|base type" -> (position, producer)``: units using PRODUCTION."""
    from src.core import production  # local: production imports the hooks package

    found: dict[str, tuple[str, Any]] = {}
    for position in sorted(state.systems):
        for producer in production.producers(state, registry, player_id, position):
            key = f"{position}|{producer.zone}|{producer.base_type}"
            found[key] = (position, producer)
    return found


@register_effect_inputs(f"technologies:{INTEGRATED}", variant=PAX)
def integrated_economy_pax_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    from src.core.hooks import card_labels  # local: avoids a hooks import cycle

    options: list[dict[str, Any]] = []
    for value, (position, producer) in _ie_units(state, registry, player_id).items():
        where = card_labels.describe_system(state, registry, position)
        planet = None if producer.zone == "space" else producer.zone
        if producer.base_type in registry.planets:  # planet PRODUCTION (Custodia Vigilia, Aerie)
            options.append(oi.option(
                value,
                f"{card_labels.planet_name(registry, producer.base_type)} "
                f"(PRODUCTION {producer.per_unit}) - {where}",
                meta={"position": position, "planet": producer.base_type},
            ))
            continue
        name = fleet_pool.unit_name(state, registry, player_id, producer.base_type)
        options.append(oi.option(
            value,
            f"{name} (PRODUCTION {producer.per_unit}) - {where}",
            meta=oi.unit_at(
                state, player_id, producer.base_type, position=position, planet=planet
            ),
        ))
    if (
        not _ready(state, player_id, INTEGRATED)
        or not options
        or not _can_pay(state, registry, player_id, 2)
    ):
        # The ACTION costs 2 resources: without a payable unit there is no legal answer, so
        # the technology form must not offer the use.
        return [oi.choice("unit", "Unit whose PRODUCTION you use", [])]
    inputs = [oi.choice("unit", "Unit whose PRODUCTION you use", options, always=True)]
    inputs += _pay_inputs(
        state, registry, player_id, 2,
        "Spend 2 resources to use the PRODUCTION ability of 1 of your units.",
    )
    return inputs


@register_effect(f"technologies:{INTEGRATED}", variant=PAX)
def integrated_economy_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Integrated Economy PAX ACTION: exhaust the card and spend 2 resources to use the
    PRODUCTION ability of 1 of your units in 1 system (no command token; Sarween Tools applies).

    The fresh-placement clause ("for every 2 structures place 1 produced unit in an adjacent
    system") is the ``adjacent`` field of ``production.produce`` (``production.
    integrated_economy_allowance`` is its ONE limit).
    """
    if not _ready(state, player_id, INTEGRATED):
        raise ValueError("Integrated Economy is not ready.")
    if state.production_grant is not None:
        raise ValueError("Another production is still open - finish it first.")
    chosen = _ie_units(state, registry, player_id).get(str(params.get("unit") or ""))
    if chosen is None:
        raise ValueError("Choose one of your units that has PRODUCTION.")
    position, producer = chosen
    _pay(state, registry, player_id, params, 2)
    exhaust.exhaust_technology(state, player_id, INTEGRATED)
    ability_notes.note(
        state, player_id, f"technologies:{INTEGRATED}", "spends 2 resources to use PRODUCTION",
        position=position,
    )
    state.production_grant = ProductionGrant(
        player_id=player_id,
        position=position,
        standalone=True,
        zone=producer.zone,
        producer_types=[producer.base_type],
        single_unit=True,
        source="Integrated Economy",
    )
    state.production_used = 0
    state.production_placed = {}
    state.production_adjacent = {}


# --- Fleet Logistics --------------------------------------------------------------------------


# First clause: identical to the official text - reuse the official hook.
_same_clause(
    POINT_TURN_ACTIONS, FLEET_LOGISTICS, HookKind.MODIFY, official.fleet_logistics_actions
)


def _fl_options(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """A ship in a system without the player's command token, and an adjacent system with ships."""
    grid = board_graph.bound_grid()
    if grid is None:
        return []
    options: list[dict[str, Any]] = []
    for position in sorted(state.systems):
        system = state.systems[position]
        if player_id in system.command_tokens:
            continue
        for base_type, count in sorted(system.space_units.get(player_id, {}).items()):
            if count <= 0 or not is_space_unit(base_type):
                continue
            if base_type == _FIGHTER:
                continue  # a fighter has no move value; the ACTION moves a real ship
            cost = _fl_cost(state, registry, player_id, base_type)
            if cost and not payment.can_pay(state, registry, player_id, "resources", cost):
                continue
            for dest in sorted(board_graph.neighbors_for_player(state, grid, player_id, position)):
                if dest not in state.systems:
                    continue
                own_ships = state.systems[dest].space_units.get(player_id, {})
                if not any(n > 0 for n in own_ships.values()):
                    continue
                options.append(
                    oi.option(
                        f"{position}|{base_type}|{dest}",
                        f"{fleet_pool.unit_name(state, registry, player_id, base_type)} "
                        f"{position} -> {dest} (spend {cost})",
                        meta={"position": position, "baseType": base_type, "dest": dest,
                              "cost": cost},
                    )
                )
    return [oi.choice("move", "Ship to move", options)]


def _fl_cost(
    state: GameState, registry: StaticDataRegistry, player_id: str, base_type: str
) -> int:
    """Half the ship's printed cost, rounded up (resources to spend)."""
    cost = int(fleet_pool.unit_cost(state, registry, player_id, base_type))
    return (cost + 1) // 2


# Units a ship may transport (R_transport) - the central set, no local copy.
_FL_CARGO = movement.CARGO_BASE_TYPES


def _fl_cargo_zones(
    state: GameState, player_id: str, position: str
) -> dict[str, list[str]]:
    """Where each transportable unit in ``position`` sits, in pick order: type -> zones.

    Space area first, then planets (sorted); fighters only ever sit in space. The list index
    of a unit is its ``<position>|<type>|<index>`` cargo value.
    """
    system = state.systems.get(position)
    zones: dict[str, list[str]] = {bt: [] for bt in sorted(_FL_CARGO)}
    if system is None:
        return zones
    for bt in sorted(_FL_CARGO):
        zones[bt].extend(["space"] * system.space_units.get(player_id, {}).get(bt, 0))
    for planet in sorted(system.planet_units):
        units = system.planet_units[planet].get(player_id, {})
        for bt in _GROUND:
            zones[bt].extend([planet] * units.get(bt, 0))
    return zones


def _fl_capacity(
    state: GameState, registry: StaticDataRegistry, player_id: str, base_type: str
) -> int:
    player = state.players[player_id]
    return movement.ship_capacity(
        registry, player.faction, player.technologies, base_type,
        state=state, player_id=player_id,
    )


def _fl_cargo_used(
    state: GameState, registry: StaticDataRegistry, player_id: str, base_type: str
) -> int:
    player = state.players[player_id]
    return movement.cargo_capacity_used(
        registry, player.faction, player.technologies, base_type
    )


def _fl_cargo_options(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str,
    base_type: str,
) -> tuple[list[dict[str, Any]], int]:
    """Cargo choices for one ship, and how many of them its capacity can hold at most."""
    capacity = _fl_capacity(state, registry, player_id, base_type)
    if capacity <= 0:
        return [], 0
    zones = _fl_cargo_zones(state, player_id, position)
    options: list[dict[str, Any]] = []
    for bt in sorted(_FL_CARGO):
        name = fleet_pool.unit_name(state, registry, player_id, bt)
        for index, zone in enumerate(zones[bt]):
            planet_name = registry.planets[zone].name if zone in registry.planets else zone
            label = name if zone == "space" else f"{name} on {planet_name}"
            options.append(oi.option(
                f"{position}|{bt}|{index}",
                label,
                meta=oi.unit_at(
                    state, player_id, bt, position=position,
                    planet=None if zone == "space" else zone,
                ),
            ))
    # The most picks the capacity allows, counting the cheapest cargo first.
    picks = 0
    used = 0
    for cost in sorted(
        _fl_cargo_used(state, registry, player_id, bt)
        for bt in sorted(_FL_CARGO)
        for _zone in zones[bt]
    ):
        if used + cost > capacity:
            break
        used += cost
        picks += 1
    return options, picks


def _fl_chosen_cargo(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str,
    base_type: str, params: Mapping[str, Any],
) -> tuple[dict[str, int], dict[tuple[str, str], int]]:
    """The chosen cargo, validated: ``(per-type counts, per-(zone, type) counts)``.

    Every pick must be a unit in the moved ship's start system, and the total capacity
    they use must fit the ship (C_technology/fleet-logistics/8).
    """
    raw = params.get("cargo") or []
    if not isinstance(raw, (list, tuple)):
        raise ValueError("Choose the cargo to transport from the moved ship's system.")
    zones = _fl_cargo_zones(state, player_id, position)
    counts: dict[str, int] = {}
    by_zone: dict[tuple[str, str], int] = {}
    seen: set[str] = set()
    for entry in raw:
        text = str(entry)
        if text in seen:
            raise ValueError("Each cargo unit can be transported only once.")
        seen.add(text)
        pos, sep, rest = text.partition("|")
        bt, sep2, index_text = rest.partition("|")
        if not sep or not sep2 or "|" in index_text or pos != position:
            raise ValueError("Cargo must come from the moved ship's system.")
        if bt not in _FL_CARGO:
            raise ValueError(
                f"{fleet_pool.unit_name(state, registry, player_id, bt)} cannot be transported."
            )
        try:
            index = int(index_text)
        except ValueError:
            raise ValueError(
                "Choose the cargo to transport from the moved ship's system."
            ) from None
        if index < 0 or index >= len(zones[bt]):
            raise ValueError(
                f"There is no {fleet_pool.unit_name(state, registry, player_id, bt)} "
                f"like that in the moved ship's system."
            )
        counts[bt] = counts.get(bt, 0) + 1
        key = (zones[bt][index], bt)
        by_zone[key] = by_zone.get(key, 0) + 1
    if counts:
        capacity = _fl_capacity(state, registry, player_id, base_type)
        needed = sum(_fl_cargo_used(state, registry, player_id, bt) * n
                     for bt, n in counts.items())
        if needed > capacity:
            raise ValueError(
                f"{fleet_pool.unit_name(state, registry, player_id, base_type)} cannot "
                f"transport that much cargo (needs {needed}, capacity {capacity})."
            )
    return counts, by_zone


@register_effect_inputs(f"technologies:{FLEET_LOGISTICS}", variant=PAX)
def fleet_logistics_pax_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    inputs = _fl_options(state, registry, player_id)
    options = inputs[0].get("options", []) if inputs else []
    if not options:
        return inputs
    # One payment block per cost, shown only for the chosen move: the player pays the HALF COST
    # OF THAT SHIP, not the most expensive option in the list (T-0111 review).
    blocks: dict[int, list[str]] = {}
    for option in options:
        cost = int(option.get("meta", {}).get("cost", 0))
        if cost:
            blocks.setdefault(cost, []).append(str(option["value"]))
    for _cost, values in sorted(blocks.items()):
        inputs += payment.payment_inputs(
            state, registry, player_id, "resources", _cost,
            hint="Spend half the chosen ship's cost (rounded up).",
            when=oi.when_in("move", *values),
        )
    # Cargo (fleet-logistics/8): one block per ship, shown only for a move of that ship;
    # the picks are the fighters / ground forces in its start system, up to its capacity.
    by_ship: dict[tuple[str, str], list[str]] = {}
    for option in options:
        meta = option.get("meta", {})
        key = (str(meta.get("position") or ""), str(meta.get("baseType") or ""))
        by_ship.setdefault(key, []).append(str(option["value"]))
    for (position, base_type), values in sorted(by_ship.items()):
        cargo_options, picks = _fl_cargo_options(
            state, registry, player_id, position, base_type
        )
        if cargo_options:
            inputs.append(oi.multi(
                "cargo", "Cargo to transport", cargo_options, 0, picks,
                hint="Fighters and ground forces in the ship's system, up to its capacity.",
                when=oi.when_in("move", *values),
            ))
    return inputs


@register_effect(f"technologies:{FLEET_LOGISTICS}", variant=PAX)
def fleet_logistics_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Fleet Logistics PAX ACTION: exhaust and spend half a ship's cost (rounded up) to move that
    ship from a system without your command token to an adjacent system with your ships."""
    if not _ready(state, player_id, FLEET_LOGISTICS):
        raise ValueError("Fleet Logistics is not ready.")
    values = {
        str(option["value"])
        for field in _fl_options(state, registry, player_id)
        for option in field.get("options", [])
    }
    raw = str(params.get("move") or "")
    if raw not in values:
        raise ValueError("Choose one of your ships and an adjacent system with your ships.")
    position, _, rest = raw.partition("|")
    base_type, _, dest = rest.partition("|")
    cost = _fl_cost(state, registry, player_id, base_type)
    # Validate (and resolve) the cargo before anything is spent: illegal cargo is refused whole.
    cargo_counts, cargo_zones = _fl_chosen_cargo(
        state, registry, player_id, position, base_type, params
    )
    exhaust.exhaust_technology(state, player_id, FLEET_LOGISTICS)
    if cost:
        payment.pay_cost(state, registry, player_id, params, "resources", cost)
    # Ground forces picked on planets are loaded into the space area first (the Benediction
    # pattern); the ship then carries ship + cargo through the central mover.
    origin = state.systems[position]
    for (zone, bt), count in sorted(cargo_zones.items()):
        if zone != "space":
            unit_ops.transfer_units(state, origin, zone, origin, "space", player_id, bt, count)
    moving = {base_type: 1, **cargo_counts}
    direct_move.apply_moves(
        state, registry, player_id, {dest: {position: moving}}, fighters_free=False
    )


# --- X-89 Bacterial Weapon --------------------------------------------------------------------


def _x89_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if not _ready(state, player_id, X89):
        return False
    victim = str(ctx.get("player") or "")
    # The one ground-force classification (Hel-Titans included): a PDS that is also a ground
    # force is a valid clause-1 target (tirules C_agendas.md 75).
    if str(ctx.get("base_type") or "") not in ship_roles.ground_types(state, victim):
        return False
    if ctx.get("zone") in (None, "space"):
        return False
    if victim == player_id:
        return False
    if int(ctx.get("count") or 0) <= 0:
        return False
    # "during a tactical action": the owner is the active player and the planet is in the
    # active system.
    return (
        state.active_player_id == player_id
        and state.tactical_step is not None
        and state.active_system == ctx.get("position")
    )


@on_event(
    GameEvent.UNIT_DESTROYED,
    Moment.AFTER,
    _src(X89),
    optional=True,
    condition=_x89_ready,
    covers=f"technologies:{X89}",
    label="X-89 Bacterial Weapon: destroy the remaining ground forces",
    variant=PAX,
)
def x89_pax_destroy(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """X-89 PAX: after destroying an opponent's ground force on a planet during a tactical
    action, exhaust to destroy that player's remaining ground forces on that planet."""
    system = state.systems.get(str(ctx.get("position") or ""))
    victim = str(ctx.get("player") or "")
    planet = str(ctx.get("zone") or "")
    if system is None:
        return
    exhaust.exhaust_technology(state, player_id, X89)
    ground = ship_roles.ground_types(state, victim)
    for base_type, count in sorted(system.planet_units.get(planet, {}).get(victim, {}).items()):
        if base_type in ground and count > 0:
            unit_ops.remove_units(
                state, system, planet, victim, base_type, count, unit_ops.UnitCause.DESTROYED
            )


def _x89_prevention_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """"When 1+ of your ground forces on a planet would be destroyed" (any site, T-0226a)."""
    if ctx.get("player") != player_id or not _ready(state, player_id, X89):
        return False
    zone = str(ctx.get("zone") or "")
    if not zone or zone == "space" or not str(ctx.get("planet") or ""):
        return False
    if int(ctx.get("destroyed") or 0) <= 0:
        return False
    system = state.systems.get(str(ctx.get("position") or ""))
    if system is None:
        return False
    ground = ship_roles.ground_types(state, player_id)
    forces = system.planet_units.get(zone, {}).get(player_id, {})
    return any(count > 0 and base_type in ground for base_type, count in forces.items())


def _x89_survivors(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The offer's form at a deferring site: the owner picks which half survives (T-0226a).

    A site whose hits are still waiting for the owner (combat, bombardment, Space Cannon Defense)
    has no form - the owner's own assignment step is where the survivors are chosen."""
    return destruction.survivors_form(state, registry, player_id, ctx)


@on_event(
    GameEvent.UNITS_WOULD_BE_DESTROYED,
    Moment.WHEN,
    _src(X89),
    kind=HookKind.REPLACE,
    optional=True,
    condition=_x89_prevention_ready,
    covers=f"technologies:{X89}",
    label="X-89 Bacterial Weapon: half of the destroyed ground forces survive",
    inputs=_x89_survivors,
    variant=PAX,
)
def x89_pax_prevent(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """X-89 PAX: exhaust to stop half (rounded up) of the ground forces that would be destroyed.

    One hook for every destruction site (``core/destruction``): the point supplies
    ``ctx["survivors"]`` and the site (``ctx["site"]``). At a site whose hits are pending the
    remaining hits shrink, so the owner assigns the rest and picks the survivors, as in combat
    today; at a planned removal the owner's picks go onto the pause and ``resume`` applies them.
    """
    exhaust.exhaust_technology(state, player_id, X89)
    destruction.prevent(state, player_id, ctx)
    return True


# --- Hyper Metabolism -------------------------------------------------------------------------


def _hm_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id
        and _ready(state, player_id, HYPER)
        and command_tokens.reinforcements(state, player_id) > 0
    )


def hyper_metabolism_pax_inputs(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [
        oi.choice(
            "pool", "Pool for the command token",
            [
                oi.option("tactical", "Tactic pool"),
                oi.option("fleet", "Fleet pool"),
                oi.option("strategic", "Strategy pool"),
            ],
        )
    ]


@on_event(
    GameEvent.TURN,
    Moment.END,
    _src(HYPER),
    optional=True,
    condition=_hm_ready,
    covers=f"technologies:{HYPER}",
    label="Hyper Metabolism: exhaust to gain 1 command token",
    inputs=hyper_metabolism_pax_inputs,
    variant=PAX,
)
def hyper_metabolism_pax(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Hyper Metabolism PAX: at the end of your turn exhaust to gain 1 command token."""
    pool = str(ctx.get("params", {}).get("pool") or "strategic")
    exhaust.exhaust_technology(state, player_id, HYPER)
    command_tokens.gain_from_reinforcements(state, player_id, {pool: 1})


@register(
    POINT_TECHNOLOGY_READY_COST, _src(HYPER), HookKind.MODIFY,
    covers=f"technologies:{HYPER}", variant=PAX,
)
def hyper_metabolism_ready_cost(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Hyper Metabolism PAX: during the action phase the card is readied only for 2 influence."""
    player = state.players.get(player_id)
    return (
        2
        if ctx.get("technology") == HYPER
        and state.phase.name == "ACTION"
        and player is not None
        and HYPER in player.technologies
        else 0
    )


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
tech_effects.register_contexts(
    "sdn", TechContexts(("movement",), exhausts=True), variant=PAX
)
tech_effects.register_contexts(
    "pa", TechContexts(("technology", "turn"), exhausts=True), variant=PAX
)
tech_effects.register_contexts(
    "pi", TechContexts(("agenda", "turn"), exhausts=True), variant=PAX
)
tech_effects.register_contexts("dxa", TechContexts(("invasion",)), variant=PAX)
tech_effects.register_contexts(
    "sr", TechContexts(("production", "turn"), exhausts=True), variant=PAX
)
tech_effects.register_contexts(
    "ie", TechContexts(("production", "turn"), exhausts=True), variant=PAX
)
tech_effects.register_contexts(
    "fl", TechContexts(("turn", "movement"), exhausts=True), variant=PAX
)
tech_effects.register_contexts(
    "x89c4", TechContexts(("invasion", "combat"), exhausts=True), variant=PAX
)
tech_effects.register_contexts(
    "hm", TechContexts(("status", "turn"), exhausts=True), variant=PAX
)


# --- Faction technologies (T-0114) --------------------------------------------------------------
# Window badges for the 14 PAX faction technologies: where the card is relevant, and whether it is
# exhausted for its use. The rules live in ``core/hooks/factions/*``.

tech_effects.register_contexts(
    "bio", TechContexts(("production", "turn"), exhausts=True), variant=PAX
)
tech_effects.register_contexts("pm", TechContexts(("turn",), exhausts=True), variant=PAX)
tech_effects.register_contexts("yso", TechContexts(("production", "technology")), variant=PAX)
tech_effects.register_contexts("it", TechContexts(("turn",), exhausts=True), variant=PAX)
tech_effects.register_contexts("l4", TechContexts(("production", "turn")), variant=PAX)
tech_effects.register_contexts("ic", TechContexts(("turn",), exhausts=True), variant=PAX)
tech_effects.register_contexts(
    "is", TechContexts(("technology", "invasion"), exhausts=True), variant=PAX
)
tech_effects.register_contexts("scc", TechContexts(("movement",), exhausts=True), variant=PAX)
tech_effects.register_contexts(
    "lgf", TechContexts(("movement", "turn"), exhausts=True), variant=PAX
)
tech_effects.register_contexts("htp", TechContexts(("production",)), variant=PAX)
tech_effects.register_contexts("vpw", TechContexts(("invasion", "combat")), variant=PAX)
tech_effects.register_contexts(
    "mr", TechContexts(("movement", "production", "turn")), variant=PAX
)
tech_effects.register_contexts("ds", TechContexts(("combat",)), variant=PAX)
tech_effects.register_contexts(
    "ah", TechContexts(("movement", "production", "turn"), exhausts=True), variant=PAX
)
