"""Game state JSON must be byte-stable across a dump/validate/dump round-trip.

Regression for the fuzz invariant ``JSON round-trip changes fields ['setup']``:
``SetupState.home_placed`` / ``home_ready`` are ``set[str]`` fields, and Pydantic
dumped them in hash-iteration order, which can differ for the rebuilt set.
Sets must dump sorted in JSON mode while staying ``set`` in memory.
"""

from __future__ import annotations

import pytest

from src.core.game_state import GameState, SetupState

# Enough ids that hash order coinciding with sorted order is vanishingly unlikely.
_VALUES = {"p5", "p2", "p9", "p1", "p7", "p12", "p3", "p11"}


@pytest.mark.parametrize("field", ["home_placed", "home_ready"])
def test_setup_set_field_dumps_sorted_and_roundtrips(field: str) -> None:
    state = SetupState(**{field: set(_VALUES)})  # type: ignore[arg-type]
    dumped = state.model_dump(mode="json")
    assert dumped[field] == sorted(_VALUES)

    rebuilt = SetupState.model_validate(dumped)
    assert isinstance(getattr(rebuilt, field), set)
    assert getattr(rebuilt, field) == _VALUES
    assert rebuilt.model_dump(mode="json") == dumped
    assert rebuilt.model_dump_json() == state.model_dump_json()


def test_setup_state_example_from_ticket_roundtrips() -> None:
    state = SetupState(home_placed={"p2", "p5"}, home_ready={"p5", "p2"})
    dumped = state.model_dump(mode="json")
    assert dumped["home_placed"] == ["p2", "p5"]
    assert dumped["home_ready"] == ["p2", "p5"]

    rebuilt = SetupState.model_validate(dumped)
    assert rebuilt.model_dump(mode="json") == dumped


def test_gamestate_setup_json_roundtrip_is_identical() -> None:
    """Mirror the fuzz check: dump(json) -> validate -> dump(json) must not change."""
    state = GameState(setup=SetupState(home_placed=set(_VALUES), home_ready=set(_VALUES)))
    dumped = state.model_dump(mode="json")
    assert dumped["setup"]["home_placed"] == sorted(_VALUES)
    assert dumped["setup"]["home_ready"] == sorted(_VALUES)

    rebuilt = GameState.model_validate(dumped)
    assert rebuilt.model_dump(mode="json") == dumped
    assert rebuilt.model_dump_json() == state.model_dump_json()


def test_setup_set_fields_stay_sets_in_memory_and_python_mode() -> None:
    state = SetupState(home_placed={"p2", "p5"}, home_ready={"p5", "p2"})
    assert isinstance(state.home_placed, set)
    assert isinstance(state.home_ready, set)
    python_dumped = state.model_dump(mode="python")
    assert python_dumped["home_placed"] == {"p2", "p5"}
    assert python_dumped["home_ready"] == {"p2", "p5"}
