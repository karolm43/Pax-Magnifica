"""Testy walidacji produkcji (E8-T6): limit, budżet, blokada statków (RULES.md 33.2)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import payment, production, save_migrations, variants
from src.core.event_store import EventStore
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    ProductionGrant,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.production import ProductionOrder
from src.core.registry import StaticDataRegistry
from tests.pax_kit import bound_registry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.build_edges()
    return grid


def _state_with_dock_on_jord(
    *, trade_goods: int = 0, exhausted: bool = False
) -> GameState:
    """Gracz p1 z dokiem na Jord (res=4 → PRODUCTION 4+2=6) w aktywnym systemie 000."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.PRODUCTION,
        players={
            "p1": PlayerState(
                player_id="p1",
                faction="sol",
                trade_goods=trade_goods,
                exhausted_planets=["jord"] if exhausted else [],
            )
        },
        systems={
            "000": SystemState(
                position="000",
                system_id="18",
                planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1}}},
            )
        },
    )


def test_production_limit_dock_plus_planet_resources(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord()
    # Bazowy dok "+2" na Jord (res 4) → limit 6.
    assert production.production_limit(state, grid, registry, "p1") == 6


def test_budget_counts_ready_planets_and_tg(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord(trade_goods=3)
    # Jord gotowa (res 4) + 3 TG = 7.
    assert production.available_budget(state, registry, "p1") == 7


def test_budget_excludes_exhausted_planet(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord(trade_goods=3, exhausted=True)
    # Jord wyczerpana → tylko 3 TG.
    assert production.available_budget(state, registry, "p1") == 3


def test_budget_counts_the_triad_pseudo_planet(registry: StaticDataRegistry) -> None:
    """The Triad (relic spent like a planet card) is part of the production budget."""
    state = _state_with_dock_on_jord()
    player = state.players["p1"]
    player.relics = ["thetriad"]
    player.relic_fragments = ["crf1", "hrf1"]  # two fragment types → 3 + 2 = 5
    # Jord 4 + The Triad 5 = 9.
    assert production.available_budget(state, registry, "p1") == 9


def test_budget_excludes_exhausted_triad(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord()
    player = state.players["p1"]
    player.relics = ["thetriad"]
    player.exhausted_relics = ["thetriad"]
    assert production.available_budget(state, registry, "p1") == 4


def test_budget_counts_offboard_planet(registry: StaticDataRegistry) -> None:
    """Custodia Vigilia (off-board) is a ready planet for the production budget."""
    state = _state_with_dock_on_jord(exhausted=True)
    state.offboard_planets = {"custodiavigilia": "p1"}
    assert production.available_budget(state, registry, "p1") == 2


def test_produce_pays_with_an_offboard_planet(registry: StaticDataRegistry) -> None:
    """A player whose only ready resource source is an off-board planet produces a unit."""
    grid = _grid()
    state = _state_with_dock_on_jord(exhausted=True)
    state.offboard_planets = {"custodiavigilia": "p1"}
    production.validate_production(
        state, grid, registry, "p1", [ProductionOrder("destroyer", 1)]
    )
    new = production.produce(
        state, grid, registry, "p1", [ProductionOrder("destroyer", 1)]
    )
    assert new.systems["000"].space_units["p1"]["destroyer"] == 1
    assert "custodiavigilia" in new.players["p1"].exhausted_planets
    assert production.available_budget(new, registry, "p1") == 0


def test_production_view_lists_offboard_planet(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord()
    state.offboard_planets = {"custodiavigilia": "p1"}
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    view = client.get("/tactical/production/view").json()
    card = next(p for p in view["planets"] if p["planet"] == "custodiavigilia")
    assert card["name"] == "Custodia Vigilia"
    assert card["position"] == "" and card["inActiveSystem"] is False
    assert (card["resources"], card["influence"], card["payValue"]) == (2, 3, 2)
    assert card["exhausted"] is False


def test_validate_accepts_a_build_paid_with_the_triad(
    registry: StaticDataRegistry,
) -> None:
    """3 cruisers cost 6 > Jord's 4, but The Triad (5) makes the build legal and payable."""
    grid = _grid()
    state = _state_with_dock_on_jord()
    player = state.players["p1"]
    player.relics = ["thetriad"]
    player.relic_fragments = ["crf1", "hrf1"]
    production.validate_production(
        state, grid, registry, "p1", [ProductionOrder("cruiser", 3)]
    )
    new = production.produce(
        state, grid, registry, "p1", [ProductionOrder("cruiser", 3)]
    )
    assert new.systems["000"].space_units["p1"]["cruiser"] == 3
    assert "thetriad" in new.players["p1"].exhausted_relics
    assert production.available_budget(new, registry, "p1") == 0


def test_validate_ok_within_limit_and_budget(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=10)
    # 1 destroyer (koszt 1, limit 1 szt.) — mieści się (limit 6, budżet 4+10).
    production.validate_production(
        state, grid, registry, "p1", [ProductionOrder("destroyer", 1)]
    )


def test_validate_rejects_over_limit(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=100)
    # 7 infantry > limit 6 (każda sztuka liczy do limitu).
    with pytest.raises(ValueError, match="Production limit exceeded"):
        production.validate_production(
            state, grid, registry, "p1", [ProductionOrder("infantry", 7)]
        )


def test_validate_rejects_over_budget(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=0)
    # Dreadnought kosztuje 4; budżet = 4 (Jord) → ok. Dwa = 8 > 4 → ale limit 6 ok,
    # budżet nie. Sprawdźmy koszt: użyjmy cruiserów (koszt 2 każdy): 3×2=6 > budżet 4.
    with pytest.raises(ValueError, match="Not enough resources"):
        production.validate_production(
            state, grid, registry, "p1", [ProductionOrder("cruiser", 3)]
        )


def test_validate_rejects_ships_when_enemy_present(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=100)
    # Dodaj obce statki w aktywnym systemie → blokada statków.
    state.systems["000"].space_units["p2"] = {"destroyer": 1}
    state.players["p2"] = PlayerState(player_id="p2")
    with pytest.raises(ValueError, match="blockade"):
        production.validate_production(
            state, grid, registry, "p1", [ProductionOrder("destroyer", 1)]
        )
    # Ale siły naziemne można produkować mimo blokady.
    production.validate_production(
        state, grid, registry, "p1", [ProductionOrder("infantry", 2)]
    )


def test_validate_no_active_system_rejected(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord()
    state.active_system = None
    with pytest.raises(ValueError, match="No active system"):
        production.validate_production(
            state, grid, registry, "p1", [ProductionOrder("infantry", 1)]
        )


def test_dual_production_cost_pairs(registry: StaticDataRegistry) -> None:
    grid = _grid()
    # 2 infantry = 1 koszt (para). Koszt infantry = 1 → 1 zasób. Budżet 4 (Jord).
    state = _state_with_dock_on_jord()
    production.validate_production(
        state, grid, registry, "p1", [ProductionOrder("infantry", 2)]
    )


# --- produce(): płatność, limit wspólny dla akcji, strefy, rezerwa (RULES.md 33.3) ---


def test_produce_exhausts_planet_and_places_units(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=3)
    new = production.produce(
        state, grid, registry, "p1", [ProductionOrder("cruiser", 1)],
        production.Spend(planets=("jord",)),
    )
    assert new.systems["000"].space_units["p1"]["cruiser"] == 1
    assert "jord" in new.players["p1"].exhausted_planets
    assert new.players["p1"].trade_goods == 3  # TG nietknięte
    assert new.production_used == 1
    # Stan wejściowy bez zmian.
    assert state.players["p1"].exhausted_planets == []


def _brute_pick(values: dict[str, int], need: int) -> list[str]:
    """Best subset by walking ALL subsets: smallest surplus, then fewest planets, then the
    lexicographically smallest id list. When the positive planets cannot reach ``need``, all
    of them (trade goods cover the rest)."""
    import itertools

    if need <= 0:
        return []
    ids = sorted(pid for pid, value in values.items() if value > 0)
    if sum(values[pid] for pid in ids) < need:
        return ids
    subsets: list[tuple[str, ...]] = [
        combo
        for size in range(len(ids) + 1)
        for combo in itertools.combinations(ids, size)
        if sum(values[pid] for pid in combo) >= need
    ]
    best: tuple[str, ...] | None = None
    best_key: tuple[int, int, tuple[str, ...]] | None = None
    for combo in subsets:
        key = (sum(values[p] for p in combo) - need, len(combo), combo)
        if best_key is None or key < best_key:
            best, best_key = combo, key
    return list(best or ())


@pytest.mark.parametrize(
    "values,need",
    [
        ({"a": 3, "b": 3, "c": 2, "d": 2, "e": 1}, 4),  # 2+2 or 3+1, never 3+3 (surplus 0)
        ({"a": 3, "b": 3, "c": 2, "d": 2, "e": 1}, 6),
        ({"a": 4, "b": 2, "c": 2, "d": 1}, 4),  # fewer planets: "a" alone
        ({"b": 2, "a": 2, "c": 2}, 4),  # lexicographic tie: ("a", "b")
        ({"a": 0, "b": 2, "c": 1}, 2),  # a zero-value planet never helps
        ({"a": 0, "b": 2, "c": 1}, 9),  # cost above all planets together: all positive
        ({"a": 5}, 0),
        ({}, 3),
        ({"a": 1, "b": 1, "c": 4, "d": 3, "e": 2, "f": 2}, 7),
    ],
)
def test_pick_planets_matches_all_subsets(values: dict[str, int], need: int) -> None:
    assert payment.pick_planets(values, need) == _brute_pick(values, need)


def _brute_payment(
    values: dict[str, int], need: int, trade_goods: int, worth: int
) -> tuple[list[str], int]:
    """Best payment by walking ALL subsets x trade-good counts: first the smallest number of
    trade goods that can close the gap (0 while the planets can cover ``need``), then no subset
    loses less (smallest total paid, then fewest planets, then lexicographic ids). When even
    all trade goods do not suffice: all positive planets and all trade goods."""
    import itertools

    if need <= 0:
        return [], 0
    ids = sorted(pid for pid, value in values.items() if value > 0)
    total = sum(values[pid] for pid in ids)
    tg_needed = 0 if total >= need else -(-(need - total) // worth)
    if tg_needed > trade_goods:
        return ids, trade_goods
    subsets = [
        combo
        for size in range(len(ids) + 1)
        for combo in itertools.combinations(ids, size)
    ]
    covering = [
        combo
        for combo in subsets
        if sum(values[p] for p in combo) + tg_needed * worth >= need
    ]
    best: tuple[str, ...] | None = None
    best_key: tuple[int, int, tuple[str, ...]] | None = None
    for combo in covering:
        key = (sum(values[p] for p in combo) + tg_needed * worth - need, len(combo), combo)
        if best_key is None or key < best_key:
            best, best_key = combo, key
    return list(best or ()), tg_needed


@pytest.mark.parametrize(
    "values,need,trade_goods",
    [
        ({"a": 5, "b": 2, "c": 1}, 9, 5),  # Mirror example: 5+2 and 1 TG (worth 2) loses nothing
        ({"a": 5, "b": 2, "c": 1}, 9, 0),  # no trade goods: everything, still short
        ({"a": 5, "b": 2, "c": 1}, 9, 1),  # exactly the one trade good needed
        ({"a": 3, "b": 3, "c": 2, "d": 2, "e": 1}, 10, 3),  # planets cover: no TG spent
        ({"a": 4, "b": 1, "c": 1}, 8, 2),  # gap 2 closed by 1 TG; re-pick planets for 6
        ({"a": 4, "b": 1, "c": 1, "d": 0}, 12, 1),  # even all TG do not suffice
        ({"a": 0, "b": 3}, 2, 4),  # zero-value planet never picked
    ],
)
def test_pick_payment_worth_two_matches_all_subsets(
    values: dict[str, int], need: int, trade_goods: int
) -> None:
    assert payment.pick_payment(values, need, trade_goods, 2) == _brute_payment(
        values, need, trade_goods, 2
    )


def test_pick_payment_mirror_example() -> None:
    """Planets 5, 2, 1 against a cost of 9 with trade goods worth 2: 5+2 plus one trade good
    pays exactly 9 and keeps a planet - not 5+2+1 plus one trade good (10)."""
    assert payment.pick_payment({"a": 5, "b": 2, "c": 1}, 9, 5, 2) == (["a", "b"], 1)


def _planets_with_resources(
    registry: StaticDataRegistry, resources: list[int]
) -> list[str]:
    """One planet id per requested resource value (data-driven), Jord excluded."""
    found: list[str] = []
    for amount in resources:
        found.append(
            next(
                p.id
                for p in registry.planets.values()
                if p.resources == amount and p.id != "jord" and p.id not in found
            )
        )
    return found


def test_auto_pay_cost_4_loses_nothing(registry: StaticDataRegistry) -> None:
    """Cost 4 from ready 3, 3, 2, 2, 1 planets: Auto loses nothing and spends no TG."""
    state = _state_with_dock_on_jord(trade_goods=5)
    state.players["p1"].exhausted_planets = ["jord"]
    picked = _planets_with_resources(registry, [3, 3, 2, 2, 1])
    state.systems["000"].planet_owners.update(dict.fromkeys(picked, "p1"))
    values = {pid: production.pay_value(state, registry, pid, "p1") for pid in picked}
    spend = production.auto_pay(state, registry, "p1", 4)
    assert list(spend.planets) == _brute_pick(values, 4)
    assert sum(values[pid] for pid in spend.planets) == 4  # no surplus lost
    assert spend.trade_goods == 0  # planets cover it, so no TG


def test_freelancers_zero_resources_planet_pays_three(
    registry: StaticDataRegistry,
) -> None:
    """Freelancers (influence as resources): a ready 0/3 planet pays cost 3, by hand and Auto."""
    planet = next(
        p.id
        for p in registry.planets.values()
        if p.resources == 0 and p.influence == 3 and p.id != "jord"
    )
    state = _card_grant_production_state()
    state.players["p1"].exhausted_planets = ["jord"]
    state.systems["000"].planet_owners[planet] = "p1"
    assert production.pay_value(state, registry, planet, "p1") == 3
    assert production.auto_pay(state, registry, "p1", 3) == production.Spend((planet,), 0)
    grid = _grid()
    for spend in (production.Spend((planet,), 0), None):  # by hand, then Auto
        new = production.produce(
            state.clone(), grid, registry, "p1",
            [ProductionOrder("carrier", 1)], spend,
        )
        assert new.systems["000"].space_units["p1"]["carrier"] == 1
        assert planet in new.players["p1"].exhausted_planets


def test_produce_auto_pay_prefers_planets_then_tg(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=5)
    # Dreadnought kosztuje 4 → pokrywa go sama Jord (res 4), TG zostają.
    new = production.produce(
        state, grid, registry, "p1", [ProductionOrder("dreadnought", 1)]
    )
    assert new.players["p1"].exhausted_planets == ["jord"]
    assert new.players["p1"].trade_goods == 5


def test_produce_rejects_underpayment(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=10)
    with pytest.raises(ValueError, match="Payment too low"):
        production.produce(
            state, grid, registry, "p1", [ProductionOrder("dreadnought", 1)],
            production.Spend(trade_goods=2),
        )


def test_produce_limit_is_shared_across_calls(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=20)
    state = production.produce(
        state, grid, registry, "p1", [ProductionOrder("fighter", 5)],
        production.Spend(trade_goods=3),
    )
    assert state.production_used == 5
    # Limit 6, wyprodukowano 5 → kolejne 2 nie wejdą.
    with pytest.raises(ValueError, match="Production limit exceeded"):
        production.produce(
            state, grid, registry, "p1", [ProductionOrder("fighter", 2)],
            production.Spend(trade_goods=1),
        )


def test_produce_ground_requires_producing_planet(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=5)
    with pytest.raises(ValueError, match="requires a planet"):
        production.produce(
            state, grid, registry, "p1", [ProductionOrder("infantry", 2)]
        )
    with pytest.raises(ValueError, match="Cannot place"):
        production.produce(
            state, grid, registry, "p1", [ProductionOrder("infantry", 2, zone="nowhere")]
        )
    new = production.produce(
        state, grid, registry, "p1", [ProductionOrder("infantry", 2, zone="jord")]
    )
    assert new.systems["000"].planet_units["jord"]["p1"]["infantry"] == 2


def test_produce_respects_reinforcements(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=20)
    state.systems["000"].space_units["p1"] = {"flagship": 1}
    with pytest.raises(ValueError, match="reinforcements"):
        production.produce(
            state, grid, registry, "p1", [ProductionOrder("flagship", 1)]
        )
    assert production.reinforcements_left(state, "p1", "infantry") is None


def test_split_infantry_pays_one_pair(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=0)
    state.systems["000"].planet_units["jord"]["p1"]["pds"] = 1
    # 2 piechoty rozbite na 1+1 = jedna para = jeden koszt (1), nie dwa.
    orders = [
        ProductionOrder("infantry", 1, zone="jord"),
        ProductionOrder("infantry", 1, zone="jord"),
    ]
    assert production.order_cost(state, registry, "p1", orders) == 1
    production.validate_production(state, grid, registry, "p1", orders)


def test_production_view_and_produce_api(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord(trade_goods=2)
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    view = client.get("/tactical/production/view").json()
    assert view["active"] is True
    assert view["limit"] == 6 and view["remaining"] == 6
    assert view["groundZones"] == ["jord"]
    assert view["tradeGoods"] == 2
    jord = next(p for p in view["planets"] if p["planet"] == "jord")
    assert jord["resources"] == 4 and jord["exhausted"] is False
    assert all(u["baseType"] not in ("pds", "spacedock") for u in view["units"])

    resp = client.post(
        "/tactical/produce",
        json={
            "faction": "sol",
            "orders": [{"baseType": "infantry", "count": 2, "zone": "jord"}],
            "spend": {"planets": ["jord"], "tradeGoods": 0},
        },
    )
    assert resp.status_code == 200
    after = client.get("/tactical/production/view").json()
    assert after["used"] == 2 and after["remaining"] == 4
    assert next(p for p in after["planets"] if p["planet"] == "jord")["exhausted"] is True

    bad = client.post(
        "/tactical/produce",
        json={"faction": "sol", "orders": [{"baseType": "infantry", "count": 2, "zone": "jord"}],
              "spend": {"planets": ["jord"]}},
    )
    assert bad.status_code == 422


def test_production_view_shows_a_card_grant_discount(
    registry: StaticDataRegistry,
) -> None:
    """T-0246: the window shows the grant's flat discount, the same total ``order_cost`` charges."""
    state = _state_with_dock_on_jord()
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", units=2, free=True, cost_delta=-4.0,
        source="The Forgotten",
    )
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    view = client.get("/tactical/production/view").json()
    assert view["grant"]["source"] == "The Forgotten"
    assert view["costReduction"] == 4.0
    assert {"name": "The Forgotten", "amount": 4.0} in view["costReductionSources"]


def test_production_view_carries_grant_cost_and_limit_fields(
    registry: StaticDataRegistry,
) -> None:
    """T-0805: the window receives the grant's multiplier, override and unit limits."""
    state = _state_with_dock_on_jord()
    state.production_grant = ProductionGrant(
        player_id="p1",
        position="000",
        units=1,
        free=True,
        ships_only=True,
        cost_multiplier=2.0,
        cost_override=1.0,
        max_unit_cost=4.0,
        type_limits={"cruiser": 1},
        source="Sling Relay",
    )
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    view = client.get("/tactical/production/view").json()
    grant = view["grant"]
    assert grant["costMultiplier"] == 2.0
    assert grant["costOverride"] == 1.0
    assert grant["typeLimits"] == {"cruiser": 1}
    assert grant["maxUnitCost"] == 4.0
    assert view["freeCost"] is False


def test_production_view_reports_the_free_cost_permit(
    registry: StaticDataRegistry,
) -> None:
    """T-0805: Harrugh Gefhara's free-cost permit reaches the window so it prices at 0."""
    from src.core import active_effects
    from src.core.game_events import Duration
    from src.core.hooks.factions.hacan import HERO_FREE

    state = _state_with_dock_on_jord()
    active_effects.add_effect(state, HERO_FREE, Duration.TACTICAL_ACTION, owner="p1")
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    view = client.get("/tactical/production/view").json()
    assert view["freeCost"] is True


def test_production_view_lists_the_triad_by_name(
    registry: StaticDataRegistry,
) -> None:
    """The production window lists a relic pseudo-planet by name with its live value."""
    state = _state_with_dock_on_jord(trade_goods=0)
    state.players["p1"].relics = ["thetriad"]
    state.players["p1"].relic_fragments = ["crf1", "hrf1"]
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    view = client.get("/tactical/production/view").json()
    triad = next(p for p in view["planets"] if p["planet"] == "relic:thetriad")
    assert triad["name"] == "The Triad"
    assert (triad["resources"], triad["influence"], triad["payValue"]) == (5, 5, 5)
    assert triad["exhausted"] is False and triad["inActiveSystem"] is False


def test_demilitarized_zone_planet_is_not_a_ground_zone(
    registry: StaticDataRegistry,
) -> None:
    """Official PoK text (all content sets): nothing can be produced on a DMZ planet.

    ``assets/data/explores/explores.json:71`` - "Attach: Units cannot be committed to, produced
    on, or placed on this planet"; ``docs/rules_tirules/C_exploration_cards.md#Demilitarized Zone``.
    """
    state = _state_with_dock_on_jord(trade_goods=6)
    state.planet_attachments["jord"] = ["dmz"]
    grid = _grid()
    assert production.allowed_ground_zones(state, registry, "p1", "000") == []
    with pytest.raises(ValueError, match="Cannot place"):
        production.produce(
            state, grid, registry, "p1", [ProductionOrder("infantry", 1, zone="jord")]
        )

    # The production window no longer offers the planet, and the API refuses the order.
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    view = client.get("/tactical/production/view").json()
    assert view["groundZones"] == []
    resp = client.post(
        "/tactical/produce",
        json={
            "faction": "sol",
            "orders": [{"baseType": "infantry", "count": 1, "zone": "jord"}],
            "spend": {"planets": ["jord"], "tradeGoods": 0},
        },
    )
    assert resp.status_code == 422
    assert "Demilitarized Zone" in resp.json()["detail"]


def _integrated_economy_grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "19")
    grid.place_system("101", "102")
    grid.build_edges()
    return grid


def _integrated_economy_state() -> GameState:
    """PAX Integrated Economy: a home dock+PDS and a fighter in adjacent 101."""
    home = SystemState(
        position="000",
        system_id="19",
        planet_owners={"wellon": "p1"},
        planet_units={"wellon": {"p1": {"spacedock": 1, "pds": 1}}},
    )
    near = SystemState(
        position="101", system_id="102", space_units={"p1": {"fighter": 1}}
    )
    near.planet_owners["andeara"] = "p1"
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=None,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1",
                faction="sol",
                home_position="000",
                technologies=["ie"],
                trade_goods=6,
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={"000": home, "101": near},
    )
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", standalone=True, source="Integrated Economy"
    )
    return state


def test_integrated_economy_never_offers_or_places_on_a_dmz_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Integrated Economy follows the DMZ restriction of the destination planet."""
    state = _integrated_economy_state()
    grid = _integrated_economy_grid()
    with bound_registry(pax_registry):
        found = production.integrated_economy_destinations(
            state, grid, pax_registry, "p1"
        )
        near = next(d for d in found if d["position"] == "101")
        assert near["planets"] == ["andeara"]  # offered while the planet is not a DMZ

        state.planet_attachments["andeara"] = ["dmz"]
        found = production.integrated_economy_destinations(
            state, grid, pax_registry, "p1"
        )
        assert next(d for d in found if d["position"] == "101")["planets"] == []

        with pytest.raises(ValueError, match="Demilitarized Zone"):
            production.produce(
                state,
                grid,
                pax_registry,
                "p1",
                [ProductionOrder("infantry", 2, zone="wellon")],
                adjacent=[
                    production.AdjacentPlacement(
                        "101", "infantry", 1, zone="andeara"
                    )
                ],
            )


def test_integrated_economy_adjacent_allowance_is_per_production_use(
    pax_registry: StaticDataRegistry,
) -> None:
    """The floor(structures / 2) allowance is not per call: earlier placements still count.

    Two produce calls in one PRODUCTION use may not put 2 units in adjacent systems when the
    allowance is 1 (T-0225).
    """
    state = _integrated_economy_state()
    state.production_adjacent = {"101": {"space": {"destroyer": 1}}}
    with bound_registry(pax_registry), pytest.raises(ValueError, match="at most 1 produced unit"):
        production.produce(
            state,
            _integrated_economy_grid(),
            pax_registry,
            "p1",
            [ProductionOrder("destroyer", 1)],
            adjacent=[production.AdjacentPlacement("101", "destroyer", 1)],
        )


def test_integrated_economy_clause1_works_only_during_the_owners_turn(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX 1.1: "During your turn" - an off-turn production gets no adjacent placement."""
    state = _integrated_economy_state()
    with bound_registry(pax_registry):
        assert production.integrated_economy_allowance(state, pax_registry, "p1") == 1
        state.active_player_id = "p2"
        assert production.integrated_economy_allowance(state, pax_registry, "p1") == 0
        with pytest.raises(ValueError, match="No effect lets you"):
            production.produce(
                state, _integrated_economy_grid(), pax_registry, "p1",
                [ProductionOrder("destroyer", 1)],
                adjacent=[production.AdjacentPlacement("101", "destroyer", 1)],
            )


def test_integrated_economy_adjacent_placed_sums_the_whole_use() -> None:
    """`adjacent_placed` is the `placed` the production view sends (T-0231).

    Every adjacent placement of one PRODUCTION use counts, whatever system or zone it went to, so
    the window can start a second order with ``allowance - placed`` free slots.
    """
    state = _integrated_economy_state()
    assert production.adjacent_placed(state) == 0
    state.production_adjacent = {
        "101": {"space": {"destroyer": 1}},
        "102": {"space": {"fighter": 1, "cruiser": 2}, "andeara": {"infantry": 1}},
    }
    assert production.adjacent_placed(state) == 5


# --- Arborec: osobne zdolności PRODUCTION (R_production) ---

def _arborec_state(infantry: int = 2) -> GameState:
    """Arborec: dok na Jord (PRODUCTION 6) + piechota Letani Warrior (PRODUCTION 1 za sztukę)."""
    state = _state_with_dock_on_jord(trade_goods=100)
    state.players["p1"].faction = "arborec"
    state.systems["000"].planet_units["jord"]["p1"]["infantry"] = infantry
    return state


def test_arborec_infantry_is_separate_production(registry: StaticDataRegistry) -> None:
    state = _arborec_state(infantry=2)
    prods = {p.base_type: p for p in production.producers(state, registry, "p1", "000")}
    assert prods["spacedock"].value == 6 and prods["spacedock"].forbids == ("infantry",)
    assert prods["infantry"].value == 2 and prods["infantry"].per_unit == 1
    assert prods["infantry"].forbids == ()
    # Limit to suma obu zdolności, ale zdolności pozostają rozróżnialne.
    assert production.production_limit(state, _grid(), registry, "p1") == 8


def test_arborec_dock_production_cannot_make_infantry(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid()
    state = _arborec_state(infantry=2)
    # 8 piechoty mieści się w sumie (6+2), ale dok nie może jej produkować → tylko 2.
    with pytest.raises(ValueError, match="cannot produce them"):
        production.validate_production(
            state, grid, registry, "p1", [ProductionOrder("infantry", 3, zone="jord")]
        )
    production.validate_production(
        state, grid, registry, "p1", [ProductionOrder("infantry", 2, zone="jord")]
    )
    # Pozostałe 6 z doku idzie na inne jednostki: razem 8 sztuk jest legalne.
    production.validate_production(
        state, grid, registry, "p1",
        [ProductionOrder("infantry", 2, zone="jord"), ProductionOrder("fighter", 6)],
    )


def test_arborec_restriction_counts_earlier_orders(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid()
    state = _arborec_state(infantry=2)
    state = production.produce(
        state, grid, registry, "p1", [ProductionOrder("infantry", 2, zone="jord")]
    )
    assert state.production_placed == {"jord": {"infantry": 2}}
    assert production.used_by_type(state) == {"infantry": 2}
    # Świeża piechota nie dokłada PRODUCTION w tym samym kroku: limit nadal 8.
    assert production.production_limit(state, grid, registry, "p1") == 8
    # Produkcja piechoty z piechoty wyczerpana; dok nadal nie może jej robić.
    with pytest.raises(ValueError, match="cannot produce them"):
        production.validate_production(
            state, grid, registry, "p1", [ProductionOrder("infantry", 1, zone="jord")]
        )


def test_non_arborec_dock_produces_infantry(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state_with_dock_on_jord(trade_goods=100)
    prods = production.producers(state, registry, "p1", "000")
    assert all(p.forbids == () for p in prods)
    production.validate_production(
        state, grid, registry, "p1", [ProductionOrder("infantry", 6, zone="jord")]
    )


# --- T-0804: produkcja z karty („produce”, bez użycia PRODUCTION) nie zużywa limitu ---


def _card_grant_production_state(*, arborec: bool = False) -> GameState:
    """PRODUCTION-6 dock on Jord plus a Freelancers-style one-shot grant in the active system."""
    state = _state_with_dock_on_jord(trade_goods=20)
    state.players["p1"].faction = "arborec" if arborec else "sol"
    state.production_grant = ProductionGrant(
        player_id="p1",
        position="000",
        units=1,
        influence_as_resources=True,
        source="Freelancers",
    )
    return state


def test_card_grant_production_does_not_eat_the_dock_limit(
    registry: StaticDataRegistry,
) -> None:
    """Grant units stay out of used_by_type: the PRODUCTION 6 dock still accepts 6 units."""
    grid = _grid()
    state = _card_grant_production_state()
    after_grant = production.produce(
        state, grid, registry, "p1",
        [ProductionOrder("infantry", 1, zone="jord")],
        production.Spend(trade_goods=1),
    )
    assert after_grant.systems["000"].planet_units["jord"]["p1"]["infantry"] == 1
    assert after_grant.production_used == 0
    assert production.used_by_type(after_grant) == {}
    assert production.produced_anywhere(after_grant, ("infantry",)) == 0
    production.validate_production(
        after_grant, grid, registry, "p1",
        [ProductionOrder("infantry", 6, zone="jord")],
    )
    done = production.produce(
        after_grant, grid, registry, "p1",
        [ProductionOrder("infantry", 6, zone="jord")],
        production.Spend(trade_goods=3),
    )
    assert done.production_used == 6
    assert done.systems["000"].planet_units["jord"]["p1"]["infantry"] == 7


def test_arborec_dock_full_limit_survives_a_card_grant_infantry(
    registry: StaticDataRegistry,
) -> None:
    """Arborec: a granted infantry is not a dock order in fits_producers; fresh unit adds no
    PRODUCTION (the dock's 6 stays the limit)."""
    grid = _grid()
    state = _card_grant_production_state(arborec=True)
    after_grant = production.produce(
        state, grid, registry, "p1",
        [ProductionOrder("infantry", 1, zone="jord")],
        production.Spend(trade_goods=1),
    )
    assert after_grant.production_used == 0
    assert production.used_by_type(after_grant) == {}
    assert production.production_limit(after_grant, grid, registry, "p1") == 6
    production.validate_production(
        after_grant, grid, registry, "p1", [ProductionOrder("fighter", 6)]
    )
    done = production.produce(
        after_grant, grid, registry, "p1",
        [ProductionOrder("fighter", 6)],
        production.Spend(trade_goods=3),
    )
    assert done.systems["000"].space_units["p1"]["fighter"] == 6
    # The dock still cannot produce infantry itself.
    with pytest.raises(ValueError, match="cannot produce them"):
        production.validate_production(
            after_grant, grid, registry, "p1", [ProductionOrder("infantry", 1, zone="jord")]
        )


def test_card_grant_placement_keys_survive_a_save_roundtrip(
    registry: StaticDataRegistry,
) -> None:
    """The "grant:" key protocol in production_placed survives save -> load unchanged."""
    grid = _grid()
    state = _card_grant_production_state()
    after_grant = production.produce(
        state, grid, registry, "p1",
        [ProductionOrder("infantry", 1, zone="jord")],
        production.Spend(trade_goods=1),
    )
    assert after_grant.production_placed == {"grant:jord": {"infantry": 1}}
    restored = save_migrations.load_state(
        after_grant.model_dump_json(), save_migrations.CURRENT_SAVE_VERSION
    )
    assert restored.production_placed == after_grant.production_placed
    assert production.used_by_type(restored) == {}
    assert production.production_limit(restored, grid, registry, "p1") == 6
