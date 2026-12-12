"""Struktury pływające — struktura w przestrzeni, która rusza się jak statek (RULES.md 62.14).

Jedno miejsce reguły (RULES.md 43.1a) dla tekstu jednostki: „This unit is placed in the space area
instead of on a planet. This unit can move and retreat as if it were a ship. If this unit is
blockaded, it is destroyed.” (Floating Factory, Clan of Saar). Kto ma taką strukturę, mówi hook
PERMIT ``units.floating_structure`` (``ctx["base_type"]``) jednostki frakcyjnej — tu nie ma nazw
frakcji.

Struktura pływająca NIE staje się statkiem (``unit_catalog.is_space_unit`` = False): nie walczy,
nie przyjmuje trafień, nie liczy się do puli floty i nie blokuje. Rusza się i wycofuje jak statek
(``moves_as_ship``), a zablokowana (R_blockaded: w systemie są statki innego gracza, a nie ma
własnych statków) ginie (``destroy_blockaded``).
"""

from __future__ import annotations

from src.core import rules_hooks
from src.core.game_state import GameState, SystemState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.unit_catalog import is_space_unit

SPACE = "space"
_GROUND = ("infantry", "mech")


def floats(state: GameState, player_id: str, base_type: str) -> bool:
    """Czy struktura ``base_type`` gracza stoi w przestrzeni i rusza się jak statek."""
    from src.core import rules_hooks
    from src.core.unit_catalog import is_structure

    reg = rules_hooks.bound_registry()
    if player_id not in state.players:
        return False
    if reg is None:
        if base_type not in ("pds", "spacedock"):
            return False
    elif not is_structure(base_type, reg):
        return False
    return rules_hooks.permits(
        rules_hooks.POINT_UNIT_FLOATING_STRUCTURE, state, player_id, {"base_type": base_type}
    )


def ground_moves_as_ship(state: GameState, player_id: str, base_type: str) -> bool:
    """Siła naziemna, która jest też statkiem (Eidolon Maximum, RULES.md 62.15): w przestrzeni
    rusza się sama ze swoją wartością ruchu, liczy się do puli floty, nie do pojemności."""
    if base_type not in _GROUND or player_id not in state.players:
        return False
    return rules_hooks.permits(
        rules_hooks.POINT_UNIT_GROUND_MOVES_AS_SHIP, state, player_id, {"base_type": base_type}
    )


GROUND_SHIP_POOLS = ("fleet", "capacity")


def ground_ship_in_fleet_pool(state: GameState, player_id: str, base_type: str) -> bool:
    """Siła naziemna-statek liczy się do puli floty (a nie do pojemności) - wybór gracza
    (F_naaz_rokha eidolon-maximum 3: „either capacity or fleet pool”; domyślnie pula floty)."""
    return (
        ground_moves_as_ship(state, player_id, base_type)
        and state.players[player_id].ground_ship_pool != "capacity"
    )


def choose_ground_ship_pool(state: GameState, player_id: str, pool: str) -> GameState:
    """Gracz wybiera, do czego liczy się jego siła naziemna-statek w przestrzeni: ``fleet``,
    ``capacity`` albo ``auto`` (= pula floty). Nowy stan; nadwyżkę egzekwują zwykłe okna limitów.

    Raises:
        ValueError: Nieznany gracz albo wartość.
    """
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    choice = "fleet" if pool == "auto" else pool
    if choice not in GROUND_SHIP_POOLS:
        raise ValueError("Choose 'fleet', 'capacity' or 'auto'.")
    new_state = state.clone()
    new_state.players[player_id].ground_ship_pool = choice
    return new_state


def moves_as_ship(state: GameState, player_id: str, base_type: str) -> bool:
    """Statek, struktura pływająca albo siła naziemna-statek (ruch i odwrót „as if it were a
    ship”)."""
    return (
        is_space_unit(base_type)
        or floats(state, player_id, base_type)
        or ground_moves_as_ship(state, player_id, base_type)
    )


def landing_zone(state: GameState, player_id: str, base_type: str, zone: str) -> str:
    """Strefa, w której jednostka faktycznie staje: pływająca struktura zamiast planety - przestrzeń
    systemu tej planety („placed in the space area instead of on a planet”)."""
    if zone != SPACE and floats(state, player_id, base_type):
        return SPACE
    return zone


def has_ships(system: SystemState, player_id: str) -> bool:
    units = system.space_units.get(player_id, {})
    return any(n > 0 and is_space_unit(bt) for bt, n in units.items())


def is_blockaded(state: GameState, player_id: str, position: str) -> bool:
    """R_blockaded: w systemie nie ma statków gracza, a są statki innego gracza."""
    from src.core import ship_roles  # lokalnie: ship_roles importuje ten moduł

    system = state.systems.get(position)

    if system is None:
        return False

    def _ships(owner: str) -> bool:  # Eidolon Maximum na planecie też jest statkiem
        # The Alastor: ground forces fighting as ships blockade, also from a planet (FF 14.1).
        return (
            has_ships(system, owner) or ship_roles.has_planet_ships(state, owner, position)
            or ship_roles.has_chosen_ground_ships(state, owner, position)
        )

    if _ships(player_id):
        return False
    return any(owner != player_id and _ships(owner) for owner in {*system.space_units,
                                                                  *state.players})


def floating_in(state: GameState, player_id: str, position: str) -> dict[str, int]:
    """Struktury pływające gracza w przestrzeni systemu ``{base_type: sztuki}``."""
    system = state.systems.get(position)
    if system is None:
        return {}
    from src.core import rules_hooks
    from src.core.unit_catalog import is_structure

    reg = rules_hooks.bound_registry()
    if reg is None:
        allowed = ("pds", "spacedock")
        return {
            bt: n for bt, n in system.space_units.get(player_id, {}).items()
            if n > 0 and bt in allowed and floats(state, player_id, bt)
        }
    return {
        bt: n for bt, n in system.space_units.get(player_id, {}).items()
        if n > 0 and is_structure(bt, reg) and floats(state, player_id, bt)
    }


def space_structures(state: GameState, player_id: str, position: str) -> dict[str, int]:
    """EVERY structure of the player in the space area ``{base_type: count}``: floating ones and
    structures transported there (Miniaturization, RULES.md 62.29) - both die when blockaded."""
    system = state.systems.get(position)
    if system is None:
        return {}
    from src.core import rules_hooks
    from src.core.unit_catalog import is_structure

    reg = rules_hooks.bound_registry()
    if reg is None:
        allowed = ("pds", "spacedock")
        return {
            bt: n for bt, n in system.space_units.get(player_id, {}).items()
            if n > 0 and bt in allowed
        }
    return {
        bt: n for bt, n in system.space_units.get(player_id, {}).items()
        if n > 0 and is_structure(bt, reg)
    }


def destroy_blockaded(state: GameState, position: str) -> dict[str, dict[str, int]]:
    """Niszczy zablokowane struktury w przestrzeni systemu (MUTUJE ``state``) - pływające i
    przetransportowane (Miniaturization: F_ral_nel miniaturization/2, ⚠️ ASSUMPTION RULES.md 62.29).

    Zwraca ``{gracz: {typ: sztuki}}`` zniszczonych. Wołane w chwilach, w których blokada może
    powstać: wlot statków, koniec walki kosmicznej, zniszczenie statku poza przypisywaniem strat.
    """
    from src.core import unit_ops  # lokalnie: unit_ops importuje ten moduł

    destroyed: dict[str, dict[str, int]] = {}
    system = state.systems.get(position)
    if system is None:
        return destroyed
    for owner in sorted(system.space_units):
        if not is_blockaded(state, owner, position):
            continue
        if space_structures(state, owner, position).get("spacedock", 0) > 0:
            from src.core import capture  # lokalnie: capture importuje ship_roles -> ten moduł

            # A blockaded space dock returns captured units first, then it is destroyed
            # (F_nekro valefar-assimilator 10.1, R_blockaded).
            capture.release_to_blockaders(state, owner, position)
        for base_type, count in sorted(space_structures(state, owner, position).items()):
            unit_ops.remove_units(
                state, system, SPACE, owner, base_type, count, unit_ops.UnitCause.DESTROYED
            )
            destroyed.setdefault(owner, {})[base_type] = count
    return destroyed
