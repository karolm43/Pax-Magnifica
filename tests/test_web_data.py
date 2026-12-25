"""Testy serializacji ``web-data`` (kontrakt dla frontendu ti4_web).

Weryfikują, że endpoint ``GET /api/public/game/{id}/web-data`` zwraca dokument
``PlayerDataResponse`` o kształcie, którego oczekuje frontend: pozycje jako
``"<pozycja>:<systemId>"``, jednostki kluczowane ``asyncId`` per frakcja oraz
dane graczy z zasobami i VP. Treść pochodzi z realnego stanu (map string + setup),
nie z pamięci.
"""

from __future__ import annotations

import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.seats import SEAT_TOKEN_HEADER
from src.core import reaction_pause, tactical
from src.core.event_store import EventStore
from src.core.game_state import (
    GameState,
    Phase,
    ReactionPause,
    TacticalStep,
    TimingWindow,
    WindowType,
)
from src.core.map_string import mecatol_system_id
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.setup_helpers import ApiClientFactory, enter_client, finish_setup

# Prawdziwy map string AsyncTI4 (6 graczy, pierścień 3): rogi domowe jako "0".
SAMPLE_MAP_STRING = (
    "72 66 77 65 69 50 61 44 64 76 60 73 46 42 71 79 70 59 "
    "48 45 68 51 67 47 49 62 43 58 63 78 41 40"
)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture
def client(api_client: ApiClientFactory, registry: StaticDataRegistry) -> TestClient:
    return api_client(create_app(registry=registry, store=EventStore(":memory:")))


def _web_data(
    client: TestClient, game_id: str = "g", viewer: str = "p1"
) -> dict[str, Any]:
    """Pobiera dokument web-data z perspektywy ``viewer`` (domyślnie ``p1``).

    Po integracji projekcji widoczności (R6) web-data wymaga gracza perspektywy:
    gdy brak jawnego ``viewing_player`` i brak aktywnego gracza przy niepustym
    stanie, endpoint zwraca 422 (R6.7). Te testy budują stany God-Mode / setup bez
    aktywnego gracza, więc podają viewera jawnie — tak jak robi to frontend.
    """
    data: dict[str, Any] = client.get(
        f"/api/public/game/{game_id}/web-data",
        params={"viewing_player": viewer},
    ).json()
    return data


def _pick_in_speaker_order(client: TestClient, initiatives: list[int]) -> None:
    """Picks the cards in speaker order (the speaker is random at setup, R_speaker/5)."""
    for initiative in initiatives:
        state = client.get("/state").json()["state"]
        resp = client.post(
            "/strategy/pick",
            json={"player_id": state["active_player_id"], "initiative": initiative},
        )
        assert resp.status_code == 200, resp.text


def test_web_data_has_required_top_level_keys(client: TestClient) -> None:
    client.post("/map/load", json={"map_string": SAMPLE_MAP_STRING})
    data = _web_data(client)
    for key in (
        "gameName",
        "gameRound",
        "ringCount",
        "vpsToWin",
        "tilePositions",
        "tileUnitData",
        "playerData",
        "objectives",
        "cardPool",
        "expeditions",
    ):
        assert key in data, f"brak pola {key}"
    assert data["gameName"] == "g"
    assert data["ringCount"] >= 3
    # Wersja schematu musi spełniać próg frontendu, inaczej render blokuje
    # ekran "Update Needed" (REQUIRED_VERSION_SCHEMA w GameMapPage.tsx).
    assert data["versionSchema"] >= 5


def test_web_data_tile_positions_format(client: TestClient) -> None:
    client.post("/map/load", json={"map_string": SAMPLE_MAP_STRING})
    data = _web_data(client)
    # Center always present as Mecatol Rex (active version: 112 with Thunder's Edge, else 18).
    assert f"000:{mecatol_system_id(StaticDataRegistry())}" in data["tilePositions"]
    # Każdy wpis to "<pozycja>:<systemId>" i ma odpowiadający klucz w tileUnitData.
    for entry in data["tilePositions"]:
        position, system_id = entry.split(":")
        assert position and system_id
        assert position in data["tileUnitData"]
    # Sloty domowe (brak kafelka) nie trafiają do tilePositions.
    assert not any(entry.endswith(":__home__") for entry in data["tilePositions"])


def test_web_data_units_use_async_ids(client: TestClient) -> None:
    client.post("/map/load", json={"map_string": SAMPLE_MAP_STRING})
    client.post(
        "/setup/player",
        json={
            "player_id": "p1",
            "faction_id": "sol",
            "color": "red",
            "home_position": "301",
        },
    )
    data = _web_data(client)

    tile = data["tileUnitData"]["301"]
    # Statki w przestrzeni frakcji Sol — kluczowane asyncId, entityType "unit".
    space = tile["space"]["sol"]
    async_ids = {e["entityId"] for e in space}
    assert async_ids <= {"cv", "dd", "ff", "ca", "dn", "fs", "ws"}
    assert all(e["entityType"] == "unit" and e["count"] > 0 for e in space)

    # Planeta domowa Jord: jednostki naziemne/struktury (gf/sd), kontrolowana przez Sol.
    jord = tile["planets"]["jord"]
    assert jord["controlledBy"] == "sol"
    ground_ids = {e["entityId"] for e in jord["entities"]["sol"]}
    assert "gf" in ground_ids  # piechota
    # Zasoby/wpływy muszą być z rejestru także dla planety ZAJĘTEJ (nie zera).
    assert jord["resources"] > 0
    assert jord["influence"] > 0


def test_web_data_player_economy_sums_controlled_planets(
    client: TestClient,
) -> None:
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}]},
    )
    data = _web_data(client)
    sol = next(p for p in data["playerData"] if p["faction"] == "sol")
    # Panel gracza pokazuje ekonomię z kontrolowanych planet (nie zera).
    assert sol["resources"] > 0
    assert sol["influence"] > 0
    assert sol["planets"]
    # Jord (4 res / 2 inf): optimal = zasoby (res > inf), reguła AsyncTI4.
    assert sol["optimalResources"] == 4
    assert sol["optimalInfluence"] == 0


def _set_relics(
    client: TestClient,
    player_id: str,
    relics: list[str],
    *,
    fragments: list[str] | None = None,
    exhausted: list[str] | None = None,
) -> None:
    """Wstrzykuje relikty/fragmenty wprost do stanu (brak endpointu God-Mode dla reliktów)."""
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    state = ctx.service.current_state().clone()
    player = state.players[player_id]
    player.relics = list(relics)
    if fragments is not None:
        player.relic_fragments = list(fragments)
    if exhausted is not None:
        player.exhausted_relics = list(exhausted)
    ctx.service.replace_state(state, label="test:relics")


def _sol(client: TestClient) -> dict[str, Any]:
    data = _web_data(client)
    return next(p for p in data["playerData"] if p["faction"] == "sol")


def _set_exhausted_planets(
    client: TestClient, player_id: str, planets: list[str]
) -> None:
    """Wstrzykuje wyczerpane planety wprost do stanu (brak endpointu God-Mode dla panelu)."""
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    state = ctx.service.current_state().clone()
    state.players[player_id].exhausted_planets = list(planets)
    ctx.service.replace_state(state, label="test:exhausted-planets")


def test_web_data_legendary_ability_exhausts_apart_from_its_planet(client: TestClient) -> None:
    """Every viewer reads the ability's own state; a planet the player lost is left out."""
    client.post(
        "/game/new", json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]}
    )
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    cases: list[tuple[list[str], list[str]]] = [(["mallice"], []), ([], ["mallice"])]
    for abilities, planets in cases:
        state = ctx.service.current_state().clone()
        state.offboard_planets["mallice"] = "p1"
        player = state.players["p1"]
        player.exhausted_legendaries = [*abilities, "primor"]  # p1 does not control Primor
        player.exhausted_planets = list(planets)
        ctx.service.replace_state(state, label="test:legendary-ability")
        for viewer in ("p1", "p2"):
            rows = _web_data(client, viewer=viewer)["playerData"]
            sol = next(p for p in rows if p["faction"] == "sol")
            assert sol["exhaustedPlanetAbilities"] == abilities
            assert sol["exhaustedPlanets"] == planets


def test_web_data_planets_split_available_and_total(client: TestClient) -> None:
    """UI label "available / total" (PlayerStatsArea): exhausted planets stay only in tot*."""
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    base = _sol(client)
    assert base["resources"] == base["totResources"]  # everything ready at game start

    _set_exhausted_planets(client, "p1", ["jord"])  # Jord: 4 resources / 2 influence
    sol = _sol(client)
    assert sol["resources"] == base["resources"] - 4
    assert sol["influence"] == base["influence"] - 2
    assert sol["optimalResources"] == base["optimalResources"] - 4
    assert sol["optimalInfluence"] == base["optimalInfluence"]
    assert sol["totResources"] == base["totResources"]
    assert sol["totInfluence"] == base["totInfluence"]
    assert sol["totOptimalResources"] == base["totOptimalResources"]
    assert sol["totOptimalInfluence"] == base["totOptimalInfluence"]


def test_web_data_triad_adds_its_live_value_to_totals(client: TestClient) -> None:
    """The Triad is a pseudo-planet: live value in totals, never a planet (R59, T-0244)."""
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    base = _sol(client)
    assert base["pseudoPlanets"] == []

    # No fragment types: 3 resources / 3 influence.
    _set_relics(client, "p1", ["thetriad"])
    zero = _sol(client)
    row = next(r for r in zero["pseudoPlanets"] if r["id"] == "relic:thetriad")
    assert (row["name"], row["relic"]) == ("The Triad", "thetriad")
    assert (row["resources"], row["influence"], row["exhausted"]) == (3, 3, False)
    assert zero["resources"] == base["resources"] + 3
    assert zero["influence"] == base["influence"] + 3
    assert zero["totResources"] == base["totResources"] + 3
    assert zero["totInfluence"] == base["totInfluence"] + 3
    # resources == influence → flex, not optimal; planet count does not change.
    assert zero["flexValue"] == base["flexValue"] + 3
    assert zero["totFlexValue"] == base["totFlexValue"] + 3
    assert zero["optimalResources"] == base["optimalResources"]
    assert zero["optimalInfluence"] == base["optimalInfluence"]
    assert zero["totOptimalResources"] == base["totOptimalResources"]
    assert zero["planets"] == base["planets"]
    assert "relic:thetriad" not in zero["planets"]

    # Two different fragment types: 3 + 2 = 5, again on top of the planet totals only.
    _set_relics(client, "p1", ["thetriad"], fragments=["crf1", "hrf1"])
    two = _sol(client)
    row = next(r for r in two["pseudoPlanets"] if r["id"] == "relic:thetriad")
    assert (row["resources"], row["influence"]) == (5, 5)
    assert two["resources"] == base["resources"] + 5
    assert two["influence"] == base["influence"] + 5
    assert two["totResources"] == base["totResources"] + 5
    assert two["totInfluence"] == base["totInfluence"] + 5
    assert two["flexValue"] == base["flexValue"] + 5
    assert two["totFlexValue"] == base["totFlexValue"] + 5


def test_web_data_exhausted_triad_stays_only_in_totals(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    base = _sol(client)
    _set_relics(
        client, "p1", ["thetriad"], fragments=["crf1", "hrf1"], exhausted=["thetriad"]
    )
    sol = _sol(client)
    row = next(r for r in sol["pseudoPlanets"] if r["id"] == "relic:thetriad")
    assert row["exhausted"] is True
    assert (row["resources"], row["influence"]) == (5, 5)
    # Exhausted: like an exhausted planet card it leaves the ready figures and enters only
    # the totals (resources == influence → flex).
    assert sol["resources"] == base["resources"]
    assert sol["influence"] == base["influence"]
    assert sol["optimalResources"] == base["optimalResources"]
    assert sol["optimalInfluence"] == base["optimalInfluence"]
    assert sol["flexValue"] == base["flexValue"]
    assert sol["totResources"] == base["totResources"] + 5
    assert sol["totInfluence"] == base["totInfluence"] + 5
    assert sol["totOptimalResources"] == base["totOptimalResources"]
    assert sol["totOptimalInfluence"] == base["totOptimalInfluence"]
    assert sol["totFlexValue"] == base["totFlexValue"] + 5
    assert sol["planets"] == base["planets"]


def test_web_data_player_leaders(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    data = _web_data(client)
    sol = next(p for p in data["playerData"] if p["faction"] == "sol")
    leaders = sol["leaders"]
    types = {ldr["type"] for ldr in leaders}
    assert types == {"agent", "commander", "hero"}
    # Agent gotowy na starcie; commander/hero zablokowani.
    agent = next(ldr for ldr in leaders if ldr["type"] == "agent")
    assert agent["locked"] is False
    hero = next(ldr for ldr in leaders if ldr["type"] == "hero")
    assert hero["locked"] is True
    assert sol["leaderIDs"] == [ldr["id"] for ldr in leaders]


def test_web_data_leader_state_override(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    # God-Mode: odblokuj commandera.
    client.post(
        "/player/p1/edit",
        json={"leader_states": {"solcommander": "unlocked"}},
    )
    data = _web_data(client)
    sol = next(p for p in data["playerData"] if p["faction"] == "sol")
    commander = next(ldr for ldr in sol["leaders"] if ldr["type"] == "commander")
    hero = next(ldr for ldr in sol["leaders"] if ldr["type"] == "hero")
    assert commander["locked"] is False  # odblokowany
    assert hero["locked"] is True  # nietknięty


def test_leader_states_merge_not_replace(client: TestClient) -> None:
    # REGRESJA: edycja jednego lidera NIE może kasować stanu pozostałych.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    client.post("/player/p1/edit", json={"leader_states": {"solcommander": "unlocked"}})
    client.post("/player/p1/edit", json={"leader_states": {"solhero": "unlocked"}})
    data = _web_data(client)
    sol = next(p for p in data["playerData"] if p["faction"] == "sol")
    states = {ldr["type"]: ldr["locked"] for ldr in sol["leaders"]}
    # Oba odblokowane równocześnie (commander nie wrócił do locked po edycji hero).
    assert states["commander"] is False
    assert states["hero"] is False


def test_web_data_promissory_notes_in_play_area(client: TestClient) -> None:
    # Promissory notes w strefie gracza (jawne, RULES.md 2d) — domyślnie puste,
    # zasilane przez God-Mode i emitowane w promissoryNotesInPlayArea.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    sol = next(
        p for p in _web_data(client)["playerData"] if p["faction"] == "sol"
    )
    assert sol["promissoryNotesInPlayArea"] == []
    # God-Mode: połóż notkę w strefie gracza.
    resp = client.post(
        "/player/p1/edit",
        json={"promissory_notes_in_play": ["sftt"]},
    )
    assert resp.status_code == 200
    sol = next(
        p for p in _web_data(client)["playerData"] if p["faction"] == "sol"
    )
    assert sol["promissoryNotesInPlayArea"] == ["sftt"]
    # Edycja jest w historii — Undo cofa położenie notki.
    client.post("/undo")
    sol = next(
        p for p in _web_data(client)["playerData"] if p["faction"] == "sol"
    )
    assert sol["promissoryNotesInPlayArea"] == []


def test_web_data_faction_promissory_note_loadout(client: TestClient) -> None:
    # Każdy gracz startuje z WŁASNĄ frakcyjną notką (loadout, pole
    # customPromissoryNotes) — czytaną z danych frakcji, nie z pamięci.
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]},
    )
    data = _web_data(client)
    sol = next(p for p in data["playerData"] if p["faction"] == "sol")
    hacan = next(p for p in data["playerData"] if p["faction"] == "hacan")
    # Sol: Military Support ("ms"); Hacan: Trade Convoys ("convoys").
    assert sol["customPromissoryNotes"] == ["ms"]
    assert hacan["customPromissoryNotes"] == ["convoys"]


def test_new_game_without_map_string_uses_default(client: TestClient) -> None:
    # Bez map stringa — backend używa mapy testowej; kolory/sloty auto.
    resp = client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]},
    )
    assert resp.status_code == 200
    data = _web_data(client)
    # Mapa testowa się załadowała (Mecatol + pierścienie).
    assert f"000:{mecatol_system_id(StaticDataRegistry())}" in data["tilePositions"]
    assert len(data["tilePositions"]) > 10
    # Gracze z auto-przydziałem kolorów wg kolejności (red, grn - aliasy kanoniczne).
    players = {p["faction"]: p["color"] for p in data["playerData"]}
    assert players == {"sol": "red", "hacan": "grn"}
    # Sol na 301, Hacan na 304 — statki w przestrzeni.
    assert data["tileUnitData"]["301"]["space"].get("sol")
    assert data["tileUnitData"]["304"]["space"].get("hacan")


def test_new_game_too_many_players_422(client: TestClient) -> None:
    resp = client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}] * 7},
    )
    assert resp.status_code == 422


def test_web_data_units_owned_is_real_base_ids(client: TestClient) -> None:
    # KLUCZOWE: 'unitsOwned' NIE może być [] (frontend lookupUnit odrzuca wtedy
    # wszystkie jednostki — [].includes zawsze False). Wysyłamy realne ID jednostek
    # BAZOWYCH (bez ulepszeń), by panel nie pokazywał błędnie „Upgraded".
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    data = _web_data(client)
    owned = data["playerData"][0]["unitsOwned"]
    assert isinstance(owned, list) and len(owned) > 0
    # Dla każdego asyncId JEDNA jednostka: wariant frakcyjny Sola wygrywa z generycznym.
    assert "sol_flagship" in owned  # frakcyjny flagship
    assert "sol_mech" in owned and "mech" not in owned  # bez podwójnego mecha
    # Fighter: Sol nie ma własnego wariantu, więc generyczny.
    assert "fighter" in owned
    # War Sun wymaga technologii 'ws' — Sol jej nie ma na starcie, więc NIE jest
    # posiadany (nie może liczyć się jak zbadany).
    assert "warsun" not in owned


def test_web_data_muaat_owns_innate_warsun(client: TestClient) -> None:
    # Muaat ma wrodzony War Sun (muaat_warsun, bez wymaganej technologii).
    client.post("/game/new", json={"players": [{"faction_id": "muaat"}]})
    data = _web_data(client)
    owned = data["playerData"][0]["unitsOwned"]
    assert "muaat_warsun" in owned
    # Generyczny warsun (za techem) nadal nieposiadany.
    assert "warsun" not in owned


def test_web_data_unit_counts_cap_and_deployed(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    data = _web_data(client)
    counts = data["playerData"][0]["unitCounts"]
    # Limity supply z AsyncTI4 (reinforcements.properties).
    assert counts["cv"]["unitCap"] == 4
    assert counts["ff"]["unitCap"] == 10
    assert counts["gf"]["unitCap"] == 12
    # Sol startuje z 2 carrierami w przestrzeni domowej → deployedCount >= 2.
    assert counts["cv"]["deployedCount"] >= 2


def test_web_data_stat_tile_positions(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]},
    )
    data = _web_data(client)
    stats = data["statTilePositions"]
    # Każda frakcja ma 3 pozycje pierścienia 4 (heksy player-stats).
    assert set(stats.keys()) == {"sol", "hacan"}
    # Sol na slocie 301 → kolejność wg odległości: pierwszy = heks frakcji (centrum).
    # Zgodne 1:1 z AsyncTI4 (hacan 401,402,424 → firstHex=401).
    assert stats["sol"] == ["401", "402", "424"]
    for positions in stats.values():
        assert len(positions) == 3
        assert all(p.startswith("4") for p in positions)


def test_web_data_prediction_label_names_strategy_card() -> None:
    """T-0915: the web-data prediction list names the strategy card, not its initiative."""
    from src.core import active_effects
    from src.core.game_events import Duration
    from src.core.game_state import AgendaPhaseState, AgendaStep, PlayerState

    state = GameState(
        phase=Phase.AGENDA,
        active_player_id="p1",
        speaker_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="hacan"),
        },
        agenda=AgendaPhaseState(
            agenda_id="crisis",
            kind="strategy_card",
            outcomes=["2"],
            step=AgendaStep.VOTE,
            vote_order=["p1", "p2"],
        ),
    )
    active_effects.add_effect(
        state, "action_cards:trade_rider", Duration.AGENDA, owner="p1", data={"outcome": "2"}
    )
    app = create_app(
        registry=StaticDataRegistry(), store=EventStore(":memory:"), initial_state=state
    )
    c = enter_client(app)
    payload = c.get(
        "/api/public/game/g/web-data", params={"viewing_player": "p2"}
    ).json()["gameState"]["agendaPhase"]
    assert payload["predictions"] == [
        {
            "playerId": "p1",
            "card": "trade_rider",
            "cardName": "Trade Rider",
            "outcome": "2",
            "outcomeLabel": "Diplomacy",
        }
    ]


def test_web_data_has_game_state(client: TestClient) -> None:
    # Panel faz we froncie wymaga obiektu gameState z poprawnym (małe litery) phase.
    # 3 graczy → reguła Pick_Count obowiązuje (RULES.md 13); mówca jest losowy przy
    # setupie (R_speaker/5), więc oczekiwany kolor bierzemy z aktywnego gracza w stanie.
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "mentak"},
                {"faction_id": "sol"},
                {"faction_id": "hacan"},
            ]
        },
    )
    state = client.get("/state").json()["state"]
    data = _web_data(client)
    gs = data["gameState"]
    assert gs["phase"] == "strategy"  # domyślna faza, format frontendu
    # Aktywny gracz podawany jako KOLOR (frontend dopasowuje po kolorze).
    active = state["active_player_id"]
    assert gs["activePlayer"] == state["players"][active]["color"]
    assert gs["activeSystem"] is None


def _set_invasion_step_state(client: TestClient, *, ground_in_space: bool) -> None:
    """Hold the INVASION step with no invasion open yet (p1 Sol on home system 301)."""
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    state = ctx.service.current_state().clone()
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    state.active_system = "301"
    state.tactical_step = TacticalStep.INVASION
    state.invasion = None
    state.invasion_resolved = False
    system = state.systems["301"]
    system.space_units = {"p1": {"infantry": 1}} if ground_in_space else {}
    system.planet_units = {}
    ctx.service.replace_state(state, label="test:invasion-step")


def test_web_data_invasion_possible_field_is_view_only(client: TestClient) -> None:
    """The additive web-data field tells "startable" from an empty INVASION step.

    True only when the core empty-step rule sees landable/bombardable work with no
    invasion open; false for an empty step held by a pause. Not part of the saved state.
    """
    client.post("/map/load", json={"map_string": SAMPLE_MAP_STRING})
    client.post(
        "/setup/player",
        json={
            "player_id": "p1",
            "faction_id": "sol",
            "color": "red",
            "home_position": "301",
        },
    )

    _set_invasion_step_state(client, ground_in_space=False)
    gs = _web_data(client)["gameState"]
    assert gs["tacticalStep"] == "INVASION"
    assert gs["activeInvasion"] is None
    assert gs["invasionResolved"] is False
    assert gs["invasionPossible"] is False

    _set_invasion_step_state(client, ground_in_space=True)
    gs = _web_data(client)["gameState"]
    assert gs["invasionPossible"] is True
    raw = client.get("/state").json()["state"]
    assert "invasionPossible" not in raw and "invasion_possible" not in raw


@pytest.mark.parametrize("dock", [False, True])
def test_web_data_says_whether_skipping_movement_ends_the_action(
    client: TestClient, dock: bool
) -> None:
    """The field matches what "next step" then really does, and asking changes nothing."""
    client.post("/map/load", json={"map_string": SAMPLE_MAP_STRING})
    client.post(
        "/setup/player",
        json={
            "player_id": "p1",
            "faction_id": "sol",
            "color": "red",
            "home_position": "301",
        },
    )
    _set_invasion_step_state(client, ground_in_space=False)
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    state = ctx.service.current_state().clone()
    state.tactical_step = TacticalStep.MOVEMENT
    if dock:
        state.systems["301"].planet_units = {"jord": {"p1": {"spacedock": 1}}}
        state.players["p1"].controlled_planets = ["jord"]
    ctx.service.replace_state(state, label="test:movement-step")

    before = client.get("/state").json()["state"]
    gs = _web_data(client)["gameState"]
    assert gs["skippingMovementEndsAction"] is not dock
    assert client.get("/state").json()["state"] == before

    assert client.post("/tactical/step/next").status_code == 200
    gs = _web_data(client)["gameState"]
    assert (gs["tacticalStep"] is None) is not dock
    assert gs["skippingMovementEndsAction"] is False


@pytest.mark.parametrize("block", ["moved", "window", "pause"])
def test_web_data_skipping_movement_field_is_false_while_the_step_cannot_be_skipped(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, block: str
) -> None:
    """Ships already moved, or an open window / pause (the dry run raises): the field is False,
    nothing changes and web-data still builds."""
    client.post("/map/load", json={"map_string": SAMPLE_MAP_STRING})
    client.post(
        "/setup/player",
        json={
            "player_id": "p1",
            "faction_id": "sol",
            "color": "red",
            "home_position": "301",
        },
    )
    _set_invasion_step_state(client, ground_in_space=False)
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    state = ctx.service.current_state().clone()
    state.tactical_step = TacticalStep.MOVEMENT
    registry = StaticDataRegistry()
    if block == "moved":
        state.tactical_moved = True
    elif block == "window":
        state.pending_window = TimingWindow(window_type=WindowType.FLEET_POOL, queue=["p1"])
    else:  # this bare board has no window to pause for, so the commit would drop the pause
        monkeypatch.setattr(reaction_pause, "sync", lambda *_: None)
        state.reaction_pause = ReactionPause(
            key="k", event="activate_system", moment="after",
            label="A system is activated", opened_at=time.time(), eligible=["p1"],
        )
    if block != "moved":
        with pytest.raises(ValueError):
            tactical.advance_skipping_empty(
                state, grid_from_state(state, registry), registry
            )
    ctx.service.replace_state(state, label="test:movement-blocked")

    before = client.get("/state").json()["state"]
    gs = _web_data(client)["gameState"]
    assert gs["tacticalStep"] == "MOVEMENT"
    assert (gs["reactionPause"] is not None) is (block == "pause")
    assert gs["skippingMovementEndsAction"] is False
    assert client.get("/state").json()["state"] == before


def test_web_data_command_counters(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    data = _web_data(client)
    p = data["playerData"][0]
    # Startowe żetony dowodzenia (RULES.md 5): 3 taktyczne, 3 floty, 2 strategiczne.
    assert p["tacticalCC"] == 3
    assert p["fleetCC"] == 3
    assert p["strategicCC"] == 2
    assert p["ccReinf"] == 8


def test_web_data_player_data_carries_counters(client: TestClient) -> None:
    client.post("/map/load", json={"map_string": SAMPLE_MAP_STRING})
    client.post(
        "/setup/player",
        json={
            "player_id": "p1",
            "faction_id": "sol",
            "color": "red",
            "home_position": "301",
        },
    )
    data = _web_data(client)
    assert len(data["playerData"]) == 1
    player = data["playerData"][0]
    assert player["faction"] == "sol"
    assert player["color"] == "red"
    assert "totalVps" in player
    assert "tg" in player


# --- Regresje audytu bugów game state (desync panel↔mapa + spójność) ---------


def test_unit_upgrade_tech_swaps_owned_variant(client: TestClient) -> None:
    # Bug 11: zbadanie technologii ulepszenia podmienia wpis w unitsOwned na wariant
    # ulepszony (frontend preferUpgradedUnit pokaże właściwe statystyki).
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    before = _web_data(client)["playerData"][0][
        "unitsOwned"
    ]
    # Sol ma wariant frakcyjny carriera (Advanced Carrier) → przed zbadaniem: bazowy
    # wariant frakcyjny, jego ulepszenie (Advanced Carrier II) wymaga techu 'ac2'.
    assert "sol_carrier" in before and "sol_carrier2" not in before
    # God-Mode: nadaj technologię Advanced Carrier II (alias 'ac2').
    client.post("/player/p1/edit", json={"technologies": ["ac2"]})
    after = _web_data(client)["playerData"][0][
        "unitsOwned"
    ]
    # Po zbadaniu: ulepszony wariant zastępuje bazowy (jeden wpis na asyncId cv).
    assert "sol_carrier2" in after and "sol_carrier" not in after


def test_warsun_tech_grants_generic_warsun(client: TestClient) -> None:
    # Bug 11 (pokrewny): War Sun jest posiadany dopiero po zbadaniu technologii 'ws'.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    client.post("/player/p1/edit", json={"technologies": ["ws"]})
    owned = _web_data(client)["playerData"][0][
        "unitsOwned"
    ]
    assert "warsun" in owned


def test_duplicate_faction_keeps_both_players_units(client: TestClient) -> None:
    # Bug 1: dwaj gracze z TĄ SAMĄ frakcją nie mogą scalać się w jeden wpis.
    # Każdy dostaje własny, niekolidujący klucz tożsamości (player_id).
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    # Ręcznie dołóż drugiego gracza z tą samą frakcją, z jednostkami w przestrzeni.
    client.post("/player/p2/edit", json={"faction": "sol", "color": "blue"})
    client.post(
        "/system/301/edit-units",
        json={"zone": "space", "faction": "p2", "asyncId": "dd", "delta": 2},
    )
    data = _web_data(client)
    # Obaj gracze obecni w playerData.
    keys = {p["faction"] for p in data["playerData"]}
    assert "p2" in keys  # drugi gracz pod kluczem player_id (kolizja frakcji)
    # Jednostki p2 widoczne pod jego kluczem (nie scalone z p1).
    space = data["tileUnitData"]["301"]["space"]
    assert "p2" in space
    assert any(e["entityId"] == "dd" and e["count"] == 2 for e in space["p2"])


def test_resolve_player_prefers_exact_player_id(client: TestClient) -> None:
    # Bug 2: edycja po kluczu player_id trafia dokładnie w tego gracza, nie w innego
    # o tej samej frakcji.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    client.post("/player/p2/edit", json={"faction": "sol", "color": "blue"})
    client.post(
        "/system/305/edit-units",
        json={"zone": "space", "faction": "p2", "asyncId": "ca", "delta": 1},
    )
    data = _web_data(client)
    space = data["tileUnitData"]["305"]["space"]
    # Dokładnie p2 dostał cruisera (nie p1/sol).
    assert "p2" in space and "sol" not in space


def test_planet_control_single_source_player_edit(client: TestClient) -> None:
    # Bug 3: edycja controlled_planets gracza aktualizuje planet_owners systemu,
    # więc mapa (controlledBy) i panel (planets) zgadzają się.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    # The Mecatol Rex planet of the center tile (``mrte`` on 112, ``mr`` on 18).
    registry = StaticDataRegistry()
    mecatol = registry.systems[mecatol_system_id(registry)].planets[0]
    client.post("/player/p1/edit", json={"controlled_planets": [mecatol]})
    data = _web_data(client)
    sol = next(p for p in data["playerData"] if p["faction"] == "sol")
    # Panel: Mecatol na liście planet gracza.
    assert mecatol in sol["planets"]
    # Mapa: Mecatol w systemie 000 kontrolowany przez Sol.
    assert data["tileUnitData"]["000"]["planets"][mecatol]["controlledBy"] == "sol"


def test_planet_control_single_source_system_edit(client: TestClient) -> None:
    # Bug 3 (odwrotny kierunek): nadanie właściciela w systemie od razu widać w panelu.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    client.post(
        "/system/000/planet/mr",
        json={"changes": [], "owner_id": "p1"},
    )
    data = _web_data(client)
    sol = next(p for p in data["playerData"] if p["faction"] == "sol")
    assert "mr" in sol["planets"]


def test_unit_counts_has_no_monument_row(client: TestClient) -> None:
    # Bug 6: 'monument' nie jest asyncId standardowej jednostki — nie może pojawić
    # się jako widmowy wiersz w panelu rezerwy.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    data = _web_data(client)
    counts = data["playerData"][0]["unitCounts"]
    assert "monument" not in counts


def test_active_and_passed_is_not_contradictory(client: TestClient) -> None:
    # Bug 7: gracz nie może być jednocześnie aktywny i spasowany — serializer nie
    # wskazuje wtedy aktywnego (null) zamiast wysyłać sprzeczne sygnały.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    # God-Mode: pierwszy (aktywny) gracz pasuje bezpośrednio.
    client.post("/player/p1/edit", json={"passed": True})
    data = _web_data(client)
    assert data["gameState"]["activePlayer"] is None
    sol = next(p for p in data["playerData"] if p["faction"] == "sol")
    assert sol["active"] is False and sol["passed"] is True


def test_active_turn_player_survives_pass_in_action_phase(client: TestClient) -> None:
    """``activeTurnPlayer`` (czyja TURA) NIE gaśnie, gdy aktywny gracz spasuje.

    Regresja (zgłoszenie użytkownika): po tym, jak aktywny gracz w fazie akcji zagra
    kartę strategii i spasuje (ostatnia tura), ``activePlayer`` gaśnie (bo passed),
    więc panel sterowania turą nie wiedział, dla kogo pokazać „End turn" — przycisk
    znikał. ``activeTurnPlayer`` niesie surową turę (bez gaszenia przy passed), więc
    pulpit tury dalej wie, czyja jest tura (RULES.md 31.4/31.6).
    """
    from src.core.game_state import GameState, Phase, PlayerState

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1",
                color="red",
                strategy_cards=[1],
                exhausted_strategy_cards=[1],
                passed=True,
            ),
            "p2": PlayerState(player_id="p2", color="green", strategy_cards=[3]),
        },
    )
    app = create_app(
        registry=StaticDataRegistry(),
        store=EventStore(":memory:"),
        initial_state=state,
    )
    c = enter_client(app)
    gs = c.get(
        "/api/public/game/g/web-data", params={"viewing_player": "p1"}
    ).json()["gameState"]
    # Podświetlenie gaśnie (gracz spasowany), ALE tura wciąż jego.
    assert gs["activePlayer"] is None
    assert gs["activeTurnPlayer"] == "red"


def test_active_color_ambiguous_when_duplicate_color(client: TestClient) -> None:
    # Bug 7: gdy dwóch graczy ma ten sam kolor, dopasowanie po kolorze jest
    # niejednoznaczne — nie wskazujemy aktywnego po kolorze.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    client.post("/player/p2/edit", json={"faction": "hacan", "color": "red"})
    data = _web_data(client)
    # p1 jest aktywny i ma kolor red; p2 też red → activePlayer null.
    assert data["gameState"]["activePlayer"] is None


def test_new_game_rejects_home_position_off_map(client: TestClient) -> None:
    # Bug 8: pozycja domowa spoza mapy jest odrzucana (inaczej flota nie renderuje się).
    resp = client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol", "home_position": "999"}]},
    )
    assert resp.status_code == 422


def test_edit_units_rejects_unknown_base_type_via_space(client: TestClient) -> None:
    # Bug 5: nieznany baseType nie może wejść do stanu (ginąłby w web-data).
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    resp = client.post(
        "/system/301/space",
        json={"changes": [{"player_id": "p1", "base_type": "cavalry", "count": 1}]},
    )
    assert resp.status_code == 422


def test_stat_tile_anchored_to_home_not_conquest(client: TestClient) -> None:
    # Bug 9: heks stat-area kotwiczy się do slotu domowego gracza (home_position),
    # niezależnie od tego, które inne planety gracz kontroluje.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    # Sol zdobywa Mecatol (system 000, pierścień 0) — nie może przeciągnąć heksa tam.
    client.post("/system/000/planet/mr", json={"changes": [], "owner_id": "p1"})
    data = _web_data(client)
    positions = data["statTilePositions"]["sol"]
    # Heksy nadal przy domu (pierścień 4), nie przy zdobytym Mecatolu (pierścień 0).
    assert all(p.startswith("4") for p in positions)


# --- Faza strategii (Etap E2) -------------------------------------------------


def test_strategy_cards_pool_endpoint(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    cards = client.get("/strategy/cards").json()
    # Domyślny zestaw PoK: 8 kart, inicjatywy 1..8, nazwy z danych.
    assert [c["initiative"] for c in cards] == [1, 2, 3, 4, 5, 6, 7, 8]
    names = {c["name"] for c in cards}
    assert {"Leadership", "Trade", "Imperial"} <= names
    # Na starcie nic nie wybrane, brak TG na kartach.
    assert all(c["picked_by"] is None and c["trade_goods"] == 0 for c in cards)


def test_strategy_pick_assigns_and_appears_in_web_data(client: TestClient) -> None:
    # 3 graczy → Pick_Count obowiązuje; mówca (losowy przy setupie) wybiera pierwszy.
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "sol"},
                {"faction_id": "hacan"},
                {"faction_id": "mentak"},
            ]
        },
    )
    finish_setup(client)
    state = client.get("/state").json()["state"]
    speaker = state["speaker_id"]
    faction = state["players"][speaker]["faction"]
    client.post("/strategy/pick", json={"player_id": speaker, "initiative": 3})
    # Pula: karta 3 ma właściciela mówcę.
    cards = client.get("/strategy/cards").json()
    politics = next(c for c in cards if c["initiative"] == 3)
    assert politics["picked_by"] == speaker
    # web-data: strategyCards + playerData.scs odzwierciedlają wybór.
    data = _web_data(client)
    sc3 = next(c for c in data["strategyCards"] if c["initiative"] == 3)
    assert sc3["picked"] is True
    assert sc3["pickedByFaction"] == faction  # klucz tożsamości = frakcja
    picked = next(p for p in data["playerData"] if p["faction"] == faction)
    assert 3 in picked["scs"]


def test_strategy_pick_transfers_trade_goods(client: TestClient) -> None:
    # 3 graczy → Pick_Count=2 (RULES.md 13). Akumulacja TG (R7.5) wymaga ZAKOŃCZONEGO
    # wyboru, więc najpierw wszyscy kompletują po 2 karty, zostawiając 5 i 8
    # niewybrane; dopiero wtedy /round/next akumuluje +1 i resetuje pulę.
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "sol"},
                {"faction_id": "hacan"},
                {"faction_id": "mentak"},
            ]
        },
    )
    finish_setup(client)
    # Wybór RUNDOWY (tirules „Strategy Phase", Step 1): najpierw każdy bierze
    # pierwszą kartę w speaker order, potem drugą. Karty 5 i 8 zostają niewybrane.
    _pick_in_speaker_order(client, [1, 3, 6, 2, 4, 7])
    # Nowa runda: akumulacja +1 TG na kartach 5 i 8 (niewybrane), reset puli.
    client.post("/round/next")
    cards = client.get("/strategy/cards").json()
    card5 = next(c for c in cards if c["initiative"] == 5)
    assert card5["trade_goods"] == 1  # +1 z akumulacji
    # Po resecie wybór zaczyna od nowa mówca — bierze kartę 5 z 1 TG.
    state = client.get("/state").json()["state"]
    speaker = state["speaker_id"]
    faction = state["players"][speaker]["faction"]
    data_before = _web_data(client)
    tg_before = next(
        p for p in data_before["playerData"] if p["faction"] == faction
    )["tg"]
    client.post("/strategy/pick", json={"player_id": speaker, "initiative": 5})
    # Gained once the choice is final (C_action_cards, Public Disgrace): the next player chooses.
    next_picker = client.get("/state").json()["state"]["active_player_id"]
    client.post("/strategy/pick", json={"player_id": next_picker, "initiative": 1})
    data_after = _web_data(client)
    tg_after = next(
        p for p in data_after["playerData"] if p["faction"] == faction
    )["tg"]
    assert tg_after == tg_before + 1
    sc5 = next(c for c in data_after["strategyCards"] if c["initiative"] == 5)
    assert sc5["tradeGoods"] == 0


def test_strategy_play_marks_exhausted_in_web_data(client: TestClient) -> None:
    # 3 graczy → Pick_Count obowiązuje; mówca (losowy przy setupie) wybiera pierwszy.
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "sol"},
                {"faction_id": "hacan"},
                {"faction_id": "mentak"},
            ]
        },
    )
    finish_setup(client)
    speaker = client.get("/state").json()["state"]["speaker_id"]
    client.post("/strategy/pick", json={"player_id": speaker, "initiative": 6})
    # Akcja strategiczna jest legalna tylko w fazie akcji, w turze gracza.
    client.post(
        "/god-mode/patch", json={"phase": "ACTION", "active_player_id": speaker}
    )
    client.post("/strategy/play", json={"player_id": speaker, "initiative": 6})
    data = _web_data(client)
    sc6 = next(c for c in data["strategyCards"] if c["initiative"] == 6)
    assert sc6["exhausted"] is True and sc6["played"] is True
    owner = next(p for p in data["playerData"] if p["discordId"] == speaker)
    assert 6 in owner["exhaustedSCs"]


def test_strategy_pick_rejects_taken_card(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]},
    )
    state = client.get("/state").json()["state"]
    speaker = state["speaker_id"]
    other = next(pid for pid in state["seating_order"] if pid != speaker)
    client.post("/strategy/pick", json={"player_id": speaker, "initiative": 2})
    resp = client.post("/strategy/pick", json={"player_id": other, "initiative": 2})
    assert resp.status_code == 422


def test_strategy_pick_sets_action_phase_initiative(client: TestClient) -> None:
    # Inicjatywa fazy akcji wynika z wybranych kart (RULES.md 9): niższy numer =
    # pierwszy. 3 graczy → Pick_Count=2; przejście do akcji wymaga kompletu wyboru.
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "sol"},
                {"faction_id": "hacan"},
                {"faction_id": "mentak"},
            ]
        },
    )
    finish_setup(client)
    # Wybór RUNDOWY w speaker order (losowy mówca): karty 6,1,3,7,2,4. Najniższa
    # karta (1) należy do gracza, który wybrał ją w pierwszej rundzie.
    _pick_in_speaker_order(client, [6, 1, 3, 7, 2, 4])
    owner_of_one = next(
        c["picked_by"]
        for c in client.get("/strategy/cards").json()
        if c["initiative"] == 1
    )
    # Przejdź do fazy akcji — aktywny powinien być właściciel karty 1 (najniższa inicjatywa).
    client.post("/phase/next")  # strategy -> action
    data = _web_data(client)
    active = next(p for p in data["playerData"] if p["discordId"] == owner_of_one)
    assert active["active"] is True


# --- Setup: liderzy Keleres, wybór tech, home off-board (Ghost/Crimson) --------


def test_keleres_all_variants_own_shared_faction_units(client: TestClient) -> None:
    # Keleres dzieli keleres_flagship/keleres_mech między 3 warianty, ale pole faction
    # jednostki wskazuje tylko keleresm. Lista units frakcji jest autorytatywna —
    # wszystkie 3 warianty muszą mieć flagship i mech (inaczej panel ich nie pokazuje).
    for faction_id in ("keleresa", "keleresm", "keleresx"):
        client.post("/game/new", json={"players": [{"faction_id": faction_id}]})
        owned = _web_data(client)["playerData"][0][
            "unitsOwned"
        ]
        assert "keleres_flagship" in owned
        assert "keleres_mech" in owned


def test_faction_units_do_not_leak_across_factions(client: TestClient) -> None:
    # Regresja: Sol nie może dostać cudzych wariantów (np. keleres_*).
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    owned = _web_data(client)["playerData"][0][
        "unitsOwned"
    ]
    assert "sol_flagship" in owned
    assert not any("keleres" in u for u in owned)


def test_keleres_leaders_typed_from_data(client: TestClient) -> None:
    # Keleres hero (keleresherokuuasi) nie kończy się na "hero" — typ musi pochodzić
    # z danych lidera, nie z końcówki id. Każdy wariant: agent/commander/hero + hero locked.
    for faction_id, hero_id in (
        ("keleresa", "keleresherokuuasi"),
        ("keleresm", "keleresheroharka"),
        ("keleresx", "keleresheroodlynn"),
    ):
        client.post("/game/new", json={"players": [{"faction_id": faction_id}]})
        p = _web_data(client)["playerData"][0]
        types = {ldr["type"] for ldr in p["leaders"]}
        assert types == {"agent", "commander", "hero"}
        hero = next(ldr for ldr in p["leaders"] if ldr["type"] == "hero")
        assert hero["id"] == hero_id
        assert hero["locked"] is True


def test_player_data_exposes_home_position(client: TestClient) -> None:
    # T-0463: web-data sends ``PlayerState.home_position`` per seat (``homePosition``)
    # so the frontend M shortcut can centre on the home system without guessing
    # from planet data. Real ids: keleresm's home is system 94new / planet
    # mollprimusk; the seat's homePosition must be the tile holding that planet.
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "keleresm"}, {"faction_id": "sol"}]},
    )
    data = _web_data(client)
    by_faction = {p["faction"]: p for p in data["playerData"]}
    keleres = by_faction["keleresm"]
    assert keleres["planets"] == ["mollprimusk"]
    home_tile = next(
        pos
        for pos, tile in data["tileUnitData"].items()
        if "mollprimusk" in tile["planets"]
    )
    assert keleres["homePosition"] == home_tile
    sol = by_faction["sol"]
    sol_home_tile = next(
        pos
        for pos, tile in data["tileUnitData"].items()
        if "jord" in tile["planets"]
    )
    assert sol["homePosition"] == sol_home_tile


def test_factions_expose_starting_tech_choice(client: TestClient) -> None:
    factions = client.get("/factions").json()
    winnu = next(f for f in factions if f["id"] == "winnu")
    assert winnu["starting_tech_amount"] == 1
    assert len(winnu["starting_tech_options"]) == 8
    argent = next(f for f in factions if f["id"] == "argent")
    assert argent["starting_tech_amount"] == 2
    # Frakcja ze stałą tech nie ma wyboru.
    sol = next(f for f in factions if f["id"] == "sol")
    assert sol["starting_tech_amount"] == 0


def test_starting_tech_choice_applied(client: TestClient) -> None:
    # Argent wybiera 2 z [nm, st, ps].
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "argent", "starting_tech": ["nm", "ps"]}]},
    )
    p = _web_data(client)["playerData"][0]
    assert set(p["techs"]) == {"nm", "ps"}


def test_starting_tech_choice_validates_amount(client: TestClient) -> None:
    # Argent wymaga 2 — podanie 1 to błąd.
    resp = client.post(
        "/game/new",
        json={"players": [{"faction_id": "argent", "starting_tech": ["nm"]}]},
    )
    assert resp.status_code == 422


def test_starting_tech_choice_validates_option(client: TestClient) -> None:
    # 'amd' nie jest w opcjach Argenta.
    resp = client.post(
        "/game/new",
        json={"players": [{"faction_id": "argent", "starting_tech": ["nm", "amd"]}]},
    )
    assert resp.status_code == 422


def test_starting_tech_choice_is_deferred_to_the_setup_window(client: TestClient) -> None:
    # Quick-start bez wyboru: puste technologie i oczekujący wybór w oknie setupu
    # (RULES.md 45.4); domyślne pierwsze N opcji trafia dopiero do botów / „Skip setup".
    client.post("/game/new", json={"players": [{"faction_id": "winnu"}]})
    p = _web_data(client)["playerData"][0]
    assert p["techs"] == []
    state = client.get("/state").json()["state"]
    assert state["setup"]["stage"] == "HOME"
    assert state["setup"]["tech_pending"] == {"p1": 1}


def test_deepwrought_starts_without_tech(client: TestClient) -> None:
    # Deepwrought ma startingTechAmount=2, ale PUSTE opcje — wybór odroczony do gry
    # (RULES.md 16a). Setup nie może paść i startuje go BEZ technologii startowych.
    resp = client.post("/game/new", json={"players": [{"faction_id": "deepwrought"}]})
    assert resp.status_code == 200
    p = _web_data(client)["playerData"][0]
    assert p["techs"] == []


def test_ghost_home_system_off_board(client: TestClient) -> None:
    # Ghost: brama (sys 17) na slocie 301, prawdziwy dom (sys 51, planeta creuss) off-board.
    client.post("/game/new", json={"players": [{"faction_id": "ghost"}]})
    data = _web_data(client)
    tp = dict(entry.split(":") for entry in data["tilePositions"])
    assert tp.get("301") == "17"  # brama na slocie
    # Prawdziwy dom w rogu off-board (tr/br/bl) — kafelek 51.
    off = {pos: sid for pos, sid in tp.items() if pos in {"tr", "br", "bl", "tl"}}
    assert "51" in off.values()
    off_pos = next(pos for pos, sid in off.items() if sid == "51")
    # Flota + kontrola planety creuss są na kafelku off-board, nie na bramie.
    tile = data["tileUnitData"][off_pos]
    assert tile["space"].get("ghost")
    assert tile["planets"]["creuss"]["controlledBy"] == "ghost"


def test_crimson_home_system_off_board(client: TestClient) -> None:
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "crimson", "starting_tech": ["det"]}]},
    )
    data = _web_data(client)
    tp = dict(entry.split(":") for entry in data["tilePositions"])
    assert tp.get("301") == "94"  # brama The Sorrow
    off = {pos: sid for pos, sid in tp.items() if pos in {"tr", "br", "bl", "tl"}}
    assert "118" in off.values()


def test_ghost_and_crimson_corner_collision(client: TestClient) -> None:
    # Obaj startują na slotach mapujących się na 'tr' — drugi musi dostać inny róg.
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "ghost"},
                {"faction_id": "crimson", "starting_tech": ["det"]},
            ]
        },
    )
    data = _web_data(client)
    tp = dict(entry.split(":") for entry in data["tilePositions"])
    # "tl" zajmuje Wormhole Nexus (82a), więc rogi domowe to tylko tr/br/bl.
    assert tp.get("tl") == "82a"
    off = {pos for pos in tp if pos in {"tr", "br", "bl"}}
    assert len(off) == 2  # dwa różne rogi, bez nakładania


def test_web_data_faction_abilities(client: TestClient) -> None:
    """Panel gracza dostaje ID zdolności frakcji (``abilities``)."""
    client.post("/game/new", json={"players": [{"faction_id": "arborec"}]})
    data = _web_data(client)
    arborec = next(p for p in data["playerData"] if p["faction"] == "arborec")
    # Arborec ma zdolność Mitosis (z danych frakcji, nie z pamięci).
    assert "mitosis" in arborec["abilities"]


def test_web_data_faction_techs_researched_split(client: TestClient) -> None:
    """``factionTechs`` to wszystkie, ``notResearchedFactionTechs`` to niezbadane.

    Zbadany tech frakcyjny znika z ``notResearchedFactionTechs`` i pojawia się w
    ``techs`` (rack techów). Reguła rozdziału zgodna z frontendem (prop
    ``unresearched`` komponentu Tech).
    """
    client.post("/game/new", json={"players": [{"faction_id": "arborec"}]})
    # Na starcie żaden z techów frakcyjnych nie jest zbadany.
    data = _web_data(client)
    arborec = next(p for p in data["playerData"] if p["faction"] == "arborec")
    assert set(arborec["factionTechs"]) == {"bio", "lw2"}
    assert set(arborec["notResearchedFactionTechs"]) == {"bio", "lw2"}

    # God-Mode: zbadaj "bio".
    client.post("/player/p1/edit", json={"technologies": ["bio"]})
    data = _web_data(client)
    arborec = next(p for p in data["playerData"] if p["faction"] == "arborec")
    assert set(arborec["factionTechs"]) == {"bio", "lw2"}
    # "bio" zbadane -> tylko "lw2" niezbadane; "bio" w racku techów.
    assert arborec["notResearchedFactionTechs"] == ["lw2"]
    assert "bio" in arborec["techs"]


def test_web_data_breakthrough_for_te_faction(client: TestClient) -> None:
    """Frakcja z Thunder's Edge dostaje obiekt ``breakthrough`` ze stanem."""
    client.post("/game/new", json={"players": [{"faction_id": "arborec"}]})
    data = _web_data(client)
    arborec = next(p for p in data["playerData"] if p["faction"] == "arborec")
    bt = arborec["breakthrough"]
    assert bt is not None
    assert bt["breakthroughId"] == "arborecbt"
    # Start: zablokowany, niewyczerpany, bez odłożonych TG.
    assert bt["unlocked"] is False
    assert bt["exhausted"] is False
    assert bt["tradeGoodsStored"] == 0


def _set_private_hand(
    client: TestClient,
    player_id: str,
    *,
    action_cards: list[str] | None = None,
    secret_objectives: list[str] | None = None,
    promissory_notes: list[str] | None = None,
) -> None:
    """Wstrzykuje prywatną rękę gracza wprost do stanu (brak endpointu God-Mode dla ręki).

    Ręka (``private``) jest tajna i nie jest edytowalna przez ``/player/{id}/edit``;
    w teście sięgamy do serwisu stanu, by przygotować dane dla endpointu ręki.
    """
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    state = ctx.service.current_state().clone()
    player = state.players[player_id]
    if action_cards is not None:
        player.private.action_cards = list(action_cards)
    if secret_objectives is not None:
        player.private.secret_objectives = list(secret_objectives)
    if promissory_notes is not None:
        player.private.promissory_notes = list(promissory_notes)
    ctx.service.replace_state(state, label="test:hand")


def test_player_hand_returns_active_player_ids(client: TestClient) -> None:
    # Pasek ręki na mapie: endpoint zwraca JAWNE ID kart aktywnego gracza (tryb
    # lokalny, operator widzi wszystko). Domyślnie — aktywny gracz.
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "mentak"},
                {"faction_id": "sol"},
                {"faction_id": "hacan"},
            ]
        },
    )
    # Aktywny gracz w fazie strategii = red (p1). Wstrzyknij mu rękę.
    _set_private_hand(
        client,
        "p1",
        action_cards=["sabotage", "sabotage"],
        secret_objectives=["sb1"],
        promissory_notes=["ms"],
    )
    resp = client.get("/api/game/g/hand")
    assert resp.status_code == 200
    hand = resp.json()
    assert hand["actionCards"] == ["sabotage", "sabotage"]
    assert hand["secretObjectives"] == ["sb1"]
    assert hand["promissoryNotes"] == ["ms"]


def test_player_hand_explicit_player_param(client: TestClient) -> None:
    # Query param ``player`` wskazuje konkretnego gracza (nie aktywnego).
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]},
    )
    _set_private_hand(client, "p2", action_cards=["direct_hit"])
    resp = client.get("/api/game/g/hand", params={"player": "p2"})
    assert resp.status_code == 200
    assert resp.json()["actionCards"] == ["direct_hit"]


def test_player_hand_empty_when_no_player(client: TestClient) -> None:
    # Brak gracza do pokazania (pusty stan) → puste listy, nie błąd.
    resp = client.get("/api/game/g/hand", params={"player": "nope"})
    assert resp.status_code == 200
    assert resp.json() == {
        "actionCards": [],
        "secretObjectives": [],
        "promissoryNotes": [],
        "agendaPeek": [],
        "agendaPeekBottom": [],
        "revealedSecrets": {},
        "claimableObjectives": [],
    }


def test_set_player_hand_endpoint_populates_hand(client: TestClient) -> None:
    # God-Mode: ustawienie ręki przez endpoint zasila /hand (pasek ręki na mapie).
    client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}, {"faction_id": "hacan"}]},
    )
    finish_setup(client)
    # Ręka po setupie: jeden startowy tajny cel (R_objective_cards), reszta pusta.
    hand_before = client.get("/api/game/g/hand", params={"player": "p1"}).json()
    assert len(hand_before["secretObjectives"]) == 1
    resp = client.post(
        "/player/hand/set",
        json={
            "player_id": "p1",
            "action_cards": ["blitz", "sabo1", "coup"],
            "secret_objectives": ["btv", "ctr"],
            "promissory_notes": ["ms", "convoys"],
        },
    )
    assert resp.status_code == 200
    hand = client.get("/api/game/g/hand", params={"player": "p1"}).json()
    assert hand["actionCards"] == ["blitz", "sabo1", "coup"]
    assert hand["secretObjectives"] == ["btv", "ctr"]
    assert hand["promissoryNotes"] == ["ms", "convoys"]
    # Edycja jest w historii — Undo przywraca rękę sprzed edycji.
    client.post("/undo")
    hand_after = client.get("/api/game/g/hand", params={"player": "p1"}).json()
    assert hand_after == hand_before


def test_set_player_hand_partial_keeps_other_lists(client: TestClient) -> None:
    # Pominięta lista (None) zostaje bez zmian; podana — nadpisuje.
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    client.post(
        "/player/hand/set",
        json={"player_id": "p1", "action_cards": ["blitz"]},
    )
    client.post(
        "/player/hand/set",
        json={"player_id": "p1", "secret_objectives": ["btv"]},
    )
    hand = client.get("/api/game/g/hand", params={"player": "p1"}).json()
    assert hand["actionCards"] == ["blitz"]  # nienaruszone przez drugą edycję
    assert hand["secretObjectives"] == ["btv"]


# --- Setup HOME web-data (T-0593): home block, tech options, ready list ---------------------


def test_setup_home_payload_shows_viewer_home_and_drops_legacy_fields(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "winnu"}, {"faction_id": "sol"}]})
    setup = _web_data(client, viewer="p1")["gameState"]["setup"]
    assert setup["stage"] == "HOME"
    assert "custodiansPlaced" not in setup
    assert "stage1Hidden" not in setup and "stage2Hidden" not in setup
    assert setup["ready"] == []
    # Single-screen / host mode shows the current player's home block (here p1 = Winnu).
    home = setup["home"]
    assert [p["id"] for p in home["planets"]] == ["winnu"]
    assert home["planets"][0]["name"] == "Winnu"
    assert len(home["techOptions"]) == 8
    assert home["techAmount"] == 1
    assert home["techChosen"] == []
    assert home["ready"] is False
    assert home["placementKeys"] == ["infantry", "mech", "pds", "spacedock"]
    assert home["structureLimits"] == {"spacedock": 1, "pds": 2}
    assert set(home["placement"]) == {"winnu"}
    assert set(home["placement"]["winnu"]) == set(home["placementKeys"])
    assert "carrier" in home["spaceOnly"]
    assert "infantry" not in home["spaceOnly"]


def test_setup_home_puts_saar_floating_factory_in_space_only(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "saar"}]})
    home = _web_data(client, viewer="p1")["gameState"]["setup"]["home"]
    assert "spacedock" in home["spaceOnly"]
    assert home["placement"]["ragh"]["spacedock"] == 0


def test_setup_home_payload_hides_other_players_home_in_network_projection(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    host = "host-token-for-tests"
    client = api_client(
        create_app(
            registry=registry,
            store=EventStore(":memory:"),
            network=True,
            host_token=host,
        )
    )
    assert client.post(
        "/game/new", json={"players": [{"faction_id": "winnu"}, {"faction_id": "sol"}]}
    ).status_code == 200
    full = client.get("/state").json()["state"]
    seats = client.post("/network/seats", headers={SEAT_TOKEN_HEADER: host}).json()["seats"]
    tokens = {seat["player_id"]: seat["token"] for seat in seats}
    url = "/api/public/game/g/web-data"

    p2_setup = client.get(url, headers={SEAT_TOKEN_HEADER: tokens["p2"]}).json()[
        "gameState"
    ]["setup"]
    p2_home = p2_setup["home"]
    assert p2_home is not None
    assert [p["id"] for p in p2_home["planets"]] == ["jord"]
    assert p2_home["planets"][0]["name"] == "Jord"
    assert set(p2_home["placement"]) == {"jord"}
    assert p2_home["placement"]["jord"]["infantry"] == 5
    assert p2_home["placement"]["jord"]["spacedock"] == 1
    assert p2_home["techOptions"] == [] and p2_home["techAmount"] == 0
    assert p2_home["ready"] is False
    assert p2_setup["ready"] == []

    p1_setup = client.get(url, headers={SEAT_TOKEN_HEADER: tokens["p1"]}).json()[
        "gameState"
    ]["setup"]
    p1_home = p1_setup["home"]
    assert [p["id"] for p in p1_home["planets"]] == ["winnu"]
    assert "jord" not in p1_home["placement"]
    assert len(p1_home["techOptions"]) == 8 and p1_home["techAmount"] == 1

    # p1 chooses the secret, places Winnu's starting forces and picks a starting tech.
    candidate = full["players"]["p1"]["private"]["secret_candidates"][0]
    p1 = {SEAT_TOKEN_HEADER: tokens["p1"]}
    assert client.post(
        "/setup/secret",
        json={"player_id": "p1", "objective_id": candidate},
        headers=p1,
    ).status_code == 200
    assert client.post(
        "/setup/home",
        json={
            "player_id": "p1",
            "placement": {"winnu": {"infantry": 2, "pds": 1, "spacedock": 1}},
            "starting_tech": ["nm"],
        },
        headers=p1,
    ).status_code == 200

    p1_setup = client.get(url, headers=p1).json()["gameState"]["setup"]
    assert p1_setup["ready"] == ["p1"]
    assert p1_setup["home"]["ready"] is True
    assert p1_setup["home"]["techChosen"] == ["nm"]
    # techAmount is the remaining choice count from setup.tech_pending (now consumed).
    assert p1_setup["home"]["techAmount"] == 0
    assert p1_setup["home"]["placement"]["winnu"] == {
        "infantry": 2,
        "mech": 0,
        "pds": 1,
        "spacedock": 1,
    }
    # The other player still sees the public ready list, but only their own home block.
    p2_setup = client.get(url, headers={SEAT_TOKEN_HEADER: tokens["p2"]}).json()[
        "gameState"
    ]["setup"]
    assert p2_setup["ready"] == ["p1"]
    assert p2_setup["home"]["ready"] is False
    assert p2_setup["home"]["techChosen"] == []


def test_mentak_starts_without_corsair(client: TestClient) -> None:
    """Corsair (``mentak_cruiser3``) to jednostka z przełomu — nie od startu gry.

    Po setupie Mentak ma zwykłe Cruisery; Corsair dopiero po ``breakthrough_unlocked``.
    """
    client.post(
        "/game/new",
        json={
            "players": [
                {"faction_id": "mentak"},
                {"faction_id": "sol"},
                {"faction_id": "hacan"},
            ]
        },
    )
    data = _web_data(client)
    mentak = next(p for p in data["playerData"] if p["faction"] == "mentak")
    assert "mentak_cruiser3" not in mentak["unitsOwned"]
    assert "cruiser" in mentak["unitsOwned"]


def test_web_data_serialises_relics_placed_next_to_the_board(client: TestClient) -> None:
    """T-0187 review: a placed card (Luxarch Treatise) is public and reaches the viewer."""
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    state = client.get("/state").json()["state"]
    state["players"]["p1"]["placed_relics"] = ["absol_luxarchtreatise"]
    resp = client.put("/state", json=state)
    assert resp.status_code == 200, resp.text
    sol = next(p for p in _web_data(client)["playerData"] if p["faction"] == "sol")
    assert sol["placedRelics"] == ["absol_luxarchtreatise"]


def test_web_data_serialises_relic_copy_numbers(client: TestClient) -> None:
    """T-0245: each held copy of a repeated relic exposes its own number, in hand order."""
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    state = client.get("/state").json()["state"]
    state["players"]["p1"]["relics"] = ["shard", "codex", "shard"]
    state["players"]["p1"]["relic_copies"] = {"shard": [2, 3]}
    resp = client.put("/state", json=state)
    assert resp.status_code == 200, resp.text
    sol = next(p for p in _web_data(client)["playerData"] if p["faction"] == "sol")
    assert sol["relics"] == ["shard", "codex", "shard"]
    assert sol["relicCopies"] == {"shard": [2, 3]}


def test_web_data_has_no_relic_copy_numbers_without_copies(client: TestClient) -> None:
    client.post("/game/new", json={"players": [{"faction_id": "sol"}]})
    state = client.get("/state").json()["state"]
    state["players"]["p1"]["relics"] = ["codex"]
    resp = client.put("/state", json=state)
    assert resp.status_code == 200, resp.text
    sol = next(p for p in _web_data(client)["playerData"] if p["faction"] == "sol")
    assert sol["relics"] == ["codex"]
    # No numbered copy: the key is absent (an official game), not an empty mapping.
    assert "relicCopies" not in sol


def test_web_data_promises_and_debt_per_viewer(client: TestClient) -> None:
    """RULES.md 47.9: a third player sees that a private deal exists, its two players all of it."""
    factions = ("sol", "hacan", "letnev")
    client.post("/game/new", json={"players": [{"faction_id": f} for f in factions]})
    for private, count in ((False, 1), (True, 2)):
        response = client.post("/promises/give", json={
            "giver_id": "p1", "holder_id": "p2", "text": "peace", "tg": count, "private": private,
        })
        assert response.status_code == 200, response.text
    for viewer, text, hidden, own in (("p2", "peace", False, 2), ("p3", "", True, 0)):
        data = client.get(
            "/api/public/game/g/web-data", params={"viewing_player": viewer}
        ).json()
        public, secret = data["gameState"]["promises"]
        assert (public["text"], public["tg"], public["hidden"]) == ("peace", 1, False)
        assert (secret["text"], secret["tg"], secret["hidden"]) == (text, own, hidden)
        holder = next(p for p in data["playerData"] if p["faction"] == "hacan")
        (kinds,) = holder["debtTokens"].values()
        assert kinds == {"tg": 1, "commodities": 0}
        assert [k["tg"] for k in holder["privateDebtTokens"].values()] == ([own] if own else [])
