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
from src.core import (
    agenda_phase,
    agenda_tally,
    objective_progress,
    objectives,
    planet_stats,
    system_planets,
)
from src.core.game_state import (
    AgendaPhaseState,
    ControlType,
    GameState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.new_game import DEFAULT_MAP_STRING, NewGameOptions, create_game
from src.core.registry import StaticDataRegistry
from src.core.setup_service import PlayerSetupInput
from src.engine import actions as act
from src.engine import compute, evaluate, simulate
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
    resolves: bool = True,
) -> tuple[Any, list[act.Action], compute.DecisionResult]:
    """One greedy decision on ``state``; returns the observation, candidates and result.

    ``resolves``: every agenda play-out must finish (a stopped one is in ``result.error``)."""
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
    result = greedy_module.greedy(request, context)
    assert not resolves or result.error is None, result.error
    return observation, legal, result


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
    assert absent.order == (4, 0, 5, 1, 2, 3)  # the order greedy gave before explore existed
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
    assert absent.order == (4, 0, 5, 1, 2, 3)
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


# --- Agenda resolution in the lookahead (T-0899 rework) ----------------------------------------


def _fill_controlled(state: GameState) -> None:
    for system in state.systems.values():
        for planet, owner in system.planet_owners.items():
            if planet not in state.players[owner].controlled_planets:
                state.players[owner].controlled_planets.append(planet)


def _agenda_table(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, pid: str, seed: int
) -> simulate.Table:
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    return simulate.Table(
        state=simulate.determinize(observe(state, ctx, pid), ctx, random.Random(seed)),
        grid=grid,
        registry=registry,
        now=NOW,
    )


def test_resolve_agendas_breaks_a_tie_with_the_speaker_first_outcome() -> None:
    """A tied vote lands through the speaker tiebreak (agenda_speaker, first tied
    outcome) and the count, so the relic effect shows in the resolved state."""
    from tests.engine.test_legal_choices import _voting_state

    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [2, 3], "p2": [1], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    legal = legal_actions(observe(state, ctx, "p1"), ctx)
    full = next(
        a
        for a in legal
        if isinstance(a, act.AgendaVote) and a.outcome == "p1" and len(a.planets) == 2
    )
    copy = _agenda_table(state, grid, registry, "p1", 0)
    copy.apply(full)
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    resolved, adjustments = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=1, last_agenda=2, votes_before={}
    )

    assert resolved
    assert copy.state.agenda is not None
    assert copy.state.agenda.resolved_outcome == "p2"  # first tied outcome (speaker p2)
    assert copy.state.players["p2"].relics  # Minister of Antiquities effect landed
    # Spends come from the applied votes: agenda 1 of 2 is an earlier agenda, so
    # each spender keeps 1/4 of the exhausted charge (3/4 credited back at the
    # -0.9 weight): p3 spent max(5)=5 -> 0.75*0.9*5, p1 spent max(3)+max(2) -> 0.75*0.9*7.
    assert adjustments == pytest.approx({"p3": 3.375, "p1": 4.725})
    assert set(copy.state.players["p1"].exhausted_planets) == set(full.planets)


def test_resolve_agendas_answers_the_top_voter_offer_from_the_count(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two players tie for most votes for the winning outcome: confirming the count
    opens the speaker's "most votes" offer, which the play-out answers with the
    seat's safe default before the outcome resolves."""
    from tests.engine.test_legal_choices import _planet_by_influence

    registry = pax_registry
    used: set[str] = set()
    owners: dict[str, str] = {}
    for pid, values in {"p1": [3], "p2": [1], "p3": [3]}.items():
        for value in values:
            owners[_planet_by_influence(registry, value, used)] = pid
    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
        agenda=AgendaPhaseState(),
    )
    state.decks.agenda_deck = ["arms_reduction"]
    state.decks.agenda_deck_seeded = True
    state.systems["101"] = SystemState(position="101", system_id="1", planet_owners=owners)
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    _fill_controlled(state)
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    outcome = state.agenda.outcomes[0]  # type: ignore[union-attr]
    p3_planet = next(p for p, o in owners.items() if o == "p3")
    p1_planet = next(p for p, o in owners.items() if o == "p1")
    state = agenda_phase.cast_vote(state, registry, "p3", outcome, [p3_planet])
    state = agenda_phase.cast_vote(state, registry, "p1", outcome, [p1_planet])
    state = agenda_phase.abstain(state, registry, "p2")
    assert state.agenda is not None and state.agenda.pending_outcome == outcome

    copy = _agenda_table(state, grid, registry, "p2", 0)
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])
    resolved, _adjustments = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=1, last_agenda=2, votes_before={}
    )

    assert resolved
    assert copy.state.agenda is not None
    assert copy.state.agenda.resolved_outcome == outcome
    assert not agenda_tally.top_voter_pending(copy.state)


class _WindowCountingTable(simulate.Table):
    """A table that remembers how many different windows ``core`` opened on it."""

    def apply(self, action: act.Action) -> GameState:
        before = self.state.reaction_pause or self.state.held_play
        state = super().apply(action)
        opened = state.reaction_pause or state.held_play
        if opened is not None and before is None:
            self.windows = getattr(self, "windows", 0) + 1
        return state


@pytest.mark.parametrize(
    ("bots", "windows"),
    [(("p1", "p2"), 1), (("p2", "p3"), 2), (("p1",), 2), ((), 2)],
    ids=["one human", "one human asked twice", "two humans", "three humans"],
)
def test_resolve_agendas_lets_every_reaction_pause_pass(
    bots: tuple[str, ...], windows: int
) -> None:
    """Real protective pauses opened by the simulated votes never block the play-out: with one
    human seat they have no time limit, with more they do, and several come in a row."""
    from tests.engine.test_legal_choices import _voting_state

    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1, 4, 6], "p2": [2], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    for pid, player in state.players.items():
        player.private.action_cards = ["distinguished", "bribery"]
        player.trade_goods = 3
        if pid in bots:
            player.control_type = ControlType.BOT
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    copy = _WindowCountingTable(state=state, grid=grid, registry=registry, now=NOW)
    copy.apply(act.AgendaVote(player_id="p1", outcome="p1", planets=["mr"]))

    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])
    resolved, _adj = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=1, last_agenda=2, votes_before={}
    )

    assert getattr(copy, "windows", 0) == windows
    assert resolved
    assert copy.state.agenda is not None
    assert copy.state.agenda.resolved_outcome == "p1"
    assert copy.state.players["p1"].relics


@pytest.mark.parametrize("bots", [("p1", "p3"), ()], ids=["one human", "three humans"])
def test_resolve_agendas_lets_a_sabotage_window_pass(bots: tuple[str, ...]) -> None:
    """A card waiting for Sabotage (``held_play``) resolves and the vote goes on."""
    from src.core import card_hold
    from tests.engine.test_legal_choices import _voting_state

    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1, 4, 6], "p2": [2], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    state.players["p1"].private.action_cards = ["industrial_initiative"]
    state.players["p2"].private.action_cards = ["sabo1"]
    for pid in bots:
        state.players[pid].control_type = ControlType.BOT
    state = card_hold.begin(
        state, registry, "p1", "industrial_initiative", {}, ["p2"], now=NOW, is_action=False
    )
    assert state.held_play is not None
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    copy = simulate.Table(state=state, grid=grid, registry=registry, now=NOW)
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    resolved, _adj = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=1, last_agenda=2, votes_before={}
    )

    assert resolved
    assert copy.state.held_play is None
    assert copy.state.players["p2"].private.action_cards == ["sabo1"]


def test_resolve_agendas_charges_the_owner_at_the_moment_of_the_last_vote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The candidate is the LAST vote and the outcome hands the spent planet to p1: the spend
    still belongs to p2, who owned the planet when voting."""
    from tests.engine.test_legal_choices import _voting_state

    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1], "p2": [6], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    state = agenda_phase.abstain(state, registry, "p1")
    planet = next(p for p, o in state.systems["101"].planet_owners.items() if o == "p2")
    confirm = agenda_phase.confirm_outcome

    def confirm_and_take(state: GameState, *args: Any) -> GameState:
        after = confirm(state, *args)
        after.systems["101"].planet_owners[planet] = "p1"
        return after

    monkeypatch.setattr(agenda_phase, "confirm_outcome", confirm_and_take)
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    copy = simulate.Table(state=state, grid=grid, registry=registry, now=NOW)
    copy.apply(act.AgendaVote(player_id="p2", outcome="p2", planets=[planet]))
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    resolved, adjustments = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=1, last_agenda=2, votes_before={}
    )

    assert resolved
    assert copy.state.systems["101"].planet_owners[planet] == "p1"
    assert set(adjustments) == {"p2", "p3"}


def test_resolve_agendas_gives_a_forced_voter_its_required_vote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Genetic Recombination on a seat still to vote in the play-out: that seat
    gets its cheapest legal required vote, never an abstention it may not cast."""
    from tests.engine.test_legal_choices import _voting_state

    monkeypatch.setattr(
        agenda_phase,
        "required_outcomes",
        lambda state, pid: frozenset({"p1"}) if pid == "p2" else frozenset(),
    )
    registry = StaticDataRegistry()
    # Four different values: the generator lists only the three largest as single votes.
    state = _voting_state(
        registry, {"p1": [6], "p2": [1, 2, 3, 4], "p3": [5]}, p3_votes=True
    )
    _fill_controlled(state)
    planets = state.systems["101"].planet_owners
    smallest = next(
        p for p, o in planets.items()
        if o == "p2" and planet_stats.influence_of(state, registry, p) == 1
    )
    p1_planet = next(p for p, o in planets.items() if o == "p1")
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    copy = _agenda_table(state, grid, registry, "p1", 0)
    copy.apply(act.AgendaVote(player_id="p1", outcome="p1", planets=[p1_planet]))
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    resolved, _adj = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=1, last_agenda=2, votes_before={}
    )

    assert resolved
    assert copy.state.agenda is not None
    assert copy.state.agenda.votes["p2"].outcome == "p1"
    assert copy.state.agenda.votes["p2"].planets == [smallest]


def test_an_agenda_that_cannot_finish_is_reported_not_swallowed(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A forced voter with nothing to vote with: the candidates keep a finite value and the
    computed order (no fallback), and the decision says that a play-out stopped."""
    from tests.engine.test_legal_choices import _voting_state

    monkeypatch.setattr(
        agenda_phase,
        "required_outcomes",
        lambda state, pid: frozenset({"p1"}) if pid == "p2" else frozenset(),
    )
    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1, 4, 6], "p2": [2], "p3": [5]}, p3_votes=True)
    _fill_controlled(state)
    state.players["p2"].exhausted_planets = list(state.players["p2"].controlled_planets)
    state.players["p2"].trade_goods = 0
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    vote = act.AgendaVote(player_id="p1", outcome="p1", planets=["mr"])
    table = _agenda_table(state, grid, registry, "p1", 0)
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    value = greedy_module._lookahead(table, vote, "p1", weights, 6, random.Random(0))
    _obs, legal, result = _run(state, grid, registry, resolves=False)

    assert abs(value) != float("inf")  # valued as it stands, not a rejected move
    assert result.error is not None
    assert result.error.startswith(f"{len(legal)} unresolved agenda play-out(s)")
    assert "agenda step VOTE" in result.error
    assert result.error in caplog.text  # the live server's log shows it too
    assert not result.fallback
    assert sorted(result.order) == list(range(len(legal)))


def test_lookahead_prices_an_agenda_the_candidate_opens() -> None:
    """Executive Order played as an action opens the agenda inside the lookahead:
    the play-out resolves it (all-abstain tiebreak to the speaker p1) and the
    relic is priced against passing."""
    from src.core.hooks.factions.keleres import EXECUTIVE_ORDER

    state, grid, registry, _target, _planet = _action_fixture()
    state.speaker_id = "p1"
    state.players["p1"].technologies.append(EXECUTIVE_ORDER)
    state.decks.agenda_deck = ["minister_antiquities"]
    state.decks.agenda_deck_seeded = True
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    legal = legal_actions(observe(state, ctx, "p1"), ctx)
    executive = next(a for a in legal if a.kind == "component_action")
    table = simulate.Table(state=state.clone(), grid=grid, registry=registry, now=NOW)
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    opened = greedy_module._lookahead(table, executive, "p1", weights, 6, random.Random(0))
    passed = greedy_module._lookahead(table, legal[0], "p1", weights, 6, random.Random(0))

    assert opened > passed + 10.0  # the relic the tiebreak hands the speaker


def test_resolve_agendas_charges_executive_order_spends_in_full() -> None:
    """Executive Order does not ready planets: the deciding spend stays exhausted
    in the valued state (no last-agenda free pass outside the agenda phase)."""
    from tests.engine.test_legal_choices import _planet_by_influence

    registry = StaticDataRegistry()
    used: set[str] = set()
    owners: dict[str, str] = {}
    for pid, values in {"p1": [2], "p2": [6], "p3": [5]}.items():
        for value in values:
            owners[_planet_by_influence(registry, value, used)] = pid
    state = GameState(
        phase=Phase.ACTION,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p3",
        active_player_id="p1",
        custodians_removed=True,
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
    )
    state.decks.agenda_deck = ["minister_antiquities"]
    state.decks.agenda_deck_seeded = True
    state.systems["101"] = SystemState(position="101", system_id="1", planet_owners=owners)
    state = agenda_phase.open_executive_agenda(state, registry, "p1")
    _fill_controlled(state)
    six = next(p for p, o in owners.items() if o == "p2")
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    copy = simulate.Table(state=state.clone(), grid=grid, registry=registry, now=NOW)
    copy.apply(act.AgendaVote(player_id="p2", outcome="p2", planets=[six]))
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    resolved, adjustments = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=1, last_agenda=1, votes_before={}, executive=True
    )

    assert resolved
    assert copy.state.agenda is not None
    assert copy.state.agenda.resolved_outcome == "p2"
    assert six in copy.state.players["p2"].exhausted_planets  # still exhausted: full charge
    assert adjustments.get("p2", 0.0) == 0.0


def _last_agenda_copy(state: GameState, registry: StaticDataRegistry) -> simulate.Table:
    """A voting table priced as the LAST agenda of the phase (number 2 of 2, T-0903)."""
    assert state.agenda is not None
    state.agenda.agenda_number = 2
    _fill_controlled(state)
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    return simulate.Table(state=state, grid=grid, registry=registry, now=NOW)


def _p1_planet(state: GameState, registry: StaticDataRegistry, influence: int) -> str:
    return next(
        planet
        for planet, owner in state.systems["101"].planet_owners.items()
        if owner == "p1" and planet_stats.influence_of(state, registry, planet) == influence
    )


def test_last_agenda_readies_only_the_vote_planet() -> None:
    """T-0903: on the last agenda the spent planet readies in the priced copy (it readies at
    the phase end anyway); a planet exhausted for another reason stays exhausted."""
    from tests.engine.test_legal_choices import _voting_state

    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1, 4, 6], "p2": [2], "p3": [5]}, p3_votes=True)
    vote_planet = _p1_planet(state, registry, 4)
    other = _p1_planet(state, registry, 1)
    state.players["p1"].exhausted_planets = [other]
    copy = _last_agenda_copy(state, registry)
    copy.apply(act.AgendaVote(player_id="p1", outcome="p1", planets=[vote_planet]))
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    resolved, _adj = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=2, last_agenda=2, votes_before={}
    )

    assert resolved
    assert vote_planet not in copy.state.players["p1"].exhausted_planets
    assert other in copy.state.players["p1"].exhausted_planets


def test_last_agenda_readying_does_not_fire_checks_and_balances() -> None:
    """T-0903: the simulated readying must not announce COMPONENT_READIED. With exactly 3
    other planets exhausted, Checks and Balances (Against) would otherwise run its handler
    at once in the priced copy and ready them too, flattering the vote."""
    from src.core import active_effects
    from src.core.game_events import Duration
    from tests.engine.test_legal_choices import _voting_state

    registry = StaticDataRegistry()
    state = _voting_state(
        registry, {"p1": [1, 2, 3, 4], "p2": [5], "p3": [6]}, p3_votes=True
    )
    vote_planet = _p1_planet(state, registry, 4)
    others = [_p1_planet(state, registry, value) for value in (1, 2, 3)]
    state.players["p1"].exhausted_planets = list(others)
    active_effects.add_effect(state, "agendas:checks:against", Duration.PHASE, owner="p1")
    copy = _last_agenda_copy(state, registry)
    copy.apply(act.AgendaVote(player_id="p1", outcome="p1", planets=[vote_planet]))
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    resolved, _adj = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=2, last_agenda=2, votes_before={}
    )

    assert resolved
    assert vote_planet not in copy.state.players["p1"].exhausted_planets
    assert set(copy.state.players["p1"].exhausted_planets) == set(others)
    assert "agendas:checks:against" in {e.key for e in copy.state.active_effects}


def test_last_agenda_readies_a_spent_triad() -> None:
    """T-0903 (orchestrator decision): The Triad spent on the last vote is ready again in
    the priced copy - the relic readies at the end of the agenda phase like a planet."""
    from src.core import rules_hooks
    from tests.engine.test_legal_choices import _voting_state

    registry = StaticDataRegistry()
    rules_hooks.all_hooks()  # registers The Triad as a pseudo-planet
    rules_hooks.bind_registry(registry)
    state = _voting_state(registry, {"p1": [2], "p2": [5], "p3": [6]}, p3_votes=True)
    state.players["p1"].relics = ["thetriad"]
    copy = _last_agenda_copy(state, registry)
    copy.apply(act.AgendaVote(player_id="p1", outcome="p1", planets=["relic:thetriad"]))
    assert "thetriad" in copy.state.players["p1"].exhausted_relics  # the vote spent it
    weights = evaluate.weights_from(registry.engine_config.bot.algorithm_params["greedy"])

    resolved, _adj = greedy_module._resolve_agendas(
        copy, weights, 0.25, number_before=2, last_agenda=2, votes_before={}
    )

    assert resolved
    assert "thetriad" not in copy.state.players["p1"].exhausted_relics


def test_lookahead_keeps_an_executive_order_spend_exhausted() -> None:
    """The same rule through ``_lookahead``: with only exhaustion weighted, the deciding vote
    costs its planet's better value - no last-agenda free pass."""
    from tests.engine.test_legal_choices import _voting_state

    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [2], "p2": [6], "p3": [5]})
    six = next(p for p, o in state.systems["101"].planet_owners.items() if o == "p2")
    state.agenda = None
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    state.decks.agenda_deck = ["minister_antiquities"]
    state = agenda_phase.open_executive_agenda(state, registry, "p1")
    _fill_controlled(state)
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    table = simulate.Table(state=state, grid=grid, registry=registry, now=NOW)
    vote = act.AgendaVote(player_id="p2", outcome="p2", planets=[six])
    stats = planet_stats.planet_stats(state, registry, six)
    assert stats is not None
    unresolved: list[str] = []

    value = greedy_module._lookahead(
        table, vote, "p2", {"exhausted_planets": -1.0}, 6, random.Random(0), unresolved=unresolved
    )

    assert not unresolved
    assert value == -max(stats.resources, stats.influence)


def test_draw_share_from_params_decides_a_drawn_fight(monkeypatch: pytest.MonkeyPatch) -> None:
    """``combat_draw_share`` is read through ``greedy()`` params: with a drawn
    zone, share 0 ties the retreat decision (stay first), share 1 makes the
    doomed cruiser retreat."""
    from src.core import battle
    from src.core.combat_odds import ZoneOdds
    from tests.test_retreat import _grid as retreat_grid
    from tests.test_retreat import _state as retreat_state

    monkeypatch.setattr(
        "src.core.combat_odds.system_odds",
        lambda *a: [
            ZoneOdds(
                zone="space", kind="space", attacker="p1", defender="p2",
                attacker_win=0.0, defender_win=0.0, draw=1.0,
            )
        ],
    )
    registry = StaticDataRegistry()
    grid = retreat_grid()
    state = retreat_state(
        {"p1": {"cruiser": 1}, "p2": {"dreadnought": 3}},
        presence={"101": {"p1": {"destroyer": 1}}},
    )
    current = battle.start_combat(state, grid, registry)
    while current.pending_window is not None and current.pending_window.current_responder == "p2":
        current = battle.announce_retreat(current, grid, "p2", announce=False)

    _obs, legal, stay = _run(
        current.clone(), grid, registry, params={"combat_draw_share": 0.0}, seed=0
    )
    _o2, _l2, retreat = _run(
        current.clone(), grid, registry, params={"combat_draw_share": 1.0}, seed=0
    )

    assert legal[stay.order[0]].kind == "battle_announce_retreat"
    assert getattr(legal[stay.order[0]], "announce", None) is False
    assert getattr(legal[retreat.order[0]], "announce", None) is True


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
    elif term == "home_threat":
        # The raw term is a penalty (<= 0): the worsening that moves it is an enemy
        # fleet beside home outmatching the defence; see the direction check below.
        enemy = sorted(grid.neighbors(home))[0]
        if enemy not in after.systems:
            after.systems[enemy] = SystemState(
                position=enemy, system_id=grid.system_id_at(enemy)
            )
        after.systems[enemy].space_units["p2"] = {"dreadnought": 1}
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
    """The term of a real state grows when the thing it measures grows (one term at a time).

    ``home_threat`` is the exception: its raw value is a penalty (<= 0), so the
    worsening in ``_improve`` (an enemy fleet beside home) moves it down.
    """
    state, grid, registry, target, planet = _action_fixture()
    ctx = EngineContext(registry=registry, grid=grid, now=NOW)
    term_of = evaluate.TERMS[term]
    before = term_of(state, ctx, "p1")

    after_value = term_of(_improve(term, state, grid, registry, target, planet), ctx, "p1")

    if term == "home_threat":
        assert after_value < before
    else:
        assert after_value > before
