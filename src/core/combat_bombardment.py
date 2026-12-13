"""BOMBARDMENT w trakcie walki naziemnej (Harrow, RULES.md 62.12).

„At the end of each round of ground combat: Your ships in the active system may use their
BOMBARDMENT abilities against your opponent's ground forces on the planet.” Rdzeń bez wiedzy o
frakcji: kto bombarduje i kiedy, decyduje hook; tu są grupy jednostek, cel i rzut.

Rulingi (F_lizix, R_bombardment): Planetary Shield blokuje (chyba że war sun / 2RAM -
``invasion.planet_infos``); w walce naziemnej KAŻDA jednostka z Bombardment w systemie może
strzelać w planetę walki; Annihilator spoza tej walki też (``invasion.ground_bombarders``);
modyfikatory jak w kroku Bombardment (Bunker, mnożnik X-89, okno ``UNIT_ABILITY_USED/AFTER``).

Rzut trafia do dziennika walki (wpis ``phase="BOMBARDMENT"``): okno walki naziemnej zostaje
otwarte, a front pokazuje go fizycznymi kośćmi i salwą z orbity (``BattleOverlay``). Przed
rzutem trwa okno „when … units make a roll for a unit ability” (Strike Wing Ambuscade):
oferta zdolności zarejestrowana przez :func:`register_roll_offer` czeka na decyzję gracza.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    extra_dice,
    galvanize,
    invasion,
    invasion_bombard,
    rules_hooks,
    timing,
    triggers,
    unit_abilities,
)
from src.core.dice import DIE_SIDES, count_hits, next_rng
from src.core.game_events import GameEvent, Moment
from src.core.game_state import ActiveCombat, GameState
from src.core.invasion import BombardGroup
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit

ABILITY = "bombardment"
LOG_PHASE = "BOMBARDMENT"  # wpis dziennika walki (okno bitwy animuje go jak salwę z orbity)
_ROLL_OFFERS: set[str] = set()  # etykiety ofert, które rzucają Bombardment w walce


def register_roll_offer(label: str) -> None:
    """Oferta o tej etykiecie (np. „Harrow”) = zapowiedziany rzut Bombardment w walce."""
    _ROLL_OFFERS.add(label)


def pending_roller(state: GameState) -> str | None:
    """Gracz, którego oferta rzutu Bombardment w walce czeka teraz na decyzję (albo ``None``)."""
    if ground_combat(state) is None:
        return None
    return next(
        (o.player_id for o in state.pending_offers if o.label in _ROLL_OFFERS), None
    )


def ground_combat(state: GameState) -> ActiveCombat | None:
    """Trwająca walka naziemna w inwazji (albo ``None``)."""
    combat = state.active_combat
    if combat is None or combat.kind != "ground" or not combat.planet:
        return None
    if state.invasion is None or state.invasion.position != combat.position:
        return None
    return combat


def groups(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[BombardGroup]:
    """Jednostki gracza z Bombardment w aktywnym systemie walki: statki + siły naziemne
    bombardujące „jak statek”, które nie walczą na planecie tej walki."""
    combat = ground_combat(state)
    if combat is None or unit_abilities.blocked(state, player_id, combat.position, registry):
        return []  # Entropic Scar: brak BOMBARDMENT w bliźnie (RULES.md 1.5)
    system = state.systems[combat.position]
    units = {
        bt: n for bt, n in system.space_units.get(player_id, {}).items()
        if n > 0 and is_space_unit(bt)
    }
    units.update(invasion.ground_bombarders(state, player_id, combat.position,
                                            exclude_planet=combat.planet))
    found: list[BombardGroup] = []
    for bt, count in sorted(units.items()):
        unit = invasion.unit_variant(state, registry, player_id, bt)
        if unit is None or not unit.bombard_hits_on or unit.bombard_hits_on <= 0:
            continue
        found.append(BombardGroup(
            base_type=bt, unit_id=unit.id, name=unit.name, count=count,
            hits_on=unit.bombard_hits_on, dice_per_unit=unit.bombard_die_count or 1,
            galvanized=galvanize.of_type(system, player_id, bt, skip_zone=combat.planet),
        ))
    return found


def target_open(state: GameState, registry: StaticDataRegistry, player_id: str) -> bool:
    """Planeta walki jest celem: przeciwnik ma tam siły naziemne, tarcza nie blokuje."""
    combat = ground_combat(state)
    if combat is None:
        return False
    info = next(
        (i for i in invasion.planet_infos(state, registry) if i.planet == combat.planet), None
    )
    opponent = combat.defender if combat.attacker == player_id else combat.attacker
    system = state.systems[combat.position]
    # Hel-Titan (struktura i siła naziemna) jest celem, gdy tarcza nie blokuje (F_ul hel-titan 5).
    targets = ("infantry", "mech", *sorted(invasion.structure_ground_types(state, opponent)))
    has_ground = any(
        system.planet_units.get(combat.planet or "", {}).get(opponent, {}).get(bt, 0) > 0
        for bt in targets
    )
    return info is not None and not info.shielded and has_ground


def extra_sources(state: GameState, player_id: str) -> list[extra_dice.ExtraDie]:
    """Źródła dodatkowych kości bombardowania gracza (Plasma Scoring, commander Argent…)."""
    combat = ground_combat(state)
    position = combat.position if combat is not None else ""
    return extra_dice.sources(
        state, player_id, rules_hooks.POINT_BOMBARDMENT_EXTRA_DICE, {"position": position}
    )


def roll(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    picks: Mapping[str, str] | None = None,
    *,
    label: str = "Bombardment",
) -> int:
    """Rzut wszystkich grup na planetę walki (MUTUJE klon). Zwraca liczbę trafień.

    ``picks`` = ``{źródło dodatkowej kości: grupa | "auto" | "none"}`` (``extra_dice.assign``).

    Raises:
        ValueError: Brak walki naziemnej, celu albo jednostek z Bombardment.
    """
    # HOOK-CANDIDATE (T-0448): Assail's feed note per rolled group (local import: the faction
    # hooks module sits above this layer).
    from src.core.hooks.factions import firmament

    # This roll closes Ambuscade's before-the-roll window (Harrow): the pause waits (T-0401).
    timing.require_no_reaction_pause(state)
    combat = ground_combat(state)
    if combat is None or not combat.planet:
        raise ValueError("Bombardment during combat needs an ongoing ground combat.")
    if not target_open(state, registry, player_id):
        raise ValueError("The planet cannot be bombarded.")
    rolling = groups(state, registry, player_id)
    if not rolling:
        raise ValueError("No unit can bombard the planet.")
    planet = combat.planet
    bonus = extra_dice.assign(
        extra_sources(state, player_id), {g.base_type: g.hits_on for g in rolling}, picks
    )
    modifier = invasion.bombard_modifier(state, planet)
    multiplier = rules_hooks.modify(
        rules_hooks.POINT_COMBAT_HIT_MULTIPLIER, state, player_id, 1, {"kind": ABILITY},
    )
    # The opponent ``bombard_modifier`` read Assail against: the planet's owner (T-0448).
    planet_owner = state.systems[combat.position].planet_owners.get(planet)
    rng = next_rng(state)
    entries: list[dict[str, Any]] = []
    hits = 0
    for group in rolling:
        extra = bonus.get(group.base_type, 0)
        dice = [rng.randint(1, DIE_SIDES) for _ in range(group.total_dice + extra)]
        firmament.note_assail(
            state, player_id, planet_owner, ABILITY, len(dice),
            firmament.assail_modifier(state, player_id, planet_owner),
        )
        group_hits = count_hits([d + modifier for d in dice], group.hits_on) * multiplier
        hits += group_hits
        entry: dict[str, Any] = {
            "baseType": group.base_type, "name": group.name, "hitsOn": group.hits_on,
            "modifier": modifier, "dice": dice, "hits": group_hits,
        }
        if extra:
            entry["extraDice"] = extra
        entries.append(entry)
    opponent = combat.defender if combat.attacker == player_id else combat.attacker
    cancelled = invasion_bombard.cancelled_hits(state, planet, opponent, combat.position, hits)
    hits -= cancelled
    combat.log = [*combat.log, {
        "round": combat.round, "phase": LOG_PHASE, "label": label,
        "rolls": {player_id: entries, opponent: []},
        "hits": {player_id: hits, opponent: 0},
        "losses": {}, "sustained": {},
        **({"cancelled": cancelled} if cancelled else {}),
    }]
    triggers.fire(
        state, GameEvent.UNIT_ABILITY_USED, Moment.AFTER, subject=player_id,
        ctx={"ability": ABILITY, "player": player_id, "position": combat.position,
             "planets": [planet]},
    )
    return hits


def fixed_roll(
    state: GameState,
    player_id: str,
    against: str,
    hits_on: int,
    dice_count: int,
    *,
    label: str,
) -> int:
    """A component's own BOMBARDMENT roll in the ground combat (Proxima Targeting VI: "BOMBARDMENT
    8 (x3)", RULES.md 62.27) against ``against``'s ground forces on the combat planet - MUTATES.

    Bombardment modifiers of the planet's controller (Bunker), hit multipliers of the roller
    (X-89) and cancels of the target (``bombardment.cancel_hits``) apply as to any BOMBARDMENT
    roll; ``against`` may be the roller itself. Logged like Harrow (physical dice in the battle
    window), with ``target`` ("own"/"enemy") and ``cancelled`` (hits the target stopped, after
    modifiers) so the window draws the right side without guessing (T-0156). Returns the hits
    that ``against`` must assign.
    """
    # HOOK-CANDIDATE (T-0448): Assail's feed note for this roll group (local import: the
    # faction hooks module sits above this layer).
    from src.core.hooks.factions import firmament

    combat = ground_combat(state)
    if combat is None or not combat.planet:
        raise ValueError("This BOMBARDMENT roll needs an ongoing ground combat.")
    planet = combat.planet
    modifier = invasion.bombard_modifier(state, planet) if against != player_id else 0
    multiplier = rules_hooks.modify(
        rules_hooks.POINT_COMBAT_HIT_MULTIPLIER, state, player_id, 1, {"kind": ABILITY},
    )
    rng = next_rng(state)
    dice = [rng.randint(1, DIE_SIDES) for _ in range(max(0, dice_count))]
    planet_owner = state.systems[combat.position].planet_owners.get(planet)
    firmament.note_assail(
        state, player_id, planet_owner, ABILITY, len(dice),
        firmament.assail_modifier(state, player_id, planet_owner)
        if against != player_id else 0,
    )
    produced = count_hits([d + modifier for d in dice], hits_on) * multiplier
    cancelled = invasion_bombard.cancelled_hits(state, planet, against, combat.position, produced)
    hits = produced - cancelled
    other = combat.defender if combat.attacker == player_id else combat.attacker
    entry: dict[str, Any] = {
        "baseType": "", "name": label, "hitsOn": hits_on, "modifier": modifier, "dice": dice,
        "hits": hits,
    }
    # ``target`` says which side the roll aimed at, not the player: the battle window draws the
    # second Proxima roll onto the roller's own forces (T-0156).
    target = "own" if against == player_id else "enemy"
    combat.log = [*combat.log, {
        "round": combat.round, "phase": LOG_PHASE, "label": label, "target": target,
        "rolls": {player_id: [entry], other: []},
        "hits": {player_id: hits, other: 0},
        "losses": {}, "sustained": {},
        **({"cancelled": cancelled} if cancelled else {}),
    }]
    return hits
