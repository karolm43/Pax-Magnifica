"""Operacje na jednostkach w strefach systemu: jedyne miejsce zmiany liczby jednostek.

Dotyczy pól ``space_units`` i ``planet_units``.

RULES.md 43.1a (punkty centralne): każda zmiana liczby jednostek w przestrzeni lub na planecie
w ``core/`` idzie przez funkcje tego modułu (wyjątek: God-Mode w ``core/board_edit.py``).
Hook „gdy jednostka zostaje zniszczona / postawiona / przeniesiona" dopisujemy tu raz, a nie
w każdej walce, ruchu, odwrocie czy eksploracji. Do tego służy ``cause`` (``UnitCause``): hook
rozróżnia zniszczenie od usunięcia i od ruchu, więc np. „gdy twój statek zostanie zniszczony"
nie odpali przy odwrocie ani przy usunięciu nadwyżki floty.

Strefa (``zone``) to ``"space"`` (przestrzeń systemu) albo id planety. Uszkodzenia (Sustain Damage)
trzyma ``core/damage.py``, żetony galvanize ``core/galvanize.py``; KTÓRY z jednakowych egzemplarzy
odchodzi albo rusza, liczy ``core/unit_states.py``.

Funkcje operują na przekazanym ``state`` i ``system`` (KLON roboczy wołającego) i same go nie
klonują. ``state`` jest parametrem dla przyszłych hooków (RULES.md 43); dziś nie jest używany.
"""

from __future__ import annotations

from enum import StrEnum

from src.core import (
    active_effects,
    floating_structures,
    rules_hooks,
    triggers,
    unit_states,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, Phase, SystemState
from src.core.unit_catalog import is_space_unit

# Trace of ``destroy_intruders``: data = position, victim, count (read by ``core/activity``).
INTRUDERS_DESTROYED = "units.destroyed_in:trace"


class UnitCause(StrEnum):
    """Dlaczego zmienia się liczba jednostek (kontekst dla hooków)."""

    PLACED = "placed"  # postawione: produkcja, struktura z karty, eksploracja
    SETUP = "setup"  # rozstawienie startowe frakcji
    MOVED = "moved"  # przeniesione: ruch, odwrót, lądowanie, ewakuacja z planety
    DESTROYED = "destroyed"  # zniszczone: walka, AFB, space cannon, bombardowanie, zdobycie planety
    REMOVED = "removed"  # usunięte bez zniszczenia: limit pojemności/floty, eksploracja, DMZ


def _bucket(system: SystemState, zone: str, player_id: str) -> dict[str, int]:
    """Odczyt: słownik jednostek gracza w strefie (``{}`` gdy brak; bez tworzenia wpisów)."""
    if zone == "space":
        return system.space_units.get(player_id, {})
    return system.planet_units.get(zone, {}).get(player_id, {})


def count_in_zone(system: SystemState | None, zone: str, player_id: str, base_type: str) -> int:
    """Ile jednostek danego typu ma gracz w strefie."""
    if system is None:
        return 0
    return _bucket(system, zone, player_id).get(base_type, 0)


def _prune(system: SystemState, zone: str, player_id: str) -> None:
    """Usuwa pusty słownik jednostek gracza w strefie (puste słowniki planet zostają)."""
    if zone == "space":
        if not system.space_units.get(player_id, True):
            system.space_units.pop(player_id, None)
    else:
        by_player = system.planet_units.get(zone)
        if by_player is not None and not by_player.get(player_id, True):
            by_player.pop(player_id, None)


def place_units(
    state: GameState,
    system: SystemState,
    zone: str,
    player_id: str,
    base_type: str,
    count: int,
    cause: UnitCause = UnitCause.PLACED,
) -> None:
    """Dokłada ``count`` jednostek gracza do strefy (tworzy wpisy, gdy ich brak)."""
    if count < 0:
        raise ValueError("The number of units cannot be negative.")
    if cause is UnitCause.PLACED and count > 0 and place_forbidden(state, player_id, base_type):
        raise ValueError("Game effects cannot place these units of that player.")
    # Struktura pływająca (Floating Factory) staje w przestrzeni, nie na planecie (RULES.md 62.14).
    zone = floating_structures.landing_zone(state, player_id, base_type, zone)
    if zone == "space":
        bucket = system.space_units.setdefault(player_id, {})
    else:
        bucket = system.planet_units.setdefault(zone, {}).setdefault(player_id, {})
    bucket[base_type] = bucket.get(base_type, 0) + count
    if cause is UnitCause.PLACED and count > 0:
        triggers.fire(
            state, GameEvent.UNIT_PLACED, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "base_type": base_type, "zone": zone,
                 "position": system.position, "count": count},
        )
        destroy_intruders(state, system, player_id)


def destroy_intruders(state: GameState, system: SystemState, owner: str) -> int:
    """Destroys every unit of ``owner`` in a system that destroys units moved or placed into it
    (FORBID ``units.destroyed_in`` - Sundered, RULES.md 62.28). Returns how many were destroyed.

    State-based (F_rebellion sundered 5): it runs where units arrive, BEFORE anybody could gain
    control of a planet there; ``sweep_intruders`` repeats it after every step.

    NOT routed through the X-89 point (T-0240 review, finding 5; ``C_technology.md``
    implementation gaps): the callers are the central ``place_units``/``transfer_units`` (inside
    this module - RULES 43.1a keeps card rules out of it) and ``sweep_intruders``, which runs after
    every step and would queue the same arrival loss again on each pass. A pause here would have to
    be honoured by every production, deploy and move path, so the one ground-force-on-a-planet
    destruction X-89 does not ask about is this arrival rule.
    """
    asker = owner if owner in state.players else next(iter(sorted(state.players)), None)
    if asker is None or system.position not in rules_hooks.forbidden(
        rules_hooks.POINT_UNITS_DESTROYED_IN, state, asker, {"owner": owner}
    ):
        return 0
    destroyed = 0
    lost: dict[str, int] = {}
    for zone in ["space", *sorted(system.planet_units)]:
        for base_type, count in sorted(_bucket(system, zone, owner).items()):
            if count > 0:
                remove_units(state, system, zone, owner, base_type, count, UnitCause.DESTROYED)
                destroyed += count
                lost[base_type] = lost.get(base_type, 0) + count
    if destroyed:  # Activity fact "sundered" (``core/activity``)
        active_effects.add_effect(
            state, INTRUDERS_DESTROYED, Duration.TURN,
            data={"position": system.position, "victim": owner, "count": destroyed,
                  "units": lost, "silent": True},
        )
    return destroyed


def sweep_intruders(state: GameState) -> None:
    """``destroy_intruders`` for every owner with units in any system (after each step)."""
    for position in sorted(state.systems):
        system = state.systems[position]
        owners = set(system.space_units)
        owners.update(pid for by_player in system.planet_units.values() for pid in by_player)
        for owner in sorted(owners):
            destroy_intruders(state, system, owner)


def place_forbidden(state: GameState, player_id: str, base_type: str) -> bool:
    """Czy efekty gry nie mogą stawiać jednostek ``base_type`` gracza (Eidolon Maximum)."""
    return player_id in state.players and base_type in rules_hooks.forbidden(
        rules_hooks.POINT_UNIT_PLACE_FORBIDDEN, state, player_id
    )


def replace_zone_units(
    state: GameState,
    system: SystemState,
    zone: str,
    player_id: str,
    units: dict[str, int],
    cause: UnitCause = UnitCause.SETUP,
) -> None:
    """Zastępuje WSZYSTKIE jednostki gracza w strefie podanym zestawem (rozstawienie startowe)."""
    del cause  # miejsce na hooki (RULES.md 43)
    floating = {
        bt: n for bt, n in units.items()
        if floating_structures.landing_zone(state, player_id, bt, zone) != zone
    }
    if zone == "space":
        system.space_units[player_id] = dict(units)
    else:
        system.planet_units.setdefault(zone, {})[player_id] = {
            bt: n for bt, n in units.items() if bt not in floating
        }
        if floating:  # Floating Factory: rozstawienie startowe w przestrzeni (RULES.md 62.14)
            space = system.space_units.setdefault(player_id, {})
            for bt, n in floating.items():
                space[bt] = space.get(bt, 0) + n


def take_units(
    state: GameState,
    system: SystemState,
    zone: str,
    player_id: str,
    base_type: str,
    count: int,
    cause: UnitCause = UnitCause.MOVED,
    *,
    settle: bool = True,
) -> int:
    """Zdejmuje do ``count`` jednostek ze strefy BEZ dotykania uszkodzeń.

    Zdejmuje tyle, ile jest (nigdy poniżej zera). Które egzemplarze odchodzą, wybierają
    ``remove_units`` / ``transfer_units`` (``core/unit_states``).

    ``settle=False``: the caller moves several unit types off the planet in one step and calls
    ``control.settle_planet`` itself afterwards (no hand-off on a half-moved planet).

    Returns:
        Liczba jednostek tego typu w strefie PRZED zdjęciem.
    """
    del cause  # miejsce na hooki (RULES.md 43)
    if count < 0:
        raise ValueError("The number of units cannot be negative.")
    units = _bucket(system, zone, player_id)
    before = units.get(base_type, 0)
    left = before - count
    if left > 0:
        units[base_type] = left
    else:
        units.pop(base_type, None)
    _prune(system, zone, player_id)
    # No stale token may come back with a later unit (damage is clipped by its readers).
    tokens = unit_states.read(system, zone, player_id, base_type).all_galvanized
    unit_states.store_count(system.galvanized_units, zone, player_id, base_type, tokens)
    unit_states.normalize(system, zone, player_id, base_type)
    if settle and zone != "space" and before > 0 and state.systems.get(system.position) is system:
        # The controller's last units left a planet in coexistence: control passes on
        # (R_coexistence notes 7-7.4; deferred to Establish Control during an invasion).
        from src.core import control  # lokalnie: control woła moduły, które importują ten

        control.settle_planet(state, system.position, zone)
    return before


def remove_units(
    state: GameState,
    system: SystemState,
    zone: str,
    player_id: str,
    base_type: str,
    count: int,
    cause: UnitCause = UnitCause.REMOVED,
    *,
    settle: bool = True,
    galvanized: int | None = None,
    damaged: bool | None = None,
    picked: unit_states.States | None = None,
) -> int:
    """Usuwa ``count`` jednostek ze strefy (zniszczone/usunięte) i przycina uszkodzenia.

    Uszkodzonych nie może być więcej niż jednostek (Sustain Damage, RULES.md 39).
    ``settle`` - see ``take_units``. Which of the identical units leave (``unit_states.pick``):
    ``galvanized`` = how many of them are galvanized (the owner's choice), ``damaged`` = the
    effect destroys a damaged / undamaged one, ``picked`` = the exact units (hit assignment).

    Returns:
        Liczba jednostek tego typu w strefie PRZED usunięciem.
    """
    states = unit_states.read(system, zone, player_id, base_type)
    if picked is None:
        picked = unit_states.pick(states, count, galvanized, damaged=damaged)
    # Stored BEFORE the units leave: settling planet control may already run effects.
    unit_states.write(system, zone, player_id, base_type, states - picked)
    before = take_units(state, system, zone, player_id, base_type, count, cause, settle=settle)
    # Galvanized units among the removed ones (their tokens return to the Bastion supply).
    galvanized_lost = picked.all_galvanized
    if cause is UnitCause.DESTROYED and min(count, before) > 0:
        _note_combat_loss(state, system.position, zone, player_id, base_type, min(count, before))
        if zone == "space" and is_space_unit(base_type):
            _note_crash_site(state, system, player_id)
        from src.core import capture  # lokalnie: capture woła ten moduł (from_board)

        captured = capture.on_destroyed(
            state, system.position, zone, player_id, base_type, min(count, before)
        ) or {}
        combat = state.active_combat
        triggers.fire(
            state, GameEvent.UNIT_DESTROYED, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "base_type": base_type, "zone": zone,
                 "position": system.position, "count": min(count, before),
                 # destroyed by the owner's own hit assignment (simultaneous losses)
                 "assigned": combat is not None and combat.assigning_losses == player_id,
                 # galvanized units among them (A3 Valiance, Lyra Keen - RULES.md 62.27)
                 "galvanized": galvanized_lost,
                 # the effect that captured the unit (``capture.on_destroyed``), if any
                 "captured_by": captured.get("player"),
                 "captured_with": captured.get("component")},
        )
        from src.core import objective_events  # lokalnie: unika cyklu importów

        objective_events.on_unit_destroyed(state, system.position, zone, player_id, base_type)
    elif cause is UnitCause.REMOVED and min(count, before) > 0:
        triggers.fire(
            state, GameEvent.UNIT_REMOVED, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "base_type": base_type, "zone": zone,
                 "position": system.position, "count": min(count, before)},
        )
    return before


def _space_cannon_hit_pending(state: GameState, player_id: str) -> bool:
    """T-0558: Space Cannon hits against ``player_id`` still await assignment.

    Aligned with ``space_cannon.pending_hits`` (which is ``None`` while the assignment is
    paused at the destruction point and once the hits are stripped), not with the raw window
    context: a stale ``hits`` entry left in the context must not suppress the crash-site
    fallback after the assignment has been made.
    """
    from src.core import space_cannon  # local: space_cannon imports battle -> unit_ops

    pending = space_cannon.pending_hits(state)
    return pending is not None and pending.target == player_id


def _note_crash_site(state: GameState, system: SystemState, player_id: str) -> None:
    """Remembers that ``player_id`` has just lost their last ship in the active system while
    ground forces were in its space area (Crash Landing, MUTATES). Losses the player assigns
    in a space combat or to Space Cannon hits have their own window BEFORE the destruction
    (``reactions_stop.last_ship_destroyed``), so they are not offered a second time."""
    combat = state.active_combat
    if (
        state.phase is not Phase.ACTION
        or system.position != state.active_system
        or (combat is not None and combat.assigning_losses == player_id)
        or _space_cannon_hit_pending(state, player_id)
    ):
        return
    units = system.space_units.get(player_id, {})
    if any(n > 0 and is_space_unit(bt) for bt, n in units.items()):
        return
    forces = {bt: n for bt, n in units.items() if n > 0}
    if forces:
        state.crash_site = {
            "player": player_id, "position": system.position, "round": state.round_number,
            "step": str(state.tactical_step or ""), "forces": forces,
        }


def note_crash_site(state: GameState, system: SystemState, player_id: str) -> None:
    """Public entry to ``_note_crash_site`` (MUTATES) for the Space Cannon continuation (T-0558)."""
    _note_crash_site(state, system, player_id)


def _note_combat_loss(
    state: GameState, position: str, zone: str, player_id: str, base_type: str, count: int
) -> None:
    """Statek zniszczony w trwającej walce kosmicznej → ``ActiveCombat.destroyed_all``.

    Jedno miejsce dla każdej przyczyny (straty z rzutów, AFB, karty, Assault Cannon): ślad całej
    walki dla Salvage Operations i Sleeper Cell (RULES.md 62.8).
    """
    combat = state.active_combat
    if (
        combat is None
        or combat.kind != "space"
        or combat.position != position
        or zone != "space"
        or not is_space_unit(base_type)
    ):
        return
    combat.destroyed_all = [
        *combat.destroyed_all, *({"player": player_id, "base_type": base_type},) * count
    ]


def transfer_units(
    state: GameState,
    src: SystemState,
    src_zone: str,
    dest: SystemState,
    dest_zone: str,
    player_id: str,
    base_type: str,
    count: int,
    cause: UnitCause = UnitCause.MOVED,
    *,
    settle: bool = True,
    galvanized: int | None = None,
) -> None:
    """Przenosi ``count`` jednostek między strefami (także tego samego systemu) z uszkodzeniami
    i żetonami galvanize.

    ``settle`` - see ``take_units``; ``galvanized`` = how many of them are galvanized (the
    owner's choice, ``unit_states.pick``)."""
    states = unit_states.read(src, src_zone, player_id, base_type)
    moved = unit_states.pick(states, count, galvanized, galvanized_first=True)
    unit_states.write(src, src_zone, player_id, base_type, states - moved)
    take_units(state, src, src_zone, player_id, base_type, count, cause, settle=settle)
    landing = floating_structures.landing_zone(state, player_id, base_type, dest_zone)
    there = unit_states.read(dest, landing, player_id, base_type)
    # Stored BEFORE the units arrive: an effect may already destroy them on arrival.
    unit_states.write(dest, landing, player_id, base_type, there + moved)
    place_units(state, dest, dest_zone, player_id, base_type, count, cause)
    destroy_intruders(state, dest, player_id)


def clear_planet(system: SystemState, planet: str) -> None:
    """Usuwa z planety WSZYSTKIE wpisy jednostek (po zniszczeniu/purge planety; bez zdarzeń).

    Wołaj po ``remove_units`` dla każdej jednostki (zdarzenia i uszkodzenia), by zostały puste
    słowniki posprzątać.
    """
    system.planet_units.pop(planet, None)
