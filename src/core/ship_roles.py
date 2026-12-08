"""Siły naziemne, które są statkami — JEDNO miejsce reguły (RULES.md 43.1a, 62.15).

Z-Grav Eidolon (rewers mecha Naaz-Rokha): „If this unit is in the space area of the active system,
it is also a ship” - tylko w kroku walki kosmicznej, w aktywnym systemie, w przestrzeni
(F_naaz_rokha eidolon 1). Eidolon Maximum (przełom): „This unit is both a ship and ground force”.
Kto ma taką jednostkę, mówi hook FORBID ``combat.space_ground_variant`` (zbiór id wariantów, których
wartości obowiązują) - tu nie ma nazw frakcji.

``finished_combat=True`` pyta o walkę, która właśnie się skończyła (cele „na koniec walki
kosmicznej”: Demonstrate Your Power liczy Z-Grav, który walczył - eidolon 5). Bez flagi rewers już
nie obowiązuje (sprawdzenie pojemności po walce liczy mechy jako ładunek - eidolon 6).
"""

from __future__ import annotations

from src.core import floating_structures, rules_hooks
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit


def chosen_ground_ships(state: GameState, player_id: str, position: str) -> dict[str, int]:
    """Ground forces in the space area chosen to participate in THIS space combat as if they
    were ships (The Alastor, RULES.md 62.24): ``{base type: count}`` from
    ``ActiveCombat.ground_as_ships`` (empty outside that combat)."""
    combat = state.active_combat
    if combat is None or combat.kind != "space" or combat.position != position:
        return {}
    return {bt: n for bt, n in combat.ground_as_ships.get(player_id, {}).items() if n > 0}


def chosen_planet_ground_ships(
    state: GameState, player_id: str, position: str
) -> dict[str, dict[str, int]]:
    """Ground forces ON PLANETS chosen to participate in THIS space combat as if they were ships
    (The Alastor - they stay on their planets): ``{base type: {planet: count}}``."""
    combat = state.active_combat
    if combat is None or combat.kind != "space" or combat.position != position:
        return {}
    chosen = combat.ground_on_planets_as_ships.get(player_id, {})
    return {
        bt: {planet: n for planet, n in by_planet.items() if n > 0}
        for bt, by_planet in chosen.items() if any(n > 0 for n in by_planet.values())
    }


def has_chosen_ground_ships(state: GameState, player_id: str, position: str) -> bool:
    """Whether a ground force chosen by The Alastor still participates in THIS space combat as a
    ship - in the space area or on a planet (it blockades a Floating Factory from a planet too:
    F_saar floating-factory 14.1). False outside that combat."""
    system = state.systems.get(position)
    if system is None:
        return False
    space = system.space_units.get(player_id, {})
    if any(space.get(bt, 0) > 0 for bt in chosen_ground_ships(state, player_id, position)):
        return True
    return any(
        system.planet_units.get(planet, {}).get(player_id, {}).get(bt, 0) > 0
        for bt, by_planet in chosen_planet_ground_ships(state, player_id, position).items()
        for planet in by_planet
    )


def space_ground_variants(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    *,
    finished_combat: bool = False,
) -> dict[str, str]:
    """``{typ bazowy: id wariantu}`` sił naziemnych gracza w przestrzeni systemu, które TERAZ są
    statkami (z wartościami tego wariantu). Pusty słownik = tylko zwykłe statki."""
    if player_id not in state.players:
        return {}
    ctx = {"position": position, "finished_combat": finished_combat}
    found: dict[str, str] = {}
    chosen = {
        **chosen_ground_ships(state, player_id, position),
        **{bt: 1 for bt in chosen_planet_ground_ships(state, player_id, position)},
    }
    if chosen:
        from src.core.combat import resolve_unit_variant  # local: combat imports rules_hooks

        player = state.players[player_id]
        for base_type in sorted(chosen):
            unit = resolve_unit_variant(
                registry, player.faction, player.technologies, base_type,
                player.breakthrough_unlocked, player.breakthrough_flipped,
            )
            if unit is not None:
                found[base_type] = unit.id
    for unit_id in sorted(rules_hooks.forbidden(
        rules_hooks.POINT_COMBAT_SPACE_GROUND_VARIANT, state, player_id, ctx
    )):
        unit = registry.units.get(unit_id)
        if unit is not None and not is_space_unit(unit.base_type):
            found[unit.base_type] = unit.id
    return found


def planet_ships(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str
) -> dict[str, tuple[str, int]]:
    """Siły naziemne gracza NA PLANECIE, które są statkami także tam (Eidolon Maximum: „is
    considered a ship for all relevant game effects”, F_naaz_rokha eidolon-maximum 2.1-2.2):
    ``{typ bazowy: (planeta, sztuki)}``. Z-Grav Eidolon nie - jest statkiem tylko w przestrzeni.

    ⚠️ ASSUMPTION: jeden egzemplarz na typ (Maximum jest jedyny); przy kilku planetach bierzemy
    pierwszą (alfabetycznie), a typ stojący w przestrzeni ma pierwszeństwo.
    """
    system = state.systems.get(position)
    if system is None or player_id not in state.players:
        return {}
    in_space = system.space_units.get(player_id, {})
    found: dict[str, tuple[str, int]] = {}
    for base_type in space_ground_variants(state, registry, player_id, position):
        if base_type in in_space or not floating_structures.ground_moves_as_ship(
            state, player_id, base_type
        ):
            continue
        for planet in sorted(system.planet_units):
            count = system.planet_units[planet].get(player_id, {}).get(base_type, 0)
            if count > 0:
                found[base_type] = (planet, count)
                break
    return found


def has_planet_ships(state: GameState, player_id: str, position: str) -> bool:
    """Czy gracz ma w systemie siłę naziemną-statek na planecie (Eidolon Maximum) - dla blokad,
    przelotu i obowiązkowej walki kosmicznej. Bez zbindowanego rejestru: nie."""
    registry = rules_hooks.bound_registry()
    return registry is not None and bool(planet_ships(state, registry, player_id, position))


def space_ships(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    *,
    finished_combat: bool = False,
) -> dict[str, int]:
    """Statki gracza w przestrzeni systemu ``{typ: sztuki}`` razem z siłami naziemnymi, które są
    teraz statkami (Assault Cannon, Demonstrate Your Power) - także te stojące na planecie
    (Eidolon Maximum: blokuje, liczy się do celów, blokuje doki)."""
    system = state.systems.get(position)
    if system is None:
        return {}
    as_ships = space_ground_variants(
        state, registry, player_id, position, finished_combat=finished_combat
    )
    chosen = chosen_ground_ships(state, player_id, position)
    ships = {
        bt: min(n, chosen.get(bt, n)) for bt, n in system.space_units.get(player_id, {}).items()
        if n > 0 and (is_space_unit(bt) or bt in as_ships)
    }
    for base_type, (_planet, count) in planet_ships(state, registry, player_id, position).items():
        ships[base_type] = ships.get(base_type, 0) + count
    for base_type, by_planet in chosen_planet_ground_ships(state, player_id, position).items():
        if base_type not in chosen:
            ships.pop(base_type, None)  # none of that type chosen in the space area
        ships[base_type] = ships.get(base_type, 0) + sum(by_planet.values())
    return ships


def ground_force_types(state: GameState, player_id: str, position: str) -> frozenset[str]:
    """Statki gracza, które w inwazji w systemie ``position`` lądują i walczą jak siły naziemne
    (Matriarch Naalu: myśliwce - RULES.md 62.16). Hook FORBID ``invasion.ground_force_types``."""
    if player_id not in state.players:
        return frozenset()
    return frozenset(
        bt for bt in rules_hooks.forbidden(
            rules_hooks.POINT_INVASION_GROUND_FORCE_TYPES, state, player_id,
            {"position": position},
        )
        if is_space_unit(bt)
    )


def structure_ground_forces(state: GameState, player_id: str) -> frozenset[str]:
    """Struktury gracza, które są też siłami naziemnymi (Hel-Titan: ``pds`` - RULES.md 62.18).

    Hook FORBID ``units.structure_ground_forces``; bronią planety, walczą na niej i ją utrzymują.
    """
    if player_id not in state.players:
        return frozenset()
    return frozenset(
        rules_hooks.forbidden(rules_hooks.POINT_UNIT_STRUCTURE_GROUND_FORCES, state, player_id)
    )


def ground_force_structures(state: GameState, player_id: str) -> frozenset[str]:
    """Ground forces of the player that are ALSO structures (PAX Letani Behemoth: ``mech``).

    Hook FORBID ``units.ground_force_structures``. The unit keeps every ground-force role (it
    defends, fights and holds the planet), and it is a structure for the two readers that remove
    a structure: ``capture.capturable`` (never captured) and ``invasion.destroyed_structures``
    (a structure destroyed in the ground combat counts for the INVASION/END context). Objective
    scoring does not read it (the card says so; it counts its own ``pds`` / space dock lists).
    """
    if player_id not in state.players:
        return frozenset()
    return frozenset(
        rules_hooks.forbidden(rules_hooks.POINT_UNIT_GROUND_FORCE_STRUCTURES, state, player_id)
    )


def movable_ground_force_types(state: GameState, player_id: str) -> tuple[str, ...]:
    """Ground forces that effects like Decoy Operation / Transit Diodes may relocate without
    transporting: infantry, mechs and structure-ground-forces (Hel-Titan; F_ul heltitan 2)."""
    return ground_types(state, player_id)


def ground_types(state: GameState, player_id: str) -> tuple[str, ...]:
    """THE classification of a player's ground forces: infantry, mechs and the structures that are
    also ground forces (Hel-Titan: its ``pds``, RULES.md 62.18; tirules ``C_agendas.md`` 75).

    One reader for every "ground forces on a planet" rule - X-89's point and its clause-1
    condition, the agenda destructions, Seethe, Devour, Apollo and PAX Direct Hit - so a Hel-Titan
    is a ground force everywhere or nowhere. The hook ``units.structure_ground_forces`` decides
    which structure types qualify (``structure_ground_forces`` below). Distinct from
    ``ground_force_types(state, player, position)``: those are SHIPS that land as ground forces in
    one invasion (Matriarch Naalu).
    """
    return ("infantry", "mech", *sorted(structure_ground_forces(state, player_id)))
