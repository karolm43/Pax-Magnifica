"""Federation of Sol — scenariusze przez prawdziwe API (dostępność dla gracza, RULES.md 62.4).

Walki naziemne Sola: dom Sola ma jedną planetę, więc inwazję prowadzi Letnev na swój dom, a Sol
jest stroną broniącą (Evelyn DeLouis, Claire Gibson działają w każdej walce naziemnej).
"""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers
from tests.test_pax_ruling_coverage import pax_ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _sol_defends(registry: StaticDataRegistry, **leaders: str) -> Flow:
    """Letnev (``me``) najeżdża planetę swojego domu trzymaną przez Sol (``other``)."""
    flow = Flow(registry, "letnev", other="sol")
    if leaders:
        flow.player(lambda p: p["leader_states"].update(leaders), flow.other)
    return flow


@covers("abilities:orbital_drop", "units:sol_mech")
def test_orbital_drop_i_mech_deploy(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "sol")
    flow.player(lambda p: p.update(trade_goods=3))
    assert flow.playable()["orbital_drop"]["playable"], flow.playable()["orbital_drop"]["reason"]
    planet = flow.planets(flow.home)[0]
    flow.use("ability", "orbital_drop", {"planet": f"{flow.home}|{planet}"})
    # RULES.md 64.5: the note names the system, so the signature can find its tile.
    notes = flow.state()["ability_notes"]
    drop = [n for n in notes if n["component"] == "abilities:orbital_drop"]
    assert drop and drop[-1]["position"] == flow.home
    assert drop[-1]["units"] == {"infantry": 2}  # RULES.md 64.5
    assert flow.has_offer("Thunderbolt")  # DEPLOY mecha sam wyskakuje po Orbital Drop
    flow.accept("Thunderbolt", {"planets": [], "trade_goods": 3})
    units = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]
    assert units.get("mech") == 1


@covers("technologies:so2")
def test_spec_ops_ii_wraca_na_poczatku_tury(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "sol")

    def card(p: Json) -> None:
        p["technologies"].append("so2")
        p["infantry_ii_on_card"] = 1

    flow.player(card)
    planet = flow.planets(flow.home)[0]
    before = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"]
    flow.other_turn()
    flow.pass_and_end(flow.other)  # nowa tura Sola
    after = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"]
    assert after == before + 1 or flow.has_offer("Infantry II")


@covers("leaders:solagent")
def test_evelyn_delouis_na_starcie_rundy_naziemnej(registry: StaticDataRegistry) -> None:
    flow = _sol_defends(registry)
    flow.ground_combat()
    assert flow.has_offer("Evelyn", flow.other)


@covers("leaders:solcommander")
def test_claire_gibson_przy_obronie(registry: StaticDataRegistry) -> None:
    flow = _sol_defends(registry, solcommander="unlocked")
    flow.ground_combat()
    assert flow.has_offer("Claire Gibson", flow.other)


@covers("leaders:solhero")
def test_jace_x_jako_akcja(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "sol")
    flow.player(lambda p: p["leader_states"].update(solhero="unlocked"))
    assert flow.playable()["solhero"]["playable"], flow.playable()["solhero"]["reason"]
    flow.use("leader", "solhero")


def test_military_support_w_pierwszej_turze_fazy_akcji(registry: StaticDataRegistry) -> None:
    """Pierwsza tura fazy akcji też ma pauzę „początek tury” (RULES.md 54.8) — notkę da się
    zagrać, gdy Sol zaczyna fazę akcji."""
    flow = Flow(registry, "sol")
    note = flow.give_note("ms", flow.other)

    def cards(s: Json) -> None:
        s["players"][flow.me]["strategy_cards"] = [1, 2]  # Sol ma najniższą inicjatywę
        s["players"][flow.other]["strategy_cards"] = [3, 4]

    flow.edit(cards, phase="STRATEGY")
    flow.post("/phase/next", {"player_id": flow.state()["speaker_id"]}, ok=False)
    state = flow.state()
    assert state["phase"] == "ACTION" and state["active_player_id"] == flow.me
    row = flow.notes_playable(flow.other)[note]
    assert row["playable"], row["reason"]


@covers("promissory_notes:ms")
def test_military_support_na_poczatku_tury_sola(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "sol")
    note = flow.give_note("ms", flow.other)
    flow.other_turn()
    flow.pass_and_end(flow.other)  # zaczyna się tura Sola
    row = flow.notes_playable(flow.other)[note]
    assert row["playable"], row["reason"]

@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    from src.core import variants

    return StaticDataRegistry(content_set=variants.PAX)


@covers("pax:leaders:solagent")
def test_pax_evelyn_delouis_covers_the_whole_ground_combat(
    pax_registry: StaticDataRegistry,
) -> None:
    flow = Flow(pax_registry, "letnev", other="sol", pax=True)
    flow.ground_combat()
    assert flow.has_offer("Evelyn", flow.other)


@covers("pax:leaders:solcommander")
@pax_ruling("C_leaders/claire-gibson/1", "C_leaders/claire-gibson/2")
def test_pax_claire_gibson_transports_infantry_along_the_route(
    pax_registry: StaticDataRegistry,
) -> None:
    """The real move: a carrier picks up infantry in a system with our command token, but not a
    mech (the PAX permit names the base type - only infantry)."""
    flow = Flow(pax_registry, "sol", pax=True)

    def unlock(p: Json) -> None:
        p["leader_states"].update(solcommander="unlocked")
        p["technologies"].append("gd")

    flow.player(unlock)
    source, middle = flow.plain_pair()
    flow.set_tile(middle, "26")  # Lodor
    planet = flow.planets(middle)[0]
    state = flow.state()
    grid = flow.client.app.state.ctx.current_grid  # type: ignore[attr-defined]
    homes = {str(p["home_position"]) for p in state["players"].values()}

    def plain(pos: str) -> bool:
        return (
            pos in state["systems"]
            and pos not in homes
            and not grid.anomalies_at(pos)
        )

    target = next(
        pos for pos in sorted(grid.neighbors(middle))
        if pos not in (source, middle) and plain(pos)
    )
    flow.space(source, flow.me, {"carrier": 1})

    def setup(s: Json) -> None:
        system = s["systems"][middle]
        system["command_tokens"] = [flow.me]
        system["planet_units"].setdefault(planet, {})[flow.me] = {
            "infantry": 1, "mech": 1,
        }
        system["planet_owners"][planet] = flow.me

    flow.edit(setup)
    flow.activate(target)
    faction = flow.state()["players"][flow.me]["faction"]
    base = {
        "faction": faction,
        "fromPosition": source,
        "ships": [{"baseType": "carrier", "count": 1}],
        "route": [source, middle, target],
        "gravityDrive": True,
    }
    refused = flow.post("/tactical/move", {**base, "cargo": [{
        "baseType": "mech", "count": 1, "fromZone": planet, "fromPosition": middle,
    }]}, ok=False)
    assert refused.status_code == 422
    flow.post("/tactical/move", {**base, "cargo": [{
        "baseType": "infantry", "count": 1, "fromZone": planet, "fromPosition": middle,
    }]})
    state = flow.state()
    assert state["systems"][target]["space_units"][flow.me]["infantry"] == 1
    assert state["systems"][middle]["planet_units"][planet][flow.me].get("infantry", 0) == 0


def _pax_landing_move(
    flow: Flow, *, middle_owner: str | None = None, target_owner: str | None = None,
) -> tuple[str, str, str, str]:
    """Carrier in ``source`` carries 1 infantry through the intermediate ``middle`` to ``target``.

    The infantry starts in the source space area, so the middle system is a pure intermediate
    system. ``middle_owner`` / ``target_owner`` choose who controls the planet in each system
    (default Sol). Returns ``(middle, target, middle_planet, target_planet)``.
    """
    def unlock(p: Json) -> None:
        p["leader_states"].update(solcommander="unlocked")
        p["technologies"].append("gd")

    flow.player(unlock)
    source, middle = flow.plain_pair()
    flow.set_tile(middle, "26")  # Lodor
    middle_planet = flow.planets(middle)[0]
    state = flow.state()
    grid = flow.client.app.state.ctx.current_grid  # type: ignore[attr-defined]
    homes = {str(p["home_position"]) for p in state["players"].values()}

    def plain(pos: str) -> bool:
        return pos in state["systems"] and pos not in homes and not grid.anomalies_at(pos)

    target = next(
        pos for pos in sorted(grid.neighbors(middle))
        if pos not in (source, middle) and plain(pos)
    )
    flow.set_tile(target, "27")  # Starpoint/New Albion
    target_planet = flow.planets(target)[0]
    flow.space(source, flow.me, {"carrier": 1, "infantry": 1})

    def setup(s: Json) -> None:
        s["systems"][middle]["planet_owners"][middle_planet] = middle_owner or flow.me
        s["systems"][target]["planet_owners"][target_planet] = target_owner or flow.me

    flow.edit(setup)
    flow.activate(target)
    faction = flow.state()["players"][flow.me]["faction"]
    flow.post("/tactical/move", {
        "faction": faction,
        "fromPosition": source,
        "ships": [{"baseType": "carrier", "count": 1}],
        "route": [source, middle, target],
        "gravityDrive": True,
        "cargo": [{
            "baseType": "infantry", "count": 1, "fromZone": "space", "fromPosition": source,
        }],
    })
    return middle, target, middle_planet, target_planet


@covers("pax:leaders:solcommander")
@pax_ruling("C_leaders/claire-gibson/3")
def test_pax_claire_gibson_lands_on_an_intermediate_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """Both the intermediate and the destination Sol planet are offered, and landing on the
    intermediate system works: the clause covers the whole movement path, not only its end."""
    flow = Flow(pax_registry, "sol", pax=True)
    middle, target, middle_planet, target_planet = _pax_landing_move(flow)
    state = flow.state()
    assert state["systems"][target]["space_units"][flow.me]["infantry"] == 1
    offer = flow.offer("Claire Gibson")
    values = {option["value"] for option in offer["inputs"][0]["options"]}
    assert values == {"none", f"{middle}|{middle_planet}", f"{target}|{target_planet}"}
    # Each planet is a map target (the UI never lists planets in the window).
    assert {
        option["meta"]["ref"]["id"]
        for option in offer["inputs"][0]["options"]
        if (option.get("meta") or {}).get("ref")
    } == {middle_planet, target_planet}
    flow.accept("Claire Gibson", {"planet1": f"{middle}|{middle_planet}"})
    state = flow.state()
    assert state["systems"][middle]["planet_units"][middle_planet][flow.me]["infantry"] == 1
    assert "infantry" not in state["systems"][target]["space_units"][flow.me]
    notes = [n for n in state["ability_notes"] if n["component"] == "leaders:solcommander"]
    landed = [n for n in notes if n.get("units") == {"infantry": 1}]
    assert landed and landed[-1]["position"] == middle and landed[-1]["planet"] == middle_planet


@covers("pax:leaders:solcommander")
@pax_ruling("C_leaders/claire-gibson/3")
def test_pax_claire_gibson_skips_a_route_planet_of_another_player(
    pax_registry: StaticDataRegistry,
) -> None:
    """A planet on the route owned by another player is not a landing target, while the player's
    own planet in the same systems still is."""
    flow = Flow(pax_registry, "sol", pax=True)
    middle, target, middle_planet, target_planet = _pax_landing_move(
        flow, middle_owner=flow.other,
    )
    offer = flow.offer("Claire Gibson")
    values = {option["value"] for option in offer["inputs"][0]["options"]}
    assert f"{middle}|{middle_planet}" not in values
    assert f"{target}|{target_planet}" in values


@covers("pax:leaders:solcommander")
@pax_ruling("C_leaders/claire-gibson/3")
def test_pax_claire_gibson_no_offer_without_own_planet_on_the_route(
    pax_registry: StaticDataRegistry,
) -> None:
    """Every planet on the route belongs to another player: there is nothing to decide."""
    flow = Flow(pax_registry, "sol", pax=True)
    _, target, _, _ = _pax_landing_move(
        flow, middle_owner=flow.other, target_owner=flow.other,
    )
    assert not flow.has_offer("Claire Gibson")
    assert flow.state()["systems"][target]["space_units"][flow.me]["infantry"] == 1


@covers("pax:leaders:solcommander")
@pax_ruling("C_leaders/claire-gibson/3")
def test_pax_claire_gibson_keeps_infantry_in_space_when_declined(
    pax_registry: StaticDataRegistry,
) -> None:
    """Declining the offer leaves every transported infantry in the destination space area."""
    flow = Flow(pax_registry, "sol", pax=True)
    middle, target, middle_planet, _ = _pax_landing_move(flow)
    assert flow.has_offer("Claire Gibson")
    flow.decline_all()
    state = flow.state()
    assert state["systems"][target]["space_units"][flow.me]["infantry"] == 1
    assert middle_planet not in state["systems"][middle].get("planet_units", {})
