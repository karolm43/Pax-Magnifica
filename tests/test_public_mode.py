"""Public mode (T-0831): behind a tunnel loopback is never the host (RULES.md 44.2, 44.6)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.api import __main__ as main_module
from src.api.app import create_app
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import ApiClientFactory, enter_client

HOST = "host-token-for-tests"
SPOOF_LOOPBACK = {"X-Forwarded-For": "127.0.0.1"}


def _state() -> GameState:
    state = GameState(
        round_number=1,
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        rng_seed=1,
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )
    state.players["p1"].private.action_cards = ["zz_public_mode_p1"]
    return state


@pytest.fixture
def public_client(api_client: ApiClientFactory) -> TestClient:
    return api_client(
        create_app(
            store=EventStore(":memory:"),
            initial_state=_state(),
            public=True,
            host_token=HOST,
        )
    )


def test_public_mode_implies_network_mode(public_client: TestClient) -> None:
    assert public_client.app.state.public is True  # type: ignore[attr-defined]
    assert public_client.app.state.ctx.seats.network is True  # type: ignore[attr-defined]
    me = public_client.get("/network/me").json()
    assert (me["network"], me["authenticated"], me["host"]) == (True, False, False)


def test_network_me_reports_public_for_anonymous_in_public_mode(
    public_client: TestClient,
) -> None:
    me = public_client.get("/network/me").json()
    assert me["public"] is True
    assert (me["account"], me["authenticated"], me["host"]) == (False, False, False)


def test_network_me_reports_public_for_an_account_in_public_mode(
    public_client: TestClient,
) -> None:
    store = public_client.app.state.accounts  # type: ignore[attr-defined]
    store.create_admin("Root", "correct horse battery")
    res = public_client.post(
        "/account/login", json={"nick": "Root", "password": "correct horse battery"}
    )
    assert res.status_code == 200, res.text
    me = public_client.get("/network/me").json()
    assert me["public"] is True
    assert (me["account"], me["admin"]) == (True, True)


def test_network_me_reports_not_public_without_public_mode(
    registry: StaticDataRegistry,
) -> None:
    client = enter_client(
        create_app(
            registry=registry,
            store=EventStore(":memory:"),
            initial_state=_state(),
            network=True,
            host_token=HOST,
        )
    )
    assert client.get("/network/me").json()["public"] is False


def test_tokenless_loopback_is_refused_in_public_mode(public_client: TestClient) -> None:
    assert public_client.get("/state").status_code == 401
    assert public_client.post("/turn/pass").status_code == 401


def test_spoofed_forwarded_for_is_refused_in_public_mode(public_client: TestClient) -> None:
    assert public_client.get("/state", headers=SPOOF_LOOPBACK).status_code == 401
    spoof_chain = {"X-Forwarded-For": "10.147.17.5, 127.0.0.1"}
    assert public_client.get("/state", headers=spoof_chain).status_code == 401


def test_websocket_without_token_is_refused_in_public_mode(public_client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect), public_client.websocket_connect("/ws") as ws:
        ws.receive_json()
    with (
        pytest.raises(WebSocketDisconnect),
        public_client.websocket_connect("/ws", headers=SPOOF_LOOPBACK) as spoof_ws,
    ):
        spoof_ws.receive_json()


def test_host_token_still_gets_host_identity_in_public_mode(public_client: TestClient) -> None:
    host = {SEAT_TOKEN_HEADER: HOST}
    me = public_client.get("/network/me", headers=host).json()
    assert (me["network"], me["host"], me["authenticated"]) == (True, True, True)
    state = public_client.get("/state", headers=host)
    assert state.status_code == 200, state.text
    assert "zz_public_mode_p1" in state.text
    with public_client.websocket_connect(f"/ws?token={HOST}") as ws:
        first = ws.receive_json()
        assert first["state"]["players"]["p1"]["private"]["action_cards"] == [
            "zz_public_mode_p1"
        ]


def test_public_mode_close_lobby_keeps_host_access(public_client: TestClient) -> None:
    host = {SEAT_TOKEN_HEADER: HOST}
    closed = public_client.post("/lobby/close", headers=host)
    assert closed.status_code == 200, closed.text
    assert public_client.app.state.ctx.seats.network is True  # type: ignore[attr-defined]
    me = public_client.get("/network/me", headers=host).json()
    assert (me["host"], me["authenticated"]) == (True, True)
    assert public_client.get("/state", headers=host).status_code == 200
    assert public_client.get("/state").status_code == 401
    assert public_client.get("/state", headers=SPOOF_LOOPBACK).status_code == 401
    assert public_client.post("/lobby/open", headers=host).status_code == 200


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/network/seats"), ("POST", "/lobby/open")],
)
def test_host_only_routes_refuse_anonymous_in_public_mode(
    public_client: TestClient, method: str, path: str
) -> None:
    for headers in ({}, SPOOF_LOOPBACK):
        res = public_client.request(method, path, headers=headers)
        assert res.status_code == 401, (path, headers, res.status_code)


def test_without_public_loopback_is_still_host(registry: StaticDataRegistry) -> None:
    client = enter_client(
        create_app(
            registry=registry,
            store=EventStore(":memory:"),
            initial_state=_state(),
            network=True,
            host_token=HOST,
        )
    )
    assert client.app.state.public is False  # type: ignore[attr-defined]
    me = client.get("/network/me").json()
    assert (me["host"], me["authenticated"]) == (True, True)
    assert client.get("/state").status_code == 200


def test_local_play_without_public_is_unchanged(registry: StaticDataRegistry) -> None:
    client = enter_client(
        create_app(
            registry=registry,
            store=EventStore(":memory:"),
            initial_state=_state(),
        )
    )
    me = client.get("/network/me").json()
    assert (me["network"], me["public"]) == (False, False)
    assert client.get("/state").status_code == 200


def test_parser_public_flag_defaults_off() -> None:
    parser = main_module.build_parser()
    assert parser.parse_args([]).public is False
    assert parser.parse_args(["--public"]).public is True


@pytest.mark.parametrize("pinned_token", [None, "pinned-host-token"])
def test_public_cli_prints_the_host_link(
    pinned_token: str | None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(main_module, "SAVES_DIR", tmp_path / "saves")
    monkeypatch.setattr(main_module, "BUG_REPORTS_DIR", tmp_path / "bug_reports")
    if pinned_token is None:
        monkeypatch.delenv("CUSTODIAN_HOST_TOKEN", raising=False)
    else:
        monkeypatch.setenv("CUSTODIAN_HOST_TOKEN", pinned_token)
    args = main_module.build_parser().parse_args(
        ["--public", "--no-bots", "--save", str(tmp_path / "game.db")]
    )
    app = main_module.build_server_app(args, public_port=5173)
    try:
        token = app.state.ctx.seats.host_token
        if pinned_token is not None:
            assert token == pinned_token
        else:
            assert token
        out = capsys.readouterr().out
        assert f"http://localhost:5173/?token={token}" in out
        assert app.state.public is True
        assert app.state.ctx.seats.network is True
    finally:
        app.state.ctx.service.close()
