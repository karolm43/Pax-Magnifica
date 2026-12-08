"""PAX generic technologies through the API (T-0205).

One scenario per interactive clause: the client routes a player uses, including the offer
endpoint. Today: X-89 Bacterial Weapon's "when your ground forces would be destroyed" offer in a
ground combat.
"""

from __future__ import annotations

from functools import partial
from typing import Any

import pytest

from src.core import variants
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow

Json = dict[str, Any]

_TILE = "26"  # a plain tile with one planet


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _pax_ground_combat(
    flow: Flow, mine: dict[str, int], theirs: dict[str, int]
) -> str:
    """``me`` lands ``mine`` on a rival's planet holding ``theirs`` and starts the ground combat."""
    position, _ = flow.plain_pair()
    flow.set_tile(position, _TILE)
    planet = flow.planets(position)[0]
    flow.ground(position, planet, flow.other, theirs)
    flow.space(position, flow.me, {"carrier": 1, **mine})
    flow.activate(position)
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    while flow.state()["invasion"]["phase"] != "COMMIT":
        flow.post("/tactical/invasion/next")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": planet, "baseType": bt, "count": n} for bt, n in mine.items()
    ]})
    for _ in range(4):
        if flow.state()["invasion"]["phase"] == "GROUND_COMBAT":
            break
        flow.post("/tactical/invasion/next")
    flow.post("/tactical/battle/start", {"planet": planet})
    return planet


def _pass_space_cannon_offense(flow: Flow) -> None:
    """Decline the (movement-step) Space Cannon Offense window so the invasion can start."""
    for _ in range(4):
        panel = flow.client.get(
            "/tactical/space-cannon", params={"player_id": flow.me}
        ).json()
        if not panel["isOpen"]:
            return
        flow.post("/tactical/space-cannon/pass", {"faction": panel["current"]})


def test_pax_integrated_economy_from_a_treated_space_dock_two(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Integrated Economy ACTION from a Space Dock II outside the home system (T-0225).

    User decision 2026-12-08: "During your turn, you may treat this space dock and this planet as
    if they were in your home system" lifts the card's "in your home system" condition for both
    clauses - the produced unit goes to an adjacent system and the ACTION's command token comes
    back to the chosen pool.
    """
    flow = Flow(pax_registry, "letnev", pax=True)
    position, near = flow.plain_pair()
    # The start map of a two-player game has few planets outside the homes; the harness's
    # set_tile gives the dock system a planet and the destination a plain tile.
    flow.set_tile(position, "19")  # Wellon
    flow.set_tile(near, "102")  # Andeara
    planet = flow.planets(position)[0]

    def setup(state: Json) -> None:
        mine = state["players"][flow.me]
        mine["technologies"] = [*mine["technologies"], "sd2", "ie"]
        mine["strategic_cc"] = 3
        mine["trade_goods"] = 6
        state["systems"][position]["planet_units"][planet] = {flow.me: {"spacedock": 1}}
        state["systems"][position]["planet_owners"][planet] = flow.me
        state["systems"][near]["space_units"] = {flow.me: {"carrier": 1}}

    flow.edit(setup)
    tactical_before = int(flow.state()["players"][flow.me]["tactical_cc"])
    flow.post("/tactical/component-action", {
        "player_id": flow.me,
        "component_id": "ie",
        "params": {"system": position, "pool": "tactical"},
    })
    started = flow.state()
    assert started["production_grant"]["position"] == position
    assert int(started["players"][flow.me]["tactical_cc"]) == tactical_before + 1

    faction = started["players"][flow.me]["faction"]
    flow.post("/tactical/produce", {
        "faction": faction,
        "orders": [{"baseType": "destroyer", "count": 1}],
        "adjacent": [{"position": near, "baseType": "destroyer", "count": 1}],
    })
    after = flow.state()
    assert after["systems"][near]["space_units"][flow.me]["destroyer"] == 1


def test_pax_x89_prevention_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The offer pops up before the ground-combat assignment; accepting it exhausts the card and
    reduces the hits the owner has to assign (the real ``/offers`` routes)."""
    flow = Flow(pax_registry, "muaat", pax=True)
    flow.player(lambda p: p["technologies"].append("x89c4"), flow.other)
    _pax_ground_combat(flow, {"infantry": 4}, {"infantry": 3})
    flow.fight(stop=lambda: flow.has_offer("half of the destroyed", flow.other))
    assert flow.has_offer("half of the destroyed", flow.other)
    other_faction = flow.state()["players"][flow.other]["faction"]
    before = int(flow.battle()["pendingHits"].get(other_faction, 0))
    assert before > 0
    flow.accept("half of the destroyed", pid=flow.other)
    after = int(flow.battle()["pendingHits"].get(other_faction, 0))
    assert after < before
    assert "x89c4" in flow.state()["players"][flow.other]["exhausted_technologies"]


def test_pax_x89_prevention_offer_on_bombardment_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """BOMBARDMENT asks the X-89 owner before the defender assigns (T-0226a, the real routes).

    The defender assigns the hits, so the engine only shrinks the waiting hits: accepting keeps
    ceil(destroyed / 2) of them from ever being assigned, and the defender still picks which units
    the rest destroy.
    """
    for seed in range(1, 40):
        flow = Flow(pax_registry, "muaat", pax=True)
        flow.client.post("/god-mode/patch", json={"rng_seed": seed})
        position, _ = flow.plain_pair()
        flow.set_tile(position, _TILE)
        planet = flow.planets(position)[0]
        flow.player(lambda p: p["technologies"].append("x89c4"), flow.other)
        flow.ground(position, planet, flow.other, {"infantry": 3})
        flow.space(position, flow.me, {"dreadnought": 2})
        flow.activate(position)
        flow.to_step("INVASION")
        if flow.state()["invasion"] is None:
            flow.post("/tactical/invasion/begin")
        if flow.client.get("/tactical/invasion").json().get("phase") != "BOMBARDMENT":
            flow.close()
            continue
        flow.post("/tactical/invasion/bombard", {"assignments": [
            {"baseType": "dreadnought", "planet": planet, "count": 2},
        ]})
        if not flow.has_offer("half of the destroyed", flow.other):
            flow.close()
            continue
        pending = flow.client.get("/tactical/invasion").json()["bombard"]["pending"]
        before = int(pending[0]["hits"])
        defender = pending[0]["defender"]
        if before < 2:  # one hit only: ceil(1 / 2) keeps all of it, nothing to assign
            flow.close()
            continue
        # The hits cannot be assigned before the owner answers.
        blocked = flow.post(
            "/tactical/invasion/bombard/assign",
            {"planet": planet, "faction": defender,
             "destroy": [{"baseType": "infantry", "count": pending[0]["required"]}]},
            ok=False,
        )
        assert blocked.status_code == 422
        flow.accept("half of the destroyed", pid=flow.other)
        after = int(flow.client.get("/tactical/invasion").json()["bombard"]["pending"][0]["hits"])
        assert after == before - -(-before // 2)
        assert "x89c4" in flow.state()["players"][flow.other]["exhausted_technologies"]
        flow.post("/tactical/invasion/bombard/assign", {
            "planet": planet, "faction": defender,
            "destroy": [{"baseType": "infantry", "count": after}],
        })
        flow.close()
        return
    pytest.fail("no seed produced a bombardment hit an X-89 owner can prevent")


def test_pax_x89_prevention_offer_on_space_cannon_defense_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """SPACE CANNON DEFENSE asks the landing player's X-89 before they assign (T-0226a).

    The attacker assigns the Space Cannon hits, so the engine shrinks the waiting hits: accepting
    keeps ceil(hits / 2) from ever being assigned and the attacker still picks the rest's units.
    """
    for seed in range(1, 40):
        flow = Flow(pax_registry, "muaat", pax=True)
        flow.client.post("/god-mode/patch", json={"rng_seed": seed})
        position, _ = flow.plain_pair()
        flow.set_tile(position, _TILE)
        planet = flow.planets(position)[0]
        flow.player(lambda p: p["technologies"].append("x89c4"))
        flow.ground(position, planet, flow.other, {"pds": 2})
        flow.space(position, flow.me, {"carrier": 1, "infantry": 4})
        flow.activate(position)
        flow.to_step("SPACE_CANNON")
        _pass_space_cannon_offense(flow)
        flow.to_step("INVASION")
        if flow.state()["invasion"] is None:
            flow.post("/tactical/invasion/begin")
        while flow.state()["invasion"]["phase"] != "COMMIT":
            flow.post("/tactical/invasion/next")
        flow.post("/tactical/invasion/commit", {"commits": [
            {"planet": planet, "baseType": "infantry", "count": 4},
        ]})
        for _ in range(4):
            if flow.client.get("/tactical/invasion").json().get("phase") == (
                "SPACE_CANNON_DEFENSE"
            ):
                break
            flow.post("/tactical/invasion/next")
        if flow.client.get("/tactical/invasion").json().get("phase") != "SPACE_CANNON_DEFENSE":
            flow.close()
            continue
        flow.post("/tactical/invasion/defense/fire", {"planet": planet})
        if not flow.has_offer("half of the destroyed", flow.me):
            flow.close()
            continue
        defense = flow.client.get("/tactical/invasion").json()["defense"]
        pending = next(d for d in defense if d["planet"] == planet and d["status"] == "pending")
        before = int(pending["hits"])
        # The hits cannot be assigned before the owner answers.
        blocked = flow.post(
            "/tactical/invasion/defense/assign",
            {"planet": planet, "faction": flow.me,
             "destroy": [{"baseType": "infantry", "count": pending["required"]}]},
            ok=False,
        )
        assert blocked.status_code == 422
        flow.accept("half of the destroyed")
        defense = flow.client.get("/tactical/invasion").json()["defense"]
        entry = next((d for d in defense if d["planet"] == planet), None)
        after = int(entry["hits"]) if entry is not None and entry["status"] == "pending" else 0
        assert after == before - -(-before // 2)
        assert "x89c4" in flow.state()["players"][flow.me]["exhausted_technologies"]
        if after:
            flow.post("/tactical/invasion/defense/assign", {
                "planet": planet, "faction": flow.me,
                "destroy": [{"baseType": "infantry", "count": after}],
            })
        # Nothing is left to assign (an emptied key is dropped): the step may go on.
        flow.post("/tactical/invasion/next")
        flow.close()
        return
    pytest.fail("no seed produced a Space Cannon hit an X-89 owner can prevent")


def test_pax_x89_plague_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0238: Plague asks the destruction point before the infantry leave; the owner picks the
    survivors through the offer form (the real ``/action-card/play`` and ``/offers`` routes)."""
    for seed in range(1, 80):
        flow = Flow(pax_registry, "sol", pax=True)
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            position, _ = flow.plain_pair()
            flow.set_tile(position, _TILE)
            planet = flow.planets(position)[0]
            flow.player(lambda p: p["technologies"].append("x89c4"), flow.other)
            flow.ground(position, planet, flow.other, {"infantry": 10})
            flow.player(lambda p: p["private"]["action_cards"].append("plague"), flow.me)
            response = flow.client.post("/action-card/play", json={
                "player_id": flow.me, "card_id": "plague", "actor_id": flow.me,
                "params": {"planet": planet},
            })
            if response.status_code != 200:
                continue
            flow.finish_hold()  # a possible Sabotage window: nobody cancels
            if not flow.has_offer("half of the destroyed", flow.other):
                continue
            form = flow.offer("half of the destroyed", flow.other)["inputs"][0]
            destroyed = len(form["options"])
            if destroyed < 2:  # nothing interesting to split
                continue
            saved = form["min"]
            assert saved == -(-destroyed // 2)
            picks = [option["value"] for option in form["options"]][:saved]
            units = flow.state()["systems"][position]["planet_units"][planet][flow.other]
            assert units["infantry"] == 10  # still on the board while the offer waits
            flow.accept("half of the destroyed", {"survivors": picks}, pid=flow.other)
            after = flow.state()["systems"][position]["planet_units"][planet][flow.other]
            assert after["infantry"] == 10 - destroyed + saved
            assert "x89c4" in flow.state()["players"][flow.other]["exhausted_technologies"]
            return
        finally:
            flow.close()
    pytest.fail("no seed produced a Plague roll an X-89 owner can prevent")

def _vote_elected_planet(flow: Flow, planet: str) -> None:
    """``flow.me`` votes for ``planet`` with one home planet; the rival abstains."""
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
        pid = pending[0]
        if pid == flow.me:
            planets = [
                spot for spot in flow.planets(flow.home)
                if (flow.registry.planets[spot].influence or 0) > 0
            ]
            flow.post("/agenda/vote", {
                "player_id": pid, "outcome": planet, "planets": planets[:1],
            })
        else:
            flow.post("/agenda/abstain", {"player_id": pid})


def test_pax_x89_compensated_disarmament_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0239: Compensated Disarmament asks the X-89 owner through the real agenda and offer routes.

    The units stay on the board while the offer waits; the owner keeps ceil(5 / 2) of them and
    the card's trade goods count only the destroyed units (1 per infantry, 2 per mech).
    """
    from tests.test_flows_agenda import _to_agenda  # noqa: PLC0415 (agenda flow helpers)

    flow = Flow(pax_registry, "sol", pax=True)
    try:
        speaker = _to_agenda(flow, ["disarmament", "mutiny"], {})
        position, _ = flow.plain_pair()
        flow.set_tile(position, _TILE)
        planet = flow.planets(position)[0]
        flow.player(lambda p: p["technologies"].append("x89c4"), flow.other)
        flow.ground(position, planet, flow.other, {"infantry": 4, "mech": 1})
        flow.post("/agenda/reveal", {"player_id": speaker})
        _vote_elected_planet(flow, planet)
        if flow.state()["agenda"]["step"] == "COUNTED":
            flow.post("/agenda/confirm", {"player_id": speaker})

        assert flow.has_offer("half of the destroyed", flow.other)
        form = flow.offer("half of the destroyed", flow.other)["inputs"][0]
        assert (form["kind"], form["min"], form["max"]) == ("multi", 3, 3)
        units = flow.state()["systems"][position]["planet_units"][planet][flow.other]
        assert units == {"infantry": 4, "mech": 1}  # "would be" destroyed only
        values = [option["value"] for option in form["options"]]
        flow.accept("half of the destroyed", {"survivors": values[:3]}, pid=flow.other)

        left = flow.state()["systems"][position]["planet_units"][planet][flow.other]
        assert sum(left.values()) == 3
        tgs = (4 - left.get("infantry", 0)) + 2 * (1 - left.get("mech", 0))
        assert flow.state()["players"][flow.other]["trade_goods"] == tgs
        assert "x89c4" in flow.state()["players"][flow.other]["exhausted_technologies"]
    finally:
        flow.close()


def test_pax_x89_deorbit_barrage_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0240: Deorbit Barrage's assigned hits ask the point through the real breakthrough and
    offer routes; the owner keeps ceil(planned / 2) infantry and the rest still leaves."""
    for seed in range(1, 60):
        flow = Flow(pax_registry, "saar", pax=True)
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            field, target = flow.plain_pair()
            flow.set_tile(field, "44")  # an asteroid field
            flow.set_tile(target, "21")  # Thibah, a planet
            planet = flow.planets(target)[0]
            flow.player(lambda p: p.update(breakthrough_unlocked=True, trade_goods=6), flow.me)
            flow.space(field, flow.me, {"cruiser": 1})
            flow.ground(target, planet, flow.other, {"infantry": 4, "mech": 1})
            flow.player(lambda p: p["technologies"].append("x89c4"), flow.other)
            flow.use("breakthrough", "saarbt",
                     {"planet": planet, "planets": [], "trade_goods": 6})
            if not flow.has_offer("Deorbit Barrage: assign hits", flow.me):
                continue  # these dice rolled below the barrage's 4
            assign = flow.offer("Deorbit Barrage: assign hits", flow.me)["inputs"]
            flow.accept("Deorbit Barrage: assign hits",
                        {item["key"]: f"{flow.other}|infantry" for item in assign},
                        pid=flow.me)
            if not flow.has_offer("half of the destroyed", flow.other):
                continue  # every hit was harmless: nothing for X-89 to prevent
            form = flow.offer("half of the destroyed", flow.other)["inputs"][0]
            planned = len(form["options"])
            assert (form["min"], form["max"]) == (-(-planned // 2), -(-planned // 2))
            units = flow.state()["systems"][target]["planet_units"][planet][flow.other]
            assert units["infantry"] == 4  # "would be" destroyed only
            values = [option["value"] for option in form["options"]][:form["min"]]
            flow.accept("half of the destroyed", {"survivors": values}, pid=flow.other)

            left = flow.state()["systems"][target]["planet_units"][planet][flow.other]
            assert left["infantry"] == 4 - (planned - form["min"])
            assert "x89c4" in flow.state()["players"][flow.other]["exhausted_technologies"]
            return
        finally:
            flow.close()
    pytest.fail("no seed produced a Deorbit Barrage volley an X-89 owner can prevent")
def test_pax_x89_devour_world_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0240: Devour World destroys a rival's ground forces through the real leader route."""
    flow = Flow(pax_registry, "nekro", pax=True)
    try:
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")  # Wellon (CYBERNETIC): the only specialty planet in play
        planet = flow.planets(position)[0]
        flow.player(lambda p: p["leader_states"].__setitem__("nekrohero", "unlocked"), flow.me)
        flow.space(position, flow.me, {"cruiser": 1})
        flow.ground(position, planet, flow.other, {"infantry": 4, "pds": 1})
        flow.player(lambda p: p["technologies"].append("x89c4"), flow.other)
        form = flow.client.get(
            "/faction-component/leader/nekrohero/form", params={"player_id": flow.me}
        ).json()
        tech = next(
            item for item in form["inputs"] if item["key"] == "technology"
        )["options"][0]["value"]
        flow.use("leader", "nekrohero", {"planet": planet, "technology": tech})
        assert flow.has_offer("half of the destroyed", flow.other)
        offer_form = flow.offer("half of the destroyed", flow.other)["inputs"][0]
        assert (offer_form["min"], offer_form["max"]) == (2, 2)  # ceil(4 / 2)
        units = flow.state()["systems"][position]["planet_units"][planet][flow.other]
        assert units["infantry"] == 4  # "would be" destroyed only
        values = [o["value"] for o in offer_form["options"]][:2]
        flow.accept("half of the destroyed", {"survivors": values}, pid=flow.other)
        left = flow.state()["systems"][position]["planet_units"][planet][flow.other]
        assert left["infantry"] == 2
        assert "pds" not in left
    finally:
        flow.close()


def test_pax_x89_alarum_rift_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0240: a gravity-rift loss at Alarum asks the point through the real combat routes.

    The generated map keeps its gravity rift, so the ground combat is fought in a system NEXT to
    it (the Alarum source). A tile patch cannot move a rift: the engine grid is cached for the map.
    """
    from src.core import movement

    for seed in range(1, 60):
        flow = Flow(pax_registry, "ralnel", pax=True)
        try:
            homes = {str(p["home_position"]) for p in flow.state()["players"].values()}
            rift = next(
                pos for pos in flow.state()["systems"]
                if movement.is_gravity_rift(flow.grid(), pos)
            )
            battle = next(pos for pos in sorted(flow.grid().neighbors(rift)) if pos not in homes)
            flow.set_tile(battle, _TILE)  # a planet; adjacency does not change
            planet = flow.planets(battle)[0]
            flow.ground(rift, "vefutii", flow.me, {"infantry": 2, "mech": 1})
            flow.player(lambda p: p["technologies"].append("x89c4"), flow.me)
            flow.ground(battle, planet, flow.other, {"infantry": 4})
            flow.space(battle, flow.me, {"carrier": 1, "infantry": 2, "mech": 1})
            flow.activate(battle)
            flow.to_step("INVASION")
            if flow.state()["invasion"] is None:
                flow.post("/tactical/invasion/begin")
            while flow.state()["invasion"]["phase"] != "COMMIT":
                flow.post("/tactical/invasion/next")
            flow.post("/tactical/invasion/commit", {"commits": [
                {"planet": planet, "baseType": "infantry", "count": 2},
                {"planet": planet, "baseType": "mech", "count": 1},
            ]})
            for _ in range(4):
                if flow.state()["invasion"]["phase"] == "GROUND_COMBAT":
                    break
                flow.post("/tactical/invasion/next")
            flow.post("/tactical/battle/start", {"planet": planet})
            flow.fight(stop=partial(flow.has_offer, "Alarum"))
            for offer in flow.offers(flow.me):  # clause 1 of a card the fight itself readied
                if "destroy the remaining ground forces" in offer["label"]:
                    flow.post("/offers/decline",
                              {"player_id": flow.me, "actor_id": flow.me,
                               "offer_id": offer["id"]})
            picks = [
                v for v in (o["value"] for o in flow.offer("Alarum")["inputs"][0]["options"])
                if v.startswith(f"{rift}|vefutii|infantry")
            ]
            # Only the rift dice vary here; the combat keeps the game's own seed.
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            flow.accept("Alarum", {"forces": picks[:2]})
            if not flow.has_offer("half of the destroyed", flow.me):
                continue  # the rift dice kept both infantry
            form = flow.offer("half of the destroyed", flow.me)["inputs"][0]
            assert (form["min"], form["max"]) == (1, 1)  # ceil(1 / 2) of one lost infantry
            values = [o["value"] for o in form["options"]][:1]
            flow.accept("half of the destroyed", {"survivors": values}, pid=flow.me)
            # The survivor still transferred with the alarum.
            units = flow.state()["systems"][battle]["planet_units"][planet][flow.me]
            assert units.get("infantry", 0) >= 1
            assert "x89c4" in flow.state()["players"][flow.me]["exhausted_technologies"]
            return
        finally:
            flow.close()
    pytest.fail("no seed destroyed an Alarum force in the gravity rift")


def test_pax_x89_apollo_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0240: Apollo's dice ask the point for a rival's planet ground forces (real routes)."""
    from tests.factions.test_flows_bastion import _set_galvanized

    for seed in range(1, 80):
        flow = Flow(pax_registry, "bastion", pax=True)
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            flow.player(lambda p: p["leader_states"].__setitem__("bastionhero", "unlocked"))
            position, _ = flow.plain_pair()
            flow.set_tile(position, _TILE)
            planet = flow.planets(position)[0]
            flow.ground(position, planet, flow.other, {"infantry": 2})
            flow.player(lambda p: p["technologies"].append("x89c4"), flow.other)
            _set_galvanized(flow, position, "space", flow.me, "cruiser", 2)
            flow.space_combat({"cruiser": 2}, {"dreadnought": 3})
            flow.fight(stop=partial(flow.has_offer, "Apollo"))
            flow.accept("Apollo")
            if not flow.has_offer("half of the destroyed", flow.other):
                continue  # the dice hit no planet ground force
            form = flow.offer("half of the destroyed", flow.other)["inputs"][0]
            planned = len(form["options"])
            assert form["min"] == form["max"] == -(-planned // 2)
            values = [o["value"] for o in form["options"]][:form["min"]]
            flow.accept("half of the destroyed", {"survivors": values}, pid=flow.other)
            left = flow.state()["systems"][position]["planet_units"][planet][flow.other]
            assert left["infantry"] == 2 - (planned - form["min"])
            assert "x89c4" in flow.state()["players"][flow.other]["exhausted_technologies"]
            return
        finally:
            flow.close()
    pytest.fail("no seed made Apollo hit a planet's ground force")


def test_pax_shielding_relic_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0242: Metali Void Shielding's purge is offered and answered through the real routes."""
    flow = Flow(pax_registry, "sol", pax=True)
    try:
        position, _ = flow.plain_pair()
        flow.set_tile(position, _TILE)
        planet = flow.planets(position)[0]
        flow.player(lambda p: p["relics"].append("lightrailordnance"))
        flow.player(lambda p: p["relics"].append("metalivoidshielding"), flow.other)
        flow.ground(position, planet, flow.me, {"spacedock": 1})
        flow.space(position, flow.other, {"destroyer": 1})
        response = flow.post("/relic/use", {
            "player_id": flow.me, "relic_id": "lightrailordnance",
            "params": {"dock": f"{position}|{planet}|spacedock"},
        })
        assert response.json()["implemented"] is True
        offer = flow.offer("Metali Void Shielding", flow.other)
        form = offer["inputs"][0]
        flow.accept(
            "Metali Void Shielding", {"survivors": [form["options"][0]["value"]]},
            pid=flow.other,
        )
        state = flow.state()
    finally:
        flow.close()
    assert state["systems"][position]["space_units"][flow.other] == {"destroyer": 1}
    assert "metalivoidshielding" in state["decks"]["purged"]
    assert "lightrailordnance" in state["decks"]["purged"]
