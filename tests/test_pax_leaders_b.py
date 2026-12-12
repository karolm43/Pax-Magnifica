"""PAX leaders B: Creuss, Mentak, Muaat, Winnu, Sardakk N'orr, Argent (T-0118, R67 §67.8).

Each PAX card gets one :class:`PaxCardCase`: the same setup and act run once in an official game
and once in a PAX game. The cases drive the real registration path of the content set (the hook,
effect or window the game uses) and assert the state a player would see. Unlock predicates and
the two clause-level cases (Sai Seravus' flagship gate, Sh'val's hits) have their own tests.

The PAX texts come from ``assets/data/leaders/black_spectrum.json``; the rulings and fallbacks are
recorded in the ticket's ``## Decisions for review`` and R61 §61.9.
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import contextmanager
from typing import Any

import pytest

from src.core import (
    battle,
    board_graph,
    capacity,
    faction_components,
    galvanize,
    invasion,
    leaders,
    rules_hooks,
    space_cannon,
    state_grid,
    unit_states,
    variants,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hooks.factions import ghost as ghost_hooks
from src.core.invasion import BombardAssignment
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, run_pax_case
from tests.test_pax_ruling_coverage import pax_ruling

PAX = variants.BLACK_SPECTRUM
SYSTEM = "102"
OTHER = "103"
PRIMOR = "primor"  # legendary planet on system 65
JORD = "jord"  # cultural planet on system 01


# --- Helpers -----------------------------------------------------------------------------------


def _players(state: GameState, faction: str, other: str = "sol") -> None:
    state.players["p1"].faction = faction
    state.players["p2"].faction = other


def _system(state: GameState, position: str = SYSTEM, system_id: str = "115") -> SystemState:
    system = SystemState(position=position, system_id=system_id)
    state.systems[position] = system
    return system


def _fire(
    state: GameState,
    event: GameEvent,
    moment: Moment,
    *,
    subject: str,
    ctx: Mapping[str, Any],
) -> None:
    rules_hooks.ensure_loaded()
    from src.core import triggers

    triggers.fire(state, event, moment, subject=subject, ctx=dict(ctx))


def _offer(state: GameState, prefix: str) -> Any:
    return next((o for o in state.pending_offers if o.label.startswith(prefix)), None)


def _accept(state: GameState, prefix: str, params: Mapping[str, Any] | None = None) -> None:
    offer = _offer(state, prefix)
    assert offer is not None, [o.label for o in state.pending_offers]
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None
    hook.fn(state, offer.owner_id or offer.player_id, {**offer.ctx, "params": dict(params or {})})
    state.pending_offers = [o for o in state.pending_offers if o.id != offer.id]


def _accept_if(state: GameState, prefix: str, params: Mapping[str, Any] | None = None) -> bool:
    if _offer(state, prefix) is None:
        return False
    _accept(state, prefix, params)
    return True


def _pax(game: PaxGame) -> bool:
    return game.registry.content_set == variants.PAX


@contextmanager
def _with_map(game: PaxGame) -> Any:
    """Bind the case's own map (another test may leave a stale provider in a full run)."""
    previous = board_graph._PROVIDER  # noqa: SLF001 - the kit owns no grid binding
    board_graph.bind_grid_provider(
        lambda: state_grid.grid_from_state(game.state, game.registry)
    )
    try:
        yield
    finally:
        board_graph.bind_grid_provider(previous)


def _effect(state: GameState, component: str) -> Any:
    effect = rules_hooks.effect_for(f"leaders:{component}")
    assert effect is not None, component
    return effect


# --- ghostagent: per-type include/exclude -------------------------------------------------------


def _ghost_agent_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "ghost", "sol")
    state.players["p1"].leader_states = {"ghostagent": leaders.UNLOCKED}
    state.active_player_id = "p1"
    state.active_system = SYSTEM
    state.tactical_step = TacticalStep.MOVEMENT
    system = _system(state, SYSTEM, "102")  # Andeara: ALPHA wormhole
    system.space_units = {"p1": {"cruiser": 1}}


def _ghost_agent_act(game: PaxGame) -> None:
    with _with_map(game):
        _fire(
            game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": SYSTEM},
        )
        if _pax(game):
            _accept(game.state, "Emissary Taivra", {"type:ALPHA": "exclude"})
        else:
            _accept(game.state, "Emissary Taivra")


def _ghost_agent_case() -> PaxCardCase:
    def wormholes(run: PaxRun) -> tuple[str, ...]:
        rules_hooks.bind_registry(run.game.registry)
        return tuple(sorted(board_graph.wormhole_list(run.after, run.registry, SYSTEM)))

    def expect_official(run: PaxRun) -> None:
        assert "ALPHA" in wormholes(run)

    def expect_pax(run: PaxRun) -> None:
        assert "ALPHA" not in wormholes(run)  # "as if it did not contain it"

    return PaxCardCase(
        component_key="leaders:ghostagent",
        setup=_ghost_agent_setup,
        act=_ghost_agent_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=wormholes,
        mechanisms=("windows-offers",),
        visible=False,
    )


# --- ghostcommander: a fighter per non-fighter ship through a wormhole --------------------------


def _ghost_commander_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "ghost", "sol")
    state.players["p1"].leader_states = {"ghostcommander": leaders.UNLOCKED}
    state.active_player_id = "p1"
    state.active_system = "501"
    state.tactical_step = TacticalStep.MOVEMENT
    start = _system(state, "101", "39")  # Alpha Wormhole
    start.space_units = {}
    target = _system(state, "501", "39")  # Alpha Wormhole, far away in the position table
    target.space_units = {"p1": {"carrier": 1}}


def _ghost_commander_act(game: PaxGame) -> None:
    with _with_map(game):
        _fire(
            game.state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": "501", "route": ["101", "501"],
                 "ships": {"destroyer": 1}, "mover": "p1"},
        )
        _accept_if(game.state, "Sai Seravus", {"fighters": 1})


def _ghost_commander_case() -> PaxCardCase:
    def fighters(run: PaxRun) -> int:
        return int(
            run.after.systems["501"].space_units.get("p1", {}).get("fighter", 0)
        )

    def expect_official(run: PaxRun) -> None:
        assert fighters(run) == 0  # a destroyer has no capacity value

    def expect_pax(run: PaxRun) -> None:
        assert fighters(run) == 1  # non-fighter ship through a wormhole

    return PaxCardCase(
        component_key="leaders:ghostcommander",
        setup=_ghost_commander_setup,
        act=_ghost_commander_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=fighters,
        mechanisms=("windows-offers",),
        visible=False,
    )


def test_sai_seravus_pax_blocks_passage_past_the_flagship() -> None:
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("ghost", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"ghostcommander": leaders.UNLOCKED}
    system = _system(state, SYSTEM, "115")
    system.space_units = {"p1": {"flagship": 1}}
    from src.core.movement_paths import passage_blocked

    assert passage_blocked(state, SYSTEM, "p2") is True
    assert passage_blocked(state, SYSTEM, "p1") is False
    # The owner allowed this mover for the action.
    from src.core import active_effects
    from src.core.game_events import Duration

    active_effects.add_effect(
        state, ghost_hooks.PAX_ALLOW, Duration.TACTICAL_ACTION, owner="p1",
        data={"mover": "p2"},
    )
    assert passage_blocked(state, SYSTEM, "p2") is False


def _bind_state_grid(state: GameState, registry: StaticDataRegistry) -> Any:
    previous = board_graph._PROVIDER  # noqa: SLF001 - the tests own the map binding
    board_graph.bind_grid_provider(lambda: state_grid.grid_from_state(state, registry))
    return previous


def test_sai_consent_needs_a_mover_that_can_pass() -> None:
    """No Offer unless the mover can pass foreign ships through a reachable flagship system."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p2",
        players=_two_players("ghost", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"ghostcommander": leaders.UNLOCKED}
    system = _system(state, SYSTEM, "115")
    system.space_units = {"p1": {"flagship": 1}}
    _system(state, "101", "01")
    _system(state, "103", "19")
    state.systems["101"].space_units = {"p2": {"cruiser": 1}}
    previous = _bind_state_grid(state, registry)
    try:
        _fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "position": "103"},
        )
        assert not any(o.label.startswith("Sai Seravus") for o in state.pending_offers)
        state.players["p2"].technologies = ["lwd"]  # Light/Wave Deflector
        _fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "position": "103"},
        )
        assert any(o.label.startswith("Sai Seravus") for o in state.pending_offers)
    finally:
        board_graph.bind_grid_provider(previous)


def test_taivra_missing_answer_leaves_the_type_untouched() -> None:
    """A missing answer is not an error: that type keeps its old treatment."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("ghost", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"ghostagent": leaders.UNLOCKED}
    state.active_player_id = "p1"
    state.active_system = SYSTEM
    state.tactical_step = TacticalStep.MOVEMENT
    _system(state, SYSTEM, "102")  # Andeara: ALPHA
    _system(state, "103", "82b")  # Mallice: ALPHA/BETA/GAMMA
    ghost_hooks.emissary_taivra_pax(
        state, "p1", {"position": SYSTEM, "params": {"type:ALPHA": "exclude"}}
    )
    assert "ALPHA" not in board_graph.wormhole_list(state, registry, SYSTEM)
    assert "GAMMA" in board_graph.wormhole_list(state, registry, "103")


def test_trrakan_remote_needs_a_grid() -> None:
    """Without a map nothing is "adjacent": the remote shooter list stays empty."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("argent", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"argentcommander": leaders.UNLOCKED}
    active = _system(state, SYSTEM, "115")
    active.space_units = {"p1": {"cruiser": 1}}
    other = _system(state, OTHER, "01")
    other.command_tokens = ["p1"]
    other.planet_owners = {JORD: "p1"}
    other.planet_units = {JORD: {"p1": {"pds": 1}}}
    state.active_system = SYSTEM
    state.tactical_step = TacticalStep.SPACE_CANNON
    grid = state_grid.grid_from_state(state, registry)
    shooters = space_cannon.offense_shooters(state, grid, registry, "p1")
    shooter = next(s for s in shooters if s.position == OTHER)
    assert space_cannon.fires_remotely(state, "p1", SYSTEM, OTHER, shooter, None) is False
    assert space_cannon.fires_remotely(state, "p1", SYSTEM, OTHER, shooter, grid) is True


# --- mentakagent: both draw, then one explores --------------------------------------------------


def _mentak_agent_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "mentak", "sol")
    state.players["p1"].leader_states = {"mentakagent": leaders.UNLOCKED}
    system = _system(state, SYSTEM, "115")
    system.planet_owners = {PRIMOR: "p1"}
    system.planet_units = {PRIMOR: {"p1": {"infantry": 1}}}


def _mentak_agent_act(game: PaxGame) -> None:
    _fire(
        game.state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "ability": "pillage", "target": "p2"},
    )
    _accept(game.state, "Suffi An", {"explorer": f"p1|{SYSTEM}|{PRIMOR}"})


def _mentak_agent_case() -> PaxCardCase:
    def exploring(run: PaxRun) -> bool:
        return run.after.exploration is not None

    def expect_official(run: PaxRun) -> None:
        assert exploring(run) is False

    def expect_pax(run: PaxRun) -> None:
        assert exploring(run) is True

    return PaxCardCase(
        component_key="leaders:mentakagent",
        setup=_mentak_agent_setup,
        act=_mentak_agent_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=exploring,
        mechanisms=("windows-offers",),
        visible=False,
    )


# --- mentakcommander: a note AND an action card -------------------------------------------------


def _mentak_commander_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "mentak", "sol")
    state.players["p1"].leader_states = {"mentakcommander": leaders.UNLOCKED}
    state.players["p2"].private.promissory_notes = ["ceasefire"]
    state.players["p2"].private.action_cards = ["direct_hit", "skilled_retreat"]


def _mentak_commander_act(game: PaxGame) -> None:
    _fire(
        game.state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
        ctx={"kind": "space", "winner": "p1", "attacker": "p1", "defender": "p2",
             "position": SYSTEM},
    )
    _accept(game.state, "S'ula Mentarion")
    _accept_if(game.state, "S'ula Mentarion",
               {"note": "ceasefire", "card": "direct_hit"})


def _mentak_commander_case() -> PaxCardCase:
    def spoils(run: PaxRun) -> tuple[int, bool]:
        player = run.after.players["p1"]
        return (
            len(player.private.action_cards),
            "ceasefire" in player.private.promissory_notes,
        )

    def expect_official(run: PaxRun) -> None:
        assert spoils(run) == (0, True)  # note only

    def expect_pax(run: PaxRun) -> None:
        assert spoils(run) == (1, True)  # note and 1 action card

    return PaxCardCase(
        component_key="leaders:mentakcommander",
        setup=_mentak_commander_setup,
        act=_mentak_commander_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=spoils,
        mechanisms=("windows-offers",),
        visible=False,
    )


# --- mentakhero: the opponent cannot move ships during the combat --------------------------------


def _mentak_hero_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "mentak", "sol")
    state.players["p1"].leader_states = {"mentakhero": leaders.UNLOCKED}
    system = _system(state, SYSTEM, "115")
    system.space_units = {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}}
    other = _system(state, OTHER, "01")
    other.space_units = {}
    state.active_system = SYSTEM
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.active_combat = ActiveCombat(
        kind="space", position=SYSTEM, attacker="p1", defender="p2"
    )


def _mentak_hero_act(game: PaxGame) -> None:
    _fire(
        game.state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    _accept_if(game.state, "Ipswitch")
    combat = game.state.active_combat
    assert combat is not None
    combat.destroyed_all.append({"player": "p2", "base_type": "cruiser"})
    _fire(
        game.state, GameEvent.COMBAT_ROUND, Moment.END, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "round": 1, "phase": "combat"},
    )
    _accept_if(game.state, "Sleeper Cell: place ships")


def _mentak_hero_case() -> PaxCardCase:
    def retreats(run: PaxRun) -> int:
        from src.core import retreat

        rules_hooks.bind_registry(run.game.registry)
        grid = state_grid.grid_from_state(run.after, run.registry)
        return len(retreat.ships_move_destinations(run.after, grid, SYSTEM, "p2"))

    def expect_official(run: PaxRun) -> None:
        assert retreats(run) >= 1  # p2 may still use ship-moving abilities

    def expect_pax(run: PaxRun) -> None:
        assert retreats(run) == 0  # "your opponent cannot resolve abilities that move ships"

    return PaxCardCase(
        component_key="leaders:mentakhero",
        setup=_mentak_hero_setup,
        act=_mentak_hero_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=retreats,
        mechanisms=("windows-offers",),
        visible=False,
    )


# --- muaatcommander: war-sun capacity -----------------------------------------------------------


def _muaat_commander_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "muaat", "sol")
    state.players["p1"].leader_states = {"muaatcommander": leaders.UNLOCKED}
    first = _system(state, SYSTEM, "115")
    first.space_units = {"p1": {"warsun": 1}}
    second = _system(state, OTHER, "01")
    second.space_units = {"p1": {"warsun": 1, "flagship": 1}}
    nova = _system(state, "104", "81")  # Muaat Nova Seed supernova tile
    nova.space_units = {"p1": {"destroyer": 1}}


def _muaat_commander_act(game: PaxGame) -> None:
    _fire(
        game.state, GameEvent.STRATEGY_TOKEN_SPENT, Moment.AFTER, subject="p1",
        ctx={"player": "p1"},
    )
    _accept_if(game.state, "Magmus")


def _muaat_commander_case() -> PaxCardCase:
    def general(run: PaxRun) -> int:
        rules_hooks.bind_registry(run.game.registry)
        return capacity.capacity_report(
            run.after, run.registry, SYSTEM, "p1"
        ).general

    def expect_official(run: PaxRun) -> None:
        assert general(run) == 6  # war sun data capacity, no bonus

    def expect_pax(run: PaxRun) -> None:
        # 2 war suns + 1 flagship + 1 supernova with units = +4 per war sun.
        assert general(run) == 10

    return PaxCardCase(
        component_key="leaders:muaatcommander",
        setup=_muaat_commander_setup,
        act=_muaat_commander_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=general,
        mechanisms=("windows-offers",),
        visible=False,
    )


# --- winnucommander: the flagship against the Custodians holder ---------------------------------


def _winnu_commander_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "winnu", "sol")
    state.players["p1"].leader_states = {"winnucommander": leaders.UNLOCKED}
    state.players["p1"].home_position = "101"
    system = _system(state, SYSTEM, "01")  # Jord: not legendary
    system.space_units = {"p1": {"flagship": 1}}
    state.active_combat = ActiveCombat(
        kind="space", position=SYSTEM, attacker="p1", defender="p2"
    )
    state.objectives.scored = {"custodians": ["p2"]}


def _winnu_commander_act(game: PaxGame) -> None:
    _fire(
        game.state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )


def _winnu_commander_case() -> PaxCardCase:
    def modifier(run: PaxRun) -> int:
        rules_hooks.bind_registry(run.game.registry)
        return rules_hooks.modify(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER, run.after, "p1", 0,
            {"kind": "space", "base_type": "flagship", "position": SYSTEM,
             "defender": "p2"},
        )

    def expect_official(run: PaxRun) -> None:
        assert modifier(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert modifier(run) == 2

    return PaxCardCase(
        component_key="leaders:winnucommander",
        setup=_winnu_commander_setup,
        act=_winnu_commander_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=modifier,
        mechanisms=("combat-preview",),
        visible=False,
    )


# --- winnuhero: after a secondary, perform that primary -----------------------------------------


def _winnu_hero_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "winnu", "sol")
    state.players["p1"].leader_states = {"winnuhero": leaders.UNLOCKED}
    state.players["p1"].strategy_cards = [1]
    state.players["p1"].tactical_cc = 0
    state.players["p1"].fleet_cc = 0
    state.players["p1"].strategic_cc = 0


def _winnu_hero_act(game: PaxGame) -> None:
    _fire(
        game.state, GameEvent.STRATEGIC_ACTION, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "ability": "secondary", "initiative": 1},
    )
    _accept_if(game.state, "Mathis Mathinus")


def _winnu_hero_case() -> PaxCardCase:
    def performing(run: PaxRun) -> bool:
        # Leadership's primary has steps: opening them is the effect ("perform the primary").
        return run.after.pending_strategy is not None

    def expect_official(run: PaxRun) -> None:
        assert performing(run) is False

    def expect_pax(run: PaxRun) -> None:
        assert performing(run) is True

    return PaxCardCase(
        component_key="leaders:winnuhero",
        setup=_winnu_hero_setup,
        act=_winnu_hero_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=performing,
        mechanisms=("windows-offers", "playability"),
        visible=False,
    )


# --- sardakkagent: 2 infantry or remove the command token ---------------------------------------


def _sardakk_agent_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "sardakk", "sol")
    state.players["p1"].leader_states = {"sardakkagent": leaders.UNLOCKED}
    state.active_player_id = "p1"
    system = _system(state, SYSTEM, "115")
    system.command_tokens = ["p1"]
    system.planet_owners = {PRIMOR: "p1"}
    system.planet_units = {PRIMOR: {"p1": {"infantry": 1}}}
    system.space_units = {"p1": {"infantry": 2}}
    state.players["p1"].fleet_cc = 2


def _sardakk_agent_act(game: PaxGame) -> None:
    _fire(
        game.state, GameEvent.TACTICAL_ACTION, Moment.END, subject="p1",
        ctx={"player": "p1", "position": SYSTEM},
    )
    _accept(game.state, "T'ro")
    if _pax(game):
        _accept(game.state, "T'ro", {"choice": "remove",
                                      "remove": ["space|0", "space|1"]})
    else:
        _accept(game.state, "T'ro", {"planet": PRIMOR})


def _sardakk_agent_case() -> PaxCardCase:
    def token_and_infantry(run: PaxRun) -> tuple[bool, int]:
        system = run.after.systems[SYSTEM]
        return (
            "p1" in system.command_tokens,
            int(system.planet_units[PRIMOR]["p1"]["infantry"]),
        )

    def expect_official(run: PaxRun) -> None:
        assert token_and_infantry(run) == (True, 3)  # 2 placed on top of the 1 already there

    def expect_pax(run: PaxRun) -> None:
        assert token_and_infantry(run) == (False, 1)

    return PaxCardCase(
        component_key="leaders:sardakkagent",
        setup=_sardakk_agent_setup,
        act=_sardakk_agent_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=token_and_infantry,
        mechanisms=("windows-offers",),
        visible=False,
    )


# --- sardakkhero: ships return at once + hits ---------------------------------------------------


def _sardakk_hero_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "sardakk", "sol")
    state.players["p1"].leader_states = {"sardakkhero": leaders.UNLOCKED}
    state.active_player_id = "p1"
    state.active_system = SYSTEM
    state.tactical_step = TacticalStep.MOVEMENT
    state.tactical_moved = True
    system = _system(state, SYSTEM, "115")
    system.space_units = {"p1": {"carrier": 1, "infantry": 2}}
    system.planet_owners = {"industrex": "p2"}
    system.planet_units = {"industrex": {"p2": {"infantry": 2}}}


def _sardakk_hero_act(game: PaxGame) -> None:
    state, _implemented = faction_components.play(
        game.state, game.registry, "p1", "leader", "sardakkhero", {},
    )
    game.state = state


def _sardakk_hero_case() -> PaxCardCase:
    def carrier(run: PaxRun) -> int:
        return int(run.after.systems[SYSTEM].space_units.get("p1", {}).get("carrier", 0))

    def expect_official(run: PaxRun) -> None:
        assert carrier(run) == 1  # official returns ships only after ground forces land

    def expect_pax(run: PaxRun) -> None:
        assert carrier(run) == 0  # returned immediately

    return PaxCardCase(
        component_key="leaders:sardakkhero",
        setup=_sardakk_hero_setup,
        act=_sardakk_hero_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=carrier,
        mechanisms=("playability",),
        visible=False,
    )


@pax_ruling("C_leaders/sh-val-harbinger/4")
@pax_ruling("C_leaders/sh-val-harbinger/7")
def test_shval_pax_hits_are_assigned_immediately() -> None:
    """The hits are produced at once: the defender's mandatory assignment, no "No hits".

    One planet controller with ground forces is the defender outright - no choice (T-0356).
    """
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("sardakk", "sol"), systems={}, rng_seed=1,
    )
    _sardakk_hero_setup(state, registry)
    form = faction_components.form(state, registry, "p1", "leader", "sardakkhero")
    assert form["inputs"] == []  # sole controller (p2) -> no defender/planet choice
    state, _ = faction_components.play(
        state, registry, "p1", "leader", "sardakkhero", {}
    )
    offer = next(o for o in state.pending_offers if o.label.startswith("Sh'val"))
    assert offer.mandatory
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None
    assert hook.inputs is not None
    inputs = hook.inputs(state, registry, "p2", offer.ctx)
    assert inputs and not any("No hits" in str(row.get("label")) for row in inputs)
    destroy = next(row for row in inputs if row["key"] == "destroy:industrex:infantry")
    assert destroy["max"] >= 1
    hook.fn(state, "p2", {**offer.ctx, "params": {"destroy:industrex:infantry": 1}})
    assert state.systems[SYSTEM].planet_units["industrex"]["p2"]["infantry"] == 1
    assert state.active_combat is None  # resolved without waiting for a ground combat


@pax_ruling("C_leaders/sh-val-harbinger/6")
def test_shval_pax_hits_split_between_the_defenders_planets() -> None:
    """The defender assigns the produced hits among their ground forces on several planets."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("sardakk", "sol"), systems={}, rng_seed=1,
    )
    _sardakk_hero_setup(state, registry)
    system = state.systems[SYSTEM]
    system.space_units = {"p1": {"carrier": 1, "cruiser": 1}}  # two hits
    system.planet_owners[JORD] = "p2"
    system.planet_units[JORD] = {"p2": {"infantry": 2}}
    form = faction_components.form(state, registry, "p1", "leader", "sardakkhero")
    assert form["inputs"] == []  # both planets have the same sole controller -> no choice
    state, _ = faction_components.play(
        state, registry, "p1", "leader", "sardakkhero", {}
    )
    offer = next(o for o in state.pending_offers if o.label.startswith("Sh'val"))
    assert offer.player_id == "p2"  # the defender chooses where the hits go
    assert offer.mandatory
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    inputs = hook.inputs(state, registry, "p2", offer.ctx)
    keys = {row["key"] for row in inputs}
    assert {"destroy:industrex:infantry", "destroy:jord:infantry"} <= keys
    hook.fn(state, "p2", {**offer.ctx, "params": {
        "destroy:industrex:infantry": 1, "destroy:jord:infantry": 1,
    }})
    assert state.systems[SYSTEM].planet_units["industrex"]["p2"]["infantry"] == 1
    assert state.systems[SYSTEM].planet_units[JORD]["p2"]["infantry"] == 1
    assert state.active_combat is None


@pax_ruling("C_leaders/sh-val-harbinger/4")
def test_shval_pax_sustain_damage_with_double_cancel_is_legal() -> None:
    """Non-Euclidean Shielding: one Sustain Damage may cancel 1 of 2 hits (plan_losses tolerance),
    not only the full 2 - the central assignment rule decides (C_leaders/sh-val-harbinger/4)."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("sardakk", "sol"), systems={}, rng_seed=1,
    )
    _sardakk_hero_setup(state, registry)
    state.players["p2"].technologies = ["nes"]  # Non-Euclidean Shielding
    state.systems[SYSTEM].planet_units = {"industrex": {"p2": {"mech": 1}}}
    state, _ = faction_components.play(
        state, registry, "p1", "leader", "sardakkhero", {}
    )
    offer = next(o for o in state.pending_offers if o.label.startswith("Sh'val"))
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    inputs = hook.inputs(state, registry, "p2", offer.ctx)
    sustain = next(row for row in inputs if row["key"] == "sustain:industrex:mech")
    assert sustain["max"] == 1
    hook.fn(state, "p2", {**offer.ctx, "params": {"sustain:industrex:mech": 1}})
    mech = unit_states.read(state.systems[SYSTEM], "industrex", "p2", "mech")
    assert mech.all_damaged == 1 and mech.total == 1  # damaged, not destroyed


@pax_ruling("C_leaders/sh-val-harbinger/6")
def test_shval_pax_skips_structures_when_choosing_defenders() -> None:
    """Only ground forces that can take hits qualify: a PDS alone is not a defender and opens no
    mandatory assignment with an empty option list (C_leaders/sh-val-harbinger/6)."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("sardakk", "sol"), systems={}, rng_seed=1,
    )
    _sardakk_hero_setup(state, registry)
    state.systems[SYSTEM].planet_units = {"industrex": {"p2": {"pds": 1}}}
    form = faction_components.form(state, registry, "p1", "leader", "sardakkhero")
    assert form["inputs"] == []  # no defender with a ground force that can take hits
    state, _ = faction_components.play(
        state, registry, "p1", "leader", "sardakkhero", {}
    )
    assert state.pending_offers == []


@pax_ruling("C_leaders/sh-val-harbinger/7")
def test_shval_pax_non_controller_forces_are_not_the_defenders() -> None:
    """Ground forces of a player on a planet they do not control are not "the defender's":
    p3's infantry on p2's planet never takes the hits and is never offered (T-0356)."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("sardakk", "sol"), systems={}, rng_seed=1,
    )
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="yin")
    _sardakk_hero_setup(state, registry)
    system = state.systems[SYSTEM]
    system.planet_units["industrex"] = {
        "p2": {"infantry": 2},  # controller's own forces
        "p3": {"infantry": 2},  # non-controller's forces on the same planet
    }
    form = faction_components.form(state, registry, "p1", "leader", "sardakkhero")
    assert form["inputs"] == []  # sole controller is p2 -> no choice offers p3
    state, _ = faction_components.play(
        state, registry, "p1", "leader", "sardakkhero", {}
    )
    offer = next(o for o in state.pending_offers if o.label.startswith("Sh'val"))
    assert offer.player_id == "p2"  # only the planet's controller assigns the hits
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    inputs = hook.inputs(state, registry, "p2", offer.ctx)
    bank = {(row.get("hits") or {}).get("unit") for row in inputs}
    assert bank == {"industrex:infantry"}  # p2's bank only, never p3's forces
    hook.fn(state, "p2", {**offer.ctx, "params": {"destroy:industrex:infantry": 1}})
    units = state.systems[SYSTEM].planet_units["industrex"]
    assert units["p2"]["infantry"] == 1  # controller's force took the hit
    assert units["p3"]["infantry"] == 2  # non-controller untouched


@pax_ruling("C_leaders/sh-val-harbinger/7")
def test_shval_pax_two_controllers_pick_a_planet() -> None:
    """Two different controllers in the active system: the N'orr player picks the PLANET
    (never a player list) and that planet's controller is the only defender (T-0356)."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("sardakk", "sol"), systems={}, rng_seed=1,
    )
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="yin")
    _sardakk_hero_setup(state, registry)
    system = state.systems[SYSTEM]
    system.space_units = {"p1": {"carrier": 1, "cruiser": 1}}  # two hits
    system.planet_owners[JORD] = "p3"
    system.planet_units[JORD] = {"p3": {"infantry": 2}}
    form = faction_components.form(state, registry, "p1", "leader", "sardakkhero")
    assert len(form["inputs"]) == 1
    planet_input = form["inputs"][0]
    assert planet_input["key"] == "planet"  # a planet pick, not a defender/player choice
    assert planet_input["kind"] == "choice"
    values = {option["value"] for option in planet_input["options"]}
    assert values == {"industrex", JORD}  # planets only - no player id is offered
    refs = {
        option["value"]: (option.get("meta") or {}).get("ref")
        for option in planet_input["options"]
    }
    assert refs == {
        "industrex": {"kind": "planet", "id": "industrex"},
        JORD: {"kind": "planet", "id": JORD},
    }  # map-pickable planet targets
    # Picking p3's planet makes p3 the defender - and only p3.
    state, _ = faction_components.play(
        state, registry, "p1", "leader", "sardakkhero", {"planet": JORD}
    )
    offer = next(o for o in state.pending_offers if o.label.startswith("Sh'val"))
    assert offer.player_id == "p3"
    assert offer.mandatory
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    inputs = hook.inputs(state, registry, "p3", offer.ctx)
    assert {row["key"] for row in inputs} == {"destroy:jord:infantry"}
    hook.fn(state, "p3", {**offer.ctx, "params": {"destroy:jord:infantry": 2}})
    after = state.systems[SYSTEM].planet_units
    assert after[JORD].get("p3", {}).get("infantry", 0) == 0  # picked controller's forces destroyed
    assert after["industrex"]["p2"]["infantry"] == 2  # other controller untouched


# --- argentcommander: remote SPACE CANNON -------------------------------------------------------


def _argent_commander_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "argent", "sol")
    state.players["p1"].leader_states = {"argentcommander": leaders.UNLOCKED}
    active = _system(state, SYSTEM, "115")
    active.space_units = {"p1": {"cruiser": 1}}
    other = _system(state, OTHER, "01")
    other.command_tokens = ["p1"]
    other.planet_owners = {JORD: "p1"}
    other.planet_units = {JORD: {"p1": {"pds": 1}}}
    state.active_system = SYSTEM
    state.tactical_step = TacticalStep.SPACE_CANNON


def _argent_commander_act(game: PaxGame) -> None:
    """Fire the remote shooters that the PAX commander adds (no shooters in an official game)."""
    registry = game.registry
    rules_hooks.bind_registry(registry)
    grid = state_grid.grid_from_state(game.state, registry)
    shooters = [
        s for s in space_cannon.offense_shooters(game.state, grid, registry, "p1")
        if s.remote
    ]
    if shooters:
        game.state, _rolls, _hits = space_cannon.roll_cannon(game.state, shooters, "p2")


def _argent_commander_case() -> PaxCardCase:
    def remote(run: PaxRun) -> tuple[int, int]:
        registry = run.game.registry
        rules_hooks.bind_registry(registry)
        grid = state_grid.grid_from_state(run.after, registry)
        shooters = space_cannon.offense_shooters(run.after, grid, registry, "p1")
        return (
            run.after.rng_counter,
            sum(1 for shooter in shooters if shooter.remote),
        )

    def expect_official(run: PaxRun) -> None:
        assert remote(run) == (0, 0)  # a PDS without DEEP SPACE CANNON cannot fire from next door

    def expect_pax(run: PaxRun) -> None:
        counter, remote_shots = remote(run)
        assert remote_shots == 1
        assert counter > 0  # the remote shot actually rolled dice

    return PaxCardCase(
        component_key="leaders:argentcommander",
        setup=_argent_commander_setup,
        act=_argent_commander_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=remote,
        mechanisms=("combat-preview",),
        visible=False,
    )


# --- argentcommander: remote AFB and BOMBARDMENT (T-0235) --------------------------------------


INDUSTREX = "industrex"  # planet of system 115 (``SYSTEM``)
FAR = "201"  # a system next to 101 but NOT to 102


def _trrakan_registry() -> StaticDataRegistry:
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    return registry


def _trrakan_leader(state: GameState, *, unlocked: bool) -> None:
    state.players["p1"].leader_states = {
        "argentcommander": leaders.UNLOCKED if unlocked else leaders.LOCKED
    }


def _trrakan_afb_state(
    *, unlocked: bool = True, token: bool = True, remote: str = OTHER
) -> tuple[GameState, StaticDataRegistry]:
    """p1 (Argent) fights for system 102 with a cruiser; destroyers wait in ``remote``."""
    registry = _trrakan_registry()
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("argent", "sol"), systems={}, rng_seed=1,
    )
    _trrakan_leader(state, unlocked=unlocked)
    center = _system(state, SYSTEM, "115")
    center.space_units = {"p1": {"cruiser": 1}, "p2": {"fighter": 4}}
    other = _system(state, remote, "20")
    if token:
        other.command_tokens = ["p1"]
    other.space_units = {"p1": {"destroyer": 2}}
    state.active_system = SYSTEM
    state.tactical_step = TacticalStep.SPACE_COMBAT
    return state, registry


def _trrakan_bombard_state(
    *, unlocked: bool = True, token: bool = True, remote: str = OTHER
) -> tuple[GameState, StaticDataRegistry]:
    """p1 invades industrex with infantry; a dreadnought waits in ``remote``."""
    registry = _trrakan_registry()
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("argent", "sol"), systems={}, rng_seed=1,
    )
    _trrakan_leader(state, unlocked=unlocked)
    center = _system(state, SYSTEM, "115")
    center.space_units = {"p1": {"infantry": 2}}
    center.planet_units = {INDUSTREX: {"p2": {"infantry": 1}}}
    center.planet_owners = {INDUSTREX: "p2"}
    other = _system(state, remote, "20")
    if token:
        other.command_tokens = ["p1"]
    other.space_units = {"p1": {"dreadnought": 1}}
    state.active_system = SYSTEM
    state.tactical_step = TacticalStep.INVASION
    return state, registry


def _finish_afb(
    state: GameState, grid: Any, registry: StaticDataRegistry
) -> GameState:
    """Resolve AFB and let the fighter owner assign the hits (only fighters can be hit)."""
    out = battle.resolve_afb(state, grid, registry)
    while (
        out.active_combat is not None
        and out.active_combat.step is CombatStep.ASSIGN
        and out.pending_window is not None
    ):
        pid = out.pending_window.current_responder
        assert pid is not None
        need = battle.required_hits(out, grid, registry, pid)
        out = battle.assign_combat_hits(
            out, grid, registry, pid, sustain={}, destroy={"fighter": need},
            destroy_damaged={},
        )
    return out


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_afb_destroys_fighters_in_the_active_system() -> None:
    """Only a remote destroyer has AFB: the step opens and its hits kill fighters at 102."""
    state, registry = _trrakan_afb_state()
    grid = state_grid.grid_from_state(state, registry)
    started = battle.start_combat(state, grid, registry)
    assert started.active_combat is not None
    assert started.active_combat.step is CombatStep.AFB  # the local cruiser has no AFB
    for seed in range(1, 200):
        candidate = started.clone()
        candidate.rng_seed = seed
        out = _finish_afb(candidate, grid, registry)
        assert out.active_combat is not None
        remote = [
            entry for entry in out.active_combat.afb.get("p1", [])
            if entry.get("remote") == OTHER
        ]
        if not remote or not remote[0]["hits"]:
            continue
        assert out.systems[SYSTEM].space_units["p2"].get("fighter", 0) < 4
        # Every p1 roll comes from the remote system: nothing at 102 has AFB.
        assert all(entry.get("remote") == OTHER for entry in out.active_combat.afb["p1"])
        # The Activity note is about the effect (the active system); the source system is separate.
        note = next(n for n in out.ability_notes if n.get("source_position") == OTHER)
        assert note["position"] == SYSTEM
        return
    pytest.fail("no seed produced a remote AFB hit")


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_afb_gets_the_extra_and_galvanized_dice() -> None:
    """A remote group is a group like any other: Trrakan's die and galvanized dice apply."""
    state, registry = _trrakan_afb_state()
    grid = state_grid.grid_from_state(state, registry)
    # One of the two remote destroyers carries a galvanize token.
    galvanize.set_count(state.systems[OTHER], "space", "p1", "destroyer", 1)
    started = battle.start_combat(state, grid, registry)
    assert started.active_combat is not None
    assert started.active_combat.step is CombatStep.AFB
    # The player may give Trrakan's die to the remote group even if only it has AFB.
    picked = battle.set_afb_picks(
        started, grid, registry, "p1", {"leaders:argentcommander": "destroyer"}
    )
    out = battle.resolve_afb(picked, grid, registry)
    assert out.active_combat is not None
    remote = next(
        entry for entry in out.active_combat.afb["p1"] if entry.get("remote") == OTHER
    )
    assert remote["extraDice"] == 2  # 1 galvanized unit + Trrakan's die
    assert len(remote["dice"]) == 2 * 2 + 2  # Destroyer I: AFB 9 (x2)


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_afb_needs_the_command_token() -> None:
    """Without the Argent's command token in the adjacent system there is no remote AFB."""
    state, registry = _trrakan_afb_state(token=False)
    grid = state_grid.grid_from_state(state, registry)
    assert battle.remote_afb_units(state, grid, registry, "p1", SYSTEM) == []
    started = battle.start_combat(state, grid, registry)
    assert started.active_combat is not None
    assert started.active_combat.step is not CombatStep.AFB  # no AFB anywhere


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_afb_needs_the_unlocked_commander() -> None:
    """The permit is the PAX commander: locked means no remote AFB."""
    state, registry = _trrakan_afb_state(unlocked=False)
    grid = state_grid.grid_from_state(state, registry)
    assert battle.remote_afb_units(state, grid, registry, "p1", SYSTEM) == []
    started = battle.start_combat(state, grid, registry)
    assert started.active_combat is not None
    assert started.active_combat.step is not CombatStep.AFB


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_afb_needs_adjacency() -> None:
    """A token in a NON-adjacent system gives no remote AFB."""
    state, registry = _trrakan_afb_state(remote=FAR)
    grid = state_grid.grid_from_state(state, registry)
    assert FAR not in board_graph.neighbors_for_player(state, grid, "p1", SYSTEM)
    assert battle.remote_afb_units(state, grid, registry, "p1", SYSTEM) == []
    started = battle.start_combat(state, grid, registry)
    assert started.active_combat is not None
    assert started.active_combat.step is not CombatStep.AFB


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_bombardment_hits_a_planet() -> None:
    """A dreadnought next door joins the bombardment of a planet in the active system."""
    state, registry = _trrakan_bombard_state()
    grid = state_grid.grid_from_state(state, registry)
    started = invasion.begin_invasion(state, grid, registry)
    assert started.invasion is not None
    assert started.invasion.phase is InvasionPhase.BOMBARDMENT
    groups = invasion.bombard_groups(started, registry, grid)
    assert [(group.base_type, group.count) for group in groups] == [("dreadnought", 1)]
    for seed in range(1, 100):
        candidate = started.clone()
        candidate.rng_seed = seed
        out = invasion.bombard(
            candidate, grid, registry, [BombardAssignment("dreadnought", INDUSTREX, 1)]
        )
        assert out.invasion is not None
        if out.invasion.bombard_pending.get(INDUSTREX, 0) <= 0:
            continue
        note = next(
            n for n in out.ability_notes if n.get("source_position") == OTHER
        )
        assert note["position"] == SYSTEM and "BOMBARDMENT" in str(note.get("detail"))
        return
    pytest.fail("no seed produced a remote bombardment hit")


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_bombardment_respects_planetary_shield() -> None:
    """A remote group still cannot bombard a planet under a Planetary Shield (R15)."""
    state, registry = _trrakan_bombard_state()
    state.systems[SYSTEM].planet_units[INDUSTREX]["p2"] = {"pds": 1, "infantry": 1}
    grid = state_grid.grid_from_state(state, registry)
    started = invasion.begin_invasion(state, grid, registry)
    assert started.invasion is not None
    assert started.invasion.phase is InvasionPhase.COMMIT
    assert invasion.bombard_groups(started, registry, grid) == []


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_bombardment_is_optional_local_is_mandatory() -> None:
    """Local units must all bombard; remote ones are the player's choice; over-assignment fails."""
    state, registry = _trrakan_bombard_state()
    # Two local dreadnoughts (mandatory) and one next door (optional): one merged group.
    state.systems[SYSTEM].space_units["p1"]["dreadnought"] = 2
    grid = state_grid.grid_from_state(state, registry)
    started = invasion.begin_invasion(state, grid, registry)
    assert started.invasion is not None
    assert started.invasion.phase is InvasionPhase.BOMBARDMENT
    groups = invasion.bombard_groups(started, registry, grid)
    assert [(group.base_type, group.count) for group in groups] == [("dreadnought", 3)]
    # Fewer than the local count is illegal...
    with pytest.raises(ValueError, match="in the active system"):
        invasion.bombard(
            started, grid, registry, [BombardAssignment("dreadnought", INDUSTREX, 1)]
        )
    # ...more than the merged pool too...
    with pytest.raises(ValueError, match="more units"):
        invasion.bombard(
            started, grid, registry, [BombardAssignment("dreadnought", INDUSTREX, 4)]
        )
    # ...but the two local ones alone are fine: remote units are optional.
    out = invasion.bombard(
        started.clone(), grid, registry, [BombardAssignment("dreadnought", INDUSTREX, 2)]
    )
    assert out.invasion is not None and out.invasion.bombarded


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_bombardment_merges_two_source_systems() -> None:
    """Two adjacent systems with the owner's token and the same unit type give ONE group."""
    state, registry = _trrakan_bombard_state()
    second = _system(state, "101", "19")  # also adjacent to 102
    second.command_tokens = ["p1"]
    second.space_units = {"p1": {"dreadnought": 1}}
    grid = state_grid.grid_from_state(state, registry)
    started = invasion.begin_invasion(state, grid, registry)
    assert started.invasion is not None
    groups = invasion.bombard_groups(started, registry, grid)
    assert [(group.base_type, group.count) for group in groups] == [("dreadnought", 2)]
    # No explicit grid: the reader uses the application grid (hyperlanes included)...
    previous = board_graph._PROVIDER  # noqa: SLF001 - the test owns the binding
    board_graph.bind_grid_provider(lambda: grid)
    try:
        assert invasion.bombard_groups(started, registry) == groups
        # ...and without ANY map there is no adjacency, never "everything adjacent".
        board_graph.bind_grid_provider(None)
        assert invasion.bombard_groups(started, registry) == []
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/trrakan-aun-zulok/3")
def test_trrakan_pax_remote_bombardment_needs_token_unlock_and_adjacency() -> None:
    """No token, a locked commander or a non-adjacent system: the invasion has no bombardment."""
    cases = (
        _trrakan_bombard_state(token=False),
        _trrakan_bombard_state(unlocked=False),
        _trrakan_bombard_state(remote=FAR),
    )
    for state, registry in cases:
        grid = state_grid.grid_from_state(state, registry)
        started = invasion.begin_invasion(state, grid, registry)
        assert started.invasion is not None
        assert started.invasion.phase is InvasionPhase.COMMIT
        assert invasion.bombard_groups(started, registry, grid) == []


# --- The cases ---------------------------------------------------------------------------------


def _two_players(faction: str, other: str) -> dict[str, Any]:
    return {
        "p1": PlayerState(player_id="p1", color="red", faction=faction),
        "p2": PlayerState(player_id="p2", color="blue", faction=other),
    }


CASES = pytest.mark.parametrize(
    "case",
    [
        _ghost_agent_case,
        _ghost_commander_case,
        _mentak_agent_case,
        _mentak_commander_case,
        _mentak_hero_case,
        _muaat_commander_case,
        _winnu_commander_case,
        _winnu_hero_case,
        _sardakk_agent_case,
        _sardakk_hero_case,
        _argent_commander_case,
    ],
)


@CASES
def test_pax_leader_card(
    case: Any, registry: StaticDataRegistry, pax_registry: StaticDataRegistry,
) -> None:
    run_pax_case(case(), official=registry, pax=pax_registry)


# --- Unlocks -----------------------------------------------------------------------------------


def test_pax_leaders_b_unlock_on_their_printed_conditions(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def state_with(faction: str) -> GameState:
        return GameState(
            phase=Phase.ACTION, active_player_id="p1",
            players=_two_players(faction, "sol"), systems={}, rng_seed=1,
        )

    # Mentak commander: 4 cruisers (same text).
    mentak = state_with("mentak")
    system = SystemState(position="101", system_id="101")
    system.space_units = {"p1": {"cruiser": 4}}
    mentak.systems["101"] = system
    fn = leaders.unlock_predicate(pax_registry, "mentakcommander")
    assert fn is not None and fn(mentak, pax_registry, "p1") is True

    # Winnu commander: control Mecatol Rex (same text).
    checks = leaders.unlock_predicate(pax_registry, "winnucommander")
    assert checks is not None

    # Argent commander: 6 units with a combat ability (same text).
    argent = state_with("argent")
    system = SystemState(position="101", system_id="101")
    system.space_units = {"p1": {"destroyer": 6}}
    argent.systems["101"] = system
    argent_fn = leaders.unlock_predicate(pax_registry, "argentcommander")
    assert argent_fn is not None and argent_fn(argent, pax_registry, "p1") is True

    # The three "Have 3 scored objectives." heroes.
    for leader_id in ("mentakhero", "winnuhero", "sardakkhero"):
        state = state_with("mentak" if leader_id.startswith("mentak") else "sol")
        state.objectives.scored = {
            "amass_wealth": ["p1"], "ancient_monuments": ["p1"], "become_legend": ["p1"],
        }
        predicate = leaders.unlock_predicate(pax_registry, leader_id)
        assert predicate is not None, leader_id
        assert predicate(state, pax_registry, "p1") is True, leader_id


@pytest.mark.parametrize(
    "leader_id",
    [
        "ghostagent", "ghostcommander", "mentakagent", "mentakcommander", "mentakhero",
        "muaatcommander", "winnucommander", "winnuhero", "sardakkagent", "sardakkhero",
        "argentcommander",
    ],
)
def test_every_pax_leader_b_has_a_registration(
    leader_id: str, pax_registry: StaticDataRegistry
) -> None:
    key = f"leaders:{leader_id}"
    assert variants.pax_component_status(pax_registry, key) == variants.PAX_STATUS_CODED
    assert variants.pax_registered(pax_registry, key)
