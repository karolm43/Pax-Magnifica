"""Relic scenarios through the real API (T-0431).

One scenario per relic the compliance sweep listed as untested, in the situation its
text describes (``assets/data/relics``; ``docs/rules_tirules/C_relics.md`` and
``docs/rules_pax/C_relics.md``): the offer/component action reaches the player, one
visible effect lands, and the Activity feed carries it. Relics are handed over by
God-Mode or gained through a real transaction table; ACTION relics go through
``POST /relic/play`` exactly as the client drives them.
"""

from __future__ import annotations

import pytest

from src.core import variants
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _facts(flow: Flow) -> list[Json]:
    feed = flow.client.get("/history/activity").json()
    return [f for e in feed["entries"] for f in e["activity"]["facts"]]


def _give_relic(flow: Flow, relic: str, pid: str | None = None) -> None:
    flow.player(lambda p: p["relics"].append(relic), pid)


def _me(flow: Flow) -> Json:
    return flow.state()["players"][flow.me]  # type: ignore[no-any-return]


def _resolve_exploration(flow: Flow, planet: str) -> None:
    """Draw and resolve the first enabled exploration option (the Titans flow pattern)."""
    view: Json = flow.client.get("/exploration").json()
    if view["current"] is None:
        flow.post("/exploration/draw", {"planet": planet})
        view = flow.client.get("/exploration").json()
    current = view["current"]
    if current is None:
        return
    option = next(o for o in current["options"] if o.get("enabled", True))
    params = option.get("params") or []
    body: Json = {"option": option["id"]}
    if params:
        body["param"] = params[0]["value"] if isinstance(params[0], dict) else params[0]
    flow.post("/exploration/resolve", body)


def _control_planet(flow: Flow, position: str, planet: str) -> None:
    def setup(state: Json) -> None:
        system = state["systems"][position]
        system["planet_owners"][planet] = flow.me
        if planet not in system.get("added_planets", []):
            system.setdefault("added_planets", []).append(planet)
        player = state["players"][flow.me]
        if planet not in player["controlled_planets"]:
            player["controlled_planets"].append(planet)

    flow.edit(setup)


# ------------------------------------------------------------------ Crown of Emphidia


@covers("relics:emphidia")
def test_emphidia_explores_a_controlled_planet_after_a_tactical_action(
    registry: StaticDataRegistry,
) -> None:
    """After a tactical action, exhaust the Crown to explore 1 planet I control."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")  # Wellon: an industrial planet to explore
        planet = flow.planets(position)[0]
        _control_planet(flow, position, planet)
        _give_relic(flow, "emphidia")
        flow.activate(position)
        flow.decline_all()
        flow.end_turn()
        assert flow.has_offer("Crown of Emphidia", flow.me), flow.offers(flow.me)
        offer = flow.offer("Crown of Emphidia", flow.me)
        assert offer["source"] == "relics:emphidia", offer
        flow.accept("Crown of Emphidia", {"planet": planet})
        assert "emphidia" in _me(flow)["exhausted_relics"]
        assert flow.state()["exploration"] is not None
        _resolve_exploration(flow, planet)
        assert any(
            f["type"] == "relic" and f["value"] == "emphidia"
            and f["detail"] == "exhausted"
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:relics:emphidia")
def test_pax_emphidia_explores_a_planet_in_the_active_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Crown: after a tactical action, explore a controlled planet in the active
    system that holds my units - no exhaust."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")
        planet = flow.planets(position)[0]
        _control_planet(flow, position, planet)
        flow.ground(position, planet, flow.me, {"infantry": 1})
        _give_relic(flow, "emphidia")
        flow.activate(position)
        flow.decline_all()
        flow.end_turn()
        assert flow.has_offer("Crown of Emphidia", flow.me), flow.offers(flow.me)
        flow.accept("Crown of Emphidia", {"planet": planet})
        assert flow.state()["exploration"] is not None
        assert "emphidia" not in _me(flow)["exhausted_relics"]  # PAX: no exhaust
        _resolve_exploration(flow, planet)
        assert any(f["type"] == "explore_card" for f in _facts(flow)), _facts(flow)
    finally:
        flow.close()


# ------------------------------------------------------------------ Enigmatic Device


@covers("relics:enigmaticdevice")
def test_enigmatic_device_relic_researches_for_six_resources(
    registry: StaticDataRegistry,
) -> None:
    """ACTION: spend 6 resources and purge the device to research 1 technology."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _give_relic(flow, "enigmaticdevice")
        flow.player(lambda p: p.update(trade_goods=6))
        rows = flow.client.get(
            "/relic/playable", params={"player_id": flow.me}
        ).json()["relics"]
        row = next(r for r in rows if r["relic_id"] == "enigmaticdevice")
        assert row["playable"] is True, row
        form = flow.client.get(
            "/relic/enigmaticdevice/inputs", params={"player_id": flow.me}
        ).json()
        tech = form["inputs"][0]["options"][0]["value"]
        flow.post("/relic/play", {
            "player_id": flow.me, "relic_id": "enigmaticdevice",
            "actor_id": flow.me, "params": {},
        })
        player = _me(flow)
        assert "enigmaticdevice" not in player["relics"]
        assert "enigmaticdevice" in flow.state()["decks"]["purged"]
        offer = next(
            o for o in flow.offers(flow.me) if o["name"] == "Enigmatic Device"
        )
        assert any(i["key"] == "research" for i in offer["inputs"])
        flow.post("/offers/accept", {
            "actor_id": flow.me, "offer_id": offer["id"],
            "params": {"research": {
                "tech": tech, "skips": [], "planets": [], "trade_goods": 6,
            }},
        })
        player = _me(flow)
        assert tech in player["technologies"]
        assert player["trade_goods"] == 0
        assert any(
            f["type"] == "tech" and f["value"] == tech for f in _facts(flow)
        ), _facts(flow)
        assert any(
            f["type"] == "relic" and f["value"] == "enigmaticdevice"
            and f["detail"] == "lost"
            for f in _facts(flow)
        )
    finally:
        flow.close()


# ------------------------------------------------------------------ Metali Void Armaments


@covers("relics:metalivoidarmaments")
def test_metali_void_armaments_grants_afb_in_space_combat(
    registry: StaticDataRegistry,
) -> None:
    """During AFB, resolve ANTI-FIGHTER BARRAGE 6 (x3) with the Armaments in hand."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _give_relic(flow, "metalivoidarmaments")
        flow.space_combat({"carrier": 2, "fighter": 3}, {"destroyer": 1, "fighter": 3})
        assert flow.has_offer("Metali Void Armaments", flow.me), flow.offers(flow.me)
        flow.accept("Metali Void Armaments", {})
        flow.fight()
        log = flow.battle().get("log") or []
        afb_rolls = [
            roll
            for entry in log if entry["phase"] == "AFB"
            for rolls in entry["rolls"].values() for roll in rolls
        ]
        assert any(r["baseType"] == "relic" for r in afb_rolls), log
    finally:
        flow.close()


@covers("pax:relics:metalivoidarmaments")
def test_pax_metali_void_armaments_purges_to_roll_per_planetless_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Armaments: purge at combat start to roll 1 die per planetless system."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _give_relic(flow, "metalivoidarmaments")
        position, _ = flow.plain_pair()
        flow.set_tile(position, "46")  # an empty system: no planets at all
        # Two more empty, frontier-free systems so the barrage has dice to roll.
        homes = {flow.home, flow.other_home}
        extras = [p for p in sorted(flow.state()["systems"]) if p not in homes][:2]
        for extra in extras:
            flow.set_tile(extra, "46")
        def no_frontier(state: Json) -> None:
            for p in [position, *extras]:
                if p in state["systems"]:
                    state["systems"][p]["frontier_token"] = False

        flow.edit(no_frontier)
        flow.space(position, flow.me, {"carrier": 2})
        flow.space(position, flow.other, {"destroyer": 1, "fighter": 2})
        flow.activate(position)
        flow.to_step("SPACE_COMBAT")
        flow.start_space_combat()
        assert flow.has_offer("purge to roll", flow.me), flow.offers(flow.me)
        flow.accept("purge to roll", {})
        state = flow.state()
        assert "metalivoidarmaments" not in state["players"][flow.me]["relics"]
        assert "metalivoidarmaments" in state["decks"]["purged"]
        notes = [
            f for f in _facts(flow)
            if f["type"] == "ability_used" and f["value"] == "relics:metalivoidarmaments"
        ]
        assert notes and not notes[-1]["detail"].startswith("0 hit(s) from 0"), notes
        flow.fight()
    finally:
        flow.close()


# ------------------------------------------------------------------ The Obsidian


def _gain_via_trade(flow: Flow, relic: str) -> None:
    """Forge ``relic`` from 3 cultural fragments off the top of the named relic deck.

    Relics cannot move through an ordinary transaction table (only Black Market
    Dealings allows that), so the fragment forge is the real-API gain path.
    """
    flow.set_deck("relic_deck", [relic])
    flow.player(lambda p: p.update(relic_fragments=["crf1", "crf2", "crf3"]))
    flow.post("/relic/forge", {
        "player_id": flow.me, "fragments": ["crf1", "crf2", "crf3"],
    })


@covers("relics:obsidian")
def test_obsidian_draws_a_secret_objective_when_gained(registry: StaticDataRegistry) -> None:
    """When you gain The Obsidian, draw 1 secret objective (+1 secret limit)."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        before = len(_me(flow)["private"]["secret_objectives"])
        _gain_via_trade(flow, "obsidian")
        assert "obsidian" in _me(flow)["relics"]
        # With no give-back choice needed the decide offer may already be settled.
        if flow.has_offer("The Obsidian", flow.me):
            flow.accept("The Obsidian", {})
        player = _me(flow)
        assert len(player["private"]["secret_objectives"]) == before + 1
        assert any(
            f["type"] == "relic" and f["value"] == "obsidian"
            and f["detail"] == "gained"
            for f in _facts(flow)
        )
    finally:
        flow.close()


@covers("pax:relics:obsidian")
def test_pax_obsidian_draws_a_secret_objective_when_gained(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Obsidian: gaining it draws 1 secret objective through the real trade."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        before = len(_me(flow)["private"]["secret_objectives"])
        _gain_via_trade(flow, "obsidian")
        assert "obsidian" in _me(flow)["relics"]
        if flow.has_offer("The Obsidian", flow.me):
            flow.accept("The Obsidian", {})
        assert len(_me(flow)["private"]["secret_objectives"]) == before + 1
        assert any(
            f["type"] == "relic" and f["value"] == "obsidian"
            and f["detail"] == "gained"
            for f in _facts(flow)
        )
    finally:
        flow.close()


# ------------------------------------------------------------------ The Quantumcore


@covers("relics:quantumcore")
def test_quantumcore_grants_your_breakthrough_when_gained(
    registry: StaticDataRegistry,
) -> None:
    """When you gain The Quantumcore, gain your breakthrough (official text)."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        assert _me(flow)["breakthrough_unlocked"] is False
        _gain_via_trade(flow, "quantumcore")
        assert "quantumcore" in _me(flow)["relics"]
        assert _me(flow)["breakthrough_unlocked"] is True
        assert any(
            f["type"] == "relic" and f["value"] == "quantumcore"
            and f["detail"] == "gained"
            for f in _facts(flow)
        )
        assert any(f["type"] == "breakthrough_unlocked" for f in _facts(flow)), _facts(flow)
    finally:
        flow.close()


@covers("pax:relics:quantumcore")
def test_pax_quantumcore_grants_its_technology_when_gained(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Quantumcore: gaining it grants the Quantumcore technology immediately."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _gain_via_trade(flow, "quantumcore")
        assert "quantumcore" in _me(flow)["relics"]
        assert "absol_techquantumcore" in _me(flow)["technologies"]
        assert any(
            f["type"] == "tech" and f["value"] == "absol_techquantumcore"
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


# ------------------------------------------------------------------ Shard of the Throne


@covers("pax:relics:shard")
def test_pax_shard_gains_a_victory_point_and_two_votes(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Shard: +1 VP when gained, and +2 votes when I cast votes in an agenda.

    The loss clause is unit-tested (relics cannot be traded back through an ordinary
    transaction table)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        before = _me(flow)["victory_points"]
        _gain_via_trade(flow, "shard")
        assert "shard" in _me(flow)["relics"]
        assert _me(flow)["victory_points"] == before + 1
        assert any(
            f["type"] == "vp" and f["delta"] == 1 and f["player_id"] == flow.me
            for f in _facts(flow)
        )
        # PAX text: "When you cast votes during the agenda phase, you cast 2
        # additional votes" (per copy) - cast one real ballot over one planet.
        flow.post("/god-mode/patch", {"custodians_removed": True})
        flow.to_status()
        flow.finish_status()
        service = flow.client.app.state.ctx.service  # type: ignore[attr-defined]
        state = service.current_state().clone()
        assert state.phase.value == "AGENDA"
        state.decks.agenda_deck = ["mutiny"]
        state.decks.agenda_deck_seeded = True
        service.replace_state(state, label="test")
        speaker = str(state.speaker_id)
        flow.post("/agenda/reveal", {"player_id": speaker})
        planet = next(
            p for p in flow.planets(flow.home)
            if (flow.registry.planets[p].influence or 0) > 0
        )
        influence = int(flow.registry.planets[planet].influence or 0)
        agenda = flow.state()["agenda"]
        outcome = agenda["outcomes"][0]
        for _ in range(4):
            agenda = flow.state()["agenda"]
            if agenda["step"] != "VOTE":
                break
            voter = next(
                pid for pid in agenda["vote_order"]
                if pid not in agenda["votes"]
                and pid not in agenda["abstained"]
                and pid not in agenda["blocked"]
            )
            if voter == flow.me:
                flow.post("/agenda/vote", {
                    "player_id": voter, "outcome": outcome, "planets": [planet],
                })
                ballot = flow.state()["agenda"]["votes"][flow.me]
                assert ballot["votes"] == influence + 2, ballot
                break
            flow.post("/agenda/abstain", {"player_id": voter})
    finally:
        flow.close()


@covers("relics:shard")
def test_official_shard_grants_a_victory_point_when_gained(
    registry: StaticDataRegistry,
) -> None:
    """Official Shard: when you gain this card, gain 1 victory point."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        before = _me(flow)["victory_points"]
        _gain_via_trade(flow, "shard")
        assert "shard" in _me(flow)["relics"]
        assert _me(flow)["victory_points"] == before + 1
        assert any(
            f["type"] == "vp" and f["delta"] == 1 and f["player_id"] == flow.me
            for f in _facts(flow)
        )
    finally:
        flow.close()


# ------------------------------------------------------------------ JR-XS455-O (Titan prototype)


@covers("relics:titanprototype")
def test_titan_prototype_decline_gives_a_trade_good(registry: StaticDataRegistry) -> None:
    """ACTION: the chosen player may pay 3 TG for a structure, else gains 1 TG."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _give_relic(flow, "titanprototype")
        form = flow.client.get(
            "/relic/titanprototype/inputs", params={"player_id": flow.me}
        ).json()
        by_key = {i["key"]: i for i in form["inputs"]}
        placement_key = f"placement_{flow.other}"
        assert "none" in [o["value"] for o in by_key[placement_key]["options"]]
        tg_before = flow.state()["players"][flow.other]["trade_goods"]
        flow.post("/relic/play", {
            "player_id": flow.me, "relic_id": "titanprototype",
            "actor_id": flow.me,
            "params": {"player": flow.other, placement_key: "none"},
        })
        player = _me(flow)
        assert "titanprototype" in player["exhausted_relics"]
        assert flow.state()["players"][flow.other]["trade_goods"] == tg_before + 1
        assert any(
            f["type"] == "tg" and f["delta"] == 1 and f["player_id"] == flow.other
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:relics:titanprototype")
def test_pax_titan_prototype_decline_pays_per_structure(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX JR: choose a planet; its controller declines and gains 1 TG per structure."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _give_relic(flow, "titanprototype")
        planet = flow.planets(flow.other_home)[0]
        form = flow.client.get(
            "/relic/titanprototype/inputs", params={"player_id": flow.me}
        ).json()
        by_key = {i["key"]: i for i in form["inputs"]}
        assert planet in [o["value"] for o in by_key["planet"]["options"]], form
        answer_key = f"answer_{planet}"
        decline = by_key[answer_key]["options"][0]["value"]
        tg_before = flow.state()["players"][flow.other]["trade_goods"]
        flow.post("/relic/play", {
            "player_id": flow.me, "relic_id": "titanprototype",
            "actor_id": flow.me,
            "params": {"planet": planet, answer_key: decline},
        })
        assert "titanprototype" in _me(flow)["exhausted_relics"]
        gained = flow.state()["players"][flow.other]["trade_goods"] - tg_before
        assert gained >= 1  # her home planet carries at least its space dock
        assert any(
            f["type"] == "tg" and f["delta"] == gained and f["player_id"] == flow.other
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


# ------------------------------------------------------------------ PAX Absol relics


@covers("pax:relics:absol_luxarchtreatise")
def test_pax_luxarch_treatise_places_out_of_play_and_purges(
    pax_registry: StaticDataRegistry,
) -> None:
    """Activate a system with my token, place the Treatise out of play, purge at end."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        position, _ = flow.plain_pair()
        flow.edit(lambda s: s["systems"][position].__setitem__("command_tokens", [flow.me]))
        _give_relic(flow, "absol_luxarchtreatise")
        before = _me(flow)
        flow.activate(position)
        flow.accept("Luxarch", {})
        placed = _me(flow)
        assert "absol_luxarchtreatise" not in placed["relics"]
        assert placed["placed_relics"] == ["absol_luxarchtreatise"]
        flow.post("/tactical/end")
        assert "absol_luxarchtreatise" in flow.state()["decks"]["purged"]
        # Activating with my own token on the system spends 1 tactic token from the
        # pool and returns the board token to my reinforcements (Luxarch clause 1).
        assert _me(flow)["tactical_cc"] == before["tactical_cc"] - 1
        assert _me(flow)["cc_reinf"] == before["cc_reinf"] + 1
        assert any(
            f["type"] == "relic" and f["value"] == "absol_luxarchtreatise"
            and f["detail"] == "placed"
            for f in _facts(flow)
        )
    finally:
        flow.close()


@covers("pax:relics:absol_plenaryorbital")
def test_pax_plenary_orbital_deploys_after_activation(pax_registry: StaticDataRegistry) -> None:
    """DEPLOY: after activating, place the Plenary dock on my planet in that system."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")
        planet = flow.planets(position)[0]
        _control_planet(flow, position, planet)
        _give_relic(flow, "absol_plenaryorbital")
        flow.activate(position)
        assert flow.has_offer("Plenary Orbital", flow.me), flow.offers(flow.me)
        flow.accept("Plenary Orbital", {"planet": planet})
        system = flow.state()["systems"][position]
        assert system["planet_units"][planet][flow.me].get("plenaryorbital") == 1
        assert any(
            f["type"] == "units" and f["value"] == "plenaryorbital"
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:relics:absol_syncretone")
def test_pax_syncretone_lets_ships_pass_foreign_ships(pax_registry: StaticDataRegistry) -> None:
    """After activating, purge the Syncretone to move through other players' ships."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        source, middle = flow.plain_pair()
        grid = flow.grid()
        homes = {str(p["home_position"]) for p in flow.state()["players"].values()}
        far = next(
            p for p in sorted(grid.neighbors(middle))
            if p != source and p in flow.state()["systems"] and p not in homes
            and not grid.anomalies_at(p)
        )
        flow.space(source, flow.me, {"cruiser": 1})
        flow.space(middle, flow.other, {"destroyer": 1})
        _give_relic(flow, "absol_syncretone")
        flow.activate(far)
        assert flow.has_offer("Syncretone", flow.me), flow.offers(flow.me)
        flow.accept("Syncretone", {})
        assert "absol_syncretone" in flow.state()["decks"]["purged"]
        assert any(
            f["type"] == "relic" and f["value"] == "absol_syncretone"
            and f["detail"] == "lost"
            for f in _facts(flow)
        ), _facts(flow)
        flow.post("/tactical/move", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "fromPosition": source,
            "ships": [{"baseType": "cruiser", "count": 1}],
            "cargo": [], "route": [source, middle, far],
        })
        assert flow.state()["systems"][far]["space_units"].get(flow.me) == {
            "cruiser": 1,
        }
    finally:
        flow.close()


@covers("pax:relics:absol_tyrantslament")
def test_pax_tyrants_lament_deploys_at_turn_end(pax_registry: StaticDataRegistry) -> None:
    """DEPLOY at end of turn: place the Lament in a system with my ships."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = flow.home
        flow.space(home, flow.me, {"cruiser": 1})
        _give_relic(flow, "absol_tyrantslament")
        # T-0863: pass only - the held end-of-turn window offers the relic for me to answer.
        flow.player(
            lambda p: p.update(exhausted_strategy_cards=list(p["strategy_cards"])),
            flow.me,
        )
        flow.post("/turn/pass", {"player_id": flow.me})
        flow.pass_reactions()
        assert flow.has_offer("Tyrant's Lament", flow.me), flow.offers(flow.me)
        flow.accept("Tyrant's Lament", {"position": home})
        units = flow.state()["systems"][home]["space_units"][flow.me]
        assert units.get("tyrantslament") == 1
        assert any(
            f["type"] == "units" and f["value"] == "tyrantslament"
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:relics:sigma_forgotten")
def test_pax_the_forgotten_produces_and_changes_hands(pax_registry: StaticDataRegistry) -> None:
    """ACTION: produce 2 units at -4 resources in a dock system, then give the card away."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        home = flow.home
        planet = flow.planets(home)[0]
        flow.ground(home, planet, flow.me, {"spacedock": 1})
        _give_relic(flow, "sigma_forgotten")
        rows = flow.client.get(
            "/relic/playable", params={"player_id": flow.me}
        ).json()["relics"]
        row = next(r for r in rows if r["relic_id"] == "sigma_forgotten")
        assert row["playable"] is True, row
        flow.post("/relic/play", {
            "player_id": flow.me, "relic_id": "sigma_forgotten",
            "actor_id": flow.me, "params": {"system": home},
        })
        grant = flow.state()["production_grant"]
        assert grant["position"] == home and grant["units"] == 2
        assert "sigma_forgotten" in _me(flow)["relics"]  # given only after production
        flow.post("/tactical/produce", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "orders": [{"baseType": "cruiser", "count": 2}],
            "spend": {"planets": [], "tradeGoods": 0},
        })
        after = flow.state()
        assert after["systems"][home]["space_units"][flow.me]["cruiser"] == 2
        assert "sigma_forgotten" not in after["players"][flow.me]["relics"]
        assert "sigma_forgotten" in after["players"][flow.other]["relics"]
        assert "sigma_forgotten" in after["players"][flow.other]["exhausted_relics"]
        assert any(
            f["type"] == "relic" and f["value"] == "sigma_forgotten"
            and f["detail"] == "gained" and f["player_id"] == flow.other
            for f in _facts(flow)
        )
    finally:
        flow.close()
