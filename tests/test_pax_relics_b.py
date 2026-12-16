"""PAX heavy relics B (T-0121): one ``PaxCardCase`` per card, plus the extra-clause tests.

Every case runs once in an official game and once in a PAX game (R67 §67.8 point 6): the
official result is the old one, the PAX result is the Absol/Black Spectrum text. Card data comes
from ``assets/data`` through the registry; nothing here hardcodes a card's numbers.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    agenda_phase,
    battle,
    capacity,
    capture,
    coexistence,
    command_tokens,
    exhaust,
    fleet_pool,
    invasion,
    movement_paths,
    objective_progress,
    objectives,
    payment,
    production,
    relic_actions,
    relic_cards,
    relic_planets,
    relics,
    rules_hooks,
    ship_roles,
    status_phase,
    strategy_cards,
    tactical,
    triggers,
    unit_immunity,
    unit_ops,
    variants,
)
from src.core.components import ComponentCategory
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.hooks import (
    reactions_combat,
    reactions_invasion,
    relics_events,
    relics_pax_b,
    technologies_combat,
)
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bound_registry, run_pax_case
from tests.test_pax_ruling_coverage import pax_ruling

# --- scenario helpers -------------------------------------------------------------------------


def _base_state(registry: StaticDataRegistry) -> GameState:
    """p1 controls tiamat/hercalor/lazulrex (tile 107); p2 controls Jord (tile 01)."""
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
        active_system=None,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol", home_position="000",
                commodity_value=3,
            ),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="arborec", home_position="001",
                commodity_value=2,
            ),
        },
        systems={"000": p1_system, "001": p2_system},
    )
    state.players["p1"].controlled_planets = list(p1_planets)
    state.players["p2"].controlled_planets = list(p2_planets)
    return state


def _planets(state: GameState, position: str) -> list[str]:
    return list(state.systems[position].planet_owners)


def _accept(state: GameState, player: str, component: str, params: dict[str, Any]) -> GameState:
    """Accept the first offer of ``player`` owned by the hook covering ``component``."""
    for offer in state.pending_offers:
        if offer.player_id != player:
            continue
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        if hook is not None and rules_hooks.hook_component_key(hook) == component:
            return triggers.accept_offer(state, player, offer.id, params)
    return state


def _fire(state: GameState, event: GameEvent, moment: Moment, player: str) -> None:
    triggers.fire(state, event, moment, subject=player, ctx={"player": player})


def _check(condition: bool, message: str) -> None:
    assert condition, message


def _with(run: PaxRun, fn) -> Any:  # type: ignore[no-untyped-def]
    with bound_registry(run.registry):
        return fn()


def _has_effect(state: GameState, key: str) -> bool:
    return any(effect.key == key for effect in state.active_effects)


# --- Shard of the Throne ----------------------------------------------------------------------


def _shard_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p2"].relics = ["shard", "shard"]
    return state


def _shard_act(game: PaxGame) -> GameState:
    relics.transfer(game.state, "p2", "p1", "shard")
    return game.state


def _shard_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:shard",
        setup=_shard_setup,
        act=_shard_act,
        label="relic:shard",
        same_in_both=True,
        expect_official=lambda run: _check(
            run.after.players["p2"].relics == ["shard"]
            and run.after.players["p1"].relics == ["shard"],
            "one Shard copy moves; the loser keeps the other (per-copy handling)",
        ),
        expect_pax=lambda run: _check(
            run.after.players["p2"].relics == ["shard"]
            and run.after.players["p1"].relics == ["shard"],
            "PAX Shard: exactly one copy moves, the loser keeps the other",
        ),
        outcome=lambda run: len(run.after.players["p2"].relics),
    )


def test_shard_copies_vote_per_copy(pax_registry: StaticDataRegistry) -> None:
    """+2 votes per copy, only when the player actually casts votes."""
    state = GameState(players={"p1": PlayerState(player_id="p1", color="red")})
    state.players["p1"].relics = ["shard", "shard"]
    rules_hooks.bind_registry(pax_registry)
    try:
        assert agenda_phase.extra_votes(state, pax_registry, "p1", base_votes=1) == 4
        assert agenda_phase.extra_votes(state, pax_registry, "p1", base_votes=0) == 0
    finally:
        rules_hooks.bind_registry(None)
    rules_hooks.bind_registry(StaticDataRegistry())
    try:
        assert agenda_phase.extra_votes(state, StaticDataRegistry(), "p1", base_votes=1) == 0
    finally:
        rules_hooks.bind_registry(None)


# --- Maw of Worlds ----------------------------------------------------------------------------


def _maw_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["mawofworlds"]
    state.players["p1"].technologies = ["amd"]
    return state


def _maw_act(game: PaxGame) -> GameState:
    """Exhaust a technology; in PAX the relic may take the cost over (its offer)."""
    exhaust.exhaust_technology(game.state, "p1", "amd")
    if game.state.pending_offers:
        return _accept(game.state, "p1", "relics:mawofworlds", {})
    return game.state


def _maw_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:mawofworlds",
        setup=_maw_setup,
        act=_maw_act,
        label="turn:end",
        visible=False,
        expect_official=lambda run: _check(
            "amd" in run.after.players["p1"].exhausted_technologies
            and "mawofworlds" not in run.after.players["p1"].exhausted_relics,
            "official Maw of Worlds: no 'would exhaust' clause, the technology stays exhausted",
        ),
        expect_pax=lambda run: _check(
            "amd" not in run.after.players["p1"].exhausted_technologies
            and "mawofworlds" in run.after.players["p1"].exhausted_relics,
            "PAX Maw of Worlds: the relic pays the exhaust and the technology stays ready",
        ),
        outcome=lambda run: run.after.players["p1"].exhausted_technologies,
    )


# --- Nano-Forge -------------------------------------------------------------------------------


def _nanoforge_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["nanoforge"]
    return state


def _nanoforge_act(game: PaxGame) -> GameState:
    planet = _planets(game.state, "000")[0]
    new_state, _implemented = relic_cards.play_relic(
        game.state, game.registry, "p1", "nanoforge", {"planet": planet}
    )
    return new_state


def _nanoforge_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:nanoforge",
        setup=_nanoforge_setup,
        act=_nanoforge_act,
        label="relic:nanoforge",
        mechanisms=("playability", "relic-playability", "bot-legal-moves"),
        same_in_both=True,
        expect_official=lambda run: _check(
            "nanoforge" in run.after.planet_attachments.get(
                _planets(run.after, "000")[0], []
            ),
            "official Nano-Forge: the card attaches to the planet",
        ),
        expect_pax=lambda run: _check(
            "nanoforge" in run.after.planet_attachments.get(
                _planets(run.after, "000")[0], []
            ),
            "PAX Nano-Forge: the card attaches to the planet",
        ),
        outcome=lambda run: _planets(run.after, "000")[0],
    )


def _reconstruction_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["nanoforge"]
    planet = _planets(state, "000")[0]
    state.planet_attachments[planet] = ["nanoforge"]
    return state


def _reconstruction_act(game: PaxGame) -> GameState:
    planet = _planets(game.state, "000")[0]
    exhaust.exhaust_planets(game.state, "p1", [planet])
    if not game.state.pending_offers:
        return game.state
    return _accept(game.state, "p1", "relics:nanoforge", {"planet": planet})


def _reconstruction_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:nanoforge",
        setup=_reconstruction_setup,
        act=_reconstruction_act,
        label="phase:next",
        visible=False,
        expect_official=lambda run: _check(
            _planets(run.after, "000")[0] in run.after.players["p1"].exhausted_planets,
            "official Nano-Forge: no RECONSTRUCTION MATRIX",
        ),
        expect_pax=lambda run: _check(
            _planets(run.after, "000")[0] not in run.after.players["p1"].exhausted_planets
            and "nanoforge" in run.after.players["p1"].exhausted_relics,
            "PAX Nano-Forge: the attached card readies the planet",
        ),
        outcome=lambda run: (
            _planets(run.after, "000")[0] in run.after.players["p1"].exhausted_planets
        ),
    )


# --- Scepter of Emelpar -----------------------------------------------------------------------


def _scepter_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["emelpar"]
    state.players["p1"].strategy_cards = [4]
    state.players["p1"].exhausted_strategy_cards = [4]
    return state


def _scepter_act(game: PaxGame) -> GameState:
    if not relic_actions.is_action_relic(game.registry, "emelpar"):
        return game.state  # official text has no ACTION
    new_state, _implemented = relic_cards.play_relic(
        game.state, game.registry, "p1", "emelpar", {"token_source": "pool"}
    )
    return new_state


def _scepter_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:emelpar",
        setup=_scepter_setup,
        act=_scepter_act,
        label="relic:emelpar",
        mechanisms=("playability", "relic-playability", "bot-legal-moves"),
        expect_official=lambda run: _check(
            "emelpar" in run.after.players["p1"].relics,
            "official Scepter: no ACTION",
        ),
        expect_pax=lambda run: _check(
            "emelpar" not in run.after.players["p1"].relics
            and run.after.players["p1"].strategic_cc == 1
            and run.after.players["p1"].exhausted_strategy_cards == [],
            "PAX Scepter: spend a strategy token, purge, ready the strategy card",
        ),
        outcome=lambda run: run.after.players["p1"].exhausted_strategy_cards,
    )


def test_scepter_still_spends_from_reinforcements(pax_registry: StaticDataRegistry) -> None:
    """The passive clause is re-registered for the Absol source (official hooks are off)."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["emelpar"]
    rules_hooks.bind_registry(pax_registry)
    try:
        inputs = command_tokens.strategy_token_input(state, "p1")
        sources = [o["value"] for o in inputs[0]["options"]]  # type: ignore[attr-defined]
        assert "scepter" in sources
        before = state.players["p1"].strategic_cc
        command_tokens.spend_strategy_token(state, "p1", source="scepter")
        assert state.players["p1"].strategic_cc == before
        assert "emelpar" in state.players["p1"].exhausted_relics
    finally:
        rules_hooks.bind_registry(None)


# --- Stellar Converter ------------------------------------------------------------------------


def _non_home_planet(
    registry: StaticDataRegistry, planet_ids: set[str]
) -> tuple[str, str]:
    """A ``(system id, planet)`` pair that is not a home planet, not Mecatol and not legendary."""
    from src.core.legendary_planets import MECATOL_PLANETS

    for system_id, system in registry.systems.items():
        candidates = [
            planet
            for planet in system.planets
            if planet not in planet_ids
            and planet not in MECATOL_PLANETS
            and not (registry.planets.get(planet) and
                     registry.planets[planet].legendary_ability_name)
        ]
        if len(candidates) == 1 and len(system.planets) == 1:
            return system_id, candidates[0]
    raise AssertionError("no non-home planet for the Stellar Converter test")


def _converter_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["stellarconverter"]
    from src.core.hooks import card_targets_economy as targets

    system_id, planet = _non_home_planet(
        registry, targets.home_planet_ids(state, registry)
    )
    state.systems["002"] = SystemState(position="002", system_id=system_id)
    state.systems["002"].planet_owners[planet] = "p2"
    # A dreadnought (BOMBARDMENT) in the target's own system: PAX "contains", official "adjacent".
    state.systems["002"].space_units["p1"] = {"dreadnought": 1}
    return state


def _converter_target(state: GameState) -> str:
    destroyed = state.systems["002"].destroyed_planets
    if destroyed:
        return destroyed[0]
    return next(
        planet for planet, owner in state.systems["002"].planet_owners.items()
        if owner == "p2"
    )


def _converter_act(game: PaxGame) -> GameState:
    planet = _converter_target(game.state)
    try:
        new_state, _implemented = relic_cards.play_relic(
            game.state, game.registry, "p1", "stellarconverter", {"planet": planet}
        )
        return new_state
    except ValueError:
        return game.state


def _converter_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:stellarconverter",
        setup=_converter_setup,
        act=_converter_act,
        label="relic:stellarconverter",
        mechanisms=("playability", "relic-playability", "bot-legal-moves"),
        expect_official=lambda run: _check(
            run.after.systems["002"].planet_owners.get(_converter_target(run.after)) == "p2"
            and _converter_target(run.after) not in run.after.systems["002"].destroyed_planets,
            "official Stellar Converter: the same system is not adjacent, nothing destroyed",
        ),
        expect_pax=lambda run: _check(
            _converter_target(run.after) in run.after.systems["002"].destroyed_planets,
            "PAX Stellar Converter: a system that CONTAINS the bombardment unit is legal",
        ),
        outcome=lambda run: _converter_target(run.after) in run.after.systems[
            "002"
        ].destroyed_planets,
    )


def test_converter_supernova_move(pax_registry: StaticDataRegistry) -> None:
    """PAX: ships pass supernovae and gain +1 when leaving/through one."""
    registry = pax_registry
    supernova = next(
        system_id for system_id, system in registry.systems.items()
        if "SUPERNOVA" in system.anomalies
    )
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red")},
        systems={"000": SystemState(position="000", system_id=supernova),
                 "001": SystemState(position="001", system_id=supernova)},
    )
    state.players["p1"].relics = ["stellarconverter"]
    rules_hooks.bind_registry(registry)
    try:
        assert movement_paths.can_pass_supernova(state, "p1")
        assert movement_paths.range_bonus(state, HexGrid(), ["000", "001"], "p1") == 1
    finally:
        rules_hooks.bind_registry(None)
    official = StaticDataRegistry()
    rules_hooks.bind_registry(official)
    try:
        assert not movement_paths.can_pass_supernova(state, "p1")
        assert movement_paths.range_bonus(state, HexGrid(), ["000", "001"], "p1") == 0
    finally:
        rules_hooks.bind_registry(None)


# --- The Crown of Thalnos ---------------------------------------------------------------------


def _thalnos_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    # The kit's seeded state is replaced by the shared scenario; keep its RNG seed, or each half
    # seeds itself from ``secrets`` and the thalnos dice (and the comparison) are random - the
    # official/PAX outcomes then coincide by chance (~15%: two dice below the hit value) under any
    # worker scheduling (T-0176 full-suite flake, root cause here, not in the kit).
    seed, counter = state.rng_seed, state.rng_counter
    state = _base_state(registry)
    state.rng_seed, state.rng_counter = seed, counter
    state.active_system = "000"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.players["p1"].relics = ["thalnos"]
    state.systems["000"].space_units["p1"] = {"cruiser": 1, "carrier": 1}
    state.systems["000"].space_units["p2"] = {"cruiser": 1}
    return state


def _thalnos_act(game: PaxGame) -> GameState:
    state = battle.start_combat(game.state, game.grid, game.registry).clone()
    if state.pending_offers:
        state = _accept(state, "p1", "relics:thalnos", {"dice": 2})
        state = battle.resume_after_triggers(state, game.grid, game.registry)
    return battle.roll_round(state, game.grid, game.registry)


def _thalnos_hits(run: PaxRun) -> int:
    combat = run.after.active_combat
    return sum(combat.pending_hits.values()) if combat is not None else 0


def _thalnos_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:thalnos",
        setup=_thalnos_setup,
        act=_thalnos_act,
        label="battle:start:space",
        visible=False,
        expect_official=lambda run: _check(
            "thalnos" not in run.after.players["p1"].exhausted_relics,
            "official Thalnos: no dice pool at the start of combat",
        ),
        expect_pax=lambda run: _check(
            "thalnos" in run.after.players["p1"].exhausted_relics
            and (run.after.active_combat is not None)
            and bool(run.after.active_combat.thalnos_dice),
            "PAX Thalnos: dice placed on the card and rolled with the combat dice",
        ),
        outcome=_thalnos_hits,
    )


# --- Lightrail Ordnance -----------------------------------------------------------------------


def _lightrail_system(state: GameState) -> tuple[str, str]:
    """``(position, planet)`` of the p1 dock the case destroys."""
    position = "000"
    planet = _planets(state, position)[0]
    state.systems[position].planet_units[planet] = {"p1": {"spacedock": 1, "infantry": 1}}
    state.systems[position].space_units = {
        "p1": {"cruiser": 1, "fighter": 2},
        "p2": {"destroyer": 1},
    }
    return position, planet


def _lightrail_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["lightrailordnance"]
    _lightrail_system(state)
    return state


def _lightrail_act(game: PaxGame) -> GameState:
    position = "000"
    planet = _planets(game.state, position)[0]
    relic_actions.run_any_time_effect(
        game.state, game.registry, "p1", "lightrailordnance",
        {"dock": f"{position}|{planet}|spacedock"},
    )
    return game.state


def _lightrail_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:lightrailordnance",
        setup=_lightrail_setup,
        act=_lightrail_act,
        label="relic:lightrailordnance",
        visible=False,
        expect_official=lambda run: _check(
            rules_hooks_forbidden(
                run, run.before, rules_hooks.POINT_SPACE_CANNON_GRANTED
            ) == {"spacedock:5:2"}
            and "lightrailordnance" in run.after.players["p1"].relics
            and run.after.systems["000"].planet_units[_planets(run.after, "000")[0]]
            .get("p1", {})
            .get("spacedock")
            == 1,
            "official Lightrail: the passive is the official clause and no purge route exists",
        ),
        expect_pax=lambda run: _check(
            # The passive is read on the held card: after the purge the source is gone.
            rules_hooks_forbidden(
                run, run.before, rules_hooks.POINT_SPACE_CANNON_GRANTED
            ) == {"spacedock:5:2"}
            and "lightrailordnance" not in run.after.players["p1"].relics
            and "lightrailordnance" in run.after.decks.purged
            and not run.after.systems["000"].space_units
            and "spacedock"
            not in run.after.systems["000"].planet_units[_planets(run.after, "000")[0]]
            .get("p1", {}),
            "PAX Lightrail: the passive is re-registered; purged to destroy the dock and ships",
        ),
        outcome=lambda run: run.after.players["p1"].relics,
    )


def rules_hooks_forbidden(
    run: PaxRun, state: GameState, point: str
) -> set[str]:
    with bound_registry(run.registry):
        return set(rules_hooks.forbidden(point, state, "p1"))


# --- Luxarch Treatise -------------------------------------------------------------------------


def _luxarch_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["absol_luxarchtreatise"]
    state.systems["000"].command_tokens = ["p1"]
    return state


def _luxarch_act(game: PaxGame) -> GameState:
    try:
        return tactical.activate_system(game.state, game.grid, "000")
    except ValueError:
        return game.state


def _luxarch_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:absol_luxarchtreatise",
        setup=_luxarch_setup,
        act=_luxarch_act,
        label="tactical:activate:000",
        expect_official=lambda run: _check(
            run.after.active_system != "000",
            "official game: a system with your own command token cannot be activated",
        ),
        expect_pax=lambda run: _check(
            run.after.active_system == "000"
            and "absol_luxarchtreatise" in run.after.players["p1"].exhausted_relics,
            "PAX Luxarch: the relic exhausts to activate the pre-activated system",
        ),
        outcome=lambda run: run.after.active_system,
    )


def _luxarch_effects_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_luxarchtreatise"]
    return state


def _luxarch_effects_act(game: PaxGame) -> GameState:
    triggers.fire(
        game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "position": "000"},
    )
    if game.state.pending_offers:
        return _accept(game.state, "p1", "relics:absol_luxarchtreatise", {})
    return game.state


def _luxarch_effects_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:absol_luxarchtreatise",
        setup=_luxarch_effects_setup,
        act=_luxarch_effects_act,
        label="tactical:activate:000",
        visible=False,
        expect_official=lambda run: _check(
            not _has_effect(run.after, "relics:absol_luxarchtreatise:fleet"),
            "official game: the Luxarch effects do not exist",
        ),
        expect_pax=lambda run: _check(
            _has_effect(run.after, "relics:absol_luxarchtreatise:fleet")
            and _has_effect(run.after, "relics:absol_luxarchtreatise:combat"),
            "PAX Luxarch: fleet-pool and combat effects are in play for the action",
        ),
        outcome=lambda run: len(run.after.active_effects),
    )


def test_luxarch_combat_and_fleet_effects(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_luxarchtreatise"]
    rules_hooks.bind_registry(pax_registry)
    try:
        triggers.fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": "000"},
        )
        state = _accept(
            state, "p1", "relics:absol_luxarchtreatise", {}
        )
        assert rules_hooks.modify(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER, state, "p1", 0,
            {"position": "000", "kind": "space"},
        ) == 2
        assert rules_hooks.permits(
            rules_hooks.POINT_FLEET_POOL_UNLIMITED, state, "p1"
        )
        # At the end of the action the card is purged.
        triggers.fire(
            state, GameEvent.TACTICAL_ACTION, Moment.END, subject="p1",
            ctx={"player": "p1"},
        )
        assert "absol_luxarchtreatise" not in state.players["p1"].relics
    finally:
        rules_hooks.bind_registry(None)


# --- The Syncretone ---------------------------------------------------------------------------


def _syncretone_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_syncretone"]
    return state


def _syncretone_act(game: PaxGame) -> GameState:
    triggers.fire(
        game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "position": "000"},
    )
    if game.state.pending_offers:
        return _accept(game.state, "p1", "relics:absol_syncretone", {})
    return game.state


def _syncretone_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:absol_syncretone",
        setup=_syncretone_setup,
        act=_syncretone_act,
        label="tactical:activate:000",
        visible=False,
        expect_official=lambda run: _check(
            not _has_effect(run.after, "relics:absol_syncretone:pass"),
            "official game: the Syncretone effects do not exist",
        ),
        expect_pax=lambda run: _check(
            _has_effect(run.after, "relics:absol_syncretone:pass")
            and "absol_syncretone" not in run.after.players["p1"].relics,
            "PAX Syncretone: purge to move through other players' ships",
        ),
        outcome=lambda run: _has_effect(run.after, "relics:absol_syncretone:pass"),
    )


def test_syncretone_votes_as_a_planet(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_syncretone"]
    state.agenda = None
    rules_hooks.bind_registry(pax_registry)
    try:
        values = relic_planets.values(state, pax_registry, "p1")
        assert values == {relic_planets.planet_id("absol_syncretone"): 2}
        rows = agenda_phase.voting_planets(state, pax_registry, "p1")
        assert any(
            row["planet"] == relic_planets.planet_id("absol_syncretone")
            and row["influence"] == 2
            for row in rows
        )
        # Voting only: never a payment.
        assert not relic_planets.spendable(pax_registry, "absol_syncretone")
        assert relic_planets.planet_id("absol_syncretone") not in (
            payment.ready_planet_values(state, pax_registry, "p1", "influence")
        )
        assert agenda_phase.vote_unblockable(state, "p1")
    finally:
        rules_hooks.bind_registry(None)


# --- The Quantumcore --------------------------------------------------------------------------

_QC_TECH = "absol_techquantumcore"


def _quantumcore_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p2"].relics = ["quantumcore"]
    return state


def _quantumcore_act(game: PaxGame) -> GameState:
    relics.transfer(game.state, "p2", "p1", "quantumcore")
    return game.state


def _quantumcore_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:quantumcore",
        setup=_quantumcore_setup,
        act=_quantumcore_act,
        label="component-use:relic:quantumcore",
        visible=False,
        expect_official=lambda run: _check(
            _QC_TECH not in run.after.players["p1"].technologies,
            "official Quantumcore: no Absol technology",
        ),
        expect_pax=lambda run: _check(
            _QC_TECH in run.after.players["p1"].technologies,
            "PAX Quantumcore: the printed technology is gained",
        ),
        outcome=lambda run: _QC_TECH in run.after.players["p1"].technologies,
    )


def test_quantumcore_technology_moves_a_structure(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.active_system = "000"
    state.players["p1"].technologies = [_QC_TECH]
    state.systems["002"] = SystemState(position="002", system_id="18")
    state.systems["002"].space_units["p1"] = {"spacedock": 1}
    planet = _planets(state, "000")[0]
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept(state, "p1", f"technologies:{_QC_TECH}", {
            "source": "002|space|spacedock", "target": f"{planet}|spacedock",
        })
    assert not state.systems["002"].space_units.get("p1", {}).get("spacedock")
    assert state.systems["000"].planet_units[planet]["p1"]["spacedock"] == 1


def test_quantumcore_returns_committed_units(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    planet = _planets(state, "000")[0]
    state.active_player_id = "p2"
    state.active_system = "000"
    state.tactical_step = TacticalStep.INVASION
    state.invasion = InvasionState(position="000", attacker="p2", phase=InvasionPhase.COMMIT)
    state.players["p1"].technologies = [_QC_TECH]
    state.players["p1"].relics = ["quantumcore"]
    state.systems["000"].planet_units[planet] = {"p1": {"pds": 1}}
    state.systems["000"].space_units["p2"] = {"carrier": 1, "infantry": 2}
    with bound_registry(pax_registry):
        state = invasion.commit_ground_forces(state, pax_registry, {planet: {"infantry": 2}})
        state = _accept(state, "p1", f"technologies:{_QC_TECH}", {"structure": f"{planet}|pds"})
    system = state.systems["000"]
    assert system.space_units["p2"]["infantry"] == 2
    assert not system.planet_units.get(planet, {}).get("p1", {}).get("pds")
    assert state.invasion is not None and not state.invasion.committed
    assert _QC_TECH in state.players["p1"].purged_technologies
    assert "quantumcore" not in state.players["p1"].relics


# --- Plenary Orbital (partial) ----------------------------------------------------------------


def _orbital_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_plenaryorbital"]
    return state


def _orbital_act(game: PaxGame) -> GameState:
    triggers.fire(
        game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "position": "000"},
    )
    if game.state.pending_offers:
        return _accept(
            game.state, "p1", "relics:absol_plenaryorbital",
            {"planet": _planets(game.state, "000")[0]},
        )
    return game.state


def _orbital_units(state: GameState) -> int:
    total = 0
    for system in state.systems.values():
        total += system.space_units.get("p1", {}).get("plenaryorbital", 0)
        for by_player in system.planet_units.values():
            total += by_player.get("p1", {}).get("plenaryorbital", 0)
    return total


def _orbital_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:absol_plenaryorbital",
        setup=_orbital_setup,
        act=_orbital_act,
        label="tactical:activate:000",
        visible=False,
        expect_official=lambda run: _check(
            _orbital_units(run.after) == 0,
            "official game: the Plenary Orbital unit does not exist",
        ),
        expect_pax=lambda run: _check(
            _orbital_units(run.after) == 1
            and run.after.players["p1"].relics == ["absol_plenaryorbital"],
            "PAX Plenary Orbital: the space dock deploys on a controlled planet",
        ),
        outcome=lambda run: _orbital_units(run.after),
    )


def test_plenary_capacity_and_fleet(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    state.systems["000"].space_units["p1"] = {"cruiser": 2, "fighter": 8}
    rules_hooks.bind_registry(pax_registry)
    try:
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
        assert report.fighter_only >= 8  # fighters only, never ground forces
        fleet = fleet_pool.fleet_report(state, "000", "p1", pax_registry)
        assert fleet.pool == command_tokens.fleet_pool_count(state, "p1") + 2
    finally:
        rules_hooks.bind_registry(None)


# --- Tyrant's Lament (partial) ----------------------------------------------------------------


def _lament_setup(state: GameState, registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["absol_tyrantslament"]
    state.systems["000"].space_units["p1"] = {"destroyer": 1}
    return state


def _lament_act(game: PaxGame) -> GameState:
    triggers.fire(
        game.state, GameEvent.TURN, Moment.END, subject="p1",
        ctx={"player": "p1"},
    )
    if game.state.pending_offers:
        return _accept(
            game.state, "p1", "relics:absol_tyrantslament", {"position": "000"}
        )
    return game.state


def _lament_units(state: GameState) -> int:
    return sum(
        system.space_units.get("p1", {}).get("tyrantslament", 0)
        for system in state.systems.values()
    )


def _lament_case() -> PaxCardCase:
    return PaxCardCase(
        component_key="relics:absol_tyrantslament",
        setup=_lament_setup,
        act=_lament_act,
        label="turn:pass",
        visible=False,
        expect_official=lambda run: _check(
            _lament_units(run.after) == 0,
            "official game: the Tyrant's Lament unit does not exist",
        ),
        expect_pax=lambda run: _check(
            _lament_units(run.after) == 1,
            "PAX Tyrant's Lament: the unit deploys at the end of your turn",
        ),
        outcome=lambda run: _lament_units(run.after),
    )


def test_tyrant_purges_when_removed(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_tyrantslament"]
    state.systems["000"].space_units["p1"] = {"tyrantslament": 1}
    with bound_registry(pax_registry):
        unit_ops.remove_units(
            state, state.systems["000"], "space", "p1", "tyrantslament", 1,
            UnitCause.DESTROYED,
        )
        assert "absol_tyrantslament" not in state.players["p1"].relics
        assert "absol_tyrantslament" in state.decks.purged


def test_scepter_action_fires_the_strategy_token_event(pax_registry: StaticDataRegistry) -> None:
    """Scepter + PAX Magmus combo: the ACTION spends through the ONE central point, so the
    "after you spend a token from your strategy pool" event fires (T-0114 subscribes there)."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["emelpar"]
    state.players["p1"].strategy_cards = [4]
    spent: list[str] = []
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.STRATEGY_TOKEN_SPENT,
            Moment.AFTER,
            rules_hooks.HookSource(rules_hooks.SOURCE_RELIC, "emelpar"),
            covers="relics:emelpar",
            variant="absol",
        )(lambda s, pid, ctx: spent.append(pid))
        rules_hooks.bind_registry(pax_registry)
        try:
            relic_cards.play_relic(state, pax_registry, "p1", "emelpar", {"token_source": "pool"})
        finally:
            rules_hooks.bind_registry(None)
    assert spent == ["p1"]


def test_pax_units_are_not_loaded_in_an_official_game() -> None:
    official = StaticDataRegistry()
    assert official.units.get("plenaryorbital") is None
    assert official.units.get("tyrantslament") is None


def test_maw_is_offered_at_the_real_agenda_phase_start(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["mawofworlds"]
    state.phase = Phase.STATUS
    state.status = StatusPhaseState(step=StatusStep.COMPLETE)
    state.custodians_removed = True
    state.speaker_id = "p1"
    state.players["p1"].strategy_cards = [1, 3]
    state.players["p2"].strategy_cards = [2, 4]
    with bound_registry(pax_registry):
        after = status_phase.finish_status(state, pax_registry)
        assert after.phase is Phase.AGENDA
        after = _accept(after, "p1", "relics:mawofworlds", {"planets": [], "technology": "amd"})
    assert "amd" in after.players["p1"].technologies
    assert "mawofworlds" not in after.players["p1"].relics


def test_shard_copies_count_in_a_real_vote(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["shard", "shard"]
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState(
        step=AgendaStep.VOTE, agenda_id="x", kind="for_against",
        outcomes=["for", "against"], vote_order=["p1", "p2"],
    )
    planet = _planets(state, "000")[0]
    influence = pax_registry.planets[planet].influence
    with bound_registry(pax_registry):
        after = agenda_phase.cast_vote(state, pax_registry, "p1", "for", [planet])
    assert after.agenda is not None
    assert after.agenda.votes["p1"].votes == influence + 4


def _thalnos_fight(registry: StaticDataRegistry) -> GameState:
    state = _thalnos_setup(_base_state(registry), registry)
    with bound_registry(registry):
        state = battle.start_combat(state, HexGrid(), registry)
        state = _accept(state, "p1", "relics:thalnos", {"dice": 2})
        state = battle.resume_after_triggers(state, HexGrid(), registry)
        return battle.roll_round(state, HexGrid(), registry)


def test_thalnos_dice_are_combat_rolls(pax_registry: StaticDataRegistry) -> None:
    state = _thalnos_fight(pax_registry)
    combat = state.active_combat
    assert combat is not None
    entry = next(e for e in combat.rolls["p1"] if battle.is_thalnos_entry(e))
    assert len(entry["dice"]) == 2
    assert entry["hits"] == sum(1 for die in entry["dice"] if die >= 5)
    for owner, other in (("p1", "p2"), ("p2", "p1")):
        own = sum(e["hits"] for e in combat.rolls[owner])
        backfire = battle.thalnos_backfire(combat, combat.rolls)[owner]
        assert combat.pending_hits.get(other, 0) == own + backfire


def test_thalnos_is_offered_only_to_a_side(pax_registry: StaticDataRegistry) -> None:
    state = _thalnos_setup(_base_state(pax_registry), pax_registry)
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="hacan")
    state.seating_order.append("p3")
    state.players["p3"].relics = ["thalnos"]
    state.players["p1"].relics = []
    with bound_registry(pax_registry):
        after = battle.start_combat(state, HexGrid(), pax_registry)
    assert not [o for o in after.pending_offers if o.player_id == "p3"]


def test_orbital_fleet_bonus_ignores_fighters(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    state.systems["000"].space_units["p1"] = {"fighter": 3, "cruiser": 1}
    with bound_registry(pax_registry):
        fleet = fleet_pool.fleet_report(state, "000", "p1", pax_registry)
    assert fleet.pool == command_tokens.fleet_pool_count(state, "p1") + 1


def test_lament_is_immune_to_direct_hit(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_tyrantslament"]
    with bound_registry(pax_registry):
        # Direct Hit is an action card: the general per-unit immunity covers it (T-0176).
        assert unit_immunity.immune_to_action_card(state, "p1", "tyrantslament")
        assert not unit_immunity.immune_to_action_card(state, "p1", "cruiser")
        assert reactions_combat._direct_hit_immune(state, "p1", "tyrantslament")  # noqa: SLF001


# --- T-0128: catalog readers ---------------------------------------------------------------


def test_tyrant_counts_toward_fleet_pool(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.systems["000"].space_units["p1"] = {"tyrantslament": 1}
    with bound_registry(pax_registry):
        report = fleet_pool.fleet_report(state, "000", "p1", pax_registry)
    assert "tyrantslament" in report.ships


def test_tyrant_over_fleet_pool_shows_excess(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].fleet_cc = 0
    state.systems["000"].space_units["p1"] = {"tyrantslament": 1}
    with bound_registry(pax_registry):
        report = fleet_pool.fleet_report(state, "000", "p1", pax_registry)
    assert report.excess >= 1


def test_tyrant_counts_as_ship_for_objective(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.systems["000"].space_units["p1"] = {"tyrantslament": 1}
    with bound_registry(pax_registry):
        ships = ship_roles.space_ships(state, pax_registry, "p1", "000")
    assert ships.get("tyrantslament", 0) == 1


def test_tyrant_cannot_be_produced(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.active_system = "000"
    state.tactical_step = TacticalStep.MOVEMENT
    state.systems["000"].space_units["p1"] = {}
    state.systems["000"].planet_units[_planets(state, "000")[0]] = {"p1": {"spacedock": 1}}
    from src.core.production import ProductionOrder, validate_production

    with bound_registry(pax_registry):
        with pytest.raises(ValueError):
            validate_production(
                state, HexGrid(), pax_registry, "p1",
                [ProductionOrder("tyrantslament", 1)],
            )


def test_tyrant_starts_space_combat(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.active_system = "000"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.systems["000"].space_units["p1"] = {"tyrantslament": 1}
    state.systems["000"].space_units["p2"] = {"cruiser": 1}
    with bound_registry(pax_registry):
        after = battle.start_combat(state, HexGrid(), pax_registry)
        assert after.active_combat is not None
        after = battle.resolve_afb(after, HexGrid(), pax_registry)
        after = battle.resume_after_triggers(after, HexGrid(), pax_registry)
        after = battle.roll_round(after, HexGrid(), pax_registry)
    combat = after.active_combat
    assert combat is not None
    assert any(
        len(entry.get("dice", [])) == 3
        for entry in combat.rolls.get("p1", [])
    )


def test_tyrant_sustains_a_hit(pax_registry: StaticDataRegistry) -> None:
    for seed in range(1, 400):
        state = _base_state(pax_registry)
        state.rng_seed = seed
        state.active_system = "000"
        state.tactical_step = TacticalStep.SPACE_COMBAT
        state.systems["000"].space_units["p1"] = {"tyrantslament": 1}
        state.systems["000"].space_units["p2"] = {"cruiser": 6}
        with bound_registry(pax_registry):
            started = battle.start_combat(state, HexGrid(), pax_registry)
            started = battle.resolve_afb(started, HexGrid(), pax_registry)
            rolled = battle.roll_round(started, HexGrid(), pax_registry)
            combat = rolled.active_combat
            if combat is None or combat.pending_hits.get("p1", 0) != 1:
                continue
            after = battle.assign_combat_hits(
                rolled, HexGrid(), pax_registry, "p1",
                sustain={"tyrantslament": 1}, destroy={}, destroy_damaged={},
            )
            damaged = after.systems["000"].damaged_units.get("space", {}).get("p1", {})
            assert damaged.get("tyrantslament", 0) == 1
            assert after.systems["000"].space_units["p1"].get("tyrantslament", 0) == 1
            return
    raise AssertionError("no seed produced exactly one hit on Tyrant")


def test_plenary_blocks_second_space_dock(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    with bound_registry(pax_registry):
        problem = strategy_cards.common.structure_problem(
            state, "p1", planet, "spacedock",
        )
    assert problem is not None


def test_plenary_counts_for_space_dock_objective(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    with bound_registry(pax_registry):
        value, goal, scoreable = objective_progress.evaluate(
            state, pax_registry, HexGrid(), "p1", "fwm"
        )
    assert value is not None and value >= 1


def test_plenary_counts_for_build_defenses_objective(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    # PAX 1.1 Build Defenses counts structures outside the player's own home system; place
    # the Plenary Orbital in p2's home system (001), where the two players are neighbours.
    planet = _planets(state, "001")[0]
    state.systems["001"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    with bound_registry(pax_registry):
        value, goal, scoreable = objective_progress.evaluate(
            state, pax_registry, HexGrid(), "p1", "build_defenses"
        )
    assert value is not None and value >= 1


def test_experimental_docks_include_plenary(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    planet = _planets(state, "000")[0]
    state.active_system = "000"
    state.systems["000"].planet_units[planet] = {"p2": {"plenaryorbital": 1}}
    with bound_registry(pax_registry):
        docks = reactions_invasion.docks_for_experimental(state, pax_registry, "p2")
    assert any(zone == planet for (_pos, zone) in docks)


def test_magen_structures_on_includes_plenary(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    with bound_registry(pax_registry):
        assert technologies_combat._structures_on(state.systems["000"], planet, "p1") >= 1


def test_plenary_keeps_structure_for_coexistence(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    state.systems["000"].planet_units[planet]["p2"] = {"infantry": 1}
    with bound_registry(pax_registry):
        exposed = coexistence.exposed_structures(state.systems["000"], planet, "p1")
    assert "plenaryorbital" in exposed


def test_tyrant_purges_when_captured(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_tyrantslament"]
    state.systems["000"].space_units["p1"] = {"tyrantslament": 1}
    with bound_registry(pax_registry):
        taken = capture.from_board(state, "p2", "p1", "000", "space", "tyrantslament", 1)
        assert taken == 1
        assert "absol_tyrantslament" not in state.players["p1"].relics
        assert "absol_tyrantslament" in state.decks.purged


def test_plenary_sarween_counts_it(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    with bound_registry(pax_registry):
        count = production.sarween_home_docks(state, pax_registry, "p1")
    assert count == 1


def test_plenary_purges_when_destroyed(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    with bound_registry(pax_registry):
        unit_ops.remove_units(
            state, state.systems["000"], planet, "p1", "plenaryorbital", 1,
            UnitCause.DESTROYED,
        )
        assert "absol_plenaryorbital" not in state.players["p1"].relics
        assert "absol_plenaryorbital" in state.decks.purged


def _reveal_objectives(state: GameState, registry: StaticDataRegistry) -> None:
    """A revealed stage I objective with one card left in its deck (Neuraloop's window)."""
    deck = objectives.deck_card_ids(registry, "public_stage_1_objective")
    state.objectives.revealed = [deck[0]]
    state.objectives.stage1_deck = [deck[1]]
    state.objectives.stage2_deck = []
    state.decks.secret_objective_deck = []


def test_neuraloop_purging_the_tyrant_card_removes_the_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0186 (user decision 2026-12-07): a relic unit card takes its unit off the board."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["neuraloop", "absol_tyrantslament"]
    state.systems["000"].space_units["p1"] = {"tyrantslament": 1, "destroyer": 1}
    _reveal_objectives(state, pax_registry)
    with bound_registry(pax_registry):
        offered = {
            option["value"]
            for option in relics_events.neuraloop_inputs(
                state, pax_registry, "p1", {}
            )[0]["options"]
        }
        assert "relic:absol_tyrantslament" in offered  # the card itself is still a choice
        relics_events.neuraloop(
            state, "p1",
            {"objective": state.objectives.revealed[0],
             "params": {"relic": "relic:absol_tyrantslament"}},
        )
    assert state.systems["000"].space_units["p1"] == {"destroyer": 1}
    assert "absol_tyrantslament" in state.decks.purged


@pax_ruling("C_relics/plenary-orbital/14")
def test_purging_the_plenary_card_removes_the_orbital(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    with bound_registry(pax_registry):
        relics.purge_relic(state, "p1", "absol_plenaryorbital", registry=pax_registry)
    assert state.systems["000"].planet_units[planet].get("p1", {}).get(
        "plenaryorbital", 0
    ) == 0
    assert "absol_plenaryorbital" in state.decks.purged


def test_an_official_game_has_no_relic_unit_link(registry: StaticDataRegistry) -> None:
    """No PAX link: the same purge in an official game leaves the unit alone."""
    state = _base_state(registry)
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    with bound_registry(registry):
        relics.purge_relic(state, "p1", "absol_plenaryorbital", registry=registry)
    assert state.systems["000"].planet_units[planet]["p1"]["plenaryorbital"] == 1


# --- T-0187: the ruling fixes ---------------------------------------------------------------


@pytest.mark.parametrize("dock", ["spacedock", "plenaryorbital"])
def test_thalnos_capacity_counts_ships_only(
    pax_registry: StaticDataRegistry, dock: str
) -> None:
    """C_relics "The Crown of Thalnos": a space dock (the Plenary included) adds no dice."""
    state = _base_state(pax_registry)
    state.active_system = "000"
    state.players["p1"].relics = ["thalnos"]
    state.systems["000"].space_units["p1"] = {"carrier": 1, "cruiser": 1}
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {dock: 1}}
    with bound_registry(pax_registry):
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
        inputs = relics_pax_b.thalnos_inputs(state, pax_registry, "p1", {})
    assert report.fighter_only > 0, "the dock still grants its fighter allowance"
    assert inputs and inputs[0]["max"] == report.general


def _quantumcore_plenary_state(
    registry: StaticDataRegistry, target_tile: str
) -> tuple[GameState, list[str]]:
    """The Plenary in space, the Quantumcore technology, a second system to activate."""
    state = _base_state(registry)
    state.players["p1"].technologies = [_QC_TECH]
    state.players["p1"].relics = ["absol_plenaryorbital"]
    state.systems["002"] = SystemState(position="002", system_id="10")
    state.systems["002"].space_units["p1"] = {"plenaryorbital": 1}
    planets = list(registry.systems[target_tile].planets)
    state.systems["003"] = SystemState(position="003", system_id=target_tile)
    for planet in planets:
        state.systems["003"].planet_owners[planet] = "p1"
    state.active_system = "003"
    return state, planets


def test_quantumcore_moves_the_plenary_only_to_a_deploy_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics "The Quantumcore" [U]: the destination satisfies the DEPLOY conditions."""
    state, planets = _quantumcore_plenary_state(pax_registry, "10")
    first, second = planets
    state.systems["003"].planet_units[first] = {"p1": {"spacedock": 1}}
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        accepted = _accept(
            state, "p1", f"technologies:{_QC_TECH}",
            {"source": "002|space|plenaryorbital", "target": f"{second}|plenaryorbital"},
        )
    assert accepted.systems["002"].space_units.get("p1", {}).get("plenaryorbital", 0) == 0
    assert accepted.systems["003"].planet_units[second]["p1"]["plenaryorbital"] == 1
    assert "absol_plenaryorbital" in accepted.players["p1"].relics  # the card stays with it
    # The planet holding a space dock is not a legal Plenary destination.
    state2, planets2 = _quantumcore_plenary_state(pax_registry, "10")
    state2.systems["003"].planet_units[planets2[0]] = {"p1": {"spacedock": 1}}
    with bound_registry(pax_registry):
        _fire(state2, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        with pytest.raises(ValueError):
            _accept(
                state2, "p1", f"technologies:{_QC_TECH}",
                {"source": "002|space|plenaryorbital",
                 "target": f"{planets2[0]}|plenaryorbital"},
            )


def test_quantumcore_plenary_needs_a_non_home_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only home planets in the active system -> no Plenary destination at all (DEPLOY)."""
    state, _planets_ = _quantumcore_plenary_state(pax_registry, "01")  # Jord: a home planet
    with bound_registry(pax_registry):
        inputs = relics_pax_b.quantumcore_inputs(state, pax_registry, "p1", {})
        targets = [option["value"] for option in inputs[1]["options"]]
    assert not any(value.endswith("|plenaryorbital") for value in targets)


def test_luxarch_placement_takes_the_card_out_of_play(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics "Luxarch Treatise" [U]: placed = out of the play area until purged."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_luxarchtreatise"]
    state.active_system = "000"
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept(state, "p1", "relics:absol_luxarchtreatise", {})
        assert "absol_luxarchtreatise" not in state.players["p1"].relics
        assert state.players["p1"].placed_relics == ["absol_luxarchtreatise"]
        offered = {
            option["value"]
            for option in relics_events.neuraloop_inputs(
                state, pax_registry, "p1", {}
            )[0]["options"]
        }
        assert "relic:absol_luxarchtreatise" not in offered
        with pytest.raises(ValueError):
            relics.transfer(state, "p1", "p2", "absol_luxarchtreatise")
        _fire(state, GameEvent.TACTICAL_ACTION, Moment.END, "p1")
    assert "absol_luxarchtreatise" in state.decks.purged
    assert not state.players["p1"].placed_relics


def test_luxarch_activation_returns_the_tactic_token_to_reinforcements(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics "Luxarch Treatise" [A]: the tactics token goes to reinforcements (5.2a)."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["absol_luxarchtreatise"]
    state.systems["000"].command_tokens = ["p1"]
    state.players["p1"].tactical_cc = 3
    state.players["p1"].cc_reinf = 2
    with bound_registry(pax_registry):
        new_state = tactical.activate_system(state, HexGrid(), "000")
    assert new_state.players["p1"].tactical_cc == 2
    assert new_state.players["p1"].cc_reinf == 3
    assert new_state.systems["000"].command_tokens == ["p1"]


def _secret_objective_ids(registry: StaticDataRegistry, count: int) -> list[str]:
    return [
        card.id
        for card in registry.catalog.all(ComponentCategory.SECRET_OBJECTIVE).values()
    ][:count]


def test_obsidian_loss_discards_one_unscored_secret(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics "The Obsidian" [A]/[U]: over the limit, discard 1 unscored, no VP lost."""
    state = _base_state(pax_registry)
    ids = _secret_objective_ids(pax_registry, 4)
    state.players["p1"].relics = ["obsidian"]
    state.players["p1"].private.secret_objectives = ids[:3]
    state.players["p1"].scored_secrets = [ids[3]]
    points = state.players["p1"].victory_points
    with bound_registry(pax_registry):
        relics.purge_relic(state, "p1", "obsidian", registry=pax_registry)
        offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
        assert offers and offers[0].mandatory
        state = triggers.accept_offer(state, "p1", offers[0].id, {"objective": ids[0]})
    assert state.players["p1"].private.secret_objectives == ids[1:3]
    assert state.players["p1"].scored_secrets == [ids[3]]
    assert state.players["p1"].victory_points == points
    assert ids[0] in state.decks.secret_objective_deck


def test_obsidian_all_scored_discards_nothing(pax_registry: StaticDataRegistry) -> None:
    """C_relics "The Obsidian" [U]: all objectives scored -> nothing happens."""
    state = _base_state(pax_registry)
    ids = _secret_objective_ids(pax_registry, 4)
    state.players["p1"].relics = ["obsidian"]
    state.players["p1"].scored_secrets = ids
    with bound_registry(pax_registry):
        relics.purge_relic(state, "p1", "obsidian", registry=pax_registry)
    assert not state.pending_offers
    assert state.players["p1"].scored_secrets == ids


def test_obsidian_one_unscored_opens_a_one_option_offer(
    pax_registry: StaticDataRegistry,
) -> None:
    """Review T-0187: a single unscored card still opens a mandatory one-option offer."""
    state = _base_state(pax_registry)
    ids = _secret_objective_ids(pax_registry, 4)
    state.players["p1"].relics = ["obsidian"]
    state.players["p1"].private.secret_objectives = [ids[0]]
    state.players["p1"].scored_secrets = ids[1:]
    with bound_registry(pax_registry):
        relics.purge_relic(state, "p1", "obsidian", registry=pax_registry)
        offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
        assert offers and offers[0].mandatory
        hook = rules_hooks.hook_by_seq(offers[0].hook_seq)
        assert hook is not None and hook.inputs is not None
        inputs = hook.inputs(state, pax_registry, "p1", offers[0].ctx)
        assert len(inputs[0]["options"]) == 1
        state = triggers.accept_offer(state, "p1", offers[0].id, {"objective": ids[0]})
    assert state.players["p1"].private.secret_objectives == []


def test_losing_an_unrelated_relic_does_not_trim_secrets(
    pax_registry: StaticDataRegistry,
) -> None:
    """Review T-0187: only a loss that LOWERS the secret limit trims; another relic never does."""
    state = _base_state(pax_registry)
    ids = _secret_objective_ids(pax_registry, 4)
    state.players["p1"].relics = ["obsidian", "codex"]
    state.players["p1"].private.secret_objectives = ids[:3]
    state.players["p1"].scored_secrets = [ids[3]]
    with bound_registry(pax_registry):
        relics.purge_relic(state, "p1", "codex", registry=pax_registry)
    assert not state.pending_offers
    assert state.players["p1"].private.secret_objectives == ids[:3]
    assert state.players["p1"].scored_secrets == [ids[3]]


# --- Maw of Worlds: the "would exhaust" substitution (T-0199) ---------------------------------


def _maw_state(registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["mawofworlds"]
    state.players["p1"].technologies = ["amd"]
    return state


def test_maw_takes_the_exhaust_of_a_technology(pax_registry: StaticDataRegistry) -> None:
    """C_relics "Maw of Worlds" [A]: the relic is exhausted instead of the ready card."""
    state = _maw_state(pax_registry)
    with bound_registry(pax_registry):
        exhaust.exhaust_technology(state, "p1", "amd")
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        assert "Maw of Worlds" in offer.label
        state = triggers.accept_offer(state, "p1", offer.id, {})
    assert "amd" not in state.players["p1"].exhausted_technologies
    assert "mawofworlds" in state.players["p1"].exhausted_relics


def test_maw_offer_declined_leaves_the_cost_paid(pax_registry: StaticDataRegistry) -> None:
    """The clause is "you may": declining keeps the technology exhausted and Maw ready."""
    state = _maw_state(pax_registry)
    with bound_registry(pax_registry):
        exhaust.exhaust_technology(state, "p1", "amd")
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.decline_offer(state, "p1", offer.id)
    assert "amd" in state.players["p1"].exhausted_technologies
    assert "mawofworlds" not in state.players["p1"].exhausted_relics


def test_maw_is_not_offered_for_an_already_exhausted_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics "Maw of Worlds" [A]: the other card must be ready and able to be exhausted."""
    state = _maw_state(pax_registry)
    state.players["p1"].exhausted_technologies = ["amd"]
    with bound_registry(pax_registry):
        exhaust.exhaust_technology(state, "p1", "amd")
    assert not state.pending_offers


def test_maw_must_itself_be_ready_to_pay(pax_registry: StaticDataRegistry) -> None:
    state = _maw_state(pax_registry)
    state.players["p1"].exhausted_relics = ["mawofworlds"]
    with bound_registry(pax_registry):
        exhaust.exhaust_technology(state, "p1", "amd")
    assert not state.pending_offers
    assert "amd" in state.players["p1"].exhausted_technologies


def test_maw_takes_the_exhaust_of_a_legendary_planet_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """The real path: the legendary card's own window exhausts it, then Maw offers the swap."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["mawofworlds"]
    state.players["p1"].controlled_planets = [
        *state.players["p1"].controlled_planets, "mallice",
    ]
    with bound_registry(pax_registry):
        _fire(state, GameEvent.TURN, Moment.END, "p1")
        exterrix = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", exterrix.id, {"mode": "trade_goods"})
        assert "mallice" in state.players["p1"].exhausted_legendaries
        maw = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", maw.id, {})
    assert state.players["p1"].trade_goods == 2  # Exterrix Headquarters still resolved
    assert "mallice" not in state.players["p1"].exhausted_legendaries
    assert "mawofworlds" in state.players["p1"].exhausted_relics


def test_maw_is_not_offered_when_the_card_changes_hands(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics "Maw of Worlds" [A]: the other card must be READY, so a card that merely arrives
    exhausted with a captured planet was not "would exhaust" and Maw cannot replace it."""
    from src.core import control

    state = _base_state(pax_registry)
    state.players["p1"].controlled_planets = [
        *state.players["p1"].controlled_planets, "mallice",
    ]
    state.players["p1"].exhausted_legendaries = ["mallice"]
    state.players["p2"].relics = ["mawofworlds"]
    state.systems["000"].planet_owners["mallice"] = "p1"
    with bound_registry(pax_registry):
        control.set_planet_control(
            state, "000", "mallice", "p2", registry=pax_registry
        )
    assert "mallice" in state.players["p2"].exhausted_legendaries
    assert not state.pending_offers


# --- Lightrail Ordnance: the "at any time" purge (T-0199) -------------------------------------


def _lightrail_state(registry: StaticDataRegistry) -> tuple[GameState, str]:
    state = _base_state(registry)
    state.players["p1"].relics = ["lightrailordnance"]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"spacedock": 1, "infantry": 2}}
    state.systems["000"].space_units = {
        "p1": {"cruiser": 1, "fighter": 2},
        "p2": {"destroyer": 1},
    }
    return state, planet


def test_lightrail_purges_itself_to_destroy_its_dock_and_every_ship(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics "Lightrail Ordnance": "destroy all ships in its system's space area" - every
    owner's, and only that system."""
    state, planet = _lightrail_state(pax_registry)
    state.systems["001"].space_units = {"p2": {"carrier": 1}}
    with bound_registry(pax_registry):
        implemented = relic_actions.run_any_time_effect(
            state, pax_registry, "p1", "lightrailordnance",
            {"dock": f"000|{planet}|spacedock"},
        )
    assert implemented
    player = state.players["p1"]
    assert "lightrailordnance" not in player.relics
    assert "lightrailordnance" in state.decks.purged
    assert "spacedock" not in state.systems["000"].planet_units[planet].get("p1", {})
    assert state.systems["000"].planet_units[planet]["p1"]["infantry"] == 2  # ground units stay
    assert not state.systems["000"].space_units
    assert state.systems["001"].space_units == {"p2": {"carrier": 1}}  # another system untouched


def test_lightrail_destroys_the_plenary_orbital_and_its_relic(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_relics "Lightrail Ordnance" [C]: the Plenary counts as a dock, so it may be the target."""
    state, planet = _lightrail_state(pax_registry)
    state.players["p1"].relics = ["lightrailordnance", "absol_plenaryorbital"]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1, "infantry": 1}}
    with bound_registry(pax_registry):
        relic_actions.run_any_time_effect(
            state, pax_registry, "p1", "lightrailordnance",
            {"dock": f"000|{planet}|plenaryorbital"},
        )
    player = state.players["p1"]
    assert "lightrailordnance" not in player.relics
    assert "absol_plenaryorbital" not in player.relics  # the unit loss purges its card
    assert "absol_plenaryorbital" in state.decks.purged
    assert "plenaryorbital" not in state.systems["000"].planet_units[planet]["p1"]
    assert not state.systems["000"].space_units


def test_lightrail_needs_a_space_dock(pax_registry: StaticDataRegistry) -> None:
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["lightrailordnance"]
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="no space dock"):
            relic_actions.run_any_time_effect(
                state, pax_registry, "p1", "lightrailordnance", {}
            )
    assert "lightrailordnance" in state.players["p1"].relics


def test_lightrail_form_exposes_its_docks(pax_registry: StaticDataRegistry) -> None:
    """The UI window reads the dock list from the relic form (``any_time``, not an ACTION)."""
    state, planet = _lightrail_state(pax_registry)
    with bound_registry(pax_registry):
        info = relic_actions.form(state, pax_registry, "p1", "lightrailordnance")
    assert info["kind"] == "passive"
    assert info["any_time"] is True
    assert info["implemented"] is True
    values = [option["value"] for option in info["inputs"][0]["options"]]
    assert f"000|{planet}|spacedock" in values
    label = next(
        option["label"] for option in info["inputs"][0]["options"]
        if option["value"] == f"000|{planet}|spacedock"
    )
    assert "Space Dock" in label  # the registry unit name, never the raw base type
    assert "SPACEDOCK" not in label


def test_lightrail_form_has_no_picker_without_a_dock(
    pax_registry: StaticDataRegistry,
) -> None:
    """No dock -> no empty picker: the form is blocked and the playability row is not playable."""
    from src.core import relic_cards

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["lightrailordnance"]
    with bound_registry(pax_registry):
        info = relic_actions.form(state, pax_registry, "p1", "lightrailordnance")
        rows = relic_cards.playability(state, pax_registry, "p1")
    assert info["any_time"] is True
    assert info["inputs"] == []
    row = next(r for r in rows if r["relic_id"] == "lightrailordnance")
    assert row["any_time"] is True
    assert row["playable"] is False
    assert row["reason"] == "You have no space dock on the board to destroy."


def test_lightrail_playability_row_offers_the_driver(
    pax_registry: StaticDataRegistry,
) -> None:
    """With a dock the row is playable (``POST /relic/use``) while ``kind`` stays passive."""
    from src.core import relic_cards

    state, planet = _lightrail_state(pax_registry)
    with bound_registry(pax_registry):
        rows = relic_cards.playability(state, pax_registry, "p1")
    row = next(r for r in rows if r["relic_id"] == "lightrailordnance")
    assert row["kind"] == "passive"
    assert row["any_time"] is True
    assert row["playable"] is True
    assert row["reason"] is None


def test_lightrail_rejects_a_foreign_dock(pax_registry: StaticDataRegistry) -> None:
    """A forged answer naming another player's dock is outside the legal options."""
    state, planet = _lightrail_state(pax_registry)
    state.systems["001"].planet_units[_planets(state, "001")[0]] = {"p2": {"spacedock": 1}}
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="Choose a valid option for: Space dock"):
            relic_actions.run_any_time_effect(
                state, pax_registry, "p1", "lightrailordnance",
                {"dock": f"001|{_planets(state, '001')[0]}|spacedock"},
            )
    assert "lightrailordnance" in state.players["p1"].relics


def test_lightrail_rejects_a_player_without_the_relic(
    pax_registry: StaticDataRegistry,
) -> None:
    """The not-owned branch is its own refusal (the router turns it into a distinct 422)."""
    state, planet = _lightrail_state(pax_registry)
    state.players["p1"].relics = []
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="You do not have the relic Lightrail Ordnance"):
            relic_actions.run_any_time_effect(
                state, pax_registry, "p1", "lightrailordnance",
                {"dock": f"000|{planet}|spacedock"},
            )


def test_ready_substituted_readies_the_valefar_twin(pax_registry: StaticDataRegistry) -> None:
    """A copied technology is two cards with one exhausted state: the swap readies both."""
    state = _maw_state(pax_registry)
    state.players["p1"].technologies = ["amd", "vax"]
    state.players["p1"].assimilated = {"vax": "amd"}
    with bound_registry(pax_registry):
        exhaust.exhaust_technology(state, "p1", "vax")
        assert set(state.players["p1"].exhausted_technologies) == {"amd", "vax"}
        exhaust.ready_substituted(state, "p1", exhaust.EXHAUST_KIND_TECHNOLOGY, "vax")
    assert state.players["p1"].exhausted_technologies == []


def test_lightrail_any_time_clause_is_pax_only(registry: StaticDataRegistry) -> None:
    """The official Lightrail Ordnance has no purge clause: base-game relics stay unchanged."""
    state, planet = _lightrail_state(registry)
    with bound_registry(registry):
        assert relic_actions.is_any_time("lightrailordnance") is False
        assert relic_actions.run_any_time_effect(
            state, registry, "p1", "lightrailordnance", {"dock": f"000|{planet}|spacedock"}
        ) is False
    assert "lightrailordnance" in state.players["p1"].relics
    assert state.systems["000"].planet_units[planet]["p1"]["spacedock"] == 1


# --- the kit ----------------------------------------------------------------------------------

CASES = {
    "shard": _shard_case,
    "mawofworlds": _maw_case,
    "nanoforge": _nanoforge_case,
    "emelpar": _scepter_case,
    "stellarconverter": _converter_case,
    "thalnos": _thalnos_case,
    "lightrailordnance": _lightrail_case,
    "luxarch": _luxarch_case,
    "syncretone": _syncretone_case,
    "quantumcore": _quantumcore_case,
    "plenaryorbital": _orbital_case,
    "tyrantslament": _lament_case,
}

EXTRA_CASES = {
    "nanoforge_reconstruction": _reconstruction_case,
    "luxarch_effects": _luxarch_effects_case,
}

# Every key registered in this ticket: the PAX registration must use the entry's manifest source.
PAX_KEYS = (
    "relics:shard",
    "relics:mawofworlds",
    "relics:nanoforge",
    "relics:emelpar",
    "relics:stellarconverter",
    "relics:thalnos",
    "relics:lightrailordnance",
    "relics:absol_luxarchtreatise",
    "relics:absol_syncretone",
    "relics:quantumcore",
    "relics:absol_plenaryorbital",
    "relics:absol_tyrantslament",
    "technologies:absol_techquantumcore",
)


@pytest.mark.parametrize("card", sorted(CASES))
def test_each_card(
    card: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    run_pax_case(CASES[card](), official=registry, pax=pax_registry)


@pytest.mark.parametrize("case", sorted(EXTRA_CASES))
def test_extra_clause(
    case: str, registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    run_pax_case(EXTRA_CASES[case](), official=registry, pax=pax_registry)


@pytest.mark.parametrize("key", PAX_KEYS)
def test_registration_uses_the_entry_source(
    key: str, pax_registry: StaticDataRegistry
) -> None:
    """No PAX registration may use a literal source (T-0120 review fix)."""
    entry_key = key
    replaced = pax_registry.variant_replaced.get(key)
    if replaced is None:
        source = variants.variant_source_of(pax_registry, key)
    else:
        source = replaced
    assert source is not None, key
    rules_hooks.ensure_loaded()
    hooks = [
        hook
        for hook in rules_hooks.all_hooks()
        if hook.variant is not None
        and rules_hooks.hook_component_key(hook) == entry_key
    ]
    assert hooks or key.startswith("relics:absol_"), key
    assert {hook.variant for hook in hooks} <= {source}, key
    assert variants.pax_registered(pax_registry, key)


# --- T-0384: C_relics plenary-orbital .. stellar-converter (PAX points) ---------------------


def _orbital_state(
    registry: StaticDataRegistry,
) -> tuple[GameState, str]:
    """p1 holds the Plenary Orbital relic; its unit sits on the first 000 planet."""
    state = _base_state(registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    state.systems["000"].planet_units[planet] = {"p1": {"plenaryorbital": 1}}
    return state, planet


@pax_ruling("C_relics/plenary-orbital/1")
def test_plenary_immunity_opponents_only_owner_affected_normally(
    pax_registry: StaticDataRegistry,
) -> None:
    """Opponents' action cards and faction abilities (plots included) cannot affect it;
    the owner's own cards and abilities reach it normally."""
    state, _planet = _orbital_state(pax_registry)
    with bound_registry(pax_registry):
        assert unit_immunity.immune_to_action_card(state, "p1", "plenaryorbital", "p2")
        assert not unit_immunity.immune_to_action_card(state, "p1", "plenaryorbital", "p1")
        assert unit_immunity.immune_to_faction_ability(state, "p1", "plenaryorbital", "p2")
        assert not unit_immunity.immune_to_faction_ability(state, "p1", "plenaryorbital", "p1")
        # A plain space dock has no such immunity (control).
        assert not unit_immunity.immune_to_action_card(state, "p1", "spacedock", "p2")
        assert not unit_immunity.immune_to_faction_ability(state, "p1", "spacedock", "p2")


@pax_ruling("C_relics/plenary-orbital/2")
def test_plenary_is_a_structure_dock_placed_on_a_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """As a space dock it is a structure and a unit, placed on a planet; a planet holds
    only one space dock."""
    from src.core.unit_catalog import Placement, is_structure, placement_of

    unit = pax_registry.units["plenaryorbital"]
    assert unit.is_structure and unit.counts_as == "spacedock"
    assert is_structure("plenaryorbital", pax_registry)
    assert placement_of("plenaryorbital") is Placement.PLANET
    state = _base_state(pax_registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept(state, "p1", "relics:absol_plenaryorbital", {"planet": planet})
        assert state.systems["000"].planet_units[planet]["p1"]["plenaryorbital"] == 1
        # One space dock per planet: a normal dock may not join it there.
        assert (
            strategy_cards.common.structure_problem(state, "p1", planet, "spacedock")
            is not None
        )


@pax_ruling("C_relics/plenary-orbital/3")
def test_plenary_is_an_additional_dock_with_its_own_stats(
    pax_registry: StaticDataRegistry,
) -> None:
    """A separate, additional space dock unit with its own stats; the player's existing
    space docks are untouched by its deployment."""
    unit = pax_registry.units["plenaryorbital"]
    assert unit.base_type == "plenaryorbital" and unit.base_type != "spacedock"
    assert unit.production_value == 10
    assert unit.cost is None
    state = _base_state(pax_registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_plenaryorbital"]
    dock_planet, deploy_planet = _planets(state, "000")[:2]
    state.systems["000"].planet_units[dock_planet] = {"p1": {"spacedock": 1}}
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept(
            state, "p1", "relics:absol_plenaryorbital", {"planet": deploy_planet}
        )
    units = state.systems["000"].planet_units
    assert units[dock_planet]["p1"]["spacedock"] == 1  # the existing dock stays
    assert units[deploy_planet]["p1"]["plenaryorbital"] == 1  # the relic dock is added


@pax_ruling("C_relics/plenary-orbital/4")
def test_plenary_fighter_allowance_is_not_general_capacity(
    pax_registry: StaticDataRegistry,
) -> None:
    """"Up to 8 fighters ... do not count against capacity" is a fighter allowance,
    not a capacity value: it fills ``fighter_only`` and never ``general``."""
    assert pax_registry.units["plenaryorbital"].capacity_value == 8
    state, _planet = _orbital_state(pax_registry)
    state.systems["000"].space_units["p1"] = {"cruiser": 2, "fighter": 12}
    bare, _ = _orbital_state(pax_registry)
    bare.players["p1"].relics = []
    bare.systems["000"].planet_units[_planets(bare, "000")[0]] = {}
    bare.systems["000"].space_units["p1"] = {"cruiser": 2, "fighter": 12}
    with bound_registry(pax_registry):
        report = capacity.capacity_report(state, pax_registry, "000", "p1")
        baseline = capacity.capacity_report(bare, pax_registry, "000", "p1")
    assert report.fighter_only == 8
    assert baseline.fighter_only == 0
    assert report.general == baseline.general


@pax_ruling("C_relics/plenary-orbital/5")
def test_plenary_fleet_allowance_capped_at_two_present_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    """"Up to 2 non-fighter ships in the system do not count against your fleet pool":
    present ships only, fighters excluded, capped at 2 (``fleetSupplyBonus``).

    Fighter exclusion, spelled out: with only fighters present the allowance is 0 (the
    same proof as ``test_orbital_fleet_bonus_ignores_fighters`` above, where 3 fighters
    plus 1 cruiser raise the pool by exactly 1, not 2).
    """
    assert pax_registry.units["plenaryorbital"].fleet_supply_bonus == 2
    state, _planet = _orbital_state(pax_registry)
    state.systems["000"].space_units["p1"] = {"cruiser": 4, "fighter": 5}
    state.systems["001"].space_units["p1"] = {"cruiser": 3}
    fighters_only, _planet = _orbital_state(pax_registry)
    fighters_only.systems["000"].space_units["p1"] = {"fighter": 6}
    with bound_registry(pax_registry):
        pool = command_tokens.fleet_pool_count(state, "p1")
        here = fleet_pool.fleet_report(state, "000", "p1", pax_registry)
        away = fleet_pool.fleet_report(state, "001", "p1", pax_registry)
        fighters_pool = fleet_pool.fleet_report(fighters_only, "000", "p1", pax_registry)
    assert here.pool == pool + 2  # 4 cruisers present, allowance capped at 2
    assert away.pool == pool  # the allowance is only for ships in the Plenary's system
    assert fighters_pool.pool == pool  # fighters never consume the non-fighter allowance


@pax_ruling("C_relics/plenary-orbital/6")
def test_blockaded_plenary_produces_ground_forces_but_not_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    """A blockaded Plenary can still produce ground forces but cannot produce ships."""
    from src.core.production import ProductionOrder, validate_production

    state, _planet = _orbital_state(pax_registry)
    state.tactical_step = TacticalStep.MOVEMENT
    state.players["p1"].trade_goods = 10
    state.systems["000"].space_units["p2"] = {"destroyer": 1}  # the blockade
    with bound_registry(pax_registry):
        assert production.is_blockaded(state, "p1", "000")
        with pytest.raises(ValueError, match="blockade"):
            validate_production(
                state, HexGrid(), pax_registry, "p1", [ProductionOrder("cruiser", 1)]
            )
        validate_production(
            state, HexGrid(), pax_registry, "p1", [ProductionOrder("infantry", 1)]
        )


@pax_ruling("C_relics/plenary-orbital/7")
def test_plenary_destroyed_when_enemy_ground_forces_hold_its_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """Destroyed (and the relic purged) when its planet holds another player's ground
    forces and none of its owner's; it survives while the owner has ground forces there."""
    from src.core import coexistence

    state, planet = _orbital_state(pax_registry)
    state.systems["000"].planet_units[planet]["p2"] = {"infantry": 1}
    with bound_registry(pax_registry):
        destroyed = coexistence.destroy_exposed_structures(state, "000", planet)
    assert destroyed == {"p1": {"plenaryorbital": 1}}
    assert not state.systems["000"].planet_units[planet].get("p1", {}).get("plenaryorbital")
    assert "absol_plenaryorbital" in state.decks.purged

    held, held_planet = _orbital_state(pax_registry)
    held.systems["000"].planet_units[held_planet]["p1"]["infantry"] = 1
    held.systems["000"].planet_units[held_planet]["p2"] = {"infantry": 1}
    with bound_registry(pax_registry):
        assert coexistence.destroy_exposed_structures(held, "000", held_planet) == {}
    assert held.systems["000"].planet_units[held_planet]["p1"]["plenaryorbital"] == 1
    assert "absol_plenaryorbital" in held.players["p1"].relics


@pax_ruling("C_relics/plenary-orbital/8")
def test_plenary_cannot_be_captured(pax_registry: StaticDataRegistry) -> None:
    """Structures are not a capturable category, so the Plenary cannot be captured."""
    from src.core import capture

    state, planet = _orbital_state(pax_registry)
    with bound_registry(pax_registry):
        assert not capture.capturable("plenaryorbital", state, "p1")
        assert capture.from_board(state, "p2", "p1", "000", planet, "plenaryorbital", 1) == 0
    assert state.systems["000"].planet_units[planet]["p1"]["plenaryorbital"] == 1
    assert "absol_plenaryorbital" in state.players["p1"].relics


@pax_ruling("C_relics/plenary-orbital/9")
def test_reactor_meltdown_cannot_target_the_plenary_from_either_side(
    pax_registry: StaticDataRegistry,
) -> None:
    """An opponent's Reactor Meltdown cannot target it (the card immunity), and the owner
    cannot target it either (Meltdown cannot destroy the player's own space dock)."""
    from src.core.hooks import action_cards_economy, card_targets_economy

    state, planet = _orbital_state(pax_registry)
    with bound_registry(pax_registry):
        # Opponent: the dock is a candidate, but the card itself is stopped.
        assert (planet, "p1") in card_targets_economy.meltdown_targets(
            state, pax_registry, "p2"
        )
        with pytest.raises(ValueError, match="cannot be affected"):
            action_cards_economy.reactor_meltdown(
                state, pax_registry, "p2", {"planet": planet, "owner": "p1"}
            )
        # Owner: own space docks are never Meltdown targets.
        assert (planet, "p1") not in card_targets_economy.meltdown_targets(
            state, pax_registry, "p1"
        )
        with pytest.raises(ValueError):
            action_cards_economy.reactor_meltdown(
                state, pax_registry, "p1", {"planet": planet, "owner": "p1"}
            )
    assert state.systems["000"].planet_units[planet]["p1"]["plenaryorbital"] == 1
    assert "absol_plenaryorbital" in state.players["p1"].relics


@pax_ruling("C_relics/plenary-orbital/10")
def test_compensated_disarmament_does_not_affect_the_plenary(
    pax_registry: StaticDataRegistry,
) -> None:
    """Compensated Disarmament removes ground forces; the Plenary (a structure) is
    untouched and pays nothing."""
    from src.core.hooks import agendas_pax

    state, planet = _orbital_state(pax_registry)
    state.players["p1"].trade_goods = 0
    state.systems["000"].planet_units[planet]["p1"].update(
        {"plenaryorbital": 1, "infantry": 2}
    )
    with bound_registry(pax_registry):
        agendas_pax._pax_disarmament_run(state, {"planet": planet})  # noqa: SLF001
    units = state.systems["000"].planet_units[planet]["p1"]
    assert units.get("plenaryorbital") == 1
    assert not units.get("infantry")
    assert state.players["p1"].trade_goods == 2  # 1 TG per infantry removed
    assert "absol_plenaryorbital" in state.players["p1"].relics


@pax_ruling("C_relics/plenary-orbital/11")
def test_plenary_has_no_cost_so_cost_counting_effects_cannot_choose_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """It has no cost (structures have none): the central printed-cost read is 0 and a
    production effect that counts unit costs cannot choose it."""
    from src.core.production import ProductionOrder, validate_production

    assert pax_registry.units["plenaryorbital"].cost is None
    state, _planet = _orbital_state(pax_registry)
    state.players["p1"].trade_goods = 10
    with bound_registry(pax_registry):
        assert production.printed_order_cost(
            state, pax_registry, "p1", [ProductionOrder("plenaryorbital", 1)]
        ) == 0
        assert production.printed_order_cost(
            state, pax_registry, "p1", [ProductionOrder("cruiser", 1)]
        ) == 2
        with pytest.raises(ValueError):
            validate_production(
                state,
                HexGrid(),
                pax_registry,
                "p1",
                [ProductionOrder("plenaryorbital", 1)],
            )


@pax_ruling("C_relics/plenary-orbital/12")
def test_colonial_redistribution_removes_the_plenary_and_purges_the_relic(
    pax_registry: StaticDataRegistry,
) -> None:
    """An agenda that removes every unit on its planet is neither an action card nor a
    faction ability, so it removes the Plenary and purges this relic."""
    from src.core.hooks import agendas_pax

    state, planet = _orbital_state(pax_registry)
    state.systems["000"].planet_units[planet]["p1"].update(
        {"plenaryorbital": 1, "infantry": 2}
    )
    with bound_registry(pax_registry):
        agendas_pax._pax_redistribution_run(state, pax_registry, {"planet": planet})  # noqa: SLF001
    assert not state.systems["000"].planet_units[planet].get("p1")
    assert "absol_plenaryorbital" not in state.players["p1"].relics
    assert "absol_plenaryorbital" in state.decks.purged


@pax_ruling("C_relics/plenary-orbital/13")
def test_owner_quantumcore_may_destroy_the_plenary(
    pax_registry: StaticDataRegistry,
) -> None:
    """The owner's own Quantumcore technology may destroy the Plenary to return the
    committed ground forces to space, which purges this relic."""
    state, planet = _orbital_state(pax_registry)
    state.active_player_id = "p2"
    state.tactical_step = TacticalStep.INVASION
    state.invasion = InvasionState(
        position="000", attacker="p2", phase=InvasionPhase.COMMIT
    )
    state.players["p1"].technologies = [_QC_TECH]
    state.players["p1"].relics = ["quantumcore", "absol_plenaryorbital"]
    state.systems["000"].space_units["p2"] = {"carrier": 1, "infantry": 2}
    with bound_registry(pax_registry):
        state = invasion.commit_ground_forces(
            state, pax_registry, {planet: {"infantry": 2}}
        )
        state = _accept(
            state, "p1", f"technologies:{_QC_TECH}", {"structure": f"{planet}|plenaryorbital"}
        )
    system = state.systems["000"]
    assert system.space_units["p2"]["infantry"] == 2  # committed forces returned
    assert not system.planet_units.get(planet, {}).get("p1", {}).get("plenaryorbital")
    assert "absol_plenaryorbital" in state.decks.purged
    assert "quantumcore" in state.decks.purged


@pax_ruling("C_relics/plenary-orbital/16")
def test_plenary_deploy_is_once_from_reinforcements_not_production(
    pax_registry: StaticDataRegistry,
) -> None:
    """DEPLOY may be used only once, from reinforcements; it is not production and cannot
    be repeated while the unit is on the board."""
    from src.core.production import ProductionOrder, validate_production

    state = _base_state(pax_registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept(state, "p1", "relics:absol_plenaryorbital", {"planet": planet})
        assert state.systems["000"].planet_units[planet]["p1"]["plenaryorbital"] == 1
        assert not relics_pax_b._orbital_can_deploy(state, "p1")  # noqa: SLF001
        with pytest.raises(ValueError):
            validate_production(
                state,
                HexGrid(),
                pax_registry,
                "p1",
                [ProductionOrder("plenaryorbital", 1)],
            )
        # A second activation elsewhere offers no second DEPLOY.
        state.systems["002"] = SystemState(position="002", system_id="10")
        second = list(pax_registry.systems["10"].planets)
        for other in second:
            state.systems["002"].planet_owners[other] = "p1"
        state.active_system = "002"
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        assert not [
            offer
            for offer in state.pending_offers
            if offer.player_id == "p1" and "Plenary" in offer.label
        ]


@pax_ruling("C_relics/plenary-orbital/17")
def test_plenary_may_deploy_into_a_blockaded_system_without_being_destroyed(
    pax_registry: StaticDataRegistry,
) -> None:
    """It may be deployed into a system containing another player's ships; it is then
    blockaded, not destroyed (DEPLOY has no battle or empty-system condition)."""
    state = _base_state(pax_registry)
    state.active_system = "000"
    state.players["p1"].relics = ["absol_plenaryorbital"]
    planet = _planets(state, "000")[0]
    state.systems["000"].space_units["p2"] = {"cruiser": 1}  # enemy ships present
    with bound_registry(pax_registry):
        _fire(state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, "p1")
        state = _accept(state, "p1", "relics:absol_plenaryorbital", {"planet": planet})
        assert state.systems["000"].planet_units[planet]["p1"]["plenaryorbital"] == 1
        assert production.is_blockaded(state, "p1", "000")
    assert "absol_plenaryorbital" in state.players["p1"].relics  # not destroyed


@pax_ruling("C_relics/plenary-orbital/18")
def test_plenary_production_10_is_not_reduced_by_an_exhausted_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """Its PRODUCTION 10 is not reduced by the planet being exhausted."""
    state, planet = _orbital_state(pax_registry)
    state.players["p1"].exhausted_planets = [planet]
    with bound_registry(pax_registry):
        producers = production.producers(state, pax_registry, "p1", "000")
    plenary = [p for p in producers if p.base_type == "plenaryorbital"]
    assert plenary and plenary[0].value == 10 and plenary[0].per_unit == 10


# --- Quantumcore (PAX points not proven in tests/test_relics.py) ----------------------------


@pax_ruling("C_relics/quantumcore/2")
def test_pax_quantumcore_is_not_a_faction_technology_and_counts_both_colours(
    pax_registry: StaticDataRegistry,
) -> None:
    """Quantumcore 2: not a faction technology (Nekro cannot copy it nor gain it from
    their deck), and it counts as ONE technology that is both red and yellow - one
    prerequisite of each colour, one technology when a count matters."""
    from collections import Counter

    from src.core import technology as tech_module
    from src.core.hooks.factions import nekro as nekro_hooks

    tech = pax_registry.technologies["absol_techquantumcore"]
    assert tech.faction is None
    assert set(tech.types) == {"CYBERNETIC", "WARFARE"}
    state = _base_state(pax_registry)
    state.players["p1"].faction = "nekro"
    state.players["p1"].technologies = [*tech_module.ASSIMILATORS, "absol_techquantumcore"]
    sol_faction_tech = next(
        t.id for tid, t in sorted(pax_registry.technologies.items()) if t.faction == "sol"
    )
    state.players["p2"].technologies = ["absol_techquantumcore", sol_faction_tech]
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        assimilable = nekro_hooks.assimilable_techs(state, pax_registry, "p1", ["p2"])
        assert sol_faction_tech in assimilable
        assert "absol_techquantumcore" not in assimilable
        assert "absol_techquantumcore" not in nekro_hooks.gainable_techs(
            state, pax_registry, "p1", ["p2"]
        )
        assert "absol_techquantumcore" not in tech_module.tech_pool(
            state, pax_registry, "p1"
        )
        owner = _base_state(pax_registry)
        owner.players["p1"].technologies = ["absol_techquantumcore"]
        assert len(owner.players["p1"].technologies) == 1  # one technology
        # One technology when a count matters: owned cards and the generic colour count
        # (the total behind ``owned_colors``) still see a single technology.
        assert tech_module.owned_cards(owner, "p1") == ["absol_techquantumcore"]
        assert sum(tech_module.owned_colors(owner, pax_registry, "p1").values()) == 1
        for need in (Counter({"WARFARE": 1}), Counter({"CYBERNETIC": 1})):
            target = next(
                t for t in pax_registry.technologies.values()
                if tech_module.prerequisites(t) == need
            )
            assert tech_module.missing_prerequisites(owner, pax_registry, "p1", target) == Counter()
        # Quantumcore plus one red technology meets a 2-red prerequisite.
        red_only = next(
            t
            for t in pax_registry.technologies.values()
            if tech_module.tech_color(t) == "WARFARE"
            and tech_module.prerequisites(t) == Counter({"WARFARE": 1})
        )
        two_red = next(
            t
            for t in pax_registry.technologies.values()
            if tech_module.prerequisites(t) == Counter({"WARFARE": 2})
        )
        owner.players["p1"].technologies = ["absol_techquantumcore", red_only.id]
        assert tech_module.missing_prerequisites(owner, pax_registry, "p1", two_red) == Counter()


# --- Scepter of Emelpar -----------------------------------------------------------------------


def _scepter_state(registry: StaticDataRegistry) -> GameState:
    state = _base_state(registry)
    state.players["p1"].relics = ["emelpar"]
    return state


@pax_ruling("C_relics/scepter-of-emelpar/1")
def test_scepter_works_for_secondary_objective_and_faction_spends(
    pax_registry: StaticDataRegistry,
) -> None:
    """It may be used whenever a token would be spent from the strategy pool: a strategy
    card secondary, a faction ability, and scoring an objective."""
    from src.core import objective_payment
    from src.core.hooks.factions import sol

    # Objective scoring (Lead from the Front, goal 5 on the PAX set; the strategic
    # token paid from reinforcements).
    state = _scepter_state(pax_registry)
    player = state.players["p1"]
    player.tactical_cc, player.fleet_cc, player.strategic_cc, player.cc_reinf = 2, 1, 1, 3
    with bound_registry(pax_registry):
        paid = objective_payment.pay_for_objective(
            state,
            pax_registry,
            HexGrid(),
            "p1",
            "lead",
            objective_payment.ObjectivePayment(
                tokens={"tactical": 2, "fleet": 1, "strategic": 2}, scepter=True
            ),
        )
    assert paid.players["p1"].exhausted_relics == ["emelpar"]

    # Faction ability (Sol Orbital Drop chooses the token source).
    state = _scepter_state(pax_registry)
    player = state.players["p1"]
    player.strategic_cc, player.cc_reinf = 1, 2
    position, planet = "000", _planets(state, "000")[0]
    with bound_registry(pax_registry):
        sol.orbital_drop(
            state,
            pax_registry,
            "p1",
            {"planet": f"{position}|{planet}", "token_source": "scepter"},
        )
    assert (player.strategic_cc, player.cc_reinf) == (1, 2)
    assert player.exhausted_relics == ["emelpar"]

    # Strategy card secondary (Trade): the secondary's token paid from reinforcements.
    from src.core import strategic_action, timing
    from src.core.game_state import WindowType

    state = _scepter_state(pax_registry)
    player = state.players["p1"]
    player.strategic_cc, player.cc_reinf = 1, 2
    with bound_registry(pax_registry):
        state = timing.open_window(
            state,
            WindowType.STRATEGY_SECONDARY,
            ["p1"],
            context={"initiative": 5, "cost": 1},
        )
        after = strategic_action.resolve_secondary(
            state, pax_registry, "p1", execute=True, payload={"scepter": True}
        )
    assert after.players["p1"].exhausted_relics == ["emelpar"]
    assert after.players["p1"].strategic_cc == 1
    assert after.players["p1"].cc_reinf == 2


@pax_ruling("C_relics/scepter-of-emelpar/2")
def test_scepter_without_reinforcement_tokens_means_spending_from_the_sheet(
    pax_registry: StaticDataRegistry,
) -> None:
    """If the player has no tokens in reinforcements, they must spend a command token
    from their command sheet instead."""
    state = _scepter_state(pax_registry)
    player = state.players["p1"]
    player.strategic_cc, player.cc_reinf = 2, 0
    with bound_registry(pax_registry):
        with pytest.raises(ValueError, match="command sheet"):
            command_tokens.spend_strategy_token(state, "p1", source="scepter")
        command_tokens.spend_strategy_token(state, "p1")
    assert player.strategic_cc == 1


@pax_ruling("C_relics/scepter-of-emelpar/3")
def test_scepter_token_counts_toward_a_spend_tokens_objective(
    pax_registry: StaticDataRegistry,
) -> None:
    """A token spent from reinforcements this way counts toward objectives that require
    spending command tokens."""
    from src.core import objective_payment

    state = _scepter_state(pax_registry)
    player = state.players["p1"]
    player.tactical_cc, player.fleet_cc, player.strategic_cc, player.cc_reinf = 2, 1, 1, 3
    with bound_registry(pax_registry):
        # Without the Scepter the strategic pool cannot pay - the objective is unpayable.
        with pytest.raises(ValueError):
            objective_payment.pay_for_objective(
                state,
                pax_registry,
                HexGrid(),
                "p1",
                "lead",
                objective_payment.ObjectivePayment(
                    tokens={"tactical": 2, "fleet": 1, "strategic": 2}
                ),
            )
        paid = objective_payment.pay_for_objective(
            state,
            pax_registry,
            HexGrid(),
            "p1",
            "lead",
            objective_payment.ObjectivePayment(
                tokens={"tactical": 2, "fleet": 1, "strategic": 2}, scepter=True
            ),
        )
    after = paid.players["p1"]
    assert after.exhausted_relics == ["emelpar"]
    assert (after.tactical_cc, after.strategic_cc) == (0, 0)  # the 5-token objective paid


@pax_ruling("C_relics/scepter-of-emelpar/5")
def test_scepter_action_spends_from_the_pool_so_magmus_triggers(
    pax_registry: StaticDataRegistry,
) -> None:
    """The ACTION spends a token from the strategy pool, so Magmus does trigger for it."""
    state = _scepter_state(pax_registry)
    player = state.players["p1"]
    player.faction = "muaat"
    player.leader_states = {"muaatcommander": "unlocked"}
    player.strategy_cards = [2]
    player.exhausted_strategy_cards = [2]
    player.strategic_cc, player.cc_reinf = 2, 2
    trade_before = player.trade_goods
    with bound_registry(pax_registry):
        after, _implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "emelpar", {"token_source": "pool"}
        )
        assert after.players["p1"].strategic_cc == 1  # spent from the pool
        assert "emelpar" not in after.players["p1"].relics  # purged by the ACTION
        offers = [o for o in after.pending_offers if "Magmus" in o.label]
        assert offers, "Magmus must trigger for the ACTION's pool spend"
        after = triggers.accept_offer(after, "p1", offers[0].id, {})
    assert after.players["p1"].trade_goods == trade_before + 1


@pax_ruling("C_relics/scepter-of-emelpar/6")
def test_scepter_action_token_may_be_paid_from_reinforcements(
    pax_registry: StaticDataRegistry,
) -> None:
    """The ACTION's strategy-pool token may be paid with a reinforcement token through
    the card's own exhaust ability (the token cost is paid before the card is purged).

    Fixed locally in the PAX Scepter hook (Attempt 2): the ACTION honours
    ``token_source="scepter"``, its blocker accepts the reinforcement route, and the
    effect inputs offer the source choice.
    """
    state = _scepter_state(pax_registry)
    player = state.players["p1"]
    player.strategy_cards = [4]
    player.exhausted_strategy_cards = [4]
    player.strategic_cc, player.cc_reinf = 1, 3
    with bound_registry(pax_registry):
        inputs_fn = rules_hooks.inputs_for("relics:emelpar")
        assert inputs_fn is not None
        inputs = inputs_fn(state, pax_registry, "p1")
        sources = [o["value"] for item in inputs if item["key"] == "token_source"
                   for o in item["options"]]
        assert "scepter" in sources  # the UI/bot are offered the reinforcement payment
        after, _implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "emelpar", {"token_source": "scepter"}
        )
    paid = after.players["p1"]
    assert paid.strategic_cc == 1  # pool untouched: paid from reinforcements
    assert paid.cc_reinf == 3
    assert "emelpar" not in paid.relics  # purged after paying
    assert paid.exhausted_strategy_cards == []  # the strategy card readied

    # Blocker leg: with NO pool token the ACTION is still playable through reinforcements.
    state = _scepter_state(pax_registry)
    player = state.players["p1"]
    player.strategy_cards = [4]
    player.exhausted_strategy_cards = [4]
    player.strategic_cc, player.cc_reinf = 0, 3
    with bound_registry(pax_registry):
        after, _implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "emelpar", {"token_source": "scepter"}
        )
    paid = after.players["p1"]
    assert paid.strategic_cc == 0
    assert paid.cc_reinf == 3
    assert "emelpar" not in paid.relics
    assert paid.exhausted_strategy_cards == []


# --- Shard of the Throne ----------------------------------------------------------------------


@pax_ruling("C_relics/shard-of-the-throne/1", "C_relics/shard-of-the-throne/2")
def test_shard_transfer_is_immediate_and_needs_a_legendary_or_home_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """The transfer is immediate, with no offers before it; a player who loses neither a
    legendary planet nor a home-system planet cannot lose the Shard."""
    from src.core import control

    state = _base_state(pax_registry)
    state.players["p1"].relics = ["shard"]
    home_planet = _planets(state, "000")[0]  # 000 is p1's home system
    # p2 gains a planet in a system "002" that p1 holds but is not p1's home: no loss.
    state.systems["002"] = SystemState(position="002", system_id="18")
    plain_planet = list(pax_registry.systems["18"].planets)[0]
    state.systems["002"].planet_owners[plain_planet] = "p1"
    with bound_registry(pax_registry):
        control.set_planet_control(state, "002", plain_planet, "p2", pax_registry)
        assert state.players["p1"].relics == ["shard"]
        assert state.players["p1"].victory_points == 0
        control.set_planet_control(state, "000", home_planet, "p2", pax_registry)
    # Already moved when the call returns - no window, no pending offer, VP settled.
    assert state.players["p1"].relics == []
    assert state.players["p2"].relics == ["shard"]
    assert state.players["p1"].victory_points == -1
    assert state.players["p2"].victory_points == 1
    assert not [o for o in state.pending_offers if "Shard" in o.label]


@pax_ruling("C_relics/shard-of-the-throne/3")
def test_neuraloop_purging_the_shard_costs_one_victory_point(
    pax_registry: StaticDataRegistry,
) -> None:
    """Neuraloop purging the Shard costs the player 1 victory point."""
    state = _base_state(pax_registry)
    state.players["p1"].relics = ["neuraloop", "shard"]
    state.players["p1"].victory_points = 1
    _reveal_objectives(state, pax_registry)
    with bound_registry(pax_registry):
        relics_events.neuraloop(
            state,
            "p1",
            {
                "objective": state.objectives.revealed[0],
                "params": {"relic": "relic:shard"},
            },
        )
    assert "shard" in state.decks.purged
    assert "shard" not in state.players["p1"].relics
    assert state.players["p1"].victory_points == 0


@pax_ruling("C_relics/shard-of-the-throne/4")
def test_only_one_shard_copy_moves_on_a_transfer(pax_registry: StaticDataRegistry) -> None:
    """With several copies only 1 Shard moves to the player who gained the planet; the
    loser keeps the other copies (one VP changes hands)."""
    state = _base_state(pax_registry)
    state.players["p2"].relics = ["shard", "shard"]
    with bound_registry(pax_registry):
        relics.transfer(state, "p2", "p1", "shard")
    assert state.players["p2"].relics == ["shard"]
    assert state.players["p1"].relics == ["shard"]
    assert state.players["p1"].victory_points == 1
    assert state.players["p2"].victory_points == -1


@pax_ruling("C_relics/shard-of-the-throne/5")
def test_siphon_moving_the_shard_swings_one_victory_point(
    pax_registry: StaticDataRegistry,
) -> None:
    """Siphon moves the card: the taker gains 1 victory point and the previous holder
    loses 1."""
    from src.core.hooks.factions import firmament as fm
    from tests.test_pax_action_cards import _fire_reveal, _plot_state, _tactical_state

    state = _plot_state(_tactical_state(1), fm.SIPHON)
    state.players["p2"].relics = ["shard"]
    state.players["p2"].victory_points = 1
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        state = _fire_reveal(state)
        offer = next(o for o in state.pending_offers if o.player_id == "p1")
        state = triggers.accept_offer(state, "p1", offer.id, {"relic": "shard"})
    assert "shard" in state.players["p1"].relics
    assert "shard" not in state.players["p2"].relics
    assert state.players["p1"].victory_points == 1
    assert state.players["p2"].victory_points == 0


@pax_ruling("C_relics/shard-of-the-throne/6")
def test_a_nano_forge_planet_counts_as_legendary_for_the_shard_transfer(
    pax_registry: StaticDataRegistry,
) -> None:
    """A planet with Nano-Forge attached counts as legendary for the transfer."""
    from src.core import control

    state = _base_state(pax_registry)
    state.systems["002"] = SystemState(position="002", system_id="18")
    planet = list(pax_registry.systems["18"].planets)[0]
    state.systems["002"].planet_owners[planet] = "p1"
    state.planet_attachments[planet] = ["nanoforge"]
    state.players["p1"].relics = ["shard"]
    with bound_registry(pax_registry):
        control.set_planet_control(state, "002", planet, "p2", pax_registry)
    assert state.players["p1"].relics == []
    assert state.players["p2"].relics == ["shard"]
    assert state.players["p2"].victory_points == 1


# --- Stellar Converter ------------------------------------------------------------------------


@pax_ruling("C_relics/stellar-converter/1")
def test_a_system_whose_only_planet_was_destroyed_has_no_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """A system that contains a planet destroyed by this relic, and no other planets, is
    considered to contain no planets."""
    from src.core.system_planets import planets_of_system

    state = _converter_setup(GameState(), pax_registry)
    planet = _converter_target(state)
    with bound_registry(pax_registry):
        after, _implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "stellarconverter", {"planet": planet}
        )
    assert planet in after.systems["002"].destroyed_planets
    assert planets_of_system(after, pax_registry, "002") == []


@pax_ruling("C_relics/stellar-converter/2")
def test_stellar_converter_cannot_target_a_planet_the_player_controls(
    pax_registry: StaticDataRegistry,
) -> None:
    """A player cannot target a planet they control (even in the firing unit's system).

    Both planets are real, otherwise-legal targets in the firing system (non-home, not
    Mecatol Rex, listed while p2 controls them); flipping one to p1 control - and nothing
    else - must remove exactly that planet from the target list.
    """
    from src.core.hooks import card_targets_economy as targets_module
    from src.core.legendary_planets import MECATOL_PLANETS

    state = _converter_setup(GameState(), pax_registry)
    homes = targets_module.home_planet_ids(state, pax_registry)
    system_id, eligible = next(
        (sid, [p for p in system.planets if p not in homes and p not in MECATOL_PLANETS])
        for sid, system in pax_registry.systems.items()
        if len([p for p in system.planets if p not in homes and p not in MECATOL_PLANETS]) >= 2
    )
    own_planet, other_planet = eligible[0], eligible[1]
    state.systems["002"] = SystemState(position="002", system_id=system_id)
    state.systems["002"].space_units["p1"] = {"dreadnought": 1}
    state.systems["002"].planet_owners = {own_planet: "p2", other_planet: "p2"}
    with bound_registry(pax_registry):
        listed = {
            planet for planet, _pos in relics_pax_b._converter_planets(  # noqa: SLF001
                state, pax_registry, "p1"
            )
        }
        assert {own_planet, other_planet} <= listed  # both legal while p2 controls them
        state.systems["002"].planet_owners[own_planet] = "p1"  # the only change
        listed = {
            planet for planet, _pos in relics_pax_b._converter_planets(  # noqa: SLF001
                state, pax_registry, "p1"
            )
        }
        assert own_planet not in listed
        assert other_planet in listed  # the other legal planet in the same system stays
        with pytest.raises(ValueError):
            relic_cards.play_relic(
                state, pax_registry, "p1", "stellarconverter", {"planet": own_planet}
            )
        after, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "stellarconverter", {"planet": other_planet}
        )
    assert implemented
    assert other_planet in after.systems["002"].destroyed_planets


@pax_ruling("C_relics/stellar-converter/3")
def test_stellar_converter_may_destroy_legendary_planets_without_a_shard_transfer(
    pax_registry: StaticDataRegistry,
) -> None:
    """Legendary planets are legal targets: a Nano-Forge planet holding a Shard's holder
    may be destroyed; destruction gives no control, so the Shard does not transfer."""
    state = _converter_setup(GameState(), pax_registry)
    planet = _converter_target(state)
    state.planet_attachments[planet] = ["nanoforge"]  # legendary via the attachment
    state.players["p2"].relics = ["shard"]
    state.players["p2"].victory_points = 1
    with bound_registry(pax_registry):
        after, implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "stellarconverter", {"planet": planet}
        )
    assert implemented
    assert planet in after.systems["002"].destroyed_planets
    assert after.players["p2"].relics == ["shard"]  # no transfer on destruction
    assert after.players["p1"].victory_points == 0
    assert after.players["p2"].victory_points == 1


@pax_ruling("C_relics/stellar-converter/4")
def test_stellar_converter_may_target_the_firing_units_own_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """The target may be in the same system as the bombarding unit ("contains or is
    adjacent to"), except a planet the player controls."""
    state = _converter_setup(GameState(), pax_registry)
    planet = _converter_target(state)  # p2's planet in the dreadnought's own system
    with bound_registry(pax_registry):
        targets = dict(
            relics_pax_b._converter_planets(state, pax_registry, "p1")  # noqa: SLF001
        )
        assert targets.get(planet) == "002"  # same system as the bombardment unit
        after, _implemented = relic_cards.play_relic(
            state, pax_registry, "p1", "stellarconverter", {"planet": planet}
        )
    assert planet in after.systems["002"].destroyed_planets


@pax_ruling("C_relics/stellar-converter/5")
def test_stellar_converter_supernova_bonus_also_applies_to_the_tyrant(
    pax_registry: StaticDataRegistry,
) -> None:
    """The supernova clause gives the owner's ships +1 move when leaving or passing a
    supernova; the Tyrant's Lament ignores supernovae anyway, and this bonus is not one
    of the sources it ignores (a relic is not an owner technology or faction ability)."""
    supernova = next(
        system_id
        for system_id, system in pax_registry.systems.items()
        if "SUPERNOVA" in system.anomalies
    )
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red")},
        systems={
            "000": SystemState(position="000", system_id=supernova),
            "001": SystemState(position="001", system_id=supernova),
        },
    )
    state.players["p1"].relics = ["stellarconverter", "absol_tyrantslament"]
    with bound_registry(pax_registry):
        rules_hooks.ensure_loaded()
        assert movement_paths.can_pass_supernova(state, "p1")
        assert unit_immunity.immune_to_anomaly(state, "p1", "tyrantslament")
        assert movement_paths.range_bonus(state, HexGrid(), ["000", "001"], "p1") == 1
        # For the Tyrant itself the +1 still applies (the relic source is not ignored).
        assert (
            movement_paths.range_bonus(
                state, HexGrid(), ["000", "001"], "p1", "tyrantslament"
            )
            == 1
        )
