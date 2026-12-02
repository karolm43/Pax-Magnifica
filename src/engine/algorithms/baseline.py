"""Baseline algorithms: the passive safe move and the seeded random order (RULES.md 65.8)."""

from __future__ import annotations

from src.engine.compute import (
    DecisionContext,
    DecisionRequest,
    DecisionResult,
    register_algorithm,
)


@register_algorithm("first")
def first(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """Passive bot (B1): the generator's safe default move, in generator order."""
    return DecisionResult(
        order=tuple(range(len(request.legal))),
        algorithm="first",
        state_seq=request.state_seq,
        iterations=1,
    )


@register_algorithm("random")
def random_algorithm(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """A random legal candidate (seed from the request) - the arena's reference point."""
    order = list(range(len(request.legal)))
    context.rng.shuffle(order)
    return DecisionResult(
        order=tuple(order),
        algorithm="random",
        state_seq=request.state_seq,
        iterations=1,
    )
