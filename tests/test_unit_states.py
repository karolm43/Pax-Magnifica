"""The four states of identical units and the owner's choice between them (RULES.md 62.27)."""

from __future__ import annotations

import itertools
from collections.abc import Iterator

import pytest

from src.core import (
    battle,
    board_graph,
    capacity,
    damage,
    fleet_pool,
    galvanize,
    invasion,
    movement,
    nexus,
    rules_hooks,
    timing,
    unit_ops,
    unit_states,
)
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.core.unit_ops import UnitCause
from src.core.unit_states import States

A, B = "102", "103"


@pytest.fixture(autouse=True)
def _bound() -> Iterator[None]:
    rules_hooks.bind_registry(_REGISTRY)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    yield
    board_graph.bind_grid_provider(previous)


_REGISTRY = StaticDataRegistry()


def _state(units: dict[str, int], zone: str = "space") -> GameState:
    """p1 = Last Bastion with ``units`` in system 102 (Wellon), p2 = Sol."""
    players = {
        "p1": PlayerState(player_id="p1", color="red", faction="bastion", home_position="101"),
        "p2": PlayerState(player_id="p2", color="blue", faction="sol", home_position="104"),
    }
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1", players=players,
        seating_order=list(players), rng_seed=3,
        systems={A: SystemState(position=A, system_id="19"),
                 B: SystemState(position=B, system_id="27")},
    )
    if zone == "space":
        state.systems[A].space_units["p1"] = dict(units)
    else:
        state.systems[A].planet_units[zone] = {"p1": dict(units)}
        state.systems[A].planet_owners[zone] = "p1"
    return state


def _read(state: GameState, base_type: str, zone: str = "space", position: str = A) -> States:
    return unit_states.read(state.systems[position], zone, "p1", base_type)


def _set(state: GameState, base_type: str, states: States, zone: str = "space") -> None:
    unit_states.write(state.systems[A], zone, "p1", base_type, states)


# ------------------------------------------------------------------------------- the model


def test_every_split_is_stored_and_read_back() -> None:
    for parts in itertools.product(range(3), repeat=4):
        states = States(*parts)
        state = _state({"dreadnought": states.total} if states.total else {})
        _set(state, "dreadnought", states)
        assert _read(state, "dreadnought") == states


def test_no_stale_overlap_or_token_returns() -> None:
    state = _state({"dreadnought": 2})
    _set(state, "dreadnought", States(1, 0, 0, 1))
    system = state.systems[A]
    damage.set_damaged(system, "space", "p1", "dreadnought", 0)  # repaired
    assert _read(state, "dreadnought") == States(1, 0, 1, 0)
    damage.set_damaged(system, "space", "p1", "dreadnought", 1)  # later another one is damaged
    assert _read(state, "dreadnought") == States(0, 1, 1, 0)
    unit_ops.remove_units(state, system, "space", "p1", "dreadnought", 2, UnitCause.DESTROYED)
    assert not (system.damaged_units or system.galvanized_units or system.galvanized_damaged)
    unit_ops.place_units(state, system, "space", "p1", "dreadnought", 2)
    assert _read(state, "dreadnought") == States(plain=2)


def test_status_phase_repairs_but_keeps_the_tokens() -> None:
    state = _state({"dreadnought": 2})
    _set(state, "dreadnought", States(0, 1, 0, 1))
    damage.repair_all(state)
    assert _read(state, "dreadnought") == States(1, 0, 1, 0)


def test_pick_follows_the_choice_and_its_defaults() -> None:
    group = States(1, 1, 1, 1)
    assert unit_states.pick(group, 2, 1) == States(1, 0, 1, 0)
    assert unit_states.pick(group, 2) == States(1, 1, 0, 0)  # removal: tokens last
    assert unit_states.pick(group, 2, galvanized_first=True) == States(0, 0, 1, 1)
    assert unit_states.pick(group, 1, damaged=True) == States(damaged=1)
    assert unit_states.pick(States(1, 0, 0, 1), 1, damaged=True) == States(both=1)
    for wrong in (-1, 3):
        with pytest.raises(ValueError, match="galvanized"):
            unit_states.pick(group, 2, wrong)
    with pytest.raises(ValueError, match="galvanized"):
        unit_states.pick(States(1, 0, 2, 0), 2, 0)  # only one unit without a token


def test_auto_assignment_is_always_possible_and_saves_galvanized_units() -> None:
    """Brute force: every legal assignment resolves, losing the fewest galvanized units."""
    for parts in itertools.product(range(3), repeat=4):
        group = States(*parts)
        undamaged = group.plain + group.galvanized
        for sustain in range(undamaged + 1):
            for destroy in range(undamaged - sustain + 1):
                for hurt in range(group.all_damaged + sustain + 1):
                    sustained, destroyed = unit_states.assign_hits(group, sustain, destroy, hurt)
                    left = unit_states.after_sustain(group, sustained) - destroyed
                    assert left.valid and destroyed.total == destroy + hurt
                    best = _fewest_tokens_lost(group, sustain, destroy, hurt)
                    assert destroyed.all_galvanized == best, (group, sustain, destroy, hurt)


def _fewest_tokens_lost(group: States, sustain: int, destroy: int, hurt: int) -> int:
    results = []
    for choice in itertools.product(range(sustain + 1), range(destroy + 1), range(hurt + 1)):
        try:
            results.append(
                unit_states.assign_hits(group, sustain, destroy, hurt, choice)[1].all_galvanized
            )
        except ValueError:
            continue
    return min(results)


# -------------------------------------------------------------------------- hit assignment


def _combat(state: GameState, hits: int) -> GameState:
    state.systems[A].space_units["p2"] = {"cruiser": 2}
    state.active_system = A
    state.active_combat = ActiveCombat(
        kind="space", position=A, attacker="p1", defender="p2", step=CombatStep.ASSIGN,
        pending_hits={"p1": hits},
        log=[{"round": 1, "phase": "COMBAT", "rolls": {}, "hits": {}, "losses": {},
              "sustained": {}}],
    )
    return timing.open_window(
        state, WindowType.COMBAT_ASSIGN_HITS, ["p1", "p2"], context={"position": A}
    )


@pytest.mark.parametrize(("chosen", "left"), [(0, States(1, 0, 1, 0)), (1, States(plain=2))])
def test_the_owner_chooses_which_cruiser_is_destroyed(chosen: int, left: States) -> None:
    state = _state({"cruiser": 3})
    _set(state, "cruiser", States(2, 0, 1, 0))
    state = _combat(state, 1)
    grid = grid_from_state(state, _REGISTRY)
    after = battle.assign_combat_hits(
        state, grid, _REGISTRY, "p1", sustain={}, destroy={"cruiser": 1}, destroy_damaged={},
        galvanized=battle.GalvanizedLosses(destroy={"cruiser": chosen}),
    )
    assert _read(after, "cruiser") == left
    with pytest.raises(ValueError, match="galvanized"):
        battle.assign_combat_hits(
            state, grid, _REGISTRY, "p1", sustain={}, destroy={"cruiser": 1}, destroy_damaged={},
            galvanized=battle.GalvanizedLosses(destroy={"cruiser": 2}),
        )


def test_direct_hit_destroys_the_ship_that_sustained() -> None:
    state = _state({"dreadnought": 3})
    _set(state, "dreadnought", States(1, 1, 1, 0))  # one other dreadnought is already damaged
    state = _combat(state, 2)
    grid = grid_from_state(state, _REGISTRY)
    after = battle.sustain_one(state, grid, _REGISTRY, "p1", "dreadnought", galvanized=True)
    assert _read(after, "dreadnought") == States(1, 1, 0, 1)
    after = battle.sustain_one(after, grid, _REGISTRY, "p1", "dreadnought", galvanized=False)
    combat = after.active_combat
    assert combat is not None
    assert [bool(e.get("galvanized")) for e in combat.sustained_ships] == [True, False]
    inputs = rules_hooks.inputs_for("action_cards:dh1")
    assert inputs is not None
    values = {o["value"] for o in inputs(after, _REGISTRY, "p2")[0]["options"]}
    assert values == {"dreadnought", "dreadnought+galvanized"}
    effect = rules_hooks.effect_for("action_cards:dh1")
    assert effect is not None
    hit = after.clone()
    effect(hit, _REGISTRY, "p2", {"ship": "dreadnought+galvanized"})
    assert _read(hit, "dreadnought") == States(damaged=2)  # exactly the galvanized, damaged one
    hit = after.clone()
    effect(hit, _REGISTRY, "p2", {"ship": "dreadnought"})
    assert _read(hit, "dreadnought") == States(0, 1, 0, 1)


# ------------------------------------------------------------- moving, landing, removing


def _moving(units: dict[str, int]) -> GameState:
    state = _state(units)
    state.active_system = B
    state.tactical_step = TacticalStep.MOVEMENT
    return state


@pytest.mark.parametrize("chosen", [0, 1])
def test_the_owner_chooses_which_ship_and_cargo_move(chosen: int) -> None:
    state = _moving({"carrier": 2, "infantry": 2})
    _set(state, "carrier", States(1, 0, 1, 0))
    _set(state, "infantry", States(1, 0, 1, 0))
    grid = grid_from_state(state, _REGISTRY)
    cargo = [movement.CargoPickup("infantry", 1, galvanized=chosen)]
    after = movement.move_fleet(
        state, grid, _REGISTRY, A, {"carrier": 1}, cargo, "p1", galvanized={"carrier": 1 - chosen}
    )
    assert _read(after, "carrier", position=B).all_galvanized == 1 - chosen
    assert _read(after, "infantry", position=B).all_galvanized == chosen
    assert galvanize.on_board(after) == 2
    with pytest.raises(ValueError, match="galvanized"):
        movement.move_fleet(state, grid, _REGISTRY, A, {"carrier": 1}, [], "p1",
                            galvanized={"carrier": 2})


def test_the_overlap_moves_with_its_unit() -> None:
    state = _state({"dreadnought": 2})
    _set(state, "dreadnought", States(1, 0, 0, 1))
    unit_ops.transfer_units(state, state.systems[A], "space", state.systems[B], "space", "p1",
                            "dreadnought", 1, galvanized=1)
    assert _read(state, "dreadnought") == States(plain=1)
    assert _read(state, "dreadnought", position=B) == States(both=1)


@pytest.mark.parametrize("chosen", [0, 2])
def test_the_owner_chooses_which_infantry_land(chosen: int) -> None:
    state = _state({"carrier": 1, "infantry": 4})
    _set(state, "infantry", States(2, 0, 2, 0))
    state.active_system = A
    state.tactical_step = TacticalStep.INVASION
    state.invasion = InvasionState(position=A, attacker="p1", phase=InvasionPhase.COMMIT)
    after = invasion.commit_ground_forces(
        state, _REGISTRY, {"wellon": {"infantry": 2}}, {"wellon": {"infantry": chosen}}
    )
    assert _read(after, "infantry", "wellon").all_galvanized == chosen


@pytest.mark.parametrize("chosen", [0, 1])
def test_the_owner_chooses_which_excess_units_are_removed(chosen: int) -> None:
    state = _state({"cruiser": 3})
    _set(state, "cruiser", States(2, 0, 1, 0))
    state.players["p1"].fleet_cc = 2
    state = timing.open_window(state, WindowType.FLEET_POOL, ["p1"], context={"position": A})
    after = fleet_pool.resolve_fleet_pool(
        state, _REGISTRY, "p1", {"cruiser": 1}, {"cruiser": chosen}
    )
    assert _read(after, "cruiser").all_galvanized == 1 - chosen

    state = _state({"carrier": 1, "infantry": 5})
    _set(state, "infantry", States(4, 0, 1, 0))
    state = timing.open_window(state, WindowType.CAPACITY, ["p1"], context={"position": A})
    after = capacity.resolve_capacity(state, _REGISTRY, "p1", {"infantry": 1},
                                      {"infantry": chosen})
    assert _read(after, "infantry").all_galvanized == 1 - chosen


def test_gravity_rift_dice_belong_to_particular_ships(monkeypatch: pytest.MonkeyPatch) -> None:
    """The first dice of a type are the galvanized ships' dice (RULES.md 62.27)."""

    class Rolls:
        def __init__(self, dice: list[int]) -> None:
            self.dice = dice

        def randint(self, _low: int, _high: int) -> int:
            return self.dice.pop(0)

    monkeypatch.setattr(movement, "rift_roll_nodes", lambda *_a, **_k: [A])
    for dice, left in (([1, 9], 0), ([9, 1], 1)):
        monkeypatch.setattr(movement, "next_rng", lambda _s, d=dice: Rolls(list(d)))
        state = _moving({"cruiser": 2})
        _set(state, "cruiser", States(1, 0, 1, 0))
        after = movement.move_fleet(
            state, grid_from_state(state, _REGISTRY), _REGISTRY, A, {"cruiser": 2}, [], "p1"
        )
        assert _read(after, "cruiser", position=B) == States(1 - left, 0, left, 0)
        assert galvanize.on_board(after) == left


def test_galvanizing_a_damaged_unit_is_its_own_choice() -> None:
    state = _state({"dreadnought": 2})
    _set(state, "dreadnought", States(1, 1, 0, 0))
    galvanize.galvanize(state, A, "space", "p1", "dreadnought", damaged=True)
    assert _read(state, "dreadnought") == States(1, 0, 0, 1)
    with pytest.raises(ValueError, match="damaged unit"):
        galvanize.galvanize(state, A, "space", "p1", "dreadnought", damaged=True)


def test_wormhole_nexus_activation_keeps_the_tokens() -> None:
    system = SystemState(position="tl", system_id=nexus.NEXUS_LOCKED_ID)
    system.planet_units = {nexus.LOCKED_PLANET_ID: {"p1": {"mech": 1}}}
    state = _state({})
    state.systems["tl"] = system
    unit_states.write(system, nexus.LOCKED_PLANET_ID, "p1", "mech", States(both=1))
    after = nexus.activate_nexus(state).systems["tl"]
    assert unit_states.read(after, nexus.ACTIVE_PLANET_ID, "p1", "mech") == States(both=1)
