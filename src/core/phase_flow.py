"""Ogłoszenia mówcy: następna faza i nowa runda (RULES.md 31.4). Funkcje CZYSTE.

Wcześniej ta logika (wybór funkcji domykającej fazę i komunikaty bramy) leżała w routerze
``/phase/next``. Przeniesiona tutaj, żeby każdy aktor (UI przez ``api/`` i bot przez
``src/engine/``) przechodził tę samą ścieżkę reguł (RULES.md 65.1).
"""

from __future__ import annotations

from src.core import agenda_phase, hand_limit, status_phase, strategy_phase, turn_flow
from src.core.game_state import AgendaStep, GameState, Phase, StatusStep
from src.core.registry import StaticDataRegistry


def _blocked_reason(state: GameState) -> str:
    """Czytelny powód, dla którego mówca nie może jeszcze ogłosić następnej fazy."""
    open_reason = turn_flow.open_decisions_reason(state)
    if open_reason is not None:
        return open_reason
    if state.phase is Phase.ACTION:
        return "Every player must pass before the speaker can end the Action Phase."
    if state.phase in (Phase.STATUS, Phase.AGENDA) and state.winner_id is not None:
        return "The game has ended."
    if state.phase is Phase.STATUS and state.status is not None:
        return (
            "Finish the Status Phase steps (score objectives, reveal the next one, then "
            "redistribute command tokens) before the speaker can return the Strategy Cards."
        )
    if state.phase is Phase.STATUS:
        return (
            "Every player must take their Status step before the speaker "
            "can end the Status Phase."
        )
    if state.phase is Phase.AGENDA:
        return (
            "Resolve both agendas (reveal, vote, outcome) before the speaker "
            "can end the Agenda Phase."
        )
    return "All players must pick their Strategy Cards before advancing."


def announce_next_phase(
    state: GameState, registry: StaticDataRegistry, player_id: str | None = None
) -> GameState:
    """Mówca ogłasza następną fazę rundy (Strategia → Akcja → Status → Agenda).

    ``player_id`` podany musi być mówcą (``None`` = wywołanie wewnętrzne, bez kontroli
    tożsamości). Status z trwającym stanem kroków kończy ``finish_status`` (krok 8), agenda —
    ``finish_agenda``; pozostałe fazy — ``turn_flow.next_phase``.

    Raises:
        ValueError: Nie mówca albo brama fazy zamknięta (powód po angielsku, jak w UI).
    """
    if player_id is not None and player_id != state.speaker_id:
        raise ValueError(
            f"Only the speaker announces a phase transition (speaker: {state.speaker_id})."
        )
    if not turn_flow.can_advance_phase(state):
        raise ValueError(_blocked_reason(state))
    if state.phase is Phase.STATUS and state.status is not None:
        return status_phase.finish_status(state, registry)
    if state.phase is Phase.AGENDA and state.agenda is not None:
        return agenda_phase.finish_agenda(state, registry)
    return turn_flow.next_phase(state)


def announce_next_round(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Mówca rozpoczyna nową rundę: zwrot kart, runda +1.

    Trade goods na niewybranych kartach NIE są tu dokładane (T-0323): położył je
    już Krok 2 fazy strategii, gdy ostatni wybór wpadł (R13) — druga porcja przy
    zmianie rundy byłaby błędem.

    Kolejność jak dotąd w routerze ``/round/next``: zwrot kart → ``next_round``.
    """
    if state.pending_strategy is not None:  # RULES.md 30.5, same block as held_play
        raise ValueError(
            "A strategy card's primary is still unresolved - "
            "resolve the strategy card's primary first."
        )
    state = strategy_phase.close_round_cards(state, registry)
    return turn_flow.next_round(state)


def ready_to_auto_advance(state: GameState) -> bool:
    """Czy faza może się teraz zamknąć SAMA — bez kliknięcia mówcy (decyzja 2026-12-09).

    Automatic advance replaces the speaker's "Next phase" click. It still waits for EVERY
    timing window and decision so no "end of phase" / "start of phase" / "end of your turn"
    ability is skipped (R_abilities.md:29-30,33,37,72; R_game_round.md:14):

    * an open timing window, pending offers, over the action-card hand limit;
    * the protective reaction pause (54.10) and a played card waiting for Sabotage (53.6);
    * a running combat, invasion, exploration or tactical action;
    * the end-of-turn window: neutral except for ACTION, where the last player's turn must
      actually be over (``turn_flow.turn_is_over``), so "at the end of your turn" abilities
      resolve first (rulings conflict 1);
    * the phase's own completeness (strategy picks / status steps / agenda / all passes), as in
      ``turn_flow.can_advance_phase``.
    """
    if state.setup is not None or state.winner_id is not None:
        return False
    if state.active_player_id is None:
        return False
    if state.pending_window is not None:
        return False
    if state.pending_offers:
        return False
    if hand_limit.over_limit_reason(state) is not None:
        return False
    if state.reaction_pause is not None:
        return False
    if state.held_play is not None:
        return False
    if state.pending_strategy is not None:
        # RULES.md 30.5 (user decision 2026-12-18): no phase or round begins while a strategy
        # card's primary is still unresolved.
        return False
    if state.active_combat is not None:
        return False
    if state.invasion is not None:
        return False
    if state.exploration is not None:
        return False
    if state.tactical_step is not None:
        return False
    if state.phase is Phase.ACTION:
        # The last player's turn must actually be over (end of turn fired, handed to the
        # speaker) - a bare "everyone passed" is not enough (rulings conflict 1).
        if not turn_flow.turn_is_over(state):
            return False
    elif state.turn_end_window is not None:
        return False
    if not turn_flow.can_advance_phase(state):
        return False
    # ``can_advance_phase`` is a projection with lenient phase checks; the auto step is the
    # referee, so the same completeness is asserted again (a no-op for the normal flow).
    if state.phase is Phase.STATUS and state.status is not None:
        return state.status.step is StatusStep.COMPLETE
    if state.phase is Phase.AGENDA and state.agenda is not None:
        return state.agenda.step is AgendaStep.COMPLETE
    return True


def auto_advance(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Wykonuje JEDNO automatyczne przejście fazy jako mówca (``player_id=None``).

    Wołane z centralnego rozliczenia po kroku (``core.step_settle.settle_step``), więc człowiek,
    bot i replay przechodzą tę samą ścieżkę. Sprawdza ``ready_to_auto_advance`` i wtedy używa
    ``announce_next_phase`` — dzięki temu zdarzenie w feedzie pozostaje „faza się zaczyna”.

    Raises:
        ValueError: Gdy bramy nie są otwarte (wywołujący sprawdza ``ready_to_auto_advance``).
    """
    if not ready_to_auto_advance(state):
        return state
    if state.phase is Phase.AGENDA and state.agenda is None:
        # A phase with no agenda steps (God-Mode / legacy state) ends like ``/round/next``:
        # cards returned, round +1 (Step 2 trade goods already sit on the unchosen cards)
        # - not a bare phase wrap.
        return announce_next_round(state, registry)
    return announce_next_phase(state, registry)
