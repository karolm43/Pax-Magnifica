"""Playtest mode (T-0745): live invariants + stall watchdog writes auto bug reports."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from src.api import __main__ as main_module
from src.api import playtest_watch
from src.api.app import _PlaytestRequestCapture, create_app
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.event_store import EventStore
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    ReactionPause,
    TimingWindow,
    WindowType,
)
from src.core.registry import StaticDataRegistry

HOST = "host-token-for-tests"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}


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


def _watched_app(
    tmp_path: Path,
    state: GameState,
    *,
    network: bool = False,
    now: float = 1_700_000_000.0,
) -> tuple[FastAPI, Path]:
    """An app starting in ``state`` with a playtest watcher installed (like ``__main__``)."""
    reports = tmp_path / "bug_reports"
    app = create_app(
        registry=StaticDataRegistry(),
        store=EventStore(":memory:"),
        initial_state=state,
        now=lambda: now,
        network=network,
        host_token=HOST,
        bug_reports_dir=reports,
    )
    ctx = app.state.ctx
    ctx.service.set_playtest_watch(
        playtest_watch.PlaytestWatch(
            root=reports,
            registry=lambda: ctx.registry,
            save_name=lambda: ctx.save_name,
            now=ctx.service.now,
            history=lambda limit: [
                (seq, label, author)
                for seq, label, author, _state in ctx.service.recent_steps(limit)
            ],
        )
    )
    return app, reports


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


def test_breach_from_post_records_request_json(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app, reports = _build_app(monkeypatch, tmp_path)
    broken = _state(round_number=2, commodities=-1)
    patch = {
        "round_number": 2,
        "players": {pid: p.model_dump(mode="json") for pid, p in broken.players.items()},
    }
    with TestClient(app) as client:
        healthy = client.put("/state", json=_state().model_dump(mode="json"))
        assert healthy.status_code == 200, healthy.text
        res = client.post(
            "/god-mode/patch", json=patch, headers={"X-Actor-Id": "p1"}
        )
        assert res.status_code == 200, res.text
        assert res.json()["state"]["round_number"] == 2
        assert res.json()["state"]["players"]["p1"]["commodities"] == -1

    folders = _folders(reports)
    assert len(folders) == 1
    folder = folders[0]
    assert (folder / "state_before.json").is_file()
    request = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    assert request == {
        "method": "POST",
        "path": "/god-mode/patch",
        "actor": "p1",
        "body": patch,
    }


def test_commit_outside_a_request_writes_null_request_json(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app, reports = _build_app(monkeypatch, tmp_path)
    with TestClient(app) as client:
        healthy = client.put("/state", json=_state().model_dump(mode="json"))
        assert healthy.status_code == 200, healthy.text
        # Like a bot turn: the commit happens on the server, not inside an HTTP request.
        app.state.ctx.service.replace_state(
            _state(round_number=2, commodities=-1), label="test:bot"
        )
    folders = _folders(reports)
    assert len(folders) == 1
    raw = (folders[0] / "request.json").read_text(encoding="utf-8")
    assert json.loads(raw) is None


def _asgi_scope() -> dict[str, Any]:
    service = SimpleNamespace(playtest_watch_active=True)
    app = SimpleNamespace(state=SimpleNamespace(ctx=SimpleNamespace(service=service)))
    return {"type": "http", "method": "POST", "path": "/probe", "app": app}


async def _run_probe(messages: list[Message]) -> dict[str, object]:
    """Drives ``_PlaytestRequestCapture`` with ``messages`` and a body-reading downstream app."""
    pending = list(messages)

    async def receive() -> Message:
        if pending:
            return pending.pop(0)
        return {"type": "http.disconnect"}

    seen: dict[str, object] = {}

    async def downstream(scope: Scope, receive: Receive, send: Send) -> None:
        del scope, send
        data = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.request":
                data.extend(message.get("body", b""))
                if not message.get("more_body", False):
                    break
            elif message["type"] == "http.disconnect":
                break
        info = playtest_watch.current_request.get()
        seen["length"] = len(data)
        seen["sha256"] = hashlib.sha256(bytes(data)).hexdigest()
        seen["request"] = None if info is None else info.to_json()

    async def send(_message: Message) -> None:
        return None

    await _PlaytestRequestCapture(downstream)(_asgi_scope(), receive, send)
    return seen


def test_capture_replays_multi_chunk_body_and_truncates() -> None:
    chunks = [
        (b"a" * 70_000, True),
        (b"b" * 50_000, True),
        (b"c" * 50_000, True),
        (b"d" * 30_000, False),
    ]
    full = b"".join(chunk for chunk, _more in chunks)
    messages: list[Message] = [
        {"type": "http.request", "body": chunk, "more_body": more}
        for chunk, more in chunks
    ]
    expected = playtest_watch.REQUEST_BODY_LIMIT
    seen = asyncio.run(_run_probe(messages))
    assert seen["length"] == len(full)
    assert seen["sha256"] == hashlib.sha256(full).hexdigest()
    assert seen["request"] == {
        "method": "POST",
        "path": "/probe",
        "actor": None,
        "body": {
            "_truncated": True,
            "prefix": full[:expected].decode("utf-8", errors="replace"),
        },
    }
    assert playtest_watch.current_request.get() is None


def test_capture_replays_partial_body_before_disconnect() -> None:
    seen = asyncio.run(
        _run_probe(
            [
                {"type": "http.request", "body": b"abc", "more_body": True},
                {"type": "http.disconnect"},
            ]
        )
    )
    assert seen["length"] == 3
    assert seen["sha256"] == hashlib.sha256(b"abc").hexdigest()
    assert seen["request"] == {
        "method": "POST",
        "path": "/probe",
        "actor": None,
        "body": "abc",
    }


def test_capture_is_inactive_when_playtest_is_off(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import src.api.app as app_module

    app, _reports = _build_app(monkeypatch, tmp_path, "--no-playtest")

    def refuse(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("RequestInfo must not be built when playtest is off")

    monkeypatch.setattr(app_module, "RequestInfo", refuse)

    @app.post("/probe")
    def probe() -> dict[str, object]:
        info = playtest_watch.current_request.get()
        return {"request": None if info is None else info.to_json()}

    with TestClient(app) as client:
        res = client.post("/probe", json={"hello": "world"}, headers={"X-Actor-Id": "p1"})
        assert res.status_code == 200, res.text
        assert res.json() == {"request": None}


def test_capture_records_non_json_and_empty_bodies(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app, _reports = _build_app(monkeypatch, tmp_path)

    @app.post("/probe")
    def probe() -> dict[str, object]:
        info = playtest_watch.current_request.get()
        return {} if info is None else info.to_json()

    with TestClient(app) as client:
        bad = client.post(
            "/probe",
            content=b"not json",
            headers={"Content-Type": "application/json", "X-Actor-Id": "p1"},
        )
        assert bad.status_code == 200, bad.text
        assert bad.json() == {
            "method": "POST",
            "path": "/probe",
            "actor": "p1",
            "body": "not json",
        }
        empty = client.post("/probe", headers={"X-Actor-Id": "p1"})
        assert empty.status_code == 200, empty.text
        assert empty.json()["body"] is None
        # Non-JSON on a real JSON route still reaches the route's own 422.
        refused = client.post(
            "/god-mode/patch",
            content=b"not json",
            headers={"Content-Type": "application/json"},
        )
        assert refused.status_code == 422


def test_over_limit_body_is_a_truncation_marker(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app, reports = _build_app(monkeypatch, tmp_path)
    state = _state(round_number=2, commodities=-1)
    state.players["p1"].display_name = "x" * (playtest_watch.REQUEST_BODY_LIMIT * 2)
    raw = json.dumps(state.model_dump(mode="json")).encode()
    assert len(raw) > playtest_watch.REQUEST_BODY_LIMIT
    with TestClient(app) as client:
        healthy = client.put("/state", json=_state().model_dump(mode="json"))
        assert healthy.status_code == 200, healthy.text
        res = client.put(
            "/state",
            content=raw,
            headers={"Content-Type": "application/json", "X-Actor-Id": "p1"},
        )
        assert res.status_code == 200, res.text
        assert len(res.json()["state"]["players"]["p1"]["display_name"]) == len(
            state.players["p1"].display_name
        )
    folders = _folders(reports)
    assert len(folders) == 1
    request = json.loads((folders[0] / "request.json").read_text(encoding="utf-8"))
    assert request["method"] == "PUT"
    assert request["path"] == "/state"
    assert request["body"] == {
        "_truncated": True,
        "prefix": raw[: playtest_watch.REQUEST_BODY_LIMIT].decode(
            "utf-8", errors="replace"
        ),
    }


def test_network_seat_actor_is_recorded_from_identity(tmp_path: Path) -> None:
    state = _state(
        round_number=2,
        commodities=-1,
        active_player_id="p2",
        speaker_id="p2",
    )
    app, reports = _watched_app(tmp_path, state, network=True)
    with TestClient(app) as client:
        res = client.post("/network/seats", headers={SEAT_TOKEN_HEADER: HOST})
        assert res.status_code == 200, res.text
        tokens = {seat["player_id"]: seat["token"] for seat in res.json()["seats"]}
        passed = client.post(
            "/turn/pass",
            headers={
                SEAT_TOKEN_HEADER: tokens["p2"],
                **REMOTE,
                "X-Actor-Id": "p1",
            },
        )
        assert passed.status_code == 200, passed.text
    folders = _folders(reports)
    assert len(folders) == 1
    request = json.loads((folders[0] / "request.json").read_text(encoding="utf-8"))
    assert request == {
        "method": "POST",
        "path": "/turn/pass",
        "actor": "p2",
        "body": None,
    }


def test_settle_commit_records_null_request_json(tmp_path: Path) -> None:
    state = _state(round_number=2, commodities=-1)
    state.reaction_pause = ReactionPause(
        key="k1",
        event="strategic_action",
        moment="when",
        label="a strategic action is announced",
        opened_at=0.0,
        eligible=["p2"],
    )
    app, reports = _watched_app(tmp_path, state, now=100_000.0)
    with TestClient(app) as client:
        res = client.post("/turn/end", headers={"X-Actor-Id": "p2"})
        assert res.status_code == 403
    folders = _folders(reports)
    assert len(folders) == 1
    assert json.loads((folders[0] / "request.json").read_text(encoding="utf-8")) is None


def test_successful_action_writes_no_presence_snapshot(tmp_path: Path) -> None:
    """No "I'm back" bookkeeping any more (54.12 e): a plain successful action on a state the
    watcher would flag writes no extra snapshot and no bug report."""
    app, reports = _watched_app(tmp_path, _state(round_number=2, commodities=-1))
    with TestClient(app) as client:
        res = client.post(
            "/chat/send",
            json={"player_id": "p1", "text": "hi"},
            headers={"X-Actor-Id": "p1"},
        )
        assert res.status_code == 200, res.text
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
