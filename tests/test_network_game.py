"""Gra sieciowa N1+N2 (RULES.md 44.2, 44.3): tokeny, role, projekcja per klient, brak wycieków."""

from __future__ import annotations

from typing import Any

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
        "slots": [
            _slot("Host", factionId="sol"),
            _slot(""),
            _slot("", "BOT", startingTech=["zz_tech"]),
        ],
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
    # T-0511: the deal response is projected per caller — the host sees only
    # his own seat's offers. The full deal lives server-side only.
    full_offers = client.app.state.ctx.seats.draft_view()["factionOffers"]  # type: ignore[attr-defined]
    assert set(full_offers) == {"0", "1", "2"}
    assert all(len(seat) == 2 for seat in full_offers.values())
    flat = [fid for seat in full_offers.values() for fid in seat]
    assert len(set(flat)) == len(flat)
    assert view["factionOffers"] == {"0": full_offers["0"]}
    offers = full_offers
    # A pre-deal pick that is no longer offered is cleared by the deal.
    assert view["slots"][0]["factionId"] in ("", *offers["0"])
    # A bot seat takes its first offer at deal time (T-0473/T-0511: the pick is
    # server-side now, since no client may read the bot seat's offers) and its
    # starting tech resets with the faction, as the old room helper did.
    assert view["slots"][2]["factionId"] == offers["2"][0]
    assert view["slots"][2]["startingTech"] == []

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

    # The host can redeal (same seed -> same deal; his view stays own-seat only).
    again = client.post("/lobby/deal-factions", json={"seed": 7})
    assert again.status_code == 200, again.text
    assert again.json()["draft"]["factionOffers"] == {"0": offers["0"]}
    assert client.app.state.ctx.seats.draft_view()["factionOffers"] == offers  # type: ignore[attr-defined]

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


def test_draw_two_offers_are_secret_per_seat(registry: StaticDataRegistry) -> None:
    """T-0511: each seat (host included) sees only its own offers in every lobby
    view; spectators and unseated callers see none; a draft PATCH cannot rewrite
    the offers for anyone."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    draft = {
        "slots": [_slot("Host"), _slot(""), _slot("", "BOT")],
        "mapString": "",
        "step": 0,
        "factionPool": None,
        "drawTwo": True,
    }
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    ania = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    ania_h = {SEAT_TOKEN_HEADER: ania["token"], **REMOTE}

    assert client.post("/lobby/deal-factions", json={"seed": 7}).status_code == 200
    full = client.app.state.ctx.seats.draft_view()["factionOffers"]  # type: ignore[attr-defined]
    assert set(full) == {"0", "1", "2"}

    # Host: only his own seat (slot 0), even though he dealt the offers.
    host_view = client.get("/lobby").json()
    assert host_view["draft"]["factionOffers"] == {"0": full["0"]}
    # Seat B (Ania, slot 1): only hers — no host or bot offers leak.
    ania_view = client.get("/lobby", headers=ania_h).json()
    assert ania_view["draft"]["factionOffers"] == {"1": full["1"]}
    assert not set(full["0"]) & set(ania_view["draft"]["factionOffers"].get("1", []))
    # Unseated/anonymous remote caller: the lobby is public, the offers are not.
    anon_view = client.get("/lobby", headers=REMOTE).json()
    assert anon_view["draft"]["factionOffers"] == {}

    # Attempt 2: the view publishes only a per-seat picked boolean (no ids) so
    # the room can name unpicked seats; Ania's pick flips just her seat.
    assert host_view["draft"]["factionPicked"] == {"0": False, "1": False, "2": True}
    picked = client.patch(
        "/lobby/draft", json={"slots": {"1": {"factionId": full["1"][0]}}}, headers=ania_h
    )
    assert picked.status_code == 200, picked.text
    assert picked.json()["draft"]["factionPicked"] == {"0": False, "1": True, "2": True}
    assert full["1"][0] not in str(client.get("/lobby").json()["draft"]["factionOffers"])

    # Neither the host nor a guest can rewrite offers through the draft PATCH,
    # and the internal server-deal marker is not client-sendable either.
    forged = {"factionOffers": {"1": ["sol", "hacan"]}}
    assert client.patch("/lobby/draft", json=forged).status_code == 422
    assert client.patch("/lobby/draft", json=forged, headers=ania_h).status_code == 422
    step_before = client.get("/lobby").json()["draft"]["step"]
    assert (
        client.patch("/lobby/draft", json={"__serverDeal": True, "step": 9}).status_code
        == 422
    )
    assert client.get("/lobby").json()["draft"]["step"] == step_before
    assert client.app.state.ctx.seats.draft_view()["factionOffers"] == full  # type: ignore[attr-defined]

    # A spectator of the started game still gets no offers.
    picks = [full[str(i)][0] for i in range(3)]
    players = [{"faction_id": fid} for fid in picks]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    assert client.post("/lobby/seat").status_code == 200
    watch = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE).json()
    watcher = {SEAT_TOKEN_HEADER: watch["token"], **REMOTE}
    spectator_view = client.get("/lobby", headers=watcher).json()
    assert spectator_view["draft"]["factionOffers"] == {}


def test_draw_two_start_refused_until_every_human_picked(
    registry: StaticDataRegistry,
) -> None:
    """T-0511 attempt 2: with a deal live, POST /game/new refuses (422, naming the
    seat) while a human seat's faction is missing/random or not one of its
    offers — instead of setup silently drawing a random faction. Bots exempt."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    draft = {
        "slots": [_slot("Host"), _slot("Ania"), _slot("", "BOT")],
        "mapString": "",
        "step": 0,
        "factionPool": None,
        "drawTwo": True,
    }
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    ania = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    ania_h = {SEAT_TOKEN_HEADER: ania["token"], **REMOTE}
    assert client.post("/lobby/deal-factions", json={"seed": 7}).status_code == 200
    full = client.app.state.ctx.seats.draft_view()["factionOffers"]  # type: ignore[attr-defined]

    def start(players: list[dict[str, object]]) -> Any:
        return client.post("/game/new", json={"players": players})

    # Ania (seat 1) would start with the bot seat's faction — not one of hers.
    refused = start(
        [
            {"faction_id": full["0"][0]},
            {"faction_id": full["2"][0]},
            {"faction_id": full["2"][0]},
        ]
    )
    assert refused.status_code == 422, refused.text
    assert "Ania has not picked a faction yet" in refused.json()["detail"]
    assert client.get("/state").json()["state"]["players"] == {}

    # Host (seat 0) has not picked either (random = None): refused, naming him.
    refused = start(
        [{"faction_id": None}, {"faction_id": full["1"][0]}, {"faction_id": full["2"][0]}]
    )
    assert refused.status_code == 422, refused.text
    assert "Host has not picked a faction yet" in refused.json()["detail"]

    # Everyone picked from their own offers → the start goes through.
    assert (
        client.patch(
            "/lobby/draft", json={"slots": {"1": {"factionId": full["1"][0]}}}, headers=ania_h
        ).status_code
        == 200
    )
    assert (
        client.patch(
            "/lobby/draft", json={"slots": {"0": {"factionId": full["0"][1]}}}
        ).status_code
        == 200
    )
    started = start(
        [
            {"faction_id": full["0"][1]},
            {"faction_id": full["1"][0]},
            {"faction_id": full["2"][0]},
        ]
    )
    assert started.status_code == 200, started.text


# --- Lobby chat + settings log (T-0470) ----------------------------------------------------


def _lobby_log(
    client: TestClient, headers: dict[str, str], after: int = 0
) -> list[dict[str, Any]]:
    res = client.get(f"/lobby/chat?after={after}", headers=headers)
    assert res.status_code == 200, res.text
    messages: list[dict[str, Any]] = res.json()["messages"]
    return messages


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


# --- Spectator watch (T-0471) ---------------------------------------------------------------


def test_watch_before_start_is_422(registry: StaticDataRegistry) -> None:
    """T-0471: nobody may watch a game that has not started (no players yet)."""
    app = create_app(registry=registry, store=EventStore(":memory:"), network=True, host_token=HOST)
    client = enter_client(app)
    res = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE)
    assert res.status_code == 422, res.text
    assert "token" not in res.json()


def test_spectator_token_is_observer_only_and_cannot_act(client: TestClient) -> None:
    """T-0471: a watch token opens the redacted observer view; every mutation refuses it."""
    service = client.app.state.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    state.players["p2"].private.secret_objectives = ["zz_p2_secret_obj"]
    state.players["p2"].private.promissory_notes = ["zz_p2_note"]
    service.replace_state(state, label="test:spectator")

    res = client.post("/lobby/watch", json={"name": "  Watcher "}, headers=REMOTE)
    assert res.status_code == 200, res.text
    watch = res.json()
    assert (watch["name"], watch["spectator"]) == ("Watcher", True)
    assert watch["token"]
    watcher = {SEAT_TOKEN_HEADER: watch["token"], **REMOTE}

    me = client.get("/network/me", headers=watcher).json()
    assert (me["spectator"], me["player_id"], me["authenticated"]) == (True, None, True)

    # The observer projection: no other player's hand, secret objective or held note.
    for path in ("/state", "/api/public/game/local/web-data"):
        doc = client.get(path, headers=watcher)
        assert doc.status_code == 200, doc.text
        for secret in (P2_SECRET, "zz_p1_card", "zz_p2_secret_obj", "zz_p2_note", DECK_CARD):
            assert secret not in doc.text, (path, secret)
    # Private GETs for another player refuse outright.
    assert client.get("/action-card/playable?player_id=p2", headers=watcher).status_code == 403

    # No mutation: game actions, host ops and lobby party routes all refuse the spectator.
    assert client.post("/turn/pass", headers=watcher).status_code == 403
    assert client.post("/undo", headers=watcher).status_code == 403
    assert client.post("/game/new", json={"players": []}, headers=watcher).status_code == 403
    assert client.post("/network/seats", headers=watcher).status_code == 403
    assert client.post("/lobby/chat", json={"text": "hi"}, headers=watcher).status_code == 403
    assert client.patch("/lobby/draft", json={"step": 1}, headers=watcher).status_code == 403
    # Attempt 2: leaving releases the watch token (the one lobby action a
    # spectator may take) — afterwards the token is dead.
    assert client.post("/lobby/leave", headers=watcher).status_code == 200
    assert client.get("/state", headers=watcher).status_code == 401
    assert client.get("/lobby").json()["spectators"] == 0


def test_spectator_private_views_are_empty(client: TestClient) -> None:
    """T-0471 attempt 2 (privacy): hand/offers/transactions/thunders-edge give a
    spectator nothing private — never the active player's view. Positive
    controls (the active seat / host) prove the data really is there."""
    from src.core.game_state import PendingOffer

    service = client.app.state.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    state.players["p2"].private.secret_objectives = ["zz_p2_secret_obj"]
    state.players["p2"].private.promissory_notes = ["zz_p2_note"]
    state.players["p1"].trade_goods = 7
    state.pending_offers = [
        PendingOffer(
            id="zz_offer",
            player_id="p1",
            event="zz_event",
            moment="when",
            hook_seq=0,
            label="zz_offer_label",
        )
    ]
    service.replace_state(state, label="test:spectator-views")

    p1 = _as(_tokens(client)["p1"])
    host = _as(HOST)
    watch = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE).json()
    watcher = {SEAT_TOKEN_HEADER: watch["token"], **REMOTE}

    # Positive controls: the data exists for its owner / the host operator.
    assert "zz_p1_card" in client.get("/api/game/local/hand", headers=p1).text
    assert "zz_offer" in client.get("/offers", headers=p1).text
    assert client.get("/transactions/state", headers=p1).json()["partners"]
    assert client.get("/thunders-edge", headers=host).json()["payment"]["tradeGoods"] == 7

    # Hand: empty lists, no fallback to the active player.
    hand = client.get("/api/game/local/hand", headers=watcher)
    assert hand.status_code == 200, hand.text
    body = hand.json()
    assert body["actionCards"] == [] and body["secretObjectives"] == []
    assert body["promissoryNotes"] == [] and body["agendaPeek"] == []
    assert body["revealedSecrets"] == {} and body["claimableObjectives"] == []
    for secret in ("zz_p1_card", P2_SECRET, "zz_p2_secret_obj", "zz_p2_note"):
        assert secret not in hand.text

    # Offers: none (``offers_view(None)`` would list everyone's otherwise).
    offers = client.get("/offers", headers=watcher)
    assert offers.status_code == 200, offers.text
    assert offers.json()["offers"] == []
    assert "zz_offer" not in offers.text

    # Transactions: an empty state, not the active player's table partners.
    tx = client.get("/transactions/state", headers=watcher)
    assert tx.status_code == 200, tx.text
    view = tx.json()
    assert view["tables"] == [] and view["partners"] == []
    assert view["myPlanets"] == [] and view["dealPlayers"] == []

    # Thunder's Edge: board facts stay, but no payment wallet is handed over.
    te = client.get("/thunders-edge", headers=watcher)
    assert te.status_code == 200, te.text
    payment = te.json()["payment"]
    assert payment["tradeGoods"] == 0 and payment["commodities"] == 0
    assert payment["resources"] == {} and payment["influence"] == {}


def test_watch_dedupes_resent_token_and_caps_spectators(client: TestClient) -> None:
    """T-0471 attempt 2: re-sending a watch token returns the same spectator;
    beyond ``MAX_SPECTATORS`` new watchers are refused (422)."""
    from src.api.seats import MAX_SPECTATORS

    first = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE)
    assert first.status_code == 200, first.text
    again = client.post(
        "/lobby/watch",
        json={"name": "Watcher", "token": first.json()["token"]},
        headers=REMOTE,
    )
    assert again.status_code == 200, again.text
    assert again.json()["member_id"] == first.json()["member_id"]
    assert again.json()["token"] == first.json()["token"]
    assert client.get("/lobby").json()["spectators"] == 1

    for index in range(MAX_SPECTATORS - 1):
        res = client.post("/lobby/watch", json={"name": f"W{index}"}, headers=REMOTE)
        assert res.status_code == 200, res.text
    assert client.get("/lobby").json()["spectators"] == MAX_SPECTATORS
    full = client.post("/lobby/watch", json={"name": "Late"}, headers=REMOTE)
    assert full.status_code == 422, full.text
    # ... but the watcher already in still gets back in (dedup beats the cap).
    back = client.post(
        "/lobby/watch",
        json={"name": "Watcher", "token": first.json()["token"]},
        headers=REMOTE,
    )
    assert back.status_code == 200, back.text
    assert back.json()["member_id"] == first.json()["member_id"]


def test_watch_after_game_end_is_422(client: TestClient) -> None:
    """T-0471 attempt 2 nit: a finished game cannot be newly watched."""
    service = client.app.state.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    state.winner_id = "p1"
    service.replace_state(state, label="test:spectator-ended")
    res = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE)
    assert res.status_code == 422, res.text


def test_spectator_not_counted_as_player_and_listed(registry: StaticDataRegistry) -> None:
    """T-0471: watchers inflate neither seats nor bots; lobby/listing show the count."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    draft = {"slots": [_slot("Host"), _slot("")], "mapString": "random", "step": 0}
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()

    players = [{"faction_id": "sol"}, {"faction_id": "arborec"}]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    assignments = {"assignments": {"p1": "host", "p2": joined["member_id"]}}
    assert client.post("/lobby/assign", json=assignments).status_code == 200

    watch = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE)
    assert watch.status_code == 200, watch.text
    assert client.post("/lobby/watch", json={"name": "Second"}, headers=REMOTE).status_code == 200

    view = client.get("/lobby").json()
    assert view["spectators"] == 2
    assert [m["name"] for m in view["members"]] == ["Ania"]  # watchers are not members
    assert view["draft"]["owners"] == ["host", joined["member_id"]]  # ... nor slot owners

    entry = client.get("/lobbies").json()["lobbies"][0]
    assert entry["spectators"] == 2
    assert entry["seats"] == [{"kind": "human"}, {"kind": "human"}]
    assert (entry["players"], entry["bots"], entry["capacity"]) == (2, 0, 2)
    assert entry["map_kind"] == "random"
    assert entry["vps_to_win"] == 10
    assert isinstance(entry["round"], int) and entry["phase"]
    assert entry["last_move_at"] and "T" in entry["last_move_at"]
    assert "pok" in entry["tags"] and "thunders_edge" in entry["tags"]

    # The host can throw a spectator out; their token dies at once.
    watcher = {SEAT_TOKEN_HEADER: watch.json()["token"], **REMOTE}
    assert client.get("/state", headers=watcher).status_code == 200
    assert client.post(f"/lobby/kick/{watch.json()['member_id']}").status_code == 200
    assert client.get("/state", headers=watcher).status_code == 401
    assert client.get("/lobby").json()["spectators"] == 1


def test_spectator_survives_seat_registry_roundtrip() -> None:
    """T-0471 unit: a watch token persists in the seats JSON and resolves seatless."""
    from src.api.seats import SeatRegistry

    seats = SeatRegistry(network=True)
    watcher = seats.watch("Watcher")
    restored = SeatRegistry(saved=seats.to_json())
    identity = restored.resolve(watcher.token, local=False)
    assert identity is not None
    assert (identity.spectator, identity.player_id, identity.member_id) == (
        True,
        None,
        watcher.member_id,
    )
    assert restored.spectator_count() == 1
    assert restored.members() == []  # a spectator is never a lobby member
