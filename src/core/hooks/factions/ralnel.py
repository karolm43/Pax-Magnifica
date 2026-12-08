"""The Ral Nel Consortium - every faction component (RULES.md 62.29).

Texts in docstrings are quotes from the assets (``catalog.faction_bundle("ralnel")``, units
``ralnel_destroyer`` / ``ralnel_destroyer2`` (Linkship I / II) / ``ralnel_flagship`` (Last
Dispatch) / ``ralnel_mech`` (Alarum), breakthrough ``ralnelbt`` (Data Skimmer)). Rulings:
``docs/rules_tirules/F_ral_nel.md``.

Engine points used/added: PERMIT ``movement.structures_transported`` (``movement.move_fleet``),
PERMIT ``units.zone_abilities_lost`` (``unit_abilities.zone_lost`` - SPACE CANNON, PRODUCTION,
capacity), blockaded structures in space (``floating_structures.destroy_blockaded``), FORBID
``space_cannon.borrowed`` (``space_cannon.borrowed_shooters``), PERMIT ``action_cards.skimmed``
(``card_draw._to_discard``, ``PlayerState.skimmed_action_cards``), the combat waiting after a
retreat announcement (``battle.announce_retreat``). No "Auto" anywhere (user decision 2026-11-27).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    board_graph,
    board_reinforcements,
    card_draw,
    command_tokens,
    cooperative,
    damage,
    destruction,
    direct_move,
    exhaust,
    faction_components,
    floating_structures,
    leaders,
    movement,
    promissory_play,
    rules_hooks,
    triggers,
    unit_abilities,
    unit_ops,
)
from src.core import offer_inputs as oi
from src.core.activity import DISPATCH_EFFECT, LANDED_EFFECT, SURVIVAL_EFFECT
from src.core.combat import resolve_unit_variant
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, Phase
from src.core.hex_grid import HexGrid
from src.core.hooks import card_labels
from src.core.reaction_cards import OpenWindow
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_ACTION_CARDS_SKIMMED,
    POINT_MOVEMENT_STRUCTURES_TRANSPORTED,
    POINT_PDS_UNLIMITED,
    POINT_SPACE_CANNON_BORROWED,
    POINT_UNIT_SUSTAIN_LOST,
    POINT_UNIT_ZONE_ABILITIES_LOST,
    SOURCE_BREAKTHROUGH,
    SOURCE_FACTION,
    SOURCE_LEADER,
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
from src.core.strategy_cards.common import DMZ_ATTACHMENT, STRUCTURE_LIMIT_PER_PLANET
from src.core.unit_catalog import is_space_unit, is_structure

FACTION = "ralnel"
SURVIVAL = "survivalinstinct"
MINIATURIZATION = "miniaturization"
NANOMACHINES = "nanomachines"
LINKSHIP2_TECH = "linkship2"
AGENT = "ralnelagent"
COMMANDER = "ralnelcommander"
HERO = "ralnelhero"
NANOLINK = "nanolink"
FLAGSHIP = "ralnel_flagship"
MECH = "ralnel_mech"
LINKSHIP = "ralnel_destroyer"
LINKSHIP2 = "ralnel_destroyer2"
BREAKTHROUGH = "ralnelbt"

GIVE = f"leaders:{AGENT}:give"  # Kan Kip Rel: the card to give (follow-up decision)
SIGNAL_AREAS = f"leaders:{HERO}"  # KeyMoment areas (``ralnel_signal``)
ALARUM_USES = f"units:{MECH}:uses"  # {position, planet, round, used, arrived}

_SPACE = "space"
_GROUND = ("infantry", "mech")
_SURVIVAL_SHIPS = 2  # "up to 2 of your ships"
_OJZ_SHIPS = 2  # "up to 2 of your ships"
_ALARUM_FORCES = 2  # "up to 2 of your ground forces"
_ALARUM_TAG = "ralnel_alarum"
# The accepted offer's context, kept across an X-89 pause (the effect ends with it: the uses
# record and ``triggers.repeat_offer`` read it).
_ALARUM_CTX = ("event", "moment", "kind", "phase", "attacker", "defender", "position",
               "planet", "round")
_AGENT_DRAW = 2  # "draw 2 action cards"
_HERO_TOKENS = 2  # "gain 2 command tokens"
_MODE_PDS, _MODE_REPAIR, _MODE_SWAP = "pds", "repair", "swap"
_LATER = "later"  # Kan Kip Rel: the receiver is chosen after the draw


def _registry() -> StaticDataRegistry:
    registry: StaticDataRegistry | None = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data is not loaded.")
    return registry


def _grid(state: GameState) -> HexGrid:
    return board_graph.bound_grid() or grid_from_state(state, _registry())


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    return ctx.get("params") or {}


def _neighbors(state: GameState, player_id: str, position: str) -> set[str]:
    """Systems adjacent to ``position`` for the player (RULES.md 61.7)."""
    return board_graph.neighbors_for_player(state, _grid(state), player_id, position)


def _ships(state: GameState, player_id: str, position: str) -> dict[str, int]:
    system = state.systems.get(position)
    own = system.space_units.get(player_id, {}) if system is not None else {}
    return {bt: n for bt, n in own.items() if n > 0 and is_space_unit(bt)}


def _planet_name(planet: str) -> str:
    return card_labels.planet_name(_registry(), planet)


def _system_label(state: GameState, position: str) -> str:
    return card_labels.describe_system(state, _registry(), position)


def ralnel_player(state: GameState) -> str | None:
    return next((p for p, ps in sorted(state.players.items()) if ps.faction == FACTION), None)


# ======================================================================== Survival Instinct


def survival_sources(state: GameState, player_id: str, position: str) -> list[str]:
    """Adjacent systems with the player's ships and without their command token."""
    if movement.entry_blocked(_grid(state), state, position, player_id) is not None:
        return []
    return [
        p for p in sorted(_neighbors(state, player_id, position))
        if _ships(state, player_id, p)
        and player_id not in state.systems[p].command_tokens
    ]


def _survival_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    position = str(ctx.get("position") or "")
    return (
        ctx.get("player") not in (None, player_id)
        and bool(_ships(state, player_id, position))
        and bool(survival_sources(state, player_id, position))
    )


def _ship_types(state: GameState, player_id: str, sources: list[str]) -> tuple[str, ...]:
    return tuple(sorted({bt for p in sources for bt in _ships(state, player_id, p)}))


def survival_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    position = str(ctx.get("position"))
    sources = survival_sources(state, decider, position)
    ships = direct_move.ship_options(state, registry, decider, sources,
                                     only=_ship_types(state, decider, sources))
    return [oi.unit_moves("moves", "Up to 2 ships to move into the active system", ships,
                          [position])]


@on_event(
    GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION), optional=True,
    condition=_survival_ready, inputs=survival_inputs, covers=f"abilities:{SURVIVAL}",
    label="Survival Instinct: move up to 2 ships into the active system",
)
def survival_instinct(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Survival Instinct: After another player activates a system that contains your ships: You
    may move up to 2 of your ships into the active system from adjacent systems that do not
    contain your command tokens. (Only ships - ⚠️ ASSUMPTION RULES.md 62.29.)"""
    position = str(ctx.get("position"))
    moves = direct_move.parse_moves(_params(ctx))
    allowed = set(survival_sources(state, player_id, position))
    total = sum(n for by_src in moves.values() for by in by_src.values() for n in by.values())
    if not moves or set(moves) != {position} or total > _SURVIVAL_SHIPS:
        raise ValueError("Move up to 2 of your ships into the active system.")
    if not set(moves[position]) <= allowed or any(
        not is_space_unit(bt) for by in moves[position].values() for bt in by
    ):
        raise ValueError("Choose ships in adjacent systems without your command tokens.")
    direct_move.apply_moves(state, _registry(), player_id, moves, fighters_free=True)
    active_effects.add_effect(
        state, SURVIVAL_EFFECT, Duration.TURN, owner=player_id,
        data={"moves": [[src, position, sum(by.values())]
                        for src, by in sorted(moves[position].items())], "silent": True},
    )
    ability_notes.note(state, player_id, f"abilities:{SURVIVAL}",
                       f"moves {total} ship(s) into system {position}")


# ========================================================================== Miniaturization


@register(POINT_MOVEMENT_STRUCTURES_TRANSPORTED, HookSource(SOURCE_FACTION, FACTION),
          HookKind.PERMIT, covers=f"abilities:{MINIATURIZATION}")
def structures_ride(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Miniaturization: Your structures can be transported by any ship; this does not require or
    count against capacity (``movement.move_fleet``)."""
    return True


@register(POINT_UNIT_ZONE_ABILITIES_LOST, HookSource(SOURCE_FACTION, FACTION), HookKind.PERMIT,
          covers=f"abilities:{MINIATURIZATION}")
def no_abilities_in_space(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Miniaturization: While your structures are in the space area, they cannot use their unit
    abilities (SPACE CANNON, PLANETARY SHIELD, PRODUCTION, the dock's fighter capacity)."""
    from src.core import rules_hooks
    from src.core.unit_catalog import is_structure

    reg = rules_hooks.bound_registry()
    base_type = ctx.get("base_type")
    if reg is None:
        return ctx.get("zone") == _SPACE and base_type in ("pds", "spacedock")
    return ctx.get("zone") == _SPACE and isinstance(base_type, str) and is_structure(base_type, reg)


def _in_space(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> list[str]:
    places = {str(ctx.get("position") or ""), str(ctx.get("from") or "")} - {""}
    return sorted(p for p in places if floating_structures.space_structures(state, player_id, p))


def _arrival_blockade(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return bool(_in_space(state, player_id, ctx))


def _combat_end_blockade(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("kind") == _SPACE and bool(_in_space(state, player_id, ctx))


def _destroyed_outside_assignment(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    from src.core.game_state import WindowType  # local: keep the import list short

    window = state.pending_window
    assigning = window is not None and window.window_type is WindowType.COMBAT_ASSIGN_HITS
    return (
        not assigning and ctx.get("zone") == _SPACE
        and is_space_unit(str(ctx.get("base_type") or ""))
        and bool(_in_space(state, player_id, ctx))
    )


def _destroy_blockaded(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Miniaturization ruling 2: structures in a space area stay "until they are blockaded" -
    ⚠️ ASSUMPTION (RULES.md 62.29): then they are destroyed, as a Floating Factory."""
    for position in _in_space(state, player_id, ctx):
        lost = floating_structures.destroy_blockaded(state, position).get(player_id, {})
        if lost:
            ability_notes.note(state, player_id, f"abilities:{MINIATURIZATION}",
                               f"blockaded structures destroyed in system {position}")


_MINI = HookSource(SOURCE_FACTION, FACTION)
on_event(GameEvent.SHIPS_MOVED, Moment.AFTER, _MINI, condition=_arrival_blockade,
         label="Miniaturization: blockaded")(_destroy_blockaded)
on_event(GameEvent.COMBAT, Moment.END, _MINI, condition=_combat_end_blockade,
         label="Miniaturization: blockaded")(_destroy_blockaded)
on_event(GameEvent.UNIT_DESTROYED, Moment.AFTER, _MINI, condition=_destroyed_outside_assignment,
         label="Miniaturization: blockaded")(_destroy_blockaded)


def structure_room(state: GameState, player_id: str, planet: str, base_type: str) -> int:
    """How many more structures of ``base_type`` the player may have on the planet (R_structures:
    1 space dock, 2 PDS; Homeland Defense Act; none on a Demilitarized Zone)."""
    if DMZ_ATTACHMENT in state.planet_attachments.get(planet, []):
        return 0
    if base_type == "pds" and rules_hooks.permits(POINT_PDS_UNLIMITED, state, player_id):
        return 99
    position = next((p for p, s in state.systems.items() if planet in s.planet_owners), None)
    have = 0
    if position is not None:
        have = state.systems[position].planet_units.get(planet, {}).get(player_id, {}).get(
            base_type, 0)
    return max(0, STRUCTURE_LIMIT_PER_PLANET[base_type] - have)


def _owned_planets(state: GameState, player_id: str, position: str) -> list[str]:
    system = state.systems.get(position)
    if system is None:
        return []
    return sorted(p for p, owner in system.planet_owners.items() if owner == player_id)


def _landing_options(
    state: GameState, player_id: str, sources: list[tuple[str, str]], position: str
) -> list[dict[str, Any]]:
    """``"<system>|<zone>|<type>|<n>><planet>"``: a structure (chip) onto a planet (MAP)."""
    registry = _registry()
    options: list[dict[str, Any]] = []
    planets = _owned_planets(state, player_id, position)
    for source, zone in sources:
        system = state.systems.get(source)
        units = (system.space_units.get(player_id, {}) if zone == _SPACE
                 else system.planet_units.get(zone, {}).get(player_id, {})) if system else {}
        for bt in list(units):
            if not is_structure(bt, registry):
                continue
            name = unit_name(state, registry, player_id, bt)
            for i in range(units.get(bt, 0)):
                for planet in planets:
                    if structure_room(state, player_id, planet, bt) <= 0:
                        continue
                    meta = oi.unit_at(state, player_id, bt, position=source,
                                      planet=None if zone == _SPACE else zone)
                    options.append(oi.option(
                        f"{source}|{zone}|{bt}|{i}>{planet}", f"{name} → {_planet_name(planet)}",
                        meta={**meta, "planet": planet, "target": planet},
                    ))
    return options


def land_structures(
    state: GameState, player_id: str, picked: list[str], allowed: list[dict[str, Any]],
    covers: str,
) -> int:
    """Moves the picked structures onto planets (validated against ``allowed``) and records the
    landings for the Activity feed / board FX. Returns how many structures moved."""
    values = {str(o["value"]) for o in allowed}
    units = [oi.split_move(v)[0] for v in picked]
    if not set(picked) <= values or len(set(units)) != len(units):
        raise ValueError("Choose each structure once, onto a planet you control.")
    planned: Counter[tuple[str, str]] = Counter()
    moves: Counter[tuple[str, str, str, str]] = Counter()
    for value in picked:
        unit, planet = oi.split_move(value)
        source, zone, bt, _ = unit.split("|")
        planned[(planet, bt)] += 1
        moves[(source, zone, bt, planet)] += 1
    for (planet, bt), n in planned.items():
        if n > structure_room(state, player_id, planet, bt):
            raise ValueError(f"{_planet_name(planet)} cannot hold that many of those structures.")
    landings: list[list[Any]] = []
    for (source, zone, bt, planet), n in sorted(moves.items()):
        dest_pos = next(p for p, s in state.systems.items() if planet in s.planet_owners)
        unit_ops.transfer_units(state, state.systems[source], zone, state.systems[dest_pos],
                                planet, player_id, bt, n)
        landings.append([_SPACE if source == dest_pos else source, planet, dest_pos, n])
    active_effects.add_effect(
        state, LANDED_EFFECT, Duration.TURN, owner=player_id,
        data={"landings": landings, "silent": True},
    )
    total = sum(moves.values())
    ability_notes.note(state, player_id, covers, f"places {total} structure(s) onto planets")
    return total


def miniaturization_landings(state: GameState, player_id: str) -> list[dict[str, Any]]:
    """Every "structure in a space area -> planet you control in that system" option."""
    options: list[dict[str, Any]] = []
    for position in sorted(state.systems):
        if floating_structures.space_structures(state, player_id, position):
            options += _landing_options(state, player_id, [(position, _SPACE)], position)
    return options


def _landing_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(miniaturization_landings(state, player_id))


def landing_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = miniaturization_landings(state, decider)
    return [oi.multi("structures", "Structures to place onto planets (click a planet)",
                     options, 1, len(options))]


@on_event(
    GameEvent.TACTICAL_ACTION, Moment.END, HookSource(SOURCE_FACTION, FACTION), optional=True,
    condition=_landing_ready, inputs=landing_inputs, covers=f"abilities:{MINIATURIZATION}",
    label="Miniaturization: place structures onto planets",
)
def miniaturization(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Miniaturization: At the end of your tactical actions: You may place your structures that
    are in space areas onto planets you control in their respective systems."""
    picked = [str(v) for v in _params(ctx).get("structures") or ()]
    if not picked:
        raise ValueError("Choose the structures to place.")
    land_structures(state, player_id, picked, miniaturization_landings(state, player_id),
                    f"abilities:{MINIATURIZATION}")


# ============================================================================= Nanomachines


def _pds_planets(state: GameState, player_id: str) -> list[str]:
    from src.core.strategy_cards import common  # local: strategy cards import hook modules

    return [
        planet for planet in common.owned_planets(state, player_id)
        if common.structure_problem(state, player_id, planet, "pds", allow_board=True) is None
    ]


def _modes(state: GameState, player_id: str) -> list[dict[str, Any]]:
    options: list[dict[str, Any]] = []
    if _pds_planets(state, player_id):
        options.append(oi.option(_MODE_PDS, "Place 1 PDS on a planet you control"))
    options.append(oi.option(_MODE_REPAIR, "Repair all of your damaged units"))
    if state.players[player_id].private.action_cards and (
        state.decks.action_card_deck or state.decks.action_card_discard
    ):
        options.append(oi.option(_MODE_SWAP, "Discard 1 action card to draw 1 action card"))
    return options


@register_effect_inputs(f"technologies:{NANOMACHINES}")
def nanomachines_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    from src.core.hooks.factions.yssaril import card_name

    planets = [
        oi.option(p, card_labels.describe_planet(state, registry, p), meta={"planet": p})
        for p in _pds_planets(state, player_id)
    ]
    inputs = [
        oi.choice("mode", "Nanomachines", _modes(state, player_id)),
        oi.choice("planet", "Planet for the PDS", planets, when=oi.when_in("mode", _MODE_PDS)),
    ]
    if board_reinforcements.needs_board_source(state, player_id, "pds"):
        sources = board_reinforcements.map_source_options(state, registry, player_id, "pds")
        inputs.append(oi.choice("source", "PDS to take from the board (no PDS in reinforcements)",
                                sources, when=oi.when_in("mode", _MODE_PDS)))
    cards = [
        oi.option(card, card_name(registry, card), ref=("actionCard", card))
        for card in dict.fromkeys(state.players[player_id].private.action_cards)
    ]
    inputs.append(oi.choice("card", "Action card to discard", cards,
                            when=oi.when_in("mode", _MODE_SWAP)))
    return inputs


@register_effect(f"technologies:{NANOMACHINES}")
def nanomachines(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Nanomachines: ACTION: Exhaust this card to place 1 PDS on a planet you control. / ACTION:
    Exhaust this card to repair all of your damaged units. / ACTION: Exhaust this card and discard
    1 action card to draw 1 action card. (One of the three - ruling 1.)"""
    player = state.players[player_id]
    if NANOMACHINES in player.exhausted_technologies:
        raise ValueError("Nanomachines is exhausted.")
    mode = str(params.get("mode") or "")
    if mode not in {str(o["value"]) for o in _modes(state, player_id)}:
        raise ValueError("Choose one of the Nanomachines abilities.")
    exhaust.exhaust_technology(state, player_id, NANOMACHINES)
    covers = f"technologies:{NANOMACHINES}"
    if mode == _MODE_PDS:
        planet = str(params.get("planet") or "")
        if planet not in _pds_planets(state, player_id):
            raise ValueError("Choose a planet you control that can hold another PDS.")
        position = next(p for p, s in state.systems.items() if planet in s.planet_owners)
        source = params.get("source")
        board_reinforcements.place_unit(
            state, state.systems[position], planet, player_id, "pds",
            source=str(source) if source else None,
        )
        ability_notes.note(state, player_id, covers, f"places 1 PDS on {_planet_name(planet)}",
                           position=position)
    elif mode == _MODE_REPAIR:
        repaired = damage.repair_player(state, player_id)
        ability_notes.note(state, player_id, covers, f"repairs {repaired} damaged unit(s)")
    else:
        card = str(params.get("card") or "")
        if card not in player.private.action_cards:
            raise ValueError("Choose an action card from your hand to discard.")
        card_draw.discard_specific_action_cards(state, player_id, [card])  # before the draw
        card_draw.draw_action_cards(state, player_id, 1)
        ability_notes.note(state, player_id, covers, "discards 1 action card and draws 1")


# =============================================================================== Linkships


@register(POINT_SPACE_CANNON_BORROWED, HookSource(SOURCE_UNIT, LINKSHIP), HookKind.FORBID,
          covers=f"units:{LINKSHIP}")
def linkship_one(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
    """Linkship I: This unit can use the SPACE CANNON ability of one of your structures in its
    space area; each structure can only be triggered once (``space_cannon.borrowed_shooters``)."""
    return {"destroyer:once"}


@register(POINT_SPACE_CANNON_BORROWED, HookSource(SOURCE_UNIT, LINKSHIP2), HookKind.FORBID,
          covers=f"technologies:{LINKSHIP2_TECH}")
def linkship_two(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
    """Linkship II: This unit can use the SPACE CANNON ability of one of your structures in its
    space area; each linkship can trigger the same structure."""
    return {"destroyer:each"}


# ==================================================================== Last Dispatch (flagship)


def _has_sustain(state: GameState, owner: str, base_type: str, position: str) -> bool:
    """SUSTAIN DAMAGE the unit has NOW (damaged or not - ruling 2; lost abilities - 2.1)."""
    player = state.players.get(owner)
    if player is None:
        return False
    unit = rules_hooks.effective_unit(state, owner, resolve_unit_variant(
        _registry(), player.faction, player.technologies, base_type,
        player.breakthrough_unlocked, player.breakthrough_flipped,
    ))
    if unit is None or not unit.sustain_damage:
        return False
    if base_type in rules_hooks.forbidden(POINT_UNIT_SUSTAIN_LOST, state, owner):
        return False
    return not unit_abilities.lost(state, owner, position)


def dispatch_targets(state: GameState, player_id: str, position: str) -> list[tuple[str, str]]:
    """``(owner, type)`` of other players' ships in the system without SUSTAIN DAMAGE."""
    system = state.systems.get(position)
    if system is None:
        return []
    return [
        (owner, bt) for owner in sorted(system.space_units)
        if owner != player_id and owner in state.players
        for bt, n in sorted(system.space_units[owner].items())
        if n > 0 and is_space_unit(bt) and not _has_sustain(state, owner, bt, position)
    ]


def _dispatch_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    ships = ctx.get("ships") or {}
    return (
        ctx.get("player") == player_id and ctx.get("kind") == "retreat"
        and int(ships.get("flagship", 0)) > 0
        and bool(dispatch_targets(state, player_id, str(ctx.get("from") or "")))
    )


def dispatch_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    position = str(ctx.get("from"))
    options = [
        oi.option(f"{owner}|{bt}", f"{unit_name(state, registry, owner, bt)} "
                  f"({card_labels.describe_player(state, registry, owner)})",
                  meta=oi.unit_at(state, owner, bt, position=position))
        for owner, bt in dispatch_targets(state, decider, position)
    ]
    return [oi.choice("ship", "Ship to destroy", options, always=True)]


_DISPATCH_TAG = "ralnel:last_dispatch"


@on_event(
    GameEvent.SHIPS_MOVED, Moment.AFTER, HookSource(SOURCE_UNIT, FLAGSHIP), optional=True,
    condition=_dispatch_ready, inputs=dispatch_inputs, covers=f"units:{FLAGSHIP}",
    label="Last Dispatch: destroy 1 ship",
)
def last_dispatch(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Last Dispatch: When this unit retreats, you may destroy 1 ship in the active system that
    does not have SUSTAIN DAMAGE."""
    position = str(ctx.get("from"))
    owner, _, bt = str(_params(ctx).get("ship") or "").partition("|")
    if (owner, bt) not in dispatch_targets(state, player_id, position):
        raise ValueError("Choose another player's ship without SUSTAIN DAMAGE in that system.")
    # The one destruction point (T-0242): the owner's Metali Void Shielding may keep the ship.
    if destruction.destroy(
        state, position, _SPACE, owner, {bt: 1}, ships=True,
        resume={
            "tag": _DISPATCH_TAG, "position": position, "player": player_id,
            "owner": owner, "base_type": bt,
        },
    ):
        return
    _dispatch_tail(state, player_id, owner, bt, position)


@destruction.register_continuation(_DISPATCH_TAG)
def _dispatch_continuation(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """The Last Dispatch note after the destruction answer (new state)."""
    position = str(resume.get("position") or "")
    owner = str(resume.get("owner") or "")
    base_type = str(resume.get("base_type") or "")
    player_id = str(resume.get("player") or "")
    removed = (resume.get(destruction.REMOVED_KEY) or {}).get(base_type) or {}
    if position in state.systems and sum(int(n or 0) for n in removed.values()) > 0:
        _dispatch_tail(state, player_id, owner, base_type, position)
    return state


def _dispatch_tail(
    state: GameState, player_id: str, owner: str, base_type: str, position: str
) -> None:
    active_effects.add_effect(
        state, DISPATCH_EFFECT, Duration.TURN, owner=player_id,
        data={"unit": base_type, "victim": owner, "position": position, "silent": True},
    )
    ability_notes.note(state, player_id, f"units:{FLAGSHIP}",
                       f"destroys 1 {unit_name(state, _registry(), owner, base_type)}")


# ============================================================================== Alarum (mech)


def _alarum_record(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> dict[str, Any]:
    for effect in active_effects.effects_for(state, player_id, ALARUM_USES):
        data = effect.data
        if (data.get("position"), data.get("planet"), data.get("round")) == (
            ctx.get("position"), ctx.get("planet"), ctx.get("round")
        ):
            return dict(data)
    return {"used": 0, "arrived": 0}


def alarums_left(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """Alarums on the combat planet that have not used their ability this round (a mech that
    arrived through an Alarum this round cannot - ruling 2)."""
    system = state.systems.get(str(ctx.get("position")))
    planet = str(ctx.get("planet") or "")
    if system is None or not planet:
        return 0
    mechs = system.planet_units.get(planet, {}).get(player_id, {}).get("mech", 0)
    record = _alarum_record(state, player_id, ctx)
    return max(0, mechs - int(record["used"]) - int(record["arrived"]))


def alarum_sources(state: GameState, player_id: str, position: str) -> list[tuple[str, str]]:
    """``(system, planet)`` with the player's ground forces in ADJACENT systems (ruling 1)."""
    found: list[tuple[str, str]] = []
    for p in sorted(_neighbors(state, player_id, position) - {position}):
        system = state.systems.get(p)
        for planet, by in sorted((system.planet_units if system else {}).items()):
            if any(by.get(player_id, {}).get(bt, 0) > 0 for bt in _GROUND):
                found.append((p, planet))
    return found


def _alarum_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("kind") == "ground" and ctx.get("phase", "combat") == "combat"
        and player_id in (ctx.get("attacker"), ctx.get("defender"))
        and alarums_left(state, player_id, ctx) > 0
        and bool(alarum_sources(state, player_id, str(ctx.get("position"))))
    )


def alarum_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options: list[dict[str, Any]] = []
    for position, planet in alarum_sources(state, decider, str(ctx.get("position"))):
        units = state.systems[position].planet_units[planet].get(decider, {})
        for bt in _GROUND:
            name = unit_name(state, registry, decider, bt)
            options += [
                oi.option(f"{position}|{planet}|{bt}|{i}", f"{name} ({_planet_name(planet)})",
                          meta=oi.unit_at(state, decider, bt, position=position, planet=planet))
                for i in range(units.get(bt, 0))
            ]
    target = _planet_name(str(ctx.get("planet")))
    return [oi.multi("forces", f"Up to 2 ground forces to move to {target}", options, 1,
                     min(_ALARUM_FORCES, len(options)))]


@on_event(
    GameEvent.COMBAT_ROUND, Moment.END, HookSource(SOURCE_UNIT, MECH), optional=True,
    condition=_alarum_ready, inputs=alarum_inputs, covers=f"units:{MECH}",
    label="Alarum: move up to 2 ground forces to this planet",
)
def alarum(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Alarum: At the end of a round of combat on this planet, you may move up to 2 of your ground
    forces to this planet from planets in adjacent systems."""
    position, planet = str(ctx.get("position")), str(ctx.get("planet"))
    picked = list(dict.fromkeys(str(v) for v in _params(ctx).get("forces") or ()))
    fields = alarum_inputs(state, _registry(), player_id, ctx)
    allowed = {str(o["value"]) for o in fields[0]["options"]}
    if not picked or len(picked) > _ALARUM_FORCES or not set(picked) <= allowed:
        raise ValueError("Choose up to 2 of your ground forces on planets in adjacent systems.")
    _alarum_run(state, {
        "player": player_id,
        "position": position,
        "planet": planet,
        "picked": picked,
        "ctx": {key: ctx.get(key) for key in _ALARUM_CTX},
    })


def _alarum_entries(picked: Any) -> list[tuple[tuple[str, str, str], int]]:
    """``((source system, source planet, base type), count)`` of the picked forces, in a stable
    order (the same order every time the continuation re-enters the effect)."""
    moves: Counter[tuple[str, str, str]] = Counter()
    for value in picked or ():
        source, src_planet, bt, _ = str(value).split("|")
        moves[(source, src_planet, bt)] += 1
    return sorted(moves.items())


def _alarum_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Moves the picked ground forces; a gravity rift's losses ask the one destruction point first.

    The rift roll happens once per move, so a paused move stores its roll (``pending``) and the
    continuation transfers what really survived. ``next`` = the first move not resolved yet; the
    uses record, the note and the next Alarum offer follow once every move is done (T-0240).
    """
    player_id = str(resume.get("player") or "")
    position = str(resume.get("position") or "")
    planet = str(resume.get("planet") or "")
    ctx = {str(key): value for key, value in (resume.get("ctx") or {}).items()}
    entries = _alarum_entries(resume.get("picked"))
    arrived_mechs = int(resume.get("arrived") or 0)
    dest = state.systems.get(position)
    if dest is None:
        return False
    pending = resume.get("pending") or {}
    if pending:
        source = str(pending.get("source") or "")
        src_planet = str(pending.get("planet") or "")
        base_type = str(pending.get("base_type") or "")
        system = state.systems.get(source)
        if system is not None:
            gone = max(
                0,
                int(pending.get("before") or 0)
                - unit_ops.count_in_zone(system, src_planet, player_id, base_type),
            )
            left = max(0, int(pending.get("count") or 0) - gone)
            if left:
                unit_ops.transfer_units(
                    state, system, src_planet, dest, planet, player_id, base_type, left
                )
                if base_type == "mech":
                    arrived_mechs += left
    grid = _grid(state)
    for index in range(int(resume.get("next") or 0), len(entries)):
        (source, src_planet, base_type), count = entries[index]
        lost: Mapping[str, int] = {}
        if movement.is_gravity_rift(grid, source):
            lost = movement.roll_rift_exit(state, player_id, {base_type: count}, source)
        gone = int(lost.get(base_type, 0))
        if gone:
            step = {
                **{key: value for key, value in resume.items() if key != "pending"},
                "tag": _ALARUM_TAG,
                "next": index + 1,
                "arrived": arrived_mechs,
                "pending": {
                    "source": source, "planet": src_planet, "base_type": base_type,
                    "count": count, "before": unit_ops.count_in_zone(
                        state.systems.get(source), src_planet, player_id, base_type
                    ),
                },
            }
            if destruction.destroy(
                state, source, src_planet, player_id, {base_type: gone}, resume=step
            ):
                return True
        if count - gone > 0:
            unit_ops.transfer_units(
                state, state.systems[source], src_planet, state.systems[position], planet,
                player_id, base_type, count - gone,
            )
            if base_type == "mech":
                arrived_mechs += count - gone
    record = _alarum_record(state, player_id, ctx)
    active_effects.remove_by_key(state, ALARUM_USES, owner=player_id)
    active_effects.add_effect(
        state, ALARUM_USES, Duration.COMBAT, owner=player_id,
        data={"position": position, "planet": planet, "round": ctx.get("round"),
              "used": int(record["used"]) + 1,
              "arrived": int(record["arrived"]) + arrived_mechs, "silent": True},
    )
    ability_notes.note(state, player_id, f"units:{MECH}",
                       f"moves {len(resume.get('picked') or ())} ground force(s) to "
                       f"{_planet_name(planet)}")
    if alarums_left(state, player_id, ctx) > 0:
        triggers.repeat_offer(state, player_id, f"units:{MECH}", ctx)
    return False


@destruction.register_continuation(_ALARUM_TAG)
def _continue_alarum(
    state: GameState, _grid: HexGrid, _registry_: Any, resume: Mapping[str, Any]
) -> GameState:
    """Finishes Alarum after an X-89 owner's answer: the surviving forces still move (T-0240)."""
    _alarum_run(state, resume)
    return state


# ======================================================================= Kan Kip Rel (agent)


def _receivers(state: GameState, owner: str) -> list[str]:
    return [p for p in sorted(state.players) if p != owner]


def _receiver_of(state: GameState, _owner: str, value: str) -> str | None:
    return value if value in state.players else None


# Cooperative agent (RULES.md 54.15, checklist): another player may ask / pay to be the receiver;
# ACTION: requested only during the Ral Nel's turn, it uses the Ral Nel's component action.
cooperative.register_pull_component(
    "leader", AGENT, _receivers, mutual=True, target="player", target_of=_receiver_of
)


@faction_components.blocker("leader", AGENT)
def _agent_blocker(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> str | None:
    if len(state.players) < 2:
        return "There is no other player to give a card to."
    if not state.decks.action_card_deck and not state.decks.action_card_discard:
        return "The action card deck is empty."
    return None


@register_effect_inputs(f"leaders:{AGENT}")
def agent_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """The receiver now (a cooperative deal names the requester) or after seeing the cards."""
    options = [oi.option(_LATER, "Choose after drawing")] + [
        oi.option(pid, card_labels.describe_player(state, registry, pid))
        for pid in _receivers(state, player_id)
    ]
    return [oi.choice("player", "Player who receives 1 of the drawn cards", options)]


@register_effect(f"leaders:{AGENT}")
def kan_kip_rel(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Kan Kip Rel: ACTION: Exhaust this card to draw 2 action cards; give 1 of those cards to
    another player (a card drawn by this ability - ruling 1)."""
    receiver = str(params.get("player") or _LATER)
    if receiver != _LATER and receiver not in _receivers(state, player_id):
        raise ValueError("Choose another player to receive the card.")
    before = Counter(state.players[player_id].private.action_cards)
    card_draw.draw_action_cards(state, player_id, _AGENT_DRAW)
    drawn = list((Counter(state.players[player_id].private.action_cards) - before).elements())
    if not drawn:
        return
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "ability": GIVE, "drawn": sorted(drawn),
             "receiver": "" if receiver == _LATER else receiver},
    )


def _still_drawn(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> list[str]:
    hand = Counter(state.players[player_id].private.action_cards)
    return sorted((Counter(str(c) for c in ctx.get("drawn") or ()) & hand).elements())


def give_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    from src.core.hooks.factions.yssaril import card_name

    cards = [
        oi.option(card, card_name(registry, card), ref=("actionCard", card))
        for card in dict.fromkeys(_still_drawn(state, decider, ctx))
    ]
    fixed = str(ctx.get("receiver") or "")
    players = [
        oi.option(pid, card_labels.describe_player(state, registry, pid))
        for pid in sorted(state.players) if pid != decider and pid == (fixed or pid)
    ]
    return [oi.choice("card", "Card to give (one you just drew)", cards, always=True),
            oi.choice("player", "Player who receives it", players, always=True)]


_GIVE_RULE = declare_rule_source("kan_kip_rel_give")  # also the Yssaril through Ssruu


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _GIVE_RULE, where={"ability": GIVE},
    condition=lambda state, pid, ctx: ctx.get("player") == pid and bool(
        _still_drawn(state, pid, ctx)),
    decide=True, inputs=give_inputs, covers=f"leaders:{AGENT}",
    label="Kan Kip Rel: give 1 of the drawn cards",
)
def give_card(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    params = _params(ctx)
    card, target = str(params.get("card") or ""), str(params.get("player") or "")
    if card not in _still_drawn(state, player_id, ctx):
        raise ValueError("Give one of the cards you drew with Kan Kip Rel.")
    if target == player_id or target not in state.players:
        raise ValueError("Choose another player.")
    if ctx.get("receiver") and target != ctx.get("receiver"):
        raise ValueError("The card goes to the player chosen when Kan Kip Rel was used.")
    card_draw.give_action_card(state, player_id, target, card)
    receiver = card_labels.describe_player(state, _registry(), target)
    ability_notes.note(state, player_id, f"leaders:{AGENT}", f"gives 1 action card to {receiver}")


# ==================================================================== Watchful Ojz (commander)


# Unlock: "Be the last player to pass during the action phase." - an event, checked when that
# pass happens (``ojz_unlock``). ``covers`` = the commander's unlock key, so the PAX gate sees
# this hook (``rules_hooks.variant_active_for`` maps ``unlocks:<leader>`` to the leader).
rules_hooks.declare_core_rule(f"unlocks:{COMMANDER}")


@on_event(GameEvent.LAST_PLAYER_PASSED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
          condition=lambda _s, pid, ctx: ctx.get("player") == pid,
          covers=f"unlocks:{COMMANDER}", label="Watchful Ojz: unlock")
def ojz_unlock(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    if leaders.state_of(state, _registry(), player_id, COMMANDER) == leaders.LOCKED:
        leaders.unlock(state, _registry(), player_id, COMMANDER)


def ojz_destinations(state: GameState, player_id: str, position: str) -> list[str]:
    """Adjacent systems without other players' ships that the ships may enter (ruling 2)."""
    grid = _grid(state)
    found: list[str] = []
    for p in sorted(_neighbors(state, player_id, position)):
        system = state.systems.get(p)
        others = any(
            owner != player_id and any(n > 0 and is_space_unit(bt) for bt, n in by.items())
            for owner, by in (system.space_units.items() if system else ())
        )
        if not others and movement.entry_blocked(grid, state, p, player_id) is None:
            found.append(p)
    return found


def _ojz_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    position = str(ctx.get("position") or "")
    return (
        ctx.get("player") == player_id and bool(_ships(state, player_id, position))
        and bool(ojz_destinations(state, player_id, position))
    )


def ojz_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    position = str(ctx.get("position"))
    ships = direct_move.ship_options(state, registry, decider, [position],
                                     only=tuple(sorted(_ships(state, decider, position))))
    return [oi.unit_moves("moves", "Up to 2 ships to retreat at once (one system)", ships,
                          ojz_destinations(state, decider, position))]


@on_event(
    GameEvent.RETREAT_DECLARED, Moment.AFTER, HookSource(SOURCE_LEADER, COMMANDER), optional=True,
    condition=_ojz_ready, inputs=ojz_inputs, covers=f"leaders:{COMMANDER}",
    label="Watchful Ojz: retreat up to 2 ships now",
)
def watchful_ojz(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Watchful Ojz: When you declare a retreat Immediately retreat up to 2 of your ships from the
    active system to an adjacent system that does not contain another player's ships. Place a
    command token from your reinforcements into that system."""
    position = str(ctx.get("position"))
    moves = direct_move.parse_moves(_params(ctx))
    if len(moves) != 1:
        raise ValueError("Retreat the ships to one adjacent system.")
    dest_pos, by_source = next(iter(moves.items()))
    ships = by_source.get(position, {})
    total = sum(ships.values())
    if set(by_source) != {position} or not 0 < total <= _OJZ_SHIPS:
        raise ValueError("Choose up to 2 of your ships in the active system.")
    if dest_pos not in ojz_destinations(state, player_id, position):
        raise ValueError("Choose an adjacent system without other players' ships.")
    own = _ships(state, player_id, position)
    if any(own.get(bt, 0) < n or not is_space_unit(bt) for bt, n in ships.items()):
        raise ValueError("Choose your ships in the active system.")
    origin, dest = state.systems[position], board_graph.ensure_system(state, dest_pos)
    for bt, n in sorted(ships.items()):
        unit_ops.transfer_units(state, origin, _SPACE, dest, _SPACE, player_id, bt, n)
    movement.fire_ships_moved(state, player_id, dest_pos, position, dict(ships), kind="retreat")
    placed = False
    if command_tokens.reinforcements(state, player_id) > 0:
        placed = command_tokens.place_on_board_from_reinforcements(state, dest, player_id)
    ability_notes.note(
        state, player_id, f"leaders:{COMMANDER}",
        f"retreats {total} ship(s) to system {dest_pos}"
        + (" and places a command token there" if placed else ""),
    )


# ====================================================== Director Nel (hero, Signal Intrusion)


def _hero_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return (
        state.players[player_id].passed
        and leaders.is_ready(state, _registry(), player_id, HERO)
    )


def hero_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    amount = min(_HERO_TOKENS, command_tokens.reinforcements(state, decider))
    if amount <= 0:
        return []
    names = {"tactical": "Tactic", "fleet": "Fleet", "strategic": "Strategy"}
    options = [
        oi.option(pool, f"{names[pool]} pool", f"{pool}#{index}")
        for pool in command_tokens.POOLS for index in range(amount)
    ]
    return [oi.multi("pools", "Pools for the 2 command tokens", options, amount, amount)]


@on_event(
    GameEvent.LAST_PLAYER_PASSED, Moment.AFTER, HookSource(SOURCE_LEADER, HERO), optional=True,
    condition=_hero_ready, inputs=hero_inputs, covers=f"leaders:{HERO}",
    label="Director Nel: Signal Intrusion",
)
def signal_intrusion(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Director Nel - Signal Intrusion: After the last player passes You may choose to no longer
    be passed; if you do, gain 2 command tokens, draw 1 action card, and purge this card."""
    amount = min(_HERO_TOKENS, command_tokens.reinforcements(state, player_id))
    pools = [str(p) for p in _params(ctx).get("pools") or ()]
    if len(pools) != amount or any(p not in command_tokens.POOLS for p in pools):
        raise ValueError(f"Choose a pool for each of the {amount} command tokens.")
    faction_components.pay_cost(state, _registry(), player_id, "leader", HERO, ctx)
    state.players[player_id].passed = False
    if state.active_player_id == player_id:
        # Their own pass was this turn's action (ruling 1): the turn still ends normally and the
        # next one is theirs (ruling 2).
        state.players[player_id].took_action_this_turn = True
    if amount:
        command_tokens.gain_from_reinforcements(state, player_id, dict(Counter(pools)))
    card_draw.draw_action_cards(state, player_id, 1)
    areas = {p: "ralnel_signal" for p in _signal_systems(state, player_id)}
    active_effects.add_effect(state, SIGNAL_AREAS, Duration.TURN, owner=player_id,
                              data={"areas": areas, "silent": True})
    ability_notes.note(state, player_id, f"leaders:{HERO}", "is no longer passed")


def _signal_systems(state: GameState, player_id: str) -> list[str]:
    """The Ral Nel home system and every system with a Ral Nel unit (board FX)."""
    found = {
        p for p, s in state.systems.items()
        if any(n > 0 for n in s.space_units.get(player_id, {}).values())
        or any(n > 0 for by in s.planet_units.values() for n in by.get(player_id, {}).values())
    }
    home = state.players[player_id].home_position
    if home:
        found.add(home)
    return sorted(found)


# =================================================================== Nano-Link Permit (PN)


def nanolink_options(state: GameState, player_id: str, position: str) -> list[dict[str, Any]]:
    """Structures in adjacent systems without the holder's command tokens -> a planet the holder
    controls in the active system."""
    sources: list[tuple[str, str]] = []
    for p in sorted(_neighbors(state, player_id, position) - {position}):
        system = state.systems.get(p)
        if system is None or player_id in system.command_tokens:
            continue
        zones = [_SPACE, *sorted(system.planet_units)]
        for zone in zones:
            units = (system.space_units.get(player_id, {}) if zone == _SPACE
                     else system.planet_units[zone].get(player_id, {}))
            from src.core import rules_hooks

            reg = rules_hooks.bound_registry()
            if reg is None:
                hit = any(count > 0 and bt in ("pds", "spacedock") for bt, count in units.items())
            else:
                hit = any(count > 0 and is_structure(bt, reg) for bt, count in units.items())
            if hit:
                sources.append((p, zone))
    return _landing_options(state, player_id, sources, position)


@promissory_play.condition(NANOLINK)
def _nanolink_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    position = str(window.ctx.get("position") or "")
    if not nanolink_options(state, player_id, position):
        return "You have no structures in adjacent systems that could move onto your planets here."
    return None


@register_effect_inputs(f"promissory_notes:{NANOLINK}")
def nanolink_inputs(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    options = nanolink_options(state, player_id, str(state.active_system or ""))
    return [oi.multi("structures", "Structures to move onto your planets here (click a planet)",
                     options, 1, max(1, len(options)))]


@register_effect(f"promissory_notes:{NANOLINK}")
def nano_link_permit(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Nano-Link Permit: After you activate a system: You may move your structures from adjacent
    systems that do not contain your command tokens onto planets you control in the active system.
    Then, return this card to the Ral Nel player (``promissory_play`` returns it). Moved directly,
    not transported (ruling 2)."""
    position = str(state.active_system or "")
    picked = [str(v) for v in params.get("structures") or ()]
    if not picked:
        raise ValueError("Choose the structures to move.")
    land_structures(state, player_id, picked, nanolink_options(state, player_id, position),
                    f"promissory_notes:{NANOLINK}")


# ================================================================= Data Skimmer (breakthrough)


@register(POINT_ACTION_CARDS_SKIMMED, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH),
          HookKind.PERMIT, covers=f"breakthroughs:{BREAKTHROUGH}")
def data_skimmer(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Data Skimmer: During the action phase, if you have not passed, when other players would
    discard action cards, they are placed on this card instead (``card_draw._to_discard``)."""
    return (
        state.phase is Phase.ACTION
        and not state.players[player_id].passed
        and ctx.get("discarder") != player_id
    )


def _skim_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(state.players[player_id].skimmed_action_cards)


def skim_inputs(
    state: GameState, registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    from src.core.hooks.factions.yssaril import card_name

    cards = [
        oi.option(card, card_name(registry, card), ref=("actionCard", card))
        for card in dict.fromkeys(state.players[decider].skimmed_action_cards)
    ]
    return [oi.choice("card", "Action card to take from Data Skimmer (the rest is discarded)",
                      cards, always=True)]


@on_event(
    GameEvent.PLAYER_PASSED, Moment.AFTER, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH),
    decide=True, condition=_skim_ready, inputs=skim_inputs,
    covers=f"breakthroughs:{BREAKTHROUGH}", label="Data Skimmer: take 1 action card",
)
def skimmer_pass(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Data Skimmer: When you pass, take 1 action card from this card and discard the rest."""
    card = str(_params(ctx).get("card") or "")
    if card not in state.players[player_id].skimmed_action_cards:
        raise ValueError("Choose an action card on Data Skimmer.")
    rest = card_draw.take_skimmed(state, player_id, card)
    ability_notes.note(state, player_id, f"breakthroughs:{BREAKTHROUGH}",
                       f"takes 1 action card and discards {len(rest)}")
