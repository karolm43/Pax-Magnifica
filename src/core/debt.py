"""Żetony długu (debt) (debt tokens) — nieformalna zasada stołu, NIE reguła TI4 (RULES.md 47.3).

Gracze zwyczajowo oddają sobie małe żetony kontroli (te od planet bez jednostek) jako
niewiążące obietnice/długi: obiecane 3 trade goods = 3 żetony wystawcy u wierzyciela. To
tylko PAMIĘĆ STOŁU — silnik niczego nie egzekwuje (żadnego wpływu na zasoby), więc:

* nie wymagają sąsiedztwa, tury ani fazy (można obiecywać każdemu, w każdej chwili);
* dwa rodzaje (decyzja dyrektora 2026-12-21): ``tg`` (trade goods) i ``commodities``;
* wystawca oddaje wierzycielowi N swoich żetonów (``give_debt_tokens``);
* wierzyciel zwraca żetony wystawcy, gdy dług spłacony/odpuszczony (``return_debt_tokens``).

Stan: ``GameState.debt_tokens`` = ``{holder_id: {issuer_id: {kind: liczba}}}``. Stare zapisy
(``{holder: {issuer: liczba}}``) migracja zapisu zamienia na rodzaj ``tg``. Funkcje CZYSTE
(``state -> state``, na klonie).

``private=True`` works on ``GameState.private_debt_tokens``: the tokens of private promises
(RULES.md 47.9), the same shape in a ledger of its own that only the two players see.
"""

from __future__ import annotations

from src.core.game_state import GameState, Promise
from src.core.messages import UNKNOWN_PLAYER_MESSAGE

DEBT_KINDS: tuple[str, ...] = ("tg", "commodities")


def _require_pair(state: GameState, issuer_id: str, holder_id: str, count: int) -> None:
    for pid in (issuer_id, holder_id):
        if pid not in state.players:
            raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if issuer_id == holder_id:
        raise ValueError("Debt tokens go between two different players.")
    if count < 1:
        raise ValueError("The number of debt tokens must be at least 1.")


def _require_kind(kind: str) -> None:
    if kind not in DEBT_KINDS:
        raise ValueError(
            f"Unknown debt token kind '{kind}' (expected one of {', '.join(DEBT_KINDS)})."
        )


def _ledger(state: GameState, private: bool) -> dict[str, dict[str, dict[str, int]]]:
    return state.private_debt_tokens if private else state.debt_tokens


def held_tokens(
    state: GameState, holder_id: str, issuer_id: str, kind: str = "tg", *, private: bool = False
) -> int:
    """Ile żetonów ``issuer_id`` danego rodzaju trzyma aktualnie ``holder_id``."""
    _require_kind(kind)
    return _ledger(state, private).get(holder_id, {}).get(issuer_id, {}).get(kind, 0)


def give_debt_tokens(
    state: GameState,
    issuer_id: str,
    holder_id: str,
    count: int,
    kind: str = "tg",
    *,
    private: bool = False,
) -> GameState:
    """Wystawca ``issuer_id`` oddaje ``holder_id`` ``count`` swoich żetonów długu danego rodzaju."""
    new_state = state.clone()
    add_tokens(new_state, issuer_id, holder_id, count, kind, private=private)
    return new_state


def add_tokens(
    state: GameState, issuer_id: str, holder_id: str, count: int, kind: str, *, private: bool
) -> None:
    """``give_debt_tokens`` on a state the caller already cloned (MUTATES)."""
    _require_pair(state, issuer_id, holder_id, count)
    _require_kind(kind)
    by_kind = _ledger(state, private).setdefault(holder_id, {}).setdefault(issuer_id, {})
    by_kind[kind] = by_kind.get(kind, 0) + count


def return_debt_tokens(
    state: GameState,
    holder_id: str,
    issuer_id: str,
    count: int,
    kind: str = "tg",
    *,
    private: bool = False,
) -> GameState:
    """Posiadacz ``holder_id`` zwraca wystawcy ``issuer_id`` ``count`` jego żetonów danego rodzaju.

    Raises:
        ValueError: Gdy posiadacz nie trzyma tylu żetonów tego wystawcy (tego rodzaju).
    """
    new_state = state.clone()
    take_tokens(new_state, holder_id, issuer_id, count, kind, private=private)
    return new_state


def take_tokens(
    state: GameState, holder_id: str, issuer_id: str, count: int, kind: str, *, private: bool
) -> None:
    """``return_debt_tokens`` on a state the caller already cloned (MUTATES)."""
    _require_pair(state, issuer_id, holder_id, count)
    _require_kind(kind)
    have = held_tokens(state, holder_id, issuer_id, kind, private=private)
    if count > have:
        raise ValueError(f"Cannot return {count} debt tokens - only {have} held.")
    ledger = _ledger(state, private)
    by_issuer = ledger[holder_id][issuer_id]
    if have - count > 0:
        by_issuer[kind] = have - count
    else:
        del by_issuer[kind]
        if not by_issuer:
            del ledger[holder_id][issuer_id]
            if not ledger[holder_id]:
                del ledger[holder_id]
    _note_paid(state, holder_id, issuer_id, have - count, kind, private)


def owed(promise: Promise, kind: str) -> int:
    """Debt tokens of ``promise`` that nobody returned by hand yet (RULES.md 47.9)."""
    return int(getattr(promise, kind)) - promise.paid.get(kind, 0)


def _note_paid(
    state: GameState, holder_id: str, issuer_id: str, left: int, kind: str, private: bool
) -> None:
    """Writes tokens returned by hand down on the open promises they belong to (MUTATES).

    Tokens carry no promise number: loose ones count as returned first, then those of the oldest
    open promise. Written down at once, because later loose debt would hide the difference.
    """
    pair = sorted(
        (
            p for p in state.promises
            if p.state == "open"
            and (p.giver, p.holder, p.private) == (issuer_id, holder_id, private)
        ),
        key=lambda p: p.id,
    )
    missing = sum(owed(p, kind) for p in pair) - left
    for promise in pair:
        if missing <= 0:
            return
        if part := min(missing, owed(promise, kind)):
            promise.paid[kind] = promise.paid.get(kind, 0) + part
            missing -= part
