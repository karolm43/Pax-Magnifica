"""Promissory notes: ręka i strefa gry — JEDYNE miejsce zmiany (RULES.md 43.1a, C9).

Pola chronione przez strażnika (``tests/test_central_points.py``): ``private.promissory_notes``
(ręka, tajna) i ``promissory_notes_in_play`` (strefa gry, jawna). Funkcje MUTUJĄ przekazany
stan — wołający pracuje na klonie. Walidacja legalności transakcji zostaje w ``transaction.py``;
tu tylko sama zmiana stanu (punkt zaczepienia hooków: zagranie, przekazanie, zwrot notki).
"""

from __future__ import annotations

from src.core import triggers
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState


def set_hand(state: GameState, player_id: str, notes: list[str]) -> None:
    """Ustawia rękę promissory notes gracza (setup: wspólne + frakcyjna)."""
    state.players[player_id].private.promissory_notes = list(notes)


def transfer(
    state: GameState,
    giver_id: str,
    receiver_id: str,
    note_id: str,
    *,
    transaction: bool = False,
) -> None:
    """Przenosi notkę z ręki ``giver_id`` do ręki ``receiver_id`` (transakcja).

    ``transaction`` = the give is part of a deal: only then does the PAX Pax Magnifica law bar
    receiving one's own Ceasefire (user decision 2026-12-08).

    Raises:
        ValueError: Gdy dawca nie trzyma notki w ręce.
    """
    giver_hand = state.players[giver_id].private.promissory_notes
    if note_id not in giver_hand:
        raise ValueError(f"Player {giver_id} does not hold the promissory note '{note_id}'.")
    if not can_receive(state, receiver_id, note_id, transaction=transaction):
        raise ValueError(
            "That player cannot be given this promissory note (Hubris: no Alliance notes)."
        )
    giver_hand.remove(note_id)
    state.players[receiver_id].private.promissory_notes.append(note_id)
    triggers.fire(
        state, GameEvent.COMPONENT_GAINED, Moment.WHEN, subject=receiver_id,
        ctx={"player": receiver_id, "component": f"promissory_notes:{note_id}"},
    )
    # „When you receive this card … place it faceup in your play area" (RULES.md 61.2).
    from src.core import promissory_play  # lokalnie: promissory_play importuje ten moduł

    promissory_play.on_received(state, receiver_id, note_id, giver_id=giver_id)


def gain_into_hand(state: GameState, player_id: str, note_id: str) -> None:
    """A note enters the game into its owner's hand (a faction coming into play - the Obsidian's
    Malevolency, RULES.md 62.30). Nothing when someone already holds it."""
    held = any(
        note_id in p.private.promissory_notes or note_id in p.promissory_notes_in_play
        for p in state.players.values()
    )
    if not held:
        state.players[player_id].private.promissory_notes.append(note_id)


def purge_everywhere(state: GameState, note_id: str) -> None:
    """The note leaves the game from any hand or play area (a faction purged - the Firmament's
    Black Ops, RULES.md 62.30)."""
    for player in state.players.values():
        if note_id in player.private.promissory_notes:
            player.private.promissory_notes.remove(note_id)
        if note_id in player.promissory_notes_in_play:
            player.promissory_notes_in_play = [
                n for n in player.promissory_notes_in_play if n != note_id
            ]
    if note_id not in state.decks.purged:
        state.decks.purged.append(note_id)


def can_receive(
    state: GameState, receiver_id: str, note_id: str, *, transaction: bool = False
) -> bool:
    """Whether ``receiver_id`` may be given ``note_id`` - hook FORBID ``promissory.cannot_receive``
    (templates; Hubris forbids other players' Alliance notes, RULES.md 62.23).

    ``transaction`` tells the hook the give is part of a transaction: the PAX Pax Magnifica,
    Bellum Gloriosum law bans only transaction receipts of one's own Ceasefire, so a forced
    give outside a transaction is allowed (user decision 2026-12-08)."""
    from src.core import promissory_play, rules_hooks  # local: both import this module

    registry = rules_hooks.bound_registry()
    if registry is None:
        return True
    try:
        template, owner = promissory_play.resolve(state, registry, note_id)
    except ValueError:
        return True
    forbidden = rules_hooks.forbidden(
        rules_hooks.POINT_PROMISSORY_CANNOT_RECEIVE, state, receiver_id,
        {"note": note_id, "owner": owner or "", "transaction": transaction},
    )
    return template not in forbidden


def giveable(
    state: GameState, giver_id: str, receiver_id: str, *, transaction: bool = False
) -> list[str]:
    """Notes of ``giver_id``'s hand that ``receiver_id`` may be given (forced gives - F_mahact
    hubris 1: only an Alliance left = nothing to give)."""
    hand = state.players[giver_id].private.promissory_notes
    return [
        n for n in hand
        if can_receive(state, receiver_id, n, transaction=transaction)
    ]


def purge_from_hand(state: GameState, holder_id: str, note_id: str) -> None:
    """The note leaves the hand for the purge pile (Hubris: "purge your Alliance", 62.23).

    Raises:
        ValueError: The player does not hold the note.
    """
    hand = state.players[holder_id].private.promissory_notes
    if note_id not in hand:
        raise ValueError(f"Player {holder_id} does not hold the promissory note '{note_id}'.")
    hand.remove(note_id)
    state.decks.purged.append(note_id)


def place_in_play(state: GameState, holder_id: str, note_id: str) -> None:
    """Notka z ręki ``holder_id`` ląduje odkryta w jego strefie gry (Alliance, SftT…)."""
    hand = state.players[holder_id].private.promissory_notes
    if note_id in hand:
        hand.remove(note_id)
    player = state.players[holder_id]
    if note_id not in player.promissory_notes_in_play:
        player.promissory_notes_in_play = [*player.promissory_notes_in_play, note_id]


def return_from_hand(state: GameState, holder_id: str, owner_id: str, note_id: str) -> None:
    """Zagrana notka wraca z ręki gracza do ręki właściciela (R_promissory_notes)."""
    hand = state.players[holder_id].private.promissory_notes
    if note_id not in hand:
        raise ValueError(f"Player {holder_id} does not hold the promissory note '{note_id}'.")
    hand.remove(note_id)
    state.players[owner_id].private.promissory_notes.append(note_id)


def return_from_play(state: GameState, holder_id: str, owner_id: str, note_id: str) -> None:
    """Notka ze strefy gry gracza wraca do ręki właściciela (warunek z tekstu notki)."""
    player = state.players[holder_id]
    if note_id not in player.promissory_notes_in_play:
        raise ValueError(f"Player {holder_id} has no '{note_id}' in their play area.")
    player.promissory_notes_in_play = [n for n in player.promissory_notes_in_play if n != note_id]
    state.players[owner_id].private.promissory_notes.append(note_id)


def discard_from_hand(state: GameState, holder_id: str, note_id: str) -> None:
    """Notka z ręki gracza znika z gry (purge)."""
    hand = state.players[holder_id].private.promissory_notes
    if note_id in hand:
        hand.remove(note_id)


def remove_from_play(state: GameState, holder_id: str, note_id: str) -> None:
    """Notka ze strefy gry gracza wraca do pudełka (eliminacja właściciela, R_elimination)."""
    player = state.players[holder_id]
    player.promissory_notes_in_play = [n for n in player.promissory_notes_in_play if n != note_id]
