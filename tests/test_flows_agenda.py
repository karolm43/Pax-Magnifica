"""Scenariusz przez prawdziwe API: efekty agend w oknie Rady (RULES.md 51.6).

Decyzja z efektu agendy sama wyskakuje graczowi (oferta obowiązkowa), mówca nie przejdzie dalej
bez niej, a rider jest jawny w web-data (na jaki wynik go zagrano).
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _to_agenda(flow: Flow, deck: list[str], hand: dict[str, list[str]]) -> str:
    """Status → agenda z ustaloną talią agend i kartami w rękach; zwraca mówcę."""
    flow.post("/god-mode/patch", {"custodians_removed": True})
    flow.to_status()
    flow.finish_status()
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    assert state.phase.value == "AGENDA"
    state.decks.agenda_deck = list(deck)
    state.decks.agenda_deck_seeded = True
    for pid, cards in hand.items():
        state.players[pid].private.action_cards = list(cards)
    service.replace_state(state, label="test")
    return str(state.speaker_id)


def _agenda(flow: Flow) -> Any:
    data = flow.client.get("/api/public/game/test/web-data").json()
    return data["gameState"]["agendaPhase"]


def _abstain_all(flow: Flow) -> None:
    for _ in range(4):
        voter = flow.state()["agenda"]
        current = [p for p in voter["vote_order"]
                   if p not in voter["votes"] and p not in voter["abstained"]
                   and p not in voter["blocked"]]
        if not current or voter["step"] != "VOTE":
            return
        flow.post("/agenda/abstain", {"player_id": current[0]})


def test_decyzja_z_agendy_i_jawny_rider(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "hacan")
    speaker = _to_agenda(flow, ["grant_reallocation", "mutiny"], {flow.other: ["trade_rider"]})
    flow.post("/agenda/reveal", {"player_id": speaker})
    flow.post("/action-card/play", {
        "player_id": flow.other, "card_id": "trade_rider", "params": {"outcome": flow.me},
    })
    flow.finish_hold()  # okno Sabotage: nikt nie anuluje, mija stały czas (54.11)
    predictions = _agenda(flow)["predictions"]
    assert [(p["playerId"], p["card"], p["outcome"]) for p in predictions] == [
        (flow.other, "trade_rider", flow.me)
    ]
    _abstain_all(flow)
    flow.post("/agenda/decide", {"player_id": speaker, "outcome": flow.me})
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})
    assert flow.state()["agenda"]["resolved_outcome"] == flow.me
    # Research Grant Reallocation: wybrany sam dostaje decyzję (którą technologię zdobyć).
    offer = flow.offer("Research Grant Reallocation")
    assert offer["mandatory"]
    flow.post("/agenda/continue", {"player_id": speaker}, ok=False)
    assert flow.state()["agenda"]["step"] == "RESOLVED"  # mówca czeka na decyzję
    field = offer["inputs"][0]
    assert field["kind"] == "research"  # pełne okno drzewa technologii, nie lista
    tech = next(r["id"] for r in field["research"]["tree"] if r["status"] == "available")
    flow.accept("Research Grant Reallocation", {"research": {"tech": tech}})
    state = flow.state()
    assert tech in state["players"][flow.me]["technologies"]
    assert state["players"][flow.other]["trade_goods"] >= 5  # trafiony Trade Rider
    flow.post("/agenda/continue", {"player_id": speaker})
    assert flow.state()["agenda"]["step"] == "REVEAL"


def test_rider_order_through_api(registry: StaticDataRegistry) -> None:
    """R_agenda_phase notes/9: a player with two successful riders chooses their order.

    The window is public (``riderChoice``), only the chooser's request is legal, one rider is
    settled per call, and the speaker cannot continue before the order is resolved.
    """
    flow = Flow(registry, "hacan")
    speaker = _to_agenda(
        flow, ["regulations", "mutiny"], {flow.me: ["imp_rider", "trade_rider"]}
    )
    flow.post("/agenda/reveal", {"player_id": speaker})
    for card in ("imp_rider", "trade_rider"):
        flow.post(
            "/action-card/play",
            {"player_id": flow.me, "card_id": card, "params": {"outcome": "for"}},
        )
        flow.finish_hold()  # okno Sabotage mija bez anulowania (54.11)
    _abstain_all(flow)
    flow.post("/agenda/decide", {"player_id": speaker, "outcome": "for"})
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})
    agenda = _agenda(flow)
    assert agenda["resolvedOutcome"] == "for"
    # Both predictions are successful: the choice is the rider player's, played order first.
    assert agenda["riderChoice"] == {
        "player": flow.me,
        "cards": [
            {"card": "imp_rider", "cardName": "Imperial Rider"},
            {"card": "trade_rider", "cardName": "Trade Rider"},
        ],
    }
    flow.post("/agenda/continue", {"player_id": speaker}, ok=False)  # order still open
    flow.post("/agenda/rider", {"player_id": flow.other, "card": "imp_rider"}, ok=False)
    assert _agenda(flow)["riderChoice"]["player"] == flow.me

    # The second rider first, exactly as the player chose; the last one then resolves itself.
    flow.post("/agenda/rider", {"player_id": flow.me, "card": "trade_rider"})
    state = flow.state()
    assert state["players"][flow.me]["trade_goods"] >= 5
    assert state["players"][flow.me]["victory_points"] >= 1
    assert [r["card"] for r in state["agenda"]["history"][-1]["riders"]] == [
        "trade_rider", "imp_rider"
    ]
    assert _agenda(flow)["riderChoice"] is None
    flow.post("/agenda/continue", {"player_id": speaker})
    assert flow.state()["agenda"]["step"] == "REVEAL"


def test_web_data_limit_kart_akcji_dla_panelu_dowodcy(registry: StaticDataRegistry) -> None:
    """Panel dowódcy czyta limit kart akcji z silnika (nie zgaduje „7”)."""
    flow = Flow(registry, "hacan")
    data = flow.client.get("/api/public/game/test/web-data").json()
    limits = {p["discordId"]: p["actionCardLimit"] for p in data["playerData"] if p.get("faction")}
    expected = registry.hand_limits().action_cards
    assert limits and set(limits.values()) == {expected}


def test_hack_election_przez_api_glosujacy_ostatni(registry: StaticDataRegistry) -> None:
    """Hack Election Ω przez API: karta zagrana z ręki, zagrywający na końcu kolejki w web-data."""
    flow = Flow(registry, "hacan")
    speaker = _to_agenda(flow, ["mutiny", "mutiny"], {flow.me: ["hack"]})
    flow.post("/agenda/reveal", {"player_id": speaker})
    body = flow.client.get("/action-card/playable", params={"player_id": flow.me}).json()
    row = next(r for r in body["cards"] if r["card_id"] == "hack")
    assert row["playable"], row
    flow.post("/action-card/play", {"player_id": flow.me, "card_id": "hack", "params": {}})
    flow.finish_hold()  # okno Sabotage: nikt nie anuluje, mija stały czas (54.11)
    agenda = _agenda(flow)
    assert agenda["voteOrder"][-1] == flow.me
    assert agenda["currentVoter"] != flow.me
    assert "hack" not in flow.state()["players"][flow.me]["private"]["action_cards"]


# ============================================================================ PAX (Absol) agendas


def _to_pax_agenda(flow: Flow, deck: list[str], objective: str) -> str:
    """Status → agenda (PAX deck) + the stage I objective Incentive Program will reveal."""
    speaker = _to_agenda(flow, deck, {})
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    state.objectives.stage1_deck = [objective]
    service.replace_state(state, label="test")
    return speaker


def _vote_for_me(flow: Flow) -> None:
    """The rival abstains and ``flow.me`` votes For with every home planet: For wins."""
    while flow.state()["agenda"]["step"] == "VOTE":
        agenda = flow.state()["agenda"]
        pending = [
            pid for pid in agenda["vote_order"]
            if pid not in agenda["votes"]
            and pid not in agenda["abstained"]
            and pid not in agenda["blocked"]
        ]
        if not pending:
            return
        if pending[0] == flow.me:
            # Only planets with influence can be exhausted to vote; arretze has 0.
            planets = [
                planet for planet in flow.planets(flow.home)
                if (flow.registry.planets[planet].influence or 0) > 0
            ]
            flow.post("/agenda/vote", {
                "player_id": flow.me, "outcome": "for", "planets": planets,
            })
        else:
            flow.post("/agenda/abstain", {"player_id": pending[0]})


def test_pax_incentive_program_offer_przez_api(pax_registry: StaticDataRegistry) -> None:
    """T-0130: the top voter answers score-or-draw over ``POST /offers/accept``.

    A legal top voter sees a mandatory two-way choice (score first, draw second), an unknown
    answer is rejected (422), and "draw" keeps the VP but deals the two action cards.
    """
    flow = Flow(pax_registry, "hacan", pax=True)
    speaker = _to_pax_agenda(flow, ["incentive", "mutiny"], "lead")
    flow.post("/agenda/reveal", {"player_id": speaker})
    _vote_for_me(flow)
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})

    offer = flow.offer("Incentive Program")
    assert offer["mandatory"]
    field = offer["inputs"][0]
    assert field["kind"] == "choice"
    assert [option["value"] for option in field["options"]] == ["score", "draw"]
    bad = flow.post("/offers/accept", {
        "actor_id": flow.me, "offer_id": offer["id"], "params": {"take": "bogus"},
    }, ok=False)
    assert bad.status_code == 422

    before = flow.state()["players"][flow.me]
    flow.accept("Incentive Program", {"take": "draw"})
    after = flow.state()["players"][flow.me]
    assert after["victory_points"] == before["victory_points"]
    assert len(after["private"]["action_cards"]) == len(before["private"]["action_cards"]) + 2


# ---------------------------------------------------- T-0126 heavy cards over the API


def _vote_against_me(flow: Flow) -> None:
    """The rival abstains and ``flow.me`` votes Against with every home planet: Against wins."""
    while flow.state()["agenda"]["step"] == "VOTE":
        agenda = flow.state()["agenda"]
        pending = [
            pid for pid in agenda["vote_order"]
            if pid not in agenda["votes"]
            and pid not in agenda["abstained"]
            and pid not in agenda["blocked"]
        ]
        if not pending:
            return
        if pending[0] == flow.me:
            planets = [
                planet for planet in flow.planets(flow.home)
                if (flow.registry.planets[planet].influence or 0) > 0
            ]
            flow.post("/agenda/vote", {
                "player_id": flow.me, "outcome": "against", "planets": planets,
            })
        else:
            flow.post("/agenda/abstain", {"player_id": pending[0]})


def _menu_voter(flow: Flow) -> str | None:
    for pid in (flow.me, flow.other):
        if flow.has_offer("Discretionary Spending", pid):
            return str(pid)
    return None


def _home_spacedock(flow: Flow, planet: str) -> None:
    def put(state: Json) -> None:
        units = state["systems"][flow.home].setdefault("planet_units", {})
        units.setdefault(planet, {}).setdefault(flow.me, {})["spacedock"] = 1
        state["systems"][flow.home].setdefault("planet_owners", {})[planet] = flow.me

    flow.edit(put)


def test_pax_discretionary_spending_menu_and_production_through_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The paid menu chain: research, then a real production window, then "done"; phase moves."""
    flow = Flow(pax_registry, "hacan", pax=True)
    speaker = _to_pax_agenda(flow, ["absol_spending", "mutiny"], "lead")
    planet = flow.planets(flow.home)[0]
    _home_spacedock(flow, planet)
    flow.edit(lambda s: s["players"][flow.me].__setitem__("trade_goods", 12))
    flow.post("/agenda/reveal", {"player_id": speaker})
    _vote_for_me(flow)
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})

    goods_before = flow.state()["players"][flow.me]["trade_goods"]
    for _ in range(8):
        voter = _menu_voter(flow)
        if not voter:
            break
        if voter != flow.me:
            flow.accept("Discretionary Spending", {"item": "done"}, pid=voter)
            continue
        offer = flow.offer("Discretionary Spending", flow.me)
        values = [option["value"] for option in offer["inputs"][0]["options"]]
        if "production" in values:
            flow.accept(
                "Discretionary Spending",
                {"item": "production", "production_position": flow.home},
                pid=flow.me,
            )
            view = flow.client.get("/tactical/production/view").json()
            assert view["active"], "the menu opened the real production window"
            flow.post("/tactical/production/skip-grant", {})
            continue
        flow.accept("Discretionary Spending", {"item": "done"}, pid=flow.me)

    assert flow.state()["players"][flow.me]["trade_goods"] == goods_before
    assert not flow.state().get("production_grant")
    flow.post("/agenda/continue", {"player_id": speaker})
    assert flow.state()["agenda"]["step"] in ("REVEAL", "COMPLETE")


def test_pax_magnifica_production_window_through_api(pax_registry: StaticDataRegistry) -> None:
    """Against: every player in vote order may open PRODUCTION, then the phase skips to Ready."""
    flow = Flow(pax_registry, "hacan", pax=True)
    speaker = _to_pax_agenda(flow, ["absol_pax", "mutiny"], "lead")
    planet = flow.planets(flow.home)[0]
    _home_spacedock(flow, planet)
    flow.post("/agenda/reveal", {"player_id": speaker})
    _vote_against_me(flow)
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})

    for _ in range(6):
        player = next(
            (pid for pid in (flow.me, flow.other)
             if flow.has_offer("Pax Magnifica: use PRODUCTION", pid)),
            "",
        )
        if not player:
            break
        if player == flow.me:
            flow.accept(
                "Pax Magnifica: use PRODUCTION", {"position": flow.home}, pid=player
            )
            assert flow.client.get("/tactical/production/view").json()["active"]
            flow.post("/tactical/production/skip-grant", {})
        else:
            flow.accept("Pax Magnifica: use PRODUCTION", {"position": "none"}, pid=player)
    flow.post("/agenda/continue", {"player_id": speaker})
    assert flow.state()["agenda"]["step"] == "COMPLETE"


def test_pax_covert_legislation_votes_on_the_hidden_agenda_through_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0191: the speaker draws a hidden agenda, the table votes on ITS outcomes, it resolves."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["covert", "conscription", "mutiny"], "lead")
        flow.post("/agenda/reveal", {"player_id": speaker})
        agenda = _agenda(flow)
        assert agenda["card"]["id"] == "covert"  # the revealed card is Covert Legislation
        assert agenda["covert"] is True
        assert agenda["kind"] == "for_against"  # the hidden card's outcomes are read aloud
        assert agenda["outcomes"] == ["for", "against"]
        assert "conscription" not in str(agenda)  # the hidden card stays unrevealed
        _vote_for_me(flow)
        if flow.state()["agenda"]["step"] == "COUNTED":
            flow.post("/agenda/confirm", {"player_id": speaker})
        state = flow.state()
        assert state["agenda"]["resolved_outcome"] == "for"
        assert state["decks"]["agenda_laws"]["conscription"] == "for"  # the HIDDEN card resolved
        assert "covert" in state["decks"]["agenda_discard"]
        flow.post("/agenda/continue", {"player_id": speaker})
        assert flow.state()["agenda"]["step"] == "REVEAL"  # no stall: the phase moves on
    finally:
        flow.close()


def test_pax_covert_hidden_emergency_session_through_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0191: the hidden Emergency Session is played as normal and the next card is hidden too."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(
            flow, ["covert", "absol_emergency1", "conscription", "mutiny"], "lead"
        )
        flow.post("/agenda/reveal", {"player_id": speaker})
        agenda = _agenda(flow)
        assert agenda["card"]["id"] == "covert"
        assert agenda["covert"] is True
        assert agenda["totalAgendas"] == 3  # the session grants one additional agenda
        placed = [
            effect for effect in flow.state()["active_effects"]
            if effect["key"] == "agenda:emergency_session"
        ]
        assert [effect["data"]["card"] for effect in placed] == ["absol_emergency1"]
        assert "conscription" not in str(agenda)  # the replacement card is hidden as well
    finally:
        flow.close()


def test_pax_homeland_defense_extra_pds_through_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The law places its PDS and immediately offers the additional PDS on the same planet."""
    flow = Flow(pax_registry, "hacan", pax=True)
    speaker = _to_pax_agenda(flow, ["defense_act", "mutiny"], "lead")
    planet = flow.planets(flow.home)[0]
    flow.post("/agenda/reveal", {"player_id": speaker})
    _vote_for_me(flow)
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})

    flow.accept("Homeland Defense Act: place a PDS", {"planet": planet})
    flow.accept("Homeland Defense Act: place an additional PDS", {})
    units = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]
    assert units["pds"] == 2


def test_pax_ceasefire_gift_through_api(pax_registry: StaticDataRegistry) -> None:
    """For: the giver reveals their own Ceasefire and picks the receiver over the API."""
    flow = Flow(pax_registry, "hacan", "sol", "letnev", pax=True)
    speaker = _to_pax_agenda(flow, ["absol_pax", "mutiny"], "lead")
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    hand = service.current_state().players[flow.me].private.promissory_notes
    note = next(note for note in hand if note.endswith("_cf"))
    flow.post("/agenda/reveal", {"player_id": speaker})
    _vote_for_me(flow)
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})

    # three players: the receiver is a real choice; answer every giver (the responder first,
    # then the remaining offers once the reaction window closes)
    window = flow.client.get("/api/public/game/test/web-data").json()[
        "gameState"
    ]["pendingWindow"]
    responder = window["currentResponderId"] if window else None
    order = ([responder] if responder else []) + [flow.me, flow.other, flow.third]
    for pid in order:
        if not flow.has_offer("Give a Ceasefire promissory note", pid):
            continue
        receiver = flow.other if pid == flow.me else flow.me
        flow.accept(
            "Give a Ceasefire promissory note", {"receiver": receiver}, pid=pid
        )
    assert note in flow.state()["players"][flow.other]["private"]["promissory_notes"]
    assert note not in flow.state()["players"][flow.me]["private"]["promissory_notes"]

