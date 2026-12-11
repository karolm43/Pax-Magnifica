"""Dobieranie kart z talii wspólnych (karty akcji, agendy) — czyste operacje na klonie.

Wspólne dla eksploracji, kart strategii (Politics) i fazy statusu. Pusta talia dobierana
tasuje się z własnego stosu odrzuconych (seedowalny RNG stanu — ``core/dice.py``).
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable

from src.core import queued_plays, triggers
from src.core.dice import next_rng
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ActionCardReveal,
    ActionDiscardTrace,
    AgendaPlacement,
    GameState,
)
from src.core.registry import StaticDataRegistry


def reshuffle_action_deck_if_empty(state: GameState) -> None:
    """Pusta talia kart akcji = stos odrzuconych od razu tasowany w nową talię (mutuje ``state``).

    C_relics (The Codex): „The action card discard is shuffled to form a new action card deck as
    soon as the action card deck has zero cards in it" - nie dopiero przy następnym dobraniu.
    """
    decks = state.decks
    if not decks.action_card_deck and decks.action_card_discard:
        reshuffled = list(decks.action_card_discard)
        next_rng(state).shuffle(reshuffled)
        decks.action_card_deck = reshuffled
        decks.action_card_discard = []


def draw_action_card(state: GameState, player_id: str) -> bool:
    """Dobiera kartę akcji do ręki gracza (mutuje ``state``); False, gdy talie puste."""
    return draw_action_cards(state, player_id, 1) == 1


def draw_action_cards(state: GameState, player_id: str, count: int) -> int:
    """Draws ``count`` action cards as ONE draw (mutates ``state``); returns how many were drawn.

    One draw fires one ``ACTION_CARDS_DRAWN`` WHEN/AFTER pair with ``amount`` = the cards drawn:
    "when you draw 1 or more action cards" happens once per draw (Scheming, RULES.md 62.22).
    """
    if count <= 0:
        return 0
    reshuffle_action_deck_if_empty(state)
    if not state.decks.action_card_deck:
        return 0
    triggers.fire(
        state, GameEvent.ACTION_CARDS_DRAWN, Moment.WHEN, subject=player_id,
        ctx={"player": player_id, "amount": count},
    )
    drawn = sum(1 for _ in range(count) if draw_without_event(state, player_id))
    if drawn:
        triggers.fire(
            state, GameEvent.ACTION_CARDS_DRAWN, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "amount": drawn},
        )
    return drawn


def reveal_and_draw_matching(
    state: GameState, player_id: str, matches: Callable[[str], bool], count: int
) -> tuple[list[str], list[str]]:
    """Reveals action cards until ``count`` match, draws those (one draw) and shuffles the rest
    back into the deck (Erwan's Covenant, RULES.md 62.25). Returns ``(drawn, returned)``."""
    decks = state.decks
    found: list[str] = []
    rest: list[str] = []
    reshuffle_action_deck_if_empty(state)
    while len(found) < count and decks.action_card_deck:
        card = decks.action_card_deck.pop(0)
        (found if matches(card) else rest).append(card)
        if len(found) < count:
            reshuffle_action_deck_if_empty(state)
    # Shuffled before the draw: an additional card (Scheming) comes from the shuffled deck.
    remaining = [*decks.action_card_deck, *rest]
    next_rng(state).shuffle(remaining)
    decks.action_card_deck = [*found, *remaining]
    draw_action_cards(state, player_id, len(found))
    return found, rest


def draw_without_event(state: GameState, player_id: str) -> bool:
    """Moves the top action card into the hand WITHOUT announcing a draw (mutates ``state``): the
    extra card of an ongoing draw (Scheming's "1 additional" - RULES.md 62.22). False = no cards."""
    decks = state.decks
    reshuffle_action_deck_if_empty(state)
    if not decks.action_card_deck:
        return False
    state.players[player_id].private.action_cards.append(decks.action_card_deck.pop(0))
    return True


def skimmer_of(state: GameState, player_id: str) -> str | None:
    """The player whose component takes ``player_id``'s discarded action cards instead of the
    discard pile (PERMIT ``action_cards.skimmed`` asked of every OTHER player - Data Skimmer,
    RULES.md 62.29), or None."""
    from src.core import rules_hooks  # lokalnie: rules_hooks ładuje moduły hooków

    for other in sorted(state.players):
        if other != player_id and rules_hooks.permits(
            rules_hooks.POINT_ACTION_CARDS_SKIMMED, state, other, {"discarder": player_id}
        ):
            return other
    return None


def _to_discard(state: GameState, player_id: str, cards: list[str]) -> None:
    """THE place where discarded action cards land (MUTATES): the discard pile, or a component
    that takes them instead (Data Skimmer - F_ral_nel data-skimmer/1: played, cancelled, hand
    limit or any other effect). The discard event fires either way - the cards were discarded."""
    skimmer = skimmer_of(state, player_id) if cards else None
    if skimmer is None:
        state.decks.action_card_discard.extend(cards)
    else:
        holder = state.players[skimmer]
        holder.skimmed_action_cards = [*holder.skimmed_action_cards, *cards]


def give_action_card(state: GameState, from_id: str, to_id: str, card_id: str) -> None:
    """Moves a CHOSEN action card from one hand to another (Kan Kip Rel, RULES.md 62.29).

    Raises:
        ValueError: The card is not in ``from_id``'s hand.
    """
    hand = state.players[from_id].private.action_cards
    if card_id not in hand:
        raise ValueError(f"You do not have the action card {card_id}.")
    hand.remove(card_id)
    state.players[to_id].private.action_cards.append(card_id)


def take_skimmed(state: GameState, player_id: str, card_id: str | None) -> list[str]:
    """Data Skimmer (RULES.md 62.29): ``card_id`` from the card into the hand, the rest of the
    cards on it to the discard pile (``None`` = all discarded - elimination, F_ral_nel
    data-skimmer/4). Returns the discarded cards.

    Raises:
        ValueError: ``card_id`` is not on the card.
    """
    player = state.players[player_id]
    rest = list(player.skimmed_action_cards)
    if card_id is not None:
        if card_id not in rest:
            raise ValueError(f"The action card {card_id} is not on Data Skimmer.")
        rest.remove(card_id)
        player.private.action_cards.append(card_id)
    player.skimmed_action_cards = []
    state.decks.action_card_discard.extend(rest)
    return rest


def discard_action_cards(state: GameState, player_id: str, count: int) -> list[str]:
    """Odrzuca ``count`` pierwszych kart akcji z ręki gracza na stos odrzuconych (mutuje).

    Karty zarezerwowane przez oczekujące zagranie w pauzie ochronnej (RULES.md 54.17) są
    POMIJANE: kandydaci są wybierani przez silnik (pierwsze N), więc gra nigdy nie odrzuca
    karty spod własnego queued play - stos zwraca nadwyżkę z puli dostępnej.

    Returns:
        Odrzucone karty (kolejność z ręki).
    """
    hand = state.players[player_id].private.action_cards
    reserved = queued_plays.reserved_ids(state, player_id, queued_plays.ACTION_CARD)
    pool = [card for card in hand if card not in reserved]
    discarded = pool[:count]
    for card in discarded:
        hand.remove(card)
    state.players[player_id].private.action_cards = hand
    _to_discard(state, player_id, discarded)
    _record_discards(state, player_id, discarded)
    return discarded


def discard_chosen_action_cards(state: GameState, player_id: str, card_ids: list[str]) -> None:
    """Odrzuca WSKAZANE karty akcji z ręki gracza (mutuje; koszt celów typu „odrzuć karty”).

    Raises:
        ValueError: Karty nie ma w ręce gracza (albo wskazano ją dwa razy).
    """
    hand = list(state.players[player_id].private.action_cards)
    for card_id in card_ids:
        if card_id not in hand:
            raise ValueError(f"You do not have the action card '{card_id}' in hand.")
        hand.remove(card_id)
    state.players[player_id].private.action_cards = hand
    _to_discard(state, player_id, list(card_ids))
    _record_discards(state, player_id, list(card_ids))


def _record_discards(state: GameState, player_id: str, cards: list[str]) -> None:
    """Zapisuje ślad odrzucenia (okno „po odrzuceniu karty akcji”) i emituje zdarzenie (mutuje)."""
    for card in cards:
        state.last_action_discard = ActionDiscardTrace(player=player_id, card=card)
        triggers.fire(
            state,
            GameEvent.ACTION_CARD_DISCARDED,
            Moment.AFTER,
            subject=player_id,
            ctx={"player": player_id, "card": card},
        )


def take_from_hand_to_table(state: GameState, player_id: str, card_id: str) -> None:
    """Zdejmuje kartę akcji z ręki na stół (``held_play``; mutuje); ``ValueError`` bez karty."""
    hand = state.players[player_id].private.action_cards
    if card_id not in hand:
        raise ValueError(f"You do not have the action card {card_id}.")
    hand.remove(card_id)


def return_table_card_to_hand(state: GameState, player_id: str, card_id: str) -> None:
    """Odkłada kartę ze stołu (``held_play``) do ręki, by przeszła zwykłą ścieżką (mutuje)."""
    state.players[player_id].private.action_cards.append(card_id)


def reveal_action_cards(state: GameState, player_id: str, cards: list[str]) -> GameState:
    """The player shows everyone the chosen action cards from their hand (pure; new state).

    R_action_cards/notes/3: "A player may choose to reveal any or all of the action cards in their
    hand." Any time, any phase; the cards stay in the hand. ``GameState.action_card_reveal``
    makes the cards public (Activity feed).

    Raises:
        ValueError: Unknown player, no cards chosen, or a card that is not in the hand.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(f"Unknown player: {player_id}")
    if not cards:
        raise ValueError("Choose at least one action card to reveal.")
    missing = Counter(cards) - Counter(player.private.action_cards)
    if missing:
        raise ValueError(f"You can only reveal action cards from your hand ({sorted(missing)}).")
    new_state = state.clone()
    previous = state.action_card_reveal
    new_state.action_card_reveal = ActionCardReveal(
        seq=(previous.seq if previous is not None else 0) + 1, player=player_id, cards=list(cards)
    )
    return new_state


def take_from_discard(state: GameState, player_id: str, card_id: str) -> None:
    """Przenosi kartę akcji ze stosu odrzuconych do ręki gracza (Reverse Engineer; mutuje).

    Raises:
        ValueError: Karty nie ma na stosie odrzuconych.
    """
    discard = state.decks.action_card_discard
    if card_id not in discard:
        raise ValueError(f"The action card {card_id} is not in the discard pile.")
    # Bierzemy ostatnie wystąpienie (wierzch stosu) - kopie tej samej karty są nierozróżnialne.
    index = len(discard) - 1 - discard[::-1].index(card_id)
    discard.pop(index)
    state.players[player_id].private.action_cards.append(card_id)


def place_on_legendary_card(state: GameState, planet_id: str, card_id: str) -> None:
    """Przenosi kartę akcji ze stosu odrzuconych NA kartę zdolności legendarnej (jawnie; mutuje).

    Dok 'N Pic's Salvage Yard (Garbozia): karta leży na karcie zdolności, nie liczy się do limitu
    ręki i zostaje przy niej, gdy karta zmienia kontrolera (``GameState.legendary_cards``).

    Raises:
        ValueError: Karty nie ma na stosie odrzuconych.
    """
    discard = state.decks.action_card_discard
    if card_id not in discard:
        raise ValueError(f"The action card {card_id} is not in the discard pile.")
    index = len(discard) - 1 - discard[::-1].index(card_id)
    discard.pop(index)
    state.legendary_cards[planet_id] = [*state.legendary_cards.get(planet_id, []), card_id]


SALVAGE_YARD_PLANET = "garbozia"


def salvage_yard_cards(state: GameState, player_id: str) -> list[str]:
    """Action cards the player may play from Dok 'N Pic's Salvage Yard (they control Garbozia).

    C_legendary_planets: the card need not be readied (an exhausted card still works) and a new
    controller of Garbozia may play the cards that stayed on it.
    """
    player = state.players.get(player_id)
    if player is None or SALVAGE_YARD_PLANET not in player.controlled_planets:
        return []
    return list(state.legendary_cards.get(SALVAGE_YARD_PLANET, []))


def borrow_salvage_yard_card(state: GameState, player_id: str, card_id: str) -> None:
    """Moves ``card_id`` from the Salvage Yard into the hand so it is played "as if in hand".

    The card is PURGED (not discarded) when it leaves the hand again
    (``discard_specific_action_cards``). Callers work on a clone (mutates ``state``).

    Raises:
        ValueError: The player does not control the Salvage Yard or the card is not on it.
    """
    if card_id not in salvage_yard_cards(state, player_id):
        raise ValueError(f"The action card {card_id} is not on your Dok 'N Pic's Salvage Yard.")
    on_card = list(state.legendary_cards[SALVAGE_YARD_PLANET])
    on_card.remove(card_id)
    if on_card:
        state.legendary_cards[SALVAGE_YARD_PLANET] = on_card
    else:
        del state.legendary_cards[SALVAGE_YARD_PLANET]
    state.players[player_id].private.action_cards.append(card_id)
    state.salvage_yard_borrowed[player_id] = [
        *state.salvage_yard_borrowed.get(player_id, []), card_id
    ]


def transfer_action_card(state: GameState, from_id: str, to_id: str, card_id: str) -> None:
    """Przenosi WSKAZANĄ kartę akcji z ręki ``from_id`` do ręki ``to_id`` (mutuje).

    Raises:
        ValueError: Gracz ``from_id`` nie ma tej karty.
    """
    hand = state.players[from_id].private.action_cards
    if card_id not in hand:
        raise ValueError(f"{from_id} does not have the action card {card_id}.")
    hand.remove(card_id)
    state.players[to_id].private.action_cards.append(card_id)


def discard_specific_action_cards(
    state: GameState, player_id: str, card_ids: list[str]
) -> None:
    """Odrzuca WSKAZANE karty akcji z ręki gracza na stos odrzuconych (mutuje).

    Raises:
        ValueError: Karta spoza ręki albo duplikat (karty o tym samym id liczymy osobno).
    """
    hand = list(state.players[player_id].private.action_cards)
    for card_id in card_ids:
        if card_id not in hand:
            raise ValueError(f"You do not have the action card {card_id}.")
        hand.remove(card_id)
    state.players[player_id].private.action_cards = hand
    borrowed = list(state.salvage_yard_borrowed.get(player_id, []))
    discarded: list[str] = []
    for card_id in card_ids:
        if card_id in borrowed:  # played from the Salvage Yard: purged, not discarded
            borrowed.remove(card_id)
        else:
            discarded.append(card_id)
    if borrowed:
        state.salvage_yard_borrowed[player_id] = borrowed
    else:
        state.salvage_yard_borrowed.pop(player_id, None)
    _to_discard(state, player_id, discarded)
    _record_discards(state, player_id, discarded)


def take_random_action_card(state: GameState, from_id: str, to_id: str) -> str:
    """Przenosi LOSOWĄ kartę akcji z ręki ``from_id`` do ręki ``to_id`` (np. Spy).

    Losowanie przez seedowalny RNG silnika (Undo/Redo bezpieczne). Mutuje ``state``.

    Raises:
        ValueError: Gdy ``from_id`` nie ma kart akcji.
    """
    hand = state.players[from_id].private.action_cards
    if not hand:
        raise ValueError(f"{from_id} has no action cards.")
    # A card queued in a protective pause (RULES.md 54.17) is reserved: it cannot be stolen out
    # from under its pending play.
    reserved = queued_plays.reserved_ids(state, from_id, queued_plays.ACTION_CARD)
    pool = [card for card in hand if card not in reserved]
    if not pool:
        raise ValueError(f"{from_id} has no action card that can be taken right now.")
    card = pool[next_rng(state).randrange(len(pool))]
    hand.remove(card)
    state.players[to_id].private.action_cards.append(card)
    return card


def discard_random_action_cards(state: GameState, player_id: str, count: int) -> list[str]:
    """Discards ``count`` RANDOM action cards from the hand (all of them if fewer; mutates).

    Seedable engine RNG (Undo/Redo safe) - Kyver, Blade and Key (RULES.md 62.22). Cards queued
    in a protective pause (RULES.md 54.17) are reserved and never chosen: the pool may come up
    short, and a queued card's "returned to your hand" notice stays truthful.
    """
    hand = state.players[player_id].private.action_cards
    rng = next_rng(state)
    chosen: list[str] = []
    reserved = queued_plays.reserved_ids(state, player_id, queued_plays.ACTION_CARD)
    pool = [card for card in hand if card not in reserved]
    for _ in range(min(count, len(pool))):
        chosen.append(pool.pop(rng.randrange(len(pool))))
    if chosen:
        discard_specific_action_cards(state, player_id, chosen)
    return chosen


def seed_action_deck(state: GameState, cards: list[str]) -> None:
    """Ustawia talię kart akcji (po potasowaniu przez wołającego) i czyści odrzucone (setup)."""
    state.decks.action_card_deck = cards
    state.decks.action_card_discard = []


def rearrange_agenda_top(
    state: GameState,
    peeked: int,
    top: list[str],
    bottom: list[str],
    owner_id: str | None = None,
) -> None:
    """Układa ``peeked`` wierzchnich agend: ``top`` na górę, ``bottom`` na spód (Politics).

    Wiedza o talii (RULES.md 53.5.a1): inni gracze tracą pewność (nie wiedzą, gdzie trafiły
    karty), ``owner_id`` zna nową górę (``top`` + to, co znał dalej) i nowy spód.

    R_politics/notes/2.1: the placement itself is PUBLIC (which pile each viewed card went to)
    even though the identities stay hidden (notes/2). ``state.agenda_placement`` records the
    public shape for the web-data projection and the Activity feed.
    """
    decks = state.decks
    rest = decks.agenda_deck[peeked:]
    decks.agenda_deck = [*top, *rest, *bottom]
    if owner_id is not None:
        previous = state.agenda_placement
        state.agenda_placement = AgendaPlacement(
            seq=(previous.seq + 1 if previous is not None else 1),
            owner_id=owner_id,
            piles=[*(["top"] * len(top)), *(["bottom"] * len(bottom))],
        )
    for pid, player in state.players.items():
        private = player.private
        if pid == owner_id:
            private.agenda_peek = [*top, *private.agenda_peek[peeked:]]
            private.agenda_peek_bottom = [*private.agenda_peek_bottom, *bottom]
        else:
            private.agenda_peek = []
            private.agenda_peek_bottom = []


def peek_agenda_top(state: GameState, player_id: str, count: int) -> list[str]:
    """Zapisuje graczowi PRYWATNY podgląd ``count`` wierzchnich agend (Insider Information).

    Wynik trafia do ``private.agenda_peek`` (projekcja widoczności czyści go innym graczom);
    dłuższa wiedza z wcześniejszego podglądu zostaje (RULES.md 53.5.a1). Talia się nie zmienia.
    Mutuje ``state``.
    """
    top = list(state.decks.agenda_deck[:count])
    private = state.players[player_id].private
    if private.agenda_peek[: len(top)] != top:
        private.agenda_peek = []  # wiedza nieaktualna - zastępuje ją świeży podgląd
    if len(private.agenda_peek) < len(top):
        private.agenda_peek = top
    return top


def _forget_drawn_agenda(state: GameState, card: str) -> None:
    """Agenda zdjęta z wierzchu talii wypada z wiedzy graczy (RULES.md 53.5.a1).

    Znana góra przesuwa się o kartę; jeśli dobrana karta NIE była pierwszą znaną, wiedza o
    górze była nieaktualna - znika. Karta znana ze spodu (krótka talia) też wypada.
    """
    for player in state.players.values():
        private = player.private
        if private.agenda_peek:
            private.agenda_peek = (
                private.agenda_peek[1:] if private.agenda_peek[0] == card else []
            )
        if card in private.agenda_peek_bottom:
            private.agenda_peek_bottom = [c for c in private.agenda_peek_bottom if c != card]


def _forget_agenda_deck(state: GameState) -> None:
    """Talia agend przetasowana: nikt nie zna już jej kolejności."""
    for player in state.players.values():
        player.private.agenda_peek = []
        player.private.agenda_peek_bottom = []


def ensure_agenda_deck(
    state: GameState, registry: StaticDataRegistry, rng: random.Random | None = None
) -> None:
    """Leniwie zasiewa talię agend (talia wybranego wariantu, potasowana).

    Skład talii zależy od modułów wariantów gry (``core/variants``, np. talia Absol):
    bez modułu = pełna talia aktywnych źródeł. Talia powstaje raz: dopóki
    ``agenda_deck_seeded`` jest False. Potem pusta talia nie jest już zasiewana (agendy
    zużyte w fazie agendy trafiają na stos odrzuconych).
    """
    from src.core.objectives import deck_card_ids  # lokalnie: objectives importuje card_draw

    decks = state.decks
    if decks.agenda_deck_seeded:
        return
    cards = deck_card_ids(registry, "agenda", state)
    (rng or next_rng(state)).shuffle(cards)
    decks.agenda_deck = cards
    decks.agenda_discard = []
    decks.agenda_deck_seeded = True


def draw_agenda(
    state: GameState, registry: StaticDataRegistry, *, bottom: bool = False
) -> str | None:
    """Ściąga wierzchnią agendę z talii (mutuje ``state``); ``None``, gdy brak kart.

    Pusta talia tasuje stos odrzuconych (⚠️ ZAŁOŻENIE jak dla kart akcji - RULES.md 51;
    prawa leżące w grze NIE są w stosie odrzuconych, więc nie wracają do talii).
    """
    ensure_agenda_deck(state, registry)
    decks = state.decks
    if not decks.agenda_deck and decks.agenda_discard:
        reshuffled = list(decks.agenda_discard)
        next_rng(state).shuffle(reshuffled)
        decks.agenda_deck = reshuffled
        decks.agenda_discard = []
        _forget_agenda_deck(state)
    if not decks.agenda_deck:
        return None
    card = decks.agenda_deck.pop(-1 if bottom else 0)  # bottom: Executive Order (RULES.md 62.25)
    _forget_drawn_agenda(state, card)
    return card


def discard_agenda(state: GameState, agenda_id: str) -> None:
    """Kładzie agendę na stosie odrzuconych (dyrektywa, „Against", odrzucona bez wyniku)."""
    state.decks.agenda_discard.append(agenda_id)


def return_agendas_to_bottom(state: GameState, cards: list[str]) -> None:
    """Puts revealed agenda cards back at the BOTTOM of the deck, shuffled among themselves.

    PAX Judicial Abolishment (T-0123) reading: the card text says nothing about the agendas
    revealed while looking for a law, so they go back under the deck; the rest of the deck keeps
    its order, so nobody's knowledge of the top becomes wrong.
    """
    if not cards:
        return
    shuffled = list(cards)
    next_rng(state).shuffle(shuffled)
    state.decks.agenda_deck = [*state.decks.agenda_deck, *shuffled]


def shuffle_agendas_into_deck(state: GameState, cards: list[str]) -> None:
    """Shuffles revealed agenda cards back INTO the deck (PAX New Constitution, T-0123).

    "Shuffle the other revealed agendas back into the agenda deck": the cards are shuffled with
    the rest of the deck (seedable RNG) and every peek is forgotten - nobody knows the order any
    more (RULES.md 53.5.a1).
    """
    if not cards:
        return
    deck = [*state.decks.agenda_deck, *cards]
    next_rng(state).shuffle(deck)
    state.decks.agenda_deck = deck
    _forget_agenda_deck(state)


def take_agenda_from_discard(state: GameState, agenda_id: str) -> bool:
    """Zdejmuje agendę ze stosu odrzuconych (wraca do gry jako prawo); False, gdy jej tam nie ma."""
    if agenda_id not in state.decks.agenda_discard:
        return False
    state.decks.agenda_discard.remove(agenda_id)
    return True
