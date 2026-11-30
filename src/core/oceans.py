"""Ocean cards (Oceanbound, RULES.md 62.26).

The five ocean cards (``assets/planets/ocean1..5``) are spent like planet cards - ``payment``,
``production``, voting and "spend" objectives read ``PlayerState.ocean_cards``; they are readied
with planets (``PlayerState.exhausted_planets``). They are NOT planets: they never enter
``planet_owners``, so nothing that looks for planets sees them.

``sync`` runs after every game step (``step_settle``): a planet where the player starts coexisting
gains a card; cards above the number of coexisting planets are discarded. Which players hold ocean
cards at all = hook PERMIT ``coexistence.ocean_cards`` (never ``if faction``).
"""

from __future__ import annotations

from src.core import coexistence, exhaust, rules_hooks
from src.core.game_state import GameState

OCEAN_CARDS: tuple[str, ...] = ("ocean1", "ocean2", "ocean3", "ocean4", "ocean5")


def coexisting_planets(state: GameState, player_id: str) -> list[tuple[str, str]]:
    """``(position, planet)`` where ``player_id`` coexists: another player controls a planet with
    its ground forces / structures, or it chose to coexist and still holds control (Establish
    Control). While an invasion is open there, only a chosen coexistence counts - committed forces
    about to fight are not coexisting."""
    found: list[tuple[str, str]] = []
    invasion = state.invasion.position if state.invasion is not None else None
    for position, system in sorted(state.systems.items()):
        for planet in sorted(system.planet_units):
            chosen = player_id in coexistence.peaceful(state, position, planet)
            derived = position != invasion and coexistence.is_coexisting(
                state, position, planet, player_id
            )
            if chosen or derived:
                found.append((position, planet))
    return found


def _discard_order(state: GameState, player_id: str) -> list[str]:
    """Cards in the order they are discarded: exhausted ones first (the cards are identical
    otherwise - RULES.md 62.26 ASSUMPTION), then the highest number."""
    player = state.players[player_id]
    exhausted = set(player.exhausted_planets)
    return sorted(
        player.ocean_cards, key=lambda c: (c in exhausted, OCEAN_CARDS.index(c)), reverse=True
    )


def _sync_player(state: GameState, player_id: str) -> None:
    player = state.players[player_id]
    planets = coexisting_planets(state, player_id)
    keys = [f"{position}:{planet}" for position, planet in planets]
    for key in keys:
        if key in player.ocean_planets:
            continue
        held = {c for p in state.players.values() for c in p.ocean_cards}
        card = next((c for c in OCEAN_CARDS if c not in held), None)
        if card is None:
            break  # all five in play: nothing is gained or readied (F_deepwrought oceanbound 2)
        player.ocean_cards = [*player.ocean_cards, card]
        exhaust.ready_planets(state, player_id, [card])
    player.ocean_planets = keys
    surplus = len(player.ocean_cards) - len(planets)
    if surplus <= 0:
        return
    dropped = _discard_order(state, player_id)[:surplus]
    exhaust.ready_planets(state, player_id, dropped)  # a discarded card leaves no exhaust mark
    player.ocean_cards = [c for c in player.ocean_cards if c not in dropped]


def sync(state: GameState) -> None:
    """Oceanbound after a game step (MUTATES ``state``)."""
    for player_id, player in state.players.items():
        if player.ocean_cards or rules_hooks.permits(
            rules_hooks.POINT_COEXISTENCE_OCEAN_CARDS, state, player_id
        ):
            _sync_player(state, player_id)


def held(state: GameState, player_id: str) -> list[str]:
    player = state.players.get(player_id)
    return list(player.ocean_cards) if player is not None else []
