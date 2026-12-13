"""Testy API fazy statusu: cele w web-data, endpointy /status/*, krok 8 przez /phase/next."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core.event_store import EventStore
from src.core.registry import StaticDataRegistry
from tests.setup_helpers import ApiClientFactory, finish_setup


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture
def clock() -> list[float]:
    """Server clock of ``client``: a pause ends by this clock, not by the client (54.11)."""
    return [1_000_000.0]


@pytest.fixture
def client(
    api_client: ApiClientFactory, registry: StaticDataRegistry, clock: list[float]
) -> TestClient:
    return api_client(
        create_app(registry=registry, store=EventStore(":memory:"), now=lambda: clock[0])
    )


def _pass_pauses(client: TestClient, clock: list[float]) -> None:
    """Let every open protective pause elapse.

    T-0307: the last status step opens the strategy-card-return pause (and the next phase its
    start pause), so the automatic advance runs only after those windows are over.
    """
    pause = client.get("/state").json()["state"].get("reaction_pause")
    while pause:
        clock[0] += float(pause["seconds"]) + 1
        released = client.post(
            "/reaction-pause/release", json={"actor_id": "p1", "key": pause.get("key")}
        )
        assert released.status_code == 200, released.text
        assert released.json()["released"] is True  # T-0449
        pause = client.get("/state").json()["state"].get("reaction_pause")


def _web(client: TestClient) -> dict[str, Any]:
    return client.get("/api/public/game/g/web-data").json()  # type: ignore[no-any-return]


def _new_game_in_status(client: TestClient) -> None:
    """Nowa gra 3-osobowa; God-Mode ustawia karty strategii i wchodzi w STATUS."""
    resp = client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "sol"},
                {"faction_id": "hacan"},
                {"faction_id": "arborec"},
            ]
        },
    )
    finish_setup(client)
    assert resp.status_code == 200
    cards = {"p1": [1, 4], "p2": [2, 5], "p3": [3, 6]}
    state = client.get("/state").json()["state"]
    patched = {
        pid: {**state["players"][pid], "strategy_cards": c}
        for pid, c in cards.items()
    }
    client.post("/god-mode/patch", json={"phase": "ACTION", "players": patched})
    # Wejście w STATUS ścieżką silnika (inicjuje kroki) z pominięciem pasów fazy akcji.
    assert client.post("/phase/skip").status_code == 200
    assert client.get("/state").json()["state"]["phase"] == "STATUS"
    _resolve_offers(client)


def _resolve_offers(client: TestClient) -> None:
    """Decyzje ze startu statusu (p3 = Arborec: Mitosis, RULES.md 62.5) - pierwsza opcja."""
    for pid in ("p1", "p2", "p3"):
        for offer in client.get("/offers", params={"player_id": pid}).json()["offers"]:
            params = {
                item["key"]: item["options"][0]["value"]
                for item in offer.get("inputs", [])
                if item.get("kind") == "choice" and item.get("options")
            }
            resp = client.post(
                "/offers/accept", json={"actor_id": pid, "offer_id": offer["id"], "params": params}
            )
            assert resp.status_code == 200, resp.text


def test_new_game_exposes_objectives_in_web_data(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]},
    )
    finish_setup(client)
    data = _web(client)
    objectives = data["objectives"]
    revealed1 = [o for o in objectives["stage1Objectives"] if o["revealed"]]
    hidden1 = [o for o in objectives["stage1Objectives"] if not o["revealed"]]
    assert len(revealed1) == 2 and len(hidden1) == 3
    assert len(objectives["stage2Objectives"]) == 5
    assert all(not o["revealed"] and o["name"] == "UNREVEALED"
               for o in objectives["stage2Objectives"])
    # Zakryte cele nie zdradzają identyfikatora karty.
    assert all(o["key"].startswith("UNREVEALED_") for o in hidden1)
    assert all(o["pointValue"] == 1 for o in revealed1)
    assert data["cardPool"]["actionCardDeckSize"] > 0
    assert set(data["scoreBreakdowns"]) == {p["faction"] for p in data["playerData"]}


def test_status_flow_via_endpoints(client: TestClient, clock: list[float]) -> None:
    _new_game_in_status(client)
    game_state = _web(client)["gameState"]
    assert game_state["status"]["step"] == "SCORE_OBJECTIVES"
    assert game_state["canAdvancePhase"] is False
    # Cele są losowane bez ziarna, a część (np. Lead, cele ręczne) bywa spełniona od startu —
    # sprawdzamy więc tylko, że „można zdobyć" to podzbiór odkrytych celów. Konkretne
    # wymagania testuje niżej deterministyczny zestaw celów (God-Mode).
    revealed_now = client.get("/state").json()["state"]["objectives"]["revealed"]
    assert set(game_state["status"]["scoreablePublic"]["p1"]) <= set(revealed_now)
    assert len(game_state["status"]["publicOptions"]["p1"]) == 2
    # Ustawiamy deterministyczne cele (God-Mode): Trade Routes (5 TG) i Lead (3 żetony).
    raw = client.get("/state").json()["state"]
    objectives = {**raw["objectives"], "revealed": ["trade_routes", "lead"]}
    p1 = {**raw["players"]["p1"], "trade_goods": 5}
    client.post("/god-mode/patch", json={
        "objectives": objectives, "players": {**raw["players"], "p1": p1},
    })
    scoreable = _web(client)["gameState"]["status"]["scoreablePublic"]["p1"]
    assert scoreable == ["trade_routes", "lead"]
    # Niespełnione wymagania → 422 (p2 nie ma 5 TG), choć to nie jego kolej: tura liczona pierwsza.
    assert client.post(
        "/status/score",
        json={"player_id": "p1", "kind": "public", "objective_id": "nonexistent"},
    ).status_code == 422

    # Punktowanie: tylko gracz, którego kolej; limit 1 cel publiczny.
    assert client.post(
        "/status/score",
        json={"player_id": "p2", "kind": "public", "objective_id": scoreable[0]},
    ).status_code == 422
    ok = client.post(
        "/status/score",
        json={"player_id": "p1", "kind": "public", "objective_id": scoreable[0]},
    )
    assert ok.status_code == 200
    assert client.post(
        "/status/score",
        json={"player_id": "p1", "kind": "public", "objective_id": scoreable[1]},
    ).status_code == 422
    data = _web(client)
    p1 = next(p for p in data["playerData"] if p["discordId"] == "p1")
    assert p1["totalVps"] == 1
    scored = next(o for o in data["objectives"]["stage1Objectives"] if o["key"] == scoreable[0])
    assert scored["scoredFactions"] == [p1["faction"]]
    entries = data["scoreBreakdowns"][p1["faction"]]["entries"]
    assert any(e["type"] == "PO_1" and e["state"] == "SCORED" for e in entries)

    for pid in ("p1", "p2", "p3"):
        assert client.post("/status/finish-scoring", json={"player_id": pid}).status_code == 200
    status = _web(client)["gameState"]["status"]
    assert status["step"] == "REDISTRIBUTE"
    # p1 = Sol: Versatile daje 1 żeton więcej (RULES.md 62.4).
    assert status["unassignedCc"] == {"p1": 3, "p2": 2, "p3": 2}

    # Zła suma → 422; poprawna dla każdego → COMPLETE i dostępny Next phase.
    assert client.post(
        "/status/redistribute",
        json={"player_id": "p1", "tactical": 1, "fleet": 1, "strategic": 1},
    ).status_code == 422
    speaker = client.get("/state").json()["state"]["speaker_id"]
    assert client.post("/phase/next", json={"player_id": speaker}).status_code == 422
    for pid in ("p1", "p2", "p3"):
        resp = client.post(
            "/status/redistribute",
            # p1 = Sol: Versatile - o 1 żeton więcej do rozdzielenia (RULES.md 62.4).
            json={"player_id": pid, "tactical": 4, "fleet": 3,
                  "strategic": 4 if pid == "p1" else 3},
        )
        assert resp.status_code == 200
    _pass_pauses(client, clock)  # T-0307: the strategy-return pause comes first
    # T-0276: the phase advances by itself once the last step is done - no speaker click.
    state = client.get("/state").json()["state"]
    assert state["phase"] == "STRATEGY" and state["round_number"] == 2
    assert state["status"] is None
    assert client.post("/phase/next", json={"player_id": speaker}).status_code == 422


def test_status_goes_to_agenda_when_custodians_removed(
    client: TestClient, clock: list[float]
) -> None:
    _new_game_in_status(client)
    client.post("/god-mode/patch", json={"custodians_removed": True})
    for pid in ("p1", "p2", "p3"):
        client.post("/status/finish-scoring", json={"player_id": pid})
    for pid in ("p1", "p2", "p3"):
        client.post(
            "/status/redistribute",
            # p1 = Sol: Versatile - o 1 żeton więcej do rozdzielenia (RULES.md 62.4).
            json={"player_id": pid, "tactical": 4, "fleet": 3,
                  "strategic": 4 if pid == "p1" else 3},
        )
    _pass_pauses(client, clock)  # T-0307: the return and agenda-start pauses come first
    state = client.get("/state").json()["state"]
    # T-0276: the status phase ends by itself after the last redistribute - the agenda phase
    # follows in the same round, before any speaker click.
    assert state["phase"] == "AGENDA" and state["round_number"] == 1
    # Karty strategii wróciły do puli, a koniec agendy nie psuje nowej rundy.
    assert client.post("/round/next").status_code == 200


def test_status_endpoints_reject_outside_status_phase(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]},
    )
    resp = client.post("/status/finish-scoring", json={"player_id": "p1"})
    assert resp.status_code == 422
    assert "status phase" in resp.json()["detail"].lower()


def test_claim_event_objective_via_api(client: TestClient) -> None:
    """RULES.md 41.5: an event objective is offered privately (``/hand``) and scored only when
    its holder claims it (``/objectives/claim``) - also off-turn; a closed claim is a 422."""
    client.post("/game/new", json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]})
    finish_setup(client)
    state = client.get("/state").json()["state"]
    p2 = state["players"]["p2"]
    claim = {"objective": "bam", "phase": "ACTION", "round": state["round_number"]}
    private = {**p2["private"], "secret_objectives": ["bam"], "claimable_objectives": [claim]}
    client.post(
        "/god-mode/patch",
        json={"phase": "ACTION", "players": {"p2": {**p2, "private": private}}},
    )
    hand = client.get("/api/game/g/hand", params={"player": "p2"}).json()
    assert hand["claimableObjectives"] == ["bam"]
    assert client.get("/api/game/g/hand", params={"player": "p1"}).json()[
        "claimableObjectives"
    ] == []

    resp = client.post("/objectives/claim", json={"player_id": "p2", "objective_id": "bam"})
    assert resp.status_code == 200, resp.text
    scored = client.get("/state").json()["state"]["players"]["p2"]
    assert scored["scored_secrets"] == ["bam"] and scored["victory_points"] == 1
    again = client.post("/objectives/claim", json={"player_id": "p2", "objective_id": "bam"})
    assert again.status_code == 422
