"""Lobby tables and hub over HTTP (T-0835): accounts, privacy, hand-over, restart.

Private tables answer non-invited accounts exactly like missing ones; blocking,
deleting or resetting an account kills its seat tokens and sockets everywhere;
persisted tables come back from the accounts DB on their own saves after a restart.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
import shutil
import sqlite3
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Literal, cast

import httpx2 as httpx
import pytest
from fastapi import Depends, FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.api.accounts import SESSION_COOKIE, AccountStore
from src.api.app import create_app
from src.api.connection_manager import ConnectionManager
from src.api.context import (
    TABLE_HEADER,
    UNKNOWN_TABLE_DETAIL,
    get_ctx,
    table_optional_request,
)
from src.api.routers.tables import HUB_CHAT_LIMIT, MAX_OPEN_TABLES_PER_ACCOUNT
from src.api.seats import SEAT_TOKEN_HEADER, Identity, SeatRegistry
from src.api.tables import TABLE_CLOSE_CODE, TableRegistry
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState
from tests.setup_helpers import Clock, enter_client

PASSWORD = "correct horse battery"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}


def _app(
    tmp_path: Path,
    *,
    public: bool = True,
    clock: Callable[[], float] | None = None,
    saves_dir: Path | None = None,
    close_timeout: float | None = None,
    initial_state: GameState | None = None,
) -> FastAPI:
    kwargs: dict[str, Any] = {}
    if close_timeout is not None:
        kwargs["close_timeout"] = close_timeout
    return create_app(
        store=EventStore(":memory:"),
        initial_state=initial_state if initial_state is not None else GameState(),
        public=public,
        accounts_path=tmp_path / "accounts.sqlite",
        saves_dir=saves_dir if saves_dir is not None else tmp_path / "saves",
        now=clock,
        **kwargs,
    )


def _store(app: FastAPI) -> AccountStore:
    store: AccountStore = app.state.accounts
    return store


def _login(app: FastAPI, client: TestClient, nick: str) -> None:
    res = client.post("/account/login", json={"nick": nick, "password": PASSWORD})
    assert res.status_code == 200, res.text


def _admin(app: FastAPI) -> TestClient:
    _store(app).create_admin("Root", PASSWORD)
    client = enter_client(app)
    _login(app, client, "Root")
    return client


def _account(app: FastAPI, admin: TestClient, nick: str) -> tuple[TestClient, int]:
    invite = admin.post("/admin/invites", json={})
    assert invite.status_code == 201, invite.text
    client = enter_client(app)
    registered = client.post(
        "/account/register",
        json={
            "invite_token": invite.json()["token"],
            "nick": nick,
            "password": PASSWORD,
        },
    )
    assert registered.status_code == 201, registered.text
    return client, int(registered.json()["id"])


def _create(client: TestClient, name: str, visibility: str = "public") -> dict[str, Any]:
    res = client.post("/tables", json={"name": name, "visibility": visibility})
    assert res.status_code == 201, res.text
    return cast(dict[str, Any], res.json())


def _listed(client: TestClient) -> list[dict[str, Any]]:
    res = client.get("/tables")
    assert res.status_code == 200, res.text
    return cast(list[dict[str, Any]], res.json())


def _join(client: TestClient, table_id: str) -> Any:
    return client.post(f"/tables/{table_id}/join", json={})


def _table_headers(table_id: str) -> dict[str, str]:
    from src.api.context import TABLE_HEADER

    return {TABLE_HEADER: table_id}


def test_create_list_join_visibility_and_private_table_does_not_exist_for_strangers(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")

    public = _create(alice, "Public table")
    private = _create(alice, "Secret table", "private")
    assert public["visibility"] == "public" and public["state"] == "waiting"
    assert public["creator_account_id"] == alice_id
    assert public["host_account_id"] == alice_id
    assert private["table_id"] != public["table_id"]

    # Bob sees the public table only; the admin sees every table.
    assert [t["table_id"] for t in _listed(bob)] == [public["table_id"]]
    assert {t["table_id"] for t in _listed(admin)} == {public["table_id"], private["table_id"]}

    # A private table neither lists nor joins for Carol — and every answer is the
    # same 404 as a table that does not exist, so its existence never leaks.
    missing_join = _join(carol, "no-such-table")
    for res in (
        _join(carol, private["table_id"]),
        carol.post(f"/tables/{private['table_id']}/leave", json={}),
        carol.delete(f"/tables/{private['table_id']}"),
        carol.post(
            f"/tables/{private['table_id']}/invite",
            json={"account_id": bob_id},
        ),
    ):
        assert res.status_code == 404, res.text
        assert res.json()["detail"] == missing_join.json()["detail"] == UNKNOWN_TABLE_DETAIL
    assert private["table_id"] not in [t["table_id"] for t in _listed(carol)]

    # The creator invites Bob (by nick); now Bob sees and joins the private table.
    invited = alice.post(
        f"/tables/{private['table_id']}/invite", json={"nick": "Bob"}
    )
    assert invited.status_code == 200, invited.text
    assert bob_id in invited.json()["invited_account_ids"]
    assert private["table_id"] in [t["table_id"] for t in _listed(bob)]
    joined = _join(bob, private["table_id"])
    assert joined.status_code == 200, joined.text
    assert joined.json()["name"] == "Bob" and joined.json()["token"]

    # A public table joins without an invite.
    assert _join(carol, public["table_id"]).status_code == 200


def test_only_creator_before_start_or_admin_may_delete(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")

    first = _create(alice, "First")
    assert _join(bob, first["table_id"]).status_code == 200
    assert bob.delete(f"/tables/{first['table_id']}").status_code == 403
    assert alice.delete(f"/tables/{first['table_id']}").status_code == 200
    assert first["table_id"] not in [t["table_id"] for t in _listed(alice)]
    assert _join(alice, first["table_id"]).status_code == 404

    # Once the game started, even the creator may not delete; the admin may.
    second = _create(alice, "Second")
    assert _join(alice, second["table_id"]).status_code == 200
    ctx = app.state.tables.get(second["table_id"])
    assert ctx is not None
    ctx.seats.mark_game_started()
    assert alice.delete(f"/tables/{second['table_id']}").status_code == 403
    assert admin.delete(f"/tables/{second['table_id']}").status_code == 200
    assert second["table_id"] not in [t["table_id"] for t in _listed(admin)]


def test_creator_leaving_before_start_hands_over_then_empty_table_closes(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    carol, carol_id = _account(app, admin, "Carol")

    table = _create(alice, "Hand-over table")
    table_id = table["table_id"]
    for client in (alice, bob, carol):
        assert _join(client, table_id).status_code == 200

    left = alice.post(f"/tables/{table_id}/leave", json={})
    assert left.status_code == 200, left.text
    assert left.json()["host_account_id"] == bob_id
    view = next(t for t in _listed(bob) if t["table_id"] == table_id)
    assert view["host_account_id"] == bob_id
    assert [m["name"] for m in view["members"]] == ["Bob", "Carol"]

    # Seat-layer host rights follow the hand-over on the table itself.
    headers = _table_headers(table_id)
    assert bob.get("/network/me", headers=headers).json()["host"] is True
    assert carol.get("/network/me", headers=headers).json()["host"] is False
    assert bob.post("/lobby/open", json={}, headers=headers).status_code == 200
    assert carol.post("/lobby/open", json={}, headers=headers).status_code == 403
    # The new host is not the creator: deleting stays creator/admin only.
    assert bob.delete(f"/tables/{table_id}").status_code == 403
    assert alice_id != bob_id and carol_id != bob_id

    assert bob.post(f"/tables/{table_id}/leave", json={}).json()["host_account_id"] == carol_id
    # Nobody left: the waiting table closes and disappears from every list.
    assert carol.post(f"/tables/{table_id}/leave", json={}).status_code == 200
    assert table_id not in [t["table_id"] for t in _listed(alice)]
    assert _join(alice, table_id).status_code == 404
    assert app.state.tables.entry(table_id) is None


def test_rejoin_returns_same_seat_and_token_from_second_browser_and_double_click(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")

    table = _create(alice, "Rejoin table")
    table_id = table["table_id"]
    first = _join(bob, table_id)
    assert first.status_code == 200, first.text
    assert first.json()["account_id"] == bob_id
    token, member_id = first.json()["token"], first.json()["member_id"]

    # Double click / StrictMode remount: the same seat, the same token.
    again = _join(bob, table_id)
    assert (again.json()["token"], again.json()["member_id"]) == (token, member_id)
    assert again.json()["account_id"] == bob_id

    # A second browser logged into the same account gets the very same seat.
    second_browser = enter_client(app)
    _login(app, second_browser, "Bob")
    rejoined = _join(second_browser, table_id)
    assert (rejoined.json()["token"], rejoined.json()["member_id"]) == (token, member_id)

    # One account never takes two seats at one table.
    view = next(t for t in _listed(bob) if t["table_id"] == table_id)
    bob_members = [m for m in view["members"] if m["name"] == "Bob"]
    assert len(bob_members) == 1

    # Seated at the start, Bob comes back to his seat mid-game with the same token.
    ctx = app.state.tables.get(table_id)
    assert ctx is not None
    ctx.seats.bind({"p1": member_id})
    ctx.seats.mark_game_started()
    back = _join(second_browser, table_id)
    assert back.json()["token"] == token
    assert back.json()["player_id"] == "p1"
    assert back.json()["spectator"] is False

    # A brand-new account after the start watches instead of taking a seat.
    dave, dave_id = _account(app, admin, "Dave")
    watched = _join(dave, table_id)
    assert watched.status_code == 200, watched.text
    assert watched.json()["spectator"] is True
    assert watched.json()["account_id"] == dave_id
    assert _join(dave, table_id).json()["token"] == watched.json()["token"]


def _ws_token_dead(app: FastAPI, table_id: str, token: str) -> int:
    probe = enter_client(app)
    res = probe.get(
        "/state",
        headers={**_table_headers(table_id), SEAT_TOKEN_HEADER: token, **REMOTE},
    )
    return res.status_code


def test_block_reset_and_delete_kill_seat_tokens_and_sockets_at_every_table(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    first = _create(alice, "Sever one")
    second = _create(alice, "Sever two")
    tokens = {}
    for table in (first, second):
        # Alice sits too, so severing Bob does not empty (and close) the tables.
        assert _join(alice, table["table_id"]).status_code == 200
        joined = _join(bob, table["table_id"])
        assert joined.status_code == 200, joined.text
        tokens[table["table_id"]] = joined.json()["token"]

    def open_socket(token: str, table_id: str) -> Any:
        socket_cm = bob.websocket_connect(
            f"/ws?table={table_id}&token={token}", headers=REMOTE
        )
        socket = socket_cm.__enter__()
        assert socket.receive_json()  # the first envelope
        return socket_cm, socket

    # --- block ---
    socket_cm, socket = open_socket(tokens[first["table_id"]], first["table_id"])
    blocked = admin.post(f"/admin/accounts/{bob_id}/block", json={})
    assert blocked.status_code == 200, blocked.text
    with pytest.raises(WebSocketDisconnect) as closed:
        socket.receive_json()
    assert closed.value.code == 4401
    socket_cm.__exit__(None, None, None)
    for table_id, token in tokens.items():
        assert _ws_token_dead(app, table_id, token) == 401
    assert bob.get("/account/me").status_code == 401

    # --- reset password (also kills seat tokens and sockets) ---
    assert admin.post(f"/admin/accounts/{bob_id}/unblock", json={}).status_code == 200
    _login(app, bob, "Bob")
    rejoined = _join(bob, first["table_id"])
    assert rejoined.status_code == 200, rejoined.text
    token = rejoined.json()["token"]
    socket_cm, socket = open_socket(token, first["table_id"])
    reset = admin.post(
        f"/admin/accounts/{bob_id}/reset-password", json={"password": "brand new password"}
    )
    assert reset.status_code == 200, reset.text
    with pytest.raises(WebSocketDisconnect) as closed:
        socket.receive_json()
    assert closed.value.code == 4401
    socket_cm.__exit__(None, None, None)
    assert _ws_token_dead(app, first["table_id"], token) == 401
    assert bob.get("/account/me").status_code == 401

    # --- delete ---
    bob.cookies.clear()
    relogin = bob.post(
        "/account/login", json={"nick": "Bob", "password": "brand new password"}
    )
    assert relogin.status_code == 200, relogin.text
    rejoined = _join(bob, second["table_id"])
    assert rejoined.status_code == 200, rejoined.text
    token = rejoined.json()["token"]
    assert admin.delete(f"/admin/accounts/{bob_id}").status_code == 200
    assert _ws_token_dead(app, second["table_id"], token) == 401
    assert bob.get("/account/me").status_code == 401


def test_tables_survive_restart_and_one_corrupt_save_does_not_stop_the_server(
    tmp_path: Path,
) -> None:
    saves = tmp_path / "saves"
    accounts_path = tmp_path / "accounts.sqlite"

    def build() -> FastAPI:
        return create_app(
            store=EventStore(":memory:"),
            initial_state=GameState(),
            public=True,
            accounts_path=accounts_path,
            saves_dir=saves,
        )

    first_app = build()
    with TestClient(first_app) as client:
        _store(first_app).create_admin("Root", PASSWORD)
        _login(first_app, client, "Root")
        invite = client.post("/admin/invites", json={}).json()["token"]
        alice = TestClient(first_app)
        alice.post(
            "/account/register",
            json={"invite_token": invite, "nick": "Alice", "password": PASSWORD},
        )
        invite = client.post("/admin/invites", json={}).json()["token"]
        bob = TestClient(first_app)
        bob.post(
            "/account/register",
            json={"invite_token": invite, "nick": "Bob", "password": PASSWORD},
        )
        good = _create(alice, "Good table")
        bad = _create(alice, "Bad table", "private")
        joined = _join(bob, good["table_id"])
        assert joined.status_code == 200, joined.text
        bob_token = joined.json()["token"]
        headers = _table_headers(good["table_id"])
        assert alice.post("/lobby/open", json={}, headers=headers).status_code == 200
        started = alice.post(
            "/game/new",
            json={"players": [{"faction_id": "sol"}, {"faction_id": "arborec"}]},
            headers=headers,
        )
        assert started.status_code == 200, started.text

    bad_dir = saves / "tables" / bad["table_id"]
    bad_saves = list(bad_dir.glob("*.db"))
    assert bad_saves
    for path in bad_saves:
        path.write_bytes(b"this is not a sqlite save")

    second_app = build()
    with TestClient(second_app) as client:
        _login(second_app, client, "Alice")
        listed = {t["table_id"]: t for t in _listed(client)}
        assert good["table_id"] in listed
        assert bad["table_id"] not in listed  # its save is corrupt: skipped, server up
        _login(second_app, client, "Root")
        assert bad["table_id"] in [t["table_id"] for t in _listed(client)]  # admin still sees it
        _login(second_app, client, "Alice")
        assert listed[good["table_id"]]["state"] == "playing"

        invite = _store(second_app).create_invite()[1]
        bob = TestClient(second_app)
        bob.post(
            "/account/register",
            json={"invite_token": invite, "nick": "Carol", "password": PASSWORD},
        )
        _login(second_app, bob, "Bob")
        rejoined = _join(bob, good["table_id"])
        assert rejoined.status_code == 200, rejoined.text
        assert rejoined.json()["token"] == bob_token  # same seat after the restart
        state = bob.get("/state", headers=_table_headers(good["table_id"]))
        assert state.status_code == 200, state.text
        assert len(state.json()["state"]["players"]) == 2
        assert client.get("/account/me").status_code == 200
        # Attempt 3 item 8: the reopened context names its own (latest) save.
        reopened_ctx = second_app.state.tables.get(good["table_id"])
        assert reopened_ctx is not None
        good_dir = saves / "tables" / good["table_id"]
        latest = max(good_dir.glob("*.db"), key=lambda p: p.stat().st_mtime)
        assert reopened_ctx.save_name == latest.name


def test_two_simultaneous_creates_and_joins(tmp_path: Path) -> None:
    app = _app(tmp_path)
    _store(app).create_admin("Root", PASSWORD)
    _invite, invite = _store(app).create_invite()
    _store(app).register(invite, "Alice", PASSWORD)
    _account_row, alice_session = _store(app).login("Alice", PASSWORD)
    _invite, invite = _store(app).create_invite()
    _store(app).register(invite, "Bob", PASSWORD)
    _account_row, bob_session = _store(app).login("Bob", PASSWORD)

    async def scenario() -> tuple[list[Any], list[Any]]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_headers = {"Cookie": f"{SESSION_COOKIE}={alice_session}"}
            created = await asyncio.gather(
                client.post(
                    "/tables", json={"name": "Race A"}, headers=alice_headers
                ),
                client.post(
                    "/tables", json={"name": "Race B"}, headers=alice_headers
                ),
            )
            table_id = created[0].json()["table_id"]
            bob_headers = {"Cookie": f"{SESSION_COOKIE}={bob_session}"}
            joined = await asyncio.gather(
                client.post(f"/tables/{table_id}/join", json={}, headers=bob_headers),
                client.post(f"/tables/{table_id}/join", json={}, headers=bob_headers),
            )
            return list(created), list(joined)

    created, joined = asyncio.run(scenario())
    assert [res.status_code for res in created] == [201, 201]
    assert created[0].json()["table_id"] != created[1].json()["table_id"]
    assert [res.status_code for res in joined] == [200, 200]
    assert joined[0].json()["token"] == joined[1].json()["token"]
    assert joined[0].json()["member_id"] == joined[1].json()["member_id"]


def test_table_creation_runs_off_the_event_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    assert alice.portal is not None
    loop_thread = alice.portal.call(threading.get_ident)
    seen: list[int] = []
    original = TableRegistry.create

    def spy(self: Any, *args: Any, **kwargs: Any) -> Any:
        seen.append(threading.get_ident())
        return original(self, *args, **kwargs)

    monkeypatch.setattr(TableRegistry, "create", spy)
    res = alice.post("/tables", json={"name": "Off loop"})
    assert res.status_code == 201, res.text
    assert seen and loop_thread not in seen


def test_delete_route_uses_close_soon_never_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 5 from the T-0834 review: DELETE must not await close() (deadlock)."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    table = _create(alice, "Soon table")
    calls: list[str] = []

    async def boom(self: Any, table_id: str) -> None:
        raise AssertionError("DELETE must not call close()")

    original_soon = TableRegistry.close_soon

    def spy_soon(self: Any, table_id: str) -> Any:
        calls.append(table_id)
        return original_soon(self, table_id)

    monkeypatch.setattr(TableRegistry, "close", boom)
    monkeypatch.setattr(TableRegistry, "close_soon", spy_soon)
    res = alice.delete(f"/tables/{table['table_id']}")
    assert res.status_code == 200, res.text
    assert calls == [table["table_id"]]


def test_hub_chat_limits_history_bound_and_online_expiry_on_injected_clock(
    tmp_path: Path,
) -> None:
    clock = Clock()
    app = _app(tmp_path, clock=clock)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")

    assert alice.post("/lobby-hub/chat", json={"text": "  "}).status_code == 422
    too_long = alice.post("/lobby-hub/chat", json={"text": "x" * 501})
    assert too_long.status_code == 422

    first = alice.post("/lobby-hub/chat", json={"text": "hello hub"})
    assert first.status_code == 200, first.text
    assert first.json()["messages"][-1]["text"] == "hello hub"
    assert first.json()["messages"][-1]["sender"] == "Alice"

    for index in range(HUB_CHAT_LIMIT + 5):
        clock.advance(2.1)  # stay under the per-account rate limit (attempt 2)
        res = alice.post("/lobby-hub/chat", json={"text": f"msg {index}"})
        assert res.status_code == 200, res.text
    history = alice.get("/lobby-hub/chat").json()["messages"]
    assert len(history) == HUB_CHAT_LIMIT
    assert history[0]["seq"] == 7  # seqs 1..206 posted, oldest 6 dropped
    assert history[-1]["text"] == f"msg {HUB_CHAT_LIMIT + 4}"
    after = alice.get("/lobby-hub/chat?after=205").json()["messages"]
    assert [m["seq"] for m in after] == [206]

    # Online: a table WebSocket touches Bob; the injected clock expires him.
    table = _create(alice, "Online table")
    joined = _join(bob, table["table_id"])
    assert joined.status_code == 200, joined.text
    with bob.websocket_connect(
        f"/ws?table={table['table_id']}&token={joined.json()['token']}", headers=REMOTE
    ) as socket:
        assert socket.receive_json()
        nicks = {e["nick"] for e in alice.get("/lobby-hub/online").json()["online"]}
        assert {"Alice", "Bob"} <= nicks
        clock.advance(61.0)
        nicks = {e["nick"] for e in alice.get("/lobby-hub/online").json()["online"]}
        assert "Bob" not in nicks
        assert "Alice" in nicks  # Alice's own hub visit just touched her


def test_hub_and_table_routes_commit_nothing_to_the_default_table(tmp_path: Path) -> None:
    state = GameState(
        round_number=2,
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )
    prefs = state.players["p1"].private.reaction_prefs
    prefs.only_involved = True  # a private marker: hub posts must not touch game state
    app = _app(tmp_path, initial_state=state)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")
    default_ctx = app.state.ctx
    seq_before = default_ctx.service.current_seq()

    table = _create(alice, "Quiet table")
    assert _join(bob, table["table_id"]).status_code == 200
    assert alice.post("/lobby-hub/chat", json={"text": "quiet"}).status_code == 200
    assert alice.get("/lobby-hub/online").status_code == 200
    assert alice.post(f"/tables/{table['table_id']}/leave", json={}).status_code == 200
    assert alice.delete(f"/tables/{table['table_id']}").status_code == 200
    assert alice_id

    assert default_ctx.service.current_seq() == seq_before
    after = default_ctx.service.current_state().players["p1"].private.reaction_prefs
    assert after.only_involved is True


def test_accounts_db_made_before_this_ticket_still_opens(tmp_path: Path) -> None:
    path = tmp_path / "old-accounts.sqlite"
    conn = sqlite3.connect(str(path))
    conn.executescript(
        """
        CREATE TABLE accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nick TEXT NOT NULL,
            nick_lower TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0, blocked INTEGER NOT NULL DEFAULT 0,
            created_at REAL NOT NULL);
        CREATE TABLE invites (
            id INTEGER PRIMARY KEY AUTOINCREMENT, token_hash TEXT NOT NULL UNIQUE,
            created_by INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
            created_at REAL NOT NULL, expires_at REAL NOT NULL, used_at REAL,
            used_by INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
            revoked_at REAL);
        CREATE TABLE sessions (
            token_hash TEXT PRIMARY KEY,
            account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            created_at REAL NOT NULL, expires_at REAL NOT NULL);
        CREATE TABLE login_attempts (
            nick_lower TEXT PRIMARY KEY, failures INTEGER NOT NULL DEFAULT 0,
            locked_until REAL NOT NULL DEFAULT 0, first_lock_at REAL NOT NULL DEFAULT 0,
            updated_at REAL NOT NULL DEFAULT 0);
        """
    )
    conn.commit()
    conn.close()

    store = AccountStore(path, now=lambda: 1_700_000_000.0)
    account = store.create_admin("Root", PASSWORD)
    meta = store.create_table(
        "legacy-table", name="Legacy", creator_account_id=account.id, visibility="private"
    )
    assert meta.table_id == "legacy-table"
    assert store.get_table("legacy-table") == meta
    assert store.list_tables_visible(account.id) == [meta]
    store.close()


def test_local_play_without_accounts_is_unchanged(tmp_path: Path) -> None:
    state = GameState(
        round_number=1,
        phase=Phase.ACTION,
        players={"p1": PlayerState(player_id="p1", faction="sol", color="blue")},
    )
    app = _app(tmp_path, public=False, initial_state=state)
    client = enter_client(app)
    assert client.get("/state").status_code == 200
    assert client.get("/network/me").json()["network"] is False
    # The hub needs a login; local play itself never does.
    assert client.get("/tables").status_code == 401
    assert client.post("/tables", json={"name": "Nope"}).status_code == 401
    assert client.get("/lobby-hub/online").status_code == 401
    assert _store(app).list_tables() == []


# --- Attempt 2: review fixes ------------------------------------------------------


def _flatten_routes(routes: list[Any]) -> Iterator[APIRoute]:
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        inner = getattr(route, "original_router", None)
        if inner is not None:
            yield from _flatten_routes(list(inner.routes))


def test_private_table_gate_covers_every_route_generated_from_the_app(
    tmp_path: Path,
) -> None:
    """Item 1: privacy lives in the shared gate, so EVERY route (and /ws) of a
    private table answers an uninvited account like a missing table."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")
    private = _create(alice, "Gate table", "private")
    table_id = private["table_id"]
    assert alice.post(
        f"/tables/{table_id}/invite", json={"account_id": bob_id}
    ).status_code == 200
    bob_token = _join(bob, table_id).json()["token"]

    checked = 0
    for route in _flatten_routes(list(app.routes)):
        methods = (route.methods or set()) - {"OPTIONS", "HEAD"}
        if not methods:
            continue
        method = sorted(methods)[0]
        path = route.path
        if path.startswith(("/account", "/admin", "/tables", "/lobby-hub")):
            continue  # hub/account paths resolve on the default table by design
        if table_optional_request(method, path):
            continue  # public static data ignores the table id by design
        url = re.sub(r"\{[^}]+\}", table_id, path)
        res = carol.request(
            method,
            url,
            headers={TABLE_HEADER: table_id, **REMOTE},
            json={} if method in {"POST", "PUT", "PATCH", "DELETE"} else None,
        )
        assert res.status_code == 404, (method, path, res.status_code, res.text)
        assert res.json()["detail"] == UNKNOWN_TABLE_DETAIL, (method, path, res.text)
        checked += 1
    assert checked >= 100  # the sweep really covered the app's route list

    # WebSocket: a logged-in stranger gets the missing-table close (4404); an
    # anonymous caller gets 4401 for private and missing alike (public oracle).
    for client, expected in ((carol, TABLE_CLOSE_CODE),):
        with (
            pytest.raises(WebSocketDisconnect) as closed,
            client.websocket_connect(f"/ws?table={table_id}", headers=REMOTE) as socket,
        ):
            socket.receive_json()
        assert closed.value.code == expected
    anon = enter_client(app)
    for probe_id in (table_id, "no-such-table"):
        with (
            pytest.raises(WebSocketDisconnect) as closed,
            anon.websocket_connect(f"/ws?table={probe_id}", headers=REMOTE) as socket,
        ):
            socket.receive_json()
        assert closed.value.code == 4401

    # Allowed: the invited account (cookie), a seat-token holder, the host token.
    headers = _table_headers(table_id)
    assert bob.get("/state", headers=headers).status_code == 200
    assert bob.post("/lobby/join", json={"name": "Bob"}, headers=headers).status_code == 200
    with bob.websocket_connect(f"/ws?table={table_id}", headers=REMOTE) as socket:
        assert socket.receive_json()
    ctx = app.state.tables.get(table_id)
    assert ctx is not None
    direct = ctx.seats.join("Dave")  # a token issued at the seat layer directly
    probe = enter_client(app)
    assert (
        probe.get(
            "/state",
            headers={**headers, SEAT_TOKEN_HEADER: direct.token, **REMOTE},
        ).status_code
        == 200
    )
    assert (
        probe.get(
            "/state",
            headers={**headers, SEAT_TOKEN_HEADER: ctx.seats.host_token, **REMOTE},
        ).status_code
        == 200
    )
    assert bob_token  # the API-issued seat token from the join above


def test_seat_token_alone_is_not_a_login_after_logout(tmp_path: Path) -> None:
    """Item 2: only the session cookie counts as logged in."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    table = _create(alice, "Login table")
    joined = _join(bob, table["table_id"])
    assert joined.status_code == 200, joined.text
    token = joined.json()["token"]
    assert bob.post("/account/logout", json={}).status_code == 200

    probe = enter_client(app)  # no cookies at all
    headers = {**_table_headers(table["table_id"]), SEAT_TOKEN_HEADER: token, **REMOTE}
    assert probe.get("/state", headers=headers).status_code == 200  # the seat works
    assert probe.get("/tables", headers={SEAT_TOKEN_HEADER: token}).status_code == 401
    assert probe.get("/account/me", headers={SEAT_TOKEN_HEADER: token}).status_code == 401
    assert (
        probe.get("/lobby-hub/online", headers={SEAT_TOKEN_HEADER: token}).status_code
        == 401
    )

    # On the default table the linked token also resolves with account_id set —
    # still not a login (the cookie is gone). Attempt 3 item 7: use that DEFAULT
    # -valid token on the hub routes too, so reverting only require_account to
    # account_id would let these through (200/201 instead of 401).
    default_ctx = app.state.ctx
    linked = default_ctx.seats.join("Bob", account_id=bob_id)
    default_headers = {SEAT_TOKEN_HEADER: linked.token}
    assert probe.get("/account/me", headers=default_headers).status_code == 401
    assert probe.get("/tables", headers=default_headers).status_code == 401
    assert (
        probe.post(
            "/tables", json={"name": "Sneaky"}, headers=default_headers
        ).status_code
        == 401
    )
    assert _store(app).list_tables() != []  # only Alice's table; nothing created
    assert [t.name for t in _store(app).list_tables()] == ["Login table"]
    assert probe.get("/lobby-hub/online", headers=default_headers).status_code == 401
    assert (
        probe.post(
            "/lobby-hub/chat", json={"text": "sneaky"}, headers=default_headers
        ).status_code
        == 401
    )
    assert token


def test_host_handover_when_creator_never_seated_and_when_host_blocked_or_deleted(
    tmp_path: Path,
) -> None:
    """Item 3: hand-over (or empty-table close) in every host-exit shape."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")

    # (a) The creator never took a seat; leaving still hands over to Bob.
    first = _create(alice, "No-seat host")
    assert _join(bob, first["table_id"]).status_code == 200
    assert _join(carol, first["table_id"]).status_code == 200
    left = alice.post(f"/tables/{first['table_id']}/leave", json={})
    assert left.status_code == 200, left.text
    assert left.json()["host_account_id"] == bob_id
    assert _store(app).get_table(first["table_id"]) is not None
    meta = _store(app).get_table(first["table_id"])
    assert meta is not None and meta.host_account_id == bob_id
    assert app.state.tables.table_host(first["table_id"]) == bob_id

    # (b) The host (Bob, seated) is blocked: Carol becomes host, Bob's seat dies.
    assert admin.post(f"/admin/accounts/{bob_id}/block", json={}).status_code == 200
    meta = _store(app).get_table(first["table_id"])
    assert meta is not None and meta.host_account_id == _carol_id
    assert app.state.tables.table_host(first["table_id"]) == _carol_id

    # (c) The host never seated is deleted outright: hand over the same way.
    second = _create(alice, "Deleted host")
    assert _join(carol, second["table_id"]).status_code == 200
    assert admin.delete(f"/admin/accounts/{alice_id}").status_code == 200
    meta = _store(app).get_table(second["table_id"])
    assert meta is not None and meta.host_account_id == _carol_id
    assert app.state.tables.table_host(second["table_id"]) == _carol_id

    # (d) The sole seated member is deleted: the empty waiting table closes.
    third = _create(carol, "Sole member")
    assert _join(carol, third["table_id"]).status_code == 200
    dave, dave_id = _account(app, admin, "Dave")
    assert _join(dave, third["table_id"]).status_code == 200
    assert _join(carol, third["table_id"]).status_code == 200  # Carol seated too
    # Carol deletes her own... admin deletes Dave (sole other member) is covered
    # by (c)-style paths; here delete Carol, leaving Alice-less table with Dave.
    assert admin.delete(f"/admin/accounts/{_carol_id}").status_code == 200
    meta = _store(app).get_table(third["table_id"])
    assert meta is not None and meta.host_account_id == dave_id


def test_sole_member_blocked_or_deleted_closes_the_empty_waiting_table(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")

    blocked = _create(alice, "Block sole")
    assert _join(bob, blocked["table_id"]).status_code == 200
    assert admin.post(f"/admin/accounts/{bob_id}/block", json={}).status_code == 200
    assert app.state.tables.entry(blocked["table_id"]) is None
    assert blocked["table_id"] not in [t["table_id"] for t in _listed(alice)]

    third = _create(alice, "Delete sole")
    assert admin.post(f"/admin/accounts/{bob_id}/unblock", json={}).status_code == 200
    _login(app, bob, "Bob")
    assert _join(bob, third["table_id"]).status_code == 200
    assert admin.delete(f"/admin/accounts/{bob_id}").status_code == 200
    assert app.state.tables.entry(third["table_id"]) is None
    assert third["table_id"] not in [t["table_id"] for t in _listed(alice)]
    assert app.state.tables.table_host(third["table_id"]) is None


def test_missing_save_at_restart_is_logged_and_skipped_never_recreated(
    tmp_path: Path,
) -> None:
    """Item 7: a missing save directory at restart skips the table; the row stays
    for the admin, and no fresh empty game is invented."""
    saves = tmp_path / "saves"

    def build() -> FastAPI:
        return create_app(
            store=EventStore(":memory:"),
            initial_state=GameState(),
            public=True,
            accounts_path=tmp_path / "accounts.sqlite",
            saves_dir=saves,
        )

    first_app = build()
    with TestClient(first_app) as client:
        _store(first_app).create_admin("Root", PASSWORD)
        _login(first_app, client, "Root")
        invite = client.post("/admin/invites", json={}).json()["token"]
        alice = TestClient(first_app)
        alice.post(
            "/account/register",
            json={"invite_token": invite, "nick": "Alice", "password": PASSWORD},
        )
        gone = _create(alice, "Gone table")
        kept = _create(alice, "Kept table")
    table_dir = saves / "tables" / gone["table_id"]
    assert table_dir.is_dir()
    shutil.rmtree(table_dir)

    second_app = build()
    with TestClient(second_app) as client:
        _login(second_app, client, "Alice")
        assert gone["table_id"] not in [t["table_id"] for t in _listed(client)]
        assert kept["table_id"] in [t["table_id"] for t in _listed(client)]
        assert _store(second_app).get_table(gone["table_id"]) is not None
        _login(second_app, client, "Root")
        assert gone["table_id"] in [t["table_id"] for t in _listed(client)]
        # Attempt 3 item 8: the admin can delete a row whose save is missing.
        assert client.delete(f"/tables/{gone['table_id']}").status_code == 200
        assert _store(second_app).get_table(gone["table_id"]) is None
    assert not table_dir.exists()


def test_open_tables_cap_per_account_admins_exempt(tmp_path: Path) -> None:
    """Item 9: at most MAX_OPEN_TABLES_PER_ACCOUNT open tables per creator."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    created = [_create(alice, f"Table {i}") for i in range(MAX_OPEN_TABLES_PER_ACCOUNT)]
    over = alice.post("/tables", json={"name": "One too many"})
    assert over.status_code == 422, over.text
    assert f"{MAX_OPEN_TABLES_PER_ACCOUNT} open tables" in over.json()["detail"]

    for index in range(MAX_OPEN_TABLES_PER_ACCOUNT + 1):
        res = admin.post("/tables", json={"name": f"Admin {index}"})
        assert res.status_code == 201, res.text

    assert alice.delete(f"/tables/{created[0]['table_id']}").status_code == 200
    assert alice.post("/tables", json={"name": "Back under cap"}).status_code == 201


def test_leaving_twice_and_leaving_after_start(tmp_path: Path) -> None:
    """Items 13/14: leave is idempotent; after the start the seat (and socket)
    are kept, so coming back returns the same seat."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")
    table = _create(alice, "Leave table")
    table_id = table["table_id"]
    for client in (alice, bob, carol):
        assert _join(client, table_id).status_code == 200

    first = alice.post(f"/tables/{table_id}/leave", json={})
    assert first.status_code == 200 and first.json()["host_account_id"] == bob_id
    again = alice.post(f"/tables/{table_id}/leave", json={})
    assert again.status_code == 200, again.text
    assert again.json()["host_account_id"] == bob_id

    ctx = app.state.tables.get(table_id)
    assert ctx is not None
    bob_member = next(m for m in ctx.seats.members() if m.name == "Bob")
    ctx.seats.bind({"p1": bob_member.member_id})
    ctx.seats.mark_game_started()
    with bob.websocket_connect(
        f"/ws?table={table_id}&token={bob_member.token}", headers=REMOTE
    ) as socket:
        assert socket.receive_json()
        assert ctx.manager.connection_count == 1
        left = bob.post(f"/tables/{table_id}/leave", json={})
        assert left.status_code == 200, left.text
        assert ctx.manager.connection_count == 1  # socket kept (item 13)
        assert bob_member.member_id in [m.member_id for m in ctx.seats.members()]
        assert (
            bob.get(
                "/state",
                headers={
                    **_table_headers(table_id),
                    SEAT_TOKEN_HEADER: bob_member.token,
                },
            ).status_code
            == 200
        )
        assert bob.post(f"/tables/{table_id}/leave", json={}).status_code == 200


def test_hub_chat_rate_limit_per_account_on_injected_clock(tmp_path: Path) -> None:
    """Item 14: sliding-window rate limit on the injected clock; text stays raw."""
    from src.api.routers.tables import HUB_CHAT_RATE_LIMIT

    clock = Clock()
    app = _app(tmp_path, clock=clock)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")

    for index in range(HUB_CHAT_RATE_LIMIT):
        res = alice.post("/lobby-hub/chat", json={"text": f"<b>msg {index}</b>"})
        assert res.status_code == 200, res.text
    over = alice.post("/lobby-hub/chat", json={"text": "one too many"})
    assert over.status_code == 429
    # Per account: Bob is unaffected, and Alice's text is stored raw.
    assert bob.post("/lobby-hub/chat", json={"text": "bob here"}).status_code == 200
    messages = alice.get("/lobby-hub/chat").json()["messages"]
    assert messages[0]["text"] == "<b>msg 0</b>"
    clock.advance(61.0)
    assert alice.post("/lobby-hub/chat", json={"text": "after a minute"}).status_code == 200


def _poll_until(probe: Callable[[], bool], client: TestClient) -> None:
    assert client.portal is not None
    for _ in range(1000):
        if probe():
            return
        client.portal.call(asyncio.sleep, 0.01)
    raise AssertionError("condition not reached")


def test_delete_retry_after_timed_out_close(tmp_path: Path) -> None:
    """Item 4: the metadata row survives a timed-out close, GET /tables hides the
    pending table from non-admins, and a repeated DELETE finishes the close."""
    app = _app(tmp_path, close_timeout=0.05)
    _store(app).create_admin("Root", PASSWORD)
    _invite, invite = _store(app).create_invite()
    _store(app).register(invite, "Alice", PASSWORD)
    _account_row, alice_session = _store(app).login("Alice", PASSWORD)
    _admin_row, admin_session = _store(app).login("Root", PASSWORD)
    started = threading.Event()
    release = threading.Event()

    @app.get("/test/slow-delete-retry")
    def slow(ctx: Any = Depends(get_ctx)) -> dict[str, bool]:
        started.set()
        assert release.wait(timeout=5)
        return {"ok": True}

    async def scenario() -> dict[str, Any]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_headers = {"Cookie": f"{SESSION_COOKIE}={alice_session}"}
            created = await client.post(
                "/tables", json={"name": "Retry table"}, headers=alice_headers
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            from src.api.context import TABLE_HEADER as TH

            slow_task = asyncio.create_task(
                client.get(
                    "/test/slow-delete-retry",
                    headers={TH: table_id, **alice_headers},
                )
            )
            await asyncio.wait_for(asyncio.to_thread(started.wait, 2.0), timeout=3.0)
            first = await client.delete(
                f"/tables/{table_id}", headers=alice_headers
            )
            assert first.status_code == 200, first.text
            # Wait (still holding the slow request) until the close task has
            # timed out for real: pending retained, handle dropped.
            for _ in range(500):
                if table_id not in app.state.tables._closing_tasks:  # noqa: SLF001
                    break
                await asyncio.sleep(0.01)
            admin_headers = {"Cookie": f"{SESSION_COOKIE}={admin_session}"}
            alice_list = await client.get("/tables", headers=alice_headers)
            admin_list = await client.get("/tables", headers=admin_headers)
            interim = {
                "pending": app.state.tables.pending_close(table_id) is not None,
                "row_kept": _store(app).get_table(table_id) is not None,
                # Attempt 4 item 2: the creator (who may retry) sees it, marked.
                "alice_sees": table_id in [t["table_id"] for t in alice_list.json()],
                "alice_closing": next(
                    (
                        t["closing"]
                        for t in alice_list.json()
                        if t["table_id"] == table_id
                    ),
                    None,
                ),
                "admin_sees": table_id in [t["table_id"] for t in admin_list.json()],
                "table_id": table_id,
            }
            release.set()
            slow_done = await slow_task
            assert slow_done.status_code == 200, slow_done.text
            retry = await client.delete(
                f"/tables/{table_id}", headers=alice_headers
            )
            assert retry.status_code == 200, retry.text
            for _ in range(500):
                if _store(app).get_table(table_id) is None:
                    break
                await asyncio.sleep(0.01)
            interim["row_gone_after_retry"] = _store(app).get_table(table_id) is None
            interim["pending_gone"] = app.state.tables.pending_close(table_id) is None
            return interim

    try:
        result = asyncio.run(scenario())
    finally:
        release.set()
    assert result["pending"] is True
    assert result["row_kept"] is True
    assert result["alice_sees"] is True
    assert result["alice_closing"] is True
    assert result["admin_sees"] is True
    assert result["row_gone_after_retry"] is True, result
    assert result["pending_gone"] is True, result


def test_hub_handlers_count_in_flight_on_the_target_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 6: /tables/{id}/* (and collection GET /tables) count as in flight on
    the target table(s), so close() drains them instead of shutting the store."""
    app = _app(tmp_path)
    _store(app).create_admin("Root", PASSWORD)
    _invite, invite = _store(app).create_invite()
    _store(app).register(invite, "Alice", PASSWORD)
    _account_row, alice_session = _store(app).login("Alice", PASSWORD)
    store = _store(app)
    original_get = store.get_table
    entered = threading.Event()
    release = threading.Event()
    block = {"on": True}

    def blocking_get(table_id: str) -> Any:
        if block["on"]:
            entered.set()
            assert release.wait(timeout=5)
        return original_get(table_id)

    monkeypatch.setattr(store, "get_table", blocking_get)

    async def scenario() -> dict[str, Any]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {"Cookie": f"{SESSION_COOKIE}={alice_session}"}
            block["on"] = False
            created = await client.post(
                "/tables", json={"name": "Counted table"}, headers=headers
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            target_ctx = app.state.tables.get(table_id)
            default_ctx = app.state.ctx
            assert target_ctx is not None
            block["on"] = True
            entered.clear()
            joining = asyncio.create_task(
                client.post(f"/tables/{table_id}/join", json={}, headers=headers)
            )
            await asyncio.wait_for(asyncio.to_thread(entered.wait, 2.0), timeout=3.0)
            during_join = {
                "target_in_flight": target_ctx.in_flight,
                "default_in_flight": default_ctx.in_flight,
            }
            release.set()
            joined = await joining
            assert joined.status_code == 200, joined.text
            return {"table_id": table_id, **during_join}

    result = asyncio.run(scenario())
    assert result["target_in_flight"] == 1
    assert result["default_in_flight"] == 0


def test_concurrent_join_cannot_sneak_onto_a_table_being_emptied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 5: empty-check + teardown under the game lock — a join queued behind
    the leave gets the closing answer, never a token for the vanishing table."""
    app = _app(tmp_path)
    _store(app).create_admin("Root", PASSWORD)
    sessions: dict[str, str] = {}
    for nick in ("Alice", "Bob", "Carol"):
        _invite, invite = _store(app).create_invite()
        _store(app).register(invite, nick, PASSWORD)
        sessions[nick] = _store(app).login(nick, PASSWORD)[1]
    entered = threading.Event()
    release = threading.Event()
    original_kick = SeatRegistry.kick

    def blocking_kick(self: SeatRegistry, member_id: str) -> None:
        entered.set()
        assert release.wait(timeout=5)
        original_kick(self, member_id)

    monkeypatch.setattr(SeatRegistry, "kick", blocking_kick)

    async def scenario() -> tuple[Any, Any]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            carol_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Carol']}"}
            created = await client.post(
                "/tables", json={"name": "Vanishing table"}, headers=alice_h
            )
            table_id = created.json()["table_id"]
            joined_bob = await client.post(
                f"/tables/{table_id}/join", json={}, headers=bob_h
            )
            assert joined_bob.status_code == 200, joined_bob.text
            leaving = asyncio.create_task(
                client.post(f"/tables/{table_id}/leave", json={}, headers=bob_h)
            )
            await asyncio.wait_for(asyncio.to_thread(entered.wait, 2.0), timeout=3.0)
            joining = asyncio.create_task(
                client.post(f"/tables/{table_id}/join", json={}, headers=carol_h)
            )
            await asyncio.sleep(0.1)  # Carol is queued on the game lock now
            release.set()
            return await leaving, await joining

    left, joined = asyncio.run(scenario())
    assert left.status_code == 200, left.text
    assert joined.status_code == 404, joined.text
    assert "token" not in joined.text


# --- Attempt 3 -------------------------------------------------------------------


def test_deleted_table_stays_deleted_across_restart_even_after_timed_out_close(
    tmp_path: Path,
) -> None:
    """Item 1: closing is durably marked BEFORE the answer; a restart skips the
    row and finishes the cleanup instead of resurrecting the table (save files
    themselves are kept)."""
    saves = tmp_path / "saves"
    accounts_path = tmp_path / "accounts.sqlite"
    app = _app(tmp_path, close_timeout=0.05, saves_dir=saves)
    accounts_path = tmp_path / "accounts.sqlite"
    assert app.state.accounts  # the store of _app already points there
    _store(app).create_admin("Root", PASSWORD)
    _invite, invite = _store(app).create_invite()
    _store(app).register(invite, "Alice", PASSWORD)
    _row, alice_session = _store(app).login("Alice", PASSWORD)
    started = threading.Event()
    release = threading.Event()

    @app.get("/test/slow-restart-delete")
    def slow(ctx: Any = Depends(get_ctx)) -> dict[str, bool]:
        started.set()
        assert release.wait(timeout=5)
        return {"ok": True}

    async def scenario() -> tuple[str, bool, bool]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {"Cookie": f"{SESSION_COOKIE}={alice_session}"}
            created = await client.post(
                "/tables", json={"name": "Doomed table"}, headers=headers
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            from src.api.context import TABLE_HEADER as TH

            slow_task = asyncio.create_task(
                client.get(
                    "/test/slow-restart-delete", headers={TH: table_id, **headers}
                )
            )
            await asyncio.wait_for(asyncio.to_thread(started.wait, 2.0), timeout=3.0)
            deleted = await client.delete(f"/tables/{table_id}", headers=headers)
            assert deleted.status_code == 200, deleted.text
            marked = _store(app).get_table(table_id)
            marked_closing = marked is not None and marked.closing
            # Let the close time out for real (pending retained), then "restart"
            # while it is still pending: the row is durably closing.
            for _ in range(500):
                if table_id not in app.state.tables._closing_tasks:  # noqa: SLF001
                    break
                await asyncio.sleep(0.01)
            timed_out = app.state.tables.pending_close(table_id) is not None
            second = create_app(
                store=EventStore(":memory:"),
                initial_state=GameState(),
                public=True,
                accounts_path=accounts_path,
                saves_dir=saves,
            )
            row_gone = second.state.accounts.get_table(table_id) is None
            not_opened = second.state.tables.entry(table_id) is None
            release.set()
            await slow_task
            await app.state.tables.close(table_id)
            return table_id, (marked_closing and timed_out), (row_gone and not_opened)

    try:
        table_id, marked_and_timed_out, skipped_on_restart = asyncio.run(scenario())
    finally:
        release.set()
    assert marked_and_timed_out
    assert skipped_on_restart
    assert list((saves / "tables" / table_id).glob("*.db"))  # save files kept


def test_accounts_db_with_old_game_tables_schema_gains_closing_column(
    tmp_path: Path,
) -> None:
    """Item 1: an accounts DB whose game_tables predates `closing` still opens."""
    path = tmp_path / "old-game-tables.sqlite"
    conn = sqlite3.connect(str(path))
    conn.executescript(
        """
        CREATE TABLE accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nick TEXT NOT NULL,
            nick_lower TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0, blocked INTEGER NOT NULL DEFAULT 0,
            created_at REAL NOT NULL);
        CREATE TABLE game_tables (
            table_id TEXT PRIMARY KEY, name TEXT NOT NULL,
            creator_account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
            host_account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
            visibility TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'waiting',
            save_name TEXT, created_at REAL NOT NULL);
        INSERT INTO accounts VALUES (1, 'Root', 'root', 'x', 1, 0, 1.0);
        INSERT INTO game_tables VALUES ('legacy', 'Legacy', 1, 1, 'public',
            'waiting', 'g.db', 2.0);
        """
    )
    conn.commit()
    conn.close()

    store = AccountStore(path, now=lambda: 1_700_000_100.0)
    meta = store.get_table("legacy")
    assert meta is not None and meta.closing is False
    assert store.mark_table_closing("legacy") is True
    marked = store.get_table("legacy")
    assert marked is not None and marked.closing is True
    created = store.create_table(
        "fresh", name="Fresh", creator_account_id=1, visibility="private"
    )
    assert created.closing is False
    store.close()


def test_cap_counts_current_host_atomically_and_finished_games(tmp_path: Path) -> None:
    """Item 2: two parallel creates at 2 charged tables -> one 201, one 422. The
    charge follows the HOST (hand-over moves it, hand-over never refused), a
    finished game still counts, and its host can delete it to free the slot."""
    app = _app(tmp_path)
    _store(app).create_admin("Root", PASSWORD)
    sessions: dict[str, str] = {}
    ids: dict[str, int] = {}
    for nick in ("Alice", "Bob"):
        _invite, invite = _store(app).create_invite()
        account, _session = _store(app).register(invite, nick, PASSWORD)
        ids[nick] = account.id
        sessions[nick] = _store(app).login(nick, PASSWORD)[1]

    async def scenario() -> dict[str, Any]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            out: dict[str, Any] = {}
            for name in ("A1", "A2"):
                res = await client.post("/tables", json={"name": name}, headers=alice_h)
                assert res.status_code == 201, res.text
            raced = await asyncio.gather(
                client.post("/tables", json={"name": "Race 1"}, headers=alice_h),
                client.post("/tables", json={"name": "Race 2"}, headers=alice_h),
            )
            out["race_statuses"] = sorted(r.status_code for r in raced)
            third = next(r for r in raced if r.status_code == 201).json()
            joined = await client.post(
                f"/tables/{third['table_id']}/join", json={}, headers=bob_h
            )
            assert joined.status_code == 200, joined.text
            left = await client.post(
                f"/tables/{third['table_id']}/leave", json={}, headers=alice_h
            )
            assert left.status_code == 200 and left.json()["host_account_id"] == ids["Bob"]
            # Alice no longer charged for the handed-over table: she can create.
            again = await client.post("/tables", json={"name": "A4"}, headers=alice_h)
            out["alice_after_handover"] = again.status_code
            # Bob is charged for it: two more creates fill him to 3, next is 422.
            names = []
            for name in ("B1", "B2"):
                res = await client.post("/tables", json={"name": name}, headers=bob_h)
                assert res.status_code == 201, res.text
                names.append(res.json()["table_id"])
            over = await client.post("/tables", json={"name": "B3"}, headers=bob_h)
            out["bob_over_cap"] = over.status_code
            # Finish Bob's handed-over table: it still counts (store open)...
            ctx = app.state.tables.get(third["table_id"])
            assert ctx is not None
            bob_member = next(m for m in ctx.seats.members() if m.name == "Bob")
            ctx.seats.bind({"p1": bob_member.member_id})
            ctx.seats.mark_game_started()
            state = ctx.service.current_state()
            state.winner_id = "p1"
            ctx.service.replace_state(state, label="test:finish")
            still_over = await client.post(
                "/tables", json={"name": "B3"}, headers=bob_h
            )
            out["bob_finished_still_counts"] = still_over.status_code
            # ...the creator (not host) cannot delete it, its host can.
            creator_delete = await client.delete(
                f"/tables/{third['table_id']}", headers=alice_h
            )
            out["creator_delete_finished"] = creator_delete.status_code
            host_delete = await client.delete(
                f"/tables/{third['table_id']}", headers=bob_h
            )
            out["host_delete_finished"] = host_delete.status_code
            for _ in range(500):  # slot frees once the close really finished
                if app.state.tables.pending_close(third["table_id"]) is None:
                    break
                await asyncio.sleep(0.01)
            freed = await client.post("/tables", json={"name": "B3"}, headers=bob_h)
            out["bob_after_freeing"] = freed.status_code
            return out

    result = asyncio.run(scenario())
    assert result == {
        "race_statuses": [201, 422],
        "alice_after_handover": 201,
        "bob_over_cap": 422,
        "bob_finished_still_counts": 422,
        "creator_delete_finished": 403,
        "host_delete_finished": 200,
        "bob_after_freeing": 201,
    }


def test_gate_skips_metadata_lookup_for_seat_bot_and_public_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 4: no accounts-DB read when a seat/host/bot token already grants
    access, and none for a (memory-known) public table; a private table with a
    session account still checks the DB (gate not weakened)."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    private = _create(alice, "Spy private", "private")
    public = _create(alice, "Spy public")
    assert alice.post(
        f"/tables/{private['table_id']}/invite", json={"account_id": bob_id}
    ).status_code == 200
    bob_token = _join(bob, private["table_id"]).json()["token"]
    ctx = app.state.tables.get(private["table_id"])
    assert ctx is not None

    store = _store(app)
    original_get = store.get_table
    calls: list[str] = []

    def counting_get(table_id: str) -> Any:
        calls.append(table_id)
        return original_get(table_id)

    monkeypatch.setattr(store, "get_table", counting_get)
    probe = enter_client(app)

    calls.clear()
    assert (
        probe.get(
            "/state",
            headers={
                **_table_headers(private["table_id"]),
                SEAT_TOKEN_HEADER: bob_token,
                **REMOTE,
            },
        ).status_code
        == 200
    )
    assert calls == []  # seated player: token short-circuits the lookup

    calls.clear()
    assert (
        probe.get(
            "/state",
            headers={
                **_table_headers(private["table_id"]),
                SEAT_TOKEN_HEADER: ctx.seats.bot_token,
                **REMOTE,
            },
        ).status_code
        == 200
    )
    assert calls == []  # bot token likewise

    calls.clear()
    assert bob.get("/state", headers=_table_headers(public["table_id"])).status_code == 200
    assert calls == []  # public table: in-memory visibility, no DB read

    calls.clear()
    assert bob.get("/state", headers=_table_headers(private["table_id"])).status_code == 200
    assert calls  # private + session account: the DB check still happens


def test_create_and_join_do_not_load_full_state_on_the_event_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 3: current_state() (full JSON load) never runs on the loop thread
    during our async create/join handlers."""
    from src.api.state_service import StateService

    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    assert alice.portal is not None
    loop_thread = alice.portal.call(threading.get_ident)
    seen: list[int] = []
    original = StateService.current_state

    def spy(self: Any) -> Any:
        seen.append(threading.get_ident())
        return original(self)

    monkeypatch.setattr(StateService, "current_state", spy)
    created = alice.post("/tables", json={"name": "Off-loop table"})
    assert created.status_code == 201, created.text
    joined = _join(alice, created.json()["table_id"])
    assert joined.status_code == 200, joined.text
    assert seen
    assert loop_thread not in seen


def test_severing_one_failing_table_does_not_stop_the_others(tmp_path: Path) -> None:
    """Item 6: a table that blows up during severing is logged; the admin action
    still succeeds and the other tables sever fine."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    first = _create(alice, "Fragile table")
    second = _create(alice, "Sturdy table")
    assert _join(alice, first["table_id"]).status_code == 200
    assert _join(alice, second["table_id"]).status_code == 200
    bob_tokens = {
        t["table_id"]: _join(bob, t["table_id"]).json()["token"]
        for t in (first, second)
    }
    ctx1 = app.state.tables.get(first["table_id"])
    assert ctx1 is not None

    def boom(_account_id: int) -> bool:
        raise RuntimeError("kick boom")

    ctx1.seats.kick_account = boom
    blocked = admin.post(f"/admin/accounts/{bob_id}/block", json={})
    assert blocked.status_code == 200, blocked.text
    assert _ws_token_dead(app, second["table_id"], bob_tokens[second["table_id"]]) == 401


def test_severing_covers_a_pending_table_so_the_token_is_dead_after_reopen(
    tmp_path: Path,
) -> None:
    """Item 6: closing/pending tables are severed too; after the close is
    retried and the save reopened, the deleted account's token stays dead."""
    app = _app(tmp_path, close_timeout=0.05)
    _store(app).create_admin("Root", PASSWORD)
    sessions: dict[str, str] = {}
    ids: dict[str, int] = {}
    for nick in ("Alice", "Bob"):
        _invite, invite = _store(app).create_invite()
        account, _s = _store(app).register(invite, nick, PASSWORD)
        ids[nick] = account.id
        sessions[nick] = _store(app).login(nick, PASSWORD)[1]
    _root, root_session = _store(app).login("Root", PASSWORD)
    started = threading.Event()
    release = threading.Event()
    bob_token: list[str] = []

    @app.get("/test/slow-sever-pending")
    def slow(ctx: Any = Depends(get_ctx)) -> dict[str, bool]:
        started.set()
        assert release.wait(timeout=5)
        return {"ok": True}

    async def scenario() -> int:
        from src.api.context import TABLE_HEADER as TH

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            admin_h = {"Cookie": f"{SESSION_COOKIE}={root_session}"}
            created = await client.post(
                "/tables", json={"name": "Pending sever"}, headers=alice_h
            )
            table_id = created.json()["table_id"]
            joined = await client.post(
                f"/tables/{table_id}/join", json={}, headers=bob_h
            )
            assert joined.status_code == 200, joined.text
            bob_token.append(joined.json()["token"])
            slow_task = asyncio.create_task(
                client.get("/test/slow-sever-pending", headers={TH: table_id, **alice_h})
            )
            await asyncio.wait_for(asyncio.to_thread(started.wait, 2.0), timeout=3.0)
            closing = asyncio.create_task(app.state.tables.close(table_id))
            await closing  # times out -> pending
            assert app.state.tables.pending_close(table_id) is not None
            deleted = await client.delete(
                f"/admin/accounts/{ids['Bob']}", headers=admin_h
            )
            assert deleted.status_code == 200, deleted.text
            release.set()
            await slow_task
            await app.state.tables.close(table_id)  # retry finishes the close
            assert app.state.tables.pending_close(table_id) is None
            await asyncio.to_thread(
                app.state.tables.create, table_id, network=True, public=True
            )
            probe = await client.get(
                "/state",
                headers={TH: table_id, SEAT_TOKEN_HEADER: bob_token[0], **REMOTE},
            )
            return probe.status_code

    try:
        status = asyncio.run(scenario())
    finally:
        release.set()
        rows = _store(app).list_tables()
        ctx = app.state.tables.get(rows[0].table_id) if rows else None
        if ctx is not None:
            ctx.service.close()
        app.state.ctx.service.close()
    assert status == 401


def test_handover_skips_members_with_missing_accounts(tmp_path: Path) -> None:
    """Item 6: hand-over picks the next member whose account actually exists.
    (A ghost member linked to a nonexistent account id is seeded directly at
    the seat layer — via the API such a member cannot be created.)"""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    carol, carol_id = _account(app, admin, "Carol")
    table = _create(alice, "Ghost successor")
    table_id = table["table_id"]
    ctx = app.state.tables.get(table_id)
    assert ctx is not None
    ctx.seats.join("Ghost", account_id=999_999)
    assert _join(carol, table_id).status_code == 200
    left = alice.post(f"/tables/{table_id}/leave", json={})
    assert left.status_code == 200, left.text
    assert left.json()["host_account_id"] == carol_id


def test_last_member_leaving_clears_host_in_db_and_started_host_delete_clears_memory(
    tmp_path: Path,
) -> None:
    """Item 5: emptying a table clears the DB host; deleting a started table's
    host account clears the in-memory host."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")

    first = _create(alice, "Clear host table")
    assert _join(bob, first["table_id"]).status_code == 200
    assert bob.post(f"/tables/{first['table_id']}/leave", json={}).status_code == 200
    assert app.state.tables.table_host(first["table_id"]) is None
    _poll_until(
        lambda: (m := _store(app).get_table(first["table_id"])) is None
        or m.host_account_id is None,
        alice,
    )
    meta = _store(app).get_table(first["table_id"])
    assert meta is None or meta.host_account_id is None

    second = _create(alice, "Started host")
    assert _join(alice, second["table_id"]).status_code == 200
    ctx = app.state.tables.get(second["table_id"])
    assert ctx is not None
    ctx.seats.bind({"p1": next(m.member_id for m in ctx.seats.members() if m.name == "Alice")})
    ctx.seats.mark_game_started()
    assert app.state.tables.table_host(second["table_id"]) == alice_id
    assert admin.delete(f"/admin/accounts/{alice_id}").status_code == 200
    assert app.state.tables.table_host(second["table_id"]) is None
    # Attempt 4 item 4: the DB host is cleared too, so memory and DB agree.
    started_meta = _store(app).get_table(second["table_id"])
    assert started_meta is not None and started_meta.host_account_id is None


def test_admin_can_retry_a_timed_out_close(tmp_path: Path) -> None:
    """Item 8: the admin retry of a timed-out close finishes it and drops the row."""
    app = _app(tmp_path, close_timeout=0.05)
    _store(app).create_admin("Root", PASSWORD)
    _invite, invite = _store(app).create_invite()
    _store(app).register(invite, "Alice", PASSWORD)
    _row, alice_session = _store(app).login("Alice", PASSWORD)
    _row, admin_session = _store(app).login("Root", PASSWORD)
    started = threading.Event()
    release = threading.Event()

    @app.get("/test/slow-admin-retry")
    def slow(ctx: Any = Depends(get_ctx)) -> dict[str, bool]:
        started.set()
        assert release.wait(timeout=5)
        return {"ok": True}

    async def scenario() -> tuple[str, int]:
        from src.api.context import TABLE_HEADER as TH

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={alice_session}"}
            admin_h = {"Cookie": f"{SESSION_COOKIE}={admin_session}"}
            created = await client.post(
                "/tables", json={"name": "Admin retry"}, headers=alice_h
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            slow_task = asyncio.create_task(
                client.get("/test/slow-admin-retry", headers={TH: table_id, **alice_h})
            )
            await asyncio.wait_for(asyncio.to_thread(started.wait, 2.0), timeout=3.0)
            first = await client.delete(f"/tables/{table_id}", headers=alice_h)
            assert first.status_code == 200, first.text
            for _ in range(500):
                if table_id not in app.state.tables._closing_tasks:  # noqa: SLF001
                    break
                await asyncio.sleep(0.01)
            assert app.state.tables.pending_close(table_id) is not None
            assert _store(app).get_table(table_id) is not None
            release.set()
            await slow_task
            retry = await client.delete(f"/tables/{table_id}", headers=admin_h)
            for _ in range(500):
                if _store(app).get_table(table_id) is None:
                    break
                await asyncio.sleep(0.01)
            return table_id, retry.status_code

    try:
        table_id, retry_status = asyncio.run(scenario())
    finally:
        release.set()
    assert retry_status == 200
    assert _store(app).get_table(table_id) is None


def test_handed_over_host_retries_closing_table_and_frees_cap_slot(
    tmp_path: Path,
) -> None:
    """Items 1–2 (attempt 4): a second DELETE while the first close is still
    draining answers 200 (never 500); the current host who was handed the table
    may retry it and sees it marked closing (a mere member does not); once the
    close finishes, the host's cap slot is free."""
    app = _app(tmp_path, close_timeout=5.0)
    _store(app).create_admin("Root", PASSWORD)
    sessions: dict[str, str] = {}
    for nick in ("Alice", "Bob", "Carol"):
        _invite, invite = _store(app).create_invite()
        _store(app).register(invite, nick, PASSWORD)
        sessions[nick] = _store(app).login(nick, PASSWORD)[1]
    started = threading.Event()
    release = threading.Event()

    @app.get("/test/slow-handover-retry")
    def slow(ctx: Any = Depends(get_ctx)) -> dict[str, bool]:
        started.set()
        assert release.wait(timeout=5)
        return {"ok": True}

    async def scenario() -> dict[str, Any]:
        from src.api.context import TABLE_HEADER as TH

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            carol_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Carol']}"}
            created = await client.post(
                "/tables", json={"name": "Handed closing"}, headers=alice_h
            )
            table_id = created.json()["table_id"]
            for headers in (bob_h, carol_h):
                joined = await client.post(
                    f"/tables/{table_id}/join", json={}, headers=headers
                )
                assert joined.status_code == 200, joined.text
            left = await client.post(
                f"/tables/{table_id}/leave", json={}, headers=alice_h
            )
            assert left.status_code == 200, left.text  # Bob is host now
            for name in ("B1", "B2"):  # Bob hosts 3 incl. the handed-over table
                res = await client.post("/tables", json={"name": name}, headers=bob_h)
                assert res.status_code == 201, res.text
            slow_task = asyncio.create_task(
                client.get("/test/slow-handover-retry", headers={TH: table_id, **alice_h})
            )
            await asyncio.wait_for(asyncio.to_thread(started.wait, 2.0), timeout=3.0)
            first = await client.delete(f"/tables/{table_id}", headers=alice_h)
            assert first.status_code == 200, first.text
            for _ in range(500):
                if app.state.tables.pending_close(table_id) is not None:
                    break
                await asyncio.sleep(0.01)
            bob_list = await client.get("/tables", headers=bob_h)
            carol_list = await client.get("/tables", headers=carol_h)
            views = {t["table_id"]: t for t in bob_list.json()}
            # Second DELETE while the first close is still draining: 200, not 500.
            retry = await client.delete(f"/tables/{table_id}", headers=bob_h)
            release.set()
            await slow_task
            for _ in range(500):
                if _store(app).get_table(table_id) is None:
                    break
                await asyncio.sleep(0.01)
            freed = await client.post("/tables", json={"name": "B3"}, headers=bob_h)
            return {
                "bob_sees_closing": views.get(table_id, {}).get("closing"),
                "carol_sees": table_id in [t["table_id"] for t in carol_list.json()],
                "retry_status": retry.status_code,
                "row_gone": _store(app).get_table(table_id) is None,
                "freed_status": freed.status_code,
            }

    try:
        result = asyncio.run(scenario())
    finally:
        release.set()
        for open_id in app.state.tables.ids():
            ctx = app.state.tables.get(open_id)
            if ctx is not None and open_id != "default":
                ctx.service.close()
        app.state.ctx.service.close()
    assert result["bob_sees_closing"] is True
    assert result["carol_sees"] is False
    assert result["retry_status"] == 200
    assert result["row_gone"] is True
    assert result["freed_status"] == 201


def test_hub_request_counts_in_flight_on_a_pending_close_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 1: a /tables/{id}/* handler counts on entry(id) OR pending_close(id),
    so draining a pending close waits for it."""
    app = _app(tmp_path, close_timeout=0.05)
    _store(app).create_admin("Root", PASSWORD)
    _invite, invite = _store(app).create_invite()
    _store(app).register(invite, "Alice", PASSWORD)
    _row, alice_session = _store(app).login("Alice", PASSWORD)
    started = threading.Event()
    release = threading.Event()

    @app.get("/test/slow-pending-count")
    def slow(ctx: Any = Depends(get_ctx)) -> dict[str, bool]:
        started.set()
        assert release.wait(timeout=5)
        return {"ok": True}

    store = _store(app)
    original_get = store.get_table
    entered = threading.Event()
    block_release = threading.Event()
    block = {"on": False}

    def blocking_get(table_id: str) -> Any:
        if block["on"]:
            entered.set()
            assert block_release.wait(timeout=5)
        return original_get(table_id)

    monkeypatch.setattr(store, "get_table", blocking_get)

    async def scenario() -> dict[str, int]:
        from src.api.context import TABLE_HEADER as TH

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {"Cookie": f"{SESSION_COOKIE}={alice_session}"}
            created = await client.post(
                "/tables", json={"name": "Pending counted"}, headers=headers
            )
            table_id = created.json()["table_id"]
            pending_ctx = app.state.tables.get(table_id)
            assert pending_ctx is not None
            slow_task = asyncio.create_task(
                client.get("/test/slow-pending-count", headers={TH: table_id, **headers})
            )
            await asyncio.wait_for(asyncio.to_thread(started.wait, 2.0), timeout=3.0)
            deleted = await client.delete(f"/tables/{table_id}", headers=headers)
            assert deleted.status_code == 200, deleted.text
            for _ in range(500):
                if table_id not in app.state.tables._closing_tasks:  # noqa: SLF001
                    break
                await asyncio.sleep(0.01)
            assert app.state.tables.pending_close(table_id) is not None
            baseline = pending_ctx.in_flight  # the slow GET
            block["on"] = True
            joining = asyncio.create_task(
                client.post(f"/tables/{table_id}/join", json={}, headers=headers)
            )
            await asyncio.wait_for(asyncio.to_thread(entered.wait, 2.0), timeout=3.0)
            during = {
                "pending_in_flight": pending_ctx.in_flight - baseline,
                "default_in_flight": app.state.ctx.in_flight,
            }
            block_release.set()
            joined = await joining
            assert joined.status_code == 404, joined.text
            release.set()
            await slow_task
            await app.state.tables.close(table_id)
            return during

    try:
        during = asyncio.run(scenario())
    finally:
        release.set()
        block_release.set()
        app.state.ctx.service.close()
    assert during["pending_in_flight"] == 1
    assert during["default_in_flight"] == 0


def test_severing_a_pending_table_counts_in_flight_and_clears_its_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Items 1+4: severing counts on the pending table while it kicks (so the
    close drain cannot shut the store under the persist), and clears the
    deleted host's id in memory and DB."""
    app = _app(tmp_path, close_timeout=0.05)
    _store(app).create_admin("Root", PASSWORD)
    sessions: dict[str, str] = {}
    ids: dict[str, int] = {}
    for nick in ("Alice", "Bob"):
        _invite, invite = _store(app).create_invite()
        account, _s = _store(app).register(invite, nick, PASSWORD)
        ids[nick] = account.id
        sessions[nick] = _store(app).login(nick, PASSWORD)[1]
    _root, root_session = _store(app).login("Root", PASSWORD)
    started = threading.Event()
    release = threading.Event()

    @app.get("/test/slow-sever-count")
    def slow(ctx: Any = Depends(get_ctx)) -> dict[str, bool]:
        started.set()
        assert release.wait(timeout=5)
        return {"ok": True}

    async def scenario() -> dict[str, Any]:
        from src.api.context import TABLE_HEADER as TH

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            admin_h = {"Cookie": f"{SESSION_COOKIE}={root_session}"}
            created = await client.post(
                "/tables", json={"name": "Pending sever count"}, headers=alice_h
            )
            table_id = created.json()["table_id"]
            joined = await client.post(f"/tables/{table_id}/join", json={}, headers=bob_h)
            assert joined.status_code == 200, joined.text
            slow_task = asyncio.create_task(
                client.get("/test/slow-sever-count", headers={TH: table_id, **alice_h})
            )
            await asyncio.wait_for(asyncio.to_thread(started.wait, 2.0), timeout=3.0)
            deleted = await client.delete(f"/tables/{table_id}", headers=alice_h)
            assert deleted.status_code == 200, deleted.text
            for _ in range(500):
                if table_id not in app.state.tables._closing_tasks:  # noqa: SLF001
                    break
                await asyncio.sleep(0.01)
            pending = app.state.tables.pending_close(table_id)
            assert pending is not None
            entered = threading.Event()
            kick_release = threading.Event()
            original_kick = pending.ctx.seats.kick_account

            def blocking_kick(account_id: int) -> bool:
                entered.set()
                assert kick_release.wait(timeout=5)
                return bool(original_kick(account_id))

            monkeypatch.setattr(pending.ctx.seats, "kick_account", blocking_kick)
            severing = asyncio.create_task(
                client.delete(f"/admin/accounts/{ids['Alice']}", headers=admin_h)
            )
            await asyncio.wait_for(asyncio.to_thread(entered.wait, 2.0), timeout=3.0)
            during = pending.ctx.in_flight
            kick_release.set()
            severed = await severing
            assert severed.status_code == 200, severed.text
            meta = _store(app).get_table(table_id)
            release.set()
            await slow_task
            await app.state.tables.close(table_id)
            return {
                "in_flight_during_kick": during,
                "registry_host": app.state.tables.table_host(table_id),
                "db_host": meta.host_account_id if meta else None,
            }

    try:
        result = asyncio.run(scenario())
    finally:
        release.set()
        app.state.ctx.service.close()
    assert result["in_flight_during_kick"] >= 1
    assert result["registry_host"] is None
    assert result["db_host"] is None


def test_hub_and_account_requests_do_not_prune_default_table_spectators(
    tmp_path: Path,
) -> None:
    """Item 3: pruning (which persists seats) must not run on the loop for hub
    or account routes resolving on the default table; ordinary game routes
    still prune."""
    clock = Clock()
    app = _app(tmp_path, clock=clock)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    ctx = app.state.ctx
    ctx.seats.watch("Watcher", now=clock())
    assert len(ctx.seats.spectators()) == 1
    clock.advance(121.0)  # past SPECTATOR_GRACE_SECONDS
    assert alice.get("/tables").status_code == 200
    assert alice.get("/account/me").status_code == 200
    assert len(ctx.seats.spectators()) == 1  # hub/account paths did not prune
    assert alice.get("/network/me").status_code == 200  # ordinary game route
    assert len(ctx.seats.spectators()) == 0


# --- T-0871: lobby leftovers ------------------------------------------------------


def test_expired_spectator_polling_hub_routes_does_not_extend_the_slot(
    tmp_path: Path,
) -> None:
    """T-0871: a stale tab polling hub/account routes with its spectator token
    must not refresh the slot (prune=False still refuses the expired watcher,
    without writing); the next game request frees the slot. An active
    spectator polling inside the grace window is refreshed as before."""
    clock = Clock()
    app = _app(tmp_path, clock=clock)
    _admin(app)
    ctx = app.state.ctx
    watcher = ctx.seats.watch("Watcher", now=clock())
    probe = enter_client(app)
    headers = {SEAT_TOKEN_HEADER: watcher.token}

    # Inside the grace window the hub poll is presence: it refreshes.
    clock.advance(100.0)
    assert probe.get("/tables", headers=headers).status_code == 401  # no login
    assert watcher.last_seen_at == clock.now
    clock.advance(100.0)  # 100s since the refresh: still active
    assert probe.get("/account/me", headers=headers).status_code == 401
    assert watcher.last_seen_at == clock.now
    assert len(ctx.seats.spectators()) == 1

    # Past the grace window the polls neither refresh nor prune (no write on
    # those paths): last_seen stays put and the slot is freed by the next
    # game request instead.
    last_seen = watcher.last_seen_at
    clock.advance(121.0)
    assert probe.get("/tables", headers=headers).status_code == 401
    assert probe.get("/account/me", headers=headers).status_code == 401
    assert watcher.last_seen_at == last_seen
    assert len(ctx.seats.spectators()) == 1  # not pruned by the hub paths
    assert (
        probe.get("/state", headers={**headers, **REMOTE}).status_code == 401
    )
    assert len(ctx.seats.spectators()) == 0  # the game route pruned it


def test_severing_during_table_close_all_sticks_in_the_reopened_save(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """T-0871: severing (admin delete) that starts while the final
    ``manager.close_all`` of a table close is still running logs no failure,
    and the kick is in the save when the table is reopened — the removed
    account's token is refused. A double DELETE during the close answers 200."""
    app = _app(tmp_path)
    _store(app).create_admin("Root", PASSWORD)
    sessions: dict[str, str] = {}
    ids: dict[str, int] = {}
    for nick in ("Alice", "Bob"):
        _invite, invite = _store(app).create_invite()
        account, _s = _store(app).register(invite, nick, PASSWORD)
        ids[nick] = account.id
        sessions[nick] = _store(app).login(nick, PASSWORD)[1]
    _root, root_session = _store(app).login("Root", PASSWORD)
    kick_release = threading.Event()

    async def scenario() -> tuple[int, int, int]:
        from src.api.context import TABLE_HEADER as TH

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            admin_h = {"Cookie": f"{SESSION_COOKIE}={root_session}"}
            created = await client.post(
                "/tables", json={"name": "Sever during close"}, headers=alice_h
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            joined = await client.post(
                f"/tables/{table_id}/join",
                json={},
                headers={"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"},
            )
            assert joined.status_code == 200, joined.text
            bob_token = joined.json()["token"]
            table_ctx = app.state.tables.get(table_id)
            assert table_ctx is not None

            # Hold the final close inside close_all until the test lets go,
            # and hold the live kick in flight likewise. The close drains the
            # counted severing before shutting the store, so both gates are
            # released (below) before either task is awaited to completion.
            close_entered = asyncio.Event()
            close_release = asyncio.Event()
            original_close_all = table_ctx.manager.close_all

            async def delayed_close_all(*, code: int = 1001) -> None:
                close_entered.set()
                await close_release.wait()
                await original_close_all(code=code)

            table_ctx.manager.close_all = delayed_close_all
            original_kick = table_ctx.seats.kick_account

            def blocking_kick(account_id: int) -> bool:
                assert kick_release.wait(timeout=5)
                return bool(original_kick(account_id))

            table_ctx.seats.kick_account = blocking_kick

            closing = asyncio.create_task(app.state.tables.close(table_id))
            await asyncio.wait_for(close_entered.wait(), timeout=3.0)
            severing = asyncio.create_task(
                client.delete(f"/admin/accounts/{ids['Bob']}", headers=admin_h)
            )
            for _ in range(500):
                if table_ctx.in_flight >= 1:  # the sever has begun on this table
                    break
                await asyncio.sleep(0.01)
            assert table_ctx.in_flight >= 1
            # Double DELETE while the first close is still draining: 200.
            retry = await client.delete(f"/tables/{table_id}", headers=alice_h)
            retry_status = retry.status_code
            close_release.set()
            kick_release.set()
            await closing
            severed = await severing
            sever_status = severed.status_code
            assert sever_status == 200, severed.text
            # Reopen from the save: Bob's token must be dead.
            reopened_ctx = await asyncio.to_thread(
                app.state.tables.create, table_id, network=True, public=True
            )
            probe = await client.get(
                "/state",
                headers={TH: table_id, SEAT_TOKEN_HEADER: bob_token, **REMOTE},
            )
            reopened_ctx.service.close()
            return sever_status, retry_status, probe.status_code

    try:
        with caplog.at_level(logging.INFO, logger="src.api.routers.tables"):
            sever_status, retry_status, probe_status = asyncio.run(scenario())
    finally:
        kick_release.set()
        app.state.ctx.service.close()
    assert (sever_status, retry_status) == (200, 200)
    assert "Severing account" not in caplog.text
    assert probe_status == 401


# --- T-0871 attempt 2: check on open -----------------------------------------------


def _async_sessions(app: FastAPI, *nicks: str) -> tuple[dict[str, str], dict[str, int]]:
    """Store-level sessions for the async scenarios below (no HTTP login)."""
    sessions: dict[str, str] = {}
    ids: dict[str, int] = {}
    for nick in nicks:
        _invite, invite = _store(app).create_invite()
        account, _s = _store(app).register(invite, nick, PASSWORD)
        ids[nick] = account.id
        sessions[nick] = _store(app).login(nick, PASSWORD)[1]
    return sessions, ids


def test_block_and_delete_after_completed_close_stay_dead_on_reopen(tmp_path: Path) -> None:
    """Attempt 2 (a): block AND delete hit the server only after the table
    fully closed (severing never sees the table). Reopening from the save
    drops the member on load — token 401, also on a second reopen."""
    app = _app(tmp_path)
    _store(app).create_admin("Root", PASSWORD)
    sessions, ids = _async_sessions(app, "Alice", "Bob")
    _root, root_session = _store(app).login("Root", PASSWORD)

    async def scenario() -> list[int]:
        from src.api.context import TABLE_HEADER as TH

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            admin_h = {"Cookie": f"{SESSION_COOKIE}={root_session}"}

            async def roundtrip(action: str) -> list[int]:
                created = await client.post(
                    "/tables", json={"name": f"After close {action}"}, headers=alice_h
                )
                assert created.status_code == 201, created.text
                table_id = created.json()["table_id"]
                joined = await client.post(
                    f"/tables/{table_id}/join", json={}, headers=bob_h
                )
                assert joined.status_code == 200, joined.text
                token = joined.json()["token"]
                await app.state.tables.close(table_id)  # fully closed first
                assert app.state.tables.entry(table_id) is None
                assert app.state.tables.pending_close(table_id) is None
                if action == "block":
                    severed = await client.post(
                        f"/admin/accounts/{ids['Bob']}/block", json={}, headers=admin_h
                    )
                else:
                    severed = await client.delete(
                        f"/admin/accounts/{ids['Bob']}", headers=admin_h
                    )
                assert severed.status_code == 200, severed.text
                statuses: list[int] = []
                for _ in range(2):  # reopen, probe, close — twice
                    await asyncio.to_thread(
                        app.state.tables.create, table_id, network=True, public=True
                    )
                    probe = await client.get(
                        "/state",
                        headers={TH: table_id, SEAT_TOKEN_HEADER: token, **REMOTE},
                    )
                    statuses.append(probe.status_code)
                    await app.state.tables.close(table_id)
                return statuses

            statuses = await roundtrip("block")
            unblocked = await client.post(
                f"/admin/accounts/{ids['Bob']}/unblock", json={}, headers=admin_h
            )
            assert unblocked.status_code == 200, unblocked.text
            # Blocking deleted Bob's sessions: log him in afresh for round two.
            sessions["Bob"] = _store(app).login("Bob", PASSWORD)[1]
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            return statuses + await roundtrip("delete")

    try:
        result = asyncio.run(scenario())
    finally:
        app.state.ctx.service.close()
    assert result == [401, 401, 401, 401]


def test_load_state_file_of_older_save_drops_deleted_account_and_persists_it(
    tmp_path: Path,
) -> None:
    """Attempt 2 (b): 'Load game' (load_state_file) of an older save whose
    member's account was deleted in the meantime drops the member on load
    and persists the cleaned seats back into that save."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    table = _create(alice, "Older save table")
    table_id = table["table_id"]
    bob_token = _join(bob, table_id).json()["token"]
    assert alice.delete(f"/tables/{table_id}").status_code == 200
    _poll_until(
        lambda: app.state.tables.entry(table_id) is None
        and app.state.tables.pending_close(table_id) is None,
        alice,
    )
    assert admin.delete(f"/admin/accounts/{bob_id}").status_code == 200

    save_path = max(
        (tmp_path / "saves" / "tables" / table_id).glob("*.db"),
        key=lambda p: p.stat().st_mtime,
    )
    default_ctx = app.state.ctx
    try:
        default_ctx.load_state_file(save_path)
        member_names = [m.name for m in default_ctx.seats.members()]
        probe = enter_client(app)
        probe_status = probe.get(
            "/state", headers={SEAT_TOKEN_HEADER: bob_token, **REMOTE}
        ).status_code
        store = EventStore(save_path)
        try:
            meta = store.get_meta("seats") or ""
        finally:
            store.close()
    finally:
        default_ctx.service.close()
    assert "Bob" not in member_names
    assert probe_status == 401
    assert bob_token not in meta  # the cleaned seats were persisted


def test_unlinked_and_active_members_keep_their_seats_on_reopen(tmp_path: Path) -> None:
    """Attempt 2 (c): the check on open never touches a member with
    ``account_id=None`` (local/LAN/old saves) nor a still-active account."""
    app = _app(tmp_path)
    _store(app).create_admin("Root", PASSWORD)
    sessions, _ids = _async_sessions(app, "Alice", "Bob")

    async def scenario() -> tuple[list[str], list[str], int, int]:
        from src.api.context import TABLE_HEADER as TH

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            created = await client.post(
                "/tables", json={"name": "Kept seats"}, headers=alice_h
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            joined = await client.post(f"/tables/{table_id}/join", json={}, headers=bob_h)
            assert joined.status_code == 200, joined.text
            bob_token = joined.json()["token"]
            ctx = app.state.tables.get(table_id)
            assert ctx is not None
            guest = ctx.seats.join("Guest")  # account_id=None
            watcher = ctx.seats.watch("Watcher", now=ctx.service.now())
            await app.state.tables.close(table_id)
            reopened = await asyncio.to_thread(
                app.state.tables.create, table_id, network=True, public=True
            )
            try:
                names = sorted(m.name for m in reopened.seats.members())
                watchers = [w.name for w in reopened.seats.spectators()]
                guest_status = (
                    await client.get(
                        "/state",
                        headers={
                            TH: table_id,
                            SEAT_TOKEN_HEADER: guest.token,
                            **REMOTE,
                        },
                    )
                ).status_code
                bob_status = (
                    await client.get(
                        "/state",
                        headers={TH: table_id, SEAT_TOKEN_HEADER: bob_token, **REMOTE},
                    )
                ).status_code
            finally:
                await app.state.tables.close(table_id)
            assert watcher.name == "Watcher"
            return names, watchers, guest_status, bob_status

    try:
        names, watchers, guest_status, bob_status = asyncio.run(scenario())
    finally:
        app.state.ctx.service.close()
    assert names == ["Bob", "Guest"]
    assert watchers == ["Watcher"]
    assert (guest_status, bob_status) == (200, 200)


def test_late_counted_request_between_drain_and_claim_waits_for_the_close(
    tmp_path: Path,
) -> None:
    """Attempt 2 (d): a request counted after the drain but before the lock
    claim makes the close release the lock and re-drain: the request
    finishes, the store closes and the lock ends free. (Removing the
    release-before-re-drain deadlocks this until the close budget.)"""
    app = _app(tmp_path, close_timeout=3.0)
    _store(app).create_admin("Root", PASSWORD)
    sessions, _ids = _async_sessions(app, "Alice")

    async def scenario() -> tuple[bool, bool, bool, int]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            created = await client.post(
                "/tables", json={"name": "Late request"}, headers=headers
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            table_obj = app.state.tables.entry(table_id)
            assert table_obj is not None
            ctx = table_obj.ctx

            class SpyLock(asyncio.Lock):
                """Records the moment anyone queues on the held lock."""

                def __init__(self) -> None:
                    super().__init__()
                    self.queued = asyncio.Event()

                async def acquire(self) -> Literal[True]:
                    if self.locked():
                        self.queued.set()
                    return await super().acquire()

            spy = SpyLock()
            ctx.game_lock = spy
            holder_release = asyncio.Event()
            acquired = asyncio.Event()

            async def holder() -> None:
                async with ctx.game_lock:
                    acquired.set()
                    await holder_release.wait()

            holder_task = asyncio.create_task(holder())
            await asyncio.wait_for(acquired.wait(), timeout=3.0)
            closing = asyncio.create_task(app.state.tables.close(table_id))
            # Deterministic hand-off: the close queues on the lock first,
            # only then does the late request count itself in.
            await asyncio.wait_for(spy.queued.wait(), timeout=3.0)
            late_started = asyncio.Event()

            async def late() -> None:
                ctx.begin_request()
                late_started.set()
                try:
                    async with ctx.game_lock:
                        pass
                finally:
                    ctx.end_request()

            late_task = asyncio.create_task(late())
            await asyncio.wait_for(late_started.wait(), timeout=3.0)
            holder_release.set()
            await asyncio.wait_for(closing, timeout=10.0)
            # Bounded wait (not a bare await) so a broken close fails this
            # test instead of deadlocking it: the late request must finish.
            await asyncio.wait({late_task}, timeout=5.0)
            await holder_task
            return (
                table_obj.store_closed,
                app.state.tables.pending_close(table_id) is None,
                ctx.game_lock.locked(),
                ctx.in_flight,
            )

    try:
        result = asyncio.run(scenario())
    finally:
        app.state.ctx.service.close()
    assert result == (True, True, False, 0)


def test_close_times_out_on_a_held_game_lock_and_the_retry_works(tmp_path: Path) -> None:
    """Attempt 2 (e): the lock claim times out within the budget — close
    returns False internally (table stays pending, store open) — and a retry
    after the holder lets go finishes the close."""
    app = _app(tmp_path, close_timeout=0.3)
    _store(app).create_admin("Root", PASSWORD)
    sessions, _ids = _async_sessions(app, "Alice")

    async def scenario() -> tuple[bool, bool, bool, bool]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            created = await client.post(
                "/tables", json={"name": "Held lock"}, headers=headers
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            table_obj = app.state.tables.entry(table_id)
            assert table_obj is not None
            ctx = table_obj.ctx
            release_holder = asyncio.Event()
            acquired = asyncio.Event()

            async def holder() -> None:
                async with ctx.game_lock:
                    acquired.set()
                    await release_holder.wait()

            holder_task = asyncio.create_task(holder())
            await asyncio.wait_for(acquired.wait(), timeout=3.0)
            try:
                await app.state.tables.close(table_id)  # times out -> pending
                timed_out_pending = app.state.tables.pending_close(table_id) is not None
                store_open = ctx.service.current_state() is not None
            finally:
                release_holder.set()
                await holder_task
            await app.state.tables.close(table_id)  # retry finishes it
            return (
                timed_out_pending,
                store_open,
                app.state.tables.pending_close(table_id) is None,
                table_obj.store_closed,
            )

    try:
        result = asyncio.run(scenario())
    finally:
        app.state.ctx.service.close()
    assert result == (True, True, True, True)


def test_stalled_socket_close_does_not_block_severing_beyond_the_budget(
    tmp_path: Path,
) -> None:
    """Attempt 2 (f): the sockets close BEFORE the lock claim, bounded by
    close_timeout: severing (admin delete) completes while a socket close is
    stalled, the close then times out with the store open, and a retry
    after the stall clears finishes it."""
    app = _app(tmp_path, close_timeout=0.5)
    _store(app).create_admin("Root", PASSWORD)
    sessions, ids = _async_sessions(app, "Alice", "Bob")
    _root, root_session = _store(app).login("Root", PASSWORD)
    stall_release = asyncio.Event()

    async def scenario() -> tuple[int, bool, bool]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            admin_h = {"Cookie": f"{SESSION_COOKIE}={root_session}"}
            created = await client.post(
                "/tables", json={"name": "Stalled sockets"}, headers=alice_h
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            joined = await client.post(f"/tables/{table_id}/join", json={}, headers=bob_h)
            assert joined.status_code == 200, joined.text
            table_obj = app.state.tables.entry(table_id)
            assert table_obj is not None
            ctx = table_obj.ctx
            entered = asyncio.Event()
            original_close_all = ctx.manager.close_all

            async def stalled_close_all(*, code: int = 1001) -> None:
                entered.set()
                await stall_release.wait()
                await original_close_all(code=code)

            ctx.manager.close_all = stalled_close_all
            closing = asyncio.create_task(app.state.tables.close(table_id))
            await asyncio.wait_for(entered.wait(), timeout=3.0)
            severing = asyncio.create_task(
                client.delete(f"/admin/accounts/{ids['Bob']}", headers=admin_h)
            )
            severed = await asyncio.wait_for(severing, timeout=3.0)
            sever_status = severed.status_code
            await asyncio.wait_for(closing, timeout=3.0)  # budget expiry, no hang
            timed_out_pending = app.state.tables.pending_close(table_id) is not None
            stall_release.set()
            await app.state.tables.close(table_id)  # retry finishes it
            return (
                sever_status,
                timed_out_pending,
                app.state.tables.pending_close(table_id) is None,
            )

    try:
        result = asyncio.run(scenario())
    finally:
        stall_release.set()
        app.state.ctx.service.close()
    assert result == (200, True, True)


# --- T-0871 attempt 3: batch lookup, failure policy, attach/close gaps --------------


def test_spectator_with_blocked_or_deleted_account_is_gone_on_reopen(
    tmp_path: Path,
) -> None:
    """Attempt 3: a spectator (not just a member) linked to an account that
    is blocked, then deleted, after the close is dropped on reopen — its
    token gets 401."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")

    def spectator_round(action: str) -> tuple[int, list[Any]]:
        table = _create(alice, f"Spectator {action}")
        table_id = table["table_id"]
        assert _join(alice, table_id).status_code == 200
        ctx = app.state.tables.get(table_id)
        assert ctx is not None
        ctx.seats.mark_game_started()
        watched = _join(bob, table_id)
        assert watched.status_code == 200, watched.text
        assert watched.json()["spectator"] is True
        token = watched.json()["token"]
        assert admin.delete(f"/tables/{table_id}").status_code == 200
        _poll_until(
            lambda: app.state.tables.entry(table_id) is None
            and app.state.tables.pending_close(table_id) is None,
            alice,
        )
        if action == "block":
            assert admin.post(f"/admin/accounts/{bob_id}/block", json={}).status_code == 200
        else:
            assert admin.delete(f"/admin/accounts/{bob_id}").status_code == 200
        app.state.tables.create(table_id, network=True, public=True)
        reopened = app.state.tables.get(table_id)
        assert reopened is not None
        probe = enter_client(app)
        status = probe.get(
            "/state",
            headers={**_table_headers(table_id), SEAT_TOKEN_HEADER: token, **REMOTE},
        ).status_code
        spectators = list(reopened.seats.spectators())
        reopened.service.close()
        return status, spectators

    try:
        blocked_status, blocked_spectators = spectator_round("block")
        assert admin.post(f"/admin/accounts/{bob_id}/unblock", json={}).status_code == 200
        _login(app, bob, "Bob")  # blocking deleted the old sessions
        deleted_status, deleted_spectators = spectator_round("delete")
    finally:
        app.state.ctx.service.close()
    assert (blocked_status, deleted_status) == (401, 401)
    assert blocked_spectators == deleted_spectators == []


def test_dropped_member_is_gone_from_the_reopened_draft(tmp_path: Path) -> None:
    """Attempt 3: dropping a linked member on load also reseats the draft —
    the member's id is gone from the reopened draft's owners."""
    store = AccountStore(tmp_path / "accounts.sqlite", now=lambda: 0.0)
    try:
        store.create_admin("Root", PASSWORD)  # DB non-empty; id 777 is deleted
        seats = SeatRegistry(network=True, now=lambda: 0.0)
        bob = seats.join("Bob", account_id=777)
        carol = seats.join("Carol")
        slot = {"name": "", "controlType": "HUMAN", "factionId": "", "color": "", "seat": None}
        seats.set_draft(
            {
                "slots": [dict(slot), dict(slot)],
                "owners": [bob.member_id, carol.member_id],
                "mapString": "random",
                "step": 0,
            }
        )
        restored = SeatRegistry(
            saved=seats.to_json(),
            now=lambda: 0.0,
            invalid_account_ids=store.invalid_account_ids,
        )
    finally:
        store.close()
    owners = (restored.draft_view() or {})["owners"]
    assert bob.member_id not in owners
    assert carol.member_id in owners
    assert [m.name for m in restored.members()] == ["Carol"]


def test_empty_accounts_db_keeps_every_linked_seat(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Attempt 3: a fresh accounts DB with no accounts at all skips the
    check (logged) instead of wiping every linked seat from the saves."""
    store = AccountStore(tmp_path / "empty.sqlite", now=lambda: 0.0)
    try:
        seats = SeatRegistry(network=True, now=lambda: 0.0)
        seats.join("Bob", account_id=4242)
        with caplog.at_level(logging.INFO, logger="src.api.seats"):
            restored = SeatRegistry(
                saved=seats.to_json(),
                now=lambda: 0.0,
                invalid_account_ids=store.invalid_account_ids,
            )
    finally:
        store.close()
    assert [m.name for m in restored.members()] == ["Bob"]
    assert "no accounts" in caplog.text


def test_lookup_runs_once_for_a_full_table(tmp_path: Path) -> None:
    """Attempt 3: one batch lookup per load, with exactly the linked ids
    (unlinked members are not looked up)."""
    store = AccountStore(tmp_path / "accounts.sqlite", now=lambda: 0.0)
    try:
        admin = store.create_admin("Root", PASSWORD)
        _invite, invite = store.create_invite()
        carol, _session = store.register(invite, "Carol", PASSWORD)
        seats = SeatRegistry(network=True, now=lambda: 0.0)
        seats.join("Carol", account_id=carol.id)
        seats.join("Ghost", account_id=999_999)
        seats.join("Guest")
        seats.join("Root", account_id=admin.id)
        seats.watch("Watcher", account_id=999_998)
        calls: list[set[int]] = []

        def counting(ids: Any) -> set[int] | None:
            calls.append(set(ids))
            return store.invalid_account_ids(ids)

        restored = SeatRegistry(
            saved=seats.to_json(),
            now=lambda: 0.0,
            invalid_account_ids=counting,
        )
    finally:
        store.close()
    assert calls == [{carol.id, 999_999, admin.id, 999_998}]
    assert sorted(m.name for m in restored.members()) == ["Carol", "Guest", "Root"]
    assert restored.spectators() == []


def test_account_check_error_through_load_state_file_keeps_everyone(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Attempt 3 (failure policy): the batch lookup raising sqlite3.Error
    during load_state_file keeps every seat and the load succeeds — logged,
    never a 500 or a half-applied load."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    table = _create(alice, "Error policy table")
    table_id = table["table_id"]
    bob_token = _join(bob, table_id).json()["token"]
    assert alice.delete(f"/tables/{table_id}").status_code == 200
    _poll_until(
        lambda: app.state.tables.entry(table_id) is None
        and app.state.tables.pending_close(table_id) is None,
        alice,
    )
    assert admin.delete(f"/admin/accounts/{bob_id}").status_code == 200
    save_path = max(
        (tmp_path / "saves" / "tables" / table_id).glob("*.db"),
        key=lambda p: p.stat().st_mtime,
    )

    def boom(_ids: Any) -> set[int] | None:
        raise sqlite3.OperationalError("accounts db gone")

    default_ctx = app.state.ctx
    try:
        default_ctx.seats._invalid_account_ids = boom  # noqa: SLF001
        with caplog.at_level(logging.WARNING, logger="src.api.seats"):
            default_ctx.load_state_file(save_path)  # must not raise
        member_names = [m.name for m in default_ctx.seats.members()]
        probe = enter_client(app)
        probe_status = probe.get(
            "/state", headers={SEAT_TOKEN_HEADER: bob_token, **REMOTE}
        ).status_code
    finally:
        default_ctx.service.close()
    assert member_names == ["Bob"]
    assert probe_status == 200
    assert "keeping every seat" in caplog.text


def test_account_check_error_at_startup_keeps_everyone_and_opens_the_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt 3 (failure policy at startup): the lookup raising
    sqlite3.Error while reopening persisted tables keeps every seat, opens
    the table, and never fails startup."""
    saves = tmp_path / "saves"
    accounts_path = tmp_path / "accounts.sqlite"

    def build() -> FastAPI:
        return create_app(
            store=EventStore(":memory:"),
            initial_state=GameState(),
            public=True,
            accounts_path=accounts_path,
            saves_dir=saves,
        )

    first_app = build()
    with TestClient(first_app) as client:
        _store(first_app).create_admin("Root", PASSWORD)
        _login(first_app, client, "Root")
        invite = client.post("/admin/invites", json={}).json()["token"]
        alice = TestClient(first_app)
        alice.post(
            "/account/register",
            json={"invite_token": invite, "nick": "Alice", "password": PASSWORD},
        )
        invite = client.post("/admin/invites", json={}).json()["token"]
        bob = TestClient(first_app)
        bob.post(
            "/account/register",
            json={"invite_token": invite, "nick": "Bob", "password": PASSWORD},
        )
        table = _create(alice, "Startup error table")
        table_id = table["table_id"]
        bob_token = _join(bob, table_id).json()["token"]

    def boom(_self: Any, _ids: Any) -> set[int] | None:
        raise sqlite3.OperationalError("accounts db gone")

    monkeypatch.setattr(AccountStore, "invalid_account_ids", boom)
    second_app = build()  # startup reopen must not fail or skip the table
    with TestClient(second_app) as client:
        _login(second_app, client, "Alice")
        listed = {t["table_id"]: t for t in _listed(client)}
        assert table_id in listed
        names = [m["name"] for m in listed[table_id]["members"]]
        probe = enter_client(second_app)
        probe_status = probe.get(
            "/state",
            headers={**_table_headers(table_id), SEAT_TOKEN_HEADER: bob_token, **REMOTE},
        ).status_code
    assert names == ["Bob"]
    assert probe_status == 200


def test_websocket_registering_after_close_began_is_closed_4404_without_envelope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt 3: a socket that passed the closing check but registers after
    the close began (accept in flight) is re-checked after connect: closed
    4404 and disconnected, no envelope sent."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    table = _create(alice, "Attach gap table")
    table_id = table["table_id"]
    token = _join(alice, table_id).json()["token"]
    ctx = app.state.tables.get(table_id)
    assert ctx is not None
    original_connect = ConnectionManager.connect

    async def late_connect(
        self: Any, websocket: Any, identity: Any = None, **kwargs: Any
    ) -> None:
        ctx.closing = True  # the close began while accept() was in flight
        await original_connect(self, websocket, identity, **kwargs)

    monkeypatch.setattr(ConnectionManager, "connect", late_connect)
    try:
        with alice.websocket_connect(
            f"/ws?table={table_id}&token={token}", headers=REMOTE
        ) as socket:
            with pytest.raises(WebSocketDisconnect) as closed:
                socket.receive_json()  # 4404 close, never the state envelope
        assert closed.value.code == TABLE_CLOSE_CODE
        assert ctx.manager.connection_count == 0
    finally:
        ctx.service.close()
        app.state.ctx.service.close()


def test_cancelled_close_all_keeps_the_socket_for_the_retry() -> None:
    """Attempt 3: close_all keeps a socket registered until its close has
    completed — cancelling mid-close leaves it for the retry, which closes
    it; a socket raising on close and a vanished client are each removed
    exactly once."""

    class FakeSocket:
        def __init__(
            self,
            name: str,
            *,
            gate: asyncio.Event | None = None,
            entered: asyncio.Event | None = None,
            error: Exception | None = None,
        ) -> None:
            self.name = name
            self.gate = gate
            self.entered = entered
            self.error = error
            self.closed_with: int | None = None
            self.close_calls = 0

        async def accept(self) -> None:
            pass

        async def close(self, code: int = 1000) -> None:
            self.close_calls += 1
            if self.entered is not None:
                self.entered.set()
            if self.gate is not None:
                await self.gate.wait()
            if self.error is not None:
                raise self.error
            self.closed_with = code

    async def scenario() -> tuple[int, int, list[int | None], list[int]]:
        manager = ConnectionManager()
        gate = asyncio.Event()
        entered = asyncio.Event()
        first = FakeSocket("first")
        second = FakeSocket("second", gate=gate, entered=entered)
        broken = FakeSocket("broken", error=ValueError("boom"))
        gone = FakeSocket("gone", error=RuntimeError("already closed"))
        for fake in (first, second, broken, gone):
            await manager.connect(cast(Any, fake))
        closing = asyncio.create_task(manager.close_all(code=1001))
        await asyncio.wait_for(entered.wait(), timeout=3.0)
        closing.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await closing
        after_cancel = manager.connection_count
        gate.set()
        await manager.close_all(code=1001)  # retry closes the rest
        return (
            after_cancel,
            manager.connection_count,
            [first.closed_with, second.closed_with, broken.closed_with, gone.closed_with],
            [first.close_calls, second.close_calls, broken.close_calls, gone.close_calls],
        )

    after_cancel, final_count, closed_with, calls = asyncio.run(scenario())
    assert after_cancel == 3  # first removed; second/broken/gone still registered
    assert final_count == 0
    assert closed_with == [1001, 1001, None, None]
    assert calls == [1, 2, 1, 1]  # second: cancelled attempt + the retry's close


def test_sever_on_a_store_closed_table_skips_the_kick_but_clears_host_and_sockets(
    tmp_path: Path,
) -> None:
    """Attempt 3: the ``store_closed`` sever branch exercised directly —
    no kick into the dead store (member stays in memory for the check on
    open to judge), no error, but sockets close 4401 and the host clears."""
    from src.api.routers.tables import _sever_at_table

    app = _app(tmp_path)
    _store(app).create_admin("Root", PASSWORD)
    sessions, ids = _async_sessions(app, "Alice", "Bob")

    class FakeSocket:
        closed_with: int | None = None

        async def accept(self) -> None:
            pass

        async def close(self, code: int = 1000) -> None:
            type(self).closed_with = code

    async def scenario() -> tuple[list[str], int | None, int | None]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            alice_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Alice']}"}
            bob_h = {"Cookie": f"{SESSION_COOKIE}={sessions['Bob']}"}
            created = await client.post(
                "/tables", json={"name": "Closed sever"}, headers=alice_h
            )
            assert created.status_code == 201, created.text
            table_id = created.json()["table_id"]
            joined = await client.post(f"/tables/{table_id}/join", json={}, headers=bob_h)
            assert joined.status_code == 200, joined.text
            table_obj = app.state.tables.entry(table_id)
            assert table_obj is not None
            ctx = table_obj.ctx
            fake = FakeSocket()
            await ctx.manager.connect(
                cast(Any, fake), Identity(network=True, account_id=ids["Bob"])
            )
            app.state.tables.set_table_host(table_id, ids["Bob"])
            table_obj.store_closed = True  # simulate the race outcome directly
            await _sever_at_table(
                asyncio.get_running_loop(),
                _store(app),
                app.state.tables,
                app.state.hub,
                table_id,
                ids["Bob"],
                {table_id},
            )
            return (
                [m.name for m in ctx.seats.members()],
                app.state.tables.table_host(table_id),
                FakeSocket.closed_with,
            )

    try:
        names, host_after, socket_code = asyncio.run(scenario())
    finally:
        app.state.ctx.service.close()
    assert names == ["Bob"]  # kick skipped: the check on open will judge
    assert host_after is None
    assert socket_code == 4401
