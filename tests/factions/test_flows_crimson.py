"""The Crimson Rebellion through the real API (RULES.md 62.28): what the player sees and uses.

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


def _breaches(flow: Flow, position: str) -> tuple[int, int]:
    """``(active, inactive)`` breaches of a system."""
    system = flow.state()["systems"][position]
    return system["breaches_active"], system["breaches_inactive"]


def _set_breaches(flow: Flow, position: str, active: int = 0, inactive: int = 0) -> None:
    def put(s: Json) -> None:
        s["systems"][position]["breaches_active"] = active
        s["systems"][position]["breaches_inactive"] = inactive

    flow.edit(put)


def _off_board_home(flow: Flow) -> str:
    systems = flow.state()["systems"]
    return str(next(p for p, s in systems.items() if s["system_id"] == "118"))


def _facts(flow: Flow) -> list[Json]:
    feed = flow.client.get("/history/activity").json()
    return [f for e in feed["entries"] for f in e["activity"]["facts"]]


def test_setup_the_sorrow_and_the_starting_breakthrough(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    state = flow.state()
    assert state["players"][flow.me]["breakthrough_unlocked"]
    assert _breaches(flow, state["players"][flow.me]["home_position"]) == (0, 1)
    # Another player's units in Ahk Creuxx are destroyed after any step.
    home = _off_board_home(flow)
    flow.space(home, flow.other, {"cruiser": 1})
    flow.activate(flow.plain_pair()[0])
    assert not flow.state()["systems"][home]["space_units"].get(flow.other)
    assert any(f["type"] == "sundered" and f["position"] == home for f in _facts(flow))


@covers("abilities:incursion")
def test_incursion_flip_and_removal(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    position, _ = flow.plain_pair()
    _set_breaches(flow, position, inactive=1)
    flow.activate(position)
    offer = flow.offer("Incursion")
    assert offer["inputs"][0]["kind"] == "choice"
    assert [o["value"] for o in offer["inputs"][0]["options"]] == ["inactive:0"]
    flow.accept("Incursion", {"breaches": "inactive:0"})
    assert _breaches(flow, position) == (1, 0)
    assert any(
        f["type"] == "breach_flipped" and f["value"] == "active" and f["position"] == position
        for f in _facts(flow)
    )
    tiles = flow.client.get(WEB_DATA).json()["tileUnitData"]
    tokens = [e["entityId"] for e in tiles[position]["space"]["neutral"]]
    assert "breachactive" in tokens


@covers("units:crimson_destroyer")
def test_exile_places_a_breach_after_a_combat(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    position, near = flow.plain_pair()
    flow.space(near, flow.me, {"destroyer": 1})  # adjacent: it cannot be lost in the combat
    flow.space_combat({"cruiser": 3}, {"destroyer": 1})
    flow.fight()
    flow.accept("Exile I")
    assert _breaches(flow, position) == (0, 1)


@covers("technologies:exile2", "leaders:crimsoncommander")
def test_exile_two_and_ahk_siever(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")

    def setup(p: Json) -> None:
        p["technologies"].append("exile2")
        p["leader_states"]["crimsoncommander"] = "unlocked"
        p["commodities"] = 1

    flow.player(setup)
    position, near = flow.plain_pair()
    flow.space(near, flow.me, {"destroyer": 1})
    flow.space_combat({"cruiser": 3}, {"destroyer": 1})
    flow.fight()
    siever = flow.offer("Ahk Siever")
    assert siever["mandatory"]
    assert {o["value"] for o in siever["inputs"][0]["options"]} == {"gain", "convert"}
    goods = flow.state()["players"][flow.me]["trade_goods"]
    flow.accept("Ahk Siever", {"pick": "convert"})
    assert flow.state()["players"][flow.me]["trade_goods"] == goods + 1
    flow.accept("Exile II", {"side": "active"})
    assert _breaches(flow, position) == (1, 0)


@covers("technologies:subatomic")
def test_splicer_opens_the_production_window(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    flow.player(lambda p: p["technologies"].append("subatomic"))
    flow.player(lambda p: p.__setitem__("trade_goods", 5))
    home = _off_board_home(flow)
    flow.space_combat({"cruiser": 3}, {"dreadnought": 3})
    flow.fight(stop=lambda: flow.has_offer("Subatomic Splicer"))
    flow.accept("Subatomic Splicer")
    grant = flow.state()["production_grant"]
    assert grant["position"] == home and "cruiser" in grant["type_limits"]
    # RULES.md 64.5: the note names the system, so the signature can find its tile.
    notes = [n for n in flow.state()["ability_notes"] if n["component"] == "technologies:subatomic"]
    assert notes and notes[-1]["position"] == home
    flow.post("/tactical/produce", {"faction": "crimson", "orders": [
        {"baseType": "cruiser", "count": 1},
    ]})
    state = flow.state()
    assert state["systems"][home]["space_units"][flow.me]["cruiser"] >= 1
    assert state["production_grant"] is None


@covers("leaders:crimsonagent")
def test_ahk_ravin_swap_is_the_chosen_players_decision(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    first, second = flow.plain_pair()
    flow.space(first, flow.other, {"cruiser": 1})
    flow.space(second, flow.other, {"destroyer": 1})
    assert flow.playable()["crimsonagent"]["playable"]
    flow.use("leader", "crimsonagent", {"player": flow.other})
    flow.pass_reactions()
    offer = flow.offer("Ahk Ravin", flow.other)
    assert offer["inputs"][0]["options"][0]["value"] == "none"  # they may decline
    flow.accept("Ahk Ravin", {"ship": f"{first}|cruiser"}, flow.other)
    flow.accept("second ship", {"ship": f"{second}|destroyer"}, flow.other)
    if flow.has_offer("transport units", flow.other):
        flow.accept("transport units", {"cargo": []}, flow.other)
    state = flow.state()
    assert state["systems"][first]["space_units"][flow.other] == {"destroyer": 1}
    assert state["systems"][second]["space_units"][flow.other] == {"cruiser": 1}
    assert state["players"][flow.me]["leader_states"]["crimsonagent"] == "exhausted"
    swap = next(f for f in _facts(flow) if f["type"] == "crimson_swap")
    assert {swap["value"], swap["detail"]} == {first, second}


@covers("leaders:crimsonhero")
def test_homesick_phantom_stores_and_returns_ships(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")

    def setup(p: Json) -> None:
        p["leader_states"]["crimsonhero"] = "unlocked"
        p["trade_goods"] = 10

    flow.player(setup)
    home = _off_board_home(flow)
    flow.activate(home)
    flow.to_step("PRODUCTION")
    flow.post("/tactical/produce", {"faction": "crimson", "orders": [
        {"baseType": "cruiser", "count": 1},
    ]})
    offer = flow.offer("Homesick Phantom")
    assert offer["inputs"][0]["key"] == "ships:cruiser"
    flow.accept("Homesick Phantom", {"ships:cruiser": 1})
    assert flow.state()["players"][flow.me]["hero_ships"] == {"cruiser": 1}
    players = flow.client.get(WEB_DATA).json()["playerData"]
    mine = next(p for p in players if p["faction"] == "crimson")
    assert mine["heroShips"] == {"cruiser": 1} and mine["breachTokensReinf"] == 6

    fight = Flow(registry, "crimson")
    fight.player(lambda p: p["leader_states"].__setitem__("crimsonhero", "unlocked"))
    fight.player(lambda p: p.__setitem__("hero_ships", {"cruiser": 1}))
    position = fight.space_combat({"destroyer": 1}, {"cruiser": 2})
    fight.accept("Fragment Reality")
    state = fight.state()
    assert state["systems"][position]["space_units"][fight.me] == {"destroyer": 1, "cruiser": 1}
    assert state["players"][fight.me]["leader_states"]["crimsonhero"] == "purged"
    assert any(
        f["type"] == "area" and f["detail"] == "crimson_fragment" for f in _facts(fight)
    )


@covers("promissory_notes:sever")
def test_sever_held_by_another_player(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    note = flow.give_note("sever", flow.other)
    position, _ = flow.plain_pair()
    flow.space(position, flow.other, {"cruiser": 1})
    flow.edit(active=flow.other)
    assert flow.notes_playable(flow.other)[note]["playable"]
    flow.play_note(flow.other, note, {"system": position})
    state = flow.state()
    assert state["systems"][position]["faction_tokens"]["space"] == {"severed": flow.me}
    assert note in state["players"][flow.other]["promissory_notes_in_play"]


@covers("units:crimson_mech")
def test_revenant_is_offered_in_the_commit_step(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    position, _ = flow.plain_pair()
    flow.set_tile(position, "20")  # Vefut II
    _set_breaches(flow, position, active=1)
    flow.activate(position)
    flow.decline_all()  # Incursion
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    assert f"{flow.me}:crimson_mech" in flow.available()
    flow.use("unit", "crimson_mech", {"planet": "vefutii"})
    state = flow.state()
    assert state["systems"][position]["planet_units"]["vefutii"][flow.me] == {"mech": 1}
    assert f"{flow.me}:crimson_mech" not in flow.available()


@covers("breakthroughs:crimsonbt")
def test_resonance_generator_places_an_active_breach(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    position, _ = flow.plain_pair()
    flow.space(position, flow.me, {"cruiser": 1})
    assert flow.playable()["crimsonbt"]["playable"]
    flow.use("breakthrough", "crimsonbt", {"place": position})
    assert _breaches(flow, position) == (1, 0)
    assert flow.state()["players"][flow.me]["breakthrough_exhausted"]
