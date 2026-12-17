"""PAX generic technologies through the API (T-0205).

One scenario per interactive clause: the client routes a player uses, including the offer
endpoint. Today: X-89 Bacterial Weapon's "when your ground forces would be destroyed" offer in a
ground combat.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from typing import Any

import pytest

from src.core import (
    battle,
    board_graph,
    control,
    economy,
    invasion_common,
    map_anomalies,
    movement,
    rules_hooks,
    spend_scope,
    technology,
    triggers,
    variants,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import Hex, HexGrid
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from tests.factions.flow_harness import Flow
from tests.pax_kit import bound_registry
from tests.test_pax_ruling_coverage import pax_ruling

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
    if they were in your home system" lifts the card's "in your home system" condition for the
    fresh placement. PAX 1.1: the ACTION spends 2 resources (no command token) and uses the
    PRODUCTION ability of 1 of your units; the produced unit goes to an adjacent system.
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
    before = flow.state()["players"][flow.me]
    tactical_before = int(before["tactical_cc"])
    strategic_before = int(before["strategic_cc"])
    trade_goods_before = int(before["trade_goods"])
    refused = flow.post("/tactical/component-action", {
        "player_id": flow.me,
        "component_id": "ie",
        "params": {
            "unit": f"{position}|{planet}|pds",
            "planets": [],
            "trade_goods": 2,
        },
    }, ok=False)
    assert refused.status_code == 422  # a unit without PRODUCTION is not an offered choice
    flow.post("/tactical/component-action", {
        "player_id": flow.me,
        "component_id": "ie",
        "params": {
            "unit": f"{position}|{planet}|spacedock",
            "planets": [],
            "trade_goods": 2,
        },
    })
    started = flow.state()
    grant = started["production_grant"]
    assert grant["position"] == position
    assert grant["zone"] == planet
    assert grant["producer_types"] == ["spacedock"]
    assert grant["single_unit"] is True
    assert int(started["players"][flow.me]["tactical_cc"]) == tactical_before
    assert int(started["players"][flow.me]["strategic_cc"]) == strategic_before
    assert int(started["players"][flow.me]["trade_goods"]) == trade_goods_before - 2
    assert "ie" in started["players"][flow.me]["exhausted_technologies"]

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


# ============================================================================ T-0390 (W3-TE-4)
# Core-path proofs for the remaining C_technology todo points (super-dreadnought-ii ..
# spatial-conduit-cylinders) on the PAX content set. Each test asserts every clause of the
# point(s) it cites; near-misses already in the tree (test_pax_unit_upgrades,
# test_pax_tech_faction) are not cited here.


def _t39_state(p1: str = "sol", p2: str = "sol") -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction=p1),
            "p2": PlayerState(player_id="p2", color="blue", faction=p2),
        },
        systems={},
        rng_seed=1,
    )


def _t39_add(state: GameState, position: str, system_id: str) -> SystemState:
    system = SystemState(position=position, system_id=system_id)
    state.systems[position] = system
    return system


def _t39_system_id(registry: StaticDataRegistry, planets: int = 1, **flags: bool) -> str:
    for system_id, system in sorted(registry.systems.items()):
        if len(system.planets) < planets:
            continue
        if all(getattr(system, key) == value for key, value in flags.items()):
            return system_id
    raise AssertionError(f"no system with {planets} planets and {flags}")


def _t39_planet(registry: StaticDataRegistry, position: str, state: GameState) -> str:
    system_id = state.systems[position].system_id
    return registry.systems[system_id].planets[0]


@contextmanager
def _t39_bound(registry: StaticDataRegistry, state: GameState) -> Iterator[HexGrid]:
    grid = grid_from_state(state, registry)
    with bound_registry(registry):
        board_graph.bind_grid_provider(lambda: grid)
        try:
            yield grid
        finally:
            board_graph.bind_grid_provider(None)


def _t39_offer(state: GameState, text: str, player: str | None = None) -> Any:
    found = [
        o for o in state.pending_offers
        if text in o.label and (player is None or o.player_id == player)
    ]
    assert found, [o.label for o in state.pending_offers]
    return found[0]


def _t39_answer(state: GameState, text: str, player: str, params: dict[str, Any]) -> GameState:
    offer = _t39_offer(state, text, player)
    return triggers.accept_offer(state, player, offer.id, params)


def _t39_effect(registry: StaticDataRegistry, alias: str) -> Any:
    effect = rules_hooks.effect_for(f"technologies:{alias}")
    assert effect is not None, alias
    return effect


@pax_ruling(
    "C_technology/super-dreadnought-ii/1",
    "C_technology/advanced-carrier-ii/1",
    "C_technology/prototype-war-sun-ii/1",
)
def test_pax_faction_unit_upgrade_blocks_the_generic_upgrade(
    pax_registry: StaticDataRegistry,
) -> None:
    """Owning the faction unit upgrade leaves the generic II upgrade out of reach (no deck, no
    gain).
    """
    cases = [
        ("l1z1x", "sdn2", "dn2"),
        ("sol", "ac2", "cv2"),
        ("muaat", "pws2", "ws"),
    ]
    with bound_registry(pax_registry):
        for faction, upgrade, generic in cases:
            state = _t39_state(faction)
            state.players["p1"].technologies = [upgrade]
            assert upgrade in technology.tech_pool(state, pax_registry, "p1"), faction
            assert generic not in technology.tech_pool(state, pax_registry, "p1"), faction
            with pytest.raises(ValueError, match="not in your technology deck"):
                technology.plan_research(state, pax_registry, "p1", generic, [])
            with pytest.raises(ValueError, match="not in your technology deck"):
                technology.gain_technology(state, pax_registry, "p1", generic)


@pax_ruling("C_technology/e-res-siphons/1", "C_technology/e-res-siphons/2")
def test_pax_e_res_siphons_pays_three_on_activation_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX E-Res: 3 TG (card text, YYY) on any rival activation of a ship system, even with no
    hostile act after; a Diplomacy token placement is not an activation and pays nothing."""
    card = pax_registry.technologies["ers"]
    card_text = card.text or ""
    assert "gain 3 trade goods" in card_text
    assert dict(technology.prerequisites(card)) == {"CYBERNETIC": 3}
    state = _t39_state("jolnar", "sol")
    state.players["p1"].technologies = ["ers"]
    state.players["p1"].trade_goods = 3
    state.systems["105"] = SystemState(position="105", system_id="19")
    state.systems["105"].space_units = {"p1": {"carrier": 1}}
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "position": "105"},
        )
    assert state.players["p1"].trade_goods == 6  # 3 (PAX), not the official 4

    from src.core.strategy_cards import diplomacy  # noqa: PLC0415 (only this scenario needs it)

    state.systems["102"] = SystemState(position="102", system_id="19")
    state.systems["102"].space_units = {"p1": {"cruiser": 1}}
    planet = _t39_planet(pax_registry, "102", state)
    state.systems["102"].planet_owners = {planet: "p2"}
    with bound_registry(pax_registry):
        diplomacy._primary(state, None, "p2", {"system": "102", "planets": []})  # type: ignore[arg-type]  # noqa: SLF001
    tokens_102 = state.systems["102"].command_tokens
    assert tokens_102 is not None and "p1" in tokens_102
    assert state.players["p1"].trade_goods == 6


@pax_ruling("C_technology/production-biomes/1")
def test_pax_production_biomes_action_gains_three_and_gives_two(
    pax_registry: StaticDataRegistry,
) -> None:
    """The ACTION exhausts the card, gains 3 TG, gives 2 TG to one other player, no token spent."""
    state = _t39_state("hacan", "sol")
    state.players["p1"].technologies = ["pm"]
    state.players["p1"].strategic_cc = 1
    with bound_registry(pax_registry):
        _t39_effect(pax_registry, "pm")(state, pax_registry, "p1", {"player": "p2"})
    player = state.players["p1"]
    assert player.trade_goods == 3
    assert state.players["p2"].trade_goods == 2
    assert player.strategic_cc == 1
    assert "pm" in player.exhausted_technologies


@pax_ruling("C_technology/l4-disruptors/1", "C_technology/l4-disruptors/2")
def test_pax_l4_one_trigger_per_tg_spend_and_never_on_gifts(
    pax_registry: StaticDataRegistry,
) -> None:
    """One L4 trigger per spend of 2+ TG (not per pair); two 1-TG spends trigger nothing; a gift
    is not a spend and commodities offered as TG do not count."""

    def fresh(tg: int, commodities: int = 0) -> GameState:
        state = _t39_state("letnev", "sol")
        state.players["p1"].technologies = ["l4"]
        state.players["p1"].trade_goods = tg
        state.players["p1"].commodities = commodities
        return state

    with bound_registry(pax_registry):
        spent = fresh(5)
        economy.spend_trade_goods(spent, "p1", 4)  # one spend of 4: exactly 1 back, not 2
        assert spent.players["p1"].trade_goods == 2
        assert [n for n in spent.ability_notes if n.get("component") == "technologies:l4"]

        two_singles = fresh(2)
        economy.spend_trade_goods(two_singles, "p1", 1)
        economy.spend_trade_goods(two_singles, "p1", 1)
        assert two_singles.players["p1"].trade_goods == 0  # neither 1-TG spend triggers
        assert not [n for n in two_singles.ability_notes if n.get("component") == "technologies:l4"]

        gifted = fresh(3)
        economy.give_to_player(gifted, "p1", "p2", trade_goods=2)
        assert gifted.players["p1"].trade_goods == 1
        assert not [n for n in gifted.ability_notes if n.get("component") == "technologies:l4"]

        # Commodities spent as trade goods do not count: 1 TG + 1 commodity is a 1-TG spend,
        # so L4 stays silent (the Yin Spinner research scope lets commodities be spent at all).
        mixed = _t39_state("yin", "sol")
        mixed.players["p1"].technologies = ["l4", "yso"]
        mixed.players["p1"].trade_goods = 1
        mixed.players["p1"].commodities = 2
        with spend_scope.commodities_as_trade_goods("p1"), spend_scope.research():
            from_commodities = economy.spend_as_trade_goods(mixed, "p1", 2)
        assert from_commodities == 1
        assert mixed.players["p1"].trade_goods == 0  # no L4 trade good back
        assert mixed.players["p1"].commodities == 1
        assert not [n for n in mixed.ability_notes if n.get("component") == "technologies:l4"]


def _t39_sdn2_state(dreadnoughts: int = 1, captured: int = 1) -> GameState:
    """L1Z1X with SDN2 after an invasion in 000 (pattern of test_pax_unit_upgrades)."""
    state = _t39_state("l1z1x", "sol")
    state.players["p1"].technologies = ["sdn2", "gd", "st"]
    state.players["p1"].exhausted_technologies = ["gd", "st"]
    state.players["p1"].strategic_cc = 1
    system = _t39_add(state, "000", "19")
    system.space_units = {"p1": {"dreadnought": dreadnoughts}}
    system.planet_owners = {"wellon": "p1"}
    results = [
        {"planet": "wellon", "previousOwner": "p2", "outcome": "captured"}
        for _ in range(captured)
    ]
    state.invasion = InvasionState(
        position="000", attacker="p1", phase=InvasionPhase.ESTABLISH, results=results,
    )
    return state


def _t39_fire_sdn2(state: GameState) -> None:
    triggers.fire(
        state, GameEvent.INVASION, Moment.END, subject="p1",
        ctx={"position": "000", "player": "p1"},
    )


@pax_ruling("C_technology/super-dreadnought-ii/3")
def test_pax_sdn2_ready_window_counts_this_invasion_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """The offer opens at the end of THIS invasion when its gained planets >= the owner's
    dreadnoughts in the system; it readies any one exhausted technology (for a strategy token)."""
    state = _t39_sdn2_state()
    with bound_registry(pax_registry):
        _t39_fire_sdn2(state)
        offer = _t39_offer(state, "Super-Dreadnought II: ready a technology", "p1")
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        values = [
            option["value"]
            for entry in hook.inputs(state, pax_registry, "p1", offer.ctx)
            for option in entry.get("options", [])
        ]
        assert {"gd", "st"} <= set(values)  # any one exhausted technology
        state = triggers.accept_offer(state, "p1", offer.id, {"technology": "st"})
    assert "st" not in state.players["p1"].exhausted_technologies
    assert "gd" in state.players["p1"].exhausted_technologies
    assert state.players["p1"].strategic_cc == 0

    # Planets owned from before do not count: no captured planet in this invasion, no offer.
    state = _t39_sdn2_state(captured=0)
    with bound_registry(pax_registry):
        _t39_fire_sdn2(state)
    assert not [o for o in state.pending_offers if "Super-Dreadnought II" in o.label]

    # More dreadnoughts in the system than planets gained here: no offer.
    state = _t39_sdn2_state(dreadnoughts=2, captured=1)
    with bound_registry(pax_registry):
        _t39_fire_sdn2(state)
    assert not [o for o in state.pending_offers if "Super-Dreadnought II" in o.label]

    # The window is the end of the invasion, not any other moment.
    state = _t39_sdn2_state()
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"},
        )
    assert not [o for o in state.pending_offers if "Super-Dreadnought II" in o.label]


@pax_ruling("C_technology/super-dreadnought-ii/4")
def test_pax_sdn2_readying_hyper_metabolism_costs_two_influence(
    pax_registry: StaticDataRegistry,
) -> None:
    """Readying Hyper Metabolism through SDN2 in the action phase needs its 2-influence payment:
    without it the card is not offered; with it, the payment is spent and the card readies."""
    from src.core.hooks.factions import l1z1x  # noqa: PLC0415 (the offer inputs live there)

    state = _t39_sdn2_state()
    state.players["p1"].technologies = ["sdn2", "hm"]
    state.players["p1"].exhausted_technologies = ["hm"]
    state.systems["000"].planet_owners = {}  # no planet influence: only TG can pay
    state.players["p1"].controlled_planets = []
    state.players["p1"].trade_goods = 1  # only 1 influence available for the 2-influence cost
    with bound_registry(pax_registry):
        inputs = l1z1x.sdn2_inputs(state, pax_registry, "p1", {})
        values = [o["value"] for entry in inputs for o in entry.get("options", [])]
        assert "hm" not in values
        _t39_fire_sdn2(state)
        assert not [o for o in state.pending_offers if "Super-Dreadnought II" in o.label]

        state.players["p1"].trade_goods = 2
        inputs = l1z1x.sdn2_inputs(state, pax_registry, "p1", {})
        assert [item["payment"]["cost"] for item in inputs if "payment" in item] == [2]
        _t39_fire_sdn2(state)
        offer = _t39_offer(state, "Super-Dreadnought II: ready a technology", "p1")
        state = triggers.accept_offer(
            state, "p1", offer.id,
            {"technology": "hm", "planets": [], "trade_goods": 2},
        )
    assert "hm" not in state.players["p1"].exhausted_technologies
    assert state.players["p1"].trade_goods == 0
    assert state.players["p1"].strategic_cc == 0  # SDN2's own strategy token, on top


@pax_ruling("C_technology/super-dreadnought-ii/2")
def test_pax_sdn2_direct_hit_immunity_covers_direct_hit_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """The dreadnought is immune to the Direct Hit action card only: ordinary combat hits
    still destroy it, and other ship types get no immunity from the card."""
    from src.core.hooks import reactions_combat  # noqa: PLC0415 (the Direct Hit filter)

    state = _t39_state("l1z1x", "sol")
    state.players["p1"].technologies = ["sdn2"]
    system = _t39_add(state, "000", "19")
    system.space_units = {"p1": {"dreadnought": 1, "cruiser": 1}, "p2": {"cruiser": 1}}
    with bound_registry(pax_registry):
        assert reactions_combat._direct_hit_immune(state, "p1", "dreadnought")  # noqa: SLF001
        assert not reactions_combat._direct_hit_immune(state, "p1", "cruiser")  # noqa: SLF001
        state.players["p1"].technologies = []
        assert not reactions_combat._direct_hit_immune(state, "p1", "dreadnought")  # noqa: SLF001
        state.players["p1"].technologies = ["sdn2"]

        state.active_system = "000"
        combat = ActiveCombat(kind="space", position="000", attacker="p2", defender="p1")
        combat.step = CombatStep.ROLL
        combat.pending_hits = {"p1": 1}
        state.active_combat = combat
        grid = grid_from_state(state, pax_registry)
        state = battle._open_assign(state, grid, pax_registry)  # noqa: SLF001
        out = battle.assign_combat_hits(
            state, grid, pax_registry, "p1",
            sustain={}, destroy={"dreadnought": 1}, destroy_damaged={},
        )
    assert out is not None
    assert "dreadnought" not in out.systems["000"].space_units.get("p1", {})


@pax_ruling("C_technology/advanced-carrier-ii/2")
def test_pax_advanced_carrier_bonus_counts_intermediate_token_systems_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """"Moves through" = intermediate systems: +1 movement needs 2 DIFFERENT intermediate systems
    holding the owner's command tokens; start/destination tokens and a doubled token do not count.
    """
    route = ["000", "101", "201", "301"]

    def build(tokens: dict[str, list[str]]) -> tuple[GameState, HexGrid]:
        state = _t39_state("sol", "sol")
        state.players["p1"].technologies = ["ac2"]
        state.active_system = "301"  # the route's destination is the active system
        state.tactical_step = TacticalStep.MOVEMENT
        grid = HexGrid()
        for index, position in enumerate(route):
            grid.place_system(position, "19", hex_override=Hex(index, 0, -index))
            system = _t39_add(state, position, "19")
            system.command_tokens = tokens.get(position, [])
        grid.build_edges()
        state.systems["000"].space_units = {"p1": {"carrier": 1}}
        return state, grid

    with bound_registry(pax_registry):
        # Two intermediate token systems (a destination token is decoration): 3 hops move.
        state, grid = build({"101": ["p1"], "201": ["p1"], "301": ["p1"]})
        legal, reason = movement.can_move(
            state, grid, pax_registry, "000", "carrier", "p1", route=route,
        )
        assert legal, reason
        moved = movement.move_fleet(
            state, grid, pax_registry, "000", {"carrier": 1}, {}, "p1", route=route,
        )
        assert moved.systems["301"].space_units.get("p1", {}).get("carrier", 0) == 1

        # Only one intermediate token system, however many tokens the destination holds: 2 < 3 hops.
        state, grid = build({"101": ["p1"], "301": ["p1", "p1"]})
        legal, _reason = movement.can_move(
            state, grid, pax_registry, "000", "carrier", "p1", route=route,
        )
        assert not legal

        # Two tokens in the SAME intermediate system are not two different systems.
        state, grid = build({"101": ["p1", "p1"]})
        legal, _reason = movement.can_move(
            state, grid, pax_registry, "000", "carrier", "p1", route=route,
        )
        assert not legal


@pax_ruling("C_technology/prototype-war-sun-ii/2")
def test_pax_prototype_war_sun_strips_other_players_planetary_shield(
    pax_registry: StaticDataRegistry,
) -> None:
    """A Prototype War Sun II in the system strips PLANETARY SHIELD from other players' units
    through the invasion hook - with no invasion running, so more than the attacker's ignore."""
    state = _t39_state("muaat", "sol")
    state.players["p1"].technologies = ["pws2"]
    system = _t39_add(state, "000", "19")
    system.space_units = {"p1": {"warsun": 1}}
    system.planet_units = {"wellon": {"p2": {"pds": 1}}}
    system.planet_owners = {"wellon": "p2"}
    assert state.invasion is None and state.active_combat is None
    with bound_registry(pax_registry):
        present, works = invasion_common.planet_shield(
            state, pax_registry, "000", "wellon", exclude="p1",
        )
    assert present is True
    assert works is False

    without = state.clone()
    without.systems["000"].space_units = {}
    with bound_registry(pax_registry):
        present, works = invasion_common.planet_shield(
            without, pax_registry, "000", "wellon", exclude="p1",
        )
    assert (present, works) == (True, True)


@pax_ruling("C_technology/prototype-war-sun-ii/4")
def test_pax_prototype_war_sun_supernova_blocks_entry_and_passage(
    pax_registry: StaticDataRegistry,
) -> None:
    """The flagship system treated as a supernova counts as an anomaly and ships can neither
    move into it nor through it (within their movement value)."""
    state = _t39_state("muaat", "sol")
    state.players["p1"].technologies = ["pws2"]
    state.players["p2"].technologies = ["pws2"]  # generic War Sun II: move 3, the route fits
    state.active_system = "000"
    route = ["000", "101", "201", "301"]
    for position in route:
        _t39_add(state, position, "19")
    state.systems["000"].space_units = {"p1": {"warsun": 1}}
    state.systems["201"].space_units = {"p1": {"flagship": 1}}
    with bound_registry(pax_registry):
        plain_grid = grid_from_state(state, pax_registry)
        board_graph.bind_grid_provider(lambda: plain_grid)
        try:
            state.active_system = "201"
            legal_before, reason_before = movement.can_move(
                state, plain_grid, pax_registry, "000", "warsun", "p1",
                route=["000", "101", "201"],
            )
            assert legal_before, reason_before
            state.active_system = "301"
            legal_before, reason_before = movement.can_move(
                state, plain_grid, pax_registry, "000", "warsun", "p1",
                route=["000", "101", "201", "301"],
            )
            assert legal_before, reason_before
        finally:
            board_graph.bind_grid_provider(None)
        state.active_system = "000"
        triggers.fire(
            state, GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, subject="p1",
            ctx={
                "player": "p1", "base_type": "warsun", "count": 1,
                "position": "000", "zone": "space",
            },
        )
        state = _t39_answer(state, "Prototype War Sun II", "p1", {"position": "201"})
        assert map_anomalies.SUPERNOVA in map_anomalies.extra_anomalies(state).get("201", set())
        grid = grid_from_state(state, pax_registry)
        board_graph.bind_grid_provider(lambda: grid)
        try:
            state.active_system = "201"
            legal_in, _reason_in = movement.can_move(
                state, grid, pax_registry, "000", "warsun", "p1", route=["000", "101", "201"],
            )
            assert not legal_in  # the same route was legal before the supernova effect
            # Passage through: isolate the effect (the Muaat mover may pass supernovas by
            # faction rule, so move P2's warsun and toggle only the effect on a clone).
            state.systems["000"].space_units["p2"] = {"warsun": 1}
            shipped = state.clone()
            shipped.systems["201"].space_units = {}
            shipped.active_system = "301"
            legal_through, _reason_through = movement.can_move(
                shipped, grid_from_state(shipped, pax_registry), pax_registry,
                "000", "warsun", "p2", route=["000", "101", "201", "301"],
            )
            assert not legal_through
            clear = shipped.clone()
            clear.active_effects = [
                e for e in clear.active_effects if e.key != map_anomalies.SUPERNOVA_EFFECT
            ]
            legal_clear, reason_clear = movement.can_move(
                clear, grid_from_state(clear, pax_registry), pax_registry,
                "000", "warsun", "p2", route=["000", "101", "201", "301"],
            )
            assert legal_clear, reason_clear
        finally:
            board_graph.bind_grid_provider(None)


def _t39_line_grid(
    state: GameState, layout: list[tuple[str, str]], registry: StaticDataRegistry,
) -> HexGrid:
    """Bind a straight-line grid (position, system_id) for ``state``; the caller unbinds it."""
    grid = HexGrid()
    for index, (position, system_id) in enumerate(layout):
        grid.place_system(position, system_id, hex_override=Hex(index, 0, -index))
        _t39_add(state, position, system_id)
    grid.build_edges()
    board_graph.bind_grid_provider(lambda: grid)
    return grid


@pax_ruling("C_technology/bioplasmosis/1", "C_technology/bioplasmosis/3")
def test_pax_bioplasmosis_action_routes_and_control(
    pax_registry: StaticDataRegistry,
) -> None:
    """No route skips a system (chain A->B + B->C by different infantry works); the ACTION moves
    ground forces incl. mechs and structures to controlled planets in same/adjacent systems
    (wormholes count), never into space, and recomputes control on touched planets."""
    from src.core.hooks.factions import arborec  # noqa: PLC0415 (the PAX routes live there)

    state = _t39_state("arborec", "sol")
    state.players["p1"].technologies = ["bio"]
    state.players["p1"].home_position = "000"
    try:
        _t39_line_grid(state, [("000", "19"), ("101", "26"), ("201", "19")], pax_registry)
        with bound_registry(pax_registry):
            near_planet = _t39_planet(pax_registry, "101", state)
            far_planet = _t39_planet(pax_registry, "201", state)
            home_planet = _t39_planet(pax_registry, "000", state)
            home = state.systems["000"]
            home.planet_owners = {home_planet: "p1"}
            home.planet_units = {
                home_planet: {"p1": {"infantry": 1, "mech": 1, "pds": 1}, "p2": {"infantry": 1}},
            }
            near = state.systems["101"]
            near.planet_owners = {near_planet: "p1"}
            near.planet_units = {near_planet: {"p1": {"infantry": 1}}}
            far = state.systems["201"]
            far.planet_owners = {far_planet: "p1"}
            far.planet_units = {far_planet: {"p1": {"infantry": 1}}}

            keys = {item["key"] for item in arborec.bio_pax_inputs(state, pax_registry, "p1")}
            assert f"bio2:000:{home_planet}:101:{near_planet}:infantry" in keys
            assert f"bio2:101:{near_planet}:201:{far_planet}:infantry" in keys
            assert f"bio2:000:{home_planet}:201:{far_planet}:infantry" not in keys
            assert all(":space:" not in key and not key.endswith("|space") for key in keys)
            with pytest.raises(ValueError, match="legal planet pair"):
                _t39_effect(pax_registry, "bio")(state, pax_registry, "p1", {
                    f"bio2:000:{home_planet}:101:space:infantry": 1,
                })

            _t39_effect(pax_registry, "bio")(state, pax_registry, "p1", {
                f"bio2:000:{home_planet}:101:{near_planet}:infantry": 1,
                f"bio2:000:{home_planet}:101:{near_planet}:mech": 1,
                f"bio2:000:{home_planet}:101:{near_planet}:pds": 1,
                f"bio2:101:{near_planet}:201:{far_planet}:infantry": 1,
            })
    finally:
        board_graph.bind_grid_provider(None)
    assert state.systems["101"].planet_units[near_planet]["p1"] == {
        "infantry": 1, "mech": 1, "pds": 1,
    }
    assert state.systems["201"].planet_units[far_planet]["p1"]["infantry"] == 2
    assert state.systems["000"].planet_owners[home_planet] == "p2"  # control recomputed
    assert "bio" in state.players["p1"].exhausted_technologies

    # Wormhole adjacency counts: two ALPHA systems three hops apart on the line grid are adjacent.
    state = _t39_state("arborec", "sol")
    state.players["p1"].technologies = ["bio"]
    state.players["p1"].home_position = "000"
    try:
        grid = HexGrid()
        for index, (position, system_id) in enumerate(
            [("000", "102"), ("101", "19"), ("201", "19"), ("301", "26")],
        ):
            wormholes = ["ALPHA"] if system_id in {"102", "26"} else []
            grid.place_system(
                position, system_id, wormholes=wormholes,
                hex_override=Hex(index, 0, -index),
            )
            _t39_add(state, position, system_id)
        grid.build_edges()
        board_graph.bind_grid_provider(lambda: grid)
        with bound_registry(pax_registry):
            first = _t39_planet(pax_registry, "000", state)
            last = _t39_planet(pax_registry, "301", state)
            state.systems["000"].planet_owners = {first: "p1"}
            state.systems["000"].planet_units = {first: {"p1": {"infantry": 1}}}
            state.systems["301"].planet_owners = {last: "p1"}
            state.systems["301"].planet_units = {last: {}}
            keys = {item["key"] for item in arborec.bio_pax_inputs(state, pax_registry, "p1")}
        assert f"bio2:000:{first}:301:{last}:infantry" in keys
    finally:
        board_graph.bind_grid_provider(None)


@pax_ruling("C_technology/bioplasmosis/2")
def test_pax_bioplasmosis_moves_letani_behemoth(
    pax_registry: StaticDataRegistry,
) -> None:
    """User decision 2026-12-12: the PAX ACTION moves ground forces and structures, so it
    can move a Letani Behemoth (the Arborec mech). Removing and placing is not transport."""
    from src.core.hooks.factions import arborec  # noqa: PLC0415 (the PAX routes live there)

    state = _t39_state("arborec", "sol")
    state.players["p1"].technologies = ["bio"]
    state.players["p1"].home_position = "000"
    try:
        _t39_line_grid(state, [("000", "19"), ("101", "19")], pax_registry)
        with bound_registry(pax_registry):
            home_planet = _t39_planet(pax_registry, "000", state)
            near_planet = _t39_planet(pax_registry, "101", state)
            state.systems["000"].planet_owners = {home_planet: "p1"}
            state.systems["000"].planet_units = {home_planet: {"p1": {"mech": 1}}}
            state.systems["101"].planet_owners = {near_planet: "p1"}
            state.systems["101"].planet_units = {near_planet: {}}
            keys = {item["key"] for item in arborec.bio_pax_inputs(state, pax_registry, "p1")}
            key = f"bio2:000:{home_planet}:101:{near_planet}:mech"
            assert key in keys
            _t39_effect(pax_registry, "bio")(state, pax_registry, "p1", {key: 1})
    finally:
        board_graph.bind_grid_provider(None)
    assert state.systems["101"].planet_units[near_planet]["p1"].get("mech") == 1
    assert not state.systems["000"].planet_units[home_planet].get("p1", {}).get("mech")
    assert "bio" in state.players["p1"].exhausted_technologies


@pax_ruling("C_technology/bioplasmosis/4", "C_technology/bioplasmosis/5")
def test_pax_bioplasmosis_production_discount_needs_a_unit_chain(
    pax_registry: StaticDataRegistry,
) -> None:
    """The -1 production discount applies only when every system on the adjacent path from the
    home system to the production system contains the owner's units."""
    layout = [("000", "19"), ("101", "19"), ("201", "19"), ("301", "19")]

    def build(units_at: set[str]) -> GameState:
        state = _t39_state("arborec", "sol")
        state.players["p1"].technologies = ["bio"]
        state.players["p1"].home_position = "000"
        state.active_system = "201"
        state.tactical_step = TacticalStep.PRODUCTION
        _t39_line_grid(state, layout, pax_registry)
        for position, _system_id in layout:
            planet = _t39_planet(pax_registry, position, state)
            state.systems[position].planet_owners = {planet: "p1"}
            state.systems[position].planet_units = {
                planet: {"p1": {"infantry": 1}} if position in units_at else {},
            }
        return state

    try:
        with bound_registry(pax_registry):
            chained = build({"000", "101", "201"})
            cost = rules_hooks.modify(rules_hooks.POINT_PRODUCTION_COST, chained, "p1", 4.0)
            assert cost == 3.0

            broken = build({"000", "201", "301"})  # 101 empty: the chain is broken
            cost = rules_hooks.modify(rules_hooks.POINT_PRODUCTION_COST, broken, "p1", 4.0)
            assert cost == 4.0

            beyond = build({"000", "101"})  # 201 (the production system) itself holds no unit
            cost = rules_hooks.modify(rules_hooks.POINT_PRODUCTION_COST, beyond, "p1", 4.0)
            assert cost == 4.0
    finally:
        board_graph.bind_grid_provider(None)


@pax_ruling("C_technology/yin-spinner/1", "C_technology/yin-spinner/2")
def test_pax_yin_spinner_places_on_any_controlled_planet_each_production(
    pax_registry: StaticDataRegistry,
) -> None:
    """After each production (however many units), up to 2 infantry may be placed on any planet
    the player controls - including one with no PRODUCTION unit."""
    state = _t39_state("yin", "sol")
    state.players["p1"].technologies = ["yso"]
    state.players["p1"].home_position = "000"
    dock_system = _t39_add(state, "000", "19")
    dock_planet = pax_registry.systems["19"].planets[0]
    dock_system.planet_owners = {dock_planet: "p1"}
    dock_system.planet_units = {dock_planet: {"p1": {"spacedock": 1}}}
    plain_system = _t39_add(state, "101", "26")
    plain_planet = pax_registry.systems["26"].planets[0]
    plain_system.planet_owners = {plain_planet: "p1"}
    plain_system.planet_units = {plain_planet: {}}
    with bound_registry(pax_registry):
        for expected in (2, 3):
            triggers.fire(
                state, GameEvent.UNITS_PRODUCED, Moment.AFTER, subject="p1",
                ctx={"player": "p1"},
            )
            offer = _t39_offer(state, "Yin Spinner", "p1")
            hook = rules_hooks.hook_by_seq(offer.hook_seq)
            assert hook is not None and hook.inputs is not None
            values = [
                option["value"]
                for entry in hook.inputs(state, pax_registry, "p1", offer.ctx)
                for option in entry.get("options", [])
            ]
            assert f"101|{plain_planet}" in values  # a planet without PRODUCTION is offered
            count = 2 if expected == 2 else 1
            state = triggers.accept_offer(
                state, "p1", offer.id, {"where": f"101|{plain_planet}", "count": count},
            )
            assert state.systems["101"].planet_units[plain_planet]["p1"]["infantry"] == expected


@pax_ruling("C_technology/yin-spinner/3")
def test_pax_yin_spinner_commodities_pay_research_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """Commodities count as resources only inside the research payment, never elsewhere."""
    state = _t39_state("yin", "sol")
    state.players["p1"].technologies = ["yso"]
    state.players["p1"].commodities = 2
    state.players["p1"].trade_goods = 1
    with bound_registry(pax_registry):
        def spendable(research: bool) -> int:
            def measure() -> int:
                if research:
                    with spend_scope.research():
                        return int(economy.spendable_trade_goods(state, "p1"))
                return int(economy.spendable_trade_goods(state, "p1"))

            with spend_scope.commodities_as_trade_goods("p1"):
                return measure()

        assert spendable(research=True) == 3
        assert spendable(research=False) == 1


@pax_ruling("C_technology/yin-spinner/4")
def test_pax_yin_spinner_triggers_on_integrated_economy_production(
    pax_registry: StaticDataRegistry,
) -> None:
    """The PAX Integrated Economy ACTION's production triggers Yin Spinner (real API routes)."""
    flow = Flow(pax_registry, "yin", pax=True)
    try:
        position, near = flow.plain_pair()
        flow.set_tile(position, "19")  # Wellon
        flow.set_tile(near, "102")  # Andeara
        planet = flow.planets(position)[0]

        def setup(state: Json) -> None:
            mine = state["players"][flow.me]
            mine["technologies"] = [*mine["technologies"], "sd2", "ie", "yso"]
            mine["strategic_cc"] = 3
            mine["trade_goods"] = 6
            state["systems"][position]["planet_units"][planet] = {flow.me: {"spacedock": 1}}
            state["systems"][position]["planet_owners"][planet] = flow.me
            state["systems"][near]["space_units"] = {flow.me: {"carrier": 1}}

        flow.edit(setup)
        flow.post("/tactical/component-action", {
            "player_id": flow.me,
            "component_id": "ie",
            "params": {
                "unit": f"{position}|{planet}|spacedock",
                "planets": [],
                "trade_goods": 2,
            },
        })
        flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "destroyer", "count": 1}],
            "adjacent": [],
        })
        assert flow.has_offer("Yin Spinner", flow.me)
        offer = flow.offer("Yin Spinner", flow.me)
        where = next(
            item["value"] for item in offer["inputs"][0]["options"]
            if item["value"] == f"{position}|{planet}"
        )
        flow.accept("Yin Spinner", {"where": where, "count": 2})
        state = flow.state()
        assert state["systems"][position]["planet_units"][planet][flow.me]["infantry"] == 2
        assert "ie" in state["players"][flow.me]["exhausted_technologies"]
    finally:
        flow.close()


def _t39_ic_state(pax_registry: StaticDataRegistry) -> GameState:
    """P1 (Sol, IC owner) with two ships in 000; P2 ships in the adjacent 101 and beyond."""
    state = _t39_state("sol", "sol")
    state.players["p1"].technologies = ["ic"]
    state.players["p1"].home_position = "900"
    state.players["p1"].trade_goods = 3
    state.active_system = "000"
    grid = HexGrid()
    layout = [("900", "27"), ("000", "19"), ("101", "19"), ("201", "19")]
    for index, (position, system_id) in enumerate(layout):
        grid.place_system(position, system_id, hex_override=Hex(index - 1, 0, 1 - index))
        _t39_add(state, position, system_id)
    grid.place_system("010", "19", hex_override=Hex(0, 1, -1))
    _t39_add(state, "010", "19")
    grid.build_edges()
    board_graph.bind_grid_provider(lambda: grid)
    state.systems["000"].space_units = {"p1": {"cruiser": 1, "destroyer": 1}}
    state.systems["101"].space_units = {"p2": {"dreadnought": 1, "destroyer": 1, "fighter": 2}}
    state.systems["010"].space_units = {"p2": {"cruiser": 1}}
    state.systems["201"].space_units = {"p2": {"cruiser": 1}}
    home = state.systems["900"]
    home.planet_owners = {"newalbion": "p1", "starpoint": "p1"}
    home.planet_units = {"newalbion": {"p1": {"infantry": 1}}, "starpoint": {}}
    return state


@pax_ruling(
    "C_technology/impulse-core/2", "C_technology/impulse-core/3",
    "C_technology/impulse-core/4", "C_technology/impulse-core/5",
)
def test_pax_impulse_core_hits_one_adjacent_system_assigned_by_its_owner(
    pax_registry: StaticDataRegistry,
) -> None:
    """Outside combat the target player assigns the hits (non-fighters first while able, SUSTAIN
    their choice), all into ONE adjacent system, ships chosen in that system; then free infantry
    (up to the destroyed count) are placed on one controlled home planet."""
    state = _t39_ic_state(pax_registry)
    try:
        with bound_registry(pax_registry):
            effect = _t39_effect(pax_registry, "ic")
            beyond = state.clone()
            with pytest.raises(ValueError):
                effect(beyond, pax_registry, "p1", {
                    "system": "000|201|p2", "ships:cruiser": 1,
                    "planet": "newalbion", "infantry": 1,
                })

            effect(state, pax_registry, "p1", {
                "system": "000|101|p2",
                "ships:cruiser": 1,
                "ships:destroyer": 1,
                "planet": "newalbion",
                "infantry": 2,
            })
            assert state.systems["000"].space_units.get("p1", {}) == {}
            assert "ic" in state.players["p1"].exhausted_technologies
            offer = _t39_offer(state, "Impulse Core", "p2")  # the hit owner assigns
            assert not [o for o in state.pending_offers if o.player_id == "p1"]

            fighter_try = state.clone()
            fighter_offer = _t39_offer(fighter_try, "Impulse Core", "p2")
            with pytest.raises(ValueError, match="non-fighter"):
                triggers.accept_offer(
                    fighter_try, "p2", fighter_offer.id, {"destroy:fighter": 2},
                )

            state = triggers.accept_offer(
                state, "p2", offer.id,
                {"sustain:dreadnought": 1, "destroy:destroyer": 1},
            )
    finally:
        board_graph.bind_grid_provider(None)
    ships = state.systems["101"].space_units.get("p2", {})
    assert ships.get("destroyer", 0) == 0
    assert ships.get("dreadnought") == 1  # sustained, the target's choice
    assert ships.get("fighter") == 2  # untouched while non-fighters could take the hits
    assert state.systems["010"].space_units.get("p2", {}).get("cruiser") == 1
    assert state.systems["201"].space_units.get("p2", {}).get("cruiser") == 1
    home_units = state.systems["900"].planet_units
    assert home_units["newalbion"]["p1"]["infantry"] == 3  # 1 + 2 placed, on one planet only
    assert not home_units["starpoint"].get("p1", {}).get("infantry")
    assert state.players["p1"].trade_goods == 3  # the placement is free


@pax_ruling("C_technology/impulse-core/1")
def test_pax_impulse_core_destroyed_destroyer_makes_no_afb_roll(
    pax_registry: StaticDataRegistry,
) -> None:
    """Used before the Anti-Fighter Barrage rolls, Impulse Core destroys the owner's destroyers,
    so they never roll: on a seed where the intact fleet's combat record shows a destroyer AFB
    entry, the IC clone (same seed, destroyers gone) shows none."""

    def build(seed: int) -> GameState:
        state = _t39_state("sol", "sol")
        state.rng_seed = seed
        state.players["p1"].technologies = ["ic"]
        state.players["p1"].home_position = "900"
        state.active_system = "000"
        state.tactical_step = TacticalStep.SPACE_COMBAT
        grid = HexGrid()
        for index, position in enumerate(["900", "000", "101"]):
            grid.place_system(position, "19", hex_override=Hex(index - 1, 0, 1 - index))
            _t39_add(state, position, "19")
        grid.build_edges()
        state.systems["000"].space_units = {
            "p1": {"destroyer": 3, "fighter": 3},
            "p2": {"fighter": 3, "carrier": 1},
        }
        state.systems["101"].space_units = {"p2": {"cruiser": 3}}
        home = state.systems["900"]
        home.planet_owners = {"wellon": "p1"}
        home.planet_units = {"wellon": {"p1": {"infantry": 1}}}
        combat = ActiveCombat(kind="space", position="000", attacker="p1", defender="p2")
        combat.step = CombatStep.AFB
        state.active_combat = combat
        return state

    grid = HexGrid()
    for index, position in enumerate(["900", "000", "101"]):
        grid.place_system(position, "19", hex_override=Hex(index - 1, 0, 1 - index))
    grid.build_edges()
    try:
        with bound_registry(pax_registry):
            board_graph.bind_grid_provider(lambda: grid)
            for seed in range(1, 120):
                intact = battle.resolve_afb(build(seed), grid, pax_registry)
                intact_combat = intact.active_combat
                assert intact_combat is not None
                if not any(
                    entry.get("baseType") == "destroyer"
                    for entry in intact_combat.afb.get("p1", [])
                ):
                    continue  # this seed's destroyers rolled no hits: nothing to compare
                used = build(seed)
                _t39_effect(pax_registry, "ic")(used, pax_registry, "p1", {
                    "system": "000|101|p2",
                    "ships:destroyer": 3,
                    "planet": "wellon",
                    "infantry": 3,
                })
                assert "destroyer" not in used.systems["000"].space_units.get("p1", {})
                used = _t39_answer(used, "Impulse Core", "p2", {"destroy:cruiser": 3})
                out = battle.resolve_afb(used, grid, pax_registry)
                out_combat = out.active_combat
                assert out_combat is not None
                assert all(
                    entry.get("baseType") != "destroyer"
                    for entry in out_combat.afb.get("p1", [])
                )
                return  # without IC the destroyers rolled hits; with IC they never rolled
    finally:
        board_graph.bind_grid_provider(None)
    pytest.fail("no seed where the intact destroyers roll an AFB hit to compare against")


@pax_ruling("C_technology/instinct-training/1", "C_technology/instinct-training/2")
def test_pax_instinct_training_cancels_sabotage_for_the_exhaust_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Instinct Training cancels a Sabotage through the real API routes, costing only its
    exhaust - no strategy-pool token (the player holds none)."""
    flow = Flow(pax_registry, "xxcha", pax=True)
    try:
        flow.player(lambda p: p["technologies"].append("it"))
        flow.player(lambda p: p.update(strategic_cc=0))
        flow.player(lambda p: p["private"].update(action_cards=["industrial_initiative"]))
        flow.player(lambda p: p["private"].update(action_cards=["sabo1"]), flow.other)
        flow.post("/action-card/play", {
            "player_id": flow.me, "card_id": "industrial_initiative", "params": {},
        })
        flow.post("/action-card/play", {
            "player_id": flow.other, "card_id": "sabo1", "params": {},
        })
        held = flow.state()["held_play"]
        assert held["counter"]["card_id"] == "sabo1"
        flow.use("technology", "it")
        state = flow.state()
        assert state["held_play"]["counter"] is None
        assert state["held_play"]["card_id"] == "industrial_initiative"
        assert "sabo1" in state["decks"]["action_card_discard"]
        me = state["players"][flow.me]
        assert "it" in me["exhausted_technologies"]
        assert me["strategic_cc"] == 0  # no token cost in the PAX version
        flow.finish_hold()
        assert flow.state()["held_play"] is None
    finally:
        flow.close()


@pax_ruling("C_technology/instinct-training/1")
def test_pax_instinct_training_official_clauses_core(
    pax_registry: StaticDataRegistry,
) -> None:
    """The remaining official clauses on the PAX card: a second copy of a canceled card may be
    played, no costs are paid for a canceled card (its variable cost was announced first), and
    the target is announced (and checked) before the cancel with dice rolled only afterwards."""
    from src.core import action_cards, agenda_phase, card_hold, faction_components  # noqa: PLC0415
    from tests.factions.test_xxcha import _agenda_state, _hold_state, _planet  # noqa: PLC0415

    now = 1000.0

    def own(state: GameState, planets: list[str], owner: str = "p2") -> None:
        for index, planet in enumerate(planets):
            state.systems[f"9{index}"] = SystemState(
                position=f"9{index}", system_id="18", planet_owners={planet: owner},
            )
            state.players[owner].controlled_planets.append(planet)

    with bound_registry(pax_registry):
        # Second copy of a canceled card may be played.
        state = _agenda_state(pax_registry)
        state.players["p1"].technologies = ["it"]
        state.players["p2"].private.action_cards = ["veto", "veto3"]
        state.decks.action_card_deck = ["filler"]
        state.decks.action_card_discard = list(card_hold.SABOTAGE_IDS)
        first_agenda = state.agenda.agenda_id if state.agenda else None
        held, _ = action_cards.play_action_card(state, pax_registry, "p2", "veto", {}, now=now)
        cancelled, _ = faction_components.play(held, pax_registry, "p1", "technology", "it")
        assert cancelled.held_play is None and "veto" in cancelled.decks.action_card_discard
        again, _ = action_cards.play_action_card(cancelled, pax_registry, "p2", "veto3", {})
        assert again.agenda is not None and again.agenda.agenda_id != first_agenda

        # Announced variable cost, nothing paid for the canceled card.
        state = _agenda_state(pax_registry)
        state.players["p1"].technologies = ["it"]
        state.players["p2"].trade_goods = 5
        state.players["p2"].private.action_cards = ["bribery"]
        state.decks.action_card_deck = ["filler"]
        state.decks.action_card_discard = list(card_hold.SABOTAGE_IDS)
        rich = next(
            pid for pid, planet in sorted(pax_registry.planets.items())
            if (planet.influence or 0) >= 1
        )
        own(state, [rich])
        state = agenda_phase.abstain(state, pax_registry, "p1")
        state = agenda_phase.cast_vote(state, pax_registry, "p2", "for", [rich])
        held, _ = action_cards.play_action_card(
            state, pax_registry, "p2", "bribery", {"trade_goods": 3}, now=now,
        )
        assert held.held_play is not None and held.held_play.params == {"trade_goods": 3}
        assert held.players["p2"].trade_goods == 5
        cancelled, _ = faction_components.play(held, pax_registry, "p1", "technology", "it")
        assert cancelled.players["p2"].trade_goods == 5

        # Target announced and checked before the cancel; dice only after nobody cancels.
        state = _hold_state(pax_registry)
        state.players["p1"].technologies = ["it"]
        state.players["p2"].private.action_cards = ["plague"]
        target = _planet(pax_registry, "20")
        state.systems["101"].planet_units = {target: {"p1": {"infantry": 3}}}
        with pytest.raises(ValueError):
            action_cards.play_action_card(
                state, pax_registry, "p2", "plague", {"planet": "x"}, now=now,
            )
        held, _ = action_cards.play_action_card(
            state, pax_registry, "p2", "plague", {"planet": target}, now=now,
        )
        assert held.held_play is not None and held.held_play.params == {"planet": target}
        assert held.rng_counter == state.rng_counter
        cancelled, _ = faction_components.play(held, pax_registry, "p1", "technology", "it")
        assert cancelled.rng_counter == state.rng_counter
        assert cancelled.systems["101"].planet_units[target]["p1"]["infantry"] == 3
        resolved = card_hold.resolve(held, pax_registry)
        assert resolved.rng_counter > state.rng_counter


@pax_ruling(
    "C_technology/inheritance-systems/1",
    "C_technology/inheritance-systems/2",
    "C_technology/inheritance-systems/3",
)
def test_pax_inheritance_systems_research_clauses(
    pax_registry: StaticDataRegistry,
) -> None:
    """The paid prerequisite skip: 2 resources separately from (and in addition to) the research
    cost - Minister of Sciences does not waive them; usable for a unit upgrade (Super
    Dreadnought II); usable immediately for a second back-to-back research."""
    from tests.factions.test_l1z1x import _state as _l1z1x_state  # noqa: PLC0415 (shared setup)

    def tech_state() -> GameState:
        state = _l1z1x_state()
        state.players["p1"].technologies = ["is"]
        state.players["p1"].trade_goods = 3
        return state

    def needy_tech(state: GameState) -> str:
        owned = state.players["p1"].technologies
        return next(
            tech.id for tech in technology.tech_pool(state, pax_registry, "p1").values()
            if tech.id not in owned
            and sum(technology.prerequisites(tech).values()) >= 2
            and tech.types
        )

    with bound_registry(pax_registry):
        # /1: separate payment, the reserved planet cannot also pay the research cost.
        state = tech_state()
        tech = needy_tech(state)
        with pytest.raises(ValueError, match="Prerequisites"):
            technology.plan_research(state, pax_registry, "p1", tech, [])
        with pytest.raises(ValueError, match="Spend 2"):
            technology.plan_research(state, pax_registry, "p1", tech, ["paid:is||1"])
        plan = technology.plan_research(state, pax_registry, "p1", tech, ["paid:is|vefutii|0"])
        assert plan.paid_ignore == ("is", ("vefutii",), 0)
        with pytest.raises(ValueError, match="cannot also pay"):
            technology.pay_research(
                state, pax_registry, "p1", 4, ["vefutii"], 2, skip_planets=plan.reserved_planets,
            )
        technology.apply_research(state, "p1", plan)
        assert tech in state.players["p1"].technologies
        assert "is" in state.players["p1"].exhausted_technologies
        assert "vefutii" in state.players["p1"].exhausted_planets
        other = needy_tech(state)
        with pytest.raises(ValueError, match="cannot ignore"):
            technology.plan_research(state, pax_registry, "p1", other, ["paid:is||2"])

        # /1 (Minister): the agenda law waives the research cost, never the separate 2.
        state = tech_state()
        tech = needy_tech(state)
        state.decks.agenda_laws = {"minister_sciences": "p1"}
        assert rules_hooks.permits(rules_hooks.POINT_TECHNOLOGY_SC_FREE, state, "p1")
        with pytest.raises(ValueError, match="Spend 2"):
            technology.plan_research(state, pax_registry, "p1", tech, ["paid:is||0"])
        plan = technology.plan_research(state, pax_registry, "p1", tech, ["paid:is||2"])
        assert plan.paid_ignore == ("is", (), 2)

        # /2: a unit upgrade, Super Dreadnought II itself (PAX generic sdn2).
        state = tech_state()
        state.players["p1"].trade_goods = 2
        assert technology.prerequisites(pax_registry.technologies["sdn2"])
        with pytest.raises(ValueError, match="Prerequisites"):
            technology.plan_research(state, pax_registry, "p1", "sdn2", [])
        plan = technology.plan_research(state, pax_registry, "p1", "sdn2", ["paid:is||2"])
        technology.apply_research(state, "p1", plan)
        assert "sdn2" in state.players["p1"].technologies

        # /3: researched first of two back to back, it works immediately for the second.
        state = _l1z1x_state()
        state.players["p1"].technologies = ["st", "sdn"]
        state.players["p1"].trade_goods = 2
        technology.apply_research(
            state, "p1", technology.plan_research(state, pax_registry, "p1", "is", []),
        )
        assert "is" in state.players["p1"].technologies
        second = next(
            tech.id for tech in technology.tech_pool(state, pax_registry, "p1").values()
            if tech.id not in state.players["p1"].technologies
            and sum(technology.missing_prerequisites(state, pax_registry, "p1", tech).values()) >= 2
        )
        plan = technology.plan_research(state, pax_registry, "p1", second, ["paid:is||2"])
        technology.apply_research(state, "p1", plan)
        assert second in state.players["p1"].technologies


@pax_ruling(
    "C_technology/inheritance-systems/4", "C_technology/inheritance-systems/5",
)
def test_pax_inheritance_systems_second_clause_reads_previous_controller(
    pax_registry: StaticDataRegistry,
) -> None:
    """The invasion clause offers a copy of ONE non-faction, non-upgrade technology of the
    planet's previous controller (never removing it); resolved at Planet Control Gained, it reads
    that previous controller from the window even though Assimilate already replaced the
    structures and the live planet is the attacker's."""
    state = _t39_state("l1z1x", "sol")
    state.players["p1"].technologies = ["is"]
    # sar (non-faction) + dn2 (unit upgrade) + so2 (Sol UNITUPGRADE faction tech) + pm (Hacan's
    # plain, non-upgrade faction technology): only sar may be offered. pm is the case that pins
    # the faction check alone - so2 would also fall to the upgrade check.
    state.players["p2"].technologies = ["sar", "dn2", "so2", "pm"]
    system = _t39_add(state, "000", "19")
    system.planet_owners = {"wellon": "p2"}
    system.planet_units = {"wellon": {"p2": {"pds": 1}, "p1": {"infantry": 1}}}
    state.invasion = InvasionState(
        position="000", attacker="p1", phase=InvasionPhase.ESTABLISH,
        committed={"wellon": {"infantry": 1}}, last_commit={"wellon": {"infantry": 1}},
    )
    state.tactical_step = TacticalStep.INVASION
    with _t39_bound(pax_registry, state):
        control.set_planet_control(state, "000", "wellon", "p1", pax_registry)
        # Assimilate already replaced the structure and the live owner is p1 ...
        assert state.systems["000"].planet_owners["wellon"] == "p1"
        assert state.systems["000"].planet_units["wellon"].get("p1", {}).get("pds") == 1
        # ... yet the offer still reads the previous controller (p2) from the window.
        offer = _t39_offer(state, "Inheritance Systems", "p1")
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        options = hook.inputs(state, pax_registry, "p1", offer.ctx)[0]["options"]
        # Exact list: dn2 (upgrade), so2 (faction upgrade) and pm (plain faction tech) excluded.
        assert [option["value"] for option in options] == ["sar"]
        assert "pm" not in [option["value"] for option in options]
        assert options[0]["meta"]["ref"] == {"kind": "tech", "id": "sar"}
        state = triggers.accept_offer(state, "p1", offer.id, {"technology": "sar"})
    assert "sar" in state.players["p1"].technologies
    assert "sar" in state.players["p2"].technologies  # copy, never removed
    assert "dn2" in state.players["p2"].technologies
    assert "dn2" not in state.players["p1"].technologies
    assert "so2" in state.players["p2"].technologies
    assert "so2" not in state.players["p1"].technologies
    assert "pm" in state.players["p2"].technologies
    assert "pm" not in state.players["p1"].technologies
    assert "is" in state.players["p1"].exhausted_technologies


def _t39_scc_state(pax_registry: StaticDataRegistry) -> GameState:
    """P1 owns SCC; 102 holds P1's cruiser, 105 P1's PDS structure, 103 only P1's cruiser."""
    state = _t39_state("jolnar", "sol")
    state.players["p1"].technologies = ["scc"]
    state.active_player_id = "p1"
    for position in ("102", "103", "105"):
        _t39_add(state, position, "19")
    state.systems["102"].space_units = {"p1": {"cruiser": 1}}
    state.systems["103"].space_units = {"p1": {"cruiser": 1}}
    planet = pax_registry.systems["19"].planets[0]
    state.systems["105"].planet_units = {planet: {"p1": {"pds": 1}}}
    state.systems["105"].planet_owners = {planet: "p1"}
    return state


def _t39_fire_scc(state: GameState, player: str, position: str) -> None:
    triggers.fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject=player,
        ctx={"player": player, "position": position},
    )


@pax_ruling("C_technology/spatial-conduit-cylinders/4")
def test_pax_scc_usable_after_any_players_activation_structures_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX reading: after ANY player's activation the card may be exhausted; each unit system is
    then adjacent to the systems with the owner's STRUCTURES (not merely his units)."""
    state = _t39_scc_state(pax_registry)
    with _t39_bound(pax_registry, state):
        _t39_fire_scc(state, "p2", "102")  # the rival's activation opens the window
        state = _t39_answer(state, "Spatial Conduit Cylinders", "p1", {})
        assert "scc" in state.players["p1"].exhausted_technologies
        extra = rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_EXTRA_ADJACENT, state, "p1", {"position": "102"},
        )
        assert set(extra) == {"105"}  # the structure system, not the unit-only 103


@pax_ruling("C_technology/spatial-conduit-cylinders/2")
def test_pax_scc_pds2_in_connected_system_shoots_the_active_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """The owner's PDS II in a system made adjacent by SCC fires Space Cannon into the active
    system during Space Cannon Offense."""
    from src.core import space_cannon  # noqa: PLC0415 (the offense shooter list)

    state = _t39_scc_state(pax_registry)
    state.players["p1"].technologies.append("pds2")  # PDS II: Deep Space Cannon
    state.active_system = "102"
    state.tactical_step = TacticalStep.SPACE_CANNON
    with _t39_bound(pax_registry, state) as grid:
        _t39_fire_scc(state, "p1", "102")
        state = _t39_answer(state, "Spatial Conduit Cylinders", "p1", {})
        shooters = space_cannon.offense_shooters(state, grid, pax_registry, "p1")
        assert any(s.remote and s.position == "105" for s in shooters)


@pax_ruling("C_technology/spatial-conduit-cylinders/3")
def test_pax_scc_other_players_deep_space_cannon_from_a_unit_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """Another player's Deep Space Cannon unit standing in a system with the SCC owner's unit
    may fire during Space Cannon Offense once SCC makes that system adjacent."""
    from src.core import space_cannon  # noqa: PLC0415 (the offense shooter list)

    state = _t39_scc_state(pax_registry)
    state.players["p2"].technologies = ["pds2"]
    planet = pax_registry.systems["19"].planets[0]
    # P2's PDS II stands in 105, the same system as the owner's PDS (his unit/structure);
    # the active system is 102, holding the owner's cruiser.
    state.systems["105"].planet_units = {planet: {"p1": {"pds": 1}, "p2": {"pds": 1}}}
    state.active_system = "102"
    state.tactical_step = TacticalStep.SPACE_CANNON
    with _t39_bound(pax_registry, state) as grid:
        before = space_cannon.offense_shooters(state, grid, pax_registry, "p2")
        assert not any(s.remote and s.position == "105" for s in before)
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": "102"},
        )
        state = _t39_answer(state, "Spatial Conduit Cylinders", "p1", {})
        shooters = space_cannon.offense_shooters(state, grid, pax_registry, "p2")
        assert any(s.remote and s.position == "105" for s in shooters)


@pax_ruling("C_technology/spatial-conduit-cylinders/1")
def test_pax_scc_usable_without_a_unit_in_the_activated_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """[C] Exhausted after the system is activated and before movement; no unit of the owner
    needs to be in the activated system, so an empty activation offers the card too."""
    state = _t39_scc_state(pax_registry)
    with _t39_bound(pax_registry, state):
        _t39_fire_scc(state, "p1", "103")  # 103 holds the owner's cruiser
        _t39_offer(state, "Spatial Conduit Cylinders", "p1")  # positive control: offer appears
        accepted = _t39_answer(state, "Spatial Conduit Cylinders", "p1", {})
        assert "scc" in accepted.players["p1"].exhausted_technologies
        assert accepted.tactical_moved is False  # exhausted before movement
        empty = state.clone()
        empty.pending_offers = []
        empty.systems["103"].space_units = {}
        _t39_fire_scc(empty, "p1", "103")
        _t39_offer(empty, "Spatial Conduit Cylinders", "p1")  # no unit needed there
        answered = _t39_answer(empty, "Spatial Conduit Cylinders", "p1", {})
        assert "scc" in answered.players["p1"].exhausted_technologies


# ============================================================ T-0653: PAX general tech flows

def test_pax_psychoarchaeology_free_ability_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Psychoarchaeology free ability: exhaust the card and a ready planet to ready an
    exhausted technology (real ``/technology/ability`` route)."""
    flow = Flow(pax_registry, "letnev", pax=True)
    try:
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")  # Wellon (CYBERNETIC)
        flow.ground(position, "wellon", flow.me, {"pds": 1})

        def setup(p: Json) -> None:
            p["technologies"] = [*p["technologies"], "pa", "sdn"]
            p["exhausted_technologies"] = [*p["exhausted_technologies"], "sdn"]
            if "wellon" not in p["controlled_planets"]:
                p["controlled_planets"].append("wellon")

        flow.player(setup)
        form = flow.client.get(
            "/technology/pa/form", params={"player_id": flow.me}
        ).json()
        assert "wellon|sdn" in [
            option["value"]
            for field in form["inputs"]
            for option in field.get("options", [])
        ]
        flow.post("/technology/ability", {
            "actor_id": flow.me, "tech_id": "pa", "params": {"target": "wellon|sdn"},
        })
        state = flow.state()
        mine = state["players"][flow.me]
        assert "wellon" in mine["exhausted_planets"]
        assert "pa" in mine["exhausted_technologies"]
        assert "sdn" not in mine["exhausted_technologies"]
    finally:
        flow.close()


def test_pax_antimass_reroll_offer_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Antimass Deflectors: in a wormhole system, the defender is offered the reroll of the
    attacker's combat dice and accepting exhausts the card (real ``/offers`` route)."""
    flow = Flow(pax_registry, "letnev", pax=True)
    try:
        position, _ = flow.plain_pair()
        flow.set_tile(position, "39")  # Alpha Wormhole
        flow.player(lambda p: p["technologies"].append("amd"), flow.other)
        flow.space(position, flow.me, {"cruiser": 2})
        flow.space(position, flow.other, {"cruiser": 1})
        flow.activate(position)
        flow.to_step("SPACE_COMBAT")
        flow.start_space_combat()
        flow.fight(stop=lambda: flow.has_offer("Antimass Deflectors", flow.other))
        assert flow.has_offer("Antimass Deflectors", flow.other)
        offer = flow.offer("Antimass Deflectors", flow.other)
        values = [
            option["value"]
            for field in offer["inputs"]
            for option in field.get("options", [])
        ]
        assert values
        flow.accept("Antimass Deflectors", {"dice": values[:1]}, pid=flow.other)
        state = flow.state()
        assert "amd" in state["players"][flow.other]["exhausted_technologies"]
    finally:
        flow.close()


def test_pax_light_wave_deflector_offer_and_ready_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Light/Wave Deflector: the activation offers the exhaust (no auto), the exhausted
    movement can pass enemy ships, and after it the ready offer charges 1 resource."""
    flow = Flow(pax_registry, "letnev", pax=True)
    try:
        state = flow.state()
        grid = flow.grid()
        homes = {flow.home, flow.other_home}
        route = next(
            (
                [source, middle, target]
                for source in sorted(state["systems"])
                if source not in homes
                for middle in sorted(grid.neighbors(source))
                if middle in state["systems"] and middle not in homes
                for target in sorted(grid.neighbors(middle))
                if target in state["systems"] and target not in homes and target != source
            ),
            None,
        )
        assert route is not None, "no three-system chain outside the home systems"
        source, middle, target = route
        flow.player(lambda p: p.update(
            technologies=[*p["technologies"], "lwd"], trade_goods=1
        ))
        flow.space(source, flow.me, {"cruiser": 1})
        flow.space(middle, flow.other, {"destroyer": 1})
        flow.clear_space(target)

        flow.activate(target)
        assert flow.has_offer("Light/Wave Deflector", flow.me)
        offer = flow.offer("Light/Wave Deflector", flow.me)
        assert "exhaust" in offer["label"]
        flow.accept("Light/Wave Deflector", {}, pid=flow.me)
        assert "lwd" in flow.state()["players"][flow.me]["exhausted_technologies"]

        faction = flow.state()["players"][flow.me]["faction"]
        flow.post("/tactical/move", {
            "faction": faction,
            "fromPosition": source,
            "ships": [{"baseType": "cruiser", "count": 1}],
            "cargo": [],
            "route": [source, middle, target],
        })
        moved = flow.state()
        assert moved["systems"][target]["space_units"][flow.me]["cruiser"] == 1
        assert flow.has_offer("Light/Wave Deflector", flow.me)
        ready = flow.offer("Light/Wave Deflector", flow.me)
        assert "ready" in ready["label"]
        flow.accept("Light/Wave Deflector", {"planets": [], "trade_goods": 1}, pid=flow.me)
        after = flow.state()
        assert after["players"][flow.me]["trade_goods"] == 0
        assert "lwd" not in after["players"][flow.me]["exhausted_technologies"]
    finally:
        flow.close()


def test_pax_light_wave_deflector_foreign_ship_pass_without_exhaust_is_422(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX LWD: a ready card alone does not let a fleet pass foreign ships; declining the
    exhaust offer leaves the route through the foreign-ship system refused with 422."""
    flow = Flow(pax_registry, "letnev", pax=True)
    try:
        state = flow.state()
        grid = flow.grid()
        homes = {flow.home, flow.other_home}
        route = next(
            (
                [source, middle, target]
                for source in sorted(state["systems"])
                if source not in homes
                for middle in sorted(grid.neighbors(source))
                if middle in state["systems"] and middle not in homes
                for target in sorted(grid.neighbors(middle))
                if target in state["systems"] and target not in homes and target != source
            ),
            None,
        )
        assert route is not None, "no three-system chain outside the home systems"
        source, middle, target = route
        flow.player(lambda p: p.update(
            technologies=[*p["technologies"], "lwd"], trade_goods=1
        ))
        flow.space(source, flow.me, {"cruiser": 1})
        flow.space(middle, flow.other, {"destroyer": 1})
        flow.clear_space(target)

        flow.activate(target)
        assert flow.has_offer("Light/Wave Deflector", flow.me)
        flow.decline_all()  # the card stays ready: no permission for this movement
        faction = flow.state()["players"][flow.me]["faction"]
        refused = flow.post("/tactical/move", {
            "faction": faction,
            "fromPosition": source,
            "ships": [{"baseType": "cruiser", "count": 1}],
            "cargo": [],
            "route": [source, middle, target],
        }, ok=False)
        assert refused.status_code == 422
        after = flow.state()
        assert after["systems"][source]["space_units"][flow.me]["cruiser"] == 1
        assert after["systems"][target]["space_units"].get(flow.me, {}).get("cruiser", 0) == 0
    finally:
        flow.close()
