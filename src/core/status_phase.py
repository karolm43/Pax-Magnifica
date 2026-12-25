"""Faza statusu — 8 kroków wg R_status_phase (RULES.md 41). Czyste funkcje ``state -> state``.

Kroki LRR i ich realizacja:

1. Score Objectives — INTERAKCJA: gracze po kolei (initiative order) zdobywają do jednego
   celu publicznego i jednego tajnego (``score_objective`` / ``finish_scoring``).
2. Reveal Public Objective — the SPEAKER reveals the next objective (``reveal``, T-0944); gdy
   nie ma zakrytych celów, gra kończy się (zwycięzca: najwięcej VP, remis → inicjatywa).
3. Draw Action Cards — AUTOMAT: każdy dobiera jedną kartę akcji (przy braku kart: najpierw
   gracze o NAJNIŻSZYM priorytecie, potem przetasowanie talii odrzuconych).
4. Remove Command Tokens — AUTOMAT: żetony z planszy wracają do rezerwy (``cc_reinf``).
5. Gain and Redistribute — INTERAKCJA (równoległa): +2 żetony z rezerwy, rozdział
   strategy/tactic/fleet (``redistribute``); kolizje rozstrzyga initiative order.
6. Ready Cards — AUTOMAT po kroku 5: planety, technologie, liderzy, karty strategii gotowe.
7. Repair Units — AUTOMAT: wszystkie uszkodzone jednostki naprawione.
8. Return Strategy Cards — mówca (``finish_status``): karty wracają do puli, potem agenda
   (gdy zdjęto żeton Custodians) albo nowa runda.

``GameState.status`` trzyma stan pod-kroków; ``None`` = faza nie została zainicjowana
(np. wejście God-Mode) — wtedy zachowuje się starą ścieżką ``turn_flow``.
"""

from __future__ import annotations

from collections.abc import Mapping

from src.core import (
    action_budget,
    card_draw,
    chronicle,
    command_tokens,
    exhaust,
    fleet_pool,
    hand_limit,
    initiative_zero,
    objectives,
    rules_hooks,
    strategy_phase,
    timing,
    triggers,
    turn_flow,
)
from src.core.damage import repair_all
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    AgendaPhaseState,
    GameState,
    Phase,
    StatusPhaseState,
    StatusStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.objective_payment import ObjectivePayment
from src.core.registry import StaticDataRegistry

# R_status_phase, krok 5: „Each player gains two command tokens".
COMMAND_TOKENS_GAINED = 2

# "May draw a relic instead of scoring a public objective" (PAX Minister of Antiquities): asked of
# the scoring player, the card registers the PERMIT. The point lives here, next to its reader, so
# core never names a component and the agenda layer decides who may use it.
SCORE_RELIC_INSTEAD = "objectives.relic_instead_of_score"

# "Instead of players drawing randomly, the owner looks at players + 1 cards, keeps two and gives
# one to each other player" (PAX Minister of Policy): the step 3 deal is offered to the card layer
# as an internal mandatory decision. An answer pauses steps 4-5 until the card calls
# ``finish_after_action_card_deal``. The name lives here, next to its reader, like the point above.
ACTION_CARD_DEAL = "status:action_card_deal"

# Where steps 2-3 stand. A save older than T-0944 waits for the action card deal in
# ``SCORE_OBJECTIVES``.
_BEFORE_TOKENS = (StatusStep.SCORE_OBJECTIVES, StatusStep.REVEAL_OBJECTIVE)


# --- Dostęp / walidacja -------------------------------------------------------------------


def _require_status(state: GameState, step: StatusStep) -> StatusPhaseState:
    """Waliduje: faza STATUS, gra trwa, stan statusu zainicjowany i na kroku ``step``."""
    if state.winner_id is not None:
        raise ValueError("The game has ended.")
    if state.phase is not Phase.STATUS:
        raise ValueError("This action is only available in the status phase.")
    if state.status is None:
        raise ValueError("The status phase has not been initialised.")
    if state.status.step is not step:
        raise ValueError(
            f"Wrong status step (now: {state.status.step.value}, expected: {step.value})."
        )
    return state.status


# Events whose offers belong to the status phase's OPENING (start-of-status abilities such as
# PAX Crown of Emphidia on PHASE/START, and the step announcements). Those resolve before step 1.
_STATUS_OPENING_EVENTS = (GameEvent.PHASE.value, GameEvent.STATUS_STEP.value)


def _require_start_of_status_resolved(state: GameState) -> None:
    """The status phase's opening window must be answered before step 1 scoring starts.

    R_abilities: windows resolve in order - an "at the start of the status phase" ability (Crown
    of Emphidia) comes before "score objectives". Offers raised DURING scoring (Magmus, Pillage)
    are not opening offers and do not block the same player's second objective (T-0276).

    Raises:
        ValueError: An opening offer is still waiting.
    """
    waiting = [o for o in state.pending_offers if o.event in _STATUS_OPENING_EVENTS]
    if waiting:
        raise ValueError(
            f"Waiting for {waiting[0].player_id} to resolve {waiting[0].label} first."
        )


def _initiative(state: GameState) -> list[str]:
    """Kolejność graczy wg inicjatywy kart (jak w akcji); bez karty → na końcu."""
    return turn_flow.initiative_order(state)


# LRR status phase steps (R_status_phase) - ``ctx["step"]`` of the ``STATUS_STEP`` event.
STATUS_STEP_NAMES: dict[int, str] = {
    1: "score_objectives",
    2: "reveal_public_objective",
    3: "draw_action_cards",
    4: "remove_command_tokens",
    5: "gain_command_tokens",
    6: "ready_cards",
    7: "repair_units",
    8: "return_strategy_cards",
}


def announce_step(state: GameState, number: int) -> None:
    """Timing event: status phase step ``number`` begins (``STATUS_STEP``/WHEN; Versatile,
    Cybernetic Enhancements - RULES.md 54). MUTATES ``state``."""
    triggers.fire(state, GameEvent.STATUS_STEP, Moment.WHEN,
                  ctx={"step": STATUS_STEP_NAMES[number], "number": number})


def _log(status: StatusPhaseState, step: int, label: str, **extra: object) -> None:
    status.log.append({"step": step, "label": label, **extra})


# --- Krok 1: punktowanie ------------------------------------------------------------------


def score_objective(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    player_id: str,
    kind: str,
    objective_id: str,
    payment: ObjectivePayment | None = None,
) -> GameState:
    """Aktywny gracz zdobywa cel w kroku 1: ``kind`` = ``"public"`` albo ``"secret"``.

    Limity R_objective_cards: po jednym celu publicznym i jednym tajnym na fazę statusu.
    Tylko gracz, którego kolej (``active_player_id``), może punktować.

    Raises:
        ValueError: Przy złym kroku/kolejności, przekroczeniu limitu albo celu niespełniającym
            warunków (patrz ``objectives.score_public`` / ``score_secret``).
    """
    status = _require_status(state, StatusStep.SCORE_OBJECTIVES)
    if kind == "relic":
        # PAX Minister of Antiquities: the public-objective opportunity spent on a relic (below).
        return relic_instead_of_score(state, registry, player_id)
    if player_id != state.active_player_id:
        raise ValueError(
            f"It is not {player_id}'s turn to score (active: {state.active_player_id})."
        )
    if player_id in status.done:
        raise ValueError("You have already finished scoring.")
    # Start-of-status-phase abilities (PAX Crown of Emphidia: purge for 1 VP) are offered when
    # the status phase opens and resolve BEFORE any objective is scored. Scoring may not jump
    # ahead of them (T-0276; R_abilities "windows resolve in order"). Offers raised DURING
    # scoring (Magmus, Pillage) keep their own order - they do not close this gate.
    _require_start_of_status_resolved(state)
    if kind == "public":
        if player_id in status.scored_public:
            raise ValueError("You have already scored a public objective this phase.")
        new_state = objectives.score_public(
            state, registry, grid, player_id, objective_id, payment=payment
        )
        assert new_state.status is not None
        new_state.status.scored_public.append(player_id)
    elif kind == "secret":
        if player_id in status.scored_secret:
            raise ValueError("You have already scored a secret objective this phase.")
        new_state = objectives.score_secret(
            state, registry, grid, player_id, objective_id, payment
        )
        assert new_state.status is not None
        new_state.status.scored_secret.append(player_id)
    elif kind == "plot":
        # Plots Within Plots (RULES.md 62.30): another player's secret, outside both limits.
        new_state = objectives.score_foreign_secret(
            state, registry, grid, player_id, objective_id, payment
        )
    else:
        raise ValueError(f"Unknown objective kind: {kind!r} (expected public/secret/plot).")
    assert new_state.status is not None
    _log(
        new_state.status,
        1,
        "scored",
        player=player_id,
        kind=kind,
        objective=objective_id,
    )
    return new_state


def draw_relic_instead(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    """The ONE relic-instead-of-a-public-objective draw (PERMIT ``SCORE_RELIC_INSTEAD``).

    The card layer decides who may use the alternative; core only draws through the central
    ``relics.draw_relic``. Returns the relic id (``None`` = the relic deck is empty).

    Raises:
        ValueError: The player may not draw a relic instead of scoring.
    """
    if not rules_hooks.permits(SCORE_RELIC_INSTEAD, state, player_id):
        raise ValueError("You cannot draw a relic instead of scoring a public objective.")
    from src.core import relics  # local: relics -> triggers -> the hook modules

    return relics.draw_relic(state, registry, player_id)


def relic_instead_of_score(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> GameState:
    """Krok 1: gracz dobiera relikt ZAMIAST zdobycia celu publicznego (MUTUJE klon).

    The alternative consumes this status phase's public-objective opportunity: the player is
    recorded in ``status.scored_public``, so a later public score is refused while an unscored
    secret objective may still be scored.

    Raises:
        ValueError: Wrong step/player, the public objective already scored, or no permit.
    """
    status = _require_status(state, StatusStep.SCORE_OBJECTIVES)
    if player_id != state.active_player_id:
        raise ValueError(
            f"It is not {player_id}'s turn to score (active: {state.active_player_id})."
        )
    if player_id in status.done:
        raise ValueError("You have already finished scoring.")
    if player_id in status.scored_public:
        raise ValueError("You have already scored a public objective this phase.")
    _require_start_of_status_resolved(state)
    new_state = state.clone()
    assert new_state.status is not None
    draw_relic_instead(new_state, registry, player_id)
    new_state.status.scored_public.append(player_id)
    _log(new_state.status, 1, "relic_instead_of_public", player=player_id)
    return new_state


def finish_scoring(
    state: GameState, registry: StaticDataRegistry, player_id: str | None = None
) -> GameState:
    """Gracz kończy krok 1 (punktował albo pasuje); after the last one step 2 waits for the
    speaker (``reveal``) or the game ends.

    Raises:
        ValueError: Przy złym kroku albo gdy ``player_id`` nie jest graczem, którego kolej.
    """
    status = _require_status(state, StatusStep.SCORE_OBJECTIVES)
    current = state.active_player_id
    if current is None:
        raise ValueError("No active player in the status phase.")
    if player_id is not None and player_id != current:
        raise ValueError(f"It is not {player_id}'s turn (active: {current}).")
    if current in status.done:
        # A save older than T-0944: the action-card deal waits for its owner in this step.
        raise ValueError("You have already finished scoring.")
    _require_start_of_status_resolved(state)
    new_state = state.clone()
    assert new_state.status is not None
    new_state.status.done.append(current)
    del status
    remaining = [p for p in _initiative(new_state) if p not in new_state.status.done]
    if remaining:
        new_state.active_player_id = remaining[0]
        return new_state
    return _after_scoring(new_state)


# --- Krok 2 (mówca), kroki 3–4 i początek 5 (automaty) ---------------------------------------


def _after_scoring(state: GameState) -> GameState:
    """Step 2 begins: the game ends, or the next objective waits face down for the speaker."""
    order = _initiative(state)
    chronicle.snapshot_round(state)

    # Limit rund: punktowanie ostatniej rundy jest ostatnim ruchem gry — kończymy od razu
    # po nim (bez odkrywania celu, dobierania kart itd.). Wygrywa lider VP.
    if (
        state.winner_id is None
        and state.max_rounds > 0
        and state.round_number >= state.max_rounds
        and state.status is not None
    ):
        state.winner_id = objectives.leaders_by_points(state, order)
        state.end_reason = "round_limit"
        state.status.step = StatusStep.COMPLETE
        return state

    announce_step(state, 2)
    assert state.status is not None
    status = state.status
    if not state.objectives.stage1_deck and not state.objectives.stage2_deck:
        state.winner_id = objectives.leaders_by_points(state, order)
        state.end_reason = "no_objectives"
        status.step = StatusStep.COMPLETE
        _log(status, 2, "game_end_no_objectives", winner=state.winner_id)
        return state
    status.step = StatusStep.REVEAL_OBJECTIVE
    state.active_player_id = revealer(state)
    return state


def revealer(state: GameState) -> str | None:
    """Who reveals the next public objective: the speaker (R_status_phase, step 2)."""
    return state.speaker_id or state.active_player_id


def _objective_revealed(status: StatusPhaseState) -> bool:
    return any(entry.get("label") == "revealed" for entry in status.log)


def reveal_due(state: GameState) -> bool:
    """The next public objective lies face down and waits for ``revealer``."""
    status = state.status
    return (
        status is not None
        and status.step is StatusStep.REVEAL_OBJECTIVE
        and not _objective_revealed(status)
    )


def reveal(state: GameState, registry: StaticDataRegistry, player_id: str) -> GameState:
    """Step 2: the speaker flips the next public objective; steps 3, 4 and the gain of step 5
    follow in the same commit.

    Raises:
        ValueError: Wrong step, not the speaker, already revealed, or an ability of the start
            of the step still waits. The text never names the hidden objective.
    """
    status = _require_status(state, StatusStep.REVEAL_OBJECTIVE)
    speaker = revealer(state)
    if player_id != speaker:
        raise ValueError(f"Only the speaker reveals the public objective (speaker: {speaker}).")
    if _objective_revealed(status):
        raise ValueError("The public objective is already revealed.")
    _require_start_of_status_resolved(state)
    return _reveal_and_deal(state, registry)


def _reveal_and_deal(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Steps 2 to 5 from the flip of the card on (a new state)."""
    state, revealed = objectives.reveal_next_public(state)
    assert state.status is not None and revealed is not None  # ``_after_scoring`` checked it
    status = state.status
    _log(status, 2, "revealed", objective=revealed, player=revealer(state))

    # Krok 3 — dobór kart akcji. A card may take the deal over (PAX Minister of Policy): the
    # mandatory offer for its owner pauses steps 4-5 until the card answers and calls
    # ``finish_after_action_card_deal``.
    announce_step(state, 3)
    deal = triggers.fire(
        state,
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        ctx={"ability": ACTION_CARD_DEAL, "step": STATUS_STEP_NAMES[3]},
    )
    if deal.offers:
        _log(status, 3, "action_card_deal_pending")
        return state
    return finish_after_action_card_deal(state, registry)


def finish_after_action_card_deal(
    state: GameState, registry: StaticDataRegistry, drawn: Mapping[str, int] | None = None
) -> GameState:
    """Kroki 3 (log), 4 i 5 po decyzji o kartach akcji (MUTUJE ``state``).

    The normal path calls it right after the step 3 announcement (``drawn`` = ``None``: the usual
    one card per player); the card that answered the ``ACTION_CARD_DEAL`` offer calls it with the
    cards it dealt (PAX Minister of Policy). ``registry`` may be unused; it keeps the caller's
    signature uniform.
    """
    del registry
    status = state.status
    if status is None or status.step not in _BEFORE_TOKENS:
        return state  # already finished (a repeated answer cannot run the step twice)
    order = _initiative(state)
    if drawn is None:
        drawn = _draw_action_cards(state, order)
    _log(status, 3, "drew_action_cards", drawn=dict(drawn))

    # Krok 4 — zdjęcie żetonów dowodzenia z planszy.
    announce_step(state, 4)
    returned = _remove_command_tokens(state)
    _log(status, 4, "removed_command_tokens", returned=returned)

    # Krok 5 (część automatyczna) — zdobycie dwóch żetonów z rezerwy.
    announce_step(state, 5)
    for player_id in order:
        player = state.players[player_id]
        # Punkt zaczepienia: technologie/zdolności zmieniają liczbę żetonów (Hyper Metabolism: 3).
        entitled = max(
            0,
            rules_hooks.modify(
                rules_hooks.POINT_STATUS_COMMAND_TOKENS, state, player_id, COMMAND_TOKENS_GAINED
            ),
        )
        gained = min(entitled, player.cc_reinf)
        command_tokens.take_from_reinforcements(state, player_id, gained)
        status.unassigned_cc[player_id] = gained
    _log(status, 5, "gained_command_tokens", gained=dict(status.unassigned_cc))

    status.step = StatusStep.REDISTRIBUTE
    status.done = []
    state.active_player_id = order[0] if order else state.speaker_id
    return state


def _draw_action_cards(state: GameState, order: list[str]) -> dict[str, int]:
    """Każdy gracz dobiera 1 kartę akcji; przy niedoborze najpierw najniżsi w inicjatywie.

    R_status_phase (Notes): "If there are few cards remaining in the action card deck, they will
    be dealt out first to the players lowest in initiative order. After those players have
    discarded down to their seven card hand limit, if necessary, the discard pile will be
    shuffled to form a new deck. The remaining players ... will then be dealt their action
    cards." So when the deck is empty and a player already dealt is over the hand limit, the
    remaining draws wait (``status.deferred_draws``) until they have discarded
    (``resume_draws``, called by ``hand_limit.discard_excess``).
    """
    draw_order = list(order)
    if len(state.decks.action_card_deck) < len(order):
        draw_order = list(reversed(order))
    return _deal(state, draw_order, [])


def _deal(state: GameState, draw_order: list[str], dealt: list[str]) -> dict[str, int]:
    """Deals step 3 cards to ``draw_order``; pauses before a reshuffle that must wait."""
    drawn: dict[str, int] = {}
    for index, player_id in enumerate(draw_order):
        decks = state.decks
        if not decks.action_card_deck and decks.action_card_discard and any(
            hand_limit.action_card_excess(state, pid) > 0 for pid in dealt
        ):
            assert state.status is not None
            state.status.deferred_draws = draw_order[index:]
            return drawn
        # Punkt zaczepienia: liczba dobieranych kart (Neural Motivator: 2 zamiast 1).
        wanted = max(
            1, rules_hooks.modify(rules_hooks.POINT_STATUS_ACTION_CARDS, state, player_id, 1)
        )
        # One draw of ``wanted`` cards (Scheming once - RULES.md 62.22); the deck reshuffles its
        # discard pile when empty; fewer cards = the decks ran out.
        got = card_draw.draw_action_cards(state, player_id, wanted)
        if got:
            drawn[player_id] = drawn.get(player_id, 0) + got
            dealt.append(player_id)
        if got < wanted:
            return drawn
    if state.status is not None:
        state.status.deferred_draws = []
    return drawn


def draws_pending(state: GameState) -> bool:
    """Step 3 draws still wait for players to discard down to the hand limit."""
    return state.status is not None and bool(state.status.deferred_draws)


def resume_draws(state: GameState, registry: StaticDataRegistry | None) -> GameState:
    """Deals the deferred step 3 cards once nobody dealt before the reshuffle is over the hand
    limit (R_status_phase notes), then lets step 5 finish if it waited only for them. MUTATES
    ``state`` (returns it, or the state with a fleet-pool window); no-op while someone still has
    to discard."""
    status = state.status
    if status is None or not status.deferred_draws:
        return state
    if hand_limit.players_over_limit(state):
        return state
    waiting = list(status.deferred_draws)
    status.deferred_draws = []
    drawn = _deal(state, waiting, [])
    _log(status, 3, "drew_action_cards_after_reshuffle", drawn=drawn)
    if registry is not None and not draws_pending(state):
        return advance_fleet_check(state, registry)
    return state


def _remove_command_tokens(state: GameState) -> dict[str, int]:
    """Zdejmuje żetony wszystkich graczy z systemów i zwraca je do rezerwy."""
    returned: dict[str, int] = {}
    for system in state.systems.values():
        for owner in system.command_tokens:
            if owner in state.players:
                command_tokens.return_to_reinforcements(state, owner, 1)
                returned[owner] = returned.get(owner, 0) + 1
        system.command_tokens = []
    return returned


# --- Krok 5: rozdział żetonów -------------------------------------------------------------


def fleet_excess(
    state: GameState, player_id: str, registry: StaticDataRegistry | None = None
) -> dict[str, int]:
    """Nadwyżka statków ponad fleet pool gracza w każdym systemie: ``{pozycja: ile}``.

    JEDNA reguła liczenia (RULES.md 42, ``fleet_pool.fleet_report``): statki nie-myśliwskie
    w przestrzeni, a z Fighter II także myśliwce ponad pojemność. Ładunek i jednostki na
    planetach nie liczą się. ``registry`` jest potrzebny do pojemności przy Fighter II.
    """
    excess: dict[str, int] = {}
    for position in state.systems:
        report = fleet_pool.fleet_report(state, position, player_id, registry)
        if report.excess > 0:
            excess[position] = report.excess
    return excess


def redistribute(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    tactical: int,
    fleet: int,
    strategic: int,
) -> GameState:
    """Gracz zatwierdza rozdział WSZYSTKICH swoich żetonów (łącznie z nowymi) w pulach.

    Suma musi równać się bieżącym pulom + żetonom zdobytym w kroku 5. Gdy ostatni gracz
    zatwierdzi, wykonują się kroki 6–7 i faza przechodzi w ``COMPLETE``.

    Raises:
        ValueError: Przy złym kroku, ujemnych wartościach, złej sumie albo gdy gracz już
            zatwierdził rozdział.
    """
    status = _require_status(state, StatusStep.REDISTRIBUTE)
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if player_id in status.done:
        raise ValueError("You have already confirmed your command tokens.")
    if min(tactical, fleet, strategic) < 0:
        raise ValueError("Command token pools cannot be negative.")
    available = (
        command_tokens.sheet_total(state, player_id) + status.unassigned_cc.get(player_id, 0)
    )
    if tactical + fleet + strategic != available:
        raise ValueError(
            f"You must distribute exactly {available} command tokens "
            f"(got {tactical + fleet + strategic})."
        )
    new_state = state.clone()
    assert new_state.status is not None
    command_tokens.set_pools(
        new_state, player_id, {"tactical": tactical, "fleet": fleet, "strategic": strategic}
    )
    new_state.status.unassigned_cc[player_id] = 0
    new_state.status.done.append(player_id)
    _log(
        new_state.status,
        5,
        "redistributed",
        player=player_id,
        tactical=tactical,
        fleet=fleet,
        strategic=strategic,
    )
    return advance_fleet_check(new_state, registry)


def _refresh_fleet_excess(state: GameState, registry: StaticDataRegistry) -> None:
    """Przelicza ``status.fleet_excess`` dla graczy, którzy już zatwierdzili pule."""
    assert state.status is not None
    for pid in state.status.done:
        excess = fleet_excess(state, pid, registry)
        if excess:
            state.status.fleet_excess[pid] = excess
        else:
            state.status.fleet_excess.pop(pid, None)


def advance_fleet_check(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Fleet pool po zmianie puli floty (RULES.md 42): nadwyżkę trzeba usunąć od razu.

    Dla graczy, którzy zatwierdzili rozdział (w kolejności zatwierdzania), otwiera okno
    ``FLEET_POOL`` na pierwszym systemie z nadwyżką. Gdy nadwyżek brak, a wszyscy zatwierdzili
    — kroki 6–7 (``finalize_status``). Wołane po ``redistribute`` i po zamknięciu okna puli.
    """
    if state.status is None or state.status.step is not StatusStep.REDISTRIBUTE:
        return state
    _refresh_fleet_excess(state, registry)
    if state.pending_window is not None:
        return state
    for pid in state.status.done:
        excess = state.status.fleet_excess.get(pid)
        if excess:
            position = sorted(excess)[0]
            return timing.open_window(
                state,
                WindowType.FLEET_POOL,
                [pid],
                context={"position": position, "phase": "status"},
            )
    if all(p in state.status.done for p in state.players) and not draws_pending(state):
        return finalize_status(state, registry)
    return state


def finalize_status(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Kroki 6 (Ready Cards) i 7 (Repair Units); potem czeka na mówcę (krok 8)."""
    del registry
    assert state.status is not None
    announce_step(state, 6)
    for player_id in state.players:
        exhaust.ready_all_planets(state, player_id)
        exhaust.ready_all_technologies(state, player_id)
        exhaust.ready_all_relics(state, player_id)
        exhaust.ready_all_legendaries(state, player_id)
        exhaust.ready_all_strategy_cards(state, player_id)
        exhaust.ready_breakthrough(state, player_id)
        exhaust.ready_all_leaders(state, player_id)
    # PAX Absol 81.6a (T-0189): exhausted strategy cards in the common play area ready too.
    exhaust.ready_all_pool_strategy_cards(state)
    _log(state.status, 6, "readied_cards")
    announce_step(state, 7)
    repair_all(state)
    _log(state.status, 7, "repaired_units")
    state.status.step = StatusStep.COMPLETE
    for player in state.players.values():
        player.passed = True
    # Krok 8 ogłasza mówca (RULES.md 31.4: zawsze jest aktywny gracz).
    state.active_player_id = state.speaker_id or state.active_player_id
    return state


# --- Krok 8: zwrot kart strategii i przejście dalej ---------------------------------------


def finish_status(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Krok 8: karty strategii wracają do puli, potem agenda albo nowa runda.

    R_status_phase: jeśli ktoś zdjął żeton Custodians, runda trwa dalej w fazie agendy;
    w przeciwnym razie zaczyna się nowa runda od fazy strategii. Trade goods na
    niewybranych kartach doliczamy PRZED zwrotem (jak dotychczas w ``/round/next``).

    Raises:
        ValueError: Gdy faza statusu nie ukończyła kroków 1–7 albo wybór kart jest niepełny.
    """
    _require_status(state, StatusStep.COMPLETE)
    if state.held_play is not None:  # a played card waits for Sabotage (RULES.md 53.6)
        raise ValueError("A played card is waiting for a possible Sabotage - wait for it.")
    if state.pending_strategy is not None:  # RULES.md 30.5, same block as held_play
        raise ValueError(
            "A strategy card's primary is still unresolved - "
            "resolve the strategy card's primary first."
        )
    # Political Stability ("when you would return your strategy card(s)"): the return and the
    # round change are one step, so the protective pause must pass first.
    timing.require_no_reaction_pause(state)  # protective pause (RULES.md 54.10)
    # Limit rund (decyzja projektowa): po rundzie ``max_rounds`` gra się kończy, wygrywa
    # lider VP (remis → pierwszy w inicjatywie). ⚠️ ZAŁOŻENIE: faza agendy tej rundy pomijana.
    if state.max_rounds > 0 and state.round_number >= state.max_rounds:
        ended = state.clone()
        ended.winner_id = objectives.leaders_by_points(ended, _initiative(ended))
        ended.end_reason = "round_limit"
        return ended
    new_state = strategy_phase.accumulate_unpicked_tg(state, registry)
    announce_step(new_state, 8)
    # Timing event "strategy cards would be returned" per holder (Political Stability, RULES.md 54).
    for pid, player in new_state.players.items():
        if player.strategy_cards:
            triggers.fire(new_state, GameEvent.STRATEGY_CARDS_RETURNED, Moment.WHEN, subject=pid,
                          ctx={"player": pid, "cards": list(player.strategy_cards)})
    new_state = strategy_phase.reset_strategy_cards(new_state)
    # Karty strategii wracają na stół - razem z nimi żeton „0” Naalu (RULES.md 62.16).
    initiative_zero.clear(new_state)
    new_state.status = None
    if not new_state.custodians_removed:
        return turn_flow.next_round(new_state)
    triggers.fire(new_state, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
    new_state.phase = Phase.AGENDA
    new_state.agenda = AgendaPhaseState()  # RULES.md 51: mówca ujawnia pierwszą agendę
    for player_id, player in new_state.players.items():
        player.passed = False
        action_budget.reset_turn(new_state, player_id)
        player.transacted_with = []
    # Bez kart strategii porządek wyznacza mówca (R_victory_points: „nearest the speaker").
    new_state.active_player_id = new_state.speaker_id
    triggers.fire(new_state, GameEvent.PHASE, Moment.START, ctx={"phase": "agenda"})
    return new_state


def complete_status(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Tryb testowy (God-Mode): domyka CAŁĄ fazę statusu domyślnymi decyzjami.

    Pomija punktowanie, nowe żetony trafiają do puli taktycznej, potem krok 8. Gdy stan
    wszedł w STATUS bez inicjalizacji (God-Mode), inicjuje ją.
    """
    work = state.clone()
    if work.status is None:
        work.status = StatusPhaseState()
    # Wentyl testowy: niedokończone usuwanie nadwyżki floty nie blokuje domknięcia fazy.
    window = work.pending_window
    if window is not None and window.window_type is WindowType.FLEET_POOL:
        timing.clear_windows(work)
    if work.status.step is StatusStep.SCORE_OBJECTIVES and not _objective_revealed(work.status):
        work = _after_scoring(work)
    if reveal_due(work):
        work = _reveal_and_deal(work, registry)
    if work.status is not None and work.status.step in _BEFORE_TOKENS:
        triggers.drop_all_offers(work)  # the action card deal nobody will answer
        work = finish_after_action_card_deal(work, registry)
    if work.status is not None and work.status.step is StatusStep.REDISTRIBUTE:
        for player_id in work.players:
            command_tokens.add_to_pool(
                work, player_id, "tactical", work.status.unassigned_cc.get(player_id, 0)
            )
            work.status.unassigned_cc[player_id] = 0
        work = finalize_status(work, registry)
    if work.winner_id is not None or work.status is None:
        return work
    return finish_status(work, registry)
