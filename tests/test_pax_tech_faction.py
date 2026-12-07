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
    action_cards,
    battle,
    board_graph,
    command_tokens,
    control,
    economy,
    rules_hooks,
    spend_scope,
    state_grid,
    triggers,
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
    state.custodians_removed = True  # no Custodians payment: 3 infantry instead of 2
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
            mecatol_infantry(run) == 3 and run.after.invasion is not None,
            "PAX Lazax Gate Folding: 3 infantry committed to Mecatol, invasion open",
        ),
        outcome=lambda run: (mecatol_infantry(run), run.after.invasion is not None),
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
    """User decision 2026-12-06: 1 more infantry whenever the Winnu do not hold the token."""
    assert _lgf_infantry("board", None) == 3, "token still on Mecatol Rex"
    assert _lgf_infantry("gone", "p2") == 3, "another player holds the token"
    assert _lgf_infantry("gone", "p1") == 2, "the Winnu hold the token"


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
    previous_provider = board_graph._PROVIDER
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
    previous_provider = board_graph._PROVIDER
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


def test_impulse_core_pax_refuses_fourth_ship() -> None:
    """Impulse Core PAX: the ACTION is refused when destroying a 4th ship."""
    registry = _pax()
    sid = _system_id(registry)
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
            effect(state, registry, "p1", {
                "system": "000|101|p2",
                "ships:cruiser": 4,
            })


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

