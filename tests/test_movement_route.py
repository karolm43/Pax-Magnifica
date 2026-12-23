"""Testy trasy ruchu: wybór trasy, waypointy, alternatywy i ładunek po drodze (RULES.md 32.3 T3)."""

from __future__ import annotations

import pytest

from src.core import movement, movement_route
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.test_pax_ruling_coverage import pax_ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _grid(anomalies: dict[str, set[str]] | None = None) -> HexGrid:
    """Centrum 000 + pierścień 1 (101–106) + część pierścienia 2 (201–204)."""
    anomalies = anomalies or {}
    grid = HexGrid()
    for pos in ["000", "101", "102", "103", "106", "201", "202", "203", "204"]:
        grid.place_system(pos, "20", anomalies=anomalies.get(pos, set()))
    grid.build_edges()
    return grid


def _state(systems: dict[str, SystemState]) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        players={
            "p1": PlayerState(player_id="p1", color="red", technologies=["cv2"]),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems=systems,
    )


def _carrier_at_202(**extra: SystemState) -> GameState:
    """Carrier II (ruch 2, capacity 6) w 202 — dwie równorzędne trasy: przez 101 albo przez 102."""
    return _state(
        {
            "202": SystemState(position="202", system_id="x", space_units={"p1": {"carrier": 1}}),
            **extra,
        }
    )


def test_route_through_waypoint_picks_requested_branch() -> None:
    state = _carrier_at_202()
    grid = _grid()
    assert movement.route_through(state, grid, "202", ["101"], "p1") == ["202", "101", "000"]
    assert movement.route_through(state, grid, "202", ["102"], "p1") == ["202", "102", "000"]


def test_route_through_blocked_waypoint_returns_none() -> None:
    state = _carrier_at_202(
        **{"101": SystemState(position="101", system_id="x", space_units={"p2": {"cruiser": 1}})}
    )
    assert movement.route_through(state, _grid(), "202", ["101"], "p1") is None
    # Bez waypointu BFS omija zablokowany system.
    assert movement.route_through(state, _grid(), "202", [], "p1") == ["202", "102", "000"]


def test_route_error_detects_gaps_and_blocks() -> None:
    state = _carrier_at_202(
        **{"101": SystemState(position="101", system_id="x", space_units={"p2": {"cruiser": 1}})}
    )
    grid = _grid()
    assert movement.route_error(state, grid, ["202", "102", "000"], "p1") is None
    assert "not adjacent" in (movement.route_error(state, grid, ["202", "000"], "p1") or "")
    assert "blocks movement" in (
        movement.route_error(state, grid, ["202", "101", "000"], "p1") or ""
    )
    assert "end at the active" in (movement.route_error(state, grid, ["202", "102"], "p1") or "")


@pax_ruling("C_leaders/claire-gibson/1")
def test_route_cargo_picks_the_infantry_the_move_would_accept() -> None:
    """PAX Claire Gibson: the route preview lists infantry picked up in a command-token system
    (and only infantry), exactly like ``move_fleet`` (C_leaders/claire-gibson/1)."""
    from src.core import rules_hooks, variants

    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = _state(
        {
            "202": SystemState(position="202", system_id="x", space_units={"p1": {"carrier": 1}}),
            "102": SystemState(
                position="102", system_id="x", command_tokens=["p1"],
                space_units={"p1": {"fighter": 1}},
                planet_units={"lodor": {"p1": {"infantry": 1, "mech": 1}}},
                planet_owners={"lodor": "p1"},
            ),
        }
    )
    state.players["p1"].faction = "sol"
    state.players["p1"].leader_states = {"solcommander": "unlocked"}
    route = ["202", "102", "000"]
    cargo = movement.route_cargo(state, registry, route, "p1")
    picked = {(item.position, item.zone, item.base_type) for item in cargo}
    assert ("102", "lodor", "infantry") in picked
    assert ("102", "lodor", "mech") not in picked
    assert ("102", "space", "fighter") not in picked
    # Without the commander the command-token system offers nothing on this route.
    state.players["p1"].leader_states = {}
    assert not [
        item for item in movement.route_cargo(state, registry, route, "p1")
        if item.position == "102"
    ]


def test_route_rift_rolls_follow_the_anomaly_waiver_per_system() -> None:
    """PAX Shared Research: a rift with a frontier token still rolls; one without is waived."""
    from src.core import variants
    from src.core.game_state import TacticalStep
    from tests.pax_kit import bound_registry

    pax = StaticDataRegistry(content_set=variants.PAX)
    grid = _grid({"102": {"GRAVITY_RIFT"}})
    state = _carrier_at_202(
        **{"102": SystemState(position="102", system_id="x", frontier_token=False)}
    )
    state.tactical_step = TacticalStep.MOVEMENT
    state.decks.agenda_laws["shared_research"] = "for"
    state.decks.content_set = variants.PAX
    with bound_registry(pax):
        waived = movement_route.route_report(state, grid, pax, "202", ["102"], "p1")
        # no token: the rift is waived, so it is not even a rift on the route
        assert waived.rift_nodes == [] and not waived.rift_rolls
        state.systems["102"].frontier_token = True
        token = movement_route.route_report(state, grid, pax, "202", ["102"], "p1")
        assert token.rift_nodes == ["102"] and token.rift_rolls  # the anomaly is NOT waived
        state.decks.agenda_laws.clear()
        no_law = movement_route.route_report(state, grid, pax, "202", ["102"], "p1")
        assert no_law.rift_rolls


def test_legal_routes_lists_alternatives_sorted_by_length() -> None:
    routes = movement.legal_routes(_carrier_at_202(), _grid(), "202", "p1", max_len=3)
    assert routes[0] in (["202", "101", "000"], ["202", "102", "000"])
    assert ["202", "101", "000"] in routes and ["202", "102", "000"] in routes
    assert ["202", "201", "101", "000"] in routes
    assert [len(r) for r in routes] == sorted(len(r) for r in routes)
    # Krótsze limity odcinają dłuższe trasy.
    short = movement.legal_routes(_carrier_at_202(), _grid(), "202", "p1", max_len=2)
    assert all(len(r) == 3 for r in short)


def test_move_fleet_uses_chosen_route_for_range(registry: StaticDataRegistry) -> None:
    state = _carrier_at_202()
    grid = _grid()
    # Trasa przez 201 ma 3 skoki, a Carrier II ma ruch 2.
    with pytest.raises(ValueError, match="Range too short"):
        movement.move_fleet(
            state, grid, registry, "202", {"carrier": 1}, [], "p1",
            route=["202", "201", "101", "000"],
        )
    moved = movement.move_fleet(
        state, grid, registry, "202", {"carrier": 1}, [], "p1", route=["202", "101", "000"]
    )
    assert moved.systems["000"].space_units["p1"]["carrier"] == 1


def test_pickup_along_route_takes_units_from_passed_system(
    registry: StaticDataRegistry,
) -> None:
    state = _carrier_at_202(
        **{
            "101": SystemState(
                position="101",
                system_id="x",
                space_units={"p1": {"fighter": 2}},
                planet_units={"pl": {"p1": {"infantry": 3}}},
            )
        }
    )
    grid = _grid()
    route = ["202", "101", "000"]
    cargo = [
        movement.CargoPickup("fighter", 2, "space", "101"),
        movement.CargoPickup("infantry", 2, "pl", "101"),
    ]
    moved = movement.move_fleet(
        state, grid, registry, "202", {"carrier": 1}, cargo, "p1", route=route
    )
    dest = moved.systems["000"].space_units["p1"]
    assert dest["carrier"] == 1 and dest["fighter"] == 2 and dest["infantry"] == 2
    # Z mijanego systemu zabrano tylko to, co wskazano.
    assert moved.systems["101"].planet_units["pl"]["p1"]["infantry"] == 1
    assert "fighter" not in moved.systems["101"].space_units.get("p1", {})


def test_pickup_requires_system_on_route(registry: StaticDataRegistry) -> None:
    state = _carrier_at_202(
        **{"101": SystemState(position="101", system_id="x", space_units={"p1": {"fighter": 1}})}
    )
    cargo = [movement.CargoPickup("fighter", 1, "space", "101")]
    # Bez trasy pickup z innego systemu niż start jest zabroniony.
    with pytest.raises(ValueError, match="not on the route"):
        movement.move_fleet(state, _grid(), registry, "202", {"carrier": 1}, cargo, "p1")
    # Trasa przez 102 nie mija 101.
    with pytest.raises(ValueError, match="not on the route"):
        movement.move_fleet(
            state, _grid(), registry, "202", {"carrier": 1}, cargo, "p1",
            route=["202", "102", "000"],
        )


def test_pickup_blocked_by_own_command_token(registry: StaticDataRegistry) -> None:
    state = _carrier_at_202(
        **{
            "101": SystemState(
                position="101",
                system_id="x",
                space_units={"p1": {"fighter": 1}},
                command_tokens=["p1"],
            )
        }
    )
    cargo = [movement.CargoPickup("fighter", 1, "space", "101")]
    with pytest.raises(ValueError, match="command token"):
        movement.move_fleet(
            state, _grid(), registry, "202", {"carrier": 1}, cargo, "p1",
            route=["202", "101", "000"],
        )
    # Raport trasy pomija taki system.
    assert movement.route_cargo(state, registry, ["202", "101", "000"], "p1") == []


def test_route_report_ships_cargo_and_waypoints(registry: StaticDataRegistry) -> None:
    state = _carrier_at_202(
        **{
            "101": SystemState(
                position="101", system_id="x", space_units={"p1": {"fighter": 2}}
            )
        }
    )
    report = movement_route.route_report(state, _grid(), registry, "202", ["101"], "p1")
    assert report.route == ["202", "101", "000"]
    assert report.reason == ""
    assert {"101", "102"} <= set(report.waypoints)
    assert report.alternatives[0] == ["202", "101", "000"]
    (ship,) = report.ships
    assert ship.base_type == "carrier" and ship.reachable and ship.capacity > 0
    assert [(c.position, c.base_type, c.count) for c in report.cargo] == [("101", "fighter", 2)]


def test_route_report_marks_ship_out_of_range(registry: StaticDataRegistry) -> None:
    state = _carrier_at_202()
    report = movement_route.route_report(
        state, _grid(), registry, "202", ["201"], "p1"
    )
    assert report.route == ["202", "201", "101", "000"]
    assert not report.ships[0].reachable
    assert "Range too short" in report.ships[0].reason


def test_route_report_unreachable_waypoints_keep_alternatives(
    registry: StaticDataRegistry,
) -> None:
    state = _carrier_at_202(
        **{"101": SystemState(position="101", system_id="x", space_units={"p2": {"cruiser": 1}})}
    )
    report = movement_route.route_report(state, _grid(), registry, "202", ["101"], "p1")
    assert report.route is None and "waypoints" in report.reason
    assert report.alternatives and report.alternatives[0] == ["202", "102", "000"]


def test_move_route_endpoint_and_move_with_route(registry: StaticDataRegistry) -> None:
    from fastapi.testclient import TestClient

    from src.api.app import create_app
    from src.core.event_store import EventStore

    state = _state(
        {
            "101": SystemState(
                position="101", system_id="x", space_units={"p1": {"carrier": 1, "fighter": 2}}
            )
        }
    )
    state.players["p1"].faction = "sol"
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    view = client.get("/tactical/move-route", params={"faction": "sol", "from_position": "101"})
    assert view.status_code == 200
    body = view.json()
    assert body["route"] == ["101", "000"] and body["reason"] == ""
    assert [s["baseType"] for s in body["ships"]] == ["carrier"]
    carrier = body["ships"][0]
    assert carrier["alone"] is True and carrier["withShips"] == [] and carrier["bonusMax"] == 1
    assert body["bonuses"] == []
    assert [(c["position"], c["baseType"], c["count"]) for c in body["cargo"]] == [
        ("101", "fighter", 2)
    ]

    moved = client.post(
        "/tactical/move",
        json={
            "faction": "sol",
            "fromPosition": "101",
            "ships": [{"baseType": "carrier", "count": 1}],
            "cargo": [{"baseType": "fighter", "count": 2, "fromPosition": "101"}],
            "route": ["101", "000"],
        },
    )
    assert moved.status_code == 200

    # Trasa nie kończąca się w aktywnym systemie jest odrzucana jako 422 z powodem.
    bad = client.post(
        "/tactical/move",
        json={
            "faction": "sol",
            "fromPosition": "101",
            "ships": [{"baseType": "carrier", "count": 1}],
            "route": ["101", "102"],
        },
    )
    assert bad.status_code == 422


# --- Gravity rift (R_gravity_rift) i pickup w systemie docelowym ---

_RIFT_ROUTE = ["202", "201", "101", "000"]  # 3 skoki; Carrier II ma ruch 2, szczelina w 201 daje +1


def _rift_state(**extra: SystemState) -> GameState:
    return _carrier_at_202(**extra)


def _outcomes(
    registry: StaticDataRegistry, state: GameState, cargo: list[movement.CargoPickup] | None = None
) -> list[GameState]:
    """Ruch przez szczelinę dla wielu ziaren - część ruchów przeżywa, część traci statek."""
    results = []
    for seed in range(1, 41):
        seeded = state.clone()
        seeded.rng_seed = seed
        results.append(
            movement.move_fleet(
                seeded, _grid({"201": {"GRAVITY_RIFT"}}), registry, "202", {"carrier": 1},
                cargo or [], "p1", route=_RIFT_ROUTE,
            )
        )
    return results


def test_rift_adds_one_to_move_value_only_when_leaving_or_passing(
    registry: StaticDataRegistry,
) -> None:
    state = _rift_state()
    with_rift = _grid({"201": {"GRAVITY_RIFT"}})
    ok, reason = movement.can_move(
        state, with_rift, registry, "202", "carrier", "p1", route=_RIFT_ROUTE
    )
    assert ok, reason
    ok, _ = movement.can_move(state, _grid(), registry, "202", "carrier", "p1", route=_RIFT_ROUTE)
    assert not ok
    # Szczelina w systemie aktywnym (wejście do niej) nie daje bonusu.
    ok, _ = movement.can_move(
        state, _grid({"000": {"GRAVITY_RIFT"}}), registry, "202", "carrier", "p1", route=_RIFT_ROUTE
    )
    assert not ok


def test_rift_start_system_counts_as_leaving_a_rift(registry: StaticDataRegistry) -> None:
    grid = _grid({"202": {"GRAVITY_RIFT"}})
    assert movement.rift_nodes(_rift_state(), grid, _RIFT_ROUTE, "p1") == ["202"]
    ok, reason = movement.can_move(
        _rift_state(), grid, registry, "202", "carrier", "p1", route=_RIFT_ROUTE
    )
    assert ok, reason


def test_rift_removes_ship_on_one_to_three(registry: StaticDataRegistry) -> None:
    outcomes = _outcomes(registry, _rift_state())
    arrived = [o for o in outcomes if o.systems["000"].space_units.get("p1", {}).get("carrier")]
    removed = [o for o in outcomes if o not in arrived]
    assert arrived and removed  # d10: 1–3 usuwa, 4+ przepuszcza
    for o in outcomes:
        assert o.table_roll is not None
        (die,) = o.table_roll["dice"]
        assert o.table_roll["kind"] == "gravity_rift"
        assert (die <= 3) == (o in removed)
        # Statek usunięty nie zostaje w źródle (wraca do rezerwy).
        assert "carrier" not in o.systems["202"].space_units.get("p1", {})
        # The move record names the rift each loss happened in (replay: swallowed there).
        assert o.last_move is not None
        expected = [("carrier", 1, "201")] if o in removed else []
        assert [(x.base_type, x.count, x.at) for x in o.last_move.lost] == expected


def test_no_rift_roll_for_normal_route(registry: StaticDataRegistry) -> None:
    moved = movement.move_fleet(
        _carrier_at_202(), _grid(), registry, "202", {"carrier": 1}, [], "p1",
        route=["202", "101", "000"],
    )
    assert moved.table_roll is None or moved.table_roll.get("kind") != "gravity_rift"


def test_rift_removal_takes_loaded_cargo_but_leaves_later_cargo(
    registry: StaticDataRegistry,
) -> None:
    state = _rift_state(
        **{
            "202": SystemState(
                position="202",
                system_id="x",
                space_units={"p1": {"carrier": 1, "fighter": 2}},
            ),
            "101": SystemState(
                position="101", system_id="x", planet_units={"pl": {"p1": {"infantry": 2}}}
            ),
        }
    )
    cargo = [
        movement.CargoPickup("fighter", 2, "space", "202"),
        movement.CargoPickup("infantry", 2, "pl", "101"),
    ]
    outcomes = _outcomes(registry, state, cargo)
    lost = [o for o in outcomes if not o.systems["000"].space_units.get("p1", {}).get("carrier")]
    assert lost
    for o in lost:
        # Załadowane przed szczeliną myśliwce znikają razem ze statkiem...
        assert "fighter" not in o.systems["000"].space_units.get("p1", {})
        assert "fighter" not in o.systems["202"].space_units.get("p1", {})
        # ...a piechota z dalszego systemu zostaje na planecie (nie miał jej kto zabrać).
        assert o.systems["101"].planet_units["pl"]["p1"]["infantry"] == 2
        assert "infantry" not in o.systems["000"].space_units.get("p1", {})
        # The fighters went down with the carrier in the rift.
        assert o.last_move is not None
        assert [(x.base_type, x.count, x.at) for x in o.last_move.lost] == [
            ("carrier", 1, "201"),
            ("fighter", 2, "201"),
        ]


def test_pickup_from_planet_of_the_active_system(registry: StaticDataRegistry) -> None:
    state = _state(
        {
            "101": SystemState(position="101", system_id="x", space_units={"p1": {"carrier": 1}}),
            "000": SystemState(
                position="000", system_id="x", planet_units={"pl": {"p1": {"infantry": 3}}}
            ),
        }
    )
    state.players["p1"].technologies = ["cv2"]
    grid = _grid()
    route = ["101", "000"]
    offered = movement.route_cargo(state, registry, route, "p1")
    assert [(c.position, c.zone, c.count) for c in offered] == [("000", "pl", 3)]
    moved = movement.move_fleet(
        state, grid, registry, "101", {"carrier": 1},
        [movement.CargoPickup("infantry", 2, "pl", "000")], "p1", route=route,
    )
    assert moved.systems["000"].space_units["p1"]["infantry"] == 2
    assert moved.systems["000"].planet_units["pl"]["p1"]["infantry"] == 1
    # Jednostki z przestrzeni aktywnego systemu już tam są - nie ma czego "zabierać".
    with pytest.raises(ValueError, match="already there"):
        movement.move_fleet(
            state, grid, registry, "101", {"carrier": 1},
            [movement.CargoPickup("infantry", 1, "space", "000")], "p1", route=route,
        )


def test_route_report_lists_rift_nodes(registry: StaticDataRegistry) -> None:
    report = movement_route.route_report(
        _carrier_at_202(), _grid({"201": {"GRAVITY_RIFT"}}), registry, "202", ["201"], "p1"
    )
    assert report.route == _RIFT_ROUTE and report.rift_nodes == ["201"]
    assert report.ships[0].reachable  # dzięki +1 za szczelinę


def _fighters_at(position: str) -> GameState:
    """Carrier I (ruch 1, capacity 4) + 6× Fighter II (ruch 2) w ``position``."""
    state = _state(
        {
            position: SystemState(
                position=position, system_id="x",
                space_units={"p1": {"carrier": 1, "fighter": 6}},
            )
        }
    )
    state.players["p1"].technologies = ["ff2"]
    return state


def test_fighter_ii_nie_leci_jednoczesnie_sam_i_jako_ladunek(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _fighters_at("101")
    with pytest.raises(ValueError, match="Not enough fighter"):
        movement.move_fleet(
            state, grid, registry, "101", {"carrier": 1, "fighter": 6},
            [movement.CargoPickup(base_type="fighter", count=4)], "p1",
        )
    moved = movement.move_fleet(
        state, grid, registry, "101", {"carrier": 1, "fighter": 2},
        [movement.CargoPickup(base_type="fighter", count=4)], "p1",
    )
    assert moved.systems["000"].space_units["p1"] == {"carrier": 1, "fighter": 6}


def test_fighter_ii_w_oknie_trasy_sam_albo_ladunek(registry: StaticDataRegistry) -> None:
    grid = _grid()
    # Dolatują same, ale wolno je też załadować: są na liście statków I ładunku ze startu
    # (lecące same liczą się do fleet pool, przewożone - nie).
    near = movement_route.route_report(_fighters_at("101"), grid, registry, "101", [], "p1")
    assert {s.base_type for s in near.ships} == {"carrier", "fighter"}
    assert [(c.position, c.zone, c.count) for c in near.cargo if c.base_type == "fighter"] == [
        ("101", "space", 6)
    ]
    # 2 skoki: Fighter II dolatuje sam, carrier I nie.
    far = movement_route.route_report(_fighters_at("201"), grid, registry, "201", [], "p1")
    fighter = next(s for s in far.ships if s.base_type == "fighter")
    assert fighter.reachable


# --- last_move record + Activity route/cargo facts (physical flight replay) ---


def test_move_records_route_hops_anomalies_and_cargo(registry: StaticDataRegistry) -> None:
    from src.core.activity import derive_activity

    state = _state(
        {
            "202": SystemState(
                position="202", system_id="x",
                space_units={"p1": {"carrier": 1, "infantry": 2}},
            )
        }
    )
    grid = _grid({"000": {"NEBULA"}})
    moved = movement.move_fleet(
        state, grid, registry, "202", {"carrier": 1},
        [movement.CargoPickup(base_type="infantry", count=2)], "p1",
        route=["202", "101", "000"],
    )
    record = moved.last_move
    assert record is not None
    assert record.route == ["202", "101", "000"]
    assert record.hops == ["lane", "lane"]
    assert record.anomalies == {"000": ["NEBULA"]}
    assert record.ships == {"carrier": 1}
    assert [(c.base_type, c.count, c.from_zone, c.from_position) for c in record.cargo] == [
        ("infantry", 2, "space", "202")
    ]

    entry = derive_activity("tactical:move:202", state, moved)
    assert entry is not None
    route_fact = next(f for f in entry.facts if f.type == "move_route")
    assert route_fact.route == ["202", "101", "000"]
    assert route_fact.hops == ["lane", "lane"]
    assert route_fact.anomalies == {"000": ["NEBULA"]}
    carried = [(f.value, f.delta, f.detail) for f in entry.facts if f.type == "carried"]
    assert carried == [("infantry", 2, "space")]


def test_move_record_marks_wormhole_hop(registry: StaticDataRegistry) -> None:
    grid = HexGrid()
    grid.place_system("000", "20", wormholes=["ALPHA"])
    grid.place_system("203", "20", wormholes=["ALPHA"])
    grid.build_edges()
    state = _state(
        {
            "203": SystemState(
                position="203", system_id="x", space_units={"p1": {"carrier": 1}}
            )
        }
    )
    moved = movement.move_fleet(state, grid, registry, "203", {"carrier": 1}, [], "p1")
    assert moved.last_move is not None
    assert moved.last_move.route == ["203", "000"]
    assert moved.last_move.hops == ["wormhole"]


def test_last_move_cleared_when_tactical_action_ends() -> None:
    from src.core import tactical

    state = _state({})
    state.last_move = movement.build_move_record(_grid(), ["202", "101", "000"], "p1", {}, [])
    assert tactical.end_tactical_action(state).last_move is None


def test_route_capacity_counts_the_bonus_the_move_counts() -> None:
    """T-0879: the preview's ``capacity`` is what ``move_fleet`` accepts, also with a
    ``capacity.bonus`` hook on (PAX Magmus, C_leaders/magmus/3: +1 per own war sun)."""
    from src.core import leaders, rules_hooks, variants
    from src.core.hooks.factions import muaat  # noqa: F401 - registers the commander

    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)

    def board(commander: bool) -> GameState:
        state = _state(
            {
                "101": SystemState(
                    position="101", system_id="20",
                    space_units={"p1": {"warsun": 1, "fighter": 9}},
                ),
                "000": SystemState(position="000", system_id="20"),
            }
        )
        me = state.players["p1"]
        me.faction = "muaat"
        me.technologies = ["ws"]
        me.fleet_cc = 5
        if commander:
            me.leader_states = {"muaatcommander": leaders.UNLOCKED}
        return state

    def shown(state: GameState) -> int:
        report = movement_route.route_report(state, _grid(), registry, "101", [], "p1")
        return next(s for s in report.ships if s.base_type == "warsun").capacity

    state = board(commander=True)
    capacity = shown(state)
    assert capacity == shown(board(commander=False)) + 1

    def fly(fighters: int) -> GameState:
        return movement.move_fleet(
            state, _grid(), registry, "101", {"warsun": 1}, {"fighter": fighters}, "p1"
        )

    assert fly(capacity).systems["000"].space_units["p1"]["fighter"] == capacity
    with pytest.raises(ValueError, match="(?i)capacity"):
        fly(capacity + 1)
