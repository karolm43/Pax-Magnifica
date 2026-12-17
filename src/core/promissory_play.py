"""Zagrywanie promissory notes z ręki, strefa gry i zwrot do właściciela — RULES.md 61.2.

Źródło reguł: ``docs/rules_tirules/R_promissory_notes.md``, ``C_promissory_notes.md``.

* **Id w ręce a dane.** Notki ogólne mają w danych szablon z kolorem (``<color>_cf``); w ręce
  leży konkretna kopia (``red_cf``). :func:`resolve` zwraca ``(szablon, właściciel)``: właściciel
  notki koloru = gracz tego koloru, notki frakcyjnej = gracz tej frakcji (rodzina).
* **Zakaz własnej notki** (R_promissory_notes: „A player cannot play their color's or faction's
  promissory notes").
* **Okno.** Notka z ``ACTION:`` = akcja komponentu tury. Pozostałe są REAKCJAMI w modelu okien
  kart akcji (RULES.md 53.5): zagrywalne, gdy silnik ma TERAZ otwarte okno z tekstu notki
  (``reaction_cards.open_windows``). „The <color> player" w oknie = właściciel notki jest podmiotem
  zdarzenia. Ręka zostaje ukryta (silnik nigdy nie pyta „czy masz notkę").
* **Po efekcie** (R_promissory_notes: zwrot PO pełnym rozstrzygnięciu): notka ze strefą gry
  (``playArea``) ląduje odkryta w strefie gracza; z „purge this card" znika z gry; pozostałe wracają
  do ręki właściciela.
* **„When you receive this card… must place it faceup"** (``playImmediately``: Alliance, Support
  for the Throne…) — :func:`on_received` kładzie notkę do strefy od razu przy otrzymaniu.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any

from src.core import (
    agenda_phase,
    component_action,
    offer_inputs,
    promissory_notes,
    queued_plays,
    reaction_cards,
    reaction_prefs,
    rules_hooks,
    triggers,
    variants,
)
from src.core.components import ComponentCategory, PromissoryNoteDef
from src.core.game_events import GameEvent, Moment, classify_window
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry

COLOR = "<color>"
CEASEFIRE_EFFECT = "promissory_notes:ceasefire"  # efekt trwały na właścicielu (akcja taktyczna)
POLITICAL_SECRET_EFFECT = "promissory_notes:political_secret"  # efekt na właścicielu (agenda)
_ACTION = re.compile(r"^\s*ACTION\s*:")
_PURGE_SELF = re.compile(r"\bpurge this card\b", re.IGNORECASE)

# Warunek dodatkowy zagrania reakcji: (stan, rejestr, gracz, okno) -> powód odmowy albo None.
# Notki, których okno nie ma relacji „you"/„the <color> player" do podmiotu (np. „After you and
# your opponent roll dice" — dotyczy obu stron walki); warunek notki sprawdza resztę.
_ANY_SUBJECT: set[str] = set()
# PAX versions of the same allowance: (źródło modułu, szablon) - an official note may not be
# variant-scoped, so the PAX text gets its own entry (R67.8).
_VARIANT_ANY_SUBJECT: set[tuple[str, str]] = set()


def any_subject(template: str, *, variant: str | None = None) -> None:
    """Okno notki pasuje niezależnie od podmiotu zdarzenia (warunek notki pilnuje reszty).

    ``variant`` = źródło modułu wariantu (jak :func:`condition`): the allowance holds only
    while that module's version of the note is in play.
    """
    if variant is not None:
        _VARIANT_ANY_SUBJECT.add((variant, template))
        return
    _ANY_SUBJECT.add(template)


def any_subject_active(registry: StaticDataRegistry, template: str) -> bool:
    """Does the note in play ignore the window's subject (official or PAX registration)?"""
    if template in _ANY_SUBJECT:
        return True
    source = registry.variant_replaced.get(effect_key(template))
    return source is not None and (source, template) in _VARIANT_ANY_SUBJECT


NoteCondition = Callable[
    [GameState, StaticDataRegistry, str, reaction_cards.OpenWindow], str | None
]
_CONDITIONS: dict[str, NoteCondition] = {}
# PAX versions of the same registrations: (źródło modułu, szablon) -> warunek (R67.8).
_VARIANT_CONDITIONS: dict[tuple[str, str], NoteCondition] = {}


def _active[V](
    official: Mapping[str, V],
    by_variant: Mapping[tuple[str, str], V],
    registry: StaticDataRegistry,
    template: str,
) -> list[V]:
    """Registrations in play for a note template (official first, then the variant delta)."""
    return variants.active_entries(
        registry, effect_key(template), official.get(template), by_variant, template
    )


def condition(
    template: str, *, variant: str | None = None
) -> Callable[[NoteCondition], NoteCondition]:
    """Rejestruje warunek zagrania notki-reakcji (np. „system zawiera Twoje jednostki").

    ``variant`` = źródło modułu wariantu: warunek obowiązuje tylko, gdy ten moduł podmienił
    notkę (``variants.entry_active``, R67.8).
    """
    if variant is not None:
        def decorate_variant(fn: NoteCondition) -> NoteCondition:
            stored = (variant, template)
            if stored in _VARIANT_CONDITIONS:
                raise ValueError(f"Condition already registered for {template} ({variant}).")
            _VARIANT_CONDITIONS[stored] = fn
            return fn

        return decorate_variant

    def decorate(fn: NoteCondition) -> NoteCondition:
        if template in _CONDITIONS:
            raise ValueError(f"Condition already registered for {template}.")
        _CONDITIONS[template] = fn
        return fn

    return decorate


def conditions_for(
    registry: StaticDataRegistry, template: str
) -> list[NoteCondition]:
    """Warunki notki w wersji, która jest w grze (pusto = brak / komponent zastąpiony).

    ``inherit_official`` returns the official condition first and the PAX delta after it.
    """
    return _active(_CONDITIONS, _VARIANT_CONDITIONS, registry, template)


def condition_for(
    registry: StaticDataRegistry, template: str
) -> NoteCondition | None:
    """The effective condition (the variant delta when there is one), for single checks."""
    entries = conditions_for(registry, template)
    return entries[-1] if entries else None


ActionBlocker = Callable[[GameState, StaticDataRegistry, str], str | None]
_ACTION_BLOCKERS: dict[str, ActionBlocker] = {}
_VARIANT_ACTION_BLOCKERS: dict[tuple[str, str], ActionBlocker] = {}


def action_blocker(
    template: str, *, variant: str | None = None
) -> Callable[[ActionBlocker], ActionBlocker]:
    """Rejestruje warunek zagrania notki ACTION (powód odmowy albo None) - np. Fires of the
    Gashlai: nie dla gracza, który ma już technologię war suna (F_muaat).

    ``variant`` as in :func:`condition`.
    """
    if variant is not None:
        def decorate_variant(fn: ActionBlocker) -> ActionBlocker:
            stored = (variant, template)
            if stored in _VARIANT_ACTION_BLOCKERS:
                raise ValueError(
                    f"Action blocker already registered for {template} ({variant})."
                )
            _VARIANT_ACTION_BLOCKERS[stored] = fn
            return fn

        return decorate_variant

    def decorate(fn: ActionBlocker) -> ActionBlocker:
        if template in _ACTION_BLOCKERS:
            raise ValueError(f"Action blocker already registered for {template}.")
        _ACTION_BLOCKERS[template] = fn
        return fn

    return decorate


def action_blockers_for(
    registry: StaticDataRegistry, template: str
) -> list[ActionBlocker]:
    """Blokady ACTION notki w wersji, która jest w grze (pusto = brak / zastąpiona)."""
    return _active(_ACTION_BLOCKERS, _VARIANT_ACTION_BLOCKERS, registry, template)


def action_blocker_for(
    registry: StaticDataRegistry, template: str
) -> ActionBlocker | None:
    """The effective blocker (the variant delta when there is one), for single checks."""
    entries = action_blockers_for(registry, template)
    return entries[-1] if entries else None


# Notes that stay in play after their owner is eliminated and leave with their own effect
# (Share Knowledge, RULES.md 62.26).
_STAYS_AFTER_ELIMINATION: set[str] = set()


def stays_after_elimination(template: str) -> None:
    _STAYS_AFTER_ELIMINATION.add(template)


def outlives_owner(template: str) -> bool:
    return template in _STAYS_AFTER_ELIMINATION


def silenced(state: GameState, player_id: str) -> bool:
    """Political Secret: gracz nie może grać kart akcji ani używać zdolności frakcji."""
    return any(
        e.key == POLITICAL_SECRET_EFFECT and e.owner == player_id for e in state.active_effects
    )


def ceasefire_blocks(state: GameState, player_id: str) -> bool:
    """Ceasefire: gracz nie może ruszać jednostek do aktywnego systemu."""
    return any(e.key == CEASEFIRE_EFFECT and e.owner == player_id for e in state.active_effects)


def effect_key(template: str) -> str:
    """Klucz notki w rejestrze efektów (``promissory_notes:<szablon>``)."""
    return f"{ComponentCategory.PROMISSORY_NOTE.value}:{template}"


# --- Dane i właściciel -------------------------------------------------------------------------


def _templates(registry: StaticDataRegistry) -> Mapping[str, Any]:
    return registry.catalog.all(ComponentCategory.PROMISSORY_NOTE)


def note_def(registry: StaticDataRegistry, template: str) -> PromissoryNoteDef:
    """Definicja notki (po szablonie).

    Raises:
        ValueError: Nieznana notka.
    """
    card = _templates(registry).get(template)
    if not isinstance(card, PromissoryNoteDef):
        raise ValueError(f"Unknown promissory note: {template}")
    return card


def resolve(
    state: GameState, registry: StaticDataRegistry, note_id: str
) -> tuple[str, str | None]:
    """``(szablon, właściciel)`` notki z ręki/strefy (właściciel ``None``, gdy nie gra).

    Raises:
        ValueError: Id nie pasuje do żadnej notki w danych.
    """
    templates = _templates(registry)
    if note_id in templates:
        card = templates[note_id]
        faction = getattr(card, "faction", None)
        return note_id, _faction_owner(state, registry, faction)
    for template in templates:
        if COLOR not in template:
            continue
        pattern = re.escape(template).replace(re.escape(COLOR), "(?P<color>[a-z0-9]+)")
        match = re.fullmatch(pattern, note_id)
        if match is None:
            continue
        color = match.group("color")
        owner = next((pid for pid, p in state.players.items() if p.color == color), None)
        return template, owner
    raise ValueError(f"Unknown promissory note: {note_id}")


def _faction_owner(
    state: GameState, registry: StaticDataRegistry, faction: str | None
) -> str | None:
    if not faction:
        return None
    from src.core import faction_support  # local: registry imports this module

    for pid, player in state.players.items():
        own = registry.factions.get(player.faction or "")
        family = registry.faction_family(own) if own is not None else None
        # A note of another id of the same hook module belongs to that player (the Obsidian is
        # the Firmament's late-game form: faction_support.MODULE_VARIANTS - 62.30).
        if faction in (player.faction, family) or faction in faction_support.faction_ids(
            player.faction or ""
        ):
            return pid
    return None


def note_text(state: GameState, registry: StaticDataRegistry, note_id: str) -> tuple[str, str]:
    """``(nazwa, tekst)`` notki z kolorem właściciela w miejscu ``<color>``."""
    template, owner = resolve(state, registry, note_id)
    card = note_def(registry, template)
    text = " ".join(card.texts.values())
    color = state.players[owner].color if owner is not None else None
    return card.name or template, text.replace(COLOR, color or "owner")


def _window_text(text: str) -> str:
    return text.split(":", 1)[0] if ":" in text else ""


def is_action(registry: StaticDataRegistry, template: str) -> bool:
    """Czy notka jest zagrywana jako akcja komponentu („ACTION:")."""
    text = " ".join(str(t) for t in note_def(registry, template).texts.values())
    return _ACTION.search(text) is not None


# PAX window overrides: a replaced note whose PAX text starts with a clause that is not its
# timing window (Gift of Prescience: "When you receive this card ...") declares its real timing
# points here, so playability and the drill-down do not parse the wrong first clause (R67.8).
_VARIANT_POINTS: dict[tuple[str, str], tuple[tuple[Any, Moment], ...]] = {}


def window_override(
    template: str, points: list[tuple[Any, Moment]], *, variant: str
) -> None:
    """Declare the PAX reaction windows of a replaced note (empty = no reaction window)."""
    _VARIANT_POINTS[(variant, template)] = tuple(points)


def _points(registry: StaticDataRegistry, template: str) -> list[tuple[Any, Moment]]:
    source = registry.variant_replaced.get(effect_key(template))
    if source is not None:
        override = _VARIANT_POINTS.get((source, template))
        if override is not None:
            return list(override)
    card = note_def(registry, template)
    ref = classify_window(_window_text(" ".join(card.texts.values())))
    return [(ref.event, ref.moment)] if ref is not None else []


def reaction_points(registry: StaticDataRegistry, template: str) -> list[tuple[Any, Moment]]:
    """Okna (zdarzenie, moment), w których notka reaguje (pusto = akcja albo okno nieznane)."""
    return [] if is_action(registry, template) else _points(registry, template)


REPLACED_REASON = "Replaced by the content set: its PAX effect is not coded yet."


def inert(registry: StaticDataRegistry, template: str) -> bool:
    """A replaced note with no PAX registration is inert (R67 §67.8 point 7, interim state).

    No official evaluator runs under PAX text and there is no manual fallback: the note is not
    playable. A PAX effect/hook, condition or action blocker counts as a registration.
    """
    key = effect_key(template)
    variant = registry.variant_replaced.get(key)
    if variant is None or variants.official_active(registry, key):
        return False
    return not (
        rules_hooks.variant_registered(key, variant)
        or (variant, template) in _VARIANT_CONDITIONS
        or (variant, template) in _VARIANT_ACTION_BLOCKERS
    )


def is_implemented(template: str) -> bool:
    """Whether the note's effect is coded (``register_effect``); uncoded notes are manual."""
    return rules_hooks.effect_for(effect_key(template)) is not None


def faction_note_owners(
    state: GameState, registry: StaticDataRegistry, points: set[tuple[Any, Moment]]
) -> set[str]:
    """Właściciele (w grze) notek FRAKCYJNYCH reagujących w oknach ``points`` (np. Gift of
    Prescience - koniec fazy strategii). Jawne: skład notek frakcji w grze jest publiczny; kto
    trzyma notkę - nie (pauza 54.10 liczy wtedy każdego innego gracza z notką w ręce).

    An uncoded note is manual tracking and cannot be a reaction candidate: it must not open a
    protective pause (e.g. a PAX note whose effect has no registered hook yet)."""
    owners: set[str] = set()
    for template, card in _templates(registry).items():
        if not isinstance(card, PromissoryNoteDef) or not card.faction:
            continue
        if not is_implemented(template):
            continue
        if not set(reaction_points(registry, template)) & points:
            continue
        owner = _faction_owner(state, registry, card.faction)
        if owner is not None:
            owners.add(owner)
    return owners


def reaction_moments(registry: StaticDataRegistry, template: str) -> set[str]:
    """Momenty (``when``/``after``…) okien, w których gra się notkę-reakcję (puste dla ACTION)."""
    return {moment.value for _event, moment in reaction_points(registry, template)}


def _subject_ok(
    window_text: str, owner: str | None, player_id: str, window: reaction_cards.OpenWindow
) -> bool:
    """„The <color> player …" = podmiotem okna jest właściciel; „you …" = sam grający."""
    lowered = window_text.lower()
    subject: str | None = window.subject
    if f"the {COLOR} player" in lowered:
        return subject is not None and subject == owner
    if re.search(r"\b(you|your)\b", lowered):
        return subject == player_id
    return True


# --- Zagrywalność ------------------------------------------------------------------------------


def _reaction_window(
    state: GameState, registry: StaticDataRegistry, player_id: str, template: str, owner: str | None
) -> tuple[reaction_cards.OpenWindow | None, str | None]:
    card = note_def(registry, template)
    window_text = _window_text(" ".join(card.texts.values()))
    points = _points(registry, template)
    if not points:
        return None, "The engine does not recognise this note's timing yet - resolve it by hand."
    reason: str | None = "There is no open window for this note right now."
    for window in reaction_cards.open_windows(state):
        if (window.event, window.moment) not in points:
            continue
        if not any_subject_active(registry, template) and not _subject_ok(
            window_text, owner, player_id, window
        ):
            continue
        refusal = next(
            (
                failure for fn in conditions_for(registry, template)
                if (failure := fn(state, registry, player_id, window)) is not None
            ),
            None,
        )
        if refusal is not None:
            reason = refusal
            continue
        return window, None
    return None, reason


def _inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, template: str
) -> list[dict[str, Any]]:
    fn = rules_hooks.inputs_for(effect_key(template))
    return fn(state, registry, player_id) if fn is not None else []


def playability(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Notki z ręki gracza: czy można je zagrać TERAZ (do przeciągania z ręki). Nie mutuje."""
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    rows: list[dict[str, Any]] = []
    for note_id in dict.fromkeys(player.private.promissory_notes):
        template, owner = resolve(state, registry, note_id)
        key = effect_key(template)
        implemented = rules_hooks.effect_for(key) is not None
        row: dict[str, Any] = {
            "note_id": note_id,
            "template": template,
            "owner_id": owner,
            "playable": False,
            "reason": None,
            "implemented": implemented,
            # Notka grana w odpowiedzi na okno (nie ACTION) - UI sygnalizuje ją przy zwiniętej ręce.
            "reaction": not is_action(registry, template),
        }
        rows.append(row)
        # Attempt 4/fix 8: the pending block applies only when this note would itself queue.
        # Attempt 5/nit 5: same scoping for the already-answered reason.
        has_pending = queued_plays.pending_for(state, player_id) is not None
        queue_window = None
        answered = (
            state.reaction_pause is not None and player_id in state.reaction_pause.passed
        )
        if (has_pending or answered) and not is_action(registry, template):
            queue_window, _ = _reaction_window(state, registry, player_id, template, owner)
        if note_id in queued_plays.reserved_ids(state, player_id, queued_plays.PROMISSORY):
            row["reason"] = queued_plays.QUEUED_REASON
        elif queue_window is not None and queued_plays.target_pause_key(
            state, queue_window.event, queue_window.moment
        ) is not None:
            row["reason"] = (
                queued_plays.PENDING_REASON if has_pending else queued_plays.ANSWERED_REASON
            )
        elif inert(registry, template):
            row["reason"] = REPLACED_REASON
        else:
            row["reason"] = _block_reason(
                state, registry, player_id, note_id, template, owner
            )
            if row["reason"] is None and implemented and not offer_inputs.has_legal_answer(
                _inputs(state, registry, player_id, template)
            ):
                row["reason"] = "No legal target for this note right now."
        row["playable"] = row["reason"] is None
    return rows


def _block_reason(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    note_id: str,
    template: str,
    owner: str | None,
) -> str | None:
    if owner == player_id:
        return "You cannot play your own promissory note - give it to another player."
    if owner is None:
        return "The owner of this note is not in the game."
    card = note_def(registry, template)
    if card.play_immediately:
        return "This note is placed in your play area automatically when you receive it."
    if is_action(registry, template):
        try:
            component_action.play_component_action(
                state, player_id, note_id, fire_after=False, run_effect=False
            )
        except ValueError as exc:
            return str(exc)
        rules_hooks.effect_for(effect_key(template))  # ładuje pakiet hooków (rejestr blokad)
        for blocker in action_blockers_for(registry, template):
            refusal = blocker(state, registry, player_id)
            if refusal is not None:
                return refusal
        return None
    _window, reason = _reaction_window(state, registry, player_id, template, owner)
    return reason


# --- Zagranie ----------------------------------------------------------------------------------


def play(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    note_id: str,
    params: Mapping[str, Any] | None = None,
    *,
    actor_id: str | None = None,
) -> tuple[GameState, bool]:
    """Gracz zagrywa notkę z ręki. Błąd = ``ValueError`` i ZERO zmian (klon).

    Notka-reakcja zagrywana w otwartej pauzie ochronnej na jedno z jej okien jest walidowana jak
    dziś, ale QUEUE'owana prywatnie (RULES.md 54.17): rozstrzygnie ją ``resolve_next`` po końcu
    pauzy. Notka zostaje w ręce (zarezerwowana); drugie zagranie tego gracza w tej pauzie wraca
    z prywatną notką i bez zmian.

    Returns:
        ``(nowy stan, implemented)``; bez efektu w kodzie notka jest zagrana (i zwrócona/położona
        wg tekstu), a skutek rozstrzyga operator.
    """
    if actor_id is not None and actor_id != player_id:
        raise ValueError(f"{actor_id} cannot play a promissory note for {player_id}.")
    # Attempt 2/4: ``__*`` keys are core-internal; strip any a client injected.
    params = {k: v for k, v in dict(params or {}).items() if not str(k).startswith("__")}
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if note_id not in player.private.promissory_notes:
        raise ValueError(f"You do not hold the promissory note {note_id}.")
    template, owner = resolve(state, registry, note_id)
    if inert(registry, template):
        raise ValueError(REPLACED_REASON)
    reason = _block_reason(state, registry, player_id, note_id, template, owner)
    if reason is not None:
        raise ValueError(reason)
    if not is_action(registry, template):
        window, _ = _reaction_window(state, registry, player_id, template, owner)
        if window is not None:
            pause_key = queued_plays.target_pause_key(state, window.event, window.moment)
            if pause_key is not None:
                _probe, implemented = _play_now(
                    state.clone(), registry, player_id, note_id, params, actor_id=actor_id
                )
                new_state, queued = queued_plays.enqueue_or_notice(
                    state, player_id, queued_plays.PROMISSORY, note_id, dict(params),
                    pause_key, window.event.value, window.moment.value,
                )
                # Attempt 2/blockers 1+2: queueing does NOT mark ``played`` (only the actual
                # resolution in ``_play_now`` does); a successful queue counts as answered.
                if queued:
                    new_state = queued_plays.mark_answered(new_state, player_id)
                return new_state, implemented
    return _play_now(state, registry, player_id, note_id, params, actor_id=actor_id)


def _play_now(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    note_id: str,
    params: Mapping[str, Any] | None = None,
    *,
    actor_id: str | None = None,
) -> tuple[GameState, bool]:
    """The note play itself (effect + disposal); :func:`play` handles the pause queue."""
    if actor_id is not None and actor_id != player_id:
        raise ValueError(f"{actor_id} cannot play a promissory note for {player_id}.")
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if note_id not in player.private.promissory_notes:
        raise ValueError(f"You do not hold the promissory note {note_id}.")
    template, owner = resolve(state, registry, note_id)
    if inert(registry, template):
        raise ValueError(REPLACED_REASON)
    reason = _block_reason(state, registry, player_id, note_id, template, owner)
    if reason is not None:
        raise ValueError(reason)
    key = effect_key(template)
    effect = rules_hooks.effect_for(key)
    values = offer_inputs.validate_params(
        _inputs(state, registry, player_id, template), dict(params or {})
    ) if effect is not None else dict(params or {})
    if is_action(registry, template):
        new_state = component_action.play_component_action(
            state, player_id, note_id, fire_after=False, run_effect=False
        )
    else:
        new_state = state.clone()
        window, _ = _reaction_window(state, registry, player_id, template, owner)
        if window is not None:
            values[reaction_cards.WINDOW_KEY] = window.as_dict()
            agenda_phase.note_reaction_played(new_state, window.as_dict())
    values["__note"] = note_id
    values["__owner"] = owner
    reaction_prefs.note_change(new_state, player_id, "played a promissory note")  # RULES.md 54.13
    if effect is not None:
        effect(new_state, registry, player_id, values)
    _dispose(new_state, registry, player_id, note_id, template, owner)
    if is_action(registry, template):
        triggers.fire(
            new_state, GameEvent.COMPONENT_ACTION, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "component": note_id},
        )
    from src.core import reaction_window  # local: this module is imported by the window stack

    reaction_window.note_pause_played(new_state, player_id)  # T-0333
    return new_state, effect is not None


def _dispose(
    state: GameState,
    registry: StaticDataRegistry,
    holder: str,
    note_id: str,
    template: str,
    owner: str | None,
) -> None:
    """Po efekcie: strefa gry / purge / zwrot do właściciela (R_promissory_notes)."""
    card = note_def(registry, template)
    text = " ".join(card.texts.values())
    player = state.players[holder]
    if note_id not in player.private.promissory_notes and (
        note_id not in player.promissory_notes_in_play
    ):
        return  # the effect itself moved the card on (Malevolency: given to a neighbor, 62.30)
    if any(template in cards for cards in state.planet_attachments.values()):
        # Notka przyczepiona do planety (Terraform): leży przy planecie, należy do jej kontrolera,
        # nie wraca do właściciela (F_ul terraform 1-2, RULES.md 62.18).
        promissory_notes.discard_from_hand(state, holder, note_id)
    elif card.play_area:
        promissory_notes.place_in_play(state, holder, note_id)
    elif _PURGE_SELF.search(text) or owner is None:
        promissory_notes.discard_from_hand(state, holder, note_id)
    elif note_id in state.players[holder].promissory_notes_in_play:
        pass  # the effect laid it in the play area until its return condition (The Cavalry)
    else:
        promissory_notes.return_from_hand(state, holder, owner, note_id)


# Notes placed in the play area when RECEIVED although the data flag is false: the PAX text
# says so in its first clause (Gift of Prescience, R67.8). Same variant gate as a hook.
_VARIANT_RECEIVED: set[tuple[str, str]] = set()
# PAX notes placed faceup only when received FROM THEIR OWNER ([color] player, P18 SftT).
_VARIANT_FROM_OWNER: set[tuple[str, str]] = set()


def place_on_receive(template: str, *, variant: str) -> None:
    """The replaced note is placed faceup in the receiver's play area on receipt."""
    _VARIANT_RECEIVED.add((variant, template))


def receive_from_owner(template: str, *, variant: str) -> None:
    """The replaced note is placed faceup only when received from its owner ([color] player)."""
    _VARIANT_FROM_OWNER.add((variant, template))


def _placed_on_receive(registry: StaticDataRegistry, template: str) -> bool:
    if note_def(registry, template).play_immediately:
        return True
    source = registry.variant_replaced.get(effect_key(template))
    return source is not None and (source, template) in _VARIANT_RECEIVED


def _receives_from_owner(registry: StaticDataRegistry, template: str) -> bool:
    source = registry.variant_replaced.get(effect_key(template))
    return source is not None and (source, template) in _VARIANT_FROM_OWNER


def on_received(
    state: GameState, receiver_id: str, note_id: str, giver_id: str | None = None
) -> None:
    """„When you receive this card… place it faceup in your play area" (MUTUJE ``state``).

    Wołane centralnie przez ``promissory_notes.transfer``. Efekt przy położeniu (np. +1 VP) to
    efekt notki ``register_effect`` z ``params["__received"] = True``.
    """
    registry = rules_hooks.bound_registry()
    if registry is None:
        return
    try:
        template, owner = resolve(state, registry, note_id)
    except ValueError:
        return
    if not _placed_on_receive(registry, template) or owner == receiver_id or owner is None:
        return
    if (
        giver_id is not None
        and _receives_from_owner(registry, template)
        and giver_id != owner
    ):
        return
    promissory_notes.place_in_play(state, receiver_id, note_id)
    effect = rules_hooks.effect_for(effect_key(template))
    if effect is not None:
        params = {"__received": True, "__note": note_id, "__owner": owner}
        effect(state, registry, receiver_id, params)


def notes_in_play(
    state: GameState, registry: StaticDataRegistry, holder: str, template: str
) -> list[tuple[str, str | None]]:
    """Notki danego szablonu w strefie gracza: ``[(id kopii, właściciel)]``."""
    found: list[tuple[str, str | None]] = []
    for note_id in state.players[holder].promissory_notes_in_play:
        try:
            note_template, owner = resolve(state, registry, note_id)
        except ValueError:
            continue
        if note_template == template:
            found.append((note_id, owner))
    return found


def form(
    state: GameState, registry: StaticDataRegistry, player_id: str, note_id: str
) -> dict[str, Any]:
    """Opis notki dla UI: tekst z kolorem, właściciel, czy silnik ją automatyzuje i formularz."""
    template, owner = resolve(state, registry, note_id)
    name, text = note_text(state, registry, note_id)
    key = effect_key(template)
    inputs = _inputs(state, registry, player_id, template) if rules_hooks.effect_for(key) else []
    return {
        "note_id": note_id,
        "template": template,
        "owner_id": owner,
        "name": name,
        "text": text,
        "action": is_action(registry, template),
        "implemented": rules_hooks.effect_for(key) is not None,
        "inputs": inputs,
    }
