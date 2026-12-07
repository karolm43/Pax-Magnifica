"""PAX relic units through the real API (T-0176, R67 §67.8 points 3/4/6).

Two scenarios a player can drive in the client: Tyrant's Lament DEPLOY at the end of a turn, and
an opponent's action card aimed at the Plenary Orbital's planet being rejected by the server while
the owner's own card on that planet resolves. The immunity itself is unit-tested in
``tests/test_pax_relic_immunity.py``; this file proves the offer and the 422 path.
"""

from __future__ import annotations

import pytest

from src.core import variants
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow

TYRANT = "tyrantslament"
ORBITAL = "plenaryorbital"
TYRANT_RELIC = "absol_tyrantslament"
ORBITAL_RELIC = "absol_plenaryorbital"


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _give_relic(flow: Flow, relic: str) -> None:
    flow.player(lambda player: player["relics"].append(relic))


def _give_card(flow: Flow, pid: str, card: str) -> None:
    flow.player(
        lambda player: player["private"]["action_cards"].append(card), pid=pid
    )


def test_tyrant_lament_deploys_at_the_end_of_a_turn(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        flow.space(home, flow.me, {"cruiser": 1})
        _give_relic(flow, TYRANT_RELIC)
        flow.pass_and_end(flow.me)
        assert flow.has_offer("Tyrant's Lament", flow.me), flow.offers()
        flow.accept("Tyrant's Lament", {"position": home})
        units = flow.state()["systems"][home]["space_units"][flow.me]
        assert units.get(TYRANT) == 1
    finally:
        flow.close()


def test_opponent_meltdown_on_the_plenary_planet_is_rejected(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        planet = str(flow.planets(home)[0])
        _give_relic(flow, ORBITAL_RELIC)
        flow.ground(home, planet, flow.me, {ORBITAL: 1})
        _give_card(flow, flow.other, "meltdown")
        flow.edit(active=flow.other)
        response = flow.post("/action-card/play", {
            "player_id": flow.other,
            "card_id": "meltdown",
            "actor_id": flow.other,
            "params": {"planet": planet, "owner": flow.me},
        }, ok=False)
        assert response.status_code == 422, response.text
        assert (
            flow.state()["systems"][home]["planet_units"][planet][flow.me].get(ORBITAL) == 1
        )
    finally:
        flow.close()


def test_owner_cripple_defenses_on_the_plenary_planet_resolves(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        planet = str(flow.planets(home)[0])
        _give_relic(flow, ORBITAL_RELIC)
        flow.ground(home, planet, flow.me, {ORBITAL: 1, "pds": 1})
        _give_card(flow, flow.me, "cripple")
        flow.edit(active=flow.me)
        flow.post("/action-card/play", {
            "player_id": flow.me,
            "card_id": "cripple",
            "actor_id": flow.me,
            "params": {"planet": planet},
        })
        units = flow.state()["systems"][home]["planet_units"][planet][flow.me]
        assert units.get("pds", 0) == 0
        assert units.get(ORBITAL) == 1
    finally:
        flow.close()
