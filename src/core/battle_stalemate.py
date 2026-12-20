"""Space combat stalemate (F_nekro valefar-assimilator 10.2) - detection only, pure.

"If the Nekro player has copied both the Letnev player's Non-Euclidean Shielding technology and
the generic Duranium Armor technology, then a space combat between the Nekro player and the
Letnev player in certain circumstances may result in neither player being able to win. If this
happens, the attacker must declare a retreat. If the attacker cannot do so, they destroy all their
units in that combat." The consequence is resolved by ``battle._finish_round``.

User decision 2026-11-30 (no tirules source for the detection, RULES.md 62.24): a side is
INVULNERABLE when the opponent's maximum hits per round ``H`` (every die hits, its own
extra/bonus dice included) is 0,
or when ``k = ceil(H / hits cancelled by one SUSTAIN DAMAGE)`` is at most the side's repairs per
round (``combat.round_repairs``: Duranium Armor 1) and the side has at least ``k`` units able to
use SUSTAIN DAMAGE now and at least ``2k`` units with SUSTAIN DAMAGE (the ones that sustained
this round are repaired next round). A stalemate = both sides invulnerable.
"""

from __future__ import annotations

from collections.abc import Iterable

from src.core import rules_hooks
from src.core.battle_units import CombatUnit, sustain_cancels
from src.core.dice import DIE_SIDES
from src.core.game_state import GameState


def _max_hits(units: Iterable[CombatUnit]) -> int:
    """Hits a side produces in one round if every die hits (combat rolls only).

    Dice come from ``CombatUnit.total_dice`` (galvanized and roll-twice dice included);
    only a group whose dice can hit at all (threshold within ``DIE_SIDES``) counts.
    """
    total = 0
    for unit in units:
        if unit.shield or unit.count <= 0:
            continue
        if unit.hits_on - unit.single_bonus <= DIE_SIDES:
            total += unit.total_dice
        elif unit.champion_hits_on is not None and unit.champion_hits_on <= DIE_SIDES:
            total += unit.champion_dice
    return max(0, total)


def round_repairs(state: GameState, player_id: str) -> int:
    """Damaged units the player repairs after each round of combat (Duranium Armor: 1)."""
    return max(0, rules_hooks.modify(
        rules_hooks.POINT_COMBAT_ROUND_REPAIRS, state, player_id, 0, {}
    ))


def invulnerable(
    state: GameState, player_id: str, units: list[CombatUnit], enemy: list[CombatUnit]
) -> bool:
    """The opponent can never destroy a unit of ``player_id`` in this combat (see the module)."""
    hits = _max_hits(enemy)
    if hits <= 0:
        return True
    cancels = sustain_cancels(state, player_id)
    needed = -(-hits // cancels)
    with_sustain = [u for u in units if u.sustain and not u.shield]
    ready = sum(u.count - u.damaged - u.spent for u in with_sustain)
    total = sum(u.count for u in with_sustain)
    return needed <= round_repairs(state, player_id) and ready >= needed and total >= 2 * needed


def is_stalemate(
    state: GameState, sides: dict[str, list[CombatUnit]]
) -> bool:
    """Neither side of the space combat can ever destroy a unit of the other (``sides`` = the
    two participants' combat units)."""
    if len(sides) != 2 or any(not units for units in sides.values()):
        return False
    first, second = sides
    return invulnerable(state, first, sides[first], sides[second]) and invulnerable(
        state, second, sides[second], sides[first]
    )
