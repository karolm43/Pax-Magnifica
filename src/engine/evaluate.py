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
from typing import Any

from src.core import objective_progress, planet_stats, relic_planets
from src.core.combat import resolve_unit_variant
from src.core.game_state import GameState, PlayerState
from src.engine.action_base import EngineContext

Term = Callable[[GameState, EngineContext, str], float]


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
    """Resources + influence of the planets the player controls (attachments included).

    Relic pseudo-planets count too (The Triad is spent like a planet card), valued as the
    planet term always does - resources plus influence. The vote-only Syncretone has no
    resource value, so only its influence counts.
    """
    player = state.players.get(player_id)
    if player is None:
        return 0.0
    total = 0.0
    for planet_id in player.controlled_planets:
        stats = planet_stats.planet_stats(state, ctx.registry, planet_id)
        if stats is not None:
            total += float(stats.resources + stats.influence)
    for pseudo, value in relic_planets.values(state, ctx.registry, player_id).items():
        spendable = relic_planets.spendable(ctx.registry, relic_planets.relic_of(pseudo))
        total += float(value * 2) if spendable else float(value)
    return total


def exhausted_planets_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Resources + influence of the controlled planets that are currently exhausted.

    Same per-planet statistic as ``planets_value``; a negative weight in the configuration
    discounts an exhausted planet until it readies again. Relic pseudo-planets are not part
    of this term.
    """
    player = state.players.get(player_id)
    if player is None:
        return 0.0
    exhausted = set(player.exhausted_planets)
    total = 0.0
    for planet_id in player.controlled_planets:
        if planet_id not in exhausted:
            continue
        stats = planet_stats.planet_stats(state, ctx.registry, planet_id)
        if stats is not None:
            total += float(stats.resources + stats.influence)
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
    total = 0.0
    for system in state.systems.values():
        for base_type, count in system.space_units.get(player_id, {}).items():
            total += count * _unit_cost(ctx, player, base_type)
    return total


def ground_forces_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Cost of the ground units the player has on planets."""
    player = state.players.get(player_id)
    if player is None:
        return 0.0
    total = 0.0
    for system in state.systems.values():
        for units in system.planet_units.values():
            for base_type, count in units.get(player_id, {}).items():
                total += count * _unit_cost(ctx, player, base_type)
    return total


def technologies_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """Number of technologies owned (each is a lasting advantage)."""
    player = state.players.get(player_id)
    return float(len(player.technologies)) if player is not None else 0.0


def command_tokens_value(state: GameState, ctx: EngineContext, player_id: str) -> float:
    """All command tokens owned: the three pools plus the reinforcements."""
    player = state.players.get(player_id)
    if player is None:
        return 0.0
    return float(
        player.tactical_cc + player.fleet_cc + player.strategic_cc + player.cc_reinf
    )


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
    so ``engine_config.json`` stays the single source of the numbers.
    """
    return {name: float(settings.get(name, 0.0)) for name in TERM_NAMES}


def value(
    state: GameState, ctx: EngineContext, player_id: str, weights: Mapping[str, float]
) -> float:
    """Weighted value of ONE player's position."""
    return sum(
        float(weights.get(name, 0.0)) * term(state, ctx, player_id)
        for name, term in TERMS.items()
    )


def evaluate(
    state: GameState, ctx: EngineContext, player_id: str, weights: Mapping[str, float]
) -> float:
    """Own value minus the best rival's value (``docs/bot/PLAN.md`` §3 note 4)."""
    own = value(state, ctx, player_id, weights)
    rivals = [
        value(state, ctx, other, weights)
        for other in state.players
        if other != player_id
    ]
    return own - max(rivals) if rivals else own


__all__ = ["TERM_NAMES", "TERMS", "evaluate", "value", "weights_from"]
