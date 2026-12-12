"""Legendary planet offers through the real API (T-0361).

One scenario per Flight Academy planet whose ability is a player offer: Illusion and
Phantasm ("You may exhaust this card at the end of your turn to place up to 2 fighters
from your reinforcements in any system that contains 1 or more of your ships",
``assets/planets``; RULES.md 60). The planet token is handed to ``me`` by God-Mode (the
same ``controlled_planets`` + ``planet_owners`` state a frontier token would leave), my
carrier sits in a plain system, and ending the turn must pop the offer through
``/offers``; accepting it exhausts the legendary ability card and places the fighters.
"""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _fighter_activity_facts(flow: Flow) -> list[Json]:
    entries = flow.client.get("/history/activity").json()["entries"]
    return [
        fact
        for entry in entries
        for fact in entry["activity"]["facts"]
        if fact["type"] == "units" and fact["value"] == "fighter" and fact["delta"] == 2
    ]


def _flight_academy_flow(registry: StaticDataRegistry, planet_id: str) -> None:
    """End the turn controlling ``planet_id``: the offer pops up, fighters land, card exhausts."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        fleet_position, _ = flow.plain_pair()

        def setup(state: Json) -> None:
            player = state["players"][flow.me]
            if planet_id not in player["controlled_planets"]:
                player["controlled_planets"].append(planet_id)
            player["exhausted_legendaries"] = [
                held for held in player.get("exhausted_legendaries", []) if held != planet_id
            ]
            system = state["systems"][fleet_position]
            system["planet_owners"][planet_id] = flow.me
            if "added_planets" in system and planet_id not in system["added_planets"]:
                system["added_planets"].append(planet_id)
            system["space_units"] = {flow.me: {"carrier": 1}}

        flow.edit(setup)
        assert _fighter_activity_facts(flow) == []

        flow.activate(fleet_position)
        flow.decline_all()
        flow.end_turn()

        assert flow.has_offer("Flight Academy", flow.me)
        offer = flow.offer("Flight Academy", flow.me)
        assert offer["source"] == f"planets:{planet_id}", offer
        assert offer["player_id"] == flow.me
        inputs = {item["key"]: item for item in offer["inputs"]}
        assert list(inputs) == ["position", "count"]
        assert fleet_position in {
            option["value"] for option in inputs["position"]["options"]
        }
        assert inputs["count"]["max"] == 2

        flow.accept("Flight Academy", {"position": fleet_position, "count": 2})

        state = flow.state()
        assert state["systems"][fleet_position]["space_units"][flow.me] == {
            "carrier": 1,
            "fighter": 2,
        }
        assert planet_id in state["players"][flow.me]["exhausted_legendaries"]
        facts = _fighter_activity_facts(flow)
        assert facts and all(fact["player_id"] == flow.me for fact in facts)
    finally:
        flow.close()


@covers("planets:illusion")
def test_illusion_flight_academy_places_fighters_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Illusion: exhaust at end of turn to place 2 fighters with my fleet."""
    _flight_academy_flow(registry, "illusion")


@covers("planets:phantasm")
def test_phantasm_flight_academy_places_fighters_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Phantasm: exhaust at end of turn to place 2 fighters with my fleet."""
    _flight_academy_flow(registry, "phantasm")
