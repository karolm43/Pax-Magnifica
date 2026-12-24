"""Bot arena (T-0010): deterministic games, fair seating, invalid matches and the report.

One passive game move costs about half a second (the legal-move generator is still the slow
path, B5), so every game in this file is capped (``step_limit`` / ``max_rounds=1``). The
full-length run is the CLI's QA command, not a pytest case.
"""

from __future__ import annotations

import ast
import json
import random
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest

from src import config as project_config
from src.api.context import MAP_META_KEY as API_MAP_META_KEY
from src.arena import match as arena_match
from src.arena.config import (
    SEEN_FILE_VERSION,
    ArenaConfig,
    Contestant,
    parse_contestants,
    read_seen_file,
    write_seen_file,
)
from src.arena.match import (
    VALID_REASONS,
    ContestantStats,
    LoopGuard,
    Match,
    MatchResult,
    SeatRecord,
    arena_registry,
    arena_variants,
    match_from_dict,
    match_rng_seed,
    match_to_dict,
    play_match,
    rank_seats,
    replay_document,
    shared_wins,
)
from src.arena.report import build_report, render_text, report_dict, wilson_interval
from src.arena.tournament import build_matches, run_tournament
from src.core import elimination, variants
from src.core.event_store import MAP_META_KEY, EventStore
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.new_game import NewGameOptions, create_game
from src.core.setup_service import PlayerSetupInput
from src.engine import compute
from src.engine.actions import Action, TurnPass
from src.engine.compute import DecisionContext, DecisionRequest, DecisionResult

# --- Test-only algorithms (registered once per pytest process) --------------------------------


@compute.register_algorithm("arena_raises")
def _always_raises(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """Always raises: the arena must count the error and keep the game going (T-0010)."""
    raise RuntimeError("arena test failure")


def _illegal(action: Action) -> Action | None:
    """A copy of ``action`` with one field made bogus (the rules must reject it)."""
    for name in type(action).model_fields:
        if name in ("player_id", "kind"):
            continue
        value = getattr(action, name)
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            return action.model_copy(update={name: 999})
        if isinstance(value, str):
            return action.model_copy(update={name: "__arena_bogus__"})
    return None


_ARENA_MEMORIES: list[Any] = []
"""Memories the planner-like test algorithm was handed, in call order (T-0897)."""


@compute.register_algorithm("arena_planner_like")
def _planner_like(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """Hands back a sentinel memory; with one in hand the decision "follows the plan"."""
    _ARENA_MEMORIES.append(request.memory)
    if request.memory and len(_ARENA_MEMORIES) % 3 == 0:
        reason = "plan void: the board changed; new plan: test"  # a plan really voids
    elif request.memory:
        reason = "followed plan: test"
    else:
        reason = "new plan: test"
    return DecisionResult(
        order=tuple(range(len(request.legal))),
        algorithm=request.algorithm,
        state_seq=request.state_seq,
        memory="ARENA_MEMORY_SENTINEL",
        reason=reason,
    )


@compute.register_algorithm("arena_illegal")
def _illegal_first(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """Proposes an illegal composed move first; the safe default move still plays (T-0010)."""
    for action in request.legal:
        broken = _illegal(action)
        if broken is not None:
            return DecisionResult(order=(), algorithm="arena_illegal", actions=(broken,))
    return DecisionResult(order=tuple(range(len(request.legal))), algorithm="arena_illegal")


# --- Helpers ----------------------------------------------------------------------------------


def _config(tmp_path: Path, **overrides: Any) -> ArenaConfig:
    values: dict[str, Any] = {
        "contestants": (Contestant("first", "first"), Contestant("random", "random")),
        "games": 1,
        "seed": 1,
        "players": 3,
        "max_rounds": 2,
        "iterations": 1,
        "step_limit": 20,
        "jobs": 1,
        "out": tmp_path,
    }
    values.update(overrides)
    return ArenaConfig(**values)


def _empty_game(registry: Any, options: Any, rng: Any) -> tuple[GameState, HexGrid]:
    """A table with no players and no windows: the match stalls at once (invalid)."""
    return GameState(), HexGrid.from_placements([])


def _game_with_an_eliminated_seat(
    registry: Any, options: Any, rng: Any
) -> tuple[GameState, HexGrid]:
    """A real game that ends at once (a winner) with p3 already eliminated (T-0028)."""
    state, grid = create_game(registry, options, rng)
    state.players["p1"].victory_points = 3
    elimination.eliminate(state, registry, "p3")
    state.winner_id = "p1"
    return state, grid


def _result(
    *,
    seed: int = 1,
    start: int = 0,
    rotation: int = 0,
    factions: tuple[str, str, str] = ("alpha", "beta", "gamma"),
    labels: tuple[str, str, str] = ("a", "b", "a"),
    vps: tuple[int, int, int] = (0, 0, 0),
    ranks: tuple[float, float, float] = (2.0, 2.0, 2.0),
    wins: tuple[float, float, float] = (1 / 3, 1 / 3, 1 / 3),
    reason: str = "max_rounds",
    valid: bool = True,
) -> MatchResult:
    """A hand-built match result (report aggregation without a slow game)."""
    seats = [
        SeatRecord(
            player_id=f"p{index + 1}",
            label=label,
            algorithm=label,
            params={},
            faction=faction,
        )
        for index, (label, faction) in enumerate(zip(labels, factions, strict=True))
    ]
    players = [f"p{index + 1}" for index in range(len(seats))]
    return MatchResult(
        seed=seed,
        start=start,
        rotation=rotation,
        factions=list(factions),
        seats=seats,
        valid=valid,
        reason=reason,
        detail="",
        winner=None,
        winner_player=None,
        rounds=2,
        steps=10,
        seat_vps=dict(zip(players, vps, strict=True)),
        seat_ranks=dict(zip(players, ranks, strict=True)),
        seat_wins=dict(zip(players, wins, strict=True)),
        stats={},
        seconds=0.0,
    )


# --- Parsing and fair seating -----------------------------------------------------------------


def test_parse_contestants() -> None:
    known = {"first", "random"}

    parsed = parse_contestants("random,first", known_algorithms=known)
    assert [(c.label, c.algorithm, c.params) for c in parsed] == [
        ("random", "random", {}),
        ("first", "first", {}),
    ]

    parsed = parse_contestants("fast=random,slow=first", known_algorithms=known)
    assert [(c.label, c.algorithm) for c in parsed] == [
        ("fast", "random"),
        ("slow", "first"),
    ]

    parsed = parse_contestants("greedy=random:depth=3,width=2", known_algorithms=known)
    assert len(parsed) == 1
    assert parsed[0].label == "greedy"
    assert parsed[0].params == {"depth": 3, "width": 2}

    # ``;`` always starts a new contestant, even after a comma-separated parameter list.
    parsed = parse_contestants("greedy=random:depth=3;random", known_algorithms=known)
    assert [c.label for c in parsed] == ["greedy", "random"]

    # A ``label=name`` segment whose value is a registered algorithm starts a contestant.
    parsed = parse_contestants("greedy=random:depth=3,first", known_algorithms=known)
    assert [c.label for c in parsed] == ["greedy", "first"]

    with pytest.raises(ValueError, match="unique"):
        parse_contestants("a=random,a=first", known_algorithms=known)
    with pytest.raises(ValueError, match="key=value"):
        parse_contestants("random:depth", known_algorithms=known)


def test_lineups_and_rotations_share_the_seats_equally(tmp_path: Path) -> None:
    # 2 contestants over 3 seats: one round-robin line-up gives A two seats in every match, so
    # the second line-up (starting from B) is played too: 2 line-ups x 3 rotations per seed.
    config = _config(
        tmp_path,
        contestants=(Contestant("a", "first"), Contestant("b", "random")),
        players=3,
        games=2,
    )
    matches = build_matches(config)
    assert config.lineup_starts() == [0, 1]
    assert len(matches) == config.games * config.matches_per_seed()
    assert len(matches) == 2 * 2 * 3
    assert len({match.name for match in matches}) == len(matches)

    # Factions belong to the base seed: every line-up and rotation plays the same seats.
    factions_by_seed = {match.seed: match.factions for match in matches}
    assert len(factions_by_seed) == config.games
    assert all(len(f) == 3 and len(set(f)) == 3 for f in factions_by_seed.values())

    # Over one base seed every contestant holds the same number of seats at every seat index.
    seats = Counter(
        (match.seed, contestant.label, index)
        for match in matches
        for index, contestant in enumerate(match.contestants)
    )
    for seed in factions_by_seed:
        for label in ("a", "b"):
            per_seat = [seats[(seed, label, index)] for index in range(3)]
            assert per_seat == [3, 3, 3], (seed, label, per_seat)

    # A divisible line-up needs no extra start (2 contestants over 4 seats).
    divisible = _config(
        tmp_path,
        contestants=(Contestant("a", "first"), Contestant("b", "random")),
        players=4,
        games=1,
    )
    assert divisible.lineup_starts() == [0]
    four = build_matches(divisible)
    assert len(four) == 4
    totals = Counter(contestant.label for match in four for contestant in match.contestants)
    assert totals == {"a": 8, "b": 8}

    with pytest.raises(ValueError, match="at most one contestant per seat"):
        _config(
            tmp_path,
            contestants=(
                Contestant("a", "first"),
                Contestant("b", "random"),
                Contestant("c", "random"),
                Contestant("d", "random"),
            ),
            players=3,
        ).validate({"first", "random"})


# --- Determinism and the worker pool -----------------------------------------------------------


def test_same_config_twice_gives_the_same_game(tmp_path: Path) -> None:
    # A complete round costs ~65 moves and the legal-move generator is still slow (B5), so the
    # comparison runs 40 moves of a 2-round game: every decision and the final VP must match.
    config = _config(tmp_path, max_rounds=2, step_limit=40)
    match = build_matches(config)[0]

    first = play_match(config, match)
    second = play_match(config, match)

    assert first.outcome() == second.outcome()


def test_jobs_one_and_two_agree(tmp_path: Path) -> None:
    config = _config(tmp_path, games=1, players=3, step_limit=15)
    one = run_tournament(replace(config, jobs=1))
    two = run_tournament(replace(config, jobs=2))

    assert [result.outcome() for result in one] == [result.outcome() for result in two]
    assert [result.seed for result in one] == [match.seed for match in build_matches(config)]


# --- Content set of the run (T-0079) -----------------------------------------------------------


def test_default_run_plays_the_official_set(tmp_path: Path) -> None:
    config = _config(tmp_path, step_limit=5)
    assert config.content == "official"
    assert config.content_set() == variants.OFFICIAL

    match = build_matches(config)[0]
    assert match.content_set == variants.OFFICIAL
    registry = arena_registry(match.content_set)
    assert registry.content_set == variants.OFFICIAL
    assert registry.variant_plan.deck_cards == {}  # no PAX decks on the official set
    assert registry.variant_replaced == {}

    result = play_match(config, match)
    assert result.content_set == variants.OFFICIAL
    data = report_dict(build_report(config, [result]))
    assert data["summary"]["content"] == "official"
    assert data["summary"]["content_sets"] == {variants.OFFICIAL: 1}


def test_a_pax_match_builds_the_pax_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A short PAX bot match completes without errors and reports ``pax-1.1``."""
    seen: list[tuple[str, str]] = []
    real_create = create_game

    def capture(registry: Any, options: Any, rng: Any) -> tuple[GameState, HexGrid]:
        seen.append((registry.content_set, options.content_set))
        return real_create(registry, options, rng)

    monkeypatch.setattr("src.arena.match.create_game", capture)
    config = _config(tmp_path, content="pax", max_rounds=1, step_limit=8)
    assert config.content_set() == variants.PAX

    match = build_matches(config)[0]
    assert match.content_set == variants.PAX
    registry = arena_registry(match.content_set)
    assert registry.content_set == variants.PAX
    assert registry.variant_plan.deck_cards["relic"]  # the PAX relic deck is really there

    result = play_match(config, match)

    assert seen == [(variants.PAX, variants.PAX)]
    assert result.content_set == variants.PAX
    assert result.reason != "error"  # the short match stopped on a cap, not on a crash
    assert result.stats["first"].errors == 0
    assert result.stats["random"].errors == 0

    report = build_report(config, [result])
    assert [section.content_set for section in report.content_sets] == [variants.PAX]
    text = render_text(report)
    assert "Content: pax" in text
    assert f"{variants.PAX}:" in text
    data = report_dict(report)
    assert data["summary"]["content"] == "pax"
    assert data["summary"]["content_sets"] == {variants.PAX: 1}
    assert [section["content_set"] for section in data["content_sets"]] == [variants.PAX]


def test_unknown_content_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="--content"):
        _config(tmp_path, content="bsp").validate({"first", "random"})


def test_match_content_set_survives_the_report_roundtrip() -> None:
    match = Match(
        seed=1,
        start=0,
        rotation=0,
        factions=("sol",),
        contestants=(Contestant("a", "first"),),
        content_set=variants.PAX,
    )
    assert match_from_dict(match_to_dict(match)) == match


def test_report_splits_statistics_per_content_set(tmp_path: Path) -> None:
    """A report built from both sets keeps every match in its own section (T-0079)."""
    config = _config(
        tmp_path,
        contestants=(Contestant("a", "first"), Contestant("b", "random")),
        players=3,
    )
    official = _result(
        labels=("a", "b", "a"),
        vps=(3, 2, 1),
        ranks=(1.0, 2.0, 3.0),
        wins=(1.0, 0.0, 0.0),
        reason="winner",
    )
    pax = replace(
        _result(seed=2, labels=("a", "b", "a"), reason="max_rounds"),
        content_set=variants.PAX,
    )

    report = build_report(config, [official, pax])

    sections = {section.content_set: section for section in report.content_sets}
    assert list(sections) == [variants.OFFICIAL, variants.PAX]  # stable, alphabetical
    assert sections[variants.OFFICIAL].matches == 1
    assert sections[variants.OFFICIAL].by_victory == 1
    assert sections[variants.PAX].matches == 1
    assert sections[variants.PAX].at_round_cap == 1
    assert {row.label: row.seats for row in sections[variants.PAX].rows} == {"a": 2, "b": 1}

    data = report_dict(report)
    assert data["summary"]["content_sets"] == {variants.OFFICIAL: 1, variants.PAX: 1}
    assert [row["label"] for row in data["content_sets"][1]["contestants"]] == ["a", "b"]
    text = render_text(report)
    assert "official: 1 match(es), 1 valid" in text
    assert f"{variants.PAX}: 1 match(es), 1 valid" in text


# --- Counters for broken algorithms -----------------------------------------------------------


def test_algorithm_error_is_counted_and_the_game_goes_on(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        contestants=(
            Contestant("broken", "arena_raises"),
            Contestant("first", "first"),
        ),
        max_rounds=1,
        step_limit=15,
    )
    result = play_match(config, build_matches(config)[0])

    assert result.steps > 0
    assert result.reason == "step_limit"  # it played on, it did not die of an error
    assert result.stats["broken"].errors > 0
    assert result.stats["broken"].fallbacks > 0
    assert result.stats["broken"].decisions > 0
    assert result.stats["first"].errors == 0


def test_illegal_composed_moves_are_counted(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        contestants=(
            Contestant("illegal", "arena_illegal"),
            Contestant("first", "first"),
        ),
        max_rounds=1,
        step_limit=15,
    )
    result = play_match(config, build_matches(config)[0])

    assert result.steps > 0
    assert result.reason == "step_limit"  # the safe default move kept the game going
    assert result.stats["illegal"].rejected_composed > 0
    assert result.stats["illegal"].examples


# --- Ties, the VP target and the loop guard ---------------------------------------------------


def test_a_round_cap_tie_shares_rank_and_win() -> None:
    registry = arena_match.arena_registry()
    state, _grid = create_game(
        registry,
        NewGameOptions(
            players=cast(
                "Sequence[PlayerSetupInput]",
                [
                    arena_match.Seat(player_id=f"p{index + 1}", faction_id=faction)
                    for index, faction in enumerate(("arborec", "sol", "hacan"))
                ],
            ),
            random_map=True,
            variant_ids=arena_variants()[0],
            agenda_variant=arena_variants()[1],
        ),
        random.Random(1),
    )

    ranks = rank_seats(state)
    wins = shared_wins(state)
    assert ranks == {"p1": 2.0, "p2": 2.0, "p3": 2.0}  # no fake first place
    assert wins == {"p1": 1 / 3, "p2": 1 / 3, "p3": 1 / 3}

    state.players["p1"].victory_points = 3
    assert rank_seats(state) == {"p1": 1.0, "p2": 2.5, "p3": 2.5}
    assert shared_wins(state) == {"p1": 1.0, "p2": 0.0, "p3": 0.0}

    state.winner_id = "p1"  # a real engine winner keeps a full win
    assert shared_wins(state)["p1"] == 1.0


def test_the_engine_gets_the_vp_target_and_a_pinned_rng_seed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    created: list[GameState] = []
    real_create = create_game

    def capture(registry: Any, options: Any, rng: Any) -> tuple[GameState, HexGrid]:
        state, grid = real_create(registry, options, rng)
        created.append(state)
        return state, grid

    monkeypatch.setattr("src.arena.match.create_game", capture)
    config = _config(tmp_path, vp=3, step_limit=5)
    match = build_matches(config)[0]
    play_match(config, match)

    assert created[0].vps_to_win == 3  # the engine ends the game itself
    assert created[0].rng_seed == match_rng_seed(match.seed) != 0  # no ``secrets`` dice seed
    assert "vp" not in VALID_REASONS


def test_loop_guard_stops_a_no_op_repeat() -> None:
    guard = LoopGuard(limit=3)
    action = TurnPass(player_id="p1")
    state = GameState()

    assert guard.record("p1", action, state, state) is False
    assert guard.record("p1", action, state, state) is False
    assert guard.record("p1", action, state, state) is True

    # Another seat or a state that actually changes is progress, not a loop.
    reset = LoopGuard(limit=3)
    assert reset.record("p1", action, state, state) is False
    assert reset.record("p2", action, state, state) is False
    assert reset.record("p2", action, state, state) is False
    assert reset.record("p2", action, state, state) is True

    changed = GameState(round_number=2)
    reset = LoopGuard(limit=2)
    assert reset.record("p1", action, state, state) is False
    assert reset.record("p1", action, state, changed) is False
    assert reset.record("p1", action, state, changed) is False
    assert reset.record("p1", action, state, state) is True


# --- Invalid matches, failure files and replay ------------------------------------------------


def test_forced_stall_is_an_invalid_match_with_a_failure_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("src.arena.match.create_game", _empty_game)
    config = _config(tmp_path, step_limit=30)
    match = build_matches(config)[0]

    result = play_match(config, match)

    assert not result.valid
    assert result.reason == "stalled"
    assert result.winner is None
    assert result.failure_file is not None
    document = json.loads(Path(result.failure_file).read_text(encoding="utf-8"))
    assert document["kind"] == "arena_failure"
    assert document["reason"] == "stalled"
    assert document["last_actions"] == []
    assert document["pre_state"] is not None
    assert document["state"] is not None
    assert "waits" in document
    assert document["match"]["seed"] == match.seed
    assert document["match"]["start"] == match.start

    report = build_report(config, [result])
    assert report.invalid == [result]
    data = report_dict(report)
    assert data["summary"]["invalid"] == 1
    assert data["invalid"][0]["reason"] == "stalled"

    replayed_config, replayed_match = replay_document(Path(result.failure_file))
    assert replayed_match == match
    replayed = play_match(replayed_config, replayed_match)
    assert replayed.reason == "stalled"
    assert not replayed.valid


# --- Statistics -------------------------------------------------------------------------------


def test_wilson_interval_against_known_values() -> None:
    low, high = wilson_interval(5, 10)
    assert low == pytest.approx(0.2366, abs=1e-4)
    assert high == pytest.approx(0.7634, abs=1e-4)

    low, high = wilson_interval(0, 10)
    assert low == pytest.approx(0.0)
    assert high == pytest.approx(0.2775, abs=1e-4)

    # Shared wins are fractional and accepted as such.
    assert wilson_interval(1.0, 4) == wilson_interval(1, 4)
    low, high = wilson_interval(2.5, 10)  # 2.5 shared wins out of 10 seats
    assert low < 0.25 < high
    assert wilson_interval(0, 0) == (0.0, 1.0)


def test_report_counts_per_seat_and_shared_ties(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        contestants=(Contestant("a", "first"), Contestant("b", "random")),
        players=3,
    )
    # Match 1: a real winner (a's seat 1). Match 2: a round-cap tie, split 1/3 each.
    won = _result(
        labels=("a", "b", "a"),
        vps=(3, 2, 1),
        ranks=(1.0, 2.0, 3.0),
        wins=(1.0, 0.0, 0.0),
        reason="winner",
    )
    tied = _result(rotation=1, labels=("a", "b", "a"), reason="max_rounds")

    report = build_report(config, [won, tied])
    rows = {row.label: row for row in report.rows}
    assert rows["a"].seats == 4  # two seats in each match
    assert rows["b"].seats == 2
    assert rows["a"].wins == pytest.approx(1.0 + 2 / 3)
    assert rows["b"].wins == pytest.approx(1 / 3)
    assert rows["a"].fair_share == pytest.approx(1 / 3)
    assert rows["a"].avg_rank == pytest.approx((1.0 + 3.0 + 2.0 + 2.0) / 4)
    assert rows["b"].avg_rank == pytest.approx((2.0 + 2.0) / 2)

    pair = report.pairs[0]
    assert (pair.above, pair.below) == ("a", "b")
    assert pair.pairs == 4  # two a-seats x one b-seat, in two matches
    # The real winner's seat finished above b's seat (1); the round-cap tie gives both a-seats
    # half against b's seat (2 x 0.5) - a tie is not a loss for either side.
    assert pair.wins == pytest.approx(2.0)

    assert report.by_victory == 1
    assert report.at_round_cap == 1
    text = render_text(report)
    assert "Fair share per seat" in text
    assert "Ended by victory: 1, at the round cap: 1" in text


def test_a_pairwise_tie_counts_half_for_each_side(tmp_path: Path) -> None:
    """A round cap with equal ranks: each seat pair is a draw, not a loss for both players."""
    config = _config(
        tmp_path,
        contestants=(Contestant("a", "first"), Contestant("b", "random")),
        players=3,
    )
    tied = _result(labels=("a", "b", "a"), reason="max_rounds")  # ranks 2.0 for all seats

    report = build_report(config, [tied])

    pair = report.pairs[0]
    assert pair.pairs == 2  # two a-seats x one b-seat
    assert pair.wins == pytest.approx(1.0)  # 0.5 + 0.5
    assert pair.rate == pytest.approx(0.5)
    assert "a over b: 1/2 seat pairs (50.0%)" in render_text(report)


# --- Saving, layer guard and the map key ------------------------------------------------------


def test_saved_game_opens_with_the_map(tmp_path: Path) -> None:
    config = _config(tmp_path, save_games=True, max_rounds=1, step_limit=10)
    match = build_matches(config)[0]

    result = play_match(config, match)

    assert result.save_file is not None
    store = EventStore(Path(result.save_file))
    try:
        state = store.current()
        assert state is not None
        assert store.history_size() == result.steps + 1  # the start plus one entry per step
        raw = store.get_meta(MAP_META_KEY)
        assert raw is not None
        grid = HexGrid.from_placements(json.loads(raw))
        assert grid.positions
    finally:
        store.close()


def test_arena_does_not_import_api() -> None:
    arena = project_config.PROJECT_ROOT / "src" / "arena"
    forbidden = ("src.api", "fastapi", "tests")
    offenders: dict[str, list[str]] = {}
    for path in arena.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                found.add(node.module)
                found.update(f"{node.module}.{alias.name}" for alias in node.names)
        bad = sorted(
            name
            for name in found
            if any(name == module or name.startswith(f"{module}.") for module in forbidden)
        )
        if bad:
            offenders[str(path.relative_to(arena))] = bad
    assert offenders == {}


def test_map_meta_key_is_the_same_in_core_and_api() -> None:
    assert MAP_META_KEY == API_MAP_META_KEY


def test_match_keeps_the_seat_map_for_the_report(tmp_path: Path) -> None:
    config = _config(tmp_path, step_limit=5)
    match = build_matches(config)[0]
    result = play_match(config, match)

    assert [seat.player_id for seat in result.seats] == list(match.player_ids)
    assert [seat.faction for seat in result.seats] == list(match.factions)
    assert isinstance(result.match, Match)
    assert result.match.factions == match.factions
    assert result.match.start == match.start


# --- Eliminated seats and a report that must never lose the tournament ------------------------


def test_an_eliminated_seat_keeps_its_row_and_never_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-0028: an eliminated player left ``state.players`` and the whole report died on a
    ``KeyError``; the seat now counts as played with 0 VP, the shared last rank and no win."""
    monkeypatch.setattr("src.arena.match.create_game", _game_with_an_eliminated_seat)
    config = _config(tmp_path, step_limit=5)
    match = build_matches(config)[0]

    result = play_match(config, match)

    assert result.valid and result.reason == "winner"
    assert result.winner == "first"  # p1's contestant label
    assert set(result.seat_vps) == {"p1", "p2", "p3"}
    assert result.seat_vps["p3"] == 0
    assert result.seat_wins["p3"] == 0.0
    # p1 is the winner (3 VP); p2 and the eliminated p3 share the last rank.
    assert result.seat_ranks == {"p1": 1.0, "p2": 2.5, "p3": 2.5}

    report = build_report(config, [result])
    rows = {row.label: row for row in report.rows}
    assert rows["first"].seats == 2  # p1 and the eliminated p3
    assert rows["random"].seats == 1
    assert rows["first"].wins == pytest.approx(1.0)
    assert rows["first"].avg_vp == pytest.approx(1.5)  # 3 VP + 0 VP over two seats
    data = report_dict(report)
    assert data["summary"]["valid"] == 1
    assert set(data["matches"][0]["seat_vps"]) == {"p1", "p2", "p3"}
    assert "Invalid matches: 0" in render_text(report)


def test_a_failing_report_keeps_the_raw_match_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """T-0028: the results are on disk before the report is aggregated; a report crash keeps
    that file and says where it is instead of losing a 45-minute tournament."""
    from src.arena import __main__ as arena_cli
    from src.arena import report as report_module

    config = _config(tmp_path, step_limit=5)
    result = play_match(config, build_matches(config)[0])

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise KeyError("p2")

    monkeypatch.setattr(report_module, "build_report", boom)

    code = arena_cli._publish_report(config, [result], tmp_path / "report.json")

    assert code == 1
    assert not (tmp_path / "report.json").exists()
    raw = sorted(tmp_path.glob("raw_*.json"))
    assert len(raw) == 1
    document = json.loads(raw[0].read_text(encoding="utf-8"))
    assert document["kind"] == "arena_raw_results"
    assert [seat["player_id"] for seat in document["matches"][0]["seats"]] == [
        "p1",
        "p2",
        "p3",
    ]
    assert str(raw[0]) in capsys.readouterr().err
    # The recovery file is itself a replayable arena document.
    replay_config, replay_match = replay_document(raw[0])
    assert replay_match.seed == result.seed
    assert replay_config.players == config.players


# --- Novelty seen feed (T-0733) ---------------------------------------------------------------


def test_arena_passes_seen_only_to_novelty_contestants(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests: list[tuple[str, dict[str, Any]]] = []
    original_decide = compute.decide

    def recording_decide(
        request: DecisionRequest, context: DecisionContext
    ) -> DecisionResult:
        requests.append((request.observation.player_id, dict(request.params)))
        return original_decide(request, context)

    monkeypatch.setattr(compute, "decide", recording_decide)
    seen_path = tmp_path / "seen.json"
    write_seen_file(seen_path, ["move:phase:ACTION|tactical_activate"])
    contestants = (
        Contestant("novelty", "greedy", {"novelty": 1}),
        Contestant("plain", "greedy"),
        Contestant("random", "random"),
    )
    config = _config(
        tmp_path,
        contestants=contestants,
        iterations=1,
        step_limit=15,
        seen_file=seen_path,
    )
    match = Match(
        seed=1,
        start=0,
        rotation=0,
        factions=("sol", "hacan", "xxcha"),
        contestants=contestants,
    )

    result = play_match(config, match)

    assert result.steps > 0
    by_seat: dict[str, list[dict[str, Any]]] = {}
    for player_id, params in requests:
        by_seat.setdefault(player_id, []).append(params)
    assert by_seat.get("p1"), requests
    assert by_seat.get("p2"), requests
    assert all("seen" in params for params in by_seat["p1"])
    assert all(isinstance(params["seen"], list) for params in by_seat["p1"])
    assert all("seen" not in params for params in by_seat["p2"])
    assert all("seen" not in params for params in by_seat["p3"])
    assert any(entry.startswith("move:") for entry in result.seen)
    entries, warning = read_seen_file(seen_path)
    assert warning is None
    assert set(entries) <= set(result.seen) | {"move:phase:ACTION|tactical_activate"}
    assert json.loads(seen_path.read_text(encoding="utf-8"))["version"] == SEEN_FILE_VERSION


def test_arena_failure_file_stores_seen_and_replay_uses_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen_path = tmp_path / "seen.json"
    initial = ["move:phase:ACTION|tactical_activate"]
    write_seen_file(seen_path, initial)
    contestants = (
        Contestant("novelty", "greedy", {"novelty": 1}),
        Contestant("random", "random"),
    )
    config = _config(
        tmp_path,
        contestants=contestants,
        iterations=1,
        step_limit=4,
        seen_file=seen_path,
    )
    match = Match(
        seed=1,
        start=0,
        rotation=0,
        factions=("sol", "hacan", "xxcha"),
        contestants=(contestants[0], contestants[1], contestants[1]),
    )
    result = play_match(config, match)

    assert not result.valid and result.reason == "step_limit"
    assert result.failure_file is not None
    document = json.loads(Path(result.failure_file).read_text(encoding="utf-8"))
    assert document["seen"] == initial

    # The match merged its reached moves into the shared file; replay must still start from the
    # document's stored input, not from the now-larger file.
    reached, _warning = read_seen_file(seen_path)
    assert len(reached) >= len(initial)
    replayed_config, replayed_match = replay_document(Path(result.failure_file))
    assert replayed_config.seen_input == tuple(initial)
    replayed = play_match(replayed_config, replayed_match)
    assert replayed.reason == result.reason


def test_arena_old_failure_without_seen_replays_without_seen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    contestants = (
        Contestant("novelty", "greedy", {"novelty": 1}),
        Contestant("random", "random"),
    )
    config = _config(
        tmp_path,
        contestants=contestants,
        iterations=1,
        step_limit=3,
    )
    match = Match(
        seed=1,
        start=0,
        rotation=0,
        factions=("sol", "hacan", "xxcha"),
        contestants=(contestants[0], contestants[1], contestants[1]),
    )
    result = play_match(config, match)
    assert result.failure_file is not None
    document = json.loads(Path(result.failure_file).read_text(encoding="utf-8"))
    assert "seen" in document
    # Simulate a pre-T-0733 failure file: no "seen" key and no new config keys.
    document.pop("seen", None)
    document["config"].pop("seen_file", None)
    document["config"].pop("disable_seen", None)
    old_path = tmp_path / "old_failure.json"
    old_path.write_text(json.dumps(document), encoding="utf-8")

    replayed_config, replayed_match = replay_document(old_path)
    assert replayed_config.disable_seen is True
    requests: list[DecisionRequest] = []
    original_decide = compute.decide

    def recording_decide(
        request: DecisionRequest, context: DecisionContext
    ) -> DecisionResult:
        requests.append(request)
        return original_decide(request, context)

    monkeypatch.setattr(compute, "decide", recording_decide)
    replayed = play_match(replayed_config, replayed_match)

    assert replayed.reason == "step_limit"
    assert requests
    assert all("seen" not in request.params for request in requests)


def test_arena_replay_of_legacy_replay_keeps_novelty_off(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    contestants = (
        Contestant("novelty", "greedy", {"novelty": 1}),
        Contestant("random", "random"),
    )
    config = _config(
        tmp_path,
        contestants=contestants,
        iterations=1,
        step_limit=3,
    )
    match = Match(
        seed=1,
        start=0,
        rotation=0,
        factions=("sol", "hacan", "xxcha"),
        contestants=(contestants[0], contestants[1], contestants[1]),
    )
    result = play_match(config, match)
    assert result.failure_file is not None
    document = json.loads(Path(result.failure_file).read_text(encoding="utf-8"))
    # A pre-T-0733 failure file: no "seen" key and no new config keys.
    document.pop("seen", None)
    document["config"].pop("seen_file", None)
    document["config"].pop("disable_seen", None)
    old_path = tmp_path / "old_failure.json"
    old_path.write_text(json.dumps(document), encoding="utf-8")

    requests: list[DecisionRequest] = []
    decisions: list[tuple[bool, int, tuple[Action, ...]]] = []
    original_decide = compute.decide

    def recording_decide(
        request: DecisionRequest, context: DecisionContext
    ) -> DecisionResult:
        requests.append(request)
        decision = original_decide(request, context)
        decisions.append(("seen" in request.params, decision.index, decision.actions))
        return decision

    monkeypatch.setattr(compute, "decide", recording_decide)

    first_config, first_match = replay_document(old_path)
    assert first_config.disable_seen is True
    first = play_match(first_config, first_match)
    assert first.reason == "step_limit"
    assert first.failure_file is not None
    assert requests and all("seen" not in request.params for request in requests)
    first_decisions = list(decisions)

    requests.clear()
    decisions.clear()
    second_config, second_match = replay_document(Path(first.failure_file))
    assert second_config.disable_seen is True
    second = play_match(second_config, second_match)
    assert second.reason == "step_limit"
    assert requests
    assert all("seen" not in request.params for request in requests)
    assert decisions == first_decisions


def test_arena_corrupt_seen_file_is_reported_not_crashing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen_path = tmp_path / "seen.json"
    seen_path.write_text("{broken", encoding="utf-8")
    contestants = (
        Contestant("novelty", "greedy", {"novelty": 1}),
        Contestant("random", "random"),
    )
    config = _config(
        tmp_path,
        contestants=contestants,
        iterations=1,
        step_limit=3,
        seen_file=seen_path,
    )
    match = Match(
        seed=1,
        start=0,
        rotation=0,
        factions=("sol", "hacan", "xxcha"),
        contestants=(contestants[0], contestants[1], contestants[1]),
    )

    result = play_match(config, match)

    assert result.reason == "step_limit"
    assert "not valid JSON" in capsys.readouterr().err
    assert json.loads(seen_path.read_text(encoding="utf-8"))["version"] == SEEN_FILE_VERSION


# --- Plan following counters and reasons (T-0897, R65 65.11) -----------------------------------


def test_arena_counts_followed_plans_and_threads_the_memory(tmp_path: Path) -> None:
    _ARENA_MEMORIES.clear()
    contestants = (
        Contestant("planlike", "arena_planner_like"),
        Contestant("first", "first"),
    )
    config = _config(tmp_path, contestants=contestants, step_limit=25)
    result = play_match(config, build_matches(config)[0])

    stats = result.stats["planlike"]
    assert stats.planned_decisions > 0  # later decisions of the seat followed the plan
    assert stats.voided_plans > 0  # and some of those plans really became void en route
    assert any(memory is not None for memory in _ARENA_MEMORIES)  # the memory was handed back

    report = build_report(config, [result])
    row = next(entry for entry in report.rows if entry.label == "planlike")
    assert row.planned_decisions == stats.planned_decisions
    assert row.voided_plans == stats.voided_plans
    data = next(
        entry for entry in report_dict(report)["contestants"] if entry["label"] == "planlike"
    )
    assert data["planned_decisions"] == stats.planned_decisions
    assert data["voided_plans"] == stats.voided_plans
    assert "plan%" in render_text(report)


def test_the_report_propagates_voided_plan_counts(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        contestants=(Contestant("a", "first"), Contestant("b", "random")),
    )
    result = _result(labels=("a", "b", "a"))
    result.stats = {
        "a": ContestantStats(decisions=10, planned_decisions=4, voided_plans=2),
        "b": ContestantStats(decisions=5),
    }

    report = build_report(config, [result])
    rows = {row.label: row for row in report.rows}

    assert rows["a"].planned_decisions == 4
    assert rows["a"].voided_plans == 2
    assert rows["b"].planned_decisions == 0 and rows["b"].voided_plans == 0
    assert "40.0%" in render_text(report)  # 4 of 10 decisions followed a plan


def test_a_failure_file_carries_reasons_but_never_the_memory(tmp_path: Path) -> None:
    _ARENA_MEMORIES.clear()
    contestants = (
        Contestant("planlike", "arena_planner_like"),
        Contestant("first", "first"),
    )
    config = _config(tmp_path, contestants=contestants, step_limit=4)
    result = play_match(config, build_matches(config)[0])

    assert not result.valid and result.failure_file is not None
    text = Path(result.failure_file).read_text(encoding="utf-8")
    document = json.loads(text)

    assert document["contestant_stats"]["planlike"]["reasons"]
    assert "ARENA_MEMORY_SENTINEL" not in text  # the memory itself is never written
    assert "memory" not in document["contestant_stats"]["planlike"]
