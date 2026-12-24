"""Hold-rewind (RULES.md 53.7): zagranie karty reakcji W OKNIE, KTÓRE JUŻ MINĘŁO.

Gra nie czeka na reakcje (kolejka poszła dalej). Gracz z kartą reakcji (KAŻDA karta akcji z oknem
when / after / at start... poza Sabotage - ``reaction_cards.is_rewindable``) wybiera ze stosu
migawek ``EventStore`` krok, w którym chciał ją zagrać, a silnik w JEDNYM commicie cofa stan do
tej migawki (późniejsze kroki odpadają, historia się rozgałęzia) i od razu zagrywa kartę
w tamtym oknie.

ZAKAZ OSZUSTWA - cofać wolno tylko, gdy na drodze od migawki do teraźniejszości NIE nastąpiło:
rzut kośćmi, ujawnienie informacji ukrytej (talie, dobranie kart do ręki), zmiana fazy/rundy,
wcześniejszy hold-rewind lub zagranie karty (zmiana stosu odrzuconych), a od migawki nie dzieli
nas więcej niż ``MAX_REWIND_STEPS`` kroków. Test kroku: :func:`is_irreversible_step`.

Moduł jest CZYSTY (bez IO): dostaje łańcuch migawek ``(seq, label, stan)`` od najstarszej do
bieżącej; zapis historii robi ``api/state_service`` (``replace_state(branch_from=...)``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass
from typing import Any

from src.core import action_cards, bot_seat, messages, reaction_cards, settle_labels
from src.core.components import ActionCardDef, ComponentCategory
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry

MAX_REWIND_STEPS = 8  # decyzja użytkownika: najwyżej 8 kroków wstecz
CHAIN_LIMIT = MAX_REWIND_STEPS + 2  # tyle migawek czytamy ze stosu (+1 do wykrycia limitu)
REWIND_LABEL_PREFIX = "hold-rewind"  # etykieta zatwierdzenia po cofnięciu (zakaz kolejnego)
# One neutral wording for every protective-pause stop (pass and queued play alike, 54.17):
# it must never reveal that a play was queued in the pause.
PAUSE_REASON = "Inside a protective reaction pause"


@dataclass(frozen=True)
class Snapshot:
    """Migawka historii: numer, etykieta zatwierdzenia i stan."""

    seq: int
    label: str
    state: GameState


@dataclass(frozen=True)
class Reachable:
    """Migawka dostępna dla cofnięcia i liczba kroków wstecz od teraźniejszości (0 = teraz)."""

    index: int
    snapshot: Snapshot
    steps_back: int


def _revealed_between(prev: GameState, nxt: GameState) -> bool:
    """Whether hidden information was shown in this step (T-0887 attempt 2).

    The public reveal counters (``action_card_reveal`` / ``card_reveal`` / ``relic_reveal_seq``)
    grow with every reveal, and the private showings (``revealed_secrets`` — another player's
    secret objectives shown to one player; ``agenda_peek`` — the top/bottom of the agenda deck
    shown to its owner) change hands. Knowledge once shown cannot be unshown by rewinding.
    """

    def seq_of(reveal: object) -> int:
        seq = getattr(reveal, "seq", 0)
        return int(seq) if isinstance(seq, int) else 0

    relic_shown = isinstance(nxt.relic_reveal, dict) and nxt.relic_reveal.get("relicId") is not None
    if (
        seq_of(prev.action_card_reveal) != seq_of(nxt.action_card_reveal)
        or seq_of(prev.card_reveal) != seq_of(nxt.card_reveal)
        # An empty relic deck also raises the seq while showing nothing (relics.record_reveal
        # with relic=None): only an actual shown relic is a stop.
        or (prev.relic_reveal_seq != nxt.relic_reveal_seq and relic_shown)
    ):
        return True
    for player_id, player in nxt.players.items():
        before = prev.players.get(player_id)
        if before is None:
            continue
        if (
            player.private.revealed_secrets != before.private.revealed_secrets
            or player.private.agenda_peek != before.private.agenda_peek
            or player.private.agenda_peek_bottom != before.private.agenda_peek_bottom
        ):
            return True
    return False


def is_irreversible_step(prev: GameState, nxt: GameState) -> str | None:
    """Powód, dla którego krok ``prev -> nxt`` blokuje cofanie za siebie (``None`` = czysty).

    Blokują: rzut kośćmi (licznik RNG / rzutów na stół), zmiana talii (dobranie, tasowanie,
    podgląd) albo stosu odrzuconych kart akcji (zagranie karty, wcześniejszy hold-rewind),
    dobranie karty do ręki, zmiana fazy lub rundy, ujawnienie informacji ukrytej,
    trwający ``held_play``.
    """
    if (
        prev.rng_seed != nxt.rng_seed
        or prev.rng_counter != nxt.rng_counter
        or prev.table_roll_seq != nxt.table_roll_seq
    ):
        return "Dice were rolled"
    if prev.phase != nxt.phase or prev.round_number != nxt.round_number:
        return "The game phase changed"
    prev_decks, next_decks = prev.decks.model_dump(), nxt.decks.model_dump()
    discard = "action_card_discard"
    if any(prev_decks[key] != next_decks[key] for key in prev_decks if key != discard):
        return "A deck was drawn from or shuffled"
    for player_id, player in nxt.players.items():
        before = prev.players.get(player_id)
        if before is None:
            continue
        gained = [
            card
            for card in set(player.private.action_cards)
            if player.private.action_cards.count(card) > before.private.action_cards.count(card)
        ]
        if gained:
            return "A player drew a card"
    if _revealed_between(prev, nxt):
        return "A card was revealed"
    skimmed = any(  # Data Skimmer takes discards instead of the pile (RULES.md 62.29)
        player.skimmed_action_cards
        != (prev.players[pid].skimmed_action_cards if pid in prev.players else [])
        for pid, player in nxt.players.items()
    )
    if prev_decks[discard] != next_decks[discard] or skimmed:
        return "An action card was played"
    if prev.held_play != nxt.held_play:
        return "A played card is waiting for a response"
    # Attempt 4/fix 7b: a step that changes the protective-pause queue, or stands inside an
    # open protective pause, is irreversible - rewinding over it would silently drop a
    # queued play (the owner's or another player's) submitted in that pause. (A pause
    # merely OPENING in ``nxt`` does not block: the step that opened it closed some other
    # window legitimately rewindable - e.g. the assignment step before the next roll.)
    # Attempt 5/blocker 1: ONE neutral wording for both cases - the reason reaches every
    # seat (candidates limitReason, play 422), so it must not reveal that a play queued.
    if prev.queued_plays != nxt.queued_plays or prev.reaction_pause is not None:
        return PAUSE_REASON
    return None


StateAt = Callable[[int], GameState]


def pause_segment_bounds(
    at: StateAt, index: int, count: int
) -> tuple[int, int, bool]:
    """``(first, last, closed)`` of the pause segment holding snapshot ``index``.

    A segment is a run of snapshots sharing one ``reaction_pause`` key; ``closed`` says a
    snapshot after the run exists in the chain (the window is no longer open at the present).
    ``at`` fetches snapshot states by index (a lazy loader is fine - only the segment's states
    are fetched).
    """
    pause = at(index).reaction_pause
    assert pause is not None
    first = index
    while first > 0:
        before = at(first - 1).reaction_pause
        if before is None or before.key != pause.key:
            break
        first -= 1
    last = index
    while last + 1 < count:
        following = at(last + 1).reaction_pause
        if following is None or following.key != pause.key:
            break
        last += 1
    return first, last, last + 1 < count


def _step_shows_a_play(prev: GameState, nxt: GameState) -> bool:
    """Fail-closed evidence that something was PLAYED in a pause step (T-0887 attempt 2).

    A queued play that queues, closes the pause and drains inside one commit leaves no queue
    and no ``pause.played`` mark behind, and a promissory note, a faction component or a Salvage
    Yard card (purged, never discarded) may not touch the action discard pile at all. So the
    test reads every public trace such a resolution leaves: every deck, the yard's legendary
    cards, held plays, hands (a play takes a card or note out of a hand), component costs
    (tokens, trade goods, exhausted leaders/technologies), the queued-resolution ability notes
    (``queued_resolved``, ``queued_plays._note_resolved``) and any other new ability note except
    the settled-close pass record and lapsed-offer notes. When in doubt the step shows a play
    and the window is NOT empty.

    Deliberately NOT evidence: the queue itself changing. A queued play that came back
    UNPLAYED (returned to hand at the drain) leaves the segment empty on purpose - the card is
    back in the hand, and classifying/refusing on the queue change would tell the table that
    somebody queued something in the window (54.17). A queued play that LANDED is caught by
    its drain traces (discard, hands, decks, costs, resolution notes), and one still pending
    at the close is caught by :func:`pause_segment_played`'s closing-snapshot check.
    """
    if prev.decks.model_dump() != nxt.decks.model_dump():
        return True
    if prev.legendary_cards != nxt.legendary_cards:
        return True
    if (
        prev.held_play != nxt.held_play
        or prev.released_hold_window_key != nxt.released_hold_window_key
    ):
        return True
    if prev.queued_play_passes != nxt.queued_play_passes:
        return True
    if _revealed_between(prev, nxt):
        return True
    for player_id in set(prev.players) | set(nxt.players):
        before, after = prev.players.get(player_id), nxt.players.get(player_id)
        if before is None or after is None:
            return True
        if sorted(after.private.action_cards) != sorted(before.private.action_cards):
            return True
        if sorted(after.private.promissory_notes) != sorted(before.private.promissory_notes):
            return True
        if after.skimmed_action_cards != before.skimmed_action_cards:
            return True
        # Component costs: an immediate faction-component use may leave ONLY its cost behind
        # (exhausted leader/technology/breakthrough, a spent token or trade goods).
        if (
            after.strategic_cc != before.strategic_cc
            or after.tactical_cc != before.tactical_cc
            or after.fleet_cc != before.fleet_cc
            or after.trade_goods != before.trade_goods
            or after.leader_states != before.leader_states
            or after.leader_trade_goods != before.leader_trade_goods
            or after.breakthrough_exhausted != before.breakthrough_exhausted
            or after.exhausted_technologies != before.exhausted_technologies
            or after.exhausted_relics != before.exhausted_relics
        ):
            return True
    if nxt.ability_note_seq != prev.ability_note_seq:
        fresh = [
            entry
            for entry in nxt.ability_notes
            if isinstance(entry.get("seq"), str)
            and entry["seq"].isdigit()
            and int(entry["seq"]) > prev.ability_note_seq
        ]
        gained = nxt.ability_note_seq - prev.ability_note_seq
        if len(fresh) < gained or any(
            # A lapsed-offer note is bookkeeping, not a play in this window.
            not entry.get("lapsed")
            and (entry.get("component") != "reactions:passed" or entry.get("queued_resolved"))
            for entry in fresh
        ):
            return True
    return False


def pause_segment_played(at: StateAt, first: int, last: int) -> bool:
    """Whether any play landed in pause snapshots ``first..last`` or their closing step."""
    for step in range(first, last + 1):
        inside = at(step).reaction_pause
        if inside is not None and inside.played:
            return True
        if _step_shows_a_play(at(step), at(step + 1)):
            return True
    # A play still QUEUED at the close has not landed and not returned: crossing the segment
    # would silently drop it, so the window is not empty. (Returned plays are gone from the
    # closing snapshot and stay empty on purpose - see _step_shows_a_play.)
    key = at(first).reaction_pause.key  # type: ignore[union-attr]
    return any(entry.window_key == key for entry in at(last + 1).queued_plays)


def empty_closed_pause_steps(states: Sequence[GameState]) -> set[int]:
    """Step indices (``states[i] -> states[i + 1]``) inside a protective pause that has CLOSED
    in this chain without any play (user decision 2026-12-23, T-0887).

    A pause segment is a run of snapshots sharing one ``reaction_pause`` key. When the run is
    followed by a snapshot after its close, and no step inside the run or the closing step shows
    a play (fail-closed, :func:`pause_segment_played`), the whole run - passes, waits and the
    close - is transparent to rewinding and to player Undo: the window may be reached again. A
    segment still OPEN at the end of the chain stays opaque (a pass and a queued play inside it
    must stay indistinguishable, 54.17), and so does a segment that closed with a play. The
    anti-cheat checks of :func:`is_irreversible_step` (dice, draws, phase, plays, reveals,
    ``held_play``) still apply to every step; this set only lifts the pause clause.
    """
    transparent: set[int] = set()
    index = 0
    while index < len(states):
        if states[index].reaction_pause is None:
            index += 1
            continue
        first, last, closed = pause_segment_bounds(states.__getitem__, index, len(states))
        index = last + 1
        if closed and not pause_segment_played(states.__getitem__, first, last):
            transparent.update(range(first, last + 1))
    return transparent


def reachable_snapshots(
    chain: Sequence[Snapshot], player_id: str | None = None
) -> tuple[list[Reachable], str | None]:
    """Migawki, do których wolno się cofnąć (od najnowszej = teraz do najstarszej) + powód limitu.

    ``chain`` = ostatnie migawki od najstarszej do bieżącej. Drugi element wyniku to powód,
    dla którego dalsze cofanie jest zablokowane (``None``, gdy nic nie blokuje w obrębie łańcucha).
    """
    if not chain:
        return [], None
    last = len(chain) - 1
    if chain[last].state.held_play is not None:
        return [], "A played card is waiting for a response"
    transparent = empty_closed_pause_steps([snapshot.state for snapshot in chain])
    found = [Reachable(last, chain[last], 0)]
    for index in range(last - 1, -1, -1):
        steps = last - index
        if steps > MAX_REWIND_STEPS:
            return found, f"Limit of {MAX_REWIND_STEPS} steps back"
        if (
            player_id is not None
            and chain[index + 1].label == settle_labels.seat_returned_label(player_id)
        ):
            return found, settle_labels.SEAT_RETURN_WALL_REASON
        reason = is_irreversible_step(chain[index].state, chain[index + 1].state)
        if reason == PAUSE_REASON and index in transparent:
            reason = None  # a protective window that closed without a play may be re-entered
        if reason is None and chain[index + 1].label.startswith(REWIND_LABEL_PREFIX):
            reason = "An earlier hold-rewind"
        if reason is not None:
            return found, reason
        found.append(Reachable(index, chain[index], steps))
    return found, None


def _future_of(chain: Sequence[Snapshot], index: int) -> GameState | None:
    """Stan tuż PO migawce (krok, który cofamy); ``None`` dla bieżącej."""
    return chain[index + 1].state if index + 1 < len(chain) else None


def _scope(chain: Sequence[Snapshot], index: int) -> Any:
    future = _future_of(chain, index)
    return reaction_cards.hindsight_scope(future) if future is not None else nullcontext()


def _cards_at(
    chain: Sequence[Snapshot],
    item: Reachable,
    registry: StaticDataRegistry,
    player_id: str,
    hand_now: Sequence[str],
) -> list[dict[str, Any]]:
    """Karty hold-rewind z ręki (teraz i w migawce) zagrywalne w migawce ``item``.

    Cheap path (T-0887): the snapshot's open windows are asked ONCE, and only hand cards whose
    timing point answers one of them are judged in full (``action_cards.card_playable``, inside
    the hindsight scope, so a card is still judged by what happened after the snapshot). The old
    path evaluated the whole hand per snapshot.
    """
    state = item.snapshot.state
    if player_id not in state.players:
        return []
    windows = reaction_cards.open_windows(state)
    if not windows:
        return []
    points = {(window.event, window.moment) for window in windows}
    shortlist: list[str] = []
    for card_id in dict.fromkeys(hand_now):
        if not reaction_cards.is_rewindable(registry, card_id):
            continue
        spec = reaction_cards.spec_for(registry, card_id)
        if spec is not None and spec.points and not (set(spec.points) & points):
            continue
        shortlist.append(card_id)
    cards: list[dict[str, Any]] = []
    with _scope(chain, item.index):
        for card_id in shortlist:
            if not action_cards.card_playable(state, registry, player_id, card_id):
                continue
            definition = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
            cards.append(
                {
                    "card_id": card_id,
                    "name": (definition.name if definition is not None else None) or card_id,
                    "window": (
                        definition.window
                        if isinstance(definition, ActionCardDef) and definition.window
                        else ""
                    ),
                }
            )
    return cards


def just_passed(
    chain: Sequence[Snapshot], registry: StaticDataRegistry, player_id: str
) -> dict[str, int]:
    """Karty hold-rewind grywalne w oknie, które minęło OSTATNIM krokiem: ``{card_id: seq}``.

    Okno „when another player chooses a strategy card" (Public Disgrace) itp. zamyka się samym
    krokiem rywala, więc „teraz" karta nie ma okna. Dok ręki traktuje ją jak reakcję na ten krok:
    podnosi ją i zagrywa przez hold-rewind do migawki ``seq`` (1 krok wstecz). Starsze kroki
    zostają dla przycisku Hold (:func:`candidates`).
    """
    if len(chain) < 2:
        return {}
    me_now = chain[-1].state.players.get(player_id)
    if me_now is None:
        return {}
    reach, _limit = reachable_snapshots(chain[-2:], player_id)
    previous = next((item for item in reach if item.steps_back == 1), None)
    if previous is None:
        return {}
    return {
        str(card["card_id"]): previous.snapshot.seq
        for card in _cards_at(chain[-2:], previous, registry, player_id,
                              me_now.private.action_cards)
    }


def candidates(
    chain: Sequence[Snapshot], registry: StaticDataRegistry, player_id: str
) -> tuple[list[dict[str, Any]], str | None]:
    """Kroki z kartami hold-rewind zagrywalnymi w TYM stanie: ``(kroki, limitReason)``.

    Karta musi być w ręce gracza TERAZ i w migawce. Krok = ``seq``, etykieta, runda, faza,
    ``stepsBack`` i lista kart ``{card_id, name, window}`` (od najnowszej migawki do najstarszej).
    """
    if not chain:
        return [], None
    current = chain[-1].state
    me_now = current.players.get(player_id)
    if me_now is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    reach, limit = reachable_snapshots(chain, player_id)
    steps: list[dict[str, Any]] = []
    for item in reach:
        cards = _cards_at(chain, item, registry, player_id, me_now.private.action_cards)
        if cards:
            future = _future_of(chain, item.index)
            pause = item.snapshot.state.reaction_pause
            window_label = (
                pause.label
                if pause is not None
                and item.steps_back > 0
                and (current.reaction_pause is None or current.reaction_pause.key != pause.key)
                else None
            )
            steps.append(
                {
                    "seq": item.snapshot.seq,
                    "label": item.snapshot.label,
                    "nextLabel": chain[item.index + 1].label if future is not None else None,
                    # Numer cofanego kroku - front opisuje go wpisem feedu Activity o tym ``seq``.
                    "nextSeq": chain[item.index + 1].seq if future is not None else None,
                    "round": item.snapshot.state.round_number,
                    "phase": item.snapshot.state.phase.name.lower(),
                    "stepsBack": item.steps_back,
                    "windowLabel": window_label,
                    "cards": cards,
                }
            )
    return steps, limit


def _locate(
    chain: Sequence[Snapshot], seq: int, player_id: str | None = None
) -> Reachable:
    reach, limit = reachable_snapshots(chain, player_id)
    for item in reach:
        if item.snapshot.seq == seq:
            return item
    if any(snapshot.seq == seq for snapshot in chain):
        raise ValueError(f"You cannot go back to that point: {limit or 'it is out of reach'}.")
    raise ValueError("That moment is no longer in the history.")


def snapshot_state(
    chain: Sequence[Snapshot], seq: int, player_id: str | None = None
) -> tuple[GameState, int]:
    """Stan migawki ``seq`` (tylko dostępnej) i jej indeks w łańcuchu - do formularza karty.

    Raises:
        ValueError: Migawka poza zasięgiem cofania (zakaz oszustwa / limit kroków).
    """
    item = _locate(chain, seq, player_id)
    return item.snapshot.state, item.index


def inputs_at(
    chain: Sequence[Snapshot], registry: StaticDataRegistry, player_id: str, card_id: str, seq: int
) -> tuple[bool, list[dict[str, Any]]]:
    """Formularz karty liczony na migawce ``seq`` (opcje z tamtego stanu)."""
    state, index = snapshot_state(chain, seq, player_id)
    _require_hand(chain, player_id, card_id)
    if index != len(chain) - 1 and not reaction_cards.is_rewindable(registry, card_id):
        raise ValueError("This card cannot be played by going back in time.")
    with _scope(chain, index):
        return action_cards.card_inputs(state, registry, player_id, card_id)


def _require_hand(chain: Sequence[Snapshot], player_id: str, card_id: str) -> None:
    current = chain[-1].state
    player = current.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if card_id not in player.private.action_cards:
        raise ValueError(
            f"You do not have {messages.action_card_name(None, card_id)} in your hand."
        )


def play_at(
    chain: Sequence[Snapshot],
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    seq: int,
    params: Mapping[str, Any] | None = None,
    *,
    actor_id: str | None = None,
    now: float | None = None,
) -> tuple[GameState, bool]:
    """Cofa stan do migawki ``seq`` i zagrywa tam kartę; zwraca ``(nowy stan, implemented)``.

    Wynik jest następcą migawki ``seq`` (zapis: ``replace_state(branch_from=seq)``). Zegar
    szachowy NIE cofa się (czas rzeczywisty minął). Błąd = ``ValueError`` i zero zmian.

    Raises:
        ValueError: Cofnięcie zabronione (kości, talie, faza, wcześniejszy rewind/zagranie,
            limit kroków), karta spoza ręki albo nieobsługiwana przez hold-rewind, złe parametry.
    """
    if actor_id is not None and actor_id != player_id:
        raise ValueError(f"{actor_id} cannot play a card for {player_id}.")
    if not chain:
        raise ValueError("There is no history to go back to.")
    item = _locate(chain, seq, player_id)
    _require_hand(chain, player_id, card_id)
    rewinding = item.index != len(chain) - 1
    if rewinding and not reaction_cards.is_rewindable(registry, card_id):
        raise ValueError("This card cannot be played by going back in time.")
    with _scope(chain, item.index):
        new_state, implemented = action_cards.play_action_card(
            item.snapshot.state, registry, player_id, card_id, params or {}, actor_id=actor_id,
            now=now,
        )
    new_state.clock = chain[-1].state.clock.model_copy(deep=True)
    # RULES 65.10: the cover belongs to the connection, not the history — rewinding across a
    # cover (or a return) must neither bring it back nor remove it.
    bot_seat.preserve_covers(new_state, chain[-1].state)
    return new_state, implemented
