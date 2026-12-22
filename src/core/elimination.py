"""Eliminacja gracza (R_elimination, RULES.md 66) - wykrycie i skutki.

Gracz odpada, gdy spełnia JEDNOCZEŚNIE trzy warunki: brak sił naziemnych na planszy, brak
jednostki ze zdolnością PRODUCTION (flagowiec Arboreców produkuje, ale nie ma PRODUCTION) i brak
kontrolowanych planet. Skutki (``eliminate``):

- jednostki i żetony dowodzenia gracza schodzą z planszy (do pudełka),
- notki innych graczy, które trzymał (ręka i strefa gry), wracają do właścicieli; jego notki
  u innych graczy wracają do pudełka,
- karty akcji na stos odrzuconych, posiadane agendy (prawa „elect player” z nim) na odrzucone,
- karty strategii wracają do wspólnej puli (gracz znika z ``players``),
- tajne cele (zdobyte i niezdobyte) wracają do talii, talia jest tasowana,
- fragmenty reliktów na stosy odrzuconych swoich talii eksploracji, relikty purge (Notes),
- mówca przechodzi na gracza po lewej.

Gracz znika z ``players`` i ``seating_order`` (zostaje ślad ``EliminatedPlayer``), więc
kolejki tur, okien i faz same go pomijają. Liczba kart strategii liczy graczy ze startu gry
(``strategy_phase.pick_count``: 5+ graczy -> dalej po jednej karcie).

Moment sprawdzenia: koniec każdej tury fazy akcji (``turn_flow.end_turn``) - wszystkie drogi do
eliminacji (walka, inwazja, efekty kart) dzieją się w czyjejś turze. ⚠ ZAŁOŻENIE: eliminacja
w fazie agendy/statusu (efekt agendy) nie jest sprawdzana do końca następnej tury.
Niezrobione elementy frakcyjne (Mahact, Naalu „0”, jeńcy) - ``tests/rulings_status.json``.

A player eliminated DURING their own turn (losing the last units in their own combat, where
``battle.eliminate_in_combat`` removes them at once) loses the rest of that turn: ``settle``
hands the turn over through ``turn_flow.end_turn`` - the ONE end-turn path - as soon as nothing
blocks it (combat, window, invasion), and open windows stop waiting for them
(``triggers.drop_player_windows``).

Funkcje MUTUJĄ przekazany stan (klon wołającego).
"""

from __future__ import annotations

from src.core import (
    capture,
    card_draw,
    command_tokens,
    exploration,
    leaders,
    planet_stats,
    plots,
    promissory_notes,
    relic_fragments,
    relics,
    rules_hooks,
    secret_objectives,
    strategy_phase,
    triggers,
    unit_ops,
)
from src.core.combat import resolve_unit_variant
from src.core.game_state import EliminatedPlayer, GameState
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.objective_events import note_owner
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause

_GROUND_FORCES = ("infantry", "mech")


def _unit_types_on_board(state: GameState, player_id: str) -> set[str]:
    found: set[str] = set()
    for system in state.systems.values():
        found |= {bt for bt, n in system.space_units.get(player_id, {}).items() if n > 0}
        for planet_units in system.planet_units.values():
            found |= {bt for bt, n in planet_units.get(player_id, {}).items() if n > 0}
    return found


def _has_production_unit(
    registry: StaticDataRegistry, state: GameState, player_id: str, types: set[str]
) -> bool:
    player = state.players[player_id]
    for base_type in types:
        unit = resolve_unit_variant(registry, player.faction, player.technologies, base_type)
        if unit is not None and unit.production_value is not None:
            return True
    return False


def meets_conditions(state: GameState, registry: StaticDataRegistry, player_id: str) -> bool:
    """Czy gracz spełnia wszystkie trzy warunki eliminacji (R_elimination 1.1-1.3)."""
    if player_id == NEUTRAL_PLAYER_ID or player_id not in state.players:
        return False
    # Strażnik silnika: eliminowany może być tylko gracz rozstawiony na planszy (system domowy
    # leży na mapie). W prawdziwej grze dotyczy to każdego gracza; stan bez systemu domowego to
    # niepełny scenariusz (God-Mode, testy), w którym brak jednostek nie oznacza przegranej.
    home = state.players[player_id].home_position
    # A home system purged by The Silver Flame (``purged_systems``) still counts as deployed.
    if home is None or (home not in state.systems and home not in state.purged_systems):
        return False
    controlled = [
        planet
        for system in state.systems.values()
        for planet, owner in system.planet_owners.items()
        if owner == player_id
    ]
    controlled.extend(state.players[player_id].controlled_planets)
    # R_elimination notes/1 + R_space_stations notes/11: a station is not a planet, so holding
    # only a station does not keep the player in the game.
    if any(not planet_stats.is_space_station(registry, p) for p in controlled):
        return False
    types = _unit_types_on_board(state, player_id)
    if any(bt in _GROUND_FORCES for bt in types):
        return False
    # PRODUCTION spoza jednostek (Magmus Reactor Ω: supernowa z jednostką gracza - F_muaat).
    if rules_hooks.permits(rules_hooks.POINT_ELIMINATION_HAS_PRODUCTION, state, player_id):
        return False
    return not _has_production_unit(registry, state, player_id, types)


def _clear_board(state: GameState, player_id: str) -> None:
    """Jednostki i żetony dowodzenia gracza schodzą z planszy (do pudełka)."""
    for system in state.systems.values():
        for base_type, count in list(system.space_units.get(player_id, {}).items()):
            if count > 0:
                unit_ops.remove_units(state, system, "space", player_id, base_type, count)
        for planet in list(system.planet_units):
            units = system.planet_units[planet].get(player_id, {})
            for base_type, count in list(units.items()):
                if count > 0:
                    unit_ops.remove_units(
                        state, system, planet, player_id, base_type, count, UnitCause.REMOVED
                    )
        while player_id in system.command_tokens:
            command_tokens.remove_from_board(state, system, player_id)


def _return_foreign_tokens(state: GameState, player_id: str) -> None:
    """R_elimination 10.5: other players' command tokens on the eliminated player's faction sheet
    go back to their owners' reinforcements. A token whose owner was eliminated earlier stays in
    play (10.6) and now leaves the game with the holder - nothing is left to return it to."""
    for owner in list(state.players[player_id].foreign_fleet_tokens):
        command_tokens.return_foreign_fleet_token(state, player_id, owner)


def _return_captured(state: GameState, player_id: str) -> None:
    """R_elimination 11: units captured by the eliminated player return to their original owners'
    reinforcements (``capture.return_all`` - a pool is derived from the sheets, so dropping the
    capturer's record puts the pieces back)."""
    capture.return_all(state, player_id)


def _unlocked_commanders(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[str]:
    """R_elimination 10.6: a faction that holds the eliminated player's command token keeps the
    use of their commander if it was unlocked, so the unlock survives in ``EliminatedPlayer``."""
    player = state.players[player_id]
    found: list[str] = []
    for leader_id in leaders.leaders_of(registry, player):
        leader = registry.leaders.get(leader_id)
        if leader is None or leader.type != "commander":
            continue
        if player.leader_states.get(leader_id) == leaders.UNLOCKED:
            found.append(leader_id)
    return found


def _outlives(state: GameState, registry: StaticDataRegistry, note: str) -> bool:
    """A note whose own effect removes it later (Share Knowledge - F_deepwrought)."""
    from src.core import promissory_play  # local: promissory_play imports component_action

    return promissory_play.outlives_owner(promissory_play.resolve(state, registry, note)[0])


def _support_held_by_another(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> bool:
    """Does another player hold this player's Support for the Throne (in a play area)?"""
    from src.core import promissory_play  # local: promissory_play imports component_action

    for holder in state.players:
        if holder == player_id:
            continue
        for note_id in state.players[holder].promissory_notes_in_play:
            try:
                template, owner = promissory_play.resolve(state, registry, note_id)
            except ValueError:  # pragma: no cover - note ids in play always resolve
                continue
            if template == "<color>_sftt" and owner == player_id:
                return True
    return False


def _settle_notes(state: GameState, registry: StaticDataRegistry, player_id: str) -> None:
    """R_elimination 4 / 4.1: cudze notki wracają do właścicieli, notki gracza do pudełka."""
    if _support_held_by_another(state, registry, player_id):
        # Support for the Throne loses its VP before the card is moved. The hooks package is
        # imported only when such a card is actually on the table (never on a plain elimination).
        from src.core.hooks import promissory_generic, promissory_pax

        promissory_generic.settle_eliminated(state, registry, player_id)
        promissory_pax.settle_eliminated(state, registry, player_id)
    me = state.players[player_id]
    for note in list(me.private.promissory_notes):
        owner = note_owner(state, registry, note)
        if owner is not None and owner != player_id:
            promissory_notes.return_from_hand(state, player_id, owner, note)
        else:
            promissory_notes.discard_from_hand(state, player_id, note)
    for note in list(me.promissory_notes_in_play):
        owner = note_owner(state, registry, note)
        if owner is not None and owner != player_id:
            promissory_notes.return_from_play(state, player_id, owner, note)
        else:
            promissory_notes.remove_from_play(state, player_id, note)
    for other_id, other in state.players.items():
        if other_id == player_id:
            continue
        for note in list(other.private.promissory_notes):
            if note_owner(state, registry, note) == player_id:
                promissory_notes.discard_from_hand(state, other_id, note)
        for note in list(other.promissory_notes_in_play):
            if note_owner(state, registry, note) == player_id and not _outlives(
                state, registry, note
            ):
                promissory_notes.remove_from_play(state, other_id, note)


def _discard_agendas(state: GameState, player_id: str) -> list[str]:
    """R_elimination 3: agendy, które gracz posiada (prawa „elect player” z nim), odrzucone."""
    owned = [agenda for agenda, result in state.decks.agenda_laws.items() if result == player_id]
    for agenda in owned:
        del state.decks.agenda_laws[agenda]
        card_draw.discard_agenda(state, agenda)
    return owned


def _fragment_decks(registry: StaticDataRegistry, card_ids: list[str]) -> dict[str, str]:
    decks: dict[str, str] = {}
    for card_id in card_ids:
        try:
            card = exploration.card_def(registry, card_id)
        except ValueError:
            continue
        if card.type:
            decks[card_id] = card.type.lower()
    return decks


def _next_seat(state: GameState, player_id: str) -> str | None:
    seats = [pid for pid in state.seating_order if pid in state.players]
    if player_id not in seats or len(seats) < 2:
        return None
    return seats[(seats.index(player_id) + 1) % len(seats)]


def _clear_pending_primary(state: GameState, player_id: str) -> None:
    """A strategy primary whose owner leaves the game cannot be resolved (T-0718).

    The primary is cleared and, when an overrule primary had switched the active player, that
    saved player is restored (if they are still at the table).
    """
    pending = state.pending_strategy
    if pending is None or pending.owner_id != player_id:
        return
    state.pending_strategy = None
    from src.core import transaction_table  # local: avoids a core import cycle

    transaction_table.clear_trade_flags(state)
    restore = state.strategy_restore_active
    state.strategy_restore_active = None
    if restore is not None and restore != player_id and restore in state.players:
        state.active_player_id = restore


def eliminate(state: GameState, registry: StaticDataRegistry, player_id: str) -> None:
    """Eliminuje gracza: wszystkie skutki R_elimination i usunięcie z gry (mutuje)."""
    player = state.players[player_id]
    _clear_board(state, player_id)
    _return_foreign_tokens(state, player_id)
    _return_captured(state, player_id)
    _settle_notes(state, registry, player_id)
    _discard_agendas(state, player_id)
    card_draw.discard_chosen_action_cards(state, player_id, list(player.private.action_cards))
    # Data Skimmer returns to the box; the cards on it are discarded (F_ral_nel data-skimmer/4).
    card_draw.take_skimmed(state, player_id, None)
    # Plots (F_firmament plots-within-plots/2): their control tokens leave every plot card.
    plots.remove_player_tokens(state, player_id)
    secrets = [
        *player.private.secret_objectives, *player.scored_secrets,
        *player.private.secret_candidates,
    ]
    for objective_id in secrets:
        secret_objectives.return_to_deck(state, objective_id)
    relic_fragments.discard_all(
        state, player_id, _fragment_decks(registry, list(player.relic_fragments))
    )
    for relic_id in list(player.relics):
        relics.purge_relic(state, player_id, relic_id)
    if state.speaker_id == player_id:
        strategy_phase.set_speaker(state, _next_seat(state, player_id))
    _clear_pending_primary(state, player_id)
    triggers.drop_player_offers(state, player_id)
    state.eliminated_players = [
        *state.eliminated_players,
        EliminatedPlayer(
            player_id=player_id, faction=player.faction, color=player.color,
            display_name=player.display_name, home_position=player.home_position,
            round_number=state.round_number,
            unlocked_commanders=_unlocked_commanders(state, registry, player_id),
        ),
    ]
    del state.players[player_id]
    state.seating_order = [pid for pid in state.seating_order if pid != player_id]
    restore = state.strategy_restore_active
    if restore is not None and restore not in state.players:
        # The saved active player left the game mid-primary: fall back to a live player the
        # way ``settle`` does, never restore a non-player when the primary finishes (T-0718).
        state.strategy_restore_active = (
            state.speaker_id or next(iter(state.seating_order), None)
        )
    for other in state.players.values():
        other.transacted_with = [pid for pid in other.transacted_with if pid != player_id]


def check_all(state: GameState, registry: StaticDataRegistry | None) -> list[str]:
    """Eliminuje każdego gracza spełniającego warunki; zwraca wyeliminowanych (mutuje).

    Nigdy nie eliminuje ostatniego gracza w grze.
    """
    if registry is None:
        return []
    out: list[str] = []
    for player_id in sorted(state.players):
        if len(state.players) <= 1:
            break
        if meets_conditions(state, registry, player_id):
            eliminate(state, registry, player_id)
            out.append(player_id)
    return out


def settle(state: GameState, registry: StaticDataRegistry | None) -> GameState:
    """Eliminates every player who meets all three conditions NOW (R_elimination 1) - called
    after every game step (``step_settle``), so it applies in every phase (agenda, status...).

    Returns the new state (the input is not mutated when nothing changes).
    While a combat or an invasion is running the check waits for it to end: the combat engine
    owns its participants (a kill inside combat is checked by ``battle`` itself). The active
    player of the action phase loses the rest of their turn: ``turn_flow.end_turn`` (forced)
    eliminates them and hands the turn on; while a window is open it is retried after it.

    A player eliminated DURING their own combat (``battle.eliminate_in_combat``) is already gone
    from ``players`` here: their turn is ended through the same ``turn_flow.end_turn`` path as a
    normal end of turn, once the combat is DONE and no window/invasion is open (the end-turn
    validators decide). The next settle retries while something still blocks it (user decision
    2026-12-09: never by writing ``active_player_id``).
    """
    if registry is None or len(state.players) <= 1:
        return state
    from src.core import turn_flow  # local: turn_flow imports this module lazily too
    from src.core.game_state import Phase

    dead = _dead_active(state)
    busy = state.active_combat is not None or state.invasion is not None
    if dead is None and busy:
        return state
    # The combat engine owns its participants - no condition check while it runs.
    victims = (
        [] if busy
        else [pid for pid in sorted(state.players) if meets_conditions(state, registry, pid)]
    )
    if dead is None and not victims:
        return state
    ended = _hand_off_dead_turn(state, registry, dead)
    work = state.clone() if ended is None else ended
    if work.active_combat is not None or work.invasion is not None:
        return work if ended is not None else state
    if not victims:
        return work if ended is not None else state
    active = work.active_player_id
    if work.phase is Phase.ACTION and active in victims:
        try:
            work = turn_flow.end_turn(work, active, registry=registry, forced=True)
        except ValueError:
            victims = [pid for pid in victims if pid != active]  # retried after the window
    for player_id in victims:
        if player_id in work.players and len(work.players) > 1:
            eliminate(work, registry, player_id)
    if work.active_player_id not in work.players:
        work.active_player_id = work.speaker_id or next(iter(work.seating_order), None)
    return work


def _dead_active(state: GameState) -> str | None:
    """The action phase's active player was eliminated during their own turn, or ``None``.

    ``eliminated_players`` is the trace telling an elimination apart from a state that never
    had an active player (a scenario, God-Mode): only an eliminated player gets a turn hand-off.
    """
    from src.core.game_state import Phase

    active = state.active_player_id
    if state.phase is not Phase.ACTION or active is None or active in state.players:
        return None
    if not any(e.player_id == active for e in state.eliminated_players):
        return None
    return active


def _hand_off_dead_turn(
    state: GameState, registry: StaticDataRegistry, active: str | None
) -> GameState | None:
    """Ends the turn of an active player who was eliminated during it (input not mutated).

    Their turn goes on exactly like a normal end of turn - ``turn_flow.end_turn``, the ONE place
    that hands a turn over. The player is already out of ``players`` (``battle`` removes them
    mid-combat), so ``end_turn`` starts from the top of the initiative order.
    Returns the new state when the turn was handed over; ``ValueError`` (combat still running, an
    open window, a pending primary) leaves it for the next settle.
    """
    from src.core import turn_flow  # local: turn_flow imports this module lazily too

    if active is None:
        return None
    try:
        return turn_flow.end_turn(state, active, registry=registry, forced=True)
    except ValueError:
        return None

