"""Engine notes for the animation gap batch A (T-0139, RULES.md 64.5).

Each test replays an existing faction scenario and checks the ``ability_notes`` entry: the
system (``position``), the ``planet``, the ``units`` and the ``victim`` an animation needs. No rule
changes: the scenarios and their helpers are the ones from ``tests/factions/``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from src.api.demo_map import build_demo_grid
from src.core import (
    board_graph,
    breakthrough,
    economy,
    faction_components,
    galvanize,
    leaders,
    legendary_planets,
    movement,
    rules_hooks,
    tactical,
)
from src.core.activity import derive_activity
from src.core.game_state import ActiveCombat, GameState
from src.core.hooks.factions import bastion, keleres, mahact
from src.core.registry import StaticDataRegistry
from tests.factions import (
    test_bastion as tb,
)
from tests.factions import (
    test_empyrean as te,
)
from tests.factions import (
    test_keleres as tk,
)
from tests.factions import (
    test_letnev as tl,
)
from tests.factions import (
    test_mahact as tm,
)
from tests.factions import (
    test_muaat as tmu,
)
from tests.factions import (
    test_naaz as tn,
)


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(None)
    yield
    board_graph.bind_grid_provider(previous)


def _last(state: GameState, component: str) -> dict[str, Any]:
    found = [n for n in state.ability_notes if n["component"] == component]
    assert found, f"no note for {component}"
    return dict(found[-1])


def test_galvanize_is_the_galvanized_fact_not_an_ability_note() -> None:
    """The animation triggers from the ``galvanized`` fact (no duplicate ability note)."""
    state = tb._state()
    state.systems[tb.ARENA].space_units = {"p1": {"cruiser": 2}}
    tb._own(state, tb.ARENA, tb.WELLON, "p1", {"infantry": 2})
    before = state.clone()
    galvanize.galvanize(state, tb.ARENA, "space", "p1", "cruiser")
    galvanize.galvanize(state, tb.ARENA, tb.WELLON, "p1", "infantry", 2)
    assert not [n for n in state.ability_notes if n["component"] == "abilities:galvanize"]
    entry = derive_activity("offers:accept:p1", before, state)
    assert entry is not None
    facts = [(f.player_id, f.value, f.detail, f.position, f.delta)
             for f in entry.facts if f.type == "galvanized"]
    assert facts == [
        ("p1", "cruiser", "space", tb.ARENA, 1),
        ("p1", "infantry", tb.WELLON, tb.ARENA, 2),
    ]


def test_proxima_note_has_hits_position_and_victim() -> None:
    state = tb._ground_combat(tb._state(), mine=3, theirs=3)
    state.players["p1"].technologies = ["proxima"]
    ctx = {"kind": "ground", "attacker": "p1", "defender": "p2", "position": tb.ARENA,
           "planet": tb.WELLON, "round": 1}
    bastion.proxima_targeting(state, "p1", ctx)
    note = _last(state, "technologies:proxima")
    assert note["position"] == tb.ARENA and note["victim"] == "p2"
    assert note["detail"].endswith("bombardment hits")


def test_dark_pact_note_names_the_empyrean_as_victim(registry: StaticDataRegistry) -> None:
    state = te._state(registry)
    te._pact(state, "dark_pact")
    value = economy.commodity_value(state, "p2")
    state.players["p2"].commodities = value
    economy.give_to_player(state, "p2", "p1", commodities=value, cause="transaction")
    note = _last(state, "promissory_notes:dark_pact")
    assert note["player"] == "p2" and note["victim"] == "p1"


def test_blood_pact_note_names_the_empyrean_as_victim(registry: StaticDataRegistry) -> None:
    state = te._state(registry)
    te._pact(state, "blood_pact")
    te._agenda(state, {"p2": ("for", 3), "p1": ("for", 2)})
    te._voted(state, "p1")
    note = _last(state, "promissory_notes:blood_pact")
    assert note["player"] == "p2" and note["victim"] == "p1"


def test_iihq_note_has_mecatol_position_and_the_custodia_planet(
    registry: StaticDataRegistry,
) -> None:
    state = tk._with_breakthrough(registry)
    note = _last(state, "breakthroughs:keleresbt")
    assert note["planet"] == legendary_planets.CUSTODIAN_FAVOUR_PLANET
    mecatol = keleres._mecatol_position(state, registry)
    assert mecatol is not None and note["position"] == mecatol


def test_gravleash_note_has_position_and_the_chosen_ship(registry: StaticDataRegistry) -> None:
    grid = build_demo_grid(registry)
    board_graph.bind_grid_provider(lambda: grid)
    state = tl._state()
    state.players["p1"].breakthrough_unlocked = True
    state.systems["102"].space_units["p1"] = {"cruiser": 2, "destroyer": 1}
    state.systems["102"].space_units["p2"] = {"destroyer": 1}
    state.active_combat = ActiveCombat(kind="space", position="102", attacker="p1", defender="p2")
    tl._round_start(state)
    after = tl._accept(state, "p1", "Gravleash", {"ship": "cruiser"})
    note = _last(after, "breakthroughs:letnevbt")
    assert note["position"] == "102" and note["units"] == {"cruiser": 1}


def test_starlancer_note_has_position_and_the_activator_as_victim(
    registry: StaticDataRegistry,
) -> None:
    state = tm._starlancer_state(registry)
    grid = tm._bind(state, registry)
    after = tactical.activate_system(state, grid, tm.LODOR)
    done = tm._accept(after, "p1", "Starlancer")
    note = _last(done, "units:mahact_mech")
    assert note["position"] == tm.LODOR and note["victim"] == "p2"


def test_starlancer_own_turn_note_has_no_victim(registry: StaticDataRegistry) -> None:
    state = tm._starlancer_state(registry)
    state.active_player_id = "p1"
    grid = tm._bind(state, registry)
    after = tactical.activate_system(state, grid, tm.LODOR)
    done = tm._accept(after, "p1", "Starlancer")
    note = _last(done, "units:mahact_mech")
    assert note["position"] == tm.LODOR and "victim" not in note


def test_il_na_viroset_note_has_position(registry: StaticDataRegistry) -> None:
    state = tm._state(registry)
    grid = tm._bind(state, registry)
    state.systems[tm.EMPTY].command_tokens = ["p1"]
    state.systems[tm.EMPTY].space_units = {"p1": {"cruiser": 1}}
    state.players["p1"].leader_states = {mahact.COMMANDER: leaders.UNLOCKED}
    after = tactical.activate_system(state, grid, tm.EMPTY)
    note = _last(after, "leaders:mahactcommander")
    assert note["position"] == tm.EMPTY


def test_stellar_genesis_notes_have_position_and_planet(registry: StaticDataRegistry) -> None:
    state = tmu._state()
    breakthrough.unlock_breakthrough(state, registry, "p1")
    state = tmu._accept(state, "p1", "Stellar Genesis", {"position": tmu.PLAIN})
    note = _last(state, "breakthroughs:muaatbt")
    assert note["position"] == tmu.PLAIN and note["planet"] == "avernus"


def test_avernus_move_note_has_the_destination_position(registry: StaticDataRegistry) -> None:
    state = tmu._avernus_state(owner="p2")
    state.systems[tmu.PLAIN].space_units["p1"].pop("warsun")
    state.systems[tmu.RIVAL].space_units["p1"] = {"warsun": 1}
    movement.fire_ships_moved(state, "p1", tmu.RIVAL, tmu.PLAIN, {"warsun": 1})
    after = tmu._accept(state, "p1", "move Avernus")
    note = _last(after, "breakthroughs:muaatbt")
    assert note["position"] == tmu.RIVAL and "moved" in note["detail"]


def test_absolute_synergy_note_has_position(registry: StaticDataRegistry) -> None:
    state = tn._four_mechs(tn._state())
    after, _ = faction_components.play(
        state, registry, "p1", "breakthrough", "naazbt", {"keep": f"{tn.PLAIN}|space"}
    )
    note = _last(after, "breakthroughs:naazbt")
    assert note["position"] == tn.PLAIN
