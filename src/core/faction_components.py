"""Komponenty frakcji w akcji komponentu: liderzy, zdolności frakcji, przełom — RULES.md 61.3.

Odpowiednik ``relic_actions`` / ``planet_abilities`` dla komponentów frakcyjnych. Komponent z
nagłówkiem ``ACTION:`` zagrywa się przez ``component_action.play_component_action`` z id
``<rodzaj>:<id>`` (``leader:``, ``ability:``, ``breakthrough:``) — to akcja tury. Efekt rejestruje
moduł frakcji (``core/hooks/factions/<frakcja>.py``) przez ``rules_hooks.register_effect`` pod
kluczem kategorii (``leaders:<id>``, ``abilities:<id>``, ``breakthroughs:<id>``) +
``register_effect_inputs`` (formularz). Dodatkowy warunek zagrywalności: :func:`blocker`.

Koszt użycia płaci TEN moduł (jednolicie, po udanym efekcie): lider — wg tekstu karty
(``leaders.pay_usage``: wyczerpanie agenta, purge bohatera), przełom — wyczerpanie, gdy tekst
mówi „Exhaust this card". Zdolność frakcji nie ma kosztu ogólnego (np. żeton ze strategii płaci
efekt). Komponenty bez ``ACTION:`` działają przez hooki/oferty (``rules_hooks.on_event``).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any

from src.core import (
    cooperative,
    exhaust,
    leaders,
    offer_inputs,
    queued_plays,
    reaction_prefs,
    rules_hooks,
    spend_forms,
    triggers,
    variants,
)
from src.core.components import ComponentCategory, ComponentRef
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry
from src.core.timing_spec import TriggerKind

LEADER = "leader"
ABILITY = "ability"
BREAKTHROUGH = "breakthrough"
# Technologia frakcyjna z oknem użycia (``window_use``), np. Instinct Training (RULES.md 62.9):
# tylko takie trafiają do ``owned`` - zwykłe technologie działają przez hooki i oferty.
TECHNOLOGY = "technology"
# Jednostka frakcyjna z „ACTION:” w zdolności (The Inferno Muaat, RULES.md 62.13): dostępna, gdy
# gracz ma ją na planszy; id = id wariantu jednostki (``muaat_flagship``).
UNIT = "unit"
KINDS: tuple[str, ...] = (LEADER, ABILITY, BREAKTHROUGH, TECHNOLOGY, UNIT)
_CATEGORY = {
    LEADER: ComponentCategory.LEADER.value,
    ABILITY: ComponentCategory.ABILITY.value,
    BREAKTHROUGH: ComponentCategory.BREAKTHROUGH.value,
    TECHNOLOGY: ComponentCategory.TECHNOLOGY.value,
    UNIT: ComponentCategory.UNIT.value,
}
# Nagłówek akcji komponentu (dane piszą go WIELKIMI literami; „an action:" to nie nagłówek).
_ACTION = re.compile(r"(?:^|[\n.:]\s*)ACTION\s*:")
_EXHAUST_SELF = re.compile(r"\bexhaust this card\b", re.IGNORECASE)

BlockerFn = Callable[[GameState, StaticDataRegistry, str], str | None]
_BLOCKERS: dict[str, BlockerFn] = {}
# Registrations of the PAX version of a component: (źródło modułu, klucz komponentu) -> fn.
_VARIANT_BLOCKERS: dict[tuple[str, str], BlockerFn] = {}
# „During/After X: you may…" — komponent używany z inicjatywy gracza poza akcją tury (RULES.md
# 62.0): warunek okna zwraca powód odmowy albo None (= wolno teraz).
_WINDOW_USES: dict[str, BlockerFn] = {}
_VARIANT_WINDOW_USES: dict[tuple[str, str], BlockerFn] = {}
_STANDING_WINDOWS: set[str] = set()
_VARIANT_STANDING_WINDOWS: set[tuple[str, str]] = set()
"""Okna ``window_use`` trwające całą fazę (``standing=True``) - UI: znacznik, nie karta."""
_HOLD_RESPONSES: set[str] = set()
_VARIANT_HOLD_RESPONSES: set[tuple[str, str]] = set()
# Window uses whose cost (exhausting the card) is NOT paid on use - the effect pays it later, at
# the moment it actually takes effect (Xander Alexin Victori III: at the spend - RULES.md 62.25).
_DEFERRED_COST: set[str] = set()
_VARIANT_DEFERRED_COST: set[tuple[str, str]] = set()
"""Okna ``window_use`` odpowiadające na kartę czekającą w ``held_play`` (``holds=True``)."""


def _active[V](
    official: Mapping[str, V],
    by_variant: Mapping[tuple[str, str], V],
    registry: StaticDataRegistry | None,
    key: str,
) -> V | None:
    """Registration in play for ``key``: the ``variant=`` one when its source replaced the
    component, the official one when the official version is in play (R67 §67.8).

    One gate for every side table below; the version in play is decided by
    ``variants.entry_active`` (via ``variants.official_active`` for the official entry).
    """
    if registry is not None:
        current = registry.variant_replaced.get(key)
        if current is not None:
            found = by_variant.get((current, key))
            if found is not None:
                return found
            if not variants.official_active(registry, key):
                return None
    return official.get(key)


def _flag(
    official: set[str] | frozenset[str],
    by_variant: set[tuple[str, str]] | frozenset[tuple[str, str]],
    registry: StaticDataRegistry | None,
    key: str,
) -> bool:
    """Is a boolean flag in play for ``key`` (same gate as :func:`_active`)."""
    if registry is not None:
        current = registry.variant_replaced.get(key)
        if current is not None:
            if (current, key) in by_variant:
                return True
            if not variants.official_active(registry, key):
                return False
    return key in official


def _active_keys(
    official: set[str],
    by_variant: set[tuple[str, str]],
    registry: StaticDataRegistry | None,
) -> list[str]:
    """Component keys of a flag set whose registration is in play (official + PAX)."""
    keys = {key for key in official if _flag(official, by_variant, registry, key)}
    keys.update(
        key for _variant, key in by_variant if _flag(official, by_variant, registry, key)
    )
    return sorted(keys)


def _inert(registry: StaticDataRegistry, key: str) -> bool:
    """A replaced component with no registration for the version in play is inert.

    No official logic runs under the PAX text and no manual fallback exists before PAX 1.0
    (R67 §67.8 point 7).
    """
    variant = registry.variant_replaced.get(key)
    if variant is None or variants.official_active(registry, key):
        return False
    return not (
        rules_hooks.variant_registered(key, variant)
        or (variant, key) in _VARIANT_WINDOW_USES
        or (variant, key) in _VARIANT_BLOCKERS
    )


def effect_key(kind: str, component: str) -> str:
    """Klucz komponentu w rejestrze efektów (``leaders:<id>`` itd.)."""
    if kind not in _CATEGORY:
        raise ValueError(f"Unknown faction component kind: {kind}")
    return f"{_CATEGORY[kind]}:{component}"


def component_id(kind: str, component: str) -> str:
    """Id przekazywane do akcji komponentu (``leader:<id>`` itd.)."""
    return f"{kind}:{component}"


def parse(component: str) -> tuple[str, str] | None:
    """``(rodzaj, id)`` z id akcji komponentu albo ``None`` (to nie komponent frakcji)."""
    kind, sep, rest = component.partition(":")
    if not sep or kind not in KINDS or not rest:
        return None
    return kind, rest


def blocker(
    kind: str, component: str, *, variant: str | None = None
) -> Callable[[BlockerFn], BlockerFn]:
    """Rejestruje dodatkowy warunek zagrywalności ACTION (zwraca powód odmowy albo ``None``).

    ``variant`` = źródło modułu wariantu: warunek obowiązuje tylko, gdy ten moduł podmienił
    komponent (``variants.entry_active``, R67.8).
    """
    key = effect_key(kind, component)
    if variant is not None:
        def decorate_variant(fn: BlockerFn) -> BlockerFn:
            stored = (variant, key)
            if stored in _VARIANT_BLOCKERS:
                raise ValueError(f"Blocker already registered for {key} ({variant}).")
            _VARIANT_BLOCKERS[stored] = fn
            return fn

        return decorate_variant

    def decorate(fn: BlockerFn) -> BlockerFn:
        if key in _BLOCKERS:
            raise ValueError(f"Blocker already registered for {key}.")
        _BLOCKERS[key] = fn
        return fn

    return decorate


# Units whose window use works from the reinforcements (``window_use(reserve=True)``).
_RESERVE_UNITS: set[str] = set()
_VARIANT_RESERVE_UNITS: set[tuple[str, str]] = set()


def window_use(
    kind: str, component: str, *, variant: str | None = None, standing: bool = False,
    holds: bool = False, deferred_cost: bool = False, reserve: bool = False,
) -> Callable[[BlockerFn], BlockerFn]:
    """Rejestruje komponent bez ``ACTION:`` używany przez gracza w danym kroku (RULES.md 62.0).

    ``fn(state, registry, player_id)`` = powód, dla którego TERAZ nie wolno, albo ``None``. Efekt
    to zwykłe ``register_effect`` komponentu; użycie NIE zużywa akcji tury. ``variant`` = źródło
    modułu wariantu: okno obowiązuje tylko w grze z tą wersją komponentu (R67.8).

    ``standing=True``: okno trwa całą fazę (np. „During the action phase: you may…”, Carth of
    Golden Sands) - nie jest chwilą, którą łatwo przegapić, więc UI pokazuje je jako mały znacznik
    „gotowe do użycia”, a nie wyskakującą kartę.

    ``holds=True``: komponent odpowiada na kartę akcji czekającą w oknie hold (Instinct Training,
    RULES.md 62.9) - jedyne użycie dozwolone w trakcie tego okna.

    ``deferred_cost=True``: using the window does not pay the cost; the effect calls ``pay_cost``
    itself when it actually takes effect (RULES.md 62.25, Xander Alexin Victori III).

    ``reserve=True``: a unit used from the reinforcements (DEPLOY - Revenant, RULES.md 62.28),
    so it need not be on the board.
    """
    key = effect_key(kind, component)
    if variant is not None:
        def decorate_variant(fn: BlockerFn) -> BlockerFn:
            stored = (variant, key)
            if stored in _VARIANT_WINDOW_USES:
                raise ValueError(f"Window use already registered for {key} ({variant}).")
            _VARIANT_WINDOW_USES[stored] = spend_forms.wrap_blocker(fn)
            if standing:
                _VARIANT_STANDING_WINDOWS.add(stored)
            if holds:
                _VARIANT_HOLD_RESPONSES.add(stored)
            if deferred_cost:
                _VARIANT_DEFERRED_COST.add(stored)
            if reserve:
                _VARIANT_RESERVE_UNITS.add(stored)
            return fn

        return decorate_variant

    def decorate(fn: BlockerFn) -> BlockerFn:
        if key in _WINDOW_USES:
            raise ValueError(f"Window use already registered for {key}.")
        _WINDOW_USES[key] = spend_forms.wrap_blocker(fn)
        if standing:
            _STANDING_WINDOWS.add(key)
        if holds:
            _HOLD_RESPONSES.add(key)
        if deferred_cost:
            _DEFERRED_COST.add(key)
        if reserve:
            _RESERVE_UNITS.add(key)
        return fn

    return decorate


def _mode(
    registry: StaticDataRegistry, kind: str, component: str, text: str
) -> str:
    if _ACTION.search(text):
        return "action"
    rules_hooks.effect_for(effect_key(kind, component))  # ładuje pakiet hooków
    key = effect_key(kind, component)
    return "window" if _active(_WINDOW_USES, _VARIANT_WINDOW_USES, registry, key) else "passive"


# --- Dane ---------------------------------------------------------------------------------------


def _faction(registry: StaticDataRegistry, state: GameState, player_id: str) -> Any:
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    return registry.factions.get(player.faction or "")


def _sentence(text: str | None) -> str:
    """Zdanie zakończone kropką: dane AsyncTI4 bywają bez niej, a teksty się skleja (U5/Z12)."""
    text = (text or "").strip()
    return text if not text or text[-1] in ".!?:" else f"{text}."


def _windowed(window: str | None, effect: str | None) -> str:
    """„<okno>: <efekt>” — okno w danych bywa bez dwukropka („At the start of the status phase”)."""
    window = (window or "").strip()
    effect = (effect or "").strip()
    if not window:
        return effect
    if not effect:
        return window
    return f"{window} {effect}" if window[-1] in ":," else f"{window}: {effect}"


def describe(registry: StaticDataRegistry, kind: str, component: str) -> tuple[str, str]:
    """``(nazwa, pełny tekst)`` komponentu z danych.

    Raises:
        ValueError: Nieznany komponent.
    """
    if kind == LEADER:
        leader = leaders.leader_def(registry, component)
        return leader.name, _windowed(leader.ability_window, leader.ability_text)
    if kind == ABILITY:
        ability = registry.abilities.get(component)
        if ability is None:
            raise ValueError(f"Unknown faction ability: {component}")
        window = ability.window or ""
        if window.strip().upper().startswith("ACTION"):
            window = "ACTION"
        parts = [_sentence(ability.permanent_effect), _windowed(window, ability.window_effect)]
        return ability.name, " ".join(p for p in parts if p).strip()
    if kind == TECHNOLOGY:
        tech = registry.technologies.get(component)
        if tech is None:
            raise ValueError(f"Unknown technology: {component}")
        return tech.name, tech.text or ""
    if kind == UNIT:
        unit = registry.units.get(component)
        if unit is None:
            raise ValueError(f"Unknown unit: {component}")
        return unit.name, unit.ability or ""
    breakthrough = registry.breakthroughs.get(component)
    if breakthrough is None:
        raise ValueError(f"Unknown breakthrough: {component}")
    return breakthrough.name, breakthrough.text or ""


def is_action(registry: StaticDataRegistry, kind: str, component: str) -> bool:
    """Czy komponent ma zdolność „ACTION:” (zagrywaną jako akcja komponentu)."""
    try:
        _, text = describe(registry, kind, component)
    except ValueError:
        return False
    return bool(_ACTION.search(text))


def owned(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[tuple[str, str]]:
    """Komponenty frakcji gracza: liderzy, zdolności, przełom (gdy zdobyty)."""
    faction = _faction(registry, state, player_id)
    if faction is None:
        return []
    rows: list[tuple[str, str]] = [(LEADER, lid) for lid in faction.leaders]
    rows += [(ABILITY, aid) for aid in faction.abilities if aid in registry.abilities]
    breakthrough = registry.breakthrough_for_faction(state.players[player_id].faction)
    if breakthrough is not None and state.players[player_id].breakthrough_unlocked:
        rows.append((BREAKTHROUGH, breakthrough.id))
    for tech in state.players[player_id].technologies:
        if _has_window_use(registry, TECHNOLOGY, tech):
            rows.append((TECHNOLOGY, tech))
    rows += [  # Alliance / Yin Ascendant: the holder uses the borrowed commander (R61 61.2)
        (LEADER, lid) for lid in borrowed_commanders(state, player_id)
        if (LEADER, lid) not in rows and (_is_action_leader(registry, lid)
                                          or _has_window_use(registry, LEADER, lid))
    ]
    rows += [(UNIT, uid) for uid in action_units(state, registry, player_id)]
    rows += [  # other players' agents copied through a proxy (Ssruu, RULES.md 62.22)
        (LEADER, lid) for lid in rules_hooks.leader_proxies(state, player_id)
        if (LEADER, lid) not in rows and (_is_action_leader(registry, lid)
                                          or _has_window_use(registry, LEADER, lid))
    ]
    rows += [
        (ABILITY, aid) for aid in granted_abilities(state, player_id)
        if (ABILITY, aid) not in rows and aid in registry.abilities
    ]
    return rows


def _is_action_leader(registry: StaticDataRegistry, leader_id: str) -> bool:
    leader = registry.leaders.get(leader_id)
    return leader is not None and bool(_ACTION.search(leader.ability_window or ""))


def granted_abilities(state: GameState, player_id: str) -> list[str]:
    """Another faction's abilities the player may use now, from their active effects
    (``data.abilities`` - Deepgloom Executable lends Stall Tactics, RULES.md 62.22)."""
    found: list[str] = []
    for effect in state.active_effects:
        if effect.owner == player_id:
            found.extend(str(a) for a in effect.data.get("abilities") or ())
    return list(dict.fromkeys(found))


def action_units(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    """Warianty jednostek frakcyjnych gracza z „ACTION:” w zdolności, które stoją na planszy."""
    from src.core.combat import resolve_unit_variant  # lokalnie: combat jest ciężkim modułem

    player = state.players[player_id]
    types = {
        bt
        for system in state.systems.values()
        for bt, n in (
            *system.space_units.get(player_id, {}).items(),
            *(i for by in system.planet_units.values() for i in by.get(player_id, {}).items()),
        )
        if n > 0
    }
    found: list[str] = []
    for bt in sorted(types):
        unit = resolve_unit_variant(registry, player.faction, player.technologies, bt)
        if unit is not None and unit.faction and (
            _ACTION.search(unit.ability or "") or _has_window_use(registry, UNIT, unit.id)
        ):  # window use of a unit on the board: Watcher cancels an action card (RULES.md 62.20)
            found.append(unit.id)
    for key in _active_keys(  # DEPLOY straight from the reinforcements (62.28)
        _RESERVE_UNITS, _VARIANT_RESERVE_UNITS, registry
    ):
        reserve = registry.units.get(key.partition(":")[2])
        if reserve is None or reserve.id in found:
            continue
        unit = resolve_unit_variant(
            registry, player.faction, player.technologies, reserve.base_type
        )
        if unit is not None and unit.id == reserve.id:
            found.append(unit.id)
    return found


def borrowed_commanders(state: GameState, player_id: str) -> list[str]:
    """Commanderzy innych frakcji, których gracz może używać: Alliance w strefie (odblokowani
    u właściciela) i efekty trwałe „jakby odblokowani” (Yin Ascendant). Bez kosztu użycia -
    commander się nie wyczerpuje (F_hacan Gila 1.2: Alliance daje też okno „When you cast
    votes”)."""
    from src.core.hooks import promissory_generic  # lokalnie: pakiet hooków importuje ten moduł

    found = [
        *promissory_generic.alliance_commanders(state, player_id),
        *rules_hooks.granted_commanders(state, player_id),
    ]
    return list(dict.fromkeys(found))


def _borrowed(
    state: GameState, registry: StaticDataRegistry, player_id: str, component: str
) -> bool:
    player = state.players.get(player_id)
    return (
        player is not None
        and component not in leaders.leaders_of(registry, player)
        and component in borrowed_commanders(state, player_id)
    )


def _has_window_use(
    registry: StaticDataRegistry, kind: str, component: str
) -> bool:
    key = effect_key(kind, component)
    rules_hooks.effect_for(key)  # ładuje pakiet hooków
    return _active(_WINDOW_USES, _VARIANT_WINDOW_USES, registry, key) is not None


def _owns(
    state: GameState, registry: StaticDataRegistry, player_id: str, kind: str, comp: str
) -> bool:
    return (kind, comp) in owned(state, registry, player_id)


# --- Zagrywalność -------------------------------------------------------------------------------


def block_reason(
    state: GameState, registry: StaticDataRegistry, player_id: str, kind: str, component: str
) -> str | None:
    """Powód, dla którego komponent nie może TERAZ wykonać ACTION (``None`` = może)."""
    key = effect_key(kind, component)
    rules_hooks.effect_for(key)  # wymusza załadowanie pakietu hooków
    if not _owns(state, registry, player_id, kind, component):
        return f"{component} is not your component."
    if kind == ABILITY:
        from src.core import promissory_play  # lokalnie: promissory_play importuje component_action

        if promissory_play.silenced(state, player_id):
            return "Political Secret: you cannot use faction abilities during this agenda."
    if kind == LEADER and not _borrowed(state, registry, player_id, component):
        reason = leaders.use_reason(state, registry, player_id, component)
        if reason is not None:
            return reason
    if kind == BREAKTHROUGH and _exhausts_self(registry, kind, component):
        if state.players[player_id].breakthrough_exhausted:
            return "Your breakthrough is exhausted."
    if kind == TECHNOLOGY and _exhausts_self(registry, kind, component):
        if component in state.players[player_id].exhausted_technologies:
            return "This technology is exhausted."
    fn = _active(_BLOCKERS, _VARIANT_BLOCKERS, registry, key)
    return fn(state, registry, player_id) if fn is not None else None


def _exhausts_self(registry: StaticDataRegistry, kind: str, component: str) -> bool:
    _, text = describe(registry, kind, component)
    return bool(_EXHAUST_SELF.search(text))


def form(
    state: GameState, registry: StaticDataRegistry, player_id: str, kind: str, component: str
) -> dict[str, Any]:
    """Opis komponentu dla UI: tekst, rodzaj, czy silnik go automatyzuje, stan i formularz.

    Raises:
        ValueError: Nieznany komponent albo gracz go nie ma.
    """
    name, text = describe(registry, kind, component)
    if not _owns(state, registry, player_id, kind, component):
        raise ValueError(f"You do not have {name}.")
    key = effect_key(kind, component)
    mode = _mode(registry, kind, component, text)
    action = mode != "passive"
    inputs: list[dict[str, Any]] = []
    if action and rules_hooks.effect_for(key) is not None:
        inputs_fn = rules_hooks.inputs_for(key)
        # Tekst komponentu pokazuje okno raz (``text``) - bez kopii w podpowiedzi każdego pola.
        inputs = inputs_fn(state, registry, player_id) if inputs_fn is not None else []
    covered = key in rules_hooks.covered_components(registry)
    implemented = rules_hooks.effect_for(key) is not None if action else covered
    status = ""
    if kind == LEADER and _borrowed(state, registry, player_id, component):
        status = leaders.UNLOCKED  # cudzy commander dostępny tylko odblokowany
    elif kind == LEADER:
        status = leaders.state_of(state, registry, player_id, component)
    elif kind == BREAKTHROUGH:
        status = "exhausted" if state.players[player_id].breakthrough_exhausted else "unlocked"
    elif kind == TECHNOLOGY:
        exhausted = component in state.players[player_id].exhausted_technologies
        status = "exhausted" if exhausted else "ready"
    leader = registry.leaders.get(component) if kind == LEADER else None
    return {
        "kind": kind,
        "component_id": component,
        "name": name,
        "text": text,
        "mode": mode,
        "implemented": implemented,
        "inputs": inputs,
        "status": status,
        "leader_type": leader.type if leader is not None else None,
        "unlock_condition": leader.unlock_condition if leader is not None else None,
        "can_claim_unlock": bool(
            leader is not None
            and status == leaders.LOCKED
            and variants.official_active(registry, key)
            and leaders.unlock_predicate(registry, component) is None
            and not leaders.has_event_unlock(component, registry)
        ),
    }


def playability(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Komponenty frakcji gracza i które ACTION można zagrać TERAZ. Nie mutuje stanu."""
    from src.core import component_action  # lokalnie: component_action importuje ten moduł

    rows: list[dict[str, Any]] = []
    for kind, component in owned(state, registry, player_id):
        info = form(state, registry, player_id, kind, component)
        key = effect_key(kind, component)
        row: dict[str, Any] = {
            "kind": kind,
            "component_id": component,
            "name": info["name"],
            "mode": info["mode"],
            "status": info["status"],
            "implemented": info["implemented"],
            "playable": False,
            "reason": None,
        }
        rows.append(row)
        if component_id(kind, component) in queued_plays.reserved_ids(
            state, player_id, queued_plays.COMPONENT
        ):
            row["reason"] = queued_plays.QUEUED_REASON
            continue
        if would_queue(state, registry, kind, component):
            # Attempt 4/fix 8: block only a use that would itself queue (not e.g. an
            # Instinct Training answering a Sabotage hold, where no pause stands).
            # Attempt 5/nit 5: after answering, the private reason says so.
            if queued_plays.pending_for(state, player_id) is not None:
                row["reason"] = queued_plays.PENDING_REASON
                continue
            if state.reaction_pause is not None and player_id in state.reaction_pause.passed:
                row["reason"] = queued_plays.ANSWERED_REASON
                continue
        if _inert(registry, key):
            # Replaced card without a PAX registration: no effect, no manual fallback (R67.8).
            row["reason"] = "Replaced by the content set: its PAX effect is not coded yet."
            continue
        if info["mode"] == "passive":
            row["reason"] = "Passive - it works on its own (offers appear at the right moment)."
            continue
        if info["mode"] == "window":
            reason = block_reason(state, registry, player_id, kind, component)
            if reason is None:
                check = _active(_WINDOW_USES, _VARIANT_WINDOW_USES, registry, key)
                if check is None:  # fail closed: no registration for the version in play
                    row["reason"] = "No window use in this content set."
                    continue
                reason = check(state, registry, player_id)
            if reason is None and info["implemented"] and not offer_inputs.has_legal_answer(
                info["inputs"]
            ):
                reason = "No legal target for this ability right now."
            row["reason"] = reason
            row["playable"] = reason is None
            continue
        try:
            component_action.play_component_action(
                state, player_id, component_id(kind, component), fire_after=False, run_effect=False
            )
        except ValueError as exc:
            row["reason"] = str(exc)
            continue
        reason = block_reason(state, registry, player_id, kind, component)
        if reason is not None:
            row["reason"] = reason
        elif info["implemented"] and not offer_inputs.has_legal_answer(info["inputs"]):
            row["reason"] = "No legal target for this ability right now."
        else:
            row["playable"] = True
    return rows


def available_now(
    state: GameState, registry: StaticDataRegistry, player_ids: list[str]
) -> list[dict[str, Any]]:
    """Zdolności „During X: you may…” (RULES.md 62.0), których gracze mogą użyć TERAZ.

    UI pokazuje je same (karta „Available now”), żeby gracz nie musiał szukać ich w menu.
    Nie mutuje stanu.
    """
    found: list[dict[str, Any]] = []
    for player_id in player_ids:
        if player_id not in state.players:
            continue
        for row in playability(state, registry, player_id):
            if row["mode"] != "window" or not row["playable"]:
                continue
            key = effect_key(row["kind"], row["component_id"])
            if cooperative.component_for_others(state, player_id, key, registry):
                continue  # cooperative effect helping only others: on request (RULES.md 54.15)
            standing = _flag(
                _STANDING_WINDOWS, _VARIANT_STANDING_WINDOWS, registry, key
            )
            pause = state.reaction_pause
            if pause is not None and not standing:
                # T-0441: during a reaction pause only components whose own window
                # belongs to that pause's group are offered (e.g. a research-window
                # ability never gets a "Use" row beside a commodities pause). Standing
                # windows span the phase, so they stay offered. ``play`` legality is
                # unchanged - this scopes only the automatic offer. T-0464: the offer
                # scope is wider than the queue group for pauses that block a step
                # decision (see ``_offer_in_pause_group``) - the row is already
                # ``playable``, i.e. the component's own live window check passed.
                moment = component_moment(
                    registry, row["kind"], row["component_id"], pause.moment
                )
                if not _offer_in_pause_group(
                    state, registry, row["kind"], row["component_id"], moment
                ):
                    continue
            _, text = describe(registry, row["kind"], row["component_id"])
            found.append({
                "player_id": player_id, "kind": row["kind"],
                "component_id": row["component_id"], "name": row["name"], "text": text,
                "standing": standing,
            })
    return found


def combat_dice_uses(state: GameState, registry: StaticDataRegistry) -> list[dict[str, Any]]:
    """Komponenty „During X: you may…” zmieniające kości rundy walki, dostępne TERAZ.

    Dla uczestników trwającej walki: zdolność/lider/przełom z oknem użycia (``window_use``),
    którego warunek jest spełniony i którego formularz to wybór kości (``dice``). Okno walki
    pokazuje je obok reliktów (np. Munitions Reserves po rzucie, przed przypisaniem strat).
    Zwraca ``[{player, kind, component, name, text, min, max}]``.
    """
    combat = state.active_combat
    if combat is None:
        return []
    uses: list[dict[str, Any]] = []
    for pid in (combat.attacker, combat.defender):
        if pid not in state.players:
            continue
        for kind, component in owned(state, registry, pid):
            key = effect_key(kind, component)
            rules_hooks.effect_for(key)  # ładuje pakiet hooków
            check = _active(_WINDOW_USES, _VARIANT_WINDOW_USES, registry, key)
            if check is None or check(state, registry, pid) is not None:
                continue
            if block_reason(state, registry, pid, kind, component) is not None:
                continue
            inputs_fn = rules_hooks.inputs_for(key)
            inputs = inputs_fn(state, registry, pid) if inputs_fn is not None else []
            dice = next((i for i in inputs if i.get("key") == "dice"), None)
            if dice is None or dice.get("kind") != "multi" or not dice.get("options"):
                continue
            name, text = describe(registry, kind, component)
            uses.append({
                "player": pid, "kind": kind, "component": component, "name": name,
                "text": text, "min": int(dice.get("min", 0)), "max": int(dice.get("max", 0)),
            })
    return uses


# --- Wykonanie ----------------------------------------------------------------------------------


def ability_used(state: GameState, player_id: str, ability: str, target: str) -> None:
    """Zdolność frakcji gracza została użyta przeciw ``target`` (MUTUJE klon wołającego).

    Jedyne miejsce emisji ``FACTION_ABILITY_USED/AFTER`` (ctx: player, ability, target): np.
    Pillage → agent Suffi An; S'ula Mentarion → wybór notki przez przeciwnika (RULES.md 62.8).
    """
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "ability": ability, "target": target},
    )


def pay_cost(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    kind: str,
    component: str,
    ctx: Mapping[str, Any] | None = None,
) -> None:
    """Koszt użycia komponentu (MUTUJE ``state``): lider wg tekstu, przełom — wyczerpanie.

    Wołają go też hooki zdarzeń frakcji (oferty „you may exhaust this card"). Wyczerpanie emituje
    ``COMPONENT_EXHAUSTED/AFTER`` z ``component="<kategoria>:<id>"`` i ``ctx`` wołającego (np.
    gracz, któremu agent coś daje — decyzja tego gracza to osobny hook, RULES.md 62.1). A faction
    TECHNOLOGY is the exception: ``exhaust_technology`` is the only emitter for it (``kind`` and
    ``card`` in the context, T-0199), so this payer returns right after it.
    """
    exhausted = False
    if kind == LEADER and _borrowed(state, registry, player_id, component):
        pass  # cudzy commander (Alliance / Yin Ascendant) - bez kosztu, nic się nie wyczerpuje
    elif kind == LEADER:
        exhausted = leaders.usage_cost(registry, component) == "exhaust"
        leaders.pay_usage(state, registry, player_id, component)
    elif kind == BREAKTHROUGH and _exhausts_self(registry, kind, component):
        if state.players[player_id].breakthrough_exhausted:
            raise ValueError("Your breakthrough is exhausted.")
        exhaust.exhaust_breakthrough(state, player_id)
        exhausted = True
    elif kind == TECHNOLOGY and _exhausts_self(registry, kind, component):
        # ``exhaust_technology`` announces its own exhaustion (``exhaust._announce_exhausted``:
        # COMPONENT_EXHAUSTED with ``kind``/``card``), so this payer must not fire a second, bare
        # event for the same card (T-0199 review).
        exhaust.exhaust_technology(state, player_id, component)
        return
    if exhausted:
        extra: dict[str, Any] = {}
        proxy = rules_hooks.leader_proxy(state, player_id, component) if kind == LEADER else ""
        if proxy and proxy != component:  # a copied agent exhausts Ssruu (RULES.md 62.22)
            extra["proxy"] = effect_key(LEADER, proxy)
        triggers.fire(
            state, GameEvent.COMPONENT_EXHAUSTED, Moment.AFTER, subject=player_id,
            ctx={**dict(ctx or {}), "player": player_id,
                 "component": effect_key(kind, component), **extra},
        )


def run_action_effect(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    component: str,
    params: Mapping[str, Any] | None,
) -> bool:
    """Wykonuje ACTION komponentu frakcji na ``state`` (KLON wołającego) i płaci koszt.

    Returns:
        True, gdy ``component`` to komponent frakcji (efekt zastosowany albo — bez efektu w
        kodzie — tylko koszt zapłacony, skutek rozstrzyga operator); False dla innych id.

    Raises:
        ValueError: Komponent nie jest gotowy / nie ma ACTION / wybory spoza legalnych opcji.
    """
    parsed = parse(component)
    if parsed is None:
        return False
    kind, comp = parsed
    if not is_action(registry, kind, comp):
        raise ValueError(f"{comp} has no ACTION - it works on its own.")
    reason = block_reason(state, registry, player_id, kind, comp)
    if reason is not None:
        raise ValueError(reason)
    key = effect_key(kind, comp)
    effect = rules_hooks.effect_for(key)
    if effect is not None:
        inputs_fn = rules_hooks.inputs_for(key)
        inputs = inputs_fn(state, registry, player_id) if inputs_fn is not None else []
        effect(state, registry, player_id, offer_inputs.validate_params(inputs, params or {}))
    # Koszt po efekcie: efekt może sprawdzać gotowość komponentu (np. bohater) bez wyjątków.
    pay_cost(state, registry, player_id, kind, comp)
    return True


# Catalog timing trigger -> queue moment label (``queued_plays`` sorts WHEN before AFTER).
# T-0353/9 (user decision 2026-12-11): INSTEAD counts as WHEN (replacing an event is typical
# of "when", R_abilities); no-spec and DURING components keep the open pause's moment.
_TRIGGER_MOMENT: dict[TriggerKind, str] = {
    TriggerKind.WHEN: Moment.WHEN.value,
    TriggerKind.INSTEAD: Moment.WHEN.value,
    TriggerKind.AFTER: Moment.AFTER.value,
    TriggerKind.BEFORE: Moment.BEFORE.value,
    TriggerKind.AT_START: Moment.START.value,
    TriggerKind.AT_END: Moment.END.value,
}


def component_moment(
    registry: StaticDataRegistry, kind: str, component: str, fallback: str
) -> str:
    """The component's OWN window moment for queue ordering, from its catalog timing spec.

    Faction abilities and leaders carry a timing spec built from their printed window text
    (``when``/``after``/...); breakthroughs, faction tech and units have none. Without a usable
    spec the caller falls back to the open pause's moment.
    """
    try:
        category = ComponentCategory(_CATEGORY[kind])
    except (KeyError, ValueError):
        return fallback
    spec = registry.catalog.timing_spec(ComponentRef(category, component))
    if spec is None:
        return fallback
    return _TRIGGER_MOMENT.get(spec.trigger, fallback)


def _use_in_window(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    kind: str,
    component: str,
    params: Mapping[str, Any] | None,
    info: Mapping[str, Any],
) -> tuple[GameState, bool]:
    """Użycie „During X: you may…" (RULES.md 62.0): bez akcji tury, efekt + koszt na klonie."""
    key = effect_key(kind, component)
    if state.held_play is not None and not _flag(
        _HOLD_RESPONSES, _VARIANT_HOLD_RESPONSES, registry, key
    ):
        from src.core import card_hold  # lokalnie: card_hold importuje moduły kart

        card_hold.require_no_hold(state)
    check = _active(_WINDOW_USES, _VARIANT_WINDOW_USES, registry, key)
    if check is None:  # fail closed: no registration for the version in play = not usable
        raise ValueError(f"{component} has no window use in this content set.")
    reason = check(state, registry, player_id)
    if reason is not None:
        raise ValueError(reason)
    new_state = state.clone()
    # T-0346: a window use that resolves now (this pause, or a standing window) counts as
    # played in the open pause, so the grouped pass record at its close excludes the user -
    # like an action-card/promissory play (``note_pause_played``). Marked on the clone before
    # the effect runs (validation already passed; a failed effect discards the clone), as in
    # ``action_cards``. The queue-validation probe in ``play`` discards its clone, so queueing
    # still does not mark (T-0353: only actual resolution marks).
    from src.core import reaction_window  # local: this module is imported by the window stack

    reaction_window.note_pause_played(new_state, player_id)
    effect = rules_hooks.effect_for(key)
    if effect is not None:
        inputs_fn = rules_hooks.inputs_for(key)
        inputs = inputs_fn(state, registry, player_id) if inputs_fn is not None else []
        effect(new_state, registry, player_id, offer_inputs.validate_params(inputs, params or {}))
    if not _flag(_DEFERRED_COST, _VARIANT_DEFERRED_COST, registry, key):
        pay_cost(new_state, registry, player_id, kind, component)
    return new_state, bool(info["implemented"])


def _component_point(
    registry: StaticDataRegistry, kind: str, component: str, moment_value: str
) -> tuple[GameEvent, Moment] | None:
    """The component's own window point, classified from its catalog timing phrase.

    ``None`` when the component has no usable spec (no-spec/DURING): the caller then falls
    back to the open pause's moment (user decision 2026-12-11, option A).
    """
    from src.core.game_events import classify_window  # local: module import context

    try:
        category = ComponentCategory(_CATEGORY[kind])
    except (KeyError, ValueError):
        return None
    spec = registry.catalog.timing_spec(ComponentRef(category, component))
    if spec is None or _TRIGGER_MOMENT.get(spec.trigger) != moment_value:
        return None
    ref = classify_window(spec.raw_text)
    if ref is None:
        return None
    return ref.event, ref.moment


def _in_pause_group(
    state: GameState, registry: StaticDataRegistry, kind: str, component: str, moment_value: str
) -> bool:
    """Is the component use's own window inside the open pause's group? (T-0353/7).

    With a classified point the check is exact (``(event, moment)`` in the group - the
    shared ``queued_plays.pause_points`` lookup); without one the component moment (the
    pause's own, by fallback) decides, so it queues.
    """
    group = queued_plays.pause_points(state)
    if group is None:
        return False
    point = _component_point(registry, kind, component, moment_value)
    if point is not None:
        return point in group
    return any(point_moment.value == moment_value for _event, point_moment in group)


# T-0464: extra classified points an ``available_now`` offer may match for a pause
# point, beyond the queue group of ``_in_pause_group``. A protective pause blocks
# the STEP decision it protects (the next research decision; assigning the hits
# of the rolled combat round), and a component whose printed window names the
# preceding moment of that same step is usable at that decision even though its
# classified point is outside the pause's queue group: "when a player spends
# resources to research" / "when you research" at the after-research pause, and
# "at the start of each combat round" / "before a hit would be assigned" at the
# after-the-roll pause (the hits point already shares that pause's key in
# ``reaction_pause.window_key``). Offer scope only: queue scoping
# (``would_queue``) is unchanged, so such uses still resolve immediately, and
# the row reaching this predicate is already playable - the component's own
# live window check passed - so a component whose check fails stays hidden.
_OFFER_EXTRA_POINTS: dict[tuple[GameEvent, Moment], tuple[tuple[GameEvent, Moment], ...]] = {
    (GameEvent.TECHNOLOGY_RESEARCH, Moment.AFTER): (
        (GameEvent.TECHNOLOGY_RESEARCH, Moment.WHEN),
        (GameEvent.RESOURCES_SPENT, Moment.WHEN),
    ),
    (GameEvent.COMBAT_ROLL, Moment.AFTER): (
        (GameEvent.COMBAT_ROUND, Moment.START),
        (GameEvent.HITS_ASSIGNED, Moment.BEFORE),
    ),
    (GameEvent.COMBAT_STEP, Moment.AFTER): (
        (GameEvent.COMBAT_ROUND, Moment.START),
        (GameEvent.HITS_ASSIGNED, Moment.BEFORE),
    ),
}


def _offer_in_pause_group(
    state: GameState, registry: StaticDataRegistry, kind: str, component: str, moment_value: str
) -> bool:
    """Is a playable window component offered beside the open pause? (T-0441 as widened by T-0464).

    The queue group decides first; the pause point's extra offer points (above)
    widen it for the components described there. Unclassified components keep
    the moment fallback of ``_in_pause_group``.
    """
    if _in_pause_group(state, registry, kind, component, moment_value):
        return True
    pause = state.reaction_pause
    if pause is None:
        return False
    try:
        pause_point = (GameEvent(pause.event), Moment(pause.moment))
    except ValueError:
        return False
    extra = _OFFER_EXTRA_POINTS.get(pause_point)
    if not extra:
        return False
    return _component_point(registry, kind, component, moment_value) in extra


def would_queue(
    state: GameState, registry: StaticDataRegistry, kind: str, component: str
) -> bool:
    """Would ``play`` QUEUE this window use in ``state`` (vs resolve it as today)?

    The faction-component router uses it (attempt 2/should-fix 3): a use that resolves
    immediately (standing window, or its window outside the open pause's group) must keep
    its normal named commit label even when the player already has a queued play pending -
    ``queued_plays.queue_outcome`` alone cannot tell the two apart for components.
    """
    pause = state.reaction_pause
    if pause is None:
        return False
    if _flag(_STANDING_WINDOWS, _VARIANT_STANDING_WINDOWS, registry, effect_key(kind, component)):
        return False
    moment = component_moment(registry, kind, component, pause.moment)
    return _in_pause_group(state, registry, kind, component, moment)


def play(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    kind: str,
    component: str,
    params: Mapping[str, Any] | None = None,
    *,
    actor_id: str | None = None,
) -> tuple[GameState, bool]:
    """Aktywny gracz zagrywa ACTION komponentu frakcji (akcja komponentu tury).

    Błąd na dowolnym etapie = ``ValueError`` i ZERO zmian (praca na klonie).

    Returns:
        ``(nowy stan, implemented)``.
    """
    from src.core import component_action  # lokalnie: component_action importuje ten moduł

    if actor_id is not None and actor_id != player_id:
        raise ValueError(f"{actor_id} cannot use a component for {player_id}.")
    # Attempt 2/4: ``__*`` keys are core-internal; strip any a client injected.
    params = {k: v for k, v in dict(params or {}).items() if not str(k).startswith("__")}
    info = form(state, registry, player_id, kind, component)
    if info["mode"] == "passive":
        raise ValueError(f"{info['name']} has no ACTION - it works on its own.")
    reason = block_reason(state, registry, player_id, kind, component)
    if reason is not None:
        raise ValueError(reason)
    if info["mode"] == "window":
        pause = state.reaction_pause
        moment = (
            component_moment(registry, kind, component, pause.moment)
            if pause is not None
            else ""
        )
        # Attempt 3 nit: the shared scope check (standing + pause group) lives in
        # ``would_queue`` - the same predicate the router uses for its label.
        if pause is not None and would_queue(state, registry, kind, component):
            # T-0353/7: only a use whose own window belongs to the open pause's group queues;
            # any other window use during a pause resolves as today (below). A queued use is
            # validated as today (on a clone) and then QUEUED privately (RULES.md 54.17). The
            # entry carries the COMPONENT's own moment (its catalog timing spec) when it has
            # one, else the pause's moment. T-0353/4b: queueing does not mark ``played`` -
            # only the actual resolution (``queued_plays``) names the play in the feed.
            _use_in_window(state.clone(), registry, player_id, kind, component, params, info)
            new_state, queued = queued_plays.enqueue_or_notice(
                state, player_id, queued_plays.COMPONENT, component_id(kind, component),
                dict(params or {}), pause.key, pause.event, moment,
            )
            # Attempt 2/blocker 1: a successful queue counts as answered, exactly like a pass.
            if queued:
                new_state = queued_plays.mark_answered(new_state, player_id)
            return new_state, bool(info["implemented"])
        new_state, implemented = _use_in_window(
            state, registry, player_id, kind, component, params, info
        )
    else:
        new_state = component_action.play_component_action(
            state, player_id, component_id(kind, component), params=params
        )
        implemented = bool(info["implemented"])
    if new_state is not state:
        # Using an agent / faction component is a notable move (RULES.md 54.13).
        reaction_prefs.note_change(new_state, player_id, f"used {info['name']}")
    return new_state, implemented
