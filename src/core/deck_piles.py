"""Stosy kart talii: zawartość (talia / odrzucone / purge) i ręczne przenoszenie (debug).

Obsługuje talie eksploracji (cultural / hazardous / industrial / frontier), kart akcji,
agend i reliktów.
Stan jest jedynym źródłem prawdy: karta dobrana znika z talii, odrzucona trafia na stos
odrzuconych, purge'owana na wspólny ``DecksState.purged``.

``move_card`` to NARZĘDZIE DEBUG (God-Mode, RULES.md 46.4): omija reguły, pozwala ustawić
„jaka karta będzie następna" (``top``) albo przenieść kartę między stosami. Funkcje czyste
(``state -> state``), tasowanie przez ``next_rng`` (seedowalne).
"""

from __future__ import annotations

from dataclasses import dataclass

from src.core import exploration, objectives
from src.core.card_draw import ensure_agenda_deck
from src.core.components import ActionCardDef, ComponentCategory, ExplorationDef
from src.core.dice import next_rng
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from src.core.relics import ensure_relic_deck

# Talie eksploracji obsługiwane przez widok (frontier — talia istnieje, choć żetony frontier
# nie są jeszcze eksplorowane).
EXPLORE_DECKS: tuple[str, ...] = (*exploration.PLANET_DECKS, "frontier")
MOVE_TARGETS = frozenset({"top", "deck", "discard", "purged"})


@dataclass(frozen=True)
class DeckPiles:
    """Zawartość jednej talii: karty w talii (kolejność = od góry), odrzucone."""

    deck: list[str]
    discard: list[str]


def explore_piles(state: GameState, registry: StaticDataRegistry, deck: str) -> DeckPiles:
    """Stosy talii eksploracji; talia jeszcze niezasiana = pełna, nietknięta."""
    decks = state.decks
    discard = list(decks.exploration_discard.get(deck, []))
    if deck in decks.exploration_deck:
        return DeckPiles(list(decks.exploration_deck[deck]), discard)
    # Niezasiana talia = pełna pula (bez tego, co już odrzucono / purge'owano).
    gone = {*discard, *decks.purged}
    return DeckPiles(
        [c for c in exploration.deck_card_ids(registry, deck, state) if c not in gone], discard
    )


def action_piles(state: GameState) -> DeckPiles:
    """Stosy talii kart akcji."""
    return DeckPiles(list(state.decks.action_card_deck), list(state.decks.action_card_discard))


def agenda_piles(state: GameState, registry: StaticDataRegistry) -> DeckPiles:
    """Agenda deck and discard; an unseeded deck (state without a setup) is the full pool."""
    decks = state.decks
    if decks.agenda_deck_seeded:
        return DeckPiles(list(decks.agenda_deck), list(decks.agenda_discard))
    gone = {*decks.agenda_discard, *decks.agenda_laws, *decks.purged}
    pool = objectives.deck_card_ids(registry, "agenda", state)
    return DeckPiles([c for c in pool if c not in gone], list(decks.agenda_discard))


def relic_piles(state: GameState, registry: StaticDataRegistry) -> DeckPiles:
    """Relic deck and discard; an unseeded deck (state without a setup) is the full pool."""
    decks = state.decks
    if decks.relic_deck_seeded:
        return DeckPiles(list(decks.relic_deck), list(decks.relic_discard))
    gone = {*decks.relic_discard, *decks.purged}
    gone.update(relic for player in state.players.values() for relic in player.relics)
    pool = objectives.deck_card_ids(registry, "relic", state)
    return DeckPiles([c for c in pool if c not in gone], list(decks.relic_discard))


def _kind_of(registry: StaticDataRegistry, card_id: str) -> tuple[str, str]:
    """(deck kind, key) of a card: ``("explore", "cultural")``, ``("action", "action")``,
    ``("agenda", "agenda")`` or ``("relic", "relic")``."""
    card = registry.catalog.get(ComponentCategory.EXPLORATION, card_id)
    if isinstance(card, ExplorationDef) and card.type:
        return "explore", card.type.lower()
    action = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
    if isinstance(action, ActionCardDef):
        return "action", "action"
    if registry.catalog.get(ComponentCategory.AGENDA, card_id) is not None:
        return "agenda", "agenda"
    if registry.catalog.get(ComponentCategory.RELIC, card_id) is not None:
        return "relic", "relic"
    raise ValueError(f"Unknown card: {card_id}.")


def _detach(state: GameState, kind: str, key: str, card_id: str) -> bool:
    """Wyciąga kartę z talii / odrzuconych / purge; ``True``, gdy gdzieś leżała."""
    decks = state.decks
    piles: list[list[str]] = [decks.purged]
    if kind == "explore":
        piles += [decks.exploration_deck.get(key, []), decks.exploration_discard.get(key, [])]
    elif kind == "agenda":
        piles += [decks.agenda_deck, decks.agenda_discard]
    elif kind == "relic":
        piles += [decks.relic_deck, decks.relic_discard]
    else:
        piles += [decks.action_card_deck, decks.action_card_discard]
    for pile in piles:
        if card_id in pile:
            pile.remove(card_id)
            return True
    return False


def move_card(
    state: GameState, registry: StaticDataRegistry, card_id: str, target: str
) -> GameState:
    """Przenosi kartę na stos ``target`` (``top`` = wierzch talii, ``deck`` = w losowe miejsce).

    Karta musi leżeć w którymś ze stosów swojej talii (talia / odrzucone / purge) —
    karty w ręce gracza, przyczepione do planety albo właśnie ujawnione zostają nietknięte.

    Raises:
        ValueError: Nieznana karta / cel albo karta nie leży w żadnym stosie.
    """
    if target not in MOVE_TARGETS:
        raise ValueError(f"Unknown target pile: {target}.")
    kind, key = _kind_of(registry, card_id)
    new_state = state.clone()
    if kind == "explore":
        exploration.seed_deck(new_state, registry, key)
    elif kind == "agenda":
        ensure_agenda_deck(new_state, registry)
    elif kind == "relic":
        ensure_relic_deck(new_state, registry)
    if not _detach(new_state, kind, key, card_id):
        raise ValueError("This card is not in the deck, discard or purge pile.")

    decks = new_state.decks
    deck_of = {
        "explore": lambda: decks.exploration_deck[key],
        "action": lambda: decks.action_card_deck,
        "agenda": lambda: decks.agenda_deck,
        "relic": lambda: decks.relic_deck,
    }
    discard_of = {
        "explore": lambda: decks.exploration_discard.setdefault(key, []),
        "action": lambda: decks.action_card_discard,
        "agenda": lambda: decks.agenda_discard,
        "relic": lambda: decks.relic_discard,
    }
    if target == "purged":
        decks.purged.append(card_id)
    elif target == "discard":
        discard_of[kind]().append(card_id)
    else:
        deck = deck_of[kind]()
        if target == "top":
            deck.insert(0, card_id)
        else:
            deck.insert(next_rng(new_state).randint(0, len(deck)), card_id)
        if kind == "agenda":  # peeked knowledge of the order is no longer valid
            for player in new_state.players.values():
                player.private.agenda_peek = []
                player.private.agenda_peek_bottom = []
    return new_state
