"""Inwazja: bombardowanie (Bombardment) — grupy, cele, rzuty i przydział trafień (RULES.md 52).

Wydzielone z ``invasion.py``; warstwa pod przebiegiem inwazji."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from src.core import (
    ability_notes,
    battle,
    board_graph,
    chronicle_log,
    destruction,
    exploration,
    extra_dice,
    galvanize,
    rules_hooks,
    timing,
    triggers,
    unit_abilities,
)
from src.core.dice import count_hits, roll_dice
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    InvasionPhase,
    InvasionState,
)
from src.core.hex_grid import HexGrid
from src.core.invasion_common import (
    BombardAssignment,
    BombardGroup,
    _defenders,
    _ground_units,
    _inv,
    _phase,
    _sustain_events,
    _system,
    planet_infos,
    unit_variant,
)
from src.core.neutral import NEUTRAL_PLAYER_ID, decision_maker
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit

# ------------------------------------------------------------------------- bombardment

_TARGET_SEP = "@"  # klucz trafień: "planeta@gracz" przy kilku obrońcach (koegzystencja)


def split_bombard_key(key: str) -> tuple[str, str | None]:
    """Klucz ``bombard_pending`` -> (planeta, gracz-cel albo ``None``)."""
    planet, sep, target = key.partition(_TARGET_SEP)
    return planet, (target if sep else None)


def pending_key(inv: InvasionState, planet: str, defender: str | None = None) -> str:
    """Klucz trafień czekających na ``planet`` (dla ``defender`` przy koegzystencji)."""
    if defender is not None and f"{planet}{_TARGET_SEP}{defender}" in inv.bombard_pending:
        return f"{planet}{_TARGET_SEP}{defender}"
    return planet


def bombard_target(state: GameState, planet: str, wanted: str | None) -> str | None:
    """Gracz, którego jednostki na ``planet`` dostają trafienia (R_coexistence 11).

    With several defenders the bombarding player MUST name one (user decision 2026-11-30, no
    "Auto"); a single defender needs no choice. The named player must have ground forces there.
    """
    inv = _inv(state)
    defenders = _defenders(state, planet, inv.position, inv.attacker)
    if wanted is not None:
        if wanted not in defenders:
            raise ValueError(f"That player has no ground forces on {planet} to bombard.")
        return wanted
    if len(defenders) > 1:
        raise ValueError(f"Choose whose units each bombarding unit on {planet} targets.")
    return defenders[0] if defenders else None


def bombard_targets(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Planety, które wolno bombardować: cudze siły naziemne i brak tarczy (I3/I4).

    X-89 ΩΩ (hook PERMIT) dodaje planety kontrolowane przez INNEGO gracza, ale bez sił
    naziemnych (C_technology: "may roll for bombardment against a planet that contains no
    ground forces"). ⚠ ZAŁOŻENIE: planeta niczyja i własna atakującego nie są celem.
    """
    attacker = _inv(state).attacker
    empty_ok = rules_hooks.permits(rules_hooks.POINT_BOMBARD_EMPTY_PLANETS, state, attacker)
    # Conventions of War (FORBID cech planet): bez BOMBARDMENT na planetach kulturowych.
    # PAX 2RAM: "game effects cannot prevent you from using BOMBARDMENT" - the ban is ignored.
    banned = (
        frozenset()
        if rules_hooks.permits(
            rules_hooks.POINT_BOMBARDMENT_PREVENTION_IMMUNE, state, attacker
        )
        else rules_hooks.forbidden(
            rules_hooks.POINT_BOMBARDMENT_FORBIDDEN_TRAITS, state, attacker
        )
    )
    return [
        i.planet
        for i in planet_infos(state, registry)
        if not i.shielded
        and (i.defenders or (empty_ok and i.owner is not None and i.owner != attacker))
        and not (banned and banned & set(exploration.planet_traits(registry, i.planet, state)))
    ]


def granted_bombard_hits_on(state: GameState) -> int | None:
    """Próg trafień Bombardment nadanego statkom bez niego (Blitz) albo ``None`` (brak efektu)."""
    values = rules_hooks.forbidden(
        rules_hooks.POINT_BOMBARDMENT_GRANTED, state, _inv(state).attacker
    )
    numbers = [int(v) for v in values if str(v).isdigit()]
    return min(numbers) if numbers else None


def bombard_modifier(state: GameState, planet: str) -> int:
    """Modyfikator wyniku kości bombardowania przeciw planecie (Bunker kontrolującego: -4)."""
    inv = _inv(state)
    owner = _system(state).planet_owners.get(planet)
    if owner is None or owner == inv.attacker:
        return 0
    return rules_hooks.modify(
        rules_hooks.POINT_BOMBARDMENT_ROLL_MODIFIER, state, owner, 0,
        {"planet": planet, "attacker": inv.attacker},
    ) + rules_hooks.roll_vs(state, inv.attacker, owner, "bombardment")  # Assail (62.30)


def bombardment_units(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str
) -> list[BombardGroup]:
    """Units of ``player_id`` with BOMBARDMENT in ONE system, from data (RULES.md 62).

    Space ships in the system and ground forces that bombard as ships (``ground_bombarders``,
    Annihilator). The ability, the hit value and the dice come from the unit variant, never a
    list in code. No Blitz grant and no target checks - ``bombard_groups`` adds those, and PAX
    Tactical Bombardment (T-0115) reads this function for its roll.
    """
    system = state.systems.get(position)
    if system is None:
        return []
    groups: list[BombardGroup] = []
    units = dict(system.space_units.get(player_id, {}))
    ground = ground_bombarders(state, player_id, position)
    units.update(ground)  # przestrzeń + planety systemu (``ground_bombarders`` liczy obie)
    for bt, count in sorted(units.items()):
        if count <= 0 or not (is_space_unit(bt) or bt in ground):
            continue
        unit = unit_variant(state, registry, player_id, bt)
        if unit is None or not unit.bombard_hits_on or unit.bombard_hits_on <= 0:
            continue
        groups.append(
            BombardGroup(
                base_type=bt,
                unit_id=unit.id,
                name=unit.name,
                count=count,
                hits_on=unit.bombard_hits_on,
                dice_per_unit=unit.bombard_die_count or 1,
                galvanized=galvanize.of_type(system, player_id, bt),
            )
        )
    return groups


def local_bombard_groups(
    state: GameState, registry: StaticDataRegistry
) -> list[BombardGroup]:
    """The attacker's BOMBARDMENT groups in the ACTIVE system (no remote systems)."""
    invasion = _inv(state)
    system = _system(state)
    if not bombard_targets(state, registry):
        return []
    if unit_abilities.blocked(
        state, invasion.attacker, invasion.position, registry
    ) and not rules_hooks.permits(
        rules_hooks.POINT_BOMBARDMENT_PREVENTION_IMMUNE, state, invasion.attacker
    ):
        # Entropic Scar: BOMBARDMENT ani przez, ani w jednostki w bliźnie (RULES.md 1.5);
        # Quietus: the attacker's units lost it (62.28). PAX 2RAM: cannot be prevented.
        return []
    groups = bombardment_units(state, registry, invasion.attacker, invasion.position)
    granted = granted_bombard_hits_on(state)
    if granted is None:
        return groups
    # Blitz: non-fighter ships without BOMBARDMENT gain it (1 die) until the end of the invasion.
    have = {group.base_type for group in groups}
    units = dict(system.space_units.get(invasion.attacker, {}))
    units.update(ground_bombarders(state, invasion.attacker, invasion.position))
    for bt, count in sorted(units.items()):
        if count <= 0 or bt in have or bt == "fighter":
            continue
        if not (is_space_unit(bt) or bt in ground_bombarder_types(state, invasion.attacker)):
            continue
        unit = unit_variant(state, registry, invasion.attacker, bt)
        if unit is None:
            continue
        groups.append(
            BombardGroup(
                base_type=bt, unit_id=unit.id, name=unit.name, count=count,
                hits_on=granted, dice_per_unit=1,
            )
        )
    return groups


def remote_bombard_units(
    state: GameState, registry: StaticDataRegistry, player_id: str, active: str,
    grid: HexGrid | None = None,
) -> list[tuple[str, BombardGroup]]:
    """PAX Trrakan: ``(position, group)`` pairs of ``player_id`` that may use BOMBARDMENT against
    the ``active`` system from systems that contain their command token and are adjacent to it
    (hook ``unit_ability.remote``, ctx ``ability`` = "bombardment").

    A group keeps the values of the player's variant in the system it stands in
    (``bombardment_units``), so an upgraded unit bombards with its own dice. The map is the
    application grid (``grid`` from the caller, else ``board_graph.bound_grid`` - the same one
    SPACE CANNON and AFB read, hyperlanes included); without a map there is no adjacency
    (``state_grid`` rebuilds nothing here).
    """
    if not rules_hooks.hooks_at(rules_hooks.POINT_UNIT_ABILITY_REMOTE, state, player_id):
        return []
    map_grid = grid if grid is not None else board_graph.bound_grid()
    if map_grid is None:
        return []  # no map = no adjacency, never "everything adjacent"
    found: list[tuple[str, BombardGroup]] = []
    for position in sorted(board_graph.neighbors_for_player(state, map_grid, player_id, active)):
        if not rules_hooks.permits(
            rules_hooks.POINT_UNIT_ABILITY_REMOTE, state, player_id,
            {"ability": "bombardment", "position": position, "active": active, "grid": map_grid},
        ):
            continue
        for group in bombardment_units(state, registry, player_id, position):
            # Quietus / Entropic Scar: a unit in ITS OWN system that lost the ability keeps none.
            if unit_abilities.blocked_for(
                state, player_id, group.base_type, position, registry
            ):
                continue
            found.append((position, group))
    return found


def bombard_groups(
    state: GameState, registry: StaticDataRegistry, grid: HexGrid | None = None
) -> list[BombardGroup]:
    """The attacker's BOMBARDMENT groups for the invasion: the active system plus, under PAX
    Trrakan, adjacent systems with the attacker's command token (hook ``unit_ability.remote``).

    ``grid`` = the application grid (hyperlanes); ``None`` falls back to the bound one, so readers
    without a grid (card effects) still see the map the server uses.

    A remote group of a base type that also stands in the active system is MERGED into one group
    with the sum of the counts: the player picks how many units bombard (never automatic - user
    2026-12-08), and units of one type are identical wherever they stand.
    """
    groups = local_bombard_groups(state, registry)
    if not bombard_targets(state, registry):
        return groups  # nothing to bombard: remote units add no legal target either
    invasion = _inv(state)
    by_type = {group.base_type: index for index, group in enumerate(groups)}
    for _position, group in remote_bombard_units(
        state, registry, invasion.attacker, invasion.position, grid
    ):
        index = by_type.get(group.base_type)
        if index is None:
            by_type[group.base_type] = len(groups)
            groups.append(group)
        else:
            local = groups[index]
            groups[index] = replace(
                local, count=local.count + group.count,
                galvanized=local.galvanized + group.galvanized,
            )
    return groups


def _note_remote_bombard(
    state: GameState, registry: StaticDataRegistry, used: Mapping[str, int],
    local: Mapping[str, int], grid: HexGrid | None = None,
) -> None:
    """Name the systems whose remote units took part in the bombardment (PAX Trrakan).

    Units above the LOCAL count of a type must come from adjacent systems; identical units of a
    type are spread over those systems in a stable order. It is an Activity note, not a rule.
    """
    invasion = _inv(state)
    excess = {
        base_type: count - local.get(base_type, 0)
        for base_type, count in used.items()
        if count > local.get(base_type, 0)
    }
    if not excess:
        return
    for position, group in remote_bombard_units(
        state, registry, invasion.attacker, invasion.position, grid
    ):
        if excess.get(group.base_type, 0) <= 0:
            continue
        excess[group.base_type] -= min(excess[group.base_type], group.count)
        ability_notes.note_point(
            state, invasion.attacker, rules_hooks.POINT_UNIT_ABILITY_REMOTE,
            "BOMBARDMENT", position=invasion.position, source_position=position,
        )


def ground_bombarder_types(state: GameState, player_id: str) -> set[str]:
    """Typy sił naziemnych gracza bombardujące „jak statek” (Annihilator, RULES.md 62.12)."""
    point = rules_hooks.POINT_BOMBARDMENT_GROUND_UNITS
    return {str(bt) for bt in rules_hooks.forbidden(point, state, player_id)}


def ground_bombarders(
    state: GameState, player_id: str, position: str, *, exclude_planet: str | None = None
) -> dict[str, int]:
    """Siły naziemne gracza w systemie, które mogą bombardować jak statek (przestrzeń + planety).

    ``exclude_planet`` - planeta, na której toczy się walka naziemna (tam walczą - F_lizix)."""
    types = ground_bombarder_types(state, player_id)
    system = state.systems.get(position)
    found: dict[str, int] = {}
    if not types or system is None:
        return found
    zones = [system.space_units.get(player_id, {})] + [
        by_player.get(player_id, {})
        for planet, by_player in system.planet_units.items()
        if planet != exclude_planet
    ]
    for units in zones:
        for bt in types:
            if units.get(bt, 0) > 0:
                found[bt] = found.get(bt, 0) + units[bt]
    return found


def cancelled_hits(
    state: GameState, planet: str, defender: str | None, position: str, hits: int
) -> int:
    """BOMBARDMENT hits against ``defender``'s ground forces on ``planet`` cancelled by the
    defender's abilities (hook ``bombardment.cancel_hits`` - Proxima Targeting VI: 1 per galvanized
    unit present). Applied AFTER hit multipliers (F_bastion proxima-targeting-vi/1)."""
    if not defender or defender not in state.players or hits <= 0:
        return 0
    cancel = rules_hooks.modify(
        rules_hooks.POINT_BOMBARDMENT_CANCEL_HITS, state, defender, 0,
        {"planet": planet, "position": position},
    )
    return max(0, min(hits, cancel))


def plasma_bombard_dice(state: GameState) -> int:
    """Ile kości dodałby Plasma Scoring jednej jednostce bombardującej (0 = brak technologii)."""
    inv = _inv(state)
    return max(
        0,
        rules_hooks.modify(
            rules_hooks.POINT_BOMBARDMENT_EXTRA_DICE, state, inv.attacker, 0,
            {"position": inv.position},
        ),
    )


def bombard(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    assignments: list[BombardAssignment],
    plasma_unit: str | None = None,
    extra_picks: Mapping[str, str] | None = None,
) -> GameState:
    """Bombardowanie: rzut dla każdego przydziału; trafienia czekają na przypisanie strat (I3).

    ``plasma_unit`` = ``BombardAssignment.key`` przydziału, którego jednostka rzuca 1 kością
    więcej dzięki Plasma Scoring (decyzja gracza; ``None`` = bez dodatkowej kości).

    Reguła „wszystko albo nic": jeśli gracz bombarduje, MUSI użyć każdej jednostki z
    Bombardment w systemie (R_bombardment, Notes). PAX Trrakan adds units from adjacent systems
    with the attacker's command token: those are optional (the player picks how many bombard -
    user 2026-12-08), so only the LOCAL units of a type must all be used.

    Raises:
        ValueError: Zły podkrok, już bombardowano, nielegalna planeta, nie użyto wszystkich.
    """
    # The bombardment roll closes the start-of-invasion window (Bunker): the defender
    # must get the protective pause first (RULES.md 54.10, T-0312).
    timing.require_no_reaction_pause(state)  # protective pause (RULES.md 54.10)
    invasion = _phase(state, InvasionPhase.BOMBARDMENT, "Bombardment")
    if invasion.bombarded:
        raise ValueError("Bombardment has already been resolved in this invasion.")
    groups = {g.base_type: g for g in bombard_groups(state, registry, grid)}
    if not groups:
        raise ValueError("No unit can bombard a planet here.")
    local = {g.base_type: g.count for g in local_bombard_groups(state, registry)}
    targets = set(bombard_targets(state, registry))
    used: dict[str, int] = {}
    for item in assignments:
        if item.count <= 0:
            continue
        if item.base_type not in groups:
            raise ValueError(f"{item.base_type} cannot bombard here.")
        if item.planet not in targets:
            raise ValueError(f"{item.planet} cannot be bombarded.")
        used[item.base_type] = used.get(item.base_type, 0) + item.count
    if not used:
        raise ValueError("Assign at least one unit - or skip the bombardment.")
    for base_type, group in groups.items():
        used_here = used.get(base_type, 0)
        if used_here > group.count:
            raise ValueError(
                "That is more units than you have with Bombardment: "
                f"only {group.count} {group.name}."
            )
        if used_here < local.get(base_type, 0):
            raise ValueError(
                "If you bombard you must use every unit with Bombardment: "
                f"assign all {local[base_type]} {group.name} in the active system."
            )
    # R_coexistence 11 / 11.1: na planecie w koegzystencji każdy przydział wybiera gracza-cel;
    # osobne rzuty przeciw różnym graczom = osobne przydziały (Plasma Scoring tylko do jednego).
    # Klucz z graczem tylko tam, gdzie obrońców jest kilku (jeden obrońca: klucz „typ|planeta").
    several = {
        a.planet for a in assignments
        if len(_defenders(state, a.planet, invasion.position, invasion.attacker)) > 1
    }
    assignments = [
        replace(a, target=bombard_target(state, a.planet, a.target))
        if a.count > 0 and a.planet in several else a
        for a in assignments
    ]

    # HOOK-CANDIDATE (T-0448): Assail's feed note per bombardment assignment (local import: the
    # faction hooks module sits above this layer).
    from src.core.hooks.factions import firmament

    rolled = state
    by_planet: dict[str, dict[str, Any]] = {}
    # Dodatkowe kości dla JEDNEJ jednostki na źródło (Plasma Scoring, commander Argent,
    # Strike Wing Ambuscade: „may”) - każde źródło przydział wskazany przez gracza
    # (``extra_picks``; ``plasma_unit`` = wszystkie źródła jednemu przydziałowi).
    sources = extra_dice.sources(
        state, _inv(state).attacker, rules_hooks.POINT_BOMBARDMENT_EXTRA_DICE,
        {"position": _inv(state).position},
    )
    live = {i.key: groups[i.base_type].hits_on for i in assignments if i.count > 0}
    if plasma_unit:
        if not sources:
            raise ValueError("Plasma Scoring is not available.")
        if plasma_unit not in live:
            raise ValueError("Plasma Scoring: choose one of the bombarding units.")
        picks = {e.key: plasma_unit for e in sources}
    else:
        picks = dict(extra_picks or {})
    extra_by_item = extra_dice.assign(sources, live, picks)
    # Galvanized units roll 1 additional die (RULES.md 62.27): they go with the first assignments
    # of their type (identical units are counts).
    galvanized_left = {bt: min(g.galvanized, g.count) for bt, g in groups.items()}
    for item in assignments:
        if item.count <= 0:
            continue
        group = groups[item.base_type]
        bonus = extra_by_item.pop(item.key, 0)
        charged = min(item.count, galvanized_left.get(item.base_type, 0))
        galvanized_left[item.base_type] = galvanized_left.get(item.base_type, 0) - charged
        rolled, dice = roll_dice(rolled, item.count * group.dice_per_unit + bonus + charged)
        modifier = bombard_modifier(state, item.planet)
        # The opponent whose Assail share ``bombard_modifier`` applied (the planet's owner).
        planet_owner = _system(state).planet_owners.get(item.planet)
        firmament.note_assail(
            rolled, _inv(state).attacker, planet_owner, "bombardment", len(dice),
            rules_hooks.roll_vs(state, _inv(state).attacker, planet_owner, "bombardment")
            if planet_owner else 0,
        )
        # Hook MODIFY: mnożnik trafień bombardowania (X-89 ΩΩ: podwójne trafienia).
        hits = count_hits([d + modifier for d in dice], group.hits_on) * rules_hooks.modify(
            rules_hooks.POINT_COMBAT_HIT_MULTIPLIER, state, _inv(state).attacker, 1,
            {"kind": "bombardment", "base_type": item.base_type},
        )
        zone = (
            f"{item.planet}{_TARGET_SEP}{item.target}" if item.planet in several else item.planet
        )
        entry = by_planet.setdefault(zone, {
            "rolls": [], "hits": 0, "planet": item.planet,
            "target": item.target or bombard_target(state, item.planet, None),
        })
        entry["rolls"].append(
            {
                "baseType": item.base_type,
                "name": group.name,
                "count": item.count,
                "hitsOn": group.hits_on,
                "dice": dice,
                "hits": hits,
                "modifier": modifier,
            }
        )
        entry["hits"] += hits

    new_state = rolled.clone()
    inv = _inv(new_state)
    inv.bombarded = True
    _note_remote_bombard(new_state, registry, used, local, grid)
    triggers.fire(
        new_state, GameEvent.UNIT_ABILITY_USED, Moment.AFTER, subject=inv.attacker,
        ctx={"ability": "bombardment", "player": inv.attacker, "position": inv.position,
             "planets": sorted(by_planet)},
    )
    for key, entry in by_planet.items():
        planet = str(entry["planet"])
        defender = entry["target"]
        cancelled = cancelled_hits(new_state, planet, defender, inv.position, entry["hits"])
        if cancelled:
            entry["hits"] -= cancelled
        inv.log.append(
            {
                "phase": "BOMBARDMENT",
                "planet": planet,
                "key": key,
                "defender": defender,
                "rolls": entry["rolls"],
                "hits": entry["hits"],
                "losses": {},
                "sustained": {},
                **({"cancelled": cancelled} if cancelled else {}),
            }
        )
        if defender is not None and entry["hits"] > 0:
            units = _ground_units(new_state, grid, registry, planet, defender)
            if sum(u.count + u.sustainable for u in units.values()) > 0:
                # R_coexistence 11.2: nadwyżka nie przechodzi na jednostki innego gracza.
                # Neutral units cannot decide: the speaker assigns them (R_neutral_units
                # notes/10.1), so the hits wait exactly like a player's (``assign_bombard_hits``).
                inv.bombard_pending[key] = entry["hits"]
    # X-89 Bacterial Weapon PAX: the defender may keep half of the ground forces the waiting
    # hits would destroy (the one destruction point). They then assign the rest and so pick the
    # survivors; ``assign_bombard_hits`` waits for the answer.
    for key in sorted(inv.bombard_pending):
        _ask_prevention(new_state, grid, registry, key)
    return new_state


def _ask_prevention(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, key: str
) -> None:
    """``UNITS_WOULD_BE_DESTROYED`` for the hits waiting under ``key`` (X-89 PAX clause 2).

    Only hits that would really destroy a ground force after SUSTAIN DAMAGE open the offer, and
    the owner's card shrinks the hits they still have to assign (the owner keeps picking which
    units those hits destroy).
    """
    inv = _inv(state)
    planet, _ = split_bombard_key(key)
    defender = bombard_defender(inv, key)
    if defender not in state.players:
        return  # neutral ground forces own no technology (the speaker assigns their losses)
    required = required_bombard_hits(state, grid, registry, key)
    units = _ground_units(state, grid, registry, planet, defender)
    destroyed = destruction.destroyed_after_sustain(
        required, units.values(), battle.sustain_cancels(state, defender)
    )
    destruction.ask(
        state, player_id=defender, position=inv.position, planet=planet,
        destroyed=destroyed, hits=required, site=destruction.SITE_BOMBARD, key=key,
    )


def required_bombard_hits(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    planet: str,
    defender: str | None = None,
) -> int:
    """Ile trafień obrońca musi pokryć na planecie: min(trafienia, jednostki + Sustain).

    ``planet`` może być kluczem ``planeta@gracz``; ``defender`` wybiera go przy koegzystencji."""
    inv = _inv(state)
    key = pending_key(inv, planet, defender)
    pending = inv.bombard_pending.get(key, 0)
    if pending <= 0:
        return 0
    defender = bombard_defender(inv, key)
    units = _ground_units(state, grid, registry, split_bombard_key(key)[0], defender)
    cancels = battle.sustain_cancels(state, defender)
    return min(pending, sum(u.count + cancels * u.sustainable for u in units.values()))


def bombard_log_entry(inv: InvasionState, key: str) -> dict[str, Any]:
    """Wpis logu rzutu Bombardment dla klucza trafień (``planeta`` albo ``planeta@gracz``)."""
    for entry in reversed(inv.log):
        if entry.get("phase") == "BOMBARDMENT" and entry.get("key", entry.get("planet")) == key:
            found: dict[str, Any] = entry
            return found
    raise ValueError(f"No bombardment roll was made against {split_bombard_key(key)[0]}.")


def bombard_defender(inv: InvasionState, planet: str) -> str:
    """Gracz pokrywający trafienia czekające pod kluczem ``planet`` (planeta / planeta@gracz)."""
    try:
        return str(bombard_log_entry(inv, planet)["defender"])
    except ValueError:
        where = split_bombard_key(planet)[0]
        raise ValueError(f"No bombardment hits are waiting on {where}.") from None


def assign_bombard_hits(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    planet: str,
    player_id: str,
    *,
    sustain: dict[str, int],
    destroy: dict[str, int],
    destroy_damaged: dict[str, int],
    galvanized: battle.GalvanizedLosses | None = None,
    decider: str | None = None,
) -> GameState:
    """The defender destroys their own ground forces for the bombardment hits (I3 Step 2).

    ``player_id`` = owner of the units. Neutral ground forces have no owner to decide: the
    SPEAKER chooses which neutral units are hit outside combat (R_neutral_units notes/10.1), so
    ``decider`` (the acting player) may be the speaker. ``None`` = trusted mode, no check.

    Raises:
        ValueError: No waiting hits on the planet, wrong player, wrong number/type of losses.
    """
    inv = _phase(state, InvasionPhase.BOMBARDMENT, "Bombardment")
    key = pending_key(inv, planet, player_id)
    planet = split_bombard_key(key)[0]
    blocked = destruction.holds(state, destruction.SITE_BOMBARD, key=key)
    if blocked is not None:
        raise ValueError(f"{blocked.label}: answer it before assigning the hits.")
    if inv.bombard_pending.get(key, 0) <= 0:
        raise ValueError(f"There are no bombardment hits to assign on {planet}.")
    defender = bombard_defender(inv, key)
    if player_id != defender:
        raise ValueError("Only the player controlling the planet assigns the hits.")
    if decider is not None:
        allowed = decision_maker(state, defender)
        if allowed is not None and decider != allowed:
            raise ValueError(
                f"Only {allowed} decides for the neutral units bombarded on {planet}."
                if defender == NEUTRAL_PLAYER_ID
                else "Only the player controlling the planet assigns the hits."
            )
    units = _ground_units(state, grid, registry, planet, defender)
    required = required_bombard_hits(state, grid, registry, key)
    plan = battle.plan_losses(
        units, sustain, destroy, destroy_damaged, required,
        battle.sustain_cancels(state, defender),
    )

    new_state = state.clone()
    new_inv = _inv(new_state)
    battle.apply_losses(
        new_state, new_inv.position, planet, defender, units, plan,
        battle.LossParts(sustain, destroy, destroy_damaged, galvanized),
    )
    entry = bombard_log_entry(new_inv, key)
    entry["losses"] = battle.losses_of(units, plan)
    entry["sustained"] = battle.sustained_of(plan, sustain)
    chronicle_log.record_fire(
        new_state, new_inv.attacker, defender, "bombardment", battle.losses_of(units, plan)
    )
    _sustain_events(new_state, defender, battle.sustained_of(plan, sustain),
                    new_inv.position, planet)
    del new_inv.bombard_pending[key]
    return new_state
