"""The Deepwrought Scholarate - scenarios through the real API (availability, RULES.md 62.26)."""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers

VEFUTII = "vefutii"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _game(registry: StaticDataRegistry) -> Flow:
    """New game with the two starting researches answered."""
    flow = Flow(registry, "deepwrought")
    for _ in range(2):
        offer = flow.offer("starting research")
        flow.accept("starting research", {"technology": offer["inputs"][0]["options"][0]["value"]})
    return flow


def _player(flow: Flow, pid: str | None = None) -> Json:
    return flow.state()["players"][pid or flow.me]  # type: ignore[no-any-return]


def _planet_system(flow: Flow, owner: str | None = None) -> tuple[str, str]:
    """A neighbour of the home turned into Vefutii (the sparse test map has few planets)."""
    position = flow.neighbor_of(flow.home)
    flow.set_tile(position, "20")
    if owner is not None:
        flow.ground(position, VEFUTII, owner, {"infantry": 1})
    return position, VEFUTII


def _coexist(flow: Flow, position: str, planet: str, guest: str, units: dict[str, int]) -> None:
    def put(s: Json) -> None:
        system = s["systems"][position]
        system["planet_units"].setdefault(planet, {})[guest] = dict(units)
        system["coexisting"] = {planet: [guest]}

    flow.edit(put)


def _web_player(flow: Flow, pid: str) -> Json:
    data = flow.client.get("/api/public/game/g/web-data").json()
    faction = _player(flow, pid)["faction"]
    return next(p for p in data["playerData"] if p["faction"] == faction)


def test_starting_technologies_are_researched_at_setup(registry: StaticDataRegistry) -> None:
    flow = _game(registry)
    assert len(_player(flow)["technologies"]) == 2


@covers("abilities:researchteam")
def test_research_team_as_attacker_coexists_and_gains_an_ocean(
    registry: StaticDataRegistry,
) -> None:
    flow = _game(registry)
    position, planet = _planet_system(flow, flow.other)
    flow.space(position, flow.me, {"carrier": 1, "infantry": 2})
    flow.activate(position)
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": planet, "baseType": "infantry", "count": 2},
    ]})
    blocked = flow.post("/tactical/invasion/next", ok=False)
    assert blocked.status_code == 422, blocked.text
    flow.accept("Research Team", {"choice": "coexist"})
    for _ in range(4):
        if flow.state()["invasion"] is None:
            break
        flow.post("/tactical/invasion/next")
    system = flow.state()["systems"][position]
    assert system["planet_owners"][planet] == flow.other
    assert system["coexisting"][planet] == [flow.me]
    assert _player(flow)["ocean_cards"] == ["ocean1"]
    assert "ocean1" in _web_player(flow, flow.me)["planets"]


@covers("technologies:radical")
def test_radical_advancement_offer_in_status(registry: StaticDataRegistry) -> None:
    flow = _game(registry)
    flow.player(lambda p: p.update(technologies=["radical", "nm"]))
    flow.to_status()
    flow.accept("Radical Advancement", {"old": "nm", "new_nm": "hydrothermal"})
    assert set(_player(flow)["technologies"]) == {"radical", "hydrothermal"}


@covers("leaders:deepwroughtagent")
def test_doctor_carrina_grants_a_skip_and_places_infantry(registry: StaticDataRegistry) -> None:
    flow = _game(registry)
    position, planet = _planet_system(flow, flow.other)
    flow.player(lambda p: p.update(strategy_cards=[1, 2]))
    flow.player(lambda p: p.update(strategy_cards=[7, 8], technologies=[]), flow.other)
    flow.edit(active=flow.other)
    flow.post("/strategy/play", {"player_id": flow.other, "initiative": 7})
    # The researcher's step is open: the Deepwrought uses the agent in the window.
    # A cooperative agent (54.15): the researcher may ask for it, the owner may also just use it.
    assert flow.has_boost("Doctor Carrina", flow.other)
    assert flow.playable()["deepwroughtagent"]["playable"]
    flow.use("leader", "deepwroughtagent")
    # Gravity Drive needs one blue symbol the researcher does not have: the grant covers it.
    flow.post("/strategy/primary-step", {"player_id": flow.other, "payload": {
        "tech": "gd", "skips": ["grant:leaders:deepwroughtagent"],
    }})
    assert "gd" in _player(flow, flow.other)["technologies"]
    flow.accept("Doctor Carrina", {"planet": planet})
    system = flow.state()["systems"][position]
    assert system["planet_units"][planet][flow.me]["infantry"] == 1
    assert system["coexisting"][planet] == [flow.me]
    assert _player(flow)["ocean_cards"] == ["ocean1"]


@covers("leaders:deepwroughtcommander")
def test_aello_discount_in_the_research_payment(registry: StaticDataRegistry) -> None:
    flow = _game(registry)
    flow.player(lambda p: p.update(
        strategy_cards=[1, 2], commodities=0,
        leader_states={**p["leader_states"], "deepwroughtcommander": "unlocked"}))
    flow.player(lambda p: p.update(strategy_cards=[7, 8], technologies=[], trade_goods=5),
                flow.other)
    position, planet = _planet_system(flow, flow.other)
    _coexist(flow, position, planet, flow.me, {"infantry": 1})  # keeps the ocean card
    flow.edit(active=flow.other)
    flow.post("/strategy/play", {"player_id": flow.other, "initiative": 7})
    flow.post("/strategy/primary-step", {"player_id": flow.other, "payload": {"tech": "nm"}})
    options = flow.client.get("/strategy/options", params={"player_id": flow.other})
    assert options.status_code != 200 or flow.me in options.text
    flow.post("/strategy/primary-step", {"player_id": flow.other, "payload": {
        "tech": "st", "trade_goods": 5, "discounts": [flow.me],
    }})
    assert _player(flow, flow.other)["trade_goods"] == 0
    flow.accept("Aello", {"pick": "gain"})
    assert _player(flow)["commodities"] == 1


@covers("leaders:deepwroughthero")
def test_wave_function_collapse_action(registry: StaticDataRegistry) -> None:
    flow = _game(registry)
    flow.player(lambda p: p.update(
        technologies=["nm"], leader_states={"deepwroughthero": "unlocked"}))
    flow.player(lambda p: p.update(technologies=["nm"]), flow.other)
    flow.use("leader", "deepwroughthero", {"technology": "nm"})
    assert "nm" not in _player(flow)["technologies"]
    assert "nm" in _player(flow, flow.other)["purged_technologies"]
    offer = flow.offer("Wave Function Collapse", flow.me)
    assert offer["mandatory"]


@covers("promissory_notes:shareknowledge")
def test_share_knowledge_borrows_and_returns(registry: StaticDataRegistry) -> None:
    flow = _game(registry)
    flow.player(lambda p: p.update(technologies=["nm"]))
    flow.player(lambda p: p.update(technologies=[]), flow.other)
    note = flow.give_note("shareknowledge", flow.other)
    flow.edit(active=flow.other)
    assert flow.notes_playable(flow.other)[note]["playable"]
    flow.play_note(flow.other, note, {"technology": "nm"})
    assert "nm" in _player(flow, flow.other)["technologies"]
    assert note in _player(flow, flow.other)["promissory_notes_in_play"]
    flow.to_status()
    flow.finish_status()
    assert "nm" not in _player(flow, flow.other)["technologies"]
    assert note in _player(flow)["private"]["promissory_notes"]


@covers("units:deepwrought_mech")
def test_eanautic_returns_home_on_activation(registry: StaticDataRegistry) -> None:
    flow = _game(registry)
    position, planet = _planet_system(flow, flow.other)
    _coexist(flow, position, planet, flow.me, {"mech": 1, "infantry": 2})
    home_planet = flow.planets(flow.home)[0]
    flow.edit(active=flow.other)
    flow.post("/tactical/activate", {"position": position})
    flow.accept("Eanautic", {
        "planet": planet, f"mech_{planet}": 1, f"infantry_{planet}": 2,
        "destination": home_planet,
    })
    state = flow.state()
    assert flow.me not in state["systems"][position]["planet_units"][planet]
    assert state["systems"][flow.home]["planet_units"][home_planet][flow.me]["mech"] >= 1


@covers("breakthroughs:deepwroughtbt")
def test_visionaria_select_participant_pays_and_researches(registry: StaticDataRegistry) -> None:
    flow = _game(registry)
    flow.player(lambda p: p.update(
        technologies=[], breakthrough_unlocked=True, breakthrough_exhausted=False))
    flow.player(lambda p: p.update(trade_goods=3, technologies=[]), flow.other)
    flow.use("breakthrough", "deepwroughtbt")
    offer = flow.offer("take part", flow.other)
    note = next(o["value"] for o in offer["inputs"][0]["options"] if o["value"] != "decline")
    flow.accept("take part", {"note": note}, flow.other)
    # RULES.md 64.5: the note names the system, so the signature can find its tile.
    notes = [n for n in flow.state()["ability_notes"]
             if n["component"] == "breakthroughs:deepwroughtbt"]
    assert notes and notes[-1]["position"] == flow.state()["players"][flow.other]["home_position"]
    assert _player(flow, flow.other)["trade_goods"] == 0
    mine = _player(flow)
    assert note in mine["private"]["promissory_notes"] + mine["promissory_notes_in_play"]
    flow.accept("Visionaria Select: research", {"research": {"tech": "nm"}}, flow.other)
    assert "nm" in _player(flow, flow.other)["technologies"]
    assert "nm" in _player(flow)["technologies"]
