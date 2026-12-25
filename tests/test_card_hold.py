"""Testy hold-play i kart Sabotage (RULES.md 53.6, 54.11): karta czeka na koniec okna."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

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
    ActiveCombat,
    AgendaPhaseState,
    AgendaStep,
    AgendaVote,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowFacts,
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

# --- T-0886 attempt 4 / T-0901: what every action card's inputs let the Sabotage window show ---

# Cards that announce nothing the window may name (R53 53.6), and why. A new card with inputs
# either shows something in the walk or is added here with a reason; a card listed here that
# starts showing something fails the walk until it is removed.
_TECH_NEVER_NAMED = "announces only technologies, which are never named before Sabotage"
_NOT_SHOWN: dict[str, dict[str, str]] = {
    "official": {
        "f_researched": (
            "pays and researches its technology only after the window; "
            + _TECH_NEVER_NAMED
        ),
        "reveal_prototype": (
            "researches its unit upgrade only after the window; "
            + _TECH_NEVER_NAMED
        ),
        "upgrade": (
            "announces a place only when no dreadnought is in reinforcements and one must "
            "be taken from the board; in the walk states reinforcements cover it"
        ),
        "lieinwait": (
            "looks at two hidden hands and takes a card from each; the choice is made "
            "while resolving, after Sabotage, and is never announced (no card, no player "
            "is named from the inputs)"
        ),
    },
    "pax": {},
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
            step=AgendaStep.COUNTED, kind="player", outcomes=["p1", "p2"], pending_outcome="p1",
            votes={"p2": AgendaVote(outcome="p2", votes=3)}, last_vote_by="p2",
        ),
    )
    state.players["p1"].private.action_cards = [card]
    state.players["p2"].private.action_cards = ["sabo1", "fs1"]
    state.players["p2"].strategy_cards = [1, 3]
    state.players["p3"].private.action_cards = ["fs1"]
    state.players["p1"].technologies = ["aida"]  # returnable (Divert Funding)
    state.players["p2"].technologies = ["amd"]  # plagiarizable from a neighbor
    state.players["p2"].private.promissory_notes = ["ceasefire"]
    state.decks.agenda_laws = {"censure": "for"}  # a law in play (Repeal Law)
    state.last_transaction = ["p2", "p3"]  # just finished (Lie in Wait)
    state.decks.action_card_deck = ["filler"]
    if pax:
        state.decks.content_set = variants.PAX
    return state


def _combat_state(card: str, *, pax: bool = False) -> GameState:
    """A rich table inside a space combat in 101: p1's cruiser can retreat, p2's destroyer
    sustained damage, p1's cruiser was destroyed (T-0901 walk states)."""
    state = _rich_state(card, pax=pax)
    state.systems["101"].space_units = {
        "p1": {"cruiser": 1, "infantry": 1},
        "p2": {"destroyer": 1},
    }
    state.systems["101"].damaged_units = {"space": {"p2": {"destroyer": 1}}}
    state.active_combat = ActiveCombat(
        kind="space", position="101", attacker="p1", defender="p2",
        step=CombatStep.ASSIGN, pending_hits={"p1": 1},
        rolls={"p1": [{"dice": [5, 9], "modifier": 0, "hitsOn": 6, "name": "Cruiser"}]},
        sustained_ships=[{"player": "p2", "base_type": "destroyer", "count": 1}],
        destroyed_ships=[{"player": "p1", "base_type": "cruiser", "hits_on": 5}],
    )
    return state


def _invasion_state(card: str, *, pax: bool = False) -> GameState:
    """A rich table inside an invasion of 101: p2 committed onto p1's Bereg, p1 controls
    Bereg and Lirta IV there with ground forces ready to move (T-0901 walk states)."""
    state = _rich_state(card, pax=pax)
    state.systems["101"].planet_owners = {"bereg": "p1", "lirtaiv": "p1"}
    state.systems["101"].planet_units = {
        "bereg": {"p1": {"infantry": 2, "mech": 1, "spacedock": 1}, "p2": {"pds": 1}},
        "lirtaiv": {"p1": {"infantry": 1}},
    }
    state.invasion = InvasionState(
        position="101", attacker="p2", phase=InvasionPhase.COMMIT,
        last_commit={"bereg": {"infantry": 1}},
        # p1 rolled Space Cannon Defense on Lirta IV (the PAX Lucky Shot window).
        log=[{
            "phase": "DEFENSE", "planet": "lirtaiv", "defender": "p1",
            "rolls": [{"owner": "p1", "dice": [9], "modifier": 0}],
        }],
    )
    return state


@pytest.fixture
def _demo_grid(registry: StaticDataRegistry) -> Iterator[None]:
    grid = build_demo_grid(registry)
    previous, bound = board_graph.grid_provider(), rules_hooks.bound_registry()
    board_graph.bind_grid_provider(lambda: grid)
    yield
    board_graph.bind_grid_provider(previous)
    rules_hooks.bind_registry(bound)


def _walk_param_sets(inputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One param set per offered choice option (multi: the first options), per number a value
    inside its range, and one combined set (T-0901 walk)."""
    sets: list[dict[str, Any]] = []
    combined: dict[str, Any] = {}
    for item in inputs:
        kind, key = item.get("kind"), str(item.get("key", ""))
        if kind == "choice":
            for index, option in enumerate(item.get("options", [])):
                value = option["value"]
                params = (
                    dict(value) if item.get("merge") and isinstance(value, dict)
                    else {key: value}
                )
                sets.append(params)
                if index == 0:  # the combined set takes one whole option per item, never a mix
                    for name, picked in params.items():
                        combined.setdefault(name, picked)
        elif kind == "multi":
            values = [o["value"] for o in item.get("options", [])][:2]
            for value in values:
                sets.append({key: [value]})
            if len(values) > 1:
                sets.append({key: values})
            if values:
                combined.setdefault(key, values[:1])
        elif kind == "number":
            low, high = int(item.get("min", 0)), int(item.get("max", 0))
            value = low + 1 if high > low else low
            sets.append({key: value})
            combined.setdefault(key, value)
    if combined:
        sets.append(combined)
    return sets


def _in_public_place(state: GameState, text: str) -> bool:
    """Spec mirror (attempt 2 correction): a card id counts only from a public
    place - discard pile, a law in play or the agenda being voted on, a play
    area or an exploration discard pile. Hands and decks never count."""
    decks = state.decks
    if text in decks.action_card_discard or text in decks.agenda_laws:
        return True
    if state.agenda is not None and state.agenda.agenda_id == text:
        return True
    if any(text in player.relic_fragments for player in state.players.values()):
        return True
    return any(text in pile for pile in decks.exploration_discard.values())


def _expected_facts(
    state: GameState,
    reg: StaticDataRegistry,
    inputs: list[dict[str, Any]],
    params: dict[str, Any],
) -> dict[str, Any]:
    """The exact facts a param set must announce (attempt 2 spec, written against the
    descriptors, not copied from the production classifier): systems, planets, players and
    targeted cards by shape; units counted; technologies named when gained/returned through
    a choice input; outcomes/strategy/trait/dice/pools/numbers announced with their meaning;
    the payment total as ``amount`` (``None`` without one); researched technologies and
    secret-objective returns nowhere."""
    from src.core.components import ComponentCategory
    from src.core.hooks import card_labels as labels

    positions = board_graph.board_positions(state)
    unit_types = {u.base_type for u in reg.units.values()}
    exp: dict[str, Any] = {
        "systems": [], "planets": [], "players": [], "units": [], "cards": [],
        "amount": None, "announced": [],
    }

    def add(bucket: str, value: str) -> None:
        if value and value not in exp[bucket]:
            exp[bucket].append(value)

    def announce(kind: str, text: str) -> None:
        if (kind, text) not in exp["announced"]:
            exp["announced"].append((kind, text))

    def walk_text(text: str) -> None:
        if text in ("", "space", "none", "drawn"):
            return
        if text.endswith("+galvanized") and text[: -len("+galvanized")] in unit_types:
            exp["units"].append(text[: -len("+galvanized")])
            return
        if "|" in text or text.startswith("space:"):
            for token in text.replace("|", ":").split(":"):
                walk_text(token)
            return
        if text in positions:
            add("systems", text)
        elif text in reg.planets:
            add("planets", reg.planets[text].name)
        elif text in state.players and text != "p1":  # yourself as a target: no name
            add("players", text)
        elif text in unit_types:
            exp["units"].append(text)  # counted, duplicates kept
        elif _in_public_place(state, text):
            frag = reg.catalog.get(ComponentCategory.EXPLORATION, text)
            if frag is not None and frag.name:
                announce("fragment", frag.name)
            else:
                add("cards", text)
        elif text in reg.technologies:
            announce("technology", f"{reg.technologies[text].name} technology")

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)
        elif isinstance(value, str):
            walk_text(value)

    def outcome_text(value: Any) -> str | None:
        if not isinstance(value, str) or value in ("", "space", "none", "drawn"):
            return None
        if value in state.players:
            faction = reg.factions.get(state.players[value].faction or "")
            return faction.name if faction is not None and faction.name else None
        if value in reg.planets:
            return reg.planets[value].name
        return f"{value[:1].upper()}{value[1:]}"

    def is_payment(item: dict[str, Any]) -> bool:
        return "payment" in item

    payment_tg_keys = {
        str(i["payment"].get("tradeGoods", "trade_goods")) for i in inputs if is_payment(i)
    }
    payment_total = 0
    has_payment = False
    for item in inputs:
        kind, key = item.get("kind"), str(item.get("key", ""))
        if kind == "number":
            value = params.get(key)
            if not isinstance(value, int) or isinstance(value, bool):
                continue
            if not int(item.get("min", 0)) <= value <= int(item.get("max", 0)):
                continue
            if key in payment_tg_keys:
                continue
            if key == "trade_goods":
                exp["amount"] = value or None
            elif key.startswith("carry_") and key[len("carry_"):] in unit_types:
                exp["units"].extend([key[len("carry_"):]] * value)
            elif value <= 0:
                continue
            elif key.startswith("tg_") and key[len("tg_"):].isdigit():
                name = labels.strategy_card_name(reg, int(key[len("tg_"):]))
                announce("number", f"{value} trade goods on {name}")
            else:
                label = str(item.get("label") or key)
                announce("number", f"{label[:1].lower()}{label[1:]}: {value}")
            continue
        if kind not in ("choice", "multi"):
            continue  # info/research: researched technology stays hidden
        options = item.get("options", [])
        if any(
            ((o.get("meta") or {}).get("ref") or {}).get("kind") == "objective" for o in options
        ):
            continue  # secret-objective returns stay private
        if item.get("merge"):
            for option in options:
                picked = option.get("value")
                if isinstance(picked, dict) and picked and all(
                    params.get(k) == v for k, v in picked.items()
                ):
                    walk(picked)
                    break
            continue
        raw = params.get(key)
        values = [raw] if kind == "choice" else raw if isinstance(raw, list) else []
        valid = [v for v in values if any(o.get("value") == v for o in options)]
        if key == "dice" and kind == "multi":
            if valid:
                announce("dice", f"rerolling {len(valid)} {'die' if len(valid) == 1 else 'dice'}")
            continue
        if key == "pools" and kind == "multi":
            for pool in dict.fromkeys(v for v in valid if isinstance(v, str)):
                count = valid.count(pool)
                announce("pool", f"{count} token{'s' if count != 1 else ''} to the {pool} pool")
            continue
        paid_planets: list[Any] = []
        for value in values:
            matched = [o for o in options if o.get("value") == value]
            if not matched:
                continue
            if kind == "multi" and is_payment(item):
                has_payment = True
                if value in paid_planets:
                    continue
                paid_planets.append(value)
                meta = matched[0].get("meta") or {}
                if isinstance(meta.get("value"), int):
                    payment_total += meta["value"]
                continue
            ref_kind = ((matched[0].get("meta") or {}).get("ref") or {}).get("kind")
            if ref_kind == "strategy" and isinstance(value, int) and not isinstance(value, bool):
                announce("strategy", labels.strategy_card_name(reg, value))
            elif key == "outcome":
                text = outcome_text(value)
                if text:
                    announce("outcome", text)
            elif key == "deck" and isinstance(value, str) and value not in ("", "none"):
                announce("trait", f"{value} exploration deck")
            elif key == "trait" and isinstance(value, str) and value not in ("", "none"):
                announce("trait", f"{value} trait")
            elif (
                key == "token_pool"
                and isinstance(value, str)
                and value not in ("", "none", "auto")
            ):
                announce("pool", f"token from the {value} pool")
            else:
                walk(value)
        if kind == "multi" and is_payment(item):
            has_payment = True
    if has_payment:
        worth = {
            str(i["payment"]["tradeGoods"]): i["payment"]["tradeGoodValue"]
            for i in inputs if is_payment(i)
        }
        for tg_key in worth:
            goods = params.get(tg_key)
            number_item = next(
                (
                    i
                    for i in inputs
                    if str(i.get("key", "")) == tg_key and i.get("kind") == "number"
                ),
                None,
            )
            if (
                isinstance(goods, int)
                and not isinstance(goods, bool)
                and number_item is not None
                and int(number_item.get("min", 0)) <= goods <= int(number_item.get("max", 0))
            ):
                payment_total += goods * worth[tg_key]
        exp["amount"] = payment_total or None
    return exp


@pytest.mark.usefixtures("_demo_grid")
@pytest.mark.parametrize("version", ["official", "pax"])
def test_kazda_karta_z_wyborami_pokazuje_miejsce_i_gracza(
    version: str, registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every registered action card with inputs, on a plain table, inside a space combat and
    inside an invasion (T-0901): each announced place / player / unit reaches the facts of the
    Sabotage window; the cards that announce nothing under the ruling are exactly the listed
    ones. The card is off the hand when the facts are read, so its inputs must not shrink
    because of that."""
    pax = version == "pax"
    reg = StaticDataRegistry(content_set=variants.PAX) if pax else registry
    rules_hooks.bind_registry(reg)
    landed = reaction_cards.OpenWindow(
        GameEvent.UNITS_COMMITTED, Moment.AFTER,
        {"player": "p2", "position": "101", "planet": "lirtaiv", "planets": ["lirtaiv"],
         "previous": "p2"},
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
        inputs_fn = rules_hooks.inputs_for(f"action_cards:{card}")
        assert inputs_fn is not None, card
        shown = False
        for build in (_rich_state, _combat_state, _invasion_state):
            state = build(card, pax=pax)
            inputs = inputs_fn(state, reg, "p1")
            on_table = state.clone()
            card_draw.take_from_hand_to_table(on_table, "p1", card)
            assert inputs_fn(on_table, reg, "p1") == inputs, (card, build.__name__)
            for params in _walk_param_sets(inputs):
                held = card_hold.begin(
                    state, reg, "p1", card, params, ["p2"], now=NOW, is_action=True
                ).held_play
                assert held is not None and held.facts is not None
                facts = held.facts
                expected = _expected_facts(state, reg, inputs, params)
                assert set(facts.systems) == set(expected["systems"]), (card, params, "systems")
                assert set(facts.planets) == set(expected["planets"]), (card, params, "planets")
                assert set(facts.players) == set(expected["players"]), (card, params, "players")
                assert facts.units == expected["units"], (card, params, "units (counted)")
                assert set(facts.cards) == set(expected["cards"]), (card, params, "cards")
                assert facts.amount == expected["amount"], (card, params, "amount")
                assert [(a.kind, a.text) for a in facts.announced] == expected["announced"], (
                    card, params, "announced",
                )
                # No noise: every announced entry has a known kind and readable
                # text - never a bare number or a raw player/system id.
                for entry in facts.announced:
                    assert entry.kind in {
                        "outcome", "strategy", "trait", "technology",
                        "fragment", "dice", "pool", "number",
                    }, (card, entry.kind)
                    assert entry.text and not entry.text.strip().isdigit(), (card, entry.text)
                    assert entry.text not in state.players, (card, entry.text)
                    assert entry.text not in board_graph.board_positions(state), (card, entry.text)
                shown = shown or any(
                    expected[k]
                    for k in ("systems", "planets", "players", "units", "cards", "announced")
                ) or expected["amount"] is not None
        if not shown:
            silent.add(card)
    assert silent == set(_NOT_SHOWN[version]), (
        f"silent but listed: {sorted(silent & set(_NOT_SHOWN[version]))}; "
        f"shown but listed (remove from _NOT_SHOWN): "
        f"{sorted(set(_NOT_SHOWN[version]) - silent)}; "
        f"silent but unlisted (add to _NOT_SHOWN): {sorted(silent - set(_NOT_SHOWN[version]))}"
    )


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


def _held_facts_for(
    state: GameState, registry: StaticDataRegistry, card: str, params: dict[str, object],
    player_id: str = "p1",
) -> WindowFacts:
    held = card_hold.begin(
        state, registry, player_id, card, params, ["p2"], now=NOW, is_action=True
    ).held_play
    assert held is not None and held.facts is not None
    return held.facts


@pytest.mark.usefixtures("_demo_grid")
def test_skilled_retreat_names_destination(registry: StaticDataRegistry) -> None:
    """Done (T-0901): Skilled Retreat names where the ships go, not the combat system."""
    rules_hooks.bind_registry(registry)
    state = _combat_state("s_retreat1")
    facts = _held_facts_for(state, registry, "s_retreat1", {"destination": "000"})
    assert facts.systems == ["000"]
    assert facts.system == "000"


@pytest.mark.usefixtures("_demo_grid")
def test_experimental_names_the_dock_that_fires(registry: StaticDataRegistry) -> None:
    """Done (T-0901): Experimental Battlestation names which space dock fires."""
    rules_hooks.bind_registry(registry)
    state = _rich_state("experimental")
    state.systems["101"].planet_units["bereg"]["p1"] = {"spacedock": 1}
    facts = _held_facts_for(
        state, registry, "experimental", {"dock": {"position": "101", "zone": "bereg"}}
    )
    assert facts.systems == ["101"]
    assert facts.planets == ["Bereg"]


@pytest.mark.usefixtures("_demo_grid")
def test_exchange_program_names_both_planets(registry: StaticDataRegistry) -> None:
    """Done (T-0901): Exchange Program names both planets (and the partner)."""
    rules_hooks.bind_registry(registry)
    facts = _held_facts_for(
        _rich_state("exchangeprogram"), registry, "exchangeprogram",
        {"player": "p2", "agreed": True, "their_planet": "bereg", "my_planet": "industrex"},
    )
    assert set(facts.planets) == {"Bereg", "Industrex"}
    assert facts.players == ["p2"]


@pytest.mark.usefixtures("_demo_grid")
def test_scuttle_names_the_ships(registry: StaticDataRegistry) -> None:
    """Done (T-0901): Scuttle names which ships."""
    rules_hooks.bind_registry(registry)
    facts = _held_facts_for(
        _rich_state("scuttle"), registry, "scuttle",
        {"ships": [
            {"position": "000", "base_type": "cruiser"},
            {"position": "102", "base_type": "carrier"},
        ]},
    )
    assert set(facts.units) == {"cruiser", "carrier"}
    assert set(facts.systems) == {"000", "102"}
    # Attempt 2: two cruisers stay two (the sentence counts them).
    two = _held_facts_for(
        _rich_state("scuttle"), registry, "scuttle",
        {"ships": [
            {"position": "000", "base_type": "cruiser"},
            {"position": "000", "base_type": "cruiser"},
        ]},
    )
    assert two.units == ["cruiser", "cruiser"]


@pytest.mark.usefixtures("_demo_grid")
def test_refit_names_planets_and_space_areas(registry: StaticDataRegistry) -> None:
    """Done (T-0901): Refit Troops names the planet and the space area picked."""
    rules_hooks.bind_registry(registry)
    facts = _held_facts_for(
        _rich_state("refit"), registry, "refit", {"planets": ["industrex", "space:101"]}
    )
    assert facts.planets == ["Industrex"]
    assert facts.systems == ["101"]


@pytest.mark.usefixtures("_demo_grid")
def test_rescue_names_ship_and_source_system(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Done (T-0901): Rescue names the ship and the system it comes from."""
    rules_hooks.bind_registry(registry)
    landed = reaction_cards.OpenWindow(
        GameEvent.SHIPS_MOVED, Moment.AFTER,
        {"player": "p2", "position": "101"},
    )
    monkeypatch.setattr(reaction_cards, "window_for", lambda *_args: landed)
    facts = _held_facts_for(
        _rich_state("rescue"), registry, "rescue",
        {"from": "102", "base_type": "carrier", "carry_infantry": 2},
    )
    assert facts.systems == ["102"]
    # The rescued ship and its cargo, counted.
    assert facts.units == ["carrier", "infantry", "infantry"]


@pytest.mark.usefixtures("_demo_grid")
def test_ghost_squad_names_from_and_to(registry: StaticDataRegistry) -> None:
    """Done (T-0901): Ghost Squad names the source planet, the destination and the units."""
    rules_hooks.bind_registry(registry)
    facts = _held_facts_for(
        _invasion_state("ghost_squad"), registry, "ghost_squad",
        {"to_planet": "lirtaiv", "units": [{"planet": "bereg", "base_type": "infantry"}]},
    )
    assert set(facts.planets) == {"Bereg", "Lirta IV"}
    assert facts.units == ["infantry"]
    # Attempt 2: two infantry moved stay two.
    two = _held_facts_for(
        _invasion_state("ghost_squad"), registry, "ghost_squad",
        {"to_planet": "lirtaiv", "units": [
            {"planet": "bereg", "base_type": "infantry"},
            {"planet": "bereg", "base_type": "infantry"},
        ]},
    )
    assert two.units == ["infantry", "infantry"]


@pytest.mark.usefixtures("_demo_grid")
def test_variable_cost_amount_is_named(registry: StaticDataRegistry) -> None:
    """Done (T-0901): a card with a variable cost names the amount paid."""
    rules_hooks.bind_registry(registry)
    bribery = _held_facts_for(_rich_state("bribery"), registry, "bribery", {"trade_goods": 3})
    assert bribery.amount == 3
    fleet = _held_facts_for(
        _rich_state("piratefleet"), registry, "piratefleet",
        {"position": "104", "planets": ["lirtaiv"], "trade_goods": 1},
    )
    # Lirta IV spends 2 resources + 1 trade good towards the variable cost.
    assert fleet.amount == 3


@pytest.mark.usefixtures("_demo_grid")
def test_gained_and_returned_technologies_named_researched_hidden(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2: only the technology a card instructs to RESEARCH stays hidden
    (``C_action_cards.md:473-479``). The technology gained with Plagiarize and the one
    returned with Divert Funding are announced targets and are named; the technology
    Divert Funding then researches (never a form parameter) appears nowhere. All three
    use real offered parameters."""
    rules_hooks.bind_registry(registry)
    returned_id, gained_id = "aida", "amd"
    researched_id = next(
        tid for tid in sorted(registry.technologies) if tid not in {returned_id, gained_id}
    )
    researched_name = registry.technologies[researched_id].name
    # Divert Funding: aida is returned (real offered choice), the researched tech injected
    # as a made-up parameter must not leak.
    diverted = _held_facts_for(
        _rich_state("divert_funding"), registry, "divert_funding",
        {"return_technology": returned_id, "technology": researched_id},
    )
    assert (diverted.announced[0].kind, diverted.announced[0].text) == (
        "technology", f"{registry.technologies[returned_id].name} technology"
    )
    serialised = diverted.model_dump_json()
    assert researched_id not in serialised and researched_name not in serialised
    # Plagiarize: amd is gained from the neighbor (real offered choice in the rich state).
    plagiarized = _held_facts_for(
        _rich_state("plagiarize"), registry, "plagiarize",
        {"technology": gained_id, "planets": ["lirtaiv"], "trade_goods": 1},
    )
    assert any(
        a.kind == "technology" and a.text == f"{registry.technologies[gained_id].name} technology"
        for a in plagiarized.announced
    )
    # Focused Research: its technology is picked only in the research window - nothing named.
    focused = _held_facts_for(_rich_state("f_researched"), registry, "f_researched", {})
    assert all(a.kind != "technology" for a in focused.announced)
    assert researched_name not in focused.model_dump_json()


@pytest.mark.usefixtures("_demo_grid")
def test_exact_facts_repeal_law_is_the_targeted_card(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 exact content: Repeal Law targets exactly the law card, nothing else."""
    rules_hooks.bind_registry(registry)
    facts = _held_facts_for(_rich_state("repeal"), registry, "repeal", {"law": "censure"})
    assert facts.cards == ["censure"]
    assert facts.announced == []
    assert facts.systems == [] and facts.planets == [] and facts.players == []
    assert facts.units == []
    assert facts.amount is None  # no variable cost on this card


@pytest.mark.usefixtures("_demo_grid")
def test_exact_facts_rider_outcome_and_token_numbers(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 exact content: a rider predicts an outcome and distributes tokens -
    both reach the facts with their meaning, and a zero pool is left out."""
    rules_hooks.bind_registry(registry)
    state = _rich_state("lead_rider")
    faction = registry.factions.get(state.players["p2"].faction or "")
    assert faction is not None and faction.name
    faction_name = faction.name
    facts = _held_facts_for(
        state, registry, "lead_rider",
        {"outcome": "p2", "tactical": 2, "fleet": 1, "strategic": 0},
    )
    assert [(a.kind, a.text) for a in facts.announced] == [
        ("outcome", faction_name),
        ("number", "tokens to the tactical pool: 2"),
        ("number", "tokens to the fleet pool: 1"),
    ]
    assert facts.amount is None


@pytest.mark.usefixtures("_demo_grid")
def test_exact_facts_strategize_names_the_strategy_card(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 exact content: Strategize performs another strategy card - named by name."""
    rules_hooks.bind_registry(registry)
    state = _rich_state("strategize1")
    strategize_inputs = rules_hooks.inputs_for("action_cards:strategize1")
    assert strategize_inputs is not None
    inputs = strategize_inputs(state, registry, "p1")
    initiative = inputs[0]["options"][0]["value"]
    name = next(
        c.name for c in registry.strategy_card_set() if c.initiative == initiative
    )
    facts = _held_facts_for(state, registry, "strategize1", {"initiative": initiative})
    assert [(a.kind, a.text) for a in facts.announced] == [("strategy", name)]
    assert facts.amount is None


@pytest.mark.usefixtures("_demo_grid")
def test_exact_facts_pax_abs_names_the_trait(registry: StaticDataRegistry) -> None:
    """Attempt 2 exact content: PAX Ancient Burial Sites exhausts one trait - named."""
    reg = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(reg)
    facts = _held_facts_for(
        _rich_state("abs", pax=True), reg, "abs", {"trait": "cultural"}
    )
    assert [(a.kind, a.text) for a in facts.announced] == [("trait", "cultural trait")]
    assert facts.amount is None


@pytest.mark.usefixtures("_demo_grid")
def test_lie_in_wait_taken_cards_stay_private(
    registry: StaticDataRegistry,
) -> None:
    """Correction: Lie in Wait looks at two hidden hands and takes a card from each -
    the choice is made while resolving, after Sabotage, so neither taken card (id or
    name) is a public fact, for the Sabotage holder, a third player or a spectator."""
    from src.api.web_game import _held_play
    from src.core import visibility
    from src.core.components import ComponentCategory

    rules_hooks.bind_registry(registry)
    state = _rich_state("lieinwait")
    state.players["p3"].private.action_cards = ["dh1"]  # real hands on both sides
    held_state = card_hold.begin(
        state, registry, "p1", "lieinwait",
        {"card_p2": "sabo1", "card_p3": "dh1"},
        ["p2"], now=NOW, is_action=True,
    )
    held = held_state.held_play
    assert held is not None and held.facts is not None
    taken = {"sabo1": "Sabotage", "dh1": "Direct Hit"}
    for card_id in taken:
        card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
        assert card is not None and card.name == taken[card_id]
    serialised = held.facts.model_dump_json()
    for card_id, name in taken.items():
        assert card_id not in serialised
        assert name not in serialised
    assert held.facts.cards == []
    for viewer in ("p2", "p3", None):  # Sabotage holder, third player, spectator
        payload = _held_play(visibility.project_strict(held_state, viewer), registry)
        assert payload is not None
        text = str(payload)
        for card_id, name in taken.items():
            assert card_id not in text
            assert name not in text


@pytest.mark.parametrize("place", ["voted_agenda", "law_in_play"])
@pytest.mark.usefixtures("_demo_grid")
def test_lie_in_wait_crisis_stays_private_when_agenda_is_public(
    place: str, registry: StaticDataRegistry
) -> None:
    """Attempt 3 blocker: action card Crisis and agenda Galactic Crisis Pact share the id
    ``crisis``. Lie in Wait takes Crisis from a hidden hand while that agenda is voted on (or
    is a law in play): the agenda being public must not name the hidden action card - neither
    id nor name in the facts or payload for holder, third player or spectator."""
    from src.api.web_game import _held_play
    from src.core import visibility

    rules_hooks.bind_registry(registry)
    state = _rich_state("lieinwait")
    state.players["p2"].private.action_cards = ["crisis"]
    state.players["p2"].private.promissory_notes = []  # rich state's fake note breaks playability
    state.players["p3"].private.action_cards = ["dh1"]
    assert state.agenda is not None
    if place == "voted_agenda":
        state.agenda.agenda_id = "crisis"
        state.decks.agenda_laws = {}
    else:
        state.decks.agenda_laws = {"crisis": "for"}
        state.agenda.agenda_id = None
    held_state = card_hold.begin(
        state, registry, "p1", "lieinwait",
        {"card_p2": "crisis", "card_p3": "dh1"},
        ["p2"], now=NOW, is_action=True,
    )
    held = held_state.held_play
    assert held is not None and held.facts is not None
    assert held.facts.cards == []
    assert held.facts.announced == []
    assert held.facts.players == []
    serialised = held.facts.model_dump_json()
    for leaked in ("crisis", "Crisis", "Galactic Crisis Pact"):
        assert leaked not in serialised
    for viewer in ("p2", "p3", None):  # Sabotage holder, third player, spectator
        payload = _held_play(visibility.project_strict(held_state, viewer), registry)
        assert payload is not None
        text = str(payload)
        for leaked in ("crisis", "Crisis", "Galactic Crisis Pact"):
            assert leaked not in text


@pytest.mark.usefixtures("_demo_grid")
def test_lie_in_wait_cancelled_by_sabotage_shows_no_hand(
    registry: StaticDataRegistry,
) -> None:
    """T-0910: a Lie in Wait cancelled by Sabotage has no effect - no player (its player
    included) sees a hand, no pick offer opens, no card moves."""
    from src.core import offers, visibility

    rules_hooks.bind_registry(registry)
    state = _rich_state("lieinwait")
    state.players["p2"].private.action_cards = ["sabo1", "fs1"]
    state.players["p3"].private.action_cards = ["dh1"]
    held_state = card_hold.begin(
        state, registry, "p1", "lieinwait", {}, ["p2"], now=NOW, is_action=True,
    )
    assert held_state.held_play is not None
    done = action_cards.play_action_card(held_state, registry, "p2", "sabo1", now=NOW)[0]
    assert done.held_play is None
    assert done.pending_offers == []
    assert offers.offers_view(done, registry, "p1") == []
    assert done.players["p2"].private.action_cards == ["fs1"]
    assert done.players["p3"].private.action_cards == ["dh1"]
    assert done.players["p1"].private.action_cards == []
    assert "lieinwait" in done.decks.action_card_discard
    for viewer in ("p1", "p2", "p3", None):
        text = visibility.project_strict(done, viewer).model_dump_json()
        if viewer != "p3":  # p3's own hand is theirs alone to see
            assert "dh1" not in text


@pytest.mark.usefixtures("_demo_grid")
def test_lie_in_wait_held_old_params_release_without_leak(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2: a held play saved by the old form (card params naming both hands)
    releases without failing or leaking: the effect ignores the params, opens the pick,
    and only the answered cards move."""
    from src.core import offers, triggers

    rules_hooks.bind_registry(registry)
    state = _rich_state("lieinwait")
    state.players["p2"].private.action_cards = ["sabo1", "fs1"]
    state.players["p3"].private.action_cards = ["dh1", "fs2"]
    held_state = card_hold.begin(
        state, registry, "p1", "lieinwait",
        {"card_p2": "fs1", "card_p3": "dh1"}, ["p2"], now=NOW, is_action=True,
    )
    done = card_hold.release(held_state, registry, "p1", now=NOW + WINDOW)
    assert done.held_play is None
    assert done.players["p2"].private.action_cards == ["sabo1", "fs1"]  # params took nothing
    assert len(done.pending_offers) == 1
    offer = done.pending_offers[0]
    assert offers.offers_view(done, registry, "p2") == []
    finished = triggers.accept_offer(done, "p1", offer.id, {"card_p2": "sabo1", "card_p3": "fs2"})
    assert sorted(finished.players["p1"].private.action_cards) == ["fs2", "sabo1"]


def test_lie_in_wait_queued_old_params_resolve_without_leak(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2: a queued play from an old save (card params in the entry) resolves
    through the queue without failing or leaking; the pick offer decides."""
    from src.core import offers, queued_plays, triggers
    from src.core.game_state import QueuedPlay

    rules_hooks.bind_registry(registry)
    players = {
        pid: PlayerState(player_id=pid, color=color, strategy_cards=[index])
        for index, (pid, color) in enumerate((("p1", "red"), ("p2", "blue"), ("p3", "green")), 1)
    }
    players["p3"].private.action_cards = ["lieinwait"]
    players["p1"].private.action_cards = ["sabo1", "fs1"]
    players["p2"].private.action_cards = ["dh1", "fs2"]
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1",
        seating_order=["p1", "p2", "p3"], players=players,
        systems={"000": SystemState(
            position="000", system_id="18",
            space_units={pid: {"cruiser": 1} for pid in ("p1", "p2", "p3")},
        )},
    )
    state.last_transaction = ["p1", "p2"]
    state.decks.action_card_deck = ["filler"]  # a deck in play: the Sabotage hold opens
    state.queued_plays = [
        QueuedPlay(
            player_id="p3", kind=queued_plays.ACTION_CARD, item_id="lieinwait",
            params={"card_p1": "fs1", "card_p2": "dh1"},
            window_key="old-save", event="transaction", moment="after", seq=1,
        )
    ]
    state.queued_play_seq = 1
    resolved = queued_plays.resolve_next(state, registry, NOW)
    assert resolved.held_play is not None  # the Sabotage hold really opens
    passed = card_hold.pass_hold(resolved, registry, "p1")
    done = card_hold.pass_hold(passed, registry, "p2")
    assert done.held_play is None
    assert done.players["p1"].private.action_cards == ["sabo1", "fs1"]  # old params took nothing
    assert len(done.pending_offers) == 1
    assert offers.offers_view(done, registry, "p1") == []
    offer = done.pending_offers[0]
    finished = triggers.accept_offer(done, "p3", offer.id, {"card_p1": "fs1", "card_p2": "dh1"})
    assert sorted(finished.players["p3"].private.action_cards) == ["dh1", "fs1"]
    assert not finished.queued_plays


@pytest.mark.usefixtures("_demo_grid")
def test_lie_in_wait_api_scenario(registry: StaticDataRegistry) -> None:
    """T-0910 API: held Lie in Wait releases after the Sabotage passes; the mandatory
    pick reaches only its player (with both hands), others see no offer at all."""
    rules_hooks.bind_registry(registry)
    state = _rich_state("lieinwait")
    state.players["p2"].private.action_cards = ["sabo1", "fs1"]
    state.players["p3"].private.action_cards = ["dh1"]
    # The held play itself is made in core (the rich table's adjacency lives on the demo
    # grid); the Sabotage passes, the offer view and the answer go through the API.
    held_state = card_hold.begin(
        state, registry, "p1", "lieinwait", {}, ["p2", "p3"], now=NOW, is_action=True,
    )
    assert held_state.held_play is not None
    client = _client(held_state, [NOW])
    assert client.post("/action-card/held/pass", json={"actor_id": "p2"}).status_code == 200
    assert client.post("/action-card/held/pass", json={"actor_id": "p3"}).status_code == 200
    current = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert current.held_play is None
    assert len(current.pending_offers) == 1  # the pick, only now - after Sabotage
    mine = client.get("/offers", params={"player_id": "p1"}).json()["offers"]
    assert len(mine) == 1 and mine[0]["mandatory"] is True
    assert [i["key"] for i in mine[0]["inputs"]] == ["card_p2", "card_p3"]
    for other in ("p2", "p3"):
        theirs = client.get("/offers", params={"player_id": other}).json()["offers"]
        assert theirs == []
        assert "fs1" not in str(theirs) and "dh1" not in str(theirs)
    accepted = client.post(
        "/offers/accept",
        json={
            "actor_id": "p1", "offer_id": mine[0]["id"],
            "params": {"card_p2": "fs1", "card_p3": "dh1"},
        },
    )
    assert accepted.status_code == 200, accepted.text
    current = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert sorted(current.players["p1"].private.action_cards) == ["dh1", "fs1"]
    assert current.players["p2"].private.action_cards == ["sabo1"]


@pytest.mark.usefixtures("_demo_grid")
def test_skilled_retreat_auto_token_pool_announces_nothing(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 3: with 0 tokens in reinforcements, ``token_pool: auto`` announces nothing
    (never "token from the auto pool"); a manually picked fleet pool is named."""
    rules_hooks.bind_registry(registry)
    state = _combat_state("s_retreat1")
    state.players["p1"].cc_reinf = 0
    auto = _held_facts_for(
        state, registry, "s_retreat1", {"destination": "000", "token_pool": "auto"}
    )
    assert auto.systems == ["000"]
    assert auto.announced == []
    fleet = _held_facts_for(
        state, registry, "s_retreat1", {"destination": "000", "token_pool": "fleet"}
    )
    assert [(a.kind, a.text) for a in fleet.announced] == [
        ("pool", "token from the fleet pool")
    ]


@pytest.mark.parametrize(
    "kind,outcome,expected",
    [
        ("strategy_card", "2", "Diplomacy"),
        ("law", "censure", "Political Censure"),
        ("secret_objective", "ans", "Adapt New Strategies"),
        ("owned_unit_upgrade", "ac2", "Advanced Carrier II"),
    ],
)
@pytest.mark.usefixtures("_demo_grid")
def test_rider_outcome_names_strategy_law_objective_and_upgrade(
    kind: str, outcome: str, expected: str, registry: StaticDataRegistry
) -> None:
    """Attempt 3: a rider's predicted outcome is resolved through the registry - never a
    bare initiative number or a raw alias."""
    rules_hooks.bind_registry(registry)
    state = _rich_state("lead_rider")
    assert state.agenda is not None
    state.agenda.kind = kind
    state.agenda.outcomes = [outcome]
    facts = _held_facts_for(
        state, registry, "lead_rider",
        {"outcome": outcome, "tactical": 0, "fleet": 0, "strategic": 0},
    )
    assert [(a.kind, a.text) for a in facts.announced] == [("outcome", expected)]


@pytest.mark.usefixtures("_demo_grid")
def test_saved_held_play_params_still_resolve_after_load(
    registry: StaticDataRegistry,
) -> None:
    """T-0915: the held card's params survive a save/load and still drive its resolution."""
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
    loaded = GameState.model_validate_json(held.model_dump_json())
    assert loaded.held_play is not None and loaded.held_play.params == {"planet": planet}
    released = card_hold.release(loaded, registry, "p1", now=NOW + WINDOW)
    assert released.held_play is None
    assert released.table_roll is not None and released.table_roll["kind"] == "plague"


def test_payment_counts_every_trade_goods_key_and_a_planet_once(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt 3: trade goods of EVERY payment input count toward the amount, and a planet
    listed twice in a payment counts once (2 + 2 + 1 + 3 = 8)."""
    rules_hooks.bind_registry(registry)

    def option(value: str, amount: int) -> dict[str, Any]:
        return {"value": value, "label": value, "meta": {"value": amount}}

    def inputs_fn(_state: GameState, _reg: Any, _pid: str) -> list[dict[str, Any]]:
        return [
            {
                "key": "planets_a", "kind": "multi", "label": "Planets A",
                "options": [option("lirtaiv", 2)], "min": 0, "max": 1,
                "payment": {"cost": 3, "valueKind": "resources", "tradeGoods": "tg_a"},
            },
            {
                "key": "planets_b", "kind": "multi", "label": "Planets B",
                "options": [option("bereg", 2)], "min": 0, "max": 1,
                "payment": {"cost": 2, "valueKind": "resources", "tradeGoods": "tg_b"},
            },
            {"key": "tg_a", "kind": "number", "label": "Trade goods A", "min": 0, "max": 9},
            {"key": "tg_b", "kind": "number", "label": "Trade goods B", "min": 0, "max": 9},
        ]

    monkeypatch.setattr(rules_hooks, "inputs_for", lambda _key: inputs_fn)
    facts = _held_facts_for(
        _rich_state("piratefleet"), registry, "piratefleet",
        {
            "planets_a": ["lirtaiv", "lirtaiv"], "planets_b": ["bereg"],
            "tg_a": 1, "tg_b": 3,
        },
    )
    assert facts.amount == 8


@pytest.mark.usefixtures("_demo_grid")
def test_zero_cost_announces_no_amount(registry: StaticDataRegistry) -> None:
    """Attempt 3: paying nothing announces no amount (never "paying 0")."""
    rules_hooks.bind_registry(registry)
    bribery = _held_facts_for(_rich_state("bribery"), registry, "bribery", {"trade_goods": 0})
    assert bribery.amount is None
    fleet = _held_facts_for(
        _rich_state("piratefleet"), registry, "piratefleet",
        {"planets": [], "trade_goods": 0},
    )
    assert fleet.amount is None


@pytest.mark.usefixtures("_demo_grid")
def test_direct_hit_galvanized_ship_names_its_type(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 3: a ``<type>+galvanized`` Direct Hit option still names the unit type."""
    rules_hooks.bind_registry(registry)
    state = _combat_state("dh1")
    assert state.active_combat is not None
    state.active_combat.sustained_ships = [
        {"player": "p2", "base_type": "destroyer", "count": 1, "galvanized": True}
    ]
    facts = _held_facts_for(state, registry, "dh1", {"ship": "destroyer+galvanized"})
    assert facts.units == ["destroyer"]


@pytest.mark.usefixtures("_demo_grid")
def test_number_outside_range_announces_nothing(registry: StaticDataRegistry) -> None:
    """Attempt 3: a number outside its descriptor min/max announces no amount."""
    rules_hooks.bind_registry(registry)
    over = _held_facts_for(_rich_state("bribery"), registry, "bribery", {"trade_goods": 999})
    assert over.amount is None
    assert over.announced == []
    under = _held_facts_for(_rich_state("bribery"), registry, "bribery", {"trade_goods": -1})
    assert under.amount is None
    assert under.announced == []


@pytest.mark.usefixtures("_demo_grid")
def test_repeated_value_in_nonpayment_multi_counts_once(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 3: a planet listed twice in a non-payment multi is named once."""
    rules_hooks.bind_registry(registry)
    facts = _held_facts_for(
        _rich_state("refit"), registry, "refit", {"planets": ["industrex", "industrex"]}
    )
    assert facts.planets == ["Industrex"]


@pytest.mark.usefixtures("_demo_grid")
def test_unhashable_values_announce_nothing(registry: StaticDataRegistry) -> None:
    """Attempt 3: unhashable parameter values (list/dict where a scalar is offered) are
    left out without crashing."""
    rules_hooks.bind_registry(registry)
    facts = _held_facts_for(
        _rich_state("jamming"), registry, "jamming",
        {"position": ["101"], "player": {"id": "p2"}},
    )
    assert facts.systems == []
    assert facts.players == []
    refit = _held_facts_for(
        _rich_state("refit"), registry, "refit", {"planets": [["industrex"]]}
    )
    assert refit.planets == []


@pytest.mark.usefixtures("_demo_grid")
def test_impersonation_secret_objective_stays_private(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 privacy: Impersonation with secret objectives in hand - the returned
    objective's id and name and the drawn card appear nowhere in the serialised facts."""
    from src.core.components import ComponentCategory
    from src.core.objectives import objective_def

    rules_hooks.bind_registry(registry)
    state = _rich_state("impersonation")
    objective_ids = [str(c) for c in registry.catalog.all(ComponentCategory.SECRET_OBJECTIVE)][:3]
    state.players["p1"].private.secret_objectives = objective_ids
    state.decks.secret_objective_deck = [objective_ids[0]]  # a draw is possible
    impersonation_inputs = rules_hooks.inputs_for("action_cards:impersonation")
    assert impersonation_inputs is not None
    inputs = impersonation_inputs(state, registry, "p1")
    return_item = next((i for i in inputs if i.get("key") == "return"), None)
    assert return_item is not None  # the choice really is offered with 3 in hand + draw
    facts = _held_facts_for(
        state, registry, "impersonation",
        {"planets": ["lirtaiv"], "trade_goods": 1, "return": objective_ids[0]},
    )
    serialised = facts.model_dump_json()
    assert objective_ids[0] not in serialised
    objective = objective_def(registry, objective_ids[0])
    assert objective is not None and objective.name
    assert objective.name not in serialised
    assert all("drawn" not in a.text for a in facts.announced)


@pytest.mark.usefixtures("_demo_grid")
def test_same_facts_for_holder_third_player_and_spectator(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 privacy: the Sabotage holder (p2), a third player (p3) and a spectator
    (None) all see the identical facts payload."""
    from src.api.web_game import _held_play
    from src.core import visibility

    rules_hooks.bind_registry(registry)
    held_state = card_hold.begin(
        _rich_state("exchangeprogram"), registry, "p1", "exchangeprogram",
        {"player": "p2", "agreed": True, "their_planet": "bereg", "my_planet": "industrex"},
        ["p2"], now=NOW, is_action=True,
    )
    payloads = []
    for viewer in ("p2", "p3", None):
        payload = _held_play(visibility.project_strict(held_state, viewer), registry)
        assert payload is not None
        payloads.append(payload["facts"])
    assert payloads[0] == payloads[1] == payloads[2]
    assert payloads[0]["planets"] == ["Bereg", "Industrex"]


@pytest.mark.usefixtures("_demo_grid")
def test_made_up_parameter_reaches_no_payload(registry: StaticDataRegistry) -> None:
    """Done (T-0901): a made-up parameter value reaches no serialised facts payload."""
    rules_hooks.bind_registry(registry)
    facts = _held_facts_for(
        _rich_state("jamming"), registry, "jamming",
        {"position": "999", "player": "mallory", "planet": "fakeworld", "technology": "faketec"},
    )
    serialised = facts.model_dump_json()
    for fake in ("999", "mallory", "fakeworld", "faketec"):
        assert fake not in serialised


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
    "landing",
    [("abaddon", "loki"), ("loki",)],
    ids=["two_planets", "one_planet"],
)
def test_fakty_ghost_squad_po_ladowaniu_na_kilku_planetach(
    version: str, landing: tuple[str, ...], registry: StaticDataRegistry
) -> None:
    """p1 lands on p3's Abaddon and p2's Loki, p2 answers with Ghost Squad moving forces from
    Ashtroth to Loki: the window names the card's own announced planets (from and to) and the
    system, never p3's Abaddon merely landed on."""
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
    assert held.facts.system == "000"
    assert set(held.facts.planets) == {"Loki", "Ashtroth"}  # destination and source, announced
    assert "Abaddon" not in held.facts.planets and held.facts.planet != "Abaddon"
    assert held.facts.units == ["infantry"]
