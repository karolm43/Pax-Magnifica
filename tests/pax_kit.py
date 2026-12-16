"""Shared PAX card test kit (T-0101, R67 §67.8 points 2, 4, 5, 6, 7).

Every PAX stage ticket (P2-P7) proves its card by filling ONE :class:`PaxCardCase` and
calling :func:`run_pax_case`: the same setup and act run once in an official game and once
in a PAX game (same seed, same state factory, same real map). The kit then checks the
mechanically checkable points of R67 §67.8:

- point 2 - the official game is untouched (``expect_official``) and the PAX game shows the
  card's own result (``expect_pax``); by default the two outcomes must DIFFER, otherwise
  the case sets ``same_in_both=True``. The official registry must have no PAX registration
  for the component;
- point 4 - the visible action produced an Activity entry, derived by the real label path
  (the endpoint's commit label for a state-level act, the server's stored entry for an API
  act) - never a kit-made label;
- point 5 - the case may exercise the bot's legal moves (:func:`bot_legal_moves`);
- point 6 - the pair above IS the "with PAX / without PAX" test;
- point 7 - the PAX component has a registration in ANY variant-aware registry
  (``variants.pax_registered``) and ``pax_component_status`` is ``coded``. Every mechanism
  named in ``mechanisms`` is exercised by the kit (or the run fails).

The global registry binding (``rules_hooks.bind_registry``) is set for the duration of each
half and restored afterwards, so the official and PAX runs never leak into each other or into
another test under ``-n auto``.

A stage ticket writes::

    from tests.pax_kit import PaxCardCase, PaxRun, run_pax_case

    def test_my_card(registry, pax_registry):
        run_pax_case(
            PaxCardCase(
                component_key="technologies:my_card",
                label="tactical:activate:102",  # the endpoint's own commit label
                setup=my_setup,                 # (state, registry) -> state | None
                act=my_act,                     # (game) -> state | None / mutate game.state
                expect_official=assert_official,  # (run) -> None
                expect_pax=assert_pax,
                outcome=lambda run: run.after.players["p1"].trade_goods,
                mechanisms=("playability", "bot-legal-moves"),
            ),
            official=registry, pax=pax_registry,  # both fixtures exist (see docs/WARIANTY.md)
        )

The worked examples live in ``tests/test_pax_kit.py``: E-Res Siphons (4 -> 3 trade goods,
state-level and through a real POST) and Centralize Galactic Trade (10 -> 14).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.web_data import build_web_data
from src.core import (
    activity,
    board_graph,
    faction_components,
    objective_payment,
    objective_progress,
    rules_hooks,
    state_grid,
    variants,
)
from src.core.components import ComponentCategory
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine import evaluate as bot_evaluate
from src.engine.action_base import EngineContext
from src.engine.actions import Action
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.setup_helpers import close_client, enter_client

# Fixed baseline: same state factory output and the same server clock for both halves.
DEFAULT_SEED = 2026
KIT_NOW = 1_000_000.0

# §67.8 point 7 mechanisms a card ticket may name. The kit exercises every named one, so a
# typo (or a claim without a matching helper) fails the run, not the review.
MECHANISMS: frozenset[str] = frozenset(
    {
        "playability",
        "windows-offers",
        "web-data",
        "bot-legal-moves",
        "objective-progress",
        "objective-score",
        "objective-payment",
        "objective-offer",
        "objective-bot-value",
        "combat-preview",
        "production-preview",
        "move-preview",
        "relic-playability",
    }
)

_PREVIEW_MECHANISMS = frozenset(
    {"web-data", "combat-preview", "production-preview", "move-preview"}
)
_OBJECTIVE_CATEGORIES = frozenset(
    {
        ComponentCategory.PUBLIC_OBJECTIVE.value,
        ComponentCategory.SECRET_OBJECTIVE.value,
    }
)


class PaxKitError(AssertionError):
    """The kit's contract failed (missing Activity entry, wrong status, bad case)."""


class UnregisteredPaxCardError(PaxKitError):
    """The PAX version has no registration - the card is inert (R67 §67.8, interim state)."""


@dataclass(eq=False)
class PaxGame:
    """One half of the pair: a registry, the game state, the real map and an optional client.

    ``grid`` is built from the state exactly as the engine does (``state_grid``); an act that
    changes map layers re-syncs it. ``client`` is built from a snapshot of ``state`` with the
    same map and clock; after an API act the kit reads the app's state and stored Activity
    entry back, so a POST is diffed like a server commit (use the client OR ``game.state``
    in one act, never both).
    """

    mode: str
    registry: StaticDataRegistry
    state: GameState
    grid: HexGrid
    now: float = KIT_NOW
    start_client: bool = False
    _client: TestClient | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.start_client:
            _ = self.client

    @property
    def _app(self) -> FastAPI:
        return cast(FastAPI, self.client.app)

    @property
    def client(self) -> TestClient:
        """Lazily built API client for the state (same map and clock), closed by :meth:`close`."""
        if self._client is None:
            self._client = enter_client(
                create_app(
                    registry=self.registry,
                    store=EventStore(":memory:"),
                    initial_state=self.state.clone(),
                    now=lambda: self.now,
                )
            )
            self._app.state.ctx.set_map(
                state_grid.grid_from_state(self.state, self.registry)
            )
        return self._client

    @property
    def app_state(self) -> GameState:
        """The app's own current state (after an API act)."""
        state: GameState = self._app.state.ctx.service.current_state()
        return state

    @property
    def app_activity(self) -> tuple[str | None, activity.Activity | None]:
        """``(label, entry)`` of the app's current snapshot - the server's real label path."""
        feed = self._app.state.ctx.service.activity_feed()
        current = [row for row in feed if row[2]]
        if not current:
            return None, None
        _seq, label, _is_current, _created_at, entry = current[-1]
        return label, entry

    @property
    def is_pax(self) -> bool:
        return self.mode == variants.PAX

    def close(self) -> None:
        if self._client is not None:
            close_client(self._client)
            self._client = None


@dataclass(frozen=True, eq=False)
class PaxRun:
    """One executed half.

    Fields: ``game`` (the :class:`PaxGame`), ``before`` / ``after`` (states around the act),
    ``label`` (the commit label the server or the case used) and ``entry`` / ``facts`` (the
    Activity entry derived from that label and its facts; ``None`` / ``()`` when invisible).
    """

    game: PaxGame = field(repr=False)
    before: GameState = field(repr=False)
    after: GameState
    label: str | None
    entry: activity.Activity | None
    facts: tuple[activity.ActivityFact, ...]

    @property
    def mode(self) -> str:
        return self.game.mode

    @property
    def registry(self) -> StaticDataRegistry:
        return self.game.registry


@dataclass(frozen=True, eq=False)
class PaxResult:
    """Both halves of a case (returned by :func:`run_pax_case`)."""

    official: PaxRun
    pax: PaxRun


StateFactory = Callable[[int], GameState]
SetupFn = Callable[[GameState, StaticDataRegistry], GameState | None]
ActFn = Callable[[PaxGame], "GameState | None"]
ExpectFn = Callable[[PaxRun], None]
OutcomeFn = Callable[[PaxRun], object]


@dataclass(frozen=True, eq=False)
class PaxCardCase:
    """One card scenario, filled by a stage ticket.

    ``component_key`` is the registry key (``"<category>:<id>"``). ``setup`` mutates the fresh
    state (or returns a new one) the same way for both games. ``act`` runs the card's effect
    on ``game.state`` (in place) or returns the new state a pure ``core`` function produced;
    or it drives ``game.client`` (then don't return a state - the kit reads the app back).
    ``label`` is the real commit label of a state-level act (e.g. ``"tactical:activate:102"``);
    an API act gets it from the server. ``expect_official`` / ``expect_pax`` are assertions
    over the recorded :class:`PaxRun`. ``outcome`` returns the observable result the kit uses
    to prove the two halves differ (default: compare the Activity facts); a card that must
    behave identically in both games sets ``same_in_both=True``. ``mechanisms`` names the
    point-7 mechanisms the card touches and each one is exercised by the kit.
    """

    component_key: str
    act: ActFn
    expect_official: ExpectFn
    expect_pax: ExpectFn
    setup: SetupFn | None = None
    label: str | None = None
    outcome: OutcomeFn | None = None
    mechanisms: tuple[str, ...] = ()
    visible: bool = True
    same_in_both: bool = False
    # A card with one clause not automated yet: status ``partial`` is expected, not ``coded``.
    partial: bool = False

    def __post_init__(self) -> None:
        category, separator, component_id = self.component_key.partition(":")
        if not separator or not category or not component_id:
            raise PaxKitError(
                f"component_key must be '<category>:<id>', not {self.component_key!r}."
            )
        unknown = sorted(set(self.mechanisms) - MECHANISMS)
        if unknown:
            raise PaxKitError(
                f"Unknown §67.8 mechanism(s) {unknown}; known: {sorted(MECHANISMS)}."
            )


@contextmanager
def bound_registry(registry: StaticDataRegistry) -> Iterator[None]:
    """Bind ``registry`` for the block and restore the previous binding afterwards."""
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(registry)
    try:
        yield
    finally:
        rules_hooks.bind_registry(previous)


@contextmanager
def bound_map_grid(grid: HexGrid) -> Iterator[None]:
    """Bind the game's map for the block and restore the previous provider afterwards.

    Some note effects read the map through ``board_graph.bound_grid`` (neighbors, ranges). A
    preceding API test may have left a provider from its own map bound on this xdist worker, so a
    case must run against the map it built, not the leaked one.
    """
    # Capture the provider itself, never call it: an API app's provider reads
    # AppContext.current_grid -> AppContext.registry, which rebinds rules_hooks and would undo
    # a PAX registry bound just before this helper entered (T-0629).
    previous_provider = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid)
    try:
        yield
    finally:
        board_graph.bind_grid_provider(previous_provider)


def default_state(seed: int) -> GameState:
    """Two-player ACTION baseline: p1 (red) and p2 (blue), reproducible RNG."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p2",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={"102": SystemState(position="102", system_id="115")},
        rng_seed=seed,
    )


def _prepare_game(
    mode: str,
    registry: StaticDataRegistry,
    case: PaxCardCase,
    seed: int,
    state_factory: StateFactory | None,
) -> PaxGame:
    """Fresh state for one mode, with the content set, the real map and the case setup."""
    with bound_registry(registry):
        state = (state_factory or default_state)(seed)
        if registry.content_set == variants.PAX:
            state.decks.content_set = variants.PAX
        else:
            state.decks.content_set = "official"
        prepared = case.setup(state, registry) if case.setup is not None else None
        if prepared is not None:
            state = prepared
        grid = state_grid.grid_from_state(state, registry)
    return PaxGame(mode, registry, state, grid)


@contextmanager
def paired_games(
    case: PaxCardCase,
    *,
    seed: int = DEFAULT_SEED,
    with_client: bool = False,
    official: StaticDataRegistry | None = None,
    pax: StaticDataRegistry | None = None,
    state_factory: StateFactory | None = None,
) -> Iterator[tuple[PaxGame, PaxGame]]:
    """Yield the official and the PAX game built from the same seed, map and setup.

    ``official`` / ``pax`` let a test reuse session/module registry fixtures (loading the
    content set is expensive); without them a fresh registry is built per call.
    """
    previous = rules_hooks.bound_registry()  # BEFORE building: a registry binds itself
    official_registry = official if official is not None else StaticDataRegistry()
    pax_registry = pax if pax is not None else StaticDataRegistry(content_set=variants.PAX)
    games = (
        _prepare_game("official", official_registry, case, seed, state_factory),
        _prepare_game(variants.PAX, pax_registry, case, seed, state_factory),
    )
    try:
        if with_client:
            for game in games:
                _ = game.client  # snapshot of the prepared state; closed in ``finally``
        yield games
    finally:
        for game in games:
            game.close()
        rules_hooks.bind_registry(previous)


def _run_half(game: PaxGame, case: PaxCardCase) -> PaxRun:
    """Run the case's act in one game and record state + the real Activity entry."""
    with bound_registry(game.registry), bound_map_grid(game.grid):
        before = game.state.clone()
        returned = case.act(game)
        if returned is not None and game._client is not None:
            raise PaxKitError(
                "An act either returns a state or uses the API client; this one did both."
            )
        if returned is not None:
            after = returned
            game.state = after
            label = case.label
            entry = activity.derive_activity(label, before, after) if label else None
        elif game._client is not None:
            after = game.app_state
            game.state = after
            label, entry = game.app_activity
        else:
            after = game.state
            label = case.label
            if case.visible and label is None:
                raise PaxKitError(
                    f"{case.component_key}: a visible state-level act needs the real commit "
                    "label (case.label, e.g. 'tactical:activate:102'). An API act gets it "
                    "from the server."
                )
            entry = activity.derive_activity(label, before, after) if label else None
        game.grid = state_grid.sync_layers(game.grid.copy(), after, game.registry)
        facts = tuple(entry.facts) if entry is not None else ()
    return PaxRun(
        game=game, before=before, after=after, label=label, entry=entry, facts=facts
    )


def pax_registration(registry: StaticDataRegistry, component_key: str) -> bool:
    """Does the content set register ANY PAX logic for ``component_key``?

    Delegates to the ONE production predicate, ``variants.pax_registered`` (hooks/effects/
    inputs/abilities, declarations, leader unlocks, faction-component side tables,
    cooperative pulls, promissory notes, relics, agenda riders, exploration instants, tech
    contexts, objective declarations).
    """
    with bound_registry(registry):
        return variants.pax_registered(registry, component_key)


def _assert_no_official_registration(game: PaxGame, component_key: str) -> None:
    if pax_registration(game.registry, component_key):
        raise PaxKitError(
            f"{component_key} is already PAX-registered in an OFFICIAL registry; the "
            "official game must not see the PAX version (R67 §67.8 point 2)."
        )


def _assert_registered(game: PaxGame, component_key: str) -> None:
    if not pax_registration(game.registry, component_key):
        raise UnregisteredPaxCardError(
            f"{component_key} has no PAX registration for {game.registry.content_set!r}: "
            "the PAX version is inert (R67 §67.8 interim state). Code it before testing it."
        )


def _assert_coded_status(game: PaxGame, component_key: str, *, partial: bool = False) -> None:
    with bound_registry(game.registry):
        status = variants.pax_component_status(game.registry, component_key)
    expected = variants.PAX_STATUS_PARTIAL if partial else variants.PAX_STATUS_CODED
    if status != expected:
        raise PaxKitError(
            f"{component_key} is {status!r} in PAX, not {expected!r} "
            "(R67 §67.8: only a PAX registration makes a card coded; a declared clause keeps "
            "it partial)."
        )


def _assert_activity(run: PaxRun, component_key: str) -> None:
    if run.entry is None:
        raise PaxKitError(
            f"{component_key}: the PAX action produced no Activity entry for label "
            f"{run.label!r} (R67 §67.8 point 4). A purely internal case sets visible=False."
        )


def _assert_different(case: PaxCardCase, official: PaxRun, pax: PaxRun) -> None:
    if case.same_in_both:
        return
    if case.outcome is not None:
        if case.outcome(official) == case.outcome(pax):
            raise PaxKitError(
                f"{case.component_key}: outcome(official) == outcome(pax); a PAX card must "
                "change the result. Set same_in_both=True only if it really must not."
            )
        return
    if official.facts == pax.facts:
        raise PaxKitError(
            f"{case.component_key}: the official and PAX runs produced the same Activity "
            "facts; set outcome=lambda run: ... to name the difference, or same_in_both=True."
        )


# --- Mechanism helpers (§67.8 point 7) ----------------------------------------------------------


def playability(game: PaxGame, player_id: str = "p1") -> list[dict[str, Any]]:
    """Faction-component "available now" rows (leaders/units/notes/breakthroughs)."""
    with bound_registry(game.registry):
        return faction_components.playability(game.state, game.registry, player_id)


def faction_form(
    game: PaxGame, player_id: str, kind: str, component: str
) -> dict[str, Any]:
    """The component popup/form (mode, implemented, inputs) for one owned component."""
    with bound_registry(game.registry):
        return faction_components.form(game.state, game.registry, player_id, kind, component)


def pending_offer_labels(game: PaxGame, player_id: str | None = None) -> list[str]:
    """Labels of offers waiting for ``player_id`` (all players when ``None``)."""
    return [
        offer.label
        for offer in game.state.pending_offers
        if player_id is None or offer.player_id == player_id
    ]


def bot_legal_moves(
    game: PaxGame, player_id: str = "p1", *, reactions: bool = False
) -> list[Action]:
    """Legal moves the bot sees for ``player_id`` - the same system and map the bot uses."""
    with bound_registry(game.registry):
        ctx = EngineContext(registry=game.registry, grid=game.grid, now=game.now)
        return legal_actions(observe(game.state, ctx, player_id), ctx, reactions=reactions)


def web_data(game: PaxGame) -> dict[str, Any]:
    """The web-data document the viewer renders (values and previews, point 7)."""
    with bound_registry(game.registry):
        return build_web_data(
            game.grid,
            game.registry,
            game.state,
            game_name="pax-kit",
            now=game.now,
        )


def objective_value(
    game: PaxGame, player_id: str, objective_id: str
) -> tuple[int | None, int, bool]:
    """``(progress, threshold, can score)`` from the objective logic in play."""
    with bound_registry(game.registry):
        return objective_progress.evaluate(
            game.state, game.registry, game.grid, player_id, objective_id
        )


def _exercise_objective(
    mechanism: str, case: PaxCardCase, game: PaxGame, player_id: str
) -> None:
    category, _, objective_id = case.component_key.partition(":")
    if category not in _OBJECTIVE_CATEGORIES:
        raise PaxKitError(
            f"{mechanism} declared for non-objective component {case.component_key!r}."
        )
    with bound_registry(game.registry):
        if not objective_progress.is_coded(game.registry, objective_id):
            raise PaxKitError(
                f"{case.component_key}: the objective is not coded for the content set."
            )
        if mechanism == "objective-payment":
            objective_payment.spend_kind(objective_id, game.registry)
            objective_payment.spend_goal(objective_id, game.state, game.registry)
        elif mechanism == "objective-bot-value":
            ctx = EngineContext(registry=game.registry, grid=game.grid, now=game.now)
            bot_evaluate.objective_progress_value(game.state, ctx, player_id)
        else:
            # progress / score readiness / event offer availability all read this gate.
            objective_value(game, player_id, objective_id)


def _exercise_mechanism(mechanism: str, case: PaxCardCase, game: PaxGame) -> None:
    player_id = next(iter(sorted(game.state.players)), "")
    if mechanism == "playability":
        playability(game, player_id)
    elif mechanism == "windows-offers":
        pending_offer_labels(game, player_id)
    elif mechanism in _PREVIEW_MECHANISMS:
        web_data(game)
    elif mechanism == "relic-playability":
        from src.core import relic_cards  # local: the kit imports core lazily

        with bound_registry(game.registry):
            relic_cards.playability(game.state, game.registry, player_id)
    elif mechanism == "bot-legal-moves":
        bot_legal_moves(game, player_id)
    elif mechanism in MECHANISMS:
        _exercise_objective(mechanism, case, game, player_id)


def _exercise_mechanisms(case: PaxCardCase, game: PaxGame) -> None:
    for mechanism in case.mechanisms:
        _exercise_mechanism(mechanism, case, game)


def run_pax_case(
    case: PaxCardCase,
    *,
    seed: int = DEFAULT_SEED,
    with_client: bool = False,
    official: StaticDataRegistry | None = None,
    pax: StaticDataRegistry | None = None,
    state_factory: StateFactory | None = None,
) -> PaxResult:
    """Run one case in both games and assert every mechanically checkable §67.8 point.

    Raises:
        UnregisteredPaxCardError: the PAX component has no registration (inert).
        PaxKitError: wrong PAX status, no Activity entry, identical outcomes without the
            ``same_in_both`` opt-out, a mechanism that is not exercised, or a bad case.
        AssertionError: one of the case's ``expect_*`` callables failed.
    """
    with paired_games(
        case,
        seed=seed,
        with_client=with_client,
        official=official,
        pax=pax,
        state_factory=state_factory,
    ) as (official_game, pax_game):
        official_run = _run_half(official_game, case)
        pax_run = _run_half(pax_game, case)
        case.expect_official(official_run)
        case.expect_pax(pax_run)
        _assert_no_official_registration(official_game, case.component_key)
        _assert_registered(pax_game, case.component_key)
        _assert_coded_status(pax_game, case.component_key, partial=case.partial)
        _exercise_mechanisms(case, pax_game)
        if case.visible:
            _assert_activity(pax_run, case.component_key)
        _assert_different(case, official_run, pax_run)
        return PaxResult(official=official_run, pax=pax_run)
