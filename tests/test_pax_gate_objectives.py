"""The objective variant gate (T-0100, R67 §67.8 point 7).

In a PAX game a public/secret objective is evaluated, priced, offered and valued only through
PAX logic. A replaced objective with no variant declaration is inert: no progress, no score
(422), no payment, no event offer, no bot value. The 11 T-0092 numbers-only objectives are a
variant declaration (official evaluator + card-text amount), so they keep working. An official
game never reads the variant table.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace

import pytest

from src.api import web_objectives, web_points
from src.core import (
    card_amounts,
    objective_events,
    objective_payment,
    objective_progress,
    objectives,
    rules_hooks,
    variants,
)
from src.core.components import ComponentCategory
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    ObjectivesState,
    Phase,
    PlayerState,
    StatusPhaseState,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards import imperial
from src.core.strategy_cards.base import CardContext
from src.engine import evaluate as bot_evaluate
from src.engine.action_base import EngineContext


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture(autouse=True)
def bound(official: StaticDataRegistry) -> Iterator[None]:
    """Every test starts (and ends) with the official registry bound to the hooks."""
    rules_hooks.bind_registry(official)
    yield
    rules_hooks.bind_registry(official)


def _status_state(revealed: list[str], *, secret: list[str] | None = None) -> GameState:
    player = PlayerState(player_id="p1", color="red")
    player.private.secret_objectives = list(secret or [])
    return GameState(
        phase=Phase.STATUS,
        players={"p1": player},
        objectives=ObjectivesState(revealed=list(revealed)),
        status=StatusPhaseState(),
    )


def _event_state(secret: str) -> GameState:
    players = {
        "p1": PlayerState(player_id="p1", color="red", home_position="101"),
        "p2": PlayerState(player_id="p2", color="blue", home_position="102"),
    }
    players["p1"].private.secret_objectives = [secret]
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players=players,
        systems={
            "000": SystemState(
                position="000", system_id="18", space_units={"p1": {"cruiser": 5}}
            ),
        },
    )


def _claims(state: GameState, player_id: str = "p1") -> list[str]:
    return [c.objective for c in state.players[player_id].private.claimable_objectives]


def _make_inert(
    pax: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
    objective_id: str = "raise_fleet",
) -> None:
    """Point a public objective at a source that declares no logic (the interim state).

    T-0108 codes every PAX public objective, so a real replaced public card is no longer
    inert; the gate is still tested by simulating a content-set source with no declaration.
    """
    monkeypatch.setitem(
        pax.variant_replaced, f"public_objectives:{objective_id}", "test_no_declaration"
    )


# --- The gate ---------------------------------------------------------------------------------


def test_official_game_keeps_every_objective_coded(official: StaticDataRegistry) -> None:
    for category in (ComponentCategory.PUBLIC_OBJECTIVE, ComponentCategory.SECRET_OBJECTIVE):
        for objective_id in official.catalog.all(category):
            assert objective_progress.logic_for(official, objective_id) is not None, objective_id


def test_a_replaced_objective_without_variant_logic_is_inert(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A source with no declaration leaves the card inert (R67 §67.8 interim state)."""
    _make_inert(pax, monkeypatch)
    state = _status_state(["raise_fleet"])
    assert objective_progress.logic_for(pax, "raise_fleet") is None
    assert not objective_progress.is_coded(pax, "raise_fleet")
    assert objective_progress.progress(state, pax, HexGrid(), "p1", "raise_fleet") is None
    assert objective_progress.threshold("raise_fleet", state, pax) == 0
    assert objective_progress.evaluate(state, pax, HexGrid(), "p1", "raise_fleet") == (
        None,
        0,
        False,
    )


def test_official_changed_number_objective_still_uses_its_official_number(
    official: StaticDataRegistry,
) -> None:
    state = _status_state(["raise_fleet"])
    state.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"cruiser": 5}}
    )
    assert objective_progress.logic_for(official, "raise_fleet") is not None
    assert objective_progress.threshold("raise_fleet", state, official) == 5
    assert objective_progress.evaluate(state, official, HexGrid(), "p1", "raise_fleet") == (
        5,
        5,
        True,
    )


def test_inherit_official_keeps_the_official_logic(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no delta declared, ``inherit_official`` falls back to the official evaluator."""
    key = "public_objectives:raise_fleet"
    monkeypatch.delitem(
        objective_progress._VARIANT_OBJECTIVES,  # noqa: SLF001
        ("black_spectrum", key),
    )
    monkeypatch.setattr(
        pax,
        "variant_plan",
        replace(pax.variant_plan, inherit_official=frozenset({key})),
    )
    state = _status_state(["raise_fleet"])
    assert objective_progress.logic_for(pax, "raise_fleet") is not None
    assert objective_progress.threshold("raise_fleet", state, pax) == 5


def test_inherit_runs_the_official_logic_and_the_declared_delta(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``inherit_official``: official first, then the variant delta (both apply, R67 §67.8)."""
    key = "public_objectives:raise_fleet"
    monkeypatch.setitem(
        objective_progress._VARIANT_OBJECTIVES,
        ("black_spectrum", key),
        objective_progress.ObjectiveLogic(
            progress=lambda _view: 2, threshold=lambda _state, _registry: 1
        ),
    )
    monkeypatch.setattr(
        pax,
        "variant_plan",
        replace(pax.variant_plan, inherit_official=frozenset({key})),
    )
    state = _status_state(["raise_fleet"])
    state.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"cruiser": 5}}
    )
    # Official Raise a Fleet (5 ships / 5) + the declaration's delta (2 / 1).
    assert objective_progress.evaluate(state, pax, HexGrid(), "p1", "raise_fleet") == (
        7,
        6,
        True,
    )


def test_without_inherit_a_declaration_replaces_the_official_logic(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    key = "public_objectives:raise_fleet"
    monkeypatch.setitem(
        objective_progress._VARIANT_OBJECTIVES,
        ("black_spectrum", key),
        objective_progress.ObjectiveLogic(
            progress=lambda _view: 2, threshold=lambda _state, _registry: 1
        ),
    )
    state = _status_state(["raise_fleet"])
    state.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"cruiser": 5}}
    )
    assert objective_progress.evaluate(state, pax, HexGrid(), "p1", "raise_fleet") == (
        2,
        1,
        True,
    )


# --- Score check (422) ------------------------------------------------------------------------


def test_pax_inert_public_objective_cannot_be_scored(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    _make_inert(pax, monkeypatch)
    state = _status_state(["raise_fleet"])
    with pytest.raises(ValueError, match="not yet coded for PAX"):
        objectives.score_public(state, pax, HexGrid(), "p1", "raise_fleet")


def test_pax_inert_event_objective_cannot_be_claimed(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delitem(
        objective_progress._VARIANT_OBJECTIVES,  # noqa: SLF001
        ("black_spectrum", "secret_objectives:btv"),
    )
    state = _event_state("btv")
    with pytest.raises(ValueError, match="not yet coded for PAX: Brave the Void"):
        objective_events.claim(state, pax, "p1", "btv")


# --- Numbers-only objectives keep working -----------------------------------------------------


def test_numbers_only_objectives_are_variant_declarations(
    pax: StaticDataRegistry, official: StaticDataRegistry
) -> None:
    for objective_id in card_amounts.TEXT_AMOUNT_OBJECTIVES:
        key = f"{ComponentCategory.PUBLIC_OBJECTIVE.value}:{objective_id}"
        assert objective_progress.logic_for(pax, objective_id) is not None, objective_id
        assert objective_progress.variant_objective_registered(key), key
        assert objective_progress.logic_for(official, objective_id) is not None, objective_id
    assert (
        variants.pax_component_status(pax, "public_objectives:centralize_trade")
        == variants.PAX_STATUS_CODED
    )
    # T-0108 codes every PAX public objective, T-0109 every replaced secret objective.
    assert (
        variants.pax_component_status(pax, "secret_objectives:btv")
        == variants.PAX_STATUS_CODED
    )


def test_an_own_id_variant_objective_declaration_counts_as_coded(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No official id exists for a variant's own objective, so only the declaration can code it."""
    key = "public_objectives:test_own_objective"
    monkeypatch.setitem(pax.variant_entries, key, {"source": "black_spectrum"})
    monkeypatch.setitem(
        objective_progress._VARIANT_OBJECTIVES,
        ("black_spectrum", key),
        objective_progress.ObjectiveLogic(
            progress=lambda _view: 0, threshold=lambda _state, _registry: 1
        ),
    )
    assert variants.pax_component_status(pax, key) == variants.PAX_STATUS_CODED


def test_pax_numbers_only_objective_scores_with_the_pax_number(
    pax: StaticDataRegistry, official: StaticDataRegistry
) -> None:
    """Centralize Galactic Trade: PAX spends 14, the official card 10."""
    state = _status_state(["centralize_trade"])
    state.players["p1"].trade_goods = 14
    assert objective_progress.evaluate(state, pax, HexGrid(), "p1", "centralize_trade") == (
        14,
        14,
        True,
    )
    pax_scored = objectives.score_public(state, pax, HexGrid(), "p1", "centralize_trade")
    assert pax_scored.players["p1"].trade_goods == 0  # the whole PAX cost is paid
    assert pax_scored.players["p1"].victory_points == 2

    official_scored = objectives.score_public(
        state, official, HexGrid(), "p1", "centralize_trade"
    )
    assert official_scored.players["p1"].trade_goods == 4  # official cost is 10
    assert official_scored.players["p1"].victory_points == 2


# --- Event offers -----------------------------------------------------------------------------


def test_pax_event_objective_gets_no_offer(
    pax: StaticDataRegistry,
    official: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for objective_id in ("dyp", "sar"):
        monkeypatch.delitem(
            objective_progress._VARIANT_OBJECTIVES,  # noqa: SLF001
            ("black_spectrum", f"secret_objectives:{objective_id}"),
        )
    combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2", step=CombatStep.ROLL
    )
    pax_state = _event_state("dyp")
    rules_hooks.bind_registry(pax)
    objective_events.on_combat_end(pax_state, None, combat, "p1")
    assert _claims(pax_state) == []  # dyp and sar simulated inert (no declaration)

    official_state = _event_state("dyp")
    rules_hooks.bind_registry(official)
    objective_events.on_combat_end(official_state, None, combat, "p1")
    assert "dyp" in _claims(official_state)

    official_sar = _event_state("sar")
    objective_events.on_combat_end(official_sar, None, combat, "p1")
    assert "sar" in _claims(official_sar)


def test_pax_dictate_policy_gets_no_offer(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delitem(
        objective_progress._VARIANT_OBJECTIVES,  # noqa: SLF001
        ("black_spectrum", "secret_objectives:dp"),
    )
    state = _event_state("dp")
    state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
    rules_hooks.bind_registry(pax)
    objective_events.on_laws_changed(state)
    assert _claims(state) == []


# --- Payment and bot value --------------------------------------------------------------------


def test_pax_inert_objective_takes_no_payment(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point Trade Routes at a variant that declares no objective logic (inert). Excluding it
    # from the numbers-only family keeps the lazy declaration from coding it.
    monkeypatch.setattr(
        card_amounts,
        "TEXT_AMOUNT_OBJECTIVES",
        card_amounts.TEXT_AMOUNT_OBJECTIVES - {"trade_routes", "amass_wealth"},
    )
    monkeypatch.setitem(
        pax.variant_replaced, "public_objectives:trade_routes", "test_no_declaration"
    )
    state = _status_state(["trade_routes"])
    state.players["p1"].trade_goods = 5
    assert objective_payment.spend_kind("trade_routes", pax) is None
    assert objective_payment.spend_spec(state, pax, HexGrid(), "p1", "trade_routes") is None
    paid = objective_payment.pay_for_objective(state, pax, HexGrid(), "p1", "trade_routes")
    assert paid.players["p1"].trade_goods == 5
    # A mixed objective's per-part goal is gated too, not just its payment kind.
    monkeypatch.setitem(
        pax.variant_replaced, "public_objectives:amass_wealth", "test_no_declaration"
    )
    assert objective_payment.spend_goal("amass_wealth", state, pax) == 0


def test_pax_inert_objective_has_no_bot_value(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    _make_inert(pax, monkeypatch)
    state = _status_state(["raise_fleet"])
    ctx = EngineContext(registry=pax, grid=HexGrid())
    assert bot_evaluate.objective_progress_value(state, ctx, "p1") == 0.0


# --- Web data ---------------------------------------------------------------------------------


def test_pax_web_data_shows_no_progress_or_highlight(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    _make_inert(pax, monkeypatch)
    state = _status_state(["raise_fleet"])
    entry = web_objectives._objective_entry(state, pax, HexGrid(), "raise_fleet", {})
    assert entry["progressThreshold"] == 0
    assert entry["factionProgress"] == {}

    payload = web_objectives.build_status_payload(state, pax, HexGrid())
    assert payload is not None
    option = next(
        row for row in payload["publicOptions"]["p1"] if row["key"] == "raise_fleet"
    )
    assert option["progress"] is None
    assert option["threshold"] == 0
    assert option["ready"] is False
    assert option["manual"] is False
    assert option["spend"] is None

    chances = web_points._objective_chances(
        state, pax, HexGrid(), "p1", state.players["p1"]
    )
    assert all(row.get("objectiveKey") != "raise_fleet" for row in chances)


def test_imperial_options_do_not_mark_an_inert_objective_manual(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Imperial primary options use the same shape as the status panel (no second gate)."""
    _make_inert(pax, monkeypatch)
    state = _status_state(["raise_fleet"])
    options = imperial._public_options(state, CardContext(registry=pax, grid=HexGrid()), "p1")
    option = next(row for row in options if row["key"] == "raise_fleet")
    assert option["progress"] is None
    assert option["threshold"] == 0
    assert option["ready"] is False
    assert option["manual"] is False
    assert option["spend"] is None
