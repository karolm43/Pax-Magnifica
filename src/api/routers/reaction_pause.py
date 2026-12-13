"""Router pauzy ochronnej w kluczowych oknach reakcji (RULES.md 54.10–54.11).

Cienkie endpointy nad ``core.reaction_pause``. Pauzę otwiera ``StateService`` po każdym kroku gry;
zwolnienie po czasie robi też middleware przy dowolnym kolejnym POST (zegar serwera), więc ten
endpoint jest dla klienta, który odlicza czas na ekranie.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from src.api.actor import ActorId
from src.api.commits import commit_state
from src.api.context import AppContext, get_ctx
from src.api.schemas import HeldActionRequest, StateEnvelope
from src.core import actor as actor_rules
from src.core import reaction_pause

router = APIRouter()


class ReactionPauseReleaseEnvelope(StateEnvelope):
    """State envelope plus whether this call actually released the pause.

    An early (bluff-probe) release answers ``released: false`` with the current state
    and commits/broadcasts nothing - "still open" is a normal answer, not HTTP 422.
    """

    released: bool


@router.post("/reaction-pause/pass", response_model=StateEnvelope)
async def post_pause_pass(
    actor: ActorId, request: HeldActionRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Uprawniony gracz nie reaguje w tym oknie (pauza i tak trwa stały czas, 54.11)."""
    # Aktor z nagłówka i pole actor_id w treści muszą się zgadzać (RULES.md 44.1a).
    player = actor_rules.merge_claimed(actor, request.actor_id)
    try:
        new_state = reaction_pause.pass_pause(ctx.service.current_state(), player)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"reaction-pause:pass:{player}")


@router.post("/reaction-pause/wait", response_model=StateEnvelope)
async def post_pause_wait(
    actor: ActorId, request: HeldActionRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """„More time”: uprawniony gracz przedłuża pauzę raz o 10 s (anonimowo, RULES.md 54.11)."""
    player = actor_rules.merge_claimed(actor, request.actor_id)
    try:
        new_state = reaction_pause.ask_for_time(ctx.service.current_state(), player)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # Etykieta bez gracza: kto prosi o czas, jest prywatne (prośba nic nie mówi o ręce).
    return await commit_state(ctx, new_state, "reaction-wait")


@router.post("/reaction-pause/release", response_model=ReactionPauseReleaseEnvelope)
async def post_pause_release(
    actor: ActorId, request: HeldActionRequest, ctx: AppContext = Depends(get_ctx)
) -> ReactionPauseReleaseEnvelope:
    """Koniec pauzy po czasie (sprawdza zegar serwera; nadmiarowe wywołania są niegroźne).

    Każdy gracz może poprosić o zwolnienie - decyduje zegar serwera, nie tożsamość.
    A still-open pause is not an error: it answers ``released: false`` (200, no commit,
    no broadcast) so the once-per-second bluff probe stops logging 422s. No pause at
    all still answers 422.
    """
    actor_rules.merge_claimed(actor, request.actor_id)
    try:
        new_state, released = reaction_pause.try_release(
            ctx.service.current_state(), ctx.service.now()
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not released:
        envelope = ctx.service.envelope()
        return ReactionPauseReleaseEnvelope(
            state=envelope.state, history=envelope.history, released=False
        )
    committed = await commit_state(ctx, new_state, "reaction-pause:release")
    return ReactionPauseReleaseEnvelope(
        state=committed.state, history=committed.history, released=True
    )
