"""Disconnect hand-over (RULES.md 65.10, T-0840): presence + grace clocks + the switch.

Presence has ONE source: the live sockets in ``ConnectionManager``. This tracker keeps only
derived bookkeeping — each absent seat's "gone since" and the "frozen since" of the
nobody-connected pause — recomputed at every settle by comparing the manager's player ids
with the current state. A socket whose identity changed (lobby member seated, save loaded)
needs no extra hook, and a second tab or a quick reload can never desync a counter: the
socket is either in the manager or it is not.

"Human connected" means the same everywhere: a human seat of the CURRENT state with a live
socket (``connected_human_ids``). While no human player is connected the grace clocks pause
(user decision 2026-12-23): ``_frozen_since`` is stamped and every "gone since" shifts by
the frozen span when the first player returns, so nobody's 2 minutes run out silently.

Switches commit through ``StateService.replace_state`` under the game lock and announce
themselves there (``broadcast()`` right at the commit), so every caller — the HTTP
middleware even on a 4xx/409 outcome, the bot-runner tick, the WebSocket hooks — reaches the
players the same way. Network mode only; a finished game gets no new covers (a covered
seat is still returned on reconnect, e.g. to vote in the epilogue).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.api.seats import current_author
from src.core import bot_seat, settle_labels

if TYPE_CHECKING:
    from src.api.context import AppContext
    from src.core.game_state import GameState

GRACE_SECONDS = 120.0
"""Disconnect grace before a bot covers the seat (user decision 2026-12-21)."""


class SeatTakeover:
    """Per-table hand-over state: absent seats' clocks, derived from live sockets each settle."""

    def __init__(self) -> None:
        self._gone_since: dict[str, float] = {}
        self._frozen_since: float | None = None

    def reset(self) -> None:
        """New game / loaded save in this table: clocks and freeze start clean (T-0840 D)."""
        self._gone_since.clear()
        self._frozen_since = None

    # --- Presence, read from the one source ---------------------------------------------------

    def disconnected_at(self, player_id: str) -> float | None:
        """When ``player_id``'s grace clock started (already shifted past frozen spans)."""
        return self._gone_since.get(player_id)

    @property
    def frozen(self) -> bool:
        """Whether the grace clocks are paused because no human player is connected."""
        return self._frozen_since is not None

    def connected_human_ids(self, ctx: AppContext, state: GameState) -> frozenset[str]:
        """Human seats of ``state`` with a live socket RIGHT NOW (the one definition).

        A removed person is absent whatever socket is still open (RULES 65.10, T-0932): their
        seat gets the usual grace and cover, and the old link never takes it back. A host who
        plays for everyone sits nowhere, yet their own seat has its person.
        """
        removed = self._without_link(ctx, state)
        present = ctx.manager.player_ids()
        if ctx.seats.host_home is not None and ctx.manager.host_without_seat():
            present |= {ctx.seats.host_home}
        return frozenset(
            pid
            for pid in present
            if pid not in removed and bot_seat.is_human_seat(state.players.get(pid))
        )

    def bot_must_wait(self, ctx: AppContext, state: GameState) -> bool:
        """Must the bots stand still (RULES 65.10)? Network game, a person's seat in it, and
        no human player connected — strict, also before the first socket and after a restart.
        A finished game is not frozen (its epilogue still runs)."""
        if not ctx.seats.network:
            return False
        if state.winner_id is not None:
            return False
        if not any(bot_seat.is_human_seat(p) for p in state.players.values()):
            return False
        return not self.connected_human_ids(ctx, state)

    def _sync_presence(self, ctx: AppContext, state: GameState, now: float) -> frozenset[str]:
        """Derives gone/frozen from the live sockets; returns the connected human seats."""
        connected = self.connected_human_ids(ctx, state)
        if connected:
            if self._frozen_since is not None:
                frozen_since = self._frozen_since
                shift = now - frozen_since
                for pid, since in list(self._gone_since.items()):
                    # Noted before the freeze: the frozen span does not count. First noted
                    # WHILE frozen: its clock starts at the resume, never double-shifted.
                    self._gone_since[pid] = since + shift if since <= frozen_since else now
                self._frozen_since = None
            for pid in connected:
                self._gone_since.pop(pid, None)
        elif self._frozen_since is None:
            self._frozen_since = now
        for pid, player in state.players.items():
            if not bot_seat.is_human_seat(player) or bot_seat.covered(player):
                self._gone_since.pop(pid, None)
            elif pid not in connected and pid not in self._gone_since:
                self._gone_since[pid] = now
        for pid in list(self._gone_since):
            if pid not in state.players:
                self._gone_since.pop(pid, None)
        return connected

    # --- Settle -------------------------------------------------------------------------------

    async def settle_async(self, ctx: AppContext) -> bool:
        """Settles under the game lock, then flushes the broadcast (WebSocket hooks, bot tick).

        Socket revalidation runs BEFORE the lock (a stalled ``websocket.close`` must never
        hold the whole table — compare ``tables.py``); the middleware path revalidates after
        the request instead, so :meth:`settle` itself never revalidates under the lock.
        """
        if ctx.closing:
            return False
        await ctx.manager.revalidate_if_stale()
        async with ctx.game_lock:
            if ctx.closing:
                return False  # the table is going away: never touch its store again
            changed = await self.settle(ctx, ctx.service.now())
        if changed:
            await ctx.service.flush_broadcast()
        return changed

    async def settle(self, ctx: AppContext, now: float) -> bool:
        """Applies due returns and covers. The caller holds the game lock. ``True`` = committed."""
        if not ctx.seats.network or ctx.closing:
            return False
        state = ctx.service.current_state()

        connected = self._sync_presence(ctx, state, now)
        changed = False

        # Returns first, at once. A removed person's seat stays with its bot (E): it is never
        # ``connected`` until the host gives it a new link.
        for pid in sorted(
            pid
            for pid, player in state.players.items()
            if bot_seat.covered(player) and pid in connected
        ):
            await self._commit(
                ctx, bot_seat.uncover_seat(state, pid), settle_labels.seat_returned_label(pid)
            )
            changed = True
            state = ctx.service.current_state()

        if not connected or state.winner_id is not None:
            # Nobody home: the clocks are frozen anyway. Finished game: returns above still
            # happened (a covered seat comes back to vote in the epilogue), but no new cover.
            return changed

        due = [
            pid
            for pid, since in sorted(self._gone_since.items(), key=lambda item: (item[1], item[0]))
            if now - since >= GRACE_SECONDS
            and pid not in connected
            and bot_seat.is_human_seat(state.players.get(pid))
            and not bot_seat.covered(state.players.get(pid))
        ]
        for pid in due:
            await self._commit(
                ctx, bot_seat.cover_seat(state, pid), settle_labels.seat_covered_label(pid)
            )
            changed = True
            self._gone_since.pop(pid, None)
            state = ctx.service.current_state()
        return changed

    @staticmethod
    def _without_link(ctx: AppContext, state: GameState) -> frozenset[str]:
        """Seats without a link (kick, severing, never given one), except the LAN host's own.

        Applies only when the registry holds any seat tokens at all (``in_game``); a
        tokenless registry (unit harnesses) has nobody to remove.
        """
        if not ctx.seats.in_game:
            return frozenset()
        tokens = ctx.seats.existing_seat_tokens(sorted(state.players))
        own = (ctx.seats.host_seat, ctx.seats.host_home)
        return frozenset(
            pid for pid in state.players if not tokens.get(pid) and pid not in own
        )

    @staticmethod
    async def _commit(ctx: AppContext, new_state: GameState, label: str) -> None:
        """Commits one switch as a server step (no request author) and announces it here,
        where it is committed, so the broadcast flush reaches everybody even when the
        surrounding request then ends in 4xx/409."""
        reset = current_author.set(None)
        try:
            ctx.service.replace_state(new_state, label=label)
            await ctx.service.broadcast()
        finally:
            current_author.reset(reset)
