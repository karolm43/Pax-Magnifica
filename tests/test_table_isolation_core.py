"""Core process-globals are per task: two tables in one process never mix (T-0833).

Two registries (official and PAX content sets) and two grids are bound in two concurrent
asyncio tasks. Each task must read only its own registry, its own grid and its own unit
sources; a trigger firing in one task must not change the depth or resolving hooks seen by the
other task. Seam tests cover the API entry points that bind the table context themselves.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from typing import Any

import pytest

from src.api import bot_runner as bot_runner_module
from src.api.app import create_app
from src.core import board_graph, rules_hooks, triggers, variants
from src.core.event_store import EventStore
from src.core.game_events import GameEvent, Moment, event_point
from src.core.game_state import ControlType, GameState, Phase, PlayerState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookSource
from src.engine import compute, simulate
from src.engine.observation import Observation
from tests.setup_helpers import ApiClientFactory

DEPTH_LAW_A = "iso_depth_law_a"
DEPTH_LAW_B = "iso_depth_law_b"
RESOLVING_LAW = "iso_resolving_law"
_observers: dict[int, Callable[[], int]] = {}


def _unit_state() -> GameState:
    player = PlayerState(
        player_id="p1", color="red", faction="arborec", technologies=["ac2"]
    )
    return GameState(players={"p1": player}, seating_order=["p1"])


def _unit_source_ids(state: GameState) -> frozenset[str]:
    return frozenset(
        source.component_id
        for source in rules_hooks.owned_sources(state, "p1")
        if source.kind == rules_hooks.SOURCE_UNIT
    )


def _depth_state(law: str) -> GameState:
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red")},
        seating_order=["p1"],
    )
    state.decks.agenda_laws[law] = "for"
    return state


def _depth_probe(state: GameState, player_id: str, ctx: Any) -> None:
    observer = _observers.get(threading.get_ident())
    if observer is not None:
        _observed_depths.append(observer())


def _current_depth() -> int:
    """Trigger depth of the current task context."""
    return triggers._depth.get()


_observed_depths: list[int] = []
_observer_barrier: threading.Barrier | None = None


def _read_depth_between_both_fires() -> int:
    assert _observer_barrier is not None
    _observer_barrier.wait(timeout=10)
    depth = _current_depth()
    _observer_barrier.wait(timeout=10)
    return depth


def _grid(position: str, system_id: str) -> HexGrid:
    grid = HexGrid()
    grid.place_system(position, system_id, anomalies=set())
    grid.build_edges()
    return grid


def test_registry_grid_and_unit_sources_are_per_task(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    official, pax = registry, pax_registry
    unit_state = _unit_state()
    rules_hooks.bind_registry(official)
    expected_official = _unit_source_ids(unit_state)
    rules_hooks.bind_registry(pax)
    expected_pax = _unit_source_ids(unit_state)
    assert official.content_set == variants.OFFICIAL
    assert pax.content_set == variants.PAX
    assert expected_official != expected_pax, "test data must distinguish the content sets"

    grid_official = _grid("101", "18")
    grid_pax = _grid("202", "19")

    async def read_own_bindings(
        bound: StaticDataRegistry, grid: HexGrid, expected: frozenset[str]
    ) -> tuple[Any, HexGrid | None, frozenset[str]]:
        rules_hooks.bind_registry(bound)
        board_graph.bind_grid_provider(lambda: grid)
        await asyncio.sleep(0)
        bound_reg = rules_hooks.bound_registry()
        bound_grid = board_graph.bound_grid()
        units = _unit_source_ids(unit_state)
        assert bound_reg is bound
        assert bound_grid is grid
        assert units == expected
        return bound_reg, bound_grid, units

    async def scenario() -> list[Any]:
        return list(
            await asyncio.gather(
                read_own_bindings(official, grid_official, expected_official),
                read_own_bindings(pax, grid_pax, expected_pax),
            )
        )

    results = asyncio.run(scenario())
    assert [result[0] for result in results] == [official, pax]
    assert [result[1] for result in results] == [grid_official, grid_pax]
    assert [result[2] for result in results] == [expected_official, expected_pax]


def test_trigger_depth_is_per_task() -> None:
    global _observer_barrier
    state_a = _depth_state(DEPTH_LAW_A)
    state_b = _depth_state(DEPTH_LAW_B)
    barrier = threading.Barrier(2)
    _observer_barrier = barrier
    _observed_depths.clear()

    def fire_in_thread(state: GameState) -> None:
        _observers[threading.get_ident()] = _read_depth_between_both_fires
        try:
            triggers.fire(state, GameEvent.TURN, Moment.START)
        finally:
            _observers.pop(threading.get_ident(), None)

    async def scenario() -> None:
        await asyncio.gather(
            asyncio.to_thread(fire_in_thread, state_a),
            asyncio.to_thread(fire_in_thread, state_b),
        )

    with rules_hooks.temporary_hooks():
        # Two distinct hooks (one per task) so both run concurrently in one process; with a
        # process-global depth they would see depth 2 instead of each task's own 1.
        rules_hooks.on_event(
            GameEvent.TURN,
            Moment.START,
            HookSource(rules_hooks.SOURCE_AGENDA, DEPTH_LAW_A),
        )(_depth_probe)
        rules_hooks.on_event(
            GameEvent.TURN,
            Moment.START,
            HookSource(rules_hooks.SOURCE_AGENDA, DEPTH_LAW_B),
        )(_depth_probe)
        try:
            asyncio.run(scenario())
        finally:
            _observer_barrier = None

    assert _observed_depths == [1, 1]


def test_resolving_set_is_per_task() -> None:
    state = _depth_state(RESOLVING_LAW)
    entered = threading.Event()
    release = threading.Event()
    inside: list[bool] = []
    failures: list[BaseException] = []
    hook_ref: list[rules_hooks.Hook] = []

    def probe(state: GameState, player_id: str, ctx: Any) -> None:
        inside.append(triggers.is_resolving(hook_ref[0], player_id))
        entered.set()
        assert release.wait(timeout=10)

    def fire_in_thread() -> None:
        try:
            triggers.fire(state, GameEvent.TURN, Moment.START)
        except BaseException as exc:  # noqa: BLE001 - reported to the assertion below
            failures.append(exc)

    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN,
            Moment.START,
            HookSource(rules_hooks.SOURCE_AGENDA, RESOLVING_LAW),
        )(probe)
        hook = next(
            hook
            for hook in rules_hooks.hooks_at(event_point(GameEvent.TURN, Moment.START), state, "p1")
            if hook.source.component_id == RESOLVING_LAW
        )
        hook_ref.append(hook)
        worker = threading.Thread(target=fire_in_thread)
        worker.start()
        try:
            assert entered.wait(timeout=10)
            # While the worker task is resolving this hook, this task must not see it.
            assert not triggers.is_resolving(hook, "p1")
        finally:
            release.set()
            worker.join(timeout=10)

    assert not worker.is_alive()
    assert failures == []
    assert inside == [True]


def test_simulate_table_context_binds_own_registry_and_grid(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _grid("101", "18")
    table = simulate.Table(state=_unit_state(), grid=grid, registry=pax_registry)
    seen: list[tuple[object, HexGrid | None]] = []

    def read_in_fresh_thread() -> None:
        rules_hooks.bind_registry(None)
        board_graph.bind_grid_provider(None)
        table.context()
        seen.append((rules_hooks.bound_registry(), board_graph.bound_grid()))

    worker = threading.Thread(target=read_in_fresh_thread)
    worker.start()
    worker.join(timeout=10)
    assert not worker.is_alive()
    bound_reg, bound_grid = seen[0]
    assert bound_reg is pax_registry
    assert bound_grid is not None
    assert bound_grid is not grid
    assert bound_grid.positions == grid.positions


def test_executor_inline_context_binds_registry(
    pax_registry: StaticDataRegistry,
) -> None:
    request = compute.DecisionRequest(
        observation=Observation(player_id="p1", view=GameState()), legal=()
    )
    executor = compute.Executor("inline", registry=pax_registry)
    seen: list[object] = []

    def read_in_fresh_thread() -> None:
        rules_hooks.bind_registry(None)
        executor.context(request)
        seen.append(rules_hooks.bound_registry())

    worker = threading.Thread(target=read_in_fresh_thread)
    worker.start()
    worker.join(timeout=10)
    assert not worker.is_alive()
    assert seen == [pax_registry]


def test_bot_runner_step_binds_context_in_fresh_task(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = GameState(
        round_number=2,
        phase=Phase.ACTION,
        active_player_id="p2",
        speaker_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", faction="sol", color="blue"),
            "p2": PlayerState(
                player_id="p2",
                faction="arborec",
                color="red",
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
        initial_state=state,
        now=lambda: 1_000_000.0,
        bots=True,
        bot_config=config,
    )
    runner = app.state.bot_runner
    ctx = app.state.ctx
    seen: list[tuple[object, HexGrid | None]] = []

    def spy_legal(obs: Any, ectx: Any) -> list[Any]:
        seen.append((rules_hooks.bound_registry(), board_graph.bound_grid()))
        return []

    monkeypatch.setattr(bot_runner_module, "legal_actions", spy_legal)

    async def scenario() -> None:
        # A fresh task starts with no binding: the runner's own entry must bind it.
        rules_hooks.bind_registry(None)
        board_graph.bind_grid_provider(None)
        await runner.step()

    asyncio.run(scenario())
    assert seen
    bound_reg, bound_grid = seen[0]
    assert bound_reg is ctx.registry
    assert bound_grid is not None
    assert bound_grid.positions == ctx.current_grid.positions


def test_middleware_settle_due_sees_bound_grid(
    api_client: ApiClientFactory,
    registry: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = create_app(store=EventStore(":memory:"), registry=registry)
    ctx = app.state.ctx
    observed: list[tuple[object, HexGrid | None]] = []
    original = ctx.service.settle_due

    def spy_settle_due(*args: Any, **kwargs: Any) -> Any:
        observed.append((rules_hooks.bound_registry(), board_graph.bound_grid()))
        return original(*args, **kwargs)

    monkeypatch.setattr(ctx.service, "settle_due", spy_settle_due)
    # Do not rely on accidental inheritance from the context that built the app: the
    # middleware must bind its own request context.
    rules_hooks.bind_registry(None)
    board_graph.bind_grid_provider(None)
    client = api_client(app)
    response = client.post("/god-mode/patch", json={"rng_seed": 7})
    assert response.status_code < 500
    assert observed
    bound_reg, bound_grid = observed[0]
    assert bound_reg is ctx.registry
    assert bound_grid is not None
    assert bound_grid.positions == ctx.current_grid.positions
