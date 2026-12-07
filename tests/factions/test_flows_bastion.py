"""The Last Bastion through the real API (RULES.md 62.27): what the player sees and uses.

Harness: ``flow_harness.Flow`` (new game, God-Mode situation, real endpoints).
"""

from __future__ import annotations

import pytest

from src.core import rules_hooks
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


def _galvanized(flow: Flow, position: str, zone: str, pid: str, base_type: str) -> int:
    system = flow.state()["systems"][position]
    raw = system.get("galvanized_units", {}).get(zone, {}).get(pid, {}).get(base_type, 0)
    return int(raw)


def _set_galvanized(flow: Flow, position: str, zone: str, pid: str, base_type: str,
                    count: int) -> None:
    def put(s: Json) -> None:
        system = s["systems"][position]
        system.setdefault("galvanized_units", {}).setdefault(zone, {}).setdefault(pid, {})[
            base_type
        ] = count

    flow.edit(put)


@covers("abilities:liberate")
def test_liberate_readies_the_conquered_planet(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "bastion")
    target = flow.ground_combat(attackers=3, defenders=1)
    flow.fight()
    flow.decline_all()  # Phoenix Standard / Dame Briar at the end of the combat
    flow.post("/tactical/battle/close")
    for _ in range(4):
        invasion = flow.state()["invasion"]
        if invasion is None or invasion["phase"] == "DONE":
            break
        flow.post("/tactical/invasion/next")
    state = flow.state()
    assert state["systems"][flow.home]["planet_owners"][target] == flow.me
    # Ordinian: 0 resources - the infantry there are enough, the gained card is readied.
    assert target not in state["players"][flow.me]["exhausted_planets"]
    feed = flow.client.get("/history/activity").json()
    assert any(
        f.get("value") == "abilities:liberate"
        for e in feed.get("entries", []) for f in e["activity"]["facts"]
    )
    # RULES.md 64.5: the note names the system, so the signature can find its tile.
    notes = [n for n in flow.state()["ability_notes"] if n["component"] == "abilities:liberate"]
    assert notes and notes[-1]["position"] == flow.home
    assert notes[-1]["units"] == {}  # readied only, nothing placed (RULES.md 64.5)


@covers("abilities:phoenixstandard")
def test_phoenix_standard_after_a_combat(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "bastion")
    position = flow.space_combat({"cruiser": 3}, {"destroyer": 1})
    flow.fight()
    offer = flow.offer("Phoenix Standard")
    values = [o["value"] for o in offer["inputs"][0]["options"]]
    assert values == [f"{position}|space|cruiser"]
    flow.accept("Phoenix Standard", {"unit": values[0]})
    assert _galvanized(flow, position, "space", flow.me, "cruiser") == 1
    unit = next(u for u in flow.battle()["attacker"]["units"] if u["baseType"] == "cruiser")
    assert unit is not None


@covers("leaders:bastionagent")
def test_dame_briar_when_a_bastion_ship_is_destroyed(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "bastion")
    position = flow.space_combat({"cruiser": 3}, {"dreadnought": 2})
    flow.fight(stop=lambda: flow.has_offer("Dame Briar"))
    offer = flow.offer("Dame Briar")
    value = offer["inputs"][0]["options"][0]["value"]
    flow.accept("Dame Briar", {"unit": value})
    _where, zone, base_type = value.split("|")
    assert _galvanized(flow, position, zone, flow.me, base_type) == 1
    assert flow.state()["players"][flow.me]["leader_states"]["bastionagent"] == "exhausted"


@covers("leaders:bastionhero")
def test_apollo_when_a_galvanized_ship_is_destroyed(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "bastion")
    flow.player(lambda p: p["leader_states"].__setitem__("bastionhero", "unlocked"))
    position, _ = flow.plain_pair()
    _set_galvanized(flow, position, "space", flow.me, "cruiser", 2)
    flow.space_combat({"cruiser": 2}, {"dreadnought": 3})
    flow.fight(stop=lambda: flow.has_offer("Apollo"))
    flow.accept("Apollo")
    state = flow.state()
    assert state["players"][flow.me]["leader_states"]["bastionhero"] == "purged"
    assert state["table_roll"] is not None and state["table_roll"]["hitsOn"] == 7


@covers("units:bastion_mech")
def test_valiance_galvanizes_infantry(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "bastion")
    target, source = flow.planets(flow.home)[0], flow.planets(flow.home)[1]

    def setup(s: Json) -> None:
        system = s["systems"][flow.home]
        system["planet_units"] = {
            source: {flow.me: {"infantry": 3}},
            target: {flow.other: {"infantry": 6}},
        }
        system["planet_owners"] = {source: flow.me, target: flow.other}
        system["space_units"] = {flow.me: {"carrier": 1, "mech": 1}}
        system["damaged_units"] = {"space": {flow.me: {"mech": 1}}}
        system["galvanized_units"] = {"space": {flow.me: {"mech": 1}}}

    flow.edit(setup)
    flow.activate(flow.home)
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": target, "baseType": "mech", "count": 1},
    ]})
    for _ in range(4):
        if flow.state()["invasion"]["phase"] == "GROUND_COMBAT":
            break
        flow.post("/tactical/invasion/next")
    flow.post("/tactical/battle/start", {"planet": target})
    flow.fight(stop=lambda: flow.has_offer("A3 Valiance"))
    offer = flow.offer("A3 Valiance")
    assert {i["key"] for i in offer["inputs"]} == {f"infantry:{source}"}
    flow.accept("A3 Valiance", {f"infantry:{source}": 3})
    assert _galvanized(flow, flow.home, source, flow.me, "infantry") == 3


@covers("technologies:proxima")
def test_proxima_at_the_start_of_a_ground_combat_round(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "bastion")
    flow.player(lambda p: p["technologies"].append("proxima"))
    flow.ground_combat(attackers=3, defenders=3)
    flow.accept("Proxima Targeting VI")
    combat = flow.state()["active_combat"]
    labels = [e.get("label") for e in combat["log"]]
    assert "Proxima Targeting VI" in labels and "Proxima Targeting VI (own forces)" in labels
    # The battle view carries the roll's target and cancelled hits (T-0156).
    log = [e for e in flow.battle()["log"]
           if str(e.get("label", "")).startswith("Proxima Targeting VI")]
    assert [e["target"] for e in log] == ["enemy", "own"]
    assert all("cancelled" in e for e in log)
    assert log[1]["cancelled"] is None  # no galvanized unit on the planet cancels


@covers("promissory_notes:raisethestandard")
def test_raise_the_standard_held_by_another_player(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "bastion")
    note = flow.give_note("raisethestandard", flow.other)
    position = flow.space_combat({"destroyer": 1}, {"dreadnought": 2})
    flow.fight()
    assert flow.battle()["step"] == "DONE"
    row = flow.notes_playable(flow.other)[note]
    assert row["playable"], row.get("reason")
    flow.play_note(flow.other, note, {"unit": f"{position}|space|dreadnought"})
    state = flow.state()
    assert _galvanized(flow, position, "space", flow.other, "dreadnought") == 1
    assert "raisethestandard" in state["players"][flow.me]["private"]["promissory_notes"]


@covers("breakthroughs:bastionbt")
def test_the_icon_places_produced_ships_in_another_system(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "bastion")
    rally, _ = flow.plain_pair()

    def setup(s: Json) -> None:
        s["players"][flow.me]["breakthrough_unlocked"] = True
        s["systems"][rally]["space_units"][flow.me] = {"carrier": 1, "infantry": 1}
        s["systems"][rally]["command_tokens"] = [flow.me]

    flow.edit(setup)
    flow.activate(flow.home)
    flow.to_step("PRODUCTION")
    flow.post("/tactical/produce", {"faction": "bastion", "orders": [
        {"baseType": "cruiser", "count": 1},
    ]})
    offer = flow.offer("The Icon")
    assert [o["value"] for o in offer["inputs"][0]["options"]] == [rally]
    before = flow.state()["systems"][flow.home]["space_units"][flow.me].get("cruiser", 0)
    flow.accept("The Icon", {"system": rally})
    state = flow.state()
    assert state["systems"][rally]["space_units"][flow.me]["cruiser"] == 1
    assert state["systems"][flow.home]["space_units"][flow.me].get("cruiser", 0) == before - 1
    assert state["players"][flow.me]["breakthrough_exhausted"]


def test_the_owner_chooses_galvanized_ships_through_the_api(registry: StaticDataRegistry) -> None:
    """Route preview, move and fleet pool removal: the request names the galvanized ships."""
    flow = Flow(registry, "bastion")
    source, target = flow.plain_pair()
    flow.space(source, flow.me, {"cruiser": 3})
    _set_galvanized(flow, source, "space", flow.me, "cruiser", 1)
    flow.activate(target)
    preview = flow.client.get("/tactical/move-route", params={
        "faction": "bastion", "from_position": source}).json()
    cruiser = next(s for s in preview["ships"] if s["baseType"] == "cruiser")
    assert (cruiser["count"], cruiser["galvanized"]) == (3, 1)

    def move(galvanized: int, ok: bool = True) -> int:
        return int(flow.post("/tactical/move", {
            "faction": "bastion", "fromPosition": source, "route": [source, target],
            "ships": [{"baseType": "cruiser", "count": 2, "galvanized": galvanized}],
        }, ok=ok).status_code)

    assert move(2, ok=False) == 422  # only one of them is galvanized
    move(0)
    assert _galvanized(flow, source, "space", flow.me, "cruiser") == 1  # it stayed
    assert _galvanized(flow, target, "space", flow.me, "cruiser") == 0

    flow = Flow(registry, "bastion")
    position, _ = flow.plain_pair()
    flow.space(position, flow.me, {"cruiser": 4})
    _set_galvanized(flow, position, "space", flow.me, "cruiser", 1)
    flow.activate(position)  # any action: the fleet pool (3) is enforced at once
    view = flow.client.get("/tactical/fleet-pool").json()
    assert view["active"]
    assert [(s["count"], s["galvanized"]) for s in view["ships"]] == [(4, 1)]
    flow.post("/tactical/fleet-pool/resolve", {"faction": view["player"], "remove": [
        {"baseType": "cruiser", "count": 1, "galvanized": 1}]})
    assert _galvanized(flow, position, "space", flow.me, "cruiser") == 0


def test_the_owner_chooses_the_destroyed_ship_through_the_api(
    registry: StaticDataRegistry,
) -> None:
    flow = Flow(registry, "bastion")
    position, _ = flow.plain_pair()
    _set_galvanized(flow, position, "space", flow.me, "cruiser", 1)
    flow.space_combat({"cruiser": 3}, {"dreadnought": 3})

    def my_turn() -> bool:
        view = flow.battle()
        return view.get("step") == "ASSIGN" and view["assigning"] == view["attacker"]["faction"]

    flow.fight(stop=my_turn)
    view = flow.battle()
    unit = view["attacker"]["units"][0]
    assert (unit["count"], unit["galvanized"], unit["galvanizedDamaged"]) == (3, 1, 0)
    hits = int(view["required"][view["assigning"]])
    flow.post("/tactical/battle/assign", {
        "faction": view["assigning"],
        "destroy": [{"baseType": "cruiser", "count": hits, "galvanized": 1}],
    })
    assert _galvanized(flow, position, "space", flow.me, "cruiser") == 0
