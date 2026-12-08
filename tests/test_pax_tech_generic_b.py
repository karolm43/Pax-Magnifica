"""PAX versions of the nine generic technologies with exhaust / ACTION / new trigger windows
(T-0111, R67 §67.8).

One ``PaxCardCase`` per card: the same setup and act run once in an official game and once in a
PAX game, so the official card stays untouched and the PAX text produces its own result. The
plain tests below pin the clauses the cases cannot observe through one state diff (the extra
exploration draw, the Predictive Intelligence vote timing, Dacxive's once-per-planet limit,
Sling Relay's doubled cost, Hyper Metabolism's 2-influence ready cost).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

import pytest

from src.api import web_agenda
from src.core import (
    agenda_phase,
    battle,
    board_graph,
    damage,
    destruction,
    exhaust,
    exploration,
    offers,
    production,
    rules_hooks,
    technology_abilities,
    triggers,
    unit_ops,
    unit_states,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    AgendaPhaseState,
    CombatStep,
    ExplorationState,
    GameState,
    Phase,
    PlayerState,
    ProductionGrant,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.hooks import planets_legendary
from src.core.hooks.factions import l1z1x
from src.core.production import ProductionOrder
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bound_registry, run_pax_case
from tests.test_legendary_planets import _end_turn_offer
from tests.test_legendary_planets import _state as legendary_state
from tests.test_pax_ruling_coverage import pax_ruling

# ===================================================================================== helpers


def _state(
    systems: dict[str, SystemState],
    *,
    techs: tuple[str, ...] = (),
    seed: int = 1,
    active: str = "p1",
    step: TacticalStep | None = TacticalStep.INVASION,
    phase: Phase = Phase.ACTION,
    trade_goods: int = 0,
) -> GameState:
    return GameState(
        phase=phase,
        active_player_id=active,
        active_system="000" if step is not None else None,
        tactical_step=step,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", technologies=list(techs),
                trade_goods=trade_goods,
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems=systems,
        rng_seed=seed,
    )


def _wellon_system(
    position: str = "000", units: dict[str, dict[str, int]] | None = None
) -> SystemState:
    system = SystemState(position=position, system_id="19")  # Wellon (CYBERNETIC)
    for pid, by_type in (units or {}).items():
        system.planet_units.setdefault("wellon", {})[pid] = dict(by_type)
    return system


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "19")
    grid.place_system("101", "102")
    grid.build_edges()
    return grid


@contextmanager
def _bound_grid(game: PaxGame) -> Iterator[None]:
    """The engine binds the map for card effects; the kit exposes the same grid."""
    previous = board_graph._PROVIDER  # noqa: SLF001
    board_graph.bind_grid_provider(lambda: game.grid)
    try:
        yield
    finally:
        board_graph.bind_grid_provider(previous)


def _check(condition: bool, message: str = "") -> None:
    assert condition, message


def _has_fact(run: PaxRun, fact_type: str, value: str) -> bool:
    return any(f.type == fact_type and f.value == value for f in run.facts)


def _techs(state: GameState, player_id: str, *aliases: str) -> None:
    state.players[player_id].technologies = list(aliases)


def _option_values(inputs: list[dict[str, Any]]) -> list[str]:
    return [str(option["value"]) for field in inputs for option in field.get("options", [])]


# ===================================================================================== Scanlink


def _sdn_state(seed: int) -> GameState:
    system = SystemState(position="102", system_id="102")  # Andeara (INDUSTRIAL)
    system.planet_units["andeara"] = {"p1": {"pds": 2}}
    state = _state({"102": system}, seed=seed)
    state.exploration = ExplorationState(
        player_id="p1", position="102", queue=["andeara"]
    )
    return state


def _sdn_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "sdn")


def _sdn_act(game: PaxGame) -> GameState:
    extra = exploration.extra_draw_allowed(game.state, "p1", "andeara")
    return exploration.draw(
        game.state, game.registry, "andeara", "industrial", extra=extra
    )


def _sdn_result(run: PaxRun) -> tuple[int, bool]:
    current = run.after.exploration.current if run.after.exploration is not None else None
    candidates = len(current.candidates) if current is not None else 0
    return candidates, "sdn" in run.after.players["p1"].exhausted_technologies


def _sdn_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:sdn",
        setup=_sdn_setup,
        act=_sdn_act,
        expect_official=lambda run: _check(
            _sdn_result(run) == (0, False),
            "official Scanlink: one card, no exhaust",
        ),
        expect_pax=lambda run: _check(
            _sdn_result(run) == (2, True)
            and run.entry is not None
            and _has_fact(run, "tech_exhausted", "sdn"),
            "PAX Scanlink: 2+ structures draw 2 cards and exhaust the card, feed entry",
        ),
        outcome=_sdn_result,
        label="exploration:draw:andeara",
        visible=True,
    )


# ================================================================================= Psychology


def _pa_state(seed: int) -> GameState:
    system = _wellon_system("102", {"p1": {"pds": 1}})
    system.planet_owners["wellon"] = "p1"
    return _state({"102": system}, seed=seed)


def _pa_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "pa", "sdn")
    state.players["p1"].exhausted_technologies = ["sdn"]
    state.players["p1"].controlled_planets = ["wellon"]


def _pa_act(game: PaxGame) -> GameState:
    info = technology_abilities.form(game.state, game.registry, "p1", "pa")
    inputs = info["inputs"]
    if inputs and inputs[0].get("key") == "target":
        params: dict[str, Any] = {"target": "wellon|sdn"}
    else:  # official card: exhaust the planet for 1 trade good
        params = {"planets": ["wellon"]}
    return technology_abilities.use_free_ability(
        game.state, game.registry, "p1", "pa", params
    )


def _pa_result(run: PaxRun) -> tuple[int, bool, bool]:
    player = run.after.players["p1"]
    return (
        player.trade_goods,
        "sdn" in player.exhausted_technologies,
        "pa" in player.exhausted_technologies,
    )


def _pa_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:pa",
        setup=_pa_setup,
        act=_pa_act,
        expect_official=lambda run: _check(
            _pa_result(run) == (1, True, False),
            "official Psychoarchaeology: exhaust the planet for 1 trade good",
        ),
        expect_pax=lambda run: _check(
            _pa_result(run) == (0, False, True)
            and run.entry is not None
            and _has_fact(run, "tech_readied", "sdn"),
            "PAX Psychoarchaeology: exhaust planet + card to ready a matching technology",
        ),
        outcome=_pa_result,
        label="technology:ability:pa",
        visible=True,
    )


# ================================================================================== Predictive


def _agenda_state(seed: int, structures: int = 2) -> GameState:
    system = _wellon_system("102", {"p1": {"pds": structures}})
    system.planet_owners["wellon"] = "p1"
    rival = SystemState(position="112", system_id="69")  # Accoen (3 influence) for p2
    rival.planet_owners["accoen"] = "p2"
    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players={
            "p1": PlayerState(player_id="p1", color="red", technologies=["pi"]),
            "p2": PlayerState(player_id="p2", color="blue"),
            "p3": PlayerState(player_id="p3", color="green"),
        },
        agenda=AgendaPhaseState(),
        systems={"102": system, "112": rival},
        rng_seed=seed,
    )
    state.players["p1"].controlled_planets = ["wellon"]
    state.players["p2"].controlled_planets = ["accoen"]
    state.decks.agenda_deck = ["revolution"]
    state.decks.agenda_deck_seeded = True
    return state


def _pi_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "pi")


def _pi_act(game: PaxGame) -> GameState:
    revealed = agenda_phase.reveal_agenda(game.state, game.registry, "p2")
    revealed = agenda_phase.abstain(revealed, game.registry, "p3")
    return agenda_phase.cast_vote(
        revealed, game.registry, "p1", "for", [], use_predictive=True
    )


def _pi_result(run: PaxRun) -> tuple[int, bool]:
    vote = run.after.agenda.votes["p1"] if run.after.agenda is not None else None
    return (
        vote.votes if vote is not None else 0,
        "pi" in run.after.players["p1"].exhausted_technologies,
    )


def _pi_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:pi",
        setup=_pi_setup,
        act=_pi_act,
        expect_official=lambda run: _check(
            _pi_result(run) == (3, False),
            "official Predictive Intelligence: +3 votes, exhausted only on a losing outcome",
        ),
        expect_pax=lambda run: _check(
            _pi_result(run) == (2, True)
            and run.entry is not None
            and _has_fact(run, "tech_exhausted", "pi"),
            "PAX Predictive Intelligence: 1 vote per structure, exhausted when cast",
        ),
        outcome=_pi_result,
        label="agenda:vote:p1",
        visible=True,
    )


# ==================================================================================== Dacxive


def _dxa_state(seed: int) -> GameState:
    system = _wellon_system("000", {"p1": {"infantry": 1}, "p2": {"infantry": 2}})
    system.planet_owners["wellon"] = "p2"
    return _state({"000": system}, seed=seed)


def _dxa_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "dxa")
    state.players["p1"].actions_this_turn = 1
    state.players["p1"].took_action_this_turn = True


def _dxa_act(game: PaxGame) -> GameState:
    unit_ops.remove_units(
        game.state, game.state.systems["000"], "wellon", "p1", "infantry", 1,
        unit_ops.UnitCause.DESTROYED,
    )
    offers = [o for o in game.state.pending_offers if o.player_id == "p1"]
    if offers:
        return triggers.accept_offer(game.state, "p1", offers[0].id, {})
    return game.state


def _dxa_placed(run: PaxRun) -> int:
    units = run.after.systems["000"].planet_units.get("wellon", {}).get("p1", {})
    return int(units.get("infantry", 0))


def _dxa_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:dxa",
        setup=_dxa_setup,
        act=_dxa_act,
        expect_official=lambda run: _check(
            _dxa_placed(run) == 0,
            "official Dacxive: only after winning a ground combat",
        ),
        expect_pax=lambda run: _check(
            _dxa_placed(run) == 1,
            "PAX Dacxive: destroyed infantry is replaced on the planet",
        ),
        outcome=_dxa_placed,
        label="offer:accept:of1",
        visible=False,  # destroy + replace nets to the same stack: no state-diff fact
    )


# ================================================================================= Sling Relay


def _dock_state(seed: int) -> GameState:
    dock = _wellon_system("000", {"p1": {"spacedock": 1}})
    return _state(
        {
            "000": dock,
            "101": SystemState(
                position="101", system_id="102", space_units={"p1": {"destroyer": 1}}
            ),
        },
        seed=seed,
        trade_goods=10,
    )


def _dock_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "sr")


def _sr_act(game: PaxGame) -> GameState:
    with _bound_grid(game):
        inputs_fn = rules_hooks.inputs_for("technologies:sr")
        inputs = inputs_fn(game.state, game.registry, "p1") if inputs_fn is not None else []
        values = _option_values(inputs)
        chosen = "000>101" if "000>101" in values else "000"
        technology_abilities.run_action_effect(
            game.state, game.registry, "p1", "sr", {"system": chosen}
        )
        return production.produce(
            game.state, game.grid, game.registry, "p1", [ProductionOrder("cruiser", 1)]
        )


def _sr_result(run: PaxRun) -> tuple[int, int]:
    cruisers = run.after.systems["101"].space_units.get("p1", {}).get("cruiser", 0)
    return int(run.after.players["p1"].trade_goods), int(cruisers)


def _sr_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:sr",
        setup=_dock_setup,
        act=_sr_act,
        expect_official=lambda run: _check(
            _sr_result(run) == (8, 0),  # 2 cost at the dock, no adjacent placement
            "official Sling Relay: produce at the dock for 2",
        ),
        expect_pax=lambda run: _check(
            _sr_result(run) == (6, 1)  # doubled cost 4, cruiser placed in 101
            and run.entry is not None
            and _has_fact(run, "tech_exhausted", "sr"),
            "PAX Sling Relay: adjacent placement, doubled cost",
        ),
        outcome=_sr_result,
        label="component-action:sr",
        visible=True,
    )


# ================================================================================= Integrated


def _ie_state(seed: int) -> GameState:
    dock = _wellon_system("000", {"p1": {"spacedock": 1}})
    dock.planet_owners["wellon"] = "p1"
    return _state({"000": dock}, seed=seed)


def _ie_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "ie")
    state.players["p1"].home_position = "000"
    state.players["p1"].strategic_cc = 1


def _ie_act(game: PaxGame) -> GameState:
    technology_abilities.run_action_effect(
        game.state, game.registry, "p1", "ie",
        {"system": "000", "pool": "tactical", "planets": [], "trade_goods": 0},
    )
    return game.state


def _ie_result(run: PaxRun) -> tuple[str | None, int, bool]:
    grant = run.after.production_grant
    return (
        grant.source if grant is not None else None,
        int(run.after.players["p1"].tactical_cc),
        "ie" in run.after.players["p1"].exhausted_technologies,
    )


def _ie_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:ie",
        setup=_ie_setup,
        act=_ie_act,
        expect_official=lambda run: _check(
            _ie_result(run) == (None, 3, False),
            "official Integrated Economy: no ACTION",
        ),
        expect_pax=lambda run: _check(
            _ie_result(run) == ("Integrated Economy", 4, True),
            "PAX Integrated Economy: ACTION production, home-system token refund",
        ),
        outcome=_ie_result,
        label="component-action:ie",
        visible=True,
    )


def _api_client(state: GameState, registry: StaticDataRegistry) -> Any:
    from fastapi.testclient import TestClient

    from src.api.app import create_app
    from src.core.event_store import EventStore

    return TestClient(
        create_app(
            registry=registry, store=EventStore(":memory:"), initial_state=state
        )
    )


def _ie_production_state() -> GameState:
    """A home-system dock with a PDS using PRODUCTION; 101 holds one of the player's units."""
    home = _wellon_system("000", {"p1": {"spacedock": 1, "pds": 1}})
    home.planet_owners["wellon"] = "p1"
    near = SystemState(
        position="101", system_id="102", space_units={"p1": {"fighter": 1}}
    )
    state = _state({"000": home, "101": near}, step=None, techs=("ie",))
    state.active_system = "000"
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", standalone=True, source="Integrated Economy"
    )
    state.players["p1"].trade_goods = 6
    state.players["p1"].home_position = "000"
    return state


def _ie_treated_dock_state() -> GameState:
    """PAX Space Dock II outside the true home system (101) whose text makes it home.

    The true home (000) holds a PDS and one of the player's fighters, so it is both a
    structure for the allowance and a legal adjacent destination. The player owns SD2 and
    Integrated Economy and is the active player (the dock's treatment is "during your turn").
    """
    home = SystemState(
        position="000", system_id="19", space_units={"p1": {"fighter": 1}},
        planet_units={"wellon": {"p1": {"pds": 1}}},
    )
    home.planet_owners["wellon"] = "p1"
    away = SystemState(
        position="101", system_id="102",
        planet_units={"andeara": {"p1": {"spacedock": 1}}},
    )
    away.planet_owners["andeara"] = "p1"
    state = _state({"000": home, "101": away}, step=None, techs=("ie", "sd2"), trade_goods=8)
    state.production_grant = ProductionGrant(
        player_id="p1", position="101", standalone=True, source="Integrated Economy"
    )
    state.players["p1"].home_position = "000"
    return state


def test_pax_integrated_economy_counts_all_structures(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """floor(structures / 2) on the whole board; nothing in an official game or without the card."""
    state = _ie_production_state()
    with bound_registry(pax_registry):
        assert production.player_structures(state, pax_registry, "p1") == 2
        assert production.integrated_economy_allowance(state, pax_registry, "p1") == 1
        state.systems["101"].planet_units.setdefault("andeara", {})["p1"] = {"pds": 1}
        assert production.integrated_economy_allowance(state, pax_registry, "p1") == 1
        state.systems["000"].planet_units["wellon"]["p1"]["spacedock"] = 2
        assert production.integrated_economy_allowance(state, pax_registry, "p1") == 2
    with bound_registry(registry):
        assert production.integrated_economy_pax(registry) is False
        assert production.integrated_economy_allowance(state, registry, "p1") == 0
    state.players["p1"].technologies = []
    with bound_registry(pax_registry):
        assert production.integrated_economy_allowance(state, pax_registry, "p1") == 0


def test_pax_integrated_economy_places_a_produced_unit_in_an_adjacent_system(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _ie_production_state()
    with bound_registry(pax_registry):
        out = production.produce(
            state, _grid(), pax_registry, "p1",
            [ProductionOrder("destroyer", 1), ProductionOrder("cruiser", 1)],
            adjacent=[production.AdjacentPlacement("101", "destroyer", 1)],
        )
    assert out.systems["101"].space_units["p1"] == {"fighter": 1, "destroyer": 1}
    assert out.systems["000"].space_units.get("p1", {}) == {"cruiser": 1}
    # The unit still counts as produced in this production (limit and cost bookkeeping), and the
    # board record keeps zones proper: adjacent placements live in their own store.
    assert out.production_placed == {"space": {"cruiser": 1}}
    assert out.production_adjacent == {"101": {"space": {"destroyer": 1}}}
    assert production.used_by_type(out) == {"cruiser": 1, "destroyer": 1}


def test_official_integrated_economy_has_no_adjacent_placement(
    registry: StaticDataRegistry,
) -> None:
    state = _ie_production_state()
    with bound_registry(registry), pytest.raises(ValueError, match="No effect lets you"):
        production.produce(
            state, _grid(), registry, "p1", [ProductionOrder("destroyer", 1)],
            adjacent=[production.AdjacentPlacement("101", "destroyer", 1)],
        )


def test_pax_integrated_economy_adjacent_allowance_and_destination_rules(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _ie_production_state()
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="at most 1 produced unit"):
            production.produce(
                state, _grid(), pax_registry, "p1", [ProductionOrder("destroyer", 2)],
                adjacent=[production.AdjacentPlacement("101", "destroyer", 2)],
            )
        with pytest.raises(ValueError, match="not a system adjacent"):
            production.produce(
                state, _grid(), pax_registry, "p1", [ProductionOrder("destroyer", 1)],
                adjacent=[production.AdjacentPlacement("000", "destroyer", 1)],
            )
        empty = state.clone()
        empty.systems["101"].space_units = {}
        with pytest.raises(ValueError, match="does not contain your units"):
            production.produce(
                empty, _grid(), pax_registry, "p1", [ProductionOrder("destroyer", 1)],
                adjacent=[production.AdjacentPlacement("101", "destroyer", 1)],
            )


def test_pax_integrated_economy_ground_force_needs_a_planet_you_control_there(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _ie_production_state()
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="choose a planet you control there"):
            production.produce(
                state, _grid(), pax_registry, "p1", [ProductionOrder("infantry", 2, zone="wellon")],
                adjacent=[
                    production.AdjacentPlacement("101", "infantry", 1, zone="andeara")
                ],
            )
        state.systems["101"].planet_owners["andeara"] = "p1"
        out = production.produce(
            state, _grid(), pax_registry, "p1", [ProductionOrder("infantry", 2, zone="wellon")],
            adjacent=[
                production.AdjacentPlacement("101", "infantry", 1, zone="andeara")
            ],
        )
    assert out.systems["101"].planet_units["andeara"]["p1"] == {"infantry": 1}
    assert out.systems["000"].planet_units["wellon"]["p1"]["infantry"] == 1


def test_pax_integrated_economy_needs_a_home_system_production(
    pax_registry: StaticDataRegistry,
) -> None:
    """The card says "When you use the PRODUCTION abilities in your home system": a dock anywhere
    else gets no adjacent placement, its own ACTION included."""
    state = _ie_production_state()
    state.systems["101"].planet_units["andeara"] = {
        "p1": {"spacedock": 1, "pds": 1}
    }
    state.systems["101"].planet_owners["andeara"] = "p1"
    away = state.clone()
    away.production_grant = ProductionGrant(
        player_id="p1", position="101", standalone=True, source="Integrated Economy"
    )
    with bound_registry(pax_registry):
        assert production.integrated_economy_allowance(away, pax_registry, "p1") == 0
        with pytest.raises(ValueError, match="home system"):
            production.produce(
                away, _grid(), pax_registry, "p1",
                [ProductionOrder("destroyer", 1)],
                adjacent=[production.AdjacentPlacement("000", "destroyer", 1)],
            )
    # Through Integrated Economy's own ACTION: choose the non-home system, then place adjacent.
    action_state = state.clone()
    action_state.production_grant = None
    action_state.players["p1"].strategic_cc = 1
    started = action_state.clone()
    with bound_registry(pax_registry):
        technology_abilities.run_action_effect(
            started, pax_registry, "p1", "ie",
            {"system": "101", "pool": "tactical", "planets": [], "trade_goods": 0},
        )
    assert started.production_grant is not None
    assert started.production_grant.position == "101"
    with bound_registry(pax_registry):
        assert production.integrated_economy_allowance(started, pax_registry, "p1") == 0
        with pytest.raises(ValueError, match="home system"):
            production.produce(
                started, _grid(), pax_registry, "p1",
                [ProductionOrder("destroyer", 1)],
                adjacent=[production.AdjacentPlacement("000", "destroyer", 1)],
            )


def test_pax_integrated_economy_treats_a_space_dock_two_as_home(
    pax_registry: StaticDataRegistry,
) -> None:
    """A Space Dock II outside the true home system is home for both clauses of the card.

    User decision 2026-12-08: the dock's own text ("treat this space dock and this planet as
    if they were in your home system") lifts the card's "in your home system" condition, so the
    fresh placement works - and it is still limited to systems adjacent to the PRODUCING one.
    """
    state = _ie_treated_dock_state()
    with bound_registry(pax_registry):
        assert production.integrated_economy_allowance(state, pax_registry, "p1") == 1
        out = production.produce(
            state, _grid(), pax_registry, "p1", [ProductionOrder("destroyer", 1)],
            adjacent=[production.AdjacentPlacement("000", "destroyer", 1)],
        )
    assert out.systems["000"].space_units["p1"]["destroyer"] == 1
    assert out.systems["101"].space_units.get("p1", {}) == {}
    assert out.production_adjacent == {"000": {"space": {"destroyer": 1}}}


def test_pax_integrated_economy_action_returns_the_token_from_a_treated_dock(
    pax_registry: StaticDataRegistry,
) -> None:
    """The ACTION's command token comes back when the chosen system is the treated home.

    The ACTION spends 1 strategy token and, "if you use the PRODUCTION abilities in your home
    system", gains 1 command token; the treated dock counts (user decision 2026-12-08).
    """
    state = _ie_treated_dock_state()
    state.production_grant = None
    state.players["p1"].strategic_cc = 1
    started = state.clone()
    tactical_before = started.players["p1"].tactical_cc
    with bound_registry(pax_registry):
        technology_abilities.run_action_effect(
            started, pax_registry, "p1", "ie",
            {"system": "101", "pool": "tactical", "planets": [], "trade_goods": 0},
        )
    assert started.production_grant is not None
    assert started.production_grant.position == "101"
    assert started.players["p1"].tactical_cc == tactical_before + 1


def test_pax_integrated_economy_adjacent_allowance_is_per_production_use(
    pax_registry: StaticDataRegistry,
) -> None:
    """Earlier produce calls in the same PRODUCTION use still count against the allowance."""
    state = _ie_treated_dock_state()
    state.production_adjacent = {"000": {"space": {"destroyer": 1}}}
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="at most 1 produced unit"):
            production.produce(
                state, _grid(), pax_registry, "p1", [ProductionOrder("destroyer", 1)],
                adjacent=[production.AdjacentPlacement("000", "destroyer", 1)],
            )


def test_pax_integrated_economy_adjacent_fighter_ignores_the_destination_capacity(
    pax_registry: StaticDataRegistry,
) -> None:
    """The adjacent placement is a placement, not an end-of-action capacity check.

    The destination (the true home here) holds a fighter with no carrier: capacity is checked
    for the producing system by the action's own step, never for the destination of a fresh
    placement (T-0225 check, no code change).
    """
    state = _ie_treated_dock_state()
    with bound_registry(pax_registry):
        out = production.produce(
            state, _grid(), pax_registry, "p1", [ProductionOrder("fighter", 1)],
            adjacent=[production.AdjacentPlacement("000", "fighter", 1)],
        )
    assert out.systems["000"].space_units["p1"]["fighter"] == 2


def test_pax_integrated_economy_adjacent_ship_respects_the_blockade(
    pax_registry: StaticDataRegistry,
) -> None:
    """A placement follows the production rules of the target system: an enemy ship blockades it."""
    state = _ie_production_state()
    state.systems["101"].space_units["p2"] = {"cruiser": 1}
    with bound_registry(pax_registry):
        assert production.is_blockaded(state, "p1", "101") is True
        with pytest.raises(ValueError, match="blockade"):
            production.produce(
                state, _grid(), pax_registry, "p1", [ProductionOrder("destroyer", 1)],
                adjacent=[production.AdjacentPlacement("101", "destroyer", 1)],
            )
        # A ground force is not a ship: the blockade does not stop it (a planet of ours there).
        state.systems["101"].planet_owners["andeara"] = "p1"
        out = production.produce(
            state, _grid(), pax_registry, "p1", [ProductionOrder("infantry", 1, zone="wellon")],
            adjacent=[production.AdjacentPlacement("101", "infantry", 1, zone="andeara")],
        )
    assert out.systems["101"].planet_units["andeara"]["p1"] == {"infantry": 1}


def test_pax_integrated_economy_view_offers_adjacent_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    """The production window gets the allowance and the systems it may place into."""
    state = _ie_production_state()
    state.players["p1"].faction = "sol"
    state.decks.content_set = "pax-1.0"
    client = _api_client(state, pax_registry)
    client.app.state.ctx.set_map(_grid())  # 000 and 101 are adjacent on this map
    view = client.get("/tactical/production/view").json()
    assert view["integratedEconomy"] == {
        "allowance": 1,
        "placed": 0,
        "destinations": [{"position": "101", "planets": []}],
    }
    response = client.post(
        "/tactical/produce",
        json={
            "faction": "sol",
            "orders": [{"baseType": "destroyer", "count": 1}],
            "adjacent": [{"position": "101", "baseType": "destroyer", "count": 1}],
        },
    )
    assert response.status_code == 200, response.text
    after = response.json()["state"]
    assert after["systems"]["101"]["space_units"]["p1"]["destroyer"] == 1
    # The allowance is per PRODUCTION use: the next order knows what this one already sent, so the
    # window starts it with `allowance - placed` = 0 and offers no refused line (T-0231).
    next_view = client.get("/tactical/production/view").json()["integratedEconomy"]
    assert next_view["allowance"] == 1 and next_view["placed"] == 1


# ============================================================================== Fleet Logistics


def _fl_state(seed: int) -> GameState:
    return _state(
        {
            "000": SystemState(
                position="000", system_id="19", space_units={"p1": {"cruiser": 1}}
            ),
            "101": SystemState(
                position="101", system_id="102", space_units={"p1": {"destroyer": 1}}
            ),
        },
        seed=seed,
        trade_goods=2,
    )


def _fl_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "fl")


def _fl_act(game: PaxGame) -> GameState:
    with _bound_grid(game):
        inputs_fn = rules_hooks.inputs_for("technologies:fl")
        inputs = inputs_fn(game.state, game.registry, "p1") if inputs_fn is not None else []
        options = inputs[0].get("options", []) if inputs else []
        if options:
            move = next(
                option for option in options
                if option["value"] == "000|cruiser|101"
            )
            technology_abilities.run_action_effect(
                game.state, game.registry, "p1", "fl",
                {"move": move["value"], "planets": [],
                 "trade_goods": int(move["meta"]["cost"])},
            )
    return game.state


def _fl_result(run: PaxRun) -> tuple[int, int]:
    moved = run.after.systems["101"].space_units.get("p1", {}).get("cruiser", 0)
    return int(moved), int(run.after.players["p1"].trade_goods)


def _fl_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:fl",
        setup=_fl_setup,
        act=_fl_act,
        expect_official=lambda run: _check(
            _fl_result(run) == (0, 2),
            "official Fleet Logistics: no ACTION move",
        ),
        expect_pax=lambda run: _check(
            _fl_result(run) == (1, 1)  # cruiser (cost 2) moves for 1 resource
            and run.entry is not None
            and _has_fact(run, "tech_exhausted", "fl"),
            "PAX Fleet Logistics: move a ship for half its cost",
        ),
        outcome=_fl_result,
        label="component-action:fl",
        visible=True,
    )


# ====================================================================================== X-89


def _x89_state(seed: int) -> GameState:
    system = _wellon_system("000", {"p1": {"infantry": 1}, "p2": {"infantry": 3}})
    return _state({"000": system}, seed=seed)


def _x89_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "x89c4")


def _x89_act(game: PaxGame) -> GameState:
    unit_ops.remove_units(
        game.state, game.state.systems["000"], "wellon", "p2", "infantry", 1,
        unit_ops.UnitCause.DESTROYED,
    )
    offers = [o for o in game.state.pending_offers if o.player_id == "p1"]
    if offers:
        return triggers.accept_offer(game.state, "p1", offers[0].id, {})
    return game.state


def _x89_remaining(run: PaxRun) -> int:
    units = run.after.systems["000"].planet_units.get("wellon", {}).get("p2", {})
    return int(units.get("infantry", 0))


def _x89_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:x89c4",
        setup=_x89_setup,
        act=_x89_act,
        expect_official=lambda run: _check(
            _x89_remaining(run) == 2,
            "official X-89: double bombardment/ground hits, no follow-up destruction",
        ),
        expect_pax=lambda run: _check(
            _x89_remaining(run) == 0
            and "x89c4" in run.after.players["p1"].exhausted_technologies,
            "PAX X-89: destroy all remaining ground forces on the planet",
        ),
        outcome=_x89_remaining,
        label="offer:accept:of1",
        visible=True,
    )


# ============================================================================ Hyper Metabolism


def _hm_state(seed: int) -> GameState:
    return _state({"000": SystemState(position="000", system_id="19")}, seed=seed)


def _hm_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "hm")


def _hm_act(game: PaxGame) -> GameState:
    triggers.fire(
        game.state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"}
    )
    offers = [o for o in game.state.pending_offers if o.player_id == "p1"]
    if offers:
        return triggers.accept_offer(game.state, "p1", offers[0].id, {"pool": "tactical"})
    return game.state


def _hm_result(run: PaxRun) -> tuple[int, bool]:
    return (
        int(run.after.players["p1"].tactical_cc),
        "hm" in run.after.players["p1"].exhausted_technologies,
    )


def _hm_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:hm",
        setup=_hm_setup,
        act=_hm_act,
        expect_official=lambda run: _check(
            _hm_result(run) == (3, False),
            "official Hyper Metabolism: +1 status token, no end-of-turn offer",
        ),
        expect_pax=lambda run: _check(
            _hm_result(run) == (4, True)
            and run.entry is not None
            and _has_fact(run, "tech_exhausted", "hm"),
            "PAX Hyper Metabolism: end-of-turn exhaust for 1 command token",
        ),
        outcome=_hm_result,
        label="offer:accept:of1",
        visible=True,
    )


# ===================================================================================== the cases


CASES = {
    "sdn": _sdn_case,
    "pa": _pa_case,
    "pi": _pi_case,
    "dxa": _dxa_case,
    "sr": _sr_case,
    "ie": _ie_case,
    "fl": _fl_case,
    "x89c4": _x89_case,
    "hm": _hm_case,
}

FACTORIES: dict[str, Any] = {
    "sdn": _sdn_state,
    "pa": _pa_state,
    "pi": _agenda_state,
    "dxa": _dxa_state,
    "sr": _dock_state,
    "ie": _ie_state,
    "fl": _fl_state,
    "x89c4": _x89_state,
    "hm": _hm_state,
}


@pytest.mark.parametrize("alias", sorted(CASES))
def test_pax_generic_technology_window(
    alias: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    result = run_pax_case(
        CASES[alias](), state_factory=FACTORIES[alias],
        official=registry, pax=pax_registry,
    )
    assert result.pax.mode != result.official.mode


# ================================================================================= the clauses


def test_pax_scanlink_needs_two_structures(pax_registry: StaticDataRegistry) -> None:
    state = _sdn_state(1)
    state.systems["102"].planet_units["andeara"]["p1"] = {"pds": 1}
    _techs(state, "p1", "sdn")
    with bound_registry(pax_registry):
        assert exploration.extra_draw_allowed(state, "p1", "andeara") is False


def test_pax_psychoarchaeology_respects_the_prerequisite_limit(
    pax_registry: StaticDataRegistry,
) -> None:
    """A 2-prerequisite technology needs 2 matching specialties."""
    state = _pa_state(1)
    _techs(state, "p1", "pa", "td")
    state.players["p1"].exhausted_technologies = ["td"]
    state.players["p1"].controlled_planets = ["wellon"]
    with bound_registry(pax_registry):
        info = technology_abilities.form(state, pax_registry, "p1", "pa")
    assert _option_values(info["inputs"]) == []


def test_pax_psychoarchaeology_counts_a_second_matching_specialty(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _pa_state(1)
    system = SystemState(position="102", system_id="107")  # Tiamat: CYBERNETIC x2
    system.planet_units["tiamat"] = {"p1": {"pds": 1}}
    system.planet_owners["tiamat"] = "p1"
    state.systems["102"] = system
    _techs(state, "p1", "pa", "td")
    state.players["p1"].exhausted_technologies = ["td"]  # 2 prerequisites
    state.players["p1"].controlled_planets = ["tiamat"]
    with bound_registry(pax_registry):
        info = technology_abilities.form(state, pax_registry, "p1", "pa")
    assert _option_values(info["inputs"]) == ["tiamat|td"]


def test_pax_predictive_votes_are_structures_and_ready_on_a_win(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(agenda_phase, "PAUSE_BEFORE_RESOLUTION_ALWAYS", False)
    state = _agenda_state(1)
    with bound_registry(pax_registry):
        revealed = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        revealed = agenda_phase.abstain(revealed, pax_registry, "p3")
        revealed = agenda_phase.cast_vote(
            revealed, pax_registry, "p1", "for", [], use_predictive=True
        )
        assert revealed.players["p1"].exhausted_technologies == ["pi"]
        out = agenda_phase.abstain(revealed, pax_registry, "p2")  # speaker last
    assert out.agenda is not None
    assert out.agenda.resolved_outcome == "for"
    assert "pi" not in out.players["p1"].exhausted_technologies


def test_pax_predictive_stays_exhausted_on_a_losing_outcome(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(agenda_phase, "PAUSE_BEFORE_RESOLUTION_ALWAYS", False)
    state = _agenda_state(1)
    with bound_registry(pax_registry):
        revealed = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        revealed = agenda_phase.abstain(revealed, pax_registry, "p3")
        revealed = agenda_phase.cast_vote(
            revealed, pax_registry, "p1", "for", [], use_predictive=True
        )
        # The speaker votes last with more votes against: p1's outcome loses.
        out = agenda_phase.cast_vote(revealed, pax_registry, "p2", "against", ["accoen"])
    assert out.agenda is not None
    assert out.agenda.resolved_outcome == "against"
    assert "pi" in out.players["p1"].exhausted_technologies


def test_pax_predictive_needs_a_structure(pax_registry: StaticDataRegistry) -> None:
    state = _agenda_state(1, structures=0)
    with bound_registry(pax_registry):
        assert agenda_phase.predictive_ready(state, "p1", pax_registry) is False
        assert agenda_phase.predictive_votes(state, pax_registry, "p1") == 0


def test_pax_dacxive_resolves_once_per_planet_in_an_action(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _dxa_state(1)
    _techs(state, "p1", "dxa")
    state.players["p1"].actions_this_turn = 1
    state.players["p1"].took_action_this_turn = True
    with bound_registry(pax_registry):
        unit_ops.remove_units(
            state, state.systems["000"], "wellon", "p1", "infantry", 1,
            unit_ops.UnitCause.DESTROYED,
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        accepted = triggers.accept_offer(state, "p1", offer.id, {})
        accepted.systems["000"].planet_units.setdefault("wellon", {}).setdefault(
            "p1", {}
        )["infantry"] = 1
        unit_ops.remove_units(
            accepted, accepted.systems["000"], "wellon", "p1", "infantry", 1,
            unit_ops.UnitCause.DESTROYED,
        )
    assert not [o for o in accepted.pending_offers if o.player_id == "p1"]


def test_pax_dacxive_win_clause_shares_the_planet_limit(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _dxa_state(1)
    _techs(state, "p1", "dxa")
    state.players["p1"].actions_this_turn = 1
    state.players["p1"].took_action_this_turn = True
    with bound_registry(pax_registry):
        unit_ops.remove_units(
            state, state.systems["000"], "wellon", "p1", "infantry", 1,
            unit_ops.UnitCause.DESTROYED,
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        accepted = triggers.accept_offer(state, "p1", offer.id, {})
        triggers.fire(
            accepted, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "winner": "p1", "kind": "ground",
                 "position": "000", "planet": "wellon"},
        )
    assert not [o for o in accepted.pending_offers if o.player_id == "p1"]


def test_pax_sling_relay_doubles_the_cost_only_for_an_adjacent_placement(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _dock_state(1)
    _techs(state, "p1", "sr")
    with bound_registry(pax_registry), _grid_bound(_grid()):
        at_dock = technology_abilities.form(state, pax_registry, "p1", "sr")
        assert _option_values(at_dock["inputs"]) == ["000", "000>101"]
        # No adjacent system with the player's units: the doubled option disappears.
        state.systems["101"].space_units = {}
        alone = technology_abilities.form(state, pax_registry, "p1", "sr")
    assert _option_values(alone["inputs"]) == ["000"]


def test_pax_sling_relay_adjacent_placement_needs_a_dock_system(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _dock_state(1)
    _techs(state, "p1", "sr")
    with bound_registry(pax_registry), _grid_bound(_grid()):
        info = technology_abilities.form(state, pax_registry, "p1", "sr")
        # Only a dock system, optionally with an adjacent placement marker: no reverse move.
        assert "101>000" not in _option_values(info["inputs"])


@contextmanager
def _grid_bound(grid: HexGrid) -> Iterator[None]:
    previous = board_graph._PROVIDER  # noqa: SLF001
    board_graph.bind_grid_provider(lambda: grid)
    try:
        yield
    finally:
        board_graph.bind_grid_provider(previous)


def test_pax_fleet_logistics_cost_is_half_rounded_up(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _fl_state(1)
    _techs(state, "p1", "fl")
    with bound_registry(pax_registry), _grid_bound(_grid()):
        info = technology_abilities.form(state, pax_registry, "p1", "fl")
        costs = {
            option["value"]: option["meta"]["cost"]
            for option in info["inputs"][0]["options"]
        }
    assert costs["000|cruiser|101"] == 1  # cost 2 -> 1
    assert costs["101|destroyer|000"] == 1  # cost 1 -> 1


def test_pax_fleet_logistics_skips_a_system_with_your_command_token(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _fl_state(1)
    _techs(state, "p1", "fl")
    state.systems["000"].command_tokens = ["p1"]
    with bound_registry(pax_registry), _grid_bound(_grid()):
        info = technology_abilities.form(state, pax_registry, "p1", "fl")
    assert "000|cruiser|101" not in _option_values(info["inputs"])


def test_pax_x89_needs_the_active_players_tactical_action(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _x89_state(1)
    _techs(state, "p1", "x89c4")
    state.active_player_id = "p2"
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "base_type": "infantry", "zone": "wellon",
                 "position": "000", "count": 1},
        )
    assert not [o for o in state.pending_offers if o.player_id == "p1"]


def _x89_ground_combat_state(
    seed: int,
    *,
    mine: dict[str, int] | None = None,
    hits: int = 3,
    card_hits: int = 0,
) -> GameState:
    """p1 has ground forces on Wellon and covers ``hits`` ground-combat hits; p2 has 1 infantry."""
    units = dict(mine or {"infantry": 3})
    system = _wellon_system("000", {"p1": units, "p2": {"infantry": 1}})
    state = _state({"000": system}, seed=seed)
    _techs(state, "p1", "x89c4")
    state.active_system = "000"
    combat = ActiveCombat(
        kind="ground", position="000", planet="wellon", attacker="p1", defender="p2"
    )
    combat.step = CombatStep.ROLL
    combat.pending_hits = {"p1": hits}
    if card_hits:
        combat.card_hits = {"p1": card_hits}
    state.active_combat = combat
    return state


def test_pax_x89_half_of_the_destroyed_ground_forces_survive(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _x89_ground_combat_state(1)
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        state = battle._open_assign(state, grid, pax_registry)
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        state = offers.accept(state, grid, pax_registry, "p1", offer.id)
        # ceil(3 / 2) = 2 units are not destroyed: 1 hit is left to assign.
        assert battle.required_hits(state, grid, pax_registry, "p1") == 1
        state = battle.assign_combat_hits(
            state, grid, pax_registry, "p1",
            sustain={}, destroy={"infantry": 1}, destroy_damaged={},
        )
    assert state.systems["000"].planet_units["wellon"]["p1"]["infantry"] == 2
    assert "x89c4" in state.players["p1"].exhausted_technologies


def test_pax_x89_does_not_offer_when_sustain_can_cancel_every_hit(
    pax_registry: StaticDataRegistry,
) -> None:
    """1 mech, 1 hit: the mech can use SUSTAIN DAMAGE, so no ground force would be destroyed."""
    state = _x89_ground_combat_state(1, mine={"mech": 1}, hits=1)
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        state = battle._open_assign(state, grid, pax_registry)
    assert not [o for o in state.pending_offers if "X-89" in o.label]
    assert state.pending_window is not None
    assert state.players["p1"].exhausted_technologies == []


def test_pax_x89_mixed_ground_forces_count_the_real_losses(
    pax_registry: StaticDataRegistry,
) -> None:
    """1 mech + 2 infantry, 3 hits: the mech's SUSTAIN DAMAGE leaves 2 real losses (ceil 2 / 2 = 1
    survives), so 1 infantry is destroyed and the mech ends damaged."""
    state = _x89_ground_combat_state(1, mine={"mech": 1, "infantry": 2}, hits=3)
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        state = battle._open_assign(state, grid, pax_registry)
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        state = offers.accept(state, grid, pax_registry, "p1", offer.id)
        state = battle.assign_combat_hits(
            state, grid, pax_registry, "p1",
            sustain={"mech": 1}, destroy={"infantry": 1}, destroy_damaged={},
        )
    planet = state.systems["000"]
    assert planet.planet_units["wellon"]["p1"]["infantry"] == 1
    assert damage.damaged_count(planet, "wellon", "p1", "mech") == 1
    assert "x89c4" in state.players["p1"].exhausted_technologies


def test_pax_x89_keeps_card_hits_within_the_pending_hits(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _x89_ground_combat_state(1, hits=3, card_hits=2)
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        state = battle._open_assign(state, grid, pax_registry)
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        state = offers.accept(state, grid, pax_registry, "p1", offer.id)
    combat = state.active_combat
    assert combat is not None
    assert combat.pending_hits["p1"] == 1
    assert combat.card_hits["p1"] <= combat.pending_hits["p1"]


def test_official_x89_has_no_destruction_prevention_offer(
    registry: StaticDataRegistry,
) -> None:
    state = _x89_ground_combat_state(1)
    grid = _grid()
    with bound_registry(registry), _grid_bound(grid):
        state = battle._open_assign(state, grid, registry)
    assert not [o for o in state.pending_offers if "X-89" in o.label]
    assert state.pending_window is not None


def _x89_deferred_state(seed: int = 1) -> GameState:
    """p1 owns X-89 and would lose 4 infantry from one planned destruction on Wellon."""
    system = _wellon_system("000", {"p1": {"infantry": 4}, "p2": {"infantry": 1}})
    state = _state({"000": system}, seed=seed)
    _techs(state, "p1", "x89c4")
    return state


@pax_ruling("C_technology/x-89-bacterial-weapon/3")
def test_pax_x89_deferred_destruction_pauses_and_keeps_the_owners_picks(
    pax_registry: StaticDataRegistry,
) -> None:
    """The one destruction point (T-0226a): a planned removal waits for the owner's form.

    ``destruction.destroy`` removes nothing while the offer waits (the units "would be"
    destroyed), the owner picks ceil(4 / 2) survivors through the offer's ``multi`` form, and only
    then the real (reduced) ``unit_ops.remove_units`` runs - one Activity fact names the rescue.
    """
    from src.core import activity, destruction

    state = _x89_deferred_state()
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        before = state.clone()
        deferred = destruction.destroy(state, "000", "wellon", "p1", {"infantry": 4})
        assert deferred
        assert state.pending_destruction is not None
        assert state.systems["000"].planet_units["wellon"]["p1"]["infantry"] == 4
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        view = offers.offer_view(state, pax_registry, offer)
        (form,) = view["inputs"]
        assert form["kind"] == "multi" and (form["min"], form["max"]) == (2, 2)
        picks = [option["value"] for option in form["options"]][:2]
        accepted = offers.accept(
            state, grid, pax_registry, "p1", offer.id, {"survivors": picks}
        )
        entry = activity.derive_activity("offer:accept:of1", before, accepted)
    assert accepted.pending_destruction is None
    assert accepted.systems["000"].planet_units["wellon"]["p1"]["infantry"] == 2
    assert "x89c4" in accepted.players["p1"].exhausted_technologies
    assert entry is not None
    saved = [f for f in entry.facts if f.type == "destruction_prevented"]
    assert len(saved) == 1
    assert (saved[0].player_id, saved[0].value, saved[0].delta) == ("p1", "wellon", 2)


def test_pax_x89_deferred_destruction_declined_removes_every_planned_unit(
    pax_registry: StaticDataRegistry,
) -> None:
    """Declining (or no owner of such a card) destroys the whole plan."""
    from src.core import destruction

    state = _x89_deferred_state()
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        assert destruction.destroy(state, "000", "wellon", "p1", {"infantry": 4})
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        declined = offers.decline(state, grid, pax_registry, "p1", offer.id)
        # A player without the card never pauses: the site removes the whole plan at once.
        other = _x89_deferred_state()
        _techs(other, "p1")
        assert not destruction.destroy(other, "000", "wellon", "p1", {"infantry": 2})
    assert declined.pending_destruction is None
    assert (
        declined.systems["000"].planet_units["wellon"].get("p1", {}).get("infantry", 0) == 0
    )
    assert "x89c4" not in declined.players["p1"].exhausted_technologies
    assert other.systems["000"].planet_units["wellon"]["p1"]["infantry"] == 2


def test_pax_x89_survivor_form_names_each_units_state(pax_registry: StaticDataRegistry) -> None:
    """The plan keeps the four unit states, so the form and the removal name the real units.

    A count plus separate galvanized/damaged totals cannot tell one plain + one ``both`` (a unit
    that is galvanized AND damaged) from two single-state units (T-0226 review, finding 2).
    """
    system = _wellon_system("000", {"p1": {"infantry": 4}, "p2": {"infantry": 1}})
    state = _state({"000": system}, seed=1)
    _techs(state, "p1", "x89c4")
    unit_states.write(
        state.systems["000"], "wellon", "p1", "infantry",
        unit_states.States(plain=1, damaged=1, galvanized=1, both=1),
    )
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        assert destruction.destroy(state, "000", "wellon", "p1", {"infantry": 4})
        paused = state.pending_destruction
        assert paused is not None
        assert paused.losses[0].model_dump() == {
            "base_type": "infantry", "plain": 1, "damaged": 1, "galvanized": 1, "both": 1,
        }
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        (form,) = offers.offer_view(state, pax_registry, offer)["inputs"]
        assert [option["label"] for option in form["options"]] == [
            "Infantry I",
            "Infantry I (damaged)",
            "Infantry I (galvanized)",
            "Infantry I (galvanized, damaged)",
        ]
        # Keep the plain unit and the galvanized+damaged one: the other two are destroyed.
        picks = [form["options"][0]["value"], form["options"][3]["value"]]
        accepted = offers.accept(
            state, grid, pax_registry, "p1", offer.id, {"survivors": picks}
        )
    left = unit_states.read(accepted.systems["000"], "wellon", "p1", "infantry")
    assert left == unit_states.States(plain=1, both=1)


_SAVE_CONTINUATION: list[str] = []


@destruction.register_continuation("test_save_reload")
def _save_reload_continuation(
    state: GameState,
    _grid: HexGrid,
    _registry: StaticDataRegistry,
    resume: Mapping[str, Any],
) -> GameState:
    """Test continuation: proves the tag and its data survive a save (T-0226 review, finding 3)."""
    _SAVE_CONTINUATION.append(str(resume.get("mark") or ""))
    return state


def test_pax_x89_pending_destruction_survives_a_save_and_the_continuation_runs(
    pax_registry: StaticDataRegistry,
) -> None:
    """A save keeps the pause, the planned units and the continuation tag.

    After the reload the offer vanishes without an answer (elimination, a phase skip): the step
    settle path (``destruction.settle``) applies the plan and runs the continuation by its tag.
    """
    state = _x89_deferred_state()
    with bound_registry(pax_registry):
        assert destruction.destroy(
            state, "000", "wellon", "p1", {"infantry": 4},
            resume={"tag": "test_save_reload", "mark": "after-reload"},
        )
        reloaded = GameState.model_validate_json(state.model_dump_json())
        assert reloaded.pending_destruction is not None
        assert reloaded.pending_destruction.resume["tag"] == "test_save_reload"
        assert reloaded.pending_destruction.losses[0].count == 4
        assert reloaded.systems["000"].planet_units["wellon"]["p1"]["infantry"] == 4
        triggers.drop_all_offers(reloaded)  # no answer will ever come
        released = destruction.settle(reloaded, pax_registry)
    assert released.pending_destruction is None
    assert (
        released.systems["000"].planet_units["wellon"].get("p1", {}).get("infantry", 0) == 0
    )
    assert _SAVE_CONTINUATION == ["after-reload"]


# ================================================ T-0238: action cards and relics ask the point

_X89_PLAGUE_INFANTRY = 12


def _x89_plague_state(
    seed: int,
    *,
    in_hand: bool = False,
    step: TacticalStep | None = TacticalStep.INVASION,
) -> tuple[GameState, int]:
    """p2 controls Wellon with 12 infantry and owns X-89; returns the state and Plague's hits."""
    from src.core.dice import DIE_SIDES, next_rng

    system = _wellon_system("000", {"p2": {"infantry": _X89_PLAGUE_INFANTRY}})
    system.planet_owners["wellon"] = "p2"
    state = _state({"000": system}, seed=seed, step=step)
    _techs(state, "p2", "x89c4")
    if in_hand:
        state.players["p1"].private.action_cards = ["plague"]
    rng = next_rng(state.clone())
    hits = sum(
        1 for _ in range(_X89_PLAGUE_INFANTRY) if rng.randint(1, DIE_SIDES) >= 6
    )
    return state, hits


def _x89_unstable_state(infantry: int = 6) -> GameState:
    """p2 controls the hazardous planet Abyz with ``infantry`` and owns X-89."""
    system = SystemState(position="000", system_id="19")
    system.planet_owners = {"abyz": "p2"}
    system.planet_units = {"abyz": {"p2": {"infantry": infantry}}}
    state = _state({"000": system})
    _techs(state, "p2", "x89c4")
    return state


def _x89_converter_state(infantry: int = 4) -> GameState:
    """p2 holds Wellon with ``infantry`` and a PDS; p1 owns the Stellar Converter relic."""
    system = _wellon_system("000", {"p2": {"infantry": infantry, "pds": 1}})
    system.planet_owners["wellon"] = "p2"
    state = _state({"000": system})
    _techs(state, "p2", "x89c4")
    state.players["p1"].relics = ["stellarconverter"]
    return state


def _x89_form(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> tuple[Any, dict[str, Any]]:
    """The waiting X-89 offer and its ``multi`` survivors form."""
    offer = next(o for o in state.pending_offers if "X-89" in o.label)
    (form,) = offers.offer_view(state, registry, offer)["inputs"]
    return offer, form


def test_pax_x89_plague_offer_saves_the_owners_chosen_half(
    pax_registry: StaticDataRegistry,
) -> None:
    """Plague (action card) asks the destruction point before the infantry leave (T-0238)."""
    for seed in range(1, 40):
        state, destroyed = _x89_plague_state(seed)
        if 2 <= destroyed < _X89_PLAGUE_INFANTRY:
            break
    else:  # pragma: no cover - the dice pool is wide enough
        pytest.fail("no seed gives Plague a meaningful number of hits")
    effect = rules_hooks.effect_for("action_cards:plague")
    assert effect is not None
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        effect(state, pax_registry, "p1", {"planet": "wellon"})
        assert state.pending_destruction is not None
        assert (
            state.systems["000"].planet_units["wellon"]["p2"]["infantry"]
            == _X89_PLAGUE_INFANTRY
        )  # the units "would be" destroyed only
        offer, form = _x89_form(state, pax_registry, "p2")
        saved = -(-destroyed // 2)
        assert (form["kind"], form["min"], form["max"]) == ("multi", saved, saved)
        picks = [option["value"] for option in form["options"]][:saved]
        accepted = offers.accept(state, grid, pax_registry, "p2", offer.id, {"survivors": picks})
    assert accepted.pending_destruction is None
    assert (
        accepted.systems["000"].planet_units["wellon"]["p2"]["infantry"]
        == _X89_PLAGUE_INFANTRY - destroyed + saved
    )
    # The dice summary is rewritten after the answer (the roll happened before it).
    assert accepted.table_roll is not None
    assert (
        accepted.table_roll["summary"]
        == f"{destroyed - saved} of {_X89_PLAGUE_INFANTRY} infantry destroyed."
    )
    assert "x89c4" in accepted.players["p2"].exhausted_technologies


def test_pax_x89_plague_declined_destroys_every_hit(pax_registry: StaticDataRegistry) -> None:
    for seed in range(1, 40):
        state, destroyed = _x89_plague_state(seed)
        if 2 <= destroyed < _X89_PLAGUE_INFANTRY:
            break
    else:  # pragma: no cover
        pytest.fail("no seed gives Plague a meaningful number of hits")
    effect = rules_hooks.effect_for("action_cards:plague")
    assert effect is not None
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        effect(state, pax_registry, "p1", {"planet": "wellon"})
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        declined = offers.decline(state, grid, pax_registry, "p2", offer.id)
    assert declined.pending_destruction is None
    assert (
        declined.systems["000"].planet_units["wellon"]["p2"]["infantry"]
        == _X89_PLAGUE_INFANTRY - destroyed
    )
    assert declined.table_roll is not None
    assert (
        declined.table_roll["summary"]
        == f"{destroyed} of {_X89_PLAGUE_INFANTRY} infantry destroyed."
    )
    assert "x89c4" not in declined.players["p2"].exhausted_technologies


def test_pax_x89_unstable_planet_offer_saves_the_owners_chosen_half(
    pax_registry: StaticDataRegistry,
) -> None:
    """Unstable Planet (action card) asks the point for its up-to-3 infantry (T-0238)."""
    state = _x89_unstable_state()
    effect = rules_hooks.effect_for("action_cards:unstable")
    assert effect is not None
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        effect(state, pax_registry, "p1", {"planet": "abyz", "count": 3})
        assert state.pending_destruction is not None
        offer, form = _x89_form(state, pax_registry, "p2")
        assert (form["min"], form["max"]) == (2, 2)  # ceil(3 / 2)
        picks = [option["value"] for option in form["options"]][:2]
        accepted = offers.accept(state, grid, pax_registry, "p2", offer.id, {"survivors": picks})
    assert accepted.pending_destruction is None
    assert accepted.systems["000"].planet_units["abyz"]["p2"]["infantry"] == 6 - 3 + 2
    assert accepted.players["p2"].exhausted_planets == ["abyz"]
    assert "x89c4" in accepted.players["p2"].exhausted_technologies


def test_pax_x89_unstable_planet_declined_destroys_every_infantry(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _x89_unstable_state()
    effect = rules_hooks.effect_for("action_cards:unstable")
    assert effect is not None
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        effect(state, pax_registry, "p1", {"planet": "abyz", "count": 3})
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        declined = offers.decline(state, grid, pax_registry, "p2", offer.id)
    assert declined.systems["000"].planet_units["abyz"]["p2"]["infantry"] == 3
    assert "x89c4" not in declined.players["p2"].exhausted_technologies


def test_pax_x89_stellar_converter_removing_the_planet_does_not_offer(
    pax_registry: StaticDataRegistry,
) -> None:
    """The relic removes the planet in the same effect, so X-89 is not asked at all.

    The orchestrator decision (T-0238 review): no survivor could stay on a planet that leaves
    the game, so the site passes ``planet_removed`` and every unit is really destroyed.
    """
    from src.core import activity
    from src.core.hooks import relics_actions

    state = _x89_converter_state()
    with bound_registry(pax_registry), _grid_bound(_grid()):
        before = state.clone()
        relics_actions.destroy_planet(state, pax_registry, "wellon")
        entry = activity.derive_activity("relic:play:p1:stellarconverter", before, state)
    assert not [o for o in state.pending_offers if "X-89" in o.label]
    assert state.pending_destruction is None
    assert "wellon" in state.systems["000"].destroyed_planets
    assert "wellon" not in state.systems["000"].planet_units
    assert "x89c4" not in state.players["p2"].exhausted_technologies
    assert entry is not None
    assert not [f for f in entry.facts if f.type == "destruction_prevented"]
    assert ("planet_destroyed", "wellon") in {(f.type, f.value) for f in entry.facts}


def test_pax_x89_second_destroy_while_a_pause_waits_fails_loudly(
    pax_registry: StaticDataRegistry,
) -> None:
    """One ``pending_destruction`` record: a second plan must not overwrite the waiting one."""
    from src.core import destruction

    state = _x89_deferred_state()
    with bound_registry(pax_registry), _grid_bound(_grid()):
        assert destruction.destroy(state, "000", "wellon", "p1", {"infantry": 2})
        assert state.pending_destruction is not None
        with pytest.raises(ValueError, match="already waiting"):
            destruction.destroy(state, "000", "wellon", "p1", {"infantry": 2})
    assert state.pending_destruction is not None


def test_pax_x89_paused_plan_removes_the_same_count_from_the_closest_states(
    pax_registry: StaticDataRegistry,
) -> None:
    """The board changed while the offer waited: the count still leaves, not only exact states."""
    from src.core import damage, destruction

    state = _x89_deferred_state()  # 4 undamaged infantry
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        assert destruction.destroy(state, "000", "wellon", "p1", {"infantry": 4})
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        # While the offer waits, 2 of the planned undamaged units become damaged.
        damage.set_damaged(state.systems["000"], "wellon", "p1", "infantry", 2)
        declined = offers.decline(state, grid, pax_registry, "p1", offer.id)
    assert (
        declined.systems["000"].planet_units["wellon"].get("p1", {}).get("infantry", 0) == 0
    )


def test_pax_x89_action_card_tail_sees_the_units_while_the_offer_waits(
    pax_registry: StaticDataRegistry,
) -> None:
    """The card's tail (``COMPONENT_ACTION/AFTER``) fires while the offer waits.

    That is the intended "would be destroyed" timing: a trigger at the tail still sees the
    ground forces on the board, and the pause resolves afterwards.
    """
    from src.core import action_cards, rules_hooks
    from src.core.game_events import GameEvent, Moment

    seen: list[int] = []

    def probe(state: GameState, player_id: str, _ctx: Any) -> None:
        system = state.systems.get("000")
        seen.append(
            int(system.planet_units.get("wellon", {}).get("p2", {}).get("infantry", 0))
            if system is not None
            else -1
        )

    rules_hooks.on_event(
        GameEvent.COMPONENT_ACTION, Moment.AFTER,
        rules_hooks.HookSource(rules_hooks.SOURCE_AGENDA, "t0238_probe"),
        condition=lambda s, pid, ctx: (
            s.players.get(pid) is not None
            and s.players[pid].display_name == "t0238-probe"
            and ctx.get("component") == "plague"
        ),
    )(probe)
    for seed in range(1, 40):
        state, destroyed = _x89_plague_state(seed, in_hand=True, step=None)
        if 2 <= destroyed < _X89_PLAGUE_INFANTRY:
            break
    else:  # pragma: no cover - the dice pool is wide enough
        pytest.fail("no seed gives Plague a meaningful number of hits")
    state.players["p1"].display_name = "t0238-probe"
    state.decks.agenda_laws["t0238_probe"] = "for"
    with bound_registry(pax_registry), _grid_bound(_grid()):
        after, implemented = action_cards.play_action_card(
            state, pax_registry, "p1", "plague", {"planet": "wellon"}
        )
    assert implemented
    assert seen == [_X89_PLAGUE_INFANTRY]  # the tail saw them still on the board
    assert after.pending_destruction is not None
    assert (
        after.systems["000"].planet_units["wellon"]["p2"]["infantry"]
        == _X89_PLAGUE_INFANTRY
    )


def test_pax_x89_paused_destruction_is_released_when_the_offer_disappears(
    pax_registry: StaticDataRegistry,
) -> None:
    """Owner eliminated mid-pause: ``step_settle`` applies the plan instead of holding units."""
    from src.core import destruction, step_settle

    state = _x89_deferred_state()
    with bound_registry(pax_registry), _grid_bound(_grid()):
        assert destruction.destroy(state, "000", "wellon", "p1", {"infantry": 4})
        assert state.pending_destruction is not None
        triggers.drop_player_offers(state, "p1")  # the owner is eliminated while it waits
        after = step_settle.settle_step(state, pax_registry, now=0.0, label="test")
    assert after.pending_destruction is None
    assert after.systems["000"].planet_units["wellon"].get("p1", {}).get("infantry", 0) == 0
    assert "x89c4" not in after.players["p1"].exhausted_technologies


def test_pax_x89_direct_hit_keeps_the_exact_ground_force(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0240: PAX Direct Hit names ONE ground force; its owner's X-89 keeps that exact unit.

    The plan carries the unit's state (the damaged one), so the answer cannot kill an undamaged
    unit of the same type instead: declining destroys it, accepting keeps it (damaged).
    """
    from src.core import action_cards, invasion
    from tests.test_pax_action_cards import _defended_landing

    def played() -> tuple[GameState, Any, Any]:
        state, grid = _defended_landing(pax_registry, {"maaluuk": {"mech": 2}})
        state.decks.content_set = "pax-1.0"
        state.players["p1"].technologies = ["x89c4"]
        hit = invasion.assign_defense_hits(
            state, grid, pax_registry, "maaluuk",
            sustain={"mech": 1}, destroy={}, destroy_damaged={},
        )
        hit.players["p2"].private.action_cards = ["dh1"]
        after, implemented = action_cards.play_action_card(
            hit, pax_registry, "p2", "dh1", {"ship": "mech"}
        )
        assert implemented
        offer = next(o for o in after.pending_offers if "X-89" in o.label)
        (form,) = offers.offer_view(after, pax_registry, offer)["inputs"]
        assert (form["min"], form["max"]) == (1, 1)
        return after, grid, (offer, form)

    with bound_registry(pax_registry):
        work, grid, (offer, form) = played()
        assert work.systems["000"].planet_units["maaluuk"]["p1"]["mech"] == 2
        assert form["options"][0]["label"].endswith("(damaged)"), "the exact drained unit"
        accepted = offers.accept(
            work, grid, pax_registry, "p1", offer.id,
            {"survivors": [form["options"][0]["value"]]},
        )
        declined_work, declined_grid, (declined_offer, _form) = played()
        declined = offers.decline(
            declined_work, declined_grid, pax_registry, "p1", declined_offer.id
        )
    assert accepted.pending_destruction is None
    assert accepted.systems["000"].planet_units["maaluuk"]["p1"]["mech"] == 2
    assert accepted.systems["000"].damaged_units["maaluuk"]["p1"]["mech"] == 1
    # The DAMAGED mech left, not an undamaged one of the same type (the plan is that exact unit).
    assert declined.systems["000"].planet_units["maaluuk"]["p1"]["mech"] == 1
    assert "p1" not in declined.systems["000"].damaged_units.get("maaluuk", {})


@pax_ruling("C_technology/x-89-bacterial-weapon/4")
def test_pax_x89_counts_a_hel_titan_pds_as_a_ground_force(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0240: a structure-ground-force (Hel-Titan PDS) is a ground force at the point too (62.18).

    The owner's PDS is the only unit on the planet; without the one classification the point would
    not offer (infantry/mechs only), so the offer itself is the assertion.
    """
    system = _wellon_system("000", {"p1": {"pds": 2}})
    state = _state({"000": system})
    state.players["p1"].faction = "titans"
    _techs(state, "p1", "x89c4")
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        assert destruction.destroy(state, "000", "wellon", "p1", {"pds": 2})
        offer = next(o for o in state.pending_offers if "X-89" in o.label)
        (form,) = offers.offer_view(state, pax_registry, offer)["inputs"]
        assert (form["min"], form["max"]) == (1, 1)  # ceil(2 / 2)
        done = offers.accept(
            state, grid, pax_registry, "p1", offer.id,
            {"survivors": [form["options"][0]["value"]]},
        )
    assert done.systems["000"].planet_units["wellon"]["p1"]["pds"] == 1


def test_pax_x89_clause_one_sees_a_hel_titan_pds(pax_registry: StaticDataRegistry) -> None:
    """T-0240: destroying a structure-ground-force (Hel-Titan PDS) is a clause-1 destruction.

    The victim (p2) owns Hel-Titan II, so its PDS is a ground force; the condition and the
    "remaining ground forces" both use the one classification.
    """
    system = _wellon_system("000", {"p1": {"infantry": 1}, "p2": {"pds": 1, "infantry": 2}})
    state = _state({"000": system})
    state.players["p2"].faction = "titans"
    state.players["p2"].technologies = ["ht2"]
    _techs(state, "p1", "x89c4")
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "base_type": "pds", "zone": "wellon",
                 "position": "000", "count": 1},
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1" and "X-89" in o.label)
        done = triggers.accept_offer(state, "p1", offer.id)
    assert done.players["p1"].exhausted_technologies == ["x89c4"]
    left = done.systems["000"].planet_units["wellon"].get("p2", {})
    assert left == {}, "clause 1 destroys the rest, the PDS included"


def test_pax_x89_cripple_defenses_asks_x89_for_a_hel_titan(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0240: Cripple Defenses destroys each PDS; a Hel-Titan PDS asks the point first."""
    system = _wellon_system("000", {"p2": {"pds": 2, "infantry": 1}})
    state = _state({"000": system})
    state.players["p2"].faction = "titans"
    _techs(state, "p2", "x89c4", "ht2")
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        effect = rules_hooks.effect_for("action_cards:cripple")
        assert effect is not None
        effect(state, pax_registry, "p1", {"planet": "wellon"})
        offer = next(o for o in state.pending_offers if o.player_id == "p2" and "X-89" in o.label)
        (form,) = offers.offer_view(state, pax_registry, offer)["inputs"]
        assert (form["min"], form["max"]) == (1, 1)  # ceil(2 / 2) of the PDS
        done = offers.accept(
            state, grid, pax_registry, "p2", offer.id,
            {"survivors": [form["options"][0]["value"]]},
        )
    assert done.pending_destruction is None
    assert done.systems["000"].planet_units["wellon"]["p2"]["pds"] == 1


def test_pax_hyper_metabolism_readies_free_in_the_status_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _hedged_status_state()
    with bound_registry(pax_registry):
        assert rules_hooks.modify(
            rules_hooks.POINT_TECHNOLOGY_READY_COST, state, "p1", 0, {"technology": "hm"}
        ) == 0
        exhaust.ready_all_technologies(state, "p1")
    assert state.players["p1"].exhausted_technologies == []


def _hedged_status_state() -> GameState:
    state = _hm_state(1)
    state.phase = Phase.STATUS
    state.players["p1"].technologies = ["hm"]
    state.players["p1"].exhausted_technologies = ["hm"]
    return state


def test_pax_hyper_metabolism_ready_costs_two_influence_in_the_action_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _hm_state(1)
    state.players["p1"].technologies = ["hm"]
    state.players["p1"].exhausted_technologies = ["hm"]
    state.players["p1"].trade_goods = 2
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="costs 2 influence"):
            exhaust.ready_technology(state, "p1", "hm")
        exhaust.ready_technology(state, "p1", "hm", paid=2)
    assert state.players["p1"].exhausted_technologies == []


# ================================================================================= review fixes


def test_pax_dacxive_ignores_another_players_infantry(
    pax_registry: StaticDataRegistry,
) -> None:
    """'YOUR infantry': another player's loss on the planet must not trigger the card."""
    state = _dxa_state(1)
    _techs(state, "p1", "dxa")
    state.players["p1"].actions_this_turn = 1
    state.players["p1"].took_action_this_turn = True
    with bound_registry(pax_registry):
        unit_ops.remove_units(
            state, state.systems["000"], "wellon", "p2", "infantry", 1,
            unit_ops.UnitCause.DESTROYED,
        )
    assert not [o for o in state.pending_offers if o.player_id == "p1"]


def _two_specialty_state(techs: tuple[str, ...], exhausted: list[str]) -> GameState:
    """p1 controls two BIOTIC planets (New Albion, Neutera); HM needs both symbols."""
    system = SystemState(position="102", system_id="119")
    system.planet_owners["newalbion"] = "p1"
    system.planet_owners["neutera"] = "p1"
    state = _state({"102": system}, techs=techs, trade_goods=2)
    state.players["p1"].controlled_planets = ["newalbion", "neutera"]
    state.players["p1"].exhausted_technologies = list(exhausted)
    return state


def test_pax_psychoarchaeology_drops_an_unaffordable_hyper_metabolism(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _two_specialty_state(("pa", "hm"), ["hm"])
    state.players["p1"].exhausted_planets = ["neutera"]  # only 1 influence left to pay with
    state.players["p1"].trade_goods = 0
    with bound_registry(pax_registry):
        info = technology_abilities.form(state, pax_registry, "p1", "pa")
    assert "newalbion|hm" not in _option_values(info["inputs"])
    assert info["inputs"][0]["options"] == []


def test_pax_psychoarchaeology_pays_the_hyper_metabolism_ready_cost(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _two_specialty_state(("pa", "hm"), ["hm"])
    with bound_registry(pax_registry):
        info = technology_abilities.form(state, pax_registry, "p1", "pa")
        assert "newalbion|hm" in _option_values(info["inputs"])
        blocks = [item for item in info["inputs"] if "payment" in item]
        assert [block["payment"]["cost"] for block in blocks] == [2]
        assert "newalbion|hm" in blocks[0]["when"]["in"]
        assert blocks[0]["when"]["key"] == "target"
        out = technology_abilities.use_free_ability(
            state, pax_registry, "p1", "pa",
            {"target": "newalbion|hm", "planets": [], "trade_goods": 2},
        )
    assert "hm" not in out.players["p1"].exhausted_technologies
    assert out.players["p1"].trade_goods == 0
    assert out.players["p1"].exhausted_planets == ["newalbion"]


def test_acropolis_offers_hyper_metabolism_only_when_payable(
    pax_registry: StaticDataRegistry,
) -> None:
    state = legendary_state(pax_registry, owned=("emelpar",))
    state.players["p2"].technologies = ["hm"]
    state.players["p2"].exhausted_technologies = ["hm"]
    with bound_registry(pax_registry):
        inputs = planets_legendary._acropolis_inputs(  # noqa: SLF001
            state, pax_registry, "p1", "emelpar"
        )
        assert "tech|p2|hm" not in _option_values(inputs)
        assert not [item for item in inputs if "payment" in item]

    state.systems["101"].planet_owners["accoen"] = "p2"
    state.players["p2"].controlled_planets.append("accoen")
    with bound_registry(pax_registry):
        inputs = planets_legendary._acropolis_inputs(  # noqa: SLF001
            state, pax_registry, "p1", "emelpar"
        )
        assert "tech|p2|hm" in _option_values(inputs)
        assert [item["payment"]["cost"] for item in inputs if "payment" in item] == [2]
        offer = _end_turn_offer(state)
        done = triggers.accept_offer(
            state, "p1", offer,
            {"target": "tech|p2|hm", "planets": ["accoen"], "trade_goods": 0},
        )
    assert "hm" not in done.players["p2"].exhausted_technologies
    assert "accoen" in done.players["p2"].exhausted_planets


def test_space_dock_two_inputs_drop_an_unaffordable_hyper_metabolism(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _hm_state(1)
    state.players["p1"].technologies = ["sdn2", "hm"]
    state.players["p1"].exhausted_technologies = ["hm"]
    with bound_registry(pax_registry):
        inputs = l1z1x.sdn2_inputs(state, pax_registry, "p1", {})
        assert _option_values(inputs) == []
        state.players["p1"].trade_goods = 2
        inputs = l1z1x.sdn2_inputs(state, pax_registry, "p1", {})
        assert "hm" in _option_values(inputs)
        assert [item["payment"]["cost"] for item in inputs if "payment" in item] == [2]


def test_pax_fleet_logistics_pays_the_chosen_ship_half_cost(
    pax_registry: StaticDataRegistry,
) -> None:
    """The widget form shows one payment block per cost, only for the chosen ship."""
    state = _state(
        {
            "000": SystemState(
                position="000", system_id="19",
                space_units={"p1": {"destroyer": 1, "dreadnought": 1}},
            ),
            "101": SystemState(
                position="101", system_id="102", space_units={"p1": {"destroyer": 1}}
            ),
        },
        trade_goods=3,
    )
    _techs(state, "p1", "fl")
    with bound_registry(pax_registry), _grid_bound(_grid()):
        info = technology_abilities.form(state, pax_registry, "p1", "fl")
        by_value = {
            value: block["payment"]["cost"]
            for block in info["inputs"]
            if "payment" in block
            for value in block["when"]["in"]
        }
        assert by_value["000|destroyer|101"] == 1
        assert by_value["000|dreadnought|101"] == 2
        ran = technology_abilities.run_action_effect(
            state, pax_registry, "p1", "fl",
            {"move": "000|destroyer|101", "planets": [], "trade_goods": 1},
        )
    assert ran is True
    assert state.players["p1"].trade_goods == 2  # half of the destroyer's cost 1
    assert state.systems["101"].space_units["p1"]["destroyer"] == 2


def test_pax_fleet_logistics_never_moves_a_fighter(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        {
            "000": SystemState(
                position="000", system_id="19",
                space_units={"p1": {"fighter": 1, "carrier": 1}},
            ),
            "101": SystemState(
                position="101", system_id="102", space_units={"p1": {"destroyer": 1}}
            ),
        },
        trade_goods=3,
    )
    _techs(state, "p1", "fl")
    with bound_registry(pax_registry), _grid_bound(_grid()):
        info = technology_abilities.form(state, pax_registry, "p1", "fl")
    assert not any(value.startswith("000|fighter|") for value in _option_values(info["inputs"]))


def test_pax_scanlink_keeps_the_card_ready_with_distant_suns(
    pax_registry: StaticDataRegistry,
) -> None:
    """Naaz-Rokha's own permit allows the extra draw: Scanlink must not be exhausted."""
    state = _sdn_state(1)
    _techs(state, "p1", "sdn")
    state.players["p1"].faction = "naaz"
    state.systems["102"].planet_units["andeara"]["p1"]["mech"] = 1
    with bound_registry(pax_registry):
        out = exploration.draw(
            state, pax_registry, "andeara", "industrial", extra=True
        )
    assert "sdn" not in out.players["p1"].exhausted_technologies

    without_mech = _sdn_state(1)
    _techs(without_mech, "p1", "sdn")
    without_mech.players["p1"].faction = "naaz"
    with bound_registry(pax_registry):
        paid = exploration.draw(
            without_mech, pax_registry, "andeara", "industrial", extra=True
        )
    assert "sdn" in paid.players["p1"].exhausted_technologies


def test_pax_integrated_economy_action_needs_a_strategy_token(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _ie_state(1)
    _techs(state, "p1", "ie")
    state.players["p1"].strategic_cc = 0
    state.players["p1"].cc_reinf = 0
    with bound_registry(pax_registry):
        info = technology_abilities.form(state, pax_registry, "p1", "ie")
        assert info["inputs"][0]["options"] == []
        state.players["p1"].strategic_cc = 1
        info = technology_abilities.form(state, pax_registry, "p1", "ie")
        assert info["inputs"][0]["options"] != []


def test_bio_stims_payment_uses_the_computed_per_target_cost(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core.hooks import technologies_choices

    state = _hm_state(1)
    state.players["p1"].technologies = ["hm", "bs"]
    state.players["p1"].exhausted_technologies = ["hm"]
    state.players["p1"].trade_goods = 2
    with bound_registry(pax_registry):
        inputs = technologies_choices.bio_stims_inputs(state, pax_registry, "p1", {})
    blocks = [item for item in inputs if "payment" in item]
    assert [block["payment"]["cost"] for block in blocks] == [2]
    assert blocks[0]["when"] == {"key": "target", "in": ["tech:hm"]}


def test_official_agenda_payload_keeps_the_predictive_votes_constant(
    registry: StaticDataRegistry,
) -> None:
    state = _agenda_state(1)
    state.players["p1"].technologies = ["pi"]
    state.players["p1"].exhausted_technologies = ["pi"]
    with bound_registry(registry):
        revealed = agenda_phase.reveal_agenda(state, registry, "p2")
        payload = web_agenda.build_agenda_payload(revealed, registry)
    assert payload is not None
    predictive = payload["voters"]["p1"]["predictive"]
    assert predictive["ready"] is False
    assert predictive["votes"] == agenda_phase.PREDICTIVE_VOTES  # official constant, as before
    assert predictive["exhaustUpFront"] is False


# ================================================ T-0239: several owners in one effect

_TWO_OWNERS_EFFECT = "test:two-owners"  # one effect: both owners' losses in the same window


def _two_owner_x89_state() -> GameState:
    """p1 and p2 both own X-89 and both lose 2 infantry on Wellon in one effect."""
    system = _wellon_system("000", {"p1": {"infantry": 2}, "p2": {"infantry": 2}})
    state = _state({"000": system})
    _techs(state, "p1", "x89c4")
    _techs(state, "p2", "x89c4")
    return state


def test_pax_x89_two_owners_are_asked_one_after_another(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0239: a second owner queues behind the pause and is asked after the first answer."""
    state = _two_owner_x89_state()
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        assert destruction.destroy(
            state, "000", "wellon", "p1", {"infantry": 2}, resume={"tag": "test_two_owners"},
            effect=_TWO_OWNERS_EFFECT,
        )
        # The same effect needs p2 asked too: queue=True instead of the unrelated-pause error.
        assert destruction.destroy(
            state, "000", "wellon", "p2", {"infantry": 2},
            resume={"tag": "test_two_owners"}, queue=True, effect=_TWO_OWNERS_EFFECT,
        )
        assert [o.player_id for o in state.pending_offers if "X-89" in o.label] == ["p1"]
        first = next(o for o in state.pending_offers if "X-89" in o.label)
        (form,) = offers.offer_view(state, pax_registry, first)["inputs"]
        picks = [option["value"] for option in form["options"]][: form["min"]]
        after = offers.accept(state, grid, pax_registry, "p1", first.id, {"survivors": picks})
        waiting = [o for o in after.pending_offers if "X-89" in o.label]
        assert [o.player_id for o in waiting] == ["p2"]  # asked only after p1's answer
        done = offers.decline(after, grid, pax_registry, "p2", waiting[0].id)
    assert done.pending_destruction is None
    units = done.systems["000"].planet_units["wellon"]
    assert units["p1"]["infantry"] == 1  # ceil(2 / 2) kept
    assert units.get("p2", {}).get("infantry", 0) == 0  # declined


def test_pax_x89_unrelated_second_pause_still_raises(
    pax_registry: StaticDataRegistry,
) -> None:
    """Without queue=True a second, unrelated pause must not overwrite the waiting one."""
    state = _two_owner_x89_state()
    with bound_registry(pax_registry):
        assert destruction.destroy(state, "000", "wellon", "p1", {"infantry": 2})
        with pytest.raises(ValueError, match="already waiting"):
            destruction.destroy(state, "000", "wellon", "p2", {"infantry": 2})


# ===================================== T-0240 follow-up: one effect per queue (T-0239 review)


_CHAIN_EFFECT = "test:chain"
_CHAIN_LOG: list[str] = []


@destruction.register_continuation("test_chain")
def _chain_continuation(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Test continuation: logs the answer; with ``reopen`` it pauses for one more owner."""
    _CHAIN_LOG.append(str(resume.get("mark") or ""))
    reopen = str(resume.get("reopen") or "")
    if reopen:
        destruction.destroy(
            state, "000", "wellon", reopen, {"infantry": 1},
            resume={"tag": "test_chain", "mark": f"reopened:{reopen}"},
            effect=_CHAIN_EFFECT,
        )
    return state


def _chain_state(*owners: str) -> GameState:
    """Four players with 2 infantry each on Wellon; only ``owners`` own X-89."""
    system = _wellon_system("000", {
        "p1": {"infantry": 2}, "p2": {"infantry": 2},
        "p3": {"infantry": 2}, "p4": {"infantry": 2},
    })
    state = _state({"000": system})
    state.players["p3"] = PlayerState(player_id="p3", color="green")
    state.players["p4"] = PlayerState(player_id="p4", color="yellow")
    for pid in owners:
        _techs(state, pid, "x89c4")
    return state


def _accept_x89(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, player_id: str
) -> GameState:
    """Accepts ``player_id``'s waiting X-89 offer keeping every survivor the form grants."""
    offer = next(
        o for o in state.pending_offers if o.player_id == player_id and "X-89" in o.label
    )
    (form,) = offers.offer_view(state, registry, offer)["inputs"]
    picks = [option["value"] for option in form["options"]][: form["min"]]
    return offers.accept(state, grid, registry, player_id, offer.id, {"survivors": picks})


def test_pax_x89_queue_needs_a_pause_of_the_same_effect(
    pax_registry: StaticDataRegistry,
) -> None:
    """Finding 5: queue=True only joins a pause of ITS effect - another key (or none) raises."""
    state = _two_owner_x89_state()
    with bound_registry(pax_registry):
        assert destruction.destroy(
            state, "000", "wellon", "p1", {"infantry": 2}, effect="effect:a"
        )
        with pytest.raises(ValueError, match="already waiting"):
            destruction.destroy(
                state, "000", "wellon", "p2", {"infantry": 2}, queue=True, effect="effect:b"
            )
        with pytest.raises(ValueError, match="already waiting"):
            destruction.destroy(state, "000", "wellon", "p2", {"infantry": 2}, queue=True)
        assert destruction.destroy(
            state, "000", "wellon", "p2", {"infantry": 2}, queue=True, effect="effect:a"
        )
        paused = state.pending_destruction
        assert paused is not None and destruction.wait_effect(paused) == "effect:a"
        assert len(paused.resume[destruction.CHAIN_KEY]) == 1
    assert [o.player_id for o in state.pending_offers if "X-89" in o.label] == ["p1"]


def test_pax_x89_two_item_chain_survives_a_save_and_drains(
    pax_registry: StaticDataRegistry,
) -> None:
    """A save keeps both queued destructions; after the reload the whole chain is applied."""
    _CHAIN_LOG.clear()
    state = _chain_state("p1")  # only the first owner can answer: p2/p3 are removed at once
    with bound_registry(pax_registry):
        assert destruction.destroy(
            state, "000", "wellon", "p1", {"infantry": 2},
            resume={"tag": "test_chain", "mark": "p1"}, effect=_CHAIN_EFFECT,
        )
        assert destruction.destroy(
            state, "000", "wellon", "p2", {"infantry": 2},
            resume={"tag": "test_chain", "mark": "p2"}, queue=True, effect=_CHAIN_EFFECT,
        )
        assert destruction.destroy(
            state, "000", "wellon", "p3", {"infantry": 2},
            resume={"tag": "test_chain", "mark": "p3"}, queue=True, effect=_CHAIN_EFFECT,
        )
        assert state.pending_destruction is not None
        assert len(state.pending_destruction.resume[destruction.CHAIN_KEY]) == 2
        reloaded = GameState.model_validate_json(state.model_dump_json())
        assert reloaded.pending_destruction is not None
        chain = reloaded.pending_destruction.resume[destruction.CHAIN_KEY]
        assert [entry["player"] for entry in chain] == ["p2", "p3"]
        assert [entry["effect"] for entry in chain] == [_CHAIN_EFFECT, _CHAIN_EFFECT]
        triggers.drop_all_offers(reloaded)  # no answer will ever come (elimination, phase skip)
        released = destruction.settle(reloaded, pax_registry)
    assert released.pending_destruction is None
    units = released.systems["000"].planet_units["wellon"]
    for player_id in ("p1", "p2", "p3"):
        assert units.get(player_id, {}).get("infantry", 0) == 0
    assert _CHAIN_LOG == ["p1", "p2", "p3"]


def test_pax_x89_continuation_that_pauses_keeps_the_rest_of_the_queue(
    pax_registry: StaticDataRegistry,
) -> None:
    """Finding 6: a continuation that opens a pause of the same effect keeps the queue behind it."""
    _CHAIN_LOG.clear()
    state = _chain_state("p1", "p2", "p4")  # p3 has no card: its removal runs at once
    grid = _grid()
    with bound_registry(pax_registry), _grid_bound(grid):
        assert destruction.destroy(
            state, "000", "wellon", "p1", {"infantry": 2},
            resume={"tag": "test_chain", "mark": "p1"}, effect=_CHAIN_EFFECT,
        )
        assert destruction.destroy(
            state, "000", "wellon", "p2", {"infantry": 2},
            resume={"tag": "test_chain", "mark": "p2", "reopen": "p4"},
            queue=True, effect=_CHAIN_EFFECT,
        )
        assert destruction.destroy(
            state, "000", "wellon", "p3", {"infantry": 2},
            resume={"tag": "test_chain", "mark": "p3"}, queue=True, effect=_CHAIN_EFFECT,
        )
        first = _accept_x89(state, grid, pax_registry, "p1")
        assert [o.player_id for o in first.pending_offers if "X-89" in o.label] == ["p2"]
        second = _accept_x89(first, grid, pax_registry, "p2")
        # p2's continuation reopened the point for p4; p3 waits behind THAT pause.
        assert [o.player_id for o in second.pending_offers if "X-89" in o.label] == ["p4"]
        done = _accept_x89(second, grid, pax_registry, "p4")
    assert done.pending_destruction is None
    units = done.systems["000"].planet_units["wellon"]
    assert units["p1"]["infantry"] == 1  # ceil(2 / 2) kept
    assert units["p2"]["infantry"] == 1
    assert units["p4"]["infantry"] == 2  # the reopened plan was 1 unit: ceil(1 / 2) keeps it
    assert units.get("p3", {}).get("infantry", 0) == 0
    assert _CHAIN_LOG == ["p1", "p2", "reopened:p4", "p3"]
