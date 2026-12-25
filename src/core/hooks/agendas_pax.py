"""PAX (Absol) agenda outcomes - the first ten cards (R67 §67.8, T-0122).

A PAX game replaces an Absol namesake in place, so the official hook of the card is off and this
module registers the Absol text under ``variant=PAX`` (R67 §67.8 point 7). The official cards
stay untouched: every name here is a registration for the fan source only.

Cards: Archived Secret, Armed Forces Standardization, Compensated Disarmament, Swords to
Plowshares, Economic Equality, Colonial Redistribution, Research Grant Allocation, Seed of an
Empire, Public Execution, Incentive Program.

Mechanics used (``core.agenda_tally``): "the player who cast the most votes" (M1), notes in vote
order (M5) and the speaker's tie decision (R67 67.7). Card texts:
``assets/data/agendas/absol.json``; sources: ``docs/rules/R67.md`` §67.8 and the card entries in
``docs/rules/R51.md``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    agenda_phase,
    agenda_tally,
    card_draw,
    command_tokens,
    control,
    destruction,
    economy,
    exhaust,
    exploration,
    fleet_pool,
    objectives,
    payment,
    planet_stats,
    research_offer,
    rules_hooks,
    state_grid,
    strategy_phase,
    technology,
    unit_ops,
    variants,
)
from src.core.agenda_tally import ELECTED, TopVoterQuery
from src.core.components import ComponentCategory
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.hooks import agendas_directives as official
from src.core.hooks.action_card_inputs import (
    Input,
    _choice,
    _option,
    _planet_label,
    _player_label,
)
from src.core.hooks.agendas_common import (
    add_counts,
    agenda_source,
    bound_registry,
    controller_last,
    covers,
    destroy_ground,
    effect_key,
    effect_source,
    elected,
    ground_counts,
    int_map,
    is_elected,
    most_and_fewest,
    on_outcome,
    paused_group,
)
from src.core.hooks.card_helpers import (
    controlled,
    place_from_reinforcements,
    system_of_planet,
    system_of_planet_or_none,
)
from src.core.production import reinforcements_left
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, on_event, register
from src.core.ship_roles import ground_types
from src.core.unit_ops import UnitCause

PAX = variants.ABSOL
_SECRET = "secret"

# One rule source for the internal follow-up decisions (owned by every player; the condition on
# each hook names the one who answers). The events are never fired by an official card.
_PAX_RULE = rules_hooks.declare_rule_source("agendas:pax")
SEED_CHOOSE = "agendas:seed_empire:choose"
GRANT_OTHER = "agendas:grant_reallocation:other"
REDIST_CONTROLLER = "agendas:redistribution:pax:controller"
REDIST_PLACE = "agendas:redistribution:pax:place"
# Public Execution asks the takers one at a time; the next step comes from the OTHER ability so
# the engine does not skip the same still-resolving hook (R_abilities notes/7).
EXEC_TAKE_A = "agendas:execution:take1"
EXEC_TAKE_B = "agendas:execution:take2"

# Effect keys (deferred state of a multi-step card).
REDIST_EFFECT = effect_key("redistribution", "pax")
EXEC_EFFECT = effect_key("execution", "pax")

# Card numbers (texts: assets/data/agendas/absol.json).
_EQUALITY_COMMODITY = 3  # "All players have a commodity value of 3"
_SEED_CARDS = 3  # Against: "draws 3 action cards"
_REDIST_INFANTRY = 3  # "may place 3 infantry"


def _registry() -> StaticDataRegistry:
    return bound_registry()


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _effect(state: GameState, key: str, owner: str | None = None) -> Any:
    found = [
        e for e in state.active_effects if e.key == key and (owner is None or e.owner == owner)
    ]
    return found[0] if found else None


def _home_planets(state: GameState, registry: StaticDataRegistry, pid: str) -> list[str]:
    return official._home_planets(state, registry, pid)  # noqa: SLF001 (shared agenda helper)


# The "most votes" reads of the ten cards (R67 67.7, M1). Only these cards ask the speaker to
# break a tie; an official game and every other card stay silent.
def _only_for(_state: GameState, outcome: str) -> bool:
    return outcome == "for"


def _only_against(_state: GameState, outcome: str) -> bool:
    return outcome == "against"


def _elected_is_speaker(state: GameState, outcome: str) -> bool:
    return state.speaker_id == outcome


agenda_tally.declare_top_voter(
    _SECRET, [TopVoterQuery(ELECTED, exclude_elected=True)], variant=PAX
)
agenda_tally.declare_top_voter(
    "standardization", [TopVoterQuery(ELECTED, exclude_elected=True)], variant=PAX
)
agenda_tally.declare_top_voter(
    "disarmament", [TopVoterQuery(ELECTED, exclude_elected=True)], variant=PAX
)
agenda_tally.declare_top_voter(
    "plowshares",
    [
        TopVoterQuery("for", applies=_only_for),
        TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "economic_equality",
    [
        TopVoterQuery("for", applies=_only_for),
        TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "grant_reallocation", [TopVoterQuery(ELECTED, exclude_elected=True)], variant=PAX
)
agenda_tally.declare_top_voter(
    "execution", [TopVoterQuery(ELECTED, exclude_elected=True, applies=_elected_is_speaker)],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "incentive",
    [
        TopVoterQuery("for", applies=_only_for),
        TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
# =========================================================================================
# Archived Secret - the elected player draws 2 secret objectives, then gives 1 note
# =========================================================================================


@on_outcome("secret", condition=is_elected, variant=PAX, label="Archived Secret")
def archived_secret(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """The elected player draws 2 secret objectives, then gives 1 note to the other top voter."""
    official._draw_revealed(state, "secret", pid, 2)  # noqa: SLF001 (shared card helper)
    other = agenda_tally.other_top_voter_for(state, pid)
    if other is not None:
        agenda_tally.queue_notes(state, "secret", pid, [other])


# The revealed-secret draw schedules its "return the excess" step; the official hook is off in
# PAX (the card is replaced), so the same official step is re-registered for the Absol version
# (mirrors the Search Warrant registration in agendas_pax_3).
on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.AFTER,
    effect_source(_SECRET, "return"),
    where={"agenda": _SECRET},
    covers=covers(_SECRET),
    decide=True,
    inputs=official._return_inputs,  # noqa: SLF001 (shared over-the-limit form)
    variant=PAX,
    label="Archived Secret: return secret objectives over the limit",
)(official._return_excess(_SECRET))  # noqa: SLF001 (shared over-the-limit step)


# =========================================================================================
# Armed Forces Standardization - 3/3/2 tokens, then the other top voter gives a note
# =========================================================================================


@on_outcome(
    "standardization", condition=is_elected, variant=PAX, label="Armed Forces Standardization"
)
def standardization(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The elected player sets 3/3/2 tokens; the other top voter gives them a note."""
    official._standardization(state, pid, ctx)  # noqa: SLF001 (same token setting as official)
    other = agenda_tally.other_top_voter_for(state, pid)
    if other is not None:
        agenda_tally.queue_notes(state, "standardization", other, [pid])


# =========================================================================================
# Compensated Disarmament - ground forces removed, 1 TG per infantry and 2 per mech
# =========================================================================================


@on_outcome("disarmament", once=True, variant=PAX, label="Compensated Disarmament")
def disarmament(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """Remove each ground force; the controller gains 1 TG per infantry, 2 per mech."""
    _pax_disarmament_run(state, {"planet": elected(ctx)})


_PAX_DISARMAMENT_TAG = "agenda_pax_disarmament"


def _pax_disarmament_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Each owner's ground forces ask X-89; the trade goods count the real infantry and mechs."""
    planet = str(resume.get("planet") or "")
    system = system_of_planet_or_none(state, planet)
    if system is None:
        return False  # Custodia Vigilia: electable, but in no system (F_keleres custodia-vigilia)
    plan = dict(resume)
    owner = str(plan.get("owner") or system.planet_owners.get(planet) or "")
    plan["owner"] = owner
    # The "other top voter" is read before the units leave: control may settle away from the
    # owner afterwards, while the card measures the voters of the planet as it was elected.
    if "giver" not in plan:
        plan["giver"] = agenda_tally.other_top_voter_for(state, planet) or ""
    giver = str(plan.get("giver") or "")
    destroyed = int_map(plan.get("destroyed"))
    done = [str(pid) for pid in plan.get("done") or []]
    paused = str(plan.get("paused") or "")
    if paused:
        add_counts(destroyed, paused_group(state, plan) or {})
        done.append(paused)
    for player in controller_last(system, planet, owner):
        if player in done:
            continue
        ground = ground_counts(state, system, planet, player)
        if not ground:
            done.append(player)
            continue
        step = {
            "tag": _PAX_DISARMAMENT_TAG,
            "planet": planet,
            "owner": owner,
            "giver": giver,
            "position": system.position,
            "zone": planet,
            "destroyed": destroyed,
            "done": done,
            "paused": player,
            "before": ground,
        }
        if destroy_ground(state, system.position, planet, player, ground, resume=step,
                          settle=False):
            return True
        add_counts(destroyed, ground)
        done.append(player)
    # One atomic effect: settle control once, after EVERY ground force is gone.
    control.settle_planet(state, system.position, planet)
    if owner not in state.players:
        return False
    tgs = destroyed.get("infantry", 0) + 2 * destroyed.get("mech", 0)
    if tgs:
        economy.gain_trade_goods(state, owner, tgs, cause="agenda")
    if giver:
        agenda_tally.queue_notes(state, "disarmament", giver, [owner])
    return False


@destruction.register_continuation(_PAX_DISARMAMENT_TAG)
def _continue_pax_disarmament(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes the Absol Compensated Disarmament after an X-89 owner's answer (T-0239)."""
    _pax_disarmament_run(state, resume)
    return state


# =========================================================================================
# Swords to Plowshares - For: half infantry down, TG each, top "For" explores
# =========================================================================================


@on_outcome("plowshares", outcome="for", once=True, variant=PAX, label="Swords to Plowshares")
def plowshares_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Each player removes half of their infantry per planet (rounding DOWN) and gains 1 TG each."""
    _pax_plowshares_run(state, _registry(), {"queue": None})


_PAX_PLOWSHARES_TAG = "agenda_pax_plowshares"


def _pax_plowshares_run(
    state: GameState,
    registry: StaticDataRegistry,
    resume: Mapping[str, Any],
) -> bool:
    """The killed infantry ask X-89; trade goods and the exploration follow the real losses.

    Each player's planet list is read when that player is reached (a control change from an
    earlier removal is seen, as the card resolves on the live board).
    """
    plan = dict(resume)
    players = [str(pid) for pid in plan.get("players") or ()]
    if not players:
        players = [str(pid) for pid in state.players]
    gained = int_map(plan.get("gained"))
    removed: dict[str, list[str]] = {}
    for player, planets in (plan.get("removed") or {}).items():
        removed[str(player)] = [str(planet) for planet in planets]
    index = int(plan.get("player_index") or 0)
    todo = [[str(pid), str(planet)] for pid, planet in plan.get("todo") or []]
    if plan.get("paused"):
        player = str(plan.get("paused") or "")
        paused_planet = str(plan.get("zone") or "")
        lost = paused_group(state, plan) or {}
        gained[player] = gained.get(player, 0) + sum(lost.values())
        if lost:
            removed.setdefault(player, []).append(paused_planet)
        todo = todo[1:]  # the paused planet's removal was applied before this continuation
    while True:
        if not todo:
            while index < len(players):
                player = players[index]
                index += 1
                todo = [[player, planet] for planet in controlled(state, player)]
                if todo:
                    break
            if not todo:
                break
        player, planet = todo[0]
        system = system_of_planet_or_none(state, planet)
        if system is None:
            todo.pop(0)
            continue
        count = unit_ops.count_in_zone(system, planet, player, "infantry")
        kill = count // 2  # Absol: rounding down (official rounds up)
        if not kill:
            todo.pop(0)
            continue
        step = {
            "tag": _PAX_PLOWSHARES_TAG,
            "players": players,
            "player_index": index,
            "todo": [list(item) for item in todo],
            "position": system.position,
            "zone": planet,
            "before": {"infantry": count},
            "gained": gained,
            "removed": removed,
            "paused": player,
        }
        if destroy_ground(state, system.position, planet, player, {"infantry": kill},
                          resume=step):
            return True
        gained[player] = gained.get(player, 0) + kill
        removed.setdefault(player, []).append(planet)
        todo.pop(0)
    for player in players:
        count = gained.get(player, 0)
        if count:
            economy.gain_trade_goods(state, player, count, cause="agenda")
    top = agenda_tally.top_voter(state, "for")
    if top is None:
        return False
    planets = [p for p in removed.get(top, []) if exploration.explorable(registry, p, state)]
    if not planets:
        return False
    positions = {
        planet: system_of_planet(state, planet).position for planet in planets
    }
    exploration.start_exploration(
        state, registry, top, positions[planets[0]], planets, positions=positions
    )
    return False


@destruction.register_continuation(_PAX_PLOWSHARES_TAG)
def _continue_pax_plowshares(
    state: GameState, _grid: HexGrid, registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes the Absol Swords to Plowshares after an X-89 owner's answer (T-0239)."""
    _pax_plowshares_run(state, registry, resume)
    return state


@on_outcome("plowshares", outcome="against", once=True, variant=PAX, label="Swords to Plowshares")
def plowshares_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "Against" voter places 1 infantry on each planet they control."""
    top = agenda_tally.top_voter(state, "against")
    if top is None:
        return
    for planet in controlled(state, top):
        if planet_stats.is_demilitarized(state, planet):
            continue  # DMZ: no units may be placed there
        system = system_of_planet(state, planet)
        try:
            place_from_reinforcements(state, system, planet, top, "infantry", 1)
        except ValueError:
            return  # reinforcements empty


# =========================================================================================
# Economic Equality - For: return all TG, commodity value 3, top "For" replenishes
# =========================================================================================


@on_outcome("economic_equality", outcome="for", once=True, variant=PAX,
            label="Economic Equality")
def equality_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Each player returns all trade goods, keeps at most the pinned 3 commodities, top "For"
    voter replenishes (R_commodities/rules-reference/2: the commodity value is a maximum;
    C_relics/dynamis-core/1: a lowered value returns the excess, RULES.md 51.7)."""
    for pid in list(state.players):
        official._return_trade_goods(state, pid)  # noqa: SLF001 (same forced return as official)
        # The law is already recorded as "for", so ``commodity_value`` is the pinned 3 here.
        economy.cap_commodities(state, pid)
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        economy.replenish_commodities(state, top)


@on_outcome("economic_equality", outcome="against", once=True, variant=PAX,
            label="Economic Equality")
def equality_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "Against" voter doubles their TG; every other player loses 1 per 3 gained."""
    top = agenda_tally.top_voter(state, "against")
    if top is None:
        return
    gained = state.players[top].trade_goods
    if not gained:
        return
    economy.gain_trade_goods(state, top, gained, cause="agenda")
    lose = gained // 3
    if not lose:
        return
    for pid in list(state.players):
        if pid == top:
            continue
        lost = min(lose, state.players[pid].trade_goods)
        if lost:
            # A forced card loss, not the player's spend: a pending Pillage does not block it.
            economy.spend_trade_goods(state, pid, lost, taken=True)


@register(
    economy.COMMODITY_VALUE_SET,
    agenda_source("economic_equality"),
    HookKind.FORBID,
    covers=covers("economic_equality"),
    variant=PAX,
)
def equality_commodity(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> set[str]:
    """While the Absol law is in play "For": every player's commodity value is SET to 3."""
    if agenda_phase.law_outcome(state, "economic_equality") != "for":
        return set()
    return {str(_EQUALITY_COMMODITY)}


# =========================================================================================
# Colonial Redistribution - units move home, then 3 infantry for the fewest-VP player
# =========================================================================================


def _redist_units(system: Any, planet: str) -> list[list[Any]]:
    """The removed units of ``planet``: ``[[owner, base_type, count], ...]``."""
    units: list[list[Any]] = []
    for player, by_type in sorted(system.planet_units.get(planet, {}).items()):
        for base_type, count in sorted(by_type.items()):
            if count:
                units.append([player, base_type, int(count)])
    return units


def _redist_candidates(state: GameState, controller: str) -> list[str]:
    # "The other player with the fewest victory points": exclude the controller FIRST,
    # then take the fewest among the remaining players (speaker order, as in
    # ``most_and_fewest``) - the controller may alone hold the global fewest.
    others = [pid for pid in strategy_phase.speaker_order(state) if pid != controller]
    if not others:
        return []
    fewest = min(state.players[pid].victory_points for pid in others)
    return [pid for pid in others if state.players[pid].victory_points == fewest]


def _redist_groups(effect: Any) -> list[tuple[str, str, int]]:
    """The removed units of the effect: ``[(owner, base_type, count), ...]``."""
    return [
        (str(owner), str(base_type), int(count))
        for owner, base_type, count in effect.data.get("units") or []
    ]


def _redist_pieces(effect: Any) -> list[tuple[str, str]]:
    """The removed units one by one: ``[(owner, base_type), ...]`` (a stack may be split)."""
    return [
        (owner, base_type)
        for owner, base_type, count in _redist_groups(effect)
        for _ in range(count)
    ]


def _redist_controller_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    """One home-system planet per removed UNIT: the controller may split over 1+ planets.

    Every unit is its own pick, so a stack of one owner and type can be split too (2 infantry on
    two planets); picking the same planet for every unit places them all together (the card's
    "1 or more planets").
    """
    effect = _effect(state, REDIST_EFFECT, pid)
    if effect is None:
        return []
    inputs: list[Input] = []
    homes = _home_planets(state, registry, pid)
    pieces = _redist_pieces(effect)
    if homes and pieces:
        options = [_option(p, _planet_label(state, registry, p)) for p in homes]
        for index, (owner, base_type) in enumerate(pieces):
            unit = fleet_pool.unit_name(state, registry, owner, base_type)
            inputs.append(
                _choice(
                    f"unit{index + 1}",
                    f"Planet in your home system for 1 {unit} "
                    f"({_player_label(state, registry, owner)})",
                    options,
                )
            )
    others = _redist_candidates(state, pid)
    if others:
        inputs.append(
            _choice(
                "player",
                "Other player with the fewest victory points",
                [_option(p, _player_label(state, registry, p)) for p in others],
            )
        )
    return inputs


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _PAX_RULE,
    where={"ability": REDIST_CONTROLLER},
    condition=lambda _s, p, c: p == c.get("controller"),
    decide=True,
    inputs=_redist_controller_inputs,
    label="Colonial Redistribution: place the units and choose the player",
)
def _redist_controller(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Place every removed unit on the home-system planet picked for it."""
    effect = _effect(state, REDIST_EFFECT, pid)
    if effect is None:
        return
    params = _params(ctx)
    homes = set(_home_planets(state, _registry(), pid))
    placements: dict[str, dict[tuple[str, str], int]] = {}
    for index, (owner, base_type) in enumerate(_redist_pieces(effect)):
        planet = params.get(f"unit{index + 1}")
        if not isinstance(planet, str) or planet not in homes:
            continue  # no destination for this unit ("if able"): it stays removed
        counts = placements.setdefault(planet, {})
        counts[(owner, base_type)] = counts.get((owner, base_type), 0) + 1
    for planet, counts in sorted(placements.items()):
        system = system_of_planet(state, planet)
        for (owner, base_type), count in sorted(counts.items()):
            unit_ops.place_units(
                state, system, planet, owner, base_type, count, UnitCause.PLACED
            )
    chosen = params.get("player")
    if isinstance(chosen, str) and chosen in state.players:
        effect.data["units"] = []  # placed already; the follow-up only places infantry
        triggers_fire = _fire(
            state,
            REDIST_PLACE,
            chosen,
            {"player": chosen, "planet": effect.data.get("planet"), "effect": effect.id},
        )
        if triggers_fire:
            return
    active_effects.remove_effect(state, effect.id)


def _redist_can_place(state: GameState, pid: str, ctx: Mapping[str, Any]) -> bool:
    planet = str(ctx.get("planet") or "")
    left = reinforcements_left(state, pid, "infantry")  # ``None`` = replacement tokens
    return (left is None or left > 0) and not planet_stats.is_demilitarized(state, planet)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _PAX_RULE,
    where={"ability": REDIST_PLACE},
    condition=lambda _s, p, c: p == c.get("player") and _redist_can_place(_s, p, c),
    optional=True,
    label="Colonial Redistribution: place 3 infantry",
)
def _redist_place(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    planet = str(ctx.get("planet") or "")
    effect = _effect(state, REDIST_EFFECT)
    if effect is not None:
        active_effects.remove_effect(state, effect.id)
    system = system_of_planet_or_none(state, planet)
    if system is None:
        return
    left = reinforcements_left(state, pid, "infantry")
    count = _REDIST_INFANTRY if left is None else min(_REDIST_INFANTRY, left)
    for _ in range(count):
        try:
            place_from_reinforcements(state, system, planet, pid, "infantry", 1)
        except ValueError:
            break
    control.recompute_from_units(state, system.position, planet)


@on_outcome("redistribution", once=True, variant=PAX, label="Colonial Redistribution")
def redistribution(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """Remove every unit; the controller moves them home, then picks the fewest-VP player."""
    _pax_redistribution_run(state, _registry(), {"planet": elected(ctx)})


_PAX_REDISTRIBUTION_TAG = "agenda_pax_redistribution"


def _pax_redistribution_run(
    state: GameState, registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> bool:
    """Ground forces ask X-89; the controller moves only the units that were really removed."""
    planet = str(resume.get("planet") or "")
    system = system_of_planet_or_none(state, planet)
    if system is None:
        return False
    plan = dict(resume)
    controller = str(plan.get("controller") or system.planet_owners.get(planet) or "")
    plan["controller"] = controller
    planned = plan.get("planned")
    if planned is None:
        planned = [
            [str(owner), str(base_type), int(count)]
            for owner, base_type, count in _redist_units(system, planet)
        ]
    todo: list[list[Any]] = [
        [str(owner), str(base_type), int(count)] for owner, base_type, count in planned
    ]
    done = [str(pid) for pid in plan.get("done") or []]
    paused = str(plan.get("paused") or "")
    if paused:
        done.append(paused)
    for player in controller_last(system, planet, controller):
        if player in done:
            continue
        owned = {
            str(base_type): int(count)
            for base_type, count in (system.planet_units.get(planet, {}).get(player) or {}).items()
            if count > 0
        }
        if not owned:
            done.append(player)
            continue
        ground = {bt: n for bt, n in owned.items() if bt in ground_types(state, player)}
        for base_type, count in sorted(owned.items()):
            if base_type in ground:
                continue  # ground forces answer the X-89 point below
            unit_ops.remove_units(
                state, system, planet, player, base_type, count, UnitCause.DESTROYED,
                settle=False,
            )
        if ground:
            step = {
                "tag": _PAX_REDISTRIBUTION_TAG,
                "planet": planet,
                "controller": controller,
                "position": system.position,
                "zone": planet,
                "planned": todo,
                "done": done,
                "paused": player,
                "before": ground,
            }
            if destroy_ground(state, system.position, planet, player, ground, resume=step,
                              settle=False):
                return True
        done.append(player)
    control.settle_planet(state, system.position, planet)
    if controller not in state.players:
        return False
    units: list[list[Any]] = []
    for owner, base_type, count in todo:
        left = unit_ops.count_in_zone(system, planet, owner, base_type)
        gone = max(0, count - left)
        if gone:
            units.append([owner, base_type, gone])
    others = _redist_candidates(state, controller)
    homes = _home_planets(state, registry, controller)
    can_move = bool(units) and bool(homes)
    if not can_move and not others:
        return False  # neither clause can happen
    effect = active_effects.add_effect(
        state, REDIST_EFFECT, Duration.PHASE, owner=controller,
        data={"planet": planet, "units": units if can_move else []},
    )
    _fire(
        state,
        REDIST_CONTROLLER,
        controller,
        {"controller": controller, "planet": planet, "effect": effect.id},
    )
    return False


@destruction.register_continuation(_PAX_REDISTRIBUTION_TAG)
def _continue_pax_redistribution(
    state: GameState, _grid: HexGrid, registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes the Absol Colonial Redistribution after an X-89 owner's answer (T-0239)."""
    _pax_redistribution_run(state, registry, resume)
    return state


# =========================================================================================
# Research Grant Allocation - elected researches a non-faction tech; the other pays
# =========================================================================================


def _non_faction_tree(input_: Input) -> None:
    """Drops faction technologies from a research-window input (the card allows non-faction)."""
    view = input_.get("research")
    if isinstance(view, dict):
        view["tree"] = [row for row in view.get("tree", []) if not row.get("faction")]


@on_outcome("grant_reallocation", condition=is_elected, decide=True, variant=PAX,
            inputs=lambda state, registry, pid, _ctx: [
                _grant_tree(state, registry, pid)
            ],
            label="Research Grant Allocation")
def grant_reallocation(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The elected player researches 1 non-faction technology normally, at no resource cost.

    The ordinary research path runs (``research_offer.resolve`` → ``technology.plan_research`` /
    ``apply_research``): the printed prerequisites apply, a technology specialty planet or AI
    Development Algorithm may skip them, and no resources are paid for the research itself. A skip
    with its own price (Inheritance Systems) may be used: that price is paid separately, as the
    card says (``docs/rules_tirules/F_lizix.md``, user decision 2026-12-08).
    """
    registry = _registry()
    params = _params(ctx)
    if research_offer.declined(state, pid, params):
        # A research window always carries a "no technology" answer (the form's minimal answer
        # in ``engine.legal._minimal_params``): declining only forfeits this free research.
        return
    if not technology.research_replaced(state, pid):
        tech_id = research_offer.chosen_tech(params)
        if tech_id is None:
            return
        definition = technology.tech_pool(state, registry, pid).get(tech_id)
        if definition is None:
            raise ValueError(f"Unknown technology: {tech_id}")
        if definition.faction:
            raise ValueError("Only a non-faction technology can be researched.")
    researched = research_offer.resolve(state, registry, pid, {"params": params})
    other = agenda_tally.other_top_voter_for(state, pid)
    if other is not None and researched is not None:
        _fire(
            state,
            GRANT_OTHER,
            other,
            {"player": other, "elected": pid, "technology": researched},
        )


def _grant_tree(state: GameState, registry: StaticDataRegistry, pid: str) -> Input:
    """The research window: the card's research is free (cost 0) but keeps its prerequisites."""
    input_ = research_offer.research_input(
        state, registry, pid, 0, label="Research any 1 non-faction technology"
    )
    _non_faction_tree(input_)
    view = input_.get("research")
    if isinstance(view, dict):
        # The research itself costs nothing, but a skip with its own price (Inheritance Systems)
        # is the player's payment and stays available (user 2026-12-08). A technology that no
        # affordable skip reaches is locked, so the form offers no dead tile.
        paid = _affordable_paid_skips(state, registry, pid, view)
        for row in view.get("tree") or []:
            if row.get("status") != "skippable":
                continue
            if technology.plan_with_skips(
                state, registry, pid, str(row["id"]), _free_skip_values(view, row) + paid
            ) is None:
                row["status"] = "locked"
    return input_


def _affordable_paid_skips(
    state: GameState, registry: StaticDataRegistry, pid: str, view: Mapping[str, Any]
) -> list[str]:
    """One probe ``paid:`` skip per paid-ignore card, offering every ready planet and trade good.

    The probe only asks whether SOME payment reaches the card's price; ``plan_research`` then
    validates the exact composition the player sends (Inheritance Systems: exhaust + 2 resources).
    """
    cards = view.get("paid_skips") or []
    if not cards:
        return []
    planets = ",".join(payment.ready_planet_values(state, registry, pid, "resources"))
    trade_goods = economy.spendable_trade_goods(state, pid)
    return [
        f"{technology.PAID_SKIP_PREFIX}{skip['card']}|{planets}|{trade_goods}"
        for skip in cards
    ]


def _free_skip_values(view: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """Every FREE prerequisite skip the research window offers (no resources, no trade goods)."""
    found = [str(planet) for planet in view.get("specialty_options") or {}]
    if view.get("aida"):
        found.append(technology.AIDA_SKIP)
    found += [f"{technology.RELIC_SKIP_PREFIX}{relic}" for relic in view.get("relic_skips") or []]
    for field in ("infantry_skips", "grant_skips"):
        found += [str(skip["value"]) for skip in view.get(field) or [] if "value" in skip]
    found += [str(skip["value"]) for skip in row.get("capturedSkips") or [] if "value" in skip]
    return found


def _grant_cost(state: GameState, registry: StaticDataRegistry, pid: str, tech_id: str) -> int:
    definition = technology.tech_pool(state, registry, pid).get(tech_id)
    if definition is None:
        return 0
    return 2 * sum(technology.prerequisites(definition).values())


def _grant_other_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    tech_id = str(ctx.get("technology") or "")
    owned = tech_id in state.players[pid].technologies
    cost = _grant_cost(state, registry, pid, tech_id)
    if owned or cost > state.players[pid].trade_goods:
        return []
    return [
        _choice(
            "pay",
            f"Spend {cost} trade goods to gain that technology?",
            [_option("yes", f"Pay {cost} TG and gain it"), _option("no", "Do not")],
        )
    ]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _PAX_RULE,
    where={"ability": GRANT_OTHER},
    condition=lambda _s, p, c: p == c.get("player"),
    decide=True,
    inputs=_grant_other_inputs,
    label="Research Grant Allocation: gain that technology",
)
def grant_other(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    if _params(ctx).get("pay") != "yes":
        return
    tech_id = str(ctx.get("technology") or "")
    registry = _registry()
    definition = technology.tech_pool(state, registry, pid).get(tech_id)
    if definition is None or tech_id in state.players[pid].technologies:
        return
    cost = 2 * sum(technology.prerequisites(definition).values())
    if cost > state.players[pid].trade_goods:
        raise ValueError("You cannot afford that technology's prerequisites.")
    if cost:
        economy.spend_trade_goods(state, pid, cost)
    technology.grant_technology(state, pid, tech_id)


# =========================================================================================
# Seed of an Empire - most/least VP (speaker breaks ties), notes in vote order
# =========================================================================================


def _seed_inputs(
    state: GameState, registry: StaticDataRegistry, _pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    tied = [str(p) for p in ctx.get("tied") or [] if str(p) in state.players]
    options = [_option(p, _player_label(state, registry, p)) for p in tied]
    if not options:
        return []
    return [_choice("winner", str(ctx.get("label") or "Who wins?"), options)]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _PAX_RULE,
    where={"ability": SEED_CHOOSE},
    condition=lambda _s, p, c: p == c.get("speaker"),
    decide=True,
    decider=lambda _s, _o, c: str(c.get("speaker") or ""),
    inputs=_seed_inputs,
    label="Seed of an Empire: speaker breaks the victory-point tie",
)
def seed_choose(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    winner = _params(ctx).get("winner")
    if not isinstance(winner, str) or winner not in state.players:
        return
    _seed_apply(state, str(ctx.get("outcome") or ""), winner)


def _seed_apply(state: GameState, outcome: str, winner: str) -> None:
    if outcome == "for":
        strategy_phase.set_speaker(state, winner)
        objectives.award_points(state, winner, 1, source="agendas:seed_empire")
        receivers = [
            pid for pid in agenda_tally.voters_ranked(state, "for") if pid != winner
        ]
        if receivers:
            agenda_tally.queue_notes(state, "seed_empire", winner, receivers)
        return
    objectives.award_points(state, winner, 1, source="agendas:seed_empire")
    card_draw.draw_action_cards(state, winner, _SEED_CARDS)
    # One token from the reinforcements to each pool; a token that cannot be placed (Fleet
    # Regulations at its cap, empty reinforcements) is not gained and nothing is taken for it
    # (R_command_tokens 3.1, C_agendas Shared Research [A]). The pools are filled in card order.
    command_tokens.gain_from_reinforcements(
        state, winner, {"tactical": 1, "fleet": 1, "strategic": 1}
    )


@on_outcome("seed_empire", once=True, variant=PAX, label="Seed of an Empire")
def seed_empire(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """For: most VP (speaker breaks ties) gains the speaker token and 1 VP, then gives notes."""
    outcome = str(ctx.get("outcome") or "")
    most, fewest = most_and_fewest(state)
    tied = most if outcome == "for" else fewest
    if not tied:
        return
    if len(tied) == 1:
        _seed_apply(state, outcome, tied[0])
        return
    speaker = agenda_phase.agenda_speaker(state)
    if speaker is None:
        return
    _fire(
        state,
        SEED_CHOOSE,
        speaker,
        {
            "speaker": speaker,
            "tied": tied,
            "outcome": outcome,
            "label": "Speaker: who has the most victory points?"
            if outcome == "for"
            else "Speaker: who has the least victory points?",
        },
    )


# =========================================================================================
# Public Execution - planets exhausted, hand revealed, voters take cards in vote order
# =========================================================================================


def _exec_effect(state: GameState) -> Any:
    return _effect(state, EXEC_EFFECT)


def _exec_remaining(state: GameState) -> list[str]:
    effect = _exec_effect(state)
    return [str(c) for c in (effect.data.get("remaining") if effect else []) or []]


def _exec_inputs(
    state: GameState, registry: StaticDataRegistry, _pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    remaining = _exec_remaining(state)
    options = [
        _option(card, _card_name(registry, card)) for card in remaining
    ]
    options.append(_option("none", "Take no action card"))
    if not remaining:
        return []
    return [_choice("card", "Action card to take", options)]


def _card_name(registry: StaticDataRegistry, card_id: str) -> str:
    """Display name of an action card (registry data; ``card_id`` when unknown)."""
    card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
    name = getattr(card, "name", None) if card is not None else None
    return str(name) if name else card_id


def _exec_take(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    effect = _exec_effect(state)
    if effect is None:
        return
    elected_player = str(effect.data.get("elected") or "")
    remaining = _exec_remaining(state)
    queue = [str(p) for p in effect.data.get("queue") or []]
    if not queue or queue[0] != pid:
        return  # only the voter with the most votes is asked now
    card = _params(ctx).get("card")
    if isinstance(card, str) and card in remaining and card != "none":
        card_draw.give_action_card(state, elected_player, pid, card)
        remaining = [c for c in remaining if c != card]
    rest = queue[1:]
    if not remaining or not rest:
        _exec_discard(state, elected_player, remaining)
        active_effects.remove_effect(state, effect.id)
        return
    effect.data["remaining"] = remaining
    effect.data["queue"] = rest
    next_ability = EXEC_TAKE_B if ctx.get("ability") == EXEC_TAKE_A else EXEC_TAKE_A
    _fire(
        state,
        next_ability,
        rest[0],
        {"player": rest[0], "elected": elected_player, "effect": effect.id},
    )


def _register_exec_take(ability: str) -> None:
    on_event(
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        _PAX_RULE,
        where={"ability": ability},
        condition=lambda _s, p, c: p == c.get("player"),
        decide=True,
        inputs=_exec_inputs,
        label="Public Execution: take an action card",
    )(_exec_take)


_register_exec_take(EXEC_TAKE_A)
_register_exec_take(EXEC_TAKE_B)


def _exec_discard(state: GameState, elected_player: str, remaining: list[str]) -> None:
    hand = state.players[elected_player].private.action_cards
    discard = [card for card in remaining if card in hand]
    if discard:
        card_draw.discard_chosen_action_cards(state, elected_player, discard)


@on_outcome("execution", once=True, variant=PAX, label="Public Execution")
def public_execution(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """The elected player exhausts every planet and reveals their hand; voters take cards."""
    target = elected(ctx)
    if target not in state.players:
        return
    planets = [
        planet for planet, owner in objectives.planet_owners(state).items() if owner == target
    ]
    exhaust.exhaust_planets(state, target, planets)
    hand = list(state.players[target].private.action_cards)
    if hand:
        revealed = card_draw.reveal_action_cards(state, target, hand)
        state.action_card_reveal = revealed.action_card_reveal
    if state.speaker_id == target:
        other = agenda_tally.other_top_voter_for(state, target)
        if other is not None:
            strategy_phase.set_speaker(state, other)
    takers = [
        pid for pid in agenda_tally.voters_ranked(state, target) if pid != target
    ]
    if not hand:
        return
    if not takers:
        _exec_discard(state, target, hand)
        return
    effect = active_effects.add_effect(
        state, EXEC_EFFECT, Duration.PHASE, owner=target,
        data={"elected": target, "remaining": hand, "queue": takers},
    )
    _fire(
        state,
        EXEC_TAKE_A,
        takers[0],
        {"player": takers[0], "elected": target, "effect": effect.id},
    )


# =========================================================================================
# Incentive Program - reveal a stage I/II objective; the top voter scores or draws
# =========================================================================================

INCENTIVE_CHOICE = "agendas:incentive:choice"


def _can_score_objective(
    state: GameState, registry: StaticDataRegistry, grid: Any, player: str, card: str
) -> bool:
    """Whether ``player`` could score ``card`` right now (full scoring validation, no mutation)."""
    try:
        objectives.score_public(state.clone(), registry, grid, player, card, ignore_phase=True)
    except ValueError:
        return False
    return True


@on_outcome("incentive", once=True, variant=PAX, label="Incentive Program")
def incentive_program(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """Reveal a stage I/II objective; the top voter scores, takes a relic, or draws."""
    outcome = str(ctx.get("outcome") or "")
    card = objectives.reveal_from_stage(state, 1 if outcome == "for" else 2)
    if card is None:
        return
    top = agenda_tally.top_voter(state, outcome)
    if top is None:
        return
    registry = _registry()
    grid = state_grid.grid_from_state(state, registry)
    draw_count = 2 if outcome == "for" else 3
    can_score = _can_score_objective(state, registry, grid, top, card)
    # C_agendas (Minister of Antiquities): the owner may draw a relic instead of scoring AND
    # still draws the action cards, also when the objective's requirements are not met.
    relic = _relic_instead_available(state, top)
    if not can_score and not relic:
        card_draw.draw_action_cards(state, top, draw_count)
        return
    _fire(
        state,
        INCENTIVE_CHOICE,
        top,
        {
            "player": top, "card": card, "outcome": outcome, "draw_count": draw_count,
            "can_score": can_score, "relic": relic,
        },
    )


def _relic_instead_available(state: GameState, player_id: str) -> bool:
    """Does the player own the PAX law letting them draw a relic instead of a public score?"""
    from src.core import status_phase  # local: status_phase -> strategy_phase -> hook modules

    return rules_hooks.permits(status_phase.SCORE_RELIC_INSTEAD, state, player_id)


def _incentive_choice_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    del state, registry, pid
    draw_count = int(ctx["draw_count"])
    options: list[dict[str, Any]] = []
    # ``can_score`` absent = the legacy two-option form (score or draw), so an internal fire
    # without the new context keeps its old shape.
    if ctx.get("can_score", True):
        options.append(_option("score", "Score the revealed objective"))
    if ctx.get("relic"):
        options.append(
            _option(
                "relic",
                f"Draw a relic instead of scoring, and draw {draw_count} action cards",
            )
        )
    options.append(_option("draw", f"Draw {draw_count} action cards"))
    return [_choice("take", "Score the revealed objective, or draw?", options)]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _PAX_RULE,
    where={"ability": INCENTIVE_CHOICE},
    condition=lambda _s, p, c: p == c.get("player"),
    decide=True,
    inputs=_incentive_choice_inputs,
    label="Incentive Program: score, relic or draw",
)
def incentive_choice(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    params = _params(ctx)
    card = str(ctx.get("card") or "")
    draw_count = int(ctx["draw_count"])
    take = params.get("take")
    if take == "score":
        registry = _registry()
        grid = state_grid.grid_from_state(state, registry)
        scored = objectives.score_public(state, registry, grid, pid, card, ignore_phase=True)
        state.adopt(scored)
    elif take == "relic":
        from src.core import status_phase  # local: status_phase -> strategy_phase -> hook modules

        status_phase.draw_relic_instead(state, _registry(), pid)
        card_draw.draw_action_cards(state, pid, draw_count)
        ability_notes.note(
            state,
            pid,
            "agendas:minister_antiquities",
            "draws a relic instead of scoring the revealed objective and draws the action cards",
        )
    elif take == "draw":
        card_draw.draw_action_cards(state, pid, draw_count)
    else:
        raise ValueError("Choose whether to score the objective, take a relic or draw.")


# --- internal event helper ---------------------------------------------------------------------


def _fire(
    state: GameState, ability: str, player: str, ctx: Mapping[str, Any]
) -> bool:
    """Fires one internal follow-up decision (``True`` = at least an offer is pending)."""
    from src.core import triggers  # local: triggers loads the hooks that import this module

    result = triggers.fire(
        state,
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        subject=player,
        ctx={"ability": ability, **ctx},
    )
    return bool(result.offers) or bool(result.ran)
