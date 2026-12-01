"""Combat - rulings of ``docs/rules_tirules/R_space_combat.md``, ``R_combat.md``,
``R_attacker.md``, ``R_defender.md``, ``R_destroyed.md``, ``R_sustain_damage.md``,
``R_rerolls.md``, ``R_modifiers.md``, ``R_opponent.md``, ``R_ground_combat.md``,
``R_ground_forces.md`` and ``R_infantry_tokens.md`` point by point.

Every test marks the ``@ruling(...)`` ids it checks (guard ``tests/test_ruling_coverage.py``);
rulings that cannot be a test carry a status in ``tests/rulings_status.json``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from src.core import (
    active_effects,
    battle,
    battle_rerolls,
    battle_stalemate,
    capacity,
    damage,
    dice,
    fleet_pool,
    invasion,
    objective_events,
    production,
    retreat,
    rules_hooks,
    space_cannon,
    tactical,
    unit_ops,
)
from src.core import combat as combat_help
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    CombatStep,
    GameState,
    InvasionPhase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.movement import CargoPickup
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, HookSource
from src.core.unit_ops import UnitCause
from tests.rulings import ruling
from tests.test_battle import _afb_assigned
from tests.test_battle import _grid as battle_grid
from tests.test_battle import _seek as battle_seek
from tests.test_battle import _state as battle_state
from tests.test_capacity import _grid as cap_grid
from tests.test_capacity import _state as cap_state
from tests.test_fleet_pool import _state as fp_state
from tests.test_invasion import _grid as inv_grid
from tests.test_invasion import _seek as inv_seek
from tests.test_invasion import _state as inv_state
from tests.test_retreat import _grid as ret_grid
from tests.test_retreat import _state as ret_state
from tests.test_space_cannon import _fire_until_hit
from tests.test_space_cannon import _open as sc_open
from tests.test_space_cannon import _state as sc_state

_TILE = "09"
_PL1 = "maaluuk"
_PL2 = "druaa"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


# --------------------------------------------------------------------------------- helpers

# A law in force: its hooks belong to EVERY player, so a spy can record a timing window.
LAW = HookSource(rules_hooks.SOURCE_AGENDA, "spy_law")


def _law(state: GameState) -> GameState:
    """Puts the spy law in force in ``state``."""
    state.decks.agenda_laws["spy_law"] = "for"
    return state


def _spies(log: list[tuple[str, str]]) -> None:
    """Registers law hooks on the combat windows that record every emission once."""
    moments = (
        (GameEvent.COMBAT, Moment.START),
        (GameEvent.COMBAT, Moment.END),
        (GameEvent.COMBAT_ROUND, Moment.START),
        (GameEvent.COMBAT_ROUND, Moment.END),
    )

    def hook(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
        if pid == sorted(state.players)[0]:
            log.append((str(ctx["event"]), str(ctx["moment"])))

    for event, moment in moments:
        rules_hooks.on_event(event, moment, LAW)(hook)


def _destruction_spies(log: list[str]) -> None:
    """Registers law hooks on UNIT_DESTROYED / UNIT_REMOVED that record each emission once."""

    def hook(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
        if pid == sorted(state.players)[0]:
            log.append(str(ctx["event"]))

    for event in (GameEvent.UNIT_DESTROYED, GameEvent.UNIT_REMOVED):
        rules_hooks.on_event(event, Moment.AFTER, LAW)(hook)



def _finish_fight(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Rolls and assigns until the combat is DONE (sustain first, then destroy the rest)."""
    for _ in range(80):
        combat = state.active_combat
        assert combat is not None
        if combat.step is CombatStep.DONE:
            return state
        if combat.step is CombatStep.AFB:
            state = battle.resolve_afb(state, grid, registry)
            continue
        if combat.step is CombatStep.ROLL:
            state = battle.roll_round(state, grid, registry)
            continue
        if combat.step is CombatStep.ANNOUNCE:
            window = state.pending_window
            assert window is not None and window.current_responder is not None
            state = battle.announce_retreat(state, grid, window.current_responder, announce=False)
            continue
        if combat.step is CombatStep.RETREAT:
            raise AssertionError("nobody announced a retreat in this scenario")
        window = state.pending_window
        assert window is not None and window.current_responder is not None
        pid = window.current_responder
        units = battle.side_units(state, grid, registry, pid)
        need = battle.required_hits(state, grid, registry, pid)
        sustain: dict[str, int] = {}
        destroy: dict[str, int] = {}
        destroyed_damaged: dict[str, int] = {}
        left = need
        for unit in units:
            take = min(unit.sustainable, left)
            if take:
                sustain[unit.base_type] = take
                left -= take
        for unit in units:
            take = min(unit.count - unit.damaged - sustain.get(unit.base_type, 0), left)
            if take > 0:
                destroy[unit.base_type] = take
                left -= take
        for unit in units:
            take = min(unit.damaged + sustain.get(unit.base_type, 0), left)
            if take > 0:
                destroyed_damaged[unit.base_type] = take
                left -= take
        state = battle.assign_combat_hits(
            state,
            grid,
            registry,
            pid,
            sustain=sustain,
            destroy=destroy,
            destroy_damaged=destroyed_damaged,
        )
    raise AssertionError("the combat did not finish")


def _rolled(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    ok: Any,
) -> GameState:
    """Finds a seed whose first combat round produces the expected situation."""
    for seed in range(1, 400):
        candidate = _law(state.clone())
        candidate.rng_seed = seed
        started = battle.start_combat(candidate, grid, registry)
        if started.pending_window is not None:
            raise AssertionError("this scenario should not open a retreat window")
        rolled = battle.roll_round(started, grid, registry)
        if ok(rolled):
            return rolled
    raise AssertionError("no seed produced the expected outcome")



def _pending(state: GameState, player_id: str) -> int:
    assert state.active_combat is not None
    return int(state.active_combat.pending_hits.get(player_id, 0))


# ================================================================ R_space_combat

@ruling("R_space_combat/rules-reference/1")
def test_space_combat_is_skipped_when_the_active_player_is_alone() -> None:
    alone = battle_state({"p1": {"cruiser": 1}}, step=TacticalStep.SPACE_COMBAT)
    assert not battle.space_combat_required(alone)
    assert tactical.next_step(alone).tactical_step is TacticalStep.INVASION
    two = battle_state({"p1": {"cruiser": 1}, "p2": {"carrier": 1}})
    assert battle.space_combat_required(two)


@ruling(
    "R_space_combat/rules-reference/2.1",
    "R_space_combat/rules-reference/2.2",
    "R_space_combat/rules-reference/9.1",
    "R_ground_combat/rules-reference/4.1",
    "R_ground_combat/rules-reference/4.2",
)
def test_first_and_last_round_windows_share_the_timing(registry: StaticDataRegistry) -> None:
    """A one-round combat: start-of-combat and start-of-round (and the two end windows) fire
    back to back with no player action in between."""
    log: list[tuple[str, str]] = []
    with rules_hooks.temporary_hooks():
        _spies(log)
        grid = battle_grid()
        state = _law(battle_state({"p1": {"cruiser": 8}, "p2": {"carrier": 1}}))
        started = battle.start_combat(state, grid, registry)
        assert started.active_combat is not None and started.active_combat.round == 1
        assert started.active_combat.log == []  # both windows resolve before any dice
        done = _finish_fight(started, grid, registry)
        assert done.active_combat is not None and done.active_combat.round == 1
    assert log == [
        ("combat", "start"),
        ("combat.round", "start"),
        ("combat.round", "end"),
        ("combat", "end"),
    ]


@ruling("R_space_combat/rules-reference/3")
def test_afb_opens_the_first_round_of_space_combat(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    started = battle.start_combat(
        battle_state({"p1": {"destroyer": 1}, "p2": {"cruiser": 1}}), grid, registry
    )
    assert started.active_combat is not None
    assert started.active_combat.step is CombatStep.AFB
    assert started.active_combat.round == 1


@ruling("R_space_combat/rules-reference/3.1")
def test_afb_can_end_the_combat_immediately(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    started = battle.start_combat(
        battle_state({"p1": {"destroyer": 2}, "p2": {"fighter": 1}}), grid, registry
    )
    done = battle_seek(
        started,
        lambda s: _afb_assigned(s, registry),
        lambda s: s.active_combat is not None and s.active_combat.step is CombatStep.DONE,
    )
    combat = done.active_combat
    assert combat is not None and combat.winner == "p1"
    assert done.systems["000"].space_units.get("p2") is None


@ruling("R_space_combat/rules-reference/3.2")
def test_afb_is_resolved_only_in_the_first_round(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = _law(battle_state({"p1": {"destroyer": 1}, "p2": {"cruiser": 1}}))
    started = battle.start_combat(state, grid, registry)
    after = battle.resolve_afb(started, grid, registry)
    combat = after.active_combat
    assert combat is not None and combat.step is not CombatStep.AFB
    assert combat.round == 1  # AFB does not advance the round number
    with pytest.raises(ValueError, match="not the current combat step"):
        battle.resolve_afb(after, grid, registry)


@ruling("R_space_combat/rules-reference/3.3")
def test_afb_step_happens_even_without_fighters(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    started = battle.start_combat(
        battle_state({"p1": {"destroyer": 1}, "p2": {"cruiser": 1}}), grid, registry
    )
    assert started.active_combat is not None
    assert started.active_combat.step is CombatStep.AFB
    after = battle.resolve_afb(started, grid, registry)
    assert after.active_combat is not None
    assert after.active_combat.log[-1]["phase"] == "AFB"
    assert after.active_combat.log[-1]["hits"] == {"p1": 0, "p2": 0}
    assert after.systems["000"].space_units["p1"] == {"destroyer": 1}


@ruling("R_space_combat/rules-reference/4", "R_space_combat/rules-reference/4.1")
def test_announced_retreat_waits_for_the_retreat_step(registry: StaticDataRegistry) -> None:
    grid = ret_grid()
    state = ret_state(
        {"p1": {"cruiser": 1}, "p2": {"carrier": 1}},
        presence={"101": {"p2": {"fighter": 1}}},
    )
    started = battle.start_combat(state, grid, registry)
    window = started.pending_window
    assert window is not None and window.window_type is WindowType.COMBAT_RETREAT
    assert window.queue == ["p2"]  # only the player with an eligible system
    announced = battle.announce_retreat(started, grid, "p2", announce=True)
    combat = announced.active_combat
    assert combat is not None and combat.step is CombatStep.ROLL
    assert combat.retreating == ["p2"]
    assert announced.systems["000"].space_units["p2"] == {"carrier": 1}  # not moved yet


@ruling("R_space_combat/rules-reference/4.2")
def test_defender_retreat_blocks_the_attacker_announcement(
    registry: StaticDataRegistry,
) -> None:
    grid = ret_grid()
    state = ret_state(
        {"p1": {"cruiser": 1}, "p2": {"carrier": 1}},
        presence={"101": {"p1": {"fighter": 1}}, "103": {"p2": {"fighter": 1}}},
    )
    state.players["p2"].technologies = ["amd"]
    started = battle.start_combat(state, grid, registry)
    window = started.pending_window
    assert window is not None and window.queue == ["p2", "p1"]
    announced = battle.announce_retreat(started, grid, "p2", announce=True)
    assert announced.pending_window is None  # the window closed with the defender
    with pytest.raises(ValueError, match="not being announced"):
        battle.announce_retreat(announced, grid, "p1", announce=True)


@ruling("R_space_combat/rules-reference/4.3")
def test_retreat_announcement_needs_an_eligible_system(registry: StaticDataRegistry) -> None:
    grid = ret_grid()
    nowhere = ret_state({"p1": {"cruiser": 1}, "p2": {"carrier": 1}})
    assert retreat.retreat_destinations(nowhere, grid, "000", "p2") == []
    skipped = battle.start_combat(nowhere, grid, registry)
    assert skipped.active_combat is not None
    assert skipped.active_combat.step is CombatStep.ROLL  # Announce Retreats skipped
    assert skipped.pending_window is None
    with pytest.raises(ValueError, match="not being announced"):
        battle.announce_retreat(skipped, grid, "p2", announce=True)


@ruling(
    "R_space_combat/rules-reference/5",
    "R_space_combat/rules-reference/5.2",
    "R_space_combat/rules-reference/5.4",
    "R_space_combat/rules-reference/5.6",
    "R_combat/rules-reference/1",
    "R_destroyed/rules-reference/1",
)
def test_combat_rolls_one_die_per_ship_group_and_hits_on_the_value(
    registry: StaticDataRegistry,
) -> None:
    grid = battle_grid()
    rolled = _rolled(
        battle_state({"p1": {"dreadnought": 2, "cruiser": 3}, "p2": {"carrier": 1}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and _pending(s, "p2") > 0,
    )
    combat = rolled.active_combat
    assert combat is not None
    entries = {e["baseType"]: e for e in combat.log[-1]["rolls"]["p1"]}
    assert set(entries) == {"dreadnought", "cruiser"}  # separate dice per value (5.2)
    for base_type, count in (("dreadnought", 2), ("cruiser", 3)):
        unit = registry.units[entries[base_type]["baseType"]]
        per_unit = unit.combat_die_count or 1
        entry = entries[base_type]
        assert len(entry["dice"]) == count * per_unit
        assert entry["hitsOn"] == unit.combat_hits_on
        assert entry["hits"] == sum(1 for d in entry["dice"] if d >= entry["hitsOn"])
    # The attacker rolls before the defender (5.6).
    assert list(combat.log[-1]["rolls"]) == ["p1", "p2"]
    hits = sum(e["hits"] for e in entries.values())
    assert combat.pending_hits["p2"] == hits
    # Hits are counted now and destroy units only in Assign Hits (5.4, R_destroyed/1).
    assert battle.required_hits(rolled, grid, registry, "p2") == min(hits, 1)
    before = rolled.systems["000"].space_units["p2"]["carrier"]
    with pytest.raises(ValueError, match="exactly"):
        battle.assign_combat_hits(
            rolled, grid, registry, "p2", sustain={}, destroy={}, destroy_damaged={}
        )
    assert rolled.systems["000"].space_units["p2"]["carrier"] == before


@ruling("R_space_combat/rules-reference/5.1", "R_combat/rules-reference/2")
def test_burst_icons_give_one_die_per_icon(registry: StaticDataRegistry) -> None:
    warsun = combat_help.resolve_unit_variant(registry, None, ["ws"], "warsun")
    assert warsun is not None and warsun.combat_die_count and warsun.combat_die_count > 1
    state = battle_state({"p1": {"warsun": 1}, "p2": {"carrier": 1}})
    state.players["p1"].technologies = ["ws"]
    units = battle.combat_units(
        state, battle_grid(), registry, kind="space", position="000", planet=None,
        player_id="p1",
    )
    assert units[0].dice_per_unit == warsun.combat_die_count  # one die per burst icon
    assert units[0].total_dice == warsun.combat_die_count


@ruling("R_space_combat/rules-reference/5.5", "R_rerolls/rules-reference/3")
def test_dice_changes_resolve_right_after_the_roll(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = _law(battle_state({"p1": {"cruiser": 4}, "p2": {"cruiser": 1}}))
    started = battle.start_combat(state, grid, registry)
    assert started.pending_window is None  # no retreat targets in this scenario
    with pytest.raises(ValueError, match="only after the roll"):
        battle_rerolls.boost_combat_dice(started.clone(), "p1", {(0, 0)}, "test")
    rolled = battle.roll_round(started, grid, registry)
    working = rolled.clone()
    assert working.active_combat is not None and working.active_combat.rolls["p1"]
    battle_rerolls.boost_combat_dice(working, "p1", {(0, 0)}, "test")
    assert working.active_combat.rolls["p1"][0]["boosted"] == {"test": [0]}
    window = working.pending_window
    assert window is not None and window.current_responder is not None
    while working.pending_window is not None:
        responder = working.pending_window.current_responder
        assert responder is not None
        need = battle.required_hits(working, grid, registry, responder)
        units = battle.side_units(working, grid, registry, responder)
        destroy: dict[str, int] = {}
        left = need
        for unit in units:
            take = min(unit.count, left)
            if take:
                destroy[unit.base_type] = take
                left -= take
        working = battle.assign_combat_hits(
            working, grid, registry, responder, sustain={}, destroy=destroy,
            destroy_damaged={},
        )
    with pytest.raises(ValueError, match="only after the roll|already"):
        battle_rerolls.boost_combat_dice(working, "p1", {(0, 0)}, "test")


@ruling(
    "R_space_combat/rules-reference/6",
    "R_space_combat/rules-reference/6.1",
    "R_sustain_damage/rules-reference/1",
)
def test_assign_hits_can_cancel_one_hit_with_sustain_damage(
    registry: StaticDataRegistry,
) -> None:
    grid = battle_grid()
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 8}, "p2": {"dreadnought": 1}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and _pending(s, "p2") == 1,
    )
    assert battle.required_hits(rolled, grid, registry, "p2") == 1  # 1 unit = 1 absorbable hit
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p2", sustain={"dreadnought": 1}, destroy={}, destroy_damaged={}
    )
    assert after.systems["000"].space_units["p2"] == {"dreadnought": 1}
    assert damage.damaged_count(after.systems["000"], "space", "p2", "dreadnought") == 1
    assert after.active_combat is not None
    assert after.active_combat.log[-1]["sustained"] == {"p2": {"dreadnought": 1}}


@ruling("R_space_combat/rules-reference/6.2")
def test_destroyed_ships_return_to_reinforcements(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = _law(battle_state({"p1": {"dreadnought": 2}, "p2": {"carrier": 1}}))
    assert production.reinforcements_left(state, "p2", "carrier") is not None
    left = production.reinforcements_left(state, "p2", "carrier")
    started = battle.start_combat(state, grid, registry)
    done = _finish_fight(started, grid, registry)
    assert done.systems["000"].space_units.get("p2") is None
    assert production.reinforcements_left(done, "p2", "carrier") == (left or 0) + 1


@ruling(
    "R_space_combat/rules-reference/7",
    "R_space_combat/rules-reference/7.2",
    "R_space_combat/rules-reference/7.3",
)
def test_retreat_moves_ships_and_removes_immobile_cargo(
    registry: StaticDataRegistry,
) -> None:
    grid = ret_grid()
    state = ret_state(
        {"p1": {"cruiser": 2}, "p2": {"cruiser": 1, "fighter": 2}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    started = battle.start_combat(state, grid, registry)
    assert started.active_combat is not None
    asserting = started
    while asserting.pending_window is not None:
        responder = asserting.pending_window.current_responder
        assert responder is not None
        asserting = battle.announce_retreat(
            asserting, grid, responder, announce=responder == "p2"
        )
    for seed in range(1, 400):
        candidate = asserting.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        if rolled.pending_window is None:
            break
    else:
        raise AssertionError("no seed without hits")
    assert rolled.active_combat is not None
    assert rolled.active_combat.step is CombatStep.RETREAT
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101")
    # Cruiser has a move value; the fighters cannot move and are removed (7.2).
    assert done.systems["101"].space_units["p2"]["cruiser"] == 1
    assert "fighter" not in done.systems["101"].space_units.get("p2", {})
    assert "fighter" not in done.systems["000"].space_units.get("p2", {})
    # 7.3: only systems with own units/planet and no enemy ships are offered as targets.
    assert retreat.retreat_destinations(state, grid, "000", "p2") == ["101"]


@ruling("R_space_combat/rules-reference/7.4")
def test_retreat_places_one_command_token(registry: StaticDataRegistry) -> None:
    grid = ret_grid()
    state = _law(ret_state(
        {"p1": {"cruiser": 2}, "p2": {"cruiser": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    ))
    started = battle.start_combat(state, grid, registry)
    window = started.pending_window
    assert window is not None and window.current_responder is not None
    announced = battle.announce_retreat(
        started, grid, window.current_responder, announce=True
    )
    for seed in range(1, 400):
        candidate = announced.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        if rolled.pending_window is None:
            break
    else:
        raise AssertionError("no seed without hits")
    reinf = rolled.players["p2"].cc_reinf
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101")
    assert done.systems["101"].command_tokens == ["p2"]
    assert done.players["p2"].cc_reinf == reinf - 1
    assert done.active_combat is not None and done.active_combat.log[-1]["retreat"][
        "tokenPlaced"
    ] is True
    # A token already in the destination is not duplicated.
    with_token = rolled.clone()
    with_token.systems["101"].command_tokens = ["p2"]
    reinf_again = with_token.players["p2"].cc_reinf
    twice = battle.retreat_from_combat(with_token, grid, registry, "p2", "101")
    assert twice.systems["101"].command_tokens == ["p2"]
    assert twice.players["p2"].cc_reinf == reinf_again


@ruling("R_space_combat/rules-reference/8")
def test_a_new_round_starts_with_announce_retreats(registry: StaticDataRegistry) -> None:
    grid = ret_grid()
    state = _law(ret_state(
        {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
        presence={"101": {"p2": {"fighter": 1}}},
    ))
    started = battle.start_combat(state, grid, registry)
    window = started.pending_window
    assert window is not None and window.current_responder is not None
    advanced = battle.announce_retreat(
        started, grid, window.current_responder, announce=False
    )
    for seed in range(1, 400):
        candidate = advanced.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        combat = rolled.active_combat
        assert combat is not None
        if combat.step is CombatStep.ANNOUNCE:  # nobody produced a hit: the round just ended
            break
    else:
        raise AssertionError("no seed without hits")
    assert combat.round == 2
    assert rolled.pending_window is not None
    assert rolled.pending_window.window_type is WindowType.COMBAT_RETREAT


@ruling("R_space_combat/rules-reference/9", "R_space_combat/rules-reference/10")
def test_combat_ends_with_a_winner_or_a_draw(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = _law(battle_state({"p1": {"dreadnought": 2}, "p2": {"fighter": 1}}))
    done = _finish_fight(battle.start_combat(state, grid, registry), grid, registry)
    combat = done.active_combat
    assert combat is not None
    assert (combat.winner, combat.outcome) == ("p1", "winner")
    draw_state = battle_state({"p1": {"cruiser": 2}, "p2": {"cruiser": 2}})
    for seed in range(1, 400):
        candidate = draw_state.clone()
        candidate.rng_seed = seed
        started = battle.start_combat(candidate, grid, registry)
        rolled = battle.roll_round(started, grid, registry)
        if _pending(rolled, "p1") >= 2 and _pending(rolled, "p2") >= 2:
            break
    else:
        raise AssertionError("no seed with hits on both sides")
    fighter_state = rolled
    while fighter_state.pending_window is not None:
        responder = fighter_state.pending_window.current_responder
        assert responder is not None
        need = battle.required_hits(fighter_state, grid, registry, responder)
        units = {
            u.base_type: u
            for u in battle.side_units(fighter_state, grid, registry, responder)
        }
        destroy: dict[str, int] = {}
        left = need
        for base_type, unit in units.items():
            take = min(unit.count, left)
            if take:
                destroy[base_type] = take
                left -= take
        fighter_state = battle.assign_combat_hits(
            fighter_state, grid, registry, responder, sustain={}, destroy=destroy,
            destroy_damaged={},
        )
    combat = fighter_state.active_combat
    assert combat is not None and combat.step is CombatStep.DONE
    assert (combat.winner, combat.outcome) == (None, "draw")


@ruling("R_space_combat/rules-reference/10.1", "R_space_combat/notes/4")
def test_capacity_is_checked_after_the_winner_is_determined(
    registry: StaticDataRegistry,
) -> None:
    state = battle_state(
        {
            "p1": {"destroyer": 1, "carrier": 1, "fighter": 3, "infantry": 3},
            "p2": {"fighter": 1},
        },
        step=TacticalStep.SPACE_COMBAT,
    )
    started = battle.start_combat(state, battle_grid(), registry)
    # AFB of the destroyer wipes the last enemy fighter: the combat ends at once.
    done = battle_seek(
        started,
        lambda s: _afb_assigned(s, registry),
        lambda s: s.active_combat is not None and s.active_combat.step is CombatStep.DONE,
    )
    combat = done.active_combat
    assert combat is not None and combat.winner == "p1"
    # Winner first, excess removed second: the cargo still sits in the system.
    assert done.systems["000"].space_units["p1"]["fighter"] == 3
    assert done.pending_window is not None
    assert done.pending_window.window_type is WindowType.CAPACITY
    assert capacity.players_with_excess(done, registry, "000") == ["p1"]


@ruling("R_space_combat/notes/1")
def test_start_of_combat_abilities_resolve_before_the_afb_step(
    registry: StaticDataRegistry,
) -> None:
    log: list[tuple[str, str]] = []
    with rules_hooks.temporary_hooks():
        _spies(log)
        grid = battle_grid()
        started = battle.start_combat(
            _law(battle_state({"p1": {"destroyer": 1}, "p2": {"cruiser": 1}})), grid, registry
        )
        assert ("combat", "start") in log
        combat = started.active_combat
        assert combat is not None and combat.step is CombatStep.AFB
        assert combat.log == []  # no AFB dice before the start-of-combat window


@ruling(
    "R_space_combat/notes/2",
    "R_combat/notes/1",
    "R_ground_combat/notes/4",
    "R_opponent/rules-reference/1",
    "R_attacker/notes/1",
)
def test_only_the_two_sides_are_opponents(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    three = battle_state(
        {"p1": {"cruiser": 1}, "p2": {"carrier": 1}, "p3": {"cruiser": 1}},
        players=("p1", "p2", "p3"),
    )
    with pytest.raises(ValueError, match="More than two"):
        battle.start_combat(three, grid, registry)
    state = _law(battle_state({"p1": {"cruiser": 1}, "p2": {"carrier": 1}}))
    started = battle.start_combat(state, grid, registry)
    from src.core import battle_units

    assert started.active_combat is not None
    assert battle_units._opponent(started, "p1") == "p2"  # the attacker's opponent
    assert battle_units._opponent(started, "p2") == "p1"  # the defender's opponent
    three_players = started.clone()
    three_players.players["p3"] = PlayerState(player_id="p3", color="green")
    three_players.seating_order = ["p1", "p2", "p3"]
    assert battle_units._opponent(three_players, "p3") is None  # not a side, not an opponent


@ruling("R_space_combat/notes/3")
def test_excess_units_do_not_count_during_combat(registry: StaticDataRegistry) -> None:
    state = cap_state(
        {"p1": {"carrier": 1, "fighter": 5}, "p2": {"cruiser": 1}},
        step=TacticalStep.SPACE_COMBAT,
    )
    assert capacity.capacity_report(state, registry, "000", "p1").excess > 0
    started = battle.start_combat(state, cap_grid(), registry)
    assert started.active_combat is not None and started.active_combat.step is not CombatStep.DONE
    assert capacity.players_with_excess(started, registry, "000") == []
    ended = started.clone()
    assert ended.active_combat is not None
    ended.active_combat.step = CombatStep.DONE
    assert capacity.players_with_excess(ended, registry, "000") == ["p1"]


@ruling("R_space_combat/notes/4.1")
def test_a_combat_can_be_won_with_only_fighters_left(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = battle_state({"p1": {"fighter": 1}, "p2": {"carrier": 1}})
    winner: GameState | None = None
    for seed in range(1, 200):
        candidate = _law(state.clone())
        candidate.rng_seed = seed
        started = battle.start_combat(candidate, grid, registry)
        done = _finish_fight(started, grid, registry)
        combat = done.active_combat
        assert combat is not None
        if combat.winner == "p1":
            winner = done
            break
    assert winner is not None, "no seed let the lone fighter win"
    combat = winner.active_combat
    assert combat is not None and combat.outcome == "winner"
    assert combat.winner == "p1"  # the win was recorded before the capacity check
    # The fighter had no capacity left, so it is removed afterwards (41.6 / R_capacity).
    assert not winner.systems["000"].space_units.get("p1")


@ruling("R_space_combat/notes/5.1")
def test_announced_retreat_rolls_but_skips_round_end_abilities(
    registry: StaticDataRegistry,
) -> None:
    log: list[tuple[str, str]] = []
    with rules_hooks.temporary_hooks():
        _spies(log)
        grid = ret_grid()
        state = _law(ret_state(
            {"p1": {"cruiser": 1}, "p2": {"carrier": 1}},
            presence={"101": {"p2": {"fighter": 1}}},
        ))
        started = battle.start_combat(state, grid, registry)
        window = started.pending_window
        assert window is not None and window.current_responder is not None
        announced = battle.announce_retreat(
            started, grid, window.current_responder, announce=True
        )
        for seed in range(1, 400):
            candidate = announced.clone()
            candidate.rng_seed = seed
            rolled = battle.roll_round(candidate, grid, registry)
            if rolled.pending_window is None:
                break
        else:
            raise AssertionError("no seed without hits")
        combat = rolled.active_combat
        assert combat is not None and combat.step is CombatStep.RETREAT
        assert combat.log[-1]["rolls"]  # the retreating ships still rolled dice
        assert ("combat.round", "end") not in log  # round-end abilities wait for the retreat
        done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101")
        assert ("combat.round", "end") in log  # fired after the retreat
        assert ("combat", "end") in log
    assert done.active_combat is not None and done.active_combat.winner == "p1"


@ruling("R_space_combat/rules-reference/7.1")
def test_an_announced_retreat_is_cancelled_when_the_opponent_is_wiped_out(
    registry: StaticDataRegistry,
) -> None:
    grid = ret_grid()
    state = _law(ret_state(
        {"p1": {"fighter": 1}, "p2": {"dreadnought": 3}},
        presence={"101": {"p2": {"destroyer": 1}}},
    ))
    started = battle.start_combat(state, grid, registry)
    window = started.pending_window
    assert window is not None and window.current_responder == "p2"
    announced = battle.announce_retreat(started, grid, "p2", announce=True)
    for seed in range(1, 600):
        candidate = announced.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        if _pending(rolled, "p1") >= 1 and _pending(rolled, "p2") == 0:
            break
    else:
        raise AssertionError("no seed that wipes out the attacker")
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p1", sustain={}, destroy={"fighter": 1}, destroy_damaged={}
    )
    combat = after.active_combat
    assert combat is not None and combat.step is CombatStep.DONE
    assert combat.winner == "p2"
    assert combat.retreated == {}  # the retreat never happened
    assert after.systems["000"].space_units["p2"] == {"dreadnought": 3}


@ruling("R_space_combat/notes/5.2")
def test_stalemate_forces_the_attacker_to_retreat_or_die(
    registry: StaticDataRegistry,
) -> None:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("101", "20")
    grid.build_edges()
    no_way = battle_state({"p1": {"dreadnought": 2}, "p2": {"dreadnought": 2}})
    for pid in ("p1", "p2"):
        no_way.players[pid].technologies = ["nes", "da"]
    started = battle.start_combat(no_way, grid, registry)
    assert started.active_combat is not None
    sides = {
        pid: battle.side_units(started, grid, registry, pid) for pid in ("p1", "p2")
    }
    assert battle_stalemate.is_stalemate(started, sides)
    started.active_combat.step = CombatStep.ROLL
    ended = battle._finish_round(started, grid, registry)  # the attacker cannot retreat
    combat = ended.active_combat
    assert combat is not None and combat.step is CombatStep.DONE
    assert ended.systems["000"].space_units.get("p1") is None  # units destroyed
    assert combat.winner == "p2"


@ruling("R_space_combat/notes/5.3", "R_modifiers/notes/2")
def test_move_value_does_not_extend_a_retreat() -> None:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("101", "20")
    grid.place_system("202", "21")
    grid.build_edges()
    assert "202" not in grid.neighbors("000")  # two jumps away from the active system
    state = ret_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    state.systems["202"] = SystemState(position="202", system_id="21")
    state.systems["202"].space_units["p2"] = {"destroyer": 1}
    state.players["p2"].technologies = ["lwd"]  # +1 move value does not help (5.3)
    assert retreat.retreat_destinations(state, grid, "000", "p2") == []


@ruling("R_space_combat/notes/5.4")
def test_dark_energy_tap_allows_an_empty_retreat_target() -> None:
    grid = ret_grid()
    state = ret_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    assert retreat.retreat_destinations(state, grid, "000", "p2") == []
    state.players["p2"].technologies = ["det"]
    # The empty system and the empty nebula are allowed; asteroid/supernova are not.
    assert retreat.retreat_destinations(state, grid, "000", "p2") == ["101", "102"]


@ruling("R_space_combat/notes/5.5", "R_space_combat/notes/5.6")
def test_anomalies_on_the_retreat_path() -> None:
    grid = ret_grid()
    state = ret_state(
        {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
        presence={pos: {"p2": {"destroyer": 1}} for pos in ("102", "103", "104")},
    )
    # Nebula is fine; the asteroid field and the supernova are not (without the techs).
    assert retreat.retreat_destinations(state, grid, "000", "p2") == ["102"]
    state.players["p2"].technologies = ["amd"]  # Antimass Deflectors
    assert retreat.retreat_destinations(state, grid, "000", "p2") == ["102", "103"]


@ruling("R_space_combat/notes/5.8")
def test_nav_suite_does_not_ignore_an_anomaly_while_retreating() -> None:
    grid = ret_grid()
    state = ret_state(
        {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
        presence={"103": {"p2": {"destroyer": 1}}},
    )
    active_effects.add_effect(
        state, "action_cards:nav_suite", Duration.TACTICAL_ACTION, owner="p2"
    )
    assert retreat.retreat_destinations(state, grid, "000", "p2") == []


@ruling("R_space_combat/notes/5.9")
def test_a_command_token_in_the_active_system_does_not_block_the_retreat() -> None:
    grid = ret_grid()
    state = ret_state(
        {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    state.systems["000"].command_tokens = ["p1", "p2"]
    assert retreat.retreat_destinations(state, grid, "000", "p2") == ["101"]
    assert "p2" in state.systems["000"].command_tokens


@ruling("R_space_combat/notes/5.10")
def test_ground_forces_on_a_controlled_planet_are_optional_cargo(
    registry: StaticDataRegistry,
) -> None:
    grid = ret_grid()
    state = ret_state(
        {"p1": {"cruiser": 2}, "p2": {"carrier": 1}},
        planet={"p2": {"infantry": 2}},
        owners={"pl": "p2"},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    load = retreat.retreat_load(state, registry, "000", "p2")
    item = next(
        i for i in load.items if i.base_type == "infantry" and i.from_zone == "pl"
    )
    assert item.count == 2 and item.cost > 0
    started = battle.start_combat(state, grid, registry)
    while started.pending_window is not None:
        responder = started.pending_window.current_responder
        assert responder is not None
        started = battle.announce_retreat(
            started, grid, responder, announce=responder == "p2"
        )
    for seed in range(1, 400):
        candidate = started.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        if rolled.pending_window is None:
            break
    else:
        raise AssertionError("no seed without hits")
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101", cargo=[])
    # Taking none of them is legal: the ground forces stay on the planet (5.10).
    assert done.systems["000"].planet_units["pl"]["p2"] == {"infantry": 2}


@ruling("R_space_combat/notes/5.11")
def test_retreat_cannot_exceed_the_capacity_of_the_ships(
    registry: StaticDataRegistry,
) -> None:
    grid = ret_grid()
    carrier = registry.units["carrier"]
    assert carrier.capacity_value is not None
    fighters = int(carrier.capacity_value) + 1
    state = ret_state(
        {"p1": {"cruiser": 2}, "p2": {"carrier": 1, "fighter": fighters}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    started = battle.start_combat(state, grid, registry)
    while started.pending_window is not None:
        responder = started.pending_window.current_responder
        assert responder is not None
        started = battle.announce_retreat(
            started, grid, responder, announce=responder == "p2"
        )
    for seed in range(1, 400):
        candidate = started.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        if rolled.pending_window is None:
            break
    else:
        raise AssertionError("no seed without hits")
    with pytest.raises(ValueError, match="can carry"):
        battle.retreat_from_combat(
            rolled, grid, registry, "p2", "101",
            cargo=[CargoPickup("fighter", fighters)],
        )


@ruling("R_space_combat/notes/5.12")
def test_fighters_left_in_space_are_removed_even_with_a_space_dock(
    registry: StaticDataRegistry,
) -> None:
    grid = ret_grid()
    state = ret_state(
        {"p1": {"cruiser": 2}, "p2": {"cruiser": 1, "fighter": 2}},
        planet={"p2": {"spacedock": 1}},
        owners={"pl": "p2"},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    started = battle.start_combat(state, grid, registry)
    while started.pending_window is not None:
        responder = started.pending_window.current_responder
        assert responder is not None
        started = battle.announce_retreat(
            started, grid, responder, announce=responder == "p2"
        )
    for seed in range(1, 400):
        candidate = started.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        if rolled.pending_window is None:
            break
    else:
        raise AssertionError("no seed without hits")
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101")
    assert "fighter" not in done.systems["000"].space_units.get("p2", {})
    assert done.systems["000"].planet_units["pl"]["p2"] == {"spacedock": 1}  # dock stays


@ruling("R_space_combat/notes/5.13", "R_ground_forces/rules-reference/2")
def test_transported_ground_forces_stay_in_the_space_area(
    registry: StaticDataRegistry,
) -> None:
    grid = ret_grid()
    state = ret_state(
        {"p1": {"cruiser": 2}, "p2": {"carrier": 1, "infantry": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    started = battle.start_combat(state, grid, registry)
    while started.pending_window is not None:
        responder = started.pending_window.current_responder
        assert responder is not None
        started = battle.announce_retreat(
            started, grid, responder, announce=responder == "p2"
        )
    for seed in range(1, 400):
        candidate = started.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        if rolled.pending_window is None:
            break
    else:
        raise AssertionError("no seed without hits")
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101")
    assert done.systems["101"].space_units["p2"]["infantry"] == 1
    assert "pl" not in done.systems["101"].planet_units


@ruling(
    "R_space_combat/notes/6",
    "R_combat/notes/2",
    "R_ground_combat/notes/8",
)
def test_structures_alone_never_start_a_ground_combat(
    registry: StaticDataRegistry,
) -> None:
    state = battle_state(
        planet={"p1": {"infantry": 1}, "p2": {"pds": 1, "spacedock": 1}},
        step=TacticalStep.INVASION,
    )
    with pytest.raises(ValueError, match="no combat"):
        battle.start_combat(state, battle_grid(), registry, planet="pl")
    assert state.active_combat is None  # no combat = no winner
    assert combat_help.ground_combat_participants(
        registry, state, "000", "pl", battle_grid()
    ) == []


@ruling("R_space_combat/notes/7", "R_combat/notes/3", "R_ground_combat/notes/9")
def test_the_zero_side_of_the_d10_is_ten() -> None:
    assert dice.DIE_SIDES == 10
    assert dice.count_hits([10], 10) == 1  # a "0" (10) reaches a combat value of 10
    assert dice.count_hits([9], 10) == 0
    state = battle_state({"p1": {"cruiser": 1}})
    for seed in range(1, 30):
        state.rng_seed = seed
        rolled, results = dice.roll_dice(state, 5)
        assert all(1 <= r <= dice.DIE_SIDES for r in results)


# ================================================================ R_attacker / R_defender

@ruling("R_attacker/notes/2", "R_defender/notes/1")
def test_benediction_makes_the_moved_player_the_attacker(
    registry: StaticDataRegistry,
) -> None:
    grid = battle_grid()
    state = _law(battle_state({"p1": {"destroyer": 1}, "p2": {"cruiser": 1}}))
    # Benediction moved the p2 fleet into the p1 system: p2 attacks, p1 (already there) defends.
    started = battle.start_combat(
        state, grid, registry, position="000", attacker="p2", source="benediction"
    )
    combat = started.active_combat
    assert combat is not None
    assert (combat.attacker, combat.defender) == ("p2", "p1")
    assert combat.source == "benediction"
    assert started.active_system == "000"


# ================================================================ R_destroyed

@ruling("R_destroyed/rules-reference/2")
def test_a_unit_removed_by_an_effect_is_not_destroyed() -> None:
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        _destruction_spies(log)
        state = _law(battle_state({"p1": {"cruiser": 2}}))
        system = state.systems["000"]
        unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.REMOVED)
        assert log == [GameEvent.UNIT_REMOVED.value]
        unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
        assert log == [GameEvent.UNIT_REMOVED.value, GameEvent.UNIT_DESTROYED.value]
    assert system.space_units.get("p1") is None


@ruling("R_destroyed/notes/2")
def test_capacity_removal_is_not_destruction(registry: StaticDataRegistry) -> None:
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        _destruction_spies(log)
        state = _law(cap_state({"p1": {"cruiser": 1, "fighter": 2}}))
        trimmed = capacity.remove_forced_excess(state, registry, "000")
    assert trimmed.systems["000"].space_units["p1"] == {"cruiser": 1}
    assert log == [GameEvent.UNIT_REMOVED.value]


@ruling("R_destroyed/notes/3")
def test_fleet_pool_removal_is_not_destruction(registry: StaticDataRegistry) -> None:
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        _destruction_spies(log)
        state = _law(fp_state({"cruiser": 3, "destroyer": 2}, pool=3))
        opened = fleet_pool.open_fleet_pool_check(state, "000")
        assert opened.pending_window is not None
        assert opened.pending_window.window_type is WindowType.FLEET_POOL
        done = fleet_pool.resolve_fleet_pool(opened, registry, "p1", {"destroyer": 2})
    assert done.systems["000"].space_units["p1"] == {"cruiser": 3}
    assert done.pending_window is None
    assert log == [GameEvent.UNIT_REMOVED.value]
    assert GameEvent.UNIT_DESTROYED.value not in log


@ruling("R_destroyed/notes/5")
def test_space_cannon_hits_are_not_destroyed_during_combat(
    registry: StaticDataRegistry,
) -> None:
    state = _law(sc_state(pds={"p2": 12}, ships={"p1": {"destroyer": 2}}))
    fired = _fire_until_hit(sc_open(state, registry), registry, "p2", None)
    assert fired.active_combat is None  # Space Cannon Offense is outside a combat
    pending = space_cannon.pending_hits(fired)
    assert pending is not None and pending.hits > 0
    done = space_cannon.assign_hits(
        fired, "p1", losses={"destroyer": space_cannon.required_hits(fired, "p1", registry)}
    )
    assert done.active_combat is None
    # AFB hits, by contrast, are destroyed during the combat.
    grid = battle_grid()
    started = battle.start_combat(
        battle_state({"p1": {"destroyer": 2}, "p2": {"fighter": 1}}), grid, registry
    )
    afb = battle_seek(
        started,
        lambda s: battle.resolve_afb(s, grid, registry),
        lambda s: s.active_combat is not None
        and s.active_combat.step is CombatStep.ASSIGN,
    )
    assert afb.active_combat is not None
    assert afb.pending_window is not None
    assert afb.pending_window.window_type is WindowType.COMBAT_ASSIGN_HITS


# ================================================================ R_sustain_damage

@ruling("R_sustain_damage/rules-reference/2")
def test_a_damaged_unit_keeps_its_values_but_cannot_sustain_again(
    registry: StaticDataRegistry,
) -> None:
    grid = battle_grid()
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 5}, "p2": {"dreadnought": 1}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and _pending(s, "p2") == 1,
    )
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p2", sustain={"dreadnought": 1}, destroy={}, destroy_damaged={}
    )
    unit = next(
        u for u in battle.side_units(after, grid, registry, "p2") if u.base_type == "dreadnought"
    )
    assert unit.damaged == 1 and unit.sustainable == 0  # no second sustain
    assert unit.hits_on == unit.base_hits_on  # unchanged combat value
    assert unit.total_dice == (registry.units["dreadnought"].combat_die_count or 1)


@ruling("R_sustain_damage/rules-reference/3")
def test_a_repaired_unit_can_sustain_again(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 5}, "p2": {"dreadnought": 1}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and _pending(s, "p2") == 1,
    )
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p2", sustain={"dreadnought": 1}, destroy={}, destroy_damaged={}
    )
    assert damage.damaged_count(after.systems["000"], "space", "p2", "dreadnought") == 1
    # The status phase repairs every damaged unit and the "used in this window" marker is gone
    # once the combat is over.
    status = after.clone()
    status.active_combat = None
    assert damage.sustain_spent(status, "000", "space", "p2", "dreadnought") == 0
    damage.repair_all(status)
    assert damage.damaged_count(status.systems["000"], "space", "p2", "dreadnought") == 0


@ruling("R_sustain_damage/rules-reference/4", "R_sustain_damage/notes/1")
def test_a_ship_can_sustain_a_space_cannon_hit(registry: StaticDataRegistry) -> None:
    state = _law(sc_state(pds={"p2": 1}, ships={"p1": {"dreadnought": 1}}))
    fired = _fire_until_hit(sc_open(state, registry), registry, "p2", None)
    pending = space_cannon.pending_hits(fired)
    assert pending is not None and pending.hits >= 1
    damaged = space_cannon.assign_hits(fired, "p1", sustain={"dreadnought": 1})
    assert damaged.systems["000"].space_units["p1"] == {"dreadnought": 1}
    assert damage.damaged_count(damaged.systems["000"], "space", "p1", "dreadnought") == 1


@ruling("R_sustain_damage/rules-reference/4.1", "R_sustain_damage/notes/4")
def test_afb_hits_can_only_hit_fighters(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    started = battle.start_combat(
        battle_state({"p1": {"destroyer": 3}, "p2": {"fighter": 1, "dreadnought": 1}}),
        grid,
        registry,
    )
    fired = battle_seek(
        started,
        lambda s: battle.resolve_afb(s, grid, registry),
        lambda s: s.active_combat is not None and bool(s.active_combat.afb_assign),
    )
    combat = fired.active_combat
    assert combat is not None
    assert combat.hit_targets["p2"]["types"] == ["fighter"]
    assert battle.required_hits(fired, grid, registry, "p2") == 1  # the fighter only
    with pytest.raises(ValueError, match="Anti-Fighter Barrage"):
        battle.assign_combat_hits(
            fired, grid, registry, "p2", sustain={"dreadnought": 1}, destroy={},
            destroy_damaged={},
        )


@ruling("R_sustain_damage/rules-reference/6")
def test_non_euclidean_shielding_cancels_two_hits(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    plain = battle_state({"p1": {"cruiser": 8}, "p2": {"dreadnought": 1}})
    assert battle.sustain_cancels(plain, "p2") == 1
    shielded = _law(battle_state({"p1": {"cruiser": 8}, "p2": {"dreadnought": 1}}))
    shielded.players["p2"].technologies = ["nes"]
    assert battle.sustain_cancels(shielded, "p2") == 2
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 8}, "p2": {"dreadnought": 1}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and _pending(s, "p2") == 2,
    )
    rolled.players["p2"].technologies = ["nes"]
    assert battle.required_hits(rolled, grid, registry, "p2") == 2
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p2", sustain={"dreadnought": 1}, destroy={}, destroy_damaged={}
    )
    unit = next(
        u for u in battle.side_units(after, grid, registry, "p2") if u.base_type == "dreadnought"
    )
    assert unit.damaged == 1  # one sustain use cancelled both hits
    assert after.active_combat is not None and not after.active_combat.pending_hits["p2"]


@ruling("R_sustain_damage/notes/2")
def test_a_mech_can_sustain_a_space_cannon_defense_hit(
    registry: StaticDataRegistry,
) -> None:
    grid = inv_grid()
    base = invasion.begin_invasion(
        inv_state(
            {"p1": {"carrier": 1, "mech": 1}},
            {_PL1: {"p2": {"pds": 1}}},
            {_PL1: "p2"},
        ),
        grid,
        registry,
    )
    base = invasion.commit_ground_forces(base, registry, {_PL1: {"mech": 1}})
    base = invasion.advance(base, grid, registry)

    def fire(s: GameState) -> GameState:
        return invasion.defense_fire(s, grid, registry, _PL1)

    fired = inv_seek(
        base,
        fire,
        lambda s: s.invasion is not None and s.invasion.defense_pending.get(_PL1, 0) == 1,
    )
    done = invasion.assign_defense_hits(
        fired, grid, registry, _PL1,
        sustain={"mech": 1}, destroy={}, destroy_damaged={},
    )
    assert done.systems["000"].planet_units[_PL1]["p1"] == {"mech": 1}
    assert damage.damaged_count(done.systems["000"], _PL1, "p1", "mech") == 1


@ruling("R_sustain_damage/notes/3")
def test_a_mech_can_sustain_a_bombardment_hit(registry: StaticDataRegistry) -> None:
    grid = inv_grid()
    base = invasion.begin_invasion(
        inv_state(
            {"p1": {"dreadnought": 2}},
            {_PL1: {"p2": {"mech": 1}}},
            {_PL1: "p2"},
        ),
        grid,
        registry,
    )

    def bombard(s: GameState) -> GameState:
        return invasion.bombard(
            s, grid, registry, [invasion.BombardAssignment("dreadnought", _PL1, 2)]
        )

    rolled = inv_seek(
        base,
        bombard,
        lambda s: s.invasion is not None and s.invasion.bombard_pending.get(_PL1, 0) == 1,
    )
    assert invasion.required_bombard_hits(rolled, grid, registry, _PL1) == 1
    done = invasion.assign_bombard_hits(
        rolled, grid, registry, _PL1, "p2",
        sustain={"mech": 1}, destroy={}, destroy_damaged={},
    )
    assert done.systems["000"].planet_units[_PL1]["p2"] == {"mech": 1}
    assert damage.damaged_count(done.systems["000"], _PL1, "p2", "mech") == 1


@ruling("R_sustain_damage/notes/5")
def test_sustain_damage_is_used_once_per_timing_window(
    registry: StaticDataRegistry,
) -> None:
    grid = battle_grid()
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 5}, "p2": {"dreadnought": 1}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and _pending(s, "p2") == 1,
    )
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p2", sustain={"dreadnought": 1}, destroy={}, destroy_damaged={}
    )
    assert damage.damaged_count(after.systems["000"], "space", "p2", "dreadnought") == 1
    # Repaired by another effect in the SAME window: the ability is recorded as spent (Dynamo).
    assert damage.repair_after_sustain(
        after, "000", "space", "p2", "dreadnought", 1
    ) == 1
    assert damage.damaged_count(after.systems["000"], "space", "p2", "dreadnought") == 0
    assert damage.sustain_spent(after, "000", "space", "p2", "dreadnought") == 1
    unit = next(
        u for u in battle.side_units(after, grid, registry, "p2") if u.base_type == "dreadnought"
    )
    assert unit.damaged == 0 and unit.sustainable == 0


@ruling("R_sustain_damage/notes/6")
def test_each_sustaining_ship_is_its_own_direct_hit_target(
    registry: StaticDataRegistry,
) -> None:
    grid = battle_grid()
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 6}, "p2": {"dreadnought": 2}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and _pending(s, "p2") == 2,
    )
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p2", sustain={"dreadnought": 2}, destroy={},
        destroy_damaged={},
    )
    combat = after.active_combat
    assert combat is not None
    # Each ship that used SUSTAIN DAMAGE is its own Direct Hit target: two uses recorded.
    assert combat.sustained_ships == [
        {"player": "p2", "base_type": "dreadnought", "count": 2}
    ]


@ruling("R_sustain_damage/notes/6.1")
def test_the_second_sustain_waits_for_the_direct_hit_answer(
    registry: StaticDataRegistry,
) -> None:
    grid = battle_grid()
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 6}, "p2": {"dreadnought": 2}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and _pending(s, "p2") >= 2,
    )
    before = _pending(rolled, "p2")
    stepwise = battle.sustain_one(rolled, grid, registry, "p2", "dreadnought")
    combat = stepwise.active_combat
    assert combat is not None
    assert _pending(stepwise, "p2") == before - 1  # only ONE ship sustains now
    assert combat.step is CombatStep.ASSIGN  # the assignment is still open for the answer
    assert stepwise.pending_window is not None
    assert stepwise.pending_window.current_responder == "p2"
    again = battle.sustain_one(stepwise, grid, registry, "p2", "dreadnought")
    assert again.active_combat is not None and _pending(again, "p2") == before - 2


@ruling("R_sustain_damage/notes/6.2")
def test_a_mech_is_not_a_direct_hit_target(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    base = battle_state(
        planet={"p1": {"infantry": 4}, "p2": {"mech": 1}}, step=TacticalStep.INVASION
    )
    for seed in range(1, 400):
        candidate = base.clone()
        candidate.rng_seed = seed
        started = battle.start_combat(candidate, grid, registry, planet="pl")
        rolled = battle.roll_round(started, grid, registry)
        if _pending(rolled, "p2") == 1:
            break
    else:
        raise AssertionError("no seed with a single hit on the mech")
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p2", sustain={"mech": 1}, destroy={}, destroy_damaged={}
    )
    combat = after.active_combat
    assert combat is not None
    assert combat.sustained_ships == []  # Direct Hit destroys ships only
    assert after.systems["000"].planet_units["pl"]["p2"] == {"mech": 1}


@ruling("R_sustain_damage/notes/7")
def test_the_status_phase_repairs_units_without_sustain_damage(
    registry: StaticDataRegistry,
) -> None:
    state = battle_state({"p1": {"fighter": 1}, "p2": {"cruiser": 1}})
    damage.set_damaged(state.systems["000"], "space", "p1", "fighter", 1)
    fighter = registry.units["fighter"]
    assert not fighter.sustain_damage
    assert damage.damaged_count(state.systems["000"], "space", "p1", "fighter") == 1
    damage.repair_all(state)  # the status phase repairs every damaged unit, whatever it can do
    assert damage.damaged_count(state.systems["000"], "space", "p1", "fighter") == 0


# ================================================================ R_rerolls

@ruling("R_rerolls/rules-reference/1")
def test_a_reroll_uses_the_new_result(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 6}, "p2": {"cruiser": 2}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and bool(s.active_combat.rolls["p1"]),
    )
    working = rolled.clone()
    assert working.active_combat is not None
    entry = working.active_combat.rolls["p1"][0]
    old = list(entry["dice"])
    miss = next(i for i, d in enumerate(old) if d < entry["hitsOn"])
    total = battle_rerolls.reroll_combat_dice(
        working, "p1", {(0, miss)}, "test", "Test reroll"
    )
    assert working.active_combat is not None
    changed = working.active_combat.rolls["p1"][0]
    new = changed["dice"][miss]
    assert changed["dice"][:miss] == old[:miss]
    assert changed["dice"][miss + 1:] == old[miss + 1:]
    assert total == sum(1 for d in changed["dice"] if d >= changed["hitsOn"])
    assert working.table_roll is not None and working.table_roll["dice"] == [new]


@ruling("R_rerolls/rules-reference/2")
def test_one_source_cannot_change_the_same_die_twice(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 6}, "p2": {"cruiser": 2}}),
        grid,
        registry,
        lambda s: s.active_combat is not None and s.pending_window is not None,
    )
    working = rolled.clone()
    battle_rerolls.boost_combat_dice(working, "p1", {(0, 0)}, "first", 1)
    with pytest.raises(ValueError, match="already improved"):
        battle_rerolls.boost_combat_dice(working, "p1", {(0, 0)}, "first", 1)
    # A different ability may still change that same die.
    battle_rerolls.boost_combat_dice(working, "p1", {(0, 0)}, "second", 1)
    assert working.active_combat is not None
    assert working.active_combat.rolls["p1"][0]["boosted"] == {"first": [0], "second": [0]}


@ruling("R_rerolls/notes/1")
def test_combat_rerolls_never_touch_afb_dice(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []

    def fake_roll(
        state: GameState, count: int, sides: int = dice.DIE_SIDES
    ) -> tuple[GameState, list[int]]:
        calls.append(count)
        return state, [1] * count

    monkeypatch.setattr(battle, "roll_dice", fake_roll)
    grid = battle_grid()

    def permit(_state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> bool:
        return True

    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            rules_hooks.POINT_COMBAT_REROLL_MISSES,
            HookSource(rules_hooks.SOURCE_TECHNOLOGY, "amd"),
            HookKind.PERMIT,
        )(permit)
        state = _law(battle_state({"p1": {"destroyer": 1}, "p2": {"fighter": 1}}))
        state.players["p1"].technologies = ["amd"]
        started = battle.start_combat(state, grid, registry)
        assert started.active_combat is not None
        assert started.active_combat.step is CombatStep.AFB
        battle.resolve_afb(started, grid, registry)
        assert len(calls) == 1  # one AFB roll, no reroll of its dice
        afb_dice = calls[0]
        combat = _law(battle_state({"p1": {"cruiser": 1}, "p2": {"carrier": 1}}))
        combat.players["p1"].technologies = ["amd"]
        started = battle.start_combat(combat, grid, registry)
        battle.roll_round(started, grid, registry)
        # The combat roll of both sides, then one reroll of the p1 misses (one die each).
        assert calls == [afb_dice, 1, 1, 1]


# ================================================================ R_modifiers

@ruling("R_modifiers/rules-reference/2")
def test_a_plus_modifier_adds_and_a_minus_modifier_subtracts(
    registry: StaticDataRegistry,
) -> None:
    cruiser = registry.units["cruiser"]
    base = cruiser.combat_hits_on
    assert base is not None
    nebula = battle_grid(nebula=True)
    state = battle_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    started = battle.start_combat(state, nebula, registry)
    defender = battle.side_units(started, nebula, registry, "p2")[0]
    assert defender.modifier == 1
    assert defender.hits_on == base - 1  # +1 to the die
    fragile = _law(battle_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}}))
    fragile.players["p1"].faction = "jolnar"
    started = battle.start_combat(fragile, battle_grid(), registry)
    attacker = battle.side_units(started, battle_grid(), registry, "p1")[0]
    assert attacker.modifier == -1  # Fragile
    assert attacker.hits_on == base + 1
    rolled = _rolled(
        battle_state({"p1": {"cruiser": 4}, "p2": {"cruiser": 1}}),
        nebula,
        registry,
        lambda s: s.active_combat is not None and bool(s.active_combat.rolls.get("p2")),
    )
    entry = rolled.active_combat.rolls["p2"][0]  # type: ignore[union-attr]
    assert entry["modifier"] == 1
    # The modifier is added to every die result before the comparison.
    assert entry["hits"] == sum(
        1 for d in entry["dice"] if d + entry["modifier"] >= entry["hitsOn"]
    )
    assert entry["hitsOn"] == cruiser.combat_hits_on


@ruling("R_modifiers/notes/1")
def test_combat_modifiers_do_not_change_afb_values(registry: StaticDataRegistry) -> None:
    destroyer = registry.units["destroyer"]
    base = destroyer.combat_hits_on
    assert base is not None
    fragile = _law(battle_state({"p1": {"destroyer": 1}, "p2": {"fighter": 1}}))
    fragile.players["p1"].faction = "jolnar"
    units = battle.combat_units(
        fragile, battle_grid(), registry, kind="space", position="000", planet=None,
        player_id="p1",
    )
    assert units[0].modifier == -1  # combat roll modifier
    assert units[0].hits_on == base + 1
    assert units[0].afb_hits_on == destroyer.afb_hits_on  # untouched


# ================================================================ R_ground_combat

@ruling("R_ground_combat/rules-reference/1", "R_ground_combat/rules-reference/1.1")
def test_ground_combat_rolls_one_die_per_ground_force(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    infantry = registry.units["infantry"]
    state = battle_state(
        planet={"p1": {"infantry": 3}, "p2": {"infantry": 1}}, step=TacticalStep.INVASION
    )
    started = battle.start_combat(state, grid, registry, planet="pl")
    assert started.active_combat is not None
    assert started.active_combat.step is CombatStep.ROLL
    rolled = battle.roll_round(started, grid, registry)
    entries = rolled.active_combat.log[-1]["rolls"]["p1"]  # type: ignore[union-attr]
    assert len(entries) == 1
    entry = entries[0]
    assert entry["hitsOn"] == infantry.combat_hits_on
    assert len(entry["dice"]) == 3 * (infantry.combat_die_count or 1)
    assert entry["hits"] == sum(1 for d in entry["dice"] if d >= entry["hitsOn"])


@ruling("R_ground_combat/rules-reference/2", "R_ground_combat/rules-reference/2.1")
def test_assigned_ground_hits_destroy_and_return_units(
    registry: StaticDataRegistry,
) -> None:
    grid = battle_grid()
    state = battle_state(
        planet={"p1": {"infantry": 4}, "p2": {"mech": 1}}, step=TacticalStep.INVASION
    )
    before = production.reinforcements_left(state, "p2", "mech")
    assert before is not None
    rolled = battle_seek(
        battle.start_combat(state, grid, registry, planet="pl"),
        lambda s: battle.roll_round(s, grid, registry),
        lambda s: s.active_combat is not None and _pending(s, "p2") == 1,
    )
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p2", sustain={}, destroy={"mech": 1}, destroy_damaged={}
    )
    assert after.systems["000"].planet_units["pl"].get("p2") is None
    assert production.reinforcements_left(after, "p2", "mech") == before + 1


@ruling("R_ground_combat/rules-reference/3")
def test_ground_combat_continues_round_after_round(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = battle_state(
        planet={"p1": {"infantry": 1}, "p2": {"infantry": 1}}, step=TacticalStep.INVASION
    )
    started = battle.start_combat(state, grid, registry, planet="pl")
    for seed in range(1, 400):
        candidate = started.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        combat = rolled.active_combat
        assert combat is not None
        if combat.round == 2:
            break
    else:
        raise AssertionError("no second round")
    assert combat.step is CombatStep.ROLL  # ground combat has no retreat window
    assert rolled.pending_window is None


@ruling(
    "R_ground_combat/rules-reference/4",
    "R_ground_combat/rules-reference/4.3",
    "R_ground_combat/rules-reference/4.4",
)
def test_ground_combat_ends_with_a_winner_or_a_draw(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = battle_state(
        planet={"p1": {"infantry": 3}, "p2": {"infantry": 1}}, step=TacticalStep.INVASION
    )
    done = _finish_fight(battle.start_combat(state, grid, registry, planet="pl"), grid, registry)
    combat = done.active_combat
    assert combat is not None and combat.kind == "ground"
    assert combat.winner == "p1" and combat.outcome == "winner"
    draw_state = battle_state(
        planet={"p1": {"infantry": 1}, "p2": {"infantry": 1}}, step=TacticalStep.INVASION
    )
    for seed in range(1, 400):
        candidate = draw_state.clone()
        candidate.rng_seed = seed
        started = battle.start_combat(candidate, grid, registry, planet="pl")
        rolled = battle.roll_round(started, grid, registry)
        if _pending(rolled, "p1") == 1 and _pending(rolled, "p2") == 1:
            break
    else:
        raise AssertionError("no seed with a hit on both sides")
    drawn = rolled
    while drawn.pending_window is not None:
        responder = drawn.pending_window.current_responder
        assert responder is not None
        need = battle.required_hits(drawn, grid, registry, responder)
        drawn = battle.assign_combat_hits(
            drawn, grid, registry, responder, sustain={}, destroy={"infantry": need},
            destroy_damaged={},
        )
    combat = drawn.active_combat
    assert combat is not None and combat.step is CombatStep.DONE
    assert (combat.winner, combat.outcome) == (None, "draw")
    assert not drawn.systems["000"].planet_units["pl"]


@ruling("R_ground_combat/notes/1")
def test_ground_combats_are_fought_planet_by_planet(registry: StaticDataRegistry) -> None:
    grid = inv_grid()
    state = inv_state(
        {"p1": {"infantry": 4}},
        {_PL1: {"p2": {"infantry": 1}}, _PL2: {"p2": {"infantry": 1}}},
        {_PL1: "p2", _PL2: "p2"},
    )
    state = invasion.begin_invasion(state, grid, registry)
    state = invasion.commit_ground_forces(
        state, registry, {_PL1: {"infantry": 2}, _PL2: {"infantry": 2}}
    )
    state = invasion.advance(state, grid, registry)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.GROUND_COMBAT
    assert sorted(invasion.combat_planets(state, registry)) == sorted([_PL1, _PL2])
    with pytest.raises(ValueError, match="still to be fought"):
        invasion.advance(state, grid, registry)  # Establish Control waits for both fights
    # The active player picks the order: either planet may be started first.
    second = battle.start_combat(state, grid, registry, planet=_PL2)
    assert second.active_combat is not None and second.active_combat.planet == _PL2
    first = battle.start_combat(state, grid, registry, planet=_PL1)
    assert first.active_combat is not None and first.active_combat.planet == _PL1


@ruling("R_ground_combat/notes/2", "R_ground_combat/notes/3")
def test_start_and_end_windows_bracket_the_roll_dice_step(
    registry: StaticDataRegistry,
) -> None:
    log: list[tuple[str, str]] = []
    with rules_hooks.temporary_hooks():
        _spies(log)
        grid = battle_grid()
        state = _law(battle_state(
            planet={"p1": {"infantry": 3}, "p2": {"infantry": 1}},
            step=TacticalStep.INVASION,
        ))
        started = battle.start_combat(state, grid, registry, planet="pl")
        assert log == [("combat", "start"), ("combat.round", "start")]
        combat = started.active_combat
        assert combat is not None and combat.step is CombatStep.ROLL
        assert combat.log == []  # start windows are before the Roll Dice step
        rolled = battle_seek(
            started,
            lambda s: battle.roll_round(s, grid, registry),
            lambda s: s.active_combat is not None and _pending(s, "p2") >= 1,
        )
        assert ("combat.round", "end") not in log  # end windows are after Assign Hits
        window = rolled.pending_window
        assert window is not None and window.current_responder is not None
        responder = window.current_responder
        need = battle.required_hits(rolled, grid, registry, responder)
        done = battle.assign_combat_hits(
            rolled, grid, registry, responder, sustain={}, destroy={"infantry": need},
            destroy_damaged={},
        )
        assert ("combat.round", "end") in log
    assert done.active_combat is not None


@ruling("R_ground_combat/notes/5")
def test_a_mech_can_sustain_a_ground_combat_hit(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = battle_state(
        planet={"p1": {"infantry": 4}, "p2": {"mech": 1}}, step=TacticalStep.INVASION
    )
    rolled = battle_seek(
        battle.start_combat(state, grid, registry, planet="pl"),
        lambda s: battle.roll_round(s, grid, registry),
        lambda s: s.active_combat is not None and _pending(s, "p2") == 1,
    )
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p2", sustain={"mech": 1}, destroy={}, destroy_damaged={}
    )
    assert after.systems["000"].planet_units["pl"]["p2"] == {"mech": 1}
    assert damage.damaged_count(after.systems["000"], "pl", "p2", "mech") == 1


@ruling("R_ground_combat/notes/6")
def test_no_retreat_from_a_ground_combat(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = battle_state(
        planet={"p1": {"infantry": 1}, "p2": {"infantry": 1}}, step=TacticalStep.INVASION
    )
    started = battle.start_combat(state, grid, registry, planet="pl")
    combat = started.active_combat
    assert combat is not None and combat.step is CombatStep.ROLL
    assert started.pending_window is None  # no Announce Retreats step
    with pytest.raises(ValueError, match="not being announced"):
        battle.announce_retreat(started, grid, "p1", announce=True)


@ruling("R_ground_combat/notes/7")
def test_one_secret_objective_per_ground_combat(registry: StaticDataRegistry) -> None:
    grid = battle_grid()
    state = battle_state(
        planet={"p1": {"infantry": 2}, "p2": {"infantry": 1}}, step=TacticalStep.INVASION
    )
    started = battle.start_combat(state, grid, registry, planet="pl")
    combat = started.active_combat
    assert combat is not None
    assert not objective_events.combat_objective_used(combat, "p1")
    objective_events.note_combat_objective(combat, "p1")
    assert objective_events.combat_objective_used(combat, "p1")
    assert not objective_events.combat_objective_used(combat, "p2")  # per player
    objective_events.note_combat_objective(combat, "p1")  # still a single claim
    assert objective_events.combat_objective_used(combat, "p1")


# ================================================================ R_ground_forces

@ruling("R_ground_forces/rules-reference/1")
def test_ground_forces_in_space_need_the_capacity(registry: StaticDataRegistry) -> None:
    state = cap_state({"p1": {"destroyer": 1, "infantry": 1}})
    report = capacity.capacity_report(state, registry, "000", "p1")
    assert report.cargo == {"infantry": 1}
    assert report.excess == 1  # no capacity for a ground force in space
    on_planet = cap_state({"p1": {"destroyer": 1}}, planet={"p1": {"infantry": 1}})
    planet_report = capacity.capacity_report(on_planet, registry, "000", "p1")
    assert planet_report.cargo == {}
    assert planet_report.excess == 0


@ruling("R_ground_forces/rules-reference/3")
def test_no_limit_to_ground_forces_on_a_planet(registry: StaticDataRegistry) -> None:
    state = cap_state({"p1": {}}, planet={"p1": {"infantry": 20}})
    report = capacity.capacity_report(state, registry, "000", "p1")
    assert report.excess == 0 and report.cargo == {}
    assert capacity.players_with_excess(state, registry, "000") == []
    assert state.systems["000"].planet_units["pl"]["p1"] == {"infantry": 20}


# ================================================================ R_infantry_tokens

@ruling("R_infantry_tokens/notes/2")
def test_infantry_tokens_are_not_component_limited() -> None:
    state = battle_state({})
    assert production.reinforcements_left(state, "p1", "infantry") is None
    assert production.reinforcements_left(state, "p1", "fighter") is None
