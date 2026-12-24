"""Bot computation infrastructure (B2, RULES.md 65.4-65.6; plan ``docs/bot/PLAN.md`` §4).

One algorithm = one module in ``src/engine/algorithms`` registered under a name
(``register_algorithm``). Requests and results are picklable, so the same algorithm runs in the
server process (``inline`` mode — tests, arena) and in a worker process (``process`` mode — live
game; the server does not freeze while the bot thinks).

An algorithm receives the observation, the legal candidates, its parameters, the injected clock
(``EngineContext``), a ``Budget`` and a seeded ``random.Random`` (``DecisionContext``). It may
return indices into ``request.legal`` (``order``) or moves it composed itself (``actions``,
tried first). The runner always keeps the generator's safe default move as a fallback.

Budget: ``max_iterations`` (reproducible — tests, arena) and/or ``deadline_s`` (live game). The
soft deadline is 85% of the hard one, so an anytime algorithm can return its best result before
the hard timeout; finishing work (building a plan) may run until 95%. Seed comes from outside;
``random.Random(seed)`` is the only randomness source.
"""

from __future__ import annotations

import asyncio
import importlib
import logging
import random
from collections.abc import Callable, MutableMapping, Sequence
from concurrent.futures import Executor as _PoolExecutor
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Literal, cast

from src.core import rules_hooks, variants
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine.action_base import EngineContext
from src.engine.actions import Action
from src.engine.observation import Observation

log = logging.getLogger(__name__)

SOFT_DEADLINE_FRACTION = 0.85
"""Anytime algorithms stop at this share of the hard deadline, so the result arrives in time."""

FINISH_DEADLINE_FRACTION = 0.95
"""Finishing work after the search may run until this share of the hard deadline (R65 65.11)."""


@dataclass(frozen=True)
class DecisionRequest:
    """One bot decision: observation + candidates + algorithm, parameters, budget and map."""

    observation: Observation
    legal: tuple[Action, ...]
    algorithm: str = "first"
    params: dict[str, Any] = field(default_factory=dict)
    seed: int = 0
    state_seq: int | None = None
    max_iterations: int | None = None
    deadline_s: float | None = None
    placements: tuple[dict[str, object], ...] = ()
    """The map (``HexGrid.to_placements``): a worker process has no other access to the board."""
    memory: Any = None
    """Opaque per-seat memory handed back by the caller's previous accepted move (R65 65.11):
    the algorithm reads it, the caller stores the result's ``memory`` only after an accepted
    first move. Picklable; never part of the game state, a save or any player-visible answer."""


@dataclass(frozen=True)
class DecisionResult:
    """Moves to try, best first: composed ``actions``, then ``legal`` by ``order``, then rest."""

    order: tuple[int, ...]
    """Indices into ``request.legal`` from best to worst (may be empty when ``actions`` is not)."""
    algorithm: str
    actions: tuple[Action, ...] = ()
    """Moves composed by the algorithm (an exact fleet and cargo, say), tried BEFORE ``order``."""
    state_seq: int | None = None
    iterations: int = 0
    fallback: bool = False
    """``True`` = the default move (the hard deadline passed or the algorithm failed)."""
    error: str | None = None
    """Short reason of a failure (never a full traceback). Without ``fallback`` the order still
    counts: the algorithm finished, but a part of its simulation did not (RULES.md 65.8)."""
    memory: Any = None
    """The seat's new opaque memory (R65 65.11), stored by the caller only when the first move
    of this result was accepted; ``None`` = drop the seat's memory."""
    reason: str | None = None
    """Why this order was chosen (e.g. a followed/voided plan): server debug log and the arena
    failure file only, never an answer to a player (R65 65.11)."""

    @property
    def index(self) -> int:
        return self.order[0]

    def moves(self, legal: Sequence[Action]) -> list[Action]:
        """The full try order: composed actions, ``legal`` by ``order``, then the remaining ones.

        The generator's default move always stays in the list, so a rejected composed action
        never stalls the game. A composed action of another player is dropped (the requester is
        the player the candidates were generated for).
        """
        requester = legal[0].player_id if legal else None
        moves: list[Action] = []
        for action in self.actions:
            if requester is not None and action.player_id != requester:
                continue
            if action not in moves:
                moves.append(action)
        for index in self.order:
            if 0 <= index < len(legal):
                action = legal[index]
                if action not in moves:
                    moves.append(action)
        for action in legal:
            if action not in moves:
                moves.append(action)
        return moves


class Budget:
    """An anytime budget: an iteration limit and/or a soft deadline from an injected clock.

    ``spend()`` is called after each finished iteration; ``False`` = stop and return the best
    result so far. Without a deadline (or without a clock) only the iteration limit applies.
    """

    def __init__(
        self,
        *,
        max_iterations: int | None = None,
        deadline_s: float | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.max_iterations = max_iterations
        self.deadline_s = deadline_s
        self._clock = clock
        self._start = clock() if clock is not None and deadline_s is not None else None
        self.iterations = 0

    @property
    def soft_deadline_s(self) -> float | None:
        """The time the algorithm should stop on its own (before the hard runner timeout)."""
        if self.deadline_s is None:
            return None
        return self.deadline_s * SOFT_DEADLINE_FRACTION

    @property
    def expired(self) -> bool:
        limit = self.soft_deadline_s
        if limit is None or self._start is None or self._clock is None:
            return False
        return self._clock() - self._start >= limit

    @property
    def finish_deadline_s(self) -> float | None:
        """The later limit for finishing work after the search stopped (below the hard one)."""
        if self.deadline_s is None:
            return None
        return self.deadline_s * FINISH_DEADLINE_FRACTION

    @property
    def finishing_expired(self) -> bool:
        """Whether even finishing work must stop now (the 95% limit; R65 65.11)."""
        limit = self.finish_deadline_s
        if limit is None or self._start is None or self._clock is None:
            return False
        return self._clock() - self._start >= limit

    @property
    def unbounded(self) -> bool:
        """No iteration limit and no usable deadline: nothing ever stops the search.

        A deadline without a clock never expires (``expired`` stays ``False``), so it bounds
        nothing — an anytime loop must treat that case as unbounded too (R65 65.11).
        """
        return self.max_iterations is None and (self.deadline_s is None or self._clock is None)

    def spend(self) -> bool:
        """Counts one finished iteration; ``True`` = another one may run."""
        self.iterations += 1
        if self.max_iterations is not None and self.iterations >= self.max_iterations:
            return False
        return not self.expired


@dataclass(frozen=True)
class DecisionContext:
    """Everything an algorithm gets besides its request: board data, budget and seeded RNG."""

    engine: EngineContext
    budget: Budget
    rng: random.Random


Algorithm = Callable[[DecisionRequest, DecisionContext], DecisionResult]

_ALGORITHMS: dict[str, Algorithm] = {}
_ALGORITHMS_LOADED = False


def register_algorithm(name: str) -> Callable[[Algorithm], Algorithm]:
    """Decorator: registers a module-level function as the algorithm named ``name``."""

    def wrap(fn: Algorithm) -> Algorithm:
        if name in _ALGORITHMS:
            raise ValueError(f"Algorithm {name!r} is already registered.")
        _ALGORITHMS[name] = fn
        return fn

    return wrap


def _load_algorithms() -> None:
    """Imports ``src.engine.algorithms`` once; the package imports every algorithm module."""
    global _ALGORITHMS_LOADED
    if _ALGORITHMS_LOADED:
        return
    _ALGORITHMS_LOADED = True
    importlib.import_module("src.engine.algorithms")


def algorithm_names() -> frozenset[str]:
    """Registered algorithms (the package is loaded first, so a new file is enough)."""
    _load_algorithms()
    return frozenset(_ALGORITHMS)


def remember_memory(
    memories: MutableMapping[str, Any],
    player_id: str,
    memory: Any,
    accepted: Action | None,
    wanted: Action | None,
) -> None:
    """The one memory-storage rule for every caller (runner, arena, fuzzer; R65 65.11).

    The new memory is stored only when the move the algorithm wanted first (``wanted``) is
    the move that was accepted; any other accepted move drops the seat's memory. ``accepted``
    is ``None`` when nothing was accepted (a refusal, a frozen table, a still-open window,
    a changed sequence): then the old memory stands untouched.
    """
    if accepted is None:
        return
    if wanted is not None and accepted == wanted and memory is not None:
        memories[player_id] = memory
    else:
        memories.pop(player_id, None)


def default_result(request: DecisionRequest, *, error: str | None = None) -> DecisionResult:
    """The safe default: generator order (RULES.md 65.3: first candidate = safe move)."""
    return DecisionResult(
        order=tuple(range(len(request.legal))),
        algorithm=request.algorithm,
        state_seq=request.state_seq,
        fallback=True,
        error=error,
    )


def decide(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """Runs the algorithm named in the request (module-level function, also used in a worker).

    A name whose module failed to import reports that real import error instead of "unknown";
    the other modules keep working (``algorithms.import_errors``).
    """
    _load_algorithms()
    fn = _ALGORITHMS.get(request.algorithm)
    if fn is None:
        from src.engine import algorithms

        errors = algorithms.import_errors()
        if request.algorithm in errors:
            raise ValueError(
                f"Bot algorithm {request.algorithm!r} failed to import: "
                f"{errors[request.algorithm]}"
            )
        if errors:
            failed = ", ".join(sorted(errors))
            raise ValueError(
                f"Unknown bot algorithm: {request.algorithm!r}. Failed modules: {failed}."
            )
        raise ValueError(f"Unknown bot algorithm: {request.algorithm!r}.")
    return fn(request, context)


def _error_text(exc: BaseException) -> str:
    text = str(exc).strip()
    return f"{type(exc).__name__}: {text}" if text else type(exc).__name__


# --- Worker processes -------------------------------------------------------------------------

_WORKER: dict[str, Any] = {}


def _worker_init(
    enabled_sources: list[str], clock: Callable[[], float] | None
) -> None:
    """Pool initializer: one ``StaticDataRegistry`` per worker, bound for ``rules_hooks``."""
    base = StaticDataRegistry(enabled_sources=list(enabled_sources))
    _WORKER.clear()
    _WORKER.update(
        enabled=list(enabled_sources),
        clock=clock,
        registries={base.content_set: base},
        placements=None,
        grid=None,
    )


def _worker_registry(state: GameState) -> StaticDataRegistry:
    """Registry of the game's content set (same overlay the server uses), cached per worker."""
    content_set = variants.validate_content_set(state.decks.content_set)
    registries: dict[str, StaticDataRegistry] = _WORKER["registries"]
    registry = registries.get(content_set)
    if registry is None:
        registry = StaticDataRegistry(
            enabled_sources=list(_WORKER["enabled"]), content_set=content_set
        )
        registries[content_set] = registry
    if rules_hooks.bound_registry() is not registry:
        rules_hooks.bind_registry(registry)
    return registry


def _worker_grid(placements: tuple[dict[str, object], ...]) -> HexGrid:
    """Rebuilds the map from the request; the last one is cached."""
    grid = _WORKER.get("grid")
    if grid is None or _WORKER.get("placements") != placements:
        grid = HexGrid.from_placements(list(placements))
        _WORKER["placements"] = placements
        _WORKER["grid"] = grid
    return cast(HexGrid, grid)


def _worker_decide(request: DecisionRequest) -> DecisionResult:
    """Entry point of a worker process (module-level: picklable by reference)."""
    registry = _worker_registry(request.observation.view)
    context = DecisionContext(
        engine=EngineContext(
            registry=registry,
            grid=_worker_grid(request.placements),
            now=request.observation.now,
        ),
        budget=Budget(
            max_iterations=request.max_iterations,
            deadline_s=request.deadline_s,
            clock=_WORKER.get("clock"),
        ),
        rng=random.Random(request.seed),
    )
    return decide(request, context)


def _worker_ping() -> None:
    """A trivial worker task: submitting it starts the process (and its registry)."""


# --- Executor ---------------------------------------------------------------------------------


class Executor:
    """Runs decisions: ``inline`` (this process) or ``process`` (a pool of worker processes).

    In ``process`` mode the result waits at most ``deadline_s`` from the request; after that (or
    when the algorithm raises) the default move is returned - the game never waits forever.
    Inline mode uses the injected ``registry`` (the current game's registry, content set
    included); a worker builds it once per process and caches one registry per content set.
    """

    def __init__(
        self,
        mode: Literal["inline", "process"] = "inline",
        workers: int = 1,
        *,
        registry: StaticDataRegistry,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.mode = mode
        self.registry = registry
        """The registry used in inline mode; callers may update it when the game's one changes."""
        self.clock = clock
        self._placements: tuple[dict[str, object], ...] | None = None
        self._grid: HexGrid | None = None
        self._pool: _PoolExecutor | None = None
        if mode == "process":
            self._pool = ProcessPoolExecutor(
                max_workers=workers,
                initializer=_worker_init,
                initargs=(sorted(registry.enabled_sources), clock),
            )

    def _grid_for(self, placements: tuple[dict[str, object], ...]) -> HexGrid:
        if self._grid is None or self._placements != placements:
            self._grid = HexGrid.from_placements(list(placements))
            self._placements = placements
        return self._grid

    def context(self, request: DecisionRequest) -> DecisionContext:
        """Builds the algorithm context (inline mode; a worker builds its own)."""
        rules_hooks.bind_registry(self.registry)
        return DecisionContext(
            engine=EngineContext(
                registry=self.registry,
                grid=self._grid_for(request.placements),
                now=request.observation.now,
            ),
            budget=Budget(
                max_iterations=request.max_iterations,
                deadline_s=request.deadline_s,
                clock=self.clock,
            ),
            rng=random.Random(request.seed),
        )

    def run(self, request: DecisionRequest) -> DecisionResult:
        """Synchronous decision in this process (tests, arena)."""
        try:
            return decide(request, self.context(request))
        except Exception as exc:  # the algorithm failed => the default move, the game goes on
            log.exception("Bot algorithm %r failed; using the default move", request.algorithm)
            if not request.legal:
                raise
            return default_result(request, error=_error_text(exc))

    async def warm(self) -> None:
        """Starts a worker now, so the first decision does not pay for the process start.

        The live runner asks one worker at a time (decisions are sequential), so one warm
        process is enough; the pool spawns the others on demand. A failed warm-up costs only
        time - the first decision reports the same failure as its fallback.
        """
        if self._pool is None:
            return
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(self._pool, _worker_ping)
        except Exception:  # noqa: BLE001 - warm-up must never take the server down
            log.warning(
                "Bot worker warm-up failed; the first decision pays for the start",
                exc_info=True,
            )

    async def run_async(self, request: DecisionRequest) -> DecisionResult:
        """Decision without blocking the server loop (process mode) with a hard deadline."""
        if self._pool is None:
            return self.run(request)
        loop = asyncio.get_running_loop()
        future = loop.run_in_executor(self._pool, _worker_decide, request)
        try:
            return await asyncio.wait_for(future, timeout=request.deadline_s)
        except Exception as exc:  # the deadline passed or the worker failed
            if not request.legal:
                raise
            if isinstance(exc, TimeoutError):
                log.warning(
                    "Bot algorithm %r passed its deadline (%ss); using the default move",
                    request.algorithm,
                    request.deadline_s,
                )
                error = f"deadline {request.deadline_s}s exceeded"
            else:
                log.exception(
                    "Bot algorithm %r failed in a worker; using the default move",
                    request.algorithm,
                )
                error = _error_text(exc)
            return default_result(request, error=error)

    def close(self) -> None:
        if self._pool is not None:
            self._pool.shutdown(wait=False, cancel_futures=True)
            self._pool = None
