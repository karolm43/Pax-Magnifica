"""Router setupu startowego gry (RULES.md 45, §45.4): home placement/tech, secret objective, skip.

Cienkie endpointy: odczyt stanu → funkcja ``core.game_setup`` → commit + broadcast. Błędy
domenowe (``ValueError``) mapujemy na HTTP 422. Stan setupu czyta front z web-data
(``gameState.setup``), więc tu są tylko akcje.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from src.api.actor import ActorId, HostOnly
from src.api.commits import commit_state
from src.api.context import AppContext, get_ctx
from src.api.schemas import SetupHomeRequest, SetupSecretRequest, StateEnvelope
from src.core import actor as actor_rules
from src.core import game_setup, settle_labels

router = APIRouter(prefix="/setup", tags=["setup"])


@router.post("/home", response_model=StateEnvelope)
async def post_home(
    actor: ActorId,
    request: SetupHomeRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Gracz ustala rozstawienie swoich sił na planetach domowych i technologie startowe."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Set up home"
    )
    try:
        new_state = game_setup.set_home_setup(
            ctx.service.current_state(),
            request.player_id,
            request.placement,
            request.starting_tech,
            registry=ctx.registry,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(
        ctx, new_state, settle_labels.setup_home(request.player_id)
    )


@router.post("/secret", response_model=StateEnvelope)
async def post_secret(
    actor: ActorId,
    request: SetupSecretRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Gracz zatrzymuje jeden z dwóch dobranych tajnych celów (drugi wraca do talii)."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Choose secret objective"
    )
    try:
        new_state = game_setup.choose_secret(
            ctx.service.current_state(), request.player_id, request.objective_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"setup:secret:{request.player_id}")


@router.post("/skip", dependencies=[HostOnly], response_model=StateEnvelope)
async def post_skip(ctx: AppContext = Depends(get_ctx)) -> StateEnvelope:
    """Pomija setup: domyślne ustawienia dla wszystkich, żeton Custodians i cele publiczne."""
    try:
        new_state = game_setup.skip_setup(ctx.service.current_state())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, "setup:skip")
