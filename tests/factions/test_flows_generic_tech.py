"""Generic technologies through the real API (T-0308).

One scenario per interactive clause of a technology that is not a faction technology. Today:
Predictive Intelligence's end-of-turn command-token redistribution, the "pools" offer card of
the decision-window sweep (no ``@covers`` - it is already ruling-tested), plus the technologies
the compliance sweep listed as untested (T-0432): Bio-Stims, Dacxive Animators, Infantry II,
Space Dock II, War Sun and both live Magen Defense Grid versions, through the real API.
"""

from __future__ import annotations

from functools import partial

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def test_predictive_intelligence_redistributes_command_tokens_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """A ready Predictive Intelligence owner ends the turn and accepts a redistribution.

    The offer is the pools card (inputs keyed tactical / fleet / strategic); accepting exhausts
    the card and moves one token from the strategy to the tactic pool, keeping the fleet pool -
    and with it the fleet-pool window - untouched.
    """
    flow = Flow(registry, "sol")
    try:
        flow.player(lambda p: p["technologies"].append("pi"))
        position, _ = flow.plain_pair()
        flow.activate(position)
        flow.decline_all()
        flow.end_turn()

        assert flow.has_offer("Predictive Intelligence", flow.me)
        offer = flow.offer("Predictive Intelligence", flow.me)
        assert [item["key"] for item in offer["inputs"]] == [
            "tactical", "fleet", "strategic"
        ]

        before = flow.state()["players"][flow.me]
        tactical = int(before["tactical_cc"])
        fleet = int(before["fleet_cc"])
        strategic = int(before["strategic_cc"])
        assert strategic >= 1  # a token leaves the strategic pool, never the fleet pool
        flow.accept("Predictive Intelligence", {
            "tactical": tactical + 1, "fleet": fleet, "strategic": strategic - 1,
        })

        after = flow.state()["players"][flow.me]
        assert (int(after["tactical_cc"]), int(after["fleet_cc"])) == (
            tactical + 1, fleet
        )
        assert int(after["strategic_cc"]) == strategic - 1
        assert "pi" in after["exhausted_technologies"]
    finally:
        flow.close()


def _offer_present(flow: Flow, name: str, pid: str) -> bool:
    """``fight(stop=...)`` predicate bound per seed iteration (ruff B023 / mypy safe)."""
    return flow.has_offer(name, pid)


def _append_controlled(planet: str, p: Json) -> None:
    """God-Mode helper: ``planet`` joins the player's controlled list (see test below)."""
    p["controlled_planets"].append(planet)


def _facts(flow: Flow) -> list[Json]:
    """Activity facts from ``/history/activity`` (what the feed shows the table)."""
    feed = flow.client.get("/history/activity").json()
    return [f for e in feed["entries"] for f in e["activity"]["facts"]]


def _infantry_on(flow: Flow, planet: str) -> int:
    """My infantry count on ``planet`` wherever on the board it currently stands."""
    return sum(
        system["planet_units"].get(planet, {}).get(flow.me, {}).get("infantry", 0)
        for system in flow.state()["systems"].values()
    )


@covers("technologies:bs")
def test_bio_stims_offer_at_turn_end_readies_another_technology(
    registry: StaticDataRegistry,
) -> None:
    """Bio-Stims (assets): at the end of your turn, exhaust it to ready another technology.

    Setup mirrors ``tests/test_offers.py``: Predictive Intelligence exhausted, Bio-Stims ready.
    The offer must name ``tech:pi`` as the only technology target and accepting exhausts bs.
    """
    flow = Flow(registry, "letnev")
    try:
        def setup(p: Json) -> None:
            p["technologies"] = [*p["technologies"], "bs", "pi"]
            p["exhausted_technologies"] = ["pi"]

        flow.player(setup)
        position, _ = flow.plain_pair()
        flow.activate(position)
        flow.decline_all()
        flow.end_turn()

        assert flow.has_offer("Bio-Stims", flow.me)
        offer = flow.offer("Bio-Stims", flow.me)
        targets = [o["value"] for item in offer["inputs"] for o in item.get("options", [])]
        assert targets == ["tech:pi"]  # the only target, as the docstring above says
        flow.accept("Bio-Stims", {"target": "tech:pi"}, pid=flow.me)
        after = flow.state()["players"][flow.me]
        assert "pi" not in after["exhausted_technologies"]
        assert "bs" in after["exhausted_technologies"]
        facts = _facts(flow)
        assert any(
            f["type"] == "tech_exhausted" and f["value"] == "bs" and f["player_id"] == flow.me
            for f in facts
        )
        assert any(
            f["type"] == "tech_readied" and f["value"] == "pi" and f["player_id"] == flow.me
            for f in facts
        )
    finally:
        flow.close()


@covers("technologies:dxa")
def test_dacxive_animators_replaces_a_won_ground_combats_infantry(
    registry: StaticDataRegistry,
) -> None:
    """Dacxive Animators (assets): after you win a ground combat, place 1 infantry there.

    ``me`` invades with 4 infantry against 1; the offer appears only after the win (seed hunt
    keeps the scenario deterministic - a lost combat proves nothing about the card).
    """
    for seed in range(1, 25):
        flow = Flow(registry, "letnev")
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            flow.player(lambda p: p["technologies"].append("dxa"))
            planet = flow.ground_combat(attackers=4, defenders=1)
            flow.fight(stop=partial(_offer_present, flow, "Dacxive", flow.me))
            if not flow.has_offer("Dacxive", flow.me):
                continue
            before = _infantry_on(flow, planet)
            flow.accept("Dacxive", {}, pid=flow.me)
            after = _infantry_on(flow, planet)
            assert after == before + 1
            return
        finally:
            flow.close()
    pytest.fail("no seed produced a Dacxive offer after a won ground combat")


@covers("technologies:inf2")
def test_infantry_two_on_card_units_return_home_at_turn_start(
    registry: StaticDataRegistry,
) -> None:
    """Infantry II (assets): units on the card are placed on a home planet at your next turn.

    The destroyed-roll half is ruling-tested (``tests/test_offers.py``); here the turn-start
    placement offer is answered through the API and the unit lands on the chosen planet.
    """
    unit = registry.units["infantry2"]
    assert unit.combat_hits_on == 7  # assets: Combat 7 (Infantry I is 8)
    flow = Flow(registry, "letnev")
    try:
        def setup(p: Json) -> None:
            p["technologies"].append("inf2")
            p["infantry_ii_on_card"] = 1

        flow.player(setup)
        planets = flow.planets(flow.home)
        assert len(planets) >= 2
        target = planets[1]
        before = flow.state()["systems"][flow.home]["planet_units"][target][flow.me]["infantry"]
        flow.other_turn()
        flow.pass_and_end(flow.other)  # my next turn starts: placement offer
        if flow.has_offer("Infantry II", flow.me):
            flow.accept("Infantry II", {"planet_1": target}, pid=flow.me)
        state = flow.state()
        assert state["players"][flow.me]["infantry_ii_on_card"] == 0
        after = state["systems"][flow.home]["planet_units"][target][flow.me]["infantry"]
        assert after == before + 1
    finally:
        flow.close()


@covers("technologies:sd2")
def test_space_dock_two_production_is_resources_plus_four(
    registry: StaticDataRegistry,
) -> None:
    """Space Dock II (assets, official): PRODUCTION = resources + 4 of its planet.

    Wellon has 1 resource (assets), so the dock's production limit is 1 + 4 = 5: producing
    6 units is refused at the production endpoint and 5 units go through (the engine counts
    units against the limit, ``production.py``). The ruling corpus point ``space-dock-ii/1``
    stays as it is (T-0417); numbers here come from the registry text.
    """
    card = registry.technologies["sd2"]
    assert "4 more" in (card.text or "")
    unit = registry.units["spacedock2"]
    assert unit.production_value == "+4"
    flow = Flow(registry, "letnev")
    try:
        def setup(p: Json) -> None:
            p["technologies"].append("sd2")
            p["trade_goods"] = 20

        flow.player(setup)
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")  # Wellon, 1 resource
        planet = flow.planets(position)[0]
        flow.ground(position, planet, flow.me, {"spacedock": 1})
        res = registry.planets[planet].resources
        flow.activate(position)
        flow.to_step("PRODUCTION")
        refused = flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "fighter", "count": res + 5, "zone": "space"}],
        }, ok=False)  # 6 units > res + 4 = 5
        assert refused.status_code == 422, refused.text
        flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "fighter", "count": res + 4, "zone": "space"}],
        })  # exactly the limit
        space = flow.state()["systems"][position]["space_units"][flow.me]
        assert space.get("fighter") == res + 4
    finally:
        flow.close()


@covers("technologies:ws")
def test_war_sun_technology_unlocks_war_sun_production(
    registry: StaticDataRegistry,
) -> None:
    """War Sun (assets): Cost 12, Combat 3(x3), Move 2, Capacity 6 - producible with ``ws``.

    Letnev's home (Arc Prime 4 + Wren Terra 2 resources) with a Space Dock II on each planet
    produces (4+4) + (2+4) = 14, enough for the 12-cost war sun; without ``ws`` the unit is
    not in the pool at all (asserted in the anti-vacuity run, T-0432 Result).
    """
    unit = registry.units["warsun"]
    assert (unit.cost, unit.combat_hits_on, unit.combat_die_count) == (12.0, 3, 3)
    assert (unit.move_value, unit.capacity_value) == (2, 6)
    flow = Flow(registry, "letnev")
    try:
        def setup(p: Json) -> None:
            p["technologies"] = [*p["technologies"], "ws", "sd2"]
            p["trade_goods"] = 20

        flow.player(setup)

        def docks(s: Json) -> None:
            for planet in flow.planets(flow.home):
                s["systems"][flow.home]["planet_units"][planet] = {flow.me: {"spacedock": 1}}
                s["systems"][flow.home]["planet_owners"][planet] = flow.me

        flow.edit(docks)
        # Pre-exhaust the home planets so the auto-payment cannot spend them instead of TG.
        flow.player(lambda p: p.update(exhausted_planets=flow.planets(flow.home)))
        flow.activate(flow.home)
        flow.to_step("PRODUCTION")
        flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "warsun", "count": 1, "zone": "space"}],
        })
        space = flow.state()["systems"][flow.home]["space_units"][flow.me]
        assert space.get("warsun") == 1
        assert flow.state()["players"][flow.me]["trade_goods"] == 8
    finally:
        flow.close()


def _invade_tile19(
    flow: Flow, mine: dict[str, int], theirs: dict[str, int],
    my_structures: dict[str, int] | None = None,
) -> tuple[str, str]:
    """``me`` lands ``mine`` from a carrier on the rival's Wellon holding ``theirs``.

    ``my_structures`` are placed on the combat planet first (coexisting with the defender):
    Magen Defense Grid needs a structure of its owner on that planet.
    """
    position, _ = flow.plain_pair()
    flow.set_tile(position, "19")
    planet = flow.planets(position)[0]
    flow.ground(position, planet, flow.other, theirs)
    if my_structures:
        flow.ground(position, planet, flow.me, my_structures, owner=False)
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
    return position, planet


@covers("technologies:md")
def test_magen_omega_omega_hit_at_ground_combat_start(registry: StaticDataRegistry) -> None:
    """Magen Defense Grid ΩΩ (assets): a structure on the planet produces 1 hit at combat start.

    C_technology: the owner chooses the target; the victim assigns that one hit first. The
    structure here is a space dock - a structure (assets) that is not itself a PLANETARY
    SHIELD unit, so the hit proves the official structure-based wording, and the single
    ``target`` field proves exactly one hit is produced.
    """
    flow = Flow(registry, "letnev")
    try:
        flow.player(lambda p: p["technologies"].append("md"))
        position, planet = _invade_tile19(
            flow, {"infantry": 4}, {"infantry": 3}, {"spacedock": 1}
        )
        assert flow.has_offer("Magen Defense Grid", flow.me)
        offer = flow.offer("Magen Defense Grid", flow.me)
        assert [item["key"] for item in offer["inputs"]] == ["target"]
        flow.accept("Magen Defense Grid", {"target": "infantry"}, pid=flow.me)
        flow.assign_auto()
        defenders = flow.state()["systems"][position]["planet_units"][planet][flow.other]
        assert defenders.get("infantry", 0) == 2  # the Magen hit, before any roll
    finally:
        flow.close()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    from src.core import variants

    return StaticDataRegistry(content_set=variants.PAX)


@covers("pax:technologies:md")
def test_pax_magen_shield_units_produce_hits(pax_registry: StaticDataRegistry) -> None:
    """Magen Defense Grid (PAX assets): each PLANETARY SHIELD unit on the planet produces 1 hit.

    Two of the owner's PDS stand on the invaded planet, so the offer carries ``target_1``
    and ``target_2`` - two hits, unlike the official reading (one per structure presence,
    proved by the sibling test above with a space dock). Both hits land before any roll.
    """
    flow = Flow(pax_registry, "letnev", pax=True)
    try:
        flow.player(lambda p: p["technologies"].append("md"))
        position, planet = _invade_tile19(
            flow, {"infantry": 4}, {"infantry": 3}, {"pds": 2}
        )
        assert flow.has_offer("Magen Defense Grid", flow.me)
        offer = flow.offer("Magen Defense Grid", flow.me)
        assert [item["key"] for item in offer["inputs"]] == ["target_1", "target_2"]
        flow.accept(
            "Magen Defense Grid",
            {"target_1": "infantry", "target_2": "infantry"},
            pid=flow.me,
        )
        flow.assign_auto()
        defenders = flow.state()["systems"][position]["planet_units"][planet][flow.other]
        assert defenders.get("infantry", 0) == 1  # both shield-unit hits, before any roll
    finally:
        flow.close()


@covers("pax:technologies:x89c4")
def test_pax_x89_prevention_offer_in_ground_combat(pax_registry: StaticDataRegistry) -> None:
    """X-89 Bacterial Weapon (PAX assets, clause 2): half of the destroyed ground forces survive.

    The defender owns the card; accepting the offer in a ground combat shrinks the hits the
    defender must assign and exhausts the card (same moment as ``test_flows_pax_tech``,
    credited here for the sweep's PAX row).
    """
    flow = Flow(pax_registry, "muaat", pax=True)
    try:
        flow.player(lambda p: p["technologies"].append("x89c4"), flow.other)
        _invade_tile19(flow, {"infantry": 4}, {"infantry": 3})
        flow.fight(stop=lambda: flow.has_offer("half of the destroyed", flow.other))
        assert flow.has_offer("half of the destroyed", flow.other)
        other_faction = flow.state()["players"][flow.other]["faction"]
        before = int(flow.battle()["pendingHits"].get(other_faction, 0))
        assert before > 0
        flow.accept("half of the destroyed", pid=flow.other)
        after = int(flow.battle()["pendingHits"].get(other_faction, 0))
        # Exact clause: half of the destroyed forces, rounded up, are not destroyed.
        assert after == before - -(-before // 2)
        assert "x89c4" in flow.state()["players"][flow.other]["exhausted_technologies"]
    finally:
        flow.close()


def _superseded_originals(registry: StaticDataRegistry, winner_id: str) -> list[str]:
    """Superseded printings of ``winner_id``'s card, derived from the declarations."""
    from src.core import technology

    pool = technology.generic_pool(registry)
    assert winner_id in pool
    base = technology._base_name(pool[winner_id].name)
    return sorted(
        tech_id
        for tech_id in technology.superseded_technology_ids()
        if tech_id in registry.technologies
        and technology._base_name(registry.technologies[tech_id].name) == base
    )


def _assert_superseded_never_dealt(registry: StaticDataRegistry, winner_id: str) -> None:
    """T-0508: no game path deals a superseded original; the winner is dealt instead.

    Proven against a real game (Flow): the original is absent from the pool and
    the research tree web-data offers, cannot be researched or gained, and the
    central grant refuses it - while the winning printing sits in the pool/tree
    and can be gained. (Its combat effect is covered by the sibling tests:
    ``test_magen_omega_omega_hit_at_ground_combat_start`` and
    ``test_official_x89_omega_omega_doubles_bombardment_and_exhausts_planet``.)
    """
    from src.core import technology
    from src.core.game_state import GameState

    originals = _superseded_originals(registry, winner_id)
    assert originals, winner_id  # the declarations really supersede something
    flow = Flow(registry, "letnev")
    try:
        state = GameState.model_validate(flow.state())
        pool_ids = set(technology.generic_pool(registry))
        tree_ids = {row["id"] for row in technology.tree_view(state, registry, flow.me)}
        owned_lists = [
            tech
            for player in flow.client.get(
                "/api/public/game/g/web-data"
            ).json()["playerData"]
            for tech in player.get("techs", [])
        ]
        for original in originals:
            assert original not in pool_ids
            assert original not in tree_ids  # not offered in the research window
            assert original not in owned_lists  # not in the web-data tech lists
            with pytest.raises(ValueError, match="not in your technology deck"):
                technology.plan_research(state, registry, flow.me, original, [])
            with pytest.raises(ValueError, match="not in your technology deck"):
                technology.gain_technology(state, registry, flow.me, original)
            with pytest.raises(ValueError, match="replaced by a newer printing"):
                technology.grant_technology(state.clone(), flow.me, original)
        assert winner_id in pool_ids
        assert winner_id in tree_ids
        gained = technology.gain_technology(state, registry, flow.me, winner_id)
        assert winner_id in gained.players[flow.me].technologies
    finally:
        flow.close()


def test_superseded_magen_originals_are_never_dealt(registry: StaticDataRegistry) -> None:
    """Magen ΩΩ (``md``) replaced the base and Ω printings; only ``md`` is dealt."""
    _assert_superseded_never_dealt(registry, "md")


def test_superseded_x89_originals_are_never_dealt(registry: StaticDataRegistry) -> None:
    """X-89 ΩΩ (``x89c4``) replaced the base and Ω printings; only ``x89c4`` is dealt."""
    _assert_superseded_never_dealt(registry, "x89c4")


@covers("pax:technologies:dxa")
def test_pax_dacxive_replaces_destroyed_infantry(pax_registry: StaticDataRegistry) -> None:
    """Dacxive Animators (PAX assets differ): infantry destroyed on a planet is replaced there.

    The PAX text triggers on destruction, not only on winning: an invasion where the
    attacker's infantry dies opens the offer mid-combat; accepting puts 1 infantry back.
    """
    assert "after 1 of your infantry" in (pax_registry.technologies["dxa"].text or "").lower()
    for seed in range(1, 25):
        flow = Flow(pax_registry, "sol", pax=True)
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            flow.player(lambda p: p["technologies"].append("dxa"))
            position, planet = _invade_tile19(flow, {"infantry": 3}, {"infantry": 2})
            flow.fight(stop=partial(_offer_present, flow, "Dacxive", flow.me))
            if not flow.has_offer("Dacxive", flow.me):
                continue
            # The PAX trigger is destruction mid-combat, not the win: the combat is still
            # running, a defender still stands, and one of my 3 landed infantry is gone.
            combat = flow.state().get("active_combat") or {}
            assert combat and combat.get("step") != "DONE"
            defenders = flow.state()["systems"][position]["planet_units"][planet][
                flow.other
            ]
            assert defenders.get("infantry", 0) > 0
            assert _infantry_on(flow, planet) < 3
            before = _infantry_on(flow, planet)
            flow.accept("Dacxive", {}, pid=flow.me)
            assert _infantry_on(flow, planet) == before + 1
            return
        finally:
            flow.close()
    pytest.fail("no seed made PAX Dacxive offer a replacement")


@covers("pax:technologies:inf2")
def test_pax_infantry_two_captured_units_return_at_turn_start(
    pax_registry: StaticDataRegistry,
) -> None:
    """Infantry II (PAX assets differ): captured infantry returns at your turn start.

    Destinations are home planets (or a war sun's space area); the offer field is
    ``infantry_1`` with ``"<position>|<planet>"`` values.
    """
    assert "capture it" in (pax_registry.technologies["inf2"].text or "")
    flow = Flow(pax_registry, "letnev", pax=True)
    try:
        def setup(p: Json) -> None:
            p["technologies"].append("inf2")
            p["infantry_ii_on_card"] = 1

        flow.player(setup)
        target = flow.planets(flow.home)[0]

        def home_infantry() -> int:
            return int(
                flow.state()["systems"][flow.home]["planet_units"][target][
                    flow.me
                ].get("infantry", 0)
            )

        before = home_infantry()
        flow.other_turn()
        flow.pass_and_end(flow.other)  # my turn starts: captured placement offer
        if flow.has_offer("Infantry II", flow.me):
            flow.accept(
                "Infantry II",
                {"infantry_1": f"{flow.home}|{target}"},
                pid=flow.me,
            )
        state = flow.state()
        assert state["players"][flow.me]["infantry_ii_on_card"] == 0
        assert home_infantry() == before + 1
    finally:
        flow.close()


@covers("pax:technologies:sd2")
def test_pax_space_dock_two_production_is_resources_plus_five(
    pax_registry: StaticDataRegistry,
) -> None:
    """Space Dock II (PAX assets differ): PRODUCTION = resources + 5 of its planet.

    Wellon has 1 resource, so the PAX limit is 6: 7 units refused, 6 go through.
    """
    assert "5 more" in (pax_registry.technologies["sd2"].text or "")
    flow = Flow(pax_registry, "letnev", pax=True)
    try:
        def setup(p: Json) -> None:
            p["technologies"].append("sd2")
            p["trade_goods"] = 20

        flow.player(setup)
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")  # Wellon, 1 resource
        planet = flow.planets(position)[0]
        flow.ground(position, planet, flow.me, {"spacedock": 1})
        res = pax_registry.planets[planet].resources
        flow.activate(position)
        flow.to_step("PRODUCTION")
        refused = flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "fighter", "count": res + 6, "zone": "space"}],
        }, ok=False)  # 7 units > res + 5
        assert refused.status_code == 422, refused.text
        flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "fighter", "count": res + 5, "zone": "space"}],
        })
        space = flow.state()["systems"][position]["space_units"][flow.me]
        assert space.get("fighter") == res + 5
    finally:
        flow.close()


@covers("technologies:x89c4")
def test_official_x89_omega_omega_doubles_bombardment_and_exhausts_planet(
    registry: StaticDataRegistry,
) -> None:
    """X-89 Bacterial Weapon ΩΩ (official assets differ from PAX): bombardment hits double
    and every bombarded planet is exhausted.

    One hitting die becomes 2 pending hits (seed hunt for exactly that), and after assigning
    them the target planet sits in its owner's exhausted list - no other rule exhausts it.
    """
    assert "double the hits" in (registry.technologies["x89c4"].text or "").lower()
    for seed in range(1, 40):
        flow = Flow(registry, "letnev")
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            flow.player(lambda p: p["technologies"].append("x89c4"))
            position, _ = flow.plain_pair()
            flow.set_tile(position, "19")
            planet = flow.planets(position)[0]
            flow.ground(position, planet, flow.other, {"infantry": 3})
            # God-Mode sets the owner but not the stale controlled_planets list the
            # exhaust hook reads; a real control gain would have appended it.
            flow.player(partial(_append_controlled, planet), flow.other)
            flow.space(position, flow.me, {"dreadnought": 2})
            flow.activate(position)
            flow.to_step("INVASION")
            if flow.state()["invasion"] is None:
                flow.post("/tactical/invasion/begin")
            if flow.client.get("/tactical/invasion").json().get("phase") != "BOMBARDMENT":
                continue
            flow.post("/tactical/invasion/bombard", {"assignments": [
                {"baseType": "dreadnought", "planet": planet, "count": 2},
            ]})
            pending = flow.client.get("/tactical/invasion").json()["bombard"]["pending"]
            if not pending or int(pending[0]["hits"]) != 2:
                continue  # exactly one die hit, doubled
            flow.post("/tactical/invasion/bombard/assign", {
                "planet": planet, "faction": pending[0]["defender"],
                "destroy": [{"baseType": "infantry", "count": 2}],
            })
            defenders = flow.state()["systems"][position]["planet_units"][planet][flow.other]
            assert defenders.get("infantry", 0) == 1
            owner = flow.state()["systems"][position]["planet_owners"][planet]
            assert planet in flow.state()["players"][owner]["exhausted_planets"]
            return
        finally:
            flow.close()
    pytest.fail("no seed produced exactly one doubled X-89 ΩΩ bombardment hit")
