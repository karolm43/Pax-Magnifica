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
    status_phase,
    variants,
)
from src.core.components import ComponentCategory
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    EliminatedPlayer,
    GameState,
    ObjectivesState,
    Phase,
    PlayerState,
    StatusPhaseState,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.new_game import OFF_BOARD_HEX
from src.core.positions import load_positions
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.core.strategy_cards import imperial
from src.core.strategy_cards.base import CardContext
from src.engine import evaluate as bot_evaluate
from src.engine.action_base import EngineContext
from tests.test_pax_ruling_coverage import pax_ruling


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
    """Centralize Galactic Trade: PAX spends 15, the official card 10."""
    state = _status_state(["centralize_trade"])
    state.players["p1"].trade_goods = 15
    assert objective_progress.evaluate(state, pax, HexGrid(), "p1", "centralize_trade") == (
        15,
        15,
        True,
    )
    pax_scored = objectives.score_public(state, pax, HexGrid(), "p1", "centralize_trade")
    assert pax_scored.players["p1"].trade_goods == 0  # the whole PAX cost is paid
    assert pax_scored.players["p1"].victory_points == 2

    official_scored = objectives.score_public(
        state, official, HexGrid(), "p1", "centralize_trade"
    )
    assert official_scored.players["p1"].trade_goods == 5  # official cost is 10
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


# --- T-0379: C_objectives negotiate-trade-routes ... unveil-flagship (PAX points) ---------------
#
# Every test below body-checks the cited point(s) on the PAX content set through the real core
# paths (``objective_progress``, the status-phase scoring step, ``objective_events`` at combat
# end) - the same boards ``tests/test_pax_objectives_public.py`` / ``_secret.py`` use for these
# evaluators, re-derived here for the clauses their (uncited) boards did not pin down.

_OB_COLORS = ("red", "blue", "green", "yellow")
_OB_PLANETS = (
    "centauri", "abyz", "accoen", "arinam", "arnor", "ashtroth", "atlas", "bakal",
    "bereg", "corneeq", "dalbootha", "everra",
)


def _ob_units(base: str, count: int) -> dict[str, dict[str, int]]:
    return {"p1": {base: count}}


def _ob_system(
    position: str,
    system_id: str = "19",
    units: dict[str, dict[str, int]] | None = None,
    planets: dict[str, str] | None = None,
) -> SystemState:
    return SystemState(
        position=position,
        system_id=system_id,
        space_units=dict(units or {}),
        planet_owners=dict(planets or {}),
    )


def _ob_state(
    systems: list[SystemState],
    *,
    players: tuple[str, ...] = ("p1", "p2", "p3"),
    homes: dict[str, str] | None = None,
    fracture: bool = False,
    phase: Phase = Phase.STATUS,
    secret: str | None = None,
    notes: tuple[str, ...] = (),
    hand_notes: tuple[str, ...] = (),
) -> GameState:
    player_map = {
        pid: PlayerState(player_id=pid, color=_OB_COLORS[index])
        for index, pid in enumerate(players)
    }
    for pid, position in (homes or {}).items():
        player_map[pid].home_position = position
    player_map["p1"].promissory_notes_in_play = list(notes)
    player_map["p1"].private.promissory_notes = list(hand_notes)
    if secret is not None:
        player_map["p1"].private.secret_objectives = [secret]
    state = GameState(
        phase=phase,
        active_player_id="p1",
        seating_order=list(players),
        players=player_map,
        systems={system.position: system for system in systems},
        objectives=ObjectivesState(),
        status=StatusPhaseState() if phase is Phase.STATUS else None,
    )
    state.fracture.in_play = fracture
    return state


def _ob_progress(state: GameState, registry: StaticDataRegistry, objective_id: str) -> int:
    value = objective_progress.progress(
        state, registry, grid_from_state(state, registry), "p1", objective_id
    )
    assert value is not None
    return value


def _ob_ready(state: GameState, registry: StaticDataRegistry, objective_id: str) -> bool:
    return objective_progress.evaluate(
        state, registry, grid_from_state(state, registry), "p1", objective_id
    )[2]


@pytest.fixture
def bound_pax(
    pax: StaticDataRegistry, official: StaticDataRegistry
) -> Iterator[StaticDataRegistry]:
    """Bind the PAX registry for the hook-driven paths (combat-end offers read the bound one)."""
    rules_hooks.bind_registry(pax)
    yield pax
    rules_hooks.bind_registry(official)


def _ob_claims(state: GameState) -> list[str]:
    return [c.objective for c in state.players["p1"].private.claimable_objectives]


def _ob_combat_end(
    state: GameState,
    *,
    kind: str = "space",
    defender: str = "p2",
    winner: str = "p1",
) -> None:
    combat = ActiveCombat(
        kind=kind, position="000", attacker="p1", defender=defender, step=CombatStep.ROLL
    )
    state.active_combat = combat
    objective_events.on_combat_end(state, HexGrid(), combat, winner)


@pax_ruling("C_objectives/negotiate-trade-routes/1")
def test_negotiate_trade_routes_pax_eight_tg_spent_in_status_phase(
    pax: StaticDataRegistry,
) -> None:
    """PAX text is 8 trade goods; they are spent at the status-phase scoring step."""
    short = _ob_state([_ob_system("101")])
    short.players["p1"].trade_goods = 7
    assert _ob_progress(short, pax, "trade_routes") == 7
    assert objective_progress.threshold("trade_routes", short, pax) == 8
    assert not _ob_ready(short, pax, "trade_routes")

    state = _ob_state([_ob_system("101")])
    state.players["p1"].trade_goods = 8
    state.objectives.revealed = ["trade_routes"]
    assert state.phase is Phase.STATUS and state.status is not None
    out = status_phase.score_objective(
        state, pax, grid_from_state(state, pax), "p1", "public", "trade_routes",
    )
    assert out.players["p1"].trade_goods == 0  # the whole PAX cost is paid in status
    assert out.players["p1"].victory_points == 1
    assert "p1" in (out.status.scored_public if out.status else [])


@pax_ruling("C_objectives/patrol-vast-territories/1")
def test_patrol_vast_territories_one_unit_and_destroyed_planet_system(
    pax: StaticDataRegistry,
) -> None:
    """One unit of any kind is enough; a system whose only planet(s) the Converter took has none."""
    for unit in ("fighter", "infantry", "spacedock"):
        state = _ob_state([_ob_system("101", "43", {"p1": {unit: 1}})], homes={"p1": "000"})
        assert _ob_progress(state, pax, "vast_territories") == 1, unit
    converted = _ob_state(
        [_ob_system("101", "38", {"p1": {"fighter": 1}})], homes={"p1": "000"}
    )
    assert _ob_progress(converted, pax, "vast_territories") == 0  # abyz+fria still there
    converted.systems["101"].destroyed_planets = ["abyz"]
    assert _ob_progress(converted, pax, "vast_territories") == 0  # fria remains
    converted.systems["101"].destroyed_planets = ["abyz", "fria"]
    assert _ob_progress(converted, pax, "vast_territories") == 1  # the single fighter qualifies


@pax_ruling("C_objectives/patrol-vast-territories/2")
def test_patrol_vast_territories_fracture_system_does_not_count(
    pax: StaticDataRegistry,
) -> None:
    state = _ob_state(
        [
            _ob_system("101", "43", _ob_units("cruiser", 1)),
            _ob_system("102", "43", _ob_units("cruiser", 1)),
            _ob_system("frac1", "43", _ob_units("cruiser", 1)),
        ],
        homes={"p1": "000"},
        fracture=True,
    )
    assert _ob_progress(state, pax, "vast_territories") == 2  # not 3: frac1 is excluded


@pax_ruling("C_objectives/populate-the-outer-rim/1", "C_objectives/populate-the-outer-rim/6")
def test_populate_the_outer_rim_edge_homes_and_creuss_gate(
    pax: StaticDataRegistry,
) -> None:
    """One unit is enough; another player's home counts, the Creuss Gate is no home, and both
    the Wormhole Nexus and the Creuss home tile lie on the board edge."""
    units = {"p1": {"cruiser": 1}}
    state = _ob_state(
        [
            _ob_system("101", "43", units),  # p2's home system: counts for p1
            _ob_system("102", "17", units),  # the Creuss Gate tile: not a home system
            _ob_system("tl", "82b", units),  # Wormhole Nexus
            _ob_system("tr", "51", units),  # Creuss home tile (= p1's own home here)
        ],
        homes={"p2": "101"},
    )
    state.players["p1"].faction = "ghost"  # the Creuss: true home is tile 51, not the gate
    grid = grid_from_state(state, pax)
    grid.place_system("tl", "82b", hex_override=OFF_BOARD_HEX["tl"])
    grid.place_system("tr", "51", hex_override=OFF_BOARD_HEX["tr"])
    grid.build_edges()
    assert grid.is_edge("tl") and grid.is_edge("tr")  # both lie on the board edge
    assert (
        objective_progress.progress(state, pax, grid, "p1", "outer_rim") == 4
    )  # 101, 102, tl, tr - PAX 1.1 also counts p1's own Creuss home
    # The Creuss home counts when it is ANOTHER player's home (p2 is the Creuss here).
    other = _ob_state([_ob_system("tr", "51", units), _ob_system("tl", "82b", units)])
    other.players["p2"].faction = "ghost"
    other_grid = grid_from_state(other, pax)
    other_grid.place_system("tl", "82b", hex_override=OFF_BOARD_HEX["tl"])
    other_grid.place_system("tr", "51", hex_override=OFF_BOARD_HEX["tr"])
    other_grid.build_edges()
    assert other_grid.is_edge("tl") and other_grid.is_edge("tr")
    assert objective_progress.progress(other, pax, other_grid, "p1", "outer_rim") == 2
    # One unit of any kind in one edge system is one progress.
    for unit in ("fighter", "infantry"):
        solo = _ob_state([_ob_system("101", "43", {"p1": {unit: 1}})])
        assert _ob_progress(solo, pax, "outer_rim") == 1, unit


@pax_ruling("C_objectives/populate-the-outer-rim/2")
def test_populate_the_outer_rim_hyperlane_side_and_designated_ring_three(
    pax: StaticDataRegistry,
) -> None:
    """An edge touching only a hyperlane tile is no edge; in the alternate setup only the
    designated Ring 3 tiles and home systems are on the edge."""
    coords = load_positions()

    def hyperlane_grid() -> HexGrid:
        grid = HexGrid()
        grid.place_system("000", "19", hex_override=coords["000"])
        for position in ("101", "102", "103", "104", "105", "106"):
            grid.place_system(position, "83a", hex_override=coords[position])
        grid.build_edges()
        return grid

    centre = _ob_state([_ob_system("000", "19", _ob_units("cruiser", 1))])
    grid = hyperlane_grid()
    assert not grid.is_edge("000")  # every side touches a placed (hyperlane) tile
    assert objective_progress.progress(centre, pax, grid, "p1", "outer_rim") == 0
    # Designated edge (7/8-player alternate setup): Ring 1 and Ring 4 do not count...
    board = _ob_state(
        [
            _ob_system("101", "43", _ob_units("cruiser", 1)),  # Ring 1: geometric edge only
            _ob_system("301", "43", _ob_units("cruiser", 1)),  # Ring 3: designated edge
            _ob_system("401", "43", _ob_units("cruiser", 1)),  # Ring 4, but p2's home: edge
        ],
        homes={"p2": "401"},
    )
    assert _ob_progress(board, pax, "outer_rim") == 3  # geometric edge, no designation yet
    board.board_edge_ring = 3
    assert _ob_progress(board, pax, "outer_rim") == 2  # 301 + the 401 home; 101 drops out


@pax_ruling("C_objectives/populate-the-outer-rim/3")
def test_populate_the_outer_rim_neutral_and_other_units_block_the_system(
    pax: StaticDataRegistry,
) -> None:
    """Neutral units count as another player's, so their system cannot be used (nor p2's)."""
    state = _ob_state(
        [
            _ob_system("101", "43", _ob_units("cruiser", 1)),
            _ob_system("201", "43", _ob_units("cruiser", 1)),
            _ob_system(
                "301", "43",
                {"p1": {"cruiser": 1}, NEUTRAL_PLAYER_ID: {"cruiser": 1}},
            ),
            _ob_system("401", "43", {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}}),
        ]
    )
    assert _ob_progress(state, pax, "outer_rim") == 2  # only the two clean systems count


@pax_ruling("C_objectives/populate-the-outer-rim/4", "C_objectives/populate-the-outer-rim/5")
def test_populate_the_outer_rim_fracture_system_does_not_count(
    pax: StaticDataRegistry,
) -> None:
    state = _ob_state(
        [
            _ob_system("101", "43", _ob_units("cruiser", 1)),
            _ob_system("201", "43", _ob_units("cruiser", 1)),
            _ob_system("frac1", "43", _ob_units("cruiser", 1)),
        ],
        fracture=True,
    )
    assert _ob_progress(state, pax, "outer_rim") == 2  # not 3: the Fracture system is out
    assert objective_progress.threshold("outer_rim", state, pax) == 4
    assert not _ob_ready(state, pax, "outer_rim")  # threshold is 4


@pax_ruling("C_objectives/raise-a-fleet/1")
def test_raise_a_fleet_third_system_is_different_and_may_be_another_home(
    pax: StaticDataRegistry,
) -> None:
    """The 5+ system must differ from the two 2+ systems; it may be another player's home."""
    met = _ob_state(
        [
            _ob_system("101", "19", _ob_units("cruiser", 2)),
            _ob_system("102", "19", _ob_units("cruiser", 2)),
            _ob_system("103", "19", _ob_units("cruiser", 5)),  # p2's home: allowed as third
        ],
        homes={"p2": "103"},
    )
    assert _ob_progress(met, pax, "raise_fleet") == 3
    assert _ob_ready(met, pax, "raise_fleet")
    # The 5+ system doubling as one of the two does not satisfy "1 other system".
    doubled = _ob_state(
        [
            _ob_system("101", "19", _ob_units("cruiser", 5)),
            _ob_system("102", "19", _ob_units("cruiser", 2)),
        ]
    )
    assert _ob_progress(doubled, pax, "raise_fleet") == 2
    assert not _ob_ready(doubled, pax, "raise_fleet")
    # ...and the third may not be the scoring player's own home either.
    own_home = _ob_state(
        [
            _ob_system("101", "19", _ob_units("cruiser", 2)),
            _ob_system("102", "19", _ob_units("cruiser", 2)),
            _ob_system("104", "19", _ob_units("cruiser", 5)),
        ],
        homes={"p1": "104"},
    )
    assert _ob_progress(own_home, pax, "raise_fleet") == 2


@pax_ruling("C_objectives/raise-a-fleet/2")
def test_raise_a_fleet_other_homes_count_and_own_home_never_does(
    pax: StaticDataRegistry, official: StaticDataRegistry
) -> None:
    """PAX 1.1: only the scorer's own home is excluded; another player's home counts."""
    board = _ob_state(
        [
            _ob_system("101", "19", _ob_units("cruiser", 2)),  # p2's home: counts
            _ob_system("102", "19", _ob_units("cruiser", 2)),  # neutral
            _ob_system("103", "19", _ob_units("cruiser", 5)),  # neutral
        ],
        homes={"p1": "104", "p2": "101"},
    )
    assert _ob_progress(board, pax, "raise_fleet") == 3
    assert _ob_ready(board, pax, "raise_fleet")
    eliminated = _ob_state(
        [
            _ob_system("101", "19", _ob_units("cruiser", 2)),
            _ob_system("102", "19", _ob_units("cruiser", 2)),
            _ob_system("103", "19", _ob_units("cruiser", 5)),
        ],
        homes={"p1": "104"},
    )
    eliminated.eliminated_players = [EliminatedPlayer(player_id="p9", home_position="101")]
    assert _ob_progress(eliminated, pax, "raise_fleet") == 3  # eliminated home counts too
    assert _ob_ready(eliminated, pax, "raise_fleet")
    # The scorer's own home system never counts: 5+ there leaves only two 2+ systems.
    own_home = _ob_state(
        [
            _ob_system("101", "19", _ob_units("cruiser", 2)),
            _ob_system("102", "19", _ob_units("cruiser", 2)),
            _ob_system("104", "19", _ob_units("cruiser", 5)),
        ],
        homes={"p1": "104"},
    )
    assert _ob_progress(own_home, pax, "raise_fleet") == 2
    assert not _ob_ready(own_home, pax, "raise_fleet")
    # Official Raise a Fleet is unchanged: 5+ non-fighter ships in 1 system, own home included.
    official_home = _ob_state(
        [_ob_system("000", "18", _ob_units("cruiser", 5))], homes={"p1": "000"}
    )
    assert _ob_progress(official_home, official, "raise_fleet") == 5
    assert _ob_ready(official_home, official, "raise_fleet")
    assert _ob_progress(official_home, pax, "raise_fleet") == 0


@pax_ruling("C_objectives/reclaim-ancient-monuments/1")
def test_reclaim_ancient_monuments_attachment_count_does_not_matter(
    pax: StaticDataRegistry,
) -> None:
    """One planet with several attachments counts once; a planet needs at least one."""

    def board(attachments: dict[str, list[str]]) -> GameState:
        state = _ob_state(
            [_ob_system("101", "115", planets={p: "p1" for p in _OB_PLANETS[:4]})]
        )
        state.planet_attachments = attachments
        return state

    one = board({"centauri": ["nanoforge", "dmz", "toe"]})
    assert _ob_progress(one, pax, "ancient_monuments") == 1  # three attachments, one planet
    three = board({"centauri": ["nanoforge"], "abyz": ["dmz"], "accoen": ["ls"]})
    assert _ob_progress(three, pax, "ancient_monuments") == 3  # arinam has none: not counted
    met = board(
        {
            "centauri": ["nanoforge", "dmz"],
            "abyz": ["dmz"],
            "accoen": ["ls"],
            "arinam": ["pw"],
        }
    )
    assert _ob_progress(met, pax, "ancient_monuments") == 4
    assert objective_progress.threshold("ancient_monuments", met, pax) == 4
    assert _ob_ready(met, pax, "ancient_monuments")


@pax_ruling("C_objectives/revolutionize-warfare/1")
def test_revolutionize_warfare_needs_two_neighbours_beaten_strictly(
    pax: StaticDataRegistry,
) -> None:
    """At least 2 neighbours, each with STRICTLY fewer neighbours than the player."""
    met = _ob_state(
        [
            _ob_system("102", "19", {"p1": {"cruiser": 1}}),
            _ob_system("103", "19", {"p2": {"cruiser": 1}}),
            _ob_system("101", "19", {"p3": {"cruiser": 1}}),
        ]
    )
    # p1 neighbours {p2, p3} (2); each of them neighbours only p1 (1 < 2).
    assert objective_progress.threshold("revolutionize", met, pax) == 2
    assert _ob_progress(met, pax, "revolutionize") == 2
    assert _ob_ready(met, pax, "revolutionize")
    # A tie is not beaten: p3 also has 2 neighbours (p1 and p4), so only p2 is beaten.
    tied = _ob_state(
        [
            _ob_system("102", "19", {"p1": {"cruiser": 1}}),
            _ob_system("101", "19", {"p2": {"cruiser": 1}}),
            _ob_system("103", "19", {"p3": {"cruiser": 1}}),
            _ob_system("104", "19", {"p4": {"cruiser": 1}}),
        ],
        players=("p1", "p2", "p3", "p4"),
    )
    assert _ob_progress(tied, pax, "revolutionize") == 1
    assert not _ob_ready(tied, pax, "revolutionize")
    # Fewer than 2 neighbours cannot do it: p1's only neighbour p2 has p1 as a neighbour too,
    # so the counts tie and nobody is beaten.
    lone = _ob_state(
        [
            _ob_system("102", "19", {"p1": {"cruiser": 1}}),
            _ob_system("103", "19", {"p2": {"cruiser": 1}}),
        ]
    )
    assert _ob_progress(lone, pax, "revolutionize") == 0
    assert not _ob_ready(lone, pax, "revolutionize")


@pax_ruling("C_objectives/seize-an-icon/1")
def test_seize_an_icon_legendary_planets_outside_own_home(
    pax: StaticDataRegistry,
) -> None:
    """Your own home's legendary planet does not count; another player's home planet does."""
    short = _ob_state(
        [
            _ob_system("000", planets={"emelpar": "p1"}),  # p1's home: excluded
            _ob_system("101", planets={"faunus": "p1"}),
        ],
        homes={"p1": "000"},
    )
    assert _ob_progress(short, pax, "sai") == 1
    assert not _ob_ready(short, pax, "sai")
    met = _ob_state(
        [
            _ob_system("000", planets={"emelpar": "p1"}),  # still excluded
            _ob_system("101", planets={"faunus": "p1"}),
            _ob_system("102", planets={"primor": "p1"}),  # in p2's home: counts for p1
        ],
        homes={"p1": "000", "p2": "102"},
    )
    assert _ob_progress(met, pax, "sai") == 2
    assert _ob_ready(met, pax, "sai")


@pax_ruling("C_objectives/seize-an-icon/2")
def test_seize_an_icon_offboard_custodia_vigilia_counts(pax: StaticDataRegistry) -> None:
    """Custodia Vigilia has no board position: it lies in no home system and counts."""
    state = _ob_state([_ob_system("101", planets={"emelpar": "p1"})], homes={"p1": "000"})
    assert _ob_progress(state, pax, "sai") == 1
    state.offboard_planets = {"custodiavigilia": "p1"}
    assert _ob_progress(state, pax, "sai") == 2
    assert _ob_ready(state, pax, "sai")


@pax_ruling("C_objectives/seize-an-icon/3")
def test_seize_an_icon_nano_forge_makes_a_planet_legendary(pax: StaticDataRegistry) -> None:
    """A plain planet with the Nano-Forge attached counts as legendary; without it, it does not."""
    state = _ob_state([_ob_system("101", planets={"wellon": "p1"})], homes={"p1": "000"})
    assert _ob_progress(state, pax, "sai") == 0  # wellon is no legendary planet by itself
    state.planet_attachments = {"wellon": ["nanoforge"]}
    assert _ob_progress(state, pax, "sai") == 1
    state.systems["102"] = _ob_system("102", planets={"faunus": "p1"})
    assert _ob_progress(state, pax, "sai") == 2
    assert _ob_ready(state, pax, "sai")


@pax_ruling("C_objectives/spark-a-rebellion/1")
def test_spark_a_rebellion_the_leader_cannot_score_it(bound_pax: StaticDataRegistry) -> None:
    """A player who outright holds the most victory points gets no offer in PAX."""
    state = _ob_state([_ob_system("000")], phase=Phase.ACTION, secret="sar")
    state.players["p1"].victory_points = 5  # outright most
    state.players["p2"].victory_points = 3
    _ob_combat_end(state)
    assert _ob_claims(state) == []


@pax_ruling("C_objectives/spark-a-rebellion/2")
def test_spark_a_rebellion_opponent_must_hold_strictly_more_vp(
    bound_pax: StaticDataRegistry,
) -> None:
    """The beaten opponent must hold strictly more VP than the winner; a tie is not enough."""
    tied = _ob_state([_ob_system("000")], phase=Phase.ACTION, secret="sar")
    tied.players["p1"].victory_points = 5
    tied.players["p2"].victory_points = 5  # tied for the most: no offer
    _ob_combat_end(tied)
    assert _ob_claims(tied) == []

    ahead = _ob_state([_ob_system("000")], phase=Phase.ACTION, secret="sar")
    ahead.players["p1"].victory_points = 5
    ahead.players["p2"].victory_points = 6  # strictly more than the winner: offer
    _ob_combat_end(ahead)
    assert _ob_claims(ahead) == ["sar"]

    behind = _ob_state([_ob_system("000")], phase=Phase.ACTION, secret="sar")
    behind.players["p1"].victory_points = 5
    behind.players["p2"].victory_points = 3
    _ob_combat_end(behind)
    assert _ob_claims(behind) == []


@pax_ruling("C_objectives/spark-a-rebellion/3")
def test_spark_a_rebellion_a_neutral_force_is_not_a_player(
    bound_pax: StaticDataRegistry,
) -> None:
    """Winning a combat against the neutral force never offers Spark a Rebellion."""
    state = _ob_state([_ob_system("000")], phase=Phase.ACTION, secret="sar")
    state.players["p1"].victory_points = 3
    state.players["p2"].victory_points = 9  # a bystander holds the most; the loser is neutral
    _ob_combat_end(state, defender=NEUTRAL_PLAYER_ID)
    assert _ob_claims(state) == []


@pax_ruling("C_objectives/strengthen-bonds/1")
def test_strengthen_bonds_play_area_only_and_terraform_attachment(
    pax: StaticDataRegistry,
) -> None:
    """Only notes placed in the play area count (a held Trade Agreement never does); a Terraform
    attached to your planet counts as being in that planet owner's play area."""
    held = _ob_state(
        [_ob_system("101", planets={"wellon": "p1"})],
        homes={"p1": "000"},
        notes=("green_an",),  # in the play area, from p3
        hand_notes=("blue_ta",),  # Trade Agreement in hand, from p2: never counts
    )
    assert _ob_progress(held, pax, "sb") == 1
    assert not _ob_ready(held, pax, "sb")

    terra = _ob_state(
        [_ob_system("101", planets={"wellon": "p1"})],
        homes={"p1": "000"},
        notes=("green_an",),
    )
    terra.players["p2"].faction = "titans"  # Terraform's owner is the Titans player
    terra.planet_attachments = {"wellon": ["terraform"]}  # attached, not in the play-area list
    assert _ob_progress(terra, pax, "sb") == 2
    assert _ob_ready(terra, pax, "sb")


@pax_ruling("C_objectives/strengthen-bonds/2")
def test_strengthen_bonds_notes_must_come_from_different_players(
    pax: StaticDataRegistry,
) -> None:
    """Two notes from the same player are one owner; a second owner is required."""
    same = _ob_state(
        [_ob_system("000")],
        homes={"p1": "000"},
        notes=("blue_an", "blue_sftt"),  # both from p2 (blue)
    )
    assert _ob_progress(same, pax, "sb") == 1
    assert not _ob_ready(same, pax, "sb")
    distinct = _ob_state(
        [_ob_system("000")],
        homes={"p1": "000"},
        notes=("blue_an", "green_an", "blue_sftt"),  # p2 and p3
    )
    assert _ob_progress(distinct, pax, "sb") == 2
    assert _ob_ready(distinct, pax, "sb")


@pax_ruling("C_objectives/subdue-the-galaxy/1")
def test_subdue_the_galaxy_eleven_planets_other_homes_count(
    pax: StaticDataRegistry,
) -> None:
    """Only your own home system and The Fracture are excluded; another player's home planets
    count, and the card asks for 11 planets."""
    state = _ob_state(
        [
            _ob_system("101", "115", planets={p: "p1" for p in _OB_PLANETS[:10]}),
            _ob_system("102", "115", planets={"everra": "p1"}),  # p2's home planet: counts
            _ob_system("000", "115", planets={"wellon": "p1"}),  # own home: excluded
            _ob_system("frac1", "115", planets={"industrex": "p1"}),  # Fracture: excluded
        ],
        homes={"p1": "000", "p2": "102"},
        fracture=True,
    )
    assert objective_progress.threshold("subdue", state, pax) == 11
    assert _ob_progress(state, pax, "subdue") == 11
    assert _ob_ready(state, pax, "subdue")


@pax_ruling("C_objectives/subdue-the-galaxy/2")
def test_subdue_the_galaxy_offboard_custodia_vigilia_counts(pax: StaticDataRegistry) -> None:
    """A planet card with no board position is in no system: outside Fracture and home."""
    state = _ob_state(
        [_ob_system("101", "115", planets={p: "p1" for p in _OB_PLANETS[:10]})],
        homes={"p1": "000"},
    )
    assert _ob_progress(state, pax, "subdue") == 10
    assert not _ob_ready(state, pax, "subdue")
    state.offboard_planets = {"custodiavigilia": "p1"}
    assert _ob_progress(state, pax, "subdue") == 11
    assert _ob_ready(state, pax, "subdue")


@pax_ruling("C_objectives/sway-the-council/1")
def test_sway_the_council_influence_spent_in_status_tg_may_pay(
    pax: StaticDataRegistry,
) -> None:
    """12 influence through the status-phase step; trade goods may pay as influence."""
    state = _ob_state([_ob_system("101")])
    state.players["p1"].trade_goods = 12
    state.objectives.revealed = ["sway_council"]
    assert objective_progress.threshold("sway_council", state, pax) == 12
    assert _ob_progress(state, pax, "sway_council") == 12  # TG count as payable influence
    assert state.phase is Phase.STATUS and state.status is not None
    out = status_phase.score_objective(
        state, pax, grid_from_state(state, pax), "p1", "public", "sway_council",
    )
    assert out.players["p1"].trade_goods == 0  # the whole 12 was paid in trade goods
    assert out.players["p1"].victory_points == 1
    assert "p1" in (out.status.scored_public if out.status else [])


@pax_ruling("C_objectives/threaten-enemies/1")
def test_threaten_enemies_adjacent_system_ships_only_eliminated_homes_count(
    pax: StaticDataRegistry,
) -> None:
    """Ships in another player's home system are irrelevant, an eliminated player's home counts
    as the neighbour, and ground forces / structures do not count."""
    # Ships inside the other player's home itself: not adjacent to it - no credit.
    inside = _ob_state(
        [_ob_system("101", "19", _ob_units("cruiser", 5))],
        players=("p1", "p2"),
        homes={"p1": "000", "p2": "101"},
    )
    assert _ob_progress(inside, pax, "te") == 0
    # Beside that home: only the non-fighter ships count (fighters, ground, a dock do not).
    beside = _ob_state(
        [
            _ob_system("101", "19"),  # p2's home system tile (the adjacency anchor)
            _ob_system(
                "102", "19",
                {"p1": {"cruiser": 2, "fighter": 5, "infantry": 1}},
                planets={"wellon": "p2"},
            ),
        ],
        players=("p1", "p2"),
        homes={"p1": "000", "p2": "101"},
    )
    beside.systems["102"].planet_units = {"wellon": {"p1": {"spacedock": 1}}}
    assert _ob_progress(beside, pax, "te") == 2
    # Next to an ELIMINATED player's home it still counts.
    eliminated = _ob_state(
        [_ob_system("101", "19", _ob_units("cruiser", 3)), _ob_system("102")],
        players=("p1", "p2"),
        homes={"p1": "000"},
    )
    eliminated.eliminated_players = [EliminatedPlayer(player_id="p9", home_position="102")]
    assert _ob_progress(eliminated, pax, "te") == 3


@pax_ruling("C_objectives/threaten-enemies/2")
def test_threaten_enemies_three_or_more_non_fighter_ships_in_one_system(
    pax: StaticDataRegistry,
) -> None:
    """The card asks for 3+ non-fighter ships in ONE system; two systems of 2 do not add up."""
    split = _ob_state(
        [
            _ob_system("102", "19", _ob_units("cruiser", 2)),  # adjacent to p2's home 101
            _ob_system("106", "19", _ob_units("cruiser", 2)),  # adjacent to 101 too
            _ob_system("101", "19"),
        ],
        players=("p1", "p2"),
        homes={"p1": "000", "p2": "101"},
    )
    assert _ob_progress(split, pax, "te") == 2
    assert not _ob_ready(split, pax, "te")
    met = _ob_state(
        [_ob_system("102", "19", _ob_units("cruiser", 3)), _ob_system("101", "19")],
        players=("p1", "p2"),
        homes={"p1": "000", "p2": "101"},
    )
    assert _ob_progress(met, pax, "te") == 3
    assert _ob_ready(met, pax, "te")


@pax_ruling("C_objectives/unveil-flagship/1")
def test_unveil_flagship_win_space_combat_with_flagship_and_three_fighters(
    bound_pax: StaticDataRegistry,
) -> None:
    """Win a space combat against a player and end it with flagship + 3+ fighters present."""

    def board(units: dict[str, int], *, kind: str = "space", defender: str = "p2") -> GameState:
        state = _ob_state([_ob_system("000")], phase=Phase.ACTION, secret="uf")
        state.systems["000"].space_units["p1"] = dict(units)
        _ob_combat_end(state, kind=kind, defender=defender)
        return state

    assert _ob_claims(board({"flagship": 1, "fighter": 3})) == ["uf"]
    assert _ob_claims(board({"flagship": 1, "fighter": 2})) == []  # one fighter short
    assert _ob_claims(board({"cruiser": 1, "fighter": 3})) == []  # no flagship
    assert _ob_claims(board({"flagship": 1, "fighter": 3}, kind="ground")) == []
    assert _ob_claims(board({"flagship": 1, "fighter": 3}, defender=NEUTRAL_PLAYER_ID)) == []
    lost = board({"flagship": 1, "fighter": 3})
    assert _ob_claims(lost) == ["uf"]  # control: the same board offered on the win above
    lost_again = _ob_state([_ob_system("000")], phase=Phase.ACTION, secret="uf")
    lost_again.systems["000"].space_units["p1"] = {"flagship": 1, "fighter": 3}
    _ob_combat_end(lost_again, winner="p2")  # combat lost: no offer to the loser
    assert _ob_claims(lost_again) == []
