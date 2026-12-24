"""Planner bot (R65 65.11): follows a still-valid plan, else searches by prescore order and
keeps the winner's best accepted sequence as the next plan. Details: R65 65.11."""

from __future__ import annotations

import logging
from typing import Any

from src.core.game_state import GameState
from src.engine import evaluate, prescore, simulate
from src.engine import plan as plan_module
from src.engine.actions import Action
from src.engine.algorithms import greedy as greedy_alg
from src.engine.compute import (
    DecisionContext,
    DecisionRequest,
    DecisionResult,
    register_algorithm,
)

log = logging.getLogger(__name__)

NAME = "planner"
"""Algorithm name in ``request.algorithm`` / ``--bots`` / ``engine_config.json``."""


@register_algorithm(NAME)
def planner(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """Order ``request.legal`` by planned search; follow a still-valid plan for free."""
    player_id = request.observation.player_id
    legal = request.legal
    if not legal:
        return DecisionResult(
            order=(), algorithm=NAME, state_seq=request.state_seq, reason="no legal candidates"
        )

    # 1. A still-valid plan beats every other computation: try it before prescoring.
    void_reason = ""
    plan = plan_module.memory_plan(request.memory, player_id)
    if plan is not None:
        nxt, why = plan_module.next_step(plan, request.observation, legal)
        if nxt is not None:
            index = legal.index(nxt)
            return DecisionResult(
                order=(index, *(i for i in range(len(legal)) if i != index)),
                algorithm=NAME,
                state_seq=request.state_seq,
                iterations=0,
                memory=plan.advance(),
                reason=f"followed plan: {nxt.kind}",
            )
        void_reason = why
    elif request.memory is not None:
        void_reason = "damaged memory"

    settings: dict[str, Any] = {
        # The weights are greedy's, read from the one block that holds them (R65 65.11);
        # planner's own block adds only loop sizes and its key decision kinds.
        **context.engine.registry.engine_config.bot.algorithm_params.get(greedy_alg.NAME, {}),
        **context.engine.registry.engine_config.bot.algorithm_params.get(NAME, {}),
        **request.params,
    }
    prescored = prescore.order(legal, request.observation, context.engine)
    prescore_position = {index: position for position, index in enumerate(prescored)}
    weights = evaluate.weights_from(settings)
    continuation = max(0, int(settings.get("continuation", 0)))
    draw_share = float(settings.get("combat_draw_share", evaluate.DEFAULT_COMBAT_DRAW_SHARE))
    earlier_agenda_share = float(
        settings.get("agenda_earlier_spend_share", evaluate.DEFAULT_AGENDA_EARLIER_SPEND_SHARE)
    )
    odds_cache: dict[tuple[Any, ...], Any] = {}
    unresolved: list[str] = []
    # Best accepted try per candidate: (value, the round's determinized board, the accepted
    # sequence). The board is stored without cloning: ``lookahead`` simulates on a clone
    # per candidate, so the search never mutates ``table.state``; ``_build_plan`` clones it.
    traces: dict[int, tuple[float, GameState, list[Action]]] = {}
    samples_used: list[dict[int, float]] = []
    round_sizes: list[int] = []
    iterations = 0
    alive = list(prescored)
    # With no usable limit (none at all, or a deadline without a clock) there is nothing to
    # spend the repeats on: stop after the first finalist round instead of looping forever.
    unlimited = context.budget.unbounded
    while alive:
        if context.budget.expired:
            break
        table = simulate.Table(
            state=simulate.determinize(request.observation, context.engine, context.rng),
            grid=context.engine.grid,
            registry=context.engine.registry,
            now=request.observation.now,
        )
        current: dict[int, float] = {}
        stopped = False
        for index in alive:
            if context.budget.expired:
                stopped = True
                break
            record: list[Action] = []
            value = greedy_alg.lookahead(
                table,
                legal[index],
                player_id,
                weights,
                continuation,
                context.rng,
                odds_cache,
                draw_share,
                earlier_agenda_share,
                unresolved,
                record,
            )
            if (
                value != float("-inf")
                and record
                and (index not in traces or value > traces[index][0])
            ):
                traces[index] = (value, table.state, record)
            current[index] = value
            iterations += 1
            if not context.budget.spend():
                stopped = True
                break  # budget spent: the order below is the best result so far
        if current:
            samples_used.append(current)
            round_sizes.append(len(alive))
        if stopped or len(alive) <= 1:
            break
        if len(alive) <= 2:
            # Two finalists: keep trying them in turn until the budget is spent.
            if unlimited:
                break
            continue
        scores, _rejected, _untried = greedy_alg.aggregate(samples_used, len(legal))
        ranked = sorted(
            alive,
            key=lambda index: (
                index not in scores,
                -scores.get(index, 0.0),
                prescore_position[index],
            ),
        )
        keep = min(len(alive), max(2, (len(alive) + 1) // 2))
        alive = sorted(ranked[:keep], key=lambda index: prescore_position[index])

    order, best_value, best_rejected, rejected_value = _final_order(
        samples_used, round_sizes, alive, prescored, prescore_position, len(legal)
    )
    memory: Any = None
    reason = ""
    if void_reason:
        reason = f"plan void: {void_reason}; "
    if order:
        best = order[0]
        rejected_note = ""
        if best_rejected is not None:
            rejected_note = (
                f"; best rejected: {legal[best_rejected].kind} (value {rejected_value:.2f})"
            )
        value_text = f"{best_value:.2f}" if best_value is not None else ""
        if best in traces:
            built = _build_plan(player_id, traces[best][1:], context)
            advanced = built.advance() if built is not None else None
            if advanced is not None:
                # The returned move is the plan's first step; what is left is the memory.
                memory = advanced
                reason += f"new plan: {legal[best].kind} (value {value_text}){rejected_note}"
            else:
                # No plan built, or a one-step plan: nothing is left to remember.
                reason += f"no plan: {legal[best].kind} (value {value_text}){rejected_note}"
        else:
            reason += f"no plan: {legal[best].kind}{rejected_note}"
    error: str | None = None
    if unresolved:
        error = f"{len(unresolved)} unresolved agenda play-out(s), first: {unresolved[0]}"
        log.warning("Bot %s: %s", player_id, error)
    return DecisionResult(
        order=order,
        algorithm=NAME,
        state_seq=request.state_seq,
        iterations=iterations,
        error=error,
        memory=memory,
        reason=reason or None,
    )


def _final_order(
    samples_used: list[dict[int, float]],
    round_sizes: list[int],
    finalists: list[int],
    prescored: list[int],
    prescore_position: dict[int, int],
    count: int,
) -> tuple[tuple[int, ...], float | None, int | None, float]:
    """The final try order plus the winner's and best rejected candidate's values (R65 65.11)."""
    if not samples_used:
        return tuple(prescored), None, None, 0.0
    # Finalists are compared on the same completed rounds; an unfinished last round is
    # dropped (round 0 excepted: a budget that dies inside it has nothing else).
    last_complete = len(samples_used[-1]) == round_sizes[-1]
    comparison = samples_used if last_complete or len(samples_used) == 1 else samples_used[:-1]
    comp_scores, _comp_rejected, _comp_untried = greedy_alg.aggregate(comparison, count)
    all_scores, rejected, untried = greedy_alg.aggregate(samples_used, count)
    finalist_set = set(finalists)
    cut = [index for index in range(count) if index not in finalist_set]

    def by_value(indices: list[int], values: dict[int, float]) -> list[int]:
        return sorted(indices, key=lambda i: (-values[i], prescore_position[i]))

    finalist_scored = by_value([i for i in finalists if i in comp_scores], comp_scores)
    finalist_rest = [i for i in prescored if i in finalist_set and i not in comp_scores]
    cut_scored = by_value([i for i in cut if i in all_scores], all_scores)
    cut_untried = [i for i in prescored if i in cut and i in untried]
    cut_rejected = [i for i in prescored if i in cut and i in rejected]
    order = tuple(finalist_scored + finalist_rest + cut_scored + cut_untried + cut_rejected)
    best = order[0]
    best_value: float | None = comp_scores.get(best, all_scores.get(best))
    others = [i for i in all_scores if i != best]
    best_rejected: int | None = None
    rejected_value = 0.0
    if others:
        best_rejected = min(others, key=lambda i: (-all_scores[i], prescore_position[i]))
        rejected_value = all_scores[best_rejected]
    return order, best_value, best_rejected, rejected_value


def _build_plan(
    player_id: str,
    trace: tuple[GameState, list[Action]],
    context: DecisionContext,
) -> plan_module.ActionPlan | None:
    """Replay an accepted sequence once, fingerprinting each step (R65 65.11).

    Stops at the first combat kind, refused replay move, or the finishing limit — so a
    plan still stands under a live deadline; ``None`` when no step replays.
    """
    base_state, moves = trace
    table = simulate.Table(
        state=base_state.clone(),
        grid=context.engine.grid,
        registry=context.engine.registry,
        now=context.engine.now,
    )
    first = moves[0]
    system = (
        getattr(first, "position", None)
        if first.kind == "tactical_activate"
        else base_state.active_system
    )
    steps: list[plan_module.PlanStep] = []
    for move in moves:
        if context.budget.finishing_expired:
            break  # the search already stopped at the soft limit; finishing may run later
        if move.kind in plan_module.COMBAT_DECISION_KINDS:
            break
        before = plan_module.fingerprint(table.state)
        try:
            table.apply(move)
        except Exception:  # noqa: BLE001 - a sequence the replay refuses ends the plan here
            break
        steps.append(plan_module.PlanStep(action=move, before=before))
    if not steps:
        return None
    return plan_module.ActionPlan(
        player_id=player_id,
        round_number=base_state.round_number,
        system=system if isinstance(system, str) else None,
        steps=tuple(steps),
    )
