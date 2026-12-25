"""Per-seat policies in the fuzzer (T-0729): greedy, random and the catalog order at one table."""

from __future__ import annotations

import hashlib
import json
import random
import zlib
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from src.engine import compute
from src.engine.actions import Action, apply_and_settle
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.engine import driver as driver_module
from tests.engine import fuzz
from tests.engine.driver import BotTable, Report
from tests.engine.fuzz import (
    SCENARIOS,
    GameResult,
    parse_seats,
    scenario_policy,
    seat_lineup,
    seat_policies,
)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def test_without_seats_keeps_todays_moves(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The default table (no --seats) is the old fuzzer: identical step log of accepted moves."""
    log: list[str] = []
    original_call = fuzz._Probe.__call__

    def recording(self: Any, action: Action) -> None:
        log.append(json.dumps(action.model_dump(mode="json"), sort_keys=True))
        original_call(self, action)

    monkeypatch.setattr(fuzz._Probe, "__call__", recording)
    result = fuzz.run_game(
        registry,
        3,
        rounds=2,
        factions=["sol", "hacan", "xxcha"],
        scenario="random",
        web_data_every=1000,
        roundtrip_every=1000,
    )

    assert result.failure is None, result.failure
    # T-0906 moved this pin (95 steps before): the relic fragment p1 explores on Lodor has nothing
    # to choose, so moves 22-23 of the old log (``exploration_resolve`` "keep" and
    # ``exploration_finish``) happen by themselves and the random policy goes on from there.
    # T-0944 moved it again (101 steps before): after the last ``status_finish_scoring`` the speaker
    # p3 reveals the public objective (``status_reveal``, move 98 counted from 0). Moves 0-97 are
    # those of the old log; the three ``status_redistribute`` after it stay, with other numbers and
    # in another order, because the added move also draws from the random policy.
    assert result.steps == 102
    assert len(log) == result.steps
    assert (
        hashlib.sha256("\n".join(log).encode()).hexdigest()
        == "f20eefeb60133e7d9d1f810e2d54cf08bfd75ee1fb9cb59b4ca0293ba0943a18"
    )


def test_random_and_catalog_seat_take_different_moves_at_same_decision(
    registry: StaticDataRegistry,
) -> None:
    """A random seat and a catalog seat differ on the same state, candidates and pid."""
    lineup = seat_lineup(parse_seats("random,catalog", registry=registry), 3)
    assert [contestant.algorithm for contestant in lineup] == ["random", "catalog", "random"]
    table_ref: list[BotTable] = []
    policies = seat_policies(lineup, seed=11, iterations=1, table_ref=table_ref)
    raw_random = policies["p1"]
    captured: list[tuple[GameState, str, list[Action]]] = []

    def record_random(
        state: GameState, player_id: str, candidates: list[Action]
    ) -> list[Action]:
        if not captured and len(candidates) >= 2:
            captured.append((state, player_id, list(candidates)))
        return raw_random(state, player_id, candidates)

    policies["p1"] = record_random
    catalog = scenario_policy(SCENARIOS["random"], random.Random(11))
    table = BotTable(
        registry,
        ["sol", "hacan", "xxcha"],
        seed=11,
        policy=catalog,
        policies=policies,
    )
    table_ref.append(table)
    report = Report()
    for _ in range(40):
        if captured:
            break
        table.step(report)

    assert captured, "the random seat policy was never asked by the driver"
    state, player_id, candidates = captured[0]
    random_order = raw_random(state, player_id, candidates)
    catalog_order = catalog(candidates)
    assert random_order[0] != catalog_order[0]


def test_greedy_seat_small_budget_plays_through_http_and_passes_probe(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: Counter[str] = Counter()
    original_decide = compute.decide

    def counting_decide(request: compute.DecisionRequest, context: compute.DecisionContext) -> Any:
        calls[request.algorithm] += 1
        return original_decide(request, context)

    monkeypatch.setattr(compute, "decide", counting_decide)
    result = fuzz.run_game(
        registry,
        3,
        rounds=2,
        factions=["sol", "hacan", "xxcha"],
        scenario="random",
        seats="greedy,catalog",
        iterations=2,
        web_data_every=20,
        roundtrip_every=20,
    )

    assert result.failure is None, result.failure
    assert result.steps >= 20  # the heavy probe fired at least once
    assert sum(result.kinds.values()) == result.steps
    assert result.resolved["seats"] == ["greedy", "catalog", "greedy"]
    assert calls["greedy"] >= 1


def test_failure_bundle_round_trips_seats(
    registry: StaticDataRegistry,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = fuzz.check_invariants

    def broken(state: GameState, *, round_trip: bool = True) -> list[str]:
        return ["forced bundle failure"]

    monkeypatch.setattr(fuzz, "check_invariants", broken)
    result = fuzz.run_game(
        registry,
        3,
        rounds=2,
        factions=["sol", "hacan", "xxcha"],
        scenario="random",
        seats="random,catalog",
        iterations=3,
        out_dir=tmp_path,
        web_data_every=1000,
        roundtrip_every=1000,
    )
    monkeypatch.setattr(fuzz, "check_invariants", original)

    assert result.failure is not None
    assert result.failure_file is not None
    doc: dict[str, Any] = json.loads(
        Path(result.failure_file).read_text(encoding="utf-8")
    )
    assert doc["params"]["seats"] == "random,catalog"
    assert doc["params"]["iterations"] == 3
    assert doc["resolved"]["seats"] == ["random", "catalog", "random"]
    assert doc["resolved"]["iterations"] == 3

    captured: dict[str, Any] = {}

    def fake_run_game(game_registry: Any, seed: int, **kwargs: Any) -> GameResult:
        captured.update(kwargs)
        captured["seed"] = seed
        return GameResult(seed=seed, factions=[])

    monkeypatch.setattr(fuzz, "run_game", fake_run_game)
    assert fuzz.main(["--replay-file", str(result.failure_file), "--out", str(tmp_path)]) == 0
    assert captured["seats"] == "random,catalog"
    assert captured["iterations"] == 3


def test_algorithm_seat_generator_default_rejection_is_counted(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A core-refused generator default counts for an algorithm seat too, with its example."""
    table_ref: list[BotTable] = []
    lineup = seat_lineup(parse_seats("first", registry=registry), 3)
    policies = seat_policies(lineup, seed=3, iterations=1, table_ref=table_ref)
    table = BotTable(registry, ["sol", "hacan", "xxcha"], seed=3, policies=policies)
    table_ref.append(table)
    bad_ref: list[Action] = []

    def patched_legal(observation: Any, ctx: Any, *, reactions: bool = False) -> list[Action]:
        candidates = legal_actions(observation, ctx, reactions=reactions)
        if candidates and not bad_ref:
            bad = candidates[0].model_copy(update={"player_id": "p999"})
            bad_ref.append(bad)
            return [bad, *candidates]
        return candidates

    def patched_apply(state: GameState, ctx: Any, action: Action) -> GameState:
        if bad_ref and action is bad_ref[0]:
            raise ValueError("forced default rejection")
        return apply_and_settle(state, ctx, action)

    monkeypatch.setattr(driver_module, "legal_actions", patched_legal)
    monkeypatch.setattr(driver_module, "apply_and_settle", patched_apply)
    report = Report()
    assert table.step(report)

    assert bad_ref
    assert report.steps == 1
    assert report.first_rejected[bad_ref[0].kind] == 1
    assert any("forced default rejection" in text for text in report.first_rejected_examples)


def test_raising_algorithm_is_reported(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A raising algorithm seat falls back and is reported on the game result."""
    def boom(request: compute.DecisionRequest, context: compute.DecisionContext) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(compute, "decide", boom)

    def broken(state: GameState, *, round_trip: bool = True) -> list[str]:
        return ["stop after first step"]

    monkeypatch.setattr(fuzz, "check_invariants", broken)
    result = fuzz.run_game(
        registry,
        3,
        rounds=2,
        factions=["sol", "hacan", "xxcha"],
        scenario="random",
        seats="random",
        iterations=2,
        web_data_every=20,
        roundtrip_every=20,
    )

    assert result.algorithm_fallbacks["random"] == 1
    assert any(
        "RuntimeError: boom" in example for example in result.algorithm_fallback_examples
    )


def test_algorithm_fallback_is_shown_in_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    result = GameResult(
        seed=3,
        factions=["sol", "hacan", "xxcha"],
        algorithm_fallbacks=Counter({"random": 1}),
        algorithm_fallback_examples=["step 0 p1 random (round 1): RuntimeError: boom"],
    )
    monkeypatch.setattr(fuzz, "_run_all", lambda args, jobs: iter([result]))

    assert fuzz.main(["--games", "1", "--seed", "3", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "algorithm fallbacks: {'random': 1}" in out
    assert "RuntimeError: boom" in out


def test_decision_seed_is_per_seat_not_shared_across_seats(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = BotTable(registry, ["sol", "hacan", "xxcha"], seed=3)
    table_ref = [table]
    lineup = seat_lineup(parse_seats("random", registry=registry), 3)
    policies = seat_policies(lineup, seed=7, iterations=1, table_ref=table_ref)
    captured: list[tuple[str, int]] = []

    def fake_decide(
        request: compute.DecisionRequest, context: compute.DecisionContext
    ) -> compute.DecisionResult:
        captured.append((request.observation.player_id, request.seed))
        return compute.default_result(request)

    monkeypatch.setattr(compute, "decide", fake_decide)
    ctx = table.ctx()
    state = table.state
    candidates: list[Action] = []
    for pid in state.seating_order:
        candidates = legal_actions(observe(state, ctx, pid), ctx)
        if candidates:
            break
    assert candidates
    policies["p1"](state, "p1", candidates)
    policies["p2"](state, "p2", candidates)

    assert captured == [
        ("p1", zlib.crc32(b"7:0:p1")),
        ("p2", zlib.crc32(b"7:0:p2")),
    ]


@pytest.mark.parametrize(
    "spec", ["random,x=bogus", "catalog:foo=1", "greedy:bogus=1", "bogus_algo"]
)
def test_parse_seats_rejects_unknown_algorithms_and_parameters(
    registry: StaticDataRegistry, spec: str
) -> None:
    with pytest.raises(ValueError):
        parse_seats(spec, registry=registry)
