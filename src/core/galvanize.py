"""Galvanize tokens - THE place that places, moves and reads them (RULES.md 62.27, RULES 43.1a).

Galvanize (Last Bastion): "When a game effect instructs a player to galvanize a unit: They place a
galvanize token beneath it if it does not have one. Galvanized units roll 1 additional die for
combat rolls and unit abilities."

State: ``SystemState.galvanized_units = {zone: {player_id: {base_type: count}}}`` - the same shape
as ``damaged_units``; a read is clipped to the unit count (God-Mode may change unit counts without
knowing the tokens). Tokens come from ONE supply - the Last Bastion's reinforcements (7 tokens,
AsyncTI4 ``PlayerAreaGenerator``): supply = 7 minus the tokens on the board; with an empty supply a
token cannot be moved from elsewhere on the board (F_bastion galvanize/1).

The extra die is a property of the token, not of the Bastion's faction sheet: every player's
galvanized units roll it, also after the Bastion is eliminated (galvanize/4).

⚠️ ASSUMPTION (RULES.md 62.27 - identical units are counts): when some units of one type in one
zone leave the board the NOT galvanized ones go first; when some of them move, the galvanized ones
move first. Functions MUTATE the passed state / system (the caller's working clone).
"""

from __future__ import annotations

from src.core import triggers
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, SystemState

SUPPLY = 7  # galvanize tokens (AsyncTI4 PlayerAreaGenerator: "Galvanize 7")
SPACE = "space"


def _units_in(system: SystemState, zone: str, player_id: str) -> dict[str, int]:
    if zone == SPACE:
        return system.space_units.get(player_id, {})
    return system.planet_units.get(zone, {}).get(player_id, {})


def count(system: SystemState | None, zone: str, player_id: str, base_type: str) -> int:
    """Galvanized units of the group (clipped to the units in the zone)."""
    if system is None:
        return 0
    raw = system.galvanized_units.get(zone, {}).get(player_id, {}).get(base_type, 0)
    return max(0, min(raw, _units_in(system, zone, player_id).get(base_type, 0)))


def in_system(system: SystemState | None, player_id: str) -> int:
    """All galvanized units of ``player_id`` in the system (every zone)."""
    if system is None:
        return 0
    return sum(
        count(system, zone, player_id, base_type)
        for zone, by_player in system.galvanized_units.items()
        for base_type in by_player.get(player_id, {})
    )


def of_type(
    system: SystemState | None, player_id: str, base_type: str, *, skip_zone: str | None = None
) -> int:
    """Galvanized ``base_type`` units of the player in every zone of the system (but
    ``skip_zone``) - a group gathered from several zones (bombarding ships and ground forces)."""
    if system is None:
        return 0
    return sum(
        count(system, zone, player_id, base_type)
        for zone in system.galvanized_units
        if zone != skip_zone
    )


def on_board(state: GameState) -> int:
    """Galvanize tokens on the game board (every player's units)."""
    return sum(
        count(system, zone, pid, base_type)
        for system in state.systems.values()
        for zone, by_player in system.galvanized_units.items()
        for pid, by_type in by_player.items()
        for base_type in by_type
    )


def tokens_owned(state: GameState) -> int:
    """Galvanize tokens the players own (hook ``galvanize.tokens`` - the Galvanize ability of the
    Last Bastion gives its ``SUPPLY``; nobody owns them without the faction)."""
    from src.core import rules_hooks  # local: rules_hooks loads hooks that import this module

    return sum(
        max(0, rules_hooks.modify(rules_hooks.POINT_GALVANIZE_TOKENS, state, pid, 0))
        for pid in state.players
    )


def supply_left(state: GameState) -> int:
    """Tokens left in the Bastion's reinforcements (its tokens minus the tokens on the board)."""
    return max(0, tokens_owned(state) - on_board(state))


def ungalvanized(system: SystemState | None, zone: str, player_id: str, base_type: str) -> int:
    """Units of the group without a token (the ones that can be galvanized)."""
    if system is None:
        return 0
    return _units_in(system, zone, player_id).get(base_type, 0) - count(
        system, zone, player_id, base_type
    )


def set_count(
    system: SystemState, zone: str, player_id: str, base_type: str, value: int
) -> None:
    """Sets the galvanized count of a group (clipped to its units; zero drops the entry)."""
    limit = _units_in(system, zone, player_id).get(base_type, 0)
    value = max(0, min(value, limit))
    by_player = system.galvanized_units.setdefault(zone, {}).setdefault(player_id, {})
    if value > 0:
        by_player[base_type] = value
    else:
        by_player.pop(base_type, None)
    if not by_player:
        system.galvanized_units[zone].pop(player_id, None)
    if not system.galvanized_units.get(zone):
        system.galvanized_units.pop(zone, None)


def galvanize(
    state: GameState, position: str, zone: str, player_id: str, base_type: str, amount: int = 1
) -> int:
    """Galvanizes ``amount`` units of ``player_id``'s group - THE point that places tokens.

    Only units without a token, only while the supply lasts (F_bastion galvanize/1). Fires
    ``unit.galvanized`` (WHEN + AFTER). Returns how many units got a token.

    Raises:
        ValueError: The group has no unit without a token, or the supply is empty.
    """
    system = state.systems.get(position)
    free = ungalvanized(system, zone, player_id, base_type)
    if system is None or free <= 0:
        raise ValueError("That unit is already galvanized (or is not there).")
    placed = min(amount, free, supply_left(state))
    if placed <= 0:
        raise ValueError("There are no galvanize tokens left in the Last Bastion's reinforcements.")
    ctx = {"player": player_id, "position": position, "zone": zone, "base_type": base_type,
           "count": placed}
    triggers.fire(state, GameEvent.UNIT_GALVANIZED, Moment.WHEN, subject=player_id, ctx=ctx)
    now = count(system, zone, player_id, base_type)
    set_count(system, zone, player_id, base_type, now + placed)
    triggers.fire(state, GameEvent.UNIT_GALVANIZED, Moment.AFTER, subject=player_id, ctx=ctx)
    return placed


def after_removal(
    system: SystemState, zone: str, player_id: str, base_type: str, before: int
) -> int:
    """Units of a group left the zone (destroyed / removed): plain units went first, so the
    tokens are clipped to what is left. ``before`` = galvanized count before the removal. Returns
    how many galvanized units left the board (their tokens return to the supply)."""
    left = count(system, zone, player_id, base_type)
    set_count(system, zone, player_id, base_type, left)
    return max(0, before - left)


def move_tokens(
    source: SystemState,
    source_zone: str,
    dest: SystemState,
    dest_zone: str,
    player_id: str,
    base_type: str,
    moved: int,
    galvanized_before: int,
) -> None:
    """Moves tokens with ``moved`` units (galvanized move first - module ⚠️ ASSUMPTION).

    Called AFTER the unit counts changed; ``galvanized_before`` = galvanized units of the source
    group before the move (``count`` read before ``unit_ops.take_units``).
    """
    if galvanized_before <= 0 or moved <= 0:
        return
    moving = min(moved, galvanized_before)
    set_count(source, source_zone, player_id, base_type, galvanized_before - moving)
    current = dest.galvanized_units.get(dest_zone, {}).get(player_id, {}).get(base_type, 0)
    set_count(dest, dest_zone, player_id, base_type, current + moving)


def groups(state: GameState, position: str, player_id: str) -> list[tuple[str, str, int]]:
    """``[(zone, base_type, units without a token)]`` of the player in a system (sorted)."""
    system = state.systems.get(position)
    if system is None:
        return []
    found: list[tuple[str, str, int]] = []
    zones = [(SPACE, system.space_units.get(player_id, {}))] + [
        (planet, by_player.get(player_id, {}))
        for planet, by_player in sorted(system.planet_units.items())
    ]
    for zone, units in zones:
        for base_type in sorted(units):
            free = ungalvanized(system, zone, player_id, base_type)
            if free > 0:
                found.append((zone, base_type, free))
    return found
