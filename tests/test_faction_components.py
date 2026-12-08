"""Central component costs (``core.faction_components.pay_cost``) - T-0199 review.

A technology paid through ``pay_cost`` is announced by ``core/exhaust`` only: the payer must not
fire a second, bare ``COMPONENT_EXHAUSTED`` for the same card. Other component kinds (leaders) keep
their own single emission, with the caller's context.
"""

from __future__ import annotations

from typing import Any

from src.core import faction_components, rules_hooks
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, PlayerState
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import SOURCE_LEADER, SOURCE_TECHNOLOGY, HookSource, temporary_hooks

TCS = "tcs"  # Nomad Temporal Command Suite: "you may exhaust this card"
SOL_AGENT = "solagent"  # a leader whose usage cost is exhausting it


def _state(
    registry: StaticDataRegistry, technologies: list[str], faction: str = "nomad"
) -> GameState:
    del registry
    return GameState(
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction=faction, technologies=technologies
            )
        }
    )


def _count_emissions(
    state: GameState,
    source: HookSource,
    action: Any,
) -> list[dict[str, Any]]:
    """Run ``action`` with one counting listener and return the contexts it saw."""
    seen: list[dict[str, Any]] = []

    with temporary_hooks():

        @rules_hooks.on_event(GameEvent.COMPONENT_EXHAUSTED, Moment.AFTER, source)
        def _count(state: GameState, player_id: str, ctx: Any) -> None:
            del state, player_id
            seen.append(dict(ctx))

        action()

    return seen


def test_technology_pay_cost_emits_one_exhaustion(
    registry: StaticDataRegistry,
) -> None:
    """T-0199 review: ``exhaust_technology`` announces it, so ``pay_cost`` adds no second event."""
    state = _state(registry, [TCS])
    seen = _count_emissions(
        state,
        HookSource(SOURCE_TECHNOLOGY, TCS),
        lambda: faction_components.pay_cost(
            state, registry, "p1", faction_components.TECHNOLOGY, TCS
        ),
    )
    assert len(seen) == 1, seen
    assert seen[0]["component"] == f"technologies:{TCS}"
    assert seen[0]["kind"] == "technology"
    assert seen[0]["card"] == TCS
    assert state.players["p1"].exhausted_technologies == [TCS]


def test_leader_pay_cost_still_emits_its_own_event(
    registry: StaticDataRegistry,
) -> None:
    """Other kinds are unchanged: one event from ``pay_cost`` with the caller's context."""
    state = _state(registry, [], faction="sol")
    seen = _count_emissions(
        state,
        HookSource(SOURCE_LEADER, SOL_AGENT),
        lambda: faction_components.pay_cost(
            state, registry, "p1", faction_components.LEADER, SOL_AGENT,
            {"target": "p2"},
        ),
    )
    assert len(seen) == 1, seen
    assert seen[0]["component"] == f"leaders:{SOL_AGENT}"
    assert seen[0]["target"] == "p2"
    assert state.players["p1"].leader_states.get(SOL_AGENT) == "exhausted"
