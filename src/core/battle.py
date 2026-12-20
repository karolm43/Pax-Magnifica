"""Silnik walki: kosmicznej i naziemnej — rundy, AFB, rzuty, Sustain Damage, straty (RULES.md 39).

Przebieg (``ActiveCombat.step``): ``AFB`` (1. runda walki kosmicznej, gdy ktoś ma AFB) →
``ROLL`` (rzuty obu stron) → ``ASSIGN`` (okno ``COMBAT_ASSIGN_HITS``: obrońca, potem atakujący)
→ kolejna runda albo ``DONE``. Wszystkie wartości z WARIANTU jednostki gracza
(``combat.resolve_unit_variant``); rzuty przez ``core/dice.py`` (seedowalne, w stanie gry).

Funkcje CZYSTE (``state -> state``). Walidacja twarda: ``ValueError`` → HTTP 422.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    board_graph,
    capacity,
    chronicle,
    coexistence,
    combat_start_offers,
    destruction,
    extra_dice,
    floating_structures,
    objective_events,
    reaction_prefs,
    rules_hooks,
    ship_roles,
    timing,
    triggers,
    unit_abilities,
    unit_immunity,
    unit_ops,
    unit_states,
    variants,
)
from src.core.battle_units import _FIGHTER, _combat, _units_map, _zone
from src.core.battle_units import CombatUnit as CombatUnit
from src.core.battle_units import ability_hit_targets as ability_hit_targets
from src.core.battle_units import absorbable_hits as absorbable_hits
from src.core.battle_units import assign_units as assign_units
from src.core.battle_units import combat_units as combat_units
from src.core.battle_units import required_hits as required_hits
from src.core.battle_units import side_units as side_units
from src.core.battle_units import sustain_cancels as sustain_cancels
from src.core.battle_units import sustain_denied as sustain_denied
from src.core.damage import damaged_count, forget_sustain_spent, set_damaged
from src.core.dice import count_hits, roll_dice
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.movement import CargoPickup
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from src.core.retreat import movable_ships, perform_retreat, retreat_destinations
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

# ------------------------------------------------------------------------------- start

# The Crown of Thalnos (PAX): the lowest result on the card's dice that produces a hit for its
# owner; every lower result produces a hit for the opponent.
_THALNOS_HIT = 5
_CROWN_ENTRY = "crownDice"  # roll entry of the dice on The Crown of Thalnos


def start_combat(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    planet: str | None = None,
    *,
    position: str | None = None,
    attacker: str | None = None,
    source: str = "",
    no_retreat: bool = False,
) -> GameState:
    """Rozpoczyna walkę w aktywnym systemie: kosmiczną (``planet`` None) albo naziemną.

    ``source`` (z ``position`` i ``attacker``) = walka kosmiczna komponentu POZA akcją taktyczną
    (Benediction, RULES.md 62.23): system staje się aktywnym na czas walki (F_mahact 8), krok
    akcji taktycznej nie jest wymagany; ``no_retreat`` = żadna strona nie może się wycofać.

    Raises:
        ValueError: Zły krok akcji, trwa okno/walka, brak dokładnie dwóch stron (W1–W3).
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    if state.sustain_trace:  # walka zamyka okno Direct Hit po Space Cannon
        state = state.clone()
        state.sustain_trace = []
    kind = "space" if planet is None else "ground"
    # Inwazja komponentu (Quantum Dissemination, RULES.md 62.10): walka naziemna w systemie
    # inwazji, poza akcją taktyczną (system nie jest aktywowany).
    component = kind == "ground" and state.invasion is not None and bool(state.invasion.source)
    active: str | None
    if source:
        if kind != "space" or position is None or attacker is None:
            raise ValueError("A component combat needs a space area, a system and an attacker.")
        component = True
        active = position
    elif component and state.invasion is not None:
        active = state.invasion.position
        attacker = state.invasion.attacker
    else:
        active = state.active_system
        attacker = state.active_player_id
    if active is None or attacker is None:
        raise ValueError("Combat needs an active system and an active player.")
    required_step = TacticalStep.SPACE_COMBAT if kind == "space" else TacticalStep.INVASION
    if not component and state.tactical_step is not required_step:
        raise ValueError(
            f"{kind.capitalize()} combat is fought in the {required_step.value} step."
        )
    if state.active_combat is not None and state.active_combat.step is not CombatStep.DONE:
        raise ValueError("A combat is already in progress.")
    if state.pending_window is not None:
        raise ValueError("Resolve the open timing window before starting combat.")
    if kind == "ground":
        system = state.systems.get(active)
        if system is None or planet not in system.planet_units:
            raise ValueError(f"There are no ground forces on {planet}.")

    # Neutralni nie są graczem (R_neutral_units), ale walczą jak inny gracz.
    participants = [
        pid
        for pid in (*state.players, NEUTRAL_PLAYER_ID)
        if combat_units(
            state, grid, registry, kind=kind, position=active, planet=planet, player_id=pid
        )
    ]
    others = [pid for pid in participants if pid != attacker]
    if kind == "ground" and planet is not None:
        # Koegzystencja z wyboru (Slumberstate, RULES.md 40.1 I7b): ci gracze nie walczą.
        declared = state.invasion.declared.get(planet, []) if state.invasion else []
        others = coexistence.fighting(
            state, active, planet, attacker, others, declared=declared
        )
    if attacker not in participants or not others:
        raise ValueError("There is no combat here: both sides need units able to fight.")
    if kind == "ground" and planet is not None and len(others) > 1:
        # R_coexistence notes 14 (RULES.md 40.1 I7b): a player who commits to a planet with
        # several other players' ground forces fights the planet's CONTROLLER; the other
        # coexisting players stay out until the attacker (after winning) declares an additional
        # combat (notes 15). Without this the forced combat had three sides and core refused it
        # ("resolve it with God-Mode", fuzz late seed 4421).
        system = state.systems.get(active)
        owner = system.planet_owners.get(planet) if system is not None else None
        if owner in others:
            others = [owner]
    if len(others) > 1:
        raise ValueError(
            "More than two players are in this combat - resolve it with God-Mode."
        )
    defender = others[0]

    new_state = state.clone()
    combat = ActiveCombat(
        kind=kind, position=active, planet=planet, attacker=attacker, defender=defender,
        source=source, no_retreat=no_retreat,
    )
    new_state.active_combat = combat
    objective_events.forget_combat_claims(new_state)  # RULES.md 41.5
    if source:
        new_state.active_system = active  # the active system during that combat (F_mahact 8)
        # Not a tactical action: no "Betray a Friend" snapshot of an earlier action (F_mahact 12.2).
        new_state.tactical_pn_owners = []
    # Assault Cannon dopiero PO pozostałych zdolnościach startu walki (osobny etap niżej).
    triggers.fire(
        new_state, GameEvent.COMBAT, Moment.START, subject=attacker,
        ctx=_start_ctx(combat), hook_filter=lambda h: h.covers != ASSAULT_CANNON_COVERS,
    )
    # Decyzje graczy z hooków startu walki (np. Magen Defense Grid): walka czeka
    # w kroku TRIGGERS, aż wszyscy zdecydują (RULES.md 56); potem ``resume_after_triggers``.
    if new_state.pending_offers:
        combat.step = CombatStep.TRIGGERS
        combat.resume = "start"
        return new_state
    return _assault_cannon_stage(new_state, grid, registry)


# The Roll Dice step of a combat round (``COMBAT_STEP`` ctx ``step``; The Thundarian 62.21).
ROLL_DICE_STEP = "roll_dice"
# Trace left in ``combat.effects`` when a round's Announce Retreats queue opens: the
# start-of-round window (``hooks/reactions_combat.combat_windows``) stays open only until the
# queue opens and its first answer is given (T-0311).
ANNOUNCE_OPENED = "announce_opened"
_RESUME_ROLL = "roll"  # after "start of the Roll Dice step" decisions: back to step ROLL

# Zdolność Assault Cannon (``hooks/technologies_combat``) - osobny etap startu walki.
ASSAULT_CANNON_COVERS = combat_start_offers.ASSAULT_CANNON_COVERS
_RESUME_ASSAULT = "start_assault"  # po decyzjach Assault Cannon: reszta startu walki


def _start_ctx(combat: ActiveCombat) -> dict[str, Any]:
    return {
        "kind": combat.kind, "position": combat.position, "planet": combat.planet or "",
        "attacker": combat.attacker, "defender": combat.defender,
    }


def _assault_cannon_stage(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Assault Cannon po wszystkich innych zdolnościach startu walki (C_technology
    assault-cannon 3.1): statki dołożone przez zdolności startu walki liczą się do wymogu, a
    każdy inny gracz miał okazję użyć JEDNEJ zdolności, zanim właściciel dostał Assault Cannon
    (``combat_start_offers``: pozostałe oferty startu walki tego gracza czekają i wracają tu,
    zaraz po etapie Assault Cannon).
    """
    combat = _combat(state)
    triggers.fire(
        state, GameEvent.COMBAT, Moment.START, subject=combat.attacker,
        ctx=_start_ctx(combat), hook_filter=lambda h: h.covers == ASSAULT_CANNON_COVERS,
    )
    combat_start_offers.restore_parked(state)
    if state.pending_offers:
        combat.step = CombatStep.TRIGGERS
        combat.resume = _RESUME_ASSAULT
        return state
    return _after_start(state, grid, registry)


def _after_start(state: GameState, grid: HexGrid, registry: StaticDataRegistry) -> GameState:
    """Dalszy ciąg startu walki po hookach: koniec, gdy strona straciła jednostki, AFB, runda."""
    combat = _combat(state)
    attacker, defender = combat.attacker, combat.defender
    # Hooki startu walki mogą zniszczyć ostatnie jednostki strony - walka kończy się od razu
    # (C_technology: strona przegrywa natychmiast).
    if any(not side_units(state, grid, registry, pid) for pid in (attacker, defender)):
        return _after_losses(state, grid, registry)
    if any(n > 0 for n in combat.start_hits.values()):
        return _open_start_assign(state, grid, registry)
    # Entropic Scar: ``combat_units`` drops AFB of the units in the scar (and keeps it for an
    # anomaly-immune unit - PAX Tyrant's Lament). AFB granted by a component uses the same per-unit
    # check: it runs when at least one of the player's units may use unit abilities here.
    has_afb = combat.kind == "space" and (
        any(
            pid in combat.afb_extra
            and _granted_afb_allowed(state, grid, registry, pid, combat.position)
            for pid in (attacker, defender)
        )
        or any(
            u.has_afb
            for pid in (attacker, defender)
            for u in side_units(state, grid, registry, pid)
        )
        # PAX Trrakan: units next door may roll AFB too, so the step still opens when only they
        # have it.
        or any(
            remote_afb_units(state, grid, registry, pid, combat.position)
            for pid in (attacker, defender)
        )
    )
    if has_afb:
        combat.step = CombatStep.AFB
        return state
    return _begin_round(state, grid)


def _note_extra_hits(state: GameState, combat: ActiveCombat, against: str) -> None:
    """Hits beyond the combat roll are a notable move by the other side (RULES.md 54.13)."""
    actor = combat.attacker if against == combat.defender else combat.defender
    reaction_prefs.note_change(state, actor, "produced extra hits")


def add_start_hits(
    state: GameState,
    against: str,
    amount: int,
    *,
    only: list[str] | None = None,
    damaged: bool | None = None,
    chooser: str = "",
    label: str = "",
    per_type: dict[str, int] | None = None,
) -> None:
    """Trafienia z rzutu „na starcie walki” przeciw ``against`` (Ambush) — MUTUJE ``state``.

    Przypisuje je przeciwnik w zwykłym kroku ASSIGN (Sustain Damage, karty reakcji), zanim walka
    przejdzie do AFB i 1. rundy (``_open_start_assign``, RULES.md 62.8). ``only`` = typy jednostek,
    na które te trafienia MUSZĄ paść (Impulse Core: nie-myśliwce „if able”, RULES.md 62.10);
    ``damaged`` + ``chooser`` = konkretną jednostkę wskazał ``chooser`` (Magen Defense Grid Ω:
    właściciel technologii, C_technology) - ``against`` decyduje już tylko o jej Sustain Damage.
    """
    combat = _combat(state)
    if amount > 0:
        _note_extra_hits(state, combat, against)
        total = combat.start_hits.get(against, 0) + amount
        combat.start_hits = {**combat.start_hits, against: total}
        if only or per_type:
            _add_hit_target(
                combat, against, only or list((per_type or {}).keys()), amount, label,
                damaged=damaged, chooser=chooser, per_type=per_type,
            )


def add_round_start_hits(
    state: GameState,
    against: str,
    amount: int,
    *,
    bombardment: bool = False,
    only: list[str] | None = None,
    label: str = "",
) -> None:
    """Hits produced at the start of a round of combat (Proxima Targeting VI: BOMBARDMENT at the
    start of a round of ground combat, RULES.md 62.27) - MUTATES ``state``.

    Assigned by ``against`` in a regular ASSIGN step (Sustain Damage, reaction cards) once the
    round's start decisions are answered, before the Roll Dice step (``_open_round``). ``only``
    = unit types these hits MUST fall on, "if able" (Metali Void Armaments PAX: non-fighter ships;
    RULES.md 62.10).
    """
    combat = _combat(state)
    if amount <= 0:
        return
    _note_extra_hits(state, combat, against)
    combat.start_hits = {**combat.start_hits, against: combat.start_hits.get(against, 0) + amount}
    if only:
        _add_hit_target(combat, against, only, amount, label)
    if bombardment and against not in combat.round_end_bombardment:
        combat.round_end_bombardment = [*combat.round_end_bombardment, against]


def add_round_end_hits(
    state: GameState,
    against: str,
    amount: int,
    *,
    only: list[str],
    damaged: bool | None = None,
    chooser: str = "",
    label: str = "",
    bombardment: bool = False,
    per_type: dict[str, int] | None = None,
) -> None:
    """Trafienia „po rundzie walki” przeciw ``against`` (Devotion) — MUTUJE ``state``.

    ``bombardment`` - the hits come from BOMBARDMENT rolls (Harrow): recorded in
    ``ActiveCombat.round_end_bombardment`` for Make an Example of Their World (C_objectives).

    Cel wskazuje ``chooser`` (Devotion: Yin wybiera KONKRETNY statek - F_yin): typ ``only``
    i stan ``damaged`` (``True`` = uszkodzony egzemplarz, ``False`` = nieuszkodzony). ``against``
    w kroku ASSIGN decyduje już tylko, czy ten statek użyje Sustain Damage (albo zagrywa
    Shields Holding). Potem runda kończy się bez ponownych zdarzeń końca rundy (RULES.md 62.10).
    """
    combat = _combat(state)
    if amount <= 0:
        return
    _note_extra_hits(state, combat, against)
    combat.round_end_hits = {
        **combat.round_end_hits, against: combat.round_end_hits.get(against, 0) + amount
    }
    _add_hit_target(combat, against, only, amount, label, damaged=damaged, chooser=chooser,
                    per_type=per_type)
    if bombardment and against not in combat.round_end_bombardment:
        combat.round_end_bombardment = [*combat.round_end_bombardment, against]


def _add_hit_target(
    combat: ActiveCombat,
    against: str,
    types: list[str],
    amount: int,
    label: str,
    *,
    damaged: bool | None = None,
    chooser: str = "",
    per_type: dict[str, Any] | None = None,
) -> None:
    current = combat.hit_targets.get(against)

    # Normalise the current entry's plain / per-type parts (old entries may lack the new keys).
    cur_plain_types: set[str] = set()
    cur_plain_count: int = 0
    cur_plain_damaged: bool | None = None
    cur_per_type: dict[str, int] = {}
    if current is not None:
        if "plain_types" in current:
            cur_plain_types = set(current.get("plain_types") or [])
        elif not current.get("per_type"):
            cur_plain_types = set(current.get("types") or [])
        cur_plain_count = int(current.get("plain_count", 0))
        if "plain_count" not in (current or {}) and not current.get("per_type"):
            cur_plain_count = int(current.get("count", 0))
        cur_plain_damaged = current.get("plain_damaged", current.get("damaged"))
        cur_per_type = dict(current.get("per_type") or {})

    if per_type is not None:
        # Typed (per-unit) hit: merge per-type counts. The key may carry the damaged state
        # (``type:damaged``); a plain key means "undamaged/any" for that pick.
        for key, value in per_type.items():
            key_str = str(key)
            cur_per_type[key_str] = cur_per_type.get(key_str, 0) + int(value)
    else:
        # Plain hit: merge types / count (old behaviour).
        cur_plain_types |= set(types or [])
        cur_plain_count += amount
        if damaged is not None and cur_plain_damaged is None:
            cur_plain_damaged = damaged

    per_bases = {str(k).split(":")[0] for k in cur_per_type}
    compat_types = sorted(cur_plain_types | per_bases)
    compat_count = cur_plain_count + sum(cur_per_type.values())
    target: dict[str, Any] = {
        "types": compat_types,
        "count": compat_count,
        "label": label or (current.get("label") if current else None) or "this effect",
        "plain_types": sorted(cur_plain_types),
        "plain_count": cur_plain_count,
        "plain_damaged": cur_plain_damaged,
        "per_type": (cur_per_type or None),
    }
    # Backward-compatible global damaged flag (plain entries / first typed hit).
    if damaged is not None and current is None:
        target["damaged"] = damaged
    if chooser:
        target["chooser"] = chooser
    combat.hit_targets = {**combat.hit_targets, against: target}


def _check_card_hits(
    state: GameState,
    player_id: str,
    units: dict[str, CombatUnit],
    plan_parts: tuple[dict[str, int], dict[str, int], dict[str, int]],
) -> None:
    """Reject assigning action-card hits to units immune to action cards (Tyrant's Lament).

    ``card_hits[player]`` of the pending pool may only be covered by units that are NOT immune;
    the ordinary dice part may go anywhere. Every hit that lands on an immune unit (a cancelled
    one included - SUSTAIN DAMAGE cannot cancel a card hit for it) consumes that dice part.
    """
    combat = _combat(state)
    card = max(0, combat.card_hits.get(player_id, 0))
    if card <= 0:
        return
    pending = max(0, combat.pending_hits.get(player_id, 0))
    dice = max(0, pending - min(card, pending))
    cancels = sustain_cancels(state, player_id)
    sustain, destroy, destroy_damaged = plan_parts

    def hits_on(base_type: str) -> int:
        return (
            max(0, sustain.get(base_type, 0)) * cancels
            + max(0, destroy.get(base_type, 0))
            + max(0, destroy_damaged.get(base_type, 0))
        )

    on_immune = sum(
        hits_on(base_type)
        for base_type in units
        if unit_immunity.immune_to_action_card(state, player_id, base_type)
    )
    if on_immune > dice:
        raise ValueError(
            "Hits produced by an action card cannot be assigned to units immune to action cards."
        )


def _check_hit_targets(
    combat: ActiveCombat,
    player_id: str,
    units: dict[str, CombatUnit],
    plan_parts: tuple[dict[str, int], dict[str, int], dict[str, int]],
    required: int,
    cancels: int,
) -> None:
    """Wymagany cel trafień (RULES.md 62.10): co najmniej ``count`` trafień na wskazane typy.

    „If able”: wymaganie obejmuje tyle trafień, ile jednostek tych typów może je przyjąć.
    ``cancels`` = hits one SUSTAIN DAMAGE use cancels (``sustain_cancels``).
    """
    target = combat.hit_targets.get(player_id)
    if not target:
        return
    sustain, destroy, destroy_damaged = plan_parts

    def _n(part: dict[str, int], bt: str) -> int:
        return max(0, part.get(bt, 0))

    # Hits cancelled by a hit shield (Quantum Manipulator, F_nomad 1: AFB hits too) are not
    # assigned to anything, so they are not directed hits any more.
    shielded = sum(_n(sustain, bt) * cancels for bt, u in units.items() if u.shield)

    # ---- Plain (legacy) requirement -----------------------------------------------
    # Backward compat: entries without the new keys are plain.
    if "plain_types" in target:
        plain_types = set(target.get("plain_types") or [])
    elif not target.get("per_type"):
        plain_types = set(target.get("types") or [])
    else:
        plain_types = set()
    if "plain_count" in target:
        plain_count = int(target.get("plain_count") or 0)
    elif not target.get("per_type"):
        plain_count = int(target.get("count", 0))
    else:
        plain_count = 0
    plain_damaged = target.get("plain_damaged", target.get("damaged"))

    # Repair a named damaged ship that was repaired in the meantime (Duranium Armor).
    if plain_types and plain_damaged is True and not any(
        u.damaged for bt, u in units.items() if bt in plain_types
    ):
        plain_damaged = False

    if plain_count > 0 and plain_types:
        if plain_damaged is True:
            able = sum(u.damaged for bt, u in units.items() if bt in plain_types)
            landed = sum(_n(destroy_damaged, bt) for bt in plain_types)
        elif plain_damaged is False:
            able = sum(
                (u.count - u.damaged) + (u.sustainable or 0) * (cancels - 1)
                for bt, u in units.items() if bt in plain_types
            )
            landed = sum(_n(sustain, bt) * cancels + _n(destroy, bt) for bt in plain_types)
        else:
            able = sum(
                u.count + (u.sustainable or 0) * cancels
                for bt, u in units.items() if bt in plain_types
            )
            landed = sum(
                _n(sustain, bt) * cancels + _n(destroy, bt) + _n(destroy_damaged, bt)
                for bt in plain_types
            )
        need = min(plain_count - shielded, required - shielded, able)
        if need < 0:
            need = 0
        if need > 0 and landed < need:
            names = ", ".join(units[bt].name for bt in sorted(plain_types) if bt in units)
            state_word = (
                "damaged " if plain_damaged is True
                else "undamaged " if plain_damaged is False else ""
            )
            raise ValueError(
                f"Assign {need} hit(s) from {target.get('label', 'this effect')} to the "
                f"{state_word}{names}."
            )

    # ---- Per-type exact requirement -----------------------------------------------
    per_type = target.get("per_type")
    global_damaged = target.get("damaged")
    reqs: list[tuple[str, int, bool | None]] = []
    if isinstance(per_type, dict):
        for key, value in per_type.items():
            base = str(key)
            hurt: bool | None = None
            if base.endswith(":damaged"):
                base = base[: -len(":damaged")]
                hurt = True
            elif base.endswith(":undamaged"):
                base = base[: -len(":undamaged")]
                hurt = False
            count = int(value)
            if hurt is None and isinstance(global_damaged, bool):
                hurt = global_damaged
            reqs.append((base, count, hurt))

    if reqs:
        parsed: list[tuple[str, int, bool | None, int, int]] = []
        for base, count, hurt in reqs:
            if base not in units:
                parsed.append((base, count, hurt, 0, 0))
                continue
            u = units[base]
            if hurt is True:
                able_r = u.damaged
                landed_r = _n(destroy_damaged, base)
            elif hurt is False:
                able_r = (u.count - u.damaged) + (u.sustainable or 0) * (cancels - 1)
                landed_r = _n(sustain, base) * cancels + _n(destroy, base)
            else:
                able_r = u.count + (u.sustainable or 0) * cancels
                landed_r = (
                    _n(sustain, base) * cancels
                    + _n(destroy, base)
                    + _n(destroy_damaged, base)
                )
            parsed.append((base, count, hurt, able_r, landed_r))

        total_cap = sum(c for (_, c, _, _, _) in parsed)
        total_able = sum(a for (_, _, _, a, _) in parsed)
        need_total = min(total_cap, required, total_able) - shielded
        if need_total < 0:
            need_total = 0
        if need_total > 0:
            total_landed = sum(item[4] for item in parsed)
            full = (need_total == total_cap) and shielded == 0 and required >= total_cap
            if full:
                for base, count, hurt, able_r, landed_r in parsed:
                    if landed_r < min(count, able_r):
                        state_word = (
                            "damaged " if hurt is True else "undamaged " if hurt is False else ""
                        )
                        names = units[base].name if base in units else base
                        need_r = min(count, able_r)
                        raise ValueError(
                            "Assign " + str(need_r) + " hit(s) from "
                            + str(target.get("label", "this effect")) + " to the "
                            + state_word + names + "."
                        )
                # if full and all minimums met, skip the total check
                total_landed = total_cap
            # partial / cancelled case
            if not full and total_landed < need_total:
                # Report the first deficient type.
                for base, count, hurt, able_r, landed_r in parsed:
                    if landed_r < min(count, able_r):
                        state_word = (
                            "damaged " if hurt is True else "undamaged " if hurt is False else ""
                        )
                        names = units[base].name if base in units else base
                        need_r = min(count, able_r)
                        if need_r > 0 and landed_r < need_r:
                            raise ValueError(
                                f"Assign {need_r} hit(s) from {target.get('label', 'this effect')} "
                                f"to the {state_word}{names}."
                            )
                # Fallback generic.
                names = ", ".join(
                    units[b].name for (b, _, _, _, _) in parsed if b in units
                )
                raise ValueError(
                    f"Assign {need_total} hit(s) from {target.get('label', 'this effect')} to the "
                    f"{names}."
                )


def _open_start_assign(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Okno przypisania trafień ze startu walki (MUTUJE ``state``); bez pokrycia - dalej start."""
    combat = _combat(state)
    combat.pending_hits = dict(combat.start_hits)
    combat.start_hits = {}
    combat.start_assign = True
    for pid in list(combat.pending_hits):
        if pid == NEUTRAL_PLAYER_ID:
            _auto_assign_neutral(state, grid, registry, pid)
    queue = [
        pid
        for pid in (combat.defender, combat.attacker)
        if required_hits(state, grid, registry, pid) > 0
    ]
    if not queue:
        combat.start_assign = False
        combat.pending_hits = {}
        combat.card_hits = {}
        return _after_start(state, grid, registry)
    combat.step = CombatStep.ASSIGN
    return timing.open_window(
        state, WindowType.COMBAT_ASSIGN_HITS, queue, context={"position": combat.position}
    )


# Courageous to the End: the hook/effect id of the opponent's mandatory pick (RULES.md 53).
COURAGEOUS_PICK = "courageous_pick"


def park_for_decision(state: GameState) -> None:
    """Holds the Roll Dice step until a decision made during it is answered (MUTATES)."""
    combat = _combat(state)
    combat.step = CombatStep.TRIGGERS
    combat.resume = _RESUME_ROLL


def _require_ships_picked(state: GameState) -> None:
    """The ships destroyed by Courageous to the End are chosen before combat goes on."""
    if any(o.ctx.get("card") == COURAGEOUS_PICK for o in state.pending_offers):
        raise ValueError("Courageous to the End: the destroyed ships must be chosen first.")


def _require_no_paused_destruction(state: GameState) -> None:
    """A paused destruction owns this player's ships until its owner answers (MUTATES nothing).

    Without this a second assignment call would remove units the pause still holds or plan them
    twice (the pause's removals run in ``destruction.resume``).
    """
    if state.pending_destruction is not None:
        raise ValueError(
            "A destruction is waiting for its owner's answer - resolve it first."
        )


def resume_parked(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Continues a combat parked in TRIGGERS when nothing is left to decide (new state).

    Called after every step (``step_settle``). The offer that parked the combat can leave
    WITHOUT an answer - it lapses (``cooperative.expire``), is set aside
    (``triggers.set_aside_offer``), or its owner is eliminated - and then only an "after an
    offer" path would have resumed it, which never comes (T-0028: combat round 1, ``resume``
    ``round_end:ASSIGN``, no offers - the arena stalled in round 6). The protective pause holds
    the combat: it carries a card window that belongs to the moment it opened.
    """
    from src.core.state_grid import grid_from_state  # lokalnie: unika cyklu importów

    combat = state.active_combat
    if (
        combat is None
        or combat.step is not CombatStep.TRIGGERS
        or not combat.resume
        or state.pending_offers
        or state.pending_window is not None
        or state.reaction_pause is not None
    ):
        return state
    return resume_after_triggers(state, grid_from_state(state, registry), registry)


def resume_after_triggers(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Wznawia walkę zaparkowaną w kroku TRIGGERS, gdy nikt już nie musi decydować.

    Wołane po każdej odpowiedzi na ofertę. Gdy zostały oferty albo trwa okno czasowe - stan bez
    zmian. Zwraca stan z przywróconym krokiem i dalszym przebiegiem (RULES.md 56).
    """
    combat = state.active_combat
    if combat is None or combat.step is not CombatStep.TRIGGERS:
        return state
    if state.pending_offers or state.pending_window is not None:
        return state
    new_state = state.clone()
    combat = _combat(new_state)
    resume = combat.resume
    combat.resume = ""
    if resume.startswith("round_end:"):
        combat.step = CombatStep(resume.split(":", 1)[1])
        if combat.round_end_hits:
            return _open_round_end_assign(new_state, grid, registry)
        return _finish_round(new_state, grid, registry)
    if resume == "round_start":
        _open_round(new_state, grid)
        return new_state
    if resume == _RESUME_AFB:
        combat.step = CombatStep.AFB
        return _apply_afb(new_state, grid, registry)
    if resume == _RESUME_AFB_END:
        # Raid Formation's choice at the end of the AFB step is answered; the step ends now.
        combat.step = CombatStep.AFB
        return _after_losses(new_state, grid, registry)
    if resume == _RESUME_ASSIGN:
        return _open_assign(new_state, grid, registry)
    if resume == _RESUME_ASSIGN_X89:
        combat.step = CombatStep.ASSIGN
        return _open_assign(new_state, grid, registry, x89_offered=True)
    if resume == _RESUME_ROLL:
        combat.step = CombatStep.ROLL  # back at the Roll Dice step (The Thundarian)
        if any(
            not side_units(new_state, grid, registry, pid)
            for pid in (combat.attacker, combat.defender)
        ):
            # A side moved all its ships away before the roll (Watchful Ojz - RULES.md 62.29).
            return _finish_round(new_state, grid, registry)
        return new_state
    if resume == _RESUME_RETREAT:
        # Straty rundy przypisane: ponownie oceń krok Retreat (strona mogła stracić statki).
        combat.step = CombatStep.ASSIGN
        return _after_losses(new_state, grid, registry)
    combat.step = CombatStep.ROLL
    if resume == "start":
        return _assault_cannon_stage(new_state, grid, registry)
    return _after_start(new_state, grid, registry)


# ---------------------------------------------------------------------------- rzuty


def natural_extra_hits(
    state: GameState, player_id: str, kind: str, base_type: str, dice: list[int]
) -> int:
    """Dodatkowe trafienia z wyników kości PRZED modyfikatorami (``combat.natural_extra_hits``).

    Jedno miejsce dla rzutu i przerzutów (RULES.md 62.3, J.N.S. Hylarim: „each result of 9 or 10,
    before applying modifiers, produces 2 additional hits"). Bez mnożnika trafień (X-89).
    """
    if not rules_hooks.hooks_at(rules_hooks.POINT_COMBAT_NATURAL_EXTRA_HITS, state, player_id):
        return 0
    extra = sum(
        rules_hooks.modify(
            rules_hooks.POINT_COMBAT_NATURAL_EXTRA_HITS, state, player_id, 0,
            {"kind": kind, "base_type": base_type, "natural": int(d)},
        )
        for d in dice
    )
    if extra:
        # Public note for the faction signature (RULES.md 64.5) - the component that produced the
        # extra hits (J.N.S. Hylarim) names the combat system. No component id is hardcoded here.
        combat = state.active_combat
        ability_notes.note_point(
            state, player_id, rules_hooks.POINT_COMBAT_NATURAL_EXTRA_HITS,
            f"{extra} extra hit(s)", position=combat.position if combat else None,
        )
    return extra


def _roll_entry(
    unit: CombatUnit, dice: list[int], hits_on: int, hits: int, *, modifier: int | None = None
) -> dict[str, Any]:
    """Wpis rzutu do dziennika; ``modifier`` domyślnie modyfikator combat jednostki."""
    return {
        "baseType": unit.base_type,
        "name": unit.name,
        "hitsOn": hits_on,
        "modifier": unit.modifier if modifier is None else modifier,
        "dice": dice,
        "hits": hits,
    }


def _remove_units(
    state: GameState, combat: ActiveCombat, player_id: str, base_type: str, count: int
) -> None:
    """Zdejmuje ``count`` jednostek gracza z miejsca walki (mutuje ``state``)."""
    remove_units_in_zone(
        state, combat.position, _zone(combat.kind, combat.planet), player_id, base_type, count
    )


def note_destroyed(
    combat: ActiveCombat, player_id: str, base_type: str, count: int, hits_on: int
) -> None:
    """Zapisuje w walce ślad zniszczonych statków (karta Courageous to the End, RULES.md 53.5.c)."""
    if combat.kind != "space":  # w walce kosmicznej walczą tylko statki (także Z-Grav)
        return
    combat.destroyed_ships = [
        *combat.destroyed_ships,
        *({"player": player_id, "base_type": base_type, "hits_on": hits_on},) * count,
    ]


def remove_units_in_zone(
    state: GameState, position: str, zone: str, player_id: str, base_type: str, count: int
) -> None:
    """Zdejmuje ``count`` jednostek gracza ze strefy (``"space"``/planeta) — mutuje ``state``."""
    unit_ops.remove_units(
        state, state.systems[position], zone, player_id, base_type, count, UnitCause.DESTROYED
    )


def remote_afb_units(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, player_id: str, active: str
) -> list[tuple[str, CombatUnit]]:
    """PAX Trrakan: ``(position, group)`` pairs of a combat participant that may roll
    ANTI-FIGHTER BARRAGE against ``active`` from a system that contains their command token and
    is adjacent to it (hook ``unit_ability.remote``, ctx ``ability`` = "afb").

    ONE reader for the AFB step and the "has AFB" check. The groups come from ``combat_units``,
    so a unit that lost the ability in its own system (Entropic Scar, Quietus) keeps none. The
    extra-die hooks stay local: only the units in the combat system pick a bonus group.
    """
    if not rules_hooks.hooks_at(rules_hooks.POINT_UNIT_ABILITY_REMOTE, state, player_id):
        return []
    found: list[tuple[str, CombatUnit]] = []
    for position in sorted(board_graph.neighbors_for_player(state, grid, player_id, active)):
        if not rules_hooks.permits(
            rules_hooks.POINT_UNIT_ABILITY_REMOTE, state, player_id,
            {"ability": "afb", "position": position, "active": active, "grid": grid},
        ):
            continue
        for unit in combat_units(
            state, grid, registry, kind="space", position=position, planet=None,
            player_id=player_id,
        ):
            if unit.afb_hits_on:
                found.append((position, unit))
    return found


def resolve_afb(state: GameState, grid: HexGrid, registry: StaticDataRegistry) -> GameState:
    """Anti-Fighter Barrage obu stron jednocześnie (W4): trafienia niszczą myśliwce przeciwnika."""
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    timing.require_no_limit_window(state)  # nadwyżka puli floty najpierw (RULES.md 42.1)
    # HOOK-CANDIDATE (T-0448): the Assail feed note is written at each AFB roll group below
    # (local import: the faction hooks module sits above this layer).
    from src.core.hooks.factions import firmament

    combat = _combat(state)
    if combat.step is not CombatStep.AFB:
        raise ValueError("Anti-Fighter Barrage is not the current combat step.")
    new_state = state
    afb: dict[str, list[dict[str, Any]]] = {}
    hits_by: dict[str, int] = {}
    for pid in (combat.attacker, combat.defender):
        entries: list[dict[str, Any]] = []
        total = 0
        all_units = side_units(new_state, grid, registry, pid)
        afb_units = [u for u in all_units if u.afb_hits_on]
        # PAX Trrakan: units in adjacent systems with the player's command token roll their own
        # AFB against the combat system (hook ``unit_ability.remote``); their hits also only
        # destroy the opponent's fighters there (W4). AFB is mandatory, so every such unit rolls
        # (the card's permission covers all of them, never "one chosen system").
        remote = remote_afb_units(new_state, grid, registry, pid, combat.position)
        # The extra-die sources pick among EVERY group that rolls, remote ones included; a group
        # of a type that also stands in the combat system takes the die there, never twice.
        bonus = afb_extra_by_type(new_state, pid, [*afb_units, *(u for _p, u in remote)])
        local_types = {unit.base_type for unit in afb_units}
        opponent_id = combat.defender if pid == combat.attacker else combat.attacker
        for unit in afb_units:
            assert unit.afb_hits_on is not None
            # Assail (RULES.md 62.30): +1 to unit ability rolls against the puppeted player; the
            # owner's own abilities skip a unit immune to them (PAX Tyrant's Lament).
            ignore_owner = unit_immunity.ignores_owner_abilities(new_state, pid, unit.base_type)
            vs = rules_hooks.roll_vs(
                new_state, pid, opponent_id, "afb",
                without_owner_unit_sources=ignore_owner,
            )
            extra = bonus.get(unit.base_type, 0)
            # The champion rolls its own AFB below (The Cavalry, RULES.md 62.21).
            rolling = unit.count - (1 if unit.champion_afb_hits_on is not None else 0)
            # Galvanized units roll 1 additional AFB die each (RULES.md 62.27).
            extra += min(unit.galvanized_dice, rolling)
            new_state, dice = roll_dice(new_state, rolling * unit.afb_dice + extra)
            # Only Assail's share of ``vs``, not the whole ``roll_vs_player`` sum (T-0448 review).
            firmament.note_assail(
                new_state, pid, opponent_id, "afb", len(dice),
                firmament.assail_modifier(
                    new_state, pid, opponent_id,
                    without_owner_unit_sources=ignore_owner,
                ),
            )
            hits = count_hits([d + vs for d in dice], unit.afb_hits_on)
            total += hits
            # Modyfikatory combat (Fragile) nie dotyczą AFB (F_jol_nar): przerzut liczy bez nich.
            entry = _roll_entry(unit, dice, unit.afb_hits_on, hits, modifier=vs)
            if extra:
                entry["extraDice"] = extra
            entries.append(entry)
        for unit in all_units:
            if unit.champion_afb_hits_on is None or unit.count <= 0:
                continue
            ignore_owner = unit_immunity.ignores_owner_abilities(new_state, pid, unit.base_type)
            vs = rules_hooks.roll_vs(
                new_state, pid, opponent_id, "afb",
                without_owner_unit_sources=ignore_owner,
            )
            new_state, dice = roll_dice(new_state, unit.champion_afb_dice)
            firmament.note_assail(
                new_state, pid, opponent_id, "afb", len(dice),
                firmament.assail_modifier(
                    new_state, pid, opponent_id,
                    without_owner_unit_sources=ignore_owner,
                ),
            )
            hits = count_hits([d + vs for d in dice], unit.champion_afb_hits_on)
            total += hits
            entry = _roll_entry(unit, dice, unit.champion_afb_hits_on, hits, modifier=vs)
            entry["name"] = _champion_name(unit)
            entries.append(entry)
        # PAX Trrakan: a remote group is a group like any other - it gets the Trrakan extra die
        # and its galvanized units roll 1 additional die each (RULES.md 62.27). An extra die
        # already given to the same base type in the combat system is not granted twice.
        for position, unit in remote:
            assert unit.afb_hits_on is not None
            ignore_owner = unit_immunity.ignores_owner_abilities(new_state, pid, unit.base_type)
            vs = rules_hooks.roll_vs(
                new_state, pid, opponent_id, "afb",
                without_owner_unit_sources=ignore_owner,
            )
            extra = 0 if unit.base_type in local_types else bonus.get(unit.base_type, 0)
            extra += min(unit.galvanized_dice, unit.count)
            new_state, dice = roll_dice(new_state, unit.count * unit.afb_dice + extra)
            firmament.note_assail(
                new_state, pid, opponent_id, "afb", len(dice),
                firmament.assail_modifier(
                    new_state, pid, opponent_id,
                    without_owner_unit_sources=ignore_owner,
                ),
            )
            hits = count_hits([d + vs for d in dice], unit.afb_hits_on)
            total += hits
            entry = _roll_entry(unit, dice, unit.afb_hits_on, hits, modifier=vs)
            if extra:
                entry["extraDice"] = extra
            entry["remote"] = position  # the source system of the roll (log / activity note)
            entries.append(entry)
            # The Activity feed names the remote system: an ability note carries it (T-0235).
            ability_notes.note_point(
                new_state, pid, rules_hooks.POINT_UNIT_ABILITY_REMOTE,
                "ANTI-FIGHTER BARRAGE", position=combat.position, source_position=position,
            )
        # Quietus shuts down granted unit abilities too (R_abilities notes/12.1, 62.28); the
        # Entropic Scar is per unit - an anomaly-immune unit keeps the grant usable (Tyrant).
        if pid in combat.afb_extra and _granted_afb_allowed(
            new_state, grid, registry, pid, combat.position
        ):
            # AFB nadany komponentem (Metali Void Armaments): gracz zgodził się go użyć w ofercie
            # na starcie walki; hook podaje próg i liczbę kości.
            grants = rules_hooks.forbidden(rules_hooks.POINT_COMBAT_AFB_GRANTED, state, pid)
            for grant in sorted(grants):
                grant_hits_on, grant_dice = (int(x) for x in grant.split(":"))
                new_state, dice = roll_dice(new_state, grant_dice)
                hits = count_hits(dice, grant_hits_on)
                total += hits
                entries.append(
                    {"baseType": "relic", "name": "Anti-Fighter Barrage (relic)",
                     "hitsOn": grant_hits_on, "modifier": 0, "dice": dice, "hits": hits}
                )
        afb[pid] = entries
        hits_by[pid] = total

    new_state = new_state.clone()
    combat = _combat(new_state)
    combat.afb = afb
    for pid, entries in afb.items():
        if entries:
            triggers.fire(
                new_state, GameEvent.UNIT_ABILITY_USED, Moment.AFTER, subject=pid,
                ctx={"ability": "afb", "player": pid, "hits": hits_by[pid]},
            )
    if new_state.pending_offers:
        # Decyzje „po rzucie AFB" (Agnlan Oln: przerzut, RULES.md 62.3): skutki po odpowiedziach.
        combat.step = CombatStep.TRIGGERS
        combat.resume = _RESUME_AFB
        return new_state
    return _apply_afb(new_state, grid, registry)


def _champion_name(unit: CombatUnit) -> str:
    return f"{unit.name} ({unit.champion_label})" if unit.champion_label else unit.name


def _granted_afb_allowed(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
) -> bool:
    """Whether component-granted AFB may be used here: at least one of the player's units in the
    combat may use unit abilities (Entropic Scar / Quietus checked per unit type)."""
    return any(
        not unit_abilities.blocked_for(
            state, player_id, unit.base_type, position, registry
        )
        for unit in side_units(state, grid, registry, player_id)
    )


def afb_extra_sources(state: GameState, player_id: str) -> list[extra_dice.ExtraDie]:
    """Źródła dodatkowych kości AFB gracza (commander Argent, Strike Wing Ambuscade)."""
    return extra_dice.sources(state, player_id, rules_hooks.POINT_COMBAT_AFB_EXTRA_DICE)


def afb_extra_by_type(
    state: GameState, player_id: str, units: list[CombatUnit]
) -> dict[str, int]:
    """Dodatkowe kości AFB ``{base_type: kości}`` - każde źródło osobno, wg wyboru gracza
    (``ActiveCombat.afb_picks``); bez wyboru „auto” = najcelniejsza grupa (decyzja użytkownika
    2026-11-18, RULES.md 62.11)."""
    sources = afb_extra_sources(state, player_id)
    groups = {u.base_type: u.afb_hits_on or 99 for u in units if u.afb_hits_on}
    if not sources or not groups:
        return {}
    combat = state.active_combat
    chosen = dict(combat.afb_picks.get(player_id, {})) if combat is not None else {}
    picks = {
        e.key: chosen.get(e.key) or extra_dice.AUTO for e in sources
    }
    picks = {k: (v if v in groups or v == "none" else extra_dice.AUTO) for k, v in picks.items()}
    immune = {
        u.base_type for u in units
        if unit_immunity.ignores_owner_abilities(state, player_id, u.base_type)
    }
    return extra_dice.assign_for_units(sources, groups, picks, immune)


def set_afb_picks(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, player_id: str,
    picks: dict[str, str],
) -> GameState:
    """Gracz przypisuje dodatkowe kości AFB do grup przed rzutem (``auto`` / ``none`` / typ).

    Raises:
        ValueError: Poza krokiem AFB, gracz nie walczy, nieznane źródło albo grupa bez AFB.
    """
    combat = _combat(state)
    if combat.step is not CombatStep.AFB or player_id not in (combat.attacker, combat.defender):
        raise ValueError("Extra dice can be assigned only before your Anti-Fighter Barrage.")
    units = [u for u in side_units(state, grid, registry, player_id) if u.afb_hits_on]
    # PAX Trrakan: a remote group rolls too, so it may take an extra die (T-0235).
    remote = remote_afb_units(state, grid, registry, player_id, combat.position)
    groups = {u.base_type for u in units} | {u.base_type for _position, u in remote}
    sources = {e.key for e in afb_extra_sources(state, player_id)}
    for source, target in picks.items():
        if source not in sources:
            raise ValueError(f"No extra die from {source}.")
        if target not in groups and target not in (extra_dice.AUTO, "none"):
            raise ValueError("Choose one of your units with Anti-Fighter Barrage.")
    new_state = state.clone()
    _combat(new_state).afb_picks[player_id] = dict(picks)
    return new_state


_AFB_INFANTRY = "afb_infantry"  # ślad: piechota zniszczona przez wyniki AFB
AFB_RAID = "raid_formation"  # zdolność „trafienia AFB ponad myśliwce uszkadzają statki”


def _afb_infantry_kills(state: GameState, player_id: str, entries: list[dict[str, Any]]) -> int:
    """Ile piechoty przeciwnika niszczą wyniki AFB gracza (hook ``combat.afb_infantry_kill``:
    Strike Wing Alpha II - „each result of 9 or 10”). Liczy końcowe kości (po przerzutach)."""
    rules: dict[str, int] = {}
    for item in rules_hooks.forbidden(rules_hooks.POINT_COMBAT_AFB_INFANTRY_KILL, state, player_id):
        base_type, _, lowest = item.partition(":")
        rules[base_type] = int(lowest)
    kills = 0
    for entry in entries:
        need = rules.get(str(entry.get("baseType")))
        if need is not None:
            kills += sum(1 for d in entry.get("dice") or [] if int(d) >= need)
    return kills


def _destroy_space_infantry(
    state: GameState, registry: StaticDataRegistry, combat: ActiveCombat, roller: str,
    victim: str, kills: int,
) -> int:
    """Strike Wing Alpha II: destroys ``victim``'s infantry in the SPACE area of the active system.

    Used when the AFB step ends (``_afb_infantry``) so the FINAL dice count (a Scramble Frequency
    reroll changes the number) and cancelling hits never brings them back (F_argent
    strike-wing-alpha). A player who loses their last ground forces and meets the other
    conditions is eliminated at once (F_argent, R_elimination). Returns the number destroyed."""
    system = state.systems.get(combat.position)
    infantry = _units_map(system, "space", victim).get("infantry", 0)
    destroyed = min(kills, infantry)
    if destroyed <= 0:
        return 0
    _remove_units(state, combat, victim, "infantry", destroyed)
    ability_notes.note_point(
        state, roller, rules_hooks.POINT_COMBAT_AFB_INFANTRY_KILL,
        f"destroyed {destroyed} infantry",
    )
    eliminate_in_combat(state, registry, victim, roller)
    return destroyed


def eliminate_in_combat(
    state: GameState, registry: StaticDataRegistry, victim: str, by: str
) -> bool:
    """A player who meets every elimination condition DURING a combat is eliminated at once
    (R_elimination 1; F_argent strike-wing-alpha, F_nekro the-alastor 10) - never after the game
    is won (10.1: reaching the goal first wins). MUTATES; returns whether it happened."""
    from src.core import elimination  # lokalnie: elimination importuje moduły z triggerami

    if state.winner_id is not None or len(state.players) <= 1:
        return False
    if not elimination.meets_conditions(state, registry, victim):
        return False
    elimination.eliminate(state, registry, victim)
    _combat(state).effects.append({"kind": "eliminated", "player": victim, "by": by})
    return True


def _afb_infantry(
    state: GameState, registry: StaticDataRegistry, rollers: list[str] | None = None
) -> None:
    """Strike Wing Alpha II: infantry losses from the FINAL AFB dice (MUTATES ``state``).

    A roll's dice are final once its reaction window closes - the start of its Assign Hits action
    (``assign_combat_hits``/``sustain_one`` call this for the side being assigned) or the end of
    the AFB step when nothing was assigned. The destruction therefore lands before the assigned
    losses and before any Technological Singularity gain of that Assign Hits step (F_nekro
    technological-singularity/6.2); a Scramble Frequency reroll in the window sets the count
    (F_argent strike-wing-alpha/2). The ``afb_infantry`` effect entry keeps the sides still to
    settle, so a resumed ``_apply_afb`` cannot repeat it.
    """
    combat = _combat(state)
    if not combat.afb_assign and combat.step is not CombatStep.AFB:
        return
    pending = next(
        (
            effect for effect in combat.effects
            if effect.get("kind") == _AFB_INFANTRY and effect.get("pending")
        ),
        None,
    )
    if pending is None:
        return
    remaining = [str(pid) for pid in pending.get("pending") or []]
    settling = remaining if rollers is None else [pid for pid in remaining if pid in rollers]
    killed: dict[str, int] = dict(pending.get("killed") or {})
    for pid in settling:
        opponent = combat.defender if pid == combat.attacker else combat.attacker
        kills = _afb_infantry_kills(state, pid, combat.afb.get(pid, []))
        if kills and opponent in state.players:
            gone = _destroy_space_infantry(state, registry, combat, pid, opponent, kills)
            if gone:
                killed[opponent] = killed.get(opponent, 0) + gone
    if not settling:
        return
    pending["killed"] = killed
    pending["pending"] = [pid for pid in remaining if pid not in settling]
    log_entry = next((e for e in reversed(combat.log) if e.get("phase") == "AFB"), None)
    if log_entry is not None:
        losses = log_entry.setdefault("losses", {})
        for victim, count in killed.items():
            losses.setdefault(victim, {})["infantry"] = int(count)


def _settle_assigned(state: GameState, registry: StaticDataRegistry, player_id: str) -> None:
    """After a player's own hit assignment in a space combat (MUTATES): the last ground force
    lost there eliminates them at once (F_nekro the-alastor 10); then objectives deferred for
    them from the same simultaneous losses are offered - or dropped when they are gone."""
    from src.core import objective_events  # lokalnie: unika cyklu importów

    combat = _combat(state)
    opponent = combat.defender if combat.attacker == player_id else combat.attacker
    if combat.kind == "space":
        eliminate_in_combat(state, registry, player_id, opponent)
    mine = [e for e in combat.deferred_scores if e.get("player") == player_id]
    if not mine:
        return
    combat.deferred_scores = [e for e in combat.deferred_scores if e.get("player") != player_id]
    if player_id in state.players:
        for entry in mine:
            objective_events.offer_secret_if_held(state, player_id, entry["objective"])


def raid_targets(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, victim: str
) -> tuple[dict[str, int], dict[str, int]]:
    """Statki ``victim`` z WŁASNYM Sustain Damage: ``(nieuszkodzone, uszkodzone)`` po typach.

    Sustain Damage nadany komponentem (Metali Void Shielding) się nie liczy (C_relics)."""
    fresh: dict[str, int] = {}
    hurt: dict[str, int] = {}
    # Ground forces fighting as ships are ships of this combat (The Alastor - F_argent
    # raid-formation 6).
    as_ships = ship_roles.space_ships(state, registry, victim, _combat(state).position)
    for unit in side_units(state, grid, registry, victim):
        if not unit.sustain or not (is_space_unit(unit.base_type) or unit.base_type in as_ships):
            continue
        if unit.count - unit.damaged > 0:
            fresh[unit.base_type] = unit.count - unit.damaged
        if unit.damaged > 0:
            hurt[unit.base_type] = unit.damaged
    return fresh, hurt


def raid_damage(state: GameState, victim: str, ships: dict[str, int]) -> None:
    """Uszkadza wskazane statki ``victim`` w walce (Raid Formation, MUTUJE). Uszkodzenie nie jest
    użyciem Sustain Damage: bez okien Direct Hit / Reflective Shielding (F_argent)."""
    combat = _combat(state)
    system = state.systems[combat.position]
    for base_type, count in ships.items():
        now = damaged_count(system, "space", victim, base_type)
        set_damaged(system, "space", victim, base_type, now + count)
    hurt = {bt: int(count) for bt, count in ships.items() if count > 0}
    if hurt:
        # The AFB log entry may already exist (the dice became final at assignment time);
        # when Raid settles before the entry is created (``_apply_afb``), the caller reads
        # the effect entries instead.
        log_entry = next((e for e in reversed(combat.log) if e.get("phase") == "AFB"), None)
        if log_entry is not None:
            damaged = log_entry.setdefault("raidDamaged", {}).setdefault(victim, {})
            for base_type, count in hurt.items():
                damaged[base_type] = damaged.get(base_type, 0) + count


def _record_afb_raid(state: GameState) -> None:
    """Raid Formation (RULES.md 62.11, F_argent raid-formation/2): snapshot each side's fighter
    count at the moment the AFB dice are produced.

    The excess is the FINAL hits (after a Scramble Frequency reroll) minus these fighters - the
    fighters the AFB hits are about to destroy must not shrink the excess later, so the count is
    frozen here, on the ``AFB_RAID`` effect entry, while the settlement itself waits for the
    final dice (``_afb_raid``). Waylay does not change the excess (F_argent)."""
    combat = _combat(state)
    for pid, opponent in ((combat.attacker, combat.defender), (combat.defender, combat.attacker)):
        if any(e.get("kind") == AFB_RAID and e.get("player") == pid for e in combat.effects):
            continue  # recorded already (także wznowienie po decyzji)
        if not rules_hooks.permits(rules_hooks.POINT_COMBAT_AFB_RAID, state, pid):
            continue
        fighters = _units_map(state.systems.get(combat.position), "space", opponent).get(
            _FIGHTER, 0
        )
        combat.effects.append(
            {"kind": AFB_RAID, "player": pid, "target": opponent, "fighters": fighters}
        )


def _afb_raid(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry,
    rollers: list[str] | None = None,
) -> bool:
    """Raid Formation from the FINAL AFB dice (MUTATES ``state``); ``True`` when a ship choice
    was offered (the caller pauses before the hits are assigned).

    A roll's dice are final once its reaction window closes - the start of the opponent's Assign
    Hits action (``assign_combat_hits``/``sustain_one`` call this for the roller whose hits are
    being assigned, exactly like Strike Wing Alpha II's infantry) or the end of the AFB step in
    ``_after_losses``. A Scramble Frequency reroll before that point changes the excess
    (F_argent raid-formation/2; final-dice timing: user decision 2026-12-14); cancelling the
    assigned hits does not change it either (F_argent raid-formation/2). The
    excess is the final hits minus the fighters snapshot at roll time (``_record_afb_raid``).
    The choice is real only when undamaged targets outnumber the excess - then the player's
    decision (``FACTION_ABILITY_USED``) and ``True``; otherwise every undamaged target is damaged
    at once. Each entry settles once (``settled``), so a resumed flow cannot repeat it."""
    combat = _combat(state)
    offered = False
    for entry in list(combat.effects):
        if entry.get("kind") != AFB_RAID or entry.get("settled"):
            continue
        if "fighters" not in entry:
            # Legacy entry from a save written before the snapshot existed: the old code
            # already settled it when the dice were produced (damage applied or a choice
            # offer pending in the save), so it must never settle again here.
            entry["settled"] = True
            continue
        pid = str(entry["player"])
        if rollers is not None and pid not in rollers:
            continue
        opponent = str(entry["target"])
        hits = sum(int(e.get("hits", 0)) for e in combat.afb.get(pid, []))
        excess = hits - int(entry.get("fighters", 0))
        fresh, hurt = raid_targets(state, grid, registry, opponent)
        count = min(max(excess, 0), sum(fresh.values()) + sum(hurt.values()))
        entry["count"] = count
        entry["settled"] = True
        if count <= 0:
            continue
        if sum(fresh.values()) <= count:
            raid_damage(state, opponent, fresh)  # każdy cel i tak zostaje uszkodzony
            entry["damaged"] = dict(fresh)
            if fresh:
                ability_notes.note_point(state, pid, rules_hooks.POINT_COMBAT_AFB_RAID,
                                         f"{sum(fresh.values())} ship(s) damaged",
                                         position=combat.position)
            continue
        entry["pending"] = True
        from src.core import faction_components  # lokalnie: unika cyklu przy ładowaniu

        before = {offer.id for offer in state.pending_offers}
        faction_components.ability_used(state, pid, AFB_RAID, opponent)
        offers = [o.id for o in state.pending_offers if o.id not in before]
        entry["offers"] = offers  # the choice is pending only while one of these offers lives
        offered = offered or bool(offers)
    return offered


def _raid_choice_pending(state: GameState, roller: str) -> bool:
    """Whether ``roller``'s Raid Formation ship choice is still awaiting an answer.

    The choice is offered while the opponent's COMBAT_ASSIGN_HITS window stays open; while it
    is pending the assignment must not proceed - Raid Formation damage lands BEFORE hit
    assignment (RULES.md 62.11), never after it. Pending means the choice's own offer is still
    live in ``state.pending_offers``: an offer that disappeared without an answer (no legal
    answer left, the Argent player eliminated, a God-Mode phase skip) applies no damage and
    must not block the assignment (T-0801)."""
    combat = state.active_combat
    if combat is None:
        return False
    live = {offer.id for offer in state.pending_offers}
    for entry in combat.effects:
        if (
            entry.get("kind") != AFB_RAID
            or entry.get("player") != roller
            or not entry.get("pending")
        ):
            continue
        offers = entry.get("offers")
        if offers is None:
            # Legacy entry (save from before T-0801) without recorded ids: its live choice is
            # the roller's still-pending Raid Formation offer.
            ids = {
                o.id for o in state.pending_offers
                if o.player_id == roller and o.ctx.get("ability") == AFB_RAID
            }
        else:
            ids = set(offers)
        if live.intersection(ids):
            return True
    return False


_RESUME_AFB = "afb_apply"
_RESUME_AFB_END = "afb_raid_end"  # po decyzji Raid Formation na końcu kroku AFB: ``_after_losses``
_RESUME_ASSIGN = "assign"  # po ofertach „po rzucie”: otwórz przypisanie strat
_RESUME_ASSIGN_X89 = "assign_x89"  # po ofertach X-89: otwórz przypisanie bez pytania drugi raz
_RESUME_RETREAT = "retreat"  # po decyzjach ze strat (Brother Milor): krok Retreat albo koniec rundy


def afb_hits_pending(state: GameState, roller_id: str) -> bool:
    """Whether ``roller_id``'s Anti-Fighter Barrage hits still wait for assignment.

    That is the moment Scramble Frequency may reroll the roll: the AFB hits are assigned in the
    ASSIGN step and the window lasts until the opponent assigns them. A roll with no hits never
    opens the window (user decision 2026-12-09, same as Space Cannon / Bombardment).
    """
    combat = state.active_combat
    if combat is None or combat.step is not CombatStep.ASSIGN or not combat.afb_assign:
        return False
    if roller_id not in (combat.attacker, combat.defender):
        return False
    if not any(entry.get("dice") for entry in combat.afb.get(roller_id, [])):
        return False
    opponent = combat.defender if roller_id == combat.attacker else combat.attacker
    # Neutral units are assigned by the engine itself (``_auto_assign_neutral``): no window.
    return opponent in state.players and combat.pending_hits.get(opponent, 0) > 0


def _afb_hit_split(
    state: GameState, combat: ActiveCombat, roller_id: str, hits: int
) -> tuple[dict[str, int], dict[str, int], dict[str, dict[str, Any]]]:
    """Where one player's AFB hits land: ``(pending hits, action-card hits, hit targets)``.

    Waylay (``combat.afb_all_ships``) produces the hits against every ship; otherwise only the
    opponent's fighters take them and the surplus is lost (W4). The first two maps are keyed by
    the player who assigns the hits (the opponent); ``hit targets`` lists only the hits that must
    go to fighters.
    """
    opponent = combat.defender if roller_id == combat.attacker else combat.attacker
    if hits <= 0:
        return {}, {}, {}
    if rules_hooks.permits(rules_hooks.POINT_COMBAT_AFB_ALL_SHIPS, state, roller_id):
        # Waylay is an action card: units immune to action cards cannot take these hits
        # (PAX Tyrant's Lament, ``core/unit_immunity``).
        return {opponent: hits}, {opponent: hits}, {}
    fighters = _units_map(
        state.systems.get(combat.position), _zone(combat.kind, combat.planet), opponent
    ).get(_FIGHTER, 0)
    landed = min(hits, fighters)  # nadwyżka przepada (W4)
    if not landed:
        return {}, {}, {}
    return {opponent: landed}, {}, {
        opponent: {"types": [_FIGHTER], "count": landed, "label": "Anti-Fighter Barrage"}
    }


def reroll_afb(
    state: GameState, registry: StaticDataRegistry, roller_id: str
) -> GameState:
    """Scramble Frequency on ANTI-FIGHTER BARRAGE: that player rerolls all of their AFB dice.

    The number of dice stays the same; hits are recomputed from the new dice with the same
    modifiers (plus ``roll_vs``) and routed the same way (Waylay still sends them at every ship).
    A reroll that leaves nothing to assign ends the AFB step here, as an AFB roll with no hits
    does.

    MUTATES ``state`` (the caller's clone). Returns the state to continue with: ``state`` itself,
    or the advanced state when the AFB step is over.

    Raises:
        ValueError: No Anti-Fighter Barrage roll of ``roller_id`` waits for assignment.
    """
    combat = _combat(state)
    if not afb_hits_pending(state, roller_id):
        raise ValueError("There is no Anti-Fighter Barrage roll to reroll.")
    opponent = combat.defender if roller_id == combat.attacker else combat.attacker
    from src.core import space_cannon  # lokalnie: space_cannon importuje battle

    fresh, _ = space_cannon.reroll_entries(state, combat.afb[roller_id], roller=roller_id)
    combat = _combat(state)
    combat.afb = {**combat.afb, roller_id: fresh}
    hits_by = {
        pid: sum(int(entry.get("hits", 0)) for entry in combat.afb.get(pid, []))
        for pid in (combat.attacker, combat.defender)
    }
    log_entry = next((e for e in reversed(combat.log) if e.get("phase") == "AFB"), None)
    if log_entry is not None:
        log_entry["rolls"] = combat.afb
        log_entry["hits"] = hits_by
        log_entry["rerolled"] = True
    pending, card, targets = _afb_hit_split(state, combat, roller_id, hits_by[roller_id])
    # Replace only this roll's share of the assigner's hits (the other side's hits wait under
    # the other key).
    combat.pending_hits.pop(opponent, None)
    combat.card_hits.pop(opponent, None)
    combat.hit_targets.pop(opponent, None)
    combat.pending_hits.update(pending)
    combat.card_hits.update(card)
    combat.hit_targets.update(targets)
    window = state.pending_window
    if (
        not pending
        and window is not None
        and window.window_type is WindowType.COMBAT_ASSIGN_HITS
    ):
        triggers._drop_from_queue(window, opponent)
        if window.is_complete:
            timing.set_pending_window(state, None)
            from src.core.state_grid import grid_from_state  # lokalnie: unika cyklu importów

            return _after_losses(state, grid_from_state(state, registry), registry)
    return state


def _apply_afb(state: GameState, grid: HexGrid, registry: StaticDataRegistry) -> GameState:
    """Skutki rzutów AFB zapisanych w ``combat.afb`` (MUTUJE ``state`` - klon wołającego)."""
    new_state = state
    combat = _combat(new_state)
    afb = combat.afb
    hits_by = {
        pid: sum(int(e.get("hits", 0)) for e in afb.get(pid, []))
        for pid in (combat.attacker, combat.defender)
    }
    losses: dict[str, dict[str, int]] = {}
    if not any(e.get("kind") == _AFB_INFANTRY for e in combat.effects):
        # Strike Wing Alpha II: infantry die from the FINAL dice of the AFB roll, once its
        # reaction window closes and before the hits are assigned (F_argent strike-wing-alpha/2,
        # F_nekro technological-singularity/6.2). Each side settles when it becomes final
        # (``assign_combat_hits``); ``_after_losses`` settles whatever is left at the step end.
        combat.effects.append({
            "kind": _AFB_INFANTRY, "killed": {},
            "pending": [combat.attacker, combat.defender],
        })
    # Raid Formation: snapshot the fighters now, settle from the FINAL dice later
    # (``_afb_raid``) - a Scramble Frequency reroll in the assignment window must change the
    # excess (F_argent raid-formation/2; user decision 2026-12-14). Rolls whose opponent will
    # not assign (no hits to
    # assign, or a neutral whose losses are automatic) have no window: they are final already.
    _record_afb_raid(new_state)
    pending_hits: dict[str, int] = {}
    card_hits: dict[str, int] = {}
    hit_targets: dict[str, dict[str, Any]] = {}
    for pid in (combat.attacker, combat.defender):
        pending, card, targets = _afb_hit_split(new_state, combat, pid, hits_by[pid])
        pending_hits.update(pending)
        for hit_player, amount in card.items():
            card_hits[hit_player] = card_hits.get(hit_player, 0) + amount
        hit_targets.update(targets)
    saved_pending, saved_card = combat.pending_hits, combat.card_hits
    combat.pending_hits = dict(pending_hits)
    combat.card_hits = {**saved_card, **card_hits}
    queued = {
        pid
        for pid in (combat.attacker, combat.defender)
        if required_hits(new_state, grid, registry, pid) > 0
    }
    combat.pending_hits, combat.card_hits = saved_pending, saved_card
    immediate = [
        pid
        for pid in (combat.attacker, combat.defender)
        if (combat.defender if pid == combat.attacker else combat.attacker)
        == NEUTRAL_PLAYER_ID
        or (combat.defender if pid == combat.attacker else combat.attacker) not in queued
    ]
    if _afb_raid(new_state, grid, registry, immediate):
        combat.step = CombatStep.TRIGGERS
        combat.resume = _RESUME_AFB
        return new_state
    for hit_player, amount in card_hits.items():
        combat.card_hits[hit_player] = combat.card_hits.get(hit_player, 0) + amount
    raid: dict[str, dict[str, int]] = {}
    for entry in combat.effects:
        if entry.get("kind") == _AFB_INFANTRY:
            for victim, n in dict(entry.get("killed") or {}).items():
                losses.setdefault(str(victim), {})["infantry"] = int(n)
        if entry.get("kind") == AFB_RAID and entry.get("damaged"):
            raid[str(entry["target"])] = {str(k): int(v) for k, v in entry["damaged"].items()}
    log_entry: dict[str, Any] = {
        "round": combat.round, "phase": "AFB", "rolls": afb, "hits": hits_by,
        "losses": losses, "sustained": {},
    }
    if raid:
        log_entry["raidDamaged"] = raid  # Raid Formation: statki uszkodzone (nie Sustain Damage)
    combat.log.append(log_entry)
    if pending_hits:
        # Przeciwnik sam przypisuje trafienia AFB w kroku ASSIGN: Waylay - dowolne statki
        # (Sustain Damage), zwykłe AFB - tylko myśliwce (wymagany cel ``hit_targets``). Po nim
        # ``_after_losses`` kończy krok AFB (``afb_assign``).
        combat.afb_assign = True
        combat.pending_hits = pending_hits
        combat.hit_targets.update(hit_targets)
        for pid in combat.pending_hits:
            if pid == NEUTRAL_PLAYER_ID:
                _auto_assign_neutral(new_state, grid, registry, pid)
        queue = [
            pid
            for pid in (combat.defender, combat.attacker)
            if required_hits(new_state, grid, registry, pid) > 0
        ]
        if queue:
            combat.step = CombatStep.ASSIGN
            return timing.open_window(
                new_state,
                WindowType.COMBAT_ASSIGN_HITS,
                queue,
                context={"position": combat.position},
            )
        combat.afb_assign = False
        combat.pending_hits = {}
        combat.card_hits = {}
    return _after_losses(new_state, grid, registry)


def _reroll_misses(
    state: GameState, unit: CombatUnit, dice: list[int]
) -> tuple[GameState, list[int]]:
    """Przerzuca chybienia raz (hook ``combat.reroll_misses``); trafienia zostają bez zmian."""
    misses = [i for i, d in enumerate(dice) if d + unit.modifier < unit.base_hits_on]
    if not misses:
        return state, dice
    new_state, again = roll_dice(state, len(misses))
    result = list(dice)
    for index, value in zip(misses, again, strict=True):
        result[index] = value
    return new_state, result


def roll_round(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    side: str | None = None,
) -> GameState:
    """Rzuty combat i otwarcie przypisania strat.

    ``side=None`` rzuca za wszystkie strony, które jeszcze nie rzuciły (atakujący pierwszy — W5).
    ``side=<gracz>`` rzuca TYLKO za tę stronę (każdy gracz klika swój rzut, nie muszą jednocześnie):
    wynik czeka w ``combat.side_rolls``, a gdy rzuciły obie strony, runda idzie dalej
    (trafienia dodatkowe, przypisanie strat) tak samo jak przy rzucie za obie naraz.
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    timing.require_no_limit_window(state)  # nadwyżka puli floty najpierw (RULES.md 42.1)
    # HOOK-CANDIDATE (T-0448): Assail's feed note per rolled combat group (local import: the
    # faction hooks module sits above this layer).
    from src.core.hooks.factions import firmament

    _require_ships_picked(state)
    combat = _combat(state)
    if combat.step is not CombatStep.ROLL:
        raise ValueError("Combat dice are not the current combat step.")
    sides = (combat.attacker, combat.defender)
    if side is not None:
        if side not in sides:
            raise ValueError("That player is not a side of this combat.")
        if side in combat.side_rolls:
            raise ValueError("This side has already rolled its combat dice this round.")
    if any(not side_units(state, grid, registry, pid) for pid in sides):
        # Strona straciła ostatnie jednostki przed rzutem (Indoctrination, Greyfire Mutagen):
        # przegrywa natychmiast, bez rzutów (F_yin, RULES.md 62.10).
        return _finish_round(state.clone(), grid, registry)
    new_state = state
    rolls: dict[str, list[dict[str, Any]]] = {}
    hits_by: dict[str, int] = {}
    for pid in sides:
        # Neutralni nie mają kto kliknąć: rzucają razem z drugą stroną.
        if pid in combat.side_rolls or (
            side is not None and pid != side and pid != NEUTRAL_PLAYER_ID
        ):
            continue
        entries: list[dict[str, Any]] = []
        total = 0
        for unit in side_units(new_state, grid, registry, pid):
            new_state, dice = roll_dice(new_state, unit.total_dice)
            if rules_hooks.permits(
                rules_hooks.POINT_COMBAT_REROLL_MISSES, state, pid, {"base_type": unit.base_type}
            ):
                new_state, dice = _reroll_misses(new_state, unit, dice)
            firmament.note_assail(
                new_state, pid,
                combat.defender if pid == combat.attacker else combat.attacker,
                "combat", len(dice), unit.assail_bonus,
            )
            bonus = _dice_bonus(unit, len(dice))
            hits = sum(
                1 for d, b in zip(dice, bonus, strict=False)
                if d + unit.modifier + b >= unit.base_hits_on
            )
            # Hook MODIFY: mnożnik trafień (X-89 ΩΩ: ×2 w walce naziemnej, nie w kosmicznej).
            hits *= rules_hooks.modify(
                rules_hooks.POINT_COMBAT_HIT_MULTIPLIER, state, pid, 1,
                {"kind": combat.kind, "base_type": unit.base_type},
            )
            hits += natural_extra_hits(new_state, pid, combat.kind, unit.base_type, dice)
            total += hits
            entry = _roll_entry(unit, dice, unit.base_hits_on, hits)
            if any(bonus):
                entry["bonus"] = bonus
            if unit.champion_hits_on is not None:
                entry["champion"] = {
                    "dice": unit.champion_dice, "hitsOn": unit.champion_hits_on,
                    "name": _champion_name(unit),
                }
            entries.append(entry)
        rolls[pid] = entries
        hits_by[pid] = total
    # Strona, która rzuciła wcześniej, wraca z ``side_rolls`` (trafienia = suma wpisów rzutu).
    rolls = {pid: rolls.get(pid) or combat.side_rolls.get(pid, []) for pid in sides
             if pid in rolls or pid in combat.side_rolls}
    for pid in combat.side_rolls:
        hits_by.setdefault(pid, sum(int(e.get("hits") or 0) for e in combat.side_rolls[pid]))
    if len(rolls) < len(sides):
        # Rzuciła dopiero jedna strona: wynik czeka na drugą, runda stoi w kroku ROLL.
        waiting = new_state.clone()
        _combat(waiting).side_rolls = rolls
        return waiting
    new_state, thalnos = _roll_thalnos(new_state, combat, rolls, hits_by)
    extra_by = _extra_hits(state, combat, hits_by)
    for pid, extra in extra_by.items():
        hits_by[pid] += extra

    early = list(combat.side_rolls)  # strony, które rzuciły wcześniej osobno
    new_state = new_state.clone()
    combat = _combat(new_state)
    combat.side_rolls = {}
    combat.destroyed_ships = []  # ślady kart reakcji dotyczą ostatnich strat
    combat.sustained_ships = []
    combat.sustain_spent = {}  # a new Roll Dice step = a new timing window (F_empyrean dynamo 1)
    combat.stepwise_assign = []
    offers_before = len(new_state.pending_offers)
    for pid in rolls:
        triggers.fire(
            new_state, GameEvent.COMBAT_ROLL, Moment.AFTER, subject=pid,
            ctx={"kind": "combat", "player": pid, "hits": hits_by[pid]},
        )
    combat.rolls = rolls
    for owner, result in thalnos.items():
        ability_notes.note(
            new_state, owner, "relics:thalnos",
            f"The Crown of Thalnos rolled {result['dice']}: {result['hits']} hit(s) for you, "
            f"{result['opponentHits']} for your opponent.",
            position=combat.position,
        )
    combat = _combat(new_state)
    combat.pending_hits = {
        combat.defender: hits_by[combat.attacker],
        combat.attacker: hits_by[combat.defender],
    }
    combat.log.append(
        {
            "round": combat.round,
            "phase": "COMBAT",
            "rolls": rolls,
            "early": early,
            "hits": hits_by,
            "extra": extra_by,
            _CROWN_ENTRY: thalnos,
            "losses": {},
            "sustained": {},
        }
    )
    for pid in (combat.defender, combat.attacker):
        if pid == NEUTRAL_PLAYER_ID:
            _auto_assign_neutral(new_state, grid, registry, pid)
    # Oferty „po rzucie” (Wrath of Kenara) zmieniają kości PRZED przypisaniem strat: walka czeka
    # w TRIGGERS, a przypisanie otwiera ``resume_after_triggers`` (RULES.md 56, 62.6).
    if len(new_state.pending_offers) > offers_before:
        combat.step = CombatStep.TRIGGERS
        combat.resume = _RESUME_ASSIGN
        return new_state
    return _open_assign(new_state, grid, registry)


def is_thalnos_entry(entry: Mapping[str, Any]) -> bool:
    return bool(entry.get(_CROWN_ENTRY))


def thalnos_log(entry: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The per-owner Crown of Thalnos results of a combat log entry."""
    return dict(entry.get(_CROWN_ENTRY) or {})


def thalnos_entry_hits(entry: Mapping[str, Any]) -> int:
    """Hits a Crown of Thalnos roll produces for its owner (each success, no unit modifiers)."""
    dice = [int(d) for d in entry.get("dice", [])]
    bonus = list(entry.get("bonus") or [0] * len(dice))
    return sum(1 for d, b in zip(dice, bonus, strict=False) if d + b >= _THALNOS_HIT)


def thalnos_backfire(
    combat: ActiveCombat, rolls: Mapping[str, list[dict[str, Any]]]
) -> dict[str, int]:
    """Hits each side gets from the OPPONENT's failed Crown of Thalnos dice."""
    sides = (combat.attacker, combat.defender)
    result = dict.fromkeys(sides, 0)
    for owner, entries in rolls.items():
        other = combat.defender if owner == combat.attacker else combat.attacker
        for entry in entries:
            if entry.get(_CROWN_ENTRY):
                result[other] += len(entry["dice"]) - thalnos_entry_hits(entry)
    return result


def _roll_thalnos(
    state: GameState,
    combat: ActiveCombat,
    rolls: dict[str, list[dict[str, Any]]],
    hits_by: dict[str, int],
) -> tuple[GameState, dict[str, dict[str, Any]]]:
    """The Crown of Thalnos (PAX): the dice on the card are rolled with the combat dice.

    Each success is 1 hit for the owner, each failure 1 hit for the opponent. The dice join the
    owner's ``rolls`` (physical dice, rerollable like the others); ``rolls`` and ``hits_by`` are
    updated in place, before anything reacts to the roll.
    """
    results: dict[str, dict[str, Any]] = {}
    for owner, count in sorted(combat.thalnos_dice.items()):
        if count <= 0 or owner not in rolls:
            continue
        state, dice = roll_dice(state, count)
        opponent = combat.defender if owner == combat.attacker else combat.attacker
        entry: dict[str, Any] = {
            "baseType": _CROWN_ENTRY, "name": "The Crown of Thalnos", "hitsOn": _THALNOS_HIT,
            "modifier": 0, "dice": dice, _CROWN_ENTRY: True,
        }
        entry["hits"] = thalnos_entry_hits(entry)
        rolls[owner] = [*rolls[owner], entry]
        backfire = count - entry["hits"]
        hits_by[owner] += entry["hits"]
        hits_by[opponent] += backfire
        results[owner] = {"dice": dice, "hits": entry["hits"], "opponentHits": backfire}
    return state, results


def _dice_bonus(unit: CombatUnit, dice: int) -> list[int]:
    """Per-die result bonus of a group's combat roll.

    The champion's dice come first and count against its own combat value (The Cavalry,
    RULES.md 62.21); Gravleash's +X goes to the dice of the first other ship (RULES.md 62.2).
    """
    bonus = [0] * dice
    start = 0
    if unit.champion_hits_on is not None:
        start = min(dice, unit.champion_dice)
        for i in range(start):
            bonus[i] = unit.base_hits_on - unit.champion_hits_on
    if unit.single_bonus:
        for i in range(start, min(dice, start + unit.dice_per_unit)):
            bonus[i] += unit.single_bonus
    return bonus


def roll_step_open(state: GameState) -> bool:
    """The round's COMBAT dice are on the table and no hit is assigned yet: the moment "after the
    Roll Dice step" (The Thundarian, RULES.md 62.21)."""
    combat = state.active_combat
    window = state.pending_window
    return (
        combat is not None
        and combat.step is CombatStep.ASSIGN
        and window is not None
        and window.window_type is WindowType.COMBAT_ASSIGN_HITS
        and window.cursor == 0
        and not combat.afb_assign
        and not combat.round_end_assign
        and not combat.start_assign
        and not combat.stepwise_assign
        and bool(combat.log)
        and combat.log[-1].get("phase") == "COMBAT"
        and not any(combat.log[-1].get("losses", {}).values())
        and not any(combat.log[-1].get("sustained", {}).values())
    )


def rewind_roll_step(state: GameState) -> None:
    """Hits are not assigned; the combat returns to the start of this round's Roll Dice step
    (The Thundarian, RULES.md 62.21). MUTATES ``state`` (the caller's clone).

    The roll, its hits (extra hits included), the hit targets it set and every die change on it
    are discarded; the round number and round effects stay (no new round start). The assignment
    window closes; the decisions about that roll go with it.
    """
    combat = _combat(state)
    if not roll_step_open(state):
        raise ValueError("There is no combat roll to return from right now.")
    entry = combat.log[-1]
    entry["phase"] = "REWOUND"
    combat.rolls = {}
    combat.side_rolls = {}
    combat.pending_hits = {}
    combat.card_hits = {}
    combat.hit_targets = {}
    combat.stepwise_assign = []
    combat.sustained_ships = []
    combat.sustain_spent = {}
    combat.destroyed_ships = []
    triggers.drop_offers(state, GameEvent.COMBAT_ROLL, Moment.AFTER)
    timing.set_pending_window(state, None)
    combat.step = CombatStep.ROLL
    # "Return to the start of this combat round's Roll Dice step": the step starts again, so
    # "before you roll dice" choices are made again (Gravleash Maneuvers - F_letnev gravleash 8).
    offers_before = len(state.pending_offers)
    triggers.fire(
        state, GameEvent.COMBAT_STEP, Moment.START, subject=combat.attacker,
        ctx={"step": ROLL_DICE_STEP, "kind": combat.kind, "position": combat.position,
             "attacker": combat.attacker, "defender": combat.defender, "rewound": True},
    )
    if len(state.pending_offers) > offers_before:
        combat.step = CombatStep.TRIGGERS
        combat.resume = _RESUME_ROLL


def _extra_hits(
    state: GameState, combat: ActiveCombat, dice_hits: dict[str, int]
) -> dict[str, int]:
    """Hook MODIFY: dodatkowe trafienia po rzutach OBU stron (Valkyrie Particle Weave, RULES 62.1).

    ``dice_hits`` = trafienia z kości każdej strony. Liczone przy rzucie i od nowa po każdej zmianie
    kości przed przypisaniem strat (przerzut, premia) - trafienie VPW nie przepada przy przerzucie.
    """
    opponent_of = {combat.attacker: combat.defender, combat.defender: combat.attacker}
    return {
        pid: rules_hooks.modify(
            rules_hooks.POINT_COMBAT_EXTRA_HITS, state, pid, 0,
            {
                "kind": combat.kind,
                "own_hits": dice_hits[pid],
                "opponent_hits": dice_hits.get(opponent_of[pid], 0),
            },
        )
        for pid in dice_hits
    }


def _direct_hits_to_non_fighters(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, combat: ActiveCombat
) -> None:
    """Hook FORBID ``combat.hits_to_non_fighters`` ([0.0.1], RULES.md 62.12) - MUTUJE klon.

    Trafienia z rzutów wskazanych grup (końcowe kości rundy, po przerzutach) stają się wymaganym
    celem przypisania: statki przeciwnika poza myśliwcami, „if able” (``_check_hit_targets``).
    """
    if combat.kind != "space":
        return
    opponent_of = {combat.attacker: combat.defender, combat.defender: combat.attacker}
    for pid, entries in combat.rolls.items():
        types = rules_hooks.forbidden(
            rules_hooks.POINT_COMBAT_HITS_TO_NON_FIGHTERS, state, pid,
            {"position": combat.position},
        )
        if not types:
            continue
        hits = sum(int(e.get("hits") or 0) for e in entries if e.get("baseType") in types)
        victim = opponent_of.get(pid)
        if hits <= 0 or victim is None:
            continue
        targets = [
            u.base_type for u in side_units(state, grid, registry, victim)
            if u.base_type != "fighter"
        ]
        if targets:
            # Etykieta = pełne nazwy rzucających grup z danych (np. „[0.0.1]”).
            names = sorted({str(e.get("name")) for e in entries if e.get("baseType") in types})
            _add_hit_target(combat, victim, targets, hits, " / ".join(names))


def _open_assign(state: GameState, grid: HexGrid, registry: StaticDataRegistry,
                 *, x89_offered: bool = False) -> GameState:
    """Okno przypisania strat po rzutach rundy (albo koniec rundy, gdy nikt nie ma trafień).

    ``x89_offered`` = the resume after the X-89 Bacterial Weapon prevention offers: the offers
    were made for this Assign Hits step already, so a declined card does not ask again.
    """
    combat = _combat(state)
    if not x89_offered:
        _offer_ground_force_prevention(state, grid, registry)
        if state.pending_offers:
            combat.step = CombatStep.TRIGGERS
            combat.resume = _RESUME_ASSIGN_X89
            return state
    _direct_hits_to_non_fighters(state, grid, registry, combat)
    queue = [
        pid
        for pid in (combat.defender, combat.attacker)
        if required_hits(state, grid, registry, pid) > 0
    ]
    for pid in queue:
        _hits_produced(state, combat, pid, required_hits(state, grid, registry, pid))
    if not queue:
        return _after_losses(state, grid, registry)
    combat.step = CombatStep.ASSIGN
    return timing.open_window(
        state,
        WindowType.COMBAT_ASSIGN_HITS,
        queue,
        context={"position": combat.position},
    )


def _offer_ground_force_prevention(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """``WHEN`` hits would destroy ground forces on a planet: the one destruction point asks
    (``core/destruction``, X-89 Bacterial Weapon PAX).

    Fired only in a ground combat (the card says "on a planet"). ``destroyed`` counts the ground
    forces that the pending hits would actually destroy after every SUSTAIN DAMAGE the owner could
    use, so a hit a mech can cancel does not open the offer. The owner decides before submitting
    the assignment, so the remaining hits (and so the surviving units) stay their choice.
    """
    combat = _combat(state)
    if combat.kind != "ground":
        return
    for pid in (combat.defender, combat.attacker):
        hits = required_hits(state, grid, registry, pid)
        if hits <= 0:
            continue
        units = assign_units(state, grid, registry, pid)
        destroyed = destruction.destroyed_after_sustain(
            hits, units, sustain_cancels(state, pid)
        )
        if destroyed <= 0:
            continue
        destruction.ask(
            state, player_id=pid, position=combat.position, planet=combat.planet or "",
            destroyed=destroyed, hits=hits, site=destruction.SITE_COMBAT,
        )


# -------------------------------------------------------------------------- straty


def neutral_loss_choice(
    units: list[CombatUnit], costs: dict[str, float], hits: int
) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    """Neutral losses (R_neutral_units notes/7 + notes/9): SUSTAIN DAMAGE first, then cheapest.

    notes/7: "When a hit is assigned against a group of neutral units, it is assigned to the unit
    that is lowest on the neutral unit reference card; generally ... the lowest cost."
    notes/9: "Neutral units with SUSTAIN DAMAGE use it to cancel hits before any remaining hits are
    assigned. For example, if a neutral destroyer and a neutral dreadnought take one hit, the
    dreadnought uses SUSTAIN DAMAGE to cancel it." So sustain PRE-EMPTS the order: one hit with a
    destroyer + dreadnought damages the dreadnought instead of destroying the destroyer. Neutral
    units always use every ability they can (notes/5), so every undamaged sustainable unit
    cancels a hit while hits remain (the most expensive group first - only equal-cost groups are
    interchangeable and keeping the valuable one intact loses least), and only the hits left over
    destroy units cheapest-first. Returns ``(sustain, destroy, destroy_damaged)``.

    Outside combat there is no such order: the speaker chooses the plan (notes/10.1), see
    ``space_cannon.assign_hits`` / ``invasion.assign_bombard_hits`` with ``decider``.
    """
    state = {
        u.base_type: [u.count, u.damaged, min(u.sustainable, u.count - u.damaged)] for u in units
    }
    sustain: dict[str, int] = {}
    destroy: dict[str, int] = {}
    destroy_damaged: dict[str, int] = {}
    left = hits
    # 1. SUSTAIN DAMAGE cancels hits before any hit is assigned (notes/9).
    for base_type in sorted(
        (bt for bt, (count, _, usable) in state.items() if count > 0 and usable > 0),
        key=lambda bt: (-costs.get(bt, 0.0), bt),
    ):
        while left > 0 and state[base_type][2] > 0:
            sustain[base_type] = sustain.get(base_type, 0) + 1
            state[base_type][1] += 1
            state[base_type][2] -= 1
            left -= 1
    # 2. Remaining hits: the unit lowest on the reference card (cost) takes them.
    for _ in range(left):
        alive = [bt for bt, (count, _, _) in state.items() if count > 0]
        if not alive:
            break
        base_type = min(alive, key=lambda bt: (costs.get(bt, 0.0), bt))
        count, damaged, _ = state[base_type]
        if damaged > 0:
            destroy_damaged[base_type] = destroy_damaged.get(base_type, 0) + 1
            state[base_type] = [count - 1, damaged - 1, state[base_type][2]]
        else:
            destroy[base_type] = destroy.get(base_type, 0) + 1
            state[base_type] = [count - 1, damaged, state[base_type][2]]
    return sustain, destroy, destroy_damaged


def _auto_assign_neutral(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, player_id: str
) -> None:
    """Przypisuje straty neutralnych automatycznie (nikt ich nie wybiera) — MUTUJE ``state``."""
    combat = _combat(state)
    required = required_hits(state, grid, registry, player_id)
    if required <= 0:
        combat.pending_hits[player_id] = 0
        return
    units = side_units(state, grid, registry, player_id)
    costs = {
        u.base_type: (registry.units[u.unit_id].cost or 0.0)
        for u in units
        if u.unit_id in registry.units
    }
    sustain, destroy, destroy_damaged = neutral_loss_choice(units, costs, required)
    by_type = {u.base_type: u for u in units}
    plan = plan_losses(
        by_type, sustain, destroy, destroy_damaged, required, sustain_cancels(state, player_id)
    )
    apply_losses(
        state, combat.position, _zone(combat.kind, combat.planet), player_id, by_type, plan
    )
    entry = combat.log[-1] if combat.log else None
    if entry is not None:
        entry["losses"][player_id] = losses_of(by_type, plan)
        entry["sustained"][player_id] = sustained_of(plan, sustain)
    combat.pending_hits[player_id] = 0


def plan_losses(
    units: dict[str, CombatUnit],
    sustain: dict[str, int],
    destroy: dict[str, int],
    destroy_damaged: dict[str, int],
    required: int,
    cancels: int = 1,
) -> dict[str, tuple[int, int]]:
    """Waliduje pokrycie trafień (W7/W8) i zwraca plan ``{base_type: (nowa liczba, uszkodzone)}``.

    ``cancels`` = ile trafień anuluje jedno użycie Sustain Damage (``sustain_cancels``). Przy
    ``cancels > 1`` ostatnie użycie może anulować mniej tylko wtedy, gdy zostało mniej trafień -
    czyli bez niszczenia jednostek: zniszczenie + Sustain anulujący 1 to „anulowanie tylko jednego”
    przy kilku trafieniach (F_letnev/noneuclidean-shielding/3).

    Współdzielone przez walkę, bombardowanie i Space Cannon Defense (RULES.md 40): w każdym
    przypadku właściciel jednostek sam wybiera straty, a Sustain Damage anuluje trafienie.

    Raises:
        ValueError: Zła liczba/typ, nadużycie Sustain Damage, suma różna od ``required``.
    """
    plan: dict[str, tuple[int, int]] = {}
    total = 0
    sustains_total = 0
    granted_used = 0  # Sustain Damage nadany komponentem: łącznie najwyżej 1 na przypisanie
    for base_type in set(sustain) | set(destroy) | set(destroy_damaged):
        s = max(0, sustain.get(base_type, 0))
        d = max(0, destroy.get(base_type, 0))
        dd = max(0, destroy_damaged.get(base_type, 0))
        if s + d + dd == 0:
            continue
        unit = units.get(base_type)
        if unit is None:
            raise ValueError(f"You have no {base_type} in this combat.")
        if s > unit.sustainable:
            raise ValueError(
                f"Only {unit.sustainable} {unit.name} can use Sustain Damage."
            )
        if unit.shield and (d or dd):
            raise ValueError(
                f"{unit.name} is not a ship - it can only use Sustain Damage to cancel hits."
            )
        if not unit.sustain:
            granted_used += max(0, s - (1 if unit.champion_sustain else 0))
        damaged_after = unit.damaged + s
        undamaged_after = unit.count - damaged_after
        if d > undamaged_after or dd > damaged_after:
            raise ValueError(f"Not enough {unit.name} for these losses.")
        plan[base_type] = (unit.count - d - dd, damaged_after - dd)
        total += s * cancels + d + dd
        sustains_total = sustains_total + s
    if granted_used > 1:
        raise ValueError("Only 1 of your ships can use Sustain Damage granted by a relic.")
    destroyed = total - sustains_total * cancels
    if total != required and not (
        cancels > 1 and sustains_total > 0 and destroyed == 0
        and required < total < required + cancels
    ):
        raise ValueError(f"Cover exactly {required} hit(s).")
    return plan


@dataclass(frozen=True)
class GalvanizedLosses:
    """The owner's choice which of the identical units are galvanized (RULES.md 62.27):
    ``{type: how many}`` of the units in each part of the assignment; no entry = "Auto"."""

    sustain: Mapping[str, int] = field(default_factory=dict)
    destroy: Mapping[str, int] = field(default_factory=dict)
    destroy_damaged: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class LossParts:
    """The hit assignment a plan came from (``plan_losses`` arguments + galvanized choice)."""

    sustain: Mapping[str, int]
    destroy: Mapping[str, int]
    destroy_damaged: Mapping[str, int]
    galvanized: GalvanizedLosses | None = None


def _parts_of(
    unit: CombatUnit, count: int, damaged: int, parts: LossParts | None
) -> tuple[unit_states.States, unit_states.States]:
    """``(sustained, destroyed)`` units of one group for the planned ``(count, damaged)``."""
    base_type = unit.base_type
    chosen = (parts.galvanized if parts is not None else None) or GalvanizedLosses()
    if parts is not None:
        numbers = tuple(
            max(0, part.get(base_type, 0))
            for part in (parts.sustain, parts.destroy, parts.destroy_damaged)
        )
    else:  # only the result is known: damaged units are destroyed first
        lost = unit.count - count
        hurt = max(0, min(lost, unit.damaged - damaged))
        numbers = (damaged - (unit.damaged - hurt), lost - hurt, hurt)
    sustain, destroy, destroy_damaged = numbers
    return unit_states.assign_hits(
        unit.states, sustain, destroy, destroy_damaged,
        (chosen.sustain.get(base_type), chosen.destroy.get(base_type),
         chosen.destroy_damaged.get(base_type)),
    )


def apply_sustain(
    state: GameState,
    position: str,
    zone: str,
    player_id: str,
    units: dict[str, CombatUnit],
    plan: dict[str, tuple[int, int]],
    parts: LossParts | None = None,
) -> dict[str, unit_states.States]:
    """Applies ONLY the SUSTAIN DAMAGE part of a plan (MUTATES ``state`` - clone).

    The destruction point pauses between the two halves of an assignment: damaged states must be
    on the board BEFORE the owner is asked ("the ship stays damaged if it had used SUSTAIN
    DAMAGE"), and the destroyed ships then go through ``destruction.destroy``. Returns the states
    that used SUSTAIN DAMAGE per type, exactly as ``apply_losses`` would report them.
    """
    system = state.systems[position]
    resolved = {
        bt: _parts_of(units[bt], count, damaged, parts) for bt, (count, damaged) in plan.items()
    }
    used: dict[str, unit_states.States] = {}
    for base_type, (sustained, _destroyed) in resolved.items():
        unit = units[base_type]
        to_sustain = sustained
        for unit_zone, n in unit.zones or ((unit.zone or zone, unit.count),):
            here = unit_states.read(system, unit_zone, player_id, base_type)
            mine = unit_states.participating(here, n)
            hurt_now = unit_states.overlap(mine, to_sustain)
            to_sustain -= hurt_now
            unit_states.write(
                system, unit_zone, player_id, base_type, unit_states.after_sustain(here, hurt_now)
            )
        if sustained.total:
            used[base_type] = sustained
    return used


def destroyed_states(
    units: dict[str, CombatUnit],
    plan: dict[str, tuple[int, int]],
    parts: LossParts | None = None,
) -> dict[str, unit_states.States]:
    """The units of a plan that are destroyed, by type and state group (``apply_losses``'s pick).

    The combat and SPACE CANNON sites hand these to ``destruction.destroy(exact=...)``, so the
    plan names exactly the units the assignment would have removed.
    """
    found: dict[str, unit_states.States] = {}
    for base_type, (count, damaged) in plan.items():
        _sustained, destroyed = _parts_of(units[base_type], count, damaged, parts)
        if destroyed.total:
            found[base_type] = destroyed
    return found


def apply_losses(
    state: GameState,
    position: str,
    zone: str,
    player_id: str,
    units: dict[str, CombatUnit],
    plan: dict[str, tuple[int, int]],
    parts: LossParts | None = None,
) -> dict[str, unit_states.States]:
    """Stosuje plan strat w strefie ``zone`` systemu ``position`` (MUTUJE ``state`` — klon).

    ``parts`` = the assignment behind the plan, with the owner's galvanized choice; without it
    galvanized units are lost last. A group spread over several zones (The Alastor, RULES.md
    62.24) loses / damages its units in zone order: space area first, then planets by id (user
    decision 2026-11-30). Returns the units (by state) that used SUSTAIN DAMAGE per type.

    Raises:
        ValueError: The galvanized choice does not fit a group.
    """
    system = state.systems[position]
    resolved = {
        bt: _parts_of(units[bt], count, damaged, parts) for bt, (count, damaged) in plan.items()
    }
    for base_type, (sustained, destroyed) in resolved.items():
        unit = units[base_type]
        rows: list[tuple[str, unit_states.States]] = []
        to_sustain, to_destroy = sustained, destroyed
        for unit_zone, n in unit.zones or ((unit.zone or zone, unit.count),):
            here = unit_states.read(system, unit_zone, player_id, base_type)
            mine = unit_states.participating(here, n)
            hurt_now = unit_states.overlap(mine, to_sustain)
            to_sustain -= hurt_now
            unit_states.write(
                system, unit_zone, player_id, base_type, unit_states.after_sustain(here, hurt_now)
            )
            lost = unit_states.overlap(unit_states.after_sustain(mine, hurt_now), to_destroy)
            to_destroy -= lost
            rows.append((unit_zone, lost))
        for unit_zone, lost in rows:
            if lost.total:
                unit_ops.remove_units(
                    state, system, unit_zone, player_id, base_type, lost.total,
                    UnitCause.DESTROYED, picked=lost,
                )
    return {bt: sustained for bt, (sustained, _) in resolved.items() if sustained.total}


def losses_of(
    units: dict[str, CombatUnit], plan: dict[str, tuple[int, int]]
) -> dict[str, int]:
    """Ile sztuk każdego typu zginęło wg planu (do dziennika)."""
    return {bt: units[bt].count - c for bt, (c, _) in plan.items() if units[bt].count - c}


def sustained_of(plan: dict[str, tuple[int, int]], sustain: dict[str, int]) -> dict[str, int]:
    """Ile razy użyto Sustain Damage per typ (do dziennika)."""
    return {bt: max(0, sustain.get(bt, 0)) for bt in plan if sustain.get(bt, 0) > 0}


def assign_combat_hits(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    player_id: str,
    *,
    sustain: dict[str, int],
    destroy: dict[str, int],
    destroy_damaged: dict[str, int],
    galvanized: GalvanizedLosses | None = None,
) -> GameState:
    """Gracz pokrywa trafienia: Sustain Damage, potem niszczenie (W7/W8).

    ``galvanized`` = which of the identical units are galvanized (RULES.md 62.27).

    Semantyka: najpierw ``sustain`` (nieuszkodzone ze zdolnością stają się uszkodzone), potem
    ``destroy`` (nieuszkodzone) i ``destroy_damaged`` (uszkodzone — także te właśnie uszkodzone).
    Suma = ``required_hits``.

    Raises:
        ValueError: Zła kolejność w oknie, zła liczba/typ, nadużycie Sustain Damage.
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    timing.require_no_limit_window(state)  # nadwyżka puli floty najpierw (RULES.md 42.1)
    _require_ships_picked(state)
    _require_no_paused_destruction(state)
    combat = _combat(state)
    window = state.pending_window
    if (
        combat.step is not CombatStep.ASSIGN
        or window is None
        or window.window_type is not WindowType.COMBAT_ASSIGN_HITS
    ):
        raise ValueError("There are no combat hits to assign right now.")
    if window.current_responder != player_id:
        raise ValueError(
            f"It is now {window.current_responder}'s turn to assign hits, not {player_id}."
        )

    new_state = state.clone()
    combat = _combat(new_state)
    # AFB: the roll this player is about to assign has its dice final now (the reaction window is
    # closing), so Strike Wing Alpha II's infantry die here - before the assigned losses and
    # before their Singularity trigger (F_argent strike-wing-alpha/2,
    # F_nekro technological-singularity/6.2).
    roller = combat.defender if player_id == combat.attacker else combat.attacker
    _afb_infantry(new_state, registry, [roller])
    # Raid Formation settles from the same final dice, before the assigned losses; a ship choice
    # pauses the assignment (the window stays open and the assigner retries after the answer).
    if _afb_raid(new_state, grid, registry, [roller]):
        return new_state
    if _raid_choice_pending(new_state, roller):
        raise ValueError(
            "Raid Formation: the Argent player must choose the ships to damage "
            "before hits are assigned."
        )

    units = {u.base_type: u for u in assign_units(new_state, grid, registry, player_id)}
    required = required_hits(new_state, grid, registry, player_id)
    cancels = sustain_cancels(new_state, player_id)
    plan = plan_losses(
        units, sustain, destroy, destroy_damaged, required, cancels,
    )
    _check_card_hits(
        new_state, player_id, units, (sustain, destroy, destroy_damaged)
    )
    _check_hit_targets(
        combat, player_id, units, (sustain, destroy, destroy_damaged), required, cancels
    )

    combat.hit_targets = {p: t for p, t in combat.hit_targets.items() if p != player_id}
    zone = _zone(combat.kind, combat.planet)
    if player_id in combat.stepwise_assign:
        # Started with ``sustain_one``: "before you assign hits" already fired for these hits.
        combat.stepwise_assign = [p for p in combat.stepwise_assign if p != player_id]
    else:
        triggers.fire(
            new_state, GameEvent.HITS_ASSIGNED, Moment.BEFORE, subject=player_id,
            ctx={"player": player_id, "kind": combat.kind, "hits": required},
        )
    combat.assigning_losses = player_id  # simultaneous losses of this step (the-alastor 10)
    parts = LossParts(sustain, destroy, destroy_damaged, galvanized)
    # Ships go through the one destruction point (Metali Void Shielding may cancel ONE ship's
    # destruction): SUSTAIN DAMAGE lands on the board first, then the destroyed ships are asked
    # about - the SAME pause X-89 uses for ground forces. Other units (ground forces fighting as
    # ships, The Alastor) keep the old path.
    ship_plan = {bt: value for bt, value in plan.items() if is_space_unit(bt)}
    other_plan = {bt: value for bt, value in plan.items() if bt not in ship_plan}
    used = apply_sustain(
        new_state, combat.position, zone, player_id, units, ship_plan, parts
    )
    other_used = apply_losses(
        new_state, combat.position, zone, player_id, units, other_plan, parts
    )
    used.update(other_used)
    ships = destroyed_states(units, ship_plan, parts)
    data: dict[str, Any] = {
        "tag": _ASSIGN_TAG,
        "player": player_id,
        "position": combat.position,
        "zone": zone,
        "hits_on": {bt: units[bt].base_hits_on for bt in units},
        "sustains": {
            bt: {
                "count": states.total,
                "states": {
                    "plain": states.plain, "damaged": states.damaged,
                    "galvanized": states.galvanized, "both": states.both,
                },
                "zone": units[bt].zone or zone,
                "shield": units[bt].shield,
            }
            for bt, states in used.items()
        },
        "sustain_counts": sustained_of(plan, sustain),
        "losses": {
            bt: {"count": lost, "undamaged": int(destroy.get(bt, 0))}
            for bt, lost in losses_of(units, other_plan).items()
        },
    }
    if ships and destruction.destroy(
        new_state, combat.position, zone, player_id,
        {bt: states.total for bt, states in ships.items()},
        exact=ships, resume=data, ships=True,
    ):
        return new_state  # the owner answers the offer; the continuation finishes the step
    data[destruction.REMOVED_KEY] = {
        bt: {
            "plain": states.plain, "damaged": states.damaged,
            "galvanized": states.galvanized, "both": states.both,
        }
        for bt, states in ships.items()
    }
    return _finish_assign(new_state, grid, registry, data)


# The continuation of a hit assignment paused by the destruction point (Metali Void Shielding).
_ASSIGN_TAG = "combat:assign"


@destruction.register_continuation(_ASSIGN_TAG)
def _assign_continuation(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    resume: Mapping[str, Any],
) -> GameState:
    """Finishes the assignment after the owner answered the destruction offer (new state)."""
    return _finish_assign(state, grid, registry, resume)


def _finish_assign(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    data: Mapping[str, Any],
) -> GameState:
    """The tail of one player's hit assignment (new state).

    Runs right after the losses, or - when a card paused the ships' destruction - after
    ``destruction.resume`` applied the real (possibly reduced) plan. ``data["losses"]`` = the
    non-ship losses, ``data[destruction.REMOVED_KEY]`` = the ships that really left; the
    remaining SUSTAIN DAMAGE records and the combat step follow exactly as without a pause.
    """
    combat = state.active_combat
    player = str(data.get("player") or "")
    if combat is None or combat.position != data.get("position") or not player:
        return state
    combat.assigning_losses = ""
    zone = str(data.get("zone") or "space")
    losses: dict[str, dict[str, int]] = {
        str(base_type): {"count": int(entry.get("count") or 0),
                         "undamaged": int(entry.get("undamaged") or 0)}
        for base_type, entry in (data.get("losses") or {}).items()
        if isinstance(entry, Mapping)
    }
    for base_type, raw in (data.get(destruction.REMOVED_KEY) or {}).items():
        states = _states_of(raw)
        gone = losses.setdefault(str(base_type), {"count": 0, "undamaged": 0})
        gone["count"] += states.total
        gone["undamaged"] += states.plain + states.galvanized
    hits_on = data.get("hits_on") or {}
    for base_type, lost in losses.items():
        if lost["count"] <= 0:
            continue
        # undamaged losses: repaired-after-sustain go first
        forget_sustain_spent(
            state, combat.position, zone, player, base_type, lost["undamaged"]
        )
        note_destroyed(
            combat, player, base_type, lost["count"], int(hits_on.get(base_type) or 0)
        )
    ground_hits = _pax_direct_hit_ground_forces(registry)
    for base_type, entry in (data.get("sustains") or {}).items():
        _note_sustain(
            state, registry, combat, player, str(base_type),
            int(entry.get("count") or 0), _states_of(entry.get("states")),
            str(entry.get("zone") or zone), bool(entry.get("shield")), ground_hits,
        )
    entry = combat.log[-1] if combat.log else None
    if entry is not None:
        # Merge: the same AFB entry may already hold the roll-step losses (Strike Wing Alpha II
        # infantry, settled when the dice became final).
        entry["losses"][player] = {
            **entry["losses"].get(player, {}),
            **{base_type: lost["count"] for base_type, lost in losses.items() if lost["count"]},
        }
        entry["sustained"][player] = _merged(
            entry["sustained"].get(player, {}),
            {bt: int(n) for bt, n in (data.get("sustain_counts") or {}).items()},
        )
    combat.pending_hits[player] = 0
    combat.card_hits[player] = 0

    new_state = timing.respond_current(state, player)
    _settle_assigned(new_state, registry, player)
    if timing.is_window_complete(new_state):
        new_state = timing.close_window(new_state)
        if _hold_for_sustain(
            new_state, registry,
            {bt: int(n) for bt, n in (data.get("sustain_counts") or {}).items()},
        ):
            return new_state
        return _after_losses(new_state, grid, registry)
    return new_state


def _states_of(raw: Any) -> unit_states.States:
    """A four-count state map read back from a pause's ``resume`` (JSON gives plain dicts)."""
    if not isinstance(raw, Mapping):
        return unit_states.States()
    return unit_states.States(
        **{key: int(raw.get(key) or 0) for key in ("plain", "damaged", "galvanized", "both")}
    )


def _note_sustains(
    state: GameState,
    registry: StaticDataRegistry,
    combat: ActiveCombat,
    player_id: str,
    units: dict[str, CombatUnit],
    zone: str,
    used_by_type: dict[str, int],
    states: Mapping[str, unit_states.States],
) -> None:
    """Records Sustain Damage uses for reaction cards (Direct Hit) and fires its AFTER event.

    Galvanized units that used it (``states``) get their own record: Direct Hit destroys exactly
    the ship that used SUSTAIN DAMAGE.

    MUTATES ``state`` (the caller's clone).
    """
    ground_hits = _pax_direct_hit_ground_forces(registry)
    for base_type, used in used_by_type.items():
        _note_sustain(
            state, registry, combat, player_id, base_type, used,
            states.get(base_type), units[base_type].zone or zone, units[base_type].shield,
            ground_hits,
        )


def _note_sustain(
    state: GameState,
    registry: StaticDataRegistry,
    combat: ActiveCombat,
    player_id: str,
    base_type: str,
    used: int,
    states: unit_states.States | None,
    zone: str,
    shield: bool,
    ground_hits: bool | None = None,
) -> None:
    """One type's SUSTAIN DAMAGE use: the Direct Hit record and the AFTER event (mutates).

    Split out so a paused hit assignment's continuation can note the uses without rebuilding
    every ``CombatUnit`` (T-0242).
    """
    if ground_hits is None:
        ground_hits = _pax_direct_hit_ground_forces(registry)
    # W walce kosmicznej walczą tylko statki; w naziemnej - tylko siła naziemna-statek
    # (Eidolon Maximum: Direct Hit działa też na niego, F_naaz_rokha eidolon-maximum 2.3).
    # PAX Direct Hit says "ship or ground force", so any ground force that used SUSTAIN
    # DAMAGE is recorded too (R67 §67.8 point 7, R53 53.5.c).
    if used > 0 and not shield and (
        combat.kind == "space"
        or floating_structures.ground_moves_as_ship(state, player_id, base_type)
        or ground_hits
    ):
        where = zone
        combat.sustained_ships = [
            *combat.sustained_ships,
            *sustain_records(
                {"player": player_id, "base_type": base_type,
                 **({"zone": where} if where != "space" else {})},
                used, states,
            ),
        ]
    if used > 0:
        triggers.fire(
            state, GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "base_type": base_type, "count": used,
                 "position": combat.position, "zone": zone},
        )


# PAX Direct Hit (R67 §67.8 point 7): the replacement text names a "ship or ground force".
# The ground force's OWN use of SUSTAIN DAMAGE must then leave a trace for the card.


def _pax_direct_hit_ground_forces(registry: StaticDataRegistry) -> bool:
    """Is a Direct Hit whose text also covers ground forces the version in play?"""
    black_spectrum = variants.BLACK_SPECTRUM
    return (
        variants.entry_active(registry, "action_cards:dh1", black_spectrum)
        or variants.entry_active(registry, "action_cards:dh2", black_spectrum)
        or variants.entry_active(registry, "action_cards:dh3", black_spectrum)
        or variants.entry_active(registry, "action_cards:dh4", black_spectrum)
    )


def sustain_records(
    record: dict[str, Any], used: int, states: unit_states.States | None
) -> list[dict[str, Any]]:
    """Records of ``used`` SUSTAIN DAMAGE uses: galvanized ships separately (``galvanized``)."""
    tokens = min(used, states.all_galvanized) if states is not None else 0
    return [
        *([{**record, "count": used - tokens}] if used > tokens else []),
        *([{**record, "count": tokens, "galvanized": True}] if tokens else []),
    ]


def _merged(old: dict[str, int], new: dict[str, int]) -> dict[str, int]:
    """Sums two ``{base_type: count}`` logs (step-by-step Sustain Damage + final assignment)."""
    return {bt: old.get(bt, 0) + new.get(bt, 0) for bt in {*old, *new}}


def sustain_one(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    player_id: str,
    base_type: str,
    *,
    galvanized: bool | None = None,
) -> GameState:
    """Step-by-step hit assignment: ONE ship uses SUSTAIN DAMAGE now; the other hits wait.

    ``galvanized`` = the owner chose a galvanized / not galvanized ship of that type.

    C_action_cards/direct-hit/3: "When a player uses the Sustain Damage ability of one of their
    ships, they do not have to decide if another of their ships in the same combat will use its
    Sustain Damage ability until after their opponent has used or declined to use a Direct Hit."
    The assign window stays with this player: the reaction pause offers Direct Hit, then they
    sustain with another ship (again this function) or assign the rest (``assign_combat_hits``,
    which also confirms when nothing is left to cover).

    User decision (RULES.md 53.10): with an effect that directs hits to particular units
    (``hit_targets``) the hits are assigned in one go - no step-by-step Sustain Damage.

    Raises:
        ValueError: Not this player's assignment, no hits left, the ship cannot sustain, or the
            hits are directed by an effect.
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    timing.require_no_limit_window(state)  # nadwyżka floty najpierw (RULES.md 42.1)
    _require_ships_picked(state)
    _require_no_paused_destruction(state)
    combat = _combat(state)
    window = state.pending_window
    if (
        combat.step is not CombatStep.ASSIGN
        or window is None
        or window.window_type is not WindowType.COMBAT_ASSIGN_HITS
    ):
        raise ValueError("There are no combat hits to assign right now.")
    if window.current_responder != player_id:
        raise ValueError(
            f"It is now {window.current_responder}'s turn to assign hits, not {player_id}."
        )
    new_state = state.clone()
    combat = _combat(new_state)
    roller = combat.defender if player_id == combat.attacker else combat.attacker
    _afb_infantry(new_state, registry, [roller])  # the roll is final once assignment starts
    if _afb_raid(new_state, grid, registry, [roller]):
        return new_state  # Raid Formation choice first; the sustain retries after the answer
    if _raid_choice_pending(new_state, roller):
        raise ValueError(
            "Raid Formation: the Argent player must choose the ships to damage "
            "before hits are assigned."
        )
    if combat.hit_targets.get(player_id):
        raise ValueError("These hits must go to particular units - assign them all at once.")
    units = {u.base_type: u for u in assign_units(new_state, grid, registry, player_id)}
    required = required_hits(new_state, grid, registry, player_id)
    if required <= 0:
        raise ValueError("There are no hits left to cover - confirm the assignment.")
    cancels = sustain_cancels(new_state, player_id)
    cancelled = min(cancels, required)
    if (
        unit_immunity.immune_to_action_card(new_state, player_id, base_type)
        and combat.pending_hits.get(player_id, 0)
        - combat.card_hits.get(player_id, 0) < cancelled
    ):
        raise ValueError(
            "An action card's hits cannot be cancelled by a unit immune to action cards."
        )
    plan = plan_losses(units, {base_type: 1}, {}, {}, cancelled, cancels)

    zone = _zone(combat.kind, combat.planet)
    if player_id not in combat.stepwise_assign:
        triggers.fire(
            new_state, GameEvent.HITS_ASSIGNED, Moment.BEFORE, subject=player_id,
            ctx={"player": player_id, "kind": combat.kind, "hits": required},
        )
        combat.stepwise_assign = [*combat.stepwise_assign, player_id]
    choice = {} if galvanized is None else {base_type: int(galvanized)}
    states = apply_losses(
        new_state, combat.position, zone, player_id, units, plan,
        LossParts({base_type: 1}, {}, {}, GalvanizedLosses(sustain=choice)),
    )
    _note_sustains(new_state, registry, combat, player_id, units, zone, {base_type: 1}, states)
    entry = combat.log[-1] if combat.log else None
    if entry is not None:
        entry["sustained"][player_id] = _merged(
            entry["sustained"].get(player_id, {}), {base_type: 1}
        )
    combat.pending_hits[player_id] = max(0, combat.pending_hits.get(player_id, 0) - cancelled)
    combat.card_hits[player_id] = min(
        combat.card_hits.get(player_id, 0), combat.pending_hits[player_id]
    )
    return new_state


def _hold_for_sustain(
    state: GameState, registry: StaticDataRegistry, used: dict[str, int]
) -> bool:
    """Ostatnia strona użyła Sustain Damage: walka czeka w kroku ASSIGN, jeśli ktoś może jeszcze
    odpowiedzieć (Direct Hit, Reflective Shielding - F_mentak ambush/4.1, C_action_cards).

    Bez tego okno „po Sustain Damage” ostatniej strony zamykało się w tym samym kroku (od razu
    AFB / runda / koniec walki). Pauzę otwiera ``reaction_pause.sync``; dalej prowadzi
    ``release_sustain_hold``. MUTUJE ``state`` (klon wołającego).
    """
    from src.core import reaction_pause  # lokalnie: reaction_pause -> reaction_cards -> hooki

    combat = _combat(state)
    if not any(n > 0 for n in used.values()) or (
        combat.kind != "space" and not combat.sustained_ships
    ):
        return False
    combat.sustain_hold = True
    if reaction_pause.would_open(state, registry):
        return True
    combat.sustain_hold = False
    return False


def release_sustain_hold(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Walka wstrzymana po Sustain Damage idzie dalej, gdy pauza ochronna minęła (nowy stan).

    Wołane po każdym kroku (``step_settle``). Reflective Shielding w trakcie wstrzymania otwiera
    nowe przypisanie (``add_combat_hits``) - wtedy wstrzymania już nie ma.
    """
    from src.core.state_grid import grid_from_state  # lokalnie: unika cyklu importów

    combat = state.active_combat
    if (
        combat is None
        or not combat.sustain_hold
        or state.reaction_pause is not None
        or state.pending_window is not None
    ):
        return state
    new_state = state.clone()
    _combat(new_state).sustain_hold = False
    return _after_losses(new_state, grid_from_state(new_state, registry), registry)


def _hits_produced(state: GameState, combat: ActiveCombat, against: str, amount: int) -> None:
    """Timing event "each time hits are produced against" ``against`` (Metali Void Shielding,
    RULES.md 54) - fired by the two central points where combat hits reach a player."""
    triggers.fire(
        state, GameEvent.COMBAT_HITS_PRODUCED, Moment.WHEN, subject=against,
        ctx={"player": against, "amount": amount, "kind": combat.kind,
             "position": combat.position},
    )


def add_combat_hits(
    state: GameState, against: str, amount: int, *, by_action_card: bool = False
) -> None:
    """Dodatkowe trafienia przeciw ``against`` w bieżącym kroku przypisywania (MUTUJE ``state``).

    Punkt centralny dla efektów „produces 1 hit” po rzutach (mech Sardakk, RULES.md 62.1): trafienia
    dołączają do bieżącego kroku Roll Dice; gdy ``against`` już przypisał straty, wraca na koniec
    kolejki okna przypisywania. W wstrzymaniu po Sustain Damage (``sustain_hold``, Reflective
    Shielding) otwiera nowe okno przypisania dla ``against``. ``by_action_card`` marks the hits as
    a card's (units immune to action cards cannot take them - PAX Tyrant's Lament).
    """
    combat = _combat(state)
    if amount <= 0 or combat.step is not CombatStep.ASSIGN:
        return
    _note_extra_hits(state, combat, against)
    combat.pending_hits[against] = combat.pending_hits.get(against, 0) + amount
    if by_action_card:
        combat.card_hits[against] = combat.card_hits.get(against, 0) + amount
    _hits_produced(state, combat, against, amount)
    window = state.pending_window
    if window is None and combat.sustain_hold:
        combat.sustain_hold = False
        timing.set_pending_window(state, timing.open_window(
            state, WindowType.COMBAT_ASSIGN_HITS, [against],
            context={"position": combat.position},
        ).pending_window)
        return
    if window is None or window.window_type is not WindowType.COMBAT_ASSIGN_HITS:
        return
    if against not in window.queue[window.cursor:]:
        window.queue = [*window.queue, against]


def _after_losses(state: GameState, grid: HexGrid, registry: StaticDataRegistry) -> GameState:
    """Koniec rundy (W9): zwycięzca/remis albo kolejna runda (bez AFB)."""
    new_state = state.clone()
    combat = _combat(new_state)
    if combat.step is CombatStep.AFB or combat.afb_assign:
        # The AFB step is over: no reroll of its dice can happen any more, so Strike Wing Alpha
        # II's infantry losses follow the final dice (F_argent strike-wing-alpha/2).
        _afb_infantry(new_state, registry)
        # Raid Formation likewise settles from the final dice here when no assignment ever
        # started for a roll (e.g. a Scramble reroll left nothing to assign); a ship choice
        # parks the combat until the roller answers.
        if _afb_raid(new_state, grid, registry):
            combat.resume = _RESUME_AFB_END
            combat.step = CombatStep.TRIGGERS
            return new_state
    if combat.start_assign:
        # Straty z trafień startu walki (Ambush) przypisane - start walki biegnie dalej (AFB/runda),
        # bez zdarzeń końca rundy (to nie runda walki).
        combat.start_assign = False
        combat.pending_hits = {}
        combat.card_hits = {}
        combat.hit_targets = {}
        combat.step = CombatStep.ROLL
        return _after_start(new_state, grid, registry)
    if combat.round_start_assign:
        # Round-start hits assigned (Proxima Targeting VI): the round goes on to Roll Dice, or the
        # combat ends when a side has no units left (no round-end events - no roll was made).
        combat.round_start_assign = False
        combat.round_end_bombardment = []
        combat.pending_hits = {}
        combat.card_hits = {}
        combat.hit_targets = {}
        if any(
            not side_units(new_state, grid, registry, pid)
            for pid in (combat.attacker, combat.defender)
        ):
            return _finish_round(new_state, grid, registry)
        _open_round(new_state, grid)
        return new_state
    if combat.round_end_assign:
        # Straty z trafień po rundzie (Devotion) przypisane - koniec rundy bez ponownych zdarzeń
        # końca rundy; decyzje z nich (np. agent Yin po zniszczeniu) czekają w TRIGGERS.
        combat.round_end_assign = False
        combat.round_end_bombardment = []
        combat.pending_hits = {}
        combat.card_hits = {}
        combat.hit_targets = {}
        if new_state.pending_offers:
            combat.resume = f"round_end:{combat.step.value}"
            combat.step = CombatStep.TRIGGERS
            return new_state
        return _finish_round(new_state, grid, registry)
    # Wpis salwy tej rundy (po odwrocie ostatni jest wpis RETREAT - bez „sustained”).
    last: dict[str, Any] = next(
        (e for e in reversed(combat.log) if e.get("phase") != "RETREAT"), {}
    )
    is_roll_round = combat.step is not CombatStep.AFB and not combat.afb_assign
    if is_roll_round and _retreat_due(new_state, grid, registry):
        # Krok 5 (Retreat) idzie PRZED zdarzeniami „po rundzie walki” (R_space_combat; F_yin,
        # F_norr: po odwrocie Devotion/Exotrireme II nie trafią uciekiniera). Zdarzenia końca
        # rundy odpalą się raz - po odwrocie (``retreat_from_combat`` → ``_after_losses``).
        if new_state.pending_offers:
            # Decyzje ze strat tej rundy (np. Brother Milor) najpierw - odwrót czeka.
            combat.resume = _RESUME_RETREAT
            combat.step = CombatStep.TRIGGERS
            return new_state
        combat.step = CombatStep.RETREAT
        return new_state
    if not is_roll_round:
        # End of the AFB step is NOT the end of the combat round (R_space_combat: AFB is step 1
        # of round 1): while both sides live, no COMBAT_ROUND/END fires here - it expired the
        # start-of-round effects played before AFB (Morale Boost, Fighter Prototype, T-0311)
        # before the round's dice. Waylay's effect is scoped to the AFB step alone, so it ends
        # explicitly instead (``hooks/reactions_combat`` registers ``action_cards:waylay``; the
        # card key is named here like the dh1-dh4 keys below).
        active_effects.remove_by_key(new_state, "action_cards:waylay")
        alive = [
            pid
            for pid in (combat.attacker, combat.defender)
            if side_units(new_state, grid, registry, pid)
        ]
        if len(alive) <= 1:
            # ...but when the AFB step ends the COMBAT, the round really ends here: fire
            # COMBAT_ROUND/END (phase "afb", as before T-0311) so Duration.COMBAT_ROUND effects
            # expire through the central mechanism (``triggers.EXPIRY``) instead of leaking
            # into the next combat (attempt-2 review finding).
            triggers.fire(
                new_state, GameEvent.COMBAT_ROUND, Moment.END,
                ctx={
                    "kind": combat.kind, "round": combat.round, "position": combat.position,
                    "planet": combat.planet or "", "attacker": combat.attacker,
                    "defender": combat.defender, "phase": "afb", "sustained": {},
                },
            )
            if new_state.pending_offers:
                combat.resume = f"round_end:{combat.step.value}"
                combat.step = CombatStep.TRIGGERS
                return new_state
        return _finish_round(new_state, grid, registry)
    triggers.fire(
        new_state, GameEvent.COMBAT_ROUND, Moment.END,
        ctx={
            "kind": combat.kind, "round": combat.round, "position": combat.position,
            "planet": combat.planet or "", "attacker": combat.attacker,
            "defender": combat.defender,
            # „sustained": kto ile razy użył Sustain Damage w TEJ rundzie (Duranium Armor nie
            # naprawia takich jednostek).
            "phase": "combat",
            "sustained": last.get("sustained", {}),
        },
    )
    # Decyzje graczy z hooków końca rundy (np. Duranium Armor): walka czeka w kroku TRIGGERS.
    if new_state.pending_offers:
        combat.resume = f"round_end:{combat.step.value}"
        combat.step = CombatStep.TRIGGERS
        return new_state
    return _finish_round(new_state, grid, registry)


def _retreat_due(state: GameState, grid: HexGrid, registry: StaticDataRegistry) -> bool:
    """Czy po przypisaniu strat rundy następuje krok Retreat (39.5 O3).

    Ogłoszony odwrót odbywa się, gdy obie strony mają jeszcze statki i jest dozwolony cel;
    inaczej walka kończy się (albo trwa) bez odwrotu - jak w ``_finish_round``.
    """
    combat = _combat(state)
    if not combat.retreating or combat.step is CombatStep.RETREAT:
        return False
    sides = (combat.attacker, combat.defender)
    if any(not side_units(state, grid, registry, pid) for pid in sides):
        return False
    return bool(retreat_destinations(
        state, grid, combat.position, combat.retreating[0],
        movable_ships(state, registry, combat.position, combat.retreating[0]),
    ))


def _open_round_end_assign(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Krok ASSIGN dla trafień po rundzie (Devotion, RULES.md 62.10) — MUTUJE ``state`` (klon)."""
    combat = _combat(state)
    combat.pending_hits = dict(combat.round_end_hits)
    combat.round_end_hits = {}
    combat.round_end_assign = True
    for pid in list(combat.pending_hits):
        if pid == NEUTRAL_PLAYER_ID:
            _auto_assign_neutral(state, grid, registry, pid)
    queue = [
        pid
        for pid in (combat.defender, combat.attacker)
        if required_hits(state, grid, registry, pid) > 0
    ]
    if not queue:
        combat.round_end_assign = False
        combat.round_end_bombardment = []
        combat.pending_hits = {}
        combat.card_hits = {}
        combat.hit_targets = {}
        return _finish_round(state, grid, registry)
    combat.step = CombatStep.ASSIGN
    return timing.open_window(
        state, WindowType.COMBAT_ASSIGN_HITS, queue, context={"position": combat.position}
    )


def _finish_round(state: GameState, grid: HexGrid, registry: StaticDataRegistry) -> GameState:
    """Koniec rundy (W9) po hookach: zwycięzca/remis albo kolejna runda."""
    new_state = state
    combat = _combat(new_state)
    alive = [
        pid
        for pid in (combat.attacker, combat.defender)
        if side_units(new_state, grid, registry, pid)
    ]
    if len(alive) <= 1:
        # Także O3: ogłoszony odwrót nie następuje, gdy przeciwnikowi nie zostały statki.
        combat.step = CombatStep.DONE
        combat.afb_assign = False
        combat.winner = alive[0] if alive else None
        combat.outcome = "winner" if alive else "draw"
        combat.pending_hits = {}
        combat.card_hits = {}
        combat.retreating = []
        chronicle.record_battle(new_state, combat)
        end_ctx = {
            "kind": combat.kind, "position": combat.position, "winner": combat.winner or "",
            "planet": combat.planet or "", "attacker": combat.attacker,
            "defender": combat.defender,
        }
        if combat.winner is not None:
            triggers.fire(
                new_state,
                GameEvent.COMBAT_WON,
                Moment.AFTER,
                subject=combat.winner,
                ctx=end_ctx,
            )
        triggers.fire(new_state, GameEvent.COMBAT, Moment.END, ctx=end_ctx)
        objective_events.on_combat_end(new_state, grid, combat, combat.winner)
        # 39.6 C3: limit pojemności sprawdzany po wyłonieniu zwycięzcy walki kosmicznej.
        if combat.kind == "space":
            return capacity.open_capacity_check(new_state, registry, combat.position)
        return new_state
    combat.pending_hits = {}
    combat.card_hits = {}
    if combat.step is CombatStep.AFB or combat.afb_assign:
        # AFB nie zmienia numeru rundy (to 1. runda) — dalej Announce Retreats (39.5).
        return _begin_round(new_state, grid)
    if _stalemate_forced(new_state, grid, registry, combat):
        if new_state.pending_destruction is not None:
            return new_state  # Metali Void Shielding: the round ends after the answer (T-0242)
        return _finish_round(new_state, grid, registry)  # the attacker's units are destroyed
    # O3: krok Retreat — ogłoszony odwrót MUSI się odbyć, o ile wciąż jest dozwolony cel.
    if combat.retreating and combat.step is not CombatStep.RETREAT:
        pid = combat.retreating[0]
        if retreat_destinations(
            new_state, grid, combat.position, pid,
            movable_ships(new_state, registry, combat.position, pid),
        ):
            combat.step = CombatStep.RETREAT
            return new_state
        combat.retreating = []  # brak celu — odwrót nie następuje, walka trwa
    combat.retreating = []
    combat.round += 1
    return _begin_round(new_state, grid)


def _stalemate_forced(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, combat: ActiveCombat
) -> bool:
    """Neither side can ever win the space combat (F_nekro valefar-assimilator 10.2,
    ``battle_stalemate``): the attacker must retreat (Retreat step - the attacker picks the
    destination) or, without a legal destination, destroys all their units in the combat.
    MUTATES; True when the units were destroyed (the round must be re-evaluated)."""
    from src.core import battle_stalemate  # local: battle_stalemate imports battle_units

    if combat.kind != "space" or combat.retreating:
        return False
    sides = {pid: side_units(state, grid, registry, pid) for pid in (combat.attacker,
                                                                       combat.defender)}
    if not battle_stalemate.is_stalemate(state, sides):
        return False
    attacker = combat.attacker
    combat.effects.append({"kind": "stalemate", "player": attacker})
    if retreat_destinations(
        state, grid, combat.position, attacker,
        movable_ships(state, registry, combat.position, attacker),
    ):
        combat.retreating = [attacker]
        return False
    ships: dict[str, int] = {}
    for unit in sides[attacker]:
        zones = unit.zones or ((unit.zone or "space", unit.count),)
        for zone, count in zones:
            if zone == "space" and is_space_unit(unit.base_type):
                ships[unit.base_type] = ships.get(unit.base_type, 0) + count
                continue
            remove_units_in_zone(state, combat.position, zone, attacker, unit.base_type, count)
    if ships:
        # Metali Void Shielding may keep one non-fighter ship (T-0242); the round is finished by
        # the continuation.
        destruction.destroy(
            state, combat.position, "space", attacker, ships, ships=True,
            resume={
                "tag": _STALEMATE_TAG, "player": attacker, "position": combat.position,
            },
        )
    return True


_STALEMATE_TAG = "combat:stalemate"


@destruction.register_continuation(_STALEMATE_TAG)
def _stalemate_continuation(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Ends the round after a cancelled stalemate loss (T-0242)."""
    if state.active_combat is None:
        return state
    return _finish_round(state, grid, registry)


def _begin_round(state: GameState, grid: HexGrid) -> GameState:
    """Początek rundy po AFB: Announce Retreats (walka kosmiczna) albo od razu rzuty (39.5 O2).

    Kolejka okna ``COMBAT_RETREAT`` = obrońca, potem atakujący — tylko gracze z dozwolonym
    celem odwrotu. Pusta kolejka (albo walka naziemna, O1) = krok pomijany.
    """
    new_state = state.clone()
    begin_round_in_place(new_state, grid)
    return new_state


def end_combat_as_draw(state: GameState) -> None:
    """Kończy trwającą walkę REMISEM (Skilled Retreat) - MUTUJE stan (klon wołającego).

    Jak koniec walki w ``_finish_round``, ale bez zwycięzcy (nie ma zdarzenia „wygrał walkę").
    Sprawdzenie pojemności (39.6 C3) robi wołający, jeśli statki zmieniły system.
    """
    combat = _combat(state)
    combat.step = CombatStep.DONE
    combat.winner = None
    combat.outcome = "draw"
    combat.pending_hits = {}
    combat.card_hits = {}
    combat.retreating = []
    combat.afb_assign = False
    # A combat can end in the "start of a combat round" moment (Skilled Retreat is played there).
    # Abilities of that moment that still wait for an answer can never resolve - their round never
    # begins - so their offers lapse instead of blocking the game with a choice nobody can make
    # (fuzz mixed seed 12: Gravleash Maneuvers with no ship left to choose).
    triggers.drop_offers(state, GameEvent.COMBAT_ROUND, Moment.START)
    # No COMBAT_ROUND/END fires on this path (the round never ends normally), so the combat's
    # Duration.COMBAT_ROUND effects expire here through the central ``expire`` - the same
    # mechanism ``triggers.EXPIRY`` uses - instead of leaking into the next combat (T-0311
    # attempt 2; the combat-round END hooks do not run, as before).
    active_effects.expire(state, Duration.COMBAT_ROUND)
    chronicle.record_battle(state, combat)
    triggers.fire(
        state, GameEvent.COMBAT, Moment.END,
        ctx={
            "kind": combat.kind, "position": combat.position, "winner": "",
            "planet": combat.planet or "", "attacker": combat.attacker,
            "defender": combat.defender,
        },
    )
    objective_events.on_combat_end(state, None, combat, None)


def begin_round_in_place(state: GameState, grid: HexGrid) -> None:
    """Jak ``_begin_round``, ale MUTUJE przekazany stan (klon wołającego) - dla efektów kart."""
    combat = _combat(state)
    combat.retreating = []
    combat.afb_assign = False
    combat.card_hits = {}
    triggers.fire(
        state, GameEvent.COMBAT_ROUND, Moment.START,
        ctx={
            "kind": combat.kind, "round": combat.round, "position": combat.position,
            "planet": combat.planet or "", "attacker": combat.attacker,
            "defender": combat.defender,
        },
    )
    # Decyzje z hooków początku rundy (np. agent Letnev, Munitions Reserves): walka czeka w kroku
    # TRIGGERS, potem ``resume_after_triggers`` otwiera rundę (RULES.md 56, 62.2).
    if state.pending_offers:
        combat.resume = "round_start"
        combat.step = CombatStep.TRIGGERS
        return
    _open_round(state, grid)


def _open_round(state: GameState, grid: HexGrid) -> None:
    """Announce Retreats (walka kosmiczna, gdy ktoś ma dokąd) albo od razu rzuty (MUTUJE).

    Hits produced at the start of the round (``add_round_start_hits``) are assigned first."""
    combat = _combat(state)
    if any(n > 0 for n in combat.start_hits.values()) and _open_round_start_assign(state, grid):
        return
    queue = (
        [
            pid
            for pid in (combat.defender, combat.attacker)
            if pid != NEUTRAL_PLAYER_ID
            and retreat_destinations(
                state, grid, combat.position, pid,
                movable_ships(
                    state, rules_hooks.bound_registry(), combat.position, pid
                ),
            )
        ]
        if combat.kind == "space"
        else []
    )
    if not queue:
        combat.step = CombatStep.ROLL
        return
    combat.step = CombatStep.ANNOUNCE
    combat.effects.append({"kind": ANNOUNCE_OPENED, "round": combat.round})
    opened = timing.open_window(
        state,
        WindowType.COMBAT_RETREAT,
        queue,
        context={"position": combat.position, "round": combat.round},
    )
    timing.set_pending_window(state, opened.pending_window)
def _open_round_start_assign(state: GameState, grid: HexGrid) -> bool:
    """ASSIGN step for round-start hits (MUTATES); False = nobody has to assign anything."""
    registry = rules_hooks.bound_registry()
    combat = _combat(state)
    combat.pending_hits = dict(combat.start_hits)
    combat.start_hits = {}
    if registry is None:
        combat.pending_hits = {}
        combat.card_hits = {}
        return False
    combat.round_start_assign = True
    for pid in list(combat.pending_hits):
        if pid == NEUTRAL_PLAYER_ID:
            _auto_assign_neutral(state, grid, registry, pid)
    queue = [
        pid
        for pid in (combat.defender, combat.attacker)
        if required_hits(state, grid, registry, pid) > 0
    ]
    if not queue:
        combat.round_start_assign = False
        combat.round_end_bombardment = []
        combat.pending_hits = {}
        combat.card_hits = {}
        return False
    combat.step = CombatStep.ASSIGN
    timing.set_pending_window(state, timing.open_window(
        state, WindowType.COMBAT_ASSIGN_HITS, queue, context={"position": combat.position}
    ).pending_window)
    return True


def announce_retreat(
    state: GameState,
    grid: HexGrid,
    player_id: str,
    *,
    announce: bool,
    registry: StaticDataRegistry | None = None,
) -> GameState:
    """Gracz ogłasza odwrót (``announce=True``) albo walczy dalej (39.5 O2).

    Ogłoszenie obrońcy zamyka okno — atakujący nie może już ogłosić odwrotu w tej rundzie.

    Raises:
        ValueError: Nie ten krok/okno, nie kolej gracza, brak dozwolonego celu odwrotu.
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    combat = _combat(state)
    window = state.pending_window
    if (
        combat.step is not CombatStep.ANNOUNCE
        or window is None
        or window.window_type is not WindowType.COMBAT_RETREAT
    ):
        raise ValueError("Retreats are not being announced right now.")
    if window.current_responder != player_id:
        raise ValueError(
            f"It is now {window.current_responder}'s turn to announce a retreat, not {player_id}."
        )
    new_state = state.clone()
    combat = _combat(new_state)
    if announce:
        if not retreat_destinations(
            new_state, grid, combat.position, player_id,
            movable_ships(
                new_state, registry or rules_hooks.bound_registry(),
                combat.position, player_id,
            ),
        ):
            raise ValueError("There is no eligible system to retreat to.")
        combat.retreating = [*combat.retreating, player_id]
        reaction_prefs.note_change(new_state, player_id, "announced a retreat")  # RULES.md 54.13
        triggers.fire(
            new_state, GameEvent.RETREAT_DECLARED, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "position": combat.position},
        )
    new_state = timing.respond_current(new_state, player_id)
    defender_retreats = announce and player_id == _combat(new_state).defender
    if defender_retreats or timing.is_window_complete(new_state):
        new_state = timing.close_window(new_state)
        _combat(new_state).step = CombatStep.ROLL
        if any(o.event == GameEvent.RETREAT_DECLARED.value for o in new_state.pending_offers):
            # "When you declare a retreat" decisions (Watchful Ojz, RULES.md 62.29) come first.
            _combat(new_state).resume = _RESUME_ROLL
            _combat(new_state).step = CombatStep.TRIGGERS
    return new_state


def retreat_from_combat(
    state: GameState,
    grid: HexGrid,
    registry: StaticDataRegistry,
    player_id: str,
    destination: str,
    *,
    cargo: list[CargoPickup] | None = None,
    token_pool: str | None = None,
    ion_storm_token: bool | None = None,
) -> GameState:
    """Krok Retreat: gracz, który ogłosił odwrót, wycofuje się do ``destination`` (39.5 O3–O7).

    Po odwrocie: gdy obaj nadal mają statki w systemie — kolejna runda od Announce Retreats;
    inaczej walka się kończy (zwycięzca = gracz ze statkami).

    Raises:
        ValueError: Nie krok Retreat, gracz nie ogłaszał odwrotu, zły cel/ładunek/pula.
    """
    timing.require_no_limit_window(state)  # nadwyżka puli floty najpierw (RULES.md 42.1)
    combat = _combat(state)
    if combat.step is not CombatStep.RETREAT or player_id not in combat.retreating:
        raise ValueError("You have no retreat to carry out right now.")
    new_state, result = perform_retreat(
        state,
        grid,
        registry,
        combat.position,
        player_id,
        destination,
        cargo=cargo,
        token_pool=token_pool,
        ion_storm_token=ion_storm_token,
    )
    combat = _combat(new_state)
    combat.retreating = []
    combat.retreated = {**combat.retreated, player_id: destination}
    combat.log.append(
        {
            "round": combat.round,
            "phase": "RETREAT",
            "rolls": {},
            "hits": {},
            "losses": {player_id: dict(result.removed)} if result.removed else {},
            "sustained": {},
            "retreat": {
                "player": player_id,
                "destination": destination,
                "units": dict(result.moved),
                "tokenPlaced": result.token_placed,
            },
        }
    )
    return _after_losses(new_state, grid, registry)


def close_combat(state: GameState) -> GameState:
    """Zamyka ZAKOŃCZONĄ walkę (okno pola bitwy znika).

    Raises:
        ValueError: Gdy walka jeszcze trwa.
    """
    timing.require_no_reaction_pause(state)  # pauza ochronna (RULES.md 54.10)
    combat = _combat(state)
    if combat.step is not CombatStep.DONE:
        raise ValueError("The combat is not finished yet.")
    if state.pending_offers:
        # Oferty „after the combat” (Salvage Operations) żyją danymi walki - zamknięcie by je
        # uśmierciło bez wiedzy gracza (RULES.md 54.9).
        raise ValueError(
            "Players still have decisions from this combat - "
            "resolve them before closing the battle."
        )
    new_state = state.clone()
    new_state.active_combat = None
    if combat.source:
        new_state.active_system = None  # component combat outside a tactical action (62.23)
    # Wynik walki naziemnej zapamiętujemy w inwazji — Establish Control potrzebuje wiedzieć,
    # czy był remis (obrońca zachowuje kontrolę — RULES.md 40.1 I8). ``losses`` = what each side
    # lost (per base type, from ``combat.log``), so ``invasion.destroyed_structures`` can count a
    # ground force that is also a structure (PAX Letani Behemoth) destroyed in this combat.
    if combat.kind == "ground" and combat.planet and new_state.invasion is not None:
        losses: dict[str, dict[str, int]] = {}
        for entry in combat.log:
            for player_id, by_type in (entry.get("losses") or {}).items():
                bucket = losses.setdefault(player_id, {})
                for base_type, count in by_type.items():
                    bucket[base_type] = bucket.get(base_type, 0) + int(count)
        new_state.invasion.combat_results[combat.planet] = {
            "attacker": combat.attacker,
            "defender": combat.defender,
            "winner": combat.winner,
            "outcome": combat.outcome,
            "rounds": combat.round,
            "losses": {pid: dict(by_type) for pid, by_type in losses.items() if by_type},
        }
    return new_state


def space_combat_required(state: GameState) -> bool:
    """Czy w aktywnym systemie statki ma co najmniej dwóch graczy (walka obowiązkowa — W2)."""
    active = state.active_system
    system = state.systems.get(active) if active is not None else None
    if system is None:
        return False
    owners = [
        pid
        for pid, by_type in system.space_units.items()
        if any(c > 0 and is_space_unit(bt) for bt, c in by_type.items())
    ]
    # Eidolon Maximum na planecie uczestniczy w walce kosmicznej (F_naaz_rokha 2.1).
    owners += [
        pid for pid in state.players
        if pid not in owners and ship_roles.has_planet_ships(state, pid, str(active))
    ]
    return len(owners) >= 2


