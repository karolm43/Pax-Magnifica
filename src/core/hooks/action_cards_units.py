"""Efekty kart akcji z oknem ACTION: jednostki na planszy (RULES.md 53).

Postawienie / zniszczenie / zdjęcie jednostek idzie wyłącznie przez ``unit_ops`` (RULES.md 43.1a),
a losowanie przez seedowalny RNG silnika (``dice.next_rng``). Teksty kart w docstringach to cytaty
z ``assets/data/action_cards``. Karty o liczbie celów „1 lub 2” wymagają co najmniej jednego.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from src.core import (
    board_graph,
    board_reinforcements,
    destruction,
    economy,
    ship_roles,
    unit_immunity,
    unit_ops,
    variants,
)
from src.core.combat import resolve_unit_variant
from src.core.dice import DIE_SIDES, next_rng, record_table_roll
from src.core.fleet_pool import unit_cost
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, SystemState
from src.core.hex_grid import HexGrid
from src.core.hooks.card_helpers import (
    other_player_param,
    place_from_reinforcements,
    place_one_or_from_board,
    system_of_planet,
    system_param,
)
from src.core.production import reinforcements_left
from src.core.reaction_cards import SELF, WINDOW_KEY, OpenWindow, declare_reaction
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import register_effect
from src.core.unit_catalog import is_space_unit, is_structure
from src.core.unit_ops import UnitCause

_PLAGUE_HITS_ON = 6  # „each result of 6 or greater” (karta Plague)
_PLAGUE_SUMMARY = "plague_summary"  # continuation tag: rewrite the roll summary after X-89
_CRIPPLE_EFFECT = "action_card:cripple"  # one Cripple Defenses effect (a second Hel-Titan queues)
_SHOOTABLE = ("dreadnought", "cruiser", "destroyer")  # cele Lucky Shot


def _has_ships(state: GameState, player_id: str, position: str) -> bool:
    system = state.systems.get(position)
    ships = system.space_units.get(player_id, {}) if system is not None else {}
    return any(count > 0 for count in ships.values())


@register_effect("action_cards:war_effort")
def war_effort(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """War Effort: Place 1 cruiser from your reinforcements in a system that contains 1 or more of
    your ships.

    C_action_cards war-effort/1: with no cruiser left, one is taken from the board (``source``).
    """
    system = system_param(state, params)
    if not _has_ships(state, player_id, system.position):
        raise ValueError("Choose a system that contains 1 or more of your ships ('position').")
    place_one_or_from_board(state, system, "space", player_id, "cruiser", params.get("source"))


@register_effect("action_cards:lucky")
def lucky_shot(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Lucky Shot: Destroy 1 dreadnought, cruiser, or destroyer in a system that contains a planet
    you control.
    """
    system = system_param(state, params)
    if player_id not in system.planet_owners.values():
        raise ValueError("Choose a system that contains a planet you control ('position').")
    owner = other_player_param(state, player_id, params, "owner")
    base_type = params.get("base_type")
    if base_type not in _SHOOTABLE:
        raise ValueError("Choose a dreadnought, cruiser or destroyer ('base_type').")
    if unit_ops.count_in_zone(system, "space", owner, str(base_type)) < 1:
        raise ValueError(f"{owner} has no {base_type} in that system.")
    if unit_immunity.immune_to_action_card(state, owner, str(base_type), player_id):
        raise ValueError(f"{base_type} cannot be affected by this action card.")
    # The one destruction point (T-0242): Metali Void Shielding may keep that ship.
    destruction.destroy(
        state, system.position, "space", owner, {str(base_type): 1}, ships=True,
    )


# ---------------------------------------------------------------------------------------------
# PAX Lucky Shot (T-0652, R67 §67.8 point 7, C_action_cards#Lucky Shot)
# ---------------------------------------------------------------------------------------------
_PAX = variants.BLACK_SPECTRUM
_PAX_LUCKY_KEY = "action_cards:lucky"
# Card id of the component key: the SCD roll marker/log entry and the reaction registration
# use the card id, while the catalog/effects are keyed by the full component key.
PAX_LUCKY_CARD = _PAX_LUCKY_KEY.partition(":")[2]
_LUCKY_CLAIM_KEY = "lucky_shot"  # marks the defense roll as claimed by the card
_LUCKY_EFFECT = "action_cards:lucky:scd"  # one destruction point for this card play
_LUCKY_SEP = "|"


def _pax_lucky_cost(
    state: GameState, registry: StaticDataRegistry, owner: str, base_type: str
) -> float | None:
    """Printed cost of ``owner``'s unit variant; ``None`` for structures (no cost, U6)."""
    if is_structure(base_type, registry):
        return None
    player = state.players.get(owner)
    unit = resolve_unit_variant(
        registry,
        player.faction if player is not None else None,
        list(player.technologies) if player is not None else [],
        base_type,
    )
    if unit is None or unit.cost is None:
        return None
    return float(unit.cost)


def _pax_lucky_areas(
    state: GameState, registry: StaticDataRegistry, active: str
) -> list[str]:
    """The active system and its adjacent systems."""
    near = board_graph.adjacent_positions(active)
    if not near:
        from src.core.state_grid import grid_from_state

        near = grid_from_state(state, registry).neighbors(active)
    return sorted({active, *near})


def _pax_lucky_target(
    position: str, zone: str, owner: str, base_type: str, cost: float, count: int
) -> dict[str, Any]:
    return {
        "key": _LUCKY_SEP.join((position, zone, owner, base_type)),
        "position": position,
        "zone": zone,
        "owner": owner,
        "base_type": base_type,
        "cost": cost,
        "count": count,
    }


def pax_lucky_targets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Legal targets for PAX Lucky Shot (all other players' non-structure units in/next to
    the active system), with printed cost and available count."""
    active = state.active_system
    if active is None and state.invasion is not None:
        active = state.invasion.position
    if active is None:
        return []
    targets: list[dict[str, Any]] = []
    for position in _pax_lucky_areas(state, registry, active):
        system = state.systems.get(position)
        if system is None:
            continue
        for owner in sorted(system.space_units):
            if owner == player_id or owner not in state.players:
                continue  # own and neutral units are never targets (C_action_cards lucky/5)
            for base_type, count in sorted(system.space_units[owner].items()):
                if count <= 0:
                    continue
                cost = _pax_lucky_cost(state, registry, owner, base_type)
                if cost is None or unit_immunity.immune_to_action_card(
                    state, owner, base_type, player_id
                ):
                    continue
                targets.append(
                    _pax_lucky_target(position, "space", owner, base_type, cost, count)
                )
        for planet in sorted(system.planet_units):
            for owner in sorted(system.planet_units[planet]):
                if owner == player_id or owner not in state.players:
                    continue
                for base_type, count in sorted(system.planet_units[planet][owner].items()):
                    if count <= 0:
                        continue
                    cost = _pax_lucky_cost(state, registry, owner, base_type)
                    if cost is None or unit_immunity.immune_to_action_card(
                        state, owner, base_type, player_id
                    ):
                        continue
                    targets.append(
                        _pax_lucky_target(position, planet, owner, base_type, cost, count)
                    )
    return targets


def pax_lucky_entry(
    state: GameState, planet: str, player_id: str | None = None
) -> dict[str, Any] | None:
    """The Space Cannon Defense roll record on ``planet`` (from the invasion log), if any."""
    inv = state.invasion
    if inv is None or not planet:
        return None
    for entry in reversed(inv.log):
        if entry.get("phase") != "DEFENSE" or entry.get("planet") != planet:
            continue
        if entry.get("passed") or not entry.get("defender"):
            return None
        if player_id is not None and str(entry.get("defender")) != player_id:
            return None
        return cast("dict[str, Any]", entry)
    return None


def pax_lucky_rolls(entry: Mapping[str, Any], player_id: str) -> list[int]:
    """Final results (after modifiers) of the dice ``player_id`` rolled in that record."""
    results: list[int] = []
    for roll in entry.get("rolls") or []:
        owner = roll.get("owner")
        if owner is not None and str(owner) != player_id:
            continue
        modifier = int(roll.get("modifier") or 0)
        for die in roll.get("dice") or []:
            results.append(int(die) + modifier)
    return results


def _pax_lucky_ready(
    state: GameState,
    _registry: StaticDataRegistry,
    player_id: str,
    window: OpenWindow,
) -> bool:
    """The player rolled Space Cannon Defense on that planet (and this roll is unclaimed)."""
    if window.subject != player_id:
        return False
    if window.ctx.get("ability") != "space_cannon" or window.ctx.get("kind") != "defense":
        return False
    entry = pax_lucky_entry(state, str(window.ctx.get("planet") or ""), player_id)
    if entry is None or entry.get(_LUCKY_CLAIM_KEY):
        return False
    return bool(pax_lucky_rolls(entry, player_id))


declare_reaction(
    PAX_LUCKY_CARD,
    points=((GameEvent.UNIT_ABILITY_USED, Moment.AFTER),),
    subject=SELF,
    condition=_pax_lucky_ready,
    variant=_PAX,
)


@register_effect("action_cards:lucky", variant=_PAX)
def lucky_shot_pax(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    params: Mapping[str, Any],
) -> None:
    """PAX Lucky Shot: for each die of your Space Cannon Defense roll, destroy 1 other
    player's unit in or adjacent to the active system whose cost is lower than that die's
    final result (after modifiers). Structures have no cost and are never targets; this is
    a direct destruction, so SUSTAIN DAMAGE cannot prevent it (C_action_cards#Lucky Shot).
    """
    raw = params.get(WINDOW_KEY)
    ctx = raw.get("ctx") if isinstance(raw, Mapping) else None
    if (
        not isinstance(ctx, Mapping)
        or ctx.get("ability") != "space_cannon"
        or ctx.get("kind") != "defense"
    ):
        raise ValueError("Play Lucky Shot after your Space Cannon Defense roll.")
    planet = str(ctx.get("planet") or "")
    entry = pax_lucky_entry(state, planet, player_id)
    if entry is None:
        raise ValueError("There is no Space Cannon Defense roll of yours on that planet.")
    if entry.get(_LUCKY_CLAIM_KEY):
        raise ValueError("Lucky Shot was already played for this Space Cannon Defense roll.")
    dice = pax_lucky_rolls(entry, player_id)
    if not dice:
        raise ValueError("That Space Cannon Defense roll has no dice.")
    targets = {target["key"]: target for target in pax_lucky_targets(state, registry, player_id)}
    counts: dict[str, int] = {}
    for index, result in enumerate(dice):
        value = params.get(f"target_{index}")
        if value in (None, ""):
            continue
        if not isinstance(value, str) or value not in targets:
            raise ValueError(
                "Choose another player's unit in or adjacent to the active system."
            )
        target = targets[value]
        if float(target["cost"]) >= result:
            raise ValueError(
                "That unit's cost is not lower than this die's result "
                f"(cost {target['cost']:g}, die {result})."
            )
        counts[value] = counts.get(value, 0) + 1
        if counts[value] > int(target["count"]):
            raise ValueError("That unit was chosen more times than it exists in its area.")
    if not counts:
        raise ValueError("Choose at least one unit to destroy.")
    entry[_LUCKY_CLAIM_KEY] = True
    for key, count in counts.items():
        target = targets[key]
        zone = str(target["zone"])
        base_type = str(target["base_type"])
        ships = zone == "space" and base_type != "fighter" and is_space_unit(base_type)
        destruction.destroy(
            state,
            str(target["position"]),
            zone,
            str(target["owner"]),
            {base_type: count},
            queue=True,
            effect=_LUCKY_EFFECT,
            ships=ships,
            destroyed_by=player_id,
        )


@register_effect("action_cards:cripple")
def cripple_defenses(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Cripple Defenses: Choose 1 planet. Destroy each PDS on that planet.

    A PDS that is also a ground force (PAX Hel-Titan II, tirules C_agendas.md 75) asks the one
    destruction point first, so its owner's X-89 may keep half (T-0240); every other PDS goes
    directly. Nothing follows the loop, so the pause is a pure deferral (``queue`` for a second
    Hel-Titan owner).
    """
    planet = params.get("planet")
    if not isinstance(planet, str):
        raise ValueError("Choose 1 planet ('planet').")
    system = system_of_planet(state, planet)
    for owner in list(system.planet_units.get(planet, {})):
        if unit_immunity.immune_to_action_card(state, owner, "pds", player_id):
            continue
        count = unit_ops.count_in_zone(system, planet, owner, "pds")
        if not count:
            continue
        if "pds" in ship_roles.ground_types(state, owner):
            destruction.destroy(state, system.position, planet, owner, {"pds": count},
                                queue=True, effect=_CRIPPLE_EFFECT)
        else:
            unit_ops.remove_units(state, system, planet, owner, "pds", count, UnitCause.DESTROYED)


@register_effect("action_cards:plague")
def plague(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Plague: Choose 1 planet controlled by another player. Roll 1 die for each infantry on that
    planet. For each result of 6 or greater, destroy 1 of those units.
    """
    planet = params.get("planet")
    if not isinstance(planet, str):
        raise ValueError("Choose 1 planet controlled by another player ('planet').")
    system = system_of_planet(state, planet)
    owner = system.planet_owners.get(planet)
    if owner is None or owner == player_id:
        raise ValueError("Choose 1 planet controlled by another player ('planet').")
    infantry = unit_ops.count_in_zone(system, planet, owner, "infantry")
    blocked = unit_immunity.immune_to_action_card(state, owner, "infantry", player_id)
    rng = next_rng(state)
    results = [rng.randint(1, DIE_SIDES) for _ in range(infantry)]
    hits = sum(1 for value in results if value >= _PLAGUE_HITS_ON)
    destroyed = 0 if blocked else hits
    if results:
        record_table_roll(
            state,
            player_id,
            "plague",
            "Plague",
            results,
            hits_on=_PLAGUE_HITS_ON,
            summary=f"{destroyed} of {infantry} infantry destroyed.",
        )
    if destroyed:
        # One planned removal for the whole roll ("1 or more of your ground forces would be
        # destroyed"): a PAX X-89 owner may keep half of them (T-0238). The roll's summary is
        # rewritten after the answer - the real destroyed count depends on it.
        destruction.destroy(
            state, system.position, planet, owner, {"infantry": destroyed},
            resume={
                "tag": _PLAGUE_SUMMARY,
                "infantry": infantry,
                "position": system.position,
                "planet": planet,
                "player": owner,
            },
        )


@destruction.register_continuation(_PLAGUE_SUMMARY)
def _plague_summary(
    state: GameState,
    _grid: HexGrid,
    _registry: StaticDataRegistry,
    resume: Mapping[str, Any],
) -> GameState:
    """Rewrites Plague's table-roll summary after the X-89 answer (T-0238).

    The roll is recorded before the offer (the UI must animate it), but "X of N destroyed" is
    only known after the owner picks the survivors: the removals run before this continuation,
    so the remaining infantry gives the real count (declined = every hit).
    """
    infantry = int(resume.get("infantry") or 0)
    position = str(resume.get("position") or "")
    planet = str(resume.get("planet") or "")
    owner = str(resume.get("player") or "")
    system = state.systems.get(position)
    remaining = (
        system.planet_units.get(planet, {}).get(owner, {}).get("infantry", 0)
        if system is not None
        else 0
    )
    summary = f"{max(0, infantry - remaining)} of {infantry} infantry destroyed."
    for roll in (state.table_roll, state.table_rolls[-1] if state.table_rolls else None):
        if (
            isinstance(roll, dict)
            and roll.get("kind") == "plague"
            and roll.get("seq") == state.table_roll_seq
        ):
            roll["summary"] = summary
    return state


def refit_shortfall(state: GameState, player_id: str, count: int) -> int:
    """Ilu mechów z ``count`` brakuje w rezerwie (trzeba je zdjąć z planszy)."""
    left = reinforcements_left(state, player_id, "mech")
    return 0 if left is None else max(0, count - max(0, left))


REFIT_SPACE_PREFIX = "space:"  # Refit Troops entry for infantry in a space area: "space:<position>"


def _refit_zone(state: GameState, entry: object) -> tuple[SystemState, str]:
    """``(system, zone)`` of one Refit Troops entry: a planet id or ``"space:<position>"``.

    User decision 2026-11-28 (RULES.md 53): "your infantry on the game board" includes infantry
    in a space area (cargo), not only on planets.
    """
    if not isinstance(entry, str):
        raise ValueError("'planets' must contain planet ids or 'space:<position>' entries.")
    if entry.startswith(REFIT_SPACE_PREFIX):
        position = entry.removeprefix(REFIT_SPACE_PREFIX)
        system = state.systems.get(position)
        if system is None:
            raise ValueError(f"Unknown system {position}.")
        return system, "space"
    return system_of_planet(state, entry), entry


@register_effect("action_cards:refit")
def refit_troops(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Refit Troops: Choose 1 or 2 of your infantry on the game board. Replace each of those
    infantry with mechs.
    """
    planets = params.get("planets")
    if not isinstance(planets, list) or not 1 <= len(planets) <= 2:
        raise ValueError(
            "Choose 1 or 2 of your infantry ('planets': a planet id or 'space:<position>' per "
            "infantry)."
        )
    for entry in set(planets):
        system, zone = _refit_zone(state, entry)
        have = unit_ops.count_in_zone(system, zone, player_id, "infantry")
        if have < planets.count(entry):
            raise ValueError(f"You do not have that many infantry in {entry}.")
    # C_action_cards: with no mech left in the reinforcements, one is removed from a system
    # without your command token and placed (undamaged). User decision 2026-11-30: EVERY chosen
    # infantry gets a mech - one board source per mech missing, never "Do not place".
    short = refit_shortfall(state, player_id, len(planets))
    sources = params.get("sources") or []
    if not isinstance(sources, list) or len(sources) != short:
        raise ValueError(
            f"Choose exactly {short} of your mechs on the board ('sources'): every chosen "
            "infantry must be replaced with a mech."
        )
    for source in sources:
        board_reinforcements.take_from_board(state, player_id, "mech", str(source))
    for entry in planets:
        system, zone = _refit_zone(state, entry)
        unit_ops.take_units(state, system, zone, player_id, "infantry", 1, UnitCause.REMOVED)
        place_from_reinforcements(state, system, zone, player_id, "mech", 1)


@register_effect("action_cards:scuttle")
def scuttle(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Scuttle: Choose 1 or 2 of your non-fighter ships on the game board and return them to your
    reinforcements. Gain trade goods equal to the combined cost of those ships.
    """
    ships = params.get("ships")
    if not isinstance(ships, list) or not 1 <= len(ships) <= 2:
        raise ValueError("Choose 1 or 2 of your non-fighter ships ('ships').")
    chosen: list[tuple[str, str]] = []
    for item in ships:
        position = item.get("position") if isinstance(item, dict) else None
        base_type = item.get("base_type") if isinstance(item, dict) else None
        if not isinstance(position, str) or not isinstance(base_type, str):
            raise ValueError("Each ship needs 'position' and 'base_type'.")
        chosen.append((position, base_type))
    for position, base_type in set(chosen):
        system = state.systems.get(position)
        have = unit_ops.count_in_zone(system, "space", player_id, base_type)
        if (
            base_type == "fighter"
            or have < chosen.count((position, base_type))
            or unit_immunity.immune_to_action_card(state, player_id, base_type, player_id)
        ):
            raise ValueError(f"You do not have that non-fighter ship ({base_type}) in {position}.")
    gained = 0.0
    for position, base_type in chosen:
        gained += unit_cost(state, registry, player_id, base_type)
        unit_ops.remove_units(
            state, state.systems[position], "space", player_id, base_type, 1, UnitCause.REMOVED
        )
    economy.gain_trade_goods(state, player_id, int(gained))
