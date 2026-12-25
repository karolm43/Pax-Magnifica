"""Gra sieciowa N1+N2 (RULES.md 44.2, 44.3): tokeny, role, projekcja per klient, brak wycieków."""

from __future__ import annotations

import json
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.api.routers.network import own_ad
from src.api.seats import SEAT_TOKEN_HEADER, SeatRegistry
from src.core.event_store import EventStore
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    Phase,
    PlayerState,
    ReactionPause,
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
        # Po akcji idą dwa sygnały, oba po zwolnieniu locka: zmiana stanu, potem mapa (T-0895).
        client.post("/turn/pass", headers=_as(token))
        pushed = [ws.receive_json(), ws.receive_json()]
        assert [message["type"] for message in pushed] == ["changed", "map"]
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


def _seated_guest(registry: StaticDataRegistry) -> tuple[TestClient, dict[str, str]]:
    """A running network game of the host (p1) and Ania (p2); returns her join answer."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open")
    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    players = [{"faction_id": "sol"}, {"faction_id": "arborec"}]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    seated = client.post(
        "/lobby/assign", json={"assignments": {"p1": "host", "p2": joined["member_id"]}}
    )
    assert seated.status_code == 200, seated.text
    return client, joined


def test_rotate_then_kick_ends_both_links(registry: StaticDataRegistry) -> None:
    """T-0895: the new link belongs to the same person, so a kick ends it too."""
    client, joined = _seated_guest(registry)
    old = joined["token"]
    assert client.post("/network/seats/p2/rotate").status_code == 200
    new = _tokens(client)["p2"]

    def status(token: str) -> int:
        return client.get("/state", headers={**_as(token), **REMOTE}).status_code

    assert new != old
    assert (status(old), status(new)) == (401, 200)
    lobby = client.get("/lobby").json()
    assert lobby["members"][0]["player_id"] == "p2"  # still Ania's seat, not a stranger's
    client.post(f"/lobby/kick/{joined['member_id']}")
    assert (status(old), status(new)) == (401, 401)


def test_kick_after_two_rotations_and_a_reload() -> None:
    registry = SeatRegistry(network=True, now=lambda: 0.0)
    member = registry.join("Ania")
    registry.bind({"p2": member.member_id})
    first = registry.rotate("p2")
    loaded = SeatRegistry(network=True, now=lambda: 0.0, saved=registry.to_json())
    second = loaded.rotate("p2")
    assert loaded.resolve(first) is None
    seated = loaded.resolve(second)
    assert seated is not None and seated.member_id == member.member_id
    loaded.kick(member.member_id)
    assert loaded.resolve(second) is None


def _seats_of_a_running_game() -> tuple[SeatRegistry, dict[str, str]]:
    """Host p1, Ania p2, Bartek p3, a bot p4; the host opened the invitations, so every seat has
    a link. Returns the member ids by name."""
    seats = SeatRegistry(network=True, now=lambda: 0.0)
    slots = [_slot("Host"), _slot(""), _slot(""), _slot("Bot", "BOT")]
    seats.set_draft({"slots": slots, "mapString": "", "step": 0})
    members = {name: seats.join(name).member_id for name in ("Ania", "Bartek")}
    seats.bind_from_draft()
    seats.mark_game_started()
    seats.seat_tokens(["p1", "p2", "p3", "p4"])
    return seats, members


def _reload(
    seats: SeatRegistry, *, old_code: bool, rotated: dict[str, str] | None = None
) -> SeatRegistry:
    """The registry after a restart; ``old_code`` = the file as written before T-0895, where
    ``rotated`` seats have a new link and their players still the old one."""
    file = json.loads(seats.to_json())
    if old_code:
        del file["links_follow_members"]
        file["seats"].update(rotated or {})
    return SeatRegistry(
        network=True, now=lambda: 0.0, saved=json.dumps(file), game_in_progress=True
    )


def test_a_link_rotated_by_the_old_code_is_repaired_and_ends_with_a_kick() -> None:
    """Attempt 2: the draft says whose seat it is, so the player keeps the new link."""
    seats, members = _seats_of_a_running_game()
    links = seats.existing_seat_tokens(["p1", "p2", "p3", "p4"])
    old, new = links["p2"], "link-rotated-by-the-old-code"
    loaded = _reload(seats, old_code=True, rotated={"p2": new})
    for registry in (loaded, _reload(loaded, old_code=False)):  # repaired for good
        ania = registry.resolve(new)
        assert ania is not None
        assert (ania.player_id, ania.member_id) == ("p2", members["Ania"])
        assert registry.resolve(old) is None  # possibly leaked: dead, also for the lobby
        for player_id in ("p1", "p3", "p4"):  # the host, the other guest and the bot
            other = registry.resolve(links[player_id])
            assert other is not None and other.player_id == player_id
        registry.kick(members["Ania"])
        assert registry.resolve(new) is None and registry.resolve(old) is None


def test_old_links_without_a_known_owner() -> None:
    """Attempt 2: invited LAN seats stay; a rotated link nobody can claim expires."""
    invited = SeatRegistry(network=True, now=lambda: 0.0)
    links = invited.seat_tokens(["p1", "p2"])
    invited.mark_game_started()
    loaded = _reload(invited, old_code=True)
    assert loaded.existing_seat_tokens(["p1", "p2"]) == links

    # Seated without the setup draft, and the seat of Ania rotated: nobody knows whose it is.
    seats = SeatRegistry(network=True, now=lambda: 0.0)
    ania, bartek = seats.join("Ania"), seats.join("Bartek")
    seats.bind({"p1": "host", "p2": ania.member_id, "p3": bartek.member_id})
    seats.mark_game_started()
    links = seats.seat_tokens(["p1", "p2", "p3"])
    loaded = _reload(seats, old_code=True, rotated={"p2": "rotated"})
    assert loaded.resolve("rotated") is None
    without_seat = loaded.resolve(ania.token)
    assert without_seat is not None and without_seat.player_id is None  # not back in the seat
    assert loaded.existing_seat_tokens(["p1", "p3"]) == {"p1": links["p1"], "p3": links["p3"]}


def test_a_lan_file_is_repaired_once() -> None:
    """Attempt 3: a LAN server never hears of a host account. The first start still finishes the
    repair, so the invitations the host sends afterwards survive the next start."""
    seats = SeatRegistry(network=True, now=lambda: 0.0)
    ania = seats.join("Ania", account_id=5)  # logged in, but the table has no host account
    seats.bind({"p1": "host", "p2": ania.member_id})
    seats.mark_game_started()
    seats.seat_tokens(["p1", "p2", "p3"])
    first = _reload(seats, old_code=True, rotated={"p2": "rotated"})
    assert first.resolve("rotated") is None
    assert json.loads(first.to_json())["links_follow_members"] is True
    invited = first.seat_tokens(["p1", "p2", "p3"])
    second = _reload(first, old_code=False)
    assert second.existing_seat_tokens(["p1", "p2", "p3"]) == invited


@pytest.mark.parametrize("host_blocked", [False, True])
def test_a_repair_that_was_interrupted_goes_on_at_the_next_start(host_blocked: bool) -> None:
    """Attempt 3: a table of the hub is loaded, saved and stopped before its host is named."""
    host_id, waiting_id = 7, 9
    seats = SeatRegistry(network=True, now=lambda: 0.0, account_table=True)
    seats.set_host_account(host_id)
    host = seats.join("Alice", account_id=host_id)
    seats.set_draft({"slots": [_slot("Alice")], "mapString": "", "step": 0})
    waiting = seats.join("Dave", account_id=waiting_id)
    seats.bind_from_draft()
    seats.mark_game_started()
    file = json.loads(seats.to_json())
    del file["links_follow_members"]
    file["seats"]["p1"] = "rotated"
    saved = json.dumps(file)

    def start(raw: str, *, blocked: bool) -> SeatRegistry:
        return SeatRegistry(
            network=True, now=lambda: 0.0, saved=raw, account_table=True, game_in_progress=True,
            invalid_account_ids=lambda ids: {host_id} & set(ids) if blocked else set(),
        )

    interrupted = start(saved, blocked=host_blocked)
    half_done = interrupted.to_json()
    assert json.loads(half_done)["links_follow_members"] is False
    again = start(half_done, blocked=False)  # the blocked member is no longer in the file
    again.set_host_account(host_id)
    assert json.loads(again.to_json())["links_follow_members"] is True
    seated = again.resolve("rotated")
    if host_blocked:
        assert seated is None
    else:
        assert seated is not None and seated.member_id == host.member_id
        again.kick(host.member_id)
        assert again.resolve("rotated") is None
    assert again.resolve(host.token) is None
    guest = again.resolve(waiting.token)
    assert guest is not None and guest.player_id is None


def test_only_files_of_the_old_code_are_repaired() -> None:
    """A link the host gives to a friend on a freed seat never becomes a waiting guest's."""
    seats, members = _seats_of_a_running_game()
    waiting = seats.join("Cyd")
    seats.kick(members["Ania"])  # the draft now names Cyd for the free seat
    friend = seats.seat_tokens(["p1", "p2", "p3", "p4"])["p2"]
    loaded = _reload(seats, old_code=False)
    seated, guest = loaded.resolve(friend), loaded.resolve(waiting.token)
    assert seated is not None and (seated.player_id, seated.member_id) == ("p2", None)
    assert guest is not None and guest.member_id == waiting.member_id


def test_a_refused_seating_changes_nothing(registry: StaticDataRegistry) -> None:
    """T-0895: an unknown member anywhere in the list is refused before the first seat is set."""
    client, joined = _seated_guest(registry)
    seats = client.app.state.ctx.seats  # type: ignore[attr-defined]
    before = seats.to_json()
    refused = client.post(
        "/lobby/assign",
        json={"assignments": {"p2": "host", "p1": joined["member_id"], "p3": "nobody"}},
    )
    assert refused.status_code == 422, refused.text
    with pytest.raises(ValueError, match="Unknown lobby member"):
        seats.bind({"p2": "host", "p1": joined["member_id"], "p3": "nobody"})
    assert seats.to_json() == before


def test_a_watch_link_belongs_to_one_account() -> None:
    """T-0895: a login takes over its own link, nobody else's, and a block ends every role."""
    registry = SeatRegistry(network=True, now=lambda: 0.0)
    anonymous = registry.watch("Ola")
    mine = registry.watch("Ola", token=anonymous.token, account_id=1)
    assert (mine.member_id, mine.account_id) == (anonymous.member_id, 1)
    other = registry.watch("Ewa", token=anonymous.token, account_id=2)
    assert other.member_id != mine.member_id and other.account_id == 2
    seat = registry.join("Ola", account_id=1)  # sits at the table and watches in another tab

    assert registry.kick_account(1) is True
    assert registry.resolve(mine.token) is None
    assert registry.resolve(seat.token) is None
    assert registry.resolve(other.token) is not None


@pytest.mark.parametrize("path", ["/turn/end", "/test/boom"])
def test_an_expired_window_is_announced_by_a_refused_request(
    registry: StaticDataRegistry, path: str
) -> None:
    """T-0895: the request that closes a window tells the others, refused (403) or crashed."""
    state = _state()
    state.reaction_pause = ReactionPause(
        key="k1",
        event="strategic_action",
        moment="when",
        label="a strategic action is announced",
        opened_at=0.0,
        eligible=["p2"],
    )
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=state,
        now=lambda: 100_000.0,
    )

    @app.post("/test/boom")
    async def _boom() -> None:
        raise RuntimeError("boom")

    client = enter_client(app)
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # the first envelope
        if path == "/test/boom":
            with pytest.raises(RuntimeError, match="boom"):
                client.post(path)
        else:
            assert client.post(path, headers={ACTOR_HEADER: "p2"}).status_code == 403
        # The chat line ends the wait: without the announcement it would be the first message.
        client.post(
            "/chat/send", json={"player_id": "p1", "text": "hi"}, headers={ACTOR_HEADER: "p1"}
        )
        for expected in ("changed", "map", "chat"):
            assert ws.receive_json()["type"] == expected
    assert client.get("/state").json()["state"]["reaction_pause"] is None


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
        "p1": "setup",
        "p2": "setup",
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

    # T-0533 (R44.5c): PAX is fixed once the lobby opened — even the host cannot
    # flip it mid-lobby; the draft keeps the creator's choice.
    off = client.patch("/lobby/draft", json={"pax": False, "paxShardCopies": 1})
    assert off.status_code == 422, off.text
    assert "fixed when the lobby opened" in off.json()["detail"]
    kept = client.get("/lobby", headers=ania).json()["draft"]
    assert (kept["pax"], kept["paxShardCopies"]) == (True, 2)

    # The game the host creates with the draft's PAX choice matches it.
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
    assert decks["content_set"] == "pax-1.1"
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
    # server-side now, since no client may read the bot seat's offers). An old
    # draft's legacy startingTech key is ignored and left untouched (T-0624).
    assert view["slots"][2]["factionId"] == offers["2"][0]
    assert view["slots"][2]["startingTech"] == ["zz_tech"]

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

    # T-0533 (R44.5c): the pool and the draw-two toggle are fixed once the lobby
    # opened — the host can neither change the pool (which used to clear the
    # offers) nor toggle draw-two off mid-lobby; the deal stays live.
    pool = sorted(
        fid for fid, faction in registry.factions.items() if faction.is_playable
    )[:8]
    changed = client.patch("/lobby/draft", json={"factionPool": pool})
    assert changed.status_code == 422, changed.text
    assert client.app.state.ctx.seats.draft_view()["factionOffers"] == offers  # type: ignore[attr-defined]
    off = client.patch("/lobby/draft", json={"drawTwo": False})
    assert off.status_code == 422, off.text
    assert client.app.state.ctx.seats.draft_view()["factionOffers"] == offers  # type: ignore[attr-defined]
    # With draw-two off there is nothing to deal (a fresh lobby whose creator
    # left it off — mid-lobby it can no longer be toggled, per above).
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    plain = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0, "drawTwo": False}
    assert client.put("/lobby/draft", json={"draft": plain}).status_code == 200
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
    """T-0470/T-0533: the player count is fixed once the lobby opened, so a
    count-changing PUT is refused (422, no log line); a faction deal is logged."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    two = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0, "drawTwo": True}
    assert client.put("/lobby/draft", json={"draft": two}).status_code == 200
    three = {**two, "slots": [_slot("Host"), _slot(""), _slot("", "BOT")]}
    refused = client.put("/lobby/draft", json={"draft": three})
    assert refused.status_code == 422, refused.text
    counts = [m for m in _lobby_log(client, {}) if m["code"] == "player_count_changed"]
    assert counts == []

    assert client.post("/lobby/deal-factions", json={"seed": 1}).status_code == 200
    dealt = _lobby_log(client, {}, after=0)
    dealt = [m for m in dealt if m["code"] == "factions_dealt"]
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


def test_lobby_chat_persists_through_chatlog_and_seq_never_decreases(
    registry: StaticDataRegistry,
) -> None:
    """T-0513: the lobby log runs on ``core.chat.ChatLog`` — player and system
    lines interleave in seq order, the stored meta parses back through
    ``ChatLog``, and ``chat_seq`` never decreases across a clear/reload."""
    from src.api.routers.network import LOBBY_CHAT_META_KEY
    from src.core import chat as core_chat

    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    client.post("/lobby/open", json={"reset": True})
    draft = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0}
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    assert client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).status_code == 200
    assert client.post("/lobby/chat", json={"text": "hello"}).status_code == 200
    assert client.patch("/lobby/draft", json={"mapString": "6p-random"}).status_code == 200
    assert client.post("/lobby/chat", json={"text": "again"}).status_code == 200

    messages = _lobby_log(client, {})
    assert [(m["seq"], m["kind"], m["sender"], m["text"], m["code"]) for m in messages] == [
        (1, "system", None, None, "member_joined"),
        (2, "chat", "Host", "hello", None),
        (3, "system", None, None, "map_changed"),
        (4, "chat", "Host", "again", None),
    ]
    assert [m["params"] for m in messages if m["kind"] == "system"] == [
        {"name": "Ania"},
        {"mapString": "6p-random"},
    ]

    # The persisted store is a ChatLog: a fresh parse restores every line.
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    stored = core_chat.ChatLog.from_json(ctx.service.get_meta(LOBBY_CHAT_META_KEY))
    assert [m.seq for m in stored.messages] == [1, 2, 3, 4]
    assert [(m.kind, m.text, m.code) for m in stored.messages] == [
        ("system", None, "member_joined"),
        ("chat", "hello", None),
        ("system", None, "map_changed"),
        ("chat", "again", None),
    ]
    assert stored.last_seq == client.get("/lobby").json()["chat_seq"] == 4

    # A lobby reset clears the lines but chat_seq must not go backwards.
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    assert _lobby_log(client, {}) == []
    assert client.get("/lobby").json()["chat_seq"] == 4
    posted = client.post("/lobby/chat", json={"text": "after reset"})
    assert posted.status_code == 200, posted.text
    assert [(m["seq"], m["text"]) for m in posted.json()["messages"]] == [(5, "after reset")]


def test_lobby_chat_migrates_pre_chatlog_store_on_load(
    registry: StaticDataRegistry,
) -> None:
    """T-0513: a lobby log written by the old forked JSON store (``{"seq",
    "messages"}`` envelope) loads onto ``ChatLog`` with its seq high-water
    intact, and new lines continue from there."""
    from src.api.routers.network import LOBBY_CHAT_META_KEY
    from src.core import chat as core_chat

    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    ctx = client.app.state.ctx  # type: ignore[attr-defined]
    old_store = {
        "seq": 7,
        "messages": [
            {
                "seq": 6,
                "kind": "chat",
                "sender": "Ania",
                "text": "old line",
                "code": None,
                "params": {},
                "at": 1.0,
            },
            {
                "seq": 7,
                "kind": "system",
                "sender": None,
                "text": None,
                "code": "member_joined",
                "params": {"name": "Bo"},
                "at": 2.0,
            },
        ],
    }
    ctx.service.set_meta(LOBBY_CHAT_META_KEY, json.dumps(old_store))

    messages = _lobby_log(client, {})
    assert [(m["seq"], m["kind"], m["sender"], m["text"], m["code"]) for m in messages] == [
        (6, "chat", "Ania", "old line", None),
        (7, "system", None, None, "member_joined"),
    ]
    assert client.get("/lobby").json()["chat_seq"] == 7

    posted = client.post("/lobby/chat", json={"text": "new line"})
    assert posted.status_code == 200, posted.text
    assert [m["seq"] for m in posted.json()["messages"]] == [6, 7, 8]
    # After the first save through ChatLog the store parses back as a ChatLog.
    stored = core_chat.ChatLog.from_json(ctx.service.get_meta(LOBBY_CHAT_META_KEY))
    assert [(m.seq, m.kind, m.text, m.code) for m in stored.messages] == [
        (6, "chat", "old line", None),
        (7, "system", None, "member_joined"),
        (8, "chat", "new line", None),
    ]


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


def test_watch_non_ascii_token_is_not_500(client: TestClient) -> None:
    """API schema fuzz (T-0754): a non-ASCII wrong token after a real spectator is no match."""
    first = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE)
    assert first.status_code == 200, first.text
    # JSON-escaped on purpose: httpx's json= encoder cannot carry lone surrogates.
    payload = (
        r'{"name": "p \udb61\udef85\uda03\udf0c\u00ef\u00f1\u00f0\ud95e\udcd8", '
        r'"token": ":\u0003O\u00ba\u00edG\u00f8\ud876\udf0aO\u00c8\u0015'
        r'\udab6\udfae\udbbc\udf389\ud973\ude81\u00e6\ud81e\ude8c\u00d9\u00df'
        r'\u0091\u00f6\u00b8\u5cc7L\u0083\u00dcd"}'
    )
    res = client.post(
        "/lobby/watch",
        content=payload,
        headers={**REMOTE, "Content-Type": "application/json"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["member_id"] != first.json()["member_id"]
    assert client.get("/lobby").json()["spectators"] == 2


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
    # T-0512: sol/arborec are base factions — the game's tags carry neither
    # pok nor thunders_edge (they are not read from the server's global list).
    assert entry["tags"] == []

    # The host can throw a spectator out; their token dies at once.
    watcher = {SEAT_TOKEN_HEADER: watch.json()["token"], **REMOTE}
    assert client.get("/state", headers=watcher).status_code == 200
    assert client.post(f"/lobby/kick/{watch.json()['member_id']}").status_code == 200
    assert client.get("/state", headers=watcher).status_code == 401
    assert client.get("/lobby").json()["spectators"] == 1


def test_spectator_survives_seat_registry_roundtrip() -> None:
    """T-0471 unit: a watch token persists in the seats JSON and resolves seatless."""
    from src.api.seats import SeatRegistry

    seats = SeatRegistry(network=True, now=time.time)
    watcher = seats.watch("Watcher")
    restored = SeatRegistry(saved=seats.to_json(), now=time.time)
    identity = restored.resolve(watcher.token, local=False)
    assert identity is not None
    assert (identity.spectator, identity.player_id, identity.member_id) == (
        True,
        None,
        watcher.member_id,
    )
    assert restored.spectator_count() == 1
    assert restored.members() == []  # a spectator is never a lobby member


# --- Lobby lifecycle guards (T-0512) ---------------------------------------------------------


def _started_lobby_client(registry: StaticDataRegistry) -> tuple[TestClient, Any]:
    """An open lobby whose game has started (host + one joined guest, seated)."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    draft = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0}
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    guest = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE).json()
    players = [{"faction_id": "sol"}, {"faction_id": "arborec"}]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    assert client.post("/lobby/seat").status_code == 200
    guest_h = {SEAT_TOKEN_HEADER: guest["token"], **REMOTE}
    return client, guest_h


def test_join_chat_and_draft_edits_refused_after_start(
    registry: StaticDataRegistry,
) -> None:
    """T-0512: once the game has players, joining, lobby chat and draft edits
    (PUT/PATCH/deal) answer 409 with a player-facing message, and the
    pre-start happy paths still worked (setup above)."""
    client, guest_h = _started_lobby_client(registry)

    join = client.post("/lobby/join", json={"name": "Late"}, headers=REMOTE)
    assert join.status_code == 409, join.text
    assert "already started" in join.json()["detail"]
    assert "token" not in join.json()

    chat = client.post("/lobby/chat", json={"text": "good luck"}, headers=guest_h)
    assert chat.status_code == 409, chat.text
    assert "lobby chat is closed" in chat.json()["detail"]

    draft = {"slots": [_slot("Host")], "mapString": "", "step": 0}
    put = client.put("/lobby/draft", json={"draft": draft})
    assert put.status_code == 409, put.text
    assert "draft is locked" in put.json()["detail"]
    patch = client.patch("/lobby/draft", json={"step": 2}, headers=guest_h)
    assert patch.status_code == 409, patch.text
    deal = client.post("/lobby/deal-factions", json={"seed": 1})
    assert deal.status_code == 409, deal.text


def test_warm_server_new_lobby_is_open_until_its_game_starts(
    registry: StaticDataRegistry,
) -> None:
    """T-0512 attempt 2 (BLOCKER): "started" follows the LOBBY lifecycle, not
    raw players. On a warm server (a previous game exists) the host's fresh
    lobby (``/lobby/open`` reset) accepts draft PUT, join and chat; only once
    THIS lobby's game is created do they lock with 409."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    # Warm the server with a previous game (no lobby involved).
    warm = [{"faction_id": "sol"}, {"faction_id": "arborec"}]
    assert client.post("/game/new", json={"players": warm}).status_code == 200

    opened = client.post("/lobby/open", json={"reset": True})
    assert opened.status_code == 200, opened.text
    assert opened.json()["game_started"] is False  # new lobby, old game aside

    draft = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0}
    put = client.put("/lobby/draft", json={"draft": draft})
    assert put.status_code == 200, put.text  # attempt 1 locked this with 409

    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE)
    assert joined.status_code == 200, joined.text
    ania_h = {SEAT_TOKEN_HEADER: joined.json()["token"], **REMOTE}
    assert client.post("/lobby/chat", json={"text": "hi"}, headers=ania_h).status_code == 200
    assert client.post("/lobby/chat", json={"text": "host here"}).status_code == 200

    # Starting THIS lobby's game locks join/chat/draft again.
    assert client.post("/game/new", json={"players": warm}).status_code == 200
    assert client.get("/lobby").json()["game_started"] is True
    assert client.post("/lobby/join", json={"name": "Late"}, headers=REMOTE).status_code == 409
    assert client.post("/lobby/chat", json={"text": "late"}, headers=ania_h).status_code == 409
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 409
    assert client.patch("/lobby/draft", json={"step": 1}).status_code == 409


def _legacy_blob_client(
    registry: StaticDataRegistry, state: GameState, seat_tokens: dict[str, str]
) -> TestClient:
    """An app resumed from a pre-flag seats blob (no ``game_started`` field)."""
    from src.api.context import SEATS_META_KEY

    store = EventStore(":memory:")
    blob = {"network": True, "host_token": HOST, "seats": seat_tokens, "members": []}
    store.set_meta(SEATS_META_KEY, json.dumps(blob))
    app = create_app(
        registry=registry, store=store, initial_state=state, network=True, host_token=HOST
    )
    return enter_client(app)


def test_legacy_blob_with_running_game_loads_started(
    registry: StaticDataRegistry,
) -> None:
    """T-0512 attempt 3: a pre-flag blob resumed with its running game infers
    ``game_started`` on load (players and/or seat bindings), so join/chat/
    draft PUT answer 409 instead of staying open — and the next save would
    persist the inferred ``true`` rather than cementing ``false``."""
    client = _legacy_blob_client(registry, _state(), {"p1": "tok-p1", "p2": "tok-p2"})
    assert client.get("/lobby").json()["game_started"] is True
    assert (
        client.post("/lobby/join", json={"name": "Late"}, headers=REMOTE).status_code == 409
    )
    assert client.post("/lobby/chat", json={"text": "hi"}).status_code == 409
    draft = {"slots": [_slot("Host")], "mapString": "", "step": 0}
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 409

    # Inference also holds at the registry level via the players source alone
    # (no bindings in the blob, the caller passes game_in_progress).
    from src.api.seats import SeatRegistry

    bare = SeatRegistry(saved='{"network": true}', now=time.time, game_in_progress=True)
    assert bare.game_started is True
    bound = SeatRegistry(
        saved='{"network": true, "seats": {"p1": "tok"}}', now=time.time
    )
    assert bound.game_started is True
    explicit = SeatRegistry(
        saved='{"network": true, "game_started": false, "seats": {"p1": "tok"}}',
        now=time.time,
        game_in_progress=True,
    )
    assert explicit.game_started is False  # an explicit field always wins


def test_legacy_blob_without_game_loads_open(registry: StaticDataRegistry) -> None:
    """T-0512 attempt 3: a pre-flag blob with no running game (no players, no
    seat bindings) loads as not started — draft PUT, join and chat succeed."""
    client = _legacy_blob_client(registry, GameState(), {})
    assert client.get("/lobby").json()["game_started"] is False
    draft = {"slots": [_slot("Host"), _slot("")], "mapString": "", "step": 0}
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    joined = client.post("/lobby/join", json={"name": "Ania"}, headers=REMOTE)
    assert joined.status_code == 200, joined.text
    ania_h = {SEAT_TOKEN_HEADER: joined.json()["token"], **REMOTE}
    assert client.post("/lobby/chat", json={"text": "hi"}, headers=ania_h).status_code == 200

    from src.api.seats import SeatRegistry

    fresh = SeatRegistry(saved='{"network": true}', now=time.time)
    assert fresh.game_started is False


def test_corrupted_lobby_log_is_409_not_500_and_host_resets(
    registry: StaticDataRegistry,
) -> None:
    """T-0512: a damaged lobby-chat meta answers a clear 409 on every lobby
    read/write (never 500); the host's reset (``/lobby/open`` with ``reset``)
    clears it and the lobby works again."""
    from src.api.routers.network import LOBBY_CHAT_META_KEY

    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    ctx = client.app.state.ctx  # type: ignore[attr-defined]

    for garbage in ("{not json", '{"seq": 1, "messages": [{"kind": "chat"}]}'):
        ctx.service.set_meta(LOBBY_CHAT_META_KEY, garbage)
        lobby = client.get("/lobby")
        assert lobby.status_code == 409, lobby.text
        assert "damaged" in lobby.json()["detail"]
        assert client.get("/lobby/chat").status_code == 409
        assert client.post("/lobby/chat", json={"text": "hi"}).status_code == 409
        assert client.post("/lobby/join", json={"name": "Late"}, headers=REMOTE).status_code == 409

        reset = client.post("/lobby/open", json={"reset": True})
        assert reset.status_code == 200, reset.text
        assert client.get("/lobby/chat").json()["messages"] == []
        assert client.post("/lobby/chat", json={"text": "fresh"}).status_code == 200


def test_lobby_log_kindless_and_bare_list_are_409(
    registry: StaticDataRegistry,
) -> None:
    """T-0513 attempt 2: T-0512's lobby criteria restored in full — an envelope
    entry with a missing (or non-string) ``kind`` and a bare-list lobby payload
    are corrupted (409 on the lobby), not clean chat lines. The host reset clears."""
    from src.api.routers.network import LOBBY_CHAT_META_KEY

    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    ctx = client.app.state.ctx  # type: ignore[attr-defined]

    kindless = (
        '{"seq": 1, "messages": [{"seq": 1, "sender": "Ania", "text": "hi", "at": 1.0}]}'
    )
    bad_kind = (
        '{"seq": 1, "messages": [{"seq": 1, "kind": 42, "sender": "Ania",'
        ' "text": "hi", "at": 1.0}]}'
    )
    bare_list = '[{"seq": 1, "sender": "Ania", "text": "hi", "at": 1.0}]'
    for garbage in (kindless, bad_kind, bare_list):
        ctx.service.set_meta(LOBBY_CHAT_META_KEY, garbage)
        assert client.get("/lobby").status_code == 409
        assert client.get("/lobby/chat").status_code == 409
        assert client.post("/lobby/chat", json={"text": "hi"}).status_code == 409

        reset = client.post("/lobby/open", json={"reset": True})
        assert reset.status_code == 200, reset.text
        assert client.get("/lobby").status_code == 200
        assert client.get("/lobby/chat").json()["messages"] == []


def test_corrupted_seats_blob_loads_as_fresh_registry() -> None:
    """T-0512 unit: a broken seats JSON (bad JSON / half-written rows) never
    raises — the registry starts fresh and the host can reset the lobby."""
    from src.api.seats import SeatRegistry

    broken = SeatRegistry(saved="{not json", now=time.time)
    assert broken.members() == [] and broken.spectator_count() == 0
    half = SeatRegistry(
        saved='{"members": [{"member_id": "m1"}, {"nope": true}], '
        '"spectators": [{"token": "t"}], "draft": 42}',
        now=time.time,
    )
    assert half.members() == [] and half.spectator_count() == 0
    assert half.draft_view() is None


def test_map_string_length_cap(registry: StaticDataRegistry) -> None:
    """T-0512: an over-long ``mapString`` is 422 on the draft PUT and PATCH
    (and keeps the old draft); a normal map string still goes through."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    huge = "1 " * 600  # 1200 chars, past the 1000 cap
    draft = {"slots": [_slot("Host")], "mapString": huge, "step": 0}
    put = client.put("/lobby/draft", json={"draft": draft})
    assert put.status_code == 422, put.text
    assert "too long" in put.json()["detail"]
    assert client.get("/lobby").json()["draft"] is None

    ok = {"slots": [_slot("Host")], "mapString": "random", "step": 0}
    assert client.put("/lobby/draft", json={"draft": ok}).status_code == 200
    patch = client.patch("/lobby/draft", json={"mapString": huge})
    assert patch.status_code == 422, patch.text
    assert client.get("/lobby").json()["draft"]["mapString"] == "random"


def test_new_game_request_map_string_is_bounded(registry: StaticDataRegistry) -> None:
    """T-0512: the ``NewGameRequest`` schema itself caps ``map_string``
    (direct model validation, so the cap — not some later core rejection —
    is what fails), and the endpoint answers 422 for an over-long value."""
    from pydantic import ValidationError

    from src.api.schemas import NewGameRequest

    with pytest.raises(ValidationError):
        NewGameRequest(map_string="1 " * 600)
    assert NewGameRequest(map_string="random").map_string == "random"

    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    response = client.post(
        "/game/new",
        json={"players": [{"faction_id": "sol"}], "map_string": "1 " * 600},
    )
    assert response.status_code == 422, response.text


def test_spectator_slot_expires_after_grace(registry: StaticDataRegistry) -> None:
    """T-0512: a spectator silent past the grace period loses the slot (the
    token dies, the count drops); activity inside the grace keeps it."""
    from src.api.seats import SPECTATOR_GRACE_SECONDS

    clock = [1_000_000.0]
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=_state(),
        network=True,
        host_token=HOST,
        now=lambda: clock[0],
    )
    client = enter_client(app)
    watch = client.post("/lobby/watch", json={"name": "Watcher"}, headers=REMOTE)
    assert watch.status_code == 200, watch.text
    watcher = {SEAT_TOKEN_HEADER: watch.json()["token"], **REMOTE}
    assert client.get("/lobby").json()["spectators"] == 1

    # Inside the grace the watcher is still there (and the touch renews them).
    clock[0] += SPECTATOR_GRACE_SECONDS / 2
    assert client.get("/lobby", headers=watcher).status_code == 200
    assert client.get("/lobby").json()["spectators"] == 1
    assert client.get("/state", headers=watcher).status_code == 200

    # Gone past the grace (no request since the touch above): pruned, token dead.
    clock[0] += SPECTATOR_GRACE_SECONDS + 1
    assert client.get("/lobby").json()["spectators"] == 0
    assert client.get("/state", headers=watcher).status_code == 401


def test_spectator_expiry_frees_a_full_room(registry: StaticDataRegistry) -> None:
    """T-0512 unit: expiry runs before the ``MAX_SPECTATORS`` cap in
    ``watch()``, so a freed slot can be taken by a new watcher."""
    from src.api.seats import MAX_SPECTATORS, SPECTATOR_GRACE_SECONDS, SeatRegistry

    clock = [500.0]
    seats = SeatRegistry(network=True, now=lambda: clock[0])
    for index in range(MAX_SPECTATORS):
        seats.watch(f"W{index}")
    with pytest.raises(ValueError, match="Too many spectators"):
        seats.watch("Late")
    clock[0] += SPECTATOR_GRACE_SECONDS + 1
    fresh = seats.watch("Late")
    assert seats.resolve(fresh.token, local=False) is not None
    assert seats.spectator_count() == 1


def test_spectator_gets_fresh_grace_after_reload() -> None:
    """T-0512 attempt 2 (NIT): loaded spectators get a fresh grace window, so
    an active watcher is not pruned right after a restart just because the
    persisted ``last_seen_at`` is old; expiry resumes after the grace."""
    from src.api.seats import SPECTATOR_GRACE_SECONDS, SeatRegistry

    clock = [500.0]
    seats = SeatRegistry(network=True, now=lambda: clock[0])
    watcher = seats.watch("Watcher")
    saved = seats.to_json()
    clock[0] += 10_000.0  # persisted last_seen is now long past the grace

    restored = SeatRegistry(saved=saved, now=lambda: clock[0])
    identity = restored.resolve(watcher.token, local=False)
    assert identity is not None and identity.spectator is True
    assert restored.spectator_count() == 1

    clock[0] += SPECTATOR_GRACE_SECONDS + 1
    assert restored.resolve(watcher.token, local=False) is None
    assert restored.spectator_count() == 0


def test_listing_tags_come_from_the_game_factions(registry: StaticDataRegistry) -> None:
    """T-0512: a drafted game whose seats name a PoK and a Thunder's Edge
    faction advertises exactly those tags — and a base-only game none —
    instead of the server's global source list."""
    client = enter_client(create_app(registry=registry, store=EventStore(":memory:")))
    assert client.post("/lobby/open", json={"reset": True}).status_code == 200
    draft = {
        "slots": [_slot("Host", factionId="titans"), _slot("", factionId="crimson")],
        "mapString": "random",
        "step": 0,
    }
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    entry = client.get("/lobbies").json()["lobbies"][0]
    assert entry["tags"] == ["pok", "thunders_edge"]
    assert entry["map_kind"] == "random"


# --- A solo game is not an open lobby (R44 44.5b, T-0932) ------------------------------------


def _solo_game(registry: StaticDataRegistry, **extra: Any) -> tuple[TestClient, Any]:
    """The calls of ``trainingGame.ts`` and of "Solo vs bots": one person, two bot seats."""
    config = registry.engine_config.bot.model_copy(update={"executor": "inline"})
    app = create_app(
        registry=registry, store=EventStore(":memory:"), host_token=HOST, bot_config=config, **extra
    )
    client = enter_client(app)
    client.headers[SEAT_TOKEN_HEADER] = HOST if extra.get("public") else ""
    opened = client.post("/lobby/open", json={"reset": True, "name": "Solo", "listed": False})
    assert opened.status_code == 200, opened.text
    assert client.get("/network/me").json()["lobby_open"] is True  # until the start it is one
    slots = [_slot("Ania"), _slot("", "BOT"), _slot("", "BOT")]
    draft = {"slots": slots, "owners": ["host"], "mapString": "", "step": 0}
    assert client.put("/lobby/draft", json={"draft": draft}).status_code == 200
    bot = {"control_type": "BOT", "difficulty": "EASY"}
    players = [{"faction_id": "sol"}, *({"faction_id": f, **bot} for f in ("hacan", "xxcha"))]
    assert client.post("/game/new", json={"players": players}).status_code == 200
    assert client.post("/lobby/seat").status_code == 200
    ctx = app.state.ctx
    state = ctx.service.current_state().clone()
    state.setup, state.phase, state.active_player_id = None, Phase.ACTION, "p2"
    state.players["p2"].private.action_cards = [P2_SECRET]
    ctx.service.replace_state(state, label="test:turn-of-a-bot")
    return client, ctx


def _advertised(client: TestClient, ctx: Any) -> list[bool]:
    """On this computer, for a visitor of this server, and in the answer to a UDP query."""
    return [
        bool(client.get("/lobbies").json()["lobbies"]),
        bool(client.get("/lobbies", headers=REMOTE).json()["lobbies"]),
        own_ad(ctx) is not None,
    ]


def test_solo_game_with_bots_is_not_listed_and_keeps_their_cards(
    registry: StaticDataRegistry,
) -> None:
    client, ctx = _solo_game(registry, bots=True)
    assert _advertised(client, ctx) == [False, False, False]
    for _reload in range(2):
        me = client.get("/network/me").json()
        assert (me["network"], me["lobby_open"], me["player_id"]) == (True, False, "p1")
        view = client.get("/state").json()["state"]
        strict = project_strict(ctx.service.current_state(), "p1")
        assert view == strict.model_dump(mode="json")
        assert P2_SECRET not in client.get("/api/public/game/g/web-data").text
        # Nobody but the bot moves the bot's seat.
        assert client.post("/turn/pass", headers={ACTOR_HEADER: "p2"}).status_code != 200

    # Somebody watches by the address: from now on it is a shared game again.
    watch = client.post("/lobby/watch", json={"name": "Ola"}, headers=REMOTE)
    assert watch.status_code == 200, watch.text
    assert _advertised(client, ctx) == [True, True, True]
    assert client.get("/network/me").json()["lobby_open"] is True


def test_solo_game_without_bots_lets_the_person_answer_for_every_seat(
    registry: StaticDataRegistry,
) -> None:
    client, ctx = _solo_game(registry)
    assert _advertised(client, ctx) == [False, False, False]
    me = client.get("/network/me").json()
    assert (me["network"], me["lobby_open"], me["host"]) == (False, False, True)
    assert client.get("/state", headers=REMOTE).status_code == 403  # this computer only
    assert client.get("/api/public/game/g/web-data").status_code == 200  # the reload
    passed = client.post("/turn/pass", headers={ACTOR_HEADER: "p2"})
    assert passed.status_code == 200, passed.text
    assert ctx.service.current_state().players["p2"].passed


def test_public_server_stays_in_network_mode_with_a_solo_game(
    registry: StaticDataRegistry,
) -> None:
    client, ctx = _solo_game(registry, public=True)
    assert ctx.seats.network is True
    assert client.get("/network/me").json()["lobby_open"] is True
    assert client.get("/state", headers={SEAT_TOKEN_HEADER: ""}).status_code == 401


def test_game_with_a_guest_stays_listed_and_in_network_mode(registry: StaticDataRegistry) -> None:
    client, guest_h = _started_lobby_client(registry)
    for headers in (None, guest_h):
        me = client.get("/network/me", headers=headers).json()
        assert (me["network"], me["lobby_open"]) == (True, True)
    assert len(client.get("/lobbies").json()["lobbies"]) == 1
