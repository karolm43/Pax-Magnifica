"""Breach tokens - THE place that places, flips, removes and reads them (RULES.md 62.28, 43.1a).

Incursion (Crimson Rebellion): "When you activate a system that contains a breach, you may flip
that breach; systems that contain active breaches are adjacent. At the end of the status phase,
any player with ships in a system that contains an active breach may remove that breach."

State: ``SystemState.breaches_active`` / ``breaches_inactive`` (counts - a system may contain
several breaches, F_rebellion incursion/2). The tokens come from ONE supply - the Rebellion's
reinforcements (7 tokens): supply = 7 minus the tokens on the board. With an empty supply an
INACTIVE breach may be taken from the board instead, never an active one (incursion/3, 3.1).

Breaches are not wormholes (incursion/1): active ones are their own layer of the map graph
(``HexGrid.sync_breaches``), the same for every player. Functions MUTATE the passed state.
"""

from __future__ import annotations

from src.core.game_state import GameState, SystemState

SUPPLY = 7  # breach tokens (AsyncTI4 PlayerAreaGenerator: "Breach 7")
ACTIVE, INACTIVE = "active", "inactive"
SIDES = (ACTIVE, INACTIVE)


def count(system: SystemState | None, side: str) -> int:
    """Breaches of one side in the system."""
    if system is None:
        return 0
    return system.breaches_active if side == ACTIVE else system.breaches_inactive


def total(system: SystemState | None) -> int:
    """All breaches in the system."""
    return count(system, ACTIVE) + count(system, INACTIVE)


def other_side(side: str) -> str:
    return INACTIVE if side == ACTIVE else ACTIVE


def positions(state: GameState, side: str | None = None) -> list[str]:
    """Systems with a breach (of the given side), sorted."""
    return sorted(
        position for position, system in state.systems.items()
        if (total(system) if side is None else count(system, side)) > 0
    )


def has_active(state: GameState, position: str | None) -> bool:
    """Whether the system contains an active breach."""
    return position is not None and count(state.systems.get(position), ACTIVE) > 0


def on_board(state: GameState) -> int:
    return sum(total(system) for system in state.systems.values())


def tokens_owned(state: GameState) -> int:
    """Breach tokens the players own (hook ``breaches.tokens`` - the Incursion ability; nobody
    owns them without the Rebellion)."""
    from src.core import rules_hooks  # local: rules_hooks loads hooks that import this module

    return sum(
        max(0, rules_hooks.modify(rules_hooks.POINT_BREACH_TOKENS, state, pid, 0))
        for pid in state.players
    )


def supply_left(state: GameState) -> int:
    """Tokens left in the Rebellion's reinforcements."""
    return max(0, tokens_owned(state) - on_board(state))


def can_place(state: GameState) -> bool:
    """Whether a breach can be placed: from the supply, or by taking an inactive one."""
    if tokens_owned(state) <= 0:
        return False
    return supply_left(state) > 0 or bool(positions(state, INACTIVE))


def _add(system: SystemState, side: str, delta: int) -> None:
    if side not in SIDES:
        raise ValueError("A breach is either active or inactive.")
    value = count(system, side) + delta
    if value < 0:
        raise ValueError(f"There is no {side} breach in system {system.position}.")
    if side == ACTIVE:
        system.breaches_active = value
    else:
        system.breaches_inactive = value


def place(state: GameState, position: str, side: str, source: str | None = None) -> None:
    """Places a breach in the system. With an empty supply ``source`` = the system whose inactive
    breach is removed first (incursion/3).

    Raises:
        ValueError: Unknown system, no token left, or an illegal ``source``.
    """
    from src.core import board_graph  # local: board_graph imports rules_hooks (hook modules)

    if tokens_owned(state) <= 0:
        raise ValueError("The Crimson Rebellion is not in the game.")
    if supply_left(state) <= 0:
        if not source or count(state.systems.get(source), INACTIVE) <= 0:
            raise ValueError(
                "No breach tokens are left - choose an inactive breach on the board to move."
            )
        _add(state.systems[source], INACTIVE, -1)
    _add(board_graph.ensure_system(state, position), side, 1)


def flip(state: GameState, position: str, side: str) -> str:
    """Flips 1 breach that lies ``side`` up and returns its new side."""
    remove(state, position, side)
    new_side = other_side(side)
    _add(state.systems[position], new_side, 1)
    return new_side


def remove(state: GameState, position: str, side: str) -> None:
    """Removes 1 breach of that side (back to the supply)."""
    system = state.systems.get(position)
    if system is None:
        raise ValueError(f"Unknown system {position}.")
    _add(system, side, -1)


def clear(system: SystemState) -> None:
    """Every breach of the system returns to the supply (tile replaced or purged)."""
    system.breaches_active = 0
    system.breaches_inactive = 0
