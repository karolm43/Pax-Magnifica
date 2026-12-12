"""Akcje reliktów („ACTION:”) - formularz i wykonanie efektu (RULES.md 59).

Relikt z nagłówkiem ``ACTION`` w tekście karty jest zagrywany jako akcja komponentu
(``component_action``), ale - w odróżnieniu od karty akcji - NIE schodzi z ręki: zostaje przed
graczem, wyczerpuje się albo jest purge'owany przez własny efekt. Efekty rejestrują moduły
``core/hooks/relics_*.py`` przez ``rules_hooks.register_effect("relics:<id>")``.

Moduł jest niezależny od ``component_action`` (ten go woła), żeby nie tworzyć cyklu importów.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any

from src.core import offer_inputs, rules_hooks, variants
from src.core.components import ComponentCategory, RelicDef
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry

# Component action header at the start of a paragraph (relic text may be multi-line, with "> ")
# or after the end of a sentence (Enigmatic Device: "...in your play area. ACTION: ...").
_ACTION_HEADER = re.compile(r"(?:^|\n|[.!?]\s)[>\s]*ACTION:", re.IGNORECASE)


# Powód, dla którego ACTION reliktu nie da się TERAZ użyć (np. wyczerpany, brak celu) albo None.
BlockerFn = Callable[[GameState, StaticDataRegistry, str], str | None]
_BLOCKERS: dict[str, BlockerFn] = {}
# PAX versions: (źródło modułu, id reliktu) -> warunek (R67.8).
_VARIANT_BLOCKERS: dict[tuple[str, str], BlockerFn] = {}


def _active[V](
    official: Mapping[str, V],
    by_variant: Mapping[tuple[str, str], V],
    registry: StaticDataRegistry,
    relic_id: str,
) -> list[V]:
    """Registrations in play for a relic (official first, then the variant delta)."""
    return variants.active_entries(
        registry, effect_key(relic_id), official.get(relic_id), by_variant, relic_id
    )


def blocker(
    relic_id: str, *, variant: str | None = None
) -> Callable[[BlockerFn], BlockerFn]:
    """Rejestruje warunek zagrywalności ACTION reliktu (zwraca powód odmowy albo ``None``).

    Ten sam warunek widzi UI (przeciąganie z zakładki Relics) i silnik przy zagraniu.
    ``variant`` = źródło modułu wariantu (``variants.entry_active``, R67.8).
    """
    if variant is not None:
        def decorate_variant(fn: BlockerFn) -> BlockerFn:
            stored = (variant, relic_id)
            if stored in _VARIANT_BLOCKERS:
                raise ValueError(f"Blocker already registered for {relic_id} ({variant}).")
            _VARIANT_BLOCKERS[stored] = fn
            return fn

        return decorate_variant

    def decorate(fn: BlockerFn) -> BlockerFn:
        if relic_id in _BLOCKERS:
            raise ValueError(f"Blocker already registered for {relic_id}.")
        _BLOCKERS[relic_id] = fn
        return fn

    return decorate


def blockers_for(registry: StaticDataRegistry, relic_id: str) -> list[BlockerFn]:
    """Blokady ACTION reliktu w wersji, która jest w grze (pusto = brak / zastąpiony)."""
    return _active(_BLOCKERS, _VARIANT_BLOCKERS, registry, relic_id)


def blocker_for(
    registry: StaticDataRegistry, relic_id: str
) -> BlockerFn | None:
    """The effective blocker (the variant delta when there is one), for single checks."""
    entries = blockers_for(registry, relic_id)
    return entries[-1] if entries else None


# Relics that are agents (C_relics jrxs455o 1: "JR-XS455-O is an agent. All rules that apply to
# agents apply to JR-XS455-O"). Declared by the relic's hook module.
_AGENT_RELICS: set[str] = set()
_VARIANT_AGENT_RELICS: set[tuple[str, str]] = set()

# Relic agent proxies: (state, player) -> {relic id: leader id} - another player's relic agent
# that this player may use as if it were theirs, the leader's state standing for the relic's
# (Ssruu copies JR-XS455-O - C_relics jrxs455o 1.2, RULES.md 62.22). Registered by hook modules;
# they read the state directly (no hooks).
RelicProxyFn = Callable[[GameState, str], dict[str, str]]
_RELIC_PROXIES: list[RelicProxyFn] = []


def declare_agent_relic(relic_id: str, *, variant: str | None = None) -> None:
    """Marks a relic as an agent (see ``_AGENT_RELICS``).

    ``variant`` = źródło modułu wariantu: the flag counts only for that version (R67.8).
    """
    if variant is None:
        _AGENT_RELICS.add(relic_id)
    else:
        _VARIANT_AGENT_RELICS.add((variant, relic_id))


def is_agent_relic(relic_id: str) -> bool:
    """Whether the relic is an agent (JR-XS455-O) in the game's content set."""
    registry = rules_hooks.bound_registry()
    key = effect_key(relic_id)
    current = registry.variant_replaced.get(key) if registry is not None else None
    if current is not None:
        if (current, relic_id) in _VARIANT_AGENT_RELICS:
            return True
        if not variants.official_active(registry, key):
            return False
    return relic_id in _AGENT_RELICS


# Relics whose card is used "at any time" instead of as an ACTION (PAX Lightrail Ordnance:
# "You may purge this card at any time to destroy 1 of your space docks"). Same variant gate as
# the agent flag: only the card version that declares it is usable outside an action (R67.8).
_ANY_TIME_RELICS: set[str] = set()
_VARIANT_ANY_TIME_RELICS: set[tuple[str, str]] = set()


def declare_any_time(relic_id: str, *, variant: str | None = None) -> None:
    """Marks a relic as usable "at any time" (no turn action, see ``_ANY_TIME_RELICS``).

    ``variant`` = źródło modułu wariantu: the flag counts only for that version (R67.8).
    """
    if variant is None:
        _ANY_TIME_RELICS.add(relic_id)
    else:
        _VARIANT_ANY_TIME_RELICS.add((variant, relic_id))


def is_any_time(relic_id: str) -> bool:
    """Whether the relic's card may be used at any time in the game's content set."""
    registry = rules_hooks.bound_registry()
    key = effect_key(relic_id)
    current = registry.variant_replaced.get(key) if registry is not None else None
    if current is not None:
        if (current, relic_id) in _VARIANT_ANY_TIME_RELICS:
            return True
        if not variants.official_active(registry, key):
            return False
    return relic_id in _ANY_TIME_RELICS


def register_relic_proxy(fn: RelicProxyFn) -> RelicProxyFn:
    """Registers a relic agent proxy provider (see ``_RELIC_PROXIES``)."""
    _RELIC_PROXIES.append(fn)
    return fn


def relic_proxies(state: GameState, player_id: str) -> dict[str, str]:
    """``{relic id: leader id}`` - other players' relic agents this player may use through a
    proxy (never a relic the player has themselves)."""
    rules_hooks.effect_for(effect_key(""))  # loads the hooks package (proxy providers)
    player = state.players.get(player_id)
    found: dict[str, str] = {}
    for fn in _RELIC_PROXIES:
        found.update(fn(state, player_id))
    own = set(player.relics) if player is not None else set()
    return {relic: leader for relic, leader in found.items() if relic not in own}


def relic_proxy(state: GameState, player_id: str, relic_id: str) -> str | None:
    """The leader whose state stands for another player's ``relic_id`` (``None`` = no proxy)."""
    return relic_proxies(state, player_id).get(relic_id)


def usable(state: GameState, player_id: str, relic_id: str) -> bool:
    """Whether the player may use the relic: it is in front of them or copied through a proxy."""
    player = state.players.get(player_id)
    return player is not None and (
        relic_id in player.relics or relic_proxy(state, player_id, relic_id) is not None
    )


def block_reason(
    state: GameState, registry: StaticDataRegistry, player_id: str, relic_id: str
) -> str | None:
    """Powód, dla którego relikt nie może teraz wykonać swojej ACTION (``None`` = może)."""
    rules_hooks.effect_for(effect_key(relic_id))  # wymusza załadowanie pakietu hooków
    for fn in blockers_for(registry, relic_id):
        refusal = fn(state, registry, player_id)
        if refusal is not None:
            return refusal
    return None


def effect_key(relic_id: str) -> str:
    """Klucz komponentu reliktu w rejestrze efektów (``relics:<id>``)."""
    return f"{ComponentCategory.RELIC.value}:{relic_id}"


def relic_def(registry: StaticDataRegistry, relic_id: str) -> RelicDef:
    """Definicja reliktu z katalogu.

    Raises:
        ValueError: Nieznany relikt.
    """
    card = registry.catalog.get(ComponentCategory.RELIC, relic_id)
    if not isinstance(card, RelicDef):
        raise ValueError(f"Unknown relic: {relic_id}")
    return card


def relic_text(registry: StaticDataRegistry, relic_id: str) -> str:
    """Pełny tekst karty reliktu (z assetów)."""
    return " ".join(relic_def(registry, relic_id).texts.values())


def is_action_relic(registry: StaticDataRegistry, relic_id: str) -> bool:
    """Czy relikt ma zdolność „ACTION:” (zagrywaną jako akcja komponentu)."""
    card = registry.catalog.get(ComponentCategory.RELIC, relic_id)
    if not isinstance(card, RelicDef):
        return False
    return any(_ACTION_HEADER.search(text) for text in card.texts.values())


def form(
    state: GameState, registry: StaticDataRegistry, player_id: str, relic_id: str
) -> dict[str, Any]:
    """Opis reliktu dla UI: rodzaj, czy silnik go automatyzuje i wejścia formularza ACTION.

    ``kind``: ``action`` (zagrywany jako akcja) albo ``passive`` (działa sam / reaguje na
    zdarzenia). ``implemented`` dla ACTION = jest zakodowany efekt; dla pasywnego = relikt ma
    hook albo jest oznaczony jako zrealizowany z danych (``rules_hooks.covered_components``).
    ``any_time``: the card is used outside the turn (``POST /relic/use``), so the UI shows its
    inputs even though ``kind`` stays ``passive`` (PAX Lightrail Ordnance).

    An at-any-time relic whose blocker refuses right now (no dock to destroy) keeps empty inputs:
    the picker never offers nothing. The readiness itself is in the playability row.

    Raises:
        ValueError: Nieznany relikt albo gracz go nie posiada.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    card = relic_def(registry, relic_id)
    proxy = relic_proxy(state, player_id, relic_id) if relic_id not in player.relics else None
    if relic_id not in player.relics and proxy is None:
        raise ValueError(f"You do not have the relic {card.name}.")
    key = effect_key(relic_id)
    action = is_action_relic(registry, relic_id)
    any_time = is_any_time(relic_id)
    effect = rules_hooks.effect_for(key)
    blocked = block_reason(state, registry, player_id, relic_id) if any_time else None
    inputs: list[dict[str, Any]] = []
    if (action or any_time) and effect is not None and blocked is None:
        inputs_fn = rules_hooks.inputs_for(key)
        # Tekst reliktu pokazuje okno raz - bez kopii w podpowiedzi każdego pola.
        inputs = inputs_fn(state, registry, player_id) if inputs_fn is not None else []
    implemented = (
        effect is not None if action or any_time else key in rules_hooks.covered_components()
    )
    preview = rules_hooks.preview_for(key)
    return {
        "relic_id": relic_id,
        "name": card.name or relic_id,
        "text": " ".join(card.texts.values()),
        "kind": "action" if action else "passive",
        "implemented": implemented,
        "inputs": inputs,
        "any_time": any_time,
        # A copied relic agent has the state of its proxy (Ssruu - C_relics jrxs455o 1.2).
        "exhausted": (
            player.leader_states.get(proxy) == "exhausted" if proxy is not None
            else relic_id in player.exhausted_relics
        ),
        "summary": preview(state, registry, player_id) if preview is not None else None,
        "copied_by": proxy,
    }


def run_action_effect(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    relic_id: str,
    params: dict[str, Any] | None,
) -> bool:
    """Wykonuje efekt „ACTION:” reliktu na ``state`` (KLON wołającego), jeśli jest zakodowany.

    Returns:
        True, gdy silnik zastosował efekt; False, gdy ``relic_id`` nie jest reliktem gracza z
        akcją albo efekt nie jest zakodowany (akcja zostaje tylko zapisana - skutek rozstrzyga
        operator).

    Raises:
        ValueError: Odpowiedź gracza spoza legalnych opcji albo efekt odrzucił stan gry.
    """
    if not usable(state, player_id, relic_id) or not is_action_relic(registry, relic_id):
        return False
    key = effect_key(relic_id)
    effect = rules_hooks.effect_for(key)
    if effect is None:
        return False
    reason = block_reason(state, registry, player_id, relic_id)
    if reason is not None:
        raise ValueError(reason)
    inputs_fn = rules_hooks.inputs_for(key)
    inputs = inputs_fn(state, registry, player_id) if inputs_fn is not None else []
    effect(state, registry, player_id, offer_inputs.validate_params(inputs, params or {}))
    return True


def run_any_time_effect(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    relic_id: str,
    params: dict[str, Any] | None,
) -> bool:
    """Runs an "at any time" relic ability on ``state`` (the caller's clone); no turn action.

    PAX Lightrail Ordnance: "You may purge this card at any time to destroy 1 of your space docks
    on the game board." The ability is a player action outside the turn structure, so it goes
    through :func:`block_reason`, the registered inputs and the registered effect - never through
    ``component_action`` (which spends the player's action for the turn).

    Returns:
        True when the engine applied the effect; False when the relic has no "at any time" clause
        in this content set or no registered effect (the caller names that as "no such ability").

    Raises:
        ValueError: The player does not have the relic, a blocker refuses now, or the answer is
            outside the legal options.
    """
    if not usable(state, player_id, relic_id):
        card = relic_def(registry, relic_id)
        raise ValueError(f"You do not have the relic {card.name}.")
    if not is_any_time(relic_id):
        return False
    key = effect_key(relic_id)
    effect = rules_hooks.effect_for(key)
    if effect is None:
        return False
    reason = block_reason(state, registry, player_id, relic_id)
    if reason is not None:
        raise ValueError(reason)
    inputs_fn = rules_hooks.inputs_for(key)
    inputs = inputs_fn(state, registry, player_id) if inputs_fn is not None else []
    effect(state, registry, player_id, offer_inputs.validate_params(inputs, params or {}))
    return True
