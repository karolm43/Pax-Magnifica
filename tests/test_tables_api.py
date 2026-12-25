"""Lobby tables and hub over HTTP (T-0835): accounts, privacy, hand-over, restart.

Private tables answer non-invited accounts exactly like missing ones; blocking,
deleting or resetting an account kills its seat tokens and sockets everywhere;
persisted tables come back from the accounts DB on their own saves after a restart.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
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

from src.api.accounts import SESSION_COOKIE, SESSION_TTL_SECONDS, AccountStore
from src.api.actor import ACTOR_HEADER, get_actor, require_host, require_moderator
from src.api.app import create_app
from src.api.connection_manager import ConnectionManager
from src.api.context import (
    SEATS_META_KEY,
    TABLE_HEADER,
    UNKNOWN_TABLE_DETAIL,
    get_ctx,
    table_optional_request,
)
from src.api.routers import tables as tables_routes
from src.api.routers.tables import HUB_CHAT_LIMIT, MAX_OPEN_TABLES_PER_ACCOUNT
from src.api.seats import SEAT_TOKEN_HEADER, Identity, SeatRegistry
from src.api.tables import TABLE_CLOSE_CODE, TableRegistry
from src.core import bot_seat
from src.core.event_store import EventStore
from src.core.game_state import ControlType, GameState, Phase, PlayerState
from src.core.visibility import project_strict
from tests.setup_helpers import Clock, dependency_calls, enter_client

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
    assert _join(alice, first["table_id"]).status_code == 404
    # Its creator sees it as closing until the close behind the answer has ended.
    assert all(t["closing"] for t in _listed(alice) if t["table_id"] == first["table_id"])
    _poll_until(lambda: first["table_id"] not in [t["table_id"] for t in _listed(alice)], alice)

    # Once the game started, even the creator may not delete; the admin may.
    second = _create(alice, "Second")
    assert _join(alice, second["table_id"]).status_code == 200
    ctx = app.state.tables.get(second["table_id"])
    assert ctx is not None
    ctx.seats.mark_game_started()
    assert alice.delete(f"/tables/{second['table_id']}").status_code == 403
    assert admin.delete(f"/tables/{second['table_id']}").status_code == 200
    # The admin also sees a closing table; its row goes in the background, after the answer.
    _poll_until(lambda: second["table_id"] not in [t["table_id"] for t in _listed(admin)], admin)


def test_a_table_that_starts_during_the_delete_stays(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-0895: the phase is read again under the game lock, right before the close."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    table_id = _create(alice, "Starting")["table_id"]
    assert _join(alice, table_id).status_code == 200
    real_phase = tables_routes._phase_async

    async def start_after_the_check(ctx: Any) -> tuple[bool, bool]:
        phase = await real_phase(ctx)
        ctx.seats.mark_game_started()
        return phase

    monkeypatch.setattr(tables_routes, "_phase_async", start_after_the_check)
    refused = alice.delete(f"/tables/{table_id}")
    assert refused.status_code == 403, refused.text
    assert app.state.tables.entry(table_id) is not None
    assert [t["closing"] for t in _listed(alice) if t["table_id"] == table_id] == [False]
    assert admin.delete(f"/tables/{table_id}").status_code == 200


def test_a_former_host_does_not_delete_a_finished_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt 2: the host is read again under the lock, like the phase."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "Finished")["table_id"]
    tables, store = app.state.tables, _store(app)
    ctx = tables.get(table_id)
    ctx.service.replace_state(
        GameState(players={"p1": PlayerState(player_id="p1", faction="sol")}, winner_id="p1"),
        label="test:finished",
    )

    def make_host(account_id: int) -> None:
        store.set_table_host(table_id, account_id)
        tables.set_table_host(table_id, account_id)

    make_host(bob_id)
    real_phase = tables_routes._phase_async
    checks = 0

    async def new_host_after_the_check(ctx: Any) -> tuple[bool, bool]:
        nonlocal checks
        checks += 1
        phase = await real_phase(ctx)
        if checks == 1:
            make_host(alice_id)
        return phase

    monkeypatch.setattr(tables_routes, "_phase_async", new_host_after_the_check)
    refused = bob.delete(f"/tables/{table_id}")
    assert refused.status_code == 403, refused.text
    assert tables.entry(table_id) is not None
    assert alice.delete(f"/tables/{table_id}").status_code == 200


def test_a_former_host_does_not_retry_a_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt 3: also the retry branch asks for the host under the lock."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "Half closed")["table_id"]
    tables, store = app.state.tables, _store(app)
    store.set_table_host(table_id, bob_id)
    tables.set_table_host(table_id, bob_id)
    store.mark_table_closing(table_id)  # marked, but the close itself never began
    real, reads = store.get_table, 0

    def new_host_after_the_first_read(wanted: str) -> Any:
        nonlocal reads
        row = real(wanted)
        reads += 1
        if reads == 1:
            store.set_table_host(table_id, alice_id)
            tables.set_table_host(table_id, alice_id)
        return row

    monkeypatch.setattr(store, "get_table", new_host_after_the_first_read)
    assert bob.delete(f"/tables/{table_id}").status_code == 403
    assert tables.entry(table_id) is not None
    assert alice.delete(f"/tables/{table_id}").status_code == 200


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
    assert _join(alice, table_id).status_code == 404
    assert app.state.tables.entry(table_id) is None
    assert all(t["closing"] for t in _listed(alice) if t["table_id"] == table_id)
    _poll_until(lambda: table_id not in [t["table_id"] for t in _listed(alice)], alice)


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


def _seat_with(client: TestClient, table_id: str, token: str) -> str | None:
    """The seat this link opens in a browser with this login."""
    res = client.get("/network/me", headers={**_table_headers(table_id), SEAT_TOKEN_HEADER: token})
    seat: str | None = res.json().get("player_id")
    return seat


def test_rotate_then_block_ends_both_links(tmp_path: Path) -> None:
    """T-0895: the rotated link follows the account: it comes back by login, a block ends it."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "Rotated")["table_id"]
    host, guest = _join(alice, table_id).json(), _join(bob, table_id).json()
    seats = app.state.tables.get(table_id).seats
    seats.bind({"p1": host["member_id"], "p2": guest["member_id"]})
    seats.mark_game_started()
    old, new = guest["token"], seats.rotate("p2")

    assert [_seat_with(bob, table_id, token) for token in (old, new)] == [None, "p2"]
    back = _join(bob, table_id).json()
    assert (back["token"], back["player_id"]) == (new, "p2")
    assert admin.post(f"/admin/accounts/{bob_id}/block", json={}).status_code == 200
    assert [_ws_token_dead(app, table_id, token) for token in (old, new)] == [401, 401]


@pytest.mark.parametrize(
    "blocked", ["during the game", "while the server was off", "deleted while it was off"]
)
@pytest.mark.parametrize("who", ["host", "guest"])
def test_links_rotated_by_the_old_code_end_with_a_block(
    tmp_path: Path, who: str, blocked: str
) -> None:
    """Attempt 2: the old code gave the SEAT a new link and left the player with the old one.
    After the update the player keeps the seat with the new link, until the account is blocked."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "Before the fix")["table_id"]
    host, guest = _join(alice, table_id), _join(bob, table_id)
    seat = _seat(table_id, host)
    assert alice.put("/lobby/draft", json=_draft(), headers=seat).status_code == 200
    # A third account waits without a slot: it must not hide whose the host's link is.
    dave, _dave_id = _account(app, admin, "Dave")
    waiting = _join(dave, table_id).json()["token"]
    assert alice.post("/game/new", json=NEW_GAME, headers=seat).status_code == 200
    assert alice.post("/lobby/seat", headers=seat).status_code == 200
    ctx = app.state.tables.get(table_id)
    file = json.loads(ctx.seats.to_json())
    del file["links_follow_members"]
    file["seats"] = {"p1": "new-link-of-alice", "p2": "new-link-of-bob"}
    ctx.service.set_meta(SEATS_META_KEY, json.dumps(file))

    old = (host if who == "host" else guest).json()["token"]
    new = "new-link-of-alice" if who == "host" else "new-link-of-bob"
    other = "new-link-of-bob" if who == "host" else "new-link-of-alice"
    account_id, player_id = (alice_id, "p1") if who == "host" else (bob_id, "p2")
    if blocked == "while the server was off":
        _store(app).block_account(account_id)
    elif blocked == "deleted while it was off":
        _store(app).delete_account(account_id)
    second = _app(tmp_path)

    def status(token: str) -> int:
        return _ws_token_dead(second, table_id, token)

    if blocked == "during the game":
        browser = enter_client(second)
        _login(second, browser, "Alice" if who == "host" else "Bob")
        assert _seat_with(browser, table_id, old) is None
        assert _seat_with(browser, table_id, new) == player_id
        members = second.state.tables.get(table_id).seats.members()
        assert {m.account_id: m.token for m in members}[account_id] == new
        back = _join(browser, table_id).json()
        assert (back["token"], back["player_id"]) == (new, player_id)
        reloaded = enter_client(second)
        _login(second, reloaded, "Root")
        block = reloaded.post(f"/admin/accounts/{account_id}/block", json={})
        assert block.status_code == 200, block.text
    assert (status(old), status(new)) == (401, 401)
    others = enter_client(second)
    _login(second, others, "Bob" if who == "host" else "Alice")
    assert _seat_with(others, table_id, other) in {"p1", "p2"} - {player_id}  # the others go on
    assert status(waiting) == 200  # no seat: the link of a waiting member needs no login


def test_block_removes_a_spectator_of_a_running_game(tmp_path: Path) -> None:
    """T-0895: ``POST /lobby/watch`` links the account, so a block closes the watching too."""
    running = GameState(
        phase=Phase.ACTION, players={"p1": PlayerState(player_id="p1", faction="sol")}
    )
    app = _app(tmp_path, initial_state=running)
    admin = _admin(app)
    bob, bob_id = _account(app, admin, "Bob")
    watched = bob.post("/lobby/watch", json={"name": "Bob"}, headers=REMOTE)
    assert watched.status_code == 200, watched.text
    link = {SEAT_TOKEN_HEADER: watched.json()["token"], **REMOTE}
    stranger = enter_client(app)  # the link alone, without Bob's login
    assert stranger.get("/state", headers=link).status_code == 200
    with stranger.websocket_connect(
        f"/ws?token={watched.json()['token']}", headers=REMOTE
    ) as socket:
        assert socket.receive_json()
        assert admin.post(f"/admin/accounts/{bob_id}/block", json={}).status_code == 200
        assert app.state.ctx.seats.spectators() == []
        assert stranger.get("/state", headers=link).status_code == 401
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    assert closed.value.code == 4401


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
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The close runs behind the answer; it is held here, so both sides of it are looked at."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")
    close = TableRegistry._run_close_soon  # noqa: SLF001
    go_on = threading.Event()

    async def held(self: TableRegistry, table: Any) -> None:
        await asyncio.to_thread(go_on.wait, 10)
        await close(self, table)

    monkeypatch.setattr(TableRegistry, "_run_close_soon", held)

    def closes(table_id: str) -> None:
        def rows(client: TestClient) -> list[bool]:
            return [t["closing"] for t in _listed(client) if t["table_id"] == table_id]

        assert app.state.tables.entry(table_id) is None
        # Until it is really closed its creator, who may repeat the DELETE, sees it as closing.
        assert (rows(alice), rows(carol)) == ([True], [])
        assert [_join(c, table_id).status_code for c in (alice, carol)] == [404, 404]
        go_on.set()
        _poll_until(lambda: rows(alice) == [], alice)
        go_on.clear()

    blocked = _create(alice, "Block sole")
    assert _join(bob, blocked["table_id"]).status_code == 200
    assert admin.post(f"/admin/accounts/{bob_id}/block", json={}).status_code == 200
    closes(blocked["table_id"])

    third = _create(alice, "Delete sole")
    assert admin.post(f"/admin/accounts/{bob_id}/unblock", json={}).status_code == 200
    _login(app, bob, "Bob")
    assert _join(bob, third["table_id"]).status_code == 200
    assert admin.delete(f"/admin/accounts/{bob_id}").status_code == 200
    closes(third["table_id"])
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
                "seats_host": pending.ctx.seats.host_account_id,
                "db_host": meta.host_account_id if meta else None,
            }

    try:
        result = asyncio.run(scenario())
    finally:
        release.set()
        app.state.ctx.service.close()
    assert result["in_flight_during_kick"] >= 1
    assert result["registry_host"] is None
    assert result["seats_host"] is None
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
    assert after_cancel == 1  # closed side by side: only the unfinished one is still registered
    assert final_count == 0
    assert closed_with == [1001, 1001, None, None]
    assert calls == [1, 1, 1, 1]  # the retry joins the close that is still running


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


# --- T-0884: server hardening before the first online game ----------------------------------

NEW_GAME = {"players": [{"faction_id": "sol"}, {"faction_id": "arborec"}]}


def _seat(table_id: str, joined: Any) -> dict[str, str]:
    return {**_table_headers(table_id), SEAT_TOKEN_HEADER: joined.json()["token"]}


def _draft(seats: int = 2) -> dict[str, Any]:
    """The first draft PUT of the room (``setupSync.ts``)."""
    slot = {"name": "", "controlType": "HUMAN", "factionId": "", "color": "", "seat": None}
    slots = [dict(slot) for _ in range(seats)]
    return {"draft": {"slots": slots, "owners": ["host"], "mapString": "", "step": 0}}


@pytest.mark.parametrize("where", ["public table", "network", "network, only watched"])
def test_running_game_is_not_replaced_by_a_second_new_game(tmp_path: Path, where: str) -> None:
    app = _app(tmp_path, public=where == "public table")
    if where == "public table":
        alice, _alice_id = _account(app, _admin(app), "Alice")
        table_id = _create(alice, "Running")["table_id"]
        client, headers = alice, _seat(table_id, _join(alice, table_id))
        ctx = app.state.tables.get(table_id)
    else:
        client, headers, ctx = enter_client(app), {}, app.state.ctx
        assert client.post("/lobby/open", json={"reset": True}).status_code == 200
        if where == "network":
            guest = client.post("/lobby/join", json={"name": "Guest"}, headers=REMOTE)
            assert guest.status_code == 200, guest.text
    assert client.post("/game/new", json=NEW_GAME, headers=headers).status_code == 200
    if where == "network, only watched":
        watch = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE)
        assert watch.status_code == 200, watch.text
    before = (ctx.save_name, ctx.service.current_seq(), ctx.service.current_state())

    again = client.post("/game/new", json=NEW_GAME, headers=headers)
    assert again.status_code == 409
    assert "already started" in again.json()["detail"]
    assert (ctx.save_name, ctx.service.current_seq(), ctx.service.current_state()) == before

    # A deliberate new lobby still opens the way to the next game.
    assert client.post("/lobby/open", json={"reset": True}, headers=headers).status_code == 200
    assert client.post("/game/new", json=NEW_GAME, headers=headers).status_code == 200


@pytest.mark.parametrize("solo_vs_bots", [False, True])
def test_solo_game_may_still_be_replaced(tmp_path: Path, solo_vs_bots: bool) -> None:
    """Also "Solo vs bots", which opens an unlisted lobby with only the host in it."""
    client = enter_client(_app(tmp_path, public=False))
    if solo_vs_bots:
        opened = client.post("/lobby/open", json={"reset": True, "listed": False})
        assert opened.status_code == 200, opened.text
        draft = _draft()
        draft["draft"]["slots"][1]["controlType"] = "BOT"
        assert client.put("/lobby/draft", json=draft).status_code == 200
    human, bot = NEW_GAME["players"]
    players = [human, {**bot, "control_type": "BOT", "difficulty": "EASY"}]
    for _ in range(2):
        assert client.post("/game/new", json={"players": players}).status_code == 200
        assert client.post("/lobby/seat").status_code == 200


@pytest.mark.parametrize("visibility", ["public", "private"])
def test_seat_of_one_account_does_not_work_with_the_login_of_another(
    tmp_path: Path, visibility: str
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "Mixed", visibility)["table_id"]
    seat = _seat(table_id, _join(alice, table_id))
    ctx = app.state.tables.get(table_id)
    ctx.seats.bind({"p1": "host"})
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", faction="sol", color="blue"),
            "p2": PlayerState(player_id="p2", faction="arborec", color="green"),
        },
    )
    state.players["p1"].private.action_cards = ["zz_alice_card"]
    ctx.service.replace_state(state, label="test:seat")
    url = f"/ws?table={table_id}&token={seat[SEAT_TOKEN_HEADER]}"

    # Bob's browser with Alice's token: Bob stays logged in, the seat is not his.
    seq = ctx.service.current_seq()
    assert bob.get("/account/me", headers=seat).json()["nick"] == "Bob"
    if visibility == "private":
        for res in (bob.get("/state", headers=seat), bob.post("/turn/pass", headers=seat)):
            assert (res.status_code, res.json()["detail"]) == (404, UNKNOWN_TABLE_DETAIL)
    else:
        me = bob.get("/network/me", headers=seat).json()
        assert (me["account"], me["player_id"], me["host"]) == (True, None, False)
        assert "zz_alice_card" not in bob.get("/state", headers=seat).text
        assert bob.post("/turn/pass", headers=seat).status_code == 403
        with bob.websocket_connect(url) as socket:
            assert "zz_alice_card" not in str(socket.receive_json())
            # The registry changes: the open socket is resolved again, never as Alice.
            assert "p1" not in ctx.manager.player_ids()
            ctx.manager.mark_stale()
            assert "p1" not in ctx.manager.player_ids()
    assert ctx.service.current_seq() == seq

    # Alice in their own browser.
    assert alice.get("/network/me", headers=seat).json()["player_id"] == "p1"
    assert "zz_alice_card" in alice.get("/state", headers=seat).text
    with alice.websocket_connect(url) as socket:
        assert "zz_alice_card" in str(socket.receive_json())
    # The link alone, in a browser without any login (T-0932).
    nobody = enter_client(app)
    for res in (nobody.get("/state", headers=seat), nobody.post("/turn/pass", headers=seat)):
        assert res.status_code == 401, res.text
    with pytest.raises(WebSocketDisconnect) as refused, nobody.websocket_connect(url) as socket:
        socket.receive_json()
    assert refused.value.code == 4401


def test_player_with_an_expired_login_gets_the_seat_back_by_logging_in(tmp_path: Path) -> None:
    """What the browser does (``PublicModeGuard``, ``LobbyPage``): the refusal sends it to
    /login, and joining the table again gives the same seat."""
    clock = Clock()
    app = _app(tmp_path, clock=clock)
    table_id, players, ctx = _foreign_game(app, _admin(app))
    carol, guest = players["carol"]
    before = (ctx.service.current_seq(), ctx.seats.to_json())
    assert carol.get("/network/me", headers=guest).json()["player_id"] == "p2"
    clock.advance(SESSION_TTL_SECONDS + 1)
    for path in ("/network/me", "/state", "/api/public/game/g/web-data"):
        assert carol.get(path, headers=guest).status_code == 401, path
    # Without the table the page learns that nobody is logged in here.
    me = carol.get("/network/me").json()
    assert (me["public"], me["authenticated"], me["account"]) == (True, False, False)
    _login(app, carol, "Carol")
    back = _join(carol, table_id).json()
    assert (back["token"], back["player_id"]) == (guest[SEAT_TOKEN_HEADER], "p2")
    view = carol.get("/state", headers=guest).json()["state"]
    assert view == project_strict(ctx.service.current_state(), "p2").model_dump(mode="json")
    assert (ctx.service.current_seq(), ctx.seats.to_json()) == before  # nothing was lost


def test_a_waiting_link_without_its_login_gets_no_seat_at_the_start(tmp_path: Path) -> None:
    """The socket was opened with Carol's link alone, before the game gave her a seat."""
    app = _app(tmp_path)
    admin = _admin(app)
    bob, _bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")
    table_id = _create(bob, "Bob's table")["table_id"]
    host = _seat(table_id, _join(bob, table_id))
    assert bob.put("/lobby/draft", json=_draft(), headers=host).status_code == 200
    link = _join(carol, table_id).json()["token"]
    ctx = app.state.tables.get(table_id)
    url = f"/ws?table={table_id}&token={link}"
    visitor = enter_client(app)
    # One event loop, as on the server: the locks of the app belong to one loop.
    visitor.portal = carol.portal = bob.portal
    with visitor.websocket_connect(url) as stranger, carol.websocket_connect(url):
        stranger.receive_json()
        assert bob.post("/game/new", json=NEW_GAME, headers=host).status_code == 200
        assert bob.post("/lobby/seat", headers=host).status_code == 200
        assert ctx.manager.player_ids() == {"p2"}  # Carol, logged in, sits there
        assert len(ctx.manager._connections) == 1
        with pytest.raises(WebSocketDisconnect) as closed:
            while True:
                stranger.receive_json()
        assert closed.value.code == 4401


def test_seat_without_an_account_works_with_any_login(tmp_path: Path) -> None:
    """A LAN guest or an invite link: nobody's account is behind the seat."""
    app = _app(tmp_path)
    bob, _bob_id = _account(app, _admin(app), "Bob")
    seats = app.state.ctx.seats
    guest = seats.join("Guest")
    seats.bind({"p1": guest.member_id})
    me = bob.get("/network/me", headers={SEAT_TOKEN_HEADER: guest.token}).json()
    assert (me["account"], me["player_id"]) == (True, "p1")


def test_creator_and_one_friend_start_a_game_with_two_people(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "Two of us")["table_id"]
    host = _seat(table_id, _join(alice, table_id))
    put = alice.put("/lobby/draft", json=_draft(), headers=host)
    assert put.status_code == 200, put.text
    assert put.json()["draft"]["owners"] == ["host", None]
    assert put.json()["draft"]["slots"][0]["name"] == "Alice"

    joined = _join(bob, table_id)
    guest = _seat(table_id, joined)
    lobby = alice.get("/lobby", headers=host).json()
    assert lobby["you"] == "host"
    assert lobby["draft"]["owners"] == ["host", joined.json()["member_id"]]
    # The creator leads the room, the friend edits only the own seat.
    step = alice.patch("/lobby/draft", json={"step": 1}, headers=host)
    assert step.status_code == 200, step.text
    assert bob.patch("/lobby/draft", json={"step": 2}, headers=guest).status_code == 403

    assert alice.post("/game/new", json=NEW_GAME, headers=host).status_code == 200
    seated = alice.post("/lobby/seat", headers=host)
    assert seated.status_code == 200, seated.text
    (view,) = _listed(bob)
    assert {m["player_id"]: m["account_id"] for m in view["members"]} == {
        "p1": alice_id,
        "p2": bob_id,
    }
    me = alice.get("/network/me", headers=host).json()
    assert (me["player_id"], me["host"], me["spectator"]) == ("p1", True, False)
    friend = bob.get("/network/me", headers=guest).json()
    assert (friend["player_id"], friend["host"]) == ("p2", False)
    # Another browser of the creator gets the same seat, not one more.
    again = _join(alice, table_id).json()
    assert (again["token"], again["player_id"]) == (host[SEAT_TOKEN_HEADER], "p1")


def test_new_host_keeps_the_own_seat_and_the_old_host_seat_is_free(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")
    table_id = _create(alice, "Hand over")["table_id"]
    host = _seat(table_id, _join(alice, table_id))
    assert alice.put("/lobby/draft", json=_draft(3), headers=host).status_code == 200
    guest = _seat(table_id, _join(bob, table_id))
    pick = bob.patch(
        "/lobby/draft", json={"slots": {"1": {"factionId": "sol"}}}, headers=guest
    )
    assert pick.status_code == 200, pick.text

    assert alice.post(f"/tables/{table_id}/leave", json={}).status_code == 200
    lobby = bob.get("/lobby", headers=guest).json()
    assert (lobby["you"], lobby["draft"]["owners"]) == ("host", [None, "host", None])
    slots = lobby["draft"]["slots"]
    assert [slot["name"] for slot in slots] == ["", "Bob", ""]
    assert slots[1]["factionId"] == "sol"
    # The next one takes the free seat; nobody sits twice.
    member = _join(carol, table_id).json()["member_id"]
    owners = bob.get("/lobby", headers=guest).json()["draft"]["owners"]
    assert owners == [member, "host", None]


def _old_seats(ctx: Any) -> str:
    """The seat file as written before T-0884: Alice (the host) owns both slots of a
    two-player table and Bob waits without one."""
    old = cast(dict[str, Any], json.loads(ctx.seats.to_json()))
    alice = next(m["member_id"] for m in old["members"] if m["name"] == "Alice")
    old["draft"]["owners"] = ["host", alice]
    old["draft"]["slots"][1]["name"] = "Alice"
    return json.dumps(old)


@pytest.mark.parametrize("draft", ["two seats for the host", "damaged"])
def test_waiting_table_from_an_old_save_starts_with_two_people_after_a_restart(
    tmp_path: Path, draft: str
) -> None:
    """The creator only reloads the room: nobody joins between the restart and the start."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    bob, bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "Old save")["table_id"]
    host, guest = _seat(table_id, _join(alice, table_id)), _seat(table_id, _join(bob, table_id))
    assert alice.put("/lobby/draft", json=_draft(), headers=host).status_code == 200
    ctx = app.state.tables.get(table_id)
    old = _old_seats(ctx)
    if draft == "damaged":
        old = json.dumps({**json.loads(old), "draft": {"slots": []}})
    ctx.service.set_meta(SEATS_META_KEY, old)

    second = _app(tmp_path)
    reloaded = enter_client(second)
    _login(second, reloaded, "Alice")
    assert table_id in [t["table_id"] for t in _listed(reloaded)]  # the server is up either way
    if draft == "damaged":
        return
    lobby = reloaded.get("/lobby", headers=host).json()
    assert lobby["draft"]["owners"][1] == "host"
    assert [slot["name"] for slot in lobby["draft"]["slots"]] == ["Bob", "Alice"]
    assert reloaded.post("/game/new", json=NEW_GAME, headers=host).status_code == 200
    assert reloaded.post("/lobby/seat", headers=host).status_code == 200
    view = next(t for t in _listed(reloaded) if t["table_id"] == table_id)
    assert {m["player_id"]: m["account_id"] for m in view["members"]} == {
        "p1": bob_id,
        "p2": alice_id,
    }
    assert reloaded.get("/network/me", headers=host).json()["player_id"] == "p2"
    assert reloaded.get("/network/me", headers=guest).status_code == 200


def test_old_waiting_save_loaded_into_a_running_server_starts_with_two_people(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "Loaded")["table_id"]
    host = _seat(table_id, _join(alice, table_id))
    _join(bob, table_id)
    assert alice.put("/lobby/draft", json=_draft(), headers=host).status_code == 200
    ctx = app.state.tables.get(table_id)
    ctx.seats.load(_old_seats(ctx))  # what "Load game" does with the seat file
    assert alice.post("/game/new", json=NEW_GAME, headers=host).status_code == 200
    version = alice.get("/lobby", headers=host).json()["draft"]["version"]
    seated = alice.post("/lobby/seat", headers=host)
    assert seated.status_code == 200, seated.text
    assert {m["name"]: m["player_id"] for m in seated.json()["members"]} == {
        "Alice": "p1",
        "Bob": "p2",
    }
    # ``setupSync.ts`` ignores a draft whose version did not grow.
    assert seated.json()["draft"]["version"] > version


def test_older_save_does_not_bring_a_former_host_back(tmp_path: Path) -> None:
    """The host's account is blocked during the game; then the operator (host token) loads the
    table's older save, whose seat file still names that host. An admin alone may not (T-0921)."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    table_id = _create(alice, "No host")["table_id"]
    host = _seat(table_id, _join(alice, table_id))
    ctx = app.state.tables.get(table_id)
    ctx.service.set_meta(
        SEATS_META_KEY,
        json.dumps({**json.loads(ctx.seats.to_json()), "host_account_id": alice_id}),
    )
    older = ctx.save_name
    assert alice.post("/game/new", json=NEW_GAME, headers=host).status_code == 200
    assert ctx.save_name != older
    assert admin.post(f"/admin/accounts/{alice_id}/block", json={}).status_code == 200
    assert (ctx.seats.host_account_id, app.state.tables.table_host(table_id)) == (None, None)

    headers = _table_headers(table_id)
    assert admin.post("/saves/load", json={"name": older}, headers=headers).status_code == 403
    headers[SEAT_TOKEN_HEADER] = ctx.seats.host_token
    loaded = admin.post("/saves/load", json={"name": older}, headers=headers)
    assert loaded.status_code == 200, loaded.text
    assert ctx.save_name == older
    assert (ctx.seats.host_account_id, app.state.tables.table_host(table_id)) == (None, None)
    ctx.seats.persist_now()
    assert "host_account_id" not in json.loads(ctx.service.get_meta(SEATS_META_KEY))


@pytest.mark.parametrize("how", ["left", "emptied", "blocked", "deleted", "blocked in game"])
def test_seats_forget_a_host_without_a_successor(tmp_path: Path, how: str) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, alice_id = _account(app, admin, "Alice")
    table_id = _create(alice, "No successor")["table_id"]
    host = _seat(table_id, _join(alice, table_id))
    assert alice.put("/lobby/draft", json=_draft(), headers=host).status_code == 200
    ctx = app.state.tables.get(table_id)
    if how not in ("emptied", "blocked"):  # somebody stays, but nobody who could host
        ctx.seats.join("Ghost", account_id=999_999)
    if how == "blocked in game":
        assert alice.post("/game/new", json=NEW_GAME, headers=host).status_code == 200
    save = tmp_path / "saves" / "tables" / table_id / str(ctx.save_name)

    def saved_names() -> list[str]:
        store = EventStore(save)
        try:
            seats = json.loads(store.get_meta(SEATS_META_KEY) or "{}")
        finally:
            store.close()
        return [slot["name"] for slot in seats["draft"]["slots"]]

    assert ctx.seats.host_account_id == alice_id
    assert "Alice" in saved_names()
    if how in ("left", "emptied"):
        res = alice.post(f"/tables/{table_id}/leave", json={})
    elif how == "deleted":
        res = admin.delete(f"/admin/accounts/{alice_id}")
    else:
        res = admin.post(f"/admin/accounts/{alice_id}/block", json={})
    assert res.status_code == 200, res.text
    assert ctx.seats.host_account_id is None
    assert "Alice" not in saved_names()


def test_new_host_without_a_seat_takes_over_the_seat_and_its_name(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "One chair")["table_id"]
    host = _seat(table_id, _join(alice, table_id))
    assert alice.put("/lobby/draft", json=_draft(1), headers=host).status_code == 200
    guest = _seat(table_id, _join(bob, table_id))  # full: Bob waits without a slot
    assert alice.post(f"/tables/{table_id}/leave", json={}).status_code == 200
    draft = bob.get("/lobby", headers=guest).json()["draft"]
    assert (draft["owners"], draft["slots"][0]["name"]) == (["host"], "Bob")


def test_spectator_leaves_in_the_order_of_the_frontend_and_frees_the_slot(
    tmp_path: Path,
) -> None:
    """``SpectatorPill``: ``/lobby/leave`` with the watch token first, then the table."""
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    carol, _carol_id = _account(app, admin, "Carol")
    table_id = _create(alice, "Watched")["table_id"]
    host = _seat(table_id, _join(alice, table_id))
    assert alice.post("/game/new", json=NEW_GAME, headers=host).status_code == 200
    ctx = app.state.tables.get(table_id)
    for client in (carol, admin):  # an admin watches like anybody else
        joined = _join(client, table_id)
        assert joined.json()["spectator"] is True
        assert ctx.seats.spectator_count() == 1
        watch = _seat(table_id, joined)
        assert client.post("/lobby/leave", json={}, headers=watch).status_code == 200
        assert ctx.seats.spectator_count() == 0
        # The browser has dropped the token by now; the login is enough.
        left = client.post(
            f"/tables/{table_id}/leave", json={}, headers=_table_headers(table_id)
        )
        assert left.status_code == 200, left.text
        assert ctx.seats.spectator_count() == 0
        assert client.get("/network/me", headers=watch).json()["spectator"] is False


def test_one_account_is_never_bound_to_two_seats() -> None:
    seats = SeatRegistry(network=True, now=lambda: 0.0)
    seats.set_host_account(1)
    alice, guest = seats.join("Alice", account_id=1), seats.join("Guest")
    for twice in (
        {"p1": "host", "p2": alice.member_id},
        {"p1": alice.member_id, "p2": alice.member_id},
    ):
        with pytest.raises(ValueError, match="one seat"):
            seats.bind(twice)
        assert not seats.in_game  # refused before anything changed
    seats.bind({"p1": "host", "p2": guest.member_id})
    assert (seats.member_seat(alice.member_id), seats.member_seat(guest.member_id)) == (
        "p1",
        "p2",
    )

# --- An admin at somebody else's table (T-0921) ---------------------------------------------


def _foreign_game(app: FastAPI, admin: TestClient) -> tuple[str, dict[str, Any], Any]:
    """Bob hosts and plays p1, Carol p2; both hold cards and p1 whispered to p2."""
    bob, _bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")
    table_id = _create(bob, "Bob's table")["table_id"]
    host = _seat(table_id, _join(bob, table_id))
    assert bob.put("/lobby/draft", json=_draft(), headers=host).status_code == 200
    guest = _seat(table_id, _join(carol, table_id))
    assert bob.post("/game/new", json=NEW_GAME, headers=host).status_code == 200
    assert bob.post("/lobby/seat", headers=host).status_code == 200
    ctx = app.state.tables.get(table_id)
    state = ctx.service.current_state().model_copy(deep=True)
    for player in state.players.values():
        player.private.action_cards = [state.decks.action_card_deck.pop() for _ in range(2)]
        player.private.secret_objectives = [player.private.secret_candidates[0]]
    ctx.service.replace_state(state, label="test:hands")
    whisper = {"player_id": "p1", "text": "zz_whisper", "to": "p2"}
    assert bob.post("/chat/send", json=whisper, headers=host).status_code == 200
    return table_id, {"bob": (bob, host), "carol": (carol, guest)}, ctx


def _members(app: FastAPI, table_id: str) -> dict[str, tuple[str, str | None]]:
    """Name -> (member id, seat) of the people at a table."""
    seats = app.state.tables.get(table_id).seats
    return {m.name: (m.member_id, seats.member_seat(m.member_id)) for m in seats.members()}


def test_admin_joins_a_friends_table_as_an_ordinary_player(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    bob, bob_id = _account(app, admin, "Bob")
    table_id = _create(bob, "Bob's table")["table_id"]
    host = _seat(table_id, _join(bob, table_id))
    assert bob.put("/lobby/draft", json=_draft(), headers=host).status_code == 200
    joined = _join(admin, table_id)
    assert joined.json()["host"] is False
    seat, member_id = _seat(table_id, joined), joined.json()["member_id"]

    lobby = admin.get("/lobby", headers=seat).json()
    assert (lobby["you"], lobby["draft"]["owners"]) == (member_id, ["host", member_id])
    assert [slot["name"] for slot in lobby["draft"]["slots"]] == ["Bob", "Root"]
    assert lobby["addresses"] == []
    assert bob.get("/lobby", headers=host).json()["you"] == "host"
    me = admin.get("/network/me", headers=seat).json()
    assert (me["host"], me["admin"], me["member_id"]) == (False, True, member_id)

    # Each writes only the own slot; the room itself is Bob's.
    def pick(client: TestClient, headers: dict[str, str], slot: str, faction: str) -> int:
        patch = {"slots": {slot: {"factionId": faction, "color": "blue" if slot == "0" else "red"}}}
        return client.patch("/lobby/draft", json=patch, headers=headers).status_code

    assert pick(admin, seat, "1", "arborec") == 200
    assert pick(bob, host, "0", "sol") == 200
    assert pick(admin, seat, "0", "hacan") == 403
    assert admin.patch("/lobby/draft", json={"step": 1}, headers=seat).status_code == 403
    slots = admin.get("/lobby", headers=seat).json()["draft"]["slots"]
    assert [(s["factionId"], s["color"]) for s in slots] == [("sol", "blue"), ("arborec", "red")]
    said = admin.post("/lobby/chat", json={"text": "hi"}, headers=seat).json()["messages"]
    assert [m["sender"] for m in said if m["kind"] == "chat"] == ["Root"]

    assert admin.post("/game/new", json=NEW_GAME, headers=seat).status_code == 403
    assert bob.post("/game/new", json=NEW_GAME, headers=host).status_code == 200
    assert bob.post("/lobby/seat", headers=host).status_code == 200
    (view,) = _listed(admin)
    assert view["host_account_id"] == bob_id
    assert {m["name"]: m["player_id"] for m in view["members"]} == {"Bob": "p1", "Root": "p2"}
    me = admin.get("/network/me", headers=seat).json()
    assert (me["player_id"], me["host"]) == ("p2", False)
    # Seated: the own view of p2 and no operator tools.
    ctx = app.state.tables.get(table_id)
    state = project_strict(ctx.service.current_state(), "p2").model_dump(mode="json")
    assert admin.get("/state", headers=seat).json()["state"] == state
    for path in ("/undo", "/god-mode/patch", "/network/host-seat"):
        assert admin.post(path, json={}, headers=seat).status_code == 403


@pytest.mark.parametrize("how", ["login only", "spectator"])
def test_admin_without_a_seat_sees_a_foreign_game_like_an_observer(
    tmp_path: Path, how: str
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, _players, ctx = _foreign_game(app, admin)
    headers = _table_headers(table_id)
    if how == "spectator":
        joined = _join(admin, table_id).json()
        assert (joined["spectator"], joined["host"]) == (True, False)
        headers[SEAT_TOKEN_HEADER] = joined["token"]
    dave, _dave_id = _account(app, admin, "Dave")  # an ordinary account that looks in
    plain = _table_headers(table_id)

    full = ctx.service.current_state()
    strict = project_strict(full, None).model_dump(mode="json")
    assert strict != full.model_dump(mode="json")
    assert admin.get("/state", headers=headers).json()["state"] == strict
    for path in (
        "/api/public/game/g/web-data",
        "/api/public/game/g/web-data?viewing_player=p1",
        "/api/game/g/hand?player=p1",
        "/chat",
        "/chat?player=p2",
    ):
        mine, theirs = admin.get(path, headers=headers), dave.get(path, headers=plain)
        assert mine.status_code == theirs.status_code == 200, (path, mine.text)
        assert mine.json() == theirs.json(), path
        assert "zz_whisper" not in mine.text
    hand = admin.get("/api/game/g/hand?player=p1", headers=headers).json()
    assert (hand["actionCards"], hand["secretObjectives"]) == ([], [])

    token = headers.get(SEAT_TOKEN_HEADER)
    url = f"/ws?table={table_id}" + (f"&token={token}" if token else "")
    with admin.websocket_connect(url) as socket:
        assert socket.receive_json()["state"] == strict
        assert ctx.manager.player_ids() == frozenset()


def test_admin_cannot_act_or_edit_at_a_foreign_table(tmp_path: Path) -> None:
    """Every route of the app: a move, a host tool and a read for the host alone."""
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, _players, ctx = _foreign_game(app, admin)
    headers = {**_table_headers(table_id), ACTOR_HEADER: "p1", **REMOTE}
    before = (ctx.service.current_seq(), ctx.service.current_state(), ctx.seats.to_json())
    checked, moderation = 0, []
    for route in _flatten_routes(list(app.routes)):
        calls = set(dependency_calls(route.dependant))
        if require_moderator in calls:
            moderation.append(route.path)
        if not calls & {require_host, get_actor}:
            continue
        for method in route.methods or set():
            url = re.sub(r"\{[^}]+\}", "x", route.path)
            res = admin.request(method, url, headers=headers, json=None if method == "GET" else {})
            assert res.status_code == 403, (method, route.path, res.status_code, res.text)
            checked += 1
    assert checked >= 140
    assert moderation == ["/lobby/kick/{member_id}"]
    after = (ctx.service.current_seq(), ctx.service.current_state(), ctx.seats.to_json())
    assert after == before


def test_admin_moderates_a_foreign_table(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    bob, bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")
    dave, _dave_id = _account(app, admin, "Dave")
    table_id = _create(bob, "Bob's table")["table_id"]
    _join(bob, table_id)
    guest = _seat(table_id, _join(carol, table_id))
    member_id = _join(carol, table_id).json()["member_id"]
    headers = _table_headers(table_id)

    # An uninvolved account, the member and a stranger remove nobody; the admin does.
    assert dave.post(f"/lobby/kick/{member_id}", headers=headers).status_code == 403
    assert carol.post(f"/lobby/kick/{member_id}", headers=guest).status_code == 403
    assert enter_client(app).post(f"/lobby/kick/{member_id}", headers=headers).status_code == 401
    kicked = admin.post(f"/lobby/kick/{member_id}", headers=headers)
    assert kicked.status_code == 200, kicked.text
    assert [m["name"] for m in kicked.json()["members"]] == ["Bob"]
    assert (kicked.json()["you"], kicked.json()["addresses"]) == (None, [])
    assert carol.get("/network/me", headers=guest).json()["member_id"] is None

    # Not the host, whose tool is closing the table; themselves like anybody who leaves.
    host_member, _ = _members(app, table_id)["Bob"]
    refused = admin.post(f"/lobby/kick/{host_member}", headers=headers)
    assert refused.status_code == 403, refused.text
    assert refused.json()["detail"] == "An admin cannot remove the host. Close the table instead."
    own_seat = _seat(table_id, _join(admin, table_id))
    own_member, _ = _members(app, table_id)["Root"]
    assert admin.post(f"/lobby/kick/{own_member}", headers=own_seat).status_code == 200
    assert list(_members(app, table_id)) == ["Bob"]
    assert admin.post("/lobby/kick/nobody", headers=headers).status_code == 200  # as before
    seats = app.state.tables.get(table_id).seats
    watcher = seats.watch("Watcher")  # no route lets one in before the start
    assert admin.post(f"/lobby/kick/{watcher.member_id}", headers=headers).status_code == 200
    assert seats.spectator_count() == 0

    # Inviting is the host's business, at the own table also the admin's.
    invite = {"nick": "Dave"}
    assert admin.post(f"/tables/{table_id}/invite", json=invite).status_code == 403
    own = _create(admin, "Mine", "private")["table_id"]
    assert admin.post(f"/tables/{own}/invite", json=invite).status_code == 200

    assert admin.post(f"/admin/accounts/{bob_id}/block", json={}).status_code == 200
    second = _create(dave, "Dave's table")["table_id"]
    assert admin.delete(f"/tables/{second}").status_code == 200
    assert _join(dave, second).status_code == 404


def test_admin_removes_only_spectators_from_a_running_foreign_game(tmp_path: Path) -> None:
    """No bot takes over a kicked seat (RULES 65.10): the kick would freeze the game."""
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    dave, _dave_id = _account(app, admin, "Dave")
    watcher = _join(dave, table_id).json()
    assert watcher["spectator"] is True
    headers = _table_headers(table_id)
    member_id, player_id = _members(app, table_id)["Carol"]
    assert player_id == "p2"
    bob, host = players["bob"]
    # The host renames the lobby: that reopens it, and Carol still holds her seat.
    for reopened in (False, True):
        if reopened:
            assert bob.post("/lobby/open", json={"name": "New"}, headers=host).status_code == 200
        before = (ctx.service.current_seq(), ctx.service.current_state(), ctx.seats.to_json())
        refused = admin.post(f"/lobby/kick/{member_id}", headers=headers)
        assert refused.status_code == 409, refused.text
        assert "can only remove spectators" in refused.json()["detail"]
        after = (ctx.service.current_seq(), ctx.service.current_state(), ctx.seats.to_json())
        assert after == before

    assert ctx.seats.spectator_count() == 1
    kicked = admin.post(f"/lobby/kick/{watcher['member_id']}", headers=headers)
    assert (kicked.status_code, ctx.seats.spectator_count()) == (200, 0)
    # The host of the table still may.
    assert bob.post(f"/lobby/kick/{member_id}", headers=host).status_code == 200
    assert list(_members(app, table_id)) == ["Bob"]


@pytest.mark.parametrize("change", ["becomes an admin", "stops being one"])
def test_admin_role_changing_under_an_open_socket_changes_no_view(
    tmp_path: Path, change: str
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    if change == "becomes an admin":
        (client, headers), nick, player = players["carol"], "Carol", "p2"
    else:
        client, headers, nick, player = admin, _seat(table_id, _join(admin, table_id)), "Root", None
    view = project_strict(ctx.service.current_state(), player).model_dump(mode="json")
    url = f"/ws?table={table_id}&token={headers[SEAT_TOKEN_HEADER]}"
    with client.websocket_connect(url) as socket:
        assert socket.receive_json()["state"] == view
        role = change == "becomes an admin"
        with contextlib.closing(sqlite3.connect(tmp_path / "accounts.sqlite")) as db:
            db.execute("UPDATE accounts SET is_admin = ? WHERE nick = ?", (role, nick))
            db.commit()
        me = client.get("/network/me", headers=headers).json()
        assert (me["admin"], me["host"], me["player_id"]) == (role, False, player)
        assert client.get("/state", headers=headers).json()["state"] == view
        ctx.manager.mark_stale()
        assert client.get("/state", headers=headers).status_code == 200  # revalidates the sockets
        (connection,) = ctx.manager._connections.values()
        assert connection.identity.view_key == (player or "")
        with client.websocket_connect(url) as again:
            assert again.receive_json()["state"] == view


def test_admin_keeps_host_rights_at_the_own_table_and_in_a_local_game(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    table_id = _create(admin, "Mine")["table_id"]
    seat = _seat(table_id, joined := _join(admin, table_id))
    assert joined.json()["host"] is True
    assert admin.put("/lobby/draft", json=_draft(), headers=seat).status_code == 200
    assert admin.get("/lobby", headers=seat).json()["you"] == "host"
    assert admin.post("/game/new", json=NEW_GAME, headers=seat).status_code == 200
    assert admin.post("/lobby/seat", headers=seat).status_code == 200
    me = admin.get("/network/me", headers=seat).json()
    assert (me["player_id"], me["host"]) == ("p1", True)
    assert admin.get("/network/seats", headers=seat).status_code == 200

    local_app = _app(tmp_path / "local", public=False)
    local = _admin(local_app)
    assert local.post("/game/new", json=NEW_GAME).status_code == 200
    full = local_app.state.ctx.service.current_state().model_dump(mode="json")
    assert local.get("/state").json()["state"] == full
    # The lobby is open: this computer hosts, the admin's laptop is a visitor.
    assert local.post("/lobby/open", json={}).status_code == 200
    assert local.get("/network/me").json()["host"] is True
    assert local.get("/network/me", headers=REMOTE).json()["host"] is False


def test_open_socket_of_an_admin_follows_the_handover_to_them(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    bob, _bob_id = _account(app, admin, "Bob")
    carol, _carol_id = _account(app, admin, "Carol")
    table_id = _create(bob, "Bob's table")["table_id"]
    host = _seat(table_id, _join(bob, table_id))
    assert bob.put("/lobby/draft", json=_draft(), headers=host).status_code == 200
    seat = _seat(table_id, _join(admin, table_id))
    ctx = app.state.tables.get(table_id)
    with admin.websocket_connect(f"/ws?table={table_id}&token={seat[SEAT_TOKEN_HEADER]}") as ws:
        ws.receive_json()
        assert admin.post("/lobby/open", json={}, headers=seat).status_code == 403
        assert bob.post(f"/tables/{table_id}/leave", json={}).status_code == 200
        assert admin.get("/lobby", headers=seat).json()["you"] == "host"
        guest = _seat(table_id, _join(carol, table_id))
        assert admin.post("/game/new", json=NEW_GAME, headers=seat).status_code == 200
        assert admin.post("/lobby/seat", headers=seat).status_code == 200
        me = admin.get("/network/me", headers=seat).json()
        assert me["host"] is True
        assert ctx.manager.player_ids() == {me["player_id"]}
    state = ctx.service.current_state()
    for client, headers in ((admin, seat), (carol, guest)):
        pid = client.get("/network/me", headers=headers).json()["player_id"]
        view = client.get("/state", headers=headers).json()["state"]
        assert view == project_strict(state, pid).model_dump(mode="json")


def test_admin_who_hands_the_table_over_loses_the_full_view(tmp_path: Path) -> None:
    """The socket was opened by the login alone, with the full view of the host."""
    app = _app(tmp_path)
    admin = _admin(app)
    bob, _bob_id = _account(app, admin, "Bob")
    table_id = _create(admin, "Mine")["table_id"]
    headers = _table_headers(table_id)
    seat = _seat(table_id, _join(bob, table_id))
    ctx = app.state.tables.get(table_id)
    with admin.websocket_connect(f"/ws?table={table_id}") as ws:
        ws.receive_json()
        assert admin.get("/network/me", headers=headers).json()["host"] is True
        assert admin.post(f"/tables/{table_id}/leave", json={}).status_code == 200
        assert bob.put("/lobby/draft", json=_draft(), headers=seat).status_code == 200
        assert bob.post("/game/new", json=NEW_GAME, headers=seat).status_code == 200
        with pytest.raises(WebSocketDisconnect) as closed:
            while True:
                assert "state" not in ws.receive_json()
        assert closed.value.code == 4401
    strict = project_strict(ctx.service.current_state(), None).model_dump(mode="json")
    assert admin.get("/state", headers=headers).json()["state"] == strict
    with admin.websocket_connect(f"/ws?table={table_id}") as ws:  # the browser reconnects
        assert ws.receive_json()["state"] == strict


# --- A host or a player who is gone from a running game (T-0932) ----------------------------


def _remove(
    app: FastAPI,
    admin: TestClient,
    host: tuple[TestClient, dict[str, str]],
    table_id: str,
    nick: str,
    how: str,
) -> None:
    """``nick`` is removed by the host (the host by themselves), or the account is blocked."""
    member_id, _player = _members(app, table_id)[nick]
    if how == "removed":
        client, headers = host
        res = client.post(f"/lobby/kick/{member_id}", headers=headers)
    else:
        account = _store(app).get_by_nick(nick)
        assert account is not None
        res = admin.post(f"/admin/accounts/{account.id}/block", json={})
    assert res.status_code == 200, res.text


def _host_facts(app: FastAPI, table_id: str) -> tuple[Any, ...]:
    """Who hosts, in every place that remembers it, and which seat gives host rights."""
    seats = app.state.tables.get(table_id).seats
    meta = _store(app).get_table(table_id)
    assert meta is not None
    return (
        app.state.tables.table_host(table_id),
        meta.host_account_id,
        seats.host_account_id,
        seats.host_seat,
        seats.host_home,
    )


@pytest.mark.parametrize("how", ["removed", "blocked"])
def test_next_person_hosts_when_the_host_of_a_running_game_is_gone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    (bob, host), (carol, guest) = players["bob"], players["carol"]
    dave, _dave_id = _account(app, admin, "Dave")
    carol_account = _store(app).get_by_nick("Carol")
    assert carol_account is not None

    # Whoever asks between "the seat is gone" and "the next one hosts" must not be a host.
    hosts_at_the_kick: list[int | None] = []
    kick = ctx.seats.kick

    def spy(member_id: str) -> None:
        meta = _store(app).get_table(table_id)
        assert meta is not None
        hosts_at_the_kick.extend([app.state.tables.table_host(table_id), meta.host_account_id])
        kick(member_id)

    monkeypatch.setattr(ctx.seats, "kick", spy)
    url = f"/ws?table={table_id}"
    with (
        bob.websocket_connect(f"{url}&token={host[SEAT_TOKEN_HEADER]}") as seated,
        bob.websocket_connect(url) as login_only,
    ):
        seated.receive_json()
        everything = ctx.service.current_state().model_dump(mode="json")
        assert login_only.receive_json()["state"] == everything
        _remove(app, admin, (bob, host), table_id, "Bob", how)
        for socket in (seated, login_only):
            with pytest.raises(WebSocketDisconnect) as closed:
                while True:
                    assert "state" not in socket.receive_json()
            assert closed.value.code == 4401
    assert hosts_at_the_kick == [None, None]

    # Carol hosts from her own seat and sees only the cards of that seat.
    new_host = (carol_account.id, carol_account.id, carol_account.id, "p2", "p2")
    assert _host_facts(app, table_id) == new_host
    me = carol.get("/network/me", headers=guest).json()
    assert (me["player_id"], me["host"]) == ("p2", True)
    full = ctx.service.current_state()
    own = project_strict(full, "p2").model_dump(mode="json")
    assert carol.get("/state", headers=guest).json()["state"] == own

    # The old link is dead and the login is an ordinary one: an observer, on every route.
    assert _ws_token_dead(app, table_id, host[SEAT_TOKEN_HEADER]) == 401
    plain = _table_headers(table_id)
    if how == "blocked":
        assert bob.get("/state", headers=host).status_code == 401
    else:
        strict = project_strict(full, None).model_dump(mode="json")
        for headers in (host, plain):
            assert bob.get("/state", headers=headers).json()["state"] == strict
            for path in (
                "/api/public/game/g/web-data?viewing_player=p1",
                "/api/game/g/hand?player=p1",
                "/chat?player=p1",
            ):
                mine, theirs = bob.get(path, headers=headers), dave.get(path, headers=plain)
                assert (mine.status_code, mine.json()) == (200, theirs.json()), path
        with bob.websocket_connect(url) as socket:
            assert socket.receive_json()["state"] == strict
        checked = 0
        for route in _flatten_routes(list(app.routes)):
            if not set(dependency_calls(route.dependant)) & {require_host, get_actor}:
                continue
            for method in route.methods or set():
                path = re.sub(r"\{[^}]+\}", "x", route.path)
                body: dict[str, Any] | None = None if method == "GET" else {}
                res = bob.request(method, path, headers=host, json=body)
                assert res.status_code == 403, (method, route.path, res.text)
                checked += 1
        assert checked >= 140
        # Bob created the table, but it is not theirs any more.
        invited = bob.post(f"/tables/{table_id}/invite", json={"nick": "Dave"})
        assert invited.status_code == 403

    # The old host's seat gives nobody host rights, whoever gets its new link.
    rotated = carol.post("/network/seats/p1/rotate", headers=guest).json()["seats"]
    link = next(seat["token"] for seat in rotated if seat["player_id"] == "p1")
    me = enter_client(app).get("/network/me", headers={**plain, SEAT_TOKEN_HEADER: link}).json()
    assert (me["player_id"], me["host"]) == ("p1", False)

    assert _host_facts(_app(tmp_path), table_id) == new_host  # after a restart


@pytest.mark.parametrize("how", ["removed", "blocked"])
def test_without_a_seated_successor_nobody_hosts(tmp_path: Path, how: str) -> None:
    """A member who waits without a seat would see every card as the host."""
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    _dave, dave_id = _account(app, admin, "Dave")
    ctx.seats.join("Dave", account_id=dave_id)
    _remove(app, admin, players["bob"], table_id, "Carol", "removed")
    _remove(app, admin, players["bob"], table_id, "Bob", how)
    assert _host_facts(app, table_id) == (None, None, None, None, None)
    assert _host_facts(_app(tmp_path), table_id) == (None, None, None, None, None)


def test_removing_oneself_does_not_free_a_table_slot(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    bob, _bob_id = _account(app, admin, "Bob")
    for number in range(MAX_OPEN_TABLES_PER_ACCOUNT):
        table_id = _create(bob, f"Table {number}")["table_id"]
        host = _seat(table_id, _join(bob, table_id))
        _remove(app, admin, (bob, host), table_id, "Bob", "removed")
        assert app.state.tables.table_host(table_id) is None
    assert bob.post("/tables", json={"name": "One more"}).status_code == 422


def test_an_older_save_gives_a_former_host_no_rights(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    (bob, host), (carol, guest) = players["bob"], players["carol"]
    older = ctx.seats.to_json()  # Bob hosts from p1
    _remove(app, admin, (bob, host), table_id, "Bob", "removed")
    ctx.seats.load(older)  # what "Load game" does with the seat file
    assert _seat_with(bob, table_id, host[SEAT_TOKEN_HEADER]) is None
    assert ctx.seats.existing_seat_tokens(["p1"]) == {"p1": ""}  # R65 65.10: not theirs again
    me = carol.get("/network/me", headers=guest).json()
    assert (me["player_id"], me["host"]) == ("p2", True)
    # After a restart the loaded file itself says so.
    seats = SeatRegistry(network=True, now=lambda: 0.0, saved=ctx.seats.to_json())
    seats.load(older)
    assert seats.resolve(host[SEAT_TOKEN_HEADER]) is None


def test_dead_links_survive_a_save_that_knows_none() -> None:
    """Carol is removed; a save without her is loaded, the server restarts, then one with her."""
    seats = SeatRegistry(network=True, now=lambda: 0.0)
    without = seats.to_json()
    files = [without]  # the file that "Load game" opens is the one a restart reads
    seats = SeatRegistry(network=True, now=lambda: 0.0, persist=files.append)
    carol = seats.join("Carol")
    seats.bind({"p2": carol.member_id})
    oldest = seats.to_json()
    seats.remove(carol.member_id)
    files[:] = [without]
    seats.load(without)
    again = SeatRegistry(network=True, now=lambda: 0.0, saved=files[-1])
    again.load(oldest)
    assert again.resolve(carol.token) is None


def test_an_older_save_still_says_whom_to_send_a_link(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    old = ctx.seats.seat_tokens(["p1", "p2", "p3"])["p3"]  # p3: a link without an account
    older = ctx.seats.to_json()
    _remove(app, admin, players["bob"], table_id, "Bob", "removed")
    ctx.seats.load(older)
    assert ctx.seats.existing_seat_tokens(["p3"])["p3"] not in ("", old)
    assert ctx.seats.renewed_links == {"p3"}  # not Carol's, she has an account


def test_an_older_save_revives_no_removed_spectator(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    dave, _dave_id = _account(app, admin, "Dave")
    joined = _join(dave, table_id).json()
    link, older = joined["token"], ctx.seats.to_json()
    bob, host = players["bob"]
    assert bob.post(f"/lobby/kick/{joined['member_id']}", headers=host).status_code == 200
    ctx.seats.load(older)
    assert (ctx.seats.resolve(link), ctx.seats.spectators()) == (None, [])


def test_an_older_save_without_its_hosts_member_seats_no_host(tmp_path: Path) -> None:
    app = _app(tmp_path)
    table_id, _players, ctx = _foreign_game(app, _admin(app))
    older = json.loads(ctx.seats.to_json())
    older["members"] = [m for m in older["members"] if m["name"] != "Bob"]
    ctx.seats.load(json.dumps(older))
    assert (ctx.seats.host_seat, ctx.seats.host_home) == (None, None)
    link = ctx.seats.seat_tokens(["p1", "p2"])["p1"]
    me = enter_client(app).get(
        "/network/me", headers={**_table_headers(table_id), SEAT_TOKEN_HEADER: link}
    )
    assert (me.json()["player_id"], me.json()["host"]) == ("p1", False)


def test_creator_deletes_a_running_table_only_when_nobody_hosts_it(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, players, _ctx = _foreign_game(app, admin)
    bob, _host = players["bob"]
    assert bob.delete(f"/tables/{table_id}").status_code == 403  # Bob hosts, the game runs
    _remove(app, admin, players["bob"], table_id, "Bob", "removed")
    assert bob.delete(f"/tables/{table_id}").status_code == 403  # Carol hosts
    _remove(app, admin, players["carol"], table_id, "Carol", "removed")
    assert players["carol"][0].delete(f"/tables/{table_id}").status_code == 403
    assert bob.delete(f"/tables/{table_id}").status_code == 200
    assert app.state.tables.entry(table_id) is None


@pytest.mark.parametrize("successor", [True, False])
@pytest.mark.parametrize("how", ["removed", "blocked"])
def test_hand_over_renews_the_links_without_an_account(
    tmp_path: Path, how: str, successor: bool
) -> None:
    """User decision 2026-12-25 (R44 44.5b): the host who is gone has seen the old links."""
    clock = Clock()
    app = _app(tmp_path, clock=clock)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    (bob, host), (carol, guest) = players["bob"], players["carol"]
    if not successor:  # Carol's seat becomes an open one: nobody with an account is left
        _remove(app, admin, (bob, host), table_id, "Carol", "removed")
    # p3 plays by the link alone, p4 is a bot whose link the host has seen as well.
    state = ctx.service.current_state().model_copy(deep=True)
    for pid, control in (("p3", ControlType.HUMAN), ("p4", ControlType.BOT)):
        state.players[pid] = PlayerState(player_id=pid, faction="hacan", control_type=control)
        state.seating_order.append(pid)
    ctx.service.replace_state(state, label="test:open-seats")
    seen = bob.post("/network/seats", headers=host).json()["seats"]
    assert not any(seat["link_renewed"] for seat in seen)
    old = {seat["player_id"]: seat["token"] for seat in seen}
    friend, plain = enter_client(app), _table_headers(table_id)
    url = f"/ws?table={table_id}&token="

    with friend.websocket_connect(url + old["p3"]) as open_seat:
        open_seat.receive_json()
        with carol.websocket_connect(url + old["p2"]) as account_seat:
            account_seat.receive_json()
            _remove(app, admin, (bob, host), table_id, "Bob", how)
            # First, or a socket that stays open would make the loop below wait forever.
            assert ctx.manager.player_ids() == ({"p2"} if successor else set())
            with pytest.raises(WebSocketDisconnect) as closed:
                while True:
                    assert "state" not in open_seat.receive_json()
            assert closed.value.code == 4401

    # The old links are dead in every browser, also after a restart and in an older save.
    for pid in ("p3", "p4"):
        assert _ws_token_dead(app, table_id, old[pid]) == 401
        with pytest.raises(WebSocketDisconnect), friend.websocket_connect(url + old[pid]) as ws:
            ws.receive_json()
        assert _ws_token_dead(_app(tmp_path), table_id, old[pid]) == 401
    links = ctx.seats.existing_seat_tokens(["p2", "p3", "p4"])
    assert len({*links.values(), *old.values()} - {""}) == (6 if successor else 7)
    if not successor:
        assert links["p2"] != old["p2"]
        return
    # Carol has an account and needs nothing; the new host reads which links to send again.
    assert (links["p2"], _seat_with(carol, table_id, links["p2"])) == (old["p2"], "p2")
    seats = carol.get("/network/seats", headers=guest).json()["seats"]
    assert [s["player_id"] for s in seats if s["link_renewed"]] == ["p3"]  # not the bot

    def settle() -> bool:
        res = carol.post("/god-mode/patch", json={"rng_seed": 7}, headers=guest)
        assert res.status_code == 200, res.text
        return bot_seat.covered(ctx.service.current_state().players["p3"])

    with carol.websocket_connect(url + links["p2"]):
        assert settle() is False
        clock.advance(120)
        assert settle() is True  # out until the new link arrives
        with friend.websocket_connect(url + links["p3"]) as back:
            back.receive_json()
            assert settle() is False
            seats = carol.get("/network/seats", headers=guest).json()["seats"]
            assert not any(seat["link_renewed"] for seat in seats)
    assert friend.get("/network/me", headers={**plain, SEAT_TOKEN_HEADER: links["p3"]}).json()[
        "player_id"
    ] == "p3"


def test_leaving_before_the_start_renews_no_link(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    alice, _alice_id = _account(app, admin, "Alice")
    bob, _bob_id = _account(app, admin, "Bob")
    table_id = _create(alice, "Waiting")["table_id"]
    _join(alice, table_id)
    seats = app.state.tables.get(table_id).seats
    friend, kept = seats.join("Friend").token, _join(bob, table_id).json()["token"]
    assert alice.post(f"/tables/{table_id}/leave", json={}).status_code == 200
    assert [m.token for m in seats.members()] == [friend, kept]


# --- Removals beside other requests (T-0932 attempt 2): pauses by events, no sleeps ----------


class _WatchedLock(asyncio.Lock):
    """The game lock that says when somebody has to wait for it."""

    def __init__(self) -> None:
        super().__init__()
        self.queued = asyncio.Event()

    async def acquire(self) -> Literal[True]:
        if self.locked():
            self.queued.set()
        return await super().acquire()


def _cookie(client: TestClient) -> str:
    return f"{SESSION_COOKIE}={client.cookies.get(SESSION_COOKIE)}"


def _member_id(ctx: Any, name: str) -> str:
    return next(str(m.member_id) for m in ctx.seats.members() if m.name == name)


@pytest.mark.parametrize("who", ["host", "guest"])
def test_a_request_that_waited_for_the_lock_has_no_old_rights(tmp_path: Path, who: str) -> None:
    app = _app(tmp_path)
    table_id, players, ctx = _foreign_game(app, _admin(app))
    client, headers = players["bob" if who == "host" else "carol"]
    body: dict[str, Any]
    if who == "host":
        path, body = "/god-mode/patch", {"round_number": 9}
    else:
        path, body = "/chat/send", {"player_id": "p2", "text": "zz_too_late"}

    async def scenario() -> httpx.Response:
        lock = ctx.game_lock = _WatchedLock()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as sender:
            async with asyncio.timeout(10):
                async with lock:
                    late = asyncio.create_task(
                        sender.post(path, json=body, headers={**headers, "Cookie": _cookie(client)})
                    )
                    await lock.queued.wait()
                    if who == "host":
                        await tables_routes.remove_host(
                            app, table_id, ctx, _member_id(ctx, "Bob")
                        )
                    else:
                        ctx.seats.remove(_member_id(ctx, "Carol"))
                return await late

    refused = asyncio.run(scenario())
    assert refused.status_code == 403, refused.text
    assert ctx.service.current_state().round_number != 9
    assert "zz_too_late" not in str(ctx.service.get_meta("chat"))


def test_a_join_that_waited_for_the_lock_seats_no_blocked_account(tmp_path: Path) -> None:
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, _players, ctx = _foreign_game(app, admin)
    dave, dave_id = _account(app, admin, "Dave")

    async def scenario() -> httpx.Response:
        lock = ctx.game_lock = _WatchedLock()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as sender:
            async with asyncio.timeout(10):
                async with lock:
                    url, headers = f"/tables/{table_id}/join", {"Cookie": _cookie(dave)}
                    late = asyncio.create_task(sender.post(url, json={}, headers=headers))
                    await lock.queued.wait()
                    _store(app).block_account(dave_id)
                return await late

    assert asyncio.run(scenario()).status_code == 401
    assert ctx.seats.spectators() == []


@pytest.mark.parametrize("who", ["host by login", "host by link", "guest", "somebody else"])
def test_a_socket_that_connects_during_a_removal(tmp_path: Path, who: str) -> None:
    """The removal is over between the first look at the socket and its registration."""
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    dave, _dave_id = _account(app, admin, "Dave")
    gone = "Carol" if who == "guest" else "Bob"
    client, headers = {"guest": players["carol"], "somebody else": (dave, {})}.get(
        who, players["bob"]
    )
    query = f"table={table_id}"
    if who in ("guest", "host by link"):
        query += f"&token={headers[SEAT_TOKEN_HEADER]}"

    async def scenario() -> list[dict[str, Any]]:
        accepting, removed, answered = asyncio.Event(), asyncio.Event(), asyncio.Event()
        sent: list[dict[str, Any]] = []
        first = True

        async def receive() -> dict[str, Any]:
            nonlocal first
            if first:
                first = False
                return {"type": "websocket.connect"}
            await answered.wait()
            return {"type": "websocket.disconnect", "code": 1000}

        async def send(message: Any) -> None:
            if message["type"] == "websocket.accept":
                accepting.set()
                await removed.wait()
                return
            sent.append(dict(message))
            answered.set()

        scope = {
            "type": "websocket",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "scheme": "ws",
            "path": "/ws",
            "raw_path": b"/ws",
            "query_string": query.encode(),
            "root_path": "",
            "headers": [(b"host", b"test"), (b"cookie", _cookie(client).encode())],
            "client": ("10.147.17.5", 1234),
            "server": ("test", 80),
            "subprotocols": [],
        }
        ctx.game_lock = asyncio.Lock()
        async with asyncio.timeout(10):
            connecting = asyncio.create_task(app(scope, receive, cast(Any, send)))
            await accepting.wait()
            async with ctx.game_lock:
                if gone == "Bob":
                    await tables_routes.remove_host(app, table_id, ctx, _member_id(ctx, "Bob"))
                else:
                    ctx.seats.remove(_member_id(ctx, "Carol"))
            await ctx.manager.revalidate_if_stale()
            removed.set()
            await connecting
        return sent

    # Logged in, but without a seat: an observer, whoever they were a moment ago.
    (first, *_rest) = asyncio.run(scenario())
    assert first["type"] == "websocket.send", first
    strict = project_strict(ctx.service.current_state(), None).model_dump(mode="json")
    assert json.loads(first["text"])["state"] == strict


@pytest.mark.parametrize("how", ["block", "delete"])
def test_two_removals_at_once_leave_no_removed_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """Bob is blocked and Carol follows; Carol's account ends between the look at it and the
    hand-over to it, and Carol's own removal waits for the lock meanwhile."""
    app = _app(tmp_path)
    admin = _admin(app)
    table_id, _players, ctx = _foreign_game(app, admin)
    store = _store(app)
    ids = {nick: account.id for nick in ("Bob", "Carol") if (account := store.get_by_nick(nick))}
    looked, go_on = threading.Event(), threading.Event()
    get_account = store.get_account

    def slow_look(account_id: int) -> Any:
        found = get_account(account_id)
        if account_id == ids["Carol"] and not looked.is_set():
            looked.set()
            assert go_on.wait(10)
        return found

    monkeypatch.setattr(store, "get_account", slow_look)

    async def scenario() -> list[int]:
        lock = ctx.game_lock = _WatchedLock()
        headers = {"Cookie": _cookie(admin)}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test", headers=headers
        ) as sender:
            async with asyncio.timeout(15):
                bob = asyncio.create_task(
                    sender.post(f"/admin/accounts/{ids['Bob']}/block", json={})
                )
                await asyncio.to_thread(looked.wait, 10)
                url = f"/admin/accounts/{ids['Carol']}"
                carol = asyncio.create_task(
                    sender.post(f"{url}/block", json={}) if how == "block" else sender.delete(url)
                )
                await lock.queued.wait()
                go_on.set()
                return [(await bob).status_code, (await carol).status_code]

    assert asyncio.run(scenario()) == [200, 200]
    assert _host_facts(app, table_id) == (None, None, None, None, None)
    assert ctx.seats.members() == []


def test_a_bot_plays_on_for_a_blocked_guest(tmp_path: Path) -> None:
    """RULES 65.10: after the grace a bot covers the seat, and Activity says so. A removed
    guest: ``test_seat_takeover.py``."""
    clock = Clock()
    app = _app(tmp_path, clock=clock)
    admin = _admin(app)
    table_id, players, ctx = _foreign_game(app, admin)
    (bob, host), (_carol, guest) = players["bob"], players["carol"]

    def settle() -> bool:
        res = bob.post("/god-mode/patch", json={"rng_seed": 7}, headers=host)
        assert res.status_code == 200, res.text
        return bot_seat.covered(ctx.service.current_state().players["p2"])

    with bob.websocket_connect(f"/ws?table={table_id}&token={host[SEAT_TOKEN_HEADER]}"):
        _remove(app, admin, (bob, host), table_id, "Carol", "blocked")
        assert settle() is False
        clock.advance(119)
        assert settle() is False
        clock.advance(1)
        assert settle() is True
        feed = bob.get("/history/activity", headers=host).json()["entries"]
        assert "seat_covered_by_bot" in [e["activity"]["action"] for e in feed if e["activity"]]
        assert _ws_token_dead(app, table_id, guest[SEAT_TOKEN_HEADER]) == 401
        assert settle() is True
