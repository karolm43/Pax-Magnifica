"""Playtest mode (T-0745): live invariants + stall watchdog writes auto bug reports."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api import __main__ as main_module
from src.api import playtest_watch
from src.core.game_state import GameState, Phase, PlayerState, TimingWindow, WindowType


def _state(
    round_number: int = 1,
    *,
    commodities: int = 0,
    active_player_id: str | None = "p1",
    speaker_id: str | None = "p1",
    pending_window: TimingWindow | None = None,
) -> GameState:
    return GameState(
        round_number=round_number,
        phase=Phase.ACTION,
        active_player_id=active_player_id,
        speaker_id=speaker_id,
        seating_order=["p1", "p2"],
        pending_window=pending_window,
        players={
            "p1": PlayerState(
                player_id="p1", faction="arborec", color="green", commodities=commodities
            ),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )


def _stalled() -> GameState:
    """A started game whose REACTION window has no current responder and nobody is active."""
    return _state(
        round_number=3,
        active_player_id=None,
        speaker_id=None,
        pending_window=TimingWindow(window_type=WindowType.REACTION, queue=[]),
    )


def _build_app(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *flags: str
) -> tuple[FastAPI, Path]:
    reports = tmp_path / "bug_reports"
    monkeypatch.setattr(main_module, "SAVES_DIR", tmp_path / "saves")
    monkeypatch.setattr(main_module, "BUG_REPORTS_DIR", reports)
    args = main_module.build_parser().parse_args(
        ["--no-bots", "--save", str(tmp_path / "game.db"), *flags]
    )
    return main_module.build_server_app(args, public_port=5173), reports


def _folders(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(p for p in root.iterdir() if p.is_dir())


def test_cli_flags_default_to_playtest_on() -> None:
    parser = main_module.build_parser()
    assert parser.parse_args([]).playtest is True
    assert parser.parse_args(["--playtest"]).playtest is True
    assert parser.parse_args(["--no-playtest"]).playtest is False


def test_breach_writes_one_folder_with_before_state(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app, reports = _build_app(monkeypatch, tmp_path)  # default: playtest on
    with TestClient(app) as client:
        healthy = client.put("/state", json=_state().model_dump(mode="json"))
        assert healthy.status_code == 200, healthy.text
        assert _folders(reports) == []

        broken = client.put(
            "/state", json=_state(round_number=2, commodities=-1).model_dump(mode="json")
        )
        assert broken.status_code == 200, broken.text

    folders = _folders(reports)
    assert len(folders) == 1
    folder = folders[0]
    assert (folder / "report.md").is_file()
    assert (folder / "state.json").is_file()
    assert (folder / "state_before.json").is_file()
    assert "auto: invariant - p1: commodities is negative (-1)" in (
        folder / "report.md"
    ).read_text(encoding="utf-8")
    client_json = json.loads((folder / "client.json").read_text(encoding="utf-8"))
    assert client_json["auto"] is True
    assert client_json["kind"] == "invariant"
    assert json.loads((folder / "state.json").read_text(encoding="utf-8"))["round_number"] == 2
    assert (
        json.loads((folder / "state_before.json").read_text(encoding="utf-8"))["round_number"]
        == 1
    )


def test_same_breach_twice_writes_one_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app, reports = _build_app(monkeypatch, tmp_path)
    broken = _state(round_number=2, commodities=-1).model_dump(mode="json")
    with TestClient(app) as client:
        for _ in range(2):
            res = client.put("/state", json=broken)
            assert res.status_code == 200, res.text
    assert len(_folders(reports)) == 1


def test_healthy_commit_writes_no_report(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app, reports = _build_app(monkeypatch, tmp_path)
    with TestClient(app) as client:
        for round_number in (1, 2):
            res = client.put(
                "/state",
                json=_state(
                    round_number=round_number, commodities=3, pending_window=None
                ).model_dump(mode="json"),
            )
            assert res.status_code == 200, res.text
    assert _folders(reports) == []


def test_stalled_state_writes_one_report(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app, reports = _build_app(monkeypatch, tmp_path)
    with TestClient(app) as client:
        res = client.put("/state", json=_stalled().model_dump(mode="json"))
        assert res.status_code == 200, res.text
    folders = _folders(reports)
    assert len(folders) == 1
    folder = folders[0]
    report = (folder / "report.md").read_text(encoding="utf-8")
    assert "auto: stall - phase ACTION" in report
    assert "window REACTION" in report
    assert (folder / "state_before.json").is_file()
    client_json = json.loads((folder / "client.json").read_text(encoding="utf-8"))
    assert client_json["auto"] is True
    assert client_json["kind"] == "stall"


def test_no_playtest_writes_no_report(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app, reports = _build_app(monkeypatch, tmp_path, "--no-playtest")
    with TestClient(app) as client:
        res = client.put(
            "/state", json=_state(round_number=2, commodities=-1).model_dump(mode="json")
        )
        assert res.status_code == 200, res.text
        stalled = client.put("/state", json=_stalled().model_dump(mode="json"))
        assert stalled.status_code == 200, stalled.text
    assert _folders(reports) == []


def test_watcher_exception_does_not_fail_the_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def explode(*_args: object, **_kwargs: object) -> Path:
        raise RuntimeError("watcher boom")

    monkeypatch.setattr(playtest_watch, "write_bug_report", explode)
    app, reports = _build_app(monkeypatch, tmp_path)
    with TestClient(app) as client, caplog.at_level(logging.WARNING):
        res = client.put(
            "/state", json=_state(round_number=2, commodities=-1).model_dump(mode="json")
        )
    assert res.status_code == 200, res.text
    assert _folders(reports) == []
    assert any("Playtest watcher failed" in record.getMessage() for record in caplog.records)
