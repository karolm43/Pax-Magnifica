"""Zagrywanie kart akcji w fazie akcji (RULES.md 53): ręka -> walidacja -> efekt -> odrzucone.

Zakres: karty z oknem ``ACTION`` (zagrywane JAKO akcja komponentu, R_component_action). Karty
reakcji (when/after/before/instead) wymagają modelu STOP i predykatów zagrywalności
(RULES.md 43.4) - tu odrzucane z jasnym komunikatem. Funkcja jest CZYSTA (``state -> state``).

Efekt karty to funkcja zarejestrowana przez ``rules_hooks.register_effect("action_cards:<id>")``
(pakiet ``core/hooks/action_cards.py``). Karta BEZ efektu nie blokuje gry (RULES.md 43.1 pkt 7,
43.3): idzie na stos odrzuconych, liczy się jako akcja, a wynik zwraca ``implemented=False`` -
operator rozstrzyga skutek ręcznie (God-Mode).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    agenda_phase,
    card_draw,
    card_hold,
    component_action,
    hand_limit,
    messages,
    offer_inputs,
    promissory_play,
    queued_plays,
    reaction_cards,
    reaction_prefs,
    reaction_window,
    rules_hooks,
    triggers,
)
from src.core.components import ActionCardDef, ComponentCategory, ComponentRef
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, HeldPlay
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry
from src.core.timing_spec import TriggerKind


def effect_key(card_id: str) -> str:
    """Klucz komponentu karty akcji w rejestrze efektów (``kategoria:id``)."""
    return f"{ComponentCategory.ACTION_CARD.value}:{card_id}"


def _borrowed(state: GameState, player_id: str, card_id: str) -> GameState:
    """Clone of ``state`` with the Salvage Yard card in the hand (Dok 'N Pic's Salvage Yard)."""
    probe = state.clone()
    card_draw.borrow_salvage_yard_card(probe, player_id, card_id)
    return probe


def card_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, card_id: str
) -> tuple[bool, list[dict[str, Any]]]:
    """Opis wyborów do formularza zagrania karty: ``(implemented, wejścia)``.

    ``implemented=False`` = karta bez efektu w silniku (zagranie = ręczne rozstrzygnięcie).

    Raises:
        ValueError: Karta nieznana albo nie ma jej w ręce gracza.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if card_id not in player.private.action_cards:
        if card_id not in card_draw.salvage_yard_cards(state, player_id):
            raise ValueError(
                f"You do not have {messages.action_card_name(registry, card_id)} in your hand."
            )
        state = _borrowed(state, player_id, card_id)  # Salvage Yard: "as if in your hand"
    if not isinstance(registry.catalog.get(ComponentCategory.ACTION_CARD, card_id), ActionCardDef):
        raise ValueError("That action card is not known.")
    key = effect_key(card_id)
    if rules_hooks.effect_for(key) is None:
        return False, []
    inputs_fn = rules_hooks.inputs_for(key)
    inputs = inputs_fn(state, registry, player_id) if inputs_fn is not None else []
    # Bez domyślnych podpowiedzi z tekstem karty: okno pokazuje tekst karty raz, nad formularzem
    # (decyzja użytkownika 2026-11-16 - tekst się nie dubluje); ``hint`` to tylko porada hooka.
    return True, inputs


def card_summary(
    state: GameState, registry: StaticDataRegistry, player_id: str, card_id: str
) -> str | None:
    """Krótki opis „dotyczy: …" z bieżącego stanu gracza (``None`` = brak podglądu dla karty)."""
    preview = rules_hooks.preview_for(effect_key(card_id))
    return preview(state, registry, player_id) if preview is not None else None


def _has_legal_choices(inputs: list[dict[str, Any]]) -> bool:
    """Czy każde wymagane wejście formularza ma dość opcji (inaczej: nie do rozstrzygnięcia).
    "A or B" groups and dependent fields: ``offer_inputs.has_legal_answer``."""
    return offer_inputs.has_legal_answer(inputs)


def forbidden_reason(state: GameState, player_id: str) -> str | None:
    """Powód zakazu zagrywania kart akcji przez efekt gry (hook FORBID; Political Censure)."""
    reasons = rules_hooks.forbidden(rules_hooks.POINT_ACTION_CARDS_FORBIDDEN, state, player_id)
    return sorted(reasons)[0] if reasons else None


def playability(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Które karty z ręki gracza można zagrać TERAZ jako akcję (do przeciągania z ręki w UI).

    Dla każdej unikalnej karty: ``card_id``, ``playable``, ``reason`` (gdy nie), ``implemented``,
    ``reaction`` (karta reakcji, nie ACTION).
    Karta jest zagrywalna, gdy: ma okno ACTION, tura/faza/okno pozwalają na akcję komponentu
    (te same walidacje co ``play_action_card``) i - gdy silnik ją automatyzuje - istnieją
    legalne cele dla każdego wymaganego wyboru (R_action_cards: nie można zagrać karty,
    której nie da się w pełni rozstrzygnąć). Nie mutuje stanu.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    result: list[dict[str, Any]] = []
    in_hand = list(dict.fromkeys(player.private.action_cards))
    yard = [c for c in dict.fromkeys(card_draw.salvage_yard_cards(state, player_id))
            if c not in in_hand]  # Dok 'N Pic's Salvage Yard: played "as if in your hand"
    original = state
    for card_id in [*in_hand, *yard]:
        # Salvage Yard cards are judged on a clone where they already lie in the hand.
        entry_state = _borrowed(original, player_id, card_id) if card_id in yard else original
        result.append(
            _playability_entry(original, entry_state, registry, player_id, card_id, card_id in yard)
        )
    return result


def _playability_entry(
    original: GameState,
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    from_yard: bool,
) -> dict[str, Any]:
    """One card's row of :func:`playability` (the single implementation)."""
    spec = registry.catalog.timing_spec(ComponentRef(ComponentCategory.ACTION_CARD, card_id))
    # ``reaction`` = karta grana w odpowiedzi na okno (nie ACTION): UI sygnalizuje ją także
    # przy zwiniętej ręce, bo okno reakcji mija z następnym krokiem gry (RULES.md 54.8).
    entry: dict[str, Any] = {
        "card_id": card_id, "playable": False, "reason": None, "implemented": False,
        "reaction": spec is None or spec.trigger is not TriggerKind.ACTION,
        "from_planet": card_draw.SALVAGE_YARD_PLANET if from_yard else None,
    }
    if card_id in queued_plays.reserved_ids(original, player_id, queued_plays.ACTION_CARD):
        entry["reason"] = queued_plays.QUEUED_REASON
        return entry
    if queued_plays.pending_for(original, player_id) is not None:
        # Attempt 4/fix 8: the pending block applies only when THIS play would itself
        # queue (its window is in the open pause's group) - a Sabotage answering a held
        # card (no pause stands) must stay playable, or its owner gets auto-passed.
        window = reaction_cards.window_for(state, registry, player_id, card_id)
        if window is not None and queued_plays.target_pause_key(
            original, window.event, window.moment
        ) is not None:
            entry["reason"] = queued_plays.PENDING_REASON
            return entry
    if (
        original.reaction_pause is not None
        and player_id in original.reaction_pause.passed
    ):
        # Attempt 5/nit 5: after answering (pass/auto-pass) a would-queue card shows a
        # private reason instead of offering a drag that would 422.
        window = reaction_cards.window_for(state, registry, player_id, card_id)
        if window is not None and queued_plays.target_pause_key(
            original, window.event, window.moment
        ) is not None:
            entry["reason"] = queued_plays.ANSWERED_REASON
            return entry
    over = hand_limit.over_limit_reason(original, player_id)
    if over is not None:  # R_action_cards: nadwyżki nie wolno „zagrać do siedmiu”
        entry["reason"] = over
        return entry
    if promissory_play.silenced(state, player_id):
        entry["reason"] = "Political Secret: you cannot play action cards during this agenda."
        return entry
    banned = forbidden_reason(state, player_id)
    if banned is not None:
        entry["reason"] = banned
        return entry
    if spec is None or spec.trigger is not TriggerKind.ACTION:
        # Karta reakcji: zagrywalna, gdy silnik ma TERAZ otwarte pasujące okno (RULES.md 53.5).
        ok, reason, _window = reaction_cards.available(state, registry, player_id, card_id)
        implemented, inputs = card_inputs(state, registry, player_id, card_id)
        entry["implemented"] = implemented
        if state.held_play is not None and not card_hold.is_sabotage(card_id):
            entry["reason"] = "A played card is waiting for a possible Sabotage."
        elif state.held_play is not None and not card_hold.may_cancel(
            state.held_play, player_id
        ):
            entry["reason"] = "You can no longer respond to this card."
        elif not ok:
            entry["reason"] = reason
        elif implemented and not _has_legal_choices(inputs):
            entry["reason"] = "No legal target for this card right now."
        else:
            entry["playable"] = True
        return entry
    try:
        component_action.play_component_action(
            state, player_id, card_id, fire_after=False
        )
    except ValueError as exc:
        entry["reason"] = str(exc)
        return entry
    implemented, inputs = card_inputs(state, registry, player_id, card_id)
    entry["implemented"] = implemented
    if implemented and not _has_legal_choices(inputs):
        entry["reason"] = "No legal target for this card right now."
        return entry
    entry["playable"] = True
    return entry


def card_playable(
    state: GameState, registry: StaticDataRegistry, player_id: str, card_id: str
) -> bool:
    """Whether ONE card is playable now - the per-card form of :func:`playability`.

    Hold-rewind candidates ask this only for the few cards whose timing window is open in a
    snapshot, instead of evaluating a whole hand per snapshot (T-0887). A card in neither the
    hand nor the Salvage Yard is simply not playable (absent from the whole-hand rows).
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    from_yard = (
        card_id not in player.private.action_cards
        and card_id in card_draw.salvage_yard_cards(state, player_id)
    )
    if card_id not in player.private.action_cards and not from_yard:
        return False
    entry_state = _borrowed(state, player_id, card_id) if from_yard else state
    entry = _playability_entry(state, entry_state, registry, player_id, card_id, from_yard)
    return bool(entry["playable"])


def _play_reaction_card(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
    now: float | None = None,
    *,
    from_yard: bool = False,
    queued_pause_key: str | None = None,
) -> tuple[GameState, bool]:
    """Zagranie karty REAKCJI w otwartym oknie - albo od razu, albo QUEUE w pauzie ochronnej.

    Gdy trwa pauza ochronna (RULES.md 54.10) i karta reaguje na jedno z jej okien, zagranie jest
    walidowane dokładnie jak dziś (pełne zagranie na klonie), ale NIE rozstrzyga się od razu:
    trafia do prywatnej kolejki (54.17) i rozstrzygnie ją ``queued_plays.resolve_next`` po końcu
    pauzy, w kolejności zasad. Karta zostaje w ręce (zarezerwowana); drugie zagranie tego samego
    gracza w tej pauzie jest odrzucane z prywatną notką (jedno oczekujące na gracza).

    T-0353/2: a Salvage Yard card is queued from the UN-borrowed state (the public yard and
    the hand stay untouched); only the validation probe borrows it on its clone, and the
    entry's ``from_yard`` field borrows it for real at resolution. T-0353/4b: queueing does
    NOT mark the player as having played - only the actual resolution does (a returned play
    must stay visible in the pause's pass record). Attempt 2/blocker 1: a successful queue
    counts the player as having ANSWERED the pause (exactly like a pass).
    """
    ok, reason, window = reaction_cards.available(state, registry, player_id, card_id)
    if not ok or window is None:
        raise ValueError(reason or "There is no open window for this card right now.")
    pause_key = queued_plays.target_pause_key(state, window.event, window.moment)
    if pause_key is not None:
        probe_base = _borrowed(state, player_id, card_id) if from_yard else state.clone()
        # Attempt 10/fix 3: validate as at RESOLUTION time (pause closed, key forgotten
        # so moment windows stay live) - effects whose steps are pause-gated (e.g. Coup
        # replacing the strategy pick) must queue, not fail the probe with a 422.
        if probe_base.reaction_pause is not None and probe_base.reaction_pause.key == pause_key:
            probe_base.reaction_pause = None
            probe_base.reaction_pause_seen = [
                k for k in probe_base.reaction_pause_seen if k != pause_key
            ]
        _probe, implemented = _play_reaction_card_resolved(
            probe_base, registry, player_id, card_id, params, now
        )
        new_state, queued = queued_plays.enqueue_or_notice(
            state, player_id, queued_plays.ACTION_CARD, card_id, dict(params),
            pause_key, window.event.value, window.moment.value, from_yard=from_yard,
        )
        if queued:
            new_state = queued_plays.mark_answered(new_state, player_id)
        return new_state, implemented
    resolved_base = _borrowed(state, player_id, card_id) if from_yard else state
    return _play_reaction_card_resolved(
        resolved_base, registry, player_id, card_id, params, now,
        queued_pause_key=queued_pause_key,
    )


def _play_reaction_card_resolved(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
    now: float | None = None,
    *,
    queued_pause_key: str | None = None,
) -> tuple[GameState, bool]:
    """Zagranie karty REAKCJI (when/after/before/at start/at end) w otwartym oknie.

    To NIE jest akcja tury: nie zużywa akcji i może ją zagrać każdy gracz, któremu pasuje okno
    (``reaction_cards.available``). Efekt dostaje okno w ``params["__window"]``. Praca na klonie:
    błąd = zero zmian.
    """
    ok, reason, window = reaction_cards.available(state, registry, player_id, card_id)
    if not ok or window is None:
        raise ValueError(reason or "There is no open window for this card right now.")
    new_state = state.clone()
    window_dict = window.as_dict()
    # T-0353/5: a queued play resolving into a Sabotage hold carries its pause key on the
    # HeldPlay field (``queued_pause_key`` kwarg above), so the hold's release can re-open
    # the pause. Client params never carry it (stripped at the entry point, attempt 2/4).
    values = dict(params)
    eligible = card_hold.eligible_players(new_state, player_id, card_id) if now is not None else []
    if now is not None and eligible:
        # Walidacja parametrów na kopii (błąd = zero zmian); efekt dopiero przy zwolnieniu.
        probe = new_state.clone()
        run_reaction(probe, registry, player_id, card_id, values, window_dict)
        if new_state.held_play is not None and card_hold.is_sabotage(card_id):
            # Sabotage na czekającą kartę czeka na Instinct Training (F_xxcha, RULES.md 62.9).
            # T-0333: mark BEFORE begin_counter — validation (the probe) already passed, and
            # begin_* may settle-close the pause internally before returning.
            reaction_window.note_pause_played(new_state, player_id)
            countered = card_hold.begin_counter(
                new_state, registry, player_id, card_id, values, eligible, now=now,
                window=window_dict,
            )
            reaction_window.note_pause_played(countered, player_id)  # T-0333
            return countered, True
        # T-0333: mark before begin (probe validated; begin may settle-close the pause).
        reaction_window.note_pause_played(new_state, player_id)
        held = card_hold.begin(
            new_state, registry, player_id, card_id, values, eligible, now=now, is_action=False,
            window=window_dict, queued_pause_key=queued_pause_key,
        )
        reaction_window.note_pause_played(held, player_id)  # T-0333
        return held, rules_hooks.effect_for(effect_key(card_id)) is not None
    implemented = run_reaction(new_state, registry, player_id, card_id, values, window_dict)
    reaction_window.note_pause_played(new_state, player_id)  # T-0333
    return new_state, implemented


def run_reaction(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
    window: Mapping[str, Any],
) -> bool:
    """Wykonuje zagranie karty reakcji (mutuje ``state``): zdarzenie, efekt, odrzucenie."""
    reaction_prefs.note_change(state, player_id, "played an action card")  # RULES.md 54.13
    triggers.fire(
        state, GameEvent.ACTION_CARD_PLAYED, Moment.WHEN, subject=player_id,
        ctx={"player": player_id, "card": card_id},
    )
    effect = rules_hooks.effect_for(effect_key(card_id))
    if effect is not None:
        with_window = {**params, reaction_cards.WINDOW_KEY: dict(window)}
        effect(state, registry, player_id, with_window)
    agenda_phase.note_reaction_played(state, window)
    card_draw.discard_specific_action_cards(state, player_id, [card_id])
    return effect is not None


def _run_action(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any],
) -> bool:
    """Wykonuje efekt karty ACTION (mutuje ``state``; akcję tury zużył wołający)."""
    reaction_prefs.note_change(state, player_id, "played an action card")  # RULES.md 54.13
    triggers.fire(
        state, GameEvent.ACTION_CARD_PLAYED, Moment.WHEN, subject=player_id,
        ctx={"player": player_id, "card": card_id},
    )
    effect = rules_hooks.effect_for(effect_key(card_id))
    if effect is not None:
        effect(state, registry, player_id, params)
    card_draw.discard_specific_action_cards(state, player_id, [card_id])
    triggers.fire(
        state, GameEvent.COMPONENT_ACTION, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "component": card_id},
    )
    return effect is not None


def execute_played(state: GameState, registry: StaticDataRegistry, held: HeldPlay) -> bool:
    """Wykonuje efekt karty z ``held_play`` (wołane przez ``card_hold.resolve``; mutuje ``state``).

    Karta musi być już z powrotem w ręce zagrywającego. Dla karty ACTION akcja tury była zużyta
    przy zagraniu, więc tu nie jest zużywana ponownie.
    """
    if held.is_action:
        return _run_action(state, registry, held.player_id, held.card_id, held.params)
    return run_reaction(
        state, registry, held.player_id, held.card_id, held.params, held.window or {}
    )


def play_action_card(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    card_id: str,
    params: Mapping[str, Any] | None = None,
    *,
    actor_id: str | None = None,
    now: float | None = None,
    queued_from_yard: bool = False,
    queued_pause_key: str | None = None,
) -> tuple[GameState, bool]:
    """Aktywny gracz zagrywa kartę akcji z oknem ``ACTION`` (jego akcja w turze).

    Kolejność: walidacje (czyja tura, faza, okno, jedna akcja - przez ``component_action``;
    karta w ręce; okno karty) -> efekt na klonie -> odrzucenie karty. Błąd na dowolnym etapie
    = ``ValueError`` i ZERO zmian (praca na klonie).

    Returns:
        ``(nowy stan, implemented)``; ``implemented=False`` = karta nie ma jeszcze efektu w silniku
        (zagrana i odrzucona, skutek rozstrzyga operator).

    Raises:
        ValueError: Karta nieznana / spoza ręki / nie ma okna ACTION, nie ta tura, złe parametry.

    ``now`` (s epoch z zegara serwera) włącza okno hold-play (``core/card_hold.py``): gdy ktoś inny
    mógłby odpowiedzieć Sabotage, efekt czeka w ``state.held_play`` (wynik: stan z ``held_play``).
    Bez ``now`` karta wykonuje się natychmiast, jak dotąd.

    ``queued_from_yard`` / ``queued_pause_key`` are SERVER-SIDE kwargs used only by
    ``queued_plays`` when a queued play resolves (attempt 2/4): client-supplied ``__*``
    params are stripped below, so a client can never inject them.
    """
    if actor_id is not None and actor_id != player_id:
        raise ValueError("You cannot play a card for another player.")
    if state.held_play is not None and not card_hold.is_sabotage(card_id):
        card_hold.require_no_hold(state)  # w trakcie okna wolno tylko Sabotage
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    on_yard = (
        card_id not in player.private.action_cards
        and card_id in card_draw.salvage_yard_cards(state, player_id)
    )
    if card_id not in player.private.action_cards and not on_yard:
        raise ValueError(
            f"You do not have {messages.action_card_name(registry, card_id)} in your hand."
        )
    if promissory_play.silenced(state, player_id):
        raise ValueError("Political Secret: you cannot play action cards during this agenda.")
    banned = forbidden_reason(state, player_id)
    if banned is not None:
        raise ValueError(banned)
    over = hand_limit.over_limit_reason(state, player_id)
    if over is not None:
        raise ValueError(over)
    card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
    if not isinstance(card, ActionCardDef):
        raise ValueError("That action card is not known.")
    spec = registry.catalog.timing_spec(ComponentRef(ComponentCategory.ACTION_CARD, card_id))
    # Attempt 2/4: ``__*`` keys are core-internal (``__window`` etc. are added by the core
    # itself, later); strip any a client injected so they can never steer queue/hold logic.
    values = {k: v for k, v in dict(params or {}).items() if not str(k).startswith("__")}
    # T-0353/2: a queued Salvage Yard play borrows only now, at resolution (the typed
    # ``queued_from_yard`` kwarg; a fresh yard play queues un-borrowed and
    # ``_play_reaction_card`` borrows only its validation probe).
    if spec is None or spec.trigger is not TriggerKind.ACTION:
        if on_yard and queued_from_yard:
            state = _borrowed(state, player_id, card_id)
            return _play_reaction_card(
                state, registry, player_id, card_id, values, now, from_yard=False,
                queued_pause_key=queued_pause_key,
            )
        return _play_reaction_card(
            state, registry, player_id, card_id, values, now, from_yard=on_yard,
            queued_pause_key=queued_pause_key,
        )
    if on_yard:
        # Dok 'N Pic's Salvage Yard: the card is played as if in hand (needs no readying) and is
        # purged afterwards (``card_draw.discard_specific_action_cards``).
        state = _borrowed(state, player_id, card_id)

    new_state = component_action.play_component_action(
        state, player_id, card_id, fire_after=False
    )
    eligible = card_hold.eligible_players(new_state, player_id, card_id) if now is not None else []
    if now is not None and eligible:
        # Walidacja parametrów na kopii (błąd = zero zmian); efekt dopiero przy zwolnieniu.
        probe = new_state.clone()
        _run_action(probe, registry, player_id, card_id, values)
        # T-0333: mark before begin (probe validated; begin may settle-close the pause).
        reaction_window.note_pause_played(new_state, player_id)
        held = card_hold.begin(
            new_state, registry, player_id, card_id, values, eligible, now=now, is_action=True
        )
        reaction_window.note_pause_played(held, player_id)  # T-0333
        return held, rules_hooks.effect_for(effect_key(card_id)) is not None
    implemented = _run_action(new_state, registry, player_id, card_id, values)
    reaction_window.note_pause_played(new_state, player_id)  # T-0333
    return new_state, implemented
