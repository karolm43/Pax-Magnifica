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
    battle,
    battle_units,
    movement,
    movement_route,
    offers,
    plots,
    reaction_cards,
    rules_hooks,
    timing,
    triggers,
    unit_immunity,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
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

