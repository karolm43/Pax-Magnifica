"""Unit abilities switched off by WHERE the units are - one answer for every ability.

Two effects take them away: an Entropic Scar (RULES.md 1.5, every player's units, also abilities
used AGAINST units there) and an effect that makes ONE player's units in a system lose theirs
(Quietus, RULES.md 62.28). The second never stops abilities used against those units, so readers
that check a TARGET keep asking ``entropic_scar`` only.
"""

from __future__ import annotations

from typing import Any

from src.core import entropic_scar, rules_hooks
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
