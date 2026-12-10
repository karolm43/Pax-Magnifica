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
