"""Bot compute infrastructure (B2, RULES.md 65.3-65.5): composed moves, budget, executor modes.

An algorithm may answer with indices into the generator's candidates or with moves it composed
itself; a composed move is tried first, but the generator's safe default always stays in the list.
A failed algorithm falls back to that default with a visible ``error`` and a logged traceback.
"""

from __future__ import annotations

import asyncio
import importlib
import importlib.machinery
import logging
import pkgutil
from collections.abc import Iterator
from types import ModuleType
from typing import Any

import pytest

from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine import algorithms, compute
from src.engine.observation import Observation


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _legal(player_id: str = "p1") -> tuple[act.Action, ...]:
    """Distinct candidates for one seat (equal actions would collapse in ``moves``)."""
    return (
        act.TurnPass(player_id=player_id),
        act.TurnEnd(player_id=player_id),
        act.PhaseNext(player_id=player_id),
        act.RoundNext(player_id=player_id),
        act.TacticalEnd(player_id=player_id),
    )


def _request(algorithm: str = "first", seed: int = 0, **extra: Any) -> compute.DecisionRequest:
    obs = Observation(player_id="p1", view=GameState())
    return compute.DecisionRequest(
        observation=obs, legal=_legal(), algorithm=algorithm, seed=seed, **extra
    )


@compute.register_algorithm("test-raises")
def _raises(request: compute.DecisionRequest, context: compute.DecisionContext) -> Any:
    raise RuntimeError("boom")


@compute.register_algorithm("test-memory-echo")
def _memory_echo(request: compute.DecisionRequest, context: compute.DecisionContext) -> Any:
    """Hands the request's memory and a reason straight back (T-0897 memory plumbing)."""
    return compute.DecisionResult(
        order=tuple(range(len(request.legal))),
        algorithm=request.algorithm,
        state_seq=request.state_seq,
        memory=request.memory,
        reason="echo",
    )


# --- DecisionResult.moves ----------------------------------------------------------------------


def test_composed_action_is_tried_first() -> None:
    composed = act.SetupSecret(player_id="p1", objective_id="x")  # not a generator candidate
    result = compute.DecisionResult(order=(2,), algorithm="x", actions=(composed,))

    moves = result.moves(_legal())

    assert moves[0] == composed
    assert moves[1] == _legal()[2]  # then the algorithm's order
    assert moves[2:] == [_legal()[0], _legal()[1], _legal()[3], _legal()[4]]  # then the rest


def test_foreign_player_action_is_dropped() -> None:
    foreign = act.TurnPass(player_id="p2")
    result = compute.DecisionResult(order=(), algorithm="x", actions=(foreign,))

    assert result.moves(_legal()) == list(_legal())


def test_default_move_follows_a_rejected_composed_action() -> None:
    composed = act.PhaseNext(player_id="p1")
    result = compute.DecisionResult(order=(1,), algorithm="x", actions=(composed,))

    moves = result.moves(_legal())

    assert moves[0] == composed
    assert _legal()[0] in moves  # the safe default is still there (rejected composed action)
    assert len(moves) == len(set(moves)) == len(_legal())


def test_moves_skips_out_of_range_order_indices() -> None:
    result = compute.DecisionResult(order=(99, -1, 0), algorithm="x")

    assert result.moves(_legal()) == list(_legal())


# --- Budget ------------------------------------------------------------------------------------


def test_budget_by_iterations() -> None:
    budget = compute.Budget(max_iterations=3)

    assert budget.spend() and budget.spend() and not budget.spend()
    assert budget.iterations == 3
    assert not budget.expired


def test_budget_soft_deadline_from_a_fake_clock() -> None:
    now = [0.0]
    budget = compute.Budget(deadline_s=10.0, clock=lambda: now[0])

    assert budget.soft_deadline_s == pytest.approx(8.5)
    assert not budget.expired and budget.spend()
    now[0] = 8.4
    assert not budget.expired
    now[0] = 8.5
    assert budget.expired and not budget.spend()
    assert budget.iterations == 2


def test_budget_finishing_limit_is_later_than_the_soft_deadline() -> None:
    """Finishing work may run past the 85% search stop, until 95% of the hard deadline."""
    now = [0.0]
    budget = compute.Budget(deadline_s=10.0, clock=lambda: now[0])

    assert budget.finish_deadline_s == pytest.approx(9.5)
    now[0] = 8.5
    assert budget.expired and not budget.finishing_expired  # search over, finishing open
    now[0] = 9.5
    assert budget.finishing_expired
    assert budget.unbounded is False


def test_budget_without_clock_or_deadline_is_iterations_only() -> None:
    budget = compute.Budget()

    assert budget.soft_deadline_s is None
    assert budget.spend() and not budget.expired
    assert budget.unbounded  # no iteration limit and no usable deadline
    assert compute.Budget(deadline_s=10.0).unbounded  # a deadline without a clock never expires
    assert not compute.Budget(max_iterations=3).unbounded
    assert not compute.Budget(deadline_s=10.0, clock=lambda: 0.0).unbounded


# --- Executor ------------------------------------------------------------------------------------


def test_algorithm_package_is_loaded_by_name(registry: StaticDataRegistry) -> None:
    assert {"first", "random"} <= compute.algorithm_names()

    result = compute.Executor("inline", registry=registry).run(_request("first"))

    assert result.order == (0, 1, 2, 3, 4)


def test_inline_and_process_give_the_same_random_decision(registry: StaticDataRegistry) -> None:
    request = _request("random", seed=11, deadline_s=60.0)
    inline = compute.Executor("inline", registry=registry).run(request)
    executor = compute.Executor("process", workers=1, registry=registry)
    try:
        remote = asyncio.run(executor.run_async(request))
    finally:
        executor.close()

    assert remote.order == inline.order and not remote.fallback
    assert remote.iterations == inline.iterations


def test_raising_algorithm_falls_back_sets_error_and_logs(
    registry: StaticDataRegistry, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        result = compute.Executor("inline", registry=registry).run(_request("test-raises"))

    assert result.fallback and result.index == 0
    assert result.error is not None and "boom" in result.error
    assert any("failed" in record.getMessage().lower() for record in caplog.records)


def test_timeout_falls_back(registry: StaticDataRegistry) -> None:
    executor = compute.Executor("process", workers=1, registry=registry)
    try:
        late = asyncio.run(executor.run_async(_request("random", seed=11, deadline_s=0.0)))
    finally:
        executor.close()

    assert late.fallback and late.index == 0
    assert late.error is not None and "deadline" in late.error


def test_unknown_algorithm_falls_back_to_the_default_move(registry: StaticDataRegistry) -> None:
    result = compute.Executor("inline", registry=registry).run(_request("no-such-algorithm"))

    assert result.fallback and result.index == 0
    assert result.error is not None and "no-such-algorithm" in result.error


# --- Memory and reason (T-0897, R65 65.11) -------------------------------------------------------


def test_memory_and_reason_default_to_none() -> None:
    """Without them everything works as before: no memory, no reason, same default order."""
    request = _request("first")
    assert request.memory is None

    result = compute.Executor("inline", registry=StaticDataRegistry()).run(request)

    assert result.memory is None and result.reason is None
    assert result.order == (0, 1, 2, 3, 4)


def test_memory_echoes_inline_and_the_request_pickles_to_a_worker(
    registry: StaticDataRegistry,
) -> None:
    """Inline, an algorithm's memory comes straight back. A worker process only loads the
    algorithm package, so across the boundary the same request (memory included) must at
    least unpickle and decide identically there (``planner``'s own process test in
    test_planner.py proves its memory survives the trip)."""
    sentinel = {"plan": ("tactical_activate", "318"), "round": 2}
    echo = _request("test-memory-echo", seed=5, memory=sentinel)
    inline = compute.Executor("inline", registry=registry).run(echo)
    assert inline.memory == sentinel and inline.reason == "echo"

    request = _request("random", seed=11, memory=sentinel)
    inline_random = compute.Executor("inline", registry=registry).run(request)
    executor = compute.Executor("process", workers=1, registry=registry)
    try:
        remote = asyncio.run(executor.run_async(request))
    finally:
        executor.close()

    assert not remote.fallback
    assert remote.order == inline_random.order


def test_remember_memory_stores_only_the_wanted_accepted_move() -> None:
    """The one storage rule (R65 65.11): wanted+accepted stores, other accepted drops,
    nothing accepted (None) leaves the old memory standing."""
    wanted, other = _legal()[0], _legal()[1]
    memories: dict[str, Any] = {"p1": "old"}

    compute.remember_memory(memories, "p1", "new", wanted, wanted)
    assert memories == {"p1": "new"}

    compute.remember_memory(memories, "p1", "newer", other, wanted)
    assert memories == {}

    memories["p1"] = "old"
    compute.remember_memory(memories, "p1", "newer", None, wanted)
    assert memories == {"p1": "old"}  # frozen / still-open / changed seq: untouched

    compute.remember_memory(memories, "p1", None, wanted, wanted)
    assert memories == {}  # an accepted move with no new memory drops the old one


def test_default_result_carries_no_memory_or_reason() -> None:
    result = compute.default_result(_request("first", memory={"x": 1}), error="boom")

    assert result.fallback and result.memory is None and result.reason is None


def test_memory_is_not_part_of_the_game_state() -> None:
    """The request's memory never leaks into the observation's game state (R65 65.11)."""
    request = _request("test-memory-echo", memory="MEMORY_SENTINEL_XYZ")
    result = compute.DecisionResult(order=(), algorithm="x", memory=request.memory)

    assert "MEMORY_SENTINEL_XYZ" not in request.observation.view.model_dump_json()
    assert "memory" not in GameState.model_fields
    assert result.memory == "MEMORY_SENTINEL_XYZ"


def test_one_broken_algorithm_module_keeps_the_package_working(
    registry: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    broken = "broken_test_algorithm"
    real_iter = pkgutil.iter_modules
    real_import = importlib.import_module

    def fake_iter(path: list[str]) -> Iterator[pkgutil.ModuleInfo]:
        yield from real_iter(path)
        yield pkgutil.ModuleInfo(importlib.machinery.PathFinder, broken, False)

    def fake_import(name: str) -> ModuleType:
        if name.rsplit(".", 1)[-1] == broken:
            raise ImportError("broken algorithm file")
        return real_import(name)

    monkeypatch.setattr(pkgutil, "iter_modules", fake_iter)
    monkeypatch.setattr(importlib, "import_module", fake_import)
    with caplog.at_level(logging.ERROR):
        algorithms.load_algorithms()

    assert "broken algorithm file" in algorithms.import_errors()[broken]
    assert any(broken in record.getMessage() for record in caplog.records)
    # The good modules still loaded and work.
    assert {"first", "random"} <= compute.algorithm_names()
    result = compute.Executor("inline", registry=registry).run(_request(broken))
    assert result.fallback and result.error is not None
    assert "broken algorithm file" in result.error
