"""Novelty feed and saturation stop (T-0733): shared seen file, greedy seats, stale stop."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import pytest

from src.arena.config import (
    SEEN_FILE_VERSION,
    inside_saves,
    merge_seen_file,
    read_seen_file,
    write_seen_file,
)
from src.core.registry import StaticDataRegistry
from src.engine import compute
from src.engine.actions import Action
from src.engine.legal import legal_actions
from src.engine.observation import observe
from src.engine.signature import action_signature
from tests.engine import fuzz, test_greedy
from tests.engine.driver import BotTable, Report
from tests.engine.fuzz import (
    GameResult,
    parse_seats,
    seat_lineup,
    seat_policies,
)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


# --- Seen file format and safety --------------------------------------------------------------


def test_seen_file_round_trip_is_versioned_sorted_and_atomic(tmp_path: Path) -> None:
    path = tmp_path / "seen.json"
    write_seen_file(path, ["window:z", "move:a", "move:a"])

    entries, warning = read_seen_file(path)
    assert warning is None
    assert entries == ["move:a", "window:z"]
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document == {"version": SEEN_FILE_VERSION, "entries": ["move:a", "window:z"]}
    # Atomic write leaves no temp or lock files behind.
    assert sorted(item.name for item in tmp_path.iterdir()) == ["seen.json"]

    merged, warning = merge_seen_file(path, ["component:sol", "move:a"])
    assert warning is None
    assert merged == ["component:sol", "move:a", "window:z"]
    assert read_seen_file(path) == (merged, None)


def test_orphaned_seen_lock_is_broken_without_the_timeout_tax(tmp_path: Path) -> None:
    path = tmp_path / "seen.json"
    write_seen_file(path, ["move:old"])
    lock = tmp_path / "seen.json.lock"
    lock.write_text(
        json.dumps({"pid": 999999999, "created": time.time()}), encoding="utf-8"
    )
    started = time.monotonic()
    merged, warning = merge_seen_file(path, ["move:new"])
    assert time.monotonic() - started < 2.0
    assert warning is None
    assert merged == ["move:new", "move:old"]
    assert read_seen_file(path) == (["move:new", "move:old"], None)
    assert not lock.exists()


def test_live_pid_old_lock_and_unreadable_orphan_are_both_broken(tmp_path: Path) -> None:
    path = tmp_path / "seen.json"
    write_seen_file(path, ["move:old"])
    lock = tmp_path / "seen.json.lock"
    lock.write_text(
        json.dumps({"pid": os.getpid(), "created": time.time() - 120}),
        encoding="utf-8",
    )
    started = time.monotonic()
    assert merge_seen_file(path, ["move:a"])[0] == ["move:a", "move:old"]
    assert time.monotonic() - started < 2.0
    assert not lock.exists()

    lock.write_text("not a lock payload", encoding="utf-8")
    started = time.monotonic()
    assert merge_seen_file(path, ["move:b"])[0] == ["move:a", "move:b", "move:old"]
    assert time.monotonic() - started < 2.0
    assert not lock.exists()


def test_seen_file_never_inside_saves(tmp_path: Path) -> None:
    forbidden = tmp_path / "saves" / "seen.json"
    assert inside_saves(forbidden)
    assert not inside_saves(tmp_path / "seen.json")
    with pytest.raises(ValueError, match="saves"):
        write_seen_file(forbidden, ["move:a"])
    with pytest.raises(ValueError, match="saves"):
        merge_seen_file(forbidden, ["move:a"])
    assert not forbidden.exists()


def test_corrupt_and_old_seen_files_are_reported_not_crashing(tmp_path: Path) -> None:
    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not json", encoding="utf-8")
    entries, warning = read_seen_file(corrupt)
    assert entries == []
    assert warning is not None and "not valid JSON" in warning

    old = tmp_path / "old.json"
    old.write_text(
        json.dumps({"version": SEEN_FILE_VERSION - 1, "entries": ["move:old"]}),
        encoding="utf-8",
    )
    entries, warning = read_seen_file(old)
    assert entries == []
    assert warning is not None and "unsupported version" in warning

    shape = tmp_path / "shape.json"
    shape.write_text(json.dumps([{"move": "x"}]), encoding="utf-8")
    entries, warning = read_seen_file(shape)
    assert entries == []
    assert warning is not None and "JSON object" in warning


def test_cli_reports_old_seen_file_and_continues(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "seen.json"
    path.write_text(json.dumps({"version": 0, "entries": ["move:old"]}), encoding="utf-8")
    calls: list[int] = []

    def fake_run_game(game_registry: Any, seed: int, **kwargs: Any) -> GameResult:
        calls.append(seed)
        return GameResult(seed=seed, factions=["sol"])

    monkeypatch.setattr(fuzz, "run_game", fake_run_game)
    code = fuzz.main([
        "--games", "1", "--rounds", "1", "--scenario", "random", "--seed", "1",
        "--seen-file", str(path), "--out", str(tmp_path),
    ])

    assert code == 0
    assert calls == [1]
    captured = capsys.readouterr()
    assert "unsupported version" in captured.err
    # The corrupt/old input was replaced by a valid current version file.
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == SEEN_FILE_VERSION


# --- Greedy seat feed and live update ---------------------------------------------------------


def test_fuzzer_feeds_seen_only_to_greedy_seats(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: list[compute.DecisionRequest] = []

    def fake_decide(
        request: compute.DecisionRequest, context: compute.DecisionContext
    ) -> compute.DecisionResult:
        captured.append(request)
        return compute.default_result(request)

    monkeypatch.setattr(compute, "decide", fake_decide)
    table = BotTable(registry, ["sol", "hacan", "xxcha"], seed=11)
    table_ref = [table]
    lineup = seat_lineup(parse_seats("greedy:novelty=1,random", registry=registry), 3)
    seen = {"move:phase:ACTION|tactical_activate", "window:setup|setup"}
    policies = seat_policies(
        lineup, seed=11, iterations=1, table_ref=table_ref, seen=seen
    )
    state = table.state
    ctx = table.ctx()
    candidates = legal_actions(observe(state, ctx, "p1"), ctx)
    assert candidates
    policies["p1"](state, "p1", candidates)
    policies["p2"](state, "p2", candidates)

    assert captured[0].params["seen"] == ["phase:ACTION|tactical_activate"]
    assert "seen" not in captured[1].params


def test_probe_adds_the_chosen_action_signature_after_an_accepted_step(
    registry: StaticDataRegistry,
) -> None:
    table = BotTable(registry, ["sol", "hacan", "xxcha"], seed=3)
    seen: set[str] = set()
    accepted: list[Action] = []
    probe = fuzz._Probe([table], web_data_every=1000, roundtrip_every=1000, seen=seen)

    def after_step(action: Action) -> None:
        accepted.append(action)
        probe(action)

    table.after_step = after_step
    probe.start(table.state)
    before = table.state
    assert table.step(Report())
    assert accepted
    expected = "move:" + action_signature(
        accepted[0], observe(before, table.ctx(), accepted[0].player_id)
    )
    assert expected in seen


def test_greedy_seat_plays_an_unseen_signature_first_at_a_constructed_decision(
    registry: StaticDataRegistry,
) -> None:
    state, grid, fixture_registry, _target, _planet = test_greedy._action_fixture()
    table = BotTable(
        fixture_registry, ["sol", "hacan", "arborec"], seed=1
    )
    table.inject(state, grid=grid)
    table_ref = [table]
    ctx = table.ctx()
    observation = observe(table.state, ctx, "p1")
    candidates = legal_actions(observation, ctx)
    baseline = test_greedy._run(
        state, grid, fixture_registry, params={"novelty": 0.0}, seed=0
    )[2]
    baseline_first = baseline.moves(candidates)[0]
    baseline_signature = action_signature(baseline_first, observation)
    seen = {f"move:{baseline_signature}"}
    lineup = seat_lineup(
        parse_seats("greedy:novelty=1", registry=registry), 3
    )
    policies = seat_policies(
        lineup, seed=0, iterations=200, table_ref=table_ref, seen=seen
    )
    ordered = policies["p1"](table.state, "p1", candidates)

    assert action_signature(ordered[0], observation) != baseline_signature


# --- Saturation stop and replay ---------------------------------------------------------------


def _fake_cli_run(
    monkeypatch: pytest.MonkeyPatch,
    additions: dict[int, list[str]],
    calls: list[tuple[int, list[str]]],
) -> None:
    def fake_run_game(game_registry: Any, seed: int, **kwargs: Any) -> GameResult:
        seen_in = list(kwargs.get("seen") or [])
        calls.append((seed, seen_in))
        output = sorted(set(seen_in) | set(additions.get(seed, [])))
        return GameResult(
            seed=seed,
            factions=["sol"],
            resolved={"seats": kwargs.get("seats")},
            seen=output,
        )

    monkeypatch.setattr(fuzz, "run_game", fake_run_game)


def test_stale_stop_triggers_after_k_games_without_novelty_and_not_before(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls: list[tuple[int, list[str]]] = []
    additions = {1: ["move:a", "window:w"], 2: [], 3: []}
    _fake_cli_run(monkeypatch, additions, calls)
    path = tmp_path / "seen.json"

    code = fuzz.main([
        "--games", "6", "--rounds", "1", "--scenario", "random", "--seed", "1",
        "--seen-file", str(path), "--stop-when-stale", "2", "--out", str(tmp_path),
    ])

    assert code == 0
    assert [seed for seed, _seen in calls] == [1, 2, 3]  # game 4 never started
    assert calls[1][1] == ["move:a", "window:w"]  # merged seen reached game 2
    assert read_seen_file(path) == (["move:a", "window:w"], None)
    output = capsys.readouterr().out
    assert "stopping: 2 finished game(s)" in output
    assert "novelty per game:" in output
    assert "seed 1: +2" in output and "seed 2: +0" in output


def test_stale_counter_resets_on_a_new_entry_and_does_not_stop_early(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[int, list[str]]] = []
    additions = {1: ["move:a"], 2: [], 3: ["move:b"], 4: []}
    _fake_cli_run(monkeypatch, additions, calls)

    code = fuzz.main([
        "--games", "4", "--rounds", "1", "--scenario", "random", "--seed", "1",
        "--seen-file", str(tmp_path / "seen.json"), "--stop-when-stale", "2",
        "--out", str(tmp_path),
    ])

    assert code == 0
    assert [seed for seed, _seen in calls] == [1, 2, 3, 4]


def test_deterministic_seen_gives_every_game_only_the_file_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "seen.json"
    write_seen_file(path, ["move:base"])
    calls: list[tuple[int, list[str]]] = []
    additions = {1: ["move:a"], 2: []}
    _fake_cli_run(monkeypatch, additions, calls)

    code = fuzz.main([
        "--games", "2", "--rounds", "1", "--scenario", "random", "--seed", "1",
        "--seen-file", str(path), "--deterministic-seen", "--out", str(tmp_path),
    ])

    assert code == 0
    assert calls == [(1, ["move:base"]), (2, ["move:base"])]
    assert read_seen_file(path) == (["move:a", "move:base"], None)


def test_deterministic_seen_duplicate_discovery_counts_as_stale(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """With --deterministic-seen novelty is still measured against the merged run set."""
    path = tmp_path / "seen.json"
    write_seen_file(path, ["move:base"])
    calls: list[tuple[int, list[str]]] = []
    additions = {1: ["move:a"], 2: ["move:a"], 3: []}
    _fake_cli_run(monkeypatch, additions, calls)

    code = fuzz.main([
        "--games", "5", "--rounds", "1", "--scenario", "random", "--seed", "1",
        "--seen-file", str(path), "--deterministic-seen", "--stop-when-stale", "2",
        "--out", str(tmp_path),
    ])

    assert code == 0
    assert calls == [
        (1, ["move:base"]),
        (2, ["move:base"]),
        (3, ["move:base"]),
    ]
    output = capsys.readouterr().out
    assert "seed 1: +1" in output
    assert "seed 2: +0" in output
    assert "seed 3: +0" in output


def test_old_bundle_without_seen_replays_with_seen_none(
    registry: StaticDataRegistry,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = tmp_path / "old_bundle.json"
    bundle.write_text(
        json.dumps({
            "seed": 3,
            "scenario": "random",
            "params": {"scenario": "random", "rounds": 1, "seats": "greedy:novelty=1"},
            "resolved": {"rounds": 1},
        }),
        encoding="utf-8",
    )
    captured: dict[str, Any] = {}

    def fake_run_game(game_registry: Any, seed: int, **kwargs: Any) -> GameResult:
        captured.update(kwargs)
        return GameResult(seed=seed, factions=[])

    real_run_game = fuzz.run_game
    monkeypatch.setattr(fuzz, "run_game", fake_run_game)
    assert fuzz.main(["--replay-file", str(bundle), "--out", str(tmp_path)]) == 0
    assert "seen" in captured and captured["seen"] is None

    # And the explicit seen=None replay path keeps greedy novelty off (no params["seen"]).
    requests: list[compute.DecisionRequest] = []
    original_decide = compute.decide

    def recording_decide(
        request: compute.DecisionRequest, context: compute.DecisionContext
    ) -> compute.DecisionResult:
        requests.append(request)
        return original_decide(request, context)

    monkeypatch.setattr(compute, "decide", recording_decide)
    monkeypatch.setattr(
        fuzz,
        "check_invariants",
        lambda state, *, round_trip=True: ["forced stop after first step"],
    )
    real_run_game(
        registry,
        3,
        rounds=2,
        factions=["sol", "hacan", "xxcha"],
        scenario="random",
        seats="greedy:novelty=1",
        iterations=1,
        seen=None,
        web_data_every=1000,
        roundtrip_every=1000,
    )
    assert requests
    assert all("seen" not in request.params for request in requests)


def test_failure_bundle_replays_the_seen_input(
    registry: StaticDataRegistry,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = fuzz.check_invariants
    monkeypatch.setattr(
        fuzz, "check_invariants", lambda state, *, round_trip=True: ["forced bundle failure"]
    )
    seen_input = ["move:phase:ACTION|turn_pass"]
    result = fuzz.run_game(
        registry,
        3,
        rounds=2,
        factions=["sol", "hacan", "xxcha"],
        scenario="random",
        seats="greedy:novelty=1",
        iterations=1,
        seen=seen_input,
        out_dir=tmp_path,
        web_data_every=1000,
        roundtrip_every=1000,
    )
    monkeypatch.setattr(fuzz, "check_invariants", original)

    assert result.failure is not None
    assert result.failure_file is not None
    document: dict[str, Any] = json.loads(
        Path(result.failure_file).read_text(encoding="utf-8")
    )
    assert document["params"]["seen"] == seen_input

    captured: dict[str, Any] = {}

    def fake_run_game(game_registry: Any, seed: int, **kwargs: Any) -> GameResult:
        captured.update(kwargs)
        return GameResult(seed=seed, factions=[])

    monkeypatch.setattr(fuzz, "run_game", fake_run_game)
    assert fuzz.main(["--replay-file", result.failure_file, "--out", str(tmp_path)]) == 0
    assert captured["seen"] == seen_input
