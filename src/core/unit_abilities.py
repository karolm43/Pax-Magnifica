"""Unit abilities switched off by WHERE the units are - one answer for every ability.

Two effects take them away: an Entropic Scar (RULES.md 1.5, every player's units, also abilities
used AGAINST units there) and an effect that makes ONE player's units in a system lose theirs
(Quietus, RULES.md 62.28). The second never stops abilities used against those units, so readers
that check a TARGET keep asking ``entropic_scar`` only.
"""

from __future__ import annotations

from typing import Any

from src.core import entropic_scar, rules_hooks, unit_immunity
from src.core.game_state import GameState


def lost(state: GameState, owner: str, position: str | None) -> bool:
    """Whether ``owner``'s units (also neutral ones) in the system lost all their unit abilities.

    PERMIT ``units.abilities_lost`` asked about every OTHER player (Quietus: "other players'
    units in systems with active breaches lose all of their unit abilities").
    """
    if position is None:
        return False
    ctx = {"victim": owner, "position": position}
    return any(
        rules_hooks.permits(rules_hooks.POINT_UNIT_ABILITIES_LOST, state, other, ctx)
        for other in state.players
        if other != owner
    )


def blocked(
    state: GameState, owner: str, position: str | None, registry: Any = None
) -> bool:
    """Whether ``owner``'s units in the system cannot USE their unit abilities (scar or lost)."""
    return entropic_scar.unit_abilities_blocked(state, position, registry) or lost(
        state, owner, position
    )


def blocked_for(
    state: GameState,
    owner: str,
    base_type: str,
    position: str | None,
    registry: Any = None,
) -> bool:
    """As :func:`blocked`, but a unit immune to anomalies keeps its abilities in an Entropic Scar.

    "Not affected by anomalies" (PAX Tyrant's Lament, ``core/unit_immunity``) - the scar is an
    anomaly, while a player's "lost abilities" effect (Quietus) still applies (it is not one).
    """
    scar = entropic_scar.unit_abilities_blocked(state, position, registry)
    if scar and unit_immunity.immune_to_anomaly(state, owner, base_type):
        scar = False
    return scar or lost(state, owner, position)


def zone_lost(state: GameState, owner: str, base_type: str, zone: str) -> bool:
    """Whether ``owner``'s units of ``base_type`` have no unit abilities in ``zone`` ("space" or a
    planet id) - PERMIT ``units.zone_abilities_lost`` asked of the owner (Miniaturization: "While
    your structures are in the space area, they cannot use their unit abilities", RULES.md 62.29).
    """
    if owner not in state.players:
        return False
    return rules_hooks.permits(
        rules_hooks.POINT_UNIT_ZONE_ABILITIES_LOST, state, owner,
        {"base_type": base_type, "zone": zone},
    )
