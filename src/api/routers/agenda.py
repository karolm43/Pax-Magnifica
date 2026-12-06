"""Router fazy agendy (RULES.md 51): ujawnienie, głosowanie, wynik, kolejna agenda.

Cienkie endpointy: odczyt stanu → funkcja ``core.agenda_phase`` → commit + broadcast.
Błędy domenowe (``ValueError``) mapujemy na HTTP 422. Koniec fazy (po obu agendach i
odświeżeniu planet) ogłasza mówca przez ``/phase/next``.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from src.api.actor import ActorId
from src.api.commits import commit_state
from src.api.context import AppContext, get_ctx
from src.api.schemas import (
    AgendaOutcomeRequest,
    AgendaRiderRequest,
    AgendaVoteRequest,
    LawTokenSpendRequest,
    StateEnvelope,
    TurnActionRequest,
)
from src.core import actor as actor_rules
from src.core import agenda_phase, law_tokens, spend_scope
from src.core.game_state import GameState

router = APIRouter(prefix="/agenda", tags=["agenda"])


def _speaker_of(request: TurnActionRequest | None, state: GameState) -> str:
    """Gracz wykonujący akcję mówcy (brak ``player_id`` = mówca, zgodność wsteczna)."""
    if request is not None and request.player_id is not None:
        return request.player_id
    return agenda_phase.agenda_speaker(state) or ""


@router.post("/reveal", response_model=StateEnvelope)
async def post_reveal(
    actor: ActorId,
    request: TurnActionRequest | None = None, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Mówca ujawnia wierzchnią agendę i otwiera głosowanie."""
    actor_rules.check(
        ctx.service.current_state(),
        actor,
        request.player_id if request else None,
        actor_rules.speaker,
        "Reveal agenda",
    )
    state = ctx.service.current_state()
    try:
        new_state = agenda_phase.reveal_agenda(state, ctx.registry, _speaker_of(request, state))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, "agenda:reveal")


@router.post("/vote", response_model=StateEnvelope)
async def post_vote(
    actor: ActorId,
    request: AgendaVoteRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Gracz, którego kolej, wyczerpuje planety i oddaje głosy na jeden wynik."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Vote"
    )
    try:
        with spend_scope.commodities_as_trade_goods(
            request.player_id, request.commodities_as_trade_goods
        ):
            new_state = agenda_phase.cast_vote(
                ctx.service.current_state(),
                ctx.registry,
                request.player_id,
                request.outcome,
                request.planets,
                use_predictive=request.use_predictive,
                trade_goods=request.trade_goods,
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"agenda:vote:{request.player_id}")


@router.post("/abstain", response_model=StateEnvelope)
async def post_abstain(
    actor: ActorId,
    request: TurnActionRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Gracz, którego kolej, wstrzymuje się od głosu."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Abstain"
    )
    state = ctx.service.current_state()
    player_id = request.player_id or state.active_player_id or ""
    try:
        new_state = agenda_phase.abstain(state, ctx.registry, player_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"agenda:abstain:{player_id}")


@router.post("/decide", response_model=StateEnvelope)
async def post_decide(
    actor: ActorId,
    request: AgendaOutcomeRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Mówca wybiera wynik przy remisie / braku głosów (to nie jest głos)."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Decide outcome"
    )
    try:
        new_state = agenda_phase.decide_tie(
            ctx.service.current_state(), ctx.registry, request.player_id, request.outcome
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"agenda:decide:{request.player_id}")


@router.post("/rider", response_model=StateEnvelope)
async def post_rider(
    actor: ActorId,
    request: AgendaRiderRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Gracz z kilkoma udanymi riderami wybiera, który rozstrzyga się następny (po jednym naraz)."""
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Choose rider order"
    )
    try:
        new_state = agenda_phase.choose_rider(
            ctx.service.current_state(), ctx.registry, request.player_id, request.card
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, f"agenda:rider:{request.player_id}")


@router.post("/confirm", response_model=StateEnvelope)
async def post_confirm(
    actor: ActorId,
    request: TurnActionRequest | None = None, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Mówca rozstrzyga wynik czekający w kroku COUNTED (po oknie na karty reakcji)."""
    actor_rules.check(
        ctx.service.current_state(),
        actor,
        request.player_id if request else None,
        actor_rules.speaker,
        "Confirm outcome",
    )
    state = ctx.service.current_state()
    try:
        new_state = agenda_phase.confirm_outcome(state, ctx.registry, _speaker_of(request, state))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, "agenda:confirm")


@router.post("/discard", response_model=StateEnvelope)
async def post_discard(
    actor: ActorId,
    request: TurnActionRequest | None = None, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Mówca odrzuca agendę bez możliwych wyników i ujawnia następną."""
    actor_rules.check(
        ctx.service.current_state(),
        actor,
        request.player_id if request else None,
        actor_rules.speaker,
        "Discard agenda",
    )
    state = ctx.service.current_state()
    try:
        new_state = agenda_phase.discard_unresolvable(
            state, ctx.registry, _speaker_of(request, state)
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, "agenda:discard")


@router.post("/continue", response_model=StateEnvelope)
async def post_continue(
    actor: ActorId,
    request: TurnActionRequest | None = None, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Po wyniku: druga agenda albo (po drugiej) odświeżenie planet i koniec głosowań."""
    actor_rules.check(
        ctx.service.current_state(),
        actor,
        request.player_id if request else None,
        actor_rules.speaker,
        "Continue agenda",
    )
    state = ctx.service.current_state()
    try:
        new_state = agenda_phase.continue_agenda(
            state, ctx.registry, _speaker_of(request, state)
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(ctx, new_state, "agenda:continue")


@router.post("/law-token/spend", response_model=StateEnvelope)
async def post_law_token_spend(
    actor: ActorId,
    request: LawTokenSpendRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """PAX Absol law spend (T-0125): discard a control token, or pay Nexus' influence.

    "At any time" clauses (Enforced Travel Ban, Nexus Sovereignty) and the tactical-action token
    of Articles of War have no engine window of their own, so the player (and the bot) uses this
    route; the card-specific legality lives in ``core.law_tokens``.
    """
    actor_rules.check(
        ctx.service.current_state(), actor, request.player_id, None, "Spend a law token"
    )
    state = ctx.service.current_state().clone()
    try:
        state = law_tokens.spend_law(
            state,
            request.player_id,
            request.law,
            {"planets": list(request.planets), "trade_goods": request.trade_goods},
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(
        ctx, state, f"agenda:law-token:{request.player_id}:{request.law}"
    )
