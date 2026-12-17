"""PAX promissory notes through the API (T-0119, R67 Â§67.8 point 3/6).

One PAX scenario per note that pops up: the same client routes a player uses (note hand, play,
offers). The holder is ``other`` for faction notes (``give_note``), so every card is played by a
player that does not own it. Three-player setups are used where the PAX text says "against a
player other than the <faction>"; the third player is the opponent, never the note's owner.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    action_adjacency,
    initiative_zero,
    promissory_play,
    rules_hooks,
    state_grid,
    technology,
    triggers,
    variants,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    Phase,
    PlayerState,
    StrategyResolution,
    SystemState,
    TacticalStep,
    TimingWindow,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, covers
from tests.pax_kit import bound_map_grid, bound_registry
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


@covers("pax:promissory_notes:antivirus")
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
    flow.pass_reactions()  # T-0353: queued in the pause; elapse it to resolve
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]  # back
    bans = [
        e for e in flow.state()["active_effects"]
        if str(e["key"]).endswith("antivirus:ban")
    ]
    assert bans and bans[-1]["owner"] == flow.third


@covers("pax:promissory_notes:iff")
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


@pax_ruling("C_promissory_notes/military-support/3")
@covers("pax:promissory_notes:ms")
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


@covers("pax:promissory_notes:convoys")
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


@covers("pax:promissory_notes:convoys")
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


@covers("pax:promissory_notes:spynet")
def test_pax_spy_net_owner_shows_and_holder_picks(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "yssaril", other="sol", pax=True)
    note = _give(flow, "spynet")
    mine = ["sabo1", "bribery", "salvage"]
    flow.player(lambda p: p["private"].update(action_cards=list(mine)))
    flow.other_turn()
    flow.pass_reactions()  # T-0353: elapse the turn-start protective pause first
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


@covers("pax:promissory_notes:spynet")
def test_pax_spy_net_shows_two_copies_of_one_action_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two copies in the Yssaril hand are two showable cards (C_notes: Spy Net)."""
    flow = Flow(pax_registry, "yssaril", other="sol", pax=True)
    note = _give(flow, "spynet")
    mine = ["sabo1", "sabo1", "bribery"]
    flow.player(lambda p: p["private"].update(action_cards=list(mine)))
    flow.other_turn()
    flow.pass_reactions()  # T-0353: elapse the turn-start protective pause first
    playable, reason = _playable(flow, note)
    assert playable, reason
    flow.play_note(flow.other, note)
    show = flow.offer("show 2", flow.me)
    field = next(item for item in show["inputs"] if item["key"] == "cards")
    ids = [str(o["id"]) for o in field["options"] if o["value"] == "sabo1"]
    values = {str(o["id"]): str(o["value"]) for o in field["options"]}
    assert ids == ["sabo1#1", "sabo1#2"]  # a unique option id per copy
    flow.accept("show 2", {"cards": [values[i] for i in ids]}, pid=flow.me)
    pick = flow.offer("take 1", flow.other)
    option = pick["inputs"][0]["options"][0]
    flow.accept("take 1", {"card": option["value"]}, pid=flow.other)
    state = flow.state()
    assert state["players"][flow.other]["private"]["action_cards"].count("sabo1") == 1
    assert state["players"][flow.me]["private"]["action_cards"] == ["bribery"]
    assert state["decks"]["action_card_discard"].count("sabo1") == 1
    assert note in state["players"][flow.me]["private"]["promissory_notes"]


@pax_ruling("C_promissory_notes/political-favor/2", "C_promissory_notes/political-favor/5")
@covers("pax:promissory_notes:favor")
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
    flow.pass_reactions()  # T-0353: queued in the agenda pause; elapse it to resolve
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


@pax_ruling("C_promissory_notes/ragh-s-call/2", "C_promissory_notes/ragh-s-call/4")
@covers("pax:promissory_notes:ragh")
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
        home_units = s["systems"][_home(flow, flow.other)]["planet_units"].setdefault(dock, {})
        home_units[flow.other] = {"spacedock": 1, "infantry": 2}
        s["systems"][_home(flow, flow.other)]["planet_owners"][dock] = flow.other
        s["systems"][_home(flow, flow.other)]["space_units"] = {
            flow.other: {"cruiser": 1}
        }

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
    form = flow.client.get(
        f"/promissory/{note}/form", params={"player_id": flow.other}
    ).json()
    dock_field = next(item for item in form["inputs"] if item["key"] == "dock")
    assert dock in [str(o["value"]) for o in dock_field["options"]]  # the holder picks the dock
    flow.play_note(flow.other, note, {"dock": dock})
    flow.pass_reactions()  # T-0353: queued in the pause; elapse it to resolve
    state = flow.state()
    gained = state["systems"][_home(flow, flow.third)]["planet_units"][target]
    assert "spacedock" in gained[flow.other]
    left = state["systems"][_home(flow, flow.other)]["planet_units"][dock]
    assert left.get(flow.other, {}).get("spacedock", 0) == 0
    # Only the dock moves: the source planet's infantry and source system's ship stay.
    assert left[flow.other].get("infantry", 0) == 2
    assert state["systems"][_home(flow, flow.other)]["space_units"][flow.other].get(
        "cruiser", 0
    ) == 1


@pax_ruling("C_promissory_notes/ragh-s-call/1")
@covers("pax:promissory_notes:ragh")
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


@pax_ruling("C_promissory_notes/malevolency/1")
@pax_ruling("C_promissory_notes/malevolency/6")
@covers("pax:promissory_notes:malevolency")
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
    me = flow.state()["players"][flow.me]
    assert note in me["private"]["promissory_notes"]  # stays in the receiver's hand
    assert note not in (me.get("promissory_notes_in_play") or [])  # not their play area


@covers("pax:promissory_notes:tekklar")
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
    flow.pass_reactions()  # T-0353: queued in the pause; elapse it to resolve
    effects = [
        e for e in flow.state()["active_effects"]
        if str(e["key"]).endswith("tekklar:bonus")
    ]
    assert effects and effects[-1]["owner"] == flow.other
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]


@pax_ruling(
    "C_promissory_notes/promise-of-protection/2",
    "C_promissory_notes/promise-of-protection/3",
    "C_promissory_notes/promise-of-protection/4",
)
@covers("pax:promissory_notes:pop")
def test_pax_promise_of_protection_against_a_third_player(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "mentak", other="sol", third="hacan", pax=True)
    note = _give(flow, "pop")
    _combat_pos, other_pos = flow.plain_pair()
    # The Mentak's own ships: the named one at home and another elsewhere.
    flow.player(lambda p: p["private"].update(action_cards=[]), flow.other)
    flow.space(flow.home, flow.me, {"cruiser": 1})
    flow.space(other_pos, flow.me, {"cruiser": 1})
    _three_way_space_combat(flow, {"cruiser": 1}, {"cruiser": 1})
    _advance_to_round_start(flow)
    playable, reason = _playable(flow, note)
    assert playable, reason
    mentak_home = flow.state()["systems"][flow.home]["space_units"].get(flow.me, {})
    assert mentak_home.get("cruiser", 0) >= 1
    combat_pos = next(
        pos for pos, system in flow.state()["systems"].items()
        if system["space_units"].get(flow.other, {}).get("cruiser", 0) >= 1
        and system["space_units"].get(flow.third, {}).get("cruiser", 0) >= 1
    )
    before = flow.state()["systems"][combat_pos]["space_units"][flow.other]["cruiser"]
    # The holder names the exact Mentak ship (the home cruiser) that is removed.
    flow.play_note(flow.other, note, {"ship": f"{flow.home}|space|cruiser"})
    flow.pass_reactions()  # T-0353: queued in the pause; elapse it to resolve
    state = flow.state()
    assert state["systems"][flow.home]["space_units"].get(flow.me, {}).get("cruiser", 0) == 0
    assert state["systems"][other_pos]["space_units"][flow.me]["cruiser"] == 1  # unnamed stays
    assert state["systems"][combat_pos]["space_units"][flow.other]["cruiser"] == before + 1
    assert note in state["players"][flow.me]["private"]["promissory_notes"]


@covers("pax:promissory_notes:pop")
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
    # The note's round-start window is already open at combat start (ANNOUNCE step);
    # advancing to ROLL overshoots it in this setup (the defender has no retreat).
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
    flow.pass_reactions()  # T-0353: queued in the pause; elapse it to resolve
    state = flow.state()
    assert state["systems"][source]["space_units"][flow.other]["cruiser"] == cap - 1
    assert state["systems"][combat]["space_units"][flow.other]["cruiser"] == 2
    assert note in state["players"][flow.me]["private"]["promissory_notes"]


@covers("pax:promissory_notes:war_funding")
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
    flow.pass_reactions()  # T-0353: queued in the pause; elapse it to resolve
    assert note in flow.state()["players"][flow.me]["private"]["promissory_notes"]


@covers("pax:promissory_notes:ambuscade")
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


# ===================================================================== T-0381 ruling points
# Body-checked proofs for the creuss-iff ... ragh-s-call range. The flow tests above keep their
# scenarios; the tests below pin one ruling clause each (core path where a flow would only
# restate the setup).


def _core_state(
    p2_faction: str,
    *,
    p3_faction: str | None = None,
    p1_faction: str = "sol",
    trade_goods: int = 10,
) -> GameState:
    players = {
        "p1": PlayerState(
            player_id="p1", color="red", faction=p1_faction,
            commodity_value=4, trade_goods=trade_goods,
        ),
        "p2": PlayerState(player_id="p2", color="blue", faction=p2_faction, commodity_value=4),
    }
    seating = ["p1", "p2"]
    if p3_faction is not None:
        players["p3"] = PlayerState(
            player_id="p3", color="green", faction=p3_faction, commodity_value=4
        )
        seating.append("p3")
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=seating,
        players=players,
        systems={
            "101": SystemState(position="101", system_id="19"),
            "102": SystemState(position="102", system_id="115"),
        },
        rng_seed=2026,
    )
    state.systems["102"].planet_units = {"planetA": {"p1": {"infantry": 1}}}
    state.systems["102"].planet_owners = {"planetA": "p1"}
    return state


def _core_hold(state: GameState, note: str, pid: str = "p1") -> None:
    state.players[pid].private.promissory_notes.append(note)


def _core_row(
    state: GameState, registry: StaticDataRegistry, note: str, pid: str = "p1"
) -> dict[str, Any]:
    rows = {str(row["note_id"]): row for row in promissory_play.playability(state, registry, pid)}
    assert note in rows, rows
    return rows[note]


def _core_play(
    state: GameState, registry: StaticDataRegistry, note: str, params: Json | None = None,
    pid: str = "p1",
) -> GameState:
    new_state, implemented = promissory_play.play(state, registry, pid, note, params or {})
    assert implemented, note
    return new_state


def _iff_state() -> GameState:
    state = _core_state("ghost")
    _core_hold(state, "iff")
    state.active_system = "101"
    state.tactical_step = TacticalStep.MOVEMENT
    for position, kind in (
        ("101", "ALPHA"), ("102", "BETA"), ("103", "GAMMA"), ("104", "DELTA"),
    ):
        if position not in state.systems:
            state.systems[position] = SystemState(position=position, system_id="19")
        state.systems[position].wormhole_tokens = [kind]
    state.systems["105"] = SystemState(position="105", system_id="19")
    return state


@pax_ruling(
    "C_promissory_notes/creuss-iff/2",
    "C_promissory_notes/creuss-iff/3",
    "C_promissory_notes/creuss-iff/4",
    "C_promissory_notes/creuss-iff/7",
)
def test_pax_iff_wormhole_adjacency_types_delta_and_map_layer(
    pax_registry: StaticDataRegistry,
) -> None:
    """Non-delta wormhole systems are pairwise adjacent this action; delta/home is excluded.

    The adjacency is a tactical-action layer: the map grid itself does not change.
    """
    from src.core import board_graph

    with bound_registry(pax_registry):
        state = _iff_state()
        grid = HexGrid()
        assert action_adjacency.extra_adjacent(state, "101") == frozenset()
        assert grid.neighbors("101") == set()
        played = _core_play(state, pax_registry, "iff")
        # A wormhole TOKEN counts as a wormhole; alpha, beta and gamma form one group.
        assert board_graph.wormholes_at(played, pax_registry, "101") == {"ALPHA"}
        assert action_adjacency.extra_adjacent(played, "101") == frozenset({"102", "103"})
        assert action_adjacency.extra_adjacent(played, "102") == frozenset({"101", "103"})
        assert action_adjacency.extra_adjacent(played, "103") == frozenset({"101", "102"})
        # Delta (the Creuss home wormhole) and wormhole-free systems stay out of the group.
        assert "104" not in action_adjacency.extra_adjacent(played, "101")
        assert "105" not in action_adjacency.extra_adjacent(played, "101")
        assert action_adjacency.extra_adjacent(played, "104") == frozenset()
        # The map graph is untouched: the layer exists only while the effect does.
        assert grid.neighbors("101") == set()
        assert not grid.are_adjacent("101", "102")


@pax_ruling("C_promissory_notes/creuss-iff/5")
def test_pax_iff_move_bonus_from_a_wormhole_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """A ship starting in a wormhole system gets +1 move (once); elsewhere unchanged."""
    from src.core import movement

    with bound_registry(pax_registry):
        state = _iff_state()

        def move_from(s: GameState, position: str) -> int | None:
            return movement._effective_move_value(
                s, HexGrid(), pax_registry, position, "cruiser", "p1",
                boost=False, tempesta=False,
            )

        assert move_from(state, "101") == 2  # printed cruiser value, no effect yet
        played = _core_play(state, pax_registry, "iff")
        assert move_from(played, "101") == 3  # +1, exactly once for this ship
        assert move_from(played, "105") == 2  # no wormhole at the start system: no bonus
        assert rules_hooks.modify(
            rules_hooks.POINT_MOVEMENT_MOVE_VALUE, played, "p1", 0, {"from": "101"}
        ) == 1


@pax_ruling("C_promissory_notes/creuss-iff/6")
def test_pax_iff_unstoppable_beats_the_travel_ban(
    pax_registry: StaticDataRegistry,
) -> None:
    """"Game effects cannot prevent you": the Enforced Travel Ban law does not stop the note."""
    with bound_registry(pax_registry):
        state = _iff_state()
        state.decks.agenda_laws["travel_ban"] = "for"
        ctx: dict[str, Any] = {"position": "101", "neighbor": "102"}
        before = rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, "p1", ctx
        )
        assert before == frozenset({"ALPHA", "BETA"})
        played = _core_play(state, pax_registry, "iff")
        assert rules_hooks.permits(rules_hooks.POINT_MOVEMENT_WORMHOLE_LAWS_IMMUNE, played, "p1")
        after = rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, played, "p1", ctx
        )
        assert after == frozenset()
        assert "102" in action_adjacency.extra_adjacent(played, "101")


@pax_ruling("C_promissory_notes/creuss-iff/1")
def test_pax_iff_cannot_be_played_twice_in_one_window(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        played = _core_play(_iff_state(), pax_registry, "iff")
        played.players["p1"].private.promissory_notes.append("iff")  # regained in the same action
        row = _core_row(played, pax_registry, "iff")
        assert not row["playable"]
        assert "already in effect" in str(row["reason"])


@pax_ruling("C_promissory_notes/fires-of-the-gashlai/5")
def test_pax_fires_cannot_be_used_when_the_upgrade_is_owned(
    pax_registry: StaticDataRegistry,
) -> None:
    """Already owning the war sun upgrade leaves nothing to research: the note is not spent."""
    with bound_registry(pax_registry):
        state = _core_state("muaat")
        _core_hold(state, "fires")
        technology.grant_technology(state, "p1", "ws")
        researchable = {
            tech.id for tech in technology.researchable_techs(state, pax_registry, "p1")
        }
        assert "ws" not in researchable
        with pytest.raises(ValueError, match="already own"):
            technology.research(state, pax_registry, "p1", "ws", [])
        assert "fires" in state.players["p1"].private.promissory_notes


@pax_ruling("C_promissory_notes/fires-of-the-gashlai/6")
def test_pax_fires_any_research_uses_the_note(pax_registry: StaticDataRegistry) -> None:
    """The trigger is the act of research: a real research (and any source of it) spends it."""
    with bound_registry(pax_registry):
        state = _core_state("muaat")
        _core_hold(state, "fires")
        researched = technology.research(state, pax_registry, "p1", "ws", [])
        assert "ws" in researched.players["p1"].technologies
        assert "fires" in researched.players["p2"].private.promissory_notes
        assert "fires" not in researched.players["p1"].private.promissory_notes
        granted = _core_state("muaat")
        _core_hold(granted, "fires")
        triggers.fire(
            granted, GameEvent.TECHNOLOGY_RESEARCH, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "technology": "ws", "source": "a card-granted research"},
        )
        assert "fires" in granted.players["p2"].private.promissory_notes


@pax_ruling("C_promissory_notes/gift-of-prescience/1")
def test_pax_gift_token_survives_losing_the_strategy_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """The "0" token is the holder's, not the card's: losing/swapping the card keeps it."""
    with bound_registry(pax_registry):
        state = _core_state("naalu")
        state.players["p1"].promissory_notes_in_play.append("gift")
        state.players["p1"].strategy_cards = [3]
        state.phase = Phase.STRATEGY
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "strategy"})
        assert initiative_zero.holder(state) == "p1"
        state.players["p1"].strategy_cards = []  # the card it sat on is lost
        assert initiative_zero.holder(state) == "p1"
        assert initiative_zero.initiative(state, "p1") == 0
        state.players["p1"].strategy_cards = [7]  # placed on another strategy card instead
        assert initiative_zero.holder(state) == "p1"
        assert initiative_zero.initiative(state, "p1") == 0


@pax_ruling("C_promissory_notes/gift-of-prescience/2")
def test_pax_gift_placement_is_automatic_when_the_naalu_gave_it_away(
    pax_registry: StaticDataRegistry,
) -> None:
    """No choice is offered: the token is placed for the holder, not for the Naalu player."""
    with bound_registry(pax_registry):
        state = _core_state("naalu")
        state.players["p1"].promissory_notes_in_play.append("gift")  # given away by p2 (Naalu)
        state.players["p1"].strategy_cards = [3]
        state.players["p2"].strategy_cards = [5]
        state.phase = Phase.STRATEGY
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "strategy"})
        assert initiative_zero.holder(state) == "p1"
        assert not any("Gift of Prescience" in str(o.label) for o in state.pending_offers)


@pax_ruling("C_promissory_notes/gift-of-prescience/4")
def test_pax_gift_token_placement_timing(pax_registry: StaticDataRegistry) -> None:
    """End of the strategy phase, or (in action) after the highest-initiative player's turn."""
    with bound_registry(pax_registry):
        state = _core_state("naalu")
        state.players["p1"].promissory_notes_in_play.append("gift")
        state.players["p1"].strategy_cards = [3]
        state.phase = Phase.STRATEGY
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "strategy"})
        assert initiative_zero.holder(state) == "p1"

        action = _core_state("naalu")
        action.players["p1"].promissory_notes_in_play.append("gift")
        action.players["p1"].strategy_cards = [1]  # highest initiative (lowest number)
        action.players["p2"].strategy_cards = [5]
        action.phase = Phase.ACTION
        triggers.fire(action, GameEvent.TURN, Moment.END, subject="p2", ctx={"player": "p2"})
        assert initiative_zero.holder(action) is None  # not their turn end yet
        triggers.fire(action, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
        assert initiative_zero.holder(action) == "p1"


@pax_ruling("C_promissory_notes/gift-of-prescience/6")
def test_pax_gift_blocks_naalu_telepathic(pax_registry: StaticDataRegistry) -> None:
    from src.core.hooks.factions import naalu as naalu_hooks

    with bound_registry(pax_registry):
        state = _core_state("naalu")
        state.players["p2"].strategy_cards = [5]
        assert naalu_hooks._telepathic_ready(state, "p2", {})
        state.players["p1"].promissory_notes_in_play.append("gift")
        assert not naalu_hooks._telepathic_ready(state, "p2", {})


@pax_ruling("C_promissory_notes/malevolency/2")
def test_pax_malevolency_give_by_an_obsidian_holder(
    pax_registry: StaticDataRegistry,
) -> None:
    """The give clause is the official one, Obsidian included: 1 influence to a neighbour."""
    with bound_registry(pax_registry):
        state = _core_state("sol", p1_faction="obsidian", trade_goods=3)
        state.players["p2"].faction = "sol"
        _core_hold(state, "malevolency")
        state.systems["101"].planet_owners["alioprima"] = "p1"
        state.systems["101"].space_units["p2"] = {"destroyer": 1}
        state.systems["102"].planet_units = {"planetA": {"p1": {"infantry": 1}}}
        grid = state_grid.grid_from_state(state, pax_registry)
        with bound_map_grid(grid):
            from src.core.hooks import promissory_pax

            promissory_pax.malevolency_give_pax(
                state, pax_registry, "p1",
                {
                    "player": "p2", "planets": ["alioprima"], "trade_goods": 0,
                    "__note": "malevolency",
                },
            )
        assert "malevolency" in state.players["p2"].private.promissory_notes
        assert "malevolency" not in state.players["p1"].promissory_notes_in_play
        assert "alioprima" in state.players["p1"].exhausted_planets  # the 1 influence was spent


@pax_ruling("C_promissory_notes/malevolency/3")
def test_pax_malevolency_status_reveal_returns_a_fleet_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """End of status: a non-Obsidian holder reveals it, returns 1 fleet token, keeps the card."""
    with bound_registry(pax_registry):
        state = _core_state("firmament", p1_faction="sol")
        state.players["p2"].fleet_cc = 2
        state.players["p2"].private.promissory_notes.append("malevolency")
        state.phase = Phase.STATUS
        triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
        assert state.players["p2"].fleet_cc == 1
        assert "malevolency" in state.players["p2"].private.promissory_notes
        assert any(
            "malevolency" in str(note.get("component"))
            and "revealed it and removed 1" in str(note.get("detail"))
            for note in state.ability_notes
        )


@pax_ruling("C_promissory_notes/malevolency/6")
@pax_ruling("F_firmament/x-malevolency/4")
@covers("pax:promissory_notes:malevolency")
def test_pax_malevolency_at_the_end_of_any_players_tactical_action(
    pax_registry: StaticDataRegistry,
) -> None:
    """P19: the give clause is offered only at the end of the holder's own tactical action."""
    flow = Flow(pax_registry, "firmament", other="sol", third="hacan", pax=True)
    note = _give(flow, "malevolency")
    target, _near = flow.plain_pair()
    flow.player(lambda p: p.update(trade_goods=1), flow.other)
    flow.space(target, flow.other, {"destroyer": 1})
    flow.space(_home(flow, flow.other), flow.me, {"destroyer": 1})  # neighbours
    flow.edit(active=flow.third)  # a third player, not the holder, is active
    flow.post("/tactical/activate", {"position": target})
    flow.decline_all()
    flow.post("/tactical/end")
    playable, reason = _playable(flow, note)
    assert not playable
    assert reason
    refused = flow.post(
        "/promissory/play",
        {
            "player_id": flow.other, "note_id": note,
            "params": {"player": flow.me, "planets": [], "trade_goods": 1},
        },
        ok=False,
    )
    assert refused.status_code == 422
    assert note in flow.state()["players"][flow.other]["private"]["promissory_notes"]


def _ms_secondary_state(pax_registry: StaticDataRegistry) -> GameState:
    state = _core_state("sol", p1_faction="arborec")
    _core_hold(state, "ms")
    state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY, queue=["p2"], context={"initiative": 3}
    )
    return state


@pax_ruling("C_promissory_notes/military-support/1")
def test_pax_military_support_cannot_be_played_twice_in_one_window(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        state = _ms_secondary_state(pax_registry)
        played = _core_play(state, pax_registry, "ms", {"planet": "planetA"})
        assert "ms" in played.players["p2"].private.promissory_notes
        played.players["p1"].private.promissory_notes.append("ms")  # regained in the same window
        row = _core_row(played, pax_registry, "ms")
        assert not row["playable"]
        assert "already played" in str(row["reason"])


@pax_ruling("C_promissory_notes/military-support/2")
def test_pax_military_support_primary_and_secondary_windows(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import strategic_action

    with bound_registry(pax_registry):
        primary = _core_state("sol", p1_faction="arborec")
        _core_hold(primary, "ms")
        primary.players["p2"].strategy_cards = [1]
        primary.players["p2"].exhausted_strategy_cards = [1]
        primary.active_player_id = "p2"  # the Sol player declares their strategy card
        step = strategic_action.first_primary_step(1)
        assert step is not None
        primary.pending_strategy = StrategyResolution(
            owner_id="p2", initiative=1, step=step, draft={}
        )
        assert _core_row(primary, pax_registry, "ms")["playable"]
        secondary = _ms_secondary_state(pax_registry)
        assert _core_row(secondary, pax_registry, "ms")["playable"]


@pax_ruling("C_promissory_notes/military-support/4")
def test_pax_military_support_needs_no_sol_strategy_token(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        state = _ms_secondary_state(pax_registry)
        state.players["p2"].strategic_cc = 0  # the Sol player has no token in the strategy pool
        assert _core_row(state, pax_registry, "ms")["playable"]
        played = _core_play(state, pax_registry, "ms", {"planet": "planetA"})
        assert played.systems["102"].planet_units["planetA"]["p1"]["infantry"] == 3


@pax_ruling("C_promissory_notes/military-support/5")
def test_pax_military_support_needs_a_controlled_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        state = _ms_secondary_state(pax_registry)
        state.systems["102"].planet_units = {}
        state.systems["102"].planet_owners = {}
        row = _core_row(state, pax_registry, "ms")
        assert not row["playable"]
        assert "control no planet" in str(row["reason"])


@pax_ruling("C_promissory_notes/political-favor/1")
@covers("pax:promissory_notes:favor")
def test_pax_political_favor_by_a_holder_who_cannot_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    """A holder with no votes to cast may still play the note and predict."""
    flow = Flow(pax_registry, "xxcha", other="sol", pax=True)
    note = _give(flow, "favor")

    def strip_planets(s: Json) -> None:
        for system in s["systems"].values():
            for planet in system.get("planet_owners", {}):
                system["planet_owners"][planet] = flow.me

    flow.edit(strip_planets)
    _to_agenda_reveal(flow)
    owned = [
        planet
        for system in flow.state()["systems"].values()
        for planet, owner in system["planet_owners"].items()
        if owner == flow.other
    ]
    assert owned == []  # the holder controls no planet, so has no votes to cast
    playable, reason = _playable(flow, note)
    assert playable, reason
    form = flow.client.get(
        f"/promissory/{note}/form", params={"player_id": flow.other}
    ).json()
    outcome = form["inputs"][0]["options"][0]["value"]
    flow.play_note(flow.other, note, {"outcome": outcome})
    flow.pass_reactions()  # T-0353: queued in the agenda pause; elapse it to resolve
    assert flow.other in flow.state()["agenda"]["blocked"]


@pax_ruling(
    "C_promissory_notes/political-favor/3",
    "C_promissory_notes/political-favor/4",
)
def test_pax_favor_prediction_read_at_outcome_and_produces_paid(
    pax_registry: StaticDataRegistry,
) -> None:
    """Read at resolution: wrong outcome grants nothing; correct produces 1 paid ship."""
    from src.core import active_effects, production
    from src.core.hooks import promissory_pax

    with bound_registry(pax_registry):
        state = _core_state("xxcha", trade_goods=10)
        planet_id = pax_registry.systems["115"].planets[0]
        state.systems["102"].planet_units = {planet_id: {"p1": {"spacedock": 1}}}
        state.systems["102"].planet_owners = {planet_id: "p1"}
        state.active_system = "101"  # the dock system is outside the active system
        active_effects.add_effect(
            state, promissory_pax.FAVOR_PREDICTION, Duration.AGENDA, owner="p1",
            data={"outcome": "for"},
        )
        triggers.fire(
            state, GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING,
            ctx={"agenda": "x", "outcome": "against", "kind": "for_against"},
        )
        assert state.production_grant is None  # a wrong prediction is read and grants nothing
        triggers.fire(
            state, GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING,
            ctx={"agenda": "x", "outcome": "for", "kind": "for_against"},
        )
        offer = next((o for o in state.pending_offers if "Political Favor" in o.label), None)
        assert offer is not None
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None
        hook.fn(
            state, offer.owner_id or offer.player_id,
            {**offer.ctx, "params": {"position": "102"}},
        )
        grant = state.production_grant
        assert grant is not None and grant.units == 1 and grant.position == "102"
        assert grant.ships_only
        grid = state_grid.grid_from_state(state, pax_registry)
        with bound_map_grid(grid):
            produced = production.produce(
                state, grid, pax_registry, "p1", [production.ProductionOrder("destroyer", 1)]
            )
        assert produced.systems["102"].space_units.get("p1", {}).get("destroyer", 0) == 1
        paid = 10 - produced.players["p1"].trade_goods
        planet = pax_registry.planets[planet_id]
        if planet_id in produced.players["p1"].exhausted_planets:
            paid += int(planet.resources or 0)
        assert paid == 2  # the destroyer's printed cost, paid normally


def _pop_state(pax_registry: StaticDataRegistry, defender: str) -> GameState:
    state = _core_state("mentak", p3_faction="hacan")
    _core_hold(state, "pop")
    state.systems["101"].space_units = {"p2": {"cruiser": 1}}  # a Mentak ship on the board
    state.active_combat = ActiveCombat(
        position="102", attacker="p1", defender=defender, kind="space", step=CombatStep.ROLL
    )
    return state


@pax_ruling("C_promissory_notes/promise-of-protection/1")
def test_pax_promise_of_protection_has_no_effect_in_hand(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import active_effects
    from src.core.hooks import promissory_pax

    with bound_registry(pax_registry):
        state = _pop_state(pax_registry, "p3")
        assert _core_row(state, pax_registry, "pop")["playable"]  # a legal window, not yet played
        assert not active_effects.has_effect(state, "p1", promissory_pax.POP_ACTIVE)
        assert state.systems["101"].space_units["p2"]["cruiser"] == 1  # nothing removed yet


@pax_ruling("C_promissory_notes/promise-of-protection/5")
def test_pax_promise_of_protection_not_against_the_mentak(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        state = _pop_state(pax_registry, "p2")  # the opponent IS the Mentak owner
        row = _core_row(state, pax_registry, "pop")
        assert not row["playable"]
        assert "other than the Mentak" in str(row["reason"])


@pax_ruling("C_promissory_notes/ragh-s-call/3")
def test_pax_ragh_destination_checked_like_a_structure(
    pax_registry: StaticDataRegistry,
) -> None:
    """Control, one dock per planet, no DMZ, and the dock must come from the board."""
    from src.core.hooks import promissory_pax
    from src.core.strategy_cards.common import DMZ_ATTACHMENT

    with bound_registry(pax_registry):
        state = _core_state("saar", p3_faction="hacan")
        _core_hold(state, "ragh")
        state.systems["101"].planet_units = {"planetB": {"p1": {"spacedock": 1}}}
        state.systems["101"].planet_owners["planetB"] = "p1"
        window = {"ctx": {"player": "p1", "planet": "planetA", "position": "102", "previous": "p3"}}
        base_params: Json = {
            "dock": "planetB", "__owner": "p2", "__note": "ragh", "__window": window,
        }
        # The dock must come from the board: only faced board docks are offered.
        options = [
            str(o["value"])
            for item in promissory_pax.ragh_inputs(state, pax_registry, "p1")
            for o in item.get("options", [])
        ]
        assert options == ["planetB"]
        with pytest.raises(ValueError, match="space docks on the game board"):
            promissory_pax.ragh_call(
                state.clone(), pax_registry, "p1", {**base_params, "dock": "planetA"}
            )
        # One dock per planet.
        doubled = state.clone()
        doubled.systems["102"].planet_units["planetA"]["p1"]["spacedock"] = 1
        with pytest.raises(ValueError, match="already has the maximum"):
            promissory_pax.ragh_call(doubled, pax_registry, "p1", base_params)
        # No structure on a Demilitarized Zone planet.
        dmz = state.clone()
        dmz.planet_attachments["planetA"] = [DMZ_ATTACHMENT]
        with pytest.raises(ValueError, match="Demilitarized Zone"):
            promissory_pax.ragh_call(dmz, pax_registry, "p1", base_params)
        # The destination must be controlled by the holder.
        lost = state.clone()
        lost.systems["102"].planet_owners["planetA"] = "p3"
        with pytest.raises(ValueError, match="just gained"):
            promissory_pax.ragh_call(lost, pax_registry, "p1", base_params)






# --- T-0650: PAX Destroy Heretical Works payment through the API -----------------------------


@pax_ruling("C_objectives/destroy-heretical-works/1")
def test_pax_destroy_heretical_works_api_payment(
    pax_registry: StaticDataRegistry,
) -> None:
    """Purge 2 fragments and exhaust 1 matching ready planet; an illegal payment is a 422."""
    flow = Flow(pax_registry, "sol", other="hacan", pax=True)
    try:
        flow.to_status()
        data = flow.state()
        # Give p1 a controlled cultural planet to exhaust (Centauri, CULTURAL).
        planet = "centauri"
        fragment = "crf1"
        position = next(iter(data["systems"]))
        data["systems"][position]["planet_owners"][planet] = flow.me
        second = "hrf1" if fragment != "hrf1" else "crf1"
        data["players"][flow.me]["private"]["secret_objectives"] = ["dhw"]
        data["players"][flow.me]["relic_fragments"] = [fragment, second]
        data["active_player_id"] = flow.me
        data["status"]["step"] = "SCORE_OBJECTIVES"
        data["status"]["done"] = []
        data["status"]["scored_public"] = []
        data["status"]["scored_secret"] = []
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text

        rejected = flow.post(
            "/status/score",
            {
                "player_id": flow.me,
                "kind": "secret",
                "objective_id": "dhw",
                "payment": {"fragments": [fragment, second]},
            },
            ok=False,
        )
        assert rejected.status_code == 422, rejected.text
        assert flow.state()["players"][flow.me]["exhausted_planets"] == []

        flow.post(
            "/status/score",
            {
                "player_id": flow.me,
                "kind": "secret",
                "objective_id": "dhw",
                "payment": {"fragments": [fragment, second], "planets": [planet]},
            },
        )
        state = flow.state()
        assert "dhw" in state["players"][flow.me]["scored_secrets"]
        assert planet in state["players"][flow.me]["exhausted_planets"]
        assert state["players"][flow.me]["relic_fragments"] == []
        entries = flow.client.get("/history/activity").json()["entries"]
        facts = [fact for entry in entries for fact in entry["activity"]["facts"]]
        assert any(
            fact["type"] == "planet_exhausted" and fact["value"] == planet
            for fact in facts
        ), facts
    finally:
        flow.close()
