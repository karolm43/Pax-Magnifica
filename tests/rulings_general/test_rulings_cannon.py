"""Space combat abilities and the invasion frame - rulings of ``docs/rules_tirules/R_*.md``.

Covers ``R_space_cannon``, ``R_anti_fighter_barrage``, ``R_bombardment``, ``R_pds``,
``R_planetary_shield``, ``R_invasion``, ``R_blockaded``, ``R_mechs`` and ``R_neutral_units``.
Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
points that cannot be tested live in ``tests/rulings_status.json``.
"""

from __future__ import annotations

import pytest

from src.core import (
    battle,
    coexistence,
    dice,
    fracture,
    invasion,
    invasion_common,
    invasion_defense,
    neutral,
    production,
    rules_hooks,
    space_cannon,
    technology,
)
from src.core.combat import resolve_unit_variant
from src.core.game_state import (
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.invasion import BombardAssignment
from src.core.invasion_common import GROUND_FORCES
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit
from tests.rulings import ruling
from tests.test_battle import _afb_assigned
from tests.test_battle import _grid as battle_grid
from tests.test_battle import _seek as battle_seek
from tests.test_battle import _state as battle_state
from tests.test_coexistence import _three_players
from tests.test_invasion import _PL1, _PL2
from tests.test_invasion import _state as inv_state
from tests.test_production import _state_with_dock_on_jord
from tests.test_space_cannon import _grid as sc_grid
from tests.test_space_cannon import _state as sc_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


# ================================================================================== Space Cannon


def _sc_shooters(
    state: GameState, registry: StaticDataRegistry, player: str
) -> list[space_cannon.SpaceCannonShooter]:
    return space_cannon.offense_shooters(state, sc_grid(), registry, player)


def _sc_hit(
    opened: GameState, registry: StaticDataRegistry, player: str, target: str | None = None
) -> GameState:
    """A space cannon roll that produced at least one hit (dice are seeded)."""
    for seed in range(1, 400):
        candidate = opened.clone()
        candidate.rng_seed = seed
        fired = space_cannon.fire_offense(candidate, sc_grid(), registry, player, target)
        if space_cannon.pending_hits(fired) is not None:
            return fired
    raise AssertionError("no seed produced a space cannon hit")


@ruling("R_space_cannon/rules-reference/1")
def test_non_active_player_may_use_space_cannon(registry: StaticDataRegistry) -> None:
    state = sc_state(pds={"p2": 1}, ships={"p1": {"destroyer": 1}})
    assert state.active_player_id == "p1"
    opened = space_cannon.open_offense(state, sc_grid(), registry)
    assert opened.pending_window is not None
    assert opened.pending_window.queue == ["p2"]  # p2 is not the active player


@ruling("R_space_cannon/rules-reference/2")
def test_space_cannon_hit_needs_the_unit_value_or_more(
    registry: StaticDataRegistry,
) -> None:
    state = sc_state(pds={"p2": 1}, ships={"p1": {"destroyer": 1}})
    rolled, results, total = space_cannon.roll_cannon(
        state, _sc_shooters(state, registry, "p2"), "p1"
    )
    assert len(results) == 1
    shot = results[0]
    assert shot.shooter.hits_on == 6  # PDS value from the unit data
    assert shot.hits == sum(1 for value in shot.dice if value >= 6)
    assert total == shot.hits


@ruling("R_space_cannon/rules-reference/2.1", "R_space_cannon/rules-reference/5.1")
def test_space_cannon_is_part_of_the_unit_data(registry: StaticDataRegistry) -> None:
    pds = resolve_unit_variant(registry, None, [], "pds")
    assert pds is not None and pds.space_cannon_hits_on is not None
    upgrade = resolve_unit_variant(registry, None, ["pds2"], "pds")
    assert upgrade is not None and upgrade.space_cannon_hits_on is not None


@ruling("R_space_cannon/rules-reference/2.2", "R_space_cannon/rules-reference/5.2")
def test_space_cannon_x_and_dice_flags_come_from_data(registry: StaticDataRegistry) -> None:
    pds = resolve_unit_variant(registry, None, [], "pds")
    assert pds is not None
    assert (pds.space_cannon_hits_on, pds.space_cannon_die_count) == (6, 1)
    flagship = resolve_unit_variant(registry, "xxcha", [], "flagship")
    assert flagship is not None
    assert (flagship.space_cannon_hits_on, flagship.space_cannon_die_count) == (5, 3)
    state = sc_state(ships={"p1": {"destroyer": 1}, "p2": {"flagship": 1}})
    state.players["p2"].faction = "xxcha"
    rolled, results, _ = space_cannon.roll_cannon(
        state, _sc_shooters(state, registry, "p2"), "p1"
    )
    assert [len(r.dice) for r in results] == [3]  # one such unit rolls three dice


@ruling("R_space_cannon/rules-reference/2.3")
def test_pds_upgrade_reaches_adjacent_systems_but_hits_the_active_one(
    registry: StaticDataRegistry,
) -> None:
    plain = sc_state(pds_adjacent={"p2": 1}, ships={"p1": {"destroyer": 1}})
    assert _sc_shooters(plain, registry, "p2") == []
    upgraded = sc_state(
        pds_adjacent={"p2": 1}, ships={"p1": {"destroyer": 1}}, techs={"p2": ["pds2"]}
    )
    shooters = _sc_shooters(upgraded, registry, "p2")
    assert [(s.remote, s.position, s.zone) for s in shooters] == [(True, "101", "pa")]
    assert space_cannon.offense_targets(upgraded, "p2") == ["p1"]  # ships in the active system
    assert set(space_cannon.target_ships(upgraded, "p1")) == {"destroyer"}


@ruling("R_space_cannon/rules-reference/2.4", "R_space_cannon/rules-reference/5.3")
def test_combat_roll_modifiers_do_not_affect_space_cannon(
    registry: StaticDataRegistry,
) -> None:
    state = sc_state(pds={"p2": 1}, ships={"p1": {"destroyer": 1}})
    state.players["p2"].faction = "jolnar"  # Fragile: -1 to every combat roll
    combat_modifier = rules_hooks.modify(
        rules_hooks.POINT_COMBAT_ROLL_MODIFIER, state, "p2", 0, {"kind": "space_combat"}
    )
    assert combat_modifier == -1
    _, results, _ = space_cannon.roll_cannon(state, _sc_shooters(state, registry, "p2"), "p1")
    assert [r.modifier for r in results] == [0]


@ruling("R_space_cannon/rules-reference/3")
def test_space_cannon_fires_without_any_ships_moved(registry: StaticDataRegistry) -> None:
    state = sc_state(pds={"p2": 1}, ships={"p1": {"destroyer": 1}})
    assert state.tactical_step is TacticalStep.SPACE_CANNON  # Move Ships already passed
    opened = space_cannon.open_offense(state, sc_grid(), registry)
    assert space_cannon.is_open(opened)


@ruling("R_space_cannon/rules-reference/4")
def test_each_hit_destroys_one_target_ship(registry: StaticDataRegistry) -> None:
    state = sc_state(pds={"p2": 12}, ships={"p1": {"destroyer": 2}})
    fired = _sc_hit(space_cannon.open_offense(state, sc_grid(), registry), registry, "p2")
    pending = space_cannon.pending_hits(fired)
    assert pending is not None
    required = space_cannon.required_hits(fired, "p1", registry)
    assert required == min(pending.hits, 2)
    after = space_cannon.assign_hits(fired, "p1", {"destroyer": required})
    left = after.systems["000"].space_units.get("p1", {}).get("destroyer", 0)
    assert left == 2 - required


@ruling("R_space_cannon/rules-reference/4.1")
def test_other_players_must_target_the_active_player(
    registry: StaticDataRegistry,
) -> None:
    state = sc_state(pds={"p2": 1}, ships={"p1": {"destroyer": 1}, "p3": {"cruiser": 1}})
    assert space_cannon.offense_targets(state, "p2") == ["p1"]


@ruling("R_space_cannon/rules-reference/4.2")
def test_active_player_picks_a_player_with_ships(registry: StaticDataRegistry) -> None:
    state = sc_state(
        pds={"p1": 1}, ships={"p1": {"destroyer": 1}, "p2": {"cruiser": 1}, "p3": {"cruiser": 1}}
    )
    assert space_cannon.offense_targets(state, "p1") == ["p2", "p3"]
    opened = space_cannon.open_offense(state, sc_grid(), registry)
    with pytest.raises(ValueError, match="Choose"):
        space_cannon.fire_offense(opened, sc_grid(), registry, "p1", None)


def _defense_state(
    registry: StaticDataRegistry,
    planets: dict[str, dict[str, dict[str, int]]],
    space: dict[str, dict[str, int]] | None = None,
    grid: HexGrid | None = None,
) -> GameState:
    """p1 (active) has just committed to ``_PL1``; p2 defends with the given planet units."""
    state = inv_state(space, planets, {_PL1: "p2"})
    state.players["p2"].controlled_planets = [_PL1]
    state = invasion.begin_invasion(state, grid or battle_grid(), registry)
    state = invasion.commit_ground_forces(
        state, registry, {_PL1: {t: n for t, n in (space or {}).get("p1", {}).items()
                               if t in GROUND_FORCES}}
    )
    return state


@ruling("R_space_cannon/rules-reference/5")
def test_space_cannon_defense_rolls_for_the_invaded_planet(
    registry: StaticDataRegistry,
) -> None:
    state = _defense_state(registry, {_PL1: {"p2": {"pds": 2, "infantry": 1}}},
                          {"p1": {"infantry": 3}})
    state = invasion.advance(state, battle_grid(), registry)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.SPACE_CANNON_DEFENSE
    shooters = invasion_defense.defense_shooters(state, registry, _PL1)
    assert [(s.base_type, s.count, s.hits_on) for s in shooters] == [("pds", 2, 6)]


@ruling("R_space_cannon/rules-reference/5.4")
def test_adjacent_pds_cannot_fire_during_space_cannon_defense(
    registry: StaticDataRegistry,
) -> None:
    state = inv_state({}, {_PL1: {"p2": {"infantry": 1}}}, {_PL1: "p2"})
    state.systems["101"] = SystemState(
        position="101", system_id="20", planet_units={_PL1: {"p2": {"pds": 1}}}
    )
    state.players["p2"].technologies = ["pds2"]  # deep space cannon
    grid = HexGrid()
    grid.place_system("000", "09", anomalies=set())
    grid.place_system("101", "20", anomalies=set())
    grid.build_edges()
    state.invasion = InvasionState(
        position="000", attacker="p1", phase=InvasionPhase.SPACE_CANNON_DEFENSE
    )
    assert space_cannon.offense_shooters(state, grid, registry, "p2")  # fires on offence
    assert invasion_defense.defense_shooters(state, registry, _PL1) == []


@ruling("R_space_cannon/rules-reference/6", "R_space_cannon/rules-reference/6.1")
def test_defense_hits_kill_ground_forces_on_that_planet_only(
    registry: StaticDataRegistry,
) -> None:
    state = _defense_state(
        registry,
        {_PL1: {"p2": {"pds": 3, "infantry": 1}}, _PL2: {"p2": {"infantry": 2}}},
        {"p1": {"infantry": 4}},
    )
    state = invasion.advance(state, battle_grid(), registry)
    fired = None
    for seed in range(1, 400):
        candidate = state.clone()
        candidate.rng_seed = seed
        shot = invasion.defense_fire(candidate, battle_grid(), registry, _PL1)
        if shot.invasion is not None and shot.invasion.defense_pending.get(_PL1, 0) > 0:
            fired = shot
            break
    assert fired is not None, "no seed produced defence hits"
    required = invasion.required_defense_hits(fired, battle_grid(), registry, _PL1)
    done = invasion.assign_defense_hits(
        fired, battle_grid(), registry, _PL1,
        sustain={}, destroy={"infantry": required}, destroy_damaged={},
    )
    planet = done.systems["000"].planet_units
    assert planet[_PL1]["p1"]["infantry"] == 4 - required
    assert planet[_PL2]["p2"] == {"infantry": 2}  # the other planet is untouched


@ruling("R_space_cannon/notes/3")
def test_pds_fires_without_ground_forces_and_with_a_command_token(
    registry: StaticDataRegistry,
) -> None:
    from src.core import command_tokens

    state = sc_state(pds={"p2": 1}, ships={"p1": {"destroyer": 1}})
    command_tokens.place_token(state, state.systems["000"], "p2")
    assert "p2" in state.systems["000"].command_tokens
    assert not state.systems["000"].planet_units["pl"]["p2"].get("infantry")
    shooters = _sc_shooters(state, registry, "p2")
    assert [(s.base_type, s.hits_on) for s in shooters] == [("pds", 6)]


@ruling("R_space_cannon/notes/4")
def test_using_space_cannon_uses_every_eligible_unit(registry: StaticDataRegistry) -> None:
    state = sc_state(
        pds={"p2": 2}, pds_adjacent={"p2": 1}, ships={"p1": {"destroyer": 1}},
        techs={"p2": ["pds2"]},
    )
    opened = space_cannon.open_offense(state, sc_grid(), registry)
    assert opened.pending_window is not None
    fired = space_cannon.fire_offense(opened, sc_grid(), registry, "p2", None)
    log = space_cannon.read_log(fired)
    assert len(log) == 1
    groups = [(entry["baseType"] if "baseType" in entry else entry["name"])
              for entry in log[0]["rolls"]]
    assert len(log[0]["rolls"]) == 2  # the local PDS group and the remote one
    assert sum(len(entry["dice"]) for entry in log[0]["rolls"]) == 3
    assert sorted(group for group in groups) == sorted(["pds", "pds"])


@ruling("R_space_cannon/notes/4.1")
def test_plasma_scoring_is_optional_for_space_cannon(registry: StaticDataRegistry) -> None:
    state = sc_state(pds={"p2": 1}, ships={"p1": {"destroyer": 1}}, techs={"p2": ["ps"]})
    shooters = _sc_shooters(state, registry, "p2")
    assert space_cannon.cannon_extra(state, shooters) == {}  # no pick -> no extra die
    key = shooters[0].key
    assert space_cannon.cannon_extra(state, shooters, plasma_unit=key) == {key: 1}


@ruling("R_space_cannon/notes/6")
def test_a_player_cannot_shoot_their_own_units(registry: StaticDataRegistry) -> None:
    state = sc_state(
        pds={"p1": 1, "p2": 1}, ships={"p1": {"destroyer": 1}, "p2": {"cruiser": 1}}
    )
    assert "p1" not in space_cannon.offense_targets(state, "p1")
    opened = space_cannon.open_offense(state, sc_grid(), registry)
    with pytest.raises(ValueError, match="cannot shoot at"):
        space_cannon.fire_offense(opened, sc_grid(), registry, "p1", "p1")


@ruling("R_space_cannon/notes/7")
def test_sustain_damage_cancels_a_space_cannon_hit(registry: StaticDataRegistry) -> None:
    state = sc_state(pds={"p2": 4}, ships={"p1": {"dreadnought": 1}})
    opened = space_cannon.open_offense(state, sc_grid(), registry)
    fired = None
    for seed in range(1, 400):
        candidate = opened.clone()
        candidate.rng_seed = seed
        shot = space_cannon.fire_offense(candidate, sc_grid(), registry, "p2", None)
        pending = space_cannon.pending_hits(shot)
        if pending is not None and pending.hits == 1:
            fired = shot
            break
    assert fired is not None, "no seed produced exactly one space cannon hit"
    after = space_cannon.assign_hits(fired, "p1", sustain={"dreadnought": 1})
    assert after.systems["000"].space_units["p1"] == {"dreadnought": 1}
    assert after.systems["000"].damaged_units["space"]["p1"]["dreadnought"] == 1


@ruling("R_space_cannon/notes/8")
def test_mech_sustain_damage_cancels_a_defence_hit(registry: StaticDataRegistry) -> None:
    state = _defense_state(
        registry, {_PL1: {"p2": {"pds": 4, "infantry": 1}}}, {"p1": {"mech": 1, "infantry": 1}}
    )
    state = invasion.advance(state, battle_grid(), registry)
    fired = None
    for seed in range(1, 400):
        candidate = state.clone()
        candidate.rng_seed = seed
        shot = invasion.defense_fire(candidate, battle_grid(), registry, _PL1)
        if shot.invasion is not None and shot.invasion.defense_pending.get(_PL1, 0) == 1:
            fired = shot
            break
    assert fired is not None, "no seed produced exactly one defence hit"
    done = invasion.assign_defense_hits(
        fired, battle_grid(), registry, _PL1,
        sustain={"mech": 1}, destroy={}, destroy_damaged={},
    )
    assert done.systems["000"].planet_units[_PL1]["p1"]["mech"] == 1
    assert done.systems["000"].damaged_units[_PL1]["p1"]["mech"] == 1


@ruling("R_space_cannon/notes/9")
def test_a_zero_on_the_die_is_a_ten() -> None:
    state, rolled = dice.roll_dice(GameState(rng_seed=7), 40)
    assert all(1 <= value <= 10 for value in rolled)
    assert dice.count_hits([10], 10) == 1
    assert dice.count_hits([0], 10) == 0  # a physical zero never reaches the engine as 0


# ====================================================================== Anti-Fighter Barrage


@ruling("R_anti_fighter_barrage/rules-reference/1")
def test_afb_rolls_per_unit_and_counts_hits(registry: StaticDataRegistry) -> None:
    state = battle_state({"p1": {"destroyer": 2}, "p2": {"fighter": 1}})
    started = battle.start_combat(state, battle_grid(), registry)
    resolved = battle.resolve_afb(started, battle_grid(), registry)
    combat = resolved.active_combat
    assert combat is not None
    entry = combat.log[-1]
    assert entry["phase"] == "AFB"
    roll = entry["rolls"]["p1"][0]
    assert (roll["baseType"], roll["hitsOn"]) == ("destroyer", 9)
    assert len(roll["dice"]) == 4  # 2 destroyers x 2 dice (unit data)
    assert roll["hits"] == sum(1 for value in roll["dice"] if value >= 9)
    assert entry["hits"]["p1"] == roll["hits"]


@ruling("R_anti_fighter_barrage/rules-reference/1.1", "R_anti_fighter_barrage/rules-reference/1.2")
def test_afb_value_and_dice_come_from_the_unit_data(registry: StaticDataRegistry) -> None:
    destroyer = resolve_unit_variant(registry, None, [], "destroyer")
    assert destroyer is not None
    assert (destroyer.afb_hits_on, destroyer.afb_die_count) == (9, 2)
    upgraded = resolve_unit_variant(registry, None, ["dd2"], "destroyer")
    assert upgraded is not None
    assert (upgraded.afb_hits_on, upgraded.afb_die_count) == (6, 3)
    state = battle_state({"p1": {"destroyer": 1}, "p2": {"fighter": 1}})
    state.players["p1"].technologies = ["dd2"]
    started = battle.start_combat(state, battle_grid(), registry)
    resolved = battle.resolve_afb(started, battle_grid(), registry)
    assert resolved.active_combat is not None
    roll = resolved.active_combat.log[-1]["rolls"]["p1"][0]
    assert (roll["hitsOn"], len(roll["dice"])) == (6, 3)


@ruling("R_anti_fighter_barrage/rules-reference/1.3")
def test_combat_roll_modifiers_do_not_affect_afb(registry: StaticDataRegistry) -> None:
    state = battle_state({"p1": {"destroyer": 1}, "p2": {"fighter": 1}})
    state.players["p1"].faction = "jolnar"  # Fragile: -1 to every combat roll
    assert rules_hooks.modify(
        rules_hooks.POINT_COMBAT_ROLL_MODIFIER, state, "p1", 0, {"kind": "space_combat"}
    ) == -1
    started = battle.start_combat(state, battle_grid(), registry)
    resolved = battle.resolve_afb(started, battle_grid(), registry)
    assert resolved.active_combat is not None
    assert resolved.active_combat.log[-1]["rolls"]["p1"][0]["modifier"] == 0


@ruling("R_anti_fighter_barrage/rules-reference/1.4")
def test_afb_is_used_even_without_fighters(registry: StaticDataRegistry) -> None:
    state = battle_state({"p1": {"destroyer": 2}, "p2": {"dreadnought": 1}})
    started = battle.start_combat(state, battle_grid(), registry)
    assert started.active_combat is not None
    assert started.active_combat.step is CombatStep.AFB
    resolved = battle.resolve_afb(started, battle_grid(), registry)
    combat = resolved.active_combat
    assert combat is not None
    assert combat.afb["p1"]  # rolled although there were no fighters to hit
    assert resolved.systems["000"].space_units["p2"] == {"dreadnought": 1}


@ruling("R_anti_fighter_barrage/rules-reference/2")
def test_one_fighter_is_destroyed_per_afb_hit(registry: StaticDataRegistry) -> None:
    state = battle_state({"p1": {"destroyer": 4}, "p2": {"fighter": 2, "cruiser": 1}})
    started = battle.start_combat(state, battle_grid(), registry)
    after = _afb_assigned(started, registry)
    combat = after.active_combat
    assert combat is not None
    hits = sum(entry["hits"] for entry in combat.afb["p1"])
    fighters = after.systems["000"].space_units["p2"].get("fighter", 0)
    assert fighters == max(0, 2 - hits)
    # ... and no non-fighter ship is touched by plain AFB hits.
    assert after.systems["000"].space_units["p2"].get("cruiser", 0) == 1


@ruling("R_anti_fighter_barrage/rules-reference/2.1")
def test_excess_afb_hits_have_no_effect(registry: StaticDataRegistry) -> None:
    state = battle_state({"p1": {"destroyer": 8}, "p2": {"fighter": 1, "cruiser": 1}})
    started = battle.start_combat(state, battle_grid(), registry)

    after = battle_seek(
        started,
        lambda candidate: _afb_assigned(candidate, registry),
        lambda candidate: candidate.active_combat is not None
        and sum(e["hits"] for e in candidate.active_combat.afb["p1"]) > 1,
    )
    assert after.systems["000"].space_units["p2"].get("fighter", 0) == 0
    assert after.systems["000"].space_units["p2"].get("cruiser", 0) == 1


@ruling("R_anti_fighter_barrage/notes/1")
def test_a_non_fighter_cannot_sustain_an_afb_hit(registry: StaticDataRegistry) -> None:
    state = battle_state({"p1": {"destroyer": 4}, "p2": {"fighter": 1, "dreadnought": 1}})
    started = battle.start_combat(state, battle_grid(), registry)
    resolved = battle.resolve_afb(started, battle_grid(), registry)
    assert resolved.active_combat is not None
    assert resolved.active_combat.step is CombatStep.ASSIGN
    assert resolved.active_combat.hit_targets["p2"]["types"] == ["fighter"]
    with pytest.raises(ValueError):
        battle.assign_combat_hits(
            resolved, battle_grid(), registry, "p2",
            sustain={"dreadnought": 1}, destroy={}, destroy_damaged={},
        )


@ruling("R_anti_fighter_barrage/notes/2")
def test_shields_holding_cancels_an_afb_hit(registry: StaticDataRegistry) -> None:
    from tests.test_reactions_combat import _afb_assign, _can, _play

    state = _afb_assign(battle_grid(), registry, ["sh2"])
    assert _can(state, registry, "p2", "sh2")
    after = _play(state, registry, "p2", "sh2", {"count": 1})
    assert after.active_combat is not None
    assert after.active_combat.pending_hits["p2"] == 0


@ruling("R_anti_fighter_barrage/notes/3")
def test_afb_dice_are_physical_tens() -> None:
    _, rolled = dice.roll_dice(GameState(rng_seed=11), 25)
    assert min(rolled) >= 1 and max(rolled) <= 10
    assert dice.count_hits([10, 9], 9) == 2

# ================================================================================== Bombardment


def _bombard_state(
    registry: StaticDataRegistry,
    space: dict[str, dict[str, int]],
    planets: dict[str, dict[str, dict[str, int]]],
    owners: dict[str, str] | None = None,
) -> GameState:
    """p1 (active) opens an invasion with bombardment targets; p2 owns the planets."""
    state = inv_state(space, planets, owners or {_PL1: "p2"})
    return invasion.begin_invasion(state, battle_grid(), registry)


def _bombard_hits(
    state: GameState,
    registry: StaticDataRegistry,
    assignments: list[BombardAssignment],
    hits: int = 1,
) -> GameState:
    """A bombardment roll that left exactly ``hits`` hits pending (dice are seeded)."""
    for seed in range(1, 600):
        candidate = state.clone()
        candidate.rng_seed = seed
        try:
            rolled = invasion.bombard(candidate, battle_grid(), registry, assignments)
        except ValueError:
            continue
        assert rolled.invasion is not None
        if sum(rolled.invasion.bombard_pending.values()) == hits:
            return rolled
    raise AssertionError(f"no seed produced exactly {hits} bombardment hit(s)")


@ruling("R_bombardment/rules-reference/1", "R_bombardment/notes/3")
def test_bombardment_rolls_per_unit_against_the_declared_planet(
    registry: StaticDataRegistry,
) -> None:
    from src.core.invasion import BombardAssignment

    state = _bombard_state(
        registry, {"p1": {"dreadnought": 2}}, {_PL1: {"p2": {"infantry": 3}}}
    )
    assert state.invasion is not None and state.invasion.phase is InvasionPhase.BOMBARDMENT
    groups = [(g.base_type, g.count, g.hits_on) for g in invasion.bombard_groups(state, registry)]
    assert groups == [("dreadnought", 2, 5)]
    rolled = invasion.bombard(
        state, battle_grid(), registry, [BombardAssignment("dreadnought", _PL1, 2)]
    )
    assert rolled.invasion is not None
    entry = rolled.invasion.log[-1]
    assert [(r["baseType"], r["count"], r["hitsOn"]) for r in entry["rolls"]] == [
        ("dreadnought", 2, 5)
    ]
    assert len(entry["rolls"][0]["dice"]) == 2
    assert entry["hits"] == sum(1 for value in entry["rolls"][0]["dice"] if value >= 5)
    assert entry["planet"] == _PL1  # every die of the unit hit that one planet


@ruling("R_bombardment/rules-reference/1.1", "R_bombardment/rules-reference/1.2")
def test_bombardment_value_and_dice_come_from_the_unit_data(
    registry: StaticDataRegistry,
) -> None:
    from src.core.invasion import BombardAssignment

    dread = resolve_unit_variant(registry, None, [], "dreadnought")
    assert dread is not None
    assert (dread.bombard_hits_on, dread.bombard_die_count) == (5, 1)
    war_sun = resolve_unit_variant(registry, None, ["ws"], "warsun")
    assert war_sun is not None
    assert (war_sun.bombard_hits_on, war_sun.bombard_die_count) == (3, 3)
    state = inv_state(
        {"p1": {"warsun": 1}}, {_PL1: {"p2": {"infantry": 2}}}, {_PL1: "p2"}
    )
    state.players["p1"].technologies = ["ws"]
    state = invasion.begin_invasion(state, battle_grid(), registry)
    assert state.invasion is not None
    rolled = invasion.bombard(
        state, battle_grid(), registry, [BombardAssignment("warsun", _PL1, 1)]
    )
    assert rolled.invasion is not None
    entry = rolled.invasion.log[-1]
    assert entry["rolls"][0]["hitsOn"] == 3
    assert len(entry["rolls"][0]["dice"]) == 3  # the (Y) value


@ruling("R_bombardment/rules-reference/1.3")
def test_combat_roll_modifiers_do_not_affect_bombardment(
    registry: StaticDataRegistry,
) -> None:
    from src.core.invasion import BombardAssignment

    state = _bombard_state(
        registry, {"p1": {"dreadnought": 1}}, {_PL1: {"p2": {"infantry": 2}}}
    )
    state.players["p1"].faction = "jolnar"  # Fragile: -1 to every combat roll
    assert rules_hooks.modify(
        rules_hooks.POINT_COMBAT_ROLL_MODIFIER, state, "p1", 0, {"kind": "space_combat"}
    ) == -1
    rolled = invasion.bombard(
        state, battle_grid(), registry, [BombardAssignment("dreadnought", _PL1, 1)]
    )
    assert rolled.invasion is not None
    assert rolled.invasion.log[-1]["rolls"][0]["modifier"] == 0


@ruling("R_bombardment/rules-reference/1.4")
def test_each_unit_declares_its_planet_before_rolling(
    registry: StaticDataRegistry,
) -> None:
    from src.core.invasion import BombardAssignment

    state = _bombard_state(
        registry,
        {"p1": {"dreadnought": 2}},
        {_PL1: {"p2": {"infantry": 2}}, _PL2: {"p2": {"infantry": 2}}},
        {_PL1: "p2", _PL2: "p2"},
    )
    rolled = invasion.bombard(
        state,
        battle_grid(),
        registry,
        [
            BombardAssignment("dreadnought", _PL1, 1),
            BombardAssignment("dreadnought", _PL2, 1),
        ],
    )
    assert rolled.invasion is not None
    by_planet = {
        entry["planet"]: entry for entry in rolled.invasion.log if entry["phase"] == "BOMBARDMENT"
    }
    assert sorted(by_planet) == sorted([_PL1, _PL2])
    for entry in by_planet.values():
        assert len(entry["rolls"][0]["dice"]) == 1  # one die per declared unit, one planet


@ruling("R_bombardment/rules-reference/1.5")
def test_harrow_does_not_hit_the_l1z1x_own_ground_forces(
    registry: StaticDataRegistry,
) -> None:
    from src.core.hooks.factions import l1z1x
    from tests.factions.test_l1z1x import _END, THIBAH, _harrow_state

    state = _harrow_state()
    state.rng_seed = 3
    l1z1x.harrow(state, "p1", {**_END, "params": {}})
    assert state.systems["102"].planet_units[THIBAH]["p1"] == {"infantry": 1}
    assert state.active_combat is not None


@ruling("R_bombardment/rules-reference/1.6")
def test_planetary_shield_blocks_bombardment(registry: StaticDataRegistry) -> None:
    state = _bombard_state(
        registry,
        {"p1": {"infantry": 1, "dreadnought": 2}},
        {_PL1: {"p2": {"infantry": 2, "pds": 1}}},
    )
    assert invasion.bombard_targets(state, registry) == []
    assert invasion.bombard_groups(state, registry) == []
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.COMMIT  # nothing to bombard


@ruling("R_bombardment/rules-reference/1.7")
def test_coexisting_defenders_are_bombarded_separately(
    registry: StaticDataRegistry,
) -> None:
    from src.core.invasion import BombardAssignment

    state = _three_players()
    state.systems["000"].space_units["p1"] = {"dreadnought": 2}
    del state.systems["000"].planet_units[_PL1]["p3"]["pds"]
    state = invasion.begin_invasion(state, battle_grid(), registry)
    with pytest.raises(ValueError, match="Choose whose units"):
        invasion.bombard(
            state, battle_grid(), registry, [BombardAssignment("dreadnought", _PL1, 2)]
        )
    rolled = invasion.bombard(
        state,
        battle_grid(),
        registry,
        [
            BombardAssignment("dreadnought", _PL1, 1, "p2"),
            BombardAssignment("dreadnought", _PL1, 1, "p3"),
        ],
    )
    assert rolled.invasion is not None
    entries = [e for e in rolled.invasion.log if e["phase"] == "BOMBARDMENT"]
    assert sorted(str(e["defender"]) for e in entries) == ["p2", "p3"]
    assert len(entries) == 2  # one roll per targeted player


@ruling("R_bombardment/rules-reference/2", "R_bombardment/notes/5")
def test_defender_destroys_or_damages_ground_forces_per_hit(
    registry: StaticDataRegistry,
) -> None:
    from src.core.invasion import BombardAssignment

    state = _bombard_state(
        registry,
        {"p1": {"dreadnought": 1}},
        {_PL1: {"p2": {"infantry": 2, "mech": 1}}},
    )
    rolled = _bombard_hits(
        state, registry, [BombardAssignment("dreadnought", _PL1, 1)], hits=1
    )
    after = invasion.assign_bombard_hits(
        rolled, battle_grid(), registry, _PL1, "p2",
        sustain={"mech": 1}, destroy={}, destroy_damaged={},
    )
    assert after.systems["000"].planet_units[_PL1]["p2"]["mech"] == 1
    assert after.systems["000"].damaged_units[_PL1]["p2"]["mech"] == 1


@ruling("R_bombardment/rules-reference/2.1")
def test_excess_bombardment_hits_have_no_effect(registry: StaticDataRegistry) -> None:
    from src.core.invasion import BombardAssignment

    state = _bombard_state(
        registry, {"p1": {"dreadnought": 3}}, {_PL1: {"p2": {"infantry": 1}}}
    )
    rolled = _bombard_hits(
        state, registry, [BombardAssignment("dreadnought", _PL1, 3)], hits=3
    )
    assert rolled.invasion is not None
    assert rolled.invasion.bombard_pending[_PL1] == 3
    assert invasion.required_bombard_hits(rolled, battle_grid(), registry, _PL1) == 1


@ruling("R_bombardment/notes/1")
def test_only_the_active_players_units_bombard(registry: StaticDataRegistry) -> None:
    state = _bombard_state(
        registry,
        {"p1": {"dreadnought": 1}, "p2": {"dreadnought": 2}},
        {_PL1: {"p2": {"infantry": 2}}},
    )
    assert state.active_player_id == "p1"
    assert state.invasion is not None and state.invasion.attacker == "p1"
    assert [g.base_type for g in invasion.bombard_groups(state, registry)] == ["dreadnought"]
    assert invasion.bombard_groups(state, registry)[0].count == 1  # p2's two do not fire


@ruling("R_bombardment/notes/2", "R_bombardment/notes/2.1")
def test_bombardment_happens_outside_of_combat(registry: StaticDataRegistry) -> None:
    from src.core.invasion import BombardAssignment

    state = _bombard_state(
        registry, {"p1": {"dreadnought": 1}}, {_PL1: {"p2": {"infantry": 2}}}
    )
    assert state.active_combat is None
    rolled = invasion.bombard(
        state, battle_grid(), registry, [BombardAssignment("dreadnought", _PL1, 1)]
    )
    assert rolled.active_combat is None  # no combat starts, so no combat can be won


@ruling("R_bombardment/notes/4")
def test_bombardment_may_be_skipped_but_then_uses_every_unit(
    registry: StaticDataRegistry,
) -> None:
    from src.core.invasion import BombardAssignment

    state = _bombard_state(
        registry, {"p1": {"dreadnought": 2}}, {_PL1: {"p2": {"infantry": 3}}}
    )
    skipped = invasion.advance(state, battle_grid(), registry)
    assert skipped.invasion is not None
    assert skipped.invasion.phase is InvasionPhase.COMMIT  # declining is allowed
    with pytest.raises(ValueError, match="every unit"):
        invasion.bombard(
            state, battle_grid(), registry, [BombardAssignment("dreadnought", _PL1, 1)]
        )


@ruling("R_bombardment/notes/4.1")
def test_plasma_scoring_extra_die_is_optional(registry: StaticDataRegistry) -> None:
    from src.core.invasion import BombardAssignment

    state = _bombard_state(
        registry, {"p1": {"dreadnought": 3}}, {_PL1: {"p2": {"infantry": 3}}}
    )
    state.players["p1"].technologies = ["ps"]
    assert invasion.plasma_bombard_dice(state) == 1
    assignment = BombardAssignment("dreadnought", _PL1, 3)
    without = invasion.bombard(state, battle_grid(), registry, [assignment])
    with_plasma = invasion.bombard(
        state, battle_grid(), registry, [assignment], plasma_unit=assignment.key
    )
    assert without.invasion is not None and with_plasma.invasion is not None
    assert len(without.invasion.log[-1]["rolls"][0]["dice"]) == 3
    assert len(with_plasma.invasion.log[-1]["rolls"][0]["dice"]) == 4  # zero or one extra die


@ruling("R_bombardment/notes/6")
def test_bombardment_dice_are_read_as_ten_on_a_zero() -> None:
    _, rolled = dice.roll_dice(GameState(rng_seed=5), 30)
    assert all(1 <= value <= 10 for value in rolled)
    assert dice.count_hits([10], 3) == 1


# ====================================================================================== PDS


@ruling("R_pds/rules-reference/1", "R_pds/notes/1", "R_pds/notes/2")
def test_pds_is_a_structure_with_space_cannon_and_planetary_shield(
    registry: StaticDataRegistry,
) -> None:
    pds = resolve_unit_variant(registry, None, [], "pds")
    assert pds is not None
    assert pds.is_structure and not pds.is_ship
    assert not is_space_unit("pds")  # lives on a planet (also a unit)
    assert pds.space_cannon_hits_on == 6
    assert pds.planetary_shield is True


@ruling("R_pds/rules-reference/2")
def test_pds_is_placed_by_the_construction_strategy_card() -> None:
    from src.core.strategy_cards import common as structure_card

    state = _state_with_dock_on_jord()
    placeable = structure_card.placeable_structures(state, "p1")
    assert "pds" in placeable["jord"]


@ruling("R_pds/rules-reference/3")
def test_a_planet_holds_at_most_two_pds() -> None:
    from src.core.strategy_cards import common as structure_card

    state = _state_with_dock_on_jord()
    state.systems["000"].planet_units["jord"]["p1"]["pds"] = 2
    problem = structure_card.structure_problem(state, "p1", "jord", "pds")
    assert problem is not None and "maximum" in problem
    state.systems["000"].planet_units["jord"]["p1"]["pds"] = 1
    assert structure_card.structure_problem(state, "p1", "jord", "pds") is None


@ruling("R_pds/rules-reference/4.1")
def test_a_pds_only_player_keeps_the_planet() -> None:
    from src.core import control

    state = inv_state({}, {_PL1: {"p2": {"pds": 1}, "p1": {"infantry": 1}}}, {_PL1: "p2"})
    heir = control.settle_planet(state, "000", _PL1)
    assert heir is None
    assert state.systems["000"].planet_owners[_PL1] == "p2"
    # R_pds/4: the PDS itself is still destroyed (no ground forces of p2 next to p1's infantry).
    assert state.systems["000"].planet_units[_PL1].get("p2", {}) == {}


# =========================================================================== Planetary Shield


@ruling("R_planetary_shield/rules-reference/2")
def test_planetary_shield_prevents_harrow() -> None:
    from src.core.hooks.factions import l1z1x
    from tests.factions.test_l1z1x import _END, THIBAH, _harrow_state

    state = _harrow_state()
    state.systems["102"].planet_units[THIBAH]["p2"]["pds"] = 1
    assert not l1z1x._harrow_ready(state, "p1", _END)
    del state.systems["102"].planet_units[THIBAH]["p2"]["pds"]
    assert l1z1x._harrow_ready(state, "p1", _END)


@ruling("R_planetary_shield/rules-reference/3")
def test_a_war_sun_strips_planetary_shield_in_its_system(
    registry: StaticDataRegistry,
) -> None:
    planets = {_PL1: {"p2": {"infantry": 2, "pds": 1}}}
    plain = _bombard_state(registry, {"p1": {"infantry": 1}}, planets)
    infos = {info.planet: info for info in invasion_common.planet_infos(plain, registry)}
    assert infos[_PL1].has_shield and infos[_PL1].shielded

    state = inv_state({"p1": {"infantry": 1, "warsun": 1}}, planets, {_PL1: "p2"})
    state.players["p1"].technologies = ["ws"]
    war = invasion.begin_invasion(state, battle_grid(), registry)
    infos = {info.planet: info for info in invasion_common.planet_infos(war, registry)}
    assert infos[_PL1].has_shield  # the PDS still has the ability ...
    assert not infos[_PL1].shielded  # ... but it is treated as if it did not


@ruling("R_planetary_shield/rules-reference/3.2")
def test_a_war_sun_may_bombard_a_shielded_planet(
    registry: StaticDataRegistry,
) -> None:
    shielded = {_PL1: {"p2": {"infantry": 2, "pds": 1}}}
    blocked = _bombard_state(registry, {"p1": {"infantry": 1, "dreadnought": 1}}, shielded)
    assert invasion.bombard_targets(blocked, registry) == []
    war_state = _bombard_state(
        registry, {"p1": {"infantry": 1, "dreadnought": 1, "warsun": 1}}, shielded
    )
    war_state.players["p1"].technologies = ["ws"]
    war_state = invasion.begin_invasion(war_state, battle_grid(), registry)
    assert war_state.invasion is not None
    assert invasion.bombard_targets(war_state, registry) == [_PL1]


@ruling("R_planetary_shield/notes/1")
def test_shield_on_one_planet_does_not_protect_another(
    registry: StaticDataRegistry,
) -> None:
    planets = {
        _PL1: {"p2": {"infantry": 1, "pds": 1}},  # shielded
        _PL2: {"p2": {"infantry": 2}},  # no shield
    }
    state = _bombard_state(registry, {"p1": {"dreadnought": 2}}, planets,
                           {_PL1: "p2", _PL2: "p2"})
    assert invasion.bombard_targets(state, registry) == [_PL2]
    war = inv_state(
        {"p1": {"dreadnought": 2, "warsun": 1}}, planets, {_PL1: "p2", _PL2: "p2"}
    )
    war.players["p1"].technologies = ["ws"]
    war = invasion.begin_invasion(war, battle_grid(), registry)
    assert war.invasion is not None
    assert invasion.bombard_targets(war, registry) == [_PL1, _PL2]


@ruling("R_planetary_shield/notes/3")
def test_magen_defense_grid_omega_still_fires_against_a_war_sun(
    registry: StaticDataRegistry,
) -> None:
    from tests.test_technologies_combat import _start_magen, _victim_assigns, _with_tech

    state = battle_state(
        space={"p1": {"warsun": 1}},
        planet={"p1": {"infantry": 2}, "p2": {"infantry": 2, "pds": 1}},
    )
    state.tactical_step = TacticalStep.INVASION
    state.players["p1"].faction = "muaat"
    state.players["p1"].technologies = ["pws2"]
    _with_tech(state, "p2", "md")
    after = _victim_assigns(
        _start_magen(state, registry, "infantry"), registry, destroy={"infantry": 1}
    )
    assert after.systems["000"].planet_units["pl"]["p1"] == {"infantry": 1}


@ruling("R_planetary_shield/notes/4")
def test_all_bombarding_units_reach_a_planet_stripped_by_a_war_sun(
    registry: StaticDataRegistry,
) -> None:
    state = inv_state(
        {"p1": {"dreadnought": 1, "warsun": 1}},
        {_PL1: {"p2": {"infantry": 2, "pds": 1}}},
        {_PL1: "p2"},
    )
    state.players["p1"].technologies = ["ws"]
    state = invasion.begin_invasion(state, battle_grid(), registry)
    assert state.invasion is not None
    groups = {g.base_type: g.count for g in invasion.bombard_groups(state, registry)}
    assert groups == {"dreadnought": 1, "warsun": 1}


# ==================================================================================== Invasion


def _inv_begin(
    registry: StaticDataRegistry,
    space: dict[str, dict[str, int]],
    planets: dict[str, dict[str, dict[str, int]]],
    owners: dict[str, str] | None = None,
) -> GameState:
    state = inv_state(space, planets, owners or {_PL1: "p2"})
    return invasion.begin_invasion(state, battle_grid(), registry)


@ruling("R_invasion/rules-reference/1")
def test_invasion_starts_with_bombardment(registry: StaticDataRegistry) -> None:
    state = _inv_begin(
        registry, {"p1": {"dreadnought": 1, "infantry": 1}}, {_PL1: {"p2": {"infantry": 2}}}
    )
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.BOMBARDMENT
    assert [g.base_type for g in invasion.bombard_groups(state, registry)] == ["dreadnought"]


@ruling("R_invasion/rules-reference/2", "R_invasion/rules-reference/2.1")
def test_commit_ground_forces_places_them_on_the_planet(
    registry: StaticDataRegistry,
) -> None:
    state = _inv_begin(registry, {"p1": {"carrier": 1, "infantry": 2, "mech": 1}}, {})
    committed = invasion.commit_ground_forces(
        state, registry, {_PL1: {"infantry": 2}, _PL2: {"mech": 1}}
    )
    system = committed.systems["000"]
    assert system.space_units["p1"] == {"carrier": 1}
    assert system.planet_units[_PL1]["p1"] == {"infantry": 2}
    assert system.planet_units[_PL2]["p1"] == {"mech": 1}


@ruling("R_invasion/rules-reference/2.2")
def test_ground_forces_may_land_on_a_planet_with_another_players_units(
    registry: StaticDataRegistry,
) -> None:
    state = _inv_begin(registry, {"p1": {"infantry": 2}}, {_PL1: {"p2": {"infantry": 3}}})
    committed = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 2}})
    assert committed.systems["000"].planet_units[_PL1]["p1"] == {"infantry": 2}
    assert committed.systems["000"].planet_units[_PL1]["p2"] == {"infantry": 3}


@ruling("R_invasion/rules-reference/2.3")
def test_declining_the_commit_moves_on_to_the_production_step(
    registry: StaticDataRegistry,
) -> None:
    from src.core import tactical

    state = _inv_begin(registry, {"p1": {"infantry": 2}}, {})
    assert state.invasion is not None and state.invasion.phase is InvasionPhase.COMMIT
    after = invasion.advance(state, battle_grid(), registry)
    assert after.invasion is not None and after.invasion.phase is InvasionPhase.ESTABLISH
    moved = tactical.next_step(after)
    assert moved.tactical_step is TacticalStep.PRODUCTION


@ruling("R_invasion/rules-reference/2.4")
def test_a_coexisting_player_may_commit_and_end_the_coexistence(
    registry: StaticDataRegistry,
) -> None:
    from src.core import offers

    state = _three_players()  # p3 coexists on p2's planet by choice
    state.active_player_id = "p3"
    state.systems["000"].space_units["p3"] = {"infantry": 1}
    state = invasion.begin_invasion(state, battle_grid(), registry)
    assert state.invasion is not None and state.invasion.attacker == "p3"
    state = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 1}})
    assert state.pending_offers, "committing to a coexisting planet asks whether to fight"
    offer = state.pending_offers[0]
    assert offer.label == "Coexisting forces"
    ended = offers.accept(
        state, battle_grid(), registry, "p3", offer.id, {"choice": "fight"}
    )
    assert coexistence.peaceful(ended, "000", _PL1) == set()  # coexistence ended by choice
    fought = invasion.advance(ended, battle_grid(), registry)
    assert fought.invasion is not None
    assert fought.invasion.phase is InvasionPhase.GROUND_COMBAT
    assert invasion.combat_planets(fought, registry) == [_PL1]


@ruling("R_invasion/rules-reference/3.1")
def test_the_attacker_chooses_the_order_of_space_cannon_defence(
    registry: StaticDataRegistry,
) -> None:
    state = _inv_begin(
        registry,
        {"p1": {"infantry": 4}},
        {
            _PL1: {"p2": {"infantry": 1, "pds": 1}},
            _PL2: {"p2": {"infantry": 1, "pds": 1}},
        },
        {_PL1: "p2", _PL2: "p2"},
    )
    state = invasion.commit_ground_forces(
        state, registry, {_PL1: {"infantry": 2}, _PL2: {"infantry": 2}}
    )
    state = invasion.advance(state, battle_grid(), registry)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.SPACE_CANNON_DEFENSE
    first, second = invasion_defense.defense_planets(state, registry)
    assert {first, second} == {_PL1, _PL2}
    with pytest.raises(ValueError, match="every planet"):
        invasion.advance(state, battle_grid(), registry)
    first_done = invasion.defense_pass(state, registry, second)  # the attacker picks the order
    with pytest.raises(ValueError, match="every planet"):
        invasion.advance(first_done, battle_grid(), registry)
    done = invasion.defense_pass(first_done, registry, first)
    assert invasion.advance(done, battle_grid(), registry).invasion is not None


@ruling("R_invasion/rules-reference/4")
def test_landing_next_to_another_players_ground_forces_starts_ground_combat(
    registry: StaticDataRegistry,
) -> None:
    state = _inv_begin(registry, {"p1": {"infantry": 2}}, {_PL1: {"p2": {"infantry": 1}}})
    state = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 2}})
    state = invasion.advance(state, battle_grid(), registry)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.GROUND_COMBAT
    assert invasion.combat_planets(state, registry) == [_PL1]


@ruling("R_invasion/rules-reference/4.1")
def test_the_attacker_chooses_the_order_of_ground_combats(
    registry: StaticDataRegistry,
) -> None:
    from tests.test_invasion import _fight

    state = _inv_begin(
        registry,
        {"p1": {"infantry": 6}},
        {_PL1: {"p2": {"infantry": 1}}, _PL2: {"p2": {"infantry": 1}}},
        {_PL1: "p2", _PL2: "p2"},
    )
    state = invasion.commit_ground_forces(
        state, registry, {_PL1: {"infantry": 3}, _PL2: {"infantry": 3}}
    )
    state = invasion.advance(state, battle_grid(), registry)
    assert state.invasion is not None and state.invasion.phase is InvasionPhase.GROUND_COMBAT
    assert invasion.combat_planets(state, registry) == [_PL1, _PL2]
    with pytest.raises(ValueError, match="still to be fought"):
        invasion.advance(state, battle_grid(), registry)
    fought = _fight(state, battle_grid(), registry, _PL2)  # the attacker picks this one first
    assert invasion.combat_planets(fought, registry) == [_PL1]


@ruling(
    "R_invasion/rules-reference/5",
    "R_invasion/rules-reference/5.1",
    "R_invasion/rules-reference/5.2",
)
def test_establish_control_captures_the_planet_and_destroys_structures(
    registry: StaticDataRegistry,
) -> None:
    state = inv_state(
        {"p1": {"infantry": 2}},
        {_PL1: {"p2": {"spacedock": 1, "pds": 1}}},
        {_PL1: "p2"},
    )
    state.players["p2"].controlled_planets = [_PL1]
    state.players["p2"].exhausted_planets = [_PL1]
    state = invasion.begin_invasion(state, battle_grid(), registry)
    state = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 2}})
    state = invasion.advance(state, battle_grid(), registry)  # Space Cannon Defense (PDS)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.SPACE_CANNON_DEFENSE
    state = invasion.defense_pass(state, registry, _PL1)
    state = invasion.advance(state, battle_grid(), registry)  # Ground Combat + Establish Control
    system = state.systems["000"]
    assert system.planet_owners[_PL1] == "p1"  # control ...
    assert _PL1 in state.players["p1"].controlled_planets  # ... and the planet card ...
    assert _PL1 in state.players["p1"].exhausted_planets  # ... exhausted
    assert "p2" not in system.planet_units[_PL1]  # structures of the old owner destroyed
    assert state.invasion is not None
    assert state.invasion.results[0]["destroyedStructures"] == {"p2": {"spacedock": 1, "pds": 1}}


@ruling("R_invasion/rules-reference/5.3")
def test_a_player_does_not_gain_control_of_their_own_planet(
    registry: StaticDataRegistry,
) -> None:
    state = inv_state(
        {"p1": {"infantry": 1}}, {_PL1: {"p1": {"infantry": 1}}}, {_PL1: "p1"}
    )
    state.players["p1"].controlled_planets = [_PL1]
    state = invasion.begin_invasion(state, battle_grid(), registry)
    state = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 1}})
    state = invasion.advance(state, battle_grid(), registry)
    assert state.systems["000"].planet_owners[_PL1] == "p1"
    assert state.invasion is not None
    assert state.invasion.results[0]["outcome"] == "already_controlled"


@ruling("R_invasion/rules-reference/5.4")
def test_a_combat_that_kills_everyone_leaves_control_with_the_defender(
    registry: StaticDataRegistry,
) -> None:
    from tests.test_invasion import _fight

    state = inv_state(
        {"p1": {"infantry": 1}}, {_PL1: {"p2": {"infantry": 1}}}, {_PL1: "p2"}
    )
    state.players["p2"].controlled_planets = [_PL1]
    state = invasion.begin_invasion(state, battle_grid(), registry)
    state = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 1}})
    result = None
    for seed in range(1, 300):
        candidate = state.clone()
        candidate.rng_seed = seed
        run = invasion.advance(candidate, battle_grid(), registry)
        run = _fight(run, battle_grid(), registry, _PL1)
        run = invasion.advance(run, battle_grid(), registry)
        assert run.invasion is not None
        if run.invasion.results[0]["outcome"] == "retained":
            result = run
            break
    assert result is not None, "no seed produced a draw"
    assert result.systems["000"].planet_owners[_PL1] == "p2"


@ruling("R_invasion/notes/1")
def test_a_newly_gained_planet_is_explored(registry: StaticDataRegistry) -> None:
    grid = HexGrid()
    grid.place_system("000", "20", anomalies=set())  # tile 20 holds Vefutii (hazardous)
    grid.build_edges()
    state = inv_state({"p1": {"infantry": 2}}, {"vefutii": {"p1": {}}}, {})
    state.systems["000"].system_id = "20"
    del state.systems["000"].planet_units["vefutii"]
    state = invasion.begin_invasion(state, grid, registry)
    state = invasion.commit_ground_forces(state, registry, {"vefutii": {"infantry": 2}})
    state = invasion.advance(state, grid, registry)
    assert state.systems["000"].planet_owners["vefutii"] == "p1"
    # The unclaimed planet is explored (T-0906: revealed, or already self-resolved).
    assert state.exploration is not None or any(
        e["planet"] == "vefutii" for e in state.exploration_outcomes
    )
    if state.exploration is not None:
        assert state.exploration.current is not None
        assert state.exploration.current.planet == "vefutii"


@ruling("R_invasion/notes/3")
def test_the_custodians_token_blocks_landing_on_mecatol_rex(
    registry: StaticDataRegistry,
) -> None:
    from tests.test_custodians_invasion import _PLANET
    from tests.test_custodians_invasion import _begin as custodians_begin
    from tests.test_custodians_invasion import _state as custodians_state

    state = custodians_begin(custodians_state(), registry)
    with pytest.raises(ValueError, match="Custodians"):
        invasion.commit_ground_forces(state, registry, {_PLANET: {"infantry": 1}})
    assert not state.systems["000"].planet_units.get(_PLANET, {}).get("p1")


@ruling("R_invasion/notes/4")
def test_ground_forces_only_land_through_the_commit_step(
    registry: StaticDataRegistry,
) -> None:
    state = inv_state({"p1": {"carrier": 1, "infantry": 2}}, {}, {})
    assert state.systems["000"].planet_units == {}  # units in orbit stay in orbit
    started = invasion.begin_invasion(state, battle_grid(), registry)
    assert started.invasion is not None and started.invasion.phase is InvasionPhase.COMMIT
    assert started.systems["000"].planet_units == {}
    landed = invasion.commit_ground_forces(started, registry, {_PL1: {"infantry": 2}})
    assert landed.systems["000"].planet_units[_PL1]["p1"] == {"infantry": 2}


# ================================================================================== Blockaded


@ruling("R_blockaded/rules-reference/1")
def test_a_blockaded_dock_still_produces_ground_forces(
    registry: StaticDataRegistry,
) -> None:
    from src.core.production import ProductionOrder
    from tests.test_production import _grid as prod_grid

    state = _state_with_dock_on_jord(trade_goods=10)
    state.systems["000"].space_units["p2"] = {"destroyer": 1}
    with pytest.raises(ValueError, match="blockade"):
        production.validate_production(
            state, prod_grid(), registry, "p1", [ProductionOrder("destroyer", 1)]
        )
    production.validate_production(
        state, prod_grid(), registry, "p1", [ProductionOrder("infantry", 1)]
    )


@ruling("R_blockaded/rules-reference/1.1")
def test_coexisting_units_are_always_blockaded(registry: StaticDataRegistry) -> None:
    from src.core.production import ProductionOrder
    from tests.test_production import _grid as prod_grid

    state = _state_with_dock_on_jord(trade_goods=10)
    state.players["p2"] = PlayerState(player_id="p2", color="blue")
    state.seating_order = ["p1", "p2"]
    state.systems["000"].planet_owners["jord"] = "p2"
    state.systems["000"].planet_units["jord"]["p2"] = {"infantry": 1, "pds": 1}
    assert coexistence.is_coexisting(state, "000", "jord", "p1")
    with pytest.raises(ValueError):
        production.validate_production(
            state, prod_grid(), registry, "p1", [ProductionOrder("destroyer", 1)]
        )
    production.validate_production(
        state, prod_grid(), registry, "p1", [ProductionOrder("infantry", 1)]
    )


@ruling("R_blockaded/notes/2")
def test_fighters_alone_blockade_a_space_dock() -> None:
    from src.core import floating_structures

    state = inv_state(
        {"p2": {"fighter": 2}},
        {_PL1: {"p1": {"spacedock": 1}}},
        {_PL1: "p1"},
    )
    # The dock owner has no ships left and the opponent still has fighters: blockaded now,
    # before the excess fighters are removed for capacity.
    assert floating_structures.is_blockaded(state, "p1", "000")
    state.systems["000"].space_units["p1"] = {"cruiser": 1}
    assert not floating_structures.is_blockaded(state, "p1", "000")


# ====================================================================================== Mechs


@ruling("R_mechs/rules-reference/1")
def test_mechs_are_ground_forces(registry: StaticDataRegistry) -> None:
    assert GROUND_FORCES == {"infantry", "mech"}
    state = _inv_begin(
        registry, {"p1": {"carrier": 1, "mech": 1}}, {_PL1: {"p2": {"infantry": 2}}}
    )
    committed = invasion.commit_ground_forces(state, registry, {_PL1: {"mech": 1}})
    assert committed.systems["000"].planet_units[_PL1]["p1"] == {"mech": 1}
    started = battle.start_combat(
        invasion.advance(committed, battle_grid(), registry), battle_grid(), registry, _PL1
    )
    assert started.active_combat is not None and started.active_combat.kind == "ground"
    units = battle.side_units(started, battle_grid(), registry, "p1")
    assert {u.base_type for u in units} == {"mech"}


@ruling("R_mechs/rules-reference/2")
def test_a_player_can_produce_a_mech_for_its_card_cost(
    registry: StaticDataRegistry,
) -> None:
    from src.core.production import ProductionOrder
    from tests.test_production import _grid as prod_grid

    mech = resolve_unit_variant(registry, "sol", [], "mech")
    assert mech is not None and mech.cost == 2
    state = _state_with_dock_on_jord(trade_goods=10)
    production.validate_production(
        state, prod_grid(), registry, "p1", [ProductionOrder("mech", 1)]
    )
    left = production.reinforcements_left(state, "p1", "mech")
    assert left is not None and left > 0


@ruling("R_mechs/rules-reference/3")
def test_a_mech_can_be_deployed_from_reinforcements(registry: StaticDataRegistry) -> None:
    state = _inv_begin(registry, {"p1": {"infantry": 1}}, {})
    assert state.invasion is not None and state.invasion.phase is InvasionPhase.COMMIT
    before = production.reinforcements_left(state, "p1", "mech")
    assert before is not None
    invasion.apply_deploy_commit(state, registry, _PL1, "mech")
    assert state.systems["000"].planet_units[_PL1]["p1"] == {"mech": 1}
    assert production.reinforcements_left(state, "p1", "mech") == before - 1


@ruling("R_mechs/rules-reference/4")
def test_mechs_are_not_technologies(registry: StaticDataRegistry) -> None:
    mech = resolve_unit_variant(registry, "sol", [], "mech")
    assert mech is not None
    assert mech.required_tech_id is None  # available without any technology
    assert "mech" not in registry.technologies
    upgrade_targets = {
        technology.upgraded_base_type(tech)
        for tech in registry.technologies.values()
        if "UNITUPGRADE" in tech.types
    }
    assert "mech" not in upgrade_targets


@ruling("R_mechs/notes/1")
def test_ground_force_effects_include_mechs_infantry_effects_do_not(
    registry: StaticDataRegistry,
) -> None:
    # Bombardment targets ground forces, so a mech alone defends the planet.
    state = _inv_begin(registry, {"p1": {"dreadnought": 1}}, {_PL1: {"p2": {"mech": 1}}})
    assert invasion.bombard_targets(state, registry) == [_PL1]
    # An effect that says "infantry" (Omar's tech skip) does not see mechs.
    plain = inv_state({}, {_PL1: {"p1": {"mech": 1}}}, {_PL1: "p1"})
    assert technology.infantry_locations(plain, "p1") == []
    plain.systems["000"].space_units["p1"] = {"infantry": 1}
    assert technology.infantry_locations(plain, "p1") == [("000", "space")]


# ================================================================================= Neutral units


@ruling("R_neutral_units/notes/1")
def test_the_fracture_places_neutral_units(registry: StaticDataRegistry) -> None:
    setup = fracture.neutral_setup(registry)
    assert setup, "The Fracture setup must place neutral units"
    assert set(setup) <= set(fracture.FRACTURE_TILE_IDS)
    placed = {unit for zones in setup.values() for units in zones.values() for unit in units}
    assert "infantry" in placed


@ruling("R_neutral_units/notes/2")
def test_neutral_ships_are_fought_in_space(registry: StaticDataRegistry) -> None:
    state = battle_state({"p1": {"cruiser": 1}, "neutral": {"destroyer": 1}})
    started = battle.start_combat(state, battle_grid(), registry)
    combat = started.active_combat
    assert combat is not None
    assert (combat.kind, combat.attacker, combat.defender) == ("space", "p1", "neutral")


@ruling("R_neutral_units/notes/3")
def test_neutral_ground_forces_are_fought_on_a_planet(
    registry: StaticDataRegistry,
) -> None:
    state = battle_state(planet={"p1": {"infantry": 2}, "neutral": {"infantry": 1}})
    state.tactical_step = TacticalStep.INVASION
    started = battle.start_combat(state, battle_grid(), registry, "pl")
    combat = started.active_combat
    assert combat is not None
    assert (combat.kind, combat.defender) == ("ground", "neutral")


@ruling("R_neutral_units/notes/5")
def test_neutral_units_use_their_abilities(registry: StaticDataRegistry) -> None:
    state = battle_state({"neutral": {"dreadnought": 1}})
    units = battle.combat_units(
        state, battle_grid(), registry, kind="space", position="000",
        planet=None, player_id="neutral",
    )
    assert [(u.base_type, u.sustain) for u in units] == [("dreadnought", True)]
    sustain, destroy, destroyed_damaged = battle.neutral_loss_choice(units, {"dreadnought": 4.0}, 1)
    assert sustain == {"dreadnought": 1}  # Sustain Damage is always used
    assert destroy == {} and destroyed_damaged == {}


@ruling("R_neutral_units/notes/6")
def test_neutral_units_are_not_a_player(registry: StaticDataRegistry) -> None:
    state = battle_state({"p1": {"cruiser": 1}, "neutral": {"destroyer": 1}})
    started = battle.start_combat(state, battle_grid(), registry)
    assert neutral.NEUTRAL_PLAYER_ID not in started.players
    assert neutral.NEUTRAL_PLAYER_ID not in started.seating_order
    faction, techs, _breakthrough, _flipped = neutral.variant_key(
        started, registry, neutral.NEUTRAL_PLAYER_ID
    )
    assert faction == neutral.NEUTRAL_FACTION_ID
    assert techs == neutral.neutral_technologies(registry)  # upgrades, not owned techs


@ruling("R_neutral_units/notes/7")
def test_neutral_hits_go_to_the_lowest_unit(registry: StaticDataRegistry) -> None:
    plain = battle_state({"neutral": {"destroyer": 1, "cruiser": 1}})
    plain_units = battle.combat_units(
        plain, battle_grid(), registry, kind="space", position="000",
        planet=None, player_id="neutral",
    )
    # No SUSTAIN DAMAGE: the unit lowest on the reference card (cheapest) takes the hit.
    sustain, destroy, destroyed_damaged = battle.neutral_loss_choice(
        plain_units, {"destroyer": 1.0, "cruiser": 2.0}, 1
    )
    assert destroy == {"destroyer": 1}
    assert sustain == {} and destroyed_damaged == {}

    # With SUSTAIN DAMAGE the first hit cancels (notes/9); the NEXT hit still takes the cheapest
    # unit, never the dreadnought.
    state = battle_state({"neutral": {"destroyer": 1, "dreadnought": 1}})
    units = battle.combat_units(
        state, battle_grid(), registry, kind="space", position="000",
        planet=None, player_id="neutral",
    )
    sustain, destroy, destroyed_damaged = battle.neutral_loss_choice(
        units, {"destroyer": 1.0, "dreadnought": 4.0}, 2
    )
    assert sustain == {"dreadnought": 1}
    assert destroy == {"destroyer": 1} and destroyed_damaged == {}


@ruling("R_neutral_units/notes/10")
def test_neutral_bombardment_losses_wait_for_the_speaker(
    registry: StaticDataRegistry,
) -> None:
    from src.core.invasion import BombardAssignment

    state = inv_state(
        {"p1": {"dreadnought": 2}},
        {_PL1: {"neutral": {"infantry": 3}}},
        {_PL1: "neutral"},
    )
    state.speaker_id = "p2"
    state = invasion.begin_invasion(state, battle_grid(), registry)
    rolled = None
    for seed in range(1, 600):
        candidate = state.clone()
        candidate.rng_seed = seed
        shot = invasion.bombard(
            candidate, battle_grid(), registry, [BombardAssignment("dreadnought", _PL1, 2)]
        )
        assert shot.invasion is not None
        if shot.invasion.log[-1]["hits"] > 0:
            rolled = shot
            break
    assert rolled is not None, "no seed produced bombardment hits"
    assert rolled.invasion is not None
    # Nobody decides for the neutral units: the hits wait for the speaker (notes/10.1).
    assert rolled.invasion.bombard_pending
    left = rolled.systems["000"].planet_units.get(_PL1, {}).get("neutral", {}).get("infantry", 0)
    assert left == 3
    required = invasion.required_bombard_hits(rolled, battle_grid(), registry, _PL1)
    after = invasion.assign_bombard_hits(
        rolled, battle_grid(), registry, _PL1, "neutral",
        sustain={}, destroy={"infantry": required}, destroy_damaged={}, decider="p2",
    )
    assert after.invasion is not None and not after.invasion.bombard_pending
    left = after.systems["000"].planet_units.get(_PL1, {}).get("neutral", {}).get("infantry", 0)
    assert left == 3 - required


@ruling("R_space_cannon/notes/2")
def test_killing_all_ships_with_space_cannon_starts_no_combat(
    registry: StaticDataRegistry,
) -> None:
    state = sc_state(
        pds={"p1": 6}, ships={"p1": {"destroyer": 1}, "p2": {"destroyer": 1}}
    )
    fired = _sc_hit(space_cannon.open_offense(state, sc_grid(), registry), registry, "p1")
    pending = space_cannon.pending_hits(fired)
    assert pending is not None
    assert space_cannon.pending_hits(fired).target == "p2"  # type: ignore[union-attr]
    after = space_cannon.assign_hits(fired, "p2", {"destroyer": 1})
    assert not after.systems["000"].space_units.get("p2")
    assert after.active_combat is None  # the step happens before combat, no combat was fought
    after.tactical_step = TacticalStep.SPACE_COMBAT
    with pytest.raises(ValueError, match="no combat"):
        battle.start_combat(after, sc_grid(), registry)


@ruling("R_blockaded/notes/3")
def test_a_ship_passing_through_does_not_blockade_the_system(
    registry: StaticDataRegistry,
) -> None:
    from src.core import floating_structures, movement

    grid = HexGrid()
    for pos, sid in [("000", "18"), ("101", "20"), ("201", "21")]:
        grid.place_system(pos, sid, anomalies=set())
    grid.build_edges()
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.MOVEMENT,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue", faction="saar"),
        },
        systems={
            "201": SystemState(
                position="201", system_id="21", space_units={"p1": {"cruiser": 1}}
            ),
            "101": SystemState(
                position="101", system_id="20", space_units={"p2": {"spacedock": 1}}
            ),
        },
    )
    # A ship STAYING there would blockade (and destroy) the floating dock ...
    probe = state.clone()
    probe.systems["101"].space_units["p1"] = {"cruiser": 1}
    assert floating_structures.destroy_blockaded(probe, "101") == {"p2": {"spacedock": 1}}
    # ... but flying through leaves it alone.
    moved = movement.move_fleet(
        state, grid, registry, "201", {"cruiser": 1}, {}, "p1", route=["201", "101", "000"]
    )
    assert moved.systems["101"].space_units["p2"] == {"spacedock": 1}
    assert moved.systems["000"].space_units["p1"] == {"cruiser": 1}

