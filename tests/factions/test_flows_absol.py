"""PAX relic units through the real API (T-0176, R67 §67.8 points 3/4/6).

Two scenarios a player can drive in the client: Tyrant's Lament DEPLOY at the end of a turn, and
an opponent's action card aimed at the Plenary Orbital's planet being rejected by the server while
the owner's own card on that planet resolves. The immunity itself is unit-tested in
``tests/test_pax_relic_immunity.py``; this file proves the offer and the 422 path.
"""

from __future__ import annotations

import pytest

from src.core import capacity, variants
from src.core.components import ComponentCategory
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow

TYRANT = "tyrantslament"
ORBITAL = "plenaryorbital"
TYRANT_RELIC = "absol_tyrantslament"
ORBITAL_RELIC = "absol_plenaryorbital"
NEURALOOP = "neuraloop"


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _give_relic(flow: Flow, relic: str) -> None:
    flow.player(lambda player: player["relics"].append(relic))


def _give_card(flow: Flow, pid: str, card: str) -> None:
    flow.player(
        lambda player: player["private"]["action_cards"].append(card), pid=pid
    )


def test_tyrant_lament_deploys_at_the_end_of_a_turn(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        flow.space(home, flow.me, {"cruiser": 1})
        _give_relic(flow, TYRANT_RELIC)
        flow.pass_and_end(flow.me)
        assert flow.has_offer("Tyrant's Lament", flow.me), flow.offers()
        flow.accept("Tyrant's Lament", {"position": home})
        units = flow.state()["systems"][home]["space_units"][flow.me]
        assert units.get(TYRANT) == 1
    finally:
        flow.close()


def test_opponent_meltdown_on_the_plenary_planet_is_rejected(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        planet = str(flow.planets(home)[0])
        _give_relic(flow, ORBITAL_RELIC)
        flow.ground(home, planet, flow.me, {ORBITAL: 1})
        _give_card(flow, flow.other, "meltdown")
        flow.edit(active=flow.other)
        response = flow.post("/action-card/play", {
            "player_id": flow.other,
            "card_id": "meltdown",
            "actor_id": flow.other,
            "params": {"planet": planet, "owner": flow.me},
        }, ok=False)
        assert response.status_code == 422, response.text
        assert (
            flow.state()["systems"][home]["planet_units"][planet][flow.me].get(ORBITAL) == 1
        )
    finally:
        flow.close()


def test_owner_cripple_defenses_on_the_plenary_planet_resolves(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        planet = str(flow.planets(home)[0])
        _give_relic(flow, ORBITAL_RELIC)
        flow.ground(home, planet, flow.me, {ORBITAL: 1, "pds": 1})
        _give_card(flow, flow.me, "cripple")
        flow.edit(active=flow.me)
        flow.post("/action-card/play", {
            "player_id": flow.me,
            "card_id": "cripple",
            "actor_id": flow.me,
            "params": {"planet": planet},
        })
        units = flow.state()["systems"][home]["planet_units"][planet][flow.me]
        assert units.get("pds", 0) == 0
        assert units.get(ORBITAL) == 1
    finally:
        flow.close()


def test_neuraloop_purging_the_tyrant_card_removes_the_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0186: the central purge takes the unit off the board and the feed reports both."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        flow.space(home, flow.me, {TYRANT: 1, "cruiser": 1})
        _give_relic(flow, NEURALOOP)
        _give_relic(flow, TYRANT_RELIC)
        flow.to_status()
        # Step 2 of the status phase reveals the next public objective: Neuraloop's window.
        flow.post("/status/finish-scoring", {"player_id": flow.me}, ok=False)
        flow.post("/status/finish-scoring", {"player_id": flow.other}, ok=False)
        offer = flow.offer("Neuraloop", flow.me)
        offered = [option["value"] for option in offer["inputs"][0]["options"]]
        assert f"relic:{TYRANT_RELIC}" in offered
        flow.accept("Neuraloop", {"relic": f"relic:{TYRANT_RELIC}"})
        state = flow.state()
        assert state["systems"][home]["space_units"][flow.me] == {"cruiser": 1}
        assert TYRANT_RELIC in state["decks"]["purged"]
        facts = [
            fact
            for entry in flow.client.get("/history/activity").json()["entries"]
            for fact in entry["activity"]["facts"]
        ]
        assert any(
            fact["type"] == "relic" and fact["value"] == TYRANT_RELIC
            and fact["detail"] == "lost"
            for fact in facts
        ), facts
        assert any(
            fact["type"] == "units" and fact["value"] == TYRANT and fact["delta"] == -1
            for fact in facts
        ), facts
    finally:
        flow.close()


# --- T-0187: the ruling fixes through the real API -------------------------------------------


def _give_technology(flow: Flow, tech: str) -> None:
    flow.player(lambda player: player["technologies"].append(tech))


def _history_facts(flow: Flow) -> list[dict[str, object]]:
    entries = flow.client.get("/history/activity").json()["entries"]
    return [fact for entry in entries for fact in entry["activity"]["facts"]]


def test_prophets_tears_action_researches_two_technologies(
    pax_registry: StaticDataRegistry,
) -> None:
    """The ACTION is real research: the form offers only legal technologies, the server applies
    both through the central research path and purges the card (T-0187, C_relics)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _give_relic(flow, "prophetstears")
        form = flow.client.get(
            "/relic/prophetstears/inputs", params={"player_id": flow.me}
        ).json()
        offered = [option["value"] for option in form["inputs"][0]["options"]]
        techs = offered[0]
        flow.post("/relic/play", {
            "player_id": flow.me, "relic_id": "prophetstears", "actor_id": flow.me,
            "params": {"technologies": techs},
        })
        player = flow.state()["players"][flow.me]
        assert all(tech in player["technologies"] for tech in techs.split("+")), player
        assert "prophetstears" not in player["relics"]
        assert "prophetstears" in flow.state()["decks"]["purged"]
        facts = _history_facts(flow)
        assert any(
            fact["type"] == "tech" and fact["value"] in techs.split("+") for fact in facts
        ), facts
        assert any(
            fact["type"] == "relic" and fact["value"] == "prophetstears"
            and fact["detail"] == "lost"
            for fact in facts
        ), facts
    finally:
        flow.close()


def test_luxarch_placement_moves_the_card_out_of_the_play_area(
    pax_registry: StaticDataRegistry,
) -> None:
    """Exhaust + place next to the board: the tactics token returns to reinforcements, the card
    leaves ``relics`` until the action ends and is then purged (T-0187, C_relics)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        position, _neighbour = flow.plain_pair()
        flow.edit(lambda s: s["systems"][position].__setitem__("command_tokens", [flow.me]))
        _give_relic(flow, "absol_luxarchtreatise")
        before = flow.state()["players"][flow.me]
        flow.activate(position)
        after = flow.state()["players"][flow.me]
        assert after["tactical_cc"] == before["tactical_cc"] - 1
        assert after["cc_reinf"] == before["cc_reinf"] + 1
        assert flow.state()["systems"][position]["command_tokens"] == [flow.me]
        flow.accept("Luxarch", {})
        placed = flow.state()["players"][flow.me]
        assert "absol_luxarchtreatise" not in placed["relics"]
        assert placed["placed_relics"] == ["absol_luxarchtreatise"]
        flow.post("/tactical/end")
        end = flow.state()["players"][flow.me]
        assert not end["placed_relics"]
        assert "absol_luxarchtreatise" in flow.state()["decks"]["purged"]
        facts = _history_facts(flow)
        assert any(
            fact["type"] == "relic" and fact["value"] == "absol_luxarchtreatise"
            and fact["detail"] == "placed"
            for fact in facts
        ), facts
        assert any(
            fact["type"] == "relic" and fact["value"] == "absol_luxarchtreatise"
            and fact["detail"] == "purged"
            for fact in facts
        ), facts
    finally:
        flow.close()


def test_obsidian_leaving_play_asks_for_one_unscored_secret(
    pax_registry: StaticDataRegistry,
) -> None:
    """Neuraloop purges The Obsidian while the player holds four: the server asks which unscored
    objective to discard; the scored one and the victory points stay (T-0187, C_relics)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        ids = [
            card.id
            for card in pax_registry.catalog.all(
                ComponentCategory.SECRET_OBJECTIVE
            ).values()
        ][:4]

        def _secrets(s: dict[str, object]) -> None:
            player = s["players"][flow.me]  # type: ignore[index]
            player["private"]["secret_objectives"] = ids[:3]
            player["scored_secrets"] = [ids[3]]

        flow.edit(_secrets)
        _give_relic(flow, NEURALOOP)
        _give_relic(flow, "obsidian")
        points = flow.state()["players"][flow.me]["victory_points"]
        flow.to_status()
        flow.post("/status/finish-scoring", {"player_id": flow.me}, ok=False)
        flow.post("/status/finish-scoring", {"player_id": flow.other}, ok=False)
        flow.accept("Neuraloop", {"relic": "relic:obsidian"})
        assert flow.has_offer("The Obsidian", flow.me), flow.offers()
        flow.accept("The Obsidian", {"objective": ids[0]})
        player = flow.state()["players"][flow.me]
        assert player["private"]["secret_objectives"] == ids[1:3]
        assert player["scored_secrets"] == [ids[3]]
        assert player["victory_points"] == points
        assert ids[0] in flow.state()["decks"]["secret_objective_deck"]
        facts = _history_facts(flow)
        assert any(
            fact["type"] == "ability_used" and fact["value"] == "relics:obsidian"
            for fact in facts
        ), facts
    finally:
        flow.close()


def test_quantumcore_moves_the_plenary_only_to_a_legal_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """The offer is the API form: a legal target moves the unit and keeps the card with it."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        source, target = flow.plain_pair()
        flow.set_tile(target, "10")
        planet = flow.planets(target)[0]
        flow.ground(target, planet, flow.me, {"infantry": 1})
        flow.space(source, flow.me, {ORBITAL: 1})
        _give_relic(flow, ORBITAL_RELIC)
        _give_technology(flow, "absol_techquantumcore")
        flow.activate(target)
        flow.accept("Quantumcore", {
            "source": f"{source}|space|{ORBITAL}",
            "target": f"{planet}|{ORBITAL}",
        })
        state = flow.state()
        assert state["systems"][target]["planet_units"][planet][flow.me][ORBITAL] == 1
        assert ORBITAL not in state["systems"][source]["space_units"].get(flow.me, {})
        assert ORBITAL_RELIC in state["players"][flow.me]["relics"]
        facts = _history_facts(flow)
        assert any(
            fact["type"] == "units" and fact["value"] == ORBITAL for fact in facts
        ), facts
    finally:
        flow.close()


def test_quantumcore_destroys_the_plenary_to_return_committed_units(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics "The Quantumcore": any of your structures, the Plenary included, may be destroyed
    to return the committed units; the relic is then purged (T-0187 review)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        position, _neighbour = flow.plain_pair()
        flow.set_tile(position, "10")
        source, target = flow.planets(position)[0], flow.planets(position)[1]

        def invade(s: dict[str, object]) -> None:
            system = s["systems"][position]  # type: ignore[index]
            system["planet_units"] = {
                source: {flow.me: {"infantry": 3}},
                target: {flow.me: {ORBITAL: 1}},
            }
            system["planet_owners"] = {source: flow.me, target: flow.me}
            system["space_units"] = {flow.other: {"carrier": 1, "infantry": 2}}

        flow.edit(invade, active=flow.other)
        _give_relic(flow, ORBITAL_RELIC)
        _give_technology(flow, "absol_techquantumcore")
        flow.activate(position)
        flow.to_step("INVASION")
        if flow.state()["invasion"] is None:
            flow.post("/tactical/invasion/begin")
        flow.post("/tactical/invasion/commit", {
            "commits": [{"planet": target, "baseType": "infantry", "count": 2}],
        })
        assert flow.has_offer("Quantumcore", flow.me), flow.offers(flow.me)
        flow.accept("Quantumcore", {"structure": f"{target}|{ORBITAL}"}, pid=flow.me)
        state = flow.state()
        assert ORBITAL not in state["systems"][position]["planet_units"][target].get(flow.me, {})
        assert state["systems"][position]["space_units"][flow.other]["infantry"] == 2
        assert ORBITAL_RELIC in state["decks"]["purged"]
    finally:
        flow.close()


def test_thalnos_dice_follow_the_ships_capacity(
    pax_registry: StaticDataRegistry,
) -> None:
    """The offer's maximum comes from the ships only - a space dock in the system adds no dice."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        position, _neighbour = flow.plain_pair()
        flow.set_tile(position, "10")
        planet = flow.planets(position)[0]
        flow.ground(position, planet, flow.me, {"spacedock": 1})
        flow.space(position, flow.me, {"carrier": 1, "cruiser": 1})
        flow.space(position, flow.other, {"cruiser": 1})
        _give_relic(flow, "thalnos")
        flow.activate(position)
        flow.to_step("SPACE_COMBAT")
        flow.start_space_combat()
        offer = flow.offer("Thalnos", flow.me)
        report = capacity.capacity_report(
            GameState.model_validate(flow.state()), pax_registry, position, flow.me
        )
        assert report.fighter_only > 0
        assert offer["inputs"][0]["max"] == report.general
    finally:
        flow.close()
