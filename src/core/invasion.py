"""Inwazja: Bombardment → Commit Ground Forces → Space Cannon Defense → Ground Combat →
Establish Control (RULES.md 40).

Krok INVASION akcji taktycznej. Stan w ``GameState.invasion`` (``InvasionState``), podkroki w
``InvasionPhase``. Walka naziemna to istniejący silnik ``core/battle.py`` (kind="ground") — tu
tylko wskazujemy planety do walki i zapamiętujemy wynik (remis → obrońca zachowuje kontrolę).

Funkcje CZYSTE (``state -> state``), rzuty przez ``core/dice.py`` (seedowalne). Twarda walidacja:
``ValueError`` → HTTP 422. Wartości (Bombardment, Planetary Shield, Space Cannon) z WARIANTU
jednostki gracza (``combat.resolve_unit_variant``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    chronicle,
    coexistence,
    control,
    custodians,
    exhaust,
    exploration,
    planet_stats,
    rules_hooks,
    space_cannon,
    spend_scope,
    timing,
    triggers,
    unit_ops,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    InvasionPhase,
    InvasionState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.invasion_bombard import assign_bombard_hits as assign_bombard_hits
from src.core.invasion_bombard import bombard as bombard
from src.core.invasion_bombard import bombard_defender as bombard_defender
from src.core.invasion_bombard import bombard_groups as bombard_groups
from src.core.invasion_bombard import bombard_log_entry as bombard_log_entry
from src.core.invasion_bombard import bombard_modifier as bombard_modifier
from src.core.invasion_bombard import bombard_targets as bombard_targets
from src.core.invasion_bombard import ground_bombarders as ground_bombarders
from src.core.invasion_bombard import plasma_bombard_dice as plasma_bombard_dice
from src.core.invasion_bombard import required_bombard_hits as required_bombard_hits
from src.core.invasion_bombard import split_bombard_key as split_bombard_key
from src.core.invasion_common import (
    _DMZ_REASON,
    _STATION_REASON,
    _defenders,
    _ground_in_zone,
    _inv,
    _phase,
    _system,
)
from src.core.invasion_common import GROUND_FORCES as GROUND_FORCES
from src.core.invasion_common import BombardAssignment as BombardAssignment
from src.core.invasion_common import BombardGroup as BombardGroup
from src.core.invasion_common import _attacker_ignores_shield as _attacker_ignores_shield
from src.core.invasion_common import _ground_units as _ground_units
from src.core.invasion_common import attacker_ground_types as attacker_ground_types
from src.core.invasion_common import planet_infos as planet_infos
from src.core.invasion_common import planet_shield as planet_shield
from src.core.invasion_common import structure_ground_types as structure_ground_types
from src.core.invasion_common import system_planets as system_planets
from src.core.invasion_common import unit_variant as unit_variant
from src.core.invasion_defense import _defense_open
from src.core.invasion_defense import assign_defense_hits as assign_defense_hits
from src.core.invasion_defense import defense_fire as defense_fire
from src.core.invasion_defense import defense_pass as defense_pass
from src.core.invasion_defense import defense_planets as defense_planets
from src.core.invasion_defense import defense_shooters as defense_shooters
from src.core.invasion_defense import required_defense_hits as required_defense_hits
from src.core.invasion_defense import undefended_open as undefended_open
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

# ------------------------------------------------------------------------------ początek


def _enter(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, phase: InvasionPhase
) -> GameState:
    """Wchodzi w podkrok (MUTUJE klon) i pomija te, w których nie ma nic do roboty."""
    new_state = state.clone()
    inv = _inv(new_state)
    inv.phase = phase
    inv.last_commit = {}  # okno „po zaangażowaniu” (Ghost Squad, Parley) żyje tylko w COMMIT
    if phase is InvasionPhase.SPACE_CANNON_DEFENSE and not defense_planets(new_state, registry):
        return _enter(new_state, grid, registry, InvasionPhase.GROUND_COMBAT)
    if phase is InvasionPhase.GROUND_COMBAT and not (
        combat_planets(new_state, registry) or optional_combats(new_state, registry)
    ):
        return _enter(new_state, grid, registry, InvasionPhase.ESTABLISH)
    if phase is InvasionPhase.ESTABLISH:
        return_ships_to_space(new_state)  # Matriarch: myśliwce nie dają kontroli (F_naalu 1)
        _establish_control(new_state, registry)
    return new_state


def return_ships_to_space(state: GameState, planet: str | None = None) -> dict[str, int]:
    """Statki atakującego zaangażowane na planety jak siły naziemne (Matriarch) wracają do
    przestrzeni aktywnego systemu - MUTUJE ``state``. ``planet=None`` = wszystkie planety.

    F_naalu matriarch 1: po walce naziemnej (i najpóźniej przed Establish Control) - nie stoją
    na planecie, więc nie dają kontroli; uszkodzenia jadą razem z jednostkami.
    """
    inv = state.invasion
    system = state.systems.get(inv.position) if inv is not None else None
    if inv is None or system is None:
        return {}
    moved: dict[str, int] = {}
    for target in sorted(system.planet_units):
        if planet is not None and target != planet:
            continue
        for base_type, count in sorted(system.planet_units[target].get(inv.attacker, {}).items()):
            if count > 0 and is_space_unit(base_type):
                unit_ops.transfer_units(
                    state, system, target, system, "space", inv.attacker, base_type, count
                )
                moved[base_type] = moved.get(base_type, 0) + count
    return moved


def _invasion_work(
    state: GameState, grid: HexGrid | None, registry: StaticDataRegistry
) -> tuple[bool, bool]:
    """``(landable, has_bombardment)`` of a started invasion: what ``begin_invasion`` decides on.

    ``state.invasion`` must already be set: ``attacker_ground_types`` (Matriarch, Hel-Titan),
    ``bombard_groups`` and the commit hooks read the invasion. Source: RULES.md 40.1 (I2, I5,
    I7a), R_coexistence 12-13.
    """
    active = state.active_system
    attacker = state.active_player_id
    if active is None or attacker is None:
        return False, False
    system = state.systems.get(active)
    # Matriarch (RULES.md 62.16): myśliwce w przestrzeni też mogą lądować.
    # Stacja kosmiczna nie jest planetą: bez planet w systemie nie ma dokąd lądować.
    has_planet = any(
        not planet_stats.is_space_station(registry, p)
        for p in system_planets(state, registry, active)
    )
    landable = has_planet and system is not None and bool(
        _ground_in_zone(system, "space", attacker, attacker_ground_types(state))
    )
    # RULES.md 40.1 I7a: sporna planeta (siły aktywnego obok cudzych, np. po Crash Landing) też
    # otwiera inwazję - walka naziemna wybucha bez lądowania.
    landable = landable or bool(_contested(state, registry, active, attacker))
    # R_coexistence 12-13: the controller or a coexisting player may choose to start a combat.
    landable = landable or bool(optional_combats(state, registry))
    # Lądowanie prosto z planet (G'hom Sek'kus) - także bez statków i sił w przestrzeni (F_norr).
    landable = landable or rules_hooks.permits(
        rules_hooks.POINT_INVASION_COMMIT_FROM_PLANETS, state, attacker
    )
    # Revenant (RULES.md 62.28): DEPLOY from reinforcements needs no units in the system.
    landable = landable or (has_planet and rules_hooks.permits(
        rules_hooks.POINT_INVASION_DEPLOY_COMMIT, state, attacker, {"position": active}
    ))
    # Tekklar Conditioning (RULES.md 62.1): prosto do Commit Ground Forces, bez Bombardment.
    skip_bombard = rules_hooks.permits(
        rules_hooks.POINT_INVASION_SKIP_BOMBARDMENT, state, attacker
    )
    has_bombard = not skip_bombard and bool(bombard_groups(state, registry, grid))
    return landable, has_bombard


def is_empty_step(
    state: GameState, registry: StaticDataRegistry, grid: HexGrid | None = None
) -> bool:
    """The INVASION step has nothing to begin (nothing to bombard and nothing landable).

    Source: ``R_tactical_action`` notes/1 - the five steps happen in every tactical action
    unless explicitly skipped (only space combat has an explicit skip, rules-reference/3).
    The empty step still raises its ``INVASION/START`` window (Disable, Blitz, Bunker) through
    the generic pause path, but the invasion itself does not open (RULES.md 40.2: ``state.invasion``
    stays ``None``). The probe carries a temporary ``InvasionState`` so hooks that read the
    invasion (Matriarch, Hel-Titan, Bombardment grants) see exactly what ``begin_invasion`` sees.
    """
    if (
        state.tactical_step is not TacticalStep.INVASION
        or state.active_system is None
        or state.active_player_id is None
        or state.invasion is not None
        or state.invasion_resolved
    ):
        return False
    probe = state.clone()
    probe.invasion = InvasionState(
        position=state.active_system, attacker=state.active_player_id
    )
    landable, has_bombard = _invasion_work(probe, grid, registry)
    return not landable and not has_bombard


def begin_invasion(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Otwiera inwazję przy wejściu w krok INVASION (None, gdy nie ma co robić).

    Pomija Bombardment, gdy nikt nie może bombardować, a przy braku sił naziemnych w
    przestrzeni (nic do lądowania) w ogóle nie otwiera okna inwazji.
    """
    active = state.active_system
    attacker = state.active_player_id
    if state.tactical_step is not TacticalStep.INVASION or active is None or attacker is None:
        raise ValueError("Invasion starts in the INVASION step of a tactical action.")
    if state.invasion is not None:
        return state.clone()
    # RULES.md 40.1: krok INVASION jest jeden - zamkniętej inwazji nie otwiera się ponownie.
    if state.invasion_resolved:
        raise ValueError("The invasion of this tactical action is already resolved.")
    new_state = state.clone()
    new_state.invasion = InvasionState(position=active, attacker=attacker)
    landable, has_bombard = _invasion_work(new_state, grid, registry)
    if not landable and not has_bombard:
        new_state.invasion = None
        return new_state
    triggers.fire(
        new_state, GameEvent.INVASION, Moment.START, subject=attacker,
        ctx={"position": active, "player": attacker},
    )
    if has_bombard:
        return new_state
    return _enter(new_state, grid, registry, InvasionPhase.COMMIT)


def destroyed_structures(
    state: GameState, inv: InvasionState
) -> dict[str, dict[str, dict[str, int]]]:
    """Structures the attacker destroyed on the invaded planets in this invasion (``INVASION/END``
    ctx).

    ``{planet: {owner: {base_type: count}}}`` = structures removed by Establish Control
    (``destroyedStructures``), plus ground combat losses that are also structures (PAX Letani
    Behemoth, ``ship_roles.ground_force_structures``; user decision 2026-12-07: any structure the
    attacker destroys on the planet during the invasion counts, ground combat included). Only
    planets taken by THIS invasion appear - not other control changes of the tactical action
    (``GameState.control_changes``).
    """
    from src.core import ship_roles  # lokalnie: ship_roles -> rules_hooks -> hooki

    found: dict[str, dict[str, dict[str, int]]] = {}
    for result in inv.results:
        by_owner = result.get("destroyedStructures") or {}
        if by_owner:
            found[str(result["planet"])] = {
                owner: dict(units) for owner, units in by_owner.items()
            }
    for planet, combat_result in inv.combat_results.items():
        for owner, by_type in (combat_result.get("losses") or {}).items():
            if owner == inv.attacker:
                continue
            structures = {
                base_type: count
                for base_type, count in by_type.items()
                if count > 0 and base_type in ship_roles.ground_force_structures(state, owner)
            }
            if not structures:
                continue
            destroyed = found.setdefault(planet, {}).setdefault(owner, {})
            for base_type, count in structures.items():
                destroyed[base_type] = destroyed.get(base_type, 0) + count
    return found


def clear_invasion(state: GameState) -> GameState:
    """Zamyka inwazję (wyjście z kroku, koniec akcji) — nie rusza jednostek.

    Emituje ``INVASION`` / ``END``: wygasają efekty „do końca inwazji” (Blitz, Bunker, Disable).
    """
    new_state = state.clone()
    custodians.return_token(new_state)  # abandoned landing (RULES.md 52)
    position = new_state.invasion.position if new_state.invasion is not None else None
    if new_state.invasion is not None:
        triggers.fire(
            new_state, GameEvent.INVASION, Moment.END, subject=new_state.invasion.attacker,
            ctx={"position": new_state.invasion.position, "player": new_state.invasion.attacker,
                 "destroyed": destroyed_structures(new_state, new_state.invasion)},
        )
    new_state.invasion = None
    if position is not None:  # units lost after Establish Control (R_coexistence notes 7)
        control.settle_system(new_state, position)
    return new_state


# ----------------------------------------------------------------------- commit ground


def require_commit_allowed(
    state: GameState, committer: str, position: str, planets: list[str]
) -> None:
    """Raises when a toll is still unpaid or another player's ability forbids ``committer`` to
    commit ground forces to ``planets`` in one commit (PERMIT ``invasion.commit_blocked`` -
    Omniopiares: they cannot pay, RULES.md 62.25). The ONE check for both commit paths."""
    triggers.require_tolls_paid(state)
    for pid in sorted(state.players):
        if pid != committer and rules_hooks.permits(
            rules_hooks.POINT_INVASION_COMMIT_BLOCKED, state, pid,
            {"committer": committer, "planets": planets, "position": position},
        ):
            raise ValueError(
                "Another player's ability prevents you from committing ground forces there "
                "(you cannot pay its cost)."
            )


def commit_ground_forces(
    state: GameState,
    registry: StaticDataRegistry,
    commits: dict[str, dict[str, int]],
    galvanized: Mapping[str, Mapping[str, int]] | None = None,
) -> GameState:
    """Ląduje siły naziemne z przestrzeni na planety: ``{planeta: {base_type: liczba}}`` (I2).

    Jednostki od tej chwili stoją NA planecie (liczą się dla efektów gry). Można wołać wiele
    razy; razem nie można zlądować więcej, niż stoi w przestrzeni. Uszkodzenia jadą z
    jednostkami. Kontrolę planety ustala dopiero Establish Control. ``galvanized`` = how many of
    them are galvanized, ``{planet: {type: n}}`` (the owner's choice, RULES.md 62.27).

    Raises:
        ValueError: Zły podkrok, planeta spoza systemu, to nie siła naziemna, brak jednostek.
    """
    # Committing closes the start-of-invasion window (Bunker) - wait out its pause (54.10).
    timing.require_no_reaction_pause(state)  # protective pause (RULES.md 54.10)
    inv = _phase(state, InvasionPhase.COMMIT, "Commit Ground Forces")
    _require_tactical_commit(inv)
    planets = set(system_planets(state, registry, inv.position))
    sealed = custodians.landing_blocked(state, registry, inv.position)
    system = _system(state)
    as_ground = attacker_ground_types(state)  # Matriarch: myśliwce jak siły naziemne (62.16)
    # Parley: siły zwrócone do przestrzeni nie mogą w tej akcji lądować na inną planetę.
    available = {
        bt: n - inv.parley_locked.get(bt, 0)
        for bt, n in _ground_in_zone(system, "space", inv.attacker, as_ground).items()
    }
    wanted: dict[str, int] = {}
    for planet, by_type in commits.items():
        for base_type, count in by_type.items():
            if count <= 0:
                continue
            if planet not in planets:
                raise ValueError(f"{planet} is not a planet of the active system.")
            if planet in sealed:
                raise ValueError(
                    "The Custodians token blocks landing on Mecatol Rex - "
                    "remove it first (spend 6 influence)."
                )
            if planet_stats.is_space_station(registry, planet):
                raise ValueError(_STATION_REASON)
            if planet_stats.is_demilitarized(state, planet):
                raise ValueError(_DMZ_REASON)
            if base_type not in GROUND_FORCES and base_type not in as_ground:
                raise ValueError(f"{base_type} is not a ground force.")
            wanted[base_type] = wanted.get(base_type, 0) + count
    if not wanted:
        raise ValueError("Choose ground forces to commit.")
    require_commit_allowed(
        state, inv.attacker, inv.position, [p for p, by in commits.items() if any(by.values())]
    )
    for base_type, count in wanted.items():
        if count > available.get(base_type, 0):
            raise ValueError(
                f"Only {available.get(base_type, 0)} {base_type} in the space area."
            )

    new_state = state.clone()
    new_inv = _inv(new_state)
    new_system = _system(new_state)
    commit_ctx = {"player": new_inv.attacker, "position": new_inv.position, "units": dict(wanted)}
    new_inv.last_commit = {}  # okno „po zaangażowaniu” dotyczy TEGO zaangażowania
    triggers.fire(
        new_state, GameEvent.UNITS_COMMITTED, Moment.WHEN, subject=new_inv.attacker,
        ctx=commit_ctx,
    )
    for planet, by_type in commits.items():
        for base_type, count in by_type.items():
            if count <= 0:
                continue
            # Lądowanie: z przestrzeni na planetę, uszkodzenia jadą razem z jednostkami.
            unit_ops.transfer_units(
                new_state, new_system, "space", new_system, planet, new_inv.attacker,
                base_type, count,
                galvanized=(galvanized or {}).get(planet, {}).get(base_type),
            )
            landed = new_inv.committed.setdefault(planet, {})
            landed[base_type] = landed.get(base_type, 0) + count
            latest = new_inv.last_commit.setdefault(planet, {})
            latest[base_type] = latest.get(base_type, 0) + count
    _note_custodians_landing(new_state, registry)
    coexistence.void_on_commit(
        new_state, new_inv.position, new_inv.last_commit, new_inv.attacker
    )
    triggers.fire(
        new_state, GameEvent.UNITS_COMMITTED, Moment.AFTER, subject=new_inv.attacker,
        ctx=commit_ctx,
    )
    return new_state


def commit_from_planets(
    state: GameState,
    registry: StaticDataRegistry,
    moves: list[tuple[str, str, str, str]],
) -> GameState:
    """Lądowanie sił naziemnych PROSTO z planet (nie z przestrzeni) — RULES.md 62.1.

    ``moves`` = ``[(pozycja źródła, planeta źródła, base_type, planeta celu)]``; po 1 jednostce na
    wpis. Legalność źródeł (np. „up to 1 from each planet”, sąsiedztwo, żetony) sprawdza efekt
    komponentu, który to umożliwia (G'hom Sek'kus); tu: krok COMMIT, cel w aktywnym systemie,
    Custodians, typ siły naziemnej i dostępność jednostki. Emituje ``UNITS_COMMITTED`` jak zwykłe
    lądowanie.

    Raises:
        ValueError: Zły podkrok, cel spoza aktywnego systemu, brak jednostki na planecie źródła.
    """
    new_state = state.clone()
    apply_commit_from_planets(new_state, registry, moves)
    return new_state


def apply_commit_from_planets(
    new_state: GameState,
    registry: StaticDataRegistry,
    moves: list[tuple[str, str, str, str]],
) -> None:
    """Jak :func:`commit_from_planets`, ale MUTUJE ``new_state`` (efekty komponentów na klonie)."""
    # Committing closes the start-of-invasion window (Bunker) - wait out its pause (54.10).
    timing.require_no_reaction_pause(new_state)  # protective pause (RULES.md 54.10)
    inv = _phase(new_state, InvasionPhase.COMMIT, "Commit Ground Forces")
    _require_tactical_commit(inv)
    planets = set(system_planets(new_state, registry, inv.position))
    sealed = custodians.landing_blocked(new_state, registry, inv.position)
    if not moves:
        raise ValueError("Choose ground forces to commit.")
    require_commit_allowed(
        new_state, inv.attacker, inv.position, sorted({dest for *_rest, dest in moves})
    )
    new_inv = _inv(new_state)
    target_system = _system(new_state)
    wanted: dict[str, int] = {}
    for _pos, _src, base_type, _dest in moves:
        wanted[base_type] = wanted.get(base_type, 0) + 1
    commit_ctx = {"player": new_inv.attacker, "position": new_inv.position, "units": wanted}
    new_inv.last_commit = {}
    triggers.fire(
        new_state, GameEvent.UNITS_COMMITTED, Moment.WHEN, subject=new_inv.attacker,
        ctx=commit_ctx,
    )
    for position, source_planet, base_type, dest in moves:
        if dest not in planets:
            raise ValueError(f"{dest} is not a planet of the active system.")
        if dest in sealed:
            raise ValueError(
                "The Custodians token blocks landing on Mecatol Rex - remove it first."
            )
        if planet_stats.is_space_station(registry, dest):
            raise ValueError(_STATION_REASON)
        if planet_stats.is_demilitarized(new_state, dest):
            raise ValueError(_DMZ_REASON)
        if base_type not in GROUND_FORCES:
            raise ValueError(f"{base_type} is not a ground force.")
        source = new_state.systems.get(position)
        have = (
            source.planet_units.get(source_planet, {}).get(new_inv.attacker, {}).get(base_type, 0)
            if source is not None
            else 0
        )
        if source is None or have <= 0:
            raise ValueError(f"No {base_type} of yours on {source_planet}.")
        unit_ops.transfer_units(
            new_state, source, source_planet, target_system, dest, new_inv.attacker,
            base_type, 1,
        )
        landed = new_inv.committed.setdefault(dest, {})
        landed[base_type] = landed.get(base_type, 0) + 1
        latest = new_inv.last_commit.setdefault(dest, {})
        latest[base_type] = latest.get(base_type, 0) + 1
    _note_custodians_landing(new_state, registry)
    coexistence.void_on_commit(
        new_state, new_inv.position, new_inv.last_commit, new_inv.attacker
    )
    triggers.fire(
        new_state, GameEvent.UNITS_COMMITTED, Moment.AFTER, subject=new_inv.attacker,
        ctx=commit_ctx,
    )


def deploy_planets(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Planets of the active system a unit can be committed to straight from reinforcements."""
    inv = state.invasion
    if inv is None or inv.phase is not InvasionPhase.COMMIT or inv.source:
        return []
    sealed = custodians.landing_blocked(state, registry, inv.position)
    return [
        p for p in sorted(system_planets(state, registry, inv.position))
        if p not in sealed and not planet_stats.is_space_station(registry, p)
        and not planet_stats.is_demilitarized(state, p)
    ]


def apply_deploy_commit(
    state: GameState, registry: StaticDataRegistry, planet: str, base_type: str
) -> None:
    """Commits 1 ``base_type`` from reinforcements to ``planet`` (DEPLOY - Revenant, RULES.md
    62.28): the third commit path, with the same events and checks (MUTATES ``state``)."""
    # Committing closes the start-of-invasion window (Bunker) - wait out its pause (54.10).
    timing.require_no_reaction_pause(state)  # protective pause (RULES.md 54.10)
    if planet not in deploy_planets(state, registry):
        raise ValueError("Choose a planet of the active system you can commit ground forces to.")
    inv = _inv(state)
    require_commit_allowed(state, inv.attacker, inv.position, [planet])
    ctx = {"player": inv.attacker, "position": inv.position, "units": {base_type: 1}}
    inv.last_commit = {}
    triggers.fire(
        state, GameEvent.UNITS_COMMITTED, Moment.WHEN, subject=inv.attacker, ctx=ctx,
    )
    unit_ops.place_units(
        state, _system(state), planet, inv.attacker, base_type, 1, UnitCause.PLACED
    )
    landed = inv.committed.setdefault(planet, {})
    landed[base_type] = landed.get(base_type, 0) + 1
    inv.last_commit = {planet: {base_type: 1}}
    _note_custodians_landing(state, registry)
    coexistence.void_on_commit(state, inv.position, inv.last_commit, inv.attacker)
    triggers.fire(
        state, GameEvent.UNITS_COMMITTED, Moment.AFTER, subject=inv.attacker, ctx=ctx,
    )


# ------------------------------------------------------------------- żeton Custodians


def custodians_block_reason(state: GameState, registry: StaticDataRegistry) -> str | None:
    """Dlaczego aktywny gracz NIE może teraz zdjąć żetonu Custodians (``None`` = może).

    Żeton wolno zdjąć przed Commit Ground Forces (Bombardment albo początek Commit, zanim
    cokolwiek wylądowało), gdy leży na Mecatol Rex i gracz ma siły naziemne do zlądowania.
    """
    inv = _inv(state)
    if not custodians.mecatol_planets(state, registry, inv.position):
        return "This is not the Mecatol Rex system."
    if not custodians.on_board(state):
        return "The Custodians token has already been removed."
    if inv.phase not in (InvasionPhase.BOMBARDMENT, InvasionPhase.COMMIT) or inv.committed:
        return "The token can be removed only before the Commit Ground Forces step."
    in_space = _ground_in_zone(
        _system(state), "space", inv.attacker, attacker_ground_types(state)
    )
    if not any(n > inv.parley_locked.get(bt, 0) for bt, n in in_space.items()):
        return "You need ground forces in orbit to land on Mecatol Rex."
    if all(
        planet_stats.is_demilitarized(state, p)
        for p in custodians.mecatol_planets(state, registry, inv.position)
    ):
        return _DMZ_REASON
    return None


def claim_custodians(
    state: GameState,
    registry: StaticDataRegistry,
    planets: list[str],
    trade_goods: int,
    *,
    commodities_as_trade_goods: bool = False,
) -> GameState:
    """Aktywny gracz zdejmuje żeton Custodians za 6 wpływu (+1 VP, faza agendy w grze).

    Od tej chwili musi zlądować co najmniej jedną siłę naziemną na Mecatol Rex
    (``advance`` nie wypuści z Commit bez tego).

    Raises:
        ValueError: Zły moment, brak sił naziemnych, żeton już zdjęty, zła płatność.
    """
    inv = _inv(state)
    reason = custodians_block_reason(state, registry)
    if reason is not None:
        raise ValueError(reason)
    with spend_scope.commodities_as_trade_goods(inv.attacker, commodities_as_trade_goods):
        new_state = custodians.remove_token(
            state, registry, inv.attacker, planets, trade_goods
        )
    # "If a player cannot commit ground forces ... they cannot remove the token": checked on the
    # state AFTER the payment (a toll may have become unaffordable, RULES.md 62.25).
    mecatol = custodians.mecatol_planets(state, registry, inv.position)
    require_commit_allowed(new_state, inv.attacker, inv.position, mecatol)
    before, after = state.players[inv.attacker], new_state.players[inv.attacker]
    claimed = _inv(new_state)
    claimed.custodians_claimed = True
    claimed.custodians_payment = {
        "planets": list(planets),
        "trade_goods": before.trade_goods - after.trade_goods,
        "commodities": before.commodities - after.commodities,
    }
    return new_state


def cancel_custodians(state: GameState) -> GameState:
    """The active player abandons the landing: token back, VP lost, payment refunded.

    Raises:
        ValueError: No landing is owed (token not removed here, or already landed).
    """
    if _inv(state).custodians_payment is None:
        raise ValueError("The Custodians token cannot be returned now.")
    new_state = state.clone()
    custodians.return_token(new_state)
    return new_state


def _note_custodians_landing(state: GameState, registry: StaticDataRegistry) -> None:
    """A ground force landed on Mecatol Rex: the removal is final (mutates)."""
    inv = _inv(state)
    if inv.custodians_payment is not None and any(
        p in inv.committed for p in custodians.mecatol_planets(state, registry, inv.position)
    ):
        inv.custodians_payment = None


# ------------------------------------------------------------------------- ground combat


def _contested(
    state: GameState, registry: StaticDataRegistry, position: str, attacker: str
) -> list[str]:
    """Planety systemu, na których ``attacker`` i inny gracz mają siły naziemne (I7 / I7a).

    Nie patrzy na ``committed``: siły mogły trafić na planetę bez lądowania (Crash Landing,
    koegzystencja) - walka i tak wybucha w kroku Invasion (decyzja użytkownika, RULES.md 40.1).
    Wyjątek: koegzystencja Z WYBORU (Slumberstate) - ``coexistence.fighting`` (I7b).
    """
    system = state.systems.get(position)
    if system is None:
        return []
    as_ground = attacker_ground_types(state)  # Matriarch: same myśliwce też walczą (62.16)
    declared = state.invasion.declared if state.invasion is not None else {}
    return [
        p
        for p in system_planets(state, registry, position)
        if _ground_in_zone(system, p, attacker, as_ground)
        and coexistence.fighting(
            state, position, p, attacker, _defenders(state, p, position, attacker),
            declared=declared.get(p, []),
        )
    ]


def optional_combats(state: GameState, registry: StaticDataRegistry) -> dict[str, list[str]]:
    """Ground combats the active player MAY start: ``{planet: [opponents]}`` (R_coexistence).

    The controller against a coexisting player (notes 12), a coexisting player against the
    controller (notes 13), and whoever won a combat there against the next coexisting player
    (notes 15). Planets with a combat still to be fought, or where the attacker just chose to
    coexist instead (``coexist_planets``), offer nothing.
    """
    inv = state.invasion
    system = state.systems.get(inv.position) if inv is not None else None
    if inv is None or system is None:
        return {}
    as_ground = attacker_ground_types(state)
    pending = set(_contested(state, registry, inv.position, inv.attacker))
    found: dict[str, list[str]] = {}
    for planet in system_planets(state, registry, inv.position):
        if planet in pending or planet in inv.coexist_planets:
            continue
        if not _ground_in_zone(system, planet, inv.attacker, as_ground):
            continue
        defenders = _defenders(state, planet, inv.position, inv.attacker)
        owner = system.planet_owners.get(planet)
        calm = coexistence.peaceful(state, inv.position, planet)
        won = (inv.combat_results.get(planet) or {}).get("winner") == inv.attacker
        if won or (owner == inv.attacker and inv.attacker not in calm):
            options = [pid for pid in defenders if pid in calm]
        elif inv.attacker in calm and owner != inv.attacker:
            options = [pid for pid in defenders if pid == owner]
        else:
            options = []
        if options:
            found[planet] = options
    return found


def declare_combat(
    state: GameState, registry: StaticDataRegistry, planet: str, opponent: str
) -> GameState:
    """The active player starts a ground combat against a coexisting player or the controller
    (R_coexistence notes 12, 13, 15); the combat is then fought like any other (``combat_planets``).

    Both sides stop coexisting by choice on the planet (notes 16).

    Raises:
        ValueError: Not the Ground Combat step, or that combat may not be started.
    """
    inv = _phase(state, InvasionPhase.GROUND_COMBAT, "Start a ground combat")
    if state.active_combat is not None:
        raise ValueError("A combat is already in progress.")
    if opponent not in optional_combats(state, registry).get(planet, []):
        raise ValueError(f"You may not start a ground combat against that player on {planet}.")
    new_state = state.clone()
    new_inv = _inv(new_state)
    if (inv.combat_results.get(planet) or {}).get("winner") == inv.attacker:
        new_inv.conquered = sorted({*new_inv.conquered, planet})  # notes 15: already gained
    new_inv.declared[planet] = [opponent]
    system = _system(new_state)
    for pid in (new_inv.attacker, opponent):
        coexistence.drop(system, planet, pid)
    return new_state


# ``PendingOffer.ctx`` marker of a decision the invasion waits for (coexist / fight, 62.26).
HOLDS_INVASION = "holds_invasion"


def _require_commit_decisions(state: GameState) -> None:
    for offer in state.pending_offers:
        if offer.ctx.get(HOLDS_INVASION):
            raise ValueError(f"{offer.label}: waiting for that choice first.")


def combat_planets(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Planety, na których atakujący i inny gracz mają siły naziemne — tu toczy się walka (I7)."""
    inv = _inv(state)
    return _contested(state, registry, inv.position, inv.attacker)


# ------------------------------------------------------------------------ establish control


def _establish_control(state: GameState, registry: StaticDataRegistry) -> None:
    """Establish Control (I5) — MUTUJE ``state`` (klon): przejęcie planet, struktury, karta.

    Planety przejęte bez wcześniejszego właściciela są EKSPLOROWANE (RULES.md 46): otwiera się
    okno eksploracji, które blokuje zamknięcie inwazji do rozstrzygnięcia kart.
    """
    inv = _inv(state)
    system = _system(state)
    attacker = state.players.get(inv.attacker)
    results: list[dict[str, Any]] = []
    landed = sorted(set(inv.committed) | set(inv.combat_results))
    own_ground = structure_ground_types(state, inv.attacker)
    new_explored = [
        p for p in landed
        if system.planet_owners.get(p) is None
        and _ground_in_zone(system, p, inv.attacker, own_ground)
        and exploration.explorable(registry, p, state)
    ]
    # Two or more planets gained AND explored: gained one by one (``exploration.pending_gain``).
    deferred = set(new_explored) if len(new_explored) > 1 else set()
    # Planety lądowania + planety walki bez lądowania (Crash Landing - RULES.md 40.1 I7a).
    for planet in landed:
        owner = system.planet_owners.get(planet)
        combat_result = inv.combat_results.get(planet)
        # Hel-Titan atakującego też utrzymuje planetę (struktura i siła naziemna - 62.18).
        own_structures = structure_ground_types(state, inv.attacker)
        attacker_present = bool(_ground_in_zone(system, planet, inv.attacker, own_structures))
        result: dict[str, Any] = {
            "planet": planet,
            "previousOwner": owner,
            "outcome": "lost",
            "destroyedStructures": {},
            "explore": False,
        }
        # Coexisting by choice (Research Team, or earlier effects) and not fought for: the
        # committed units coexist too (R_coexistence notes 4).
        still_calm = (
            combat_result is None
            and inv.attacker in coexistence.peaceful(state, inv.position, planet)
        )
        stays_coexisting = (
            (planet in inv.coexist_planets or still_calm)
            and owner is not None
            and owner != inv.attacker
            and owner in coexistence.players_on(system, planet)
        )
        if attacker_present and owner == inv.attacker:
            result["outcome"] = "already_controlled"
        elif stays_coexisting:  # the controller keeps the planet (R_coexistence notes 2.1)
            result["outcome"] = "coexisting"
        elif attacker_present:
            destroyed: dict[str, dict[str, int]] = {}
            # Assimilate (RULES.md 62.12): struktury wymienia hook „gain control” - nie niszczymy.
            keeps = rules_hooks.permits(
                rules_hooks.POINT_CONTROL_STRUCTURES_REPLACED, state, inv.attacker
            )
            # R_coexistence 15: gracze koegzystujący z wyboru, z którymi nie walczono, zostają
            # na planecie (razem ze strukturami) i koegzystują z nowym kontrolerem.
            fought = (combat_result or {}).get("defender")
            calm = coexistence.peaceful(state, inv.position, planet) - {fought}
            for pid in list(system.planet_units.get(planet, {})):
                if pid == inv.attacker or keeps or pid in calm:
                    continue
                structures = {
                    bt: n
                    for bt, n in system.planet_units[planet][pid].items()
                    if n > 0 and bt not in GROUND_FORCES and not is_space_unit(bt)
                }
                # Struktury przeciwnika znikają przy zdobyciu planety (nie wracają przez rezerwę).
                for bt, n in structures.items():
                    unit_ops.remove_units(
                        state, system, planet, pid, bt, n, UnitCause.DESTROYED
                    )
                if structures:
                    destroyed[pid] = structures
            # Several new planets to explore: each is gained right before its exploration, in
            # the order the player picks (R_exploration, RULES.md 46) - not here.
            if planet not in deferred:
                # Zdobyta planeta zostaje wyczerpana (RULES.md 21/40) - before "after you gain
                # control" abilities (Liberate readies it, RULES.md 62.27).
                control.set_planet_control(
                    state, inv.position, planet, inv.attacker, registry,
                    exhausted=attacker is not None,
                )
            if destroyed:
                # Ślad dla Infiltrate („when you gain control”): struktury zniszczone w tej
                # samej chwili wymienia karta zagrana w oknie zdobycia (RULES.md 53).
                for change in reversed(state.control_changes):
                    if change.get("planet") == planet:
                        change["destroyed"] = {pid: dict(v) for pid, v in destroyed.items()}
                        break
            if attacker is not None and planet not in deferred and owner == inv.attacker:
                # Already the attacker's planet (no control change): exhausted as before.
                exhaust.exhaust_planets(state, inv.attacker, [planet])
            result["outcome"] = "captured"
            if owner is not None and owner in state.players:
                chronicle.record_conquest(state, inv.attacker, owner, planet)
            result["destroyedStructures"] = destroyed
            result["explore"] = planet in deferred or (
                owner is None and exploration.explorable(registry, planet, state)
            )
        elif combat_result is not None and combat_result.get("outcome") == "draw":
            defender = str(combat_result["defender"])
            result["outcome"] = "retained"
            if planet in inv.conquered:  # gained when it won the first combat (notes 15)
                result["outcome"] = "captured"
                control.set_planet_control(state, inv.position, planet, inv.attacker, registry)
            elif owner != defender and defender not in inv.declared.get(planet, []):
                control.set_planet_control(state, inv.position, planet, defender)
        results.append(result)
    # R_coexistence 16: kto walczył, nie koegzystuje już z wyboru (samo lądowanie - notes 4).
    coexistence.end(state, inv.position, set(inv.combat_results), inv.attacker)
    for planet, combat_result in inv.combat_results.items():
        if combat_result.get("defender"):
            coexistence.end(state, inv.position, [planet], str(combat_result["defender"]))
    # R_coexistence 7.2-7.3: control deferred during the invasion passes to a coexisting player.
    control.settle_system(state, inv.position, establish=True, skip=deferred)
    inv.results = results
    explored = [str(r["planet"]) for r in results if r["explore"]]
    if explored:
        exploration.start_exploration(
            state, registry, inv.attacker, inv.position, explored,
            gain={p: attacker is not None for p in deferred},
        )


# --------------------------------------------------------------- inwazja komponentu (62.10)


def _require_tactical_commit(inv: InvasionState) -> None:
    if inv.source:
        raise ValueError(
            "Only the units committed by the ability take part in this invasion "
            "(ground forces in the space area cannot be committed)."
        )


def _has_capacity_ship(state: GameState, system: SystemState, player_id: str) -> bool:
    registry = rules_hooks.bound_registry()
    if registry is None:
        return False
    for base_type, count in system.space_units.get(player_id, {}).items():
        unit = unit_variant(state, registry, player_id, base_type) if count > 0 else None
        if unit is not None and unit.is_ship and (unit.capacity_value or 0) > 0:
            return True
    return False


def _open_component(
    state: GameState,
    attacker: str,
    source: str,
    position: str,
    committed: dict[str, dict[str, int]],
    queue: list[dict[str, Any]],
    *,
    space_cannon_defense: bool,
) -> None:
    """Otwiera inwazję komponentu w systemie ``position`` w kroku COMMIT (MUTUJE ``state``).

    Jednostki już stoją na planetach (zaangażowane przez efekt); okno „po zaangażowaniu”
    (Ghost Squad, Parley) dotyczy tego zaangażowania. Bez zdarzenia startu inwazji i bez
    aktywacji systemu (F_yin Ω). ``space_cannon_defense`` = the PAX Dannel text, which drops the
    official "players cannot use SPACE CANNON" clause: the invasion still resolves that step.
    """
    landed = {planet: dict(by_type) for planet, by_type in committed.items()}
    state.invasion = InvasionState(
        position=position, attacker=attacker, phase=InvasionPhase.COMMIT,
        committed=landed, last_commit={p: dict(b) for p, b in landed.items()},
        source=source, queue=list(queue), space_cannon_defense=space_cannon_defense,
    )
    units: dict[str, int] = {}
    for by_type in landed.values():
        for base_type, count in by_type.items():
            units[base_type] = units.get(base_type, 0) + count
    triggers.fire(
        state, GameEvent.UNITS_COMMITTED, Moment.AFTER, subject=attacker,
        ctx={"player": attacker, "position": position, "units": units},
    )


def start_component_invasion(
    state: GameState,
    attacker: str,
    source: str,
    commits: dict[str, dict[str, dict[str, int]]],
    *,
    space_cannon_defense: bool,
) -> None:
    """Inwazja komponentu poza akcją taktyczną (Quantum Dissemination) — MUTUJE ``state``.

    ``commits`` = ``{pozycja: {planeta: {base_type: n}}}`` jednostek JUŻ postawionych na
    planetach. Systemy rozstrzygane po kolei (kolejność pozycji), każdy w oknie inwazji od kroku
    Commit Ground Forces, potem Ground Combat i Establish Control (RULES.md 62.10).
    ``space_cannon_defense`` = keep the Space Cannon Defense step (PAX Dannel of the Tenth).

    Raises:
        ValueError: Trwa inna inwazja albo brak zaangażowanych jednostek.
    """
    if state.invasion is not None:
        raise ValueError("Another invasion is in progress.")
    order = [pos for pos in sorted(commits) if commits[pos]]
    if not order:
        raise ValueError("No ground forces were committed.")
    queue = [{"position": pos, "committed": commits[pos]} for pos in order[1:]]
    _open_component(
        state, attacker, source, order[0], commits[order[0]], queue,
        space_cannon_defense=space_cannon_defense,
    )


# ------------------------------------------------------------------------------ nawigacja


def begin_forced_combat(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Walka naziemna, której nie zatrzyma koniec tury aktywnego gracza (F_ul coalescence 4).

    Wołane po efekcie kończącym turę (Nullification Field): gdy aktywny gracz ma sporną planetę
    (siły naziemne obok cudzych, np. po Awaken), akcja NIE kończy się od razu - otwiera się
    inwazja tylko z Ground Combat i Establish Control (żadnych innych kroków akcji), a po jej
    zamknięciu ``advance`` kończy akcję i turę. Zwraca ``state`` bez zmian, gdy nie ma walki.
    """
    active = state.active_system
    attacker = state.active_player_id
    if active is None or attacker is None:
        return state.clone()
    new_state = state.clone()
    # ``_contested`` liczy struktury-siły naziemne (Hel-Titan) tylko przy trwającej inwazji.
    new_state.invasion = InvasionState(position=active, attacker=attacker, forced_end=True)
    if not _contested(new_state, registry, active, attacker):
        return state.clone()
    new_state.tactical_step = TacticalStep.INVASION
    new_state.invasion_resolved = False
    return _enter(new_state, grid, registry, InvasionPhase.GROUND_COMBAT)


def _finish_forced_end(
    state: GameState, registry: StaticDataRegistry, attacker: str
) -> GameState:
    """Po walce wymuszonej końcem tury: kończy akcję taktyczną i turę gracza (MUTUJE klon)."""
    from src.core import action_budget, tactical, turn_flow

    ended = tactical.end_tactical_action(state)
    action_budget.mark_turn_ended(ended)
    if (
        ended.pending_window is not None
        or ended.pending_offers
        or ended.pending_strategy is not None  # rest of Warfare resolves first (R_warfare/notes/2)
    ):
        return ended  # reakcje „po akcji taktycznej" rozstrzygają się przed końcem tury
    return turn_flow.end_turn(ended, attacker, registry=registry, forced=True)


def advance(state: GameState, grid: HexGrid, registry: StaticDataRegistry) -> GameState:
    """Przechodzi do następnego podkroku inwazji; z ESTABLISH — zamyka inwazję.

    Raises:
        ValueError: Gdy bieżący podkrok jest nierozstrzygnięty (oczekujące straty, trwa walka,
            niewykorzystane Space Cannon Defense, planeta czeka na walkę).
    """
    # Advancing closes the window it leaves (start of invasion / after units are
    # committed) - wait out its protective pause (RULES.md 54.10, T-0312).
    timing.require_no_reaction_pause(state)  # protective pause (RULES.md 54.10)
    triggers.require_tolls_paid(state)  # Omniopiares (RULES.md 62.25)
    _require_commit_decisions(state)
    inv = _inv(state)
    if inv.phase is InvasionPhase.BOMBARDMENT:
        if inv.bombard_pending:
            raise ValueError("Assign the bombardment hits first.")
        return _enter(state, grid, registry, InvasionPhase.COMMIT)
    if inv.phase is InvasionPhase.COMMIT:
        if inv.custodians_payment is not None:
            raise ValueError(
                "You removed the Custodians token - commit at least one ground force "
                "to Mecatol Rex (or return the token to get your payment back)."
            )
        if not inv.committed and not combat_planets(state, registry):
            # Brak lądowania i spornych planet: od razu do Establish Control — I2 / I7a.
            return _enter(state, grid, registry, InvasionPhase.ESTABLISH)
        if inv.source:
            # Quantum Dissemination: „Players cannot use SPACE CANNON against these units” i tylko
            # Commit / Ground Combat / Establish Control (F_yin Ω, RULES.md 62.10). PAX Dannel
            # drops that clause, so its component invasion keeps the Space Cannon Defense step.
            if inv.space_cannon_defense:
                return _enter(state, grid, registry, InvasionPhase.SPACE_CANNON_DEFENSE)
            return _enter(state, grid, registry, InvasionPhase.GROUND_COMBAT)
        return _enter(state, grid, registry, InvasionPhase.SPACE_CANNON_DEFENSE)
    if inv.phase is InvasionPhase.SPACE_CANNON_DEFENSE:
        if inv.defense_pending:
            raise ValueError("Assign the Space Cannon hits first.")
        if _defense_open(inv, state, registry):
            raise ValueError("Resolve (or decline) Space Cannon Defense on every planet first.")
        return _enter(state, grid, registry, InvasionPhase.GROUND_COMBAT)
    if inv.phase is InvasionPhase.GROUND_COMBAT:
        if state.active_combat is not None:
            raise ValueError("Finish and close the ground combat first.")
        if combat_planets(state, registry):
            raise ValueError("Ground combat is still to be fought on a planet.")
        return _enter(state, grid, registry, InvasionPhase.ESTABLISH)
    if state.exploration is not None:
        raise ValueError("Finish exploring the captured planets first.")
    closed = clear_invasion(state)
    if inv.forced_end:
        return _finish_forced_end(closed, registry, inv.attacker)
    if not inv.source:
        # Zwykła inwazja taktyczna zamknięta - krok INVASION tej akcji jest rozstrzygnięty.
        closed.invasion_resolved = True
    if inv.queue:
        # Inwazja komponentu: kolejny system z kolejki (RULES.md 62.10).
        nxt, *rest = inv.queue
        _open_component(
            closed, inv.attacker, inv.source, str(nxt["position"]), nxt["committed"], rest,
            space_cannon_defense=inv.space_cannon_defense,
        )
    return closed


# ------------------------------------------------- reakcje kart (RULES.md 53.5.d, MUTUJĄ stan)
# Efekty kart akcji grane W REAKCJI na okno inwazji pracują na klonie wołającego (jak
# ``register_effect``), więc poniższe funkcje zmieniają przekazany ``state`` w miejscu.


def parley_return(state: GameState, planet: str) -> dict[str, int]:
    """Parley: return every unit committed to ``planet`` during this invasion to the space
    area of the active system.

    Source: C_action_cards (Parley) - applies to the forces of only ONE planet, and the
    returned units cannot land on another planet during this action (``parley_locked``).
    User decision 2026-12-10: "committed units" = all units committed to that planet during
    this invasion (``committed``) that are still there, not only the last batch. Returns
    ``{base_type: number}`` actually returned.

    Raises:
        ValueError: Wrong substep, or no units committed to the planet this invasion.
    """
    inv = _phase(state, InvasionPhase.COMMIT, "Commit Ground Forces")
    committed = inv.committed.get(planet)
    if not committed:
        raise ValueError(f"No units were committed to {planet}.")
    system = _system(state)
    returned: dict[str, int] = {}
    # Quantum Dissemination (F_yin Ω): bez statków z pojemnością w systemie piechota schodzi z
    # planszy; z nimi wraca do przestrzeni (limit pojemności sprawdzany później).
    to_board = not inv.source or _has_capacity_ship(state, system, inv.attacker)
    for base_type, count in sorted(committed.items()):
        here = _ground_in_zone(system, planet, inv.attacker).get(base_type, 0)
        move = min(count, here)
        if move <= 0:
            continue
        if to_board:
            unit_ops.transfer_units(
                state, system, planet, system, "space", inv.attacker, base_type, move
            )
        else:
            unit_ops.remove_units(state, system, planet, inv.attacker, base_type, move)
        returned[base_type] = move
        landed = inv.committed.get(planet, {})
        landed[base_type] = landed.get(base_type, 0) - move
        if landed[base_type] <= 0:
            del landed[base_type]
        inv.parley_locked[base_type] = inv.parley_locked.get(base_type, 0) + move
    if not returned:
        raise ValueError(f"The committed units are no longer on {planet}.")
    # Every committed unit still on the planet was returned; units destroyed meanwhile are
    # not returned and no longer count as committed to this planet.
    inv.committed.pop(planet, None)
    inv.last_commit.pop(planet, None)
    return returned


def _bombard_log_entry(inv: InvasionState, planet: str) -> dict[str, Any]:
    """Wpis rzutu Bombardment dla klucza trafień (planeta / ``planeta@gracz`` - koegzystencja)."""
    return bombard_log_entry(inv, planet)


def _defense_log_entry(inv: InvasionState, planet: str) -> dict[str, Any]:
    for entry in reversed(inv.log):
        if entry.get("phase") == "DEFENSE" and entry.get("planet") == planet:
            found: dict[str, Any] = entry
            return found
    raise ValueError(f"No Space Cannon Defense roll was made on {planet}.")


def defense_roller(state: GameState, planet: str) -> str:
    """Gracz, który rzucił Space Cannon Defense na ``planet`` (z dziennika inwazji)."""
    return str(_defense_log_entry(_inv(state), planet)["defender"])


def cancel_defense_hits(state: GameState, planet: str, count: int = 1) -> int:
    """Anuluje do ``count`` trafień Space Cannon Defense czekających na ``planet``.

    Bez trafień planeta jest rozstrzygnięta (jak po rzucie bez trafień). Zwraca anulowane.

    Raises:
        ValueError: Brak trafień do przypisania na planecie.
    """
    inv = _inv(state)
    pending = inv.defense_pending.get(planet, 0)
    if pending <= 0:
        raise ValueError(f"There are no Space Cannon hits to cancel on {planet}.")
    cancelled = min(max(0, count), pending)
    entry = _defense_log_entry(inv, planet)
    entry["hits"] = pending - cancelled
    entry["cancelled"] = int(entry.get("cancelled", 0)) + cancelled
    if pending - cancelled > 0:
        inv.defense_pending[planet] = pending - cancelled
    else:
        del inv.defense_pending[planet]
        inv.defense_resolved.append(planet)
    return cancelled


def cancel_bombardment_hits(state: GameState, planet: str, count: int = 1) -> int:
    """Anuluje do ``count`` trafień bombardowania czekających na ``planet`` (Tellurian, 62.18).

    Bez trafień planeta jest rozstrzygnięta jak po rzucie bez trafień. Zwraca anulowane.

    Raises:
        ValueError: Brak trafień bombardowania do przypisania na planecie.
    """
    inv = _inv(state)
    pending = inv.bombard_pending.get(planet, 0)
    if pending <= 0:
        raise ValueError(f"There are no bombardment hits to cancel on {planet}.")
    cancelled = min(max(0, count), pending)
    entry = _bombard_log_entry(inv, planet)
    entry["hits"] = pending - cancelled
    entry["cancelled"] = int(entry.get("cancelled", 0)) + cancelled
    if pending - cancelled > 0:
        inv.bombard_pending[planet] = pending - cancelled
    else:
        del inv.bombard_pending[planet]
    return cancelled


def pending_defense_entries(state: GameState) -> tuple[str, list[dict[str, Any]]] | None:
    """Rzuty Space Cannon Defense czekające na straty jako płaska lista wpisów (kolejność jak
    w :func:`reroll_pending_defense`) i strzelający; ``None`` = brak."""
    inv = state.invasion
    if inv is None or not inv.defense_pending:
        return None
    entries = [_defense_log_entry(inv, p) for p in sorted(inv.defense_pending)]
    flat = [dict(roll) for entry in entries for roll in entry["rolls"]]
    return str(entries[0]["defender"]), flat


def pending_bombardment_entries(state: GameState) -> tuple[str, list[dict[str, Any]]] | None:
    """Rzuty Bombardment czekające na straty (płasko, kolejność jak przy przerzucie)."""
    inv = state.invasion
    if inv is None or not inv.bombard_pending:
        return None
    entries = [_bombard_log_entry(inv, p) for p in sorted(inv.bombard_pending)]
    return inv.attacker, [dict(roll) for entry in entries for roll in entry["rolls"]]


def reroll_pending_defense(
    state: GameState,
    picks: set[tuple[int, int]] | None = None,
    source: tuple[str, str] = ("scramble_frequency", "Scramble Frequency"),
) -> int:
    """Scramble Frequency na Space Cannon Defense: przerzuca kości rzutów czekających na straty.

    ⚠ ZAŁOŻENIE: gdy trafienia czekają na kilku planetach, przerzucane są wszystkie rzuty.
    Planeta bez trafień po przerzucie jest rozstrzygnięta. Zwraca sumę trafień po przerzucie.

    Raises:
        ValueError: Brak rzutu Space Cannon Defense czekającego na przypisanie strat.
    """
    inv = _inv(state)
    planets = sorted(inv.defense_pending)
    if not planets:
        raise ValueError("There is no Space Cannon Defense roll to reroll.")
    entries = [_defense_log_entry(inv, p) for p in planets]
    flat = [dict(roll) for entry in entries for roll in entry["rolls"]]
    roller = str(entries[0]["defender"])
    fresh, total = space_cannon.reroll_entries(
        state, flat, roller=roller, picks=picks, source=source
    )
    cursor = 0
    for planet, entry in zip(planets, entries, strict=True):
        size = len(entry["rolls"])
        mine = fresh[cursor : cursor + size]
        cursor += size
        hits = sum(int(r["hits"]) for r in mine)
        entry.update({"rolls": mine, "hits": hits, "rerolled": True})
        if hits > 0:
            inv.defense_pending[planet] = hits
        else:
            del inv.defense_pending[planet]
            inv.defense_resolved.append(planet)
    return total


def reroll_pending_bombardment(
    state: GameState,
    picks: set[tuple[int, int]] | None = None,
    source: tuple[str, str] = ("scramble_frequency", "Scramble Frequency"),
) -> int:
    """Scramble Frequency na Bombardment: przerzuca kości rzutów czekających na straty.

    ⚠ ZAŁOŻENIE: przerzucane są rzuty wszystkich planet, na których trafienia wciąż czekają na
    przypisanie (to jedno użycie Bombardment). Planeta bez trafień po przerzucie jest wolna.
    Zwraca sumę trafień po przerzucie.

    Raises:
        ValueError: Brak rzutu Bombardment czekającego na przypisanie strat.
    """
    inv = _inv(state)
    planets = sorted(inv.bombard_pending)
    if not planets:
        raise ValueError("There is no Bombardment roll to reroll.")
    entries = [_bombard_log_entry(inv, p) for p in planets]
    flat = [dict(roll) for entry in entries for roll in entry["rolls"]]

    def multiplier(roll: dict[str, Any]) -> int:
        return rules_hooks.modify(
            rules_hooks.POINT_COMBAT_HIT_MULTIPLIER, state, inv.attacker, 1,
            {"kind": "bombardment", "base_type": roll.get("baseType")},
        )

    fresh, total = space_cannon.reroll_entries(
        state, flat, roller=inv.attacker, multiplier=multiplier, picks=picks, source=source
    )
    cursor = 0
    for planet, entry in zip(planets, entries, strict=True):
        size = len(entry["rolls"])
        mine = fresh[cursor : cursor + size]
        cursor += size
        hits = sum(int(r["hits"]) for r in mine)
        entry.update({"rolls": mine, "hits": hits, "rerolled": True})
        if hits > 0:
            inv.bombard_pending[planet] = hits
        else:
            del inv.bombard_pending[planet]
    return total
