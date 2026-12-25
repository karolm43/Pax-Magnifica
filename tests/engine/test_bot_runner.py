"""Wyzwalacz bota (B3): boty grają same przez prawdziwe API.

Runner wysyła ruch bota tym samym żądaniem HTTP co klient człowieka (wewnętrzne ASGI), więc
test sprawdza całą ścieżkę: obserwacja → ``legal_actions`` → algorytm → trasa → commit.
Algorytm może też złożyć ruch, którego generator nie wystawił (``DecisionResult.actions``);
taki ruch idzie tą samą trasą HTTP.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.__main__ import build_parser, build_server_app
from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.api.bot_http import request_for
from src.api.bot_runner import (
    EXPECTED_SEQ_HEADER,
    BotChoiceError,
    BotOverride,
    BotRunner,
    asgi_post,
    bot_ids,
    bot_override_from_cli,
)
from src.api.seats import BOT, SeatRegistry, current_author
from src.core.actor import awaiting
from src.core.event_store import EventStore
from src.core.game_state import (
    ControlType,
    GameState,
    HeldPlay,
    Phase,
    PlayerState,
    ReactionPause,
    StatusPhaseState,
    StatusStep,
)
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine import actions_tactical as act_t
from src.engine import algorithms, compute
from src.engine.actions import Action, EngineContext
from src.engine.legal import legal_actions
from src.engine.legal_social import may_pass
from src.engine.observation import Observation, observe
from tests.engine.test_passive_games import FOUR, SIX

_WAIT_SECONDS = 60.0


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


# --- composed moves through the runner -------------------------------------------------------


@compute.register_algorithm("test-compose-redistribute")
def _compose_redistribute(
    request: compute.DecisionRequest, context: compute.DecisionContext
) -> compute.DecisionResult:
    """Composes a command-token split the generator does not list (one token to tactics)."""
    pid = request.observation.player_id
    view = request.observation.view
    player = view.players[pid]
    gained = view.status.unassigned_cc.get(pid, 0) if view.status is not None else 0
    if player.strategic_cc < 1:
        return compute.DecisionResult(
            order=tuple(range(len(request.legal))),
            algorithm=request.algorithm,
            state_seq=request.state_seq,
        )
    action = act.StatusRedistribute(
        player_id=pid,
        tactical=player.tactical_cc + gained + 1,
        fleet=player.fleet_cc,
        strategic=player.strategic_cc - 1,
    )
    return compute.DecisionResult(
        order=(),
        algorithm=request.algorithm,
        state_seq=request.state_seq,
        actions=(action,),
        iterations=1,
    )


def test_runner_sends_a_composed_move_over_http(registry: StaticDataRegistry) -> None:
    clock = [1_000_000.0]
    app, runner = _bot_app(registry, clock)

    async def scenario() -> tuple[bool, str, int, int]:
        await _new_game(app, FOUR, ["BOT"] * len(FOUR))
        for _ in range(20):  # bots finish the setup themselves (secret, Custodians, reveal)
            if _state(app).setup is None:
                break
            assert await runner.step()
        state = _state(app).clone()
        pid = state.seating_order[0]
        state.phase = Phase.STATUS
        state.active_player_id = None
        state.status = StatusPhaseState(step=StatusStep.REDISTRIBUTE)
        app.state.ctx.service.replace_state(state, label="test status redistribute")
        before = _state(app).players[pid]
        runner.config = runner.config.model_copy(
            update={"algorithm_by_difficulty": {"EASY": "test-compose-redistribute"}}
        )
        return await runner.step(), pid, before.tactical_cc, before.strategic_cc

    moved, pid, tactical, strategic = asyncio.run(scenario())
    state = _state(app)

    assert moved
    assert state.status is not None and pid in state.status.done
    # The composed split won over the generator's default (unchanged pools).
    assert state.players[pid].tactical_cc == tactical + 1
    assert state.players[pid].strategic_cc == strategic - 1


@compute.register_algorithm("test-memory-store")
def _memory_store(
    request: compute.DecisionRequest, context: compute.DecisionContext
) -> compute.DecisionResult:
    """Returns a sentinel memory + reason; ``mode=illegal-first`` composes a bogus move first."""
    order = tuple(range(len(request.legal)))
    if str(request.params.get("mode", "ok")) == "illegal-first" and request.legal:
        source = request.legal[0]
        broken = source
        for name in type(source).model_fields:
            if name in ("player_id", "kind"):
                continue
            value = getattr(source, name)
            if isinstance(value, bool):
                continue
            if isinstance(value, int):
                broken = source.model_copy(update={name: 999})
                break
            if isinstance(value, str):
                broken = source.model_copy(update={name: "__bogus__"})
                break
        return compute.DecisionResult(
            order=order,
            algorithm=request.algorithm,
            state_seq=request.state_seq,
            actions=(broken,) if broken is not source else (),
            memory="MEMORY_SENTINEL_XYZ",
            reason="test memory reason",
        )
    return compute.DecisionResult(
        order=order,
        algorithm=request.algorithm,
        state_seq=request.state_seq,
        memory="MEMORY_SENTINEL_XYZ",
        reason="test memory reason",
    )


# --- tożsamość runnera w grze sieciowej ------------------------------------------------------


def test_bot_token_resolves_to_bot_identity_only_in_memory() -> None:
    seats = SeatRegistry(network=True, now=time.time)
    assert seats.resolve(seats.bot_token) is BOT
    assert seats.bot_token not in seats.to_json()


# --- runner ---------------------------------------------------------------------------------


def _bot_app(registry: StaticDataRegistry, clock: list[float]) -> tuple[FastAPI, BotRunner]:
    # The shipped file runs bots in worker processes; a test that steps the runner itself
    # chooses ``inline`` explicitly, so it never starts a process pool and stays fast.
    config = registry.engine_config.bot.model_copy(update={"executor": "inline"})
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        now=lambda: clock[0],
        bots=True,
        bot_config=config,
    )
    runner: BotRunner = app.state.bot_runner
    runner.config = runner.config.model_copy(
        update={"move_delay_s": 0.0, "combat_round_gap_s": 0.0}
    )
    return app, runner


async def _new_game(app: FastAPI, factions: list[str], controls: list[str]) -> None:
    players = [
        {"faction_id": f, "control_type": c} | ({"difficulty": "EASY"} if c == "BOT" else {})
        for f, c in zip(factions, controls, strict=True)
    ]
    status, raw = await asgi_post(app, "/game/new", {"players": players}, {})
    assert status == 200, raw
    status, raw = await asgi_post(app, "/god-mode/patch", {"rng_seed": 7}, {})
    assert status == 200, raw


def _state(app: FastAPI) -> GameState:
    return app.state.ctx.service.current_state()  # type: ignore[no-any-return]


async def _play(app: FastAPI, runner: BotRunner, clock: list[float], until_round: int) -> str:
    """Kroki runnera do rundy ``until_round``; zwraca powód zatrzymania."""
    for _ in range(3000):
        state = _state(app)
        if state.round_number >= until_round or state.winner_id is not None:
            return "done"
        if not await runner.step():
            if state.reaction_pause is not None or state.held_play is not None:
                clock[0] += _WAIT_SECONDS  # okno o stałej długości: mija czas serwera
                continue
            return f"idle: awaiting {awaiting(state)}"
    return _max_steps_reason(app)


# Measured 265.06s at -n4 --durations=0; timeout ~2.5x (T-0700 A3).
@pytest.mark.timeout(675)
def test_bots_play_full_rounds_by_themselves(registry: StaticDataRegistry) -> None:
    clock = [1_000_000.0]
    app, runner = _bot_app(registry, clock)

    async def scenario() -> str:
        await _new_game(app, SIX, ["BOT"] * len(SIX))
        return await _play(app, runner, clock, until_round=3)

    assert asyncio.run(scenario()) == "done"
    assert runner.moves > 0
    labels = [label for _seq, label, _cur in app.state.ctx.service.history_entries()]
    # Ruch bota = ta sama trasa co człowieka: etykiety routerów, nie „bot:*”.
    assert not any(label.startswith("bot:") for label in labels)


def test_bots_wait_for_the_human(registry: StaticDataRegistry) -> None:
    clock = [1_000_000.0]
    app, runner = _bot_app(registry, clock)

    async def scenario() -> str:
        await _new_game(app, FOUR, ["HUMAN", "BOT", "BOT", "BOT"])
        return await _play(app, runner, clock, until_round=3)

    reason = asyncio.run(scenario())
    assert reason.startswith("idle"), reason
    state = _state(app)
    humans = {pid for pid, p in state.players.items() if p.control_type is ControlType.HUMAN}
    assert {pid for pid, _ in awaiting(state)} & humans, reason


def test_idle_runner_does_not_rescan_an_unchanged_state(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two ticks without a state change run the legal scan once; a new seq or a timed
    window rescans (RULES.md 65.7)."""
    clock = [1_000_000.0]
    idle_state = GameState(
        round_number=2,
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p2",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", faction="sol", color="blue"),
            "p2": PlayerState(
                player_id="p2",
                faction="arborec",
                color="red",
                control_type=ControlType.BOT,
                difficulty="EASY",
            ),
            "p3": PlayerState(
                player_id="p3",
                faction="sol",
                color="green",
                control_type=ControlType.BOT,
                difficulty="EASY",
            ),
        },
    )
    config = registry.engine_config.bot.model_copy(
        update={"executor": "inline", "move_delay_s": 0.0, "combat_round_gap_s": 0.0}
    )
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=idle_state,
        now=lambda: clock[0],
        bots=True,
        bot_config=config,
    )
    runner: BotRunner = app.state.bot_runner
    scanned: list[str] = []
    real_legal = legal_actions

    def counting_legal(obs: Observation, ctx: EngineContext) -> list[Action]:
        scanned.append(obs.player_id)
        return real_legal(obs, ctx)

    monkeypatch.setattr("src.api.bot_runner.legal_actions", counting_legal)

    async def scenario() -> None:
        service = app.state.ctx.service
        seq = service.current_seq()
        assert await runner.step() is False
        assert scanned == ["p2", "p3"]  # both bots, no legal action
        scanned.clear()
        assert await runner.step() is False
        assert scanned == []  # same seq, no window: the scan is skipped

        # A broadcast clears the idle skip and the seq-keyed stuck/stall memory (a new game or
        # loaded save restarts its seq numbers).
        runner._stuck.add((seq, "p2"))
        runner._stalled_seq = seq
        runner.notify()
        assert runner._stuck == set()
        assert runner._stalled_seq is None
        scanned.clear()
        assert await runner.step() is False
        assert scanned == ["p2", "p3"]
        scanned.clear()
        assert await runner.step() is False
        assert scanned == []

        # A human commit moves the seq on: the next tick scans again.
        assert await _human_step(app)
        assert service.current_seq() != seq
        scanned.clear()
        await runner.step()
        assert scanned

        # An open reaction pause on the same seq always rescans (the release can fall due).
        paused = service.current_state().clone()
        paused.reaction_pause = ReactionPause(
            key="k",
            event="strategic_action",
            moment="when",
            label="a strategic action is announced",
            opened_at=clock[0],
            eligible=["p1"],
        )
        service.replace_state(paused, label="test reaction pause", settle=False)
        paused_seq = service.current_seq()
        scanned.clear()
        assert await runner.step() is False
        assert scanned == ["p2", "p3"]
        assert service.current_seq() == paused_seq
        scanned.clear()
        assert await runner.step() is False
        assert scanned == ["p2", "p3"]
        assert service.current_seq() == paused_seq

        # Solo (one human seat): the window has no time limit and waits for the person, however
        # much clock passes (54.11) - the scan posts no release. The person's own Pass closes it.
        clock[0] += 60.0
        scanned.clear()
        assert await runner.step() is False
        assert service.current_state().reaction_pause is not None
        from src.core import reaction_pause as _rp

        service.replace_state(
            _rp.pass_pause(service.current_state(), "p1"),
            label="test reaction pause pass", settle=False,
        )
        assert service.current_state().reaction_pause is None

        # An open hold-play window rescans on the same seq for the same reason.
        held = service.current_state().clone()
        held.reaction_pause = None
        held.held_play = HeldPlay(
            player_id="p2", card_id="c", opened_at=clock[0], eligible=["p1"],
        )  # the person asked is the human: solo, the window waits for them (54.11)
        service.replace_state(held, label="test hold play", settle=False)
        held_seq = service.current_seq()
        scanned.clear()
        assert await runner.step() is False
        assert scanned == ["p2", "p3"]
        assert service.current_seq() == held_seq
        scanned.clear()
        assert await runner.step() is False
        assert scanned == ["p2", "p3"]
        assert service.current_seq() == held_seq

    asyncio.run(scenario())
    runner.executor.close()


def test_still_open_release_probe_is_no_move_and_next_bot_is_asked(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Network window, two autonomous bots already answered: past the 3 s floor their release
    probes are offered, but the secret moment (10 s) has not come - the server answers
    ``released: false``. That is no move: the scan asks the NEXT bot in the same tick, marks
    nobody stuck, and asks again later until the window closes (54.11, R65.7)."""
    clock = [1_000_000.0]
    app, runner = _bot_app(registry, clock)
    scanned: list[str] = []
    real_legal = legal_actions

    def counting_legal(obs: Observation, ctx: EngineContext) -> list[Action]:
        scanned.append(obs.player_id)
        return real_legal(obs, ctx)

    monkeypatch.setattr("src.api.bot_runner.legal_actions", counting_legal)

    async def scenario() -> None:
        service = app.state.ctx.service
        state = GameState(
            round_number=2,
            phase=Phase.ACTION,
            active_player_id="p1",
            speaker_id="p2",
            seating_order=["p1", "p2", "p3", "p4"],
            players={
                "p1": PlayerState(player_id="p1", faction="sol", color="blue"),
                "p2": PlayerState(player_id="p2", faction="letnev", color="red"),
                "p3": PlayerState(
                    player_id="p3", faction="hacan", color="green",
                    control_type=ControlType.BOT, bot_autonomy=True,
                ),
                "p4": PlayerState(
                    player_id="p4", faction="jolnar", color="yellow",
                    control_type=ControlType.BOT, bot_autonomy=True,
                ),
            },
        )
        state.reaction_pause = ReactionPause(
            key="k",
            event="strategic_action",
            moment="when",
            label="a strategic action is announced",
            opened_at=clock[0],
            eligible=["p3", "p4"],
            passed=["p3", "p4"],
            answered=["p3", "p4"],
            closes_after=10.0,
        )
        service.replace_state(state, label="test network pause", settle=False)
        seq = service.current_seq()
        clock[0] += 4.0  # past the 3 s floor, before the 10 s moment
        scanned.clear()
        assert await runner.step() is False  # still open: nothing changed, no move counted
        assert scanned == ["p3", "p4"]  # the later bot got its turn in the same scan
        assert (seq, "p3") not in runner._stuck and (seq, "p4") not in runner._stuck
        assert service.current_state().reaction_pause is not None

        clock[0] += 7.0  # past the moment: the next scan posts the release, window closes
        assert await runner.step() is True
        assert service.current_state().reaction_pause is None

    asyncio.run(scenario())
    runner.executor.close()


def test_runner_wakes_on_commit_inside_server(registry: StaticDataRegistry) -> None:
    """Pętla w lifespan serwera: po utworzeniu gry boty same przechodzą setup i fazę strategii."""
    clock = [1_000_000.0]
    app, runner = _bot_app(registry, clock)
    runner.tick_s = 0.05
    players = [{"faction_id": f, "control_type": "BOT", "difficulty": "EASY"} for f in FOUR]
    with TestClient(app) as client:
        assert client.post("/game/new", json={"players": players}).status_code == 200
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and runner.moves < 10:
            time.sleep(0.05)
    assert runner.moves >= 10


# --- stale expected-seq guard (RULES.md 65.7) -------------------------------------------------


def test_post_with_stale_expected_seq_is_refused(registry: StaticDataRegistry) -> None:
    clock = [1_000_000.0]
    app, _ = _bot_app(registry, clock)

    async def scenario() -> None:
        await _new_game(app, FOUR, ["BOT"] * len(FOUR))
        service = app.state.ctx.service
        seq = service.current_seq()
        assert seq is not None
        history_before = service.history_entries()

        stale_status, _ = await asgi_post(
            app, "/god-mode/patch", {"rng_seed": 11}, {EXPECTED_SEQ_HEADER: str(seq - 1)}
        )
        assert stale_status == 409
        assert service.history_entries() == history_before

        fresh_status, raw = await asgi_post(
            app, "/god-mode/patch", {"rng_seed": 11}, {EXPECTED_SEQ_HEADER: str(seq)}
        )
        assert fresh_status == 200, raw
        assert service.current_seq() != seq

    asyncio.run(scenario())


def test_bot_move_waiting_for_the_lock_is_dropped_after_a_human_commit(
    registry: StaticDataRegistry,
) -> None:
    clock = [1_000_000.0]
    app, runner = _bot_app(registry, clock)
    assert runner.executor.mode == "inline"

    async def scenario() -> None:
        await _new_game(app, FOUR, ["BOT"] * len(FOUR))
        service = app.state.ctx.service
        lock = app.state.ctx.game_lock
        seq = service.current_seq()
        assert seq is not None

        await lock.acquire()
        try:
            task = asyncio.create_task(runner.step())
            for _ in range(50):
                await asyncio.sleep(0)
                if task.done():
                    break
            assert not task.done(), "step() did not reach the game lock"
            # A human commit while the bot's POST waits for the lock moves the state on.
            service.undo()
            undone = service.current_seq()
            assert undone != seq
            history_before = service.history_entries()
        finally:
            lock.release()

        assert await task is True
        assert service.current_seq() == undone
        assert service.history_entries() == history_before

    asyncio.run(scenario())


# --- pacing of combat rounds ------------------------------------------------------------------


def test_bot_combat_rounds_are_paced_so_they_never_merge(registry: StaticDataRegistry) -> None:
    """A bot's roll of a NEW combat round waits ``combat_round_gap_s`` after the previous round;
    the other side of the same round rolls at once (the battle window shows rounds one by one)."""
    from src.core.game_state import ActiveCombat

    clock = [1_000_000.0]
    app, runner = _bot_app(registry, clock)
    runner.config = runner.config.model_copy(update={"combat_round_gap_s": 4.0})
    now = [100.0]
    waits: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)
        now[0] += seconds

    runner._sleep = fake_sleep
    runner._clock = lambda: now[0]
    state = _state(app).model_copy(deep=True)
    state.active_combat = ActiveCombat(kind="space", position="0a", attacker="p1", defender="p2")
    state.active_combat.log = [{"round": 1}]
    roll_p1 = act_t.BattleRoll(player_id="p1")
    roll_p2 = act_t.BattleRoll(player_id="p2")

    async def scenario() -> None:
        await runner._pace_combat_roll(state, roll_p1)  # first roll of the combat: no wait
        now[0] += 0.5
        await runner._pace_combat_roll(state, roll_p2)  # same round, other side: no wait
        assert waits == []
        assert state.active_combat is not None
        state.active_combat.round = 2
        now[0] += 1.0
        await runner._pace_combat_roll(state, roll_p1)  # next round: waits out the gap
        assert waits == [pytest.approx(2.5)]  # 4 s after the round's FIRST roll
        await runner._pace_combat_roll(state, act_t.BattleClose(player_id="p1"))  # not a roll
        assert len(waits) == 1

    asyncio.run(scenario())


# --- command line: one algorithm for every bot seat (T-0018) -----------------------------------
#
# ``uv run python -m src.api --bot greedy`` plays every bot seat with that algorithm in a worker
# process, without editing ``assets/config/engine_config.json``. The overlay is an in-memory
# ``BotConfig``: every difficulty, the CLI parameters merged over the file's ones, ``process``
# mode (an inline algorithm would freeze the server while it thinks).


@pytest.fixture
def override_registry() -> StaticDataRegistry:
    """A registry of its own: ``create_app`` with an override patches its engine config."""
    return StaticDataRegistry()


def _override_app(
    registry: StaticDataRegistry,
    clock: list[float],
    bot: str,
    *,
    autonomy: bool | None = None,
) -> tuple[FastAPI, BotRunner]:
    """An app whose bots play ``bot`` (the ``--bot`` flag) with instant, generous decisions."""
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        now=lambda: clock[0],
        bots=True,
        bot_override=bot_override_from_cli(bot, autonomy=autonomy),
    )
    runner: BotRunner = app.state.bot_runner
    runner.config = runner.config.model_copy(
        update={
            "move_delay_s": 0.0,
            "combat_round_gap_s": 0.0,
            # Real worker decisions: a busy CPU (xdist) must not turn one into a fallback.
            "decision_deadline_s": 10.0,
            "key_decision_deadline_s": 20.0,
        }
    )
    return app, runner


def test_override_applies_to_every_difficulty_in_process_mode(
    registry: StaticDataRegistry,
) -> None:
    """``--bot`` replaces the file's choice on EVERY difficulty and forces workers."""
    config = registry.engine_config.bot
    file_params = dict(config.algorithm_params["greedy"])
    override = bot_override_from_cli("greedy:samples=2")

    assert isinstance(override, BotOverride)
    applied = override.apply(config)

    assert applied.default_algorithm == "greedy"
    assert set(applied.algorithm_by_difficulty) == set(config.algorithm_by_difficulty)
    assert set(applied.algorithm_by_difficulty.values()) == {"greedy"}
    assert applied.executor == "process"
    # The parameters are merged OVER the algorithm's configured ones (the file's stay).
    assert applied.algorithm_params["greedy"]["samples"] == 2
    assert (
        applied.algorithm_params["greedy"]["victory_points"]
        == config.algorithm_params["greedy"]["victory_points"]
    )
    assert applied.autonomy == config.autonomy  # the flag did not set it
    # The file's own choice is greedy (user decision 2026-12-04) and the override is a copy:
    # nothing is written back and the file's weights are untouched.
    assert config.default_algorithm == "greedy"
    assert config.algorithm_params["greedy"] == file_params
    assert applied is not config
    assert applied.algorithm_params["greedy"] is not config.algorithm_params["greedy"]


def test_the_override_wins_over_a_file_choice(registry: StaticDataRegistry) -> None:
    """A different ``--bot`` replaces the file's greedy with its algorithm on every difficulty."""
    config = registry.engine_config.bot
    applied = bot_override_from_cli("random").apply(config)

    assert applied.default_algorithm == "random"
    assert set(applied.algorithm_by_difficulty.values()) == {"random"}
    assert config.default_algorithm == "greedy"  # the file is untouched


def test_shipped_config_plays_a_registered_algorithm_in_worker_processes(
    registry: StaticDataRegistry,
) -> None:
    """Every difficulty names a real algorithm; a real algorithm always runs in a worker.

    The shipped choice is ``greedy`` (user decision 2026-12-04, RULES.md 65.8); an inline
    executor would freeze the server for the whole decision, so the file may only use it for
    the trivial ``first`` / ``random`` moves.
    """
    config = registry.engine_config.bot
    registered = compute.algorithm_names()
    difficulties = registry.valid_difficulties()
    chosen = {difficulty: config.algorithm_for(difficulty) for difficulty in difficulties}

    assert config.default_algorithm in registered
    for difficulty, algorithm in chosen.items():
        assert algorithm in registered, difficulty
    assert set(chosen.values()) == {"greedy"}
    if set(chosen.values()) - {"first", "random"}:
        assert config.executor == "process"


def test_unknown_algorithm_lists_registered_and_broken_files(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registered = compute.algorithm_names()
    assert {"first", "greedy", "random"} <= registered

    with pytest.raises(BotChoiceError) as info:
        bot_override_from_cli("greedyy")

    message = str(info.value)
    assert "greedyy" in message
    assert all(name in message for name in sorted(registered))

    # A file that failed to import is named with its real error, not just "unknown".
    monkeypatch.setattr(algorithms, "import_errors", lambda: {"broken": "ImportError: boom"})
    with pytest.raises(BotChoiceError) as broken_name:
        bot_override_from_cli("broken")
    assert "failed to import" in str(broken_name.value)
    assert "ImportError: boom" in str(broken_name.value)

    with pytest.raises(BotChoiceError) as other_name:
        bot_override_from_cli("greedyy")
    assert "Broken algorithm files: broken (ImportError: boom)" in str(other_name.value)

    with pytest.raises(BotChoiceError):  # a label is not part of the single-contestant form
        bot_override_from_cli("fast=greedy")


def test_cli_flags_choose_the_algorithm_and_the_autonomy(tmp_path: Path) -> None:
    """``--bot greedy:samples=2 --bot-autonomy`` reaches the server's runner and new games."""
    args = build_parser().parse_args(
        ["--save", str(tmp_path / "cli.db"), "--bot", "greedy:samples=2", "--bot-autonomy"]
    )

    app = build_server_app(args, public_port=5173)
    runner: BotRunner = app.state.bot_runner
    try:
        assert runner.config.default_algorithm == "greedy"
        assert set(runner.config.algorithm_by_difficulty.values()) == {"greedy"}
        assert runner.config.algorithm_params["greedy"]["samples"] == 2
        assert runner.executor.mode == "process"
        assert runner.config.autonomy is True
        # ONE source: the runner and ``/game/new`` read the same config, whatever the registry.
        assert app.state.ctx.bot_config is runner.config
        assert app.state.registry.engine_config.bot is not runner.config
    finally:
        runner.executor.close()
        app.state.ctx.service.close()


def test_without_an_override_the_engine_config_decides(registry: StaticDataRegistry) -> None:
    before = registry.engine_config.bot

    app = create_app(registry=registry, store=EventStore(":memory:"), bots=True)
    runner: BotRunner = app.state.bot_runner

    assert runner.config is before
    assert app.state.ctx.bot_config is before
    assert registry.engine_config.bot is before
    # The shipped file runs a real algorithm in a worker process (RULES.md 65.8).
    assert before.executor == "process"
    assert runner.executor.mode == before.executor
    runner.executor.close()


def test_override_reaches_the_decision_request(override_registry: StaticDataRegistry) -> None:
    clock = [1_000_000.0]
    app, runner = _override_app(override_registry, clock, "greedy:continuation=0")

    async def scenario() -> compute.DecisionRequest:
        await _new_game(app, FOUR[:3], ["BOT"] * 3)
        state = _state(app)
        ctx = EngineContext(
            registry=app.state.ctx.registry,
            grid=app.state.ctx.current_grid,
            now=clock[0],
        )
        for pid in state.seating_order:  # the speaker picks first: not every seat has a move
            obs = observe(state, ctx, pid)
            legal = legal_actions(obs, ctx)
            if legal:
                return runner._request(state, obs, legal, pid, 0, ctx.grid)
        raise AssertionError("no seat has a candidate")

    try:
        request = asyncio.run(scenario())
    finally:
        runner.executor.close()

    assert request.algorithm == "greedy"
    assert request.params["continuation"] == 0  # the flag wins over the file
    # The request carries the WHOLE merged set: a worker registry (file, or a variant one)
    # cannot lose the command line's weights.
    assert request.params == app.state.ctx.bot_config.algorithm_params["greedy"]
    assert runner.executor.mode == "process"


async def _variant_request(
    app: FastAPI, runner: BotRunner, clock: list[float]
) -> compute.DecisionRequest:
    """Creates a game with one variant module; returns a bot decision request of that game."""
    players = [
        {"faction_id": faction, "control_type": control}
        | ({"difficulty": "EASY"} if control == "BOT" else {})
        for faction, control in zip(FOUR[:3], ["HUMAN", "BOT", "BOT"], strict=True)
    ]
    status, raw = await asgi_post(
        app, "/game/new", {"players": players, "pax": True}, {}
    )
    assert status == 200, raw
    state = _state(app)
    ctx = EngineContext(
        registry=app.state.ctx.registry,
        grid=app.state.ctx.current_grid,
        now=clock[0],
    )
    for pid in state.seating_order:  # the speaker picks first: not every seat has a move
        obs = observe(state, ctx, pid)
        legal = legal_actions(obs, ctx)
        if legal:
            return runner._request(state, obs, legal, pid, 0, ctx.grid)
    raise AssertionError("no seat has a candidate")


def test_variant_game_takes_autonomy_and_weights_from_the_server(
    override_registry: StaticDataRegistry,
) -> None:
    """``--bot-autonomy`` holds in a game with variant modules; their registry reloads the file."""
    clock = [1_000_000.0]
    app, runner = _override_app(override_registry, clock, "greedy", autonomy=True)

    try:
        request = asyncio.run(_variant_request(app, runner, clock))
    finally:
        runner.executor.close()

    ctx = app.state.ctx
    state = _state(app)
    # The game really runs on a PAX registry, which reloads ``engine_config.json`` and knows
    # nothing about the flag (a different object from the server's effective config)...
    assert ctx.registry.content_set == "pax-1.1"
    assert ctx.registry.engine_config.bot is not ctx.bot_config
    # ...but the seats and the runner read the server's ONE effective config.
    assert ctx.bot_config.autonomy is True
    assert runner.config.autonomy is ctx.bot_config.autonomy
    assert runner.config.algorithm_params is ctx.bot_config.algorithm_params
    for pid, player in state.players.items():
        assert player.bot_autonomy is (player.control_type is ControlType.BOT), pid
    # A worker process (its own variant registry) still gets the flag's weights.
    assert request.algorithm == "greedy"
    assert request.params == ctx.bot_config.algorithm_params["greedy"]


def test_variant_game_without_the_flag_follows_the_config_file() -> None:
    registry = StaticDataRegistry()
    file_config = registry.engine_config.bot
    clock = [1_000_000.0]
    app = create_app(
        registry=registry, store=EventStore(":memory:"), bots=True, now=lambda: clock[0]
    )
    runner: BotRunner = app.state.bot_runner

    try:
        asyncio.run(_variant_request(app, runner, clock))
    finally:
        runner.executor.close()

    assert app.state.ctx.bot_config is file_config
    assert app.state.ctx.registry.content_set == "pax-1.1"
    for pid, player in _state(app).players.items():
        wanted = file_config.autonomy and player.control_type is ControlType.BOT
        assert player.bot_autonomy is wanted, pid
    # One source: the runner was built from the same config as the game rules.
    assert runner.config.autonomy == file_config.autonomy
    assert runner.config.algorithm_params is file_config.algorithm_params


# --- per-seat memory (T-0897, R65 65.11) ----------------------------------------------------------


def _memory_app(
    registry: StaticDataRegistry, clock: list[float], mode: str
) -> tuple[FastAPI, BotRunner]:
    app, runner = _bot_app(registry, clock)
    params = {**runner.config.algorithm_params, "test-memory-store": {"mode": mode}}
    runner.config = runner.config.model_copy(
        update={
            "algorithm_by_difficulty": {"EASY": "test-memory-store"},
            "algorithm_params": params,
        }
    )
    return app, runner


def _first_bot_with_a_move(app: FastAPI) -> str:
    state = _state(app)
    ctx = EngineContext(
        registry=app.state.ctx.registry,
        grid=app.state.ctx.current_grid,
        now=app.state.ctx.service.now(),
    )
    for pid in state.seating_order:
        if state.players[pid].control_type is ControlType.BOT and legal_actions(
            observe(state, ctx, pid), ctx
        ):
            return pid
    raise AssertionError("no bot has a move")


def test_runner_stores_memory_only_when_the_wanted_move_was_accepted(
    registry: StaticDataRegistry,
) -> None:
    clock = [1_000_000.0]
    app, runner = _memory_app(registry, clock, "ok")

    async def scenario() -> str:
        await _new_game(app, FOUR, ["BOT"] * len(FOUR))
        pid = _first_bot_with_a_move(app)
        assert await runner.step()
        return pid

    pid = asyncio.run(scenario())
    assert runner._memories[pid] == "MEMORY_SENTINEL_XYZ"

    # The wanted first move is illegal: the NEXT candidate is accepted instead, and the
    # seat's memory must be dropped, not stored (R65 65.11).
    app2, runner2 = _memory_app(registry, clock, "illegal-first")

    async def scenario2() -> str:
        await _new_game(app2, FOUR, ["BOT"] * len(FOUR))
        pid2 = _first_bot_with_a_move(app2)
        assert await runner2.step()
        return pid2

    pid2 = asyncio.run(scenario2())
    assert pid2 not in runner2._memories


def _seeded_memory(
    registry: StaticDataRegistry, clock: list[float]
) -> tuple[FastAPI, BotRunner, str]:
    """A runner whose first bot just stored the sentinel memory; returns (app, runner, pid)."""
    app, runner = _memory_app(registry, clock, "ok")

    async def scenario() -> str:
        await _new_game(app, FOUR, ["BOT"] * len(FOUR))
        pid = _first_bot_with_a_move(app)
        assert await runner.step()
        return pid

    pid = asyncio.run(scenario())
    assert runner._memories[pid] == "MEMORY_SENTINEL_XYZ"
    return app, runner, pid


def test_runner_drops_all_memory_when_a_save_is_loaded(
    registry: StaticDataRegistry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through the real load path: the epoch bumps right after the store swap, before a
    restore step that can fail, so every memory goes even then (never in notify())."""
    clock = [1_000_000.0]
    app, runner, _pid = _seeded_memory(registry, clock)
    ctx = app.state.ctx
    save_path = tmp_path / "loaded.db"
    saved = EventStore(save_path)
    saved.commit(_state(app).clone(), "test: loaded save")
    saved.close()

    epoch_before = ctx.game_epoch

    def failing_restore(_store: EventStore) -> Any:
        raise RuntimeError("restore exploded")

    monkeypatch.setattr(ctx, "_restore_grid", failing_restore)
    with pytest.raises(RuntimeError, match="restore exploded"):
        ctx.load_state_file(save_path)

    assert ctx.game_epoch == epoch_before + 1
    runner._refresh_memories(_state(app))

    assert runner._memories == {}


def test_runner_drops_all_memory_on_a_new_game_without_a_save_directory(
    registry: StaticDataRegistry,
) -> None:
    """No save directory: the store object never changes, so the context's game epoch is
    what drops the memories when /game/new starts another game."""
    clock = [1_000_000.0]
    app, runner, pid = _seeded_memory(registry, clock)
    assert app.state.ctx.saves is None  # the in-memory server: same store for every game
    assert runner._memories[pid] == "MEMORY_SENTINEL_XYZ"

    async def new_game() -> None:
        await _new_game(app, FOUR, ["BOT"] * len(FOUR))

    asyncio.run(new_game())
    runner._refresh_memories(_state(app))

    assert runner._memories == {}


def test_runner_drops_the_memory_of_a_seat_the_person_took_back(
    registry: StaticDataRegistry,
) -> None:
    """A covered seat returned to a person (65.10) loses its bot memory; the other bot
    seats keep theirs — this is the control-type branch, not the new-game one."""
    clock = [1_000_000.0]
    app, runner, pid = _seeded_memory(registry, clock)
    other = next(p for p in bot_ids(_state(app)) if p != pid)
    runner._memories[other] = "MEMORY_SENTINEL_XYZ"
    runner._refresh_memories(_state(app))  # pin the current game key first

    returned = _state(app).clone()
    returned.players[pid].control_type = ControlType.HUMAN
    runner._refresh_memories(returned)

    assert pid not in runner._memories
    assert runner._memories[other] == "MEMORY_SENTINEL_XYZ"


def test_frozen_and_still_open_outcomes_never_store_the_new_memory(
    registry: StaticDataRegistry,
) -> None:
    """423 frozen / still-open are not accepted moves (T-0840): the old memory stands."""
    clock = [1_000_000.0]
    app, runner = _memory_app(registry, clock, "ok")

    async def scenario(outcome: str) -> None:
        await _new_game(app, FOUR, ["BOT"] * len(FOUR))
        bots = bot_ids(_state(app))
        # Pin the (new) game key first, so only the outcome under test touches memories.
        runner._refresh_memories(_state(app))
        for pid in bots:
            runner._memories[pid] = "old-memory"

        async def fake_post(action: Action, seq: int | None) -> str:
            return outcome

        runner._post = fake_post  # type: ignore[method-assign]
        assert await runner.step() is False
        assert runner._memories == {pid: "old-memory" for pid in bots}
        assert runner.moves == 0

    asyncio.run(scenario("frozen"))
    asyncio.run(scenario("still_open"))


def test_planner_gets_the_key_deadline_for_choosing_an_action_greedy_does_not(
    registry: StaticDataRegistry,
) -> None:
    """On the server, tactical_activate/strategy_play are key kinds for planner only (65.11)."""
    clock = [1_000_000.0]
    app, runner = _bot_app(registry, clock)
    state = GameState(
        players={
            "p2": PlayerState(
                player_id="p2", faction="sol", color="blue",
                control_type=ControlType.BOT, difficulty="EASY",
            )
        }
    )
    ctx = EngineContext(
        registry=app.state.ctx.registry, grid=app.state.ctx.current_grid, now=clock[0]
    )
    observation = observe(state, ctx, "p2")
    activate = [act_t.TacticalActivate(player_id="p2", position="101")]
    play = [act.StrategyPlay(player_id="p2", initiative=1)]

    def deadline(algorithm: str, legal: Sequence[Action]) -> float | None:
        runner.config = runner.config.model_copy(
            update={"algorithm_by_difficulty": {"EASY": algorithm}}
        )
        return runner._request(state, observation, list(legal), "p2", 0, ctx.grid).deadline_s

    key_s = runner.config.key_decision_deadline_s
    plain_s = runner.config.decision_deadline_s
    assert deadline("planner", activate) == key_s
    assert deadline("planner", play) == key_s
    assert deadline("greedy", activate) == plain_s
    assert deadline("greedy", play) == plain_s


def test_the_decision_reason_reaches_the_debug_log_only(
    registry: StaticDataRegistry, caplog: pytest.LogCaptureFixture
) -> None:
    clock = [1_000_000.0]
    app, runner = _memory_app(registry, clock, "ok")

    async def scenario() -> None:
        await _new_game(app, FOUR, ["BOT"] * len(FOUR))
        with caplog.at_level(logging.DEBUG, logger="src.api.bot_runner"):
            assert await runner.step()

    asyncio.run(scenario())

    assert "test memory reason" in caplog.text
    dumped = _state(app).model_dump_json()
    assert "MEMORY_SENTINEL_XYZ" not in dumped
    assert "test memory reason" not in dumped


async def _human_step(app: FastAPI) -> bool:
    """One move of the first human seat: the first candidate the rules accept, like the UI."""
    state = _state(app)
    ctx = EngineContext(
        registry=app.state.ctx.registry,
        grid=app.state.ctx.current_grid,
        now=app.state.ctx.service.now(),
    )
    for pid, player in state.players.items():
        if player.control_type is not ControlType.HUMAN:
            continue
        pause = state.reaction_pause
        if pause is not None and may_pass(state, pause, pid):
            # The person's reaction Pass is a button in the UI, not a legal action in the generator.
            status, _raw = await asgi_post(
                app, "/reaction-pause/pass", {"actor_id": pid}, {ACTOR_HEADER: pid}
            )
            if status == 200:
                return True
        for action in legal_actions(observe(state, ctx, pid), ctx):
            path, body = request_for(action)
            status, _raw = await asgi_post(app, path, body, {ACTOR_HEADER: pid})
            if status == 200:
                return True
    return False


def test_human_step_passes_an_open_reaction_pause(registry: StaticDataRegistry) -> None:
    clock = [1_000_000.0]
    app, runner = _bot_app(registry, clock)

    async def scenario() -> tuple[bool, bool]:
        await _new_game(app, FOUR[:3], ["HUMAN", "BOT", "BOT"])
        service = app.state.ctx.service
        for _ in range(20):
            if _state(app).setup is None:
                break
            if not (await runner.step() or await _human_step(app)):
                raise AssertionError("setup stalled")
        state = _state(app).clone()
        state.reaction_pause = ReactionPause(
            key="test",
            event="status.return_cards",
            moment="when",
            label="test",
            opened_at=clock[0],
            eligible=["p1"],
            seconds=20.0,
        )
        service.replace_state(state, settle=False)
        moved = await _human_step(app)
        return moved, service.current_state().reaction_pause is None

    moved, closed = asyncio.run(scenario())
    assert moved and closed


StepRow = tuple[int, str, str | None, GameState]


def _max_steps_message(state: GameState, seq: int | None, steps: Sequence[StepRow]) -> str:
    """Name the round, phase and state, and the last 30 commits that repeated."""
    lines = [
        f"max steps at round {state.round_number} phase {state.phase} state {seq};"
        f" last {len(steps)} moves:"
    ]
    lines += [
        f"  #{step_seq} {author or '?'} {label} "
        f"(round {snapshot.round_number} phase {snapshot.phase})"
        for step_seq, label, author, snapshot in steps
    ]
    return "\n".join(lines)


def _max_steps_reason(app: FastAPI) -> str:
    service = app.state.ctx.service
    return _max_steps_message(
        service.current_state(), service.current_seq(), service.recent_steps(30)
    )


def _play_a_round(app: FastAPI, runner: BotRunner, clock: list[float]) -> str:
    """Bots play ``greedy`` in workers, a human seat answers itself; returns the stop reason."""

    async def scenario() -> str:
        # The server starts the worker in its lifespan; here the test starts it explicitly.
        await runner.executor.warm()
        await _new_game(app, FOUR[:3], ["HUMAN", "BOT", "BOT"])
        for _ in range(3000):
            state = _state(app)
            if state.round_number >= 2 or state.winner_id is not None:
                return "done"
            if await runner.step():
                continue
            if await _human_step(app):
                continue
            if state.reaction_pause is not None or state.held_play is not None:
                clock[0] += _WAIT_SECONDS  # a window of fixed length: the server clock passes
                continue
            return f"idle: awaiting {awaiting(state)}"
        return _max_steps_reason(app)

    return asyncio.run(scenario())


def test_max_steps_message_names_the_repeated_moves(registry: StaticDataRegistry) -> None:
    clock = [1_000_000.0]
    app, _runner = _bot_app(registry, clock)
    service = app.state.ctx.service

    async def scenario() -> None:
        await _new_game(app, FOUR[:3], ["HUMAN", "BOT", "BOT"])
        base = _state(app).clone()
        for i in range(40):
            author = "p2" if i % 2 == 0 else "p3"
            label = f"transaction-table:{'open' if i % 2 == 0 else 'close'}:p1:p2"
            state = base.clone()
            if i >= 35:
                state.round_number += 1
                state.phase = Phase.STATUS
            token = current_author.set(author)
            try:
                service.replace_state(state, label=label, settle=False)
            finally:
                current_author.reset(token)

    asyncio.run(scenario())
    rows = service.recent_steps(30)
    message = _max_steps_reason(app)
    lines = message.splitlines()
    assert len(rows) == 30
    oldest_seq, oldest_label, oldest_author, oldest_state = rows[0]
    newest_seq, newest_label, newest_author, newest_state = rows[-1]
    state = service.current_state()
    assert lines[0] == (
        f"max steps at round {state.round_number} phase {state.phase} "
        f"state {service.current_seq()}; last 30 moves:"
    )
    assert len(lines) == 31
    assert [int(line.split()[0].lstrip("#")) for line in lines[1:]] == [row[0] for row in rows]
    assert lines[1] == (
        f"  #{oldest_seq} {oldest_author} {oldest_label} "
        f"(round {oldest_state.round_number} phase {oldest_state.phase})"
    )
    assert lines[-1] == (
        f"  #{newest_seq} {newest_author} {newest_label} "
        f"(round {newest_state.round_number} phase {newest_state.phase})"
    )
    assert oldest_author != newest_author
    assert oldest_state.round_number != newest_state.round_number
    assert oldest_state.phase != newest_state.phase
    changed = f"(round {newest_state.round_number} phase {newest_state.phase})"
    assert sum(changed in line for line in lines[1:]) == 5
    assert sum(" p2 transaction-table:open:p1:p2 " in line for line in lines) == 15
    assert sum(" p3 transaction-table:close:p1:p2 " in line for line in lines) == 15


def test_two_greedy_bots_play_a_round_in_worker_processes(
    override_registry: StaticDataRegistry, caplog: pytest.LogCaptureFixture
) -> None:
    """One human seat and two ``greedy`` bots play a whole round without a fallback move."""
    clock = [1_000_000.0]
    app, runner = _override_app(override_registry, clock, "greedy:continuation=0")
    assert runner.executor.mode == "process"

    try:
        with caplog.at_level(logging.WARNING):
            reason = _play_a_round(app, runner, clock)
    finally:
        runner.executor.close()

    assert reason == "done", reason
    assert runner.moves > 0
    # A fallback is the generator's default move: logged, and not what greedy was chosen for.
    fallbacks = [
        record.getMessage()
        for record in caplog.records
        if "using the default move" in record.getMessage()
    ]
    assert fallbacks == [], fallbacks
