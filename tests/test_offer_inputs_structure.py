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
    assert oi.validate_params(
        inputs, {"player": "a", "place_a": "pa", "place_b": "pb"}
    ) == {"player": "a", "place_a": "pa"}
    with pytest.raises(ValueError, match="A's planet"):
        oi.validate_params(inputs, {"player": "a"})
    # A dependent field with no options does not block the form up front.
    inputs[2]["options"] = []
    assert oi.has_legal_answer(inputs)


def _mercer_like() -> list[oi.Input]:
    dest = [oi.option("p1", "P1"), oi.option("p2", "P2")]
    return [
        oi.multi("forces", "Forces", [oi.option("a", "A"), oi.option("b", "B")], 0, 2),
        oi.choice("planet_1", "Force 1 to", dest, when=oi.when_count_gte("forces", 1)),
        oi.choice("planet_2", "Force 2 to", dest, when=oi.when_count_gte("forces", 2)),
    ]


def test_when_count_gte_shows_one_slot_per_pick() -> None:
    inputs = _mercer_like()

    assert oi.minimal_params(inputs, {"forces": []}) == {"forces": []}
    assert oi.minimal_params(inputs, {"forces": ["a"]}) == {
        "forces": ["a"], "planet_1": "p1",
    }
    assert oi.minimal_params(inputs, {"forces": ["a", "b"]}) == {
        "forces": ["a", "b"], "planet_1": "p1", "planet_2": "p1",
    }
    # Hidden slot = not validated and dropped from the cleaned parameters.
    assert oi.validate_params(inputs, {"forces": ["a"], "planet_1": "p1", "planet_2": "zz"}) == {
        "forces": ["a"], "planet_1": "p1",
    }
    # A visible slot is required.
    with pytest.raises(ValueError, match="Force 2 to"):
        oi.validate_params(inputs, {"forces": ["a", "b"], "planet_1": "p1"})
    # Numbers count by value.
    number_inputs = [oi.number("n", "N", 0, 3),
                     oi.choice("x", "X", [oi.option("x", "X")], when=oi.when_count_gte("n", 2))]
    assert oi.minimal_params(number_inputs, {"n": 2}) == {"n": 2, "x": "x"}
    assert oi.minimal_params(number_inputs, {"n": 1}) == {"n": 1}


def test_when_count_gte_bot_answers_are_valid() -> None:
    inputs = _mercer_like()
    assert oi.minimal_params(inputs) == {"forces": []}
    assert oi.has_legal_answer(inputs)
    for params in param_variants(inputs):
        assert oi.validate_params(inputs, params) == params


def _pool_like(total: int) -> list[oi.Input]:
    return oi.sum_group(
        "command_tokens",
        total,
        [
            oi.number("tactical", "Tactic pool", 0, total),
            oi.number("fleet", "Fleet pool", 0, total),
            oi.number("strategic", "Strategy pool", 0, total),
        ],
    )


def test_sum_group_minimal_answer_is_a_legal_distribution() -> None:
    """Leadership Rider / Predictive Intelligence: all-zeros was rejected by the effect."""
    inputs = _pool_like(3)
    assert oi.minimal_params(inputs) == {"tactical": 1, "fleet": 1, "strategic": 1}
    big = oi.minimal_params(_pool_like(16))
    assert sum(big.values()) == 16
    assert max(big.values()) - min(big.values()) <= 1  # spread, not all in one pool
    # Fixed values win; the rest is raised only as far as the total needs.
    assert oi.minimal_params(inputs, {"tactical": 3}) == {
        "tactical": 3, "fleet": 0, "strategic": 0,
    }
    for params in param_variants(inputs):
        assert sum(params.values()) == 3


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
    # Dependent-choice variation (T-0862): the ``planet`` field behind
    # ``source=reinforcements`` enumerates both home planets, and every emitted
    # answer is legal.
    assert variants == [
        {"source": None},
        {"source": "reinforcements", "planet": "h1"},
        {"source": "reinforcements", "planet": "h2"},
    ]
    for params in variants:
        assert oi.validate_params(inputs, params) == params


def _spend_at_least_form(
    cost: int, planets: dict[str, int], trade_goods: int
) -> list[oi.Input]:
    """A "spend at least ``cost``" payment form: planets to exhaust + trade goods to spend."""
    return [
        oi.payment_planets(
            [(planet, planet, value) for planet, value in planets.items()],
            "resources", cost,
        ),
        oi.number("trade_goods", "Trade goods to spend", 0, trade_goods),
    ]


def test_spend_at_least_forms_get_a_sufficient_payment() -> None:
    """The bot's minimal answer pays the cost (it used to be "you chose 0")."""
    inputs = _spend_at_least_form(3, {"big": 4, "small": 1}, 5)
    params = oi.minimal_params(inputs)
    # The largest planets first (the least waste and the fewest cards), then trade goods.
    assert params == {"planets": ["big"], "trade_goods": 0}
    assert oi.validate_params(inputs, params) == params

    partial = oi.minimal_params(_spend_at_least_form(3, {"small": 1}, 5))
    assert partial == {"planets": ["small"], "trade_goods": 2}

    # Not enough planets AND trade goods: no half payment is written (the form keeps its
    # minimum, and the card/offer is simply not offered - ``has_legal_answer``/playability).
    poor = oi.minimal_params(_spend_at_least_form(3, {"small": 1}, 1))
    assert poor == {"planets": [], "trade_goods": 0}

    # A variant that keeps the planets and pays the whole cost with trade goods.
    rich = _spend_at_least_form(3, {"big": 4}, 5)
    goods_only = [
        params for params in param_variants(rich)
        if params["planets"] == [] and params["trade_goods"] >= 3
    ]
    assert goods_only, param_variants(rich)
    for params in param_variants(rich):
        assert oi.validate_params(rich, params) == params


def test_automatic_payment_picks_lose_nothing() -> None:
    """T-0910: cost 4 from values 3,3,2,2,1 - the minimal answer exhausts 2+2
    (surplus 0), never 3+3 (surplus 2); the required-payment minimal agrees."""
    values = {"a3": 3, "b3": 3, "c2": 2, "d2": 2, "e1": 1}
    inputs = _spend_at_least_form(4, values, 5)
    params = oi.minimal_params(inputs)
    assert sum(values[p] for p in params["planets"]) == 4  # surplus 0 (any exact subset)
    assert params["trade_goods"] == 0
    required = oi.payment_planets(
        [(p, p, v) for p, v in values.items()], "resources", 4, required=True,
    )
    minimal = required["payment"]["minimal"]
    assert sum(values[p] for p in minimal["planets"]) == 4
    assert minimal["trade_goods"] == 0


def test_payment_marker_trade_good_value_counts_in_minimal() -> None:
    """Attempt 2: the payment marker carries the trade-good value (payment_inputs knows
    the player; default 1). Cost 10, one planet worth 3, TG worth 2: the minimal answer
    spends ceil(7/2) = 4 trade goods - and is affordable where value-1 would not be."""
    inputs = [
        oi.payment_planets([("a", "A", 3)], "resources", 10, trade_good_value=2),
        oi.number("trade_goods", "Trade goods to spend", 0, 5),
    ]
    assert oi.minimal_params(inputs) == {"planets": ["a"], "trade_goods": 4}

    required = oi.payment_planets(
        [("a", "A", 3)], "resources", 10, required=True, trade_good_value=2,
    )
    assert required["payment"]["tradeGoodValue"] == 2
    assert required["payment"]["minimal"] == {"planets": ["a"], "trade_goods": 4}

    # Absent marker value defaults to 1 (older forms): 7 goods needed, only 5 affordable.
    plain = _spend_at_least_form(10, {"a": 3}, 5)
    assert oi.minimal_params(plain) == {"planets": [], "trade_goods": 0}


def test_payment_input_without_a_cost_stays_untouched() -> None:
    """A payment marker for "whatever you spend" (cost 0) must not force any planet."""
    inputs = [oi.payment_planets([("a", "A", 2)], "resources", 0),
              oi.number("trade_goods", "Trade goods to spend", 0, 3)]
    assert oi.minimal_params(inputs) == {"planets": [], "trade_goods": 0}


def _pairs_form(
    distinct_sources: bool = True,
    distinct_targets: bool = True,
    minimum: int = 0,
    maximum: int = 2,
) -> list[oi.Input]:
    """Two ingress tokens and two rifts ("take X, put it in Y"), systems in ``meta.position``."""
    sources = [
        oi.option("306", "Ingress token 306", meta={"position": "306"}),
        oi.option("307", "Ingress token 307", meta={"position": "307"}),
    ]
    targets = [
        oi.option("101", "Gravity rift 101", meta={"position": "101"}),
        oi.option("102", "Gravity rift 102", meta={"position": "102"}),
    ]
    return [oi.pairs(
        "pairs", "Move ingress tokens", sources, targets, minimum, maximum,
        source_label="Ingress token", target_label="Gravity rift",
        distinct_sources=distinct_sources, distinct_targets=distinct_targets,
    )]


def test_pairs_constructor_carries_sides_and_labels() -> None:
    item = _pairs_form()[0]
    assert item["kind"] == "pairs"
    assert [o["value"] for o in item["sources"]] == ["306", "307"]
    assert [o["value"] for o in item["targets"]] == ["101", "102"]
    assert item["sourceLabel"] == "Ingress token"
    assert item["targetLabel"] == "Gravity rift"
    assert item["min"] == 0 and item["max"] == 2
    assert item["distinctSources"] and item["distinctTargets"]
    assert item["hint"] == ""


def test_pairs_value_is_source_and_target_joined_by_move_sep() -> None:
    inputs = _pairs_form()
    assert oi.validate_params(inputs, {"pairs": ["306>101", "307>102"]}) == {
        "pairs": ["306>101", "307>102"],
    }
    assert oi.split_pair("306>101") == ("306", "101")
    # Moving none is legal (min 0); an omitted field = empty list.
    assert oi.validate_params(inputs, {}) == {"pairs": []}
    assert oi.minimal_params(inputs) == {"pairs": []}


def test_pairs_validation_rejects_bad_sides_and_counts() -> None:
    inputs = _pairs_form()
    with pytest.raises(ValueError, match="Invalid pair"):
        oi.validate_params(inputs, {"pairs": ["306"]})  # a source without a target
    with pytest.raises(ValueError, match="Invalid pair"):
        oi.validate_params(inputs, {"pairs": ["999>101"]})  # unknown source
    with pytest.raises(ValueError, match="Invalid pair"):
        oi.validate_params(inputs, {"pairs": ["306>999"]})  # unknown target
    with pytest.raises(ValueError, match="Wrong number"):
        oi.validate_params(inputs, {"pairs": ["306>101", "307>102", "306>101"]})
    with pytest.raises(ValueError, match="Choose the pairs"):
        oi.validate_params(inputs, {"pairs": [1]})


def test_pairs_distinctness_follows_its_flags() -> None:
    inputs = _pairs_form()
    with pytest.raises(ValueError, match="source up to its count"):
        oi.validate_params(inputs, {"pairs": ["306>101", "306>102"]})
    with pytest.raises(ValueError, match="target once"):
        oi.validate_params(inputs, {"pairs": ["306>101", "307>101"]})
    loose = _pairs_form(distinct_sources=False, distinct_targets=False)
    assert oi.validate_params(loose, {"pairs": ["306>101", "306>101"]}) == {
        "pairs": ["306>101", "306>101"],
    }


def test_pairs_stack_source_capacity_comes_from_meta_count() -> None:
    """Transit Diodes: one stack of two ground forces may be used twice, not three times."""

    def form(minimum: int = 1, maximum: int = 4) -> list[oi.Input]:
        return [oi.pairs(
            "moves", "Move ground forces",
            [oi.option("101|a|infantry", "Infantry on Ares (101) x2",
                       meta={"count": 2, "zone": "a"})],
            [oi.option("102|b", "B (102)", meta={"planet": "b"})],
            minimum, maximum, source_label="Ground force", target_label="Your planet",
            distinct_targets=False,  # both forces may land on the same planet
        )]

    inputs = form()
    two = ["101|a|infantry>102|b", "101|a|infantry>102|b"]
    assert oi.validate_params(inputs, {"moves": two}) == {"moves": two}
    with pytest.raises(ValueError, match="source up to its count"):
        oi.validate_params(inputs, {"moves": [*two, "101|a|infantry>102|b"]})
    assert oi.has_legal_answer(form(minimum=2))
    assert not oi.has_legal_answer(form(minimum=3))  # only two forces in the stack
    # Exactly one answer (both forces -> the only planet) needs no player.
    one = form(minimum=2, maximum=2)
    assert not oi.needs_player(one)
    assert oi.single_params(one) == {"moves": two}


def test_pairs_answers_are_unordered_pair_sets() -> None:
    """A permutation of the same pairs is one decision, not two (``_pairs_up_to`` output)."""

    def form(distinct_targets: bool) -> list[oi.Input]:
        return [oi.pairs(
            "moves", "Move ground forces",
            [oi.option("101|a|infantry", "Infantry on Ares (101) x2", meta={"count": 2})],
            [oi.option("102|b", "B (102)", meta={"planet": "b"}),
             oi.option("103|c", "C (103)", meta={"planet": "c"})],
            2, 2, source_label="Ground force", target_label="Your planet",
            distinct_targets=distinct_targets,
        )]

    # One stack of two forces, two planets: both planets must be used, so the pair SET is unique
    # (whether the first or the second force goes there is not a real decision - same stack).
    exact = form(distinct_targets=True)
    assert not oi.needs_player(exact)
    assert oi.single_params(exact) == {"moves": ["101|a|infantry>102|b", "101|a|infantry>103|c"]}
    # Same planet twice is allowed when targets are not distinct: {B,B}, {B,C}, {C,C} - a real
    # choice of destinations, so the player is asked.
    loose = form(distinct_targets=False)
    assert oi.needs_player(loose)
    assert oi.validate_params(loose, {"moves": ["101|a|infantry>102|b"] * 2}) == {
        "moves": ["101|a|infantry>102|b"] * 2,
    }


def test_pairs_needs_player_and_legal_answer() -> None:
    inputs = _pairs_form()
    assert oi.needs_player(inputs)  # there is something to move
    assert oi.has_legal_answer(inputs)
    no_targets = _pairs_form()
    no_targets[0]["targets"] = []
    assert not oi.needs_player(no_targets)
    assert oi.has_legal_answer(no_targets)  # min 0: moving none is a legal answer
    required = _pairs_form()
    required[0]["min"] = 1
    required[0]["targets"] = []
    assert not oi.has_legal_answer(required)


def test_pairs_min_equals_max_still_asks_when_several_answers_exist() -> None:
    """Move 1 token with 2 tokens and 2 rifts = 4 answers: never auto-pick a target."""
    inputs = _pairs_form(minimum=1, maximum=1)
    assert oi.needs_player(inputs)
    assert oi.validate_params(inputs, {"pairs": ["306>101"]}) == {"pairs": ["306>101"]}
    assert oi.validate_params(inputs, {"pairs": ["307>102"]}) == {"pairs": ["307>102"]}


def test_pairs_single_answer_is_applied_without_a_player() -> None:
    inputs = [oi.pairs(
        "pairs", "Move ingress tokens",
        [oi.option("306", "Ingress token 306", meta={"position": "306"})],
        [oi.option("101", "Gravity rift 101", meta={"position": "101"})],
        1, 1, source_label="Ingress token", target_label="Gravity rift",
    )]
    assert not oi.needs_player(inputs)  # exactly one answer: 306 -> 101
    assert oi.single_params(inputs) == {"pairs": ["306>101"]}


def test_pairs_mandatory_field_omitted_is_rejected() -> None:
    inputs = _pairs_form(minimum=1, maximum=2)
    with pytest.raises(ValueError, match="Choose the pairs"):
        oi.validate_params(inputs, {})


def test_pairs_max_above_the_available_targets() -> None:
    inputs = _pairs_form(maximum=4)  # only 2 sources and 2 targets exist
    assert oi.needs_player(inputs)
    assert oi.validate_params(inputs, {"pairs": ["306>101", "307>102"]}) == {
        "pairs": ["306>101", "307>102"],
    }
    with pytest.raises(ValueError, match="source up to its count"):  # 3 pairs: 306 twice
        oi.validate_params(inputs, {"pairs": ["306>101", "307>101", "306>102"]})


def test_constructors_carry_structure_keys() -> None:
    assert oi.multi("m", "M", [], 0, 1, exclusive="g")["exclusive"] == "g"
    cond = oi.when_in("x", 1)
    assert oi.number("n", "N", 0, 2, when=cond)["when"] == {"key": "x", "in": [1]}
    assert "when" not in oi.choice("c", "C", [])
    assert oi.when_count_gte("forces", 2) == {"key": "forces", "min_count": 2}
