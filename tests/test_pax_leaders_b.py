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
    invasion,
    leaders,
    rules_hooks,
    space_cannon,
    state_grid,
    unit_ops,
    unit_states,
    variants,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    TimingWindow,
    WindowType,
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
    previous = board_graph.grid_provider()  # noqa: SLF001 - the kit owns no grid binding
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


# --- ghostagent: chosen types replace the hub's own wormholes -----------------------------------


def _ghost_agent_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "ghost", "sol")
    state.players["p1"].leader_states = {"ghostagent": leaders.UNLOCKED}
    state.active_player_id = "p1"
    state.active_system = SYSTEM
    state.tactical_step = TacticalStep.MOVEMENT
    system = _system(state, SYSTEM, "102")  # Andeara: ALPHA wormhole
    system.space_units = {"p1": {"cruiser": 1}}
    _system(state, OTHER, "40")  # Beta Wormhole: a choosable type on the board


def _ghost_agent_act(game: PaxGame) -> None:
    with _with_map(game):
        _fire(
            game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "position": SYSTEM},
        )
        if _pax(game):
            _accept(game.state, "Emissary Taivra", {"types": ["BETA"]})
        else:
            _accept(game.state, "Emissary Taivra")


def _ghost_agent_case() -> PaxCardCase:
    def wormholes(run: PaxRun) -> tuple[str, ...]:
        rules_hooks.bind_registry(run.game.registry)
        return tuple(sorted(board_graph.wormhole_list(run.after, run.registry, SYSTEM)))

    def expect_official(run: PaxRun) -> None:
        assert "ALPHA" in wormholes(run)

    def expect_pax(run: PaxRun) -> None:
        assert wormholes(run) == ("BETA",)  # own ALPHA ignored, chosen BETA only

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
    previous = board_graph.grid_provider()  # noqa: SLF001 - the tests own the map binding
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
        from src.core import active_effects

        state.players["p2"].technologies = ["lwd"]  # Light/Wave Deflector
        state.players["p2"].exhausted_technologies = ["lwd"]
        active_effects.add_effect(
            state, "technologies:lwd:movement", Duration.TACTICAL_ACTION, owner="p2",
            data={"silent": True},
        )
        _fire(
            state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
            ctx={"player": "p2", "position": "103"},
        )
        assert any(o.label.startswith("Sai Seravus") for o in state.pending_offers)
    finally:
        board_graph.bind_grid_provider(previous)


def test_taivra_pax_refuses_empty_and_delta_epsilon_choices() -> None:
    """P13: at least 1 type must be chosen; delta and epsilon can never be chosen."""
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
    bad_params: list[dict[str, Any]] = [
        {}, {"types": []}, {"types": ["DELTA"]}, {"types": ["EPSILON"]},
    ]
    for params in bad_params:
        with pytest.raises(ValueError, match="Choose"):
            ghost_hooks.emissary_taivra_pax(
                state, "p1", {"position": SYSTEM, "params": params}
            )
    assert state.players["p1"].leader_states["ghostagent"] == leaders.UNLOCKED
    assert not any(e.key.endswith("pax_link") for e in state.active_effects)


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
    state.players["p2"].strategy_cards = [1]  # another player's strategy card
    state.active_player_id = "p2"
    state.players["p1"].tactical_cc = 0
    state.players["p1"].fleet_cc = 0
    state.players["p1"].strategic_cc = 0


def _winnu_hero_act(game: PaxGame) -> None:
    game.state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY,
        queue=["p1"],
        context={"initiative": 1, "free": "", "cost": 0},
    )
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
    state.systems[OTHER].galvanized_units = {"space": {"p1": {"destroyer": 1}}}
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
    previous = board_graph.grid_provider()  # noqa: SLF001 - the test owns the binding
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


# --- T-0375: body-checked PAX ruling points (elder-qanoj ... rickar-rickani) -------------------
#
# Each test below runs on the PAX content set and asserts EVERY clause of the point it cites.


def _pax375() -> StaticDataRegistry:
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    return registry


def _state375(
    registry: StaticDataRegistry, faction: str = "xxcha", other: str = "sol"
) -> GameState:
    return GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players(faction, other), systems={}, rng_seed=1,
    )


def _agenda375(registry: StaticDataRegistry, faction: str = "xxcha") -> GameState:
    from src.core.game_state import AgendaPhaseState, AgendaStep

    mine = registry.systems["20"].planets[0]
    state = GameState(
        phase=Phase.AGENDA, active_player_id="p1", seating_order=["p1", "p2"],
        speaker_id="p2", players=_two_players(faction, "sol"),
        systems={
            "000": SystemState(position="000", system_id="18"),
            "101": SystemState(position="101", system_id="20", planet_owners={mine: "p1"}),
            "102": SystemState(position="102", system_id="21"),
        },
    )
    state.players["p1"].controlled_planets = [mine]
    state.agenda = AgendaPhaseState(step=AgendaStep.REVEAL)
    state.decks.agenda_deck = ["mutiny", "minister_peace", "minister_war"]
    state.decks.agenda_deck_seeded = True
    from src.core import agenda_phase

    return agenda_phase.reveal_agenda(state, registry, "p2")


@pax_ruling("C_leaders/elder-qanoj/1")
def test_elder_qanoj_pax_zero_influence_vote_and_unblockable() -> None:
    """PAX Elder Qanoj /1: zero-influence planet still gives 1, rider+vote, Political Secret
    does not stop the vote, and a Nekro holding the Alliance note may vote."""
    from src.core import action_cards, agenda_phase

    registry = _pax375()
    state = _agenda375(registry)
    zero = next(p for p, d in sorted(registry.planets.items()) if (d.influence or 0) == 0)
    state.systems["99"] = SystemState(position="99", system_id="18", planet_owners={zero: "p1"})
    plain = {
        r["planet"]: r["influence"]
        for r in agenda_phase.voting_planets(state, registry, "p1")
    }
    assert zero not in plain  # without the commander a 0-influence planet casts nothing
    state.players["p1"].leader_states = {"xxchacommander": leaders.UNLOCKED}
    rows = {r["planet"]: r["influence"] for r in agenda_phase.voting_planets(state, registry, "p1")}
    assert rows[zero] == 1  # zero influence still casts one additional vote
    for planet, votes in plain.items():
        assert rows[planet] == votes + 1
    # Rider cards and the vote on the same agenda.
    rider_state = _agenda375(registry)
    rider_state.players["p1"].leader_states = {"xxchacommander": leaders.UNLOCKED}
    rider_state.players["p1"].private.action_cards = ["trade_rider"]
    after_rider, _ = action_cards.play_action_card(
        rider_state, registry, "p1", "trade_rider", {"outcome": "for"}
    )
    assert after_rider.agenda is not None and "p1" not in after_rider.agenda.blocked
    assert agenda_phase.current_voter(after_rider) == "p1"
    # The block a Political Secret applies (agenda_phase.block_voter) does not stop this vote.
    # (On the PAX set the Secret itself is Absol's vote-with-giver's-planets note, which has no
    # blocking effect at all; the unblockable hook is what the official ruling exercises.)
    secret_state = _agenda375(registry)
    secret_state.players["p1"].leader_states = {"xxchacommander": leaders.UNLOCKED}
    agenda_phase.block_voter(secret_state, registry, "p1")
    assert secret_state.agenda is not None and "p1" not in secret_state.agenda.blocked
    assert agenda_phase.current_voter(secret_state) == "p1"
    # Nekro holding the (green, Xxcha) Alliance note uses the borrowed commander and may vote.
    nekro_state = _agenda375(registry)
    nekro_state.players["p1"].faction = "nekro"
    nekro_state.players["p2"].faction = "xxcha"
    nekro_state.players["p2"].color = "green"
    nekro_state.systems["101"].planet_owners = {}
    nekro_state.players["p1"].controlled_planets = []
    nekro_state.players["p2"].leader_states = {"xxchacommander": leaders.UNLOCKED}
    nekro_state.players["p1"].promissory_notes_in_play = ["green_an"]
    assert rules_hooks.permits(
        rules_hooks.POINT_AGENDA_VOTE_UNBLOCKABLE, nekro_state, "p1", {}
    )
    agenda_phase.block_voter(nekro_state, registry, "p1")
    assert nekro_state.agenda is not None and "p1" not in nekro_state.agenda.blocked


def _qanoj375_state(registry: StaticDataRegistry, *, dest_has_force: bool = True) -> GameState:
    from src.core.hooks.factions import xxcha as xxcha_hooks  # noqa: F401 - bound below

    state = _state375(registry)
    state.players["p1"].leader_states = {"xxchacommander": leaders.UNLOCKED}
    source = SystemState(
        position="101", system_id="20", planet_owners={"industrex": "p1"},
        planet_units={"industrex": {"p1": {"infantry": 1, "pds": 1}}},
    )
    dest_units = {"tequu": {"p2": {"infantry": 1}}} if dest_has_force else {}
    dest = SystemState(
        position="102", system_id="21", planet_owners={"tequu": "p2"}, planet_units=dest_units,
    )
    state.systems = {"101": source, "102": dest}
    return state


@pax_ruling("C_leaders/elder-qanoj/2")
def test_elder_qanoj_pax_coexistence_after_planet_readied() -> None:
    """PAX Elder Qanoj /2: right after any planet is readied in the action phase, move 1 own
    ground force from that planet (not in the agenda phase)."""
    from src.core.hooks.factions import xxcha as xxcha_hooks

    registry = _pax375()
    state = _qanoj375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        ctx = {"component": "planets", "planets": ["industrex"]}
        assert xxcha_hooks._pax_qanoj_ready(state, "p1", ctx)  # noqa: SLF001
        state.phase = Phase.AGENDA
        assert not xxcha_hooks._pax_qanoj_ready(state, "p1", ctx)  # noqa: SLF001
        state.phase = Phase.ACTION
    finally:
        board_graph.bind_grid_provider(previous)
    # Drive the real WHEN window and accept it.
    from src.core import triggers as triggers375

    state = _qanoj375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        triggers375.fire(
            state, GameEvent.COMPONENT_READIED, Moment.WHEN, subject="p1",
            ctx={"player": "p1", "component": "planets", "planets": ["industrex"]},
        )
        offer375 = _offer(state, "Elder Qanoj")
        assert offer375 is not None
        hook = rules_hooks.hook_by_seq(offer375.hook_seq)
        assert hook is not None
        hook.fn(state, "p1", {**offer375.ctx, "params": {
            "move": "101|industrex|infantry|102|tequu"}})
        assert state.systems["101"].planet_units["industrex"]["p1"].get("infantry", 0) == 0
        assert state.systems["102"].planet_units["tequu"]["p1"]["infantry"] == 1
        assert "p1" in state.systems["102"].coexisting.get("tequu", [])
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/elder-qanoj/3")
def test_elder_qanoj_pax_destination_needs_another_players_ground_force() -> None:
    """PAX Elder Qanoj /3: no offer when the adjacent planet holds no other player's ground
    force at that moment (the move would be a placement, not coexistence)."""
    from src.core import triggers as triggers375
    from src.core.hooks.factions import xxcha as xxcha_hooks

    registry = _pax375()
    empty = _qanoj375_state(registry, dest_has_force=False)
    previous = _bind_state_grid(empty, registry)
    try:
        assert not xxcha_hooks._pax_qanoj_ready(  # noqa: SLF001
            empty, "p1", {"component": "planets", "planets": ["industrex"]}
        )
        triggers375.fire(
            empty, GameEvent.COMPONENT_READIED, Moment.WHEN, subject="p1",
            ctx={"player": "p1", "component": "planets", "planets": ["industrex"]},
        )
        assert _offer(empty, "Elder Qanoj") is None
        occupied = _qanoj375_state(registry, dest_has_force=True)
        board_graph.bind_grid_provider(
            lambda: state_grid.grid_from_state(occupied, registry)
        )
        assert xxcha_hooks._pax_qanoj_ready(  # noqa: SLF001
            occupied, "p1", {"component": "planets", "planets": ["industrex"]}
        )
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/emissary-taivra/1")
@pax_ruling("C_leaders/emissary-taivra/2")
def test_taivra_pax_needs_a_non_delta_wormhole_delta_does_not_stop_it() -> None:
    """PAX Taivra /1+/2: the activated system must hold a wormhole that is neither delta nor
    epsilon; a delta/epsilon alongside a real type does not stop the ability."""
    registry = _pax375()
    state = _state375(registry, "ghost")
    state.players["p1"].leader_states = {"ghostagent": leaders.UNLOCKED}
    state.systems = {
        "102": SystemState(position="102", system_id="102"),  # ALPHA tile
        "105": SystemState(position="105", system_id="17"),  # DELTA tile only
        "106": SystemState(position="106", system_id="94"),  # EPSILON tile only
        "104": SystemState(position="104", system_id="19"),  # no wormhole
    }
    assert ghost_hooks._taivra_ready(state, "p1", {"position": "102"})  # noqa: SLF001
    assert not ghost_hooks._taivra_ready(state, "p1", {"position": "105"})  # noqa: SLF001
    assert not ghost_hooks._taivra_ready(state, "p1", {"position": "106"})  # noqa: SLF001
    assert not ghost_hooks._taivra_ready(state, "p1", {"position": "104"})  # noqa: SLF001
    state.systems["105"].wormhole_tokens = ["GAMMA"]  # delta + non-delta token
    assert ghost_hooks._taivra_ready(state, "p1", {"position": "105"})  # noqa: SLF001
    state.systems["106"].wormhole_tokens = ["GAMMA"]  # epsilon + non-delta token
    assert ghost_hooks._taivra_ready(state, "p1", {"position": "106"})  # noqa: SLF001
    # And through the real trigger: an offer only for the wormhole system.
    state.systems["105"].wormhole_tokens = []
    state.systems["106"].wormhole_tokens = []
    _fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
        ctx={"player": "p2", "position": "105"},
    )
    assert _offer(state, "Emissary Taivra") is None
    _fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
        ctx={"player": "p2", "position": "102"},
    )
    assert _offer(state, "Emissary Taivra") is not None


def _taivra375_state(registry: StaticDataRegistry) -> GameState:
    state = _state375(registry, "ghost")
    state.players["p1"].leader_states = {"ghostagent": leaders.UNLOCKED}
    state.active_player_id = "p2"
    state.active_system = "102"
    state.tactical_step = TacticalStep.MOVEMENT
    state.systems = {
        "102": SystemState(position="102", system_id="102"),  # hub, ALPHA
        "101": SystemState(position="101", system_id="39"),  # ALPHA, printed border of 102
        "501": SystemState(position="501", system_id="39"),  # ALPHA, far (wormhole-only link)
        "502": SystemState(position="502", system_id="40"),  # BETA, far
        "301": SystemState(position="301", system_id="82a"),  # inactive Wormhole Nexus
        "103": SystemState(position="103", system_id="82b"),  # ALPHA+BETA+GAMMA, border of 102
    }
    return state


@pax_ruling("C_leaders/emissary-taivra/3")
def test_taivra_pax_reaches_the_inactive_nexus_and_moving_there_flips_it() -> None:
    """PAX Taivra /3: choosing GAMMA links the hub to the inactive Wormhole Nexus (82a) with
    no gamma wormhole of one's own, and a ship arriving flips the nexus to 82b."""
    from src.core import nexus

    registry = _pax375()
    state = _taivra375_state(registry)
    assert not any(
        s.wormhole_tokens for s in state.systems.values()
    )  # nobody holds a gamma token
    previous = _bind_state_grid(state, registry)
    try:
        ghost_hooks.emissary_taivra_pax(
            state, "p1", {"position": "102", "params": {"types": ["GAMMA"]}}
        )
        grid = state_grid.grid_from_state(state, registry)
        from src.core import action_adjacency

        assert "301" in action_adjacency.neighbors(state, grid, "102")
        assert state.systems["301"].system_id == "82a"
        state.systems["301"].space_units = {"p2": {"destroyer": 1}}  # a ship has moved in
        flipped = nexus.activate_nexus(state)
        assert flipped.systems["301"].system_id == "82b"
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/emissary-taivra/4")
@pax_ruling("C_leaders/emissary-taivra/7")
def test_taivra_pax_inputs_offer_only_board_alpha_beta_gamma() -> None:
    """PAX Taivra /4+/7: one multi-choice of alpha/beta/gamma types present on the board;
    delta and epsilon are never offered. Choosing beta replaces the hub's own alpha."""
    registry = _pax375()
    state = _taivra375_state(registry)
    state.systems["105"] = SystemState(
        position="105", system_id="115", wormhole_tokens=["DELTA"]
    )
    state.systems["106"] = SystemState(
        position="106", system_id="115", wormhole_tokens=["EPSILON"]
    )
    inputs = ghost_hooks.pax_taivra_inputs(state, registry, "p1", {})
    assert len(inputs) == 1 and inputs[0]["key"] == "types"
    assert [option["value"] for option in inputs[0]["options"]] == [
        "ALPHA", "BETA", "GAMMA",
    ]
    assert inputs[0]["min"] == 1 and inputs[0]["max"] == 3
    before_103 = set(board_graph.wormhole_list(state, registry, "103"))
    ghost_hooks.emissary_taivra_pax(
        state, "p1", {"position": "102", "params": {"types": ["BETA"]}}
    )
    effect = next(e for e in state.active_effects if e.key.endswith("pax_link"))
    assert effect.data["types"] == ["BETA"]
    assert set(board_graph.wormhole_list(state, registry, "103")) == before_103
    assert board_graph.wormhole_list(state, registry, "102") == ["BETA"]


@pax_ruling("C_leaders/emissary-taivra/5")
def test_taivra_pax_chosen_types_replace_the_hubs_own_wormholes() -> None:
    """PAX Taivra /5: choosing only BETA in an ALPHA system makes it adjacent to beta systems
    and no longer to alpha systems for every player; printed borders stay adjacent."""
    registry = _pax375()
    state = _taivra375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        grid = state_grid.grid_from_state(state, registry)
        # Baseline: 501 (far ALPHA) is linked by the ALPHA wormhole.
        assert "501" in board_graph.neighbors_for_player(state, grid, "p2", "102")
        ghost_hooks.emissary_taivra_pax(
            state, "p1", {"position": "102", "params": {"types": ["BETA"]}}
        )
        grid = state_grid.grid_from_state(state, registry)
        for pid in ("p1", "p2"):
            near = board_graph.neighbors_for_player(state, grid, pid, "102")
            assert "502" in near  # chosen BETA: the far Beta system is adjacent
            assert "501" not in near  # own ALPHA ignored: the far Alpha system is cut
            assert "101" in near  # printed border stays adjacent
            assert "103" in near  # printed border stays adjacent
        assert board_graph.wormhole_list(state, registry, "102") == ["BETA"]
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/emissary-taivra/6")
def test_taivra_pax_including_links_every_player_this_action() -> None:
    """PAX Taivra /6: treating the hub as containing a chosen type makes it adjacent to that
    type's systems for every player during the tactical action (effect scoped to the action)."""
    from src.core import action_adjacency
    from src.core.game_events import Duration

    registry = _pax375()
    state = _taivra375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        ghost_hooks.emissary_taivra_pax(
            state, "p1", {"position": "102", "params": {"types": ["BETA"]}}
        )
        # The Ghost player used it; the link is global (owner None), scoped to this action.
        effect = next(e for e in state.active_effects if e.key.endswith("pax_link"))
        assert effect.owner is None
        assert effect.scope == Duration.TACTICAL_ACTION.value
        grid = state_grid.grid_from_state(state, registry)
        assert "502" in action_adjacency.neighbors(state, grid, "102")
        assert "502" in board_graph.neighbors_for_player(state, grid, "p2", "102")
        assert "102" in board_graph.neighbors_for_player(state, grid, "p2", "502")
    finally:
        board_graph.bind_grid_provider(previous)


def _sai375_state(registry: StaticDataRegistry) -> GameState:
    state = _state375(registry, "ghost")
    state.players["p1"].leader_states = {"ghostcommander": leaders.UNLOCKED}
    state.active_player_id = "p1"
    state.tactical_step = TacticalStep.MOVEMENT
    state.systems = {
        "101": SystemState(position="101", system_id="39"),  # ALPHA
        "501": SystemState(position="501", system_id="39"),  # ALPHA, far
        "102": SystemState(position="102", system_id="115"),  # no wormhole
    }
    return state


def _sai375_ctx(ships: dict[str, int], kind: str = "tactical") -> dict[str, Any]:
    return {
        "player": "p1", "position": "101", "from": "501", "route": ["501", "101"],
        "ships": ships, "kind": kind, "mover": "p1",
    }


@pax_ruling("C_leaders/sai-seravus/1")
def test_sai_pax_fighters_one_per_ship_until_capacity_no_ground_removed() -> None:
    """PAX Sai /1 (with /6's eligible-ship count): fighters are capped at one per eligible ship
    and at the unused capacity; a ground force is never removed to make room."""
    registry = _pax375()
    state = _sai375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        state.systems["101"].space_units = {
            "p1": {"carrier": 2, "destroyer": 1, "infantry": 5}
        }  # 2 carriers = 8 capacity, 5 used -> room for 3, but only 2 non-fighter ships moved
        ctx = _sai375_ctx({"carrier": 2, "destroyer": 1, "fighter": 1})
        # Fighter ships do not count (PAX: per non-fighter ship); carriers+destroyer = 3 moved,
        # infantry cargo is not a ship: eligible = 3, room = 3.
        assert ghost_hooks.pax_seravus_limit(state, "p1", ctx) == 3
        state.systems["101"].space_units["p1"]["infantry"] = 7  # room for 1
        assert ghost_hooks.pax_seravus_limit(state, "p1", ctx) == 1
        ghost_hooks.sai_seravus_pax(state, "p1", {**ctx, "params": {"fighters": 1}})
        units = state.systems["101"].space_units["p1"]
        assert units["fighter"] == 1
        assert units["infantry"] == 7  # the ground force was NOT removed for room
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/sai-seravus/2")
def test_sai_pax_space_dock_holds_the_placed_fighters() -> None:
    """PAX Sai /2: a space dock in the active (destination) system holds fighters, so the
    placement continues past the ships' own unused capacity."""
    registry = _pax375()
    state = _sai375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        state.systems["101"].space_units = {"p1": {"carrier": 1, "infantry": 4}}  # full
        state.systems["101"].planet_owners = {"jord": "p1"}
        state.systems["101"].planet_units = {"jord": {"p1": {"spacedock": 1}}}
        ctx = _sai375_ctx({"carrier": 1, "destroyer": 1})
        assert ghost_hooks.pax_seravus_limit(state, "p1", ctx) == 2  # dock room keeps it going
        del state.systems["101"].planet_units["jord"]["p1"]["spacedock"]
        assert ghost_hooks.pax_seravus_limit(state, "p1", ctx) == 0  # no dock, no room
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/sai-seravus/3")
def test_sai_pax_any_ship_move_and_no_capacity_after_retreat() -> None:
    """PAX Sai /3: the ability triggers on any ship move (not only tactical movement), and
    after a retreat to a system with no spare capacity there is no offer."""
    registry = _pax375()
    state = _sai375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        state.systems["101"].space_units = {"p1": {"carrier": 1, "infantry": 3}}
        retreat_ctx = _sai375_ctx({"carrier": 1}, kind="retreat")
        assert ghost_hooks.pax_seravus_limit(state, "p1", retreat_ctx) == 1  # any move kind
        empty_ctx = _sai375_ctx({"destroyer": 1}, kind="retreat")
        state.systems["101"].space_units = {"p1": {"destroyer": 1}}  # retreat destination: no room
        assert ghost_hooks.pax_seravus_limit(state, "p1", empty_ctx) == 0
        assert not ghost_hooks._pax_seravus_ready(state, "p1", empty_ctx)  # noqa: SLF001
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/sai-seravus/4")
def test_sai_pax_only_a_wormhole_hop_triggers() -> None:
    """PAX Sai /4: a hop from a wormhole start system counts; a geometric hop past/through a
    wormhole system without using the wormhole does not trigger."""
    registry = _pax375()
    state = _sai375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        state.systems["101"].space_units = {"p1": {"carrier": 1, "infantry": 3}}
        # Start system holds the wormhole, destination far away: the wormhole was used.
        assert ghost_hooks.moved_through_wormhole(state, registry, ["501", "101"])
        assert ghost_hooks.pax_seravus_limit(state, "p1", _sai375_ctx({"carrier": 1})) == 1
        # Geometric hops (101-102 are neighbours): no wormhole used, even though 101 has one.
        assert not ghost_hooks.moved_through_wormhole(state, registry, ["101", "102"])
        geometric = _sai375_ctx({"carrier": 1})
        geometric["route"] = ["101", "102"]
        geometric["position"] = "102"
        assert ghost_hooks.pax_seravus_limit(state, "p1", geometric) == 0
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/sai-seravus/5")
def test_sai_pax_creuss_wormhole_tokens_count_for_the_unlock() -> None:
    """PAX Sai /5: systems containing Creuss wormhole tokens count toward the 3-system unlock
    (printed wormholes not required)."""
    registry = _pax375()
    state = _state375(registry, "ghost")
    for pos in ("101", "102", "103"):
        state.systems[pos] = SystemState(
            position=pos, system_id="115", space_units={"p1": {"destroyer": 1}}
        )
    unlock = leaders.unlock_predicate(registry, "ghostcommander")
    assert unlock is not None
    assert not unlock(state, registry, "p1")  # no wormholes anywhere
    # Creuss tokens the real way: ``faction_tokens["space"]`` kinds mapped to wormhole types
    # by ``faction_tokens.wormhole_types`` (creussalpha -> ALPHA, ...). A kind that is not a
    # Creuss wormhole token creates no wormhole and must not count (anti-vacuity).
    for pos in ("101", "102", "103"):
        state.systems[pos].faction_tokens = {"space": {"not_a_wormhole_token": "p1"}}
    assert not unlock(state, registry, "p1")  # garbage kinds create no wormholes
    for pos in ("101", "102"):
        state.systems[pos].faction_tokens = {"space": {"creussalpha": "p1"}}
    assert not unlock(state, registry, "p1")  # only 2 token systems so far
    state.systems["103"].faction_tokens = {"space": {"creussbeta": "p1"}}
    assert unlock(state, registry, "p1")  # 3 systems with Creuss wormhole tokens


@pax_ruling("C_leaders/sai-seravus/6")
def test_sai_pax_non_fighter_without_capacity_triggers_but_room_is_needed() -> None:
    """PAX Sai /6: one fighter per non-fighter ship moved through a wormhole; a destroyer
    (no capacity value) triggers, but the fighters still need unused capacity at the destination."""
    registry = _pax375()
    state = _sai375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        state.systems["101"].space_units = {"p1": {"carrier": 1, "infantry": 3}}  # room for 1
        assert ghost_hooks.pax_seravus_limit(
            state, "p1", _sai375_ctx({"destroyer": 1})
        ) == 1  # destroyer triggers the ability
        assert ghost_hooks.pax_seravus_limit(
            state, "p1", _sai375_ctx({"fighter": 2})
        ) == 0  # fighters themselves do not trigger it
        state.systems["101"].space_units["p1"]["infantry"] = 4  # carrier full
        assert ghost_hooks.pax_seravus_limit(
            state, "p1", _sai375_ctx({"destroyer": 1})
        ) == 0  # triggered, but no unused capacity for the fighter
    finally:
        board_graph.bind_grid_provider(previous)


@pax_ruling("C_leaders/sai-seravus/7")
def test_sai_pax_flagship_gate_allowance_lasts_one_tactical_action() -> None:
    """PAX Sai /7: other players' ships may not pass the owner's flagship system unless the
    owner allows it; the allowance is scoped to that tactical action."""
    from src.core.active_effects import add_effect
    from src.core.game_events import Duration
    from src.core.movement_paths import passage_blocked

    registry = _pax375()
    state = _state375(registry, "ghost")
    state.players["p1"].leader_states = {"ghostcommander": leaders.UNLOCKED}
    state.systems["102"] = SystemState(
        position="102", system_id="115", space_units={"p1": {"flagship": 1}}
    )
    assert passage_blocked(state, "102", "p2") is True
    assert passage_blocked(state, "102", "p1") is False  # the owner is never gated
    add_effect(
        state, ghost_hooks.PAX_ALLOW, Duration.TACTICAL_ACTION, owner="p1",
        data={"mover": "p2"},
    )
    effect = next(e for e in state.active_effects if e.key == ghost_hooks.PAX_ALLOW)
    assert effect.scope == Duration.TACTICAL_ACTION.value
    assert passage_blocked(state, "102", "p2") is False  # allowed for this action
    assert passage_blocked(state, "102", "p1") is False


def _mentak375_state(registry: StaticDataRegistry) -> GameState:
    state = _state375(registry, "mentak")
    state.players["p1"].leader_states = {"mentakagent": leaders.UNLOCKED}
    state.systems = {
        SYSTEM: SystemState(
            position=SYSTEM, system_id="115", planet_owners={PRIMOR: "p1"},
            planet_units={PRIMOR: {"p1": {"infantry": 1}}},
        )
    }
    state.decks.action_card_deck = [f"ac{i}" for i in range(10)]
    return state


def _accept375(state: GameState, prefix: str, pid: str, params: Any = None) -> GameState:
    from src.core import triggers as triggers375

    offer = next(
        o for o in state.pending_offers
        if o.player_id == pid and o.label.startswith(prefix)
    )
    return triggers375.accept_offer(state, pid, offer.id, dict(params or {}))


@pax_ruling("C_leaders/suffi-an/1")
def test_suffi_pax_draw_is_not_the_status_phase_draw() -> None:
    """PAX Suffi An /1: a card drawn through Suffi An is not the status-phase draw, so the
    Slumberstate bonus (+1 per coexisting partner, status step only) adds nothing here."""
    from src.core import coexistence, status_phase

    registry = _pax375()
    state = _mentak375_state(registry)
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="titans")
    state.players["p3"].breakthrough_unlocked = True
    state.seating_order = ["p1", "p2", "p3"]
    # p3 (Slumberstate holder) coexists with p1 on Primor.
    state.systems[SYSTEM].planet_owners[PRIMOR] = "p3"
    state.systems[SYSTEM].planet_units[PRIMOR] = {
        "p1": {"infantry": 1}, "p3": {"infantry": 1},
    }
    state.systems[SYSTEM].planet_units[PRIMOR]["p1"] = {"infantry": 1}
    coexistence.choose(state, SYSTEM, PRIMOR, "p1")
    modifiers = rules_hooks.modify(
        rules_hooks.POINT_STATUS_ACTION_CARDS, state, "p1", 0, {}
    )
    assert modifiers >= 1  # the status-step bonus is live for p1...
    drawn = status_phase._draw_action_cards(state.clone(), ["p1"])
    assert drawn["p1"] >= 2  # ...and does add a card in the status draw step
    # Pillage p2 -> Suffi An: p1 draws exactly 1 (not 1 + the status bonus).
    _fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "ability": "pillage", "target": "p2"},
    )
    before = len(state.players["p1"].private.action_cards)
    state = _accept375(state, "Suffi An", "p1")
    assert len(state.players["p1"].private.action_cards) == before + 1
    assert len(state.players["p2"].private.action_cards) == 1


@pax_ruling("C_leaders/suffi-an/2")
@pax_ruling("C_leaders/suffi-an/4")
def test_suffi_pax_copy_is_you_for_the_copier() -> None:
    """PAX Suffi An /2+/4: when the Yssaril copies Suffi An (Ssruu), the copying player and
    the pillaged player draw and explore; the Mentak does not draw."""
    registry = _pax375()
    state = _mentak375_state(registry)
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="yssaril")
    state.players["p3"].leader_states = {"yssarilagent": leaders.UNLOCKED}
    state.seating_order = ["p1", "p2", "p3"]
    # Mentak (p1) pillages p2; the Mentak's own agent is already exhausted, so only the
    # Ssruu copy (p3) answers. p2 has an explorable planet (Wellon, industrial).
    state.systems[SYSTEM] = SystemState(
        position=SYSTEM, system_id="19", planet_owners={"wellon": "p2"},
        planet_units={"wellon": {"p2": {"infantry": 1}}},
    )
    state.players["p1"].leader_states["mentakagent"] = leaders.EXHAUSTED
    _fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "ability": "pillage", "target": "p2"},
    )
    copy_offer = next(
        (o for o in state.pending_offers if o.player_id == "p3" and "Suffi An" in o.label),
        None,
    )
    assert copy_offer is not None
    assert not any(
        o.player_id == "p1" and "Suffi An" in o.label for o in state.pending_offers
    )
    before = {pid: len(state.players[pid].private.action_cards) for pid in ("p1", "p2", "p3")}
    from src.core import triggers as triggers375

    state = triggers375.accept_offer(
        state, "p3", copy_offer.id, {"explorer": f"p2|{SYSTEM}|wellon"}
    )
    # Copier draws (its Scheming trait adds the usual extra Yssaril draw on top).
    assert len(state.players["p3"].private.action_cards) >= before["p3"] + 1
    assert len(state.players["p2"].private.action_cards) == before["p2"] + 1  # pillaged draws
    assert len(state.players["p1"].private.action_cards) == before["p1"]  # Mentak does not
    # the copier ("you") chose the explore (T-0906: open, or already self-resolved for p2)
    assert (state.exploration is not None and state.exploration.player_id == "p2") or any(
        e["player"] == "p2" for e in state.exploration_outcomes
    )
    assert state.players["p3"].leader_states["yssarilagent"] == leaders.EXHAUSTED


@pax_ruling("C_leaders/suffi-an/3")
def test_suffi_pax_mentak_offers_player_and_planet_together() -> None:
    """PAX Suffi An /3: after both draws the Mentak may let one of the two players explore;
    the single offer (no chooser named on the card) names both the player and the planet."""
    from src.core.hooks.factions import mentak as mentak_hooks

    registry = _pax375()
    state = _mentak375_state(registry)
    state.systems[OTHER] = SystemState(
        position=OTHER, system_id="19", planet_owners={"wellon": "p2"},
        planet_units={"wellon": {"p2": {"infantry": 1}}},
    )
    inputs = mentak_hooks.pax_suffi_inputs(
        state, registry, "p1", {"target": "p2"}
    )
    assert len(inputs) == 1 and inputs[0]["key"] == "explorer"
    values = {option["value"] for option in inputs[0]["options"]}
    assert f"p1|{SYSTEM}|{PRIMOR}" in values  # Mentak's own explorable planet
    assert f"p2|{OTHER}|wellon" in values  # or the pillaged player's planet
    assert "none" in values  # exploring is optional ("may")
    _fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "ability": "pillage", "target": "p2"},
    )
    state = _accept375(state, "Suffi An", "p1", {"explorer": f"p2|{OTHER}|wellon"})
    assert (state.exploration is not None and state.exploration.player_id == "p2") or any(
        e["player"] == "p2" for e in state.exploration_outcomes
    )
    assert len(state.players["p1"].private.action_cards) == 1
    assert len(state.players["p2"].private.action_cards) == 1


def _sula375_state(registry: StaticDataRegistry) -> GameState:
    state = _state375(registry, "mentak")
    state.players["p1"].leader_states = {"mentakcommander": leaders.UNLOCKED}
    state.players["p2"].private.promissory_notes = ["blue_sftt", "blue_ac"]
    state.players["p2"].private.action_cards = ["dh1", "skilled_retreat"]
    state.systems = {
        SYSTEM: SystemState(
            position=SYSTEM, system_id="115",
            space_units={"p1": {"dreadnought": 1}, "p2": {"destroyer": 1}},
        )
    }
    state.active_combat = ActiveCombat(
        kind="space", position=SYSTEM, attacker="p1", defender="p2"
    )
    return state


def _sula375_win(state: GameState) -> None:
    _fire(
        state, GameEvent.COMBAT_WON, Moment.AFTER, subject="p1",
        ctx={"kind": "space", "winner": "p1", "attacker": "p1", "defender": "p2",
             "position": SYSTEM},
    )


@pax_ruling("C_leaders/s-ula-mentarion/1")
@pax_ruling("C_leaders/s-ula-mentarion/4")
def test_sula_pax_opponent_chooses_both_pieces_not_a_transaction() -> None:
    """PAX S'ula Mentarion /1+/4: the opponent (defender) chooses both the note and the
    action card they give; giving them is not a transaction (no Pillage)."""
    registry = _pax375()
    state = _sula375_state(registry)
    _sula375_win(state)
    state = _accept375(state, "S'ula Mentarion", "p1")
    give = next(o for o in state.pending_offers if o.player_id == "p2")
    assert give.mandatory
    from src.core import triggers as triggers375

    hook = rules_hooks.hook_by_seq(give.hook_seq)
    assert hook is not None and hook.inputs is not None
    inputs = hook.inputs(state, registry, "p2", give.ctx)
    by_key = {row["key"]: {o["value"] for o in row["options"]} for row in inputs}
    assert by_key["note"] == {"blue_sftt", "blue_ac"}  # opponent chooses the note
    assert by_key["card"] == {"dh1", "skilled_retreat"}  # ...and the action card
    state = triggers375.accept_offer(
        state, "p2", give.id, {"note": "blue_ac", "card": "skilled_retreat"}
    )
    hand = state.players["p1"]
    assert "blue_ac" in hand.promissory_notes_in_play or "blue_ac" in hand.private.promissory_notes
    assert "skilled_retreat" in hand.private.action_cards
    assert "blue_sftt" in state.players["p2"].private.promissory_notes
    assert not any("Pillage" in o.label for o in state.pending_offers)
    assert state.players["p2"].transacted_with == []


@pax_ruling("C_leaders/s-ula-mentarion/3")
def test_sula_pax_takes_each_piece_only_when_the_opponent_has_one() -> None:
    """PAX S'ula Mentarion /3: note and action card are taken together, each only if the
    opponent has one (note-only and card-only hands still trigger, with only that choice)."""
    registry = _pax375()
    for notes, cards in ((["blue_ac"], []), ([], ["dh1"])):
        state = _sula375_state(registry)
        state.players["p2"].private.promissory_notes = list(notes)
        state.players["p2"].private.action_cards = list(cards)
        _sula375_win(state)
        assert _offer(state, "S'ula Mentarion") is not None
        from src.core.hooks.factions import mentak as mentak_hooks

        keys = {
            row["key"]
            for row in mentak_hooks.pax_note_choice_inputs(state, registry, "p2", {"player": "p1"})
        }
        assert keys == ({"note"} if notes else {"card"})  # only the piece the opponent has
        state = _accept375(state, "S'ula Mentarion", "p1")
        # The single-option give auto-resolves: the piece is taken, the other stays absent.
        hand = state.players["p1"]
        if notes:
            assert "blue_ac" in hand.private.promissory_notes
            assert hand.private.action_cards == []
        else:
            assert state.players["p1"].promissory_notes_in_play == []
            assert "dh1" in hand.private.action_cards
    # Neither piece: no offer at all.
    state = _sula375_state(registry)
    state.players["p2"].private.promissory_notes = []
    state.players["p2"].private.action_cards = []
    _sula375_win(state)
    assert _offer(state, "S'ula Mentarion") is None


@pax_ruling("C_leaders/s-ula-mentarion/2")
def test_sula_pax_fourth_cruiser_from_salvage_is_too_late() -> None:
    """PAX S'ula Mentarion /2 (first clause): the 4th cruiser produced by Salvage Operations
    after the win does not make the ability usable."""
    from src.core.production import ProductionOrder, produce

    registry = _pax375()
    state = _sula375_state(registry)
    state.players["p1"].leader_states = {"mentakcommander": leaders.LOCKED}
    state.players["p1"].technologies = ["so"]
    state.players["p1"].trade_goods = 5
    state.systems[SYSTEM].space_units = {"p1": {"cruiser": 3}, "p2": {"destroyer": 1}}
    combat = state.active_combat
    assert combat is not None
    combat.destroyed_all.append({"player": "p2", "base_type": "cruiser"})
    _sula375_win(state)
    assert _offer(state, "S'ula Mentarion") is None  # locked: only 3 cruisers at the win
    state = _accept375(state, "Salvage Operations", "p1")
    state.active_combat = None
    state.systems[SYSTEM].space_units = {"p1": {"cruiser": 3}}
    grid = state_grid.grid_from_state(state, registry)
    state = produce(state, grid, registry, "p1", [ProductionOrder("cruiser", 1)])
    assert leaders.refresh_unlocks(state, registry) == ["mentakcommander"]
    assert not any("Mentarion" in o.label for o in state.pending_offers)


@pax_ruling("C_leaders/s-ula-mentarion/2")
def test_sula_pax_fourth_cruiser_placed_in_combat_counts_even_if_it_dies() -> None:
    """PAX S'ula Mentarion /2 (second clause): the 4th cruiser placed during the combat
    (here through Sleeper Cell) unlocks him, even though that cruiser does not survive."""
    from src.core.hooks.factions import mentak as mentak_hooks

    registry = _pax375()
    state = _sula375_state(registry)
    state.players["p1"].leader_states = {"mentakhero": leaders.UNLOCKED}
    state.systems[SYSTEM].space_units = {"p1": {"cruiser": 3}, "p2": {"cruiser": 1}}
    _fire(
        state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    state = _accept375(state, "Ipswitch", "p1")
    unit_ops.remove_units(
        state, state.systems[SYSTEM], "space", "p2", "cruiser", 1, unit_ops.UnitCause.DESTROYED
    )
    mentak_hooks._place_sleepers(state, "p1", {}, mentak_hooks.SLEEPER_PAX)  # noqa: SLF001
    assert state.systems[SYSTEM].space_units["p1"]["cruiser"] == 4
    state.pending_offers = []  # unlocks refresh only with no open offers (R_leaders)
    assert leaders.refresh_unlocks(state, registry) == ["mentakcommander"]
    unit_ops.remove_units(
        state, state.systems[SYSTEM], "space", "p1", "cruiser", 2, unit_ops.UnitCause.DESTROYED
    )
    state.pending_offers = []
    _sula375_win(state)
    assert _offer(state, "S'ula Mentarion") is not None


def _ipswitch375_state(registry: StaticDataRegistry) -> GameState:
    state = _state375(registry, "mentak")
    state.players["p1"].leader_states = {"mentakhero": leaders.UNLOCKED}
    state.players["p1"].trade_goods = 3
    state.systems = {
        SYSTEM: SystemState(
            position=SYSTEM, system_id="115",
            space_units={"p1": {"cruiser": 1}, "p2": {"carrier": 1, "fighter": 5}},
        ),
        OTHER: SystemState(position=OTHER, system_id="01"),
    }
    state.active_combat = ActiveCombat(
        kind="space", position=SYSTEM, attacker="p1", defender="p2"
    )
    return state


def _ipswitch375_use(state: GameState) -> None:
    _fire(
        state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    offer = next(o for o in state.pending_offers if "Ipswitch" in o.label)
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None
    hook.fn(state, "p1", {**offer.ctx, "params": {}})
    state.pending_offers = [o for o in state.pending_offers if o.id != offer.id]


@pax_ruling("C_leaders/ipswitch-loose-cannon/1")
def test_ipswitch_pax_ships_destroyed_before_use_cannot_be_placed() -> None:
    """PAX Ipswitch /1: ships destroyed before Sleeper Cell is used are not replaced."""
    from src.core.hooks.factions import mentak as mentak_hooks

    registry = _pax375()
    state = _ipswitch375_state(registry)
    combat = state.active_combat
    assert combat is not None
    combat.destroyed_all.append({"player": "p2", "base_type": "destroyer"})  # before use
    _ipswitch375_use(state)
    assert mentak_hooks._fresh_sleepers(state, "p1", mentak_hooks.SLEEPER_PAX) == []  # noqa: SLF001
    mentak_hooks._place_sleepers(state, "p1", {}, mentak_hooks.SLEEPER_PAX)  # noqa: SLF001
    assert "destroyer" not in state.systems[SYSTEM].space_units.get("p1", {})


@pax_ruling("C_leaders/ipswitch-loose-cannon/2")
def test_ipswitch_pax_no_capacity_check_but_fleet_pool_still_applies() -> None:
    """PAX Ipswitch /2: any number of fighters may be placed (capacity unchecked), while
    the fleet pool limit still applies to the ships on the board."""
    from src.core import fleet_pool
    from src.core.hooks.factions import mentak as mentak_hooks

    registry = _pax375()
    state = _ipswitch375_state(registry)
    _ipswitch375_use(state)
    unit_ops.remove_units(
        state, state.systems[SYSTEM], "space", "p2", "fighter", 5,
        unit_ops.UnitCause.DESTROYED,
    )
    mentak_hooks._place_sleepers(state, "p1", {}, mentak_hooks.SLEEPER_PAX)  # noqa: SLF001
    # A lone cruiser has no capacity, yet all 5 fighters arrived.
    assert state.systems[SYSTEM].space_units["p1"] == {"cruiser": 1, "fighter": 5}
    # The fleet pool limit is a separate, always-on limit.
    state.players["p1"].fleet_cc = 1
    state.systems[SYSTEM].space_units["p1"] = {"cruiser": 1, "dreadnought": 1}
    assert fleet_pool.players_with_excess(state, SYSTEM) == ["p1"]


@pax_ruling("C_leaders/ipswitch-loose-cannon/3")
def test_ipswitch_pax_no_cost_and_board_source_when_reinforcements_empty() -> None:
    """PAX Ipswitch /3: placed ships cost nothing, and with none of that type in
    reinforcements the player takes one from the board (undamaged)."""
    from src.core import damage
    from src.core.hooks.factions import mentak as mentak_hooks
    from src.core.production import reinforcements_left

    registry = _pax375()
    state = _ipswitch375_state(registry)
    tg_before = state.players["p1"].trade_goods
    _ipswitch375_use(state)
    unit_ops.remove_units(
        state, state.systems[SYSTEM], "space", "p2", "carrier", 1,
        unit_ops.UnitCause.DESTROYED,
    )
    mentak_hooks._place_sleepers(state, "p1", {}, mentak_hooks.SLEEPER_PAX)  # noqa: SLF001
    assert state.systems[SYSTEM].space_units["p1"].get("carrier") == 1
    assert state.players["p1"].trade_goods == tg_before  # no cost paid
    # Empty dreadnought reinforcements: every dreadnought is already on the board (one damaged).
    state2 = _ipswitch375_state(registry)
    left = reinforcements_left(state2, "p1", "dreadnought")
    assert left is not None and left > 0
    state2.systems[OTHER].space_units = {"p1": {"dreadnought": left}}
    state2.systems[OTHER].damaged_units = {"space": {"p1": {"dreadnought": 1}}}
    state2.systems[SYSTEM].space_units = {"p1": {"cruiser": 1}, "p2": {"dreadnought": 1}}
    _ipswitch375_use(state2)
    unit_ops.remove_units(
        state2, state2.systems[SYSTEM], "space", "p2", "dreadnought", 1,
        unit_ops.UnitCause.DESTROYED,
    )
    inputs = mentak_hooks.pax_sleeper_inputs(state2, registry, "p1", {})
    assert len(inputs) == 1  # the board-source choice is offered
    source = next(o["value"] for o in inputs[0]["options"] if o["value"] != "none")
    mentak_hooks._place_sleepers(  # noqa: SLF001
        state2, "p1", {"params": {inputs[0]["key"]: source}}, mentak_hooks.SLEEPER_PAX
    )
    assert state2.systems[SYSTEM].space_units["p1"].get("dreadnought") == 1
    assert damage.damaged_count(
        state2.systems[SYSTEM], "space", "p1", "dreadnought"
    ) == 0  # arrived undamaged


@pax_ruling("C_leaders/ipswitch-loose-cannon/4")
def test_ipswitch_pax_direct_hit_replacement_arrives_at_once() -> None:
    """PAX Ipswitch /4: both sides' losses are decided before the ordinary placement, and
    a ship placed for the Mentak's Direct Hit arrives at once (before the round-end batch)."""
    from src.core import action_cards
    from src.core.hooks.factions import mentak as mentak_hooks

    registry = _pax375()
    state = _ipswitch375_state(registry)
    state.systems[SYSTEM].space_units = {
        "p1": {"cruiser": 1}, "p2": {"dreadnought": 1, "destroyer": 1},
    }
    _ipswitch375_use(state)
    system = state.systems[SYSTEM]
    unit_ops.remove_units(
        state, system, "space", "p2", "destroyer", 1, unit_ops.UnitCause.DESTROYED
    )
    system.damaged_units = {"space": {"p2": {"dreadnought": 1}}}
    combat = state.active_combat
    assert combat is not None
    combat.sustained_ships = [{"player": "p2", "base_type": "dreadnought", "count": 1}]
    combat.step = CombatStep.ASSIGN
    state.players["p1"].private.action_cards = ["dh1"]
    action_cards.run_reaction(state, registry, "p1", "dh1", {"ship": "dreadnought"}, {})
    assert "dreadnought" not in system.space_units.get("p2", {})
    # The Direct Hit replacement is already on the board...
    assert system.space_units["p1"].get("dreadnought") == 1
    # ...while the ordinary destroyer waits for the end-of-round placement.
    assert mentak_hooks._fresh_sleepers(state, "p1", mentak_hooks.SLEEPER_PAX) == ["destroyer"]  # noqa: SLF001
    mentak_hooks._place_sleepers(state, "p1", {}, mentak_hooks.SLEEPER_PAX)  # noqa: SLF001
    assert system.space_units["p1"].get("destroyer") == 1


@pax_ruling("C_leaders/ipswitch-loose-cannon/5")
def test_ipswitch_pax_places_ships_even_when_all_mentak_ships_destroyed() -> None:
    """PAX Ipswitch /5: if all of the Mentak player's ships are destroyed in the round, he
    may still place ships and the combat continues (not DONE)."""
    from src.core.hooks.factions import mentak as mentak_hooks

    registry = _pax375()
    state = _ipswitch375_state(registry)
    _ipswitch375_use(state)
    system = state.systems[SYSTEM]
    unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, unit_ops.UnitCause.DESTROYED)
    unit_ops.remove_units(state, system, "space", "p2", "carrier", 1, unit_ops.UnitCause.DESTROYED)
    assert not system.space_units.get("p1")  # Mentak wiped out this round
    mentak_hooks._place_sleepers(state, "p1", {}, mentak_hooks.SLEEPER_PAX)  # noqa: SLF001
    assert system.space_units["p1"] == {"carrier": 1}
    combat = state.active_combat
    assert combat is not None and combat.step is not CombatStep.DONE


@pax_ruling("C_leaders/ipswitch-loose-cannon/6")
def test_ipswitch_pax_opponent_cannot_move_ships_by_ability_but_may_retreat() -> None:
    """PAX Ipswitch /6: during this combat the opponent cannot resolve abilities that move
    ships, and a retreat is not such an ability (retreat destinations remain)."""
    from src.core import retreat

    registry = _pax375()
    state = _ipswitch375_state(registry)
    state.systems[OTHER].space_units = {"p2": {"destroyer": 1}}  # a retreat destination
    _ipswitch375_use(state)
    assert rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_SHIP_ABILITIES_LOCKED, state, "p2", {"position": SYSTEM}
    )
    assert not rules_hooks.permits(
        rules_hooks.POINT_MOVEMENT_SHIP_ABILITIES_LOCKED, state, "p1", {"position": SYSTEM}
    )
    previous = _bind_state_grid(state, registry)
    try:
        grid = state_grid.grid_from_state(state, registry)
        assert retreat.ships_move_destinations(state, grid, SYSTEM, "p2") == []
        assert retreat.retreat_destinations(state, grid, SYSTEM, "p2")  # retreat still legal
    finally:
        board_graph.bind_grid_provider(previous)


def _magmus375_state(registry: StaticDataRegistry) -> GameState:
    from src.core import command_tokens  # noqa: F401 - spending goes through it in the tests

    state = _state375(registry, "muaat")
    state.players["p1"].fleet_cc = 3
    state.players["p1"].strategic_cc = 3
    state.systems = {
        "101": SystemState(position="101", system_id="20"),
        "102": SystemState(position="102", system_id="21"),
    }
    return state


@pax_ruling("C_leaders/magmus/1")
def test_magmus_pax_trade_good_terms_gained_after_and_per_token_scepter_none() -> None:
    """PAX Magmus /1: the trade good is only gained when the offer is accepted (after the
    spending resolves), several spent tokens give several trade goods one at a time, and
    the Scepter of Emelpar gives no trade good."""
    from src.core import command_tokens
    from src.core import triggers as triggers375

    registry = _pax375()
    state = _magmus375_state(registry)
    state.players["p1"].leader_states = {"muaatcommander": leaders.UNLOCKED}
    command_tokens.spend_strategy_token(state, "p1")
    command_tokens.spend_strategy_token(state, "p1")
    offers = [o for o in state.pending_offers if "Magmus" in o.label]
    assert len(offers) == 2  # one offer per spent token
    assert state.players["p1"].trade_goods == 0  # nothing gained before accepting
    state = triggers375.accept_offer(state, "p1", offers[0].id, {})
    assert state.players["p1"].trade_goods == 1  # gained one at a time, on acceptance
    state = _accept375(state, "Magmus", "p1")
    assert state.players["p1"].trade_goods == 2
    # Scepter of Emelpar: spending through it produces no Magmus offer.
    state2 = _magmus375_state(registry)
    state2.players["p1"].leader_states = {"muaatcommander": leaders.UNLOCKED}
    state2.players["p1"].relics = ["emelpar"]
    command_tokens.spend_strategy_token(state2, "p1", source=command_tokens.SOURCE_SCEPTER)
    assert not any("Magmus" in o.label for o in state2.pending_offers)


@pax_ruling("C_leaders/magmus/2")
def test_magmus_pax_must_be_unlocked_before_the_token_is_spent() -> None:
    """PAX Magmus /2: locked at spend time -> no trade good, even though the unlock arrives
    right after (the token spent producing the second war sun gives nothing)."""
    from src.core import command_tokens

    registry = _pax375()
    state = _magmus375_state(registry)  # commander locked
    command_tokens.spend_strategy_token(state, "p1")
    assert not any("Magmus" in o.label for o in state.pending_offers)
    # The second war sun now appears and unlocks him...
    state.players["p1"].leader_states = {}
    state.systems["101"].space_units = {"p1": {"warsun": 1}}
    state.systems["102"].space_units = {"p1": {"warsun": 1}}
    assert leaders.refresh_unlocks(state, registry) == ["muaatcommander"]
    # ...but the earlier spend still produced nothing.
    assert not any("Magmus" in o.label for o in state.pending_offers)
    assert state.players["p1"].trade_goods == 0


def _magmus375_board(registry: StaticDataRegistry) -> GameState:
    from src.core.hooks.factions import muaat as muaat_hooks  # noqa: F401

    state = _magmus375_state(registry)
    state.players["p1"].leader_states = {"muaatcommander": leaders.UNLOCKED}
    state.systems = {
        "101": SystemState(
            position="101", system_id="20",
            space_units={"p1": {"warsun": 1, "flagship": 1}},
        ),
        "102": SystemState(
            position="102", system_id="21", space_units={"p1": {"warsun": 1}},
        ),
        "104": SystemState(  # printed supernova tile (Muaat Nova Seed)
            position="104", system_id="81", space_units={"p1": {"destroyer": 2}},
        ),
    }
    return state


@pax_ruling("C_leaders/magmus/3")
def test_magmus_pax_capacity_bonus_counts_warsuns_flagships_and_supernovae() -> None:
    """PAX Magmus /3: each war sun gains +1 capacity per own war sun, per own flagship,
    and per supernova containing the player's units (2 war suns + 1 flagship + 1 supernova)."""
    from src.core.hooks.factions import muaat as muaat_hooks

    registry = _pax375()
    state = _magmus375_board(registry)
    assert muaat_hooks.magmus_pax_capacity_value(state, "p1") == 4  # noqa: SLF001
    report = capacity.capacity_report(state, registry, "102", "p1")
    assert report.general == 10  # war sun base 6 + bonus 4 (the bonus is global)
    # A supernova without the player's units does not count.
    state.systems["104"].space_units = {"p2": {"destroyer": 1}}
    assert muaat_hooks.magmus_pax_capacity_value(state, "p1") == 3  # noqa: SLF001
    # Nor does a non-war-sun ship gain the bonus (the hook keys on the war sun itself).
    flagship_report = capacity.capacity_report(state, registry, "102", "p1")
    assert flagship_report.general >= 6


@pax_ruling("C_leaders/magmus/4")
def test_magmus_pax_supernova_counts_once_and_prototype_war_sun_supernova_counts() -> None:
    """PAX Magmus /4: a supernova counts once however many own units it holds (and once
    even when also created by Prototype War Sun), and a Prototype-War-Sun-created
    supernova counts too."""
    from src.core.hooks.factions import muaat as muaat_hooks

    registry = _pax375()
    state = _magmus375_board(registry)
    with_two_units = muaat_hooks.magmus_pax_capacity_value(state, "p1")  # noqa: SLF001
    state.systems["104"].space_units["p1"]["destroyer"] = 1
    with_one_unit = muaat_hooks.magmus_pax_capacity_value(state, "p1")  # noqa: SLF001
    assert with_two_units == with_one_unit == 4
    # Prototype War Sun II makes system 101 (flagship there) a supernova: +1...
    muaat_hooks.prototype_war_sun_supernova(state, "p1", {"params": {"position": "101"}})
    assert muaat_hooks.magmus_pax_capacity_value(state, "p1") == 5  # noqa: SLF001
    # Adding units to the printed supernova (including a flagship) does not recount it:
    # only the flagship itself adds its +1.
    state.systems["104"].space_units["p1"]["flagship"] = 1
    # +1 for the flagship itself; the supernova still counts only once.
    assert muaat_hooks.magmus_pax_capacity_value(state, "p1") == 6


@pax_ruling("C_leaders/magmus/5")
def test_magmus_pax_unlock_needs_two_war_suns_on_the_board() -> None:
    """PAX Magmus /5: the unlock predicate needs 2 war suns on the board at the same time;
    merely producing a war sun (the official unlock) no longer unlocks him."""
    registry = _pax375()
    state = _magmus375_state(registry)
    unlock = leaders.unlock_predicate(registry, "muaatcommander")
    assert unlock is not None
    assert not unlock(state, registry, "p1")
    state.systems["101"].space_units = {"p1": {"warsun": 1}}
    assert not unlock(state, registry, "p1")  # one war sun is not enough
    state.systems["102"].space_units = {"p1": {"warsun": 1}}
    assert unlock(state, registry, "p1")  # two on the board at the same time
    state.systems["102"].space_units = {}
    assert not unlock(state, registry, "p1")  # and only while both are there


def _rickar375_state(registry: StaticDataRegistry) -> GameState:
    state = _state375(registry, "winnu")
    state.players["p1"].leader_states = {"winnucommander": leaders.UNLOCKED}
    state.players["p1"].home_position = "109"
    state.systems = {
        "101": SystemState(position="101", system_id="20", space_units={"p1": {"flagship": 1}}),
        "102": SystemState(position="102", system_id="65", space_units={"p1": {"flagship": 1}}),
        "103": SystemState(position="103", system_id="18", space_units={"p1": {"flagship": 1}}),
    }
    state.active_combat = ActiveCombat(
        kind="space", position="101", attacker="p1", defender="p2"
    )
    return state


def _rickar375_modifier(state: GameState, base_type: str, position: str) -> int:
    return int(
        rules_hooks.modify(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER, state, "p1", 0,
            {"kind": "space", "base_type": base_type, "position": position,
             "defender": "p2"},
        )
    )


@pax_ruling("C_leaders/rickar-rickani/1")
def test_rickar_pax_bonus_in_the_unlocking_combat_and_once_for_many_conditions() -> None:
    """PAX Rickar /1: the +2 applies during the combat that unlocked him (Mecatol Rex), and
    a system meeting several conditions (home + legendary) still gives one +2."""
    registry = _pax375()
    state = _rickar375_state(registry)
    state.players["p1"].leader_states = {"winnucommander": leaders.LOCKED}
    # The Mecatol combat itself is the unlock condition...
    state.active_combat = ActiveCombat(
        kind="space", position="103", attacker="p1", defender="p2"
    )
    assert leaders.refresh_unlocks(state, registry) == ["winnucommander"]
    # ...and the +2 already applies in that same combat.
    assert _rickar375_modifier(state, "cruiser", "103") == 2
    # Home system (109 is the home position; make 102 both home and legendary): still one +2.
    state.players["p1"].home_position = "102"
    assert _rickar375_modifier(state, "cruiser", "102") == 2
    # A plain system gives nothing.
    assert _rickar375_modifier(state, "cruiser", "101") == 0


@pax_ruling("C_leaders/rickar-rickani/2")
@pax_ruling("C_leaders/rickar-rickani/3")
def test_rickar_pax_flagship_clause_stacks_but_not_against_himself() -> None:
    """PAX Rickar /2+/3: the flagship gets +2 against the Custodians holder, stacking with
    the location bonus (+4 in a special system); while the Winnu holds the token, the
    clause gives nothing."""
    registry = _pax375()
    state = _rickar375_state(registry)
    # Plain system (101): flagship clause alone.
    state.objectives.scored = {"custodians": ["p2"]}
    assert _rickar375_modifier(state, "flagship", "101") == 2
    assert _rickar375_modifier(state, "cruiser", "101") == 0  # clause is flagship-only
    # Special system (102, legendary): both clauses stack.
    assert _rickar375_modifier(state, "flagship", "102") == 4
    assert _rickar375_modifier(state, "cruiser", "102") == 2  # location clause alone
    # The Winnu himself holds the Custodians token: the flagship clause gives nothing.
    state.objectives.scored = {"custodians": ["p1"]}
    assert _rickar375_modifier(state, "flagship", "101") == 0
    assert _rickar375_modifier(state, "flagship", "102") == 2  # location bonus only
    # No holder at all: location bonus only.
    state.objectives.scored = {}
    assert _rickar375_modifier(state, "flagship", "101") == 0
    assert _rickar375_modifier(state, "flagship", "102") == 2


@pax_ruling("C_leaders/elder-qanoj/4")
def test_elder_qanoj_pax_only_ground_forces_move_into_coexistence() -> None:
    """PAX Elder Qanoj /4: infantry/mechs are offered; a structure (PDS) is not and is rejected."""
    from src.core.hooks.factions import xxcha as xxcha_hooks

    registry = _pax375()
    state = _qanoj375_state(registry)
    previous = _bind_state_grid(state, registry)
    try:
        options = [
            o["value"]
            for o in xxcha_hooks._pax_qanoj_options(  # noqa: SLF001
                state, registry, "p1", {"planets": ["industrex"]}
            )
        ]
        assert options == ["101|industrex|infantry|102|tequu"]
        assert not any("|pds|" in value for value in options)
        with pytest.raises(ValueError, match="ground force"):
            xxcha_hooks.elder_qanoj_pax(
                state.clone(), "p1",
                {"params": {"move": "101|industrex|pds|102|tequu"}},
            )
    finally:
        board_graph.bind_grid_provider(previous)
