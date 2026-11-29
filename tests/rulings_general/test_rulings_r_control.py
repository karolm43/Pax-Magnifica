"""R_control + the coexistence control hand-off (R_coexistence notes 2.2, 7-7.4).

``core/control.py`` (``set_planet_control``, ``settle_planet``), ``core/coexistence.py``
(``choose``), RULES.md 23 and 40.1 I7b.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import coexistence, control, invasion, triggers, unit_ops
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.rulings import ruling
from tests.test_invasion import _PL1, _PL2
from tests.test_invasion import _grid as inv_grid
from tests.test_invasion import _state as inv_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _shared(
    p2_units: dict[str, int] | None = None, *, extra: tuple[str, ...] = ("p3",)
) -> GameState:
    """p1 active (no invasion open); p2 controls ``_PL1``; ``extra`` players coexist on it."""
    planets: dict[str, dict[str, dict[str, int]]] = {
        _PL1: {"p2": dict(p2_units or {"infantry": 1})}
    }
    for pid in extra:
        planets[_PL1][pid] = {"infantry": 1}
    state = inv_state({"p1": {"carrier": 1}}, planets, {_PL1: "p2"})
    for pid in extra:
        state.players[pid] = PlayerState(player_id=pid, color=pid)
    state.players["p2"].controlled_planets = [_PL1]
    state.seating_order = ["p1", "p2", *extra]
    return state


def _fired(monkeypatch: pytest.MonkeyPatch) -> list[tuple[GameEvent, Moment, str | None]]:
    seen: list[tuple[GameEvent, Moment, str | None]] = []
    fire = triggers.fire

    def spy(st: GameState, event: GameEvent, moment: Moment, **kw: Any) -> Any:
        seen.append((event, moment, kw.get("subject")))
        return fire(st, event, moment, **kw)

    monkeypatch.setattr(triggers, "fire", spy)
    return seen


# ====================================================================== R_coexistence 7


@ruling(
    "R_coexistence/notes/7", "R_coexistence/notes/7.1",
    "R_control/rules-reference/5", "R_control/rules-reference/5.3",
)
def test_controller_moving_its_units_off_hands_control_to_the_coexisting_player() -> None:
    state = _shared({"infantry": 1, "mech": 1})
    coexistence.choose(state, "000", _PL1, "p3")
    system = state.systems["000"]
    # The first unit leaves: p2 still has a mech there and keeps control.
    unit_ops.transfer_units(state, system, _PL1, system, "space", "p2", "infantry", 1)
    assert system.planet_owners[_PL1] == "p2"
    # The last unit leaves outside an invasion: p3 gains control at once, exhausted.
    unit_ops.transfer_units(state, system, _PL1, system, "space", "p2", "mech", 1)
    assert system.planet_owners[_PL1] == "p3"
    assert _PL1 in state.players["p3"].controlled_planets
    assert _PL1 not in state.players["p2"].controlled_planets
    assert _PL1 in state.players["p3"].exhausted_planets
    assert coexistence.coexisting_players(state, "000", _PL1) == []
    assert coexistence.peaceful(state, "000", _PL1) == set()  # no longer coexisting


@ruling("R_coexistence/notes/7")
def test_losing_the_last_units_also_hands_control_over() -> None:
    state = _shared()
    system = state.systems["000"]
    unit_ops.remove_units(state, system, _PL1, "p2", "infantry", 1, UnitCause.DESTROYED)
    assert system.planet_owners[_PL1] == "p3"
    # A planet nobody else is on stays with its controller (control token).
    lone = _shared(extra=())
    unit_ops.remove_units(lone, lone.systems["000"], _PL1, "p2", "infantry", 1)
    assert lone.systems["000"].planet_owners[_PL1] == "p2"


@ruling("R_coexistence/notes/7.4")
def test_several_coexisting_players_initiative_order_in_the_action_phase() -> None:
    state = _shared(extra=("p3", "p4"))
    state.players["p1"].strategy_cards = [1]
    state.players["p4"].strategy_cards = [2]
    state.players["p3"].strategy_cards = [5]
    system = state.systems["000"]
    unit_ops.remove_units(state, system, _PL1, "p2", "infantry", 1, UnitCause.DESTROYED)
    assert system.planet_owners[_PL1] == "p4"  # p4 (initiative 2) before p3 (initiative 5)
    assert coexistence.coexisting_players(state, "000", _PL1) == ["p3"]


@ruling("R_coexistence/notes/7.4")
def test_several_coexisting_players_clockwise_outside_the_action_phase() -> None:
    state = _shared(extra=("p3", "p4"))
    state.phase = Phase.AGENDA
    state.seating_order = ["p1", "p4", "p2", "p3"]
    state.speaker_id = "p2"
    state.players["p4"].strategy_cards = [1]  # initiative does not matter here
    system = state.systems["000"]
    unit_ops.remove_units(state, system, _PL1, "p2", "infantry", 1, UnitCause.DESTROYED)
    assert system.planet_owners[_PL1] == "p3"  # clockwise from the speaker: p2, p3, p1, p4


@ruling("R_control/rules-reference/5.2")
def test_during_an_invasion_control_passes_in_establish_control(
    registry: StaticDataRegistry,
) -> None:
    state = _shared()
    state.systems["000"].space_units["p1"] = {"carrier": 1, "infantry": 1}
    state = invasion.begin_invasion(state, inv_grid(), registry)
    assert state.invasion is not None
    system = state.systems["000"]
    # The controller's last unit is destroyed (Bombardment); p1 commits nothing to the planet.
    unit_ops.remove_units(state, system, _PL1, "p2", "infantry", 1, UnitCause.DESTROYED)
    assert system.planet_owners[_PL1] == "p2"
    invasion._establish_control(state, registry)
    assert system.planet_owners[_PL1] == "p3"
    assert _PL1 in state.players["p3"].exhausted_planets


# ================================================================ R_coexistence 2.2 / 7.3


@ruling("R_coexistence/notes/2.2", "R_control/rules-reference/5.3")
def test_controller_entering_coexistence_hands_control_to_the_other_player() -> None:
    state = _shared({"infantry": 1, "pds": 1})
    coexistence.choose(state, "000", _PL1, "p2")
    system = state.systems["000"]
    assert system.planet_owners[_PL1] == "p3"
    assert _PL1 in state.players["p3"].exhausted_planets
    assert coexistence.peaceful(state, "000", _PL1) == {"p2"}
    assert coexistence.coexisting_players(state, "000", _PL1) == ["p2"]
    assert system.planet_units[_PL1]["p2"] == {"infantry": 1, "pds": 1}
    # Alone on its planet there is nobody to coexist with: nothing happens.
    lone = _shared(extra=())
    coexistence.choose(lone, "000", _PL1, "p2")
    assert lone.systems["000"].planet_owners[_PL1] == "p2"
    assert coexistence.peaceful(lone, "000", _PL1) == set()


@ruling("R_coexistence/notes/7.3")
def test_controller_coexisting_during_an_invasion_keeps_control_until_establish(
    registry: StaticDataRegistry,
) -> None:
    state = _shared({"infantry": 1, "pds": 1}, extra=())
    state.systems["000"].space_units["p1"] = {"carrier": 1, "infantry": 2}
    state = invasion.begin_invasion(state, inv_grid(), registry)
    state = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 2}})
    coexistence.choose(state, "000", _PL1, "p2")  # after ground forces are committed
    system = state.systems["000"]
    assert system.planet_owners[_PL1] == "p2"  # control stays until Establish Control
    # Its PDS may still fire Space Cannon Defense at the committed ground forces.
    assert {s.player_id for s in invasion.defense_shooters(state, registry, _PL1)} == {"p2"}
    # They destroy every committed infantry: p2 is alone again, retains control, no coexistence.
    alone = state.clone()
    unit_ops.remove_units(alone, alone.systems["000"], _PL1, "p1", "infantry", 2,
                          UnitCause.DESTROYED)
    assert alone.invasion is not None
    invasion._establish_control(alone, registry)
    assert alone.systems["000"].planet_owners[_PL1] == "p2"
    assert coexistence.peaceful(alone, "000", _PL1) == set()
    # The ground forces survive instead: p1 gains the planet, p2 (and its PDS) keep coexisting.
    assert coexistence.fighting(state, "000", _PL1, "p1", ["p2"], committed=True) == []
    assert state.invasion is not None
    invasion._establish_control(state, registry)
    assert system.planet_owners[_PL1] == "p1"
    assert system.planet_units[_PL1]["p2"] == {"infantry": 1, "pds": 1}
    assert coexistence.peaceful(state, "000", _PL1) == {"p2"}


# ============================================================================= R_control


@ruling(
    "R_control/rules-reference/1.1", "R_control/rules-reference/1.2",
    "R_control/rules-reference/3", "R_control/rules-reference/6",
)
def test_planet_card_moves_between_play_areas() -> None:
    state = _shared(extra=())
    system = state.systems["000"]
    # First controller of _PL2: the card comes from the deck (no previous owner).
    control.set_planet_control(state, "000", _PL2, "p1")
    assert system.planet_owners[_PL2] == "p1"
    assert _PL2 in state.players["p1"].controlled_planets
    # Taken from another player: it leaves p2's play area and enters p1's.
    control.set_planet_control(state, "000", _PL1, "p1")
    assert _PL1 not in state.players["p2"].controlled_planets
    assert _PL1 in state.players["p1"].controlled_planets
    # A game effect takes control away: the card leaves the play area.
    control.set_planet_control(state, "000", _PL2, None)
    assert _PL2 not in system.planet_owners
    assert _PL2 not in state.players["p1"].controlled_planets


@ruling("R_control/rules-reference/2")
def test_cannot_gain_control_of_a_planet_already_controlled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _shared(extra=())
    seen = _fired(monkeypatch)
    control.set_planet_control(state, "000", _PL1, "p2")
    assert not [e for e in seen if e[0] is GameEvent.PLANET_CONTROL_GAINED]
    assert state.players["p2"].controlled_planets == [_PL1]


@ruling("R_control/rules-reference/4", "R_control/rules-reference/5.1")
def test_control_without_units_and_placing_units_takes_it() -> None:
    state = _shared(extra=())
    system = state.systems["000"]
    unit_ops.remove_units(state, system, _PL1, "p2", "infantry", 1, UnitCause.DESTROYED)
    assert system.planet_owners[_PL1] == "p2"  # control kept without units (control token)
    # The player that places units on the planet gains control of it.
    unit_ops.place_units(state, system, _PL1, "p1", "infantry", 1, UnitCause.MOVED)
    control.recompute_from_units(state, "000", _PL1)
    assert system.planet_owners[_PL1] == "p1"


@ruling("R_control/notes/2")
def test_different_players_control_different_planets_in_one_system() -> None:
    state = _shared(extra=())
    control.set_planet_control(state, "000", _PL2, "p1")
    assert state.systems["000"].planet_owners == {_PL1: "p2", _PL2: "p1"}


@ruling("R_control/notes/4")
def test_home_planets_are_controlled_without_gaining_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = GameState(players={"p1": PlayerState(player_id="p1", color="p1")},
                      systems={"100": SystemState(position="100", system_id="1")})
    seen = _fired(monkeypatch)
    control.assign_home_planet(state, "100", "jord", "p1")
    assert state.systems["100"].planet_owners == {"jord": "p1"}
    assert state.players["p1"].controlled_planets == ["jord"]
    assert seen == []  # no "gain control" abilities (Scavenge)
