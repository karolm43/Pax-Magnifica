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
    """How many seats in ``state.players`` are HUMAN right now (RULES.md 54.13).

    A covered seat (65.10) reads as a BOT here by design: its callers are the 54.13 bluff
    auto-pass family and ``reaction_window.unlimited`` (window timing) — while covered, the
    bot answers, so the seat needs no protected human time. Undo's solo test is the opposite
    (``person_seat_count``). No eliminated-player filter: elimination deletes the player from
    ``GameState.players`` (``core/elimination.py``), so an eliminated human is absent here.
    """
    return sum(
        1 for player in state.players.values() if player.control_type is ControlType.HUMAN
    )


def person_seat_count(state: GameState) -> int:
    """How many seats belong to a person, covered or not (Undo solo test, RULES 65.10).

    Covering a seat must not turn a two-person game into a solo game: the covered person is
    still a person of this game, only their answers come from a bot for now.
    """
    return sum(1 for player in state.players.values() if is_human_seat(player))


def covered(player: PlayerState | None) -> bool:
    """Is ``player`` a person's seat currently played by a covering bot (RULES 65.10)?"""
    return player is not None and player.covered_from is not None


def is_human_seat(player: PlayerState | None) -> bool:
    """Was ``player`` seated as a person (its own type, or the type a cover stored away)?"""
    if player is None:
        return False
    original = player.covered_from if player.covered_from is not None else player.control_type
    return original is ControlType.HUMAN


def cover_seat(state: GameState, player_id: str) -> GameState:
    """Covers a human seat with an autonomous bot (RULES 65.10); returns a mutated COPY.

    Stores the seat's current control type in ``covered_from`` and switches the seat to BOT +
    autonomy, so ``BotRunner`` plays it through the ordinary routes. A seat that is not a
    person's (ordinary bot, already covered, unknown) is returned unchanged (still a copy).
    """
    covered_state = state.clone()
    player = covered_state.players.get(player_id)
    if player is None or player.control_type is not ControlType.HUMAN:
        return covered_state
    player.covered_from = player.control_type
    player.control_type = ControlType.BOT
    player.bot_autonomy = True
    return covered_state


def uncover_seat(state: GameState, player_id: str) -> GameState:
    """Hands a covered seat back to its person at once (RULES 65.10); returns a mutated COPY.

    Restores the stored control type and drops autonomy. An ordinary bot seat (never covered)
    is returned unchanged — it is never "returned".
    """
    uncovered = state.clone()
    player = uncovered.players.get(player_id)
    if player is None or player.covered_from is None:
        return uncovered
    player.control_type = player.covered_from
    player.covered_from = None
    player.bot_autonomy = False
    return uncovered


def preserve_covers(restored: GameState, current: GameState) -> GameState:
    """Re-imposes the PRESent cover state on a rewound state (Undo / hold-rewind, RULES 65.10).

    The cover belongs to the connection, not to the history of the game: rewinding across a cover
    or a return must neither bring the cover back nor remove it. For every seat covered in either
    state, the ``(control_type, covered_from, bot_autonomy)`` triple of ``current`` wins. Mutates
    and returns ``restored`` (callers pass the fresh clone they are about to commit).
    """
    for player_id, player in restored.players.items():
        now = current.players.get(player_id)
        if now is None:
            continue
        if now.covered_from is not None or player.covered_from is not None:
            player.control_type = now.control_type
            player.covered_from = now.covered_from
            player.bot_autonomy = now.bot_autonomy
    return restored


def apply_autonomy(state: GameState, autonomy: bool) -> None:
    """Marks BOT seats of a fresh game as autonomous (MUTATES the new state).

    A person is never "autonomous": the flag belongs to BOT seats only (RULES.md 65.9).
    """
    for player in state.players.values():
        player.bot_autonomy = autonomy and player.control_type is ControlType.BOT


__all__ = [
    "apply_autonomy",
    "autonomous",
    "cover_seat",
    "covered",
    "engine_decides",
    "human_seat_count",
    "is_bot_seat",
    "is_human_seat",
    "person_seat_count",
    "preserve_covers",
    "uncover_seat",
]
