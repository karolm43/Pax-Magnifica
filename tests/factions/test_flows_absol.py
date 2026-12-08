"""PAX relic units through the real API (T-0176, R67 §67.8 points 3/4/6).

Two scenarios a player can drive in the client: Tyrant's Lament DEPLOY at the end of a turn, and
an opponent's action card aimed at the Plenary Orbital's planet being rejected by the server while
the owner's own card on that planet resolves. The immunity itself is unit-tested in
``tests/test_pax_relic_immunity.py``; this file proves the offer and the 422 path.
"""

from __future__ import annotations

from typing import Any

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

def test_tactical_bombardment_assigns_hits_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0204 [U]: the card's player assigns every hit, and the assignment is BINDING."""
    import random

    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        target = flow.other_home
        owners = flow.state()["systems"][target]["planet_owners"]
        planet = str(next(p for p, owner in owners.items() if owner == flow.other))
        # A second ready planet of the owner, so the assignment is a real choice.
        second = next(p for p in sorted(pax_registry.planets) if p not in owners)
        flow.ground(target, second, flow.other, {})
        flow.space(target, flow.me, {"dreadnought": 1})
        _give_card(flow, flow.me, "tactical")
        state = flow.state()
        counter = int(state.get("rng_counter") or 0)
        seed = next(
            s for s in range(1, 600)
            if random.Random(f"{s}:{counter}").randint(1, 10) >= 5  # a BOMBARDMENT hit
        )
        flow.post("/god-mode/patch", {"rng_seed": seed})
        response = flow.post("/action-card/play", {
            "player_id": flow.me,
            "card_id": "tactical",
            "actor_id": flow.me,
            "params": {"position": target},
        })
        assert response.json()["implemented"] is True
        flow.finish_hold()
        assign = flow.offer("Tactical Bombardment: assign hits", flow.me)
        offered = [option["value"] for option in assign["inputs"][0]["options"]]
        assert {planet, second} <= set(offered), "the card's player picks among all of them"
        flow.accept("Tactical Bombardment: assign hits", {"planets": [second]})
        exhausted = flow.state()["players"][flow.other]["exhausted_planets"]
        assert second in exhausted and planet not in exhausted, "the assignment is final"
        assert not flow.has_offer("Tactical Bombardment", flow.other)
    finally:
        flow.close()


# ================================================== PAX agenda rulings (T-0197, lane A)
#
# Four Absol agendas whose rulings the engine had wrong: Affirmation of Divine Right "Against"
# (Imperial still draws), Research Grant Reallocation (normal research), Mutiny (only players who
# voted or abstained count) and Arms Reduction "Against" (the placement is its own step).


def _to_pax_agenda(flow: Flow, deck: list[str]) -> str:
    """Status -> agenda phase with a fixed PAX agenda deck; returns the speaker."""
    flow.post("/god-mode/patch", {"custodians_removed": True})
    flow.to_status()
    flow.finish_status()
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    assert state.phase.value == "AGENDA"
    state.decks.agenda_deck = list(deck)
    state.decks.agenda_deck_seeded = True
    service.replace_state(state, label="test")
    return str(state.speaker_id)


def _pending_voter(flow: Flow) -> str | None:
    agenda = flow.state()["agenda"]
    if agenda["step"] != "VOTE":
        return None
    for pid in agenda["vote_order"]:
        if (
            pid not in agenda["votes"]
            and pid not in agenda["abstained"]
            and pid not in agenda["blocked"]
        ):
            return str(pid)
    return None


def _vote_planets(flow: Flow, pid: str) -> list[str]:
    home = str(flow.state()["players"][pid]["home_position"])
    return [p for p in flow.planets(home) if (flow.registry.planets[p].influence or 0) > 0]


def _close_vote(flow: Flow, speaker: str, votes: dict[str, str]) -> None:
    """Every voter casts the outcome in ``votes`` or abstains; the speaker then confirms."""
    while (voter := _pending_voter(flow)) is not None:
        outcome = votes.get(voter)
        if outcome is None:
            flow.post("/agenda/abstain", {"player_id": voter})
        else:
            flow.post("/agenda/vote", {
                "player_id": voter, "outcome": outcome,
                "planets": _vote_planets(flow, voter),
            })
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})


def test_imperial_primary_draws_a_secret_with_affirmation_against(
    pax_registry: StaticDataRegistry,
) -> None:
    """absol-faq: the blocked Mecatol Rex point does not stop the Imperial secret draw."""
    from src.core import map_string

    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        mecatol = str(pax_registry.systems[
            map_string.mecatol_system_id(pax_registry)
        ].planets[0])
        homes = {str(p["home_position"]) for p in flow.state()["players"].values()}
        position = next(p for p in sorted(flow.state()["systems"]) if p not in homes)

        def imperial(s: dict[str, object]) -> None:
            system = s["systems"][position]  # type: ignore[index]
            system["system_id"] = map_string.mecatol_system_id(pax_registry)
            system["planet_owners"] = {mecatol: flow.me}

        flow.edit(imperial)
        service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
        state = service.current_state().clone()
        state.players[flow.me].strategy_cards = [8]  # Imperial
        state.decks.agenda_laws["absol_affirmation"] = "against"
        state.decks.secret_objective_deck = ["s1", "s2"]
        service.replace_state(state, label="test")
        before = len(flow.state()["players"][flow.me]["private"]["secret_objectives"])
        flow.post("/strategy/play", {"player_id": flow.me, "initiative": 8})
        options = flow.client.get(
            "/strategy/options", params={"player_id": flow.me}
        ).json()["options"]
        assert options["mecatol"] is True and options["mecatolVPBlocked"] is True
        assert options["will_draw"] is True
        flow.post("/strategy/primary-step", {
            "player_id": flow.me, "payload": {"objective": None},
        })
        after = flow.state()["players"][flow.me]
        assert after["victory_points"] == 0  # the Mecatol Rex point stays blocked
        assert len(after["private"]["secret_objectives"]) == before + 1
    finally:
        flow.close()


def test_research_grant_researches_normally(
    pax_registry: StaticDataRegistry,
) -> None:
    """Absol: the elected player researches (prerequisites apply), paying no resources."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["grant_reallocation", "mutiny"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.other: flow.me})  # the rival votes for me, I abstain
        offer = flow.offer("Research Grant Allocation", flow.me)
        field = offer["inputs"][0]
        assert field["kind"] == "research"  # the full research window, not a "gain" list
        tree = {row["id"]: row for row in field["research"]["tree"]}
        locked = next(row for row in tree.values() if row["status"] == "locked"
                      and row["prerequisites"])
        bad = flow.post("/offers/accept", {
            "actor_id": flow.me, "offer_id": offer["id"],
            "params": {"research": {"tech": locked["id"]}},
        }, ok=False)
        assert bad.status_code == 422  # prerequisites still apply

        available = next(row for row in tree.values()
                         if row["status"] == "available" and not row["faction"])
        before = flow.state()["players"][flow.me]
        flow.accept(
            "Research Grant Allocation", {"research": {"tech": available["id"]}},
            pid=flow.me,
        )
        after = flow.state()["players"][flow.me]
        assert available["id"] in after["technologies"]
        assert after["trade_goods"] == before["trade_goods"]  # research is free
        assert after["exhausted_planets"] == before["exhausted_planets"]

        # The other top voter may buy the researched technology: 2 TG per prerequisite.
        flow.accept("gain that technology", {"pay": "yes"}, pid=flow.other)
        assert available["id"] in flow.state()["players"][flow.other]["technologies"]
    finally:
        flow.close()


def test_mutiny_unanimity_counts_only_players_who_voted_or_abstained(
    pax_registry: StaticDataRegistry,
) -> None:
    """absol-faq: a player with no votes does not break "all players voted For"."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["mutiny", "mutiny"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        # Exhaust every home planet of the rival: nothing to vote with, so it must abstain.
        rival_home = str(flow.state()["players"][flow.other]["home_position"])
        exhausted = flow.planets(rival_home)
        flow.player(
            lambda p: p.__setitem__("exhausted_planets", list(exhausted)), pid=flow.other
        )
        before = flow.state()["players"][flow.me]["victory_points"]
        _close_vote(flow, speaker, {flow.me: "for"})
        state = flow.state()
        # 1 VP for voting "For" + 1 for the speaker: the unanimous clause held.
        assert state["players"][flow.me]["victory_points"] == before + 2
        assert state["speaker_id"] == flow.me
    finally:
        flow.close()


def test_arms_reduction_against_places_ships_without_research(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Against placement is its own step: skipping the research still places the ships."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["arms_reduction", "mutiny"])
        home = flow.home
        flow.space(home, flow.me, {"cruiser": 1})  # a system holding only my units
        # Two blue technologies: Carrier II is the only unit upgrade I can research, so it is the
        # only thing the form offers (T-0197 review).
        flow.player(lambda p: p.__setitem__("technologies", ["amd", "gd"]), pid=flow.me)
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "against"})  # I am the top "Against" voter
        research = flow.offer("research a unit upgrade", flow.me)
        offered = [option["value"] for option in research["inputs"][0]["options"]]
        assert offered == ["cv2"]
        flow.accept("research a unit upgrade", {"techs": []}, pid=flow.me)  # optional research
        place = flow.offer("place the ships", flow.me)
        units = next(item for item in place["inputs"] if item["key"] == "units")
        choices = [option["value"] for option in units["options"]]
        assert "dreadnought" in choices and "cruiser" in choices
        flow.accept(
            "place the ships", {"position": home, "units": "dreadnought"}, pid=flow.me
        )
        space = flow.state()["systems"][home]["space_units"][flow.me]
        assert space.get("dreadnought") == 1
    finally:
        flow.close()

# =============================================== PAX action cards through the API (T-0204)


def _vote_everyone(
    flow: Flow, outcome_for: dict[str, str], limit: dict[str, int] | None = None
) -> None:
    """Every pending voter casts their outcome (``outcome_for``); ``limit`` caps their planets."""
    caps = limit or {}
    while (voter := _pending_voter(flow)) is not None:
        outcome = outcome_for.get(voter)
        if outcome is None:
            flow.post("/agenda/abstain", {"player_id": voter})
            continue
        planets = _vote_planets(flow, voter)
        cap = caps.get(voter)
        if cap is not None:
            planets = planets[:cap]
        flow.post("/agenda/vote", {
            "player_id": voter, "outcome": outcome, "planets": planets,
        })


def _playable(flow: Flow, pid: str, card: str) -> dict[str, Any]:
    rows = flow.client.get(
        "/action-card/playable", params={"player_id": pid}
    ).json()["cards"]
    return next(row for row in rows if row["card_id"] == card)


def _play_card(flow: Flow, pid: str, card: str, params: dict[str, Any]) -> Any:
    response = flow.post("/action-card/play", {
        "player_id": pid, "card_id": card, "actor_id": pid, "params": params,
    })
    flow.finish_hold()  # a possible Sabotage window: nobody cancels, it expires
    return response


def test_confusing_legal_text_role_through_the_api(pax_registry: StaticDataRegistry) -> None:
    """T-0222: a zero-vote outcome (all abstain) still lets the card player take the top voter."""
    flow = Flow(pax_registry, "hacan", other="arborec", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["economic_equality", "revolution"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        while (voter := _pending_voter(flow)) is not None:
            flow.post("/agenda/abstain", {"player_id": voter})
        flow.post("/agenda/decide", {"player_id": speaker, "outcome": "against"})
        assert flow.state()["agenda"]["step"] == "COUNTED"
        # The speaker is the only top voter at zero votes; the card must go to the other player.
        actor = flow.other if speaker == flow.me else flow.me
        rival = flow.me if actor == flow.other else flow.other
        _give_card(flow, actor, "confusing")
        flow.player(lambda p: p.__setitem__("trade_goods", 4), pid=actor)
        flow.player(lambda p: p.__setitem__("trade_goods", 4), pid=rival)
        assert _playable(flow, actor, "confusing")["playable"]
        _play_card(flow, actor, "confusing", {})
        flow.post("/agenda/confirm", {"player_id": speaker})
        after = flow.state()
        assert after["agenda"]["resolved_outcome"] == "against"
        # Downstream "most votes" read: Economic Equality doubles the top Against voter's TG.
        assert after["players"][actor]["trade_goods"] == 8
        assert after["players"][rival]["trade_goods"] == 3
        feed = flow.client.get("/history/activity").json()["entries"]
        roles = [
            fact for entry in feed for fact in entry["activity"]["facts"]
            if fact["type"] == "role_declared"
        ]
        assert roles, "the rank declaration is a feed fact"
        assert roles[-1]["player_id"] == actor
        assert roles[-1]["value"] == "proponent"
        assert roles[-1]["detail"] == "against"
    finally:
        flow.close()


def test_hack_election_follows_an_outcome_change_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0204 [B]: Hack Election is legal after Confusing Legal Text changed the elected player."""
    flow = Flow(pax_registry, "hacan", other="arborec", third="sol", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["secret", "revolution"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        _give_card(flow, flow.me, "confusing")
        _give_card(flow, flow.other, "hack")
        # Everyone votes for me: the rival and the third player also cast a vote.
        _vote_everyone(flow, {flow.me: flow.me, flow.other: flow.me, flow.third: flow.me})
        assert flow.state()["agenda"]["pending_outcome"] == flow.me
        _play_card(flow, flow.me, "confusing", {"player": flow.other})
        assert flow.state()["agenda"]["pending_outcome"] == flow.other
        assert _playable(flow, flow.other, "hack")["playable"]
        before = flow.state()["agenda"]["votes"]
        _play_card(flow, flow.other, "hack", {"first": flow.me, "second": flow.third})
        after = flow.state()["agenda"]["votes"]
        assert after[flow.me]["votes"] == before[flow.third]["votes"]
        assert after[flow.third]["votes"] == before[flow.me]["votes"]
    finally:
        flow.close()


def test_ghost_squad_moves_from_several_planets_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0204: the defender moves ground forces from two planets in one card play."""
    flow = Flow(pax_registry, "hacan", other="sol", pax=True)
    try:
        target = flow.invade_own_home(attackers=1)
        home = str(flow.state()["players"][flow.me]["home_position"])
        # The defender controls two more planets in the active system.
        flow.ground(home, "ghost_a", flow.other, {"infantry": 1})
        flow.ground(home, "ghost_b", flow.other, {})
        _give_card(flow, flow.other, "ghost_squad")
        flow.post("/tactical/invasion/commit", {"commits": [
            {"planet": target, "baseType": "infantry", "count": 1},
        ]})
        assert _playable(flow, flow.other, "ghost_squad")["playable"]
        _play_card(flow, flow.other, "ghost_squad", {
            "infantry_planet": target,
            "units": [
                {"planet": target, "base_type": "infantry"},
                {"planet": "ghost_a", "base_type": "infantry"},
            ],
            "to_planet": "ghost_b",
        })
        units = flow.state()["systems"][home]["planet_units"]
        assert units["ghost_b"][flow.other].get("infantry") == 2
        assert "infantry" not in units["ghost_a"].get(flow.other, {})
    finally:
        flow.close()


def test_pax_salvage_is_playable_with_nothing_to_capture_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0204: the Assign Hits step, not the number of hits, is the window (a legal empty play)."""
    from src.core import timing
    from src.core.game_state import ActiveCombat, CombatStep, WindowType

    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
        state = service.current_state().clone()
        position = str(state.players[flow.other].home_position)
        state.systems[position].space_units = {
            flow.me: {"destroyer": 1}, flow.other: {"destroyer": 1},
        }
        state.active_system = position
        state.active_combat = ActiveCombat(
            kind="space", position=position, attacker=flow.me, defender=flow.other,
            step=CombatStep.ASSIGN, pending_hits={flow.other: 0},
            log=[{"round": 1, "phase": "COMBAT", "rolls": {}, "hits": {"p1": 1},
                  "losses": {}, "sustained": {}}],
        )
        state = timing.open_window(
            state, WindowType.COMBAT_ASSIGN_HITS, [flow.other],
            context={"position": position},
        )
        state.players[flow.me].private.action_cards = ["salvage"]
        service.replace_state(state, label="test")
        assert _playable(flow, flow.me, "salvage")["playable"]
        response = _play_card(flow, flow.me, "salvage", {})
        assert response.json()["implemented"] is True
        after = flow.state()["players"][flow.me]
        assert after["captured_units"] == {} and after["trade_goods"] == 0
    finally:
        flow.close()


def test_direct_hit_destroys_a_landed_ground_force_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0204: a mech that cancelled Space Cannon Defense hits is a PAX Direct Hit target."""
    import random

    flow = Flow(pax_registry, "hacan", other="sol", pax=True)
    try:
        target = flow.invade_own_home(attackers=1)
        home = str(flow.state()["players"][flow.me]["home_position"])
        # The defender holds the planet with a PDS; I land a mech beside my infantry.
        flow.ground(home, target, flow.other, {"infantry": 1, "pds": 1})
        flow.edit(lambda s: s["systems"][home]["space_units"][flow.me].__setitem__("mech", 1))
        _give_card(flow, flow.other, "dh1")
        flow.post("/tactical/invasion/commit", {"commits": [
            {"planet": target, "baseType": "mech", "count": 1},
        ]})
        for _ in range(4):
            if flow.state()["invasion"]["phase"] == "SPACE_CANNON_DEFENSE":
                break
            flow.post("/tactical/invasion/next")
        assert flow.state()["invasion"]["phase"] == "SPACE_CANNON_DEFENSE"
        counter = int(flow.state().get("rng_counter") or 0)
        seed = next(
            s for s in range(1, 600)
            if random.Random(f"{s}:{counter}").randint(1, 10) >= 5  # a PDS hits on 5+
        )
        flow.post("/god-mode/patch", {"rng_seed": seed})
        flow.post("/tactical/invasion/defense/fire", {"planet": target})
        assert flow.state()["invasion"]["defense_pending"].get(target, 0) > 0
        flow.post("/tactical/invasion/defense/assign", {
            "planet": target, "faction": flow.me,
            "sustain": [{"baseType": "mech", "count": 1}],
        })
        assert _playable(flow, flow.other, "dh1")["playable"]
        before = flow.state()["systems"][home]["planet_units"][target][flow.me]
        assert before.get("mech") == 1
        _play_card(flow, flow.other, "dh1", {"ship": "mech"})
        units = flow.state()["systems"][home]["planet_units"][target].get(flow.me, {})
        assert "mech" not in units
    finally:
        flow.close()

# --- T-0199: Maw of Worlds and Lightrail Ordnance through the real API ------------------------


def test_maw_pays_for_a_technology_exhaust(pax_registry: StaticDataRegistry) -> None:
    """The Bio-Stims window exhausts the card; Maw's own offer then replaces the cost (T-0199)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _give_relic(flow, "mawofworlds")
        _give_technology(flow, "bs")
        _give_technology(flow, "amd")
        flow.player(lambda player: player.__setitem__("exhausted_technologies", ["amd"]))
        flow.pass_and_end(flow.me)
        assert flow.has_offer("Bio-Stims", flow.me), flow.offers()
        flow.accept("Bio-Stims", {"target": "tech:amd"})
        assert flow.has_offer("Maw of Worlds", flow.me), flow.offers()
        flow.accept("Maw of Worlds")
        player = flow.state()["players"][flow.me]
        assert "amd" not in player["exhausted_technologies"], player  # Bio-Stims readied it
        assert "bs" not in player["exhausted_technologies"], player  # Maw paid for it
        assert "mawofworlds" in player["exhausted_relics"], player
        facts = _history_facts(flow)
        assert any(
            fact["type"] == "relic" and fact["value"] == "mawofworlds"
            and fact["detail"] == "exhausted"
            for fact in facts
        ), facts
        assert any(
            fact["type"] == "tech_readied" and fact["value"] == "bs"
            for fact in facts
        ), facts
    finally:
        flow.close()


def test_lightrail_purges_itself_at_any_time_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """``POST /relic/use``: the card purges itself, its dock and every ship in that system
    (T-0199)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        planet = str(flow.planets(home)[0])
        _give_relic(flow, "lightrailordnance")
        flow.ground(home, planet, flow.me, {"spacedock": 1, "infantry": 1})
        flow.space(home, flow.me, {"cruiser": 1})
        flow.space(home, flow.other, {"destroyer": 1})
        resp = flow.post("/relic/use", {
            "player_id": flow.me, "relic_id": "lightrailordnance", "actor_id": flow.me,
            "params": {"dock": f"{home}|{planet}|spacedock"},
        })
        assert resp.status_code == 200, resp.text
        state = flow.state()
        player = state["players"][flow.me]
        assert "lightrailordnance" not in player["relics"]
        assert "lightrailordnance" in state["decks"]["purged"]
        units = state["systems"][home]
        assert "spacedock" not in units["planet_units"][planet].get(flow.me, {})
        assert units["planet_units"][planet][flow.me]["infantry"] == 1  # ground units stay
        assert not units["space_units"].get(flow.me)
        assert not units["space_units"].get(flow.other)
        facts = _history_facts(flow)
        assert any(
            fact["type"] == "relic" and fact["value"] == "lightrailordnance"
            and fact["detail"] == "lost"
            for fact in facts
        ), facts
        assert any(
            fact["type"] == "units" and fact["value"] == "spacedock" and fact["delta"] == -1
            for fact in facts
        ), facts
    finally:
        flow.close()


def test_lightrail_route_refuses_a_card_without_the_clause(
    pax_registry: StaticDataRegistry,
) -> None:
    """A relic with no "at any time" clause is not usable through the route (422)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _give_relic(flow, "emelpar")
        resp = flow.post("/relic/use", {
            "player_id": flow.me, "relic_id": "emelpar", "actor_id": flow.me, "params": {},
        }, ok=False)
        assert resp.status_code == 422, resp.text
        assert "no 'at any time' ability" in resp.text
        assert "emelpar" in flow.state()["players"][flow.me]["relics"]
    finally:
        flow.close()


def test_lightrail_route_refuses_a_relic_the_player_does_not_have(
    pax_registry: StaticDataRegistry,
) -> None:
    """The not-owned branch has its own 422 message (not "no such ability")."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        resp = flow.post("/relic/use", {
            "player_id": flow.me, "relic_id": "lightrailordnance",
            "actor_id": flow.me, "params": {},
        }, ok=False)
        assert resp.status_code == 422, resp.text
        assert "You do not have the relic Lightrail Ordnance" in resp.text
    finally:
        flow.close()

# --- T-0246: The Forgotten (Sigma) through the real API ---------------------------------------


def test_the_forgotten_produces_units_and_changes_hands_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """ACTION: produce 2 units at -4 in a dock system, then give the exhausted card away."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        planet = str(flow.planets(home)[0])
        flow.ground(home, planet, flow.me, {"spacedock": 1})
        _give_relic(flow, "sigma_forgotten")
        rows = flow.client.get(
            "/relic/playable", params={"player_id": flow.me}
        ).json()["relics"]
        row = next(r for r in rows if r["relic_id"] == "sigma_forgotten")
        assert row["playable"] is True, row

        form = flow.client.get(
            "/relic/sigma_forgotten/inputs", params={"player_id": flow.me}
        ).json()
        assert [i["key"] for i in form["inputs"]] == ["system"]

        flow.post("/relic/play", {
            "player_id": flow.me, "relic_id": "sigma_forgotten", "actor_id": flow.me,
            "params": {"system": home},
        })
        state = flow.state()
        grant = state["production_grant"]
        assert grant["position"] == home
        assert (grant["units"], grant["source"]) == (2, "The Forgotten")
        # "Then, give": the card leaves the owner only when the production window closes.
        assert state["players"][flow.me]["relics"] == ["sigma_forgotten"]
        assert state["players"][flow.other]["relics"] == []

        # 2 cruisers cost 4 together; The Forgotten reduces the combined cost to 0.
        flow.post("/tactical/produce", {
            "faction": state["players"][flow.me]["faction"],
            "orders": [{"baseType": "cruiser", "count": 2}],
            "spend": {"planets": [], "tradeGoods": 0},
        })
        after = flow.state()
        assert after["systems"][home]["space_units"][flow.me]["cruiser"] == 2
        assert not after.get("production_grant")
        assert "sigma_forgotten" not in after["players"][flow.me]["relics"]
        assert after["players"][flow.other]["relics"] == ["sigma_forgotten"]
        assert after["players"][flow.other]["exhausted_relics"] == ["sigma_forgotten"]
        facts = _history_facts(flow)
        assert any(
            fact["type"] == "relic" and fact["value"] == "sigma_forgotten"
            and fact["detail"] == "gained" and fact["player_id"] == flow.other
            for fact in facts
        ), facts
        assert any(
            fact["type"] == "relic" and fact["value"] == "sigma_forgotten"
            and fact["detail"] == "exhausted"
            for fact in facts
        ), facts
        assert any(
            fact["type"] == "units" and fact["value"] == "cruiser" and fact["delta"] == 2
            for fact in facts
        ), facts
    finally:
        flow.close()


def test_the_forgotten_gives_the_card_when_production_is_skipped_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The other end of "Then, give": finishing the window without units still gives the card."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = str(flow.state()["players"][flow.me]["home_position"])
        planet = str(flow.planets(home)[0])
        flow.ground(home, planet, flow.me, {"spacedock": 1})
        _give_relic(flow, "sigma_forgotten")
        flow.post("/relic/play", {
            "player_id": flow.me, "relic_id": "sigma_forgotten", "actor_id": flow.me,
            "params": {"system": home},
        })
        assert flow.state()["players"][flow.me]["relics"] == ["sigma_forgotten"]
        flow.post("/tactical/production/skip-grant", {})
        after = flow.state()
        assert not after.get("production_grant")
        assert "sigma_forgotten" not in after["players"][flow.me]["relics"]
        assert after["players"][flow.other]["relics"] == ["sigma_forgotten"]
        assert after["players"][flow.other]["exhausted_relics"] == ["sigma_forgotten"]
        facts = _history_facts(flow)
        assert any(
            fact["type"] == "relic" and fact["value"] == "sigma_forgotten"
            and fact["detail"] == "gained" and fact["player_id"] == flow.other
            for fact in facts
        ), facts
    finally:
        flow.close()

# =========================================================================================
# Minister of Antiquities (T-0198): a relic instead of scoring a public objective
# =========================================================================================

def _pax_law_in_play(flow: Flow, law: str, owner: str) -> None:
    """God-Mode: ``law`` in play with ``owner``, a known relic on top, a fresh scoring step."""
    data = flow.state()
    data["decks"]["agenda_laws"][law] = owner
    data["decks"]["relic_deck"] = ["absol_dynamiscore"]
    data["decks"]["relic_deck_seeded"] = True
    data["status"]["step"] = "SCORE_OBJECTIVES"
    data["status"]["done"] = []
    data["status"]["scored_public"] = []
    data["active_player_id"] = owner
    resp = flow.client.put("/state", json=data)
    assert resp.status_code == 200, resp.text


def test_minister_antiquities_draws_a_relic_instead_of_a_public_objective(
    pax_registry: StaticDataRegistry,
) -> None:
    """The owner spends the phase's public-objective opportunity on a relic (PAX card)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        flow.to_status()
        _pax_law_in_play(flow, "minister_antiquities", flow.me)
        flow.post("/status/score", {
            "player_id": flow.me, "kind": "relic", "objective_id": "",
        })
        state = flow.state()
        assert "absol_dynamiscore" in state["players"][flow.me]["relics"]
        assert flow.me in state["status"]["scored_public"]
        facts = _history_facts(flow)
        assert any(
            fact["type"] == "relic" and fact["value"] == "absol_dynamiscore"
            for fact in facts
        ), facts
        # The opportunity is spent: a public objective may not be scored this phase any more.
        revealed = state["objectives"]["revealed"]
        resp = flow.post("/status/score", {
            "player_id": flow.me, "kind": "public",
            "objective_id": revealed[0] if revealed else "",
        }, ok=False)
        assert resp.status_code == 422, resp.text
        assert "already scored a public objective" in resp.text
    finally:
        flow.close()


def test_minister_antiquities_refuses_a_player_who_does_not_own_the_law(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only the card's owner may trade the public score for a relic (422 for anyone else)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        flow.to_status()
        _pax_law_in_play(flow, "minister_antiquities", flow.me)
        data = flow.state()
        data["active_player_id"] = flow.other
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        rejected = flow.post("/status/score", {
            "player_id": flow.other, "kind": "relic", "objective_id": "",
        }, ok=False)
        assert rejected.status_code == 422, rejected.text
        assert "cannot draw a relic" in rejected.text
        assert flow.state()["players"][flow.other]["relics"] == []
    finally:
        flow.close()


def test_minister_antiquities_imperial_primary_draws_a_relic(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Imperium primary offers the relic instead of the public objective (same core point)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        data = flow.state()
        data["phase"] = "ACTION"
        data["active_player_id"] = flow.me
        data["players"][flow.me]["strategy_cards"] = [8]
        data["decks"]["agenda_laws"]["minister_antiquities"] = flow.me
        data["decks"]["relic_deck"] = ["absol_dynamiscore"]
        data["decks"]["relic_deck_seeded"] = True
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        flow.post("/strategy/play", {"player_id": flow.me, "initiative": 8})
        flow.post("/strategy/primary-step", {
            "player_id": flow.me, "payload": {"relic": True},
        })
        state = flow.state()
        assert "absol_dynamiscore" in state["players"][flow.me]["relics"]
    finally:
        flow.close()

def _seed_policy_deal(flow: Flow, cards: list[str]) -> None:
    """God-Mode: the law in play, a known action-card deck, a fresh status scoring step."""
    data = flow.state()
    data["decks"]["agenda_laws"]["minister_policy"] = flow.me
    data["decks"]["action_card_deck"] = list(cards)
    data["status"]["step"] = "SCORE_OBJECTIVES"
    data["status"]["done"] = []
    data["status"]["scored_public"] = []
    data["status"]["scored_secret"] = []
    data["active_player_id"] = flow.state()["seating_order"][0]
    resp = flow.client.put("/state", json=data)
    assert resp.status_code == 200, resp.text


def test_minister_policy_deals_the_status_phase_action_cards(
    pax_registry: StaticDataRegistry,
) -> None:
    """The owner deals players + 1 cards: 2 to themselves, 1 to each other player (PAX card)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        cards = sorted(pax_registry.catalog.all(ComponentCategory.ACTION_CARD))[:3]
        flow.to_status()
        _seed_policy_deal(flow, cards)
        hands = {
            pid: list(flow.state()["players"][pid]["private"]["action_cards"])
            for pid in (flow.me, flow.other)
        }
        order = flow.state()["seating_order"]
        for pid in order:
            flow.post("/status/finish-scoring", {"player_id": pid})
        state = flow.state()
        assert state["status"]["step"] == "SCORE_OBJECTIVES"  # steps 4-5 wait for the deal
        offers = flow.client.get("/offers", params={"player_id": flow.me}).json()["offers"]
        assert [offer["label"] for offer in offers] == [
            "Minister of Policy: deal the action cards"
        ], offers
        # The peek is the owner's alone: the other player sees no such offer.
        other_offers = flow.client.get(
            "/offers", params={"player_id": flow.other}
        ).json()["offers"]
        assert other_offers == []
        # A repeated finish-scoring during the pause must be refused and change nothing.
        revealed = len(state["objectives"]["revealed"])
        again = flow.post("/status/finish-scoring", {"player_id": order[-1]}, ok=False)
        assert again.status_code == 422, again.text
        assert "already finished scoring" in again.text
        unchanged = flow.state()
        assert len(unchanged["objectives"]["revealed"]) == revealed
        assert len(unchanged["pending_offers"]) == len(state["pending_offers"]) == 1
        offer = offers[0]
        inputs = {item["key"]: item for item in offer["inputs"]}
        assert "deal" in inputs and inputs["deal"]["kind"] == "pairs"
        card = cards[0]
        flow.post("/offers/accept", {
            "actor_id": flow.me, "offer_id": offer["id"],
            "params": {"deal": [f"{card}>{flow.other}"]},
        })
        after = flow.state()
        mine = after["players"][flow.me]["private"]["action_cards"]
        theirs = after["players"][flow.other]["private"]["action_cards"]
        assert len(theirs) == len(hands[flow.other]) + 1
        assert card in theirs
        assert len(mine) == len(hands[flow.me]) + 2
        assert set(cards) - {card} <= set(mine)
        assert after["status"]["step"] == "REDISTRIBUTE"
        assert any(
            row.get("label") == "drew_action_cards"
            for row in after["status"]["log"]
        )
        # The feed reports the dealt cards by count, never by id.
        facts = _history_facts(flow)
        dealt = [f for f in facts if f["type"] == "hand" and f["value"] == "action_cards"]
        assert dealt, facts
        assert all(f.get("delta") for f in dealt), dealt  # counts, never card ids
    finally:
        flow.close()

# =========================================================================================
# Agenda-phase API flows (T-0198 review): Minister of Antiquities via Incentive Program,
# Search Warrant take-over, Shared Research multi-explore
# =========================================================================================


def _agenda_ready(flow: Flow, card: str, *, laws: dict[str, str] | None = None) -> None:
    """God-Mode: the agenda phase at REVEAL, a seeded deck, the speaker, the laws in play."""
    data = flow.state()
    data["phase"] = "AGENDA"
    data["agenda"] = {"step": "REVEAL"}
    data["decks"]["agenda_deck"] = [card]
    data["decks"]["agenda_deck_seeded"] = True
    data["speaker_id"] = flow.me
    data["active_player_id"] = flow.me
    data["decks"]["agenda_laws"].update(laws or {})
    resp = flow.client.put("/state", json=data)
    assert resp.status_code == 200, resp.text


def _vote(flow: Flow, pid: str, outcome: str) -> None:
    """That player's agenda turn: exhausts one home planet for ``outcome``."""
    home = str(flow.state()["players"][pid]["home_position"])
    planet = str(flow.planets(home)[0])
    flow.post("/agenda/vote", {"player_id": pid, "outcome": outcome, "planets": [planet]})


def _abstain(flow: Flow, pid: str) -> None:
    flow.post("/agenda/abstain", {"player_id": pid})


def _votes(flow: Flow, outcomes: dict[str, str]) -> None:
    """Votes in the state's own order (the speaker votes last); ``abstain`` = no vote."""
    for pid in flow.state()["agenda"]["vote_order"]:
        outcome = outcomes.get(pid, "")
        if outcome == "abstain":
            _abstain(flow, pid)
        elif outcome:
            _vote(flow, pid, outcome)


def _offer_for(flow: Flow, pid: str, label: str) -> dict[str, Any]:
    offers = flow.client.get("/offers", params={"player_id": pid}).json()["offers"]
    found = [offer for offer in offers if offer["label"] == label]
    assert found, [(offer["label"], offer["player"]) for offer in offers]
    chosen: dict[str, Any] = found[0]
    return chosen


def test_minister_antiquities_in_the_incentive_program_window(
    pax_registry: StaticDataRegistry,
) -> None:
    """absol-faq 146-149: the owner takes a relic instead of scoring AND still draws the cards."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        cards = sorted(pax_registry.catalog.all(ComponentCategory.ACTION_CARD))[:4]
        data = flow.state()
        data["decks"]["relic_deck"] = ["absol_dynamiscore"]
        data["decks"]["relic_deck_seeded"] = True
        data["decks"]["action_card_deck"] = cards
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        _agenda_ready(flow, "incentive", laws={"minister_antiquities": flow.me})
        flow.post("/agenda/reveal", {"player_id": flow.me})
        _votes(flow, {flow.me: "for", flow.other: "abstain"})
        flow.post("/agenda/confirm", {"player_id": flow.me})
        offer = _offer_for(flow, flow.me, "Incentive Program: score, relic or draw")
        options = {
            option["value"]
            for item in offer["inputs"]
            for option in item["options"]
        }
        assert "relic" in options, options
        flow.post("/offers/accept", {
            "actor_id": flow.me, "offer_id": offer["id"], "params": {"take": "relic"},
        })
        state = flow.state()
        assert "absol_dynamiscore" in state["players"][flow.me]["relics"]
        assert len(state["players"][flow.me]["private"]["action_cards"]) >= 2
    finally:
        flow.close()


def test_search_warrant_token_holder_takes_the_returned_secret(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_agendas (Search Warrant): the token holder is offered the secret the owner must return."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        secrets = sorted(pax_registry.catalog.all(ComponentCategory.SECRET_OBJECTIVE))
        data = flow.state()
        data["decks"]["secret_objective_deck"] = list(secrets[:4])
        data["players"][flow.me]["scored_secrets"] = list(secrets[4:7])
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        _agenda_ready(flow, "warrant")
        flow.post("/agenda/reveal", {"player_id": flow.me})
        _votes(flow, {flow.me: flow.me, flow.other: flow.me})
        flow.post("/agenda/confirm", {"player_id": flow.me})
        offer = _offer_for(
            flow, flow.other, "Search Warrant: take the discarded secret objective"
        )
        taken = str(offer["inputs"][0]["options"][0]["value"])
        flow.post("/offers/accept", {
            "actor_id": flow.other, "offer_id": offer["id"],
            "params": {"objectives": [taken]},
        })
        state = flow.state()
        assert taken in state["players"][flow.other]["private"]["secret_objectives"]
        assert taken not in state["players"][flow.me]["private"]["secret_objectives"]
    finally:
        flow.close()


def test_shared_research_explores_any_frontier_tokens_of_anomaly_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_agendas: the top For voter explores the frontier tokens of anomaly systems with ships."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        grid = flow.grid()
        systems = flow.state()["systems"]
        anomalies = [
            position for position in sorted(systems)
            if grid.anomalies_at(position) and systems[position]["frontier_token"]
        ]
        assert len(anomalies) >= 2, anomalies
        first, second = anomalies[:2]
        flow.space(first, flow.me, {"destroyer": 1})
        flow.space(second, flow.me, {"destroyer": 1})
        _agenda_ready(flow, "shared_research")
        flow.post("/agenda/reveal", {"player_id": flow.me})
        _votes(flow, {flow.me: "for", flow.other: "abstain"})
        flow.post("/agenda/confirm", {"player_id": flow.me})
        offer = _offer_for(flow, flow.me, "Shared Research: frontier tokens to explore")
        flow.post("/offers/accept", {
            "actor_id": flow.me, "offer_id": offer["id"],
            "params": {"positions": [first, second]},
        })
        state = flow.state()
        assert state["exploration"] is not None
        assert sorted(state["exploration"]["frontier_queue"]) == sorted([first, second])
    finally:
        flow.close()


# =============================================================================
# T-0196: the three Absol agendas that used to resolve as text only, through the API
# =============================================================================

_ALPHA_TILE, _BETA_TILE = "39", "40"


def _wormhole_systems(flow: Flow, tiles: list[str]) -> list[str]:
    """Turn systems outside the home systems into wormhole tiles; returns their positions."""
    state = flow.state()
    homes = {str(player["home_position"]) for player in state["players"].values()}
    positions = [p for p in sorted(state["systems"]) if p not in homes][: len(tiles)]

    def patch(s: dict[str, object]) -> None:
        systems = s["systems"]
        assert isinstance(systems, dict)
        for position, tile in zip(positions, tiles, strict=True):
            system = systems[position]
            system["system_id"] = tile
            system["space_units"] = {}

    flow.edit(patch)
    return positions


def test_unconventional_measures_through_the_api(pax_registry: StaticDataRegistry) -> None:
    """For: "For" voters draw 2 action cards; the "Against" voter picks a pool for 1 token."""
    flow = Flow(pax_registry, "jolnar", other="letnev", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["unconventional", "mutiny"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        before = flow.state()["players"][flow.me]["private"]["action_cards"]
        mine = flow.state()["players"][flow.me]
        theirs = flow.state()["players"][flow.other]
        _close_vote(flow, speaker, {flow.me: "for", flow.other: "against"})
        # jolnar (influence 5) outvotes letnev (influence 1): the "For" clause resolves.
        hand = flow.state()["players"][flow.me]["private"]["action_cards"]
        assert len(hand) == len(before) + 2

        offer = flow.offer("Unconventional Measures", flow.other)
        assert offer["inputs"][0]["key"] == "pools"
        flow.accept("Unconventional Measures", {"pools": ["strategic"]}, pid=flow.other)
        after = flow.state()["players"][flow.other]
        assert after["strategic_cc"] == theirs["strategic_cc"] + 1
        assert after["cc_reinf"] == theirs["cc_reinf"] - 1
        unchanged = flow.state()["players"][flow.me]
        assert unchanged["strategic_cc"] == mine["strategic_cc"]  # no token for a "For" voter
    finally:
        flow.close()


def test_wormhole_reconstruction_through_the_api(pax_registry: StaticDataRegistry) -> None:
    """Against: with no "For" vote, the speaker places a command token per "Against" voter."""
    flow = Flow(pax_registry, "jolnar", other="letnev", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["wormhole_recon", "mutiny"])
        first, second = _wormhole_systems(flow, [_ALPHA_TILE, _BETA_TILE])
        before = {
            pid: flow.state()["players"][pid]["cc_reinf"] for pid in (flow.me, flow.other)
        }
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "against", flow.other: "against"})
        assert not flow.state()["decks"]["agenda_laws"].get("wormhole_recon")
        placed: list[str] = []
        for _ in range(len(flow.state()["players"])):
            offer = flow.offer("Wormhole Reconstruction", speaker)
            assert offer["name"] == "Wormhole Reconstruction: place a command token"
            system = next(
                option["value"] for option in offer["inputs"][0]["options"]
                if option["value"] in (first, second)
            )
            flow.accept("Wormhole Reconstruction", {"system": system}, pid=speaker)
            placed.append(system)
        state = flow.state()
        owners = [
            pid for position in sorted(set(placed))
            for pid in state["systems"][position]["command_tokens"]
        ]
        assert sorted(owners) == sorted([flow.me, flow.other])
        for pid, count in before.items():
            assert state["players"][pid]["cc_reinf"] == count - 1  # one token taken
        assert not flow.has_offer("Wormhole Reconstruction", speaker)
    finally:
        flow.close()


def test_wormhole_research_through_the_api(pax_registry: StaticDataRegistry) -> None:
    """Ships in an alpha and a beta system research within the cap; the top "For" voter gains."""
    flow = Flow(pax_registry, "jolnar", other="letnev", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["wormhole_research", "mutiny"])
        mine, theirs = _wormhole_systems(flow, [_ALPHA_TILE, _BETA_TILE])
        flow.space(mine, flow.me, {"cruiser": 1})
        flow.space(theirs, flow.other, {"cruiser": 1})
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "for", flow.other: "for"})
        researched = ""
        for _ in range(2):
            if flow.has_offer("Wormhole Research: research a technology", flow.me):
                flow.accept(
                    "Wormhole Research: research a technology",
                    {"research": {"tech": None}}, pid=flow.me,
                )
                continue
            offer = flow.offer("Wormhole Research: research a technology", flow.other)
            field = offer["inputs"][0]
            assert field["kind"] == "research"
            tech = next(
                row["id"] for row in field["research"]["tree"]
                if row["status"] == "available"
            )
            flow.accept("Wormhole Research", {"research": {"tech": tech}}, pid=flow.other)
            researched = tech
        assert researched in flow.state()["players"][flow.other]["technologies"]

        offer = flow.offer("Wormhole Research", flow.me)
        assert offer["name"] == "Wormhole Research: gain a researched technology"
        values = [option["value"] for option in offer["inputs"][0]["options"]]
        assert researched in values
        flow.accept("Wormhole Research", {"tech": researched}, pid=flow.me)
        assert researched in flow.state()["players"][flow.me]["technologies"]
    finally:
        flow.close()


# =============================================================================
# T-0221: Research Grant Reallocation - the elected player may use Inheritance Systems
# =============================================================================


def test_research_grant_uses_inheritance_systems_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The elected L1Z1X player skips prerequisites, paying the card's own price (T-0221)."""
    flow = Flow(pax_registry, "l1z1x", other="arborec", pax=True)
    try:
        _give_technology(flow, "is")
        flow.player(lambda p: p.__setitem__("trade_goods", 2))
        speaker = _to_pax_agenda(flow, ["grant_reallocation", "mutiny"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.other: flow.me})  # the rival votes for me, I abstain
        offer = flow.offer("Research Grant Allocation", flow.me)
        research = offer["inputs"][0]["research"]
        # The card stays in the form: the skip is the player's own, separately paid.
        assert [skip["card"] for skip in research["paid_skips"]] == ["is"]
        target = next(
            row for row in research["tree"]
            if row["status"] == "skippable" and row["prerequisites"] and not row["faction"]
        )
        before = flow.state()["players"][flow.me]
        flow.accept("Research Grant Allocation", {
            "research": {"tech": target["id"], "skips": ["paid:is||2"]},
        }, pid=flow.me)
        after = flow.state()["players"][flow.me]
        assert target["id"] in after["technologies"]
        assert "is" in after["exhausted_technologies"]  # the card is exhausted
        assert after["trade_goods"] == before["trade_goods"] - 2  # the skip's own 2 resources
        assert after["exhausted_planets"] == before["exhausted_planets"]  # research is free
    finally:
        flow.close()

