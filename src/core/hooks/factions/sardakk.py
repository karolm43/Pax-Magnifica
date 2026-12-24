"""Sardakk N'orr — komplet komponentów frakcji (RULES.md 62.1).

Teksty w docstringach to cytaty z assetów (``catalog.faction_bundle("sardakk")``, ``units``).
Rulingi: ``docs/rules_tirules/F_norr.md``. Gracz decyduje sam (RULES.md 56): „you may” = oferta,
wybory celów liczy silnik.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    battle,
    board_graph,
    card_amounts,
    command_tokens,
    cooperative,
    destruction,
    faction_components,
    faction_units,
    invasion,
    ion_storm,
    leaders,
    movement,
    planet_stats,
    promissory_play,
    retreat,
    rules_hooks,
    technology,
    triggers,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, InvasionPhase, Phase, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.hooks import card_labels
from src.core.reaction_cards import OpenWindow
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_ACTION_CARDS_FORBIDDEN,
    POINT_COMBAT_EXTRA_HITS,
    POINT_COMBAT_ROLL_MODIFIER,
    POINT_INVASION_COMMIT_FROM_PLANETS,
    POINT_INVASION_SKIP_BOMBARDMENT,
    SOURCE_BREAKTHROUGH,
    SOURCE_EFFECT,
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

FACTION = "sardakk"
AGENT = "sardakkagent"
COMMANDER = "sardakkcommander"
HERO = "sardakkhero"
FLAGSHIP = "sardakk_flagship"
MECH = "sardakk_mech"
EXOTRIREME_TECH = "exo2"
EXOTRIREME_UNIT = "sardakk_dreadnought2"
VPW = "vpw"
TEKKLAR = "tekklar"
BREAKTHROUGH = "sardakkbt"

HERO_EFFECT = f"leaders:{HERO}"  # Tekklar Conditioning w toku (do końca akcji taktycznej)
PAX_HERO_EFFECT = f"leaders:{HERO}:pax"  # PAX: skip to Commit Ground Forces (this action)
PAX_HITS = f"leaders:{HERO}:pax_hits"  # PAX: hits for the defender's ground forces
PAX_HITS_ABILITY = "shval_pax_hits"  # FACTION_ABILITY_USED: the defender assigns the hits
PAX_CARD_BLOCK = f"leaders:{HERO}:pax_no_cards"  # PAX: other players cannot play action cards
COMMANDER_USED = f"leaders:{COMMANDER}:used"  # jedno użycie G'hom Sek'kus na inwazję
TEKKLAR_BONUS = f"promissory_notes:{TEKKLAR}"
TEKKLAR_PENALTY = f"promissory_notes:{TEKKLAR}:penalty"
_AGENT_INFANTRY = 2  # „place 2 infantry”
_COMMANDER_PLANETS = 5  # „Control 5 planets in non-home systems.”
_EXO_TARGETS = 2  # „destroy up to 2 ships”
_GROUND = ("infantry", "mech")
_NONE = "none"

rules_hooks.declare_data_driven(f"units:{EXOTRIREME_UNIT}")  # zdolność = efekt techu exo2 niżej


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data registry is not bound.")
    return registry  # type: ignore[no-any-return]


def _opponent(player_id: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["defender"] if ctx.get("attacker") == player_id else ctx["attacker"])


def _combat_opponent(state: GameState, player_id: str) -> str | None:
    combat = state.active_combat
    if combat is None or player_id not in (combat.attacker, combat.defender):
        return None
    return combat.defender if combat.attacker == player_id else combat.attacker


# ------------------------------------------------------------------- Unrelenting, flagowiec


@register(
    POINT_COMBAT_ROLL_MODIFIER, HookSource(SOURCE_FACTION, FACTION), HookKind.MODIFY,
    covers="abilities:unrelenting",
)
def unrelenting(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
    """Unrelenting: Apply +1 to the result of each of your unit's combat rolls."""
    return 1


@register(
    POINT_COMBAT_ROLL_MODIFIER, HookSource(SOURCE_UNIT, FLAGSHIP), HookKind.MODIFY,
    covers=f"units:{FLAGSHIP}",
)
def cmorran_norr(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """C'morran N'orr: Apply +1 to the result of each of your other ship's combat rolls in this
    system."""
    if ctx.get("kind") != "space" or ctx.get("base_type") == "flagship":
        return 0
    position = str(ctx.get("position"))
    return 1 if faction_units.has_unit_in(state, _registry(), player_id, FLAGSHIP, position) else 0


# --------------------------------------------------------------------- Valkyrie: mech i VPW


def _mech_sustained(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    combat = state.active_combat
    return (
        ctx.get("player") == player_id
        and ctx.get("base_type") == "mech"
        and combat is not None
        and combat.kind == "ground"
    )


@on_event(
    GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, HookSource(SOURCE_UNIT, MECH),
    condition=_mech_sustained, covers=f"units:{MECH}", label="Valkyrie Exoskeleton",
)
def valkyrie_exoskeleton(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Valkyrie Exoskeleton: After this unit uses its SUSTAIN DAMAGE ability during ground combat,
    it produces 1 hit against your opponent's ground forces on this planet (obowiązkowo)."""
    opponent = _combat_opponent(state, player_id)
    if opponent is not None:
        battle.add_combat_hits(state, opponent, int(ctx.get("count", 1)))


@register(
    POINT_COMBAT_EXTRA_HITS, HookSource(SOURCE_TECHNOLOGY, VPW), HookKind.MODIFY,
    covers=f"technologies:{VPW}",
)
def valkyrie_particle_weave(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> int:
    """Valkyrie Particle Weave: After making combat rolls during a round of ground combat, if your
    opponent produced 1 or more hits, you produce 1 additional hit."""
    return 1 if ctx.get("kind") == "ground" and int(ctx.get("opponent_hits", 0)) > 0 else 0


# --------------------------------------------------------- Valkyrie Particle Weave PAX (T-0114)
# Clause 2 keeps the official text (re-registered for the replacement source). Clause 1 (1.1,
# P12; wording only): when you commit 1 or more ground forces to a planet, you can commit up to
# 1 ground force from each planet in the active system and in adjacent systems that do not
# contain 1 of your command tokens - the same Commit Ground Forces step, optional, up to 1 per
# source planet, the G'hom Sek'kus machinery without exhausting the card.

_PAX_VPW = variants.BLACK_SPECTRUM
_VPW_COMMIT_USED = f"technologies:{VPW}:committed"

register(
    POINT_COMBAT_EXTRA_HITS, HookSource(SOURCE_TECHNOLOGY, VPW), HookKind.MODIFY,
    covers=f"technologies:{VPW}", variant=_PAX_VPW,
)(valkyrie_particle_weave)


# ------------------------------------------------------------------------------ Exotrireme II


def _enemy_ships(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> dict[str, int]:
    system = state.systems.get(str(ctx.get("position")))
    if system is None:
        return {}
    enemy = _opponent(player_id, ctx)
    return {
        bt: n for bt, n in system.space_units.get(enemy, {}).items() if n > 0 and is_space_unit(bt)
    }


def _opponent_retreats(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Przeciwnik ogłosił odwrót, który się odbędzie (jest dozwolony cel — O3/O4)."""
    combat = state.active_combat
    enemy = _opponent(player_id, ctx)
    if combat is None or enemy not in combat.retreating:
        return False
    grid = board_graph.bound_grid() or HexGrid()
    return bool(retreat.retreat_destinations(state, grid, str(ctx.get("position")), enemy))


def _exotrireme_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if ctx.get("kind") != "space" or player_id not in (ctx.get("attacker"), ctx.get("defender")):
        return False
    if _opponent_retreats(state, player_id, ctx):
        return False  # F_norr: po odwrocie przeciwnika zdolności nie da się użyć
    position = str(ctx.get("position"))
    return faction_units.has_unit_in(
        state, _registry(), player_id, EXOTRIREME_UNIT, position
    ) and bool(_enemy_ships(state, player_id, ctx))


def exotrireme_inputs(
    state: GameState, registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """1–2 statki przeciwnika (każdy egzemplarz osobno; F_norr: tylko cudze)."""
    enemy = _opponent(player_id, ctx)
    options = [
        oi.option(f"{bt}#{i}", f"{unit_name(state, registry, enemy, bt)} ({i})")
        for bt, n in sorted(_enemy_ships(state, player_id, ctx).items())
        for i in range(1, n + 1)
    ]
    most = min(_EXO_TARGETS, len(options))
    return [oi.multi("ships", "Enemy ships to destroy", options, 1, most)]


_EXOTRIREME_TAG = "sardakk:exotrireme"


@on_event(
    GameEvent.COMBAT_ROUND, Moment.END, HookSource(SOURCE_TECHNOLOGY, EXOTRIREME_TECH),
    where={"phase": "combat"}, optional=True, condition=_exotrireme_ready,
    covers=f"technologies:{EXOTRIREME_TECH}", label="Exotrireme II",
    inputs=exotrireme_inputs,
)
def exotrireme(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Exotrireme II: After a round of space combat, you may destroy this unit to destroy up to 2
    ships in this system. (Sustain Damage tego nie anuluje — F_norr.)"""
    chosen = ctx.get("params", {}).get("ships") or []
    counts: dict[str, int] = {}
    for value in chosen:
        base_type = str(value).split("#", 1)[0]
        counts[base_type] = counts.get(base_type, 0) + 1
    step = {
        "tag": _EXOTRIREME_TAG,
        "player": player_id,
        "position": str(ctx["position"]),
        "enemy": _opponent(player_id, ctx),
        "counts": counts,
        "chosen": len(chosen),
        "ctx": dict(ctx),
        "phase": "own",
    }
    if _exotrireme_run(state, step):
        return


def _exotrireme_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """The ram's steps: the own dreadnought, the enemy ships, then the note/repeat (T-0242)."""
    player_id = str(resume.get("player") or "")
    position = str(resume.get("position") or "")
    enemy = str(resume.get("enemy") or "")
    counts = {str(k): int(v) for k, v in (resume.get("counts") or {}).items() if int(v) > 0}
    if position not in state.systems:
        return False
    if resume.get("phase") == "own":
        # The own ship is a ship too: Metali Void Shielding may keep it.
        if destruction.destroy(
            state, position, "space", player_id, {"dreadnought": 1}, ships=True,
            resume={**dict(resume), "phase": "enemy"},
        ):
            return True
    if resume.get("phase") != "tail" and counts and destruction.destroy(
        state, position, "space", enemy, counts, ships=True,
        resume={**dict(resume), "phase": "tail"},
    ):
        return True
    ability_notes.note(
        state, player_id, f"technologies:{EXOTRIREME_TECH}",
        f"destroyed {int(resume.get('chosen') or 0)} ship(s)",
        position=position, victim=enemy, lost=counts,
    )
    # „destroy THIS unit”: każdy Exotrireme II osobno - kolejna oferta, póki są on i cele; z Yin
    # zdolności końca rundy na zmianę (F_norr, ``triggers.repeat_offer``).
    triggers.repeat_offer(
        state, player_id, f"technologies:{EXOTRIREME_TECH}", dict(resume.get("ctx") or {})
    )
    return False


@destruction.register_continuation(_EXOTRIREME_TAG)
def _exotrireme_continuation(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    _exotrireme_run(state, resume)
    return state


# ------------------------------------------------------------------------- Tekklar Legion


@promissory_play.condition(TEKKLAR)
def _tekklar_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> str | None:
    combat = state.active_combat
    if combat is None or combat.kind != "ground":
        return "Tekklar Legion is played at the start of an invasion (ground) combat."
    if player_id not in (combat.attacker, combat.defender):
        return "You are not in this ground combat."
    return None


@register_effect(f"promissory_notes:{TEKKLAR}")
def tekklar_legion(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Tekklar Legion: At the start of an invasion combat: Apply +1 to the result of each of your
    unit's combat rolls during this combat. If your opponent is the N'orr player, apply -1 to the
    result of each of their unit's combat rolls during this combat. Then, return this card."""
    active_effects.add_effect(state, TEKKLAR_BONUS, Duration.COMBAT, owner=player_id)
    owner = params.get("__owner")
    if isinstance(owner, str) and _combat_opponent(state, player_id) == owner:
        active_effects.add_effect(state, TEKKLAR_PENALTY, Duration.COMBAT, owner=owner)


@register(POINT_COMBAT_ROLL_MODIFIER, HookSource(SOURCE_EFFECT, TEKKLAR_BONUS), HookKind.MODIFY)
def tekklar_bonus(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
    return 1


@register(POINT_COMBAT_ROLL_MODIFIER, HookSource(SOURCE_EFFECT, TEKKLAR_PENALTY), HookKind.MODIFY)
def tekklar_penalty(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
    return -1


# ----------------------------------------------------------------------------------- T'ro


def _agent_planets(state: GameState, target: str, position: str) -> list[str]:
    system = state.systems.get(position)
    if system is None:
        return []
    return sorted(p for p, owner in system.planet_owners.items() if owner == target)


def _agent_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    target = ctx.get("player")
    position = ctx.get("position")
    return (
        isinstance(target, str)
        and isinstance(position, str)
        and leaders.is_ready(state, _registry(), player_id, AGENT)
        and bool(_agent_planets(state, target, position))
    )


# Cooperative agent (RULES.md 54.15): helps "that player" - requested, not pushed.
cooperative.register_pull(f"leaders:{AGENT}")
cooperative.register_pull(f"leaders:{AGENT}", variant=variants.BLACK_SPECTRUM)


@on_event(
    GameEvent.TACTICAL_ACTION, Moment.END, HookSource(SOURCE_LEADER, AGENT),
    optional=True, condition=_agent_ready, covers=f"leaders:{AGENT}",
    label="T'ro: exhaust to let the active player place 2 infantry",
)
def tro_exhaust(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """T'ro: At the end of a player's tactical action: You may exhaust this card: if you do, that
    player may place 2 infantry from their reinforcements on a planet they control in the active
    system. Decyzję o planecie podejmuje TEN gracz (osobna oferta)."""
    faction_components.pay_cost(
        state, _registry(), player_id, "leader", AGENT,
        {"target": ctx["player"], "position": ctx["position"]},
    )


def _agent_target(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


def _agent_granted(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Only the exhaust from the end-of-tactical-action offer (has a recipient and a system),
    and only for the player who exhausted it: with Ssruu copying T'ro both the Yssaril and the
    Sardakk hold the text, but one exhaust grants one placement (RULES.md 62.22)."""
    return "target" in ctx and "position" in ctx and ctx.get("player") == player_id


def tro_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    planets = _agent_planets(state, decider, str(ctx["position"]))
    options = [oi.option(_NONE, "Do not place")] + [
        oi.option(p, registry.planets[p].name if p in registry.planets else p) for p in planets
    ]
    return [oi.choice("planet", "Place 2 infantry on", options)]


@on_event(
    GameEvent.COMPONENT_EXHAUSTED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    where={"component": f"leaders:{AGENT}"}, condition=_agent_granted, decide=True,
    decider=_agent_target,
    inputs=tro_inputs, label="T'ro: place 2 infantry",
)
def tro_place(state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> None:
    planet = ctx.get("params", {}).get("planet")
    target = str(ctx["decider"])
    if not planet or planet == _NONE:
        return
    system = state.systems[str(ctx["position"])]
    if system.planet_owners.get(str(planet)) != target:
        raise ValueError("Choose a planet you control in the active system.")
    unit_ops.place_units(state, system, str(planet), target, "infantry", _AGENT_INFANTRY,
                         UnitCause.PLACED)


# ------------------------------------------------------------------------ T'ro PAX


def _pax_infantry_in_system(
    state: GameState, player_id: str, position: str
) -> list[tuple[str, str, int]]:
    """``(zone, label, count)`` of the player's infantry in the active system."""
    system = state.systems.get(position)
    if system is None:
        return []
    found: list[tuple[str, str, int]] = []
    space = system.space_units.get(player_id, {}).get("infantry", 0)
    if space > 0:
        found.append(("space", "in space", space))
    for planet, by_player in sorted(system.planet_units.items()):
        count = by_player.get(player_id, {}).get("infantry", 0)
        if count > 0:
            found.append((planet, planet, count))
    return found


def _pax_remove_count(state: GameState, player_id: str) -> int:
    return command_tokens.pool_count(state, player_id, "fleet")


def _pax_can_remove(state: GameState, player_id: str, position: str) -> bool:
    system = state.systems.get(position)
    if system is None or player_id not in system.command_tokens:
        return False
    need = _pax_remove_count(state, player_id)
    return sum(count for _zone, _label, count in _pax_infantry_in_system(
        state, player_id, position
    )) >= need


def _pax_agent_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    target = ctx.get("player")
    position = ctx.get("position")
    if (
        not isinstance(target, str)
        or not isinstance(position, str)
        or not leaders.is_ready(state, _registry(), player_id, AGENT)
    ):
        return False
    return bool(_agent_planets(state, target, position)) or _pax_can_remove(
        state, target, position
    )


def pax_tro_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    position = str(ctx["position"])
    options = [
        oi.option(f"place|{planet}", f"Place 2 infantry on "
                  f"{registry.planets[planet].name if planet in registry.planets else planet}")
        for planet in _agent_planets(state, decider, position)
    ]
    need = _pax_remove_count(state, decider)
    if _pax_can_remove(state, decider, position):
        options.append(oi.option(
            "remove",
            f"Remove {need} infantry from the active system and your command token",
        ))
    options.append(oi.option(_NONE, "Do nothing"))
    inputs = [oi.choice("choice", "T'ro", options, always=True)]
    if _pax_can_remove(state, decider, position) and need > 0:
        chips = [
            oi.option(f"{zone}|{index}", f"Infantry {label} #{index + 1}")
            for zone, label, count in _pax_infantry_in_system(state, decider, position)
            for index in range(count)
        ]
        inputs.append(oi.multi(
            "remove", "Infantry you remove", chips, need, need,
            when=oi.when_in("choice", "remove"),
        ))
    return inputs


@on_event(
    GameEvent.TACTICAL_ACTION, Moment.END, HookSource(SOURCE_LEADER, AGENT),
    optional=True, condition=_pax_agent_ready, covers=f"leaders:{AGENT}",
    variant=variants.BLACK_SPECTRUM,
    label="T'ro: place 2 infantry or remove your command token",
)
def tro_exhaust_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """PAX T'ro: at the end of a player's tactical action, exhaust this card; that player may
    place 2 infantry on a planet they control, or instead remove infantry equal to their fleet
    pool tokens to remove their command token from that system."""
    faction_components.pay_cost(
        state, _registry(), player_id, "leader", AGENT,
        {"target": ctx["player"], "position": ctx["position"]},
    )


@on_event(
    GameEvent.COMPONENT_EXHAUSTED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    where={"component": f"leaders:{AGENT}"}, condition=_agent_granted, decide=True,
    decider=_agent_target, inputs=pax_tro_inputs, covers=f"leaders:{AGENT}",
    variant=variants.BLACK_SPECTRUM, label="T'ro: place 2 infantry or remove the token",
)
def tro_place_pax(state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> None:
    """The active player chooses: 2 infantry on a planet they control, or the alternative."""
    target = str(ctx["decider"])
    position = str(ctx["position"])
    system = state.systems.get(position)
    if system is None:
        return
    params = ctx.get("params") or {}
    choice = str(params.get("choice") or _NONE)
    if choice.startswith("place|"):
        planet = choice[len("place|"):]
        if system.planet_owners.get(planet) != target:
            raise ValueError("Choose a planet you control in the active system.")
        unit_ops.place_units(state, system, planet, target, "infantry", _AGENT_INFANTRY,
                             UnitCause.PLACED)
        return
    if choice == "remove" and _pax_can_remove(state, target, position):
        need = _pax_remove_count(state, target)
        picks = [str(value) for value in params.get("remove") or []]
        if len(picks) != need:
            raise ValueError(f"Remove exactly {need} infantry.")
        removed: dict[tuple[str, int], str] = {}
        for pick in picks:
            zone, _, index = pick.partition("|")
            if not index.isdigit():
                raise ValueError("Choose infantry from the active system.")
            key = (zone, int(index))
            if key in removed:
                raise ValueError("Each infantry can be removed only once.")
            removed[key] = zone
        counts: dict[str, int] = {}
        for zone, _ in removed:
            counts[zone] = counts.get(zone, 0) + 1
        for zone, count in counts.items():
            available = (
                system.space_units.get(target, {}).get("infantry", 0)
                if zone == "space"
                else system.planet_units.get(zone, {}).get(target, {}).get("infantry", 0)
            )
            if count > available:
                raise ValueError("Choose only your infantry in the active system.")
        for zone, count in counts.items():
            unit_ops.remove_units(state, system, zone, target, "infantry", count,
                                  UnitCause.REMOVED)
        command_tokens.remove_from_board(state, system, target)
        return
    if choice != _NONE:
        raise ValueError("Choose where to place the infantry or remove your command token.")


# --------------------------------------------------------------------------- G'hom Sek'kus


@leaders.register_unlock(COMMANDER)
def _commander_unlocked(state: GameState, registry: StaticDataRegistry, player_id: str) -> bool:
    """Unlock: Control 5 planets in non-home systems (domy wszystkich graczy się nie liczą)."""
    count = 0
    for position, system in state.systems.items():
        if board_graph.is_home_system(state, registry, position):
            continue
        count += sum(1 for owner in system.planet_owners.values() if owner == player_id)
    return count >= _COMMANDER_PLANETS


def _commander_sources(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str, list[str]]]:
    """Planety-źródła: ``(pozycja, planeta, typy sił naziemnych gracza)``."""
    inv = state.invasion
    if inv is None:
        return []
    positions = [inv.position]
    grid = board_graph.bound_grid() or HexGrid()
    # F_norr: siły muszą móc legalnie wejść do aktywnego systemu (supernowa, asteroidy), nie
    # przy Ceasefire i nie przez wormhole przy Enforced Travel Ban / Nexus Sovereignty
    # („cannot commit ground forces through a wormhole if the Enforced Travel Ban law is in play").
    blocked = movement.entry_blocked(grid, state, inv.position, player_id) is not None
    if not blocked and not promissory_play.ceasefire_blocks(state, player_id):
        for position in sorted(board_graph.adjacent_positions(inv.position)):
            system = state.systems.get(position)
            # F_norr ghom-sekkus/7: purging Dominus Orb does NOT open systems with own token.
            if system is None or player_id in system.command_tokens:
                continue
            if movement.wormhole_link_blocked(grid, state, player_id, position, inv.position):
                continue
            positions.append(position)
    sources: list[tuple[str, str, list[str]]] = []
    for position in positions:
        system = state.systems.get(position)
        if system is None:
            continue
        for planet, by_player in sorted(system.planet_units.items()):
            types = [bt for bt in _GROUND if by_player.get(player_id, {}).get(bt, 0) > 0]
            if types:
                sources.append((position, planet, types))
    return sources


@faction_components.window_use("leader", COMMANDER)
def _commander_window(state: GameState, registry: StaticDataRegistry, player_id: str) -> str | None:
    inv = state.invasion
    if inv is None or inv.phase is not InvasionPhase.COMMIT or inv.attacker != player_id:
        return "Use G'hom Sek'kus during your Commit Ground Forces step."
    if active_effects.has_effect(state, player_id, COMMANDER_USED):
        return "G'hom Sek'kus was already used in this invasion."
    if not _commander_sources(state, registry, player_id):
        return "You have no ground forces on eligible planets."
    return None


@register(
    POINT_INVASION_COMMIT_FROM_PLANETS, HookSource(SOURCE_LEADER, COMMANDER), HookKind.PERMIT
)
def commander_opens_commit(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """F_norr: G'hom Sek'kus działa także bez statków w aktywnym systemie - inwazja otwiera
    Commit Ground Forces, gdy są siły do przesunięcia z planet."""
    return bool(_commander_sources(state, _registry(), player_id))


@register_effect_inputs(f"leaders:{COMMANDER}")
def commander_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Dla każdej planety-źródła: „typ → planeta celu” albo „none” (najwyżej 1 jednostka)."""
    inv = state.invasion
    if inv is None:
        return []
    # F_norr: nie na planetę z Demilitarized Zone.
    targets = [
        p for p in invasion.system_planets(state, registry, inv.position)
        if not planet_stats.is_demilitarized(state, p)
    ]
    inputs: list[dict[str, Any]] = []
    for position, planet, types in _commander_sources(state, registry, player_id):
        options = [oi.option(_NONE, "None")]
        for base_type in types:
            for dest in targets:
                if position == inv.position and dest == planet:
                    continue
                name = registry.planets[dest].name if dest in registry.planets else dest
                options.append(oi.option(
                    f"{base_type}>{dest}",
                    f"{unit_name(state, registry, player_id, base_type)} to {name}",
                    meta=oi.unit_at(state, player_id, base_type, planet=dest),
                ))
        source_name = registry.planets[planet].name if planet in registry.planets else planet
        inputs.append(oi.choice(f"src:{position}:{planet}", f"From {source_name}", options))
    return inputs


def _rift_survivors(
    state: GameState, player_id: str, moves: list[tuple[str, str, str, str]]
) -> list[tuple[str, str, str, str]]:
    """F_norr: siły wychodzące z systemu z gravity rift rzucają; usunięte nie lądują."""
    inv = state.invasion
    grid = board_graph.bound_grid() or HexGrid()
    leaving = [
        m for m in moves
        if inv is not None and m[0] != inv.position and movement.is_gravity_rift(grid, m[0])
    ]
    if not leaving:
        return moves
    units: dict[str, int] = {}
    for _pos, _planet, base_type, _dest in leaving:
        units[base_type] = units.get(base_type, 0) + 1
    lost = movement.roll_rift_exit(state, player_id, units)
    kept: list[tuple[str, str, str, str]] = []
    for move in moves:
        position, planet, base_type, _dest = move
        if move in leaving and lost.get(base_type, 0) > 0:
            lost[base_type] -= 1
            unit_ops.remove_units(
                state, state.systems[position], planet, player_id, base_type, 1,
                UnitCause.REMOVED,
            )
            continue
        kept.append(move)
    return kept


@register_effect(f"leaders:{COMMANDER}")
def ghom_sekkus(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """G'hom Sek'kus: During the "Commit Ground Forces" step: You can commit (move) up to 1 ground
    force from each planet in the active system and each planet in adjacent systems that do not
    contain 1 of your command tokens."""
    moves: list[tuple[str, str, str, str]] = []
    for key, value in params.items():
        if not key.startswith("src:") or value in (None, _NONE):
            continue
        _, position, planet = key.split(":", 2)
        base_type, dest = str(value).split(">", 1)
        moves.append((position, planet, base_type, dest))
    if not moves:
        raise ValueError("Choose at least 1 ground force to commit.")
    moves = _rift_survivors(state, player_id, moves)
    if moves:
        invasion.apply_commit_from_planets(state, registry, moves)
    active_effects.add_effect(state, COMMANDER_USED, Duration.INVASION, owner=player_id)


# --------------------------------------- Valkyrie Particle Weave PAX: commit from planets (T-0114)


@faction_components.window_use("technology", VPW, variant=_PAX_VPW)
def _vpw_commit_window(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    inv = state.invasion
    if inv is None or inv.phase is not InvasionPhase.COMMIT or inv.attacker != player_id:
        return "Use Valkyrie Particle Weave during your Commit Ground Forces step."
    if not inv.committed:
        return "Commit at least 1 ground force to a planet first."
    if active_effects.has_effect(state, player_id, _VPW_COMMIT_USED):
        return "Valkyrie Particle Weave was already used in this invasion."
    if not _commander_sources(state, registry, player_id):
        return "You have no ground forces on eligible planets."
    return None


register_effect_inputs(f"technologies:{VPW}", variant=_PAX_VPW)(commander_inputs)


@register_effect(f"technologies:{VPW}", variant=_PAX_VPW)
def valkyrie_commit_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Valkyrie Particle Weave PAX: when you commit 1 or more ground forces to a planet, you can
    commit up to 1 ground force from each planet in the active system and in adjacent systems
    that do not contain 1 of your command tokens.

    Same sources, destinations and rift roll as G'hom Sek'kus (``_commander_sources`` /
    ``apply_commit_from_planets``, F_norr ghom-sekkus 1-8); committed in the same Commit Ground
    Forces step, optional, up to 1 per source planet, and the card is not exhausted for it.
    """
    moves: list[tuple[str, str, str, str]] = []
    for key, value in params.items():
        if not key.startswith("src:") or value in (None, _NONE):
            continue
        _, position, planet = key.split(":", 2)
        base_type, dest = str(value).split(">", 1)
        moves.append((position, planet, base_type, dest))
    if not moves:
        raise ValueError("Choose at least 1 ground force to commit.")
    moves = _rift_survivors(state, player_id, moves)
    if moves:
        invasion.apply_commit_from_planets(state, registry, moves)
    active_effects.add_effect(state, _VPW_COMMIT_USED, Duration.INVASION, owner=player_id)


# ----------------------------------------------------------------- Sh'val, Harbinger (hero)


@faction_components.window_use("leader", HERO)
def _hero_window(state: GameState, _registry: StaticDataRegistry, player_id: str) -> str | None:
    if (
        state.phase is not Phase.ACTION
        or state.active_player_id != player_id
        or state.tactical_step is not TacticalStep.MOVEMENT
        or not movement.ships_arrived(state)
    ):
        return "Use Tekklar Conditioning right after you move ships into the active system."
    return None


@register_effect(f"leaders:{HERO}")
def tekklar_conditioning(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Sh'val, Harbinger: After you move ships into the active system: You may skip directly to the
    "Commit Ground Forces" step. If you do, after you commit ground forces to land on planets, purge
    this card and return each of your ships in the active system to your reinforcements."""
    active_effects.add_effect(state, HERO_EFFECT, Duration.TACTICAL_ACTION, owner=player_id)
    # F_norr: zdolności „after a player moves ships…” przepadają (okno kart znika ze zmianą kroku).
    triggers.drop_offers(state, GameEvent.SHIPS_MOVED, Moment.AFTER)
    ion_storm.flip_used(state)  # koniec kroku Move Ships (jak tactical.set_step)
    state.tactical_step = TacticalStep.INVASION
    state.active_combat = None
    state.invasion = None
    state.exploration = None


@register(
    POINT_INVASION_SKIP_BOMBARDMENT, HookSource(SOURCE_EFFECT, HERO_EFFECT), HookKind.PERMIT
)
def hero_skips_bombardment(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return True


@on_event(
    GameEvent.UNITS_COMMITTED, Moment.AFTER, HookSource(SOURCE_EFFECT, HERO_EFFECT),
    label="Tekklar Conditioning: ships return",
)
def hero_return_ships(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    if ctx.get("player") != player_id:
        return
    system = state.systems.get(str(ctx.get("position")))
    if system is not None:
        for base_type, count in sorted(system.space_units.get(player_id, {}).items()):
            if count > 0 and is_space_unit(base_type):
                unit_ops.remove_units(
                    state, system, "space", player_id, base_type, count, UnitCause.REMOVED
                )
    active_effects.remove_by_key(state, HERO_EFFECT, owner=player_id)


# ------------------------------------------------------------------ Sh'val, Harbinger PAX


def _pax_hero_window(state: GameState, _registry: StaticDataRegistry, player_id: str) -> str | None:
    return _hero_window(state, _registry, player_id)


faction_components.window_use("leader", HERO, variant=variants.BLACK_SPECTRUM)(
    _pax_hero_window
)


def _pax_hero_defenders(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str
) -> dict[str, list[str]]:
    """``{defender: [planets]}`` - the defender is the player who CONTROLS the planet
    (C_leaders/sh-val-harbinger/7): a planet qualifies only when its controller holds
    combat-capable ground forces on it (structures without a combat value do not qualify,
    and ground forces of a non-controller on that planet are never the defender's)."""
    system = state.systems.get(position)
    if system is None:
        return {}
    found: dict[str, list[str]] = {}
    for planet in sorted(system.planet_units):
        owner = system.planet_owners.get(planet)
        if owner is None or owner == player_id:
            continue
        if battle.combat_units(
            state, None, registry, kind="ground", position=position, planet=planet,
            player_id=owner,
        ):
            found.setdefault(owner, []).append(planet)
    return found


def _pax_hero_defender(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str,
    params: Mapping[str, Any],
) -> str | None:
    """The single defender for these hits, from the planet pick (T-0356 default).

    One controlling player with ground forces in the system is the defender outright (no
    input). With several controllers the N'orr player picks a PLANET (``planet`` param) and
    that planet's controller is the defender. No controller with ground forces -> no defender.
    """
    targets = _pax_hero_defenders(state, registry, player_id, position)
    if not targets:
        return None
    if len(targets) == 1:
        return next(iter(targets))
    planet = str(params.get("planet") or "")
    for defender, planets in targets.items():
        if planet in planets:
            return defender
    raise ValueError(
        "Choose a planet whose controller is the defender: a planet in the active system "
        "controlled by a player with ground forces on it."
    )


def _pax_defender_planets(state: GameState, defender: str, position: str) -> list[str]:
    """Planets of the system the defender owns and holds ground forces on."""
    system = state.systems.get(position)
    if system is None:
        return []
    return sorted(
        planet
        for planet, by_player in system.planet_units.items()
        if system.planet_owners.get(planet) == defender
        and any(count > 0 for count in by_player.get(defender, {}).values())
    )


def pax_hero_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Which planet's controller is the defender (C_leaders/sh-val-harbinger/7).

    One controller with ground forces in the system -> no input at all (that player is the
    defender; the hits are mandatory and may then be split across every planet of theirs in
    the system - the defender assigns). Several controllers -> the N'orr player picks a
    PLANET (the map-pickable ``planet`` choice, never a player list) and its controller is
    the defender. No input ever offers a non-controller.
    """
    position = str(state.active_system or "")
    targets = _pax_hero_defenders(state, registry, player_id, position)
    if len(targets) <= 1:
        return []
    options = [
        oi.option(
            planet,
            f"{card_labels.describe_planet(state, registry, planet)} "
            f"({card_labels.describe_player(state, registry, defender)})",
            ref=("planet", planet),
        )
        for defender, planets in sorted(targets.items())
        for planet in planets
    ]
    return [oi.choice(
        "planet", "Planet whose controller is the defender (their ground forces take "
        "the hits)", options,
    )]


@register_effect_inputs(f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM)
def pax_hero_effect_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    return pax_hero_inputs(state, registry, player_id, {})


def _pax_hits_effect(state: GameState, defender: str) -> Any:
    return next(iter(active_effects.effects_for(state, defender, PAX_HITS)), None)


def _pax_ground_units(
    state: GameState, registry: StaticDataRegistry, defender: str, position: str
) -> dict[str, dict[str, Any]]:
    """The defender's ground forces per planet of the system, keyed by base type."""
    grid = board_graph.bound_grid() or grid_from_state(state, registry)
    found: dict[str, dict[str, Any]] = {}
    for planet in _pax_defender_planets(state, defender, position):
        units = {
            unit.base_type: unit
            for unit in battle.combat_units(
                state, grid, registry, kind="ground", position=position, planet=planet,
                player_id=defender,
            )
        }
        if units:
            found[planet] = units
    return found


def pax_hits_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The defender's loss assignment for the produced hits, over every planet of theirs in the
    system (a hit may go to any of those ground forces - Sustain Damage included).

    Every number field carries its ``hits`` bookkeeping (``offer_inputs.hit_number``): the
    exact total the answer must cover and the unit bank it belongs to, so the bot can build one
    legal distribution instead of only an all-minimum or single-field-maximum guess (T-0227).
    """
    effect = _pax_hits_effect(state, decider)
    if effect is None:
        return []
    position = str(effect.data.get("position"))
    inputs: list[dict[str, Any]] = []
    by_planet = _pax_ground_units(state, registry, decider, position)
    if not by_planet:
        return []  # no mandatory offer with an empty option list
    cancels = battle.sustain_cancels(state, decider)
    required = min(
        int(effect.data.get("hits") or 0),
        sum(
            battle.absorbable_hits(list(units.values()), cancels)
            for units in by_planet.values()
        ),
    )
    for planet, units in sorted(by_planet.items()):
        label = card_labels.describe_planet(state, registry, planet)
        for base_type, unit in sorted(units.items()):
            bank = f"{planet}:{base_type}"
            if unit.sustainable > 0:
                inputs.append(oi.hit_number(
                    f"sustain:{planet}:{base_type}",
                    f"SUSTAIN DAMAGE on {unit.name} ({label})", unit.sustainable,
                    unit=bank, part="sustain", count=unit.count, damaged=unit.damaged,
                    total=required, weight=cancels,
                ))
            undamaged = unit.count - unit.damaged
            if undamaged > 0:
                inputs.append(oi.hit_number(
                    f"destroy:{planet}:{base_type}", f"Destroy {unit.name} ({label})",
                    undamaged, unit=bank, part="destroy", count=unit.count,
                    damaged=unit.damaged, total=required,
                ))
            if unit.damaged > 0:
                inputs.append(oi.hit_number(
                    f"destroy_damaged:{planet}:{base_type}",
                    f"Destroy damaged {unit.name} ({label})", unit.damaged,
                    unit=bank, part="destroy_damaged", count=unit.count,
                    damaged=unit.damaged, total=required,
                ))
    return inputs


@register_effect(f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM)
def tekklar_conditioning_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """PAX Sh'val: after the Move Ships step, purge this card; other players cannot play action
    cards during this action, you skip to Commit Ground Forces, each of your ships in the active
    system returns to your reinforcements and each ship removed produces 1 hit to the defender's
    ground forces now (the defender assigns them, Sustain Damage included)."""
    position = str(state.active_system or "")
    system = state.systems.get(position)
    if state.tactical_step is not TacticalStep.MOVEMENT or system is None:
        raise ValueError("Use Tekklar Conditioning right after you move ships into the active "
                         "system.")
    active_effects.add_effect(
        state, PAX_CARD_BLOCK, Duration.TACTICAL_ACTION, owner=None,
        data={"except": player_id},
    )
    hits = 0
    for base_type, count in sorted(system.space_units.get(player_id, {}).items()):
        if count > 0 and is_space_unit(base_type):
            unit_ops.remove_units(
                state, system, "space", player_id, base_type, count, UnitCause.REMOVED
            )
            hits += count
    defender = _pax_hero_defender(state, registry, player_id, position, params) if hits else None
    if defender is not None and hits:
        active_effects.add_effect(
            state, PAX_HITS, Duration.TACTICAL_ACTION, owner=defender,
            data={"position": position, "defender": defender, "hits": hits},
        )
    active_effects.add_effect(
        state, PAX_HERO_EFFECT, Duration.TACTICAL_ACTION, owner=player_id,
    )
    triggers.drop_offers(state, GameEvent.SHIPS_MOVED, Moment.AFTER)
    ion_storm.flip_used(state)  # end of the Move Ships step, like tactical.set_step
    state.tactical_step = TacticalStep.INVASION
    state.active_combat = None
    state.invasion = None
    state.exploration = None
    if defender is not None and hits:
        faction_components.ability_used(state, player_id, PAX_HITS_ABILITY, defender)
    ability_notes.note(
        state, player_id, f"leaders:{HERO}",
        f"{hits} ship(s) returned, system {position}",
    )


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_EFFECT, PAX_HERO_EFFECT),
    where={"ability": PAX_HITS_ABILITY}, decide=True, decider=_agent_target,
    inputs=pax_hits_inputs, covers=f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM,
    label="Sh'val, Harbinger: assign hits",
)
def pax_hero_hits(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The defender assigns the produced hits now (owner's choice, per hit rules)."""
    defender = str(ctx["decider"])
    effect = _pax_hits_effect(state, defender)
    if effect is None:
        return
    registry = _registry()
    position = str(effect.data.get("position"))
    hits = int(effect.data.get("hits") or 0)
    cancels = battle.sustain_cancels(state, defender)
    by_planet = _pax_ground_units(state, registry, defender, position)
    params = ctx.get("params") or {}
    # Per planet: the chosen parts and the exact hit counts ``plan_losses`` accepts for them
    # (a full Sustain Damage use, or its tolerance branch when cancels > 1 and nothing is
    # destroyed). The engine never invents a hit count outside the central rule.
    groups: list[tuple[str, dict[str, Any], battle.LossParts, int, int]] = []
    absorbable = 0
    full_total = 0
    for planet, units in sorted(by_planet.items()):
        sustain = {bt: int(params.get(f"sustain:{planet}:{bt}") or 0) for bt in units}
        destroy = {bt: int(params.get(f"destroy:{planet}:{bt}") or 0) for bt in units}
        destroy_damaged = {
            bt: int(params.get(f"destroy_damaged:{planet}:{bt}") or 0) for bt in units
        }
        absorbable += battle.absorbable_hits(list(units.values()), cancels)
        full = sum(
            count * cancels if kind == "sustain" else count
            for kind, numbers in (
                ("sustain", sustain), ("destroy", destroy), ("destroy_damaged", destroy_damaged),
            )
            for count in numbers.values()
        )
        if full <= 0:
            continue
        slack = (
            cancels - 1
            if cancels > 1 and sum(sustain.values()) > 0
            and sum(destroy.values()) + sum(destroy_damaged.values()) == 0
            else 0
        )
        groups.append(
            (planet, units, battle.LossParts(sustain, destroy, destroy_damaged), full, slack)
        )
        full_total += full
    required = min(hits, absorbable)
    if required > full_total:
        raise ValueError(f"Assign exactly {required} hit(s) among the ground forces.")
    excess = full_total - required
    plans: list[tuple[str, dict[str, Any], dict[str, tuple[int, int]], battle.LossParts]] = []
    for planet, units, parts, full, slack in groups:
        cut = min(excess, slack)
        excess -= cut
        local = full - cut
        plan = battle.plan_losses(
            units, dict(parts.sustain), dict(parts.destroy), dict(parts.destroy_damaged),
            local, cancels,
        )
        plans.append((planet, units, plan, parts))
    if excess:
        raise ValueError(f"Assign exactly {required} hit(s) among the ground forces.")
    from src.core.invasion_common import _sustain_events  # shared sustain event path

    for planet, units, plan, parts in plans:
        battle.apply_losses(state, position, planet, defender, units, plan, parts)
        _sustain_events(
            state, defender, battle.sustained_of(plan, dict(parts.sustain)), position, planet
        )
    active_effects.remove_effect(state, effect.id)
    ability_notes.note(state, player_id, f"leaders:{HERO}",
                       f"{required} hit(s) assigned among the defender's ground forces")


@register(POINT_INVASION_SKIP_BOMBARDMENT, HookSource(SOURCE_EFFECT, PAX_HERO_EFFECT),
          HookKind.PERMIT, covers=f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM)
def pax_hero_skips_bombardment(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    return True


@register(POINT_ACTION_CARDS_FORBIDDEN, HookSource(SOURCE_EFFECT, PAX_CARD_BLOCK),
          HookKind.FORBID, covers=f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM)
def pax_hero_blocks_action_cards(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> frozenset[str]:
    for effect in active_effects.effects_for(state, player_id, PAX_CARD_BLOCK):
        if effect.data.get("except") != player_id:
            return frozenset({"Sh'val, Harbinger: other players cannot play action cards "
                              "during this action."})
    return frozenset()


# ------------------------------------------------------------------ N'orr Supremacy (BT)


def _won(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("winner") == player_id


def supremacy_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """1 żeton (pula do wyboru) albo badanie ulepszenia jednostki z prerekwizytami (F_norr).

    Prerekwizyty można pominąć zwykłymi skipami (planety ze specjalnością, AIDA, relikty) —
    decyzja użytkownika 2026-11-13 (RULES.md 62.1).
    """
    options: list[dict[str, Any]] = []
    if command_tokens.reinforcements(state, player_id) > 0:
        options += [
            oi.option(f"cc:{pool}", f"Gain 1 command token ({pool} pool)")
            for pool in ("tactical", "fleet", "strategic")
        ]
    for tech in sorted(
        technology.researchable_techs(state, registry, player_id), key=lambda t: t.id
    ):
        if "UNITUPGRADE" in tech.types:
            options.append(oi.option(
                f"tech:{tech.id}", f"{tech.name} - research", ref=("tech", tech.id)
            ))
    inputs = [oi.choice("reward", "N'orr Supremacy", options, always=True)]
    skips = [
        oi.option(planet, card_labels.describe_planet(
            state, registry, planet, effect="skips 1 prerequisite"
        ))
        for planet in technology.specialty_planets(state, registry, player_id)
    ]
    if technology.aida_ready(state, player_id):
        skips.append(oi.option(technology.AIDA_SKIP, "AI Development Algorithm (unit upgrades)"))
    skips += [
        oi.option(
            f"{technology.RELIC_SKIP_PREFIX}{relic}",
            f"{card_labels.relic_name(registry, relic)} - ignore 1 prerequisite",
            ref=("relic", relic),
        )
        for relic in technology.ignore_prerequisite_relics(state, player_id)
    ]
    if skips and any(o["value"].startswith("tech:") for o in options):
        # Skips matter only for research: hidden after a command token is picked.
        tokens = [o["value"] for o in options if o["value"].startswith("cc:")]
        inputs.append(oi.multi(
            "skips", "Skips: exhaust to ignore a prerequisite (research only)",
            skips, 0, len(skips), when=oi.when_not_in("reward", *tokens) if tokens else None,
        ))
    return inputs


@on_event(
    GameEvent.COMBAT_WON, Moment.AFTER, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH),
    condition=_won, decide=True, inputs=supremacy_inputs,
    covers=f"breakthroughs:{BREAKTHROUGH}", label="N'orr Supremacy",
)
def norr_supremacy(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """N'orr Supremacy: After you win a combat, either gain 1 command token or research a unit
    upgrade technology."""
    reward = str(ctx.get("params", {}).get("reward") or "")
    if reward.startswith("cc:"):
        if ctx.get("params", {}).get("skips"):
            raise ValueError("Skips only apply when you research a technology.")
        command_tokens.gain_from_reinforcements(state, player_id, {reward[3:]: 1})
    elif reward.startswith("tech:"):
        registry = _registry()
        raw = ctx.get("params", {}).get("skips") or []
        skips = [str(skip) for skip in raw] if isinstance(raw, list) else []
        plan = technology.plan_research(state, registry, player_id, reward[5:], skips)
        technology.apply_research(state, player_id, plan)

# --- PAX mechs (T-0116) ---
#
# PAX Valkyrie Exoskeleton, three clauses:
#   1. "After space combat, if you have ships in this system, this unit does not count against your
#      ships' capacity, but does after invasion."  -> ``capacity.cargo_exempt`` (read by
#      ``capacity.capacity_report``); the window opens at the end of a space combat in the system
#      (marker effect) and closes with the invasion step.
#   2. "After this unit uses SUSTAIN DAMAGE or is destroyed during Ground Combat, it produces 1
#      hit."
#   3. "If you are the active player, apply +1 to combat rolls of 1 infantry in this system."
_PAX = variants.BLACK_SPECTRUM
_FOUGHT = f"units:{MECH}:space_combat"  # marker: space combat fought in ``data["position"]``
rules_hooks.declare_data_driven(f"units:{MECH}", variant=_PAX)


def _valkyries_in(state: GameState, player_id: str, position: str) -> int:
    system = state.systems.get(position)
    if system is None:
        return 0
    return system.space_units.get(player_id, {}).get("mech", 0) + sum(
        by_player.get(player_id, {}).get("mech", 0) for by_player in system.planet_units.values()
    )


def _space_combat_ended(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("kind") == "space"


@on_event(
    GameEvent.COMBAT, Moment.END, HookSource(SOURCE_UNIT, MECH),
    condition=_space_combat_ended, covers=f"units:{MECH}", variant=_PAX,
    label="Valkyrie Exoskeleton: space combat fought",
)
def valkyrie_space_combat_fought(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Marks the system of a space combat: from now to the end of the invasion step the owner's
    mechs there do not count against capacity while they keep ships (clause 1)."""
    position = str(ctx.get("position") or "")
    if any(
        effect.data.get("position") == position
        for effect in active_effects.effects_for(state, player_id, _FOUGHT)
    ):
        return
    active_effects.add_effect(
        state, _FOUGHT, Duration.TACTICAL_ACTION, owner=player_id,
        data={"position": position, "silent": True},
    )


def _valkyrie_capacity_exempt(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Clause 1: a mech in the system's space area after a space combat there, while the owner
    still has ships in it, until the invasion step is over ("but does after invasion")."""
    position = str(ctx.get("position") or "")
    system = state.systems.get(position)
    if ctx.get("base_type") != "mech" or system is None:
        return False
    if state.invasion_resolved or state.tactical_step in (None, TacticalStep.PRODUCTION):
        return False
    if not any(
        effect.data.get("position") == position
        for effect in active_effects.effects_for(state, player_id, _FOUGHT)
    ):
        return False
    return any(
        n > 0 and is_space_unit(bt) for bt, n in system.space_units.get(player_id, {}).items()
    )


rules_hooks.register(
    rules_hooks.POINT_CAPACITY_CARGO_EXEMPT, HookSource(SOURCE_UNIT, MECH),
    HookKind.PERMIT, covers=f"units:{MECH}", variant=_PAX,
)(_valkyrie_capacity_exempt)


def _pax_hit_count(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """Hits one use produces: the card's number per mech that sustained / was destroyed."""
    return card_amounts.card_amount(_registry(), f"units:{MECH}", "hits") * int(
        ctx.get("count", 1)
    )


@on_event(
    GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, HookSource(SOURCE_UNIT, MECH),
    condition=_mech_sustained, covers=f"units:{MECH}", variant=_PAX,
    label="Valkyrie Exoskeleton",
)
def valkyrie_exoskeleton_pax(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """PAX Valkyrie Exoskeleton: after this unit uses SUSTAIN DAMAGE during ground combat it
    produces 1 hit (the official clause, number from the card text)."""
    opponent = _combat_opponent(state, player_id)
    if opponent is not None:
        battle.add_combat_hits(state, opponent, _pax_hit_count(state, player_id, ctx))


def _mech_destroyed_in_ground_combat(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    combat = state.active_combat
    return (
        ctx.get("player") == player_id
        and ctx.get("base_type") == "mech"
        and combat is not None
        and combat.kind == "ground"
        and combat.position == ctx.get("position")
        and combat.planet == ctx.get("zone")
    )


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, HookSource(SOURCE_UNIT, MECH),
    condition=_mech_destroyed_in_ground_combat, covers=f"units:{MECH}", variant=_PAX,
    label="Valkyrie Exoskeleton: hit when destroyed",
)
def valkyrie_destroyed_hit(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """PAX Valkyrie Exoskeleton: when this unit is destroyed during ground combat it produces 1
    hit (added to the hits of the roll step in progress, like the sustain hit - F_norr.md:62)."""
    opponent = _combat_opponent(state, player_id)
    if opponent is not None:
        battle.add_combat_hits(state, opponent, _pax_hit_count(state, player_id, ctx))
        ability_notes.note(
            state, player_id, f"units:{MECH}", "produces a hit as it is destroyed",
            position=str(ctx.get("position")), planet=str(ctx.get("zone")),
        )


@register(
    rules_hooks.POINT_COMBAT_SINGLE_UNIT_BONUS, HookSource(SOURCE_UNIT, MECH), HookKind.MODIFY,
    covers=f"units:{MECH}", variant=_PAX,
)
def valkyrie_infantry_bonus(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> int:
    """PAX Valkyrie Exoskeleton: if you are the active player, apply +1 to the combat rolls of 1
    infantry in this system. One infantry per system, however many Valkyries stand there (the
    card names one infantry; recorded in the ticket's decisions)."""
    if state.active_player_id != player_id or ctx.get("base_type") != "infantry":
        return 0
    if _valkyries_in(state, player_id, str(ctx.get("position") or "")) <= 0:
        return 0
    return card_amounts.card_amount(_registry(), f"units:{MECH}", "bonus")
