"""Greedy: one-step lookahead over the legal candidates (RULES.md 65.2-65.3, 65.6).

This is the reference "thinking" algorithm and the template for later ones. It is deliberately
short. The shape of every algorithm behind ``compute.decide`` is the same:

1. READ THE OBSERVATION. ``request.observation`` is everything this seat may see (65.2): the
   strict projection plus its own prompts. Hidden opponent cards are sampled with
   ``simulate.determinize`` - the algorithm never receives the true state.
2. KNOW THE CANDIDATES. ``request.legal`` is the generator's move list, best-safe-first: index
   0 is always the safe default (pass / end step / decline, 65.4). A candidate is one ``Action``.
3. READ THE PARAMETERS. ``engine_config.json`` -> ``bot.algorithm_params.greedy`` holds the
   weights and the two loop sizes; the arena passes ``label=greedy:key=value`` overrides in
   ``request.params``. Only single keys are overridden, and no number lives in this file.
4. RESPECT THE BUDGET. ``context.budget`` is an iteration limit and/or a soft deadline. Each
   candidate costs one iteration; when it is spent we return the best order so far (anytime) -
   no fallback flag, just an order built from the candidates that were actually evaluated.
5. SIMULATE ONE MOVE on a private copy with the same engine the server commits, then evaluate
   with ``evaluate.evaluate`` (own value minus the best rival). A pure one-step value sees
   nothing of a multi-step action, so a short own continuation plays the rest of the action
   first (see ``_lookahead``). With several determinized samples the candidate's value is their
   MEAN (not their maximum), so a lucky sample cannot carry it.
6. RETURN THE ORDER. ``DecisionResult.order`` = candidate indices, best first. Ties keep the
   generator's order, so the safe default stays in front and the bot never loops on free moves.
7. EXPLORE MODE. ``explore`` (probability 0..1, default 0) moves one random-kind accepted,
   non-ending candidate to the front of the order after scoring: the bot as an app tester reaches
   components the evaluation cannot see (RULES.md 65.8). With ``explore`` 0 or absent the order and
   the RNG draws are unchanged.
8. NOVELTY MODE. ``novelty`` (probability 0..1, default 0) runs before explore when the caller
   passes ``params["seen"]``: among accepted, non-ending candidates whose signature
   (``signature.action_signature``) is not in ``seen``, the rarest kind is picked (ties by kind
   name), then one candidate of it with the seeded RNG, and moved to the front with probability
   ``novelty``. When novelty moved something, explore does not draw. With ``novelty`` 0 or absent
   there is no extra RNG draw and the order is unchanged.

The file is meant to be copied: change ``_lookahead`` / ``evaluate`` and keep the rest.

FIRST THING TO IMPROVE IN A COPY: with a small budget (or a long candidate list) the GENERATOR'S
order decides which candidates are looked at first, and the tail may stay untried. A stronger
algorithm orders or prunes the candidates (a cheap pre-score) BEFORE spending the budget; the
loop below keeps the generator's order only so the safe default is always first.
"""

from __future__ import annotations

from collections.abc import Sequence
from random import Random

from src.core.actor import ActorError
from src.core.game_state import GameState
from src.engine import evaluate, simulate
from src.engine.actions import Action
from src.engine.compute import (
    DecisionContext,
    DecisionRequest,
    DecisionResult,
    register_algorithm,
)
from src.engine.legal import legal_actions
from src.engine.observation import Observation, observe
from src.engine.signature import action_signature

NAME = "greedy"
"""Algorithm name in ``request.algorithm`` / ``--bots`` / ``engine_config.json``."""

_ENDING = frozenset({"tactical_end", "turn_pass", "turn_end"})
"""Candidates that end the whole action or turn - the continuation avoids them while it can."""

_SKIP_STEP = frozenset({"tactical_next", "invasion_next", "production_skip"})
"""Candidates that leave the current step undone; the continuation prefers the ones that act."""


@register_algorithm(NAME)
def greedy(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """Order ``request.legal`` by the value of its short continuation; best first."""
    settings = {
        **context.engine.registry.engine_config.bot.algorithm_params.get(NAME, {}),
        **request.params,
    }
    weights = evaluate.weights_from(settings)
    samples = max(1, int(settings.get("samples", 1)))
    continuation = max(0, int(settings.get("continuation", 0)))
    explore = min(1.0, max(0.0, float(settings.get("explore", 0.0))))
    novelty = min(1.0, max(0.0, float(settings.get("novelty", 0.0))))
    raw_seen = request.params.get("seen")
    seen: frozenset[str] | None = (
        frozenset(str(item) for item in raw_seen) if raw_seen is not None else None
    )
    player_id = request.observation.player_id

    table = simulate.Table(
        state=simulate.determinize(request.observation, context.engine, context.rng),
        grid=context.engine.grid,
        registry=context.engine.registry,
        now=request.observation.now,
    )
    completed: list[dict[int, float]] = []
    partial: dict[int, float] | None = None
    iterations = 0
    stopped = False
    for sample in range(samples):
        if sample:  # another fair sample of the hidden cards, a fresh evaluation
            table.state = simulate.determinize(request.observation, context.engine, context.rng)
        current: dict[int, float] = {}
        for index, action in enumerate(request.legal):
            if context.budget.expired:
                stopped = True
                break
            current[index] = _lookahead(
                table, action, player_id, weights, continuation, context.rng
            )
            iterations += 1
            if not context.budget.spend():
                stopped = True
                break  # budget spent: the order below is the best result so far
        if len(current) == len(request.legal):
            completed.append(current)
        elif partial is None:
            partial = current  # a sample cut short by the budget
        if stopped:
            break
    # A candidate's value is the MEAN over the complete samples it was accepted in: a lucky
    # sample (the best hidden cards and dice) must not lift it above a solid one. If not even
    # one sample finished, the best order so far is the one partial sample gave us.
    samples_used = completed or ([partial] if partial is not None else [])
    scores, rejected, untried = _aggregate(samples_used, len(request.legal))
    order = _order(scores, rejected, untried)
    moved = False
    if novelty > 0.0 and seen is not None and context.rng.random() < novelty:
        order, moved = _novelty_first(
            request.legal, scores, order, seen, request.observation, context.rng
        )
    if explore > 0.0 and not moved and context.rng.random() < explore:
        order = _explore_first(request.legal, scores, order, context.rng)
    return DecisionResult(
        order=order,
        algorithm=NAME,
        state_seq=request.state_seq,
        iterations=iterations,
    )


def _lookahead(
    table: simulate.Table,
    action: Action,
    player_id: str,
    weights: dict[str, float],
    continuation: int,
    rng: Random,
) -> float:
    """Value after ``action`` and a short continuation of the same action; ``-inf`` = rejected.

    A single move rarely changes the position (activation -> movement -> invasion -> production
    is one action, and the planet is gained only at the end). After the candidate we play our own
    seat's moves until the action ends or ``continuation`` moves are used: keep the generator's
    default/ending candidates out, and among the acting ones take a seeded random pick - a tiny
    playout, not a second search. The evaluation then sees the finished action.
    """
    copy = simulate.Table(
        state=table.state.clone(), grid=table.grid, registry=table.registry, now=table.now
    )
    try:
        copy.apply(action)
    except (ValueError, ActorError):
        return float("-inf")  # the rules rejected this candidate: sort it last
    for _ in range(continuation):
        if not _in_own_action(copy.state, player_id):
            break
        candidates = legal_actions(observe(copy.state, copy.context(), player_id), copy.context())
        if not candidates:
            break
        try:
            copy.apply(_continuation_pick(candidates, rng))
        except (ValueError, ActorError):
            break  # a playout move the rules refuse ends the continuation here
    return evaluate.evaluate(copy.state, copy.context(), player_id, weights)


def _in_own_action(state: GameState, player_id: str) -> bool:
    """Whether the player is inside a multi-step action of their own (so it is worth playing on)."""
    return state.active_player_id == player_id and (
        state.tactical_step is not None
        or state.pending_strategy is not None
        or state.invasion is not None
        or state.active_combat is not None
        or state.exploration is not None
    )


def _continuation_pick(candidates: list[Action], rng: Random) -> Action:
    """A seeded pick among the candidates that act, else the first way to advance the step."""
    acting = [
        action
        for action in candidates
        if action.kind not in _ENDING and action.kind not in _SKIP_STEP
    ]
    if not acting:
        acting = [action for action in candidates if action.kind not in _ENDING] or candidates
    return rng.choice(acting)


def _aggregate(
    samples: list[dict[int, float]], count: int
) -> tuple[dict[int, float], list[int], list[int]]:
    """``(mean value, rejected, untried)`` from the samples that are compared.

    A candidate rejected in one sample but accepted in another keeps the mean of its ACCEPTED
    values; rejected in every compared sample = last. ``untried`` = the budget never reached it.
    """
    totals: dict[int, float] = {}
    counts: dict[int, int] = {}
    seen: set[int] = set()
    for sample in samples:
        for index, value in sample.items():
            seen.add(index)
            if value == float("-inf"):
                continue
            totals[index] = totals.get(index, 0.0) + value
            counts[index] = counts.get(index, 0) + 1
    scores = {index: totals[index] / counts[index] for index in totals}
    rejected = sorted(seen - scores.keys())
    untried = [index for index in range(count) if index not in seen]
    return scores, rejected, untried


def _order(
    scores: dict[int, float], rejected: list[int], untried: list[int]
) -> tuple[int, ...]:
    """Candidate indices: best mean first, ties in generator order, untried, then rejected."""
    best_first = sorted(scores, key=lambda index: (-scores[index], index))
    return tuple([*best_first, *untried, *rejected])


def _novelty_first(
    legal: Sequence[Action],
    scores: dict[int, float],
    order: tuple[int, ...],
    seen: frozenset[str],
    observation: Observation,
    rng: Random,
) -> tuple[tuple[int, ...], bool]:
    """Move one accepted, non-ending candidate whose signature is unseen to the front.

    The rarest kind among the unseen pool wins (ties by kind name, deterministic); one
    candidate of that kind is picked with the seeded RNG. Returns the order unchanged and
    ``False`` when every accepted non-ending candidate was seen.
    """
    pool = [
        index
        for index in sorted(scores)
        if legal[index].kind not in _ENDING
        and action_signature(legal[index], observation) not in seen
    ]
    if not pool:
        return order, False
    by_kind: dict[str, list[int]] = {}
    for index in pool:
        by_kind.setdefault(legal[index].kind, []).append(index)
    rarest = min(by_kind, key=lambda kind: (len(by_kind[kind]), kind))
    chosen = rng.choice(by_kind[rarest])
    return (chosen, *(index for index in order if index != chosen)), True


def _explore_first(
    legal: Sequence[Action],
    scores: dict[int, float],
    order: tuple[int, ...],
    rng: Random,
) -> tuple[int, ...]:
    """Move one random-kind accepted, non-ending candidate to the front (explore mode)."""
    accepted = sorted(scores)
    pool = [index for index in accepted if legal[index].kind not in _ENDING] or accepted
    if not pool:
        return order
    by_kind: dict[str, list[int]] = {}
    for index in pool:
        by_kind.setdefault(legal[index].kind, []).append(index)
    chosen = rng.choice(by_kind[rng.choice(sorted(by_kind))])
    return (chosen, *(index for index in order if index != chosen))


__all__ = ["NAME", "greedy"]
