"""Bot position evaluation: own value minus the best rival's value (RULES.md 65.2-65.3).

One small function per term so every algorithm can reuse them (the plan calls this the
foundation of the utility layer, ``docs/bot/PLAN.md`` §3 note 4). The terms read only public
information plus the observer's own cards; hidden opponent cards come from the determinized
state (65.2), so the value is an estimate, not a peek.

Every weight is a ⚠️ ASSUMPTION design value, not a TI4 rule: the numbers live in
``assets/config/engine_config.json`` -> ``bot.algorithm_params.<algorithm>`` and are read by
the algorithm, never by this module. A missing weight counts as 0.

The value is a sum of weighted terms; ``evaluate`` subtracts the BEST rival (not the sum), so a
move is good when it helps the leader among the opponents the most to not be ahead.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import astuple
from typing import Any

from src.core import (
    battle_units,
    coexistence,
    combat_odds,
    objective_progress,
    oceans,
    planet_stats,
    relic_planets,
)
from src.core.combat import resolve_unit_variant
from src.core.game_state import GameState, PlayerState
from src.core.unit_catalog import is_space_unit
from src.engine.action_base import EngineContext

Term = Callable[[GameState, EngineContext, str], float]

DEFAULT_COMBAT_DRAW_SHARE = 0.5
"""The one default share of a drawn combat zone counted as lost (R65 65.8, T-0897 step 10)."""

DEFAULT_AGENDA_EARLIER_SPEND_SHARE = 0.25
"""The one default share kept of an earlier-agenda vote spend's exhausted charge (R65 65.8)."""


def victory_points(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Victory points - the only thing that actually wins the game."""
    player = state.players.get(player_id)
    return float(player.victory_points) if player is not None else 0.0


def objective_progress_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Progress toward the REVEALED objectives the player has not scored yet (0..1 per one).

    ``core.objective_progress.evaluate`` gives the raw progress and the threshold; a fully met
    objective is worth 1.0 here, not 1 VP - the weight decides how much readiness is worth.
    """
    total = 0.0
    for objective_id in state.objectives.revealed:
        if player_id in state.objectives.scored.get(objective_id, []):
            continue
        # An objective not coded for the content set is worth nothing to the bot (R67 §67.8).
        if not objective_progress.is_coded(ctx.registry, objective_id):
            continue
        value, goal, _can_score = objective_progress.evaluate(
            state, ctx.registry, ctx.grid, player_id, objective_id
        )
        if value is None or goal <= 0:
            continue
        total += min(float(value), float(goal)) / float(goal)
    return total


def planets_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Flat 1 plus resources + influence of every controlled planet (attachments included).

    The flat part is availability itself: a 1/0 planet still counts, so taking it beats
    the token spent to take it without a big planet towering over the scale (T-0899
    rework). Relic pseudo-planets count too (The Triad is spent like a planet card);
    the vote-only Syncretone has no resource value, so only its influence counts.
    """
    player = state.players.get(player_id)
    if player is None:
        return 0.0
    total = 0.0
    for planet_id in player.controlled_planets:
        stats = planet_stats.planet_stats(state, ctx.registry, planet_id)
        if stats is not None:
            total += 1.0 + float(stats.resources + stats.influence)
    for pseudo, value in relic_planets.values(state, ctx.registry, player_id).items():
        spendable = relic_planets.spendable(ctx.registry, relic_planets.relic_of(pseudo))
        total += float(value * 2) if spendable else float(value)
    return total


def exhausted_planets_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Better of resources and influence of the controlled planets currently exhausted.

    A planet is exhausted once, for resources OR for influence, so what exhaustion
    costs is its better value, not the sum (T-0899 rework: producing off Jord is
    charged 4, not 6). Only controlled planets count, exactly as in ``planets_value``;
    ocean cards are not planets (``core/oceans.py``: they never enter control) and are
    never charged here - no charge without a matching value in the planets term.
    Relic pseudo-planets are not part of this term.
    """
    player = state.players.get(player_id)
    if player is None:
        return 0.0
    exhausted = set(player.exhausted_planets)
    total = 0.0
    for planet_id in dict.fromkeys(player.controlled_planets):
        if planet_id not in exhausted or planet_id in oceans.OCEAN_CARDS:
            continue
        stats = planet_stats.planet_stats(state, ctx.registry, planet_id)
        if stats is not None:
            total += float(max(stats.resources, stats.influence))
    return total


def _unit_cost(ctx: EngineContext, player: PlayerState, base_type: str) -> float:
    """Printed cost of the player's variant of ``base_type`` (0 when the data has none)."""
    unit = resolve_unit_variant(
        ctx.registry, player.faction, list(player.technologies), base_type
    )
    return float(unit.cost) if unit is not None and unit.cost is not None else 0.0


def fleet_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Cost of the ships the player has in space (a cheap, public proxy for fleet strength)."""
    player = state.players.get(player_id)
    if player is None:
        return 0.0
    return sum(
        _space_cost(state, ctx, player, system.position) for system in state.systems.values()
    )


def ground_forces_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Cost of the ground units the player has on planets."""
    player = state.players.get(player_id)
    if player is None:
        return 0.0
    return sum(
        _ground_cost(state, ctx, player, system.position) for system in state.systems.values()
    )


def technologies_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Number of technologies owned (each is a lasting advantage)."""
    player = state.players.get(player_id)
    return float(len(player.technologies)) if player is not None else 0.0


def command_tokens_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Command tokens in the three pools only (reinforcements count once placed).

    Buying a token moves it reinforcements -> pool and must raise the value; placing a
    pool token on the board must lower it (T-0899).
    """
    player = state.players.get(player_id)
    if player is None:
        return 0.0
    return float(player.tactical_cc + player.fleet_cc + player.strategic_cc)


def _space_cost(state: GameState, ctx: EngineContext, player: PlayerState, position: str) -> float:
    """Printed cost of the player's ships present in ``position`` (space zone)."""
    system = state.systems.get(position)
    if system is None:
        return 0.0
    total = 0.0
    for base_type, count in system.space_units.get(player.player_id, {}).items():
        total += count * _unit_cost(ctx, player, base_type)
    return total


def _ground_cost(state: GameState, ctx: EngineContext, player: PlayerState, position: str) -> float:
    """Printed cost of the player's ground units on the planets of ``position``.

    Structures have no printed cost, so a Space Dock or a PDS weighs nothing here.
    """
    system = state.systems.get(position)
    if system is None:
        return 0.0
    return sum(
        count * _unit_cost(ctx, player, base_type)
        for units in system.planet_units.values()
        for base_type, count in units.get(player.player_id, {}).items()
    )


HOME_SHARE_CAPS = ("home_defended_share_cap", "home_ground_only_share_cap")
"""Configuration keys that cap ``home_threat_value``'s share while something defends the home."""


def _share_cap(weights: Mapping[str, float] | None, name: str) -> float:
    """One home share cap. Absent (an older configuration) = 1, the share's own upper bound."""
    return float((weights or {}).get(name, 1.0))


def home_threat_value(
    state: GameState,
    ctx: EngineContext,
    player_id: str,
    weights: Mapping[str, float] | None = None,
) -> float:
    """Minus a share of the home system's worth to the strongest threatening fleet.

    The worth is the resources + influence of the planets the player controls in the
    home system; a home with no controlled planet there (already lost, or none) is
    worth 0 and reports no threat - there is nothing left to defend. The defence is
    printed cost of the ships AND ground units standing in the home system
    (structures have no cost, so a lone dock or PDS is no defence). A threat is another
    seated player's fleet (units whose owner is not a player - neutrals/Custodians -
    are nobody's fleet and never count) in the home system itself or beside it
    (adjacency from ``core``'s grid, no movement rules copied) that outmatches that
    defence: fully exposed (share 1) when the defence is empty, at most
    ``home_ground_only_share_cap`` when only ground forces defend it, and at most
    ``home_defended_share_cap`` when ships defend it (read from ``weights``, which
    ``weights_from`` fills from the configuration; an absent cap does not cap;
    user decision 2026-12-24, R65 65.8). ``evaluate`` counts this term only for the deciding
    seat, so menacing a rival's home pays nothing (R65 65.8).
    """
    player = state.players.get(player_id)
    if player is None or player.home_position is None:
        return 0.0
    home = player.home_position
    system = state.systems.get(home)
    if system is None:
        return 0.0
    worth = 0.0
    for planet_id, owner in system.planet_owners.items():
        if owner != player_id:
            continue
        stats = planet_stats.planet_stats(state, ctx.registry, planet_id)
        if stats is not None:
            worth += float(stats.resources + stats.influence)
    if worth <= 0.0:
        return 0.0  # home already lost / nothing controlled there: nothing to defend
    space_defender = _space_cost(state, ctx, player, home)
    defender = space_defender + _ground_cost(state, ctx, player, home)
    cap = _share_cap(
        weights,
        "home_defended_share_cap" if space_defender > 0.0 else "home_ground_only_share_cap",
    )
    strongest_share = 0.0
    for position in (home, *ctx.grid.neighbors(home)):
        threat_system = state.systems.get(position)
        if threat_system is None:
            continue
        for other_id in threat_system.space_units:
            if other_id == player_id or other_id not in state.players:
                continue
            other = state.players[other_id]
            enemy = _space_cost(state, ctx, other, position)
            if position == home:
                enemy += _ground_cost(state, ctx, other, home)
            if enemy <= defender:
                continue
            share = 1.0 if defender <= 0.0 else min(cap, (enemy - defender) / enemy)
            strongest_share = max(strongest_share, share)
    return -strongest_share * worth


def _is_ground_fight(
    state: GameState, position: str, planet: str, attacker: str, defender: str
) -> bool:
    """Whether two sides on ``planet`` are actually fighting (not merely coexisting).

    Coexistence is not a fight (``core/coexistence.py``): ground units sharing a
    planet fight only once a ground combat is running there, or inside an open
    invasion that ``coexistence.fighting`` says is directed at one of the sides
    (players coexisting by choice stay out of it unless declared).
    """
    combat = state.active_combat
    if (
        combat is not None
        and combat.kind == "ground"
        and combat.position == position
        and combat.planet == planet
    ):
        return True
    invasion = state.invasion
    if invasion is None or invasion.position != position:
        return False
    if invasion.attacker not in (attacker, defender):
        return False  # the invasion is being fought on another planet by other sides
    fought = coexistence.fighting(
        state,
        position,
        planet,
        invasion.attacker,
        (attacker, defender),
        declared=invasion.declared.get(planet, []),
    )
    return bool(fought)


def _zone_key(
    state: GameState, ctx: EngineContext, position: str, zone: str, attacker: str, defender: str
) -> tuple[Any, ...]:
    """Everything ``system_odds`` reads for one zone, as a hashable cache key.

    The combat groups themselves (variant, count, damage, dice, sustain, AFB) plus
    each side's sustain cancels: two states with the same key price the zone
    identically, whatever else differs on the board.
    """

    def signature(player_id: str) -> tuple[tuple[Any, ...], ...]:
        groups = battle_units.combat_units(
            state,
            ctx.grid,
            ctx.registry,
            kind="space" if zone == "space" else "ground",
            position=position,
            planet=None if zone == "space" else zone,
            player_id=player_id,
            defender=player_id != attacker,
        )
        return tuple(sorted(astuple(group) for group in groups))

    return (
        position,
        zone,
        attacker,
        defender,
        signature(attacker),
        signature(defender),
        battle_units.sustain_cancels(state, attacker),
        battle_units.sustain_cancels(state, defender),
    )


def _zone_sides(pool: dict[str, dict[str, int]], want_space: bool) -> list[str] | None:
    """The two sides of one zone, or ``None`` unless both readings name the same two sides."""
    sides: list[str] = []
    present: list[str] = []
    for pid, by_type in pool.items():
        if any(c > 0 for c in by_type.values()):
            sides.append(pid)
        if any(c > 0 and is_space_unit(bt) == want_space for bt, c in by_type.items()):
            present.append(pid)
    return sorted(present) if len(sides) == 2 and len(present) == 2 else None


def open_combat_losses(
    state: GameState,
    ctx: EngineContext,
    weights: Mapping[str, float],
    draw_share: float = DEFAULT_COMBAT_DRAW_SHARE,
    cache: dict[tuple[Any, ...], Any] | None = None,
) -> dict[str, float]:
    """Weighted expected fleet/ground loss per player for fights still open.

    A fought zone (``core.combat_odds.system_odds``: real units, upgrades and damage,
    but no Space Cannon, retreats or cards) prices a side that is likely to lose as
    having lost that share of the units standing in the zone; a draw counts
    ``draw_share`` of the zone (configuration, R65 65.8). A side that has announced a
    retreat is not priced in the space zone of the combat it is leaving - the odds
    assume a fight to the death and do not model retreats, and the announcement is
    the decision to save what can leave; the same side in any other zone is priced
    normally. Ground units merely coexisting on a planet are not a fight (see
    ``_is_ground_fight``). Every player is priced, so the caller's
    own-minus-best-rival value judges the rivals' open fights too.

    ``cache`` (one greedy decision's reuse, supplied by the caller) maps a zone's
    exact content key to its ``ZoneOdds``; nothing is cached beyond the decision.
    """
    losses: dict[str, float] = {}
    fleet_weight = float(weights.get("fleet", 0.0))
    ground_weight = float(weights.get("ground_forces", 0.0))
    if cache is None:
        cache = {}
    combat = state.active_combat
    retreating = set(combat.retreating) if combat is not None else set()
    for position, system in state.systems.items():
        # One pass per zone collects both readings at once: every owner holding any unit
        # there (``sides``) and those holding a unit of this zone's kind (``present_ids``,
        # space units in space, ground units on the planet). The zone counts only when both
        # readings name the same two sides — exactly the old two-pass rule.
        zones: list[tuple[str, list[str]]] = []
        space_present = _zone_sides(system.space_units, True)
        if space_present is not None:
            zones.append(("space", space_present))
        for planet, units in sorted(system.planet_units.items()):
            present = _zone_sides(units, False)
            if present is not None:
                zones.append((planet, present))
        for zone, present_ids in zones:
            pool: dict[str, dict[str, int]] = (
                system.space_units if zone == "space" else system.planet_units.get(zone, {})
            )
            attacker = combat_odds.pick_attacker(state, position, zone, present_ids)
            defender = present_ids[0] if present_ids[1] == attacker else present_ids[1]
            if zone != "space" and not _is_ground_fight(state, position, zone, attacker, defender):
                continue  # coexisting on the planet, not a fight
            key = _zone_key(state, ctx, position, zone, attacker, defender)
            odds = cache.get(key)
            if odds is None:
                odds = next(
                    (
                        entry
                        for entry in combat_odds.system_odds(
                            state, ctx.grid, ctx.registry, position
                        )
                        if entry.zone == zone
                    ),
                    None,
                )
                if odds is None:
                    continue
                cache[key] = odds
            for side, opponent_win in (
                (odds.attacker, odds.defender_win),
                (odds.defender, odds.attacker_win),
            ):
                if (
                    zone == "space"
                    and combat is not None
                    and combat.position == position
                    and side in retreating
                ):
                    continue  # leaving this combat: not priced (see docstring)
                lose_share = float(opponent_win) + draw_share * float(odds.draw)
                if lose_share <= 0.0:
                    continue
                player = state.players.get(side)
                if player is None:
                    continue
                side_units = pool.get(side, {})
                zone_value = 0.0
                for base_type, count in side_units.items():
                    if zone == "space" and not is_space_unit(base_type):
                        weight = ground_weight  # cargo carried in space
                    elif zone == "space":
                        weight = fleet_weight
                    else:
                        weight = ground_weight
                    zone_value += count * _unit_cost(ctx, player, base_type) * weight
                losses[side] = losses.get(side, 0.0) + lose_share * zone_value
    return losses


def trade_goods_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Trade goods, the game's currency."""
    player = state.players.get(player_id)
    return float(player.trade_goods) if player is not None else 0.0


def commodities_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Commodities (worth less than trade goods: they still need a trade to convert)."""
    player = state.players.get(player_id)
    return float(player.commodities) if player is not None else 0.0


def action_cards_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Action cards in hand (a count - the visible information; the identities are hidden)."""
    player = state.players.get(player_id)
    return float(len(player.private.action_cards)) if player is not None else 0.0


def relics_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Relics owned."""
    player = state.players.get(player_id)
    return float(len(player.relics)) if player is not None else 0.0


def relic_fragments_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Relic fragments owned (three make a relic)."""
    player = state.players.get(player_id)
    return float(len(player.relic_fragments)) if player is not None else 0.0


TERMS: dict[str, Term] = {
    "victory_points": victory_points,
    "objective_progress": objective_progress_value,
    "planets": planets_value,
    "exhausted_planets": exhausted_planets_value,
    "fleet": fleet_value,
    "ground_forces": ground_forces_value,
    "technologies": technologies_value,
    "command_tokens": command_tokens_value,
    "home_threat": home_threat_value,
    "trade_goods": trade_goods_value,
    "commodities": commodities_value,
    "action_cards": action_cards_value,
    "relics": relics_value,
    "relic_fragments": relic_fragments_value,
}
"""Every term by its configuration name (``engine_config.json`` uses these keys)."""

TERM_NAMES: tuple[str, ...] = tuple(TERMS)


def weights_from(settings: Mapping[str, Any]) -> dict[str, float]:
    """The weights of one algorithm: the merged config/params, one float per term.

    Keys that are not terms (``samples``, ``continuation``) are ignored; a missing weight is 0,
    so ``engine_config.json`` stays the single source of the numbers. The home share caps ride
    along when the settings have them (``home_threat_value`` reads them).
    """
    weights = {name: float(settings.get(name, 0.0)) for name in TERM_NAMES}
    weights.update({name: float(settings[name]) for name in HOME_SHARE_CAPS if name in settings})
    return weights


def value(
    state: GameState,
    ctx: EngineContext,
    player_id: str,
    weights: Mapping[str, float],
    *,
    count_home_threat: bool = True,
) -> float:
    """Weighted value of ONE player's position.

    ``count_home_threat=False`` zeroes the home-threat term (used for rivals, see
    ``evaluate``).
    """
    total = 0.0
    for name, term in TERMS.items():
        if name == "home_threat":
            if not count_home_threat:
                continue
            total += float(weights.get(name, 0.0)) * home_threat_value(
                state, ctx, player_id, weights
            )
        else:
            total += float(weights.get(name, 0.0)) * term(state, ctx, player_id)
    return total


def evaluate(
    state: GameState, ctx: EngineContext, player_id: str, weights: Mapping[str, float]
) -> float:
    """Own value minus the best rival's value (``docs/bot/PLAN.md`` §3 note 4).

    The home-threat term counts only for the deciding seat (``player_id``), never
    for rivals: otherwise parking a fleet beside a rival's home would raise the
    bot's relative value by depressing the rival's - a premium for menacing that
    has nothing to do with the bot's own position (user decision 2026-12-24, R65 65.8; the
    one term that departs from "every term also judges the rivals").
    """
    own = value(state, ctx, player_id, weights)
    rivals = [
        value(state, ctx, other, weights, count_home_threat=False)
        for other in state.players
        if other != player_id
    ]
    return own - max(rivals) if rivals else own


__all__ = ["TERM_NAMES", "TERMS", "evaluate", "open_combat_losses", "value", "weights_from"]
