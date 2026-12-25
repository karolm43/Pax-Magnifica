"""Undo gracza (RULES.md 44.7): cofnięcie własnego ostatniego kroku z zakazami."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.core import player_undo, save_migrations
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
    """Older games carry "I'm back" presence snapshots (removed 2026-12-23): they are no game
    step, so an old history still undoes correctly - they neither block my undo nor change it."""
    s0 = _base()
    s1 = _with_tg(s0, "p1", 3)
    s2 = s1.clone()
    chain = [
        Step(1, "initial", None, s0),
        Step(2, "tg:p1", "p1", s1),
        Step(3, "reaction-settings:presence", "p2", s2),
    ]
    target = player_undo.undo_target(chain, "p1")
    assert target.seq == 1 and target.label == "tg:p1"
    restored, branch, _label = player_undo.undo(chain, "p1")
    assert branch == 1 and restored.players["p1"].trade_goods == 0


def test_stare_pola_afk_zapisu_sa_pomijane() -> None:
    """An old save's AFK fields load by being dropped (54.12 e removed)."""
    from src.core.game_state import ReactionPrefs

    prefs = ReactionPrefs.model_validate({"afk_strikes": 2, "responded": True})
    assert not hasattr(prefs, "afk_strikes") and not hasattr(prefs, "responded")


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


# ------------------------------------------------------------------ T-0887: solo, empty windows


def _solo_base() -> GameState:
    from src.core.game_state import ControlType

    state = _base()
    state.seating_order = ["p1", "p2", "p3"]
    state.players["p2"] = PlayerState(
        player_id="p2", faction="arborec", color="blue", control_type=ControlType.BOT
    )
    state.players["p3"] = PlayerState(
        player_id="p3", faction="hacan", color="green", control_type=ControlType.BOT
    )
    return state


def _chain(*rows: tuple[str, str | None, GameState]) -> list[Step]:
    return [Step(seq, label, author, state) for seq, (label, author, state) in enumerate(rows, 1)]


def test_solo_undo_cofa_koniec_tury_i_ruchy_botow() -> None:
    """Solo: activate, move, end the turn, two bots move - one Undo returns to before the end
    of the turn and names the bot moves it takes back (public)."""
    s0 = _solo_base()
    s1 = _with_tg(s0, "p1", 1)  # own move
    s2 = s1.clone()
    s2.active_player_id = "p2"  # own end of turn
    s3 = _with_tg(s2, "p2", 5)  # bot p2 moves
    s4 = s3.clone()
    s4.active_player_id = "p3"  # bot p2 ends its turn
    s5 = _with_tg(s4, "p3", 2)  # bot p3 moves
    chain = _chain(
        ("initial", None, s0),
        ("turn:production:p1", "p1", s1),
        ("turn:end", "p1", s2),
        ("tactical:activate:101", "p2", s3),
        ("turn:end", "p2", s4),
        ("tactical:activate:102", "p3", s5),
    )
    target = player_undo.undo_target(chain, "p1")
    assert target.seq == 2 and target.label == "turn:end" and target.bot_moves == 3
    restored, branch, _label = player_undo.undo(chain, "p1")
    assert branch == 2
    assert restored.active_player_id == "p1"
    assert restored.players["p2"].trade_goods == 0 and restored.players["p3"].trade_goods == 0


def test_solo_undo_blokuja_kosci_i_faza_po_drodze() -> None:
    """Solo reach stops at the first dice roll or phase change on the way back."""
    s0 = _solo_base()
    s1 = _with_tg(s0, "p1", 1)
    s2 = s1.clone()
    s2.active_player_id = "p2"
    rolled = _with_tg(s2, "p2", 5)
    rolled.rng_counter += 1
    chain = _chain(
        ("initial", None, s0),
        ("turn:production:p1", "p1", s1),
        ("turn:end", "p1", s2),
        ("battle:roll:hits", "p2", rolled),
    )
    target = player_undo.undo_target(chain, "p1")
    assert target.seq is None and target.reason == "Dice were rolled"

    phased = _with_tg(s2, "p2", 5)
    phased.phase = Phase.STATUS
    chain[-1] = Step(4, "phase:next", "p2", phased)
    target = player_undo.undo_target(chain, "p1")
    assert target.seq is None and target.reason == "The game phase changed"


def _pause_state(key: str = "k1") -> Any:
    from src.core.game_state import ReactionPause

    return ReactionPause(
        key=key,
        event="strategic_action",
        moment="when",
        label="A strategic action is announced",
        opened_at=0.0,
        eligible=["p2"],
    )


def test_sieciowe_undo_pusty_zamkniety_window_nie_blokuje() -> None:
    """Network: own steps only - but a window that opened and closed without a play (the other
    player's pass and the close are bookkeeping) no longer blocks the Undo."""
    s0 = _base()
    s1 = s0.clone()
    s1.reaction_pause = _pause_state()
    s2 = s1.clone()
    assert s2.reaction_pause is not None
    s2.reaction_pause.passed = ["p2"]
    s3 = s2.clone()
    s3.reaction_pause = None
    chain = _chain(
        ("initial", None, s0),
        ("strategy:1", "p1", s1),
        ("reaction-pause:pass:p2", "p2", s2),
        ("reaction-pause:release", None, s3),
    )
    target = player_undo.undo_target(chain, "p1")
    assert target.seq == 1 and target.bot_moves == 0
    # ...a real step by the other player after the window still blocks.
    s4 = _with_tg(s3, "p2", 4)
    blocked = player_undo.undo_target([*chain, Step(5, "turn:end", "p2", s4)], "p1")
    assert blocked.seq is None and blocked.reason == "Another player has acted since"


def test_solo_undo_api_i_boty_graja_od_przywroconego_stanu(
    registry: StaticDataRegistry,
) -> None:
    """End to end (T-0887): solo status names the bot moves, Undo takes back the end of the turn
    and the bot's move, a bot move computed for the old line is refused (409 X-Expected-Seq),
    and the bots then play again from the restored state."""
    import asyncio

    from src.api.bot_runner import EXPECTED_SEQ_HEADER, BotRunner

    state = _solo_base()
    state.players["p1"].tactical_cc = 3
    state.players["p2"].difficulty = "EASY"
    clock = [1_000_000.0]
    config = registry.engine_config.bot.model_copy(update={"executor": "inline"})
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        initial_state=state,
        now=lambda: clock[0],
        bots=True,
        bot_config=config,
    )
    runner: BotRunner = app.state.bot_runner
    runner.config = runner.config.model_copy(
        update={"move_delay_s": 0.0, "combat_round_gap_s": 0.0}
    )
    client = TestClient(app)
    service = app.state.ctx.service

    res = client.post(
        "/tactical/activate", json={"position": "101"}, headers={ACTOR_HEADER: "p1"}
    )
    assert res.status_code == 200, res.text
    res = client.post("/turn/end", headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    assert service.current_state().active_player_id == "p2"
    assert asyncio.run(runner.step()) is True  # the bot plays its turn

    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"], mine
    assert mine["label"] == "turn:end" and mine["bot_moves"] >= 1

    old_seq = service.current_seq()
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    restored = service.current_state()
    assert restored.active_player_id == "p1" and restored.active_system == "101"
    undo_seq = service.current_seq()
    assert undo_seq != old_seq

    # A bot move computed for the old line carries the stale seq and is refused whole.
    stale = client.post(
        "/tactical/activate",
        json={"position": "101"},
        headers={ACTOR_HEADER: "p2", EXPECTED_SEQ_HEADER: str(old_seq)},
    )
    assert stale.status_code == 409
    assert service.current_seq() == undo_seq

    # The bots play again from the restored line (no hang, fresh moves commit).
    res = client.post("/turn/end", headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    assert asyncio.run(runner.step()) is True
    assert service.current_seq() != undo_seq
    runner.executor.close()


# ------------------------------------------------------------------ T-0887 attempt 2


def _strategic_pause_client(
    registry: StaticDataRegistry, *, third: bool = False
) -> tuple[TestClient, Any, list[float]]:
    """Real commits: p1 announces a strategy card (own step, via API) and the protective
    pause opens in that commit's settle; p2 holds Coup and is eligible (``third``: p3 too)."""
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1", rng_seed=7,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", faction="sol", color="red", tactical_cc=3),
            "p2": PlayerState(player_id="p2", faction="arborec", color="blue"),
        },
        systems={"101": SystemState(position="101", system_id="20")},
    )
    state.players["p1"].strategy_cards = [1]
    state.players["p2"].private.action_cards = ["coup"]
    if third:
        state.seating_order.append("p3")
        state.players["p3"] = PlayerState(player_id="p3", faction="hacan", color="green")
        state.players["p3"].private.action_cards = ["coup"]
    clock = [100.0]
    app = create_app(
        registry=registry, store=EventStore(":memory:"),
        initial_state=state, now=lambda: clock[0],
    )
    client = TestClient(app)
    service = app.state.ctx.service
    res = client.post(
        "/strategy/play", json={"player_id": "p1", "initiative": 1}, headers={ACTOR_HEADER: "p1"}
    )
    assert res.status_code == 200, res.text
    assert service.current_state().reaction_pause is not None
    return client, service, clock


def _release_pause(client: TestClient, service: Any, clock: list[float], actor: str) -> None:
    # A release commit's settle may open the next window's pause (e.g. after a round change
    # the same window re-pauses under a new key): release until no pause stands.
    for _ in range(4):
        pause = service.current_state().reaction_pause
        if pause is None:
            return
        clock[0] += 1000.0
        resp = client.post(
            "/reaction-pause/release",
            json={"actor_id": actor, "key": pause.key},
            headers={ACTOR_HEADER: actor},
        )
        assert resp.status_code == 200 and resp.json()["released"] is True, resp.text
    assert service.current_state().reaction_pause is None


@pytest.mark.parametrize("releaser", ["p1", "p2"])
def test_sieciowe_undo_po_pustym_oknie_realne_commity(
    registry: StaticDataRegistry, releaser: str
) -> None:
    """Network, real shape: own announcement opens a window, it closes empty on its timer -
    Undo is available and takes back the announcement, whichever browser polled the release
    (attempt 4: the commit carries that player as its author)."""
    client, service, clock = _strategic_pause_client(registry)
    _release_pause(client, service, clock, releaser)
    assert service.recent_steps(1)[0][1:3] == ("reaction-pause:release", releaser)
    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"], mine
    assert mine["label"] == "strategy:play:p1:1"
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    current = service.current_state()
    assert current.pending_strategy is None
    assert current.players["p1"].exhausted_strategy_cards == []


@pytest.mark.parametrize("releaser", ["p1", "p2"])
def test_okno_z_zagraniem_zwolnione_po_czasie_blokuje_undo(
    registry: StaticDataRegistry, releaser: str
) -> None:
    """Attempt 4: p2 queues Coup, p3 never answers, the timer runs out - the window held a play,
    so p1 cannot undo across it, not even when p1's own browser polled the release."""
    client, service, clock = _strategic_pause_client(registry, third=True)
    resp = client.post(
        "/action-card/play",
        json={"player_id": "p2", "card_id": "coup", "actor_id": "p2"},
        headers={ACTOR_HEADER: "p2"},
    )
    assert resp.status_code == 200, resp.text
    assert service.current_state().reaction_pause is not None  # p3 has not answered
    _release_pause(client, service, clock, releaser)
    assert "coup" in service.current_state().decks.action_card_discard

    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"] is False, mine
    seq = service.current_seq()
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 422
    assert service.current_seq() == seq


@pytest.mark.parametrize(
    ("kind", "expected_reason"),
    [
        ("dice", "Dice were rolled"),
        ("round", "The game phase changed"),
        # A draw/reveal inside the segment is fail-closed play evidence: the segment is not
        # empty, so the network walk stops at the other player's release - still blocked.
        ("draw", "Another player has acted since"),
        ("reveal", "Another player has acted since"),
        ("other", "Another player has acted since"),
    ],
)
def test_anticheat_i_krok_innego_w_zamknietym_oknie_blokuja_undo(
    registry: StaticDataRegistry, kind: str, expected_reason: str
) -> None:
    """Attempt 2/1+8: a step committed while the window stands (service commit, then a timer
    release) - dice, round change, a draw, a reveal, or another player's ordinary step - still
    blocks a network Undo; only pause bookkeeping may be skipped."""
    from src.core import card_draw

    client, service, clock = _strategic_pause_client(registry)
    current = service.current_state()
    if kind == "reveal":
        bad = card_draw.reveal_action_cards(current, "p2", ["coup"])
    else:
        bad = current.clone()
        if kind == "dice":
            bad.rng_counter += 1
        elif kind == "round":
            bad.round_number += 1
        elif kind == "draw":
            bad.players["p2"].private.action_cards = ["coup", "veto"]
        else:
            bad.players["p2"].trade_goods = 9
    service.replace_state(bad, label=f"test:{kind}", settle=False)
    _release_pause(client, service, clock, "p2")

    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"] is False, mine
    assert mine["reason"] == expected_reason


def test_undo_of_replaced_research_restores_the_open_card(
    registry: StaticDataRegistry,
) -> None:
    """A replaced research (Propagation) is still one own step: Undo takes it back whole."""
    state = _base()
    state.players["p1"].faction = "nekro"
    state.players["p1"].strategy_cards = [7]
    state.players["p1"].trade_goods = 6
    state.players["p2"].strategy_cards = [1]
    state.speaker_id = "p1"
    client = TestClient(
        create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    )
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    headers = {ACTOR_HEADER: "p1"}
    res = client.post(
        "/strategy/play", json={"player_id": "p1", "initiative": 7}, headers=headers
    )
    assert res.status_code == 200, res.text
    res = client.post(
        "/strategy/primary-step",
        json={
            "player_id": "p1",
            "payload": {
                "planets": [],
                "trade_goods": 0,
                "second": {"planets": [], "trade_goods": 6},
            },
        },
        headers=headers,
    )
    assert res.status_code == 200, res.text
    assert service.current_state().players["p1"].trade_goods == 0
    assert service.current_state().pending_offers
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers=headers)
    assert res.status_code == 200, res.text
    restored = service.current_state()
    assert restored.pending_strategy is not None
    assert restored.players["p1"].trade_goods == 6
    assert not restored.pending_offers


def _authored_commit(service: Any, author: str, label: str, mutate: Any) -> int:
    """One real store commit authored like the middleware authors route commits."""
    from src.api.seats import current_author

    nxt = service.current_state().clone()
    mutate(nxt)
    token = current_author.set(author)
    try:
        service.replace_state(nxt, label=label, settle=False)
    finally:
        current_author.reset(token)
    return int(service.current_seq())


@pytest.mark.parametrize("solo", [False, True])
def test_gracz_ktory_spasowal_cofa_swoja_rzeczywista_akcje(solo: bool) -> None:
    """Attempt 3/4: the player's OWN pass in a window that closed empty is skipped like the
    others' (solo and network) - Undo reaches the player's previous real step (the one that
    opened the window), and the restored state has no open pause."""
    from src.core.game_state import ReactionPause

    s0 = _solo_base() if solo else _base()
    s1 = _with_tg(s0, "p1", 1)
    s1.reaction_pause = ReactionPause(
        key="k", event="strategic_action", moment="when", label="window",
        opened_at=0.0, eligible=["p1", "p2"],
    )
    s2 = s1.clone()
    assert s2.reaction_pause is not None
    s2.reaction_pause.passed = ["p1"]
    s3 = s2.clone()
    s3.reaction_pause = None
    chain = _chain(
        ("initial", None, s0),
        ("test:open", "p1", s1),
        ("reaction-pause:pass:p1", "p1", s2),
        ("reaction-pause:pass:p2", "p2", s3),
    )
    target = player_undo.undo_target(chain, "p1")
    assert target.seq == 1 and target.label == "test:open"
    restored, branch, _label = player_undo.undo(chain, "p1")
    assert branch == 1
    assert restored.players["p1"].trade_goods == 0
    assert restored.reaction_pause is None


def test_solo_kilka_undo_z_rzedu_do_pierwszej_tury(registry: StaticDataRegistry) -> None:
    """Attempt 2/8: consecutive solo Undos - first takes back the end of the turn and the bot
    move, the second takes back the player's first step of the game (activation), the third
    has nothing left."""
    state = _solo_base()
    state.players["p1"].tactical_cc = 3
    state.players["p2"].tactical_cc = 3
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    client = TestClient(app)
    service = app.state.ctx.service

    res = client.post("/tactical/activate", json={"position": "101"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    res = client.post("/turn/end", headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    res = client.post("/tactical/activate", json={"position": "101"}, headers={ACTOR_HEADER: "p2"})
    assert res.status_code == 200, res.text

    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    current = service.current_state()
    assert current.active_player_id == "p1" and current.active_system == "101"  # before end turn

    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    current = service.current_state()
    # The player's first step of the game (the activation) is undone.
    assert current.active_system is None and current.players["p1"].tactical_cc == 3

    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"] is False
    assert mine["reason"] == "Nothing of yours to undo"
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 422


@pytest.mark.parametrize(
    ("bot_steps", "available"), [(62, True), (63, False), (64, False), (65, False), (90, False)]
)
def test_solo_granica_64_krokow_parowanie(
    registry: StaticDataRegistry, bot_steps: int, available: bool
) -> None:
    """Attempt 3/1+5: newest 64 kept - with 62 bot steps after the player's activation the
    Undo names and restores EXACTLY that step; at 63+ the activation's own predecessor falls
    out of the kept window and the reason names the limit. Authored bot commits carry real
    labels/authors."""
    state = _solo_base()
    state.players["p1"].tactical_cc = 3
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    client = TestClient(app)
    service = app.state.ctx.service
    res = client.post("/tactical/activate", json={"position": "101"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    activate_seq = int(service.current_seq())
    for i in range(1, bot_steps + 1):
        _authored_commit(
            service, "p2", f"test:botmove:{i}",
            lambda s, i=i: setattr(s.players["p2"], "trade_goods", i),
        )

    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"] is available, mine
    if available:
        assert mine["label"] == "tactical:activate:101"
        assert mine["undone_seq"] == activate_seq
        assert mine["bot_moves"] == bot_steps
        res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
        assert res.status_code == 200, res.text
        current = service.current_state()
        assert current.active_system is None
        assert current.players["p2"].trade_goods == 0
    else:
        assert mine["reason"] == "Your last step is too far back to undo"


@pytest.mark.parametrize("moves", [23, 24, 25, 40])
def test_sieciowe_parowanie_najnowszego_kroku(
    registry: StaticDataRegistry, moves: int
) -> None:
    """Attempt 3/1: with N own authored moves the poll pairs the CURRENT state with the
    NEWEST step's label/seq - one Undo takes back exactly that step, never two."""
    client = _client(registry)
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    seqs = [
        _authored_commit(
            service, "p1", f"test:move:{i}",
            lambda s, i=i: setattr(s.players["p1"], "trade_goods", i),
        )
        for i in range(1, moves + 1)
    ]

    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"], mine
    assert mine["label"] == f"test:move:{moves}"
    assert mine["undone_seq"] == seqs[-1] == int(service.current_seq())
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 200, res.text
    assert service.current_state().players["p1"].trade_goods == moves - 1


def test_sieciowy_najnowszy_krok_p2_odmawia_p1(registry: StaticDataRegistry) -> None:
    """Attempt 3/1: p2's newest step after 30 steps is refused for p1 - never deleted by a
    mis-paired undo."""
    client = _client(registry)
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    for i in range(1, 30):
        _authored_commit(
            service, "p1", f"test:move:{i}",
            lambda s, i=i: setattr(s.players["p1"], "trade_goods", i),
        )
    _authored_commit(
        service, "p2", "test:p2newest",
        lambda s: setattr(s.players["p2"], "trade_goods", 9),
    )

    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"] is False
    assert mine["reason"] == "Another player has acted since"
    res = client.post("/undo/mine", json={"player_id": "p1"}, headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 422
    current = service.current_state()
    assert current.players["p2"].trade_goods == 9
    assert current.players["p1"].trade_goods == 29


def test_poll_branch_miedzy_odczytami_odpowiada_normalnie(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt 3/3: a branch commit landing between the consistent read and a lazy load
    (snapshot vanishes) retries once and answers 200 for the NEW chain - never a 500."""
    client = _client(registry)
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    _authored_commit(
        service, "p1", "test:move:1",
        lambda s: setattr(s.players["p1"], "trade_goods", 1),
    )
    _authored_commit(
        service, "p1", "test:move:2",
        lambda s: setattr(s.players["p1"], "trade_goods", 2),
    )
    store = service._store  # noqa: SLF001 - white-box injection seam
    real_load = store.load
    initial_seq = client.get("/history").json()["entries"][0]["seq"]
    calls = {"branched": False}

    def branching_load(seq: int) -> Any:
        if not calls["branched"]:
            calls["branched"] = True
            from src.api.seats import current_author

            nxt = service.current_state().clone()
            nxt.players["p1"].trade_goods = 99
            token = current_author.set("p1")
            try:
                service.replace_state(
                    nxt, label="test:move:99", branch_from=initial_seq, settle=False
                )
            finally:
                current_author.reset(token)
        return real_load(seq)

    monkeypatch.setattr(store, "load", branching_load)
    resp = client.get("/undo/mine", params={"player_id": "p1"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["available"], body
    assert body["label"] == "test:move:99"
    assert body["undone_seq"] == int(service.current_seq())


@pytest.mark.parametrize("closed", [True, False])
def test_poll_podmiana_partii_miedzy_odczytem_a_ladowaniem(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch, closed: bool
) -> None:
    """Attempt 4: "Load game" between the consistent read and a lazy load. Both games number
    their steps from 1, so game A's label must never be judged on game B's state: with A's file
    still open the answer is A's whole verdict, with it closed (as ``load_state_file`` leaves
    it) the poll retries and answers for B."""
    client = _client(registry)
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    game_b = EventStore(":memory:")
    base = service.current_state()
    game_b.commit(base, label="initial")
    for i in (1, 2):
        _authored_commit(
            service, "p1", f"test:gameA:{i}",
            lambda s, i=i: setattr(s.players["p1"], "trade_goods", i),
        )
        rolled = base.clone()
        rolled.rng_counter = 10 * i  # in game B every step of p1 rolled dice
        game_b.commit(rolled, label=f"test:gameB:{i}", author="p1")
    assert game_b.current_seq() == service.current_seq()
    real_snapshot = service.undo_snapshot
    swapped: list[EventStore] = []

    def swapping_snapshot(limit: int) -> Any:
        result = real_snapshot(limit)
        if not swapped:
            swapped.append(service.swap_store(game_b))
            if closed:
                swapped[0].close()
        return result

    monkeypatch.setattr(service, "undo_snapshot", swapping_snapshot)
    resp = client.get("/undo/mine", params={"player_id": "p1"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    verdict = (body["label"], body["available"], body["reason"])
    assert verdict == (
        ("test:gameB:2", False, "Dice were rolled") if closed else ("test:gameA:2", True, None)
    )


def test_poll_podmiana_partii_tuz_przed_pierwszym_odczytem(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt 4: "Load game" swaps and closes the file right before the poll's first read - the
    poll answers 200 for the new game. A closed file that is still the current one surfaces."""
    client = _client(registry)
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    game_b = EventStore(":memory:")
    base = service.current_state()
    game_b.commit(base, label="initial")
    game_b.commit(_with_tg(base, "p1", 5), label="test:gameB:1", author="p1")
    game_a = service._store  # noqa: SLF001 - white-box injection seam
    real_read = game_a.undo_snapshot

    def swapped_before_read(limit: int) -> Any:
        service.swap_store(game_b).close()
        return real_read(limit)

    monkeypatch.setattr(game_a, "undo_snapshot", swapped_before_read)
    resp = client.get("/undo/mine", params={"player_id": "p1"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["available"] is True and body["label"] == "test:gameB:1", body

    game_b.close()  # not swapped out: a real error, never hidden
    with pytest.raises(sqlite3.ProgrammingError):
        service.undo_snapshot(5)


def test_poll_commit_miedzy_stanem_a_metadanymi_paruje_swiezo(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt 3/3: a commit landing just before the poll's one consistent read is reflected
    whole - label, seq and state all come from the new chain."""
    client = _client(registry)
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    _authored_commit(
        service, "p1", "test:move:1",
        lambda s: setattr(s.players["p1"], "trade_goods", 1),
    )
    real_snapshot = service.undo_snapshot
    calls = {"committed": False}

    def committing_snapshot(limit: int) -> Any:
        if not calls["committed"]:
            calls["committed"] = True
            _authored_commit(
                service, "p1", "test:move:2",
                lambda s: setattr(s.players["p1"], "trade_goods", 2),
            )
        return real_snapshot(limit)

    monkeypatch.setattr(service, "undo_snapshot", committing_snapshot)
    resp = client.get("/undo/mine", params={"player_id": "p1"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["available"], body
    assert body["label"] == "test:move:2"
    assert body["undone_seq"] == int(service.current_seq())


def test_undo_nigdy_nie_przywraca_otwartej_pauzy() -> None:
    """Attempt 3/4 guard: skipping the player's own pass continues to their previous own
    step inside the window - but the state before it has an open pause, so Undo refuses
    instead of resurrecting the window."""
    from src.core.game_state import ReactionPause

    s0 = _base()
    s1 = _with_tg(s0, "p1", 1)
    pause = ReactionPause(
        key="k", event="strategic_action", moment="when", label="window",
        opened_at=0.0, eligible=["p1", "p2"],
    )
    s2 = s1.clone()
    s2.reaction_pause = pause
    s3 = s2.clone()
    assert s3.reaction_pause is not None
    s3.reaction_pause.passed = ["p2"]
    s4 = s3.clone()
    assert s4.reaction_pause is not None
    s4.reaction_pause.passed = ["p2", "p1"]
    s5 = s4.clone()
    s5.reaction_pause = None
    chain = _chain(
        ("initial", None, s0),
        ("test:own1", "p1", s1),
        ("test:open", "p2", s2),
        ("test:own2", "p1", s3),
        ("reaction-pause:pass:p1", "p1", s4),
        ("reaction-pause:release", None, s5),
    )
    target = player_undo.undo_target(chain, "p1")
    assert target.seq is None
    assert target.reason == "Other players may be reacting"


def test_solo_wlasny_pas_nie_blokuje_undo(registry: StaticDataRegistry) -> None:
    """Attempt 3/4 solo, real commits: alone against bots the window closes with your own
    Pass - the pass itself no longer blocks (it is skipped), but the walk still stops at the
    agenda reveal's deck draw before it (anti-cheat kept on every crossed step)."""
    from src.core.game_state import ControlType
    from tests.test_reactions_agenda import DIRECTIVE, LAW, _hand, _state

    state = _state(registry, [LAW, DIRECTIVE])
    state.rng_seed = 7
    _hand(state, "p1", "lead_rider")
    state.players["p2"].control_type = ControlType.BOT
    state.players["p3"].control_type = ControlType.BOT
    clock = [100.0]
    app = create_app(
        registry=registry, store=EventStore(":memory:"),
        initial_state=state, now=lambda: clock[0],
    )
    client = TestClient(app)
    service = app.state.ctx.service
    own_seq = _authored_commit(
        service, "p1", "test:ownmove",
        lambda s: setattr(s.players["p1"], "trade_goods", 7),
    )
    resp = client.post("/agenda/reveal", json={"player_id": "p2"}, headers={ACTOR_HEADER: "p2"})
    assert resp.status_code == 200, resp.text
    assert service.current_state().reaction_pause is not None
    resp = client.post(
        "/reaction-pause/pass", json={"actor_id": "p1"}, headers={ACTOR_HEADER: "p1"}
    )
    assert resp.status_code == 200, resp.text
    assert service.current_state().reaction_pause is None

    mine = client.get("/undo/mine", params={"player_id": "p1"}).json()
    assert mine["available"] is False, mine
    assert mine["reason"] == "A deck was drawn from or shuffled"
    assert mine["undone_seq"] is None  # refused before any own step was taken back
    _ = own_seq


def test_undo_before_and_after_the_reveal_of_the_objective(registry: StaticDataRegistry) -> None:
    """T-0944: "Done scoring" of the speaker may be taken back while the card lies face down;
    nobody takes the revealed card back."""
    from src.core import status_phase
    from tests import test_status_phase as status_t

    def chain(speaker: str) -> list[Step]:
        scoring = status_t._enter_status(status_t._state(registry))
        scoring.speaker_id = speaker
        for pid in ("p1", "p2"):
            scoring = status_phase.finish_scoring(scoring, registry, pid)
        waiting = status_phase.finish_scoring(scoring, registry, "p3")
        return [
            Step(1, "status:finish-scoring", "p2", scoring),
            Step(2, "status:finish-scoring", "p3", waiting),
            Step(3, "status:reveal", speaker, status_phase.reveal(waiting, registry, speaker)),
        ]

    own = chain("p3")
    assert player_undo.undo_target(own[:2], "p3").seq == 1
    assert player_undo.undo_target(own, "p3").reason == "A deck was drawn from or shuffled"
    other = chain("p1")
    reason = player_undo.undo_target(other[:2], "p3").reason
    assert reason == "The turn has passed to another player"
    assert player_undo.undo_target(other, "p1").reason == "A deck was drawn from or shuffled"
