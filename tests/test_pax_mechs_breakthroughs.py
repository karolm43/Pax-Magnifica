"""PAX mechs and breakthroughs (T-0116, R67 §67.8, R67 §67.12).

One ``PaxCardCase`` per card clause: the same setup and act run once in an official game and once
in a PAX game (same seed, same real map), so the official card stays untouched and the PAX text
produces its own result. The acts drive the engine's own paths - ``faction_components.play``,
``production.produce``, ``battle.start_combat``, the invasion and Establish Control steps,
``tactical.end_tactical_action``, ``turn_flow.next_round`` - and fire the combat events the engine
fires where a full combat would only add dice noise (the convention of ``tests/factions``).
API scenarios for every offer are in ``tests/factions/test_flows_<faction>.py``.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    agenda_phase,
    battle,
    board_graph,
    capture,
    control,
    faction_components,
    invasion,
    movement,
    objective_progress,
    payment,
    plots,
    production,
    rules_hooks,
    ship_roles,
    strategic_action,
    tactical,
    triggers,
    turn_flow,
    unit_ops,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    PlotCard,
    SystemState,
    TacticalStep,
    TimingWindow,
    WindowType,
)
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.factions.test_firmament import _state as firmament_state
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bound_registry, run_pax_case
from tests.test_invasion import _fight
from tests.test_invasion import _state as invasion_state
from tests.test_pax_ruling_coverage import pax_ruling

# Ring 1 of the map: 101 = Muaat home (04, planet muaat), 102 = Vefutii (20), 103 = Thibah (21),
# 104 = supernova (43), 105 = Tar'mann (22); 000 = Mecatol (18). Neighbours: 101-102-103-104-105.
_HOME, _PLAIN, _RIVAL, _NOVA, _FAR, _MECATOL = "101", "102", "103", "104", "105", "000"
_TILES = {_MECATOL: "18", _HOME: "04", _PLAIN: "20", _RIVAL: "21", _NOVA: "43", _FAR: "22"}


def _ring(seed: int, p1: str = "muaat", p2: str = "sol") -> GameState:
    systems = {pos: SystemState(position=pos, system_id=tile) for pos, tile in _TILES.items()}
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction=p1, home_position=_HOME),
            "p2": PlayerState(player_id="p2", color="blue", faction=p2),
        },
        systems=systems,
        rng_seed=seed,
    )
    for player in state.players.values():
        player.cc_reinf = 8
        player.strategic_cc = 2
    return state


def _muaat(seed: int) -> GameState:
    return _ring(seed, "muaat")


def _arborec(seed: int) -> GameState:
    return _ring(seed, "arborec")


def _yin(seed: int) -> GameState:
    return _ring(seed, "yin")


def _winnu(seed: int) -> GameState:
    return _ring(seed, "winnu")


def _sardakk(seed: int) -> GameState:
    return _ring(seed, "sardakk")


def _mentak(seed: int) -> GameState:
    state = invasion_state(seed=seed)  # tile 09 = maaluuk + druaa, p1 attacks in INVASION
    state.players["p1"].faction = "mentak"
    state.players["p2"].faction = "sol"
    return state


def _xxcha(seed: int) -> GameState:
    return _ring(seed, "xxcha")


def _owner(state: GameState, position: str, planet: str, owner: str) -> None:
    system = state.systems[position]
    system.planet_owners[planet] = owner
    state.players[owner].controlled_planets.append(planet)


def _units(
    state: GameState, position: str, planet: str, player: str, units: dict[str, int]
) -> None:
    system = state.systems[position]
    system.planet_units.setdefault(planet, {}).setdefault(player, {}).update(units)


def _on(run: PaxRun, position: str, planet: str, player: str = "p1") -> dict[str, int]:
    return dict(run.after.systems[position].planet_units.get(planet, {}).get(player, {}))


def _offers(state: GameState, player: str, label: str) -> list[Any]:
    return [o for o in triggers.offers_for(state, player) if label in o.label]


def _accept(
    state: GameState, player: str, label: str, params: dict[str, Any] | None = None
) -> GameState:
    return triggers.accept_offer(state, player, _offers(state, player, label)[0].id, params or {})


def _noted(run: PaxRun, component: str) -> bool:
    return any(note.get("component") == component for note in run.after.ability_notes)


def _check(condition: bool, message: str) -> None:
    assert condition, message


def _case(
    key: str,
    state_factory: Any,
    *,
    setup: Any,
    act: Any,
    official: Any,
    pax: Any,
    outcome: Any,
    mechanisms: tuple[str, ...] = ("bot-legal-moves",),
    same_in_both: bool = False,
    label: str | None = None,
) -> tuple[PaxCardCase, Any]:
    case = PaxCardCase(
        component_key=key, setup=setup, act=act, expect_official=official, expect_pax=pax,
        outcome=outcome, mechanisms=mechanisms, visible=False, same_in_both=same_in_both,
        label=label,
    )
    return case, state_factory


def _run(
    pair: tuple[PaxCardCase, Any], registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    case, factory = pair
    run_pax_case(case, state_factory=factory, official=registry, pax=pax_registry)


# =============================================================================== Ember Colossus


def _ember_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    system = state.systems[_PLAIN]
    system.space_units["p1"] = {"flagship": 1}
    _units(state, _PLAIN, "vefutii", "p1", {"mech": 1})
    _owner(state, _PLAIN, "vefutii", "p1")


def _ember_act(game: PaxGame) -> GameState:
    """The Inferno (the flagship's ACTION) in the system of a Colossus; answer its offer if any."""
    after, _ = faction_components.play(
        game.state, game.registry, "p1", "unit", "muaat_flagship", {}
    )
    if _offers(after, "p1", "Ember Colossus"):
        after = _accept(after, "p1", "Ember Colossus", {"mechs": [f"{_PLAIN}|vefutii|0"]})
    return after


@pax_ruling("C_units/ember-colossus/3")
def test_ember_colossus_flagship_ability(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: "your STAR FORGE faction ability or your flagship's ability in this system or an
    adjacent system" - the flagship's ACTION now places the infantry (F_muaat.md:84)."""

    def official(run: PaxRun) -> None:
        _check(_on(run, _PLAIN, "vefutii") == {"mech": 1}, "no infantry in an official game")
        _check(not _offers(run.after, "p1", "Ember Colossus"), "no Colossus offer")

    def pax(run: PaxRun) -> None:
        _check(_on(run, _PLAIN, "vefutii") == {"mech": 1, "infantry": 1}, "1 infantry")
        _check(run.after.systems[_PLAIN].space_units["p1"].get("cruiser") == 1, "The Inferno ran")
        _check(_noted(run, "units:muaat_mech"), "Activity note")

    _run(
        _case("units:muaat_mech", _muaat, setup=_ember_setup, act=_ember_act, official=official,
              pax=pax, outcome=lambda run: _on(run, _PLAIN, "vefutii"),
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


def _forge_act(game: PaxGame) -> GameState:
    """Star Forge from the home war sun; the Colossus in an ADJACENT system answers."""
    board_graph.bind_grid_provider(lambda: game.grid)  # adjacency reads the bound map
    try:
        after, _ = faction_components.play(
            game.state, game.registry, "p1", "ability", "star_forge",
            {"position": _HOME, "unit": "destroyer"},
        )
        return _accept(after, "p1", "Ember Colossus", {"mechs": [f"{_PLAIN}|vefutii|0"]})
    finally:
        board_graph.bind_grid_provider(None)


def _forge_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    state.systems[_HOME].space_units["p1"] = {"warsun": 1}
    _units(state, _PLAIN, "vefutii", "p1", {"mech": 1})
    _owner(state, _PLAIN, "vefutii", "p1")


def test_ember_colossus_star_forge_adjacent(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The unchanged Star Forge clause (adjacent system) works under the PAX card too."""

    def both(run: PaxRun) -> None:
        _check(_on(run, _PLAIN, "vefutii") == {"mech": 1, "infantry": 1}, "infantry next door")

    _run(
        _case("units:muaat_mech", _muaat, setup=_forge_setup, act=_forge_act, official=both,
              pax=both, outcome=lambda run: _on(run, _PLAIN, "vefutii"), same_in_both=True,
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


# =============================================================================== Letani Behemoth


def _dock_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    state.active_system = _HOME
    state.tactical_step = TacticalStep.PRODUCTION
    state.players["p1"].trade_goods = 10
    _units(state, _HOME, "muaat", "p1", {"spacedock": 1})
    _owner(state, _HOME, "muaat", "p1")


def _produce_mech_act(game: PaxGame) -> GameState | None:
    try:
        return production.produce(
            game.state, game.grid, game.registry, "p1",
            [production.ProductionOrder("mech", 1, "muaat")],
        )
    except ValueError:
        return None  # a refused order leaves the state as it was


def test_letani_cannot_be_produced_by_a_space_dock(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def official(run: PaxRun) -> None:
        _check(_on(run, _HOME, "muaat").get("mech") == 1, "a dock produces the official mech")

    def pax(run: PaxRun) -> None:
        _check(_on(run, _HOME, "muaat").get("mech", 0) == 0, "no mech from a space dock")

    _run(
        _case("units:arborec_mech", _arborec, setup=_dock_setup, act=_produce_mech_act,
              official=official, pax=pax,
              outcome=lambda run: _on(run, _HOME, "muaat").get("mech", 0)),
        registry, pax_registry,
    )


def _letani_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _dock_setup(state, _registry)
    _units(state, _HOME, "muaat", "p1", {"mech": 1, "infantry": 1})
    state.systems[_HOME].space_units["p1"] = {"carrier": 1}
    state.active_system = _PLAIN
    state.tactical_step = TacticalStep.MOVEMENT


def _cargo(run: PaxRun) -> list[str]:
    """Base types the route preview offers to pick up from the planet."""
    with bound_registry(run.registry):
        return sorted(
            c.base_type
            for c in movement.route_cargo(run.after, run.registry, [_HOME, _PLAIN], "p1")
            if c.zone == "muaat"
        )


@pax_ruling("C_units/letani-behemoth/5")
def test_letani_cannot_be_transported_off_a_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def move(game: PaxGame) -> GameState:
        return movement.move_fleet(
            game.state, game.grid, game.registry, _HOME, {"carrier": 1},
            [movement.CargoPickup("mech", 1, "muaat")], "p1",
        )

    def act(game: PaxGame) -> GameState | None:
        try:
            return move(game)
        except ValueError:
            return None  # a refused move leaves the state as it was

    def official(run: PaxRun) -> None:
        _check(_cargo(run) == ["infantry", "mech"] or run.after.systems[_PLAIN].space_units[
            "p1"].get("mech") == 1, "the official mech is picked up and moved")
        _check(run.after.systems[_PLAIN].space_units["p1"].get("mech") == 1, "mech arrived")

    def pax(run: PaxRun) -> None:
        _check(_cargo(run) == ["infantry"], "the Letani is not offered as cargo")
        _check(_on(run, _HOME, "muaat").get("mech") == 1, "the Letani stays on its planet")
        with bound_registry(run.registry), pytest.raises(ValueError, match="cannot be transported"):
            move(run.game)
        # Retreat leaves it behind too: the retreat load never offers the Letani as cargo.
        from src.core import retreat

        with bound_registry(run.registry):
            _check(
                "mech" in movement.planet_cargo_forbidden(run.after, "p1"),
                "the Letani is planet-bound for every transport reader",
            )
            load_types = {
                item.base_type
                for item in retreat.retreat_load(run.after, run.registry, _HOME, "p1").items
            }
        _check("mech" not in load_types, "retreat does not offer the Letani")
        _check("infantry" in load_types, "ordinary ground forces still retreat as cargo")

    _run(
        _case("units:arborec_mech", _arborec, setup=_letani_setup, act=act, official=official,
              pax=pax, outcome=lambda run: _on(run, _HOME, "muaat").get("mech", 0)),
        registry, pax_registry,
    )


@pax_ruling(
    "C_units/letani-behemoth/1", "C_units/letani-behemoth/3", "C_units/letani-behemoth/4"
)
def test_letani_is_a_structure_and_a_ground_force(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def capturable(run: PaxRun, owner: str = "p1") -> bool:
        with bound_registry(run.registry):
            return capture.capturable("mech", run.after, owner)

    def official(run: PaxRun) -> None:
        with bound_registry(run.registry):
            _check(not ship_roles.ground_force_structures(run.after, "p1"), "plain mech")
        _check(capturable(run), "an official mech is capturable")

    def pax(run: PaxRun) -> None:
        with bound_registry(run.registry):
            _check(ship_roles.ground_force_structures(run.after, "p1") == {"mech"}, "structure")
            # C_units letani/1 + /3: a mech is a ground force, and this one is both.
            _check("mech" in ship_roles.ground_types(run.after, "p1"), "a ground force")
            # A Letani alone outside the home system adds no structure to a scoring objective.
            probe = run.after.clone()
            probe.systems[_PLAIN].planet_units = {"probe": {"p1": {"mech": 1}}}
            probe.systems[_PLAIN].planet_owners = {"probe": "p1"}
            progress, _need, _can = objective_progress.evaluate(
                probe, run.registry, run.game.grid, "p1", "infrastructure"
            )
        _check(progress == 0, "not a structure for scoring objectives")
        _check(not capturable(run), "a structure is not captured")
        _check(capturable(run, "p2"), "other players' mechs still are")

    _run(
        _case("units:arborec_mech", _arborec, setup=_letani_setup, act=lambda _g: None,
              official=official, pax=pax, outcome=capturable),
        registry, pax_registry,
    )


def test_letani_is_not_a_structure_for_scoring_objectives(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """"... but it cannot be treated as a structure for the purpose of scoring objectives":
    Build Defenses counts the dock and PDS only (official), and PAX Improve Infrastructure does
    not count a system whose only unit is a Letani."""

    def official(run: PaxRun) -> None:
        with bound_registry(run.registry):
            progress, _need, _can = objective_progress.evaluate(
                run.after, run.registry, run.game.grid, "p1", "build_defenses"
            )
        _check(progress == 1, f"only the space dock counts, got {progress}")

    def pax(run: PaxRun) -> None:
        with bound_registry(run.registry):
            probe = run.after.clone()
            probe.systems[_PLAIN].planet_units = {"probe": {"p1": {"mech": 1}}}
            probe.systems[_PLAIN].planet_owners = {"probe": "p1"}
            progress, _need, _can = objective_progress.evaluate(
                probe, run.registry, run.game.grid, "p1", "infrastructure"
            )
        _check(progress == 0, f"the Letani is not a structure, got {progress}")

    _run(
        _case("units:arborec_mech", _arborec, setup=_letani_setup, act=lambda _g: None,
              official=official, pax=pax, outcome=lambda _run: 0, same_in_both=True),
        registry, pax_registry,
    )


# ==================================================================================== Moll Terminus


def _moll_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    system = state.systems["000"]
    system.space_units["p1"] = {"mech": 1, "infantry": 1}
    system.planet_units["maaluuk"] = {"p2": {"spacedock": 1}}
    system.planet_owners["maaluuk"] = "p2"
    state.players["p2"].controlled_planets = ["maaluuk"]


def _moll_act(game: PaxGame) -> GameState:
    """Land on a planet whose owner has a structure but no ground forces; take it; end the step."""
    state = invasion.begin_invasion(game.state, game.grid, game.registry)
    state = invasion.commit_ground_forces(
        state, game.registry, {"maaluuk": {"mech": 1, "infantry": 1}}
    )
    state = invasion.advance(state, game.grid, game.registry)
    while state.invasion is not None and state.invasion.phase is not InvasionPhase.ESTABLISH:
        state = invasion.advance(state, game.grid, game.registry)
    return invasion.clear_invasion(state)


def test_moll_terminus_trade_goods_for_destroyed_structures(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def official(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 0, "the official Moll gains nothing")
        _check(run.after.systems["000"].planet_owners["maaluuk"] == "p1", "planet taken")

    def pax(run: PaxRun) -> None:
        _check(run.after.systems["000"].planet_owners["maaluuk"] == "p1", "planet taken")
        _check("p2" not in run.after.systems["000"].planet_units["maaluuk"], "dock destroyed")
        _check(run.after.players["p1"].trade_goods == 2, "2 trade goods (card text)")
        _check(_noted(run, "units:mentak_mech"), "Activity note")

    _run(
        _case("units:mentak_mech", _mentak, setup=_moll_setup, act=_moll_act, official=official,
              pax=pax, outcome=lambda run: run.after.players["p1"].trade_goods),
        registry, pax_registry,
    )


def test_moll_terminus_needs_a_destroyed_structure_on_its_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """No structure destroyed (the planet had none) or the Moll stands on another planet: 0."""

    def setup(state: GameState, _r: StaticDataRegistry) -> None:
        _moll_setup(state, _r)
        system = state.systems["000"]
        system.planet_units["maaluuk"] = {}  # nothing to destroy
        system.planet_owners["maaluuk"] = "p2"

    def none_gained(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 0, "no structure destroyed, no trade goods")

    _run(
        _case("units:mentak_mech", _mentak, setup=setup, act=_moll_act, official=none_gained,
              pax=none_gained, outcome=lambda run: run.after.players["p1"].trade_goods,
              same_in_both=True),
        registry, pax_registry,
    )


def _moll_system_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    system = state.systems["000"]
    _owner(state, "000", "maaluuk", "p1")
    system.planet_units["maaluuk"] = {"p1": {"mech": 1}}  # the Moll Terminus
    system.space_units["p1"] = {"infantry": 3}
    system.planet_units["druaa"] = {"p2": {"mech": 1}}  # ANOTHER planet of the same system
    system.planet_owners["druaa"] = "p2"
    state.players["p2"].controlled_planets = ["druaa"]


def _moll_system_act(game: PaxGame) -> GameState:
    state = invasion.begin_invasion(game.state, game.grid, game.registry)
    state = invasion.commit_ground_forces(state, game.registry, {"druaa": {"infantry": 3}})
    state = invasion.advance(state, game.grid, game.registry)
    return battle.start_combat(state, game.grid, game.registry, "druaa")


@pax_ruling("C_units/moll-terminus/2")
def test_moll_terminus_denies_sustain_damage_in_the_whole_system(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: "Other players' ground forces in this system cannot use SUSTAIN DAMAGE" - also on
    the planet the Moll is not standing on."""

    def sustain(run: PaxRun) -> bool:
        with bound_registry(run.registry):
            units = battle.side_units(run.after, run.game.grid, run.registry, "p2")
        return any(u.sustain for u in units if u.base_type == "mech")

    def official(run: PaxRun) -> None:
        _check(sustain(run), "the official Moll only reaches its own planet")

    def pax(run: PaxRun) -> None:
        _check(not sustain(run), "no SUSTAIN DAMAGE anywhere in the system")

    _run(
        _case("units:mentak_mech", _mentak, setup=_moll_system_setup, act=_moll_system_act,
              official=official, pax=pax, outcome=sustain),
        registry, pax_registry,
    )


def _moll_space_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    system = state.systems["000"]
    _owner(state, "000", "maaluuk", "p1")
    system.planet_units["maaluuk"] = {"p1": {"infantry": 1}}
    system.space_units["p1"] = {"mech": 1, "infantry": 3}  # the Moll stays in the space area
    system.planet_units["druaa"] = {"p2": {"mech": 1}}  # ANOTHER planet of the same system
    system.planet_owners["druaa"] = "p2"
    state.players["p2"].controlled_planets = ["druaa"]


def _moll_space_act(game: PaxGame) -> GameState:
    state = invasion.begin_invasion(game.state, game.grid, game.registry)
    state = invasion.commit_ground_forces(state, game.registry, {"druaa": {"infantry": 3}})
    state = invasion.advance(state, game.grid, game.registry)
    return battle.start_combat(state, game.grid, game.registry, "druaa")


@pax_ruling("C_units/moll-terminus/2")
def test_moll_terminus_in_space_denies_sustain_damage_in_the_system(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: a Moll Terminus in the SPACE area still denies SUSTAIN DAMAGE to the players'
    ground forces on every planet of the system (review fix 1)."""

    def sustain(run: PaxRun) -> bool:
        with bound_registry(run.registry):
            units = battle.side_units(run.after, run.game.grid, run.registry, "p2")
        return any(u.sustain for u in units if u.base_type == "mech")

    def official(run: PaxRun) -> None:
        _check(sustain(run), "the official Moll only reaches its own planet")

    def pax(run: PaxRun) -> None:
        _check(not sustain(run), "the Moll in orbit denies sustain on the planet")

    _run(
        _case("units:mentak_mech", _mentak, setup=_moll_space_setup, act=_moll_space_act,
              official=official, pax=pax, outcome=sustain),
        registry, pax_registry,
    )


def _mentak_arborec(seed: int) -> GameState:
    state = _mentak(seed)
    state.players["p2"].faction = "arborec"  # the defender's Letani is a structure only in PAX
    return state


def _fight_keeping(state: GameState, grid: Any, registry: StaticDataRegistry, planet: str,
                   *, keep: str, kill: str) -> GameState:
    """Real ground combat; ``keep`` never takes a hit, ``kill`` does (the Moll stays alive)."""
    state = battle.start_combat(state, grid, registry, planet)
    for _ in range(40):
        combat = state.active_combat
        if combat is None or combat.step is CombatStep.DONE:
            break
        state = battle.roll_round(state, grid, registry)
        while state.pending_window is not None:
            player_id = state.pending_window.current_responder
            assert player_id is not None
            need = battle.required_hits(state, grid, registry, player_id)
            units = battle.side_units(state, grid, registry, player_id)
            preferred = kill if player_id != "p1" else keep
            destroy: dict[str, int] = {}
            left = need
            for unit in sorted(units, key=lambda u: u.base_type != preferred):
                take = min(unit.count, left)
                if take:
                    destroy[unit.base_type] = destroy.get(unit.base_type, 0) + take
                    left -= take
                if left <= 0:
                    break
            state = battle.assign_combat_hits(
                state, grid, registry, player_id, sustain={}, destroy=destroy,
                destroy_damaged={},
            )
    return battle.close_combat(state)


@pax_ruling("C_units/moll-terminus/4")
def test_moll_terminus_counts_a_letani_destroyed_in_ground_combat(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """User decision 2026-12-07: a Letani Behemoth (a structure too) destroyed in the ground
    combat on that planet counts for Moll Terminus - one gain of 2 (review fix 2)."""

    def setup(state: GameState, _r: StaticDataRegistry) -> None:
        system = state.systems["000"]
        system.space_units["p1"] = {"mech": 1, "infantry": 6}
        system.planet_units["maaluuk"] = {"p2": {"mech": 1}}  # the Letani Behemoth
        system.planet_owners["maaluuk"] = "p2"
        state.players["p2"].controlled_planets = ["maaluuk"]

    def act(game: PaxGame) -> GameState:
        state = invasion.begin_invasion(game.state, game.grid, game.registry)
        state = invasion.commit_ground_forces(
            state, game.registry, {"maaluuk": {"mech": 1, "infantry": 6}}
        )
        state = invasion.advance(state, game.grid, game.registry)
        state = _fight_keeping(state, game.grid, game.registry, "maaluuk",
                               keep="infantry", kill="mech")
        while state.invasion is not None and state.invasion.phase is not InvasionPhase.ESTABLISH:
            state = invasion.advance(state, game.grid, game.registry)
        return invasion.clear_invasion(state)

    def official(run: PaxRun) -> None:
        _check(run.after.systems["000"].planet_owners["maaluuk"] == "p1", "planet taken")
        _check(_on(run, "000", "maaluuk", "p2") == {}, "the Letani fell in the combat")
        _check(run.after.players["p1"].trade_goods == 0, "the official Moll gains nothing")

    def pax(run: PaxRun) -> None:
        _check(run.after.systems["000"].planet_owners["maaluuk"] == "p1", "planet taken")
        _check(_on(run, "000", "maaluuk", "p2") == {}, "the Letani fell in the combat")
        _check(run.after.players["p1"].trade_goods == 2,
               "2 trade goods for the destroyed structure")
        _check(_noted(run, "units:mentak_mech"), "Activity note")

    _run(
        _case("units:mentak_mech", _mentak_arborec, setup=setup, act=act, official=official,
              pax=pax, outcome=lambda run: run.after.players["p1"].trade_goods),
        registry, pax_registry,
    )


# ================================================================================ Moyin's Ashes


def _moyin_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    state.active_system = _MECATOL
    state.tactical_step = TacticalStep.INVASION
    system = state.systems["000"]
    system.system_id = "09"
    system.planet_owners["maaluuk"] = "p2"
    system.planet_units["maaluuk"] = {"p2": {"infantry": 2}, "p1": {"infantry": 1, "mech": 1}}
    state.players["p1"].trade_goods = 6
    state.players["p2"].controlled_planets = ["maaluuk"]
    state.invasion = None


def _indoctrination(game: PaxGame, unit: str, pay: int) -> GameState:
    after = _open_ground_combat(game)
    return _accept(after, "p1", "Indoctrination", {"unit": unit, "trade_goods": pay})


def _open_ground_combat(game: PaxGame) -> GameState:
    """The start of the ground combat on Maaluuk: the Yin (p1) committed there (``INVASION``)."""
    state = game.state
    state.invasion = InvasionState(
        position="000", attacker="p1", phase=InvasionPhase.GROUND_COMBAT,
        committed={"maaluuk": {"infantry": 1, "mech": 1}},
    )
    return battle.start_combat(state, game.grid, game.registry, "maaluuk")


@pax_ruling("C_units/moyin-s-ashes/3")
def test_moyin_ashes_costs_one_less_on_its_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: "When you use INDOCTRINATION ability on this planet, you spend 1 less influence"
    (replacing infantry with infantry: 2 -> 1)."""

    def act(game: PaxGame) -> GameState:
        return _indoctrination(game, "infantry", 2 if not game.is_pax else 1)

    def official(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 4, "official: 2 influence")
        _check(_on(run, "000", "maaluuk", "p2") == {"infantry": 1}, "an opposing infantry replaced")

    def pax(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 5, "PAX with a Moyin's Ashes: 1 influence")
        _check(_on(run, "000", "maaluuk", "p2") == {"infantry": 1}, "an opposing infantry replaced")

    _run(
        _case("units:yin_mech", _yin, setup=_moyin_setup, act=act, official=official, pax=pax,
              outcome=lambda run: run.after.players["p1"].trade_goods,
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


@pax_ruling("C_units/moyin-s-ashes/3")
def test_moyin_ashes_discount_needs_the_mech_on_the_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, _r: StaticDataRegistry) -> None:
        _moyin_setup(state, _r)
        state.systems["000"].planet_units["maaluuk"]["p1"] = {"infantry": 1}  # no Moyin's Ashes

    def act(game: PaxGame) -> GameState:
        return _indoctrination(game, "infantry", 2)

    def both(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 4, "2 influence without a mech there")

    _run(
        _case("units:yin_mech", _yin, setup=setup, act=act, official=both, pax=both,
              outcome=lambda run: run.after.players["p1"].trade_goods, same_in_both=True),
        registry, pax_registry,
    )


@pax_ruling("C_units/moyin-s-ashes/6")
def test_moyin_ashes_deploy_mech_for_infantry(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """DEPLOY: 1 additional influence to replace 1 infantry with 1 mech (official 3, PAX 2 on the
    Moyin's planet)."""

    def act(game: PaxGame) -> GameState:
        return _indoctrination(game, "mech", 3 if not game.is_pax else 2)

    def official(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 3, "official: 3 influence")
        _check(_on(run, "000", "maaluuk").get("mech") == 2, "a mech replaced the infantry")

    def pax(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 4, "PAX: 2 influence")
        _check(_on(run, "000", "maaluuk").get("mech") == 2, "a mech replaced the infantry")

    _run(
        _case("units:yin_mech", _yin, setup=_moyin_setup, act=act, official=official, pax=pax,
              outcome=lambda run: run.after.players["p1"].trade_goods,
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


@pax_ruling("C_units/moyin-s-ashes/4", "C_units/moyin-s-ashes/6")
def test_moyin_ashes_deploy_mech_for_mech(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """DEPLOY: 2 additional influence to replace 1 MECH with 1 mech - PAX only; an official
    Indoctrination has nothing to replace when the opponent has only mechs."""

    def setup(state: GameState, _r: StaticDataRegistry) -> None:
        _moyin_setup(state, _r)
        state.systems["000"].planet_units["maaluuk"]["p2"] = {"mech": 1}

    def act(game: PaxGame) -> GameState:
        after = _open_ground_combat(game)
        if _offers(after, "p1", "Indoctrination"):
            after = _accept(after, "p1", "Indoctrination", {"unit": "mech_for_mech",
                                                            "trade_goods": 3})
        return after

    def official(run: PaxRun) -> None:
        _check(_on(run, "000", "maaluuk", "p2") == {"mech": 1}, "nothing replaced")
        _check(run.after.players["p1"].trade_goods == 6, "nothing paid")

    def pax(run: PaxRun) -> None:
        # 2 base + 2 additional - 1 on the Moyin's planet = 3 influence
        _check(run.after.players["p1"].trade_goods == 3, "3 influence")
        _check(not _on(run, "000", "maaluuk", "p2"), "the opposing mech was replaced")
        _check(_on(run, "000", "maaluuk").get("mech") == 2, "by a mech of the Yin")

    _run(
        _case("units:yin_mech", _yin, setup=setup, act=act, official=official, pax=pax,
              outcome=lambda run: run.after.players["p1"].trade_goods,
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


# ==================================================================================== Reclaimer


def _reclaimer_setup(planet_system: str, position: str, planet: str) -> Any:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        system = state.systems[position]
        system.system_id = planet_system
        system.planet_owners[planet] = "p2"
        state.active_system = position
        state.tactical_step = TacticalStep.PRODUCTION
        _units(state, position, planet, "p1", {"mech": 1})
        control.set_planet_control(state, position, planet, "p1", rules_hooks.bound_registry())

    return setup


def _reclaimer_act(planet: str, pax_choice: str, official_choice: str) -> Any:
    def act(game: PaxGame) -> GameState:
        after = tactical.end_tactical_action(game.state)
        if _offers(after, "p1", "Reclaimer"):
            choice = pax_choice if game.is_pax else official_choice
            after = _accept(after, "p1", "Reclaimer", {f"place:{planet}:0": choice})
        return after

    return act


def test_reclaimer_no_infantry_on_ordinary_mecatol_rex(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX 1.1 (P16): Mecatol Rex counts only while it is legendary, so an ordinary Mecatol
    Rex offers no infantry alternative; the structure choice stays."""
    def act(game: PaxGame) -> GameState:
        after = tactical.end_tactical_action(game.state)
        offer = _offers(after, "p1", "Reclaimer")[0]
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        options = [
            o["value"] for item in hook.inputs(after, game.registry, "p1", offer.ctx)
            for o in item["options"]
        ]
        assert "infantry" not in options, options
        return _accept(after, "p1", "Reclaimer", {"place:mr:0": "pds"})

    def both(run: PaxRun) -> None:
        _check(_on(run, _MECATOL, "mr") == {"mech": 1, "pds": 1}, "a PDS, not infantry")

    _run(
        _case("units:winnu_mech", _winnu, setup=_reclaimer_setup("18", _MECATOL, "mr"),
              act=act, official=both, pax=both, outcome=lambda run: _on(run, _MECATOL, "mr"),
              same_in_both=True, mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


@pax_ruling("C_units/reclaimer/4")
def test_reclaimer_infantry_on_mecatol_only_while_legendary(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """P16: a planet made legendary (Nano-Forge) is legendary; Mecatol Rex then counts."""
    def setup(state: GameState, reg: StaticDataRegistry) -> None:
        _reclaimer_setup("18", _MECATOL, "mr")(state, reg)
        state.planet_attachments["mr"] = ["nanoforge"]

    def official(run: PaxRun) -> None:
        _check(_on(run, _MECATOL, "mr") == {"mech": 1, "pds": 1}, "official: a PDS")

    def pax(run: PaxRun) -> None:
        _check(_on(run, _MECATOL, "mr") == {"mech": 1, "infantry": 1}, "PAX: an infantry")
        _check(_noted(run, "units:winnu_mech"), "Activity note")

    _run(
        _case("units:winnu_mech", _winnu, setup=setup,
              act=_reclaimer_act("mr", "infantry", "pds"), official=official, pax=pax,
              outcome=lambda run: _on(run, _MECATOL, "mr"),
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


def test_reclaimer_infantry_on_a_legendary_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    legendary = next(
        (sid, planet) for sid, system in sorted(registry.systems.items())
        for planet in system.planets
        if registry.planets[planet].legendary_ability_name and len(system.planets) == 1
    )

    def official(run: PaxRun) -> None:
        _check(_on(run, _PLAIN, legendary[1]) == {"mech": 1, "spacedock": 1}, "official: a dock")

    def pax(run: PaxRun) -> None:
        _check(_on(run, _PLAIN, legendary[1]) == {"mech": 1, "infantry": 1}, "PAX: an infantry")

    _run(
        _case("units:winnu_mech", _winnu,
              setup=_reclaimer_setup(legendary[0], _PLAIN, legendary[1]),
              act=_reclaimer_act(legendary[1], "infantry", "spacedock"), official=official,
              pax=pax, outcome=lambda run: _on(run, _PLAIN, legendary[1]),
              mechanisms=("windows-offers",)),
        registry, pax_registry,
    )


def test_reclaimer_offers_no_infantry_on_an_ordinary_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def act(game: PaxGame) -> GameState:
        after = tactical.end_tactical_action(game.state)
        offer = _offers(after, "p1", "Reclaimer")[0]
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        options = [
            o["value"] for item in hook.inputs(after, game.registry, "p1", offer.ctx)
            for o in item["options"]
        ]
        assert "infantry" not in options, options
        return _accept(after, "p1", "Reclaimer", {"place:vefutii:0": "pds"})

    def both(run: PaxRun) -> None:
        _check(_on(run, _PLAIN, "vefutii") == {"mech": 1, "pds": 1}, "a PDS on an ordinary planet")

    _run(
        _case("units:winnu_mech", _winnu, setup=_reclaimer_setup("20", _PLAIN, "vefutii"),
              act=act, official=both, pax=both, outcome=lambda run: _on(run, _PLAIN, "vefutii"),
              same_in_both=True),
        registry, pax_registry,
    )


# =========================================================================== Valkyrie Exoskeleton


def _combat(state: GameState, kind: str, step: CombatStep) -> ActiveCombat:
    combat = ActiveCombat(
        kind=kind, position=_PLAIN, planet="vefutii" if kind == "ground" else None,
        attacker="p1", defender="p2", step=step,
    )
    state.active_combat = combat
    return combat


def _valkyrie_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    state.active_system = _PLAIN
    state.tactical_step = TacticalStep.INVASION
    _owner(state, _PLAIN, "vefutii", "p2")
    _units(state, _PLAIN, "vefutii", "p1", {"mech": 1, "infantry": 1})
    _units(state, _PLAIN, "vefutii", "p2", {"infantry": 1})


@pax_ruling("C_units/valkyrie-exoskeleton/5")
def test_valkyrie_hit_when_destroyed(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: "After this unit ... is destroyed during Ground Combat, it produces 1 hit"."""

    def act(game: PaxGame) -> GameState:
        state = game.state
        combat = _combat(state, "ground", CombatStep.ASSIGN)
        state.pending_window = TimingWindow(
            window_type=WindowType.COMBAT_ASSIGN_HITS, queue=["p1"], cursor=0,
        )
        unit_ops.remove_units(
            state, state.systems[_PLAIN], "vefutii", "p1", "mech", 1, UnitCause.DESTROYED
        )
        assert state.active_combat is combat
        return state

    def official(run: PaxRun) -> None:
        _check(not run.after.active_combat or not run.after.active_combat.pending_hits,
               "the official mech produces nothing when destroyed")

    def pax(run: PaxRun) -> None:
        _check(run.after.active_combat is not None
               and run.after.active_combat.pending_hits.get("p2") == 1, "1 hit against p2")
        _check(_noted(run, "units:sardakk_mech"), "Activity note")

    _run(
        _case("units:sardakk_mech", _sardakk, setup=_valkyrie_setup, act=act, official=official,
              pax=pax,
              outcome=lambda run: (run.after.active_combat.pending_hits
                                   if run.after.active_combat else {}).get("p2", 0)),
        registry, pax_registry,
    )


@pax_ruling("C_units/valkyrie-exoskeleton/1", "C_units/valkyrie-exoskeleton/2")
def test_valkyrie_hit_after_sustain_damage(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Convention kept from the original test: the sustain is fired as a UNIT_SUSTAIN_DAMAGE
    event (count 1), so this proves the produced hit joins the roll step's pending hits - not
    the sustain-consumption accounting of a real `assign_combat_hits` (battle's own tests)."""
    def act(game: PaxGame) -> GameState:
        state = game.state
        # Two hits from the Roll Dice step just resolved are already waiting to be assigned.
        _combat(state, "ground", CombatStep.ASSIGN).pending_hits = {"p2": 2}
        state.pending_window = TimingWindow(
            window_type=WindowType.COMBAT_ASSIGN_HITS, queue=["p2", "p1"], cursor=1,
            responded=["p2"],
        )
        triggers.fire(state, GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, subject="p1",
                      ctx={"player": "p1", "base_type": "mech", "count": 1})
        return state

    def both(run: PaxRun) -> None:
        combat = run.after.active_combat
        _check(combat is not None and combat.pending_hits.get("p2") == 3,
               "the sustain hit is added to the 2 hits of the roll step just resolved")

    _run(
        _case("units:sardakk_mech", _sardakk, setup=_valkyrie_setup, act=act, official=both,
              pax=both, outcome=lambda run: 3, same_in_both=True),
        registry, pax_registry,
    )


def _infantry_bonus(run: PaxRun, player: str = "p1") -> int:
    """Roll bonus of the player's infantry in the ground combat on Vefutii."""
    with bound_registry(run.registry):
        units = battle.combat_units(
            run.after, run.game.grid, run.registry, kind="ground", position=_PLAIN,
            planet="vefutii", player_id=player,
        )
    return sum(
        u.single_bonus for u in units if u.base_type == "infantry"
    )


def test_valkyrie_gives_the_active_player_an_infantry_bonus(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: "If you are the active player, apply +1 to combat rolls of 1 infantry in this
    system"."""

    def act(game: PaxGame) -> None:
        _combat(game.state, "ground", CombatStep.ROLL)

    def official(run: PaxRun) -> None:
        _check(_infantry_bonus(run) == 0, "no bonus in an official game")

    def pax(run: PaxRun) -> None:
        _check(_infantry_bonus(run) == 1, "+1 for one infantry")
        _check(_infantry_bonus(run, "p2") == 0, "not for the other player's infantry")
        passive = run.after.clone()
        passive.active_player_id = "p2"
        with bound_registry(run.registry):
            units = battle.combat_units(
                passive, run.game.grid, run.registry, kind="ground", position=_PLAIN,
                planet="vefutii", player_id="p1",
            )
        _check(all(u.single_bonus == 0 for u in units), "only the active player")

    _run(
        _case("units:sardakk_mech", _sardakk, setup=_valkyrie_setup, act=act, official=official,
              pax=pax, outcome=_infantry_bonus),
        registry, pax_registry,
    )


def _capacity_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    state.active_system = _PLAIN
    state.tactical_step = TacticalStep.INVASION
    # a cruiser has no capacity: the mech in the space area is over capacity unless exempt
    state.systems[_PLAIN].space_units["p1"] = {"cruiser": 1, "mech": 1}
    state.systems[_PLAIN].space_units["p2"] = {"destroyer": 1}


def _capacity_excess(run: PaxRun) -> int:
    from src.core import capacity

    with bound_registry(run.registry):
        return capacity.capacity_report(run.after, run.registry, _PLAIN, "p1").excess


@pax_ruling("C_units/valkyrie-exoskeleton/4")
def test_valkyrie_does_not_count_against_capacity_after_space_combat(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: "After space combat, if you have ships in this system, this unit does not count
    against your ships' capacity, but does after invasion"."""

    def act(game: PaxGame) -> GameState:
        state = game.state
        state.active_combat = ActiveCombat(
            kind="space", position=_PLAIN, attacker="p1", defender="p2", step=CombatStep.DONE,
            winner="p1", outcome="winner",
        )
        triggers.fire(state, GameEvent.COMBAT, Moment.END, ctx={
            "kind": "space", "position": _PLAIN, "winner": "p1", "planet": "",
            "attacker": "p1", "defender": "p2",
        })
        state.active_combat = None
        return state

    def official(run: PaxRun) -> None:
        _check(_capacity_excess(run) > 0, "the official mech counts against capacity")

    def pax(run: PaxRun) -> None:
        _check(_capacity_excess(run) == 0, "exempt after the space combat")
        closed = run.after.clone()
        closed.invasion_resolved = True  # "but does after invasion"
        with bound_registry(run.registry):
            from src.core import capacity

            _check(capacity.capacity_report(closed, run.registry, _PLAIN, "p1").excess > 0,
                   "counts again once the invasion is over")
        lost = run.after.clone()
        lost.systems[_PLAIN].space_units["p1"].pop("cruiser")  # "if you have ships"
        with bound_registry(run.registry):
            _check(capacity.capacity_report(lost, run.registry, _PLAIN, "p1").excess > 0,
                   "no ships, no exemption")
        # The window closes with the production step, exactly as with the invasion step.
        producing = run.after.clone()
        producing.tactical_step = TacticalStep.PRODUCTION
        with bound_registry(run.registry):
            _check(capacity.capacity_report(producing, run.registry, _PLAIN, "p1").excess > 0,
                   "counts again once production starts")

    _run(
        _case("units:sardakk_mech", _sardakk, setup=_capacity_setup, act=act, official=official,
              pax=pax, outcome=_capacity_excess),
        registry, pax_registry,
    )


# ========================================================================== Viper EX-23 / Hollow


def _fm(registry: StaticDataRegistry) -> GameState:
    """The ``tests/factions/test_firmament.py`` table: p1 Firmament, p2 Sol (Jord), p3 Hacan."""
    return firmament_state(registry)


def _fm_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    fresh = _fm(registry)
    fresh.decks.content_set = state.decks.content_set
    fresh.rng_seed = state.rng_seed
    fresh.phase = Phase.STATUS
    return fresh


def _fm_factory(seed: int) -> GameState:
    return GameState(rng_seed=seed)


def _status_end(game: PaxGame) -> GameState:
    return turn_flow.next_round(game.state)


def test_viper_ex23_deploys_into_coexistence_at_the_end_of_the_status_phase(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX DEPLOY: place this unit into coexistence on a non-home planet controlled by another
    player who has no secret objectives scored (R_coexistence notes 14, 17)."""

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        fresh = _fm_setup(state, reg)
        # Wellon (p3, home) and Jord (p2, home) are home planets; Tar'mann becomes p2's
        fresh.systems["103"].planet_owners = {"tarmann": "p2"}
        fresh.systems["103"].planet_units = {"tarmann": {"p2": {"infantry": 1}}}
        fresh.players["p2"].controlled_planets.append("tarmann")
        return fresh

    def act(game: PaxGame) -> GameState:
        after = _status_end(game)
        if _offers(after, "p1", "Viper EX-23"):
            after = _accept(after, "p1", "Viper EX-23", {"planet": "103|tarmann"})
        return after

    def official(run: PaxRun) -> None:
        _check(not _on(run, "103", "tarmann"), "the official mech has no DEPLOY")

    def pax(run: PaxRun) -> None:
        system = run.after.systems["103"]
        _check(system.planet_units["tarmann"]["p1"] == {"mech": 1}, "the mech arrived")
        _check(system.planet_owners["tarmann"] == "p2", "the controller keeps the planet")
        _check("p1" in system.coexisting["tarmann"], "and it coexists")
        _check(_noted(run, "units:firmament_mech"), "Activity note")

    _run(
        _case("units:firmament_mech", _fm_factory, setup=setup, act=act, official=official,
              pax=pax, outcome=lambda run: _on(run, "103", "tarmann", "p1"),
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


def test_viper_ex23_deploy_targets_exclude_home_planets_and_players_with_secrets(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    from src.core.hooks.factions import firmament

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        fresh = _fm_setup(state, reg)
        fresh.systems["103"].planet_owners = {"tarmann": "p2"}
        fresh.players["p2"].scored_secrets = ["destroy_heretics"]  # has a scored secret
        return fresh

    def targets(run: PaxRun) -> list[tuple[str, str]]:
        with bound_registry(run.registry):
            return firmament.viper_deploy_targets(run.after, "p1")

    def pax(run: PaxRun) -> None:
        _check(targets(run) == [("101", "lodor")] or ("103", "tarmann") not in targets(run),
               "p2 has scored a secret: Tar'mann is not a target")
        _check(("105", "jord") not in targets(run), "Jord is a home planet")
        _check(("106", "wellon") not in targets(run), "Wellon is a home planet")

    _run(
        _case("units:firmament_mech", _fm_factory, setup=setup, act=lambda _g: None,
              official=lambda _r: None, pax=pax, outcome=lambda run: tuple(targets(run)),
              same_in_both=True),
        registry, pax_registry,
    )


def test_viper_hollow_readies_the_planet_it_takes(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: "... gain control of its planet and ready it; the other player's units are now
    coexisting". Gaining control already readies the planet (only an invasion exhausts it), so
    the PAX clause adds no second step - a legal state proves both games end the same way."""

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        fresh = _fm_setup(state, reg)
        fresh.systems["101"].planet_owners = {"lodor": "p2"}
        fresh.systems["101"].planet_units = {"lodor": {"p2": {"infantry": 1}, "p1": {"mech": 1}}}
        fresh.systems["101"].coexisting = {"lodor": ["p1"]}
        fresh.players["p2"].controlled_planets.append("lodor")
        fresh.players["p2"].exhausted_planets = ["lodor"]  # legal: p2 controls the planet
        plots.place(fresh, "p1", "assail", "p2")
        return fresh

    def act(game: PaxGame) -> GameState:
        effect = rules_hooks.effect_for("abilities:puppetsoftheblade")
        assert effect is not None
        effect(game.state, game.registry, "p1", {})
        return game.state

    def readied(run: PaxRun) -> None:
        _check(run.after.systems["101"].planet_owners["lodor"] == "p1", "control taken")
        _check("lodor" not in run.after.players["p1"].exhausted_planets, "the planet is readied")
        _check("lodor" not in run.after.players["p2"].exhausted_planets,
               "the former controller's marker is gone")
        _check("p2" in run.after.systems["101"].coexisting["lodor"], "p2 now coexists")

    _run(
        _case("units:obsidian_mech", _fm_factory, setup=setup, act=act, official=readied,
              pax=readied, outcome=lambda run: "lodor" in run.after.players["p1"].exhausted_planets,
              same_in_both=True),
        registry, pax_registry,
    )


# ============================================================================ The Sowing


def _sowing_setup(state: GameState, reg: StaticDataRegistry) -> GameState:
    fresh = _fm_setup(state, reg)
    fresh.players["p1"].breakthrough_unlocked = True
    fresh.players["p1"].trade_goods = 5
    fresh.players["p1"].scored_secrets = ["a", "b", "c"]
    fresh.players["p2"].scored_secrets = ["a", "b"]  # two of them also scored by p2
    fresh.pending_offers = []
    fresh.pending_window = None
    return fresh


def test_the_sowing_adds_trade_goods_at_the_end_of_the_status_phase(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: 1 trade good from the supply per secret both scored, then up to three of your own."""

    def act(game: PaxGame) -> GameState:
        after = _status_end(game)
        if _offers(after, "p1", "The Sowing"):
            after = _accept(after, "p1", "The Sowing", {"amount": 3})
        return after

    def official(run: PaxRun) -> None:
        _check(run.after.players["p1"].breakthrough_tg == 0, "the official card acts at the START")
        _check(run.after.players["p1"].trade_goods == 5, "nothing paid")

    def pax(run: PaxRun) -> None:
        player = run.after.players["p1"]
        _check(player.breakthrough_tg == 2 + 3, "2 shared secrets from the supply + 3 placed")
        _check(player.trade_goods == 5 - 3, "3 of the player's own trade goods were placed")
        _check(_noted(run, "breakthroughs:firmamentbt"), "Activity note")

    _run(
        _case("breakthroughs:firmamentbt", _fm_factory, setup=_sowing_setup, act=act,
              official=official, pax=pax,
              outcome=lambda run: run.after.players["p1"].breakthrough_tg,
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


def test_the_sowing_without_shared_secrets_only_offers_the_placement(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        fresh = _sowing_setup(state, reg)
        fresh.players["p2"].scored_secrets = ["x"]  # nothing shared
        return fresh

    def act(game: PaxGame) -> GameState:
        after = _status_end(game)
        if _offers(after, "p1", "The Sowing"):
            after = _accept(after, "p1", "The Sowing", {"amount": 1})
        return after

    def pax(run: PaxRun) -> None:
        _check(run.after.players["p1"].breakthrough_tg == 1, "only the placed trade good")

    _run(
        _case("breakthroughs:firmamentbt", _fm_factory, setup=setup, act=act,
              official=lambda run: None, pax=pax,
              outcome=lambda run: run.after.players["p1"].breakthrough_tg),
        registry, pax_registry,
    )


def test_the_sowing_counts_a_secret_scored_through_plots_within_plots(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """F_firmament o-the-sowing 3: a foreign secret scored through Plots Within Plots counts,
    because the Firmament has scored it (``objectives.plot_scored``, R62 §62.30)."""

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        fresh = _sowing_setup(state, reg)
        fresh.players["p1"].scored_secrets = ["c"]  # own, also scored by p2
        fresh.players["p2"].scored_secrets = ["a", "c"]
        # Exactly what objectives.record_foreign_secret writes for a Plots Within Plots score.
        fresh.objectives.plot_scored = {"a": ["p1"]}
        return fresh

    def act(game: PaxGame) -> GameState:
        after = _status_end(game)
        if _offers(after, "p1", "The Sowing"):
            after = _accept(after, "p1", "The Sowing", {"amount": 1})
        return after

    def pax(run: PaxRun) -> None:
        player = run.after.players["p1"]
        # 2 shared secrets (the plot one + the own one) from the supply, then 1 placed.
        _check(player.breakthrough_tg == 2 + 1, "the plot-scored secret counts")
        _check(player.trade_goods == 5 - 1, "1 of the player's own trade goods was placed")

    _run(
        _case("breakthroughs:firmamentbt", _fm_factory, setup=setup, act=act,
              official=lambda run: None, pax=pax,
              outcome=lambda run: run.after.players["p1"].breakthrough_tg),
        registry, pax_registry,
    )


# ============================================================================ The Reaping


def _reaping_setup(
    state: GameState, reg: StaticDataRegistry, *, faceup: bool = True
) -> GameState:
    fresh = _fm_setup(state, reg)
    flipped = rules_hooks.effect_for("abilities:puppetsoftheblade")
    assert flipped is not None
    if faceup:
        plots.place(fresh, "p1", "assail", "p2")
        plots.place(fresh, "p1", "siphon", "p2")  # two control tokens of p2 on two plot cards
        flipped(fresh, reg, "p1", {})
    else:
        # Becoming The Obsidian reveals every plot already in play, so the facedown ones are
        # placed AFTER the flip (Black Ops / Sharsiss place a plot without revealing it).
        plots.place(fresh, "p1", "enervate", "p3")  # the flip needs 1 plot in the play area
        flipped(fresh, reg, "p1", {})
        plots.place(fresh, "p1", "assail", "p2")
        plots.place(fresh, "p1", "siphon", "p2")
    fresh.pending_offers = []
    fresh.pending_window = None
    fresh.players["p1"].breakthrough_unlocked = True
    return fresh


@pax_ruling("F_firmament/x-the-reaping/3")
def test_the_reaping_counts_the_control_tokens_on_plot_cards(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: "place 1 trade good ... for each control token of that player on a plot card"."""

    def act(game: PaxGame) -> GameState:
        state = game.state
        triggers.fire(state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
                      ctx={"winner": "p1", "attacker": "p1", "defender": "p2"})
        triggers.fire(state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
                      ctx={"winner": "p1", "attacker": "p1", "defender": "p3"})  # no tokens
        return state

    def official(run: PaxRun) -> None:
        _check(run.after.players["p1"].breakthrough_tg == 1, "official: 1 per combat won")

    def pax(run: PaxRun) -> None:
        _check(run.after.players["p1"].breakthrough_tg == 2, "PAX: 2 tokens of p2 -> 2, p3 none")
        _check(plots.token_count(run.after, "p1", "p2") == 2, "the count the card reads")
        _check(_noted(run, "breakthroughs:obsidianbt"), "Activity note")

    _run(
        _case("breakthroughs:obsidianbt", _fm_factory, setup=_reaping_setup, act=act,
              official=official, pax=pax,
              outcome=lambda run: run.after.players["p1"].breakthrough_tg),
        registry, pax_registry,
    )


@pax_ruling("F_firmament/x-the-reaping/3")
def test_the_reaping_counts_control_tokens_on_facedown_plots(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """A control token counts while its plot is still facedown (K14: the identity is private,
    the seat and its token are public)."""

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        return _reaping_setup(state, reg, faceup=False)

    def act(game: PaxGame) -> GameState:
        state = game.state
        triggers.fire(state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
                      ctx={"winner": "p1", "attacker": "p1", "defender": "p2"})
        return state

    def official(run: PaxRun) -> None:
        _check(run.after.players["p1"].breakthrough_tg == 1, "official: 1 per combat won")

    def pax(run: PaxRun) -> None:
        p2_plots = [c for c in run.after.players["p1"].plots if "p2" in c.tokens]
        _check(
            len(p2_plots) == 2 and all(card.plot is None for card in p2_plots),
            "the p2 plots are still facedown",
        )
        _check(run.after.players["p1"].breakthrough_tg == 2, "PAX: 2 facedown tokens -> 2")
        _check(plots.token_count(run.after, "p1", "p2") == 2, "the count the card reads")

    _run(
        _case("breakthroughs:obsidianbt", _fm_factory, setup=setup, act=act,
              official=official, pax=pax,
              outcome=lambda run: run.after.players["p1"].breakthrough_tg),
        registry, pax_registry,
    )


def test_the_reaping_win_in_a_real_ground_combat(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The same clause through a fought ground combat (the engine fires COMBAT_WON itself)."""

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        fresh = invasion_state({"p1": {"infantry": 12}},
                               {"maaluuk": {"p2": {"infantry": 1}}}, {"maaluuk": "p2"},
                               seed=state.rng_seed)
        fresh.decks.content_set = state.decks.content_set
        fresh.players["p1"].faction = "obsidian"
        fresh.players["p1"].breakthrough_unlocked = True
        fresh.players["p1"].plots = [
            PlotCard(identifier=1, tokens=["p2"]),
            PlotCard(identifier=2, tokens=["p2"]),
        ]
        return fresh

    def act(game: PaxGame) -> GameState:
        state = invasion.begin_invasion(game.state, game.grid, game.registry)
        state = invasion.commit_ground_forces(state, game.registry, {"maaluuk": {"infantry": 12}})
        state = invasion.advance(state, game.grid, game.registry)
        return _fight(state, game.grid, game.registry, "maaluuk")

    def official(run: PaxRun) -> None:
        _check(run.after.players["p1"].breakthrough_tg == 1, "official: 1 trade good")

    def pax(run: PaxRun) -> None:
        _check(run.after.players["p1"].breakthrough_tg == 2, "PAX: 2 control tokens")

    _run(
        _case("breakthroughs:obsidianbt", _fm_factory, setup=setup, act=act, official=official,
              pax=pax, outcome=lambda run: run.after.players["p1"].breakthrough_tg),
        registry, pax_registry,
    )


def test_the_reaping_harvest_doubles_the_card(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The official harvest clause (start of the status phase) works under the PAX card."""

    def setup(state: GameState, reg: StaticDataRegistry) -> GameState:
        fresh = _reaping_setup(state, reg)
        fresh.players["p1"].breakthrough_tg = 3
        return fresh

    def act(game: PaxGame) -> GameState:
        triggers.fire(game.state, GameEvent.PHASE, Moment.START, ctx={"phase": "status"})
        return game.state

    def both(run: PaxRun) -> None:
        player = run.after.players["p1"]
        _check(player.breakthrough_tg == 0 and player.trade_goods == 6, "3 + 3 trade goods")

    _run(
        _case("breakthroughs:obsidianbt", _fm_factory, setup=setup, act=act, official=both,
              pax=both, outcome=lambda run: 1, same_in_both=True),
        registry, pax_registry,
    )


# ========================================================================== Archon's Gift


def _gift_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    state.players["p1"].breakthrough_unlocked = True
    state.systems["000"].planet_owners["maaluuk"] = "p1"  # 0 resources / 2 influence
    state.players["p1"].controlled_planets.append("maaluuk")


def test_archons_gift_swaps_the_values_when_spending(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Spending: an influence-only planet pays resources (the official card does the same)."""

    def act(game: PaxGame) -> None:
        with bound_registry(game.registry):
            paid = payment.validate_payment(
                game.state, game.registry, "p1", "resources", ["maaluuk"], 0
            )
        game.state.players["p1"].trade_goods = paid  # observable result of the real check

    def both(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 2, "Maaluuk (0/2) pays 2 resources")

    _run(
        _case("breakthroughs:xxchabt", _xxcha, setup=_gift_setup, act=act, official=both,
              pax=both, outcome=lambda run: 0, same_in_both=True),
        registry, pax_registry,
    )


def test_archons_gift_swaps_the_values_for_agenda_votes(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX "when you exhaust a planet": voting exhausts it, so a planet votes with the larger of
    its two values; a planet with more resources than influence (Druaa 3/1) votes 3."""

    def setup(state: GameState, reg: StaticDataRegistry) -> None:
        _gift_setup(state, reg)
        state.systems["000"].planet_owners["druaa"] = "p1"  # 3 resources / 1 influence
        state.players["p1"].controlled_planets.append("druaa")

    def votes(run: PaxRun) -> dict[str, int]:
        with bound_registry(run.registry):
            rows = agenda_phase._planets_of(run.after, run.registry, "p1")
        return {str(row["planet"]): int(row["influence"]) for row in rows}

    def official(run: PaxRun) -> None:
        _check(votes(run) == {"maaluuk": 2, "druaa": 1}, f"official votes: {votes(run)}")
        _check(votes(run)["druaa"] == 1, "official flex spending never reaches the votes")

    def pax(run: PaxRun) -> None:
        _check(votes(run) == {"maaluuk": 2, "druaa": 3}, f"PAX votes: {votes(run)}")

    _run(
        _case("breakthroughs:xxchabt", _xxcha, setup=setup, act=lambda _g: None,
              official=official, pax=pax, outcome=lambda run: tuple(sorted(votes(run).items()))),
        registry, pax_registry,
    )


def _coexist_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _gift_setup(state, _registry)
    state.active_player_id = "p2"
    state.systems[_RIVAL].planet_owners["thibah"] = "p2"
    _units(state, _RIVAL, "thibah", "p2", {"infantry": 1})
    _units(state, _RIVAL, "thibah", "p1", {"infantry": 1})
    state.systems[_RIVAL].coexisting = {"thibah": ["p1"]}


@pax_ruling("C_technology/archon-s-gift/4")
def test_archons_gift_secondary_without_a_token_while_coexisting(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX (P17): while your units coexist on a planet another player controls, resolve the
    secondary abilities of EVERY strategy card that player holds without a command token."""

    def setup(state: GameState, reg: StaticDataRegistry) -> None:
        _coexist_setup(state, reg)
        state.players["p2"].strategy_cards = [1, 4]

    def free(run: PaxRun, owner: str = "p2", initiative: int = 1) -> bool:
        with bound_registry(run.registry):
            return strategic_action.secondary_without_token(
                run.after.model_copy(update={"active_player_id": owner}), "p1", initiative
            )

    def both_free(run: PaxRun) -> tuple[bool, bool]:
        return free(run, "p2", 1), free(run, "p2", 4)

    def official(run: PaxRun) -> None:
        _check(both_free(run) == (False, False), "official: the secondary costs a token")

    def pax(run: PaxRun) -> None:
        _check(both_free(run) == (True, True), "PAX: free for each strategy card p2 holds")
        _check(not free(run, "p1", 4), "never for the owner's own card")

    _run(
        _case("breakthroughs:xxchabt", _xxcha, setup=setup, act=lambda _g: None,
              official=official, pax=pax, outcome=both_free),
        registry, pax_registry,
    )


@pax_ruling("C_technology/archon-s-gift/5")
def test_archons_gift_swap_stays_while_exhausted(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX (P17): the swap clause is passive and keeps working while the card is exhausted."""
    with bound_registry(pax_registry):
        state = _xxcha(1)
        state.players["p1"].breakthrough_unlocked = True
        state.players["p1"].breakthrough_exhausted = True
        state.systems[_MECATOL].planet_owners["maaluuk"] = "p1"  # 0 resources / 2 influence
        state.players["p1"].controlled_planets.append("maaluuk")
        assert payment.validate_payment(
            state, pax_registry, "p1", "resources", ["maaluuk"], 0
        ) == 2
        rows = agenda_phase._planets_of(state, pax_registry, "p1")
        votes = {str(row["planet"]): int(row["influence"]) for row in rows}
        assert votes.get("maaluuk") == 2
        assert state.players["p1"].breakthrough_exhausted is True


def test_archons_gift_secondary_needs_coexistence_on_that_players_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def setup(state: GameState, reg: StaticDataRegistry) -> None:
        _coexist_setup(state, reg)
        state.systems[_RIVAL].coexisting = {}
        state.systems[_RIVAL].planet_units["thibah"].pop("p1")  # no longer there

    def none_free(run: PaxRun) -> None:
        with bound_registry(run.registry):
            _check(
                not strategic_action.secondary_without_token(run.after, "p1", 1),
                "not coexisting: the secondary costs a token",
            )

    _run(
        _case("breakthroughs:xxchabt", _xxcha, setup=setup, act=lambda _g: None,
              official=none_free, pax=none_free, outcome=lambda run: 0, same_in_both=True),
        registry, pax_registry,
    )


# ====================================================================== T-0393: the C_units range
# prototype-war-sun-ii .. valkyrie-exoskeleton (every todo point of the range). Plain tests run the
# real core path on the PAX content set; _case tests keep the official/PAX pair where it matters.


def _pws_state() -> GameState:
    """Muaat (p1) with Prototype War Sun II, its war sun at home and its flagship in _PLAIN."""
    state = _muaat(1)
    state.players["p1"].technologies = ["pws2"]
    state.systems[_HOME].space_units["p1"] = {"warsun": 1}
    state.systems[_PLAIN].space_units["p1"] = {"flagship": 1}
    return state


def _pws_fire_sustain(state: GameState) -> None:
    triggers.fire(
        state, GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "base_type": "warsun", "count": 1, "position": _HOME, "zone": "space"},
    )


def _pws_accept(state: GameState, position: str) -> GameState:
    offers = _offers(state, "p1", "Prototype War Sun II")
    assert offers, "the supernova offer did not open"
    return triggers.accept_offer(state, "p1", offers[0].id, {"position": position})


def _supernova_at(state: GameState, position: str) -> bool:
    from src.core import map_anomalies

    return map_anomalies.SUPERNOVA in map_anomalies.extra_anomalies(state).get(position, set())


@pax_ruling("C_units/prototype-war-sun-ii/1")
def test_pax_muaat_may_produce_war_sun_without_prototype_war_sun_ii(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The Muaat war sun needs no Prototype War Sun II (its variant has no required tech), in
    both content sets; another faction still needs the war sun upgrade."""
    from src.core.combat import resolve_unit_variant
    from src.core.state_grid import grid_from_state

    for reg in (registry, pax_registry):
        state = _muaat(1)  # no technologies at all
        state.active_system = _HOME
        state.tactical_step = TacticalStep.PRODUCTION
        _units(state, _HOME, "muaat", "p1", {"spacedock": 1})
        _owner(state, _HOME, "muaat", "p1")
        state.players["p1"].trade_goods = 20
        with bound_registry(reg):
            variant = resolve_unit_variant(reg, "muaat", [], "warsun")
            assert variant is not None and variant.id == "muaat_warsun"
            assert variant.required_tech_id is None
            production.validate_production(
                state, grid_from_state(state, reg), reg, "p1",
                [production.ProductionOrder("warsun", 1)],
            )  # may produce it without Prototype War Sun II
            sol = state.clone()
            sol.players["p1"].faction = "sol"
            with pytest.raises(ValueError, match="war sun unit upgrade"):
                production.validate_production(
                    sol, grid_from_state(sol, reg), reg, "p1",
                    [production.ProductionOrder("warsun", 1)],
                )


@pax_ruling("C_units/prototype-war-sun-ii/2")
def test_pax_prototype_war_sun_strips_shield_but_magen_still_fires(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: the Prototype war sun strips PLANETARY SHIELD from other players' units, so the
    shield is present but does not work; the structure-based Magen Defense Grid still fires.
    (The Ω version is superseded - ``declare_superseded`` - so ``md`` is the version in play.)"""
    from src.core import invasion_common
    from tests.test_battle import _grid as battle_grid
    from tests.test_battle import _state as battle_state

    def trial(reg: StaticDataRegistry, warsun: bool) -> tuple[tuple[bool, bool], bool]:
        space = {"p1": {"warsun": 1}} if warsun else {"p1": {"cruiser": 1}}
        state = battle_state(
            space=space, planet={"p1": {"infantry": 2}, "p2": {"infantry": 2, "pds": 1}}
        )
        state.tactical_step = TacticalStep.INVASION
        state.players["p1"].faction = "muaat"
        state.players["p1"].technologies = ["pws2"]
        state.players["p2"].technologies = ["md"]
        with bound_registry(reg):
            shield = invasion_common.planet_shield(state, reg, "000", "pl", exclude="p1")
            started = battle.start_combat(state, battle_grid(), reg, "pl")
        magen = any("Magen" in o.label for o in started.pending_offers)
        return shield, magen

    assert trial(pax_registry, warsun=True) == ((True, False), True)
    assert trial(pax_registry, warsun=False) == ((True, True), True)
    assert trial(registry, warsun=True) == ((True, True), True)


@pax_ruling("C_units/prototype-war-sun-ii/3")
def test_pax_supernova_blocks_entry_and_passage_but_not_activation_or_leaving(
    pax_registry: StaticDataRegistry,
) -> None:
    """A unit-created supernova is a movement anomaly: nobody (here Sol) may enter or pass
    through it, but its system may be activated and a ship inside may move out."""
    from src.core.state_grid import grid_from_state

    state = _pws_state()
    state.systems[_PLAIN].space_units["p1"] = {"flagship": 1, "cruiser": 1}
    state.systems[_HOME].space_units["p2"] = {"cruiser": 1}
    with bound_registry(pax_registry):
        _pws_fire_sustain(state)
        state = _pws_accept(state, _PLAIN)
        grid = grid_from_state(state, pax_registry)
        assert "SUPERNOVA" in grid.anomalies_at(_PLAIN)
        assert movement.entry_blocked(grid, state, _PLAIN, "p1") == (
            "Units cannot enter a supernova."
        )
        activated = tactical.activate_system(state.clone(), grid, _PLAIN)
        assert activated.active_system == _PLAIN  # the system may be activated
        state.active_system = _HOME
        state.tactical_step = TacticalStep.MOVEMENT
        state.players["p1"].fleet_cc = 3
        assert movement.can_move(
            state, grid, pax_registry, _PLAIN, "cruiser", "p1", route=[_PLAIN, _HOME]
        ) == (True, "")  # a ship inside may move out
        state.active_system = _PLAIN
        state.players["p2"].fleet_cc = 3
        assert movement.can_move(
            state, grid, pax_registry, _HOME, "cruiser", "p2", route=[_HOME, _PLAIN]
        ) == (False, "The active system cannot be entered (R6).")  # may not move in
        state.active_system = _RIVAL
        assert movement.can_move(
            state, grid, pax_registry, _HOME, "cruiser", "p2", route=[_HOME, _PLAIN, _RIVAL]
        ) == (
            False,
            f"The route passes through system {_PLAIN}, which blocks movement (R4/R6).",
        )  # may not move through


@pax_ruling("C_units/prototype-war-sun-ii/4", "C_units/prototype-war-sun-ii/10")
def test_pax_supernova_leaves_units_already_there_unharmed(
    pax_registry: StaticDataRegistry,
) -> None:
    """Ships and ground forces already in the flagship's system when it becomes a supernova
    (an uncommon effect) stay exactly as they were."""
    from copy import deepcopy

    state = _pws_state()
    state.systems[_PLAIN].space_units = {"p1": {"flagship": 1, "cruiser": 1}, "p2": {"cruiser": 1}}
    state.systems[_PLAIN].planet_units = {
        "vefutii": {"p1": {"infantry": 1}, "p2": {"infantry": 1, "mech": 1}}
    }
    before_space = deepcopy(state.systems[_PLAIN].space_units)
    before_planet = deepcopy(state.systems[_PLAIN].planet_units)
    with bound_registry(pax_registry):
        _pws_fire_sustain(state)
        state = _pws_accept(state, _PLAIN)
    assert _supernova_at(state, _PLAIN)
    assert state.systems[_PLAIN].space_units == before_space
    assert state.systems[_PLAIN].planet_units == before_planet


@pax_ruling("C_units/prototype-war-sun-ii/5")
def test_pax_supernova_choice_needs_flagship_not_mecatol_not_supernova(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only a system with the owner's flagship is offered: not Mecatol Rex, not a system that
    already is a supernova, and a system without the flagship cannot be chosen."""
    state = _pws_state()
    state.systems[_MECATOL].space_units["p1"] = {"flagship": 1}
    state.systems[_RIVAL].space_units["p1"] = {"flagship": 1}
    state.systems[_RIVAL].system_id = "43"  # a supernova tile
    with bound_registry(pax_registry):
        _pws_fire_sustain(state)
        offer = _offers(state, "p1", "Prototype War Sun II")[0]
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        options = [o["value"] for item in hook.inputs(state, pax_registry, "p1", offer.ctx)
                   for o in item["options"]]
        assert options == [_PLAIN]
        with pytest.raises(ValueError, match="flagship"):
            triggers.accept_offer(state, "p1", offer.id, {"position": _HOME})
        with pytest.raises(ValueError, match="flagship"):
            triggers.accept_offer(state, "p1", offer.id, {"position": _MECATOL})


@pax_ruling("C_units/prototype-war-sun-ii/7")
def test_pax_war_sun_sustain_hit_opens_the_supernova_offer(
    pax_registry: StaticDataRegistry,
) -> None:
    """An undamaged Prototype War Sun II that assigns a hit with SUSTAIN DAMAGE opens the
    supernova offer and keeps the hit cancelled: through the real assignment the war sun
    survives (damaged, not destroyed) and no hit remains pending for it."""
    from src.core import damage
    from src.core.state_grid import grid_from_state

    state = _pws_state()
    _units(state, _HOME, "muaat", "p1", {"spacedock": 1})
    _owner(state, _HOME, "muaat", "p1")
    system = state.systems[_HOME]
    system.space_units = {"p1": {"warsun": 1}, "p2": {"dreadnought": 1}}
    combat = ActiveCombat(kind="space", position=_HOME, attacker="p1", defender="p2")
    combat.step = CombatStep.ROLL
    combat.pending_hits = {"p1": 1}
    state.active_combat = combat
    grid = grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        state = battle._open_assign(state, grid, pax_registry)  # noqa: SLF001
        state = battle.assign_combat_hits(
            state, grid, pax_registry, "p1",
            sustain={"warsun": 1}, destroy={}, destroy_damaged={},
        )
        assert state.systems[_HOME].space_units["p1"].get("warsun") == 1
        assert damage.damaged_count(state.systems[_HOME], "space", "p1", "warsun") == 1
        assert state.active_combat is not None
        assert state.active_combat.pending_hits.get("p1", 0) == 0  # the hit was cancelled
        assert _offers(state, "p1", "Prototype War Sun II")
        state = _pws_accept(state, _PLAIN)
    assert _supernova_at(state, _PLAIN)


@pax_ruling("C_units/prototype-war-sun-ii/7")
def test_pax_war_sun_destroyed_hit_opens_the_supernova_offer(
    pax_registry: StaticDataRegistry,
) -> None:
    """A hit assigned to the war sun without SUSTAIN DAMAGE destroys it and still opens the
    supernova offer (real space-combat assignment)."""
    from src.core import damage
    from src.core.state_grid import grid_from_state

    state = _pws_state()
    # A dock and a controlled planet keep the Muaat in the game when the war sun falls.
    _units(state, _HOME, "muaat", "p1", {"spacedock": 1})
    _owner(state, _HOME, "muaat", "p1")
    system = state.systems[_HOME]
    system.space_units = {"p1": {"warsun": 1}, "p2": {"dreadnought": 1}}
    damage.set_damaged(system, "space", "p1", "warsun", 1)  # cannot sustain again
    combat = ActiveCombat(kind="space", position=_HOME, attacker="p1", defender="p2")
    combat.step = CombatStep.ROLL
    combat.pending_hits = {"p1": 1}
    state.active_combat = combat
    grid = grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        state = battle._open_assign(state, grid, pax_registry)  # noqa: SLF001
        state = battle.assign_combat_hits(
            state, grid, pax_registry, "p1",
            sustain={}, destroy={}, destroy_damaged={"warsun": 1},
        )
        assert "warsun" not in state.systems[_HOME].space_units.get("p1", {})
        state = _pws_accept(state, _PLAIN)
    assert _supernova_at(state, _PLAIN)


@pax_ruling("C_units/prototype-war-sun-ii/8")
def test_pax_war_sun_destroyed_by_an_effect_opens_no_supernova_offer(
    pax_registry: StaticDataRegistry,
) -> None:
    """A war sun removed by an effect that assigned no hit to it does not open the offer."""
    state = _pws_state()
    with bound_registry(pax_registry):
        unit_ops.remove_units(
            state, state.systems[_HOME], "space", "p1", "warsun", 1, UnitCause.DESTROYED
        )
    assert "warsun" not in state.systems[_HOME].space_units.get("p1", {})
    assert not _offers(state, "p1", "Prototype War Sun II")


@pax_ruling("C_units/prototype-war-sun-ii/9")
def test_pax_supernova_stays_when_the_flagship_leaves(
    pax_registry: StaticDataRegistry,
) -> None:
    """The created supernova lasts for the rest of the action even if the flagship leaves."""
    state = _pws_state()
    with bound_registry(pax_registry):
        _pws_fire_sustain(state)
        state = _pws_accept(state, _PLAIN)
        state.systems[_PLAIN].space_units["p1"].pop("flagship", None)
    assert not state.systems[_PLAIN].space_units["p1"].get("flagship")
    assert _supernova_at(state, _PLAIN)


# -------------------------------------------------------------------------------- Ember Colossus


def _ember_two_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    state.systems[_HOME].space_units["p1"] = {"warsun": 1}
    _units(state, _HOME, "muaat", "p1", {"mech": 1})
    _owner(state, _HOME, "muaat", "p1")
    _units(state, _PLAIN, "vefutii", "p1", {"mech": 1})
    _owner(state, _PLAIN, "vefutii", "p1")


@pax_ruling("C_units/ember-colossus/1")
def test_pax_ember_colossus_each_colossus_in_or_adjacent_places_one(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Each Ember Colossus in the Star Forge system or an adjacent one places its infantry."""
    def act(game: PaxGame) -> GameState:
        board_graph.bind_grid_provider(lambda: game.grid)
        try:
            after, _ = faction_components.play(
                game.state, game.registry, "p1", "ability", "star_forge",
                {"position": _HOME, "unit": "destroyer"},
            )
            picks = [f"{_HOME}|muaat|0", f"{_PLAIN}|vefutii|0"]
            return _accept(after, "p1", "Ember Colossus", {"mechs": picks})
        finally:
            board_graph.bind_grid_provider(None)

    def both(run: PaxRun) -> None:
        _check(_on(run, _HOME, "muaat") == {"mech": 1, "infantry": 1}, "the Colossus in the system")
        _check(_on(run, _PLAIN, "vefutii") == {"mech": 1, "infantry": 1}, "the Colossus next door")

    _run(
        _case("units:muaat_mech", _muaat, setup=_ember_two_setup, act=act, official=both, pax=both,
              outcome=lambda run: (_on(run, _HOME, "muaat"), _on(run, _PLAIN, "vefutii")),
              same_in_both=True, mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


@pax_ruling("C_units/ember-colossus/2")
def test_pax_ember_colossus_nucleus_counts_for_an_adjacent_mech(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The Nucleus counts as a use of the ability: an adjacent Colossus still places infantry."""
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        state.systems[_HOME].space_units["p1"] = {"warsun": 1}
        state.players["p1"].leader_states["muaatcommander"] = "unlocked"
        _units(state, _PLAIN, "vefutii", "p1", {"mech": 1})
        _owner(state, _PLAIN, "vefutii", "p1")

    def act(game: PaxGame) -> GameState:
        from src.core.hooks import planets_legendary

        board_graph.bind_grid_provider(lambda: game.grid)
        try:
            planets_legendary.nucleus(
                game.state, game.registry, "p1", {"position": _HOME, "unit": "destroyer"}
            )
            return _accept(game.state, "p1", "Ember Colossus", {"mechs": [f"{_PLAIN}|vefutii|0"]})
        finally:
            board_graph.bind_grid_provider(None)

    def both(run: PaxRun) -> None:
        _check(
            _on(run, _PLAIN, "vefutii") == {"mech": 1, "infantry": 1}, "adjacent Colossus answered"
        )
        _check(run.after.systems[_HOME].space_units["p1"].get("destroyer") == 1, "The Nucleus ran")

    _run(
        _case("units:muaat_mech", _muaat, setup=setup, act=act, official=both, pax=both,
              outcome=lambda run: _on(run, _PLAIN, "vefutii"), same_in_both=True,
              mechanisms=("windows-offers",)),
        registry, pax_registry,
    )


@pax_ruling("C_units/ember-colossus/4")
def test_pax_ember_colossus_two_uses_place_two_infantry(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Each separate use of STAR FORGE places 1 infantry with the Colossus: two uses, two."""
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        state.systems[_HOME].space_units["p1"] = {"warsun": 1}
        _units(state, _PLAIN, "vefutii", "p1", {"mech": 1})
        _owner(state, _PLAIN, "vefutii", "p1")

    def act(game: PaxGame) -> GameState:
        board_graph.bind_grid_provider(lambda: game.grid)
        try:
            after = game.state
            for _ in range(2):
                # A second use happens on a later turn: clear the per-turn action budget.
                after.players["p1"].took_action_this_turn = False
                after.players["p1"].actions_this_turn = 0
                after, _ = faction_components.play(
                    after, game.registry, "p1", "ability", "star_forge",
                    {"position": _HOME, "unit": "destroyer"},
                )
                after = _accept(after, "p1", "Ember Colossus", {"mechs": [f"{_PLAIN}|vefutii|0"]})
            return after
        finally:
            board_graph.bind_grid_provider(None)

    def both(run: PaxRun) -> None:
        _check(_on(run, _PLAIN, "vefutii") == {"mech": 1, "infantry": 2}, "one per use")

    _run(
        _case("units:muaat_mech", _muaat, setup=setup, act=act, official=both, pax=both,
              outcome=lambda run: _on(run, _PLAIN, "vefutii").get("infantry", 0),
              same_in_both=True, mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


# ---------------------------------------------------------------------------------- Letani Behemoth


@pax_ruling("C_units/letani-behemoth/2")
def test_pax_letani_forbidden_for_every_space_dock_producer(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The FORBID reads every producer that counts as a space dock (``spacedock`` and the PAX
    Plenary Orbital); the Letani's own PRODUCTION 2 producer may still produce it."""
    from src.core.state_grid import grid_from_state

    def setup() -> GameState:
        state = _arborec(1)
        state.active_system = _HOME
        state.tactical_step = TacticalStep.PRODUCTION
        state.players["p1"].trade_goods = 20
        _units(state, _HOME, "muaat", "p1", {"spacedock": 1, "mech": 1})
        _owner(state, _HOME, "muaat", "p1")
        return state

    with bound_registry(pax_registry):
        state = setup()
        assert "mech" in production.forbidden_types(state, "p1", "spacedock")
        assert "mech" in production.forbidden_types(state, "p1", "plenaryorbital")
        assert production.forbidden_types(state, "p1", "mech") == ()
        assert production.forbidden_types(state, "p1", "warsun") == ()
        after = production.produce(
            state, grid_from_state(state, pax_registry), pax_registry, "p1",
            [production.ProductionOrder("mech", 1, "muaat")],
        )
        assert after.systems[_HOME].planet_units["muaat"]["p1"].get("mech") == 2
    with bound_registry(registry):  # official contrast: a dock may produce the mech
        assert "mech" not in production.forbidden_types(setup(), "p1", "spacedock")


@pax_ruling("C_units/letani-behemoth/6")
def test_pax_letani_production_two_follows_the_ordinary_rules(
    pax_registry: StaticDataRegistry,
) -> None:
    """PRODUCTION 2 is an ordinary producer: it produces up to 2 units and no more."""
    from src.core.state_grid import grid_from_state

    state = _arborec(1)
    state.active_system = _HOME
    state.tactical_step = TacticalStep.PRODUCTION
    state.players["p1"].trade_goods = 20
    _units(state, _HOME, "muaat", "p1", {"mech": 1})  # the Letani alone, no dock
    _owner(state, _HOME, "muaat", "p1")
    grid = grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        producers = production.producers(state, pax_registry, "p1", _HOME)
        assert [(p.base_type, p.value) for p in producers] == [("mech", 2)]
        after = production.produce(
            state, grid, pax_registry, "p1", [production.ProductionOrder("infantry", 2, "muaat")]
        )
        assert after.systems[_HOME].planet_units["muaat"]["p1"].get("infantry") == 2
        with pytest.raises(ValueError, match="Production limit"):
            production.produce(
                state.clone(), grid, pax_registry, "p1",
                [production.ProductionOrder("infantry", 3, "muaat")],
            )


# ------------------------------------------------------------------------------------ Moll Terminus


@pax_ruling("C_units/moll-terminus/1")
def test_pax_moll_on_the_planet_denies_sustain_against_space_cannon(
    pax_registry: StaticDataRegistry,
) -> None:
    """A committed mech cannot use SUSTAIN DAMAGE against Space Cannon Defense hits while a
    Moll Terminus stands on that planet (the assignment itself refuses it)."""
    from tests.test_invasion import _grid as invasion_grid

    state = _mentak(1)
    state.active_player_id = "p2"
    state.active_system = "000"
    state.tactical_step = TacticalStep.INVASION
    system = state.systems["000"]
    system.space_units = {"p2": {"carrier": 1}}
    system.planet_units = {"maaluuk": {"p1": {"mech": 1, "pds": 1}, "p2": {"mech": 1}}}
    system.planet_owners = {"maaluuk": "p1"}
    state.players["p1"].controlled_planets = ["maaluuk"]
    grid = invasion_grid()
    with bound_registry(pax_registry):
        state = invasion.begin_invasion(state, grid, pax_registry)
        assert state.invasion is not None
        state.invasion.phase = InvasionPhase.SPACE_CANNON_DEFENSE
        state.invasion.defense_pending = {"maaluuk": 1}
        units = invasion._ground_units(state, grid, pax_registry, "maaluuk", "p2")  # noqa: SLF001
        assert not units["mech"].sustain
        assert invasion.required_defense_hits(state, grid, pax_registry, "maaluuk") == 1
        with pytest.raises(ValueError, match="Sustain Damage"):
            invasion.assign_defense_hits(
                state, grid, pax_registry, "maaluuk", sustain={"mech": 1},
                destroy={}, destroy_damaged={},
            )


def _moll_two_planet_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    system = state.systems["000"]
    system.space_units["p1"] = {"mech": 2, "infantry": 4}
    system.planet_units["maaluuk"] = {"p2": {"spacedock": 1}}
    system.planet_owners["maaluuk"] = "p2"
    system.planet_units["druaa"] = {"p2": {"spacedock": 1}}
    system.planet_owners["druaa"] = "p2"
    state.players["p2"].controlled_planets = ["maaluuk", "druaa"]


def _moll_two_planet_act(game: PaxGame) -> GameState:
    state = invasion.begin_invasion(game.state, game.grid, game.registry)
    state = invasion.commit_ground_forces(
        state, game.registry,
        {"maaluuk": {"mech": 1, "infantry": 2}, "druaa": {"mech": 1, "infantry": 2}},
    )
    state = invasion.advance(state, game.grid, game.registry)
    while state.invasion is not None and state.invasion.phase is not InvasionPhase.ESTABLISH:
        state = invasion.advance(state, game.grid, game.registry)
    return invasion.clear_invasion(state)


@pax_ruling("C_units/moll-terminus/3", "C_units/moll-terminus/5")
def test_pax_moll_each_qualifying_planet_gains_two_trade_goods(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """One gain of 2 per qualifying planet (here two planets, two separate gains - the
    separateness moll-terminus/5 is about; see the ticket's Findings on its Pillage clause)."""

    def official(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 0, "the official Moll gains nothing")

    def pax(run: PaxRun) -> None:
        _check(run.after.systems["000"].planet_owners["maaluuk"] == "p1", "maaluuk taken")
        _check(run.after.systems["000"].planet_owners["druaa"] == "p1", "druaa taken")
        _check(run.after.players["p1"].trade_goods == 4, "2 trade goods per planet")
        notes = [n for n in run.after.ability_notes if n.get("component") == "units:mentak_mech"]
        _check(len(notes) == 2, "two separate gains, one per planet")

    _run(
        _case("units:mentak_mech", _mentak, setup=_moll_two_planet_setup,
              act=_moll_two_planet_act, official=official, pax=pax,
              outcome=lambda run: run.after.players["p1"].trade_goods),
        registry, pax_registry,
    )


@pax_ruling("C_units/moll-terminus/6", "C_units/valkyrie-exoskeleton/3")
def test_pax_mech_sustained_is_a_direct_hit_target(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """User decision 2026-12-12: under PAX, Direct Hit names ground forces, so a mech that
    used SUSTAIN DAMAGE IS destroyed by it. Official control: the official Direct Hit is a
    ship card and cannot target the mech, so it survives there."""
    from src.core import action_cards
    from tests.test_pax_action_cards import _ground_sustain_state

    def play_direct_hit(reg: StaticDataRegistry) -> dict[str, int]:
        with bound_registry(reg):
            state = _ground_sustain_state(reg)
            rules_hooks.bind_registry(reg)
            try:
                state, _implemented = action_cards.play_action_card(
                    state, reg, "p1", "dh1", {"ship": "mech"}
                )
            except ValueError:
                return dict(state.systems["000"].planet_units["pl"].get("p2", {}))
            combat = state.active_combat
            if combat is not None and combat.sustain_hold:
                state = battle.release_sustain_hold(state, reg)
            return dict(state.systems["000"].planet_units["pl"].get("p2", {}))

    official_units = play_direct_hit(registry)
    assert official_units.get("mech") == 1, "official Direct Hit cannot target a ground force"
    pax_units = play_direct_hit(pax_registry)
    assert not pax_units.get("mech"), "PAX Direct Hit destroys the sustained mech"


# ------------------------------------------------------------------------------------ Moyin's Ashes


@pax_ruling("C_units/moyin-s-ashes/1")
def test_pax_moyin_deploy_places_only_from_reinforcements(
    pax_registry: StaticDataRegistry,
) -> None:
    """With all four Moyin's Ashes on the board the DEPLOY options vanish (nothing in
    reinforcements); once one is destroyed in combat, a later combat may deploy it again."""
    from src.core.state_grid import grid_from_state

    def indo_options(state: GameState, reg: StaticDataRegistry) -> list[str]:
        offer = _offers(state, "p1", "Indoctrination")[0]
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        unit_item = hook.inputs(state, reg, "p1", offer.ctx)[0]
        return [o["value"] for o in unit_item["options"]]

    state = _yin(1)
    _moyin_setup(state, pax_registry)
    state.systems["000"].planet_units["maaluuk"]["p1"] = {"infantry": 1, "mech": 4}
    game = PaxGame(
        mode="pax", registry=pax_registry, state=state, grid=grid_from_state(state, pax_registry)
    )
    with bound_registry(pax_registry):
        assert production.reinforcements_left(state, "p1", "mech") == 0
        after = _open_ground_combat(game)
        assert indo_options(after, pax_registry) == ["infantry"]  # no DEPLOY without a piece
        # One Moyin's Ashes is destroyed during this combat; it is back in reinforcements.
        unit_ops.remove_units(
            after, after.systems["000"], "maaluuk", "p1", "mech", 1, UnitCause.DESTROYED
        )
        assert production.reinforcements_left(after, "p1", "mech") == 1
        # A later combat in the same invasion: clear the first combat and open a fresh one.
        after = after.clone()
        after.active_combat = None
        after.pending_window = None
        after.pending_offers = []
        game2 = PaxGame(mode="pax", registry=pax_registry, state=after, grid=game.grid)
        later = _open_ground_combat(game2)  # a later combat of the same invasion
        assert "mech" in indo_options(later, pax_registry)


@pax_ruling("C_units/moyin-s-ashes/2")
def test_pax_moyin_influence_may_be_paid_by_exhausting_a_planet(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The influence cost may be paid by exhausting one planet instead of trade goods."""
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _moyin_setup(state, _registry)
        _owner(state, _PLAIN, "vefutii", "p1")  # influence 2: covers either game's cost

    def act(game: PaxGame) -> GameState:
        after = _open_ground_combat(game)
        return _accept(after, "p1", "Indoctrination",
                       {"unit": "infantry", "planets": ["vefutii"], "trade_goods": 0})

    def both(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 6, "no trade goods spent")
        _check("vefutii" in run.after.players["p1"].exhausted_planets, "the planet was exhausted")
        _check(_on(run, "000", "maaluuk", "p2") == {"infantry": 1}, "an opposing infantry replaced")

    _run(
        _case("units:yin_mech", _yin, setup=setup, act=act, official=both, pax=both,
              outcome=lambda run: run.after.players["p1"].trade_goods, same_in_both=True,
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


@pax_ruling("C_units/moyin-s-ashes/5")
def test_pax_moyin_discount_is_one_in_total_however_many_mechs(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Two Moyin's Ashes on the planet still reduce the spend by 1 in total (cost 1, not 0)."""
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _moyin_setup(state, _registry)
        state.systems["000"].planet_units["maaluuk"]["p1"] = {"infantry": 1, "mech": 2}

    def act(game: PaxGame) -> GameState:
        return _indoctrination(game, "infantry", 2 if not game.is_pax else 1)

    def official(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 4, "official: 2 influence")

    def pax(run: PaxRun) -> None:
        _check(run.after.players["p1"].trade_goods == 5, "PAX: 1 influence in total, not 0")

    _run(
        _case("units:yin_mech", _yin, setup=setup, act=act, official=official, pax=pax,
              outcome=lambda run: run.after.players["p1"].trade_goods,
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


# ---------------------------------------------------------------------------------------- Reclaimer


@pax_ruling("C_units/reclaimer/2")
def test_pax_reclaimer_several_reclaimers_each_may_place_infantry(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The infantry alternative is one choice per Reclaimer: two Reclaimers, two choices."""
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _reclaimer_setup("18", _MECATOL, "mr")(state, _registry)
        state.planet_attachments["mr"] = ["nanoforge"]  # Mecatol Rex counts only while legendary
        state.systems[_MECATOL].planet_units["mr"]["p1"] = {"mech": 2}

    def act(game: PaxGame) -> GameState:
        after = tactical.end_tactical_action(game.state)
        choice = "infantry" if game.is_pax else "pds"
        return _accept(after, "p1", "Reclaimer", {"place:mr:0": choice, "place:mr:1": choice})

    def official(run: PaxRun) -> None:
        _check(_on(run, _MECATOL, "mr") == {"mech": 2, "pds": 2}, "official: a PDS each")

    def pax(run: PaxRun) -> None:
        _check(_on(run, _MECATOL, "mr") == {"mech": 2, "infantry": 2}, "PAX: an infantry each")

    _run(
        _case("units:winnu_mech", _winnu, setup=setup, act=act, official=official, pax=pax,
              outcome=lambda run: _on(run, _MECATOL, "mr"),
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


@pax_ruling("C_units/reclaimer/3")
def test_pax_reclaimer_infantry_is_not_bound_by_the_structure_limits(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Mecatol already has a space dock: the structure options are capped (no second dock),
    but the PAX infantry option is still offered and works."""
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _reclaimer_setup("18", _MECATOL, "mr")(state, _registry)
        state.planet_attachments["mr"] = ["nanoforge"]  # Mecatol Rex counts only while legendary
        state.systems[_MECATOL].planet_units["mr"]["p1"] = {"mech": 1, "spacedock": 1}

    def act(game: PaxGame) -> GameState:
        after = tactical.end_tactical_action(game.state)
        offer = _offers(after, "p1", "Reclaimer")[0]
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None and hook.inputs is not None
        options = [
            o["value"] for item in hook.inputs(after, game.registry, "p1", offer.ctx)
            for o in item["options"]
        ]
        assert "spacedock" not in options, options  # the planet's dock limit binds structures
        if game.is_pax:
            assert "infantry" in options, options  # ... but not the infantry alternative
            return _accept(after, "p1", "Reclaimer", {"place:mr:0": "infantry"})
        assert "infantry" not in options, options
        return _accept(after, "p1", "Reclaimer", {"place:mr:0": "pds"})

    def official(run: PaxRun) -> None:
        _check(_on(run, _MECATOL, "mr") == {"mech": 1, "spacedock": 1, "pds": 1}, "official: a PDS")

    def pax(run: PaxRun) -> None:
        _check(_on(run, _MECATOL, "mr") == {"mech": 1, "spacedock": 1, "infantry": 1},
               "PAX: an infantry beside the dock")

    _run(
        _case("units:winnu_mech", _winnu, setup=setup, act=act, official=official, pax=pax,
              outcome=lambda run: _on(run, _MECATOL, "mr"),
              mechanisms=("windows-offers", "bot-legal-moves")),
        registry, pax_registry,
    )


# ----------------------------------------------------------------------------- Valkyrie Exoskeleton


@pax_ruling("C_units/valkyrie-exoskeleton/5")
def test_pax_valkyrie_destroyed_outside_hit_assignment_produces_no_hit(
    pax_registry: StaticDataRegistry,
) -> None:
    """The destroyed-hit fires only while a hit assignment is running: destroyed during the
    Roll step, or outside any combat, the Valkyrie produces no hit."""
    for in_combat in (True, False):
        state = _sardakk(1)
        _valkyrie_setup(state, pax_registry)
        with bound_registry(pax_registry):
            if in_combat:
                _combat(state, "ground", CombatStep.ROLL)
            unit_ops.remove_units(
                state, state.systems[_PLAIN], "vefutii", "p1", "mech", 1, UnitCause.DESTROYED
            )
        assert state.systems[_PLAIN].planet_units["vefutii"]["p1"] == {"infantry": 1}
        assert not state.active_combat or not state.active_combat.pending_hits.get("p2")


@pax_ruling("C_units/valkyrie-exoskeleton/6")
def test_pax_valkyrie_bonus_is_one_infantry_for_several_valkyries(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Several Valkyries do not add a second infantry: the +1 still applies to one infantry."""
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _valkyrie_setup(state, _registry)
        state.systems[_PLAIN].planet_units["vefutii"]["p1"] = {"mech": 2, "infantry": 2}

    def act(game: PaxGame) -> None:
        _combat(game.state, "ground", CombatStep.ROLL)

    def official(run: PaxRun) -> None:
        _check(_infantry_bonus(run) == 0, "no bonus in an official game")

    def pax(run: PaxRun) -> None:
        _check(_infantry_bonus(run) == 1, "+1 for one infantry, however many Valkyries")

    _run(
        _case("units:sardakk_mech", _sardakk, setup=setup, act=act, official=official, pax=pax,
              outcome=_infantry_bonus),
        registry, pax_registry,
    )


@pytest.mark.parametrize(
    "key",
    [
        "units:muaat_mech", "units:arborec_mech", "units:mentak_mech", "units:yin_mech",
        "units:winnu_mech", "units:sardakk_mech", "units:firmament_mech", "units:obsidian_mech",
        "breakthroughs:xxchabt", "breakthroughs:obsidianbt", "breakthroughs:firmamentbt",
    ],
)
def test_no_card_of_the_batch_is_partial(key: str, pax_registry: StaticDataRegistry) -> None:
    """Every clause of the 11 cards is automated: none stays ``partial`` (QUEUE lessons)."""
    from src.core import variants

    with bound_registry(pax_registry):
        status = variants.pax_component_status(pax_registry, key)
    assert status == variants.PAX_STATUS_CODED, (key, status)
