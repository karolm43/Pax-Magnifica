"""The Yin Brotherhood — komplet komponentów frakcji (RULES.md 62.10).

Teksty w docstringach to cytaty z assetów (``catalog.faction_bundle("yin")``, ``units``,
``breakthroughs/te_breakthroughs.json``) — wersje Ω z Codexów. Rulingi:
``docs/rules_tirules/F_yin.md``. Punkty silnika dodane dla Yin: wymagany cel trafień i trafienia
po rundzie (``battle.add_start_hits`` z ``only``, ``battle.add_round_end_hits``), natychmiastowa
przegrana strony bez jednostek przed rzutem, inwazja komponentu poza akcją taktyczną
(``invasion.start_component_invasion``), symbole prerekwizytów z kart i zwrot piechoty przy
badaniu (``technology.virtual_prerequisites``, ``technology.infantry_skip``), commanderzy
z efektów trwałych (``rules_hooks``) i emisja ``OBJECTIVE_SCORED`` przy celu publicznym.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    battle,
    board_graph,
    card_amounts,
    cooperative,
    custodians,
    destruction,
    economy,
    exhaust,
    faction_components,
    floating_structures,
    invasion,
    leaders,
    payment,
    planet_stats,
    promissory_play,
    rules_hooks,
    ship_roles,
    spend_scope,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.damage import damaged_count
from src.core.dice import next_rng
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import ActiveCombat, CombatStep, GameState, Phase, TacticalStep
from src.core.hooks.card_helpers import controlled, place_from_reinforcements, system_of_planet
from src.core.production import reinforcements_left
from src.core.reaction_cards import OpenWindow
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_ACTION_CARDS_FORBIDDEN,
    POINT_PAYMENT_COMMODITIES_AS_TG,
    POINT_TECHNOLOGY_INFANTRY_SKIP,
    POINT_TECHNOLOGY_VIRTUAL_PREREQUISITES,
    SOURCE_BREAKTHROUGH,
    SOURCE_EFFECT,
    SOURCE_FACTION,
    SOURCE_LEADER,
    SOURCE_TECHNOLOGY,
    SOURCE_UNIT,
    HookKind,
    HookSource,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.system_planets import board_planets
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

FACTION = "yin"
AGENT = "yinagent"
COMMANDER = "yincommander"
HERO = "yinhero"
FLAGSHIP = "yin_flagship"
MECH = "yin_mech"
GREYFIRE = "greyfire"
SPINNER = "yso"
IMPULSE = "ic"
BREAKTHROUGH = "yinbt"

INDOCTRINATION = "indoctrination"
DEVOTION = "devotion"
ALLIANCES = f"breakthroughs:{BREAKTHROUGH}:alliances"  # efekt trwały: zdobyte frakcje i commanderzy
_INDOCTRINATION_COST = 2  # „spend 2 influence”
_MECH_EXTRA = 1  # Moyin's Ashes: „spend 1 additional influence”
_SACRIFICE = ("cruiser", "destroyer")  # Devotion / Impulse Core: „cruisers or destroyers”
_DAMAGED_SUFFIX = ":damaged"  # wartość opcji celu Devotion: uszkodzony egzemplarz
_SPINNER_MAX = 2  # „up to 2 infantry”
_MILOR_UNITS = 2  # „place 2 fighters … or 2 infantry”
_DUAL = "dual"  # zniszczona jednostka jest i statkiem, i siłą naziemną (F_yin milor Ω 8)
MILOR_DUAL = f"leaders:{AGENT}:dual"  # efekt właściciela takiej jednostki: wybór typu
MILOR_DUAL_ABILITY = "milor_dual"
_HERO_INFANTRY = 3  # „Commit up to 3 infantry”
_GREEN = "BIOTIC"  # „satisfies a green technology prerequisite”
_NONE = "none"
_SPACE = "space"
_GROUND_FORCES = ("infantry", "mech")


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data registry is not bound.")
    return registry  # type: ignore[no-any-return]


def _planet_name(registry: Any, planet: str) -> str:
    info = registry.planets.get(planet)
    return info.name if info is not None and info.name else planet


def _yin_players(state: GameState) -> list[str]:
    return [pid for pid, p in state.players.items() if p.faction == FACTION]


def _opponent(combat: ActiveCombat, player_id: str) -> str:
    return combat.defender if player_id == combat.attacker else combat.attacker


def _my_combat(state: GameState, player_id: str, kind: str) -> ActiveCombat | None:
    combat = state.active_combat
    if combat is None or combat.kind != kind or player_id not in (combat.attacker, combat.defender):
        return None
    return combat


def _left(state: GameState, player_id: str, base_type: str) -> int:
    """Ile sztuk w rezerwie (``None`` z danych = bez limitu → liczymy jak dużo)."""
    left = reinforcements_left(state, player_id, base_type)
    return 99 if left is None else left


def _ground_units(state: GameState, combat: ActiveCombat, player_id: str) -> dict[str, int]:
    system = state.systems.get(combat.position)
    units = system.planet_units.get(combat.planet or "", {}).get(player_id, {}) if system else {}
    return {bt: n for bt, n in units.items() if n > 0 and bt in _GROUND_FORCES}


def _replace_unit(
    state: GameState, combat: ActiveCombat, victim: str, player_id: str, removed: str,
    base_type: str,
) -> None:
    """Replaces 1 ground force of ``victim`` (``removed``) in the ground combat with the player's
    ``base_type`` from reinforcements (MUTATES)."""
    system = state.systems[combat.position]
    planet = combat.planet or ""
    unit_ops.remove_units(state, system, planet, victim, removed, 1, UnitCause.REMOVED)
    place_from_reinforcements(state, system, planet, player_id, base_type, 1)


def _replace_infantry(
    state: GameState, combat: ActiveCombat, victim: str, player_id: str, base_type: str
) -> None:
    """Zastępuje 1 piechotę ``victim`` w walce naziemnej jednostką gracza z rezerwy (MUTUJE)."""
    _replace_unit(state, combat, victim, player_id, "infantry", base_type)


# ------------------------------------------------------------------------------ Indoctrination


MECH_FOR_MECH = "mech_for_mech"  # PAX Moyin's Ashes: replace 1 opposing mech with 1 mech


def _mech_version(registry: StaticDataRegistry) -> str | None:
    """Which Moyin's Ashes is in play: ``"official"``, ``"pax"`` (Black Spectrum) or ``None``."""
    if variants.official_active(registry, f"units:{MECH}"):
        return "official"
    if variants.entry_active(registry, f"units:{MECH}", variants.BLACK_SPECTRUM):
        return "pax"
    return None


def _moyin_on(state: GameState, player_id: str, combat: ActiveCombat) -> bool:
    """Does the player have a Moyin's Ashes ON the combat's planet (PAX "on this planet")?"""
    system = state.systems.get(combat.position)
    units = system.planet_units.get(combat.planet or "", {}).get(player_id, {}) if system else {}
    return units.get("mech", 0) > 0


def indoctrination_cost(
    state: GameState, registry: StaticDataRegistry, player_id: str,
    combat: ActiveCombat | None, unit: str,
) -> int:
    """Influence one Indoctrination costs for the replacement ``unit`` (``infantry`` / ``mech`` /
    ``mech_for_mech``).

    Official card: +1 for a mech instead of infantry. PAX Moyin's Ashes: 1 less when the Yin has a
    Moyin's Ashes on the planet of the combat ("on this planet"), +1 for a mech replacing
    infantry, +2 for a mech replacing a mech - the numbers come from the card text.
    """
    cost = _INDOCTRINATION_COST
    if _mech_version(registry) == "pax":
        key = f"units:{MECH}"
        if combat is not None and _moyin_on(state, player_id, combat):
            cost -= card_amounts.card_amount(registry, key, "discount")
        if unit == "mech":
            cost += card_amounts.card_amount(registry, key, "infantry")
        elif unit == MECH_FOR_MECH:
            cost += card_amounts.card_amount(registry, key, "mech")
        return max(0, cost)
    return cost + (_MECH_EXTRA if unit == "mech" else 0)


def _indoctrination_types(
    state: GameState, player_id: str, combat: ActiveCombat | None = None
) -> list[str]:
    """What the Yin can replace with: infantry, a Moyin's Ashes (DEPLOY) and, under PAX, a mech
    for an opposing mech - each only with a target, a unit in reinforcements and the influence.
    Without ``combat`` (a bare reserve/funds question) every target is assumed present."""
    registry = _registry()
    funds = sum(
        payment.ready_planet_values(state, registry, player_id, "influence").values()
    ) + economy.spendable_trade_goods(state, player_id)
    theirs = (
        _ground_units(state, combat, _opponent(combat, player_id))
        if combat is not None else {"infantry": 1, "mech": 1}
    )
    version = _mech_version(registry)
    found: list[str] = []
    for unit, target, own in (
        ("infantry", "infantry", "infantry"),
        ("mech", "infantry", "mech"),
        (MECH_FOR_MECH, "mech", "mech"),
    ):
        if unit != "infantry" and version is None:
            continue
        if unit == MECH_FOR_MECH and version != "pax":
            continue
        if theirs.get(target, 0) <= 0 or _left(state, player_id, own) <= 0:
            continue
        if funds >= indoctrination_cost(state, registry, player_id, combat, unit):
            found.append(unit)
    return found


def _indoctrination_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    combat = _my_combat(state, player_id, "ground")
    if ctx.get("kind") != "ground" or combat is None:
        return False
    # F_yin: only mechs (or Naalu fighters) of the opponent = nothing to replace, unless the PAX
    # Moyin's Ashes may replace a mech (``MECH_FOR_MECH``).
    return bool(_indoctrination_types(state, player_id, combat))


def indoctrination_inputs(
    state: GameState, registry: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Replacement unit (infantry / mech for infantry / PAX mech for mech) and the influence."""
    player = state.players[player_id]
    combat = _my_combat(state, player_id, "ground")
    if combat is None:
        return []
    types = _indoctrination_types(state, player_id, combat)
    costs = {bt: indoctrination_cost(state, registry, player_id, combat, bt) for bt in types}
    labels = {
        "infantry": "Infantry replaces infantry",
        "mech": "Moyin's Ashes - DEPLOY: mech replaces infantry",
        MECH_FOR_MECH: "Moyin's Ashes - DEPLOY: mech replaces mech",
    }
    units = [
        oi.option(
            bt, f"{labels[bt]} ({costs[bt]} influence)",
            meta=oi.unit_meta("infantry" if bt == "infantry" else "mech", player_id,
                              player.faction, player.color, 1),
        )
        for bt in types
    ]
    ready = payment.ready_planet_values(state, registry, player_id, "influence")
    planets = [(p, _planet_name(registry, p), v) for p, v in sorted(ready.items())]
    spendable = economy.spendable_trade_goods(state, player_id)
    cheapest, dearest = min(costs.values(), default=0), max(costs.values(), default=0)
    return [
        oi.choice("unit", "Replace 1 of your opponent's units with", units),
        oi.payment_planets(
            planets, "influence", cheapest,
            hint="Pay the influence shown on the chosen option "
                 f"({', '.join(f'{costs[bt]} for {bt}' for bt in types)}).",
        ),
        oi.number("trade_goods", "Trade goods to spend", 0, min(spendable, dearest)),
    ]


@on_event(
    GameEvent.COMBAT, Moment.START, HookSource(SOURCE_FACTION, FACTION),
    optional=True, condition=_indoctrination_ready, inputs=indoctrination_inputs,
    covers=f"abilities:{INDOCTRINATION}", label="Indoctrination",
)
def indoctrination(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Indoctrination: At the start of a ground combat: You may spend 2 influence to replace 1 of
    your opponent's participating infantry with 1 infantry from your reinforcements.

    Raz na walkę (jedna oferta na start walki - F_yin). Ostatnia siła przeciwnika usunięta =
    przegrana od razu (``battle._after_start``). Moyin's Ashes: opcja ``unit=mech`` za +1 wpływu.
    """
    combat = _my_combat(state, player_id, "ground")
    if combat is None:
        raise ValueError("Indoctrination is used at the start of a ground combat you fight in.")
    params = ctx.get("params", {})
    unit = str(params.get("unit") or "infantry")
    if unit not in _indoctrination_types(state, player_id, combat):
        raise ValueError("You cannot replace your opponent's unit with that unit.")
    victim = _opponent(combat, player_id)
    registry = _registry()
    cost = indoctrination_cost(state, registry, player_id, combat, unit)
    planets = [str(p) for p in params.get("planets") or []]
    trade_goods = int(params.get("trade_goods") or 0)
    paid = payment.validate_payment(state, registry, player_id, "influence", planets, trade_goods)
    if paid < cost:
        raise ValueError(f"Spend at least {cost} influence (you chose {paid}).")
    payment.apply_payment(state, player_id, planets, trade_goods)
    placed = "infantry" if unit == "infantry" else "mech"
    removed = "mech" if unit == MECH_FOR_MECH else "infantry"
    _replace_unit(state, combat, victim, player_id, removed, placed)
    ability_notes.note(
        state, player_id, f"abilities:{INDOCTRINATION}",
        f"replaced 1 {removed} with a mech" if placed == "mech" else "replaced 1 infantry",
        position=combat.position, planet=combat.planet, units={placed: 1}, victim=victim,
    )
    faction_components.ability_used(state, player_id, INDOCTRINATION, victim)


# Moyin's Ashes (DEPLOY) to jawna opcja ``unit=mech`` w formularzu Indoctrination (wyżej).
rules_hooks.declare_player_option(f"units:{MECH}")


# ------------------------------------------------------------------------------------ Devotion


def _sacrifice_types(state: GameState, player_id: str, combat: ActiveCombat | None) -> list[str]:
    system = state.systems.get(combat.position) if combat is not None else None
    own = system.space_units.get(player_id, {}) if system is not None else {}
    return [bt for bt in _SACRIFICE if own.get(bt, 0) > 0]


def _enemy_ships(state: GameState, combat: ActiveCombat, player_id: str) -> dict[str, int]:
    system = state.systems.get(combat.position)
    victim = _opponent(combat, player_id)
    units = system.space_units.get(victim, {}) if system is not None else {}
    return {bt: n for bt, n in units.items() if n > 0 and is_space_unit(bt)}


def _enemy_targets(
    state: GameState, combat: ActiveCombat, player_id: str
) -> dict[tuple[str, bool], int]:
    """Statki przeciwnika do wskazania: ``(typ, uszkodzony)`` → liczba sztuk.

    Devotion trafia KONKRETNY statek (F_yin) - uszkodzony i nieuszkodzony to różne cele.
    """
    system = state.systems.get(combat.position)
    victim = _opponent(combat, player_id)
    found: dict[tuple[str, bool], int] = {}
    for bt, n in _enemy_ships(state, combat, player_id).items():
        hurt = damaged_count(system, _SPACE, victim, bt)
        if n - hurt > 0:
            found[(bt, False)] = n - hurt
        if hurt > 0:
            found[(bt, True)] = hurt
    return found


def _target_value(base_type: str, damaged: bool) -> str:
    return f"{base_type}{_DAMAGED_SUFFIX}" if damaged else base_type


def _parse_target(value: str) -> tuple[str, bool]:
    if value.endswith(_DAMAGED_SUFFIX):
        return value[: -len(_DAMAGED_SUFFIX)], True
    return value, False


def _sacrifice_options(state: GameState, registry: Any, player_id: str) -> list[dict[str, Any]]:
    player = state.players[player_id]
    combat = state.active_combat
    return [
        oi.option(bt, unit_name(state, registry, player_id, bt),
                  meta=oi.unit_meta(bt, player_id, player.faction, player.color, 1))
        for bt in _sacrifice_types(state, player_id, combat)
    ]


def _devotion_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    combat = _my_combat(state, player_id, _SPACE)
    return (
        ctx.get("kind") == _SPACE
        and ctx.get("phase") == "combat"
        and combat is not None
        and bool(_sacrifice_types(state, player_id, combat))
        and bool(_enemy_ships(state, combat, player_id))
    )


def devotion_inputs(
    state: GameState, registry: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Własny krążownik/niszczyciel do zniszczenia i KONKRETNY statek przeciwnika (wybiera Yin).

    Opcje celu rozróżniają uszkodzone egzemplarze (``meta.damaged``) - UI dopasowuje klik na
    okręcie w oknie bitwy po typie i stanie uszkodzenia.
    """
    combat = state.active_combat
    if combat is None:
        return []
    victim = _opponent(combat, player_id)
    owner = state.players.get(victim)
    targets = []
    for (bt, hurt), n in sorted(_enemy_targets(state, combat, player_id).items()):
        meta = oi.unit_meta(bt, victim, owner.faction if owner else None,
                            owner.color if owner else None, n)
        meta["damaged"] = hurt
        name = unit_name(state, registry, victim, bt)
        targets.append(
            oi.option(_target_value(bt, hurt), f"{name} (damaged)" if hurt else name, meta=meta)
        )
    return [
        oi.choice("ship", "Your cruiser or destroyer to destroy",
                  _sacrifice_options(state, registry, player_id)),
        oi.choice("target", "Opponent's ship you assign the hit to", targets),
    ]


@on_event(
    GameEvent.COMBAT_ROUND, Moment.END, HookSource(SOURCE_FACTION, FACTION),
    optional=True, condition=_devotion_ready, inputs=devotion_inputs,
    covers=f"abilities:{DEVOTION}", label="Devotion",
)
def devotion(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Devotion: After each space combat round: You may destroy 1 of your cruisers or destroyers in
    the active system to produce 1 hit and assign it to 1 of your opponent's ships in that system.

    F_yin: statek (typ i stan uszkodzenia) wybiera Yin; przeciwnik decyduje tylko, czy TEN statek
    użyje Sustain Damage (inne statki nie anulują trafienia), może zagrać Shields Holding. Po
    odwrocie przeciwnika Devotion nie ma celu (koniec rundy po kroku Retreat - ``battle``).
    """
    combat = _my_combat(state, player_id, _SPACE)
    if combat is None:
        raise ValueError("Devotion is used after a round of a space combat you fight in.")
    params = ctx.get("params", {})
    ship = str(params.get("ship") or "")
    target, hurt = _parse_target(str(params.get("target") or ""))
    if ship not in _sacrifice_types(state, player_id, combat):
        raise ValueError("Choose 1 of your cruisers or destroyers in the active system.")
    if (target, hurt) not in _enemy_targets(state, combat, player_id):
        raise ValueError("Choose 1 of your opponent's ships in the active system.")
    victim = _opponent(combat, player_id)
    # The sacrificed ship is a ship too: Metali Void Shielding may keep it (T-0242).
    if destruction.destroy(
        state, combat.position, _SPACE, player_id, {ship: 1}, ships=True,
        resume={
            "tag": _DEVOTION_TAG, "player": player_id, "position": combat.position,
            "victim": victim, "ship": ship, "target": target, "hurt": hurt,
        },
    ):
        return
    _devotion_tail(state, player_id, combat.position, victim, ship, target, hurt)


_DEVOTION_TAG = "yin:devotion"


def _devotion_tail(
    state: GameState, player_id: str, position: str, victim: str, ship: str, target: str,
    hurt: bool,
) -> None:
    battle.add_round_end_hits(
        state, victim, 1, only=[target], damaged=hurt, chooser=player_id, label="Devotion"
    )
    # Public facts for the battle animation (RULES.md 64.5): the system, the sacrificed own
    # cruiser/destroyer and the rival it hits. The target ship is not named - the hit may be
    # cancelled by SUSTAIN DAMAGE, so claiming a destroyed ship would be false.
    ability_notes.note(
        state, player_id, f"abilities:{DEVOTION}", f"1 hit on {target}",
        position=position, units={ship: 1}, victim=victim,
    )
    faction_components.ability_used(state, player_id, DEVOTION, victim)


@destruction.register_continuation(_DEVOTION_TAG)
def _devotion_continuation(
    state: GameState, _grid: Any, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    _devotion_tail(
        state, str(resume.get("player") or ""), str(resume.get("position") or ""),
        str(resume.get("victim") or ""), str(resume.get("ship") or ""),
        str(resume.get("target") or ""), bool(resume.get("hurt")),
    )
    return state


# ----------------------------------------------------------------------- Impulse Core (tech)


def _impulse_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    combat = _my_combat(state, player_id, _SPACE)
    return ctx.get("kind") == _SPACE and bool(_sacrifice_types(state, player_id, combat))


def impulse_inputs(
    state: GameState, registry: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = _sacrifice_options(state, registry, player_id)
    return [oi.choice("ship", "Your ship to destroy", options)]


@on_event(
    GameEvent.COMBAT, Moment.START, HookSource(SOURCE_TECHNOLOGY, IMPULSE),
    optional=True, condition=_impulse_ready, inputs=impulse_inputs,
    covers=f"technologies:{IMPULSE}", label="Impulse Core",
)
def impulse_core(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Impulse Core: At the start of a space combat, you may destroy 1 of your cruisers or
    destroyers in the active system to produce 1 hit against your opponent's ships; that hit must be
    assigned by your opponent to 1 of their non-fighters ships if able.

    Przypisuje przeciwnik przed AFB (Sustain Damage dozwolone - F_yin, C_technology).
    """
    combat = _my_combat(state, player_id, _SPACE)
    if combat is None:
        raise ValueError("Impulse Core is used at the start of a space combat you fight in.")
    ship = str(ctx.get("params", {}).get("ship") or "")
    if ship not in _sacrifice_types(state, player_id, combat):
        raise ValueError("Choose 1 of your cruisers or destroyers in the active system.")
    victim = _opponent(combat, player_id)
    # The sacrificed ship is a ship too: Metali Void Shielding may keep it (T-0242).
    if destruction.destroy(
        state, combat.position, _SPACE, player_id, {ship: 1}, ships=True,
        resume={
            "tag": _IMPULSE_TAG, "player": player_id, "position": combat.position,
            "victim": victim,
        },
    ):
        return
    _impulse_tail(state, player_id, combat.position, victim)


_IMPULSE_TAG = "yin:impulse_core"


def _impulse_tail(state: GameState, player_id: str, position: str, victim: str) -> None:
    combat = _my_combat(state, player_id, _SPACE)
    if combat is None:
        return
    non_fighters = [bt for bt in _enemy_ships(state, combat, player_id) if bt != "fighter"]
    battle.add_start_hits(state, victim, 1, only=non_fighters or None, label="Impulse Core")


@destruction.register_continuation(_IMPULSE_TAG)
def _impulse_continuation(
    state: GameState, _grid: Any, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    _impulse_tail(
        state, str(resume.get("player") or ""), str(resume.get("position") or ""),
        str(resume.get("victim") or ""),
    )
    return state


# ---------------------------------------------------------------- Impulse Core PAX (T-0114)
# PAX text (1.1, P10): ACTION: exhaust to destroy 1, 2, or 3 of your cruisers or destroyers in 1
# system; for each ship destroyed produce 1 hit against another player's units in 1 adjacent
# system (that player must assign them to non-fighter ships if able); then you may produce 1
# infantry in your home system for each of your ships destroyed.

_PAX_IC = variants.BLACK_SPECTRUM
_IC_HITS = "technologies:ic:pax_hits"
_IC_HITS_ABILITY = "technologies:ic:pax_hits_ability"


def _ic_max_ships(registry: StaticDataRegistry | None) -> int:
    """How many ships the ACTION may destroy, from the PAX card text (3); at least 1 is required."""
    if registry is None:
        return 0
    return card_amounts.technology_amount(registry, IMPULSE, "ships")


def _ic_ships(state: GameState, player_id: str, position: str) -> dict[str, int]:
    system = state.systems.get(position)
    if system is None:
        return {}
    own = system.space_units.get(player_id, {})
    return {bt: own.get(bt, 0) for bt in _SACRIFICE if own.get(bt, 0) > 0}


def _ic_targets(state: GameState, player_id: str) -> list[tuple[str, str, str]]:
    """``(system, adjacent system, victim)`` the ACTION can hit now."""
    found: list[tuple[str, str, str]] = []
    for position in sorted(state.systems):
        if not _ic_ships(state, player_id, position):
            continue
        for target in sorted(board_graph.adjacent_positions(position)):
            system = state.systems.get(target)
            if system is None:
                continue
            for victim, units in sorted(system.space_units.items()):
                if victim == player_id:
                    continue
                if any(n > 0 and is_space_unit(bt) for bt, n in units.items()):
                    found.append((position, target, victim))
    return found


def _ic_home_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[str]:
    """Planets of the player's home system that the player controls."""
    found: list[str] = []
    homes = board_graph.home_positions_by_player(state, registry).get(player_id, [])
    for position in homes:
        system = state.systems.get(position)
        if system is None:
            continue
        found.extend(
            planet for planet, owner in sorted(system.planet_owners.items())
            if owner == player_id
        )
    return found


def impulse_pax_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    targets = _ic_targets(state, player_id)
    options = []
    for position, target, victim in targets:
        other = state.players.get(victim)
        options.append(
            oi.option(
                f"{position}|{target}|{victim}",
                f"{position} to {target} ({other.color if other else victim})",
                meta={"position": position, "target": target},
            )
        )
    if not options:
        return [oi.choice("system", "System with your cruisers or destroyers", [])]
    inputs: list[dict[str, Any]] = [
        oi.choice("system", "Your ship system and the adjacent target", options)
    ]
    # The ACTION must destroy at least 1 ship. Minimal answers (bots) start from every number's
    # minimum, so the sum_group raises the all-zero default to one ship of the first type
    # available in the first offered system; a player may still split 1..N across both fields.
    first_have = _ic_ships(state, player_id, targets[0][0]) if targets else {}
    order = sorted(
        _SACRIFICE, key=lambda bt: (first_have.get(bt, 0) <= 0, _SACRIFICE.index(bt))
    )
    limits = _ic_max_ships(registry)
    inputs.extend(oi.sum_group(
        "impulse_core_ships", 1,
        [
            oi.number(
                f"ships:{base_type}",
                f"Destroy your {unit_name(state, registry, player_id, base_type)}",
                0, limits,
            )
            for base_type in order
        ],
    ))
    planets = _ic_home_planets(state, registry, player_id)
    if planets:
        inputs.append(
            oi.choice(
                "planet", "Planet in your home system for the infantry",
                [
                    oi.option(
                        p,
                        registry.planets[p].name if p in registry.planets else p,
                        meta={"planet": p},
                    )
                    for p in planets
                ],
            )
        )
        inputs.append(oi.number("infantry", "Infantry to produce there", 0, limits))
    return inputs


register_effect_inputs(f"technologies:{IMPULSE}", variant=_PAX_IC)(impulse_pax_inputs)


@register_effect(f"technologies:{IMPULSE}", variant=_PAX_IC)
def impulse_core_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Impulse Core PAX ACTION: destroy 1 to 3 of your cruisers/destroyers in a system, produce
    1 hit per destroyed ship against another player in an adjacent system (they assign it to
    non-fighter ships if able), then produce 1 infantry in your home system per destroyed ship."""
    player = state.players[player_id]
    if IMPULSE not in player.technologies:
        raise ValueError("You do not have Impulse Core.")
    if IMPULSE in player.exhausted_technologies:
        raise ValueError("Impulse Core is exhausted.")
    raw = str(params.get("system") or "")
    position, _, rest = raw.partition("|")
    target, _, victim = rest.partition("|")
    if (position, target, victim) not in _ic_targets(state, player_id):
        raise ValueError("Choose a system with your cruisers or destroyers next to another player.")
    available = _ic_ships(state, player_id, position)
    counts = {
        bt: int(params.get(f"ships:{bt}") or 0)
        for bt in _SACRIFICE
    }
    if any(counts[bt] > available.get(bt, 0) for bt in counts):
        raise ValueError("You cannot destroy more ships than you have there.")
    destroyed = sum(counts.values())
    limit = _ic_max_ships(registry)
    if not 1 <= destroyed <= limit:
        raise ValueError(f"Destroy 1 to {limit} of your cruisers or destroyers.")
    infantry = int(params.get("infantry") or 0)
    planet = str(params.get("planet") or "")
    if infantry > destroyed:
        raise ValueError("Produce at most 1 infantry per destroyed ship.")
    if infantry and planet not in _ic_home_planets(state, registry, player_id):
        raise ValueError("Produce the infantry on a planet you control in your home system.")
    left = reinforcements_left(state, player_id, "infantry")
    if infantry and left is not None and left < infantry:
        raise ValueError("Not enough infantry in your reinforcements.")
    exhaust.exhaust_technology(state, player_id, IMPULSE)
    home_position = ""
    if infantry and planet:
        home_position = system_of_planet(state, planet).position
    step = {
        "tag": _IC_PAX_TAG, "player": player_id, "position": position, "target": target,
        "victim": victim, "counts": counts, "destroyed": destroyed, "infantry": infantry,
        "planet": planet, "home": home_position,
    }
    # The sacrificed ships are ships: Metali Void Shielding may keep one (T-0242).
    if destruction.destroy(
        state, position, _SPACE, player_id, counts, ships=True, resume=step,
    ):
        return
    step[destruction.REMOVED_KEY] = {
        bt: {"count": n} for bt, n in counts.items()  # immediate: every chosen ship left
    }
    _ic_pax_tail(state, step)


_IC_PAX_TAG = "yin:impulse_pax"


def _ic_pax_tail(state: GameState, resume: Mapping[str, Any]) -> None:
    real = sum(
        int(entry.get("count") or 0) if isinstance(entry, Mapping) else int(entry)
        for entry in (resume.get(destruction.REMOVED_KEY) or {}).values()
    )
    infantry = min(int(resume.get("infantry") or 0), real)
    active_effects.add_effect(
        state, _IC_HITS, Duration.TURN, owner=str(resume.get("player") or ""),
        data={
            "position": str(resume.get("target") or ""),
            "victim": str(resume.get("victim") or ""),
            "actor": str(resume.get("player") or ""),
            "hits": real,
            "infantry": infantry,
            "planet": str(resume.get("planet") or ""),
            "home": str(resume.get("home") or ""),
        },
    )
    faction_components.ability_used(
        state, str(resume.get("player") or ""), _IC_HITS_ABILITY,
        str(resume.get("victim") or ""),
    )


@destruction.register_continuation(_IC_PAX_TAG)
def _ic_pax_continuation(
    state: GameState, _grid: Any, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    _ic_pax_tail(state, resume)
    return state


def _ic_hits_effect(state: GameState, victim: str) -> Any:
    """The stored Impulse Core hits waiting for ``victim``'s assignment."""
    return next(
        (
            effect
            for effect in state.active_effects
            if effect.key == _IC_HITS and effect.data.get("victim") == victim
        ),
        None,
    )


def _ic_decider(state: GameState, owner: str, _ctx: Mapping[str, Any]) -> str:
    """The player whose units take the hits (the effect names the owner who made them)."""
    for effect in state.active_effects:
        if effect.key == _IC_HITS and effect.data.get("actor") == owner:
            victim = str(effect.data.get("victim") or owner)
            if victim in state.players:
                return victim
    return owner


def _ic_victim_units(
    state: GameState, registry: StaticDataRegistry, decider: str, position: str
) -> dict[str, Any]:
    return {
        unit.base_type: unit
        for unit in battle.combat_units(
            state, board_graph.bound_grid(), registry, kind=_SPACE, position=position,
            planet=None, player_id=decider,
        )
    }


def _ic_hits_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The victim's loss assignment for the stored Impulse Core hits.

    Every number field carries its ``hits`` bookkeeping (``offer_inputs.hit_number``): the exact
    total the answer must cover and the unit bank it belongs to, so the bot can build one legal
    distribution (T-0227). Non-fighter banks come first for the bot: the effect requires these
    hits on non-fighters while they can take them.
    """
    effect = _ic_hits_effect(state, decider)
    if effect is None or decider not in state.players:
        return []
    units = _ic_victim_units(state, registry, decider, str(effect.data.get("position")))
    hits = min(int(effect.data.get("hits") or 0), sum(u.count for u in units.values()))
    cancels = battle.sustain_cancels(state, decider)
    non_fighter = any(bt != "fighter" for bt in units)
    inputs: list[dict[str, Any]] = []
    for base_type, unit in sorted(units.items()):
        if non_fighter and base_type == "fighter" and hits <= sum(
            u.count for bt, u in units.items() if bt != "fighter"
        ):
            continue  # "must assign these hits to non-fighter ships, if able"
        priority = 0 if base_type == "fighter" else 1
        if unit.sustainable > 0:
            inputs.append(oi.hit_number(
                f"sustain:{base_type}", f"SUSTAIN DAMAGE on {unit.name}", unit.sustainable,
                unit=base_type, part="sustain", count=unit.count, damaged=unit.damaged,
                total=hits, weight=cancels, priority=priority,
            ))
        undamaged = unit.count - unit.damaged
        if undamaged > 0:
            inputs.append(oi.hit_number(
                f"destroy:{base_type}", f"Destroy {unit.name}", undamaged,
                unit=base_type, part="destroy", count=unit.count, damaged=unit.damaged,
                total=hits, priority=priority,
            ))
        if unit.damaged > 0:
            inputs.append(oi.hit_number(
                f"destroy_damaged:{base_type}", f"Destroy damaged {unit.name}", unit.damaged,
                unit=base_type, part="destroy_damaged", count=unit.count,
                damaged=unit.damaged, total=hits, priority=priority,
            ))
    return inputs


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_TECHNOLOGY, IMPULSE),
    where={"ability": _IC_HITS_ABILITY}, decide=True, decider=_ic_decider,
    inputs=_ic_hits_inputs, covers=f"technologies:{IMPULSE}", variant=_PAX_IC,
    label="Impulse Core: assign hits",
)
def impulse_pax_hits(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The victim of Impulse Core PAX assigns the produced hits to their ships in that system.

    Hits go to non-fighter ships while such ships are there ("if able"); SUSTAIN DAMAGE and the
    special hit rules are the owner's normal assignment. After that, the Impulse Core player may
    produce the infantry in their home system.
    """
    from src.core.invasion_common import _sustain_events  # shared sustain event path

    registry = rules_hooks.bound_registry()
    victim = str(ctx.get("decider") or "")
    effect = _ic_hits_effect(state, victim)
    if effect is None or registry is None:
        return
    position = str(effect.data.get("position"))
    units = _ic_victim_units(state, registry, victim, position)
    if not units:
        active_effects.remove_effect(state, effect.id)
        return
    params = ctx.get("params") or {}
    sustain = {bt: int(params.get(f"sustain:{bt}") or 0) for bt in units}
    destroy = {bt: int(params.get(f"destroy:{bt}") or 0) for bt in units}
    destroy_damaged = {bt: int(params.get(f"destroy_damaged:{bt}") or 0) for bt in units}
    hits = int(effect.data.get("hits") or 0)
    required = min(hits, sum(unit.count for unit in units.values()))
    cancels = battle.sustain_cancels(state, victim)
    assigned_non_fighter = sum(
        (sustain[bt] * cancels + destroy[bt] + destroy_damaged[bt])
        for bt in units if bt != "fighter"
    )
    available_non_fighter = sum(u.count for bt, u in units.items() if bt != "fighter")
    if assigned_non_fighter < min(required, available_non_fighter):
        raise ValueError("Assign these hits to non-fighter ships while any of them can take them.")
    plan = battle.plan_losses(units, sustain, destroy, destroy_damaged, required, cancels)
    battle.apply_losses(
        state, position, _SPACE, victim, units, plan,
        battle.LossParts(sustain, destroy, destroy_damaged),
    )
    _sustain_events(
        state, victim, battle.sustained_of(plan, sustain), position, _SPACE
    )
    infantry = int(effect.data.get("infantry") or 0)
    planet = str(effect.data.get("planet") or "")
    home = str(effect.data.get("home") or "")
    active_effects.remove_effect(state, effect.id)
    if infantry > 0 and planet and home in state.systems:
        place_from_reinforcements(
            state, state.systems[home], planet, player_id, "infantry", infantry
        )
    ability_notes.note(state, player_id, f"technologies:{IMPULSE}", f"{required} hit(s) assigned",
                       victim=victim)


# ------------------------------------------------------------------------ Yin Spinner Ω (tech)


def _spinner_places(state: GameState, player_id: str) -> list[tuple[str, str]]:
    """``(pozycja, strefa)``: planety gracza i przestrzenie z jego statkami."""
    places: list[tuple[str, str]] = []
    for planet in controlled(state, player_id):
        places.append((system_of_planet(state, planet).position, planet))
    for position, system in sorted(state.systems.items()):
        own = system.space_units.get(player_id, {})
        if any(n > 0 and is_space_unit(bt) for bt, n in own.items()):
            places.append((position, _SPACE))
    return places


def _spinner_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id
        and _left(state, player_id, "infantry") > 0
        and bool(_spinner_places(state, player_id))
    )


def spinner_inputs(
    state: GameState, registry: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = [
        oi.option(
            f"{pos}|{zone}",
            f"Space area of system {pos}" if zone == _SPACE else _planet_name(registry, zone),
        )
        for pos, zone in _spinner_places(state, player_id)
    ]
    most = min(_SPINNER_MAX, _left(state, player_id, "infantry"))
    return [
        oi.choice("where", "Place the infantry together on/in", options),
        oi.number("count", "Infantry to place", 1, max(1, most)),
    ]


@on_event(
    GameEvent.UNITS_PRODUCED, Moment.AFTER, HookSource(SOURCE_TECHNOLOGY, SPINNER),
    optional=True, condition=_spinner_ready, inputs=spinner_inputs,
    covers=f"technologies:{SPINNER}", label="Yin Spinner",
)
def yin_spinner(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Yin Spinner Ω: After you produce units, place up to 2 infantry from your reinforcements on
    any planet you control or in any space area that contains 1 or more of your ships.

    F_yin Ω: obie piechoty razem; każda produkcja (także z kart) wyzwala zdolność.
    """
    params = ctx.get("params", {})
    position, _, zone = str(params.get("where") or "").partition("|")
    if (position, zone) not in _spinner_places(state, player_id):
        raise ValueError("Choose a planet you control or a space area with your ships.")
    count = int(params.get("count") or 1)
    if not 1 <= count <= _SPINNER_MAX:
        raise ValueError("Place 1 or 2 infantry.")
    place_from_reinforcements(state, state.systems[position], zone, player_id, "infantry", count)


# ------------------------------------------------------------------- Yin Spinner PAX (T-0114)
# The placement clause is the official text, so it re-registers the same event for the PAX
# version. The addition is the research payment clause.

on_event(
    GameEvent.UNITS_PRODUCED, Moment.AFTER, HookSource(SOURCE_TECHNOLOGY, SPINNER),
    optional=True, condition=_spinner_ready, inputs=spinner_inputs,
    covers=f"technologies:{SPINNER}", label="Yin Spinner",
    variant=variants.BLACK_SPECTRUM,
)(yin_spinner)


@register(
    POINT_PAYMENT_COMMODITIES_AS_TG, HookSource(SOURCE_TECHNOLOGY, SPINNER), HookKind.PERMIT,
    covers=f"technologies:{SPINNER}", variant=variants.BLACK_SPECTRUM,
)
def yin_spinner_research_commodities(
    _state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Yin Spinner PAX: when you spend resources to research a technology, you may spend
    commodities as if they were resources.

    Only that payment: the hook answers inside ``spend_scope.research()`` (set by the ONE research
    payment, ``technology.pay_research``), so commodities never become trade goods elsewhere.
    """
    return ctx.get("spender") == player_id and spend_scope.in_research()


# ------------------------------------------------------------- Greyfire Mutagen Ω (notka)


promissory_play.any_subject(GREYFIRE)


def _greyfire_victim(state: GameState, player_id: str) -> str | None:
    """Przeciwnik posiadacza w walce naziemnej, gdy notka jest zagrywalna (inaczej ``None``)."""
    combat = _my_combat(state, player_id, "ground")
    if combat is None:
        return None
    victim = _opponent(combat, player_id)
    forces = _ground_units(state, combat, victim)
    if victim in _yin_players(state) or sum(forces.values()) < 2 or not forces.get("infantry"):
        return None
    return victim


@promissory_play.condition(GREYFIRE)
def _greyfire_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    if window.event is not GameEvent.COMBAT or _greyfire_victim(state, player_id) is None:
        return (
            "Greyfire Mutagen is played at the start of your ground combat against 2 or more "
            "ground forces (with infantry) not controlled by the Yin player."
        )
    if _greyfire_played(state):
        # F_yin Ω 1.3: odzyskana transakcją notka nie wraca do tego samego okna / tej walki.
        return "Greyfire Mutagen was already played in this ground combat."
    if _left(state, player_id, "infantry") <= 0:
        return "You have no infantry in your reinforcements."
    return None


def _greyfire_played(state: GameState) -> bool:
    combat = state.active_combat
    return combat is not None and any(e.get("kind") == GREYFIRE for e in combat.effects)


@register_effect(f"promissory_notes:{GREYFIRE}")
def greyfire_mutagen(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Greyfire Mutagen Ω: At the start of a ground combat against 2 or more ground forces that are
    not controlled by the Yin player: Replace 1 of your opponent's infantry with 1 infantry from
    your reinforcements. Then, return this card to the Yin player (zwrot - ``promissory_play``)."""
    victim = _greyfire_victim(state, player_id)
    combat = state.active_combat
    if victim is None or combat is None or _greyfire_played(state):
        raise ValueError("Greyfire Mutagen cannot be played now.")
    _replace_infantry(state, combat, victim, player_id, "infantry")
    combat.effects.append({"kind": GREYFIRE, "player": player_id, "victim": victim})


# --------------------------------------------------------------------- Brother Milor Ω (agent)


def _destroyed_in_combat(state: GameState, ctx: Mapping[str, Any]) -> bool:
    """Zniszczenie w walce: trwająca walka w tym systemie albo ostrzał akcji (Space Cannon,
    bombardowanie, Space Cannon Defense - F_yin Ω)."""
    position = str(ctx.get("position") or "")
    combat = state.active_combat
    if combat is not None and combat.position == position and combat.step is not CombatStep.DONE:
        return True
    if state.invasion is not None and state.invasion.position == position:
        return True
    return state.tactical_step is TacticalStep.SPACE_CANNON and state.active_system == position


def _is_dual(state: GameState, ctx: Mapping[str, Any]) -> bool:
    """Zniszczona siła naziemna, która była też statkiem (Z-Grav Eidolon w walce kosmicznej,
    Eidolon Maximum - RULES.md 62.15; ``core/ship_roles``)."""
    owner, base_type = str(ctx.get("player") or ""), str(ctx.get("base_type") or "")
    if owner not in state.players or base_type not in _GROUND_FORCES:
        return False
    position, zone = str(ctx.get("position") or ""), str(ctx.get("zone") or "")
    if zone == _SPACE and base_type in ship_roles.space_ground_variants(
        state, _registry(), owner, position, finished_combat=True
    ):
        return True
    return floating_structures.ground_moves_as_ship(state, owner, base_type)


def _milor_unit(state: GameState, ctx: Mapping[str, Any]) -> str | None:
    """Co postawić: myśliwce za statek, piechota za siłę naziemną na planecie, a za jednostkę
    będącą jednym i drugim - wybór jej właściciela (``_DUAL``, F_yin milor Ω 8)."""
    base_type, zone = str(ctx.get("base_type") or ""), str(ctx.get("zone") or "")
    if _is_dual(state, ctx):
        return _DUAL
    if zone == _SPACE and is_space_unit(base_type):
        return "fighter"
    if zone != _SPACE and base_type in _GROUND_FORCES:
        return "infantry"
    return None


def _milor_left(state: GameState, owner: str, unit: str) -> int:
    if unit == _DUAL:
        return max(_left(state, owner, "fighter"), _left(state, owner, "infantry"))
    return _left(state, owner, unit)


def _milor_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    owner = str(ctx.get("player") or "")
    unit = _milor_unit(state, ctx)
    return (
        state.phase is Phase.ACTION
        and owner in state.players
        and unit is not None
        and _milor_left(state, owner, unit) > 0
        and _destroyed_in_combat(state, ctx)
        and leaders.is_ready(state, _registry(), player_id, AGENT)
    )


# Cooperative agent (RULES.md 54.15): helps "that player" - requested, not pushed.
cooperative.register_pull(f"leaders:{AGENT}")


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    optional=True, condition=_milor_ready, covers=f"leaders:{AGENT}",
    label="Brother Milor: place 2 units",
)
def brother_milor(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Brother Milor Ω: After a player's unit is destroyed during combat: You may exhaust this card
    to allow that player to place 2 fighters in the destroyed unit's system if it was a ship, or 2
    infantry on its planet if it was a ground force.

    Tylko w fazie akcji (F_yin Ω). Jednostki z rezerwy właściciela (ile jest, do 2); walka trwa,
    jeśli strona odzyskała jednostki (F_yin).
    """
    owner, unit = str(ctx.get("player") or ""), _milor_unit(state, ctx)
    if owner not in state.players or unit is None or not _destroyed_in_combat(state, ctx):
        raise ValueError("Brother Milor is used after a unit is destroyed during combat.")
    if _milor_left(state, owner, unit) <= 0:
        raise ValueError("That player has no such units in reinforcements.")
    faction_components.pay_cost(state, _registry(), player_id, "leader", AGENT, {"target": owner})
    if unit == _DUAL:
        # Właściciel wybiera 2 myśliwce albo 2 piechotę (F_yin milor Ω 8).
        active_effects.add_effect(
            state, MILOR_DUAL, Duration.TURN, owner=owner,
            data={"position": str(ctx.get("position")), "zone": str(ctx.get("zone"))},
        )
        faction_components.ability_used(state, player_id, MILOR_DUAL_ABILITY, owner)
        return
    count = min(_MILOR_UNITS, _left(state, owner, unit))
    zone = _SPACE if unit == "fighter" else str(ctx.get("zone"))
    place_from_reinforcements(
        state, state.systems[str(ctx.get("position"))], zone, owner, unit, count
    )


def _milor_dual_effect(state: GameState, owner: str) -> Any:
    return next(
        (e for e in state.active_effects if e.key == MILOR_DUAL and e.owner == owner), None
    )


def _milor_dual_mine(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("target") == player_id and _milor_dual_effect(state, player_id) is not None


def milor_dual_inputs(
    state: GameState, _registry_: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = [
        oi.option(unit, label)
        for unit, label in (("fighter", "2 fighters"), ("infantry", "2 infantry"))
        if _left(state, player_id, unit) > 0
    ]
    return [oi.choice("unit", "Brother Milor: place", options, always=True)]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_EFFECT, MILOR_DUAL),
    where={"ability": MILOR_DUAL_ABILITY}, optional=True, condition=_milor_dual_mine,
    inputs=milor_dual_inputs, label="Brother Milor: place 2 fighters or 2 infantry",
)
def milor_dual(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Właściciel zniszczonej jednostki-statku-i-siły-naziemnej stawia 2 myśliwce albo 2 piechotę.

    Myśliwce w przestrzeni systemu, piechota w strefie zniszczonej jednostki - w walce kosmicznej
    piechota w przestrzeni nie walczy, w naziemnej myśliwce nie walczą (F_yin milor Ω 8.1)."""
    effect = _milor_dual_effect(state, player_id)
    unit = str((ctx.get("params") or {}).get("unit") or "")
    if effect is None or unit not in ("fighter", "infantry") or _left(state, player_id, unit) <= 0:
        raise ValueError("Choose 2 fighters or 2 infantry from your reinforcements.")
    active_effects.remove_effect(state, effect.id)
    zone = _SPACE if unit == "fighter" else str(effect.data["zone"])
    count = min(_MILOR_UNITS, _left(state, player_id, unit))
    place_from_reinforcements(
        state, state.systems[str(effect.data["position"])], zone, player_id, unit, count
    )


# ------------------------------------------------------------------- Brother Omar Ω (commander)


def _own_ability(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and ctx.get("ability") in (INDOCTRINATION, DEVOTION)


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
    condition=_own_ability, covers=f"unlocks:{COMMANDER}", label="Brother Omar unlocked",
)
def omar_unlock(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Unlock: Use one of your faction abilities (Indoctrination albo Devotion - F_yin Ω)."""
    registry = _registry()
    if COMMANDER in leaders.leaders_of(registry, state.players[player_id]):
        leaders.unlock(state, registry, player_id, COMMANDER)


@register(
    POINT_TECHNOLOGY_VIRTUAL_PREREQUISITES, HookSource(SOURCE_LEADER, COMMANDER), HookKind.MODIFY,
    covers=f"leaders:{COMMANDER}",
)
def omar_green(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> int:
    """Brother Omar Ω: This card satisfies a green technology prerequisite."""
    return 1 if ctx.get("color") == _GREEN else 0


@register(
    POINT_TECHNOLOGY_INFANTRY_SKIP, HookSource(SOURCE_LEADER, COMMANDER), HookKind.PERMIT,
    covers=f"leaders:{COMMANDER}",
)
def omar_infantry_skip(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Brother Omar Ω: When you research a tech owned by another player, you may return 1 of your
    infantry to reinforcements to ignore its prerequisites (to samo id - F_yin Ω)."""
    tech = str(ctx.get("technology") or "")
    return any(
        tech in p.technologies for pid, p in state.players.items() if pid != player_id
    )


# ---------------------------------------------- Dannel of the Tenth Ω — Quantum Dissemination


def _home_planets(registry: Any) -> set[str]:
    return {p for faction in registry.factions.values() for p in (faction.home_planets or [])}


def dissemination_targets(state: GameState, registry: Any) -> list[tuple[str, str]]:
    """``(pozycja, planeta)`` spoza systemów domowych, na które wolno zaangażować piechotę."""
    home = _home_planets(registry)
    # Cała plansza, nie tylko systemy z wpisem w stanie (tam, gdzie już coś stoi).
    return [
        (position, planet)
        for position, planet in board_planets(state, registry)
        if planet not in home
        and planet not in custodians.landing_blocked(state, registry, position)
    ]


@register_effect_inputs(f"leaders:{HERO}")
def hero_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Trzy wybory planety (każdy może pominąć; ta sama planeta kilka razy - F_yin Ω)."""
    options = [oi.option(_NONE, "No infantry")] + [
        oi.option(f"{pos}|{planet}", _planet_name(registry, planet), ref=("planet", planet))
        for pos, planet in dissemination_targets(state, registry)
    ]
    slots = min(_HERO_INFANTRY, _left(state, player_id, "infantry"))
    if not dissemination_targets(state, registry):
        return []
    return [
        oi.choice(f"planet{i + 1}", f"Infantry {i + 1} commits to", options)
        for i in range(slots)
    ]


@register_effect(f"leaders:{HERO}")
def quantum_dissemination(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Dannel of the Tenth Ω — Quantum Dissemination: ACTION: Commit up to 3 infantry from your
    reinforcements to any non-home planets and resolve ground combats on those planets. Players
    cannot use SPACE CANNON against these units. Then, purge this card.

    Wszystkie piechoty lądują przed walkami; systemy rozstrzygane po kolei w oknie inwazji
    (Commit → Ground Combat → Establish Control), bez aktywacji systemów (F_yin Ω).
    """
    allowed = set(dissemination_targets(state, registry))
    commits: dict[str, dict[str, dict[str, int]]] = {}
    total = 0
    for index in range(_HERO_INFANTRY):
        value = str(params.get(f"planet{index + 1}") or _NONE)
        if value == _NONE:
            continue
        position, _, planet = value.partition("|")
        if (position, planet) not in allowed:
            raise ValueError("Commit infantry only to non-home planets (not to Mecatol Rex "
                             "while the Custodians token is on it).")
        landed = commits.setdefault(position, {}).setdefault(planet, {})
        landed["infantry"] = landed.get("infantry", 0) + 1
        total += 1
    if total == 0:
        raise ValueError("Commit at least 1 infantry.")
    if _left(state, player_id, "infantry") < total:
        raise ValueError("Not enough infantry in your reinforcements.")
    for position, by_planet in commits.items():
        for planet, by_type in by_planet.items():
            place_from_reinforcements(
                state, board_graph.ensure_system(state, position), planet, player_id, "infantry",
                by_type["infantry"],
            )
    # Public facts of the hero entry (RULES.md 64.4): the planets and how many infantry really
    # landed there - the board effect draws exactly those sprites, not what already stood there.
    active_effects.add_effect(
        state, f"leaders:{HERO}:drop", Duration.TURN, owner=player_id,
        data={
            "hero_units": {
                planet: by_type["infantry"]
                for by_planet in commits.values()
                for planet, by_type in by_planet.items()
            },
            "silent": True,
        },
    )
    invasion.start_component_invasion(
        state, player_id, f"leaders:{HERO}", commits, space_cannon_defense=False
    )


# ------------------------------------------------- Dannel of the Tenth PAX (T-0117, R67.8)

_PAX_HERO_BLOCK = f"leaders:{HERO}:pax_no_cards"


def _pax_dissemination_targets(state: GameState, registry: Any) -> list[tuple[str, str]]:
    """Non-home, non-legendary planets (the PAX text deliberately differs from F_yin)."""
    home = _home_planets(registry)
    return [
        (position, planet)
        for position, planet in board_planets(state, registry)
        if planet not in home
        and not planet_stats.is_legendary(state, registry, planet)
        and planet not in custodians.landing_blocked(state, registry, position)
    ]


@register_effect_inputs(f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM)
def hero_inputs_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Up to 3 planets, no legendary planet (PAX Dannel of the Tenth)."""
    options = [oi.option(_NONE, "No infantry")] + [
        oi.option(f"{pos}|{planet}", _planet_name(registry, planet), ref=("planet", planet))
        for pos, planet in _pax_dissemination_targets(state, registry)
    ]
    slots = min(_HERO_INFANTRY, _left(state, player_id, "infantry"))
    if not _pax_dissemination_targets(state, registry):
        return []
    return [
        oi.choice(f"planet{i + 1}", f"Infantry {i + 1} commits to", options)
        for i in range(slots)
    ]


@faction_components.blocker("leader", HERO)
def _hero_blocker(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    if _left(state, player_id, "infantry") <= 0:
        return "No infantry in your reinforcements."
    if not dissemination_targets(state, registry):
        return "No non-home planet to commit infantry to."
    return None


@faction_components.blocker("leader", HERO, variant=variants.BLACK_SPECTRUM)
def _hero_blocker_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    if _left(state, player_id, "infantry") <= 0:
        return "No infantry in your reinforcements."
    if not _pax_dissemination_targets(state, registry):
        return "No non-home, non-legendary planet to commit infantry to."
    return None


@register_effect(f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM)
def quantum_dissemination_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Dannel of the Tenth PAX: ACTION: Commit up to 3 infantry from your reinforcements to any
    non-home, non-legendary planets and resolve ground combats on those planets; other players
    cannot play action cards during this action. Then, purge this card."""
    allowed = set(_pax_dissemination_targets(state, registry))
    commits: dict[str, dict[str, dict[str, int]]] = {}
    total = 0
    for index in range(_HERO_INFANTRY):
        value = str(params.get(f"planet{index + 1}") or _NONE)
        if value == _NONE:
            continue
        position, _, planet = value.partition("|")
        if (position, planet) not in allowed:
            raise ValueError(
                "Commit infantry only to non-home, non-legendary planets (not to Mecatol Rex "
                "while the Custodians token is on it)."
            )
        landed = commits.setdefault(position, {}).setdefault(planet, {})
        landed["infantry"] = landed.get("infantry", 0) + 1
        total += 1
    if total == 0:
        raise ValueError("Commit at least 1 infantry.")
    if _left(state, player_id, "infantry") < total:
        raise ValueError("Not enough infantry in your reinforcements.")
    # "Other players cannot play action cards during this action": a global effect (owner None)
    # so every other player's action_cards.forbidden asks this hook (T-0117).
    active_effects.add_effect(
        state, _PAX_HERO_BLOCK, Duration.TURN, owner=None, data={"except": player_id}
    )
    for position, by_planet in commits.items():
        for planet, by_type in by_planet.items():
            place_from_reinforcements(
                state, board_graph.ensure_system(state, position), planet, player_id, "infantry",
                by_type["infantry"],
            )
    active_effects.add_effect(
        state, f"leaders:{HERO}:drop", Duration.TURN, owner=player_id,
        data={
            "hero_units": {
                planet: by_type["infantry"]
                for by_planet in commits.values()
                for planet, by_type in by_planet.items()
            },
            "silent": True,
        },
    )
    invasion.start_component_invasion(
        state, player_id, f"leaders:{HERO}", commits, space_cannon_defense=True
    )


@register(POINT_ACTION_CARDS_FORBIDDEN, HookSource(SOURCE_EFFECT, _PAX_HERO_BLOCK),
          HookKind.FORBID, covers=f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM)
def _pax_hero_blocks_action_cards(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> frozenset[str]:
    for effect in active_effects.effects_for(state, player_id, _PAX_HERO_BLOCK):
        if effect.data.get("except") != player_id:
            return frozenset({"Dannel of the Tenth: other players cannot play action cards "
                              "during this action."})
    return frozenset()


# -------------------------------------------------------------------------- Van Hauge (flagowiec)


def _own_flagship_lost(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and ctx.get("zone") == _SPACE


_VAN_HAUGE_TAG = "yin:van_hauge"


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, HookSource(SOURCE_UNIT, FLAGSHIP),
    where={"base_type": "flagship"}, condition=_own_flagship_lost,
    covers=f"units:{FLAGSHIP}", label="Van Hauge: destroy all ships",
)
def van_hauge(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Van Hauge: When this ship is destroyed, destroy all ships in this system.

    Statki wszystkich graczy (także Yin); siły naziemne i struktury zostają (F_yin: Floating
    Factory Saar też). Walka bez statków = remis (``battle._finish_round``).
    """
    system = state.systems.get(str(ctx.get("position")))
    if system is None:
        return
    _van_hauge_run(state, {
        "tag": _VAN_HAUGE_TAG,
        "player": player_id,
        "position": system.position,
        "owners": sorted(system.space_units),
        "lost": {},
        "lost_owners": [],
        "index": 0,
    })


def _van_hauge_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Destroys each owner's ships through the point, one owner at a time (T-0242)."""
    position = str(resume.get("position") or "")
    player_id = str(resume.get("player") or "")
    system = state.systems.get(position)
    if system is None:
        return False
    owners = [str(owner) for owner in resume.get("owners") or ()]
    lost = {str(bt): int(n) for bt, n in (resume.get("lost") or {}).items()}
    lost_owners = [str(owner) for owner in resume.get("lost_owners") or ()]
    index = int(resume.get("index") or 0)
    removed = resume.get(destruction.REMOVED_KEY) or {}
    # The paused owner's removal ran before this continuation.
    if resume.get(destruction.RESUMED_KEY):
        paused_owner = owners[index] if index < len(owners) else ""
        for base_type, raw in removed.items():
            count = 0
            if isinstance(raw, Mapping):
                count = sum(int(raw.get(key) or 0)
                            for key in ("plain", "damaged", "galvanized", "both"))
            elif isinstance(raw, int):
                count = raw
            if count:
                lost[str(base_type)] = lost.get(str(base_type), 0) + count
                if paused_owner and paused_owner not in lost_owners:
                    lost_owners.append(paused_owner)
        index += 1
    for spot in range(index, len(owners)):
        owner = owners[spot]
        ships = {
            base_type: count
            for base_type, count in system.space_units.get(owner, {}).items()
            if count > 0 and is_space_unit(base_type)
        }
        if not ships:
            continue
        if destruction.destroy(
            state, position, _SPACE, owner, ships, ships=True, destroyed_by=player_id,
            resume={
                **dict(resume), "index": spot, "lost": lost,
                "lost_owners": lost_owners, destruction.REMOVED_KEY: {},
            },
        ):
            return True
        for base_type, count in ships.items():
            lost[base_type] = lost.get(base_type, 0) + count
        if owner not in lost_owners:
            lost_owners.append(owner)
    # Public facts for the battle animation (RULES.md 64.5): the system and every ship that went
    # with the flagship (several owners: no single victim colour).
    only = lost_owners[0] if len(lost_owners) == 1 else None
    ability_notes.note(
        state, player_id, f"units:{FLAGSHIP}", "destroys all ships", position=position,
        victim=only if only in state.players else None, lost=lost,
    )
    return False


@destruction.register_continuation(_VAN_HAUGE_TAG)
def _van_hauge_continuation(
    state: GameState, _grid: Any, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    _van_hauge_run(state, resume)
    return state


# ------------------------------------------------------------------ Yin Ascendant (przełom)


def alliance_factions(state: GameState, player_id: str) -> list[str]:
    """Frakcje, których zdolność sojuszu (commander) gracz zdobył przez Yin Ascendant."""
    return [
        str(f)
        for e in state.active_effects
        if e.key == ALLIANCES and e.owner == player_id
        for f in e.data.get("factions") or ()
    ]


def _unused_factions(state: GameState, registry: Any, player_id: str) -> list[tuple[str, str]]:
    """``(frakcja, commander)`` grywalnych frakcji spoza gry i jeszcze niezdobytych (jedna na
    rodzinę, deterministyczna kolejność - losowanie RNG stanu)."""
    in_game = {
        registry.faction_family(registry.factions[p.faction])
        for p in state.players.values()
        if p.faction in registry.factions
    }
    gained = {
        registry.faction_family(registry.factions[f])
        for f in alliance_factions(state, player_id)
        if f in registry.factions
    }
    picks: dict[str, tuple[str, str]] = {}
    for fid, faction in sorted(registry.factions.items()):
        family = registry.faction_family(faction)
        if not faction.is_playable or family in in_game or family in gained or family in picks:
            continue
        commander = next(
            (lid for lid in faction.leaders
             if lid in registry.leaders and registry.leaders[lid].type == "commander"),
            None,
        )
        if commander is not None:
            picks[family] = (fid, commander)
    return [picks[f] for f in sorted(picks)]


def gain_alliance(state: GameState, player_id: str) -> str | None:
    """Losowa niewykorzystana frakcja → jej commander działa dla gracza (MUTUJE ``state``)."""
    registry = _registry()
    pool = _unused_factions(state, registry, player_id)
    if not pool:
        return None
    faction_id, commander = pool[next_rng(state).randrange(len(pool))]
    effect = next(
        (e for e in state.active_effects if e.key == ALLIANCES and e.owner == player_id), None
    )
    if effect is None:
        from src.core import active_effects  # lokalnie: unika cyklu przy ładowaniu hooków

        effect = active_effects.add_effect(state, ALLIANCES, Duration.GAME, owner=player_id)
    effect.data = {
        "factions": [*effect.data.get("factions", []), faction_id],
        "commanders": [*effect.data.get("commanders", []), commander],
    }
    leader = registry.leaders.get(commander)
    ability_notes.note(
        state, player_id, f"breakthroughs:{BREAKTHROUGH}",
        f"alliance: {registry.factions[faction_id].name}"
        + (f" ({leader.name})" if leader is not None else ""),
    )
    return faction_id


def _gained_yin_ascendant(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id


@on_event(
    GameEvent.COMPONENT_GAINED, Moment.WHEN, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH),
    where={"component": f"breakthroughs:{BREAKTHROUGH}"}, condition=_gained_yin_ascendant,
    covers=f"breakthroughs:{BREAKTHROUGH}", label="Yin Ascendant: gain an alliance",
)
def yin_ascendant_gained(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Yin Ascendant: When you gain this card ..., gain the alliance ability of a random, unused
    faction (commander „tak, jakby był odblokowany” - F_yin)."""
    gain_alliance(state, player_id)


def _scored_public(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and ctx.get("secret") != "true"


@on_event(
    GameEvent.OBJECTIVE_SCORED, Moment.AFTER, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH),
    condition=_scored_public, covers=f"breakthroughs:{BREAKTHROUGH}",
    label="Yin Ascendant: gain an alliance",
)
def yin_ascendant_scored(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Yin Ascendant: ... or score a public objective, gain the alliance ability of a random,
    unused faction."""
    gain_alliance(state, player_id)

# --- PAX mechs (T-0116) ---
# PAX Moyin's Ashes: the discount and both DEPLOY options are explicit choices inside the
# Indoctrination decision (``indoctrination_cost`` / ``_indoctrination_types`` read the card text).
rules_hooks.declare_data_driven(f"units:{MECH}", variant=variants.BLACK_SPECTRUM)
rules_hooks.declare_player_option(f"units:{MECH}", variant=variants.BLACK_SPECTRUM)
