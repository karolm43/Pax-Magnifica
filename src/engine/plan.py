"""The plan of one own action (R65 65.11): the opaque per-seat memory ``planner`` carries
between decisions. Details: R65 65.11."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from src.core.game_state import GameState
from src.engine.actions import Action
from src.engine.observation import Observation

Fingerprint = tuple[Any, ...]
"""What the board must look like before a planned step (plain picklable values only)."""

COMBAT_DECISION_KINDS = frozenset(
    {
        "battle_afb",
        "battle_announce_retreat",
        "battle_assign",
        "battle_close",
        "battle_retreat",
        "battle_roll",
        "battle_start",
        "capacity_resolve",
        "fleet_pool_resolve",
        "invasion_bombard",
        "invasion_bombard_assign",
        "invasion_custodians",
        "invasion_defense_assign",
        "invasion_defense_fire",
        "invasion_defense_pass",
        "space_cannon_assign",
        "space_cannon_fire",
        "space_cannon_pass",
    }
)
"""Combat kinds decided afresh at every decision (R65 65.11); a test guards the partition
against ``COMBAT_PLANNABLE_KINDS`` over every emitted combat kind."""

COMBAT_PLANNABLE_KINDS = frozenset({"invasion_begin", "invasion_commit", "invasion_next"})
"""The deterministic invasion steps a plan may carry (R65 65.11)."""


def fingerprint(state: GameState) -> Fingerprint:
    """The board signature a planned step expects, from public state only (R65 65.11)."""
    system = state.systems.get(state.active_system) if state.active_system else None
    invasion = state.invasion
    combat = state.active_combat
    exploration = state.exploration
    current = exploration.current if exploration is not None else None
    pause = state.reaction_pause
    held = state.held_play
    return (
        state.round_number,
        state.phase.value,
        state.active_player_id,
        state.active_system,
        state.tactical_step.value if state.tactical_step is not None else None,
        state.pending_window.window_type.value if state.pending_window is not None else None,
        state.pending_strategy.step if state.pending_strategy is not None else None,
        # An open reaction pause / hold-play voids the plan. Only public, clock-free fields:
        # times differ between the simulation and the real commit, and the passed lists are
        # redacted per viewer in a projection (the simulation's copy is not).
        (pause.key, pause.event, pause.moment, tuple(pause.eligible)) if pause else None,
        (held.player_id, held.card_id, tuple(held.eligible), held.is_action) if held else None,
        (invasion.position, invasion.phase.value, invasion.attacker) if invasion else None,
        (
            combat.kind,
            combat.position,
            combat.planet,
            combat.step.value,
            combat.round,
            tuple(sorted(combat.pending_hits.items())),
        )
        if combat is not None
        else None,
        # The revealed exploration card itself (not only its planet): another drawn card
        # means the simulated dice/deck outcome did not happen in the real game.
        (current.planet, current.deck, current.card_id, tuple(current.candidates))
        if current is not None
        else None,
        system.model_dump(mode="json") if system is not None else None,
    )


@dataclass(frozen=True)
class PlanStep:
    """One planned move and the board fingerprint that must hold before it."""

    action: Action
    before: Fingerprint


@dataclass(frozen=True)
class ActionPlan:
    """The remaining plan of one own action: anchor + steps still to play (R65 65.11)."""

    player_id: str
    round_number: int
    system: str | None
    """The activated system this plan belongs to (``None`` outside a tactical action)."""
    steps: tuple[PlanStep, ...]

    def advance(self) -> ActionPlan | None:
        """The plan after its next step is played; ``None`` when nothing is left."""
        if len(self.steps) <= 1:
            return None
        return ActionPlan(
            player_id=self.player_id,
            round_number=self.round_number,
            system=self.system,
            steps=self.steps[1:],
        )


def memory_plan(memory: Any, player_id: str) -> ActionPlan | None:
    """The plan inside an opaque memory value, or ``None`` for an empty/damaged one (R65 65.11)."""
    if not isinstance(memory, ActionPlan):
        return None
    try:
        if memory.player_id != player_id or not isinstance(memory.steps, tuple):
            return None
        if not memory.steps:
            return None
        for step in memory.steps:
            if not isinstance(step, PlanStep) or not isinstance(step.action, BaseModel):
                return None
            if not isinstance(step.before, tuple):
                return None
            if not isinstance(getattr(step.action, "kind", None), str):
                return None
    except Exception:  # noqa: BLE001 - any damaged shape means "no plan, plan again"
        return None
    return memory


def next_step(
    plan: ActionPlan, observation: Observation, legal: tuple[Action, ...]
) -> tuple[Action | None, str]:
    """The plan's next move among ``legal``, or ``(None, why)`` when the plan is void."""
    view = observation.view
    if plan.round_number != view.round_number:
        return None, "another round"
    if plan.player_id != observation.player_id:
        return None, "another seat"
    if (
        plan.system is not None
        and view.active_system is not None
        and view.active_system != plan.system
    ):
        return None, "another system is active"
    step = plan.steps[0]
    if step.action.kind in COMBAT_DECISION_KINDS:
        return None, "a combat decision is made afresh"
    if fingerprint(view) != step.before:
        return None, "the board changed"
    if step.action not in legal:
        return None, "the planned move is no longer legal"
    return step.action, ""
