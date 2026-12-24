"""The plan of one own action (T-0897 step 3, R65 65.11): anchor, fingerprint, void rules."""

from __future__ import annotations

import pickle
import random

from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    ExplorationState,
    ExploreCurrent,
    GameState,
    HeldPlay,
    Phase,
    ReactionPause,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine import actions_tactical as act_t
from src.engine import simulate
from src.engine.action_base import EngineContext
from src.engine.actions import Action
from src.engine.legal import legal_actions
from src.engine.observation import observe
from src.engine.plan import (
    COMBAT_DECISION_KINDS,
    COMBAT_PLANNABLE_KINDS,
    ActionPlan,
    PlanStep,
    fingerprint,
    memory_plan,
    next_step,
)
from tests.engine.test_greedy import NOW, _action_fixture


def _movement_state() -> tuple[GameState, HexGrid, StaticDataRegistry, str, str]:
    """The fixture at the movement step: p1 activated the target system, ships at home."""
    state, grid, registry, target, planet = _action_fixture()
    if "p1" not in state.systems[target].command_tokens:
        state.systems[target].command_tokens.append("p1")
    state.active_system = target
    state.tactical_step = TacticalStep.MOVEMENT
    return state, grid, registry, target, planet


def _plan_for(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, pid: str = "p1"
) -> tuple[EngineContext, tuple[Action, ...], Action, ActionPlan]:
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    legal = tuple(legal_actions(observe(state, ctx, pid), ctx))
    move = next(a for a in legal if a.kind == "tactical_move")
    plan = ActionPlan(
        player_id=pid,
        round_number=state.round_number,
        system=state.active_system,
        steps=(PlanStep(action=move, before=fingerprint(state)),),
    )
    return ctx, legal, move, plan


def test_next_step_is_the_planned_move_when_the_board_matches() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    ctx, legal, move, plan = _plan_for(state, grid, registry)

    nxt, why = next_step(plan, observe(state, ctx, "p1"), legal)

    assert why == ""
    assert nxt == move


def test_a_new_enemy_unit_in_the_system_voids_the_plan() -> None:
    state, grid, registry, target, _planet = _movement_state()
    ctx, legal, _move, plan = _plan_for(state, grid, registry)
    state.systems[target].space_units["p2"] = {"destroyer": 1}  # appeared after planning

    nxt, why = next_step(plan, observe(state, ctx, "p1"), legal)

    assert nxt is None
    assert why == "the board changed"


def test_an_undo_voids_the_plan() -> None:
    """The board before the planned step (after an Undo) is not the fingerprinted board."""
    state, grid, registry, target, _planet = _movement_state()
    ctx, legal, _move, plan = _plan_for(state, grid, registry)
    undone = state.clone()
    undone.active_system = None
    undone.tactical_step = None
    undone.systems[target].command_tokens = [
        token for token in undone.systems[target].command_tokens if token != "p1"
    ]

    nxt, why = next_step(plan, observe(undone, ctx, "p1"), legal)

    assert nxt is None
    assert why == "the board changed"


def test_a_planned_move_that_is_no_longer_legal_voids_the_plan() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    ctx, legal, move, plan = _plan_for(state, grid, registry)
    without_move = tuple(a for a in legal if a != move)

    nxt, why = next_step(plan, observe(state, ctx, "p1"), without_move)

    assert nxt is None
    assert why == "the planned move is no longer legal"


def test_another_round_seat_or_system_voids_the_plan() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    ctx, legal, _move, plan = _plan_for(state, grid, registry)
    observation = observe(state, ctx, "p1")

    other_round = ActionPlan(
        player_id=plan.player_id,
        round_number=plan.round_number + 1,
        system=plan.system,
        steps=plan.steps,
    )
    assert next_step(other_round, observation, legal) == (None, "another round")

    other_seat = ActionPlan(
        player_id="p2",
        round_number=plan.round_number,
        system=plan.system,
        steps=plan.steps,
    )
    assert next_step(other_seat, observation, legal) == (None, "another seat")

    other_system = ActionPlan(
        player_id=plan.player_id,
        round_number=plan.round_number,
        system="999",
        steps=plan.steps,
    )
    assert next_step(other_system, observation, legal) == (None, "another system is active")


def test_a_combat_decision_is_never_taken_from_a_plan() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    roll = act_t.BattleRoll(player_id="p1")
    plan = ActionPlan(
        player_id="p1",
        round_number=state.round_number,
        system=state.active_system,
        steps=(PlanStep(action=roll, before=fingerprint(state)),),
    )

    nxt, why = next_step(plan, observe(state, ctx, "p1"), (roll,))

    assert nxt is None
    assert why == "a combat decision is made afresh"


def test_empty_and_damaged_memories_are_no_plan() -> None:
    assert memory_plan(None, "p1") is None
    assert memory_plan("junk", "p1") is None
    assert memory_plan({"steps": []}, "p1") is None
    assert memory_plan(ActionPlan("p1", 2, None, ()), "p1") is None
    assert memory_plan(ActionPlan("p2", 2, None, (object(),)), "p1") is None  # type: ignore[arg-type]


def test_advance_consumes_the_next_step() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    _ctx, _legal, move, _plan = _plan_for(state, grid, registry)
    step = PlanStep(action=move, before=fingerprint(state))
    plan = ActionPlan("p1", state.round_number, state.active_system, (step, step))

    assert plan.advance() is not None
    assert plan.advance().steps == (step,)  # type: ignore[union-attr]
    assert ActionPlan("p1", 2, None, (step,)).advance() is None


def test_the_fingerprint_ignores_hidden_cards() -> None:
    """The fingerprint of a determinized full state equals the projection's: hands, decks
    and the simulation seed are filled by determinization, so a fingerprint that read any
    of them would void every plan the planner builds (sim board != real view)."""
    state, grid, registry, _target, _planet = _movement_state()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    determinized = simulate.determinize(observation, ctx, random.Random(7))

    assert determinized.rng_seed != observation.view.rng_seed  # the filled seed really differs
    assert fingerprint(determinized) == fingerprint(observation.view)


def test_a_plan_is_picklable_for_the_worker_process() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    _ctx, _legal, _move, plan = _plan_for(state, grid, registry)

    restored = pickle.loads(pickle.dumps(plan))

    assert restored == plan


def test_phase_is_part_of_the_fingerprint() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    before = fingerprint(state)
    state.phase = Phase.STATUS
    assert fingerprint(state) != before


def test_every_combat_kind_is_classified() -> None:
    """A new battle/invasion kind in the generator must be classified afresh or plannable —
    this test fails until it is (COMBAT_DECISION_KINDS vs COMBAT_PLANNABLE_KINDS)."""
    from src.engine.actions import ACTION_KINDS

    emitted = {
        kind
        for kind in set(act_t.HANDLERS) | set(ACTION_KINDS)
        if kind.startswith(("battle_", "space_cannon_", "invasion_"))
        or kind in ("capacity_resolve", "fleet_pool_resolve")
    }
    assert emitted == COMBAT_DECISION_KINDS | COMBAT_PLANNABLE_KINDS
    assert not COMBAT_DECISION_KINDS & COMBAT_PLANNABLE_KINDS


def test_every_combat_choice_kind_is_decided_afresh() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    afresh: list[Action] = [
        act_t.BattleRoll(player_id="p1"),
        act_t.BattleStart(player_id="p1"),
        act_t.BattleClose(player_id="p1"),
        act_t.SpaceCannonFire(player_id="p1"),
        act_t.SpaceCannonPass(player_id="p1"),
        act_t.InvasionBombard(player_id="p1", assignments=()),
        act_t.InvasionDefenseFire(player_id="p1", planet="x"),
        act_t.InvasionDefensePass(player_id="p1", planet="x"),
        act_t.InvasionCustodians(player_id="p1", planets=("x",)),
        act_t.CapacityResolve(player_id="p1"),
    ]
    for action in afresh:
        assert action.kind in COMBAT_DECISION_KINDS, action.kind
        plan = ActionPlan(
            "p1",
            state.round_number,
            state.active_system,
            (PlanStep(action=action, before=fingerprint(state)),),
        )
        assert next_step(plan, observation, (action,)) == (
            None,
            "a combat decision is made afresh",
        ), action.kind


def test_another_exploration_card_voids_the_plan() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    ctx, legal, _move, plan = _plan_for(state, grid, registry)

    def with_card(card_id: str) -> GameState:
        changed = state.clone()
        changed.exploration = ExplorationState(
            player_id="p1",
            position=state.active_system or "",
            current=ExploreCurrent(planet="mr", deck="cultural", card_id=card_id),
        )
        return changed

    nxt, why = next_step(plan, observe(with_card("alpha"), ctx, "p1"), legal)
    assert nxt is None and why == "the board changed"
    # Same planet and deck, another revealed card: still void (the simulated draw differed).
    assert fingerprint(with_card("alpha")) != fingerprint(with_card("beta"))
    assert fingerprint(state) != fingerprint(with_card("alpha"))


def test_an_open_reaction_window_voids_the_plan() -> None:
    state, grid, registry, _target, _planet = _movement_state()
    ctx, legal, _move, plan = _plan_for(state, grid, registry)

    paused = state.clone()
    paused.reaction_pause = ReactionPause(
        key="k", event="strategic_action", moment="when", label="x",
        opened_at=1.0, eligible=["p2"],
    )
    assert next_step(plan, observe(paused, ctx, "p1"), legal) == (None, "the board changed")

    held = state.clone()
    held.held_play = HeldPlay(
        player_id="p1", card_id="sabo1", opened_at=1.0, eligible=["p2"], is_action=False
    )
    assert next_step(plan, observe(held, ctx, "p1"), legal) == (None, "the board changed")


def test_a_different_dice_result_voids_the_plan() -> None:
    """Pending hits from the real roll differ from the simulated ones: the plan is void."""
    state, grid, registry, target, _planet = _movement_state()
    ctx, legal, _move, plan = _plan_for(state, grid, registry)

    def with_hits(hits: int) -> GameState:
        changed = state.clone()
        changed.active_combat = ActiveCombat(
            kind="space",
            position=target,
            attacker="p1",
            defender="p2",
            step=CombatStep.ASSIGN,
            pending_hits={"p2": hits},
        )
        return changed

    assert fingerprint(with_hits(2)) != fingerprint(with_hits(3))
    assert next_step(plan, observe(with_hits(3), ctx, "p1"), legal) == (
        None,
        "the board changed",
    )


def test_damaged_memory_shapes_are_no_plan_not_an_exception() -> None:
    assert memory_plan(ActionPlan("p1", 2, None, 42), "p1") is None  # type: ignore[arg-type]
    bad_step = PlanStep(action="junk", before=())  # type: ignore[arg-type]
    assert memory_plan(ActionPlan("p1", 2, None, (bad_step,)), "p1") is None
    bad_before = PlanStep(action=act_t.BattleRoll(player_id="p1"), before="junk")  # type: ignore[arg-type]
    assert memory_plan(ActionPlan("p1", 2, None, (bad_before,)), "p1") is None
