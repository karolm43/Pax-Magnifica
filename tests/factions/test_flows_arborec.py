"""Arborec — scenariusze przez prawdziwe API (dostępność dla gracza, RULES.md 62.5)."""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers

LODOR = "26"  # kafel z jedną planetą (Lodor) - rzadka mapa startowa nie ma planet poza domami


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@covers("abilities:mitosis")
def test_mitosis_decyzja_na_starcie_statusu(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")
    planet = flow.planets(flow.home)[0]
    before = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]
    flow.to_status()
    # Mitosis albo (gdy jest piechota) zamiana na Letani Behemoth - wybór gracza.
    assert flow.has_offer("Mitosis")
    flow.accept("Mitosis", {"mitosis": f"inf|{flow.home}|{planet}"})
    after = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]
    assert after["infantry"] == before["infantry"] + 1
    # RULES.md 64.5: the note names the system where the infantry sprouted.
    notes = [n for n in flow.state()["ability_notes"] if n["component"] == "abilities:mitosis"]
    assert notes and notes[-1]["position"] == flow.home
    assert notes[-1]["units"] == {"infantry": 1}  # RULES.md 64.5


@covers("technologies:bio")
def test_bioplasmosis_na_koniec_statusu(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")
    neighbor = flow.neighbor_of(flow.home)
    flow.set_tile(neighbor, LODOR)
    flow.ground(neighbor, "lodor", flow.me, {"infantry": 1})
    flow.player(lambda p: p["technologies"].append("bio"))
    flow.to_status()
    flow.decline_all()  # Mitosis na starcie statusu
    for offer in flow.offers():
        flow.accept(offer["name"], {"mitosis": f"inf|{flow.home}|{flow.planets(flow.home)[0]}"})
    flow.finish_status()
    assert flow.has_offer("Bioplasmosis"), flow.offers()


@covers("technologies:lw2")
def test_letani_warrior_ii_wraca_na_poczatku_tury(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")

    def card(p: Json) -> None:
        p["technologies"].append("lw2")
        p["infantry_ii_on_card"] = 1

    flow.player(card)
    planet = flow.planets(flow.home)[0]
    before = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"]
    flow.other_turn()
    flow.pass_and_end(flow.other)
    after = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"]
    assert after == before + 1 or flow.has_offer("Infantry II")


@covers("leaders:arborecagent")
def test_letani_ospha_akcja_i_decyzja_wlasciciela(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")
    position, _ = flow.plain_pair()
    flow.space(position, flow.other, {"destroyer": 1})
    assert flow.playable()["arborecagent"]["playable"]
    flow.use("leader", "arborecagent", {"ship": f"{flow.other}|{position}|destroyer"})
    assert flow.has_offer("Letani Ospha", flow.other)


@covers("leaders:arboreccommander")
def test_dirzuga_rophal_po_cudzej_aktywacji(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")
    flow.player(lambda p: p["leader_states"].update(arboreccommander="unlocked"))
    flow.other_turn()
    flow.post("/tactical/activate", {"position": flow.home})
    assert flow.has_offer("Dirzuga")


@covers("leaders:arborechero")
def test_ultrasonic_emitter_jako_akcja(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")
    flow.player(lambda p: p["leader_states"].update(arborechero="unlocked"))
    assert flow.playable()["arborechero"]["playable"], flow.playable()["arborechero"]["reason"]
    flow.use("leader", "arborechero", {"systems": [flow.home]})
    assert flow.state()["production_grant"] is not None


@covers("units:arborec_flagship")
def test_duha_menaimon_po_aktywacji(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")
    position, _ = flow.plain_pair()
    flow.space(position, flow.me, {"flagship": 1})
    flow.activate(position)
    assert flow.has_offer("Duha Menaimon")


@covers("promissory_notes:stymie")
def test_stymie_po_ruchu_do_systemu_posiadacza(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")
    note = flow.give_note("stymie", flow.other)
    source, target = flow.plain_pair()
    flow.space(source, flow.me, {"cruiser": 1})
    flow.space(target, flow.other, {"destroyer": 1})
    flow.activate(target)
    flow.move(source, target, {"cruiser": 1})
    row = flow.notes_playable(flow.other)[note]
    assert row["playable"], row["reason"]


@covers("breakthroughs:arborecbt")
def test_psychospore_jako_akcja(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "arborec")

    def setup(s: Json) -> None:
        s["players"][flow.me]["breakthrough_unlocked"] = True
        s["systems"][flow.home]["command_tokens"] = [flow.me]

    flow.edit(setup)
    assert flow.playable()["arborecbt"]["playable"], flow.playable()["arborecbt"]["reason"]


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    from src.core import variants

    return StaticDataRegistry(content_set=variants.PAX)


@covers("pax:leaders:arboreccommander")
def test_pax_dirzuga_reduces_the_cost_to_one(pax_registry: StaticDataRegistry) -> None:
    flow = Flow(pax_registry, "arborec", pax=True)
    flow.player(lambda p: p.update(
        leader_states={**p["leader_states"], "arboreccommander": "unlocked"}, trade_goods=5
    ))
    flow.other_turn()
    flow.post("/tactical/activate", {"position": flow.home})
    offer = flow.offer("Dirzuga")
    assert offer["label"] == "Dirzuga Rophal: produce 1 unit (cost 1)"
    flow.accept("Dirzuga")
    grant = flow.state()["production_grant"]
    assert grant is not None and grant["cost_override"] == 1
    flow.post("/tactical/produce", {"faction": flow.me, "orders": [
        {"baseType": "cruiser", "count": 1, "zone": "space"},
    ], "spend": {"planets": [], "trade_goods": 1}})
    assert flow.state()["players"][flow.me]["trade_goods"] == 4  # paid the reduced cost of 1


# ------------------------------------------------------------------ PAX technologies (T-0114)


@covers("pax:technologies:bio")
def test_pax_bioplasmosis_moves_ground_forces_and_structures(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Bioplasmosis ACTION: a mech and a structure move to another planet of the player."""
    flow = Flow(pax_registry, "arborec", pax=True)
    flow.player(lambda p: p["technologies"].append("bio"))
    position, _ = flow.plain_pair()
    flow.set_tile(position, "27")  # New Albion + Starpoint
    flow.ground(position, "newalbion", flow.me, {"mech": 1, "pds": 1})
    flow.ground(position, "starpoint", flow.me, {})
    flow.post("/tactical/component-action", {
        "player_id": flow.me,
        "component_id": "bio",
        "params": {
            f"bio2:{position}:newalbion:{position}:starpoint:mech": 1,
            f"bio2:{position}:newalbion:{position}:starpoint:pds": 1,
        },
    })
    landed = flow.state()["systems"][position]["planet_units"]["starpoint"][flow.me]
    assert landed == {"mech": 1, "pds": 1}
    assert "bio" in flow.state()["players"][flow.me]["exhausted_technologies"]


# ------------------------------------------------------------------ PAX mechs (T-0116)


def test_pax_letani_behemoth_cannot_be_transported(pax_registry: StaticDataRegistry) -> None:
    """PAX Letani Behemoth: a move that tries to pick it up from its planet is refused (422) while
    its neighbour infantry rides along."""
    flow = Flow(pax_registry, "arborec", pax=True)
    target, source = flow.plain_pair()
    flow.set_tile(source, "26")
    planet = flow.planets(source)[0]
    flow.ground(source, planet, flow.me, {"mech": 1, "infantry": 1})
    flow.space(source, flow.me, {"carrier": 1})
    flow.activate(target)
    flow.decline_all()
    flow.to_step("MOVEMENT")
    refused = flow.client.post("/tactical/move", json={
        "faction": "arborec", "fromPosition": source,
        "ships": [{"baseType": "carrier", "count": 1}],
        "cargo": [{"baseType": "mech", "count": 1, "fromZone": planet}],
        "route": [source, target],
    })
    assert refused.status_code == 422 and "transported" in refused.text
    flow.move(source, target, {"carrier": 1},
              [{"baseType": "infantry", "count": 1, "fromZone": planet}])
    assert flow.state()["systems"][source]["planet_units"][planet][flow.me] == {"mech": 1}
