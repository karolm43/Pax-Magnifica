"""Gra sieciowa N1+N2 (RULES.md 44.2, 44.3): tokeny, role, projekcja per klient, brak wycieków."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.api.seats import SEAT_TOKEN_HEADER
from src.core.event_store import EventStore
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    Phase,
    PlayerState,
)
from src.core.registry import StaticDataRegistry
from src.core.visibility import HIDDEN_CARD, project_strict
from tests.setup_helpers import ApiClientFactory, enter_client

P2_SECRET = "zz_p2_private_card"
DECK_CARD = "zz_top_of_deck"
HOST = "host-token-for-tests"
REMOTE = {"X-Forwarded-For": "10.147.17.5"}  # gracz z innego komputera (np. ZeroTier) przez proxy


def _state() -> GameState:
    state = GameState(
        round_number=2,
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        rng_seed=12345,
        players={
            "p1": PlayerState(player_id="p1", faction="arborec", color="green"),
            "p2": PlayerState(player_id="p2", faction="sol", color="blue"),
        },
    )
    state.players["p1"].private.action_cards = ["zz_p1_card"]
    state.players["p2"].private.action_cards = [P2_SECRET]
    state.decks.action_card_deck = [DECK_CARD, "zz_second"]
    state.objectives.stage1_deck = ["zz_stage1"]
    return state


# --- core: projekcja ścisła -----------------------------------------------------------------


def test_project_strict_hides_hands_decks_and_seed() -> None:
    view = project_strict(_state(), "p1")
    assert view.players["p1"].private.action_cards == ["zz_p1_card"]
    assert view.players["p2"].private.action_cards == []
    assert view.players["p2"].hidden_card_counts["action_cards"] == 1
    assert view.decks.action_card_deck == [HIDDEN_CARD, HIDDEN_CARD]
    assert view.objectives.stage1_deck == [HIDDEN_CARD]
    assert view.rng_seed == 0


def test_project_strict_keeps_public_when_marker_but_hides_draft() -> None:
    """The "when" marker of a pending strategy card is table state; the owner's draft is not.

    Dropping the marker made ``action_cards.playability`` offer Coup d'Etat to a non-owner after
    its window had closed (fuzz seed 21/mixed, round 3).
    """
    from src.core import strategic_action
    from src.core.game_state import StrategyResolution
    from src.core.visibility import WHEN_FIRED_MARKER

    assert WHEN_FIRED_MARKER == strategic_action._WHEN_FIRED
    state = _state()
    pending = StrategyResolution(
        initiative=5, owner_id="p1", step="choose_free_players",
        draft={WHEN_FIRED_MARKER: True, "secret_choice": "x"},
    )
    state.pending_strategy = pending
    other = project_strict(state, "p2").pending_strategy
    assert other is not None and other.draft == {WHEN_FIRED_MARKER: True}
    owner = project_strict(state, "p1").pending_strategy
    assert owner is not None and owner.draft == pending.draft


def test_project_strict_observer_sees_no_hand() -> None:
    view = project_strict(_state(), None)
    assert all(not p.private.action_cards for p in view.players.values())


# --- API ------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture
def client(api_client: ApiClientFactory, registry: StaticDataRegistry) -> TestClient:
    return api_client(
        create_app(
            registry=registry,
            store=EventStore(":memory:"),
            initial_state=_state(),
            network=True,
            host_token=HOST,
        )
    )


def _tokens(client: TestClient) -> dict[str, str]:
    res = client.post("/network/seats", headers={SEAT_TOKEN_HEADER: HOST})
    assert res.status_code == 200
    return {s["player_id"]: s["token"] for s in res.json()["seats"]}


def _as(token: str) -> dict[str, str]:
    return {SEAT_TOKEN_HEADER: token}


def test_local_mode_is_unchanged(registry: StaticDataRegistry) -> None:
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=_state())
    local = enter_client(app)
    assert local.get("/network/me").json()["network"] is False
    assert P2_SECRET in local.get("/state").text  # operator widzi wszystko, jak dotąd


def test_no_token_is_401_but_public_data_works(client: TestClient) -> None:
    assert client.get("/state", headers=REMOTE).status_code == 401
    assert client.post("/turn/pass", headers=REMOTE).status_code == 401
    me = client.get("/network/me", headers=REMOTE).json()
    assert me["network"] is True and me["authenticated"] is False and me["host"] is False
    assert client.get("/state", headers={**_as("forged"), **REMOTE}).status_code == 401


def test_host_computer_needs_no_token(client: TestClient) -> None:
    me = client.get("/network/me").json()  # klient testów = ten komputer
    assert me["host"] is True and me["authenticated"] is True


def test_me_reports_seat(client: TestClient) -> None:
    token = _tokens(client)["p2"]
    me = client.get("/network/me", headers=_as(token)).json()
    assert (me["authenticated"], me["player_id"], me["host"]) == (True, "p2", False)


@pytest.mark.parametrize(
    "path",
    [
        "/state",
        "/api/public/game/local/web-data",
        "/api/public/game/local/web-data?viewing_player=p2",
        "/api/game/local/hand?player=p2",
        "/offers",
        "/history",
        "/history/activity",
        "/api/public/game/local/events",
        "/exploration",
        "/strategy/cards",
        "/tactical/battle",
        "/thunders-edge",
    ],
)
def test_nothing_leaks_to_other_player(client: TestClient, path: str) -> None:
    token = _tokens(client)["p1"]
    res = client.get(path, headers=_as(token))
    assert res.status_code == 200, res.text
    assert P2_SECRET not in res.text
    assert DECK_CARD not in res.text
    assert "12345" not in res.text or path.startswith("/history")


def test_exploration_pair_stays_with_the_explorer(client: TestClient) -> None:
    """User decision 2026-12-09: the Distant Suns pair is visible only to the exploring seat."""
    service = client.app.state.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    state.exploration = ExplorationState(
        player_id="p1",
        position="101",
        current=ExploreCurrent(
            planet="lodor",
            deck="industrial",
            card_id="aw1",
            candidates=["aw1", "aw2"],
        ),
    )
    service.replace_state(state, label="test:distant-suns")
    tokens = _tokens(client)
    watcher = client.get("/exploration", headers=_as(tokens["p2"]))
    assert watcher.status_code == 200, watcher.text
    view = watcher.json()
    assert view["active"] is True and view["current"] is None
    assert '"aw1"' not in watcher.text and '"aw2"' not in watcher.text
    mine = client.get("/exploration", headers=_as(tokens["p1"])).json()
    assert [c["cardId"] for c in mine["current"]["candidates"]] == ["aw1", "aw2"]


def test_own_hand_is_visible(client: TestClient) -> None:
    token = _tokens(client)["p1"]
    assert "zz_p1_card" in client.get("/api/game/local/hand", headers=_as(token)).text


def test_private_get_for_other_player_is_403(client: TestClient) -> None:
    token = _tokens(client)["p1"]
    res = client.get("/action-card/playable?player_id=p2", headers=_as(token))
    assert res.status_code == 403


def test_action_response_is_projected(client: TestClient) -> None:
    token = _tokens(client)["p1"]
    res = client.post("/turn/pass", headers=_as(token))
    assert res.status_code == 200, res.text
    assert P2_SECRET not in res.text and DECK_CARD not in res.text


def test_actor_comes_from_token_not_header(client: TestClient) -> None:
    token = _tokens(client)["p2"]
    # p2 podaje się za aktywnego p1 nagłówkiem X-Actor-Id — w sieci nagłówek jest ignorowany.
    res = client.post("/turn/pass", headers={**_as(token), ACTOR_HEADER: "p1"})
    assert res.status_code == 403


def test_player_cannot_use_god_mode(client: TestClient) -> None:
    token = _tokens(client)["p1"]
    assert client.post("/undo", headers=_as(token)).status_code == 403
    assert client.get("/network/seats", headers=_as(token)).status_code == 403
    assert client.post("/undo", headers=_as(HOST)).status_code == 200


def test_host_operator_sees_all_until_seated(client: TestClient) -> None:
    assert P2_SECRET in client.get("/state", headers=_as(HOST)).text
    res = client.post("/network/host-seat", json={"player_id": "p1"}, headers=_as(HOST))
    assert res.status_code == 200
    assert P2_SECRET not in client.get("/state", headers=_as(HOST)).text
    me = client.get("/network/me", headers=_as(HOST)).json()
    assert me["player_id"] == "p1" and me["host"] is True


def test_rotate_invalidates_old_link(client: TestClient) -> None:
    old = _tokens(client)["p2"]
    client.post("/network/seats/p2/rotate", headers=_as(HOST))
    assert client.get("/state", headers={**_as(old), **REMOTE}).status_code == 401
    assert client.get("/state", headers=_as(_tokens(client)["p2"])).status_code == 200


def test_websocket_requires_token_and_sends_own_projection(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws", headers=REMOTE) as ws:
        ws.receive_json()
    token = _tokens(client)["p1"]
    with client.websocket_connect(f"/ws?token={token}") as ws:
        first = ws.receive_json()
        players = first["state"]["players"]
        assert players["p1"]["private"]["action_cards"] == ["zz_p1_card"]
        assert players["p2"]["private"]["action_cards"] == []
        # Broadcast po akcji to tani sygnał zmiany (H10), bez stanu — nic nie wycieka;
        # projekcja per widz nadal dotyczy odpowiedzi HTTP i pierwszej koperty socketu.
        # Po akcji idą dwa sygnały: mapa (natychmiast) i zmiana stanu (po zwolnieniu locka).
        client.post("/turn/pass", headers=_as(token))
        assert ws.receive_json()["type"] == "map"
        pushed = ws.receive_json()
        assert pushed["type"] == "changed"
        assert P2_SECRET not in str(pushed)


def test_full_game_web_data_builds_for_every_seat(registry: StaticDataRegistry) -> None:
    """Prawdziwa gra (nowa gra przez API): web-data w projekcji ścisłej buduje się dla każdego
    miejsca i nie zawiera cudzych kart ani składu talii (zaślepki ``hidden``)."""
    client = enter_client(
        create_app(registry=registry, store=EventStore(":memory:"), network=True, host_token=HOST)
    )
    players = [{"faction_id": "sol"}, {"faction_id": "arborec"}, {"faction_id": "hacan"}]
    assert client.post("/game/new", json={"players": players}, headers=_as(HOST)).status_code == 200
    full = client.get("/state", headers=_as(HOST)).json()["state"]
    tokens = _tokens(client)
    for pid, token in tokens.items():
        res = client.get("/api/public/game/local/web-data", headers=_as(token))
        assert res.status_code == 200, res.text
        state = client.get("/state", headers=_as(token)).json()["state"]
        for other, player in full["players"].items():
            if other == pid:
                continue
            for card in player["private"]["action_cards"] + player["private"]["secret_candidates"]:
                quoted = f"\"{card}\""
                assert quoted not in res.text, (pid, card)
                assert quoted not in client.get("/state", headers=_as(token)).text, (pid, card)
        deck = state["decks"]["action_card_deck"]
        assert deck and set(deck) == {HIDDEN_CARD}
        assert len(deck) == len(full["decks"]["action_card_deck"])


# --- Lobby (RULES.md 44.6) ------------------------------------------------------------------


def test_closed_lobby_blocks_other_computers(registry: StaticDataRegistry) -> None:
    local = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert local.get("/state", headers=REMOTE).status_code == 403
    assert local.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).status_code == 403
    assert local.get("/factions", headers=REMOTE).status_code == 200  # dane statyczne jawne
    assert local.get("/state").status_code == 200  # ten komputer jak dotąd


def test_lobby_join_assign_and_play(registry: StaticDataRegistry) -> None:
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post("/lobby/open").json()["open"] is True
    joined = client.post("/lobby/join", json={"name": "  Ania  "}, headers=REMOTE).json()
    assert joined["name"] == "Ania"
    ania = {SEAT_TOKEN_HEADER: joined["token"], **REMOTE}
    lobby = client.get("/lobby", headers=ania).json()
    assert [m["name"] for m in lobby["members"]] == ["Ania"]
    assert lobby["addresses"] == []  # adresy hosta widzi tylko host
    assert client.get("/state", headers=ania).status_code == 200  # członek lobby, bez miejsca
    assert client.post("/turn/pass", headers=ania).status_code == 403  # nie siedzi przy stole

    players = [{"faction_id": "sol"}, {"faction_id": "arborec"}]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    res = client.post(
        "/lobby/assign", json={"assignments": {"p1": "host", "p2": joined["member_id"]}}
    )
    assert res.status_code == 200, res.text
    assert res.json()["members"][0]["player_id"] == "p2"
    me = client.get("/network/me", headers=ania).json()
    assert me["player_id"] == "p2" and me["name"] == "Ania"
    host_me = client.get("/network/me").json()
    assert host_me["player_id"] == "p1" and host_me["host"] is True
    # Host siedzi jako p1 — widzi tylko swoją rękę; Ania nie może God-Mode.
    assert client.post("/undo", headers=ania).status_code == 403


def test_kicked_member_loses_access(registry: StaticDataRegistry) -> None:
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open")
    joined = client.post("/lobby/join", json={"name": "Bartek"}, headers=REMOTE).json()
    client.post(f"/lobby/kick/{joined['member_id']}")
    res = client.get("/state", headers={SEAT_TOKEN_HEADER: joined["token"], **REMOTE})
    assert res.status_code == 401


def test_only_host_manages_lobby(registry: StaticDataRegistry) -> None:
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open")
    joined = client.post("/lobby/join", json={"name": "Ola"}, headers=REMOTE).json()
    ola = {SEAT_TOKEN_HEADER: joined["token"], **REMOTE}
    assert client.post("/lobby/close", headers=ola).status_code == 403
    assert client.get("/saves", headers=ola).status_code == 403
    assert client.post("/lobby/join", json={"name": " "}, headers=REMOTE).status_code == 422


# --- Wspólny szkic kreatora (lobby na żywo, RULES.md 44.5a) -------------------------------


def _slot(name: str, control: str = "HUMAN", **extra: object) -> dict[str, object]:
    base: dict[str, object] = {"name": name, "controlType": control, "factionId": ""}
    return {**base, "color": "", "seat": None, **extra}


def test_live_draft_guests_edit_only_own_slot(registry: StaticDataRegistry) -> None:
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    draft = {"slots": [_slot("Host"), _slot(""), _slot("", "BOT")], "mapString": "", "step": 0}
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 200, res.text
    assert res.json()["draft"]["owners"] == ["host", None, None]

    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    ania = {SEAT_TOKEN_HEADER: joined["token"], **REMOTE}
    view = client.get("/lobby", headers=ania).json()
    assert view["you"] == joined["member_id"]
    assert view["draft"]["owners"][1] == joined["member_id"]  # wolny slot człowieka
    assert view["draft"]["slots"][1]["name"] == "Ania"
    assert view["draft"]["ownerNames"][1] == "Ania"

    ok = client.patch("/lobby/draft", json={"slots": {"1": {"factionId": "sol"}}}, headers=ania)
    assert ok.status_code == 200, ok.text
    hacan = {"slots": {"0": {"factionId": "hacan"}}}
    other = client.patch("/lobby/draft", json=hacan, headers=ania)
    assert other.status_code == 403
    step = client.patch("/lobby/draft", json={"step": 2}, headers=ania)
    assert step.status_code == 403
    taken = client.patch("/lobby/draft", json={"slots": {"0": {"factionId": "sol"}}})
    assert taken.status_code == 422  # frakcja zajęta przez Anię
    host = client.patch("/lobby/draft", json={"step": 1, "slots": {"0": {"factionId": "hacan"}}})
    assert host.status_code == 200 and host.json()["draft"]["step"] == 1

    players = [{"faction_id": "hacan"}, {"faction_id": "sol"}, {"faction_id": "arborec"}]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    assert client.post("/lobby/seat").status_code == 200
    assert client.get("/network/me", headers=ania).json()["player_id"] == "p2"
    assert client.get("/network/me").json()["player_id"] == "p1"
    assert client.get("/network/seats").json()["host_home"] == "p1"


def test_new_lobby_forgets_old_guests(registry: StaticDataRegistry) -> None:
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open")
    joined = client.post("/lobby/join", json={"name": "Ola"}, headers=REMOTE).json()
    client.post("/lobby/open", json={"reset": True})
    res = client.get("/lobby", headers={SEAT_TOKEN_HEADER: joined["token"], **REMOTE})
    assert res.status_code == 200  # /lobby jest publiczne przy otwartym lobby…
    assert res.json()["members"] == []  # …ale Oli już w nim nie ma


# --- Setup startowy w sieci (RULES.md 45.3): tajne cele równocześnie, każdy widzi swoje -------


def test_network_setup_secrets_are_simultaneous_and_private(registry: StaticDataRegistry) -> None:
    app = create_app(
        registry=registry, store=EventStore(":memory:"), network=True, host_token=HOST
    )
    client = enter_client(app)
    players = {"players": [{"faction_id": "sol"}, {"faction_id": "arborec"}]}
    assert client.post("/game/new", json=players).status_code == 200
    full = client.get("/state").json()["state"]
    cards = {pid: full["players"][pid]["private"]["secret_candidates"] for pid in ("p1", "p2")}
    tokens = _tokens(client)
    url = "/api/public/game/x/web-data"

    p2 = {**_as(tokens["p2"]), **REMOTE}
    doc = client.get(url, headers=p2).json()
    setup = doc["gameState"]["setup"]
    assert setup["simultaneous"] is True
    assert setup["candidatesFor"] == "p2"
    assert setup["candidates"] == cards["p2"]
    assert setup["pending"] == ["p1", "p2"]
    # Id kart bywają krótkie ("te", "pe"), więc szukamy całego tokenu w cudzysłowie, nie podciągu.
    assert all(f"'{card}'" not in str(doc) for card in cards["p1"])
    assert {a["playerId"]: a["reason"] for a in doc["awaiting"]} == {
        "p1": "secret",
        "p2": "secret",
    }

    # p2 wybiera przed p1; cudzego wyboru zrobić nie może.
    pick = {"player_id": "p2", "objective_id": cards["p2"][0]}
    assert client.post("/setup/secret", json=pick, headers=p2).status_code == 200
    foreign = {"player_id": "p1", "objective_id": cards["p1"][0]}
    assert client.post("/setup/secret", json=foreign, headers=p2).status_code == 403
    setup = client.get(url, headers=p2).json()["gameState"]["setup"]
    assert setup["candidates"] == [] and setup["candidatesFor"] is None
    assert setup["pending"] == ["p1"]


def test_lobby_draft_carries_the_hosts_pax_choice(registry: StaticDataRegistry) -> None:
    """T-0084: the guest sees the host's PAX choice (and Shard copies) before the game starts."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    draft = {
        "slots": [_slot("Host"), _slot("")],
        "mapString": "",
        "step": 0,
        "pax": True,
        "paxShardCopies": 2,
    }
    res = client.put("/lobby/draft", json={"draft": draft})
    assert res.status_code == 200, res.text
    assert res.json()["draft"]["pax"] is True
    assert res.json()["draft"]["paxShardCopies"] == 2

    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    ania = {SEAT_TOKEN_HEADER: joined["token"], **REMOTE}
    view = client.get("/lobby", headers=ania).json()["draft"]
    assert (view["pax"], view["paxShardCopies"]) == (True, 2)  # the guest sees it too

    assert client.patch("/lobby/draft", json={"pax": False}, headers=ania).status_code == 403
    assert (
        client.patch("/lobby/draft", json={"paxShardCopies": 1}, headers=ania).status_code
        == 403
    )
    assert client.patch("/lobby/draft", json={"paxShardCopies": 9}).status_code == 422

    off = client.patch("/lobby/draft", json={"pax": False, "paxShardCopies": 1})
    assert off.status_code == 200, off.text
    assert off.json()["draft"]["pax"] is False
    assert off.json()["draft"]["paxShardCopies"] == 1

    # The game the host creates with the draft's PAX choice matches it.
    client.patch("/lobby/draft", json={"pax": True, "paxShardCopies": 2})
    game = client.post(
        "/game/new",
        json={
            "players": [{"faction_id": "hacan"}, {"faction_id": "sol"}],
            "pax": True,
            "pax_shard_copies": 2,
        },
    )
    assert game.status_code == 200, game.text
    decks = client.get("/state").json()["state"]["decks"]
    assert decks["content_set"] == "pax-1.0"
    assert decks["pax_shard_copies"] == 2


def test_host_swaps_player_numbers_with_owners(registry: StaticDataRegistry) -> None:
    """Host zmienia numer gracza: slot jedzie razem z osobą (właścicielem) i jej miejscem."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    draft = {"slots": [_slot("Host", seat=0), _slot("", seat=1)], "mapString": "", "step": 0}
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    ania = {SEAT_TOKEN_HEADER: joined["token"], **REMOTE}

    assert client.patch("/lobby/draft", json={"swap": [0, 1]}, headers=ania).status_code == 403
    res = client.patch("/lobby/draft", json={"swap": [0, 1]})
    assert res.status_code == 200, res.text
    view = res.json()["draft"]
    assert view["owners"] == [joined["member_id"], "host"]
    assert [s["name"] for s in view["slots"]] == ["Ania", "Host"]
    assert [s["seat"] for s in view["slots"]] == [1, 0]
    assert client.patch("/lobby/draft", json={"swap": [0, 7]}).status_code == 422


def test_draw_two_deal_guest_picks_only_from_own_offers(
    registry: StaticDataRegistry,
) -> None:
    """T-0469: the host deals two factions per seat; a guest may pick only one of
    their own two; a guest cannot deal (403); changing the pool clears offers."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    draft = {
        "slots": [_slot("Host", factionId="sol"), _slot(""), _slot("", "BOT")],
        "mapString": "",
        "step": 0,
        "factionPool": None,
        "drawTwo": True,
    }
    put = client.put("/lobby/draft", json={"draft": draft})
    assert put.status_code == 200, put.text
    assert put.json()["draft"]["factionPool"] is None
    assert put.json()["draft"]["drawTwo"] is True
    assert put.json()["draft"]["factionOffers"] == {}

    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    ania = {SEAT_TOKEN_HEADER: joined["token"], **REMOTE}

    assert client.post("/lobby/deal-factions", json={"seed": 7}, headers=ania).status_code == 403

    dealt = client.post("/lobby/deal-factions", json={"seed": 7})
    assert dealt.status_code == 200, dealt.text
    view = dealt.json()["draft"]
    offers = view["factionOffers"]
    assert set(offers) == {"0", "1", "2"}
    assert all(len(seat) == 2 for seat in offers.values())
    flat = [fid for seat in offers.values() for fid in seat]
    assert len(set(flat)) == len(flat)
    # A pre-deal pick that is no longer offered is cleared by the deal.
    assert view["slots"][0]["factionId"] in ("", *offers["0"])

    # The guest picks one of her own two (200) ...
    mine = offers["1"][0]
    picked = client.patch(
        "/lobby/draft", json={"slots": {"1": {"factionId": mine}}}, headers=ania
    )
    assert picked.status_code == 200, picked.text
    assert picked.json()["draft"]["slots"][1]["factionId"] == mine
    # ... a third faction, even one dealt to another seat, is refused (422).
    foreign = offers["0"][0]
    refused = client.patch(
        "/lobby/draft", json={"slots": {"1": {"factionId": foreign}}}, headers=ania
    )
    assert refused.status_code == 422, refused.text
    other_seat = client.patch(
        "/lobby/draft", json={"slots": {"1": {"factionId": offers["2"][1]}}}, headers=ania
    )
    assert other_seat.status_code == 422, other_seat.text
    # The guest cannot change the pool or the toggle either.
    pool_patch = client.patch("/lobby/draft", json={"factionPool": ["sol"]}, headers=ania)
    assert pool_patch.status_code == 403
    assert client.patch("/lobby/draft", json={"drawTwo": False}, headers=ania).status_code == 403

    # The host can redeal (same seed -> same deal).
    again = client.post("/lobby/deal-factions", json={"seed": 7})
    assert again.status_code == 200, again.text
    assert again.json()["draft"]["factionOffers"] == offers

    # Changing the pool clears the offers; so does toggling draw-two off.
    pool = sorted(
        fid for fid, faction in registry.factions.items() if faction.is_playable
    )[:8]
    changed = client.patch("/lobby/draft", json={"factionPool": pool})
    assert changed.status_code == 200, changed.text
    assert changed.json()["draft"]["factionPool"] == pool
    assert changed.json()["draft"]["factionOffers"] == {}
    client.post("/lobby/deal-factions", json={"seed": 3})
    off = client.patch("/lobby/draft", json={"drawTwo": False})
    assert off.status_code == 200, off.text
    assert off.json()["draft"]["factionOffers"] == {}
    # With draw-two off there is nothing to deal.
    assert client.post("/lobby/deal-factions", json={"seed": 3}).status_code == 422


# --- Lobby chat + settings log (T-0470) ----------------------------------------------------


def _lobby_log(client: TestClient, headers: dict[str, str], after: int = 0) -> list[dict]:
    res = client.get(f"/lobby/chat?after={after}", headers=headers)
    assert res.status_code == 200, res.text
    return res.json()["messages"]


def test_lobby_chat_members_exchange_and_system_log(registry: StaticDataRegistry) -> None:
    """T-0470: two lobby members exchange messages; joins, host settings, kick/leave
    appear as system entries with a stable code; strangers cannot post or read."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    draft = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0}
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200

    ania = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    bartek = client.post("/lobby/join", json={"name": "Bartek"}, headers=REMOTE).json()
    ania_h = {SEAT_TOKEN_HEADER: ania["token"], **REMOTE}
    bartek_h = {SEAT_TOKEN_HEADER: bartek["token"], **REMOTE}

    joined = [m for m in _lobby_log(client, bartek_h) if m["code"] == "member_joined"]
    assert [(m["kind"], m["params"]) for m in joined] == [
        ("system", {"name": "Ania"}),
        ("system", {"name": "Bartek"}),
    ]

    seq_before = client.get("/lobby", headers=ania_h).json()["chat_seq"]
    posted = client.post("/lobby/chat", json={"text": "  hello lobby  "}, headers=ania_h)
    assert posted.status_code == 200, posted.text
    chat = [m for m in posted.json()["messages"] if m["kind"] == "chat"]
    assert [(m["sender"], m["text"]) for m in chat] == [("Ania", "hello lobby")]
    assert client.get("/lobby", headers=bartek_h).json()["chat_seq"] > seq_before
    # The second member reads only what is new after ``seq``.
    fresh = _lobby_log(client, bartek_h, after=seq_before)
    assert [(m["kind"], m["sender"], m["text"]) for m in fresh] == [
        ("chat", "Ania", "hello lobby")
    ]
    assert _lobby_log(client, bartek_h, after=fresh[-1]["seq"]) == []

    # Bounds: over-long and empty texts are refused, nothing appended.
    seq_now = client.get("/lobby", headers=ania_h).json()["chat_seq"]
    assert client.post("/lobby/chat", json={"text": "x" * 501}, headers=ania_h).status_code == 422
    assert client.post("/lobby/chat", json={"text": "   "}, headers=ania_h).status_code == 422
    assert client.get("/lobby", headers=ania_h).json()["chat_seq"] == seq_now

    # Strangers (no / forged token) can neither post nor read.
    assert client.post("/lobby/chat", json={"text": "hi"}, headers=REMOTE).status_code == 401
    forged = {SEAT_TOKEN_HEADER: "forged", **REMOTE}
    assert client.post("/lobby/chat", json={"text": "hi"}, headers=forged).status_code == 401
    assert client.get("/lobby/chat", headers=REMOTE).status_code == 401

    # A host map change yields exactly one system entry; a guest cannot change it;
    # re-sending the same value adds nothing.
    changed = client.patch("/lobby/draft", json={"mapString": "6p-random"})
    assert changed.status_code == 200, changed.text
    fresh = _lobby_log(client, bartek_h, after=seq_now)
    assert [(m["code"], m["params"]) for m in fresh] == [
        ("map_changed", {"mapString": "6p-random"})
    ]
    seq_now = fresh[-1]["seq"]
    guest_map = client.patch("/lobby/draft", json={"mapString": "other"}, headers=ania_h)
    assert guest_map.status_code == 403
    assert client.patch("/lobby/draft", json={"mapString": "6p-random"}).status_code == 200
    assert _lobby_log(client, bartek_h, after=seq_now) == []

    # Kick and leave are logged; a kicked member loses access at once.
    assert client.post(f"/lobby/kick/{bartek['member_id']}").status_code == 200
    kicked = _lobby_log(client, ania_h, after=seq_now)
    assert [(m["code"], m["params"]) for m in kicked] == [("member_kicked", {"name": "Bartek"})]
    kicked_post = client.post("/lobby/chat", json={"text": "still here?"}, headers=bartek_h)
    assert kicked_post.status_code == 401
    seq_now = kicked[-1]["seq"]
    assert client.post("/lobby/leave", headers=ania_h).status_code == 200
    left = [m for m in _lobby_log(client, {}, after=seq_now) if m["code"] == "member_left"]
    assert [(m["kind"], m["params"]) for m in left] == [("system", {"name": "Ania"})]

    # Starting the game drops the lobby log.
    players = [{"faction_id": "sol"}, {"faction_id": "arborec"}]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    assert client.post("/lobby/seat").status_code == 200
    assert _lobby_log(client, {}) == []


def test_lobby_chat_player_count_and_deal_are_logged(registry: StaticDataRegistry) -> None:
    """T-0470: a PUT that changes the player count and a faction deal are system lines."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    two = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0, "drawTwo": True}
    assert client.put("/lobby/draft", json={"draft": two}).status_code == 200
    three = {**two, "slots": [_slot("Host"), _slot(""), _slot("", "BOT")]}
    assert client.put("/lobby/draft", json={"draft": three}).status_code == 200
    counts = [m for m in _lobby_log(client, {}) if m["code"] == "player_count_changed"]
    assert [m["params"] for m in counts] == [{"playerCount": 3}]

    assert client.post("/lobby/deal-factions", json={"seed": 1}).status_code == 200
    dealt = _lobby_log(client, {}, after=counts[-1]["seq"])
    assert [(m["kind"], m["code"], m["params"]) for m in dealt] == [
        ("system", "factions_dealt", {})
    ]


def test_lobby_chat_log_is_bounded(registry: StaticDataRegistry) -> None:
    """T-0470: the lobby log keeps only the last 200 entries; seqs keep growing."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    for i in range(205):
        res = client.post("/lobby/chat", json={"text": f"m{i}"})
        assert res.status_code == 200, res.text
    messages = _lobby_log(client, {})
    assert len(messages) == 200
    assert messages[0]["seq"] == 6 and messages[-1]["seq"] == 205
    assert messages[0]["text"] == "m5"
    assert client.get("/lobby").json()["chat_seq"] == 205


def test_lobby_draft_settings_events_diff() -> None:
    """T-0470 unit: ``settings_events`` diffs host fields, coalesces, ignores setup."""
    from src.api.lobby_draft import settings_events

    before = {"slots": [{}], "mapString": "", "pax": False, "drawTwo": False}
    after = {"slots": [{}, {}], "mapString": "6p", "pax": False, "drawTwo": True}
    assert settings_events(before, after) == [
        {"kind": "system", "code": "player_count_changed", "params": {"playerCount": 2}},
        {"kind": "system", "code": "map_changed", "params": {"mapString": "6p"}},
        {"kind": "system", "code": "draw_two_changed", "params": {"drawTwo": True}},
    ]
    assert settings_events(before, dict(before)) == []
    assert settings_events(None, after) == []
