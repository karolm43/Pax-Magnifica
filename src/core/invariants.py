"""Runtime state invariants (audit 2026-12-01, section 4).

The AST guard only covers a slice of the ~200 ``GameState`` fields. This module checks the
cross-field mirrors that can silently drift after God-Mode edits or a buggy hook:

- ``SystemState.planet_owners`` / ``GameState.offboard_planets`` (truth) versus
  ``PlayerState.controlled_planets`` (mirror kept by ``core/control.py``);
- the timing-window invariant (one open window, one suspended window behind a limit window);
- non-negative resource counters.

Pure and read-only: ``state_violations`` never mutates. Callers (tests, the fuzzer, a debug
endpoint) decide what to do with the list.
"""

from __future__ import annotations

from src.core import timing
from src.core.game_state import GameState


def planet_mirror_violations(state: GameState) -> list[str]:
    """Differences between the planet-ownership truth and the per-player mirror."""
    owned: dict[str, set[str]] = {pid: set() for pid in state.players}
    problems: list[str] = []
    for system in state.systems.values():
        for planet, owner in system.planet_owners.items():
            if owner not in owned:
                problems.append(f"planet {planet!r} is owned by unknown player {owner!r}")
                continue
            owned[owner].add(planet)
    for planet, owner in state.offboard_planets.items():
        if owner not in owned:
            problems.append(f"offboard planet {planet!r} is owned by unknown player {owner!r}")
            continue
        owned[owner].add(planet)
    for pid, player in state.players.items():
        mirror = set(player.controlled_planets)
        if len(mirror) != len(player.controlled_planets):
            problems.append(f"{pid}: controlled_planets contains duplicates")
        for planet in sorted(mirror - owned[pid]):
            problems.append(f"{pid}: controlled_planets lists {planet!r}, no owner entry agrees")
        for planet in sorted(owned[pid] - mirror):
            problems.append(f"{pid}: owns {planet!r} but controlled_planets does not list it")
    return problems


def resource_violations(state: GameState) -> list[str]:
    """Negative resource counters."""
    problems: list[str] = []
    for pid, player in state.players.items():
        for name in ("trade_goods", "commodities"):
            value = getattr(player, name)
            if value < 0:
                problems.append(f"{pid}: {name} is negative ({value})")
    return problems


def state_violations(state: GameState) -> list[str]:
    """Every runtime invariant breach in ``state`` (empty list = healthy)."""
    return [
        *planet_mirror_violations(state),
        *timing.window_invariant_violations(state),
        *resource_violations(state),
    ]
