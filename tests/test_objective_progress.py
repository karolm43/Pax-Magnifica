"""Testy mechanizmu sprawdzania celów (``core/objective_progress`` + ``objective_payment``)."""

from __future__ import annotations

from typing import Any

import pytest

from src.api import web_objectives
from src.core import card_amounts, objective_payment, objective_progress, variants
from src.core.components import ComponentCategory
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import Hex, HexGrid
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _state(**systems: SystemState) -> GameState:
    return GameState(
        phase=Phase.STATUS,
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems=dict(systems),
    )


def _progress(
    state: GameState, registry: StaticDataRegistry, objective: str, grid: HexGrid | None = None
) -> int | None:
    return objective_progress.progress(state, registry, grid or HexGrid(), "p1", objective)


# The eleven "spend/control" objectives whose number is in the card text; (official, PAX).
TEXT_AMOUNTS: dict[str, tuple[int, int]] = {
    "amass_wealth": (3, 5),
    "ancient_monuments": (3, 4),
    "centralize_trade": (10, 15),
    "galvanize": (6, 9),
    "golden_age": (16, 24),
    "lead": (3, 5),
    "manipulate_law": (16, 24),
    "monument": (8, 12),
    "sway_council": (8, 12),
    "trade_routes": (5, 8),
    "vast_reserves": (6, 10),
}


def _parts(objective_id: str) -> int:
    """One mixed objective's text repeats the amount three times (threshold = 3 x part)."""
    return 3 if objective_id in card_amounts.MIXED_OBJECTIVES else 1


# --- numbers from the card text (T-0092) -------------------------------------------------------


@pytest.mark.parametrize(
    "objective_id,official,_pax",
    [
        (objective_id, official, pax)
        for objective_id, (official, pax) in sorted(TEXT_AMOUNTS.items())
    ],
)
def test_official_card_text_keeps_todays_numbers(
    objective_id: str,
    official: int,
    _pax: int,
    registry: StaticDataRegistry,
) -> None:
    """Guard: in an official game every parsed amount equals the old constant."""
    state = _state()
    assert objective_payment.spend_goal(objective_id, state, registry) == official
    assert objective_progress.threshold(objective_id, state, registry) == official * _parts(
        objective_id
    )


def test_pax_card_text_carries_the_pax_numbers(pax_registry: StaticDataRegistry) -> None:
    for objective_id, (_official, pax) in TEXT_AMOUNTS.items():
        assert card_amounts.spend_amount(pax_registry, objective_id) == pax, objective_id
        assert card_amounts.threshold_from_text(pax_registry, objective_id) == pax * _parts(
            objective_id
        ), objective_id
        assert objective_payment.spend_goal(objective_id, _state(), pax_registry) == pax


@pytest.mark.parametrize("objective_id", sorted(TEXT_AMOUNTS))
def test_pax_objective_refuses_the_official_amount_and_accepts_the_pax_amount(
    objective_id: str,
    pax_registry: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    official, pax = TEXT_AMOUNTS[objective_id]
    parts = _parts(objective_id)
    state = _state()
    with monkeypatch.context() as patch:
        patch.setitem(objective_progress._PROGRESS, objective_id, lambda _v: official * parts)
        value, goal, ok = objective_progress.evaluate(
            state, pax_registry, HexGrid(), "p1", objective_id
        )
        assert (value, goal, ok) == (official * parts, pax * parts, False)
        patch.setitem(objective_progress._PROGRESS, objective_id, lambda _v: pax * parts)
        value, goal, ok = objective_progress.evaluate(
            state, pax_registry, HexGrid(), "p1", objective_id
        )
        assert (value, goal, ok) == (pax * parts, pax * parts, True)


def test_pax_galvanize_spends_nine_command_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state()
    state.players["p1"].tactical_cc = 6
    state.players["p1"].strategic_cc = 3
    paid = objective_payment.pay_for_objective(
        state, pax_registry, HexGrid(), "p1", "galvanize"
    )
    assert paid.players["p1"].tactical_cc == 0
    assert paid.players["p1"].strategic_cc == 0
    assert paid.players["p1"].cc_reinf == state.players["p1"].cc_reinf + 9


def test_pax_web_data_progress_uses_the_pax_threshold(
    pax_registry: StaticDataRegistry, registry: StaticDataRegistry
) -> None:
    """Centralize Galactic Trade: the viewer progress bar shows 15, not the official 10."""
    state = _state()
    entry = web_objectives._objective_entry(
        state, pax_registry, HexGrid(), "centralize_trade", {}
    )
    assert entry["progressThreshold"] == 15
    assert entry["factionProgress"] == {"p1": 0, "p2": 0}
    official = web_objectives._objective_entry(
        state, registry, HexGrid(), "centralize_trade", {}
    )
    assert official["progressThreshold"] == 10


def test_pax_web_data_shows_the_new_objective_counts(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX 1.1 edges count the own home (4/6) and an enemy unit blocks the count."""
    home = SystemState(
        position="101", system_id="43", space_units={"p1": {"cruiser": 1}}
    )
    blocked = SystemState(
        position="201",
        system_id="43",
        space_units={"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
    )
    clean = SystemState(
        position="301", system_id="43", space_units={"p1": {"cruiser": 1}}
    )
    state = GameState(
        phase=Phase.STATUS,
        players={
            "p1": PlayerState(player_id="p1", color="red", home_position="101"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={"101": home, "201": blocked, "301": clean},
    )
    # Three edge systems: "101" is p1's own home, "201" holds another player's unit,
    # "301" is a clean non-home anomaly.
    grid = grid_from_state(state, pax_registry)
    assert all(grid.is_edge(pos) for pos in ("101", "201", "301"))
    for objective_id, threshold in (("outer_rim", 4), ("control_borderlands", 6)):
        entry = web_objectives._objective_entry(state, pax_registry, grid, objective_id, {})
        assert entry["progressThreshold"] == threshold, objective_id
        assert entry["factionProgress"] == {"p1": 2, "p2": 0}, objective_id
    # A legendary/anomaly system with another player's unit or in a home system is excluded.
    make_history = web_objectives._objective_entry(
        state, pax_registry, grid, "make_history", {}
    )
    assert make_history["progressThreshold"] == 3
    assert make_history["factionProgress"] == {"p1": 1, "p2": 0}
    # Engineer a Marvel needs two neighbors each beaten: p1 has none here.
    engineer = web_objectives._objective_entry(
        state, pax_registry, grid, "engineer_marvel", {}
    )
    assert engineer["progressThreshold"] == 2
    assert engineer["factionProgress"]["p1"] == 0


@pytest.mark.parametrize(
    "objective_id,text,match",
    [
        ("monument", "Spend 10 and 12 resources.", "exactly one number"),
        ("monument", "Spend some resources.", "Cannot read the amount"),
        ("amass_wealth", "Spend 5 influence and 5 resources.", "one amount"),
        ("amass_wealth", "Spend 5 influence, 6 resources, and 5 trade goods.", "one amount"),
    ],
)
def test_card_amount_parser_rejects_a_wrong_shape(
    objective_id: str,
    text: str,
    match: str,
    registry: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(card_amounts, "objective_text", lambda _registry, _oid: text)
    with pytest.raises(ValueError, match=match):
        card_amounts.threshold_from_text(registry, objective_id)


# ------------------------------------------------------------------ pokrycie wszystkich kart


def test_every_status_objective_is_covered(registry: StaticDataRegistry) -> None:
    """Każdy cel fazy statusu z katalogu ma próg i ewaluator albo jawny wpis 'ręczny'."""
    missing: list[str] = []
    state = _state()
    for category in (ComponentCategory.PUBLIC_OBJECTIVE, ComponentCategory.SECRET_OBJECTIVE):
        for objective_id, card in registry.catalog.all(category).items():
            if getattr(card, "phase", None) != "Status":
                continue
            has_rule = objective_id in objective_progress.MANUAL_OBJECTIVES or (
                objective_id in objective_progress._PROGRESS
            )
            has_goal = objective_progress.threshold(objective_id, state, registry) > 0
            if not (has_rule and has_goal):
                missing.append(objective_id)
    assert missing == []


# ------------------------------------------------------------------ ewaluatory


def test_spend_objectives_count_trade_goods_and_ready_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _state(
        a=SystemState(position="a", system_id="x", planet_owners={"abyz": "p1", "fria": "p1"})
    )
    state.players["p1"].trade_goods = 2
    planets = registry.planets
    expected_res = planets["abyz"].resources + planets["fria"].resources
    assert _progress(state, registry, "monument") == expected_res + 2
    state.players["p1"].exhausted_planets = ["abyz"]  # wyczerpana nie liczy się do wydania
    assert _progress(state, registry, "monument") == planets["fria"].resources + 2
    assert _progress(state, registry, "trade_routes") == 2
    assert _progress(state, registry, "lead") == 5  # 3 taktyczne + 2 strategiczne


def test_mirror_computing_counts_trade_goods_at_payment_value(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    player = state.players["p1"]
    player.faction = "mentak"
    player.technologies = ["mc"]
    player.trade_goods = 4
    assert objective_progress.evaluate(state, registry, HexGrid(), "p1", "monument") == (
        8, 8, True,
    )
    assert objective_progress.evaluate(state, registry, HexGrid(), "p1", "sway_council") == (
        8, 8, True,
    )


def test_mirror_computing_mixed_objective_and_auto_payment(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    player = state.players["p1"]
    player.faction = "mentak"
    player.technologies = ["mc"]
    player.trade_goods = 7
    assert objective_progress.evaluate(
        state, registry, HexGrid(), "p1", "amass_wealth"
    )[2]
    pay = objective_payment.auto_payment(state, registry, HexGrid(), "p1", "amass_wealth")
    assert pay.trade_goods == 7


def _planets_with_resources(
    registry: StaticDataRegistry, resources: list[int]
) -> list[str]:
    """One planet id per requested resource value (data-driven)."""
    found: list[str] = []
    for amount in resources:
        found.append(
            next(
                p.id
                for p in registry.planets.values()
                if p.resources == amount and p.id not in found
            )
        )
    return found


def test_auto_payment_objective_loses_nothing(registry: StaticDataRegistry) -> None:
    """Monument costs 8: from 5, 5, 4, 4, 1 resources the engine pays 4+4 (no surplus, no TG) -
    the old greedy took 5+1+4 and lost 2."""
    ids = _planets_with_resources(registry, [5, 5, 4, 4, 1])
    state = _state(
        a=SystemState(
            position="a", system_id="x", planet_owners=dict.fromkeys(ids, "p1")
        )
    )
    state.players["p1"].trade_goods = 9
    pay = objective_payment.auto_payment(state, registry, HexGrid(), "p1", "monument")
    assert sorted(pay.planets) == sorted(ids[2:4])
    assert pay.trade_goods == 0


def test_auto_payment_objective_tg_top_up_mirror_computing(
    registry: StaticDataRegistry,
) -> None:
    """Planets cannot cover Monument (8): the smallest trade-good count closing the gap is one
    Mirror Computing trade good (worth 2), and the planets are re-picked for 8 - 2 = 6 -
    5+1 pays exactly 8 in total, so the second 1-resource planet is kept ready."""
    ids = _planets_with_resources(registry, [5, 1, 1])
    state = _state(
        a=SystemState(
            position="a", system_id="x", planet_owners=dict.fromkeys(ids, "p1")
        )
    )
    player = state.players["p1"]
    player.faction = "mentak"
    player.technologies = ["mc"]
    player.trade_goods = 9
    pay = objective_payment.auto_payment(state, registry, HexGrid(), "p1", "monument")
    assert pay.trade_goods == 1
    assert len(pay.planets) == 2
    assert ids[0] in pay.planets  # the 5-resource planet is part of every exact pick
    paid = sum(registry.planets[pid].resources for pid in pay.planets) + pay.trade_goods * 2
    assert paid == 8  # nothing lost


def test_the_triad_counts_for_spending_like_a_payment_planet(
    registry: StaticDataRegistry,
) -> None:
    planet_id = next(
        pid for pid, p in registry.planets.items()
        if p.resources == 2 and p.planet_type != "SPACESTATION"
    )
    state = _state(
        a=SystemState(position="a", system_id="x", planet_owners={planet_id: "p1"})
    )
    player = state.players["p1"]
    player.relics = ["thetriad"]
    player.relic_fragments = ["crf1", "hrf1", "irf1"]  # three fragment types -> value 6
    assert objective_progress.evaluate(state, registry, HexGrid(), "p1", "monument") == (
        8, 8, True,
    )
    pay = objective_payment.auto_payment(state, registry, HexGrid(), "p1", "monument")
    assert "relic:thetriad" in pay.planets


def test_the_triad_is_not_a_planet_for_planet_counts(registry: StaticDataRegistry) -> None:
    planet_id = next(
        pid for pid, p in registry.planets.items()
        if p.resources == 2 and p.planet_type != "SPACESTATION"
    )
    state = _state(
        a=SystemState(position="a", system_id="x", planet_owners={planet_id: "p1"})
    )
    player = state.players["p1"]
    player.relics = ["thetriad"]
    player.relic_fragments = ["crf1", "hrf1", "irf1"]
    assert _progress(state, registry, "expand_borders") == 1


def test_trait_and_structure_counting(registry: StaticDataRegistry) -> None:
    cultural = [
        pid for pid, p in registry.planets.items() if p.planet_type == "CULTURAL"
    ][:4]
    state = _state(
        a=SystemState(
            position="a",
            system_id="x",
            planet_owners=dict.fromkeys(cultural, "p1"),
            planet_units={
                cultural[0]: {"p1": {"spacedock": 1}},
                cultural[1]: {"p1": {"pds": 2}},
            },
        )
    )
    assert _progress(state, registry, "corner") == 4
    assert _progress(state, registry, "faa") == 4
    assert _progress(state, registry, "build_defenses") == 3  # dok + 2 PDS


def test_fleet_and_edge_progress(registry: StaticDataRegistry) -> None:
    grid = HexGrid()
    grid.place_system("000", "18", hex_override=Hex(0, 0, 0))
    for index, neighbour in enumerate(Hex(0, 0, 0).neighbors()):
        grid.place_system(f"1{index:02d}", "19", hex_override=neighbour)
    grid.build_edges()
    state = _state(
        **{
            "000": SystemState(position="000", system_id="18",
                               space_units={"p1": {"cruiser": 3, "fighter": 5}}),
            "100": SystemState(position="100", system_id="19",
                               space_units={"p1": {"carrier": 1}}),
        }
    )
    assert _progress(state, registry, "raise_fleet", grid) == 3  # myśliwce się nie liczą
    assert not grid.is_edge("000")
    assert grid.is_edge("100")
    assert _progress(state, registry, "outer_rim", grid) == 1
    assert _progress(state, registry, "ctr", grid) == 2


def test_every_catalog_objective_is_checked_automatically(registry: StaticDataRegistry) -> None:
    """Żaden cel (publiczny/tajny, każda faza) nie wymaga ręcznego potwierdzenia."""
    from src.core.objective_events import EVENT_OBJECTIVES

    unchecked: list[str] = []
    for category in (ComponentCategory.PUBLIC_OBJECTIVE, ComponentCategory.SECRET_OBJECTIVE):
        for objective_id in registry.catalog.all(category):
            if objective_id not in objective_progress._PROGRESS and (
                objective_id not in EVENT_OBJECTIVES
            ):
                unchecked.append(objective_id)
    assert unchecked == []
    assert objective_progress.MANUAL_OBJECTIVES == frozenset()


def test_destroy_heretical_works_and_dictate_policy_are_computed(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    assert _progress(state, registry, "dhw") == 0 and _progress(state, registry, "dp") == 0
    state.players["p1"].relic_fragments = ["crf1", "hrf1"]
    state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
    value, goal, ok = objective_progress.evaluate(state, registry, HexGrid(), "p1", "dhw")
    assert (value, goal, ok) == (2, 2, True)
    assert objective_progress.evaluate(state, registry, HexGrid(), "p1", "dp")[2]


@ruling("C_objectives/destroy-heretical-works/2")
def test_destroy_heretical_works_purges_two_fragments(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].relic_fragments = ["crf1", "hrf1", "irf1"]
    paid = objective_payment.pay_for_objective(state, registry, HexGrid(), "p1", "dhw")
    assert paid.players["p1"].relic_fragments == ["irf1"]
    assert paid.decks.purged[-2:] == ["crf1", "hrf1"]


def test_evaluate_blocks_unmet_requirement(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].trade_goods = 4
    assert objective_progress.evaluate(state, registry, HexGrid(), "p1", "trade_routes") == (
        4, 5, False,
    )
    state.players["p1"].trade_goods = 5
    assert objective_progress.evaluate(state, registry, HexGrid(), "p1", "trade_routes")[2]


# ------------------------------------------------------------------ płatności


def test_mixed_spend_plan_uses_planets_then_trade_goods(registry: StaticDataRegistry) -> None:
    res_planet = next(p.id for p in registry.planets.values() if p.resources >= 3 > p.influence)
    inf_planet = next(p.id for p in registry.planets.values() if p.influence >= 3 > p.resources)
    values = {
        planet: (registry.planets[planet].resources, registry.planets[planet].influence)
        for planet in (res_planet, inf_planet)
    }
    plan = objective_progress.mixed_spend_plan(values, 3, 3, 1)
    assert plan is not None
    res_list, inf_list, tg = plan
    assert res_list == [res_planet] and inf_list == [inf_planet] and tg == 3
    # Bez planet: 3 TG + 3 res z TG + 3 inf z TG = 9 TG.
    assert objective_progress.mixed_spend_plan({}, 8, 3, 1) is None
    assert objective_progress.mixed_spend_plan({}, 9, 3, 1) == ([], [], 9)


def test_mixed_spend_plan_prefers_smallest_surplus(registry: StaticDataRegistry) -> None:
    """T-0910: fewest trade goods, then the smallest lost surplus, then fewest planets.
    Goal 2+2+2TG: big(3res)+small(2inf) and exact(2res)+small(2inf) spend the same 2 TG
    with 2 planets, but only the exact plan loses nothing."""
    values = {"big": (3, 0), "exact": (2, 0), "small": (0, 2)}
    plan = objective_progress.mixed_spend_plan(values, 2, 2, 1)
    assert plan == (["exact"], ["small"], 2)
    # With only big+small it must accept the surplus (no better plan exists).
    assert objective_progress.mixed_spend_plan({"big": (3, 0), "small": (0, 2)}, 2, 2, 1) == (
        ["big"], ["small"], 2,
    )


def test_mixed_spend_plan_matches_brute_force() -> None:
    """Attempt 2: on small seeded random cases the bounded DP's cost (fewest TG, smallest
    surplus, fewest planets) equals the exhaustive search over all assignments."""
    import itertools
    import random

    rng = random.Random(910)
    for _case in range(30):
        values = {
            f"p{i}": (rng.randint(0, 4), rng.randint(0, 4)) for i in range(7)
        }
        goal = rng.randint(1, 4)
        tg_value = rng.choice((1, 2))
        budget = rng.randint(0, 10)

        def cost_of(
            res: int, inf: int, n: int,
            goal: int = goal, tg_value: int = tg_value, budget: int = budget,
        ) -> tuple[int, int, int] | None:
            need = objective_progress.mixed_trade_goods_needed(goal, res, inf, tg_value)
            if need > budget:
                return None
            surplus = (
                max(0, res - goal) + max(0, inf - goal)
                + (need - goal) * tg_value - (max(0, goal - res) + max(0, goal - inf))
            )
            return (need, surplus, n)

        best: tuple[int, int, int] | None = None
        for assignment in itertools.product((0, 1, 2), repeat=len(values)):
            res = inf = 0
            for (rv, iv), side in zip(values.values(), assignment, strict=True):
                if side == 1:
                    res += rv
                elif side == 2:
                    inf += iv
            cost = cost_of(res, inf, sum(1 for s in assignment if s))
            if cost is not None and (best is None or cost < best):
                best = cost

        plan = objective_progress.mixed_spend_plan(values, budget, goal, tg_value)
        if best is None:
            assert plan is None
            continue
        assert plan is not None
        res_list, inf_list, tg = plan
        res = sum(values[p][0] for p in res_list)
        inf = sum(values[p][1] for p in inf_list)
        assert cost_of(res, inf, len(res_list) + len(inf_list)) == best
        assert tg == best[0]


def test_mixed_spend_plan_states_stay_small(monkeypatch: pytest.MonkeyPatch) -> None:
    """Attempt 2: with ~20 planets the DP offers stay bounded (a reached side is never
    extended) instead of growing with every partial sum."""
    calls = 0
    original = objective_progress._offer_mixed_state

    def counting(*args: Any) -> None:
        nonlocal calls
        calls += 1
        original(*args)

    monkeypatch.setattr(objective_progress, "_offer_mixed_state", counting)
    values = {f"p{i:02d}": (i % 5 + 1, (i + 2) % 5 + 1) for i in range(20)}
    goal = 6
    largest = max(max(r, v) for r, v in values.values())
    plan = objective_progress.mixed_spend_plan(values, 12, goal, 1)
    assert plan is not None
    # Per axis the sums run 0..(goal-1)+largest, so at most (goal+largest)^2 states exist
    # at any step and each planet offers at most 2 extensions per state.
    assert calls <= len(values) * 2 * (goal + largest) ** 2, calls


def test_pay_for_resource_objective_exhausts_planets(registry: StaticDataRegistry) -> None:
    big = [pid for pid, p in registry.planets.items() if p.resources >= 2][:5]
    state = _state(a=SystemState(position="a", system_id="x",
                                 planet_owners=dict.fromkeys(big, "p1")))
    state.players["p1"].trade_goods = 8
    paid = objective_payment.pay_for_objective(state, registry, HexGrid(), "p1", "monument")
    exhausted = paid.players["p1"].exhausted_planets
    spent = sum(registry.planets[p].resources for p in exhausted)
    assert exhausted and spent + (8 - paid.players["p1"].trade_goods) >= 8


# ------------------------------------------------------------------ jawna płatność gracza


def test_explicit_payment_uses_chosen_planets(registry: StaticDataRegistry) -> None:
    big = [pid for pid, p in registry.planets.items() if p.resources >= 2][:3]
    state = _state(a=SystemState(position="a", system_id="x",
                                 planet_owners=dict.fromkeys(big, "p1")))
    state.players["p1"].trade_goods = 8
    chosen = big[-1]
    need = objective_progress.threshold("monument", state, registry)
    pay = objective_payment.ObjectivePayment(
        planets=[chosen], trade_goods=max(0, need - registry.planets[chosen].resources)
    )
    paid = objective_payment.pay_for_objective(
        state, registry, HexGrid(), "p1", "monument", pay
    )
    assert paid.players["p1"].exhausted_planets == [chosen]
    assert paid.players["p1"].trade_goods == 8 - pay.trade_goods


def test_explicit_payment_too_low_is_rejected(registry: StaticDataRegistry) -> None:
    big = next(pid for pid, p in registry.planets.items() if p.resources >= 2)
    state = _state(a=SystemState(position="a", system_id="x", planet_owners={big: "p1"}))
    state.players["p1"].trade_goods = 8
    with pytest.raises(ValueError, match="too low"):
        objective_payment.pay_for_objective(
            state, registry, HexGrid(), "p1", "monument",
            objective_payment.ObjectivePayment(planets=[big]),
        )


def test_explicit_token_payment_picks_pools(registry: StaticDataRegistry) -> None:
    state = _state()
    player = state.players["p1"]
    player.tactical_cc, player.fleet_cc, player.strategic_cc = 3, 3, 3
    goal = objective_progress.threshold("lead", state, registry)
    pay = objective_payment.ObjectivePayment(tokens={"fleet": goal})
    paid = objective_payment.pay_for_objective(state, registry, HexGrid(), "p1", "lead", pay)
    assert paid.players["p1"].fleet_cc == 3 - goal
    assert paid.players["p1"].tactical_cc == 3
    with pytest.raises(ValueError, match="exactly"):
        objective_payment.pay_for_objective(
            state, registry, HexGrid(), "p1", "lead",
            objective_payment.ObjectivePayment(tokens={"fleet": goal - 1}),
        )


def test_explicit_fragment_choice_and_spend_spec(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].relic_fragments = ["crf1", "hrf1", "irf1"]
    pay = objective_payment.ObjectivePayment(fragments=["hrf1", "irf1"])
    paid = objective_payment.pay_for_objective(state, registry, HexGrid(), "p1", "dhw", pay)
    assert paid.players["p1"].relic_fragments == ["crf1"]
    spec = objective_payment.spend_spec(state, registry, HexGrid(), "p1", "dhw")
    assert spec is not None
    assert spec["kind"] == "fragments" and spec["fragments"] == ["crf1", "hrf1", "irf1"]
    assert objective_payment.spend_spec(state, registry, HexGrid(), "p1", "ds") is None


# ------------------------------------------------------------------ only ships count as ships


def _ring_grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18", hex_override=Hex(0, 0, 0))
    for index, neighbour in enumerate(Hex(0, 0, 0).neighbors()):
        grid.place_system(f"1{index:02d}", "19", hex_override=neighbour)
    grid.build_edges()
    return grid


@ruling("C_objectives/control-the-region/1", "C_objectives/control-the-region/2")
def test_ground_forces_and_floating_docks_in_space_are_not_ships(
    registry: StaticDataRegistry,
) -> None:
    """Raise a Fleet bug: transported infantry/mechs and a Floating Factory (space dock in the
    space area) were summed as ships; fighters still count for "ships" objectives."""
    grid = _ring_grid()
    state = _state(
        **{
            "100": SystemState(position="100", system_id="19", space_units={
                "p1": {"carrier": 2, "infantry": 4, "mech": 2, "spacedock": 1},
            }),
            "101": SystemState(position="101", system_id="19",
                               space_units={"p1": {"infantry": 2, "spacedock": 1}}),
            "102": SystemState(position="102", system_id="19",
                               space_units={"p1": {"fighter": 2}}),
        }
    )
    assert _progress(state, registry, "raise_fleet", grid) == 2
    assert _progress(state, registry, "command_armada", grid) == 2
    assert _progress(state, registry, "ctr", grid) == 2  # 100 + fighters-only 102, not 101


@ruling("C_objectives/intimidate-council/2", "C_objectives/become-the-gatekeeper/2",
        "C_objectives/intimidate-council/1")
def test_ship_objectives_ignore_ground_forces_in_space(registry: StaticDataRegistry) -> None:
    grid = _ring_grid()
    state = _state(
        **{
            "000": SystemState(position="000", system_id="18", planet_owners={"mr": "p1"},
                               space_units={"p1": {"cruiser": 2, "infantry": 3}}),
            "100": SystemState(position="100", system_id="19",
                               space_units={"p1": {"mech": 1}}),
        }
    )
    assert _progress(state, registry, "intimidate", grid) == 0
    assert _progress(state, registry, "ose", grid) == 2  # 2 cruisers, not 5 units
    state.systems["a"] = SystemState(position="a", system_id="26",  # alpha wormhole
                                     space_units={"p1": {"infantry": 2}})
    state.systems["b"] = SystemState(position="b", system_id="25",  # beta wormhole
                                     space_units={"p1": {"destroyer": 1}})
    assert _progress(state, registry, "btgk", grid) == 1


def test_cut_supply_lines_counts_floating_factory(registry: StaticDataRegistry) -> None:
    """Cut Supply Lines: a Saar Floating Factory in the space area is another player's dock."""
    state = _state(
        a=SystemState(position="a", system_id="19", space_units={
            "p1": {"destroyer": 1}, "p2": {"spacedock": 1},
        }),
        b=SystemState(position="b", system_id="19", space_units={
            "p1": {"infantry": 1}, "p2": {"carrier": 1},
        }, planet_units={"x": {"p2": {"spacedock": 1}}}),
    )
    assert _progress(state, registry, "csl") == 1  # a counts; b has only infantry of p1
