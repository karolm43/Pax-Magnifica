"""Testy hold-rewind (RULES.md 53.7): cofnięcie do okna, które minęło + karty reakcji."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    action_cards,
    hold_rewind,
    reaction_cards,
    status_phase,
    strategic_action,
    strategy_phase,
    unit_ops,
)
from src.core.event_store import EventStore
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    SystemState,
    TacticalStep,
    TimingWindow,
    WindowType,
)
from src.core.hold_rewind import Snapshot
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _players(**hands: list[str]) -> dict[str, PlayerState]:
    players = {
        "p1": PlayerState(player_id="p1", color="red"),
        "p2": PlayerState(player_id="p2", color="blue"),
    }
    for pid, hand in hands.items():
        players[pid].private.action_cards = list(hand)
    return players


def _chain(*states: GameState, labels: list[str] | None = None) -> list[Snapshot]:
    names = labels or [f"step{i}" for i in range(len(states))]
    return [Snapshot(i + 1, names[i], state) for i, state in enumerate(states)]


# ------------------------------------------------------------------ is_irreversible_step


def test_krok_czysty_nie_blokuje() -> None:
    a = GameState(players=_players())
    b = a.clone()
    b.active_player_id = "p2"
    assert hold_rewind.is_irreversible_step(a, b) is None


@pytest.mark.parametrize("field", ["rng_counter", "table_roll_seq"])
def test_rzut_kosmi_blokuje(field: str) -> None:
    a = GameState(players=_players())
    b = a.clone()
    setattr(b, field, 3)
    assert hold_rewind.is_irreversible_step(a, b) == "Dice were rolled"


def test_talia_faza_runda_dobranie_i_odrzucone_blokuja() -> None:
    a = GameState(players=_players())
    deck = a.clone()
    deck.decks.action_card_deck = ["x"]
    assert "deck" in (hold_rewind.is_irreversible_step(a, deck) or "")
    exploration = a.clone()
    exploration.decks.exploration_deck = {"cultural": ["c1"]}
    assert hold_rewind.is_irreversible_step(a, exploration) is not None
    phase = a.clone()
    phase.phase = Phase.STATUS
    assert hold_rewind.is_irreversible_step(a, phase) == "The game phase changed"
    rnd = a.clone()
    rnd.round_number = 2
    assert hold_rewind.is_irreversible_step(a, rnd) == "The game phase changed"
    draw = a.clone()
    draw.players["p1"].private.action_cards = ["sabo1"]
    assert hold_rewind.is_irreversible_step(a, draw) == "A player drew a card"
    played = a.clone()
    played.decks.action_card_discard = ["sabo1"]
    assert hold_rewind.is_irreversible_step(a, played) == "An action card was played"


# ------------------------------------------------------------------ zasięg cofania


def test_limit_osmiu_krokow_i_powod() -> None:
    states = [GameState(players=_players()) for _ in range(12)]
    chain = _chain(*states)
    reach, limit = hold_rewind.reachable_snapshots(chain)
    assert [r.steps_back for r in reach] == list(range(hold_rewind.MAX_REWIND_STEPS + 1))
    assert limit is not None and "8" in limit


def test_kosci_odcinaja_zasieg() -> None:
    clean = GameState(players=_players())
    rolled = clean.clone()
    rolled.rng_counter = 1
    after = rolled.clone()
    after.active_player_id = "p2"
    reach, limit = hold_rewind.reachable_snapshots(_chain(clean, rolled, after))
    assert [r.steps_back for r in reach] == [0, 1]  # migawka sprzed rzutu poza zasięgiem
    assert limit == "Dice were rolled"


def test_wczesniejszy_rewind_odcina_zasieg() -> None:
    base = GameState(players=_players())
    nxt = base.clone()
    nxt.active_player_id = "p2"
    chain = _chain(base, nxt, nxt.clone(), labels=["a", "hold-rewind:coup:1", "b"])
    reach, limit = hold_rewind.reachable_snapshots(chain)
    assert [r.snapshot.seq for r in reach] == [3, 2]
    assert limit == "An earlier hold-rewind"


# ------------------------------------------------------------------ Public Disgrace


def _strategy_state(hand: list[str]) -> GameState:
    return GameState(
        phase=Phase.STRATEGY, speaker_id="p1", seating_order=["p1", "p2"],
        active_player_id="p1", players=_players(p2=hand),
    )


def test_disgrace_zakazuje_cofnietej_karty(registry: StaticDataRegistry) -> None:
    before = _strategy_state(["disgrace"])
    after = strategy_phase.pick_strategy_card(before, registry, "p1", 3)
    chain = _chain(before, after)
    steps, _limit = hold_rewind.candidates(chain, registry, "p2")
    assert [s["seq"] for s in steps] == [2, 1]  # now (normal window) or rewound
    assert steps[0]["cards"][0]["card_id"] == "disgrace"
    assert [s["stepsBack"] for s in steps] == [0, 1]

    new_state, implemented = hold_rewind.play_at(chain, registry, "p2", "disgrace", 1)
    assert implemented
    assert new_state.players["p1"].strategy_cards == []  # wybór cofnięty
    assert new_state.players["p2"].private.action_cards == []
    assert new_state.decks.action_card_discard == ["disgrace"]
    with pytest.raises(ValueError, match="different strategy card"):
        strategy_phase.pick_strategy_card(new_state, registry, "p1", 3)
    picked = strategy_phase.pick_strategy_card(new_state, registry, "p1", 4)
    assert picked.players["p1"].strategy_cards == [4]
    assert strategy_phase.forbidden_picks(picked, "p1") == set()  # zakaz spełniony


def test_disgrace_bez_wyboru_w_przyszlosci_nie_jest_oferowana(
    registry: StaticDataRegistry,
) -> None:
    state = _strategy_state(["disgrace"])
    chain = _chain(state)
    assert hold_rewind.candidates(chain, registry, "p2")[0] == []
    with pytest.raises(ValueError, match="no open window"):
        action_cards.play_action_card(state, registry, "p2", "disgrace")


def test_play_at_odrzuca_karte_spoza_reki_i_obcego_aktora(registry: StaticDataRegistry) -> None:
    before = _strategy_state(["disgrace"])
    chain = _chain(before, strategy_phase.pick_strategy_card(before, registry, "p1", 3))
    with pytest.raises(ValueError, match="cannot play a card for"):
        hold_rewind.play_at(chain, registry, "p2", "disgrace", 1, actor_id="p1")
    with pytest.raises(ValueError, match="do not have"):
        hold_rewind.play_at(chain, registry, "p1", "disgrace", 1)
    with pytest.raises(ValueError, match="no longer in the history"):
        hold_rewind.play_at(chain, registry, "p2", "disgrace", 99)


def test_zakaz_oszustwa_blokuje_play_at(registry: StaticDataRegistry) -> None:
    before = _strategy_state(["disgrace"])
    picked = strategy_phase.pick_strategy_card(before, registry, "p1", 3)
    rolled = picked.clone()
    rolled.rng_counter = 5
    chain = _chain(before, picked, rolled)
    with pytest.raises(ValueError, match="Dice were rolled"):
        hold_rewind.play_at(chain, registry, "p2", "disgrace", 1)
    # ... the present snapshot is still reachable: only the normal window, no rewind
    assert [s["stepsBack"] for s in hold_rewind.candidates(chain, registry, "p2")[0]] == [0]


# ------------------------------------------------------------------ Coup d'Etat


def _action_state(hand: list[str]) -> GameState:
    players = _players(p2=hand)
    players["p1"].strategy_cards = [1]
    players["p2"].strategy_cards = [2]
    return GameState(
        phase=Phase.ACTION, speaker_id="p1", seating_order=["p1", "p2"],
        active_player_id="p1", players=players,
    )


def test_coup_konczy_ture_bez_akcji_strategicznej(registry: StaticDataRegistry) -> None:
    """Okno Coup: karta strategii zagrana, primary nierozpoczęte - zwykłe zagranie TERAZ."""
    state = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    assert state.players["p1"].exhausted_strategy_cards == [1]
    ok, _reason, window = reaction_cards.available(state, registry, "p2", "coup")
    assert ok and window is not None
    new_state, _ = action_cards.play_action_card(state, registry, "p2", "coup", actor_id="p2")
    assert new_state.active_player_id == "p2"  # tura przeszła dalej
    assert new_state.players["p1"].exhausted_strategy_cards == []  # karta nie wyczerpana
    assert new_state.pending_strategy is None and new_state.pending_window is None


def test_coup_nie_na_zapas_na_poczatku_tury(registry: StaticDataRegistry) -> None:
    """„Would perform a strategic action”: bez ogłoszonej akcji strategicznej nie ma okna
    (zgłoszenie 2026-11-15 - gracz wcale nie musi zagrać karty strategii)."""
    state = _action_state(["coup"])
    assert not reaction_cards.available(state, registry, "p2", "coup")[0]
    own = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    own.players["p1"].private.action_cards = ["coup"]
    own.players["p2"].private.action_cards = []
    assert not reaction_cards.available(own, registry, "p1", "coup")[0]  # nie na własną akcję


def test_coup_po_pierwszym_wyborze_tylko_przez_hold(registry: StaticDataRegistry) -> None:
    """Gracz złożył już pierwszy wybór primary: okno minęło, HOLD cofa do chwili ogłoszenia."""
    declared = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    chosen = declared.clone()
    assert chosen.pending_strategy is not None
    chosen.pending_strategy.draft = {"picked": True}  # szkic = wybór już złożony
    assert not reaction_cards.available(chosen, registry, "p2", "coup")[0]
    chain = _chain(declared, chosen)
    steps, _ = hold_rewind.candidates(chain, registry, "p2")
    assert [s["seq"] for s in steps] == [1]
    new_state, _ = hold_rewind.play_at(chain, registry, "p2", "coup", 1)
    assert new_state.active_player_id == "p2"
    assert new_state.players["p1"].exhausted_strategy_cards == []


# ------------------------------------------------------------------ Political Stability


def _status_state() -> GameState:
    players = _players(p1=["stability"])
    players["p1"].strategy_cards = [1, 2]
    players["p2"].strategy_cards = [3, 4]
    return GameState(
        phase=Phase.STATUS, speaker_id="p1", seating_order=["p1", "p2"], active_player_id="p1",
        players=players, status=StatusPhaseState(step=StatusStep.COMPLETE),
    )


def test_stability_zatrzymuje_karty_i_pomija_wybor(registry: StaticDataRegistry) -> None:
    state = _status_state()
    ok, _reason, _window = reaction_cards.available(state, registry, "p1", "stability")
    assert ok
    played, _ = action_cards.play_action_card(state, registry, "p1", "stability", actor_id="p1")
    done = status_phase.finish_status(played, registry)
    assert done.players["p1"].strategy_cards == [1, 2]  # nie wróciły
    assert done.players["p2"].strategy_cards == []
    assert done.phase is Phase.STRATEGY and done.round_number == 2
    assert strategy_phase.next_strategy_picker(done) == "p2"  # p1 nie wybiera
    assert not any(e.key == strategy_phase.STABILITY_KEY for e in done.active_effects)
    # kolejna runda zwraca karty normalnie
    assert not strategy_phase.retains_strategy_cards(done, "p1")


def test_stability_przechodzi_przez_faze_agendy(registry: StaticDataRegistry) -> None:
    state = _status_state()
    state.custodians_removed = True
    played, _ = action_cards.play_action_card(state, registry, "p1", "stability")
    in_agenda = status_phase.finish_status(played, registry)
    assert in_agenda.phase is Phase.AGENDA
    closed = strategy_phase.close_round_cards(in_agenda, registry)
    assert closed.players["p1"].strategy_cards == [1, 2]
    assert closed.strategy_card_tg == in_agenda.strategy_card_tg  # bez podwójnej akumulacji TG


def test_stability_nie_ma_okna_poza_krokiem_zwrotu(registry: StaticDataRegistry) -> None:
    state = _status_state()
    assert state.status is not None
    state.status.step = StatusStep.REDISTRIBUTE
    assert not reaction_cards.available(state, registry, "p1", "stability")[0]
    state.status.step = StatusStep.COMPLETE
    state.players["p1"].strategy_cards = []
    assert not reaction_cards.available(state, registry, "p1", "stability")[0]


# ------------------------------------------------------------------ Crash Landing


def _crash_state(registry: StaticDataRegistry, hits: int = 1) -> tuple[GameState, list[str]]:
    system_def = next(
        s for s in registry.systems.values()
        if s.planets and s.id != "18" and all(p in registry.planets for p in s.planets)
    )
    system = SystemState(
        position="101", system_id=system_def.id,
        space_units={"p1": {"cruiser": 1, "infantry": 2}, "p2": {"cruiser": 2}},
    )
    state = GameState(
        phase=Phase.ACTION, active_player_id="p2", active_system="101",
        players=_players(p1=["crashlanding"]), systems={"101": system},
        active_combat=ActiveCombat(
            kind="space", position="101", attacker="p2", defender="p1",
            step=CombatStep.ASSIGN, pending_hits={"p1": hits},
        ),
    )
    return state, list(system_def.planets)


def test_crashlanding_laduje_sile_naziemna_na_planete(registry: StaticDataRegistry) -> None:
    state, planets = _crash_state(registry)
    ok, _reason, window = reaction_cards.available(state, registry, "p1", "crashlanding")
    assert ok and window is not None and window.ctx["position"] == "101"
    implemented, inputs = action_cards.card_inputs(state, registry, "p1", "crashlanding")
    assert implemented
    assert {o["value"] for o in inputs[1]["options"]} == set(planets)
    assert inputs[0]["options"][0]["value"] == "infantry"
    assert "orbit" in inputs[0]["options"][0]["label"]

    new_state, _ = action_cards.play_action_card(
        state, registry, "p1", "crashlanding",
        {"unit": "infantry", "planet": planets[0]}, actor_id="p1",
    )
    system = new_state.systems["101"]
    assert system.space_units["p1"]["infantry"] == 1
    assert system.planet_units[planets[0]]["p1"]["infantry"] == 1
    with pytest.raises(ValueError, match="planet"):
        action_cards.play_action_card(
            state, registry, "p1", "crashlanding", {"unit": "infantry", "planet": "zzz"}
        )


@ruling("R_invasion/rules-reference/4.2", "R_coexistence/notes/1")
def test_crashlanding_coexists_without_triggering_ground_combat(
    registry: StaticDataRegistry,
) -> None:
    """Crash-landed units coexist: no automatic ground combat (I7a), the active player engages
    them only by choosing to (``invasion.declare_combat``, R_coexistence 12)."""
    from src.core import coexistence

    state, planets = _crash_state(registry)
    planet = planets[0]
    state.systems["101"].planet_owners = {planet: "p2"}
    state.systems["101"].planet_units = {planet: {"p2": {"infantry": 1}}}
    new_state, _ = action_cards.play_action_card(
        state, registry, "p1", "crashlanding", {"unit": "infantry", "planet": planet},
        actor_id="p1",
    )
    assert "p1" in coexistence.peaceful(new_state, "101", planet)
    assert new_state.systems["101"].planet_owners[planet] == "p2"  # control unchanged
    fight = coexistence.fighting
    assert fight(new_state, "101", planet, "p2", ["p1"]) == []
    assert fight(new_state, "101", planet, "p2", ["p1"], declared=["p1"]) == ["p1"]


def test_crashlanding_wymaga_zniszczenia_wszystkich_statkow(registry: StaticDataRegistry) -> None:
    state, _planets = _crash_state(registry, hits=0)
    assert not reaction_cards.available(state, registry, "p1", "crashlanding")[0]
    state2, _ = _crash_state(registry)
    state2.systems["101"].space_units["p1"]["cruiser"] = 2  # 1 trafienie nie zniszczy wszystkich
    assert not reaction_cards.available(state2, registry, "p1", "crashlanding")[0]
    state3, _ = _crash_state(registry)
    state3.systems["101"].space_units["p1"].pop("infantry")  # brak sił naziemnych w orbicie
    assert not reaction_cards.available(state3, registry, "p1", "crashlanding")[0]


def test_crashlanding_hold_rewind_do_kroku_przypisania(registry: StaticDataRegistry) -> None:
    before, planets = _crash_state(registry)
    after = before.clone()
    after.active_combat = None  # strata zadana, statki zniszczone
    after.systems["101"].space_units["p1"] = {}
    chain = _chain(before, after)
    steps, _ = hold_rewind.candidates(chain, registry, "p1")
    assert [s["seq"] for s in steps] == [1] and steps[0]["stepsBack"] == 1
    inputs = hold_rewind.inputs_at(chain, registry, "p1", "crashlanding", 1)[1]
    assert inputs[0]["options"]  # formularz liczony na migawce (są siły w orbicie)
    new_state, _ = hold_rewind.play_at(
        chain, registry, "p1", "crashlanding", 1, {"unit": "infantry", "planet": planets[0]}
    )
    assert new_state.systems["101"].planet_units[planets[0]]["p1"]["infantry"] == 1
    assert new_state.active_combat is not None  # walka wciąż w kroku przypisania


# ------------------------------------------------------------------ endpointy


def _client(registry: StaticDataRegistry, first: GameState) -> TestClient:
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=first)
    return TestClient(app)


def test_endpointy_hold_candidates_inputs_play(registry: StaticDataRegistry) -> None:
    before = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    client = _client(registry, before)
    service = client.app.state.service  # type: ignore[attr-defined]
    after = before.clone()
    assert after.pending_strategy is not None
    after.pending_strategy.draft = {"picked": True}
    service.replace_state(after, label="strategy:1")
    seq_before = service.recent_chain(5)[0][0]

    resp = client.get("/hold/candidates?player_id=p2")
    assert resp.status_code == 200
    body = resp.json()
    assert body["steps"][0]["seq"] == seq_before
    assert body["steps"][0]["stepsBack"] == 1
    assert body["steps"][0]["cards"][0]["card_id"] == "coup"
    assert body["steps"][0]["nextLabel"] == "strategy:1"
    assert body["steps"][0]["nextSeq"] == service.recent_chain(5)[-1][0]
    assert "limitReason" in body

    form = client.get(f"/hold/coup/inputs?player_id=p2&seq={seq_before}")
    assert form.status_code == 200 and form.json()["implemented"] is True

    bad = client.post(
        "/hold/play",
        json={"actor_id": "p1", "player_id": "p2", "card_id": "coup", "seq": seq_before},
    )
    assert bad.status_code == 422

    ok = client.post(
        "/hold/play",
        json={"actor_id": "p2", "player_id": "p2", "card_id": "coup", "seq": seq_before},
    )
    assert ok.status_code == 200 and ok.json()["implemented"] is True
    state = ok.json()["envelope"]["state"]
    assert state["active_player_id"] == "p2"
    assert state["players"]["p1"]["exhausted_strategy_cards"] == []
    # historia rozgałęziona: nowy krok jest następcą migawki seq_before, bez starego kroku
    labels = [label for _seq, label, _cur in service.history_entries()]
    assert labels[-1].startswith("hold-rewind:coup")
    assert "strategy:1" not in labels
    assert service.current_state().active_player_id == "p2"

    # po rewindzie kolejne cofnięcie jest zablokowane (czyste cofnięcie, zakaz 4)
    again = client.get("/hold/candidates?player_id=p2").json()
    assert again["steps"] == []


def _pause_client(registry: StaticDataRegistry) -> TestClient:
    """Agenda-revealed protective pause open; p1 holds two riders, p3 a salvage."""
    from src.core import reaction_pause
    from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p1": ["lead_rider", "imp_rider"], "p3": ["salvage"]}
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    app = create_app(
        registry=registry, store=EventStore(":memory:"),
        initial_state=state, now=lambda: 100.0,
    )
    return TestClient(app)


def test_hold_rewind_cannot_drop_a_queued_play(registry: StaticDataRegistry) -> None:
    """Attempt 4/fix 7b (own + other player): rewinding to before a queue commit is
    irreversible - the queued play survives with no silent wipe, history unchanged."""
    client = _pause_client(registry)
    service = client.app.state.service  # type: ignore[attr-defined]
    seq0 = client.get("/history").json()["entries"][-1]["seq"]

    resp = client.post("/action-card/play", json={
        "player_id": "p1", "card_id": "lead_rider", "actor_id": "p1",
        "params": {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2},
    })
    assert resp.status_code == 200, resp.text
    assert [q.item_id for q in service.current_state().queued_plays] == ["lead_rider"]
    labels_before = [e["label"] for e in client.get("/history").json()["entries"]]

    # Fix 7a: the playable override must not re-enable the pending player's other card.
    rows = client.get("/action-card/playable?player_id=p1").json()["cards"]
    imp = next(r for r in rows if r["card_id"] == "imp_rider")
    assert imp["playable"] is False and not imp.get("hold_seq")
    assert "already have a play queued" in (imp["reason"] or "")

    # Own rewind over the queue commit: refused, queue intact.
    resp = client.post("/hold/play", json={
        "actor_id": "p1", "player_id": "p1", "card_id": "imp_rider", "seq": seq0,
    })
    assert resp.status_code == 422 and "cannot go back" in resp.json()["detail"]
    # Another player's rewind over it: also refused, queue intact (no silent wipe).
    resp = client.post("/hold/play", json={
        "actor_id": "p3", "player_id": "p3", "card_id": "salvage", "seq": seq0,
    })
    assert resp.status_code == 422 and "cannot go back" in resp.json()["detail"]

    assert [q.item_id for q in service.current_state().queued_plays] == ["lead_rider"]
    assert [e["label"] for e in client.get("/history").json()["entries"]] == labels_before


def test_hold_play_at_current_seq_uses_the_pass_label_when_it_queues(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 4/fix 7c: /hold/play at the current seq queues like a normal play - pass
    label in /history, the card named nowhere before resolution."""
    client = _pause_client(registry)
    seq_now = client.get("/history").json()["entries"][-1]["seq"]

    resp = client.post("/hold/play", json={
        "actor_id": "p1", "player_id": "p1", "card_id": "lead_rider", "seq": seq_now,
        "params": {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2},
    })
    assert resp.status_code == 200, resp.text
    labels = [e["label"] for e in client.get("/history").json()["entries"]]
    # /history deliberately no longer names who passed (settle_labels.public_label, T-0885):
    # the label is the anonymous pass either way - and the played card is named nowhere.
    assert labels == ["initial", "reaction-pause:pass"]
    assert not any("lead_rider" in label for label in labels)


def test_hold_rewind_responses_identical_pass_vs_queue(registry: StaticDataRegistry) -> None:
    """Attempt 5/blocker 1: p3's /hold/candidates and /hold/play responses are byte-identical
    whether p1 passed or queued in the pause - the limit reason must not reveal a queue."""
    clients = []
    for mode in ("pass", "queue"):
        client = _pause_client(registry)
        service = client.app.state.service  # type: ignore[attr-defined]
        seq0 = client.get("/history").json()["entries"][-1]["seq"]
        if mode == "pass":
            resp = client.post("/reaction-pause/pass", json={"actor_id": "p1"})
        else:
            resp = client.post("/action-card/play", json={
                "player_id": "p1", "card_id": "lead_rider", "actor_id": "p1",
                "params": {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2},
            })
        assert resp.status_code == 200, resp.text
        clients.append((client, seq0))
        assert service.current_state().reaction_pause is not None

    (pass_client, seq_pass), (queue_client, seq_queue) = clients
    assert pass_client.get("/hold/candidates?player_id=p3").text == (
        queue_client.get("/hold/candidates?player_id=p3").text
    )
    pass_play = pass_client.post("/hold/play", json={
        "actor_id": "p3", "player_id": "p3", "card_id": "salvage", "seq": seq_pass,
    })
    queue_play = queue_client.post("/hold/play", json={
        "actor_id": "p3", "player_id": "p3", "card_id": "salvage", "seq": seq_queue,
    })
    assert pass_play.status_code == queue_play.status_code == 422
    assert pass_play.text == queue_play.text
    assert "queued" not in pass_play.text.lower()


def test_endpoint_candidates_422_dla_nieznanego_gracza(registry: StaticDataRegistry) -> None:
    client = _client(registry, _action_state([]))
    assert client.get("/hold/candidates?player_id=zzz").status_code == 422


def test_disgrace_po_wyborze_rywala_gra_sie_normalnie(registry: StaticDataRegistry) -> None:
    """User decision 2026-11-30: right after a rival picks, the card is played in the normal
    reaction window (no rewind): the pick is taken back and that card is forbidden."""
    state = _strategy_state(["disgrace"])
    state.strategy_card_tg = {3: 2}
    client = _client(registry, state)
    service = client.app.state.service  # type: ignore[attr-defined]
    assert client.get("/action-card/playable?player_id=p2").json()["cards"][0]["playable"] is False
    picked = client.post("/strategy/pick", json={"player_id": "p1", "initiative": 3})
    assert picked.status_code == 200
    row = client.get("/action-card/playable?player_id=p2").json()["cards"][0]
    assert row["playable"] is True and row["reaction"] is True
    assert row.get("hold_seq") is None

    ok = client.post(
        "/action-card/play",
        json={"actor_id": "p2", "player_id": "p2", "card_id": "disgrace"},
    )
    assert ok.status_code == 200, ok.text
    now = service.current_state()
    assert now.players["p1"].strategy_cards == [] and now.players["p1"].trade_goods == 0
    assert now.strategy_card_tg[3] == 2 and now.active_player_id == "p1"
    assert strategy_phase.forbidden_picks(now, "p1") == {3}
    assert client.get("/action-card/playable?player_id=p2").json()["cards"] == []


# ------------------------------------------------------------------ wszystkie karty reakcji


def test_kazda_karta_reakcji_poza_sabotage_jest_cofalna(registry: StaticDataRegistry) -> None:
    """HOLD obejmuje każdą kartę reakcji (okno when/after...), nie ACTION i nie Sabotage."""
    from src.core.components import ComponentCategory
    from src.core.timing_spec import TriggerKind

    for card_id in ("disgrace", "coup", "stability", "crashlanding", "counterstroke", "upgrade"):
        assert reaction_cards.is_rewindable(registry, card_id), card_id
    for card_id in ("sabo1", "sabo2", "sabo3", "sabo4"):
        assert not reaction_cards.is_rewindable(registry, card_id)
    actions = [
        ref.id
        for ref in registry.catalog.query_timing(TriggerKind.ACTION)
        if ref.category is ComponentCategory.ACTION_CARD
    ]
    assert actions
    assert not any(reaction_cards.is_rewindable(registry, card_id) for card_id in actions)


def test_counterstroke_po_ruchu_rywala_przez_hold(registry: StaticDataRegistry) -> None:
    """Okno „after another player activates” zamyka pierwszy ruch - HOLD cofa do aktywacji."""
    from src.core.game_state import TacticalStep

    window = GameState(
        phase=Phase.ACTION, active_player_id="p1", active_system="101",
        tactical_step=TacticalStep.MOVEMENT, players=_players(p2=["counterstroke"]),
        systems={"101": SystemState(position="101", system_id="18", command_tokens=["p1", "p2"])},
    )
    assert action_cards.playability(window, registry, "p2")[0]["playable"]
    moved = window.clone()
    moved.tactical_moved = True  # krok rywala bez kości: okno minęło
    assert not action_cards.playability(moved, registry, "p2")[0]["playable"]

    chain = _chain(window, moved)
    assert hold_rewind.just_passed(chain, registry, "p2") == {"counterstroke": 1}
    steps, _limit = hold_rewind.candidates(chain, registry, "p2")
    assert [(s["seq"], [c["card_id"] for c in s["cards"]]) for s in steps] == [
        (1, ["counterstroke"])
    ]
    before = window.players["p2"].tactical_cc
    new_state, implemented = hold_rewind.play_at(
        chain, registry, "p2", "counterstroke", 1, actor_id="p2"
    )
    assert implemented
    assert not new_state.tactical_moved  # cofnięty ruch
    assert new_state.systems["101"].command_tokens == ["p1"]
    assert new_state.players["p2"].tactical_cc == before + 1


@pytest.mark.parametrize("cargo_removed", [False, True])
def test_crashlanding_po_zniszczeniu_ostatniego_statku_karta(
    registry: StaticDataRegistry, cargo_removed: bool
) -> None:
    """User decision 2026-11-30: also after a card (or anything else) destroys the last ship -
    even when the capacity removal has already taken the ground forces out of orbit."""
    state, planets = _crash_state(registry, hits=0)
    state.active_combat = None
    state.pending_window = None
    system = state.systems["101"]
    unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, unit_ops.UnitCause.DESTROYED)
    assert state.crash_site is not None and state.crash_site["player"] == "p1"
    if cargo_removed:
        system.space_units["p1"].pop("infantry")
    assert reaction_cards.available(state, registry, "p1", "crashlanding")[0]
    new, _ = action_cards.play_action_card(
        state, registry, "p1", "crashlanding", {"unit": "infantry", "planet": planets[0]}
    )
    assert new.systems["101"].planet_units[planets[0]]["p1"]["infantry"] == 1
    assert new.crash_site is None


def test_crashlanding_przed_przypisaniem_trafien_space_cannon(
    registry: StaticDataRegistry,
) -> None:
    state, _planets = _crash_state(registry, hits=0)
    state.active_combat = None
    state.tactical_step = TacticalStep.SPACE_CANNON
    state.pending_window = TimingWindow(
        window_type=WindowType.SPACE_CANNON, queue=["p2"],
        context={"roller": "p2", "target": "p1", "hits": 1, "rolls": "[]"},
    )
    assert reaction_cards.available(state, registry, "p1", "crashlanding")[0]
    state.pending_window.context["hits"] = 0
    assert not reaction_cards.available(state, registry, "p1", "crashlanding")[0]


def test_crashlanding_space_cannon_losses_are_not_offered_twice(
    registry: StaticDataRegistry,
) -> None:
    """The window BEFORE the Space Cannon losses is the only one: the destruction itself does
    not open a second "last ship destroyed" window."""
    state, _planets = _crash_state(registry, hits=0)
    state.active_combat = None
    state.tactical_step = TacticalStep.SPACE_CANNON
    state.pending_window = TimingWindow(
        window_type=WindowType.SPACE_CANNON, queue=["p2"],
        context={"roller": "p2", "target": "p1", "hits": 1, "rolls": "[]"},
    )
    system = state.systems["101"]
    unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, unit_ops.UnitCause.DESTROYED)
    assert state.crash_site is None


# ------------------------------------------------------------------ T-0887: closed windows + speed


def test_okno_pauzy_zamkniete_bez_zagrania_jest_osiagalne(registry: StaticDataRegistry) -> None:
    """User decision 2026-12-23: a protective window that closed on its timer without a play is
    reachable again - snapshots inside it carry ``windowLabel`` and the card plays before it."""
    from src.core import reaction_pause

    declared = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    declared.rng_seed = 7
    opened = declared.clone()
    reaction_pause.sync(opened, registry, now=100.0)
    assert opened.reaction_pause is not None
    label = opened.reaction_pause.label
    waited = opened.clone()
    assert waited.reaction_pause is not None
    waited.reaction_pause.seconds += 10.0  # bookkeeping step inside the window ("more time")
    closed = reaction_pause.release(waited, now=100.0 + 10_000.0)
    assert closed.reaction_pause is None

    chain = _chain(declared, opened, waited, closed)
    steps, _limit = hold_rewind.candidates(chain, registry, "p2")
    by_seq = {s["seq"]: s for s in steps}
    assert {1, 2, 3} <= set(by_seq)
    assert by_seq[3]["windowLabel"] == label  # stood inside the now-closed window
    assert by_seq[2]["windowLabel"] == label
    assert by_seq[1]["windowLabel"] is None
    assert hold_rewind.just_passed(chain, registry, "p2") == {"coup": 3}

    new_state, _ = hold_rewind.play_at(chain, registry, "p2", "coup", 1, actor_id="p2")
    assert new_state.active_player_id == "p2"
    assert new_state.players["p1"].exhausted_strategy_cards == []


def test_okno_pauzy_zamkniete_z_zagraniem_nie_jest_osiagalne(registry: StaticDataRegistry) -> None:
    """A window closed WITH a play (here: Coup queued in the pause) stays a stop, with the one
    neutral wording - it says nothing about whose card it was."""
    from src.core import reaction_pause

    declared = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    declared.rng_seed = 7
    opened = declared.clone()
    reaction_pause.sync(opened, registry, now=100.0)
    assert opened.reaction_pause is not None
    queued, _ = action_cards.play_action_card(opened, registry, "p2", "coup", actor_id="p2")
    assert queued.queued_plays and queued.reaction_pause is None

    chain = _chain(declared, opened, queued)
    steps, limit = hold_rewind.candidates(chain, registry, "p2")
    assert steps == []
    assert limit == hold_rewind.PAUSE_REASON
    assert "coup" not in limit and "queued" not in limit.lower()


def test_candidates_nie_oceniaja_calej_reki_na_migawke(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Speed (T-0887): with a 113-card hand and 9 snapshots, candidates run ZERO whole-hand
    playability evaluations and at most one per-card check per snapshot - the same cards as the
    whole-hand path gave."""
    calls = {"whole": 0, "per_card": 0}
    real_whole = action_cards.playability
    real_card = action_cards.card_playable

    def counting_whole(*args: object, **kwargs: object) -> object:
        calls["whole"] += 1
        return real_whole(*args, **kwargs)  # type: ignore[arg-type]

    def counting_card(*args: object, **kwargs: object) -> object:
        calls["per_card"] += 1
        return real_card(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(action_cards, "playability", counting_whole)
    monkeypatch.setattr(action_cards, "card_playable", counting_card)

    filler = ["coup", "stability", "crashlanding", "counterstroke", "sabo1"]
    hand = ["coup"] + [filler[i % len(filler)] for i in range(112)]
    assert len(hand) == 113
    base = _action_state(hand)
    base.action_card_limit_disabled = True  # the user's 113-card saves play over the limit
    # Snapshots in the announced-strategic-action window: Coup stands in every one of them.
    declared = strategic_action.play_strategy_card(base, registry, "p1", 1)
    states = []
    for i in range(9):
        snap = declared.clone()
        snap.players["p1"].trade_goods = i
        states.append(snap)
    chain = _chain(*states)
    steps, limit = hold_rewind.candidates(chain, registry, "p2")
    assert calls["whole"] == 0
    assert calls["per_card"] <= 2 * len(chain)
    assert limit is None
    assert [s["seq"] for s in steps] == list(range(9, 0, -1))
    assert all(any(c["card_id"] == "coup" for c in s["cards"]) for s in steps)


# ------------------------------------------------------------------ T-0887 attempt 2


def test_ujawnienie_informacji_ukrytej_blokuje_cofanie() -> None:
    """Attempt 2/3: a reveal is a stop - public reveal counters and private showings alike."""
    from src.core.game_state import ActionCardReveal, CardReveal

    base = GameState(players=_players(p1=["veto"]))

    voluntary = base.clone()
    voluntary.action_card_reveal = ActionCardReveal(seq=1, player="p1", cards=["veto"])
    assert hold_rewind.is_irreversible_step(base, voluntary) == "A card was revealed"

    engine = base.clone()
    engine.card_reveal = CardReveal(seq=1, player="p1")
    assert hold_rewind.is_irreversible_step(base, engine) == "A card was revealed"

    relic = base.clone()
    relic.relic_reveal_seq = 1
    relic.relic_reveal = {
        "seq": 1, "playerId": "p1", "relicId": "crown_of_thalnos", "source": "deck",
    }
    assert hold_rewind.is_irreversible_step(base, relic) == "A card was revealed"

    empty_deck = base.clone()
    empty_deck.relic_reveal_seq = 1  # seq rises even when nothing is shown (relics.py)
    empty_deck.relic_reveal = {
        "seq": 1, "playerId": "p1", "relicId": None, "source": "deck",
    }
    assert hold_rewind.is_irreversible_step(base, empty_deck) is None

    secrets = base.clone()
    secrets.players["p1"].private.revealed_secrets = {"p2": ["secret1"]}
    assert hold_rewind.is_irreversible_step(base, secrets) == "A card was revealed"

    peeked = base.clone()
    peeked.players["p1"].private.agenda_peek = ["revolution"]
    assert hold_rewind.is_irreversible_step(base, peeked) == "A card was revealed"


def _clock_client(
    registry: StaticDataRegistry, state: GameState, clock: list[float]
) -> tuple[TestClient, object]:
    app = create_app(
        registry=registry, store=EventStore(":memory:"),
        initial_state=state, now=lambda: clock[0],
    )
    return TestClient(app), app.state.ctx.service


def _candidates(client: TestClient, player_id: str) -> dict[str, Any]:
    resp = client.get("/hold/candidates", params={"player_id": player_id})
    assert resp.status_code == 200, resp.text
    body: dict[str, Any] = resp.json()
    return body


def test_notka_ta_zamykajaca_okno_nie_jest_pusta(registry: StaticDataRegistry) -> None:
    """Attempt 2/2, real commit shape: Trade Agreement queues in the replenish pause, closes
    it and drains in the SAME solo commit - the window is not empty, Hold cannot re-enter it."""
    from src.core import economy, reaction_pause
    from src.core.game_state import ControlType
    from tests.test_promissory_play import _state as _ta_state

    state = _ta_state()
    state.rng_seed = 7
    state.players["p1"].control_type = ControlType.BOT  # p2 (the holder) is the only human
    economy.replenish_commodities(state, "p1")
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    clock = [100.0]
    client, service = _clock_client(registry, state, clock)
    seq_in = service.current_seq()  # type: ignore[attr-defined]

    resp = client.post("/promissory/play", json={
        "player_id": "p2", "note_id": "red_ta", "actor_id": "p2", "params": {},
    })
    assert resp.status_code == 200, resp.text
    current = service.current_state()  # type: ignore[attr-defined]
    assert current.reaction_pause is None and current.queued_plays == []
    assert current.players["p1"].commodities == 0
    assert "red_ta" in current.players["p1"].private.promissory_notes

    body = _candidates(client, "p2")
    steps = body["steps"]
    assert all(s["seq"] > seq_in for s in steps)
    chain = [Snapshot(seq, label, st) for seq, label, st in service.recent_chain(10)]  # type: ignore[attr-defined]
    reach, _limit = hold_rewind.reachable_snapshots(chain)
    assert seq_in not in {item.snapshot.seq for item in reach}


def test_quash_zamykajacy_okno_nie_jest_pusty(registry: StaticDataRegistry) -> None:
    """Attempt 2/2: Quash (faction component) queues in the agenda pause and drains in the
    closing solo commit - the window held a play, Hold does not re-enter it."""
    from src.core import reaction_pause
    from src.core.game_state import ControlType
    from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["veto"]})
    state.players["p1"].faction = "xxcha"
    state.players["p1"].strategic_cc = 2
    state.players["p2"].control_type = ControlType.BOT
    state.players["p3"].control_type = ControlType.BOT
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    clock = [100.0]
    client, service = _clock_client(registry, state, clock)
    seq_in = service.current_seq()  # type: ignore[attr-defined]

    resp = client.post("/faction-component/play", json={
        "player_id": "p1", "kind": "ability", "component_id": "quash",
        "actor_id": "p1", "params": {},
    })
    assert resp.status_code == 200, resp.text
    current = service.current_state()  # type: ignore[attr-defined]
    assert current.queued_plays == []
    assert current.agenda is not None and current.agenda.agenda_id == DIRECTIVE
    assert current.players["p1"].strategic_cc == 1
    # The replacement agenda pauses again (and the first vote window after it): pass each
    # standing pause closed by its first eligible player.
    for _ in range(4):
        standing = service.current_state().reaction_pause  # type: ignore[attr-defined]
        if standing is None:
            break
        resp = client.post(
            "/reaction-pause/pass", json={"actor_id": standing.eligible[0]},
        )
        assert resp.status_code == 200, resp.text
    assert service.current_state().reaction_pause is None  # type: ignore[attr-defined]

    body = _candidates(client, "p1")
    steps = body["steps"]
    assert all(s["seq"] > seq_in for s in steps)
    chain = [Snapshot(seq, label, st) for seq, label, st in service.recent_chain(10)]  # type: ignore[attr-defined]
    reach, _limit = hold_rewind.reachable_snapshots(chain)
    assert seq_in not in {item.snapshot.seq for item in reach}
    # Directly: the segment is not classified empty (its agenda-deck change would block the
    # walk anyway; the classification itself is the fail-closed evidence).
    states = [snap.state for snap in chain]
    first = next(i for i, snap in enumerate(chain) if snap.seq == seq_in)
    assert first not in hold_rewind.empty_closed_pause_steps(states)


def test_koszt_komponentu_w_zamknietym_oknie_to_gra_a_lapsed_nie() -> None:
    """Attempt 3/6: an immediate faction-component use whose only trace is its cost
    (exhausted leader, spent token/trade goods) makes the segment played; a lapsed-offer
    ability note does not."""
    from src.core.game_state import ReactionPause

    def segment(first_mutation: Any = None) -> set[int]:
        def mutate(state: GameState) -> None:
            if first_mutation is not None:
                first_mutation(state)

        base = GameState(players=_players())
        inside = base.clone()
        inside.reaction_pause = ReactionPause(
            key="k", event="agenda.revealed", moment="after", label="window",
            opened_at=0.0, eligible=["p1"],
        )
        closed = inside.clone()
        closed.reaction_pause = None
        mutate(closed)
        return hold_rewind.empty_closed_pause_steps([base, inside, closed])

    leader = segment(lambda s: s.players["p1"].leader_states.update({"agent": "exhausted"}))
    assert 1 not in leader
    token = segment(lambda s: setattr(s.players["p1"], "strategic_cc", 5))
    assert 1 not in token
    goods = segment(lambda s: setattr(s.players["p1"], "trade_goods", 3))
    assert 1 not in goods

    def lapsed(state: GameState) -> None:
        state.ability_note_seq = 1
        state.ability_notes = [{
            "seq": "1", "player": "p1", "component": "offers:x",
            "detail": "no legal target", "lapsed": True,
        }]

    assert 1 in segment(lapsed)


def test_zwrocona_kolejkowana_gra_zostaje_pusta() -> None:
    """Attempt 3/7: a queued play that came back unplayed (card back in hand, queue empty at
    the close) leaves the segment EMPTY on purpose - classifying it played would tell the
    table somebody queued (54.17). A still-queued entry at the close is NOT empty."""
    from src.core.game_state import QueuedPlay, ReactionPause

    base = GameState(players=_players(p1=["lead_rider"]))
    inside = base.clone()
    inside.reaction_pause = ReactionPause(
        key="k", event="agenda.revealed", moment="after", label="window",
        opened_at=0.0, eligible=["p1"],
    )
    queued = inside.clone()
    queued.queued_plays = [QueuedPlay(
        player_id="p1", kind="action_card", item_id="lead_rider", params={},
        window_key="k", event="agenda.revealed", moment="after", seq=1,
    )]
    returned = queued.clone()
    returned.reaction_pause = None
    returned.queued_plays = []
    steps = hold_rewind.empty_closed_pause_steps([base, inside, queued, returned])
    assert steps == {1, 2}

    still_queued = returned.clone()
    still_queued.queued_plays = queued.queued_plays
    steps = hold_rewind.empty_closed_pause_steps([base, inside, queued, still_queued])
    assert 2 not in steps


def test_karta_z_cmentarzyska_zamykajaca_okno_nie_jest_pusta(registry: StaticDataRegistry) -> None:
    """Attempt 2/2: a Salvage Yard rider queues, drains and is PURGED (never discarded) in the
    closing solo commit - no discard trace, yet the window held a play."""
    from src.core import reaction_pause
    from src.core.game_state import ControlType
    from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["veto"]})
    state.players["p1"].controlled_planets = ["garbozia"]
    state.legendary_cards["garbozia"] = ["lead_rider"]
    state.players["p2"].control_type = ControlType.BOT
    state.players["p3"].control_type = ControlType.BOT
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    clock = [100.0]
    client, service = _clock_client(registry, state, clock)
    seq_in = service.current_seq()  # type: ignore[attr-defined]

    resp = client.post("/action-card/play", json={
        "player_id": "p1", "card_id": "lead_rider", "actor_id": "p1",
        "params": {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2},
    })
    assert resp.status_code == 200, resp.text
    current = service.current_state()  # type: ignore[attr-defined]
    assert current.reaction_pause is None and current.queued_plays == []
    assert current.legendary_cards.get("garbozia", []) == []  # purged from the yard
    assert "lead_rider" not in current.decks.action_card_discard

    body = _candidates(client, "p1")
    steps = body["steps"]
    assert all(s["seq"] > seq_in for s in steps)


def _agenda_open_client(
    registry: StaticDataRegistry, hands: dict[str, list[str]]
) -> tuple[TestClient, object, list[float]]:
    from src.core import reaction_pause
    from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed

    state = _revealed(registry, [LAW, DIRECTIVE], hands)
    state.rng_seed = 7
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    clock = [100.0]
    client, service = _clock_client(registry, state, clock)
    return client, service, clock


def test_hold_gra_w_migawce_zamknietego_okna(registry: StaticDataRegistry) -> None:
    """Attempt 2/8: a window that closed empty (timer release) is on the Hold list with its
    label, and playing at the snapshot inside it queues there - history branches the release
    away."""
    client, service, clock = _agenda_open_client(
        registry, {"p1": ["lead_rider"], "p3": ["salvage"]}
    )
    pause = service.current_state().reaction_pause  # type: ignore[attr-defined]
    assert pause is not None
    label, key = pause.label, pause.key
    seq_in = service.current_seq()  # type: ignore[attr-defined]

    clock[0] = 1000.0
    resp = client.post("/reaction-pause/release", json={"actor_id": "p1", "key": key})
    assert resp.status_code == 200 and resp.json()["released"] is True, resp.text
    assert service.current_state().reaction_pause is None  # type: ignore[attr-defined]

    body = _candidates(client, "p1")
    steps = body["steps"]
    inside = [s for s in steps if s["seq"] == seq_in]
    assert inside and inside[0]["windowLabel"] == label

    resp = client.post("/hold/play", json={
        "actor_id": "p1", "player_id": "p1", "card_id": "lead_rider", "seq": seq_in,
        "params": {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2},
    })
    assert resp.status_code == 200, resp.text
    current = service.current_state()  # type: ignore[attr-defined]
    assert [q.item_id for q in current.queued_plays] == ["lead_rider"]
    assert current.reaction_pause is not None
    seqs = [e["seq"] for e in client.get("/history").json()["entries"]]
    assert seq_in in seqs and service.current_seq() not in (seq_in,)  # type: ignore[attr-defined]
    assert len(seqs) == 2  # initial + the branched queue commit; the release is gone


@pytest.mark.parametrize(
    ("kind", "expected_limit"),
    [
        ("dice", "Dice were rolled"),
        # A draw changes a hand inside the segment: fail-closed play evidence, so the walk
        # stops at the close with the neutral pause wording instead of crossing.
        ("draw", hold_rewind.PAUSE_REASON),
        ("round", "The game phase changed"),
    ],
)
def test_anticheat_w_kroku_zamykajacym_blokuje_hold(
    registry: StaticDataRegistry, kind: str, expected_limit: str
) -> None:
    """Attempt 2/1+8: a dice roll, a draw or a round change committed while the window stands
    (here through the service commit, then a timer release) still blocks Hold - transparency
    lifts only the pause clause."""
    client, service, clock = _agenda_open_client(
        registry, {"p1": ["lead_rider"], "p3": ["salvage"]}
    )
    seq_in = service.current_seq()  # type: ignore[attr-defined]
    bad = service.current_state().clone()  # type: ignore[attr-defined]
    if kind == "dice":
        bad.rng_counter += 1
    elif kind == "draw":
        bad.players["p3"].private.action_cards = [*bad.players["p3"].private.action_cards, "veto"]
    else:
        bad.round_number += 1
    service.replace_state(bad, label=f"test:{kind}", settle=False)  # type: ignore[attr-defined]
    pause = service.current_state().reaction_pause  # type: ignore[attr-defined]
    assert pause is not None
    clock[0] = 1000.0
    resp = client.post("/reaction-pause/release", json={"actor_id": "p1", "key": pause.key})
    assert resp.status_code == 200 and resp.json()["released"] is True, resp.text

    body = _candidates(client, "p1")
    steps = body["steps"]
    assert all(s["seq"] > seq_in for s in steps)
    assert body["limitReason"] == expected_limit


def test_ujawnienie_w_oknie_blokuje_hold(registry: StaticDataRegistry) -> None:
    """Attempt 2/3+8: a reveal committed inside the window (real core reveal + service commit)
    blocks Hold even though the window later closes empty."""
    from src.core import card_draw

    client, service, clock = _agenda_open_client(
        registry, {"p1": ["lead_rider"], "p3": ["salvage"]}
    )
    seq_in = service.current_seq()  # type: ignore[attr-defined]
    revealed = card_draw.reveal_action_cards(
        service.current_state(), "p1", ["lead_rider"]  # type: ignore[attr-defined]
    )
    service.replace_state(revealed, label="action-card:reveal")  # type: ignore[attr-defined]
    pause = service.current_state().reaction_pause  # type: ignore[attr-defined]
    assert pause is not None
    clock[0] = 1000.0
    resp = client.post("/reaction-pause/release", json={"actor_id": "p1", "key": pause.key})
    assert resp.status_code == 200 and resp.json()["released"] is True, resp.text

    body = _candidates(client, "p1")
    steps = body["steps"]
    assert all(s["seq"] > seq_in for s in steps)
    # The reveal is fail-closed play evidence inside the segment: the walk stops at the close
    # with the neutral wording and never crosses the reveal step (unit reason pinned in
    # test_ujawnienie_informacji_ukrytej_blokuje_cofanie).
    assert body["limitReason"] == hold_rewind.PAUSE_REASON


# ------------------------------------------------------------------ T-0887 attempt 3


def test_hold_candidates_nie_nazywaja_pasujacego(registry: StaticDataRegistry) -> None:
    """Attempt 3/5: /hold/candidates labels go through public_label like /history - no step
    or nextLabel names who passed."""
    client, service, clock = _agenda_open_client(
        registry, {"p1": ["lead_rider"], "p3": ["salvage"]}
    )
    resp = client.post("/reaction-pause/pass", json={"actor_id": "p3"})
    assert resp.status_code == 200, resp.text

    body = _candidates(client, "p1")
    labels = [s["label"] for s in body["steps"]] + [s["nextLabel"] for s in body["steps"]]
    assert not any(label and label.endswith(":p3") for label in labels)
    assert "reaction-pause:pass" in labels


def _drain_until_quiet(client: TestClient, service: Any, clock: list[float]) -> None:
    """Release/pass standing pauses (advancing the clock) until the queue is empty."""
    for _ in range(8):
        current = service.current_state()
        if current.reaction_pause is None and not current.queued_plays:
            return
        if current.reaction_pause is not None:
            clock[0] += 1000.0
            actor = current.reaction_pause.eligible[0]
            resp = client.post(
                "/reaction-pause/release",
                json={"actor_id": actor, "key": current.reaction_pause.key},
            )
            if resp.status_code == 200 and resp.json().get("released"):
                continue
            resp = client.post("/reaction-pause/pass", json={"actor_id": actor})
            assert resp.status_code == 200, resp.text
        else:
            # A queued play waits behind a settled state: settle one real step via service.
            service.replace_state(current.clone(), label="test:settle")
    current = service.current_state()
    assert current.reaction_pause is None and current.queued_plays == []


def test_zwrocona_gra_niewidoczna_dla_innych(registry: StaticDataRegistry) -> None:
    """Attempt 3/7: p2's rider queues and comes back unplayed (p1's queued Veto lands first
    and discards the agenda). For the third player p3, Hold candidates and the Undo verdict
    are byte-identical to the same game where p2 simply passed."""
    rider_params = {"outcome": "for", "tactical": 1, "fleet": 0, "strategic": 2}
    answers = []
    for mode in ("queue", "pass"):
        client, service, clock = _agenda_open_client(
            registry, {"p1": ["veto"], "p2": ["lead_rider"], "p3": ["salvage"]}
        )
        if mode == "queue":
            resp = client.post("/action-card/play", json={
                "player_id": "p2", "card_id": "lead_rider", "actor_id": "p2",
                "params": rider_params,
            })
        else:
            resp = client.post("/reaction-pause/pass", json={"actor_id": "p2"})
        assert resp.status_code == 200, resp.text
        resp = client.post("/action-card/play", json={
            "player_id": "p1", "card_id": "veto", "actor_id": "p1", "params": {},
        })
        assert resp.status_code == 200, resp.text
        _drain_until_quiet(client, service, clock)
        current = service.current_state()  # type: ignore[attr-defined]
        assert "veto" in current.decks.action_card_discard  # Veto landed in both games
        assert "lead_rider" in current.players["p2"].private.action_cards  # rider back/kept
        answers.append((
            client.get("/hold/candidates", params={"player_id": "p3"}).text,
            client.get("/undo/mine", params={"player_id": "p3"}).text,
        ))
    assert answers[0] == answers[1]
