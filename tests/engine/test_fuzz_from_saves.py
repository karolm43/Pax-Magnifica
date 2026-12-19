"""Fuzzer start from a saved snapshot (``--from-saves`` / ``--from-round``, T-0730).

The fuzzer spends its CPU on mid and late game: it can load a save (an arena ``--save-games``
file, a ``--dump-windows`` save or any ``.db`` save), pick a snapshot by round or seq, reseed the
snapshot's RNG with the fuzz seed, make every seat a BOT, inject it with its own map on the live
table and baseline ``_Probe`` on that state. A broken save is a reported load failure, never a
crash.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from src.core.actor import ActorError
from src.core.event_store import MAP_META_KEY, EventStore, SnapshotDraft
from src.core.game_state import ControlType, GameState, Phase
from src.core.registry import StaticDataRegistry
from src.engine import simulate
from src.engine.legal import legal_actions
from src.engine.legal_social import recorded_ask
from src.engine.observation import observe
from tests.engine import fuzz
from tests.engine.driver import BotTable
from tests.engine.fuzz import GameResult, main, run_game


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def snapshot_save(
    tmp_path_factory: pytest.TempPathFactory, registry: StaticDataRegistry
) -> dict[str, Any]:
    """A small multi-snapshot save: round 1 start, round 2 start, and late round 2 (current)."""
    path = tmp_path_factory.mktemp("from_saves") / "midgame.db"
    seed = 3
    # A real new game (BotTable builds it through /game/new), fast-forwarded in pure core so the
    # save has an honest multi-round history without paying the HTTP cost of ~60 steps.
    table = BotTable(registry, ["sol", "hacan"], seed=seed)
    placements = dict(table.app.state.ctx.map_meta())
    sim = simulate.Table(state=table.state, grid=table.ctx().grid, registry=registry)
    drafts: list[SnapshotDraft] = [SnapshotDraft(sim.state.clone(), "game:new")]
    seen_round_two = False
    late: GameState | None = None
    for _ in range(2000):
        state = sim.state
        if state.round_number >= 2 and not seen_round_two:
            seen_round_two = True
            drafts.append(SnapshotDraft(state.clone(), "round two"))
        if seen_round_two and state.round_number == 2 and state.phase is Phase.STATUS:
            late = state.clone()
            break
        ctx = sim.context()
        moved = False
        for pid in state.seating_order:
            if pid not in state.players:
                continue
            candidates = [
                action
                for action in legal_actions(observe(state, ctx, pid), ctx)
                if not recorded_ask(state, pid, action)
            ]
            for action in candidates:
                try:
                    sim.apply(action)
                except (ValueError, ActorError):
                    continue
                moved = True
                break
            if moved:
                break
        if not moved:
            assert sim.advance_clock(), f"save build stalled at round {state.round_number}"
    assert late is not None
    drafts.append(SnapshotDraft(late, "late round two"))
    assert [draft.state.round_number for draft in drafts] == [1, 2, 2]

    store = EventStore(path)
    try:
        store.commit_many(drafts, meta=placements)
        history = store.history()
    finally:
        store.close()
    assert [seq for seq, _label, _current in history] == [1, 2, 3]
    return {
        "path": path,
        "round_two_seq": 2,
        "late_seq": 3,
        "factions": [player.faction for player in late.players.values() if player.faction],
        "map": json.loads(placements[MAP_META_KEY]),
        "state_json": late.model_dump_json(),
        "map_json": placements[MAP_META_KEY],
    }


def _write_old_schema_save(path: Path, state_json: str, map_json: str) -> None:
    """Writes a pre-versioning EventStore file (no schema_version/activity columns).

    Opening it with a plain ``EventStore`` would run ``ALTER TABLE`` and change the file; that is
    the point of the source-integrity test.
    """
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE snapshots (
                seq        INTEGER PRIMARY KEY AUTOINCREMENT,
                label      TEXT NOT NULL,
                state_json TEXT NOT NULL
            );
            CREATE TABLE pointer (
                id      INTEGER PRIMARY KEY CHECK (id = 0),
                current INTEGER
            );
            INSERT INTO pointer (id, current) VALUES (0, NULL);
            CREATE TABLE meta (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        cursor = connection.execute(
            "INSERT INTO snapshots (label, state_json) VALUES (?, ?)",
            ("old:save", state_json),
        )
        connection.execute(
            "UPDATE pointer SET current = ? WHERE id = 0", (int(cursor.lastrowid or 0),)
        )
        connection.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?)", (MAP_META_KEY, map_json)
        )
        connection.commit()
    finally:
        connection.close()


def test_from_save_plays_moves_with_all_probes_on(
    registry: StaticDataRegistry,
    snapshot_save: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """(a) Starting from a save plays at least one move with every probe on."""
    starts: list[GameState] = []
    injected_states: list[GameState] = []
    injected_grids: list[list[dict[str, object]]] = []
    original_start = fuzz._Probe.start
    original_inject = BotTable.inject

    def recording_start(self: Any, state: GameState) -> None:
        starts.append(state.clone())
        original_start(self, state)

    def recording_inject(
        self: BotTable, state: GameState, *, grid: Any = None
    ) -> None:
        injected_states.append(state.clone())
        original_inject(self, state, grid=grid)
        # Read the live table grid AFTER the inject, so a driver that ignores ``grid`` fails.
        injected_grids.append(self.ctx().grid.to_placements())

    monkeypatch.setattr(fuzz._Probe, "start", recording_start)
    monkeypatch.setattr(BotTable, "inject", recording_inject)
    result = run_game(
        registry,
        1,
        from_save=str(snapshot_save["path"]),
        rounds=1,
        scenario="random",
        web_data_every=1,
    )

    assert result.failure is None, result.failure
    assert result.steps >= 1
    assert result.from_save == str(snapshot_save["path"])
    assert result.from_seq == snapshot_save["late_seq"]
    assert result.resolved["controls"] == ["BOT"] * len(result.factions)
    # The probe baselines on the injected snapshot (not on the scaffold /game/new state).
    assert len(starts) == 1
    assert starts[0].round_number == 2
    assert starts[0].rng_seed == 1
    assert {p.faction for p in starts[0].players.values() if p.faction} == set(
        snapshot_save["factions"]
    )
    # The save's own map is injected on the table, not the scaffold's random map.
    assert injected_states and injected_states[0].round_number == 2
    assert len(injected_grids) == 1
    saved_positions = {
        (str(p["position"]), str(p["system_id"])) for p in snapshot_save["map"]
    }
    injected_positions = {
        (str(p["position"]), str(p["system_id"])) for p in injected_grids[0]
    }
    assert injected_positions == saved_positions


def test_two_seeds_from_same_snapshot_diverge(
    registry: StaticDataRegistry,
    snapshot_save: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """(b) Two seeds from one snapshot reseed its RNG and play different action streams."""
    current_log: list[str] = []
    current_start: list[GameState] = []
    original_call = fuzz._Probe.__call__
    original_start = fuzz._Probe.start

    def recording_call(self: Any, action: Any) -> None:
        current_log.append(json.dumps(action.model_dump(mode="json"), sort_keys=True))
        original_call(self, action)

    def recording_start(self: Any, state: GameState) -> None:
        current_start.append(state.clone())
        original_start(self, state)

    monkeypatch.setattr(fuzz._Probe, "__call__", recording_call)
    monkeypatch.setattr(fuzz._Probe, "start", recording_start)

    def play(seed: int) -> tuple[list[str], GameState]:
        current_log.clear()
        current_start.clear()
        result = run_game(
            registry,
            seed,
            from_save=str(snapshot_save["path"]),
            from_seq=snapshot_save["late_seq"],
            rounds=1,
            scenario="random",
            web_data_every=1000,
            roundtrip_every=1000,
        )
        assert result.failure is None, result.failure
        assert current_start, "the probe never baselined on the injected snapshot"
        return list(current_log), current_start[0]

    log_one, start_one = play(1)
    log_two, start_two = play(2)

    assert start_one.rng_seed == 1 and start_one.rng_counter == 0
    assert start_two.rng_seed == 2 and start_two.rng_counter == 0
    assert all(
        player.control_type is ControlType.BOT and not player.bot_autonomy
        for player in start_one.players.values()
    )
    assert log_one != log_two


def test_from_round_picks_first_snapshot_at_or_after_round(
    snapshot_save: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """(c) ``--from-round`` selects the first snapshot whose round is >= R (CLI wiring too)."""
    path = Path(snapshot_save["path"])
    seq_one, state_one, _grid_one = fuzz.load_snapshot(path, round_number=1)
    assert seq_one == 1 and state_one.round_number == 1

    seq_two, state_two, _grid_two = fuzz.load_snapshot(path, round_number=2)
    assert seq_two == snapshot_save["round_two_seq"]
    assert state_two.round_number == 2
    # The later round-2 snapshot (seq 3) is current but is not the first one at round >= 2.
    current_seq, current_state, _grid_current = fuzz.load_snapshot(path)
    assert current_seq == snapshot_save["late_seq"]
    assert current_state.round_number == 2

    captured: dict[str, Any] = {}

    def fake_run_game(game_registry: Any, seed: int, **kwargs: Any) -> GameResult:
        captured.update(kwargs)
        captured["seed"] = seed
        return GameResult(seed=seed, factions=[])

    monkeypatch.setattr(fuzz, "run_game", fake_run_game)
    assert main([
        "--from-saves", str(path), "--from-round", "2", "--games", "1",
        "--rounds", "1", "--seed", "7", "--scenario", "random", "--out", str(tmp_path),
    ]) == 0
    assert captured["seed"] == 7
    assert captured["from_save"] == str(path)
    assert captured["from_round"] == 2


def test_corrupt_save_is_reported_load_failure(
    tmp_path: Path, registry: StaticDataRegistry
) -> None:
    """(d) A corrupt ``.db`` is its own failure kind; the run reports it and continues."""
    folder = tmp_path / "broken"
    (folder / "nested").mkdir(parents=True)
    (folder / "a.db").write_bytes(b"this is not an EventStore")
    (folder / "nested" / "b.db").write_bytes(b"this is not an EventStore either")
    assert fuzz.from_save_files(folder) == [folder / "a.db", folder / "nested" / "b.db"]

    result = run_game(registry, 1, from_save=str(folder / "a.db"), rounds=1, out_dir=tmp_path)

    assert result.failure is not None
    assert result.failure.startswith("load failure: ")
    assert result.steps == 0
    assert result.from_save == str(folder / "a.db")
    assert result.failure_file is not None
    bundle = json.loads(Path(result.failure_file).read_text(encoding="utf-8"))
    assert bundle["from_save"] == str(folder / "a.db")
    assert bundle["from_seq"] is None


def test_from_saves_directory_visits_sorted_saves_and_seeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A directory is searched recursively in sorted order; each game takes the next seed."""
    folder = tmp_path / "saves"
    (folder / "sub").mkdir(parents=True)
    (folder / "b.db").write_bytes(b"b")
    (folder / "sub" / "a.db").write_bytes(b"a")
    jobs: list[tuple[str, int]] = []

    def fake_run_game(game_registry: Any, seed: int, **kwargs: Any) -> GameResult:
        jobs.append((kwargs["from_save"], seed))
        return GameResult(seed=seed, factions=[])

    monkeypatch.setattr(fuzz, "run_game", fake_run_game)
    assert main([
        "--from-saves", str(folder), "--games", "3", "--seed", "10",
        "--scenario", "random", "--rounds", "1", "--out", str(tmp_path),
    ]) == 0
    assert jobs == [
        (str(folder / "b.db"), 10),
        (str(folder / "sub" / "a.db"), 11),
        (str(folder / "b.db"), 12),
    ]


def test_corrupt_save_run_continues_to_second_save(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "broken"
    (folder / "nested").mkdir(parents=True)
    (folder / "a.db").write_bytes(b"not an EventStore")
    (folder / "nested" / "b.db").write_bytes(b"not an EventStore either")

    assert main([
        "--from-saves", str(folder), "--games", "2", "--seed", "1",
        "--scenario", "random", "--rounds", "1", "--out", str(tmp_path),
    ]) == 1
    output = capsys.readouterr().out
    assert output.count("ERR") == 2, output
    assert "load failure" in output


def test_failure_bundle_replays_from_save(
    registry: StaticDataRegistry,
    snapshot_save: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """(e) The failure bundle stores from_save/from_seq and ``--replay-file`` reuses them."""
    path = Path(snapshot_save["path"])
    original = fuzz.check_invariants
    monkeypatch.setattr(
        fuzz, "check_invariants", lambda state, *, round_trip=True: ["forced bundle failure"]
    )
    result = run_game(
        registry,
        5,
        from_save=str(path),
        rounds=1,
        scenario="random",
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
    assert doc["from_save"] == str(path)
    assert doc["from_seq"] == snapshot_save["late_seq"]

    captured: dict[str, Any] = {}

    def fake_run_game(game_registry: Any, seed: int, **kwargs: Any) -> GameResult:
        captured.update(kwargs)
        captured["seed"] = seed
        return GameResult(seed=seed, factions=[])

    monkeypatch.setattr(fuzz, "run_game", fake_run_game)
    assert main(["--replay-file", result.failure_file, "--out", str(tmp_path)]) == 0
    assert captured["seed"] == 5
    assert captured["from_save"] == str(path)
    assert captured["from_seq"] == snapshot_save["late_seq"]

    seq, state, _grid = fuzz.load_snapshot(Path(captured["from_save"]), seq=captured["from_seq"])
    assert seq == doc["from_seq"]
    assert state.round_number == 2


def test_load_snapshot_never_modifies_source(
    tmp_path: Path, snapshot_save: dict[str, Any]
) -> None:
    """Loading copies the save first, so even an old-schema migration leaves the source intact."""
    old = tmp_path / "old_schema.db"
    _write_old_schema_save(old, snapshot_save["state_json"], snapshot_save["map_json"])
    source = Path(snapshot_save["path"])
    for path in (source, old):
        before_bytes = path.read_bytes()
        before_mtime = path.stat().st_mtime_ns
        seq, state, grid = fuzz.load_snapshot(path)
        assert seq >= 1 and state.players and grid.positions
        assert path.read_bytes() == before_bytes
        assert path.stat().st_mtime_ns == before_mtime


def test_missing_save_path_is_load_failure_without_creating_file(
    tmp_path: Path, registry: StaticDataRegistry
) -> None:
    """A nonexistent save path is a load failure and never creates a new .db file."""
    missing = tmp_path / "missing.db"
    with pytest.raises(FileNotFoundError):
        fuzz.load_snapshot(missing)
    assert not missing.exists()

    result = run_game(registry, 1, from_save=str(missing), rounds=1)
    assert result.failure is not None
    assert result.failure.startswith("load failure: ")
    assert result.steps == 0
    assert not missing.exists()


@pytest.mark.parametrize("kind", ["missing", "broken"])
def test_save_without_or_broken_map_meta_is_load_failure(
    tmp_path: Path,
    registry: StaticDataRegistry,
    snapshot_save: dict[str, Any],
    kind: str,
) -> None:
    """A save must carry usable MAP_META_KEY metadata; absent/broken is a reported load failure."""
    path = tmp_path / f"{kind}_map.db"
    shutil.copyfile(Path(snapshot_save["path"]), path)
    connection = sqlite3.connect(path)
    try:
        if kind == "missing":
            connection.execute("DELETE FROM meta WHERE key = ?", (MAP_META_KEY,))
        else:
            connection.execute(
                "UPDATE meta SET value = ? WHERE key = ?", ("{not json", MAP_META_KEY)
            )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(ValueError, match="map"):
        fuzz.load_snapshot(path)
    result = run_game(registry, 1, from_save=str(path), rounds=1)
    assert result.failure is not None
    assert result.failure.startswith("load failure: ")
    assert "map" in result.failure.lower()


def test_from_round_beyond_last_snapshot_uses_last(snapshot_save: dict[str, Any]) -> None:
    """A save that never reached --from-round R falls back to its last snapshot."""
    seq, state, _grid = fuzz.load_snapshot(
        Path(snapshot_save["path"]), round_number=99
    )
    assert seq == snapshot_save["late_seq"]
    assert state.round_number == 2


def test_same_seed_from_save_reproduces_the_game(
    registry: StaticDataRegistry,
    snapshot_save: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Same seed + same snapshot plays the identical action stream."""
    current_log: list[str] = []
    original_call = fuzz._Probe.__call__

    def recording_call(self: Any, action: Any) -> None:
        current_log.append(json.dumps(action.model_dump(mode="json"), sort_keys=True))
        original_call(self, action)

    monkeypatch.setattr(fuzz._Probe, "__call__", recording_call)

    def play() -> tuple[list[str], int, Any]:
        current_log.clear()
        result = run_game(
            registry,
            7,
            from_save=str(snapshot_save["path"]),
            from_seq=snapshot_save["late_seq"],
            rounds=1,
            scenario="random",
            web_data_every=1000,
            roundtrip_every=1000,
        )
        assert result.failure is None, result.failure
        return list(current_log), result.steps, result.kinds

    first = play()
    second = play()

    assert first[0] == second[0]
    assert first[1:] == second[1:]


def test_seats_and_from_saves_smoke(
    registry: StaticDataRegistry, snapshot_save: dict[str, Any]
) -> None:
    """``--seats`` works together with a snapshot start."""
    result = run_game(
        registry,
        4,
        from_save=str(snapshot_save["path"]),
        from_seq=snapshot_save["late_seq"],
        rounds=1,
        scenario="random",
        seats="random,catalog",
        iterations=1,
        web_data_every=1000,
        roundtrip_every=1000,
    )

    assert result.failure is None, result.failure
    assert result.steps >= 1
    assert result.resolved["seats"] == ["random", "catalog"]


def test_corpus_entry_replays_the_exact_snapshot_seq(
    registry: StaticDataRegistry,
    snapshot_save: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``record_failures`` keeps from_seq; ``--corpus`` replays that exact snapshot."""
    path = Path(snapshot_save["path"])
    original = fuzz.check_invariants
    monkeypatch.setattr(
        fuzz, "check_invariants", lambda state, *, round_trip=True: ["forced corpus failure"]
    )
    result = run_game(
        registry,
        6,
        from_save=str(path),
        from_round=2,
        rounds=1,
        scenario="random",
        web_data_every=1000,
        roundtrip_every=1000,
    )
    monkeypatch.setattr(fuzz, "check_invariants", original)

    assert result.failure is not None
    assert result.params["from_round"] == 2
    assert result.params["from_seq"] == snapshot_save["round_two_seq"]

    corpus = tmp_path / "seeds.json"
    assert fuzz.record_failures([result], None, corpus) == 1
    entry = fuzz.load_corpus(corpus)[0]
    assert entry["params"]["from_save"] == str(path)
    assert entry["params"]["from_round"] == 2
    assert entry["params"]["from_seq"] == snapshot_save["round_two_seq"]

    captured: dict[str, Any] = {}

    def fake_run_game(game_registry: Any, seed: int, **kwargs: Any) -> GameResult:
        captured.update(kwargs)
        captured["seed"] = seed
        return GameResult(seed=seed, factions=[])

    monkeypatch.setattr(fuzz, "run_game", fake_run_game)
    monkeypatch.setattr(fuzz, "load_corpus", lambda *args, **kwargs: [entry])
    assert main(["--corpus", "--out", str(tmp_path)]) == 0
    assert captured["from_save"] == str(path)
    assert captured["from_round"] == 2
    assert captured["from_seq"] == snapshot_save["round_two_seq"]
