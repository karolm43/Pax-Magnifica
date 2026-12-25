"""Limits on the size and the arrival time of a request body (T-0895).

The routes read their body inside the game lock and no login is needed, so without a limit one
huge request fills the server's memory and one slow request stops the whole table.
"""

from __future__ import annotations

import asyncio
import base64
import json
from collections.abc import Awaitable, Callable, MutableMapping
from pathlib import Path
from typing import Any

import httpx2 as httpx
import pytest
from fastapi import FastAPI

from src.api import app as app_module
from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.core.game_state import GameState, Phase, PlayerState
from tests.setup_helpers import enter_client

CHUNK = 64 * 1024
Receive = Callable[[], Awaitable[dict[str, Any]]]


def _app(**extra: Any) -> FastAPI:
    return create_app(
        initial_state=GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            speaker_id="p1",
            players={
                "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
                "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
            },
        ),
        **extra,
    )


async def _post(
    app: FastAPI,
    path: str,
    receive: Receive,
    *,
    declared: int | None = None,
    sent: list[MutableMapping[str, Any]] | None = None,
) -> tuple[int | None, str]:
    """One raw ASGI POST: ``(status, detail)``; the test decides how the body arrives.

    ``sent`` collects the messages of the answer, so ``receive`` can see that it is out already.
    """
    headers = [(b"host", b"testserver"), (b"content-type", b"application/json")]
    if declared is not None:
        headers.append((b"content-length", str(declared).encode()))
    sent = [] if sent is None else sent

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": headers,
        "client": ("127.0.0.1", 1234),
        "server": ("testserver", 80),
    }
    await app(scope, receive, send)
    if not sent:
        return None, ""
    body = b"".join(message.get("body", b"") for message in sent[1:])
    return int(sent[0]["status"]), str(json.loads(body).get("detail", ""))


@pytest.mark.parametrize("path", ["/account/login", "/turn/pass", "/bug-report"])
def test_a_declared_too_large_body_is_refused_unread(path: str) -> None:
    sent: list[MutableMapping[str, Any]] = []

    async def receive() -> dict[str, Any]:
        assert len(sent) == 2, "the body was read before the answer"
        return {"type": "http.disconnect"}

    status, detail = asyncio.run(
        _post(_app(), path, receive, declared=100 * 1024 * 1024, sent=sent)
    )
    assert status == 413
    assert "too large" in detail
    assert (b"connection", b"close") in sent[0]["headers"]


@pytest.mark.parametrize("path", ["/account/login", "/turn/pass", "/bug-report"])
def test_an_endless_body_without_a_declared_size_is_cut(path: str) -> None:
    received = 0
    sent: list[MutableMapping[str, Any]] = []

    async def receive() -> dict[str, Any]:
        nonlocal received
        if sent:
            return {"type": "http.disconnect"}
        received += CHUNK
        assert received < 64 * 1024 * 1024, "the body is read without a limit"
        return {"type": "http.request", "body": b" " * CHUNK, "more_body": True}

    status, detail = asyncio.run(_post(_app(), path, receive, sent=sent))
    assert status == 413
    assert "too large" in detail
    limit = app_module.REPORT_BODY_LIMIT if path == "/bug-report" else app_module.BODY_LIMIT
    assert received == limit + CHUNK


def test_a_refused_client_may_finish_sending_but_not_forever(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The answer goes out first; what still arrives is thrown away, for a limited time."""
    monkeypatch.setattr(app_module, "REFUSED_BODY_TIMEOUT", 0.1)
    after_answer = 0
    sent: list[MutableMapping[str, Any]] = []
    never = asyncio.Event()

    async def receive() -> dict[str, Any]:
        nonlocal after_answer
        assert [message["type"] for message in sent] == [
            "http.response.start",
            "http.response.body",
        ]
        after_answer += 1
        if after_answer > 2:
            await never.wait()  # the rest never ends: the drain must time out
        return {"type": "http.request", "body": b" ", "more_body": True}

    async def scenario() -> tuple[int | None, str]:
        endless = _post(_app(), "/turn/pass", receive, declared=100 * 1024 * 1024, sent=sent)
        return await asyncio.wait_for(endless, timeout=30.0)

    status, _detail = asyncio.run(scenario())
    assert status == 413
    assert after_answer > 1
    assert sent[-1] == {"type": "http.response.body", "body": b""}  # the end: uvicorn closes


def test_the_limit_itself_is_allowed() -> None:
    client = enter_client(_app())
    headers = {"Content-Type": "application/json"}
    body = b'{"round_number": 5}'.ljust(app_module.BODY_LIMIT)
    allowed = client.post("/god-mode/patch", content=body, headers=headers)
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["state"]["round_number"] == 5
    refused = client.post("/god-mode/patch", content=body + b" ", headers=headers)
    assert refused.status_code == 413


def test_a_slow_body_does_not_hold_up_another_move(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_module, "BODY_TIMEOUT", 1.0)
    monkeypatch.setattr(app_module, "REFUSED_BODY_TIMEOUT", 0.1)

    async def scenario() -> tuple[int, bool, int | None, str]:
        app = _app()
        waiting = asyncio.Event()
        chunks: list[dict[str, Any]] = [{"type": "http.request", "body": b"{", "more_body": True}]

        async def receive() -> dict[str, Any]:
            if chunks:
                return chunks.pop()
            waiting.set()
            await asyncio.Event().wait()  # the rest never comes
            raise AssertionError

        slow = asyncio.create_task(_post(app, "/god-mode/patch", receive))
        await asyncio.wait_for(waiting.wait(), timeout=30.0)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            moved = await asyncio.wait_for(
                client.post("/turn/pass", headers={ACTOR_HEADER: "p1"}), timeout=30.0
            )
        still_waiting = not slow.done()
        return moved.status_code, still_waiting, *await asyncio.wait_for(slow, timeout=30.0)

    moved, still_waiting, status, detail = asyncio.run(scenario())
    assert (moved, still_waiting) == (200, True)
    assert status == 408
    assert "too long" in detail


def test_a_client_that_leaves_in_the_middle_changes_nothing() -> None:
    app = _app()
    chunks: list[dict[str, Any]] = [
        {"type": "http.disconnect"},
        {"type": "http.request", "body": b'{"round_number": 5}', "more_body": True},
    ]

    async def receive() -> dict[str, Any]:
        return chunks.pop()

    assert asyncio.run(_post(app, "/god-mode/patch", receive)) == (None, "")
    assert app.state.service.current_state().round_number != 5


def test_a_report_with_a_real_size_screenshot_is_accepted(tmp_path: Path) -> None:
    """A full 4K window: 8.5 MB, scaled up from the largest real one (3.45 MB at 2560x1311)."""
    client = enter_client(_app(bug_reports_dir=tmp_path))
    png = b"\x89PNG\r\n\x1a\n" + bytes(8_500_000)
    url = "data:image/png;base64," + base64.b64encode(png).decode()
    sent = client.post("/bug-report", json={"description": "x", "screenshot": url})
    assert sent.status_code == 200, sent.text
    assert (tmp_path / sent.json()["report_id"] / "screenshot.png").read_bytes() == png
    # Only this route takes so much.
    assert client.post("/chat/send", json={"text": url}).status_code == 413
