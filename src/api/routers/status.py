"""Router fazy statusu (RULES.md 41): punktowanie celów, rozdział żetonów dowodzenia.

Cienkie endpointy: odczyt stanu → funkcja ``core.status_phase`` → commit + broadcast.
Błędy domenowe (``ValueError``) mapujemy na HTTP 422. Kroki 2–4, 6–7 wykonują się same
w ``core`` po zakończeniu poprzedniego kroku interaktywnego; krok 8 to ``/phase/next``.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from src.api.actor import ActorId
from src.api.commits import commit_state
from src.api.context import AppContext, get_ctx
from src.api.schemas import (
    ObjectiveClaimRequest,
    StateEnvelope,
    StatusRedistributeRequest,
    StatusScoreRequest,
    TurnActionRequest,
)
from src.core import actor as actor_rules
from src.core import objective_events, status_phase

router = APIRouter(prefix="/status", tags=["status"])
# Action/agenda-phase objectives scored by their holder (RULES.md 41.5).
objectives_router = APIRouter(prefix="/objectives", tags=["objectives"])


@router.post("/score", response_model=StateEnvelope)
async def post_score(
    actor: ActorId,
    request: StatusScoreRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Aktywny gracz zdobywa cel publiczny/tajny (krok 1). Limity i wymagania → 422."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Score objective"
    )
    try:
        new_state = status_phase.score_objective(
            ctx.service.current_state(),
            ctx.registry,
            ctx.current_grid,
            request.player_id,
            request.kind,
            request.objective_id,
            request.payment,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"status:score:{request.objective_id}")


@router.post("/finish-scoring", response_model=StateEnvelope)
async def post_finish_scoring(
    actor: ActorId,
    request: TurnActionRequest | None = None, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Gracz kończy krok 1; po ostatnim krok 2 czeka na mówcę (``/status/reveal``)."""
    actor_rules.check(
        ctx.service.current_state(),
        actor,
        request.player_id if request else None,
        actor_rules.turn_player,
        "Finish scoring",
    )
    player_id = request.player_id if request is not None else None
    try:
        new_state = status_phase.finish_scoring(
            ctx.service.current_state(), ctx.registry, player_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, "status:finish-scoring")


@router.post("/reveal", response_model=StateEnvelope)
async def post_reveal(
    actor: ActorId,
    request: TurnActionRequest | None = None, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """The speaker reveals the next public objective (step 2); steps 3-5 follow."""
    state = ctx.service.current_state()
    claimed = request.player_id if request is not None else None
    actor_rules.check(state, actor, claimed, actor_rules.speaker, "Reveal objective")
    try:
        new_state = status_phase.reveal(
            state, ctx.registry, claimed or status_phase.revealer(state) or ""
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, "status:reveal")


@router.post("/redistribute", response_model=StateEnvelope)
async def post_redistribute(
    actor: ActorId,
    request: StatusRedistributeRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Gracz zatwierdza rozdział żetonów (krok 5); ostatni uruchamia kroki 6–7."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Redistribute tokens"
    )
    try:
        new_state = status_phase.redistribute(
            ctx.service.current_state(),
            ctx.registry,
            request.player_id,
            request.tactical,
            request.fleet,
            request.strategic,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"status:redistribute:{request.player_id}")


@objectives_router.post("/claim", response_model=StateEnvelope)
async def post_claim_objective(
    actor: ActorId,
    request: ObjectiveClaimRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """The holder scores an objective whose condition was met (also off-turn). Closed → 422."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Score objective"
    )
    try:
        new_state = objective_events.claim(
            ctx.service.current_state(), ctx.registry, request.player_id, request.objective_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"objective:claim:{request.objective_id}")
