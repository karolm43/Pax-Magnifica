"""Testy przepływu faz i tur (Etap E1) — czyste funkcje ``turn_flow``."""

from __future__ import annotations

import pytest

from src.core import agenda_phase, phase_flow, rules_hooks, status_phase, step_settle, turn_flow
from src.core.game_state import (
    ActiveCombat,
    AgendaPhaseState,
    AgendaStep,
    BonusTurn,
    CombatStep,
    ExplorationState,
    GameState,
    HeldPlay,
    InvasionState,
    PendingOffer,
    Phase,
    PlayerState,
    ReactionPause,
    StatusPhaseState,
    StatusStep,
    StrategyResolution,
    SystemState,
    TacticalStep,
    TimingWindow,
    TurnEndWindow,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry


def _state_with_players() -> GameState:
    """Stan z 3 graczami, kartami strategii wcześniej ZAGRANYMI w tej rundzie.

    ``exhausted_strategy_cards`` = karta zagrana (wcześniejsza tura), więc gracz MOŻE
    pasować (RULES.md 31.2). ``took_action_this_turn`` domyślnie False — to ŚWIEŻA tura
    p1 (jeszcze nie wykonał w niej akcji), więc może spasować; testy kończące turę PO
    akcji ustawiają tę flagę jawnie (``_acted``).
    """
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(
                player_id="p1", strategy_cards=[1], exhausted_strategy_cards=[1]
            ),
            "p2": PlayerState(
                player_id="p2", strategy_cards=[3], exhausted_strategy_cards=[3]
            ),
            "p3": PlayerState(
                player_id="p3", strategy_cards=[5], exhausted_strategy_cards=[5]
            ),
        },
    )


def _acted(state: GameState, player_id: str = "p1") -> GameState:
    """Oznacza, że ``player_id`` wykonał akcję w tej turze (może zakończyć turę)."""
    state.players[player_id].took_action_this_turn = True
    return state


def test_turn_order_by_initiative() -> None:
    state = _state_with_players()
    assert turn_flow.turn_order(state) == ["p1", "p2", "p3"]


def test_turn_order_no_cards_falls_back_to_id() -> None:
    state = GameState(
        players={
            "pb": PlayerState(player_id="pb"),
            "pa": PlayerState(player_id="pa"),
        }
    )
    assert turn_flow.turn_order(state) == ["pa", "pb"]


def test_end_turn_advances_to_next() -> None:
    state = _acted(_state_with_players())  # p1 wykonał akcję → może zakończyć turę
    nxt = turn_flow.end_turn(state)
    assert nxt.active_player_id == "p2"
    # Wejście nie jest mutowane.
    assert state.active_player_id == "p1"


def test_pass_skips_passed_players() -> None:
    state = _acted(_state_with_players())  # p1 wykonał akcję → kończy turę
    # p2 pasuje — po p1 tura powinna trafić do p3 (p2 pominięty).
    state.players["p2"].passed = True
    nxt = turn_flow.end_turn(state)
    assert nxt.active_player_id == "p3"


def test_pass_turn_marks_but_does_not_advance() -> None:
    # DECYZJA PROJEKTOWA 2026-11: pas jest „jak akcja" — oznacza gracza spasowanym,
    # ale NIE oddaje tury. Aktywny pozostaje ten sam (odda turę przez end_turn).
    state = _state_with_players()
    nxt = turn_flow.pass_turn(state)  # p1 pasuje
    assert nxt.players["p1"].passed is True
    assert nxt.active_player_id == "p1"


def test_all_passed_hands_turn_to_speaker_without_auto_transition() -> None:
    state = _state_with_players()
    state.speaker_id = "p2"
    state.players["p2"].passed = True
    state.players["p3"].passed = True
    # p1 pasuje (oznaczony), a następnie KOŃCZY turę jako ostatni niespasowany →
    # faza akcji NIE przechodzi automatycznie (RULES.md 31.4: brak auto-tranzycji,
    # przejście ogłasza mówca). Faza wciąż ACTION, aktywny = MÓWCA (zawsze czyjaś
    # tura — nigdy None).
    passed = turn_flow.pass_turn(state)
    assert not turn_flow.turn_is_over(passed)  # the last turn still has to be handed over
    nxt = turn_flow.end_turn(passed)
    assert nxt.phase is Phase.ACTION
    assert nxt.active_player_id == "p2"
    assert nxt.players["p1"].passed is True
    assert turn_flow.turn_is_over(nxt)


def test_turn_ended_by_an_effect_can_be_closed_without_an_action() -> None:
    """An effect ended the turn (Nullification Field, Public Execution, component invasion).

    The "one action or pass" judge then refused even ``turn_end``, so the active player could do
    nothing at all (fuzz combat seed 1720).
    """
    state = _state_with_players()
    state.turn_ended_early = True  # ``action_budget.mark_turn_ended``
    nxt = turn_flow.end_turn(state)  # no ValueError
    assert nxt.active_player_id != "p1"


def test_end_turn_after_the_last_turn_was_handed_over_is_refused() -> None:
    """A legal-but-empty ``turn_end`` looped a bot (arena seed 1): everyone passed and the turn
    already went to the speaker, so only the phase transition is left (RULES.md 31.4)."""
    state = _state_with_players()
    state.speaker_id = "p2"
    state.players["p2"].passed = True
    state.players["p3"].passed = True
    handed_over = turn_flow.end_turn(turn_flow.pass_turn(state))
    with pytest.raises(ValueError, match="All players have passed"):
        turn_flow.end_turn(handed_over)



def test_pass_then_end_turn_skips_self() -> None:
    # Po pasie i zakończeniu tury spasowany gracz jest pomijany (tura idzie do p2).
    state = _state_with_players()
    passed = turn_flow.pass_turn(state)  # p1 pasuje, nadal aktywny
    assert passed.active_player_id == "p1"
    nxt = turn_flow.end_turn(passed)  # p1 oddaje turę
    assert nxt.active_player_id == "p2"
    assert nxt.players["p1"].passed is True


def _bonus_state(*, played: bool = True) -> GameState:
    """Puppets on a String: p1 (already passed) performs one extra action."""
    state = _state_with_players()
    state.players["p1"].passed = True
    if not played:
        state.players["p1"].exhausted_strategy_cards = []
    state.turn_end_window = TurnEndWindow(
        ended_player="p3", ended_passed=False, next_player="p2"
    )
    turn_flow.begin_bonus_action(state, "p1")
    assert state.bonus_turn is not None
    # The Puppets handler marks the bonus as "not a turn"; Jupiter Brain does not.
    state.bonus_turn = state.bonus_turn.model_copy(update={"not_a_turn": True})
    return state


def test_puppets_bonus_action_allows_pass_after_strategy_card() -> None:
    # User decision 2026-12-01: a puppeteered player may pass instead of the extra action
    # once their strategy card is played; the pass alone does not close the bonus turn.
    state = _bonus_state()

    passed = turn_flow.pass_turn(state, "p1")

    assert passed.players["p1"].passed is True
    assert passed.bonus_turn is not None
    after = turn_flow.end_turn(passed)
    assert after.bonus_turn is None
    assert after.active_player_id == "p2"


def test_puppets_bonus_action_cannot_pass_before_strategy_card() -> None:
    state = _bonus_state(played=False)

    with pytest.raises(ValueError, match="strategic action"):
        turn_flow.pass_turn(state, "p1")


def test_next_phase_cycles_and_sets_active_on_action() -> None:
    # 3 graczy → Pick_Count=2 (RULES.md 13): przejście STRATEGY→ACTION wymaga, by
    # KAŻDY gracz miał komplet (2 karty), inaczej ``ensure_strategy_complete`` rzuca.
    # Każdemu nadajemy po 2 karty; aktywny po przejściu = najniższa inicjatywa (p1).
    state = GameState(
        phase=Phase.STRATEGY,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4]),
            "p3": PlayerState(player_id="p3", strategy_cards=[5, 6]),
        },
    )
    nxt = turn_flow.next_phase(state)
    assert nxt.phase is Phase.ACTION
    assert nxt.active_player_id == "p1"  # najniższa inicjatywa


def test_next_round_resets_passes() -> None:
    state = _state_with_players()
    state.players["p1"].passed = True
    state.phase = Phase.STATUS
    nxt = turn_flow.next_round(state)
    assert nxt.round_number == state.round_number + 1
    assert nxt.phase is Phase.STRATEGY
    assert all(not p.passed for p in nxt.players.values())


def test_next_round_sets_active_to_speaker() -> None:
    # Nowa runda zaczyna fazę strategii: wybór otwiera mówca (RULES.md 24).
    state = _state_with_players()
    state.seating_order = ["p1", "p2", "p3"]
    state.speaker_id = "p3"
    state.phase = Phase.STATUS
    # Symuluj przełom rundy: karty wyczyszczone przed next_round (jak w flow.py).
    for p in state.players.values():
        p.strategy_cards = []
    nxt = turn_flow.next_round(state)
    assert nxt.active_player_id == "p3"  # mówca wybiera pierwszy


def test_next_phase_into_strategy_sets_speaker() -> None:
    # Agenda → Strategia: aktywny = mówca (speaker order), nie inicjatywa.
    state = _state_with_players()
    state.seating_order = ["p1", "p2", "p3"]
    state.speaker_id = "p2"
    state.phase = Phase.AGENDA
    for p in state.players.values():
        p.strategy_cards = []
    nxt = turn_flow.next_phase(state)
    assert nxt.phase is Phase.STRATEGY
    assert nxt.active_player_id == "p2"


# --- Walidacja flow (RULES.md 31.2, E8-T4) --------------------------------


def test_end_turn_wrong_phase_rejected() -> None:
    state = _state_with_players()
    state.phase = Phase.STRATEGY
    with pytest.raises(ValueError, match="only be ended/passed during the action phase"):
        turn_flow.end_turn(state, "p1")


def test_end_turn_blocked_while_timing_window_open() -> None:
    """RULES.md 31.6: nie można zakończyć tury, gdy trwa otwarte okno czasowe.

    Odzwierciedla R_strategic_action: po zagraniu karty strategii każdy inny gracz ma
    okazję na secondary; aktywny gracz kontynuuje DOPIERO po zamknięciu okna.
    """
    from src.core.game_state import TimingWindow, WindowType

    state = _state_with_players()
    state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY,
        queue=["p2", "p3"],
        context={"initiative": 1},
    )
    with pytest.raises(ValueError, match="while a timing window is open"):
        turn_flow.end_turn(state, "p1")


def test_end_turn_requires_action_or_pass() -> None:
    """RULES.md 31.7: nie można oddać tury bez akcji ani pasu (R_action_phase).

    Aktywny gracz, który nic nie zrobił (``took_action_this_turn`` False) i nie
    spasował, dostaje ValueError przy End turn.
    """
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3]),
        },
    )
    with pytest.raises(ValueError, match="must take an action"):
        turn_flow.end_turn(state, "p1")


def test_end_turn_after_action_resets_next_player_flag() -> None:
    """Po akcji End turn przechodzi, a NASTĘPNY gracz dostaje świeżą turę.

    p1 wykonał akcję (flaga True) → End turn OK; p2 zaczyna z ``took_action_this_turn``
    False (jego tura jest świeża — musi dopiero zrobić akcję/pas).
    """
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players={
            "p1": PlayerState(
                player_id="p1", strategy_cards=[1], took_action_this_turn=True
            ),
            "p2": PlayerState(player_id="p2", strategy_cards=[3]),
        },
    )
    nxt = turn_flow.end_turn(state, "p1")
    assert nxt.active_player_id == "p2"
    assert nxt.players["p2"].took_action_this_turn is False


def test_end_turn_wrong_player_rejected() -> None:
    state = _state_with_players()
    with pytest.raises(ValueError, match="It is not"):
        turn_flow.end_turn(state, "p2")  # aktywny jest p1


def test_pass_before_strategic_action_rejected() -> None:
    state = _state_with_players()
    # p1 ma kartę, ale jej NIE zagrał (brak exhausted).
    state.players["p1"].exhausted_strategy_cards = []
    with pytest.raises(ValueError, match="strategic action"):
        turn_flow.pass_turn(state, "p1")


def test_pass_without_strategy_card_allowed() -> None:
    # Gracz bez karty strategii może pasować (nie ma czego zagrać).
    state = _state_with_players()
    state.players["p1"].strategy_cards = []
    state.players["p1"].exhausted_strategy_cards = []
    nxt = turn_flow.pass_turn(state, "p1")
    assert nxt.players["p1"].passed is True


def test_pass_rejected_after_taking_action() -> None:
    """RULES.md 31.7: po wykonaniu akcji w tej turze nie wolno pasować — tylko End turn.

    Pas jest ALTERNATYWĄ dla akcji w danej turze, nie dodatkiem po niej.
    """
    state = _acted(_state_with_players())  # p1 wykonał akcję w tej turze
    with pytest.raises(ValueError, match="already took an action"):
        turn_flow.pass_turn(state, "p1")


def test_initiative_order_alias() -> None:
    state = _state_with_players()
    assert turn_flow.initiative_order(state) == turn_flow.turn_order(state)


# --- Testy brzegowe refaktoryzacji po przeglądzie semantycznym (znalezisko #7) ---


def test_next_phase_rejects_seating_players_mismatch() -> None:
    """Przejście STRATEGY→ACTION przy rozjeździe seating_order↔players
    (znalezisko #1, realna ścieżka God-Mode): ``next_phase`` daje czytelny
    ValueError o niespójnym stanie ZANIM dojdzie do ``strict_initiative_order``
    (dawniej padało mylącym „Gracz X nie ma przypisanej karty strategii.").
    """
    state = GameState(
        phase=Phase.STRATEGY,
        seating_order=["p1", "p2"],  # p3 celowo poza listą miejsc
        speaker_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4]),
            "p3": PlayerState(player_id="p3", strategy_cards=[5, 6]),
        },
    )
    with pytest.raises(ValueError, match="does not match the players"):
        turn_flow.next_phase(state)


def test_next_phase_strategy_to_action_consistent_state_ok() -> None:
    """Regresja po #1: spójny, kompletny stan 3 graczy (seating_order == players)
    przechodzi STRATEGY→ACTION bez błędu — aktywny = najniższa inicjatywa.
    """
    state = GameState(
        phase=Phase.STRATEGY,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4]),
            "p3": PlayerState(player_id="p3", strategy_cards=[5, 6]),
        },
    )
    nxt = turn_flow.next_phase(state)
    assert nxt.phase is Phase.ACTION
    assert nxt.active_player_id == "p1"


def test_next_phase_action_to_status_sets_initiative_first() -> None:
    """RULES.md 31.4 (decyzja projektowa): wejście w STATUS NIE zostawia None.

    Odejście od LRR „no active player" — aktywny = pierwszy gracz w INITIATIVE
    ORDER (najniższy numer karty), by UI/bot zawsze miały wskazanego gracza.
    """
    state = _state_with_players()  # p1=[1], p2=[3], p3=[5]
    state.speaker_id = "p2"
    nxt = turn_flow.next_phase(state)  # ACTION -> STATUS
    assert nxt.phase is Phase.STATUS
    assert nxt.active_player_id == "p1"  # inicjatywa 1


def test_next_phase_status_to_agenda_sets_initiative_first() -> None:
    """RULES.md 51: wejście w AGENDĘ wskazuje MÓWCĘ (on ujawnia agendę), nie inicjatywę."""
    state = _state_with_players()
    state.phase = Phase.STATUS
    state.speaker_id = "p3"
    nxt = turn_flow.next_phase(state)  # STATUS -> AGENDA
    assert nxt.phase is Phase.AGENDA
    assert nxt.active_player_id == "p3"


def test_end_turn_only_active_unpassed_keeps_turn() -> None:
    """end_turn (NIE pas) nie wyczerpuje aktywnego gracza: gdy p2/p3 spasowali,
    a p1 tylko kończy turę, tura wraca do p1 (jedyny niespasowany). Faza ACTION,
    aktywny nigdy None (RULES.md 31.4)."""
    state = _acted(_state_with_players())  # p1 wykonał akcję → może zakończyć turę
    state.speaker_id = "p3"
    state.players["p2"].passed = True
    state.players["p3"].passed = True
    nxt = turn_flow.end_turn(state)  # p1 kończy turę, ale NIE pasuje
    assert nxt.phase is Phase.ACTION
    assert nxt.active_player_id == "p1"


def test_pass_last_player_hands_to_speaker_no_transition() -> None:
    """RULES.md 31.4: gdy OSTATNI niespasowany gracz PASUJE i KOŃCZY turę, faza NIE
    przechodzi automatycznie do statusu — zostaje ACTION, a aktywny = mówca (ogłosi
    tranzycję). Pas sam w sobie nie oddaje tury (DECYZJA 2026-11), robi to end_turn."""
    state = _state_with_players()
    state.speaker_id = "p3"
    state.players["p2"].passed = True
    state.players["p3"].passed = True
    passed = turn_flow.pass_turn(state)  # p1 pasuje jako ostatni → wszyscy spasowali
    assert passed.active_player_id == "p1"  # pas nie oddaje tury
    nxt = turn_flow.end_turn(passed)  # p1 kończy turę
    assert nxt.phase is Phase.ACTION
    assert nxt.active_player_id == "p3"  # mówca
    assert nxt.players["p1"].passed is True


def test_advance_active_player_status_rotates_initiative() -> None:
    # W fazie statusu „następny gracz" przesuwa aktywnego wg inicjatywy (p1→p2→p3→p1).
    state = _state_with_players()
    state.phase = Phase.STATUS
    state.active_player_id = "p1"
    s2 = turn_flow.advance_active_player(state)
    assert s2.active_player_id == "p2"
    s3 = turn_flow.advance_active_player(s2)
    assert s3.active_player_id == "p3"
    # Zawijanie: po ostatnim wraca pierwszy.
    s4 = turn_flow.advance_active_player(s3)
    assert s4.active_player_id == "p1"


def test_advance_active_player_agenda_allowed() -> None:
    state = _state_with_players()
    state.phase = Phase.AGENDA
    state.active_player_id = "p2"
    assert turn_flow.advance_active_player(state).active_player_id == "p3"


def test_advance_active_player_rejects_action_phase() -> None:
    # Poza STATUS/AGENDA (np. ACTION) „następny gracz" jest niedozwolony.
    state = _state_with_players()  # phase=ACTION
    with pytest.raises(ValueError, match="status/agenda"):
        turn_flow.advance_active_player(state)


def test_advance_active_player_checks_identity() -> None:
    state = _state_with_players()
    state.phase = Phase.STATUS
    state.active_player_id = "p1"
    # Podany gracz musi być aktywnym (spójnie z end_turn/pass_turn).
    with pytest.raises(ValueError, match="not p2's turn"):
        turn_flow.advance_active_player(state, "p2")
    # Aktywny gracz przechodzi bez błędu.
    assert turn_flow.advance_active_player(state, "p1").active_player_id == "p2"


def test_advance_active_player_mark_passed_sets_flag() -> None:
    # STATUS „Next player" / AGENDA „Pass": gracz kończy swój krok (passed=True)
    # i wskaźnik przesuwa się dalej (DECYZJA 2026-11).
    state = _state_with_players()
    state.phase = Phase.STATUS
    state.active_player_id = "p1"
    for p in state.players.values():
        p.passed = False
    nxt = turn_flow.advance_active_player(state, mark_passed=True)
    assert nxt.players["p1"].passed is True
    assert nxt.active_player_id == "p2"


def test_advance_active_player_without_mark_keeps_flags() -> None:
    # AGENDA „Next player": samo przesunięcie, bez oznaczania gracza.
    state = _state_with_players()
    state.phase = Phase.AGENDA
    state.active_player_id = "p1"
    for p in state.players.values():
        p.passed = False
    nxt = turn_flow.advance_active_player(state)
    assert nxt.players["p1"].passed is False
    assert nxt.active_player_id == "p2"


def test_next_phase_resets_passed_flags() -> None:
    # Flaga passed niesie „skończył swoją część TEJ fazy" — reset przy każdym wejściu
    # w nową fazę, by all_passed liczyło od zera (DECYZJA 2026-11).
    state = _state_with_players()  # phase=ACTION
    for p in state.players.values():
        p.passed = True
    state.speaker_id = "p1"
    nxt = turn_flow.next_phase(state)  # ACTION → STATUS
    assert nxt.phase is Phase.STATUS
    assert all(not p.passed for p in nxt.players.values())


def test_can_advance_phase_action_needs_all_passed() -> None:
    state = _state_with_players()  # phase=ACTION
    assert turn_flow.can_advance_phase(state) is False
    for p in state.players.values():
        p.passed = True
    assert turn_flow.can_advance_phase(state) is True


def test_can_advance_phase_status_needs_all_steps() -> None:
    state = _state_with_players()
    state.phase = Phase.STATUS
    for p in state.players.values():
        p.passed = False
    assert turn_flow.can_advance_phase(state) is False
    for p in state.players.values():
        p.passed = True
    assert turn_flow.can_advance_phase(state) is True


def test_can_advance_phase_agenda_always_true() -> None:
    state = _state_with_players()
    state.phase = Phase.AGENDA
    for p in state.players.values():
        p.passed = False
    assert turn_flow.can_advance_phase(state) is True


# --- End turn a trwająca akcja taktyczna (RULES.md 31.9) -------------------------------


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _in_tactical(step: TacticalStep = TacticalStep.MOVEMENT) -> GameState:
    """p1 po aktywacji systemu 101 (akcja w toku) — może zakończyć turę."""
    state = _acted(_state_with_players())
    state.active_system = "101"
    state.tactical_step = step
    state.systems["101"] = SystemState(position="101", system_id="20", command_tokens=["p1"])
    return state


def test_end_turn_closes_finished_tactical_action() -> None:
    state = _in_tactical()
    nxt = turn_flow.end_turn(state)
    assert nxt.active_player_id == "p2"
    assert nxt.active_system is None and nxt.tactical_step is None
    # Żeton aktywacji zostaje na planszy (jak na stole).
    assert nxt.systems["101"].command_tokens == ["p1"]


def test_end_turn_blocked_while_combat_in_progress() -> None:
    state = _in_tactical(TacticalStep.SPACE_COMBAT)
    state.active_combat = ActiveCombat(
        kind="space", position="101", attacker="p1", defender="p2", step=CombatStep.ROLL
    )
    with pytest.raises(ValueError, match="combat is in progress"):
        turn_flow.end_turn(state)
    assert state.active_player_id == "p1"


def test_end_turn_blocked_by_mandatory_space_combat() -> None:
    state = _in_tactical(TacticalStep.MOVEMENT)
    state.systems["101"].space_units = {"p1": {"cruiser": 1}, "p2": {"destroyer": 1}}
    with pytest.raises(ValueError, match="space combat"):
        turn_flow.end_turn(state)


def test_end_turn_opens_capacity_window_and_keeps_turn(registry: StaticDataRegistry) -> None:
    # Myśliwce bez nosiciela w aktywnym systemie: nadwyżka pojemności (RULES.md 39.6) musi
    # zostać usunięta, zanim tura przejdzie dalej — okno CAPACITY, aktywny gracz bez zmian.
    state = _in_tactical(TacticalStep.PRODUCTION)
    state.systems["101"].space_units = {"p1": {"carrier": 1, "fighter": 4, "infantry": 1}}
    out = turn_flow.end_turn(state, registry=registry)
    assert out.pending_window is not None
    assert out.pending_window.window_type is WindowType.CAPACITY
    assert out.active_player_id == "p1"
    assert out.tactical_step is TacticalStep.PRODUCTION


# --- Automatic phase advance (T-0276, user decision 2026-12-09) -----------------------------


def _free_action() -> GameState:
    """A finished action phase: everyone passed, the last turn handed to the speaker."""
    return GameState(
        phase=Phase.ACTION,
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1], passed=True),
            "p2": PlayerState(player_id="p2", strategy_cards=[2], passed=True),
            "p3": PlayerState(player_id="p3", strategy_cards=[3], passed=True),
        },
        turn_end_window=TurnEndWindow(ended_player="p3", next_player=None),
    )


def _free_status(custodians_removed: bool = False) -> GameState:
    state = GameState(
        phase=Phase.STATUS,
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2], passed=True),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4], passed=True),
        },
        status=StatusPhaseState(step=StatusStep.COMPLETE),
    )
    state.custodians_removed = custodians_removed
    return state


def _free_agenda() -> GameState:
    return GameState(
        phase=Phase.AGENDA,
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2], passed=True),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4], passed=True),
        },
        agenda=AgendaPhaseState(step=AgendaStep.COMPLETE),
    )


def test_strategy_phase_advances_to_action_by_itself(registry: StaticDataRegistry) -> None:
    state = GameState(
        phase=Phase.STRATEGY,
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4]),
        },
    )
    out = step_settle.settle_step(state, registry, 100.0, "test")
    assert out.phase is Phase.ACTION


def test_action_phase_advances_to_status_by_itself(registry: StaticDataRegistry) -> None:
    out = step_settle.settle_step(_free_action(), registry, 100.0, "test")
    assert out.phase is Phase.STATUS


def test_status_phase_starts_a_new_round_by_itself(registry: StaticDataRegistry) -> None:
    out = step_settle.settle_step(_free_status(), registry, 100.0, "test")
    assert out.phase is Phase.STRATEGY and out.round_number == 2


def test_status_phase_goes_to_agenda_by_itself(registry: StaticDataRegistry) -> None:
    out = step_settle.settle_step(_free_status(custodians_removed=True), registry, 100.0, "test")
    assert out.phase is Phase.AGENDA


def test_agenda_phase_starts_a_new_round_by_itself(registry: StaticDataRegistry) -> None:
    out = step_settle.settle_step(_free_agenda(), registry, 100.0, "test")
    assert out.phase is Phase.STRATEGY and out.round_number == 2


def test_agenda_without_steps_advances_like_next_round(registry: StaticDataRegistry) -> None:
    """A legacy/God-Mode agenda state (no agenda steps) ends with the round transition, not a
    bare phase wrap: trade goods/card reset + round +1, like ``/round/next`` (T-0276 review)."""
    state = GameState(
        phase=Phase.AGENDA,
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2], passed=True),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4], passed=True),
        },
    )
    out = step_settle.settle_step(state, registry, 100.0, "test")
    assert out.phase is Phase.STRATEGY and out.round_number == 2
    assert all(not p.strategy_cards for p in out.players.values())


def test_action_to_status_waits_for_the_last_turn_to_end(registry: StaticDataRegistry) -> None:
    state = _free_action()
    state.turn_end_window = None  # everyone passed, but the turn was never handed over
    assert phase_flow.ready_to_auto_advance(state) is False
    assert step_settle.settle_step(state, registry, 100.0, "test").phase is Phase.ACTION
    state.turn_end_window = TurnEndWindow(ended_player="p3", next_player=None)
    assert step_settle.settle_step(state, registry, 100.0, "test").phase is Phase.STATUS


def _open_gate(state: GameState, gate: str) -> None:
    """Sets ONE auto-advance gate on a finished action phase."""
    if gate == "pending_window":
        state.pending_window = TimingWindow(window_type=WindowType.FLEET_POOL)
    elif gate == "pending_offers":
        state.pending_offers = [
            PendingOffer(id="offer", player_id="p2", event="e", moment="when", hook_seq=1)
        ]
    elif gate == "hand_limit":
        state.players["p2"].private.action_cards = [f"card{i}" for i in range(9)]
    elif gate == "reaction_pause":
        state.reaction_pause = ReactionPause(
            key="k", event="e", moment="when", label="L", opened_at=0.0, eligible=["p2"]
        )
    elif gate == "held_play":
        state.held_play = HeldPlay(player_id="p2", card_id="sabo1", opened_at=0.0)
    elif gate == "pending_strategy":
        state.pending_strategy = StrategyResolution(
            initiative=6, owner_id="p2", step="tactical_action"
        )
    elif gate == "active_combat":
        state.active_combat = ActiveCombat(
            kind="space", position="101", attacker="p1", defender="p2"
        )
    elif gate == "invasion":
        state.invasion = InvasionState(position="101", attacker="p1")
    elif gate == "exploration":
        state.exploration = ExplorationState(player_id="p1", position="101")
    elif gate == "tactical_step":
        state.tactical_step = TacticalStep.MOVEMENT
    elif gate == "bonus_turn":
        state.bonus_turn = BonusTurn(player="p1")
    elif gate == "winner":
        state.winner_id = "p1"
    else:  # pragma: no cover - a typo in the parameter list must not pass silently
        raise AssertionError(f"Unknown gate {gate}")


@pytest.mark.parametrize(
    "gate",
    [
        "pending_window",
        "pending_offers",
        "hand_limit",
        "reaction_pause",
        "held_play",
        "pending_strategy",
        "active_combat",
        "invasion",
        "exploration",
        "tactical_step",
        "bonus_turn",
        "winner",
    ],
)
def test_every_gate_holds_the_automatic_transition(
    gate: str, registry: StaticDataRegistry
) -> None:
    rules_hooks.bind_registry(registry)
    assert phase_flow.ready_to_auto_advance(_free_action()) is True
    state = _free_action()
    _open_gate(state, gate)
    assert phase_flow.ready_to_auto_advance(state) is False


def test_auto_advance_starts_right_after_the_gate_closes(registry: StaticDataRegistry) -> None:
    state = _free_action()
    state.pending_offers = [
        PendingOffer(id="offer", player_id="p2", event="e", moment="when", hook_seq=1)
    ]
    assert step_settle.settle_step(state, registry, 100.0, "test").phase is Phase.ACTION
    state.pending_offers = []
    assert step_settle.settle_step(state, registry, 100.0, "test").phase is Phase.STATUS


def test_one_transition_per_settle(registry: StaticDataRegistry) -> None:
    """The new phase's start-of-phase windows open first; a settle never takes two phases."""
    state = _free_status()
    out = step_settle.settle_step(state, registry, 100.0, "test")
    # STATUS -> STRATEGY (a new round), then the strategy pick must happen before any further
    # transition - even though the round itself is fresh, no second phase is entered.
    assert out.phase is Phase.STRATEGY
    assert out.round_number == 2


def test_finish_status_refuses_while_a_card_waits_for_sabotage(
    registry: StaticDataRegistry,
) -> None:
    state = _free_status()
    state.held_play = HeldPlay(player_id="p2", card_id="sabo1", opened_at=0.0)
    with pytest.raises(ValueError, match="Sabotage"):
        status_phase.finish_status(state, registry)


def test_finish_agenda_refuses_while_a_card_waits_for_sabotage(
    registry: StaticDataRegistry,
) -> None:
    state = _free_agenda()
    state.held_play = HeldPlay(player_id="p2", card_id="sabo1", opened_at=0.0)
    with pytest.raises(ValueError, match="Sabotage"):
        agenda_phase.finish_agenda(state, registry)


def _with_pending_primary(state: GameState) -> GameState:
    state.pending_strategy = StrategyResolution(
        initiative=6, owner_id="p2", step="tactical_action"
    )
    return state


def test_next_phase_refuses_while_a_primary_is_pending() -> None:
    """RULES.md 30.5 (user decision 2026-12-18): no phase or round begins while a strategy
    card's primary is still unresolved (T-0718)."""
    state = _with_pending_primary(_free_action())
    reason = turn_flow.open_decisions_reason(state)
    assert reason is not None
    assert "resolve the strategy card's primary first" in reason
    assert turn_flow.can_advance_phase(state) is False
    with pytest.raises(ValueError, match="resolve the strategy card's primary first"):
        turn_flow.next_phase(state)
    assert state.phase is Phase.ACTION and state.pending_strategy is not None


def test_finish_status_refuses_while_a_primary_is_pending(
    registry: StaticDataRegistry,
) -> None:
    state = _with_pending_primary(_free_status())
    with pytest.raises(ValueError, match="resolve the strategy card's primary first"):
        status_phase.finish_status(state, registry)


def test_finish_agenda_refuses_while_a_primary_is_pending(
    registry: StaticDataRegistry,
) -> None:
    state = _with_pending_primary(_free_agenda())
    with pytest.raises(ValueError, match="resolve the strategy card's primary first"):
        agenda_phase.finish_agenda(state, registry)


def test_next_round_and_announce_next_round_refuse_while_a_primary_is_pending(
    registry: StaticDataRegistry,
) -> None:
    """POST /round/next must not begin a round while a primary is unresolved (T-0718 review)."""
    state = _with_pending_primary(_free_agenda())
    with pytest.raises(ValueError, match="resolve the strategy card's primary first"):
        phase_flow.announce_next_round(state, registry)
    with pytest.raises(ValueError, match="resolve the strategy card's primary first"):
        turn_flow.next_round(state)
    assert state.phase is Phase.AGENDA and state.pending_strategy is not None


def test_round_next_api_refuses_while_a_primary_is_pending(
    registry: StaticDataRegistry,
) -> None:
    from fastapi.testclient import TestClient

    from src.api.actor import ACTOR_HEADER
    from src.api.app import create_app
    from src.core.event_store import EventStore

    state = _with_pending_primary(_free_agenda())
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    client = TestClient(app)
    res = client.post("/round/next", headers={ACTOR_HEADER: "p1"})
    assert res.status_code == 422
    assert "resolve the strategy card's primary first" in res.json()["detail"]


def test_status_scoring_waits_for_start_of_status_offers(registry: StaticDataRegistry) -> None:
    """T-0276 (Crown of Emphidia): a start-of-status offer resolves before objectives are scored."""
    state = GameState(
        phase=Phase.STATUS,
        speaker_id="p1",
        active_player_id="p1",
        players={"p1": PlayerState(player_id="p1")},
        status=StatusPhaseState(),
    )
    state.pending_offers = [
        PendingOffer(id="offer", player_id="p1", event="phase", moment="start", hook_seq=1)
    ]
    with pytest.raises(ValueError):
        status_phase.finish_scoring(state, registry, "p1")
    with pytest.raises(ValueError):
        status_phase.score_objective(state, registry, HexGrid(), "p1", "public", "target")

