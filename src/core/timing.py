"""Okna czasowe (timing windows) — mechanika kolejki graczy reagujących po kolei.

Fundament interakcji między graczami (RULES.md 29.2). Jedno pojęcie obsługuje
secondary kart strategii, przypisanie strat w walce, space cannon offense oraz
reakcje „when/after" (karty akcji, technologie). Moduł jest CZYSTY: funkcje mają
sygnaturę ``state -> state`` (operują na klonie), nie importują FastAPI/HTTP ani
warstw wyższych (fazy/walka) — to one wołają ``timing``, nie odwrotnie.

Kolejność reagowania (POTWIERDZONA z użytkownikiem, RULES.md 29.2): od gracza PO
aktywnym (inicjatorze), zgodnie z ruchem wskazówek zegara (speaker order rotowany),
inicjator domyślnie pomijany. ``build_response_queue`` wylicza tę kolejność z
``seating_order``; ``open_window`` otwiera okno z gotową kolejką.
"""

from __future__ import annotations

from src.core.game_state import GameState, TacticalStep, TimingWindow, WindowType


def build_response_queue(
    state: GameState,
    initiator_id: str | None,
    *,
    include_initiator: bool = False,
) -> list[str]:
    """Buduje kolejkę reagujących: od gracza PO inicjatorze, zgodnie z zegarem.

    Używa ``seating_order`` (kolejność przy stole). Zaczyna od gracza NASTĘPNEGO po
    ``initiator_id`` i obchodzi stół raz. Inicjator jest pomijany, chyba że
    ``include_initiator=True`` (wtedy trafia na KONIEC kolejki — reaguje ostatni).

    Gdy ``seating_order`` jest puste (gra złożona ręcznie), awaryjnie używa
    posortowanych ``player_id``. Zwraca tylko istniejących graczy.

    Args:
        state: Bieżący stan gry (źródło ``seating_order`` i ``players``).
        initiator_id: Gracz otwierający okno (aktywny). ``None`` = brak inicjatora
            do pominięcia (kolejka = pełny stół w kolejności zasiadania).
        include_initiator: Czy dołączyć inicjatora na końcu kolejki.

    Returns:
        Lista ``player_id`` w kolejności reagowania (może być pusta).
    """
    order = [pid for pid in state.seating_order if pid in state.players]
    if not order:
        order = sorted(state.players)
    if not order:
        return []

    if initiator_id is not None and initiator_id in order:
        start = order.index(initiator_id)
        # Obejście stołu zaczynające się OD inicjatora, potem rotacja o 1 w prawo
        # (gracz po inicjatorze pierwszy). Inicjator wraca na koniec rotacji.
        rotated = order[start + 1 :] + order[: start + 1]
        # ``rotated`` kończy się inicjatorem (order[start]); usuwamy go lub
        # zostawiamy na końcu zależnie od flagi.
        if include_initiator:
            return rotated
        return rotated[:-1]

    # Brak inicjatora w kolejności: cały stół (bez wyróżnionego startu).
    if initiator_id is not None and not include_initiator:
        return [pid for pid in order if pid != initiator_id]
    return list(order)


def open_window(
    state: GameState,
    window_type: WindowType,
    queue: list[str],
    *,
    context: dict[str, str | int] | None = None,
) -> GameState:
    """Otwiera okno czasowe z gotową kolejką reagujących.

    Ustawia ``state.pending_window`` na nowe ``TimingWindow`` (cursor=0). Warstwa
    wyżej (faza/walka) wylicza ``queue`` (np. ``build_response_queue``) i podaje
    ewentualny ``context`` (numer karty, pozycja systemu).

    Raises:
        ValueError: Gdy inne okno już trwa (``pending_window`` nie jest None) —
            okien nie zagnieżdżamy w tym modelu (jedno naraz).
    """
    if state.pending_window is not None:
        raise ValueError("Another timing window is already open - cannot open a new one.")
    new_state = state.clone()
    new_state.pending_window = TimingWindow(
        window_type=window_type,
        queue=list(queue),
        cursor=0,
        responded=[],
        context=dict(context) if context else {},
    )
    return new_state


# Okna limitów (RULES.md 42.1): mają pierwszeństwo przed każdym innym oknem i akcją.
LIMIT_WINDOWS = (WindowType.FLEET_POOL, WindowType.CAPACITY)


def interrupt(
    state: GameState,
    window_type: WindowType,
    queue: list[str],
    *,
    context: dict[str, str | int] | None = None,
) -> GameState:
    """Otwiera okno limitu NATYCHMIAST, zawieszając bieżące okno (RULES.md 42.1).

    Bieżące okno (np. przypisanie trafień, odwrót, decyzje graczy) czeka w
    ``suspended_window``; ``close_window`` przywraca je po zamknięciu okna limitu. Gdy okna
    nie ma — zwykłe ``open_window``. Zawieszone może być tylko jedno okno naraz.
    """
    if window_type not in LIMIT_WINDOWS:
        raise ValueError("Only fleet pool / capacity checks may interrupt another window.")
    current = state.pending_window
    if current is None:
        return open_window(state, window_type, queue, context=context)
    if current.window_type in LIMIT_WINDOWS or state.suspended_window is not None:
        return state  # okno limitu już trwa - kolejne sprawdzenie po jego zamknięciu
    held = state.clone()
    held.suspended_window = current
    held.pending_window = None
    return open_window(held, window_type, queue, context=context)


# Context marker of a STRATEGY_SECONDARY window parked behind a REACTION window by
# ``park_deferred_secondary`` (T-0509: the Imperial secondary waiting for Custodian's Favour).
# Only a window carrying it may sit suspended behind a REACTION window; the marker is stripped
# again when the window is restored, so it never reaches the open-window UI.
_DEFERRED_CONTEXT_KEY = "deferred_behind_reaction"


def _is_deferred_secondary(window: TimingWindow | None) -> bool:
    return (
        window is not None
        and window.window_type is WindowType.STRATEGY_SECONDARY
        and window.context.get(_DEFERRED_CONTEXT_KEY) == 1
    )


def _strip_deferred_marker(window: TimingWindow) -> None:
    if _DEFERRED_CONTEXT_KEY in window.context:
        window.context = {k: v for k, v in window.context.items() if k != _DEFERRED_CONTEXT_KEY}


def park_deferred_secondary(state: GameState, window: TimingWindow) -> None:
    """Parks a built ``STRATEGY_SECONDARY`` window behind the open REACTION window (MUTATES).

    The single writer of this stack shape (T-0509): the secondary built by
    ``strategic_action._finish_primary`` waits in ``suspended_window`` while the primary-step
    offers (Custodian's Favour, custodia-vigilia/8) resolve in their REACTION window, and the
    generic reaction close (``set_pending_window(state, None)``) restores it. The deferred
    marker on the parked window is what ``window_invariant_violations`` accepts - a secondary
    suspended behind a REACTION window without it (a direct write) is a violation.

    Raises:
        ValueError: Not a secondary window, a window is already suspended, or a window other
            than the REACTION window (or this secondary itself) is open.
    """
    if window.window_type is not WindowType.STRATEGY_SECONDARY:
        raise ValueError("Only a strategy card secondary window can be deferred.")
    if state.suspended_window is not None:
        raise ValueError("A window is already suspended - cannot park another one.")
    pending = state.pending_window
    if (
        pending is not None
        and pending is not window
        and pending.window_type is not WindowType.REACTION
    ):
        raise ValueError("A deferred secondary parks behind a reaction window only.")
    window.context = {**window.context, _DEFERRED_CONTEXT_KEY: 1}
    if state.pending_window is window:
        state.pending_window = None
    state.suspended_window = window


def restore_deferred_secondary(state: GameState) -> bool:
    """Restores a parked deferred secondary once its REACTION window is gone (MUTATES).

    Returns whether a deferred secondary was restored. The reaction close normally restores it
    through ``set_pending_window(state, None)``; this is the explicit counterpart of
    ``park_deferred_secondary`` for callers that opened no REACTION window after all.
    """
    if state.pending_window is not None or not _is_deferred_secondary(state.suspended_window):
        return False
    set_pending_window(state, None)
    return True


def _restore_suspended(state: GameState) -> None:
    """Brings back ``suspended_window`` (stripping the deferred marker) and resumes a deferred
    secondary (MUTATES): ``strategic_action`` opens any still-pending step-offer window before it
    and then runs the head-of-queue cannot-pay skip (RULES.md 30.1a)."""
    restored = state.suspended_window
    state.pending_window = restored
    state.suspended_window = None
    if restored is None:
        return
    deferred = _is_deferred_secondary(restored)
    _strip_deferred_marker(restored)
    if deferred:
        from src.core import strategic_action  # local: strategic_action imports timing

        strategic_action.resume_deferred_secondary(state)


def set_pending_window(state: GameState, window: TimingWindow | None) -> None:
    """The single writer of ``state.pending_window`` (audit 4: it used to be written directly in
    11 modules). Keeps the invariant "one open window, at most one suspended window, and a
    suspended window only waits behind a limit window - or as a deferred secondary (parked by
    ``park_deferred_secondary``) behind a REACTION window":

    - ``None`` closes the current window; a suspended window returns in its place (never
      orphaned), with the deferred marker stripped when a parked secondary comes back;
    - a non-limit window cannot be written while another one is suspended, except a REACTION
      window over a parked deferred secondary.
    """
    if window is None:
        _restore_suspended(state)
        return
    if state.suspended_window is not None and window.window_type not in LIMIT_WINDOWS:
        if not (
            window.window_type is WindowType.REACTION
            and _is_deferred_secondary(state.suspended_window)
        ):
            raise ValueError(
                "A window is suspended behind a limit window - resolve the limit first."
            )
    state.pending_window = window


def clear_windows(state: GameState) -> None:
    """Drops BOTH the open and the suspended window (full flow reset: skip, status phase)."""
    state.pending_window = None
    state.suspended_window = None


def window_invariant_violations(state: GameState) -> list[str]:
    """Human-readable breaches of the window invariant (empty = healthy).

    A suspended window waits behind a limit window (``interrupt``), or - as the single
    sanctioned second shape - a deferred ``STRATEGY_SECONDARY`` parked by
    ``park_deferred_secondary`` waits behind its REACTION window (T-0509).
    """
    if state.suspended_window is None:
        return []
    if state.suspended_window.window_type in LIMIT_WINDOWS:
        return ["a limit window is suspended behind another limit window"]
    current = state.pending_window
    if current is not None and current.window_type in LIMIT_WINDOWS:
        return []
    if (
        current is not None
        and current.window_type is WindowType.REACTION
        and _is_deferred_secondary(state.suspended_window)
    ):
        return []
    return [
        "suspended_window is set but pending_window is not a limit window "
        "or a reaction window over a parked deferred secondary"
    ]


def require_no_limit_window(state: GameState) -> None:
    """Blokuje akcję, dopóki trwa okno usunięcia nadwyżki (RULES.md 42.1).

    Raises:
        ValueError: Otwarte okno FLEET_POOL / CAPACITY.
    """
    window = state.pending_window
    if window is not None and window.window_type is WindowType.FLEET_POOL:
        raise ValueError("Some ships exceed the fleet pool - remove the excess first.")
    if window is not None and window.window_type is WindowType.CAPACITY:
        raise ValueError("Some units exceed capacity - remove the excess first.")


def require_no_reaction_pause(state: GameState) -> None:
    """Brama kroku, który zamknąłby kluczowe okno reakcji, w trakcie pauzy (RULES.md 54.10).

    Raises:
        ValueError: Trwa pauza ochronna (gracze mogą jeszcze zagrać kartę).
    """
    pause = state.reaction_pause
    if pause is not None:
        raise ValueError(
            f"Players may react now ({pause.label}) - wait until the reaction window "
            f"closes ({pause.seconds:g} s)."
        )


# Krok ``pending_strategy``, w którym karta strategii czeka na koniec SWOJEJ akcji taktycznej
# (Warfare TE, RULES.md 30.11, ``R_warfare`` rules-reference/1). Re-eksport: ``core/tactical``
# (``STRATEGY_TACTICAL_STEP``) - jedno źródło nazwy kroku.
STRATEGY_TACTICAL_STEP = "tactical_action"


def strategy_tactical_action_in_progress(state: GameState) -> bool:
    """Czy trwa właśnie akcja taktyczna przyznana przez primary karty strategii (Warfare TE)?

    Jedyna taka karta to Warfare (RULES.md 30.11, ``R_warfare`` rules-reference/1: „performs a
    tactical action in any system without placing a command token”); czeka w kroku
    ``tactical_action``, dopóki akcja się nie skończy (``tactical.end_tactical_action``). W trakcie
    tej akcji ``active_system`` i ``tactical_step`` należą do niej samej - to zwykła aktywacja
    właściciela karty, więc jej ruch / walka / inwazja / produkcja mają być dozwolone mimo
    ``pending_strategy``.

    Predykat otwiera WYŁĄCZNIE tę bramę. Druga aktywacja, akcja komponentu i inna akcja tury
    zostają odrzucone przez ``action_budget.require_free_action`` (gracz wykonał już akcję), a
    kolejność kroków akcji pilnuje ``require_tactical_step``.
    """
    pending = state.pending_strategy
    if pending is None or pending.step != STRATEGY_TACTICAL_STEP:
        return False
    if state.active_system is None or state.tactical_step is None:
        return False
    return state.active_player_id == pending.owner_id


def require_no_open_window(state: GameState) -> None:
    """Brama czasowa: żadna inna akcja, dopóki stół na kogoś czeka (RULES.md 29.2, 31.7, 53.5).

    Zakrywa otwarte okno reakcji (np. „when a system is activated"), kartę czekającą na
    Sabotage (``held_play``) i nierozstrzygnięte primary karty strategii (``pending_strategy``).
    Wyjątek: akcja taktyczna, którą daje samo primary (Warfare TE) -
    ``strategy_tactical_action_in_progress`` (RULES.md 30.11).

    Raises:
        ValueError: Gdy któreś z tych oczekiwań jest otwarte.
    """
    if state.pending_window is not None:
        raise ValueError("A timing window is open - resolve it before any other action.")
    if state.held_play is not None:
        raise ValueError(
            "A timing window is open - a played card is waiting for reactions; "
            "resolve it before any other action."
        )
    if state.pending_strategy is not None and not strategy_tactical_action_in_progress(state):
        raise ValueError(
            "Finish resolving the strategy card's primary ability before any other action."
        )


def require_ready_for_action(state: GameState) -> None:
    """Brama czasowa każdej zwykłej akcji gracza (RULES.md 29.2, 42.1, 54.10).

    Nadwyżka puli floty / pojemności, otwarte okno, karta czekająca na reakcje, nierozstrzygnięte
    primary karty strategii i pauza reakcji — dopóki któreś trwa, żadna zwykła akcja nie jest
    legalna. Jedna funkcja dla produkcji, ruchu i aktywacji systemu (RULES.md 43.1a).
    """
    require_no_limit_window(state)
    require_no_open_window(state)
    require_no_reaction_pause(state)


def require_tactical_step(state: GameState, step: TacticalStep, *, what: str) -> None:
    """Brama kroku akcji taktycznej: ``what`` wolno wykonać tylko w kroku ``step``.

    ``tactical_step is None`` = brak maszyny kroków (grant poza akcją, stan z God-Mode) — wtedy
    nic nie sprawdzamy. Żywa aktywacja zawsze ustawia krok, więc prawdziwa akcja jest chroniona
    (RULES.md 33.2: produkcja dopiero po inwazji; RULES.md 38: ruch tylko w kroku ruchu).

    Raises:
        ValueError: Gdy akcja taktyczna jest już w innym kroku.
    """
    current = state.tactical_step
    if current is None or current is step:
        return
    raise ValueError(
        f"{what} is only possible during the {_step_label(step)} step, not the "
        f"{_step_label(current)} step."
    )


def _step_label(step: TacticalStep) -> str:
    return step.value.replace("_", " ").lower()


def current_responder(state: GameState) -> str | None:
    """Gracz, którego teraz kolej odpowiadać (None, gdy brak okna lub zakończone)."""
    if state.pending_window is None:
        return None
    return state.pending_window.current_responder


def respond_current(state: GameState, player_id: str) -> GameState:
    """Rejestruje odpowiedź bieżącego respondenta i przesuwa kolejkę o jeden.

    NIE rozstrzyga efektu odpowiedzi (to robi warstwa wyżej PRZED/PO wywołaniu —
    np. secondary zużywa żeton, assign-hits usuwa jednostki). Tu tylko mechanika
    kolejki: potwierdzenie, że ``player_id`` to bieżący respondent, dopisanie do
    ``responded`` i inkrementacja ``cursor``.

    Gdy po przesunięciu okno się kończy (``is_complete``), NIE zamyka go sam —
    warstwa wyżej sprawdza ``is_window_complete`` i woła ``close_window`` po
    zastosowaniu efektów. To rozdziela „kto odpowiedział" od „co z tego wynika".

    Raises:
        ValueError: Gdy brak otwartego okna, okno już zakończone, albo
            ``player_id`` nie jest bieżącym respondentem (gra poza kolejnością).
    """
    if state.pending_window is None:
        raise ValueError("No open timing window.")
    window = state.pending_window
    if window.is_complete:
        raise ValueError("The timing window is already closed.")
    expected = window.queue[window.cursor]
    if player_id != expected:
        raise ValueError(
            f"It is now {expected}'s turn to respond, not {player_id} (out-of-order response)."
        )
    new_state = state.clone()
    assert new_state.pending_window is not None  # zachowane przez clone
    new_window = new_state.pending_window
    new_window.responded = [*new_window.responded, player_id]
    new_window.cursor += 1
    return new_state


def is_window_complete(state: GameState) -> bool:
    """Czy trwa okno i wszyscy z kolejki już odpowiedzieli (gotowe do zamknięcia)."""
    if state.pending_window is None:
        return False
    return state.pending_window.is_complete


def close_window(state: GameState) -> GameState:
    """Zamyka okno czasowe (czyści ``pending_window``).

    Wołane przez warstwę wyżej po zastosowaniu efektów — zwykle gdy okno jest
    zakończone (``is_window_complete``), ale dopuszczamy też zamknięcie wcześniejsze
    (np. efekt przerywający okno). Gdy brak okna — bez zmian (idempotentne).
    """
    new_state = state.clone()
    # Okno przerwane przez okno limitu wraca, gdy nadwyżka zniknęła (RULES.md 42.1); odparko-
    # wane secondary wraca bez markera odroczenia (T-0509).
    _restore_suspended(new_state)
    return new_state
