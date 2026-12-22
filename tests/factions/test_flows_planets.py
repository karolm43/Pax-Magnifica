"""Legendary planet offers through the real API (T-0361).

One scenario per Flight Academy planet whose ability is a player offer: Illusion and
Phantasm ("You may exhaust this card at the end of your turn to place up to 2 fighters
from your reinforcements in any system that contains 1 or more of your ships",
``assets/planets``; RULES.md 60). The planet token is handed to ``me`` by God-Mode (the
same ``controlled_planets`` + ``planet_owners`` state a frontier token would leave), my
carrier sits in a plain system, and ending the turn must pop the offer through
``/offers``; accepting it exhausts the legendary ability card and places the fighters.
"""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json, covers


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _fighter_activity_facts(flow: Flow) -> list[Json]:
    entries = flow.client.get("/history/activity").json()["entries"]
    return [
        fact
        for entry in entries
        for fact in entry["activity"]["facts"]
        if fact["type"] == "units" and fact["value"] == "fighter" and fact["delta"] == 2
    ]


def _flight_academy_flow(registry: StaticDataRegistry, planet_id: str) -> None:
    """End the turn controlling ``planet_id``: the offer pops up, fighters land, card exhausts."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        fleet_position, _ = flow.plain_pair()

        def setup(state: Json) -> None:
            player = state["players"][flow.me]
            if planet_id not in player["controlled_planets"]:
                player["controlled_planets"].append(planet_id)
            player["exhausted_legendaries"] = [
                held for held in player.get("exhausted_legendaries", []) if held != planet_id
            ]
            system = state["systems"][fleet_position]
            system["planet_owners"][planet_id] = flow.me
            if "added_planets" in system and planet_id not in system["added_planets"]:
                system["added_planets"].append(planet_id)
            system["space_units"] = {flow.me: {"carrier": 1}}

        flow.edit(setup)
        assert _fighter_activity_facts(flow) == []

        flow.activate(fleet_position)
        flow.decline_all()
        flow.end_turn()

        assert flow.has_offer("Flight Academy", flow.me)
        offer = flow.offer("Flight Academy", flow.me)
        assert offer["source"] == f"planets:{planet_id}", offer
        assert offer["player_id"] == flow.me
        inputs = {item["key"]: item for item in offer["inputs"]}
        assert list(inputs) == ["position", "count"]
        assert fleet_position in {
            option["value"] for option in inputs["position"]["options"]
        }
        assert inputs["count"]["max"] == 2

        flow.accept("Flight Academy", {"position": fleet_position, "count": 2})

        state = flow.state()
        assert state["systems"][fleet_position]["space_units"][flow.me] == {
            "carrier": 1,
            "fighter": 2,
        }
        assert planet_id in state["players"][flow.me]["exhausted_legendaries"]
        facts = _fighter_activity_facts(flow)
        assert facts and all(fact["player_id"] == flow.me for fact in facts)
    finally:
        flow.close()


@covers("planets:illusion")
def test_illusion_flight_academy_places_fighters_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Illusion: exhaust at end of turn to place 2 fighters with my fleet."""
    _flight_academy_flow(registry, "illusion")


@covers("planets:phantasm")
def test_phantasm_flight_academy_places_fighters_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Phantasm: exhaust at end of turn to place 2 fighters with my fleet."""
    _flight_academy_flow(registry, "phantasm")


@covers("planets:mirage")
def test_mirage_flight_academy_places_fighters_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Mirage: exhaust at end of turn to place 2 fighters with my fleet."""
    _flight_academy_flow(registry, "mirage")


# ------------------------------------------------------------------ T-0431 helpers


def _facts(flow: Flow) -> list[Json]:
    feed = flow.client.get("/history/activity").json()
    return [f for e in feed["entries"] for f in e["activity"]["facts"]]


def _give_planet(flow: Flow, planet_id: str, position: str) -> None:
    """Hand ``planet_id`` to ``me`` (controlled + owner of its token) in ``position``."""

    def setup(state: Json) -> None:
        player = state["players"][flow.me]
        if planet_id not in player["controlled_planets"]:
            player["controlled_planets"].append(planet_id)
        player["exhausted_legendaries"] = [
            held for held in player.get("exhausted_legendaries", []) if held != planet_id
        ]
        system = state["systems"][position]
        system["planet_owners"][planet_id] = flow.me
        if planet_id not in system.get("added_planets", []):
            system.setdefault("added_planets", []).append(planet_id)

    flow.edit(setup)


def _pass_without_ending(flow: Flow) -> None:
    """Pass (the strategy card reads as played): the ``when you pass`` offers pop up."""
    flow.player(lambda p: p.update(exhausted_strategy_cards=list(p["strategy_cards"])))
    flow.post("/turn/pass", {"player_id": flow.me})


def _end_turn_with_activate(flow: Flow, position: str) -> None:
    flow.activate(position)
    flow.decline_all()
    flow.end_turn()


# ------------------------------------------------------------------ Exterrix Headquarters


def _mallice_flow(registry: StaticDataRegistry, planet_id: str, mode: str) -> None:
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, planet_id, position)
        flow.player(lambda p: p.update(commodities=3, trade_goods=0))
        _end_turn_with_activate(flow, position)
        assert flow.has_offer("Exterrix Headquarters", flow.me), flow.offers(flow.me)
        offer = flow.offer("Exterrix Headquarters", flow.me)
        assert offer["source"] == f"planets:{planet_id}", offer
        flow.accept("Exterrix Headquarters", {"mode": mode})
        player = flow.state()["players"][flow.me]
        assert planet_id in player["exhausted_legendaries"]
        if mode == "convert":
            assert (player["commodities"], player["trade_goods"]) == (0, 3)
            assert any(
                f["type"] == "commodities" and f["delta"] == -3 and f["player_id"] == flow.me
                for f in _facts(flow)
            )
        else:
            assert player["trade_goods"] == 2
            assert any(
                f["type"] == "tg" and f["delta"] == 2 and f["player_id"] == flow.me
                for f in _facts(flow)
            )
    finally:
        flow.close()


@covers("planets:mallice")
def test_end_of_turn_window_opens_and_hands_over_over_http(
    registry: StaticDataRegistry,
) -> None:
    """T-0863 attempt 2 (HTTP scenario): the pass AUTO-OPENS the held window in the settle
    (no End Turn click - still my turn, offer waiting); declining it hands the turn to the
    other player by itself."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, "mallice", position)
        flow.player(
            lambda p: p.__setitem__(
                "exhausted_strategy_cards", list(p["strategy_cards"])
            ),
            flow.me,
        )
        flow.post("/turn/pass", {"player_id": flow.me})
        state = flow.state()
        assert state["active_player_id"] == flow.me  # held: not handed over yet
        window = state.get("turn_end_window") or {}
        assert window.get("held") is True and window.get("ended_player") == flow.me
        assert flow.has_offer("Exterrix Headquarters", flow.me), flow.offers(flow.me)
        flow.decline_all()
        assert flow.state()["active_player_id"] == flow.other  # auto hand-over on close
    finally:
        flow.close()


@covers("planets:mallice")
def test_mallice_exterrix_converts_commodities_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Mallice (Exterrix Headquarters): convert all commodities to trade goods at turn end."""
    _mallice_flow(registry, "mallice", "convert")


@covers("planets:lockedmallice")
def test_locked_mallice_exterrix_gains_trade_goods_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Locked Mallice (Exterrix Headquarters): gain 2 trade goods at end of turn."""
    _mallice_flow(registry, "lockedmallice", "trade_goods")


# ------------------------------------------------------------------ when you pass


def _hyperion_flow(registry: StaticDataRegistry, planet_id: str) -> None:
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, planet_id, position)
        flow.player(lambda p: p.update(cc_reinf=4))
        before = flow.state()["players"][flow.me]
        _pass_without_ending(flow)
        assert flow.has_offer("Hyperion", flow.me), flow.offers(flow.me)
        offer = flow.offer("Hyperion", flow.me)
        assert offer["source"] == f"planets:{planet_id}", offer
        flow.accept("Hyperion", {"pool": "fleet"})
        player = flow.state()["players"][flow.me]
        assert planet_id in player["exhausted_legendaries"]
        assert player["fleet_cc"] == before["fleet_cc"] + 1
        assert player["cc_reinf"] == before["cc_reinf"] - 1
        assert len(player["private"]["action_cards"]) == len(
            before["private"]["action_cards"]
        ) + 1
        assert any(
            f["type"] == "cc" and f["value"] == "fleet_cc" and f["delta"] == 1
            for f in _facts(flow)
        )
        assert any(
            f["type"] == "hand" and f["value"] == "action_cards" and f["delta"] == 1
            for f in _facts(flow)
        )
    finally:
        flow.close()


@covers("planets:ordinian")
def test_ordinian_hyperion_draws_and_tokens_when_passing(
    registry: StaticDataRegistry,
) -> None:
    """Ordinian (Hyperion VI): exhaust when you pass to draw a card and gain a token."""
    _hyperion_flow(registry, "ordinian")


@covers("planets:ordinianc4")
def test_ordinian_rex_hyperion_draws_and_tokens_when_passing(
    registry: StaticDataRegistry,
) -> None:
    """Ordinian Rex (Barren Husk): exhaust when you pass to draw a card and gain a token."""
    _hyperion_flow(registry, "ordinianc4")


@covers("planets:industrex")
def test_industrex_aeurex_mechanica_places_upgraded_ship_when_passing(
    registry: StaticDataRegistry,
) -> None:
    """Industrex (Aeurex Mechanica): place a ship matching an owned upgrade when you pass."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, "industrex", position)
        flow.player(lambda p: p.update(technologies=[*p["technologies"], "cv2"]))
        flow.space(position, flow.me, {"carrier": 1})
        _pass_without_ending(flow)
        assert flow.has_offer("Aeurex Mechanica", flow.me), flow.offers(flow.me)
        offer = flow.offer("Aeurex Mechanica", flow.me)
        assert offer["source"] == "planets:industrex", offer
        flow.accept(
            "Aeurex Mechanica", {"ship": "carrier", "position": position}
        )
        state = flow.state()
        assert state["systems"][position]["space_units"][flow.me] == {"carrier": 2}
        assert "industrex" in state["players"][flow.me]["exhausted_legendaries"]
        assert any(
            f["type"] == "units" and f["value"] == "carrier" and f["delta"] == 1
            for f in _facts(flow)
        )
    finally:
        flow.close()


# ------------------------------------------------------------------ Tempesta


@covers("planets:tempesta")
def test_tempesta_ionian_refinery_lets_a_destroyer_move_two_systems(
    registry: StaticDataRegistry,
) -> None:
    """Tempesta: exhaust after activating to move 1 ship +1 this tactical action."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        source, middle = flow.plain_pair()
        grid = flow.grid()
        homes = {
            str(p["home_position"]) for p in flow.state()["players"].values()
        }
        far = next(
            p
            for p in sorted(grid.neighbors(middle))
            if p != source and p in flow.state()["systems"] and p not in homes
            and not grid.anomalies_at(p)
        )
        _give_planet(flow, "tempesta", source)
        flow.space(source, flow.me, {"destroyer": 1})
        flow.activate(far)  # movement ends at the activated system
        assert flow.has_offer("Ionian Fuel Refinery", flow.me), flow.offers(flow.me)
        offer = flow.offer("Ionian Fuel Refinery", flow.me)
        assert offer["source"] == "planets:tempesta", offer
        flow.accept("Ionian Fuel Refinery", {})
        state = flow.state()
        assert "tempesta" in state["players"][flow.me]["exhausted_legendaries"]
        assert any(e["key"] == "planets:tempesta" for e in state["active_effects"])
        # A destroyer (move 1) reaches two systems away only with the +1 boost.
        flow.post("/tactical/move", {
            "faction": flow.state()["players"][flow.me]["faction"],
            "fromPosition": source,
            "ships": [{"baseType": "destroyer", "count": 1}],
            "cargo": [], "route": [source, middle, far], "tempesta": True,
        })
        after = flow.state()
        assert after["systems"][far]["space_units"].get(flow.me) == {"destroyer": 1}
        assert any(
            f["type"] == "units" and f["value"] == "destroyer" and f["player_id"] == flow.me
            for f in _facts(flow)
        )
    finally:
        flow.close()


# ------------------------------------------------------------------ Custodia Vigilia


@covers("planets:custodiavigilia")
def test_custodia_vigilia_favour_tokens_when_rival_scores_imperial_vp(
    registry: StaticDataRegistry,
) -> None:
    """Custodian's Favour: another player's Imperial VP gives the holder 2 command tokens,
    resolved BEFORE the secondary window (custodia-vigilia/8), so the token gained into the
    strategy pool pays for following Imperial's secondary in the same strategic action."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, mecatol = flow.plain_pair()

        def give_holder(state: Json) -> None:
            holder = state["players"][flow.other]
            holder["controlled_planets"].append("custodiavigilia")
            holder["exhausted_legendaries"] = [
                held for held in holder.get("exhausted_legendaries", [])
                if held != "custodiavigilia"
            ]
            # No strategy-pool token: the Favour's strategic token is the one that pays below.
            holder.update(tactical_cc=3, strategic_cc=0, cc_reinf=4)
            system = state["systems"][position]
            system["planet_owners"]["custodiavigilia"] = flow.other
            system.setdefault("added_planets", []).append("custodiavigilia")

        flow.edit(give_holder)
        flow.set_tile(mecatol, "18")  # Mecatol Rex's tile (the start map may lack it)

        def setup(state: Json) -> None:
            state["systems"][mecatol]["planet_owners"]["mr"] = flow.me
            mine = state["players"][flow.me]
            if "mr" not in mine["controlled_planets"]:
                mine["controlled_planets"].append("mr")
            mine["strategy_cards"] = [8]
            mine["exhausted_strategy_cards"] = []

        flow.edit(setup)
        my_vp = flow.state()["players"][flow.me]["victory_points"]
        flow.post("/strategy/play", {"player_id": flow.me, "initiative": 8})
        flow.post("/strategy/primary-step", {
            "player_id": flow.me, "payload": {"objective": None},
        })
        assert flow.state()["players"][flow.me]["victory_points"] == my_vp + 1
        assert flow.has_offer("Custodian's Favour", flow.other), flow.offers(flow.other)
        offer = flow.offer("Custodian's Favour", flow.other)
        assert offer["source"] == "planets:custodiavigilia", offer
        # The Favour's REACTION window is open BEFORE the secondary window (ruling /8):
        # the secondary waits suspended until the offer is resolved.
        before = flow.state()
        assert before["pending_window"]["window_type"] == "REACTION", before["pending_window"]
        assert before["suspended_window"]["window_type"] == "STRATEGY_SECONDARY", (
            before["suspended_window"]
        )
        flow.accept("Custodian's Favour", {"pools": ["tactical", "strategic"]},
                    pid=flow.other)
        player = flow.state()["players"][flow.other]
        assert (player["tactical_cc"], player["strategic_cc"]) == (4, 1)
        assert player["cc_reinf"] == 2
        assert any(
            f["type"] == "cc" and f["value"] == "tactical_cc" and f["delta"] == 1
            and f["player_id"] == flow.other
            for f in _facts(flow)
        )
        # Resolving the offer opened the secondary window (ruling /8): the holder follows
        # Imperial, paying the strategy-pool token the Favour just granted.
        assert flow.state()["pending_window"]["window_type"] == "STRATEGY_SECONDARY"
        secrets_before = len(player["private"]["secret_objectives"])
        flow.post("/strategy/secondary", {"player_id": flow.other, "execute": True})
        player = flow.state()["players"][flow.other]
        assert player["strategic_cc"] == 0
        assert len(player["private"]["secret_objectives"]) == secrets_before + 1
        assert flow.state()["pending_window"] is None
    finally:
        flow.close()


# ------------------------------------------------------------------ Avernus (ACTION)


@covers("planets:avernus")
def test_avernus_nucleus_star_forge_without_a_token(registry: StaticDataRegistry) -> None:
    """The Nucleus: ACTION Star Forge places a destroyer with my war sun, no token spent."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, "avernus", position)
        flow.space(position, flow.me, {"warsun": 1})
        form = flow.client.get(
            "/planet-ability/avernus/form", params={"player_id": flow.me}
        ).json()
        assert form["kind"] == "action" and form["implemented"], form
        assert {i["key"] for i in form["inputs"]} == {"position", "unit"}
        before_cc = flow.state()["players"][flow.me]["cc_reinf"]
        before_strategic = flow.state()["players"][flow.me]["strategic_cc"]
        flow.post("/tactical/component-action", {
            "player_id": flow.me, "component_id": "planet:avernus",
            "params": {"position": position, "unit": "destroyer"},
        })
        state = flow.state()
        assert state["systems"][position]["space_units"][flow.me] == {
            "warsun": 1, "destroyer": 1,
        }
        assert "avernus" in state["players"][flow.me]["exhausted_legendaries"]
        # The Nucleus is the turn's action and spends no command token for Star Forge:
        # Star Forge's token would come from the strategy pool, which stays untouched.
        assert state["players"][flow.me]["cc_reinf"] == before_cc
        assert state["players"][flow.me]["strategic_cc"] == before_strategic
        assert any(
            f["type"] == "units" and f["value"] == "destroyer" and f["delta"] == 1
            for f in _facts(flow)
        )
    finally:
        flow.close()


# ------------------------------------------------------------------ Styx (automatic VP)


def _invade_planet(flow: Flow, *, attacker: str, planet: str, position: str,
                   mine: dict[str, int], theirs: dict[str, int]) -> None:
    """Land ``mine`` (attacker's ground forces in space) on ``planet`` and fight it out."""
    flow.ground(position, planet, flow.other if attacker == flow.me else flow.me, theirs)
    # No defender ships in space: the landing must not become a space combat.
    flow.edit(lambda s: s["systems"][position]["space_units"]
              .pop(flow.other if attacker == flow.me else flow.me, None))
    carriers = 3 + sum(mine.values()) // 4 + 1  # transport capacity for the landing force
    flow.player(lambda p: p.update(fleet_cc=16), pid=attacker)
    flow.space(position, attacker, {"carrier": carriers, **mine})
    flow.edit(active=attacker)
    flow.activate(position)
    # Decline stray offers and pass any Space Cannon window the activation opened.
    flow.decline_all()
    for _ in range(4):
        window = flow.state().get("pending_window") or {}
        if window.get("window_type") != "SPACE_CANNON":
            break
        queued = window["queue"][window["cursor"]]
        flow.post(
            "/tactical/space-cannon/pass",
            {"faction": flow.state()["players"][queued]["faction"]},
        )
    for _ in range(10):
        if flow.state()["tactical_step"] == "INVASION":
            break
        window = flow.state().get("pending_window") or {}
        if window.get("window_type") == "SPACE_CANNON":
            queued = window["queue"][window["cursor"]]
            flow.post(
                "/tactical/space-cannon/pass",
                {"faction": flow.state()["players"][queued]["faction"]},
            )
            continue
        flow.post("/tactical/step/next")
    if flow.state()["invasion"] is None:
        flow.post("/tactical/invasion/begin")
    while flow.state()["invasion"]["phase"] != "COMMIT":
        flow.post("/tactical/invasion/next")
    flow.post("/tactical/invasion/commit", {"commits": [
        {"planet": planet, "baseType": bt, "count": n} for bt, n in mine.items()
    ]})
    for _ in range(4):
        if flow.state()["invasion"]["phase"] == "GROUND_COMBAT":
            break
        flow.post("/tactical/invasion/next")
    flow.post("/tactical/battle/start", {"planet": planet})
    _fight(flow)
    # The win is only banked when the battle closes and the invasion resolves.
    if flow.battle().get("active"):
        flow.post("/tactical/battle/close", {})
    for _ in range(6):
        invasion = flow.state().get("invasion")
        if invasion is None or invasion["phase"] != "GROUND_COMBAT":
            break
        flow.post("/tactical/invasion/next")


def _fight(flow: Flow, rounds: int = 12) -> None:
    """Like ``Flow.fight`` but declines only the current window responder's offers.

    The harness's ``decline_all`` refuses queued offers whose window turn belongs to
    the other player (422), which the second Styx retaking hits.
    """
    for _ in range(rounds * 4):
        if flow.resolve_fleet_pool():
            continue
        view = flow.battle()
        step = view.get("step")
        if not view.get("active") or step in (None, "DONE"):
            return
        if step == "AFB":
            flow.post("/tactical/battle/afb")
        elif step == "ROLL":
            flow.post("/tactical/battle/roll")
        elif step == "ASSIGN":
            flow.assign_auto()
        elif step == "TRIGGERS":
            window = flow.state().get("pending_window") or {}
            queue = window.get("queue") or []
            cursor = int(window.get("cursor") or 0)
            current = queue[cursor] if cursor < len(queue) else None
            for pid in (flow.me, flow.other):
                if current is not None and pid != current:
                    continue
                for offer in flow.offers(pid):
                    if not offer["mandatory"]:
                        flow.post("/offers/decline",
                                  {"actor_id": pid, "offer_id": offer["id"]})
        elif step == "ANNOUNCE":
            flow.post("/tactical/battle/announce-retreat",
                      {"faction": flow.me, "announce": False}, ok=False)
            flow.post("/tactical/battle/announce-retreat",
                      {"faction": flow.other, "announce": False}, ok=False)
        else:
            raise AssertionError(f"Unexpected combat step {step}")
    raise AssertionError("Combat did not finish.")


# ------------------------------------------------------------------ DS legendaries (PAX, T-0551)


@covers("pax:planets:silence")
def test_silence_imperial_salvage_yard_places_a_cruiser_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Silence (Imperial Salvage Yard): exhaust at end of turn to place 1 cruiser (from
    reinforcements) in a system with my ships (``assets/planets/silence.json``; R60 60.7)."""
    flow = Flow(registry, "sol", other="letnev", pax=True)
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, "silence", position)
        flow.space(position, flow.me, {"carrier": 1})
        _end_turn_with_activate(flow, position)
        assert flow.has_offer("Imperial Salvage Yard", flow.me), flow.offers(flow.me)
        offer = flow.offer("Imperial Salvage Yard", flow.me)
        assert offer["source"] == "planets:silence", offer
        flow.accept("Imperial Salvage Yard", {"position": position})
        state = flow.state()
        assert state["systems"][position]["space_units"][flow.me] == {
            "carrier": 1,
            "cruiser": 1,
        }
        assert "silence" in state["players"][flow.me]["exhausted_legendaries"]
        assert any(
            f["type"] == "legendary_ability" and f["value"] == "silence"
            and f["detail"] == "cruiser" and f["position"] == position
            and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:planets:echo")
def test_echo_bi_phasic_generators_places_a_frontier_token_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Echo (Bi-Phasic Generators): exhaust at end of turn to place 1 frontier token in a
    planetless system without one (``assets/planets/echo.json``; R60 60.7)."""
    flow = Flow(registry, "sol", other="letnev", pax=True)
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, "echo", position)
        homes = {str(p["home_position"]) for p in flow.state()["players"].values()}
        target = next(
            pos for pos in sorted(flow.state()["systems"])
            if pos != position and pos not in homes and not flow.planets(pos)
        )
        flow.edit(lambda s: s["systems"][target].__setitem__("frontier_token", False))
        _end_turn_with_activate(flow, position)
        assert flow.has_offer("Bi-Phasic Generators", flow.me), flow.offers(flow.me)
        offer = flow.offer("Bi-Phasic Generators", flow.me)
        assert offer["source"] == "planets:echo", offer
        flow.accept("Bi-Phasic Generators", {"position": target})
        state = flow.state()
        assert state["systems"][target]["frontier_token"] is True
        assert "echo" in state["players"][flow.me]["exhausted_legendaries"]
        assert any(
            f["type"] == "legendary_ability" and f["value"] == "echo"
            and f["detail"] == "frontier_token" and f["position"] == target
            and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:planets:domna")
def test_domna_fractal_gate_moves_one_ship_to_an_adjacent_system(
    registry: StaticDataRegistry,
) -> None:
    """Domna (Fractal Gate): exhaust at end of turn to place 1 of my ships in an adjacent
    system without another player's ships; transported units stay
    (``assets/planets/domna.json``; R60 60.7)."""
    flow = Flow(registry, "sol", other="letnev", pax=True)
    try:
        source, destination = flow.plain_pair()
        _give_planet(flow, "domna", source)
        flow.space(source, flow.me, {"carrier": 1, "cruiser": 1, "infantry": 2})
        _end_turn_with_activate(flow, source)
        assert flow.has_offer("Fractal Gate", flow.me), flow.offers(flow.me)
        offer = flow.offer("Fractal Gate", flow.me)
        assert offer["source"] == "planets:domna", offer
        # T-0862 split form: source system -> ship chip -> destination system.
        flow.accept("Fractal Gate", {
            "source": source,
            f"ship_{source}": "cruiser",
            f"dest_{source}_cruiser": destination,
        })
        state = flow.state()
        assert state["systems"][source]["space_units"][flow.me] == {
            "carrier": 1,
            "infantry": 2,
        }
        assert state["systems"][destination]["space_units"][flow.me] == {"cruiser": 1}
        assert "domna" in state["players"][flow.me]["exhausted_legendaries"]
        assert any(
            f["type"] == "legendary_ability" and f["value"] == "domna"
            and f["detail"] == "cruiser" and f["source_position"] == source
            and f["position"] == destination and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


@covers("pax:planets:prism")
def test_prism_mystic_library_swaps_a_technology_at_turn_end(
    registry: StaticDataRegistry,
) -> None:
    """Prism (Mystic Library): exhaust at end of turn, purge ``md`` and gain ``sr`` - the same
    number of prerequisites (1), another colour, prerequisites ignored
    (``assets/planets/prism.json``; R60 60.7)."""
    flow = Flow(registry, "sol", other="letnev", pax=True)
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, "prism", position)
        flow.player(lambda p: p.update(technologies=[*p["technologies"], "md"]))
        _end_turn_with_activate(flow, position)
        assert flow.has_offer("Mystic Library", flow.me), flow.offers(flow.me)
        offer = flow.offer("Mystic Library", flow.me)
        assert offer["source"] == "planets:prism", offer
        flow.accept("Mystic Library", {"purged": "md", "gained_md": "sr"})
        player = flow.state()["players"][flow.me]
        assert "md" not in player["technologies"] and "sr" in player["technologies"]
        assert "md" in player["purged_technologies"]
        assert "prism" in player["exhausted_legendaries"]
        assert any(
            f["type"] == "legendary_ability" and f["value"] == "prism"
            and f["detail"] == "md|sr" and f["player_id"] == flow.me
            for f in _facts(flow)
        ), [f for f in _facts(flow) if f["type"] == "legendary_ability"]
    finally:
        flow.close()


@covers("pax:planets:tarrock")
def test_tarrock_council_black_site_prediction_draws_a_secret(
    registry: StaticDataRegistry,
) -> None:
    """Tarrock (Council Black Site): right after the agenda is revealed, exhaust to predict
    ``for`` aloud; when ``for`` resolves, draw 1 secret objective
    (``assets/planets/tarrock.json``; R60 60.7)."""
    flow = Flow(registry, "sol", other="letnev", pax=True)
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, "tarrock", position)

        # Agenda phase at REVEAL with a one-card seeded deck (the test_flows_agendas
        # pattern: a full-state PUT, me as speaker).
        data = flow.state()
        data["phase"] = "AGENDA"
        data["agenda"] = {"step": "REVEAL"}
        data["decks"]["agenda_deck"] = ["revolution"]
        data["decks"]["agenda_deck_seeded"] = True
        if not data["decks"].get("secret_objective_deck"):
            data["decks"]["secret_objective_deck"] = ["csl", "eap", "faa"]
        data["speaker_id"] = flow.me
        data["active_player_id"] = flow.me
        data["players"][flow.me]["private"]["secret_objectives"] = []
        resp = flow.client.put("/state", json=data)
        assert resp.status_code == 200, resp.text
        flow.post("/agenda/reveal", {"player_id": flow.me})
        assert flow.has_offer("Council Black Site", flow.me), flow.offers(flow.me)
        offer = flow.offer("Council Black Site", flow.me)
        assert offer["source"] == "planets:tarrock", offer
        flow.accept("Council Black Site", {"outcome": "for"})
        state = flow.state()
        assert state["agenda"]["tarrock_predictions"] == {flow.me: "for"}
        assert "tarrock" in state["players"][flow.me]["exhausted_legendaries"]
        assert any(
            f["type"] == "legendary_ability" and f["value"] == "tarrock"
            and f["detail"] == "for" and f["player_id"] == flow.me
            for f in _facts(flow)
        ), [f for f in _facts(flow) if f["type"] == "legendary_ability"]

        for pid in list(state["agenda"]["vote_order"]):
            flow.post("/agenda/abstain", {"player_id": pid})
        flow.post("/agenda/decide", {"player_id": flow.me, "outcome": "for"})
        if flow.state()["agenda"]["step"] == "COUNTED":
            flow.post("/agenda/confirm", {"player_id": flow.me})
        flow.pass_reactions()

        state = flow.state()
        assert state["agenda"]["resolved_outcome"] == "for"
        assert state["agenda"]["tarrock_predictions"] == {}
        assert len(state["players"][flow.me]["private"]["secret_objectives"]) == 1
        assert any(
            f["type"] == "tarrock_result" and f["value"] == "tarrock"
            and f["detail"] == "for" and f["delta"] == 1 and f["player_id"] == flow.me
            for f in _facts(flow)
        ), [f for f in _facts(flow) if f["type"] == "tarrock_result"]
    finally:
        flow.close()


@covers("planets:styx")
def test_styx_song_gains_and_loses_a_victory_point(registry: StaticDataRegistry) -> None:
    """A Song Like Marrow: gaining Styx grants 1 VP; losing it takes the point back."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, _ = flow.plain_pair()
        flow.set_tile(position, "fracture4")
        planet = flow.planets(position)[0]
        assert planet == "styx", flow.planets(position)
        mine_before = flow.state()["players"][flow.me]["victory_points"]
        _invade_planet(
            flow, attacker=flow.me, planet=planet, position=position,
            mine={"infantry": 8}, theirs={"infantry": 1},
        )
        state = flow.state()
        assert state["systems"][position]["planet_owners"].get("styx") == flow.me
        assert state["players"][flow.me]["victory_points"] == mine_before + 1
        assert "styx" in state["players"][flow.me]["controlled_planets"]
        assert any(
            f["type"] == "vp" and f["delta"] == 1 and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
        # The rival retakes Styx with an overwhelming landing: my point goes with it.
        remaining = state["systems"][position]["planet_units"]["styx"][flow.me]["infantry"]
        flow.end_turn(flow.me)
        _invade_planet(
            flow, attacker=flow.other, planet=planet, position=position,
            mine={"infantry": remaining + 8}, theirs={"infantry": remaining},
        )
        after = flow.state()
        assert after["systems"][position]["planet_owners"].get("styx") == flow.other
        assert after["players"][flow.me]["victory_points"] == mine_before
        assert any(
            f["type"] == "vp" and f["delta"] == -1 and f["player_id"] == flow.me
            for f in _facts(flow)
        ), _facts(flow)
    finally:
        flow.close()


def test_pass_and_end_finishes_a_held_exterrix_window(
    registry: StaticDataRegistry,
) -> None:
    """Item 7: ``pass_and_end`` declines the auto-opened held window (Exterrix holder) and
    hands the turn over instead of silently leaving it held."""
    flow = Flow(registry, "sol", other="letnev")
    try:
        position, _ = flow.plain_pair()
        _give_planet(flow, "mallice", position)
        flow.pass_and_end(flow.me)
        state = flow.state()
        assert state["active_player_id"] == flow.other
        assert not (state.get("turn_end_window") or {}).get("held")
    finally:
        flow.close()
