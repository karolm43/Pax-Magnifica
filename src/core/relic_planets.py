"""Relikty działające jak karta planety (The Triad) - RULES.md 59.

„This card can be readied and spent as if it were a planet card." Silnik trzyma taki relikt jako
PSEUDO-PLANETĘ o id ``relic:<id>``: płatności (``payment``) i głosowanie (``agenda_phase``) widzą ją
na liście gotowych „planet", a wyczerpanie/odświeżenie idzie przez ``exhaust`` do
``PlayerState.exhausted_relics``. To NIE jest planeta dla innych efektów (nie można na niej stawiać
jednostek, nie ma cech ani specjalności, nie liczy się do celów) - jest poza ``planet_owners``.

Wartość pseudo-planety rejestruje hook relikt (``relic_planets.register``); zasoby i wpływ są
równe. Moduł jest liściem (bez importów silnika), by korzystały z niego ``exhaust`` i ``payment``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

PREFIX = "relic:"

# relikt -> (stan, rejestr, gracz) -> wartość zasobów i wpływu.
ValueFn = Callable[[Any, Any, str], int]
_VALUES: dict[str, ValueFn] = {}
# PAX versions: (źródło modułu, id reliktu) -> wartość (R67.8).
_VARIANT_VALUES: dict[tuple[str, str], ValueFn] = {}
# Relics that only act as a planet for VOTING (the Syncretone: "as if it were a planet with an
# influence value ..." - it is never a resource/influence card to spend). Registration order:
# the id is excluded from payments/production while it stays in the vote list.
_VOTE_ONLY: set[str] = set()
_VARIANT_VOTE_ONLY: set[tuple[str, str]] = set()


def _bound(registry: Any) -> Any:
    """Explicit registry, or the hooks' bound one for call sites that have none."""
    if registry is not None:
        return registry
    from src.core import rules_hooks

    return rules_hooks.bound_registry()


def register(
    relic_id: str, *, variant: str | None = None, spendable: bool = True
) -> Callable[[ValueFn], ValueFn]:
    """Rejestruje relikt jako pseudo-planetę o podanej funkcji wartości.

    ``variant`` = źródło modułu wariantu (``variants.entry_active``, R67.8).
    ``spendable=False`` = the card only votes (the Syncretone): it never appears in payments.
    """
    if variant is not None:
        def decorate_variant(fn: ValueFn) -> ValueFn:
            stored = (variant, relic_id)
            if stored in _VARIANT_VALUES:
                raise ValueError(
                    f"Relic planet already registered for {relic_id} ({variant})."
                )
            _VARIANT_VALUES[stored] = fn
            if not spendable:
                _VARIANT_VOTE_ONLY.add(stored)
            return fn

        return decorate_variant

    def decorate(fn: ValueFn) -> ValueFn:
        if relic_id in _VALUES:
            raise ValueError(f"Relic planet already registered for {relic_id}.")
        _VALUES[relic_id] = fn
        if not spendable:
            _VOTE_ONLY.add(relic_id)
        return fn

    return decorate


def spendable(registry: Any, relic_id: str) -> bool:
    """Czy pseudo-planeta reliktu może być WYDANA (``False`` = tylko głosuje, Syncretone)."""
    reg = _bound(registry)
    if reg is not None:
        from src.core import relic_actions, variants

        key = relic_actions.effect_key(relic_id)
        current = reg.variant_replaced.get(key)
        if current is None:
            own = variants.variant_source_of(reg, key)
            if own is not None:
                return (own, relic_id) not in _VARIANT_VOTE_ONLY
        else:
            return (current, relic_id) not in _VARIANT_VOTE_ONLY
    return relic_id not in _VOTE_ONLY


def value_for(registry: Any, relic_id: str) -> ValueFn | None:
    """Funkcja wartości reliktu w wersji, która jest w grze (``None`` = brak / zastąpiony).

    A value is absolute (not a delta), so with ``inherit_official`` the variant entry wins.
    """
    from src.core import relic_actions, variants

    reg = _bound(registry)
    if reg is None:
        return _VALUES.get(relic_id)
    entries = variants.active_entries(
        reg, relic_actions.effect_key(relic_id), _VALUES.get(relic_id),
        _VARIANT_VALUES, relic_id,
    )
    return entries[-1] if entries else None


def _active_keys(registry: Any) -> list[str]:
    """Relikty zarejestrowane jako pseudo-planety w wersji, która jest w grze."""
    keys = {relic_id for relic_id in _VALUES if value_for(registry, relic_id) is not None}
    keys.update(
        relic_id for _variant, relic_id in _VARIANT_VALUES
        if value_for(registry, relic_id) is not None
    )
    return sorted(keys)


def planet_id(relic_id: str) -> str:
    """Id pseudo-planety reliktu (``relic:<id>``)."""
    return f"{PREFIX}{relic_id}"


def is_pseudo(planet: str) -> bool:
    """Czy ``planet`` to pseudo-planeta (relikt), a nie prawdziwa planeta."""
    return planet.startswith(PREFIX)


def relic_of(planet: str) -> str:
    """Id reliktu z id pseudo-planety."""
    return planet[len(PREFIX):]


def registered(registry: Any = None) -> list[str]:
    """Relikty zarejestrowane jako pseudo-planety (po załadowaniu hooków).

    ``registry`` omitted = the hooks' bound registry (call sites without one).
    """
    from src.core import rules_hooks

    rules_hooks.all_hooks()  # leniwe załadowanie pakietu hooków (rejestruje wartości)
    return _active_keys(_bound(registry))


def values(
    state: Any,
    registry: Any,
    player_id: str,
    *,
    ready_only: bool = False,
    spendable_only: bool = False,
) -> dict[str, int]:
    """Pseudo-planety, które gracz MA (relikt przed nim): ``{relic:<id>: wartość}``.

    ``ready_only`` = JEDNA reguła gotowości: pomiń relikty w ``exhausted_relics``.
    ``spendable_only`` = pomiń relikty tylko do głosowania (Syncretone, ``spendable`` False).
    Bez flag zwraca wszystkie posiadane (także wyczerpane i głosujące-only) - dla list
    wyświetlających stan i dla głosowania.
    """
    player = state.players.get(player_id)
    if player is None:
        return {}
    spent = set(player.exhausted_relics) if ready_only else set()
    found: dict[str, int] = {}
    for relic in registered(registry):
        if relic not in player.relics:
            continue
        if relic in spent:
            continue
        if spendable_only and not spendable(registry, relic):
            continue
        fn = value_for(registry, relic)
        if fn is not None:
            found[planet_id(relic)] = fn(state, registry, player_id)
    return found
