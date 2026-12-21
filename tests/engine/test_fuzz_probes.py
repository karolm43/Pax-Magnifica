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

import json
import random
from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from src.core import agenda_phase, offer_inputs, planet_stats, strategic_action
from src.core.game_state import AgendaStep, GameState, Phase
from src.core.registry import StaticDataRegistry
from src.core.setup_service import variant_mentor
from src.engine import actions as act
from src.engine.legal import legal_actions, offer_param_variants
from src.engine.legal_tactical import param_variants
from src.engine.observation import observe
from tests.engine import fuzz
from tests.engine.driver import BotTable
from tests.engine.fuzz import (
    FUZZ_NOT_YET_COVERED,
    WEB_DATA_VOLATILE_PATHS,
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
    web_data_differences,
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


def test_fuzzer_documented_gaps_are_known_here() -> None:
    """T-0731: fuzzer gaps and the parity coverage lists agree in BOTH directions."""
    from tests.engine.test_actions_parity import NOT_YET_COVERED, TARGETED_KINDS
    from tests.engine.test_passive_games import SCENARIO_KINDS

    known = SCENARIO_KINDS | TARGETED_KINDS | set(NOT_YET_COVERED)
    # Forward: every fuzzer gap is classified in the parity tests (a scenario, a targeted test,
    # or an explicit reason) and is a real action kind with a non-empty reason.
    assert set(FUZZ_NOT_YET_COVERED) <= known, sorted(set(FUZZ_NOT_YET_COVERED) - known)
    assert set(FUZZ_NOT_YET_COVERED) <= set(act.ACTION_KINDS), sorted(
        set(FUZZ_NOT_YET_COVERED) - set(act.ACTION_KINDS)
    )
    assert all(reason.strip() for reason in FUZZ_NOT_YET_COVERED.values())
    # Reverse: a kind the parity list says bots never reach (T-0276 phase_next) has to be a
    # documented fuzzer gap too, otherwise --coverage-gate fails on it.
    assert "phase_next" in NOT_YET_COVERED
    assert "phase_next" in FUZZ_NOT_YET_COVERED
    assert "phase_next" not in coverage_gaps(Counter())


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


def test_offer_variants_try_multi_select_picks_for_a_norr_supremacy_form() -> None:
    """T-0829: N'orr Supremacy's mandatory offer needs a prerequisite skip in ``skips``
    (min 0, max 1); the generator only answered the empty multi, so core refused every answer."""
    inputs = [
        offer_inputs.choice(
            "reward",
            "N'orr Supremacy",
            [offer_inputs.option("tech:ff2", "Fighter II - research")],
            always=True,
        ),
        offer_inputs.multi(
            "skips",
            "Skips: exhaust to ignore a prerequisite (research only)",
            [offer_inputs.option("newalbion", "New Albion - skips 1 prerequisite")],
            0,
            1,
        ),
    ]

    variants = offer_param_variants(inputs)

    assert variants[0] == {"reward": "tech:ff2", "skips": []}
    assert {"reward": "tech:ff2", "skips": ["newalbion"]} in variants
    for variant in variants:
        assert offer_inputs.validate_params(inputs, variant) == variant


def test_offer_variants_pick_single_options_and_first_max_of_a_plain_multi() -> None:
    """A plain multi yields every (spread) single pick and one first-``max`` pick, minimal first."""
    options = [offer_inputs.option(value, value.upper()) for value in ("a", "b", "c", "d")]
    inputs = [offer_inputs.multi("pick", "Pick", options, 0, 2)]

    variants = offer_param_variants(inputs)

    assert [variant["pick"] for variant in variants] == [
        [], ["a"], ["b"], ["c"], ["d"], ["a", "b"],
    ]
    # Exact-count multi (min == max): only the minimal pick, never extra invalid sizes.
    assert offer_param_variants([offer_inputs.multi("pick", "Pick", options, 2, 2)]) == [
        {"pick": ["a", "b"]}
    ]


def test_offer_variants_combine_a_dependent_multi_with_the_choice_that_enables_it() -> None:
    """Reinforcements > 0: minimal reward is a command token, so ``skips`` is hidden by
    ``when_not_in`` until reward is ``tech:*`` (N'orr Supremacy, Discretionary Spending shape)."""
    tokens = ("cc:tactical", "cc:fleet", "cc:strategic")
    inputs = [
        offer_inputs.choice(
            "reward",
            "N'orr Supremacy",
            [
                *[offer_inputs.option(token, token) for token in tokens],
                offer_inputs.option("tech:ff2", "Fighter II - research"),
            ],
            always=True,
        ),
        offer_inputs.multi(
            "skips",
            "Skips: exhaust to ignore a prerequisite (research only)",
            [offer_inputs.option("newalbion", "New Albion - skips 1 prerequisite")],
            0,
            1,
            when=offer_inputs.when_not_in("reward", *tokens),
        ),
    ]

    variants = offer_param_variants(inputs)

    assert variants[0] == {"reward": "cc:tactical"}
    assert {"reward": "tech:ff2", "skips": ["newalbion"]} in variants
    for variant in variants:
        assert offer_inputs.validate_params(inputs, variant) == variant


def test_offer_variants_cap_keeps_choice_and_number_variants_before_multi_picks() -> None:
    """Plain multi picks come last: a form already at the 16-variant cap keeps its prefix."""
    inputs = [
        *[
            offer_inputs.choice(
                f"c{index}",
                f"C{index}",
                [offer_inputs.option(str(value), str(value)) for value in range(4)],
            )
            for index in range(4)
        ],
        offer_inputs.number("n1", "N1", 0, 1),
        offer_inputs.number("n2", "N2", 0, 1),
        offer_inputs.multi(
            "pick",
            "Pick",
            [offer_inputs.option("a", "A"), offer_inputs.option("b", "B")],
            0,
            1,
        ),
    ]

    variants = offer_param_variants(inputs)

    assert len(variants) == 16
    assert variants[13]["n1"] == 1
    assert variants[14]["n2"] == 1
    assert variants[15]["c0"] == "3" and variants[15]["c3"] == "3"
    assert all(variant["pick"] == [] for variant in variants)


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


def _probe_table(registry: StaticDataRegistry) -> tuple[BotTable, str]:
    """A small table whose p1 holds 5 trade goods (a public field visible in web-data)."""
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    state.players["p1"].trade_goods = 5
    fuzz.inject_state(table, state)
    return table, "p1"


def test_roundtrip_oracle_reports_viewer_and_paths_on_broken_serializer(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step 2: a field that does not survive the JSON round-trip fails with viewer + path."""
    table, pid = _probe_table(registry)
    action = act.PhaseNext(player_id=pid)
    original_dump = GameState.model_dump

    def broken_dump(self: GameState, *args: Any, **kwargs: Any) -> dict[str, Any]:
        data = original_dump(self, *args, **kwargs)
        if kwargs.get("mode") == "json":
            players = data.get("players")
            if isinstance(players, dict) and pid in players:
                players[pid]["trade_goods"] = 99
        return data

    monkeypatch.setattr(GameState, "model_dump", broken_dump)
    probe = fuzz._Probe([table], web_data_every=1000, roundtrip_every=1, reload_every=0)
    probe.start(table.state)
    with pytest.raises(AssertionError) as caught:
        probe(action)

    message = str(caught.value)
    assert "JSON round-trip" in message
    assert "web-data[" in message and ".tg" in message


def test_reload_oracle_reports_changed_state_and_web_data(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step 3: a field lost through the save file fails with GameState path + viewer paths."""
    table, pid = _probe_table(registry)
    action = act.PhaseNext(player_id=pid)
    original_dump_json = GameState.model_dump_json

    def broken_dump_json(self: GameState, *args: Any, **kwargs: Any) -> str:
        data = json.loads(original_dump_json(self, *args, **kwargs))
        players = data.get("players")
        if isinstance(players, dict) and pid in players:
            players[pid]["trade_goods"] = 42
        return json.dumps(data)

    monkeypatch.setattr(GameState, "model_dump_json", broken_dump_json)
    probe = fuzz._Probe([table], web_data_every=1000, roundtrip_every=1000, reload_every=1)
    probe.start(table.state)
    with pytest.raises(AssertionError) as caught:
        probe(action)

    message = str(caught.value)
    assert f"save/load changes GameState fields: players.{pid}.trade_goods" in message
    assert "web-data[" in message and ".tg" in message


def test_volatile_web_data_fields_are_explicit_and_ignored() -> None:
    """Documented volatile fields do not cause a diff; real differences still are reported."""
    assert "chessClock" in WEB_DATA_VOLATILE_PATHS
    assert "gameState.turnStartedAt" in WEB_DATA_VOLATILE_PATHS
    before: dict[str, Any] = {
        "chessClock": {"playerId": "p1", "remainingMs": 1000},
        "gameState": {"turnStartedAt": None, "phase": "action"},
        "playerData": [{"tg": 0}],
    }
    volatile_only = deepcopy(before)
    volatile_only["chessClock"]["remainingMs"] = 999
    volatile_only["gameState"]["turnStartedAt"] = 12345.0

    assert web_data_differences("save/load", {"p1": before}, {"p1": volatile_only}) == []

    broken = deepcopy(before)
    broken["playerData"][0]["tg"] = 1
    problems = web_data_differences("save/load", {"p1": before}, {"p1": broken})

    assert problems == [
        "web-data[p1] differs after save/load: playerData[0].tg"
    ], problems


def test_split_heavy_flags_fire_at_their_own_periods(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--web-data-every`` / ``--roundtrip-every`` / ``--reload-every`` are independent."""
    table, pid = _probe_table(registry)
    action = act.PhaseNext(player_id=pid)
    fetch_calls: list[tuple[int, str]] = []
    current = {"step": 0}

    def fake_fetch(
        _table: BotTable, viewer: str
    ) -> tuple[dict[str, Any] | None, str | None]:
        fetch_calls.append((current["step"], viewer))
        return {"ok": True}, None

    roundtrip_calls: list[int] = []
    heavy_calls: list[bool] = []
    reload_calls: list[int] = []
    original_roundtrip = fuzz.roundtrip_state
    original_reload = fuzz.save_load_roundtrip
    original_check = Invariants.check

    def fake_roundtrip(state: GameState) -> GameState:
        roundtrip_calls.append(current["step"])
        return original_roundtrip(state)

    def fake_reload(table_arg: BotTable, state: GameState) -> tuple[GameState, Any]:
        reload_calls.append(current["step"])
        return original_reload(table_arg, state)

    def fake_check(self: Invariants, state: GameState, *, heavy: bool = True) -> list[str]:
        heavy_calls.append(heavy)
        return original_check(self, state, heavy=heavy)

    monkeypatch.setattr(fuzz, "fetch_web_data", fake_fetch)
    monkeypatch.setattr(fuzz, "roundtrip_state", fake_roundtrip)
    monkeypatch.setattr(fuzz, "save_load_roundtrip", fake_reload)
    monkeypatch.setattr(Invariants, "check", fake_check)

    def play(probe: Any, steps: int) -> Counter[int]:
        fetch_calls.clear()
        roundtrip_calls.clear()
        heavy_calls.clear()
        reload_calls.clear()
        probe.start(table.state)
        for step in range(1, steps + 1):
            current["step"] = step
            probe(action)
        return Counter(step for step, _viewer in fetch_calls)

    viewers = len(table.state.players)
    # web-data only, every 2 steps: one fetch per viewer on steps 2 and 4.
    counts = play(
        fuzz._Probe([table], web_data_every=2, roundtrip_every=1000, reload_every=0), 5
    )
    assert counts == {2: viewers, 4: viewers}
    assert roundtrip_calls == [] and reload_calls == []

    # round-trip only, every 2 steps: before + after fetch per viewer on steps 2 and 4.
    counts = play(
        fuzz._Probe([table], web_data_every=1000, roundtrip_every=2, reload_every=0), 5
    )
    assert roundtrip_calls == [2, 4]
    assert reload_calls == []
    assert counts == {2: 2 * viewers, 4: 2 * viewers}

    # reload only, every 3 steps: before + after fetch per viewer on step 3.
    counts = play(
        fuzz._Probe([table], web_data_every=1000, roundtrip_every=1000, reload_every=3), 4
    )
    assert reload_calls == [3]
    assert roundtrip_calls == []
    assert counts == {3: 2 * viewers}

    # independent periods at once: web-data 2, round-trip 3, reload off.
    counts = play(
        fuzz._Probe([table], web_data_every=2, roundtrip_every=3, reload_every=0), 4
    )
    assert roundtrip_calls == [3]
    assert counts == {2: viewers, 3: 2 * viewers, 4: viewers}

    # T-0763: thinning web-data alone keeps round-trip / heavy at the default period (1).
    probe = fuzz._Probe([table], web_data_every=50, reload_every=0)
    counts = play(probe, 3)
    assert probe.roundtrip_every == 1
    assert roundtrip_calls == [1, 2, 3]
    assert heavy_calls == [True, True, True]
    # Without the per-step round-trip oracle web-data would fetch nothing here (50 > 3).
    assert counts == {1: 2 * viewers, 2: 2 * viewers, 3: 2 * viewers}
