"""The Ral Nel Consortium through the real API (RULES.md 62.29): what the player sees and uses.

Harness: ``flow_harness.Flow`` (new game, God-Mode situation, real endpoints).
"""

from __future__ import annotations

import pytest

from src.core import rules_hooks
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers

WEB_DATA = "/api/public/game/g/web-data"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


def _facts(flow: Flow) -> list[Json]:
    feed = flow.client.get("/history/activity").json()
    return [f for e in feed["entries"] for f in e["activity"]["facts"]]


def _space(flow: Flow, position: str, pid: str) -> dict[str, int]:
    return dict(flow.state()["systems"][position]["space_units"].get(pid) or {})


def _values(offer: Json, key: str) -> list[str]:
    return [o["value"] for i in offer["inputs"] if i["key"] == key for o in i["options"]]


@covers("abilities:survivalinstinct")
def test_survival_instinct_after_a_rival_activation(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    target, near = flow.plain_pair()
    flow.space(target, flow.me, {"carrier": 1})
    flow.space(near, flow.me, {"destroyer": 2})
    flow.edit(active=flow.other)
    flow.activate(target)
    flow.accept("Survival Instinct", {"moves": [
        f"{near}|destroyer|0>{target}", f"{near}|destroyer|1>{target}",
    ]})
    assert _space(flow, target, flow.me) == {"carrier": 1, "destroyer": 2}
    fact = next(f for f in _facts(flow) if f["type"] == "survival_instinct")
    assert (fact["value"], fact["detail"], fact["delta"]) == (target, near, 2)


@covers("abilities:miniaturization")
def test_miniaturization_transport_and_landing(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    target, near = flow.plain_pair()
    flow.set_tile(target, "20")  # Vefut II
    flow.ground(target, "vefutii", flow.me, {"infantry": 1})
    flow.space(near, flow.me, {"destroyer": 1, "pds": 1})
    flow.activate(target)
    flow.move(near, target, {"destroyer": 1}, cargo=[{"baseType": "pds", "count": 1}])
    assert _space(flow, target, flow.me) == {"destroyer": 1, "pds": 1}
    flow.post("/tactical/end")
    flow.accept("Miniaturization", {"structures": [f"{target}|space|pds|0>vefutii"]})
    state = flow.state()
    assert state["systems"][target]["planet_units"]["vefutii"][flow.me] == {
        "infantry": 1, "pds": 1,
    }
    assert any(f["type"] == "structures_landed" and f["value"] == "vefutii"
               for f in _facts(flow))


def test_nanomachines_component_action(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    flow.player(lambda p: p["technologies"].append("nanomachines"))
    planet = flow.planets(flow.home)[0]
    before = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me].get("pds", 0)
    flow.post("/tactical/component-action", {
        "player_id": flow.me, "component_id": "nanomachines",
        "params": {"mode": "pds", "planet": planet},
    })
    state = flow.state()
    assert state["systems"][flow.home]["planet_units"][planet][flow.me]["pds"] == before + 1
    assert "nanomachines" in state["players"][flow.me]["exhausted_technologies"]


@covers("leaders:ralnelagent")
def test_kan_kip_rel_draws_two_and_gives_one(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    hand = len(flow.state()["players"][flow.me]["private"]["action_cards"])
    assert flow.playable()["ralnelagent"]["playable"]
    flow.use("leader", "ralnelagent", {"player": "later"})
    offer = flow.offer("Kan Kip Rel")
    assert offer["mandatory"]
    card = _values(offer, "card")[0]
    flow.accept("Kan Kip Rel", {"card": card, "player": flow.other})
    state = flow.state()
    assert len(state["players"][flow.me]["private"]["action_cards"]) == hand + 1
    assert card in state["players"][flow.other]["private"]["action_cards"]
    assert state["players"][flow.me]["leader_states"]["ralnelagent"] == "exhausted"


def test_kan_kip_rel_requested_by_another_player(registry: StaticDataRegistry) -> None:
    """Cooperative agent (RULES.md 54.15): the rival asks to be the receiver; the Ral Nel agrees
    and still picks which of the two drawn cards to give."""
    flow = Flow(registry, "ralnel")
    flow.request_boost("Kan Kip Rel", flow.other)
    flow.accept("Kan Kip Rel", {"player": flow.other})
    offer = flow.offer("give 1 of the drawn cards")
    assert _values(offer, "player") == [flow.other]
    card = _values(offer, "card")[0]
    flow.accept("give 1 of the drawn cards", {"card": card, "player": flow.other})
    assert card in flow.state()["players"][flow.other]["private"]["action_cards"]
    assert flow.state()["players"][flow.me]["leader_states"]["ralnelagent"] == "exhausted"


def _to_announce(flow: Flow) -> None:
    flow.fight(stop=lambda: flow.battle().get("step") == "ANNOUNCE")


@covers("leaders:ralnelcommander")
def test_watchful_ojz_when_announcing_a_retreat(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    flow.player(lambda p: p["leader_states"].__setitem__("ralnelcommander", "unlocked"))
    position, near = flow.plain_pair()
    flow.space(near, flow.me, {"destroyer": 1})  # an eligible retreat system
    flow.space_combat({"cruiser": 2, "carrier": 1}, {"dreadnought": 3})
    _to_announce(flow)
    flow.post("/tactical/battle/announce-retreat", {"faction": flow.other, "announce": False},
              ok=False)
    flow.post("/tactical/battle/announce-retreat", {"faction": flow.me, "announce": True},
              ok=False)
    offer = flow.offer("Watchful Ojz")
    assert flow.battle()["step"] == "TRIGGERS"  # the combat waits for the "when" decision
    assert near in {str(v).split(">")[1] for v in _values(offer, "moves")}
    flow.accept("Watchful Ojz", {"moves": [
        f"{position}|cruiser|0>{near}", f"{position}|cruiser|1>{near}",
    ]})
    state = flow.state()
    assert _space(flow, near, flow.me) == {"destroyer": 1, "cruiser": 2}
    assert flow.me in state["systems"][near]["command_tokens"]
    assert flow.battle()["step"] == "ROLL"


def test_ojz_unlocks_for_the_last_player_to_pass(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    flow.player(lambda p: p.__setitem__("passed", True), flow.other)
    flow.player(lambda p: p.__setitem__("exhausted_strategy_cards", list(p["strategy_cards"])))
    flow.post("/turn/pass", {"player_id": flow.me})
    assert flow.state()["players"][flow.me]["leader_states"]["ralnelcommander"] == "unlocked"


@covers("leaders:ralnelhero")
def test_signal_intrusion_after_the_last_pass(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    flow.player(lambda p: p["leader_states"].__setitem__("ralnelhero", "unlocked"))
    flow.player(lambda p: p.__setitem__("passed", True), flow.other)
    flow.player(lambda p: p.__setitem__("exhausted_strategy_cards", list(p["strategy_cards"])))
    flow.post("/turn/pass", {"player_id": flow.me})
    flow.accept("Director Nel", {"pools": ["tactical", "fleet"]})
    state = flow.state()
    assert not state["players"][flow.me]["passed"]
    assert state["players"][flow.me]["leader_states"]["ralnelhero"] == "purged"
    flow.end_turn()
    assert flow.state()["active_player_id"] == flow.me
    assert any(f["type"] == "area" and f["detail"] == "ralnel_signal" for f in _facts(flow))


@covers("units:ralnel_flagship")
def test_last_dispatch_when_the_flagship_retreats(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    position, near = flow.plain_pair()
    flow.space(near, flow.me, {"destroyer": 1})
    flow.space_combat({"flagship": 1}, {"cruiser": 1, "dreadnought": 2})
    _to_announce(flow)
    flow.post("/tactical/battle/announce-retreat", {"faction": flow.other, "announce": False},
              ok=False)
    flow.post("/tactical/battle/announce-retreat", {"faction": flow.me, "announce": True},
              ok=False)
    flow.fight(stop=lambda: flow.battle().get("step") == "RETREAT")
    if flow.battle().get("step") != "RETREAT":
        pytest.skip("The flagship did not survive the round with this seed.")
    flow.post("/tactical/battle/retreat", {"faction": flow.me, "destination": near})
    offer = flow.offer("Last Dispatch")
    assert _values(offer, "ship") == [f"{flow.other}|cruiser"]
    flow.accept("Last Dispatch", {"ship": f"{flow.other}|cruiser"})
    assert any(f["type"] == "last_dispatch" for f in _facts(flow))


@covers("units:ralnel_mech")
def test_alarum_at_the_end_of_a_ground_combat_round(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    near = flow.neighbor_of(flow.home)
    flow.set_tile(near, "20")
    flow.ground(near, "vefutii", flow.me, {"infantry": 2})
    target = flow.invade_own_home(attackers=2, defenders=4)
    flow.edit(lambda s: s["systems"][flow.home]["space_units"][flow.me].__setitem__("mech", 1))
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": target, "baseType": "infantry", "count": 2},
        {"planet": target, "baseType": "mech", "count": 1},
    ]})
    for _ in range(4):
        if flow.state()["invasion"]["phase"] == "GROUND_COMBAT":
            break
        flow.post("/tactical/invasion/next")
    flow.post("/tactical/battle/start", {"planet": target})
    flow.fight(stop=lambda: flow.has_offer("Alarum"))
    offer = flow.offer("Alarum")
    picks = [v for v in _values(offer, "forces") if v.startswith(f"{near}|vefutii|infantry")]
    flow.accept("Alarum", {"forces": picks[:2]})
    units = flow.state()["systems"][flow.home]["planet_units"][target][flow.me]
    assert units.get("infantry", 0) >= 2 and units.get("mech", 0) == 1


@covers("promissory_notes:nanolink")
def test_nano_link_permit_held_by_another_player(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")
    note = flow.give_note("nanolink", flow.other)
    target, near = flow.plain_pair()
    flow.set_tile(target, "20")  # Vefut II
    flow.set_tile(near, "26")  # Lodor
    flow.ground(target, "vefutii", flow.other, {"infantry": 1})
    flow.ground(near, "lodor", flow.other, {"pds": 1})
    flow.edit(active=flow.other)
    flow.activate(target)
    assert flow.notes_playable(flow.other)[note]["playable"]
    flow.play_note(flow.other, note, {"structures": [f"{near}|lodor|pds|0>vefutii"]})
    state = flow.state()
    assert state["systems"][target]["planet_units"]["vefutii"][flow.other] == {
        "infantry": 1, "pds": 1,
    }
    assert note in state["players"][flow.me]["private"]["promissory_notes"]  # returned


@covers("breakthroughs:ralnelbt")
def test_data_skimmer_take_one_when_passing(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "ralnel")

    def setup(p: Json) -> None:
        p["breakthrough_unlocked"] = True
        p["skimmed_action_cards"] = ["abs", "blitz"]
        p["exhausted_strategy_cards"] = list(p["strategy_cards"])

    flow.player(setup)
    players = flow.client.get(WEB_DATA).json()["playerData"]
    mine = next(p for p in players if p["faction"] == "ralnel")
    assert mine["skimmedActionCards"] == ["abs", "blitz"]
    flow.post("/turn/pass", {"player_id": flow.me})
    offer = flow.offer("Data Skimmer")
    assert offer["mandatory"] and _values(offer, "card") == ["abs", "blitz"]
    flow.accept("Data Skimmer", {"card": "blitz"})
    state = flow.state()
    assert "blitz" in state["players"][flow.me]["private"]["action_cards"]
    assert state["players"][flow.me]["skimmed_action_cards"] == []
    assert "abs" in state["decks"]["action_card_discard"]
