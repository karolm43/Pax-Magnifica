"""Disconnect hand-over (RULES 65.10, T-0840): presence, grace, freeze, Undo across a cover.

Presence tests go through the real ``/ws`` and the real seat/kick routes with an injected
clock (``create_app(now=...)``); runner tests register stub sockets in the ``ConnectionManager``
(the one presence source) inside one asyncio scenario. No real time passes anywhere.
"""

from __future__ import annotations

import asyncio
import contextlib
import threading
import time
from collections.abc import Iterator
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.api.app import create_app
from src.api.bot_runner import BotRunner, asgi_post
from src.api.context import AppContext
from src.api.seats import SEAT_TOKEN_HEADER, Identity
from src.core import bot_seat, hold_rewind, player_undo
from src.core.event_store import EventStore
from src.core.game_state import (
    ControlType,
    GameState,
    HeldPlay,
    Phase,
    PlayerState,
    ReactionPause,
)
from src.core.hold_rewind import Snapshot
from src.core.player_undo import Step
from src.core.registry import StaticDataRegistry

BASE = 1_000_000.0
HOST = "takeover-host-token"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _state(*pids: str) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id=pids[0],
        speaker_id=pids[0],
        seating_order=list(pids),
        players={pid: PlayerState(player_id=pid, faction="sol") for pid in pids},
    )


# --- core: cover storage (unchanged in attempt 2) ---------------------------------------------


def test_covered_seat_survives_save_roundtrip_and_old_saves_load() -> None:
    state = _state("p1", "p2")
    covered_state = bot_seat.cover_seat(state, "p2")
    assert state.players["p2"].control_type is ControlType.HUMAN  # input untouched (copy)

    restored = GameState.model_validate(covered_state.model_dump(mode="json"))
    assert restored.players["p2"].control_type is ControlType.BOT
    assert restored.players["p2"].covered_from is ControlType.HUMAN

    raw = covered_state.model_dump(mode="json")
    del raw["players"]["p1"]["covered_from"]
    del raw["players"]["p2"]["covered_from"]
    legacy = GameState.model_validate(raw)  # an old save without the field loads as uncovered
    assert legacy.players["p2"].covered_from is None


def test_preserve_covers_both_directions() -> None:
    human = _state("p1", "p2")
    covered_state = bot_seat.cover_seat(human, "p2")
    # Rewind to before the cover: the cover of the present wins.
    assert bot_seat.covered(bot_seat.preserve_covers(human.clone(), covered_state).players["p2"])
    # Rewind to after a return: the cover does not come back.
    restored = bot_seat.preserve_covers(covered_state.clone(), human)
    assert not bot_seat.covered(restored.players["p2"])
    assert restored.players["p2"].control_type is ControlType.HUMAN


def test_person_seat_count_counts_a_cover_while_human_count_does_not() -> None:
    covered_state = bot_seat.cover_seat(_state("p1", "p2"), "p2")
    assert bot_seat.human_seat_count(covered_state) == 1  # 54.13/window timing: bot for now
    assert bot_seat.person_seat_count(covered_state) == 2  # Undo solo test: still a person


# --- F: Undo across a cover (core) -------------------------------------------------------------


def _chain(*rows: tuple[int, str, str | None, GameState]) -> list[Step]:
    return [Step(seq, label, author, state) for seq, label, author, state in rows]


def test_undo_two_persons_covered_seat_is_not_solo() -> None:
    """Covering p2 must not turn a two-person game solo: the covering bot's step blocks."""
    s0 = _state("p1", "p2")
    s1 = s0.clone()
    s1.players["p1"].trade_goods = 3
    s2 = bot_seat.cover_seat(s1, "p2")
    s3 = s2.clone()
    s3.players["p2"].trade_goods = 1  # the covering bot moved for p2
    chain = _chain(
        (1, "initial", None, s0),
        (2, "tg:p1", "p1", s1),
        (3, "seat-covered:p2", None, s2),
        (4, "bot:tg", "p2", s3),
    )
    target = player_undo.undo_target(chain, "p1")
    assert target.seq is None  # not solo: the covering bot's step is another player's step
    assert target.reason == "Another player has acted since"


def test_undo_covered_person_crosses_bot_steps_to_pre_cover_step() -> None:
    """Solo (one person seat): p2 covered; their bot steps are crossable, the pre-cover
    human step is the anchor, and the restored state keeps the cover."""
    s0 = _state("p1", "p2")
    s0.players["p1"].control_type = ControlType.BOT  # ordinary bot: p2 is the only person
    s1 = s0.clone()
    s1.players["p2"].trade_goods = 1  # p2 as a person
    s2 = bot_seat.cover_seat(s1, "p2")
    s3 = s2.clone()
    s3.players["p2"].trade_goods = 2  # the covering bot (author is still p2 in history)
    chain = _chain(
        (1, "initial", None, s0),
        (2, "tg:p2", "p2", s1),
        (3, "seat-covered:p2", None, s2),
        (4, "bot:tg", "p2", s3),
    )
    target = player_undo.undo_target(chain, "p2")
    assert target.seq == 1 and target.bot_moves == 1
    restored, branch, _label = player_undo.undo(chain, "p2")
    assert branch == 1 and restored.players["p2"].trade_goods == 0
    assert bot_seat.covered(restored.players["p2"])  # the cover belongs to the connection


def test_undo_own_return_is_a_wall() -> None:
    s0 = _state("p1", "p2")
    s0.players["p1"].control_type = ControlType.BOT
    s1 = s0.clone()
    s1.players["p2"].trade_goods = 1
    s2 = bot_seat.cover_seat(s1, "p2")
    s3 = bot_seat.uncover_seat(s2, "p2")
    chain = _chain(
        (1, "initial", None, s0),
        (2, "tg:p2", "p2", s1),
        (3, "seat-covered:p2", None, s2),
        (4, "seat-returned:p2", None, s3),
    )
    target = player_undo.undo_target(chain, "p2")
    assert target.seq is None
    assert target.reason == "A bot played your seat while you were away"


def test_undo_other_seats_cover_and_return_are_bookkeeping() -> None:
    s0 = _state("p1", "p2", "p3")
    s1 = s0.clone()
    s1.players["p1"].trade_goods = 3
    s2 = bot_seat.cover_seat(s1, "p2")
    s3 = bot_seat.uncover_seat(s2, "p2")
    s4 = bot_seat.cover_seat(s3, "p3")
    chain = _chain(
        (1, "initial", None, s0),
        (2, "tg:p1", "p1", s1),
        (3, "seat-covered:p2", None, s2),
        (4, "seat-returned:p2", None, s3),
        (5, "seat-covered:p3", None, s4),
    )
    target = player_undo.undo_target(chain, "p1")
    assert target.seq == 1 and target.undone_seq == 2


# --- hold-rewind across a cover (core) ----------------------------------------------------------


def _hold_chain(
    monkeypatch: pytest.MonkeyPatch, labels: list[str]
) -> list[Snapshot]:
    def fake_play(
        state: GameState, _reg: Any, _pid: str, _card: str, _params: Any, **_kwargs: Any
    ) -> tuple[GameState, bool]:
        return state.clone(), True

    monkeypatch.setattr("src.core.action_cards.play_action_card", fake_play)
    states = [_state("p1", "p2") for _ in labels]
    for st in states:
        st.players["p1"].private.action_cards = ["some_card"]
    states[0].players["p2"].control_type = ControlType.HUMAN
    pairs = zip(labels, states, strict=True)
    return [Snapshot(i + 1, label, st) for i, (label, st) in enumerate(pairs)]


def test_hold_rewind_preserves_cover_and_other_return_is_transparent(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    labels = ["step-a", "seat-covered:p2", "seat-returned:p2", "step-z"]
    base_chain = _hold_chain(monkeypatch, labels)
    covered = bot_seat.cover_seat(base_chain[0].state, "p2")
    returned = bot_seat.uncover_seat(covered, "p2")
    covered_again = bot_seat.cover_seat(returned, "p2")
    chain = [
        base_chain[0],
        Snapshot(2, "seat-covered:p2", covered),
        Snapshot(3, "seat-returned:p2", returned),
        Snapshot(4, "step-z", covered_again),
    ]
    new_state, implemented = hold_rewind.play_at(
        chain, registry, "p1", "some_card", 1, {}, actor_id="p1", now=BASE
    )
    assert implemented is True
    assert bot_seat.covered(new_state.players["p2"])


def test_hold_rewind_own_return_is_a_wall(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    chain = _hold_chain(monkeypatch, ["step-a", "seat-returned:p1", "step-z"])
    with pytest.raises(ValueError, match="A bot played your seat while you were away"):
        hold_rewind.play_at(
            chain, registry, "p1", "some_card", 1, {}, actor_id="p1", now=BASE
        )


# --- real /ws presence --------------------------------------------------------------------------


@pytest.fixture
def clock() -> list[float]:
    return [BASE]


@pytest.fixture
def ws_app(registry: StaticDataRegistry, clock: list[float]) -> FastAPI:
    return create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=_state("p1", "p2", "p3"),
        network=True,
        host_token=HOST,
        now=lambda: clock[0],
    )


@pytest.fixture
def ws_client(ws_app: FastAPI) -> Iterator[TestClient]:
    with TestClient(ws_app) as test_client:
        yield test_client


def _ctx(app: FastAPI) -> AppContext:
    return cast(AppContext, app.state.ctx)


def _seats(client: TestClient) -> dict[str, str]:
    res = client.post("/network/seats", headers={SEAT_TOKEN_HEADER: HOST})
    assert res.status_code == 200, res.text
    return {seat["player_id"]: seat["token"] for seat in res.json()["seats"]}


def _settle_trigger(client: TestClient) -> None:
    """Any mutating request settles hand-overs under the game lock (and flushes).

    A god-mode patch, deliberately NOT ``/network/seats``: that route recreates seat
    tokens, which would un-kick a kicked seat mid-test.
    """
    res = client.post(
        "/god-mode/patch", json={"rng_seed": 7}, headers={SEAT_TOKEN_HEADER: HOST}
    )
    assert res.status_code == 200, res.text


def _covered(ctx: AppContext, pid: str) -> bool:
    return bot_seat.covered(ctx.service.current_state().players[pid])


def _connect_ws(client: TestClient, token: str) -> Any:
    socket = client.websocket_connect(f"/ws?token={token}")
    entered = socket.__enter__()
    entered.receive_json()  # first envelope
    return socket, entered


def _close_ws(socket: Any) -> None:
    socket.__exit__(None, None, None)


@pytest.mark.parametrize("close_first", ["a", "b"])
def test_two_sockets_of_one_player_both_orders_then_cover(
    ws_client: TestClient, ws_app: FastAPI, clock: list[float], close_first: str
) -> None:
    tokens = _seats(ws_client)
    ctx = _ctx(ws_app)
    p1, p1_sock = _connect_ws(ws_client, tokens["p1"])
    a, a_sock = _connect_ws(ws_client, tokens["p2"])
    b, b_sock = _connect_ws(ws_client, tokens["p2"])
    sockets = {"a": (a, a_sock), "b": (b, b_sock)}
    other = "b" if close_first == "a" else "a"

    _close_ws(sockets[close_first][0])  # one tab closes: the other keeps the seat present
    clock[0] = BASE + 500
    _settle_trigger(ws_client)
    assert not _covered(ctx, "p2")
    assert ctx.seat_takeover.disconnected_at("p2") is None

    _close_ws(sockets[other][0])  # the last tab: the grace clock starts (at the close sync)
    clock[0] = BASE + 619
    _settle_trigger(ws_client)
    assert not _covered(ctx, "p2")
    clock[0] = BASE + 620
    _settle_trigger(ws_client)
    assert _covered(ctx, "p2")
    _close_ws(p1)


def test_new_socket_before_old_closes_and_quick_reload(
    ws_client: TestClient, ws_app: FastAPI, clock: list[float]
) -> None:
    tokens = _seats(ws_client)
    ctx = _ctx(ws_app)
    p1, _p1_sock = _connect_ws(ws_client, tokens["p1"])
    old, _old_sock = _connect_ws(ws_client, tokens["p2"])
    new, _new_sock = _connect_ws(ws_client, tokens["p2"])  # reload: new socket first
    _close_ws(old)
    clock[0] = BASE + 500
    _settle_trigger(ws_client)
    assert not _covered(ctx, "p2")  # the new tab was there all along

    _close_ws(new)  # now truly gone; a quick reload inside the grace cancels the clock
    clock[0] = BASE + 560
    _settle_trigger(ws_client)
    assert ctx.seat_takeover.disconnected_at("p2") is not None
    back, _back_sock = _connect_ws(ws_client, tokens["p2"])
    clock[0] = BASE + 5000
    _settle_trigger(ws_client)
    assert not _covered(ctx, "p2")  # returned long before 2 minutes of absence
    _close_ws(p1)
    _close_ws(back)


def test_cover_and_return_broadcast_changed_to_the_other_client(
    ws_client: TestClient, ws_app: FastAPI, clock: list[float]
) -> None:
    tokens = _seats(ws_client)
    ctx = _ctx(ws_app)
    _p1, p1_sock = _connect_ws(ws_client, tokens["p1"])
    p2, _p2_sock = _connect_ws(ws_client, tokens["p2"])
    _close_ws(p2)

    clock[0] = BASE + 120
    _settle_trigger(ws_client)
    assert _covered(ctx, "p2")
    assert p1_sock.receive_json()["type"] == "changed"  # the cover is announced (B)

    back, back_sock = _connect_ws(ws_client, tokens["p2"])  # returns before its envelope
    assert _covered(ctx, "p2") is False
    assert p1_sock.receive_json()["type"] == "changed"  # ...and so is the return
    _close_ws(p1_sock)
    _close_ws(back)


def _lobby_client(
    registry: StaticDataRegistry, clock: list[float]
) -> tuple[FastAPI, AppContext]:
    """A lobby whose game has not started yet (join allowed), seated state seeded after."""
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        network=True,
        host_token=HOST,
        now=lambda: clock[0],
    )
    ctx = _ctx(app)
    ctx.bind_current_context()
    ctx.service.replace_state(_state("p1", "p2", "p3"), label="setup")
    ctx.seats.clear_game_started()
    return app, ctx


def test_lobby_socket_that_gets_a_seat_counts_for_that_seat(
    registry: StaticDataRegistry, clock: list[float]
) -> None:
    app, ctx = _lobby_client(registry, clock)
    with TestClient(app) as ws_client:
        _lobby_socket_flow(ws_client, ctx, clock)


def _lobby_socket_flow(ws_client: TestClient, ctx: AppContext, clock: list[float]) -> None:
    tokens = _seats(ws_client)
    joined = ws_client.post("/lobby/join", json={"name": "Late"}, headers=REMOTE)
    assert joined.status_code == 200, joined.text
    member = joined.json()
    _p1, p1_sock = _connect_ws(ws_client, tokens["p1"])
    lobby_sock, lobby_entered = _connect_ws(ws_client, member["token"])

    ctx.seats.bind({"p2": member["member_id"]})  # the game start seats the lobby member
    _settle_trigger(ws_client)  # flush revalidates the socket: it now speaks for p2

    # Kept open well past 120 s AS p2's socket: not covered, no clock running.
    clock[0] = BASE + 200
    _settle_trigger(ws_client)
    assert not _covered(ctx, "p2")
    assert ctx.seat_takeover.disconnected_at("p2") is None

    _close_ws(lobby_sock)  # the grace starts at the close, not at any earlier settle
    clock[0] = BASE + 319
    _settle_trigger(ws_client)
    assert not _covered(ctx, "p2")
    clock[0] = BASE + 320
    _settle_trigger(ws_client)
    assert _covered(ctx, "p2")
    _close_ws(p1_sock)


def test_spectator_does_not_count_and_freeze_resumes_remaining_grace(
    ws_client: TestClient, ws_app: FastAPI, clock: list[float]
) -> None:
    tokens = _seats(ws_client)
    ctx = _ctx(ws_app)
    watched = ws_client.post("/lobby/watch", json={"name": "Ola"}, headers=REMOTE)
    assert watched.status_code == 200, watched.text
    spec, spec_sock = _connect_ws(ws_client, watched.json()["token"])
    p1, p1_sock = _connect_ws(ws_client, tokens["p1"])
    p2, p2_sock = _connect_ws(ws_client, tokens["p2"])

    _close_ws(p2_sock)  # p2 gone at BASE; p1 still home
    clock[0] = BASE + 60
    _settle_trigger(ws_client)
    _close_ws(p1_sock)  # last human player gone (the spectator does not count): frozen
    clock[0] = BASE + 1000
    _settle_trigger(ws_client)
    assert not _covered(ctx, "p2")
    assert ctx.seat_takeover.frozen is True

    back, _back_sock = _connect_ws(ws_client, tokens["p1"])
    # p1 is back at BASE+1000: p2 had 60 s used, 60 s remain — not covered at once.
    assert not _covered(ctx, "p2")
    clock[0] = BASE + 1059
    _settle_trigger(ws_client)
    assert not _covered(ctx, "p2")
    clock[0] = BASE + 1060
    _settle_trigger(ws_client)
    assert _covered(ctx, "p2")
    _close_ws(spec)
    _close_ws(back)


def test_kick_real_flow_covered_stays_then_host_gives_seat_back(
    registry: StaticDataRegistry, clock: list[float]
) -> None:
    app, ctx = _lobby_client(registry, clock)
    with TestClient(app) as ws_client:
        _kick_flow(ws_client, ctx, clock)


def _kick_flow(ws_client: TestClient, ctx: AppContext, clock: list[float]) -> None:
    joined = ws_client.post("/lobby/join", json={"name": "KickMe"}, headers=REMOTE)
    assert joined.status_code == 200, joined.text
    member = joined.json()
    ctx.seats.bind({"p2": member["member_id"]})
    tokens = _seats(ws_client)  # keeps p2's member token, makes the others
    p1, p1_sock = _connect_ws(ws_client, tokens["p1"])
    p2, p2_sock = _connect_ws(ws_client, member["token"])
    _close_ws(p2_sock)
    clock[0] = BASE + 120
    _settle_trigger(ws_client)
    assert _covered(ctx, "p2")

    kicked = ws_client.post(
        f"/lobby/kick/{member['member_id']}", headers={SEAT_TOKEN_HEADER: HOST}
    )
    assert kicked.status_code == 200, kicked.text
    with pytest.raises(WebSocketDisconnect):  # the severed token no longer connects
        # (from a remote address: loopback would fall back to the host identity)
        with ws_client.websocket_connect(
            f"/ws?token={member['token']}", headers=REMOTE
        ) as bad:
            bad.receive_json()
    clock[0] = BASE + 500
    _settle_trigger(ws_client)
    assert ctx.seats.existing_seat_tokens(["p2"])["p2"] == ""  # the trigger recreated nothing
    assert _covered(ctx, "p2")  # kicked while covered: stays with the bot (E)

    tokens2 = _seats(ws_client)  # the host gives the seat to a person again (new token)
    assert tokens2["p2"] != member["token"]
    back, back_sock = _connect_ws(ws_client, tokens2["p2"])
    assert not _covered(ctx, "p2")  # returned as usual on connect
    _close_ws(p1_sock)
    _close_ws(back)


# --- runner: strict freeze, late move, reaction window (stub sockets in the manager) -----------


class _StubSocket:
    def __init__(self) -> None:
        self.sent: list[object] = []

    async def accept(self) -> None:
        pass

    async def send_json(self, payload: object) -> None:
        self.sent.append(payload)

    async def close(self, code: int = 1000) -> None:
        pass


def _changed_count(socket: _StubSocket) -> int:
    return sum(1 for m in socket.sent if isinstance(m, dict) and m.get("type") == "changed")


async def _stub_connect(ctx: AppContext, pid: str, token: str = "stub") -> _StubSocket:
    socket = _StubSocket()
    await ctx.manager.connect(
        cast(Any, socket), Identity(network=True, player_id=pid), token=token, local=False
    )
    return socket


def _runner_ctx(
    registry: StaticDataRegistry,
    clock: list[float],
    state: GameState,
    *,
    bots: bool = True,
    network: bool = True,
) -> tuple[FastAPI, AppContext]:
    config = registry.engine_config.bot.model_copy(
        update={"executor": "inline", "move_delay_s": 0.0, "combat_round_gap_s": 0.0}
    )
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=state,
        network=network,
        host_token=HOST,
        now=lambda: clock[0],
        bots=bots,
        bot_config=config,
    )
    ctx = _ctx(app)
    ctx.bind_current_context()
    return app, ctx


async def _steps_until_move(runner: BotRunner, tries: int = 60) -> bool:
    for _ in range(tries):
        if await runner.step():
            return True
    return False


def test_runner_strict_frozen_without_socket_then_moves(
    registry: StaticDataRegistry,
) -> None:
    clock = [BASE]

    async def scenario() -> tuple[int | None, int | None]:
        app, ctx = _runner_ctx(registry, clock, _state("p1", "p2"))
        runner = cast(BotRunner, app.state.bot_runner)
        status, raw = await asgi_post(
            app,
            "/game/new",
            {
                "players": [
                    {"faction_id": "sol", "control_type": "HUMAN"},
                    {"faction_id": "hacan", "control_type": "HUMAN"},
                    {"faction_id": "letnev", "control_type": "BOT", "difficulty": "EASY"},
                ]
            },
            {},
        )
        assert status == 200, raw
        # A real position where the bot HAS a move: action phase, bot active, setup done.
        staged = ctx.service.current_state().clone()
        staged.setup = None
        staged.phase = Phase.ACTION
        staged.active_player_id = "p3"
        ctx.bind_current_context()
        ctx.service.replace_state(staged, label="initial")
        seq0 = ctx.service.current_seq()
        assert await runner.step() is False  # strict: no socket, no inference (C)
        assert ctx.service.current_seq() == seq0 and runner.moves == 0

        socket = await _stub_connect(ctx, "p1")
        assert await _steps_until_move(runner)  # a person home: the bot has a move and moves
        moved_seq = ctx.service.current_seq()

        # BLOCKER drive-through: the bot computes, the last person leaves mid-move, its POST
        # is refused at an unchanged seq — that must NOT mark the bot stuck (attempt 3.1):
        # the return inside the grace commits nothing that would clear a stuck mark.
        staged2 = ctx.service.current_state().clone()
        staged2.active_player_id = "p3"  # the bot has a move again
        ctx.service.replace_state(staged2, label="initial")
        orig_post = runner._post

        async def leaving_post(action: Any, seq: int | None) -> str:
            ctx.manager.disconnect(cast(Any, socket))
            await ctx.seat_takeover.settle_async(ctx)  # last human gone: frozen
            return await orig_post(action, seq)

        cast(Any, runner)._post = leaving_post
        try:
            assert await runner.step() is False
        finally:
            cast(Any, runner)._post = orig_post
        frozen_seq = ctx.service.current_seq()
        assert (frozen_seq, "p3") not in runner._stuck
        assert await runner.step() is False  # still frozen on the next tick, nothing moves
        assert ctx.service.current_seq() == frozen_seq

        # Item 4: while frozen a refused bot request changes NOTHING — an expired window
        # must not even settle (no settle_due) when the late bot POST is refused.
        windowed = ctx.service.current_state().clone()
        windowed.reaction_pause = ReactionPause(
            key="old", event="e", moment="m", label="window", opened_at=BASE - 1000,
            eligible=["p1", "p2"], closes_after=1.0,  # long past its secret close moment
        )
        ctx.service.replace_state(windowed, label="initial")
        window_seq = ctx.service.current_seq()
        status, _raw = await asgi_post(
            app,
            "/god-mode/patch",
            {"rng_seed": 7},
            {SEAT_TOKEN_HEADER: ctx.seats.bot_token, "X-Expected-Seq": str(window_seq)},
        )
        assert status == 423  # the freeze refusal's own status, distinct from a stale seq
        assert ctx.service.current_seq() == window_seq  # unchanged: nothing settled
        assert ctx.service.current_state().reaction_pause is not None  # window untouched

        await _stub_connect(ctx, "p1")  # back inside the grace: no cover was ever made
        assert not _covered(ctx, "p2")
        assert await _steps_until_move(runner)  # and the bot moves — it was never stuck
        return seq0, moved_seq

    asyncio.run(scenario())


def test_covering_bot_answers_open_window(
    registry: StaticDataRegistry,
) -> None:
    clock = [BASE]

    async def scenario() -> None:
        _app, ctx = _runner_ctx(registry, clock, _state("p1", "p2"), bots=True)
        runner = cast(BotRunner, _app.state.bot_runner)
        await _stub_connect(ctx, "p1")
        await ctx.seat_takeover.settle_async(ctx)  # p2's clock starts now
        clock[0] = BASE + 120
        await ctx.seat_takeover.settle_async(ctx)
        assert _covered(ctx, "p2")

        # A reaction window opens while the seat is covered: the covering bot answers it.
        opened = ctx.service.current_state().clone()
        opened.reaction_pause = ReactionPause(
            key="k1", event="e", moment="m", label="window", opened_at=clock[0],
            eligible=["p1", "p2"],
        )
        ctx.service.replace_state(opened, label="initial")
        assert await _steps_until_move(runner, tries=10)
        after = ctx.service.current_state()
        assert after.reaction_pause is None or "p2" in after.reaction_pause.passed

    asyncio.run(scenario())


def test_settle_broadcasts_changed_at_cover_and_return(
    registry: StaticDataRegistry,
) -> None:
    """B: the switch announces itself at its commit — live sockets get the changed signal."""
    clock = [BASE]

    async def scenario() -> None:
        _app, ctx = _runner_ctx(registry, clock, _state("p1", "p2"), bots=False)
        watcher = await _stub_connect(ctx, "p1")
        await ctx.seat_takeover.settle_async(ctx)
        clock[0] = BASE + 120
        await ctx.seat_takeover.settle_async(ctx)
        assert _covered(ctx, "p2")
        assert _changed_count(watcher) == 1
        await _stub_connect(ctx, "p2")
        await ctx.seat_takeover.settle_async(ctx)
        assert not _covered(ctx, "p2")
        assert _changed_count(watcher) == 2

    asyncio.run(scenario())


def test_finished_game_covers_nobody(registry: StaticDataRegistry) -> None:
    clock = [BASE]

    async def scenario() -> None:
        state = _state("p1", "p2")
        state.winner_id = "p1"
        _app, ctx = _runner_ctx(registry, clock, state, bots=False)
        await _stub_connect(ctx, "p1")
        await ctx.seat_takeover.settle_async(ctx)
        clock[0] = BASE + 500
        assert await ctx.seat_takeover.settle_async(ctx) is False
        assert not _covered(ctx, "p2")

    asyncio.run(scenario())


def test_finished_game_still_returns_a_covered_seat(registry: StaticDataRegistry) -> None:
    """Attempt 3.2: only NEW covers stop at the end; a covered seat still comes back."""
    clock = [BASE]

    async def scenario() -> None:
        _app, ctx = _runner_ctx(registry, clock, _state("p1", "p2"), bots=False)
        await _stub_connect(ctx, "p1")
        await ctx.seat_takeover.settle_async(ctx)
        clock[0] = BASE + 120
        await ctx.seat_takeover.settle_async(ctx)
        assert _covered(ctx, "p2")
        finished = ctx.service.current_state().clone()
        finished.winner_id = "p1"
        ctx.service.replace_state(finished, label="initial")
        await _stub_connect(ctx, "p2")
        assert await ctx.seat_takeover.settle_async(ctx) is True
        state = ctx.service.current_state()
        assert state.players["p2"].control_type is ControlType.HUMAN
        assert state.players["p2"].covered_from is None

    asyncio.run(scenario())


def test_local_game_never_switches(registry: StaticDataRegistry) -> None:
    clock = [BASE]

    async def scenario() -> None:
        _app, ctx = _runner_ctx(
            registry, clock, _state("p1", "p2"), bots=False, network=False
        )
        await _stub_connect(ctx, "p1")
        assert await ctx.seat_takeover.settle_async(ctx) is False
        clock[0] = BASE + 5000
        assert await ctx.seat_takeover.settle_async(ctx) is False
        assert not _covered(ctx, "p2")

    asyncio.run(scenario())


def test_covered_seat_in_save_returns_on_connect_after_restart(
    registry: StaticDataRegistry,
) -> None:
    clock = [BASE]

    async def cover() -> GameState:
        _app, ctx = _runner_ctx(registry, clock, _state("p1", "p2"), bots=False)
        await _stub_connect(ctx, "p1")
        await ctx.seat_takeover.settle_async(ctx)
        clock[0] = BASE + 120
        await ctx.seat_takeover.settle_async(ctx)
        assert _covered(ctx, "p2")
        return ctx.service.current_state().clone()

    saved = asyncio.run(cover())

    async def restart() -> None:
        # Fresh tracker and manager (backend restart); the saved cover comes back on connect.
        _app2, ctx2 = _runner_ctx(registry, clock, saved, bots=False)
        await _stub_connect(ctx2, "p1")
        await _stub_connect(ctx2, "p2")
        assert await ctx2.seat_takeover.settle_async(ctx2) is True
        player = ctx2.service.current_state().players["p2"]
        assert player.control_type is ControlType.HUMAN and player.covered_from is None

    asyncio.run(restart())


def test_hidden_information_of_a_covered_seat_reaches_nobody_else() -> None:
    from src.core.visibility import project_strict

    state = _state("p1", "p2")
    state.players["p2"].private.action_cards = ["spy"]
    covered_state = bot_seat.cover_seat(state, "p2")
    assert bot_seat.covered(covered_state.players["p2"])  # the seat really is covered here
    projected = project_strict(covered_state, "p1")
    assert projected.players["p2"].private.action_cards == []
    assert projected.players["p2"].hidden_card_counts.get("action_cards") == 1


def test_cover_and_return_preserve_open_decisions(registry: StaticDataRegistry) -> None:
    clock = [BASE]

    async def scenario() -> None:
        from src.core.game_state import (
            HeldPlay,
            StrategyResolution,
            TimingWindow,
            WindowType,
        )

        state = _state("p1", "p2", "p3")
        state.pending_strategy = StrategyResolution(
            initiative=1, owner_id="p2", step="pick", draft={"system": "101"}
        )
        state.held_play = HeldPlay(
            player_id="p3", card_id="spy", opened_at=BASE, eligible=["p1", "p2"]
        )
        state.pending_window = TimingWindow(
            window_type=WindowType.REACTION, queue=["p1", "p2"], cursor=1
        )
        _app, ctx = _runner_ctx(registry, clock, state, bots=False)
        await _stub_connect(ctx, "p1")
        await _stub_connect(ctx, "p3")
        await ctx.seat_takeover.settle_async(ctx)
        clock[0] = BASE + 120
        await ctx.seat_takeover.settle_async(ctx)
        assert _covered(ctx, "p2")

        def assert_decisions_intact(current: GameState) -> None:
            assert current.pending_strategy is not None
            assert current.pending_strategy.owner_id == "p2"
            assert current.pending_strategy.draft == {"system": "101"}
            assert current.held_play is not None and current.held_play.card_id == "spy"
            assert current.pending_window is not None
            assert current.pending_window.current_responder == "p2"

        assert_decisions_intact(ctx.service.current_state())
        await _stub_connect(ctx, "p2")
        await ctx.seat_takeover.settle_async(ctx)
        assert not _covered(ctx, "p2")
        assert_decisions_intact(ctx.service.current_state())

    asyncio.run(scenario())


def test_two_people_gone_at_different_times(registry: StaticDataRegistry) -> None:
    clock = [BASE]

    async def scenario() -> None:
        _app, ctx = _runner_ctx(registry, clock, _state("p1", "p2", "p3"), bots=False)
        await _stub_connect(ctx, "p1")
        p2_sock = await _stub_connect(ctx, "p2")
        p3_sock = await _stub_connect(ctx, "p3")
        await ctx.seat_takeover.settle_async(ctx)
        ctx.manager.disconnect(cast(Any, p2_sock))  # p2 gone at BASE
        await ctx.seat_takeover.settle_async(ctx)
        clock[0] = BASE + 60
        ctx.manager.disconnect(cast(Any, p3_sock))  # p3 gone at BASE+60
        await ctx.seat_takeover.settle_async(ctx)
        clock[0] = BASE + 120
        await ctx.seat_takeover.settle_async(ctx)
        assert _covered(ctx, "p2") and not _covered(ctx, "p3")
        clock[0] = BASE + 179
        await ctx.seat_takeover.settle_async(ctx)
        assert not _covered(ctx, "p3")
        clock[0] = BASE + 180
        await ctx.seat_takeover.settle_async(ctx)
        assert _covered(ctx, "p3")

    asyncio.run(scenario())


def test_seat_noted_while_frozen_skips_the_frozen_span_once(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 3.8: a seat first noted DURING the freeze starts its clock at the resume."""
    clock = [BASE]

    async def scenario() -> None:
        _app, ctx = _runner_ctx(registry, clock, _state("p1", "p2"), bots=False)
        p1_sock = await _stub_connect(ctx, "p1")
        p2_sock = await _stub_connect(ctx, "p2")
        await ctx.seat_takeover.settle_async(ctx)
        ctx.manager.disconnect(cast(Any, p2_sock))
        await ctx.seat_takeover.settle_async(ctx)  # p2 gone at BASE
        clock[0] = BASE + 10
        ctx.manager.disconnect(cast(Any, p1_sock))
        await ctx.seat_takeover.settle_async(ctx)  # frozen since BASE+10
        # A new person seat appears (loaded state) while frozen; noted at BASE+50.
        with_p4 = ctx.service.current_state().clone()
        with_p4.players["p4"] = PlayerState(player_id="p4", faction="sol")
        with_p4.seating_order = [*with_p4.seating_order, "p4"]
        ctx.service.replace_state(with_p4, label="initial")
        clock[0] = BASE + 50
        await ctx.seat_takeover.settle_async(ctx)
        assert ctx.seat_takeover.disconnected_at("p4") == BASE + 50
        clock[0] = BASE + 100
        await _stub_connect(ctx, "p1")
        await ctx.seat_takeover.settle_async(ctx)  # resume: shift applied once, correctly
        assert ctx.seat_takeover.disconnected_at("p2") == BASE + 90
        assert ctx.seat_takeover.disconnected_at("p4") == BASE + 100

    asyncio.run(scenario())


def test_reset_on_new_game_and_on_load(
    registry: StaticDataRegistry, tmp_path: Any
) -> None:
    clock = [BASE]

    async def scenario() -> None:
        _app, ctx = _runner_ctx(registry, clock, _state("p1", "p2"), bots=False)
        await _stub_connect(ctx, "p1")
        await ctx.seat_takeover.settle_async(ctx)
        assert ctx.seat_takeover.disconnected_at("p2") == BASE
        ctx.start_new_save(state=_state("p1", "p2"))
        assert ctx.seat_takeover.disconnected_at("p2") is None
        assert ctx.seat_takeover.frozen is False

    asyncio.run(scenario())

    # Load: a saves-backed table, dirty tracker, load its own save file back.
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=_state("p1", "p2"),
        network=True,
        host_token=HOST,
        now=lambda: clock[0],
        saves_dir=tmp_path,
    )
    lctx = _ctx(app)
    lctx.bind_current_context()
    lctx.start_new_save(state=_state("p1", "p2"))
    assert lctx.save_name is not None

    async def dirty() -> None:
        await _stub_connect(lctx, "p1")
        await lctx.seat_takeover.settle_async(lctx)
        assert lctx.seat_takeover.disconnected_at("p2") is not None

    asyncio.run(dirty())
    assert lctx.saves is not None
    lctx.load_state_file(lctx.saves.path(lctx.save_name))
    assert lctx.seat_takeover.disconnected_at("p2") is None
    assert lctx.seat_takeover.frozen is False


def test_host_seat_covered_and_returned(
    ws_client: TestClient, ws_app: FastAPI, clock: list[float]
) -> None:
    tokens = _seats(ws_client)
    ctx = _ctx(ws_app)
    ctx.seats.set_host_seat("p2")
    _p1, p1_sock = _connect_ws(ws_client, tokens["p1"])

    def host_connect() -> Any:
        socket = ws_client.websocket_connect("/ws")  # loopback host identity, seat p2
        entered = socket.__enter__()
        entered.receive_json()
        return socket

    host = host_connect()
    _close_ws(host)
    clock[0] = BASE + 119
    _settle_trigger(ws_client)
    assert not _covered(ctx, "p2")
    clock[0] = BASE + 120
    _settle_trigger(ws_client)
    assert _covered(ctx, "p2")
    host2 = host_connect()  # returned before its first envelope
    assert not _covered(ctx, "p2")
    _close_ws(p1_sock)
    _close_ws(host2)


def test_returned_person_answers_open_window_over_real_socket(
    ws_client: TestClient, ws_app: FastAPI, clock: list[float]
) -> None:
    tokens = _seats(ws_client)
    ctx = _ctx(ws_app)
    _p1, p1_sock = _connect_ws(ws_client, tokens["p1"])
    p2, p2_sock = _connect_ws(ws_client, tokens["p2"])
    back: Any = None
    try:
        _close_ws(p2_sock)
        clock[0] = BASE + 120
        _settle_trigger(ws_client)
        assert _covered(ctx, "p2")

        back, _back_sock = _connect_ws(ws_client, tokens["p2"])
        assert not _covered(ctx, "p2")
        assert ctx.manager.has_player("p2")  # the real socket is live for the POST below

        # A reaction window stands open for the returned person (inserted after the return
        # settle: the synthetic pause's key matches no live window, so a settle commit
        # would close it — a real pause's key matches its window and survives).
        opened = ctx.service.current_state().clone()
        opened.reaction_pause = ReactionPause(
            key="k9", event="e", moment="m", label="window", opened_at=clock[0],
            eligible=["p1", "p2"],
        )
        ctx.bind_current_context()
        ctx.service.replace_state(opened, label="initial")

        res = ws_client.post(
            "/reaction-pause/pass",
            json={"actor_id": "p2"},
            headers={SEAT_TOKEN_HEADER: tokens["p2"]},
        )
        assert res.status_code == 200, res.text
        assert ctx.manager.has_player("p2")  # and it stayed connected through the answer
        final = ctx.service.current_state()
        assert final.reaction_pause is None or "p2" in final.reaction_pause.passed
    finally:
        for sock in (p1_sock, p2_sock, back):
            with contextlib.suppress(Exception):
                _close_ws(sock)


@pytest.mark.parametrize("tab", ["closed", "still open"])
def test_removed_seat_is_covered_after_the_grace_and_the_old_link_stays_dead(
    registry: StaticDataRegistry, clock: list[float], tab: str
) -> None:
    """RULES 65.10 (T-0932): the seat of a removed player like the seat of a disconnected one."""
    app, ctx = _lobby_client(registry, clock)
    with TestClient(app) as ws_client:
        joined = ws_client.post("/lobby/join", json={"name": "Gone"}, headers=REMOTE)
        assert joined.status_code == 200, joined.text
        member = joined.json()
        ctx.seats.bind({"p2": member["member_id"]})
        tokens = _seats(ws_client)
        p1, _p1_sock = _connect_ws(ws_client, tokens["p1"])
        back = None
        try:
            kicked = ws_client.post(
                f"/lobby/kick/{member['member_id']}", headers={SEAT_TOKEN_HEADER: HOST}
            )
            assert kicked.status_code == 200, kicked.text
            if tab == "still open":  # a socket that slipped in beside the kick
                asyncio.run(_stub_connect(ctx, "p2"))
                assert "p2" in ctx.manager.player_ids()
            _settle_trigger(ws_client)  # god-mode patch: recreates no tokens
            clock[0] = BASE + 119
            _settle_trigger(ws_client)
            assert not _covered(ctx, "p2")
            clock[0] = BASE + 120
            _settle_trigger(ws_client)
            assert _covered(ctx, "p2")
            feed = [entry for *_rest, entry in ctx.service.activity_feed() if entry is not None]
            assert ("seat_covered_by_bot", "p2") in [(e.action, e.actor_id) for e in feed]

            _settle_trigger(ws_client)
            assert _covered(ctx, "p2")  # neither the open tab ...
            with pytest.raises(WebSocketDisconnect):  # ... nor the old link takes it back
                with ws_client.websocket_connect(
                    f"/ws?token={member['token']}", headers=REMOTE
                ) as old:
                    old.receive_json()
            assert _covered(ctx, "p2")

            back, _back_sock = _connect_ws(ws_client, _seats(ws_client)["p2"])
            assert not _covered(ctx, "p2")  # a new link from the host: a person's seat again
        finally:
            for socket in (p1, back):
                if socket is not None:
                    _close_ws(socket)


def test_bot_finishes_the_open_decision_and_window_of_a_removed_player(
    registry: StaticDataRegistry,
) -> None:
    """The person is removed with their home setup undone and, later, a Sabotage window open."""
    clock = [BASE]

    async def scenario() -> None:
        app, ctx = _runner_ctx(registry, clock, GameState())
        runner = cast(BotRunner, app.state.bot_runner)
        people = [{"faction_id": f, "control_type": "HUMAN"} for f in ("sol", "hacan", "letnev")]
        status, raw = await asgi_post(app, "/game/new", {"players": people}, {})
        assert status == 200, raw
        ctx.bind_current_context()
        gone = {pid: ctx.seats.join(pid) for pid in ("p2", "p3")}
        ctx.seats.bind({pid: member.member_id for pid, member in gone.items()})
        ctx.seats.set_host_seat("p1")
        await _stub_connect(ctx, "p1", ctx.seats.seat_tokens(["p1", "p2", "p3"])["p1"])
        await _stub_connect(ctx, "p3", gone["p3"].token)

        ctx.seats.remove(gone["p2"].member_id)
        await ctx.seat_takeover.settle_async(ctx)
        setup = ctx.service.current_state().setup
        assert setup is not None and "p2" not in setup.home_ready  # the open decision
        clock[0] = BASE + 120
        assert await _steps_until_move(runner)
        for _ in range(20):
            await runner.step()
        state = ctx.service.current_state()
        assert _covered(ctx, "p2") and state.setup is not None
        assert "p2" in state.setup.home_ready
        assert not {"p1", "p3"} & set(state.setup.home_ready)  # nobody else's decision

        # p3 is removed too, and a window that asks them is still open when the bot comes.
        ctx.seats.remove(gone["p3"].member_id)
        await ctx.seat_takeover.settle_async(ctx)
        clock[0] = BASE + 239
        staged = ctx.service.current_state().clone()
        staged.setup, staged.phase, staged.active_player_id = None, Phase.ACTION, "p1"
        deck = staged.decks.action_card_deck
        deck.remove("spy")  # it lies on the table now, and p2 has the card it takes
        staged.players["p2"].private.action_cards.append(deck.pop())
        staged.held_play = HeldPlay(
            player_id="p1",
            card_id="spy",
            params={"player": "p2"},
            opened_at=clock[0],
            eligible=["p3"],
            closes_after=15.0,
        )
        ctx.service.replace_state(staged, label="initial")
        clock[0] = BASE + 240
        await ctx.seat_takeover.settle_async(ctx)
        held = ctx.service.current_state().held_play
        assert _covered(ctx, "p3") and held is not None
        assert (held.eligible, held.answered) == (["p3"], [])  # the cover itself answers nothing
        assert await _steps_until_move(runner, tries=5)
        held = ctx.service.current_state().held_play
        assert held is None or "p3" in held.answered

    asyncio.run(scenario())


def test_host_in_test_mode_keeps_their_own_seat(
    registry: StaticDataRegistry, clock: list[float]
) -> None:
    """LAN, "Test: play for everyone": the host is there, a bot must not play their seat."""
    app, ctx = _lobby_client(registry, clock)
    with TestClient(app) as ws_client:
        member = ws_client.post("/lobby/join", json={"name": "Guest"}, headers=REMOTE).json()
        ctx.seats.bind({"p1": "host", "p2": member["member_id"]})
        guest, _sock = _connect_ws(ws_client, member["token"])
        host = ws_client.websocket_connect("/ws")
        host.__enter__().receive_json()
        try:
            res = ws_client.post("/network/host-seat", json={"player_id": None})
            assert res.status_code == 200, res.text
            for now in (0, 500):
                clock[0] = BASE + now
                assert ws_client.post("/god-mode/patch", json={"rng_seed": 7}).status_code == 200
            assert not _covered(ctx, "p1")
            assert _covered(ctx, "p3")  # a person's seat nobody has taken
            _close_ws(host)
            for now in (500, 620):  # the host is gone: the seat like anybody's
                clock[0] = BASE + now
                assert ws_client.post("/god-mode/patch", json={"rng_seed": 7}).status_code == 200
            assert _covered(ctx, "p1")
        finally:
            with contextlib.suppress(Exception):
                _close_ws(host)
            _close_ws(guest)


def test_removed_seat_waits_while_nobody_is_connected(
    registry: StaticDataRegistry, clock: list[float]
) -> None:
    """The last person is removed: their open tab is nobody, so the whole game stands still."""
    app, ctx = _lobby_client(registry, clock)
    with TestClient(app) as ws_client:
        member = ws_client.post("/lobby/join", json={"name": "Gone"}, headers=REMOTE).json()
        ctx.seats.bind({"p2": member["member_id"]})
        _seats(ws_client)
        ctx.seats.kick(member["member_id"])
        asyncio.run(ctx.manager.revalidate_if_stale())
        asyncio.run(_stub_connect(ctx, "p2"))
        _settle_trigger(ws_client)
        clock[0] = BASE + 500
        _settle_trigger(ws_client)
        assert not _covered(ctx, "p2")
        assert ctx.seat_takeover.frozen
        assert ctx.seat_takeover.bot_must_wait(ctx, ctx.service.current_state())


def test_freeze_refusal_stops_at_first_candidate_and_never_sticks(
    registry: StaticDataRegistry,
) -> None:
    """Closing list: the 423 itself says frozen — no second candidate, no stuck mark,
    even when the person is back before the runner could ask again."""
    clock = [BASE]

    async def scenario() -> None:
        from src.engine.actions import EngineContext
        from src.engine.legal import legal_actions
        from src.engine.observation import observe

        app, ctx = _runner_ctx(registry, clock, _state("p1", "p2", "p3"))
        runner = cast(BotRunner, app.state.bot_runner)
        status, raw = await asgi_post(
            app,
            "/game/new",
            {
                "players": [
                    {"faction_id": "sol", "control_type": "HUMAN"},
                    {"faction_id": "hacan", "control_type": "HUMAN"},
                    {"faction_id": "letnev", "control_type": "BOT", "difficulty": "EASY"},
                ]
            },
            {},
        )
        assert status == 200, raw
        staged = ctx.service.current_state().clone()
        staged.setup = None
        staged.phase = Phase.ACTION
        staged.active_player_id = "p3"
        ctx.bind_current_context()
        ctx.service.replace_state(staged, label="initial")

        ectx = EngineContext(registry=ctx.registry, grid=ctx.current_grid, now=clock[0])
        legal = legal_actions(observe(staged, ectx, "p3"), ectx)
        assert len(legal) >= 2  # the decision has at least two candidates to fall back on

        sock = await _stub_connect(ctx, "p1")
        # Fixed decision result (no wall clock): the executor always answers with legal[1]
        # first, legal[0] second — a deadline miss in the real algorithm used to swap the
        # first attempt between the fallback default and the greedy choice (flaky under
        # load). step(), _post and the middleware 423 stay real; only the decision is fixed.
        from src.engine.compute import DecisionResult

        class FixedExecutor:
            registry: Any = None

            async def run_async(self, request: Any) -> DecisionResult:
                return DecisionResult(order=(1, 0), algorithm="fixed-stub")

        cast(Any, runner).executor = FixedExecutor()
        orig_post = runner._post
        attempted: list[Any] = []

        async def freezing_post(action: Any, seq: int | None) -> str:
            attempted.append(action)
            ctx.manager.disconnect(cast(Any, sock))  # last human leaves mid-move
            await ctx.seat_takeover.settle_async(ctx)
            outcome = await orig_post(action, seq)  # refused frozen by the middleware (423)
            await _stub_connect(ctx, "p1")  # ...and back BEFORE the runner looks again
            await ctx.seat_takeover.settle_async(ctx)
            return outcome

        cast(Any, runner)._post = freezing_post
        try:
            assert await runner.step() is False
        finally:
            cast(Any, runner)._post = orig_post
        assert len(attempted) == 1  # only the first candidate was posted, never the second
        assert runner._stuck == set()
        seq = ctx.service.current_seq()
        assert runner._idle_seq != seq

        posted: list[Any] = []

        async def recording_post(action: Any, s: int | None) -> str:
            posted.append(action)
            return await orig_post(action, s)

        cast(Any, runner)._post = recording_post
        try:
            assert await runner.step() is True
        finally:
            cast(Any, runner)._post = orig_post
        assert posted and posted[0] == attempted[0]  # the FIRST choice, recomputed unchanged

    asyncio.run(scenario())


def test_revalidate_drops_all_revoked_before_any_close_completes() -> None:
    """Closing A: phase 1 resolves and unregisters EVERYONE before the first close awaits —
    a hanging close cannot leave a revoked socket trusted under a cleared flag."""
    from src.api.connection_manager import ConnectionManager

    async def scenario() -> None:
        release = asyncio.Event()

        class HangingSocket:
            closed = False

            async def accept(self) -> None:
                pass

            async def close(self, code: int = 1000) -> None:
                await release.wait()
                self.closed = True

        class RecordingSocket:
            closed = False

            async def accept(self) -> None:
                pass

            async def close(self, code: int = 1000) -> None:
                self.closed = True

        manager = ConnectionManager()
        manager.set_resolver(lambda token, local=False: None)  # both links revoked
        hanging = HangingSocket()
        recording = RecordingSocket()
        await manager.connect(
            cast(Any, hanging), Identity(network=True, player_id="p1"), token="t1"
        )
        await manager.connect(
            cast(Any, recording), Identity(network=True, player_id="p2"), token="t2"
        )
        manager.mark_stale()
        task = asyncio.create_task(manager.revalidate())
        for _ in range(100):
            await asyncio.sleep(0)
            if manager.connection_count == 0:
                break
        assert manager.player_ids() == frozenset()  # neither revoked socket counts anymore
        assert not task.done()  # ...while the first close is still hanging
        release.set()
        await task
        assert hanging.closed and recording.closed  # the failing/hanging close stopped nobody

    asyncio.run(scenario())


def test_loaded_covered_seat_not_returned_by_stale_socket(
    ws_client: TestClient,
    ws_app: FastAPI,
    clock: list[float],
    registry: StaticDataRegistry,
    tmp_path: Any,
) -> None:
    """Closing A (reviewer's case): the host loads a save where p2 is covered under a
    DIFFERENT token while p2's old socket is still live; a settle runs before anybody
    revalidated — no seat-returned, the seat stays covered."""
    covered_state = bot_seat.cover_seat(_state("p1", "p2", "p3"), "p2")
    app2 = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=_state("p1", "p2", "p3"),
        network=True,
        host_token=HOST,
        now=lambda: clock[0],
        saves_dir=tmp_path,
    )
    ctx2 = _ctx(app2)
    ctx2.bind_current_context()
    other_tokens = ctx2.seats.seat_tokens(["p1", "p2", "p3"])
    ctx2.start_new_save(state=covered_state)
    assert ctx2.save_name is not None and ctx2.saves is not None
    save_path = ctx2.saves.path(ctx2.save_name)

    tokens = _seats(ws_client)
    assert other_tokens["p2"] != tokens["p2"]  # the save really carries another link for p2
    ctx = _ctx(ws_app)
    _p1, p1_sock = _connect_ws(ws_client, tokens["p1"])
    _p2, p2_sock = _connect_ws(ws_client, tokens["p2"])
    try:
        ctx.load_state_file(save_path)  # host loads the covered save; sockets now stale
        assert _covered(ctx, "p2")
        _settle_trigger(ws_client)  # settles before anybody revalidated the sockets
        assert _covered(ctx, "p2")  # NOT returned by the stale socket
        labels = [label for _seq, label, _cur in ctx.service.history_entries()]
        assert "seat-returned:p2" not in labels
    finally:
        for sock in (p1_sock, p2_sock):
            with contextlib.suppress(Exception):
                _close_ws(sock)


def test_bot_must_wait_when_the_only_humans_token_rotated_unrevalidated(
    registry: StaticDataRegistry,
) -> None:
    """Closing A(2): presence never trusts a stale identity, even with no revalidation yet."""
    clock = [BASE]

    async def scenario() -> None:
        _app, ctx = _runner_ctx(registry, clock, _state("p1", "p2"), bots=False)
        tokens = ctx.seats.seat_tokens(["p1", "p2"])
        socket = _StubSocket()
        await ctx.manager.connect(
            cast(Any, socket),
            Identity(network=True, player_id="p1"),
            token=tokens["p1"],
            local=False,
        )
        state = ctx.service.current_state()
        assert ctx.seat_takeover.bot_must_wait(ctx, state) is False
        ctx.seats.rotate("p1")  # marks the manager stale; nobody revalidates
        assert ctx.manager.is_stale is True
        assert ctx.seat_takeover.bot_must_wait(ctx, state) is True
        assert ctx.manager.is_stale is True  # the read itself cleared nothing

    asyncio.run(scenario())


def test_revoked_socket_waiting_for_the_lock_gets_no_envelope(
    ws_client: TestClient, ws_app: FastAPI, clock: list[float]
) -> None:
    """Closing A(1): rotation lands while the connecting socket waits for the game lock —
    the old link gets only 4401 (no envelope) and the covered seat is not returned."""
    tokens = _seats(ws_client)
    ctx = _ctx(ws_app)
    _p1, p1_sock = _connect_ws(ws_client, tokens["p1"])
    p2_sock_owner, p2_sock = _connect_ws(ws_client, tokens["p2"])
    _close_ws(p2_sock_owner)
    clock[0] = BASE + 120
    _settle_trigger(ws_client)
    assert _covered(ctx, "p2")

    portal = cast(Any, ws_client).portal
    held = False

    async def _acquire() -> None:
        await ctx.game_lock.acquire()

    async def _release() -> None:
        ctx.game_lock.release()

    outcome: dict[str, object] = {}

    def connect_old_link() -> None:
        try:
            with ws_client.websocket_connect(f"/ws?token={tokens['p2']}") as ws:
                outcome["first"] = ws.receive_json()
        except WebSocketDisconnect as exc:
            outcome["code"] = exc.code
        except Exception as exc:  # noqa: BLE001 - recorded for the assert below
            outcome["error"] = repr(exc)

    thread = threading.Thread(target=connect_old_link, daemon=True)
    try:
        portal.call(_acquire)
        held = True
        thread.start()
        deadline = time.monotonic() + 10
        while ctx.manager.connection_count < 2 and time.monotonic() < deadline:
            time.sleep(0.01)  # the socket registered, now parked on the game lock
        assert ctx.manager.connection_count >= 2
        ctx.seats.rotate("p2")  # revoked while its settle waits for the lock
        portal.call(_release)
        held = False
        thread.join(timeout=10)
        assert not thread.is_alive()
        assert outcome.get("code") == 4401
        assert "first" not in outcome  # no envelope of the old seat reached the revoked link
        assert _covered(ctx, "p2")  # and the covered seat was not returned by it
    finally:
        if held:
            with contextlib.suppress(Exception):
                portal.call(_release)
        thread.join(timeout=5)
        with contextlib.suppress(Exception):
            _close_ws(p1_sock)


# --- the speaker's reveal of the public objective (T-0944) -------------------------------------


@pytest.mark.parametrize("covered", [False, True])
def test_a_bot_in_the_speakers_seat_reveals_after_a_moment(
    registry: StaticDataRegistry, covered: bool
) -> None:
    """A bot speaker, and one that covers an absent speaker in the middle, turns the card itself;
    the table sees it face down for two ordinary bot pauses."""
    from tests import test_status_phase as status_t

    state = status_t._waiting(registry)
    for player, faction in zip(state.players.values(), ("sol", "hacan", "letnev"), strict=True):
        player.faction = faction
    if not covered:
        state.players["p2"].control_type = ControlType.BOT
    hidden = state.objectives.stage1_deck[0]
    waits: list[float] = []

    async def scenario() -> GameState:
        app, ctx = _runner_ctx(registry, [BASE], state)
        runner = cast(BotRunner, app.state.bot_runner)
        runner.config = runner.config.model_copy(update={"move_delay_s": 1.0})

        async def fake_sleep(seconds: float) -> None:
            assert hidden not in ctx.service.current_state().objectives.revealed
            waits.append(seconds)

        runner._sleep = fake_sleep
        await _stub_connect(ctx, "p1")
        if covered:
            await _stub_connect(ctx, "p3")
            assert await runner.step() is False  # the person at the table decides themselves
            staged = bot_seat.cover_seat(ctx.service.current_state(), "p2")
            ctx.service.replace_state(staged, label="initial")
        assert await _steps_until_move(runner)
        return ctx.service.current_state()

    after = asyncio.run(scenario())
    assert after.objectives.revealed[-1] == hidden
    assert after.status is not None and after.status.step == "REDISTRIBUTE"
    assert waits == [2.0]
