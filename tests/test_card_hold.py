"""Testy hold-play i kart Sabotage (RULES.md 53.6, 54.11): karta czeka na koniec okna."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from src.api.actor import ACTOR_HEADER
from src.api.app import create_app
from src.api.demo_map import build_demo_grid
from src.core import (
    action_cards,
    board_graph,
    card_draw,
    card_hold,
    exploration,
    invasion,
    reaction_cards,
    reaction_window,
    rules_hooks,
    variants,
)
from src.core.event_store import EventStore
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine.actions import EngineContext, HeldRelease, apply_and_settle

NOW = 1000.0
WINDOW = reaction_window.MAX_SECONDS  # the longest network window (54.11)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _state(
    p1_hand: list[str], p2_hand: list[str], *, deck: bool = True, tactical: bool = False
) -> GameState:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        active_system="101" if tactical else None,
        tactical_step=TacticalStep.MOVEMENT if tactical else None,
        players={
            "p1": PlayerState(player_id="p1", color="red", trade_goods=1),
            "p2": PlayerState(player_id="p2", color="blue"),
            "p3": PlayerState(player_id="p3", color="green"),
        },
        systems={"101": SystemState(position="101", system_id="18")},
    )
    state.players["p1"].private.action_cards = list(p1_hand)
    state.players["p2"].private.action_cards = list(p2_hand)
    if deck:
        state.decks.action_card_deck = ["filler"]
    return state


def _industrial(registry: StaticDataRegistry) -> tuple[str, list[str]]:
    planets = [
        pid
        for pid in sorted(registry.planets)
        if exploration.planet_traits(registry, pid) == ["industrial"]
    ][:2]
    return "industrial_initiative", planets


def _own(state: GameState, planets: list[str]) -> None:
    state.systems["101"].planet_owners = {p: "p1" for p in planets}


def _play(state: GameState, registry: StaticDataRegistry, card: str, *, params=None) -> GameState:  # type: ignore[no-untyped-def]
    new, _ = action_cards.play_action_card(
        state, registry, "p1", card, params or {}, now=NOW
    )
    return new


# --- filtr jawny: zachowanie natychmiastowe ---------------------------------------------------


def test_bez_now_karta_wykonuje_sie_od_razu(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    new, _ = action_cards.play_action_card(state, registry, "p1", card)
    assert new.held_play is None
    assert new.players["p1"].trade_goods == 3


def test_brak_kart_u_innych_wykonuje_od_razu(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], [])
    _own(state, planets)
    new = _play(state, registry, card)
    assert new.held_play is None
    assert new.players["p1"].trade_goods == 3


def test_wszystkie_sabotage_odrzucone_wykonuje_od_razu(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["fs1"])
    _own(state, planets)
    state.decks.action_card_discard = list(card_hold.SABOTAGE_IDS)
    assert _play(state, registry, card).held_play is None


def test_brak_talii_kart_akcji_wykonuje_od_razu(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["fs1"], deck=False)
    _own(state, planets)
    assert _play(state, registry, card).held_play is None


def test_okno_otwiera_sie_tak_samo_bez_sabotage_w_rece(registry: StaticDataRegistry) -> None:
    """Treść ręki nie steruje zachowaniem: ktokolwiek z kartą akcji dostaje okno."""
    card, planets = _industrial(registry)
    for hand in (["sabo1"], ["fs1"]):
        state = _state([card], hand)
        _own(state, planets)
        held = _play(state, registry, card).held_play
        assert held is not None
        assert held.eligible == ["p2"]


# --- stan w trakcie okna -----------------------------------------------------------------------


def test_karta_czeka_na_stole_a_efekt_sie_nie_wykonal(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    new = _play(state, registry, card)
    assert new.held_play is not None
    assert new.held_play.card_id == card
    assert new.held_play.opened_at == NOW
    assert new.players["p1"].private.action_cards == []
    assert new.decks.action_card_discard == []
    assert new.players["p1"].trade_goods == 1  # efekt jeszcze się nie wykonał
    assert new.players["p1"].took_action_this_turn  # akcja zużyta od razu


def test_efekt_z_losowaniem_wykonuje_sie_dopiero_przy_zwolnieniu(
    registry: StaticDataRegistry,
) -> None:
    planet = next(
        pid
        for pid in sorted(registry.planets)
        if exploration.planet_traits(registry, pid) == ["hazardous"]
    )
    state = _state(["plague"], ["sabo1"])
    state.rng_seed = 7
    state.systems["101"].planet_owners = {planet: "p2"}
    state.systems["101"].planet_units = {planet: {"p2": {"infantry": 12}}}
    held = _play(state, registry, "plague", params={"planet": planet})
    assert held.held_play is not None
    assert held.rng_counter == state.rng_counter and held.table_roll_seq == state.table_roll_seq
    assert held.systems["101"].planet_units[planet]["p2"]["infantry"] == 12
    released = card_hold.release(held, registry, "p1", now=NOW + WINDOW)
    assert released.held_play is None
    assert released.table_roll is not None and released.table_roll["kind"] == "plague"
    assert released.table_roll_seq == state.table_roll_seq + 1


def test_zle_parametry_odrzucane_przy_zagraniu_nie_przy_zwolnieniu(
    registry: StaticDataRegistry,
) -> None:
    state = _state(["plague"], ["sabo1"])
    with pytest.raises(ValueError, match="zzz"):
        _play(state, registry, "plague", params={"planet": "zzz"})
    assert state.players["p1"].private.action_cards == ["plague"]


# --- zwolnienie: pasy / czas -------------------------------------------------------------------


def test_pasy_nie_skracaja_okna_a_silnik_pasuje_za_graczy_bez_sabotage(
    registry: StaticDataRegistry,
) -> None:
    """54.11: p3 bez Sabotage spasowany od razu; pas p2 nie kończy okna - kończy je czas."""
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    state.players["p3"].private.action_cards = ["fs1"]
    held = _play(state, registry, card)
    assert held.held_play is not None and held.held_play.eligible == ["p2", "p3"]
    assert held.held_play.passed == ["p3"] and held.held_play.seconds == WINDOW
    both = card_hold.pass_hold(held, registry, "p2")
    assert both.held_play is not None and both.held_play.passed == ["p3", "p2"]
    with pytest.raises(ValueError, match="still open"):
        card_hold.release(both, registry, "p1", now=NOW + reaction_window.MIN_SECONDS - 1)
    done = card_hold.release(both, registry, "p1", now=NOW + WINDOW)
    assert done.held_play is None
    assert done.players["p1"].trade_goods == 3
    assert done.decks.action_card_discard == [card]


def test_zagrywajacy_nie_moze_pasowac_za_innych(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    held = _play(state, registry, card)
    with pytest.raises(ValueError, match="pass for the other"):
        card_hold.pass_hold(held, registry, "p1")
    with pytest.raises(ValueError, match="cannot respond"):
        card_hold.pass_hold(held, registry, "p3")  # p3 nie ma kart akcji
    twice = card_hold.pass_hold(
        _two_eligible(registry), registry, "p2"
    )
    with pytest.raises(ValueError, match="already passed"):
        card_hold.pass_hold(twice, registry, "p2")


def _two_eligible(registry: StaticDataRegistry) -> GameState:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    state.players["p3"].private.action_cards = ["fs1"]
    return _play(state, registry, card)


def test_timeout_zwalnia_a_wczesniej_nie(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    held = _play(state, registry, card)
    with pytest.raises(ValueError, match="still open"):
        card_hold.release(held, registry, "p1", now=NOW + reaction_window.MIN_SECONDS - 1)
    done = card_hold.release(held, registry, "p1", now=NOW + WINDOW)
    assert done.held_play is None
    assert done.players["p1"].trade_goods == 3
    assert done.decks.action_card_discard == [card]
    assert done.players["p1"].private.action_cards == []


# --- blokada innych akcji ----------------------------------------------------------------------


def test_inne_akcje_zablokowane_w_trakcie_okna(registry: StaticDataRegistry) -> None:
    from src.core import component_action, tactical, turn_flow

    card, planets = _industrial(registry)
    state = _state([card, "fs1"], ["sabo1"])
    _own(state, planets)
    held = _play(state, registry, card)
    with pytest.raises(ValueError, match="Sabotage"):
        turn_flow.end_turn(held, "p1")
    with pytest.raises(ValueError, match="Sabotage"):
        turn_flow.pass_turn(held, "p1")
    with pytest.raises(ValueError, match="Sabotage"):
        turn_flow.next_phase(held)
    with pytest.raises(ValueError, match="Sabotage"):
        component_action.play_component_action(held, "p1", "x")
    from src.api.demo_map import build_demo_grid

    with pytest.raises(ValueError, match="timing window"):
        tactical.activate_system(held, build_demo_grid(registry), "101")

    with pytest.raises(ValueError, match="Sabotage"):
        action_cards.play_action_card(held, registry, "p1", "fs1", now=NOW)
    rows = {r["card_id"]: r for r in action_cards.playability(held, registry, "p1")}
    assert not rows["fs1"]["playable"]


# --- Sabotage ----------------------------------------------------------------------------------


def test_sabotage_anuluje_karte_action(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    held = _play(state, registry, card)
    assert action_cards.playability(held, registry, "p2")[0]["playable"]
    done, implemented = action_cards.play_action_card(held, registry, "p2", "sabo1", now=NOW)
    assert implemented
    assert done.held_play is None
    assert done.players["p1"].trade_goods == 1  # efekt się nie wykonał
    assert not done.players["p1"].took_action_this_turn  # inna akcja albo pas
    assert sorted(done.decks.action_card_discard) == sorted([card, "sabo1"])
    assert done.players["p2"].private.action_cards == []


def test_sabotage_anuluje_karte_reakcji(registry: StaticDataRegistry) -> None:
    state = _state(["fs1"], ["sabo2"], tactical=True)
    held = _play(state, registry, "fs1")
    assert held.held_play is not None and not held.held_play.is_action
    assert not held.players["p1"].took_action_this_turn
    done, _ = action_cards.play_action_card(held, registry, "p2", "sabo2", now=NOW)
    assert done.held_play is None
    assert sorted(done.decks.action_card_discard) == ["fs1", "sabo2"]
    assert not done.active_effects  # Flank Speed nie dodał efektu


def test_reakcja_bez_sabotage_wykonuje_sie_po_zwolnieniu(registry: StaticDataRegistry) -> None:
    state = _state(["fs1"], ["fs2"], tactical=True)
    held = _play(state, registry, "fs1")
    assert held.held_play is not None and held.held_play.passed == ["p2"]  # auto-pas: bez Sabotage
    done = card_hold.release(held, registry, "p1", now=NOW + WINDOW)
    assert done.held_play is None
    assert len(done.active_effects) == 1
    assert done.decks.action_card_discard == ["fs1"]


def test_sabotage_nie_anuluje_sabotage(registry: StaticDataRegistry) -> None:
    state = _state(["sabo1"], ["sabo2"], tactical=True)
    # Sabotage nie ma okna w żadnym stanie bez karty czekającej - i sama nie otwiera okna hold.
    assert card_hold.eligible_players(state, "p1", "sabo1") == []
    with pytest.raises(ValueError, match="no open window"):
        action_cards.play_action_card(state, registry, "p1", "sabo1", now=NOW)
    # Karta, która jest już w held_play, nie jest Sabotage (okno dostawcy).
    from src.core import reaction_cards

    assert reaction_cards.open_windows(state) == [
        w for w in reaction_cards.open_windows(state) if w.event.value != "cards.action_played"
    ]


def test_sabotage_tylko_inny_gracz_i_tylko_uprawniony(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    state.players["p1"].private.action_cards.append("sabo3")
    held = _play(state, registry, card)
    with pytest.raises(ValueError, match="no open window"):
        action_cards.play_action_card(held, registry, "p1", "sabo3", now=NOW)  # własna karta


def test_sabotage_gra_takze_po_pasie(registry: StaticDataRegistry) -> None:
    """User decision 2026-11-30: passing (in the window or in the round) does not forbid it."""
    passed = card_hold.pass_hold(_two_eligible(registry), registry, "p2")
    assert passed.held_play is not None and "p2" in passed.held_play.passed
    passed.players["p2"].passed = True  # also passed in the action phase
    passed.players["p2"].private.action_cards.append("sabo1")
    row = next(
        r for r in action_cards.playability(passed, registry, "p2") if r["card_id"] == "sabo1"
    )
    assert row["playable"]
    done = action_cards.play_action_card(passed, registry, "p2", "sabo1", now=NOW)[0]
    before = passed.players["p2"].private.action_cards.count("sabo1")
    assert done.players["p2"].private.action_cards.count("sabo1") == before - 1
    assert done.held_play is None  # the played card was cancelled


# --- API ---------------------------------------------------------------------------------------


def _client(state: GameState, clock: list[float]) -> TestClient:
    app = create_app(store=EventStore(), initial_state=state, now=lambda: clock[0])
    return TestClient(app)


def test_api_play_pass_release_i_blokada(registry: StaticDataRegistry) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    clock = [NOW]
    client = _client(state, clock)
    body = {"actor_id": "p1", "player_id": "p1", "card_id": card}
    resp = client.post("/action-card/play", json=body)
    assert resp.status_code == 200, resp.text
    assert resp.json()["held"] is True
    # blokada: End turn i zmiana fazy => 422; God-Mode i karty wolno
    assert client.post("/turn/end", json={"player_id": "p1"}).status_code == 422
    assert client.post("/phase/next").status_code == 422
    assert client.post("/tactical/activate", json={"position": "101"}).status_code == 422
    # zagrywający nie pasuje za innych; za wcześnie na zwolnienie (T-0485: 200, nie 422)
    assert client.post("/action-card/held/pass", json={"actor_id": "p1"}).status_code == 422
    early = client.post("/action-card/held/release", json={"actor_id": "p1"})
    assert early.status_code == 200, early.text
    assert early.json()["released"] is False
    assert client.get("/state").json()["state"]["held_play"] is not None
    clock[0] = NOW + WINDOW + 1
    done = client.post("/action-card/held/release", json={"actor_id": "p1"})
    assert done.status_code == 200, done.text
    assert done.json()["released"] is True
    assert client.get("/state").json()["state"]["held_play"] is None


def test_api_web_data_pokazuje_held_a_pas_jedynego_pytanego_konczy(
    registry: StaticDataRegistry,
) -> None:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    client = _client(state, [NOW])
    client.post("/action-card/play", json={"actor_id": "p1", "player_id": "p1", "card_id": card})
    from src.api.web_game import _held_play

    held = _held_play(client.app.state.ctx.service.current_state(), registry)  # type: ignore[attr-defined]
    assert held is not None
    assert held["playerId"] == "p1" and held["cardId"] == card
    assert held["eligible"] == ["p2"] and held["passed"] == []
    assert held["holdSeconds"] == WINDOW and held["openedAt"] == NOW
    # T-0485: the payload carries the server window key the client sends back on release.
    current_held = client.app.state.ctx.service.current_state().held_play  # type: ignore[attr-defined]
    assert current_held is not None and held["key"] == card_hold.hold_key(current_held)
    assert held["cardName"] and held["text"]
    assert client.post("/action-card/held/pass", json={"actor_id": "p2"}).status_code == 200
    assert client.app.state.ctx.service.current_state().held_play is None  # type: ignore[attr-defined]


def test_api_stale_lub_klucz_release_nie_jest_bledem(registry: StaticDataRegistry) -> None:
    """T-0485 (PT-21): a stale-key automatic release is 200 ``released: false`` and
    changes nothing - with no window, against a different window, and after the
    window already closed. No key + nothing held stays 422; after expiry the
    CORRECT key still releases."""
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    clock = [NOW]
    client = _client(state, clock)

    # Nothing held: no key -> 422 (real misuse); a stale key -> harmless no-op.
    assert client.post("/action-card/held/release", json={"actor_id": "p1"}).status_code == 422
    stale = client.post(
        "/action-card/held/release", json={"actor_id": "p1", "key": "p1|gone|1.0"}
    )
    assert stale.status_code == 200, stale.text
    assert stale.json()["released"] is False

    resp = client.post(
        "/action-card/play", json={"actor_id": "p1", "player_id": "p1", "card_id": card}
    )
    assert resp.status_code == 200 and resp.json()["held"] is True
    from src.api.web_game import _held_play

    payload = _held_play(client.app.state.ctx.service.current_state(), registry)  # type: ignore[attr-defined]
    assert payload is not None and payload["key"]

    # A different (stale) key never releases this window - not even after expiry.
    clock[0] = NOW + WINDOW + 1
    stale = client.post(
        "/action-card/held/release", json={"actor_id": "p1", "key": "p1|other|999.0"}
    )
    assert stale.status_code == 200, stale.text
    assert stale.json()["released"] is False
    assert client.get("/state").json()["state"]["held_play"] is not None

    # The correct server key releases exactly this window.
    done = client.post(
        "/action-card/held/release", json={"actor_id": "p1", "key": payload["key"]}
    )
    assert done.status_code == 200, done.text
    assert done.json()["released"] is True
    assert client.get("/state").json()["state"]["held_play"] is None

    # Retrying with the now-closed window's key is again a no-op; without a key, 422.
    stale = client.post(
        "/action-card/held/release", json={"actor_id": "p1", "key": payload["key"]}
    )
    assert stale.status_code == 200 and stale.json()["released"] is False
    assert client.post("/action-card/held/release", json={"actor_id": "p1"}).status_code == 422


def test_api_wczesny_probe_held_release_nie_zapisuje_migawki(
    registry: StaticDataRegistry,
) -> None:
    """T-0485: the once-per-second held-release probe answers 200 ``released: false`` early and
    writes no snapshot at all - it is the client's clock (54.11). A real action writes exactly
    its own snapshot, with no presence bookkeeping on top (54.12 e removed)."""
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    client = _client(state, [NOW])
    resp = client.post(
        "/action-card/play", json={"actor_id": "p1", "player_id": "p1", "card_id": card}
    )
    assert resp.status_code == 200 and resp.json()["held"] is True
    service = client.app.state.ctx.service  # type: ignore[attr-defined]
    size = service.history_info().history_size

    probe = client.post(
        "/action-card/held/release",
        json={"actor_id": "p1"},
        headers={ACTOR_HEADER: "p1"},
    )
    assert probe.status_code == 200, probe.text
    assert probe.json()["released"] is False  # early: the window is still open
    assert service.history_info().history_size == size

    assert client.post(
        "/chat/send", json={"player_id": "p1", "text": "hi"}, headers={ACTOR_HEADER: "p1"}
    ).status_code == 200
    assert service.history_info().history_size == size  # no presence snapshot on top either


def test_api_held_release_by_non_owner_after_the_moment(registry: StaticDataRegistry) -> None:
    """Anyone may release an expired hold (the server clock decides, not the owner): a viewer
    who is not the card's owner posts the release with their own seat and it closes (54.11)."""
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    clock = [NOW]
    client = _client(state, clock)
    resp = client.post(
        "/action-card/play", json={"actor_id": "p1", "player_id": "p1", "card_id": card}
    )
    assert resp.status_code == 200 and resp.json()["held"] is True

    clock[0] = NOW + WINDOW + 1
    released = client.post(
        "/action-card/held/release",
        json={"actor_id": "p2"},
        headers={ACTOR_HEADER: "p2"},
    )
    assert released.status_code == 200, released.text
    assert released.json()["released"] is True
    assert client.get("/state").json()["state"]["held_play"] is None


def test_cancel_counter_gives_restored_window_fresh_time(registry: StaticDataRegistry) -> None:
    """Instinct Training cancels a waiting Sabotage just before its moment: the restored window
    gets a fresh secret time of its own, not the counter window's leftover fraction (54.11)."""
    state = _held_industrial(registry)
    countered = card_hold.begin_counter(state, registry, "p2", "sabo1", {}, ["p1"], now=NOW)
    held = countered.held_play
    assert held is not None and held.counter is not None
    held.opened_at = NOW
    held.closes_after = 5.0  # the counter window is about to end
    held.seconds = reaction_window.MAX_SECONDS
    card = held.card_id
    fresh = reaction_window.close_moment(
        countered, f"{countered.round_number}|held|p1|{card}|restored"
    )

    card_hold.cancel_by_component(countered)

    restored = countered.held_play
    assert restored is not None and restored.counter is None
    assert restored.closes_after == 5.0 + fresh
    # The public maximum grows by the constant longest time, never by the draw (54.11).
    assert restored.seconds == reaction_window.MAX_SECONDS + reaction_window.MAX_SECONDS
    _, early = card_hold.try_release(countered, registry, "p1", now=NOW + 5.0 + fresh - 0.1)
    assert early is False  # the second Sabotage has real time, not 0.1 s
    done, released = card_hold.try_release(countered, registry, "p1", now=NOW + 5.0 + fresh + 0.1)
    assert released is True and done.held_play is None


def test_restored_window_public_max_does_not_reveal_the_draw(
    registry: StaticDataRegistry,
) -> None:
    """Two restores with different secret draws show the same public maximum ("up to Ns" in the
    banner), the secret moment never exceeds it, and "More time" keeps that true (54.11)."""
    restored_states = []
    seen_draws = set()
    for seed in range(1, 40):
        state = _held_industrial(registry)
        state.rng_seed = seed
        countered = card_hold.begin_counter(state, registry, "p2", "sabo1", {}, ["p1"], now=NOW)
        held = countered.held_play
        assert held is not None
        held.opened_at = NOW
        held.closes_after = 5.0
        held.seconds = reaction_window.MAX_SECONDS
        fresh = reaction_window.close_moment(
            countered, f"{countered.round_number}|held|p1|{held.card_id}|restored"
        )
        card_hold.cancel_by_component(countered)
        restored = countered.held_play
        assert restored is not None and restored.closes_after is not None
        assert restored.closes_after <= restored.seconds
        if fresh in seen_draws:
            continue
        seen_draws.add(fresh)
        restored_states.append(countered)
        if len(restored_states) == 2:
            break
    assert len(restored_states) == 2 and len(seen_draws) == 2  # really different draws
    first, second = (s.held_play for s in restored_states)
    assert first is not None and second is not None
    assert first.closes_after is not None and second.closes_after is not None
    assert first.closes_after != second.closes_after  # the secret moments differ...
    assert first.seconds == second.seconds  # ...the public maximum does not
    moment_before = first.closes_after
    extended = card_hold.ask_for_time(restored_states[0], "p2")
    held_after = extended.held_play
    assert held_after is not None and held_after.closes_after is not None
    assert held_after.closes_after == moment_before + reaction_window.WAIT_EXTENSION_SECONDS
    assert held_after.closes_after <= held_after.seconds


def test_engine_held_release_closes_the_hold(registry: StaticDataRegistry) -> None:
    """The engine path mirrors the HTTP release route: the hold closes, nothing else is written."""
    state = _held_industrial(registry)
    assert state.held_play is not None
    ctx = EngineContext(registry=registry, grid=HexGrid(), now=NOW + WINDOW)

    after = apply_and_settle(state, ctx, HeldRelease(player_id="p1"))

    assert after.held_play is None  # the release really happened


def test_core_try_release_wczesne_i_stale_klucz(registry: StaticDataRegistry) -> None:
    """T-0485 core mirror of ``reaction_pause.try_release``: early/stale -> (state,
    False) unchanged; expired -> (new state, True); ``release`` still raises."""
    held_state = _held_industrial(registry)
    assert held_state.held_play is not None
    key = card_hold.hold_key(held_state.held_play)
    untouched, released = card_hold.try_release(
        held_state, registry, "p1", now=NOW + reaction_window.MIN_SECONDS - 1, key=key
    )
    assert released is False and untouched is held_state
    untouched, released = card_hold.try_release(
        held_state, registry, "p1", now=NOW + WINDOW + 1, key="stale"
    )
    assert released is False and untouched is held_state
    done, released = card_hold.try_release(
        held_state, registry, "p1", now=NOW + WINDOW, key=key
    )
    assert released is True and done.held_play is None
    with pytest.raises(ValueError, match="still open"):
        card_hold.release(held_state, registry, "p1", now=NOW + reaction_window.MIN_SECONDS - 1)
    # Attempt 2 nit: the raising wrapper names the stale case, not "still open".
    with pytest.raises(ValueError, match="does not match the open window"):
        card_hold.release(held_state, registry, "p1", now=NOW + WINDOW + 1, key="stale")
    with pytest.raises(ValueError, match="no card waiting"):
        card_hold.release(done, registry, "p1", now=NOW + WINDOW + 1, key=key)


def _held_industrial(registry: StaticDataRegistry) -> GameState:
    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    return _play(state, registry, card)


# --- T-0886: Sabotage window facts + public close result --------------------


def test_fakty_okna_sabotage_to_gracz_i_karta(registry: StaticDataRegistry) -> None:
    """Held-play facts name who played which card; the web payload carries them."""
    from src.api.web_game import _held_play
    from src.core import visibility

    card, _planets = _industrial(registry)
    held = _held_industrial(registry)
    assert held.held_play is not None and held.held_play.facts is not None
    assert held.held_play.facts.actor == "p1"
    assert held.held_play.facts.card == card
    payload = _held_play(visibility.project_strict(held, "p3"), registry)
    assert payload is not None and payload["facts"]["card"] == card
    assert payload["facts"]["actor"] == "p1"


def test_fakty_sabotage_niezalezne_od_kart_w_obcych_recach(registry: StaticDataRegistry) -> None:
    """Privacy (T-0886): states differing only in another player's hand project
    the same held-play payload for a third player."""
    from src.api.web_game import _held_play
    from src.core import visibility

    card, planets = _industrial(registry)

    def held_payload(p2_hand: list[str]) -> dict[str, object]:
        state = _state([card], p2_hand)
        _own(state, planets)
        held = _play(state, registry, card)
        payload = _held_play(visibility.project_strict(held, "p3"), registry)
        assert payload is not None
        return payload

    a = held_payload(["sabo1"])
    b = held_payload(["dh1"])
    assert a == b
    assert "dh1" not in str(b)


def test_wynik_okna_sabotage_rozwiazana_i_anulowana(registry: StaticDataRegistry) -> None:
    """Close results: a resolved card reports ``cancelled=False``; a Sabotage
    cancel reports ``cancelled=True`` with the held card id."""
    card, _planets = _industrial(registry)
    held = _held_industrial(registry)
    done = card_hold.resolve(held, registry)
    assert done.window_result is not None
    assert done.window_result.kind == "sabotage"
    assert done.window_result.card_id == card
    assert done.window_result.cancelled is False

    held2 = _held_industrial(registry)
    cancelled, _implemented = action_cards.play_action_card(
        held2, registry, "p2", "sabo1", now=NOW
    )
    assert cancelled.window_result is not None
    assert cancelled.window_result.card_id == card
    assert cancelled.window_result.cancelled is True
    # Ordinary Sabotage names who cancelled, in exactly one seq step.
    assert cancelled.window_result.played_by == ["p2"]
    assert cancelled.window_result.seq == 1 and cancelled.window_result_seq == 1


def test_fakty_hold_tylko_z_instrumentow_karty(registry: StaticDataRegistry) -> None:
    """Point 4/9: raw params never become facts unchecked - a planet must be a
    known catalogue id AND a card input, target/system need such an input, the
    event window's target is not the card's target, and a technology to be
    researched is nowhere in the serialised facts."""
    state = _state(["fs1"], ["sabo1"], tactical=True)
    held = card_hold.begin(
        state, registry, "p1", "fs1",
        {"target": "p2", "technology": "future_tech", "planet": "trust me"}, ["p2"],
        now=NOW, is_action=False,
        window={
            "event": "combat.roll", "moment": "after",
            "ctx": {"player": "p3", "target": "p3", "position": "101"},
        },
    )
    assert held.held_play is not None and held.held_play.facts is not None
    facts = held.held_play.facts
    assert facts.target is None  # fs1 has no target input; window target is not the card's
    assert facts.planet is None  # "trust me" is not a catalogue planet (nor an fs1 input)
    assert facts.card == "fs1"
    serialised = str(facts.model_dump())
    assert "future_tech" not in serialised
    assert "trust me" not in serialised


def test_fakty_hold_system_z_instrumentu_karty(registry: StaticDataRegistry) -> None:
    """Point 4 positive: a system param counts when the card has that input
    (Diplomacy Rider chooses ``position``)."""
    state = _state(["diplo_rider"], ["sabo1"], tactical=True)
    state.systems["101"].planet_owners = {"abaddon": "p1"}
    held = card_hold.begin(
        state, registry, "p1", "diplo_rider", {"position": "101"}, ["p2"],
        now=NOW, is_action=False,
    )
    assert held.held_play is not None and held.held_play.facts is not None
    assert held.held_play.facts.system == "101"
    assert held.held_play.facts.card == "diplo_rider"


def test_solo_hold_w_te_samej_kroku_bez_wyniku(registry: StaticDataRegistry) -> None:
    """Point 2: in solo a card resolves inside ``begin`` - the window opened
    and closed in one step, so NO result is recorded."""
    from src.core.game_state import ControlType

    card, planets = _industrial(registry)
    state = _state([card], ["sabo1"])
    _own(state, planets)
    for pid in ("p2", "p3"):
        state.players[pid].control_type = ControlType.BOT
    done = _play(state, registry, card)
    assert done.held_play is None  # resolved at once, nobody could answer
    assert done.window_result is None and done.window_result_seq == 0


def test_otwarty_hold_zamkniety_przez_pas_ma_wynik(registry: StaticDataRegistry) -> None:
    """Point 2 opposite: a hold that was really open and closes later through
    ``settle_answered`` (everybody passed) DOES record its result."""
    held = _held_industrial(registry)
    assert held.held_play is not None  # p2 is human with Sabotage: window stays open
    done = card_hold.pass_hold(held, registry, "p2")
    assert done.held_play is None
    assert done.window_result is not None
    assert done.window_result.kind == "sabotage" and done.window_result.cancelled is False
    assert done.window_result.seq == 1


def test_counter_resolve_jeden_krok_seq_i_nazwa_kanclerza(registry: StaticDataRegistry) -> None:
    """Point 6: a counter Sabotage resolving is ONE close (one seq step) naming
    the player whose Sabotage cancelled the waiting card."""
    card, _planets = _industrial(registry)
    held = _held_industrial(registry)
    countered = card_hold.begin_counter(held, registry, "p2", "sabo1", {}, ["p1"], now=NOW)
    done = card_hold.resolve(countered, registry)
    assert done.window_result is not None
    assert done.window_result.seq == 1 and done.window_result_seq == 1
    assert done.window_result.card_id == card
    assert done.window_result.cancelled is True
    assert done.window_result.played_by == ["p2"]

# --- T-0886 attempt 4: what every action card's inputs let the Sabotage window show ---------

_NO_PLACE_OR_PLAYER = "its choices name no place and no player"
_SOURCE_ONLY = "names only where the unit comes from, not where the card lands"
_SEVERAL = "names several places at once; the facts hold one"
# Cards whose place / player the window cannot show, and why. A new card with inputs either
# shows something or is added here with a reason.
_NOT_SHOWN: dict[str, dict[str, str]] = {
    "official": {
        **dict.fromkeys(
            (
                "arch_expedition", "bribery", "courageous", "dh1", "dh2", "dh3", "dh4",
                "divert_funding", "f_researched", "fire_team", "imp_rider", "impersonation",
                "investments", "lead_rider", "lieinwait", "overrule", "plagiarize",
                "politic_rider", "repeal", "reveal_prototype", "sanction", "sh1", "sh2", "sh3",
                "sh4", "strategize1", "strategize2", "strategize3", "strategize4", "summit",
                "tech_rider", "trade_rider",
            ),
            _NO_PLACE_OR_PLAYER,
        ),
        **dict.fromkeys(("rescue", "upgrade"), _SOURCE_ONLY),
        **dict.fromkeys(("f_conscription", "refit", "scuttle"), _SEVERAL),
        **dict.fromkeys(
            ("s_retreat1", "s_retreat2", "s_retreat3", "s_retreat4"),
            "`destination` is where the ships go; the window names the combat's system",
        ),
        "ghost_squad": "`to_planet` is one end of a move; the window names the system",
        "experimental": "`dock` packs position and zone into one text",
    },
    "pax": {
        **dict.fromkeys(
            ("abs", "bribery", "dh1", "dh2", "dh3", "dh4", "hack", "overrule"),
            _NO_PLACE_OR_PLAYER,
        ),
        "ghost_squad": "`infantry_planet` is a landed-on planet; the window names the landing",
        "lucky": "one packed target per die (`target_0`...), possibly several",
    },
}


def _rich_state(card: str, *, pax: bool = False) -> GameState:
    """A table on which nearly every action card has a target to choose."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        active_system="101",
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", home_position="103", trade_goods=9,
                exhausted_planets=["industrex"],
            ),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="arborec", home_position="105",
                relic_fragments=["crf1"],
            ),
            "p3": PlayerState(player_id="p3", color="green", faction="hacan"),
        },
        systems={
            "000": SystemState(
                position="000", system_id="18", command_tokens=["p1"],
                space_units={"p1": {"dreadnought": 1, "cruiser": 1}},
            ),
            "101": SystemState(
                position="101", system_id="35",
                planet_owners={"bereg": "p2", "lirtaiv": "p1"},
                planet_units={"bereg": {"p2": {"pds": 1, "spacedock": 1, "infantry": 1}}},
                space_units={"p1": {"infantry": 1}, "p2": {"destroyer": 1}},
            ),
            "102": SystemState(
                position="102", system_id="115", planet_owners={"industrex": "p1"},
                planet_units={"industrex": {"p1": {"infantry": 2}}},
                space_units={"p1": {"carrier": 1}},
            ),
            "106": SystemState(position="106", system_id="39", frontier_token=True),
        },
        # p1 is about to be elected (the PAX Confusing Legal Text needs it).
        agenda=AgendaPhaseState(
            step=AgendaStep.COUNTED, kind="player", outcomes=["p1", "p2"], pending_outcome="p1"
        ),
    )
    state.players["p1"].private.action_cards = [card]
    state.players["p2"].private.action_cards = ["sabo1", "fs1"]
    state.players["p2"].private.promissory_notes = ["ceasefire"]
    state.decks.action_card_deck = ["filler"]
    if pax:
        state.decks.content_set = variants.PAX
    return state


@pytest.fixture
def _demo_grid(registry: StaticDataRegistry) -> Iterator[None]:
    grid = build_demo_grid(registry)
    previous, bound = board_graph.grid_provider(), rules_hooks.bound_registry()
    board_graph.bind_grid_provider(lambda: grid)
    yield
    board_graph.bind_grid_provider(previous)
    rules_hooks.bind_registry(bound)


@pytest.mark.usefixtures("_demo_grid")
@pytest.mark.parametrize("version", ["official", "pax"])
def test_kazda_karta_z_wyborami_pokazuje_miejsce_i_gracza(
    version: str, registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every registered action card with inputs: each offered place / player reaches the facts of
    the Sabotage window; the cards that offer none are exactly the listed ones. The card is off
    the hand when the facts are read, so its inputs must not shrink because of that."""
    pax = version == "pax"
    reg = StaticDataRegistry(content_set=variants.PAX) if pax else registry
    rules_hooks.bind_registry(reg)
    landed = reaction_cards.OpenWindow(
        GameEvent.UNITS_COMMITTED, Moment.AFTER,
        {"player": "p2", "position": "101", "planet": "lirtaiv", "planets": ["lirtaiv"]},
    )
    monkeypatch.setattr(reaction_cards, "window_for", lambda *_args: landed)
    monkeypatch.setattr(reaction_cards, "matching_windows", lambda *_args: [landed])
    rules_hooks.effect_for("action_cards:plague")  # loads every hook module
    registered = (
        {key for _variant, key in rules_hooks._VARIANT_INPUTS} if pax
        else set(rules_hooks._INPUTS)
    )
    cards = sorted(k.split(":")[1] for k in registered if k.startswith("action_cards:"))
    assert len(cards) > 10
    silent = set()
    for card in cards:
        state = _rich_state(card, pax=pax)
        inputs_fn = rules_hooks.inputs_for(f"action_cards:{card}")
        assert inputs_fn is not None, card
        inputs = inputs_fn(state, reg, "p1")
        on_table = state.clone()
        card_draw.take_from_hand_to_table(on_table, "p1", card)
        assert inputs_fn(on_table, reg, "p1") == inputs, card
        shown = False
        for item in inputs:
            for option in item.get("options", []) if item["kind"] == "choice" else []:
                value = option["value"]
                params = value if item.get("merge") else {item["key"]: value}
                planet = params.get("planet")
                player = params.get("player") or params.get("owner")
                expected = (
                    params.get("position"),
                    reg.planets[planet].name if planet else None,
                    player if player in ("p2", "p3") else None,  # yourself / nobody: no name
                )
                held = card_hold.begin(
                    state, reg, "p1", card, params, ["p2"], now=NOW, is_action=True
                ).held_play
                assert held is not None and held.facts is not None
                facts = held.facts
                assert (facts.system, facts.planet, facts.target) == expected, (card, params)
                shown = shown or any(expected)
        if not shown:
            silent.add(card)
    assert silent == set(_NOT_SHOWN[version])


@pytest.mark.usefixtures("_demo_grid")
def test_fakty_hold_odrzucaja_obce_wartosci_sklejonych_wyborow(
    registry: StaticDataRegistry,
) -> None:
    """A merged choice offers its option's keys, not its own; a value that is not a system on
    the board, a catalogue planet or another seated player never becomes a public fact."""
    rules_hooks.bind_registry(registry)

    def facts(card: str, params: dict[str, object]) -> tuple[str | None, ...]:
        held = card_hold.begin(
            _rich_state(card), registry, "p1", card, params, ["p2"], now=NOW,
            is_action=True,
        ).held_play
        assert held is not None and held.facts is not None
        return held.facts.system, held.facts.planet, held.facts.target

    assert facts("jamming", {"position": "101", "player": "p2"}) == ("101", None, "p2")
    assert facts("jamming", {"position": "999", "player": "trust me"}) == (None, None, None)
    assert facts("jamming", {"position": ["101"], "player": "p1"}) == (None, None, None)
    assert facts("jamming", {"target": "p2", "planet": "bereg"}) == (None, None, None)
    assert facts("meltdown", {"planet": "trust me", "owner": "neutral"}) == (None, None, None)


@pytest.mark.usefixtures("_demo_grid")
def test_fakty_hold_miejsce_karty_przed_miejscem_okna(registry: StaticDataRegistry) -> None:
    """In The Silence Of Space names its own system, not the one whose activation opened the
    window it is played in."""
    rules_hooks.bind_registry(registry)
    held = card_hold.begin(
        _rich_state("silence_space"), registry, "p1", "silence_space",
        {"position": "102"}, ["p2"], now=NOW, is_action=False,
        window={
            "event": GameEvent.SYSTEM_ACTIVATED.value, "moment": Moment.AFTER.value,
            "ctx": {"player": "p1", "position": "101"},
        },
    ).held_play
    assert held is not None and held.facts is not None
    assert held.facts.system == "102"


@pytest.mark.parametrize("version", ["official", "pax"])
@pytest.mark.parametrize(
    ("landing", "planet"),
    [(("abaddon", "loki"), None), (("loki",), "Loki")],
    ids=["two_planets", "one_planet"],
)
def test_fakty_ghost_squad_po_ladowaniu_na_kilku_planetach(
    version: str, landing: tuple[str, ...], planet: str | None, registry: StaticDataRegistry
) -> None:
    """p1 lands on p3's Abaddon and p2's Loki, p2 answers with Ghost Squad: the Sabotage window
    names the system, never p3's planet. A landing on Loki alone still names Loki."""
    pax = version == "pax"
    reg = StaticDataRegistry(content_set=variants.PAX) if pax else registry
    grid = HexGrid()
    grid.place_system("000", "75", anomalies=set())
    grid.build_edges()
    state = _state([], ["ghost_squad"])
    state.players["p1"].private.action_cards = ["sabo1"]  # keeps the Sabotage window open
    state.active_system = "000"
    state.tactical_step = TacticalStep.INVASION
    if pax:
        state.decks.content_set = variants.PAX
    state.systems = {
        "000": SystemState(
            position="000", system_id="75", space_units={"p1": {"infantry": 2}},
            planet_owners={"abaddon": "p3", "loki": "p2", "ashtroth": "p2"},
            planet_units={
                "abaddon": {"p3": {"infantry": 1}},
                "loki": {"p2": {"infantry": 1}},
                "ashtroth": {"p2": {"infantry": 1}},
            },
        )
    }
    previous, bound = board_graph.grid_provider(), rules_hooks.bound_registry()
    board_graph.bind_grid_provider(lambda: grid)
    rules_hooks.bind_registry(reg)
    try:
        started = invasion.begin_invasion(state, grid, reg)
        landed = invasion.commit_ground_forces(
            started, reg, {p: {"infantry": 1} for p in landing}
        )
        new, _ = action_cards.play_action_card(
            landed, reg, "p2", "ghost_squad",
            {"to_planet": "loki", "units": [{"planet": "ashtroth", "base_type": "infantry"}]},
            now=NOW,
        )
    finally:
        board_graph.bind_grid_provider(previous)
        rules_hooks.bind_registry(bound)
    held = new.held_play
    assert held is not None and held.facts is not None
    assert (held.facts.actor, held.facts.card) == ("p2", "ghost_squad")
    assert (held.facts.system, held.facts.planet) == ("000", planet)
