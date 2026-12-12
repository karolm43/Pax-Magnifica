"""Units - rulings of ``docs/rules_tirules/C_units.md`` point by point, plus the generic II
unit-upgrade tests citing ``R_unit_upgrades`` (T-0362).

Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
statuses without a test live in ``tests/rulings_status.json``.
"""

from __future__ import annotations

import pytest

from src.core import (
    battle,
    capacity,
    movement_paths,
    production,
    rules_hooks,
    triggers,
    unit_ops,
)
from src.core.combat import resolve_unit_variant
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import CombatStep, GameState, Phase, PlayerState, SystemState, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.rulings import ruling
from tests.test_battle import _state as battle_state
from tests.test_capacity import _grid as cap_grid
from tests.test_capacity import _state as cap_state
from tests.test_production import _grid as prod_grid
from tests.test_production import _state_with_dock_on_jord
from tests.test_technologies_combat import _start_magen, _victim_assigns, _with_tech


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


# ================================================================================== War Sun


@ruling("C_units/war-sun/1")
def test_war_sun_cannot_be_produced_without_the_war_sun_upgrade(
    registry: StaticDataRegistry,
) -> None:
    state = _state_with_dock_on_jord(trade_goods=20)
    orders = [production.ProductionOrder("warsun", 1)]
    with pytest.raises(ValueError, match="war sun unit upgrade"):
        production.validate_production(state, prod_grid(), registry, "p1", orders)
    state.players["p1"].technologies = ["ws"]  # War Sun unit upgrade
    production.validate_production(state, prod_grid(), registry, "p1", orders)


@ruling("C_units/war-sun/2.1")
def test_war_sun_does_not_stop_magen_defense_grid_omega_omega(
    registry: StaticDataRegistry,
) -> None:
    """A war sun strips Planetary Shield, yet Magen Defense Grid ΩΩ (structure-based, no
    Planetary Shield condition) still fires at the start of ground combat."""
    state = battle_state(
        space={"p1": {"warsun": 1}},
        planet={"p1": {"infantry": 2}, "p2": {"infantry": 2, "pds": 1}},
    )
    state.tactical_step = TacticalStep.INVASION
    state.players["p1"].faction = "muaat"
    state.players["p1"].technologies = ["pws2"]
    war_sun = resolve_unit_variant(registry, "muaat", ["pws2"], "warsun")
    assert war_sun is not None and war_sun.disables_planetary_shield
    _with_tech(state, "p2", "md")
    after = _victim_assigns(
        _start_magen(state, registry, "infantry"), registry, destroy={"infantry": 1}
    )
    assert after.systems["000"].planet_units["pl"]["p1"] == {"infantry": 1}


# ================================================================================== Flagship


@ruling("C_units/flagship/1")
def test_destroyed_flagship_returns_to_reinforcements(registry: StaticDataRegistry) -> None:
    state = battle_state(space={"p1": {"flagship": 1}})
    assert production.reinforcements_left(state, "p1", "flagship") == 0
    unit_ops.remove_units(
        state, state.systems["000"], "space", "p1", "flagship", 1, UnitCause.DESTROYED
    )
    assert production.reinforcements_left(state, "p1", "flagship") == 1  # may be produced again


# ================================================================================== Fighter


@ruling("C_units/fighter/1")
def test_fighters_and_ground_forces_do_not_count_toward_capacity_during_combat(
    registry: StaticDataRegistry,
) -> None:
    grid = cap_grid()
    state = cap_state(
        {"p1": {"carrier": 1, "fighter": 8, "infantry": 4}, "p2": {"cruiser": 1}},
        step=TacticalStep.SPACE_COMBAT,
    )
    assert capacity.capacity_report(state, registry, "000", "p1").excess > 0
    started = battle.start_combat(state, grid, registry)
    combat = started.active_combat
    assert combat is not None and combat.step is not CombatStep.DONE
    assert capacity.players_with_excess(started, registry, "000") == []  # during combat
    ended = started.clone()
    assert ended.active_combat is not None
    ended.active_combat.step = CombatStep.DONE
    assert capacity.players_with_excess(ended, registry, "000") == ["p1"]  # after combat


@ruling("C_units/fighter/2")
def test_ship_cannot_move_through_a_system_with_foreign_fighters(
    registry: StaticDataRegistry,
) -> None:
    state = cap_state({"p2": {"fighter": 1}}, step=TacticalStep.MOVEMENT)
    state.players["p1"].technologies = []
    grid = cap_grid()
    assert not movement_paths._node_passable_intermediate(  # noqa: SLF001
        grid, state, "000", "p1", can_enter_asteroids=True
    )
    # Own fighters do not block the owner.
    own = cap_state({"p1": {"fighter": 1}}, step=TacticalStep.MOVEMENT)
    assert movement_paths._node_passable_intermediate(  # noqa: SLF001
        grid, own, "000", "p1", can_enter_asteroids=True
    )


@ruling("C_units/fighter/2.1")
def test_light_wave_deflector_and_silence_of_space_pass_through_fighters(
    registry: StaticDataRegistry,
) -> None:
    """Examples from the ruling: Light/Wave Deflector and In The Silence Of Space (the third,
    Firmament's agent Myru Vos, has no implementation - Firmament is not a playable faction)."""
    grid = cap_grid()
    state = cap_state({"p2": {"fighter": 2}}, step=TacticalStep.MOVEMENT)
    state.players["p1"].technologies = ["lwd"]
    assert movement_paths._node_passable_intermediate(  # noqa: SLF001
        grid, state, "000", "p1", can_enter_asteroids=True
    )
    from src.core import active_effects  # local: only this example needs it

    silent = cap_state({"p2": {"fighter": 2}}, step=TacticalStep.MOVEMENT)
    active_effects.add_effect(
        silent, "action_cards:silence_space", Duration.TURN, owner="p1",
        data={"position": "101"},
    )
    assert movement_paths._node_passable_intermediate(  # noqa: SLF001
        grid, silent, "000", "p1", can_enter_asteroids=True, from_pos="101"
    )
    assert not movement_paths._node_passable_intermediate(  # noqa: SLF001
        grid, silent, "000", "p1", can_enter_asteroids=True, from_pos="202"
    )


# ================================================================================== Fighter II


@ruling("C_units/fighter-ii/1")
def test_fighter_ii_is_still_a_fighter(registry: StaticDataRegistry) -> None:
    unit = resolve_unit_variant(registry, None, ["ff2"], "fighter")
    assert unit is not None and unit.base_type == "fighter"
    assert unit.id != resolve_unit_variant(registry, None, [], "fighter").id  # type: ignore[union-attr]
    state = cap_state({"p1": {"carrier": 1, "fighter": 2}, "p2": {"fighter": 1}})
    state.players["p1"].technologies = ["ff2"]
    report = capacity.capacity_report(state, registry, "000", "p1")
    assert report.cargo == {"fighter": 2}  # counted as a fighter for capacity
    assert report.names["fighter"] == unit.name
    # ... and for passage blocking when owned by another player.
    state.players["p2"].technologies = ["ff2"]
    assert not movement_paths._node_passable_intermediate(  # noqa: SLF001
        cap_grid(), state, "000", "p1", can_enter_asteroids=True
    )


# ================================================================================== Infantry II


def _inf_state(planets: list[str], on_card: int = 1) -> GameState:
    home = SystemState(position="000", system_id="18", planet_owners={p: "p1" for p in planets})
    player = PlayerState(
        player_id="p1", color="red", technologies=["inf2"], home_position="000",
        infantry_ii_on_card=on_card,
    )
    return GameState(
        phase=Phase.ACTION, active_player_id="p2", seating_order=["p1", "p2"],
        players={"p1": player, "p2": PlayerState(player_id="p2", color="blue")},
        systems={"000": home}, rng_seed=1,
    )


@ruling("C_units/infantry-ii/1")
def test_infantry_ii_on_card_returns_to_reserve_without_a_home_planet() -> None:
    state = _inf_state([], on_card=2)
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    assert state.players["p1"].infantry_ii_on_card == 0
    assert state.systems["000"].planet_units == {}  # nothing placed - back in reinforcements
    # With a home planet the unit is placed there instead.
    placed = _inf_state(["a"], on_card=2)
    triggers.fire(placed, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    assert placed.systems["000"].planet_units["a"]["p1"] == {"infantry": 2}


def _destroy_infantry(seed: int, cause: UnitCause) -> GameState:
    state = _inf_state(["a"], on_card=0)
    state.rng_seed = seed
    state.systems["000"].planet_units["a"] = {"p1": {"infantry": 1}}
    assert state.active_combat is None  # outside of combat (Plague-style destruction)
    unit_ops.remove_units(state, state.systems["000"], "a", "p1", "infantry", 1, cause)
    return state


@ruling("C_units/infantry-ii/2")
def test_infantry_ii_revive_roll_applies_outside_combat() -> None:
    revived = 0
    for seed in range(1, 80):
        state = _destroy_infantry(seed, UnitCause.DESTROYED)
        assert state.table_roll is not None and state.table_roll["kind"] == "infantry_ii"
        revived += state.players["p1"].infantry_ii_on_card
    assert 0 < revived < 79  # a 6+ revives, lower results do not


@ruling("C_units/infantry-ii/2.1")
def test_infantry_ii_revive_roll_does_not_apply_to_removed_infantry() -> None:
    for seed in range(1, 40):
        state = _destroy_infantry(seed, UnitCause.REMOVED)
        assert state.table_roll is None
        assert state.players["p1"].infantry_ii_on_card == 0


# ================================================================================== Space Dock


@ruling("C_units/space-dock/1")
def test_space_dock_has_no_capacity_but_holds_three_fighters(
    registry: StaticDataRegistry,
) -> None:
    dock = resolve_unit_variant(registry, None, [], "spacedock")
    assert dock is not None and dock.capacity_value == 3
    state = cap_state(
        {"p1": {"fighter": 3, "infantry": 1}}, planet={"p1": {"spacedock": 1}}
    )
    report = capacity.capacity_report(state, registry, "000", "p1")
    assert report.general == 0  # no capacity value for the space area
    assert report.fighter_only == 3
    assert report.excess == 1  # the infantry cannot be held by the dock
    no_ground = cap_state({"p1": {"fighter": 3}}, planet={"p1": {"spacedock": 1}})
    assert capacity.capacity_report(no_ground, registry, "000", "p1").excess == 0
    four = cap_state({"p1": {"fighter": 4}}, planet={"p1": {"spacedock": 1}})
    assert capacity.capacity_report(four, registry, "000", "p1").excess == 1


@ruling("C_units/space-dock/2")
def test_two_space_docks_hold_six_fighters(registry: StaticDataRegistry) -> None:
    state = cap_state({"p1": {"fighter": 6}})
    state.systems["000"].planet_units = {
        "pl": {"p1": {"spacedock": 1}}, "pl2": {"p1": {"spacedock": 1}},
    }
    report = capacity.capacity_report(state, registry, "000", "p1")
    assert report.fighter_only == 6 and report.excess == 0
    state.systems["000"].space_units["p1"]["fighter"] = 7
    assert capacity.capacity_report(state, registry, "000", "p1").excess == 1


@ruling("C_units/space-dock/3")
def test_space_dock_production_ignores_planet_exhaustion(registry: StaticDataRegistry) -> None:
    grid: HexGrid = prod_grid()
    ready = _state_with_dock_on_jord()
    spent = _state_with_dock_on_jord(exhausted=True)
    limit = production.production_limit(ready, grid, registry, "p1")
    assert limit > 0
    assert production.production_limit(spent, grid, registry, "p1") == limit


# ============================================================================ Generic II upgrades
#
# The five generic II technologies (cr2, cv2, dd2, dn2, pds2) have no hook of their own: their
# whole effect is that the II unit on the faction sheet replaces the I unit with the attributes
# and abilities printed on the upgrade card. These tests assert the printed attributes on the
# resolved unit for each of the five; the sweep then lists the technology through its unit
# (T-0362, the inverse of a unit implemented through its upgrade technology).

_GENERIC_II_UPGRADES = (
    ("cr2", "cruiser"),
    ("cv2", "carrier"),
    ("dd2", "destroyer"),
    ("dn2", "dreadnought"),
    ("pds2", "pds"),
)


def _ii_upgrade_pair(
    registry: StaticDataRegistry, tech_id: str, base_type: str
) -> tuple[object, object, object]:
    """Clauses 1 and 4 for one generic II upgrade: the upgrade shares the I unit's name with a
    higher numeral, and the resolved II unit is the sheet unit that upgrade replaces."""
    card = registry.technologies[tech_id]
    base = resolve_unit_variant(registry, None, [], base_type)
    upgraded = resolve_unit_variant(registry, None, [tech_id], base_type)
    assert base is not None and upgraded is not None
    assert card.name == upgraded.name
    assert upgraded.name.rsplit(" ", 1) == [*base.name.rsplit(" ", 1)[:-1], "II"]
    assert base.name.rsplit(" ", 1)[-1] == "I"  # the same name, a higher numeral
    assert upgraded.id != base.id and upgraded.base_type == base_type
    assert upgraded.required_tech_id == tech_id
    assert upgraded.upgrades_from_unit_id == base.id
    assert base.upgrades_to_unit_id == upgraded.id
    return card, base, upgraded


@ruling("R_unit_upgrades/rules-reference/1", "R_unit_upgrades/rules-reference/4")
def test_cruiser_ii_upgrade_replaces_i_attributes(registry: StaticDataRegistry) -> None:
    """Clauses 1 and 4 for Cruiser II: it has the attributes printed on its card."""
    _ii_upgrade_pair(registry, "cr2", "cruiser")

    cruiser_card = registry.technologies["cr2"]
    for printed in ("Cost 2", "Combat 6", "Move 3", "Capacity 1"):
        assert printed in (cruiser_card.text or "")
    cruiser = resolve_unit_variant(registry, None, ["cr2"], "cruiser")
    cruiser_i = resolve_unit_variant(registry, None, [], "cruiser")
    assert cruiser is not None and cruiser_i is not None
    assert (cruiser.cost, cruiser.combat_hits_on, cruiser.move_value, cruiser.capacity_value) == (
        2, 6, 3, 1,
    )
    assert (cruiser_i.combat_hits_on, cruiser_i.move_value, cruiser_i.capacity_value) == (
        7, 2, None,
    )



@ruling("R_unit_upgrades/rules-reference/1", "R_unit_upgrades/rules-reference/4")
def test_carrier_ii_upgrade_replaces_i_attributes(registry: StaticDataRegistry) -> None:
    """Clauses 1 and 4 for Carrier II: it has the attributes printed on its card."""
    _ii_upgrade_pair(registry, "cv2", "carrier")
    carrier_card = registry.technologies["cv2"]
    for printed in ("Cost 3", "Combat 9", "Move 2", "Capacity 6"):
        assert printed in (carrier_card.text or "")
    carrier = resolve_unit_variant(registry, None, ["cv2"], "carrier")
    carrier_i = resolve_unit_variant(registry, None, [], "carrier")
    assert carrier is not None and carrier_i is not None
    assert (carrier.cost, carrier.combat_hits_on, carrier.move_value, carrier.capacity_value) == (
        3, 9, 2, 6,
    )
    # previous attributes replaced
    assert (carrier_i.move_value, carrier_i.capacity_value) == (1, 4)



@ruling("R_unit_upgrades/rules-reference/1", "R_unit_upgrades/rules-reference/4")
def test_destroyer_ii_upgrade_replaces_i_attributes(registry: StaticDataRegistry) -> None:
    """Clauses 1 and 4 for Destroyer II: it has the attributes printed on its card."""
    _ii_upgrade_pair(registry, "dd2", "destroyer")
    destroyer_card = registry.technologies["dd2"]
    for printed in ("Cost 1", "Combat 8", "Move 2", "ANTI-FIGHTER BARRAGE 6(x3)"):
        assert printed in (destroyer_card.text or "")
    destroyer = resolve_unit_variant(registry, None, ["dd2"], "destroyer")
    destroyer_i = resolve_unit_variant(registry, None, [], "destroyer")
    assert destroyer is not None and destroyer_i is not None
    assert (
        destroyer.cost,
        destroyer.combat_hits_on,
        destroyer.move_value,
        destroyer.capacity_value,
        destroyer.afb_hits_on,
        destroyer.afb_die_count,
    ) == (1, 8, 2, None, 6, 3)
    assert (destroyer_i.combat_hits_on, destroyer_i.afb_hits_on, destroyer_i.afb_die_count) == (
        9, 9, 2,
    )



@ruling("R_unit_upgrades/rules-reference/1", "R_unit_upgrades/rules-reference/4")
def test_dreadnought_ii_upgrade_replaces_i_attributes(registry: StaticDataRegistry) -> None:
    """Clauses 1 and 4 for Dreadnought II: it has the attributes printed on its card."""
    _ii_upgrade_pair(registry, "dn2", "dreadnought")
    dreadnought_card = registry.technologies["dn2"]
    for printed in (
        "Cost 4", "Combat 5", "Move 2", "Capacity 1", "SUSTAIN DAMAGE", "BOMBARDMENT 5",
        'cannot be destroyed by "Direct Hit"',
    ):
        assert printed in (dreadnought_card.text or "")
    dreadnought = resolve_unit_variant(registry, None, ["dn2"], "dreadnought")
    dreadnought_i = resolve_unit_variant(registry, None, [], "dreadnought")
    assert dreadnought is not None and dreadnought_i is not None
    assert (
        dreadnought.cost,
        dreadnought.combat_hits_on,
        dreadnought.move_value,
        dreadnought.capacity_value,
        dreadnought.sustain_damage,
        dreadnought.bombard_hits_on,
        dreadnought.bombard_die_count,
    ) == (4, 5, 2, 1, True, 5, 1)
    # speed and immunity are new
    assert dreadnought_i.move_value == 1 and dreadnought_i.ability is None
    assert dreadnought.ability == 'This unit cannot be destroyed by "Direct Hit" action cards.'
    from src.core.hooks import reactions_combat  # local: only this clause needs it

    immune_state = battle_state(space={"p1": {"dreadnought": 1}})
    assert not reactions_combat._direct_hit_immune(  # noqa: SLF001
        immune_state, "p1", "dreadnought"
    )
    immune_state.players["p1"].technologies = ["dn2"]
    assert reactions_combat._direct_hit_immune(immune_state, "p1", "dreadnought")  # noqa: SLF001



@ruling("R_unit_upgrades/rules-reference/1", "R_unit_upgrades/rules-reference/4")
def test_pds_ii_upgrade_replaces_i_attributes(registry: StaticDataRegistry) -> None:
    """Clauses 1 and 4 for PDS II: it has the attributes printed on its card."""
    _ii_upgrade_pair(registry, "pds2", "pds")
    pds_card = registry.technologies["pds2"]
    for printed in ("PLANETARY SHIELD", "SPACE CANNON 5", "adjacent to this unit's system"):
        assert printed in (pds_card.text or "")
    pds = resolve_unit_variant(registry, None, ["pds2"], "pds")
    pds_i = resolve_unit_variant(registry, None, [], "pds")
    assert pds is not None and pds_i is not None
    assert (
        pds.planetary_shield,
        pds.space_cannon_hits_on,
        pds.space_cannon_die_count,
        pds.deep_space_cannon,
    ) == (True, 5, 1, True)
    assert (pds_i.space_cannon_hits_on, pds_i.deep_space_cannon, pds_i.ability) == (6, False, None)
    assert pds.ability == (
        "You may use this unit's SPACE CANNON against ships that are adjacent "
        "to this unit's system."
    )


def test_unit_upgrade_technology_is_classified_through_its_unit(
    registry: StaticDataRegistry,
) -> None:
    """T-0362: the sweep's inverse via-unit case - and its boundaries (War Sun has no I unit to
    replace, Infantry II has a mechanic of its own, a tested row or a row with no per-unit
    evidence test keeps its bucket). The evidence must name the unit: the older
    ``test_rulings_tech`` citation of the same ruling asserts Cruiser II only, so it credits
    nothing here."""
    from src.audit import compliance_sweep
    from src.core.components import ComponentCategory

    def reason(
        tech_id: str, *, kinds: tuple[str, ...], tested: bool, evidence: frozenset[str]
    ) -> str | None:
        card = registry.technologies[tech_id]
        component = compliance_sweep._Component(  # noqa: SLF001
            f"technologies:{tech_id}", ComponentCategory.TECHNOLOGY, tech_id,
            card.name or tech_id, "base", card.text or "",
        )
        return compliance_sweep._via_unit_reason(  # noqa: SLF001
            registry, component, (), frozenset({component.key}), frozenset(),
            kinds=kinds, tested=tested, evidence_tests=evidence,
        )

    evidence = frozenset(
        f"tests.rulings_general.test_rulings_units::test_{stem}_ii_upgrade_replaces_i_attributes"
        for stem in ("cruiser", "carrier", "destroyer", "dreadnought", "pds")
    )
    for tech_id, base_type in _GENERIC_II_UPGRADES:
        upgraded = resolve_unit_variant(registry, None, [tech_id], base_type)
        assert upgraded is not None
        assert reason(tech_id, kinds=("rule",), tested=False, evidence=evidence) == (
            f"unit upgrade implemented through its unit (`{upgraded.id}`)"
        )
    assert reason("ws", kinds=("rule",), tested=False, evidence=evidence) is None
    assert reason("inf2", kinds=("auto", "offer"), tested=False, evidence=evidence) is None
    assert reason("cr2", kinds=("rule",), tested=True, evidence=evidence) is None
    assert reason("cr2", kinds=("rule",), tested=False, evidence=frozenset()) is None
    # The pre-existing citation (test_rulings_tech.py) names no unit: no credit for any row.
    old_evidence = frozenset({
        "tests.rulings_general.test_rulings_tech::"
        "test_a_unit_upgrade_covers_the_unit_on_the_faction_sheet"
    })
    for tech_id, _base_type in _GENERIC_II_UPGRADES:
        assert reason(tech_id, kinds=("rule",), tested=False, evidence=old_evidence) is None
    # A per-unit test credits only its own unit, not the other four.
    cruiser_only = frozenset({
        "tests.rulings_general.test_rulings_units::test_cruiser_ii_upgrade_replaces_i_attributes"
    })
    assert reason("cv2", kinds=("rule",), tested=False, evidence=cruiser_only) is None
