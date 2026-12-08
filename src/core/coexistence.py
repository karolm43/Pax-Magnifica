"""Coexistence (block I4) — R_coexistence, RULES.md 40.1 (I7b).

Coexistence is DERIVED from the board: one player controls a planet (``planet_owners``) and every
other player with ground forces or structures on it is coexisting there (R_coexistence notes 2).
Control is sticky (RULES.md 23) while the controller has units there; when it has none left,
control passes to a coexisting player (R_coexistence notes 7, ``control.settle_planet``).

On top of that, ``SystemState.coexisting`` lists the players who coexist BY CHOICE of an effect
(Slumberstate Computing: "you may choose for your units to coexist instead"). Only they are
exempt from the forced ground combat of RULES.md 40.1 I7a; units that merely share a planet
(Crash Landing, Exchange Program) still fight when the planet's system is invaded.

Low layer: depends only on the game state (used by ``battle``, ``invasion``, hooks).
"""

from __future__ import annotations

from collections.abc import Iterable

from src.core import active_effects, rules_hooks
from src.core.game_state import GameState, SystemState
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.unit_catalog import is_space_dock, is_space_unit


def players_on(system: SystemState | None, planet: str) -> set[str]:
    """Players (not the neutral units) with ground forces or structures on ``planet``."""
    if system is None:
        return set()
    return {
        pid
        for pid, by_type in system.planet_units.get(planet, {}).items()
        if pid != NEUTRAL_PLAYER_ID
        and any(n > 0 and not is_space_unit(bt) for bt, n in by_type.items())
    }


# Structures that R_pds/4 and R_space_dock/4 destroy when left without ground forces
# (``capture.STRUCTURES`` holds the same set for its own purposes).


def _has_ground_forces(units: dict[str, int]) -> bool:
    """Any infantry/mech on the planet (everything planet-bound that is not a structure)."""
    reg = rules_hooks.bound_registry()
    if reg is None:
        return any(n > 0 and bt != "pds" and bt != "spacedock" for bt, n in units.items())
    return any(n > 0 and bt != "pds" and not is_space_dock(bt, reg) for bt, n in units.items())


def exposed_structures(
    system: SystemState | None, planet: str, player_id: str
) -> dict[str, int]:
    """Structures of ``player_id`` that must be destroyed on ``planet`` (R_pds/4, R_space_dock/4).

    A structure is destroyed as soon as it is on a planet that has none of its owner's ground
    forces and at least one unit of another player (neutral units are nobody's - RULES.md 50).
    Empty when the owner still has ground forces there.
    """
    if system is None:
        return {}
    on_planet = system.planet_units.get(planet, {})
    own = on_planet.get(player_id, {})
    if _has_ground_forces(own):
        return {}
    others = [
        pid for pid, units in on_planet.items()
        if pid != player_id and pid != NEUTRAL_PLAYER_ID and any(n > 0 for n in units.values())
    ]
    if not others:
        return {}
    reg = rules_hooks.bound_registry()
    if reg is None:
        return {bt: n for bt, n in own.items() if n > 0 and (bt == "pds" or bt == "spacedock")}
    return {bt: n for bt, n in own.items() if n > 0 and (bt == "pds" or is_space_dock(bt, reg))}


def destroy_exposed_structures(
    state: GameState, position: str, planet: str
) -> dict[str, dict[str, int]]:
    """Destroys every structure left without ground forces next to another player's units.

    R_pds/4 and R_space_dock/4: such a structure is destroyed "ever" it is on that planet.
    Thunder's Edge 4.1/4.2 keep the CONTROL question separate (``control.settle_planet`` takes
    the players present BEFORE this call, so a structure-only controller keeps the planet).
    MUTATES ``state``; returns ``{player: {base_type: count}}``.

    A structure that is ALSO a ground force (Hel-Titan, RULES.md 62.18) is never exposed: it is a
    ground force of its owner, so it defends the planet like infantry does (tirules
    ``C_agendas.md`` 75; T-0240 - the one classification in ``ship_roles.ground_types``). This is
    not an X-89 destination: the unit is simply not destroyed.
    """
    system = state.systems.get(position)
    if system is None:
        return {}
    destroyed: dict[str, dict[str, int]] = {}
    for player_id in sorted(system.planet_units.get(planet, {})):
        removed = exposed_structures(system, planet, player_id)
        if not removed:
            continue
        from src.core import (
            ship_roles,  # lokalnie: ship_roles -> rules_hooks -> hooki
            unit_ops,  # lokalnie: unit_ops importuje ten moduł
        )

        ground = ship_roles.ground_types(state, player_id)
        for base_type, count in sorted(removed.items()):
            if base_type in ground:
                continue  # a Hel-Titan is a ground force: it holds the planet, never exposed
            unit_ops.remove_units(
                state, system, planet, player_id, base_type, count,
                unit_ops.UnitCause.DESTROYED, settle=False,
            )
            destroyed.setdefault(player_id, {})[base_type] = count
    return destroyed


def coexisting_players(state: GameState, position: str, planet: str) -> list[str]:
    """Players coexisting on ``planet``: units on it, but not its controller (notes 2)."""
    system = state.systems.get(position)
    owner = system.planet_owners.get(planet) if system is not None else None
    return sorted(players_on(system, planet) - {owner} if owner else set())


def is_coexisting(state: GameState, position: str, planet: str, player_id: str) -> bool:
    return player_id in coexisting_players(state, position, planet)


def partners(state: GameState, player_id: str) -> set[str]:
    """Players ``player_id`` is coexisting with: they share a planet and one of the two does not
    control it (Slumberstate Computing: "for each player you are coexisting with")."""
    found: set[str] = set()
    for position, system in state.systems.items():
        for planet in system.planet_units:
            present = players_on(system, planet)
            if player_id not in present or len(present) < 2:
                continue
            owner = system.planet_owners.get(planet)
            for other in present - {player_id}:
                if owner != player_id or other in coexisting_players(state, position, planet):
                    found.add(other)
    return {pid for pid in found if pid in state.players}


# Persistent effect (tactical action, owner = coexisting player, data ``planet``): the choice to
# coexist holds only while it commits no other units there (Slumberstate Computing).
UNLESS_COMMIT = "coexistence:unless_commit"


def void_on_commit(state: GameState, position: str, planets: Iterable[str], player_id: str) -> None:
    """``player_id`` committed ground forces to ``planets``: choices made "if you commit no other
    units" end (MUTATES ``state``)."""
    system = state.systems.get(position)
    if system is None:
        return
    conditional = {
        str(effect.data.get("planet"))
        for effect in active_effects.effects_for(state, player_id, UNLESS_COMMIT)
        if effect.owner == player_id and effect.data.get("position") == position
    }
    for planet in set(planets) & conditional:
        drop(system, planet, player_id)


def peaceful(state: GameState, position: str, planet: str) -> set[str]:
    """Players who CHOSE to coexist on ``planet`` and still have units there.

    Normally they do not control the planet. The one exception is a controller that entered
    coexistence on its own planet during an invasion: it keeps control until Establish Control
    (R_coexistence notes 7.3, ``pending_controller``) and is already exempt from the combat.
    """
    system = state.systems.get(position)
    if system is None:
        return set()
    return set(system.coexisting.get(planet, [])) & players_on(system, planet)


def pending_controller(system: SystemState, planet: str) -> str | None:
    """The controller of ``planet`` that chose to coexist on it but still holds control
    (R_coexistence notes 7.3: control passes in the Establish Control step), else ``None``."""
    owner = system.planet_owners.get(planet)
    return owner if owner is not None and owner in system.coexisting.get(planet, []) else None


def drop(system: SystemState, planet: str, player_id: str) -> None:
    """``player_id`` no longer coexists by choice on ``planet`` (it gained control of it, or it
    stayed alone there - R_coexistence notes 7, 7.3). MUTATES ``system``."""
    listed = [pid for pid in system.coexisting.get(planet, []) if pid != player_id]
    if listed:
        system.coexisting[planet] = listed
    else:
        system.coexisting.pop(planet, None)


def choose(state: GameState, position: str, planet: str, player_id: str) -> None:
    """``player_id`` coexists on ``planet`` by choice (MUTATES ``state``).

    A player that does not control the planet: the controller keeps it (notes 2.1).
    The controller itself (notes 2.2, R_control rules-reference/5.3): another player with units
    there gains control, exhausted - at once, or in the Establish Control step when the choice
    is made during an invasion of that system (notes 7.3, ``control.settle_planet``). With no
    other player's units on the planet there is nobody to coexist with: nothing happens.
    """
    system = state.systems[position]
    if system.planet_owners.get(planet) == player_id and not (
        players_on(system, planet) - {player_id}
    ):
        return
    listed = system.coexisting.setdefault(planet, [])
    if player_id not in listed:
        listed.append(player_id)
        listed.sort()
        from src.core import triggers  # local: triggers imports hooks that import this module
        from src.core.game_events import GameEvent, Moment

        # Timing event "units coexist" (Oceanbound, RULES.md 54).
        triggers.fire(state, GameEvent.UNITS_COEXIST, Moment.WHEN, subject=player_id,
                      ctx={"player": player_id, "position": position, "planet": planet})
    if system.planet_owners.get(planet) == player_id:
        from src.core import control  # local: control imports this module

        control.settle_planet(state, position, planet)


def end(state: GameState, position: str, planets: Iterable[str], player_id: str) -> None:
    """``player_id`` stops coexisting by choice on ``planets`` (starts a ground combat - notes 16;
    MUTATES ``state``). Also drops entries left by players who are gone."""
    system = state.systems.get(position)
    if system is None:
        return
    for planet in planets:
        listed = [
            pid for pid in system.coexisting.get(planet, [])
            if pid != player_id and pid in peaceful(state, position, planet)
        ]
        if listed:
            system.coexisting[planet] = listed
        else:
            system.coexisting.pop(planet, None)


def fighting(
    state: GameState,
    position: str,
    planet: str,
    attacker: str,
    candidates: Iterable[str],
    *,
    declared: Iterable[str] = (),
) -> list[str]:
    """Which of ``candidates`` (other players with ground forces on ``planet``) the attacker
    fights in the Invasion step (RULES.md 40.1 I7b).

    - An attacker coexisting by choice does not have to fight anyone, committed forces or not
      (R_coexistence notes 4: units added to coexisting ones coexist too).
    - Otherwise players coexisting by choice stay out of the combat and remain coexisting
      (notes 14: an invader fights the controller).
    - ``declared``: players the attacker CHOSE to start a ground combat against (notes 12, 13,
      15; ``invasion.declare_combat``) - they fight in either case.
    """
    others = sorted(set(candidates) - {attacker})
    chosen = set(declared)
    calm = peaceful(state, position, planet)
    if attacker in calm:
        return [pid for pid in others if pid in chosen]
    return [pid for pid in others if pid not in calm or pid in chosen]
