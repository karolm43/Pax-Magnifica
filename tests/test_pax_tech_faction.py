"""PAX versions of the 14 faction technologies (T-0114, R67 §67.8).

One ``PaxCardCase`` per card: the same setup and act run once in an official game and once in a
PAX game, so the official card stays untouched and the PAX text produces its own result. Each
case drives the real path of the card (a hook point the engine reads, the registered ACTION, or
the offer it opens), never a hook's return value.

The plain tests below pin the clauses a state diff cannot observe: the Yin Spinner research gate
(``spend_scope.research``), the L4 spend path, the Muaat commodity offer, the Hololattice
allow/deny and the Lazax gate adjacency/Mecatol ACTION.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from src.core import (
    action_budget,
    action_cards,
    battle,
    board_graph,
    capacity,
    command_tokens,
    component_action,
    control,
    economy,
    exhaust,
    fleet_pool,
    floating_structures,
    limits,
    map_anomalies,
    movement,
    movement_paths,
    payment,
    planet_stats,
    production,
    rules_hooks,
    spend_scope,
    state_grid,
    technology,
    triggers,
    turn_flow,
    unit_ops,
    variants,
)
from src.core.components import ComponentCategory
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_MOVEMENT_PASSAGE_BLOCKED,
    POINT_PRODUCTION_COST,
)
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bound_registry, run_pax_case
from tests.test_pax_ruling_coverage import pax_ruling

# ============================================================================ helpers


def _check(condition: bool, message: str = "") -> None:
    assert condition, message


@contextmanager
def _map(game: PaxGame) -> Iterator[None]:
    """Bind the game's map for the core helpers (``board_graph`` reads the bound grid)."""
    board_graph.bind_grid_provider(lambda: game.grid)
    try:
        yield
    finally:
        board_graph.bind_grid_provider(None)


def _value(run: PaxRun, fn: Any) -> Any:
    with bound_registry(run.registry), _map(run.game):
        return fn()


def _tech(state: GameState, player_id: str, *aliases: str) -> None:
    state.players[player_id].technologies = list(aliases)


def _base(seed: int, *, p1: str = "arborec", p2: str = "sol") -> GameState:
    """Active p1, production in 000; systems are added by each case's setup."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.PRODUCTION,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction=p1),
            "p2": PlayerState(player_id="p2", color="blue", faction=p2),
        },
        systems={},
        rng_seed=seed,
    )


def _add(
    state: GameState, position: str, system_id: str, planets: list[str]
) -> SystemState:
    system = SystemState(position=position, system_id=system_id)
    for planet in planets:
        system.planet_units.setdefault(planet, {})
    state.systems[position] = system
    return system


def _system_id(
    registry: StaticDataRegistry, planets: int = 1, **flags: bool
) -> str:
    """First system id with at least ``planets`` planets (and the requested anomaly flags)."""
    for system_id, system in sorted(registry.systems.items()):
        if len(system.planets) < planets:
            continue
        if all(getattr(system, key) == value for key, value in flags.items()):
            return system_id
    raise AssertionError(f"no system with {planets} planets and {flags}")


def _effect(game: PaxGame, tech: str, params: dict[str, Any]) -> None:
    """Run the card's registered ACTION effect (the version in play)."""
    effect = rules_hooks.effect_for(f"technologies:{tech}")
    if effect is None:
        return
    with _map(game):
        effect(game.state, game.registry, "p1", params)


def _with_map(game: PaxGame, fn: Callable[[], Any]) -> Any:
    with _map(game):
        return fn()


def _offer(state: GameState, text: str) -> Any:
    found = [o for o in state.pending_offers if text in o.label]
    assert found, [o.label for o in state.pending_offers]
    return found[0]


def _answer(state: GameState, text: str, params: dict[str, Any] | None = None) -> GameState:
    offer = _offer(state, text)
    return triggers.accept_offer(state, offer.player_id, offer.id, params or {})


def _has_effect(state: GameState, suffix: str) -> bool:
    return any(e.key.endswith(suffix) for e in state.active_effects)


# ============================================================================ Production Biomes


def _pm_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "pm")
    state.players["p1"].strategic_cc = 1  # the official ACTION spends it, the PAX one does not


def _pm_act(game: PaxGame) -> None:
    _effect(game, "pm", {"player": "p2"})


def _pm_case() -> PaxCardCase:
    def official(run: PaxRun) -> None:
        player = run.after.players["p1"]
        _check(
            player.trade_goods == 4
            and run.after.players["p2"].trade_goods == 2
            and player.strategic_cc == 0,
            "official Production Biomes: 4 trade goods and 1 strategy token",
        )
        _check(run.after.players["p1"].exhausted_technologies == ["pm"], "card exhausted")

    def pax(run: PaxRun) -> None:
        player = run.after.players["p1"]
        _check(
            player.trade_goods == 3
            and run.after.players["p2"].trade_goods == 2
            and player.strategic_cc == 1,
            "PAX Production Biomes: 3 trade goods, no strategy token",
        )

    return PaxCardCase(
        component_key="technologies:pm",
        mechanisms=("playability", "bot-legal-moves"),
        setup=_pm_setup,
        act=_pm_act,
        expect_official=official,
        expect_pax=pax,
        outcome=lambda run: (
            run.after.players["p1"].trade_goods,
            run.after.players["p1"].strategic_cc,
        ),
        visible=False,
    )


# ============================================================================ Instinct Training


def _it_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "it")
    state.players["p1"].strategic_cc = 0


def _it_act(_game: PaxGame) -> None:
    """Nothing to change: the case observes the cancel gate itself (the card is setup)."""


def _it_case() -> PaxCardCase:
    key = "technologies:it"
    permit_point = rules_hooks.POINT_ACTION_CARD_CANCELLER

    def permit(run: PaxRun) -> bool:
        return bool(
            _value(
                run,
                lambda: rules_hooks.permits(
                    permit_point, run.after, "p1", {"player": "p2"}
                ),
            )
        )

    return PaxCardCase(
        component_key=key,
        mechanisms=("playability", "windows-offers"),
        setup=_it_setup,
        act=_it_act,
        expect_official=lambda run: _check(
            not permit(run), "official Instinct Training needs a strategy token"
        ),
        expect_pax=lambda run: _check(
            permit(run), "PAX Instinct Training cancels for the ready card alone"
        ),
        outcome=permit,
        visible=False,
    )


# ============================================================================ Yin Spinner


def _yso_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "yso")
    state.players["p1"].commodities = 2
    state.players["p1"].trade_goods = 1


def _yso_act(game: PaxGame) -> None:
    with spend_scope.commodities_as_trade_goods("p1"), spend_scope.research():
        game.state.players["p1"].commodities = 2  # the research form is built before the spend


def _yso_case() -> PaxCardCase:
    def research_commodities(run: PaxRun) -> int:
        def spendable() -> int:
            with spend_scope.commodities_as_trade_goods("p1"), spend_scope.research():
                return economy.spendable_trade_goods(run.after, "p1")

        return int(_value(run, spendable))

    def production_commodities(run: PaxRun) -> int:
        def spendable() -> int:
            with spend_scope.commodities_as_trade_goods("p1"):
                return economy.spendable_trade_goods(run.after, "p1")

        return int(_value(run, spendable))

    return PaxCardCase(
        component_key="technologies:yso",
        mechanisms=("playability", "bot-legal-moves"),
        setup=_yso_setup,
        act=_yso_act,
        expect_official=lambda run: _check(
            research_commodities(run) == 1,
            "official Yin Spinner: commodities never count as resources",
        ),
        expect_pax=lambda run: _check(
            research_commodities(run) == 3 and production_commodities(run) == 1,
            "PAX Yin Spinner: commodities pay a research only (not production)",
        ),
        outcome=research_commodities,
        visible=False,
    )


# ============================================================================ Impulse Core


def _ic_setup(state: GameState, registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "ic")
    state.players["p1"].home_position = "102"
    home = _add(state, "102", _system_id(registry), [])
    planet = registry.systems[home.system_id].planets[0]
    home.planet_units[planet] = {"p1": {"infantry": 1}}
    home.planet_owners[planet] = "p1"
    ship = _add(state, "000", _system_id(registry), [])
    ship.space_units = {"p1": {"cruiser": 1, "destroyer": 1}}
    _add(state, "101", _system_id(registry), []).space_units = {
        "p2": {"dreadnought": 1, "destroyer": 1, "fighter": 2},
    }
    state.active_system = "000"


def _ic_act(game: PaxGame) -> None:
    planet = registry_planet(game.state, "102")
    _effect(
        game,
        "ic",
        {
            "system": "000|101|p2",
            "ships:cruiser": 1,
            "ships:destroyer": 1,
            "planet": planet,
            "infantry": 2,
        },
    )
    if any("Impulse Core" in offer.label for offer in game.state.pending_offers):
        game.state = _answer(
            game.state, "Impulse Core",
            {"sustain:dreadnought": 1, "destroy:destroyer": 1},
        )


def registry_planet(state: GameState, position: str) -> str:
    return next(iter(state.systems[position].planet_units))


def _ic_case() -> PaxCardCase:
    def mine_ships(run: PaxRun, kind: str) -> int:
        return int(run.after.systems["000"].space_units.get("p1", {}).get(kind, 0))

    def victim(run: PaxRun) -> dict[str, int]:
        return dict(run.after.systems["101"].space_units.get("p2", {}))

    return PaxCardCase(
        component_key="technologies:ic",
        mechanisms=("playability", "bot-legal-moves", "windows-offers"),
        setup=_ic_setup,
        act=_ic_act,
        expect_official=lambda run: _check(
            (mine_ships(run, "cruiser"), mine_ships(run, "destroyer")) == (1, 1)
            and victim(run) == {"dreadnought": 1, "destroyer": 1, "fighter": 2},
            "official Impulse Core works only at the start of a space combat",
        ),
        expect_pax=lambda run: _check(
            (mine_ships(run, "cruiser"), mine_ships(run, "destroyer")) == (0, 0)
            and victim(run).get("destroyer", 0) == 0
            and victim(run).get("dreadnought", 0) == 1,
            "PAX Impulse Core: ships destroyed, the victim assigned the hits",
        ),
        outcome=lambda run: (mine_ships(run, "cruiser"), mine_ships(run, "destroyer")),
        visible=False,
    )


# ============================================================================ L4 Disruptors


def _l4_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "l4")
    state.players["p1"].trade_goods = 3


def _l4_act(game: PaxGame) -> None:
    economy.spend_trade_goods(game.state, "p1", 2)


def _l4_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:l4",
        setup=_l4_setup,
        act=_l4_act,
        expect_official=lambda run: _check(
            run.after.players["p1"].trade_goods == 1, "official L4: no trade good back"
        ),
        expect_pax=lambda run: _check(
            run.after.players["p1"].trade_goods == 2,
            "PAX L4: 2 spent, 1 gained back",
        ),
        outcome=lambda run: run.after.players["p1"].trade_goods,
        visible=False,
    )


# ============================================================================ Inheritance Systems


def _is_setup(state: GameState, registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "is")
    state.players["p2"].technologies = ["sar"]  # a non-faction technology
    system_id = _system_id(registry)
    system = _add(state, "000", system_id, registry.systems[system_id].planets[:1])
    planet = next(iter(system.planet_units))
    system.planet_owners[planet] = "p2"
    system.planet_units[planet]["p2"] = {"pds": 1}
    state.invasion = _invasion("p1", planet)
    state.tactical_step = TacticalStep.INVASION


def _invasion(attacker: str, planet: str, *, phase: Any = None) -> Any:
    from src.core.game_state import InvasionPhase, InvasionState

    return InvasionState(
        position="000", attacker=attacker, phase=phase or InvasionPhase.ESTABLISH,
        committed={planet: {"infantry": 1}}, last_commit={planet: {"infantry": 1}},
    )


def _is_act(game: PaxGame) -> None:
    def run() -> None:
        planet = next(iter(game.state.systems["000"].planet_units))
        control.set_planet_control(game.state, "000", planet, "p1", game.registry)
        if any("Inheritance Systems" in o.label for o in game.state.pending_offers):
            game.state = _answer(game.state, "Inheritance Systems", {"technology": "sar"})

    _with_map(game, run)


def _is_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:is",
        mechanisms=("windows-offers", "bot-legal-moves"),
        setup=_is_setup,
        act=_is_act,
        expect_official=lambda run: _check(
            "sar" not in run.after.players["p1"].technologies,
            "official Inheritance Systems has no invasion clause",
        ),
        expect_pax=lambda run: _check(
            "sar" in run.after.players["p1"].technologies
            and "is" in run.after.players["p1"].exhausted_technologies,
            "PAX Inheritance Systems: gained the planet owner's non-faction technology",
        ),
        outcome=lambda run: "sar" in run.after.players["p1"].technologies,
        visible=False,
    )


# ============================================================================ Spatial Conduit


def _scc_setup(state: GameState, registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "scc")
    structure = _add(state, "101", _system_id(registry), [])
    planet = registry.systems[structure.system_id].planets[0]
    structure.planet_units[planet] = {"p1": {"pds": 1}}
    structure.planet_owners[planet] = "p1"
    _add(state, "000", _system_id(registry), []).space_units = {"p1": {"destroyer": 1}}
    _add(state, "102", _system_id(registry), []).space_units = {"p1": {"cruiser": 1}}
    state.active_system = "000"


def _scc_act(game: PaxGame) -> None:
    def run() -> None:
        triggers.fire(
            game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": "000"},
        )
        if any("Spatial Conduit" in o.label for o in game.state.pending_offers):
            game.state = _answer(game.state, "Spatial Conduit")

    _with_map(game, run)


def _scc_case() -> PaxCardCase:
    def adjacent(run: PaxRun) -> set[str]:
        return set(
            _value(
                run,
                lambda: rules_hooks.forbidden(
                    rules_hooks.POINT_MOVEMENT_EXTRA_ADJACENT, run.after, "p1",
                    {"position": "000"},
                ),
            )
        )

    return PaxCardCase(
        component_key="technologies:scc",
        mechanisms=("windows-offers",),
        setup=_scc_setup,
        act=_scc_act,
        expect_official=lambda run: _check(
            adjacent(run) == {"101", "102"}, "official Spatial Conduit: unit systems are adjacent"
        ),
        expect_pax=lambda run: _check(
            adjacent(run) == {"101"},
            "PAX Spatial Conduit: only systems with structures are adjacent",
        ),
        outcome=adjacent,
        visible=False,
    )


# ============================================================================ Lazax Gate Folding


def _lgf_setup(state: GameState, registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "lgf")
    state.custodians_removed = True  # no Custodians payment: 2 infantry (no token held)
    mecatol = _add(state, "000", "18", ["mr"])
    mecatol.planet_units["mr"] = {"p2": {"infantry": 1}}
    mecatol.planet_owners["mr"] = "p2"


def _lgf_act(game: PaxGame) -> None:
    _effect(game, "lgf", {})


def _lgf_case() -> PaxCardCase:
    def mecatol_infantry(run: PaxRun) -> int:
        return int(
            run.after.systems["000"].planet_units.get("mr", {}).get("p1", {}).get(
                "infantry", 0
            )
        )

    return PaxCardCase(
        component_key="technologies:lgf",
        mechanisms=("playability", "bot-legal-moves", "windows-offers"),
        setup=_lgf_setup,
        act=_lgf_act,
        expect_official=lambda run: _check(
            mecatol_infantry(run) == 0 and run.after.invasion is None,
            "official Lazax Gate Folding: no Mecatol control, no ACTION result",
        ),
        expect_pax=lambda run: _check(
            mecatol_infantry(run) == 2
            and run.after.invasion is None
            and run.after.systems["000"].planet_owners.get("mr") == "p2"
            and "p1" in run.after.systems["000"].coexisting.get("mr", []),
            "PAX Lazax Gate Folding: 2 infantry coexist on Mecatol (p2 keeps it)",
        ),
        outcome=lambda run: (
            mecatol_infantry(run),
            run.after.invasion is not None,
            "p1" in run.after.systems["000"].coexisting.get("mr", []),
        ),
        visible=False,
    )


# ======================================================================= Valkyrie Particle Weave


def _commit_phase() -> Any:
    from src.core.game_state import InvasionPhase

    return InvasionPhase.COMMIT


def _vpw_setup(state: GameState, registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "vpw")
    system_id = _system_id(registry)
    system = _add(state, "000", system_id, [])
    planet = registry.systems[system_id].planets[0]
    system.planet_units[planet] = {"p2": {"infantry": 1}}
    system.planet_owners[planet] = "p2"
    state.invasion = _invasion("p1", planet, phase=_commit_phase())
    adjacent = _add(state, "101", _system_id(registry), [])
    source = registry.systems[adjacent.system_id].planets[0]
    adjacent.planet_units[source] = {"p1": {"infantry": 2}}
    adjacent.planet_owners[source] = "p1"


def _vpw_act(game: PaxGame) -> None:
    from src.core import faction_components

    def run() -> None:
        planet = next(iter(game.state.systems["000"].planet_units))
        source = next(iter(game.state.systems["101"].planet_units))
        try:
            game.state, _implemented = faction_components.play(
                game.state, game.registry, "p1", "technology", "vpw",
                {f"src:101:{source}": f"infantry>{planet}"},
            )
        except ValueError:
            return  # official text has no window use

    _with_map(game, run)


def _vpw_case() -> PaxCardCase:
    def committed(run: PaxRun) -> int:
        invasion = run.after.invasion
        if invasion is None:
            return 0
        return int(sum(by_type.get("infantry", 0) for by_type in invasion.committed.values()))

    return PaxCardCase(
        component_key="technologies:vpw",
        mechanisms=("playability",),
        setup=_vpw_setup,
        act=_vpw_act,
        expect_official=lambda run: _check(
            committed(run) == 1, "official Valkyrie: only the ground-combat clause"
        ),
        expect_pax=lambda run: _check(
            committed(run) == 2, "PAX Valkyrie: a second commit from the adjacent system"
        ),
        outcome=committed,
        visible=False,
    )


# ============================================================================ Magmus Reactor


def _mr_setup(state: GameState, registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "mr")
    state.players["p1"].commodity_value = 4
    supernova = _system_id(registry, planets=0, is_supernova=True)
    _add(state, "000", supernova, [])
    _add(state, "101", _system_id(registry), [])
    state.active_system = "000"


def _mr_act(game: PaxGame) -> None:
    def run() -> None:
        triggers.fire(
            game.state, GameEvent.UNIT_PLACED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": "000", "base_type": "fighter", "zone": "space",
                 "count": 1},
        )
        if any("Magmus Reactor" in offer.label for offer in game.state.pending_offers):
            game.state = _answer(game.state, "Magmus Reactor")

    _with_map(game, run)


def _mr_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:mr",
        mechanisms=("windows-offers",),
        setup=_mr_setup,
        act=_mr_act,
        expect_official=lambda run: _check(
            run.after.players["p1"].commodities == 0,
            "official Magmus Reactor has no commodity clause",
        ),
        expect_pax=lambda run: _check(
            run.after.players["p1"].commodities == 1,
            "PAX Magmus Reactor: 1 commodity after placing next to a supernova",
        ),
        outcome=lambda run: run.after.players["p1"].commodities,
        visible=False,
    )


# ============================================================================ Dimensional Splicer


def _ds_setup(state: GameState, registry: StaticDataRegistry) -> None:
    from src.core.game_state import ActiveCombat

    _tech(state, "p1", "ds")
    system = _add(state, "000", "82b", ["mallice"])
    system.space_units = {"p1": {"destroyer": 1}, "p2": {"cruiser": 2}}
    state.active_system = "000"
    state.active_combat = ActiveCombat(
        attacker="p1", defender="p2", position="000", kind="space"
    )


def _ds_act(game: PaxGame) -> None:
    def run() -> None:
        triggers.fire(
            game.state, GameEvent.COMBAT, Moment.START, subject="p1",
            ctx={"kind": "space", "position": "000", "attacker": "p1", "defender": "p2"},
        )
        if any("Dimensional Splicer" in offer.label for offer in game.state.pending_offers):
            # The Creuss player names the ship: ``target`` (official), ``targetN`` (PAX hits).
            game.state = _answer(game.state, "Dimensional Splicer", {
                "target": "cruiser", "target1": "cruiser", "target2": "cruiser",
            })

    _with_map(game, run)


def _ds_case() -> PaxCardCase:
    def hits(run: PaxRun) -> int:
        combat = run.after.active_combat
        return int(combat.start_hits.get("p2", 0)) if combat is not None else 0

    return PaxCardCase(
        component_key="technologies:ds",
        mechanisms=("windows-offers",),
        setup=_ds_setup,
        act=_ds_act,
        expect_official=lambda run: _check(hits(run) == 1, "official Splicer: 1 hit"),
        expect_pax=lambda run: _check(
            hits(run) == 2, "PAX Splicer: ceil(3 wormholes / 2) = 2 hits"
        ),
        outcome=hits,
        visible=False,
    )


def test_pax_dimensional_splicer_keeps_each_hit_on_its_named_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two hits, two different ship types: the shared hit machinery must not merge them."""
    state = _base(1, p1="creuss")
    _tech(state, "p1", "ds")
    system = _add(state, "000", "82b", ["mallice"])
    system.space_units = {"p1": {"destroyer": 1}, "p2": {"cruiser": 1, "destroyer": 1}}
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2"
    )
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.COMBAT, Moment.START, subject="p1",
            ctx={"kind": "space", "position": "000", "attacker": "p1", "defender": "p2"},
        )
        offer = next(o for o in state.pending_offers if "Dimensional Splicer" in o.label)
        state = triggers.accept_offer(
            state, "p1", offer.id, {"target1": "cruiser", "target2": "destroyer"},
        )
    combat = state.active_combat
    assert combat is not None
    target = combat.hit_targets["p2"]
    assert target["per_type"] == {"cruiser": 1, "destroyer": 1}
    assert target["plain_count"] == 0
    assert sorted(target["types"]) == ["cruiser", "destroyer"]


# ============================================================================ Aerie Hololattice


def _ah_setup(state: GameState, registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "ah")
    structure = _add(state, "000", _system_id(registry), [])
    planet = registry.systems[structure.system_id].planets[0]
    structure.planet_units[planet] = {"p1": {"pds": 1}}
    structure.planet_owners[planet] = "p1"
    adjacent = _add(state, "101", _system_id(registry), [])
    adjacent.space_units = {"p2": {"destroyer": 1}}
    state.active_system = "101"


def _ah_act(game: PaxGame) -> None:
    def run() -> None:
        triggers.fire(
            game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "position": "101"},
        )
        if any("Aerie Hololattice" in offer.label for offer in game.state.pending_offers):
            game.state = _answer(game.state, "Aerie Hololattice")

    _with_map(game, run)


def _ah_case() -> PaxCardCase:
    def blocked(run: PaxRun) -> bool:
        return bool(
            _value(
                run,
                lambda: rules_hooks.permits(
                    POINT_MOVEMENT_PASSAGE_BLOCKED, run.after, "p1",
                    {"mover": "p2", "position": "000"},
                ),
            )
        )

    return PaxCardCase(
        component_key="technologies:ah",
        mechanisms=("windows-offers",),
        setup=_ah_setup,
        act=_ah_act,
        expect_official=lambda run: _check(
            blocked(run), "official Aerie Hololattice always blocks"
        ),
        expect_pax=lambda run: _check(
            not blocked(run), "PAX Aerie Hololattice: the allow offer let p2 pass"
        ),
        outcome=blocked,
        visible=False,
    )


# ============================================================================ Bioplasmosis


def _bio_setup(state: GameState, registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "bio")
    state.players["p1"].home_position = "000"
    home = _add(state, "000", _system_id(registry), [])
    h_planet = registry.systems[home.system_id].planets[0]
    home.planet_units[h_planet] = {"p1": {"infantry": 2}}
    home.planet_owners[h_planet] = "p1"
    near = _add(state, "101", _system_id(registry), [])
    g_planet = registry.systems[near.system_id].planets[0]
    near.planet_units[g_planet] = {}
    near.planet_owners[g_planet] = "p1"
    state.active_system = "000"


def _bio_act(game: PaxGame) -> None:
    def run() -> None:
        home = next(iter(game.state.systems["000"].planet_units))
        near = next(iter(game.state.systems["101"].planet_units))
        _effect(game, "bio", {f"bio2:000:{home}:101:{near}:infantry": 1})

    _with_map(game, run)


def _bio_case() -> PaxCardCase:
    def cost(run: PaxRun) -> float:
        return float(
            _value(
                run,
                lambda: rules_hooks.modify(
                    POINT_PRODUCTION_COST, run.after, "p1", 4.0
                ),
            )
        )

    def moved(run: PaxRun) -> int:
        planet = next(iter(run.after.systems["101"].planet_units))
        return int(
            run.after.systems["101"].planet_units.get(planet, {}).get("p1", {}).get(
                "infantry", 0
            )
        )

    return PaxCardCase(
        component_key="technologies:bio",
        mechanisms=("playability", "bot-legal-moves"),
        setup=_bio_setup,
        act=_bio_act,
        expect_official=lambda run: _check(
            cost(run) == 4.0 and moved(run) == 0,
            "official Bioplasmosis: no cost cut and no ACTION",
        ),
        expect_pax=lambda run: _check(
            cost(run) == 3.0 and moved(run) == 1,
            "PAX Bioplasmosis: -1 production in the connected system and the ACTION move",
        ),
        outcome=lambda run: (cost(run), moved(run)),
        visible=False,
    )


# ====================================================================== Hegemonic Trade Policy


def _htp_setup(state: GameState, registry: StaticDataRegistry) -> None:
    _tech(state, "p1", "htp")
    system = _add(state, "000", _system_id(registry), [])
    planet = registry.systems[system.system_id].planets[0]
    system.planet_units[planet] = {}
    system.planet_owners[planet] = "p1"
    state.active_system = "000"


def _htp_act(game: PaxGame) -> None:
    def run() -> None:
        planet = next(iter(game.state.systems["000"].planet_owners))
        ability = rules_hooks.ability_for("htp")
        assert ability is not None
        ability[0](game.state, game.registry, "p1", {"planet": planet})

    _with_map(game, run)


def _htp_case() -> PaxCardCase:
    def swapped(run: PaxRun) -> frozenset[str]:
        return frozenset(
            _value(
                run,
                lambda: rules_hooks.forbidden(
                    rules_hooks.POINT_PLANET_SWAP_VALUES, run.after, "p1"
                ),
            )
        )

    def swapped_planet(run: PaxRun) -> str:
        return next(iter(run.after.systems["000"].planet_owners))

    return PaxCardCase(
        component_key="technologies:htp",
        setup=_htp_setup,
        act=_htp_act,
        expect_official=lambda run: _check(
            swapped_planet(run) in swapped(run)
            and "htp" in run.after.players["p1"].exhausted_technologies,
            "official Hegemonic Trade Policy swaps and exhausts the card",
        ),
        expect_pax=lambda run: _check(
            swapped_planet(run) in swapped(run)
            and "htp" not in run.after.players["p1"].exhausted_technologies,
            "PAX Hegemonic Trade Policy swaps without exhausting (no exhaust in its text)",
        ),
        same_in_both=True,
        outcome=lambda run: swapped(run),
        visible=False,
    )



# ------------------------------------------------------------- plain tests (review round)

def _pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


def _notes(state: GameState, component: str) -> list[dict[str, Any]]:
    return [n for n in state.ability_notes if n.get("component") == component]


@contextmanager
def _bound_map(registry: StaticDataRegistry, state: GameState) -> Iterator[None]:
    """Bind the map of ``state`` for the core helpers that read ``board_graph``."""
    from src.core import state_grid

    grid = state_grid.grid_from_state(state, registry)
    board_graph.bind_grid_provider(lambda: grid)
    try:
        yield
    finally:
        board_graph.bind_grid_provider(None)


def test_l4_a_gift_is_not_a_spend() -> None:
    """A trade-good gift in a transaction is not spending them as a cost (L4, R62 62.31)."""
    registry = _pax()
    gave = _base(1, p1="letnev")
    _tech(gave, "p1", "l4")
    gave.players["p1"].trade_goods = 3
    with bound_registry(registry):
        economy.give_to_player(gave, "p1", "p2", trade_goods=2)
    assert gave.players["p1"].trade_goods == 1, "the gift must not pay a trade good back"
    assert not _notes(gave, "technologies:l4")

    spent = _base(1, p1="letnev")
    _tech(spent, "p1", "l4")
    spent.players["p1"].trade_goods = 3
    with bound_registry(registry):
        economy.spend_trade_goods(spent, "p1", 2)
    assert spent.players["p1"].trade_goods == 2, "2 spent, 1 gained back"
    notes = _notes(spent, "technologies:l4")
    assert notes and "1 trade good" in notes[0]["detail"], "the gain reaches the Activity feed"


def test_magmus_commodity_is_once_per_action() -> None:
    """The commodity marker lives for the tactical action, not the owner's action counter."""
    registry = _pax()
    state = _base(1, p1="muaat")
    _tech(state, "p1", "mr")
    state.players["p1"].commodity_value = 4
    state.tactical_step = TacticalStep.PRODUCTION
    supernova = next(
        sid for sid, system in registry.systems.items() if system.is_supernova
    )
    _add(state, "000", supernova, [])

    def place() -> None:
        triggers.fire(
            state, GameEvent.UNIT_PLACED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": "000", "base_type": "fighter", "zone": "space",
                 "count": 1},
        )
        offers = [
            offer for offer in state.pending_offers
            if "Magmus Reactor" in offer.label
        ]
        if offers:
            state.adopt(triggers.accept_offer(state, "p1", offers[0].id, {}))

    with bound_registry(registry), _bound_map(registry, state):
        place()
        assert state.players["p1"].commodities == 1
        assert _notes(state, "technologies:mr"), "the commodity reaches the Activity feed"
        place()  # same action, another placement: no second commodity
        assert state.players["p1"].commodities == 1
        from src.core import active_effects

        active_effects.expire(state, Duration.TACTICAL_ACTION)  # a new action starts
        place()
    assert state.players["p1"].commodities == 2


def test_bioplasmosis_moves_a_mech_and_a_structure() -> None:
    """PAX Bioplasmosis moves ground forces (mechs included) and structures."""
    registry = _pax()
    state = _base(1, p1="arborec")
    _tech(state, "p1", "bio")
    state.players["p1"].home_position = "000"
    home = _add(state, "000", _system_id(registry), [])
    h_planet = registry.systems[home.system_id].planets[0]
    home.planet_units[h_planet] = {"p1": {"mech": 1, "pds": 1, "infantry": 1}}
    home.planet_owners[h_planet] = "p1"
    near = _add(state, "101", _system_id(registry), [])
    g_planet = registry.systems[near.system_id].planets[0]
    near.planet_units[g_planet] = {}
    near.planet_owners[g_planet] = "p1"
    with bound_registry(registry), _bound_map(registry, state):
        effect = rules_hooks.effect_for("technologies:bio")
        assert effect is not None
        effect(state, registry, "p1", {
            f"bio2:000:{h_planet}:101:{g_planet}:mech": 1,
            f"bio2:000:{h_planet}:101:{g_planet}:pds": 1,
        })
    moved = state.systems["101"].planet_units[g_planet]["p1"]
    assert moved == {"mech": 1, "pds": 1}
    assert state.systems["000"].planet_units[h_planet]["p1"] == {"infantry": 1}


def _lgf_infantry(token: str, holder: str | None) -> int:
    """Infantry the PAX LGF ACTION places; ``token`` is ``board`` (on Mecatol) or ``gone``."""
    registry = _pax()
    state = _base(1, p1="winnu")
    _tech(state, "p1", "lgf")
    mecatol = _add(state, "000", "18", ["mr"])
    mecatol.planet_units["mr"] = {}
    mecatol.planet_owners["mr"] = "p2"
    params: dict[str, Any] = {}
    if token == "gone":
        state.custodians_removed = True
        if holder is not None:
            state.objectives.scored["custodians"] = [holder]
    else:
        state.players["p1"].trade_goods = 6
        params = {"trade_goods": 6}
    with bound_registry(registry):
        effect = rules_hooks.effect_for("technologies:lgf")
        assert effect is not None
        effect(state, registry, "p1", params)
    return int(state.systems["000"].planet_units["mr"]["p1"]["infantry"])


def test_lgf_extra_infantry_unless_the_winnu_hold_the_custodians_token() -> None:
    """PAX 1.1 (P11): commit 1 infantry, or 2 when the player does not own the token."""
    assert _lgf_infantry("board", None) == 2, "token still on Mecatol Rex: do not own it"
    assert _lgf_infantry("gone", "p2") == 2, "another player holds the token"
    assert _lgf_infantry("gone", "p1") == 1, "the Winnu hold the token"


def test_lgf_coexists_when_another_player_controls_mecatol_else_invades() -> None:
    """P11: place the infantry into coexistence when another player controls Mecatol Rex,
    otherwise resolve an invasion there."""
    registry = _pax()
    for controlled in (True, False):
        state = _base(1, p1="winnu")
        _tech(state, "p1", "lgf")
        state.custodians_removed = True
        mecatol = _add(state, "000", "18", ["mr"])
        if controlled:
            mecatol.planet_units["mr"] = {"p2": {"infantry": 1}}
            mecatol.planet_owners["mr"] = "p2"
        with bound_registry(registry):
            effect = rules_hooks.effect_for("technologies:lgf")
            assert effect is not None
            effect(state, registry, "p1", {})
        assert state.systems["000"].planet_units["mr"]["p1"] == {"infantry": 2}
        assert "lgf" in state.players["p1"].exhausted_technologies
        if controlled:
            assert state.invasion is None, "coexistence, no combat"
            assert state.systems["000"].planet_owners["mr"] == "p2"
            assert state.systems["000"].coexisting.get("mr") == ["p1"]
        else:
            assert state.invasion is not None, "uncontrolled Mecatol Rex: an invasion resolves"


def test_dimensional_splicer_pax_creuss_assigns_every_hit() -> None:
    """User decision 2026-12-06: the Creuss player assigns the hits to the opponent's ships."""
    registry = _pax()
    state = _base(1, p1="ghost")
    _tech(state, "p1", "ds")
    system = _add(state, "000", "82b", ["mallice"])
    system.space_units = {"p1": {"destroyer": 1}, "p2": {"cruiser": 1, "dreadnought": 1}}
    state.active_system = "000"
    from src.core.game_state import ActiveCombat

    state.active_combat = ActiveCombat(
        attacker="p1", defender="p2", position="000", kind="space"
    )
    with bound_registry(registry), _bound_map(registry, state):
        triggers.fire(
            state, GameEvent.COMBAT, Moment.START, subject="p1",
            ctx={"kind": "space", "position": "000", "attacker": "p1", "defender": "p2"},
        )
        offer = next(o for o in state.pending_offers if "Dimensional Splicer" in o.label)
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        assert [i["key"] for i in hook.inputs(state, registry, "p1", offer.ctx)] == [
            "target1", "target2",
        ]
        state.adopt(triggers.accept_offer(
            state, "p1", offer.id, {"target1": "cruiser", "target2": "cruiser"}
        ))
    combat = state.active_combat
    assert combat is not None and combat.start_hits.get("p2") == 2
    target = combat.hit_targets["p2"]
    assert target["types"] == ["cruiser"] and target["count"] == 2
    assert target["chooser"] == "p1", "the Creuss player assigns the hits"


def _splicer_real(
    registry: StaticDataRegistry, p2_units: dict[str, int], params: dict[str, Any],
    p2_damaged: dict[str, int] | None = None,
) -> tuple[GameState, Any, StaticDataRegistry]:
    state = _base(1, p1="ghost")
    state.phase = Phase.ACTION
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.active_system = "000"
    system = _add(state, "000", "82b", ["mallice"])
    system.space_units = {"p1": {"destroyer": 1}, "p2": dict(p2_units)}
    if p2_damaged:
        system.damaged_units = {"space": {"p2": dict(p2_damaged)}}
    state.players["p1"].technologies = ["ds"]
    grid = state_grid.grid_from_state(state, registry)
    previous_provider = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid)
    try:
        with bound_registry(registry):
            state = battle.start_combat(state, grid, registry)
            offer = next(o for o in state.pending_offers if "Dimensional Splicer" in o.label)
            state = triggers.accept_offer(state, "p1", offer.id, params)
            state = battle.resume_after_triggers(state, grid, registry)
    finally:
        board_graph.bind_grid_provider(previous_provider)
    return state, grid, registry


def test_splicer_two_types_exact_enforcement() -> None:
    """PAX Splicer: two hits on two different types must land one on each type."""
    registry = _pax()
    state, grid, registry = _splicer_real(
        registry, {"cruiser": 2, "dreadnought": 1},
        {"target1": "cruiser", "target2": "dreadnought"},
    )
    with pytest.raises(ValueError):
        battle.assign_combat_hits(
            state, grid, registry, "p2", sustain={}, destroy={"cruiser": 2}, destroy_damaged={}
        )
    out = battle.assign_combat_hits(
        state, grid, registry, "p2", sustain={}, destroy={"cruiser": 1, "dreadnought": 1},
        destroy_damaged={},
    )
    assert out is not None


def test_splicer_shields_cancel_one() -> None:
    """Shields Holding cancels 1 of 2 Splicer hits: the 1-hit plan on either named type is legal."""
    registry = _pax()
    for plan in ({"cruiser": 1}, {"dreadnought": 1}):
        state, grid, registry = _splicer_real(
            registry, {"cruiser": 2, "dreadnought": 1},
            {"target1": "cruiser", "target2": "dreadnought"},
        )
        state.players["p2"].private.action_cards = ["sh1"]
        played, _ = action_cards.play_action_card(state, registry, "p2", "sh1", {"count": 1})
        assert played.active_combat is not None
        assert played.active_combat.pending_hits["p2"] == 1
        out = battle.assign_combat_hits(
            played, grid, registry, "p2", sustain={}, destroy=plan, destroy_damaged={}
        )
        assert out is not None


def test_splicer_shields_cancel_both() -> None:
    """Both Splicer hits cancelled: the empty plan is accepted."""
    registry = _pax()
    state, grid, registry = _splicer_real(
        registry, {"cruiser": 2, "dreadnought": 1},
        {"target1": "cruiser", "target2": "dreadnought"},
    )
    state.players["p2"].private.action_cards = ["sh1"]
    played, _ = action_cards.play_action_card(state, registry, "p2", "sh1", {"count": 2})
    assert played.active_combat is not None
    assert played.active_combat.pending_hits["p2"] == 0
    out = battle.assign_combat_hits(
        played, grid, registry, "p2", sustain={}, destroy={}, destroy_damaged={}
    )
    assert out is not None


def test_splicer_hit_shield_cancels() -> None:
    """A real hit-shield unit (Nomad mech) cancels a Splicer hit."""
    registry = _pax()
    state = _base(1, p1="ghost")
    state.phase = Phase.ACTION
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.active_system = "000"
    system = _add(state, "000", "82b", ["mallice"])
    system.space_units = {"p1": {"destroyer": 1}, "p2": {"cruiser": 1, "dreadnought": 1, "mech": 1}}
    state.players["p1"].technologies = ["ds"]
    state.players["p2"].faction = "nomad"
    grid = state_grid.grid_from_state(state, registry)
    previous_provider = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid)
    try:
        with bound_registry(registry):
            state = battle.start_combat(state, grid, registry)
            offer = next(o for o in state.pending_offers if "Dimensional Splicer" in o.label)
            state = triggers.accept_offer(state, "p1", offer.id, {
                "target1": "cruiser", "target2": "dreadnought",
            })
            state = battle.resume_after_triggers(state, grid, registry)
            assert state.active_combat is not None
            out = battle.assign_combat_hits(
                state, grid, registry, "p2",
                sustain={"mech": 1}, destroy={"dreadnought": 1}, destroy_damaged={},
            )
            assert out is not None
    finally:
        board_graph.bind_grid_provider(previous_provider)


def test_splicer_damaged_and_undamaged() -> None:
    """A damaged + undamaged per-type pick is enforced separately."""
    registry = _pax()
    state, grid, registry = _splicer_real(
        registry, {"dreadnought": 3},
        {"target1": "dreadnought", "target2": "dreadnought:damaged"},
        p2_damaged={"dreadnought": 1},
    )
    with pytest.raises(ValueError, match="damaged Dreadnought"):
        battle.assign_combat_hits(
            state, grid, registry, "p2", sustain={}, destroy={"dreadnought": 2}, destroy_damaged={}
        )
    out = battle.assign_combat_hits(
        state, grid, registry, "p2", sustain={}, destroy={"dreadnought": 1},
        destroy_damaged={"dreadnought": 1},
    )
    assert out is not None


def test_splicer_per_type_and_plain() -> None:
    """Per-type (Splicer) and plain (another source) start hits are both enforced."""
    registry = _pax()
    state, grid, registry = _splicer_real(
        registry, {"cruiser": 2, "dreadnought": 1},
        {"target1": "cruiser", "target2": "dreadnought"},
    )
    battle.add_start_hits(state, "p2", 1, only=["cruiser"], label="Other")
    assert state.active_combat is not None
    state.active_combat.pending_hits["p2"] = 3
    with pytest.raises(ValueError):
        battle.assign_combat_hits(
            state, grid, registry, "p2", sustain={}, destroy={"dreadnought": 1}, destroy_damaged={}
        )
    out = battle.assign_combat_hits(
        state, grid, registry, "p2", sustain={},
        destroy={"cruiser": 2, "dreadnought": 1}, destroy_damaged={},
    )
    assert out is not None


@pax_ruling("C_technology/impulse-core/6")
def test_impulse_core_pax_refuses_fourth_and_zero_ships() -> None:
    """Impulse Core PAX (P10): the ACTION destroys 1-3 ships; 0 and 4 are both refused."""
    registry = _pax()
    sid = _system_id(registry)
    for params in (
        {"ships:cruiser": 4},
        {},
        {"ships:cruiser": 0, "ships:destroyer": 0},
    ):
        state = _base(1, p1="yin")
        state.players["p1"].technologies = ["ic"]
        s = _add(state, "000", sid, [])
        s.space_units = {"p1": {"cruiser": 4}}
        adj = _add(state, "101", sid, [])
        adj.space_units = {"p2": {"cruiser": 1}}
        state.active_system = "000"
        with bound_registry(registry), _bound_map(registry, state):
            effect = rules_hooks.effect_for("technologies:ic")
            assert effect is not None
            with pytest.raises(ValueError, match="Destroy 1 to 3"):
                effect(state, registry, "p1", {"system": "000|101|p2", **params})


def test_impulse_core_pax_bot_default_destroys_at_least_one_ship() -> None:
    """The minimal form answer (the bot default) destroys a ship, not zero."""
    from src.core import offer_inputs as oi  # noqa: PLC0415

    registry = _pax()
    state = _base(1, p1="yin")
    state.players["p1"].technologies = ["ic"]
    sid = _system_id(registry)
    s = _add(state, "000", sid, [])
    s.space_units = {"p1": {"destroyer": 1}}
    adj = _add(state, "101", sid, [])
    adj.space_units = {"p2": {"cruiser": 1}}
    state.active_system = "000"
    with bound_registry(registry), _bound_map(registry, state):
        inputs_fn = rules_hooks.inputs_for("technologies:ic")
        effect = rules_hooks.effect_for("technologies:ic")
        assert inputs_fn is not None and effect is not None
        params = oi.minimal_params(inputs_fn(state, registry, "p1"))
        effect(state, registry, "p1", params)
    assert state.players["p1"].exhausted_technologies == ["ic"]
    assert state.systems["000"].space_units.get("p1", {}) == {}


def test_scepter_of_emelpar_blocks_magmus() -> None:
    """F_muaat magmus 5: a token spent with the Scepter is not "from your strategy pool"."""
    registry = _pax()
    state = _base(1, p1="muaat")
    state.players["p1"].leader_states = {"muaatcommander": "unlocked"}
    state.players["p1"].relics = ["emelpar"]
    state.players["p1"].cc_reinf = 1
    state.players["p1"].strategic_cc = 1
    with bound_registry(registry):
        command_tokens.spend_strategy_token(state, "p1", source="scepter")
        assert state.players["p1"].trade_goods == 0
        assert not any("Magmus" in offer.label for offer in state.pending_offers)

        command_tokens.spend_strategy_token(state, "p1")
    assert any("Magmus" in offer.label for offer in state.pending_offers)


def test_imperator_counts_sftt_notes_in_both_games() -> None:
    """Class C combo: the Winnu Imperator breakthrough counts a *_sftt note under PAX too."""
    from src.core.game_state import ActiveCombat

    for registry in (StaticDataRegistry(), _pax()):
        notes = registry.catalog.all(ComponentCategory.PROMISSORY_NOTE)
        note = next((nid for nid in sorted(notes) if nid.endswith("sftt")), "")
        assert note, "the registry has an sftt note template"
        state = _base(1, p1="winnu")
        state.players["p1"].breakthrough_unlocked = True
        state.players["p2"].promissory_notes_in_play = [note]
        state.active_combat = ActiveCombat(
            attacker="p1", defender="p2", position="000", kind="space"
        )
        with bound_registry(registry):
            bonus = rules_hooks.modify(
                rules_hooks.POINT_COMBAT_ROLL_MODIFIER, state, "p1", 0, {"kind": "space"}
            )
        assert bonus == 1, f"{registry.content_set}: Imperator counts the sftt note"


# ============================================================================ T-0389 ruling points


def _fl_turn_state(techs: list[str]) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", technologies=techs),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        rng_seed=1,
    )


@pax_ruling("C_technology/fleet-logistics/1", "C_technology/fleet-logistics/3")
def test_pax_fleet_logistics_same_turn_gained_and_no_pass_after_action(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX FL: gained mid-turn it grants the second action; after an action it cannot pass."""
    with bound_registry(pax_registry):
        state = component_action.play_component_action(_fl_turn_state([]), "p1")
        assert action_budget.actions_left(state, "p1") == 0
        technology.grant_technology(state, "p1", "fl")
        assert action_budget.actions_left(state, "p1") == 1, "usable the turn it is gained"
        state = component_action.play_component_action(_fl_turn_state(["fl"]), "p1")
        assert action_budget.actions_left(state, "p1") == 1
        with pytest.raises(ValueError, match="already took an action"):
            turn_flow.pass_turn(state, "p1")


@pax_ruling("C_technology/fleet-logistics/2")
def test_pax_fleet_logistics_forced_end_grants_no_second_action(
    pax_registry: StaticDataRegistry,
) -> None:
    """A turn ended by a game effect gives no additional (second) action."""
    with bound_registry(pax_registry):
        state = component_action.play_component_action(_fl_turn_state(["fl"]), "p1")
        ended = turn_flow.end_turn(state, "p1", forced=True)
    assert ended.active_player_id == "p2"


@pax_ruling("C_technology/fleet-logistics/5")
def test_pax_fleet_logistics_second_action_waits_for_strategic_secondary(
    pax_registry: StaticDataRegistry,
) -> None:
    """First action strategic: others resolve the secondary before the second action."""
    from src.core.game_state import StrategyResolution

    with bound_registry(pax_registry):
        state = component_action.play_component_action(_fl_turn_state(["fl"]), "p1")
        assert action_budget.actions_left(state, "p1") == 1
        state.pending_strategy = StrategyResolution(initiative=1, owner_id="p1", step="x")
        with pytest.raises(ValueError, match="Finish your current action"):
            action_budget.require_free_action(state, "p1")
        state.pending_strategy = None
        action_budget.require_free_action(state, "p1")  # after the secondary it is free


@pax_ruling("C_technology/fleet-logistics/6")
def test_pax_fleet_logistics_no_turn_events_between_actions(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Start/end-of-turn effects do not trigger between the two FL actions."""
    fired: list[tuple[GameEvent, Moment]] = []
    real = triggers.fire

    def spy(state: GameState, event: GameEvent, moment: Moment, *a: Any, **k: Any) -> Any:
        fired.append((event, moment))
        return real(state, event, moment, *a, **k)

    monkeypatch.setattr(triggers, "fire", spy)
    with bound_registry(pax_registry):
        state = component_action.play_component_action(_fl_turn_state(["fl"]), "p1")
        state = component_action.play_component_action(state, "p1")
        assert (GameEvent.TURN, Moment.END) not in fired
        assert (GameEvent.TURN, Moment.START) not in fired
        state = turn_flow.end_turn(state, "p1")
    assert (GameEvent.TURN, Moment.END) in fired
    assert state.active_player_id == "p2"


def _fl_action_state(pax_registry: StaticDataRegistry) -> GameState:
    sid = _system_id(pax_registry)
    state = _base(1, p1="sol")
    _tech(state, "p1", "fl")
    state.players["p1"].trade_goods = 5
    src = _add(state, "000", sid, [])
    src.space_units = {"p1": {"fighter": 1, "destroyer": 1, "cruiser": 1, "dreadnought": 1}}
    dst = _add(state, "101", sid, [])
    dst.space_units = {"p1": {"destroyer": 1}}
    _add(state, "102", sid, [])  # adjacent (ring 1) but holds no p1 ship
    return state


@pax_ruling("C_technology/fleet-logistics/4")
def test_pax_fleet_logistics_cancelled_second_action_needs_no_alternate(
    pax_registry: StaticDataRegistry,
) -> None:
    """Second action = a (component) action card, canceled: no alternate action is required."""
    from src.core import faction_components
    from tests.factions.test_xxcha import _hold_state

    state = _hold_state(pax_registry)
    p2 = state.players["p2"]
    p2.technologies = ["fl"]
    p2.took_action_this_turn, p2.actions_this_turn = True, 1
    with bound_registry(pax_registry):
        held, _ = action_cards.play_action_card(
            state, pax_registry, "p2", "industrial_initiative", {}, now=1000.0
        )
        assert held.players["p2"].actions_this_turn == 2
        cancelled, _ = faction_components.play(held, pax_registry, "p1", "technology", "it")
        assert cancelled.players["p2"].actions_this_turn == 1, "the canceled action is given back"
        ended = turn_flow.end_turn(cancelled, "p2", registry=pax_registry)
    assert ended.active_player_id == "p1" and not ended.players["p2"].passed


@pax_ruling("C_technology/fleet-logistics/7")
def test_pax_fleet_logistics_action_rules(pax_registry: StaticDataRegistry) -> None:
    """ACTION: one non-fighter ship, adjacent system with own ships, half cost rounded up."""
    state = _fl_action_state(pax_registry)
    with _bound_map(pax_registry, state), bound_registry(pax_registry):
        inputs_fn = rules_hooks.inputs_for("technologies:fl")
        assert inputs_fn is not None
        inputs = inputs_fn(state, pax_registry, "p1")
        options = {o["value"]: o["meta"]["cost"] for o in inputs[0]["options"]}
        assert not any(v.startswith("000|fighter|") for v in options), "never a fighter"
        assert not any(v.endswith("|102") for v in options), "destination needs own ships"
        assert options["000|destroyer|101"] == 1  # cost 1 -> 1 (rounded up)
        assert options["000|cruiser|101"] == 1  # cost 2 -> 1
        assert options["000|dreadnought|101"] == 2  # cost 4 -> 2
        effect = rules_hooks.effect_for("technologies:fl")
        assert effect is not None
        effect(state, pax_registry, "p1", {"move": "000|cruiser|101", "trade_goods": 1})
    assert state.systems["101"].space_units["p1"]["cruiser"] == 1
    assert state.systems["000"].space_units["p1"].get("cruiser", 0) == 0
    assert state.players["p1"].trade_goods == 4, "half the cruiser cost paid"
    assert "fl" in state.players["p1"].exhausted_technologies


@pax_ruling("C_technology/fleet-logistics/7")
def test_pax_fleet_logistics_anomaly_destination_is_not_special(
    pax_registry: StaticDataRegistry,
) -> None:
    """Anomalies are not special: the ACTION still moves into a nebula destination."""
    state = _base(1, p1="sol")
    _tech(state, "p1", "fl")
    state.players["p1"].trade_goods = 3
    nebula = _system_id(pax_registry, planets=0, is_nebula=True)
    src = _add(state, "000", _system_id(pax_registry), [])
    src.space_units = {"p1": {"cruiser": 1}}
    dst = _add(state, "101", nebula, [])
    dst.space_units = {"p1": {"destroyer": 1}}
    with _bound_map(pax_registry, state), bound_registry(pax_registry):
        effect = rules_hooks.effect_for("technologies:fl")
        assert effect is not None
        effect(state, pax_registry, "p1", {"move": "000|cruiser|101", "trade_goods": 1})
    assert state.systems["101"].space_units["p1"].get("cruiser") == 1


@pax_ruling("C_technology/fleet-logistics/8")
def test_pax_fleet_logistics_moved_ship_transports_cargo(
    pax_registry: StaticDataRegistry,
) -> None:
    """The moved ship may transport fighters and ground forces up to its capacity."""
    state = _base(1, p1="sol")
    _tech(state, "p1", "fl")
    state.players["p1"].trade_goods = 5
    src = _add(state, "000", _system_id(pax_registry), [])
    src.space_units = {"p1": {"carrier": 1, "fighter": 2}}
    planet = pax_registry.systems[src.system_id].planets[0]
    src.planet_units[planet] = {"p1": {"infantry": 1}}
    src.planet_owners[planet] = "p1"
    dst = _add(state, "101", _system_id(pax_registry), [])
    dst.space_units = {"p1": {"destroyer": 1}}
    with _bound_map(pax_registry, state), bound_registry(pax_registry):
        inputs_fn = rules_hooks.inputs_for("technologies:fl")
        assert inputs_fn is not None
        cargo_fields = [f for f in inputs_fn(state, pax_registry, "p1")
                        if f.get("key") == "cargo"]
        carrier_cargo = next(
            f for f in cargo_fields
            if f.get("when", {}).get("in") == ["000|carrier|101"]
        )
        values = {o["value"] for o in carrier_cargo["options"]}
        assert {"000|fighter|0", "000|fighter|1", "000|infantry|0"} <= values, values
        infantry_label = next(
            o["label"] for o in carrier_cargo["options"] if o["value"] == "000|infantry|0"
        )
        assert infantry_label.endswith(f"on {pax_registry.planets[planet].name}"), (
            infantry_label
        )
        assert carrier_cargo["max"] == 3, "only 3 transportable units are present"
        effect = rules_hooks.effect_for("technologies:fl")
        assert effect is not None
        effect(state, pax_registry, "p1", {
            "move": "000|carrier|101", "trade_goods": 3,
            "cargo": ["000|fighter|0", "000|fighter|1"],
        })
    assert state.systems["101"].space_units["p1"].get("carrier", 0) == 1
    assert state.systems["101"].space_units["p1"].get("fighter", 0) == 2
    assert state.systems["000"].space_units.get("p1", {}).get("fighter", 0) == 0
    assert state.systems["000"].planet_units[planet]["p1"].get("infantry", 0) == 1, (
        "the unchosen ground force stays on its planet"
    )


@pax_ruling("C_technology/fleet-logistics/8")
def test_pax_fleet_logistics_moved_ship_transports_ground_forces(
    pax_registry: StaticDataRegistry,
) -> None:
    """Ground forces picked on a planet ride along and leave that planet."""
    state = _base(1, p1="sol")
    _tech(state, "p1", "fl")
    state.players["p1"].trade_goods = 5
    src = _add(state, "000", _system_id(pax_registry), [])
    src.space_units = {"p1": {"carrier": 1, "fighter": 1}}
    planet = pax_registry.systems[src.system_id].planets[0]
    src.planet_units[planet] = {"p1": {"infantry": 1, "mech": 1}}
    src.planet_owners[planet] = "p1"
    dst = _add(state, "101", _system_id(pax_registry), [])
    dst.space_units = {"p1": {"destroyer": 1}}
    with _bound_map(pax_registry, state), bound_registry(pax_registry):
        effect = rules_hooks.effect_for("technologies:fl")
        assert effect is not None
        effect(state, pax_registry, "p1", {
            "move": "000|carrier|101", "trade_goods": 2,
            "cargo": ["000|fighter|0", "000|infantry|0", "000|mech|0"],
        })
    arrived = state.systems["101"].space_units["p1"]
    assert arrived.get("carrier", 0) == 1 and arrived.get("fighter", 0) == 1
    assert arrived.get("infantry", 0) == 1 and arrived.get("mech", 0) == 1
    assert state.systems["000"].planet_units.get(planet, {}).get("p1", {}).get("infantry", 0) == 0
    assert state.systems["000"].planet_units.get(planet, {}).get("p1", {}).get("mech", 0) == 0


@pax_ruling("C_technology/fleet-logistics/8")
def test_pax_fleet_logistics_cargo_over_capacity_is_refused(
    pax_registry: StaticDataRegistry,
) -> None:
    """Cargo over the ship's capacity (or from another system) is refused whole: nothing is
    spent, exhausted or moved."""
    for cargo, message in (
        # A carrier holds 6; seven units cannot ride along.
        (["000|fighter|0", "000|fighter|1", "000|fighter|2", "000|fighter|3",
          "000|fighter|4", "000|fighter|5", "000|infantry|0"],
         "cannot transport that much cargo"),
        # The picked fighter sits in the destination system, not the ship's start system.
        (["101|fighter|0"], "Cargo must come from the moved ship's system"),
    ):
        state = _base(1, p1="sol")
        _tech(state, "p1", "fl")
        state.players["p1"].trade_goods = 5
        src = _add(state, "000", _system_id(pax_registry), [])
        src.space_units = {"p1": {"carrier": 1, "fighter": 6}}
        planet = pax_registry.systems[src.system_id].planets[0]
        src.planet_units[planet] = {"p1": {"infantry": 1}}
        src.planet_owners[planet] = "p1"
        dst = _add(state, "101", _system_id(pax_registry), [])
        dst.space_units = {"p1": {"destroyer": 1, "fighter": 1}}
        with _bound_map(pax_registry, state), bound_registry(pax_registry):
            effect = rules_hooks.effect_for("technologies:fl")
            assert effect is not None
            with pytest.raises(ValueError, match=message):
                effect(state, pax_registry, "p1", {
                    "move": "000|carrier|101", "trade_goods": 2, "cargo": cargo,
                })
        assert "fl" not in state.players["p1"].exhausted_technologies
        assert state.players["p1"].trade_goods == 5
        assert state.systems["000"].space_units["p1"].get("carrier", 0) == 1


def _x89_state(pax_registry: StaticDataRegistry, seed: int = 1) -> GameState:
    state = _base(seed, p1="sol")
    _tech(state, "p1", "x89c4")
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="sol")
    state.seating_order = ["p1", "p2", "p3"]
    system = _add(state, "000", "19", ["wellon"])
    system.planet_owners["wellon"] = "p2"
    system.planet_units["wellon"] = {
        "p2": {"infantry": 2, "mech": 1, "pds": 1},
    }
    state.active_system = "000"
    return state


def _x89_fire(state: GameState, pax_registry: StaticDataRegistry, **over: Any) -> None:
    ctx: dict[str, Any] = {
        "player": "p2", "base_type": "infantry", "zone": "wellon",
        "position": "000", "count": 1,
    }
    ctx.update(over)
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject="p3", ctx=ctx)


@pax_ruling("C_technology/x-89-bacterial-weapon/1", "C_technology/x-89-bacterial-weapon/2")
def test_pax_x89_first_clause_third_party(pax_registry: StaticDataRegistry) -> None:
    """Ground forces = infantry+mechs; a third party's destruction in the action counts."""
    state = _x89_state(pax_registry)
    _x89_fire(state, pax_registry)  # destroyed by p3, during p1's tactical action
    offers = [o for o in state.pending_offers if o.player_id == "p1" and "X-89" in o.label]
    assert offers, [o.label for o in state.pending_offers]
    with bound_registry(pax_registry):
        state.adopt(triggers.accept_offer(state, "p1", offers[0].id, {}))
    remaining = state.systems["000"].planet_units["wellon"].get("p2", {})
    assert remaining.get("infantry", 0) == 0 and remaining.get("mech", 0) == 0
    assert remaining.get("pds", 0) == 1, "a structure is not a ground force here"
    assert "x89c4" in state.players["p1"].exhausted_technologies


@pax_ruling("C_technology/x-89-bacterial-weapon/2")
def test_pax_x89_first_clause_conditions(pax_registry: StaticDataRegistry) -> None:
    """Clause 1 needs: owner active, planet in active system, tactical action running."""
    mutations: list[Callable[[GameState], None]] = [
        lambda s: setattr(s, "active_player_id", "p2"),
        lambda s: setattr(s, "tactical_step", None),
        lambda s: setattr(s, "active_system", "101"),
    ]
    for mutate in mutations:
        state = _x89_state(pax_registry)
        mutate(state)
        _x89_fire(state, pax_registry)
        assert not [o for o in state.pending_offers if "X-89" in o.label]


@pax_ruling("C_technology/hyper-metabolism/1")
def test_pax_hyper_metabolism_end_of_turn_token(pax_registry: StaticDataRegistry) -> None:
    """End of turn: exhaust to gain 1 token in the chosen pool; the reinforcement cap applies."""
    state = _base(1, p1="sol")
    _tech(state, "p1", "hm")
    before = (state.players["p1"].tactical_cc, state.players["p1"].fleet_cc,
              state.players["p1"].strategic_cc)
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
        offer = next(o for o in state.pending_offers if "Hyper Metabolism" in o.label)
        state.adopt(triggers.accept_offer(state, "p1", offer.id, {"pool": "fleet"}))
    after_p = state.players["p1"]
    assert (after_p.tactical_cc, after_p.fleet_cc, after_p.strategic_cc) == (
        before[0], before[1] + 1, before[2],
    )
    assert "hm" in after_p.exhausted_technologies
    # Cap: no reinforcements left -> no offer.
    state = _base(2, p1="sol")
    _tech(state, "p1", "hm")
    state.players["p1"].cc_reinf = 0
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    assert not [o for o in state.pending_offers if "Hyper Metabolism" in o.label]


@pax_ruling("C_technology/hyper-metabolism/2", "C_technology/hyper-metabolism/3")
def test_pax_hyper_metabolism_ready_cost_owner_pays(
    pax_registry: StaticDataRegistry,
) -> None:
    """Action-phase ready costs 2 influence paid by the owner (TG may pay); status is free."""
    state = _base(1, p1="sol")
    _tech(state, "p1", "hm")
    state.players["p1"].exhausted_technologies = ["hm"]
    state.players["p1"].trade_goods = 2
    state.players["p2"].trade_goods = 5
    with bound_registry(pax_registry):
        assert rules_hooks.modify(
            rules_hooks.POINT_TECHNOLOGY_READY_COST, state, "p1", 0, {"technology": "hm"}
        ) == 2
        with pytest.raises(ValueError, match="costs 2 influence"):
            exhaust.ready_technology(state, "p1", "hm")
        # The central ready-cost payment (as every readying effect calls it): the OWNER
        # (p1 here) pays, whoever the effect's player is; trade goods may pay influence.
        paid = payment.pay_ready_cost(state, pax_registry, "p1", {"trade_goods": 2}, "hm")
        exhaust.ready_technology(state, "p1", "hm", paid=paid)
        assert state.players["p1"].trade_goods == 0, "owner's trade goods paid the influence"
        assert state.players["p2"].trade_goods == 5, "nobody else pays"
        state.phase = Phase.STATUS
        state.players["p1"].exhausted_technologies = ["hm"]
        assert rules_hooks.modify(
            rules_hooks.POINT_TECHNOLOGY_READY_COST, state, "p1", 0, {"technology": "hm"}
        ) == 0
        exhaust.ready_all_technologies(state, "p1")
    assert "hm" not in state.players["p1"].exhausted_technologies


# ============================================================================ Space Dock II


def _sd2_state(
    pax_registry: StaticDataRegistry, *, faction: str = "sol", tech: str = "sd2"
) -> GameState:
    state = _base(1, p1=faction)
    _tech(state, "p1", tech)
    state.players["p1"].home_position = "100"
    system = _add(state, "000", "19", ["jord", "bereg"])
    system.planet_owners = {"jord": "p1", "bereg": "p1"}
    system.planet_units["jord"] = {"p1": {"spacedock": 1}}
    system.planet_units["bereg"] = {}
    _add(state, "100", _system_id(pax_registry), [])
    return state


@pax_ruling("C_technology/space-dock-ii/5")
def test_pax_space_dock_two_production_and_fighters(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX numbers from the card text: PRODUCTION = resources + 5, 4 fighters exempt."""
    state = _sd2_state(pax_registry)
    with bound_registry(pax_registry):
        assert planet_stats.resources_of(state, pax_registry, "jord") == 4
        assert production.system_production_value(state, None, pax_registry, "p1", "000") == 9
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
    assert report.fighter_only == 4


@pax_ruling("C_technology/space-dock-ii/1")
def test_pax_space_dock_has_no_capacity_and_exempts_per_dock(
    pax_registry: StaticDataRegistry,
) -> None:
    """A dock has no (general) capacity value; each dock exempts its fighters, per dock."""
    state = _sd2_state(pax_registry)
    with bound_registry(pax_registry):
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
        assert report.general == 0, "the dock itself contributes no general capacity"
        assert report.fighter_only == 4
        state.systems["000"].planet_units["bereg"] = {"p1": {"spacedock": 1}}
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
    assert report.fighter_only == 8, "two docks exempt per dock (PAX 4 each, point /5)"


@pax_ruling("C_technology/space-dock-ii/2")
def test_pax_space_dock_production_ignores_exhausted_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """PRODUCTION value is unaffected by whether its planet is exhausted."""
    state = _sd2_state(pax_registry)
    with bound_registry(pax_registry):
        ready = production.system_production_value(state, None, pax_registry, "p1", "000")
        state.players["p1"].exhausted_planets = ["jord"]
        exhausted = production.system_production_value(state, None, pax_registry, "p1", "000")
    assert ready == exhausted == 9


@pax_ruling("C_technology/space-dock-ii/3")
def test_pax_space_dock_two_treated_home(pax_registry: StaticDataRegistry) -> None:
    """During your turn the dock + its planet count as home; another planet does not."""
    state = _sd2_state(pax_registry)
    with bound_registry(pax_registry):
        assert board_graph.is_home_for_player(state, pax_registry, "p1", planet="jord")
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", planet="bereg")
        assert not board_graph.is_home_for_player(
            state, pax_registry, "p1", position="000"
        ), "position-only is still the true home only"
        assert board_graph.is_home_for_player(
            state, pax_registry, "p1", position="000", base_type="spacedock"
        )
        state.active_player_id = "p2"
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", planet="jord")
        assert not board_graph.dock_home_planets(state, pax_registry, "p1")


@pax_ruling("C_technology/space-dock-ii/4")
def test_pax_sarween_counts_treated_dock_only_on_turn(
    pax_registry: StaticDataRegistry,
) -> None:
    """Sarween counts a treated-home dock only in PAX and only during the owner's turn."""
    official = StaticDataRegistry()
    for registry, expected in ((official, 0), (pax_registry, 1)):
        state = _sd2_state(pax_registry)
        _tech(state, "p1", "sd2", "st")
        with bound_registry(registry):
            assert production.sarween_home_docks(state, registry, "p1") == expected
            if registry is pax_registry:
                state.active_player_id = "p2"
                assert production.sarween_home_docks(state, registry, "p1") == 0


@pax_ruling("C_technology/space-dock-ii/6")
def test_pax_space_dock_two_outside_home_objective(
    pax_registry: StaticDataRegistry,
) -> None:
    """An 'outside your home system' objective still uses the true home system."""
    from src.core import objective_progress

    state = _sd2_state(pax_registry)
    with bound_registry(pax_registry):
        assert board_graph.treated_home_planets(state, pax_registry, "p1") == {"jord"}
        assert board_graph.home_positions_by_player(state, pax_registry)["p1"] == ["100"]
        grid = state_grid.grid_from_state(state, pax_registry)
        assert objective_progress.progress(state, pax_registry, grid, "p1", "expand_borders") == 2


# ============================================================================ Floating Factory II


def _ff2_state(pax_registry: StaticDataRegistry) -> GameState:
    state = _base(1, p1="saar")
    _tech(state, "p1", "ffac2")
    state.players["p1"].home_position = "100"
    system = _add(state, "000", "19", ["jord", "bereg"])
    system.planet_owners = {"jord": "p1", "bereg": "p1"}
    system.planet_units["jord"] = {}
    system.planet_units["bereg"] = {}
    system.space_units = {"p1": {"spacedock": 1}}
    _add(state, "100", _system_id(pax_registry), [])
    return state


@pax_ruling("C_technology/floating-factory-ii/1")
def test_pax_floating_factory_not_in_fleet_pool(
    pax_registry: StaticDataRegistry,
) -> None:
    """A Floating Factory does not count toward the fleet pool; no per-system limit."""
    state = _ff2_state(pax_registry)
    state.systems["000"].space_units["p1"]["spacedock"] = 3
    with bound_registry(pax_registry):
        assert floating_structures.floats(state, "p1", "spacedock")
        assert fleet_pool.counts_toward_pool("spacedock") is False
        assert limits.fleet_pool_excess(state) is None


@pax_ruling("C_technology/floating-factory-ii/2")
def test_pax_floating_factory_produces_ground_to_space_or_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """Ground forces from a Floating Factory may go to the space area or a controlled planet."""
    from src.core.hex_grid import HexGrid
    from src.core.production import ProductionOrder

    grid = HexGrid()
    grid.place_system("000", "19")
    grid.place_system("100", "19")
    grid.build_edges()
    state = _ff2_state(pax_registry)
    state.players["p1"].trade_goods = 10
    with bound_registry(pax_registry):
        state.adopt(production.produce(
            state, grid, pax_registry, "p1", [ProductionOrder("infantry", 1, zone="space")]
        ))
        assert state.systems["000"].space_units["p1"].get("infantry") == 1
        state.adopt(production.produce(
            state, grid, pax_registry, "p1", [ProductionOrder("infantry", 1, zone="jord")]
        ))
    assert state.systems["000"].planet_units["jord"]["p1"].get("infantry") == 1


def _line_grid(pax_registry: StaticDataRegistry, system_ids: list[str]) -> Any:
    from src.core.hex_grid import Hex, HexGrid

    positions = ["000", "101", "201", "301"][: len(system_ids)]
    grid = HexGrid()
    for q, (position, sid) in enumerate(zip(positions, system_ids, strict=True)):
        grid.place_system(position, sid, hex_override=Hex(q, 0, -q))
    grid.build_edges()
    return grid


@pax_ruling("C_technology/floating-factory-ii/3")
def test_pax_floating_factory_moves_in_and_produces_same_action(
    pax_registry: StaticDataRegistry,
) -> None:
    """It may move into the active system and use PRODUCTION in the same tactical action."""
    from src.core.production import ProductionOrder

    state = _ff2_state(pax_registry)
    state.systems["000"].space_units = {}
    state.systems["101"] = SystemState(
        position="101", system_id="19", space_units={"p1": {"spacedock": 1}}
    )
    state.active_system = "101"
    state.tactical_step = TacticalStep.MOVEMENT
    state.players["p1"].trade_goods = 10
    grid = _line_grid(pax_registry, ["19", "19"])
    # Rebind positions: factory system 101 is the active one; move 000->101 is backwards, so
    # place the factory in 000 and activate 101 instead.
    state.systems["000"].space_units = {"p1": {"spacedock": 1}}
    state.systems["101"].space_units = {}
    state.active_system = "101"
    with bound_registry(pax_registry):
        state.adopt(movement.move_fleet(
            state, grid, pax_registry, "000", {"spacedock": 1}, {}, "p1", route=["000", "101"]
        ))
        assert state.systems["101"].space_units["p1"].get("spacedock") == 1
        state.tactical_step = TacticalStep.PRODUCTION
        state.adopt(production.produce(
            state, grid, pax_registry, "p1", [ProductionOrder("fighter", 1)]
        ))
    assert state.systems["101"].space_units["p1"].get("fighter") == 1


@pax_ruling("C_technology/floating-factory-ii/4")
def test_pax_floating_factory_gravity_drive_affects_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """Ship-movement effects (here Gravity Drive) may affect a Floating Factory."""
    state = _ff2_state(pax_registry)
    for pos in ("101", "201", "301"):
        state.systems[pos] = SystemState(position=pos, system_id="19")
    state.active_system = "301"
    grid = _line_grid(pax_registry, ["19", "19", "19", "19"])
    route = ["000", "101", "201", "301"]
    with bound_registry(pax_registry):
        assert not movement.can_move(
            state, grid, pax_registry, "000", "spacedock", "p1", route=route
        )[0], "move 2 cannot make 3 hops"
        _tech(state, "p1", "ffac2", "gd")
        assert movement.can_move(
            state, grid, pax_registry, "000", "spacedock", "p1", route=route, boost=True
        )[0], "Gravity Drive +1 applies to the factory"


@pax_ruling("C_technology/floating-factory-ii/5")
def test_pax_floating_factory_rift_roll_and_bonus(
    pax_registry: StaticDataRegistry,
) -> None:
    """It rolls for removal leaving a gravity rift and receives the rift +1 to movement."""
    state = _ff2_state(pax_registry)
    state.systems["000"].system_id = "67"  # Cormund: a natural gravity rift
    state.systems["000"].planet_units = {"cormund": {}}
    state.systems["000"].planet_owners = {"cormund": "p1"}
    for pos in ("101", "201", "301"):
        state.systems[pos] = SystemState(position=pos, system_id="19")
    state.active_system = "301"
    grid = state_grid.grid_from_state(state, pax_registry)
    route = ["000", "101", "201", "301"]
    with bound_registry(pax_registry):
        assert movement.rift_roll_nodes(state, grid, route, "p1") == ["000"]
        assert movement.rift_bonus(state, grid, route, "p1") == 1
        assert movement.can_move(
            state, grid, pax_registry, "000", "spacedock", "p1", route=route
        )[0], "move 2 + rift 1 makes the 3-hop route"


@pax_ruling("C_technology/floating-factory-ii/6")
def test_pax_floating_factory_home_scope(pax_registry: StaticDataRegistry) -> None:
    """During your turn the factory and YOUR planets in its system count as home."""
    state = _ff2_state(pax_registry)
    system = state.systems["000"]
    system.planet_owners["arnor"] = "p2"
    system.planet_units["arnor"] = {}
    state.systems["100"].planet_owners = {"wellon": "p1"}
    with bound_registry(pax_registry):
        assert board_graph.dock_home_planets(state, pax_registry, "p1") == {"jord", "bereg"}
        assert board_graph.is_treated_home_dock(state, pax_registry, "p1", "000")
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", planet="arnor")
        state.active_player_id = "p2"
        assert board_graph.dock_home_planets(state, pax_registry, "p1") == set()


@pax_ruling("C_technology/floating-factory-ii/7")
def test_pax_floating_factory_blockaded_is_destroyed(
    pax_registry: StaticDataRegistry,
) -> None:
    """A blockaded Floating Factory is destroyed."""
    state = _ff2_state(pax_registry)
    state.systems["000"].space_units["p2"] = {"destroyer": 1}
    with bound_registry(pax_registry):
        assert floating_structures.is_blockaded(state, "p1", "000")
        destroyed = floating_structures.destroy_blockaded(state, "000")
    assert destroyed == {"p1": {"spacedock": 1}}
    assert not state.systems["000"].space_units.get("p1")


# ============================================================================ Dimensional Tear II


def _dt2_state(pax_registry: StaticDataRegistry, *, faction: str = "cabal") -> GameState:
    state = _base(1, p1=faction)
    _tech(state, "p1", "dt2")
    state.players["p1"].home_position = "100"
    system = _add(state, "000", "19", ["wellon"])
    system.planet_owners = {"wellon": "p1"}
    system.planet_units["wellon"] = {}
    system.space_units = {"p1": {"spacedock": 1, "cruiser": 1}}
    _add(state, "100", _system_id(pax_registry), [])
    return state


@pax_ruling("C_technology/dimensional-tear-ii/1")
def test_pax_dimensional_tear_is_an_anomaly(pax_registry: StaticDataRegistry) -> None:
    """A system containing it is an anomaly and qualifies for Make History."""
    from src.core import objective_progress

    state = _dt2_state(pax_registry)
    with bound_registry(pax_registry):
        grid = state_grid.grid_from_state(state, pax_registry)
        assert "GRAVITY_RIFT" in grid.anomalies_at("000")
        assert objective_progress.progress(state, pax_registry, grid, "p1", "make_history") == 1


@pax_ruling("C_technology/dimensional-tear-ii/2")
def test_pax_multiple_tears_no_additional_effect(
    pax_registry: StaticDataRegistry,
) -> None:
    """Multiple Dimensional Tears in one system have no additional effects."""
    state = _dt2_state(pax_registry)
    state.systems["000"].planet_units["wellon"] = {"p1": {"spacedock": 1}}
    with bound_registry(pax_registry):
        grid = state_grid.grid_from_state(state, pax_registry)
        assert movement.rift_bonus(state, grid, ["000", "100"], "p1") == 1
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
    assert report.fighter_only == 13, "a second tear does not double the exemption"


@pax_ruling("C_technology/dimensional-tear-ii/3")
def test_pax_same_rift_repeated_bonus_once_rolls_each(
    pax_registry: StaticDataRegistry,
) -> None:
    """Same rift several times: +1 only once, but a removal roll on each exit."""
    state = _base(1, p1="sol")
    _add(state, "000", "67", ["cormund"]).space_units = {"p2": {"cruiser": 1}}
    _add(state, "101", "19", ["wellon"])
    _add(state, "201", "19", ["wellon"])
    grid = state_grid.grid_from_state(state, pax_registry)
    route = ["000", "101", "000", "101", "201"]
    with bound_registry(pax_registry):
        assert movement.rift_bonus(state, grid, route, "p2") == 1
        assert movement.rift_roll_nodes(state, grid, route, "p2") == ["000", "000"]


@pax_ruling("C_technology/dimensional-tear-ii/4")
def test_pax_tear_in_natural_rift_owner_no_roll(
    pax_registry: StaticDataRegistry,
) -> None:
    """In a system already a gravity rift, the tear owner's ships do not roll."""
    state = _dt2_state(pax_registry)
    state.systems["000"].system_id = "67"
    state.systems["000"].planet_units = {"cormund": {"p1": {"spacedock": 1}}}
    state.systems["000"].planet_owners = {"cormund": "p1"}
    state.systems["000"].space_units = {"p1": {"cruiser": 1}}
    with bound_registry(pax_registry):
        assert not movement_paths.rolls_at(state, "p1", "000")
        assert movement_paths.rolls_at(state, "p2", "000")


@pax_ruling("C_technology/dimensional-tear-ii/5")
def test_pax_tear_in_nebula_bonus_after_nebula(
    pax_registry: StaticDataRegistry,
) -> None:
    """In a nebula the rift +1 applies after the nebula sets the move value to 1."""
    state = _dt2_state(pax_registry)
    state.systems["000"].system_id = "42"  # nebula tile
    state.systems["000"].planet_units = {}
    state.systems["000"].planet_owners = {}
    state.systems["101"] = SystemState(position="101", system_id="19")
    state.systems["102"] = SystemState(position="102", system_id="19")
    state.active_system = "102"
    grid = state_grid.grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        map_anomalies.sync_grid(grid, state)
        assert grid.anomalies_at("000") >= {"NEBULA", "GRAVITY_RIFT"}
        assert movement.rift_bonus(state, grid, ["000", "101", "102"], "p1") == 1
        assert movement.can_move(
            state, grid, pax_registry, "000", "cruiser", "p1", route=["000", "101", "102"]
        ) == (True, "")


@pax_ruling("C_technology/dimensional-tear-ii/6")
def test_pax_tear_destroyed_token_removed(pax_registry: StaticDataRegistry) -> None:
    """If the plastic figure is destroyed, the token (rift) is removed too."""
    state = _dt2_state(pax_registry)
    with bound_registry(pax_registry):
        assert "GRAVITY_RIFT" in map_anomalies.extra_anomalies(state).get("000", set())
        unit_ops.remove_units(
            state, state.systems["000"], "space", "p1", "spacedock", 1,
            unit_ops.UnitCause.DESTROYED,
        )
        assert "GRAVITY_RIFT" not in map_anomalies.extra_anomalies(state).get("000", set())


@pax_ruling("C_technology/dimensional-tear-ii/7")
def test_pax_dimensional_tear_two_clauses(pax_registry: StaticDataRegistry) -> None:
    """PAX: owner's ships do not roll; 13 fighters exempt; dock+planet home on your turn."""
    state = _dt2_state(pax_registry)
    state.systems["000"].planet_units["wellon"] = {"p1": {"spacedock": 1}}
    state.systems["000"].space_units = {"p1": {"fighter": 13}}
    with bound_registry(pax_registry):
        assert not movement_paths.rolls_at(state, "p1", "000")
        assert capacity.capacity_report(state, pax_registry, "000", "p1").fighter_only == 13
        assert capacity.players_with_excess(state, pax_registry, "000") == []
        assert board_graph.is_home_for_player(state, pax_registry, "p1", planet="wellon")
        assert board_graph.is_treated_home_dock(state, pax_registry, "p1", "000")
        state.active_player_id = "p2"
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", planet="wellon")


@pax_ruling("C_technology/dimensional-tear-ii/8")
def test_pax_valefar_copies_dimensional_tear_two(
    pax_registry: StaticDataRegistry,
) -> None:
    """Nekro copying DT II: its dock systems are gravity rifts for the Vuil'raith player."""
    state = _dt2_state(pax_registry)
    state.players["p2"].faction = "nekro"
    _tech(state, "p2", "vax")
    state.systems["101"] = SystemState(
        position="101", system_id="19", space_units={"p2": {"spacedock": 1}}
    )
    with bound_registry(pax_registry):
        assert "GRAVITY_RIFT" not in map_anomalies.extra_anomalies(state).get("101", set())
        technology.assimilate(state, "p2", "vax", "dt2")
        assert "GRAVITY_RIFT" in map_anomalies.extra_anomalies(state)["101"]
        assert movement_paths.rolls_at(state, "p1", "101"), "the Vuil'raith rolls there"
        assert not movement_paths.rolls_at(state, "p2", "101")
        assert not movement_paths.rolls_at(state, "p1", "000"), "its own tear: still no roll"


# ============================================================================ 4X41C "Helios" V2


def _helios_state(pax_registry: StaticDataRegistry) -> GameState:
    state = _base(1, p1="bastion")
    _tech(state, "p1", "helios2")
    state.players["p1"].home_position = "100"
    system = _add(state, "000", "19", ["jord"])
    system.planet_owners = {"jord": "p1"}
    system.planet_units["jord"] = {"p1": {"spacedock": 1}}
    _add(state, "100", _system_id(pax_registry), [])
    return state


@pax_ruling("C_technology/4x41c-helios-v2/1", "C_technology/4x41c-helios-v2/2")
def test_pax_helios_v2_resources_and_production(
    pax_registry: StaticDataRegistry,
) -> None:
    """+2 resources (V1/V2 do not stack); PRODUCTION from the modified value."""
    state = _helios_state(pax_registry)
    with bound_registry(pax_registry):
        assert planet_stats.resources_of(state, pax_registry, "jord") == 6, "4 + 2, not +1, not +3"
        value = production.system_production_value(state, None, pax_registry, "p1", "000")
    assert value == 11, "(4 + 2) + 5 from the modified resource value"
    # V1 alone gives +1: the bonuses replace, never stack.
    state = _helios_state(pax_registry)
    state.players["p1"].technologies = []
    with bound_registry(pax_registry):
        assert planet_stats.resources_of(state, pax_registry, "jord") == 5


@pax_ruling("C_technology/4x41c-helios-v2/3")
def test_pax_helios_v2_fighters_and_home(pax_registry: StaticDataRegistry) -> None:
    """Up to 4 fighters exempt; dock and its planet count as home during your turn."""
    state = _helios_state(pax_registry)
    with bound_registry(pax_registry):
        assert capacity.capacity_report(state, pax_registry, "000", "p1").fighter_only == 4
        assert board_graph.is_home_for_player(state, pax_registry, "p1", planet="jord")
        assert board_graph.is_treated_home_dock(state, pax_registry, "p1", "000")
        state.active_player_id = "p2"
        assert not board_graph.is_home_for_player(state, pax_registry, "p1", planet="jord")


# ============================================================================ the suite


CASES = [
    _pm_case,
    _it_case,
    _yso_case,
    _ic_case,
    _l4_case,
    _is_case,
    _scc_case,
    _lgf_case,
    _vpw_case,
    _mr_case,
    _ds_case,
    _ah_case,
    _bio_case,
    _htp_case,
]


@pytest.fixture(scope="module")
def registries() -> tuple[StaticDataRegistry, StaticDataRegistry]:
    return StaticDataRegistry(), StaticDataRegistry(content_set=variants.PAX)


@pytest.mark.parametrize("build", CASES, ids=lambda fn: fn().component_key)
def test_pax_faction_technology(
    build: Any, registries: tuple[StaticDataRegistry, StaticDataRegistry]
) -> None:
    official, pax = registries
    run_pax_case(build(), state_factory=_base, official=official, pax=pax)

