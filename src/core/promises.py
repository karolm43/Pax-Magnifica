"""Promise cards (RULES.md 47.9): one player's word to another, remembered and never enforced.

A table aid (user decision 2026-12-23), not a TI4 component and not a promissory note: an own
text and / or debt tokens (47.3), in any phase and turn, neighbour or not. Only the holder ends
a promise. The debt of a private promise lives in its own ledger (``core.debt``, ``private``) and
``core.visibility`` hides text and amounts from everybody but the two players.

Pure functions (``state -> state`` on a clone; ``add`` works on the caller's clone). They never
touch a ``PlayerState``.
"""

from __future__ import annotations

from typing import Literal

from src.core import debt
from src.core.chat import MAX_LENGTH
from src.core.game_state import GameState, Promise, PromiseTerms
from src.core.messages import UNKNOWN_PLAYER_MESSAGE

NOT_YOURS_MESSAGE = "You do not hold an open promise with this number."


def find(state: GameState, promise_id: int) -> Promise | None:
    """The promise with this number (never look one up by its place in the list)."""
    return next((p for p in state.promises if p.id == promise_id), None)


def check_terms(terms: PromiseTerms) -> PromiseTerms:
    """The terms with a trimmed text; a promise needs a text or debt (RULES.md 47.9)."""
    text = terms.text.strip()
    if len(text) > MAX_LENGTH:
        raise ValueError(f"The promise is too long (max {MAX_LENGTH} characters).")
    if terms.tg < 0 or terms.commodities < 0:
        raise ValueError("The number of debt tokens cannot be negative.")
    if not text and not terms.tg and not terms.commodities:
        raise ValueError("Write what you promise or add debt tokens.")
    return PromiseTerms(text=text, tg=terms.tg, commodities=terms.commodities)


def give(
    state: GameState, giver: str, holder: str, terms: PromiseTerms, *, private: bool = False
) -> GameState:
    """``giver`` promises something to ``holder``; its debt tokens change hands at once."""
    new_state = state.clone()
    add(new_state, giver, holder, terms, private=private)
    return new_state


def add(
    state: GameState, giver: str, holder: str, terms: PromiseTerms, *, private: bool
) -> None:
    """``give`` on a state the caller already cloned (MUTATES)."""
    if giver not in state.players or holder not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if giver == holder:
        raise ValueError("A promise goes to another player.")
    checked = check_terms(terms)
    promise = Promise(
        **checked.model_dump(),
        id=max((p.id for p in state.promises), default=0) + 1,
        giver=giver, holder=holder, private=private,
    )
    for kind in debt.DEBT_KINDS:
        if count := debt.owed(promise, kind):
            debt.add_tokens(state, giver, holder, count, kind, private=private)
    state.promises.append(promise)


def close(
    state: GameState, holder: str, promise_id: int, result: Literal["kept", "broken"]
) -> GameState:
    """The holder ends a promise: kept returns its debt tokens, broken leaves them.

    Tokens of this promise that went back by hand before (``Promise.paid``) are not returned
    again, so newer loose debt of the same pair stays where it is.
    """
    new_state = state.clone()
    promise = find(new_state, promise_id)
    if promise is None or promise.holder != holder or promise.state != "open":
        raise ValueError(NOT_YOURS_MESSAGE)
    promise.state = result
    if result == "kept" and promise.giver in new_state.players:
        for kind in debt.DEBT_KINDS:
            held = debt.held_tokens(
                new_state, holder, promise.giver, kind, private=promise.private
            )
            if back := min(debt.owed(promise, kind), held):
                debt.take_tokens(
                    new_state, holder, promise.giver, back, kind, private=promise.private
                )
    return new_state


def reveal(state: GameState, holder: str, promise_id: int) -> GameState:
    """The holder shows the text (never the amounts) of a broken private promise to the table."""
    new_state = state.clone()
    promise = find(new_state, promise_id)
    if (
        promise is None
        or promise.holder != holder
        or not promise.private
        or promise.state != "broken"
        or promise.revealed
    ):
        raise ValueError("You can only show a private promise that was broken.")
    if not promise.text:
        raise ValueError("This promise has no text to show.")
    promise.revealed = True
    return new_state
