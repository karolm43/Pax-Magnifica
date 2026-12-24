"""Akcja taktyczna — maszyna kroków i aktywacja systemu (czyste funkcje nad ``GameState``).

Etap E3 planu pełnej rozgrywki (``docs/archive/PLAN_PELNA_ROZGRYWKA.md``). Aplikacja PROWADZI
gracza przez kroki akcji taktycznej (aktywacja → ruch → space cannon → walka kosmiczna →
inwazja → produkcja), ale NIE waliduje reguł TI4: gracze grają fizycznie i wprowadzają
wynik do aplikacji (decyzja projektowa — asystent stołu, nie sędzia). Te funkcje realizują
mechaniczne operacje na stanie (połóż żeton dowodzenia, ustaw aktywny system, przejdź do
kolejnego kroku), nie egzekwując legalności.

Reguły (jako referencja TI4) spisane w ``docs/RULES.md`` 19 na podstawie AsyncTI4
(``CommandCounterHelper.addCC``, ``Tile.addCC``, ``Game.activeSystem``,
``service/tactical/``). Zero reguł z pamięci.

Funkcje są czyste: przyjmują ``GameState``, zwracają NOWY ``GameState`` (przez ``clone``),
nie mutując wejścia — spójne z Event Sourcingiem.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.core import (
    action_budget,
    active_effects,
    command_tokens,
    control,
    custodians,
    exhaust,
    ion_storm,
    objective_events,
    production,
    relic_planets,
    rules_hooks,
    timing,
    triggers,
)
from src.core.battle import space_combat_required, start_combat
from src.core.capacity import open_capacity_check, remove_forced_excess
from src.core.combat import cost_variant, player_variant
from src.core.fleet_pool import open_fleet_pool_check
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    CombatStep,
    GameState,
    InvasionPhase,
    Phase,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.invasion import advance as advance_invasion
from src.core.invasion import begin_invasion, combat_planets, is_empty_step
from src.core.planet_stats import resources_of
from src.core.production import active_grant, dual_production, producers
from src.core.registry import StaticDataRegistry
from src.core.space_cannon import open_offense
from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE, is_space_unit

# Krok ``pending_strategy``, w którym karta strategii czeka na koniec akcji taktycznej (Warfare
# TE, RULES.md 30.11) oraz klucz szkicu z nazwą kroku do wznowienia po jej zakończeniu. Nazwa
# kroku mieszka w ``timing`` (tam stoi brama czasowa, która go otwiera) - re-eksport.
STRATEGY_TACTICAL_STEP = timing.STRATEGY_TACTICAL_STEP
STRATEGY_RESUME_KEY = "resume_step"

# Kolejność kroków akcji taktycznej (okna czasowe fazy akcji — RULES.md 19).
_STEP_SEQUENCE: list[TacticalStep] = [
    TacticalStep.ACTIVATION,
    TacticalStep.MOVEMENT,
    TacticalStep.SPACE_CANNON,
    TacticalStep.SPACE_COMBAT,
    TacticalStep.INVASION,
    TacticalStep.PRODUCTION,
]


def _ensure_system(state: GameState, position: str, grid: HexGrid) -> SystemState:
    """Zwraca system ze stanu lub tworzy nowy (z ``system_id`` z grida).

    Mutuje przekazany ``state`` (zakłada się, że to już klon), zapisując system
    w ``state.systems`` gdy go nie było.
    """
    system = state.systems.get(position)
    if system is None:
        system_id = grid.system_id_at(position) if position in grid.positions else ""
        system = SystemState(position=position, system_id=system_id)
        state.systems[position] = system
    return system


def activate_system(
    state: GameState, grid: HexGrid, position: str, *, free: bool = False
) -> GameState:
    """Aktywuje system przez aktywnego gracza (fundament akcji taktycznej).

    Kładzie żeton dowodzenia aktywnego gracza w przestrzeni systemu, ustawia
    ``active_system`` i rozpoczyna maszynę kroków (``tactical_step = MOVEMENT`` —
    aktywacja sama jest krokiem zerowym, od razu przechodzimy do ruchu). Zużywa
    1 żeton z puli taktycznej gracza (``tactical_cc``), odkładając go na system
    (odpowiednik ``CommandCounterHelper.addCC`` z ``useTactic=true``).

    WALIDACJA (twarda, RULES.md 33.1): musi być aktywny gracz; gracz NIE może aktywować
    systemu z własnym żetonem dowodzenia; gracz musi mieć ≥1 żeton w puli taktycznej.
    SĘDZIA tury (RULES.md 31.7, 33.1a — jak akcja strategiczna i komponentu): tylko w fazie
    AKCJI, nie po pasie, nie w trakcie otwartego okna czasowego ani wieloetapowego primary.
    ``free=True`` (Warfare, Thunder's Edge): system jest aktywowany BEZ kładzenia żetonu i bez
    zużycia puli taktycznej - także gdy leży w nim już własny żeton; system i tak „liczy się
    jako aktywowany" (RULES.md 30.11); kontrole tury robi wtedy karta strategii.
    God-Mode (``board_edit.place_command_token``) omija tę ścieżkę (korekta bez zużycia puli).

    Raises:
        ValueError: Gdy brak aktywnego gracza, zła faza, gracz spasował, trwa okno czasowe
            / primary, system ma już własny żeton gracza, albo pula taktyczna jest pusta.
    """
    active_id = state.active_player_id
    if active_id is None:
        raise ValueError("No active player - cannot activate a system.")
    if not free:
        if state.phase is not Phase.ACTION:
            raise ValueError(
                "A tactical action can only be performed during the action phase."
            )
        timing.require_ready_for_action(state)

    # R: nie można aktywować systemu z własnym żetonem dowodzenia - chyba że hook na to pozwala
    # (Il Na Viroset, RULES.md 62.23: oba żetony wracają do rezerwy, tura się kończy;
    # Luxarch Treatise (PAX): normalna akcja taktyczna, 1 żeton z puli do rezerwy, bez nowego
    # żetonu i bez końca tury).
    existing = state.systems.get(position)
    enablers: list[str] = []
    if not free and existing is not None and active_id in existing.command_tokens:
        enablers = sorted(rules_hooks.forbidden(
            rules_hooks.POINT_TACTICAL_ACTIVATE_OWN_TOKEN_NORMAL, state, active_id,
            {"position": position},
        ))
        if not enablers:
            if can_activate_own_token(state, active_id, position):
                return _activate_own_token(state, position)
            raise ValueError(
                "Cannot activate a system that already contains your command token."
            )

    # Zdolność INNEGO gracza zabrania aktywacji tego systemu (Chaos Mapping, RULES.md 62.14).
    blocked_by = next(
        (
            pid for pid in sorted(state.players)
            if pid != active_id and rules_hooks.permits(
                rules_hooks.POINT_TACTICAL_ACTIVATION_BLOCKED, state, pid,
                {"activator": active_id, "position": position},
            )
        ),
        None,
    )
    if blocked_by is not None:
        raise ValueError(
            "Another player's ability prevents you from activating this system "
            "(Chaos Mapping: an asteroid field with their ships; Artemiris: you cannot "
            "spend 2 influence)."
        )

    # R: potrzebny żeton w puli taktycznej.
    player0 = state.players.get(active_id)
    if player0 is None or (
        not free and command_tokens.pool_count(state, active_id, "tactical") <= 0
    ):
        raise ValueError("No token in the tactical pool - cannot activate a system.")
    if not free and action_budget.blocked_by_pass(state, active_id):
        raise ValueError("You have passed - you cannot perform a tactical action.")
    # Jedna akcja na turę (R_action_phase, RULES.md 30.3): aktywacja = akcja taktyczna, więc nie
    # po innej akcji (strategicznej / komponentu). Warfare TE aktywuje w ramach SWOJEJ akcji.
    if not free:
        action_budget.require_free_action(state, active_id)

    new_state = state.clone()
    triggers.fire(
        new_state, GameEvent.SYSTEM_ACTIVATED, Moment.WHEN, subject=active_id,
        ctx={"player": active_id, "position": position},
    )
    system = _ensure_system(new_state, position, grid)

    # Zużycie z puli taktycznej (gwarantowane > 0 przez walidację), potem żeton w przestrzeni
    # systemu (bez duplikatu — już sprawdzone wyżej; ``place_token`` emituje zdarzenie).
    if not free and enablers:
        # Luxarch Treatise: the token from the tactics pool is returned (no second token in the
        # system) and the relic is exhausted - the activation itself runs exactly as normal.
        command_tokens.spend_to_reinforcements(new_state, active_id, "tactical")
        exhaust.exhaust_relic(new_state, active_id, enablers[0])
    elif not free:
        command_tokens.spend_from_pool(new_state, active_id, "tactical")
    if not free and not enablers and active_id not in system.command_tokens:
        command_tokens.place_token(new_state, system, active_id)
    # RULES.md 31.7: aktywacja systemu rozpoczyna AKCJĘ TAKTYCZNĄ — liczy się jako
    # akcja tury, więc gracz będzie mógł zakończyć turę (End turn).
    if free:
        new_state.players[active_id].took_action_this_turn = True
    else:
        action_budget.register_action(new_state, active_id)

    new_state.active_system = position
    new_state.turn_active_system = position  # "the active system" until the turn ends (62.21)
    new_state.tactical_step = TacticalStep.MOVEMENT
    new_state.production_used = 0
    new_state.gravity_drive_used = False
    new_state.tempesta_used = False
    new_state.imperator_used = False
    new_state.tactical_moved = False
    new_state.tactical_none_arrived = False
    new_state.last_move = None
    new_state.invasion_resolved = False
    new_state.ion_storm_used = []
    objective_events.snapshot_tactical_start(new_state)
    new_state.control_changes = []
    new_state.production_placed = {}
    new_state.production_adjacent = {}
    triggers.fire(
        new_state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject=active_id,
        ctx={"player": active_id, "position": position},
    )
    return new_state


def can_activate_own_token(state: GameState, player_id: str, position: str) -> bool:
    """Whether the player may activate ``position`` although it holds their own token (hook
    PERMIT ``tactical.activate_own_token`` - Il Na Viroset, RULES.md 62.23)."""
    return rules_hooks.permits(
        rules_hooks.POINT_TACTICAL_ACTIVATE_OWN_TOKEN, state, player_id, {"position": position}
    )


def _activate_own_token(state: GameState, position: str) -> GameState:
    """Activation of a system with the player's own token (Il Na Viroset, RULES.md 62.23).

    A tactic token is spent as a second token in the system; both tokens go back to the
    reinforcements and the turn ends. No "when/after you activate" windows (F_mahact
    il-na-viroset 1, 1.1, 3, 4) - only the promissory-note return conditions resolve (1.2).

    Raises:
        ValueError: Same refusals as a normal activation (tactic pool, pass, action budget).
    """
    from src.core import turn_flow  # local: turn_flow imports tactical

    active_id = str(state.active_player_id)
    if command_tokens.pool_count(state, active_id, "tactical") <= 0:
        raise ValueError("No token in the tactical pool - cannot activate a system.")
    if action_budget.blocked_by_pass(state, active_id):
        raise ValueError("You have passed - you cannot perform a tactical action.")
    action_budget.require_free_action(state, active_id)
    new_state = state.clone()
    system = new_state.systems[position]
    command_tokens.spend_to_reinforcements(new_state, active_id, "tactical")
    command_tokens.remove_from_board(new_state, system, active_id)
    action_budget.register_action(new_state, active_id)
    triggers.fire(
        new_state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject=active_id,
        ctx={"player": active_id, "position": position, "own_token": True},
        hook_filter=lambda h: h.source.kind == rules_hooks.SOURCE_PROMISSORY,
    )
    triggers.fire(
        new_state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=active_id,
        ctx={"player": active_id, "ability": OWN_TOKEN_ACTIVATION, "position": position},
    )
    return turn_flow.end_turn(
        new_state, active_id, registry=rules_hooks.bound_registry(), forced=True
    )


# ``FACTION_ABILITY_USED`` ability of an own-token activation (Activity + hook modules).
OWN_TOKEN_ACTIVATION = "tactical:own_token_activation"


def _without_forced_excess(state: GameState, registry: StaticDataRegistry | None) -> GameState:
    """Nadwyżka bez wyboru w aktywnym systemie znika od razu (RULES.md 39.6 C5) - zanim bramka
    kroku zdecyduje o oknie CAPACITY. W trakcie walki / innego okna bez zmian (C3)."""
    if registry is None or state.active_system is None or state.pending_window is not None:
        return state
    return remove_forced_excess(state, registry, state.active_system)


def _check_can_leave(
    state: GameState,
    registry: StaticDataRegistry | None,
    what: str,
    *,
    require_space_combat: bool,
) -> GameState | None:
    """Wspólne blokady opuszczenia kroku / zakończenia akcji taktycznej.

    Rzuca ``ValueError``, gdy coś jest nierozstrzygnięte (okno, walka, inwazja,
    obowiązkowa walka kosmiczna). Zwraca stan z otwartym oknem CAPACITY / FLEET_POOL,
    gdy wykryto nadwyżkę (krok zostaje, gracz najpierw ją usuwa), a ``None``, gdy
    droga wolna. ``what`` — fraza do komunikatu („the next step" / „ending the action").
    """
    triggers.require_tolls_paid(state)  # Artemiris / Omniopiares (RULES.md 62.25)
    # Produkcja innego gracza z grantu (Dirzuga Rophal) - najpierw ona (RULES.md 62.5).
    if state.active_player_id is not None:
        waiting = production.foreign_grant_reason(state, state.active_player_id)
        if waiting is not None:
            raise ValueError(waiting)
    # Nie wolno opuścić kroku, dopóki trwa okno Space Cannon (gracze jeszcze strzelają /
    # przypisują straty — RULES.md 38): inaczej kroki „uciekałyby" sprzed rozstrzygnięcia.
    window = state.pending_window
    # Limit pojemności (RULES.md 39.6): nadwyżkę trzeba usunąć, zanim akcja pójdzie dalej.
    if window is not None and window.window_type is WindowType.CAPACITY:
        raise ValueError(f"Some units exceed capacity - remove the excess before {what}.")
    if window is not None and window.window_type is WindowType.FLEET_POOL:
        raise ValueError(f"Some ships exceed the fleet pool - remove the excess before {what}.")
    if window is not None and window.window_type is WindowType.SPACE_CANNON:
        raise ValueError(f"Space Cannon is still being resolved - finish it before {what}.")
    # Decyzje graczy (oferty technologii i zdolności - RULES.md 56) trzeba rozstrzygnąć wcześniej.
    if window is not None and window.window_type is WindowType.REACTION:
        raise ValueError(f"Players still have decisions to make - resolve them before {what}.")
    # Walka (RULES.md 39): trwającej nie wolno porzucić; walka kosmiczna jest obowiązkowa,
    # gdy dwóch graczy ma statki w aktywnym systemie (W2).
    combat = state.active_combat
    if combat is not None and combat.step is not CombatStep.DONE:
        raise ValueError(f"A combat is in progress - finish it before {what}.")
    # Inwazja (RULES.md 40): z kroku INVASION wychodzi się dopiero po rozstrzygnięciu
    # (ESTABLISH = wszystko załatwione, zostaje tylko zamknięcie).
    invasion = state.invasion
    if (
        state.tactical_step is TacticalStep.INVASION
        and invasion is not None
        and invasion.phase is not InvasionPhase.ESTABLISH
    ):
        raise ValueError(f"The invasion is in progress - finish it before {what}.")
    # Eksploracja (RULES.md 46): karta musi zostać rozstrzygnięta, zanim akcja pójdzie dalej.
    if state.exploration is not None:
        raise ValueError(f"Exploration is in progress - finish it before {what}.")
    if require_space_combat and space_combat_required(state):
        raise ValueError(
            "Two players have ships in the active system - resolve the space combat first."
        )
    # 39.6 C3: przed przejściem dalej (np. przed Space Cannon / walką, gdy nosiciel zginął)
    # wykryta nadwyżka otwiera okno CAPACITY — krok zostaje, gracz najpierw usuwa nadmiar.
    if registry is not None and state.active_system is not None and window is None:
        checked = open_capacity_check(state, registry, state.active_system)
        if checked.pending_window is not None:
            return checked
    # Fleet pool (RULES.md 42): ruch/produkcja/umieszczenie WOLNO wykonać ponad pulę, ale
    # nadwyżkę statków trzeba zwrócić do rezerwy, zanim akcja pójdzie dalej.
    if state.active_system is not None and window is None:
        pooled = open_fleet_pool_check(state, state.active_system)
        if pooled.pending_window is not None:
            return pooled
    return None


def end_action(state: GameState, registry: StaticDataRegistry | None = None) -> GameState:
    """Walidowane zakończenie akcji taktycznej z dowolnego kroku (przycisk „End action").

    W przeciwieństwie do ``end_tactical_action`` (surowe czyszczenie, używane przez
    ``next_step`` i God-Mode) NIE pozwala porzucić nierozstrzygniętych spraw: trwającej
    walki, okna Space Cannon / pojemności / puli floty, niedokończonej inwazji ani
    obowiązkowej walki kosmicznej (gdy dwóch graczy ma statki w aktywnym systemie, a
    krok walki jeszcze nie minął). Pominięcie ruchu / inwazji / produkcji jest legalne.
    """
    if state.tactical_step is None:
        return state.clone()
    # Protective pause (RULES.md 54.10, T-0400): ending the action leaves the Movement
    # step (and its trace) - the ships-moved window (Sardakk hero, Stymie) waits it out.
    timing.require_no_reaction_pause(state)
    combat_pending = _STEP_SEQUENCE.index(state.tactical_step) <= _STEP_SEQUENCE.index(
        TacticalStep.SPACE_COMBAT
    )
    state = _without_forced_excess(state, registry)
    blocked = _check_can_leave(
        state, registry, "ending the action", require_space_combat=combat_pending
    )
    if blocked is not None:
        return blocked
    return end_tactical_action(state)


def next_step(state: GameState, registry: StaticDataRegistry | None = None) -> GameState:
    """Przechodzi do następnego kroku akcji taktycznej.

    Po ostatnim kroku (``PRODUCTION``) kończy akcję taktyczną (czyści krok i aktywny
    system — patrz ``end_tactical_action``). Gdy akcja nie trwa (``tactical_step`` jest
    None) — bez zmian.
    """
    if state.tactical_step is None:
        return state.clone()
    # Protective pause (RULES.md 54.10, T-0400): leaving a step closes the windows that
    # step owns - ships moved (Movement), a planet just gained (trace cleared at the end
    # of the action). The step waits while a pause stands.
    timing.require_no_reaction_pause(state)
    state = _without_forced_excess(state, registry)
    blocked = _check_can_leave(
        state,
        registry,
        "the next step",
        require_space_combat=state.tactical_step is TacticalStep.SPACE_COMBAT,
    )
    if blocked is not None or state.tactical_step is None:
        return blocked if blocked is not None else state.clone()
    idx = _STEP_SEQUENCE.index(state.tactical_step)
    if idx >= len(_STEP_SEQUENCE) - 1:
        return end_tactical_action(state)
    new_state = state.clone()
    if state.tactical_step is TacticalStep.MOVEMENT:
        ion_storm.flip_used(new_state)  # koniec kroku Move Ships
    if (
        state.tactical_step is TacticalStep.INVASION
        and state.invasion is None
        and not state.invasion_resolved
    ):
        # Empty Invasion step (nothing to bombard or land): "during this invasion" card
        # effects (Blitz, Bunker, Disable - Duration.INVASION) end with the step (RULES.md
        # 19.1, 40.2); there is no invasion object to fire INVASION/END.
        active_effects.expire(new_state, Duration.INVASION)
    new_state.tactical_step = _STEP_SEQUENCE[idx + 1]
    new_state.active_combat = None  # zakończona walka zostaje za nami
    new_state.invasion = None
    new_state.exploration = None
    return new_state


def _step_is_empty(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, step: TacticalStep
) -> bool:
    """Czy w kroku nie ma nic do rozstrzygnięcia (wtedy ``advance_skipping_empty`` go pomija).

    SPACE_CANNON / SPACE_COMBAT / INVASION / PRODUCTION: patrz komentarze niżej. Kroki
    ACTIVATION i MOVEMENT nigdy nie są puste (ruch zawsze jest opcją gracza).
    """
    player_id = state.active_player_id
    if step is TacticalStep.SPACE_COMBAT:
        return not space_combat_required(state)
    if step is TacticalStep.INVASION:
        if state.active_system is None or player_id is None or state.invasion_resolved:
            return True
        # Chwilowy InvasionState w próbce: hooki liczące „tę inwazję” (Matriarch, Hel-Titan,
        # Bombardment) widzą to samo co begin_invasion (RULES.md 40.2).
        return is_empty_step(state, registry, grid)
    if step is TacticalStep.PRODUCTION:
        if player_id is None or state.active_system is None:
            return True
        return (
            not producers(state, registry, player_id, state.active_system)
            and active_grant(state, player_id) is None
        )
    return False


def advance_skipping_empty(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """``next_step`` + automatyczne pominięcie kroków, w których nic się nie dzieje.

    Wejście w SPACE_CANNON otwiera okno offense (jeśli ktoś strzela — zostajemy w kroku);
    SPACE_COMBAT bez dwóch flot, INVASION bez lądowania/bombardowania i PRODUCTION bez
    producentów są pomijane od razu. Empty Space Cannon Offense / Invasion steps still raise
    their start window (Emergency Repairs; INVASION/START - Disable, Blitz, Bunker) through
    the generic pause path: the step is kept when ``reaction_pause.sync`` would open a pause
    that holds, otherwise skipped silently (RULES.md 19.1, 40.2; R_tactical_action notes/1).
    Gdy pominięty zostaje ostatni krok, akcja się kończy.
    Zatrzymuje się, gdy krok się nie zmienił (okno CAPACITY / FLEET_POOL, blokada).
    """
    from src.core import reaction_pause  # lokalnie: reaction_pause -> reaction_cards -> hooki

    previous = state.tactical_step
    current = next_step(state, registry)
    while current.tactical_step is not None:
        step = current.tactical_step
        if step is previous:
            # krok się nie zmienił (okno CAPACITY / FLEET_POOL) — nic nie pomijamy
            return current
        if step is TacticalStep.SPACE_CANNON:
            current = open_offense(current, grid, registry)
            if current.pending_window is not None:
                return current
            if reaction_pause.would_pause_stay(current, registry):
                return current
        elif not _step_is_empty(current, grid, registry, step):
            return current
        elif step is TacticalStep.INVASION and reaction_pause.would_pause_stay(current, registry):
            return current
        previous = step
        current = next_step(current, registry)
    return current


def skipping_movement_ends_action(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> bool:
    """Whether "next step" from Move Ships, with nothing moved, ends the whole action.

    A dry run of ``advance_skipping_empty`` (it works on clones, ``state`` is not touched), so
    the text of the skip button follows the same rule as the button itself.

    web-data asks with the VIEWER's projected state. A reaction hidden from that player may
    therefore still open a window after "End action without moving": naming it beforehand would
    reveal hidden cards (accepted by the orchestrator, T-0879).
    """
    if state.tactical_step is not TacticalStep.MOVEMENT or state.tactical_moved:
        return False
    try:
        return advance_skipping_empty(state, grid, registry).tactical_step is None
    except ValueError:  # an open window or pause holds the step for now
        return False


def auto_open_step(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> tuple[GameState, str] | None:
    """Opens the current step's window right on entry (RULES.md 19.1) - no "Start X" click.

    SPACE_COMBAT with a mandatory combat starts the space combat; INVASION with something to
    bombard or land begins the invasion. Returns ``(new_state, label)`` (the label names the
    step for the history / Activity feed: ``battle:start:space`` / ``invasion:begin``) or
    ``None`` when there is nothing to open, or it cannot open yet (open timing window, reaction
    pause) - the player then starts it by hand once the blocker is gone.
    """
    if state.pending_window is not None or state.reaction_pause is not None:
        return None
    if state.held_play is not None:
        return None
    step = state.tactical_step
    try:
        if (
            step is TacticalStep.SPACE_COMBAT
            and state.active_combat is None
            and space_combat_required(state)
        ):
            return start_combat(state, grid, registry, None), "battle:start:space"
        if step is TacticalStep.INVASION and state.invasion is None and not state.invasion_resolved:
            begun = begin_invasion(state, grid, registry)
            if begun.invasion is None:
                return None
            return begun, "invasion:begin"
    except ValueError:
        return None
    return None


def advance_guided(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> tuple[GameState, str]:
    """"Next step" as the UI and bots use it: ``advance_skipping_empty`` + ``auto_open_step``.

    Returns the new state and the history label: ``battle:start:space`` / ``invasion:begin``
    when the entered step opened its window (the Activity feed names the event), otherwise
    ``tactical:step``. One step, one settle - identical for the HTTP route and the bot engine.
    """
    advanced = advance_skipping_empty(state, grid, registry)
    opened = auto_open_step(advanced, grid, registry)
    return opened if opened is not None else (advanced, "tactical:step")


def decline_invasion(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """"Skip invasion": the active player bombards nothing and lands nothing (RULES.md 19.1).

    Bombardment and committing ground forces are both optional, so an auto-opened invasion can be
    closed without doing anything: Bombardment -> Commit (nothing) -> Establish -> closed. Not
    allowed once something was committed, or when ground combat must still happen (contested
    planet, I7a) - the regular invasion steps resolve those.

    Raises:
        ValueError: No invasion in progress, or the invasion cannot be declined any more.
    """
    inv = state.invasion
    if inv is None or inv.source:
        raise ValueError("There is no invasion to skip.")
    # GROUND_COMBAT with nothing mandatory = only optional combats (coexistence): skippable.
    optional_only = (
        inv.phase is InvasionPhase.GROUND_COMBAT and not combat_planets(state, registry)
    )
    if inv.committed or not (optional_only or inv.phase in (
        InvasionPhase.BOMBARDMENT, InvasionPhase.COMMIT, InvasionPhase.ESTABLISH
    )):
        raise ValueError("Ground forces are already committed - finish the invasion.")
    current = state
    if inv.custodians_payment is not None:  # abandoned landing: refund (RULES.md 52)
        current = state.clone()
        custodians.return_token(current)
    for _ in range(len(InvasionPhase) + 1):
        if current.invasion is None:
            return current
        if current.invasion.phase not in (
            InvasionPhase.BOMBARDMENT, InvasionPhase.COMMIT, InvasionPhase.ESTABLISH
        ) and not (
            current.invasion.phase is InvasionPhase.GROUND_COMBAT
            and not combat_planets(current, registry)
        ):
            raise ValueError(
                "Ground combat must still be fought on a contested planet - "
                "the invasion cannot be skipped."
            )
        current = advance_invasion(current, grid, registry)
    raise ValueError("The invasion could not be skipped.")


def set_step(state: GameState, step: TacticalStep) -> GameState:
    """Ustawia konkretny krok akcji taktycznej (skok do kroku — np. z UI).

    Przydatne, gdy operator chce wrócić/przeskoczyć (np. pominąć walkę). Zero reguł.
    """
    new_state = state.clone()
    if state.tactical_step is TacticalStep.MOVEMENT and step is not TacticalStep.MOVEMENT:
        ion_storm.flip_used(new_state)
    new_state.tactical_step = step
    custodians.return_token(new_state)
    new_state.invasion = None
    new_state.exploration = None
    return new_state


def end_tactical_action(state: GameState) -> GameState:
    """Kończy bieżącą akcję taktyczną: czyści ``active_system`` i ``tactical_step``.

    NIE zdejmuje żetonu dowodzenia z systemu (żeton zostaje — tak jak na stole).
    Tura gracza idzie dalej przez ``turn_flow.end_turn`` (osobna akcja).
    """
    new_state = state.clone()
    new_state.active_system = None
    if state.tactical_step is TacticalStep.MOVEMENT:
        ion_storm.flip_used(new_state)
    new_state.tactical_step = None
    if state.tactical_step is TacticalStep.INVASION and state.invasion is None:
        active_effects.expire(new_state, Duration.INVASION)
    new_state.production_used = 0
    new_state.gravity_drive_used = False
    new_state.tempesta_used = False
    new_state.imperator_used = False
    new_state.tactical_moved = False
    new_state.tactical_none_arrived = False
    new_state.last_move = None
    new_state.invasion_resolved = False
    new_state.ion_storm_used = []
    new_state.tactical_pn_owners = []
    new_state.control_changes = []
    new_state.production_placed = {}
    new_state.production_adjacent = {}
    new_state.space_cannon_log = "[]"
    new_state.active_combat = None
    if new_state.invasion is not None:
        # Inwazja urwana końcem akcji też się kończy: wygasają efekty „do końca inwazji”.
        triggers.fire(
            new_state, GameEvent.INVASION, Moment.END, subject=new_state.invasion.attacker,
            ctx={"position": new_state.invasion.position, "player": new_state.invasion.attacker},
        )
    custodians.return_token(new_state)
    new_state.invasion = None
    new_state.exploration = None
    # Produkcja z karty strategii (standalone) jest niezależna od akcji taktycznej - zostaje.
    grant_now = new_state.production_grant
    if grant_now is not None and not (grant_now.standalone or grant_now.free):
        new_state.production_grant = None
    # Akcja taktyczna wywołana kartą strategii (Warfare TE) dobiegła końca - wznów primary.
    pending = new_state.pending_strategy
    if pending is not None and pending.step == STRATEGY_TACTICAL_STEP:
        pending.step = str(pending.draft.pop(STRATEGY_RESUME_KEY, pending.step))
    # Okna Space Cannon / przypisania strat dotyczą aktywnego systemu — po zakończeniu akcji
    # nie ma już czego rozstrzygać (wentyl: operator może zakończyć akcję w trakcie okna).
    window = new_state.pending_window
    if window is not None and window.window_type in (
        WindowType.SPACE_CANNON,
        WindowType.COMBAT_ASSIGN_HITS,
        WindowType.COMBAT_RETREAT,
        WindowType.CAPACITY,
        WindowType.FLEET_POOL,
    ):
        timing.clear_windows(new_state)
    # Reakcje „po akcji taktycznej” (np. Dark Energy Tap: eksploracja żetonu frontier) idą na
    # końcu, żeby stan, który otwierają (eksploracja, oferty), nie został wyczyszczony powyżej.
    if state.active_system is not None:
        # ``gained`` = planety przejęte przez aktywnego gracza w tej akcji (Reclamation, Reclaimer).
        gained = [
            str(c["planet"]) for c in state.control_changes
            if c.get("player") == state.active_player_id and c.get("planet")
        ]
        triggers.fire(
            new_state, GameEvent.TACTICAL_ACTION, Moment.END, subject=state.active_player_id,
            ctx={"position": state.active_system, "player": state.active_player_id,
                 "gained": gained},
        )
    return new_state


def capture_planet(
    state: GameState,
    grid: HexGrid,
    position: str,
    planet: str,
    faction_key: str,
) -> GameState:
    """Przejęcie kontroli planety przez gracza (po wygranej inwazji).

    Reguła (źródło: AsyncTI4 ``UnitHolder.addControl`` — ``controlList.clear(); add()``,
    oraz ``AddPlanetService`` usuwający poprzedniego właściciela; RULES.md 21): planeta ma
    DOKŁADNIE JEDNEGO właściciela — nowy nadpisuje poprzedniego. Aplikacja NIE sprawdza
    legalności (czy gracz faktycznie wygrał inwazję) — operator potwierdza przejęcie.

    ``faction_key`` to klucz z tileUnitData (frakcja lub player_id); rozwiązywany na
    ``player_id`` jak w God-Mode (board_edit.resolve_player_id).
    """
    # Import lokalny, by uniknąć cyklu (board_edit importuje game_state, nie tactical).
    from src.core.board_edit import resolve_player_id

    new_state = state.clone()
    player_id = resolve_player_id(faction_key, new_state)
    _ensure_system(new_state, position, grid)
    # Nadpisanie właściciela (jeden kontroler planety — poprzedni traci kontrolę).
    control.set_planet_control(new_state, position, planet, player_id)
    return new_state


@dataclass(frozen=True)
class ProducibleUnit:
    """Pomoc produkcji dla jednego typu jednostki gracza (koszt z UnitDef)."""

    base_type: str
    async_id: str
    unit_id: str
    name: str
    cost: float
    # Ile sztuk powstaje za jedną produkcję (fighter/piechota = 2 za koszt).
    units_per_cost: int
    # Gdzie jednostka ląduje: "space" (statek) albo "planet" (siła naziemna /
    # struktura). Panel produkcji decyduje, czy stawiać w przestrzeni, czy na
    # planecie (RULES.md 26) — źródło: ``unit_catalog.placement_of``.
    placement: str
    # CAPACITY wariantu jednostki (Bellum Gloriosum liczy z niej ładunek poza limitem).
    capacity: int = 0


@dataclass(frozen=True)
class ProductionHelp:
    """Pomoc liczbowa kroku produkcji: dostępne zasoby + koszty jednostek."""

    player_id: str
    available_resources: int
    units: list[ProducibleUnit]


# Jednostki produkowane „podwójnie" (2 sztuki za pojedynczy koszt) — reguła TI4
# (fighter, infantry). Źródło: LRR „Producing Units"; standardowa reguła, dane kosztu
# z UnitDef. Jedno źródło: ``production._DUAL`` (RULES.md 22).
_DUAL_PRODUCTION: frozenset[str] = production._DUAL


def _controlled_resources(
    state: GameState, player_id: str, registry: StaticDataRegistry
) -> int:
    """Suma ``resources`` planet kontrolowanych przez gracza (z rejestru).

    Liczy też pseudo-planety reliktów (The Triad). ŚWIADOMIE BEZ filtra gotowości
    (``ready_only=False``): to podpowiedź "ile gracz ma łącznie", tak jak planety
    kontrolowane, a nie lista do wydania - budżet produkcji używa ``ready_only=True``.
    """
    total = sum(relic_planets.values(
        state, registry, player_id, spendable_only=True
    ).values())
    for system in state.systems.values():
        for planet_id, owner in system.planet_owners.items():
            if owner != player_id:
                continue
            total += resources_of(state, registry, planet_id)
    return total


def production_help(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
) -> ProductionHelp:
    """Pomoc liczbowa produkcji: dostępne zasoby gracza + koszt jego jednostek.

    NIE waliduje limitów produkcji ani kosztu (gracz stawia jednostki God-Mode). To
    tylko podpowiedź: ile zasobów daje kontrola planet (``resources``) oraz koszt
    każdej jednostki, jaką gracz może produkować (wariant frakcyjny/ulepszony wg
    posiadanych technologii — ``combat.resolve_unit_variant``). Reguła: RULES.md 22.
    """
    player = state.players.get(player_id)
    available = _controlled_resources(state, player_id, registry)
    dual = dual_production(state, player_id)  # Regulated Conscription: 1 sztuka za koszt
    units: list[ProducibleUnit] = []
    for base_type in sorted(ASYNC_ID_BY_BASE_TYPE):
        # Struktury (dok/PDS) nie są produkowane w kroku produkcji przez koszt —
        # pomijamy te bez kosztu (brak ``cost`` w danych).
        unit = player_variant(registry, player, base_type)
        # Q-1: the listed cost (and whether the unit is listed at all) stays at HEAD -
        # the cost of the unit under the breakthrough card (see combat.cost_variant).
        cost_unit = cost_variant(registry, player, base_type)
        if unit is None or cost_unit is None or cost_unit.cost is None:
            continue
        units.append(
            ProducibleUnit(
                base_type=base_type,
                async_id=ASYNC_ID_BY_BASE_TYPE[base_type],
                unit_id=unit.id,
                name=unit.name,
                # Cena JEDNEJ produkcji: dane trzymają koszt per sztuka (0.5), a para
                # fighter/infantry kosztuje 1 (R_cost: dwie ikony = dwie sztuki za koszt).
                cost=cost_unit.cost * (2 if base_type in _DUAL_PRODUCTION else 1),
                units_per_cost=2 if base_type in _DUAL_PRODUCTION and dual else 1,
                placement="space" if is_space_unit(base_type) else "planet",
                capacity=int(unit.capacity_value or 0),
            )
        )
    return ProductionHelp(
        player_id=player_id,
        available_resources=available,
        units=units,
    )
