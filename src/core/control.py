"""Kontrola planet — JEDYNE miejsce zmiany właściciela planety (poza God-Mode).

RULES.md 43.1a (punkty centralne) i 12 (jedno źródło prawdy): kto kontroluje planetę, mówi
``SystemState.planet_owners``; ``PlayerState.controlled_planets`` to lustro zachowane dla
zgodności i utrzymujemy je w zgodzie TUTAJ. Każda zmiana ``planet_owners`` i
``controlled_planets`` w ``core/`` idzie przez ``set_planet_control`` (wyjątek: God-Mode
w ``core/board_edit.py``, który celowo omija reguły). Hook „gdy zdobywasz/tracisz kontrolę
nad planetą" dopisujemy tu raz.

Źródło reguł: ``docs/rules_tirules/R_control.md`` (planeta ma jednego kontrolera) oraz
RULES.md 21/23. Funkcja jest czystą mutacją przekazanego ``state`` (KLON roboczy wołającego);
nie ocenia legalności zdobycia — to robi wołający (inwazja, karta, eksploracja). Nie rusza
też wyczerpania zdobywanej planety: to decyzja wołającego (``core/exhaust.py``).
"""

from __future__ import annotations

from src.core import coexistence, exhaust, relics, triggers
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit


def _bound_registry() -> StaticDataRegistry | None:
    """Powiązany rejestr danych statycznych (``None`` przed inicjalizacją silnika)."""
    from src.core import rules_hooks  # lokalnie: rules_hooks importuje moduły rdzenia

    bound: StaticDataRegistry | None = rules_hooks.bound_registry()
    return bound


def set_planet_control(
    state: GameState,
    position: str,
    planet: str,
    new_owner: str | None,
    registry: StaticDataRegistry | None = None,
    *,
    exhausted: bool = False,
) -> None:
    """Ustawia kontrolera planety ``planet`` w systemie ``position`` (``None`` = nikt).

    ``exhausted=True``: the planet is gained exhausted (invasion, hand-over) - the card is
    exhausted BEFORE "after you gain control" abilities resolve (Liberate readies it - RULES.md
    62.27), not after them.

    Dotychczasowy kontroler traci planetę: znika z jego ``controlled_planets`` i przestaje być
    wyczerpana (znacznik wyczerpania należy do kontrolującego). Nowy kontroler dostaje ją
    w ``controlled_planets``. Ten sam kontroler -> brak zmian.

    Kontroler spoza ``state.players`` (np. w testach) jest dopuszczony: zmienia się tylko
    ``planet_owners``, lustro ``controlled_planets`` aktualizujemy dla znanych graczy.

    Planeta The Fracture (pozycja ``frac*``), którą gracz zdobywa BEZ poprzedniego kontrolera,
    daje mu relikt (R_fracture) - hook działa, gdy podano ``registry`` (potrzebny do talii).

    Raises:
        ValueError: Nieznany system.
    """
    system = state.systems.get(position)
    if system is None:
        raise ValueError(f"Unknown system position: {position}")
    previous = system.planet_owners.get(planet)
    if previous == new_owner:
        return
    control_ctx = {"planet": planet, "position": position, "previous": previous}
    if previous is not None and previous in state.players:
        triggers.fire(
            state,
            GameEvent.PLANET_CONTROL_LOST,
            Moment.WHEN,
            subject=previous,
            ctx={**control_ctx, "player": previous},
        )
    if new_owner is not None and new_owner in state.players:
        triggers.fire(
            state,
            GameEvent.PLANET_CONTROL_GAINED,
            Moment.WHEN,
            subject=new_owner,
            ctx={**control_ctx, "player": new_owner},
        )
    if new_owner is None:
        del system.planet_owners[planet]
    else:
        system.planet_owners[planet] = new_owner
        # A controller does not coexist by choice on its own planet (R_coexistence notes 2).
        coexistence.drop(system, planet, new_owner)
        if state.active_system is not None:
            # Ślad dla kart reakcji (Infiltrate / Reparations): kto przejął planetę w tej akcji.
            state.control_changes.append(
                {"planet": planet, "position": position, "player": new_owner, "previous": previous}
            )
    # Karta zdolności legendarnej jedzie z planetą razem ze stanem wyczerpania (RULES.md 60.1):
    # z talii (brak poprzedniego kontrolera) trafia gotowa, od gracza - taka, jaka była.
    legendary_exhausted = False
    if previous is not None and previous in state.players:
        prev_player = state.players[previous]
        prev_player.controlled_planets = [p for p in prev_player.controlled_planets if p != planet]
        legendary_exhausted = planet in prev_player.exhausted_legendaries
        exhaust.ready_legendary(state, previous, planet)
        exhaust.ready_planets(state, previous, [planet])
    if new_owner is not None and new_owner in state.players:
        new_player = state.players[new_owner]
        if planet not in new_player.controlled_planets:
            new_player.controlled_planets = [*new_player.controlled_planets, planet]
        if legendary_exhausted:
            exhaust.exhaust_legendary(state, new_owner, planet)
        if exhausted:
            exhaust.exhaust_planets(state, new_owner, [planet])
        # HOOK-CANDIDATE (RULES.md 50): relikt za pierwszą kontrolę planety w The Fracture
        # ("frac*"). Rejestr bierzemy z powiązania globalnego, gdy wołający go nie podał
        # (lądowanie, produkcja, ręczne przejęcie), żeby relikt nie przepadał.
        if previous is None and position.startswith("frac"):
            deck_registry = registry if registry is not None else _bound_registry()
            if deck_registry is not None:
                relics.draw_relic(
                    state, deck_registry, new_owner,
                    source="fracture", detail={"planet": planet},
                )
    if previous is not None and previous in state.players:
        triggers.fire(
            state,
            GameEvent.PLANET_CONTROL_LOST,
            Moment.AFTER,
            subject=previous,
            ctx={**control_ctx, "player": previous},
        )
    if new_owner is not None and new_owner in state.players:
        triggers.fire(
            state,
            GameEvent.PLANET_CONTROL_GAINED,
            Moment.AFTER,
            subject=new_owner,
            ctx={**control_ctx, "player": new_owner},
        )
    if previous is not None and previous in state.players:
        # Become a Martyr PO skutkach przejęcia: Shard of the Throne przechodzi (z punktem), a
        # atakujący zdobywa swoje cele pierwszy (C_objectives, become-a-martyr/3, /4).
        from src.core import objective_events  # lokalnie: unika cyklu importów

        objective_events.on_planet_lost(state, previous, position)


def gain_offboard_planet(
    state: GameState, planet: str, owner: str, *, exhausted: bool = False
) -> None:
    """``owner`` gains a planet card that exists in no system (Custodia Vigilia, RULES.md 62.25).

    The card is in ``state.offboard_planets`` and the owner's ``controlled_planets``; it can never
    be lost (no system to invade). ``exhausted`` = the card is gained exhausted. MUTATES ``state``.
    """
    player = state.players[owner]
    previous = state.offboard_planets.get(planet)
    if previous == owner:
        return
    triggers.fire(state, GameEvent.PLANET_CONTROL_GAINED, Moment.WHEN, subject=owner,
                  ctx={"planet": planet, "position": "", "previous": previous, "player": owner})
    state.offboard_planets = {**state.offboard_planets, planet: owner}
    if planet not in player.controlled_planets:
        player.controlled_planets = [*player.controlled_planets, planet]
    if exhausted:
        exhaust.exhaust_planets(state, owner, [planet])


def assign_home_planet(state: GameState, position: str, planet: str, owner: str) -> None:
    """Planeta domowa dana graczowi przy rozstawieniu (MUTUJE ``state``).

    To nie jest „zdobycie kontroli”: bez zdarzeń ``PLANET_CONTROL_*`` (Scavenge Saar nie daje TG
    za dom, RULES.md 62.14). Ustawia ``planet_owners`` i lustro ``controlled_planets``.
    """
    system = state.systems.get(position)
    if system is None:
        raise ValueError(f"Unknown system position: {position}")
    system.planet_owners[planet] = owner
    player = state.players.get(owner)
    if player is not None and planet not in player.controlled_planets:
        player.controlled_planets = [*player.controlled_planets, planet]


def recompute_from_units(state: GameState, position: str, planet: str) -> None:
    """Przelicza kontrolę planety po postawieniu jednostek (reguła AsyncTI4, RULES.md 23).

    Gdy na planecie stoją siły naziemne/struktury DOKŁADNIE JEDNEGO gracza, ten gracz przejmuje
    kontrolę. Brak jednostek albo ≥ 2 graczy (koegzystencja) -> bez zmian: kontrola jest „lepka".
    Zdejmowanie jednostek z planety obsługuje ``settle_planet`` (R_coexistence notes 7).
    Statki i inne jednostki kosmiczne nie nadają kontroli.
    """
    system = state.systems.get(position)
    if system is None:
        return
    present = {
        player_id
        for player_id, by_type in system.planet_units.get(planet, {}).items()
        if player_id != NEUTRAL_PLAYER_ID  # neutralni nigdy nie kontrolują planet (RULES.md 50)
        and any(count > 0 and not is_space_unit(base_type) for base_type, count in by_type.items())
    }
    if len(present) == 1:
        set_planet_control(state, position, planet, next(iter(present)))


def successor(state: GameState, candidates: set[str]) -> str:
    """Who of ``candidates`` gains control first: the order used to resolve abilities in the
    current phase (R_coexistence notes 7.4: initiative order in the action phase, otherwise
    clockwise; ``triggers.resolution_order``). Players outside ``state.players`` go last."""
    order = triggers.resolution_order(state)
    ranked = [pid for pid in order if pid in candidates]
    ranked += sorted(candidates - set(ranked))
    return ranked[0]


def _deferred(state: GameState, position: str) -> bool:
    """During an invasion control in the active system is decided in Establish Control
    (R_control rules-reference/5.2, R_coexistence notes 7.2-7.3)."""
    return state.invasion is not None and state.invasion.position == position


def settle_planet(
    state: GameState, position: str, planet: str, *, establish: bool = False
) -> str | None:
    """Passes control of a planet in coexistence to the next player (MUTATES ``state``).

    - The controller has no units left there and other players do (R_control
      rules-reference/5, R_coexistence notes 7-7.1, 7.4): control passes to the first of them
      in ``successor`` order. Neutral units never gain control (RULES.md 50).
    - The controller chose to coexist on its own planet (R_coexistence notes 2.2, 7.3,
      R_control rules-reference/5.3): control passes the same way; if it is the only player
      left with units, it keeps control and no longer coexists.

    The planet card is gained exhausted (R_control rules-reference/1). During an invasion of
    the planet's system nothing happens until ``establish=True`` (the Establish Control step).

    Returns:
        The player that gained control, or ``None``.
    """
    system = state.systems.get(position)
    owner = system.planet_owners.get(planet) if system is not None else None
    if system is None or owner is None or (_deferred(state, position) and not establish):
        return None
    present = coexistence.players_on(system, planet)
    pending = coexistence.pending_controller(system, planet) == owner
    if owner in present and not pending:
        return None
    others = present - {owner}
    if not others:
        if pending:  # alone again: retains control, stops coexisting (notes 7.3)
            coexistence.drop(system, planet, owner)
        return None
    heir = successor(state, others)
    set_planet_control(state, position, planet, heir, exhausted=heir in state.players)
    return heir


def settle_system(
    state: GameState, position: str, *, establish: bool = False, skip: set[str] | None = None
) -> None:
    """``settle_planet`` for every planet with units in ``position`` (Establish Control, end of
    the invasion). ``skip`` = planets whose control is decided elsewhere (a pending gain)."""
    system = state.systems.get(position)
    if system is None:
        return
    for planet in sorted(system.planet_units):
        if skip is None or planet not in skip:
            settle_planet(state, position, planet, establish=establish)


def relocate_planet(state: GameState, planet: str, from_pos: str, to_pos: str) -> None:
    """Przenosi KONTROLĘ planety-żetonu do innego systemu (Avernus, Stellar Genesis - RULES.md
    62.13): kontroler bez zmian, bez zdarzeń utraty/zdobycia. Jednostki przenosi wołający
    (``unit_ops.transfer_units``). MUTUJE ``state``.

    Raises:
        ValueError: Nieznany system.
    """
    origin, target = state.systems.get(from_pos), state.systems.get(to_pos)
    if origin is None or target is None:
        raise ValueError("Unknown system position.")
    owner = origin.planet_owners.pop(planet, None)
    if owner is not None:
        target.planet_owners[planet] = owner
