"""The Firmament / The Obsidian through the real API (RULES.md 62.30): what the player sees.

Harness: ``flow_harness.Flow`` (new game, God-Mode situation, real endpoints).
"""

from __future__ import annotations

import pytest

from src.core import rules_hooks
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers

WEB_DATA = "/api/public/game/g/web-data"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


def _facts(flow: Flow) -> list[Json]:
    feed = flow.client.get("/history/activity").json()
    return [f for e in feed["entries"] for f in e["activity"]["facts"]]


def _me(flow: Flow) -> Json:
    return flow.state()["players"][flow.me]  # type: ignore[no-any-return]


def _web_player(flow: Flow, faction: str, viewer: str | None = None) -> Json:
    params = {"viewer": viewer} if viewer else None
    players = flow.client.get(WEB_DATA, params=params).json()["playerData"]
    return next(p for p in players if p["faction"] == faction)


def _with_plot(flow: Flow, plot: str = "assail") -> None:
    """A plot in the Firmament play area with the rival's token (God-Mode)."""
    def put(p: Json) -> None:
        p["private"]["plot_hand"] = [x for x in p["private"]["plot_hand"] if x != plot]
        p["private"]["plot_identities"] = {"1": plot}
        p["plots"] = [{"identifier": 1, "tokens": [flow.other], "plot": None}]

    flow.player(put)


def test_the_firmament_starts_with_hidden_plot_cards(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "firmament")
    assert sorted(_me(flow)["private"]["plot_hand"]) == [
        "assail", "enervate", "extract", "seethe", "siphon"]
    _with_plot(flow, "seethe")
    mine = _web_player(flow, "firmament")
    assert mine["plotCards"][0]["factions"] == ["sol"]


@covers("leaders:firmamenthero")
def test_sharsiss_places_a_plot(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "firmament")
    flow.player(lambda p: p["leader_states"].__setitem__("firmamenthero", "unlocked"))
    flow.use("leader", "firmamenthero", {"plot": "siphon", "player": flow.other})
    me = _me(flow)
    assert me["plots"][0]["tokens"] == [flow.other]
    assert me["leader_states"]["firmamenthero"] == "purged"
    facts = _facts(flow)
    assert any(f["type"] == "plot_placed" and f["detail"] == flow.other for f in facts)
    assert any(f["type"] == "area" and f["detail"] == "firmament_coil" for f in facts)


@covers("abilities:puppetsoftheblade")
def test_puppets_of_the_blade_flips_to_the_obsidian(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "firmament")
    _with_plot(flow, "assail")
    flow.use("ability", "puppetsoftheblade")
    me = _me(flow)
    assert me["faction"] == "obsidian"
    assert me["plots"][0]["plot"] == "assail"
    assert "malevolency" in me["private"]["promissory_notes"]
    home = flow.state()["systems"][flow.home]
    assert home["system_id"] == "96b"
    assert set(home["planet_owners"]) == {"cronoshollow", "tallinhollow"}
    facts = _facts(flow)
    assert any(f["type"] == "faction_flipped" and f["value"] == "obsidian" for f in facts)
    assert any(f["type"] == "plot_revealed" and f["value"] == "assail" for f in facts)
    assert any(f["type"] == "obsidian_fx" and f["value"] == flow.home
               and f["detail"] == "obsidian_orchestra" for f in facts)
    assert any(f["type"] == "obsidian_fx" and f["value"] == flow.other_home
               and f["detail"] == "obsidian_marionette" for f in facts)
    assert not any(f["type"] == "leader" for f in facts)  # no hero cinematic at the flip
    web = _web_player(flow, "obsidian")
    assert web["plotCards"][0]["revealed"] and web["plotCards"][0]["plotAlias"] == "assail"


@covers("leaders:obsidianhero")
def test_sharsiss_hollow_readies_the_planets(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "firmament")
    _with_plot(flow)
    flow.use("ability", "puppetsoftheblade")
    flow.edit(active=flow.me)
    flow.player(lambda p: p.update(
        exhausted_planets=list(p["controlled_planets"]),
        leader_states={**p["leader_states"], "obsidianhero": "unlocked"},
        took_action_this_turn=False, actions_this_turn=0))
    flow.use("leader", "obsidianhero")
    me = _me(flow)
    assert me["exhausted_planets"] == []
    assert me["leader_states"]["obsidianhero"] == "purged"


@covers("promissory_notes:blackops")
def test_black_ops_given_in_a_transaction(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "firmament")
    flow.space(flow.other_home, flow.me, {"destroyer": 1})  # neighbours
    tg = flow.state()["players"][flow.other]["trade_goods"]
    flow.transact(give={"promissory_note": "blackops"})
    flow.accept("Place a plot card", {"plot": "extract"})
    flow.accept("Black Ops", {"pools": ["tactical", "fleet"]}, pid=flow.other)
    state = flow.state()
    assert state["players"][flow.other]["trade_goods"] == tg + 2
    assert "blackops" not in state["players"][flow.other]["private"]["promissory_notes"]
    assert state["players"][flow.me]["plots"][0]["tokens"] == [flow.other]


@covers("promissory_notes:malevolency")
def test_malevolency_at_the_end_of_a_tactical_action(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "firmament")
    _with_plot(flow)
    flow.use("ability", "puppetsoftheblade")
    target, _near = flow.plain_pair()
    flow.edit(active=flow.other)
    flow.player(lambda p: p.update(trade_goods=1), flow.other)
    note = flow.give_note("malevolency", flow.other)
    flow.space(target, flow.other, {"destroyer": 1})
    flow.space(flow.other_home, flow.me, {"destroyer": 1})  # neighbours
    flow.activate(target)
    flow.post("/tactical/end")
    row = flow.notes_playable(flow.other)[note]
    assert row["playable"], str(row)[:600]
    flow.play_note(flow.other, note, {"player": flow.me, "planets": [], "trade_goods": 1})
    assert note in _me(flow)["private"]["promissory_notes"]


def _values(offer: Json, key: str) -> list[str]:
    return [o["value"] for i in offer["inputs"] if i["key"] == key for o in i["options"]]


def _obsidian_flow(registry: StaticDataRegistry) -> Flow:
    flow = Flow(registry, "firmament")
    _with_plot(flow)
    flow.use("ability", "puppetsoftheblade")
    flow.decline_all()
    flow.edit(active=flow.me)
    flow.player(lambda p: p.update(took_action_this_turn=False, actions_this_turn=0))
    return flow


@covers("breakthroughs:firmamentbt", "technologies:parasite-firm")
def test_sowing_and_neural_parasite_at_the_start_of_the_status_phase(
    registry: StaticDataRegistry,
) -> None:
    flow = Flow(registry, "firmament")
    flow.player(lambda p: p.update(breakthrough_unlocked=True, trade_goods=4,
                                   technologies=[*p["technologies"], "parasite-firm"]))
    flow.to_status()
    flow.accept("The Sowing", {"amount": 3})
    planet = _values(flow.offer("Neural Parasite"), "planet")[0]
    before = flow.state()["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"]
    flow.accept("Neural Parasite", {"planet": planet})
    state = flow.state()
    assert state["players"][flow.me]["breakthrough_tg"] == 3
    assert state["systems"][flow.home]["planet_units"][planet][flow.me]["infantry"] == before + 1


@covers("leaders:firmamentagent")
def test_myru_vos_when_a_rival_moves(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "firmament")
    target, near = flow.plain_pair()
    flow.space(near, flow.other, {"cruiser": 1})
    flow.edit(active=flow.other)
    flow.activate(target)
    flow.accept("Myru Vos")
    state = flow.state()
    assert state["players"][flow.me]["leader_states"].get("firmamentagent") == "exhausted"
    assert any(e["key"] == "leaders:firmamentagent:moving" and e["owner"] == flow.other
               for e in state["active_effects"])


@covers("units:firmament_mech")
def test_viper_lets_the_defender_coexist(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "firmament")
    target = flow.planets(flow.home)[0]

    def setup(s: Json) -> None:
        system = s["systems"][flow.home]
        system["planet_units"][target] = {flow.me: {"mech": 1}}
        system["space_units"] = {flow.other: {"carrier": 1, "infantry": 2}}

    flow.edit(setup, active=flow.other)
    flow.player(lambda p: p["leader_states"].__setitem__("firmamentagent", "exhausted"))
    flow.activate(flow.home)
    flow.to_step("INVASION")
    for _ in range(6):
        if (flow.state().get("invasion") or {}).get("phase") == "COMMIT":
            break
        flow.post("/tactical/invasion/next", ok=False)
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": target, "baseType": "infantry", "count": 2}]})
    flow.accept("Viper EX-23", {"choice": "coexist"})
    assert flow.me in flow.state()["systems"][flow.home]["coexisting"].get(target, [])


@covers("units:firmament_mech")
def test_viper_declined_choice_is_not_asked_again(registry: StaticDataRegistry) -> None:
    flow = Flow(registry, "firmament")
    target = flow.planets(flow.home)[0]

    def setup(s: Json) -> None:
        system = s["systems"][flow.home]
        system["planet_units"][target] = {flow.me: {"mech": 1}}
        system["space_units"] = {flow.other: {"carrier": 1, "infantry": 2}}

    flow.edit(setup, active=flow.other)
    flow.player(lambda p: p["leader_states"].__setitem__("firmamentagent", "exhausted"))
    flow.activate(flow.home)
    flow.to_step("INVASION")
    for _ in range(6):
        if (flow.state().get("invasion") or {}).get("phase") == "COMMIT":
            break
        flow.post("/tactical/invasion/next", ok=False)
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": target, "baseType": "infantry", "count": 1}]})
    flow.accept("Viper EX-23", {"choice": "fight"})
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": target, "baseType": "infantry", "count": 1}]})
    assert not flow.has_offer("Viper EX-23")
    flow.post("/tactical/invasion/next")


@covers("technologies:planesplitter-obs")
def test_planesplitter_when_the_strategy_card_is_played(registry: StaticDataRegistry) -> None:
    flow = _obsidian_flow(registry)
    target, near = flow.plain_pair()
    flow.player(lambda p: p.update(technologies=[*p["technologies"], "planesplitter-obs"]))
    flow.space(near, flow.me, {"destroyer": 1})
    flow.edit(lambda s: s["systems"][flow.other_home].__setitem__("ingress_token", True))
    card = _me(flow)["strategy_cards"][0]
    flow.post("/strategy/play", {"player_id": flow.me, "initiative": card}, ok=False)
    flow.accept("Planesplitter", {"from": flow.other_home, "to": target})
    assert flow.state()["systems"][target]["ingress_token"]


@covers("technologies:parasite-obs")
def test_obsidian_neural_parasite_at_the_start_of_the_turn(registry: StaticDataRegistry) -> None:
    flow = _obsidian_flow(registry)
    flow.player(lambda p: p.update(technologies=[*p["technologies"], "parasite-obs"]))
    near = flow.neighbor_of(flow.home)
    flow.space(near, flow.other, {"carrier": 1, "infantry": 2})
    flow.edit(active=flow.other)
    flow.player(lambda p: p.update(took_action_this_turn=True), flow.other)
    flow.end_turn(flow.other)
    offer = flow.offer("Neural Parasite")
    flow.accept("Neural Parasite", {"unit": _values(offer, "unit")[0]})
    assert flow.state()["systems"][near]["space_units"][flow.other]["infantry"] == 1
    # RULES.md 64.5: the note names the system, so the signature can find its tile.
    notes = [n for n in flow.state()["ability_notes"]
             if n["component"] == "technologies:parasite-obs"]
    assert notes and notes[-1]["position"] == near


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    from src.core import variants

    return StaticDataRegistry(content_set=variants.PAX)


def test_pax_seethe_returns_a_captured_unit_through_the_api(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Obsidian's PAX Seethe status decision reaches the player and places real units."""
    flow = Flow(pax_registry, "firmament", pax=True)

    def put(p: Json) -> None:
        p["private"]["plot_hand"] = [x for x in p["private"]["plot_hand"] if x != "seethe"]
        p["private"]["plot_identities"] = {"1": "seethe"}
        p["plots"] = [{"identifier": 1, "tokens": [flow.other], "plot": "seethe"}]

    flow.player(put)
    flow.use("ability", "puppetsoftheblade")
    assert _me(flow)["faction"] == "obsidian"
    flow.player(lambda p: p.update(captured_units={flow.other: {"cruiser": 1}}))
    # A second legal space zone makes the choice real (one answer would auto-resolve).
    flow.space(flow.neighbor_of(flow.home), flow.me, {"destroyer": 1})
    flow.to_status()
    flow.accept(
        "Seethe: return captured units",
        {"ships": [f"{flow.other}|cruiser>{flow.home}|space"]},
    )
    state = flow.state()
    assert state["players"][flow.me]["captured_units"] == {}
    assert state["systems"][flow.home]["space_units"][flow.me]["cruiser"] >= 2


@covers("leaders:obsidianagent")
def test_vos_hollow_during_a_space_combat(registry: StaticDataRegistry) -> None:
    flow = _obsidian_flow(registry)
    flow.space_combat({"destroyer": 3}, {"destroyer": 3})
    flow.fight(stop=lambda: flow.has_offer("Vos Hollow"))
    if not flow.has_offer("Vos Hollow"):
        pytest.skip("No ship was destroyed with this seed.")
    flow.accept("Vos Hollow")
    assert _me(flow)["leader_states"].get("obsidianagent") == "exhausted"


def test_pax_seethe_never_captures_the_tyrants_lament(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0186: Seethe is a plot (a faction ability), so it can neither take the relic ship nor
    place it back afterwards."""
    flow = Flow(pax_registry, "firmament", pax=True)

    def put(p: Json) -> None:
        p["private"]["plot_hand"] = [x for x in p["private"]["plot_hand"] if x != "seethe"]
        p["private"]["plot_identities"] = {"1": "seethe"}
        p["plots"] = [{"identifier": 1, "tokens": [flow.other], "plot": "seethe"}]

    flow.player(put)
    flow.player(lambda p: p.update(relics=["absol_tyrantslament"]), pid=flow.other)
    flow.use("ability", "puppetsoftheblade")
    flow.player(lambda p: p.update(fleet_cc=8))
    position, _ = flow.plain_pair()
    flow.space(position, flow.me, {"dreadnought": 3})

    def damaged_tyrant(state: Json) -> None:
        system = state["systems"][position]
        system["space_units"][flow.other] = {"tyrantslament": 1}
        system["damaged_units"] = {"space": {flow.other: {"tyrantslament": 1}}}

    flow.edit(damaged_tyrant)
    flow.edit(active=flow.other)  # Seethe captures only for the DEFENDING Obsidian
    flow.activate(position)
    flow.post("/tactical/step/next")  # MOVEMENT -> SPACE_CANNON (the Tyrant's own cannon)
    _pass_space_cannon(flow)
    flow.to_step("SPACE_COMBAT")
    flow.start_space_combat()
    flow.fight()
    state = flow.state()
    assert state["systems"][position]["space_units"].get(flow.other) in (None, {})
    assert (state["players"][flow.me].get("captured_units") or {}) == {}
    assert "absol_tyrantslament" in state["decks"]["purged"]
    # Nothing was captured, so the status clause has nothing to place back: no Seethe offer.
    flow.to_status()
    assert not flow.has_offer("Seethe"), flow.offers()
    assert flow.state()["systems"][position]["space_units"].get(flow.me, {}).get(
        "tyrantslament", 0
    ) == 0


def _pass_space_cannon(flow: Flow) -> None:
    """The Tyrant's own SPACE CANNON opens a window; its owner passes so the combat is clean."""
    for _ in range(4):
        state = flow.state()
        window = state.get("pending_window") or {}
        if window.get("window_type") != "SPACE_CANNON":
            return
        queued = window["queue"][window["cursor"]]
        flow.post(
            "/tactical/space-cannon/pass",
            {"faction": state["players"][queued]["faction"]},
        )


# ------------------------------------------------------------------ PAX mechs / breakthroughs


@covers("pax:units:firmament_mech", "pax:breakthroughs:firmamentbt")
def test_pax_status_phase_end_viper_deploy_and_sowing(pax_registry: StaticDataRegistry) -> None:
    """PAX: at the END of the status phase The Sowing places trade goods and the Viper EX-23 is
    deployed into coexistence on a non-home planet of a player with no scored secrets."""
    flow = Flow(pax_registry, "firmament", pax=True)
    position, _ = flow.plain_pair()
    flow.set_tile(position, "26")
    planet = flow.planets(position)[0]
    flow.ground(position, planet, flow.other, {"infantry": 1})
    flow.player(lambda p: p.update(breakthrough_unlocked=True, trade_goods=4))
    flow.to_status()
    flow.finish_status()
    flow.accept("The Sowing", {"amount": 2})
    offer = flow.offer("Viper EX-23")
    assert f"{position}|{planet}" in [o["value"] for o in offer["inputs"][0]["options"]]
    flow.accept("Viper EX-23", {"planet": f"{position}|{planet}"})
    state = flow.state()
    assert state["players"][flow.me]["breakthrough_tg"] == 2
    system = state["systems"][position]
    assert system["planet_units"][planet][flow.me] == {"mech": 1}
    assert system["planet_owners"][planet] == flow.other
    assert flow.me in system["coexisting"][planet]


# ------------------------------------------------ PAX relic units and the plots (T-0186)


def _placed_plot(flow: Flow, plot: str) -> None:
    """``plot`` in the Firmament's play area, revealed, with the rival's control token."""
    def put(p: Json) -> None:
        p["private"]["plot_hand"] = [x for x in p["private"]["plot_hand"] if x != plot]
        p["private"]["plot_identities"] = {"1": plot}
        p["plots"] = [{"identifier": 1, "tokens": [flow.other], "plot": plot}]

    flow.player(put)


def test_pax_assail_cannot_name_the_tyrants_lament(
    pax_registry: StaticDataRegistry,
) -> None:
    """A plot counts as a faction ability, so Assail never offers the immune relic ship."""
    flow = Flow(pax_registry, "firmament", pax=True)
    _placed_plot(flow, "assail")
    position = flow.neighbor_of(flow.home)
    flow.space(position, flow.other, {"tyrantslament": 1, "destroyer": 2})
    flow.player(lambda p: p.update(relics=["absol_tyrantslament"]), pid=flow.other)
    flow.use("ability", "puppetsoftheblade")
    offer = flow.offer("Assail")
    values = [option["value"] for option in offer["inputs"][0]["options"]]
    assert "tyrantslament" not in values
    assert "destroyer" in values
    # The puppeted player picks WHICH destroyers die; the Tyrant is never a candidate there too.
    flow.accept("Assail", {"ship_type": "destroyer"})
    pick = flow.offer("Assail: ships to destroy", pid=flow.other)
    options = [option["value"] for option in pick["inputs"][0]["options"]]
    assert all("tyrantslament" not in value for value in options)
    flow.accept(
        "Assail: ships to destroy",
        {"ships": [value for value in options if value.startswith(f"{position}|")]},
        pid=flow.other,
    )
    units = flow.state()["systems"][position]["space_units"][flow.other]
    assert units["tyrantslament"] == 1
    assert units.get("destroyer", 0) == 0


def test_pax_siphon_cannot_take_a_relic_unit_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Plenary Orbital card stays with its owner: an opponent's plot cannot touch it."""
    flow = Flow(pax_registry, "firmament", pax=True)
    _placed_plot(flow, "siphon")
    flow.player(
        lambda p: p.update(relics=["absol_plenaryorbital", "quantumcore"]), pid=flow.other
    )
    flow.use("ability", "puppetsoftheblade")
    offer = flow.offer("Siphon")
    assert [option["value"] for option in offer["inputs"][0]["options"]] == ["quantumcore"]
    flow.accept("Siphon", {"relic": "quantumcore"})
    state = flow.state()
    assert "quantumcore" in state["players"][flow.me]["relics"]
    assert "absol_plenaryorbital" in state["players"][flow.other]["relics"]


# ------------------------------------------------- T-0200: the ruling fixes through the API


def test_pax_seethe_status_return_is_an_offer_the_obsidian_may_decline(
    pax_registry: StaticDataRegistry,
) -> None:
    """F_firmament Seethe 5 (user 2026-12-07): the Obsidian may keep every captured unit."""
    flow = Flow(pax_registry, "firmament", pax=True)
    _placed_plot(flow, "seethe")
    flow.use("ability", "puppetsoftheblade")
    flow.player(lambda p: p.update(captured_units={flow.other: {"cruiser": 1}}))
    flow.space(flow.neighbor_of(flow.home), flow.me, {"destroyer": 1})
    flow.to_status()
    offer = flow.offer("Seethe: return captured units")
    assert not offer["mandatory"], "the return is optional"
    flow.post("/offers/decline", {"actor_id": flow.me, "offer_id": offer["id"]})
    assert flow.state()["players"][flow.me]["captured_units"] == {
        flow.other: {"cruiser": 1}
    }


def test_pax_seethe_returns_a_ground_force_into_a_space_area(
    pax_registry: StaticDataRegistry,
) -> None:
    """F_firmament Seethe 6: a returned ground force may go to the space area of the chosen
    system when the Obsidian's ships there have the capacity for it."""
    flow = Flow(pax_registry, "firmament", pax=True)
    _placed_plot(flow, "seethe")
    flow.use("ability", "puppetsoftheblade")
    flow.player(lambda p: p.update(captured_units={flow.other: {"mech": 1}}))
    flow.space(flow.home, flow.me, {"carrier": 1})  # capacity 4 for the returning mech
    flow.to_status()
    flow.accept(
        "Seethe: return captured units",
        {"ground:mech": [f"{flow.other}|mech>{flow.home}|space"]},
    )
    state = flow.state()
    assert state["players"][flow.me]["captured_units"] == {}
    assert state["systems"][flow.home]["space_units"][flow.me]["mech"] == 1


def test_pax_malevolency_is_revealed_with_an_empty_fleet_pool(
    pax_registry: StaticDataRegistry,
) -> None:
    """F_firmament x-malevolency 3: the reveal is mandatory and public; an empty fleet pool
    reveals the card and removes nothing."""
    flow = Flow(pax_registry, "firmament", pax=True)
    flow.give_note("malevolency", flow.other)

    def empty_pool(s: Json) -> None:
        s["players"][flow.other]["fleet_cc"] = 0
        for system in s["systems"].values():  # no ships, so no fleet-pool window
            system["space_units"].pop(flow.other, None)

    flow.edit(empty_pool)
    flow.to_status()
    flow.finish_status()
    state = flow.state()
    assert state["players"][flow.other]["fleet_cc"] == 0
    notes = [
        note for note in state["ability_notes"]
        if note["component"] == "promissory_notes:malevolency"
        and note["player"] == flow.other
    ]
    assert notes, "the empty pool still reveals the card (a public note)"
    assert "removed 0" in notes[-1]["detail"], notes[-1]["detail"]
    # The revelation is PUBLIC: the Activity feed carries it.
    assert any(
        fact["type"] == "ability_used" and fact["player_id"] == flow.other
        and "revealed" in (fact.get("detail") or "")
        for fact in _facts(flow)
    )


@covers("pax:breakthroughs:firmamentbt")
def test_pax_sowing_counts_a_secret_scored_through_plots_within_plots(
    pax_registry: StaticDataRegistry,
) -> None:
    """F_firmament o-the-sowing 3: a secret scored through Plots Within Plots counts."""
    flow = Flow(pax_registry, "firmament", pax=True)
    flow.player(lambda p: p.update(breakthrough_unlocked=True, trade_goods=0))
    state = flow.state()
    state["players"][flow.other]["scored_secrets"] = ["a"]
    state["objectives"]["plot_scored"] = {"a": [flow.me]}
    resp = flow.client.put("/state", json=state)
    assert resp.status_code == 200, resp.text
    flow.to_status()
    flow.finish_status()
    assert flow.state()["players"][flow.me]["breakthrough_tg"] == 1


# ---------------------------------------- T-0201: Assail's flagship copy and the Enervate loop


def _placed_plot_tokens(flow: Flow, plot: str, tokens: list[str]) -> None:
    """``plot`` revealed in the Firmament's play area with the control tokens of ``tokens``."""
    def put(p: Json) -> None:
        p["private"]["plot_hand"] = [x for x in p["private"]["plot_hand"] if x != plot]
        p["private"]["plot_identities"] = {"1": plot}
        p["plots"] = [{"identifier": 1, "tokens": list(tokens), "plot": plot}]

    flow.player(put)


def test_pax_assail_copies_a_puppet_flagship_at_the_start_of_the_turn(
    pax_registry: StaticDataRegistry,
) -> None:
    """F_firmament Assail 3: the start of the Obsidian's turn offers one puppeted flagship."""
    flow = Flow(pax_registry, "firmament", other="mentak", pax=True)
    _placed_plot(flow, "assail")
    flow.clear_space(flow.other_home)  # no non-fighter ships: the reveal clause has no target
    flow.use("ability", "puppetsoftheblade")
    position = flow.neighbor_of(flow.home)
    flow.space(position, flow.me, {"flagship": 1})
    flow.space(position, flow.other, {"flagship": 1})
    flow.end_turn(flow.me)
    flow.pass_and_end(flow.other)  # back to the Obsidian: the turn-start offer appears
    offer = flow.offer("Assail: copy")
    assert not offer["mandatory"], "the copy is optional"
    values = [option["value"] for option in offer["inputs"][0]["options"]]
    assert values == [flow.other]
    flow.accept("Assail: copy", {"puppet": flow.other})
    state = flow.state()
    copied = [
        effect for effect in state["active_effects"]
        if effect["key"] == "genericcards:assail:flagship"
    ]
    assert copied and copied[0]["data"] == {
        "puppet": flow.other, "unit": "mentak_flagship", "silent": True,
    }
    assert any(
        fact["type"] == "ability_used" and "flagship text ability" in (fact.get("detail") or "")
        for fact in _facts(flow)
    )


def test_pax_enervate_performs_one_borrowed_strategic_action_per_puppet(
    pax_registry: StaticDataRegistry,
) -> None:
    """F_firmament Plot cards 4: the Enervate reveal resolves once for each puppeted player."""
    flow = Flow(pax_registry, "firmament", third="hacan", pax=True)
    _placed_plot_tokens(flow, "enervate", [flow.other, flow.third])
    flow.player(lambda p: p.update(strategy_cards=[1], exhausted_strategy_cards=[]), flow.other)
    flow.player(lambda p: p.update(strategy_cards=[8], exhausted_strategy_cards=[]), flow.third)
    flow.use("ability", "puppetsoftheblade")
    # Enervate 4: with two puppeted players the Obsidian chooses who acts first - pick the third
    # player (second token) through the real API, ahead of token order.
    offer = flow.offer("who acts next")
    assert offer["mandatory"]
    assert [option["value"] for option in offer["inputs"][0]["options"]] == [
        flow.other, flow.third]
    flow.accept("who acts next", {"puppet": flow.third})
    offer = flow.offer("Enervate")
    assert [option["value"] for option in offer["inputs"][0]["options"]] == [8]
    flow.accept("Enervate", {"initiative": 8})
    state = flow.state()
    assert state["pending_strategy"]["initiative"] == 8
    assert state["players"][flow.third]["exhausted_strategy_cards"] == [8]
    assert state["players"][flow.other]["exhausted_strategy_cards"] == []
    flow.post("/strategy/primary-step",
              {"player_id": flow.me, "payload": {"objective": None}})
    # Everybody passes the secondary: its close starts the second puppeted player's action.
    state = flow.state()
    while (
        state.get("pending_window")
        and state["pending_window"]["window_type"] == "STRATEGY_SECONDARY"
    ):
        window = state["pending_window"]
        responder = window["queue"][window["cursor"]]
        flow.post("/strategy/secondary", {"player_id": responder, "execute": False})
        state = flow.state()
    # One puppeted player left: no order prompt, their card choice comes straight away.
    assert not flow.has_offer("who acts next")
    offer = flow.offer("Enervate")
    assert [option["value"] for option in offer["inputs"][0]["options"]] == [1]
    flow.accept("Enervate", {"initiative": 1})
    state = flow.state()
    assert state["players"][flow.other]["exhausted_strategy_cards"] == [1]
    assert state["pending_strategy"]["initiative"] == 1
