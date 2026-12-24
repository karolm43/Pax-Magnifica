"""Per-unit immunity of the PAX relic units (T-0176, R67/R59).

Tyrant's Lament ignores every anomaly, every action card and its OWNER's faction abilities and
technologies; Plenary Orbital cannot be touched by another player's action cards. Other units in
the same system keep their normal rules, and an official game is unchanged (no relic, no hooks).

User decisions 2026-12-07 (recorded in R67): a "not affected by action cards" unit cannot be a
card's target and card-produced hits cannot be assigned to it; a card aimed at the Plenary's
planet resolves normally but never changes the Plenary; "opponent" outside combat = any other
player; the Tyrant's own printed abilities and stats stay.
"""

from __future__ import annotations

import pytest

from src.core import (
    agenda_phase,
    battle,
    battle_units,
    card_draw,
    exploration,
    movement,
    movement_route,
    offers,
    payment,
    plots,
    reaction_cards,
    relic_cards,
    relic_planets,
    relics,
    rules_hooks,
    tactical,
    technology,
    timing,
    triggers,
    unit_immunity,
    variants,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    AgendaPhaseState,
    AgendaStep,
    CombatStep,
    GameState,
    PendingOffer,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.hooks import (
    action_card_inputs,
    action_cards_economy,
    action_cards_units,
    card_targets_economy,
    reactions_combat,
)
from src.core.hooks.factions import firmament as fm
from src.core.hooks.technologies_combat import GRAVITY_DRIVE_ALIAS
from src.core.registry import StaticDataRegistry
from tests.pax_kit import bound_registry
from tests.test_pax_ruling_coverage import pax_ruling

TYRANT = "tyrantslament"
ORBITAL = "plenaryorbital"
TYRANT_RELIC = "absol_tyrantslament"
ORBITAL_RELIC = "absol_plenaryorbital"
SCAR_TILE = "114"  # Entropic Scar (no planets)
PLAIN_TILE = "18"


# --- helpers ----------------------------------------------------------------------------------


def _line_grid(specs: list[tuple[str, str, set[str]]]) -> HexGrid:
    """A real-position ring: 000 is the centre, 101..106 ring 1, 201.. ring 2."""
    grid = HexGrid()
    for position, system_id, anomalies in specs:
        grid.place_system(position, system_id, anomalies=anomalies)
    grid.build_edges()
    return grid


def _movement_state(from_pos: str, base_type: str) -> GameState:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        players={"p1": PlayerState(player_id="p1", color="red", faction="sol")},
        systems={
            from_pos: SystemState(
                position=from_pos, system_id="x",
                space_units={"p1": {base_type: 1}},
            )
        },
    )
    state.players["p1"].relics = [TYRANT_RELIC]
    return state


def _base_state(registry: StaticDataRegistry) -> GameState:
    """p1 controls tile 107 (Sol), p2 the tile 01 (Arborec); both fleets in 000."""
    p1_planets = list(registry.systems["107"].planets)
    p2_planets = list(registry.systems["01"].planets)
    p1_system = SystemState(position="000", system_id="107")
    for planet in p1_planets:
        p1_system.planet_owners[planet] = "p1"
    p2_system = SystemState(position="001", system_id="01")
    for planet in p2_planets:
        p2_system.planet_owners[planet] = "p2"
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="arborec"),
        },
        systems={"000": p1_system, "001": p2_system},
    )
    state.players["p1"].controlled_planets = p1_planets
    state.players["p2"].controlled_planets = p2_planets
    return state


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    return StaticDataRegistry()


def _tyrant_state(registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = [TYRANT_RELIC]
    state.systems["000"].space_units["p1"] = {TYRANT: 1, "destroyer": 1}
    return state


def _orbital_state(registry: StaticDataRegistry) -> tuple[GameState, str]:
    state = _base_state(registry)
    state.players["p1"].relics = [ORBITAL_RELIC]
    planet = next(iter(state.systems["000"].planet_owners))
    state.systems["000"].planet_units[planet] = {"p1": {ORBITAL: 1}}
    return state, planet


def _space_combat(
    registry: StaticDataRegistry,
    *,
    step: CombatStep = CombatStep.ROLL,
    pending_hits: dict[str, int] | None = None,
    card_hits: dict[str, int] | None = None,
) -> GameState:
    state = _tyrant_state(registry)
    state.active_system = "000"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.systems["000"].space_units["p2"] = {"cruiser": 1}
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p2", defender="p1", step=step,
        pending_hits=dict(pending_hits or {}), card_hits=dict(card_hits or {}),
    )
    return state


# --- anomalies (Tyrant's Lament only) ---------------------------------------------------------


def test_tyrant_enters_a_supernova_control_ship_does_not(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid([("000", "18", {"SUPERNOVA"}), ("101", "20", set())])
    with bound_registry(pax_registry):
        ok, _ = movement.can_move(
            _movement_state("101", TYRANT), grid, pax_registry, "101", TYRANT, "p1"
        )
        assert ok
        ok, _ = movement.can_move(
            _movement_state("101", "destroyer"), grid, pax_registry, "101", "destroyer", "p1"
        )
        assert not ok


def test_tyrant_crosses_an_asteroid_field_control_ship_does_not(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid([("000", "18", {"ASTEROID_FIELD"}), ("101", "20", set())])
    with bound_registry(pax_registry):
        ok, _ = movement.can_move(
            _movement_state("101", TYRANT), grid, pax_registry, "101", TYRANT, "p1"
        )
        assert ok
        ok, _ = movement.can_move(
            _movement_state("101", "destroyer"), grid, pax_registry, "101", "destroyer", "p1"
        )
        assert not ok


def test_tyrant_passes_through_a_supernova_control_ship_does_not(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid(
        [("000", "18", set()), ("101", "20", {"SUPERNOVA"}), ("201", "21", set())]
    )
    with bound_registry(pax_registry):
        ok, _ = movement.can_move(
            _movement_state("201", TYRANT), grid, pax_registry, "201", TYRANT, "p1"
        )
        assert ok
        ok, _ = movement.can_move(
            _movement_state("201", "destroyer"), grid, pax_registry, "201", "destroyer", "p1"
        )
        assert not ok


def test_tyrant_starting_in_a_nebula_keeps_its_move_value(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid(
        [("000", "18", set()), ("101", "20", set()), ("201", "21", {"NEBULA"})]
    )
    with bound_registry(pax_registry):
        ok, _ = movement.can_move(
            _movement_state("201", TYRANT), grid, pax_registry, "201", TYRANT, "p1"
        )
        assert ok
        ok, reason = movement.can_move(
            _movement_state("201", "destroyer"), grid, pax_registry, "201", "destroyer", "p1"
        )
        assert not ok and "moveValue 1" in reason


def test_tyrant_ignores_gravity_rift_bonus_and_rolls(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid(
        [("000", "18", set()), ("101", "20", {"GRAVITY_RIFT"}), ("201", "21", set())]
    )
    state = _movement_state("201", TYRANT)
    route = ["201", "101", "000"]
    with bound_registry(pax_registry):
        assert movement.rift_bonus(state, grid, route, "p1", TYRANT) == 0
        assert movement.rift_bonus(state, grid, route, "p1", "destroyer") == 1
        destroyer_losses: dict[str, int] = {}
        for seed in range(200):
            state.rng_seed = seed
            assert movement.roll_rift_exit(state, "p1", {TYRANT: 5}, "101") == {}
            destroyer_losses = movement.roll_rift_exit(state, "p1", {"destroyer": 5}, "101")
            if destroyer_losses:
                break
        assert destroyer_losses  # the rift still removes ordinary ships


# --- mixed fleet: the Tyrant's immunity does not carry other ships ----------------------------


def test_mixed_fleet_cannot_take_the_tyrant_route(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid(
        [("000", "18", set()), ("101", "20", {"SUPERNOVA"}), ("201", "21", set())]
    )
    state = _movement_state("201", TYRANT)
    state.systems["201"].space_units["p1"] = {TYRANT: 1, "destroyer": 1}
    with bound_registry(pax_registry):
        assert movement.can_move(
            state, grid, pax_registry, "201", TYRANT, "p1",
            route=["201", "101", "000"],
        )[0]
        assert not movement.can_move(
            state, grid, pax_registry, "201", "destroyer", "p1",
            route=["201", "101", "000"],
        )[0]


def test_route_preview_never_offers_the_tyrant_route_to_a_mixed_fleet(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid(
        [("000", "18", set()), ("101", "20", {"SUPERNOVA"}), ("201", "21", set())]
    )
    mixed = _movement_state("201", TYRANT)
    mixed.systems["201"].space_units["p1"] = {TYRANT: 1, "destroyer": 1}
    alone = _movement_state("201", TYRANT)
    with bound_registry(pax_registry):
        assert movement_route.route_report(
            mixed, grid, pax_registry, "201", [], "p1"
        ).route is None
        assert movement_route.route_report(
            alone, grid, pax_registry, "201", [], "p1"
        ).route == ["201", "101", "000"]
    with bound_registry(pax_registry):
        with pytest.raises(ValueError):
            movement.move_fleet(
                mixed, grid, pax_registry, "201", {TYRANT: 1, "destroyer": 1}, {}, "p1",
                route=["201", "101", "000"],
            )


# --- action cards (both relics) ---------------------------------------------------------------


def test_direct_hit_immunity_comes_from_the_general_action_card_immunity(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _tyrant_state(pax_registry)
    with bound_registry(pax_registry):
        assert reactions_combat._direct_hit_immune(state, "p1", TYRANT)  # noqa: SLF001
        assert not reactions_combat._direct_hit_immune(
            state, "p1", "destroyer"
        )  # noqa: SLF001


def test_lucky_shot_cannot_pick_the_tyrant(pax_registry: StaticDataRegistry) -> None:
    state = _tyrant_state(pax_registry)
    state.systems["000"].space_units["p2"] = {"dreadnought": 1}
    with bound_registry(pax_registry):
        (choice,) = action_card_inputs.lucky_inputs(state, pax_registry, "p1")
    picked = {option["value"]["base_type"] for option in choice["options"]}
    assert "dreadnought" in picked
    assert TYRANT not in picked
    with bound_registry(pax_registry):
        assert unit_immunity.immune_to_action_card(state, "p1", TYRANT, "p1")
        assert unit_immunity.immune_to_action_card(state, "p1", TYRANT, "p2")


def test_scuttle_cannot_pick_the_tyrant(pax_registry: StaticDataRegistry) -> None:
    from src.core.hooks import action_cards_units

    state = _tyrant_state(pax_registry)
    with bound_registry(pax_registry):
        (choice,) = action_card_inputs.scuttle_inputs(state, pax_registry, "p1")
        picked = {option["value"]["base_type"] for option in choice["options"]}
        assert TYRANT not in picked
        assert "destroyer" in picked
        with pytest.raises(ValueError):
            action_cards_units.scuttle(
                state, pax_registry, "p1",
                {"ships": [{"position": "000", "base_type": TYRANT}]},
            )


def _assign_window(state: GameState) -> GameState:
    return timing.open_window(
        state, WindowType.COMBAT_ASSIGN_HITS, ["p1"], context={"position": "000"}
    )


def test_card_hits_cannot_be_assigned_to_the_tyrant(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _space_combat(
        pax_registry, step=CombatStep.ASSIGN, pending_hits={"p1": 2}, card_hits={"p1": 2}
    )
    with bound_registry(pax_registry):
        assert battle_units.required_hits(state, HexGrid(), pax_registry, "p1") == 1
        state = _assign_window(state)
        with pytest.raises(ValueError, match="immune to action cards"):
            battle.assign_combat_hits(
                state, HexGrid(), pax_registry, "p1",
                sustain={}, destroy={TYRANT: 1}, destroy_damaged={},
            )


def test_one_dice_hit_and_one_card_hit_may_use_the_tyrant_for_the_dice_hit(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _space_combat(
        pax_registry, step=CombatStep.ASSIGN, pending_hits={"p1": 2}, card_hits={"p1": 1}
    )
    with bound_registry(pax_registry):
        # 1 dice hit + 1 card hit: total capacity 2, the card part can only use the destroyer.
        assert battle_units.required_hits(state, HexGrid(), pax_registry, "p1") == 2
        windowed = _assign_window(state)
        after = battle.assign_combat_hits(
            windowed, HexGrid(), pax_registry, "p1",
            sustain={TYRANT: 1}, destroy={"destroyer": 1}, destroy_damaged={},
        )
    assert after.systems["000"].space_units["p1"].get(TYRANT) == 1
    assert after.systems["000"].damaged_units.get("space", {}).get("p1", {}).get(TYRANT) == 1
    assert after.systems["000"].space_units["p1"].get("destroyer", 0) == 0


def test_card_hit_cannot_cancel_sustain_for_the_tyrant(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _space_combat(
        pax_registry, step=CombatStep.ASSIGN, pending_hits={"p1": 1}, card_hits={"p1": 1}
    )
    with bound_registry(pax_registry):
        windowed = _assign_window(state)
        with pytest.raises(ValueError, match="immune to action cards"):
            battle.sustain_one(windowed, HexGrid(), pax_registry, "p1", TYRANT)


def test_ordinary_combat_hits_still_reach_the_tyrant(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _space_combat(
        pax_registry, step=CombatStep.ASSIGN, pending_hits={"p1": 2}
    )
    with bound_registry(pax_registry):
        assignable = {
            unit.base_type
            for unit in battle_units.assign_units(state, HexGrid(), pax_registry, "p1")
        }
        assert TYRANT in assignable


def test_reflective_shielding_end_to_end_marks_card_hits(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _space_combat(pax_registry, step=CombatStep.ASSIGN)
    state.systems["000"].space_units["p1"] = {TYRANT: 1, "destroyer": 1}
    state.systems["000"].space_units["p2"] = {"cruiser": 1}
    combat = state.active_combat
    assert combat is not None
    # p2's cruiser used SUSTAIN DAMAGE; Reflective Shielding produces 2 hits against p1 (Tyrant).
    combat.sustained_ships = [{"player": "p2", "base_type": "cruiser", "count": 1}]
    params = {reaction_cards.WINDOW_KEY: {"ctx": {"base_type": "cruiser"}}}
    with bound_registry(pax_registry):
        reactions_combat.reflective_shielding(state, pax_registry, "p2", params)
    combat = state.active_combat
    assert combat is not None
    assert combat.pending_hits["p1"] == 2
    assert combat.card_hits["p1"] == 2
    with bound_registry(pax_registry):
        # Only the destroyer can cover the card's hits; the Tyrant is not a card target.
        assert battle_units.required_hits(state, HexGrid(), pax_registry, "p1") == 1


def test_waylay_end_to_end_marks_afb_hits_as_card_hits(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _space_combat(pax_registry, step=CombatStep.AFB)
    state.systems["000"].space_units["p1"] = {"destroyer": 4}
    state.systems["000"].space_units["p2"] = {TYRANT: 1, "fighter": 1}
    with bound_registry(pax_registry):
        reactions_combat.waylay(state, pax_registry, "p1", {})
    combat = None
    with bound_registry(pax_registry):
        for seed in range(200):
            state.rng_seed = seed
            after = battle.resolve_afb(state.clone(), HexGrid(), pax_registry)
            combat = after.active_combat
            if combat is not None and combat.card_hits.get("p2", 0) > 0:
                break
    assert combat is not None and combat.card_hits["p2"] > 0


# --- the owner's abilities and technologies (Tyrant's Lament) --------------------------------


def test_owner_movement_tech_skips_the_tyrant_but_not_other_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid([("000", "18", set()), ("101", "20", set())])
    state = _movement_state("101", TYRANT)
    state.players["p1"].technologies = [GRAVITY_DRIVE_ALIAS]
    with bound_registry(pax_registry):
        tyrant = movement._effective_move_value(  # noqa: SLF001
            state, grid, pax_registry, "101", TYRANT, "p1", boost=True, tempesta=False
        )
        destroyer = movement._effective_move_value(  # noqa: SLF001
            state, grid, pax_registry, "101", "destroyer", "p1", boost=True, tempesta=False
        )
    assert tyrant == 2  # printed move value, Gravity Drive +1 skipped
    assert destroyer == 3  # move 2 + Gravity Drive


def test_owner_roll_bonus_skips_the_tyrant_but_an_opponents_applies(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _tyrant_state(pax_registry)
    state.systems["000"].space_units["p2"] = {"destroyer": 1}
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2",
    )
    with bound_registry(pax_registry), rules_hooks.temporary_hooks():
        rules_hooks.register(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER,
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol"),
            rules_hooks.HookKind.MODIFY,
        )(lambda _state, _player_id, _ctx: 1)
        rules_hooks.register(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER,
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "arborec"),
            rules_hooks.HookKind.MODIFY,
        )(lambda _state, _player_id, _ctx: 1)
        own = {
            unit.base_type: unit.modifier
            for unit in battle_units.side_units(state, HexGrid(), pax_registry, "p1")
        }
        opponent = {
            unit.base_type: unit.modifier
            for unit in battle_units.side_units(state, HexGrid(), pax_registry, "p2")
        }
    assert own[TYRANT] == 0  # the owner's faction ability does not apply
    assert own["destroyer"] == 1
    assert opponent["destroyer"] == 1  # another player's ability applies normally


def test_non_owner_sources_still_apply_to_the_tyrant(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import active_effects
    from src.core.game_events import Duration

    state = _tyrant_state(pax_registry)
    state.systems["000"].space_units["p2"] = {"destroyer": 1}
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2",
    )
    active_effects.add_effect(state, "test:bonus", Duration.COMBAT, owner="p1")
    with bound_registry(pax_registry), rules_hooks.temporary_hooks():
        rules_hooks.register(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER,
            rules_hooks.HookSource(rules_hooks.SOURCE_EFFECT, "test:bonus"),
            rules_hooks.HookKind.MODIFY,
        )(lambda _state, _player_id, _ctx: 1)
        own = {
            unit.base_type: unit.modifier
            for unit in battle_units.side_units(state, HexGrid(), pax_registry, "p1")
        }
    assert own[TYRANT] == 1  # a lasting effect is not a faction ability/technology
    assert own["destroyer"] == 1


def test_owner_unit_sources_are_faction_and_technology_only() -> None:
    # The card text is literal: leaders and breakthroughs are neither faction abilities nor
    # technologies, so they apply to the Tyrant normally (R67 §67.11a).
    assert rules_hooks.OWNER_UNIT_SOURCES == {
        rules_hooks.SOURCE_FACTION, rules_hooks.SOURCE_TECHNOLOGY,
    }


def test_tyrant_keeps_sustain_damage_in_an_entropic_scar(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _space_combat(pax_registry)
    state.systems["000"] = SystemState(
        position="000", system_id=SCAR_TILE,
        space_units={"p1": {TYRANT: 1, "destroyer": 1}, "p2": {"cruiser": 1}},
    )
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p2", defender="p1",
    )
    with bound_registry(pax_registry):
        units = {
            unit.base_type: unit
            for unit in battle_units.side_units(state, HexGrid(), pax_registry, "p1")
        }
    assert units[TYRANT].sustain is True
    assert units["destroyer"].sustain is False


# --- retreat: an all-Tyrant fleet may go where a mixed fleet may not --------------------------


def _retreat_state(registry: StaticDataRegistry, *, mixed: bool) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = [TYRANT_RELIC]
    state.systems["000"].space_units["p1"] = (
        {TYRANT: 1, "destroyer": 1} if mixed else {TYRANT: 1}
    )
    state.systems["000"].space_units["p2"] = {"cruiser": 1}
    state.systems["101"] = SystemState(
        position="101", system_id="20", space_units={"p1": {"destroyer": 1}}
    )
    state.active_system = "000"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p2", defender="p1",
        step=CombatStep.ANNOUNCE,
    )
    return timing.open_window(
        state, WindowType.COMBAT_RETREAT, ["p1"], context={"position": "000"}
    )


def test_all_tyrant_fleet_may_announce_a_retreat_into_a_supernova(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid([("000", "18", set()), ("101", "20", {"SUPERNOVA"})])
    state = _retreat_state(pax_registry, mixed=False)
    with bound_registry(pax_registry):
        after = battle.announce_retreat(
            state, grid, "p1", announce=True, registry=pax_registry
        )
    assert after.active_combat is not None
    assert "p1" in after.active_combat.retreating


def test_mixed_fleet_cannot_announce_a_retreat_into_a_supernova(
    pax_registry: StaticDataRegistry,
) -> None:
    grid = _line_grid([("000", "18", set()), ("101", "20", {"SUPERNOVA"})])
    state = _retreat_state(pax_registry, mixed=True)
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="no eligible system"):
            battle.announce_retreat(
                state, grid, "p1", announce=True, registry=pax_registry
            )


# --- Plenary Orbital --------------------------------------------------------------------------


def test_plenary_is_immune_only_to_opponents_action_cards(
    pax_registry: StaticDataRegistry,
) -> None:
    state, _planet = _orbital_state(pax_registry)
    with bound_registry(pax_registry):
        assert unit_immunity.immune_to_action_card(state, "p1", ORBITAL, "p2")
        assert not unit_immunity.immune_to_action_card(state, "p1", ORBITAL, "p1")
        assert not unit_immunity.immune_to_anomaly(state, "p1", ORBITAL)


def test_plenary_planet_is_a_reactor_meltdown_candidate_but_the_card_is_stopped(
    pax_registry: StaticDataRegistry,
) -> None:
    state, planet = _orbital_state(pax_registry)
    with bound_registry(pax_registry):
        # A space dock is identified by the catalog, so the Plenary is a real target candidate.
        assert (planet, "p1") in card_targets_economy.meltdown_targets(
            state, pax_registry, "p2"
        )
        with pytest.raises(ValueError, match="cannot be affected"):
            action_cards_economy.reactor_meltdown(
                state, pax_registry, "p2", {"planet": planet, "owner": "p1"}
            )
    assert state.systems["000"].planet_units[planet]["p1"].get(ORBITAL) == 1
    assert ORBITAL_RELIC in state.players["p1"].relics


def test_reactor_meltdown_destroys_the_plain_dock_but_not_the_plenary(
    pax_registry: StaticDataRegistry,
) -> None:
    state, planet = _orbital_state(pax_registry)
    system = state.systems["000"]
    system.planet_units[planet]["p1"]["spacedock"] = 1
    with bound_registry(pax_registry):
        action_cards_economy.reactor_meltdown(
            state, pax_registry, "p2", {"planet": planet, "owner": "p1"}
        )
    assert system.planet_units[planet]["p1"].get("spacedock", 0) == 0
    assert system.planet_units[planet]["p1"].get(ORBITAL) == 1


def test_owner_card_effect_on_the_plenary_planet_resolves(
    pax_registry: StaticDataRegistry,
) -> None:
    state, planet = _orbital_state(pax_registry)
    state.systems["000"].planet_units[planet]["p1"]["pds"] = 1
    with bound_registry(pax_registry):
        assert not unit_immunity.immune_to_action_card(state, "p1", ORBITAL, "p1")
        action_cards_units.cripple_defenses(
            state, pax_registry, "p1", {"planet": planet}
        )
    assert state.systems["000"].planet_units[planet]["p1"].get("pds", 0) == 0
    assert state.systems["000"].planet_units[planet]["p1"].get(ORBITAL) == 1


def test_uprising_on_the_plenary_planet_leaves_the_orbital(
    pax_registry: StaticDataRegistry,
) -> None:
    state, planet = _orbital_state(pax_registry)
    with bound_registry(pax_registry):
        action_cards_economy.uprising(state, pax_registry, "p2", {"planet": planet})
    assert planet in state.players["p1"].exhausted_planets
    assert state.systems["000"].planet_units[planet]["p1"].get(ORBITAL) == 1


# --- official game unchanged ------------------------------------------------------------------


def test_official_game_has_no_unit_immunity(official: StaticDataRegistry) -> None:
    state = _tyrant_state(official)
    with bound_registry(official):
        assert not unit_immunity.immune_to_action_card(state, "p1", TYRANT)
        assert not unit_immunity.immune_to_anomaly(state, "p1", TYRANT)
        assert not unit_immunity.immune_to_action_card(state, "p1", ORBITAL, "p2")
        assert not reactions_combat._direct_hit_immune(state, "p1", TYRANT)  # noqa: SLF001


def test_official_game_supernova_still_blocks(official: StaticDataRegistry) -> None:
    grid = _line_grid([("000", "18", {"SUPERNOVA"}), ("101", "20", set())])
    with bound_registry(official):
        ok, _ = movement.can_move(
            _movement_state("101", TYRANT), grid, official, "101", TYRANT, "p1"
        )
    assert not ok


def test_unit_immunity_is_false_for_an_unknown_unit(pax_registry: StaticDataRegistry) -> None:
    state = _tyrant_state(pax_registry)
    with bound_registry(pax_registry):
        assert not unit_immunity.immune_to_action_card(state, "p1", "")
        assert not unit_immunity.immune_to_action_card(state, "p9", TYRANT)


# --- plots are faction abilities (T-0186) -----------------------------------------------------


def _plot_state(registry: StaticDataRegistry, plot: str, puppet: str = "p2") -> GameState:
    """p1 = the Obsidian with ``plot`` facedown in play and ``puppet``'s control token on it."""
    state = _base_state(registry)
    state.players["p1"].faction = fm.OBSIDIAN
    state.players["p1"].private.plot_hand = [plot]
    plots.place(state, "p1", plot, puppet)
    return state


def _reveal_plots(state: GameState) -> None:
    """The Blade's Orchestra: the Obsidian comes into play, flips its plots, clauses resolve."""
    triggers.fire(
        state, GameEvent.FACTION_IN_PLAY, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "faction": fm.OBSIDIAN, "previous": fm.FACTION,
             "position": "000"},
    )


def _offered_values(
    state: GameState, registry: StaticDataRegistry, offer: PendingOffer
) -> set[str]:
    view = offers.offer_view(state, registry, offer)
    return {
        str(option["value"])
        for choice in view["inputs"]
        for option in choice["options"]
    }


def test_tyrant_is_immune_to_plots_of_every_player(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _tyrant_state(pax_registry)
    with bound_registry(pax_registry):
        assert unit_immunity.immune_to_faction_ability(state, "p1", TYRANT, "p2")
        assert unit_immunity.immune_to_faction_ability(state, "p1", TYRANT, "p1")
        assert not unit_immunity.immune_to_faction_ability(state, "p1", "destroyer", "p2")


def test_plenary_refuses_an_opponents_faction_ability_and_allows_its_owner(
    pax_registry: StaticDataRegistry,
) -> None:
    state, _planet = _orbital_state(pax_registry)
    with bound_registry(pax_registry):
        assert unit_immunity.immune_to_faction_ability(state, "p1", ORBITAL, "p2")
        assert not unit_immunity.immune_to_faction_ability(state, "p1", ORBITAL, "p1")
        # A source with no known player is read as an opponent's (the safe reading).
        assert unit_immunity.immune_to_faction_ability(state, "p1", ORBITAL)


def test_assail_does_not_offer_the_tyrant_type(pax_registry: StaticDataRegistry) -> None:
    state = _plot_state(pax_registry, fm.ASSAIL)
    state.players["p2"].relics = [TYRANT_RELIC]
    state.systems["000"].space_units["p2"] = {TYRANT: 1, "destroyer": 2}
    with bound_registry(pax_registry):
        _reveal_plots(state)
        offer = next(o for o in triggers.offers_for(state, "p1") if "Assail" in o.label)
        assert _offered_values(state, pax_registry, offer) == {"destroyer"}
        with pytest.raises(ValueError):
            triggers.accept_offer(state, "p1", offer.id, {"ship_type": TYRANT})


def test_siphon_cannot_take_a_relic_unit_card(pax_registry: StaticDataRegistry) -> None:
    state = _plot_state(pax_registry, fm.SIPHON)
    state.players["p2"].relics = [ORBITAL_RELIC, TYRANT_RELIC, "quantumcore"]
    with bound_registry(pax_registry):
        _reveal_plots(state)
        offer = next(o for o in triggers.offers_for(state, "p1") if "Siphon" in o.label)
        assert _offered_values(state, pax_registry, offer) == {"quantumcore"}
        with pytest.raises(ValueError):
            triggers.accept_offer(state, "p1", offer.id, {"relic": ORBITAL_RELIC})
        with pytest.raises(ValueError):
            triggers.accept_offer(state, "p1", offer.id, {"relic": TYRANT_RELIC})
        after = triggers.accept_offer(state, "p1", offer.id, {"relic": "quantumcore"})
    assert "quantumcore" in after.players["p1"].relics
    assert ORBITAL_RELIC in after.players["p2"].relics
    assert TYRANT_RELIC in after.players["p2"].relics


def test_seethe_capture_never_takes_the_tyrant(pax_registry: StaticDataRegistry) -> None:
    """Seethe is a plot too: its combat capture permits nothing for a relic unit."""
    state = _plot_state(pax_registry, fm.SEETHE)
    state.players["p2"].relics = [TYRANT_RELIC]
    state.systems["000"].space_units["p2"] = {TYRANT: 1, "cruiser": 1}
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p2", defender="p1",
    )
    with bound_registry(pax_registry):
        _reveal_plots(state)
        assert not rules_hooks.permits(
            rules_hooks.POINT_CAPTURE_DESTROYED, state, "p1",
            {"player": "p2", "base_type": TYRANT, "position": "000"},
        )
        assert rules_hooks.permits(
            rules_hooks.POINT_CAPTURE_DESTROYED, state, "p1",
            {"player": "p2", "base_type": "cruiser", "position": "000"},
        )


# --- T-0385: C_relics the-codex ... the-syncretone (PAX ruling points) -------------------------
# Every test below runs on the PAX content set (``pax_registry`` bound) through the real core
# path; an official-set proof alone would not cover a PAX point.


def _pax_base(registry: StaticDataRegistry, held: list[str]) -> GameState:
    """``_base_state`` in a PAX game: p1 (active) holds ``held``, both hands empty."""
    state = _base_state(registry)
    state.decks.content_set = variants.PAX
    state.players["p1"].relics = list(held)
    for planet in state.systems["000"].planet_owners:
        state.systems["000"].planet_units[planet] = {"p1": {"infantry": 1}}
    return state


def _action_deck(registry: StaticDataRegistry, count: int) -> list[str]:
    from src.core.objectives import deck_card_ids

    return deck_card_ids(registry, "action_card")[:count]


def _accept_labelled(state: GameState, player: str, label_fragment: str) -> GameState:
    offer = next(o for o in state.pending_offers if label_fragment.lower() in o.label.lower())
    return triggers.accept_offer(state, player, offer.id, {})


# --- The Codex ----------------------------------------------------------------------------------


@pax_ruling("C_relics/the-codex/1")
def test_codex_empty_deck_is_reshuffled_from_the_discard_at_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """With zero cards in the deck the discard becomes the new deck immediately: the Codex
    ACTION reshuffles first, so nothing is left in the discard pile to take."""
    from src.core.hooks import relics_actions as relics_actions_hooks

    state = _pax_base(pax_registry, ["codex"])
    discard = _action_deck(pax_registry, 4)
    state.decks.action_card_deck = []
    state.decks.action_card_discard = list(discard)
    with bound_registry(pax_registry):
        # The inputs already see no discard pile: it is the (new) deck now.
        assert relics_actions_hooks.codex_inputs(state, pax_registry, "p1")[0]["options"] == []
        with pytest.raises(ValueError, match="not in the action card discard pile"):
            relics_actions_hooks.codex(state, pax_registry, "p1", {"cards": [discard[0]]})
        assert sorted(state.decks.action_card_deck) == sorted(discard)
        assert state.decks.action_card_discard == []
        # A non-empty deck is untouched (no reshuffle while cards remain).
        other = _pax_base(pax_registry, ["codex"])
        other.decks.action_card_deck = [discard[0]]
        other.decks.action_card_discard = [discard[1]]
        card_draw.reshuffle_action_deck_if_empty(other)
        assert other.decks.action_card_deck == [discard[0]]
        assert other.decks.action_card_discard == [discard[1]]


@pax_ruling("C_relics/the-codex/2")
def test_codex_discard_pile_is_public_to_every_player(pax_registry: StaticDataRegistry) -> None:
    """Which cards the Codex takes is public knowledge: another player gets the very same
    discard-pile options (built for any viewer), not a private view."""
    from src.core.hooks import relics_actions as relics_actions_hooks

    state = _pax_base(pax_registry, ["codex"])
    discard = _action_deck(pax_registry, 4)
    state.decks.action_card_deck = _action_deck(pax_registry, 6)[4:]
    state.decks.action_card_discard = list(discard)
    with bound_registry(pax_registry):
        own = [o["value"] for o in relics_actions_hooks.codex_inputs(
            state, pax_registry, "p1")[0]["options"]]
        other = [o["value"] for o in relics_actions_hooks.codex_inputs(
            state, pax_registry, "p2")[0]["options"]]
    assert own == discard
    assert other == discard


@pax_ruling("C_relics/the-codex/3")
def test_codex_end_of_turn_draws_only_as_many_as_discarded(
    pax_registry: StaticDataRegistry,
) -> None:
    """The end-of-turn exchange discards up to 3 and draws the same number: a 2-card hand
    discards 2 and draws 2 (the smaller draw), never 3."""
    from src.core.hooks import relics_actions as relics_actions_hooks

    state = _pax_base(pax_registry, ["codex"])
    hand = _action_deck(pax_registry, 2)
    deck = _action_deck(pax_registry, 8)[2:]
    state.players["p1"].private.action_cards = list(hand)
    state.decks.action_card_deck = list(deck)
    state.decks.action_card_discard = []
    with bound_registry(pax_registry):
        inputs = relics_actions_hooks.codex_end_inputs(state, pax_registry, "p1", {})
        assert inputs[0]["max"] == 2
        relics_actions_hooks.codex_end_of_turn(
            state, "p1", {"params": {"cards": list(hand)}}
        )
    assert state.players["p1"].private.action_cards == deck[:2]
    assert state.players["p1"].exhausted_relics == ["codex"]
    assert sorted(state.decks.action_card_discard) == sorted(hand)


@pax_ruling("C_relics/the-codex/4")
def test_codex_end_of_turn_draw_after_discard_can_return_a_discarded_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """The draw happens after the discards, so when the empty deck reshuffles the discard
    pile, a card discarded by this very exchange can be drawn straight back."""
    from src.core.hooks import relics_actions as relics_actions_hooks

    hand = _action_deck(pax_registry, 3)
    found: GameState | None = None
    for seed in range(200):
        state = _pax_base(pax_registry, ["codex"])
        state.rng_seed = seed
        state.players["p1"].private.action_cards = [hand[0], hand[1]]
        state.decks.action_card_deck = []
        state.decks.action_card_discard = [hand[2]]
        with bound_registry(pax_registry):
            relics_actions_hooks.codex_end_of_turn(
                state, "p1", {"params": {"cards": [hand[0], hand[1]]}}
            )
        if hand[0] in state.players["p1"].private.action_cards:
            found = state
            break
    assert found is not None  # some seed draws a just-discarded card back
    drawn = found.players["p1"].private.action_cards
    assert len(drawn) == 2
    assert set(drawn) <= set(hand)  # device: only the reshuffled pile held these three


# --- The Crown of Emphidia ----------------------------------------------------------------------


def _emphidia_state(registry: StaticDataRegistry) -> GameState:
    state = _pax_base(registry, ["emphidia"])
    state.active_system = "000"
    return state


@pax_ruling("C_relics/the-crown-of-emphidia/1")
def test_emphidia_offers_only_trait_planets(pax_registry: StaticDataRegistry) -> None:
    """Only planets with a trait can be explored: a controlled planet with units but no
    trait, in the same active system, is not offered (and is refused directly)."""
    from src.core.hooks import relics_events

    # Find (through the registry data) a system holding both kinds of planet.
    mixed: tuple[str, str, str] | None = None
    for system_id, system in sorted(pax_registry.systems.items()):
        traited = next(
            (p for p in system.planets if exploration.planet_traits(pax_registry, p)), None
        )
        plain = next(
            (p for p in system.planets if not exploration.planet_traits(pax_registry, p)), None
        )
        if traited is not None and plain is not None:
            mixed = (system_id, traited, plain)
            break
    assert mixed is not None
    system_id, traited, plain = mixed
    state = _emphidia_state(pax_registry)
    state.systems = {
        "000": SystemState(
            position="000", system_id=system_id,
            planet_owners={traited: "p1", plain: "p1"},
            planet_units={traited: {"p1": {"infantry": 1}}, plain: {"p1": {"infantry": 1}}},
        )
    }
    state.players["p1"].controlled_planets = [traited, plain]
    with bound_registry(pax_registry):
        assert relics_events._pax_emphidia_planets(state, pax_registry, "p1") == [traited]  # noqa: SLF001
        with pytest.raises(ValueError, match="Choose a planet you control"):
            relics_events.emphidia_explore_pax(state, "p1", {"params": {"planet": plain}})


@pax_ruling("C_relics/the-crown-of-emphidia/2")
def test_emphidia_explore_is_offered_after_every_tactical_action(
    pax_registry: StaticDataRegistry,
) -> None:
    """The PAX card does not exhaust: after accepting one explore offer the relic is still
    ready and the next tactical action offers the explore again."""
    state = _emphidia_state(pax_registry)
    planet = sorted(state.systems["000"].planet_owners)[0]
    assert exploration.explorable(pax_registry, planet, state)
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.TACTICAL_ACTION, Moment.END, subject="p1",
            ctx={"player": "p1", "position": "000"},
        )
        offer = next(o for o in state.pending_offers if "Crown of Emphidia" in o.label)
        after_first = triggers.accept_offer(state, "p1", offer.id, {"planet": planet})
        assert "emphidia" not in after_first.players["p1"].exhausted_relics
        assert "emphidia" in after_first.players["p1"].relics
        # A second tactical action (exploration still open) offers it again.
        triggers.fire(
            after_first, GameEvent.TACTICAL_ACTION, Moment.END, subject="p1",
            ctx={"player": "p1", "position": "000"},
        )
        assert [o.label for o in after_first.pending_offers if "Emphidia" in o.label]


@pax_ruling("C_relics/the-crown-of-emphidia/3")
def test_emphidia_offered_when_the_tactical_action_ends_in_retreat_or_loss(
    pax_registry: StaticDataRegistry,
) -> None:
    """Running the real tactical-action end (the path a retreat or a lost combat also takes
    through ``end_tactical_action``) still offers the explore once the action has ended."""
    state = _emphidia_state(pax_registry)
    # A lost space combat: the active combat is done, the fleet retreated/stood no chance.
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2", step=CombatStep.DONE,
        retreating=["p1"],
    )
    with bound_registry(pax_registry):
        ended = tactical.end_tactical_action(state)
    assert ended.active_system is None
    assert any("Crown of Emphidia" in o.label for o in ended.pending_offers)


@pax_ruling("C_relics/the-crown-of-emphidia/4")
def test_emphidia_tomb_purge_is_at_the_start_of_the_status_phase(
    pax_registry: StaticDataRegistry,
) -> None:
    """The PAX Tomb purge fires at the START of the status phase (before objectives are
    scored), not at the end: START offers it, END does not, accepting pays the point."""
    state = _emphidia_state(pax_registry)
    state.phase = Phase.STATUS
    planet = sorted(state.systems["000"].planet_owners)[0]
    state.planet_attachments[planet] = ["toe"]
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.PHASE, Moment.START, subject="p1",
            ctx={"player": "p1", "phase": "status"},
        )
        offers = [o for o in state.pending_offers if "Crown of Emphidia" in o.label]
        assert [o.player_id for o in offers] == ["p1"]
        # No second offer at the END of the status phase.
        end_state = _emphidia_state(pax_registry)
        end_state.phase = Phase.STATUS
        end_state.planet_attachments[planet] = ["toe"]
        triggers.fire(
            end_state, GameEvent.PHASE, Moment.END, subject="p1",
            ctx={"player": "p1", "phase": "status"},
        )
        assert [o for o in end_state.pending_offers if "Crown of Emphidia" in o.label] == []
        accepted = triggers.accept_offer(state, "p1", offers[0].id, {})
    assert accepted.players["p1"].victory_points == 1
    assert "emphidia" in accepted.decks.purged


@pax_ruling("C_relics/the-crown-of-emphidia/5")
def test_emphidia_own_explore_can_produce_the_tomb_and_the_purge_same_round(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Tomb is a cultural exploration attachment: this relic's explore, drawing the Tomb
    from the cultural deck, attaches it — and the same relic then purges for the point at
    the start of the (same round's) status phase."""
    from src.core.hooks import relics_events

    state = _emphidia_state(pax_registry)
    cultural = next(
        p for p in sorted(state.systems["000"].planet_owners)
        if "cultural" in exploration.planet_traits(pax_registry, p, state)
    )
    state.decks.exploration_deck["cultural"] = ["toe"]
    with bound_registry(pax_registry):
        relics_events.emphidia_explore_pax(state, "p1", {"params": {"planet": cultural}})
        ex = state.exploration
        if ex is not None and ex.current is not None:
            assert ex.current.card_id == "toe"
            explored = exploration.resolve(state, pax_registry, "attach")
        else:  # T-0906: the Tomb attached itself (single no-choice option), window finished
            assert any(e["cardId"] == "toe" for e in state.exploration_outcomes)
            explored = state
        assert "toe" in explored.planet_attachments.get(cultural, [])
        assert relics_events._controls_tomb(explored, "p1", {})  # noqa: SLF001
        explored.phase = Phase.STATUS
        triggers.fire(
            explored, GameEvent.PHASE, Moment.START, subject="p1",
            ctx={"player": "p1", "phase": "status"},
        )
        offer = next(o for o in explored.pending_offers if "Crown of Emphidia" in o.label)
        accepted = triggers.accept_offer(explored, "p1", offer.id, {})
    assert accepted.players["p1"].victory_points == 1
    assert "emphidia" in accepted.decks.purged
    assert not accepted.players["p1"].relics


# --- The Crown of Thalnos (PAX) -------------------------------------------------------------------


def _thalnos_state(
    registry: StaticDataRegistry,
    *,
    own: dict[str, int],
    theirs: dict[str, int],
    planet_units: dict[str, int] | None = None,
) -> GameState:
    """Pre-combat PAX space fight in 000; p1 (carrier fleet ``own``) holds the Crown."""
    state = _pax_base(registry, ["thalnos"])
    state.active_system = "000"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.systems["000"].space_units = {"p1": dict(own), "p2": dict(theirs)}
    if planet_units:
        planet = sorted(state.systems["000"].planet_owners)[0]
        state.systems["000"].planet_units[planet] = {"p1": dict(planet_units)}
    return state


def _rolled_thalnos(
    registry: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
    state: GameState,
    *,
    dice: int,
    thalnos_dice: int,
) -> GameState:
    """Starts the combat, places ``thalnos_dice`` on the Crown, rolls with fixed dice."""
    grid = HexGrid()
    with bound_registry(registry):
        state = battle.start_combat(state, grid, registry)
        if state.pending_offers:
            state = triggers.accept_offer(
                state, "p1",
                next(o for o in state.pending_offers if "Thalnos" in o.label).id,
                {"dice": thalnos_dice},
            )
        # Clear the remaining start-of-combat offers (retreat announcements etc.).
        guard = 0
        while state.pending_offers and guard < 20:
            guard += 1
            offer = state.pending_offers[0]
            state = triggers.decline_offer(state, offer.player_id, offer.id)
        state = battle.resume_after_triggers(state, grid, registry)
        try:
            state = battle.resolve_afb(state, grid, registry)
        except ValueError:
            pass  # no AFB step pending (no fighters): roll_round goes from here
        try:
            state = battle.resume_after_triggers(state, grid, registry)
        except ValueError:
            pass
    monkeypatch.setattr(
        battle, "roll_dice", lambda st, count, sides=10: (st, [dice] * count)
    )
    with bound_registry(registry):
        return battle.roll_round(state, grid, registry)


@pax_ruling("C_relics/the-crown-of-thalnos/1")
def test_thalnos_dice_are_capped_by_ship_capacity_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """The dice limit is the capacity of your SHIPS only: a space dock and the Plenary
    Orbital on a planet in the system add no dice (they are structures, not ships)."""
    from src.core import capacity
    from src.core.hooks import relics_pax_b

    state = _thalnos_state(
        pax_registry, own={"carrier": 1}, theirs={"cruiser": 1},
        planet_units={"spacedock": 1, "plenaryorbital": 1},
    )
    state.players["p1"].relics = ["thalnos", ORBITAL_RELIC]
    state.active_combat = ActiveCombat(kind="space", position="000", attacker="p1", defender="p2")
    with bound_registry(pax_registry):
        ship_capacity = capacity.ship_capacity(state, pax_registry, "000", "p1")
        inputs = relics_pax_b.thalnos_inputs(state, pax_registry, "p1", {})
        assert inputs[0]["max"] == ship_capacity
        with pytest.raises(ValueError, match="Place between 1 and"):
            relics_pax_b.thalnos_dice(
                state, "p1", {"params": {"dice": ship_capacity + 1}}
            )
        # Removing both structures changes nothing: they add no dice.
        bare = _thalnos_state(pax_registry, own={"carrier": 1}, theirs={"cruiser": 1})
        bare.active_combat = ActiveCombat(
            kind="space", position="000", attacker="p1", defender="p2"
        )
        assert capacity.ship_capacity(bare, pax_registry, "000", "p1") == ship_capacity


@pax_ruling("C_relics/the-crown-of-thalnos/2")
def test_thalnos_is_offered_in_space_combat_only(pax_registry: StaticDataRegistry) -> None:
    """At the start of a SPACE combat the Crown is offered; a ground combat never offers it."""
    state = _thalnos_state(pax_registry, own={"carrier": 1}, theirs={"cruiser": 1})
    with bound_registry(pax_registry):
        started = battle.start_combat(state, HexGrid(), pax_registry)
        assert any("Thalnos" in o.label for o in started.pending_offers)
        # The same fleets in a ground combat in the active system: no Thalnos offer.
        ground = _thalnos_state(pax_registry, own={"carrier": 1}, theirs={"cruiser": 1})
        planet = sorted(ground.systems["000"].planet_owners)[0]
        ground.active_combat = ActiveCombat(
            kind="ground", position="000", planet=planet, attacker="p1", defender="p2",
        )
        triggers.fire(
            ground, GameEvent.COMBAT, Moment.START, subject="p1",
            ctx={"player": "p1", "kind": "ground", "position": "000"},
        )
        assert not [o for o in ground.pending_offers if "Thalnos" in o.label]


@pax_ruling("C_relics/the-crown-of-thalnos/3")
def test_thalnos_hits_may_be_assigned_to_the_tyrant(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Thalnos hits come from the relic, not from an action card: a Tyrant's Lament (immune
    to card hits, unlike under Reflective Shielding) can cover them normally."""
    state = _thalnos_state(
        pax_registry, own={"carrier": 1, TYRANT: 1}, theirs={"cruiser": 1},
    )
    state.players["p1"].relics = ["thalnos", TYRANT_RELIC]
    rolled = _rolled_thalnos(pax_registry, monkeypatch, state, dice=2, thalnos_dice=2)
    combat = rolled.active_combat
    assert combat is not None
    # Dice of 2: the Crown's two backfire hits are produced by the opponent (p2) against
    # p1, so p1 must assign 2 hits; no unit hits (carrier needs 9+, cruiser 7+).
    assert combat.pending_hits.get("p1", 0) == 2
    assert combat.card_hits.get("p1", 0) == 0
    with bound_registry(pax_registry):
        assert battle_units.required_hits(rolled, HexGrid(), pax_registry, "p1") == 2
        assigned = battle.assign_combat_hits(
            rolled, HexGrid(), pax_registry, "p1",
            sustain={TYRANT: 1}, destroy={}, destroy_damaged={TYRANT: 1},
        )
    assert assigned.systems["000"].space_units["p1"].get(TYRANT, 0) == 0


@pax_ruling("C_relics/the-crown-of-thalnos/4")
def test_thalnos_backfire_hits_can_be_cancelled_by_shields_holding(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 1-4 hits belong to the opponent and are hits produced during space combat, so
    Shields Holding cancels up to 2 of them like any other combat hits."""
    from src.core import action_cards

    state = _thalnos_state(pax_registry, own={"carrier": 1}, theirs={"cruiser": 1})
    state.players["p1"].private.action_cards = ["sh1"]
    rolled = _rolled_thalnos(pax_registry, monkeypatch, state, dice=2, thalnos_dice=2)
    combat = rolled.active_combat
    assert combat is not None
    # The 1-4 Crown dice produce hits BY the opponent (p2) against p1: those 2 hits are
    # p1's to assign, and p1 may cancel them with Shields Holding.
    assert combat.pending_hits.get("p1", 0) == 2
    with bound_registry(pax_registry):
        played, implemented = action_cards.play_action_card(
            rolled, pax_registry, "p1", "sh1", {"count": 2}
        )
    assert implemented
    assert played.active_combat is not None
    assert played.active_combat.pending_hits.get("p1", 0) == 0
    assert "sh1" not in played.players["p1"].private.action_cards


# --- The Obsidian ---------------------------------------------------------------------------------


def _obsidian_loss_state(
    registry: StaticDataRegistry, *, scored: list[str], unscored: list[str]
) -> GameState:
    state = _pax_base(registry, ["obsidian"])
    state.players["p1"].scored_secrets = list(scored)
    state.players["p1"].private.secret_objectives = list(unscored)
    state.players["p1"].victory_points = len(scored)
    return state


@pax_ruling("C_relics/the-obsidian/1")
def test_neuraloop_purging_the_obsidian_trims_one_unscored_secret(
    pax_registry: StaticDataRegistry,
) -> None:
    """Neuraloop purging the Obsidian drops the limit 4 -> 3: with 4 secrets held the owner
    discards 1 unscored one; with all 4 scored there is nothing to discard (no effect)."""
    from src.core.hooks import relics_events
    from src.core.objectives import deck_card_ids

    secrets = deck_card_ids(pax_registry, "secret_objective")[:4]
    # Mixed hand: 2 scored + 2 unscored.
    state = _obsidian_loss_state(pax_registry, scored=secrets[:2], unscored=secrets[2:])
    state.players["p1"].relics = ["obsidian", "neuraloop"]
    state.objectives.revealed = [deck_card_ids(pax_registry, "public_stage_1_objective")[0]]
    state.objectives.stage1_deck = [deck_card_ids(pax_registry, "public_stage_1_objective")[1]]
    state.objectives.stage2_deck = []
    state.decks.secret_objective_deck = []
    with bound_registry(pax_registry):
        relics_events.neuraloop(
            state, "p1",
            {"objective": state.objectives.revealed[0], "params": {"relic": "relic:obsidian"}},
        )
        trim = next(o for o in state.pending_offers if "Obsidian" in o.label)
        discarded = secrets[2]
        after = triggers.accept_offer(state, "p1", trim.id, {"objective": discarded})
    assert "obsidian" not in after.players["p1"].relics
    assert after.players["p1"].private.secret_objectives == [secrets[3]]
    assert after.players["p1"].scored_secrets == secrets[:2]
    assert after.players["p1"].victory_points == 2  # scored points are untouched

    # All four scored: purging by Neuraloop changes nothing about the secrets or the points.
    state = _obsidian_loss_state(pax_registry, scored=secrets, unscored=[])
    state.players["p1"].relics = ["obsidian", "neuraloop"]
    state.objectives.revealed = [deck_card_ids(pax_registry, "public_stage_1_objective")[0]]
    state.objectives.stage1_deck = [deck_card_ids(pax_registry, "public_stage_1_objective")[1]]
    state.objectives.stage2_deck = []
    state.decks.secret_objective_deck = []
    with bound_registry(pax_registry):
        relics_events.neuraloop(
            state, "p1",
            {"objective": state.objectives.revealed[0], "params": {"relic": "relic:obsidian"}},
        )
    assert state.players["p1"].scored_secrets == secrets
    assert state.players["p1"].private.secret_objectives == []
    assert state.players["p1"].victory_points == 4
    assert not [o for o in state.pending_offers if "Obsidian" in o.label]


@pax_ruling("C_relics/the-obsidian/2")
def test_obsidian_leaving_play_by_any_effect_trims_unscored_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """By Siphon or any other effect: over the (now lower) limit the owner discards 1
    unscored secret; scored objectives are never discarded and no point is lost."""
    from src.core.objectives import deck_card_ids

    secrets = deck_card_ids(pax_registry, "secret_objective")[:4]
    # Via a plain purge (the central relic-loss path every effect funnels through).
    state = _obsidian_loss_state(pax_registry, scored=secrets[:2], unscored=secrets[2:])
    with bound_registry(pax_registry):
        relics.purge_relic(state, "p1", "obsidian", registry=pax_registry)
        trim = next(o for o in state.pending_offers if "Obsidian" in o.label)
        # A scored objective cannot be chosen (it is not in the hand / not offered).
        with pytest.raises(ValueError):
            triggers.accept_offer(state, "p1", trim.id, {"objective": secrets[0]})
        after = triggers.accept_offer(state, "p1", trim.id, {"objective": secrets[2]})
    assert after.players["p1"].private.secret_objectives == [secrets[3]]
    assert after.players["p1"].scored_secrets == secrets[:2]
    assert after.players["p1"].victory_points == 2

    # All scored, leaving by Siphon (a transfer): nothing is discarded, no point lost.
    state = _obsidian_loss_state(pax_registry, scored=secrets, unscored=[])
    with bound_registry(pax_registry):
        relics.transfer(state, "p1", "p2", "obsidian", registry=pax_registry)
    assert state.players["p1"].scored_secrets == secrets
    assert state.players["p1"].victory_points == 4
    assert "obsidian" in state.players["p2"].relics


@pax_ruling("C_relics/the-obsidian/3")
def test_siphon_moving_the_obsidian_draws_a_secret_for_the_taker(
    pax_registry: StaticDataRegistry,
) -> None:
    """When Siphon moves the Obsidian, the taker gains the card and draws 1 secret
    objective (the card's own "when you gain" clause)."""
    from src.core.objectives import deck_card_ids

    state = _plot_state(pax_registry, fm.SIPHON)
    state.players["p2"].relics = ["obsidian"]
    state.players["p2"].private.secret_objectives = []
    drawn = deck_card_ids(pax_registry, "secret_objective")[0]
    state.decks.secret_objective_deck = [drawn]
    state.players["p1"].private.secret_objectives = []
    with bound_registry(pax_registry):
        _reveal_plots(state)
        offer = next(o for o in triggers.offers_for(state, "p1") if "Siphon" in o.label)
        after = triggers.accept_offer(state, "p1", offer.id, {"relic": "obsidian"})
    assert "obsidian" in after.players["p1"].relics
    assert "obsidian" not in after.players["p2"].relics
    assert after.players["p1"].private.secret_objectives == [drawn]


# --- The Prophet's Tears --------------------------------------------------------------------------


def _tears_state(registry: StaticDataRegistry, *, faction: str = "sol") -> GameState:
    state = _pax_base(registry, ["prophetstears"])
    state.players["p1"].faction = faction
    return state


@pax_ruling("C_relics/the-prophet-s-tears/1")
def test_prophets_tears_cannot_be_used_on_a_direct_gain(pax_registry: StaticDataRegistry) -> None:
    """A technology directly gained (not researched) does not trigger the Tears: no exhaust,
    no action card drawn, and the ready relic stays ready for a real research."""
    gold = _action_deck(pax_registry, 3)
    state = _tears_state(pax_registry)
    state.decks.action_card_deck = list(gold)
    tech_id = next(iter(technology.tech_pool(state, pax_registry, "p1")))
    with bound_registry(pax_registry):
        technology.grant_technology(state, "p1", tech_id)
    assert tech_id in state.players["p1"].technologies
    assert state.players["p1"].exhausted_relics == []
    assert state.players["p1"].private.action_cards == []
    assert not [o for o in state.pending_offers if "Prophet" in o.label]


@pax_ruling("C_relics/the-prophet-s-tears/2")
def test_prophets_tears_draws_when_a_faction_ability_replaces_research(
    pax_registry: StaticDataRegistry,
) -> None:
    """For the Nekro, Propagation replaces a research with command tokens; the Tears still
    answers that moment through the real research path (passive: draw 1 action card, no
    exhaust), also while exhausted."""
    gold = _action_deck(pax_registry, 3)
    with bound_registry(pax_registry):
        state = _tears_state(pax_registry, faction="nekro")
        state.decks.action_card_deck = list(gold)
        assert technology.research_replaced(state, "p1")
        tech_id = next(
            t.id for t in technology.tech_pool(state, pax_registry, "p1").values()
            if not technology.missing_prerequisites(state, pax_registry, "p1", t)
        )
        researched = technology.research(state, pax_registry, "p1", tech_id)
        assert tech_id not in researched.players["p1"].technologies  # Propagation replaced it
        offer = next(o for o in researched.pending_offers if "Prophet" in o.label)
        after = triggers.accept_offer(researched, "p1", offer.id, {})
        assert after.players["p1"].exhausted_relics == []
        assert after.players["p1"].private.action_cards == [gold[0]]

        # An exhausted relic still answers the replaced research and stays exhausted.
        spent = _tears_state(pax_registry, faction="nekro")
        spent.decks.action_card_deck = list(gold)
        spent.players["p1"].exhausted_relics = ["prophetstears"]
        researched = technology.research(spent, pax_registry, "p1", tech_id)
        offer = next(o for o in researched.pending_offers if "Prophet" in o.label)
        done = triggers.accept_offer(researched, "p1", offer.id, {})
    assert done.players["p1"].exhausted_relics == ["prophetstears"]
    assert done.players["p1"].private.action_cards == [gold[0]]


@pax_ruling("C_relics/the-prophet-s-tears/3")
def test_prophets_tears_action_purges_before_researching_normally(
    pax_registry: StaticDataRegistry,
) -> None:
    """The ACTION purges the card before the research, so its passive no longer applies to
    these two: both are normal researches (prerequisites apply, no prerequisite ignored by
    the relic, no action card drawn)."""
    from src.core.hooks import relics_actions as relics_actions_hooks

    state = _tears_state(pax_registry)
    state.decks.action_card_deck = _action_deck(pax_registry, 6)
    with bound_registry(pax_registry):
        pairs = relics_actions_hooks.prophetstears_pax_inputs(state, pax_registry, "p1")
        pair = pairs[0]["options"][0]["value"].split("+")
        # A technology whose prerequisites are NOT met (no skip available once purged).
        blocked = next(
            t.id for t in technology.tech_pool(state, pax_registry, "p1").values()
            if t.id not in pair
            and technology.missing_prerequisites(state, pax_registry, "p1", t)
        )
        with pytest.raises(ValueError):
            relic_cards.play_relic(
                state.clone(), pax_registry, "p1", "prophetstears",
                {"technologies": f"{pair[0]}+{blocked}"},
            )
        after, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "prophetstears", {"technologies": "+".join(pair)}
        )
        assert implemented
        assert "prophetstears" in after.decks.purged
        assert "prophetstears" not in technology.ignore_prerequisite_relics(after, "p1")
    assert all(t in after.players["p1"].technologies for t in pair)
    assert after.players["p1"].private.action_cards == []  # the passive draw never fired
    assert after.players["p1"].exhausted_relics == []  # purged, not exhausted


@pax_ruling("C_relics/the-prophet-s-tears/4")
def test_prophets_tears_override_applies_to_the_action_only_not_normal_research(
    pax_registry: StaticDataRegistry,
) -> None:
    """"Faction abilities cannot prevent you from researching these technologies" overrides
    Nekro Propagation for the ACTION's two researches — but a normal Nekro research is still
    replaced by Propagation."""
    from collections import Counter

    from src.core.hooks import relics_actions as relics_actions_hooks

    state = _tears_state(pax_registry, faction="nekro")
    with bound_registry(pax_registry):
        assert technology.research_replaced(state, "p1")
        # Normal research: replaced, the technology is NOT gained.
        normal_tech = next(
            t.id for t in technology.tech_pool(state, pax_registry, "p1").values()
            if technology.missing_prerequisites(state, pax_registry, "p1", t) == Counter()
        )
        plan = technology.plan_research(state.clone(), pax_registry, "p1", normal_tech, [])
        normal = state.clone()
        technology.apply_research(normal, "p1", plan)
        assert normal_tech not in normal.players["p1"].technologies
        # The ACTION: both technologies are gained despite Propagation.
        pairs = relics_actions_hooks.prophetstears_pax_inputs(state, pax_registry, "p1")
        pair = pairs[0]["options"][0]["value"]
        after, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "prophetstears", {"technologies": pair}
        )
    assert implemented
    assert set(pair.split("+")) <= set(after.players["p1"].technologies)


# --- The Syncretone -------------------------------------------------------------------------------


def _syncretone_state(registry: StaticDataRegistry) -> GameState:
    state = _pax_base(registry, ["absol_syncretone"])
    state.active_system = "000"
    return state


def _syncretone_purged(state: GameState, registry: StaticDataRegistry) -> GameState:
    with bound_registry(registry):
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": "000"},
        )
        return _accept_labelled(state, "p1", "Syncretone")


@pax_ruling("C_relics/the-syncretone/1")
def test_syncretone_is_no_planet_for_election_and_never_a_payment(
    pax_registry: StaticDataRegistry,
) -> None:
    """As a pseudo-planet it is not a planet for other effects: an "elect planet" agenda
    cannot elect it, and its voting-only text means it is never a payment."""
    state = _syncretone_state(pax_registry)
    syncretone_id = relic_planets.planet_id("absol_syncretone")
    with bound_registry(pax_registry):
        candidates = agenda_phase.candidate_outcomes(state, pax_registry, "planet")
        assert syncretone_id not in candidates
        assert candidates  # real planets are electable
        assert syncretone_id in relic_planets.values(state, pax_registry, "p1")
        assert relic_planets.values(state, pax_registry, "p1", spendable_only=True) == {}
        assert syncretone_id not in payment.ready_planet_values(
            state, pax_registry, "p1", "influence"
        )
        assert syncretone_id not in payment.ready_planet_values(
            state, pax_registry, "p1", "resources"
        )


@pax_ruling("C_relics/the-syncretone/2")
def test_syncretone_vote_spends_it_at_player_count_and_readies_in_status(
    pax_registry: StaticDataRegistry,
) -> None:
    """Exhausting it to vote spends it as a planet with influence = number of players (2
    here, 3 with a third seat); it readies in the status phase with the other relics."""
    state = _syncretone_state(pax_registry)
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="hacan")
    state.seating_order.append("p3")
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(
        step=AgendaStep.VOTE, agenda_id="x", kind="for_against",
        outcomes=["for", "against"], vote_order=["p1", "p2", "p3"],
    )
    syncretone_id = relic_planets.planet_id("absol_syncretone")
    with bound_registry(pax_registry):
        rows = agenda_phase.voting_planets(state, pax_registry, "p1")
        assert any(
            row["planet"] == syncretone_id and row["influence"] == 3 for row in rows
        )
        voted = agenda_phase.cast_vote(state, pax_registry, "p1", "for", [syncretone_id])
        assert voted.agenda is not None
        assert voted.agenda.votes["p1"].votes == 3
        assert "absol_syncretone" in voted.players["p1"].exhausted_relics
        from src.core import exhaust as exhaust_core

        exhaust_core.ready_all_relics(voted, "p1")  # the status-phase ready step
    assert voted.players["p1"].exhausted_relics == []


@pax_ruling("C_relics/the-syncretone/3")
def test_syncretone_overrides_vote_prevention(pax_registry: StaticDataRegistry) -> None:
    """"Even if you are prevented from voting" overrides prevention effects (the Elder
    Qanoj clause): the central voter block leaves this player unblocked while the ready
    Syncretone is held."""
    state = _syncretone_state(pax_registry)
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(
        step=AgendaStep.VOTE, agenda_id="x", kind="for_against",
        outcomes=["for", "against"], vote_order=["p1", "p2"],
    )
    with bound_registry(pax_registry):
        assert agenda_phase.vote_unblockable(state, "p1")
        agenda_phase.block_voter_for_phase(state, "p1")
        assert state.agenda is not None and state.agenda.phase_blocked == []
        # Without the card the same prevention lands.
        plain = _pax_base(pax_registry, [])
        plain.phase = Phase.AGENDA
        plain.agenda = AgendaPhaseState(
            step=AgendaStep.VOTE, agenda_id="x", kind="for_against",
            outcomes=["for", "against"], vote_order=["p1", "p2"],
        )
        agenda_phase.block_voter_for_phase(plain, "p1")
        assert plain.agenda is not None and plain.agenda.phase_blocked == ["p1"]


def _syncretone_line_grid(mid_anomaly: str | None) -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18", anomalies=set())
    grid.place_system("101", "20", anomalies={mid_anomaly} if mid_anomaly else set())
    grid.place_system("201", "21", anomalies=set())
    grid.build_edges()
    return grid


def _syncretone_move_state(registry: StaticDataRegistry) -> GameState:
    state = _syncretone_state(registry)
    state.systems = {
        "201": SystemState(
            position="201", system_id="21", space_units={"p1": {"cruiser": 1}}
        ),
        "101": SystemState(
            position="101", system_id="20", space_units={"p2": {"cruiser": 1}}
        ),
        "000": SystemState(position="000", system_id="18"),
    }
    state.players["p1"].controlled_planets = []
    state.active_system = "000"  # movement runs toward the active system
    return state


@pax_ruling("C_relics/the-syncretone/4")
def test_syncretone_purge_lets_ships_pass_and_enter_foreign_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    """After the purge, ships may move THROUGH other players' ships this tactical action,
    and entering the active system that contains them is legal and starts a combat."""
    grid = _syncretone_line_grid(None)
    state = _syncretone_move_state(pax_registry)
    with bound_registry(pax_registry):
        ok, _ = movement.can_move(state, grid, pax_registry, "201", "cruiser", "p1")
        assert not ok  # p2's cruiser blocks the route before the purge
        purged = _syncretone_purged(state, pax_registry)
        assert "absol_syncretone" in purged.decks.purged
        ok, _ = movement.can_move(purged, grid, pax_registry, "201", "cruiser", "p1")
        assert ok  # through p2's system to 000
        # Entering the foreign-occupied system itself is legal and starts the combat there.
        entered = purged.clone()
        entered.active_system = "101"
        entered.tactical_step = TacticalStep.MOVEMENT
        arrived, _ = movement.can_move(
            entered, grid, pax_registry, "201", "cruiser", "p1", route=["201", "101"]
        )
        assert arrived
        entered = movement.move_fleet(
            entered, grid, pax_registry, "201", {"cruiser": 1}, {}, "p1",
            route=["201", "101"],
        )
        entered.tactical_step = TacticalStep.SPACE_COMBAT
        started = battle.start_combat(entered, grid, pax_registry)
        assert started.active_combat is not None
        assert started.active_combat.position == "101"


@pax_ruling("C_relics/the-syncretone/5")
def test_syncretone_purge_does_not_ignore_anomalies(pax_registry: StaticDataRegistry) -> None:
    """The purge names other players' ships only: a supernova on the route still blocks a
    ship that the Syncretone effect would otherwise let through."""
    grid = _syncretone_line_grid("SUPERNOVA")
    state = _syncretone_move_state(pax_registry)
    state.systems["101"].space_units = {}
    with bound_registry(pax_registry):
        purged = _syncretone_purged(state, pax_registry)
        ok, _ = movement.can_move(purged, grid, pax_registry, "201", "cruiser", "p1")
        assert not ok



