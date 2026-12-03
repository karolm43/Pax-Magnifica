"""Fuzzer v2 (``tests/engine/fuzz.py``): coverage gates, the seed corpus and illegal-action probes.

Regressions this file guards:

- the generator never produced ``AgendaVote`` (bots always abstained, so agendas and laws were
  never exercised) - ``legal._votes`` now returns votes for every outcome,
- offers only got the minimal answer - ``offer_param_variants`` covers every option of the first
  choice,
- ``check_invariants`` only checked numbers - ``Invariants`` also conserves command tokens and
  forbids duplicate action cards,
- the fuzzer never tried illegal actions - ``probe_illegal`` mutates a legal one and requires
  403/422 with no state change,
- ``--require-kinds`` / ``--coverage-gate`` had no test.
"""

from __future__ import annotations

import random
from collections import Counter
from pathlib import Path

import pytest

from src.core import agenda_phase, offer_inputs, planet_stats, strategic_action
from src.core.game_state import AgendaStep, GameState, Phase
from src.core.registry import StaticDataRegistry
from src.core.setup_service import variant_mentor
from src.engine import actions as act
from src.engine.legal import legal_actions, offer_param_variants
from src.engine.legal_tactical import param_variants
from src.engine.observation import observe
from tests.engine.driver import BotTable
from tests.engine.fuzz import (
    FUZZ_NOT_YET_COVERED,
    GameResult,
    Invariants,
    _mentor_safe,
    _mutants,
    _siege_state,
    check_invariants,
    command_token_totals,
    coverage_gaps,
    load_corpus,
    missing_kinds,
    playable_factions,
    probe_illegal,
    record_failures,
    run_game,
)
from tests.engine.test_passive_games import FOUR

_AGENDA_PATCH = {"custodians_removed": True}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _voting(state: GameState) -> bool:
    agenda = state.agenda
    if agenda is None or state.reaction_pause is not None:
        return False
    return agenda.step is AgendaStep.VOTE and bool(agenda.outcomes)


def test_required_kinds_gate_reports_missing_and_unknown() -> None:
    kinds = Counter({"turn_pass": 3})

    assert missing_kinds(kinds, ["turn_pass", "battle_roll"]) == ["battle_roll"]
    # An unknown kind counts as missing too - a typo in ``--require-kinds`` must not pass silently.
    assert missing_kinds(kinds, ["battle_roll", "no_such_kind"]) == ["battle_roll", "no_such_kind"]


def test_coverage_gate_accepts_documented_gaps() -> None:
    full = Counter({kind: 1 for kind in act.ACTION_KINDS if kind not in FUZZ_NOT_YET_COVERED})

    assert coverage_gaps(full) == []
    assert coverage_gaps(Counter()) == sorted(act.ACTION_KINDS - set(FUZZ_NOT_YET_COVERED))


def test_corpus_records_each_failure_once(tmp_path: Path) -> None:
    path = tmp_path / "fuzz_seeds.json"
    results = [
        GameResult(seed=5, factions=["sol"], failure="AssertionError: boom"),
        GameResult(seed=6, factions=["sol"]),  # OK - never reaches the corpus
    ]

    assert record_failures(results, 4, path) == 1
    assert load_corpus(path) == [
        {"seed": 5, "scenario": "mixed", "rounds": 4, "note": "AssertionError: boom"}
    ]
    assert record_failures(results, 4, path) == 0  # duplicate seed+scenario


def test_invariants_catch_token_inflation_and_card_duplication(
    registry: StaticDataRegistry,
) -> None:
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    invariants = Invariants(state)
    assert check_invariants(state) == []
    assert invariants.check(state) == []

    pid = next(iter(state.players))
    state.players[pid].tactical_cc += 1  # a token out of thin air
    card = state.decks.action_card_deck[0]
    state.players[pid].private.action_cards.append(card)  # the same card a second time

    problems = invariants.check(state)

    assert any("command tokens" in p and pid in p for p in problems), problems
    assert any(f"action card {card} x2" in p for p in problems), problems


def test_invariants_use_the_effective_commodity_value(registry: StaticDataRegistry) -> None:
    """A space station is a MODIFY hook on ``economy.commodity_value`` (R_space_stations 7)."""
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    pid = next(iter(state.players))
    station = next(
        planet for planet in sorted(registry.planets)
        if planet_stats.is_space_station(registry, planet)
    )
    position = next(iter(state.systems))
    state.systems[position].planet_owners[station] = pid
    state.players[pid].commodities = state.players[pid].commodity_value + 1

    assert not any("commodities" in p for p in check_invariants(state))

    broken = state.clone()
    del broken.systems[position].planet_owners[station]
    assert any("commodities" in p for p in check_invariants(broken))


def test_stronger_invariants_catch_lost_cards_supply_vp_and_leaks(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Audit H9: lost action cards, supply limits, VP recomputation and projection leaks."""
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    start = table.state.clone()
    invariants = Invariants(start, registry)
    assert invariants.check(start) == []
    pid = next(iter(start.players))
    other = [p for p in start.players if p != pid][0]

    lost = start.clone()
    card = lost.decks.action_card_deck.pop(0)
    assert any(f"action card {card} lost" in p for p in invariants.check(lost))

    points = start.clone()
    points.players[pid].victory_points += 1  # a point with no recorded source
    assert any("recomputed" in p and pid in p for p in invariants.check(points))

    crowded = start.clone()
    home = crowded.players[pid].home_position
    assert home is not None
    crowded.systems[home].space_units.setdefault(pid, {})["dreadnought"] = 99
    assert any("dreadnought" in p and "limit" in p for p in invariants.check(crowded))

    leaky = start.clone()
    leaky.players[other].private.secret_objectives = ["pe"]
    assert invariants.check(leaky) == []  # the real projection hides it
    monkeypatch.setattr(
        "tests.engine.fuzz.visibility.project_strict", lambda state, viewer: state.clone()
    )
    assert any("projection" in p for p in invariants.check(leaky))


def test_vp_recompute_ignores_a_firmament_plot_on_a_public_secret(
    registry: StaticDataRegistry,
) -> None:
    """A plotted scored secret is recorded as a scorer without a point (RULES.md 62.30)."""
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    owner, plotter = list(state.players)[:2]
    state.objectives.scored["dp"] = [owner, plotter]  # Dictate Policy, 1 VP
    state.objectives.plot_scored["dp"] = [plotter]
    state.players[owner].victory_points = 1
    assert Invariants(state, registry).check(state) == []


def test_vp_recompute_counts_the_custodians_token_once(registry: StaticDataRegistry) -> None:
    """The Custodians token scores through ``objectives.scored`` and is mirrored into the
    ``point_sources`` ledger for the points panel (``core/custodians.py``); the invariant counted
    both and reported a phantom victory point (fuzz mixed seed 8, combat seed 2)."""
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    pid = next(iter(state.players))
    state.objectives.custom_points["custodians"] = 1
    state.objectives.scored["custodians"] = [pid]
    state.objectives.point_sources["custodians"] = {pid: 1}
    state.players[pid].victory_points = 1
    assert Invariants(state, registry).check(state) == []


def test_default_hit_assignment_covers_directed_afb_hits() -> None:
    """One planner (audit 'two hit-assignment planners'): directed hits (AFB: fighters only) must
    not be spent on a Sustain Damage of another unit, and hit shields cancel first."""
    from src.core.battle_units import CombatUnit
    from src.engine.legal_tactical import loss_plans

    def unit(base: str, *, count: int, sustain: bool = False, shield: bool = False,
             hits_on: int = 8) -> CombatUnit:
        return CombatUnit(
            base_type=base, unit_id=base, name=base, count=count, damaged=0, hits_on=hits_on,
            base_hits_on=hits_on, modifier=0, dice_per_unit=1, sustain=sustain,
            afb_hits_on=None, afb_dice=0, shield=shield,
        )

    fighters = unit("fighter", count=2, hits_on=9)
    dreadnought = unit("dreadnought", count=1, sustain=True, hits_on=5)

    plans = loss_plans([dreadnought, fighters], 2, 1, {"fighter"}, 2)

    for sustain, destroy, _damaged in plans:
        assert "dreadnought" not in sustain and "dreadnought" not in destroy
        assert destroy == {"fighter": 2}

    shield = unit("quantum", count=1, sustain=True, shield=True)
    sustain, destroy, _damaged = loss_plans([fighters, shield], 2, 1)[-1]
    assert sustain == {"quantum": 1}  # the shield cancels even without Sustain Damage
    assert destroy == {"fighter": 1}


def test_agenda_generator_never_offers_a_refused_abstain(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An effect that forces a vote (Genetic Recombination): abstaining is always refused, so it
    is not offered; every outcome stays reachable (no cap on the first outcomes)."""
    table = BotTable(registry, FOUR, patch=_AGENDA_PATCH)
    table.run(until_round=9, stop=_voting)
    state = table.state.clone()
    voter = agenda_phase.current_voter(state)
    assert voter is not None and state.agenda is not None
    ctx = table.ctx()
    forced = frozenset(state.agenda.outcomes)
    monkeypatch.setattr(agenda_phase, "required_outcomes", lambda s, p: forced)

    candidates = legal_actions(observe(state, ctx, voter), ctx)

    assert not any(isinstance(a, act.AgendaAbstain) for a in candidates)
    assert {a.outcome for a in candidates if isinstance(a, act.AgendaVote)} <= forced


def test_agenda_generator_offers_votes(registry: StaticDataRegistry) -> None:
    """The VOTE step: ``AgendaVote`` (every outcome) + ``AgendaAbstain``.

    Regression: only abstain was generated, so bots never voted."""
    table = BotTable(registry, FOUR, patch=_AGENDA_PATCH)
    table.run(until_round=9, stop=_voting)
    state = table.state
    voter = agenda_phase.current_voter(state)
    assert voter is not None
    ctx = table.ctx()

    candidates = legal_actions(observe(state, ctx, voter), ctx)
    votes = [a for a in candidates if isinstance(a, act.AgendaVote)]

    assert state.agenda is not None
    assert {a.outcome for a in votes} <= set(state.agenda.outcomes)
    assert votes, "the generator produces no votes - bots would always abstain"
    assert isinstance(candidates[0], act.AgendaAbstain)  # the default move stays safe


def test_offer_variants_cover_every_option_of_first_choice() -> None:
    inputs = [
        offer_inputs.choice(
            "mode",
            "Mode",
            [offer_inputs.option("a", "A"), offer_inputs.option("b", "B")],
        ),
        offer_inputs.number("n", "N", 0, 2),
    ]

    variants = offer_param_variants(inputs)

    assert variants[0] == offer_inputs.minimal_params(inputs)
    assert {v["mode"] for v in variants} == {"a", "b"}
    assert {v["n"] for v in variants} == {0, 2}  # the number's maximum is tried too


def test_offer_variants_vary_every_choice_and_spread_long_option_lists() -> None:
    """Audit H9: variants used to vary only the first input and its first four options."""
    inputs = [
        offer_inputs.choice("first", "First", [offer_inputs.option("x", "X")]),
        offer_inputs.choice(
            "second", "Second", [offer_inputs.option(str(i), str(i)) for i in range(10)]
        ),
    ]

    variants = offer_param_variants(inputs)

    seconds = [v["second"] for v in variants]
    assert seconds[0] == "0"
    assert "9" in seconds  # the LAST option of a long list is reached, not only the first four
    assert len(set(seconds)) >= 4


def test_card_variants_merge_object_choice_like_the_ui() -> None:
    """Reactor Meltdown & co.: the choice's object value becomes top-level parameters.

    Regression: the bot sent ``{"target": {"planet": ..., "owner": ...}}`` and the effect kept
    answering "Choose the planet with a space dock to destroy" - the fuzzer stalled on it.
    """
    inputs = [{
        "key": "target",
        "kind": "choice",
        "label": "Space dock to destroy",
        "merge": True,
        "options": [
            {"id": "primor:p2", "value": {"planet": "primor", "owner": "p2"}, "label": "x"}
        ],
    }]

    assert param_variants(inputs) == [{"planet": "primor", "owner": "p2"}]


def test_construction_secondary_offers_planet_and_structure(
    registry: StaticDataRegistry,
) -> None:
    """Regression: the Construction secondary got an empty payload ("Choose a planet and a
    structure"), so a Strategize window with ``must_resolve`` stalled the fuzzer."""
    table = BotTable(registry, FOUR)
    table.run(until_round=3, stop=lambda s: s.phase is Phase.ACTION)
    state = table.state.clone()
    pid = state.active_player_id
    assert pid is not None
    strategic_action.begin_strategize_secondary(state, pid, 4, must_resolve=True)
    table.inject(state)
    ctx = table.ctx()

    obs = observe(table.state, ctx, pid)
    placeable = (obs.strategy_prompt or {}).get("options", {}).get("placeable") or {}
    follows = [
        a for a in legal_actions(obs, ctx)
        if isinstance(a, act.StrategySecondary) and a.execute
    ]

    assert follows, "the follow action is missing"
    if placeable:  # normally a fresh player still has PDS/space docks in reinforcements
        assert all({"planet", "structure"} <= set(a.payload) for a in follows), follows


def test_mutants_include_wrong_actor_and_bogus_target(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, FOUR, patch=_AGENDA_PATCH)
    table.run(until_round=9, stop=_voting)
    state = table.state
    voter = agenda_phase.current_voter(state)
    assert voter is not None and state.agenda is not None
    action = act.AgendaVote(player_id=voter, outcome=state.agenda.outcomes[0], planets=[])

    names = {name for name, _mutant in _mutants(action, list(state.seating_order))}

    assert "wrong_actor" in names
    assert "bad_vote_planet" in names


def test_illegal_probe_is_rejected_without_state_change(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, FOUR)
    table.run(until_round=9, stop=lambda s: s.phase is Phase.ACTION)
    stats: Counter[str] = Counter()

    problems = probe_illegal(table, random.Random(1), stats)

    assert problems == []
    # Either the referee rejected the mutation (403/422) or it turned out legal - one of the two.
    assert any(key.startswith("rejected_") for key in stats) or stats["mutant_legal"] == 1


def test_siege_state_adds_a_bombardment_fleet(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, FOUR)
    state = table.state.clone()
    pid = next(iter(state.players))
    home = state.players[pid].home_position
    assert home is not None
    tokens = command_token_totals(state)

    _siege_state(state)

    space = state.systems[home].space_units[pid]
    planet = sorted(p for p, owner in state.systems[home].planet_owners.items() if owner == pid)[0]
    ground = state.systems[home].planet_units[planet][pid]
    assert space["dreadnought"] >= 1 and space["carrier"] >= 1
    assert ground["pds"] >= 1 and ground["infantry"] >= 2
    # Fleet tokens come from reinforcements, so the command token total does not change.
    assert command_token_totals(state) == tokens


def test_faction_is_forced_into_one_seat(registry: StaticDataRegistry) -> None:
    result = run_game(registry, 3, rounds=1, faction="sol")

    assert result.failure is None, result.failure
    assert "sol" in result.factions


def test_mentor_safe_lineup_avoids_keleres_conflict(registry: StaticDataRegistry) -> None:
    """A Keleres variant may not sit with its mentor (The Tribunii, RULES.md 62.25)."""
    pool = playable_factions(registry)
    lineup = _mentor_safe(registry, ["keleresm", "mentak", "sol", "hacan"], pool)

    assert len(lineup) == 4
    assert not ({"keleresm", "mentak"} <= set(lineup))
    for faction in lineup:
        mentor = variant_mentor(registry, faction)
        assert mentor is None or mentor not in lineup
