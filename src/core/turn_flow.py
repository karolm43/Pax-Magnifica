"""Przepływ tur i faz (czyste funkcje nad ``GameState``).

Implementuje szkielet maszyny faz TI4 i kolejności tur fazy akcji — Etap E1 planu
pełnej rozgrywki (``docs/archive/PLAN_PELNA_ROZGRYWKA.md``). Reguły spisane w ``docs/RULES.md`` 9
na podstawie AsyncTI4 (``EndTurnService.findNextUnpassedPlayer``). Zero reguł z pamięci.

Funkcje są czyste: przyjmują ``GameState``, zwracają NOWY ``GameState`` (przez ``clone``),
nie mutując wejścia — spójne z Event Sourcingiem (każdy wynik = nowa migawka).
"""

from __future__ import annotations

from typing import Any

from src.core import (
    action_budget,
    hand_limit,
    initiative_zero,
    objective_events,
    rules_hooks,
    timing,
    triggers,
)
from src.core.game_events import GameEvent, Moment, event_point
from src.core.game_state import (
    AgendaPhaseState,
    AgendaStep,
    BonusTurn,
    GameState,
    Phase,
    StatusPhaseState,
    StatusStep,
    TurnEndWindow,
)
from src.core.registry import StaticDataRegistry
from src.core.strategy_phase import (
    collect_pick_trade_goods,
    ensure_strategy_complete,
    next_strategy_picker,
)

# Kolejność faz rundy TI4.
_PHASE_SEQUENCE: list[Phase] = [
    Phase.STRATEGY,
    Phase.ACTION,
    Phase.STATUS,
    Phase.AGENDA,
]


def turn_order(state: GameState) -> list[str]:
    """Kolejność graczy wg inicjatywy (najniższy numer karty strategii pierwszy).

    Gracze bez karty strategii trafiają na koniec, w stabilnej kolejności po ``player_id``.
    Żeton „0” Naalu = inicjatywa 0 (``initiative_zero``, R_initiative_order).
    """

    def key(player_id: str) -> tuple[int, str]:
        initiative = initiative_zero.initiative(state, player_id)
        return (99 if initiative is None else initiative, player_id)

    return sorted(state.players, key=key)


def strict_initiative_order(state: GameState) -> list[str]:
    """Ścisła kolejność inicjatywy — permutacja WSZYSTKICH graczy (RULES.md 9).

    W odróżnieniu od miękkiego ``turn_order`` (gracz bez karty dostaje klucz 99 i trafia
    na koniec bez błędu), tutaj KAŻDY gracz MUSI mieć przypisaną co najmniej jedną kartę
    strategii. Gracze są uporządkowani rosnąco po najniższym numerze wybranej karty
    (``min(player.strategy_cards)``); remisy rozstrzygane stabilnie po ``player_id``.

    Używane przy przejściu STRATEGY→ACTION (zadanie 4.2) PO ``ensure_strategy_complete``,
    gdzie komplet jest już zagwarantowany — w normalnym flow nie rzuci. ``ValueError``
    stanowi tu twardą gwarancję reguły R9.6.

    Raises:
        ValueError: Gdy którykolwiek gracz nie ma przypisanej karty strategii.
    """
    for player_id in state.players:
        if not state.players[player_id].strategy_cards:
            raise ValueError(
                f"Player {player_id} has no strategy card assigned."
            )

    def key(player_id: str) -> tuple[int, str]:
        return (initiative_zero.initiative(state, player_id) or 0, player_id)

    return sorted(state.players, key=key)


def _bound_registry() -> StaticDataRegistry | None:
    from src.core import rules_hooks

    registry: StaticDataRegistry | None = rules_hooks.bound_registry()
    return registry


def _reaction_pause_live(state: GameState) -> bool:
    """Is the open protective pause's window still emitted by the providers?

    A pause object can outlive its window when the state jumps phases outside the
    normal settle path (God-Mode patch): ``reaction_pause.sync`` would close such a
    dead pause at the next committed step. Only a LIVE window can still be answered,
    so only a live pause blocks a phase transition (whose ``reset_turn`` clears the
    reaction traces)."""
    pause = state.reaction_pause
    if pause is None:
        return False
    from src.core import reaction_pause  # local: reaction_pause pulls the window stack

    return any(
        reaction_pause.window_key(state, window) == pause.key
        for window in reaction_pause._key_windows(state)  # noqa: SLF001 - same package
    )


def next_unpassed_player(state: GameState, current_id: str | None) -> str | None:
    """Następny gracz w kolejności, który nie spasował (ani nie jest wyeliminowany).

    Rotuje listę za bieżącego gracza i zwraca pierwszego aktywnego. Gdy wszyscy
    spasowali — zwraca None (koniec fazy akcji).
    """
    order = turn_order(state)
    if not order:
        return None
    # Ustaw punkt startowy tuż za bieżącym graczem.
    if current_id in order:
        idx = order.index(current_id)
        rotated = order[idx + 1 :] + order[: idx + 1]
    else:
        rotated = order
    for pid in rotated:
        if not state.players[pid].passed:
            return pid
    return None


def all_passed(state: GameState) -> bool:
    """Czy wszyscy gracze spasowali / skończyli swoją część bieżącej fazy.

    Flaga ``passed`` jest resetowana przy każdym wejściu w fazę (``next_phase``), więc
    znaczy „skończył swoją część TEJ fazy": pas w akcji, krok w statusie, reakcja/głos
    w agendzie. ``all_passed`` liczy komplet dla bieżącej fazy.
    """
    if not state.players:
        return False
    return all(player.passed for player in state.players.values())


def open_decisions_reason(state: GameState) -> str | None:
    """Powód, dla którego faza nie może się teraz skończyć: trwa okno albo czekają decyzje.

    Oferty („you may…”, decyzje obowiązkowe) i okna czasowe należą do chwili, w której powstały
    (np. „at the end of your turn” ostatniej tury). Przejście fazy nad nimi przesuwałoby je do
    innej fazy albo gubiło z oczu graczy (RULES.md 54.8).
    """
    if state.pending_window is not None:
        return "Players are still responding in an open timing window - wait for their decisions."
    if state.pending_offers:
        return "Players still have decisions to make (abilities on offer) - resolve them first."
    if state.pending_strategy is not None:
        # RULES.md 30.5 (user decision 2026-12-18): no phase or round may begin while a
        # strategy card's primary is still unresolved (same block as a held play, 53.6).
        return (
            "A strategy card's primary is still unresolved - "
            "resolve the strategy card's primary first."
        )
    if held_turn_end_window(state) is not None:
        # T-0863 (R31.10): the held end-of-turn window belongs to this turn; the phase may not
        # move on over it (the hand-over that closes it starts the next turn of THIS phase).
        return "The end-of-turn window is still open - resolve it first."
    if state.exploration is not None:
        # T-0929: a person draws and closes by hand, so an exploration (e.g. of an agenda's top
        # voter, not the active player) stays open between their clicks; the table waits.
        return "An exploration is still open - the exploring player must finish it first."
    return hand_limit.over_limit_reason(state)


def require_no_open_decisions(state: GameState) -> None:
    """Brama przejścia fazy/rundy: ``ValueError``, gdy trwa okno albo czekają decyzje graczy."""
    reason = open_decisions_reason(state)
    if reason is not None:
        raise ValueError(reason)


def agenda_decisions_reason(state: GameState) -> str | None:
    """The agenda still waits for its own decisions: open decisions/windows/hand limit
    (``open_decisions_reason``) plus a standalone production window opened by an agenda effect
    (PAX Discretionary Spending / Pax Magnifica, R51 §51.11). The ONE predicate shared by
    ``continue_agenda``, the rider settlement/choice gate and the bot's legal-move generator."""
    reason = open_decisions_reason(state)
    if reason is not None:
        return reason
    if state.production_grant is not None and state.production_grant.standalone:
        return "Finish the production window first."
    return None


def can_advance_phase(state: GameState) -> bool:
    """Czy MÓWCA może już ogłosić przejście fazy (przycisk „Next phase" widoczny).

    DECYZJA PROJEKTOWA (2026-11): w fazach, gdzie każdy gracz robi swoją część po kolei
    (AKCJA — pasy; STATUS — kroki), ``Next phase`` pojawia się dopiero, gdy WSZYSCY
    skończyli (``all_passed``). W STRATEGII bramą jest kompletny wybór kart
    (``ensure_strategy_complete``). W AGENDZIE przejście (koniec agendy → nowa runda)
    jest zawsze dostępne dla mówcy — kolejne głosowania są modelowane oknami, nie tą
    bramą. To projekcja do UI; twarda walidacja i tak siedzi w ``next_phase``.
    Żadna faza nie kończy się, gdy trwa okno czasowe albo gracze mają decyzje (oferty).
    """
    if open_decisions_reason(state) is not None:
        return False
    if state.phase is Phase.STRATEGY:
        try:
            ensure_strategy_complete(state)
        except ValueError:
            return False
        return True
    if state.phase is Phase.STATUS and state.status is not None:
        # Zainicjowana faza statusu (RULES.md 41): mówca ogłasza krok 8 dopiero, gdy
        # kroki 1–7 są wykonane (i gra nie zakończyła się w kroku 2).
        return state.status.step is StatusStep.COMPLETE and state.winner_id is None
    if state.phase is Phase.AGENDA and state.agenda is not None:
        # Zainicjowana faza agendy (RULES.md 51): koniec dopiero po obu agendach i kroku 3.
        return state.agenda.step is AgendaStep.COMPLETE and state.winner_id is None
    if state.phase is Phase.ACTION and state.bonus_turn is not None:
        return False  # Puppets on a String: a passed player is still performing an action
    if state.phase is Phase.ACTION and state.agenda is not None:
        return False  # Executive Order: an agenda is being voted on (RULES.md 62.25)
    if state.phase in (Phase.ACTION, Phase.STATUS):
        return all_passed(state)
    # AGENDA bez stanu (God-Mode) i stany spoza głównej czwórki: mówca decyduje bez bramy.
    return True


def held_turn_end_window(state: GameState) -> TurnEndWindow | None:
    """The HELD end-of-turn window (T-0863, R31.10), or ``None``.

    ``TURN/END`` has fired, the ending player is still active, and the hand-over has not run:
    the turn ends only when the whole window closes (decision 7).
    """
    window = state.turn_end_window
    if window is None or not window.held or window.ended_player is None:
        return None
    return window


def turn_is_over(state: GameState) -> bool:
    """Is the action phase out of turns: everyone passed and the last turn was handed over?

    ``end_turn`` hands the turn to the speaker when nobody is left unpassed (RULES.md 31.4);
    ``TurnEndWindow.next_player`` is then ``None``. A second "end turn" has nothing to end - the
    speaker announces the phase transition instead. Without this, the action is legal but does
    nothing, and a bot picks it until the table appears stuck (arena seed 1, random bot).
    """
    return (
        state.phase is Phase.ACTION
        and all_passed(state)
        and state.turn_end_window is not None
        and state.turn_end_window.next_player is None
        and held_turn_end_window(state) is None  # T-0863: held = the turn has NOT ended yet
    )


# Alias czytelnościowy: kolejność inicjatywy = kolejność tur fazy akcji ORAZ kroków
# fazy statusu (RULES.md 31.3). Ta sama funkcja, inna nazwa w kontekście statusu.
initiative_order = turn_order


def _require_action_turn(state: GameState, player_id: str | None) -> None:
    """Twarda walidacja: jesteśmy w fazie akcji i to tura ``player_id`` (RULES.md 31.2).

    ``player_id=None`` pomija kontrolę tożsamości (zgodność wsteczna / wywołania
    wewnętrzne) — ale faza nadal musi być ACTION. God-Mode nie przechodzi tędy.

    Raises:
        ValueError: Gdy faza != ACTION, brak aktywnego gracza, lub ``player_id`` nie
            jest aktywnym graczem.
    """
    if state.phase is not Phase.ACTION:
        raise ValueError("A turn can only be ended/passed during the action phase.")
    if state.held_play is not None:  # okno hold-play (core/card_hold.py, RULES.md 53.6)
        raise ValueError("A played card is waiting for a possible Sabotage - wait for it.")
    if state.active_player_id is None:
        raise ValueError("No active player in the action phase.")
    if state.agenda is not None and state.agenda.executive is not None:
        raise ValueError("Finish the Executive Order agenda first (RULES.md 62.25).")
    triggers.require_tolls_paid(state)
    if player_id is not None and player_id != state.active_player_id:
        raise ValueError(
            f"It is not {player_id}'s turn (active: {state.active_player_id})."
        )
    over = hand_limit.over_limit_reason(state, state.active_player_id)
    if over is not None:  # R_action_cards: nadwyżkę odrzuca się natychmiast
        raise ValueError(over)


def end_turn(
    state: GameState,
    player_id: str | None = None,
    *,
    registry: StaticDataRegistry | None = None,
    forced: bool = False,
) -> GameState:
    """Kończy turę aktywnego gracza i przekazuje ją następnemu niespasowanemu.

    T-0863 (R31.10): this is now the OPEN step of the end-of-turn window - ``TURN/END`` fires
    while the turn stays with the player, and the hand-over (the tail below, split into
    ``_open_turn_end_window`` / ``_hand_over_turn``) runs when the whole window closes (or in
    this same commit when there is nothing to resolve). A second click in the held state is
    the expedition decline and hands over directly.

    ``forced=True`` (Coup d'Etat, RULES.md 53.7): tura kończy się BEZ wymogu wykonania akcji.

    JEDYNE miejsce oddające turę w fazie akcji (RULES.md 31.2). Działa tak samo po
    zwykłej akcji, jak i po pasie: spasowany gracz (``passed=True``) również kończy
    turę tym klikiem — a że jest już spasowany, ``next_unpassed_player`` go pominie
    w kolejnych okrążeniach.

    Twardo waliduje fazę akcji i (gdy podano) tożsamość aktywnego gracza — RULES.md 31.2.
    Gdy nikt nie został (wszyscy spasowali) — faza AKCJI pozostaje aktywna, a aktywny
    gracz wskazuje MÓWCĘ (RULES.md 31.4): to on ogłosi przejście fazy przez
    ``/phase/next`` (przycisk „Next phase" pojawia się dopiero, gdy ``all_passed``).
    NIE przechodzimy automatycznie do statusu — między ostatnim pasem a przejściem są
    okna czasowe końca tury/fazy ("end of turn"/"end of action phase").
    ``active_player_id`` NIGDY nie staje się tu ``None`` (zasada "zawsze czyjaś tura").

    SĘDZIA okna czasowego (RULES.md 29, R_strategic_action): dopóki trwa OTWARTE OKNO
    (``pending_window`` ≠ None), aktywny gracz NIE może zakończyć tury. Odpowiada to
    regule TI4: po zagraniu karty strategii KAŻDY inny gracz (od lewej aktywnego,
    zegarowo) ma OKAZJĘ na secondary, i DOPIERO gdy wszyscy zdecydowali (okno się
    domknie i zamknie), aktywny gracz kontynuuje/kończy turę. Blokada dotyczy każdego
    typu okna (secondary, przypisanie strat, space cannon, reakcja) — turę można oddać
    tylko „między" oknami, nie w ich trakcie.

    SĘDZIA akcji (RULES.md 31.7, R_action_phase „perform a single action"): aktywny
    gracz musi w tej turze WYKONAĆ akcję (``took_action_this_turn``) albo SPASOWAĆ
    (``passed``), zanim odda turę. Nie wolno oddać tury „bez niczego". Po przekazaniu
    tury flaga akcji NASTĘPNEGO gracza jest resetowana (to jego świeża tura).
    Wyjątek: dodatkowa akcja (``bonus_turn`` tego gracza - Puppets on a String, Jupiter
    Brain) przychodzi PO jego turze, więc sąd jej nie dotyczy i można ją zamknąć bez
    akcji (``_finish_bonus_turn``).

    SĘDZIA akcji taktycznej (RULES.md 31.9, R_tactical_action): koniec tury kończy też
    TRWAJĄCĄ akcję taktyczną — z tą samą walidacją co „End action" (``tactical.end_action``):
    trwająca walka, niedokończona inwazja, otwarte okno Space Cannon i obowiązkowa walka
    kosmiczna blokują (``ValueError``). Gdy zamknięcie akcji wykryje nadwyżkę pojemności /
    puli floty (albo otworzy reakcje „po akcji taktycznej"), zwracany jest stan z OTWARTYM
    oknem, a tura ZOSTAJE przy graczu — najpierw rozstrzyga okno, potem kończy turę ponownie.
    ``registry`` włącza sprawdzenie pojemności (RULES.md 39.6); bez niego tylko pula floty.

    Raises:
        ValueError: Gdy nie wolno zakończyć tury (patrz ``_require_action_turn``),
            gdy wszyscy spasowali i tura została już oddana ``turn_is_over`` (mówca ogłasza
            przejście fazy), gdy trwa otwarte okno czasowe (najpierw je rozstrzygnij), gdy akcji
            taktycznej nie da się zamknąć (walka / inwazja w toku), lub gdy aktywny gracz nie
            wykonał w tej turze żadnej akcji ani nie spasował.
    """
    # Pauza ochronna (RULES.md 54.10, T-0399 attempt 3): koniec tury zeruje ślady okien
    # reakcji (``reset_turn`` dla następnego gracza), więc podczas otwartej pauzy turę
    # wolno oddać dopiero po niej — jak ``pass_turn`` powyżej. Inaczej np. pauza po
    # badaniu technologii (Research Agreement) padałaby, zanim posiadacz notki zdąży
    # odpowiedzieć, a jego zakolejkowana gra wracałaby do ręki.
    timing.require_no_reaction_pause(state)
    _require_action_turn(state, player_id)
    if turn_is_over(state):
        raise ValueError(
            "All players have passed - the speaker announces the phase transition instead."
        )
    if state.pending_strategy is not None:
        raise ValueError(
            "Cannot end the turn - finish resolving the strategy card's primary ability."
        )
    if state.exploration is not None:
        raise ValueError("Cannot end the turn - finish the exploration first.")
    if state.invasion is not None and state.tactical_step is None:
        # Inwazja komponentu poza akcją taktyczną (Quantum Dissemination, RULES.md 62.10).
        raise ValueError("Cannot end the turn - finish the invasion first.")
    if state.pending_window is not None:
        raise ValueError(
            "Cannot end the turn while a timing window is open - every player must "
            "decide on the secondary first."
        )
    if state.tactical_step is not None:
        # Import lokalny: ``tactical`` → ``triggers`` → ``turn_flow`` (cykl na poziomie modułu).
        from src.core import tactical

        closed = tactical.end_action(state, registry)
        if closed.pending_window is not None or len(closed.pending_offers) > len(
            state.pending_offers
        ):
            # Nadwyżka (capacity / fleet pool), reakcje albo decyzje „na koniec akcji
            # taktycznej" (np. agent T'ro): najpierw one; tura nie została oddana.
            return closed
        state = closed
    current = state.active_player_id
    assert current is not None  # zagwarantowane przez _require_action_turn
    if held_turn_end_window(state) is not None and state.bonus_turn is None:
        # T-0863 (R31.10): ``TURN/END`` already fired - this click is the expedition decline /
        # finish. With offers or a window still open it cannot hand over (decision 7: the turn
        # ends when the WHOLE window closes, by itself); the same guard as the automatic
        # hand-over (production / Thunder's Edge placement still owed). This click only
        # declines the expedition CHOICE itself.
        blocker = _handover_blocker(state)
        if blocker is not None:
            raise ValueError(blocker)
        new_state = state.clone()
        return _hand_over_turn(new_state, current, registry)
    current_player = state.players.get(current)
    # A Jupiter Brain bonus action is entered AFTER the player's real turn was already played or
    # passed (``begin_bonus_action`` follows a ``turn_end_window``), so the "one action or pass"
    # judge of a normal turn does not apply to it: it is "may perform an action" (assets
    # planets/thundersedge.json, Jupiter Brain) - with nothing left to do the player must still be
    # able to close it (``_finish_bonus_turn``). Puppets on a String keeps the judge: there the
    # pass IS the bonus action (user decision 2026-12-01, ``pass_turn`` above), so its
    # ``not_a_turn`` bonus stays subject to it (C_action_cards/puppets-on-a-string/2-7).
    active_bonus = state.bonus_turn
    in_bonus = (
        active_bonus is not None
        and active_bonus.player == current
        and not active_bonus.not_a_turn
    )
    if (
        not forced
        and not in_bonus
        and not (state.turn_ended_early and state.active_player_id == current)
        and current_player is not None
        and not current_player.took_action_this_turn
        and not action_budget.blocked_by_pass(state, current)
    ):
        # ``turn_ended_early``: an effect already ended this turn (Nullification Field, Public
        # Execution, a component invasion - ``action_budget.mark_turn_ended``); the player only
        # closes it, so the "one action or pass" judge does not apply (fuzz combat seed 1720).
        raise ValueError(
            "You must take an action (strategic, tactical, or component) or pass "
            "before ending your turn."
        )
    new_state = state.clone()
    bonus = new_state.bonus_turn
    if bonus is not None and bonus.player == current:
        return _finish_bonus_turn(new_state, current, registry)
    # T-0863 (R31.10): fire ``TURN/END`` into the HELD window (the turn stays with ``current``);
    # the hand-over runs when the whole window closes - or right here when nothing is left to
    # resolve (the classic manual path, no options). A forced end with only an affordable
    # expedition holds too, so the player gets that choice (decision 3).
    return _open_turn_end_window(new_state, current, registry, forced=forced)


def _turn_end_offers_pending(state: GameState) -> bool:
    """Any ``TURN/END`` offer or the REACTION window of the fired ``TURN/END`` still open."""
    if any(
        offer.event == GameEvent.TURN.value and offer.moment == Moment.END.value
        for offer in state.pending_offers
    ):
        return True
    window = state.pending_window
    return (
        window is not None
        and window.context.get("event") == GameEvent.TURN.value
        and window.context.get("moment") == Moment.END.value
    )


def _handover_blocker(state: GameState) -> str | None:
    """Why the held end-of-turn window may NOT hand over yet (``None`` = it may).

    The ONE guard shared by ``complete_turn_handover`` (which waits) and the manual End Turn
    click in the held state (which refuses). It covers an open window/offer, an open production
    decision (Sling Relay) and a pending Thunder's Edge placement. Declining the expedition
    itself is NOT here: the manual click IS that decline, and the automatic hand-over waits for
    the expedition decision separately (``_expedition_decision_open``).
    """
    if state.pending_window is not None or state.pending_offers:
        return (
            "Cannot end the turn while the end-of-turn window is open - "
            "resolve its offers first."
        )
    if state.production_grant is not None:
        return (
            "Cannot end the turn while a production decision is open - finish production first."
        )
    if state.expeditions.pending_placement is not None:
        return (
            "Cannot end the turn while Thunder's Edge is waiting to be placed - "
            "place it first."
        )
    return None


def _expedition_decision_open(
    state: GameState,
    player_id: str | None,
    registry: StaticDataRegistry | None = None,
) -> bool:
    """Is an affordable expedition still owed a decision by ``player_id`` (T-0863, decision 1)?

    True while the player may still perform this turn's affordable expedition (gate in
    ``expeditions.expedition_block_reason``, with the held ``TURN/END`` window allowed). The
    hand-over waits for it: declining the expedition is the manual End Turn click in the held
    state (or a bot's ``TurnEnd``). A pending Thunder's Edge placement is part of
    ``_handover_blocker`` (it blocks the manual click too - it is not the expedition choice).
    """
    if player_id is None or player_id not in state.players:
        return False
    if state.phase is not Phase.ACTION or state.active_player_id != player_id:
        return False
    if state.expeditions.performed_by == player_id:
        return False
    from src.core import expeditions  # lokalnie: expeditions -> breakthrough -> triggers

    # Only an AFFORDABLE expedition is a real decision (T-0863): a player who cannot pay for
    # any free slice has nothing to decline - the hand-over must not wait for them.
    return expeditions.expedition_block_reason(state, player_id) == "" and (
        expeditions.expedition_affordable(state, registry, player_id)
    )


def _hand_over_turn(
    state: GameState,
    current: str,
    registry: StaticDataRegistry | None = None,
    *,
    order_before: list[str] | None = None,
    gone: list[str] | None = None,
) -> GameState:
    """Hand the turn from ``current`` to the next unpassed player (MUTATES the caller's clone).

    The tail of the old ``end_turn`` (T-0863 split): elimination re-check, next player becomes
    active (the speaker when nobody is left), expedition limit and action traces reset,
    ``TURN/START`` fires, and the usual post-turn pause is written (``held=False``).
    """
    reg = registry if registry is not None else _bound_registry()
    order_before = order_before if order_before is not None else turn_order(state)
    if gone is None:
        from src.core import elimination  # lokalnie: elimination importuje moduły z triggerami

        gone = elimination.check_all(state, reg)
    if current in gone:
        idx = order_before.index(current) if current in order_before else -1
        after = order_before[idx + 1 :] + order_before[: idx + 1] if idx >= 0 else order_before
        nxt = next(
            (p for p in after if p in state.players and not state.players[p].passed),
            None,
        )
    else:
        # A Crisis skip during the held window only advanced the PROVISIONAL next player
        # (``skip_next_turn``): honour it when it is still a live unpassed player.
        held = state.turn_end_window
        preferred = (
            held.next_player
            if held is not None and held.held and held.ended_player == current
            else None
        )
        if (
            preferred is not None
            and preferred in state.players
            and not state.players[preferred].passed
        ):
            # ``preferred == current`` is a legitimate result: Crisis skips the next player
            # and wraps to the ending player (2-player game, or the others already passed).
            nxt = preferred
        else:
            nxt = next_unpassed_player(state, state.active_player_id)
    if nxt is None:
        # Wszyscy spasowali: faza akcji "wyczerpana", ale wciąż ACTION. Aktywny =
        # mówca (ogłosi tranzycję); fallback na dotychczasowego, gdy mówca nieznany.
        state.active_player_id = state.speaker_id or state.active_player_id
    else:
        state.active_player_id = nxt
    # Nowa tura: limit „jedna ekspedycja na turę" (RULES.md 50) zaczyna się od nowa.
    state.expeditions.performed_by = None
    state.turn_active_system = None  # a new turn has activated nothing yet
    # Nowa tura dla następnego aktywnego gracza — zeruj jego znacznik „akcja w turze".
    nxt_id = state.active_player_id
    if nxt_id is not None and nxt_id in state.players:
        action_budget.reset_turn(state, nxt_id)
        state.players[nxt_id].transacted_with = []
        if nxt is not None:
            triggers.fire(
                state, GameEvent.TURN, Moment.START, subject=nxt_id,
                ctx={"player": nxt_id},
            )
    # Stabilna pauza „tura się skończyła, następny jeszcze nic nie zrobił” - na niej opierają się
    # okna kart reakcji „at the end of a turn” / „at the start of another player's turn”.
    state.turn_end_window = TurnEndWindow(
        ended_player=current,
        ended_passed=state.players[current].passed if current in state.players else False,
        next_player=nxt,
    )
    return state


def _open_turn_end_window(
    state: GameState,
    current: str,
    registry: StaticDataRegistry | None = None,
    *,
    forced: bool = False,
) -> GameState:
    """Fire ``TURN/END`` and hold the turn in the end-of-turn window (MUTATES the clone).

    Mandatory hooks run now; optional ones become offers in the REACTION window while
    ``active_player_id`` stays ``current``. When nothing is left to resolve (no offers, no
    expedition decision) the hand-over runs in the same commit - the manual path of old.
    A FORCED end holds for an affordable expedition too even without offers (decision 3), so
    the player can still take it or decline it with End Turn.
    """
    # The held window means "no further action this turn" (T-0863): mark the turn ended so
    # ``actions_left`` is 0 for every gate (a forced end with no action taken included); a
    # bonus action entered from the window clears it via ``reset_turn``.
    state.turn_ended_early = True
    # ``position`` = the system activated during this turn ("the active system" at its end - Field
    # Marshal Mercer, RULES.md 62.21); empty when the turn activated nothing.
    triggers.fire(
        state, GameEvent.TURN, Moment.END, subject=current,
        ctx={"player": current, "position": state.turn_active_system or ""},
    )
    # Eliminacja (R_elimination): sprawdzana na końcu każdej tury - po walkach, inwazjach i
    # efektach tej tury. Kolejność po wyeliminowanym aktywnym liczona sprzed eliminacji.
    order_before = turn_order(state)
    from src.core import elimination  # lokalnie: elimination importuje moduły z triggerami

    gone = elimination.check_all(
        state, registry if registry is not None else _bound_registry()
    )
    if current in gone:
        # The ending player left the game: nobody can hold their window - hand over now (the
        # remaining offers, if any, outlive the turn exactly as before T-0863).
        return _hand_over_turn(state, current, registry, order_before=order_before, gone=gone)
    nxt = next_unpassed_player(state, state.active_player_id)
    state.turn_end_window = TurnEndWindow(
        ended_player=current,
        ended_passed=state.players[current].passed if current in state.players else False,
        next_player=nxt,
        held=True,
    )
    # An expedition alone does NOT OPEN the window (T-0863 revised by the test evidence): it
    # is an option INSIDE a window opened by end-of-turn abilities (decision 1), and before
    # any window the End Turn click itself is its decline. A FORCED end has no such click, so
    # an affordable expedition keeps the turn held until the expedition or End Turn (decision 3).
    if not _turn_end_offers_pending(state) and not (
        forced and _expedition_decision_open(state, current, registry)
    ):
        return _hand_over_turn(state, current, registry, gone=gone)
    return state


def complete_turn_handover(
    state: GameState, registry: StaticDataRegistry | None = None
) -> bool:
    """Hand over when the held end-of-turn window has fully closed (MUTATES; T-0863).

    Called by ``triggers`` when a REACTION window closes, by ``expeditions`` after an
    expedition inside the window, and by the post-step settle. Runs only with no window, no
    pending offers, no bonus action in flight, no production grant / pending placement and no
    expedition decision still open (decisions 1 and 7); returns whether it handed over.
    """
    window = held_turn_end_window(state)
    if window is None or state.bonus_turn is not None:
        return False
    if _handover_blocker(state) is not None:
        return False
    if _expedition_decision_open(state, window.ended_player, registry):
        return False
    _hand_over_turn(state, window.ended_player, registry)  # type: ignore[arg-type]
    return True


def _turn_end_option_exists(state: GameState, current: str) -> bool:
    """Would firing ``TURN/END`` now leave the player (or anyone) a real option? (T-0863 probe)

    Mirrors ``triggers.fire``'s offer creation WITHOUT firing: a ``where``/condition-holding
    optional hook (not muted; a cooperative pull that opens no offer is not an option) or a
    ``decide`` hook whose form needs the player. Mandatory hooks run by themselves and are not
    options (the manual End Turn runs them). An affordable expedition alone does not open the
    window - it joins a window the abilities opened (decision 1) or keeps a forced end held.
    """
    ctx: dict[str, Any] = {
        "player": current,
        "position": state.turn_active_system or "",
        "event": GameEvent.TURN.value,
        "moment": Moment.END.value,
        "subject": current,
    }
    point = event_point(GameEvent.TURN, Moment.END)
    for pid in state.players:
        for hook in rules_hooks.hooks_at(point, state, pid):
            if hook.kind is not rules_hooks.HookKind.TRIGGER:
                continue
            # The ONE dry-run predicates of ``triggers.fire`` (attempt 2): optional hooks via
            # ``would_offer`` (applicability + muting + cooperative pull outcome), mandatory
            # ``decide`` hooks via ``decide_needs_player``.
            if hook.decide:
                if triggers._hook_applies(state, pid, hook, ctx) and (
                    triggers.decide_needs_player(state, pid, hook, ctx)
                ):
                    return True
                continue
            if triggers.would_offer(state, pid, hook, GameEvent.TURN, Moment.END, ctx):
                return True
    return False


def maybe_open_turn_end_window(
    state: GameState, registry: StaticDataRegistry | None = None
) -> GameState:
    """AUTO-OPEN the held end-of-turn window after the last action / a pass (T-0863, R31.10).

    The ONE post-step settle (``core/step_settle``) calls this after every committed step:
    the window opens by itself only when the active player's actions are exhausted (both
    Fleet Logistics actions done - ``actions_left`` is the one budget), nothing else is
    resolving, and an end-of-turn option exists. Otherwise the state is returned unchanged
    and the manual End Turn click remains. New state (clone) like the other flow functions.
    """
    if state.phase is not Phase.ACTION or state.winner_id is not None:
        return state
    if turn_is_over(state):
        # The last turn already handed over (post-turn pause, ``next_player`` None): reopening
        # would re-fire the just-declined offers forever and block the phase advance
        # (greedy smoke seed 7 loop: decline -> hand over -> reopen -> decline ...).
        return state
    current = state.active_player_id
    if current is None or current not in state.players:
        return state
    if held_turn_end_window(state) is not None or state.bonus_turn is not None:
        return state
    if action_budget.actions_left(state, current) > 0:
        return state
    if (
        state.tactical_step is not None
        or state.active_system is not None
        or state.pending_strategy is not None
        or state.pending_window is not None
        or state.pending_offers
        or state.exploration is not None
        or state.invasion is not None
        or state.active_combat is not None
        or state.held_play is not None
        or state.reaction_pause is not None
        or state.fracture.pending
        or state.production_grant is not None
        or state.expeditions.pending_placement is not None
        or triggers.unpaid_toll(state) is not None
        or hand_limit.over_limit_reason(state, current) is not None
        or (state.agenda is not None and state.agenda.executive is not None)
    ):
        return state
    if not _turn_end_option_exists(state, current):
        return state
    return _open_turn_end_window(state.clone(), current, registry)


def begin_bonus_action(state: GameState, player_id: str) -> None:
    """Zaczyna dodatkową akcję gracza tuż po końcu tury (Puppets on a String, Jupiter Brain).

    MUTUJE ``state`` (klon). Gracz zostaje aktywny, wykonuje JEDNĄ akcję, a ``end_turn`` oddaje
    turę temu, kto miał ją zacząć (pauza ``turn_end_window`` wraca sprzed bonusu). ``passed`` is
    NOT changed: a passed player stays passed during the action and does not pass again at its
    end (C_action_cards/puppets-on-a-string/7); ``action_budget.blocked_by_pass`` lets them act.

    Raises:
        ValueError: Brak pauzy po końcu tury albo trwa już dodatkowa akcja.
    """
    window = state.turn_end_window
    if window is None or state.bonus_turn is not None:
        raise ValueError("You can only perform the extra action right after a turn.")
    player = state.players[player_id]
    state.bonus_turn = BonusTurn(
        player=player_id,
        resume_player=window.next_player,
        resume_window=window.model_copy(),
    )
    action_budget.reset_turn(state, player_id)  # zeruje też ślad pauzy (zapisany w bonus_turn)
    player.transacted_with = []
    state.active_player_id = player_id


def _finish_bonus_turn(
    state: GameState, player_id: str, registry: StaticDataRegistry | None = None
) -> GameState:
    """Kończy dodatkową akcję spasowanego gracza (Puppets on a String) i wraca do kolejki.

    To NIE jest tura: nie ma zdarzeń końca tury (efekty z czasem trwania ``TURN`` zostają), gracz
    nadal jest spasowany (nie pasuje ponownie - puppets-on-a-string/7), a tura wraca do gracza,
    który miał ją zacząć, z oknem pauzy sprzed bonusu (jego tura jeszcze się nie zaczęła).

    T-0863: a bonus taken from the HELD end-of-turn window (Jupiter Brain) resumes that window
    instead - the ending player stays active and the hand-over waits for the whole window to
    close (it may already be closed: then ``complete_turn_handover`` runs right here).
    """
    bonus = state.bonus_turn
    assert bonus is not None
    state.bonus_turn = None
    resume_window = bonus.resume_window
    if resume_window is not None and resume_window.held:
        state.turn_end_window = resume_window
        state.active_player_id = resume_window.ended_player or player_id
        # ``begin_bonus_action`` -> ``reset_turn`` cleared the ended flag: the resumed held
        # window means "no further action this turn" again (expedition gate, Fleet budget).
        action_budget.mark_turn_ended(state)
        complete_turn_handover(state, registry)
        return state
    resume = bonus.resume_player
    if resume is None or resume not in state.players or state.players[resume].passed:
        resume = next_unpassed_player(state, player_id)
    state.active_player_id = resume or state.speaker_id or player_id
    state.turn_end_window = resume_window
    return state


def skip_next_turn(state: GameState) -> None:
    """Pomija turę gracza, który ma ją właśnie zacząć (Crisis); MUTUJE ``state`` (klon).

    Działa w pauzie po końcu tury (``turn_end_window``): pomijany gracz nie wykonuje akcji, a tura
    przechodzi na kolejnego niespasowanego. Pauza zostaje otwarta dla nowego „następnego”.

    ⚠ ZAŁOŻENIE: zdarzenie „początek tury” pomijanego gracza zdążyło się już wykonać w
    ``end_turn`` (silnik nie ma pauzy przed nim), a pominięta tura nie emituje „końca tury”.

    Raises:
        ValueError: Brak pauzy po końcu tury, albo brak następnego niespasowanego gracza.
    """
    window = state.turn_end_window
    if window is None or window.next_player is None:
        raise ValueError("There is no next player's turn to skip right now.")
    if window.held:
        # T-0863: the next player has not started yet (the held window is still resolving) -
        # skipping only advances the PROVISIONAL next player; ``TURN/START`` fires for the
        # final one at the hand-over.
        skipped_held = window.next_player
        nxt_held = next_unpassed_player(state, skipped_held)
        if nxt_held is None or nxt_held == skipped_held:
            raise ValueError(
                "There is no other player who could take the turn after the skipped one."
            )
        window.next_player = nxt_held
        return
    skipped = window.next_player
    nxt = next_unpassed_player(state, skipped)
    if nxt is None or nxt == skipped:
        raise ValueError("There is no other player who could take the turn after the skipped one.")
    state.active_player_id = nxt
    action_budget.reset_turn(state, nxt)
    state.players[nxt].transacted_with = []
    state.turn_active_system = None
    triggers.fire(state, GameEvent.TURN, Moment.START, subject=nxt, ctx={"player": nxt})
    state.turn_end_window = TurnEndWindow(
        ended_player=window.ended_player, ended_passed=window.ended_passed, next_player=nxt
    )


def pass_turn(state: GameState, player_id: str | None = None) -> GameState:
    """Aktywny gracz pasuje — oznacza go jako spasowanego, ale NIE oddaje tury.

    DECYZJA PROJEKTOWA (2026-11): pas jest „jak akcja", nie zakończeniem tury. Gracz
    najpierw PASUJE (``passed=True``), a dopiero potem kończy swoją turę przez
    ``end_turn`` (tak jak po każdej innej akcji). Dzięki temu każda tura w fazie akcji
    kończy się jednym, spójnym klikiem ``End turn`` — niezależnie od tego, czy był to
    zwykły ruch, czy pas. ``active_player_id`` pozostaje bez zmian (to nadal jego tura
    aż do ``end_turn``).

    Twardo waliduje fazę akcji i tożsamość (RULES.md 31.2). Dodatkowo:
    - gracz NIE MOŻE spasować, dopóki nie wykona akcji strategicznej swojej karty
      (zagranie karty = wpis w ``exhausted_strategy_cards``) — reguła R_action_phase;
    - gracz NIE MOŻE spasować, jeśli W TEJ TURZE wykonał już AKCJĘ
      (``took_action_this_turn``) — pas jest ALTERNATYWĄ dla akcji w danej turze
      („perform a single action … or pass"), nie dodatkiem po akcji. Gdy zagrałeś
      kartę/aktywowałeś system w tej turze, jedyne wyjście to ``end_turn``
      (RULES.md 31.7). Powtórny pas niespasowanego-jeszcze gracza jest idempotentny.

    Raises:
        ValueError: Gdy nie wolno spasować (zła faza/tura, brak akcji strategicznej,
            albo gracz już wykonał akcję w tej turze).
    """
    timing.require_no_limit_window(state)  # nadwyżka puli floty najpierw (RULES.md 42.1)
    # Pauza ochronna (RULES.md 54.10, T-0398 attempt 2): pas czyści pauzę końca tury, więc
    # podczas otwartej pauzy (zwłaszcza „start of turn") spasowanie zamykałoby okno, zanim
    # inni zdążą zareagować - jak ``cast_vote``/``abstain`` w fazie agendy. Abilities „at the
    # start of your turn" nadal rozstrzyga się w turze, w której gracz spasował
    # (R_action_phase notes, R_abilities): okno przetrwa pas zrobiony PO pauzie.
    timing.require_no_reaction_pause(state)
    _require_action_turn(state, player_id)
    if held_turn_end_window(state) is not None:
        # T-0863: ``TURN/END`` already fired into the held window - a pass cannot clear it
        # (it would lose the offers); resolve the window (or decline it with End Turn).
        raise ValueError("The end-of-turn window is open - resolve it instead of passing.")
    current = state.active_player_id
    assert current is not None  # zagwarantowane przez _require_action_turn
    player = state.players.get(current)
    # Pas dopiero po akcji strategicznej: gracz z kartą strategii musi ją zagrać.
    if (
        player is not None
        and not set(player.strategy_cards) <= set(player.exhausted_strategy_cards)
    ):
        # Przy 3-4 graczach (2 karty) trzeba zagrać KAŻDĄ kartę (R_action_phase).
        raise ValueError(
            "Cannot pass before performing the strategic action (play a strategy card)."
        )
    # Puppets on a String ("Perform 1 action") - user decision 2026-12-01: the puppeteered player
    # MAY pass instead of the extra action once the strategy card is played. They are already
    # passed, so this only closes the window - no second PLAYER_PASSED event
    # (C_action_cards/puppets-on-a-string/7: no pass at the END of the extra action).
    if action_budget.outside_turn(state, current) and player is not None and player.passed:
        new_state = state.clone()
        new_state.turn_end_window = None
        # The pass IS the bonus action (the player is already passed), so ``end_turn`` accepts it.
        new_state.players[current].took_action_this_turn = True
        return new_state
    # Nie można pasować PO wykonaniu akcji w tej turze — pas zastępuje akcję, nie
    # następuje po niej. Wyjątek: gracz już spasowany (idempotentny powtórny pas).
    if (
        player is not None
        and player.took_action_this_turn
        and not player.passed
    ):
        raise ValueError(
            "You already took an action this turn - end your turn instead of passing."
        )
    new_state = state.clone()
    new_state.turn_end_window = None  # pas zamyka pauzę po poprzedniej turze
    triggers.fire(
        new_state,
        GameEvent.PLAYER_PASSED,
        Moment.WHEN,
        subject=current,
        ctx={"player": current},
    )
    new_state.players[current].passed = True
    triggers.fire(
        new_state,
        GameEvent.PLAYER_PASSED,
        Moment.AFTER,
        subject=current,
        ctx={"player": current},
    )
    if all_passed(new_state):
        triggers.fire(
            new_state, GameEvent.LAST_PLAYER_PASSED, Moment.AFTER, subject=current,
            ctx={"player": current},
        )
        objective_events.on_last_pass(new_state, current)  # tajny cel Prove Endurance
    # Pas NIE przekazuje tury — gracz nadal aktywny, odda turę przez end_turn.
    return new_state


def advance_active_player(
    state: GameState,
    player_id: str | None = None,
    *,
    mark_passed: bool = False,
) -> GameState:
    """Przekazuje „bycie aktywnym" następnemu graczowi w kolejności INICJATYWY.

    Używane w fazach STATUS i AGENDA, gdzie — wg decyzji projektowej (RULES.md 31.4) —
    zawsze jest wskazany aktywny gracz (UI/bot). To przesunięcie wskaźnika aktywnego
    gracza po kręgu (initiative order), żeby operator mógł przeklikać kolejnych graczy
    (status: krok po kroku wg inicjatywy R31.3; agenda: kolejni gracze reagują/głosują).
    Owinięcie listy jest cykliczne — po ostatnim wraca pierwszy.

    ``mark_passed`` (DECYZJA PROJEKTOWA 2026-11): gdy ``True``, bieżący gracz jest
    oznaczany jako „skończył swoją część tej fazy" (``passed=True``) ZANIM przesuniemy
    wskaźnik. Jedna flaga ``passed`` jest resetowana przy każdym wejściu w nową fazę
    (``next_phase``), więc służy uniwersalnie: w AKCJI (pas), w STATUSIE (gracz zrobił
    swój krok — ``Next player``) i w AGENDZIE (gracz spasował reakcję/głos — ``Pass``).
    Pozwala to wykryć „wszyscy skończyli" (``all_passed``) i dopiero wtedy pokazać
    mówcy ``Next phase``. Gdy ``False`` (agenda ``Next player``), tylko przesuwamy
    wskaźnik bez oznaczania — operator przewija graczy, nikogo nie kończąc.

    ``player_id`` (gdy podany) musi być bieżącym aktywnym graczem — spójnie z
    ``end_turn``/``pass_turn``. Faza MUSI być STATUS albo AGENDA.

    Raises:
        ValueError: Gdy faza != STATUS/AGENDA, brak aktywnego gracza, albo
            ``player_id`` nie jest aktywnym graczem.
    """
    if state.phase not in (Phase.STATUS, Phase.AGENDA):
        raise ValueError(
            "Advancing to the next player is only allowed in the status/agenda phase."
        )
    if state.phase is Phase.STATUS and state.status is not None:
        raise ValueError(
            "The status phase runs in steps - use the status-phase actions instead."
        )
    if state.phase is Phase.AGENDA and state.agenda is not None:
        raise ValueError(
            "The agenda phase runs in steps - use the agenda actions instead."
        )
    current = state.active_player_id
    if current is None:
        raise ValueError("No active player to advance from.")
    if player_id is not None and player_id != current:
        raise ValueError(
            f"It is not {player_id}'s turn (active: {current})."
        )
    order = turn_order(state)
    if not order:
        return state.clone()
    new_state = state.clone()
    if mark_passed and current in new_state.players:
        new_state.players[current].passed = True
    if current in order:
        idx = order.index(current)
        new_state.active_player_id = order[(idx + 1) % len(order)]
    else:
        new_state.active_player_id = order[0]
    return new_state


def next_phase(state: GameState) -> GameState:
    """Przechodzi do następnej fazy w sekwencji (bez zmiany rundy).

    Wchodząc w fazę AKCJI, ustawia aktywnego gracza na pierwszego wg inicjatywy.

    Przy przejściu STRATEGY→ACTION silnik działa jak SĘDZIA (RULES.md 29): PRZED
    jakąkolwiek zmianą fazy waliduje, że wybór kart strategii jest ukończony
    (``ensure_strategy_complete``). Gdy nie jest — propaguje ``ValueError`` i faza
    STRATEGY pozostaje NIEZMIENIONA (walidacja na ``state``, nie na klonie). To
    jedyna brama przejść faz (``/phase/next``), więc reguła R9.2–R9.4 trzyma się
    w jednym miejscu.

    Raises:
        ValueError: Przy STRATEGY→ACTION, gdy wybór kart strategii nie jest
            ukończony (propaguje z ``ensure_strategy_complete``).
    """
    if state.held_play is not None:  # okno hold-play (core/card_hold.py, RULES.md 53.6)
        raise ValueError("A played card is waiting for a possible Sabotage - wait for it.")
    if state.pending_strategy is not None:  # RULES.md 30.5, same block as held_play
        raise ValueError(
            "A strategy card's primary is still unresolved - "
            "resolve the strategy card's primary first."
        )
    require_no_open_decisions(state)
    # Pauza ochronna (RULES.md 54.10): przejście fazy zeruje ślady okien reakcji
    # (``reset_turn`` dla każdego gracza poniżej), więc przy otwartej pauzie faza nie
    # przechodzi — dotyczy to nie tylko końca fazy strategii (Gift of Prescience,
    # 62.16), ale każdej pauzy, której okno przetrwałoby do następnej fazy (T-0399
    # attempt 3). Automatyczne przejście i tak czeka na pauzę
    # (``phase_flow.ready_to_auto_advance``). A pause whose window the providers no
    # longer emit does not block: nobody can react to it any more, so clearing the
    # traces cannot slip a live window (see ``_reaction_pause_live``).
    if _reaction_pause_live(state):
        timing.require_no_reaction_pause(state)
    # Walidacja PRZED zmianą fazy: przy ValueError faza zostaje bez zmian (R9.2–R9.4).
    if state.phase is Phase.STRATEGY:
        ensure_strategy_complete(state)
    new_state = state.clone()
    new_state.strategy_restore_active = None  # a new phase starts from a fresh active player
    if new_state.phase is Phase.STRATEGY:
        # The last choice of the phase is final: its trade goods are gained (RULES.md 53.7).
        collect_pick_trade_goods(new_state)
    triggers.fire(
        new_state, GameEvent.PHASE, Moment.END,
        ctx={"phase": new_state.phase.name.lower()},
    )
    idx = _PHASE_SEQUENCE.index(new_state.phase)
    new_state.phase = _PHASE_SEQUENCE[(idx + 1) % len(_PHASE_SEQUENCE)]
    # Jedna flaga ``passed`` niesie „gracz skończył swoją część TEJ fazy" (pas w akcji,
    # krok w statusie, reakcja/głos w agendzie). Resetujemy ją przy KAŻDYM wejściu w
    # nową fazę, żeby „wszyscy skończyli" (all_passed) liczyło się od nowa i przycisk
    # mówcy „Next phase" pojawiał się dopiero po komplecie (DECYZJA PROJEKTOWA 2026-11).
    for player in new_state.players.values():
        player.passed = False
    # Wejście w nową fazę = świeże tury: zeruj znacznik „akcja w turze" wszystkim
    # (dotyczy fazy akcji; w innych fazach pole i tak nieużywane, ale trzymamy czysto).
    for player_id, player in new_state.players.items():
        action_budget.reset_turn(new_state, player_id)
        player.transacted_with = []
    new_state.expeditions.performed_by = None
    new_state.turn_active_system = None  # a new turn has activated nothing yet
    new_state.bonus_turn = None
    # Faza statusu (RULES.md 41): wejście inicjuje kroki (punktowanie → ... → zwrot kart);
    # naprawa jednostek to krok 7 (``status_phase``), nie samo wejście w fazę. Poza statusem
    # stan kroków jest czyszczony.
    new_state.status = StatusPhaseState() if new_state.phase is Phase.STATUS else None
    if new_state.status is not None:
        # Status phase step 1 (Score Objectives) begins (``status_phase.announce_step``).
        triggers.fire(new_state, GameEvent.STATUS_STEP, Moment.WHEN,
                      ctx={"step": "score_objectives", "number": 1})
    # Faza agendy (RULES.md 51): wejście inicjuje kroki; poza nią stan jest czyszczony.
    new_state.agenda = AgendaPhaseState() if new_state.phase is Phase.AGENDA else None
    if new_state.phase is Phase.AGENDA:
        # Agendę prowadzi MÓWCA (ujawnia kartę, głosowanie zaczyna się od jego lewej).
        new_state.active_player_id = new_state.speaker_id or (
            turn_order(new_state)[0] if turn_order(new_state) else None
        )
    elif new_state.phase is Phase.ACTION:
        # Faza akcji: kolejność tur wg ŚCISŁEJ INICJATYWY kart (RULES.md 9, R9.6).
        # Komplet kart zagwarantowany przez ensure_strategy_complete powyżej.
        new_state.active_player_id = strict_initiative_order(new_state)[0]
    elif new_state.phase is Phase.STRATEGY:
        # Faza strategii: wybór zaczyna MÓWCA, dalej speaker order (RULES.md 24).
        # Przy komplecie/niepełnym secie picker = None → fallback na mówcę, by w
        # toczącej się partii zawsze ktoś był aktywny (RULES.md 31.4).
        new_state.active_player_id = (
            next_strategy_picker(new_state) or new_state.speaker_id
        )
    else:
        # Status/Agenda: wg DECYZJI PROJEKTOWEJ (RULES.md 31.4) aktywny = pierwszy
        # gracz w INITIATIVE ORDER (odejście od reguły "no active player" z LRR 2.0,
        # by UI/bot zawsze miały wskazanego gracza). Gdy brak graczy z kartą (np.
        # stan przejściowy), fallback na mówcę.
        order = turn_order(new_state)
        new_state.active_player_id = order[0] if order else new_state.speaker_id
    triggers.fire(
        new_state, GameEvent.PHASE, Moment.START,
        ctx={"phase": new_state.phase.name.lower()},
    )
    first = new_state.active_player_id
    if new_state.phase is Phase.ACTION and first is not None and first in new_state.players:
        # Pierwsza tura fazy akcji też ma „początek tury” (RULES.md 54.8): hooki „at the start of
        # your turn” i okno kart reakcji „at the start of a player's turn” - wcześniej dostawały
        # je tylko tury po ``end_turn``.
        triggers.fire(new_state, GameEvent.TURN, Moment.START, subject=first, ctx={"player": first})
        new_state.turn_end_window = TurnEndWindow(ended_player=None, next_player=first)
    return new_state


def next_round(state: GameState) -> GameState:
    """Rozpoczyna nową rundę: runda +1, faza = strategia, reset pasów i aktywnego."""
    if state.pending_strategy is not None:  # RULES.md 30.5, same block as held_play
        raise ValueError(
            "A strategy card's primary is still unresolved - "
            "resolve the strategy card's primary first."
        )
    new_state = state.clone()
    triggers.fire(
        new_state, GameEvent.PHASE, Moment.END,
        ctx={"phase": new_state.phase.name.lower()},
    )
    triggers.fire(new_state, GameEvent.ROUND, Moment.END, ctx={"round": new_state.round_number})
    new_state.round_number += 1
    new_state.phase = Phase.STRATEGY
    new_state.status = None
    new_state.agenda = None
    new_state.strategy_restore_active = None  # a new round has no overrule primary in flight
    for player in new_state.players.values():
        player.passed = False
    # Nowa runda zaczyna się fazą strategii: wybiera mówca (RULES.md 24).
    # Wołane po reset_strategy_cards (flow.py), więc karty są już wyczyszczone.
    # Fallback na mówcę, gdy picker = None (niepełny set), by nie zostawić None
    # w toczącej się partii (RULES.md 31.4).
    new_state.active_player_id = (
        next_strategy_picker(new_state) or new_state.speaker_id
    )
    triggers.fire(new_state, GameEvent.ROUND, Moment.START, ctx={"round": new_state.round_number})
    triggers.fire(new_state, GameEvent.PHASE, Moment.START, ctx={"phase": "strategy"})
    return new_state
