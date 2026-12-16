"""Sprawdzanie celów (objectives): postęp gracza względem wymagań karty (RULES.md 41.4).

Port logiki AsyncTI4 ``ListPlayerInfoService.getPlayerProgressOnObjective`` /
``getObjectiveThreshold`` na nasz ``GameState`` + ``HexGrid`` + ``StaticDataRegistry``.
Czyste funkcje (bez mutacji). Wynik ``progress`` to liczba porównywana z ``threshold``;
cel jest spełniony, gdy ``progress >= threshold``.

``progress`` zwraca ``None``, gdy stan gry NIE modeluje potrzebnych danych (załączniki
planet, fragmenty reliktów, prawa w grze) — wtedy cel jest „do ręcznego potwierdzenia"
i silnik go nie blokuje (⚠ ZAŁOŻENIE, RULES.md 41.4).

Cele „wydaj X" (Spend…) sprawdzają, czy gracz MA wystarczająco zasobów; samo wydanie
robi ``objective_payment`` przy zdobywaniu celu.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import lru_cache

from src.core import (
    card_amounts,
    coexistence,
    command_tokens,
    payment,
    production,
    ship_roles,
    technology,
    variants,
)
from src.core.components import ComponentCategory
from src.core.faction_setup import OFF_BOARD_HOME
from src.core.fracture import is_fracture_position
from src.core.game_state import GameState, PlayerState, SystemState
from src.core.hex_grid import HexGrid
from src.core.legendary_planets import MECATOL_PLANETS
from src.core.neighbors import neighbors_by_player
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.planet_stats import (
    EffectivePlanets,
    PlanetLookup,
    effective_planets,
    is_legendary,
    is_space_station,
    planet_stats,
)
from src.core.planet_stats import (
    traits as planet_traits_with_attachments,
)
from src.core.registry import StaticDataRegistry
from src.core.system_planets import planets_of_system
from src.core.unit_catalog import (
    PLACEMENT_BY_BASE_TYPE,
    is_space_dock,
    space_dock_base_types,
)

# Thresholds from AsyncTI4 (``getObjectiveThreshold``); they match the card texts.
# The text-amount family (``card_amounts.TEXT_AMOUNT_OBJECTIVES``) is NOT here: its threshold is
# read from the card text, so a PAX number applies in every mechanism. The table stays for every
# other objective until P3 - a number in the text is not always the threshold (``command_armada``
# says "8 or more" and its digits sum to 9, not 8).
THRESHOLDS: dict[str, int] = {
    # etap I
    "push_boundaries": 2, "outer_rim": 3, "revolutionize": 3,
    "deep_space": 3, "research_outposts": 3, "infrastructure": 3,
    "make_history": 2, "corner": 4, "become_legend": 4, "master_science": 4,
    "build_defenses": 4, "develop": 2, "diversify": 2,
    "command_armada": 8, "expand_borders": 6, "intimidate": 2,
    "lost_outposts": 2, "engineer_marvel": 1, "raise_fleet": 5,
    # etap II
    "conquer": 1, "brain_trust": 5,
    "subdue": 11, "unify_colonies": 6,
    "supremacy": 1, "massive_cities": 7, "control_borderlands": 5,
    "vast_territories": 5, "protect_border": 5, "distant_lands": 2,
    # tajne (faza statusu)
    "pem": 8, "sai": 1, "syc": 1, "sb": 1, "otf": 9, "mtm": 4, "hrm": 12, "eh": 12,
    "dp": 3, "dhw": 2, "dfat": 1, "te": 1, "ose": 3, "mrm": 4, "mlp": 4, "mp": 4,
    "lsc": 3, "fwm": 3, "fsn": 5, "gamf": 5, "ans": 2, "btgk": 2, "ctr": 6, "csl": 1,
    "eap": 4, "faa": 4,
}

_MAIN_TECH_COLORS = ("BIOTIC", "PROPULSION", "CYBERNETIC", "WARFARE")
_STRUCTURES = ("spacedock", "pds")
_GROUND = ("infantry", "mech")
_TRAITS = ("CULTURAL", "HAZARDOUS", "INDUSTRIAL")
# Cele, w których wydaje się żetony/zasoby (patrz ``objective_payment``).
SPEND_OBJECTIVES = frozenset({
    "trade_routes", "centralize_trade", "lead", "galvanize", "monument", "golden_age",
    "sway_council", "manipulate_law", "amass_wealth", "vast_reserves", "fsn", "dhw",
})


# --- The objective gate (R67 §67.8 point 7) --------------------------------------------------
# One declaration per ``(variant, "<category>:<id>")``: the logic that REPLACES the official
# evaluator/threshold/payment for that objective. A replaced objective with no declaration is
# inert: no progress bar, no score (422), no payment, no event offer, no bot value. Official
# games never read this table (``variants.official_active``). This mirrors
# ``rules_hooks._VARIANT_EFFECTS`` for components that are not hooks.

ObjectiveProgressFn = Callable[["View"], int]
ObjectiveThresholdFn = Callable[[GameState, StaticDataRegistry], int]


@dataclass(frozen=True)
class ObjectiveLogic:
    """The behaviour of one objective version in the active content set.

    ``progress`` is the board evaluator (``None`` for an event objective, which records claims
    through ``objective_events`` instead). ``threshold`` is the numeric goal. ``spend_kind`` is
    the payment kind; ``keeps_official_spend`` reuses the official kind when a variant only
    changes a number. ``logic_for(...) is None`` means "not coded for this content set" - it is
    distinct from an official objective whose ``progress`` is ``None`` ("operator confirms").
    """

    progress: ObjectiveProgressFn | None
    threshold: ObjectiveThresholdFn
    spend_kind: str | None = None
    keeps_official_spend: bool = False


_VARIANT_OBJECTIVES: dict[tuple[str, str], ObjectiveLogic] = {}


def declare_variant_objective(
    variant: str, component_key: str, logic: ObjectiveLogic
) -> None:
    """Declare the logic of one replaced objective (P3 stage tickets call this per card)."""
    if (variant, component_key) in _VARIANT_OBJECTIVES:
        raise ValueError(f"Variant {variant!r} objective already declared for {component_key}.")
    _VARIANT_OBJECTIVES[(variant, component_key)] = logic


def variant_objective_registered(component_key: str, variant: str | None = None) -> bool:
    """Is a variant objective declaration registered for ``component_key``? (guard/report).

    Read-only: the T-0092 numbers-only family is a declaration by RULE (official evaluator +
    card-text amount), derived from ``card_amounts.TEXT_AMOUNT_OBJECTIVES`` instead of being
    written into the table on first read.
    """
    if variant is not None and (variant, component_key) in _VARIANT_OBJECTIVES:
        return True
    if variant is None and any(key == component_key for _, key in _VARIANT_OBJECTIVES):
        return True
    category, _, objective_id = component_key.partition(":")
    return (
        category == ComponentCategory.PUBLIC_OBJECTIVE.value
        and objective_id in card_amounts.TEXT_AMOUNT_OBJECTIVES
    )


def _numbers_only_logic(objective_id: str) -> ObjectiveLogic:
    """The T-0092 family: official evaluator + amount read from the active card text."""
    def progress_fn(view: View) -> int:
        return _PROGRESS[objective_id](view)

    def threshold_fn(
        _state: GameState, registry: StaticDataRegistry
    ) -> int:
        return card_amounts.threshold_from_text(registry, objective_id)

    return ObjectiveLogic(
        progress=progress_fn, threshold=threshold_fn, keeps_official_spend=True
    )


def numbers_only_logic_for(
    registry: StaticDataRegistry, component_key: str
) -> ObjectiveLogic | None:
    """The T-0092 family logic for ``component_key`` (derived, never written to the table)."""
    if registry.variant_replaced.get(component_key) is None:
        return None
    category, _, objective_id = component_key.partition(":")
    if category != ComponentCategory.PUBLIC_OBJECTIVE.value:
        return None
    if objective_id not in card_amounts.TEXT_AMOUNT_OBJECTIVES:
        return None
    return _numbers_only_logic(objective_id)


def declare_numbers_only_objective(
    registry: StaticDataRegistry, component_key: str
) -> None:
    """Register the T-0092 numbers-only logic for the variant source this registry uses.

    Optional explicit seeding: ``logic_for`` and ``variant_objective_registered`` derive the
    same logic from ``card_amounts.TEXT_AMOUNT_OBJECTIVES`` without mutating the table, so a
    read never changes state (T-0098 review finding 4). The source comes from the content-set
    data (``registry.variant_replaced``), never a literal.
    """
    variant = registry.variant_replaced.get(component_key)
    if variant is None or (variant, component_key) in _VARIANT_OBJECTIVES:
        return
    category, _, objective_id = component_key.partition(":")
    if category != ComponentCategory.PUBLIC_OBJECTIVE.value:
        return
    if objective_id not in card_amounts.TEXT_AMOUNT_OBJECTIVES:
        return
    _VARIANT_OBJECTIVES[(variant, component_key)] = _numbers_only_logic(objective_id)


def _combined_logic(official: ObjectiveLogic, delta: ObjectiveLogic) -> ObjectiveLogic:
    """Official logic + declared delta (``inherit_official``): both run (R67 §67.8).

    Mirrors ``rules_hooks.inherits_official``: the official entry stays in play and the variant
    declaration is a DELTA on top of it. Progress counts and thresholds add; a declared spend
    kind overrides the official one only when the declaration sets one.
    """
    def progress(view: View) -> int:
        base = official.progress(view) if official.progress is not None else 0
        extra = delta.progress(view) if delta.progress is not None else 0
        return base + extra

    def threshold(state: GameState, registry: StaticDataRegistry) -> int:
        return official.threshold(state, registry) + delta.threshold(state, registry)

    return ObjectiveLogic(
        progress=progress,
        threshold=threshold,
        spend_kind=delta.spend_kind,
        keeps_official_spend=delta.keeps_official_spend or official.keeps_official_spend,
    )


def _objective_key(registry: StaticDataRegistry, objective_id: str) -> str | None:
    for category in (ComponentCategory.PUBLIC_OBJECTIVE, ComponentCategory.SECRET_OBJECTIVE):
        if registry.catalog.get(category, objective_id) is not None:
            return f"{category.value}:{objective_id}"
    return None


def _active_player_ids(state: GameState) -> list[str]:
    """Seated players still in the game (R_elimination: an eliminated player is not one)."""
    eliminated = {player.player_id for player in state.eliminated_players}
    return [player_id for player_id in state.players if player_id not in eliminated]


def _foster_cohesion_threshold(state: GameState, _registry: StaticDataRegistry) -> int:
    """Foster Cohesion: "all other players", i.e. one per other player still in the game."""
    return max(len(_active_player_ids(state)) - 1, 1)


def _official_threshold(
    objective_id: str, state: GameState, registry: StaticDataRegistry
) -> int:
    if objective_id in card_amounts.TEXT_AMOUNT_OBJECTIVES:
        return card_amounts.threshold_from_text(registry, objective_id)
    if objective_id == "fc":
        return _foster_cohesion_threshold(state, registry)
    return THRESHOLDS.get(objective_id, 0)


def _official_logic(objective_id: str) -> ObjectiveLogic:
    return ObjectiveLogic(
        progress=_PROGRESS.get(objective_id),
        threshold=lambda state, registry: _official_threshold(objective_id, state, registry),
        keeps_official_spend=True,
    )


def logic_for(registry: StaticDataRegistry, objective_id: str) -> ObjectiveLogic | None:
    """The objective's ACTIVE logic, or ``None`` when a replaced objective is not coded.

    The official table is ignored when the content set replaced the card in place; only a
    variant declaration (or ``inherit_official``) provides logic then (R67 §67.8 point 7).
    With ``inherit_official`` the official logic stays and the declaration is a delta. A
    variant's OWN objective (no official counterpart) needs a declaration just the same.
    """
    key = _objective_key(registry, objective_id)
    if key is None:
        return _official_logic(objective_id)
    entry = registry.variant_entries.get(key)
    if entry is None:
        return _official_logic(objective_id)  # a pure official card
    replaced = registry.variant_replaced.get(key)
    if replaced is None:
        # Own id of a content set: no official logic exists to fall back to.
        source = entry.get("variantSource") or entry.get("source")
        return _VARIANT_OBJECTIVES.get((str(source), key)) if isinstance(source, str) else None
    declare = _VARIANT_OBJECTIVES.get((replaced, key))
    delta = declare if declare is not None else numbers_only_logic_for(registry, key)
    if variants.official_active(registry, key):  # inherit_official keeps the official logic
        official = _official_logic(objective_id)
        return _combined_logic(official, delta) if delta is not None else official
    return delta


def is_coded(registry: StaticDataRegistry, objective_id: str) -> bool:
    """False = inert: the content set replaced the objective and declared no logic for it."""
    return logic_for(registry, objective_id) is not None


def threshold(objective_id: str, state: GameState, registry: StaticDataRegistry) -> int:
    """Próg celu (0 = nieznany cel albo cel niezakodowany dla tego zestawu treści)."""
    logic = logic_for(registry, objective_id)
    if logic is None:
        return 0
    return logic.threshold(state, registry)


# --- Widok pomocniczy ----------------------------------------------------------------------


@dataclass
class View:
    state: GameState
    registry: StaticDataRegistry
    grid: HexGrid
    pid: str
    # A SECRET objective is checked: Captain Aroz' planets count as controlled (RULES.md 62.30).
    secret: bool = False
    player: PlayerState = field(init=False)
    homes: dict[str, str] = field(init=False)  # player_id -> pozycja systemu domowego
    # Planety punktowane (bez stacji kosmicznych): kontrolowane + te, na których gracz koegzystuje
    # (R_coexistence 17: koegzystujący uważa planetę za kontrolowaną przy punktowaniu celów).
    owned: list[str] = field(init=False)
    controlled: list[str] = field(init=False)  # tylko kontrolowane (wydawanie - cele „Spend…”)
    planet_pos: dict[str, str] = field(init=False)

    def payable_trade_goods(self) -> int:
        """Trade goods for "Spend..." objectives, with commodities the player may opt in to spend
        as trade goods (the payment itself asks - RULES.md 62.25)."""
        from src.core import economy  # local: avoids an import cycle

        return economy.affordable_trade_goods(self.state, self.pid)

    def __post_init__(self) -> None:
        self.player = self.state.players[self.pid]
        from src.core import board_graph  # lokalnie: lekki moduł, unikamy cyklu

        # The Creuss Gate is NOT a home system - the Creuss tile is (C_objectives
        # control-the-borderlands 4); ``home_positions_by_player`` is the single rule.
        self.homes = {
            pid: positions[0]
            for pid, positions in board_graph.home_positions_by_player(
                self.state, self.registry
            ).items()
            if positions
        }
        # R_elimination (Notes): dom wyeliminowanego gracza nadal jest systemem domowym.
        for eliminated in self.state.eliminated_players:
            faction = self.registry.factions.get(eliminated.faction or "")
            home_id = (
                OFF_BOARD_HOME.get(faction.id, faction.home_system or "") if faction else ""
            )
            found = [p for p, s in self.state.systems.items() if home_id and s.system_id == home_id]
            position = found[0] if found else eliminated.home_position
            if position:
                self.homes[eliminated.player_id] = position
        self.planet_pos = {}
        self.owned = []
        self.controlled = []
        for position, system in self.state.systems.items():
            for planet_id, owner in system.planet_owners.items():
                self.planet_pos[planet_id] = position
                if not self._counts_as_planet(planet_id):
                    continue
                if owner == self.pid:
                    self.controlled.append(planet_id)
                    self.owned.append(planet_id)
                elif coexistence.is_coexisting(self.state, position, planet_id, self.pid):
                    self.owned.append(planet_id)
        if self.secret:
            # Captain Aroz: planets treated as controlled - only for scoring secret objectives
            # (F_firmament captain-aroz 1-3; the real controller still counts them too).
            from src.core import rules_hooks  # local: a light module, avoids a cycle

            extra = rules_hooks.forbidden(
                rules_hooks.POINT_OBJECTIVES_SECRET_PLANETS, self.state, self.pid
            )
            for planet_id in sorted(extra):
                if planet_id in self.planet_pos and planet_id not in self.owned and (
                    self._counts_as_planet(planet_id)
                ):
                    self.owned.append(planet_id)
        # Planet cards outside any system (Custodia Vigilia - F_keleres custodia-vigilia 5).
        for planet_id, owner in self.state.offboard_planets.items():
            if owner == self.pid and self._counts_as_planet(planet_id):
                self.controlled.append(planet_id)
                self.owned.append(planet_id)

    def _counts_as_planet(self, planet_id: str) -> bool:
        # R_space_stations: space stations are not planets for objectives. The shared predicate
        # covers both data shapes: ``planet_type`` (PoK) and ``planet_types`` (Thunder's Edge).
        return not is_space_station(self.registry, planet_id)

    # -- mapa --
    def my_home(self) -> str | None:
        return self.homes.get(self.pid)

    def other_homes(self) -> list[str]:
        return [pos for pid, pos in self.homes.items() if pid != self.pid]

    def all_homes(self) -> set[str]:
        return set(self.homes.values())

    def planets_of_system(self, position: str) -> list[str]:
        return planets_of_system(self.state, self.registry, position)

    def mecatol(self) -> str | None:
        for position in self.state.systems:
            for planet_id in self.planets_of_system(position):
                if planet_id in MECATOL_PLANETS:  # base 18 / Thunder's Edge 112
                    return position
        return None

    def wormholes(self, position: str) -> set[str]:
        system = self.state.systems.get(position)
        definition = self.registry.systems.get(system.system_id) if system else None
        from src.core import board_graph  # lokalnie: lekki moduł, unikamy cyklu

        found = {w.upper() for w in definition.wormholes} if definition else set()
        # Żetony wormhole z kart (np. Gamma Wormhole z eksploracji) liczą się jak wbudowane; tak
        # samo wormhole jednostek (Hil Colish, RULES.md 62.19).
        found |= set(board_graph.unit_wormholes(self.state).get(position, []))
        return found | {w.upper() for w in system.token_wormholes()} if system else found

    def is_anomaly(self, position: str) -> bool:
        return bool(self.grid.anomalies_at(position))

    # -- jednostki --
    def units_in(self, position: str, pid: str | None = None) -> int:
        system = self.state.systems.get(position)
        return _unit_total(system, pid or self.pid) if system else 0

    def ships(self, position: str, pid: str | None = None) -> dict[str, int]:
        """Ships ``{base type: count}`` in the system - ONLY ships: ground forces carried in the
        space area and floating structures (Saar Floating Factory) are not ships (R_ships;
        C_objectives control-the-region 1). Eidolon Maximum counts even on a planet
        (F_naaz_rokha eidolon-maximum 2.2) - ``ship_roles.space_ships`` is the single rule."""
        return ship_roles.space_ships(self.state, self.registry, pid or self.pid, position)

    def ships_in(self, position: str, pid: str | None = None) -> int:
        return sum(self.ships(position, pid).values())

    def non_fighter_ships_in(self, position: str) -> int:
        return sum(n for t, n in self.ships(position).items() if t != "fighter")

    def count_units(self, *base_types: str) -> int:
        """Liczba jednostek danych typów gracza na całej planszy (przestrzeń + planety)."""
        total = 0
        for system in self.state.systems.values():
            for base_type in base_types:
                total += system.space_units.get(self.pid, {}).get(base_type, 0)
                for by_player in system.planet_units.values():
                    total += by_player.get(self.pid, {}).get(base_type, 0)
        return total

    def unit_on(self, planet_id: str, base_types: tuple[str, ...]) -> int:
        total = 0
        for system in self.state.systems.values():
            by_type = system.planet_units.get(planet_id, {}).get(self.pid, {})
            total += sum(by_type.get(t, 0) for t in base_types)
        return total
    # -- planety --
    def trait_count(self, trait: str) -> int:
        count = 0
        for planet_id in self.owned:
            # Cechy z danych + z attachmentów (Terraform: wszystkie 3 - RULES.md 62.18).
            traits = set(planet_traits_with_attachments(self.state, self.registry, planet_id))
            if trait.lower() in traits:
                count += 1
        return count

    def planets_with(self, predicate: Callable[[str], bool]) -> int:
        return sum(1 for planet_id in self.owned if predicate(planet_id))

    def in_non_home(self, planet_id: str) -> bool:
        return self.planet_pos.get(planet_id) not in self.all_homes()

    # -- technologie --
    def tech_types(self, tech_id: str) -> list[str]:
        tech = self.registry.technologies.get(tech_id)
        return list(tech.types) if tech is not None else []

    def synergy(self) -> tuple[str, ...] | None:
        """Para kolorów synergii odblokowanego przełomu (R_synergy: działa też przy celach)."""
        from src.core.technology import synergy  # lokalnie: technology nie zna celów

        return synergy(self.state, self.registry, self.pid)

    def color_counts(self) -> dict[str, int]:
        counts = dict.fromkeys(_MAIN_TECH_COLORS, 0)
        for tech_id in self.player.technologies:
            for color in self.tech_types(tech_id):
                if color in counts:
                    counts[color] += 1
        return counts

    # -- ekonomia --
    def ready_planets(self) -> list[str]:
        exhausted = set(self.player.exhausted_planets)
        # Cards spent like planet cards: ocean cards pay, but are no planets (RULES.md 62.26).
        return [p for p in (*self.controlled, *self.player.ocean_cards) if p not in exhausted]

    def planet_value(self, planet_id: str, kind: str) -> int:
        stats = planet_stats(self.state, self.registry, planet_id)
        if stats is None:
            return 0
        return stats.resources if kind == "res" else stats.influence

    def spend_value(self, planet_id: str, kind: str) -> int:
        """Wartość planety przy WYDAWANIU (cele „Spend…”): Archon's Gift - jedna albo druga."""
        if payment.flex_spend(self.state, self.pid):
            return max(self.planet_value(planet_id, "res"), self.planet_value(planet_id, "inf"))
        return self.planet_value(planet_id, kind)

    def available(self, kind: str) -> int:
        """Suma do wydania z gotowych planet (cele „Spend…”; NIE cele „Control…”, F_xxcha)."""
        return sum(self.spend_value(p, kind) for p in self.ready_planets())


def _unit_total(system: SystemState, pid: str) -> int:
    total = sum(system.space_units.get(pid, {}).values())
    for by_player in system.planet_units.values():
        total += sum(by_player.get(pid, {}).values())
    return total


# --- Funkcje postępu ----------------------------------------------------------------------


def _systems_with_units(v: View, predicate: Callable[[str], bool]) -> int:
    return sum(1 for pos in v.state.systems if v.units_in(pos) > 0 and predicate(pos))


def _p_push_boundaries(v: View) -> int:
    mine = len(v.owned)
    neighbours = neighbors_by_player(v.state, v.grid).get(v.pid, set())
    above = 0
    for other_id in neighbours:
        other = View(v.state, v.registry, v.grid, other_id)
        # R_coexistence 17: I do not count a neighbour coexisting on my planet as controlling it.
        if mine > len(other.controlled):
            above += 1
    return above


def _p_edge(v: View) -> int:
    return _systems_with_units(v, lambda pos: v.grid.is_edge(pos) and pos != v.my_home())


def _p_legendary_or_anomaly(v: View) -> int:
    mecatol = v.mecatol()

    def counts(pos: str) -> bool:
        # Legendarna także planeta z Nano-Forge (C_relics: „legendary for … Make History”).
        legendary = any(
            is_legendary(v.state, v.registry, pid) for pid in v.planets_of_system(pos)
        )
        return pos == mecatol or v.is_anomaly(pos) or legendary

    return _systems_with_units(v, counts)


def _p_structures_outside_home(v: View) -> int:
    structures = tuple(["pds", *space_dock_base_types(v.registry)])
    return sum(
        1
        for pid in v.owned
        if v.planet_pos.get(pid) != v.my_home() and v.unit_on(pid, structures) > 0
    )


def _p_same_trait(v: View) -> int:
    return max(v.trait_count(t) for t in _TRAITS)


def _p_unit_upgrades(v: View) -> int:
    """Unit upgrades by UNIT TYPE: a copied faction upgrade next to the generic one of the same
    type counts once (F_nekro valefar-assimilator 6.1, RULES.md 62.24)."""
    upgraded: set[str] = set()
    for tech_id in v.player.technologies:
        if "UNITUPGRADE" not in v.tech_types(tech_id):
            continue
        base = next(
            (u.base_type for u in v.registry.units.values() if u.required_tech_id == tech_id),
            tech_id,
        )
        upgraded.add(str(base))
    return len(upgraded)


def _p_diversify(v: View) -> int:
    counts = v.color_counts()
    pair = v.synergy()
    if pair is None:
        return sum(1 for n in counts.values() if n >= 2)
    # R_synergy: technologie pary można rozdzielić między oba kolory pary dowolnie.
    pooled = sum(counts[c] for c in pair)
    others = sum(1 for c, n in counts.items() if c not in pair and n >= 2)
    return others + min(len(pair), pooled // 2)


def _p_non_home_planets(v: View) -> int:
    return v.planets_with(v.in_non_home)


def _p_tech_skips(v: View) -> int:
    return v.planets_with(
        lambda planet_id: has_tech_specialty(v.state, v.registry, planet_id)
    )


def _p_intimidate(v: View) -> int:
    mecatol = v.mecatol()
    if mecatol is None:
        return 0
    return sum(1 for pos in v.grid.neighbors(mecatol) if v.ships_in(pos) > 0)


def _p_command_tokens(v: View) -> int:
    # Scepter of Emelpar (C_relics): 1 żeton „z puli strategicznej" może zejść z rezerwy.
    scepter = command_tokens.SOURCE_SCEPTER in command_tokens.strategy_token_sources(
        v.state, v.pid
    )
    return (
        command_tokens.pool_count(v.state, v.pid, "tactical")
        + command_tokens.pool_count(v.state, v.pid, "strategic")
        + (1 if scepter else 0)
    )


def _p_trade_goods(v: View) -> int:
    return v.payable_trade_goods()


def _p_spend_both(objective_id: str) -> Callable[[View], int]:
    def progress(v: View) -> int:
        goal = card_amounts.spend_amount(v.registry, objective_id)
        return threshold_progress_for_mixed(v, goal)

    return progress


def threshold_progress_for_mixed(v: View, goal: int) -> int:
    """Postęp celów „X influence + X resources + X trade goods" (amass/vast)."""
    values = spend_planets(v.state, v.registry, v.pid)
    plan = mixed_spend_plan(v.ready_planets(), values, v.payable_trade_goods(), goal)
    if plan is not None:
        return goal * 3
    best = 0
    for res, inf in _reachable_pairs(v.ready_planets(), values, goal):
        total = min(res, goal) + min(inf, goal) + min(v.payable_trade_goods(), goal)
        best = max(best, total)
    return min(best, goal * 3 - 1)


def _reachable_pairs(
    planets: list[str], registry: PlanetLookup, goal: int
) -> set[tuple[int, int]]:
    states: set[tuple[int, int]] = {(0, 0)}
    for planet_id in planets:
        planet = registry.planets.get(planet_id)
        if planet is None:
            continue
        new_states = set(states)
        for res, inf in states:
            new_states.add((min(res + planet.resources, goal), inf))
            new_states.add((res, min(inf + planet.influence, goal)))
        states = new_states
    return states


def spend_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> EffectivePlanets:
    """Planety z wartościami do WYDANIA przez gracza (cele „Spend…”).

    Archon's Gift (``payment.flex_spend``): planeta daje swoją większą wartość jako zasoby ALBO
    wpływ - „each planet they exhaust will contribute to either the resource requirement or the
    influence requirement, but cannot partially contribute to both” (F_xxcha, Amass Wealth).
    """
    values = effective_planets(state, registry)
    if not payment.flex_spend(state, player_id):
        return values
    flexed = {
        pid: planet.model_copy(update={
            "resources": max(planet.resources, planet.influence),
            "influence": max(planet.resources, planet.influence),
        })
        for pid, planet in values.planets.items()
    }
    return EffectivePlanets(flexed)


def mixed_spend_plan(
    planets: list[str], registry: PlanetLookup, trade_goods: int, goal: int
) -> tuple[list[str], list[str], int] | None:
    """Plan wydania „goal res + goal inf + goal TG": (planety→res, planety→inf, TG).

    Planeta zasila ALBO zasoby ALBO wpływy (R_resources/R_influence). Brakujące punkty
    dopłacają trade goods (TG liczą się jako zasoby/wpływy — R_trade_goods). Wybiera plan
    o najmniejszej liczbie wydanych TG. ``None`` gdy niewykonalne.
    """
    states: dict[tuple[int, int], tuple[list[str], list[str]]] = {(0, 0): ([], [])}
    for planet_id in planets:
        planet = registry.planets.get(planet_id)
        if planet is None:
            continue
        updated = dict(states)
        for (res, inf), (res_list, inf_list) in states.items():
            key_r = (min(res + planet.resources, goal), inf)
            key_i = (res, min(inf + planet.influence, goal))
            if planet.resources > 0 and key_r not in updated:
                updated[key_r] = ([*res_list, planet_id], inf_list)
            if planet.influence > 0 and key_i not in updated:
                updated[key_i] = (res_list, [*inf_list, planet_id])
        states = updated
    best: tuple[int, list[str], list[str]] | None = None
    for (res, inf), (res_list, inf_list) in states.items():
        extra = max(0, goal - res) + max(0, goal - inf)
        need_tg = goal + extra
        if need_tg > trade_goods:
            continue
        cost = (extra, len(res_list) + len(inf_list))
        if best is None or cost < (best[0], len(best[1]) + len(best[2])):
            best = (extra, res_list, inf_list)
    if best is None:
        return None
    return best[1], best[2], goal + best[0]


def _p_resources(v: View) -> int:
    return v.available("res") + v.payable_trade_goods()


def _p_influence(v: View) -> int:
    return v.available("inf") + v.payable_trade_goods()


def _p_structures(v: View) -> int:
    return v.count_units("pds", *space_dock_base_types(v.registry))


def _p_engineer(v: View) -> int:
    return v.count_units("flagship", "warsun")


def _p_no_planet_systems(v: View) -> int:
    return _systems_with_units(v, lambda pos: not v.planets_of_system(pos))


def _p_max_fleet(v: View) -> int:
    return max((v.non_fighter_ships_in(pos) for pos in v.state.systems), default=0)


def _p_conquer(v: View) -> int:
    homes = set(v.other_homes())
    return v.planets_with(lambda pid: v.planet_pos.get(pid) in homes)


def _p_supremacy(v: View) -> int:
    targets = {*v.other_homes()}
    mecatol = v.mecatol()
    if mecatol is not None:
        targets.add(mecatol)
    return sum(
        1
        for pos in targets
        if (system := v.state.systems.get(pos)) is not None
        and any(
            system.space_units.get(v.pid, {}).get(t, 0) > 0 for t in ("flagship", "warsun")
        )
    )


def _p_distant_lands(v: View) -> int:
    planets: set[str] = set()
    homes_touched: set[str] = set()
    for home in v.other_homes():
        zone = {home, *v.grid.neighbors(home)}
        for planet_id in v.owned:
            if v.planet_pos.get(planet_id) in zone:
                planets.add(planet_id)
                homes_touched.add(home)
    return min(len(planets), len(homes_touched))


def _p_production(v: View) -> int:
    return max(
        (
            production.system_production_value(v.state, v.grid, v.registry, v.pid, pos)
            for pos in v.state.systems
        ),
        default=0,
    )


def _p_legendary_planet(v: View) -> int:
    return v.planets_with(lambda pid: is_legendary(v.state, v.registry, pid))


def _p_shared_system(v: View) -> int:
    count = 0
    for planet_id in v.owned:
        position = v.planet_pos.get(planet_id)
        system = v.state.systems.get(position or "")
        if system is None:
            continue
        if any(owner != v.pid for owner in system.planet_owners.values()):
            count += 1
    return count


def _p_notes_in_play(v: View) -> int:
    """Strengthen Bonds: another player's notes in my play area, Terraform attached to my planet
    included (C_objectives strengthen-bonds 1-2)."""
    from src.core.objective_events import other_players_notes  # lokalnie: unika cyklu

    return len(other_players_notes(v.state, v.registry, v.pid))


def _p_big_ground_stack(v: View) -> int:
    best = 0
    for system in v.state.systems.values():
        for by_player in system.planet_units.values():
            mine = by_player.get(v.pid, {})
            if any(mine.get(bt, 0) > 0 for bt in space_dock_base_types(v.registry)):
                continue
            best = max(best, sum(mine.get(t, 0) for t in _GROUND))
    return best


def _p_mechs(v: View) -> int:
    return sum(
        1
        for system in v.state.systems.values()
        for by_player in system.planet_units.values()
        if by_player.get(v.pid, {}).get("mech", 0) > 0
    )

def _p_resource_sum(v: View) -> int:
    return sum(v.planet_value(p, "res") for p in v.owned)


def _p_influence_sum(v: View) -> int:
    return sum(v.planet_value(p, "inf") for p in v.owned)


def _p_nexus(v: View) -> int:
    for position in v.state.systems:
        if "mallice" in v.planets_of_system(position) and v.units_in(position) > 0:
            return 1
    return 0


def _p_next_to_home(v: View) -> int:
    return sum(
        1 for home in v.other_homes() for pos in v.grid.neighbors(home) if v.ships_in(pos) > 0
    )


def _p_seat_of_empire(v: View) -> int:
    mecatol = v.mecatol()
    if mecatol is None or not any(p in v.owned for p in MECATOL_PLANETS):
        return 0
    return v.ships_in(mecatol)


def _p_attachments(v: View) -> int:
    """Kontrolowane planety z attachmentem (karta attach z eksploracji, RULES.md 46).

    Liczą się wyłącznie karty w ``GameState.planet_attachments``. Żeton wormhole (np. Gamma
    Wormhole) leży w systemie, nie na planecie, i attachmentem NIE jest.
    """
    return v.planets_with(lambda p: bool(v.state.planet_attachments.get(p)))


def _p_hazardous(v: View) -> int:
    return v.trait_count("HAZARDOUS")


def _p_industrial(v: View) -> int:
    return v.trait_count("INDUSTRIAL")


def _p_cultural(v: View) -> int:
    return v.trait_count("CULTURAL")


def _p_same_color_techs(v: View) -> int:
    counts = v.color_counts()
    pair = v.synergy()
    if pair is not None:
        # R_synergy: wszystkie technologie pary mogą liczyć się jako jeden kolor.
        return max(max(counts.values()), sum(counts[c] for c in pair))
    return max(counts.values())


def _p_adjacent_to_anomaly(v: View) -> int:
    return sum(
        1
        for pos in v.state.systems
        if v.ships_in(pos) > 0 and any(v.is_anomaly(n) for n in v.grid.neighbors(pos))
    )


def _p_space_docks(v: View) -> int:
    return v.count_units(*space_dock_base_types(v.registry))


def _p_pds(v: View) -> int:
    return v.count_units("pds")


def _p_dreadnoughts(v: View) -> int:
    return v.count_units("dreadnought")


def _p_action_cards(v: View) -> int:
    return len(v.player.private.action_cards) or v.player.hidden_card_counts.get(
        "action_cards", 0
    )


def _p_faction_techs(v: View) -> int:
    count = 0
    for tech_id in v.player.technologies:
        tech = v.registry.technologies.get(tech_id)
        if tech is not None and tech.faction and tech_id not in technology.ASSIMILATORS:
            count += 1
    return count


def _p_both_wormholes(v: View) -> int:
    alpha = any(v.ships_in(p) > 0 and "ALPHA" in v.wormholes(p) for p in v.state.systems)
    beta = any(v.ships_in(p) > 0 and "BETA" in v.wormholes(p) for p in v.state.systems)
    return int(alpha) + int(beta)


def _p_ship_systems(v: View) -> int:
    return sum(1 for pos in v.state.systems if v.ships_in(pos) > 0)


def _has_space_dock(system: SystemState, player_id: str) -> bool:
    """A space dock in the system: in space (Saar Floating Factory) or on any of its planets."""
    from src.core import rules_hooks

    reg = rules_hooks.bound_registry()
    space_counts = system.space_units.get(player_id, {})
    if reg is None:
        if any(count > 0 and bt == "spacedock" for bt, count in space_counts.items()):
            return True
        return any(
            count > 0 and bt == "spacedock"
            for by_player in system.planet_units.values()
            for bt, count in by_player.get(player_id, {}).items()
        )
    if any(count > 0 and is_space_dock(bt, reg) for bt, count in space_counts.items()):
        return True
    return any(
        count > 0 and is_space_dock(bt, reg)
        for by_player in system.planet_units.values()
        for bt, count in by_player.get(player_id, {}).items()
    )


def _p_blockade_dock(v: View) -> int:
    count = 0
    for other_id in v.state.players:
        if other_id == v.pid:
            continue
        for pos, system in v.state.systems.items():
            if _has_space_dock(system, other_id) and v.ships_in(pos) > 0:
                count += 1
    return count


def _p_relic_fragments(v: View) -> int:
    """Destroy Heretical Works: fragmenty reliktów w strefie gracza (każdego typu)."""
    return len(v.player.relic_fragments)


def _p_laws_in_play(v: View) -> int:
    """Dictate Policy: prawa (laws) aktualnie w grze."""
    return len(v.state.decks.agenda_laws)


def _p_neighbours(v: View) -> int:
    return len(neighbors_by_player(v.state, v.grid).get(v.pid, set()))


# --- PAX full-logic objectives (R67 §67.8 point 7) ------------------------------------------
# The Black Spectrum replacements of the public objectives read differently from the official
# cards, so each one gets its OWN evaluator/payment instead of ``inherit_official``
# (``_combined_logic`` would keep the official condition, which the PAX text dropped). The
# shared predicates below are the only place these conditions are expressed; the declarations
# in ``_PAX_OBJECTIVES`` only pick a threshold and a predicate.


def _fixed_threshold(amount: int) -> ObjectiveThresholdFn:
    """A goal fixed by the PAX card text (the whole PAX text is the card's source)."""
    def threshold(_state: GameState, _registry: StaticDataRegistry) -> int:
        return amount

    return threshold


def _unbound_text_threshold(_state: GameState, _registry: StaticDataRegistry) -> int:
    """Placeholder replaced at declaration time by the card-text threshold."""
    raise ValueError("PAX text threshold is not bound to an objective.")


_TEXT_AMOUNT_THRESHOLD = _unbound_text_threshold


def _text_number_threshold(objective_id: str) -> ObjectiveThresholdFn:
    """Threshold read from the active card text (the card's only number)."""
    def threshold(_state: GameState, registry: StaticDataRegistry) -> int:
        return card_amounts.single_number_from_text(registry, objective_id)

    return threshold


def _not_any_home(v: View, position: str) -> bool:
    """A "non-home system": no player's home system, eliminated players included."""
    return position not in v.all_homes()


def _not_my_home(v: View, position: str) -> bool:
    return position != v.my_home()


def _not_fracture(position: str) -> bool:
    return not is_fracture_position(position)


def _no_other_players_units(v: View, position: str) -> bool:
    """No other player's units in the system; neutral units count as another player's.

    R_neutral_units notes/19: "Neutral units are considered to be another player's ships for
    abilities and other game effects. However, there is no neutral player." They live under
    ``NEUTRAL_PLAYER_ID`` in state, not in ``state.players``.
    """
    owners = {*v.state.players, NEUTRAL_PLAYER_ID} - {v.pid}
    return all(v.units_in(position, other) == 0 for other in owners)


def _pax_legendary_or_anomaly(v: View) -> int:
    """Legendary planet or anomaly, never Mecatol Rex, outside every home system.

    PAX 1.1 (P20): the system must contain no other player's units.
    """

    def counts(pos: str) -> bool:
        legendary = any(
            is_legendary(v.state, v.registry, planet_id)
            for planet_id in v.planets_of_system(pos)
        )
        return legendary or v.is_anomaly(pos)

    return _systems_with_units(
        v,
        lambda pos: _not_any_home(v, pos)
        and counts(pos)
        and _no_other_players_units(v, pos),
    )


def _pax_max_fleet_non_home(v: View) -> int:
    return max(
        (
            v.non_fighter_ships_in(pos)
            for pos in v.state.systems
            if _not_any_home(v, pos)
        ),
        default=0,
    )


def _pax_edge(v: View) -> int:
    """Edge, non-Fracture systems without other players' units (PAX 1.1: own home counts)."""
    return _systems_with_units(
        v,
        lambda pos: v.grid.is_edge(pos)
        and _not_fracture(pos)
        and _no_other_players_units(v, pos),
    )


def _pax_outer_rim(v: View) -> int:
    return _pax_edge(v)


def _pax_no_planet_systems(v: View) -> int:
    return _systems_with_units(
        v,
        lambda pos: _not_fracture(pos) and not v.planets_of_system(pos),
    )


def _pax_intimidate(v: View) -> int:
    mecatol = v.mecatol()
    if mecatol is None:
        return 0
    return sum(
        1
        for pos in v.grid.neighbors(mecatol)
        if v.ships_in(pos) > 0 and _not_fracture(pos)
    )


def _pax_non_home_planets(v: View) -> int:
    """Planets outside The Fracture and the player's OWN home system.

    The PAX text says "your home system", not "any home system" (official Expand Borders /
    Subdue the Galaxy rulings use the stricter wording), so other players' home planets count.
    """
    def counts(planet_id: str) -> bool:
        position = v.planet_pos.get(planet_id)
        if position is None:  # an off-board planet card (Custodia Vigilia)
            return True
        return _not_fracture(position) and position != v.my_home()

    return v.planets_with(counts)


def _pax_marvel_count(v: View) -> int:
    """This player's flagships and war suns adjacent to Mecatol Rex or another player's home.

    ``View.homes`` already keeps an eliminated player's home (R_elimination notes/35-36: it
    remains a home system, including for "another player's home system").
    """
    targets: set[str] = set()
    mecatol = v.mecatol()
    if mecatol is not None:
        targets.add(mecatol)
    targets.update(pos for pid, pos in v.homes.items() if pid != v.pid)
    adjacent = {pos for target in targets for pos in v.grid.neighbors(target)}
    return sum(
        v.ships(pos).get("flagship", 0) + v.ships(pos).get("warsun", 0)
        for pos in adjacent
    )


def _pax_engineer_marvel(v: View) -> int:
    """PAX 1.1 (P21/U4): strictly more than each of 2 neighbors; fewer than 2 is not scorable."""
    return _beats_n_neighbours(v, _pax_marvel_count, 2)


def _total_non_fighter_ships(v: View) -> int:
    return sum(v.non_fighter_ships_in(pos) for pos in v.state.systems)


def _beats_n_neighbours(
    v: View, value: Callable[[View], int], count: int
) -> int:
    """How many neighbours this player individually beats (progress for "each of N")."""
    mine = value(v)
    beaten = 0
    for other_id in neighbors_by_player(v.state, v.grid).get(v.pid, set()):
        other = View(v.state, v.registry, v.grid, other_id)
        if mine > value(other):
            beaten += 1
    return min(beaten, count) if count else beaten


def _pax_develop(v: View) -> int:
    return _beats_n_neighbours(v, _total_non_fighter_ships, 2)


def _pax_revolutionize(v: View) -> int:
    return _beats_n_neighbours(v, _p_neighbours, 2)


def _pax_master_science(v: View) -> int:
    """Readied planets vs the combined total of the two WEAKEST neighbours.

    "Control … readied planets": ocean cards are not planets (R62.26); a coexisting player
    counts the planet as controlled when scoring an objective (R_coexistence notes/36).
    """
    mine = len(
        controlled_ready_planets(
            v.state, v.registry, v.pid, include_coexistence=True
        )
    )
    neighbours = neighbors_by_player(v.state, v.grid).get(v.pid, set())
    if len(neighbours) < 2:
        return 0
    totals = sorted(
        len(
            controlled_ready_planets(
                v.state, v.registry, other, include_coexistence=True
            )
        )
        for other in neighbours
    )
    return max(0, mine - (totals[0] + totals[1]))


def _structure_base_types(registry: StaticDataRegistry) -> tuple[str, ...]:
    """Every unit base type that counts as a structure for PAX objective scoring.

    PDS and every space dock base type (the data's ``countsAs: spacedock``, so a Saar
    Floating Factory and the Plenary Orbital count; a Letani Behemoth never does).
    """
    return ("pds", *space_dock_base_types(registry))


def _pax_structures_outside_home(v: View) -> int:
    """The player's structures outside that player's OWN home system (P22/U4)."""
    structures = _structure_base_types(v.registry)
    mine = v.pid
    total = 0
    for position, system in v.state.systems.items():
        if position == v.my_home():
            continue
        for base_type in structures:
            total += system.space_units.get(mine, {}).get(base_type, 0)
            for by_player in system.planet_units.values():
                total += by_player.get(mine, {}).get(base_type, 0)
    return total


def _pax_build_defenses(v: View) -> int:
    """Strictly more structures outside your home than each of 2 neighbors (P22/U4)."""
    return _beats_n_neighbours(v, _pax_structures_outside_home, 2)


def _pax_massive_cities(v: View) -> int:
    """Strictly more structures outside your home than the 2 weakest neighbors combined."""
    mine = _pax_structures_outside_home(v)
    neighbours = neighbors_by_player(v.state, v.grid).get(v.pid, set())
    if len(neighbours) < 2:
        return 0
    totals = sorted(
        _pax_structures_outside_home(View(v.state, v.registry, v.grid, other))
        for other in neighbours
    )
    return max(0, mine - (totals[0] + totals[1]))


def _pax_structure_systems(v: View) -> int:
    """Systems other than your home with at least 1 of your structures (P23/U5)."""
    structures = _structure_base_types(v.registry)
    mine = v.pid
    home = v.my_home()
    count = 0
    for position, system in v.state.systems.items():
        if position == home:
            continue
        zones = [
            system.space_units.get(mine, {}),
            *(by_player.get(mine, {}) for by_player in system.planet_units.values()),
        ]
        if any(
            by_type.get(base_type, 0) > 0
            for by_type in zones
            for base_type in structures
        ):
            count += 1
    return count


def _pax_production(v: View) -> int:
    """Combined unit PRODUCTION in one non-home system (P24).

    Planet/system PRODUCTION (Aerie Hololattice, Magmus Reactor, Custodian's Favour) is not a
    unit and does not count: only producers whose base type is an actual unit type qualify.
    """
    def unit_production(position: str) -> int:
        return sum(
            producer.value
            for producer in production.producers(
                v.state, v.registry, v.pid, position
            )
            if producer.base_type in PLACEMENT_BY_BASE_TYPE
        )

    return max(
        (
            unit_production(position)
            for position in v.state.systems
            if _not_any_home(v, position)
        ),
        default=0,
    )


def fragment_matches_planet(
    state: GameState,
    registry: StaticDataRegistry,
    fragment_id: str,
    planet_id: str,
) -> bool:
    """Does the relic fragment's type match a trait of the planet (Unknown matches any)?"""
    from src.core.relic_forge import fragment_rule  # local: avoids an import cycle

    traits = planet_traits(state, registry, planet_id) & set(_TRAITS)
    if not traits:
        return False
    rule = fragment_rule(registry, fragment_id)
    if rule.wildcard:
        return True
    return rule.kind is not None and rule.kind.upper() in traits


def dhw_planet_for_fragments(
    state: GameState,
    registry: StaticDataRegistry,
    planet_ids: list[str],
    fragment_ids: list[str],
) -> str | None:
    """First ready controlled planet whose trait matches one of the purged fragments."""
    for planet_id in planet_ids:
        if any(
            fragment_matches_planet(state, registry, fragment_id, planet_id)
            for fragment_id in fragment_ids
        ):
            return planet_id
    return None


def _pax_destroy_heretical_works(v: View) -> int:
    """2 relic fragments plus a ready controlled planet matching one purged fragment (P24)."""
    fragments = v.player.relic_fragments
    fragment_part = min(len(fragments), 2)
    ready = controlled_ready_planets(v.state, v.registry, v.pid)
    planet_part = 1 if dhw_planet_for_fragments(
        v.state, v.registry, ready, fragments
    ) is not None else 0
    return fragment_part + planet_part


def _pax_adjacent_to_mecatol_or_home(v: View) -> bool:
    targets: set[str] = set()
    mecatol = v.mecatol()
    if mecatol is not None:
        targets.add(mecatol)
    targets.update(position for pid, position in v.homes.items() if pid != v.pid)
    adjacent = {
        position for target in targets for position in v.grid.neighbors(target)
    }
    return any(v.ships_in(position) > 0 for position in adjacent)


def _pax_form_spy_network(v: View) -> int:
    """Discard 5 action cards AND 1+ ships next to Mecatol Rex or another player's home (P24).

    Both parts show in the progress bar: without the ship condition the card can show at most
    4 of the 5 cards, so the bar is never full before both requirements hold.
    """
    cards = _p_action_cards(v)
    cap = 5 if _pax_adjacent_to_mecatol_or_home(v) else 4
    return min(cards, cap)


# --- PAX full-logic secret objectives (T-0109, R67 §67.8 point 7) ---------------------------
# Same rule as the public objectives above: a replacement gets its OWN evaluator, never
# ``inherit_official``. The shared predicates (``View``, ``_p_faction_techs``, ...) stay the
# single place the condition is expressed; each helper below adds only the PAX wording.


def _pax_faction_tech_colors(v: View) -> set[str]:
    """Colours of the faction technologies that make up Adapt New Strategies' first half.

    A copied Valefar technology lives in ``technologies`` with the copied card's faction, so it
    is counted like ``_p_faction_techs`` counts it (the assimilator itself stays excluded - the
    copied faction technology is what "counts" while the token is placed).
    """
    colors: set[str] = set()
    for tech_id in v.player.technologies:
        tech = v.registry.technologies.get(tech_id)
        if tech is None or not tech.faction or tech_id in technology.ASSIMILATORS:
            continue
        colors.update(
            color.upper() for color in tech.types if color.upper() in _MAIN_TECH_COLORS
        )
    return colors


def _planet_has_any_specialty(v: View, planet_id: str, colors: set[str]) -> bool:
    stats = planet_stats(v.state, v.registry, planet_id)
    if stats is None:
        return False
    return any(specialty.upper() in colors for specialty in stats.tech_specialties)


def _pax_adapt_new_strategies(v: View) -> int:
    """2 faction technologies + 2 planets whose specialty matches those technologies' colours."""
    techs = _p_faction_techs(v)
    colors = _pax_faction_tech_colors(v)
    planets = sum(
        1 for planet_id in v.owned if _planet_has_any_specialty(v, planet_id, colors)
    )
    return min(techs, planets, 2)


def _pax_both_wormholes(v: View) -> int:
    """1+ ships in an alpha system AND 1+ ships in a DIFFERENT beta system."""
    alpha = {
        pos for pos in v.state.systems
        if v.ships_in(pos) > 0 and "ALPHA" in v.wormholes(pos)
    }
    beta = {
        pos for pos in v.state.systems
        if v.ships_in(pos) > 0 and "BETA" in v.wormholes(pos)
    }
    if any(a != b for a in alpha for b in beta):
        return 2
    return 1 if alpha or beta else 0


def _pax_non_home_value(v: View, kind: str) -> int:
    """Value of planets outside the player's OWN home system (user decision 2026-12-05).

    The PAX text says "outside of your home system"; other players' home planets count (the
    official cards had no home restriction at all, so ``v.in_non_home`` - any home - is wrong).
    """
    def counts(planet_id: str) -> bool:
        position = v.planet_pos.get(planet_id)
        return position is None or position != v.my_home()

    return sum(v.planet_value(p, kind) for p in v.owned if counts(p))


def _pax_foster_cohesion(v: View) -> int:
    """All other players are neighbours, and two neighbours are not neighbours with each other."""
    graph = neighbors_by_player(v.state, v.grid)
    active = set(_active_player_ids(v.state))
    neighbours = graph.get(v.pid, set()) & active
    count = len(neighbours)
    others = max(len(active) - 1, 0)
    pair = any(
        b not in graph.get(a, set())
        for a in neighbours
        for b in neighbours
        if a != b
    )
    if not pair:
        return min(count, max(others - 1, 0))
    return min(count, others)


def _dock_positions(v: View) -> list[str]:
    """Systems where the player has a space dock (a Saar Floating Factory still sits in space).

    One entry per SYSTEM: the PAX text asks for "3 space docks in systems not adjacent to each
    other", so a second dock in the same system adds no qualifying system.
    """
    return sorted(
        position
        for position, system in v.state.systems.items()
        if _has_space_dock(system, v.pid)
    )


def _pax_space_docks(v: View) -> int:
    """3 docks in pairwise non-adjacent systems (2 = a non-adjacent pair, 1 = any dock)."""
    positions = _dock_positions(v)
    adjacent = {position: set(v.grid.neighbors(position)) for position in positions}
    for index, first in enumerate(positions):
        for second_index in range(index + 1, len(positions)):
            second = positions[second_index]
            if second in adjacent[first]:
                continue
            for third in positions[second_index + 1:]:
                if third not in adjacent[first] and third not in adjacent[second]:
                    return 3
    for index, first in enumerate(positions):
        for second in positions[index + 1:]:
            if second not in adjacent[first]:
                return 2
    return 1 if positions else 0


def _pax_dreadnought_systems(v: View) -> int:
    return min(
        sum(
            1 for position in v.state.systems
            if _not_my_home(v, position)
            and v.ships(position).get("dreadnought", 0) > 0
        ),
        5,
    )


def _pax_anomaly_systems(v: View) -> int:
    """Ship systems matched to DISTINCT adjacent anomalies (a bipartite matching, capped at 3)."""
    adjacency = {
        position: {n for n in v.grid.neighbors(position) if v.is_anomaly(n)}
        for position in v.state.systems
        if v.ships_in(position) > 0
    }
    adjacency = {position: anomalies for position, anomalies in adjacency.items() if anomalies}
    matched: dict[str, str] = {}

    def augment(position: str, seen: set[str]) -> bool:
        for anomaly in sorted(adjacency[position]):
            if anomaly in seen:
                continue
            seen.add(anomaly)
            if anomaly not in matched or augment(matched[anomaly], seen):
                matched[anomaly] = position
                return True
        return False

    count = sum(1 for position in sorted(adjacency) if augment(position, set()))
    return min(count, 3)


def _pax_master_laws(v: View) -> int:
    """4 technologies of one colour + a planet with a specialty of that colour."""
    counts = v.color_counts()
    options: list[tuple[frozenset[str], int]] = [
        (frozenset({color}), amount) for color, amount in counts.items()
    ]
    pair = v.synergy()
    if pair is not None:
        options.append((frozenset(pair), sum(counts[color] for color in pair)))
    best = min(max(amount for _colors, amount in options), 3)
    for colors, amount in options:
        if amount < 4:
            continue
        if any(
            _planet_has_any_specialty(v, planet_id, set(colors)) for planet_id in v.owned
        ):
            return 4
    return best


def _pax_mech_systems(v: View) -> int:
    positions = {
        position
        for position, system in v.state.systems.items()
        if _not_my_home(v, position)
        and any(
            by_player.get(v.pid, {}).get("mech", 0) > 0
            for by_player in system.planet_units.values()
        )
    }
    return min(len(positions), 4)


def _pax_legendary_non_home(v: View) -> int:
    """Legendary planets outside the player's OWN home (an off-board card is outside too).

    A card with no board position (Custodia Vigilia) is not in any home system, so the PAX text
    counts it; recorded in the ticket's ``## Decisions for review``.
    """
    count = 0
    for planet_id in v.owned:
        position = v.planet_pos.get(planet_id)
        if (
            is_legendary(v.state, v.registry, planet_id)
            and (position is None or _not_my_home(v, position))
        ):
            count += 1
    return min(count, 2)


def _pax_note_owners(v: View) -> int:
    """Promissory notes in the play area from at least 2 DIFFERENT players."""
    from src.core.objective_events import note_owner, other_players_notes  # lokalnie: cykl

    owners = {
        owner
        for note_id in other_players_notes(v.state, v.registry, v.pid)
        if (owner := note_owner(v.state, v.registry, note_id)) is not None
    }
    return min(len(owners), 2)


def _pax_threaten_enemies(v: View) -> int:
    homes = set(v.other_homes())
    best = 0
    for position in v.state.systems:
        if any(position in v.grid.neighbors(home) for home in homes):
            best = max(best, v.non_fighter_ships_in(position))
    return min(best, 3)


def _pax_raise_fleet(v: View) -> int:
    """Three systems with non-fighter ships: 5+ in one and 2+ in each of the other two.

    PAX 1.1 text: "3 systems other than your home system" - only the scoring player's OWN
    home system is excluded; ships in another player's home system count (user decision
    2026-12-16, docs/rules_pax/C_objectives.md Raise a Fleet). One system cannot fill two slots.
    """
    systems = [pos for pos in v.state.systems if _not_my_home(v, pos)]
    two_ship = [pos for pos in systems if v.non_fighter_ships_in(pos) >= 2]
    five_ship = [pos for pos in systems if v.non_fighter_ships_in(pos) >= 5]
    for pos in five_ship:
        if len([candidate for candidate in two_ship if candidate != pos]) >= 2:
            return 3
    if len(two_ship) >= 2:
        return 2
    return 1 if two_ship or five_ship else 0


def planet_traits(state: GameState, registry: StaticDataRegistry, planet_id: str) -> set[str]:
    return {
        trait.upper()
        for trait in planet_traits_with_attachments(state, registry, planet_id)
    }


def has_tech_specialty(
    state: GameState, registry: StaticDataRegistry, planet_id: str
) -> bool:
    stats = planet_stats(state, registry, planet_id)
    return bool(stats and stats.tech_specialties)


def controlled_ready_planets(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    *,
    include_coexistence: bool = False,
) -> list[str]:
    """Readied planets the player controls (no ocean/relic pseudo-planets).

    One helper for the PAX planet-exhaust payment and its progress bars. ``View``'s
    ``ready_planets`` adds cards spent like planets, which a card that says "planets" cannot
    use (RULES.md 62.26). ``include_coexistence`` is for SCORING objectives: a coexisting
    player considers the planet controlled (R_coexistence notes/36), while exhausting a planet
    for a cost still needs control.
    """
    player = state.players.get(player_id)
    if player is None:
        return []
    exhausted = set(player.exhausted_planets)
    found: list[str] = []
    for position, system in state.systems.items():
        for planet_id, owner in system.planet_owners.items():
            if planet_id in exhausted or is_space_station(registry, planet_id):
                continue
            if owner == player_id or (
                include_coexistence
                and coexistence.is_coexisting(state, position, planet_id, player_id)
            ):
                found.append(planet_id)
    for planet_id, owner in state.offboard_planets.items():
        if (
            owner == player_id
            and planet_id not in exhausted
            and not is_space_station(registry, planet_id)
        ):
            found.append(planet_id)
    return sorted(set(found))


def _three_distinct_traits(
    state: GameState,
    registry: StaticDataRegistry,
    planets: list[str],
    traits: tuple[str, ...] = _TRAITS,
) -> list[str] | None:
    """Pick one planet per trait (a planet with several traits may fill any one of them)."""
    used: set[str] = set()
    chosen: list[str] = []

    def assign(index: int) -> bool:
        if index == len(traits):
            return True
        for planet_id in planets:
            if planet_id in used:
                continue
            if traits[index] not in planet_traits(state, registry, planet_id):
                continue
            used.add(planet_id)
            chosen.append(planet_id)
            if assign(index + 1):
                return True
            chosen.pop()
            used.remove(planet_id)
        return False

    return list(chosen) if assign(0) else None


def diversify_plan(
    state: GameState, registry: StaticDataRegistry, planets: list[str]
) -> tuple[list[str], str] | None:
    """(3 planets with different traits, 1 other planet with a technology specialty)."""
    ordered = sorted(set(planets))
    for specialty_planet in ordered:
        if not has_tech_specialty(state, registry, specialty_planet):
            continue
        rest = [planet_id for planet_id in ordered if planet_id != specialty_planet]
        traits = _three_distinct_traits(state, registry, rest)
        if traits is not None:
            return traits, specialty_planet
    return None


def _pax_diversify(v: View) -> int:
    ready = controlled_ready_planets(v.state, v.registry, v.pid)
    if diversify_plan(v.state, v.registry, ready) is not None:
        return len(_TRAITS) + 1
    traits = {
        trait
        for planet_id in ready
        for trait in planet_traits(v.state, v.registry, planet_id)
        if trait in _TRAITS
    }
    return min(len(_TRAITS), len(traits))


_PAX_OBJECTIVES: dict[str, ObjectiveLogic] = {
    "become_legend": ObjectiveLogic(
        progress=_pax_legendary_or_anomaly, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
    "command_armada": ObjectiveLogic(
        progress=_pax_max_fleet_non_home, threshold=_fixed_threshold(9)
    ),
    "control_borderlands": ObjectiveLogic(
        progress=_pax_edge, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
    "deep_space": ObjectiveLogic(
        progress=_pax_no_planet_systems, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
    "develop": ObjectiveLogic(progress=_pax_develop, threshold=_TEXT_AMOUNT_THRESHOLD),
    "diversify": ObjectiveLogic(
        progress=_pax_diversify,
        threshold=_fixed_threshold(4),
        spend_kind="planet_traits",
    ),
    "engineer_marvel": ObjectiveLogic(
        progress=_pax_engineer_marvel, threshold=_fixed_threshold(2)
    ),
    "expand_borders": ObjectiveLogic(
        progress=_pax_non_home_planets, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
    "build_defenses": ObjectiveLogic(
        progress=_pax_build_defenses, threshold=_fixed_threshold(2)
    ),
    "infrastructure": ObjectiveLogic(
        progress=_pax_structure_systems, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
    "massive_cities": ObjectiveLogic(
        progress=_pax_massive_cities, threshold=_fixed_threshold(1)
    ),
    "protect_border": ObjectiveLogic(
        progress=_pax_structure_systems, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
    "intimidate": ObjectiveLogic(progress=_pax_intimidate, threshold=_TEXT_AMOUNT_THRESHOLD),
    "make_history": ObjectiveLogic(
        progress=_pax_legendary_or_anomaly, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
    "master_science": ObjectiveLogic(
        progress=_pax_master_science, threshold=_fixed_threshold(1)
    ),
    "outer_rim": ObjectiveLogic(progress=_pax_outer_rim, threshold=_TEXT_AMOUNT_THRESHOLD),
    "raise_fleet": ObjectiveLogic(
        progress=_pax_raise_fleet, threshold=_fixed_threshold(3)
    ),
    "revolutionize": ObjectiveLogic(
        progress=_pax_revolutionize, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
    "subdue": ObjectiveLogic(
        progress=_pax_non_home_planets, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
    "vast_territories": ObjectiveLogic(
        progress=_pax_no_planet_systems, threshold=_TEXT_AMOUNT_THRESHOLD
    ),
}

# The 13 status-phase Black Spectrum secrets. The five event secrets (btv, dyp, sar, uf, dp)
# declare ``progress=None``: they only make the objective coded, so ``objective_events`` can
# offer it; their condition is checked at the moment it happens (R67 §67.8 point 7).
_PAX_SECRET_OBJECTIVES: dict[str, ObjectiveLogic] = {
    "ans": ObjectiveLogic(
        progress=_pax_adapt_new_strategies, threshold=_fixed_threshold(2)
    ),
    "btgk": ObjectiveLogic(progress=_pax_both_wormholes, threshold=_fixed_threshold(2)),
    "eh": ObjectiveLogic(
        progress=lambda v: _pax_non_home_value(v, "inf"), threshold=_fixed_threshold(12)
    ),
    "fc": ObjectiveLogic(
        progress=_pax_foster_cohesion, threshold=_foster_cohesion_threshold
    ),
    "fwm": ObjectiveLogic(progress=_pax_space_docks, threshold=_fixed_threshold(3)),
    "gamf": ObjectiveLogic(
        progress=_pax_dreadnought_systems, threshold=_fixed_threshold(5)
    ),
    "hrm": ObjectiveLogic(
        progress=lambda v: _pax_non_home_value(v, "res"), threshold=_fixed_threshold(12)
    ),
    "lsc": ObjectiveLogic(progress=_pax_anomaly_systems, threshold=_fixed_threshold(3)),
    "mlp": ObjectiveLogic(progress=_pax_master_laws, threshold=_fixed_threshold(4)),
    "mtm": ObjectiveLogic(progress=_pax_mech_systems, threshold=_fixed_threshold(4)),
    "sai": ObjectiveLogic(
        progress=_pax_legendary_non_home, threshold=_fixed_threshold(2)
    ),
    "sb": ObjectiveLogic(progress=_pax_note_owners, threshold=_fixed_threshold(2)),
    "te": ObjectiveLogic(progress=_pax_threaten_enemies, threshold=_fixed_threshold(3)),
    "pem": ObjectiveLogic(
        progress=_pax_production, threshold=_text_number_threshold("pem")
    ),
    "dhw": ObjectiveLogic(
        progress=_pax_destroy_heretical_works,
        threshold=_fixed_threshold(3),
        spend_kind="fragments_planet",
    ),
    "fsn": ObjectiveLogic(
        progress=_pax_form_spy_network,
        threshold=_fixed_threshold(5),
        spend_kind="cards",
    ),
    # Event-scored: ``objective_events`` offers them; no status-phase progress bar.
    "btv": ObjectiveLogic(progress=None, threshold=_fixed_threshold(1)),
    "dp": ObjectiveLogic(progress=None, threshold=_fixed_threshold(1)),
    "dyp": ObjectiveLogic(progress=None, threshold=_fixed_threshold(1)),
    "sar": ObjectiveLogic(progress=None, threshold=_fixed_threshold(1)),
    "uf": ObjectiveLogic(progress=None, threshold=_fixed_threshold(1)),
}


_PROGRESS: dict[str, Callable[[View], int]] = {
    "push_boundaries": _p_push_boundaries,
    "outer_rim": _p_edge, "control_borderlands": _p_edge,
    "make_history": _p_legendary_or_anomaly, "become_legend": _p_legendary_or_anomaly,
    "infrastructure": _p_structures_outside_home, "protect_border": _p_structures_outside_home,
    "corner": _p_same_trait, "unify_colonies": _p_same_trait,
    "develop": _p_unit_upgrades, "revolutionize": _p_unit_upgrades,
    "diversify": _p_diversify, "master_science": _p_diversify,
    "monument": _p_resources, "golden_age": _p_resources,
    "sway_council": _p_influence, "manipulate_law": _p_influence,
    "expand_borders": _p_non_home_planets, "subdue": _p_non_home_planets,
    "research_outposts": _p_tech_skips, "brain_trust": _p_tech_skips,
    "intimidate": _p_intimidate,
    "lead": _p_command_tokens, "galvanize": _p_command_tokens,
    "trade_routes": _p_trade_goods, "centralize_trade": _p_trade_goods,
    "amass_wealth": _p_spend_both("amass_wealth"), "vast_reserves": _p_spend_both("vast_reserves"),
    "build_defenses": _p_structures, "massive_cities": _p_structures,
    "engineer_marvel": _p_engineer,
    "deep_space": _p_no_planet_systems, "vast_territories": _p_no_planet_systems,
    "raise_fleet": _p_max_fleet, "command_armada": _p_max_fleet,
    "conquer": _p_conquer, "supremacy": _p_supremacy, "distant_lands": _p_distant_lands,
    "pem": _p_production, "sai": _p_legendary_planet, "syc": _p_shared_system,
    "ancient_monuments": _p_attachments, "lost_outposts": _p_attachments,
    "sb": _p_notes_in_play, "otf": _p_big_ground_stack, "mtm": _p_mechs,
    "hrm": _p_resource_sum, "eh": _p_influence_sum, "dfat": _p_nexus,
    "te": _p_next_to_home, "ose": _p_seat_of_empire, "mrm": _p_hazardous,
    "mlp": _p_same_color_techs, "mp": _p_industrial, "lsc": _p_adjacent_to_anomaly,
    "fwm": _p_space_docks, "fsn": _p_action_cards, "gamf": _p_dreadnoughts,
    "ans": _p_faction_techs, "btgk": _p_both_wormholes, "ctr": _p_ship_systems,
    "csl": _p_blockade_dock, "eap": _p_pds, "faa": _p_cultural, "fc": _p_neighbours,
    "dhw": _p_relic_fragments, "dp": _p_laws_in_play,
}

# Cele, których warunku stan gry nie modeluje. Pusty zbiór: wszystkie cele katalogu są liczone
# automatycznie (fazy Action/Agenda przez ``core/objective_events``).
MANUAL_OBJECTIVES: frozenset[str] = frozenset()


def progress(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    player_id: str,
    objective_id: str,
) -> int | None:
    """Postęp gracza względem celu; ``None`` = warunek niemodelowany (potwierdza operator).

    An objective not coded for the active content set (``logic_for`` is ``None``) also returns
    ``None`` here, but ``evaluate`` reports it as NOT scoreable, not "operator confirms".
    """
    logic = logic_for(registry, objective_id)
    if objective_id in MANUAL_OBJECTIVES or logic is None or logic.progress is None:
        return None
    if player_id not in state.players:
        return 0
    secret = objective_id in _secret_ids(registry)
    return logic.progress(View(state, registry, grid, player_id, secret=secret))


@lru_cache(maxsize=4)
def _secret_ids(registry: StaticDataRegistry) -> frozenset[str]:
    """Ids of the secret objective deck (data: ``DeckDef`` of type ``secret_objective``)."""
    from src.core import objectives  # local: objectives imports this module

    return frozenset(objectives.deck_card_ids(registry, "secret_objective"))


def evaluate(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    player_id: str,
    objective_id: str,
) -> tuple[int | None, int, bool]:
    """(postęp, próg, czy można zdobyć).

    An objective not coded for the active content set is never scoreable: ``(None, 0, False)``.
    An official objective the state does not model keeps the operator fallback ``(None, goal,
    True)`` - the two cases stay distinct (R67 §67.8 point 7).
    """
    logic = logic_for(registry, objective_id)
    if logic is None:
        return None, 0, False
    value = progress(state, registry, grid, player_id, objective_id)
    goal = threshold(objective_id, state, registry)
    if value is None or goal <= 0:
        return value, goal, True
    return value, goal, value >= goal


# --- PAX declarations (R67 §67.8 point 7) ---------------------------------------------------
# The entries above are FULL logic: in a PAX game the official evaluator never runs for these
# objectives, so nothing from the official text leaks through ``inherit_official``.

for _objective_id, _objective_logic in _PAX_OBJECTIVES.items():
    if _objective_logic.threshold is _TEXT_AMOUNT_THRESHOLD:
        _objective_logic = replace(
            _objective_logic, threshold=_text_number_threshold(_objective_id)
        )
    declare_variant_objective(
        variants.BLACK_SPECTRUM,
        f"{ComponentCategory.PUBLIC_OBJECTIVE.value}:{_objective_id}",
        _objective_logic,
    )

for _objective_id, _objective_logic in _PAX_SECRET_OBJECTIVES.items():
    declare_variant_objective(
        variants.BLACK_SPECTRUM,
        f"{ComponentCategory.SECRET_OBJECTIVE.value}:{_objective_id}",
        _objective_logic,
    )
