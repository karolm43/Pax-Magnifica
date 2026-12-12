"""Testy hold-rewind (RULES.md 53.7): cofnięcie do okna, które minęło + karty reakcji."""

from __future__ import annotations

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
    state.quick_reaction_windows = False
    state.reaction_window_seconds = 5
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
    assert labels == ["initial", "reaction-pause:pass:p1"]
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
