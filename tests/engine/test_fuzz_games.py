"""Mały zestaw fuzzera (``tests/engine/fuzz.py``): losowe partie botów nie wysypują się.

Duża próba poza pytest: ``uv run python -m tests.engine.fuzz --games 300``. Tu kilka stałych
ziaren (powtarzalnie). Luki znalezione fuzzerem mają osobne testy celowane
(``test_actions_parity``: produkcja z Construction, okno FLEET_POOL).
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from src.core import variants
from src.core.registry import StaticDataRegistry
from tests.engine.driver import BotTable
from tests.engine.fuzz import (
    GameResult,
    check_invariants,
    load_corpus,
    main,
    playable_factions,
    record_failures,
    run_game,
)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.mark.parametrize("seed", [1, 2, 11, 125])
def test_random_bots_game_survives(registry: StaticDataRegistry, seed: int) -> None:
    # 2 rundy: smoke w zwykłym zestawie ma być szybki; duża próba poza pytest.
    result = run_game(registry, seed, rounds=2)

    assert result.failure is None, result.failure
    assert result.rounds == 2
    # The generator's default move must be one core accepts (audit H9: rejection stats).
    assert dict(result.first_rejected) == {}, result.first_rejected_examples


def test_a_seed_reproduces_the_whole_game(registry: StaticDataRegistry) -> None:
    """``/game/new`` takes the seed too, so the same seed replays the same game (audit H9)."""
    first = run_game(registry, 2, rounds=2, scenario="random")
    second = run_game(registry, 2, rounds=2, scenario="random")

    assert first.failure is None and second.failure is None
    assert (first.steps, first.factions, first.map_string) == (
        second.steps, second.factions, second.map_string
    )
    assert first.kinds == second.kinds


def test_rounds_below_one_are_rejected(registry: StaticDataRegistry) -> None:
    """``--rounds 0`` ended a game before it started, so a corpus replay was always 'OK'."""
    with pytest.raises(ValueError, match="rounds"):
        run_game(registry, 1, rounds=0)


def test_corpus_entry_without_rounds_uses_the_scenario_default() -> None:
    results = [
        GameResult(
            seed=9, factions=[], scenario="combat", failure="boom",
            resolved={"rounds": 6}, params={"scenario": "combat", "rounds": None, "illegal": 0.2},
        )
    ]
    path = Path(tempfile.mkdtemp()) / "seeds.json"

    assert record_failures(results, None, path) == 1

    entry = load_corpus(path)[0]
    assert entry["rounds"] == 6  # the resolved count, never 0
    assert entry["params"] == {"illegal": 0.2}


def test_replay_file_reruns_a_bundle(registry: StaticDataRegistry) -> None:
    bundle = Path(tempfile.mkdtemp()) / "bundle.json"
    bundle.write_text(
        json.dumps({
            "seed": 2, "scenario": "random",
            "params": {"scenario": "random", "rounds": None},
            "resolved": {"rounds": 2},
        }),
        encoding="utf-8",
    )

    assert main(["--replay-file", str(bundle), "--out", str(bundle.parent)]) == 0


def test_fuzz_pool_is_the_setup_pool(registry: StaticDataRegistry) -> None:
    pool = playable_factions(registry)

    assert "sol" in pool
    assert "neutral" not in pool


@pytest.mark.parametrize("seed", [1, 2])
def test_pax_bots_game_survives(pax_registry: StaticDataRegistry, seed: int) -> None:
    """PAX 1.0 cards, decks and errata go through the same fuzz invariants (T-0184)."""
    result = run_game(
        pax_registry, seed, rounds=2, scenario="mixed", content_set=variants.PAX
    )

    assert result.failure is None, result.failure
    assert result.rounds == 2
    assert result.content_set == variants.PAX
    assert dict(result.first_rejected) == {}, result.first_rejected_examples


def test_pax_fuzz_game_runs_on_the_pax_content_set(pax_registry: StaticDataRegistry) -> None:
    """The driver really opens a ``pax-1.0`` game: state and deck carry PAX components."""
    table = BotTable(pax_registry, ["sol", "hacan", "xxcha"], seed=3, pax=True)

    state = table.state
    assert state.decks.content_set == variants.PAX
    assert state.decks.pax_shard_copies is not None
    # At least one relic the PAX manifest replaced/added is in the PAX relic deck (the deck ids
    # are official where the erratum overwrites a component in place).
    pax_relics = {
        key.partition(":")[2]
        for key in pax_registry.variant_replaced
        if key.startswith("relics:")
    }
    assert pax_relics, "the PAX registry replaced no relic"
    assert pax_relics & set(state.decks.relic_deck)


def test_record_failures_keeps_the_pax_content_set() -> None:
    """A PAX failure seed replays on PAX: the corpus entry names its content set (T-0184)."""
    results = [
        GameResult(
            seed=5, factions=[], scenario="mixed", content_set=variants.PAX,
            failure="boom", resolved={"rounds": 2}, params={},
        )
    ]
    path = Path(tempfile.mkdtemp()) / "seeds.json"

    assert record_failures(results, None, path) == 1

    entry = load_corpus(path)[0]
    assert entry["content"] == "pax"
    assert entry["rounds"] == 2


def test_invariants_catch_negative_trade_goods(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, ["sol", "hacan", "xxcha"])
    state = table.state.clone()
    pid = next(iter(state.players))
    assert check_invariants(state) == []

    state.players[pid].trade_goods = -1

    assert check_invariants(state) == [f"{pid}.trade_goods = -1 < 0"]
