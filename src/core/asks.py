"""Round-scoped request record for the bot generator (RULES.md 65.9).

A bot seat must not be able to ask the same thing forever: a transaction table with a partner, a
boost from an owner, a free window use that only asks another player to decide (Slumberstate
Computing: a sleeper token on a planet). Each of those leaves a public :class:`AskRecord` in
``GameState.asks``, written by the central place where the request is made - the transaction
table, ``cooperative.request`` and ``triggers`` (any decision offered to a DIFFERENT player).

The record limits ONLY what ``src/engine/legal_social.py`` offers to BOT seats: a seat asks for
the same ``(kind, target, subject)`` at most once per round. Rules for people do not change, and
``core`` never refuses a repeated request - a person may ask as often as they like.

The record is round-scoped: ``AskRecord.round`` must equal the current round, and
``step_settle`` drops the entries of a finished round when the round number changes (a record
created during the new round's events survives). Public and serialised with the state, so a
save/load, the arena and simulations all see it.

Pure helpers over the passed state (``record`` mutates the caller's clone, like other modules).
"""

from __future__ import annotations

from src.core.game_state import AskRecord, GameState

TABLE_OPEN = "table_open"
BOOST_REQUEST = "boost_request"
FACTION_COMPONENT = "faction_component_play"
"""Request families the bot generator bounds (RULES.md 65.9)."""


def record(
    state: GameState,
    actor: str,
    kind: str,
    *,
    target: str = "",
    subject: str = "",
) -> None:
    """Records that ``actor`` asked ``target`` for ``subject`` in this round (MUTATES, deduped).

    Idempotent for one round: a repeated identical request is not stored twice. ``actor`` must be
    a seat of this game; a request outside the game is ignored (defensive, never raises).
    """
    if actor not in state.players:
        return
    entry = AskRecord(
        actor=actor, kind=kind, round=state.round_number, target=target, subject=subject
    )
    if entry not in state.asks:
        state.asks = [*state.asks, entry]


def recorded(
    state: GameState,
    actor: str,
    kind: str,
    *,
    target: str | None = None,
    subject: str | None = None,
) -> bool:
    """Did ``actor`` already make this request in the CURRENT round?

    Fields passed as ``None`` are wildcards (the transaction table asks about the partner,
    a boost about its id); the round must match, so a stale record never blocks a new round.
    """
    for entry in state.asks:
        if entry.round != state.round_number:
            continue
        if entry.actor != actor or entry.kind != kind:
            continue
        if target is not None and entry.target != target:
            continue
        if subject is not None and entry.subject != subject:
            continue
        return True
    return False


def clear_round(state: GameState) -> None:
    """Drops records of finished rounds (MUTATES) - called when the round number changes."""
    if any(entry.round != state.round_number for entry in state.asks):
        state.asks = [entry for entry in state.asks if entry.round == state.round_number]


__all__ = [
    "BOOST_REQUEST",
    "FACTION_COMPONENT",
    "TABLE_OPEN",
    "clear_round",
    "record",
    "recorded",
]
