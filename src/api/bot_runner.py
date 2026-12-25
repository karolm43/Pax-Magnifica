"""Wyzwalacz bota (B3, RULES.md 65.7): boty grają same w procesie serwera.

Runner budzi się po każdym rozesłaniu stanu (``StateService.add_listener``) i co ``tick_s``
(okna o stałej długości kończą się z upływem czasu, nie z commitem). W kroku: dla botów w
kolejności miejsc obserwacja → ``legal_actions`` → decyzja algorytmu (``engine/compute``) →
ruch wysłany TYM SAMYM żądaniem HTTP co klient człowieka (``bot_http``), wewnętrznie przez ASGI.
Dzięki temu etykiety historii, Activity, middleware (hold-play, pauza reakcji) i broadcast są
identyczne jak dla człowieka.

Spójność (RULES.md 65.7): stan czytany i ruch wysyłany bez ``await`` po sprawdzeniu ``state_seq``.
Gdy w trakcie liczenia albo pauzy „dla oka” stan się zmienił (ruch człowieka, Undo), wynik
jest odrzucany i bot liczy od nowa. Odrzucony ruch (403/422) → kolejny kandydat z decyzji.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import time
import zlib
from collections.abc import Awaitable, Callable, MutableMapping
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI

from src.api.actor import ACTOR_HEADER
from src.api.bot_http import request_for
from src.api.context import TABLE_HEADER, AppContext
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.actor import describe_wait_reasons, format_wait_reasons
from src.core.game_state import ControlType, GameState
from src.core.hex_grid import HexGrid
from src.core.models import BotConfig
from src.engine.actions import Action, EngineContext
from src.engine.compute import DecisionRequest, Executor, algorithm_names, remember_memory
from src.engine.contestants import parse_contestant
from src.engine.legal import legal_actions
from src.engine.observation import observe

log = logging.getLogger(__name__)

Sleep = Callable[[float], Awaitable[None]]

# Bot actions that throw combat dice: paced per round (``BotConfig.combat_round_gap_s``).
_COMBAT_ROLL_KINDS = frozenset({"battle_roll", "battle_afb"})
_REACTION_PASS_KINDS = frozenset({"reaction_pause_pass", "held_pass"})
# Release probes: a 200 ``released: false`` ("still open", 54.11) changed nothing - it is not a
# move, and the scan must go on to the next bot instead of restarting at the first one.
_RELEASE_KINDS = frozenset({"reaction_pause_release", "held_release"})
# The ``state_seq`` a bot move was computed for: the server refuses the POST inside the game
# lock when the current state moved on (RULES.md 65.7).
EXPECTED_SEQ_HEADER = "X-Expected-Seq"


class BotChoiceError(ValueError):
    """A ``--bot`` value the server cannot start with (the message lists what is available)."""


@dataclass(frozen=True)
class BotOverride:
    """The algorithm chosen on the command line: every bot seat, in a worker process.

    It is an overlay on ``BotConfig`` (``assets/config/engine_config.json``), applied in
    memory: the file is never written (a person tries an algorithm for one session).
    """

    algorithm: str
    params: dict[str, Any] = field(default_factory=dict)
    autonomy: bool | None = None

    def apply(self, config: BotConfig) -> BotConfig:
        """``config`` with this algorithm for EVERY difficulty (``--bot greedy``).

        The parameters are merged over the algorithm's ``algorithm_params`` (a key given on
        the command line wins) and the executor becomes ``process``: an inline algorithm
        freezes the whole server while it thinks. ``autonomy`` stays as configured unless
        the flag set it.
        """
        merged = {**config.algorithm_params.get(self.algorithm, {}), **self.params}
        params = {**config.algorithm_params, self.algorithm: merged}
        return config.model_copy(
            update={
                "default_algorithm": self.algorithm,
                "algorithm_by_difficulty": {
                    difficulty: self.algorithm
                    for difficulty in config.algorithm_by_difficulty
                },
                "algorithm_params": params,
                "executor": "process",
                "autonomy": config.autonomy if self.autonomy is None else self.autonomy,
            }
        )


def bot_override_from_cli(text: str, *, autonomy: bool | None = None) -> BotOverride:
    """Parses the server's ``--bot NAME[:key=value,...]``; a bad name lists what can be used.

    The message carries the registered algorithms and the import errors of broken algorithm
    files, so a typo and a file that failed to import are told apart without a debugger.
    """
    try:
        contestant = parse_contestant(text)
    except ValueError as exc:
        raise BotChoiceError(str(exc)) from exc
    from src.engine import algorithms

    registered = algorithm_names()
    errors = algorithms.import_errors()
    if contestant.algorithm not in registered:
        choices = ", ".join(sorted(registered)) or "none"
        details = ""
        if contestant.algorithm in errors:
            details = f" It failed to import: {errors[contestant.algorithm]}."
        elif errors:
            broken = "; ".join(
                f"{name} ({error})" for name, error in sorted(errors.items())
            )
            details = f" Broken algorithm files: {broken}."
        raise BotChoiceError(
            f"Unknown bot algorithm {contestant.algorithm!r}; registered: {choices}.{details}"
        )
    return BotOverride(contestant.algorithm, dict(contestant.params), autonomy)


def _is_reaction_pass(action: Action | None) -> bool:
    """Does this move only pass the protective reaction pause (no "for the eye" delay)?"""
    return action is not None and action.kind in _REACTION_PASS_KINDS


def combat_roll_mark(state: GameState) -> tuple[str, str, int, bool] | None:
    """Which combat round a roll now belongs to: (kind, position, round, AFB) or ``None``."""
    combat = state.active_combat
    if combat is None:
        return None
    return (combat.kind, combat.position, combat.round, not combat.log)


async def asgi_post(
    app: FastAPI, path: str, body: Any, headers: dict[str, str]
) -> tuple[int, bytes]:
    """POST do własnej aplikacji w procesie (bez sieci i bez zależności klienta HTTP)."""
    payload = b"" if body is None else json.dumps(body).encode()
    raw_headers = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
    raw_headers.append((b"content-type", b"application/json"))
    raw_headers.append((b"content-length", str(len(payload)).encode()))
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST",
        "scheme": "http", "path": path, "raw_path": path.encode(), "query_string": b"",
        "root_path": "", "headers": raw_headers, "client": ("127.0.0.1", 0),
        "server": ("127.0.0.1", 0),
    }
    sent = False

    async def receive() -> dict[str, Any]:
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {"type": "http.request", "body": payload, "more_body": False}

    status = 500
    chunks: list[bytes] = []

    async def send(message: MutableMapping[str, Any]) -> None:
        nonlocal status
        if message["type"] == "http.response.start":
            status = int(message["status"])
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    return status, b"".join(chunks)


def bot_ids(state: GameState) -> list[str]:
    """Miejsca botów w kolejności przy stole."""
    order = [pid for pid in state.seating_order if pid in state.players] or sorted(state.players)
    return [pid for pid in order if state.players[pid].control_type is ControlType.BOT]


class BotRunner:
    """Pętla botów jednej aplikacji (jedna gra na serwer)."""

    def __init__(
        self,
        app: FastAPI,
        ctx: AppContext,
        config: BotConfig,
        *,
        table_id: str | None = None,
        max_workers: int | None = None,
        tick_s: float = 1.0,
        sleep: Sleep = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.app = app
        self.ctx = ctx
        self.config = config
        # The table this runner plays for: its self-POSTs carry ``X-Table-Id`` (T-0834).
        self.table_id = table_id
        self.tick_s = tick_s
        self._sleep = sleep
        self._clock = clock
        # The combat round of the last bot combat roll and when it was posted (pacing).
        self._last_roll: tuple[tuple[str, str, int, bool], float] | None = None
        workers = config.workers or max(1, (os.cpu_count() or 2) - 1)
        if max_workers is not None:
            workers = min(workers, max(1, max_workers))
        self.workers = workers
        # The registry is refreshed in ``step`` (the current game's one, variants included);
        # the clock is injected - ``engine/`` never reads the time itself (RULES.md 65.5).
        self.executor = Executor(
            config.executor, workers=workers, registry=ctx.registry, clock=time.monotonic
        )
        self._loop: asyncio.AbstractEventLoop | None = None
        self._wake: asyncio.Event | None = None
        self._task: asyncio.Task[None] | None = None
        self._warm_task: asyncio.Task[None] | None = None
        # (state_seq, bot) z odrzuconymi wszystkimi kandydatami - nie próbujemy w kółko.
        self._stuck: set[tuple[int | None, str]] = set()
        # state_seq of the last reported stall (one warning per stuck state, not one per tick).
        self._stalled_seq: int | None = None
        # The seq whose legal scan found no action for any bot (no state change => nothing to scan).
        self._idle_seq: int | None = None
        self.moves = 0
        # Per-seat opaque algorithm memory (R65 65.11): handed to the next request of that seat
        # and replaced only by an accepted first move (see ``step``); never in the game state.
        self._memories: dict[str, Any] = {}
        self._memory_game_key: int | None = None

    # --- Cykl życia -----------------------------------------------------------------------

    def notify(self) -> None:
        """Budzi pętlę (słuchacz ``StateService``; bezpieczne z dowolnego wątku)."""
        # A broadcast may follow a store swap (new game / load save) whose seq numbers collide
        # with the previous game's — never trust state remembered by seq (idle, stuck, stalled).
        self._idle_seq = None
        self._stuck.clear()
        self._stalled_seq = None
        if self._loop is not None and self._wake is not None:
            self._loop.call_soon_threadsafe(self._wake.set)

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()
        self._wake.set()  # partia wznowiona z zapisu może czekać na bota
        self._task = asyncio.create_task(self._run(), name="bot-runner")
        # The worker process starts NOW, in the background, so the first decision does not pay
        # for the process and registry start (1.3 s with ``greedy``, RULES.md 65.4).
        self._warm_task = asyncio.create_task(self.executor.warm(), name="bot-warm")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        if self._warm_task is not None:
            self._warm_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._warm_task
            self._warm_task = None
        self.executor.close()

    async def _run(self) -> None:
        assert self._wake is not None
        while True:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), timeout=self.tick_s)
            self._wake.clear()
            try:
                while await self.step():
                    pass
            except Exception:  # błąd bota nie może zabić serwera; gra czeka na człowieka
                log.exception("Bot runner step failed; %s", self._waits())

    # --- Jeden ruch -----------------------------------------------------------------------

    async def step(self) -> bool:
        """Jeden ruch pierwszego bota, który ma coś do zrobienia; ``True`` = coś się zmieniło."""
        # Bind this table's registry/grid in the runner task before any core read (T-0833).
        self.ctx.bind_current_context()
        service = self.ctx.service
        if self.ctx.seats.network:
            # Disconnect hand-over tick (RULES 65.10, T-0840): settle due covers/returns under
            # the game lock first — a cover commit moves the seq, so a bot move computed for
            # the old seq is refused by X-Expected-Seq and recomputed, never doubled.
            await self.ctx.seat_takeover.settle_async(self.ctx)
            state = service.current_state()  # one load, shared with the freeze check below
            if self.ctx.seat_takeover.bot_must_wait(self.ctx, state):
                return False  # no human player connected: the whole game stands still
        else:
            state = service.current_state()
        seq = service.current_seq()
        if (
            seq is not None
            and seq == self._idle_seq
            and state.held_play is None
            and state.reaction_pause is None
        ):
            # Nothing changed since the last scan, and no timed window can open a move (R65.7).
            return False
        self._refresh_memories(state)
        bots = bot_ids(state)
        if not bots:
            return False
        ectx = EngineContext(
            registry=self.ctx.registry, grid=self.ctx.current_grid, now=service.now()
        )
        self.executor.registry = ectx.registry  # the CURRENT game's registry (variants)
        clean_scan = True
        for pid in bots:
            if (seq, pid) in self._stuck:
                clean_scan = False
                continue
            obs = observe(state, ectx, pid)
            legal = legal_actions(obs, ectx)
            if not legal:
                continue
            request = self._request(state, obs, legal, pid, seq, ectx.grid)
            result = await self.executor.run_async(request)
            if result.fallback:
                log.warning(
                    "Bot %s: decision timed out or failed (%s), using the default move; %s",
                    pid, result.error or "no error text", self._waits(),
                )
            if result.reason:
                # The decision's reason is a debug-log line only (R65 65.11): never a player answer.
                log.debug("Bot %s (%s): %s", pid, result.algorithm, result.reason)
            moves = result.moves(legal)
            first = moves[0] if moves else None
            # Passing a reaction window is not a move to watch: a table of autonomous bots would
            # crawl one ``move_delay_s`` per pass (RULES.md 65.9). Every other action keeps it.
            if self.config.move_delay_s > 0 and not _is_reaction_pass(first):
                # The table sees the face-down objective before a bot speaker turns it (R41.2).
                looks = 2 if first is not None and first.kind == "status_reveal" else 1
                await self._sleep(looks * self.config.move_delay_s)
            await self._pace_combat_roll(state, first)
            if service.current_seq() != seq:
                return True  # stan zmienił się w trakcie (człowiek, Undo) - liczymy od nowa
            for action in moves:
                outcome = await self._post(action, seq)
                if outcome == "posted":
                    self.moves += 1
                    # Only an accepted move stores the new memory, and only the move the
                    # algorithm wanted first (compute.remember_memory, R65 65.11).
                    # "frozen"/"still_open"/a changed seq never reach here.
                    remember_memory(self._memories, pid, result.memory, action, first)
                    return True
                if outcome == "frozen":
                    # The refusal itself says the table froze (65.10 closing): stop at the
                    # FIRST such answer — no other candidate (it would play a worse move
                    # once somebody is back), no stuck mark, no idle mark. Re-asking
                    # bot_must_wait here would race the person's return at the same seq.
                    return False
                if service.current_seq() != seq:
                    return True
                if outcome == "still_open":
                    # The server clock says the window is still open: nothing changed. Not a
                    # rejection either - no stuck mark, and the next bot still gets its turn.
                    # ``_idle_seq`` cannot stall the window: the idle skip is bypassed while a
                    # window is open, and closing it is a commit that moves the seq.
                    break
            else:
                log.warning(
                    "Bot %s: every candidate rejected at seq %s; %s", pid, seq, self._waits()
                )
                self._stuck.add((seq, pid))
                clean_scan = False
        self._report_stall(state, seq, bots)
        if clean_scan:
            self._idle_seq = seq
        return False

    async def _pace_combat_roll(self, state: GameState, action: Action | None) -> None:
        """Holds a bot's combat roll of a NEW round until the previous round had time on screen.

        Both sides of one round roll without waiting (each side rolls on its own); only the
        first roll of the next round waits ``combat_round_gap_s`` after the previous round's.
        """
        gap = self.config.combat_round_gap_s
        if action is None or action.kind not in _COMBAT_ROLL_KINDS:
            return
        mark = combat_roll_mark(state)
        if mark is None:
            return
        if self._last_roll is not None and self._last_roll[0] == mark:
            return  # the other side of the same round
        if gap > 0 and self._last_roll is not None and self._last_roll[0][:2] == mark[:2]:
            wait = gap - (self._clock() - self._last_roll[1])
            if wait > 0:
                await self._sleep(wait)
        self._last_roll = (mark, self._clock())

    def _waits(self) -> str:
        """Wait reasons for a log line; diagnostics must never break the runner."""
        try:
            return format_wait_reasons(self.ctx.service.current_state(), self.ctx.registry)
        except Exception as exc:  # noqa: BLE001
            return f"wait reasons unavailable ({exc!r})"

    def _report_stall(self, state: GameState, seq: int | None, bots: list[str]) -> None:
        """No bot moved although the game waits for bots only (no human, no timed window)."""
        if seq == self._stalled_seq or state.winner_id is not None:
            return
        if state.reaction_pause is not None or state.held_play is not None:
            return  # ends by itself when its time passes
        try:
            reasons = describe_wait_reasons(state, self.ctx.registry)
        except Exception:  # noqa: BLE001
            log.exception("Wait reasons failed at seq %s", seq)
            return
        if all(r.player_id in bots for r in reasons if r.blocking):
            self._stalled_seq = seq
            log.warning("Bot game stalled at seq %s; %s", seq, self._waits())

    def _refresh_memories(self, state: GameState) -> None:
        """Drops per-seat memories that no longer belong to this game/seat (R65 65.11)."""
        # The context's game epoch changes on every new/loaded game — the one key.
        key = self.ctx.game_epoch
        if self._memory_game_key is not None and key != self._memory_game_key:
            self._memories.clear()
        self._memory_game_key = key
        for pid in list(self._memories):
            player = state.players.get(pid)
            if player is None or player.control_type is not ControlType.BOT:
                del self._memories[pid]

    def _request(
        self,
        state: GameState,
        obs: Any,
        legal: list[Action],
        pid: str,
        seq: int | None,
        grid: HexGrid,
    ) -> DecisionRequest:
        player = state.players[pid]
        algorithm = self.config.algorithm_for(player.difficulty)
        params = dict(self.config.algorithm_params.get(algorithm, {}))
        # An algorithm may add its own key decision kinds in its params (planner: choosing an
        # action gets the 10 s limit, R65 65.11); the shared kinds stay for every algorithm.
        extra_kinds = params.get("key_decision_kinds")
        extra = (
            frozenset(str(kind) for kind in extra_kinds)
            if isinstance(extra_kinds, (list, tuple, set))
            else frozenset()
        )
        key = any(
            a.kind in self.config.key_decision_kinds or a.kind in extra for a in legal
        )
        return DecisionRequest(
            observation=obs,
            legal=tuple(legal),
            algorithm=algorithm,
            params=params,
            seed=zlib.crc32(f"{seq}:{pid}".encode()),
            state_seq=seq,
            deadline_s=(
                self.config.key_decision_deadline_s if key else self.config.decision_deadline_s
            ),
            max_iterations=self.config.max_iterations,
            placements=tuple(grid.to_placements()),
            memory=self._memories.get(pid),
        )

    async def _post(self, action: Action, seq: int | None) -> str:
        """Posts one move: ``"posted"``, ``"still_open"`` (a release probe the server clock has
        not accepted yet - nothing changed), ``"frozen"`` (423: nobody is connected, the
        refusal itself says so) or ``"rejected"``."""
        path, body = request_for(action)
        headers = {ACTOR_HEADER: action.player_id, SEAT_TOKEN_HEADER: self.ctx.seats.bot_token}
        if self.table_id is not None:
            headers[TABLE_HEADER] = self.table_id
        if seq is not None:
            headers[EXPECTED_SEQ_HEADER] = str(seq)
        status, raw = await asgi_post(self.app, path, body, headers)
        if status == 200:
            if action.kind in _RELEASE_KINDS:
                try:
                    released = json.loads(raw).get("released")
                except (ValueError, AttributeError):
                    released = None
                if released is False:
                    return "still_open"
            return "posted"
        if status == 423:
            return "frozen"
        log.info("Bot %s: %s rejected (%s) %s", action.player_id, action.kind, status, raw[:200])
        return "rejected"
