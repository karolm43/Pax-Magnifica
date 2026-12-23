"""Router prywatnych ustawień okien reakcji (RULES.md 54.11-54.12): "Skip all reactions",
deklaracje pasu i wyciszenia.

Cienkie endpointy nad ``core.reaction_window``. Działają także w trakcie okna Sabotage
(middleware hold-play przepuszcza ``/reaction-settings/*``).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from src.api.actor import ActorId
from src.api.commits import commit_state
from src.api.context import AppContext, get_ctx
from src.api.schemas import (
    AutoPassRequest,
    ReactionPrefsRequest,
    StateEnvelope,
)
from src.core import actor as actor_rules
from src.core import reaction_prefs, reaction_window

router = APIRouter(prefix="/reaction-settings", tags=["reactions"])


@router.post("/auto-pass", response_model=StateEnvelope)
async def post_auto_pass(
    actor: ActorId, request: AutoPassRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Gracz włącza/wyłącza „Skip all reactions” (ustawienie prywatne)."""
    # Aktor z nagłówka i pole actor_id w treści muszą się zgadzać (RULES.md 44.1a).
    player = actor_rules.merge_claimed(actor, request.actor_id)
    try:
        new_state = reaction_window.set_auto_pass(
            ctx.service.current_state(), player, request.enabled
        )
        new_state = reaction_window.settle_answered(new_state, ctx.registry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # Etykieta bez nazwy gracza i bez stanu: ustawienie jest prywatne (feed go nie pokazuje).
    return await commit_state(ctx, new_state, "reaction-settings:auto-pass", broadcast_map=False)


@router.post("/prefs", response_model=StateEnvelope)
async def post_prefs(
    actor: ActorId, request: ReactionPrefsRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Gracz zmienia deklaracje pasu / „only when involved” / wyciszenia (prywatne, 54.12)."""
    player = actor_rules.merge_claimed(actor, request.actor_id)
    try:
        new_state = reaction_prefs.update(
            ctx.service.current_state(),
            player,
            declare=request.declare,
            only_involved=request.only_involved,
            mute_cards=request.mute_cards,
            mute_offers=request.mute_offers,
            mute_components=request.mute_components,
            unless_changes=request.unless_changes,
            auto_hits=request.auto_hits,
            clear_notices=request.clear_notices,
        )
        reaction_window.pass_open_windows(new_state, player, ctx.registry)
        new_state = reaction_window.settle_answered(new_state, ctx.registry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # Etykieta bez nazwy gracza i bez treści: ustawienie jest prywatne (feed go nie pokazuje).
    return await commit_state(ctx, new_state, "reaction-settings:prefs", broadcast_map=False)

