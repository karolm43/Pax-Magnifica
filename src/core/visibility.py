"""Warstwa widoczności — projekcja ``GameState`` do perspektywy jednego gracza (R4, R5).

Rzutuje pełny ``GameState`` na NOWY ``GameState`` widziany oczami jednego
„gracza patrzącego" (Viewing_Player): informacje publiczne (``Public_Info``)
wszystkich graczy pozostają bez zmian, prywatne (``Private_Info``) widać tylko
dla samego viewera, a prywatne ręce pozostałych graczy są zredagowane do samych
liczebności (zapisanych w ``hidden_card_counts``).

Zasady warstwy ``core/`` respektowane tutaj:

* **Czysta funkcja** (R4.6) — bez mutacji wejścia, bez efektów ubocznych, bez
  importów HTTP. Projekcja działa wyłącznie na kopii (``clone()``).
* **Jedno źródło klasyfikacji** (R2.4) — które pole gracza jest prywatne, czyta
  się WYŁĄCZNIE z ``player_fields`` (``PRIVATE_FIELDS``); moduł nie powiela
  listy pól ani nie klasyfikuje ich po swojemu.

Reprezentacja „zredagowanej" ręki to licznik, nie lista: wynik projekcji pozostaje
tym samym typem ``GameState`` (serializowalnym identycznie jak pełny stan), więc
zredagowane listy są czyszczone (długość 0), a ich pierwotne liczebności trafiają
do osobnego słownika ``PlayerState.hidden_card_counts`` (R4.4).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from . import messages
from .game_state import (
    GameState,
    PlayerPrivateState,
    PlayerState,
    ProposalSide,
    QueuedSecondary,
)
from .player_fields import PRIVATE_FIELDS

# Must equal ``strategic_action._WHEN_FIRED`` (guarded in tests/test_visibility.py).
WHEN_FIRED_MARKER = "_when_fired"

# Nazwy prywatnych list w ``PlayerPrivateState`` — odczytane z modelu, nie
# hardkodowane, żeby dołożenie kolejnej prywatnej listy nie wymagało zmian tutaj.
_PRIVATE_LIST_FIELDS: tuple[str, ...] = tuple(
    name
    for name, info in PlayerPrivateState.model_fields.items()
    # kolekcje (listy/słowniki); flagi i podmodele (auto-pas, prefs) redakcja zeruje i tak
    if info.default_factory in (list, dict)
)

# Nazwa pola prywatnego w ``PlayerState`` (jedno źródło klasyfikacji, R2.4).
# Oczekujemy dokładnie jednego pola prywatnego: podmodelu ``private``.
_PRIVATE_FIELD: str = next(iter(PRIVATE_FIELDS))


class VisibilityError(ValueError):
    """Naruszenie niezmiennika widoczności (R5.4) albo nieznany viewer (R4.5).

    Podtyp ``ValueError`` — warstwa ``api/`` mapuje go na odpowiedź HTTP 422,
    tak jak pozostałe błędy domenowe.
    """


# Private lists whose SIZE is a secret too: how many objectives a player may score right now
# would tell the table they hold a matching secret (RULES.md 41.5, 43.4).
_UNCOUNTED_FIELDS: frozenset[str] = frozenset({"claimable_objectives"})


def project_counts(private: PlayerPrivateState) -> dict[str, int]:
    """Zwraca mapę liczebności prywatnych list: nazwa pola → długość listy.

    Pomocnicza przy redakcji: dla każdej prywatnej ręki (``action_cards``,
    ``secret_objectives``, ``promissory_notes`` i ewentualnych przyszłych)
    podaje liczbę kart, pomijając ich identyfikatory (R4.4). Pusta ręka → 0
    (R5.3), bez błędu.
    """
    return {
        field: len(getattr(private, field))
        for field in _PRIVATE_LIST_FIELDS
        if field not in _UNCOUNTED_FIELDS
    }


def project_for_viewer(state: GameState, viewing_player_id: str) -> GameState:
    """Zwraca NOWY ``GameState`` widziany oczami ``viewing_player_id``.

    Semantyka projekcji:

    * ``Public_Info`` wszystkich graczy — bez zmian (R4.1, R5.2).
    * ``Private_Info`` viewera — bez zmian (R4.2, R5.5).
    * ``Private_Info`` każdego gracza ≠ viewer — zredagowane: każda prywatna
      lista wyczyszczona (długość 0), a jej pierwotna liczebność zapisana
      w ``hidden_card_counts`` tego gracza (R4.3, R4.4, R5.1, R5.3).
    * Pusty stan (brak graczy) → kopia pustego stanu, bez błędu (R4.7).

    Czysta funkcja (R4.6): wejściowy ``state`` nie jest mutowany — redakcja
    działa na ``state.clone()``.

    Args:
        state: Pełny, niezredagowany stan gry.
        viewing_player_id: Identyfikator gracza, z którego perspektywy rzutujemy.

    Returns:
        Nowy ``GameState`` z prywatnymi rękami graczy ≠ viewer zredagowanymi do
        liczebności.

    Raises:
        VisibilityError: gdy viewer jest nieobecny w stanie (R4.5) — wejście
            pozostaje niezmienione; albo gdy asercja końcowa wykryje niepustą
            prywatną listę gracza ≠ viewer (R5.4) — zamiast zwracać częściowo
            zredagowany stan.
    """
    # 1. Pusty stan (brak graczy) → kopia pustego stanu, bez błędu (R4.7).
    if not state.players:
        projected = state.clone()
        _clear_queue_bookkeeping(projected)
        projected.queued_plays = []
        redact_private_deals(projected, None)
        return projected

    # 2. Viewer nieobecny → błąd, bez mutacji wejścia (R4.5). Jeszcze nie
    #    klonowaliśmy mutująco, więc ``state`` pozostaje nietknięty.
    if viewing_player_id not in state.players:
        raise VisibilityError(
            f"Perspective player '{viewing_player_id}' does not exist in the game state."
        )

    # 3. Pracujemy wyłącznie na głębokiej kopii (czystość, R4.6).
    projected = state.clone()

    # 4. Redakcja prywatnych rąk każdego gracza ≠ viewer (R4.3, R4.4).
    for player_id, player in projected.players.items():
        if player_id == viewing_player_id:
            continue
        _redact_player(player)

    # 4b. Pasy w oknach reakcji - tylko własny (RULES.md 54.11).
    redact_reaction_windows(projected, viewing_player_id)
    redact_private_deals(projected, viewing_player_id)

    # 5. Asercja końcowa (R5.4) — bezpiecznik przed wyciekiem: dla każdego gracza
    #    ≠ viewer wszystkie prywatne listy MUSZĄ być puste. Naruszenie → błąd,
    #    bez zwracania częściowo zredagowanego stanu.
    _assert_no_leak(projected, viewing_player_id)

    # 6. Zwróć zredagowaną projekcję.
    return projected


def project_all_redacted(state: GameState) -> GameState:
    """Zwraca NOWY ``GameState`` z rękami WSZYSTKICH graczy zredagowanymi (brak viewera).

    Perspektywa „nikt nie patrzy": używana, gdy nie da się ustalić viewera (brak
    jawnego ``viewing_player`` i brak aktywnego gracza — np. między turami, po
    komplecie wyboru kart strategii, w fazach bez aktywnego gracza). To POPRAWNY,
    normalny stan gry, nie błąd — dokument web-data musi się wtedy zbudować, tylko
    bez pełnej ręki kogokolwiek. Każda prywatna ręka jest zredagowana do liczebności
    (``hidden_card_counts``), więc widoczność jest bezpieczna (R4.3, R4.4): skoro
    nie wiadomo, kto patrzy, nie ujawniamy niczyich kart.

    Czysta funkcja (R4.6): wejście nie jest mutowane (redakcja na ``clone()``).
    Pusty stan → kopia pustego stanu (R4.7).
    """
    if not state.players:
        projected = state.clone()
        _clear_queue_bookkeeping(projected)
        projected.queued_plays = []
        redact_private_deals(projected, None)
        return projected
    projected = state.clone()
    for player in projected.players.values():
        _redact_player(player)
    redact_reaction_windows(projected, None)
    redact_private_deals(projected, None)
    return projected


def redact_private_deals(state: GameState, viewer_id: str | None) -> None:
    """What only two players may read (RULES.md 47.1c, 47.4, 47.9; MUTATES the copy).

    The content of a transaction table and of a waiting Trade deal: the others see the pair only.
    Private promises, their debt and private proposals:

    Everybody sees THAT two players have a private deal and its state; the text, the amounts and
    the components stay with the two players. A broken promise the holder showed to the table
    keeps its text, never its amounts.
    """
    state.private_debt_tokens = {
        holder: mine
        for holder, by_issuer in state.private_debt_tokens.items()
        if (mine := {i: kinds for i, kinds in by_issuer.items() if viewer_id in (holder, i)})
    }
    state.promises = [
        promise.model_copy(
            update={
                "text": promise.text if promise.revealed else "",
                "tg": 0, "commodities": 0, "paid": {}, "hidden": True,
            }
        )
        if promise.private and viewer_id not in (promise.giver, promise.holder)
        else promise
        for promise in state.promises
    ]
    for proposal in state.proposals:
        if proposal.private and viewer_id not in (proposal.author, proposal.recipient):
            proposal.give, proposal.get = ProposalSide(), ProposalSide()
    for table in state.transaction_tables:
        if viewer_id not in (table.opener, table.partner):
            table.sides = {}
    for player_id, deal in state.trade_deals.items():
        if viewer_id not in (player_id, deal.holder):
            deal.holder_side, deal.player_side, deal.wash = {}, {}, None


def _clear_queue_bookkeeping(state: GameState) -> None:
    """Zeroes the protective-pause queue bookkeeping on a projection (MUTATES the copy).

    ``queued_play_seq`` counts queued plays table-wide and ``queued_play_chain`` names the
    window being drained - both leak that plays are queued (RULES.md 54.17, 43.4). Server-side
    only; no projected consumer reads them. The pending reopen marker is cleared the same
    way: it is consumed by ``reaction_pause.sync`` in the settle that sets it, and a stale
    one would name a resolved play's window to a client that must see nothing of the queue.
    """
    state.queued_play_seq = 0
    state.queued_play_chain = ""
    state.queued_play_passes = {}
    state.released_hold_window_key = ""
    state.pending_window_reopen = None


def redact_reaction_windows(state: GameState, viewer_id: str | None) -> None:
    """Pasy i prośby o czas w oknach reakcji: tylko patrzący (MUTUJE kopię; RULES.md 54.11).

    Silnik pasuje sam za graczy bez pasującej karty, więc lista pasów zdradzałaby, kto ma kartę.
    Najdłuższy czas okna (``seconds``) jest jawny; moment zamknięcia jest tajny.
    """
    pause = state.reaction_pause
    if pause is not None:
        # T-0333: who played a card in the open pause is pause-internal like ``passed``
        # (the play itself is public, but the window-scoped list stays private until close).
        pause.played = [pid for pid in pause.played if pid == viewer_id]
        # T-0906 attempt 2: whose answer came from queueing (vs a real Pass) is pause-internal
        # the same way - another player must not tell keep, take back and nothing apart.
        pause.queued_answered = [pid for pid in pause.queued_answered if pid == viewer_id]
    for window in (state.reaction_pause, state.held_play):
        if window is None:
            continue
        window.passed = [pid for pid in window.passed if pid == viewer_id]
        # Liczba próśb o czas jest jawna (widać przedłużenie), tożsamość - nie.
        window.extended_by = [pid if pid == viewer_id else "" for pid in window.extended_by]
        window.answered = [pid for pid in window.answered if pid == viewer_id]
        window.closes_after = None  # the secret close moment (54.11)
    # T-0353 attempt 3: the held play's queued-pause key is server bookkeeping (it would
    # reveal the card was queued in a pause); projections never expose it.
    # T-0915: the held card's params are its player's private choices until the card resolves
    # (the window shows ``facts``); only the player of the card keeps them.
    if state.held_play is not None:
        held = state.held_play
        if held.player_id != viewer_id:
            held.params = {}
        if held.counter is not None and held.counter.player_id != viewer_id:
            held.counter.params = {}
        held.queued_pause_key = None
    # Queued strategy card secondaries (RULES.md 30.13): THAT someone queued is public (the UI
    # shows who is ready), WHAT they queued stays private until it resolves.
    state.secondary_queue = {
        pid: (
            queued if pid == viewer_id
            else QueuedSecondary(initiative=queued.initiative, hidden=True)
        )
        for pid, queued in state.secondary_queue.items()
    }
    # Queued plays of a protective pause (RULES.md 54.17): PRIVATE like the hands - not even the
    # count reaches other players. The owner keeps their own entries, but each kept entry's
    # ``seq`` is the GLOBAL enqueue counter (a second queuer would learn a play preceded them),
    # so it is zeroed on every projected entry - resolution reads the unprojected state only,
    # and the ``queuedPlays`` contract uses kind/id/name, never seq.
    state.queued_plays = [q for q in state.queued_plays if q.player_id == viewer_id]
    for queued in state.queued_plays:
        queued.seq = 0
    # The queue's global bookkeeping (next seq, chain window key, per-player pass counts) is
    # server-side only: it reveals THAT plays are queued (and the window being drained), so it
    # is cleared to defaults for EVERY projected viewer - owner included; the web contract
    # (``queuedPlays``) reads only the owner's entries, never these fields. The host/local
    # ``sees_everything`` route bypasses projection entirely and is unchanged.
    _clear_queue_bookkeeping(state)


def _redact_player(player: PlayerState) -> None:
    """Redaguje ``Private_Info`` pojedynczego gracza (w miejscu, na kopii).

    Zapisuje liczebności prywatnych list w ``hidden_card_counts``, po czym
    zastępuje cały podmodel prywatny świeżym, pustym ``PlayerPrivateState``
    (wszystkie listy puste). Klasyfikacja „co jest prywatne" pochodzi z
    ``PRIVATE_FIELDS`` (jedno źródło, R2.4).
    """
    private = getattr(player, _PRIVATE_FIELD)
    player.hidden_card_counts = project_counts(private)
    setattr(player, _PRIVATE_FIELD, PlayerPrivateState())


def _assert_no_leak(projected: GameState, viewing_player_id: str) -> None:
    """Niezmiennik końcowy (R5.4): żadna cudza prywatna lista nie może być niepusta.

    Rzuca ``VisibilityError``, jeśli dla któregokolwiek gracza ≠ viewer jakakolwiek
    prywatna lista pozostała niepusta.
    """
    for player_id, player in projected.players.items():
        if player_id == viewing_player_id:
            continue
        private = getattr(player, _PRIVATE_FIELD)
        for field in _PRIVATE_LIST_FIELDS:
            if getattr(private, field):
                raise VisibilityError(
                    "Visibility violation: private list "
                    f"'{field}' of player '{player_id}' was not redacted."
                )


# --- Projekcja ścisła (gra sieciowa, RULES.md 44.3) ----------------------------------------

HIDDEN_CARD = "hidden"
"""Zaślepka karty w zakrytej talii: długość talii jawna, kolejność i skład — nie."""


_HIDDEN_DECKS = ("action_card_deck", "secret_objective_deck", "agenda_deck", "relic_deck")
_HIDDEN_OBJECTIVE_DECKS = ("stage1_deck", "stage2_deck")
_HIDDEN_DECK_PILES = ("exploration_deck",)


def _hide(cards: list[str]) -> list[str]:
    return [HIDDEN_CARD] * len(cards)


def project_strict(state: GameState, viewing_player_id: str | None) -> GameState:
    """Projekcja dla klienta sieciowego: TYLKO to, co ten gracz może wiedzieć (RULES.md 44.3).

    Ponad ``project_for_viewer`` (cudze ręce → liczniki) ukrywa też:

    * kolejność i skład zakrytych talii (karty akcji, agendy, tajne cele, cele etapu I/II,
      relikty, eksploracja) — zostaje sama długość (zaślepki ``HIDDEN_CARD``);
    * ziarno RNG (``rng_seed``) — znając je, dałoby się przewidzieć kości;
    * cudze decyzje (``pending_offers``) — zostaje kto/czy obowiązkowa, bez etykiety i kontekstu;
    * roboczy szkic karty strategii (``pending_strategy.draft``) dla nie-właściciela;
    * parę kart Distant Suns (``exploration.current.candidates``) i oczekującą kartę -
      widzi je tylko eksplorujący (decyzja użytkownika 2026-12-09).

    ``viewing_player_id=None`` = obserwator (żadnej ręki). Czysta funkcja (kopia stanu).
    """
    if viewing_player_id is None or viewing_player_id not in state.players:
        projected = project_all_redacted(state)
    else:
        projected = project_for_viewer(state, viewing_player_id)
    # Projekcja kopii (nie zmiana stanu gry): ogólne ``setattr`` po nazwach, jak redakcja rąk.
    for holder, names in (
        (projected.decks, _HIDDEN_DECKS),
        (projected.objectives, _HIDDEN_OBJECTIVE_DECKS),
    ):
        for name in names:
            setattr(holder, name, _hide(getattr(holder, name)))
    for name in _HIDDEN_DECK_PILES:  # talie per rodzaj (eksploracja: {typ: [karty]})
        piles = getattr(projected.decks, name)
        setattr(projected.decks, name, {kind: _hide(cards) for kind, cards in piles.items()})
    # Copy numbers of the repeated relic still in the deck say how many copies remain and in
    # which order they come - the same hidden information as the deck itself (T-0245).
    projected.decks.relic_copy_queue = {}
    projected.rng_seed = 0
    for offer in projected.pending_offers:
        if offer.player_id != viewing_player_id:
            offer.label = ""
            offer.ctx = {}
    pending = projected.pending_strategy
    if pending is not None and pending.owner_id != viewing_player_id:
        # The "when" marker is public table state (the window already passed), not a hidden
        # choice: dropping it made playability offer Coup d'Etat after its window had closed.
        pending.draft = {k: v for k, v in pending.draft.items() if k == WHEN_FIRED_MARKER}
    # Distant Suns (user decision 2026-12-09): during the pair choice both drawn cards are the
    # explorer's own view. ``card_id`` is one of the candidates, so it is hidden with them; after
    # the choice the chosen card is public (R_exploration notes/2) and the unchosen one goes to the
    # exploration discard pile, which stays public.
    exploration = projected.exploration
    if (
        exploration is not None
        and exploration.player_id != viewing_player_id
        and exploration.current is not None
        and exploration.current.candidates
    ):
        exploration.current.card_id = HIDDEN_CARD
        exploration.current.candidates = _hide(exploration.current.candidates)
    return projected


# --- Inverse of the strict projection: put sampled hidden cards back -------------------------

_HIDDEN_HANDS: tuple[str, ...] = (
    "action_cards",
    "secret_objectives",
    "secret_candidates",
    "promissory_notes",
)
"""Private hands ``project_strict`` empties for other players (their sizes stay in the counts)."""

_EXPLORATION_PREFIX = "exploration_deck:"
"""Deck-map key of one exploration pile in ``fill_hidden(decks=...)``."""


def _seeded(cards: Sequence[str], drawn: Sequence[str], what: str) -> list[str]:
    """Cards for ``what`` that must not contain a placeholder or an empty id."""
    if len(drawn) != sum(1 for card in cards if card == HIDDEN_CARD):
        hidden = sum(1 for card in cards if card == HIDDEN_CARD)
        raise ValueError(f"You gave {len(drawn)} cards for {hidden} hidden places.")
    if any(not card or card == HIDDEN_CARD for card in drawn):
        raise ValueError("The sampled cards must be real cards.")
    return list(drawn)


def _with_hidden(cards: list[str], drawn: Sequence[str], what: str) -> list[str]:
    """Replaces only ``HIDDEN_CARD`` placeholders (visible entries stay exactly as they are)."""
    values = _seeded(cards, drawn, what)
    positions = [index for index, card in enumerate(cards) if card == HIDDEN_CARD]
    filled = list(cards)
    for position, card in zip(positions, values, strict=True):
        filled[position] = card
    return filled


def fill_hidden(
    projected: GameState,
    *,
    hands: Mapping[str, Mapping[str, Sequence[str]]],
    decks: Mapping[str, Sequence[str]],
    rng_seed: int,
) -> GameState:
    """Inverse of ``project_strict``: puts sampled hidden cards back into a projection.

    Pure function on a clone: the input is never mutated. Only hidden data of OTHER players and
    placeholders are touched - a visible card, the viewer's own hand/deck entry or a card that
    is already there stays exactly as it is. Wrong counts are a ``ValueError`` (a half-filled
    state would silently lie about hand/deck sizes).

    Args:
        projected: A state from ``project_strict`` (foreign hands empty, hidden decks replaced
            by ``HIDDEN_CARD`` placeholders, ``rng_seed`` zeroed).
        hands: ``{player_id: {old_private_list: [card_id, ...]}}`` for players other than the
            viewer. Every one of ``_HIDDEN_HANDS`` must be given with exactly the size recorded
            in that player's ``hidden_card_counts``.
        decks: ``{deck_name: [card_id, ...]}``; deck names are the state field names
            (``action_card_deck``, ``secret_objective_deck``, ``agenda_deck``, ``relic_deck``,
            ``stage1_deck``, ``stage2_deck``) and ``exploration_deck:<trait>`` for exploration
            piles. Each list fills the placeholders of that deck in order.
        rng_seed: New engine seed (the projection zeroes it).

    Raises:
        ValueError: unknown player/deck, a hand that is not hidden, a count mismatch, a
            placeholder or an empty id among the sampled cards.

    The deck copy numbers (``DecksState.relic_copy_queue``) are NOT restored: the queue is
    the draw ORDER of a repeated relic, not a card place, and a projection is used for
    decisions and card accounting, never for the central draw. If a filled state is drawn
    from anyway (a test), ``relics.draw_relic`` names the copy with the lowest free number
    instead of losing its identity, so nothing breaks and the order itself is hidden info.
    """
    state = projected.clone()

    for player_id, player_hands in hands.items():
        player = state.players.get(player_id)
        if player is None:
            raise ValueError(messages.UNKNOWN_PLAYER_MESSAGE)
        counts = player.hidden_card_counts
        if not counts:
            raise ValueError("That player has no hidden hands to fill.")
        private = player.private
        unknown = set(player_hands) - set(_HIDDEN_HANDS)
        if unknown:
            raise ValueError("Those cards are not in a hidden hand.")
        missing = set(_HIDDEN_HANDS) - set(player_hands)
        if missing:
            raise ValueError("Some hidden hands are missing.")
        for field in _HIDDEN_HANDS:
            cards = player_hands[field]
            if getattr(private, field):
                raise ValueError("That hand is not hidden.")
            if len(cards) != counts.get(field, 0):
                raise ValueError(
                    f"You gave {len(cards)} cards for a hand of {counts.get(field, 0)}."
                )
            if any(not card or card == HIDDEN_CARD for card in cards):
                raise ValueError("One of the hidden cards is not a real card.")
            setattr(private, field, list(cards))

    decks_left: dict[str, Sequence[str]] = dict(decks)
    for name in _HIDDEN_DECKS:
        drawn = decks_left.pop(name, None)
        if drawn is not None:
            current = getattr(state.decks, name)
            setattr(state.decks, name, _with_hidden(current, drawn, name))
    for name in _HIDDEN_OBJECTIVE_DECKS:
        drawn = decks_left.pop(name, None)
        if drawn is not None:
            current = getattr(state.objectives, name)
            setattr(state.objectives, name, _with_hidden(current, drawn, name))
    piles: dict[str, list[str]] = dict(state.decks.exploration_deck)
    filled_piles = False
    for name in list(decks_left):
        if not name.startswith(_EXPLORATION_PREFIX):
            continue
        trait = name[len(_EXPLORATION_PREFIX) :]
        if trait not in piles:
            raise ValueError("That exploration deck is not known.")
        piles[trait] = _with_hidden(piles[trait], decks_left.pop(name), name)
        filled_piles = True
    if decks_left:
        raise ValueError("One of the deck names is not known.")
    if filled_piles:
        for field in ("exploration_deck",):
            setattr(state.decks, field, piles)

    state.rng_seed = rng_seed
    return state
