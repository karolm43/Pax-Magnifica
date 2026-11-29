"""Form structure in ``core/offer_inputs``: "A or B" branches and dependent (``when``) fields."""

from __future__ import annotations

import pytest

from src.core import offer_inputs as oi
from src.engine.legal_tactical import param_variants


def _brilliance_like() -> list[oi.Input]:
    return oi.exclusive_group(
        "ready_or_breakthrough",
        oi.choice("planet", "Planet to ready", [oi.option("p1", "P1"), oi.option("p2", "P2")]),
        oi.choice("player", "Player", [oi.option("a", "A"), oi.option("b", "B")]),
    )


def _rearm_like() -> list[oi.Input]:
    return [
        oi.choice("source", "Mech from", [
            oi.option(None, "Do not place a mech", "none"),
            oi.option("reinforcements", "Reinforcements"),
        ]),
        oi.choice("planet", "Home planet", [oi.option("h1", "H1"), oi.option("h2", "H2")],
                  when=oi.when_not_in("source", None)),
    ]


def test_exclusive_group_marks_branches_and_drops_empty_ones() -> None:
    inputs = _brilliance_like()
    assert [i["exclusive"] for i in inputs] == ["ready_or_breakthrough"] * 2
    lone = oi.exclusive_group(
        "g", oi.choice("a", "A", []), oi.choice("b", "B", [oi.option(1, "one")])
    )
    assert [i["key"] for i in lone] == ["b"] and "exclusive" not in lone[0]
    empty = oi.exclusive_group("g", oi.choice("a", "A", []), oi.choice("b", "B", []))
    assert [i["key"] for i in empty] == ["a"]  # kept: the gate sees no legal answer
    assert not oi.has_legal_answer(empty)


def test_exclusive_requires_exactly_one_branch() -> None:
    inputs = _brilliance_like()
    assert oi.validate_params(inputs, {"planet": "p2"}) == {"planet": "p2"}
    assert oi.validate_params(inputs, {"player": "b", "planet": None}) == {"player": "b"}
    with pytest.raises(ValueError, match="exactly one"):
        oi.validate_params(inputs, {})
    with pytest.raises(ValueError, match="exactly one"):
        oi.validate_params(inputs, {"planet": "p1", "player": "a"})
    with pytest.raises(ValueError, match="valid option"):
        oi.validate_params(inputs, {"planet": "nope"})


def test_exclusive_group_legal_when_one_branch_has_options() -> None:
    inputs = oi.exclusive_group(
        "g", oi.choice("a", "A", [oi.option(1, "one")]), oi.choice("b", "B", [oi.option(2, "x")])
    )
    inputs[1]["options"] = []  # branch emptied after grouping
    assert oi.has_legal_answer(inputs)
    assert oi.needs_player(inputs)


def test_dependent_field_hidden_and_skipped_until_condition_holds() -> None:
    inputs = _rearm_like()
    assert oi.validate_params(inputs, {"source": None}) == {"source": None}
    assert oi.validate_params(inputs, {"source": None, "planet": "bogus"}) == {"source": None}
    assert oi.validate_params(inputs, {"source": "reinforcements", "planet": "h2"}) == {
        "source": "reinforcements", "planet": "h2",
    }
    with pytest.raises(ValueError, match="Home planet"):
        oi.validate_params(inputs, {"source": "reinforcements"})


def test_when_in_filters_per_player_fields() -> None:
    inputs = [
        oi.choice("player", "Player", [oi.option("a", "A"), oi.option("b", "B")]),
        oi.choice("place_a", "A's planet", [oi.option("pa", "PA")], when=oi.when_in("player", "a")),
        oi.choice("place_b", "B's planet", [oi.option("pb", "PB")], when=oi.when_in("player", "b")),
    ]
    assert oi.validate_params(inputs, {"player": "b", "place_b": "pb"}) == {
        "player": "b", "place_b": "pb",
    }
    assert [i["key"] for i in oi.active_inputs(inputs, {"player": "a"})] == ["player", "place_a"]
    # A dependent field with no options does not block the form up front.
    inputs[2]["options"] = []
    assert oi.has_legal_answer(inputs)


def test_single_params_respects_conditions() -> None:
    inputs = [
        oi.choice("source", "From", [oi.option(None, "Do not", "none")]),
        oi.choice("planet", "Planet", [oi.option("h1", "H1")], when=oi.when_not_in("source", None)),
    ]
    assert oi.single_params(inputs) == {"source": None}


def test_minimal_params_is_a_valid_answer() -> None:
    for inputs in (_brilliance_like(), _rearm_like()):
        params = oi.minimal_params(inputs)
        assert oi.validate_params(inputs, params) == params
    assert oi.minimal_params(_brilliance_like()) == {"planet": "p1"}
    assert oi.minimal_params(_rearm_like()) == {"source": None}
    fixed = oi.minimal_params(_rearm_like(), {"source": "reinforcements"})
    assert fixed == {"source": "reinforcements", "planet": "h1"}
    assert oi.minimal_params(_brilliance_like(), {"player": "b"}) == {"player": "b"}


def test_bot_param_variants_are_valid() -> None:
    inputs = _rearm_like()
    variants = param_variants(inputs)
    assert variants == [{"source": None}, {"source": "reinforcements", "planet": "h1"}]
    for params in variants:
        oi.validate_params(inputs, params)


def test_constructors_carry_structure_keys() -> None:
    assert oi.multi("m", "M", [], 0, 1, exclusive="g")["exclusive"] == "g"
    cond = oi.when_in("x", 1)
    assert oi.number("n", "N", 0, 2, when=cond)["when"] == {"key": "x", "in": [1]}
    assert "when" not in oi.choice("c", "C", [])
