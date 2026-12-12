"""Router ustawień okien reakcji (RULES.md 54.11-54.12): długość i „Quick windows” (host),
„Skip all reactions”, deklaracje pasu i wyciszenia (gracz, prywatne).

Cienkie endpointy nad ``core.reaction_window``. Oba działają także w trakcie okna Sabotage
(middleware hold-play przepuszcza ``/reaction-settings/*``).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from src.api.actor import ActorId, HostOnly
from src.api.commits import commit_state
from src.api.context import AppContext, get_ctx
from src.api.schemas import (
    AutoPassRequest,
    QuickWindowsRequest,
    ReactionJitterRequest,
    ReactionPrefsRequest,
    ReactionWindowRequest,
    StateEnvelope,
)
from src.core import actor as actor_rules
from src.core import bot_seat, card_hold, reaction_prefs, reaction_window
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry

router = APIRouter(prefix="/reaction-settings", tags=["reactions"])


def _engine_recorded_passes(
    state: GameState,
    registry: StaticDataRegistry,
    window: reaction_window.TimedWindow,
    *,
    category: str | None,
    involved: list[str],
) -> list[str]:
    """Recorded passes that are ENGINE auto-passes, by provenance (T-0338 attempt 2).

    The engine's own auto-passers at window open (re-derived with the handler's
    registry: passive bot / skip / pass declaration / AFK / only-involved /
    nothing playable), autonomous bot seats answering through the engine, and
    passes already scheduled in ``auto_pass_at``. A pass a person clicked
    themselves is none of those - it gets NO bluff moment, so a window with only
    manual passes still closes at once on the toggle (RULES.md 54.13).

    The re-derivation runs with ``window.passed`` temporarily CLEARED: playability
    reports a card as unplayable once its owner has answered this window
    ("You already answered this window"), so evaluating with the recorded passes
    in place would misclassify every manual passer as "nothing playable" - i.e.
    as an engine auto-pass. Cleared, it reproduces the at-open evaluation.
    """
    passed = list(window.passed)
    saved = window.passed
    window.passed = []
    try:
        auto = reaction_window.auto_passers(
            state, registry, window.eligible, category=category, involved=involved
        )
    finally:
        window.passed = saved
    engine = set(window.auto_pass_at)
    engine.update(pid for pid in passed if bot_seat.autonomous(state.players.get(pid)))
    engine.update(auto)
    return [pid for pid in passed if pid in engine]


def _schedule_recorded_passes(state: GameState, registry: StaticDataRegistry) -> None:
    """Re-schedule recorded ENGINE passes at their bluff moments (T-0338; MUTATES).

    A window opened while bluffing was off (quick off, or jitter 0) recorded its
    engine auto-passes with no ``auto_pass_at``. When the host enables quick
    windows or raises the jitter mid-window, scheduling ONLY those engine passes
    under the SAME window keys (pause key / ``hold_key``) before ``settle_quick``
    keeps the eventual close at the deterministic bluff moment instead of 0.0 s -
    the offsets depend only on (secret seed, window key, player), never on hand
    contents. Manual passes get no moment (any stale entry for a manual passer
    is dropped), so an all-manual window closes at once on the toggle. While
    bluffing is off (quick disabled mid-window, or the conscious jitter=0
    opt-out) this is a no-op and instant-close semantics are kept.
    """
    if not reaction_window.bluffing(state):
        return
    pause = state.reaction_pause
    if pause is not None and pause.passed:
        engine = _engine_recorded_passes(
            state,
            registry,
            pause,
            category=reaction_prefs.category_of_event(pause.event),
            involved=pause.involved,
        )
        engine_set = set(engine)
        passed_set = set(pause.passed)
        pause.auto_pass_at = {
            pid: moment
            for pid, moment in pause.auto_pass_at.items()
            if pid not in passed_set or pid in engine_set
        }
        reaction_window.schedule_auto_passes(state, pause, engine, pause.key)
    held = state.held_play
    if held is not None and held.passed:
        engine = _engine_recorded_passes(
            state,
            registry,
            held,
            category=reaction_prefs.SABOTAGE,
            involved=held.involved,
        )
        engine_set = set(engine)
        passed_set = set(held.passed)
        held.auto_pass_at = {
            pid: moment
            for pid, moment in held.auto_pass_at.items()
            if pid not in passed_set or pid in engine_set
        }
        reaction_window.schedule_auto_passes(state, held, engine, card_hold.hold_key(held))


@router.post("/window", dependencies=[HostOnly], response_model=StateEnvelope)
async def post_window(
    request: ReactionWindowRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Host ustawia stałą długość okien reakcji w trwającej grze (2–60 s)."""
    try:
        new_state = reaction_window.configure(ctx.service.current_state(), request.seconds)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(
        ctx, new_state, f"reaction-settings:window:{request.seconds}", broadcast_map=False
    )


@router.post("/strategy-window", dependencies=[HostOnly], response_model=StateEnvelope)
async def post_strategy_window(
    request: ReactionWindowRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Host sets the shorter pause after a strategy card is announced (2–60 s)."""
    try:
        new_state = reaction_window.configure_strategy(
            ctx.service.current_state(), request.seconds
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(
        ctx,
        new_state,
        f"reaction-settings:strategy-window:{request.seconds}",
        broadcast_map=False,
    )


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
        new_state = reaction_window.settle_quick(new_state, ctx.registry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # Etykieta bez nazwy gracza i bez stanu: ustawienie jest prywatne (feed go nie pokazuje).
    return await commit_state(ctx, new_state, "reaction-settings:auto-pass", broadcast_map=False)


@router.post("/quick", dependencies=[HostOnly], response_model=StateEnvelope)
async def post_quick(
    request: QuickWindowsRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Host włącza/wyłącza „Quick windows”: okno kończy się, gdy wszyscy spasowali (54.12)."""
    new_state = reaction_window.configure_quick(ctx.service.current_state(), request.enabled)
    _schedule_recorded_passes(new_state, ctx.registry)
    new_state = reaction_window.settle_quick(new_state, ctx.registry)
    return await commit_state(
        ctx, new_state, f"reaction-settings:quick:{int(request.enabled)}",
        broadcast_map=False,
    )


@router.post("/jitter", dependencies=[HostOnly], response_model=StateEnvelope)
async def post_jitter(
    request: ReactionJitterRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Host ustawia „bluff jitter”: przy „Quick windows” okno bez reakcji zamyka się po 1-2 s."""
    try:
        new_state = reaction_window.configure_jitter(ctx.service.current_state(), request.seconds)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _schedule_recorded_passes(new_state, ctx.registry)
    new_state = reaction_window.settle_quick(new_state, ctx.registry)
    return await commit_state(ctx, new_state, "reaction-settings:jitter", broadcast_map=False)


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
        new_state = reaction_window.settle_quick(new_state, ctx.registry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # Etykieta bez nazwy gracza i bez treści: ustawienie jest prywatne (feed go nie pokazuje).
    return await commit_state(ctx, new_state, "reaction-settings:prefs", broadcast_map=False)

