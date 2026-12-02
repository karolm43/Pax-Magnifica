"""Catalog-vs-HTTP parity for the bot action kinds the fuzzer cannot reliably reach.

Each test builds a state in which one rare kind is legal for the right player (God-Mode
patching of a running game, like ``tests/engine/test_actions_parity.py``), takes the action
from ``legal_actions(observe(...))`` and lets ``BotTable.check`` apply it through the catalog
(``apply_and_settle``) and through the real HTTP route, comparing the resulting states.

Covered kinds (``B5`` gaps in ``test_actions_parity.NOT_YET_COVERED``):
``exploration_draw``, ``exploration_choose``, ``held_pass``, ``space_cannon_pass``,
``capacity_resolve``, ``agenda_discard``, ``battle_start``.
"""

from __future__ import annotations

import pytest

from src.core import (
    agenda_phase,
    capacity,
    exploration,
    reaction_window,
    space_cannon,
    system_planets,
)
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    ExplorationState,
    ExploreCurrent,
    GameState,
    HeldPlay,
    Phase,
    TacticalStep,
    WindowType,
)
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine import actions_tactical as tac
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.engine.driver import BotTable
from tests.engine.test_passive_games import FOUR


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def table(registry: StaticDataRegistry) -> BotTable:
    """One running game; every test injects its own patched copy of the state."""
    game = BotTable(registry, FOUR)
    game.run(until_round=2, stop=lambda s: s.phase is Phase.ACTION)
    return game


# --- helpers ----------------------------------------------------------------------------------


def _prepare(table: BotTable) -> GameState:
    """A clone of the running game with every pending decision cleared (God-Mode state)."""
    state = table.state.clone()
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
    return state


def _player(state: GameState) -> str:
    """A non-speaker seat: the speaker would be offered ``PhaseNext`` first in the action phase."""
    for pid in state.seating_order:
        if pid != state.speaker_id:
            return pid
    return state.seating_order[0]


def _find(table: BotTable, pid: str, kind: str) -> act.Action:
    """The first generated candidate of ``kind`` (asserts that the generator offers it)."""
    ctx = table.ctx()
    candidates = legal_actions(observe(table.state, ctx, pid), ctx)
    matching = [action for action in candidates if action.kind == kind]
    assert matching, f"{kind} not generated for {pid}: {[a.kind for a in candidates]}"
    return matching[0]


def _explore_system(table: BotTable, registry: StaticDataRegistry) -> tuple[str, list[str]]:
    """A board system and its explorable planets (the most planets first, for a stable choice).

    The grid is the source of truth: ``state.systems`` holds only systems the game touched, and
    those are home systems (faction homeworlds are not explorable).
    """
    grid = table.ctx().grid
    state = table.state
    best: tuple[int, str, list[str]] | None = None
    for position in sorted(grid.positions):
        planets = [
            planet
            for planet in system_planets.planets_of_system(state, registry, position, grid)
            if exploration.explorable(registry, planet, state)
        ]
        if planets and (best is None or len(planets) > best[0]):
            best = (len(planets), position, planets)
    assert best is not None, "the board has no explorable planet"
    return best[1], best[2]


def _system_with_planet(table: BotTable, registry: StaticDataRegistry) -> tuple[str, str]:
    """A board system with at least one planet: ``(position, planet)``."""
    grid = table.ctx().grid
    for position in sorted(table.state.systems):
        if position not in grid.positions:
            continue
        planets = system_planets.planets_of_system(table.state, registry, position, grid)
        if planets:
            return position, planets[0]
    raise AssertionError("the board has no planet")


# --- exploration (RULES.md 46) ----------------------------------------------------------------


def test_exploration_draw_matches_http(
    table: BotTable, registry: StaticDataRegistry
) -> None:
    state = _prepare(table)
    pid = _player(state)
    position, planets = _explore_system(table, registry)
    # A queue that waits for the player: 2+ planets, so the engine does not auto-draw.
    state.exploration = ExplorationState(player_id=pid, position=position, queue=planets)
    table.inject(state)

    action = _find(table, pid, "exploration_draw")

    assert isinstance(action, tac.ExplorationDraw)
    assert table.check(action) == []
    after = table.state.exploration
    assert after is not None
    assert after.current is not None  # the card was revealed


def test_exploration_choose_matches_http(
    table: BotTable, registry: StaticDataRegistry
) -> None:
    state = _prepare(table)
    pid = _player(state)
    position, planets = _explore_system(table, registry)
    planet = planets[0]
    deck = exploration.planet_traits(registry, planet, state)[0]
    cards = exploration.deck_card_ids(registry, deck, state)[:2]
    assert len(cards) == 2, f"the {deck} exploration deck has fewer than 2 cards"
    # Distant Suns: two cards drawn, the player picks one to resolve (RULES.md 62.15).
    state.exploration = ExplorationState(
        player_id=pid,
        position=position,
        current=ExploreCurrent(planet=planet, deck=deck, card_id=cards[0], candidates=cards),
    )
    table.inject(state)

    action = _find(table, pid, "exploration_choose")

    assert isinstance(action, tac.ExplorationChoose)
    assert table.check(action) == []
    after = table.state.exploration
    assert after is not None
    assert after.current is not None
    assert after.current.candidates == []
    assert after.current.card_id == action.card


# --- hold-play window (RULES.md 53.6) ---------------------------------------------------------


def test_held_pass_matches_http(table: BotTable) -> None:
    state = _prepare(table)
    owner = _player(state)
    responders = [pid for pid in state.seating_order if pid != owner][:2]
    assert len(responders) == 2, "the hold-play window needs two other players"
    hand = state.players[owner].private.action_cards
    if not hand:  # a real game has played cards; make the held card explicit anyway
        assert state.decks.action_card_deck, "no action card available for the held play"
        hand.append(state.decks.action_card_deck.pop(0))
    card = hand.pop(0)  # the played card lies on the table, out of hand
    for responder, sabotage in zip(responders, ("sabo1", "sabo2"), strict=True):
        state.players[responder].private.action_cards = [sabotage]
    state.held_play = HeldPlay(
        player_id=owner,
        card_id=card,
        opened_at=table.ctx().now,
        eligible=responders,
        passed=[],
        is_action=True,
        seconds=float(reaction_window.DEFAULT_SECONDS),
        involved=responders,
    )
    table.inject(state)

    action = _find(table, responders[0], "held_pass")

    assert isinstance(action, act.HeldPass)
    assert table.check(action) == []
    after = table.state.held_play
    assert after is not None  # the second eligible player keeps the window open
    assert responders[0] in after.passed


# --- Space Cannon Offense (RULES.md 38) -------------------------------------------------------


def test_space_cannon_pass_matches_http(
    table: BotTable, registry: StaticDataRegistry
) -> None:
    state = _prepare(table)
    grid = table.ctx().grid
    position, planet = _system_with_planet(table, registry)
    active = _player(state)
    defender = next(pid for pid in state.seating_order if pid != active)
    system = state.systems[position]
    system.space_units = {active: {"cruiser": 1}}  # target for the defender's PDS
    system.planet_units = {planet: {defender: {"pds": 1}}}
    system.planet_owners = {planet: defender}
    state.phase = Phase.ACTION
    state.active_player_id = active
    state.active_system = position
    state.tactical_step = TacticalStep.SPACE_CANNON
    # The engine opens the window in queue order: the PDS owner is the first responder.
    state = space_cannon.open_offense(state, grid, registry)
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.SPACE_CANNON
    assert state.pending_window.current_responder == defender
    table.inject(state)

    action = _find(table, defender, "space_cannon_pass")

    assert isinstance(action, tac.SpaceCannonPass)
    assert table.check(action) == []
    log = space_cannon.read_log(table.state)
    assert log and log[-1]["passed"] is True


# --- capacity (RULES.md 39.6) -----------------------------------------------------------------


def test_capacity_resolve_matches_http(
    table: BotTable, registry: StaticDataRegistry
) -> None:
    state = _prepare(table)
    position, _planet = _system_with_planet(table, registry)
    pid = _player(state)
    system = state.systems[position]
    # The room in the system is data, not a constant: the carrier variant differs per faction
    # (Carrier I 4, Sol's Advanced Carrier I 6) and a dock on the planet adds fighter-only room
    # (RULES.md 39.6 C4). A fixed count silently stopped exceeding the limit once the seeded
    # setup started drawing a map whose first system has a dock.
    system.space_units = {pid: {"carrier": 1}}
    room = capacity.capacity_report(state, registry, position, pid)
    assert room.excess == 0, "one carrier cannot exceed its own capacity"
    # Two fighters over the room plus two infantry: several legal removals of both kinds.
    system.space_units = {
        pid: {"carrier": 1, "fighter": room.general + room.fighter_only + 2, "infantry": 2}
    }
    state.active_player_id = pid
    state.active_system = position
    report = capacity.capacity_report(state, registry, position, pid)
    assert report.excess > 0, "the scenario must exceed the capacity limit"
    state = capacity.open_capacity_check(state, registry, position)
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.CAPACITY
    assert state.pending_window.current_responder == pid
    table.inject(state)

    action = _find(table, pid, "capacity_resolve")

    assert isinstance(action, tac.CapacityResolve)
    assert table.check(action) == []
    after = capacity.capacity_report(table.state, registry, position, pid)
    assert after.excess == 0


# --- agenda phase (RULES.md 51) ---------------------------------------------------------------


def test_agenda_discard_matches_http(table: BotTable) -> None:
    state = _prepare(table)
    speaker = state.speaker_id or state.seating_order[0]
    assert state.decks.agenda_deck, "the agenda deck is empty"
    card = state.decks.agenda_deck.pop(0)  # revealed: it left the deck
    state.phase = Phase.AGENDA
    state.speaker_id = speaker
    state.active_player_id = speaker
    # No valid outcome (e.g. "Elect Law" without laws): the speaker discards and reveals another.
    state.agenda = AgendaPhaseState(step=AgendaStep.VOTE, agenda_id=card, unresolvable=True)
    table.inject(state)

    action = _find(table, speaker, "agenda_discard")

    assert isinstance(action, act.AgendaDiscard)
    assert table.check(action) == []
    after = table.state.agenda
    assert after is not None
    assert after.step is AgendaStep.REVEAL
    assert card in table.state.decks.agenda_discard
    assert agenda_phase.agenda_speaker(table.state) == speaker


# --- space combat (RULES.md 39) ---------------------------------------------------------------


def test_battle_start_matches_http(
    table: BotTable, registry: StaticDataRegistry
) -> None:
    state = _prepare(table)
    position, _planet = _system_with_planet(table, registry)
    attacker = _player(state)
    defender = next(pid for pid in state.seating_order if pid != attacker)
    system = state.systems[position]
    system.space_units = {attacker: {"cruiser": 1}, defender: {"carrier": 1}}
    state.phase = Phase.ACTION
    state.active_player_id = attacker
    state.active_system = position
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.active_combat = None
    state.sustain_trace = []
    table.inject(state)

    action = _find(table, attacker, "battle_start")

    assert isinstance(action, tac.BattleStart)
    assert action.planet is None
    assert table.check(action) == []
    combat = table.state.active_combat
    assert combat is not None
    assert (combat.kind, combat.attacker, combat.defender) == ("space", attacker, defender)
