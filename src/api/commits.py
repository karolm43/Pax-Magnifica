"""Shared commit tails for the routers: snapshot + broadcast (+ fresh map view).

Every router used to keep its own copy of ``_commit`` (H10: "~20 copies of ``_commit``").
The tail is always the same three steps - ``StateService.replace_state`` (or
``commit_many`` for a multi-snapshot transaction), the change broadcast and, when the board
may have changed, the map broadcast - so it lives here once. Both broadcasts are only marked
here; the lock middleware sends them after the game lock (``StateService.flush_broadcast``).

``Envelope``-returning routes call :func:`commit_state` / :func:`commit_steps`; the God-Mode
board routes call :func:`commit_map`, which returns the rebuilt map view.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from src.api.context import AppContext
from src.api.schemas import MapView, StateEnvelope
from src.api.serializers import build_map_view
from src.core.game_state import GameState

Steps = Sequence[tuple[GameState, str]]
"""``(state, label)`` of every snapshot of one transaction (labels drive rules settlement)."""


async def commit_state(
    ctx: AppContext,
    new_state: GameState,
    label: str,
    *,
    broadcast_map: bool = True,
) -> StateEnvelope:
    """Commits one snapshot, broadcasts the change (and the map) and returns the envelope.

    ``broadcast_map=False`` for steps that cannot change the board (boosts, reaction
    settings, epilogue): clients do not need a rebuilt map for them.
    """
    envelope = ctx.service.replace_state(new_state, label=label)
    await ctx.service.broadcast()
    if broadcast_map:
        await ctx.broadcast_map()
    return envelope


async def commit_steps(
    ctx: AppContext,
    steps: Steps,
    *,
    settle: bool | Sequence[bool] = True,
    meta: Mapping[str, str] | None = None,
    broadcast_map: bool = True,
) -> StateEnvelope:
    """Commits a whole multi-snapshot transaction (one flight plan), then broadcasts once."""
    envelope = ctx.service.commit_many(steps, settle=settle, meta=meta)
    await ctx.service.broadcast()
    if broadcast_map:
        await ctx.broadcast_map()
    return envelope


async def commit_map(ctx: AppContext, new_state: GameState, label: str) -> MapView:
    """Commit + broadcast, then returns the fresh map view (God-Mode board edits)."""
    ctx.service.replace_state(new_state, label=label)
    await ctx.service.broadcast()
    await ctx.broadcast_map()
    return build_map_view(ctx.current_grid, ctx.registry, ctx.service.current_state())
