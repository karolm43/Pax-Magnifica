"""Liderzy frakcji: cykl życia (odblokowanie, wyczerpanie, purge) — RULES.md 61.1.

JEDYNE miejsce zmiany stanu lidera w logice gry (RULES.md 43.1a; wyjątek: God-Mode w
``core/board_edit.py``). Stan lidera leży w ``PlayerState.leader_states`` (brak wpisu = stan
domyślny z danych: agent gotowy, commander/hero zablokowany).

Źródło reguł: ``docs/rules_tirules/R_leaders.md``, ``R_purge.md``.

* **Odblokowanie** — predykat warunku ``Unlock`` z danych (``LeaderDef.unlock_condition``)
  rejestrowany przez :func:`register_unlock` (po id lidera) albo :func:`register_unlock_condition`
  (po tekście warunku — wspólny dla wielu liderów, np. „Have 3 scored objectives." wszystkich
  bohaterów). :func:`refresh_unlocks` sprawdza je po KAŻDYM commicie stanu (``StateService``),
  poza chwilą, gdy rozstrzyga się zdolność (otwarte oferty — R_leaders: „unlock conditions cannot
  be met while an ability … is being resolved"). Warunki ZDARZENIOWE („Resolve a combat…”) mają
  hook zdarzenia w module frakcji, który woła :func:`unlock`.
* **Lider bez predykatu** (warunek jeszcze niezakodowany) — gracz odblokowuje go sam
  (:func:`claim_unlock`), żeby gra się nie blokowała (status MANUAL).
* **Koszt użycia** — z tekstu karty: „exhaust this card" => wyczerpanie, „purge this card" =>
  purge (bohaterowie). Odblokowany lider nigdy nie wraca do stanu zablokowanego.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from src.core import active_effects, rules_hooks, triggers, variants
from src.core.game_events import GameEvent, Moment, event_point
from src.core.game_state import GameState, PlayerState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.models import LeaderDef
from src.core.registry import StaticDataRegistry

LOCKED = "locked"
UNLOCKED = "unlocked"
EXHAUSTED = "exhausted"
PURGED = "purged"
STATES: frozenset[str] = frozenset({LOCKED, UNLOCKED, EXHAUSTED, PURGED})

# Predykat warunku odblokowania: czy gracz TERAZ spełnia warunek z karty.
UnlockFn = Callable[[GameState, StaticDataRegistry, str], bool]
_BY_LEADER: dict[str, UnlockFn] = {}
_BY_CONDITION: dict[str, UnlockFn] = {}
# Wersje wariantu (źródło modułu, id lidera) -> predykat. Oficjalny predykat z ``_BY_LEADER``
# obowiązuje tylko, dopóki lider nie jest podmieniony (``variants.official_active``, R67.8).
_VARIANT_UNLOCKS: dict[tuple[str, str], UnlockFn] = {}

_EXHAUST_SELF = re.compile(r"\bexhaust this card\b", re.IGNORECASE)
_PURGE_SELF = re.compile(r"\bpurge this card\b", re.IGNORECASE)
# A purge clause printed for a LATER moment ("At the end of that game round, ... purge this card",
# Darktalon Treilla): the USE does not purge the card, it stays in play until its round-end hook
# does. The clause is read from the card text, never from a leader id.
_PURGE_LATER = re.compile(
    r"\bat the end of (?:that|this|the) (?:game )?round\b[^.]*\bpurge this card\b",
    re.IGNORECASE,
)
_ATTACH_SELF = re.compile(r"\battach this card\b", re.IGNORECASE)
_ACTION = re.compile(r"\bACTION\s*:", re.IGNORECASE)


def _norm(text: str) -> str:
    return " ".join(text.lower().split()).rstrip(".")


def register_unlock(
    leader_id: str, *, variant: str | None = None
) -> Callable[[UnlockFn], UnlockFn]:
    """Rejestruje predykat odblokowania KONKRETNEGO lidera (``leaders:<id>``).

    ``variant`` = źródło modułu wariantu (np. ``"black_spectrum"``): taki predykat obowiązuje
    tylko w grze, w której ten moduł podmienił lidera (R67.8, ``variants.entry_active``).
    """
    if variant is None:
        def decorate(fn: UnlockFn) -> UnlockFn:
            if leader_id in _BY_LEADER:
                raise ValueError(f"Unlock condition already registered for {leader_id}.")
            _BY_LEADER[leader_id] = fn
            return fn

        return decorate

    def decorate_variant(fn: UnlockFn) -> UnlockFn:
        key = (variant, leader_id)
        if key in _VARIANT_UNLOCKS:
            raise ValueError(
                f"Unlock condition already registered for {leader_id} ({variant})."
            )
        _VARIANT_UNLOCKS[key] = fn
        return fn

    return decorate_variant


def register_unlock_condition(condition_text: str) -> Callable[[UnlockFn], UnlockFn]:
    """Rejestruje predykat dla TEKSTU warunku (wszyscy liderzy z tym warunkiem w danych)."""

    def decorate(fn: UnlockFn) -> UnlockFn:
        key = _norm(condition_text)
        if key in _BY_CONDITION:
            raise ValueError(f"Unlock condition already registered: {condition_text}")
        _BY_CONDITION[key] = fn
        return fn

    return decorate


def leader_def(registry: StaticDataRegistry, leader_id: str) -> LeaderDef:
    """Definicja lidera z danych.

    Raises:
        ValueError: Nieznany lider.
    """
    leader = registry.leaders.get(leader_id)
    if leader is None:
        raise ValueError(f"Unknown leader: {leader_id}")
    return leader


def leaders_of(registry: StaticDataRegistry, player: PlayerState) -> list[str]:
    """Liderzy gracza wg danych frakcji (w kolejności z arkusza)."""
    faction = registry.factions.get(player.faction or "")
    return list(faction.leaders) if faction is not None else []


def default_state(registry: StaticDataRegistry, leader_id: str) -> str:
    """Stan początkowy z reguły: agent gotowy, commander i hero zablokowani (R_leaders)."""
    leader = registry.leaders.get(leader_id)
    return UNLOCKED if leader is not None and leader.type == "agent" else LOCKED


def _proxy(state: GameState, player_id: str, leader_id: str) -> str:
    """The leader whose state stands for ``leader_id`` for this player: a borrowed leader resolves
    to its proxy (Ssruu for every other player's agent, RULES.md 62.22), any other to itself."""
    from src.core import rules_hooks  # local: rules_hooks does not import this module

    return rules_hooks.leader_proxy(state, player_id, leader_id)


def state_of(
    state: GameState, registry: StaticDataRegistry, player_id: str, leader_id: str
) -> str:
    """Bieżący stan lidera gracza (``locked``/``unlocked``/``exhausted``/``purged``).

    A borrowed leader (``rules_hooks.leader_proxy``) has the state of its proxy (RULES.md 62.22).
    """
    player = state.players[player_id]
    leader_id = _proxy(state, player_id, leader_id)
    return player.leader_states.get(leader_id, default_state(registry, leader_id))


def is_ready(
    state: GameState, registry: StaticDataRegistry, player_id: str, leader_id: str
) -> bool:
    """Czy lider jest odblokowany i gotowy (można użyć jego zdolności)."""
    return state_of(state, registry, player_id, leader_id) == UNLOCKED


def _any_unlock(*fns: UnlockFn) -> UnlockFn:
    """Official predicate kept, PAX predicate beside it (``inherit_official``, R67.8)."""
    if len(fns) == 1:
        return fns[0]

    def combined(state: GameState, registry: StaticDataRegistry, player_id: str) -> bool:
        return any(fn(state, registry, player_id) for fn in fns)

    return combined


def unlock_predicate(registry: StaticDataRegistry, leader_id: str) -> UnlockFn | None:
    """Zakodowany predykat odblokowania lidera (po id, potem po tekście warunku) albo ``None``.

    Only the registration of the version in play counts (``variants.entry_active``): a replaced
    leader with no explicit PAX predicate uses the condition text printed on its PAX card (the
    data drives the lookup, so official id-keyed logic never runs under changed PAX text). With
    ``inherit_official`` the official predicate stays and the PAX one runs beside it (R67.8).
    """
    _ensure_loaded()
    key = f"leaders:{leader_id}"
    active: list[UnlockFn] = []
    official = _BY_LEADER.get(leader_id)
    if official is not None and variants.entry_active(registry, key, None):
        active.append(official)
    current = registry.variant_replaced.get(key)
    if current is not None:
        variant_fn = _VARIANT_UNLOCKS.get((current, leader_id))
        if variant_fn is not None and variants.entry_active(registry, key, current):
            active.append(variant_fn)
    if active:
        return _any_unlock(*active)
    leader = registry.leaders.get(leader_id)
    if leader is None or not leader.unlock_condition:
        return None
    by_condition = _BY_CONDITION.get(_norm(leader.unlock_condition))
    if current is not None:
        if not variants.entry_active(registry, key, current):
            return None
        # A replaced leader unlocks on the condition printed on its PAX card. The text is the
        # registration key, so a changed condition needs its own registration and the official
        # id-keyed predicate never runs under PAX text (R67.8 point 7, T-0117).
        return by_condition
    if not variants.entry_active(registry, key, None):
        return None
    return by_condition


def has_event_unlock(
    leader_id: str, registry: StaticDataRegistry | None = None
) -> bool:
    """Czy warunek lidera jest ZDARZENIOWY i zakodowany hookiem frakcji (``unlocks:<id>``).

    The official hook counts while its version is in play; a PAX hook counts when its source
    replaced the leader. With ``inherit_official`` both count (official first, delta beside it).
    ``registry`` defaults to the hooks' bound registry (call sites without one).
    """
    from src.core import rules_hooks  # lokalnie: rules_hooks nie importuje tego modułu

    bound = registry if registry is not None else rules_hooks.bound_registry()
    if bound is None:
        return f"unlocks:{leader_id}" in rules_hooks.covered_components()
    key = f"leaders:{leader_id}"
    official = (
        f"unlocks:{leader_id}" in rules_hooks.covered_components()
        and variants.entry_active(bound, key, None)
    )
    current = bound.variant_replaced.get(key)
    variant = (
        current is not None
        and variants.entry_active(bound, key, current)
        and rules_hooks.unlock_hook_registered(leader_id, current)
    )
    return official or variant


def unlock(
    state: GameState, registry: StaticDataRegistry, player_id: str, leader_id: str
) -> bool:
    """Odblokowuje lidera (``locked`` -> ``unlocked``). MUTUJE ``state`` (klon wołającego).

    Returns:
        True, gdy lider został właśnie odblokowany; False, gdy już był odblokowany (no-op).

    Raises:
        ValueError: Nieznany gracz / lider spoza frakcji gracza.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if leader_id not in leaders_of(registry, player):
        raise ValueError(f"{leader_id} is not one of your leaders.")
    if state_of(state, registry, player_id, leader_id) != LOCKED:
        return False
    player.leader_states = {**player.leader_states, leader_id: UNLOCKED}
    triggers.fire(
        state, GameEvent.COMPONENT_GAINED, Moment.WHEN, subject=player_id,
        ctx={"player": player_id, "component": f"leaders:{leader_id}"},
    )
    return True


def refresh_unlocks(state: GameState, registry: StaticDataRegistry | None) -> list[str]:
    """Odblokowuje liderów, których warunek z karty jest TERAZ spełniony. MUTUJE ``state``.

    Nic nie robi, gdy rozstrzyga się zdolność (otwarte oferty) — R_leaders. Zwraca odblokowane id.
    """
    if registry is None or state.pending_offers:
        return []
    unlocked: list[str] = []
    for player_id, player in list(state.players.items()):
        if player.faction is None:
            continue
        for leader_id in leaders_of(registry, player):
            if state_of(state, registry, player_id, leader_id) != LOCKED:
                continue
            predicate = unlock_predicate(registry, leader_id)
            if predicate is not None and predicate(state, registry, player_id):
                unlock(state, registry, player_id, leader_id)
                unlocked.append(leader_id)
    return unlocked


def claim_unlock(
    state: GameState, registry: StaticDataRegistry, player_id: str, leader_id: str
) -> GameState:
    """Gracz sam odblokowuje lidera, którego warunku silnik jeszcze nie sprawdza (MANUAL).

    Lider z zakodowanym warunkiem odblokowuje się wyłącznie sam (silnik-sędzia).

    Raises:
        ValueError: Lider ma zakodowany warunek / już odblokowany / nie należy do gracza.
    """
    leader = leader_def(registry, leader_id)
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if leader_id not in leaders_of(registry, player):
        raise ValueError(f"{leader_id} is not one of your leaders.")
    if unlock_predicate(registry, leader_id) is not None or has_event_unlock(
        leader_id, registry
    ):
        raise ValueError(
            f"{leader.name} unlocks automatically when its condition is met: "
            f"{leader.unlock_condition}"
        )
    if not variants.official_active(registry, f"leaders:{leader_id}"):
        # R67 §67.8: a replaced card has no manual fallback before PAX 1.0 - it is inert.
        raise ValueError(
            f"{leader.name} is replaced in this content set and has no unlock yet."
        )
    new_state = state.clone()
    if not unlock(new_state, registry, player_id, leader_id):
        raise ValueError(f"{leader.name} is already unlocked.")
    return new_state


def in_play_key(leader_id: str) -> str:
    """The ``ActiveEffect`` key a leader's own effect uses: the card is IN PLAY while it exists.

    One helper for the two sides of the contract: the card adds its effect under this key
    (``letnev.HERO_EFFECT``) and ``_use_reason`` reads it to see that the card is already near
    the board.
    """
    return f"leaders:{leader_id}"


def _purges_at_round_end(
    registry: StaticDataRegistry, leader_id: str
) -> bool:
    """Whether a hook in THIS content set PURGES the leader at the end of the round.

    The hook declares it (``on_event(purges_leader=...)``; ``letnev.darktalon_treilla_pax_end``),
    so an unrelated ROUND.END hook of the same card cannot be mistaken for the purge.
    ``variant_active_for`` keeps the official card out: its hook is not in force there.
    """
    point = event_point(GameEvent.ROUND, Moment.END)
    return any(
        hook.point == point
        and hook.purges_leader == leader_id
        and rules_hooks.variant_active_for(hook, registry)
        for hook in rules_hooks.all_hooks()
    )


def _deferred_purge(registry: StaticDataRegistry, leader_id: str) -> bool:
    """The purge is printed for a later moment AND a hook of this content set does it then.

    "At the end of that game round ... purge this card" (Darktalon Treilla) is not a cost of the
    ACTION: the card stays in play until its round-end hook purges it, and while its own effect is
    in play it cannot be used again. Read from the card text plus the registered hook - never
    from a leader id.
    """
    leader = leader_def(registry, leader_id)
    text = f"{leader.ability_window or ''} {leader.ability_text or ''}"
    return bool(
        _PURGE_SELF.search(text)
        and _PURGE_LATER.search(text)
        and _purges_at_round_end(registry, leader_id)
    )


def usage_cost(registry: StaticDataRegistry, leader_id: str) -> str | None:
    """Koszt użycia z tekstu karty: ``exhaust``, ``purge`` albo ``None`` (pasywny commander)."""
    leader = leader_def(registry, leader_id)
    text = f"{leader.ability_window or ''} {leader.ability_text or ''}"
    if _PURGE_SELF.search(text):
        # R_leaders: „A hero is purged after its abilities are resolved". A purge printed for a
        # later moment ("At the end of that game round ... purge this card") is not paid on use:
        # the card stays in play and its round-end hook purges it (PAX Darktalon Treilla).
        if _deferred_purge(registry, leader_id):
            return None
        return "purge"
    if _EXHAUST_SELF.search(text):
        return "exhaust"
    # R_leaders: „A hero is purged after its abilities are resolved" (także gdy tekst z danych
    # tego nie powtarza, np. ``ghosthero``). Wyjątek: bohater dołączany do planety (Titans) —
    # ⚠️ ZAŁOŻENIE RULES.md 61.1.
    if leader.type == "hero" and _ATTACH_SELF.search(text) is None and _ACTION.search(text):
        return "purge"
    return None


def use_reason(
    state: GameState, registry: StaticDataRegistry, player_id: str, leader_id: str
) -> str | None:
    """Powód, dla którego gracz nie może teraz użyć lidera (``None`` = może)."""
    return _use_reason(state, registry, player_id, leader_id)


def _use_reason(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    leader_id: str,
    *,
    just_used: bool = False,
) -> str | None:
    """The use gate; ``just_used`` for the cost paid AFTER the effect resolved.

    The effect a deferred-purge card creates is its own "in play" marker, so it must not block
    the cost of the very use that created it (PAX Darktalon Treilla).
    """
    player = state.players.get(player_id)
    if player is None:
        return UNKNOWN_PLAYER_MESSAGE
    leader = registry.leaders.get(leader_id)
    proxied = _proxy(state, player_id, leader_id) != leader_id
    if leader is None or (leader_id not in leaders_of(registry, player) and not proxied):
        return f"{leader_id} is not one of your leaders."
    if proxied:  # copied through another card (Ssruu): that card must be ready
        leader = registry.leaders.get(_proxy(state, player_id, leader_id)) or leader
    current = state_of(state, registry, player_id, leader_id)
    if current == LOCKED:
        return f"{leader.name} is locked. Unlock: {leader.unlock_condition}"
    if current == EXHAUSTED:
        return f"{leader.name} is exhausted."
    if current == PURGED:
        return f"{leader.name} has been purged."
    # A card whose purge waits for the end of the round is near the game board after its ACTION
    # (its own effect is the marker: the round-end hook purges the leader), so it cannot be used
    # again - the card is not in the player's play area any more.
    if not just_used and _deferred_purge(registry, leader_id) and active_effects.has_effect(
        state, player_id, in_play_key(leader_id)
    ):
        return f"{leader.name} is already in play until the end of the round."
    return None


def pay_usage(
    state: GameState, registry: StaticDataRegistry, player_id: str, leader_id: str
) -> None:
    """Płaci koszt użycia lidera wg tekstu (wyczerpanie / purge). MUTUJE ``state``.

    Raises:
        ValueError: Lider nie jest gotowy (zablokowany, wyczerpany, purge'owany).
    """
    reason = _use_reason(state, registry, player_id, leader_id, just_used=True)
    if reason is not None:
        raise ValueError(reason)
    cost = usage_cost(registry, leader_id)
    if cost == "exhaust":
        exhaust(state, player_id, leader_id)
    elif cost == "purge":
        purge(state, player_id, leader_id)


def exhaust(state: GameState, player_id: str, leader_id: str) -> None:
    """Wyczerpuje lidera (stan ``exhausted``); odświeża go status (``ready_all``). A borrowed leader
    exhausts its proxy (Ssruu, RULES.md 62.22)."""
    player = state.players[player_id]
    leader_id = _proxy(state, player_id, leader_id)
    player.leader_states = {**player.leader_states, leader_id: EXHAUSTED}


def exhaust_announced(
    state: GameState, player_id: str, leader_id: str, ctx: dict[str, object] | None = None
) -> None:
    """Exhausts a leader WITHOUT using its ability and announces it like a use does
    (``COMPONENT_EXHAUSTED/AFTER``): "exhaust 1 of your agents" (Thunder's Paradox) makes an agent
    "become exhausted" (Temporal Command Suite, RULES.md 62.21). MUTATES ``state``.

    Raises:
        ValueError: The leader is not ready.
    """
    own = _proxy(state, player_id, leader_id)
    if state.players[player_id].leader_states.get(own, "") in (LOCKED, EXHAUSTED, PURGED):
        raise ValueError(f"{leader_id} is not ready.")
    exhaust(state, player_id, leader_id)
    triggers.fire(
        state, GameEvent.COMPONENT_EXHAUSTED, Moment.AFTER, subject=player_id,
        ctx={**dict(ctx or {}), "player": player_id, "component": f"leaders:{leader_id}"},
    )


def purge(state: GameState, player_id: str, leader_id: str) -> None:
    """Usuwa lidera z gry (stan ``purged``) — R_purge: nie wraca do gry (proxy: RULES.md 62.22)."""
    player = state.players[player_id]
    leader_id = _proxy(state, player_id, leader_id)
    player.leader_states = {**player.leader_states, leader_id: PURGED}


def _ensure_loaded() -> None:
    """Ładuje pakiet hooków (rejestruje predykaty warunków z modułów frakcji)."""
    from src.core import rules_hooks

    rules_hooks.effect_for("leaders:__load__")


# --- Warunki wspólne (tekst z danych) ----------------------------------------------------------


def scored_objectives_count(state: GameState, registry: StaticDataRegistry, player_id: str) -> int:
    """Zdobyte cele gracza: publiczne + tajne (R_leaders: punkty VP spoza celów się nie liczą)."""
    from src.core.objectives import objective_def  # lokalnie: objectives jest ciężkim modułem

    public = sum(
        scorers.count(player_id)
        for objective_id, scorers in state.objectives.scored.items()
        if objective_def(registry, objective_id) is not None
    )
    return public + len(state.players[player_id].scored_secrets)


@register_unlock_condition("Have 3 scored objectives.")
def _three_scored_objectives(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> bool:
    """Bohaterowie: 3 zdobyte cele (dowolna kombinacja publicznych i tajnych) — R_leaders."""
    return scored_objectives_count(state, registry, player_id) >= 3
