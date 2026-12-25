"""Exploration-card scenarios through the real API (T-0454).

One scenario per exploration card the compliance sweep listed as untested, in both
content sets. Each card is named on top of its deck (``Flow.set_deck``), the player
reaches it through a real trigger - gaining control of a planet by invasion for the
planet decks, or playing Exploration Probe on a frontier token for the frontier
deck - resolves it through ``POST /exploration/resolve``, and the visible effect is
checked in the state and in the Activity feed.

Card texts and numbers are read from the registries (``assets/``); the tirules
headings for Entropic Field, Gamma Relay, Lost Crew, Propulsion Research Facility
and Tomb of Emphidia are empty, so these scenarios assert the asset text and cite
no ``@ruling`` id for them.
"""

from __future__ import annotations

import pytest

from src.core import variants
from src.core.components import ComponentCategory
from src.core.game_state import GameState
from src.core.planet_stats import attachment_defs, planet_stats
from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers

_SCAR_TILE = "116"  # Lemox: an entropic scar with a planet (R_entropic_scars)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax_registry() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _me(flow: Flow) -> Json:
    return flow.state()["players"][flow.me]  # type: ignore[no-any-return]


def _facts(flow: Flow) -> list[Json]:
    feed = flow.client.get("/history/activity").json()
    return [f for e in feed["entries"] for f in e["activity"]["facts"]]


def _traits(reg: StaticDataRegistry, planet: str) -> list[str]:
    definition = reg.planets[planet]
    raw = [
        *(definition.planet_types or []),
        *([definition.planet_type] if definition.planet_type else []),
    ]
    return [t.lower() for t in raw]


def _planet_tile(
    reg: StaticDataRegistry, trait: str, *, specialty: str | None = None,
    without_specialty: bool = False,
) -> tuple[str, str]:
    """A single-planet, single-trait, anomaly-free tile holding a planet of ``trait``."""
    for tile_id in sorted(reg.systems):
        system = reg.systems[tile_id]
        if system.anomalies or len(system.planets) != 1:
            continue
        planet = system.planets[0]
        definition = reg.planets.get(planet)
        if definition is None or definition.faction_homeworld or definition.legendary_ability_name:
            continue
        if _traits(reg, planet) != [trait]:
            continue
        specialties = [s.lower() for s in (definition.tech_specialties or [])]
        if without_specialty and specialties:
            continue
        if specialty is not None and specialty not in specialties:
            continue
        return tile_id, planet
    raise AssertionError(f"no {trait} planet tile (specialty={specialty})")


def _gain_control_and_draw(
    flow: Flow, reg: StaticDataRegistry, trait: str, card_id: str, *,
    specialty: str | None = None, without_specialty: bool = False,
) -> tuple[str, str]:
    """Invade a planet of ``trait``, gain it, and reveal ``card_id`` from its deck."""
    tile_id, planet = _planet_tile(
        reg, trait, specialty=specialty, without_specialty=without_specialty,
    )
    position, _ = flow.plain_pair()
    flow.set_tile(position, tile_id)
    flow.set_deck("exploration_deck", [card_id], key=trait)
    flow.space(position, flow.me, {"carrier": 1, "infantry": 2})
    flow.activate(position)
    flow.decline_all()
    flow.to_step("INVASION")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": planet, "baseType": "infantry", "count": 2},
    ]})
    for _ in range(8):
        state_now = flow.state()
        # T-0929: gaining the planet opens the window; the explorer draws the card by hand.
        if state_now["exploration"] is not None or any(
            e["cardId"] == card_id for e in state_now["exploration_outcomes"]
        ):
            break
        flow.post("/tactical/invasion/next")
    view: Json = flow.client.get("/exploration").json()
    if view["active"] and view["current"] is None:
        assert any(q["planet"] == planet for q in view["queue"]), view
        flow.post("/exploration/draw", {"planet": planet})
        view = flow.client.get("/exploration").json()
    current = view["current"]
    if current is not None:
        assert current["planet"] == planet, view
        assert current["card"]["cardId"] == card_id, current
    else:
        assert any(
            e["cardId"] == card_id for e in flow.state()["exploration_outcomes"]
        ), flow.state()["exploration_outcomes"]
    return position, planet


def _resolve(flow: Flow, option: str, param: str | None = None) -> None:
    # T-0906: a card with nothing to choose has already resolved itself by the time the
    # scenario asks - then there is no current card left to resolve and nothing to post.
    view: Json = flow.client.get("/exploration").json()
    if not view["active"] or view["current"] is None:
        return
    body: Json = {"option": option}
    if param is not None:
        body["param"] = param
    flow.post("/exploration/resolve", body)


def _finish_exploration(flow: Flow) -> None:
    view: Json = flow.client.get("/exploration").json()
    if not view["active"]:
        return  # T-0906: the exploration finished itself (nothing left to decide)
    assert view["done"], view
    flow.post("/exploration/finish")


def _frontier_draw(flow: Flow, card_id: str, *, scar: bool = False) -> str:
    """Play Exploration Probe on a frontier token and reveal ``card_id``; returns its system.

    A card with nothing to choose has already resolved itself then (T-0906)."""
    position, destination = flow.plain_pair()
    if scar:
        flow.set_tile(destination, _SCAR_TILE)
    flow.space(position, flow.me, {"cruiser": 1})
    flow.edit(lambda s: s["systems"][destination].update(frontier_token=True))
    flow.set_deck("exploration_deck", [card_id], key="frontier")
    flow.player(lambda p: p["private"]["action_cards"].append("probe"))
    flow.post("/action-card/play", {
        "player_id": flow.me, "card_id": "probe", "actor_id": flow.me,
        "params": {"position": destination},
    })
    view: Json = flow.client.get("/exploration").json()
    current = view["current"]
    shown = (
        flow.state()["exploration_outcomes"][-1]["cardId"] if current is None
        else current["card"]["cardId"]
    )
    assert shown == card_id, view
    return destination


def _end_tactical(flow: Flow) -> None:
    """Close the exploration and the tactical action after an invasion."""
    _finish_exploration(flow)
    for _ in range(6):
        if flow.state()["invasion"] is None:
            break
        flow.post("/tactical/invasion/next")
    flow.post("/tactical/end")
    flow.decline_all()


def _assert_explore_fact(flow: Flow, card_id: str, deck: str) -> None:
    assert any(
        f["type"] == "explore_card" and f["value"] == card_id and f["detail"] == deck
        for f in _facts(flow)
    ), _facts(flow)


def _put_planet_attachments(flow: Flow, attachments: dict[str, list[str]]) -> None:
    """God-Mode: replace ``planet_attachments`` wholesale through ``PUT /state``."""
    data = flow.state()
    data["planet_attachments"] = attachments
    resp = flow.client.put("/state", json=data)
    assert resp.status_code == 200, resp.text


# ------------------------------------------------------------------- Entropic Field


def _entropic_field(flow: Flow) -> None:
    destination = _frontier_draw(flow, "ent")
    before = _me(flow)
    pools = (before["tactical_cc"], before["fleet_cc"], before["strategic_cc"], before["cc_reinf"])
    tg_before = int(before["trade_goods"])
    _resolve(flow, "take", "fleet")
    after = _me(flow)
    assert after["fleet_cc"] == pools[1] + 1 and after["cc_reinf"] == pools[3] - 1, after
    assert (after["tactical_cc"], after["strategic_cc"]) == (pools[0], pools[2])
    assert int(after["trade_goods"]) == tg_before + 2
    state = flow.state()
    assert state["systems"][destination]["frontier_token"] is False
    assert "ent" in state["decks"]["exploration_discard"]["frontier"]
    assert [e["fate"] for e in state["exploration_outcomes"]] == ["discarded"]
    _assert_explore_fact(flow, "ent", "frontier")
    assert any(
        f["type"] == "tg" and f["delta"] == 2 and f["player_id"] == flow.me for f in _facts(flow)
    ), _facts(flow)


def _entropic_field_empty_reinforcements(flow: Flow) -> None:
    flow.player(lambda p: p.update(cc_reinf=0))
    before = _me(flow)
    pools = (before["tactical_cc"], before["fleet_cc"], before["strategic_cc"], before["cc_reinf"])
    tg_before = int(before["trade_goods"])
    _frontier_draw(flow, "ent")  # no pool to choose: it resolves itself
    after = _me(flow)
    assert (
        after["tactical_cc"], after["fleet_cc"], after["strategic_cc"], after["cc_reinf"]
    ) == pools  # no token to gain...
    assert int(after["trade_goods"]) == tg_before + 2  # ...but the trade goods still land
    assert "ent" in flow.state()["decks"]["exploration_discard"]["frontier"]


@covers("explores:ent")
def test_entropic_field_gains_a_token_and_two_trade_goods(registry: StaticDataRegistry) -> None:
    """Entropic Field: +1 command token to a chosen pool, +2 TG, card discarded."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _entropic_field(flow)
    finally:
        flow.close()


@covers("explores:ent")
def test_entropic_field_without_reinforcements_still_gains_trade_goods(
    registry: StaticDataRegistry,
) -> None:
    """With an empty reinforcement pool the token is skipped; the 2 TG are still gained."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _entropic_field_empty_reinforcements(flow)
    finally:
        flow.close()


@covers("pax:explores:ent")
def test_pax_entropic_field_gains_a_token_and_two_trade_goods(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Entropic Field: same text - +1 command token to a chosen pool, +2 TG."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _entropic_field(flow)
    finally:
        flow.close()


@covers("pax:explores:ent")
def test_pax_entropic_field_without_reinforcements_still_gains_trade_goods(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Entropic Field with no reinforcement behind it still gives the 2 TG."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _entropic_field_empty_reinforcements(flow)
    finally:
        flow.close()


# ----------------------------------------------------------------------- Gamma Relay


def _gamma_relay(flow: Flow, *, scar: bool) -> None:
    destination = _frontier_draw(flow, "gamma", scar=scar)
    _resolve(flow, "place")
    state = flow.state()
    expected = [] if scar else ["GAMMA"]
    system = state["systems"][destination]
    assert system["wormhole_tokens"] == expected, system
    assert "gamma" in state["decks"]["purged"]  # purged in both cases, never discarded
    assert "gamma" not in state["decks"]["exploration_discard"].get("frontier", [])
    assert state["exploration_outcomes"][-1]["fate"] == "purged"
    _assert_explore_fact(flow, "gamma", "frontier")


@covers("explores:gamma")
@pytest.mark.parametrize("scar", [False, True], ids=["plain", "entropic_scar"])
def test_gamma_relay_places_token_and_purges(registry: StaticDataRegistry, scar: bool) -> None:
    """Gamma Relay: a gamma wormhole token in this system, the card purged. In an
    entropic scar the token is discarded instead, but the card is still purged
    (``R_entropic_scars`` notes/4.4)."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _gamma_relay(flow, scar=scar)
    finally:
        flow.close()


@covers("pax:explores:gamma")
@pytest.mark.parametrize("scar", [False, True], ids=["plain", "entropic_scar"])
def test_pax_gamma_relay_places_token_and_purges(
    pax_registry: StaticDataRegistry, scar: bool,
) -> None:
    """PAX Gamma Relay: same token-and-purge, and the scar exception."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _gamma_relay(flow, scar=scar)
    finally:
        flow.close()


# ------------------------------------------------------------------------- Lost Crew


def _lost_crew_scenario(flow: Flow, reg: StaticDataRegistry, card_id: str) -> None:
    """Lost Crew: exactly the top 2 action cards reach the hand, the card is discarded."""
    drawn = sorted(set(reg.catalog.all(ComponentCategory.ACTION_CARD)) - {"probe"})[:2]
    flow.set_deck("action_card_deck", drawn)
    hand_before = list(_me(flow)["private"]["action_cards"])
    _frontier_draw(flow, card_id)  # no choice on the card: it resolves itself
    state = flow.state()
    hand_after = list(state["players"][flow.me]["private"]["action_cards"])
    assert hand_after == [*hand_before, *drawn], (hand_before, hand_after, drawn)
    assert card_id in state["decks"]["exploration_discard"]["frontier"]
    _assert_explore_fact(flow, card_id, "frontier")


@covers("explores:lc1", "explores:lc2")
@pytest.mark.parametrize("card_id", ["lc1", "lc2"])
def test_lost_crew_draws_two_action_cards(
    registry: StaticDataRegistry, card_id: str,
) -> None:
    """Lost Crew (both copies): draw 2 action cards - exactly the deck top two."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _lost_crew_scenario(flow, registry, card_id)
    finally:
        flow.close()


@covers("pax:explores:lc1", "pax:explores:lc2")
@pytest.mark.parametrize("card_id", ["lc1", "lc2"])
def test_pax_lost_crew_draws_two_action_cards(
    pax_registry: StaticDataRegistry, card_id: str,
) -> None:
    """PAX Lost Crew (both copies): draw 2 action cards."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _lost_crew_scenario(flow, pax_registry, card_id)
    finally:
        flow.close()


# ------------------------------------------------------- Propulsion Research Facility


def _propulsion(flow: Flow, reg: StaticDataRegistry, *, with_specialty: bool) -> None:
    _, planet = _gain_control_and_draw(
        flow, reg, "industrial", "propulsion",
        specialty="propulsion" if with_specialty else None,
        without_specialty=not with_specialty,
    )
    base = reg.planets[planet]
    _resolve(flow, "attach")
    state = flow.state()
    assert state["planet_attachments"][planet] == ["propulsion"]
    game_state = GameState.model_validate(state)
    stats = planet_stats(game_state, reg, planet)
    assert stats is not None
    if with_specialty:
        # Already has a specialty: +1 resource / +1 influence instead, `propulsionstat` token.
        assert [a.id for a in attachment_defs(game_state, reg, planet)] == ["propulsionstat"]
        assert (stats.resources, stats.influence) == (base.resources + 1, base.influence + 1)
        assert stats.tech_specialties == tuple(s.lower() for s in (base.tech_specialties or []))
    else:
        # No specialty yet: the planet gains the blue specialty, values unchanged.
        assert [a.id for a in attachment_defs(game_state, reg, planet)] == ["propulsion"]
        assert (stats.resources, stats.influence) == (base.resources, base.influence)
        assert stats.tech_specialties == ("propulsion",)
    _assert_explore_fact(flow, "propulsion", "industrial")


@covers("explores:propulsion")
def test_propulsion_facility_grants_blue_specialty(registry: StaticDataRegistry) -> None:
    """On a planet without a specialty: blue specialty, values unchanged, token `propulsion`."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _propulsion(flow, registry, with_specialty=False)
    finally:
        flow.close()


@covers("explores:propulsion")
def test_propulsion_facility_with_specialty_adds_one_each(registry: StaticDataRegistry) -> None:
    """On a planet with a specialty: +1/+1 instead, token `propulsionstat`."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _propulsion(flow, registry, with_specialty=True)
    finally:
        flow.close()


@covers("pax:explores:propulsion")
def test_pax_propulsion_facility_grants_blue_specialty(pax_registry: StaticDataRegistry) -> None:
    """PAX Propulsion Research Facility without a specialty: blue specialty, values unchanged."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _propulsion(flow, pax_registry, with_specialty=False)
    finally:
        flow.close()


@covers("pax:explores:propulsion")
def test_pax_propulsion_facility_with_specialty_adds_one_each(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Propulsion Research Facility with a specialty: +1/+1, token `propulsionstat`."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _propulsion(flow, pax_registry, with_specialty=True)
    finally:
        flow.close()


# ------------------------------------------------------------------ Tomb of Emphidia


def _tomb(flow: Flow, reg: StaticDataRegistry) -> str:
    """Explore Tomb of Emphidia onto a planet I control; return the planet."""
    _, planet = _gain_control_and_draw(flow, reg, "cultural", "toe")
    base = reg.planets[planet]
    _resolve(flow, "attach")
    state = flow.state()
    assert state["planet_attachments"][planet] == ["toe"]
    stats = planet_stats(GameState.model_validate(state), reg, planet)
    assert stats is not None
    assert (stats.resources, stats.influence) == (base.resources, base.influence + 1)
    _assert_explore_fact(flow, "toe", "cultural")
    return planet


def _give_relic(flow: Flow, relic: str, pid: str | None = None) -> None:
    flow.player(lambda p: p["relics"].append(relic), pid)


@covers("explores:toe")
def test_tomb_of_emphidia_official_crown_offer_at_status_end(registry: StaticDataRegistry) -> None:
    """Attached: influence +1. The Crown holder controlling the planet gets the official
    offer at the END of the status phase (not at its start); accept -> +1 VP, Crown purged."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _tomb(flow, registry)
        _give_relic(flow, "emphidia")
        _end_tactical(flow)
        vp_before = int(_me(flow)["victory_points"])
        flow.to_status()
        assert not flow.has_offer("Crown of Emphidia", flow.me), flow.offers(flow.me)
        flow.finish_status()
        assert flow.has_offer("Crown of Emphidia", flow.me), flow.offers(flow.me)
        flow.accept("Crown of Emphidia", {})
        me = _me(flow)
        assert int(me["victory_points"]) == vp_before + 1
        assert "emphidia" not in me["relics"]
        assert "emphidia" in flow.state()["decks"]["purged"]
        assert any(
            f["type"] == "vp" and f["delta"] == 1 and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("explores:toe")
def test_tomb_of_emphidia_no_offer_when_holder_does_not_control_it(
    registry: StaticDataRegistry,
) -> None:
    """No official offer when the Crown holder does not control the Tomb planet."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        _tomb(flow, registry)
        _give_relic(flow, "emphidia", flow.other)
        _end_tactical(flow)
        flow.to_status()
        flow.finish_status()
        assert not flow.has_offer("Crown of Emphidia", flow.other), flow.offers(flow.other)
        assert not flow.has_offer("Crown of Emphidia", flow.me), flow.offers(flow.me)
    finally:
        flow.close()


@covers("pax:explores:toe")
def test_pax_tomb_of_emphidia_crown_offer_at_status_start(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Crown: the offer comes at the START of the status phase; accept -> +1 VP, purged."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _tomb(flow, pax_registry)
        _give_relic(flow, "emphidia")
        _end_tactical(flow)
        vp_before = int(_me(flow)["victory_points"])
        flow.to_status()
        assert flow.has_offer("Crown of Emphidia", flow.me), flow.offers(flow.me)
        flow.accept("Crown of Emphidia", {})
        me = _me(flow)
        assert int(me["victory_points"]) == vp_before + 1
        assert "emphidia" not in me["relics"]
        assert "emphidia" in flow.state()["decks"]["purged"]
        assert any(
            f["type"] == "vp" and f["delta"] == 1 and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:explores:toe")
def test_pax_tomb_of_emphidia_no_offer_when_holder_does_not_control_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """No PAX offer at the start of the status phase when the holder controls no Tomb planet."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        _tomb(flow, pax_registry)
        _give_relic(flow, "emphidia", flow.other)
        _end_tactical(flow)
        flow.to_status()
        assert not flow.has_offer("Crown of Emphidia", flow.other), flow.offers(flow.other)
    finally:
        flow.close()


# ------------------------------------------------------------ Abandoned Warehouses


@covers("explores:aw1", "explores:aw2", "explores:aw3", "explores:aw4")
@pytest.mark.parametrize("card_id", ["aw1", "aw2", "aw3", "aw4"])
def test_abandoned_warehouses_official_gain_capped_at_commodity_value(
    registry: StaticDataRegistry, card_id: str,
) -> None:
    """Official: gain 2 commodities, capped at the commodity value (all 4 copies)."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.player(lambda p: p.update(trade_goods=0, commodities=1, commodity_value=3))
        _gain_control_and_draw(flow, registry, "industrial", card_id)
        _resolve(flow, "gain")
        me = _me(flow)
        assert (me["commodities"], me["trade_goods"]) == (3, 0)
        assert card_id in flow.state()["decks"]["exploration_discard"]["industrial"]
        _assert_explore_fact(flow, card_id, "industrial")
    finally:
        flow.close()


@covers("explores:aw1")
def test_abandoned_warehouses_official_convert_up_to_two(registry: StaticDataRegistry) -> None:
    """Official other branch: convert up to 2 commodities to trade goods."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.player(lambda p: p.update(trade_goods=0, commodities=2, commodity_value=4))
        _gain_control_and_draw(flow, registry, "industrial", "aw1")
        view: Json = flow.client.get("/exploration").json()
        convert = next(o for o in view["current"]["options"] if o["id"] == "convert")
        assert convert["enabled"] and "2" in [p["id"] for p in convert["params"]], convert
        _resolve(flow, "convert", "2")
        me = _me(flow)
        assert (me["commodities"], me["trade_goods"]) == (0, 2)
    finally:
        flow.close()


@covers(
    "pax:explores:aw1", "pax:explores:aw2", "pax:explores:aw3", "pax:explores:aw4",
)
@pytest.mark.parametrize("card_id", ["aw1", "aw2", "aw3", "aw4"])
def test_pax_abandoned_warehouses_convert_first_then_industrial_gain(
    pax_registry: StaticDataRegistry, card_id: str,
) -> None:
    """PAX: +1 TG, may convert 1 commodity, THEN +1 commodity per industrial planet
    (all 4 copies). At the cap the converted slot is refilled by the later gain -
    industrial-first would end one commodity short."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        flow.player(lambda p: p.update(trade_goods=0, commodities=2, commodity_value=2))
        _gain_control_and_draw(flow, pax_registry, "industrial", card_id)
        _resolve(flow, "convert")
        me = _me(flow)
        assert (me["commodities"], me["trade_goods"]) == (2, 2), me
        assert card_id in flow.state()["decks"]["exploration_discard"]["industrial"]
        _assert_explore_fact(flow, card_id, "industrial")
    finally:
        flow.close()


@covers("pax:explores:aw1")
def test_pax_abandoned_warehouses_attachment_trait_counts(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX: an industrial trait from an attachment (Terraform on my home planet)
    counts for the per-industrial-planet commodity gain."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        flow.player(lambda p: p.update(trade_goods=0, commodities=2, commodity_value=4))
        _, _ = _gain_control_and_draw(flow, pax_registry, "industrial", "aw1")
        home_planet = flow.planets(flow.home)[0]
        _put_planet_attachments(flow, {home_planet: ["terraform"]})
        _resolve(flow, "convert")
        me = _me(flow)
        # Convert first: 2 -> 1 commodity, TG +2 total. Then saudor (industrial) +
        # home planet (industrial via Terraform) refill 2: ends at 3, not 2.
        assert (me["commodities"], me["trade_goods"]) == (3, 2), me
    finally:
        flow.close()


# --------------------------------------------------------------------- Freelancers


def _freelancers_produce(
    flow: Flow, reg: StaticDataRegistry, card_id: str, base_type: str,
    spend_tg: int, cost_delta: float,
) -> None:
    """Resolve "produce", build one unit in the explored system, check the payment."""
    position, planet = _gain_control_and_draw(flow, reg, "cultural", card_id)
    zone = planet if base_type == "infantry" else "space"
    tg_before = int(_me(flow)["trade_goods"])
    planet_units = flow.state()["systems"][position]["planet_units"]
    ground_before = (
        planet_units.get(planet, {}).get(flow.me, {}).get("infantry", 0)
        if base_type == "infantry" else 0
    )
    _resolve(flow, "produce")
    grant = flow.state()["production_grant"]
    assert grant is not None and grant["units"] == 1, grant
    assert grant["influence_as_resources"] is True, grant
    assert grant["cost_delta"] == cost_delta, grant
    flow.post("/tactical/produce", {
        "faction": _me(flow)["faction"],
        "orders": [{"baseType": base_type, "count": 1, "zone": zone}],
        "spend": {"planets": [], "tradeGoods": spend_tg},
    })
    state = flow.state()
    assert state["production_grant"] is None
    assert int(state["players"][flow.me]["trade_goods"]) == tg_before - spend_tg
    if base_type == "infantry":
        placed = state["systems"][position]["planet_units"][planet][flow.me]["infantry"]
        assert placed == ground_before + 1
    else:
        placed_space = state["systems"][position]["space_units"][flow.me].get(base_type, 0)
        assert placed_space == 1


@covers("explores:frln1", "explores:frln2", "explores:frln3")
@pytest.mark.parametrize("card_id", ["frln1", "frln2", "frln3"])
def test_freelancers_official_produces_one_unit(registry: StaticDataRegistry, card_id: str) -> None:
    """Official (all 3 copies): produce 1 unit in this system for its printed cost."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.player(lambda p: p.update(trade_goods=5))
        _freelancers_produce(flow, registry, card_id, "infantry", 1, 0.0)
        assert card_id in flow.state()["decks"]["exploration_discard"]["cultural"]
        _assert_explore_fact(flow, card_id, "cultural")
    finally:
        flow.close()


@covers("explores:frln1")
def test_freelancers_official_decline_produces_nothing(registry: StaticDataRegistry) -> None:
    """Official decline: no unit, no payment, the card is still discarded."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        flow.player(lambda p: p.update(trade_goods=5))
        position, planet = _gain_control_and_draw(flow, registry, "cultural", "frln1")
        before = flow.state()["systems"][position]["planet_units"].get(planet, {})
        _resolve(flow, "skip")
        state = flow.state()
        assert state["production_grant"] is None
        assert state["systems"][position]["planet_units"].get(planet, {}) == before
        assert int(state["players"][flow.me]["trade_goods"]) == 5
        assert "frln1" in state["decks"]["exploration_discard"]["cultural"]
    finally:
        flow.close()


@covers("pax:explores:frln1", "pax:explores:frln2", "pax:explores:frln3")
@pytest.mark.parametrize("card_id", ["frln1", "frln2", "frln3"])
def test_pax_freelancers_produces_one_unit_one_cheaper(
    pax_registry: StaticDataRegistry, card_id: str,
) -> None:
    """PAX (all 3 copies): a cruiser costs 2 printed, 1 after the -1 (pay exactly 1 TG)."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        flow.player(lambda p: p.update(trade_goods=5))
        _freelancers_produce(flow, pax_registry, card_id, "cruiser", 1, -1.0)
        assert flow.state()["production_grant"] is None
        assert card_id in flow.state()["decks"]["exploration_discard"]["cultural"]
        _assert_explore_fact(flow, card_id, "cultural")
    finally:
        flow.close()


@covers("pax:explores:frln1")
def test_pax_freelancers_infantry_cost_floors_at_zero(pax_registry: StaticDataRegistry) -> None:
    """PAX: infantry costs 1 printed, 0 after the -1 - the cost floors at 0, not -1."""
    flow = Flow(pax_registry, "sol", other="arborec", pax=True)
    try:
        flow.player(lambda p: p.update(trade_goods=5))
        _freelancers_produce(flow, pax_registry, "frln1", "infantry", 0, -1.0)
    finally:
        flow.close()
