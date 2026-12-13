"""Flow scenarios leave one loadable game per decision window (T-0258).

``CUSTODIAN_DUMP_WINDOWS=<dir>`` makes ``tests/factions/flow_harness.py`` save the game at every
decision-window key a scenario reaches, in the fuzzer's key/save/index format (T-0252). Here: one
scenario with the variable set writes a loadable save per key plus the merged index; two sinks -
in one test or in two xdist workers - never share a file; the merge never touches another content
folder, reports an unreadable sidecar and records a failed snapshot instead of failing the
scenario; with the variable unset (or ``0``) nothing is written at all.
"""

from __future__ import annotations

import itertools
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

import tests.window_dump as window_dump
from src.api.app import create_app
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from tests.engine.fuzz import WINDOW_SURFACES, decision_window
from tests.factions.flow_harness import Flow
from tests.window_dump import (
    CONTENT,
    ENV_VAR,
    ERRORS_FILE,
    FlowWindows,
    current_node,
    merge,
    node_slug,
    root_from_env,
)

NODE_PREFIX = "tests/test_flow_window_dump.py::test_a_name_that_is_long_enough_to_be_cut_at_sixty"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _worker_first_sink(
    monkeypatch: pytest.MonkeyPatch, root: Path, node: str
) -> FlowWindows:
    """A sink as a fresh worker process would create it: its serial counter starts at 1."""
    monkeypatch.setattr(window_dump, "_SERIAL", itertools.count(1))
    return FlowWindows(root, node)


def test_variable_set_writes_a_loadable_save_per_window(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    node = current_node()
    flow = Flow(registry, "letnev")
    flow.player(lambda p: p.update(trade_goods=2))
    flow.space_combat({"dreadnought": 2}, {"cruiser": 2})
    flow.fight(stop=lambda: flow.battle().get("step") == "ROLL")

    index_path = merge(tmp_path)
    index = json.loads(index_path.read_text(encoding="utf-8"))

    assert index_path == tmp_path / CONTENT / "index.json"
    keys: dict[str, dict[str, Any]] = index["keys"]
    assert keys, "the scenario reached no decision window"
    # The scenario starts in setup and fights: both surfaces must be there. Named through the
    # ``segments`` of the key (surface field -> value), so a rename of a value or a new surface
    # order in the fuzzer's key does not break this test.
    assert any("setup" in entry["segments"] for entry in keys.values()), keys
    assert any("activeCombat" in entry["segments"] for entry in keys.values()), keys
    for key, entry in keys.items():
        assert entry["seat"], (key, entry)  # a screenshot sweep needs the deciding seat
        assert set(entry["segments"]) <= set(WINDOW_SURFACES), (key, entry["segments"])
        variants = entry["variants"]
        assert isinstance(variants, list) and variants, (key, entry)
        # The full node id, not the file-name slug: the report groups by test.
        assert {v["scenario"] for v in variants} == {node}, (key, variants)
        assert {v["game_content"] for v in variants} == {"official"}, (key, variants)
        assert {v["content"] for v in variants} == {CONTENT}, (key, variants)
        for name in entry["files"]:
            assert (tmp_path / CONTENT / str(name)).is_file(), (key, name)

    # Every saved key opens through POST /saves/load and shows the same window again.
    saves = tmp_path / "saves"
    saves.mkdir()
    for key, entry in keys.items():
        name = str(entry["files"][0])
        shutil.copy2(tmp_path / CONTENT / name, saves / name)
        app = create_app(registry=registry, saves_dir=saves)
        resp = TestClient(app).post("/saves/load", json={"name": name})
        assert resp.status_code == 200, (key, resp.text)
        loaded = app.state.ctx.service.current_state()
        assert str(entry["seat"]) in loaded.players, (key, entry["seat"])
        # Re-key with the game's OWN registry (``ctx`` resolves it from the content set).
        window = decision_window(loaded, app.state.ctx.registry)
        assert window is not None, (key, name)
        assert window.key == key, (key, window.key)


def test_two_flows_under_one_test_keep_their_own_saves(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Seeded retry loops build many ``Flow``s per node: no save may lose its index entry."""
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    sinks: list[FlowWindows] = []
    for faction, situation in (("letnev", "invasion"), ("hacan", "combat")):
        flow = Flow(registry, faction)
        flow.player(lambda p: p.update(trade_goods=1))
        if situation == "invasion":
            flow.ground_combat()
        else:
            flow.space_combat({"dreadnought": 1}, {"cruiser": 1})
        assert flow._windows is not None  # noqa: SLF001 - the white-box subject of this test
        sinks.append(flow._windows)  # noqa: SLF001

    index = json.loads(merge(tmp_path).read_text(encoding="utf-8"))
    assert index["keys"]
    in_index = {name for entry in index["keys"].values() for name in entry["files"]}
    on_disk = {path.name for path in (tmp_path / CONTENT).glob("*.db")}

    assert on_disk == in_index, sorted(on_disk ^ in_index)
    # Each Flow really contributed: two distinct sinks, and every key either of them reached made
    # it into the index (no sink silently lost its sidecar to the other one).
    assert len({sink.tag for sink in sinks}) == 2
    for sink in sinks:
        assert sink.entries, "a Flow reached no window at all"
        lost = set(sink.entries) - set(index["keys"])
        assert not lost, sorted(lost)


def test_flow_row_has_the_fuzzer_entry_fields(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The flow entry is the fuzzer's entry (T-0252) plus ``game_content`` only.

    A field the fuzzer adds to ``WindowDump.entries`` must break this test: the flow row is built
    by hand in ``tests/window_dump.py`` and may not quietly drift from the index format.
    """
    from tests.engine.driver import BotTable
    from tests.engine.fuzz import WindowDump

    probe = BotTable(registry, ["sol", "hacan"], seed=7)
    dump = WindowDump(
        directory=tmp_path / "fuzz", content="official", seed=3, scenario="probe",
        factions=["sol", "hacan"],
    )
    dump.maybe(probe.state, probe, 0)
    assert dump.entries, "the fuzzer probe state opened no window"
    fuzz_fields = set(next(iter(dump.entries.values())))

    monkeypatch.setenv(ENV_VAR, str(tmp_path / "flows"))
    flow = Flow(registry, "letnev")
    flow.player(lambda p: p.update(trade_goods=1))
    flow.space_combat({"dreadnought": 1}, {"cruiser": 1})
    index = json.loads(merge(tmp_path / "flows").read_text(encoding="utf-8"))
    entry = index["keys"][next(iter(index["keys"]))]["variants"][0]

    assert fuzz_fields <= set(entry), sorted(fuzz_fields - set(entry))
    assert set(entry) - fuzz_fields == {"game_content"}, sorted(set(entry) - fuzz_fields)


def test_init_snapshots_count_their_setup_steps(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The setup and post-setup snapshots carry different steps, not ``0`` for both."""
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    flow = Flow(registry, "letnev")
    assert flow._windows is not None  # noqa: SLF001 - the white-box subject of this test
    steps = {entry["step"] for entry in flow._windows.entries.values()}  # noqa: SLF001

    assert len(steps) >= 2, steps
    assert 0 not in steps, steps


def test_key_suffix_segments_all_land_in_key_and_segments(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-0455 Attempt 2: every suffix segment lands in the key AND in ``segments``."""
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    flow = Flow(registry, "letnev")
    flow.space_combat({"dreadnought": 1}, {"cruiser": 1})
    assert flow._windows is not None  # noqa: SLF001 - the white-box subject of this test
    state = GameState.model_validate(flow.state())
    base = decision_window(state, registry)
    assert base is not None, "the combat state shows no decision window"

    flow._windows.snapshot(  # noqa: SLF001 - white-box subject
        state, registry, step=999, app=flow.app,
        key_suffix="board=heavy-tokens|variant=big",
    )

    key = f"{base.key}|board=heavy-tokens|variant=big"
    entry = flow._windows.entries[key]  # noqa: SLF001
    assert entry["segments"] == {
        **base.segment, "board": "heavy-tokens", "variant": "big",
    }, entry
    assert (tmp_path / CONTENT / str(entry["file"])).is_file(), entry

    # The merge keeps the suffixed save as its own key, next to the plain key.
    index = json.loads(merge(tmp_path).read_text(encoding="utf-8"))
    assert key in index["keys"], sorted(index["keys"])
    assert base.key in index["keys"], sorted(index["keys"])


def test_malformed_key_suffix_is_rejected_before_writing(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-0455 Attempt 2: a malformed suffix raises ValueError and writes nothing."""
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    flow = Flow(registry, "letnev")
    flow.space_combat({"dreadnought": 1}, {"cruiser": 1})
    assert flow._windows is not None  # noqa: SLF001 - the white-box subject of this test
    sink = flow._windows  # noqa: SLF001
    state = GameState.model_validate(flow.state())
    base = decision_window(state, registry)
    assert base is not None, "the combat state shows no decision window"
    before = dict(sink.entries)

    malformed = (
        "board",  # no '=' at all
        "=heavy-tokens",  # empty field
        "board=",  # empty value
        "board=heavy tokens",  # whitespace in the value
        "board=a=b",  # a second '='
        "board=a||variant=b",  # an empty segment between the pipes
        "board=a|board=b",  # a repeated field
    )
    for suffix in malformed:
        with pytest.raises(ValueError, match="malformed window key suffix"):
            sink.snapshot(state, registry, step=999, app=flow.app, key_suffix=suffix)
    clash_field = next(iter(base.segment))
    with pytest.raises(ValueError, match="already in the window key"):
        sink.snapshot(
            state, registry, step=999, app=flow.app, key_suffix=f"{clash_field}=other",
        )
    assert sink.entries == before, "a rejected suffix must not record an entry"


def test_node_ids_sharing_a_prefix_get_distinct_files(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two xdist workers can run tests whose 60-char slug is identical: files must still differ."""
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    nodes = [f"{NODE_PREFIX}_one", f"{NODE_PREFIX}_two"]
    assert node_slug(nodes[0]) == node_slug(nodes[1]) != nodes[0], "the prefix does not collide"
    # Each worker process starts its sink serial at 1, so the first sink of each test would carry
    # the same number: the digest of the full node id has to keep them apart.
    first = _worker_first_sink(monkeypatch, tmp_path, nodes[0])
    second = _worker_first_sink(monkeypatch, tmp_path, nodes[1])
    assert first.tag != second.tag, "two workers' first sink got the same file name"

    for node in nodes:
        monkeypatch.setenv("PYTEST_CURRENT_TEST", f"{node} (call)")
        flow = Flow(registry, "letnev")  # same faction + seed: the very same window keys
        flow.player(lambda p: p.update(trade_goods=1))
        flow.space_combat({"dreadnought": 1}, {"cruiser": 1})
        flow.close()

    index = json.loads(merge(tmp_path).read_text(encoding="utf-8"))
    assert index["keys"]
    assert {v["scenario"] for e in index["keys"].values() for v in e["variants"]} == set(nodes)
    for key, entry in index["keys"].items():
        assert len(entry["files"]) == 2, (key, entry["files"])
        assert len({str(name).split("__")[1] for name in entry["files"]}) == 2, (key, entry)


def test_merge_leaves_another_content_index_alone(tmp_path: Path) -> None:
    """A row naming another folder must never rewrite or prune that folder's index."""
    official = tmp_path / "official"
    official.mkdir()
    (official / "keep.db").write_bytes(b"an official save")
    original = json.dumps({
        "content": "official",
        "keys": {"setup=SECRETS": {
            "files": ["keep.db"], "seat": "p1", "seats": ["p1"], "step": 0, "round": 1,
            "phase": "STRATEGY", "segments": {"setup": "SECRETS"},
            "variants": [{
                "file": "keep.db", "seed": 7, "scenario": "official", "content": "official",
                "factions": ["sol"], "seat": "p1", "seats": ["p1"], "step": 0, "round": 1,
                "phase": "STRATEGY", "segments": {"setup": "SECRETS"},
            }],
        }},
    })
    (official / "index.json").write_text(original, encoding="utf-8")

    sidecars = tmp_path / CONTENT / "_windows"
    sidecars.mkdir(parents=True)
    row = {
        "key": "setup=SECRETS", "file": "stray.db", "seed": 0, "scenario": "a flow",
        "factions": ["letnev"], "seat": "p1", "seats": ["p1"], "step": 1, "round": 1,
        "phase": "STRATEGY", "segments": {"setup": "SECRETS"}, "content": "official",
    }
    (sidecars / "stray.json").write_text(json.dumps({"windows": [row]}), encoding="utf-8")

    index = json.loads(merge(tmp_path).read_text(encoding="utf-8"))

    assert (official / "index.json").read_text(encoding="utf-8") == original
    assert sorted(path.name for path in official.iterdir()) == ["index.json", "keep.db"]
    assert index["content"] == CONTENT
    assert index["keys"] == {}, "a row of another content set reached the flows index"


def test_merge_reports_a_truncated_sidecar(tmp_path: Path) -> None:
    """One killed worker leaves half a JSON file; the merge reports it and keeps going."""
    sidecars = tmp_path / CONTENT / "_windows"
    sidecars.mkdir(parents=True)
    (sidecars / "zz-broken.json").write_text('{"scenario": "x", "windows": [', encoding="utf-8")

    path = merge(tmp_path)  # must not raise

    assert path == tmp_path / CONTENT / "index.json"
    report = json.loads((tmp_path / CONTENT / ERRORS_FILE).read_text(encoding="utf-8"))
    assert any("zz-broken.json" in str(e["scenario"]) for e in report["errors"]), report
    assert any("unreadable sidecar" in str(e["error"]) for e in report["errors"]), report


def test_a_snapshot_failure_is_recorded_not_raised(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A broken snapshot may not turn a scenario red: it lands in the dump-errors report."""
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    node = current_node()

    def boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("snapshot exploded")

    monkeypatch.setattr(FlowWindows, "snapshot", boom)
    flow = Flow(registry, "letnev")
    flow.player(lambda p: p.update(trade_goods=1))
    flow.space_combat({"dreadnought": 1}, {"cruiser": 1})  # posts many steps, each failing to dump
    assert flow.state()["players"], "the scenario itself must keep running"

    merge(tmp_path)
    report = json.loads((tmp_path / CONTENT / ERRORS_FILE).read_text(encoding="utf-8"))
    errors = report["errors"]
    assert errors, report
    assert {error["scenario"] for error in errors} == {node}, errors
    assert all("snapshot exploded" in str(error["error"]) for error in errors), errors


def test_variable_unset_writes_nothing(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    with Flow(registry, "letnev") as first:
        first.player(lambda p: p.update(trade_goods=1))
        first.space_combat({"dreadnought": 1}, {"cruiser": 1})
    before = {path.relative_to(tmp_path): path.read_bytes() for path in tmp_path.rglob("*")
              if path.is_file()}
    assert before, "the variable was set and nothing was saved"

    monkeypatch.delenv(ENV_VAR)
    assert root_from_env() is None
    monkeypatch.setenv(ENV_VAR, "   ")  # blank is off, not the repo root
    assert root_from_env() is None
    # Another faction and another situation: keys this test has not saved yet, so an unconditional
    # dump would add files (or rewrite the sidecar) and change the snapshot below.
    with Flow(registry, "hacan") as second:
        second.player(lambda p: p.update(trade_goods=1))
        second.ground_combat()
    assert {path.relative_to(tmp_path): path.read_bytes() for path in tmp_path.rglob("*")
            if path.is_file()} == before

    monkeypatch.setenv(ENV_VAR, "0")  # "0" is off too, not a directory named 0
    assert root_from_env() is None
    with Flow(registry, "letnev") as third:
        assert third._windows is None  # noqa: SLF001 - no sink may exist at all
        third.player(lambda p: p.update(trade_goods=1))
        third.space_combat({"dreadnought": 1}, {"cruiser": 1})
    assert {path.relative_to(tmp_path): path.read_bytes() for path in tmp_path.rglob("*")
            if path.is_file()} == before
    assert not (tmp_path / "0").exists()
