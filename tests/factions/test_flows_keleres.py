"""The Council Keleres - scenarios through the real API (availability, RULES.md 62.25)."""

from __future__ import annotations

from typing import Any

import pytest

from src.core import economy, spend_scope
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _me(flow: Flow, pid: str | None = None) -> Json:
    return flow.state()["players"][pid or flow.me]  # type: ignore[no-any-return]


def _service(flow: Flow) -> Any:
    return flow.client.app.state.ctx.service  # type: ignore[attr-defined]


def _patch_state(flow: Flow, fn: Any) -> None:
    """Edits fields God-Mode does not expose (decks, laws) directly on the server state."""
    service = _service(flow)
    state = service.current_state().clone()
    fn(state)
    service.replace_state(state, label="test")


def _effects(flow: Flow) -> list[str]:
    return [e["key"] for e in flow.state()["active_effects"]]


# =============================================================================== abilities


@covers("abilities:the_tribuni")
def test_tribunii_wybor_technologii_po_innych(registry: StaticDataRegistry) -> None:
    """Three players: the Keleres picks 2 of the other players' non-faction technologies."""
    flow = Flow(registry, "keleresa", other="sol", third="letnev")
    offer = flow.offer("The Tribunii")
    assert offer["mandatory"]
    field = offer["inputs"][0]
    assert field["min"] == field["max"] == 2
    picks = [o["value"] for o in field["options"]][:2]
    flow.accept("The Tribunii", {"technologies": picks})
    assert set(picks) <= set(_me(flow)["technologies"])


@covers("abilities:laws_order")
def test_laws_order_na_poczatku_tury_rywala(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "keleresx")
    _patch_state(flow, lambda s: s.decks.agenda_laws.update({"regulations": "for"}))
    flow.player(lambda p: p.update(commodities=1))
    flow.other_turn()  # the rival's turn starts - "At the start of any player's turn"
    offer = flow.offer("Law's Order")
    assert offer["inputs"][0]["auto"] == "commodity"
    flow.accept("Law's Order", {"pay": "commodity"})
    assert "abilities:laws_order" in _effects(flow)
    assert _me(flow)["commodities"] == 0
    flow.pass_and_end(flow.other)  # the turn ends: the laws are back
    assert "abilities:laws_order" not in _effects(flow)


# ============================================================================= technologies


def test_executive_order_glosowanie_w_fazie_akcji(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "keleresm")
    flow.player(lambda p: p["technologies"].append("executiveorder"))

    def deck(s: Any) -> None:
        s.decks.agenda_deck = ["regulations", "mutiny"]
        s.decks.agenda_deck_seeded = True

    _patch_state(flow, deck)
    flow.post("/tactical/component-action", {
        "player_id": flow.me, "component_id": "executiveorder", "params": {"card": "bottom"},
    })
    state = flow.state()
    assert state["phase"] == "ACTION"
    assert state["agenda"]["agenda_id"] == "mutiny"  # the bottom card
    assert state["agenda"]["executive"] == flow.me
    assert "executiveorder" in _me(flow)["exhausted_technologies"]
    order = state["agenda"]["vote_order"]
    assert order[-1] == flow.me  # "as if you were the speaker"
    for pid in order:
        assert flow.state()["active_player_id"] == flow.me  # still the Keleres' turn
        if pid == flow.me:
            flow.player(lambda p: p.update(trade_goods=3))
            flow.post("/agenda/vote", {"player_id": pid, "outcome": "for", "planets": [],
                                       "trade_goods": 2})
        else:
            flow.post("/agenda/abstain", {"player_id": pid})
    assert flow.state()["agenda"]["step"] == "COUNTED"  # always paused (user decision)
    flow.post("/agenda/confirm", {"player_id": flow.me})
    state = flow.state()
    assert state["agenda"]["step"] == "RESOLVED"
    assert _me(flow)["trade_goods"] == 1
    flow.post("/agenda/continue", {"player_id": flow.me})
    state = flow.state()
    assert state["agenda"] is None and state["phase"] == "ACTION"
    assert state["active_player_id"] == flow.me


@covers("technologies:asn")
def test_asn_druga_produkcja_w_innym_systemie(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "keleresa")
    flow.player(lambda p: p["technologies"].append("asn"))
    flow.edit(lambda s: s["players"][flow.me].update(trade_goods=10))
    second = flow.neighbor_of(flow.home)
    flow.set_tile(second, "19")
    flow.ground(second, "wellon", flow.me, {"spacedock": 1})
    flow.activate(flow.home)
    flow.to_step("PRODUCTION")
    flow.post("/tactical/produce", {"faction": flow.me, "orders": [
        {"baseType": "fighter", "count": 1, "zone": "space"},
    ]})
    offer = flow.offer("Agency Supply Network")
    values = [o["value"] for o in offer["inputs"][0]["options"]]
    unit = f"{second}|wellon|spacedock"
    assert unit in values and not any(v.startswith(f"{flow.home}|") for v in values)
    flow.accept("Agency Supply Network", {"unit": unit})
    grant = flow.state()["production_grant"]
    assert grant["position"] == second and grant["standalone"]
    used = flow.state()["production_used"]
    flow.post("/tactical/produce", {"faction": flow.me, "orders": [
        {"baseType": "infantry", "count": 1, "zone": "wellon"},
    ]})
    units = flow.state()["systems"][second]["planet_units"]["wellon"][flow.me]
    assert used == 0 and units["infantry"] == 1
    assert not flow.has_offer("Agency Supply Network")  # once per action
    flow.post("/tactical/production/skip-grant", {})
    state = flow.state()
    assert state["production_grant"] is None and state["production_used"] == 1


# ================================================================================= leaders


def _produce(flow: Flow, pid: str, home: str, opt_in: bool, ok: bool = True) -> Any:
    """``pid`` builds 2 infantry (cost 1) and pays with 1 trade good."""
    return flow.post("/tactical/produce", {
        "faction": pid,
        "orders": [{"baseType": "infantry", "count": 2, "zone": flow.planets(home)[0]}],
        "spend": {"planets": [], "tradeGoods": 1, "commoditiesAsTradeGoods": opt_in},
    }, ok=ok)


@covers("leaders:keleresagent")
def test_xander_w_platnosci_za_produkcje(registry: StaticDataRegistry) -> None:
    """The Keleres player opts in inside the PRODUCTION payment itself."""
    flow = Flow(registry, "keleresa")
    flow.player(lambda p: p.update(trade_goods=0, commodities=2))
    flow.ground(flow.home, flow.planets(flow.home)[0], flow.me, {"spacedock": 1})
    flow.activate(flow.home)
    flow.to_step("PRODUCTION")
    _produce(flow, flow.me, flow.home, opt_in=False, ok=False)
    assert _me(flow)["commodities"] == 2
    assert _me(flow)["leader_states"].get("keleresagent") != "exhausted"
    _produce(flow, flow.me, flow.home, opt_in=True)
    assert _me(flow)["commodities"] == 1
    assert _me(flow)["leader_states"]["keleresagent"] == "exhausted"
    assert "leaders:keleresagent:commodities" not in _effects(flow)
    _produce(flow, flow.me, flow.home, opt_in=True, ok=False)  # a single instance


def test_xander_na_prosbe_innego_gracza(registry: StaticDataRegistry) -> None:
    """Boost button -> the Keleres agrees -> the requester's own payment exhausts Xander."""
    flow = Flow(registry, "keleresa")
    flow.player(lambda p: p.update(trade_goods=0, commodities=2), flow.other)
    flow.request_boost("Xander", flow.other)
    flow.accept("Xander", {"target": flow.other})
    assert "leaders:keleresagent:commodities" in _effects(flow)  # approved, nothing exhausted
    assert _me(flow)["leader_states"].get("keleresagent") != "exhausted"
    _patch_state(flow, lambda s: _spend(s, flow.other))
    assert _me(flow, flow.other)["commodities"] == 1
    assert _me(flow)["leader_states"]["keleresagent"] == "exhausted"
    assert "leaders:keleresagent:commodities" not in _effects(flow)


def _spend(state: Any, pid: str) -> None:
    with spend_scope.commodities_as_trade_goods(pid):
        economy.spend_as_trade_goods(state, pid, 1)


@covers("leaders:kelerescommander", "leaders:keleresheroharka")
def test_harka_i_suffi_an_dodatkowa_akcja(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "keleresm")
    flow.player(lambda p: p["leader_states"].update(
        keleresheroharka="unlocked", kelerescommander="unlocked"))
    hand = len(_me(flow)["private"]["action_cards"])
    assert flow.playable()["keleresheroharka"]["playable"]
    flow.use("leader", "keleresheroharka")
    assert len(_me(flow)["private"]["action_cards"]) == hand + 3
    assert _me(flow)["leader_states"]["keleresheroharka"] == "purged"
    flow.accept("Suffi An")  # "After you perform a component action"
    assert "leaders:kelerescommander:actions" in _effects(flow)
    flow.post("/tactical/activate", {"position": flow.plain_pair()[0]})  # the second action


@covers("leaders:keleresherokuuasi")
def test_overwing_zeta_w_walce_przy_wlasnej_planecie(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "keleresa")
    flow.player(lambda p: p["leader_states"].update(keleresherokuuasi="unlocked"))
    flow.space(flow.home, flow.me, {"carrier": 1})
    flow.space(flow.home, flow.other, {"destroyer": 1})
    flow.activate(flow.home)
    flow.to_step("SPACE_COMBAT")
    flow.start_space_combat()
    flow.fight(stop=lambda: flow.has_offer("Overwing Zeta"))
    flow.accept("Overwing Zeta", {"cruiser": 1, "destroyer": 1})
    space = flow.state()["systems"][flow.home]["space_units"][flow.me]
    assert space.get("flagship") == 1 and space.get("cruiser", 0) >= 1
    assert _me(flow)["leader_states"]["keleresherokuuasi"] == "purged"


def _to_agenda(flow: Flow, cards: list[str]) -> None:
    flow.post("/god-mode/patch", {"custodians_removed": True})
    flow.to_status()
    flow.finish_status()

    def deck(s: Any) -> None:
        s.decks.agenda_deck = list(cards)
        s.decks.agenda_deck_seeded = True

    _patch_state(flow, deck)
    assert flow.state()["phase"] == "AGENDA"


def _ready_planets(flow: Flow, pid: str) -> list[str]:
    player = _me(flow, pid)
    return [p for p in player["controlled_planets"] if p not in player["exhausted_planets"]
            and (flow.registry.planets[p].influence or 0) > 0]


def _settle(flow: Flow, outcome: str) -> None:
    """Tie (no votes) -> the speaker decides; a held count -> the speaker confirms."""
    speaker = flow.state()["speaker_id"]
    if flow.state()["agenda"]["step"] == "TIEBREAK":
        flow.post("/agenda/decide", {"player_id": speaker, "outcome": outcome})
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})


@covers("leaders:keleresheroodlynn")
def test_operation_archon_przez_api(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "keleresx")
    flow.player(lambda p: p["leader_states"].update(keleresheroodlynn="unlocked"))
    _to_agenda(flow, ["regulations"])
    speaker = flow.state()["speaker_id"]
    flow.post("/agenda/reveal", {"player_id": speaker})
    flow.accept("Operation Archon", {"votes": 4, "outcome": "for"})
    assert _me(flow)["leader_states"]["keleresheroodlynn"] == "purged"
    tg = _me(flow)["trade_goods"]
    for pid in flow.state()["agenda"]["vote_order"]:
        flow.post("/agenda/abstain", {"player_id": pid})
    _settle(flow, "for")
    assert _me(flow)["trade_goods"] == tg + 2  # both players abstained
    flow.accept("Operation Archon: command tokens", {"pools": ["tactical", "fleet"]})


@covers("leaders:keleresheroodlynn")
def test_operation_archon_bez_glosow_przez_api(registry: StaticDataRegistry) -> None:
    """Representative Government (user decision 2026-12-03): only the prediction is asked."""
    flow = Flow(registry, "keleresx")
    flow.player(lambda p: p["leader_states"].update(keleresheroodlynn="unlocked"))
    _to_agenda(flow, ["regulations"])
    _patch_state(flow, lambda s: s.decks.agenda_laws.update({"rep_govt": "for"}))
    speaker = flow.state()["speaker_id"]
    flow.post("/agenda/reveal", {"player_id": speaker})
    offer = flow.offer("Operation Archon")
    assert not [field for field in offer["inputs"] if field["key"] == "votes"]
    # A stale client still sending votes resolves with 0 additional votes.
    flow.accept("Operation Archon", {"votes": 3, "outcome": "for"})
    assert _me(flow)["leader_states"]["keleresheroodlynn"] == "purged"
    tg = _me(flow)["trade_goods"]
    for pid in flow.state()["agenda"]["vote_order"]:
        flow.post("/agenda/abstain", {"player_id": pid})
    _settle(flow, "for")
    assert _me(flow)["trade_goods"] == tg + 2  # both players abstained - per player, not per vote
    flow.accept("Operation Archon: command tokens", {"pools": ["tactical", "fleet"]})


# ======================================================================= promissory notes


@covers("promissory_notes:ridera", "promissory_notes:riderm", "promissory_notes:riderx")
@pytest.mark.parametrize("variant", ["keleresa", "keleresm", "keleresx"])
def test_keleres_rider_przez_api(registry: StaticDataRegistry, variant: str) -> None:
    flow = Flow(registry, variant)
    note = {"keleresa": "ridera", "keleresm": "riderm", "keleresx": "riderx"}[variant]
    flow.give_note(note, flow.other)
    _to_agenda(flow, ["regulations"])
    flow.post("/agenda/reveal", {"player_id": flow.state()["speaker_id"]})
    assert flow.notes_playable(flow.other)[note]["playable"]
    flow.play_note(flow.other, note, {"outcome": "for"})
    # T-0353: the rider queues in the agenda-reveal pause (54.17) - it resolves (and blocks
    # the voter) only once the pause elapses.
    flow.pass_reactions()
    agenda = flow.state()["agenda"]
    assert flow.other in agenda["blocked"]
    assert note in _me(flow, flow.other)["promissory_notes_in_play"]
    tg = _me(flow, flow.other)["trade_goods"]
    flow.post("/agenda/vote", {"player_id": flow.me, "outcome": "for",
                               "planets": _ready_planets(flow, flow.me)[:1]})
    _settle(flow, "for")
    assert _me(flow, flow.other)["trade_goods"] == tg + 2
    assert note in _me(flow)["private"]["promissory_notes"]  # back with the Keleres


# ============================================================================ faction units


@covers("units:keleres_flagship")
def test_artemiris_aktywacja_za_2_wplywu(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "keleresa")
    position, _ = flow.plain_pair()
    flow.space(position, flow.me, {"flagship": 1})
    flow.edit(active=flow.other)
    flow.player(lambda p: p.update(trade_goods=0), flow.other)
    flow.post("/tactical/activate", {"position": position})
    offer = flow.offer("Artemiris", flow.other)
    assert offer["mandatory"]
    blocked = flow.post("/tactical/step/next", ok=False)
    assert blocked.status_code == 422 and "pay first" in blocked.text.lower()
    planets = [o["value"] for o in offer["inputs"][0]["options"]]
    flow.accept("Artemiris", {"planets": planets, "trade_goods": 0}, pid=flow.other)
    assert set(planets) <= set(_me(flow, flow.other)["exhausted_planets"])
    # RULES.md 64.5: the note names the system, so the signature can find its tile.
    notes = [n for n in flow.state()["ability_notes"] if n["component"] == "units:keleres_flagship"]
    assert notes and notes[-1]["position"] == position


@covers("units:keleres_mech")
def test_omniopiares_zaangazowanie_za_wplyw(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "keleresa", other="sol")
    target, source = flow.planets(flow.home)[0], flow.planets(flow.home)[1]

    def setup(s: Json) -> None:
        system = s["systems"][flow.home]
        system["planet_units"] = {target: {flow.me: {"mech": 1}},
                                  source: {flow.other: {"infantry": 1}}}
        system["planet_owners"] = {target: flow.me, source: flow.other}
        system["space_units"] = {flow.other: {"carrier": 1, "infantry": 2}}
        s["players"][flow.other]["trade_goods"] = 3

    flow.edit(setup, active=flow.other)
    flow.post("/tactical/activate", {"position": flow.home})
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": target, "baseType": "infantry", "count": 2},
    ]})
    offer = flow.offer("Omniopiares", flow.other)
    assert offer["mandatory"]
    flow.accept("Omniopiares", {"planets": [], "trade_goods": 1}, pid=flow.other)
    assert _me(flow, flow.other)["trade_goods"] == 2
