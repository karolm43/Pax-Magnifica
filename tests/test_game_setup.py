"""Testy setupu startowego gry (RULES.md 45, §45.4): dom+tech+tajne cele, Custodians, cele."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import game_setup
from src.core.event_store import EventStore
from src.core.game_state import GameState, SetupStage
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling
from tests.setup_helpers import ApiClientFactory

PLAYERS = {"players": [{"faction_id": "sol"}, {"faction_id": "arborec"}]}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture
def client(api_client: ApiClientFactory, registry: StaticDataRegistry) -> TestClient:
    return api_client(create_app(registry=registry, store=EventStore(":memory:")))


def _state(client: TestClient) -> dict[str, Any]:
    return client.get("/state").json()["state"]  # type: ignore[no-any-return]


def _web(client: TestClient) -> dict[str, Any]:
    return client.get("/api/public/game/g/web-data").json()  # type: ignore[no-any-return]


def _home(
    client: TestClient,
    player_id: str,
    placement: dict[str, dict[str, int]],
    starting_tech: list[str] | None = None,
) -> Any:
    return client.post(
        "/setup/home",
        json={
            "player_id": player_id,
            "placement": placement,
            "starting_tech": starting_tech,
        },
    )


def _secret(client: TestClient, player_id: str) -> Any:
    candidate = _state(client)["players"][player_id]["private"]["secret_candidates"][0]
    return client.post(
        "/setup/secret", json={"player_id": player_id, "objective_id": candidate}
    )


SOL_PLACEMENT = {"jord": {"infantry": 5, "spacedock": 1}}
ARBOREC_PLACEMENT = {"nestphar": {"infantry": 4, "pds": 1, "spacedock": 1}}


def test_new_game_deals_promissory_hands(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    for player in _state(client)["players"].values():
        hand = player["private"]["promissory_notes"]
        color = player["color"]
        # 5 wspólnych notek koloru gracza + 1 frakcyjna.
        assert len(hand) == 6
        assert len([n for n in hand if n.startswith(f"{color}_")]) == 5
    sol = _state(client)["players"]["p1"]["private"]["promissory_notes"]
    assert "ms" in sol  # frakcyjna notka Sol


def test_new_game_web_data_shows_the_chosen_vp_target(client: TestClient) -> None:
    """A 14-VP game exposes ``vpsToWin == 14`` in web-data (R41.1a)."""
    client.post("/game/new", json={**PLAYERS, "vps_to_win": 14})

    assert _web(client)["vpsToWin"] == 14
    assert _state(client)["vps_to_win"] == 14


def test_new_game_starts_in_home_stage_with_two_candidates(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    state = _state(client)
    assert state["setup"]["stage"] == "HOME"
    assert state["setup"]["home_ready"] == []
    assert state["setup"]["tech_pending"] == {}
    assert state["active_player_id"] == "p1"
    for player in state["players"].values():
        assert len(player["private"]["secret_candidates"]) == 2
        assert player["private"]["secret_objectives"] == []
    # Cele publiczne: 5+5 zakryte, żaden nie odkryty.
    assert state["objectives"]["revealed"] == []
    assert len(state["objectives"]["stage1_deck"]) == 5
    assert len(state["objectives"]["stage2_deck"]) == 5
    # Żeton Custodians jeszcze nie leży na planszy.
    assert state["setup"]["custodians_placed"] is False


def test_secret_choice_returns_other_to_deck_and_advances(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    before = _state(client)
    deck_size = len(before["decks"]["secret_objective_deck"])
    first, second = before["players"]["p1"]["private"]["secret_candidates"]
    resp = client.post("/setup/secret", json={"player_id": "p1", "objective_id": first})
    assert resp.status_code == 200
    after = _state(client)
    assert after["players"]["p1"]["private"]["secret_objectives"] == [first]
    assert after["players"]["p1"]["private"]["secret_candidates"] == []
    assert len(after["decks"]["secret_objective_deck"]) == deck_size + 1
    assert second in after["decks"]["secret_objective_deck"]
    assert after["active_player_id"] == "p2"


def test_secret_choice_reshuffle_is_seeded(client: TestClient) -> None:
    """Tasowanie odrzuconego celu bierze RNG stanu (RULES.md 38): ten sam stan => ta sama talia."""
    client.post("/game/new", json=PLAYERS)
    client.post("/god-mode/patch", json={"rng_seed": 11})
    state = GameState.model_validate(_state(client))
    objective = state.players["p1"].private.secret_candidates[0]
    first = game_setup.choose_secret(state, "p1", objective)
    second = game_setup.choose_secret(state, "p1", objective)
    assert first.decks.secret_objective_deck == second.decks.secret_objective_deck
    assert first.rng_counter == state.rng_counter + 1


def test_secret_choice_is_simultaneous_but_once_and_own_cards(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    state = _state(client)
    p2_card = state["players"]["p2"]["private"]["secret_candidates"][0]
    # Karta spoza jego dwóch kandydatów.
    assert client.post(
        "/setup/secret", json={"player_id": "p1", "objective_id": p2_card}
    ).status_code == 422
    # Wybór równoczesny (RULES.md 45.3): p2 może wybrać przed p1 ...
    assert client.post(
        "/setup/secret", json={"player_id": "p2", "objective_id": p2_card}
    ).status_code == 200
    setup = _web(client)["gameState"]["setup"]
    assert setup["pending"] == ["p1"]
    assert setup["chooserId"] == "p1"
    # ... ale tylko raz.
    assert client.post(
        "/setup/secret", json={"player_id": "p2", "objective_id": p2_card}
    ).status_code == 422


def test_bots_choose_secret_automatically(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "sol"},
                {"faction_id": "arborec", "control_type": "BOT", "difficulty": "EASY"},
            ]
        },
    )
    state = _state(client)
    assert len(state["players"]["p2"]["private"]["secret_objectives"]) == 1
    assert state["setup"]["secrets_chosen"] == ["p2"]
    assert state["setup"]["home_ready"] == ["p2"]
    # The human seat still has to choose; the speaker is drawn separately (R_speaker/5).
    assert state["active_player_id"] == "p1"


def test_full_setup_flow_ends_with_strategy_phase(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    # Strategii nie da się wybrać przed końcem setupu.
    assert client.post(
        "/strategy/pick", json={"player_id": "p1", "initiative": 1}
    ).status_code == 422

    # p1 chooses the secret first and places home second; p2 the other way around.
    assert _secret(client, "p1").status_code == 200
    state = _state(client)
    assert "p1" not in state["setup"]["home_ready"]
    assert _home(client, "p1", SOL_PLACEMENT).status_code == 200
    state = _state(client)
    assert state["setup"]["home_ready"] == ["p1"]
    assert state["active_player_id"] == "p2"

    assert _home(client, "p2", ARBOREC_PLACEMENT).status_code == 200
    state = _state(client)
    assert state["setup"] is not None
    assert "p2" not in state["setup"]["home_ready"]
    assert _secret(client, "p2").status_code == 200

    state = _state(client)
    assert state["setup"] is None
    assert len(state["objectives"]["revealed"]) == 2
    assert len(state["objectives"]["stage1_deck"]) == 3
    assert state["phase"] == "STRATEGY"
    speaker = state["speaker_id"]
    assert state["active_player_id"] == speaker
    assert client.post(
        "/strategy/pick", json={"player_id": speaker, "initiative": 1}
    ).status_code == 200


def _mecatol_tokens(data: dict[str, Any]) -> list[dict[str, Any]]:
    planets = data["tileUnitData"]["000"]["planets"]
    return [
        e
        for planet in planets.values()
        for entities in planet["entities"].values()
        for e in entities
        if e["entityType"] == "token"
    ]


def test_custodian_token_appears_on_mecatol_after_last_ready(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    assert _mecatol_tokens(_web(client)) == []
    assert _web(client)["gameState"]["setup"]["stage"] == "HOME"
    assert _secret(client, "p1").status_code == 200
    assert _home(client, "p1", SOL_PLACEMENT).status_code == 200
    assert _mecatol_tokens(_web(client)) == []
    assert _home(client, "p2", ARBOREC_PLACEMENT).status_code == 200
    assert _secret(client, "p2").status_code == 200
    tokens = _mecatol_tokens(_web(client))
    assert [t["entityId"] for t in tokens] == ["custodian"]


def test_setup_payload_hides_other_players_candidates(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    setup = _web(client)["gameState"]["setup"]
    state = _state(client)
    assert setup["chooserId"] == "p1"
    assert setup["candidates"] == state["players"]["p1"]["private"]["secret_candidates"]
    assert [p["id"] for p in setup["players"]] == ["p1", "p2"]


def test_skip_setup_randomizes_secrets_places_custodians_and_reveals(
    client: TestClient,
) -> None:
    client.post("/game/new", json=PLAYERS)
    assert client.post("/setup/skip").status_code == 200
    state = _state(client)
    assert state["setup"] is None
    for player in state["players"].values():
        assert len(player["private"]["secret_objectives"]) == 1
        assert player["private"]["secret_candidates"] == []
    assert len(state["objectives"]["revealed"]) == 2
    # Po domkniętym setupu skip nie ma już czego pomijać.
    assert client.post("/setup/skip").status_code == 422


def test_skip_setup_uses_default_placement_and_bot_tech_default(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "winnu"}]})
    assert _state(client)["setup"]["tech_pending"] == {"p1": 1}
    assert client.post("/setup/skip").status_code == 200
    state = _state(client)
    assert state["setup"] is None
    winnu = state["players"]["p1"]
    assert len(winnu["technologies"]) == 1
    system = next(s for s in state["systems"].values() if "winnu" in s.get("planet_units", {}))
    assert system["planet_units"]["winnu"]["p1"] == {
        "infantry": 2, "pds": 1, "spacedock": 1
    }


# --- HOME stage: placement + starting technologies (RULES.md 45.4) ---------------------------


def test_placement_moves_starting_infantry_between_home_planets(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "argent", "starting_tech": ["nm", "ps"]},
                {"faction_id": "sol"},
            ]
        },
    )
    placement = {
        "valk": {"infantry": 2, "spacedock": 1},
        "avar": {"infantry": 3},
        "ylir": {"pds": 1},
    }
    resp = _home(client, "p1", placement)
    assert resp.status_code == 200, resp.text
    systems = _state(client)["systems"]
    argent = next(s for s in systems.values() if "valk" in (s.get("planet_units") or {}))
    assert argent["planet_units"]["valk"]["p1"] == {"infantry": 2, "spacedock": 1}
    assert argent["planet_units"]["avar"]["p1"] == {"infantry": 3}
    assert argent["planet_units"]["ylir"]["p1"] == {"pds": 1}
    assert argent["space_units"]["p1"] == {
        "carrier": 1, "destroyer": 2, "fighter": 2
    }


def test_second_space_dock_on_one_planet_is_rejected(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "argent", "starting_tech": ["nm", "ps"]},
                {"faction_id": "sol"},
            ]
        },
    )
    placement = {
        "valk": {"infantry": 3, "spacedock": 2},
        "avar": {"infantry": 2},
        "ylir": {"pds": 1},
    }
    resp = _home(client, "p1", placement)
    assert resp.status_code == 422
    assert "at most 1 spacedock" in resp.json()["detail"]


def test_second_pds_on_one_planet_is_rejected(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "argent", "starting_tech": ["nm", "ps"]},
                {"faction_id": "sol"},
            ]
        },
    )
    placement = {
        "valk": {"infantry": 3, "spacedock": 1},
        "avar": {"infantry": 2},
        "ylir": {"pds": 3},
    }
    resp = _home(client, "p1", placement)
    assert resp.status_code == 422
    assert "at most 2 pds" in resp.json()["detail"]


def test_pds_in_space_is_rejected(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    placement = {**SOL_PLACEMENT, "space": {"pds": 1}}
    resp = _home(client, "p1", placement)
    assert resp.status_code == 422
    assert "space" in resp.json()["detail"]


def test_ship_on_a_planet_is_rejected(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    placement = {"jord": {"infantry": 5, "spacedock": 1, "carrier": 1}}
    resp = _home(client, "p1", placement)
    assert resp.status_code == 422
    assert "stays in space" in resp.json()["detail"]


def test_saar_floating_factory_stays_in_space(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "saar"}]})
    resp = _home(client, "p1", {"ragh": {"infantry": 4}})
    assert resp.status_code == 200, resp.text
    systems = _state(client)["systems"]
    saar = next(s for s in systems.values() if "ragh" in (s.get("planet_units") or {}))
    assert saar["space_units"]["p1"]["spacedock"] == 1
    assert saar["planet_units"]["ragh"]["p1"] == {"infantry": 4}
    # Trying to move the Floating Factory onto a planet is rejected.
    bad = _home(client, "p1", {"ragh": {"infantry": 4, "spacedock": 1}})
    assert bad.status_code == 422
    assert "floating structure" in bad.json()["detail"]


def test_winnu_must_pick_exactly_one_tech_from_its_options(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "winnu"}]})
    state = _state(client)
    assert state["setup"]["tech_pending"] == {"p1": 1}
    assert state["players"]["p1"]["technologies"] == []
    placement = {"winnu": {"infantry": 2, "pds": 1, "spacedock": 1}}

    assert _home(client, "p1", placement, None).status_code == 422
    assert _home(client, "p1", placement, []).status_code == 422
    assert _home(client, "p1", placement, ["amd", "det"]).status_code == 422
    assert _home(client, "p1", placement, ["not_a_tech"]).status_code == 422
    ok = _home(client, "p1", placement, ["nm"])
    assert ok.status_code == 200, ok.text
    state = _state(client)
    assert state["players"]["p1"]["technologies"] == ["nm"]
    assert state["setup"]["tech_pending"] == {}


def test_ready_only_after_placement_and_secret(client: TestClient) -> None:
    client.post("/game/new", json=PLAYERS)
    assert _home(client, "p1", SOL_PLACEMENT).status_code == 200
    state = _state(client)
    assert "p1" in state["setup"]["home_placed"]
    assert state["setup"]["home_ready"] == []

    assert _secret(client, "p1").status_code == 200
    state = _state(client)
    assert state["setup"]["home_ready"] == ["p1"]
    assert state["setup"] is not None  # p2 is not ready yet

    assert _secret(client, "p2").status_code == 200
    assert "p2" not in _state(client)["setup"]["home_ready"]
    assert _home(client, "p2", ARBOREC_PLACEMENT).status_code == 200
    assert _state(client)["setup"] is None


def test_request_with_starting_tech_leaves_nothing_pending(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "argent", "starting_tech": ["nm", "ps"]}]},
    )
    state = _state(client)
    assert state["setup"]["tech_pending"] == {}
    assert set(state["players"]["p1"]["technologies"]) == {"nm", "ps"}
    placement = {
        "valk": {"infantry": 3, "spacedock": 1},
        "avar": {"infantry": 2},
        "ylir": {"pds": 1},
    }
    assert _home(client, "p1", placement).status_code == 200
    assert _state(client)["setup"]["tech_pending"] == {}


def test_bots_are_ready_at_creation_with_defaults(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "sol", "control_type": "BOT", "difficulty": "EASY"},
                {"faction_id": "arborec", "control_type": "BOT", "difficulty": "EASY"},
            ]
        },
    )
    state = _state(client)
    # Every bot was ready at once, so setup finished in the same creation commit.
    assert state["setup"] is None
    assert len(state["objectives"]["revealed"]) == 2
    assert state["phase"] == "STRATEGY"
    for player in state["players"].values():
        assert len(player["private"]["secret_objectives"]) == 1
    assert [t["entityId"] for t in _mecatol_tokens(_web(client))] == ["custodian"]


def test_last_ready_places_custodians_reveals_objectives_and_sets_strategy_picker(
    client: TestClient,
) -> None:
    client.post("/game/new", json=PLAYERS)
    assert _secret(client, "p1").status_code == 200
    assert _home(client, "p1", SOL_PLACEMENT).status_code == 200
    assert _secret(client, "p2").status_code == 200
    assert _home(client, "p2", ARBOREC_PLACEMENT).status_code == 200
    state = _state(client)
    assert state["setup"] is None
    speaker = state["speaker_id"]
    assert state["active_player_id"] == speaker
    assert state["phase"] == "STRATEGY"
    assert len(state["objectives"]["revealed"]) == 2
    assert [t["entityId"] for t in _mecatol_tokens(_web(client))] == ["custodian"]


# --- Legacy saves (old SECRETS|CUSTODIANS|OBJECTIVES stages) ----------------------------------


def test_legacy_setup_save_keeps_old_stages_and_finishes(
    client: TestClient, api_client: ApiClientFactory, registry: StaticDataRegistry
) -> None:
    client.post("/game/new", json=PLAYERS)
    raw = _state(client)
    for stage in ("SECRETS", "CUSTODIANS", "OBJECTIVES"):
        data = {**raw, "setup": {
            "stage": stage,
            "secrets_chosen": [],
            "custodians_placed": False,
        }}
        legacy = GameState.model_validate(data)  # old save loads into the new model
        assert legacy.setup is not None and legacy.setup.stage is SetupStage(stage)
        choices = legacy.players["p1"].private.secret_candidates
        if stage == "SECRETS":
            legacy = game_setup.choose_secret(legacy, "p1", choices[0])
            p2_choice = legacy.players["p2"].private.secret_candidates[0]
            legacy = game_setup.choose_secret(legacy, "p2", p2_choice)
            assert legacy.setup is not None
            assert legacy.setup.stage is SetupStage.CUSTODIANS
        finished = game_setup.skip_setup(legacy)
        assert finished.setup is None
        assert len(finished.objectives.revealed) == 2
        assert all(len(p.private.secret_objectives) == 1 for p in finished.players.values())

    # The same old save also finishes through the host endpoint.
    old = GameState.model_validate(
        {**raw, "setup": {
            "stage": "CUSTODIANS",
            "secrets_chosen": ["p1", "p2"],
            "custodians_placed": False,
        }}
    )
    legacy_client = api_client(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=old)
    )
    assert legacy_client.post("/setup/skip").status_code == 200
    assert legacy_client.get("/state").json()["state"]["setup"] is None


@ruling(
    "R_exploration/rules-reference/4.1",
    "R_frontier_tokens/rules-reference/1",
    "R_frontier_tokens/rules-reference/1.1",
    "R_frontier_tokens/rules-reference/1.4",
)
def test_frontier_tokens_only_on_planetless_systems(
    client: TestClient, registry: StaticDataRegistry
) -> None:
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}, {"faction_id": "ghost"}]},
    )
    systems = _state(client)["systems"]
    with_token = {s["system_id"] for s in systems.values() if s["frontier_token"]}
    assert "17" in with_token  # Creuss Gate
    for system_id in with_token:
        system = registry.systems[system_id]
        assert not system.planets and system.name != "Hyperlane"
    # Systemy z planetami (np. Mecatol Rex) nie dostają żetonu.
    assert all(
        not s["frontier_token"]
        for s in systems.values()
        if registry.systems[s["system_id"]].planets
    )
    # Żeton jest widoczny w web-data jako token w przestrzeni systemu.
    tiles = _web(client)["tileUnitData"]
    tokens = [
        e
        for tile in tiles.values()
        for entities in tile["space"].values()
        for e in entities
        if e["entityType"] == "token"
    ]
    assert tokens and all(t["entityId"] == "frontier" for t in tokens)
