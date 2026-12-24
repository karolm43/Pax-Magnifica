"""Rozliczenie po każdym kroku gry — reguły stosowane do WYNIKU dowolnej akcji. Czyste.

Wcześniej ta sekwencja leżała w ``api/state_service.replace_state``. Przeniesiona do ``core/``,
żeby bot (``src/engine``) symulował dokładnie to, co dzieje się po commicie na serwerze
(RULES.md 65.1): koniec gry po progu VP z dowolnego źródła, Wormhole Nexus, limity
pojemności/puli floty (RULES.md 42), odblokowania liderów (61.1), pauza ochronna (54.10)
i zegar szachowy (58).
"""

from __future__ import annotations

from src.core import (
    agenda_riders,
    asks,
    battle,
    capacity,
    capture,
    chronicle_log,
    combat_auto_assign,
    control,
    cooperative,
    destruction,
    economy,
    elimination,
    exploration,
    game_clock,
    game_end,
    leaders,
    limits,
    nexus,
    oceans,
    queued_plays,
    reaction_pause,
    reaction_prefs,
    triggers,
    turn_flow,
    unit_ops,
)
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry

# Etykiety kroków, po których NIE wymuszamy limitów: God-Mode (celowo omija walidację),
# ręczna edycja planszy, zegar, setup i techniczne nadpisania stanu.
LIMITS_EXEMPT_LABELS = (
    "god-mode",
    "initial",
    "replace",
    "player-undo",  # Undo gracza przywraca migawkę, która już przeszła te kontrole
    "setup:",
    "clock:",
    "space:",
    "planet:",
    "edit:",
    "move-units",
    "cc:",
)


def settle_step(
    state: GameState,
    registry: StaticDataRegistry,
    now: float,
    label: str,
    *,
    before: GameState | None = None,
) -> GameState:
    """Zwraca stan po regułach „po każdym kroku” (wejście nie jest mutowane).

    ``label`` = etykieta kroku (jak w historii); etykiety z ``LIMITS_EXEMPT_LABELS`` pomijają
    limity, liderów i pauzę reakcji. ``now`` = zegar serwera (wstrzykiwany, nigdy ``time``).
    ``before`` = stan sprzed kroku — dopisuje skutki kroku do kroniki partii (osiągnięcia).
    """
    # Wormhole Nexus odwraca się na stronę aktywną, gdy pojawi się w nim jednostka/kontrola.
    after = game_end.apply_victory(nexus.activate_nexus(state.clone()))
    if before is not None and after.round_number != before.round_number:
        # A new round starts: requests of the previous round no longer bound the bot generator
        # (RULES.md 65.9). Entries created during the new round's own events keep their round.
        asks.clear_round(after)
    # Deklaracje pasu „do końca tury/rundy/agendy”, których czas minął (RULES.md 54.12).
    reaction_prefs.prune(after)
    cooperative.prune_watch(after)
    # Cooperative boosts last only until the game moves on (RULES.md 54.15).
    cooperative.prune(before, after, label)
    # A required choice whose options a later effect has taken away lapses instead of blocking
    # the game (Kan Kip Rel's drawn cards discarded; triggers.drop_unanswerable_offers).
    triggers.drop_unanswerable_offers(after)
    if not label.startswith(LIMITS_EXEMPT_LABELS):
        after = _apply_rules(after, registry, now)
        after = _resume_exploration(after, registry, now)
        _settle_pending_riders(after, registry)
        # T-0863 (R31.10): a held end-of-turn window whose last parked decision was answered
        # outside a window hands over here; then the window AUTO-OPENS after the last action
        # (or a pass) when an end-of-turn option exists - before the phase auto-advance, so
        # the last player's held window blocks it (``turn_is_over`` is False while held).
        turn_flow.complete_turn_handover(after, registry)
        after = turn_flow.maybe_open_turn_end_window(after, registry)
        after = _auto_advance(after, registry, now)
    if before is not None:
        chronicle_log.record_step(before, after, label)
    return game_clock.settle(after, now)


def _apply_rules(after: GameState, registry: StaticDataRegistry, now: float) -> GameState:
    """The post-step rules of a committed move (limits, elimination, pauses, combat). MUTATES."""
    unit_ops.sweep_intruders(after)  # Sundered: Ahk Creuxx (RULES.md 62.28)
    # Space stations: ships are what controls a station, and a station is granted AFTER the
    # intruders of a step are gone (R_space_stations notes 2-4, RULES.md 23).
    control.sync_station_control(after, registry)
    # Blokada doku przechwytującego oddaje właścicielowi jego jednostki od razu (RULES.md 61.5).
    after = capture.release_blockaded(after)
    # Nadwyżka po DOWOLNYM efekcie otwiera okno usunięcia (RULES.md 42).
    after = limits.enforce_limits(after, registry)
    # Elimination is immediate in every phase (R_elimination 1, RULES.md 66.2).
    after = elimination.settle(after, registry)
    # A paused destruction whose offer went away without an answer (its owner eliminated,
    # a phase skip) is applied here: no "after an answer" path would ever come
    # (``core/destruction.settle``, T-0226 parts b/c/d).
    released = destruction.settle(after, registry)
    if released is not after:
        after = limits.enforce_limits(released, registry)
        leaders.refresh_unlocks(after, registry)
        reaction_pause.sync(after, registry, now)
    oceans.sync(after)  # Oceanbound: coexisting planets vs ocean cards (RULES.md 62.26)
    leaders.refresh_unlocks(after, registry)
    # Queued plays of an ended protective pause resolve in rule order (RULES.md 54.17): drain
    # resolves them one at a time, re-syncing between resolutions, and stops as soon as a pause
    # or a Sabotage hold stands open - so a queued play can never be stranded behind the step
    # its pause was protecting when sync quick-closes or opens nothing.
    after = queued_plays.drain(after, registry, now)
    # Walka wstrzymana po Sustain Damage rusza, gdy nie ma pauzy (RULES.md 54.10); dalszy
    # przebieg (koniec walki, Salvage) może otworzyć kolejną pauzę i zmienić limity.
    resumed = battle.release_sustain_hold(after, registry)
    if resumed is not after:
        after = limits.enforce_limits(resumed, registry)
        leaders.refresh_unlocks(after, registry)
        reaction_pause.sync(after, registry, now)
    # Optional auto-assignment of combat hits (RULES.md 54.14): the normal assignment path, so
    # SUSTAIN DAMAGE windows and the protective pause behave as after a manual assignment.
    assigned = combat_auto_assign.settle(after, registry)
    if assigned is not after:
        after = limits.enforce_limits(assigned, registry)
        leaders.refresh_unlocks(after, registry)
        reaction_pause.sync(after, registry, now)
        resumed = battle.release_sustain_hold(after, registry)
        if resumed is not after:
            after = limits.enforce_limits(resumed, registry)
            reaction_pause.sync(after, registry, now)
    # A combat parked on player decisions (TRIGGERS) goes on once nothing is pending: the
    # offer that parked it can lapse or be set aside without an answer (T-0028).
    parked = battle.resume_parked(after, registry)
    if parked is not after:
        after = limits.enforce_limits(parked, registry)
        leaders.refresh_unlocks(after, registry)
        reaction_pause.sync(after, registry, now)
    # The commodity value is a maximum (R_commodities/rules-reference/2): a value lowered by
    # any earlier effect in this step - a law repealed or blanked (Law's Order), a relic or a
    # station lost - returns the excess at once and does NOT restore it when the value rises
    # again (C_relics/dynamis-core/1; user decision 2026-12-09). One row for every player.
    economy.settle_commodities(after)
    return after


def _resume_exploration(
    after: GameState, registry: StaticDataRegistry, now: float
) -> GameState:
    """Goes on with an exploration that waited for something else (RULES.md 46, T-0906).

    The ONE resume point: a production grant, a limit window (answered or closed by the host)
    or an offer may hold the next card back, and whichever step ends the last of them lands
    here - also the step that resolved the card before.

    One card at a time: the post-step rules and the capacity check run between two cards, and
    whatever a card opens stops the loop (``ready_to_resume`` is asked again). Every pass
    resolves the revealed card or takes one from the queue; a pass that changed nothing ends it.
    So does a winner: nothing more is explored once the game is over.
    """
    while after.winner_id is None and exploration.ready_to_resume(after, registry):
        ex = after.exploration
        assert ex is not None
        if ex.current is not None or ex.queue or ex.frontier_queue:
            # ``enforce_limits`` leaves capacity alone during an exploration; the excess of the
            # production or card before must be gone before the next card is revealed.
            for position in limits.systems_over_limit(after, registry):
                after = capacity.open_capacity_check(after, registry, position)
                if not exploration.ready_to_resume(after, registry):
                    return after
        waiting = after.exploration
        after = game_end.apply_victory(nexus.activate_nexus(exploration.resume(after, registry)))
        triggers.drop_unanswerable_offers(after)
        after = _apply_rules(after, registry, now)
        if after.exploration == waiting:
            break
    return after


def _settle_pending_riders(after: GameState, registry: StaticDataRegistry) -> None:
    """Settles riders queued behind an agenda once nothing is open (R51, R_agenda_phase 58).

    An agenda outcome holds its riders until its own decisions are answered (MUTATES); this
    central post-step chokepoint lets them resolve as usual when no decision, window or hand
    limit remains. A chooser with 2+ successful riders keeps its pending order until
    ``agenda_riders.choose``.
    """
    agenda = after.agenda
    if agenda is None or not agenda.pending_riders:
        return
    if turn_flow.agenda_decisions_reason(after) is not None:
        return
    agenda_riders.settle_available(after, registry)


def _auto_advance(after: GameState, registry: StaticDataRegistry, now: float) -> GameState:
    """Automatic phase advance (user decision 2026-12-09): at most ONE transition per settle.

    When nothing is pending the phase closes by itself, exactly as if the speaker announced it
    (``phase_flow.auto_advance``). The new phase's start-of-phase windows and offers open FIRST
    (``_apply_rules``) and the next transition waits for them to be answered - so a settle never
    takes two phases at once (rulings conflict 3).
    """
    from src.core import phase_flow  # local: phase_flow pulls the whole flow graph

    if not phase_flow.ready_to_auto_advance(after):
        return after
    advanced = phase_flow.auto_advance(after, registry)
    # Same tail a committed transition used to get through ``settle_step``: a start-of-phase
    # offer whose options a trigger already took away lapses instead of blocking the table.
    triggers.drop_unanswerable_offers(advanced)
    return _apply_rules(advanced, registry, now)
