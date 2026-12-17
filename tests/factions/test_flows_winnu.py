"""The Winnu — scenariusze przez prawdziwe API (dostępność dla gracza, RULES.md 62.7)."""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers
from tests.rulings import ruling

_MECATOL_TILE = "18"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _take_system(flow: Flow, tile: str, ground: dict[str, int], *, custodians: bool = False) -> str:
    """Winnu ląduje na pustej planecie systemu ``tile``; koniec akcji taktycznej."""
    position, _ = flow.plain_pair()
    flow.set_tile(position, tile)
    if custodians:
        flow.post("/god-mode/patch", {"custodians_removed": True})
    cargo = {"carrier": 1, **ground}
    flow.space(position, flow.me, cargo)
    flow.activate(position)
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    planet = flow.planets(position)[0]
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": planet, "baseType": bt, "count": n} for bt, n in ground.items()
    ]})
    for _ in range(6):
        if flow.state()["invasion"] is None:
            break
        flow.post("/tactical/invasion/next", ok=False)
    assert flow.state()["systems"][position]["planet_owners"].get(planet) == flow.me
    flow.post("/tactical/end")
    return planet


def _take_mecatol(flow: Flow, ground: dict[str, int]) -> str:
    """Mecatol Rex na zwykłej pozycji, Winnu ląduje na pustej planecie; koniec akcji taktycznej."""
    return _take_system(flow, _MECATOL_TILE, ground, custodians=True)


@covers("abilities:reclamation", "units:winnu_mech")
def test_reclamation_i_reclaimer_po_zdobyciu_mecatol(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "winnu")
    planet = _take_mecatol(flow, {"infantry": 1, "mech": 1})
    mecatol = next(
        p for p, system in flow.state()["systems"].items()
        if system["planet_owners"].get(planet) == flow.me
    )
    assert flow.has_offer("Reclamation")
    assert flow.has_offer("Reclaimer")
    flow.accept("Reclamation", {"place": "pds+spacedock"})
    # RULES.md 64.5: the note names the system Reclamation built in (Mecatol's).
    notes = [n for n in flow.state()["ability_notes"] if n["component"] == "abilities:reclamation"]
    assert notes and notes[-1]["position"] == mecatol
    assert notes[-1]["units"] == {"pds": 1, "spacedock": 1}  # RULES.md 64.5


@covers("leaders:winnuagent")
def test_berekar_berekon_przy_produkcji(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "winnu")
    flow.activate(flow.home)
    flow.to_step("PRODUCTION")
    assert f"{flow.me}:winnuagent" in flow.available()
    flow.use("leader", "winnuagent")


@covers("leaders:winnuhero")
@ruling("leaders:winnuhero#1", "leaders:winnuhero#4")
def test_mathis_mathinus_primary_i_secondary_innych(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "winnu")
    flow.player(lambda p: p["leader_states"].update(winnuhero="unlocked"))
    assert flow.playable()["winnuhero"]["playable"], flow.playable()["winnuhero"]["reason"]
    flow.use("leader", "winnuhero", {"card": "5", "players": [flow.other]})
    state = flow.state()
    assert state["players"][flow.me]["leader_states"]["winnuhero"] == "purged"
    if state["pending_strategy"] is not None:
        flow.post("/strategy/primary-step", {
            "player_id": flow.me, "payload": {"players": []},
        })
        state = flow.state()
    window = state["pending_window"]
    assert window is not None and window["queue"] == [flow.other]


@covers("promissory_notes:acq")
@ruling("promissory_notes:acq#2")
def test_acquiescence_w_oknie_secondary_winnu(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "winnu")
    note = flow.give_note("acq", flow.other)

    def trade(p: Json) -> None:
        p["strategy_cards"] = [5]

    flow.player(trade)
    flow.post("/strategy/play", {"player_id": flow.me, "initiative": 5})
    if flow.state()["pending_strategy"] is not None:
        flow.post("/strategy/primary-step", {
            "player_id": flow.me, "payload": {"players": []},
        })
    row = flow.notes_playable(flow.other)[note]
    assert row["playable"], row["reason"]
    flow.play_note(flow.other, note)
    window = flow.state()["pending_window"]
    assert flow.other in window["context"]["no_cost"].split(",")
    assert f"{flow.other}=promissory_notes:acq" in window["context"]["no_cost_why"]
    players = flow.state()["players"]
    assert "acq" in players[flow.me]["private"]["promissory_notes"]  # wraca do Winnu
    assert "acq" not in players[flow.other]["private"]["promissory_notes"]


# ------------------------------------------------------------------ PAX leaders B (T-0118)


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    from src.core import variants

    return StaticDataRegistry(content_set=variants.PAX)


@covers("pax:leaders:winnuhero")
def test_pax_mathis_is_not_an_action(pax_registry: StaticDataRegistry) -> None:
    """PAX Mathis Mathinus is used after a secondary, so the ACTION button must be refused.

    Its window starts the PAX text (T-0210), so the card is passive here: the only way to use it
    is the offer after the secondary (``test_pax_mathis_after_a_real_secondary``).
    """
    flow = Flow(pax_registry, "winnu", pax=True)
    flow.player(lambda p: p["leader_states"].update(winnuhero="unlocked"))
    row = flow.playable()["winnuhero"]
    assert row["playable"] is False
    assert row["mode"] == "passive"
    assert "works on its own" in str(row["reason"])


@covers("pax:leaders:winnuhero")
def test_pax_mathis_after_a_real_secondary(pax_registry: StaticDataRegistry) -> None:
    """After the real secondary window closes, the offer performs that card's primary."""
    flow = Flow(pax_registry, "winnu", pax=True)

    def ready(p: Json) -> None:
        p["leader_states"].update(winnuhero="unlocked")
        p.update(strategic_cc=1)

    flow.player(ready)
    flow.pass_and_end(flow.me)
    flow.player(lambda p: p.update(strategy_cards=[3]), flow.other)
    flow.post("/strategy/play", {"player_id": flow.other, "initiative": 3})
    state = flow.state()
    speaker = state["speaker_id"]
    chosen = next(pid for pid in state["players"] if pid != speaker)
    flow.post("/strategy/primary-step",
              {"player_id": flow.other, "payload": {"player": chosen}})
    state = flow.state()
    peeked = list(state["decks"]["agenda_deck"][:2])
    flow.post("/strategy/primary-step",
              {"player_id": flow.other, "payload": {"top": peeked, "bottom": []}})
    state = flow.state()
    assert state["pending_window"] is not None
    assert state["pending_window"]["window_type"] == "STRATEGY_SECONDARY"
    flow.post("/strategy/secondary",
              {"player_id": flow.me, "execute": True, "payload": {}})
    assert flow.has_offer("Mathis Mathinus")
    flow.accept("Mathis Mathinus")
    state = flow.state()
    assert state["players"][flow.me]["leader_states"]["winnuhero"] == "purged"
    # The primary starts after the secondary window is closed.
    assert state["pending_window"] is None
    assert state["pending_strategy"] is not None


# ------------------------------------------------------------------ PAX technologies (T-0114)


@covers("pax:technologies:lgf")
def test_pax_lazax_gate_folding_action_lands_on_mecatol(pax_registry: StaticDataRegistry) -> None:
    """PAX Lazax Gate Folding ACTION: commit infantry to Mecatol Rex and resolve an invasion
    there when no other player controls it. The Custodians token is already gone, so 2 infantry
    land (the player owns no Custodians token).
    """
    flow = Flow(pax_registry, "winnu", pax=True)
    flow.player(lambda p: p["technologies"].append("lgf"))
    flow.post("/god-mode/patch", {"custodians_removed": True})
    position, _ = flow.plain_pair()
    flow.set_tile(position, "18")  # Mecatol Rex
    flow.post("/tactical/component-action", {
        "player_id": flow.me, "component_id": "lgf", "params": {},
    })
    state = flow.state()
    assert state["invasion"] is not None
    landed = state["systems"][position]["planet_units"]["mr"][flow.me]
    assert landed["infantry"] == 2
    assert "lgf" in state["players"][flow.me]["exhausted_technologies"]


@covers("pax:technologies:lgf")
def test_pax_lazax_gate_folding_coexists_on_mecatol_held_by_another_player(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Lazax Gate Folding ACTION (1.1, P11): when another player controls Mecatol Rex,
    the committed infantry are placed into coexistence - p2 keeps the planet, no invasion."""
    flow = Flow(pax_registry, "winnu", pax=True)
    flow.player(lambda p: p["technologies"].append("lgf"))
    flow.post("/god-mode/patch", {"custodians_removed": True})
    position, _ = flow.plain_pair()
    flow.set_tile(position, "18")  # Mecatol Rex
    flow.ground(position, "mr", flow.other, {"infantry": 1})
    flow.post("/tactical/component-action", {
        "player_id": flow.me, "component_id": "lgf", "params": {},
    })
    state = flow.state()
    assert state["invasion"] is None
    assert state["systems"][position]["planet_owners"]["mr"] == flow.other
    assert state["systems"][position]["planet_units"]["mr"][flow.me]["infantry"] == 2
    assert flow.me in state["systems"][position]["coexisting"]["mr"]
    assert "lgf" in state["players"][flow.me]["exhausted_technologies"]


def test_pax_hegemonic_trade_policy_does_not_exhaust(pax_registry: StaticDataRegistry) -> None:
    """PAX Hegemonic Trade Policy has no exhaust: the swap leaves the card ready."""
    flow = Flow(pax_registry, "winnu", pax=True)
    flow.player(lambda p: p["technologies"].append("htp"))
    position, _ = flow.plain_pair()
    flow.set_tile(position, "27")  # New Albion + Starpoint
    flow.ground(position, "newalbion", flow.me, {"spacedock": 1})
    flow.space(position, flow.me, {"carrier": 1})
    flow.activate(position)
    flow.to_step("PRODUCTION")
    flow.post("/technology/ability", {
        "actor_id": flow.me, "tech_id": "htp", "params": {"planet": "newalbion"},
    })
    state = flow.state()
    assert "htp" not in state["players"][flow.me]["exhausted_technologies"]
    assert any(e["key"] == "technologies:htp:swap" for e in state["active_effects"])


# ------------------------------------------------------------------ PAX mechs (T-0116)


@covers("pax:units:winnu_mech")
def test_pax_reclaimer_places_an_infantry_on_a_legendary_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Reclaimer (1.1, P16): on a legendary planet the offer also lists 1 infantry."""
    from src.core import exploration  # noqa: PLC0415

    tile = next(
        sid for sid, system in sorted(pax_registry.systems.items())
        if len(system.planets) == 1
        and pax_registry.planets[system.planets[0]].legendary_ability_name
        and not exploration.explorable(pax_registry, system.planets[0])
    )
    flow = Flow(pax_registry, "winnu", pax=True)
    planet = _take_system(flow, tile, {"infantry": 1, "mech": 1}, custodians=True)
    offer = flow.offer("Reclaimer")
    values = [o["value"] for item in offer["inputs"] for o in item["options"]]
    assert "infantry" in values and "pds" in values
    flow.accept("Reclaimer", {f"place:{planet}:0": "infantry"})
    position = next(
        p for p, system in flow.state()["systems"].items()
        if system["planet_owners"].get(planet) == flow.me
    )
    units = flow.state()["systems"][position]["planet_units"][planet][flow.me]
    assert units.get("mech") == 1 and units.get("infantry", 0) >= 1 and not units.get("pds")
