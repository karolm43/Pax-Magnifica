"""Sardakk N'orr — scenariusze przez prawdziwe API (dostępność dla gracza, RULES.md 62.1)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers
from tests.test_pax_ruling_coverage import pax_ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@covers("leaders:sardakkagent")
def test_tro_na_koniec_tury_gra_czeka_na_decyzje(registry: StaticDataRegistry) -> None:
    """End turn w trakcie akcji: oferta T'ro wyskakuje, tura czeka, decyzja stawia piechotę."""
    flow = Flow(registry, "sardakk")
    flow.activate(flow.home)
    flow.end_turn()
    assert flow.state()["active_player_id"] == flow.me
    flow.accept("T'ro")
    planet = flow.planets(flow.home)[0]
    before = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"]
    decision = flow.offer("place 2 infantry")
    flow.accept(decision["label"], {"planet": planet})
    after = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"]
    assert after == before + 2


@covers("leaders:sardakkhero")
def test_bohater_sam_wyskakuje_po_ruchu(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "sardakk")
    flow.player(lambda p: p["leader_states"].update(sardakkhero="unlocked"))
    source, target = flow.plain_pair()
    flow.space(source, flow.me, {"cruiser": 1})
    flow.activate(target)
    assert f"{flow.me}:sardakkhero" not in flow.available()
    flow.move(source, target, {"cruiser": 1})
    assert f"{flow.me}:sardakkhero" in flow.available()
    flow.use("leader", "sardakkhero")
    assert flow.state()["tactical_step"] == "INVASION"


@covers("leaders:sardakkcommander")
def test_ghom_sekkus_sam_wyskakuje_przy_ladowaniu(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "sardakk")
    flow.player(lambda p: p["leader_states"].update(sardakkcommander="unlocked"))
    target = flow.invade_own_home()
    assert flow.state()["invasion"]["phase"] == "COMMIT"
    assert f"{flow.me}:sardakkcommander" in flow.available()
    source = flow.planets(flow.home)[1]
    flow.use("leader", "sardakkcommander", {f"src:{flow.home}:{source}": f"infantry>{target}"})
    assert flow.state()["invasion"]["committed"]


@covers("promissory_notes:tekklar")
def test_tekklar_legion_na_poczatku_walki_naziemnej(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "sardakk")
    note = flow.give_note("tekklar", flow.other)
    flow.ground_combat()
    row = flow.notes_playable(flow.other)[note]
    assert row["playable"], row["reason"]
    flow.play_note(flow.other, note)


@covers("technologies:exo2")
def test_exotrireme_oferta_po_rundzie(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "sardakk")
    flow.player(lambda p: p["technologies"].append("exo2"))
    source, _ = flow.plain_pair()
    flow.space(source, flow.me, {"dreadnought": 3})
    flow.space(source, flow.other, {"dreadnought": 3})
    flow.activate(source)
    flow.to_step("SPACE_COMBAT")
    flow.start_space_combat()
    flow.fight(stop=lambda: flow.has_offer("Exotrireme"))
    assert flow.has_offer("Exotrireme")
    ships = flow.offer("Exotrireme")["inputs"][0]["options"][:1]
    flow.accept("Exotrireme", {"ships": [o["value"] for o in ships]})
    # RULES.md 64.5: the note names the system the ram happened in.
    notes = [n for n in flow.state()["ability_notes"] if n["component"] == "technologies:exo2"]
    assert notes and notes[-1]["position"] == source


@covers("breakthroughs:sardakkbt")
def test_norr_supremacy_po_wygranej(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "sardakk")
    flow.player(lambda p: p.update(breakthrough_unlocked=True))
    source, _ = flow.plain_pair()
    flow.space(source, flow.me, {"dreadnought": 3})
    flow.space(source, flow.other, {"destroyer": 1})
    flow.activate(source)
    flow.to_step("SPACE_COMBAT")
    flow.start_space_combat()
    flow.fight(stop=lambda: flow.has_offer("Supremacy"))
    assert flow.has_offer("Supremacy")


# ------------------------------------------------------------------ PAX leaders B (T-0118)


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    from src.core import variants

    return StaticDataRegistry(content_set=variants.PAX)


@covers("leaders:sardakkagent")
def test_pax_tro_removes_the_command_token_instead(pax_registry: StaticDataRegistry) -> None:
    """PAX T'ro: instead of placing 2 infantry, remove fleet-pool tokens' worth of infantry."""
    flow = Flow(pax_registry, "sardakk", pax=True)
    flow.clear_space(flow.home)
    planet = flow.planets(flow.home)[0]
    flow.ground(flow.home, planet, flow.me, {"infantry": 1})
    flow.player(lambda p: p.update(fleet_cc=1))
    flow.activate(flow.home)
    flow.end_turn()
    flow.accept("T'ro")
    decision = flow.offer("T'ro")
    params: Json = {"choice": "remove"}
    remove_input = next(
        (row for row in decision["inputs"] if row["key"] == "remove"), None
    )
    if remove_input is not None:
        params["remove"] = [remove_input["options"][0]["value"]]
    flow.accept("T'ro", params)
    system = flow.state()["systems"][flow.home]
    assert flow.me not in system["command_tokens"]


@covers("leaders:sardakkhero")
def test_pax_shval_returns_ships_at_once(pax_registry: StaticDataRegistry) -> None:
    flow = Flow(pax_registry, "sardakk", pax=True)
    flow.player(lambda p: p["leader_states"].update(sardakkhero="unlocked"))
    source, target = flow.plain_pair()
    flow.space(source, flow.me, {"cruiser": 1})
    flow.activate(target)
    flow.move(source, target, {"cruiser": 1})
    flow.use("leader", "sardakkhero")
    state = flow.state()
    assert state["tactical_step"] == "INVASION"
    assert state["systems"][target]["space_units"].get(flow.me, {}).get("cruiser", 0) == 0


@covers("leaders:sardakkhero")
@pax_ruling("C_leaders/sh-val-harbinger/6")
def test_pax_shval_hits_split_between_the_defenders_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """The defender assigns the produced hits across their ground forces on several planets."""
    flow = Flow(pax_registry, "sardakk", pax=True)
    flow.player(lambda p: p["leader_states"].update(sardakkhero="unlocked"))
    source, target = flow.plain_pair()
    flow.set_tile(target, "27")  # New Albion + Starpoint
    first, second = flow.planets(target)
    flow.ground(target, first, flow.other, {"infantry": 2})
    flow.ground(target, second, flow.other, {"infantry": 2})
    flow.space(source, flow.me, {"cruiser": 2})
    flow.activate(target)
    flow.move(source, target, {"cruiser": 2})
    flow.use("leader", "sardakkhero", {"defender": flow.other})
    offer = flow.offer("Sh'val", pid=flow.other)
    assert offer["mandatory"]
    params = {
        f"destroy:{first}:infantry": 1,
        f"destroy:{second}:infantry": 1,
    }
    flow.accept("Sh'val", params, pid=flow.other)
    state = flow.state()
    assert state["systems"][target]["planet_units"][first][flow.other]["infantry"] == 1
    assert state["systems"][target]["planet_units"][second][flow.other]["infantry"] == 1


# ------------------------------------------------------------------ PAX technologies (T-0114)


def test_pax_valkyrie_commits_from_planets(pax_registry: StaticDataRegistry) -> None:
    """PAX Valkyrie Particle Weave clause 1: after the first commit, one more ground force."""
    flow = Flow(pax_registry, "sardakk", pax=True)
    flow.player(lambda p: p["technologies"].append("vpw"))
    position, _ = flow.plain_pair()
    flow.set_tile(position, "27")  # New Albion + Starpoint

    def invasion(s: Json) -> None:
        system = s["systems"][position]
        system["planet_units"] = {
            "newalbion": {flow.me: {"infantry": 2}},
            "starpoint": {flow.other: {"infantry": 1}},
        }
        system["planet_owners"] = {"newalbion": flow.me, "starpoint": flow.other}
        system["space_units"] = {flow.me: {"carrier": 1, "infantry": 1}}

    flow.edit(invasion)
    flow.activate(position)
    flow.decline_all()
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": "starpoint", "baseType": "infantry", "count": 1},
    ]})
    assert f"{flow.me}:vpw" in flow.available()
    flow.use("technology", "vpw", {
        f"src:{position}:newalbion": "infantry>starpoint",
        f"src:{position}:starpoint": "none",
    })
    state_invasion = flow.state()["invasion"]
    assert state_invasion["committed"]["starpoint"]["infantry"] == 2


# ------------------------------------------------------------------ PAX mechs (T-0116)


def _lose_the_carrier(position: str, player: str) -> Callable[[Json], None]:
    def edit(state: Json) -> None:
        state["systems"][position]["space_units"][player].pop("carrier")

    return edit


def test_pax_valkyrie_stays_on_the_ships_after_the_space_combat(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Valkyrie Exoskeleton: after a space combat the mech in the space area does not count
    against capacity while the Sardakk still has ships there. The carrier is lost after the combat
    (God-Mode edit), so the mech is over capacity: the official game removes it when the action
    moves on, the PAX card keeps it until the invasion is over."""
    for registry, pax in ((StaticDataRegistry(), False), (pax_registry, True)):
        flow = Flow(registry, "sardakk", pax=pax)
        position, near = flow.plain_pair()
        flow.set_tile(position, "26")  # a planet to invade
        flow.space(near, flow.me, {"carrier": 1, "cruiser": 2, "mech": 1})
        flow.space(position, flow.other, {"destroyer": 1})
        flow.activate(position)
        flow.decline_all()
        flow.to_step("MOVEMENT")
        flow.move(near, position, {"carrier": 1, "cruiser": 2},
                  [{"baseType": "mech", "count": 1, "fromZone": "space"}])
        flow.to_step("SPACE_COMBAT")
        flow.start_space_combat()
        flow.fight()
        flow.edit(_lose_the_carrier(position, flow.me))
        flow.post("/tactical/step/next")
        state = flow.state()
        mine = state["systems"][position]["space_units"].get(flow.me, {})
        assert mine.get("cruiser", 0) > 0, "the Sardakk won with ships left"
        assert (mine.get("mech", 0) == 1) is pax, (pax, mine)
        # PAX: the mech is still there to land; official: nothing left to invade with.
        assert (state["tactical_step"] == "INVASION") is pax, state["tactical_step"]
        flow.close()
