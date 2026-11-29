"""Testy mechanizmu sprawdzania celów (``core/objective_progress`` + ``objective_payment``)."""

from __future__ import annotations

import pytest

from src.core import objective_payment, objective_progress
from src.core.components import ComponentCategory
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import Hex, HexGrid
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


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


# ------------------------------------------------------------------ pokrycie wszystkich kart


def test_every_status_objective_is_covered(registry: StaticDataRegistry) -> None:
    """Każdy cel fazy statusu z katalogu ma próg i ewaluator albo jawny wpis 'ręczny'."""
    missing: list[str] = []
    for category in (ComponentCategory.PUBLIC_OBJECTIVE, ComponentCategory.SECRET_OBJECTIVE):
        for objective_id, card in registry.catalog.all(category).items():
            if getattr(card, "phase", None) != "Status":
                continue
            has_rule = objective_id in objective_progress.MANUAL_OBJECTIVES or (
                objective_id in objective_progress._PROGRESS
            )
            has_goal = objective_id in objective_progress.THRESHOLDS or objective_id == "fc"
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
    plan = objective_progress.mixed_spend_plan([res_planet, inf_planet], registry, 3, 3)
    assert plan is not None
    res_list, inf_list, tg = plan
    assert res_list == [res_planet] and inf_list == [inf_planet] and tg == 3
    # Bez planet: 3 TG + 3 res z TG + 3 inf z TG = 9 TG.
    assert objective_progress.mixed_spend_plan([], registry, 8, 3) is None
    assert objective_progress.mixed_spend_plan([], registry, 9, 3) == ([], [], 9)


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
    need = objective_progress.threshold("monument", state)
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
    goal = objective_progress.threshold("lead", state)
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
