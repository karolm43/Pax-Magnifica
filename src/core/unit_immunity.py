"""Per-unit immunity to game effects (PAX Tyrant's Lament and Plenary Orbital, R67/R59).

Core never names a card: the answers come from hooks the cards register at
``rules_hooks.POINT_UNIT_IMMUNITY``, always asked of the unit's OWNER (``rules_hooks.permits``).
Every central point that would touch one specific unit type asks this module first, so the rest of
that unit's fleet is unaffected - the immunity is per unit type, never per player.

Four kinds of immunity (the card texts, ``assets/data/units/absol.json``):

- ``ACTION_CARD`` - "not affected by action cards": the unit cannot be chosen as a card's target
  and hits produced by a card cannot be assigned to it (user decision 2026-12-07). For the
  Plenary Orbital only another player's cards are blocked; its owner's cards affect it normally.
- ``ANOMALY`` - "not affected by anomalies": movement blockers, rift rolls and bonus, the nebula
  move value and defence bonus and "abilities lost" zones (entropic scar) skip the unit.
- ``OWNER_ABILITY`` - the unit's owner's faction abilities and technologies (incl. faction
  technologies and unit upgrades; generic technologies too - the card text says "your faction
  abilities or technologies") do not apply to it. Leaders and breakthroughs are not faction
  abilities or technologies and apply normally, as do other players' abilities and techs. The
  unit's own printed abilities and statistics stay.
- ``OPPONENT_FACTION_ABILITY`` - another player's faction ability. The plots are printed on the
  faction sheet, so a plot clause counts as a faction ability (user decision 2026-12-07): Assail
  and Siphon ask with this kind. The Plenary Orbital refuses it for opponents and allows its
  owner; the Tyrant's Lament refuses it from every player (its owner's own faction abilities are
  already out through ``OWNER_ABILITY``).
"""

from __future__ import annotations

from collections.abc import Mapping

from src.core import rules_hooks
from src.core.game_state import GameState

ACTION_CARD = "action_card"
ANOMALY = "anomaly"
OWNER_ABILITY = "owner_ability"
OPPONENT_FACTION_ABILITY = "opponent_faction_ability"


def is_immune(
    state: GameState,
    player_id: str,
    base_type: str,
    kind: str,
    *,
    source_player: str | None = None,
    position: str | None = None,
) -> bool:
    """Whether ``player_id``'s unit of ``base_type`` is untouched by an effect of ``kind``.

    ``source_player`` = the player whose effect is reaching the unit (the card player, the
    anomaly's owner - normally ``None``). ``position`` = the system, when the effect belongs to
    one (an anomaly, a hit assignment).
    """
    if not base_type or player_id not in state.players:
        return False
    return rules_hooks.permits(
        rules_hooks.POINT_UNIT_IMMUNITY, state, player_id,
        {
            "base_type": base_type,
            "kind": kind,
            "source_player": source_player,
            "position": position,
        },
    )


def immune_to_action_card(
    state: GameState,
    player_id: str,
    base_type: str,
    source_player: str | None = None,
) -> bool:
    """The unit cannot be targeted by, or assigned hits from, an action card."""
    return is_immune(
        state, player_id, base_type, ACTION_CARD, source_player=source_player
    )


def immune_to_anomaly(
    state: GameState, player_id: str, base_type: str
) -> bool:
    """No anomaly effect (blocker, rift, nebula, entropic scar) applies to the unit."""
    return is_immune(state, player_id, base_type, ANOMALY)


def ignores_owner_abilities(
    state: GameState, player_id: str, base_type: str
) -> bool:
    """The owner's faction abilities and technologies do not apply to the unit."""
    return is_immune(
        state, player_id, base_type, OWNER_ABILITY, source_player=player_id
    )


def immune_to_faction_ability(
    state: GameState,
    player_id: str,
    base_type: str,
    source_player: str | None = None,
) -> bool:
    """Another player's faction ability (a plot clause included) does not reach the unit.

    ``source_player`` = the player whose ability is reaching the unit (the plot's controller).
    """
    return is_immune(
        state, player_id, base_type, OPPONENT_FACTION_ABILITY,
        source_player=source_player,
    )


def all_ignore_owner_abilities(
    state: GameState, player_id: str, units: Mapping[str, int]
) -> bool:
    """Whether EVERY unit type in ``units`` ignores its owner's abilities (non-empty)."""
    if not units:
        return False
    return all(
        count <= 0 or ignores_owner_abilities(state, player_id, base_type)
        for base_type, count in units.items()
    )


