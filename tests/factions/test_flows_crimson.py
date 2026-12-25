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
    # T-0926: three decisions, one swap, one note.
    assert [n["component"] for n in state["ability_notes"]].count("leaders:crimsonagent") == 1


@covers("leaders:crimsonagent")
def test_ahk_ravin_user_game_transport_by_api(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    tr = _off_board_home(flow)
    source, _ = flow.plain_pair()
    flow.set_tile(source, "33")  # Corneeq/Resculon
    flow.space(source, flow.me, {"carrier": 1, "destroyer": 1, "fighter": 2})
    flow.ground(source, "corneeq", flow.me, {"infantry": 1})
    flow.ground(source, "resculon", flow.me, {"infantry": 1})
    flow.space(tr, flow.me, {"destroyer": 1, "fighter": 1})
    flow.use("leader", "crimsonagent", {"player": flow.me})
    flow.pass_reactions()
    first = flow.offer("Ahk Ravin", flow.me)
    assert first["inputs"][0]["label"] == "First ship to swap"
    assert "Carrier I in Corneeq/Resculon" in [
        o["label"] for o in first["inputs"][0]["options"]
    ]
    flow.accept("Ahk Ravin", {"ship": f"{source}|carrier"}, flow.me)
    second = flow.offer("second ship", flow.me)
    assert second["inputs"][0]["label"] == "Swap it with"
    flow.accept("second ship", {"ship": f"{tr}|destroyer"}, flow.me)
    offer = flow.offer("transport units", flow.me)
    cargo = next(i for i in offer["inputs"] if i["key"] == "cargo")
    ship = cargo["cargo"]["ships"][0]
    assert (ship["name"], ship["destinationName"], ship["capacity"]) == (
        "Carrier I", "Ahk Creuxx - Rebellion", 4,
    )
    assert [(g["place"], g["name"], g["count"]) for g in ship["groups"]] == [
        ("Space area", "Fighter I", 2),
        ("Corneeq", "Infantry I", 1),
        ("Resculon", "Infantry I", 1),
    ]
    cargo_values = [
        f"{source}|space|fighter|{i}>{tr}" for i in range(2)
    ] + [
        f"{source}|corneeq|infantry|0>{tr}",
        f"{source}|resculon|infantry|0>{tr}",
    ]
    flow.accept("transport units", {"cargo": cargo_values}, flow.me)
    state = flow.state()
    assert state["systems"][tr]["space_units"][flow.me] == {
        "fighter": 3, "carrier": 1, "infantry": 2,
    }
    assert state["systems"][source]["space_units"][flow.me] == {"destroyer": 2}
    for planet in ("corneeq", "resculon"):
        assert flow.me not in state["systems"][source]["planet_units"].get(planet, {})


@covers("leaders:crimsonagent")
def test_ahk_ravin_transports_for_another_player_as_target(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson", other="letnev")
    first, second = flow.plain_pair()
    flow.space(first, flow.other, {"carrier": 1, "fighter": 2})
    flow.space(second, flow.other, {"carrier": 1, "fighter": 1})
    flow.use("leader", "crimsonagent", {"player": flow.other})
    flow.pass_reactions()
    flow.accept("Ahk Ravin", {"ship": f"{first}|carrier"}, flow.other)
    flow.accept("second ship", {"ship": f"{second}|carrier"}, flow.other)
    offer = flow.offer("transport units", flow.other)
    cargo = next(i for i in offer["inputs"] if i["key"] == "cargo")
    assert [s["position"] for s in cargo["cargo"]["ships"]] == [first, second]
    flow.accept("transport units", {"cargo": [
        f"{first}|space|fighter|0>{second}",
        f"{first}|space|fighter|1>{second}",
        f"{second}|space|fighter|0>{first}",
    ]}, flow.other)
    state = flow.state()
    assert state["systems"][first]["space_units"][flow.other] == {
        "carrier": 1, "fighter": 1,
    }
    assert state["systems"][second]["space_units"][flow.other] == {
        "carrier": 1, "fighter": 2,
    }
    assert flow.has_offer("transport units", flow.other) is False


@covers("leaders:crimsonagent")
def test_ahk_ravin_transport_refuses_too_many_units(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "crimson")
    tr = _off_board_home(flow)
    source, _ = flow.plain_pair()
    flow.space(source, flow.me, {"carrier": 1, "fighter": 5})
    flow.space(tr, flow.me, {"destroyer": 1})
    flow.use("leader", "crimsonagent", {"player": flow.me})
    flow.pass_reactions()
    flow.accept("Ahk Ravin", {"ship": f"{source}|carrier"}, flow.me)
    flow.accept("second ship", {"ship": f"{tr}|destroyer"}, flow.me)
    offer = flow.offer("transport units", flow.me)
    resp = flow.post("/offers/accept", {
        "actor_id": flow.me,
        "offer_id": offer["id"],
        "params": {"cargo": [f"{source}|space|fighter|{i}>{tr}" for i in range(5)]},
    }, ok=False)
    assert resp.status_code == 422, resp.text
    assert "cannot transport that many units" in resp.text
    state = flow.state()
    assert state["systems"][source]["space_units"][flow.me] == {"carrier": 1, "fighter": 5}
    assert state["systems"][tr]["space_units"][flow.me] == {"destroyer": 1}
    assert flow.has_offer("transport units", flow.me)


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
