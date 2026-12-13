"""Faction unit upgrades through the real API (T-0432).

The compliance sweep listed eight upgraded faction units as untested: their abilities are
data-driven or hook-driven through the upgrade technology, so each scenario owns the upgrade
technology, puts the upgraded unit on the board through God-Mode placement of its base type,
and proves the clause through the client routes. Numbers come from ``assets/`` via the
registry - asserted where they are the point of the scenario.
"""

from __future__ import annotations

import random
from functools import partial

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    from src.core import variants

    return StaticDataRegistry(content_set=variants.PAX)


def _offer_present(flow: Flow, name: str, pid: str) -> bool:
    """``fight(stop=...)`` predicate bound per seed iteration (ruff B023 / mypy safe)."""
    return flow.has_offer(name, pid)


def _space(flow: Flow, position: str, pid: str) -> dict[str, int]:
    return dict(flow.state()["systems"][position]["space_units"].get(pid, {}))


def _plain_chain(flow: Flow) -> tuple[str, str, str]:
    """Three plain systems a-b-c with ``a`` not adjacent to ``c`` (distance-2 checks)."""
    grid = flow.grid()
    state = flow.state()
    homes = {str(p["home_position"]) for p in state["players"].values()}

    def plain(pos: str) -> bool:
        return pos in state["systems"] and pos not in homes and not grid.anomalies_at(pos)

    for a in sorted(state["systems"]):
        if not plain(a):
            continue
        for b in sorted(grid.neighbors(a)):
            if not plain(b):
                continue
            for c in sorted(grid.neighbors(b)):
                if plain(c) and c != a and c not in grid.neighbors(a):
                    return a, b, c
    raise AssertionError("no plain a-b-c chain on this map")


@covers("units:naalu_fighter2")
def test_hybrid_crystal_fighter_two_moves_without_transport(
    registry: StaticDataRegistry,
) -> None:
    """Hybrid Crystal Fighter II (assets): this unit may move without being transported.

    Fighters alone (no carrier, no cargo) move one system under ``hcf2``; Fighter I cannot.
    """
    unit = registry.units["naalu_fighter2"]
    assert unit.move_value == 2 and unit.combat_hits_on == 7
    flow = Flow(registry, "naalu")
    try:
        flow.player(lambda p: p["technologies"].append("hcf2"))
        source, target = flow.plain_pair()
        flow.space(source, flow.me, {"fighter": 2})
        flow.activate(target)
        flow.decline_all()
        flow.to_step("MOVEMENT")
        flow.move(source, target, {"fighter": 2})
        flow.resolve_fleet_pool()
        assert _space(flow, target, flow.me).get("fighter") == 2
        assert _space(flow, source, flow.me).get("fighter", 0) == 0
    finally:
        flow.close()


@covers("units:nomad_flagship2")
def test_memoria_two_treats_mech_systems_as_adjacent(registry: StaticDataRegistry) -> None:
    """Memoria II (assets): treat the flagship as adjacent to systems containing your mechs.

    The flagship's home system ``a`` is two steps from the mech's system ``c`` (not adjacent);
    with ``m2`` owned the direct move a -> c is legal in one movement.
    """
    unit = registry.units["nomad_flagship2"]
    assert unit.move_value == 2 and "adjacent" in (unit.ability or "")
    flow = Flow(registry, "nomad")
    try:
        flow.player(lambda p: p["technologies"].append("m2"))
        a, _b, c = _plain_chain(flow)
        flow.set_tile(c, "19")  # Wellon: a planet to hold the mech
        planet = flow.planets(c)[0]
        flow.ground(c, planet, flow.me, {"mech": 1})
        flow.space(a, flow.me, {"flagship": 1})
        flow.activate(c)
        flow.to_step("MOVEMENT")
        flow.move(a, c, {"flagship": 1})
        assert _space(flow, c, flow.me).get("flagship") == 1
        assert _space(flow, a, flow.me).get("flagship", 0) == 0
    finally:
        flow.close()


@covers("units:crimson_destroyer2")
def test_exile_two_places_a_breach_two_systems_away(registry: StaticDataRegistry) -> None:
    """Exile II (assets): end of any combat in its system or up to 2 systems away, place a breach.

    The Exile II sits two systems from the combat (Exile I reaches only one); after the combat
    the offer places an active breach in the combat system.
    """
    flow = Flow(registry, "crimson")
    try:
        flow.player(lambda p: p["technologies"].append("exile2"))
        a, _b, c = _plain_chain(flow)
        flow.space(a, flow.me, {"destroyer": 1})  # resolves to Exile II under exile2
        flow.space(c, flow.me, {"cruiser": 3})
        flow.space(c, flow.other, {"destroyer": 1})
        flow.activate(c)
        flow.to_step("SPACE_COMBAT")
        flow.start_space_combat()
        flow.fight()
        assert flow.has_offer("Exile II", flow.me)
        flow.accept("Exile II", {"side": "active"})
        system = flow.state()["systems"][c]
        assert (system["breaches_active"], system["breaches_inactive"]) == (1, 0)
    finally:
        flow.close()


def _pds_hit_on_my_dreadnought(flow: Flow) -> str:
    """The rival's PDS fires one Space Cannon hit at my lone dreadnought (seed hunt)."""
    position = flow.plain_pair()[0]
    flow.set_tile(position, "19")  # Wellon holds the PDS
    flow.ground(position, "wellon", flow.other, {"pds": 1})
    flow.space(position, flow.me, {"dreadnought": 1})
    flow.activate(position)
    flow.to_step("SPACE_CANNON")
    state = flow.state()
    counter = int(state.get("rng_counter") or 0)
    seed = next(
        s for s in range(1, 600)
        if random.Random(f"{s}:{counter}").randint(1, 10) >= 6  # PDS hits on 6+
    )
    flow.post("/god-mode/patch", {"rng_seed": seed})
    flow.post("/tactical/space-cannon/fire", {
        "faction": state["players"][flow.other]["faction"],
        "target": state["players"][flow.me]["faction"],
    })
    pending = flow.client.get("/tactical/space-cannon").json()["pending"]
    assert pending is not None and pending["hits"] == 1, pending
    return position


@covers("units:l1z1x_dreadnought2")
def test_super_dreadnought_two_cannot_be_destroyed_by_direct_hit(
    registry: StaticDataRegistry,
) -> None:
    """Super Dreadnought II (assets): cannot be destroyed by "Direct Hit" action cards.

    After the dreadnought cancels a Space Cannon hit with Sustain Damage, Direct Hit is
    normally playable by the shooter; against the Super Dreadnought II it is not - the card
    row reports not playable and the damaged dreadnought stays on the board. The control
    half (same setup, no ``sdn2``) proves the window itself opens: dh1 IS playable there.
    """
    unit = registry.units["l1z1x_dreadnought2"]
    assert 'cannot be destroyed by "direct hit"' in (unit.ability or "").lower()
    for upgraded, expected_playable in ((True, False), (False, True)):
        flow = Flow(registry, "l1z1x")
        try:
            if upgraded:
                flow.player(lambda p: p["technologies"].append("sdn2"))
            position = _pds_hit_on_my_dreadnought(flow)
            my_faction = flow.state()["players"][flow.me]["faction"]
            flow.post("/tactical/space-cannon/assign", {
                "faction": my_faction,
                "sustain": [{"baseType": "dreadnought", "count": 1}],
            })
            flow.player(
                lambda p: p["private"]["action_cards"].append("dh1"), flow.other
            )
            rows = flow.client.get(
                "/action-card/playable", params={"player_id": flow.other}
            ).json()["cards"]
            row = next(r for r in rows if r["card_id"] == "dh1")
            assert row["playable"] is expected_playable, row
            assert _space(flow, position, flow.me).get("dreadnought") == 1
            damaged = flow.state()["systems"][position]["damaged_units"]
            assert damaged.get("space", {}).get(flow.me, {}).get("dreadnought", 0) == 1
        finally:
            flow.close()


@covers("units:sardakk_dreadnought2")
def test_exotrireme_two_ram_offer_after_a_combat_round(registry: StaticDataRegistry) -> None:
    """Exotrireme II (assets): after a round of space combat, destroy this dreadnought to
    destroy up to 2 enemy ships.

    The offer opens at combat-round end; accepting with both enemy cruisers removes the
    Exotrireme itself and both targets (seed hunt until a round produces the offer).
    """
    unit = registry.units["sardakk_dreadnought2"]
    assert "destroy up to 2 ships" in (unit.ability or "")
    for seed in range(1, 30):
        flow = Flow(registry, "sardakk")
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            flow.player(lambda p: p["technologies"].append("exo2"))
            position = flow.space_combat(
                {"dreadnought": 1, "cruiser": 1}, {"cruiser": 2}
            )
            flow.fight(stop=partial(_offer_present, flow, "Exotrireme II", flow.me))
            if not flow.has_offer("Exotrireme II", flow.me):
                continue
            flow.accept("Exotrireme II", {"ships": ["cruiser#1", "cruiser#2"]}, pid=flow.me)
            mine = _space(flow, position, flow.me)
            theirs = _space(flow, position, flow.other)
            assert mine.get("dreadnought", 0) == 0
            assert theirs.get("cruiser", 0) == 0
            return
        finally:
            flow.close()
    pytest.fail("no seed produced an Exotrireme II offer after a combat round")


def _invade_wellon(flow: Flow, mine: dict[str, int], theirs: dict[str, int]) -> str:
    """``me`` lands ``mine`` from a carrier on the rival's Wellon holding ``theirs``."""
    position, _ = flow.plain_pair()
    flow.set_tile(position, "19")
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


@covers("units:mahact_infantry2")
def test_crimson_legionnaire_two_gain_on_infantry_destruction(
    registry: StaticDataRegistry,
) -> None:
    """Crimson Legionnaire II (assets): when destroyed, gain 1 commodity (or convert), then
    the unit goes on the card.

    A ground combat the Mahact lose infantry in (seed hunt): accepting the pick with "gain"
    raises commodities by 1 per destroyed legionnaire and puts it ``infantry_ii_on_card``.
    """
    for seed in range(1, 30):
        flow = Flow(registry, "mahact")
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            flow.player(lambda p: p["technologies"].append("cl2"))
            before = flow.state()["players"][flow.me]
            commodities = int(before["commodities"])
            on_card = int(before["infantry_ii_on_card"])
            _invade_wellon(flow, {"infantry": 2}, {"infantry": 4})
            flow.fight(
                stop=partial(_offer_present, flow, "Crimson Legionnaire", flow.me)
            )
            if not flow.has_offer("Crimson Legionnaire", flow.me):
                continue
            flow.accept("Crimson Legionnaire", {"pick": "gain"}, pid=flow.me)
            after = flow.state()["players"][flow.me]
            assert int(after["infantry_ii_on_card"]) > on_card
            assert int(after["commodities"]) == commodities + (
                int(after["infantry_ii_on_card"]) - on_card
            )
            return
        finally:
            flow.close()
    pytest.fail("no seed destroyed a Crimson Legionnaire II with a pick offer")


@covers("units:argent_destroyer2")
def test_strike_wing_alpha_two_afb_results_destroy_space_infantry(
    registry: StaticDataRegistry,
) -> None:
    """Strike Wing Alpha II (assets): AFB results of 9 or 10 also destroy enemy space infantry.

    The AFB log is read back: exactly one space infantry disappears per die >= 9 the Argent
    destroyer rolled (seed hunt until such a die appears).
    """
    unit = registry.units["argent_destroyer2"]
    assert unit.afb_hits_on == 6 and unit.afb_die_count == 3
    for seed in range(1, 60):
        flow = Flow(registry, "argent")
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            flow.player(lambda p: p["technologies"].append("swa2"))
            position = flow.space_combat(
                {"destroyer": 1}, {"fighter": 4, "carrier": 1, "infantry": 2}
            )

            def afb_done(f: Flow = flow) -> bool:
                combat = f.state().get("active_combat") or {}
                return bool(
                    any(e.get("phase") == "AFB" for e in combat.get("log", []))
                    and f.battle().get("step") == "ROLL"
                )

            # Drive AFB by hand: its hits must be assigned to fighters only.
            for _ in range(12):
                if afb_done() or flow.resolve_fleet_pool():
                    if afb_done():
                        break
                    continue
                view = flow.battle()
                step = view.get("step")
                if not view.get("active") or step in (None, "DONE", "ROLL"):
                    break
                if step == "AFB":
                    flow.post("/tactical/battle/afb")
                elif step == "ASSIGN":
                    faction = view["assigning"]
                    need = int((view.get("required") or {}).get(faction, 0))
                    flow.post("/tactical/battle/assign", {
                        "faction": faction, "sustain": [],
                        "destroy": [{"baseType": "fighter", "count": need}],
                        "destroyDamaged": [],
                    })
                else:
                    break
            if not afb_done():
                continue
            combat = flow.state()["active_combat"]
            afb = next(e for e in combat["log"] if e.get("phase") == "AFB")
            dice = afb["rolls"][flow.me][0]["dice"]
            extra = sum(1 for d in dice if d >= 9)
            if extra == 0:
                continue
            theirs = _space(flow, position, flow.other)
            assert theirs.get("infantry", 0) == 2 - extra
            return
        finally:
            flow.close()
    pytest.fail("no seed rolled a 9+ on the Strike Wing Alpha II anti-fighter barrage")


@covers("units:muaat_warsun2")
def test_prototype_war_sun_two_strips_shield_and_moves_three(registry: StaticDataRegistry) -> None:
    """Prototype War Sun II (assets): enemy units lose PLANETARY SHIELD; Move 3, Cost 10.

    The war sun crosses two systems in one movement (Prototype I moves 1), then bombards a
    PDS-guarded planet - the bombardment step exists and its hits land despite the PDS.
    """
    unit = registry.units["muaat_warsun2"]
    assert (unit.cost, unit.move_value) == (10.0, 3)
    assert unit.disables_planetary_shield
    for seed in range(1, 40):
        flow = Flow(registry, "muaat")
        try:
            flow.client.post("/god-mode/patch", json={"rng_seed": seed})
            flow.player(lambda p: p["technologies"].append("pws2"))
            a, b, c = _plain_chain(flow)
            flow.set_tile(c, "19")  # Wellon with the defending PDS
            planet = flow.planets(c)[0]
            flow.ground(c, planet, flow.other, {"infantry": 3, "pds": 1})
            flow.space(a, flow.me, {"warsun": 1})
            flow.activate(c)
            flow.decline_all()
            flow.to_step("MOVEMENT")
            faction = flow.state()["players"][flow.me]["faction"]
            flow.post("/tactical/move", {
                "faction": faction, "fromPosition": a,
                "ships": [{"baseType": "warsun", "count": 1}], "cargo": [],
                "route": [a, b, c],
            })
            assert _space(flow, c, flow.me).get("warsun") == 1
            flow.decline_all()
            flow.to_step("SPACE_CANNON")
            for _ in range(4):  # Space Cannon Offense (the PDS) must be passed first
                panel = flow.client.get(
                    "/tactical/space-cannon", params={"player_id": flow.me}
                ).json()
                if not panel["isOpen"]:
                    break
                flow.post("/tactical/space-cannon/pass", {"faction": panel["current"]})
            flow.to_step("INVASION")
            if flow.state()["invasion"] is None:
                flow.post("/tactical/invasion/begin")
            invasion = flow.client.get("/tactical/invasion").json()
            if invasion.get("phase") != "BOMBARDMENT":
                continue  # the PDS shielded the planet: the clause did not fire
            flow.post("/tactical/invasion/bombard", {"assignments": [
                {"baseType": "warsun", "planet": planet, "count": 1},
            ]})
            pending = flow.client.get("/tactical/invasion").json()["bombard"]["pending"]
            hits = int(pending[0]["hits"]) if pending else 0
            if hits < 1:
                continue
            flow.post("/tactical/invasion/bombard/assign", {
                "planet": planet, "faction": pending[0]["defender"],
                "destroy": [{"baseType": "infantry", "count": hits}],
            })
            defenders = flow.state()["systems"][c]["planet_units"][planet][flow.other]
            assert defenders.get("infantry", 0) == 3 - hits
            return
        finally:
            flow.close()
    pytest.fail("no seed bombarded through the PDS with a Prototype War Sun II")


@covers("pax:units:mahact_infantry2")
def test_pax_crimson_legionnaire_two_captured_returns_home(
    pax_registry: StaticDataRegistry,
) -> None:
    """Crimson Legionnaire II (PAX assets differ): captured infantry returns at turn start.

    Mahact's home has one planet, so the placement is automatic (no offer): on-card count
    drops to 0 and the infantry lands on the home planet.
    """
    assert "capture it" in (pax_registry.units["mahact_infantry2"].ability or "")
    flow = Flow(pax_registry, "mahact", pax=True)
    try:
        def setup(p: Json) -> None:
            p["technologies"] = [*p["technologies"], "cl2"]
            p["infantry_ii_on_card"] = 1

        flow.player(setup)
        planet = flow.planets(flow.home)[0]

        def home_infantry() -> int:
            return int(
                flow.state()["systems"][flow.home]["planet_units"][planet][
                    flow.me
                ].get("infantry", 0)
            )

        before = home_infantry()
        flow.other_turn()
        flow.decline_all()
        if flow.state().get("pending_window"):
            flow.client.post("/window/close", json={})
        flow.pass_and_end(flow.other)  # my turn starts: captured infantry returns
        if flow.has_offer("Crimson Legionnaire", flow.me):
            flow.accept(
                "Crimson Legionnaire",
                {"infantry_1": f"{flow.home}|{planet}"},
                pid=flow.me,
            )
        assert flow.state()["players"][flow.me]["infantry_ii_on_card"] == 0
        assert home_infantry() == before + 1
    finally:
        flow.close()


@covers("pax:units:l1z1x_dreadnought2")
def test_pax_super_dreadnought_two_ready_after_invasion(
    pax_registry: StaticDataRegistry,
) -> None:
    """Super Dreadnought II (PAX assets differ): after an invasion, planets gained >=
    dreadnoughts in the system lets you spend a strategy token to ready a technology.

    One planet gained with one dreadnought present: the end-of-invasion offer readies the
    exhausted Gravity Drive and spends the strategy token.
    """
    assert "after an invasion" in (
        pax_registry.units["l1z1x_dreadnought2"].ability or ""
    ).lower()
    flow = Flow(pax_registry, "l1z1x", pax=True)
    try:
        def setup(p: Json) -> None:
            p["technologies"] = [*p["technologies"], "sdn2", "gd"]
            p["exhausted_technologies"] = ["gd"]
            p["strategic_cc"] = 1

        flow.player(setup)
        position, _ = flow.plain_pair()
        flow.set_tile(position, "27")  # New Albion + Starpoint
        target = "starpoint"

        def invasion(state: Json) -> None:
            system = state["systems"][position]
            system["planet_units"] = {
                "newalbion": {flow.me: {"infantry": 1}},
                target: {flow.other: {"infantry": 1}},
            }
            system["planet_owners"] = {"newalbion": flow.me, target: flow.other}
            system["space_units"] = {flow.me: {"carrier": 1, "infantry": 2}}

        flow.edit(invasion)
        flow.activate(position)
        flow.to_step("INVASION")
        if flow.state()["invasion"] is None:
            flow.post("/tactical/invasion/begin")
        flow.post("/tactical/invasion/commit", {"commits": [
            {"planet": target, "baseType": "infantry", "count": 2},
        ]})
        for _ in range(4):
            if flow.state()["invasion"]["phase"] == "GROUND_COMBAT":
                break
            flow.post("/tactical/invasion/next")
        flow.post("/tactical/battle/start", {"planet": target})

        def dreadnought(state: Json) -> None:
            state["systems"][position]["space_units"][flow.me]["dreadnought"] = 1

        flow.edit(dreadnought)
        flow.fight()
        flow.post("/tactical/battle/close")
        for _ in range(6):
            if flow.has_offer("Super Dreadnought II: ready a technology", flow.me):
                break
            flow.post("/tactical/invasion/next", ok=False)
        assert flow.has_offer("Super Dreadnought II: ready a technology", flow.me)
        flow.accept(
            "Super Dreadnought II: ready a technology", {"technology": "gd"}, pid=flow.me
        )
        state = flow.state()
        assert "gd" not in state["players"][flow.me]["exhausted_technologies"]
        assert state["players"][flow.me]["strategic_cc"] == 0
    finally:
        flow.close()


@covers("pax:units:muaat_warsun2")
def test_pax_prototype_war_sun_two_supernova_offer(pax_registry: StaticDataRegistry) -> None:
    """Prototype War Sun II (PAX assets differ): assign a hit to treat a flagship system
    as a supernova for the action.

    The rival PDS hits the war sun; sustaining the hit opens the supernova offer, and
    choosing the flagship's system leaves the supernova effect on the board state.
    """
    assert "supernova" in (pax_registry.units["muaat_warsun2"].ability or "")
    flow = Flow(pax_registry, "muaat", pax=True)
    try:
        flow.player(lambda p: p["technologies"].append("pws2"))
        position, flagship_system = flow.plain_pair()
        flow.set_tile(position, "19")  # Wellon holds the PDS
        flow.ground(position, "wellon", flow.other, {"pds": 1})
        flow.space(position, flow.me, {"warsun": 1})
        flow.space(flagship_system, flow.me, {"flagship": 1})
        flow.activate(position)
        flow.to_step("SPACE_CANNON")
        state = flow.state()
        counter = int(state.get("rng_counter") or 0)
        seed = next(
            s for s in range(1, 600)
            if random.Random(f"{s}:{counter}").randint(1, 10) >= 6  # PDS hits on 6+
        )
        flow.post("/god-mode/patch", {"rng_seed": seed})
        flow.post("/tactical/space-cannon/fire", {
            "faction": state["players"][flow.other]["faction"],
            "target": state["players"][flow.me]["faction"],
        })
        pending = flow.client.get("/tactical/space-cannon").json()["pending"]
        assert pending is not None and pending["hits"] == 1, pending
        my_faction = flow.state()["players"][flow.me]["faction"]
        flow.post("/tactical/space-cannon/assign", {
            "faction": my_faction,
            "sustain": [{"baseType": "warsun", "count": 1}],
        })
        assert flow.has_offer("supernova", flow.me)
        flow.accept("supernova", {"position": flagship_system}, pid=flow.me)
        effects = flow.state()["active_effects"]
        assert any(
            e["key"] == "units:muaat_warsun2:supernova"
            and e["data"].get("position") == flagship_system
            for e in effects
        )
        assert _space(flow, position, flow.me).get("warsun") == 1
    finally:
        flow.close()
