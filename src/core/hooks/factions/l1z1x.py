"""The L1Z1X Mindnet — komplet komponentów frakcji (RULES.md 62.12).

Teksty w docstringach to cytaty z assetów (``catalog.faction_bundle("l1z1x")``, ``units``,
``breakthroughs/te_breakthroughs.json``). Rulingi: ``docs/rules_tirules/F_lizix.md`` (krzyżowo
``C_action_cards`` - Infiltrate / Direct Hit, ``R_invasion`` - struktury przy przejęciu,
``C_technology`` - X-89). Punkty silnika dodane dla L1Z1X: struktury wymieniane zamiast niszczenia
(``control.structures_replaced``), tarcza nie blokuje bombardowania
(``bombardment.ignores_planetary_shield``), siły naziemne bombardujące jak statki
(``bombardment.ground_units``), kierowanie trafień na statki niemyśliwskie
(``combat.hits_to_non_fighters``), płatne ignorowanie prerekwizytów
(``technology.paid_ignore_all``); bombardowanie po rundzie walki naziemnej
(``core/combat_bombardment``), ruch bohatera (``core/direct_move``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    battle,
    board_reinforcements,
    coexistence,
    combat_bombardment,
    command_tokens,
    cooperative,
    destruction,
    direct_move,
    exhaust,
    exploration,
    extra_dice,
    faction_components,
    leaders,
    payment,
    production,
    rules_hooks,
    ship_roles,
    technology,
    triggers,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.combat import player_variant
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, InvasionPhase, Phase, StatusStep
from src.core.hooks.card_helpers import system_of_planet, system_of_planet_or_none
from src.core.movement_paths import _ignores_anomalies
from src.core.planet_stats import influence_of
from src.core.reaction_cards import OpenWindow, window_provider
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_BOMBARDMENT_GROUND_UNITS,
    POINT_BOMBARDMENT_IGNORES_SHIELD,
    POINT_BOMBARDMENT_PREVENTION_IMMUNE,
    POINT_COMBAT_CHAMPION,
    POINT_COMBAT_HITS_TO_NON_FIGHTERS,
    POINT_CONTROL_STRUCTURES_REPLACED,
    POINT_TECHNOLOGY_PAID_IGNORE_ALL,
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
from src.core.state_grid import grid_from_state
from src.core.system_planets import planets_of_system
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

FACTION = "l1z1x"
ASSIMILATE = "assimilate"
HARROW = "harrow"
INHERITANCE = "is"
_ASSIMILATE_EFFECT = "ability:l1z1x:assimilate"  # one Assimilate effect (several owners queue)
SUPER_DREADNOUGHT = "sdn2"
AGENT = "l1z1xagent"
COMMANDER = "l1z1xcommander"
HERO = "l1z1xhero"
FLAGSHIP = "l1z1x_flagship"
MECH = "l1z1x_mech"
CYBERNETIC = "ce"
BREAKTHROUGH = "l1z1xbt"

AGENT_SWAP = "i48s_swap"  # decyzja aktywnego gracza po wyczerpaniu agenta
UPLINK_LATER = f"breakthroughs:{BREAKTHROUGH}:after_explore"  # efekt: piechota po eksploracji
_INHERITANCE_COST = 2  # „spend 2 resources”
_COMMANDER_DREADNOUGHTS = 4  # „Have 4 dreadnoughts on the game board.”
_SPACE = "space"
_NONE = "none"
_NOW = "now"
_AFTER = "after_explore"
_HERO_SHIPS = ("flagship", "dreadnought")
_HERO_CARGO = ("fighter", "infantry", "mech")
# Dark Space Navigation: nie do supernowej (mgławica OK - R_nebula notes/2).
_NO_ENTRY = ("SUPERNOVA",)
_ASTEROID = "ASTEROID_FIELD"
_ANTIMASS = "amd"


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data registry is not bound.")
    return registry  # type: ignore[no-any-return]


def _own_event(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id


# ------------------------------------------------------------------------------- Assimilate


def _foreign_structures(
    state: GameState, player_id: str, planet: str
) -> dict[str, dict[str, int]]:
    """Cudze struktury na planecie: ``{typ: {właściciel: ile}}``."""
    system = system_of_planet(state, planet)
    found: dict[str, dict[str, int]] = {}
    for owner, units in system.planet_units.get(planet, {}).items():
        if owner == player_id:
            continue
        from src.core import rules_hooks
        from src.core.unit_catalog import is_structure

        reg = rules_hooks.bound_registry()
        candidates = list(units)
        for bt in candidates:
            if units.get(bt, 0) <= 0:
                continue
            if reg is not None and not is_structure(bt, reg):
                continue
            if reg is None and bt not in ("pds", "spacedock"):
                continue
            found.setdefault(bt, {})[owner] = units[bt]
    return found


def _shortfall(state: GameState, player_id: str, base_type: str, count: int) -> int:
    left = production.reinforcements_left(state, player_id, base_type)
    return 0 if left is None else max(0, count - left)


def _source_options(
    state: GameState, registry: Any, player_id: str, base_type: str
) -> list[dict[str, Any]]:
    """Własne struktury na planszy w systemach bez żetonu gracza (wybór na mapie)."""
    return board_reinforcements.map_source_options(state, registry, player_id, base_type)


@register(POINT_CONTROL_STRUCTURES_REPLACED, HookSource(SOURCE_FACTION, FACTION),
          HookKind.PERMIT, covers=f"abilities:{ASSIMILATE}")
def assimilate_keeps(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Assimilate: struktury na zdobytej planecie wymienia hook niżej (nie giną od razu)."""
    return True


def _assimilate_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(
        _foreign_structures(state, player_id, str(ctx.get("planet")))
    )


def assimilate_inputs(
    state: GameState, registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Pusta rezerwa (F_lizix 3): skąd zdjąć brakujące struktury - osobno dla każdego typu."""
    inputs: list[dict[str, Any]] = []
    for bt, by_owner in _foreign_structures(state, player_id, str(ctx.get("planet"))).items():
        short = _shortfall(state, player_id, bt, sum(by_owner.values()))
        options = _source_options(state, registry, player_id, bt) if short else []
        if options:
            name = unit_name(state, registry, player_id, bt)
            inputs.append(oi.multi(
                f"sources:{bt}", f"No {name} left in reinforcements - take from the board",
                options, 0, min(short, len(options)),
            ))
    return inputs


@on_event(
    GameEvent.PLANET_CONTROL_GAINED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
    decide=True, condition=_assimilate_ready, inputs=assimilate_inputs,
    covers=f"abilities:{ASSIMILATE}", label="Assimilate",
)
def assimilate(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Assimilate: When you gain control of a planet: Replace each PDS and space dock that is on
    that planet with a matching unit from your reinforcements.

    F_lizix: wymiana obowiązkowa (4); brak w rezerwie - L1Z1X MOŻE zdjąć strukturę tego typu z
    systemu bez swojego żetonu (3), inaczej cudza struktura ginie jak przy zwykłym przejęciu
    (R_invasion). Postawiony dok produkuje w kroku Production tej akcji (1)."""
    planet = str(ctx.get("planet"))
    system = system_of_planet(state, planet)
    params = ctx.get("params") or {}
    replaced = 0
    kept_ground: list[tuple[str, str, int]] = []  # a structure-ground-force the excess destroys
    for bt, by_owner in _foreign_structures(state, player_id, planet).items():
        total = sum(by_owner.values())
        left = production.reinforcements_left(state, player_id, bt)
        picks = [str(v) for v in params.get(f"sources:{bt}") or []]
        if len(picks) > _shortfall(state, player_id, bt, total):
            raise ValueError("Take from the board only the structures missing in reinforcements.")
        for source in picks:
            board_reinforcements.take_from_board(state, player_id, bt, source)
        swap = total if left is None else min(total, left + len(picks))
        for owner, n in sorted(by_owner.items()):
            take = min(n, swap)
            swap -= take
            if take:
                unit_ops.remove_units(state, system, planet, owner, bt, take, UnitCause.REMOVED)
            if n - take:
                # A PDS that is also a ground force (PAX Hel-Titan II) asks X-89 before it leaves
                # (T-0240); the rest of the effect (its replacement, the note) is done first, so
                # the pause is a pure deferral.
                if bt in ship_roles.ground_types(state, owner):
                    kept_ground.append((owner, bt, n - take))
                else:
                    unit_ops.remove_units(state, system, planet, owner, bt, n - take,
                                          UnitCause.DESTROYED)
            if take:
                unit_ops.place_units(state, system, planet, player_id, bt, take,
                                     UnitCause.PLACED)
                replaced += take
    previous = ctx.get("previous")
    ability_notes.note(state, player_id, f"abilities:{ASSIMILATE}",
                       f"replaced {replaced} structure(s)", position=system.position,
                       planet=planet,
                       victim=str(previous) if previous in state.players else None)
    for owner, bt, count in kept_ground:
        destruction.destroy(state, system.position, planet, owner, {bt: count},
                            queue=True, effect=_ASSIMILATE_EFFECT)


# ----------------------------------------------------------------------------------- Harrow


def _harrow_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Koniec rundy walki naziemnej (nie AFB), L1Z1X atakuje i jest aktywnym graczem (F_lizix 2),
    planeta bez działającej tarczy (1), są jednostki z Bombardment."""
    combat = combat_bombardment.ground_combat(state)
    registry = _registry()
    return (
        combat is not None
        and ctx.get("kind") == "ground"
        and ctx.get("phase") == "combat"
        and combat.attacker == player_id
        and state.active_player_id == player_id
        and combat_bombardment.target_open(state, registry, player_id)
        and bool(combat_bombardment.groups(state, registry, player_id))
    )


def harrow_inputs(
    state: GameState, _registry_: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Dodatkowe kości (Plasma Scoring, commander Argent…): każde źródło osobno, „Auto”/bez."""
    groups = combat_bombardment.groups(state, _registry(), player_id)
    inputs: list[dict[str, Any]] = []
    for source in combat_bombardment.extra_sources(state, player_id):
        options = [oi.option(extra_dice.AUTO, "Auto")] + [
            oi.option(g.base_type, g.name) for g in groups
        ] + [oi.option(_NONE, "No extra die")]
        inputs.append(oi.choice(f"extra:{source.key}", f"Extra die: {source.name}", options))
    return inputs


_HARROW_LABEL = "Harrow"
combat_bombardment.register_roll_offer(_HARROW_LABEL)  # okno Ambuscade przed rzutem


@on_event(
    GameEvent.COMBAT_ROUND, Moment.END, HookSource(SOURCE_FACTION, FACTION),
    optional=True, condition=_harrow_ready, inputs=harrow_inputs,
    covers=f"abilities:{HARROW}", label=_HARROW_LABEL,
)
def harrow(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Harrow: At the end of each round of ground combat: Your ships in the active system may use
    their BOMBARDMENT abilities against your opponent's ground forces on the planet.

    F_lizix: wszystkie jednostki z Bombardment w systemie strzelają w planetę walki (4), także
    Annihilatory spoza tej walki (4.1), działa X-89 (5); po rundzie, w której zginęły ostatnie siły
    L1Z1X - też (3, możliwy remis). Trafienia przypisuje obrońca (Sustain Damage działa)."""
    combat = combat_bombardment.ground_combat(state)
    if combat is None:
        raise ValueError("Harrow is used at the end of a round of ground combat.")
    params = ctx.get("params") or {}
    # Źródło bez pola w formularzu (Strike Wing Ambuscade zagrana w oknie przed rzutem) - „Auto”:
    # gracz sam zagrał notkę dla tego rzutu.
    picks = {e.key: extra_dice.AUTO for e in combat_bombardment.extra_sources(state, player_id)}
    picks.update({
        key.split(":", 1)[1]: str(value) for key, value in params.items()
        if key.startswith("extra:")
    })
    hits = combat_bombardment.roll(state, _registry(), player_id, picks, label=_HARROW_LABEL)
    victim = combat.defender
    planet = combat.planet or ""
    ground = [
        bt for bt in ("infantry", "mech")
        if state.systems[combat.position].planet_units.get(planet, {}).get(victim, {}).get(bt)
    ]
    battle.add_round_end_hits(state, victim, hits, only=ground, label="Harrow", bombardment=True)
    ability_notes.note(state, player_id, f"abilities:{HARROW}", f"{hits} hit(s)",
                       position=combat.position, planet=combat.planet, victim=victim)


# ---------------------------------------------------------------- Inheritance Systems (tech)


@register(POINT_TECHNOLOGY_PAID_IGNORE_ALL, HookSource(SOURCE_TECHNOLOGY, INHERITANCE),
          HookKind.FORBID, covers=f"technologies:{INHERITANCE}")
def inheritance_systems(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
    """Inheritance Systems: You may exhaust this card and spend 2 resources when you research a
    technology; ignore all of that technology's prerequisites.

    Zapłata OSOBNO od kosztu badania (F_lizix: nadwyżka kosztu Technology przepada) - skip
    ``paid:is|<planety>|<tg>`` w ``technology.plan_research``."""
    return {f"{INHERITANCE}:{_INHERITANCE_COST}"}


# ------------------------------------------------- Inheritance Systems PAX (T-0114)
# PAX text: clause 1 is the official clause (re-registered for the replacement source); clause 2
# is new: after an invasion that gained a planet with another player's structures, exhaust the
# card to gain 1 non-faction technology that player owns.

_PAX_INHERITANCE = variants.BLACK_SPECTRUM

register(
    POINT_TECHNOLOGY_PAID_IGNORE_ALL, HookSource(SOURCE_TECHNOLOGY, INHERITANCE),
    HookKind.FORBID, covers=f"technologies:{INHERITANCE}", variant=_PAX_INHERITANCE,
)(inheritance_systems)


def _inheritance_targets(
    state: GameState, registry: StaticDataRegistry, player_id: str, owners: list[str]
) -> list[tuple[str, str]]:
    """``(technology, owner)`` pairs the invasion clause can take from ``owners``.

    A "non-faction technology" is one with no faction in the data; unit upgrades are excluded (the
    PAX text does not include them). The technology is GAINED, never taken from its owner.
    """
    player = state.players[player_id]
    found: list[tuple[str, str]] = []
    for owner in owners:
        other = state.players.get(owner)
        if other is None or owner == player_id:
            continue
        for tech_id in sorted(other.technologies):
            tech = registry.technologies.get(tech_id)
            if tech is None or tech.faction or technology.upgraded_base_type(tech):
                continue
            if tech_id in player.technologies or tech_id in player.purged_technologies:
                continue
            found.append((tech_id, owner))
    return found


def _inheritance_owners(state: GameState, player_id: str, planet: str) -> list[str]:
    """Owners of the foreign structures on ``planet`` (live - asked before Assimilate)."""
    return sorted(
        {
            owner
            for _bt, by_owner in _foreign_structures(state, player_id, planet).items()
            for owner in by_owner
        }
    )


def _inheritance_answer_owners(
    state: GameState, player_id: str, planet: str, ctx: Mapping[str, Any]
) -> list[str]:
    """Players whose technologies the clause may take, as the answer sees them.

    The live structures (also coexisting players' ones), the planet's previous controller and
    every player with units on the planet: a coexisting owner keeps its ground forces after
    Assimilate replaces the structures, so its technologies stay on the list.
    """
    system = system_of_planet_or_none(state, planet)
    owners = set(_inheritance_owners(state, player_id, planet))
    if isinstance(ctx.get("previous"), str):
        owners.add(str(ctx["previous"]))
    if system is not None:
        owners |= coexistence.players_on(system, planet)
    owners.discard(player_id)
    return sorted(owner for owner in owners if owner in state.players)


def _inheritance_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    player = state.players.get(player_id)
    registry = rules_hooks.bound_registry()
    planet = str(ctx.get("planet") or "")
    if player is None or registry is None or INHERITANCE not in player.technologies:
        return False
    if INHERITANCE in player.exhausted_technologies:
        return False
    invasion = state.invasion
    if invasion is None or invasion.attacker != player_id:
        return False
    owners = _inheritance_owners(state, player_id, planet)
    if not owners:
        return False
    # The offer must have an answer: some owner of the planet's structures (coexisting players
    # included) or its previous controller owns a non-faction technology the L1Z1X lacks.
    return bool(
        _inheritance_targets(
            state, registry, player_id,
            _inheritance_answer_owners(state, player_id, planet, ctx),
        )
    )


def inheritance_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    # The answer may come after Assimilate replaced the structures, so the form reads the owners
    # of the planet's foreign structures, its previous controller and the coexisting players.
    planet = str(ctx.get("planet") or "")
    owners = _inheritance_answer_owners(state, player_id, planet, ctx)
    options = []
    for tech_id, owner in _inheritance_targets(state, registry, player_id, owners):
        tech = registry.technologies.get(tech_id)
        options.append(
            oi.option(
                tech_id,
                f"{tech.name if tech is not None else tech_id} (from {owner})",
                ref=("tech", tech_id),
                meta={"owner": owner},
            )
        )
    return [oi.choice("technology", "Non-faction technology to gain", options)]


@on_event(
    GameEvent.PLANET_CONTROL_GAINED, Moment.WHEN, HookSource(SOURCE_TECHNOLOGY, INHERITANCE),
    optional=True, condition=_inheritance_ready, inputs=inheritance_inputs,
    covers=f"technologies:{INHERITANCE}", variant=_PAX_INHERITANCE,
    label="Inheritance Systems: gain a technology",
)
def inheritance_systems_pax_gain(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Inheritance Systems PAX: after an invasion in which you gained control of a planet that
    contains 1+ structures of another player, exhaust this card to gain 1 non-faction technology
    owned by that player.

    The window is ``Planet Control Gained`` / WHEN, i.e. before Assimilate replaces those
    structures (same event, AFTER).
    """
    registry = _registry()
    planet = str(ctx.get("planet") or "")
    tech_id = str(ctx.get("params", {}).get("technology") or "")
    owners = _inheritance_answer_owners(state, player_id, planet, ctx)
    if registry is None or tech_id not in {
        t for t, _owner in _inheritance_targets(state, registry, player_id, owners)
    }:
        raise ValueError("Choose a non-faction technology of that player.")
    exhaust.exhaust_technology(state, player_id, INHERITANCE)
    technology.grant_technology(state, player_id, tech_id)
    tech = registry.technologies.get(tech_id)
    ability_notes.note(
        state, player_id, f"technologies:{INHERITANCE}",
        f"gained {tech.name if tech is not None else tech_id}",
        planet=planet, victim=str(ctx.get("previous") or "") or None,
    )


# Super Dreadnought II: liczby z danych ``l1z1x_dreadnought2``; „cannot be destroyed by Direct Hit”
# czyta z tekstu danych ``reactions_combat._direct_hit_immune`` (jak Exotrireme II).
rules_hooks.declare_data_driven(f"technologies:{SUPER_DREADNOUGHT}")
rules_hooks.declare_data_driven("units:l1z1x_dreadnought2")
# PAX Super Dreadnought II: the same data (numbers, Direct Hit immunity) and the invasion clause.
rules_hooks.declare_data_driven("units:l1z1x_dreadnought2", variant=variants.BLACK_SPECTRUM)


# --------------------------------------------- Super Dreadnought II PAX (after an invasion)

_SDN2 = SUPER_DREADNOUGHT


def _sdn2_position(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx.get("position") or "")


def _sdn2_gained(state: GameState, player_id: str, position: str) -> set[str]:
    """Planets the player gained in THIS invasion (not the whole tactical action).

    The invasion is still open when ``INVASION/END`` fires, so its own results are the source:
    a ``captured`` planet whose previous owner was somebody else (or nobody) was gained here.
    """
    invasion = state.invasion
    if (
        invasion is None
        or invasion.position != position
        or invasion.attacker != player_id
    ):
        return set()
    return {
        str(result["planet"])
        for result in invasion.results
        if result.get("outcome") == "captured"
        and result.get("previousOwner") != player_id
        and result.get("planet")
    }


def _sdn2_dreadnoughts(state: GameState, player_id: str, position: str) -> int:
    system = state.systems.get(position)
    if system is None:
        return 0
    return int(system.space_units.get(player_id, {}).get("dreadnought", 0))


def _sdn2_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    player = state.players.get(player_id)
    registry = _registry()
    if player is None or _SDN2 not in player.technologies:
        return False
    if ctx.get("player") not in (None, player_id):
        return False
    position = _sdn2_position(state, player_id, ctx)
    gained = _sdn2_gained(state, player_id, position)
    if not gained or len(gained) < _sdn2_dreadnoughts(state, player_id, position):
        return False
    readyable = any(
        payment.can_ready_tech(state, registry, player_id, tech_id)
        for tech_id in player.exhausted_technologies
    )
    return readyable and command_tokens.can_spend_strategy_token(state, player_id)


def sdn2_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    player = state.players[player_id]
    techs = [
        tech_id
        for tech_id in sorted(player.exhausted_technologies)
        if payment.can_ready_tech(state, registry, player_id, tech_id)
    ]
    options = [
        oi.option(
            tech_id,
            registry.technologies[tech_id].name
            if tech_id in registry.technologies
            else tech_id,
            ref=("tech", tech_id),
        )
        for tech_id in techs
    ]
    inputs: list[dict[str, Any]] = [oi.choice(
        "technology", "Exhausted technology to ready", options,
    )]
    # A costly technology (PAX Hyper Metabolism) shows its payment only when chosen.
    blocks: dict[int, list[str]] = {}
    for tech_id in techs:
        cost = exhaust.ready_cost(state, player_id, tech_id)
        if cost:
            blocks.setdefault(cost, []).append(tech_id)
    for _cost, idents in sorted(blocks.items()):
        inputs += payment.ready_payment_inputs(
            state, registry, player_id, idents,
            when=oi.when_in("technology", *idents),
        )
    return inputs + command_tokens.strategy_token_input(state, player_id)


@on_event(
    GameEvent.INVASION, Moment.END, HookSource(SOURCE_TECHNOLOGY, _SDN2),
    optional=True, condition=_sdn2_ready, inputs=sdn2_inputs,
    covers=f"technologies:{_SDN2}", variant=variants.BLACK_SPECTRUM,
    label="Super-Dreadnought II: ready a technology",
)
def super_dreadnought_two(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Super Dreadnought II PAX: After an invasion in this system, if the number of planets you
    gained is equal to or greater than the number of your dreadnoughts in this system, you may
    spend 1 token from your strategy pool to ready 1 of your technologies.

    The window is the end of that invasion (``INVASION/END``); gained planets come from
    ``state.control_changes`` of the tactical action (T-0113 decision).
    """
    registry = _registry()
    player = state.players[player_id]
    params = ctx.get("params") or {}
    technology = str(params.get("technology") or "")
    if technology not in player.exhausted_technologies:
        raise ValueError("Choose 1 of your exhausted technologies.")
    command_tokens.spend_strategy_token(state, player_id, source=params.get("token_source"))
    cost = payment.pay_ready_cost(state, registry, player_id, params, technology)
    exhaust.ready_technology(state, player_id, technology, paid=cost)
    tech = registry.technologies.get(technology)
    name = tech.name if tech is not None else technology
    ability_notes.note(state, player_id, f"technologies:{_SDN2}", f"readied {name}")


# ------------------------------------------------------------------------ [0.0.1] (flagowiec)


@register(POINT_COMBAT_HITS_TO_NON_FIGHTERS, HookSource(SOURCE_UNIT, FLAGSHIP), HookKind.FORBID,
          covers=f"units:{FLAGSHIP}")
def flagship_hits(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> set[str]:
    """[0.0.1]: During a space combat, hits produced by this ship and by your dreadnoughts in this
    system must be assigned to non-fighter ships if able."""
    system = state.systems.get(str(ctx.get("position") or ""))
    if system is None or system.space_units.get(player_id, {}).get("flagship", 0) <= 0:
        return set()
    return set(_HERO_SHIPS)


# ---------------------------------------------------------------------- Annihilator (mech)


@register(POINT_BOMBARDMENT_GROUND_UNITS, HookSource(SOURCE_UNIT, MECH), HookKind.FORBID,
          covers=f"units:{MECH}")
def annihilator(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
    """Annihilator: While not participating in ground combat, this unit can use its BOMBARDMENT
    ability on planets in its system as if it were a ship (krok Bombardment: 1 planeta na
    jednostkę; Harrow: mechy spoza planety walki - F_lizix)."""
    return {"mech"}


# ------------------------------------------------------------------------------ I48S (agent)


def _infantry_zones(state: GameState, player_id: str, position: str) -> list[str]:
    system = state.systems.get(position)
    if system is None:
        return []
    zones = [_SPACE] if system.space_units.get(player_id, {}).get("infantry", 0) > 0 else []
    zones += [
        planet for planet, by_player in sorted(system.planet_units.items())
        if by_player.get(player_id, {}).get("infantry", 0) > 0
    ]
    return zones


def _agent_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    activator = str(ctx.get("player") or "")
    position = str(ctx.get("position") or "")
    return (
        activator in state.players
        and bool(_infantry_zones(state, activator, position))
        and board_reinforcements.can_place(state, activator, "mech")
        and leaders.is_ready(state, _registry(), player_id, AGENT)
    )


# Cooperative agent (RULES.md 54.15): helps "that player" - requested, not pushed.
cooperative.register_pull(f"leaders:{AGENT}")


@on_event(
    GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    optional=True, condition=_agent_ready, covers=f"leaders:{AGENT}",
    label="I48S: replace infantry with a mech",
)
def i48s(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """I48S: After a player activates a system: You may exhaust this card to allow that player to
    replace 1 of their infantry in the active system with 1 mech from their reinforcements.

    Piechota musi być w systemie w chwili aktywacji (F_lizix 1) - zapamiętane miejsca; wymianę
    wybiera aktywny gracz (osobna decyzja)."""
    activator = str(ctx.get("player") or "")
    position = str(ctx.get("position") or "")
    faction_components.pay_cost(state, _registry(), player_id, "leader", AGENT,
                                {"target": activator})
    effect = active_effects.add_effect(state, f"leaders:{AGENT}:swap", Duration.TURN,
                                       owner=activator)
    effect.data = {"position": position, "zones": _infantry_zones(state, activator, position)}
    faction_components.ability_used(state, player_id, AGENT_SWAP, activator)


def _swap(state: GameState, activator: str) -> Any:
    return next(
        (e for e in state.active_effects
         if e.key == f"leaders:{AGENT}:swap" and e.owner == activator),
        None,
    )


def agent_inputs(
    state: GameState, registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Piechota do wymiany (na mapie) albo rezygnacja; brak mecha w rezerwie - skąd go zdjąć."""
    effect = _swap(state, decider)
    if effect is None:
        return []
    position = str(effect.data["position"])
    live = set(_infantry_zones(state, decider, position))
    name = unit_name(state, registry, decider, "infantry")
    options = [
        oi.option(zone, name, meta=oi.unit_at(state, decider, "infantry", position=position,
                                              planet=None if zone == _SPACE else zone))
        for zone in effect.data["zones"] if zone in live
    ]
    options.append(oi.option(_NONE, "Keep the infantry"))
    inputs = [oi.choice("infantry", "Infantry to replace with a mech", options)]
    if board_reinforcements.needs_board_source(state, decider, "mech"):
        sources = _source_options(state, registry, decider, "mech")
        # Only after an infantry is picked: "Keep the infantry" needs no mech at all.
        inputs.append(oi.choice("source", "No mech left in reinforcements - take one from the "
                                "board", sources, when=oi.when_not_in("infantry", _NONE)))
    return inputs


def _activator_decides(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    where={"ability": AGENT_SWAP}, decide=True, decider=_activator_decides,
    inputs=agent_inputs, label="I48S: replace your infantry",
)
def i48s_swap(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Aktywny gracz wymienia 1 piechotę na mecha (mech zdjęty z planszy - nieuszkodzony, F_lizix
    2) albo zostawia piechotę."""
    if ctx.get("player") != player_id:
        return
    activator = str(ctx["target"])
    effect = _swap(state, activator)
    if effect is None:
        return
    params = ctx.get("params") or {}
    zone = str(params.get("infantry") or _NONE)
    active_effects.remove_effect(state, effect.id)
    if zone == _NONE:
        return
    position = str(effect.data["position"])
    if zone not in effect.data["zones"] or zone not in _infantry_zones(state, activator, position):
        raise ValueError("Choose your infantry that was in the active system when it was "
                         "activated.")
    system = state.systems[position]
    raw_source = params.get("source")
    source = str(raw_source) if raw_source else None
    unit_ops.remove_units(state, system, zone, activator, "infantry", 1, UnitCause.REMOVED)
    board_reinforcements.place_unit(state, system, zone, activator, "mech", source=source)
    ability_notes.note(state, activator, f"leaders:{AGENT}", "replaced 1 infantry with a mech")


# ---------------------------------------------------------------- I48S PAX (Bombardment) -------

_PAX_AGENT = f"leaders:{AGENT}:pax"
_PAX_AGENT_LABEL = "I48S: remove 2 infantry"


def _pax_agent_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """After a BOMBARDMENT roll destroyed ground forces in the invasion's system."""
    invasion = state.invasion
    if (
        invasion is None
        or invasion.phase is not InvasionPhase.BOMBARDMENT
        or not invasion.bombarded
        or str(ctx.get("position") or "") != invasion.position
        or str(ctx.get("zone") or "") == "space"
        or int(ctx.get("count") or 0) <= 0
    ):
        return False
    bombarding = invasion.attacker
    if bombarding not in state.players:
        return False
    if not leaders.is_ready(state, _registry(), player_id, AGENT):
        return False
    if not any(
        n >= 2 for n in _infantry_zones_count(state, bombarding, invasion.position).values()
    ):
        return False
    # One offer per BOMBARDMENT roll: later UNIT_DESTROYED events of the same assignment.
    return not any(offer.label == _PAX_AGENT_LABEL for offer in state.pending_offers)


def _infantry_zones_count(
    state: GameState, player_id: str, position: str
) -> dict[str, int]:
    """Infantry stacks of ``player_id`` in the system: zone (``space`` / planet) -> count."""
    system = state.systems.get(position)
    if system is None:
        return {}
    found = {
        _SPACE: int(system.space_units.get(player_id, {}).get("infantry", 0)),
    }
    for planet, by_player in system.planet_units.items():
        found[planet] = int(by_player.get(player_id, {}).get("infantry", 0))
    return {zone: count for zone, count in found.items() if count > 0}


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    optional=True, condition=_pax_agent_ready, covers=f"leaders:{AGENT}",
    variant=variants.BLACK_SPECTRUM, label=_PAX_AGENT_LABEL,
)
def i48s_pax(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """I48S PAX: After a player's BOMBARDMENT roll destroys 1 or more ground forces: You may
    exhaust this card to allow that player to remove 2 of their infantry in the active system. If
    they do, they place 1 command token from their reinforcements in their strategy pool."""
    invasion = state.invasion
    if invasion is None:
        return
    bombarding = invasion.attacker
    faction_components.pay_cost(state, _registry(), player_id, "leader", AGENT,
                                {"target": bombarding})
    active_effects.add_effect(
        state, _PAX_AGENT, Duration.INVASION, owner=bombarding,
        data={"position": invasion.position},
    )
    faction_components.ability_used(state, player_id, _PAX_AGENT, bombarding)


def _pax_agent_decides(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


def _pax_agent_inputs(
    state: GameState, _registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    position = str(
        next(
            (
                effect.data.get("position", "")
                for effect in state.active_effects
                if effect.key == _PAX_AGENT and effect.owner == decider
            ),
            "",
        )
    )
    options = [
        oi.option(zone, "Space area" if zone == _SPACE else f"Planet {zone}")
        for zone, count in sorted(_infantry_zones_count(state, decider, position).items())
        if count >= 2
    ]
    options.append(oi.option(_NONE, "Keep the infantry"))
    inputs: list[dict[str, Any]] = [
        oi.choice("zone", "Infantry to remove (2 from one area)", options, always=True)
    ]
    if command_tokens.reinforcements(state, decider) < 1:
        # R_command_tokens: no token in reinforcements -> take one from a pool on the sheet.
        sources = [
            oi.option(pool, f"{pool.title()} pool")
            for pool in command_tokens.POOLS
            if _pool_tokens(state, decider, pool) > 0
        ]
        if sources:
            inputs.append(oi.choice("source", "Command token taken from", sources,
                                    when=oi.when_not_in("zone", _NONE)))
    return inputs


def _pool_tokens(state: GameState, player_id: str, pool: str) -> int:
    player = state.players[player_id]
    return int(getattr(player, f"{pool}_cc"))


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT),
    where={"ability": _PAX_AGENT}, decide=True, decider=_pax_agent_decides,
    inputs=_pax_agent_inputs, covers=f"leaders:{AGENT}", variant=variants.BLACK_SPECTRUM,
    label="I48S: remove your infantry",
)
def i48s_pax_remove(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The bombarding player removes 2 infantry from one area or keeps them.

    The PAX text says "2 of their infantry in the active system"; a split between areas is not
    offered (one area must hold both) - recorded in the ticket's Decisions for review."""
    if ctx.get("player") != player_id:
        return
    bombarding = str(ctx["target"])
    position = ""
    for effect in list(state.active_effects):
        if effect.key == _PAX_AGENT and effect.owner == bombarding:
            position = str(effect.data.get("position", ""))
            active_effects.remove_effect(state, effect.id)
            break
    if not position:
        return
    zone = str((ctx.get("params") or {}).get("zone") or _NONE)
    if zone == _NONE:
        return
    system = state.systems.get(position)
    if system is None or _infantry_zones_count(state, bombarding, position).get(zone, 0) < 2:
        raise ValueError("Choose an area with at least 2 of that player's infantry.")
    unit_ops.remove_units(
        state, system, zone, bombarding, "infantry", 2, UnitCause.REMOVED
    )
    if command_tokens.reinforcements(state, bombarding) > 0:
        command_tokens.gain_from_reinforcements(state, bombarding, {"strategic": 1})
    else:
        source = str((ctx.get("params") or {}).get("source") or "")
        if source not in command_tokens.POOLS or _pool_tokens(state, bombarding, source) < 1:
            raise ValueError("Choose a pool with a command token.")
        command_tokens.spend_from_pool(state, bombarding, source)
        command_tokens.add_to_pool(state, bombarding, "strategic", 1)
    ability_notes.note(
        state, bombarding, f"leaders:{AGENT}",
        "removed 2 infantry and gained 1 strategy token",
    )


# -------------------------------------------------------------------------- 2RAM (commander)


@leaders.register_unlock(COMMANDER)
def _commander_unlocked(state: GameState, _registry_: StaticDataRegistry, player_id: str) -> bool:
    """Unlock: Have 4 dreadnoughts on the game board."""
    total = sum(
        system.space_units.get(player_id, {}).get("dreadnought", 0)
        for system in state.systems.values()
    )
    return total >= _COMMANDER_DREADNOUGHTS


@leaders.register_unlock(COMMANDER, variant=variants.BLACK_SPECTRUM)
def _commander_unlocked_pax(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> bool:
    """PAX 2RAM unlock: Have dreadnoughts in 4 systems (not 4 dreadnoughts on the board)."""
    return sum(
        1
        for system in state.systems.values()
        if system.space_units.get(player_id, {}).get("dreadnought", 0) > 0
    ) >= _COMMANDER_DREADNOUGHTS


@register(POINT_BOMBARDMENT_IGNORES_SHIELD, HookSource(SOURCE_LEADER, COMMANDER),
          HookKind.PERMIT, covers=f"leaders:{COMMANDER}")
def two_ram(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """2RAM: At any time: Units that have PLANETARY SHIELD do not prevent you from using
    BOMBARDMENT (jednostki nadal mają tarczę - Magen Defense Grid działa, F_lizix)."""
    return True


# PAX 2RAM: "Game effects cannot prevent you from using BOMBARDMENT" plus the combat dice clause.

_PAX_COMMANDER_DICE = f"leaders:{COMMANDER}:pax_dice"


@register(POINT_BOMBARDMENT_IGNORES_SHIELD, HookSource(SOURCE_LEADER, COMMANDER),
          HookKind.PERMIT, covers=f"leaders:{COMMANDER}", variant=variants.BLACK_SPECTRUM)
def two_ram_pax_shield(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """PAX 2RAM: PLANETARY SHIELD does not prevent this player's BOMBARDMENT."""
    return True


@register(POINT_BOMBARDMENT_PREVENTION_IMMUNE, HookSource(SOURCE_LEADER, COMMANDER),
          HookKind.PERMIT, covers=f"leaders:{COMMANDER}", variant=variants.BLACK_SPECTRUM)
def two_ram_pax_prevention(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """PAX 2RAM: game effects (laws, an Entropic Scar, Quietus) cannot prevent BOMBARDMENT."""
    return True


def _pax_two_ram_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if ctx.get("kind") != "space":
        return False
    position = str(ctx.get("position") or "")
    system = state.systems.get(position)
    if system is None:
        return False
    dreadnoughts = int(system.space_units.get(player_id, {}).get("dreadnought", 0))
    if dreadnoughts <= 0:
        return False
    planets = planets_of_system(state, _registry(), position)
    return len(planets) >= dreadnoughts


@on_event(
    GameEvent.COMBAT, Moment.START, HookSource(SOURCE_LEADER, COMMANDER),
    optional=True, condition=_pax_two_ram_ready, covers=f"leaders:{COMMANDER}",
    variant=variants.BLACK_SPECTRUM, label="2RAM: dreadnought bonus",
)
def two_ram_pax_dice(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """PAX 2RAM: At the start of a space combat, if the number of planets in the active system is
    equal to or greater than your dreadnoughts there, choose 1 of them to roll 1 additional die and
    apply +1 to its roll results during this combat."""
    active_effects.add_effect(
        state, _PAX_COMMANDER_DICE, Duration.COMBAT, owner=player_id,
        data={"base_type": "dreadnought"},
    )


@register(POINT_COMBAT_CHAMPION, HookSource(SOURCE_EFFECT, _PAX_COMMANDER_DICE),
          HookKind.FORBID, covers=f"leaders:{COMMANDER}", variant=variants.BLACK_SPECTRUM)
def _pax_two_ram_champion(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> set[str]:
    """PAX 2RAM: one of the dreadnoughts rolls 1 additional die and applies +1 to its results.
    The champion format lets the EXTRA die also get the +1 (``_dice_bonus``)."""
    if (
        ctx.get("kind") != "space"
        or ctx.get("base_type") != "dreadnought"
        or not active_effects.has_effect(state, player_id, _PAX_COMMANDER_DICE)
    ):
        return set()
    player = state.players[player_id]
    unit = player_variant(_registry(), player, "dreadnought")
    if unit is None or unit.combat_hits_on is None:
        return set()
    hits_on = int(unit.combat_hits_on) - 1
    dice = int(unit.combat_die_count or 1) + 1
    return {f"dreadnought|{hits_on}|{dice}||0|2RAM"}


# ------------------------------------------------- The Helmsman — Dark Space Navigation (hero)


def hero_destinations(state: GameState, player_id: str) -> list[str]:
    """Systems without other players' ships; never a supernova and an asteroid field only with
    Antimass Deflectors (F_lizix 5, 5.2) - unless the player ignores anomaly effects on movement
    (Circlet of the Void: supernova allowed, F_lizix 5.1). Nebula allowed (R_nebula notes/2)."""
    grid = grid_from_state(state, _registry())
    ignores = _ignores_anomalies(state, player_id)
    has_antimass = ignores or _ANTIMASS in state.players[player_id].technologies
    found: list[str] = []
    for position, system in sorted(state.systems.items()):
        if any(o != player_id and any(n > 0 and is_space_unit(bt) for bt, n in u.items())
               for o, u in system.space_units.items()):
            continue
        anomalies = grid.anomalies_at(position)
        if not ignores and any(a in anomalies for a in _NO_ENTRY):
            continue
        if _ASTEROID in anomalies and not has_antimass:
            continue
        found.append(position)
    return found


def _hero_sources(state: GameState, player_id: str) -> list[str]:
    return sorted(
        pos for pos, system in state.systems.items()
        if any(system.space_units.get(player_id, {}).get(bt, 0) > 0 for bt in _HERO_SHIPS)
    )


@register_effect_inputs(f"leaders:{HERO}")
def hero_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    return direct_move.move_inputs(
        state, registry, player_id, _hero_sources(state, player_id),
        hero_destinations(state, player_id), only=(*_HERO_SHIPS, *_HERO_CARGO),
    )


@register_effect(f"leaders:{HERO}")
def dark_space_navigation(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """The Helmsman — Dark Space Navigation: ACTION: Choose 1 system that does not contain other
    players' ships; you may move your flagship and any number of your dreadnoughts from other
    systems into the chosen system. Then, purge this card.

    F_lizix: ruch prosto do celu, także z systemów z żetonem L1Z1X (1); ładunek tylko z systemu
    źródłowego (3) - także z systemu z żetonem (ruling FAQ 2.2); rzut szczeliny (4); Nexus
    aktywuje się sam (6). Myśliwce i siły naziemne lecą tylko z flagowcem / pancernikiem."""
    moves = direct_move.parse_moves(params)
    if len(moves) != 1:
        raise ValueError("Choose exactly 1 system and move your flagship or dreadnoughts there.")
    dest = next(iter(moves))
    if dest not in hero_destinations(state, player_id):
        raise ValueError("Choose a system that does not contain other players' ships.")
    if any(bt not in (*_HERO_SHIPS, *_HERO_CARGO) for by in moves[dest].values() for bt in by):
        raise ValueError("Only your flagship, dreadnoughts and the units they transport move.")
    # Public facts of the hero entry (RULES.md 64.4): the ships that really ARRIVED, flagship first
    # (a gravity-rift loss never arrived), the same before/after diff as Helix. The mark draws those
    # sprites, never the ones already standing in the chosen system.
    before = dict(state.systems[dest].space_units.get(player_id, {}))
    direct_move.apply_moves(state, registry, player_id, moves, fighters_free=False,
                            carriers=_HERO_SHIPS)
    now = state.systems[dest].space_units.get(player_id, {})
    ships = {
        bt: now.get(bt, 0) - before.get(bt, 0) for bt in _HERO_SHIPS
        if now.get(bt, 0) > before.get(bt, 0)
    }
    if ships:
        active_effects.add_effect(
            state, f"leaders:{HERO}:warp", Duration.TURN, owner=player_id,
            data={"hero_ships": ships, "silent": True},
        )


# ---------------------------------------------------------- Cybernetic Enhancements (notka)


@window_provider
def status_gain_tokens(state: GameState) -> list[OpenWindow]:
    """Okno „When you gain command tokens during the status phase” (ogólne): krok REDISTRIBUTE,
    gracz zdobył żetony w kroku 5 i jeszcze nie zatwierdził ich rozdziału."""
    status = state.status
    if state.phase is not Phase.STATUS or status is None:
        return []
    if status.step is not StatusStep.REDISTRIBUTE:
        return []
    return [
        OpenWindow(GameEvent.STATUS_STEP, Moment.WHEN,
                   {"step": "gain_command_tokens", "player": pid})
        for pid in sorted(state.players) if pid not in status.done
    ]


@register_effect(f"promissory_notes:{CYBERNETIC}")
def cybernetic_enhancements(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Cybernetic Enhancements: When you gain command tokens during the status phase: Gain 1
    additional command token. Then, return this card to the L1Z1X player (zwrot -
    ``promissory_play``). Żeton z rezerwy trafia do nieprzydzielonych (pusta rezerwa - nic)."""
    from src.core import command_tokens  # lokalnie: lekki moduł, bez cyklu

    status = state.status
    if status is None or status.step is not StatusStep.REDISTRIBUTE or player_id in status.done:
        raise ValueError("Play this card while you distribute the command tokens you gained.")
    if state.players[player_id].cc_reinf <= 0:
        return
    command_tokens.take_from_reinforcements(state, player_id, 1)
    status.unassigned_cc[player_id] = status.unassigned_cc.get(player_id, 0) + 1


# --------------------------------------------------------------- Fealty Uplink (przełom)


def _will_explore(state: GameState, ctx: Mapping[str, Any]) -> bool:
    """Planeta bez poprzedniego kontrolera, zaraz eksplorowana (Establish Control inwazji)."""
    inv = state.invasion
    return (
        ctx.get("previous") is None
        and inv is not None
        and inv.phase is InvasionPhase.ESTABLISH
        and exploration.explorable(_registry(), str(ctx.get("planet")), state)
    )


def uplink_inputs(
    state: GameState, _registry_: Any, _player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """F_lizix 1: przy planecie niczyjej - piechota przed albo po eksploracji (wybór gracza)."""
    if not _will_explore(state, ctx):
        return []
    return [oi.choice("when", "Place the infantry", [
        oi.option(_NOW, "Before exploring the planet"),
        oi.option(_AFTER, "After exploring the planet"),
    ])]


def _place_uplink(state: GameState, player_id: str, planet: str, position: str) -> int:
    count = influence_of(state, _registry(), planet)
    system = state.systems.get(position)
    if count > 0 and system is not None:
        unit_ops.place_units(state, system, planet, player_id, "infantry", count,
                             UnitCause.PLACED)
        ability_notes.note(state, player_id, f"breakthroughs:{BREAKTHROUGH}",
                           f"placed {count} infantry")
    return count


@on_event(
    GameEvent.PLANET_CONTROL_GAINED, Moment.AFTER, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH),
    decide=True, condition=_own_event, inputs=uplink_inputs,
    covers=f"breakthroughs:{BREAKTHROUGH}", label="Fealty Uplink",
)
def fealty_uplink(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Fealty Uplink: When you gain control of a planet, place infantry from your reinforcements
    equal to that planet's influence value on that planet (obowiązkowo - F_lizix 2)."""
    planet = str(ctx.get("planet"))
    position = str(ctx.get("position") or "")
    if (ctx.get("params") or {}).get("when") == _AFTER:
        effect = active_effects.add_effect(state, UPLINK_LATER, Duration.TACTICAL_ACTION,
                                           owner=player_id)
        effect.data = {"planet": planet, "position": position,
                       triggers.NOTED_LATER: f"breakthroughs:{BREAKTHROUGH}"}
        return
    _place_uplink(state, player_id, planet, position)


def _uplink_effects(state: GameState, player_id: str, planet: Any) -> list[Any]:
    return [
        e for e in state.active_effects
        if e.key == UPLINK_LATER and e.owner == player_id and e.data.get("planet") == planet
    ]


def _uplink_waiting(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return bool(_uplink_effects(state, player_id, ctx.get("planet")))


@on_event(
    GameEvent.PLANET_EXPLORED, Moment.AFTER, HookSource(SOURCE_EFFECT, UPLINK_LATER),
    condition=_uplink_waiting, label="Fealty Uplink: place infantry",
)
def fealty_uplink_after(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Piechota Fealty Uplink postawiona po eksploracji planety (wybór gracza, F_lizix 1)."""
    planet = str(ctx.get("planet"))
    for effect in _uplink_effects(state, player_id, planet):
        active_effects.remove_effect(state, effect.id)
        _place_uplink(state, player_id, planet, str(effect.data.get("position") or ""))


# F_lizix fealty-uplink/1: the player chooses to place the infantry before or after exploring,
# so the "after you gain control" offer is answerable while the planet is still being explored
# (R_exploration notes 1 would otherwise refuse every answer). Fuzz combat seeds 201/211/215.
triggers.allow_before_exploration(f"breakthroughs:{BREAKTHROUGH}")
