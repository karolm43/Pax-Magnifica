"""Board states for the window screenshot sweep (T-0455).

One scenario with no component coverage of its own (hence no ``@covers``): the
acting player's command pools are edited to high counts (16 fleet, 8 tactic,
6 strategy, 16 reinforcements - the T-0444 pile cases), a Trade primary opens
the ordinary strategy-secondary decision window, and the state is snapshotted
under its own suffixed key (``pendingWindow=STRATEGY_SECONDARY|board=heavy-tokens``)
so the sweep merge can never prune it in favour of two ordinary saves of the
same window. The sweep (``frontend/e2e/audit/windows.audit.ts``) opens the
Player tab for that key, so the shot shows the command-sheet piles.

Dedicated sink (Attempt 2): this scenario must dump ONLY the suffixed key. The
harness's automatic snapshots write ordinary keys (setup, phase, ...) and on
merge they could displace other scenarios' saves of those plain keys, so the
automatic dumps are confined to a scratch root that is never merged (the two
snapshots ``Flow.__init__`` takes before the test can intervene land there),
suppressed outright for the rest of the scenario (``flow._windows = None``),
and the one real snapshot goes through a dedicated ``FlowWindows`` sink rooted
at the dump directory a rebuild merges. ``test_full_dump_run_...`` proves a
dump run of this scenario writes nothing else.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow
from tests.window_dump import CONTENT, ENV_VAR, FlowWindows, merge, root_from_env

HEAVY_TOKEN_SUFFIX = "board=heavy-tokens"
"""Key suffix every heavy-token board snapshot carries (T-0455)."""

EXPECTED_KEY = f"pendingWindow=STRATEGY_SECONDARY|{HEAVY_TOKEN_SUFFIX}"
"""The index key the sweep looks for (``AUDIT_ONLY=heavy-tokens``)."""

POOLS = {"tactical_cc": 8, "fleet_cc": 16, "strategic_cc": 6, "cc_reinf": 16}
"""The high pool counts from the ticket (16 fleet / 8 tactic / 6 strategy)."""


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _run_heavy_token_scenario(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch, *,
    automatic_root: Path, sink_root: Path,
) -> FlowWindows:
    """Plays the heavy-token scenario; returns the dedicated sink that dumped it.

    Automatic harness dumps are confined to ``automatic_root`` (a scratch dir no
    merge ever reads) and then suppressed (``flow._windows = None``); the single
    snapshot written to ``sink_root`` is the suffixed heavy-token save.
    """
    monkeypatch.setenv(ENV_VAR, str(automatic_root))
    flow = Flow(registry, "sol")
    try:
        flow._windows = None  # noqa: SLF001 - suppress the automatic dumps (Attempt 2)
        flow.player(lambda p: p.update(strategy_cards=[5], trade_goods=20, **POOLS))
        flow.post("/strategy/play", {"player_id": flow.me, "initiative": 5})
        if flow.state()["pending_strategy"] is not None:
            flow.post("/strategy/primary-step", {
                "player_id": flow.me, "payload": {"players": []},
            })

        state = flow.state()
        window = state["pending_window"]
        assert window is not None, state
        assert window["window_type"] == "STRATEGY_SECONDARY", window
        me = state["players"][flow.me]
        assert {field: me[field] for field in POOLS} == POOLS, me

        # The Trade primary paid out trade goods on top of the edited 20; put the
        # pile back at the T-0444 count (a God-Mode edit is allowed in tests).
        flow.player(lambda p: p.update(trade_goods=20))
        state = flow.state()
        assert state["pending_window"]["window_type"] == "STRATEGY_SECONDARY", state
        me = state["players"][flow.me]
        assert {field: me[field] for field in POOLS} == POOLS, me
        assert me["trade_goods"] == 20, me

        sink = FlowWindows(sink_root)
        sink.snapshot(
            GameState.model_validate(flow.state()), flow.registry,
            step=flow._steps, app=flow.app,  # noqa: SLF001 - the harness's own counters
            key_suffix=HEAVY_TOKEN_SUFFIX,
        )
        assert set(sink.entries) == {EXPECTED_KEY}, sorted(sink.entries)
        entry = sink.entries[EXPECTED_KEY]
        assert entry["segments"]["board"] == "heavy-tokens", entry
        assert entry["segments"]["pendingWindow"] == "STRATEGY_SECONDARY", entry
        assert (sink.root / CONTENT / str(entry["file"])).is_file(), entry
        return sink
    finally:
        flow.close()


def test_heavy_token_board_state_opens_a_window_and_snapshots_under_its_own_key(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pools at high counts, a secondary window open, one suffixed snapshot kept.

    With ``CUSTODIAN_DUMP_WINDOWS`` set (a full flows rebuild) the dedicated sink
    is rooted at that directory, so the suffixed save joins the rebuild; without
    it the sink is a scratch dir whose merge is asserted here.
    """
    dump_root = root_from_env()
    sink = _run_heavy_token_scenario(
        registry, monkeypatch,
        automatic_root=tmp_path / "automatic",
        sink_root=dump_root if dump_root is not None else tmp_path / "dedicated",
    )
    if dump_root is None:
        index = json.loads(merge(sink.root).read_text(encoding="utf-8"))
        assert set(index["keys"]) == {EXPECTED_KEY}, sorted(index["keys"])
        assert index["keys"][EXPECTED_KEY]["files"] == [
            sink.entries[EXPECTED_KEY]["file"]
        ], index["keys"]


def test_full_dump_run_writes_only_the_heavy_token_key(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dump run of this scenario writes ONLY the ``board=heavy-tokens`` key (Attempt 2).

    ``sink_root`` is the directory a full flows rebuild merges; after merging it,
    its index holds exactly the suffixed key and exactly one save on disk - the
    automatic dumps went to the never-merged scratch root, so this scenario can
    never displace another scenario's ordinary-key saves.
    """
    dump_root = tmp_path / "full-dump"
    sink = _run_heavy_token_scenario(
        registry, monkeypatch,
        automatic_root=tmp_path / "automatic",
        sink_root=dump_root,
    )
    index = json.loads(merge(dump_root).read_text(encoding="utf-8"))
    assert set(index["keys"]) == {EXPECTED_KEY}, sorted(index["keys"])
    on_disk = {path.name for path in (dump_root / CONTENT).glob("*.db")}
    assert on_disk == {str(sink.entries[EXPECTED_KEY]["file"])}, sorted(on_disk)
