"""Zgłoszenia „Report bug": zrzut + opis + stan na dysku hosta (także od gościa z sieci)."""

from __future__ import annotations

import asyncio
import base64
import json
import threading
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api import app as app_module
from src.api.app import create_app
from src.api.bug_reports import BugReportInput, decode_png, write_bug_report
from src.api.routers.bug_report import REPORTS_AT_ONCE, TOO_MANY_REPORTS
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState
from src.core.registry import StaticDataRegistry
from tests.test_request_limits import _post

HOST = "host-token-for-tests"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}
# Najmniejszy poprawny PNG (1×1 px).
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)
PNG_URL = "data:image/png;base64," + base64.b64encode(PNG_1PX).decode()


def _state() -> GameState:
    return GameState(
        round_number=3,
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _app(
    registry: StaticDataRegistry, reports: Path | None, *, network: bool = False
) -> TestClient:
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=_state(),
        network=network,
        host_token=HOST,
        bug_reports_dir=reports,
    )
    return TestClient(app)


def test_local_report_writes_all_files(registry: StaticDataRegistry, tmp_path: Path) -> None:
    client = _app(registry, tmp_path)
    res = client.post(
        "/bug-report",
        json={
            "description": "Karta Warfare nie daje się kliknąć",
            "screenshot": PNG_URL,
            "client": {"url": "http://localhost:5173/game", "consoleErrors": ["boom"]},
        },
        headers={"X-Actor-Id": "p1"},
    )
    assert res.status_code == 200, res.text
    folder = tmp_path / res.json()["report_id"]
    assert folder.name.endswith("_p1")
    assert (folder / "screenshot.png").read_bytes() == PNG_1PX
    report = (folder / "report.md").read_text(encoding="utf-8")
    assert "Karta Warfare nie daje się kliknąć" in report
    assert "p1 (arborec)" in report and "3 / ACTION" in report and "boom" in report
    state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
    assert state["round_number"] == 3
    assert (
        json.loads((folder / "client.json").read_text(encoding="utf-8"))["reporter"]
        == "p1 (arborec)"
    )


def test_network_guest_report_lands_on_host_disk(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    client = _app(registry, tmp_path, network=True)
    seats = client.post("/network/seats", headers={SEAT_TOKEN_HEADER: HOST}).json()["seats"]
    token = next(s["token"] for s in seats if s["player_id"] == "p2")
    res = client.post(
        "/bug-report",
        json={"description": "lag", "client": {}},
        headers={SEAT_TOKEN_HEADER: token, **REMOTE, "X-Actor-Id": "p1"},  # podszycie ignorowane
    )
    assert res.status_code == 200, res.text
    folder = tmp_path / res.json()["report_id"]
    assert folder.name.endswith("_p2")
    assert not (folder / "screenshot.png").exists()
    # Bez tokenu z innego komputera — odmowa, nic nie zapisane poza tym jednym raportem.
    assert client.post("/bug-report", json={"description": "x"}, headers=REMOTE).status_code == 401
    assert len(list(tmp_path.iterdir())) == 1


def test_disabled_and_invalid_reports(registry: StaticDataRegistry, tmp_path: Path) -> None:
    assert _app(registry, None).post("/bug-report", json={"description": "x"}).status_code == 503
    client = _app(registry, tmp_path)
    assert client.post("/bug-report", json={"description": "  "}).status_code == 422
    bad = client.post(
        "/bug-report", json={"description": "x", "screenshot": "data:image/png;base64,AAAA"}
    )
    assert bad.status_code == 422
    assert list(tmp_path.iterdir()) == []  # zły zrzut => brak katalogu


def test_a_loaded_report_stays_original(registry: StaticDataRegistry, tmp_path: Path) -> None:
    """T-0895: play after "load the report" goes into a copy, never into its ``state.db``."""
    client = _app(registry, tmp_path)
    report = client.post("/bug-report", json={"description": "x"}).json()["report_id"]
    saved: list[bytes] = []
    for _ in range(3):
        assert client.post(f"/bug-report/{report}/load").status_code == 200
        view = client.get("/state").json()
        assert (view["state"]["round_number"], view["history"]["history_size"]) == (3, 1)
        assert client.post("/god-mode/patch", json={"round_number": 7}).status_code == 200
        saved.append((tmp_path / report / "state.db").read_bytes())
    assert saved[0] == saved[1] == saved[2]


def test_decode_png_rejects_other_formats() -> None:
    with pytest.raises(ValueError):
        decode_png("data:image/jpeg;base64," + base64.b64encode(b"x").decode())
    assert decode_png(PNG_URL) == PNG_1PX


def test_only_a_few_reports_are_received_at_the_same_time(
    registry: StaticDataRegistry, tmp_path: Path
) -> None:
    """T-0932: one report may have 16 MB, so the next one is told to wait."""
    app = cast(FastAPI, _app(registry, tmp_path).app)

    async def scenario() -> tuple[list[int | None], tuple[int | None, str], int | None]:
        rest, started = asyncio.Event(), 0

        def body(*, slow: bool) -> Callable[[], Awaitable[dict[str, Any]]]:
            parts = [b'{"description": "It ', b'broke"}']

            async def receive() -> dict[str, Any]:
                nonlocal started
                if slow and len(parts) == 1:
                    started += 1
                    await rest.wait()
                part = parts.pop(0)
                return {"type": "http.request", "body": part, "more_body": bool(parts)}

            return receive

        slow = [
            asyncio.create_task(_post(app, "/bug-report", body(slow=True)))
            for _ in range(REPORTS_AT_ONCE)
        ]
        async with asyncio.timeout(5):
            while started < REPORTS_AT_ONCE:
                await asyncio.sleep(0)
            refused = await _post(app, "/bug-report", body(slow=False))
            rest.set()
            done = [status for status, _detail in await asyncio.gather(*slow)]
            later, _detail = await _post(app, "/bug-report", body(slow=False))
        return done, refused, later

    done, refused, later = asyncio.run(scenario())
    assert refused == (429, TOO_MANY_REPORTS)
    assert (done, later) == ([200] * REPORTS_AT_ONCE, 200)
    assert len(list(tmp_path.iterdir())) == REPORTS_AT_ONCE + 1


@pytest.mark.parametrize("refusal", ["declared too large", "too large", "too many"])
def test_refused_reports_hold_no_place(
    registry: StaticDataRegistry,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    refusal: str,
) -> None:
    """T-0932 attempt 2: what is refused still sends its rest for a while, and must not keep the
    next report out meanwhile."""
    monkeypatch.setattr(app_module, "REPORT_BODY_LIMIT", 64)
    app = cast(FastAPI, _app(registry, tmp_path).app)
    small = b'{"description": "It broke"}'

    async def scenario() -> tuple[int | None, list[int | None]]:
        drain, held = asyncio.Event(), asyncio.Event()
        holding = 0

        async def hold() -> dict[str, Any]:
            nonlocal holding
            holding += 1
            await held.wait()
            return {"type": "http.request", "body": small, "more_body": False}

        async def whole() -> dict[str, Any]:
            return {"type": "http.request", "body": small, "more_body": False}

        def refused() -> tuple[asyncio.Task[Any], asyncio.Event]:
            sent: list[Any] = []
            answered = asyncio.Event()

            async def receive() -> dict[str, Any]:
                if sent:  # the answer is out, the rest of the body still arrives
                    answered.set()
                    await drain.wait()
                    return {"type": "http.disconnect"}
                return {"type": "http.request", "body": b" " * 65, "more_body": True}

            declared = 1000 if refusal == "declared too large" else None
            post = _post(app, "/bug-report", receive, declared=declared, sent=sent)
            return asyncio.create_task(post), answered

        async with asyncio.timeout(10):
            accepted = []
            if refusal == "too many":
                accepted = [
                    asyncio.create_task(_post(app, "/bug-report", hold))
                    for _ in range(REPORTS_AT_ONCE)
                ]
                while holding < REPORTS_AT_ONCE:
                    await asyncio.sleep(0)
            turned_away = [refused() for _ in range(REPORTS_AT_ONCE)]
            for _task, answered in turned_away:
                await answered.wait()
            held.set()
            await asyncio.gather(*accepted)
            status, _detail = await _post(app, "/bug-report", whole)
            drain.set()
            return status, [(await task)[0] for task, _answered in turned_away]

    expected = 429 if refusal == "too many" else 413
    assert asyncio.run(scenario()) == (200, [expected] * REPORTS_AT_ONCE)


def test_concurrent_reports_at_one_moment_get_distinct_folders(tmp_path: Path) -> None:
    """Two tables writing the same second/actor race nothing: folders are claimed atomically."""
    workers = 8
    barrier = threading.Barrier(workers)
    folders: list[Path] = []
    errors: list[BaseException] = []

    def write() -> None:
        barrier.wait(timeout=5)
        try:
            folders.append(
                write_bug_report(
                    tmp_path,
                    state=_state(),
                    actor="p1",
                    report=BugReportInput("concurrent", None, {}),
                    now=1_700_000_000,
                )
            )
        except BaseException as exc:  # noqa: BLE001 - reported below
            errors.append(exc)

    threads = [threading.Thread(target=write) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert errors == []
    assert len(folders) == workers
    assert len(set(folders)) == workers
    assert all((folder / "report.md").is_file() for folder in folders)
