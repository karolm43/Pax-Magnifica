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
    battle,
    combat_bombardment,
    damage,
    extra_dice,
    hand_limit,
    offers,
    production,
    rules_hooks,
    space_cannon,
    triggers,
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
    ProductionGrant,
    SystemState,
    TacticalStep,
)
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
            _amd_modifier(run) == -2
            and [e.owner for e in run.after.active_effects if e.key == "pax_amd_retreat"]
            == ["p2"],
            "PAX Antimass: -2 to the opponent's combat rolls after the retreat",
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
    state.decks.content_set = "pax-1.0"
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


def test_pax_magen_war_sun_cannot_be_hit_by_direct_hit(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    state = _ground_state()
    _techs(state, "p1", "md")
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
        state.decks.content_set = "pax-1.0" if reg is pax_registry else "official"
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
    state.decks.content_set = "pax-1.0"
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

