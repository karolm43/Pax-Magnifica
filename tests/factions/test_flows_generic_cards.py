"""Thunder's Edge generic (Firmament plot) cards through the real API (T-0431).

The five plots (``assets/data/genericcards/firmament_plots.json``) are exercised in
both content sets, because the PAX Black Spectrum texts replace the official ones
(``black_spectrum_firmament_plots.json``): each set gets its own scenario asserting
that set's text, under the same ``@covers("genericcards:<id>")`` key. The plot is
placed on the rival in the Firmament play area and revealed by flipping to the
Obsidian (``puppetsoftheblade``), exactly as in ``test_flows_firmament.py``.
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


def _me(flow: Flow) -> Json:
    return flow.state()["players"][flow.me]  # type: ignore[no-any-return]


def _place_plot(flow: Flow, plot: str, *, revealed: bool) -> None:
    """A plot in the Firmament play area with the rival's control token."""

    def put(p: Json) -> None:
        p["private"]["plot_hand"] = [x for x in p["private"]["plot_hand"] if x != plot]
        p["private"]["plot_identities"] = {"1": plot}
        p["plots"] = [{
            "identifier": 1, "tokens": [flow.other],
            "plot": plot if revealed else None,
        }]

    flow.player(put)


def _flip(flow: Flow) -> None:
    """Reveal the placed plot by flipping to the Obsidian."""
    flow.use("ability", "puppetsoftheblade")
    assert _me(flow)["faction"] == "obsidian"


def _control_planet(flow: Flow, position: str, planet: str, owner: str) -> None:
    def setup(state: Json) -> None:
        state["systems"][position]["planet_owners"][planet] = owner
        player = state["players"][owner]
        if planet not in player["controlled_planets"]:
            player["controlled_planets"].append(planet)

    flow.edit(setup)


# ================================================================== official texts


@covers("genericcards:assail")
def test_official_assail_adds_one_to_rolls_against_the_puppet(
    registry: StaticDataRegistry,
) -> None:
    """+1 to each of my combat rolls against the puppeted player."""
    flow = Flow(registry, "firmament", other="letnev")
    try:
        _place_plot(flow, "assail", revealed=False)
        _flip(flow)
        assert any(
            f["type"] == "plot_revealed" and f["value"] == "assail" for f in _facts(flow)
        )
        # The flip was this turn's action; the combat is the next thing I do.
        flow.player(lambda p: p.update(took_action_this_turn=False, actions_this_turn=0))
        flow.space_combat({"carrier": 2}, {"carrier": 1})

        def boosted() -> bool:
            return any(
                roll.get("modifier") == 1
                for entry in flow.battle().get("log") or []
                for rolls in (entry.get("rolls") or {}).values()
                for roll in rolls
            )

        flow.fight(stop=boosted)
        assert boosted(), flow.battle().get("log")
        # T-0448: the +1 reaches the feed once per roll group (my 2 carriers = 1 group).
        assail_facts = [
            f for f in _facts(flow)
            if f["type"] == "ability_used" and f["value"] == "genericcards:assail"
            and f["player_id"] == flow.me
        ]
        # Exactly one fact: ``fight`` stopped at the first boosted round, whose single
        # carrier group is the only roll group against the puppeted player so far.
        assert len(assail_facts) == 1, assail_facts
        assert all(
            (f["detail"] or "").startswith("+1 to ") and "combat" in (f["detail"] or "")
            for f in assail_facts
        ), assail_facts
    finally:
        flow.close()


@covers("genericcards:enervate")
def test_official_enervate_gives_a_free_secondary(registry: StaticDataRegistry) -> None:
    """When the puppet plays Trade, I follow its secondary without spending a token."""
    flow = Flow(registry, "firmament", other="letnev")
    try:
        _place_plot(flow, "enervate", revealed=False)
        _flip(flow)
        flow.player(lambda p: p.update(strategy_cards=[5]), flow.other)
        flow.player(lambda p: p.update(commodities=0, strategic_cc=2))
        flow.edit(active=flow.other)
        flow.post("/strategy/play", {"player_id": flow.other, "initiative": 5})
        flow.post("/strategy/primary-step", {
            "player_id": flow.other, "payload": {"players": []},
        })
        window = flow.state()["pending_window"]
        assert window["window_type"] == "STRATEGY_SECONDARY"
        context = window["context"]
        assert flow.me in context["no_cost"].split(",")
        assert "genericcards:enervate" in context["no_cost_why"]
        flow.post("/strategy/secondary", {"player_id": flow.me, "execute": True})
        player = _me(flow)
        assert player["strategic_cc"] == 2  # no token spent
        assert player["commodities"] == player["commodity_value"]  # Trade secondary paid out
        assert any(
            f["type"] == "commodities" and f["player_id"] == flow.me and f["delta"] > 0
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("genericcards:siphon")
def test_official_siphon_copies_the_puppets_commodity_gain(
    registry: StaticDataRegistry,
) -> None:
    """When the puppeted player gains commodities, I gain equal trade goods."""
    flow = Flow(registry, "firmament", other="letnev")
    try:
        _place_plot(flow, "siphon", revealed=False)
        _flip(flow)
        flow.player(
            lambda p: p.update(commodity_value=3, commodities=0, strategy_cards=[5]),
            flow.other,
        )
        flow.player(lambda p: p.update(trade_goods=1))
        flow.edit(active=flow.other)
        flow.post("/strategy/play", {"player_id": flow.other, "initiative": 5})
        flow.post("/strategy/primary-step", {
            "player_id": flow.other, "payload": {"players": [flow.me]},
        })
        # Everybody passes the secondary window the primary opened.
        for _ in range(4):
            window = flow.state().get("pending_window") or {}
            if window.get("window_type") != "STRATEGY_SECONDARY":
                break
            responder = window["queue"][window["cursor"]]
            flow.post("/strategy/secondary", {"player_id": responder, "execute": False})
        assert flow.state()["players"][flow.other]["commodities"] == 3
        assert _me(flow)["trade_goods"] == 1 + 3
        assert any(
            f["type"] == "tg" and f["delta"] == 3 and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("genericcards:extract")
def test_official_extract_gains_a_puppet_technology_on_reveal(
    registry: StaticDataRegistry,
) -> None:
    """When revealed, gain 1 non-faction technology owned by the puppeted player."""
    flow = Flow(registry, "firmament", other="letnev")
    try:
        _place_plot(flow, "extract", revealed=False)
        flow.player(lambda p: p["technologies"].append("ps"), flow.other)
        _flip(flow)
        assert flow.has_offer("Extract", flow.me), flow.offers(flow.me)
        flow.accept("Extract", {"technology": "ps"})
        assert "ps" in _me(flow)["technologies"]
        assert any(
            f["type"] == "tech" and f["value"] == "ps" and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("genericcards:seethe")
def test_official_seethe_destroys_a_puppet_planet_on_reveal(
    registry: StaticDataRegistry,
) -> None:
    """When revealed, destroy all units on a non-home planet of the puppet."""
    flow = Flow(registry, "firmament", other="letnev")
    try:
        _place_plot(flow, "seethe", revealed=False)
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")
        planet = flow.planets(position)[0]
        _control_planet(flow, position, planet, flow.other)
        flow.ground(position, planet, flow.other, {"infantry": 3, "pds": 1})
        _flip(flow)
        assert flow.has_offer("Seethe", flow.me), flow.offers(flow.me)
        flow.accept("Seethe", {"planet": planet})
        system = flow.state()["systems"][position]
        assert not any(
            system["planet_units"].get(planet, {}).get(flow.other, {}).values()
        )
        assert any(
            f["type"] == "units" and f["delta"] == -3 and f["value"] == "infantry"
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


# ================================================================== PAX texts


@covers("pax:genericcards:assail")
def test_pax_assail_destroys_half_the_named_ship_type(pax_registry: StaticDataRegistry) -> None:
    """PAX reveal: the puppet destroys half (rounded up) of one named ship type."""
    flow = Flow(pax_registry, "firmament", other="letnev", pax=True)
    try:
        _place_plot(flow, "assail", revealed=True)
        position = flow.neighbor_of(flow.home)
        flow.space(position, flow.other, {"destroyer": 2, "cruiser": 1})
        _flip(flow)
        assert flow.has_offer("Assail", flow.me), flow.offers(flow.me)
        flow.accept("Assail", {"ship_type": "destroyer"})
        pick = flow.offer("Assail: ships to destroy", pid=flow.other)
        options = [o["value"] for o in pick["inputs"][0]["options"]]
        need = -(-len(options) // 2)  # half of all her destroyers on the board, up
        at_position = [v for v in options if v.startswith(f"{position}|")]
        chosen = at_position[:need]
        assert len(chosen) == need
        flow.accept(
            "Assail: ships to destroy", {"ships": chosen}, pid=flow.other,
        )
        units = flow.state()["systems"][position]["space_units"][flow.other]
        assert units.get("destroyer", 0) == 2 - len(chosen)
        assert any(
            f["type"] == "units" and f["value"] == "destroyer"
            and f["delta"] == -len(chosen) and f["player_id"] == flow.other
            for f in _facts(flow)
        ), _facts(flow)
        assert units.get("cruiser", 0) == 1
    finally:
        flow.close()


@covers("pax:genericcards:enervate")
def test_pax_enervate_borrows_one_strategic_action_on_reveal(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX reveal: perform a strategic action with the puppet's readied card."""
    flow = Flow(pax_registry, "firmament", other="letnev", pax=True)
    try:
        _place_plot(flow, "enervate", revealed=True)
        flow.player(
            lambda p: p.update(strategy_cards=[8], exhausted_strategy_cards=[]),
            flow.other,
        )
        _flip(flow)
        assert flow.has_offer("Enervate", flow.me), flow.offers(flow.me)
        offer = flow.offer("Enervate", flow.me)
        assert [o["value"] for o in offer["inputs"][0]["options"]] == [8]
        flow.accept("Enervate", {"initiative": 8})
        state = flow.state()
        assert any(
            f["type"] == "ability_used" and f["value"] == "genericcards:enervate"
            for f in _facts(flow)
        ), _facts(flow)
        assert state["pending_strategy"]["initiative"] == 8
        assert state["players"][flow.other]["exhausted_strategy_cards"] == [8]
    finally:
        flow.close()


@covers("pax:genericcards:siphon")
def test_pax_siphon_takes_a_relic_on_reveal(pax_registry: StaticDataRegistry) -> None:
    """PAX reveal: take 1 of the puppeted player's relics."""
    flow = Flow(pax_registry, "firmament", other="letnev", pax=True)
    try:
        _place_plot(flow, "siphon", revealed=True)
        flow.player(lambda p: p.update(relics=["quantumcore"]), flow.other)
        _flip(flow)
        assert flow.has_offer("Siphon", flow.me), flow.offers(flow.me)
        flow.accept("Siphon", {"relic": "quantumcore"})
        state = flow.state()
        assert "quantumcore" in state["players"][flow.me]["relics"]
        assert "quantumcore" not in state["players"][flow.other]["relics"]
        assert any(
            f["type"] == "relic" and f["value"] == "quantumcore"
            and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:genericcards:extract")
def test_pax_extract_returns_then_gains_the_named_technology(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX reveal: puppet returns a technology to its deck; I gain it if able."""
    flow = Flow(pax_registry, "firmament", other="letnev", pax=True)
    try:
        _place_plot(flow, "extract", revealed=False)
        flow.player(lambda p: p["technologies"].append("ps"), flow.other)
        _flip(flow)
        assert flow.has_offer("Extract", flow.me), flow.offers(flow.me)
        flow.accept("Extract", {"technology": "ps"})
        state = flow.state()
        assert "ps" in state["players"][flow.me]["technologies"]
        assert "ps" not in state["players"][flow.other]["technologies"]
        assert any(
            f["type"] == "tech" and f["value"] == "ps" and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:genericcards:seethe")
def test_pax_seethe_captures_a_puppet_planet_on_reveal(pax_registry: StaticDataRegistry) -> None:
    """PAX reveal: capture each (capturable) unit on a non-home puppet planet."""
    flow = Flow(pax_registry, "firmament", other="letnev", pax=True)
    try:
        _place_plot(flow, "seethe", revealed=False)
        position, _ = flow.plain_pair()
        flow.set_tile(position, "19")
        planet = flow.planets(position)[0]
        _control_planet(flow, position, planet, flow.other)
        flow.ground(position, planet, flow.other, {"infantry": 2, "mech": 1})
        _flip(flow)
        assert flow.has_offer("Seethe", flow.me), flow.offers(flow.me)
        flow.accept("Seethe", {"planet": planet})
        state = flow.state()
        captured = state["players"][flow.me].get("captured_units") or {}
        # Mechs are captured as units; infantry are captured as tokens.
        assert any(
            f["type"] == "ability_used" and f["value"] == "genericcards:seethe"
            and f["lost"] and f["lost"].get("mech") == 1
            for f in _facts(flow)
        ), _facts(flow)
        assert captured.get(flow.other, {}).get("mech", 0) == 1, captured
        assert not any(
            state["systems"][position]["planet_units"].get(planet, {})
            .get(flow.other, {}).values()
        )
    finally:
        flow.close()
