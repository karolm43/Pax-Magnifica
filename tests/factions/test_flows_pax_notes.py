"""PAX promissory notes through the API (T-0119, R67 Â§67.8 point 3/6).

One PAX scenario per note that pops up: the same client routes a player uses (note hand, play,
offers). The holder is ``other`` for faction notes (``give_note``), so every card is played by a
player that does not own it. Three-player setups are used where the PAX text says "against a
player other than the <faction>"; the third player is the opponent, never the note's owner.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import variants
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, covers
from tests.test_pax_ruling_coverage import pax_ruling

Json = dict[str, Any]


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _give(flow: Flow, template: str) -> str:
    """The note of ``flow.me``'s faction goes to ``flow.other`` (never to its owner)."""
    return flow.give_note(template, flow.other)


def _three_way_space_combat(flow: Flow, mine: dict[str, int], theirs: dict[str, int]) -> str:
    """Space combat between ``other`` (attacker) and ``third`` (defender) in a plain system."""
    position, _ = flow.plain_pair()
    flow.space(position, flow.other, mine)
    flow.space(position, flow.third, theirs)
    flow.edit(active=flow.other)
    flow.post("/tactical/activate", {"position": position})
    flow.decline_all()
    flow.to_step("SPACE_COMBAT")
    flow.start_space_combat()
    return position


def _home(flow: Flow, pid: str) -> str:
    return str(flow.state()["players"][pid]["home_position"])


def _playable(flow: Flow, template: str, pid: str | None = None) -> tuple[bool, str | None]:
    row = flow.notes_playable(pid or flow.other).get(template, {})
    return bool(row.get("playable")), row.get("reason")


def _advance_to_round_start(flow: Flow) -> None:
    """Move a fresh space combat to the start-of-round window.

    The Announce Retreats step (``COMBAT_RETREAT``) comes first when a side has a legal retreat
    destination; both sides decline it, so ``COMBAT_ROUND/START`` (the note's window) opens.
    """
    for _ in range(8):
        step = flow.battle().get("step")
        window = flow.state().get("pending_window") or {}
        if window.get("window_type") == "COMBAT_RETREAT":
            combat = flow.state().get("active_combat") or {}
            for pid in (combat.get("attacker"), combat.get("defender")):
                if pid:
                    faction = flow.state()["players"][pid]["faction"]
                    flow.post(
                        "/tactical/battle/announce-retreat",
                        {"faction": faction, "announce": False}, ok=False,
                    )
            continue
        if step == "AFB":
            flow.post("/tactical/battle/afb")
        elif step == "TRIGGERS":
            flow.decline_all()
        if step in (None, "DONE", "ROLL"):
            return


def _to_agenda_reveal(flow: Flow) -> None:
    """Status phase -> agenda phase with a fixed agenda deck, then reveal the first agenda."""
    flow.post("/god-mode/patch", {"custodians_removed": True})
    flow.to_status()
    flow.finish_status()
    service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
    state = service.current_state().clone()
    state.decks.agenda_deck = ["mutiny", "minister_peace", "minister_war"]
    state.decks.agenda_deck_seeded = True
    service.replace_state(state, label="test")
    flow.post("/agenda/reveal", {"player_id": str(state.speaker_id)})


@covers("promissory_notes:antivirus")
def test_pax_antivirus_in_a_space_combat_round(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "nekro", other="sol", third="hacan", pax=True)
    note = _give(flow, "antivirus")
    _three_way_space_combat(flow, {"dreadnought": 2}, {"cruiser": 2})
    _advance_to_round_start(flow)
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note)
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]  # back
    bans = [
        e for e in flow.state()["active_effects"]
        if str(e["key"]).endswith("antivirus:ban")
    ]
    assert bans and bans[-1]["owner"] == flow.third


@covers("promissory_notes:iff")
def test_pax_iff_after_activation(pax_registry: StaticDataRegistry) -> None:
    flow = Flow(pax_registry, "ghost", other="sol", pax=True)
    note = _give(flow, "iff")
    flow.other_turn()  # the rival is active now
    position, _ = flow.plain_pair()
    flow.activate(position)
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note)
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]
    active = [
        e for e in flow.state()["active_effects"] if str(e["key"]).endswith("iff:active")
    ]
    assert active and active[-1]["owner"] == flow.other


@covers("promissory_notes:ms")
def test_pax_military_support_when_sol_performs_a_strategy_card(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "sol", other="hacan", pax=True)
    note = _give(flow, "ms")
    flow.post("/strategy/play", {"player_id": flow.me, "initiative": 1})
    playable, reason = _playable(flow, note)
    assert playable, reason
    planet = flow.planets(_home(flow, flow.other))[0]
    before = (
        flow.state()["systems"][_home(flow, flow.other)]["planet_units"]
        .get(planet, {}).get(flow.other, {}).get("infantry", 0)
    )
    flow.play_note(flow.other, note, {"planet": planet})
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]
    after = (
        flow.state()["systems"][_home(flow, flow.other)]["planet_units"]
        .get(planet, {}).get(flow.other, {}).get("infantry", 0)
    )
    assert after == before + 2


@covers("promissory_notes:convoys")
def test_pax_trade_convoys_at_the_production_step(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "hacan", other="sol", pax=True)
    note = _give(flow, "convoys")
    flow.other_turn()  # other is active
    flow.activate(_home(flow, flow.other))
    flow.to_step("PRODUCTION")
    playable, reason = _playable(flow, note)
    assert playable, reason
    before = int(flow.state()["players"][flow.other]["commodities"])
    flow.play_note(flow.other, note, {"reduce": 1})
    assert int(flow.state()["players"][flow.other]["commodities"]) == before + 1
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]


@covers("promissory_notes:convoys")
def test_pax_trade_convoys_accepts_a_zero_reduction(pax_registry: StaticDataRegistry) -> None:
    """A 0 reduction is a legal play: no commodities, and the card still returns (C_notes)."""
    flow = Flow(pax_registry, "hacan", other="sol", pax=True)
    note = _give(flow, "convoys")
    flow.other_turn()
    flow.activate(_home(flow, flow.other))
    flow.to_step("PRODUCTION")
    playable, reason = _playable(flow, note)
    assert playable, reason
    before = int(flow.state()["players"][flow.other]["commodities"])
    flow.play_note(flow.other, note, {"reduce": 0})
    assert int(flow.state()["players"][flow.other]["commodities"]) == before
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]


@covers("promissory_notes:spynet")
def test_pax_spy_net_owner_shows_and_holder_picks(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "yssaril", other="sol", pax=True)
    note = _give(flow, "spynet")
    mine = ["sabotage", "bribery", "salvage"]
    flow.player(lambda p: p["private"].update(action_cards=list(mine)))
    flow.other_turn()
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note)
    flow.offer("show 2", flow.me)
    flow.accept("show 2", {"cards": mine[:2]}, pid=flow.me)
    flow.offer("take 1", flow.other)
    flow.accept("take 1", {"card": mine[0]}, pid=flow.other)
    assert mine[0] in flow.state()["players"][flow.other]["private"]["action_cards"]
    assert mine[1] not in flow.state()["players"][flow.me]["private"]["action_cards"]
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]


@covers("promissory_notes:spynet")
def test_pax_spy_net_shows_two_copies_of_one_action_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two copies in the Yssaril hand are two showable cards (C_notes: Spy Net)."""
    flow = Flow(pax_registry, "yssaril", other="sol", pax=True)
    note = _give(flow, "spynet")
    mine = ["sabotage", "sabotage", "bribery"]
    flow.player(lambda p: p["private"].update(action_cards=list(mine)))
    flow.other_turn()
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note)
    show = flow.offer("show 2", flow.me)
    field = next(item for item in show["inputs"] if item["key"] == "cards")
    ids = [str(o["id"]) for o in field["options"] if o["value"] == "sabotage"]
    values = {str(o["id"]): str(o["value"]) for o in field["options"]}
    assert ids == ["sabotage#1", "sabotage#2"]  # a unique option id per copy
    flow.accept("show 2", {"cards": [values[i] for i in ids]}, pid=flow.me)
    pick = flow.offer("take 1", flow.other)
    option = pick["inputs"][0]["options"][0]
    flow.accept("take 1", {"card": option["value"]}, pid=flow.other)
    state = flow.state()
    assert state["players"][flow.other]["private"]["action_cards"].count("sabotage") == 1
    assert state["players"][flow.me]["private"]["action_cards"] == ["bribery"]
    assert state["decks"]["action_card_discard"].count("sabotage") == 1
    assert note in state["players"][flow.me]["private"]["promissory_notes"]


@covers("promissory_notes:favor")
def test_pax_political_favor_predicts_an_agenda_outcome(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "xxcha", other="sol", pax=True)
    note = _give(flow, "favor")
    _to_agenda_reveal(flow)
    playable, reason = _playable(flow, note)
    assert playable, reason
    form = flow.client.get(
        f"/promissory/{note}/form", params={"player_id": flow.other}
    ).json()
    outcome = form["inputs"][0]["options"][0]["value"]
    flow.play_note(flow.other, note, {"outcome": outcome})
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]
    assert flow.other in flow.state()["agenda"]["blocked"]


@pax_ruling("C_promissory_notes/promissory-notes/11",
            "C_promissory_notes/political-favor/6")
def test_pax_political_favor_needs_a_space_dock(
    pax_registry: StaticDataRegistry,
) -> None:
    """No legal target (user 2026-12-08): a holder with no space dock cannot play the note."""
    flow = Flow(pax_registry, "xxcha", other="sol", pax=True)

    def strip_docks(s: Json) -> None:
        for system in s["systems"].values():
            for by_player in system["planet_units"].values():
                by_player.get(flow.other, {}).pop("spacedock", None)

    flow.edit(strip_docks)
    note = _give(flow, "favor")
    _to_agenda_reveal(flow)
    playable, reason = _playable(flow, note)
    assert not playable
    assert reason and "space dock" in reason


@covers("promissory_notes:ragh")
def test_pax_ragh_moves_the_dock_onto_the_gained_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "saar", other="sol", third="hacan", pax=True)
    note = _give(flow, "ragh")
    target = flow.planets(_home(flow, flow.third))[0]
    dock = flow.planets(_home(flow, flow.other))[0]

    def setup(s: Json) -> None:
        system = s["systems"][_home(flow, flow.third)]
        system["planet_units"] = {target: {flow.third: {"infantry": 0}}}
        system["planet_owners"] = {target: flow.third}
        system["space_units"] = {flow.other: {"carrier": 1, "infantry": 2}}
        s["systems"][_home(flow, flow.other)]["planet_units"].setdefault(dock, {})[flow.other] = {
            "spacedock": 1
        }
        s["systems"][_home(flow, flow.other)]["planet_owners"][dock] = flow.other

    flow.edit(setup, active=flow.other)
    flow.post("/tactical/activate", {"position": _home(flow, flow.third)})
    flow.decline_all()
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": target, "baseType": "infantry", "count": 2},
    ]})
    for _ in range(5):
        if flow.state()["systems"][_home(flow, flow.third)]["planet_owners"].get(
            target
        ) == flow.other:
            break
        flow.post("/tactical/invasion/next")
    assert flow.state()["systems"][_home(flow, flow.third)]["planet_owners"][target] == flow.other
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note, {"dock": dock})
    state = flow.state()
    gained = state["systems"][_home(flow, flow.third)]["planet_units"][target]
    assert "spacedock" in gained[flow.other]
    left = state["systems"][_home(flow, flow.other)]["planet_units"][dock]
    assert left.get(flow.other, {}).get("spacedock", 0) == 0


@pax_ruling("C_promissory_notes/ragh-s-call/1")
@covers("promissory_notes:ragh")
def test_pax_ragh_refuses_a_planet_the_saar_player_controlled(
    pax_registry: StaticDataRegistry,
) -> None:
    """K12 (user 2026-12-08): "not controlled by the Saar player" reads the previous controller."""
    flow = Flow(pax_registry, "saar", other="sol", third="hacan", pax=True)
    note = _give(flow, "ragh")
    target = flow.planets(_home(flow, flow.third))[0]
    dock = flow.planets(_home(flow, flow.other))[0]

    def setup(s: Json) -> None:
        system = s["systems"][_home(flow, flow.third)]
        system["planet_units"] = {target: {flow.me: {"infantry": 0}}}
        system["planet_owners"] = {target: flow.me}  # the Saar player held it before the gain
        system["space_units"] = {flow.other: {"carrier": 1, "infantry": 2}}
        s["systems"][_home(flow, flow.other)]["planet_units"].setdefault(dock, {})[flow.other] = {
            "spacedock": 1
        }
        s["systems"][_home(flow, flow.other)]["planet_owners"][dock] = flow.other

    flow.edit(setup, active=flow.other)
    flow.post("/tactical/activate", {"position": _home(flow, flow.third)})
    flow.decline_all()
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": target, "baseType": "infantry", "count": 2},
    ]})
    for _ in range(5):
        if flow.state()["systems"][_home(flow, flow.third)]["planet_owners"].get(
            target
        ) == flow.other:
            break
        flow.post("/tactical/invasion/next")
    assert flow.state()["systems"][_home(flow, flow.third)]["planet_owners"][target] == flow.other
    playable, reason = _playable(flow, note)
    assert not playable
    assert reason and "Saar" in reason


@covers("promissory_notes:malevolency")
def test_pax_malevolency_gives_the_note_to_a_neighbor(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "firmament", other="sol", pax=True)
    note = _give(flow, "malevolency")
    target, _near = flow.plain_pair()
    flow.edit(active=flow.other)
    flow.player(lambda p: p.update(trade_goods=1), flow.other)
    flow.space(target, flow.other, {"destroyer": 1})
    flow.space(_home(flow, flow.other), flow.me, {"destroyer": 1})  # neighbours
    flow.activate(target)
    flow.decline_all()
    flow.post("/tactical/end")
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note, {"player": flow.me, "planets": [], "trade_goods": 1})
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]


@covers("promissory_notes:tekklar")
def test_pax_tekklar_at_a_ground_combat_start(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "sardakk", other="sol", third="hacan", pax=True)
    note = _give(flow, "tekklar")
    home = _home(flow, flow.third)
    target = flow.planets(home)[0]

    def setup(s: Json) -> None:
        system = s["systems"][home]
        system["planet_units"] = {target: {flow.third: {"infantry": 1}}}
        system["planet_owners"] = {target: flow.third}
        system["space_units"] = {flow.other: {"carrier": 1, "infantry": 2}}

    flow.edit(setup, active=flow.other)
    flow.post("/tactical/activate", {"position": home})
    flow.decline_all()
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
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note)
    effects = [
        e for e in flow.state()["active_effects"]
        if str(e["key"]).endswith("tekklar:bonus")
    ]
    assert effects and effects[-1]["owner"] == flow.other
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]


@covers("promissory_notes:pop")
def test_pax_promise_of_protection_against_a_third_player(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "mentak", other="sol", third="hacan", pax=True)
    note = _give(flow, "pop")
    # The Mentak's own ship, the holder's reinforcement.
    flow.player(lambda p: p["private"].update(action_cards=[]), flow.other)
    flow.space(flow.home, flow.me, {"cruiser": 1})
    _three_way_space_combat(flow, {"cruiser": 1}, {"cruiser": 1})
    _advance_to_round_start(flow)
    playable, reason = _playable(flow, note)
    assert playable, reason
    mentak_home = flow.state()["systems"][flow.home]["space_units"].get(flow.me, {})
    assert mentak_home.get("cruiser", 0) >= 1
    flow.play_note(flow.other, note, {"ship": f"{flow.home}|space|cruiser"})
    state = flow.state()
    assert state["systems"][flow.home]["space_units"].get(flow.me, {}).get("cruiser", 0) == 0
    assert note in state["players"][flow.me]["private"]["promissory_notes"]


@covers("promissory_notes:pop")
def test_pax_promise_of_protection_takes_the_holders_ship_from_the_board(
    pax_registry: StaticDataRegistry,
) -> None:
    """The holder's cruiser pool is empty: the ship comes from their own board instead."""
    from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE, UNIT_CAP_BY_ASYNC_ID

    flow = Flow(pax_registry, "mentak", other="sol", third="hacan", pax=True)
    note = _give(flow, "pop")
    cap = UNIT_CAP_BY_ASYNC_ID[ASYNC_ID_BY_BASE_TYPE["cruiser"]]
    combat, source = flow.plain_pair()
    flow.space(combat, flow.other, {"cruiser": 1})
    flow.space(combat, flow.third, {"cruiser": 1})
    flow.space(flow.home, flow.me, {"cruiser": 1})
    # The holder's whole cruiser pool on the board, in a system without their token; the fleet
    # pool token count is raised so the board stack does not open a removal window.
    flow.space(source, flow.other, {"cruiser": cap})
    flow.player(lambda p: p.update(fleet_cc=cap), flow.other)
    flow.edit(active=flow.other)
    flow.post("/tactical/activate", {"position": combat})
    flow.decline_all()
    flow.to_step("SPACE_COMBAT")
    flow.start_space_combat()
    _advance_to_round_start(flow)
    playable, reason = _playable(flow, note)
    assert playable, reason
    form = flow.client.get(
        f"/promissory/{note}/form", params={"player_id": flow.other}
    ).json()
    field = next(item for item in form["inputs"] if item["key"] == "source_cruiser")
    source_value = next(str(o["value"]) for o in field["options"] if o["value"] != "none")
    flow.play_note(flow.other, note, {
        "ship": f"{flow.home}|space|cruiser", "source_cruiser": source_value,
    })
    state = flow.state()
    assert state["systems"][source]["space_units"][flow.other]["cruiser"] == cap - 1
    assert state["systems"][combat]["space_units"][flow.other]["cruiser"] == 2
    assert note in state["players"][flow.me]["private"]["promissory_notes"]


@covers("promissory_notes:war_funding")
def test_pax_war_funding_rerolls_only_your_dice(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "letnev", other="sol", third="hacan", pax=True)
    note = _give(flow, "war_funding")
    _three_way_space_combat(flow, {"dreadnought": 2}, {"cruiser": 2})
    flow.decline_all()
    flow.fight(stop=lambda: flow.battle().get("step") == "ASSIGN")
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note, {"dice": []})
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]


@covers("promissory_notes:ambuscade")
def test_pax_ambuscade_when_rolling_against_a_third_player(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "argent", other="sol", third="hacan", pax=True)
    note = _give(flow, "ambuscade")
    _three_way_space_combat(flow, {"destroyer": 1}, {"carrier": 1, "fighter": 3})
    # AFB step: the holder's destroyer makes an ability roll against the third player.
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note)
    flow.post("/tactical/battle/afb")
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]




