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
"""

from __future__ import annotations

from src.core.game_state import GameState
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


def held_tokens(
    state: GameState, holder_id: str, issuer_id: str, kind: str = "tg"
) -> int:
    """Ile żetonów ``issuer_id`` danego rodzaju trzyma aktualnie ``holder_id``."""
    _require_kind(kind)
    return state.debt_tokens.get(holder_id, {}).get(issuer_id, {}).get(kind, 0)


def give_debt_tokens(
    state: GameState, issuer_id: str, holder_id: str, count: int, kind: str = "tg"
) -> GameState:
    """Wystawca ``issuer_id`` oddaje ``holder_id`` ``count`` swoich żetonów długu danego rodzaju."""
    _require_pair(state, issuer_id, holder_id, count)
    _require_kind(kind)
    new_state = state.clone()
    by_issuer = new_state.debt_tokens.setdefault(holder_id, {})
    by_kind = by_issuer.setdefault(issuer_id, {})
    by_kind[kind] = by_kind.get(kind, 0) + count
    return new_state


def return_debt_tokens(
    state: GameState, holder_id: str, issuer_id: str, count: int, kind: str = "tg"
) -> GameState:
    """Posiadacz ``holder_id`` zwraca wystawcy ``issuer_id`` ``count`` jego żetonów danego rodzaju.

    Raises:
        ValueError: Gdy posiadacz nie trzyma tylu żetonów tego wystawcy (tego rodzaju).
    """
    _require_pair(state, issuer_id, holder_id, count)
    _require_kind(kind)
    have = held_tokens(state, holder_id, issuer_id, kind)
    if count > have:
        raise ValueError(f"Cannot return {count} debt tokens - only {have} held.")
    new_state = state.clone()
    by_issuer = new_state.debt_tokens[holder_id][issuer_id]
    if have - count > 0:
        by_issuer[kind] = have - count
    else:
        del by_issuer[kind]
        if not by_issuer:
            del new_state.debt_tokens[holder_id][issuer_id]
            if not new_state.debt_tokens[holder_id]:
                del new_state.debt_tokens[holder_id]
    return new_state
