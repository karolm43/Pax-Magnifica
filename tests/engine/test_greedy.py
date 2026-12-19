"""Greedy reference algorithm (T-0012): one-step lookahead with a short own continuation.

The positions are real games (a fixed map and three factions) patched with God-Mode-style
fields: an unowned planet next to the Sol home system, a single carrier and one infantry at
home. The continuation is a seeded playout, so a test that plays a whole action pins the seed.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from typing import Any, cast

import pytest

from src.arena.match import Seat, arena_registry, arena_variants
from src.core import objective_progress, objectives, system_planets
from src.core.game_state import GameState, Phase, StatusPhaseState, StatusStep, SystemState
from src.core.hex_grid import HexGrid
from src.core.new_game import DEFAULT_MAP_STRING, NewGameOptions, create_game
from src.core.registry import StaticDataRegistry
from src.core.setup_service import PlayerSetupInput
from src.engine import actions as act
from src.engine import compute, evaluate
from src.engine.action_base import EngineContext
from src.engine.actions import apply_and_settle
from src.engine.algorithms import greedy as greedy_module
from src.engine.legal import legal_actions
from src.engine.observation import observe
from src.engine.signature import action_signature

NOW = 1_000_000.0

_PLANET_ONLY: dict[str, Any] = {
    **dict.fromkeys(evaluate.TERM_NAMES, 0.0),
    "planets": 1.0,
    "samples": 1,
    "continuation": 6,
}
"""Only a planet counts: the test proves the planet value drives the choice."""


def _action_fixture() -> tuple[GameState, HexGrid, StaticDataRegistry, str, str]:
    """An action phase where p1 can take an unowned planet next to its home."""
    registry = arena_registry()
    variant_ids, agenda_variant = arena_variants()
    seats = [
        Seat(player_id=f"p{index + 1}", faction_id=faction)
        for index, faction in enumerate(("sol", "hacan", "arborec"))
    ]
    state, grid = create_game(
        registry,
        NewGameOptions(
            players=cast("Sequence[PlayerSetupInput]", seats),
            map_string=DEFAULT_MAP_STRING,
            variant_ids=variant_ids,
            agenda_variant=agenda_variant,
        ),
        random.Random(1),
    )
    home = state.players["p1"].home_position
    assert home is not None
    # A standard planet not on the board, worth more than an exploration card.
    board = {planet for _position, planet in system_planets.board_planets(state, registry)}
    planet = max(
        (
            planet
            for planet in registry.planets
            if planet not in board
            and registry.planets[planet].faction_homeworld is None
        ),
        key=lambda planet_id: (
            registry.planets[planet_id].resources + registry.planets[planet_id].influence,
            planet_id,
        ),
    )
    target = next(
        position
        for position in sorted(grid.neighbors(home))
        if (system := state.systems.get(position)) is not None
        and not system.planet_owners
        and not system.planet_units
    )
    home_planet = next(iter(state.systems[home].planet_units))
    state.systems[target].added_planets = [planet]
    # The other neighbours must not hold a free planet worth taking: activating an empty
    # tile materialises its tile planet (201/atlas, 302/archonvail), and the planets-only
    # greedy would happily take one of those instead of the prepared 318. Destroy the free
    # tile planets there (a Stellar Converter outcome) so 318 is the only neighbour with a
    # free planet worth taking.
    for neighbour in sorted(grid.neighbors(home)):
        if neighbour == target:
            continue
        neighbour_planets = system_planets.planets_of_system(state, registry, neighbour, grid)
        system = state.systems.get(neighbour)
        free_planets = [
            planet_id
            for planet_id in neighbour_planets
            if system is None or planet_id not in system.planet_owners
        ]
        if not free_planets:
            continue
        if system is None:
            system = SystemState(
                position=neighbour, system_id=grid.system_id_at(neighbour)
            )
            state.systems[neighbour] = system
        system.destroyed_planets = [
            *system.destroyed_planets,
            *(
                planet_id
                for planet_id in free_planets
                if planet_id not in system.destroyed_planets
            ),
        ]
    # One carrier (capacity 1) and one infantry: the only way to gain the planet.
    state.systems[home].space_units["p1"] = {"carrier": 1}
    state.systems[home].planet_units[home_planet]["p1"] = {"infantry": 1}
    for system in state.systems.values():
        # No free planets from frontier tokens: only the target is worth activating.
        system.frontier_token = False
    state.setup = None
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    state.round_number = 2
    player = state.players["p1"]
    player.strategy_cards = []
    player.passed = False
    player.took_action_this_turn = False
    player.actions_this_turn = 0
    state.pending_window = None
    return state, grid, registry, target, planet


def _run(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    *,
    params: dict[str, Any] | None = None,
    seed: int = 0,
    max_iterations: int | None = 200,
    rng: random.Random | None = None,
) -> tuple[Any, list[act.Action], compute.DecisionResult]:
    """One greedy decision on ``state``; returns the observation, candidates and result."""
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = legal_actions(observation, ctx)
    request = compute.DecisionRequest(
        observation=observation,
        legal=tuple(legal),
        algorithm=greedy_module.NAME,
        params=dict(params or {}),
        seed=seed,
        max_iterations=max_iterations,
    )
    context = compute.DecisionContext(
        engine=ctx,
        budget=compute.Budget(max_iterations=max_iterations),
        rng=rng if rng is not None else random.Random(seed),
    )
    return observation, legal, greedy_module.greedy(request, context)


def _controlled(state: GameState, planet: str) -> bool:
    return any(system.planet_owners.get(planet) == "p1" for system in state.systems.values())


# --- The free planet and the objective --------------------------------------------------------


def test_greedy_scores_an_available_objective() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    state.phase = Phase.STATUS
    state.status = StatusPhaseState(step=StatusStep.SCORE_OBJECTIVES)
    state.active_player_id = "p1"
    scoreable: str | None = None
    for objective_id in objectives.deck_card_ids(registry, "public_stage_1_objective", state):
        state.objectives.revealed = [objective_id]
        if objective_id in objectives.scoreable_public_objectives(state, registry, grid, "p1"):
            scoreable = objective_id
            break
    assert scoreable is not None, "the fixture has no scoreable public objective"

    _observation, legal, result = _run(state, grid, registry)

    top = legal[result.order[0]]
    assert isinstance(top, act.StatusScore)
    assert top.objective_id == scoreable


def test_greedy_takes_a_free_planet_next_to_home() -> None:
    """A one-step value sees nothing of activate -> move -> invade: the continuation does."""
    state, grid, registry, target, planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    assert not _controlled(state, planet)  # the fixture starts with a free planet

    for _ in range(12):
        if _controlled(state, planet):
            break
        if state.active_player_id != "p1":
            break  # p1's turn is over; legal_actions for p1 is [] from here on
        _observation, legal, result = _run(
            state, grid, registry, params=_PLANET_ONLY, seed=0
        )
        assert result.order, "the bot has a move in its action phase"
        state = apply_and_settle(state, ctx, legal[result.order[0]])

    assert _controlled(state, planet)
    assert planet in state.players["p1"].controlled_planets
    assert target in {position for position, sys in state.systems.items() if sys.command_tokens}


# --- Contract: determinism, budget, no mutation ------------------------------------------------


def test_same_request_and_seed_give_the_same_decision() -> None:
    state, grid, registry, _target, _planet = _action_fixture()

    first = _run(state, grid, registry, seed=7)[2]
    second = _run(state, grid, registry, seed=7)[2]

    assert first.order == second.order
    assert first.iterations == second.iterations


def test_defaults_come_from_engine_config() -> None:
    """No parameters = the weights and loop sizes from ``engine_config.json`` (one source)."""
    state, grid, registry, _target, _planet = _action_fixture()
    config = dict(registry.engine_config.bot.algorithm_params["greedy"])

    without_params = _run(state, grid, registry, seed=7)[2]
    with_config = _run(state, grid, registry, params=config, seed=7)[2]

    assert without_params.order == with_config.order


def test_an_iteration_budget_of_one_tries_one_candidate() -> None:
    state, grid, registry, _target, _planet = _action_fixture()

    _observation, legal, result = _run(state, grid, registry, max_iterations=1, seed=3)

    assert result.iterations == 1
    assert result.order == tuple(range(len(legal)))  # the tried safe default, then generator order


def test_a_candidate_s_value_is_the_mean_over_the_samples(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A lucky sample must not lift a candidate above one that is solid in every sample."""
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    # Three identical candidates that the rules accept: only the fake values decide the order.
    legal = (act.TurnPass(player_id="p1"),) * 3
    sample_values = [[10.0, 6.0, 0.0], [0.0, 7.0, 0.0]]
    calls = {"n": 0}

    def fake_evaluate(*_args: Any) -> float:
        sample, index = divmod(calls["n"], len(legal))
        calls["n"] += 1
        return sample_values[sample][index]

    monkeypatch.setattr(evaluate, "evaluate", fake_evaluate)
    request = compute.DecisionRequest(
        observation=observation,
        legal=legal,
        algorithm=greedy_module.NAME,
        params={"samples": 2},
        seed=1,
        max_iterations=200,
    )
    result = greedy_module.greedy(
        request,
        compute.DecisionContext(
            engine=ctx,
            budget=compute.Budget(max_iterations=200),
            rng=random.Random(1),
        ),
    )

    # Means: candidate 0 = (10 + 0) / 2 = 5, candidate 1 = (6 + 7) / 2 = 6.5, candidate 2 = 0.
    # A max over the samples would order (0, 1, 2); the mean must order (1, 0, 2).
    assert result.order == (1, 0, 2)


def test_a_deadline_returns_the_best_order_so_far_without_falling_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The soft deadline stops the loop; greedy still answers with what it has (no fallback)."""
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = (act.TurnPass(player_id="p1"),) * 6
    scores = [1.0, 5.0, 3.0, 2.0, 9.0, 9.0]
    calls = {"n": 0}

    def fake_evaluate(*_args: Any) -> float:
        value = scores[calls["n"]]
        calls["n"] += 1
        return value

    monkeypatch.setattr(evaluate, "evaluate", fake_evaluate)
    ticks = {"now": 0.0}

    def clock() -> float:
        ticks["now"] += 0.1
        return ticks["now"]

    request = compute.DecisionRequest(
        observation=observation, legal=legal, algorithm=greedy_module.NAME, seed=1
    )
    result = greedy_module.greedy(
        request,
        compute.DecisionContext(
            engine=ctx,
            budget=compute.Budget(deadline_s=1.0, clock=clock),
            rng=random.Random(1),
        ),
    )

    evaluated = result.iterations
    assert not result.fallback and result.error is None
    assert 1 < evaluated < len(legal)  # the clock stopped it before the whole list
    expected = sorted(range(evaluated), key=lambda index: (-scores[index], index))
    expected += list(range(evaluated, len(legal)))  # the candidates it never reached
    assert result.order == tuple(expected)


def test_greedy_never_mutates_the_observation() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = legal_actions(observation, ctx)
    before = observation.model_dump(mode="json")

    request = compute.DecisionRequest(
        observation=observation,
        legal=tuple(legal),
        algorithm=greedy_module.NAME,
        seed=4,
        max_iterations=1,
    )
    greedy_module.greedy(
        request,
        compute.DecisionContext(
            engine=ctx,
            budget=compute.Budget(max_iterations=1),
            rng=random.Random(4),
        ),
    )

    assert observation.model_dump(mode="json") == before


# --- Explore mode (T-0727) ---------------------------------------------------------------------


class _CountingRandom(random.Random):
    """A seeded RNG that counts ``random`` calls (explore=0 must add none)."""

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.calls = 0

    def random(self) -> float:
        self.calls += 1
        return super().random()


def test_explore_absent_and_zero_keep_the_default_order_and_rng_draws() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    rng_absent = _CountingRandom(7)
    rng_zero = _CountingRandom(7)

    absent = _run(state, grid, registry, seed=7, rng=rng_absent)[2]
    zero = _run(state, grid, registry, params={"explore": 0.0}, seed=7, rng=rng_zero)[2]

    assert absent.order == zero.order
    assert absent.order == (4, 5, 0, 1, 3, 2)  # the order greedy gave before explore existed
    # 385 = determinize/scoring draws for this fixture and seed; explore=0/absent adds none.
    assert rng_absent.calls == 385
    assert rng_zero.calls == 385
    assert rng_absent.getstate() == rng_zero.getstate()


def test_explore_one_moves_a_non_ending_candidate_first_across_kinds() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    first_kinds: set[str] = set()
    for seed in range(16):
        baseline = _run(state, grid, registry, seed=seed)[2]
        _obs, legal, explored = _run(
            state, grid, registry, params={"explore": 1.0}, seed=seed
        )
        chosen = explored.order[0]
        assert legal[chosen].kind not in greedy_module._ENDING
        # Only the chosen candidate moved: the rest keeps the _order sequence.
        assert explored.order == (
            chosen,
            *(index for index in baseline.order if index != chosen),
        )
        first_kinds.add(legal[chosen].kind)
    assert len(first_kinds) > 1  # several kinds can come first, not only the most common one


def test_explore_never_moves_a_rejected_candidate_to_the_front() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    _obs, legal, _result = _run(state, grid, registry, seed=0)
    rejected = legal[1].model_copy(update={"player_id": "p2"})  # core refuses p2's activation
    candidates = (legal[0], legal[1], rejected)
    for seed in range(12):
        request = compute.DecisionRequest(
            observation=observation,
            legal=candidates,
            algorithm=greedy_module.NAME,
            params={"explore": 1.0},
            seed=seed,
            max_iterations=200,
        )
        result = greedy_module.greedy(
            request,
            compute.DecisionContext(
                engine=ctx,
                budget=compute.Budget(max_iterations=200),
                rng=random.Random(seed),
            ),
        )
        assert result.order[-1] == 2  # the rejected activation stays last
        assert result.order[0] == 1  # the only accepted non-ending candidate


def test_explore_falls_back_to_all_accepted_when_every_candidate_is_ending(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    legal = (act.TurnPass(player_id="p1"),) * 3
    scores = [1.0, 5.0, 3.0]  # best order without explore: (1, 2, 0)
    calls = {"n": 0}

    def fake_evaluate(*_args: Any) -> float:
        value = scores[calls["n"]]
        calls["n"] += 1
        return value

    monkeypatch.setattr(evaluate, "evaluate", fake_evaluate)
    firsts: set[int] = set()
    for seed in range(12):
        calls["n"] = 0
        request = compute.DecisionRequest(
            observation=observation,
            legal=legal,
            algorithm=greedy_module.NAME,
            params={"explore": 1.0},
            seed=seed,
            max_iterations=200,
        )
        result = greedy_module.greedy(
            request,
            compute.DecisionContext(
                engine=ctx,
                budget=compute.Budget(max_iterations=200),
                rng=random.Random(seed),
            ),
        )
        assert sorted(result.order) == [0, 1, 2]
        firsts.add(result.order[0])
    # TurnPass is an ending kind; the fallback still moves an accepted candidate, so the
    # best-scored index 1 is not the only one that can come first.
    assert firsts != {1}
    assert firsts <= {0, 1, 2}


# --- Novelty mode (T-0732) ---------------------------------------------------------------------


def test_novelty_absent_zero_and_seen_keep_the_default_order_and_rng_draws() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    rng_absent = _CountingRandom(7)
    rng_zero = _CountingRandom(7)

    absent = _run(state, grid, registry, seed=7, rng=rng_absent)[2]
    zero = _run(
        state,
        grid,
        registry,
        params={"novelty": 0.0, "seen": ["phase:ACTION|tactical_activate"]},
        seed=7,
        rng=rng_zero,
    )[2]

    assert absent.order == zero.order
    assert absent.order == (4, 5, 0, 1, 3, 2)
    # 385 = determinize/scoring draws for this fixture and seed; novelty=0 adds none.
    assert rng_absent.calls == 385
    assert rng_zero.calls == 385
    assert rng_absent.getstate() == rng_zero.getstate()


def test_novelty_one_moves_an_unseen_non_ending_candidate_first() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    observation, legal, baseline = _run(state, grid, registry, seed=0)
    # Every tactical activation is seen (they share one signature); only the faction
    # component (index 5) is unseen, while the baseline top (index 4) is a seen activation.
    seen = [action_signature(legal[1], observation)]
    _obs, _legal, novel = _run(
        state, grid, registry, params={"novelty": 1.0, "seen": seen}, seed=0
    )

    chosen = novel.order[0]
    assert baseline.order[0] == 4
    assert chosen == 5
    assert legal[chosen].kind == "faction_component_play"
    assert action_signature(legal[chosen], observation) not in seen
    assert novel.order == (
        chosen,
        *(index for index in baseline.order if index != chosen),
    )


def test_novelty_prefers_the_rarest_kind_among_unseen_candidates() -> None:
    """With everything unseen, the single-candidate kind wins over the four-variant one."""
    state, grid, registry, _target, _planet = _action_fixture()
    _obs, legal, baseline = _run(state, grid, registry, seed=0)
    _obs, _legal, novel = _run(
        state, grid, registry, params={"novelty": 1.0, "seen": []}, seed=0
    )

    assert legal[5].kind == "faction_component_play"
    assert novel.order[0] == 5
    assert novel.order == (5, *(index for index in baseline.order if index != 5))


def test_novelty_with_every_candidate_seen_moves_nothing() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    observation, legal, baseline = _run(state, grid, registry, seed=0)
    seen = [action_signature(action, observation) for action in legal]
    _obs, _legal, novel = _run(
        state, grid, registry, params={"novelty": 1.0, "seen": seen}, seed=0
    )

    assert novel.order == baseline.order


def test_novelty_never_moves_a_rejected_candidate_to_the_front() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    observation = observe(state, ctx, "p1")
    _obs, legal, _result = _run(state, grid, registry, seed=0)
    rejected = legal[1].model_copy(update={"player_id": "p2"})  # core refuses p2's activation
    candidates = (legal[0], legal[1], rejected)
    for seed in range(4):
        request = compute.DecisionRequest(
            observation=observation,
            legal=candidates,
            algorithm=greedy_module.NAME,
            params={"novelty": 1.0, "seen": []},
            seed=seed,
            max_iterations=200,
        )
        result = greedy_module.greedy(
            request,
            compute.DecisionContext(
                engine=ctx,
                budget=compute.Budget(max_iterations=200),
                rng=random.Random(seed),
            ),
        )
        assert result.order[-1] == 2  # the rejected activation stays last
        assert result.order[0] == 1  # the only accepted non-ending candidate


def test_novelty_moving_something_skips_the_explore_draw() -> None:
    state, grid, registry, _target, _planet = _action_fixture()
    rng_only = _CountingRandom(0)
    rng_both = _CountingRandom(0)

    only = _run(
        state,
        grid,
        registry,
        params={"novelty": 1.0, "seen": [], "explore": 0.0},
        seed=0,
        rng=rng_only,
    )[2]
    both = _run(
        state,
        grid,
        registry,
        params={"novelty": 1.0, "seen": [], "explore": 1.0},
        seed=0,
        rng=rng_both,
    )[2]

    assert only.order == both.order
    assert rng_only.calls == rng_both.calls  # explore did not draw after novelty moved
    assert rng_only.getstate() == rng_both.getstate()


# --- Every evaluation term moves in the right direction ---------------------------------------


def _partial_objective(
    state: GameState, registry: StaticDataRegistry, grid: HexGrid
) -> str:
    """An objective not revealed yet that p1 is working on (progress 0 < x < goal)."""
    for objective_id in objectives.deck_card_ids(registry, "public_stage_1_objective", state):
        if objective_id in state.objectives.revealed:
            continue
        value = objective_progress.progress(state, registry, grid, "p1", objective_id)
        goal = objective_progress.threshold(objective_id, state, registry)
        if value is not None and 0 < value < goal:
            return objective_id
    raise AssertionError("the fixture has no partially met objective")


def _improve(
    term: str,
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    target: str,
    planet: str,
) -> GameState:
    """A copy of the state with exactly one positive change for ``term``."""
    after = state.clone()
    player = after.players["p1"]
    home = player.home_position
    assert home is not None
    home_planet = next(iter(after.systems[home].planet_units))
    if term == "victory_points":
        player.victory_points += 1
    elif term == "objective_progress":
        after.objectives.revealed.append(_partial_objective(state, registry, grid))
    elif term == "planets":
        after.systems[target].planet_owners[planet] = "p1"
        player.controlled_planets.append(planet)
    elif term == "exhausted_planets":
        candidate = next(
            planet_id
            for planet_id in player.controlled_planets
            if planet_id not in player.exhausted_planets
        )
        player.exhausted_planets.append(candidate)
    elif term == "fleet":
        after.systems[home].space_units["p1"]["carrier"] += 1
    elif term == "ground_forces":
        after.systems[home].planet_units[home_planet]["p1"]["infantry"] += 1
    elif term == "technologies":
        owned = set(player.technologies)
        player.technologies.append(
            next(tech for tech in sorted(registry.technologies) if tech not in owned)
        )
    elif term == "command_tokens":
        player.tactical_cc += 1
    elif term == "trade_goods":
        player.trade_goods += 1
    elif term == "commodities":
        player.commodities += 1
    elif term == "action_cards":
        deck = after.decks.action_card_deck
        player.private.action_cards.append(deck[0] if deck else "action card")
    elif term == "relics":
        deck = after.decks.relic_deck
        player.relics.append(deck[0] if deck else "relic")
    elif term == "relic_fragments":
        fragments = [card for pile in after.decks.exploration_deck.values() for card in pile]
        player.relic_fragments.append(fragments[0] if fragments else "fragment")
    else:  # pragma: no cover - a new term must extend this test
        raise AssertionError(f"no mutation for term {term!r}")
    return after


@pytest.mark.parametrize("term", evaluate.TERM_NAMES)
def test_each_evaluation_term_moves_in_the_right_direction(term: str) -> None:
    """The term of a real state grows when the thing it measures grows (one term at a time)."""
    state, grid, registry, target, planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    term_of = evaluate.TERMS[term]
    before = term_of(state, ctx, "p1")

    after = term_of(_improve(term, state, grid, registry, target, planet), ctx, "p1")

    assert after > before
