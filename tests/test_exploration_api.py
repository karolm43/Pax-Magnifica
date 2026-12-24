"""Testy API eksploracji (RULES.md 46): okno po Establish Control, wybór planety, karta."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import invasion
from src.core.event_store import EventStore
from src.core.game_state import GameState, ProductionGrant, SystemState
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling
from tests.setup_helpers import enter_client
from tests.test_exploration import (
    _CULT,
    _IND,
    _choice_card_id,
    _dmz_over_capacity,
    _grid,
    _state,
)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _client(registry: StaticDataRegistry, state: GameState) -> TestClient:
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    return enter_client(app)


def _established(registry: StaticDataRegistry) -> GameState:
    grid = _grid()
    # Choice cards on both deck tops (T-0906): the endpoint flow below clicks through
    # draw/resolve, so the cards must stay revealed instead of self-resolving.
    seeded = _state({"infantry": 2})
    seeded.decks.exploration_deck["cultural"] = [_choice_card_id(registry, "cultural")]
    seeded.decks.exploration_deck["industrial"] = [_choice_card_id(registry, "industrial")]
    state = invasion.begin_invasion(seeded, grid, registry)
    state = invasion.commit_ground_forces(
        state, registry, {_CULT: {"infantry": 1}, _IND: {"infantry": 1}}
    )
    return invasion.advance(state, grid, registry)


def _body(option: dict[str, Any]) -> dict[str, Any]:
    params = option["params"]
    return {"option": option["id"], "param": params[0]["id"] if params else None}


def test_inactive_view(registry: StaticDataRegistry) -> None:
    client = _client(registry, _state())
    assert client.get("/exploration").json()["active"] is False


def test_full_flow_through_endpoints(registry: StaticDataRegistry) -> None:
    client = _client(registry, _established(registry))
    view: dict[str, Any] = client.get("/exploration").json()
    assert view["active"] is True and view["current"] is None and view["done"] is False
    assert {q["planet"]: q["traits"] for q in view["queue"]} == {
        _CULT: ["cultural"],
        _IND: ["industrial"],
    }
    # Sygnał w web-data dla okna na froncie.
    web = client.get("/api/public/game/g/web-data").json()
    assert web["gameState"]["activeExploration"] == {"system": "000"}

    # Zamknięcie inwazji jest zablokowane, dopóki trwa eksploracja.
    assert client.post("/tactical/invasion/next").status_code == 422
    assert client.post("/exploration/draw", json={"planet": "mr"}).status_code == 422

    assert client.post("/exploration/draw", json={"planet": _IND}).status_code == 200
    view = client.get("/exploration").json()
    current = view["current"]
    assert current["planet"] == _IND and current["card"]["deck"] == "industrial"
    assert current["card"]["name"] and current["card"]["text"]
    assert client.post("/exploration/finish").status_code == 422

    option = next(o for o in current["options"] if o["enabled"])
    body = _body(option)
    assert client.post("/exploration/resolve", json=body).status_code == 200

    # Druga (ostatnia) planeta ujawnia kartę sama.
    view = client.get("/exploration").json()
    assert view["current"]["planet"] == _CULT and len(view["log"]) == 1
    option = next(o for o in view["current"]["options"] if o["enabled"])
    body = _body(option)
    assert client.post("/exploration/resolve", json=body).status_code == 200

    view = client.get("/exploration").json()
    # T-0906: resolving the last card finishes the exploration itself - no finish click.
    assert view["active"] is False
    assert client.post("/tactical/invasion/next").status_code == 200


def test_dmz_capacity_window_then_the_next_planet(registry: StaticDataRegistry) -> None:
    """T-0906 attempt 3 (point 4): the Demilitarized Zone sends too many units to orbit, the
    owner removes one through ``/tactical/capacity/resolve``, and the second planet is explored
    without another click. The Activity feed names the card that this step revealed."""
    client = _client(registry, _dmz_over_capacity(registry))
    assert client.post("/exploration/draw", json={"planet": _CULT}).status_code == 200
    window = client.get("/tactical/capacity").json()
    assert window["active"] is True
    view = client.get("/exploration").json()
    assert view["current"] is None and [q["planet"] for q in view["queue"]] == [_IND]

    resolved = client.post("/tactical/capacity/resolve", json={
        "faction": "p1", "remove": [{"baseType": "fighter", "count": 1}],
    })
    assert resolved.status_code == 200, resolved.text
    assert client.get("/tactical/capacity").json()["active"] is False
    view = client.get("/exploration").json()
    assert view["queue"] == [] and view["current"]["planet"] == _IND
    entry = client.get("/history/activity").json()["entries"][-1]["activity"]
    assert [
        (f["value"], f["planet"]) for f in entry["facts"] if f["type"] == "card_revealed"
    ] == [(_choice_card_id(registry, "industrial"), _IND)]


@ruling("R_attach/rules-reference/3")
def test_attachment_appears_as_token_entity_in_web_data(registry: StaticDataRegistry) -> None:
    state = _state()
    client = _client(registry, state)
    tiles = client.get("/api/public/game/g/web-data").json()["tileUnitData"]
    planet = next(p for t in tiles.values() for p in t["planets"])
    state.planet_attachments = {planet: ["ds"]}  # Dyson Sphere
    tiles = _client(registry, state).get("/api/public/game/g/web-data").json()["tileUnitData"]
    entities = next(t["planets"][planet] for t in tiles.values() if planet in t["planets"])[
        "entities"
    ]
    assert {"entityId": "dysonsphere", "entityType": "attachment", "count": 1} in entities[
        "neutral"
    ]


def test_gamma_token_reaches_web_data_and_grid(registry: StaticDataRegistry) -> None:
    probe = _client(registry, _state()).get("/api/public/game/g/web-data").json()
    pairs = [p.split(":") for p in probe["tilePositions"]]
    (pos_a, sys_a), (pos_b, sys_b) = pairs[0], pairs[-1]
    state = _state()
    state.systems = {
        pos_a: SystemState(position=pos_a, system_id=sys_a, wormhole_tokens=["GAMMA"]),
        pos_b: SystemState(position=pos_b, system_id=sys_b, wormhole_tokens=["GAMMA"]),
    }
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    client = enter_client(app)
    tiles = client.get("/api/public/game/g/web-data").json()["tileUnitData"]
    token = {"entityId": "gamma", "entityType": "token", "count": 1}
    assert token in tiles[pos_a]["space"]["neutral"]
    assert app.state.ctx.current_grid.are_adjacent(pos_a, pos_b)


def test_production_view_in_grant_mode(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems["000"].planet_owners[_CULT] = "p1"
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", units=1, influence_as_resources=True, source="Freelancers"
    )
    client = _client(registry, state)
    view = client.get("/tactical/production/view").json()
    assert view["grant"] == {
        "source": "Freelancers",
        "units": 1,
        "influenceAsResources": True,
        "maxCost": None,
        "shipsOnly": False,
        "allowedTypes": [],
        "costMultiplier": 1.0,
        "costOverride": None,
        "typeLimits": {},
        "maxUnitCost": None,
    }
    assert view["remaining"] == 1 and view["limit"] == 1
    planet = next(p for p in view["planets"] if p["planet"] == _CULT)
    assert planet["payValue"] == max(planet["resources"], planet["influence"])
    assert client.post("/tactical/production/skip-grant").status_code == 200
    assert client.get("/tactical/production/view").json()["grant"] is None
    assert client.post("/tactical/production/skip-grant").status_code == 422


def test_relic_fragments_reach_player_data(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].relic_fragments = ["crf1", "crf2", "hrf1"]
    data = _client(registry, state).get("/api/public/game/g/web-data").json()
    mine = next(p for p in data["playerData"] if p.get("fragments"))
    assert mine["fragments"] == ["crf1", "crf2", "hrf1"]
    assert [f["id"] for f in mine["relicFragmentCards"]] == ["crf1", "crf2", "hrf1"]
