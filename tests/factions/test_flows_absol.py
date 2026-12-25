"""PAX relic units through the real API (T-0176, R67 §67.8 points 3/4/6).

Two scenarios a player can drive in the client: Tyrant's Lament DEPLOY at the end of a turn, and
an opponent's action card aimed at the Plenary Orbital's planet being rejected by the server while
the owner's own card on that planet resolves. The immunity itself is unit-tested in
``tests/test_pax_relic_immunity.py``; this file proves the offer and the 422 path.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import capacity, exploration, variants
from src.core.components import ComponentCategory
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow
from tests.test_exploration import _choice_card_id
from tests.test_pax_ruling_coverage import pax_ruling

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
        # T-0863: pass only - the held end-of-turn window offers the relic for me to answer.
        flow.player(
            lambda p: p.update(exhausted_strategy_cards=list(p["strategy_cards"])),
            flow.me,
        )
        flow.post("/turn/pass", {"player_id": flow.me})
        flow.pass_reactions()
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
        flow.finish_scoring()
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
        flow.finish_scoring()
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
        # T-0863: pass only - the held end-of-turn window keeps Bio-Stims waiting for me.
        flow.player(
            lambda p: p.update(exhausted_strategy_cards=list(p["strategy_cards"])),
            flow.me,
        )
        flow.post("/turn/pass", {"player_id": flow.me})
        flow.pass_reactions()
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
        speaker = {"player_id": flow.state()["speaker_id"]}
        flow.post("/status/reveal", speaker)
        state = flow.state()
        assert state["status"]["step"] == "REVEAL_OBJECTIVE"  # steps 4-5 wait for the deal
        offers = flow.client.get("/offers", params={"player_id": flow.me}).json()["offers"]
        assert [offer["label"] for offer in offers] == [
            "Minister of Policy: deal the action cards"
        ], offers
        # The peek is the owner's alone: the other player sees no such offer.
        other_offers = flow.client.get(
            "/offers", params={"player_id": flow.other}
        ).json()["offers"]
        assert other_offers == []
        # A repeated reveal or finish-scoring during the pause is refused and changes nothing.
        revealed = len(state["objectives"]["revealed"])
        again = flow.post("/status/finish-scoring", {"player_id": order[-1]}, ok=False)
        assert again.status_code == 422, again.text
        again = flow.post("/status/reveal", speaker, ok=False)
        assert again.status_code == 422, again.text
        assert "already revealed" in again.text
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


def test_skip_phase_gets_past_the_reveal_and_the_deal_of_minister_policy(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0944: the host's "Skip phase" passes the face-down objective and the waiting deal."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        flow.to_status()
        cards = sorted(pax_registry.catalog.all(ComponentCategory.ACTION_CARD))[:3]
        _seed_policy_deal(flow, cards)
        for pid in flow.state()["seating_order"]:
            flow.post("/status/finish-scoring", {"player_id": pid})
        before = flow.state()
        assert before["status"]["step"] == "REVEAL_OBJECTIVE"
        flow.post("/phase/skip")
        after = flow.state()
        assert after["phase"] != "STATUS"
        assert after["objectives"]["revealed"] == [
            *before["objectives"]["revealed"], before["objectives"]["stage1_deck"][0],
        ]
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


def _exploration(flow: Flow) -> dict[str, Any]:
    view: dict[str, Any] = flow.client.get("/exploration").json()
    return view


def _resolve_revealed(flow: Flow) -> None:
    """The explorer resolves the revealed card with its first enabled option."""
    option = next(o for o in _exploration(flow)["current"]["options"] if o["enabled"])
    body = {"option": option["id"]}
    if option["params"]:
        body["param"] = option["params"][0]["id"]
    flow.post("/exploration/resolve", body)


def test_shared_research_holds_the_agenda_until_the_top_voter_is_done(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0929 attempt 4: the top voter is neither the speaker nor the active player. They pick
    the token on the map, resolve the card and close with Done; the speaker waits for all of it."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        grid = flow.grid()
        systems = flow.state()["systems"]
        token = next(
            position for position in sorted(systems)
            if grid.anomalies_at(position) and systems[position]["frontier_token"]
        )
        flow.space(token, flow.other, {"destroyer": 1})
        flow.set_deck(
            "exploration_deck", [_choice_card_id(pax_registry, "frontier")], key="frontier"
        )
        _agenda_ready(flow, "shared_research")
        flow.post("/agenda/reveal", {"player_id": flow.me})
        _votes(flow, {flow.me: "abstain", flow.other: "for"})
        flow.post("/agenda/confirm", {"player_id": flow.me})
        assert flow.state()["active_player_id"] == flow.me

        def speaker_waits(reason: str) -> None:
            refused = flow.post("/agenda/continue", {"player_id": flow.me}, ok=False)
            assert refused.status_code == 422 and reason in refused.json()["detail"]
            assert flow.state()["agenda"]["step"] == "RESOLVED"

        flow.accept("Shared Research: frontier tokens to explore", {"positions": [token]},
                    pid=flow.other)
        speaker_waits("wait for their decisions")  # the token is not picked on the map yet
        assert flow.state()["systems"][token]["frontier_token"]
        flow.accept("Explore the frontier tokens in your order", {"position": token},
                    pid=flow.other)
        view = _exploration(flow)
        assert view["current"]["card"]["deck"] == "frontier" and not view["done"]
        assert flow.state()["exploration"]["player_id"] == flow.other
        speaker_waits("exploration")  # the card is revealed
        _resolve_revealed(flow)
        assert _exploration(flow)["done"]
        speaker_waits("exploration")  # Done is not clicked
        flow.post("/exploration/finish")
        flow.post("/agenda/continue", {"player_id": flow.me})
        agenda = flow.state()["agenda"]
        assert agenda is None or agenda["step"] != "RESOLVED"
    finally:
        flow.close()


def test_preservation_pays_before_the_draw_and_never_twice(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0929 attempt 4, the law For: a person who gains two paid planets is asked about each
    one, pays with the answer, draws by hand for free, and may still decline the next planet."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        def cost(planet: str) -> int:
            traits = exploration.planet_traits(pax_registry, planet)
            return {"industrial": 1, "cultural": 2}.get(",".join(traits), 0)

        tile = next(
            tile_id for tile_id, tile in sorted(pax_registry.systems.items())
            if len(tile.planets) == 2 and not tile.anomalies
            and all(cost(p) for p in tile.planets)
            and not any(pax_registry.planets[p].faction_homeworld for p in tile.planets)
        )
        position, _ = flow.plain_pair()
        flow.set_tile(position, tile)
        planets = flow.planets(position)
        for planet in planets:
            trait = exploration.planet_traits(pax_registry, planet)[0]
            flow.set_deck(
                "exploration_deck", [_choice_card_id(pax_registry, trait)] * 2, key=trait
            )
        data = flow.state()
        data["decks"]["agenda_laws"]["absol_sites"] = "for"
        data["players"][flow.me]["trade_goods"] = 5  # enough for both planets
        assert flow.client.put("/state", json=data).status_code == 200
        flow.space(position, flow.me, {"carrier": 1, "infantry": 2})
        flow.activate(position)
        flow.decline_all()
        flow.to_step("INVASION")
        if flow.state()["invasion"] is None:
            flow.post("/tactical/invasion/begin")
        flow.post("/tactical/invasion/commit", {"commits": [
            {"planet": planet, "baseType": "infantry", "count": 1} for planet in planets
        ]})
        label = "Preservation of Historical Sites: explore and pay, or decline"
        for _ in range(8):
            if flow.has_offer(label):
                break
            flow.post("/tactical/invasion/next")

        def purse() -> tuple[int, int]:
            """(ready influence, trade goods) of the explorer."""
            me = flow.state()["players"][flow.me]
            ready = [p for p in me["controlled_planets"] if p not in me["exhausted_planets"]]
            return sum(pax_registry.planets[p].influence or 0 for p in ready), me["trade_goods"]

        asked = flow.offer(label)
        first = next(p for p in planets if cost(p) and _asked_planet(flow, label) == p)
        second = next(p for p in planets if p != first)
        # The question names the price, is mandatory and comes BEFORE any card or payment.
        assert asked["mandatory"]
        assert f"for {cost(first)} influence?" in asked["inputs"][0]["label"]
        assert not _exploration(flow)["active"]
        before = purse()

        flow.accept(label, {"explore": "yes"})
        paid = purse()
        assert sum(before) - sum(paid) >= cost(first) and paid != before
        view = _exploration(flow)
        assert view["current"] is None and [q["planet"] for q in view["queue"]] == [first]
        # The next paid planet is already asked about; it neither blocks the draw nor is charged.
        assert _asked_planet(flow, label) == second
        flow.post("/exploration/draw", {"planet": first})
        assert _exploration(flow)["current"]["planet"] == first
        assert purse() == paid  # the draw itself costs nothing more
        _resolve_revealed(flow)
        flow.accept(label, {"explore": "no"})
        view = _exploration(flow)
        assert view["done"] and [entry["planet"] for entry in view["log"]] == [first]
        state = flow.state()
        assert state["systems"][position]["planet_owners"][second] == flow.me  # still gained
        assert not flow.offers()
        flow.post("/exploration/finish")
        flow.post("/tactical/invasion/next")
        assert flow.state()["invasion"] is None  # the action goes on
    finally:
        flow.close()


def _asked_planet(flow: Flow, label: str) -> str:
    """The planet the open paid-exploration question is about."""
    return str(next(
        offer["ctx"]["planet"] for offer in flow.state()["pending_offers"]
        if offer["label"] == label
    ))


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


# =============================================================================
# T-0372 (W3-AG-6): C_agendas discretionary-spending ... term-limits
# =============================================================================


def _ag6_home_dock(flow: Flow) -> str:
    planet = str(flow.planets(flow.home)[0])
    flow.ground(flow.home, planet, flow.me, {"spacedock": 1})
    return planet


def _ag6_menu_player(flow: Flow) -> str | None:
    """The player whose Discretionary Spending menu is currently open, if any."""
    for pid in dict.fromkeys([flow.me, flow.other]):
        if flow.has_offer("Discretionary Spending", pid):
            return str(pid)
    return None


def _ag6_finish_menus(flow: Flow, skip: str = "") -> None:
    """Answer 'done' to every open spending menu except ``skip``'s, in the order offered."""
    for _ in range(12):
        pid = _ag6_menu_player(flow)
        if pid is None or pid == skip:
            return
        flow.accept("Discretionary Spending", {"item": "done"}, pid=pid)


def _ag6_abstain_resolve(flow: Flow, speaker: str, outcome: str = "for") -> None:
    """Resolve the open agenda with everyone abstaining (the speaker decides the outcome)."""
    while (voter := _pending_voter(flow)) is not None:
        flow.post("/agenda/abstain", {"player_id": voter})
    step = flow.state()["agenda"]["step"]
    if step == "TIEBREAK":
        flow.post("/agenda/decide", {"player_id": speaker, "outcome": outcome})
    if flow.state()["agenda"]["step"] == "COUNTED":
        flow.post("/agenda/confirm", {"player_id": speaker})
    flow.pass_reactions()


def _ag6_emergency_effects(flow: Flow) -> list[dict[str, Any]]:
    return [
        effect for effect in flow.state()["active_effects"]
        if effect["key"] == "agenda:emergency_session"
    ]


@pax_ruling(
    "C_agendas/discretionary-spending/1",
    "C_agendas/discretionary-spending/3",
)
def test_ag6_discretionary_any_order_voting_order_once_each(
    pax_registry: StaticDataRegistry,
) -> None:
    """Any order (research, produce, research again), voting order, one decision at a time,
    and a system/planet chosen once per card (T-0372)."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["absol_spending", "mutiny"])
        _ag6_home_dock(flow)
        flow.player(lambda p: p.__setitem__("trade_goods", 30), pid=flow.me)
        flow.post("/agenda/reveal", {"player_id": speaker})
        vote_order = list(flow.state()["agenda"]["vote_order"])
        _close_vote(flow, speaker, {flow.me: "for"})
        flow.pass_reactions()
        # One decision at a time, in voting order: the first menu belongs to vote_order[0].
        first = _ag6_menu_player(flow)
        assert first == vote_order[0], (first, vote_order, flow.offers(first or flow.me))
        assert first is not None
        assert _ag6_menu_player(flow) == first
        _ag6_finish_menus(flow, skip=first)
        if first != flow.me:
            flow.accept("Discretionary Spending", {"item": "done"}, pid=first)
        # My turn in the menu: research FIRST (not the printed order).
        offer = flow.offer("Discretionary Spending", flow.me)
        techs = [
            field for field in offer["inputs"] if field["key"] == "techs"
        ][0]["options"]
        first_tech = str(techs[0]["value"])
        planet = str(flow.planets(flow.home)[0])
        flow.accept(
            "Discretionary Spending", {"item": "research", "techs": [first_tech]},
            pid=flow.me,
        )
        assert first_tech in flow.state()["players"][flow.me]["technologies"]
        # Then PRODUCTION in my home system (the menu opens the real window).
        flow.accept(
            "Discretionary Spending",
            {"item": "production", "production_position": flow.home}, pid=flow.me,
        )
        assert flow.client.get("/tactical/production/view").json()["active"]
        flow.post("/tactical/production/skip-grant", {})
        flow.pass_reactions()
        # The same system may not be chosen again for this card.
        offer = flow.offer("Discretionary Spending", flow.me)
        positions: list[Any] = next(
            (field["options"] for field in offer["inputs"]
             if field["key"] == "production_position"), []
        )
        assert flow.home not in [option["value"] for option in positions], positions
        # Then a SECOND research, after production: any order holds.
        from src.core import technology

        techs = [
            field for field in offer["inputs"] if field["key"] == "techs"
        ][0]["options"]
        owned_counts: dict[str, int] = {}
        for owned in flow.state()["players"][flow.me]["technologies"]:
            colour = technology.tech_color(pax_registry.technologies[owned])
            if colour is not None:
                owned_counts[colour] = owned_counts.get(colour, 0) + 1

        def _researchable_now(option: dict[str, Any]) -> bool:
            tech = pax_registry.technologies[str(option["value"])]
            return all(
                owned_counts.get(colour, 0) >= count
                for colour, count in technology.prerequisites(tech).items()
            )

        second_tech = next(
            str(option["value"]) for option in techs
            if option["value"] != first_tech and _researchable_now(option)
        )
        flow.accept(
            "Discretionary Spending", {"item": "research", "techs": [second_tech]},
            pid=flow.me,
        )
        assert second_tech in flow.state()["players"][flow.me]["technologies"]
        # Placing a structure burns that planet for the rest of this card.
        flow.accept(
            "Discretionary Spending",
            {"item": "structure", "structure": "pds", "structure_planet": planet},
            pid=flow.me,
        )
        offer = flow.offer("Discretionary Spending", flow.me)
        planets: list[Any] = next(
            (field["options"] for field in offer["inputs"]
             if field["key"] == "structure_planet"), []
        )
        assert planet not in [option["value"] for option in planets], planets
        flow.accept("Discretionary Spending", {"item": "done"}, pid=flow.me)
        _ag6_finish_menus(flow)
        flow.post("/agenda/continue", {"player_id": speaker})
        assert flow.state()["agenda"]["step"] in ("REVEAL", "COMPLETE")
    finally:
        flow.close()


@pax_ruling("C_agendas/discretionary-spending/4")
def test_ag6_discretionary_research_meets_prerequisites(
    pax_registry: StaticDataRegistry,
) -> None:
    """The menu research is normal research: prerequisites apply (and legal techs are offered)."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["absol_spending", "mutiny"])
        flow.player(lambda p: p.__setitem__("trade_goods", 30), pid=flow.me)
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "for"})
        flow.pass_reactions()
        _ag6_finish_menus(flow, skip=flow.me)
        assert _ag6_menu_player(flow) == flow.me
        offer = flow.offer("Discretionary Spending", flow.me)
        techs_field = next(
            field for field in offer["inputs"] if field["key"] == "techs"
        )
        offered = [str(option["value"]) for option in techs_field["options"]]
        from src.core import technology

        locked = next(
            tech_id for tech_id, tech in sorted(pax_registry.technologies.items())
            if not tech.faction and sum(technology.prerequisites(tech).values()) >= 2
            and tech_id not in offered
        )
        assert locked not in offered, "a tech with unmet prerequisites is not offered"
        bad = flow.post("/offers/accept", {
            "actor_id": flow.me, "offer_id": offer["id"],
            "params": {"item": "research", "techs": [locked]},
        }, ok=False)
        assert bad.status_code == 422, bad.text
        legal = offered[0]
        flow.accept(
            "Discretionary Spending", {"item": "research", "techs": [legal]}, pid=flow.me,
        )
        assert legal in flow.state()["players"][flow.me]["technologies"]
    finally:
        flow.close()


@pax_ruling("C_agendas/discretionary-spending/5")
def test_ag6_discretionary_against_halves_rounding_up_not_a_spend(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: everyone but the top Against voter loses half their TG, rounding up;
    the loss exhausts no planet and spends no commodity (it is not a spend)."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["absol_spending", "mutiny"])
        flow.player(lambda p: p.__setitem__("trade_goods", 5), pid=flow.me)
        flow.player(lambda p: p.__setitem__("trade_goods", 5), pid=flow.other)
        exhausted_before = list(flow.state()["players"][flow.other]["exhausted_planets"])
        commodities_before = flow.state()["players"][flow.other]["commodities"]
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "against"})  # I am the top (only) Against voter
        flow.pass_reactions()
        state = flow.state()
        assert state["players"][flow.me]["trade_goods"] == 5  # the top voter keeps theirs
        assert state["players"][flow.other]["trade_goods"] == 2  # loses ceil(5/2) = 3
        rival = state["players"][flow.other]
        assert rival["exhausted_planets"] == exhausted_before  # no planet was exhausted to pay
        assert rival["commodities"] == commodities_before  # no commodity was spent either
    finally:
        flow.close()


@pax_ruling("C_agendas/discretionary-spending/2")
def test_ag6_discretionary_asn_only_after_the_agenda(
    pax_registry: StaticDataRegistry,
) -> None:
    """With Agency Supply Network the player finishes the agenda and every purchase first,
    THEN uses the PRODUCTION of a unit that did not produce during the agenda."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["absol_spending", "mutiny"])
        _ag6_home_dock(flow)
        position, _neighbour = flow.plain_pair()
        flow.set_tile(position, "10")
        second_planet = str(flow.planets(position)[0])
        flow.ground(position, second_planet, flow.me, {"spacedock": 1})
        _give_technology(flow, "asn")
        flow.player(lambda p: p.__setitem__("trade_goods", 30), pid=flow.me)
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "for"})
        flow.pass_reactions()
        _ag6_finish_menus(flow, skip=flow.me)
        flow.accept(
            "Discretionary Spending",
            {"item": "production", "production_position": flow.home}, pid=flow.me,
        )
        flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "fighter", "count": 1}],
            "spend": {"planets": [], "tradeGoods": 1},
        })
        # Finish the agenda's production window: the spending menu resumes, but the
        # Agency Supply Network offer must still wait for the remaining purchases.
        flow.post("/tactical/production/skip-grant", {})
        flow.pass_reactions()
        assert _ag6_menu_player(flow) == flow.me  # the menu resumed uninterrupted
        premature = flow.has_offer("Agency Supply Network", flow.me)
        _ag6_finish_menus(flow)
        flow.pass_reactions()
        assert not premature, "ASN must wait until the agenda's purchases are finished"
        offer = flow.offer("Agency Supply Network", flow.me)
        values = [str(option["value"]) for option in offer["inputs"][0]["options"]]
        assert any(value.startswith(f"{position}|") for value in values), values
        assert not any(value.startswith(f"{flow.home}|") for value in values), values
    finally:
        flow.close()


@pax_ruling("C_agendas/discretionary-spending/2")
def test_ag6_discretionary_asn_two_holders_each_get_offer_after_menu(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0419: TWO Agency Supply Network holders both produce during Discretionary Spending;
    after the whole menu each of them gets their own ASN offer, in voting order, excluding
    the system where they produced during the agenda."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["absol_spending", "mutiny"])
        _ag6_home_dock(flow)
        other_home_planet = str(flow.planets(flow.other_home)[0])
        flow.ground(flow.other_home, other_home_planet, flow.other, {"spacedock": 1})
        # A spare production system per holder, untouched during the menu.
        spare_me, spare_other = flow.plain_pair()
        flow.set_tile(spare_me, "10")
        flow.ground(
            spare_me, str(flow.planets(spare_me)[0]), flow.me, {"spacedock": 1}
        )
        flow.set_tile(spare_other, "11")
        flow.ground(
            spare_other, str(flow.planets(spare_other)[0]), flow.other, {"spacedock": 1}
        )
        _give_technology(flow, "asn")
        flow.player(lambda p: p["technologies"].append("asn"), pid=flow.other)
        for pid in (flow.me, flow.other):
            flow.player(lambda p: p.__setitem__("trade_goods", 30), pid=pid)
        flow.post("/agenda/reveal", {"player_id": speaker})
        vote_order = list(flow.state()["agenda"]["vote_order"])
        _close_vote(flow, speaker, {flow.me: "for"})
        flow.pass_reactions()
        homes = {flow.me: flow.home, flow.other: flow.other_home}
        spares = {flow.me: spare_me, flow.other: spare_other}
        factions = {
            pid: str(flow.state()["players"][pid]["faction"])
            for pid in (flow.me, flow.other)
        }
        # Both holders produce at home, one menu at a time, in voting order.
        for expected in vote_order:
            assert _ag6_menu_player(flow) == expected
            flow.accept(
                "Discretionary Spending",
                {"item": "production", "production_position": homes[expected]},
                pid=expected,
            )
            flow.post("/tactical/produce", {
                "faction": factions[expected],
                "orders": [{"baseType": "fighter", "count": 1}],
                "spend": {"planets": [], "tradeGoods": 1},
            })
            flow.post("/tactical/production/skip-grant", {})
            flow.pass_reactions()
            flow.accept("Discretionary Spending", {"item": "done"}, pid=expected)
            flow.pass_reactions()
            # No ASN offer while the spending chain is still open (after the last
            # player's "done" the chain closes and both offers appear).
            if expected != vote_order[-1]:
                assert not flow.has_offer("Agency Supply Network", expected)
                other_holder = next(pid for pid in vote_order if pid != expected)
                assert not flow.has_offer("Agency Supply Network", other_holder)
        assert _ag6_menu_player(flow) is None
        # After the menu: exactly one ASN offer per holder, created in voting order.
        pending = [
            str(o["player_id"])
            for o in flow.state()["pending_offers"]
            if "Agency Supply Network" in str(o.get("name") or o.get("label") or "")
        ]
        assert pending == vote_order, (pending, vote_order, flow.offers(flow.me))
        for pid in (flow.me, flow.other):
            mine = [
                o for o in flow.offers(pid)
                if "Agency Supply Network" in (o["name"] or o["label"] or "")
            ]
            assert len(mine) == 1, mine
            values = [str(option["value"]) for option in mine[0]["inputs"][0]["options"]]
            assert any(value.startswith(f"{spares[pid]}|") for value in values), values
            assert not any(value.startswith(f"{homes[pid]}|") for value in values), values
    finally:
        flow.close()


@pax_ruling(
    "C_agendas/emergency-session/1",
    "C_agendas/emergency-session/3",
    "C_agendas/emergency-session/4",
    "C_agendas/emergency-session/6",
)
def test_ag6_emergency_session_not_an_agenda_stacks_and_discards(
    pax_registry: StaticDataRegistry,
) -> None:
    """Not an agenda (next card opens for the same slot), copies stack (one extra agenda
    each), each is resolved after the second agenda one at a time and discarded once the
    additional agenda it granted has resolved (T-0372)."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        deck = [
            "absol_emergency1", "absol_emergency2",
            "mutiny", "mutiny", "mutiny", "mutiny",
        ]
        speaker = _to_pax_agenda(flow, deck)
        flow.post("/agenda/reveal", {"player_id": speaker})
        state = flow.state()
        assert state["agenda"]["agenda_id"] == "mutiny"  # the next card, same slot
        assert state["agenda"]["step"] == "VOTE"
        placed = [str(e["data"]["card"]) for e in _ag6_emergency_effects(flow)]
        assert placed == ["absol_emergency1", "absol_emergency2"]  # common play area
        history = state["agenda"]["history"]
        assert {"number": 1, "agenda": "absol_emergency1", "emergency": True} in history
        assert {"number": 1, "agenda": "absol_emergency2", "emergency": True} in history
        # Agendas 1-2 (the phase's own) resolve; the extras follow one at a time.
        # (Mutiny's winner takes the speaker token, so always ask the state who speaks now.)
        def current_speaker() -> str:
            return str(flow.state()["speaker_id"])

        _close_vote(flow, speaker, {flow.me: "for"})
        flow.pass_reactions()
        flow.post("/agenda/continue", {"player_id": current_speaker()})
        flow.post("/agenda/reveal", {"player_id": current_speaker()})
        _ag6_abstain_resolve(flow, current_speaker())
        flow.post("/agenda/continue", {"player_id": current_speaker()})
        flow.post("/agenda/reveal", {"player_id": current_speaker()})
        # Agenda 3 is the first extra (absol_emergency1's): as soon as it has resolved, that
        # copy is discarded (C_agendas/emergency-session/6) while the second copy is still
        # in play waiting for its own extra agenda (T-0416).
        _ag6_abstain_resolve(flow, current_speaker())
        flow.post("/agenda/continue", {"player_id": current_speaker()})
        state = flow.state()
        assert "absol_emergency1" in state["decks"]["agenda_discard"], state["decks"]
        assert "absol_emergency2" not in state["decks"]["agenda_discard"], state["decks"]
        assert [str(e["data"]["card"]) for e in _ag6_emergency_effects(flow)] == [
            "absol_emergency2"
        ]
        assert {"number": 3, "agenda": "absol_emergency1", "discarded": True} in state[
            "agenda"
        ]["history"]
        # The phase still owes the second copy's agenda, and the discard reached the feed now.
        assert state["agenda"]["agenda_number"] == 4
        payload = flow.client.get("/api/public/game/test/web-data").json()["gameState"][
            "agendaPhase"
        ]
        assert payload["totalAgendas"] == 4
        assert any(
            fact["type"] == "agenda" and fact["value"] == "absol_emergency1"
            for fact in _history_facts(flow)
        ), _history_facts(flow)
        flow.post("/agenda/reveal", {"player_id": current_speaker()})
        _ag6_abstain_resolve(flow, current_speaker())
        flow.post("/agenda/continue", {"player_id": current_speaker()})
        flow.pass_reactions()
        state = flow.state()
        assert state["phase"] == "STRATEGY"  # 2 own + 2 granted agendas, phase complete
        assert {"absol_emergency1", "absol_emergency2"} <= set(
            state["decks"]["agenda_discard"]
        )
        assert _ag6_emergency_effects(flow) == []
    finally:
        flow.close()


@pax_ruling("C_agendas/emergency-session/5")
def test_ag6_emergency_session_executive_order_grants_no_agenda(
    pax_registry: StaticDataRegistry,
) -> None:
    """A copy drawn by Executive Order grants no agenda and is discarded at once."""
    flow = Flow(pax_registry, "keleresm", pax=True)
    try:
        flow.player(lambda p: p["technologies"].append("executiveorder"))
        service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
        state = service.current_state().clone()
        state.decks.agenda_deck = ["absol_emergency1", "mutiny"]
        state.decks.agenda_deck_seeded = True
        service.replace_state(state, label="test")
        flow.post("/tactical/component-action", {
            "player_id": flow.me, "component_id": "executiveorder",
            "params": {"card": "top"},
        })
        flow.pass_reactions()
        state = flow.state()
        assert state["agenda"]["agenda_id"] == "mutiny"  # the next card is the executive agenda
        assert "absol_emergency1" in state["decks"]["agenda_discard"]
        assert _ag6_emergency_effects(flow) == []  # it granted nothing and stays nowhere
    finally:
        flow.close()


@pax_ruling(
    "C_agendas/emergency-session/2",
    "C_agendas/pax-magnifica-bellum-gloriosum/1",
    "C_agendas/pax-magnifica-bellum-gloriosum/2",
    "C_agendas/pax-magnifica-bellum-gloriosum/5",
)
def test_ag6_pax_against_skips_emergency_and_production_order(
    pax_registry: StaticDataRegistry,
) -> None:
    """Pax Against: the Emergency Session window is skipped (the copy stays for next phase),
    riders/production decisions finish first, every player may produce in voting order and
    the phase waits for each window, then it skips to Ready Planets (T-0372)."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(
            flow, ["absol_emergency1", "absol_pax", "mutiny", "mutiny"]
        )
        _ag6_home_dock(flow)
        flow.post("/agenda/reveal", {"player_id": speaker})
        assert flow.state()["agenda"]["agenda_id"] == "absol_pax"
        vote_order = list(flow.state()["agenda"]["vote_order"])
        _close_vote(flow, speaker, {flow.me: "against"})
        flow.pass_reactions()
        # Production offers come in voting order, one window at a time; the phase waits.
        seen: list[str] = []
        for _ in range(6):
            pid = next(
                (p for p in (flow.me, flow.other)
                 if flow.has_offer("Pax Magnifica: use PRODUCTION", p)),
                "",
            )
            if not pid:
                break
            seen.append(pid)
            if pid == flow.me:
                refused = flow.post(
                    "/agenda/continue", {"player_id": speaker}, ok=False
                )
                assert refused.status_code == 422, refused.text
                flow.accept(
                    "Pax Magnifica: use PRODUCTION", {"position": flow.home}, pid=pid
                )
                assert flow.client.get("/tactical/production/view").json()["active"]
                flow.post("/tactical/production/skip-grant", {})
            else:
                flow.accept(
                    "Pax Magnifica: use PRODUCTION", {"position": "none"}, pid=pid
                )
            flow.pass_reactions()
        assert seen == vote_order, (seen, vote_order)
        flow.post("/agenda/continue", {"player_id": speaker})
        flow.pass_reactions()
        state = flow.state()
        # The second agenda is skipped and the voted planets are ready again...
        assert state["phase"] == "STRATEGY"
        assert state["agenda"] is None
        assert all(
            not player["exhausted_planets"] for player in state["players"].values()
        )
        # ...and the Emergency Session copy stayed in the common play area, undiscarded.
        assert [str(e["data"]["card"]) for e in _ag6_emergency_effects(flow)] == [
            "absol_emergency1"
        ]
        assert "absol_emergency1" not in state["decks"]["agenda_discard"]
    finally:
        flow.close()


@pax_ruling(
    "C_agendas/emergency-session/2",
    "C_agendas/emergency-session/6",
    "C_agendas/pax-magnifica-bellum-gloriosum/1",
    "C_agendas/pax-magnifica-bellum-gloriosum/2",
    "C_agendas/pax-magnifica-bellum-gloriosum/5",
)
def test_ag6_pax_against_on_extra_agenda_keeps_second_copy(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against on the FIRST extra agenda (T-0416 attempt 2): that agenda resolved, so its
    copy (absol_emergency1) is already discarded, the phase jumps to Ready Planets, and the
    second copy - whose agenda never ran - stays in play for the next phase. At COMPLETE the
    phase total is the 3 agendas actually resolved, not 2 + copies still in play."""
    from src.core import agenda_phase
    from tests.pax_kit import bound_registry

    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        speaker = _to_pax_agenda(
            flow,
            ["absol_emergency1", "absol_emergency2", "mutiny", "mutiny", "absol_pax", "mutiny"],
        )
        _ag6_home_dock(flow)
        flow.post("/agenda/reveal", {"player_id": speaker})
        assert flow.state()["agenda"]["agenda_id"] == "mutiny"

        def current_speaker() -> str:
            return str(flow.state()["speaker_id"])

        # The phase's own two agendas resolve; the extras are still owed.
        _ag6_abstain_resolve(flow, speaker)
        flow.post("/agenda/continue", {"player_id": current_speaker()})
        flow.post("/agenda/reveal", {"player_id": current_speaker()})
        _ag6_abstain_resolve(flow, current_speaker())
        flow.post("/agenda/continue", {"player_id": current_speaker()})
        flow.post("/agenda/reveal", {"player_id": current_speaker()})
        # Agenda 3 (the first extra) is Pax Magnifica; "Against" skips the rest of the phase.
        assert flow.state()["agenda"]["agenda_id"] == "absol_pax"
        vote_order = list(flow.state()["agenda"]["vote_order"])
        _close_vote(flow, current_speaker(), {flow.me: "against"})
        flow.pass_reactions()
        seen: list[str] = []
        for _ in range(6):
            pid = next(
                (p for p in (flow.me, flow.other)
                 if flow.has_offer("Pax Magnifica: use PRODUCTION", p)),
                "",
            )
            if not pid:
                break
            seen.append(pid)
            if pid == flow.me:
                flow.accept(
                    "Pax Magnifica: use PRODUCTION", {"position": flow.home}, pid=pid
                )
                flow.post("/tactical/production/skip-grant", {})
            else:
                flow.accept(
                    "Pax Magnifica: use PRODUCTION", {"position": "none"}, pid=pid
                )
            flow.pass_reactions()
        assert seen == vote_order, (seen, vote_order)
        # Mid-phase the scheduled total is still 4 (2 own + 2 granted agendas).
        payload = flow.client.get("/api/public/game/test/web-data").json()["gameState"][
            "agendaPhase"
        ]
        assert payload["agendaNumber"] == 3 and payload["totalAgendas"] == 4, payload
        # The API commit auto-advances past COMPLETE, so capture that landing state with a
        # direct core continue on a clone: 3 agendas resolved, copy 2 kept for next phase.
        # (web-data's totalAgendas is exactly agendas_this_phase(state).)
        service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
        speaker_now = current_speaker()
        with bound_registry(pax_registry):
            completed = agenda_phase.continue_agenda(
                service.current_state().clone(), pax_registry, speaker_now
            )
        assert completed.agenda is not None
        assert completed.agenda.step.value == "COMPLETE", completed.agenda.step
        assert agenda_phase.agendas_this_phase(completed) == 3
        assert "absol_emergency1" in completed.decks.agenda_discard
        assert "absol_emergency2" not in completed.decks.agenda_discard
        kept = [
            e for e in completed.active_effects if e.key == agenda_phase.EMERGENCY_SESSION_KEY
        ]
        assert [e.data["card"] for e in kept] == ["absol_emergency2"]
        flow.post("/agenda/continue", {"player_id": speaker_now})
        flow.pass_reactions()
        state = flow.state()
        # Copy 1's granted agenda resolved: discarded. Copy 2 never ran: kept for next phase.
        assert "absol_emergency1" in state["decks"]["agenda_discard"], state["decks"]
        assert "absol_emergency2" not in state["decks"]["agenda_discard"], state["decks"]
        assert [str(e["data"]["card"]) for e in _ag6_emergency_effects(flow)] == [
            "absol_emergency2"
        ]
    finally:
        flow.close()


@pax_ruling("C_agendas/pax-magnifica-bellum-gloriosum/3")
def test_ag6_pax_ceasefires_given_in_voting_order(
    pax_registry: StaticDataRegistry,
) -> None:
    """For: each player reveals each own Ceasefire and gives each to another player in
    voting order, one note each (T-0372)."""
    flow = Flow(pax_registry, "hacan", "sol", "letnev", pax=True)
    try:
        speaker = _to_pax_agenda(flow, ["absol_pax", "mutiny"])
        players = [flow.me, flow.other, flow.third]
        for pid in players:
            note = f"{flow.state()['players'][pid]['color']}_cf"
            hand = flow.state()["players"][pid]["private"]["promissory_notes"]
            if note not in hand:
                def _append_note(player: dict[str, Any], n: str = note) -> None:
                    player["private"]["promissory_notes"].append(n)

                flow.player(_append_note, pid=pid)
        flow.post("/agenda/reveal", {"player_id": speaker})
        vote_order = list(flow.state()["agenda"]["vote_order"])
        _close_vote(flow, speaker, {flow.me: "for"})
        flow.pass_reactions()
        given: list[str] = []
        for _ in range(9):
            givers = [
                pid for pid in vote_order
                if flow.has_offer("Give a Ceasefire promissory note", pid)
            ]
            if not givers:
                break
            giver = givers[0]
            given.append(giver)
            receiver = next(pid for pid in vote_order if pid != giver)
            flow.accept(
                "Give a Ceasefire promissory note", {"receiver": receiver}, pid=giver
            )
            flow.pass_reactions()
        assert given == vote_order, (given, vote_order)
        state = flow.state()
        for pid in players:
            own = f"{state['players'][pid]['color']}_cf"
            assert own not in state["players"][pid]["private"]["promissory_notes"], pid
            holders = [
                other for other in players
                if own in state["players"][other]["private"]["promissory_notes"]
                + state["players"][other].get("promissory_notes_in_play", [])
            ]
            assert len(holders) == 1 and holders[0] != pid, (own, holders)
    finally:
        flow.close()


def _ag6_empty_tile(pax_registry: StaticDataRegistry) -> str:
    """A system tile with no planets and no anomalies (from the PAX catalog data)."""
    return next(
        system_id for system_id, tile in sorted(pax_registry.systems.items())
        if not tile.planets and not tile.anomalies
    )


@pax_ruling("C_agendas/hyperlane-development-program/1")
def test_ag6_hyperlane_research_prerequisites_and_specialty_skip(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only propulsion techs are offered; prerequisites apply, and a technology-specialty
    planet skips one prerequisite as usual (T-0372)."""
    from src.core import technology

    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        # A ready PROPULSION-specialty planet under my control (found in the catalog data).
        specialty_planet, specialty_tile = next(
            (planet, tile_id)
            for tile_id, tile in sorted(pax_registry.systems.items())
            for planet in tile.planets
            if "PROPULSION" in (pax_registry.planets[planet].tech_specialties or [])
        )
        position, _neighbour = flow.plain_pair()
        flow.set_tile(position, specialty_tile)
        flow.ground(position, specialty_planet, flow.me, {})
        flow.player(lambda p: p.__setitem__("technologies", []), pid=flow.me)
        target = next(
            tech_id for tech_id in sorted(pax_registry.technologies)
            if technology.tech_color(pax_registry.technologies[tech_id]) == "PROPULSION"
            and sum(technology.prerequisites(pax_registry.technologies[tech_id]).values()) == 1
            and not pax_registry.technologies[tech_id].faction
        )
        speaker = _to_pax_agenda(flow, ["absol_hyperlane", "mutiny"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "for"})
        flow.pass_reactions()
        offer = flow.offer("Hyperlane Development Program: research", flow.me)
        tech_field = next(f for f in offer["inputs"] if f["key"] == "tech")
        offered = [str(option["value"]) for option in tech_field["options"]]
        assert offered, "the research offer must list technologies"
        assert all(
            technology.tech_color(pax_registry.technologies[tech]) == "PROPULSION"
            for tech in offered
        ), offered
        skips_field = next(
            (f for f in offer["inputs"] if f["key"] == "skips"), None
        )
        assert skips_field is not None, offer["inputs"]
        skip_values = [str(option["value"]) for option in skips_field["options"]]
        assert specialty_planet in skip_values, skip_values
        # Without the skip the prerequisite blocks the research...
        bad = flow.post("/offers/accept", {
            "actor_id": flow.me, "offer_id": offer["id"],
            "params": {"tech": target, "skips": []},
        }, ok=False)
        assert bad.status_code == 422, bad.text
        # ...and exhausting the specialty planet skips it, as usual.
        flow.accept(
            "Hyperlane Development Program: research",
            {"tech": target, "skips": [specialty_planet]}, pid=flow.me,
        )
        state = flow.state()["players"][flow.me]
        assert target in state["technologies"]
        assert specialty_planet in state["exhausted_planets"]
    finally:
        flow.close()


def _ag6_hyperlane_chain(flow: Flow, pax_registry: StaticDataRegistry) -> tuple[str, str, str]:
    """source -> empty (rival carrier) -> planet destination, law in play, consents open.

    The law and its consent decisions are put in play with the same core hook the agenda
    outcome fires; consent answers and the movement itself go through the API.
    """
    from src.core.hooks import agendas_pax_4
    from tests.pax_kit import bound_registry

    grid = flow.grid()
    state = flow.state()
    homes = {str(p["home_position"]) for p in state["players"].values()}
    placed = set(state["systems"])
    chain: tuple[str, str, str] | None = None
    for source in sorted(placed - homes):
        for mid in sorted(grid.neighbors(source) & placed):
            if mid in homes:
                continue
            for dest in sorted(grid.neighbors(mid) & placed):
                if dest not in (source, *homes):
                    chain = (source, mid, dest)
                    break
            if chain:
                break
        if chain:
            break
    assert chain is not None, "no source-empty-destination chain on the fixed map"
    source, mid, dest = chain
    flow.set_tile(mid, _ag6_empty_tile(pax_registry))
    planet_tile = next(
        tile_id for tile_id, tile in sorted(pax_registry.systems.items())
        if tile.planets and not tile.anomalies
    )
    flow.set_tile(dest, planet_tile)
    flow.space(source, flow.me, {"carrier": 1})  # movement 1: only the destination counts
    flow.space(mid, flow.other, {"carrier": 1})  # foreign ships in an empty system
    service = _ag6_service_state(flow)
    law_state = service.current_state().clone()
    law_state.decks.agenda_laws["absol_hyperlane"] = "for"
    with bound_registry(pax_registry):
        agendas_pax_4.hyperlane_for_permissions(law_state, flow.me, {})
    service.replace_state(law_state, label="test")
    return chain


def _ag6_move_body(flow: Flow, route: list[str]) -> dict[str, Any]:
    return {
        "faction": flow.state()["players"][flow.me]["faction"],
        "fromPosition": route[0],
        "ships": [{"baseType": "carrier", "count": 1}],
        "cargo": [],
        "route": route,
    }


@pax_ruling(
    "C_agendas/hyperlane-development-program/2",
    "C_agendas/hyperlane-development-program/3",
)
def test_ag6_hyperlane_empty_systems_free_and_pass_needs_consent(
    pax_registry: StaticDataRegistry,
) -> None:
    """Empty non-anomaly systems cost no movement (source/destination not counted), and the
    route through foreign ships opens only when their owner allows it (T-0372)."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        source, mid, dest = _ag6_hyperlane_chain(flow, pax_registry)
        assert flow.has_offer(
            "Hyperlane: allow other ships through yours", flow.other
        ), flow.offers(flow.other)
        # My own consent changes nothing; the rival's permission is still absent.
        flow.accept("Hyperlane: allow other ships through yours", {}, pid=flow.me)
        flow.pass_reactions()
        pass_effects = [
            e for e in flow.state()["active_effects"]
            if e["key"] == "agendas:absol_hyperlane:pass"
        ]
        assert [e.get("owner") for e in pass_effects] == [flow.me], pass_effects
        # Their consent opens the route; the carrier (movement 1) traverses the empty
        # system for free and spends its movement only on the destination.
        flow.accept("Hyperlane: allow other ships through yours", {}, pid=flow.other)
        flow.pass_reactions()
        flow.activate(dest)
        flow.post("/tactical/move", _ag6_move_body(flow, [source, mid, dest]))
        moved = flow.state()["systems"][dest]["space_units"][flow.me]
        assert moved.get("carrier") == 1
    finally:
        flow.close()


@pax_ruling("C_agendas/hyperlane-development-program/3")
def test_ag6_hyperlane_pass_refused_without_every_owner_consent(
    pax_registry: StaticDataRegistry,
) -> None:
    """The route stays closed while the foreign ship owner has not allowed passage
    (they decline the consent decision); movement through the empty system is refused."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        source, mid, dest = _ag6_hyperlane_chain(flow, pax_registry)
        flow.accept("Hyperlane: allow other ships through yours", {}, pid=flow.me)
        offer = flow.offer("Hyperlane: allow other ships through yours", flow.other)
        flow.post("/offers/decline", {
            "actor_id": flow.other, "offer_id": offer["id"],
        })
        flow.pass_reactions()
        flow.activate(dest)
        refused = flow.post(
            "/tactical/move", _ag6_move_body(flow, [source, mid, dest]), ok=False
        )
        assert refused.status_code == 422, refused.text
        assert not flow.state()["systems"][dest]["space_units"].get(flow.me)
    finally:
        flow.close()


@pax_ruling("C_agendas/hyperlane-development-program/4")
def test_ag6_hyperlane_against_places_until_reinforcements_run_out(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: one cruiser/destroyer in each ship-held empty system, only while
    reinforcements last; planet systems get none (T-0372)."""
    from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE, UNIT_CAP_BY_ASYNC_ID

    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        empty_tile = _ag6_empty_tile(pax_registry)
        first, second = flow.plain_pair()
        flow.set_tile(first, empty_tile)
        flow.set_tile(second, empty_tile)
        cap = UNIT_CAP_BY_ASYNC_ID[ASYNC_ID_BY_BASE_TYPE["cruiser"]]
        speaker = _to_pax_agenda(flow, ["absol_hyperlane", "mutiny"])
        # Leave exactly one cruiser in reinforcements (cap on the board at home); placed
        # after the agenda phase starts so the status phase-end checks do not open a window.
        service = _ag6_service_state(flow)
        placed_state = service.current_state().clone()
        placed_state.systems[flow.home].space_units = {flow.me: {"cruiser": cap - 1}}
        placed_state.systems[first].space_units = {flow.me: {"destroyer": 1}}
        placed_state.systems[second].space_units = {flow.me: {"destroyer": 1}}
        placed_state.players[flow.me].fleet_cc = cap + 4  # the board cruisers fit the pool
        service.replace_state(placed_state, label="test")
        order = [p for p in flow.state()["systems"] if p in (first, second)]
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "against"})
        flow.pass_reactions()
        offer = flow.offer("Hyperlane Development Program: place ships", flow.me)
        options = [str(o["value"]) for o in offer["inputs"][0]["options"]]
        assert "cruiser" in options, options
        flow.accept(
            "Hyperlane Development Program: place ships", {"unit": "cruiser"}, pid=flow.me
        )
        state = flow.state()
        placed_first = state["systems"][order[0]]["space_units"][flow.me].get("cruiser", 0)
        placed_second = state["systems"][order[1]]["space_units"][flow.me].get(
            "cruiser", 0
        )
        assert (placed_first, placed_second) == (1, 0), order
        assert state["systems"][flow.home]["space_units"][flow.me]["cruiser"] == cap - 1
    finally:
        flow.close()


def _ag6_service_state(flow: Flow) -> Any:
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    return service


@pax_ruling(
    "C_agendas/preservation-of-historical-sites/1",
    "C_agendas/preservation-of-historical-sites/4",
)
def test_ag6_preservation_legendary_attachment_and_nanoforge_count_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """A planet both legendary and attached counts once; a Nano-Forge planet (made
    legendary by the attachment itself) counts once for the trade goods (T-0372)."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        legendary_planet, legendary_tile = next(
            (planet, tile_id)
            for tile_id, tile in sorted(pax_registry.systems.items())
            for planet in tile.planets
            if pax_registry.planets[planet].legendary_ability_name
        )
        first, second = flow.plain_pair()
        flow.set_tile(first, legendary_tile)
        flow.ground(first, legendary_planet, flow.me, {})
        # A plain planet of mine in the second system carries the Nano-Forge attachment.
        flow.set_tile(second, "10")
        nano_planet = str(flow.planets(second)[0])
        flow.ground(second, nano_planet, flow.me, {})
        service = _ag6_service_state(flow)
        state = service.current_state().clone()
        state.planet_attachments[legendary_planet] = ["dmz"]
        state.planet_attachments[nano_planet] = ["nanoforge"]
        state.players[flow.me].trade_goods = 0
        service.replace_state(state, label="test")
        speaker = _to_pax_agenda(flow, ["absol_sites", "mutiny"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "for"})
        flow.pass_reactions()
        # 2 rated planets x 2 TG: neither the legendary+attachment planet nor the
        # Nano-Forge planet is counted twice (a double count would pay 6 or 8).
        assert flow.state()["players"][flow.me]["trade_goods"] == 4
    finally:
        flow.close()


@pax_ruling("C_agendas/preservation-of-historical-sites/3")
def test_ag6_preservation_against_explores_one_chosen_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """Against: the top Against voter chooses one system and explores every explorable
    planet they control there (and no planet of another system) (T-0372)."""
    flow = Flow(pax_registry, "hacan", pax=True)
    try:
        two_planet_tile = next(
            tile_id for tile_id, tile in sorted(pax_registry.systems.items())
            if len(tile.planets) >= 2
            and all(exploration.planet_traits(pax_registry, p) for p in tile.planets[:2])
            and not tile.anomalies
        )
        first, _second = flow.plain_pair()
        flow.set_tile(first, two_planet_tile)
        chosen_planets = list(flow.planets(first)[:2])
        for planet in chosen_planets:
            flow.ground(first, planet, flow.me, {})
        # One more explorable planet of mine in a different system: not explored.
        _grid = flow.grid()
        spare = [
            p for p in sorted(flow.state()["systems"])
            if p != first and flow.planets(p)
        ]
        other_position = spare[0] if spare else next(
            p for p in sorted(_grid.neighbors(first)) if p != first
        )
        outsider_tile = next(
            tile_id for tile_id, tile in sorted(pax_registry.systems.items())
            if tile_id != two_planet_tile and len(tile.planets) == 1
            and exploration.planet_traits(pax_registry, tile.planets[0])
            and not tile.anomalies
        )
        flow.set_tile(other_position, outsider_tile)
        outsider = str(flow.planets(other_position)[0])
        flow.ground(other_position, outsider, flow.me, {})
        speaker = _to_pax_agenda(flow, ["absol_sites", "mutiny"])
        flow.post("/agenda/reveal", {"player_id": speaker})
        _close_vote(flow, speaker, {flow.me: "against"})
        flow.pass_reactions()
        flow.offer("Preservation of Historical Sites: explore a system", flow.me)
        flow.accept(
            "Preservation of Historical Sites: explore a system",
            {"position": first}, pid=flow.me,
        )
        flow.pass_reactions()
        state = flow.state()
        explore = state["exploration"]
        assert explore is not None and explore["player_id"] == flow.me
        assert explore["position"] == first
        explored = set(explore["queue"])
        current_planet = (explore.get("current") or {}).get("planet")
        if current_planet:
            explored.add(str(current_planet))
        explored |= {
            str(entry.get("planet")) for entry in explore.get("log", [])
            if entry.get("planet")
        }
        assert set(chosen_planets) <= explored, (
            explore["queue"], explore["current"], explore["log"], chosen_planets,
        )
        assert outsider not in explored
        assert all(
            position == first for position in explore["planet_positions"].values()
        )
    finally:
        flow.close()


