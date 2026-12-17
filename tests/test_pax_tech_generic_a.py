"""PAX versions of the ten generic technologies (T-0110, R67 §67.8).

One ``PaxCardCase`` per card: the same setup and act run once in an official game and once in a
PAX game, so the official card stays untouched and the PAX text produces its own result. The
plain tests below pin the clauses the cases cannot observe through a state diff (Magen hits,
Duranium payment, Gravity Drive recharge, Assault Cannon start of combat) and the two Class C
Antimass combos (Helmsman, Helix Protocol).
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    active_effects,
    battle,
    combat_bombardment,
    damage,
    extra_dice,
    hand_limit,
    invasion,
    movement,
    objective_progress,
    offers,
    production,
    rules_hooks,
    space_cannon,
    status_phase,
    technology,
    triggers,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    ProductionGrant,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import Hex, HexGrid
from src.core.hooks import factions
from src.core.hooks import reactions_combat as reaction_hooks
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_BOMBARDMENT_EXTRA_DICE,
    POINT_COMBAT_AFB_EXTRA_DICE,
    POINT_COMBAT_EXTRA_DICE,
    POINT_COMBAT_ROLL_MODIFIER,
    POINT_PRODUCTION_COST,
)
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bound_registry, run_pax_case
from tests.test_battle import _state as battle_state
from tests.test_pax_ruling_coverage import pax_ruling

# ===================================================================================== helpers


def _techs(state: GameState, player_id: str, *aliases: str) -> None:
    state.players[player_id].technologies = list(aliases)


def _value(run: PaxRun, fn: Any) -> Any:
    with bound_registry(run.registry):
        return fn()


def _check(condition: bool, message: str = "") -> None:
    assert condition, message


def _has_fact(run: PaxRun, fact_type: str, value: str) -> bool:
    return any(f.type == fact_type and f.value == value for f in run.facts)


def _duel_state(seed: int) -> GameState:
    return battle_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}}, seed=seed)


def _afb_state(seed: int) -> GameState:
    return battle_state({"p1": {"destroyer": 1}, "p2": {"cruiser": 1}}, seed=seed)


def _sc_state(seed: int) -> GameState:
    from tests.test_space_cannon import _state as cannon_state

    return cannon_state(
        pds={"p2": 3}, ships={"p1": {"destroyer": 2, "fighter": 2}}, seed=seed
    )


def _sc_modifier(state: GameState) -> int:
    entries = [e for e in space_cannon.read_log(state) if e.get("roller") == "p2"]
    assert entries, "no Space Cannon log entry"
    return int(entries[-1]["rolls"][0]["modifier"])


# ===================================================================================== Antimass


def _amd_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "amd")


def _amd_act(game: PaxGame) -> None:
    triggers.fire(
        game.state, GameEvent.RETREAT_DECLARED, Moment.AFTER, subject="p1",
        ctx={
            "player": "p1", "kind": "space", "position": "000",
            "attacker": "p1", "defender": "p2",
        },
    )


def _amd_modifier(run: PaxRun) -> int:
    return int(
        _value(
            run,
            lambda: rules_hooks.modify(
                POINT_COMBAT_ROLL_MODIFIER, run.after, "p2", 0, {"kind": "space"}
            ),
        )
    )


def _amd_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:amd",
        setup=_amd_setup,
        act=_amd_act,
        expect_official=lambda run: _check(
            _amd_modifier(run) == 0
            and bool(
                _value(
                    run,
                    lambda: rules_hooks.permits(
                        rules_hooks.POINT_MOVEMENT_ENTER_ASTEROIDS, run.after, "p1"
                    ),
                )
            ),
            "official Antimass: no retreat penalty, asteroid movement unchanged",
        ),
        expect_pax=lambda run: _check(
            _amd_modifier(run) == -1
            and [e.owner for e in run.after.active_effects if e.key == "pax_amd_retreat"]
            == ["p2"],
            "PAX Antimass: -1 to the opponent's combat rolls after the retreat",
        ),
        outcome=_amd_modifier,
        visible=False,
    )


# ===================================================================================== Graviton


def _gls_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p2", "gls")


def _gls_act(game: PaxGame) -> None:
    from tests.test_space_cannon import _grid

    opened = space_cannon.open_offense(game.state, _grid(), game.registry)
    game.state = space_cannon.fire_offense(
        opened, _grid(), game.registry, "p2", "p1", exhaust_gls=True
    )


def _gls_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:gls",
        setup=_gls_setup,
        act=_gls_act,
        expect_official=lambda run: _check(
            _sc_modifier(run.after) == 0
            and "gls" in run.after.players["p2"].exhausted_technologies,
            "official Graviton: exhaust, no +1",
        ),
        expect_pax=lambda run: _check(
            _sc_modifier(run.after) == 1
            and "gls" in run.after.players["p2"].exhausted_technologies
            and run.entry is not None
            and _has_fact(run, "tech_exhausted", "gls"),
            "PAX Graviton: exhaust, +1 to every die, and a feed entry",
        ),
        outcome=lambda run: _sc_modifier(run.after),
        label="spacecannon:fire",
        mechanisms=("web-data",),
        visible=True,
    )


# ===================================================================================== Plasma


def _ps_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "ps")


def _ps_sources(state: GameState, registry: StaticDataRegistry, point: str) -> int:
    with bound_registry(registry):
        return len(extra_dice.sources(state, "p1", point))


def _ps_act(game: PaxGame) -> None:
    from tests.test_battle import _grid

    started = battle.start_combat(game.state, _grid(), game.registry)
    game.state = battle.resolve_afb(started, _grid(), game.registry)


def _ps_afb_extra(run: PaxRun) -> int:
    combat = run.after.active_combat
    assert combat is not None
    entry = next(e for e in combat.afb["p1"] if e.get("baseType") == "destroyer")
    return int(entry.get("extraDice", 0))


def _ps_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:ps",
        setup=_ps_setup,
        act=_ps_act,
        expect_official=lambda run: _check(
            _ps_afb_extra(run) == 0
            and _ps_sources(run.after, run.registry, POINT_COMBAT_AFB_EXTRA_DICE) == 0
            and _ps_sources(
                run.after, run.registry, POINT_BOMBARDMENT_EXTRA_DICE
            ) == 1,
            "official Plasma Scoring: no AFB die, Bombardment die present",
        ),
        expect_pax=lambda run: _check(
            _ps_afb_extra(run) == 1
            and _ps_sources(run.after, run.registry, POINT_COMBAT_AFB_EXTRA_DICE) == 1
            and _ps_sources(
                run.after, run.registry, POINT_BOMBARDMENT_EXTRA_DICE
            ) == 1,
            "PAX Plasma Scoring: AFB + Bombardment dice",
        ),
        outcome=_ps_afb_extra,
        visible=False,
    )


# ===================================================================================== Neural


def _nm_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "nm")


def _nm_limit(run: PaxRun) -> int:
    limit = _value(run, lambda: hand_limit.action_card_limit(run.after, "p1"))
    assert limit is not None
    return int(limit)


def _nm_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:nm",
        setup=_nm_setup,
        act=lambda _game: None,
        expect_official=lambda run: _check(
            _nm_limit(run) == 7, "official Neural Motivator: hand limit 7"
        ),
        expect_pax=lambda run: _check(
            _nm_limit(run) == 9, "PAX Neural Motivator: hand limit 9"
        ),
        outcome=_nm_limit,
        visible=False,
    )


# ===================================================================================== Magen


def _md_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "md")
    # The victim also owns Magen: its war sun is the unit the Direct Hit filter must exclude.
    _techs(state, "p2", "md")
    damage.set_damaged(state.systems["000"], "space", "p2", "warsun", 1)


def _md_state(seed: int) -> GameState:
    from tests.test_space_cannon import _state as cannon_state

    return cannon_state(
        pds={"p1": 1}, ships={"p2": {"warsun": 1, "destroyer": 1}}, seed=seed
    )


def _md_act(game: PaxGame) -> None:
    from tests.test_space_cannon import _grid

    opened = space_cannon.open_offense(game.state, _grid(), game.registry)
    game.state = space_cannon.fire_offense(opened, _grid(), game.registry, "p1", "p2")


def _md_modifier(state: GameState, registry: StaticDataRegistry) -> int:
    with bound_registry(registry):
        entries = [
            e for e in space_cannon.read_log(state) if e.get("roller") == "p1"
        ]
    assert entries, "no Space Cannon log entry"
    return int(entries[-1]["rolls"][0]["modifier"])


def _md_direct_hit_targets_war_sun(
    state: GameState, registry: StaticDataRegistry
) -> bool:
    combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2",
        sustained_ships=[{"player": "p2", "base_type": "warsun", "count": 1}],
    )
    with bound_registry(registry):
        return "warsun" in reaction_hooks._sustained_of(combat, state, "p2")  # noqa: SLF001


def _md_points(run: PaxRun) -> tuple[int, bool]:
    return (
        _md_modifier(run.after, run.registry),
        _md_direct_hit_targets_war_sun(run.after, run.registry),
    )


def _md_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:md",
        setup=_md_setup,
        act=_md_act,
        expect_official=lambda run: _check(
            _md_points(run) == (0, True),
            "official Magen: no Space Cannon +1, war sun stays a Direct Hit target",
        ),
        expect_pax=lambda run: _check(
            _md_points(run) == (1, False),
            "PAX Magen: +1 on the real roll, war sun removed from the Direct Hit targets",
        ),
        outcome=_md_points,
        visible=False,
    )


# ===================================================================================== Sarween


def _st_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "st")


def _st_discount(run: PaxRun) -> float:
    return -float(
        _value(
            run,
            lambda: rules_hooks.modify(POINT_PRODUCTION_COST, run.after, "p1", 0.0, {}),
        )
    )


def _st_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:st",
        setup=_st_setup,
        act=lambda _game: None,
        expect_official=lambda run: _check(
            _st_discount(run) == 1.0, "official Sarween: -1"
        ),
        expect_pax=lambda run: _check(
            _st_discount(run) == 1.0, "PAX Sarween keeps the shared -1 clause"
        ),
        outcome=_st_discount,
        visible=False,
        same_in_both=True,
    )


# ===================================================================================== Duranium


def _da_state(seed: int) -> GameState:
    state = battle_state({"p1": {"dreadnought": 1}, "p2": {"cruiser": 1}}, seed=seed)
    damage.set_damaged(state.systems["000"], "space", "p1", "dreadnought", 1)
    return state


def _da_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "da")


def _da_act(game: PaxGame) -> None:
    triggers.fire(
        game.state, GameEvent.COMBAT_ROUND, Moment.END,
        ctx={
            "kind": "space", "round": 1, "position": "000", "planet": "",
            "attacker": "p1", "defender": "p2", "phase": "combat", "sustained": {},
        },
    )


def _da_damaged(run: PaxRun) -> int:
    return damage.damaged_count(run.after.systems["000"], "space", "p1", "dreadnought")


def _da_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:da",
        setup=_da_setup,
        act=_da_act,
        expect_official=lambda run: _check(
            _da_damaged(run) == 0, "official Duranium: mandatory free repair"
        ),
        expect_pax=lambda run: _check(
            _da_damaged(run) == 1, "PAX Duranium: optional, nothing accepted"
        ),
        outcome=_da_damaged,
        visible=False,
    )


# ===================================================================================== Assault


def _asc_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "asc")


def _asc_act(game: PaxGame) -> None:
    triggers.fire(
        game.state, GameEvent.COMBAT_ROUND, Moment.START,
        ctx={
            "kind": "space", "round": 1, "position": "000", "planet": "",
            "attacker": "p1", "defender": "p2",
        },
    )
    offers = [o for o in game.state.pending_offers if o.player_id == "p1"]
    if offers:
        game.state = triggers.accept_offer(
            game.state, "p1", offers[0].id, {"unit_type": "cruiser"}
        )


def _asc_dice(run: PaxRun) -> int:
    return int(
        _value(
            run,
            lambda: rules_hooks.modify(
                POINT_COMBAT_EXTRA_DICE, run.after, "p1", 0,
                {"kind": "space", "position": "000", "planet": None,
                 "defender": "p2", "base_type": "cruiser"},
            ),
        )
    )


def _asc_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:asc",
        setup=_asc_setup,
        act=_asc_act,
        expect_official=lambda run: _check(
            _asc_dice(run) == 0, "official Assault Cannon: no round-start choice"
        ),
        expect_pax=lambda run: _check(
            _asc_dice(run) == 1
            and "asc" in run.after.players["p1"].exhausted_technologies
            and run.entry is not None
            and _has_fact(run, "tech_exhausted", "asc"),
            "PAX Assault Cannon: exhaust, chosen type rolls twice, feed entry",
        ),
        outcome=_asc_dice,
        label="combat:round",
        visible=True,
    )


# ===================================================================================== Gravity


def _gd_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "gd")


def _gd_act(game: PaxGame) -> None:
    game.state.gravity_drive_used = True
    triggers.fire(
        game.state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p1",
        ctx={
            "player": "p1", "position": "101", "from": "000",
            "route": ["000", "101"], "ships": {"cruiser": 1},
        },
    )


def _gd_exhausted(run: PaxRun) -> bool:
    return "gd" in run.after.players["p1"].exhausted_technologies


def _gd_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:gd",
        setup=_gd_setup,
        act=_gd_act,
        expect_official=lambda run: _check(
            not _gd_exhausted(run), "official Gravity Drive: no exhaustion"
        ),
        expect_pax=lambda run: _check(
            _gd_exhausted(run)
            and run.entry is not None
            and _has_fact(run, "tech_exhausted", "gd"),
            "PAX Gravity Drive: using +1 exhausts the card, feed entry",
        ),
        outcome=_gd_exhausted,
        label="tactical:move",
        visible=True,
    )


# ===================================================================================== Transit


def _td_state(seed: int) -> GameState:
    state = battle_state(
        {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
        planet={"p1": {"infantry": 2}, "p2": {"infantry": 1}},
        seed=seed,
    )
    extra = SystemState(position="101", system_id="20")
    extra.planet_owners["pl2"] = "p1"
    extra.planet_units.setdefault("pl2", {})["p1"] = {"pds": 1}
    state.systems["101"] = extra
    return state


def _td_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _techs(state, "p1", "td")


def _td_act(game: PaxGame) -> None:
    triggers.fire(
        game.state, GameEvent.COMBAT_ROUND, Moment.START,
        ctx={
            "kind": "ground", "round": 1, "position": "000", "planet": "pl",
            "attacker": "p1", "defender": "p2",
        },
    )
    offers = [o for o in game.state.pending_offers if o.player_id == "p1"]
    if offers:
        game.state = triggers.accept_offer(
            game.state, "p1", offers[0].id, {"planet": "101|pl2"}
        )


def _td_moved(run: PaxRun) -> int:
    system = run.after.systems["101"]
    return int(system.planet_units.get("pl2", {}).get("p1", {}).get("infantry", 0))


def _td_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="technologies:td",
        setup=_td_setup,
        act=_td_act,
        expect_official=lambda run: _check(
            _td_moved(run) == 0, "official Transit Diodes: no ground-combat clause"
        ),
        expect_pax=lambda run: _check(
            _td_moved(run) == 2
            and "td" in run.after.players["p1"].exhausted_technologies
            and run.entry is not None
            and _has_fact(run, "tech_exhausted", "td"),
            "PAX Transit Diodes: all ground forces leave the combat, feed entry",
        ),
        outcome=_td_moved,
        label="combat:round",
        visible=True,
    )


# ===================================================================================== the cases


CASES = {
    "amd": _amd_case,
    "gls": _gls_case,
    "ps": _ps_case,
    "nm": _nm_case,
    "md": _md_case,
    "st": _st_case,
    "da": _da_case,
    "asc": _asc_case,
    "gd": _gd_case,
    "td": _td_case,
}

FACTORIES: dict[str, Any] = {
    "amd": _duel_state,
    "gls": _sc_state,
    "ps": _afb_state,
    "nm": _duel_state,
    "md": _md_state,
    "st": _duel_state,
    "da": _da_state,
    "asc": _duel_state,
    "gd": _duel_state,
    "td": _td_state,
}


@pytest.mark.parametrize("alias", sorted(CASES))
def test_pax_generic_technology(
    alias: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    result = run_pax_case(
        CASES[alias](), state_factory=FACTORIES[alias],
        official=registry, pax=pax_registry,
    )
    assert result.pax.mode != result.official.mode


# ===================================================================================== the clauses


def _ground_state(seed: int = 1) -> GameState:
    state = battle_state(
        {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
        planet={"p1": {"pds": 1, "infantry": 1}, "p2": {"infantry": 1}},
        seed=seed,
    )
    state.tactical_step = TacticalStep.INVASION
    return state


def test_pax_plasma_scoring_rolls_extra_space_cannon_and_bombardment_dice(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The PAX registration reaches the real rolls, not only the hook table."""
    from tests.test_battle import _grid as battle_grid
    from tests.test_space_cannon import _grid as cannon_grid
    from tests.test_space_cannon import _state as cannon_state

    for reg in (registry, pax_registry):
        with bound_registry(reg):
            state = cannon_state(
                pds={"p1": 1}, ships={"p2": {"cruiser": 1}}, techs={"p1": ["ps"]}
            )
            opened = space_cannon.open_offense(state, cannon_grid(), reg)
            shooters = space_cannon.offense_shooters(state, cannon_grid(), reg, "p1")
            fired = space_cannon.fire_offense(
                opened, cannon_grid(), reg, "p1", "p2",
                plasma_unit=shooters[0].key,
            )
            entry = space_cannon.read_log(fired)[-1]["rolls"][0]
            assert entry["extraDice"] == 1

            ground = battle_state(
                {"p1": {"warsun": 1}},
                planet={"p1": {"infantry": 1}, "p2": {"infantry": 1}},
            )
            ground.systems["000"].system_id = "18"
            ground.systems["000"].planet_units = {
                "mr": {"p1": {"infantry": 1}, "p2": {"infantry": 1}}
            }
            ground.systems["000"].planet_owners = {"mr": "p2"}
            ground.players["p1"].technologies = ["ws", "ps"]
            ground.tactical_step = TacticalStep.INVASION
            started = battle.start_combat(ground, battle_grid(), reg, "mr")
            started.invasion = InvasionState(
                position="000", attacker="p1", phase=InvasionPhase.GROUND_COMBAT
            )
            combat_bombardment.roll(
                started, reg, "p1", picks={"technologies:ps": "auto"}
            )
            assert started.active_combat is not None
            roll = started.active_combat.log[-1]["rolls"]["p1"][0]
            assert roll["extraDice"] == 1


def _magen_offer(state: GameState) -> Any:
    offer = next(
        (o for o in state.pending_offers if "Magen Defense Grid" in o.label), None
    )
    assert offer is not None, [o.label for o in state.pending_offers]
    return offer


@pax_ruling("C_technology/magen-defense-grid/2")
def test_pax_magen_produces_one_hit_per_planetary_shield_unit(
    pax_registry: StaticDataRegistry,
) -> None:
    """The owner of the technology picks a target for each hit before the hits are produced."""
    from tests.test_battle import _grid

    state = _ground_state()
    state.systems["000"].planet_units["pl"]["p1"] = {"pds": 2, "infantry": 1}
    state.systems["000"].planet_units["pl"]["p2"] = {"infantry": 2}
    _techs(state, "p1", "md")
    grid = _grid()
    with bound_registry(pax_registry):
        started = battle.start_combat(state, grid, pax_registry, "pl")
        assert started.active_combat is not None
        offer = _magen_offer(started)
        assert offer.player_id == "p1"  # the Magen owner assigns, not the victim
        inputs = offers.offer_view(started, pax_registry, offer)["inputs"]
        assert [item["key"] for item in inputs] == ["target_1", "target_2"]
        assert [o["value"] for o in inputs[0]["options"]] == ["infantry"]
        started = offers.accept(
            started, grid, pax_registry, "p1", offer.id,
            {"target_1": "infantry", "target_2": "infantry"},
        )
        combat = started.active_combat
        assert combat is not None
        assert combat.pending_hits == {"p2": 2}
        assert combat.step is CombatStep.ASSIGN
        target = combat.hit_targets["p2"]
        assert target["per_type"] == {"infantry:undamaged": 2}
        assert target["chooser"] == "p1"
        started = battle.assign_combat_hits(
            started, grid, pax_registry, "p2",
            sustain={}, destroy={"infantry": 2}, destroy_damaged={},
        )
    assert started.systems["000"].planet_units["pl"].get("p2", {}) == {}


@pax_ruling("C_technology/magen-defense-grid/2")
def test_pax_magen_owner_picks_which_ground_force_takes_each_hit(
    pax_registry: StaticDataRegistry,
) -> None:
    """The victim may only cancel the hit of the unit the Magen owner named (SUSTAIN DAMAGE)."""
    from tests.test_battle import _grid

    state = _ground_state()
    state.systems["000"].planet_units["pl"]["p1"] = {"pds": 2, "infantry": 1}
    state.systems["000"].planet_units["pl"]["p2"] = {"mech": 1, "infantry": 2}
    _techs(state, "p1", "md")
    grid = _grid()
    with bound_registry(pax_registry):
        started = battle.start_combat(state, grid, pax_registry, "pl")
        offer = _magen_offer(started)
        started = offers.accept(
            started, grid, pax_registry, "p1", offer.id,
            {"target_1": "mech", "target_2": "infantry"},
        )
        with pytest.raises(ValueError):  # the mech hit cannot be assigned to infantry
            battle.assign_combat_hits(
                started, grid, pax_registry, "p2",
                sustain={}, destroy={"infantry": 2}, destroy_damaged={},
            )
        started = battle.assign_combat_hits(
            started, grid, pax_registry, "p2",
            sustain={"mech": 1}, destroy={"infantry": 1}, destroy_damaged={},
        )
    system = started.systems["000"]
    assert system.planet_units["pl"]["p2"] == {"mech": 1, "infantry": 1}
    assert damage.damaged_count(system, "pl", "p2", "mech") == 1


@pax_ruling("C_technology/magen-defense-grid/2")
def test_pax_magen_typed_target_reaches_the_assign_window(
    pax_registry: StaticDataRegistry,
) -> None:
    """The victim's assign UI gets the per-type requirement (``hitTargets[...].perType``)."""
    from tests.test_battle import _grid as battle_grid

    state = _ground_state()
    state.systems["000"].planet_units["pl"]["p1"] = {"pds": 2, "infantry": 1}
    state.systems["000"].planet_units["pl"]["p2"] = {"infantry": 1, "mech": 1}
    state.players["p1"].faction = "sol"
    state.players["p2"].faction = "letnev"
    state.decks.content_set = "pax-1.1"
    state.active_system = "000"
    _techs(state, "p1", "md")
    client = _api_client(state, pax_registry)
    client.app.state.ctx.set_map(battle_grid())
    started = client.post("/tactical/battle/start", json={"planet": "pl"})
    assert started.status_code == 200, started.text
    offers = client.get("/offers", params={"player_id": "p1"}).json()["offers"]
    offer = next(o for o in offers if "Magen Defense Grid" in o["label"])
    accepted = client.post("/offers/accept", json={
        "actor_id": "p1", "offer_id": offer["id"],
        "params": {"target_1": "infantry", "target_2": "mech"},
    })
    assert accepted.status_code == 200, accepted.text
    view = client.get("/tactical/battle").json()
    ((target_key, target),) = view["hitTargets"].items()
    assert target_key  # the victim's side key (faction key in a game with factions)
    assert target["perType"] == {"infantry:undamaged": 1, "mech:undamaged": 1}
    assert target["chooser"] == "sol"  # the Magen owner's side key (p1 = Sol here)
    assert target["count"] == 2


@pax_ruling("C_technology/magen-defense-grid/1")
def test_pax_magen_war_sun_cannot_be_hit_by_direct_hit(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    state = _ground_state()
    _techs(state, "p1", "md")
    _techs(state, "p2", "md")  # the victim's own Magen protects its war sun
    with bound_registry(registry):
        assert reaction_hooks._direct_hit_immune(state, "p1", "warsun") is False  # noqa: SLF001
    with bound_registry(pax_registry):
        assert reaction_hooks._direct_hit_immune(state, "p1", "warsun") is True  # noqa: SLF001
        assert reaction_hooks._direct_hit_immune(state, "p1", "cruiser") is False  # noqa: SLF001


def test_pax_graviton_pds_shows_in_the_battle_view(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The assign window is fed by ``api/routers/battle.py`` (``battle.assign_units``): in a PAX
    game the PDS is a shield row there, in an official game it is not a row at all."""
    from tests.test_battle import _grid as battle_grid

    for reg in (registry, pax_registry):
        state = battle_state(
            {"p1": {"cruiser": 2}, "p2": {"carrier": 1}},
            planet={"p2": {"pds": 1}},
        )
        state.players["p1"].faction = "sol"
        state.players["p2"].faction = "letnev"
        state.players["p2"].technologies = ["gls"]
        state.decks.content_set = "pax-1.1" if reg is pax_registry else "official"
        client = _api_client(state, reg)
        client.app.state.ctx.set_map(battle_grid())
        started = client.post("/tactical/battle/start", json={})
        assert started.status_code == 200, started.text
        view = client.get("/tactical/battle").json()
        defender = next(
            side for side in (view["attacker"], view["defender"])
            if side["faction"] == "letnev"
        )
        rows = [u for u in defender["units"] if u["baseType"] == "pds"]
        if reg is pax_registry:
            assert len(rows) == 1
            assert rows[0]["shield"] is True
            assert rows[0]["sustain"] is True
            assert rows[0]["sustainable"] == 1
        else:
            assert rows == []


# ================================================================= Graviton clause 2 (SHIELD)


def _graviton_hit_state(
    registry: StaticDataRegistry,
    space: dict[str, dict[str, int]],
    planet: dict[str, dict[str, int]] | None = None,
    *,
    techs: tuple[str, ...] = ("gls",),
    ground: bool = False,
) -> GameState:
    """A combat where p2 (the owner of Graviton) waits for exactly one hit to assign.

    ``planet`` = units placed on ``pl`` (so a PDS may stand there); ``ground`` = the combat is a
    ground combat on that planet, otherwise a space combat of the system.
    """
    from tests.test_battle import _grid as battle_grid
    from tests.test_battle import _seek as battle_seek

    step = TacticalStep.INVASION if ground else TacticalStep.SPACE_COMBAT
    state = battle_state(space, planet=planet, step=step)
    state.players["p2"].technologies = list(techs)
    with bound_registry(registry):
        started = battle.start_combat(
            state, battle_grid(), registry, "pl" if ground else None
        )
        return battle_seek(
            started,
            lambda s: battle.roll_round(s, battle_grid(), registry),
            lambda s: s.active_combat is not None
            and s.active_combat.pending_hits.get("p2", 0) == 1,
        )


@pax_ruling("C_technology/graviton-laser-system/5")
def test_pax_graviton_planetary_shield_cancels_a_hit_on_another_unit(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """In space combat a PDS with the card cancels the hit assigned to a ship (the card's "any of
    your units"), and the PDS is the damaged unit; the official card does nothing of the kind."""
    from tests.test_battle import _grid as battle_grid
    from tests.test_battle import _seek as battle_seek

    with bound_registry(pax_registry):
        pax_state = battle_state(
            {"p1": {"cruiser": 4}, "p2": {"carrier": 1}},
            planet={"p2": {"pds": 1}},
            step=TacticalStep.SPACE_COMBAT,
        )
        pax_state.players["p2"].technologies = ["gls"]
        started = battle.start_combat(pax_state, battle_grid(), pax_registry)
        rolled = battle_seek(
            started,
            lambda s: battle.roll_round(s, battle_grid(), pax_registry),
            lambda s: s.active_combat is not None
            and s.active_combat.pending_hits.get("p2", 0) == 1,
        )
        units = {
            u.base_type: u for u in battle.assign_units(
                rolled, battle_grid(), pax_registry, "p2"
            )
        }
        assert units["pds"].shield and units["pds"].sustainable == 1
        official_units = {}
        with bound_registry(registry):
            official_units = {
                u.base_type: u for u in battle.assign_units(
                    rolled, battle_grid(), registry, "p2"
                )
            }
        assert "pds" not in official_units  # the official card grants no SUSTAIN DAMAGE
        assigned = battle.assign_combat_hits(
            rolled, battle_grid(), pax_registry, "p2",
            sustain={"pds": 1}, destroy={}, destroy_damaged={},
        )
    assert assigned.systems["000"].space_units["p2"] == {"carrier": 1}
    assert damage.damaged_count(assigned.systems["000"], "pl", "p2", "pds") == 1


def test_official_graviton_has_no_pds_sustain(
    registry: StaticDataRegistry,
) -> None:
    """Without the PAX version the PDS is not in the assignment at all."""
    from tests.test_battle import _grid as battle_grid

    rolled = _graviton_hit_state(
        registry, {"p1": {"cruiser": 4}, "p2": {"carrier": 1}},
        planet={"p2": {"pds": 1}},
    )
    with bound_registry(registry):
        assert not [
            u for u in battle.assign_units(rolled, battle_grid(), registry, "p2") if u.shield
        ]
        with pytest.raises(ValueError, match="no pds in this combat"):
            battle.assign_combat_hits(
                rolled, battle_grid(), registry, "p2",
                sustain={"pds": 1}, destroy={}, destroy_damaged={},
            )


def test_pax_graviton_shield_cancels_a_ground_combat_hit(
    pax_registry: StaticDataRegistry,
) -> None:
    """The card says "in the same system": in a ground combat the PDS on the planet cancels the
    hit that would destroy an infantry."""
    from tests.test_battle import _grid as battle_grid

    rolled = _graviton_hit_state(
        pax_registry,
        {"p1": {"cruiser": 2}},
        planet={"p1": {"infantry": 1}, "p2": {"infantry": 1, "pds": 1}},
        ground=True,
    )
    with bound_registry(pax_registry):
        assigned = battle.assign_combat_hits(
            rolled, battle_grid(), pax_registry, "p2",
            sustain={"pds": 1}, destroy={}, destroy_damaged={},
        )
    assert assigned.systems["000"].planet_units["pl"]["p2"]["infantry"] == 1
    assert damage.damaged_count(assigned.systems["000"], "pl", "p2", "pds") == 1


def test_pax_graviton_shield_needs_the_card(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_battle import _grid as battle_grid

    rolled = _graviton_hit_state(
        pax_registry, {"p1": {"cruiser": 4}, "p2": {"carrier": 1}},
        planet={"p2": {"pds": 1}}, techs=(),
    )
    with bound_registry(pax_registry):
        assert not [
            u for u in battle.assign_units(rolled, battle_grid(), pax_registry, "p2")
            if u.shield
        ]



@pax_ruling("C_technology/duranium-armor/3")
def test_pax_duranium_offers_a_free_repair_without_sustain(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _da_state(1)
    _techs(state, "p1", "da")
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.COMBAT_ROUND, Moment.END,
            ctx={
                "kind": "space", "round": 1, "position": "000", "planet": "",
                "attacker": "p1", "defender": "p2", "phase": "combat", "sustained": {},
            },
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        accepted = triggers.accept_offer(state, "p1", offer.id, {"unit": "dreadnought"})
    assert damage.damaged_count(accepted.systems["000"], "space", "p1", "dreadnought") == 0
    from src.core.activity import derive_activity

    entry = derive_activity("offer:accept:of1", state, accepted)
    assert entry is not None
    assert any(
        f.type == "repaired" and f.value == "dreadnought" for f in entry.facts
    )


@pax_ruling("C_technology/duranium-armor/4")
def test_pax_duranium_pays_a_resource_after_sustain(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _da_state(1)
    _techs(state, "p1", "da")
    state.players["p1"].trade_goods = 1
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.COMBAT_ROUND, Moment.END,
            ctx={
                "kind": "space", "round": 1, "position": "000", "planet": "",
                "attacker": "p1", "defender": "p2", "phase": "combat",
                "sustained": {"p1": {"dreadnought": 1}},
            },
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        accepted = triggers.accept_offer(
            state, "p1", offer.id,
            {"unit": "dreadnought", "planets": [], "trade_goods": 1},
        )
    assert accepted.players["p1"].trade_goods == 0
    assert damage.damaged_count(accepted.systems["000"], "space", "p1", "dreadnought") == 0


def test_pax_duranium_no_offer_when_the_paid_repair_is_unaffordable(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _da_state(1)
    _techs(state, "p1", "da")
    state.players["p1"].trade_goods = 0
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.COMBAT_ROUND, Moment.END,
            ctx={
                "kind": "space", "round": 1, "position": "000", "planet": "",
                "attacker": "p1", "defender": "p2", "phase": "combat",
                "sustained": {"p1": {"dreadnought": 1}},
            },
        )
    assert not [o for o in state.pending_offers if o.player_id == "p1"]


def test_pax_assault_cannon_start_of_combat_is_unchanged(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_battle import _grid

    state = battle_state({"p1": {"cruiser": 3}, "p2": {"destroyer": 1}})
    _techs(state, "p1", "asc")
    with bound_registry(pax_registry):
        started = battle.start_combat(state, _grid(), pax_registry)
    assert started.systems["000"].space_units.get("p2", {}) == {}


def test_pax_gravity_drive_ready_for_one_resource_after_an_anomaly(
    pax_registry: StaticDataRegistry,
) -> None:
    state = battle_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    _techs(state, "p1", "gd")
    state.players["p1"].exhausted_technologies = ["gd"]
    state.players["p1"].trade_goods = 1
    state.gravity_drive_used = True  # the +1 was used in this tactical action
    state.systems["000"].system_id = "113"  # gravity rift
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p1",
            ctx={
                "player": "p1", "position": "101", "from": "000",
                "route": ["000", "101"], "ships": {"cruiser": 1},
            },
        )
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        accepted = triggers.accept_offer(
            state, "p1", offer.id, {"planets": [], "trade_goods": 1}
        )
    assert accepted.players["p1"].trade_goods == 0
    assert "gd" not in accepted.players["p1"].exhausted_technologies


def test_pax_gravity_drive_recharge_needs_the_bonus_used(
    pax_registry: StaticDataRegistry,
) -> None:
    state = battle_state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    _techs(state, "p1", "gd")
    state.players["p1"].exhausted_technologies = ["gd"]
    state.players["p1"].trade_goods = 1
    state.systems["000"].system_id = "113"  # gravity rift
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p1",
            ctx={
                "player": "p1", "position": "101", "from": "000",
                "route": ["000", "101"], "ships": {"cruiser": 1},
            },
        )
    assert not [o for o in state.pending_offers if o.player_id == "p1"]


# ===================================================================================== Sarween


def _sarween_state(seed: int = 1) -> GameState:
    """A home-system space dock using PRODUCTION; the PAX second clause is available."""
    state = battle_state({"p1": {"cruiser": 1}}, seed=seed)
    state.tactical_step = TacticalStep.PRODUCTION
    system = state.systems["000"]
    system.system_id = "18"  # Mecatol Rex: a real production planet
    system.planet_units = {"mr": {"p1": {"spacedock": 1}}}
    system.planet_owners = {"mr": "p1"}
    state.players["p1"].home_position = "000"
    state.players["p1"].technologies = ["st"]
    state.players["p1"].trade_goods = 3
    return state


def test_pax_sarween_exhaust_clause_discounts_per_home_dock(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _sarween_state()
    orders = [production.ProductionOrder(base_type="cruiser", count=1)]
    with bound_registry(pax_registry):
        assert production.sarween_can_exhaust(state, pax_registry, "p1") is True
        plain = production.order_cost(state, pax_registry, "p1", orders)
        boosted = production.order_cost(
            state, pax_registry, "p1", orders, exhaust_sarween=True
        )
    assert plain == 1.0  # 2 cost - 1 official Sarween clause
    assert boosted == 0.0  # -1 more for the one home-system dock


@pax_ruling("C_technology/sarween-tools/2")
def test_pax_sarween_exhaust_clause_needs_a_home_dock_using_production(
    pax_registry: StaticDataRegistry,
) -> None:
    orders = [production.ProductionOrder(base_type="cruiser", count=1)]
    away = _sarween_state()
    away.players["p1"].home_position = "101"
    with bound_registry(pax_registry):
        assert production.sarween_can_exhaust(away, pax_registry, "p1") is False
        with pytest.raises(ValueError, match="Sarween Tools cannot be exhausted"):
            production.order_cost(
                away, pax_registry, "p1", orders, exhaust_sarween=True
            )


@pax_ruling("C_technology/sarween-tools/4")
def test_pax_sarween_exhaust_is_available_with_a_standalone_grant(
    pax_registry: StaticDataRegistry,
) -> None:
    """Construction / Warfare grants are regular dock PRODUCTION uses (R55 §55.4)."""
    state = _sarween_state()
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", units=3, standalone=True
    )
    with bound_registry(pax_registry):
        assert production.sarween_can_exhaust(state, pax_registry, "p1") is True


def test_official_sarween_has_no_exhaust_clause(
    registry: StaticDataRegistry,
) -> None:
    """The second clause is PAX text: an official game must not apply it."""
    from tests.test_battle import _grid

    state = _sarween_state()
    orders = [production.ProductionOrder(base_type="cruiser", count=1)]
    with bound_registry(registry):
        assert production.sarween_pax(registry) is False
        assert production.sarween_can_exhaust(state, registry, "p1") is False
        with pytest.raises(ValueError, match="official game"):
            production.order_cost(
                state, registry, "p1", orders, exhaust_sarween=True
            )
        with pytest.raises(ValueError, match="official game"):
            production.produce(
                state, _grid(), registry, "p1", orders, exhaust_sarween=True
            )


def _api_client(state: GameState, registry: StaticDataRegistry) -> Any:
    from fastapi.testclient import TestClient

    from src.api.app import create_app
    from src.core.event_store import EventStore

    return TestClient(
        create_app(
            registry=registry, store=EventStore(":memory:"), initial_state=state
        )
    )


def test_sarween_exhaust_is_offered_and_used_through_the_api_in_pax(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _sarween_state()
    state.players["p1"].faction = "sol"
    state.decks.content_set = "pax-1.1"
    client = _api_client(state, pax_registry)
    view = client.get("/tactical/production/view").json()
    assert view["sarween"] == {"ready": True, "discount": 1}

    response = client.post(
        "/tactical/produce",
        json={
            "faction": "sol",
            "orders": [{"baseType": "cruiser", "count": 1}],
            "exhaust_sarween": True,
        },
    )
    assert response.status_code == 200, response.text
    after = response.json()["state"]
    assert after["players"]["p1"]["exhausted_technologies"] == ["st"]
    assert after["players"]["p1"]["trade_goods"] == 3  # both clauses covered the cost


def test_official_api_rejects_exhaust_sarween(
    registry: StaticDataRegistry,
) -> None:
    state = _sarween_state()
    state.players["p1"].faction = "sol"
    state.decks.content_set = "official"
    client = _api_client(state, registry)
    view = client.get("/tactical/production/view").json()
    assert view["sarween"] == {"ready": False, "discount": 0}

    response = client.post(
        "/tactical/produce",
        json={
            "faction": "sol",
            "orders": [{"baseType": "cruiser", "count": 1}],
            "exhaust_sarween": True,
        },
    )
    assert response.status_code == 422
    assert "official game" in response.json()["detail"]


@pax_ruling("C_technology/sarween-tools/5")
def test_pax_sarween_produce_exhausts_the_card(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_battle import _grid

    state = _sarween_state()
    orders = [production.ProductionOrder(base_type="cruiser", count=1)]
    with bound_registry(pax_registry):
        produced = production.produce(
            state, _grid(), pax_registry, "p1", orders, exhaust_sarween=True
        )
    assert produced.players["p1"].exhausted_technologies == ["st"]
    assert produced.players["p1"].trade_goods == 3  # both clauses covered the cost


def test_pax_transit_diodes_offers_only_another_planet_with_a_structure(
    pax_registry: StaticDataRegistry,
) -> None:
    state = battle_state(
        {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
        planet={"p1": {"infantry": 2, "pds": 1}, "p2": {"infantry": 1}},
    )
    state.systems["000"].planet_owners["pl"] = "p1"
    _techs(state, "p1", "td")
    with bound_registry(pax_registry):
        triggers.fire(
            state, GameEvent.COMBAT_ROUND, Moment.START,
            ctx={
                "kind": "ground", "round": 1, "position": "000", "planet": "pl",
                "attacker": "p1", "defender": "p2",
            },
        )
    assert not [o for o in state.pending_offers if o.player_id == "p1"]


# ===================================================================================== Class C


def _asteroid_state(technologies: list[str], command_token: bool) -> GameState:
    system = SystemState(position="102", system_id="115")  # 115 = asteroid field
    if command_token:
        system.command_tokens = ["p1"]
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", technologies=technologies),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={"102": system},
    )


def test_pax_antimass_unlocks_helmsman_asteroid_destinations(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    helmsman = factions.l1z1x.hero_destinations
    with bound_registry(registry):
        assert helmsman(_asteroid_state([], False), "p1") == []
        assert helmsman(_asteroid_state(["amd"], False), "p1") == ["102"]
    with bound_registry(pax_registry):
        assert helmsman(_asteroid_state(["amd"], False), "p1") == ["102"]


def test_pax_antimass_unlocks_helix_protocol_asteroid_destinations(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    helix = factions.argent.helix_destinations
    with bound_registry(registry):
        assert helix(_asteroid_state([], True), "p1") == []
        assert helix(_asteroid_state(["amd"], True), "p1") == ["102"]
    with bound_registry(pax_registry):
        assert helix(_asteroid_state(["amd"], True), "p1") == ["102"]


# =====================================================================================
# PAX ruling points (T-0387): technologies general + Antimass/Graviton/Plasma/Neural/
# Magen/Sarween/Duranium. The official-set versions of several clauses live in
# ``tests/rulings_general/test_rulings_technology.py``; these rerun them on the PAX
# content set, because an official-set proof alone does not prove a PAX point.
# =====================================================================================


def _research_state(registry_: StaticDataRegistry, techs: list[str]) -> GameState:
    from tests.test_technology import _state as _research

    return _research(registry_, techs, [])


def _first_pax(registry_: StaticDataRegistry, color: str, symbols: int) -> str:
    from tests.test_technology import _first

    return _first(registry_, color, symbols)


@pax_ruling("C_technology/technologies/1")
def test_pax_unit_upgrade_has_no_colour_and_meets_no_prerequisite(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        upgrades = [
            tech
            for tech in technology.generic_pool(pax_registry).values()
            if technology.UNIT_UPGRADE in tech.types
        ]
        assert upgrades
        assert all(technology.tech_color(tech) is None for tech in upgrades)
        state = _research_state(pax_registry, ["cr2"])
        assert technology.owned_colors(state, pax_registry, "p1").total() == 0
        tier1 = _first_pax(pax_registry, "BIOTIC", 1)
        with pytest.raises(ValueError, match="missing 1× biotic"):
            technology.research(state, pax_registry, "p1", tier1)


@pax_ruling("C_technology/technologies/2")
def test_pax_exhausted_technology_still_satisfies_prerequisites(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        tier0 = _first_pax(pax_registry, "BIOTIC", 0)
        tier1 = _first_pax(pax_registry, "BIOTIC", 1)
        state = _research_state(pax_registry, [tier0])
        state.players["p1"].exhausted_technologies = [tier0]
        assert technology.owned_colors(state, pax_registry, "p1")["BIOTIC"] == 1
        assert technology.missing_prerequisites(
            state, pax_registry, "p1", pax_registry.technologies[tier1]
        ).total() == 0
        done = technology.research(state, pax_registry, "p1", tier1)
        assert tier1 in done.players["p1"].technologies


@pax_ruling("C_technology/technologies/3")
def test_pax_gaining_ignores_prerequisites_but_researching_does_not(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        state = _research_state(pax_registry, [])
        card = pax_registry.technologies["dd2"]
        assert technology.missing_prerequisites(state, pax_registry, "p1", card).total() == 2
        with pytest.raises(ValueError, match="Prerequisites not met"):
            technology.research(state, pax_registry, "p1", "dd2")
        gained = technology.gain_technology(state, pax_registry, "p1", "dd2")
        assert "dd2" in gained.players["p1"].technologies


@pax_ruling("C_technology/technologies/4")
def test_pax_faction_unit_upgrade_blocks_the_generic_upgrade(
    pax_registry: StaticDataRegistry,
) -> None:
    """Sol owns Spec Ops II (``so2``), whose ``base_upgrade`` is the generic ``inf2``."""
    with bound_registry(pax_registry):
        state = _research_state(pax_registry, [])  # p1 = Sol in the research helper
        pool = technology.tech_pool(state, pax_registry, "p1")
        assert "so2" in pool
        assert "inf2" not in pool  # replaced by the faction upgrade for that unit type
        with pytest.raises(ValueError, match="not in your technology deck"):
            technology.plan_research(state, pax_registry, "p1", "inf2", [])
        with pytest.raises(ValueError, match="not in your technology deck"):
            technology.gain_technology(state, pax_registry, "p1", "inf2")


@pax_ruling("C_technology/technologies/5")
def test_pax_breakthrough_is_not_a_technology(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        state = _research_state(pax_registry, [])  # Sol, synergy BIOTIC/CYBERNETIC
        state.players["p1"].breakthrough_unlocked = True
        breakthrough = pax_registry.breakthrough_for_faction("sol")
        assert breakthrough is not None and "BIOTIC" in breakthrough.synergy
        assert breakthrough.id not in pax_registry.technologies
        assert breakthrough.id not in state.players["p1"].technologies
        # It meets no technology prerequisite ...
        assert technology.owned_colors(state, pax_registry, "p1").total() == 0
        tier1 = _first_pax(pax_registry, "BIOTIC", 1)
        assert technology.missing_prerequisites(
            state, pax_registry, "p1", pax_registry.technologies[tier1]
        ).total() == 1
        # ... and no objective's technology requirement (the objective colour count).
        view = objective_progress.View(state, pax_registry, HexGrid(), "p1")
        assert sum(view.color_counts().values()) == 0


@pax_ruling("C_technology/technologies/6")
def test_pax_replaced_card_without_registration_is_inert(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """An official-only hook on a replaced card runs in an official game and never in PAX.

    ``dxa`` is replaced in the PAX set; this custom point carries only an official hook, so
    in a PAX game there is no registration left to run (R67 §67.8 point 7) - even though the
    PAX text repeats an official clause elsewhere.
    """
    from src.core.rules_hooks import SOURCE_TECHNOLOGY, HookKind, HookSource

    point = "test.pax_tech_generic_a.inert"
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red", technologies=["dxa"])}
    )

    def five(_state: GameState, _player: str, _ctx: Any) -> int:
        return 5

    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            point, HookSource(SOURCE_TECHNOLOGY, "dxa"), HookKind.MODIFY,
            covers="technologies:dxa",
        )(five)
        with bound_registry(registry):
            assert rules_hooks.modify(point, state, "p1", 0) == 5
        with bound_registry(pax_registry):
            assert rules_hooks.hooks_at(point, state, "p1") == []
            assert rules_hooks.modify(point, state, "p1", 0) == 0


def test_pax_antimass_has_no_space_cannon_modifier(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX 1.1 (P9): the card has no Space Cannon -1 clause (official only)."""
    from tests.test_invasion import _PL1
    from tests.test_invasion import _grid as inv_grid
    from tests.test_invasion import _state as inv_state
    from tests.test_space_cannon import _grid as cannon_grid
    from tests.test_space_cannon import _state as cannon_state

    with bound_registry(pax_registry):
        # Space Cannon Offense: p2's PDS fire at p1, who owns Antimass Deflectors.
        state = cannon_state(
            pds={"p2": 3}, ships={"p1": {"destroyer": 2}}, techs={"p1": ["amd"]}
        )
        opened = space_cannon.open_offense(state, cannon_grid(), pax_registry)
        fired = space_cannon.fire_offense(opened, cannon_grid(), pax_registry, "p2", "p1")
        assert _sc_modifier(fired) == 0

        # Space Cannon Defense: no modifier either.
        def defense(techs: list[str]) -> int:
            grid = inv_grid()
            inv = inv_state(
                {"p1": {"infantry": 2}}, {_PL1: {"p2": {"pds": 2}}}, {_PL1: "p2"}
            )
            inv.players["p1"].technologies = techs
            inv = invasion.begin_invasion(inv, grid, pax_registry)
            inv = invasion.commit_ground_forces(inv, pax_registry, {_PL1: {"infantry": 2}})
            inv = invasion.advance(inv, grid, pax_registry)
            done = invasion.defense_fire(inv, grid, pax_registry, _PL1)
            assert done.invasion is not None
            return int(done.invasion.log[-1]["rolls"][0]["modifier"])

        assert defense([]) == 0
        assert defense(["amd"]) == 0


@pax_ruling("C_technology/antimass-deflectors/2")
def test_pax_antimass_lost_ships_leave_but_cannot_enter_or_pass(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_movement import _line_grid, _state_with_destroyer_at

    with bound_registry(pax_registry):
        # Gained then lost: the ships are in the asteroid field (101) with no Antimass.
        state = _state_with_destroyer_at("101", "000")
        state.players["p1"].technologies = []
        assert state.systems["101"].space_units["p1"]["destroyer"] == 2  # they may stay
        leave_grid = _line_grid([("000", "18", set()), ("101", "20", {"ASTEROID_FIELD"})])
        ok, reason = movement.can_move(state, leave_grid, pax_registry, "101", "destroyer", "p1")
        assert ok, reason  # ... and move out
        enter_grid = _line_grid([("000", "18", {"ASTEROID_FIELD"}), ("101", "20", set())])
        ok, _ = movement.can_move(state, enter_grid, pax_registry, "101", "destroyer", "p1")
        assert not ok  # but cannot move back in
        # Through: a straight line 000 - 101(asteroid) - 201, within a destroyer's move.
        line = HexGrid()
        for pos, q in (("000", 0), ("101", 1), ("201", 2)):
            anomalies = {"ASTEROID_FIELD"} if pos == "101" else set()
            line.place_system(pos, "20", anomalies=anomalies, hex_override=Hex(q, 0, -q))
        line.build_edges()
        start = _state_with_destroyer_at("000", "201")  # destination = the active system
        ok, _ = movement.can_move(start, line, pax_registry, "000", "destroyer", "p1")
        assert not ok
        start.players["p1"].technologies = ["amd"]
        ok, reason = movement.can_move(start, line, pax_registry, "000", "destroyer", "p1")
        assert ok, reason


def _fire_amd_retreat(state: GameState) -> None:
    triggers.fire(
        state, GameEvent.RETREAT_DECLARED, Moment.AFTER, subject="p1",
        ctx={
            "player": "p1", "kind": "space", "position": "000",
            "attacker": "p1", "defender": "p2",
        },
    )


@pax_ruling("C_technology/antimass-deflectors/3")
def test_pax_antimass_retreat_penalty_is_space_only_for_that_round(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _duel_state(1)
    _techs(state, "p1", "amd")
    with bound_registry(pax_registry):
        _fire_amd_retreat(state)
        effects = [e for e in state.active_effects if e.key == "pax_amd_retreat"]
        assert len(effects) == 1
        assert effects[0].owner == "p2"  # the opponent's rolls carry the penalty
        assert effects[0].scope == Duration.COMBAT_ROUND
        roll = rules_hooks.POINT_COMBAT_ROLL_MODIFIER
        assert rules_hooks.modify(roll, state, "p2", 0, {"kind": "space"}) == -1
        assert rules_hooks.modify(roll, state, "p2", 0, {"kind": "ground"}) == 0
        assert rules_hooks.modify(roll, state, "p1", 0, {"kind": "space"}) == 0


@pax_ruling("C_technology/antimass-deflectors/4")
def test_pax_antimass_retreat_penalty_misses_anti_fighter_barrage(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core.dice import count_hits
    from tests.test_battle import _grid

    state = battle_state({"p1": {"fighter": 2}, "p2": {"destroyer": 1}})
    _techs(state, "p1", "amd")
    with bound_registry(pax_registry):
        started = battle.start_combat(state, _grid(), pax_registry)
        _fire_amd_retreat(started)
        # The combat-roll penalty really is live for p2 in this round ...
        assert rules_hooks.modify(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER, started, "p2", 0, {"kind": "space"}
        ) == -1
        resolved = battle.resolve_afb(started, _grid(), pax_registry)
        combat = resolved.active_combat
        assert combat is not None
        entry = next(e for e in combat.afb["p2"] if e.get("baseType") == "destroyer")
        # ... but the AFB roll itself is unmodified (effects on combat rolls skip AFB).
        assert entry["modifier"] == 0
        assert entry["hits"] == count_hits(entry["dice"], entry["hitsOn"])


@pax_ruling("C_technology/graviton-laser-system/1")
def test_pax_graviton_plus_one_every_die_including_borrowed(
    pax_registry: StaticDataRegistry,
) -> None:
    """Every die of the roll: the planet PDS group and a Ral Nel Linkship destroyer borrowing
    the space-area PDS's Space Cannon both roll at +1."""
    from tests.test_space_cannon import _grid as cannon_grid
    from tests.test_space_cannon import _state as cannon_state

    with bound_registry(pax_registry):
        state = cannon_state(
            pds={"p1": 2},
            ships={"p1": {"destroyer": 2, "pds": 1}, "p2": {"cruiser": 3}},
            techs={"p1": ["gls"]},
            seed=3,
        )
        state.players["p1"].faction = "ralnel"  # Linkship destroyers borrow structure cannon
        shooters = space_cannon.offense_shooters(state, cannon_grid(), pax_registry, "p1")
        assert any(s.borrowed == "pds" for s in shooters)
        opened = space_cannon.open_offense(state, cannon_grid(), pax_registry)
        fired = space_cannon.fire_offense(
            opened, cannon_grid(), pax_registry, "p1", "p2", exhaust_gls=True
        )
        rolls = [
            roll
            for entry in space_cannon.read_log(fired)
            if entry.get("roller") == "p1"
            for roll in entry["rolls"]
        ]
        assert len(rolls) >= 2  # the PDS group and the borrowed-cannon group
        assert all(roll["modifier"] == 1 for roll in rolls)


def _gls_pending_state(pax_registry: StaticDataRegistry, seed: int) -> GameState | None:
    """A PAX Graviton offense shot (3 PDS, +1) with exactly one hit pending assignment."""
    from tests.test_space_cannon import _grid as cannon_grid
    from tests.test_space_cannon import _state as cannon_state

    with bound_registry(pax_registry):
        state = cannon_state(
            pds={"p1": 3},
            ships={"p2": {"fighter": 2, "dreadnought": 2}},
            techs={"p1": ["gls"]},
            seed=seed,
        )
        opened = space_cannon.open_offense(state, cannon_grid(), pax_registry)
        fired = space_cannon.fire_offense(
            opened, cannon_grid(), pax_registry, "p1", "p2", exhaust_gls=True
        )
    pending = space_cannon.pending_hits(fired)
    return fired if pending is not None and pending.hits == 1 else None


@pax_ruling("C_technology/graviton-laser-system/2")
def test_pax_graviton_hits_may_still_be_sustained(
    pax_registry: StaticDataRegistry,
) -> None:
    fired = next(
        (s for seed in range(1, 41) if (s := _gls_pending_state(pax_registry, seed)) is not None),
        None,
    )
    assert fired is not None
    with bound_registry(pax_registry):
        assigned = space_cannon.assign_hits(
            fired, "p2", sustain={"dreadnought": 1}, registry=pax_registry
        )
    system = assigned.systems["000"]
    assert system.space_units["p2"]["dreadnought"] == 2  # canceled, not destroyed
    assert damage.damaged_count(system, "space", "p2", "dreadnought") == 1


@pax_ruling("C_technology/graviton-laser-system/3")
def test_pax_graviton_has_no_effect_in_space_cannon_defense(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_invasion import _PL1
    from tests.test_invasion import _grid as inv_grid
    from tests.test_invasion import _state as inv_state

    with bound_registry(pax_registry):
        grid = inv_grid()
        state = inv_state(
            {"p1": {"infantry": 2}}, {_PL1: {"p2": {"pds": 2}}}, {_PL1: "p2"}
        )
        state.players["p2"].technologies = ["gls"]  # the defender owns Graviton
        state = invasion.begin_invasion(state, grid, pax_registry)
        state = invasion.commit_ground_forces(state, pax_registry, {_PL1: {"infantry": 2}})
        state = invasion.advance(state, grid, pax_registry)
        done = invasion.defense_fire(state, grid, pax_registry, _PL1)
        assert done.invasion is not None
        roll = done.invasion.log[-1]["rolls"][0]
        assert roll["modifier"] == 0  # no PAX +1 in the Defense step either
        assert "gls" not in done.players["p2"].exhausted_technologies


@pax_ruling("C_technology/graviton-laser-system/4")
def test_pax_graviton_exhaust_gates_the_roll_and_forces_non_fighter_hits(
    pax_registry: StaticDataRegistry,
) -> None:
    """The exhaust decision gates the roll (a spent card cannot fire), the card is exhausted
    before any hit is assigned, and pending hits must land on non-fighters while able."""
    from tests.test_space_cannon import _grid as cannon_grid
    from tests.test_space_cannon import _state as cannon_state

    with bound_registry(pax_registry):
        spent = cannon_state(
            pds={"p1": 3}, ships={"p2": {"cruiser": 1}}, techs={"p1": ["gls"]}
        )
        spent.players["p1"].exhausted_technologies = ["gls"]
        opened = space_cannon.open_offense(spent, cannon_grid(), pax_registry)
        with pytest.raises(ValueError, match="not ready"):
            space_cannon.fire_offense(
                opened, cannon_grid(), pax_registry, "p1", "p2", exhaust_gls=True
            )
        assert space_cannon.read_log(opened) == []  # nothing was rolled

    fired = next(
        (s for seed in range(1, 41) if (s := _gls_pending_state(pax_registry, seed)) is not None),
        None,
    )
    assert fired is not None
    # Exhausted before the assignment window opens.
    assert "gls" in fired.players["p1"].exhausted_technologies
    assert space_cannon.pending_hits(fired) is not None
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="non-fighter"):
            space_cannon.assign_hits(
                fired, "p2", {"fighter": 1}, registry=pax_registry
            )
        assigned = space_cannon.assign_hits(
            fired, "p2", {"dreadnought": 1}, registry=pax_registry
        )
    assert assigned.systems["000"].space_units["p2"] == {"fighter": 2, "dreadnought": 1}


def _inv_bombard_state(
    space: dict[str, int], techs: list[str],
) -> GameState:
    from tests.test_invasion import _PL1, _PL2
    from tests.test_invasion import _state as inv_state

    state = inv_state(
        {"p1": space},
        {_PL1: {"p2": {"infantry": 1}}, _PL2: {"p2": {"infantry": 1}}},
        {_PL1: "p2", _PL2: "p2"},
    )
    state.players["p1"].technologies = techs
    state.players["p2"].controlled_planets = [_PL1, _PL2]
    return state


def _bombard_entries(state: GameState) -> list[dict[str, Any]]:
    assert state.invasion is not None
    return [e for e in state.invasion.log if e["phase"] == "BOMBARDMENT"]


@pax_ruling("C_technology/plasma-scoring/1")
def test_pax_plasma_one_extra_die_per_roll_however_many_units(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_invasion import _PL1, _PL2
    from tests.test_invasion import _grid as inv_grid
    from tests.test_space_cannon import _grid as cannon_grid
    from tests.test_space_cannon import _state as cannon_state

    with bound_registry(pax_registry):
        # Space Cannon: three PDS in one group roll 3 dice + exactly 1 Plasma die.
        state = cannon_state(
            pds={"p1": 3}, ships={"p2": {"cruiser": 1}}, techs={"p1": ["ps"]}
        )
        shooters = space_cannon.offense_shooters(state, cannon_grid(), pax_registry, "p1")
        opened = space_cannon.open_offense(state, cannon_grid(), pax_registry)
        fired = space_cannon.fire_offense(
            opened, cannon_grid(), pax_registry, "p1", "p2",
            plasma_unit=shooters[0].key,
        )
        roll = space_cannon.read_log(fired)[-1]["rolls"][0]
        assert roll["extraDice"] == 1 and len(roll["dice"]) == 4

        # Bombardment on two planets: the single Plasma die lands on one roll only.
        grid = inv_grid()
        inv = invasion.begin_invasion(
            _inv_bombard_state({"dreadnought": 2}, ["ps"]), grid, pax_registry
        )
        first = invasion.BombardAssignment("dreadnought", _PL1, 1)
        second = invasion.BombardAssignment("dreadnought", _PL2, 1)
        done = invasion.bombard(inv, grid, pax_registry, [first, second], plasma_unit=first.key)
        dice = {
            e["planet"]: sum(len(r["dice"]) for r in e["rolls"])
            for e in _bombard_entries(done)
        }
        assert dice == {_PL1: 2, _PL2: 1}


@pax_ruling("C_technology/plasma-scoring/2")
def test_pax_plasma_extra_die_on_each_defended_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_invasion import _PL1, _PL2
    from tests.test_invasion import _grid as inv_grid
    from tests.test_invasion import _state as inv_state

    with bound_registry(pax_registry):
        grid = inv_grid()
        state = inv_state(
            {"p1": {"infantry": 2}},
            {_PL1: {"p2": {"pds": 1}}, _PL2: {"p2": {"pds": 1}}},
            {_PL1: "p2", _PL2: "p2"},
        )
        state.players["p2"].technologies = ["ps"]
        state = invasion.begin_invasion(state, grid, pax_registry)
        state = invasion.commit_ground_forces(
            state, pax_registry, {_PL1: {"infantry": 1}, _PL2: {"infantry": 1}}
        )
        state = invasion.advance(state, grid, pax_registry)
        for planet in (_PL1, _PL2):
            shooter = invasion.defense_shooters(state, pax_registry, planet)[0]
            state = invasion.defense_fire(
                state, grid, pax_registry, planet, plasma_unit=shooter.key
            )
            assert state.invasion is not None
            roll = state.invasion.log[-1]["rolls"][0]
            assert roll["extraDice"] == 1 and len(roll["dice"]) == 2
            if state.invasion.defense_pending.get(planet, 0):
                need = invasion.required_defense_hits(state, grid, pax_registry, planet)
                state = invasion.assign_defense_hits(
                    state, grid, pax_registry, planet, sustain={},
                    destroy={"infantry": need}, destroy_damaged={},
                )


@pax_ruling("C_technology/plasma-scoring/3")
def test_pax_plasma_one_die_across_coexisting_bombardment_rolls(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_invasion import _PL1
    from tests.test_invasion import _grid as inv_grid

    with bound_registry(pax_registry):
        grid = inv_grid()
        base = _inv_bombard_state({"dreadnought": 3}, ["ps"])
        base.systems["000"].planet_units[_PL1] = {"p2": {"infantry": 1}, "p3": {"infantry": 2}}
        base.players["p3"] = PlayerState(player_id="p3", color="p3")
        base = invasion.begin_invasion(base, grid, pax_registry)
        vs_p2 = invasion.BombardAssignment("dreadnought", _PL1, 2, "p2")
        vs_p3 = invasion.BombardAssignment("dreadnought", _PL1, 1, "p3")
        done = invasion.bombard(
            base, grid, pax_registry, [vs_p2, vs_p3], plasma_unit=vs_p3.key
        )
        entries = {e["defender"]: e for e in _bombard_entries(done)}
        dice = {
            pid: sum(len(r["dice"]) for r in e["rolls"]) for pid, e in entries.items()
        }
        assert dice == {"p2": 2, "p3": 2}  # separate rolls, Plasma die on ONE of them


@pax_ruling("C_technology/plasma-scoring/4")
def test_pax_plasma_die_for_a_battlestation_space_dock(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_space_cannon import _grid as cannon_grid
    from tests.test_space_cannon import _state as cannon_state

    with bound_registry(pax_registry):
        state = cannon_state(ships={"p2": {"cruiser": 2}}, techs={"p1": ["ps"]})
        state.systems["000"].planet_units = {"pl": {"p1": {"spacedock": 1}}}
        dock = space_cannon.SpaceCannonShooter(
            player_id="p1", base_type="spacedock", unit_id="spacedock",
            name="Space Dock", count=1, hits_on=5, dice_per_unit=1,
            position="000", zone="pl", deep=False,
        )
        space_cannon.defer_dock_shot(state, dock)  # Experimental Battlestation choice
        shooters = space_cannon.offense_shooters(state, cannon_grid(), pax_registry, "p1")
        dock_shooter = next(s for s in shooters if s.base_type == "spacedock")
        opened = space_cannon.open_offense(state, cannon_grid(), pax_registry)
        fired = space_cannon.fire_offense(
            opened, cannon_grid(), pax_registry, "p1", "p2", plasma_unit=dock_shooter.key
        )
        rolls = space_cannon.read_log(fired)[-1]["rolls"]
        dock_roll = next(r for r in rolls if r["baseType"] == "spacedock")
        assert dock_roll["extraDice"] == 1 and len(dock_roll["dice"]) == 2


@pax_ruling("C_technology/plasma-scoring/5")
def test_pax_plasma_die_never_for_combat_rolls(pax_registry: StaticDataRegistry) -> None:
    """Trrakan Aun Zulok's rulings: AFB, Space Cannon and Bombardment only."""
    state = battle_state({"p1": {"destroyer": 1}, "p2": {"cruiser": 1}})
    _techs(state, "p1", "ps")
    with bound_registry(pax_registry):
        assert len(extra_dice.sources(state, "p1", POINT_COMBAT_AFB_EXTRA_DICE)) == 1
        assert len(extra_dice.sources(state, "p1", POINT_BOMBARDMENT_EXTRA_DICE)) == 1
        assert len(extra_dice.sources(state, "p1", rules_hooks.POINT_SPACE_CANNON_EXTRA_DICE)) == 1
        assert rules_hooks.modify(POINT_COMBAT_EXTRA_DICE, state, "p1", 0, {"kind": "space"}) == 0
        started = battle.start_combat(state, _grid_from_battle(), pax_registry)
        started = battle.resolve_afb(started, _grid_from_battle(), pax_registry)
        rolled = battle.roll_round(started, _grid_from_battle(), pax_registry)
        combat = rolled.active_combat
        assert combat is not None
        entry = next(
            r for r in combat.log[-1]["rolls"]["p1"] if r["baseType"] == "destroyer"
        )
        assert len(entry["dice"]) == 1  # a combat roll, not a unit-ability roll: no extra die
        assert not entry.get("extraDice")


def _grid_from_battle() -> Any:
    from tests.test_battle import _grid

    return _grid()


@pax_ruling("C_technology/plasma-scoring/6")
def test_pax_plasma_player_chooses_which_unit_rolls_the_die(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_space_cannon import _grid as cannon_grid
    from tests.test_space_cannon import _state as cannon_state

    with bound_registry(pax_registry):
        state = cannon_state(
            pds={"p1": 1}, pds_adjacent={"p1": 1},
            ships={"p2": {"cruiser": 2}}, techs={"p1": ["ps", "pds2"]},
        )
        shooters = space_cannon.offense_shooters(state, cannon_grid(), pax_registry, "p1")
        assert len(shooters) == 2  # the home PDS and the deep-space adjacent PDS
        remote = next(s for s in shooters if s.remote)
        opened = space_cannon.open_offense(state, cannon_grid(), pax_registry)
        with pytest.raises(ValueError, match="choose one of the units"):
            space_cannon.fire_offense(
                opened, cannon_grid(), pax_registry, "p1", "p2",
                plasma_unit="p1|000|pl|bogus",
            )
        fired = space_cannon.fire_offense(
            opened, cannon_grid(), pax_registry, "p1", "p2", plasma_unit=remote.key
        )
        rolls = space_cannon.read_log(fired)[-1]["rolls"]
        by_position = {r["position"]: r for r in rolls}
        assert by_position["101"]["extraDice"] == 1  # the chosen (remote) unit rolls it
        assert not by_position["000"].get("extraDice")


@pax_ruling("C_technology/neural-motivator/1")
def test_pax_neural_draw_bonus_only_in_the_status_step(
    pax_registry: StaticDataRegistry,
) -> None:
    """+1 card only on the status phase Draw Action Card step; Politics, Minister of
    Policy, Functioning Base and The Prophet's Tears each still draw exactly 1."""
    from src.core import card_draw
    from src.core.hooks import agendas_laws, relics_combat
    from src.core.strategy_cards import politics

    with bound_registry(pax_registry):
        # The status-phase draw itself: 2 cards instead of 1.
        state = GameState(
            phase=Phase.STATUS,
            players={
                "p1": PlayerState(player_id="p1", color="red", technologies=["nm"]),
                "p2": PlayerState(player_id="p2", color="blue"),
            },
        )
        state.decks.action_card_deck = ["a1", "a2", "a3", "a4"]
        drawn = status_phase._draw_action_cards(state, ["p1", "p2"])  # noqa: SLF001
        assert drawn["p1"] == 2 and drawn["p2"] == 1

        def hand_of(work: GameState) -> int:
            return len(work.players["p1"].private.action_cards)

        # Politics secondary: a fixed draw, unchanged by the technology.
        plain = GameState(players={"p1": PlayerState(player_id="p1", color="red")})
        plain.decks.action_card_deck = ["a1", "a2", "a3", "a4", "a5", "a6"]
        with_nm = plain.clone()
        with_nm.players["p1"].technologies = ["nm"]
        politics._secondary(plain, None, "p1", {})  # type: ignore[arg-type]
        politics._secondary(with_nm, None, "p1", {})  # type: ignore[arg-type]
        assert hand_of(plain) == hand_of(with_nm) == politics.ACTION_CARDS_DRAWN

        # Minister of Policy law (end of the status phase): still 1 card.
        policy = GameState(
            players={"p1": PlayerState(player_id="p1", color="red", technologies=["nm"])}
        )
        policy.decks.action_card_deck = ["a1", "a2", "a3"]
        agendas_laws._policy(policy, "p1", {})
        assert hand_of(policy) == 1

        # The Prophet's Tears draw: still 1 card.
        tears = GameState(
            players={
                "p1": PlayerState(
                    player_id="p1", color="red", technologies=["nm"],
                    relics=["prophetstears"],
                )
            }
        )
        tears.decks.action_card_deck = ["a1", "a2", "a3"]
        relics_combat.prophets_tears_draw(tears, "p1", {})
        assert hand_of(tears) == 1

        # A plain draw outside the status step (the Politics primary path): 1 card.
        plain_draw = GameState(
            players={"p1": PlayerState(player_id="p1", color="red", technologies=["nm"])}
        )
        plain_draw.decks.action_card_deck = ["a1", "a2"]
        card_draw.draw_action_card(plain_draw, "p1")
        assert hand_of(plain_draw) == 1


@pax_ruling("C_technology/neural-motivator/1")
def test_pax_neural_does_not_change_functioning_base_draw(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import exploration
    from tests.test_exploration import _IND, _with_card
    from tests.test_exploration import _state as exploration_state

    with bound_registry(pax_registry):
        base = _with_card(exploration_state(), pax_registry, "Functioning Base", _IND)
        base.players["p1"].technologies = ["nm"]
        base.decks.action_card_deck = ["ac1", "ac2", "ac3"]
        base.players["p1"].trade_goods = 1
        resolved = exploration.resolve(base, pax_registry, "draw_tg")
        assert len(resolved.players["p1"].private.action_cards) == 1


@pax_ruling("C_technology/neural-motivator/2")
def test_pax_neural_hand_limit_is_seven_plus_two(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    state = _research_state(pax_registry, [])
    with bound_registry(pax_registry):
        assert hand_limit.action_card_limit(state, "p1") == 7
        _techs(state, "p1", "nm")
        assert hand_limit.action_card_limit(state, "p1") == 9
    with bound_registry(registry):
        assert hand_limit.action_card_limit(state, "p1") == 7  # official Neural: no +2


@pax_ruling("C_technology/magen-defense-grid/3")
def test_pax_magen_plus_one_only_in_the_shooters_own_system(
    pax_registry: StaticDataRegistry,
) -> None:
    from tests.test_space_cannon import _grid as cannon_grid
    from tests.test_space_cannon import _state as cannon_state

    with bound_registry(pax_registry):
        # Same system: +1 on the real roll.
        local = cannon_state(
            pds={"p1": 1}, ships={"p2": {"cruiser": 1}}, techs={"p1": ["md"]}
        )
        opened = space_cannon.open_offense(local, cannon_grid(), pax_registry)
        fired = space_cannon.fire_offense(opened, cannon_grid(), pax_registry, "p1", "p2")
        local_roll = space_cannon.read_log(fired)[-1]["rolls"][0]
        assert local_roll["modifier"] == 1
        # Adjacent system (deep-space PDS II firing next door): no bonus.
        remote = cannon_state(
            pds_adjacent={"p1": 1}, ships={"p2": {"cruiser": 1}},
            techs={"p1": ["md", "pds2"]},
        )
        shooters = space_cannon.offense_shooters(remote, cannon_grid(), pax_registry, "p1")
        assert shooters and all(s.remote for s in shooters)
        opened = space_cannon.open_offense(remote, cannon_grid(), pax_registry)
        fired = space_cannon.fire_offense(opened, cannon_grid(), pax_registry, "p1", "p2")
        remote_roll = space_cannon.read_log(fired)[-1]["rolls"][0]
        assert remote_roll["modifier"] == 0


@pax_ruling("C_technology/magen-defense-grid/4")
def test_pax_magen_owner_may_pick_a_damaged_ground_force(
    pax_registry: StaticDataRegistry,
) -> None:
    """A damaged opposing ground force is a legal Magen target; being already damaged it
    cannot then cancel its hit with SUSTAIN DAMAGE - only an undamaged chosen unit may."""
    from tests.test_battle import _grid

    state = _ground_state()
    state.systems["000"].planet_units["pl"]["p1"] = {"pds": 1, "infantry": 1}
    state.systems["000"].planet_units["pl"]["p2"] = {"mech": 1, "infantry": 1}
    damage.set_damaged(state.systems["000"], "pl", "p2", "mech", 1)
    _techs(state, "p1", "md")
    with bound_registry(pax_registry):
        started = battle.start_combat(state, _grid(), pax_registry, "pl")
        offer = _magen_offer(started)  # the Magen owner picks the target
        inputs = offers.offer_view(started, pax_registry, offer)["inputs"]
        values = [o["value"] for o in inputs[0]["options"]]
        assert "mech:damaged" in values and "infantry" in values
        started = offers.accept(
            started, _grid(), pax_registry, "p1", offer.id,
            {"target_1": "mech:damaged"},
        )
        combat = started.active_combat
        assert combat is not None
        assert combat.hit_targets["p2"]["per_type"] == {"mech:damaged": 1}
        with pytest.raises(ValueError):
            battle.assign_combat_hits(
                started, _grid(), pax_registry, "p2",
                sustain={"mech": 1}, destroy={}, destroy_damaged={},
            )
        started = battle.assign_combat_hits(
            started, _grid(), pax_registry, "p2",
            sustain={}, destroy={}, destroy_damaged={"mech": 1},
        )
    assert started.systems["000"].planet_units["pl"].get("p2", {}) == {"infantry": 1}


@pax_ruling("C_technology/sarween-tools/1")
def test_pax_sarween_first_clause_needs_production(pax_registry: StaticDataRegistry) -> None:
    """Without a unit using PRODUCTION (a free card grant), the first clause gives nothing."""
    cruiser = [production.ProductionOrder(base_type="cruiser", count=1)]
    with bound_registry(pax_registry):
        state = _sarween_state()
        assert production.order_cost(state, pax_registry, "p1", cruiser) == 1.0  # 2 - 1
        granted = _sarween_state()
        granted.production_grant = ProductionGrant(
            player_id="p1", position="000", units=1, free=True, source="Sling Relay"
        )
        assert production.order_cost(granted, pax_registry, "p1", cruiser) == 2.0


@pax_ruling("C_technology/sarween-tools/2")
def test_pax_sarween_exhaust_discount_counts_each_home_dock(
    pax_registry: StaticDataRegistry,
) -> None:
    """The exhaust clause discounts -1 per home-system dock (here: two docks on the planet)."""
    orders = [production.ProductionOrder(base_type="dreadnought", count=1)]
    with bound_registry(pax_registry):
        state = _sarween_state()
        state.systems["000"].planet_units["mr"]["p1"] = {"spacedock": 2}
        assert production.sarween_home_docks(state, pax_registry, "p1") == 2
        plain = production.order_cost(state, pax_registry, "p1", orders)
        boosted = production.order_cost(
            state, pax_registry, "p1", orders, exhaust_sarween=True
        )
    assert boosted == plain - 2


def _sd2_sarween_state() -> GameState:
    """A Space Dock II on Jord in system 000; p1's true home system is 100 (not 000)."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.PRODUCTION,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", home_position="100",
                technologies=["sd2", "st"], trade_goods=10,
            ),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            "000": SystemState(
                position="000", system_id="19",
                planet_owners={"jord": "p1"},
                planet_units={"jord": {"p1": {"spacedock": 1}}},
            ),
            "100": SystemState(position="100", system_id="27"),
        },
        rng_seed=1,
    )


@pax_ruling("C_technology/sarween-tools/3")
def test_pax_sarween_counts_a_space_dock_ii_treated_home_only_on_turn(
    pax_registry: StaticDataRegistry,
) -> None:
    with bound_registry(pax_registry):
        state = _sd2_sarween_state()
        # p1 is the active player: the SD II planet counts as home (R67 §67.7).
        assert production.sarween_home_docks(state, pax_registry, "p1") == 1
        assert production.sarween_home_production(state, pax_registry, "p1") is True
        assert production.sarween_can_exhaust(state, pax_registry, "p1") is True
        # Not p1's turn any more: the treated dock stops counting.
        state.active_player_id = "p2"
        assert production.sarween_home_docks(state, pax_registry, "p1") == 0
        assert production.sarween_can_exhaust(state, pax_registry, "p1") is False


@pax_ruling("C_technology/sarween-tools/4")
def test_pax_sarween_exhaust_unavailable_with_a_free_card_grant(
    pax_registry: StaticDataRegistry,
) -> None:
    """A free card grant (Sling Relay / Integrated Economy style) is not a dock PRODUCTION
    use, so the exhaust toggle is unavailable - unlike a standalone strategy-card grant."""
    orders = [production.ProductionOrder(base_type="cruiser", count=1)]
    state = _sarween_state()
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", units=1, free=True, source="Sling Relay"
    )
    with bound_registry(pax_registry):
        assert production.sarween_can_exhaust(state, pax_registry, "p1") is False
        with pytest.raises(ValueError, match="cannot be exhausted"):
            production.order_cost(state, pax_registry, "p1", orders, exhaust_sarween=True)


@pax_ruling("C_technology/sarween-tools/5")
def test_pax_sarween_exhaust_applies_once_per_production_use(
    pax_registry: StaticDataRegistry,
) -> None:
    """Both clauses stack on the same production; the exhaust can be spent only once -
    afterwards the card is exhausted and a second toggle is refused."""
    from tests.test_battle import _grid

    state = _sarween_state()
    orders = [production.ProductionOrder(base_type="cruiser", count=1)]
    with bound_registry(pax_registry):
        produced = production.produce(
            state, _grid(), pax_registry, "p1", orders, exhaust_sarween=True
        )
        assert produced.players["p1"].exhausted_technologies == ["st"]
        assert produced.players["p1"].trade_goods == 3  # both -1 clauses covered the 2-cost
        with pytest.raises(ValueError, match="cannot be exhausted"):
            production.order_cost(
                produced, pax_registry, "p1", orders, exhaust_sarween=True
            )


def _da_ctx(round_: int, sustained: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "kind": "space", "round": round_, "position": "000", "planet": "",
        "attacker": "p1", "defender": "p2", "phase": "combat",
        "sustained": sustained or {},
    }


@pax_ruling("C_technology/duranium-armor/1")
def test_pax_duranium_repairs_only_participating_units(
    pax_registry: StaticDataRegistry,
) -> None:
    """A damaged dreadnought in the combat is offered; a damaged ship in another system and
    a damaged ground force on the planet are not participating units."""
    from tests.test_battle import _grid  # noqa: F401  (grid kept for parity with battle tests)

    state = _da_state(1)
    _techs(state, "p1", "da")
    state.systems["101"] = SystemState(position="101", system_id="20")
    state.systems["101"].space_units = {"p1": {"cruiser": 1}}
    damage.set_damaged(state.systems["101"], "space", "p1", "cruiser", 1)
    state.systems["000"].planet_units = {"pl": {"p1": {"infantry": 1}}}
    damage.set_damaged(state.systems["000"], "pl", "p1", "infantry", 1)
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.END, ctx=_da_ctx(1))
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        inputs = offers.offer_view(state, pax_registry, offer)["inputs"]
        assert [o["value"] for o in inputs[0]["options"]] == ["dreadnought"]


@pax_ruling("C_technology/duranium-armor/2")
def test_pax_duranium_repairs_pre_combat_damage_in_round_one(
    pax_registry: StaticDataRegistry,
) -> None:
    """A unit damaged before the combat (as by the Space Cannon / Bombardment hits just
    before it) is repairable at the end of the first combat round. The engine tracks the
    damage, not its source, so pre-combat damage is the observable form of the clause."""
    from tests.test_battle import _grid

    state = _da_state(1)
    _techs(state, "p1", "da")
    with bound_registry(pax_registry):
        started = battle.start_combat(state, _grid(), pax_registry)
        triggers.fire(started, GameEvent.COMBAT_ROUND, Moment.END, ctx=_da_ctx(1))
        offer = next(o for o in started.pending_offers if o.player_id == "p1")
        accepted = triggers.accept_offer(started, "p1", offer.id, {"unit": "dreadnought"})
    assert damage.damaged_count(accepted.systems["000"], "space", "p1", "dreadnought") == 0


@pax_ruling("C_technology/duranium-armor/4")
def test_pax_duranium_repair_is_optional_and_free_without_sustain(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _da_state(1)
    _techs(state, "p1", "da")
    state.players["p1"].trade_goods = 5
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.END, ctx=_da_ctx(1))
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        declined = triggers.decline_offer(state, "p1", offer.id)
    # Declining is allowed (optional) and costs nothing.
    assert damage.damaged_count(declined.systems["000"], "space", "p1", "dreadnought") == 1
    assert declined.players["p1"].trade_goods == 5
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.END, ctx=_da_ctx(1))
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        accepted = triggers.accept_offer(state, "p1", offer.id, {"unit": "dreadnought"})
    # The free repair (no SUSTAIN DAMAGE this round) needs no payment at all.
    assert accepted.players["p1"].trade_goods == 5
    assert damage.damaged_count(accepted.systems["000"], "space", "p1", "dreadnought") == 0


@pax_ruling("C_technology/duranium-armor/5")
def test_pax_duranium_resolves_at_round_end_once_per_round(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only the END moment of a combat round opens the repair, and it recurs each round."""
    state = _da_state(1)
    _techs(state, "p1", "da")
    with bound_registry(pax_registry):
        triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.START, ctx=_da_ctx(1))
        assert not [o for o in state.pending_offers if o.player_id == "p1"]
        triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.END, ctx=_da_ctx(1))
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        repaired = triggers.accept_offer(state, "p1", offer.id, {"unit": "dreadnought"})
        # Round 2: fresh damage, the END moment offers the repair again.
        damage.set_damaged(repaired.systems["000"], "space", "p1", "dreadnought", 1)
        triggers.fire(repaired, GameEvent.COMBAT_ROUND, Moment.END, ctx=_da_ctx(2))
        assert [o for o in repaired.pending_offers if o.player_id == "p1"]


# ================================================================ T-0653: Antimass reroll

def _amd_roll_state(system_id: str, seed: int = 1) -> GameState:
    state = battle_state({"p1": {"cruiser": 3}, "p2": {"cruiser": 1}}, seed=seed)
    state.active_player_id = "p1"
    state.systems["000"].system_id = system_id
    state.players["p1"].technologies = []
    _techs(state, "p2", "amd")
    return state


def _antimass_offer(state: GameState) -> Any:
    found = [
        o for o in state.pending_offers
        if o.player_id == "p2" and "Antimass Deflectors" in o.label
    ]
    return found[0] if found else None


def _amd_roll(state: GameState, pax_registry: StaticDataRegistry) -> GameState:
    from tests.test_battle import _grid

    started = battle.start_combat(state, _grid(), pax_registry)
    return battle.roll_round(started, _grid(), pax_registry)


@pax_ruling("C_technology/antimass-deflectors/5")
def test_pax_antimass_reroll_offered_in_anomaly_or_wormhole_after_attacker_roll(
    pax_registry: StaticDataRegistry,
) -> None:
    """Defender in space combat, after the attacker's roll: choose up to 2 attacker dice.

    The offer appears in an anomaly (supernova) or a wormhole system and not in an ordinary
    system; the defender picks the dice after seeing them.
    """
    with bound_registry(pax_registry):
        ordinary = _amd_roll(_amd_roll_state("18"), pax_registry)
        assert _antimass_offer(ordinary) is None
        for system_id in ("43", "39"):  # supernova (anomaly) / Alpha wormhole
            rolled = _amd_roll(_amd_roll_state(system_id), pax_registry)
            offer = _antimass_offer(rolled)
            assert offer is not None, system_id
            assert offer.player_id == "p2"
            view = offers.offer_view(rolled, pax_registry, offer)
            field = view["inputs"][0]
            assert field["kind"] == "multi" and field["max"] == 2
            values = [option["value"] for option in field["options"]]
            assert len(values) == 3  # the attacker's 3 cruiser dice are displayed
            accepted = triggers.accept_offer(
                rolled, "p2", offer.id, {"dice": values[:2]}
            )
            assert "amd" in accepted.players["p2"].exhausted_technologies
            assert accepted.table_rolls[-1]["kind"] == "antimass"
            assert len(accepted.table_rolls[-1]["dice"]) == 2

        # A ground combat is not "against your ships in space combat".
        ground = _duel_state(1)
        _techs(ground, "p2", "amd")
        ground.systems["000"].system_id = "43"
        ground.active_combat = ActiveCombat(
            kind="ground", position="000", attacker="p1", defender="p2"
        )
        triggers.fire(
            ground, GameEvent.COMBAT_ROLL, Moment.AFTER, subject="p1",
            ctx={"kind": "combat", "player": "p1", "hits": 0},
        )
        assert _antimass_offer(ground) is None


@pax_ruling("C_technology/antimass-deflectors/6")
def test_pax_antimass_reroll_is_combat_rolls_only_and_once_per_exhaust(
    pax_registry: StaticDataRegistry,
) -> None:
    """ANTI-FIGHTER BARRAGE never opens the reroll; after one exhaust the card stays exhausted
    and cannot be used again in that round."""
    from tests.test_battle import _grid

    with bound_registry(pax_registry):
        afb = battle_state({"p1": {"destroyer": 2}, "p2": {"cruiser": 1}})
        afb.systems["000"].system_id = "43"
        _techs(afb, "p2", "amd")
        started = battle.start_combat(afb, _grid(), pax_registry)
        resolved = battle.resolve_afb(started, _grid(), pax_registry)
        assert _antimass_offer(resolved) is None
        assert resolved.players["p2"].exhausted_technologies == []

        rolled = _amd_roll(_amd_roll_state("43"), pax_registry)
        offer = _antimass_offer(rolled)
        assert offer is not None
        values = [
            option["value"]
            for option in offers.offer_view(rolled, pax_registry, offer)["inputs"][0]["options"]
        ]
        accepted = triggers.accept_offer(rolled, "p2", offer.id, {"dice": values[:1]})
        assert "amd" in accepted.players["p2"].exhausted_technologies
        assert _antimass_offer(accepted) is None
        triggers.fire(
            accepted, GameEvent.COMBAT_ROLL, Moment.AFTER, subject="p1",
            ctx={"kind": "combat", "player": "p1", "hits": 0},
        )
        assert _antimass_offer(accepted) is None


@pax_ruling("C_technology/antimass-deflectors/7")
def test_pax_antimass_passive_clauses_work_while_exhausted(
    pax_registry: StaticDataRegistry,
) -> None:
    """Asteroid movement and the retreat -1 stay active with the card exhausted."""
    from tests.test_movement import _line_grid, _state_with_destroyer_at

    state = _duel_state(1)
    _techs(state, "p1", "amd")
    state.players["p1"].exhausted_technologies = ["amd"]
    with bound_registry(pax_registry):
        assert rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_ENTER_ASTEROIDS, state, "p1"
        ) is True
        _fire_amd_retreat(state)
        assert rules_hooks.modify(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER, state, "p2", 0, {"kind": "space"}
        ) == -1

        grid = _line_grid([("000", "18", {"ASTEROID_FIELD"}), ("101", "20", set())])
        moving = _state_with_destroyer_at("101", "000")
        moving.players["p1"].technologies = ["amd"]
        moving.players["p1"].exhausted_technologies = ["amd"]
        ok, reason = movement.can_move(
            moving, grid, pax_registry, "101", "destroyer", "p1"
        )
        assert ok, reason  # into an asteroid field

        line = HexGrid()
        for pos, q in (("000", 0), ("101", 1), ("201", 2)):
            anomalies = {"ASTEROID_FIELD"} if pos == "101" else set()
            line.place_system(pos, "20", anomalies=anomalies, hex_override=Hex(q, 0, -q))
        line.build_edges()
        through = _state_with_destroyer_at("000", "201")
        through.players["p1"].technologies = ["amd"]
        through.players["p1"].exhausted_technologies = ["amd"]
        ok, reason = movement.can_move(
            through, line, pax_registry, "000", "destroyer", "p1"
        )
        assert ok, reason  # through an asteroid field


# ========================================================== T-0653: Light/Wave Deflector

def _lwd_line_grid() -> HexGrid:
    grid = HexGrid()
    for index, position in enumerate(("000", "101", "201")):
        grid.place_system(position, "20", hex_override=Hex(index, 0, -index))
    grid.build_edges()
    return grid


def _lwd_state(
    *, p2_in_101: bool = True, trade_goods: int = 0, active: str = "p1"
) -> tuple[GameState, HexGrid]:
    systems = {
        "000": SystemState(
            position="000", system_id="20",
            space_units={"p1": {"cruiser": 1}},
        ),
        "101": SystemState(
            position="101", system_id="21",
            space_units={"p2": {"destroyer": 1}} if p2_in_101 else {},
        ),
        "201": SystemState(position="201", system_id="22"),
    }
    state = GameState(
        phase=Phase.ACTION,
        active_player_id=active,
        active_system="201",
        tactical_step=TacticalStep.MOVEMENT,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", technologies=["lwd"], trade_goods=trade_goods
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems=systems,
        rng_seed=1,
    )
    return state, _lwd_line_grid()


def _lwd_fire_state(passed: tuple[str, ...], *, trade_goods: int = 0) -> GameState:
    """A state ready for a movement event; ``passed`` systems hold another player's ships."""
    systems = {
        "000": SystemState(position="000", system_id="20"),
        "101": SystemState(position="101", system_id="21"),
        "102": SystemState(position="102", system_id="22"),
        "201": SystemState(position="201", system_id="23"),
    }
    for position in passed:
        systems[position].space_units = {"p2": {"destroyer": 1}}
    systems["000"].planet_owners["wellon"] = "p1"
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="201",
        tactical_step=TacticalStep.MOVEMENT,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", technologies=["lwd"],
                exhausted_technologies=["lwd"], trade_goods=trade_goods,
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems=systems,
        rng_seed=1,
    )
    active_effects.add_effect(
        state, "technologies:lwd:movement", Duration.TACTICAL_ACTION, owner="p1",
        data={"silent": True},
    )
    return state


def _lwd_ready_offer(state: GameState) -> Any:
    found = [
        o for o in state.pending_offers
        if o.player_id == "p1" and "ready for 1 resource" in o.label
        and "Light/Wave Deflector" in o.label
    ]
    return found[0] if found else None


def _lwd_accept_exhaust(state: GameState, pax_registry: StaticDataRegistry) -> GameState:
    triggers.fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "position": str(state.active_system)},
    )
    offer = next(
        o for o in state.pending_offers
        if o.player_id == "p1" and "Light/Wave Deflector" in o.label and "exhaust" in o.label
    )
    return triggers.accept_offer(state, "p1", offer.id, {})


@pax_ruling("C_technology/light-wave-deflector/1")
def test_pax_light_wave_exhaust_scopes_permit_to_one_movement(
    pax_registry: StaticDataRegistry,
) -> None:
    """Without exhausting, a fleet cannot pass enemy ships; accepting the exhaust offer allows
    the movement; afterwards the permit is gone and the card is exhausted."""
    state, grid = _lwd_state(trade_goods=1)
    route = ["000", "101", "201"]
    with bound_registry(pax_registry):
        assert movement.route_error(state, grid, route, "p1", "cruiser") is not None
        # The permit is not available merely because the card is owned (ready).
        assert rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS, state, "p1", {"position": "101"}
        ) is False
        accepted = _lwd_accept_exhaust(state, pax_registry)
        assert "lwd" in accepted.players["p1"].exhausted_technologies
        assert movement.route_error(accepted, grid, route, "p1", "cruiser") is None
        moved = movement.move_fleet(
            accepted, grid, pax_registry, "000", {"cruiser": 1}, {}, "p1", route=route
        )
        ready = _lwd_ready_offer(moved)
        assert ready is not None  # ready offer after the movement
        # The permit ended with that movement: a second move in the same action cannot pass.
        assert rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS, moved, "p1", {"position": "101"}
        ) is False
        assert movement.route_error(moved, grid, route, "p1", "cruiser") is not None
        declined = triggers.decline_offer(moved, "p1", ready.id)
        assert "lwd" in declined.players["p1"].exhausted_technologies


@pax_ruling("C_technology/light-wave-deflector/2")
def test_pax_light_wave_ready_cost_counts_distinct_passed_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only intermediate systems with foreign ships count, once each; start/destination and a
    repeated system do not add cost."""
    state = _lwd_fire_state(("101", "102"), trade_goods=2)
    # Foreign ships in the start and destination systems are not "moved through".
    state.systems["000"].space_units = {"p2": {"destroyer": 1}}
    state.systems["201"].space_units = {"p2": {"destroyer": 1}}
    with bound_registry(pax_registry):
        movement.fire_ships_moved(
            state, "p1", "201", "000", {"cruiser": 1},
            route=["000", "101", "102", "101", "201"],
        )
        offer = _lwd_ready_offer(state)
        assert offer is not None
        blocks = [
            item for item in offers.offer_view(state, pax_registry, offer)["inputs"]
            if "payment" in item
        ]
        assert [block["payment"]["cost"] for block in blocks] == [2]  # 101 and 102 once each


@pax_ruling("C_technology/light-wave-deflector/3")
def test_pax_light_wave_ready_offer_charges_one_per_system_and_is_optional(
    pax_registry: StaticDataRegistry,
) -> None:
    """A 1-system pass costs 1 resource by normal payment (a planet); 2 systems cost 2 TG; the
    answer is optional and 0 systems readies for free."""
    with bound_registry(pax_registry):
        one = _lwd_fire_state(("101",))
        movement.fire_ships_moved(
            one, "p1", "201", "000", {"cruiser": 1}, route=["000", "101", "201"]
        )
        offer = _lwd_ready_offer(one)
        assert offer is not None
        blocks = [
            item for item in offers.offer_view(one, pax_registry, offer)["inputs"]
            if "payment" in item
        ]
        assert [block["payment"]["cost"] for block in blocks] == [1]
        declined = triggers.decline_offer(one, "p1", offer.id)
        assert "lwd" in declined.players["p1"].exhausted_technologies
        accepted = triggers.accept_offer(
            one, "p1", offer.id, {"planets": ["wellon"], "trade_goods": 0}
        )
        assert "lwd" not in accepted.players["p1"].exhausted_technologies
        assert "wellon" in accepted.players["p1"].exhausted_planets

        two = _lwd_fire_state(("101", "102"), trade_goods=2)
        movement.fire_ships_moved(
            two, "p1", "201", "000", {"cruiser": 1},
            route=["000", "101", "102", "201"],
        )
        offer_two = _lwd_ready_offer(two)
        assert offer_two is not None
        blocks_two = [
            item for item in offers.offer_view(two, pax_registry, offer_two)["inputs"]
            if "payment" in item
        ]
        assert [block["payment"]["cost"] for block in blocks_two] == [2]
        paid = triggers.accept_offer(
            two, "p1", offer_two.id, {"planets": [], "trade_goods": 2}
        )
        assert paid.players["p1"].trade_goods == 0
        assert "lwd" not in paid.players["p1"].exhausted_technologies

        free = _lwd_fire_state(())
        movement.fire_ships_moved(
            free, "p1", "201", "000", {"cruiser": 1}, route=["000", "101", "201"]
        )
        offer_free = _lwd_ready_offer(free)
        assert offer_free is not None
        assert not [
            item for item in offers.offer_view(free, pax_registry, offer_free)["inputs"]
            if "payment" in item
        ]
        readied = triggers.accept_offer(free, "p1", offer_free.id, {})
        assert "lwd" not in readied.players["p1"].exhausted_technologies


@pax_ruling("C_technology/light-wave-deflector/4")
def test_pax_light_wave_pickup_and_no_production_next_to_foreign_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    """Official rulings still apply: a ship may pass through foreign ships and pick up units
    there, and the card never allows producing in a system with foreign ships."""
    grid = _lwd_line_grid()
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.MOVEMENT,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", technologies=["cv2", "lwd"],
                exhausted_technologies=["lwd"],
            ),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
        systems={
            "000": SystemState(position="000", system_id="20"),
            "101": SystemState(
                position="101", system_id="21",
                space_units={"p2": {"destroyer": 1}},
                planet_units={"wellon": {"p1": {"infantry": 2}}},
                planet_owners={"wellon": "p1"},
            ),
            "201": SystemState(
                position="201", system_id="22", space_units={"p1": {"carrier": 1}}
            ),
        },
        rng_seed=1,
    )
    state.players["p1"].controlled_planets = ["wellon"]
    pickup = movement.CargoPickup("infantry", 2, "wellon", "101")
    with bound_registry(pax_registry):
        active_effects.add_effect(
            state, "technologies:lwd:movement", Duration.TACTICAL_ACTION, owner="p1",
            data={"silent": True},
        )
        done = movement.move_fleet(
            state, grid, pax_registry, "201", {"carrier": 1}, [pickup], "p1",
            route=["201", "101", "000"],
        )
        assert done.systems["000"].space_units["p1"] == {"carrier": 1, "infantry": 2}
        assert done.systems["101"].space_units["p2"] == {"destroyer": 1}

        prod = GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            active_system="000",
            tactical_step=TacticalStep.PRODUCTION,
            seating_order=["p1", "p2"],
            players={
                "p1": PlayerState(
                    player_id="p1", color="red", technologies=["lwd"], trade_goods=10
                ),
                "p2": PlayerState(player_id="p2", color="blue"),
            },
            systems={
                "000": SystemState(
                    position="000", system_id="19",
                    space_units={"p2": {"destroyer": 1}},
                    planet_owners={"wellon": "p1"},
                    planet_units={"wellon": {"p1": {"spacedock": 1}}},
                ),
            },
            rng_seed=1,
        )
        with pytest.raises(ValueError, match="enemy ships"):
            production.produce(
                prod, HexGrid(), pax_registry, "p1",
                [production.ProductionOrder("fighter", 2)],
            )


@pax_ruling("C_technology/light-wave-deflector/5")
def test_pax_light_wave_hololattice_still_blocks_and_ysia_already_passes(
    pax_registry: StaticDataRegistry,
) -> None:
    """Aerie Hololattice blocks a PAX LWD mover; Y'sia Y'ssrila already has its own permit."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="201",
        tactical_step=TacticalStep.MOVEMENT,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", technologies=["lwd"],
                exhausted_technologies=["lwd"],
            ),
            "p2": PlayerState(player_id="p2", color="blue", technologies=["ah"]),
        },
        systems={
            "000": SystemState(
                position="000", system_id="20", space_units={"p1": {"cruiser": 1}}
            ),
            "101": SystemState(
                position="101", system_id="21",
                space_units={"p2": {"destroyer": 1}},
                planet_units={"wellon": {"p2": {"pds": 1}}},
                planet_owners={"wellon": "p2"},
            ),
            "201": SystemState(position="201", system_id="22"),
        },
        rng_seed=1,
    )
    grid = _lwd_line_grid()
    route = ["000", "101", "201"]
    with bound_registry(pax_registry):
        active_effects.add_effect(
            state, "technologies:lwd:movement", Duration.TACTICAL_ACTION, owner="p1",
            data={"silent": True},
        )
        assert movement.route_error(state, grid, route, "p1", "cruiser") is not None
        clear = state.clone()
        clear.players["p2"].technologies = []
        assert movement.route_error(clear, grid, route, "p1", "cruiser") is None

        yssaril = GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            seating_order=["p1", "p2"],
            players={
                "p1": PlayerState(
                    player_id="p1", color="red", faction="yssaril", technologies=["lwd"]
                ),
                "p2": PlayerState(player_id="p2", color="blue"),
            },
            systems={},
        )
        ctx = {"position": "101", "from": "000"}
        # A flagship passes through foreign ships with or without the card's permit.
        assert rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS, yssaril, "p1",
            {**ctx, "base_type": "flagship"},
        ) is True
        assert rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS, yssaril, "p1",
            {**ctx, "base_type": "carrier"},
        ) is False
        active_effects.add_effect(
            yssaril, "technologies:lwd:movement", Duration.TACTICAL_ACTION, owner="p1",
            data={"silent": True},
        )
        assert rules_hooks.permits(
            rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS, yssaril, "p1",
            {**ctx, "base_type": "flagship"},
        ) is True  # no extra effect needed

