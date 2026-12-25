"""Accounts over HTTP (T-0832): invite -> register -> login -> me -> logout,
admin tools, and public mode refusing everyone without an account session.

Every app here runs on an injected temp accounts DB (never the real ``saves/``)
and, where the throttle matters, an injected clock.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.accounts import (
    SESSION_COOKIE,
    SOURCE_FAILURE_LIMIT,
    SOURCE_WINDOW_SECONDS,
    AccountStore,
)
from src.api.app import create_app
from src.api.bundle import BundleApp
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState
from tests.setup_helpers import Clock

PASSWORD = "correct horse battery"
HOST = "host-token-for-tests"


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
    state.players["p1"].private.action_cards = ["zz_accounts_p1"]
    return state


def _app(
    tmp_path: Path,
    *,
    public: bool = False,
    clock: Callable[[], float] | None = None,
    state: GameState | None = None,
) -> FastAPI:
    return create_app(
        store=EventStore(":memory:"),
        initial_state=state,
        public=public,
        host_token=HOST,
        accounts_path=tmp_path / "accounts.sqlite",
        now=clock,
    )


def _client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _store(app: FastAPI) -> AccountStore:
    result: AccountStore = app.state.accounts
    return result


def _admin_client(app: FastAPI) -> TestClient:
    _store(app).create_admin("Root", PASSWORD)
    client = _client(app)
    res = client.post("/account/login", json={"nick": "Root", "password": PASSWORD})
    assert res.status_code == 200, res.text
    return client


def _invite(admin: TestClient) -> str:
    res = admin.post("/admin/invites", json={})
    assert res.status_code == 201, res.text
    return str(res.json()["token"])


def _register(client: TestClient, invite_token: str, nick: str = "Alice") -> int:
    res = client.post(
        "/account/register",
        json={"invite_token": invite_token, "nick": nick, "password": PASSWORD},
    )
    assert res.status_code == 201, res.text
    assert PASSWORD not in res.text
    payload = cast(dict[str, int], res.json())
    return payload["id"]


def _cookie_token(set_cookie: str) -> str:
    return set_cookie.split(";", 1)[0].split("=", 1)[1]


def test_register_login_me_logout_flow(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin_client(app)
    invite_token = _invite(admin)

    guest = _client(app)
    _register(guest, invite_token)
    me = guest.get("/account/me")
    assert (me.status_code, me.json()["nick"], me.json()["admin"]) == (200, "Alice", False)

    # The invite is consumed: a second registration on it is refused.
    second = _client(app).post(
        "/account/register",
        json={"invite_token": invite_token, "nick": "Carol", "password": PASSWORD},
    )
    assert second.status_code == 422

    out = guest.post("/account/logout", json={})
    assert out.status_code == 200
    assert guest.get("/account/me").status_code == 401

    back = guest.post("/account/login", json={"nick": "alice", "password": PASSWORD})
    assert back.status_code == 200, back.text
    assert guest.get("/account/me").json()["nick"] == "Alice"


def test_wrong_password_is_401(tmp_path: Path) -> None:
    app = _app(tmp_path)
    _admin_client(app)
    res = _client(app).post("/account/login", json={"nick": "Root", "password": "nope nope"})
    assert res.status_code == 401


def test_non_admin_gets_403_on_admin_routes(tmp_path: Path) -> None:
    # Public mode: admin tools belong to admin accounts, not to seatless logins.
    # (Local loopback play is login-free trusted mode — see the local test.)
    app = _app(tmp_path, public=True, state=_state())
    admin = _admin_client(app)
    guest = _client(app)
    _register(guest, _invite(admin))
    assert guest.get("/admin/accounts").status_code == 403
    assert guest.get("/admin/invites").status_code == 403
    assert guest.post("/admin/invites", json={}).status_code == 403
    assert guest.post("/admin/accounts/1/block", json={}).status_code == 403


def test_admin_invite_list_never_leaks_the_raw_token(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin_client(app)
    token = _invite(admin)
    listing = admin.get("/admin/invites")
    assert listing.status_code == 200
    assert token not in listing.text
    assert listing.json()[0]["status"] == "open"
    revoked = admin.delete(f"/admin/invites/{listing.json()[0]['id']}")
    assert revoked.json()["status"] == "revoked"
    res = _client(app).post(
        "/account/register",
        json={"invite_token": token, "nick": "Alice", "password": PASSWORD},
    )
    assert res.status_code == 422


def test_block_and_delete_kill_sessions_at_once(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin_client(app)
    guest = _client(app)
    account_id = _register(guest, _invite(admin))
    assert guest.get("/account/me").status_code == 200

    assert admin.post(f"/admin/accounts/{account_id}/block", json={}).status_code == 200
    assert guest.get("/account/me").status_code == 401
    blocked_login = _client(app).post(
        "/account/login", json={"nick": "Alice", "password": PASSWORD}
    )
    assert blocked_login.status_code == 403

    assert admin.post(f"/admin/accounts/{account_id}/unblock", json={}).status_code == 200
    relogin = guest.post("/account/login", json={"nick": "Alice", "password": PASSWORD})
    assert relogin.status_code == 200
    assert admin.delete(f"/admin/accounts/{account_id}").status_code == 200
    assert guest.get("/account/me").status_code == 401
    assert [a["nick"] for a in admin.get("/admin/accounts").json()] == ["Root"]


def test_admin_password_reset_revokes_old_session(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin_client(app)
    guest = _client(app)
    account_id = _register(guest, _invite(admin))

    short = admin.post(
        f"/admin/accounts/{account_id}/reset-password", json={"password": "short"}
    )
    assert short.status_code == 422, short.text  # validation, not "not found"
    missing = admin.post(
        "/admin/accounts/9999/reset-password", json={"password": "brand new password"}
    )
    assert missing.status_code == 404, missing.text

    res = admin.post(
        f"/admin/accounts/{account_id}/reset-password", json={"password": "brand new password"}
    )
    assert res.status_code == 200, res.text
    assert guest.get("/account/me").status_code == 401  # old session revoked
    old = _client(app).post("/account/login", json={"nick": "Alice", "password": PASSWORD})
    assert old.status_code == 401
    new = _client(app).post(
        "/account/login", json={"nick": "Alice", "password": "brand new password"}
    )
    assert new.status_code == 200, new.text


def test_session_cookie_secure_only_behind_https(tmp_path: Path) -> None:
    app = _app(tmp_path)
    _store(app).create_admin("Root", PASSWORD)
    plain = _client(app).post("/account/login", json={"nick": "Root", "password": PASSWORD})
    assert "HttpOnly" in plain.headers["set-cookie"]
    assert "SameSite=lax" in plain.headers["set-cookie"]
    assert "Secure" not in plain.headers["set-cookie"]

    tunnel = _client(app).post(
        "/account/login",
        json={"nick": "Root", "password": PASSWORD},
        headers={"x-forwarded-proto": "https"},
    )
    assert "Secure" in tunnel.headers["set-cookie"]

    # Item 5: the LAST forwarded entry wins (like _is_local), not the first.
    chained_https = _client(app).post(
        "/account/login",
        json={"nick": "Root", "password": PASSWORD},
        headers={"x-forwarded-proto": "http, https"},
    )
    assert "Secure" in chained_https.headers["set-cookie"]
    chained_http = _client(app).post(
        "/account/login",
        json={"nick": "Root", "password": PASSWORD},
        headers={"x-forwarded-proto": "https, http"},
    )
    assert "Secure" not in chained_http.headers["set-cookie"]


def test_login_throttle_over_http_on_injected_clock(tmp_path: Path) -> None:
    clock = Clock()
    app = _app(tmp_path, clock=clock)
    _store(app).create_admin("Root", PASSWORD)
    client = _client(app)
    for _ in range(5):
        res = client.post("/account/login", json={"nick": "Root", "password": "wrong wrong"})
        assert res.status_code == 401
    throttled = client.post("/account/login", json={"nick": "Root", "password": PASSWORD})
    assert throttled.status_code == 429
    clock.advance(60.0)
    after = client.post("/account/login", json={"nick": "Root", "password": PASSWORD})
    assert after.status_code == 200
    # a fresh 5-failure episode locks 60 s, then one more wrong locks 120 s
    for _ in range(5):
        res = client.post("/account/login", json={"nick": "Root", "password": "wrong wrong"})
        assert res.status_code == 401
    locked_again = client.post("/account/login", json={"nick": "Root", "password": PASSWORD})
    assert locked_again.status_code == 429
    clock.advance(60.0)
    wrong = client.post("/account/login", json={"nick": "Root", "password": "wrong wrong"})
    assert wrong.status_code == 401
    clock.advance(119.0)
    still_locked = client.post("/account/login", json={"nick": "Root", "password": PASSWORD})
    assert still_locked.status_code == 429
    clock.advance(1.0)
    unlocked = client.post("/account/login", json={"nick": "Root", "password": PASSWORD})
    assert unlocked.status_code == 200


def test_public_mode_refuses_requests_without_an_account_session(tmp_path: Path) -> None:
    app = _app(tmp_path, public=True, state=_state())
    anon = _client(app)
    assert anon.get("/state").status_code == 401
    assert anon.get("/account/me").status_code == 401
    assert anon.post("/admin/invites", json={}).status_code == 401
    # Login/register themselves stay reachable without a session.
    bad_login = anon.post("/account/login", json={"nick": "Root", "password": "wrong wrong"})
    assert bad_login.status_code == 401
    assert bad_login.json()["detail"] == "Invalid nick or password."
    bad_register = anon.post(
        "/account/register",
        json={"invite_token": "nope", "nick": "Alice", "password": PASSWORD},
    )
    assert bad_register.status_code == 422


def test_public_mode_account_alone_is_seatless_also_for_an_admin(tmp_path: Path) -> None:
    app = _app(tmp_path, public=True, state=_state())
    admin = _admin_client(app)
    guest = _client(app)
    _register(guest, _invite(admin))

    # Item 3 (attempt 3): `authenticated` keeps its game-token meaning; the login
    # is reported by the separate account/admin fields instead.
    me = guest.get("/network/me")
    assert me.json()["authenticated"] is False
    assert (me.json()["account"], me.json()["admin"], me.json()["host"]) == (True, False, False)

    # A plain account gets the observer view: no seat, no private cards.
    state = guest.get("/state")
    assert state.status_code == 200, state.text
    assert "zz_accounts_p1" not in state.text
    assert guest.post("/admin/invites", json={}).status_code == 403
    # The admin account hosts nothing here: the same observer view, no host tools (T-0921).
    assert "zz_accounts_p1" not in admin.get("/state").text
    assert admin.get("/network/seats").status_code == 403
    # Seat tokens keep working exactly as before (host link and seat layer).
    host = _client(app).get("/state", headers={SEAT_TOKEN_HEADER: HOST})
    assert host.status_code == 200 and "zz_accounts_p1" in host.text


def test_account_and_admin_posts_do_not_touch_the_game(tmp_path: Path) -> None:
    """Item 1: account/admin POSTs are not game actions - no snapshot, no seq bump,
    even when a seated player carries the request."""
    state = _state()
    app = _app(tmp_path, public=True, state=state)
    admin = _admin_client(app)
    guest = _client(app)
    _register(guest, _invite(admin))
    seat_token = app.state.ctx.seats.seat_tokens(["p1", "p2"])["p1"]
    seat = {SEAT_TOKEN_HEADER: seat_token}
    service = app.state.ctx.service

    seq_before = service.current_seq()
    out = guest.post("/account/logout", json={}, headers=seat)
    assert out.status_code == 200, out.text
    assert service.current_seq() == seq_before

    seq_before = service.current_seq()
    created = admin.post("/admin/invites", json={}, headers=seat)
    assert created.status_code == 201, created.text
    assert service.current_seq() == seq_before


def test_local_play_stays_login_free(tmp_path: Path) -> None:
    app = _app(tmp_path, state=_state())
    client = _client(app)
    assert client.get("/state").status_code == 200
    assert client.get("/network/me").json()["network"] is False
    assert client.get("/account/me").status_code == 401  # no login needed to play


def test_restart_keeps_accounts_and_sessions(tmp_path: Path) -> None:
    db = tmp_path / "accounts.sqlite"
    first = _app(tmp_path, public=True, state=_state())
    admin = _admin_client(first)
    guest = _client(first)
    _register(guest, _invite(admin))
    login = _client(first).post("/account/login", json={"nick": "Alice", "password": PASSWORD})
    token = _cookie_token(login.headers["set-cookie"])

    second = create_app(
        store=EventStore(":memory:"),
        initial_state=_state(),
        public=True,
        host_token=HOST,
        accounts_path=db,
    )
    resumed = _client(second)
    resumed.cookies.set(SESSION_COOKIE, token)
    me = resumed.get("/account/me")
    assert me.status_code == 200, me.text
    assert me.json()["nick"] == "Alice"
    assert resumed.get("/admin/accounts").status_code == 403  # Alice is no admin


def test_seat_token_and_account_cookie_merge(tmp_path: Path) -> None:
    """Item 7: seat token decides the player; the account cookie adds the login."""
    app = _app(tmp_path, public=True, state=_state())
    admin = _admin_client(app)
    guest = _client(app)
    _register(guest, _invite(admin))
    seat_token = app.state.ctx.seats.seat_tokens(["p1", "p2"])["p1"]
    seat = {SEAT_TOKEN_HEADER: seat_token}

    me = guest.get("/network/me", headers=seat)
    assert me.json()["player_id"] == "p1"
    assert (me.json()["authenticated"], me.json()["host"]) == (True, False)
    assert guest.get("/account/me", headers=seat).json()["nick"] == "Alice"
    assert guest.get("/network/seats", headers=seat).status_code == 403  # never host
    assert "zz_accounts_p1" in guest.get("/state", headers=seat).text  # player's own view

    admin_me = admin.get("/network/me", headers=seat)
    assert (admin_me.json()["player_id"], admin_me.json()["host"]) == ("p1", False)
    assert admin.get("/network/seats", headers=seat).status_code == 403
    # The host token stays a host token, whoever is logged in.
    operator = {SEAT_TOKEN_HEADER: HOST}
    for client in (admin, guest):
        assert client.get("/network/seats", headers=operator).status_code == 200


def test_captured_cookie_replay_after_logout_is_401(tmp_path: Path) -> None:
    """Item 7: a cookie captured before logout is worthless afterwards."""
    app = _app(tmp_path, public=True, state=_state())
    admin = _admin_client(app)
    client = _client(app)
    _register(client, _invite(admin))
    login = client.post("/account/login", json={"nick": "Alice", "password": PASSWORD})
    assert login.status_code == 200, login.text
    captured = _cookie_token(login.headers["set-cookie"])
    assert client.post("/account/logout", json={}).status_code == 200

    attacker = _client(app)
    attacker.cookies.set(SESSION_COOKIE, captured)
    assert attacker.get("/account/me").status_code == 401
    assert attacker.get("/state").status_code == 401


def test_account_and_admin_bodies_are_not_playtest_captured() -> None:
    """Item 10: passwords/invite tokens never land in playtest request dumps."""
    import asyncio
    from types import SimpleNamespace

    from starlette.types import Message, Receive, Scope, Send

    from src.api import playtest_watch
    from src.api.app import _PlaytestRequestCapture

    async def run(path: str) -> dict[str, object]:
        service = SimpleNamespace(playtest_watch_active=True)
        app_ns = SimpleNamespace(state=SimpleNamespace(ctx=SimpleNamespace(service=service)))
        scope: Scope = {"type": "http", "method": "POST", "path": path, "app": app_ns}
        body = b'{"password": "correct horse battery"}'
        pending: list[Message] = [{"type": "http.request", "body": body, "more_body": False}]
        seen: dict[str, object] = {}

        async def receive() -> Message:
            return pending.pop(0) if pending else {"type": "http.disconnect"}

        async def downstream(_scope: Scope, downstream_receive: Receive, _send: Send) -> None:
            data = bytearray()
            while True:
                message = await downstream_receive()
                if message["type"] == "http.request":
                    data.extend(message.get("body", b""))
                    if not message.get("more_body", False):
                        break
                elif message["type"] == "http.disconnect":
                    break
            seen["length"] = len(data)
            info = playtest_watch.current_request.get()
            seen["request"] = None if info is None else info.to_json()

        async def send(_message: Message) -> None:
            return None

        await _PlaytestRequestCapture(downstream)(scope, receive, send)
        return seen

    for path in ("/account/login", "/admin/accounts/1/reset-password"):
        seen = asyncio.run(run(path))
        assert seen["length"] == len(b'{"password": "correct horse battery"}')
        assert seen["request"] is None, path


def test_many_nicks_from_one_address_are_slowed_down_and_others_are_not(tmp_path: Path) -> None:
    """T-0884, as behind the tunnel: every visitor connects from 127.0.0.1 and only the last
    ``X-Forwarded-For`` entry says who it is - new forged entries in front of it do not help."""
    clock = Clock()
    app = _app(tmp_path, public=True, clock=clock)
    _store(app).create_admin("Root", PASSWORD)
    _created, invite = _store(app).create_invite()
    visitor = TestClient(BundleApp(app, tmp_path), client=("127.0.0.1", 1))

    def post(path: str, body: dict[str, str], address: str) -> int:
        headers = {"X-Forwarded-For": address}
        return visitor.post(f"/bot/account/{path}", json=body, headers=headers).status_code

    right = {"nick": "Root", "password": PASSWORD}
    new = {"invite_token": invite, "nick": "Alice", "password": PASSWORD}
    # A few friends behind one router: mistakes far from the limit, and a success is free.
    for index in range(SOURCE_FAILURE_LIMIT - 1):
        forged = f"10.0.0.{index}, 203.0.113.7"
        assert post("login", {"nick": f"guess{index}", "password": "wrong"}, forged) == 401
    assert post("login", right, "203.0.113.7") == 200
    assert post("register", {**new, "invite_token": "nope"}, "203.0.113.7") == 422

    assert post("login", {"nick": "another", "password": "wrong"}, "203.0.113.7") == 429
    assert post("login", right, "127.0.0.1, 203.0.113.7") == 429
    assert post("register", new, "203.0.113.7") == 429
    assert post("login", right, "203.0.113.8") == 200
    assert post("register", new, "203.0.113.8") == 201

    clock.advance(SOURCE_WINDOW_SECONDS)
    assert post("login", right, "203.0.113.7") == 200
