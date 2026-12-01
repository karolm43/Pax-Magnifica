"""Space station rules that are engine behaviour - ``R_space_stations`` notes 2-4 and 6-8 plus
``R_commodities`` notes 3-4, point by point.

Central points: ``core/control.py`` (station control comes from SHIPS, ``sync_station_control``
after every step), ``core/economy.py`` (commodity value and the "exhaust to convert" action),
``core/transaction.py`` (station controllers may transact) and ``core/hooks/space_stations.py``
(the rule-source hooks for notes 7-8). A station has a planet card, so its control lives in
``planet_owners`` - but it is NOT a planet: no planet ability fires (notes 10-13, other stream).

Statuses without a test: ``tests/rulings_status.json`` (other streams: elections, attachments,
structures, objectives, frontier tokens, elimination).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import control, economy, rules_hooks, step_settle, transaction
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.neighbors import neighbors_of
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from src.core.transaction import TransactionSide
from tests.rulings import ruling

STATION = "oluzstation"  # Thunder's Edge: tile 111 (Oluz Station + Tarana)
STATION_2 = "tsionstation"  # Thunder's Edge: tile 109 (Bellatrix + Tsion Station)
PLANET = "tarana"  # an ordinary planet of the first station's system


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    yield


def _state(
    *,
    ships: dict[str, dict[str, int]] | None = None,
    owner: str | None = None,
    neutral_ships: int = 0,
    commodity_value: int = 4,
) -> GameState:
    """Two players and the station's system (tile 111) - ``owner`` already controls the station."""
    space = {pid: dict(units) for pid, units in (ships or {}).items()}
    if neutral_ships:
        space[NEUTRAL_PLAYER_ID] = {"cruiser": neutral_ships}
    system = SystemState(position="101", system_id="111", space_units=space)
    players = {
        "p1": PlayerState(player_id="p1", color="red", commodity_value=commodity_value),
        "p2": PlayerState(player_id="p2", color="blue", commodity_value=commodity_value),
    }
    if owner is not None:
        system.planet_owners[STATION] = owner
        players[owner].controlled_planets = [STATION]
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players=players,
        systems={"101": system},
    )


# ======================================================================= control from ships (2-4)


@ruling("R_space_stations/notes/2")
def test_only_player_with_ships_takes_the_station(registry: StaticDataRegistry) -> None:
    """The only player with ships in the station's system gains control of the station."""
    state = _state(ships={"p2": {"carrier": 1}})
    control.sync_station_control(state, registry)
    assert state.systems["101"].planet_owners[STATION] == "p2"
    assert STATION in state.players["p2"].controlled_planets
    # Ships control a STATION only - the ordinary planet of the same system stays uncontrolled.
    assert PLANET not in state.systems["101"].planet_owners
    # A planet card is gained exhausted: the station card is exhausted for its new controller
    # (⚠️ ASSUMPTION - R_control rules-reference/1 gives the planet card's state; the rulings do
    # not say anything separate for a station card).
    assert STATION in state.players["p2"].exhausted_planets


@ruling("R_space_stations/notes/2")
def test_settle_step_grants_the_station(registry: StaticDataRegistry) -> None:
    """The rule is state-based: it is applied after EVERY step (``step_settle.settle_step``)."""
    state = _state(ships={"p1": {"cruiser": 1}})
    # Both players stay in the game (elimination is not the subject of this test).
    state.systems["101"].planet_units = {PLANET: {"p1": {"infantry": 1}}}
    state.systems["201"] = SystemState(
        position="201", system_id="109",
        planet_units={"bellatrix": {"p2": {"infantry": 1}}},
    )
    after = step_settle.settle_step(state, registry, 0.0, "tactical:move")
    assert after.systems["101"].planet_owners[STATION] == "p1"
    assert "p1" in after.players and "p2" in after.players


@ruling("R_space_stations/notes/2.1")
def test_arriving_ships_do_not_take_control_until_the_combat_is_won(
    registry: StaticDataRegistry,
) -> None:
    """A rival that moves ships in gains the station only after winning the space combat."""
    state = _state(owner="p1", ships={"p1": {"cruiser": 1}})
    state.systems["101"].space_units["p2"] = {"destroyer": 1}
    control.sync_station_control(state, registry)
    assert state.systems["101"].planet_owners[STATION] == "p1"  # contested: nothing changes
    # The combat is over and the rival is the only player with ships left.
    del state.systems["101"].space_units["p1"]
    control.sync_station_control(state, registry)
    assert state.systems["101"].planet_owners[STATION] == "p2"
    assert STATION in state.players["p2"].controlled_planets
    assert STATION not in state.players["p1"].controlled_planets


@ruling("R_space_stations/notes/2.2")
def test_controller_keeps_the_station_after_leaving(registry: StaticDataRegistry) -> None:
    """Moving the ships out does not lose the station: control is retained."""
    state = _state(owner="p1", ships={"p1": {"cruiser": 1}})
    del state.systems["101"].space_units["p1"]
    control.sync_station_control(state, registry)
    assert state.systems["101"].planet_owners[STATION] == "p1"


@ruling("R_space_stations/notes/3")
def test_neutral_ships_do_not_take_the_station(registry: StaticDataRegistry) -> None:
    """There is no neutral player: a neutral ship in the system changes no control."""
    state = _state(owner="p1", neutral_ships=1)
    control.sync_station_control(state, registry)
    assert state.systems["101"].planet_owners[STATION] == "p1"
    # ... and a station in a system with only neutral units stays uncontrolled as well.
    fresh = _state(neutral_ships=1)
    control.sync_station_control(fresh, registry)
    assert STATION not in fresh.systems["101"].planet_owners


@ruling("R_space_stations/notes/4")
def test_ships_with_only_neutral_units_gain_the_station(registry: StaticDataRegistry) -> None:
    """Neutral units are nobody's, so the player's ships are the only PLAYER ships there."""
    state = _state(ships={"p2": {"cruiser": 1}}, neutral_ships=2)
    control.sync_station_control(state, registry)
    assert state.systems["101"].planet_owners[STATION] == "p2"


# ======================================================== exhausting the station (6, commodities 4)


@ruling("R_space_stations/notes/6", "R_commodities/notes/4")
def test_exhausting_a_station_converts_all_commodities(registry: StaticDataRegistry) -> None:
    """At any time: exhaust a controlled station -> all commodities become trade goods."""
    state = _state(owner="p1")
    p1 = state.players["p1"]
    p1.commodities, p1.trade_goods = 3, 1
    converted = economy.convert_station_commodities(state, registry, "p1", STATION)
    assert converted == 3
    assert (p1.commodities, p1.trade_goods) == (0, 4)
    assert STATION in p1.exhausted_planets


@ruling("R_space_stations/notes/6")
def test_conversion_needs_a_ready_station_you_control(registry: StaticDataRegistry) -> None:
    """Only a controlled, ready space station can be exhausted - and never a plain planet."""
    exhausted = _state(owner="p1")
    exhausted.players["p1"].commodities = 2
    exhausted.players["p1"].exhausted_planets = [STATION]
    with pytest.raises(ValueError, match="already exhausted"):
        economy.convert_station_commodities(exhausted, registry, "p1", STATION)
    with pytest.raises(ValueError, match="do not control"):
        not_mine = _state(owner="p2")
        not_mine.players["p1"].commodities = 2
        economy.convert_station_commodities(not_mine, registry, "p1", STATION)
    with pytest.raises(ValueError, match="not a space station"):
        planet = _state(owner="p1")
        planet.systems["101"].planet_owners[PLANET] = "p1"
        planet.players["p1"].controlled_planets = [PLANET]
        planet.players["p1"].commodities = 2
        economy.convert_station_commodities(planet, registry, "p1", PLANET)


@ruling("R_space_stations/notes/6")
def test_conversion_route(registry: StaticDataRegistry) -> None:
    """``POST /stations/convert-commodities`` - the player-initiated action (actor-checked)."""
    from fastapi.testclient import TestClient

    from src.api.app import create_app
    from src.core.event_store import EventStore

    state = _state(owner="p1")
    state.players["p1"].commodities = 2
    client = TestClient(
        create_app(
            registry=StaticDataRegistry(), store=EventStore(":memory:"), initial_state=state
        )
    )
    body = {"faction": "p1", "station": STATION}
    assert client.post("/stations/convert-commodities", json=body).status_code == 200
    after = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert (after.players["p1"].commodities, after.players["p1"].trade_goods) == (0, 2)
    assert STATION in after.players["p1"].exhausted_planets
    # Nothing left to convert on that exhausted station.
    assert client.post("/stations/convert-commodities", json=body).status_code == 422


# ============================================================ commodity value +1 per station (7)


@ruling("R_space_stations/notes/7", "R_commodities/notes/3")
def test_each_controlled_station_raises_the_commodity_value(
    registry: StaticDataRegistry,
) -> None:
    """+1 commodity value per controlled station (cap of the commodities included)."""
    state = _state(owner="p1")
    state.systems["102"] = SystemState(
        position="102", system_id="109", planet_owners={STATION_2: "p1"}
    )
    state.players["p1"].controlled_planets = [STATION, STATION_2]
    assert economy.commodity_value(state, "p1") == 6  # 4 on the faction sheet + 2 stations
    assert economy.commodity_value(state, "p2") == 4  # only the stations' controller
    economy.replenish_commodities(state, "p1")
    assert state.players["p1"].commodities == 6  # the cap grew with the stations
    # Losing a station lowers the value; the commodities over the new value return to the supply.
    control.set_station_control(state, "101", STATION, None)
    assert economy.commodity_value(state, "p1") == 5
    assert state.players["p1"].commodities == 5


@ruling("R_space_stations/notes/7")
def test_commodity_value_counts_only_owned_stations(registry: StaticDataRegistry) -> None:
    """A station card nobody controls (or controlled by another player) adds nothing."""
    state = _state()
    assert economy.commodity_value(state, "p1") == 4
    state.systems["101"].planet_owners[STATION] = "p2"
    state.players["p2"].controlled_planets = [STATION]
    assert economy.commodity_value(state, "p1") == 4
    assert economy.commodity_value(state, "p2") == 5


# ================================================== transactions between station owners (8, 8.1)


def _grid() -> HexGrid:
    """p1's system (101) and p2's system (103) are NOT adjacent."""
    grid = HexGrid()
    for position, system_id in (("000", "18"), ("101", "20"), ("103", "20")):
        grid.place_system(position, system_id)
    grid.build_edges()
    return grid


def _station_state() -> GameState:
    state = _state(owner="p1")
    state.systems["103"] = SystemState(
        position="103", system_id="109", planet_owners={STATION_2: "p2"}
    )
    state.players["p2"].controlled_planets = [STATION_2]
    state.players["p3"] = PlayerState(player_id="p3", color="green")
    state.seating_order = ["p1", "p2", "p3"]
    state.players["p1"].trade_goods = 2
    return state


@ruling("R_space_stations/notes/8", "R_space_stations/notes/8.1")
def test_station_controllers_transact_without_being_neighbours(
    registry: StaticDataRegistry,
) -> None:
    """Two station controllers need not be neighbours; one station is not enough."""
    state = _station_state()
    grid = _grid()
    assert neighbors_of("p1", state, grid) == set()
    assert transaction.reachable(state, grid, "p1", "p2")
    assert not transaction.reachable(state, grid, "p1", "p3")
    new_state = transaction.resolve_transaction(
        state, grid, "p2",
        give=TransactionSide(trade_goods=1), receive=TransactionSide(),
    )
    assert new_state.players["p2"].trade_goods == 1
    assert new_state.players["p1"].trade_goods == 1
    with pytest.raises(ValueError, match="neighbor"):
        transaction.resolve_transaction(
            state, grid, "p3", give=TransactionSide(trade_goods=1), receive=TransactionSide()
        )
