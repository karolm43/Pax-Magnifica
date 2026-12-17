"""Zgodność katalogu ↔ HTTP dla akcji KOMPONENTÓW (B9, T-0009).

Każdy nowy rodzaj akcji dostaje własny stan ułożony na kopii żywej partii (jak
``test_parity_rare``): generator MUSI go zaproponować, ``BotTable.check`` stosuje go przez katalog
(``apply_and_settle``) i przez prawdziwą trasę HTTP, a stany muszą być identyczne.

Dodatkowo pilnujemy reguły pętli: akcja komponentu, po której stan się NIE zmienia, jest dla bota
zapętleniem (powtarzana w kółko) - dlatego każdy przyjęty kandydat musi coś zmienić. Ten sam
warunek sprawdza losowa partia ``test_random_game_component_actions_never_loop``.
"""

from __future__ import annotations

import random

import pytest

from src.core import battle, fracture, offers
from src.core.actor import ActorError
from src.core.expedition_state import FractureState, IngressChoice, ThundersEdgePlacement
from src.core.game_state import (
    ActiveEffect,
    CombatStep,
    GameState,
    Phase,
    TacticalStep,
)
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine import actions_components as cmp
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.engine.driver import BotTable
from tests.engine.test_passive_games import FOUR

COMPONENT_KINDS = {
    "relic_play", "relic_use", "relic_forge", "frontier_card_play", "faction_component_play",
    "promissory_play", "technology_ability", "component_action", "station_convert",
    "expedition_perform", "thunders_edge_place", "fracture_ingress", "capture_return_own",
    "afb_extra_dice", "relic_reroll", "relic_adjust",
}
"""Rodzaje dodane w B9 (każdy ma tu własny stan i test zgodności)."""


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def table(registry: StaticDataRegistry) -> BotTable:
    game = BotTable(registry, FOUR, seed=7)
    game.run(until_round=2, stop=lambda s: s.phase is Phase.ACTION)
    return game


@pytest.fixture(scope="module")
def base_state(table: BotTable) -> GameState:
    """Punkt startowy wszystkich stanów: żywa partia bez przyjętego jeszcze ruchu."""
    return table.state.clone()


# --- Pomocnicze --------------------------------------------------------------------------------


def _prepare(base: GameState) -> GameState:
    """Kopia bazy z wyczyszczonymi decyzjami (stan z God-Mode: własna tura, akcja)."""
    state = base.clone()
    state.pending_window = None
    state.suspended_window = None
    state.reaction_pause = None
    state.held_play = None
    state.pending_offers = []
    state.pending_strategy = None
    state.production_grant = None
    state.active_combat = None
    state.exploration = None
    state.invasion = None
    state.status = None
    state.agenda = None
    state.tactical_step = None
    state.active_system = None
    state.phase = Phase.ACTION
    state.turn_ended_early = False
    for player in state.players.values():
        player.took_action_this_turn = False
        player.passed = False
    return state


def _seat(state: GameState, faction: str) -> str:
    return next(pid for pid, player in state.players.items() if player.faction == faction)


def _find(
    table: BotTable, pid: str, kind: str, *, reactions: bool = False
) -> act.Action:
    ctx = table.ctx()
    candidates = legal_actions(observe(table.state, ctx, pid), ctx, reactions=reactions)
    matching = [action for action in candidates if action.kind == kind]
    assert matching, f"{kind} not generated for {pid}: {[a.kind for a in candidates]}"
    return matching[0]


def _check(table: BotTable, action: act.Action) -> None:
    """Zgodność katalog ↔ HTTP + reguła pętli (przyjęta akcja musi zmienić stan)."""
    before = table.state
    pure = act.apply_action(before, table.ctx(), action)
    assert pure.model_dump() != before.model_dump(), (
        f"{action.kind} was accepted without changing the state - a bot would loop"
    )
    assert table.check(action) == []


def _next_position(table: BotTable, state: GameState) -> str:
    grid = table.ctx().grid
    return next(position for position in sorted(grid.positions) if position in state.systems)


# --- Komponenty zagrywane jako akcja tury -----------------------------------------------------


def test_relic_play(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    state.players[pid].relics = [*state.players[pid].relics, "dynamiscore"]
    table.inject(state)

    _check(table, _find(table, pid, "relic_play"))


def test_relic_use_any_time(pax_registry: StaticDataRegistry) -> None:
    """T-0701: PAX Lightrail Ordnance is offered as ``RelicUse`` (``POST /relic/use``), never as a
    turn-action ``RelicPlay`` the core would refuse; catalog and HTTP give the same state."""
    pax_table = BotTable(pax_registry, FOUR, seed=7, pax=True)
    pax_table.run(until_round=2, stop=lambda s: s.phase is Phase.ACTION)
    state = _prepare(pax_table.state)
    pid = state.active_player_id
    assert pid is not None
    home = state.players[pid].home_position
    assert home is not None and home in state.systems
    planet = next(iter(state.systems[home].planet_owners))
    state.systems[home].planet_units = {**state.systems[home].planet_units}
    state.systems[home].planet_units[planet] = {
        **state.systems[home].planet_units.get(planet, {}),
        pid: {"spacedock": 1, "infantry": 1},
    }
    state.players[pid].relics = [*state.players[pid].relics, "lightrailordnance"]
    pax_table.inject(state)

    candidates = legal_actions(observe(pax_table.state, pax_table.ctx(), pid), pax_table.ctx())
    uses = [a for a in candidates if isinstance(a, cmp.RelicUse)]
    assert uses, f"RelicUse not offered for {pid}: {[a.kind for a in candidates]}"
    assert uses[0].relic_id == "lightrailordnance"
    assert any(str(v).endswith("|spacedock") for v in uses[0].params.values()), uses[0].params
    assert not any(
        isinstance(a, cmp.RelicPlay) and a.relic_id == "lightrailordnance" for a in candidates
    ), "RelicPlay not offered assertion: an any-time relic must not be offered as a turn action"

    _check(pax_table, uses[0])
    after = pax_table.state
    assert "lightrailordnance" not in after.players[pid].relics
    assert "lightrailordnance" in after.decks.purged


def test_relic_forge(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    state.players[pid].relic_fragments = ["crf1", "crf2", "crf3"]
    table.inject(state)

    _check(table, _find(table, pid, "relic_forge"))


def test_frontier_card_play(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    state.players[pid].frontier_cards = ["ed1"]
    state.players[pid].trade_goods = 6  # Enigmatic Device potrzebuje 6 zasobów
    table.inject(state)

    _check(table, _find(table, pid, "frontier_card_play"))


def test_faction_component_play(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    sol = _seat(state, "sol")
    state.active_player_id = sol
    table.inject(state)

    action = _find(table, sol, "faction_component_play")

    assert isinstance(action, cmp.FactionComponentPlay)
    _check(table, action)


def test_promissory_play(table: BotTable, base_state: GameState) -> None:
    """Notka Hacan (``convoys`` ma ACTION) w ręce innego gracza (RULES.md 61.2)."""
    state = _prepare(base_state)
    holder = next(pid for pid in state.seating_order if pid != _seat(state, "hacan"))
    state.players[holder].private.promissory_notes = [
        *state.players[holder].private.promissory_notes, "convoys"
    ]
    state.active_player_id = holder
    table.inject(state)

    action = _find(table, holder, "promissory_play")

    assert isinstance(action, cmp.PromissoryPlay)
    _check(table, action)


def test_technology_ability(table: BotTable, base_state: GameState) -> None:
    """Psychoarchaeology: wyczerp planetę ze specjalnością, zdobądź TG (poza akcją)."""
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    state.players[pid].technologies = [*state.players[pid].technologies, "pa"]
    specialty = sorted(
        planet
        for planet, definition in table.ctx().registry.planets.items()
        if definition.tech_specialties
        and planet not in state.players[pid].exhausted_planets
    )[0]
    state.players[pid].controlled_planets = [
        *state.players[pid].controlled_planets, specialty
    ]
    table.inject(state)

    action = _find(table, pid, "technology_ability")

    assert isinstance(action, cmp.TechnologyAbility)
    assert action.tech_id == "pa"
    _check(table, action)


def test_component_action_with_a_real_component_id(
    table: BotTable, base_state: GameState
) -> None:
    """„ACTION:” technologii przez ``/tactical/component-action`` z prawdziwym id (RULES 31.8)."""
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    state.players[pid].technologies = [*state.players[pid].technologies, "nanomachines"]
    state.players[pid].controlled_planets = [
        *state.players[pid].controlled_planets, "avernus"
    ]
    home = state.players[pid].home_position
    assert home is not None and home in state.systems
    state.systems[home].space_units[pid] = {"warsun": 1}  # The Nucleus needs STAR FORGE
    table.inject(state)

    actions = [
        action
        for action in legal_actions(observe(table.state, table.ctx(), pid), table.ctx())
        if isinstance(action, cmp.ComponentAction)
    ]
    assert any(action.component_id == "nanomachines" for action in actions)
    assert any(action.component_id.startswith("planet:") for action in actions)
    _check(table, next(a for a in actions if a.component_id == "nanomachines"))


# --- Komponenty dostępne poza własną akcją -----------------------------------------------------


def test_station_convert(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    state.players[pid].controlled_planets = [
        *state.players[pid].controlled_planets, "loststation"
    ]
    state.players[pid].commodities = 2
    state.systems[_next_position(table, state)].planet_owners["loststation"] = pid
    table.inject(state)

    _check(table, _find(table, pid, "station_convert"))


def test_capture_return_own(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    state.players[pid].captured_units = {pid: {"cruiser": 1}}
    table.inject(state)

    _check(table, _find(table, pid, "capture_return_own"))


# --- Thunder's Edge: ekspedycje, położenia i ingress -------------------------------------------


def test_expedition_perform(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    state.players[pid].took_action_this_turn = True  # ekspedycja jest na KONIEC tury
    state.players[pid].trade_goods = 12
    table.inject(state)

    _check(table, _find(table, pid, "expedition_perform"))


def test_thunders_edge_place(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    state.expeditions.pending_placement = ThundersEdgePlacement(
        player_id=pid, counts={pid: 6}, leaders=[pid]
    )
    table.inject(state)

    _check(table, _find(table, pid, "thunders_edge_place"))


def test_fracture_ingress(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    grid = table.ctx().grid
    color = next(
        candidate
        for candidate in ("BIOTIC", "PROPULSION", "CYBERNETIC", "WARFARE")
        if fracture.ingress_candidates(state, table.ctx().registry, grid, candidate)
    )
    state.fracture = FractureState(
        in_play=True, entered_by=pid,
        pending=[IngressChoice(color=color, remaining=1)],
    )
    table.inject(state)

    action = _find(table, pid, "fracture_ingress")

    assert isinstance(action, cmp.FractureIngress)
    assert action.color == color
    _check(table, action)


# --- Walka: dodatkowe kości i relikty zmieniające kości ----------------------------------------


def _battle_state(
    table: BotTable, state: GameState, units: dict[str, dict[str, int]]
) -> GameState:
    """Aktywna walka kosmiczna w pierwszym systemie stanu (obie strony w przestrzeni)."""
    position = _next_position(table, state)
    state.systems[position].space_units = units
    state.active_system = position
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.active_combat = None
    state.pending_window = None
    return state


def test_afb_extra_dice(table: BotTable, base_state: GameState) -> None:
    """Dodatkowa kość AFB ze źródła (Strike Wing Ambuscade) przed rzutem (RULES.md 62.11)."""
    state = _prepare(base_state)
    pid = state.active_player_id
    assert pid is not None
    enemy = next(pid2 for pid2 in state.seating_order if pid2 != pid)
    state = _battle_state(
        table, state, {pid: {"destroyer": 3}, enemy: {"fighter": 2, "carrier": 1}}
    )
    state.active_effects = [
        *state.active_effects,
        ActiveEffect(
            id="eff-afb", key="promissory_notes:ambuscade:die", scope="game", owner=pid
        ),
    ]
    started = battle.start_combat(state, table.ctx().grid, table.ctx().registry)
    table.inject(started)

    action = _find(table, pid, "afb_extra_dice")

    assert isinstance(action, cmp.AfbExtraDice)
    assert action.picks
    _check(table, action)


def _dice_window(
    table: BotTable, state: GameState, relic: str
) -> GameState | None:
    """Stan w oknie przypisania strat po rzucie (relikt ``relic`` u gracza)."""
    grid, registry = table.ctx().grid, table.ctx().registry
    pid = state.active_player_id
    assert pid is not None
    enemy = next(pid2 for pid2 in state.seating_order if pid2 != pid)
    for seed in range(1, 200):
        probe = _battle_state(table, state.clone(), {pid: {"cruiser": 6}, enemy: {"cruiser": 6}})
        probe.rng_seed = seed
        started = battle.start_combat(probe, grid, registry)
        for offer in list(started.pending_offers):
            if not offer.mandatory:
                started = offers.decline(started, grid, registry, offer.player_id, offer.id)
        if started.active_combat is None or started.pending_window is not None:
            continue
        after = battle.roll_round(started, grid, registry)
        combat = after.active_combat
        if (
            after.pending_window is not None
            and combat is not None
            and combat.step is CombatStep.ASSIGN
        ):
            after.players[pid].relics = [*after.players[pid].relics, relic]
            after.pending_offers = []
            after.reaction_pause = None
            return after
    return None


def test_relic_reroll(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    rolled = _dice_window(table, state, "thalnos")
    assert rolled is not None, "no seed produced a dice window with hits"
    table.inject(rolled)

    action = _find(table, rolled.active_player_id or "", "relic_reroll", reactions=True)

    assert isinstance(action, cmp.RelicReroll)
    _check(table, action)


def test_relic_adjust(table: BotTable, base_state: GameState) -> None:
    state = _prepare(base_state)
    rolled = _dice_window(table, state, "heartofixth")
    assert rolled is not None, "no seed produced a dice window with hits"
    table.inject(rolled)

    action = _find(table, rolled.active_player_id or "", "relic_adjust", reactions=True)

    assert isinstance(action, cmp.RelicAdjust)
    _check(table, action)


# --- Pętla: losowa partia nie może powtarzać akcji, która nic nie zmienia ----------------------


def test_random_game_component_actions_never_loop(
    table: BotTable, base_state: GameState
) -> None:
    """Losowe akcje komponentów muszą zmieniać stan (inaczej bot zapętla je w kółko)."""
    rng = random.Random(11)
    state = base_state.clone()
    ctx = table.ctx()
    checked = 0
    for _ in range(120):
        moved = False
        for pid in state.seating_order:
            candidates = legal_actions(observe(state, ctx, pid), ctx, reactions=True)
            if not candidates:
                continue
            rng.shuffle(candidates)
            for action in candidates:
                try:
                    after = act.apply_and_settle(state, ctx, action)
                except (ValueError, ActorError):
                    continue
                if action.kind in COMPONENT_KINDS:
                    pure = act.apply_action(state, ctx, action)
                    assert pure.model_dump() != state.model_dump(), (
                        f"{action.kind} accepted without changing the state - a bot would loop"
                    )
                    checked += 1
                state = after
                moved = True
                break
            if moved:
                break
        if not moved:
            break
    assert checked > 0, "the random game reached no component action at all"

