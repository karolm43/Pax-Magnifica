"""Promise cards and chat proposals (RULES.md 47.9) - thin layer over ``core.promises`` and
``core.proposals``.

Step labels carry only the two players and the word ``private``: ``/history`` and the Activity
feed have no viewer. A proposal and its chat message are stored in one transaction.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from fastapi import APIRouter, Depends, HTTPException

from src.api.actor import ActorId
from src.api.commits import commit_state, commit_steps
from src.api.context import AppContext, get_ctx
from src.api.routers.chat import CHAT_META_KEY, chat_log
from src.api.schemas import (
    PromiseCloseRequest,
    PromiseGiveRequest,
    PromiseRequest,
    ProposalAnswerRequest,
    ProposalChangeRequest,
    ProposalCreateRequest,
    ProposalSideRequest,
    StateEnvelope,
)
from src.core import actor as actor_rules
from src.core import chat, promises, proposals, settle_labels
from src.core.game_state import GameState, Promise, PromiseTerms, ProposalSide

router = APIRouter()


def _apply(step: Callable[[], GameState]) -> GameState:
    try:
        return step()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _promise(state: GameState, promise_id: int) -> Promise:
    promise = promises.find(state, promise_id)
    assert promise is not None  # the step before accepted this number
    return promise


@router.post("/promises/give", response_model=StateEnvelope)
async def post_give_promise(
    actor: ActorId, request: PromiseGiveRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """A player gives another player a promise (text and / or debt tokens)."""
    state = ctx.service.current_state()
    actor_rules.check(state, actor, request.giver_id, None, "Give a promise")
    terms = PromiseTerms(text=request.text, tg=request.tg, commodities=request.commodities)
    new_state = _apply(
        lambda: promises.give(
            state, request.giver_id, request.holder_id, terms, private=request.private
        )
    )
    label = settle_labels.deal_step(
        "promise", "give", request.giver_id, request.holder_id, private=request.private
    )
    return await commit_state(ctx, new_state, label, broadcast_map=False)


@router.post("/promises/close", response_model=StateEnvelope)
async def post_close_promise(
    actor: ActorId, request: PromiseCloseRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """The holder marks a promise kept (its debt tokens go back) or broken."""
    state = ctx.service.current_state()
    actor_rules.check(state, actor, request.holder_id, None, "End a promise")
    new_state = _apply(
        lambda: promises.close(state, request.holder_id, request.promise_id, request.result)
    )
    promise = _promise(new_state, request.promise_id)
    label = settle_labels.deal_step(
        "promise", request.result, promise.holder, promise.giver, private=promise.private
    )
    return await commit_state(ctx, new_state, label, broadcast_map=False)


@router.post("/promises/reveal", response_model=StateEnvelope)
async def post_reveal_promise(
    actor: ActorId, request: PromiseRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """The holder shows the text of a broken private promise to the table."""
    state = ctx.service.current_state()
    actor_rules.check(state, actor, request.holder_id, None, "Show a promise")
    new_state = _apply(lambda: promises.reveal(state, request.holder_id, request.promise_id))
    promise = _promise(new_state, request.promise_id)
    label = settle_labels.deal_step(
        "promise", "reveal", promise.holder, promise.giver, private=False
    )
    return await commit_state(ctx, new_state, label, broadcast_map=False)


def _side(request: ProposalSideRequest) -> ProposalSide:
    return ProposalSide(components=request.components.model_dump(), promises=request.promises)


async def _store_proposal(
    ctx: AppContext, new_state: GameState, log: chat.ChatLog, proposal_id: int, verb: str
) -> StateEnvelope:
    """Stores the proposal and its chat message together, then sends both signals."""
    proposal = proposals.find(new_state, proposal_id)
    assert proposal is not None
    author, recipient = proposal.author, proposal.recipient
    if proposal.state == "open":
        label = settle_labels.deal_step(
            "proposal", verb, author, recipient, private=proposal.private
        )
    else:  # a bot answered at once: the step is its answer
        answer = "agree" if proposal.state == "agreed" else "decline"
        label = settle_labels.deal_step(
            "proposal", answer, recipient, author, private=proposal.private
        )
    # The message gets the proposal's number, also when the state is ahead of the chat.
    log = chat.append_entry(
        replace(log, high_water=proposal_id - 1),
        sender=author, text="Proposal", at=ctx.service.now(), kind=chat.PROPOSAL,
        to=recipient if proposal.private else None, params=proposals.chat_params(proposal),
    )
    proposals.forget_old(new_state, log.messages[0].seq)
    envelope = await commit_steps(
        ctx, [(new_state, label)], meta={CHAT_META_KEY: log.to_json()}, broadcast_map=False
    )
    await ctx.service.broadcast_message({"type": "chat", "seq": log.last_seq})
    return envelope


@router.post("/proposals/create", response_model=StateEnvelope)
async def post_create_proposal(
    actor: ActorId, request: ProposalCreateRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """A player proposes a deal in the chat."""
    state = ctx.service.current_state()
    actor_rules.check(state, actor, request.player_id, None, "Propose a deal")
    log = chat_log(ctx)
    new_id = proposals.next_id(state, log.last_seq)
    new_state = _apply(
        lambda: proposals.create(
            state, ctx.current_grid, new_id, request.player_id, request.recipient_id,
            _side(request.give), _side(request.get), private=request.private,
        )
    )
    return await _store_proposal(ctx, new_state, log, new_id, "create")


@router.post("/proposals/change", response_model=StateEnvelope)
async def post_change_proposal(
    actor: ActorId, request: ProposalChangeRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """The recipient answers with a counter-proposal."""
    state = ctx.service.current_state()
    actor_rules.check(state, actor, request.player_id, None, "Change a proposal")
    log = chat_log(ctx)
    new_id = proposals.next_id(state, log.last_seq)
    new_state = _apply(
        lambda: proposals.change(
            state, ctx.current_grid, request.player_id, request.proposal_id, new_id,
            _side(request.give), _side(request.get), private=request.private,
        )
    )
    return await _store_proposal(ctx, new_state, log, new_id, "change")


async def _answer(
    ctx: AppContext, request: ProposalAnswerRequest, new_state: GameState, verb: str
) -> StateEnvelope:
    proposal = proposals.find(new_state, request.proposal_id)
    assert proposal is not None
    me = request.player_id
    other = proposal.author if me == proposal.recipient else proposal.recipient
    label = settle_labels.deal_step("proposal", verb, me, other, private=proposal.private)
    return await commit_state(ctx, new_state, label, broadcast_map=False)


@router.post("/proposals/agree", response_model=StateEnvelope)
async def post_agree_proposal(
    actor: ActorId, request: ProposalAnswerRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """The recipient agrees: promises and one filled-in table, or nothing at all."""
    state = ctx.service.current_state()
    actor_rules.check(state, actor, request.player_id, None, "Answer a proposal")
    new_state = _apply(
        lambda: proposals.agree(state, ctx.current_grid, request.player_id, request.proposal_id)
    )
    return await _answer(ctx, request, new_state, "agree")


@router.post("/proposals/decline", response_model=StateEnvelope)
async def post_decline_proposal(
    actor: ActorId, request: ProposalAnswerRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """The recipient refuses, or the author takes the proposal back."""
    state = ctx.service.current_state()
    actor_rules.check(state, actor, request.player_id, None, "Answer a proposal")
    new_state = _apply(
        lambda: proposals.decline(state, request.player_id, request.proposal_id)
    )
    return await _answer(ctx, request, new_state, "decline")
