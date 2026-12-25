"""History of finished games (T-0841): builds a table's record from its finished save.

The record describes the history step at which the game ENDED (the step with the ``winner``
Activity fact), never the current one: a seat handed back for the epilogue still reads "bot
(for <nick>)", and reload, undo + redo or a later epilogue step give the same record. Undo past
the end leaves the record alone; when the game ends again, the new result replaces it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from src.api.accounts import AccountStore, GameRecord, GameRecordPlayer
from src.api.context import AppContext
from src.core import bot_seat
from src.core.activity import Activity
from src.core.game_state import GameState, PlayerState

log = logging.getLogger(__name__)


def record_finished(
    store: AccountStore, table_id: str, ctx: AppContext, *, host_account_id: int | None
) -> None:
    """Write the table's game down if it has ended. Never raises.

    Reads whole states and the whole feed: call it off the event loop, under the game lock.
    """
    try:
        seq, _metas, state, load = ctx.service.undo_snapshot(1)
        if seq is None or state is None or state.winner_id is None:
            return
        meta = store.get_table(table_id)
        if meta is None:
            return
        # 0 = no step says so (a save from before the Activity feed): take the current state.
        end_seq, ended_at = 0, None
        feed = [row for row in ctx.service.activity_feed() if row[0] <= seq]
        for entry_seq, _label, _current, created_at, entry in feed:
            if entry is not None and any(fact.type == "winner" for fact in entry.facts):
                end_seq, ended_at = entry_seq, created_at
        save_name = ctx.save_name or ""
        if store.recorded_end(table_id, save_name) == end_seq:
            return
        ended = (load(end_seq) if end_seq else None) or state
        store.save_game_record(
            GameRecord(
                table_id=table_id,
                save_name=save_name,
                end_seq=end_seq,
                table_name=meta.name,
                visibility=meta.visibility,
                rounds=ended.round_number,
                players=tuple(
                    _players(
                        ended,
                        _seat_owners(store, ctx, host_account_id),
                        _before_elimination([(row[0], row[4]) for row in feed], load),
                    )
                ),
                ended_at=ended_at,
            )
        )
    except Exception:  # noqa: BLE001 - history must not break the move; the next change retries
        log.exception("Could not record the finished game of table %r", table_id)


def _seat_owners(
    store: AccountStore, ctx: AppContext, host_account_id: int | None
) -> dict[str, tuple[str, int | None]]:
    """``player_id -> (nick, account id)`` of the people at the table."""
    seats = ctx.seats
    owners: dict[str, tuple[str, int | None]] = {}
    host_seat = seats.host_home or seats.host_seat
    if host_seat is not None:  # the host sits without a member entry
        account = store.get_account(host_account_id) if host_account_id is not None else None
        if account is not None:
            owners[host_seat] = (account.nick, account.id)
        elif seats.host_name:
            owners[host_seat] = (seats.host_name, None)
    for member in seats.members():
        player_id = seats.member_seat(member.member_id)
        if player_id is not None:
            owners[player_id] = (member.name, member.account_id)
    return owners


def _before_elimination(
    feed: list[tuple[int, Activity | None]], load: Callable[[int], GameState | None]
) -> dict[str, PlayerState]:
    """Eliminated players as they were one step earlier: ``EliminatedPlayer`` does not say who
    controlled the seat. A player whose elimination the feed does not name is left out."""
    out: dict[str, PlayerState] = {}
    for (before_seq, _), (_seq, entry) in zip(feed, feed[1:], strict=False):
        gone = [f.player_id for f in entry.facts if f.type == "eliminated"] if entry else []
        before = load(before_seq) if gone else None
        if before is not None:
            out |= {pid: before.players[pid] for pid in gone if pid in before.players}
    return out


def _default_nick(player: PlayerState | None, display_name: str) -> str:
    return display_name or ("Bot" if bot_seat.is_bot_seat(player) else "Player")


def _players(
    state: GameState,
    owners: dict[str, tuple[str, int | None]],
    before_elimination: dict[str, PlayerState],
) -> list[GameRecordPlayer]:
    """Seats by place: the winner, the others by VP (equal VP share a place), the eliminated."""
    others = sorted(
        (p for pid, p in state.players.items() if pid != state.winner_id),
        key=lambda p: -p.victory_points,
    )
    winner = [p for pid, p in state.players.items() if pid == state.winner_id]
    out: list[GameRecordPlayer] = []
    for player in [*winner, *others]:
        won = player.player_id == state.winner_id
        fallback = _default_nick(player, player.display_name)
        nick, account_id = owners.get(player.player_id, (fallback, None))
        out.append(
            GameRecordPlayer(
                nick=nick,
                account_id=account_id,
                covered_by_bot=bot_seat.covered(player),
                faction=player.faction,
                victory_points=player.victory_points,
                place=1
                if won
                else 2 + sum(o.victory_points > player.victory_points for o in others),
                winner=won,
            )
        )
    for gone in state.eliminated_players:
        last = before_elimination.get(gone.player_id)
        fallback = _default_nick(last, gone.display_name)
        nick, account_id = owners.get(gone.player_id, (fallback, None))
        out.append(
            GameRecordPlayer(
                nick=nick,
                account_id=account_id,
                covered_by_bot=bot_seat.covered(last),
                faction=gone.faction,
                place=len(state.players) + 1,
            )
        )
    return out
