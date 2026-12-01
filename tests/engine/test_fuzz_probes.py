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

from src.core import agenda_phase, offer_inputs, strategic_action
from src.core.game_state import AgendaStep, GameState, Phase
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine.legal import legal_actions, offer_param_variants
from src.engine.legal_tactical import param_variants
from src.engine.observation import observe
from tests.engine.driver import BotTable
from tests.engine.fuzz import (
    FUZZ_NOT_YET_COVERED,
    GameResult,
    Invariants,
    _mutants,
    _siege_state,
    check_invariants,
    command_token_totals,
    coverage_gaps,
    load_corpus,
    missing_kinds,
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
    assert [v["mode"] for v in variants] == ["a", "b"]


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
