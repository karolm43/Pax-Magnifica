"""PAX leaders A: L1Z1X, Sol, Yin, Letnev, Arborec, Xxcha (T-0117, R67 §67.8).

Each PAX card gets one :class:`PaxCardCase`: the same setup and act run once in an official game
and once in a PAX game. The cases drive the real registration path of the content set - the hook
or effect the game uses (``rules_hooks.effect_for`` / the fired event) - and assert the state a
player would see. Unlock predicates get their own tests here (PAX condition vs official).

The PAX texts come from ``assets/data/leaders/black_spectrum.json``; the rulings and fallbacks are
recorded in the ticket's ``## Decisions for review``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from src.core import (
    faction_components,
    leaders,
    rules_hooks,
    timing,
    triggers,
    variants,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    WindowType,
)
from src.core.production import ProductionOrder, order_cost
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, run_pax_case
from tests.test_pax_ruling_coverage import pax_ruling

PAX = variants.BLACK_SPECTRUM
PRIMOR = "primor"  # legendary planet on system 65
JORD = "jord"  # cultural planet on system 01
SYSTEM = "102"
SYSTEM_ID = "65"


# --- Helpers -----------------------------------------------------------------------------------


def _players(state: GameState, faction: str, other: str = "sol") -> None:
    state.players["p1"].faction = faction
    state.players["p2"].faction = other


def _system(state: GameState, position: str = SYSTEM, system_id: str = SYSTEM_ID) -> SystemState:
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
    triggers.fire(state, event, moment, subject=subject, ctx=dict(ctx))


def _offer(state: GameState, label: str) -> Any:
    return next((offer for offer in state.pending_offers if offer.label == label), None)


def _accept(state: GameState, label: str, params: Mapping[str, Any] | None = None) -> None:
    """Resolve a pending optional offer through its own registered hook."""
    offer = _offer(state, label)
    assert offer is not None, [o.label for o in state.pending_offers]
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None
    hook.fn(state, offer.owner_id or offer.player_id, {**offer.ctx, "params": dict(params or {})})
    state.pending_offers = [o for o in state.pending_offers if o.id != offer.id]


def _effect(state: GameState, component: str) -> Any:
    key = f"leaders:{component}"
    effect = rules_hooks.effect_for(key)
    assert effect is not None, key
    return effect


def _key_effects(state: GameState, suffix: str) -> list[Any]:
    return [effect for effect in state.active_effects if effect.key.endswith(suffix)]


# --- l1z1xagent: after a BOMBARDMENT roll destroys ground forces --------------------------------


def _l1z1x_agent_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "l1z1x", "sol")
    state.players["p1"].leader_states = {"l1z1xagent": leaders.UNLOCKED}
    state.players["p2"].cc_reinf = 3
    system = _system(state)
    system.planet_units = {PRIMOR: {"p2": {"infantry": 3}}}
    system.planet_owners = {PRIMOR: "p2"}
    state.invasion = InvasionState(
        position=SYSTEM, attacker="p2", phase=InvasionPhase.BOMBARDMENT, bombarded=True
    )


def _l1z1x_agent_act(game: PaxGame) -> None:
    _fire(
        game.state,
        GameEvent.UNIT_DESTROYED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "base_type": "infantry", "zone": PRIMOR,
             "position": SYSTEM, "count": 1},
    )


def _l1z1x_agent_case() -> PaxCardCase:
    def expect_official(run: PaxRun) -> None:
        assert run.after.pending_offers == []
        assert run.after.players["p1"].leader_states["l1z1xagent"] == leaders.UNLOCKED

    def expect_pax(run: PaxRun) -> None:
        offer = _offer(run.after, "I48S: remove 2 infantry")
        assert offer is not None, [o.label for o in run.after.pending_offers]
        assert run.after.players["p1"].leader_states["l1z1xagent"] == leaders.UNLOCKED

    return PaxCardCase(
        component_key="leaders:l1z1xagent",
        setup=_l1z1x_agent_setup,
        act=_l1z1x_agent_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=lambda run: len(run.after.pending_offers),
        mechanisms=("windows-offers",),
        visible=False,
    )


@pax_ruling("C_leaders/i48s/4")
def test_i48s_pax_removes_two_infantry_and_gains_a_token() -> None:
    """The second decision is the bombarding player's: remove 2 infantry, gain a strategy token."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p2",
        players=_two_players("l1z1x", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"l1z1xagent": leaders.UNLOCKED}
    state.players["p2"].cc_reinf = 3
    system = _system(state)
    system.planet_units = {PRIMOR: {"p2": {"infantry": 3}}}
    system.planet_owners = {PRIMOR: "p2"}
    state.invasion = InvasionState(
        position=SYSTEM, attacker="p2", phase=InvasionPhase.BOMBARDMENT, bombarded=True
    )
    before = state.players["p2"].strategic_cc
    _fire(state, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject="p2",
          ctx={"player": "p2", "base_type": "infantry", "zone": PRIMOR,
               "position": SYSTEM, "count": 1})
    _accept(state, "I48S: remove 2 infantry")
    _accept(state, "I48S: remove your infantry", {"zone": PRIMOR})
    assert state.systems[SYSTEM].planet_units[PRIMOR]["p2"]["infantry"] == 1
    assert state.players["p2"].strategic_cc == before + 1
    assert state.players["p1"].leader_states["l1z1xagent"] == leaders.EXHAUSTED


@pax_ruling("C_leaders/i48s/4")
def test_i48s_pax_offers_without_a_reinforcement_token() -> None:
    """The token is the consequence: no token in reinforcements still lets the player answer."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p2",
        players=_two_players("l1z1x", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"l1z1xagent": leaders.UNLOCKED}
    state.players["p2"].cc_reinf = 0
    state.players["p2"].tactical_cc = 1
    state.players["p2"].strategic_cc = 0
    system = _system(state)
    system.planet_units = {PRIMOR: {"p2": {"infantry": 3}}}
    system.planet_owners = {PRIMOR: "p2"}
    state.invasion = InvasionState(
        position=SYSTEM, attacker="p2", phase=InvasionPhase.BOMBARDMENT, bombarded=True
    )
    _fire(state, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject="p2",
          ctx={"player": "p2", "base_type": "infantry", "zone": PRIMOR,
               "position": SYSTEM, "count": 1})
    _accept(state, "I48S: remove 2 infantry")
    _accept(state, "I48S: remove your infantry", {"zone": PRIMOR, "source": "tactical"})
    assert state.players["p2"].tactical_cc == 0
    assert state.players["p2"].strategic_cc == 1


# --- l1z1xcommander: one dreadnought gets +1 die and +1 to its results ---------------------------


def _l1z1x_commander_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "l1z1x", "sol")
    state.players["p1"].leader_states = {"l1z1xcommander": leaders.UNLOCKED}
    system = _system(state)
    system.space_units = {"p1": {"dreadnought": 1}}


def _l1z1x_commander_act(game: PaxGame) -> None:
    _fire(game.state, GameEvent.COMBAT, Moment.START, subject="p1",
          ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"})
    if _offer(game.state, "2RAM: dreadnought bonus") is not None:
        _accept(game.state, "2RAM: dreadnought bonus")


def _l1z1x_commander_case() -> PaxCardCase:
    def bonus(run: PaxRun) -> frozenset[str]:
        rules_hooks.bind_registry(run.game.registry)
        ctx = {"kind": "space", "base_type": "dreadnought", "position": SYSTEM}
        return rules_hooks.forbidden(rules_hooks.POINT_COMBAT_CHAMPION, run.after, "p1", ctx)

    def expect_official(run: PaxRun) -> None:
        assert bonus(run) == frozenset()

    def expect_pax(run: PaxRun) -> None:
        champion = bonus(run)
        assert len(champion) == 1
        assert next(iter(champion)).startswith("dreadnought|")

    return PaxCardCase(
        component_key="leaders:l1z1xcommander",
        setup=_l1z1x_commander_setup,
        act=_l1z1x_commander_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=lambda run: bonus(run),
        mechanisms=("combat-preview",),
        visible=False,
    )


def test_two_ram_pax_ignores_games_that_prevent_bombardment() -> None:
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(phase=Phase.ACTION, active_player_id="p1",
                      players=_two_players("l1z1x", "sol"), systems={}, rng_seed=1)
    state.players["p1"].leader_states = {"l1z1xcommander": leaders.UNLOCKED}
    assert rules_hooks.permits(
        rules_hooks.POINT_BOMBARDMENT_IGNORES_SHIELD, state, "p1"
    )
    assert rules_hooks.permits(
        rules_hooks.POINT_BOMBARDMENT_PREVENTION_IMMUNE, state, "p1"
    )


# --- solagent: one extra die during the whole ground combat -------------------------------------


def _sol_agent_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "sol", "letnev")
    state.players["p1"].leader_states = {"solagent": leaders.UNLOCKED}
    system = _system(state)
    system.planet_units = {PRIMOR: {"p1": {"infantry": 1}}}
    system.planet_owners = {PRIMOR: "p1"}


def _ground_round(game: PaxGame) -> None:
    state = game.state
    _fire(state, GameEvent.COMBAT_ROUND, Moment.START, subject="p1",
          ctx={"kind": "ground", "position": SYSTEM, "planet": PRIMOR,
               "attacker": "p2", "defender": "p1"})
    _accept(state, "Evelyn DeLouis", {"unit": "p1|infantry"})
    _fire(state, GameEvent.COMBAT_ROUND, Moment.END, subject="p1",
          ctx={"kind": "ground", "position": SYSTEM, "planet": PRIMOR,
               "round": 1, "phase": "combat", "sustained": {}})


def _sol_agent_case() -> PaxCardCase:
    def bonus(run: PaxRun) -> int:
        rules_hooks.bind_registry(run.game.registry)
        return rules_hooks.modify(
            rules_hooks.POINT_COMBAT_BONUS_DICE, run.after, "p1", 0,
            {"kind": "ground", "base_type": "infantry", "position": SYSTEM},
        )

    def expect_official(run: PaxRun) -> None:
        assert bonus(run) == 0  # COMBAT_ROUND ended: the official die is gone

    def expect_pax(run: PaxRun) -> None:
        assert bonus(run) == 1  # "during this combat": still there after the round

    return PaxCardCase(
        component_key="leaders:solagent",
        setup=_sol_agent_setup,
        act=_ground_round,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=lambda run: bonus(run),
        visible=False,
    )


# --- solcommander: transport from command-token systems + extra transaction --------------------


def _sol_commander_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "sol", "letnev")
    state.players["p1"].leader_states = {"solcommander": leaders.UNLOCKED}
    system = _system(state)
    system.planet_units = {PRIMOR: {"p1": {"infantry": 1}}}
    system.planet_owners = {PRIMOR: "p1"}


def _sol_commander_act(game: PaxGame) -> None:
    _fire(game.state, GameEvent.COMBAT, Moment.START, subject="p1",
          ctx={"kind": "ground", "position": SYSTEM, "planet": PRIMOR,
               "attacker": "p2", "defender": "p1"})


def _sol_commander_case() -> PaxCardCase:
    def offers(run: PaxRun) -> int:
        return len(run.after.pending_offers)

    def expect_official(run: PaxRun) -> None:
        assert _offer(run.after, "Claire Gibson: place 1 infantry") is not None

    def expect_pax(run: PaxRun) -> None:
        # The minimal map has no neighbours, so no transaction partner; the official placement
        # does not run under the PAX text (the card's ground-combat clause is gone, T-0117).
        assert _offer(run.after, "Claire Gibson: place 1 infantry") is None

    return PaxCardCase(
        component_key="leaders:solcommander",
        setup=_sol_commander_setup,
        act=_sol_commander_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=offers,
        visible=False,
    )


def test_claire_gibson_pax_transports_from_command_token_systems() -> None:
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(phase=Phase.ACTION, active_player_id="p1",
                      players=_two_players("sol", "letnev"), systems={}, rng_seed=1)
    state.players["p1"].leader_states = {"solcommander": leaders.UNLOCKED}
    point = rules_hooks.POINT_MOVEMENT_TRANSPORT_OWN_CC
    assert rules_hooks.permits(point, state, "p1", {"base_type": "infantry", "zone": "space"})
    assert rules_hooks.permits(
        point, state, "p1", {"base_type": "infantry", "zone": "jord"}
    )
    # Only infantry is exempt; fighters and mechs keep the ordinary transport ban (T-0202).
    assert not rules_hooks.permits(
        point, state, "p1", {"base_type": "fighter", "zone": "space"}
    )
    assert not rules_hooks.permits(
        point, state, "p1", {"base_type": "mech", "zone": "jord"}
    )


# --- yinhero: non-home, non-legendary planets --------------------------------------------------


def _yin_hero_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "yin", "sol")
    state.players["p1"].leader_states = {"yinhero": leaders.UNLOCKED}
    system = _system(state)
    system.planet_units = {PRIMOR: {}}


def _yin_hero_act(game: PaxGame) -> None:
    try:
        _effect(game.state, "yinhero")(
            game.state, game.registry, "p1", {"planet1": f"{SYSTEM}|{PRIMOR}"}
        )
    except ValueError:
        pass  # PAX excludes the legendary planet


def _yin_hero_case() -> PaxCardCase:
    def placed(run: PaxRun) -> bool:
        system = run.after.systems.get(SYSTEM)
        return bool(system is not None and system.planet_units.get(PRIMOR))

    def expect_official(run: PaxRun) -> None:
        assert placed(run) is True  # the official text allows legendary planets

    def expect_pax(run: PaxRun) -> None:
        assert placed(run) is False  # PAX excludes legendary planets

    return PaxCardCase(
        component_key="leaders:yinhero",
        setup=_yin_hero_setup,
        act=_yin_hero_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=placed,
        visible=False,
    )


# --- letnevagent: non-fighter ship, trade goods after the round --------------------------------


@pax_ruling("C_leaders/ggrocuto-rinn/2", "C_leaders/ggrocuto-rinn/3")
def test_ggrocuto_rinn_pax_readies_another_players_planet_in_its_own_system() -> None:
    """PAX Ggrocuto: any exhausted planet (another player's too), removal from that planet's own
    system as well as an adjacent one (F_xxcha: a planet is adjacent to its own system)."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("xxcha", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"xxchaagent": leaders.UNLOCKED}
    state.players["p2"].exhausted_planets = [JORD]
    system = _system(state)
    system.planet_owners = {PRIMOR: "p1", JORD: "p2"}
    system.planet_units = {
        PRIMOR: {"p1": {"infantry": 1}},
        JORD: {"p2": {"infantry": 1}},
    }
    value = f"{SYSTEM}|{JORD}|{SYSTEM}|{PRIMOR}|p1|infantry"
    state, _ = faction_components.play(
        state, registry, "p1", "leader", "xxchaagent", {"planet": value}
    )
    assert JORD not in state.players["p2"].exhausted_planets
    assert state.players["p1"].exhausted_planets == []
    assert state.systems[SYSTEM].planet_units[PRIMOR].get("p1", {}).get("infantry", 0) == 0


@pax_ruling("C_leaders/ggrocuto-rinn/4")
def test_ggrocuto_rinn_pax_removes_a_ground_force_from_space() -> None:
    """The card names a ground force; a transported force in the system's space area counts."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("xxcha", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"xxchaagent": leaders.UNLOCKED}
    state.players["p2"].exhausted_planets = [JORD]
    system = _system(state)
    system.planet_owners = {JORD: "p2"}
    system.space_units = {"p1": {"mech": 1}}
    value = f"{SYSTEM}|{JORD}|{SYSTEM}|space|p1|mech"
    state, _ = faction_components.play(
        state, registry, "p1", "leader", "xxchaagent", {"planet": value}
    )
    assert state.systems[SYSTEM].space_units.get("p1", {}).get("mech", 0) == 0


def _space_combat(state: GameState) -> ActiveCombat:
    _players(state, "letnev", "sol")
    state.players["p1"].leader_states = {"letnevagent": leaders.UNLOCKED}
    system = _system(state)
    system.space_units = {"p1": {"cruiser": 1}, "p2": {"dreadnought": 2}}
    combat = ActiveCombat(kind="space", position=SYSTEM, attacker="p1", defender="p2")
    state.active_combat = combat
    return combat


def _letnev_agent_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _space_combat(state)


def _letnev_agent_act(game: PaxGame) -> None:
    _fire(game.state, GameEvent.COMBAT_ROUND, Moment.START, subject="p2",
          ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"})
    _accept(game.state, "Viscount Unlenn", {"ship": "p2|dreadnought"})
    combat = game.state.active_combat
    assert combat is not None
    combat.log.append({
        "round": 1, "phase": "COMBAT",
        "rolls": {"p2": [{"baseType": "dreadnought", "hits": 1}]},
        "hits": {"p2": 1}, "losses": {}, "sustained": {},
    })
    _fire(game.state, GameEvent.COMBAT_ROUND, Moment.END, subject="p2",
          ctx={"kind": "space", "position": SYSTEM, "round": 1, "phase": "combat"})


def _letnev_agent_case() -> PaxCardCase:
    def trade_goods(run: PaxRun) -> int:
        return run.after.players["p2"].trade_goods

    def expect_official(run: PaxRun) -> None:
        assert trade_goods(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert trade_goods(run) == 2  # ships of that type in the active system

    return PaxCardCase(
        component_key="leaders:letnevagent",
        setup=_letnev_agent_setup,
        act=_letnev_agent_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=trade_goods,
        visible=False,
    )


# --- letnevcommander: trade-good pool on the card ---------------------------------------------


def _letnev_commander_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "letnev", "sol")
    state.players["p1"].leader_states = {"letnevcommander": leaders.UNLOCKED}
    system = _system(state)
    system.space_units = {"p1": {"carrier": 1, "dreadnought": 1}}
    state.active_combat = ActiveCombat(kind="space", position=SYSTEM, attacker="p1",
                                       defender="p2")


def _letnev_commander_act(game: PaxGame) -> None:
    _fire(game.state, GameEvent.COMBAT, Moment.START, subject="p1",
          ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"})
    _fire(game.state, GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, subject="p1",
          ctx={"player": "p1", "base_type": "dreadnought", "count": 1})
    if _offer(game.state, "Rear Admiral Farran: gain trade good") is not None:
        _accept(game.state, "Rear Admiral Farran: gain trade good")


def _letnev_commander_case() -> PaxCardCase:
    def pool(run: PaxRun) -> int:
        return len(_key_effects(run.after, ":pax_pool"))

    def expect_official(run: PaxRun) -> None:
        assert pool(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert pool(run) == 1

    return PaxCardCase(
        component_key="leaders:letnevcommander",
        setup=_letnev_commander_setup,
        act=_letnev_commander_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=pool,
        visible=False,
    )


# --- letnevhero: end of the round, two command tokens -----------------------------------------


def _letnev_hero_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "letnev", "sol")
    state.players["p1"].leader_states = {"letnevhero": leaders.UNLOCKED}
    state.players["p1"].cc_reinf = 2
    state.players["p1"].tactical_cc = 0
    state.players["p1"].fleet_cc = 0
    state.players["p1"].strategic_cc = 0
    system = _system(state)
    system.space_units = {"p1": {"carrier": 1}}


def _letnev_hero_act(game: PaxGame) -> None:
    effect = _effect(game.state, "letnevhero")
    effect(game.state, game.registry, "p1", {})
    _fire(game.state, GameEvent.ROUND, Moment.END, subject="p1",
          ctx={"player": "p1", "round": 1})
    offer = _offer(game.state, "Darktalon Treilla: gain 2 tokens")
    if offer is not None:
        hook = rules_hooks.hook_by_seq(offer.hook_seq)
        assert hook is not None
        hook.fn(game.state, "p1", {**offer.ctx, "params": {"pools": ["fleet", "fleet"]}})
        game.state.pending_offers = [o for o in game.state.pending_offers if o.id != offer.id]


def _letnev_hero_case() -> PaxCardCase:
    def tokens(run: PaxRun) -> int:
        player = run.after.players["p1"]
        return player.tactical_cc + player.fleet_cc + player.strategic_cc

    def expect_official(run: PaxRun) -> None:
        assert tokens(run) == 0

    def expect_pax(run: PaxRun) -> None:
        assert tokens(run) == 2

    return PaxCardCase(
        component_key="leaders:letnevhero",
        setup=_letnev_hero_setup,
        act=_letnev_hero_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=tokens,
        visible=False,
    )


@pax_ruling("C_leaders/darktalon-treilla/4")
def test_darktalon_pays_for_ships_actually_removed() -> None:
    """The trade good is paid in the FLEET_POOL window, not from a predicted excess."""
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("letnev", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"letnevhero": leaders.UNLOCKED}
    state.players["p1"].cc_reinf = 2
    _effect(state, "letnevhero")(state, registry, "p1", {})
    from src.core.hooks.factions import letnev as letnev_hooks

    letnev_hooks.darktalon_treilla_pax_end(state, "p1", {})
    state = timing.open_window(
        state, WindowType.FLEET_POOL, ["p1"], context={"position": SYSTEM}
    )
    _fire(state, GameEvent.UNIT_REMOVED, Moment.AFTER, subject="p1",
          ctx={"player": "p1", "base_type": "cruiser", "zone": "space",
               "position": SYSTEM, "count": 2})
    assert state.players["p1"].trade_goods == 2


@pax_ruling("C_leaders/darktalon-treilla/1")
def test_pax_darktalon_stays_in_play_and_is_purged_at_the_end_of_the_round() -> None:
    """The printed purge is an end-of-round clause, not a cost of the ACTION."""
    from src.core import active_effects

    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players("letnev", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"letnevhero": leaders.UNLOCKED}
    state.players["p1"].cc_reinf = 2
    played, _ = faction_components.play(state, registry, "p1", "leader", "letnevhero")
    # Still near the board, not purged: the limit is lifted to the end of the round.
    assert played.players["p1"].leader_states == {"letnevhero": leaders.UNLOCKED}
    assert active_effects.has_effect(played, "p1", "leaders:letnevhero")
    # The card is in play, not in the play area: a second ACTION this round is refused.
    assert faction_components.block_reason(
        played, registry, "p1", "leader", "letnevhero"
    )
    with pytest.raises(ValueError):
        faction_components.play(played, registry, "p1", "leader", "letnevhero")
    _fire(played, GameEvent.ROUND, Moment.END, subject="p1",
          ctx={"player": "p1", "round": 1})
    _accept(played, "Darktalon Treilla: gain 2 tokens", {"pools": ["fleet", "fleet"]})
    assert played.players["p1"].leader_states == {"letnevhero": leaders.PURGED}


def test_darktalon_shares_its_in_play_key_and_declares_the_round_end_purge() -> None:
    """The gate reads the same key the card adds; BOTH content sets declare the deferred purge."""
    from src.core.game_events import event_point
    from src.core.hooks.factions import letnev as letnev_hooks

    pax = StaticDataRegistry(content_set=variants.PAX)
    official = StaticDataRegistry()
    assert letnev_hooks.HERO_EFFECT == leaders.in_play_key("letnevhero")
    purge_hooks = [h for h in rules_hooks.all_hooks() if h.purges_leader == "letnevhero"]
    assert purge_hooks, "the round-end purge hook must declare purges_leader"
    point = event_point(GameEvent.ROUND, Moment.END)
    # A PAX game keeps its own round-end hook ...
    assert any(
        hook.point == point and rules_hooks.variant_active_for(hook, pax)
        for hook in purge_hooks
    )
    # ... and the official hero now registers the deferred purge too (T-0302).
    assert any(
        hook.point == point and rules_hooks.variant_active_for(hook, official)
        for hook in purge_hooks
    )
    assert leaders._deferred_purge(pax, "letnevhero")  # noqa: SLF001
    assert leaders._deferred_purge(official, "letnevhero")  # noqa: SLF001


# --- arboreccommander: produce 1 unit with cost 1 --------------------------------------------


def _arborec_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "arborec", "sol")
    state.players["p1"].leader_states = {"arboreccommander": leaders.UNLOCKED}
    state.players["p1"].trade_goods = 5
    system = _system(state)
    system.planet_units = {PRIMOR: {"p1": {"spacedock": 1}}}
    system.planet_owners = {PRIMOR: "p1"}


def _arborec_act(game: PaxGame) -> None:
    _fire(game.state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
          ctx={"player": "p2", "position": SYSTEM})
    label = (
        "Dirzuga Rophal: produce 1 unit (cost 1)"
        if game.registry.content_set == variants.PAX
        else "Dirzuga Rophal: produce 1 unit"
    )
    _accept(game.state, label)
    cost = order_cost(
        game.state, game.registry, "p1", [ProductionOrder("cruiser", 1)]
    )
    game.state.players["p1"].trade_goods -= int(cost)


def _arborec_case() -> PaxCardCase:
    def trade_goods(run: PaxRun) -> int:
        return run.after.players["p1"].trade_goods

    def expect_official(run: PaxRun) -> None:
        assert trade_goods(run) == 3  # printed cost 2

    def expect_pax(run: PaxRun) -> None:
        assert trade_goods(run) == 4  # reduced cost 1, still paid

    return PaxCardCase(
        component_key="leaders:arboreccommander",
        setup=_arborec_setup,
        act=_arborec_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=trade_goods,
        visible=False,
    )


# --- xxchaagent: ready any planet, then remove a ground force next door -----------------------


def _xxcha_agent_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "xxcha", "sol")
    state.players["p1"].leader_states = {"xxchaagent": leaders.UNLOCKED}
    state.players["p1"].exhausted_planets = [PRIMOR]
    system = _system(state)
    system.planet_units = {PRIMOR: {}}
    system.planet_owners = {PRIMOR: "p1"}
    other = SystemState(position="103", system_id="01")
    other.planet_units = {"jord": {"p2": {"infantry": 1}}}
    other.planet_owners = {"jord": "p2"}
    state.systems["103"] = other


def _xxcha_agent_act(game: PaxGame) -> None:
    if game.registry.content_set == variants.PAX:
        params = {"planet": f"{SYSTEM}|{PRIMOR}|103|jord|p2|infantry"}
    else:
        params = {"planet": f"{SYSTEM}|{PRIMOR}|none"}
    _effect(game.state, "xxchaagent")(game.state, game.registry, "p1", params)


def _xxcha_agent_case() -> PaxCardCase:
    def jord_infantry(run: PaxRun) -> int:
        return int(
            run.after.systems["103"].planet_units.get("jord", {})
            .get("p2", {}).get("infantry", 0)
        )

    def expect_official(run: PaxRun) -> None:
        assert jord_infantry(run) == 1  # official removes only on the readied planet
        assert PRIMOR not in run.after.players["p1"].exhausted_planets

    def expect_pax(run: PaxRun) -> None:
        assert jord_infantry(run) == 0  # PAX removes a ground force in an adjacent system
        assert PRIMOR not in run.after.players["p1"].exhausted_planets

    return PaxCardCase(
        component_key="leaders:xxchaagent",
        setup=_xxcha_agent_setup,
        act=_xxcha_agent_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=jord_infantry,
        visible=False,
    )


# --- xxchacommander: coexistence move after a planet is readied -------------------------------


def _xxcha_commander_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    _players(state, "xxcha", "sol")
    state.players["p1"].leader_states = {"xxchacommander": leaders.UNLOCKED}
    system = _system(state)
    system.planet_units = {PRIMOR: {"p1": {"infantry": 1}}}
    system.planet_owners = {PRIMOR: "p1"}
    other = SystemState(position="103", system_id="01")
    other.planet_units = {"jord": {"p2": {"infantry": 1}}}
    other.planet_owners = {"jord": "p2"}
    state.systems["103"] = other


def _xxcha_commander_act(game: PaxGame) -> None:
    _fire(game.state, GameEvent.COMPONENT_READIED, Moment.WHEN, subject="p1",
          ctx={"player": "p1", "planets": [PRIMOR], "component": "planets",
               "phase": "action"})
    offer = _offer(game.state, "Elder Qanoj: move into coexistence")
    if offer is not None:
        _accept(game.state, "Elder Qanoj: move into coexistence",
                {"move": f"{SYSTEM}|{PRIMOR}|infantry|103|jord"})


def _xxcha_commander_case() -> PaxCardCase:
    def coexisting(run: PaxRun) -> bool:
        return "p1" in run.after.systems["103"].coexisting.get("jord", [])

    def expect_official(run: PaxRun) -> None:
        assert coexisting(run) is False

    def expect_pax(run: PaxRun) -> None:
        assert coexisting(run) is True

    return PaxCardCase(
        component_key="leaders:xxchacommander",
        setup=_xxcha_commander_setup,
        act=_xxcha_commander_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=coexisting,
        visible=False,
    )


# --- The cases ---------------------------------------------------------------------------------


def _two_players(faction: str, other: str) -> dict[str, Any]:
    from src.core.game_state import PlayerState

    return {
        "p1": PlayerState(player_id="p1", color="red", faction=faction),
        "p2": PlayerState(player_id="p2", color="blue", faction=other),
    }


CASES = pytest.mark.parametrize(
    "case",
    [
        _l1z1x_agent_case,
        _l1z1x_commander_case,
        _sol_agent_case,
        _sol_commander_case,
        _yin_hero_case,
        _letnev_agent_case,
        _letnev_commander_case,
        _letnev_hero_case,
        _arborec_case,
        _xxcha_agent_case,
        _xxcha_commander_case,
    ],
)


@CASES
def test_pax_leader_card(
    case: Any, registry: StaticDataRegistry, pax_registry: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.core.hooks.factions import xxcha

    prepared = case()
    if prepared.component_key.startswith("leaders:xxcha"):
        monkeypatch.setattr(xxcha, "neighbors", lambda _state, _grid, _position: {"103"})
    run_pax_case(prepared, official=registry, pax=pax_registry)


# --- Unlocks -----------------------------------------------------------------------------------


def _commander_state(faction: str) -> GameState:
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players(faction, "sol"), systems={}, rng_seed=1,
    )
    return state


def test_pax_commander_unlocks_follow_the_pax_printed_condition(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    # l1z1x: 2+2 dreadnoughts satisfies the official condition but not the PAX one.
    state = _commander_state("l1z1x")
    for position in ("101", "102"):
        system = SystemState(position=position, system_id=position)
        system.space_units = {"p1": {"dreadnought": 2}}
        state.systems[position] = system
    pax_fn = leaders.unlock_predicate(pax_registry, "l1z1xcommander")
    official_fn = leaders.unlock_predicate(registry, "l1z1xcommander")
    assert pax_fn is not None and official_fn is not None
    assert pax_fn(state, pax_registry, "p1") is False
    assert official_fn(state, registry, "p1") is True

    # Muaat: 2 war suns on the board (state, not the produce event).
    muaat = _commander_state("muaat")
    system = SystemState(position="101", system_id="101")
    system.space_units = {"p1": {"warsun": 2}}
    muaat.systems["101"] = system
    muaat_fn = leaders.unlock_predicate(pax_registry, "muaatcommander")
    assert muaat_fn is not None and muaat_fn(muaat, pax_registry, "p1") is True

    # Creuss: non-delta wormholes, not alpha/beta only.
    ghost = leaders.unlock_predicate(pax_registry, "ghostcommander")
    assert ghost is not None
    assert ghost is not leaders.unlock_predicate(registry, "ghostcommander")

    def ghost_state(system_id: str, *, token: str | None = None) -> GameState:
        state = _commander_state("ghost")
        system = SystemState(position="101", system_id=system_id)
        system.space_units = {"p1": {"cruiser": 1}}
        if token is not None:
            system.wormhole_tokens = [token]
        state.systems["101"] = system
        return state

    # Delta-only: the official alpha/beta test and the PAX non-delta test both fail.
    delta = ghost_state("17")
    assert ghost(delta, pax_registry, "p1") is False
    # Gamma tokens count for PAX even on tiles with no printed non-delta wormhole.
    token = ghost_state("01", token="GAMMA")
    for position in ("101", "102", "103"):
        system = SystemState(position=position, system_id="01")
        system.space_units = {"p1": {"cruiser": 1}}
        system.wormhole_tokens = ["GAMMA"]
        token.systems[position] = system
    assert ghost(token, pax_registry, "p1") is True


@pytest.mark.parametrize(
    "leader_id",
    [
        "l1z1xagent", "l1z1xcommander", "solagent", "solcommander", "yinhero",
        "letnevagent", "letnevcommander", "letnevhero", "arboreccommander", "xxchaagent",
        "xxchacommander",
    ],
)
def test_every_pax_leader_has_a_registration(
    leader_id: str, pax_registry: StaticDataRegistry
) -> None:
    key = f"leaders:{leader_id}"
    assert variants.pax_component_status(pax_registry, key) in {
        variants.PAX_STATUS_CODED, variants.PAX_STATUS_PARTIAL
    }


# --- T-0374: body-checked @pax_ruling tests for the C_leaders todo range -----------------------
#
# Every test below runs on the PAX content set through the real core path (fired events,
# registered hooks/effects, central production/transaction functions) and asserts the clause
# of the cited point, including its negative half where the point has one.


def _pax_bound() -> StaticDataRegistry:
    registry = StaticDataRegistry(content_set=variants.PAX)
    rules_hooks.bind_registry(registry)
    return registry


def _pax_state(faction: str, other: str = "sol") -> GameState:
    return GameState(
        phase=Phase.ACTION, active_player_id="p1",
        players=_two_players(faction, other), systems={}, rng_seed=1,
    )


@pax_ruling("C_leaders/leaders/3")
def test_pax_leader_types_keep_their_ordinary_rules() -> None:
    """Agent starts readied and readies again; a commander is never exhausted; a hero is purged."""
    from src.core import exhaust

    registry = _pax_bound()
    sol = _pax_state("sol", "letnev")
    # An agent starts readied (no leader_states entry needed).
    assert leaders.default_state(registry, "solagent") == leaders.UNLOCKED
    assert leaders.state_of(sol, registry, "p1", "solagent") == leaders.UNLOCKED
    assert leaders.usage_cost(registry, "solagent") == "exhaust"
    leaders.pay_usage(sol, registry, "p1", "solagent")
    assert sol.players["p1"].leader_states["solagent"] == leaders.EXHAUSTED
    # The status phase readies leaders through this central function (status_phase.py).
    exhaust.ready_all_leaders(sol, "p1")
    assert sol.players["p1"].leader_states["solagent"] == leaders.UNLOCKED
    # A commander cannot be exhausted: its use carries no exhaust cost.
    sol.players["p1"].leader_states = {"solcommander": leaders.UNLOCKED}
    assert leaders.usage_cost(registry, "solcommander") is None
    leaders.pay_usage(sol, registry, "p1", "solcommander")
    assert sol.players["p1"].leader_states["solcommander"] == leaders.UNLOCKED
    # A hero is purged after its abilities resolve (the PAX Dannel text has no later purge).
    yin = _pax_state("yin")
    yin.players["p1"].leader_states = {"yinhero": leaders.UNLOCKED}
    assert leaders.usage_cost(registry, "yinhero") == "purge"
    leaders.pay_usage(yin, registry, "p1", "yinhero")
    assert yin.players["p1"].leader_states["yinhero"] == leaders.PURGED


@pax_ruling("C_leaders/leaders/2")
def test_pax_alliance_gives_holder_and_owner_the_pax_commander() -> None:
    """The Alliance grants the owner's PAX commander to the holder; the owner keeps it too."""
    import json
    from pathlib import Path

    from src.core import promissory_notes
    from src.core.hooks import promissory_generic

    registry = _pax_bound()
    official = StaticDataRegistry()
    state = GameState(players={
        "p1": PlayerState(player_id="p1", color="red", faction="letnev"),
        "p2": PlayerState(player_id="p2", color="blue", faction="hacan"),
    })
    promissory_notes.set_hand(state, "p1", ["red_an"])
    promissory_notes.transfer(state, "p1", "p2", "red_an")
    # Locked commander: the note grants nothing to holder or owner.
    source = rules_hooks.HookSource(rules_hooks.SOURCE_LEADER, "letnevcommander")
    assert promissory_generic.alliance_commanders(state, "p2") == []
    assert source not in rules_hooks.owned_sources(state, "p2")
    assert source not in rules_hooks.owned_sources(state, "p1")
    state.players["p1"].leader_states = {"letnevcommander": leaders.UNLOCKED}
    # Unlocked: the holder gains the PAX commander and the owner keeps it.
    assert promissory_generic.alliance_commanders(state, "p2") == ["letnevcommander"]
    assert source in rules_hooks.owned_sources(state, "p2")
    assert source in rules_hooks.owned_sources(state, "p1")
    # The granted commander is the PAX card, not the official one.
    raw: Any = json.loads(
        Path("assets/data/leaders/black_spectrum.json").read_text(encoding="utf-8")
    )
    bsp = {entry["id"]: entry for entry in raw}["bsp_letnevcommander"]
    assert registry.leaders["letnevcommander"].ability_text == bsp["abilityText"]
    assert registry.leaders["letnevcommander"].ability_text != (
        official.leaders["letnevcommander"].ability_text
    )


@pax_ruling("C_leaders/leaders/1")
def test_pax_unlocks_follow_the_printed_pax_condition() -> None:
    """Commander: the official condition does not run in PAX. Hero: the printed condition does."""
    registry = _pax_bound()
    official = StaticDataRegistry()
    # Commander half (2RAM): 4 dreadnoughts in 2 systems satisfies the official
    # condition but not the PAX one printed on the card.
    state = _pax_state("l1z1x")
    for position in ("101", "102"):
        system = SystemState(position=position, system_id=position)
        system.space_units = {"p1": {"dreadnought": 2}}
        state.systems[position] = system
    rules_hooks.bind_registry(registry)
    assert "l1z1xcommander" not in leaders.refresh_unlocks(state, registry)
    assert leaders.state_of(state, registry, "p1", "l1z1xcommander") == leaders.LOCKED
    rules_hooks.bind_registry(official)
    assert "l1z1xcommander" in leaders.refresh_unlocks(state, official)
    # Hero half (Dannel): the PAX card prints "Have 3 scored objectives."
    rules_hooks.bind_registry(registry)
    assert registry.leaders["yinhero"].unlock_condition == "Have 3 scored objectives."
    heroes = _pax_state("yin")
    heroes.players["p1"].leader_states = {"yinhero": leaders.LOCKED}
    heroes.players["p1"].scored_secrets = ["a", "b"]
    assert "yinhero" not in leaders.refresh_unlocks(heroes, registry)
    assert heroes.players["p1"].leader_states["yinhero"] == leaders.LOCKED
    heroes.players["p1"].scored_secrets = ["a", "b", "c"]
    assert "yinhero" in leaders.refresh_unlocks(heroes, registry)
    assert heroes.players["p1"].leader_states["yinhero"] == leaders.UNLOCKED


def _i48s_state(*, space: int = 1, planet: int = 3) -> GameState:
    _pax_bound()
    state = GameState(
        phase=Phase.ACTION, active_player_id="p2",
        players=_two_players("l1z1x", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"l1z1xagent": leaders.UNLOCKED}
    state.players["p2"].cc_reinf = 3
    system = _system(state)
    system.planet_units = {PRIMOR: {"p2": {"infantry": planet}}}
    system.planet_owners = {PRIMOR: "p2"}
    system.space_units = {"p2": {"infantry": space}} if space else {}
    state.invasion = InvasionState(
        position=SYSTEM, attacker="p2", phase=InvasionPhase.BOMBARDMENT, bombarded=True
    )
    return state


def _i48s_fire(state: GameState, **ctx: Any) -> None:
    base: dict[str, Any] = {
        "player": "p2", "base_type": "infantry", "zone": PRIMOR,
        "position": SYSTEM, "count": 1,
    }
    base.update(ctx)
    _fire(state, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject="p2", ctx=base)


@pax_ruling("C_leaders/i48s/1")
def test_i48s_trigger_is_one_destructive_bombardment_roll_in_the_system() -> None:
    state = _i48s_state()
    _i48s_fire(state)
    assert [offer.label for offer in state.pending_offers] == ["I48S: remove 2 infantry"]
    # One completed roll: a second destroyed-force event of the same roll is not re-offered.
    _i48s_fire(state)
    assert [offer.label for offer in state.pending_offers] == ["I48S: remove 2 infantry"]
    # Negative halves: wrong system, space area, no destruction, not the bombardment step.
    for ctx in ({"position": "103"}, {"zone": "space"}, {"count": 0}):
        other = _i48s_state()
        _i48s_fire(other, **ctx)
        assert _offer(other, "I48S: remove 2 infantry") is None, ctx
    committing = _i48s_state()
    assert committing.invasion is not None
    committing.invasion.phase = InvasionPhase.COMMIT
    _i48s_fire(committing)
    assert _offer(committing, "I48S: remove 2 infantry") is None


@pax_ruling("C_leaders/i48s/2")
def test_i48s_takes_both_infantry_from_one_area() -> None:
    # Planet area: a split (space has only 1) cannot supply the pair.
    state = _i48s_state(space=1, planet=2)
    _i48s_fire(state)
    _accept(state, "I48S: remove 2 infantry")
    with pytest.raises(ValueError, match="at least 2"):
        _accept(state, "I48S: remove your infantry", {"zone": "space"})
    state = _i48s_state(space=1, planet=2)
    _i48s_fire(state)
    _accept(state, "I48S: remove 2 infantry")
    _accept(state, "I48S: remove your infantry", {"zone": PRIMOR})
    assert state.systems[SYSTEM].planet_units[PRIMOR].get("p2", {}).get("infantry", 0) == 0
    assert state.systems[SYSTEM].space_units["p2"]["infantry"] == 1
    # Space area: symmetric, the planet stack is untouched.
    state = _i48s_state(space=2, planet=1)
    _i48s_fire(state)
    _accept(state, "I48S: remove 2 infantry")
    _accept(state, "I48S: remove your infantry", {"zone": "space"})
    assert state.systems[SYSTEM].space_units.get("p2", {}).get("infantry", 0) == 0
    assert state.systems[SYSTEM].planet_units[PRIMOR]["p2"]["infantry"] == 1


@pax_ruling("C_leaders/i48s/3")
def test_i48s_bombarding_player_makes_both_decisions() -> None:
    state = _i48s_state()
    _i48s_fire(state)
    _accept(state, "I48S: remove 2 infantry")
    offer = _offer(state, "I48S: remove your infantry")
    assert offer is not None
    # The second decision belongs to the bombarding player (p2), not the agent owner (p1).
    assert offer.player_id == "p2"
    assert offer.ctx.get("target") == "p2"
    before = state.players["p2"].strategic_cc
    _accept(state, "I48S: remove your infantry", {"zone": "none"})
    # Declining is the bombarding player's "whether": nothing is removed, no token gained.
    assert state.systems[SYSTEM].planet_units[PRIMOR]["p2"]["infantry"] == 3
    assert state.players["p2"].strategic_cc == before
    assert state.players["p1"].leader_states["l1z1xagent"] == leaders.EXHAUSTED


@pax_ruling("C_leaders/2ram/1")
def test_two_ram_pax_does_not_strip_planetary_shield() -> None:
    """Defenders keep PLANETARY SHIELD (Magen still works); only the bombardment ignores it."""
    from src.core import invasion

    registry = _pax_bound()
    state = _pax_state("l1z1x")
    state.players["p1"].leader_states = {"l1z1xcommander": leaders.UNLOCKED}
    system = _system(state)
    system.planet_owners = {PRIMOR: "p2"}
    system.planet_units = {PRIMOR: {"p2": {"pds": 1, "infantry": 1}}}
    system.space_units = {"p1": {"dreadnought": 1}}
    assert registry.leaders["l1z1xcommander"] is not None
    assert rules_hooks.permits(
        rules_hooks.POINT_BOMBARDMENT_IGNORES_SHIELD, state, "p1"
    )
    # The shield itself is untouched: still present and active for its owner.
    assert invasion.planet_shield(state, registry, SYSTEM, PRIMOR, exclude="p1") == (
        True,
        True,
    )
    assert not rules_hooks.permits(
        rules_hooks.POINT_STRIPS_PLANETARY_SHIELD, state, "p1", {"position": SYSTEM}
    )


@pax_ruling("C_leaders/2ram/2")
def test_two_ram_pax_bombardment_cannot_be_prevented() -> None:
    """A law banning bombardment and a unit effect blocking it (Entropic Scar) both fail."""
    from src.core.invasion_bombard import bombard_targets, local_bombard_groups

    _pax_bound()

    def invasion_state(system_id: str, planet: str, *, unlocked: bool) -> GameState:
        state = _pax_state("l1z1x")
        if unlocked:
            state.players["p1"].leader_states = {"l1z1xcommander": leaders.UNLOCKED}
        system = SystemState(
            position=SYSTEM, system_id=system_id,
            planet_owners={planet: "p2"},
            planet_units={planet: {"p2": {"infantry": 1}}},
            space_units={"p1": {"dreadnought": 1}},
        )
        state.systems[SYSTEM] = system
        state.invasion = InvasionState(
            position=SYSTEM, attacker="p1", phase=InvasionPhase.BOMBARDMENT
        )
        return state

    # Entropic Scar blocks unit abilities in the system: no bombardment groups without 2RAM.
    scarred = invasion_state("116", "lemox", unlocked=False)
    assert local_bombard_groups(scarred, _pax_bound()) == []
    scarred = invasion_state("116", "lemox", unlocked=True)
    assert [g.base_type for g in local_bombard_groups(scarred, _pax_bound())] == [
        "dreadnought"
    ]
    # Conventions of War (For) bans bombardment on cultural planets: Primor is one.
    lawful = invasion_state(SYSTEM_ID, PRIMOR, unlocked=False)
    lawful.decks.agenda_laws = {"conventions": "for"}
    assert rules_hooks.forbidden(
        rules_hooks.POINT_BOMBARDMENT_FORBIDDEN_TRAITS, lawful, "p1"
    ) == frozenset({"cultural"})
    assert bombard_targets(lawful, _pax_bound()) == []
    lawful = invasion_state(SYSTEM_ID, PRIMOR, unlocked=True)
    lawful.decks.agenda_laws = {"conventions": "for"}
    assert bombard_targets(lawful, _pax_bound()) == [PRIMOR]


@pax_ruling("C_leaders/2ram/3", "C_leaders/2ram/5")
def test_two_ram_pax_bonus_needs_planets_at_least_dreadnoughts() -> None:
    """Every planet in the system counts (whoever owns it); fewer planets than dreadnoughts: no."""
    registry = _pax_bound()
    tile = registry.systems["27"]  # two planets
    planets = list(tile.planets)
    assert len(planets) == 2

    def combat_state(dreadnoughts: int, *, kind: str = "space") -> GameState:
        state = _pax_state("l1z1x")
        state.players["p1"].leader_states = {"l1z1xcommander": leaders.UNLOCKED}
        system = _system(state, system_id="27")
        system.space_units = {"p1": {"dreadnought": dreadnoughts}}
        # Mixed ownership still counts: the number is every planet in the system.
        system.planet_owners = {planets[0]: "p1", planets[1]: "p2"}
        _fire(
            state, GameEvent.COMBAT, Moment.START, subject="p1",
            ctx={"kind": kind, "position": SYSTEM, "attacker": "p1", "defender": "p2"},
        )
        return state

    # 2 planets >= 2 dreadnoughts: the offer opens at the start of the space combat.
    state = combat_state(2)
    assert _offer(state, "2RAM: dreadnought bonus") is not None
    _accept(state, "2RAM: dreadnought bonus")
    champion = rules_hooks.forbidden(
        rules_hooks.POINT_COMBAT_CHAMPION, state, "p1",
        {"kind": "space", "base_type": "dreadnought", "position": SYSTEM},
    )
    assert len(champion) == 1
    entry = next(iter(champion)).split("|")
    assert entry[0] == "dreadnought"
    # 2 planets < 3 dreadnoughts, and ground combats never trigger it.
    assert _offer(combat_state(3), "2RAM: dreadnought bonus") is None
    assert _offer(combat_state(2, kind="ground"), "2RAM: dreadnought bonus") is None


@pax_ruling("C_leaders/2ram/4")
def test_two_ram_pax_extra_die_also_gets_the_plus_one() -> None:
    """The +1 belongs to the chosen dreadnought: its extra die gets +1 too (battle grouping)."""
    from src.core import battle
    from src.core.battle_units import combat_units
    from src.core.state_grid import grid_from_state

    registry = _pax_bound()
    state = _pax_state("l1z1x")
    state.players["p1"].leader_states = {"l1z1xcommander": leaders.UNLOCKED}
    system = _system(state)
    system.space_units = {"p1": {"dreadnought": 1}}
    _fire(
        state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    _accept(state, "2RAM: dreadnought bonus")
    units = combat_units(
        state, grid_from_state(state, registry), registry,
        kind="space", position=SYSTEM, planet=None, player_id="p1",
    )
    dread = next(unit for unit in units if unit.base_type == "dreadnought")
    assert dread.champion_dice == 2  # the printed die plus the extra one
    assert dread.champion_hits_on == dread.base_hits_on - 1  # +1 to its results
    # The second die (the extra one) carries the same +1.
    assert battle._dice_bonus(dread, dread.champion_dice) == [1, 1]  # noqa: SLF001


@pax_ruling("C_leaders/2ram/6")
def test_two_ram_pax_unlock_needs_dreadnoughts_in_four_systems() -> None:
    registry = _pax_bound()
    predicate = leaders.unlock_predicate(registry, "l1z1xcommander")
    assert predicate is not None

    def state_with(counts: list[int]) -> GameState:
        state = _pax_state("l1z1x")
        for index, count in enumerate(counts):
            system = SystemState(position=f"10{index}", system_id="65")
            system.space_units = {"p1": {"dreadnought": count}}
            state.systems[f"10{index}"] = system
        return state

    # Four dreadnoughts anywhere is the official condition, not the PAX one.
    assert predicate(state_with([4]), registry, "p1") is False
    assert predicate(state_with([2, 1, 1]), registry, "p1") is False
    assert predicate(state_with([1, 1, 1, 1]), registry, "p1") is True


def _evelyn_state() -> GameState:
    _pax_bound()
    state = GameState(
        phase=Phase.ACTION, active_player_id="p2",
        players=_two_players("sol", "l1z1x"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"solagent": leaders.UNLOCKED}
    system = _system(state)
    system.planet_units = {PRIMOR: {"p1": {"infantry": 1}, "p2": {"mech": 1}}}
    system.planet_owners = {PRIMOR: "p1"}
    system.space_units = {"p1": {"dreadnought": 1}}
    return state


def _evelyn_round_start(state: GameState) -> None:
    _fire(
        state, GameEvent.COMBAT_ROUND, Moment.START, subject="p1",
        ctx={"kind": "ground", "position": SYSTEM, "planet": PRIMOR,
             "attacker": "p2", "defender": "p1"},
    )


@pax_ruling("C_leaders/evelyn-delouis/1")
def test_evelyn_pax_never_adds_a_bombardment_die() -> None:
    """Combat rolls only: the Annihilator's Bombardment dice stay exactly as printed."""
    from src.core.invasion_bombard import bombardment_units

    registry = _pax_bound()
    state = _evelyn_state()

    def dice(player: str) -> list[tuple[str, int]]:
        return [
            (g.base_type, g.dice_per_unit)
            for g in bombardment_units(state, registry, player, SYSTEM)
        ]

    mech_before = dice("p2")
    dread_before = dice("p1")
    _evelyn_round_start(state)
    _accept(state, "Evelyn DeLouis", {"unit": "p2|mech"})
    # The combat-roll bonus applies to the chosen mech...
    assert rules_hooks.modify(
        rules_hooks.POINT_COMBAT_BONUS_DICE, state, "p2", 0,
        {"kind": "ground", "base_type": "mech", "position": SYSTEM},
    ) == 1
    assert rules_hooks.modify(
        rules_hooks.POINT_COMBAT_BONUS_DICE, state, "p2", 0,
        {"kind": "bombardment", "base_type": "mech", "position": SYSTEM},
    ) == 0
    # ...but no Bombardment group gains a die from it.
    assert dice("p2") == mech_before
    assert dice("p1") == dread_before


@pax_ruling("C_leaders/evelyn-delouis/2")
def test_evelyn_pax_exhausts_once_and_the_die_lasts_the_combat() -> None:
    _pax_bound()
    state = _evelyn_state()
    ctx = {"kind": "ground", "base_type": "infantry", "position": SYSTEM}
    _evelyn_round_start(state)
    _accept(state, "Evelyn DeLouis", {"unit": "p1|infantry"})
    assert state.players["p1"].leader_states["solagent"] == leaders.EXHAUSTED
    assert rules_hooks.modify(rules_hooks.POINT_COMBAT_BONUS_DICE, state, "p1", 0, ctx) == 1
    # Round 1 ends: a round-scoped die would expire here; the PAX die must not.
    _fire(
        state, GameEvent.COMBAT_ROUND, Moment.END, subject="p1",
        ctx={"kind": "ground", "position": SYSTEM, "planet": PRIMOR,
             "round": 1, "phase": "combat", "sustained": {}},
    )
    assert rules_hooks.modify(rules_hooks.POINT_COMBAT_BONUS_DICE, state, "p1", 0, ctx) == 1
    # Round 2 of the same combat: the card is already exhausted, no second offer...
    _evelyn_round_start(state)
    assert _offer(state, "Evelyn DeLouis") is None
    # ...and the chosen force keeps the extra die ("during this combat").
    assert rules_hooks.modify(rules_hooks.POINT_COMBAT_BONUS_DICE, state, "p1", 0, ctx) == 1


@pax_ruling("C_leaders/claire-gibson/4")
def test_claire_gibson_pax_defender_extra_transaction() -> None:
    """As defender she transacts during the attacker's turn, past the one-per-turn limit."""
    from src.core import transaction
    from src.core.hex_grid import HexGrid

    _pax_bound()

    def combat_state(*, defender: str) -> GameState:
        state = GameState(
            phase=Phase.ACTION, active_player_id="p2",
            players=_two_players("sol", "letnev"), systems={}, rng_seed=1,
        )
        state.players["p1"].leader_states = {"solcommander": leaders.UNLOCKED}
        state.players["p1"].trade_goods = 3
        system = _system(state)
        system.planet_units = {PRIMOR: {"p1": {"infantry": 1}, "p2": {"infantry": 1}}}
        system.planet_owners = {PRIMOR: "p1"}
        attacker = "p2" if defender == "p1" else "p1"
        _fire(
            state, GameEvent.COMBAT, Moment.START, subject=defender,
            ctx={"kind": "space", "position": SYSTEM, "attacker": attacker,
                 "defender": defender},
        )
        return state

    state = combat_state(defender="p1")
    give = transaction.TransactionSide(trade_goods=1)
    receive = transaction.TransactionSide()
    with pytest.raises(ValueError, match="not p1's turn"):
        transaction.validate_transaction(state, HexGrid(), "p2", give, receive, "p1")
    _accept(state, "Claire Gibson: extra transaction", {"neighbor": "p2"})
    assert transaction.granted_pair(state, "p1", "p2")
    # Even with the pair already transacted this turn, the grant lets this one through.
    state.players["p2"].transacted_with = ["p1"]
    assert transaction.validate_transaction(
        state, HexGrid(), "p2", give, receive, "p1"
    ) == "p1"
    # As the attacker she gets no such offer.
    attacking = combat_state(defender="p2")
    assert _offer(attacking, "Claire Gibson: extra transaction") is None


def _yin_pax_state() -> tuple[GameState, str, str]:
    """Yin (p1, hero unlocked) with the two ordinary planets of tiles 20/21 on the board."""
    registry = _pax_bound()
    a = registry.systems["20"].planets[0]
    b = registry.systems["21"].planets[0]
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="black", faction="yin"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            "000": SystemState(position="000", system_id="18"),
            "101": SystemState(position="101", system_id="20", planet_owners={a: "p1"}),
            "102": SystemState(position="102", system_id="21"),
            "103": SystemState(position="103", system_id="03"),
        },
        rng_seed=1,
    )
    state.players["p1"].controlled_planets = [a]
    state.players["p1"].leader_states = {"yinhero": leaders.UNLOCKED}
    state.players["p1"].trade_goods = 4
    return state, a, b


def _yin_pax_effect(state: GameState, registry: StaticDataRegistry, params: Any) -> None:
    effect = rules_hooks.effect_for("leaders:yinhero")
    assert effect is not None
    effect(state, registry, "p1", dict(params))


@pax_ruling("C_leaders/dannel-of-the-tenth/1")
def test_pax_dannel_all_three_on_one_planet_or_split() -> None:
    registry = _pax_bound()
    state, _a, b = _yin_pax_state()
    _yin_pax_effect(state, registry, {
        "planet1": f"102|{b}", "planet2": f"102|{b}", "planet3": f"102|{b}",
    })
    assert state.systems["102"].planet_units[b]["p1"]["infantry"] == 3
    state, a, b = _yin_pax_state()
    _yin_pax_effect(state, registry, {
        "planet1": f"101|{a}", "planet2": f"102|{b}", "planet3": f"102|{b}",
    })
    assert state.systems["101"].planet_units[a]["p1"]["infantry"] == 1
    assert state.systems["102"].planet_units[b]["p1"]["infantry"] == 2


@pax_ruling("C_leaders/dannel-of-the-tenth/2")
def test_pax_dannel_opens_at_commit_and_skips_other_tactical_steps() -> None:
    """The component invasion walks Commit -> Ground Combat -> Establish Control only.

    (When a defender PDS shoots, the Space Cannon Defense step sits between Commit and
    Ground Combat - that PAX carve-out is point C_leaders/dannel-of-the-tenth/9.)
    """
    from src.core import invasion
    from src.core.state_grid import grid_from_state

    registry = _pax_bound()
    state, _a, b = _yin_pax_state()
    state.systems["102"].planet_owners = {b: "p2"}
    state.systems["102"].planet_units = {b: {"p2": {"infantry": 1}}}
    _yin_pax_effect(state, registry, {
        "planet1": f"102|{b}", "planet2": "none", "planet3": "none",
    })
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.COMMIT
    assert state.invasion.source == "leaders:yinhero"
    assert state.tactical_step is None
    grid = grid_from_state(state, registry)
    state = invasion.advance(state, grid, registry)
    assert state.invasion is not None
    # No PDS shooters here, so the next step is Ground Combat - never Bombardment.
    assert state.invasion.phase is InvasionPhase.GROUND_COMBAT
    # An undefended planet goes Commit -> Establish Control and changes owner.
    state, _a, b = _yin_pax_state()
    state.systems["102"].planet_owners = {b: "p2"}
    _yin_pax_effect(state, registry, {
        "planet1": f"102|{b}", "planet2": "none", "planet3": "none",
    })
    state = invasion.advance(state, grid_from_state(state, registry), registry)
    assert state.invasion is not None
    assert state.invasion.phase is InvasionPhase.ESTABLISH
    assert state.systems["102"].planet_owners[b] == "p1"


@pax_ruling("C_leaders/dannel-of-the-tenth/3")
def test_pax_dannel_commits_every_infantry_before_any_combat() -> None:
    from src.core import invasion

    registry = _pax_bound()
    state, a, b = _yin_pax_state()
    state.systems["102"].planet_owners = {b: "p2"}
    state.systems["102"].planet_units = {b: {"p2": {"infantry": 1}}}
    state.systems["102"].space_units = {"p1": {"infantry": 2}}
    _yin_pax_effect(state, registry, {
        "planet1": f"101|{a}", "planet2": f"102|{b}", "planet3": "none",
    })
    # Both systems already hold the committed infantry; the queue still waits at the first.
    assert state.invasion is not None and state.invasion.position == "101"
    assert state.systems["102"].planet_units[b]["p1"]["infantry"] == 1
    assert state.active_combat is None
    # Only reinforcements may be committed: the orbital infantry stay, and a further
    # commit during the window is refused.
    assert state.systems["102"].space_units["p1"]["infantry"] == 2
    with pytest.raises(ValueError, match="cannot be committed"):
        invasion.commit_ground_forces(state, registry, {b: {"infantry": 1}})


@pax_ruling("C_leaders/dannel-of-the-tenth/4")
def test_pax_dannel_indoctrination_and_mech_deploy_in_these_combats() -> None:
    from src.core.hooks.factions import yin

    registry = _pax_bound()
    state, _a, b = _yin_pax_state()
    state.systems["102"].planet_owners = {b: "p2"}
    state.systems["102"].planet_units = {b: {"p2": {"infantry": 2}}}
    _yin_pax_effect(state, registry, {
        "planet1": f"102|{b}", "planet2": "none", "planet3": "none",
    })
    combat = ActiveCombat(kind="ground", position="102", planet=b, attacker="p1", defender="p2")
    state.active_combat = combat
    # Both replacement kinds are on the table in this combat, mech deploy included.
    assert {"infantry", "mech"} <= set(yin._indoctrination_types(state, "p1", combat))  # noqa: SLF001
    _fire(
        state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "ground", "position": "102", "planet": b,
             "attacker": "p1", "defender": "p2"},
    )
    _accept(state, "Indoctrination", {"unit": "mech", "planets": [], "trade_goods": 3})
    units = state.systems["102"].planet_units[b]
    assert units["p2"]["infantry"] == 1
    assert units["p1"]["mech"] == 1
    assert state.players["p1"].trade_goods == 1  # 4 - 3 influence paid for the mech


@pax_ruling("C_leaders/dannel-of-the-tenth/5")
def test_pax_dannel_does_not_activate_the_systems() -> None:
    registry = _pax_bound()
    state, _a, b = _yin_pax_state()
    tokens_before = state.players["p1"].tactical_cc
    _yin_pax_effect(state, registry, {
        "planet1": f"102|{b}", "planet2": "none", "planet3": "none",
    })
    assert state.active_system is None
    assert state.tactical_step is None
    assert state.players["p1"].tactical_cc == tokens_before
    for position in ("101", "102"):
        assert state.systems[position].command_tokens == []


@pax_ruling("C_leaders/dannel-of-the-tenth/6")
def test_pax_dannel_parley_removes_infantry_without_capacity() -> None:
    from src.core.hooks import reactions_invasion

    registry = _pax_bound()
    for ships, expected_space in (({}, 0), ({"carrier": 1}, 2)):
        state, _a, b = _yin_pax_state()
        state.systems["102"].planet_owners = {b: "p2"}
        state.systems["102"].planet_units = {b: {"p2": {"infantry": 1}}}
        if ships:
            state.systems["102"].space_units = {"p1": dict(ships)}
        state.players["p2"].private.action_cards = ["parley"]
        _yin_pax_effect(state, registry, {
            "planet1": f"102|{b}", "planet2": f"102|{b}", "planet3": "none",
        })
        options = reactions_invasion.parley_inputs(state, registry, "p2")[0]["options"]
        assert [o["value"] for o in options] == [b]
        reactions_invasion.parley(state, registry, "p2", {"planet": b})
        system = state.systems["102"]
        assert system.planet_units[b].get("p1", {}).get("infantry", 0) == 0
        assert system.space_units.get("p1", {}).get("infantry", 0) == expected_space


@pax_ruling("C_leaders/dannel-of-the-tenth/7")
def test_pax_dannel_mallice_commit_is_refused() -> None:
    """User decision 2026-12-12: Mallice is a legendary planet, so the PAX card's
    non-home, non-legendary restriction refuses the commit and the Nexus tile is
    left unchanged."""
    registry = _pax_bound()
    state, _a, _b = _yin_pax_state()
    state.systems["102"] = SystemState(position="102", system_id="82a")
    with pytest.raises(ValueError, match="non-legendary"):
        _yin_pax_effect(state, registry, {
            "planet1": "102|lockedmallice", "planet2": "none", "planet3": "none",
        })
    assert state.systems["102"].system_id == "82a"  # the nexus did not flip
    assert not state.systems["102"].planet_units.get("mallice", {}).get("p1", {}).get(
        "infantry", 0
    )


@pax_ruling("C_leaders/dannel-of-the-tenth/8")
def test_pax_dannel_excludes_legendary_planets() -> None:
    from src.core.hooks.factions import yin

    registry = _pax_bound()
    state, _a, _b = _yin_pax_state()
    state.systems["104"] = SystemState(position="104", system_id=SYSTEM_ID)
    targets = {planet for _pos, planet in yin._pax_dissemination_targets(state, registry)}  # noqa: SLF001
    assert PRIMOR not in targets
    inputs = yin.hero_inputs_pax(state, registry, "p1")  # noqa: SLF001
    values = {o.get("value") for spec in inputs for o in spec.get("options", [])}
    assert f"104|{PRIMOR}" not in values
    with pytest.raises(ValueError, match="non-legendary"):
        _yin_pax_effect(state, registry, {
            "planet1": f"104|{PRIMOR}", "planet2": "none", "planet3": "none",
        })


@pax_ruling("C_leaders/dannel-of-the-tenth/10")
def test_pax_dannel_blocks_other_players_action_cards_not_own() -> None:
    registry = _pax_bound()
    state, _a, b = _yin_pax_state()
    _yin_pax_effect(state, registry, {
        "planet1": f"102|{b}", "planet2": "none", "planet3": "none",
    })
    # From the moment the action starts (the invasion window is open)...
    assert state.invasion is not None and state.invasion.phase is InvasionPhase.COMMIT
    point = rules_hooks.POINT_ACTION_CARDS_FORBIDDEN
    assert any(
        "other players cannot play action cards" in message
        for message in rules_hooks.forbidden(point, state, "p2")
    )
    # ...and the acting player keeps their own action cards.
    assert rules_hooks.forbidden(point, state, "p1") == frozenset()


def _unlenn_state() -> GameState:
    _pax_bound()
    state = _pax_state("letnev", "sol")
    state.players["p1"].leader_states = {"letnevagent": leaders.UNLOCKED}
    system = _system(state)
    system.space_units = {"p1": {"cruiser": 1}, "p2": {"dreadnought": 2}}
    state.active_combat = ActiveCombat(
        kind="space", position=SYSTEM, attacker="p1", defender="p2"
    )
    return state


def _unlenn_round(state: GameState, *, hits: int, ship: str = "p2|dreadnought") -> None:
    _fire(
        state, GameEvent.COMBAT_ROUND, Moment.START, subject="p2",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    _accept(state, "Viscount Unlenn", {"ship": ship})
    combat = state.active_combat
    assert combat is not None
    base_type = ship.partition("|")[2]
    owner = ship.partition("|")[0]
    combat.log.append({
        "round": 1, "phase": "COMBAT",
        "rolls": {owner: [{"baseType": base_type, "hits": hits}]},
        "hits": {owner: hits}, "losses": {}, "sustained": {},
    })
    _fire(
        state, GameEvent.COMBAT_ROUND, Moment.END, subject="p2",
        ctx={"kind": "space", "position": SYSTEM, "round": 1, "phase": "combat"},
    )


@pax_ruling("C_leaders/viscount-unlenn/1", "C_leaders/viscount-unlenn/2")
def test_pax_unlenn_extra_die_is_a_mandatory_combat_die() -> None:
    from src.core.battle_units import combat_units
    from src.core.state_grid import grid_from_state

    registry = _pax_bound()
    state = _unlenn_state()
    _fire(
        state, GameEvent.COMBAT_ROUND, Moment.START, subject="p2",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    _accept(state, "Viscount Unlenn", {"ship": "p2|dreadnought"})
    ctx = {"kind": "space", "base_type": "dreadnought", "position": SYSTEM}
    assert rules_hooks.modify(
        rules_hooks.POINT_COMBAT_BONUS_DICE, state, "p2", 0, ctx
    ) == 1
    # The grouping rolls it automatically - no further decision can decline it - and the
    # unit's ANTI-FIGHTER BARRAGE dice are untouched (combat die only, never an AFB die).
    assert state.pending_offers == []
    units = combat_units(
        state, grid_from_state(state, registry), registry,
        kind="space", position=SYSTEM, planet=None, player_id="p2",
    )
    dread = next(unit for unit in units if unit.base_type == "dreadnought")
    assert dread.bonus_dice == 1
    assert dread.champion_afb_hits_on is None
    from src.core.combat import resolve_unit_variant

    printed = resolve_unit_variant(registry, "sol", [], "dreadnought")
    assert printed is not None
    assert dread.afb_dice == (printed.afb_die_count or 1)  # printed AFB dice, unchanged


@pax_ruling("C_leaders/viscount-unlenn/3")
def test_pax_unlenn_ship_may_belong_to_either_combatant() -> None:
    from src.core.hooks.factions import letnev

    _pax_bound()
    state = _unlenn_state()
    ctx = {"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"}
    inputs = letnev._pax_agent_inputs(state, _pax_bound(), "p1", ctx)  # noqa: SLF001
    values = {o["value"] for spec in inputs for o in spec.get("options", [])}
    assert {"p1|cruiser", "p2|dreadnought"} <= values
    # Choosing his own ship works too, not only the opponent's.
    _fire(
        state, GameEvent.COMBAT_ROUND, Moment.START, subject="p2",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    _accept(state, "Viscount Unlenn", {"ship": "p1|cruiser"})
    assert rules_hooks.modify(
        rules_hooks.POINT_COMBAT_BONUS_DICE, state, "p1", 0,
        {"kind": "space", "base_type": "cruiser", "position": SYSTEM},
    ) == 1


@pax_ruling("C_leaders/viscount-unlenn/4")
def test_pax_unlenn_trade_goods_need_a_hit_and_count_that_type() -> None:
    _pax_bound()
    # Two dreadnoughts of the chosen type in the system, one of them hit: +2 TG.
    state = _unlenn_state()
    _unlenn_round(state, hits=1)
    assert state.players["p2"].trade_goods == 2
    # No hit by that type this round: nothing.
    state = _unlenn_state()
    _unlenn_round(state, hits=0)
    assert state.players["p2"].trade_goods == 0


@pax_ruling("C_leaders/viscount-unlenn/5")
def test_pax_unlenn_trade_goods_go_to_the_ship_owner() -> None:
    from src.core import active_effects

    _pax_bound()
    state = _unlenn_state()
    _fire(
        state, GameEvent.COMBAT_ROUND, Moment.START, subject="p2",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    _accept(state, "Viscount Unlenn", {"ship": "p2|dreadnought"})
    # The die effect rides on the ship's owner; the tracking (and the exhausted card)
    # stay with the agent's owner.
    assert active_effects.effects_for(state, "p2", "leaders:letnevagent:pax_die")
    track = active_effects.effects_for(state, "p1", "leaders:letnevagent:pax_track")
    assert track and track[0].data["owner"] == "p2"
    assert state.players["p1"].leader_states["letnevagent"] == leaders.EXHAUSTED
    combat = state.active_combat
    assert combat is not None
    combat.log.append({
        "round": 1, "phase": "COMBAT",
        "rolls": {"p2": [{"baseType": "dreadnought", "hits": 1}]},
        "hits": {"p2": 1}, "losses": {}, "sustained": {},
    })
    _fire(
        state, GameEvent.COMBAT_ROUND, Moment.END, subject="p2",
        ctx={"kind": "space", "position": SYSTEM, "round": 1, "phase": "combat"},
    )
    assert state.players["p2"].trade_goods == 2
    assert state.players["p1"].trade_goods == 0


def _farran_state(ships: dict[str, int]) -> GameState:
    _pax_bound()
    state = _pax_state("letnev", "sol")
    state.players["p1"].leader_states = {"letnevcommander": leaders.UNLOCKED}
    system = _system(state)
    system.space_units = {"p1": dict(ships)}
    state.active_combat = ActiveCombat(
        kind="space", position=SYSTEM, attacker="p1", defender="p2"
    )
    return state


def _farran_pool(state: GameState) -> list[Any]:
    return _key_effects(state, ":pax_pool")


def _farran_sustain(state: GameState, base_type: str) -> None:
    _fire(
        state, GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "base_type": base_type, "count": 1},
    )
    if _offer(state, "Rear Admiral Farran: gain trade good") is not None:
        _accept(state, "Rear Admiral Farran: gain trade good")


@pax_ruling("C_leaders/rear-admiral-farran/2")
def test_pax_farran_places_two_per_non_fighter_and_pays_per_sustain() -> None:
    _pax_bound()
    state = _farran_state({"carrier": 1, "dreadnought": 1, "fighter": 2})
    _fire(
        state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    pool = _farran_pool(state)
    assert len(pool) == 1
    assert pool[0].data["tg"] == 4  # twice the two non-fighter ships; fighters excluded
    assert state.players["p1"].trade_goods == 0
    # One SUSTAIN DAMAGE use (a fragile flagship first): exactly 1 TG moves.
    _farran_sustain(state, "flagship")
    assert state.players["p1"].trade_goods == 1
    assert _farran_pool(state)[0].data["tg"] == 3
    # A second, different unit sustaining (the Hel-Titan PDS): another 1, one at a time.
    _farran_sustain(state, "pds")
    assert state.players["p1"].trade_goods == 2
    assert _farran_pool(state)[0].data["tg"] == 2


@pax_ruling("C_leaders/rear-admiral-farran/3")
def test_pax_farran_pool_is_not_the_players_and_leftover_is_discarded() -> None:
    _pax_bound()
    state = _farran_state({"carrier": 1, "dreadnought": 1})
    _fire(
        state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    assert state.players["p1"].trade_goods == 0  # on the card, not the player's
    _farran_sustain(state, "dreadnought")
    assert state.players["p1"].trade_goods == 1
    _fire(
        state, GameEvent.COMBAT, Moment.END, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    assert _farran_pool(state) == []  # the remaining 3 are discarded with the combat
    assert state.players["p1"].trade_goods == 1


@pax_ruling("C_leaders/rear-admiral-farran/4")
def test_pax_farran_pool_can_run_out_before_the_combat() -> None:
    _pax_bound()
    state = _farran_state({"dreadnought": 1})  # pool of 2
    _fire(
        state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    _farran_sustain(state, "dreadnought")
    _farran_sustain(state, "dreadnought")
    assert state.players["p1"].trade_goods == 2
    assert _farran_pool(state)[0].data["tg"] == 0
    _fire(
        state, GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "base_type": "dreadnought", "count": 1},
    )
    assert _offer(state, "Rear Admiral Farran: gain trade good") is None
    assert state.players["p1"].trade_goods == 2


@pax_ruling("C_leaders/rear-admiral-farran/1")
def test_pax_farran_unlock_waits_for_fleet_excess_removal() -> None:
    """Over the fleet pool she does not unlock; a merely damaged unit pays nothing either."""
    registry = _pax_bound()
    predicate = leaders.unlock_predicate(registry, "letnevcommander")
    assert predicate is not None

    def state_with(fleet_cc: int) -> GameState:
        state = _pax_state("letnev", "sol")
        state.players["p1"].fleet_cc = fleet_cc
        system = _system(state)
        system.space_units = {"p1": {"cruiser": 5}}
        return state

    # Fleet pool is fleet_cc + 2 here: 5 cruisers over a pool of 4 block the unlock.
    assert predicate(state_with(2), registry, "p1") is False
    assert predicate(state_with(3), registry, "p1") is True
    # No SUSTAIN DAMAGE, no trade good: combat start alone moves nothing.
    state = _farran_state({"dreadnought": 1})
    _fire(
        state, GameEvent.COMBAT, Moment.START, subject="p1",
        ctx={"kind": "space", "position": SYSTEM, "attacker": "p1", "defender": "p2"},
    )
    assert state.players["p1"].trade_goods == 0
    assert _offer(state, "Rear Admiral Farran: gain trade good") is None


@pax_ruling("C_leaders/darktalon-treilla/4")
def test_pax_darktalon_pays_only_for_fleet_removals_in_the_window() -> None:
    from src.core.hooks.factions import letnev as letnev_hooks

    registry = _pax_bound()
    state = _pax_state("letnev", "sol")
    state.players["p1"].leader_states = {"letnevhero": leaders.UNLOCKED}
    state.players["p1"].cc_reinf = 2
    _effect(state, "letnevhero")(state, registry, "p1", {})
    letnev_hooks.darktalon_treilla_pax_end(state, "p1", {})
    # A removal outside the excess-fleet decision pays nothing.
    _fire(
        state, GameEvent.UNIT_REMOVED, Moment.AFTER, subject="p1",
        ctx={"player": "p1", "base_type": "cruiser", "zone": "space",
             "position": SYSTEM, "count": 1},
    )
    assert state.players["p1"].trade_goods == 0


@pax_ruling("C_leaders/darktalon-treilla/3")
def test_pax_darktalon_gains_only_the_tokens_available() -> None:
    registry = _pax_bound()
    state = _pax_state("letnev", "sol")
    state.players["p1"].leader_states = {"letnevhero": leaders.UNLOCKED}
    state.players["p1"].cc_reinf = 1
    state.players["p1"].tactical_cc = 0
    state.players["p1"].fleet_cc = 0
    state.players["p1"].strategic_cc = 0
    state.systems[SYSTEM] = _system(state)
    played, _ = faction_components.play(state, registry, "p1", "leader", "letnevhero")
    _fire(played, GameEvent.ROUND, Moment.END, subject="p1", ctx={"player": "p1", "round": 1})
    _accept(played, "Darktalon Treilla: gain 2 tokens", {"pools": ["strategic"]})
    player = played.players["p1"]
    assert player.tactical_cc + player.fleet_cc + player.strategic_cc == 1
    assert player.strategic_cc == 1
    assert player.cc_reinf == 0


@pax_ruling("C_leaders/darktalon-treilla/2")
def test_pax_darktalon_tokens_chosen_at_round_end_with_refund_live() -> None:
    registry = _pax_bound()
    state = _letnev_hero_setup_state()
    played, _ = faction_components.play(state, registry, "p1", "leader", "letnevhero")
    assert rules_hooks.permits(rules_hooks.POINT_FLEET_POOL_UNLIMITED, played, "p1")
    _fire(played, GameEvent.ROUND, Moment.END, subject="p1", ctx={"player": "p1", "round": 1})
    # The choice is offered while the excess-fleet refund (the returning limit's window)
    # is live, and the chosen pools are credited before that window resolves removals.
    assert _offer(played, "Darktalon Treilla: gain 2 tokens") is not None
    assert _key_effects(played, ":pax_refund")
    _accept(played, "Darktalon Treilla: gain 2 tokens", {"pools": ["fleet", "fleet"]})
    assert played.players["p1"].fleet_cc == 2
    assert played.players["p1"].leader_states["letnevhero"] == leaders.PURGED


def _letnev_hero_setup_state() -> GameState:
    _pax_bound()
    state = _pax_state("letnev", "sol")
    state.players["p1"].leader_states = {"letnevhero": leaders.UNLOCKED}
    state.players["p1"].cc_reinf = 2
    state.players["p1"].tactical_cc = 0
    state.players["p1"].fleet_cc = 0
    state.players["p1"].strategic_cc = 0
    system = _system(state)
    system.space_units = {"p1": {"carrier": 1}}
    return state


def _dirzuga_grant(
    *,
    scar: bool = False,
    enemy_ship: bool = False,
    technologies: list[str] | None = None,
) -> tuple[GameState, StaticDataRegistry]:
    registry = _pax_bound()
    state = GameState(
        phase=Phase.ACTION, active_player_id="p2",
        players=_two_players("arborec", "sol"), systems={}, rng_seed=1,
    )
    state.players["p1"].leader_states = {"arboreccommander": leaders.UNLOCKED}
    state.players["p1"].trade_goods = 5
    state.players["p1"].technologies = list(technologies or [])
    if scar:
        system = SystemState(
            position=SYSTEM, system_id="116",
            planet_owners={"lemox": "p1"},
            planet_units={"lemox": {"p1": {"spacedock": 1}}},
        )
    else:
        system = _system(state)
        system.planet_owners = {PRIMOR: "p1"}
        system.planet_units = {PRIMOR: {"p1": {"spacedock": 1}}}
        if enemy_ship:
            system.space_units = {"p2": {"cruiser": 1}}
    state.systems[SYSTEM] = system
    _fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
        ctx={"player": "p2", "position": SYSTEM},
    )
    _accept(state, "Dirzuga Rophal: produce 1 unit (cost 1)")
    assert state.production_grant is not None
    assert state.production_grant.cost_override == 1
    return state, registry


@pax_ruling("C_leaders/dirzuga-rophal/3")
def test_pax_dirzuga_total_cost_is_one_and_still_paid() -> None:
    from src.core import production
    from src.core.state_grid import grid_from_state

    # Sarween Tools ("st") is on the sheet: the grant is no PRODUCTION use, and the
    # reduced total cost is exactly the printed 1 - paid, not free.
    state, registry = _dirzuga_grant(technologies=["st"])
    assert order_cost(state, registry, "p1", [ProductionOrder("cruiser", 1)]) == 1
    # Force trade-good payment (the dock's planet ready would be exhausted for 2 instead).
    state.players["p1"].exhausted_planets = [PRIMOR]
    before = production.available_budget(state, registry, "p1")
    after = production.produce(state, grid_from_state(state, registry), registry, "p1", [
        ProductionOrder("cruiser", 1)
    ])
    assert after.systems[SYSTEM].space_units["p1"]["cruiser"] == 1
    assert before - production.available_budget(after, registry, "p1") == 1
    assert after.production_grant is None


@pax_ruling("C_leaders/dirzuga-rophal/1")
def test_pax_dirzuga_ship_needs_no_enemy_ships_but_infantry_from_dock_is_fine() -> None:
    from src.core import production
    from src.core.production import validate_production
    from src.core.state_grid import grid_from_state

    state, registry = _dirzuga_grant(enemy_ship=True)
    grid = grid_from_state(state, registry)
    with pytest.raises(ValueError, match="enemy ships"):
        validate_production(state, grid, registry, "p1", [ProductionOrder("destroyer", 1)])
    # Infantry may be produced on the dock's planet (only the dock has PRODUCTION here).
    validate_production(
        state, grid, registry, "p1", [ProductionOrder("infantry", 1, zone=PRIMOR)]
    )
    after = production.produce(state, grid, registry, "p1", [
        ProductionOrder("infantry", 1, zone=PRIMOR)
    ])
    assert after.systems[SYSTEM].planet_units[PRIMOR]["p1"]["infantry"] == 1


@pax_ruling("C_leaders/dirzuga-rophal/1")
def test_pax_dirzuga_unit_may_be_taken_from_the_board() -> None:
    from src.core import production
    from src.core.damage import damaged_count, set_damaged
    from src.core.state_grid import grid_from_state

    state, registry = _dirzuga_grant()
    cap = production.reinforcements_left(state, "p1", "destroyer")
    assert cap is not None and cap > 0
    source = SystemState(position="103", system_id="01")
    source.space_units = {"p1": {"destroyer": cap}}
    state.systems["103"] = source
    set_damaged(source, "space", "p1", "destroyer", cap)
    grid = grid_from_state(state, registry)
    with pytest.raises(ValueError, match="reinforcements"):
        production.produce(state, grid, registry, "p1", [ProductionOrder("destroyer", 1)])
    after = production.produce(state, grid, registry, "p1", [
        ProductionOrder("destroyer", 1, sources=("103|space",))
    ])
    target = after.systems[SYSTEM]
    assert target.space_units["p1"] == {"destroyer": 1}
    assert damaged_count(target, "space", "p1", "destroyer") == 0
    assert after.systems["103"].space_units["p1"]["destroyer"] == cap - 1


@pax_ruling("C_leaders/dirzuga-rophal/2")
def test_pax_dirzuga_trigger_counts_a_scarred_producer() -> None:
    from src.core import entropic_scar, production
    from src.core.state_grid import grid_from_state

    state, registry = _dirzuga_grant(scar=True)
    assert entropic_scar.is_scar(state, SYSTEM, registry)
    before = production.available_budget(state, registry, "p1")
    after = production.produce(state, grid_from_state(state, registry), registry, "p1", [
        ProductionOrder("infantry", 1, zone="lemox")
    ])
    assert after.systems[SYSTEM].planet_units["lemox"]["p1"]["infantry"] == 1
    assert before - production.available_budget(after, registry, "p1") == 1
