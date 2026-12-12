"""Efekty trwałe z czasem trwania — JEDYNE miejsce zmiany (RULES.md 43.1a, 54).

Efekt („do końca tury”, „w tej walce”, „do końca fazy”...) żyje w
``GameState.active_effects`` i jest
źródłem hooków (``HookSource(effect, key)``), dopóki nie wygaśnie. Wygasanie robi ``triggers.fire``
na zdarzeniach kończących zakres (``triggers.EXPIRY``). Funkcje MUTUJĄ przekazany stan (klon).

Reguła (R_abilities): efekt z określonym czasem trwania zostaje, nawet gdy komponent, który go
wywołał, zniknął z gry — dlatego efekt jest osobnym wpisem, a nie flagą na komponencie.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core.game_events import Duration
from src.core.game_state import ActiveEffect, GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE


def next_id(state: GameState, prefix: str) -> str:
    """Kolejny unikalny identyfikator efektu/oferty (``fx3``, ``of4``) — wspólny licznik stanu."""
    state.effect_seq += 1
    return f"{prefix}{state.effect_seq}"


def add_effect(
    state: GameState,
    key: str,
    scope: Duration,
    *,
    owner: str | None = None,
    data: dict[str, Any] | None = None,
) -> ActiveEffect:
    """Dodaje efekt trwały; ``owner=None`` = dotyczy wszystkich graczy."""
    if owner is not None and owner not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    effect = ActiveEffect(
        id=next_id(state, "fx"),
        key=key,
        scope=scope.value,
        owner=owner,
        created_round=state.round_number,
        data=dict(data or {}),
    )
    state.active_effects = [*state.active_effects, effect]
    return effect


def take_by_keys(state: GameState, keys: frozenset[str] | set[str]) -> list[ActiveEffect]:
    """Removes and returns every effect whose key is in ``keys`` (MUTATES)."""
    held = [e for e in state.active_effects if e.key in keys]
    if held:
        gone = {e.id for e in held}
        state.active_effects = [e for e in state.active_effects if e.id not in gone]
    return held


def put_back(state: GameState, effects: list[ActiveEffect]) -> None:
    """Re-appends effects previously taken with :func:`take_by_keys` (MUTATES)."""
    state.active_effects = [*state.active_effects, *effects]


def remove_effect(state: GameState, effect_id: str) -> bool:
    """Zdejmuje efekt po id; ``False``, gdy takiego nie było."""
    kept = [e for e in state.active_effects if e.id != effect_id]
    removed = len(kept) != len(state.active_effects)
    state.active_effects = kept
    return removed


def remove_by_key(state: GameState, key: str, *, owner: str | None = None) -> int:
    """Zdejmuje wszystkie efekty o danym kluczu (opcjonalnie tylko danego właściciela)."""
    kept = [
        e
        for e in state.active_effects
        if not (e.key == key and (owner is None or e.owner == owner))
    ]
    count = len(state.active_effects) - len(kept)
    state.active_effects = kept
    return count


def rearm(state: GameState, key: str, *, owner: str, flag: str, scope: Duration) -> None:
    """Re-arms a player's effects marked as met: drops ``data[flag]`` and restores ``scope``."""
    for effect in state.active_effects:
        if effect.key == key and effect.owner == owner and effect.data.pop(flag, None):
            effect.scope = scope.value


def amend(
    state: GameState,
    effect_id: str,
    *,
    scope: Duration | None = None,
    data: Mapping[str, Any] | None = None,
) -> bool:
    """Changes one effect in place: its scope and/or its ``data`` flags (MUTATES).

    Bookkeeping helper for callers outside this module (``core/agenda_phase`` marks an Emergency
    Session spent through ``data["granted"]`` and lets a copy whose agenda Pax Magnifica skipped
    outlive the phase, T-0191). ``scope=None`` keeps the scope; ``data=None`` keeps the flags and
    an empty mapping is a data change that writes nothing. Returns ``False`` for an unknown id.
    """
    for effect in state.active_effects:
        if effect.id != effect_id:
            continue
        if scope is not None:
            effect.scope = scope.value
        if data is not None:
            effect.data.update(data)
        return True
    return False


def expire(state: GameState, scope: Duration, *, owner: str | None = None) -> list[ActiveEffect]:
    """Wygasza efekty o danym zakresie (``owner`` ogranicza do efektów tego gracza).

    Returns:
        Lista zdjętych efektów (do dziennika/hooków wygaśnięcia).
    """
    expired = [
        e
        for e in state.active_effects
        if e.scope == scope.value and (owner is None or e.owner == owner)
    ]
    if expired:
        gone = {e.id for e in expired}
        state.active_effects = [e for e in state.active_effects if e.id not in gone]
    return expired


def effects_for(state: GameState, player_id: str, key: str | None = None) -> list[ActiveEffect]:
    """Efekty dotyczące gracza (jego własne i globalne), opcjonalnie o danym kluczu."""
    return [
        e
        for e in state.active_effects
        if (e.owner is None or e.owner == player_id) and (key is None or e.key == key)
    ]


def has_effect(state: GameState, player_id: str, key: str) -> bool:
    """Czy gracza dotyczy efekt o danym kluczu."""
    return bool(effects_for(state, player_id, key))
