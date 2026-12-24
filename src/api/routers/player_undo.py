"""Undo gracza (RULES.md 44.7): cofnięcie własnego ostatniego kroku (nie tylko host)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import overload

from fastapi import APIRouter, Depends, HTTPException, Request

from src.api.actor import ActorId, is_host_seat, require_view
from src.api.context import AppContext, get_ctx
from src.api.schemas import PlayerUndoRequest, PlayerUndoStatus, StateEnvelope
from src.core import actor as actor_rules
from src.core import bot_seat, player_undo, settle_labels
from src.core.game_state import GameState

router = APIRouter()


class _SnapshotGoneError(Exception):
    """A snapshot vanished between the consistent read and a lazy load (a concurrent
    branch commit, or another game loaded). The poll retries once from a fresh consistent
    read - a normal answer, never a 500."""


class _LazySteps(Sequence[player_undo.Step]):
    """Recent steps whose states load on demand (T-0887 attempt 2/3).

    Built from ONE consistent store read (current seq + newest metas + current state under
    the store lock): the last meta is the current seq by construction, so the seeded current
    state can never be paired with another step's label/author. The status poll reads
    labels/authors first and loads only the snapshots the walk reaches; no verdict cache.
    """

    def __init__(
        self,
        metas: Sequence[tuple[int, str, str | None]],
        load: Callable[[int], GameState | None],
        current_seq: int,
        current: GameState,
    ) -> None:
        self._metas = list(metas)
        self._load = load
        self._cache: dict[int, player_undo.Step] = {}
        if self._metas:
            if self._metas[-1][0] != current_seq:  # pragma: no cover - one lock hold
                raise _SnapshotGoneError("metas do not end at the current seq")
            seq, label, author = self._metas[-1]
            self._cache[len(self._metas) - 1] = player_undo.Step(seq, label, author, current)

    def __len__(self) -> int:
        return len(self._metas)

    @overload
    def __getitem__(self, index: int) -> player_undo.Step: ...

    @overload
    def __getitem__(self, index: slice) -> Sequence[player_undo.Step]: ...

    def __getitem__(self, index: int | slice) -> player_undo.Step | Sequence[player_undo.Step]:
        if isinstance(index, slice):
            return [self[i] for i in range(*index.indices(len(self)))]
        resolved = index if index >= 0 else len(self) + index
        if not 0 <= resolved < len(self):
            raise IndexError(index)
        if resolved not in self._cache:
            seq, label, author = self._metas[resolved]
            state = self._load(seq)
            if state is None:
                raise _SnapshotGoneError(f"snapshot {seq} vanished")
            self._cache[resolved] = player_undo.Step(seq, label, author, state)
        return self._cache[resolved]


def _chain(ctx: AppContext) -> tuple[_LazySteps, bool]:
    """Lazy recent steps (NEWEST kept) + whether the history reading was truncated.

    ONE store read: the longer solo chain (44.7, Undo reaches back through whole bot turns)
    plus one meta that decides truncation exactly; solo-ness and so the limit come from the
    state of that same read. The chain's last step is always the current state.
    """
    seq, metas, state, load = ctx.service.undo_snapshot(player_undo.SOLO_CHAIN_LIMIT + 1)
    if seq is None or state is None:  # another game is being loaded right now
        raise _SnapshotGoneError("the store was swapped")
    solo = bot_seat.person_seat_count(state) < 2  # a covered seat is still a person (65.10)
    limit = player_undo.SOLO_CHAIN_LIMIT if solo else player_undo.CHAIN_LIMIT
    return _LazySteps(metas[-limit:], load, seq, state), len(metas) > limit


def _target(ctx: AppContext, player_id: str, *, host: bool) -> player_undo.UndoTarget:
    """Verdict for this player, recomputed per poll (no cache - attempt 3 point 2).

    A snapshot vanishing mid-walk (a concurrent branch commit or another game loaded; the GET
    runs outside the game lock) retries once from a fresh consistent read and otherwise
    answers normally.
    """
    for _ in range(2):
        try:
            chain, truncated = _chain(ctx)
            refusal = player_undo.undo_allowed(chain[-1].state, player_id, host)
            if refusal is not None:
                return player_undo.UndoTarget(None, reason=refusal)
            return player_undo.undo_target(chain, player_id, history_truncated=truncated)
        except _SnapshotGoneError:
            continue
    return player_undo.UndoTarget(None, reason="The game state changed; try again")


@router.get("/undo/mine", response_model=PlayerUndoStatus)
def get_player_undo(
    request: Request, player_id: str, ctx: AppContext = Depends(get_ctx)
) -> PlayerUndoStatus:
    """Czy gracz może teraz cofnąć swój ostatni krok, a jeśli nie - dlaczego."""
    require_view(request, player_id)  # RULES.md 44.3
    host = is_host_seat(request, host_seat=ctx.seats.host_seat, player_id=player_id)
    target = _target(ctx, player_id, host=host)
    return PlayerUndoStatus(
        available=target.seq is not None,
        reason=target.reason,
        label=settle_labels.public_label(target.label) if target.label else None,
        undone_seq=target.undone_seq,
        bot_moves=target.bot_moves,
    )


@router.post("/undo/mine", response_model=StateEnvelope)
async def post_player_undo(
    actor: ActorId,
    fastapi_request: Request,
    request: PlayerUndoRequest,
    ctx: AppContext = Depends(get_ctx),
) -> StateEnvelope:
    """Cofa ostatni krok gracza (jeden commit rozgałęziający historię, zegar bez cofania)."""
    player_id = actor_rules.merge_claimed(actor, request.player_id)
    # No retry here: every commit and every game swap holds the game lock this POST runs under.
    chain, truncated = _chain(ctx)
    host = is_host_seat(fastapi_request, host_seat=ctx.seats.host_seat, player_id=player_id)
    refusal = player_undo.undo_allowed(chain[-1].state, player_id, host)
    if refusal is not None:
        raise HTTPException(status_code=422, detail=f"You cannot undo: {refusal}.")
    try:
        restored, branch_from, label = player_undo.undo(
            chain, player_id, history_truncated=truncated
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    envelope = ctx.service.replace_state(restored, label=label, branch_from=branch_from)
    await ctx.service.broadcast()
    await ctx.broadcast_map()
    return envelope
