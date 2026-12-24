"""Seat autonomy (RULES.md 65.9): which BOT seats the engine still decides for.

A passive bot (today's default) never answers anything: the engine picks its starting secret
objective, auto-passes its reaction windows, accepts or refuses its transaction tables, accepts
its boosts, lends no commodities and casts its epilogue vote. An AUTONOMOUS bot seat
(``PlayerState.bot_autonomy``) is asked exactly like a person: ``src/engine/`` answers through
the same actions and HTTP routes a human uses.

This module is the ONE place that decides "may the engine decide for this seat". Every core
rule that used to test ``control_type is ControlType.BOT`` calls :func:`engine_decides`
instead. The few places that deliberately keep deciding for a bot regardless of autonomy
(automatic combat hit assignment, AFK strikes) stay as they are and are listed in
``tests/test_bot_seat.py``.

Core layer - pure structures, no HTTP and no bot import.
"""

from __future__ import annotations

from src.core.game_state import ControlType, GameState, PlayerState


def engine_decides(player: PlayerState | None) -> bool:
    """May the engine decide for ``player`` (a BOT seat without full control)?

    ``False`` for a person and for an autonomous bot seat: both have to answer themselves.
    """
    return (
        player is not None
        and player.control_type is ControlType.BOT
        and not player.bot_autonomy
    )


def autonomous(player: PlayerState | None) -> bool:
    """Is ``player`` a BOT seat with full control (the engine asks it about everything)?"""
    return player is not None and player.control_type is ControlType.BOT and player.bot_autonomy


def is_bot_seat(player: PlayerState | None) -> bool:
    """Is ``player`` a BOT seat at all, autonomous or passive (Undo crossing, T-0903)?

    Broader than :func:`engine_decides`: says nothing about who answers, only who sits there.
    """
    return player is not None and player.control_type is ControlType.BOT


def human_seat_count(state: GameState) -> int:
    """How many seats in ``state.players`` are human (RULES.md 54.13).

    No eliminated-player filter: elimination deletes the player from
    ``GameState.players`` (``core/elimination.py``), so an eliminated human is
    simply absent here.
    """
    return sum(
        1 for player in state.players.values() if player.control_type is ControlType.HUMAN
    )


def apply_autonomy(state: GameState, autonomy: bool) -> None:
    """Marks BOT seats of a fresh game as autonomous (MUTATES the new state).

    A person is never "autonomous": the flag belongs to BOT seats only (RULES.md 65.9).
    """
    for player in state.players.values():
        player.bot_autonomy = autonomy and player.control_type is ControlType.BOT


__all__ = ["apply_autonomy", "autonomous", "engine_decides", "human_seat_count", "is_bot_seat"]
