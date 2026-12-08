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

    _run(
        _case("units:arborec_mech", _arborec, setup=_letani_setup, act=act, official=official,
              pax=pax, outcome=lambda run: _on(run, _HOME, "muaat").get("mech", 0)),
        registry, pax_registry,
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
    """"... but it cannot be treated as a structure for the purpose of scoring objectives": Build
    Defenses (structures) counts the dock and PDS only, in both games."""

    def check(run: PaxRun) -> None:
        with bound_registry(run.registry):
            progress, _need, _can = objective_progress.evaluate(
                run.after, run.registry, run.game.grid, "p1", "build_defenses"
            )
        _check(progress == 1, f"only the space dock counts, got {progress}")

    _run(
        _case("units:arborec_mech", _arborec, setup=_letani_setup, act=lambda _g: None,
              official=check, pax=check, outcome=lambda _run: 0, same_in_both=True),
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


def test_reclaimer_infantry_on_mecatol_rex(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: "If the planet is legendary or Mecatol Rex, you may instead place 1 infantry"."""

    def official(run: PaxRun) -> None:
        _check(_on(run, _MECATOL, "mr") == {"mech": 1, "pds": 1}, "official: a PDS")

    def pax(run: PaxRun) -> None:
        _check(_on(run, _MECATOL, "mr") == {"mech": 1, "infantry": 1}, "PAX: an infantry")
        _check(_noted(run, "units:winnu_mech"), "Activity note")

    _run(
        _case("units:winnu_mech", _winnu, setup=_reclaimer_setup("18", _MECATOL, "mr"),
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


def test_valkyrie_hit_after_sustain_damage(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def act(game: PaxGame) -> GameState:
        state = game.state
        _combat(state, "ground", CombatStep.ASSIGN)
        state.pending_window = TimingWindow(
            window_type=WindowType.COMBAT_ASSIGN_HITS, queue=["p2", "p1"], cursor=1,
            responded=["p2"],
        )
        triggers.fire(state, GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, subject="p1",
                      ctx={"player": "p1", "base_type": "mech", "count": 1})
        return state

    def both(run: PaxRun) -> None:
        combat = run.after.active_combat
        _check(combat is not None and combat.pending_hits.get("p2") == 1, "1 hit against p2")

    _run(
        _case("units:sardakk_mech", _sardakk, setup=_valkyrie_setup, act=act, official=both,
              pax=both, outcome=lambda run: 1, same_in_both=True),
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


def test_archons_gift_secondary_without_a_token_while_coexisting(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """PAX: while your units coexist on a planet another player controls, resolve the secondary
    of THAT player's strategy card without spending a command token."""

    def free(run: PaxRun, owner: str = "p2") -> bool:
        with bound_registry(run.registry):
            return strategic_action.secondary_without_token(
                run.after.model_copy(update={"active_player_id": owner}), "p1", 1
            )

    def official(run: PaxRun) -> None:
        _check(not free(run), "official: the secondary costs a token")

    def pax(run: PaxRun) -> None:
        _check(free(run), "PAX: free while coexisting on p2's planet")
        _check(not free(run, "p1"), "never for the owner's own card")

    _run(
        _case("breakthroughs:xxchabt", _xxcha, setup=_coexist_setup, act=lambda _g: None,
              official=official, pax=pax, outcome=free),
        registry, pax_registry,
    )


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
