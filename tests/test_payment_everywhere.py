"""T-0913: one answer to "can the player pay" - Mirror Computing counted the same everywhere.

Walk over the payment forms of the resources/influence kind (Enigmatic Device, Reveal
Prototype, Impersonation, Plagiarize, Pirate Fleet, the faction DEPLOY/Dynamo gates and the
central ``payment.can_pay``): with Mirror Computing on and off the gate is playable exactly
when the engine accepts a payment, the default (bot) answer validates and pays, and Auto
spends no more trade goods than the central pick. Trade goods as such (Munitions Reserves,
Focused Research, the expedition trade-goods slice) are unaffected by Mirror Computing.
"""

from __future__ import annotations

import ast
import functools
import sys
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from src.api.demo_map import build_demo_grid
from src.core import (
    active_effects,
    board_graph,
    economy,
    expeditions,
    leaders,
    payment,
    relic_cards,
    research_offer,
    rules_hooks,
    spend_forms,
    spend_scope,
    technology,
    variants,
)
from src.core import (
    offer_inputs as oi,
)
from src.core.damage import set_damaged
from src.core.game_events import Duration
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    ControlType,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    PlotCard,
    SystemState,
)
from src.core.hooks import (
    action_card_inputs,
    action_card_inputs_board,
    action_card_inputs_economy,
    frontier_cards,
)
from src.core.hooks.factions import empyrean, jolnar, letnev, yin
from src.core.hooks.factions.keleres import AGENT as KELERES_AGENT
from src.core.hooks.factions.keleres import AGENT_GRANT
from src.core.hooks.reactions_combat import _can_pay as reveal_can_pay
from src.core.hooks.technologies_pax import LIGHT_WAVE_MOVEMENT
from src.core.registry import StaticDataRegistry
from src.engine.action_base import EngineContext
from src.engine.actions import OfferAccept, OfferDecline
from src.engine.legal import legal_actions, offer_param_variants
from src.engine.observation import observe
from tests.hidden_walk_kit import generic_ctx, grant_source, rich_state

REGISTRY = StaticDataRegistry()
RES_PLANETS = ("industrex", "abaddon")  # ready resources 2 + 1 = 3


@pytest.fixture(scope="module", autouse=True)
def _bound() -> Iterator[None]:
    rules_hooks.bind_registry(REGISTRY)
    yield


def _state(
    planets: Iterable[str] = RES_PLANETS,
    trade_goods: int = 0,
    mirror: bool = True,
    commodities: int = 0,
) -> GameState:
    """p1 owning the given ready planets; Mirror Computing on/off as asked."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="mentak",
                trade_goods=trade_goods, commodities=commodities,
                technologies=["mc"] if mirror else [],
                controlled_planets=list(planets),
            ),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="sol",
                technologies=["sdn"], trade_goods=0,
            ),
        },
        systems={
            "101": SystemState(
                position="101", system_id="18",
                planet_owners={planet: "p1" for planet in planets},
            ),
            "102": SystemState(
                position="102", system_id="35",
                space_units={"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
            ),
        },
    )


def _engine_can(state: GameState, kind: payment.Kind, cost: int) -> bool:
    """The engine's own answer, computed independently of every gate: the central pick
    applied and validated (``pick_payment`` + ``validate_payment``)."""
    ready = payment.ready_planet_values(state, REGISTRY, "p1", kind)
    planets, goods = payment.pick_payment(
        ready, cost, economy.spendable_trade_goods(state, "p1"),
        payment.trade_good_value(state, "p1"),
    )
    try:
        return payment.validate_payment(state, REGISTRY, "p1", kind, planets, goods) >= cost
    except ValueError:
        return False


def _exact_tg(state: GameState, kind: payment.Kind, cost: int) -> int:
    """Trade-good pieces that exactly close the gap after the ready planets."""
    ready = payment.ready_planet_values(state, REGISTRY, "p1", kind)
    gap = max(0, cost - sum(ready.values()))
    return -(-gap // payment.trade_good_value(state, "p1"))


def _payment_of(inputs: list[dict[str, Any]]) -> dict[str, Any]:
    item = next(i for i in inputs if i.get("payment"))
    marker = item["payment"]
    assert isinstance(marker, dict)
    return marker


def _assert_default_pays(
    state: GameState, inputs: list[dict[str, Any]], kind: payment.Kind, cost: int
) -> dict[str, Any]:
    """The default answer validates and pays; planets AND trade goods are the central pick's
    (the same planets the browser's Auto chooses)."""
    params = oi.minimal_params(inputs)
    cleaned = oi.validate_params(inputs, params)
    paid = payment.validate_payment(
        state, REGISTRY, "p1", kind,
        [str(p) for p in cleaned.get("planets") or []],
        int(cleaned.get("trade_goods") or 0),
    )
    assert paid >= cost
    ready = payment.ready_planet_values(state, REGISTRY, "p1", kind)
    expected_planets, expected_goods = payment.pick_payment(
        ready, cost, economy.spendable_trade_goods(state, "p1"),
        payment.trade_good_value(state, "p1"),
    )
    assert [str(p) for p in cleaned.get("planets") or []] == expected_planets
    assert int(cleaned.get("trade_goods") or 0) == expected_goods  # Auto wastes no trade good
    return cleaned


# --- the named gates: playable exactly when the engine accepts, Mirror on and off -------------


@pytest.mark.parametrize("mirror", [True, False])
@pytest.mark.parametrize("scenario", ["exact", "one_less", "only_tg", "planets_only"])
def test_generic_gates_match_engine(mirror: bool, scenario: str) -> None:
    """``payment.can_pay`` (resources + influence) and the faction fund gates agree with the
    engine payment in every scenario: exactly enough, one less, only trade goods, none."""
    kinds: list[tuple[payment.Kind, int]] = [("resources", 6), ("influence", 5)]
    for kind, cost in kinds:
        base = _state(trade_goods=0, mirror=mirror)
        exact = _exact_tg(base, kind, cost)
        if scenario == "exact":
            state = _state(trade_goods=exact, mirror=mirror)
        elif scenario == "one_less":
            assert exact > 0  # the planets alone never cover these costs
            state = _state(trade_goods=exact - 1, mirror=mirror)
        elif scenario == "only_tg":
            state = _state(planets=(), trade_goods=-(-cost // (2 if mirror else 1)), mirror=mirror)
        else:  # Industrex + Abaddon + Jord: 7 resources, 2 influence
            state = _state(planets=(*RES_PLANETS, "jord"), mirror=mirror)
        assert payment.can_pay(state, REGISTRY, "p1", kind, cost) is _engine_can(state, kind, cost)
        if kind == "resources":
            assert frontier_cards.can_pay(state, REGISTRY, "p1") is _engine_can(state, kind, 6)
            assert reveal_can_pay(state, REGISTRY, "p1") is _engine_can(state, kind, 4)
        else:
            # Empyrean Dynamo funds (2 influence per unit); Sol DEPLOY's gate is exercised
            # through the real offer in the round-trip test below (``_funds`` was dropped).
            assert (empyrean._funds(state, "p1") >= 2) is _engine_can(state, "influence", 2)
            # Yin Indoctrination: infantry replacement costs 2 influence, no combat assumed.
            assert ("infantry" in yin._indoctrination_types(state, "p1")) is _engine_can(
                state, "influence", 2
            )


def test_named_cards_exactly_enough_and_one_less() -> None:
    """Done-when cards, Mirror on: exactly enough is playable, one trade good less is not."""
    # Enigmatic Device: 3 ready resources + 2 TG (worth 2 each) = 7 >= 6; 1 TG = 5 < 6.
    assert frontier_cards.can_pay(_state(trade_goods=2), REGISTRY, "p1") is True
    assert frontier_cards.can_pay(_state(trade_goods=1), REGISTRY, "p1") is False
    # Reveal Prototype: 2 ready resources (industrex) + 1 TG = 4 >= 4; no TG = 2 < 4.
    assert reveal_can_pay(_state(planets=("industrex",), trade_goods=1), REGISTRY, "p1") is True
    assert reveal_can_pay(_state(planets=("industrex",), trade_goods=0), REGISTRY, "p1") is False
    # Impersonation (3 influence) and Plagiarize (5 influence): only trade goods, Mirror on.
    for builder, cost in (
        (action_card_inputs.impersonation_inputs, 3),
        (action_card_inputs_economy.plagiarize_inputs, 5),
    ):
        state = _state(planets=(), trade_goods=-(-cost // 2))
        inputs = builder(state, REGISTRY, "p1")
        assert _payment_of(inputs)["tradeGoodValue"] == 2
        _assert_default_pays(state, inputs, "influence", cost)
        state.players["p1"].trade_goods -= 1
        inputs = builder(state, REGISTRY, "p1")
        assert _engine_can(state, "influence", cost) is False
        if builder is action_card_inputs.impersonation_inputs:
            assert all(not i.get("payment") for i in inputs)  # blocked form: card not playable
        else:
            assert inputs[0]["options"] == []  # no technology offered: not playable
    # Pirate Fleet (3 resources): 1 ready resource (abaddon) + 1 TG = 3; 0 TG = 1 < 3.
    state = _state(planets=("abaddon",), trade_goods=1)
    inputs = action_card_inputs_board.pirate_fleet_inputs(state, REGISTRY, "p1")
    assert _payment_of(inputs)["tradeGoodValue"] == 2
    assert next(i for i in inputs if i.get("payment"))["min"] == 0
    _assert_default_pays(state, inputs, "resources", 3)
    state.players["p1"].trade_goods = 0
    inputs = action_card_inputs_board.pirate_fleet_inputs(state, REGISTRY, "p1")
    assert next(i for i in inputs if i.get("payment"))["min"] == 1  # blocked: not playable
    assert _engine_can(state, "resources", 3) is False


@pytest.mark.parametrize("mirror", [True, False])
def test_card_forms_default_answer_pays_and_wastes_no_trade_good(mirror: bool) -> None:
    """Walk over Impersonation / Pirate Fleet forms: default answer validates, pays the cost
    and spends exactly the central pick's trade goods; Mirror off needs the raw count."""
    for builder, kind, cost in (
        (action_card_inputs.impersonation_inputs, "influence", 3),
        (action_card_inputs_board.pirate_fleet_inputs, "resources", 3),
    ):
        worth = 2 if mirror else 1
        # odd cost against planets: industrilex (2 resources / its influence) + trade goods
        state = _state(trade_goods=-(-cost // worth), mirror=mirror)
        inputs = builder(state, REGISTRY, "p1")
        assert _payment_of(inputs)["tradeGoodValue"] == worth
        _assert_default_pays(state, inputs, kind, cost)  # type: ignore[arg-type]


# --- trade goods as such: Mirror Computing does not change them -------------------------------


def test_trade_goods_as_such_unchanged_by_mirror() -> None:
    """Effects asking for trade goods as such still count pieces (F_mentak Mirror Computing):
    Munitions Reserves (spend 2 TG), Focused Research (spend TG only), expedition TG slice."""
    ctx = {"kind": "space", "attacker": "p1"}
    assert letnev._munitions_ready(_state(planets=(), trade_goods=1), "p1", ctx) is False
    assert letnev._munitions_ready(_state(planets=(), trade_goods=2), "p1", ctx) is True
    # Focused Research: 4 trade goods as such, however valuable each is for resources.
    afford = research_offer.can_afford_trade_goods
    assert afford(_state(planets=(), trade_goods=3), REGISTRY, "p1", 4) is False
    assert afford(_state(planets=(), trade_goods=4), REGISTRY, "p1", 4) is True
    # Expedition trade-goods slice costs 3 trade goods as such.
    cheapest = expeditions.cheapest_payment
    assert cheapest(_state(planets=(), trade_goods=2), REGISTRY, "p1", "tradeGoods") is None
    assert cheapest(_state(planets=(), trade_goods=3), REGISTRY, "p1", "tradeGoods") is not None


# --- commodities as trade goods: the default answer is accepted and pays ----------------------


def test_commodities_default_answer_accepted_and_pays() -> None:
    """With lent commodities (Xander), a payment form whose cost only commodities cover:
    ``minimal_params`` validates, pays, and opts in."""
    state = _state(planets=(), trade_goods=1, commodities=3, mirror=False)
    state.players["p1"].faction = "keleresa"
    inputs = spend_forms.build(
        state, "p1", lambda: payment.payment_inputs(state, REGISTRY, "p1", "resources", 3)
    )
    params = oi.minimal_params(inputs)
    cleaned = oi.validate_params(inputs, params)
    assert cleaned[spend_scope.FLAG] == spend_scope.YES
    with spend_scope.commodities_as_trade_goods("p1", spend_scope.chosen(cleaned)):
        assert payment.validate_payment(
            state, REGISTRY, "p1", "resources",
            [str(p) for p in cleaned.get("planets") or []],
            int(cleaned.get("trade_goods") or 0),
        ) >= 3
    # Without the opt-in the same answer is over the strict limit.
    with pytest.raises(ValueError):
        oi.validate_params(inputs, {**params, spend_scope.FLAG: spend_scope.NO})
    # A "no" given up front stays a "no": the answer then does not pay, it never opts in.
    refused = oi.minimal_params(inputs, {spend_scope.FLAG: spend_scope.NO})
    assert refused[spend_scope.FLAG] == spend_scope.NO
    assert not oi.covers_payments(inputs, refused)


def test_commodities_not_spent_when_trade_goods_suffice() -> None:
    """Auto wastes nothing: strict funds (1 ready resource + 3 trade goods) cover cost 4, so
    the default answer does not opt in to commodities, while the loose TG limit (4) proves
    the two forms really differ (the toggle is present)."""
    state = _state(planets=("abaddon",), trade_goods=3, commodities=3, mirror=False)
    state.players["p1"].faction = "keleresa"
    inputs = spend_forms.build(
        state, "p1",
        lambda: payment.payment_inputs(state, REGISTRY, "p1", "resources", 4),
    )
    assert inputs[0]["key"] == spend_scope.FLAG  # the forms differ: loose max 4 vs strict 3
    tg_item = next(i for i in inputs if i["key"] == "trade_goods")
    assert (tg_item["baseMax"], tg_item["max"]) == (3, 4)
    cleaned = oi.validate_params(inputs, oi.minimal_params(inputs))
    assert cleaned[spend_scope.FLAG] == spend_scope.NO
    assert not spend_scope.chosen(cleaned)
    assert cleaned["planets"] == ["abaddon"] and int(cleaned["trade_goods"]) == 3
    assert payment.validate_payment(
        state, REGISTRY, "p1", "resources", cleaned["planets"], int(cleaned["trade_goods"])
    ) >= 4


def test_only_payable_toggle_not_forced_by_conditional_branch() -> None:
    """A payment payable only with commodities behind a ``when``: the player is not forced into
    the toggle, and the default answer opts in exactly for the option that needs it."""
    state = _state(planets=(), trade_goods=1, commodities=3, mirror=False)
    state.players["p1"].faction = "keleresa"

    def conditional() -> list[dict[str, Any]]:
        mode = oi.choice(
            "mode", "Mode", [oi.option("pay", "Pay"), oi.option("skip", "Skip")]
        )
        return [mode, *payment.payment_inputs(
            state, REGISTRY, "p1", "resources", 3, when=oi.when_in("mode", "pay")
        )]

    inputs = spend_forms.build(state, "p1", conditional)
    toggle = next(i for i in inputs if i["key"] == spend_scope.FLAG)
    assert [o["value"] for o in toggle["options"]] == [spend_scope.NO, spend_scope.YES]
    paying = oi.validate_params(inputs, oi.minimal_params(inputs))
    assert (paying["mode"], paying[spend_scope.FLAG]) == ("pay", spend_scope.YES)
    assert paying["trade_goods"] == 3
    skipping = oi.validate_params(inputs, oi.minimal_params(inputs, {"mode": "skip"}))
    assert skipping == {spend_scope.FLAG: spend_scope.NO, "mode": "skip"}


def test_each_payment_block_keeps_its_own_limits_without_the_toggle() -> None:
    """Two payment blocks repeat ``trade_goods`` for costs 4 and 2: without the opt-in the
    first may spend the player's 3 own trade goods, not the 2 of the other block."""
    state = _state(planets=(), trade_goods=3, commodities=1, mirror=False)
    state.players["p1"].faction = "keleresa"

    def blocks() -> list[dict[str, Any]]:
        size = oi.choice("size", "Size", [oi.option("big", "Big"), oi.option("small", "Small")])
        return [size, *(
            item for value, cost in (("big", 4), ("small", 2)) for item in payment.payment_inputs(
                state, REGISTRY, "p1", "resources", cost, when=oi.when_in("size", value)
            )
        )]

    inputs = spend_forms.build(state, "p1", blocks)
    big, small = (i for i in inputs if i["key"] == "trade_goods")
    assert (big["baseMax"], big["max"]) == (3, 4)
    assert ("baseMax" in small, small["max"]) == (False, 2)


def _dynamo_state(mirror: bool) -> tuple[GameState, dict[str, Any]]:
    """Two damaged dreadnoughts; strict funds for ONE repair (one influence-2 planet),
    commodities for a second. p1 is the lender's seat so commodities can be lent."""
    planet2 = next(pid for pid, spec in sorted(REGISTRY.planets.items()) if spec.influence == 2)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="keleresa", commodities=2, trade_goods=0,
                technologies=["mc"] if mirror else [], commodity_value=3,
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={"101": SystemState(
            position="101", system_id="18", planet_owners={planet2: "p1"},
            space_units={"p1": {"flagship": 1}, "p2": {"dreadnought": 2}},
        )},
    )
    set_damaged(state.systems["101"], "space", "p2", "dreadnought", 2)
    ctx = {"player": "p2", "base_type": "dreadnought", "position": "101",
           "zone": "space", "count": 2}
    return state, ctx


@pytest.mark.parametrize("mirror", [True, False])
@pytest.mark.parametrize("repairs", [1, 2])
def test_dynamo_asks_for_the_chosen_number_of_repairs(mirror: bool, repairs: int) -> None:
    """Dynamo costs 2 influence for EACH repair: the payment that applies to the answer asks for
    the chosen number (1 repair = 2, 2 repairs = 4 and only with commodities), and the default
    answer for that number passes the effect."""
    state, ctx = _dynamo_state(mirror)
    built = spend_forms.build(
        state, "p1", lambda: empyrean.dynamo_inputs(state, REGISTRY, "p1", ctx)
    )
    repairs_item = next(i for i in built if i["key"] == "repairs")
    assert (repairs_item.get("baseMax"), repairs_item["max"]) == (1, 2)
    cleaned = oi.validate_params(built, oi.minimal_params(built, {"repairs": repairs}))
    (marker,) = [i["payment"] for i in built if "payment" in i and oi.condition_met(i, cleaned)]
    assert (marker["cost"], marker["tradeGoodValue"]) == (2 * repairs, 2 if mirror else 1)
    assert spend_scope.chosen(cleaned) is (repairs == 2)
    answer = {**ctx, "params": cleaned}
    with spend_forms.answer_scope("p1", answer):
        empyrean.dynamo(state, "p1", answer)
    assert state.systems["101"].damaged_units.get("space", {}).get("p2", {}).get(
        "dreadnought", 0
    ) == 2 - repairs


def test_dynamo_default_is_one_repair_without_commodities() -> None:
    state, ctx = _dynamo_state(mirror=False)
    built = spend_forms.build(
        state, "p1", lambda: empyrean.dynamo_inputs(state, REGISTRY, "p1", ctx)
    )
    cleaned = oi.validate_params(built, oi.minimal_params(built))
    assert (cleaned["repairs"], cleaned[spend_scope.FLAG]) == (1, spend_scope.NO)


@pytest.mark.parametrize("mirror", [True, False])
def test_payment_markers_carry_mirror_value(mirror: bool) -> None:
    """Markers of Dynamo, Indoctrination, Deorbit Barrage and ``payment_inputs`` carry the
    payer's trade-good value with Mirror Computing on (2) and off (1)."""
    from src.core.hooks.factions import saar

    worth = 2 if mirror else 1
    state, ctx = _dynamo_state(mirror)
    dynamo = empyrean.dynamo_inputs(state, REGISTRY, "p1", ctx)
    assert _payment_of(dynamo)["tradeGoodValue"] == worth
    # Indoctrination (Yin): a ground combat is enough to build the form.
    combat_state = _state(trade_goods=2, mirror=mirror)
    combat_state.players["p1"].faction = "yin"
    combat_state.systems["101"].planet_units = {
        "industrex": {"p2": {"infantry": 1}, "p1": {"infantry": 1}}
    }
    combat_state.active_combat = ActiveCombat(
        kind="ground", position="101", planet="industrex", attacker="p1", defender="p2",
        step=CombatStep.ROLL,
    )
    assert _payment_of(yin.indoctrination_inputs(combat_state, REGISTRY, "p1", {}))[
        "tradeGoodValue"
    ] == worth
    # Deorbit Barrage (Saar) and the central payment_inputs.
    assert _payment_of(saar.deorbit_inputs(combat_state, REGISTRY, "p1"))[
        "tradeGoodValue"
    ] == worth
    central = payment.payment_inputs(combat_state, REGISTRY, "p1", "resources", 3)
    assert _payment_of(central)["tradeGoodValue"] == worth


def _research_and_refund(
    state: GameState, trade_goods: int, back: int, removed: int, *, trade_goods_only: bool = False,
    between: Callable[[], None] = lambda: None,
) -> int:
    """Pays for a research of cost 4, lets ``between`` happen, then removes ``removed``
    infantry with Doctor Sucaban and takes ``back`` trade goods; returns the goods left."""
    technology.pay_research(
        state, REGISTRY, "p1", 4, [], trade_goods, trade_goods_only=trade_goods_only
    )
    between()
    jolnar._refund(
        state, REGISTRY, "p1", removed, {"refund_trade_goods": back, "refund_planets": []}
    )
    return state.players["p1"].trade_goods


def test_sucaban_refund_counts_trade_goods_at_their_value_in_that_payment() -> None:
    """Doctor Sucaban reduces the RESOURCES spent: with Mirror Computing 2 trade goods paid 4
    resources, so 2 removed infantry give 1 back; one infantry does not. Without Mirror 4 goods
    paid 4, so 2 removed infantry give 2 back."""
    assert _research_and_refund(_state(planets=(), trade_goods=2), 2, 1, 2) == 1
    with pytest.raises(ValueError, match="refund less"):
        _research_and_refund(_state(planets=(), trade_goods=2), 2, 1, 1)
    assert _research_and_refund(_state(planets=(), trade_goods=4, mirror=False), 4, 2, 2) == 2


def test_sucaban_refund_of_focused_research_counts_pieces() -> None:
    """Focused Research spends trade goods as such: each is 1 of the cost also with Mirror
    Computing, so 2 removed infantry give 2 back and never 3 (at value 2 a third would pass)."""
    state = _state(planets=(), trade_goods=4)
    assert _research_and_refund(state, 4, 2, 2, trade_goods_only=True) == 2
    with pytest.raises(ValueError, match="refund less"):
        _research_and_refund(_state(planets=(), trade_goods=4), 4, 3, 2, trade_goods_only=True)


def test_sucaban_refund_after_the_research_gained_or_lost_mirror() -> None:
    """The value is the one at the payment, not the one after the research resolved."""
    gained = _state(planets=(), trade_goods=4, mirror=False)
    with pytest.raises(ValueError, match="refund less"):  # 4 goods paid 4: 3 back leave 1 < 2
        _research_and_refund(
            gained, 4, 3, 2, between=lambda: gained.players["p1"].technologies.append("mc")
        )
    lost = _state(planets=(), trade_goods=2)
    assert _research_and_refund(
        lost, 2, 1, 2, between=lambda: lost.players["p1"].technologies.remove("mc")
    ) == 1


# --- every payment form of the engine, found in the source ------------------------------------

_MARKERS = {"payment_inputs", "ready_payment_inputs", "payment_planets", "as_payment"}


@functools.cache
def _marker_functions() -> frozenset[str]:
    """Every function in ``src/core`` that puts a payment marker into a form, itself or through
    another such function (two forms behind one ``_pay_inputs`` helper are two forms)."""
    found: set[str] = set()
    callees: dict[str, set[str]] = {}
    root = Path(__file__).resolve().parents[1]
    for path in sorted((root / "src" / "core").rglob("*.py")):
        if path.name in ("payment.py", "offer_inputs.py"):
            continue  # the central constructors themselves
        module = ".".join(path.relative_to(root).with_suffix("").parts)
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        imported = {
            alias.asname or alias.name: f"{node.module}.{alias.name}"
            for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
            for alias in node.names
        }
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            name = f"{module}.{node.name}"
            for call in ast.walk(node):
                if not isinstance(call, ast.Call):
                    continue
                if isinstance(call.func, ast.Name):
                    callee = imported.get(call.func.id, f"{module}.{call.func.id}")
                elif isinstance(call.func, ast.Attribute):
                    owner = getattr(call.func.value, "id", "")
                    callee = f"{imported.get(owner, owner)}.{call.func.attr}"
                else:
                    continue
                callees.setdefault(name, set()).add(callee)
                if callee.rpartition(".")[2] in _MARKERS:
                    found.add(name)
    while more := {name for name, called in callees.items() if called & found} - found:
        found |= more
    return frozenset(found)


def _calls(fn: Callable[[], Any]) -> tuple[Any, set[str]]:
    """``fn()`` and the qualified names of every function it called."""
    called: set[str] = set()

    def watch(frame: Any, event: str, _arg: Any) -> None:
        if event == "call":
            called.add(f"{frame.f_globals.get('__name__')}.{frame.f_code.co_name}")

    previous = sys.getprofile()
    sys.setprofile(watch)
    try:
        return fn(), called
    finally:
        sys.setprofile(previous)


@dataclass(frozen=True)
class _Form:
    """One offer or card of the walk: its table (without funds) and how to ask and resolve it."""

    name: str
    key: str  # unique: the hook id, or the effect key with its version
    table: GameState
    offered: Callable[[GameState], bool]
    inputs: Callable[[GameState], list[dict[str, Any]]]
    resolve: Callable[[GameState, dict[str, Any]], None]


def _as_is(_state: GameState) -> dict[str, Any]:
    return {}


def _ground_combat(state: GameState) -> dict[str, Any]:
    state.active_combat = ActiveCombat(
        kind="ground", position="101", planet="lirtaiv", attacker="p1", defender="p2",
        step=CombatStep.ROLL,
    )
    state.systems["101"].planet_units["lirtaiv"] = {"p1": {"infantry": 2}, "p2": {"infantry": 2}}
    return {"kind": "ground", "planet": "lirtaiv"}


def _dynamo_table(state: GameState) -> dict[str, Any]:
    state.systems["101"].space_units["p2"] = {"dreadnought": 2}
    set_damaged(state.systems["101"], "space", "p2", "dreadnought", 2)
    return {"player": "p2", "base_type": "dreadnought", "count": 2}


def _duranium_table(state: GameState) -> dict[str, Any]:
    state.systems["101"].space_units["p1"] = {"dreadnought": 1}
    set_damaged(state.systems["101"], "space", "p1", "dreadnought", 1)
    return {"sustained": {"p1": {"dreadnought": 1}}}


def _exhausted(tech_id: str) -> Callable[[GameState], dict[str, Any]]:
    def table(state: GameState) -> dict[str, Any]:
        player = state.players["p1"]
        player.technologies = sorted({*player.technologies, tech_id})
        player.exhausted_technologies = [*player.exhausted_technologies, tech_id]
        return {}

    return table


def _light_wave_table(state: GameState) -> dict[str, Any]:
    _exhausted("lwd")(state)
    active_effects.add_effect(state, LIGHT_WAVE_MOVEMENT, Duration.TACTICAL_ACTION, owner="p1")
    return {"from": "000", "position": "102", "route": ["000", "101", "102"]}


def _gravity_table(state: GameState) -> dict[str, Any]:
    _exhausted("gd")(state)
    state.gravity_drive_used = True
    return {"from": "106", "position": "102"}  # 106 holds a wormhole


def _psychoarchaeology_table(state: GameState) -> dict[str, Any]:
    """Two biotic specialties for Hyper Metabolism and Moln, worth no influence, to exhaust."""
    _exhausted("hm")(state)
    state.systems["202"] = SystemState(
        position="202", system_id="19", planet_owners={"moln": "p1", "neutera": "p1"}
    )
    state.players["p1"].controlled_planets += ["moln", "neutera"]
    return {}


def _arbiter_table(state: GameState) -> dict[str, Any]:
    state.phase = Phase.STRATEGY
    for player_id, cards in (("p1", [1, 8]), ("p2", [3, 5]), ("p3", [2, 4])):
        state.players[player_id].strategy_cards = cards
    state.decks.agenda_laws["arbiter"] = "p1"
    return {}


def _super_dreadnought_table(state: GameState) -> dict[str, Any]:
    _exhausted("hm")(state)
    state.invasion = InvasionState(
        position="101", attacker="p1", phase=InvasionPhase.COMMIT,
        results=[{"planet": "bereg", "outcome": "captured", "previousOwner": "p2"}],
    )
    return {}


def _abolish_table(state: GameState) -> dict[str, Any]:
    state.speaker_id = "p1"
    return {}


def _extract_table(state: GameState) -> dict[str, Any]:
    state.players["p1"].plots = [PlotCard(identifier=1, plot="extract", tokens=["p2"])]
    return {"player": "p2", "technology": "st"}


# What the generic table of the hidden-information walk lacks, per component (hook ``covers`` or
# effect key). A new payment form that needs its own table fails ``test_walk_reaches_every_form``.
_TABLES: dict[str, Callable[[GameState], dict[str, Any]]] = {
    "units:empyrean_flagship": _dynamo_table,
    "abilities:indoctrination": _ground_combat,
    "units:letnev_mech": _ground_combat,
    "technologies:da": _duranium_table,
    "technologies:dn2": _super_dreadnought_table,
    "technologies:sdn2": _super_dreadnought_table,
    "technologies:bs": _exhausted("hm"),
    "technologies:pa": _psychoarchaeology_table,
    "planets:emelpar": _exhausted("hm"),
    "technologies:lwd": _light_wave_table,
    "technologies:gd": _gravity_table,
    "agendas:arbiter": _arbiter_table,
    "agendas:abolishment": _abolish_table,
    "genericcards:extract": _extract_table,
    "units:keleres_flagship": lambda _state: {"target": "p1", "cost": 2},
    "units:keleres_mech": lambda _state: {"target": "p1", "cost": 1},
}
# Event facts ``generic_ctx`` does not have.
_MORE_CTX: dict[str, Any] = {
    "puppet": "p2", "researcher": "p2", "draw_count": 1, "gained": ["mr"],
}
_WALK_PLANETS = ["industrex", "jord", "lirtaiv", "mellon", "zohbat"]
# Candidates the walk cannot build, by function. None of them asks for a payment.
_NOT_BUILT = {
    "src.core.hooks.action_cards_economy._tactical_assign":
        "assigns hits to planets, needs the bombardment rolled first",
    "src.core.hooks.agendas_pax_5.wh_research_a":
        "a free research; built in the PAX set, the official law has no such text",
    "src.core.hooks.agendas_pax_5.wh_research_b": "as wh_research_a",
    "src.core.hooks.factions.naaz.maximum_repair":
        "free repair of the flipped mech, which is no faction unit to grant",
    "src.core.hooks.factions.naaz._flip_back": "turns that mech back, no choice at all",
}
# Forms that are shown although nothing the player has can pay for them.
_UNGATED = {
    "units:keleres_flagship": "a toll: the activation itself is blocked (``artemiris_blocks``)",
    "units:keleres_mech": "a toll: the commit itself is blocked (``omniopiares_blocks``)",
}
# The player chooses how much to spend, so the default pays nothing.
_FREE_AMOUNT = {"breakthroughs:saarbt"}
# (planets ready, trade goods, commodities)
_PLANETS_ONLY, _GOODS_ONLY, _LENT_ONLY = (True, 0, 0), (False, 9, 0), (False, 0, 9)
_FUNDS = [
    _PLANETS_ONLY, _GOODS_ONLY, _LENT_ONLY, (False, 0, 0),
    *((False, goods, 0) for goods in (1, 2, 3, 4)),
    *((False, 0, lent) for lent in (1, 2, 3, 4)),
    (False, 1, 1), (False, 1, 3), (True, 1, 2),
]


def _walk_table(registry: StaticDataRegistry) -> GameState:
    """The rich table; p1 has planets worth 11 resources / 8 influence and p3 (Keleres) lets
    them spend commodities as trade goods."""
    state = rich_state(registry)
    state.systems["201"] = SystemState(
        position="201", system_id="30", planet_owners={"mellon": "p1", "zohbat": "p1"}
    )
    state.players["p1"].controlled_planets = list(_WALK_PLANETS)
    state.players["p1"].commodity_value = 9
    state.players["p3"].faction = "keleresa"
    active_effects.add_effect(
        state, AGENT_GRANT, Duration.GAME, owner="p1",
        data={"by": "p3", "commodities_as_trade_goods": True},
    )
    return state


def _fund(state: GameState, planets: bool, goods: int, commodities: int, mirror: bool) -> GameState:
    funded = state.model_copy(deep=True)
    player = funded.players["p1"]
    player.exhausted_planets = [] if planets else [
        p for p in player.controlled_planets if p != "moln"
    ]
    player.trade_goods, player.commodities = goods, commodities
    if mirror:
        player.technologies = [*player.technologies, "mc"]
    return funded


def _registered() -> set[str]:
    """The key of every form in the engine, all content sets together."""
    return {
        *(hook.hook_id for hook in rules_hooks._REGISTRY if hook.inputs is not None),
        *(f"{key}|" for key in rules_hooks._INPUTS),
        *(f"{key}|{variant}" for variant, key in rules_hooks._VARIANT_INPUTS),
        *(f"ability:{tech}|" for tech in rules_hooks._ABILITY_INPUTS),
        *(f"ability:{tech}|{variant}" for variant, tech in rules_hooks._VARIANT_ABILITY_INPUTS),
    }


def _candidates(registry: StaticDataRegistry) -> Iterator[_Form]:
    """Every hook form, effect form and technology ability form in play in this content set.
    One it leaves out in both sets fails ``test_walk_builds_every_registered_form``."""
    for hook in rules_hooks._REGISTRY:
        if hook.inputs is None or not rules_hooks.variant_active(hook):
            continue
        table = _walk_table(registry)
        granted, _reason = grant_source(table, hook, registry)
        if not granted:
            continue
        table.players["p1"].controlled_planets = sorted(
            {*table.players["p1"].controlled_planets, *_WALK_PLANETS}
        )
        own = _TABLES.get(str(hook.covers), _as_is)(table)
        ctx = {**generic_ctx(hook, "p1"), **_MORE_CTX, **own}

        def offered(state: GameState, hook: Any = hook, ctx: Any = ctx) -> bool:
            return hook.condition is None or bool(hook.condition(state, "p1", ctx))

        def ask(state: GameState, hook: Any = hook, ctx: Any = ctx) -> list[dict[str, Any]]:
            return list(hook.inputs(state, registry, "p1", ctx))

        def resolve(
            state: GameState, params: dict[str, Any], hook: Any = hook, ctx: Any = ctx
        ) -> None:
            answer = {**ctx, "params": params}
            with spend_forms.answer_scope("p1", answer):
                hook.fn(state, "p1", answer)

        yield _Form(str(hook.covers), hook.hook_id, table, offered, ask, resolve)
    effects = {*rules_hooks._INPUTS, *(key for _v, key in rules_hooks._VARIANT_INPUTS)}
    abilities = {
        *rules_hooks._ABILITY_INPUTS, *(t for _v, t in rules_hooks._VARIANT_ABILITY_INPUTS)
    }
    for key in sorted(effects | {f"ability:{tech}" for tech in abilities}):
        kind, _, component = key.partition(":")
        if kind == "ability":
            fn, inputs = rules_hooks.ability_for(component) or (None, None)
        else:
            fn, inputs = rules_hooks.effect_for(key), rules_hooks.inputs_for(key)
        if fn is None or inputs is None:
            continue
        table = _walk_table(registry)
        player = table.players["p1"]
        if kind in ("ability", "technologies"):
            player.technologies = [*player.technologies, component]
            _TABLES.get(f"technologies:{component}", _as_is)(table)
        elif kind == "promissory_notes":
            player.private.promissory_notes = [component]
        elif kind == "relics":
            player.relics = [component]
        version = rules_hooks._version_in_play(
            f"technologies:{component}" if kind == "ability" else key
        )

        def ask_effect(state: GameState, inputs: Any = inputs) -> list[dict[str, Any]]:
            return list(inputs(state, registry, "p1"))

        def run_effect(state: GameState, params: dict[str, Any], fn: Any = fn) -> None:
            fn(state, registry, "p1", params)

        yield _Form(
            key, f"{key}|{version or ''}", table, lambda _state: True, ask_effect, run_effect
        )


@contextmanager
def _content(content_set: str) -> Iterator[StaticDataRegistry]:
    registry = StaticDataRegistry(content_set=content_set)
    rules_hooks.ensure_loaded()
    previous, grid = rules_hooks.bound_registry(), board_graph.grid_provider()
    rules_hooks.bind_registry(registry)
    board_graph.bind_grid_provider(lambda: build_demo_grid(registry))
    try:
        yield registry
    finally:
        rules_hooks.bind_registry(previous)
        board_graph.bind_grid_provider(grid)


@dataclass
class _Walk:
    """What the walk of one content set met."""

    forms: list[_Form] = field(default_factory=list)  # the payment forms
    reached: set[str] = field(default_factory=set)  # marker functions of those forms
    built: set[str] = field(default_factory=set)  # keys of all forms that could be built
    raised: dict[str, str] = field(default_factory=dict)
    unpaid: set[str] = field(default_factory=set)  # a marker function ran, but no payment came


@functools.cache
def _walk(content_set: str) -> _Walk:
    wanted = _marker_functions()
    walk = _Walk()
    with _content(content_set) as registry:
        for form in _candidates(registry):
            rich = _fund(form.table, True, 9, 0, False)
            try:
                inputs, called = _calls(functools.partial(form.inputs, rich))
            except (KeyError, StopIteration, ValueError) as error:
                walk.raised[form.key] = repr(error)
                continue
            walk.built.add(form.key)
            if any("payment" in item for item in inputs):
                walk.forms.append(form)
                walk.reached |= wanted & called
            elif wanted & called:
                walk.unpaid.add(form.key)
    return walk


def _leading_to(inputs: list[dict[str, Any]], item: dict[str, Any]) -> dict[str, Any]:
    """The answers that make the conditional field ``item`` apply."""
    condition = item.get("when")
    if not condition:
        return {}
    earlier = next(i for i in inputs if i["key"] == condition["key"])
    values = condition.get("in") or [
        o["value"] for o in earlier["options"] if o["value"] not in condition["not_in"]
    ]
    return {**_leading_to(inputs, earlier), condition["key"]: values[0]}


def test_walk_reaches_every_form() -> None:
    """Every function in ``src/core`` that writes a payment marker is reached by the walk."""
    walks = _walk(variants.OFFICIAL), _walk(variants.PAX)
    assert _marker_functions() - walks[0].reached - walks[1].reached == set()
    # The same form without its payment in both sets: it needs its own table.
    paid = {form.key for walk in walks for form in walk.forms}
    assert (walks[0].unpaid | walks[1].unpaid) - paid == set()


def test_walk_builds_every_registered_form() -> None:
    """No form is lost silently: one whose source is not granted, whose builder raises or that
    is in play in neither content set fails here by name, unless ``_NOT_BUILT`` says why."""
    official, pax = _walk(variants.OFFICIAL), _walk(variants.PAX)
    lost = {key: "never in play or not granted"
            for key in _registered() - official.built - pax.built}
    lost |= official.raised | pax.raised
    assert {k: v for k, v in lost.items() if k.partition("|")[0] not in _NOT_BUILT} == {}
    assert set(_NOT_BUILT) == {key.partition("|")[0] for key in lost}, "stale entry"


@pytest.mark.parametrize("mirror", [True, False])
@pytest.mark.parametrize("content_set", [variants.OFFICIAL, variants.PAX])
def test_default_answer_of_every_form_passes_the_effect(content_set: str, mirror: bool) -> None:
    """For every payment form and mix of funds: the default answer (and the default for every
    option with its own cost) passes ``validate_params`` and the EFFECT whenever the player's
    planets, trade goods and lent commodities cover the cost, and uses commodities only when
    the rest does not cover it. When nothing covers it the form is not offered."""
    worth = 2 if mirror else 1
    paid_with: dict[str, set[tuple[bool, int, int]]] = {}
    forms = _walk(content_set).forms
    with _content(content_set):
        for form in forms:
            paid_with.setdefault(form.name, set())
            for funds in _FUNDS:
                state = _fund(form.table, *funds, mirror)
                if not form.offered(state):
                    continue
                inputs = form.inputs(state)
                if not oi.has_legal_answer(inputs):
                    continue
                answers = offer_param_variants(inputs)
                assert all(oi.covers_payments(inputs, a) for a in answers), form.name
                fixed = [
                    _leading_to(inputs, i) for i in inputs
                    if "payment" in i and i["key"] in ("planets", "planets_p1")
                ]
                for number, answer in enumerate([{}, *fixed]):
                    where = f"{form.name} {funds} mirror={mirror} {answer}"
                    params = oi.minimal_params(inputs, answer)
                    due = [i for i in inputs if "payment" in i and oi.condition_met(i, params)]
                    cost = sum(int(i["payment"]["cost"]) for i in due)
                    values = [int(o["meta"]["value"]) for i in due for o in i["options"]]
                    own = sum(values) + funds[1] * worth
                    if own + funds[2] * worth < cost:
                        assert number > 0 or form.name in _UNGATED, f"offered unpaid: {where}"
                        assert params not in answers, where
                        continue
                    assert params == answers[0] or number > 0, where
                    assert all(i["payment"]["tradeGoodValue"] == worth for i in due), where
                    cleaned = oi.validate_params(inputs, params)
                    assert spend_scope.chosen(cleaned) is (own < cost), where
                    after = state.model_copy(deep=True)
                    try:
                        form.resolve(after, cleaned)
                    except ValueError as error:
                        pytest.fail(f"{where}: the effect refused its default answer: {error}")
                    if not cost:
                        continue
                    paid_with[form.name].add(funds)
                    spent = [p for i in due for p in cleaned[i["key"]]]
                    goods = sum(cleaned[i["payment"]["tradeGoods"]] for i in due)
                    before, now = state.players["p1"], after.players["p1"]
                    assert set(spent) <= set(now.exhausted_planets), where
                    assert (
                        before.trade_goods + before.commodities - goods
                        == now.trade_goods + now.commodities
                    ), where
    for name, funds_used in paid_with.items():
        wanted = {_PLANETS_ONLY, _GOODS_ONLY, _LENT_ONLY}
        assert name in _FREE_AMOUNT or wanted <= funds_used, f"{name}: never paid with all funds"


# --- Mirror lost / gained / exhausted between offer and answer --------------------------------


def test_mirror_exhausted_still_counts() -> None:
    state = _state(trade_goods=2)
    state.players["p1"].exhausted_technologies = ["mc"]
    assert payment.trade_good_value(state, "p1") == 2
    assert frontier_cards.can_pay(state, REGISTRY, "p1") is True


def test_mirror_lost_and_gained_between_offer_and_answer() -> None:
    """A form built with Mirror carries value 2; after losing it the engine rejects the same
    answer (answer-time validation), and losing/gaining flips the gates immediately."""
    state = _state(planets=("abaddon",), trade_goods=1)
    inputs = action_card_inputs_board.pirate_fleet_inputs(state, REGISTRY, "p1")
    params = oi.minimal_params(inputs)
    def paid() -> int:
        return payment.validate_payment(
            state, REGISTRY, "p1", "resources", params["planets"], params["trade_goods"]
        )
    assert paid() >= 3
    state.players["p1"].technologies = []
    assert paid() < 3
    # The frontier gate reads the CURRENT state: losing Mirror flips it, regaining flips back.
    gate_state = _state(trade_goods=2)
    assert frontier_cards.can_pay(gate_state, REGISTRY, "p1") is True
    gate_state.players["p1"].technologies = []
    assert frontier_cards.can_pay(gate_state, REGISTRY, "p1") is False
    gate_state.players["p1"].technologies = ["mc"]
    assert frontier_cards.can_pay(gate_state, REGISTRY, "p1") is True


def test_two_payments_in_a_row() -> None:
    """Two payments in a row: the second gate sees what the first payment spent."""
    work = _state(planets=(), trade_goods=4)
    for expected_left in (2, 0):
        assert payment.can_pay(work, REGISTRY, "p1", "resources", 3) is True
        planets, goods = payment.pick_payment({}, 3, work.players["p1"].trade_goods, 2)
        payment.apply_payment(work, "p1", planets, goods)
        assert work.players["p1"].trade_goods == expected_left
    assert payment.can_pay(work, REGISTRY, "p1", "resources", 3) is False
    assert _engine_can(work, "resources", 3) is False


def test_other_players_payment_carries_their_value() -> None:
    """Titan Prototype: each offered player's payment marker carries THAT player's value
    (p2 has Mirror Computing, the decider p1 does not)."""
    from src.core.hooks.relics_actions import titan_prototype_inputs

    state = _state(trade_goods=0, mirror=False)
    state.players["p2"].faction = "mentak"
    state.players["p2"].technologies = ["mc"]
    inputs = titan_prototype_inputs(state, REGISTRY, "p1")
    by_key = {i["key"]: i for i in inputs if i.get("payment")}
    assert by_key["planets_p2"]["payment"]["tradeGoodValue"] == 2
    assert by_key["planets_p1"]["payment"]["tradeGoodValue"] == 1


# --- T-0916: older payment faults ------------------------------------------------------------


def test_expedition_payment_options_carry_the_trade_good_value() -> None:
    """The expedition window's PaymentOptions carries Mirror Computing's trade good value
    (the view is built from the active player, like the invasion custodian view)."""
    from types import SimpleNamespace

    from src.api.routers import thunders_edge

    state = _state(trade_goods=1, mirror=True)
    ctx: Any = SimpleNamespace(registry=REGISTRY)
    options = thunders_edge._payment_options(ctx, state)
    assert getattr(options, "trade_good_value", 1) == 2
    assert options.model_dump(by_alias=True).get("tradeGoodValue") == 2


def test_reveal_prototype_gate_counts_the_doctor_sucaban_discount() -> None:
    """Reveal Prototype's gate subtracts the Doctor Sucaban discount like the Enigmatic Device
    gate: 3 ready resources plus 1 removable infantry meet the 4-resource cost."""
    state = _state(planets=("industrex", "abaddon"), trade_goods=0, mirror=False)
    state.players["p2"].faction = "jolnar"  # Doctor Sucaban ready (agent default is unlocked)
    state.systems["101"].planet_units["industrex"] = {"p1": {"infantry": 1}}
    assert research_offer.potential_discount(state, REGISTRY, "p1") == 1
    assert reveal_can_pay(state, REGISTRY, "p1") is True  # 3 resources + 1 discount
    state.systems["101"].planet_units["industrex"] = {}
    assert reveal_can_pay(state, REGISTRY, "p1") is False  # nothing to remove: 3 < 4
    state.players["p1"].trade_goods = 1
    state.players["p1"].technologies = ["mc"]  # 3 + 1 trade good worth 2 = 5 >= 4
    assert reveal_can_pay(state, REGISTRY, "p1") is True


def test_titan_prototype_offers_lent_commodities_to_the_paying_player() -> None:
    """The form offers each paying player's spendable trade goods (own + lendable commodities
    in the potential scope), not raw trade goods: p1 owns Xander and has 3 commodities."""
    state = _state(planets=(), trade_goods=0, commodities=3, mirror=False)
    state.players["p1"].faction = "keleresa"
    inputs_fn = rules_hooks.inputs_for("relics:titanprototype")
    assert inputs_fn is not None
    inputs = inputs_fn(state, REGISTRY, "p1")
    assert any(i["key"] == spend_scope.FLAG for i in inputs)
    block = next(i for i in inputs if i["key"] == "trade_goods_p1")
    assert block["max"] == 3 and block.get("baseMax") == 0


def _titan_inputs(state: GameState) -> list[dict[str, Any]]:
    inputs_fn = rules_hooks.inputs_for("relics:titanprototype")
    assert inputs_fn is not None
    return inputs_fn(state, REGISTRY, "p1")


def _titan_placement(inputs: list[dict[str, Any]], pid: str) -> str:
    placement = next(i for i in inputs if i["key"] == f"placement_{pid}")
    return next(str(o["value"]) for o in placement["options"] if o["value"] != "none")


def _titan_state(
    *,
    p1_relic: bool = True,
    p2_relic: bool = False,
    p1_faction: str = "sol",
    p2_faction: str = "sol",
    p1_goods: int = 0,
    p1_commodities: int = 0,
    p2_goods: int = 0,
    p2_commodities: int = 0,
    p1_planets: tuple[str, ...] = (),
    p2_planets: tuple[str, ...] = (),
    p1_bot: bool = False,
) -> GameState:
    state = _state(
        planets=p1_planets, trade_goods=p1_goods, mirror=False, commodities=p1_commodities,
    )
    p1, p2 = state.players["p1"], state.players["p2"]
    p1.faction, p2.faction = p1_faction, p2_faction
    p1.relics = ["titanprototype"] if p1_relic else []
    p2.relics = ["titanprototype"] if p2_relic else []
    p1.trade_goods, p2.trade_goods = p1_goods, p2_goods
    p1.commodities, p2.commodities = p1_commodities, p2_commodities
    if p2_planets:
        state.systems["103"] = SystemState(
            position="103", system_id="19",
            planet_owners={planet: "p2" for planet in p2_planets},
        )
    if p1_bot:
        p1.control_type = ControlType.BOT
        p1.bot_autonomy = False
    return state


def _titan_structure_placed(state: GameState, placement: str, pid: str) -> bool:
    _owner, planet, kind = placement.split("|")
    position = next(p for p, system in state.systems.items() if planet in system.planet_owners)
    return state.systems[position].planet_units[planet][pid].get(kind, 0) == 1


def test_titan_prototype_chosen_player_pays_with_lent_commodities() -> None:
    """Titan Prototype's payer is the chosen player: p2 (not the user p1) is offered the
    commodities p2 may spend through p2's Xander, and the effect spends p2's commodities."""
    state = _titan_state(
        p2_faction="keleresa", p2_commodities=3, p2_planets=("jord",),
    )
    inputs = _titan_inputs(state)
    toggles = [i for i in inputs if i["key"] == spend_scope.FLAG]
    assert [t["when"] for t in toggles] == [{"key": "player", "in": ["p2"]}]
    block = next(i for i in inputs if i["key"] == "trade_goods_p2")
    assert (block["max"], block["baseMax"]) == (3, 0)
    assert not next(i for i in inputs if i["key"] == "trade_goods_p1").get("baseMax")
    placement = _titan_placement(inputs, "p2")
    played, implemented = relic_cards.play_relic(
        state, REGISTRY, "p1", "titanprototype",
        {
            "player": "p2", "placement_p2": placement, "planets_p2": [],
            "trade_goods_p2": 3, spend_scope.FLAG: spend_scope.YES,
        },
    )
    assert implemented
    assert _titan_structure_placed(played, placement, "p2")
    assert played.players["p2"].commodities == 0
    assert played.players["p2"].trade_goods == 0
    assert played.players["p2"].leader_states.get(KELERES_AGENT) == leaders.EXHAUSTED
    assert played.players["p1"].exhausted_relics == ["titanprototype"]


def test_titan_prototype_users_commodities_do_not_pay_for_another_player() -> None:
    """The user's commodities are not offered for a different chosen payer: p1 has Xander and
    3 commodities, p2 has neither. p2's payment cannot use them, while p2's own planet can pay
    (p1's commodities stay untouched)."""
    state = _titan_state(
        p1_faction="keleresa", p1_commodities=3,
        p2_goods=0, p2_commodities=0, p2_planets=("jord",),
    )
    inputs = _titan_inputs(state)
    toggles = [i for i in inputs if i["key"] == spend_scope.FLAG]
    assert [t["when"] for t in toggles] == [{"key": "player", "in": ["p1"]}]
    block = next(i for i in inputs if i["key"] == "trade_goods_p2")
    assert block["max"] == 0 and "baseMax" not in block
    placement = _titan_placement(inputs, "p2")
    with pytest.raises(ValueError):
        relic_cards.play_relic(
            state, REGISTRY, "p1", "titanprototype",
            {
                "player": "p2", "placement_p2": placement, "planets_p2": [],
                "trade_goods_p2": 3, spend_scope.FLAG: spend_scope.YES,
            },
        )
    played, _ = relic_cards.play_relic(
        state, REGISTRY, "p1", "titanprototype",
        {
            "player": "p2", "placement_p2": placement, "planets_p2": ["jord"],
            "trade_goods_p2": 0,
        },
    )
    assert _titan_structure_placed(played, placement, "p2")
    assert played.players["p2"].exhausted_planets == ["jord"]
    assert played.players["p1"].commodities == 3


def test_titan_prototype_chosen_player_pays_with_trade_goods_only() -> None:
    """The chosen payer p2 pays 3 resources with 3 trade goods as such, no toggle needed."""
    state = _titan_state(p2_goods=3, p2_planets=("jord",))
    inputs = _titan_inputs(state)
    assert not [i for i in inputs if i["key"] == spend_scope.FLAG]
    placement = _titan_placement(inputs, "p2")
    played, _ = relic_cards.play_relic(
        state, REGISTRY, "p1", "titanprototype",
        {
            "player": "p2", "placement_p2": placement, "planets_p2": [],
            "trade_goods_p2": 3,
        },
    )
    assert _titan_structure_placed(played, placement, "p2")
    assert played.players["p2"].trade_goods == 0
    assert played.players["p1"].trade_goods == 0


def test_titan_prototype_user_pays_for_itself_with_lent_commodities() -> None:
    """The user p1 choosing themselves as the offered player pays with p1's own Xander
    commodities (end to end through the effect)."""
    state = _titan_state(
        p1_faction="keleresa", p1_commodities=3, p1_planets=("industrex",),
    )
    inputs = _titan_inputs(state)
    toggles = [i for i in inputs if i["key"] == spend_scope.FLAG]
    assert [t["when"] for t in toggles] == [{"key": "player", "in": ["p1"]}]
    block = next(i for i in inputs if i["key"] == "trade_goods_p1")
    assert (block["max"], block["baseMax"]) == (3, 0)
    placement = _titan_placement(inputs, "p1")
    played, _ = relic_cards.play_relic(
        state, REGISTRY, "p1", "titanprototype",
        {
            "player": "p1", "placement_p1": placement, "planets_p1": [],
            "trade_goods_p1": 3, spend_scope.FLAG: spend_scope.YES,
        },
    )
    assert _titan_structure_placed(played, placement, "p1")
    assert played.players["p1"].commodities == 0
    assert played.players["p1"].leader_states.get(KELERES_AGENT) == leaders.EXHAUSTED


def test_titan_prototype_copied_by_ssruu_pays_for_the_chosen_player() -> None:
    """Ssruu copies another player's JR-XS455-O: the Yssaril user plays it, chooses p2 to receive
    it, p2 pays with p2's lent commodities, Ssruu is exhausted (not p2's relic)."""
    state = _titan_state(
        p1_relic=False, p1_faction="yssaril",
        p2_relic=True, p2_faction="keleresa", p2_commodities=3, p2_planets=("jord",),
    )
    placement = _titan_placement(_titan_inputs(state), "p2")
    played, implemented = relic_cards.play_relic(
        state, REGISTRY, "p1", "titanprototype",
        {
            "player": "p2", "placement_p2": placement, "planets_p2": [],
            "trade_goods_p2": 3, spend_scope.FLAG: spend_scope.YES,
        },
    )
    assert implemented
    assert _titan_structure_placed(played, placement, "p2")
    assert played.players["p2"].commodities == 0
    assert played.players["p1"].leader_states.get("yssarilagent") == leaders.EXHAUSTED
    assert played.players["p2"].relics == ["titanprototype"]
    assert played.players["p2"].exhausted_relics == []
    assert played.players["p1"].exhausted_relics == []


def test_titan_prototype_bot_user_offers_the_chosen_human_payers_commodities() -> None:
    """When the user p1 is a passive bot (never opts in itself) and the chosen payer p2 is a
    human with Xander commodities, the toggle is p2's and the effect pays p2's commodities."""
    state = _titan_state(
        p1_faction="keleresa", p1_commodities=3, p1_bot=True,
        p2_faction="keleresa", p2_commodities=3, p2_planets=("jord",),
    )
    inputs = _titan_inputs(state)
    toggles = [i for i in inputs if i["key"] == spend_scope.FLAG]
    assert [t["when"] for t in toggles] == [{"key": "player", "in": ["p2"]}]
    block = next(i for i in inputs if i["key"] == "trade_goods_p2")
    assert (block["max"], block["baseMax"]) == (3, 0)
    placement = _titan_placement(inputs, "p2")
    played, _ = relic_cards.play_relic(
        state, REGISTRY, "p1", "titanprototype",
        {
            "player": "p2", "placement_p2": placement, "planets_p2": [],
            "trade_goods_p2": 3, spend_scope.FLAG: spend_scope.YES,
        },
    )
    assert _titan_structure_placed(played, placement, "p2")
    assert played.players["p2"].commodities == 0
    assert played.players["p2"].leader_states.get(KELERES_AGENT) == leaders.EXHAUSTED
    assert played.players["p1"].commodities == 3


def test_bot_declines_an_offer_it_cannot_pay_for() -> None:
    """Sol's DEPLOY offer (3 resources) after the trade goods are gone: the bot may only decline.
    With the trade goods it gets the same answers as before. A mandatory decision (a toll) has
    no decline, so its minimal answer stays and the seat is not left without a move."""
    from src.core import faction_components
    from tests.factions.test_sol import _state as sol_state

    with _content(variants.OFFICIAL) as registry:
        state = sol_state()
        state.players["p1"].trade_goods = 3
        state, _ = faction_components.play(
            state, registry, "p1", "ability", "orbital_drop", {"planet": "102|industrex"}
        )
        (offer,) = (o for o in state.pending_offers if "Thunderbolt" in o.label)
        context = EngineContext(registry=registry, grid=build_demo_grid(registry), now=0.0)

        def moves() -> tuple[list[dict[str, Any]], bool]:
            legal = legal_actions(observe(state, context, "p1"), context)
            return (
                [a.params for a in legal if isinstance(a, OfferAccept) and a.offer_id == offer.id],
                any(isinstance(a, OfferDecline) and a.offer_id == offer.id for a in legal),
            )

        accepts, declines = moves()
        assert accepts[0]["trade_goods"] == 1 and declines  # with a planet worth 2
        state.players["p1"].trade_goods = 0
        assert moves() == ([], True)
        offer.mandatory = True
        accepts, declines = moves()
        assert len(accepts) == 1 and not declines


def test_save_and_load_real_open_offer() -> None:
    """Save/load (attempt 2): a REAL open offer - Sol's Thunderbolt DEPLOY after Orbital Drop -
    survives a serialization round-trip with its payment marker, and the loaded offer accepts
    the Mirror payment (2 trade goods worth 4 >= 3) that value 1 would refuse."""
    from src.api.demo_map import build_demo_grid
    from src.core import board_graph, faction_components, offers, triggers
    from tests.factions.test_sol import _state as sol_state

    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: build_demo_grid(REGISTRY))
    try:
        state = sol_state()
        state.players["p1"].technologies = ["mc"]
        state.players["p1"].trade_goods = 2  # Mirror: worth 4 >= deploy cost 3
        after, _ = faction_components.play(
            state, REGISTRY, "p1", "ability", "orbital_drop", {"planet": "102|industrex"}
        )
        offer = next(
            o for o in after.pending_offers if o.player_id == "p1" and "Thunderbolt" in o.label
        )
        loaded = GameState.model_validate_json(after.model_dump_json())
        loaded_offer = next(o for o in loaded.pending_offers if o.id == offer.id)
        view = offers.offer_view(loaded, REGISTRY, loaded_offer)
        assert _payment_of(view["inputs"])["tradeGoodValue"] == 2
        deployed = triggers.accept_offer(
            loaded, "p1", loaded_offer.id, {"planets": [], "trade_goods": 2}
        )
        assert deployed.systems["102"].planet_units["industrex"]["p1"]["mech"] == 1
        assert deployed.players["p1"].trade_goods == 0
    finally:
        board_graph.bind_grid_provider(previous)


def test_save_and_load_held_play_with_answer() -> None:
    """Save/load (attempt 2): a REAL held play - Pirate Fleet waiting out its Sabotage window
    with a Mirror answer (1 ready resource + 1 trade good worth 2 = announced amount 3) -
    survives the round-trip and releases into the paid effect."""
    from src.core import action_cards, card_hold, reaction_window

    state = _state(planets=("abaddon",), trade_goods=1)
    state.players["p1"].private.action_cards = ["piratefleet"]
    state.players["p2"].private.action_cards = ["sabo1"]
    state.decks.action_card_deck = ["filler"]
    played, _ = action_cards.play_action_card(
        state, REGISTRY, "p1", "piratefleet",
        {"position": "101", "planets": ["abaddon"], "trade_goods": 1}, now=1000.0,
    )
    assert played.held_play is not None
    assert played.held_play.facts is not None and played.held_play.facts.amount == 3
    loaded = GameState.model_validate_json(played.model_dump_json())
    assert loaded.held_play is not None
    assert loaded.held_play.params["trade_goods"] == 1
    assert loaded.held_play.facts is not None and loaded.held_play.facts.amount == 3
    released = card_hold.release(
        loaded, REGISTRY, "p1", now=1000.0 + reaction_window.MAX_SECONDS
    )
    assert released.held_play is None
    assert released.players["p1"].trade_goods == 0
    assert "abaddon" in released.players["p1"].exhausted_planets
    assert released.systems["101"].space_units.get("neutral", {}).get("carrier") == 1
