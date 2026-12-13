"""Undo gracza (RULES.md 44.7): cofnięcie własnego ostatniego kroku z zakazami."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.core import player_undo, reaction_prefs, save_migrations
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.player_undo import Step
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _base() -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", faction="sol", color="red"),
            "p2": PlayerState(player_id="p2", faction="arborec", color="blue"),
        },
        systems={"101": SystemState(position="101", system_id="20")},
    )


def _with_tg(state: GameState, pid: str, tg: int) -> GameState:
    new = state.clone()
    new.players[pid].trade_goods = tg
    return new


def test_wlasny_odwracalny_krok_mozna_cofnac() -> None:
    s0 = _base()
    s1 = _with_tg(s0, "p1", 3)
    chain = [Step(1, "initial", None, s0), Step(2, "tg:p1", "p1", s1)]
    target = player_undo.undo_target(chain, "p1")
    assert target.seq == 1 and target.undone_seq == 2
    restored, branch, label = player_undo.undo(chain, "p1")
    assert branch == 1 and restored.players["p1"].trade_goods == 0
    assert label.startswith("player-undo:p1:")


def test_cudzy_krok_kosci_tura_i_inny_gracz_blokuja() -> None:
    s0 = _base()
    s1 = _with_tg(s0, "p1", 3)
    assert player_undo.undo_target(
        [Step(1, "a", "p1", s0), Step(2, "b", "p2", s1)], "p1"
    ).reason == "Another player has acted since"
    rolled = s1.clone()
    rolled.rng_counter += 1
    assert player_undo.undo_target(
        [Step(1, "a", "p1", s0), Step(2, "b", "p1", rolled)], "p1"
    ).reason == "Dice were rolled"
    passed = s1.clone()
    passed.active_player_id = "p2"
    assert player_undo.undo_target(
        [Step(1, "a", "p1", s0), Step(2, "b", "p1", passed)], "p1"
    ).reason == "The turn has passed to another player"
    other = _with_tg(s1, "p2", 1)
    assert player_undo.undo_target(
        [Step(1, "a", "p1", s0), Step(2, "b", "p1", other)], "p1"
    ).reason == "It affected another player"
    assert player_undo.undo_target(
        [Step(1, "a", None, s0), Step(2, "god-mode-patch", "p1", s1)], "p1"
    ).seq is None


def test_kolejne_undo_przechodzi_przez_migawki_cofniec() -> None:
    s0 = _base()
    s1 = _with_tg(s0, "p1", 1)
    chain = [
        Step(1, "initial", None, s0),
        Step(2, "x", "p1", s1),
        Step(3, "player-undo:p1:y", "p1", s1),  # cofnięty krok s2
    ]
    assert player_undo.undo_target(chain, "p1").seq == 1
    # cudze Undo nie jest przezroczyste dla mnie
    chain[2] = Step(3, "player-undo:p2:y", "p2", s1)
    assert player_undo.undo_target(chain, "p1").seq is None


def test_migawka_obecnosci_innego_gracza_jest_przezroczysta() -> None:
    """Another player's "I'm back" (presence bookkeeping) is no game step: it neither blocks my
    undo nor is erased by it - presence is carried into the restored state like the clock."""
    s0 = _base()
    s1 = _with_tg(s0, "p1", 3)
    s2 = s1.clone()
    s2.players["p2"].private.reaction_prefs.responded = True
    s2.players["p2"].private.reaction_prefs.afk_strikes = 0
    s1.players["p2"].private.reaction_prefs.afk_strikes = 2
    s0.players["p2"].private.reaction_prefs.afk_strikes = 2
    chain = [
        Step(1, "initial", None, s0),
        Step(2, "tg:p1", "p1", s1),
        Step(3, reaction_prefs.PRESENCE_LABEL, "p2", s2),
    ]
    target = player_undo.undo_target(chain, "p1")
    assert target.seq == 1 and target.label == "tg:p1"
    restored, branch, _label = player_undo.undo(chain, "p1")
    assert branch == 1 and restored.players["p1"].trade_goods == 0
    prefs = restored.players["p2"].private.reaction_prefs
    assert prefs.responded and prefs.afk_strikes == 0


def _client(
    registry: StaticDataRegistry, *, undo_policy: str = "everyone"
) -> TestClient:
    state = _base()
    state.players["p1"].tactical_cc = 3
    state.undo_policy = undo_policy  # type: ignore[assignment]
    return TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )


def _set_host_seat(client: TestClient, player_id: str) -> None:
    res = client.post("/network/host-seat", json={"player_id": player_id})
    assert res.status_code == 200, res.text


def _state(client: TestClient) -> dict[str, Any]:
    return dict(client.get("/state").json()["state"])


@pytest.mark.parametrize(
    ("policy", "is_host_seat", "expected"),
    [
        ("everyone", False, None),
        ("everyone", True, None),
        ("off", False, "Undo is turned off in this game"),
        ("off", True, "Undo is turned off in this game"),
        ("host", False, "Undo is limited to the host in this game"),
        ("host", True, None),
    ],
)
def test_undo_allowed_intencja_polityki(
    policy: str, is_host_seat: bool, expected: str | None
) -> None:
    state = _base()
    state.undo_policy = policy  # type: ignore[assignment]
    assert player_undo.undo_allowed(state, "p1", is_host_seat) == expected


def test_domyslna_polityka_i_stary_zapis_bez_pola() -> None:
    """Older saves have no ``undo_policy`` key: through the REAL save path
    (``save_migrations.load_state``, the loader snapshots go through) they load with the
    ``everyone`` default, and a current snapshot round-trips the field."""
    assert _base().undo_policy == "everyone"
    raw: dict[str, Any] = json.loads(_base().model_dump_json())
    raw.pop("undo_policy")
    loaded = save_migrations.load_state(json.dumps(raw), None)
    assert loaded.undo_policy == "everyone"
    off = _base()
    off.undo_policy = "off"
    current = save_migrations.load_state(
        off.model_dump_json(), save_migrations.CURRENT_SAVE_VERSION
    )
    assert current.undo_policy == "off"
    host_raw = {**raw, "undo_policy": "host"}
    assert save_migrations.load_state(
        json.dumps(host_raw), save_migrations.CURRENT_SAVE_VERSION
    ).undo_policy == "host"


def test_undo_policy_host_w_trybie_lokalnym_przepuszcza(registry: StaticDataRegistry) -> None:
    """Local/trusted mode has no host seat registered (``host_seat=None``): the local user
    operates the server, so it IS the host — policy "host" must not refuse everyone in a
    solo/local game (review T-0468)."""
    client = _client(registry, undo_policy="host")  # local app: no network, no host seat
    res = client.post(
        "/tactical/activate", json={"position": "101"}, headers={ACTOR_HEADER: "p1"}
    )
    assert res.status_code == 200, res.text
    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"], mine
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    assert _state(client)["active_system"] is None


def test_undo_policy_off_odmawia_undo_mine_ale_host_undo_dziala(
    registry: StaticDataRegistry,
) -> None:
    client = _client(registry, undo_policy="off")
    res = client.post(
        "/tactical/activate", json={"position": "101"}, headers={ACTOR_HEADER: "p1"}
    )
    assert res.status_code == 200, res.text
    status = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert status["available"] is False
    assert "turned off" in status["reason"]
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 422
    assert "turned off" in res.text
    # web-data publishes the lobby choice next to vpsToWin.
    web_data = client.get("/api/public/game/local/web-data").json()
    assert web_data["undoPolicy"] == "off"
    # The host's full-history undo stays available as a recovery tool (R44.7). The first
    # step may only rewind the "I'm back" presence snapshot the rejected POST wrote.
    for _ in range(2):
        res = client.post("/undo")
        assert res.status_code == 200, res.text
    assert _state(client)["active_system"] is None


def test_undo_policy_host_puszcza_tylko_miejsce_hosta(registry: StaticDataRegistry) -> None:
    client = _client(registry, undo_policy="host")
    _set_host_seat(client, "p1")
    res = client.post(
        "/tactical/activate", json={"position": "101"}, headers={ACTOR_HEADER: "p1"}
    )
    assert res.status_code == 200, res.text
    # A non-host seat gets the clear policy refusal (status and post).
    for pid in ("p2",):
        status = client.get("/undo/mine", params={"player_id": pid}).json()
        assert status["available"] is False
        assert "limited to the host" in status["reason"]
        refused = client.post(
            "/undo/mine", json={"player_id": pid}, headers={ACTOR_HEADER: pid}
        )
        assert refused.status_code == 422
        assert "limited to the host" in refused.text
    # The host's own seat undoes as before.
    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"], mine
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    assert _state(client)["active_system"] is None


def test_undo_policy_host_odmawia_gdy_hostem_jest_inny_gracz(
    registry: StaticDataRegistry,
) -> None:
    """Host seat is p2, but p1 made the step: p1's own undo is refused by the policy."""
    client = _client(registry, undo_policy="host")
    _set_host_seat(client, "p2")
    res = client.post(
        "/tactical/activate", json={"position": "101"}, headers={ACTOR_HEADER: "p1"}
    )
    assert res.status_code == 200, res.text
    status = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert status["available"] is False
    assert "limited to the host" in status["reason"]
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 422
    assert "limited to the host" in res.text


def test_new_game_api_ustawia_i_waliduje_undo_policy(registry: StaticDataRegistry) -> None:
    app = create_app(registry=registry, store=EventStore(":memory:"))
    client = TestClient(app)
    payload: dict[str, Any] = {
        "seed": 7,
        "undo_policy": "off",
        "players": [{"faction_id": "sol"}, {"faction_id": "letnev"}],
    }
    res = client.post("/game/new", json=payload)
    assert res.status_code == 200, res.text
    ctx = app.state.ctx
    assert ctx.service.current_state().undo_policy == "off"
    bad = client.post("/game/new", json={**payload, "undo_policy": "nobody"})
    assert bad.status_code == 422
    default = client.post(
        "/game/new",
        json={"seed": 7, "players": [{"faction_id": "sol"}, {"faction_id": "letnev"}]},
    )
    assert default.status_code == 200, default.text
    assert ctx.service.current_state().undo_policy == "everyone"


def test_endpoint_undo_mine_cofa_aktywacje_tylko_autorowi(registry: StaticDataRegistry) -> None:
    client = _client(registry)
    assert not client.get("/undo/mine", params={"player_id": "p1"}).json()["available"]
    res = client.post(
        "/tactical/activate", json={"position": "101"}, headers={ACTOR_HEADER: "p1"}
    )
    assert res.status_code == 200, res.text
    assert _state(client)["active_system"] == "101"
    assert not client.get("/undo/mine", params={"player_id": "p2"}).json()["available"]
    res = client.post("/undo/mine", json={"player_id": "p2"}, headers={ACTOR_HEADER: "p2"})
    assert res.status_code == 422
    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"], mine
    assert mine["label"] == "tactical:activate:101"
    # nagłówek i treść muszą się zgadzać
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p2"})
    assert res.status_code == 403
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    state = _state(client)
    assert state["active_system"] is None
    assert state["players"]["p1"]["tactical_cc"] == 3
    feed = client.get("/history/activity").json()["entries"]
    assert feed[-1]["activity"]["action"] == "turn.undo"
    assert feed[-1]["activity"]["actor_id"] == "p1"
