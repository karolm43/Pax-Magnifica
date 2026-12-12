"""PAX 1.0 heavy relics (T-0121, R67.8): Maw, Nanoforge, Quantumcore and the rest.

Every registration is the PAX version of the relic; the official hooks are off under PAX text
unless the card is listed in ``inherit_official`` (T-0241: Metali Void Armaments keeps its
official ANTI-FIGHTER BARRAGE clause and adds the round-start barrage as a delta), so each new
clause is registered for the manifest source (``variants.required_entry_source`` - never a
literal). Official games never see these hooks: ``variants.entry_active`` gates each registration
by the component version.

Cards with a clause that has no engine mechanism are declared ``partial`` (R67.8); the gaps are
listed in ``docs/rules/R59.md`` (§59.10) and in ``docs/rules_pax/C_relics.md``
(``## Implementation gaps``). Both PAX relic gaps were closed by T-0199:

- Maw of Worlds: "When you would exhaust a technology or legendary planet card, you may exhaust
  this card instead" is an offer announced by the one central point ``core/exhaust.py`` after a
  card pays its exhaust cost; accepting exhausts the relic and readies the card;
- Lightrail Ordnance: "purge this card at any time" is a declared at-any-time relic ability
  (``relic_actions.declare_any_time``) run by ``POST /relic/use``.

The Plenary Orbital and Tyrant's Lament have no partial clause: their per-unit immunity is coded
(T-0176).

The Quantumcore relic gains the Absol technology of the same name, which carries the printed
abilities.

Two cards print a per-unit "not affected by ..." clause; they register it at
``rules_hooks.POINT_UNIT_IMMUNITY`` (read by ``core/unit_immunity``) instead of naming the card in
every central point (T-0176).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    board_graph,
    capacity,
    custodians,
    destruction,
    exhaust,
    fleet_pool,
    fracture,
    invasion,
    objectives,
    relic_actions,
    relic_planets,
    relics,
    rules_hooks,
    technology,
    tile_swap,
    unit_immunity,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.dice import DIE_SIDES, next_rng, record_table_roll
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, SystemState
from src.core.hex_grid import HexGrid
from src.core.hooks import card_helpers, card_labels, relics_actions
from src.core.hooks import card_targets_economy as targets
from src.core.legendary_planets import MECATOL_PLANETS
from src.core.map_anomalies import SUPERNOVA
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_AGENDA_VOTE_UNBLOCKABLE,
    POINT_COMBAT_ROLL_MODIFIER,
    POINT_FLEET_POOL_CAPACITY,
    POINT_FLEET_POOL_UNLIMITED,
    POINT_MOVEMENT_PASS_FOREIGN_SHIPS,
    POINT_MOVEMENT_ROUTE_BONUS,
    POINT_MOVEMENT_THROUGH_SUPERNOVA,
    POINT_OBJECTIVES_IGNORE_HOME_CONTROL,
    POINT_SPACE_CANNON_GRANTED,
    POINT_STRATEGY_TOKEN_FROM_REINFORCEMENTS,
    POINT_TACTICAL_ACTIVATE_OWN_TOKEN_NORMAL,
    POINT_TECHNOLOGY_VIRTUAL_PREREQUISITES,
    POINT_TRANSACTION_TRADABLE_RELICS,
    POINT_UNIT_IMMUNITY,
    SOURCE_EFFECT,
    SOURCE_RELIC,
    SOURCE_TECHNOLOGY,
    HookKind,
    HookSource,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.state_grid import grid_from_state
from src.core.strategy_cards import common as structures
from src.core.system_planets import board_planets
from src.core.unit_catalog import is_space_dock, is_space_unit, space_dock_base_types
from src.core.unit_ops import UnitCause

# Manifest sources - never a literal (R67.8; T-0120 review fix).
_MAW = variants.required_entry_source("absol_mawofworlds")
_NANOFORGE = variants.required_entry_source("absol_nanoforge")
_QUANTUMCORE = variants.required_entry_source("absol_quantumcore")
_QUANTUMCORE_TECH = "absol_techquantumcore"  # the technology the relic grants
_QUANTUMCORE_TECH_SOURCE = variants.required_entry_source(_QUANTUMCORE_TECH)
_EMELPAR = variants.required_entry_source("absol_emelpar")
_CONVERTER = variants.required_entry_source("absol_stellarconverter")
_THALNOS = variants.required_entry_source("absol_thalnos")
_LIGHTRAIL = variants.required_entry_source("bsp_lightrailordnance")
_LUXARCH = variants.required_entry_source("absol_luxarchtreatise")
_SYNCRETONE = variants.required_entry_source("absol_syncretone")
_PLENARY = variants.required_entry_source("absol_plenaryorbital")
_TYRANT = variants.required_entry_source("absol_tyrantslament")
# Thunder's Edge relic errata of the PAX set (T-0241).
_SILVER_FLAME = variants.required_entry_source("bsp_thesilverflame")
_ARMAMENTS = variants.required_entry_source("bsp_metalivoidarmaments")
_SHIELDING = variants.required_entry_source("bsp_metalivoidshielding")

_SILVER_RELIC = "thesilverflame"
_ARMAMENTS_RELIC = "metalivoidarmaments"
_SHIELDING_RELIC = "metalivoidshielding"
# The Silver Flame PAX permission (public scoring while controlling a planet in a home system).
_SILVER_SCORING = "relics:thesilverflame:scoring"
_SILVER_FLAME_WIN = 10  # "If the result is a 10"; the engine's d10 is 1-10
# Metali Void Armaments PAX: one hit on each result from this value up.
_ARMAMENTS_HITS_ON = 3
_FIGHTER = "fighter"

_LUXARCH_COMBAT = "relics:absol_luxarchtreatise:combat"
_LUXARCH_FLEET = "relics:absol_luxarchtreatise:fleet"
_SYNCRETONE_PASS = "relics:absol_syncretone:pass"
_LUXARCH_BONUS = 2  # "add +2 to the results of your ships' combat rolls"
_ORBITAL = "plenaryorbital"  # unit base type (assets/data/units/absol.json)
_ORBITAL_RELIC = "absol_plenaryorbital"
_LAMENT = "tyrantslament"
_LAMENT_RELIC = "absol_tyrantslament"

# Each card places ONE fixed piece (user decision 2026-12-07): purging the card takes the unit off
# the board (``relics.purge_relic``), and a clause that would move the card asks the unit's
# immunity first. One central link, so no module repeats the relic -> unit pair.
relics.link_unit(_ORBITAL_RELIC, _ORBITAL, variant=_PLENARY)
relics.link_unit(_LAMENT_RELIC, _LAMENT, variant=_TYRANT)


def _src(relic_id: str) -> HookSource:
    return HookSource(SOURCE_RELIC, relic_id)


def _own(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id


def _ready(state: GameState, player_id: str, relic_id: str) -> bool:
    return relics.is_ready(state, player_id, relic_id)


def _ready_ids(relic_id: str) -> Any:
    """FORBID hook returning ``{relic_id}`` while the relic is owned and ready."""

    def hook(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
        return {relic_id} if relics.is_ready(state, player_id, relic_id) else set()

    return hook


def _supernova_position(state: GameState, registry: StaticDataRegistry, position: str) -> bool:
    """Is ``position`` a supernova? The state's own system wins (its tile is static data); an
    untouched transit system falls back to the map grid bound by the app."""
    system = state.systems.get(position)
    if system is not None:
        definition = registry.systems.get(system.system_id)
        if definition is not None:
            return SUPERNOVA in definition.anomalies
    grid = board_graph.bound_grid()
    return grid is not None and SUPERNOVA in grid.anomalies_at(position)


# ============================================================ Maw of Worlds


def _maw_planets(state: GameState, player_id: str) -> list[str]:
    """Ready planet cards the player may exhaust (any number)."""
    exhausted = set(state.players[player_id].exhausted_planets)
    return [
        planet
        for planet in card_helpers.controlled_cards(state, player_id)
        if planet not in exhausted
    ]


def _prerequisites(registry: StaticDataRegistry, technology_id: str) -> int:
    tech = registry.technologies.get(technology_id)
    return len(technology.prerequisites(tech)) if tech is not None else 0


def _maw_techs(
    state: GameState, registry: StaticDataRegistry, player_id: str, planets: int
) -> list[Any]:
    owned = set(state.players[player_id].technologies)
    return [
        tech
        for tech in technology.tech_pool(state, registry, player_id).values()
        if tech.id not in owned and _prerequisites(registry, tech.id) <= planets
    ]


def _maw_legal(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> bool:
    """An offer only when some technology can be paid for with 0..N ready planets."""
    planets = len(_maw_planets(state, player_id))
    return any(
        _maw_techs(state, registry, player_id, count) for count in range(planets + 1)
    )


def maw_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Planets to exhaust, then a technology with as many prerequisites as planets chosen."""
    planets = [
        oi.option(planet, card_labels.describe_planet(state, registry, planet))
        for planet in _maw_planets(state, player_id)
    ]
    techs = [
        oi.option(tech.id, card_labels.describe_technology(tech))
        for tech in _maw_techs(state, registry, player_id, len(planets))
    ]
    return [
        oi.multi(
            "planets", "Planets to exhaust (one prerequisite per planet)", planets, 0,
            len(planets),
        ),
        oi.choice("technology", "Technology to gain", techs),
    ]


def _maw_condition(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    registry = rules_hooks.bound_registry()
    # The real status -> agenda transition fires ``{"phase": "agenda"}`` only (no player).
    return (
        ctx.get("phase") == "agenda"
        and _ready(state, player_id, "mawofworlds")
        and registry is not None
        and _maw_legal(state, registry, player_id)
    )


@on_event(
    GameEvent.PHASE,
    Moment.START,
    _src("mawofworlds"),
    optional=True,
    where={"phase": "agenda"},
    condition=_maw_condition,
    covers="relics:mawofworlds",
    label="Maw of Worlds: purge to gain a technology with as many prerequisites as planets",
    inputs=maw_inputs,
    variant=_MAW,
)
def maw_of_worlds_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Maw of Worlds (PAX): At the start of the agenda phase, you may purge this card and exhaust
    any number of your planets to gain a technology with the same number of prerequisites.

    The prerequisites are the PRICE only: the technology is granted directly, so its own
    prerequisites are not checked (C_relics maw-of-worlds 1).
    """
    registry = rules_hooks.bound_registry()
    params = ctx.get("params", {})
    planets = list(params.get("planets", []))
    if len(set(planets)) != len(planets) or any(
        planet not in _maw_planets(state, player_id) for planet in planets
    ):
        raise ValueError("Exhaust ready planets you control ('planets').")
    tech_id = str(params.get("technology", ""))
    allowed = {tech.id for tech in _maw_techs(state, registry, player_id, len(planets))}
    if tech_id not in allowed or _prerequisites(registry, tech_id) != len(planets):
        raise ValueError(
            "Choose a technology you do not own with exactly as many prerequisites as planets "
            "exhausted ('technology')."
        )
    relics.purge_relic(state, player_id, "mawofworlds")
    if planets:
        exhaust.exhaust_planets(state, player_id, planets)
    technology.grant_technology(state, player_id, tech_id)


_MAW_RELIC = "mawofworlds"


def _maw_paid(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Does ``ctx`` name a card of ``player_id`` that has just been exhausted?"""
    if ctx.get("player") != player_id:
        return False
    card = str(ctx.get("card") or "")
    kind = str(ctx.get("kind") or "")
    player = state.players.get(player_id)
    if player is None or not card:
        return False
    if kind == exhaust.EXHAUST_KIND_TECHNOLOGY:
        return card in player.exhausted_technologies
    if kind == exhaust.EXHAUST_KIND_LEGENDARY:
        return card in player.exhausted_legendaries
    return False


def _maw_substitute_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Ready Maw of Worlds and a technology / legendary card just paid a cost?

    The other card must be ready and able to be exhausted (C_relics "Maw of Worlds": an exhausted
    card cannot be paid for again), so the offer appears only for a card that is exhausted now.
    """
    return _maw_paid(state, player_id, ctx) and relics.is_ready(state, player_id, _MAW_RELIC)


@on_event(
    GameEvent.COMPONENT_EXHAUSTED,
    Moment.AFTER,
    _src(_MAW_RELIC),
    optional=True,
    condition=_maw_substitute_ready,
    covers=f"relics:{_MAW_RELIC}",
    label="Maw of Worlds: exhaust this card instead",
    variant=_MAW,
)
def maw_substitute(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Maw of Worlds (PAX): When you would exhaust a technology or legendary planet card, you may
    exhaust this card instead.

    ``core/exhaust`` exhausts the card first (a cost is never left unpaid) and then offers the
    swap to every listener; accepting exhausts Maw and readies the card again. One central
    announcement, so no caller names the relic (R67.8).
    """
    kind = str(ctx.get("kind") or "")
    card = str(ctx.get("card") or "")
    if not _maw_paid(state, player_id, ctx):
        return  # another effect already readied the card: nothing left to pay for
    if not relics.is_ready(state, player_id, _MAW_RELIC):
        raise ValueError("Maw of Worlds is exhausted.")
    exhaust.exhaust_relic(state, player_id, _MAW_RELIC)
    exhaust.ready_substituted(state, player_id, kind, card)


# ============================================================ Nano-Forge


def _nanoforge_attached(state: GameState, player_id: str) -> list[str]:
    return [
        planet
        for planet in card_helpers.controlled(state, player_id)
        if "nanoforge" in state.planet_attachments.get(planet, [])
    ]


def _nanoforge_ready(state: GameState, player_id: str) -> bool:
    return bool(_nanoforge_attached(state, player_id)) and (
        "nanoforge" not in state.players[player_id].exhausted_relics
    )


@register_effect_inputs("relics:nanoforge", variant=_NANOFORGE)
def nanoforge_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """Own non-legendary, non-home planets the card can be attached to."""
    return [
        oi.choice(
            "planet", "Planet to attach Nano-Forge to",
            [
                oi.option(
                    planet,
                    card_labels.describe_planet(
                        state, registry, planet, effect="+2 resources, +2 influence, legendary"
                    ),
                )
                for planet in relics_actions.nanoforge_planets(state, registry, player_id)
            ],
        )
    ]


@register_effect("relics:nanoforge", variant=_NANOFORGE)
def nanoforge(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Nano-Forge (PAX): ACTION: Attach this card to a non-legendary, non-home planet you control.
    Its resource and influence values are increased by 2 and it is a legendary planet. Take the
    corresponding legendary planet ability card. This action cannot be performed once attached.

    The ability card is this card's own RECONSTRUCTION MATRIX reminder: the relic stays attached
    to the planet (``planet_attachments``), so no separate card object is created.
    """
    from src.core import exploration

    planet = params.get("planet")
    if not isinstance(planet, str) or planet not in relics_actions.nanoforge_planets(
        state, registry, player_id
    ):
        raise ValueError("Choose 1 non-legendary, non-home planet you control ('planet').")
    relics.detach(state, player_id, "nanoforge")
    exploration.attach_to_planet(state, planet, "nanoforge")


def _reconstruction_planets(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> list[str]:
    planets = ctx.get("planets")
    wanted = set(planets) if isinstance(planets, (list, tuple, set)) else set()
    return [planet for planet in _nanoforge_attached(state, player_id) if planet in wanted]


def reconstruction_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [
        oi.choice(
            "planet", "Planet Nano-Forge readies",
            [
                oi.option(planet, card_labels.describe_planet(state, registry, planet))
                for planet in _reconstruction_planets(state, player_id, ctx)
            ],
        )
    ]


# The attached card is no longer in ``player.relics`` (``relics.detach``), so a
# ``SOURCE_RELIC`` hook would never be owned after a real attach; a declared rule source
# (the Obsidian secret-limit trim precedent) is owned while the condition - an attached,
# ready Nano-Forge on a planet the player controls - holds.
_RECONSTRUCTION_SOURCE = rules_hooks.declare_rule_source("nanoforge_reconstruction")


@on_event(
    GameEvent.PLANETS_EXHAUSTED,
    Moment.WHEN,
    _RECONSTRUCTION_SOURCE,
    optional=True,
    condition=lambda s, pid, ctx: (
        _nanoforge_ready(s, pid) and bool(_reconstruction_planets(s, pid, ctx))
    ),
    covers="relics:nanoforge",
    label="Nano-Forge: exhaust to ready the planet it is attached to",
    inputs=reconstruction_inputs,
    variant=_NANOFORGE,
)
def reconstruction_matrix(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Nano-Forge (PAX), RECONSTRUCTION MATRIX: After you exhaust the planet Nano-Forge is
    attached to, you may exhaust this card to ready that planet.
    """
    planet = ctx.get("params", {}).get("planet")
    if not isinstance(planet, str) or planet not in _reconstruction_planets(
        state, player_id, ctx
    ):
        raise ValueError("Choose the planet Nano-Forge is attached to ('planet').")
    if not _nanoforge_ready(state, player_id):
        raise ValueError("Nano-Forge is exhausted.")
    exhaust.exhaust_relic(state, player_id, "nanoforge")
    exhaust.ready_planets(state, player_id, [planet])


# ============================================================ Scepter of Emelpar


register(
    POINT_STRATEGY_TOKEN_FROM_REINFORCEMENTS,
    _src("emelpar"),
    HookKind.FORBID,
    covers="relics:emelpar",
    variant=_EMELPAR,
)(_ready_ids("emelpar"))


def _own_strategy_card(state: GameState, player_id: str) -> int | None:
    cards = state.players[player_id].strategy_cards
    return int(cards[0]) if cards else None


def _scepter_blocker(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    del registry
    if _own_strategy_card(state, player_id) is None:
        return "You have no strategy card to ready."
    from src.core import command_tokens

    # The ACTION's strategy-pool token may be paid from reinforcements through the card's own
    # exhaust ability (C_relics scepter-of-emelpar/6), so a pool token is not the only source;
    # the central source list already knows both routes.
    if not command_tokens.strategy_token_sources(state, player_id):
        return (
            "You need 1 command token in your strategy pool (or in reinforcements "
            "through the Scepter)."
        )
    return None


relic_actions.blocker("emelpar", variant=_EMELPAR)(_scepter_blocker)


@register_effect_inputs("relics:emelpar", variant=_EMELPAR)
def scepter_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """The ACTION's token source (pool or reinforcements through the Scepter's own exhaust)."""
    del registry
    from src.core import command_tokens

    return command_tokens.strategy_token_input(state, player_id)


@register_effect("relics:emelpar", variant=_EMELPAR)
def scepter_action(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Scepter of Emelpar (PAX): ACTION: Spend a token from your strategy pool and purge this card
    to ready your strategy card.

    The token goes through the ONE central spend (``command_tokens.spend_strategy_token``), so
    "after you spend a token from your strategy pool" effects (PAX Magmus) resolve as usual.
    With ``token_source="scepter"`` the cost is paid from reinforcements through the card's own
    exhaust ability before the purge (C_relics scepter-of-emelpar/6: the token cost is paid
    before the card is purged), so no pool token is spent and Magmus does not trigger.
    """
    del registry
    from src.core import command_tokens

    card = _own_strategy_card(state, player_id)
    if card is None:
        raise ValueError("You have no strategy card to ready.")
    command_tokens.spend_strategy_token(state, player_id, source=params.get("token_source"))
    relics.purge_relic(state, player_id, "emelpar")
    exhaust.ready_strategy_card(state, player_id, card)


# ============================================================ Stellar Converter


def _converter_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str]]:
    """``(planet, position)`` targets: non-home planets other than Mecatol Rex in a system that
    CONTAINS or is adjacent to one of the player's units with BOMBARDMENT (PAX text).

    Legendary planets are legal targets. A planet the player controls is not (official note,
    R59.5) and the planet must be on the board.
    """
    sources = {s.position for s in targets.bombardment_systems(state, registry, player_id)}
    if not sources:
        return []
    state_grid = grid_from_state(state, registry)
    near: set[str] = set(sources)
    for src in sources:
        reach = set(board_graph.adjacent_positions(src))
        if src in state_grid.positions:
            reach |= state_grid.neighbors(src)
        near |= reach
    homes = targets.home_planet_ids(state, registry)
    result: list[tuple[str, str]] = []
    for position, planet in board_planets(state, registry):
        if (
            planet in homes
            or planet in MECATOL_PLANETS
            or custodians.is_mecatol_position(state, position)
            or position not in near
        ):
            continue
        system = state.systems.get(position)
        if system is not None and system.planet_owners.get(planet) == player_id:
            continue
        result.append((planet, position))
    return result


@register_effect_inputs("relics:stellarconverter", variant=_CONVERTER)
def converter_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    options = []
    for planet, position in _converter_planets(state, registry, player_id):
        system = state.systems.get(position)
        owner = system.planet_owners.get(planet) if system is not None else None
        effect = (
            f"destroyed (controlled by {card_labels.describe_player(state, registry, owner)})"
            if owner in state.players
            else "destroyed"
        )
        options.append(
            oi.option(planet, card_labels.describe_planet(state, registry, planet, effect=effect))
        )
    return [oi.choice("planet", "Planet to destroy", options)]


@register_effect("relics:stellarconverter", variant=_CONVERTER)
def stellar_converter_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Stellar Converter (PAX): ACTION: Choose 1 non-home planet other than Mecatol Rex in a system
    that contains or is adjacent to 1 or more of your units that have BOMBARDMENT; destroy all units
    on that planet and purge its attachments, its planet card, and its legendary planet ability
    card(s). Then, place the destroyed planet token on that planet and purge this card.
    """
    planet = params.get("planet")
    if not isinstance(planet, str) or planet not in {
        p for p, _pos in _converter_planets(state, registry, player_id)
    }:
        raise ValueError(
            "Choose a non-home planet (not Mecatol Rex) in a system that contains or is adjacent "
            "to your unit with BOMBARDMENT ('planet')."
        )
    relics_actions.destroy_planet(state, registry, planet)
    relics.purge_relic(state, player_id, "stellarconverter")


@register(
    POINT_MOVEMENT_THROUGH_SUPERNOVA, _src("stellarconverter"), HookKind.PERMIT,
    covers="relics:stellarconverter", variant=_CONVERTER,
)
def converter_through_supernova(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """Stellar Converter (PAX): Your ships may ignore the effects of supernovas."""
    return True


@register(
    POINT_MOVEMENT_ROUTE_BONUS, _src("stellarconverter"), HookKind.MODIFY,
    covers="relics:stellarconverter", variant=_CONVERTER,
)
def converter_supernova_bonus(
    state: GameState, _player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Stellar Converter (PAX): When your ships move out of or through a supernova, apply +1 to
    their move value (the target of the route never counts, like a gravity rift)."""
    route = ctx.get("route")
    registry = rules_hooks.bound_registry()
    if not isinstance(route, (list, tuple)) or registry is None:
        return 0
    return 1 if any(
        _supernova_position(state, registry, str(position)) for position in route[:-1]
    ) else 0


# ============================================================ The Crown of Thalnos


def _thalnos_capacity(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> int:
    """Capacity of the player's SHIPS in the active system ("a number of dice up to ...").

    Only ships count (C_relics "The Crown of Thalnos"): a space dock - the Plenary Orbital
    included - is a structure and adds no dice, so the report's dock allowance is NOT used.
    """
    position = state.active_system
    if position is None or position not in state.systems:
        return 0
    return capacity.ship_capacity(state, registry, position, player_id)


def _thalnos_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    combat = state.active_combat
    return (
        ctx.get("kind") == "space"
        and combat is not None
        and player_id in (combat.attacker, combat.defender)
        and _ready(state, player_id, "thalnos")
        and state.active_system is not None
    )


def thalnos_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    most = _thalnos_capacity(state, registry, player_id)
    if most <= 0:
        return []
    return [
        oi.number(
            "dice", "Dice placed on The Crown of Thalnos", 1, most,
            "Up to the capacity of your ships in the active system.", auto=most,
        )
    ]


@on_event(
    GameEvent.COMBAT,
    Moment.START,
    _src("thalnos"),
    optional=True,
    condition=_thalnos_ready,
    covers="relics:thalnos",
    label="The Crown of Thalnos: exhaust to place dice on the card",
    inputs=thalnos_inputs,
    variant=_THALNOS,
)
def thalnos_dice(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The Crown of Thalnos (PAX): At the start of combat, you may exhaust this card to place a
    number of dice up to the capacity of your ships in the active system on this card.

    ``battle.roll_round`` rolls them each combat round: 5-10 = 1 hit for the owner, 1-4 = 1 hit
    for the opponent; the dice are dropped with the combat.
    """
    registry = rules_hooks.bound_registry()
    count = ctx.get("params", {}).get("dice")
    if not isinstance(count, int) or isinstance(count, bool):
        raise ValueError("Choose how many dice to place on The Crown of Thalnos ('dice').")
    most = _thalnos_capacity(state, registry, player_id)
    if count < 1 or count > most:
        raise ValueError(f"Place between 1 and {most} dice on The Crown of Thalnos.")
    combat = state.active_combat
    if combat is None:
        raise ValueError("There is no combat to place dice for.")
    exhaust.exhaust_relic(state, player_id, "thalnos")
    combat.thalnos_dice = {**combat.thalnos_dice, player_id: count}


# ============================================================ Lightrail Ordnance


@register(
    POINT_SPACE_CANNON_GRANTED, _src("lightrailordnance"), HookKind.FORBID,
    covers="relics:lightrailordnance", variant=_LIGHTRAIL,
)
def lightrail_grant(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> set[str]:
    """Lightrail Ordnance (PAX): Your space docks gain SPACE CANNON 5 (x2). You may use your space
    docks' SPACE CANNON against ships that are adjacent to their systems."""
    return {"spacedock:5:2"}


_LIGHTRAIL_RELIC = "lightrailordnance"

relic_actions.declare_any_time(_LIGHTRAIL_RELIC, variant=_LIGHTRAIL)


def _lightrail_docks(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str, str]]:
    """``(position, zone, base type)`` of the player's space docks on the board.

    "Your space docks" includes the Plenary Orbital (C_relics "Lightrail Ordnance": the Plenary
    counts as a space dock for every rule), so the data's ``countsAs`` list decides.
    """
    dock_types = set(space_dock_base_types(registry))
    found: list[tuple[str, str, str]] = []
    for position, system in sorted(state.systems.items()):
        for base_type, count in sorted(system.space_units.get(player_id, {}).items()):
            if count > 0 and base_type in dock_types:
                found.append((position, "space", base_type))
        for planet, by_player in sorted(system.planet_units.items()):
            for base_type, count in sorted(by_player.get(player_id, {}).items()):
                if count > 0 and base_type in dock_types:
                    found.append((position, planet, base_type))
    return found


def _lightrail_dock_label(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    zone: str,
    base_type: str,
) -> str:
    place = (
        card_labels.describe_system(state, registry, position)
        if zone == "space"
        else f"{card_labels.planet_name(registry, zone)} "
        f"({card_labels.describe_system(state, registry, position)})"
    )
    return f"{fleet_pool.unit_name(state, registry, player_id, base_type)} - {place}"


def _lightrail_blocker(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    if not _lightrail_docks(state, registry, player_id):
        return "You have no space dock on the board to destroy."
    return None


relic_actions.blocker(_LIGHTRAIL_RELIC, variant=_LIGHTRAIL)(_lightrail_blocker)


@register_effect_inputs(f"relics:{_LIGHTRAIL_RELIC}", variant=_LIGHTRAIL)
def lightrail_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """The player's space docks on the game board, one option each."""
    return [
        oi.choice(
            "dock", "Space dock to destroy",
            [
                oi.option(
                    f"{position}|{zone}|{base_type}",
                    _lightrail_dock_label(
                        state, registry, player_id, position, zone, base_type
                    ),
                )
                for position, zone, base_type in _lightrail_docks(
                    state, registry, player_id
                )
            ],
        )
    ]


@register_effect(f"relics:{_LIGHTRAIL_RELIC}", variant=_LIGHTRAIL)
def lightrail_purge(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Lightrail Ordnance (PAX): You may purge this card at any time to destroy 1 of your space
    docks on the game board. If you do, destroy all ships in its system's space area.

    "All ships" has no owner: every ship in that system's space area is destroyed, the Plenary
    Orbital included when it is the chosen dock, and Tyrant's Lament (C_relics "Lightrail
    Ordnance": a relic is not an action card, so its immunity does not apply).
    """
    choice = str(params.get("dock") or "")
    docks = {
        f"{position}|{zone}|{base_type}"
        for position, zone, base_type in _lightrail_docks(state, registry, player_id)
    }
    if choice not in docks:
        raise ValueError("Choose 1 of your space docks on the game board ('dock').")
    position, zone, base_type = choice.split("|", 2)
    relics.purge_relic(state, player_id, _LIGHTRAIL_RELIC)
    system = state.systems[position]
    unit_ops.remove_units(
        state, system, zone, player_id, base_type, 1, UnitCause.DESTROYED
    )
    system = state.systems[position]  # the dock's loss may settle planet control
    ships = {owner: dict(units) for owner, units in system.space_units.items()}
    _lightrail_run(state, {
        "tag": _LIGHTRAIL_TAG,
        "position": position,
        "owners": sorted(owner for owner in ships if ships[owner]),
        "index": 0,
    })


_LIGHTRAIL_TAG = "relics:lightrail:destroy_ships"


def _lightrail_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Destroys every ship in the system, one owner at a time (T-0242)."""
    position = str(resume.get("position") or "")
    owners = [str(owner) for owner in resume.get("owners") or ()]
    index = int(resume.get("index") or 0)
    if resume.get(destruction.RESUMED_KEY):
        index += 1  # the paused owner's removal ran before this continuation
    system = state.systems.get(position)
    if system is None:
        return False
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
            state, position, "space", owner, ships, ships=True,
            resume={
                **dict(resume), "index": spot, destruction.REMOVED_KEY: {},
            },
        ):
            return True
    return False


@destruction.register_continuation(_LIGHTRAIL_TAG)
def _lightrail_continuation(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    _lightrail_run(state, resume)
    return state


# ============================================================ Luxarch Treatise


register(
    POINT_TACTICAL_ACTIVATE_OWN_TOKEN_NORMAL, _src("absol_luxarchtreatise"), HookKind.FORBID,
    covers="relics:absol_luxarchtreatise", variant=_LUXARCH,
)(_ready_ids("absol_luxarchtreatise"))


def _luxarch_placeable(state: GameState, player_id: str) -> bool:
    return "absol_luxarchtreatise" in state.players[player_id].relics


@on_event(
    GameEvent.SYSTEM_ACTIVATED,
    Moment.AFTER,
    _src("absol_luxarchtreatise"),
    optional=True,
    condition=lambda s, pid, ctx: ctx.get("player") == pid and _luxarch_placeable(s, pid),
    covers="relics:absol_luxarchtreatise",
    label="Luxarch Treatise: ignore your fleet pool limit and add +2 to your combat rolls",
    variant=_LUXARCH,
)
def luxarch_placed(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Luxarch Treatise (PAX): When you activate a system, you may place this card next to the game
    board. If you do, you may ignore your fleet pool limit and add +2 to the results of your ships'
    combat rolls in the active system. At the end of that action, purge this card.

    Placed next to the board the card is OUT of the play area (C_relics "Luxarch Treatise",
    user 2026-12-07): it leaves ``player.relics``, so Neuraloop is not offered it and no relic
    effect reaches it; ``luxarch_purge`` takes it out of the game at the end of the action.
    """
    if state.active_system is None:
        raise ValueError("There is no active system to apply the Luxarch Treatise to.")
    active_effects.add_effect(
        state, _LUXARCH_COMBAT, Duration.TACTICAL_ACTION, owner=player_id
    )
    active_effects.add_effect(
        state, _LUXARCH_FLEET, Duration.TACTICAL_ACTION, owner=player_id
    )
    relics.place_out_of_play(state, player_id, "absol_luxarchtreatise")


@register(POINT_FLEET_POOL_UNLIMITED, HookSource(SOURCE_EFFECT, _LUXARCH_FLEET), HookKind.PERMIT)
def luxarch_fleet(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """Luxarch Treatise (PAX): you may ignore your fleet pool limit (this tactical action)."""
    return True


@register(POINT_COMBAT_ROLL_MODIFIER, HookSource(SOURCE_EFFECT, _LUXARCH_COMBAT), HookKind.MODIFY)
def luxarch_combat(state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> int:
    """Luxarch Treatise (PAX): +2 to your ships' combat rolls in the active system."""
    if ctx.get("position") != state.active_system:
        return 0
    return _LUXARCH_BONUS


@on_event(
    GameEvent.TACTICAL_ACTION,
    Moment.END,
    HookSource(SOURCE_EFFECT, _LUXARCH_COMBAT),
    covers="relics:absol_luxarchtreatise",
    label="Luxarch Treatise: purge at the end of the action",
    variant=_LUXARCH,
)
def luxarch_purge(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Luxarch Treatise (PAX): At the end of that action, purge this card."""
    player = state.players[player_id]
    if (
        "absol_luxarchtreatise" in player.relics
        or "absol_luxarchtreatise" in player.placed_relics
    ):
        relics.purge_relic(state, player_id, "absol_luxarchtreatise")


# ============================================================ The Syncretone


@relic_planets.register("absol_syncretone", variant=_SYNCRETONE, spendable=False)
def syncretone_value(state: GameState, _registry: Any, _player_id: str) -> int:
    """The Syncretone (PAX): "as if it were a planet with an influence value equal to the number
    of players" - voting only, never a resource/influence card to spend."""
    return len(state.players)


@register(
    POINT_AGENDA_VOTE_UNBLOCKABLE, _src("absol_syncretone"), HookKind.PERMIT,
    covers="relics:absol_syncretone", variant=_SYNCRETONE,
)
def syncretone_unblockable(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """The Syncretone (PAX): "... even if you are prevented from voting." """
    return True


@on_event(
    GameEvent.SYSTEM_ACTIVATED,
    Moment.AFTER,
    _src("absol_syncretone"),
    optional=True,
    condition=lambda s, pid, ctx: (
        ctx.get("player") == pid and _ready(s, pid, "absol_syncretone")
    ),
    covers="relics:absol_syncretone",
    label="The Syncretone: purge to move through other players' ships",
    variant=_SYNCRETONE,
)
def syncretone_purge(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Syncretone (PAX): After you activate a system, you may purge this card. If you do, your
    ships may move through other players' ships during this tactical action."""
    relics.purge_relic(state, player_id, "absol_syncretone")
    active_effects.add_effect(
        state, _SYNCRETONE_PASS, Duration.TACTICAL_ACTION, owner=player_id
    )


@register(POINT_MOVEMENT_PASS_FOREIGN_SHIPS, HookSource(SOURCE_EFFECT, _SYNCRETONE_PASS),
          HookKind.PERMIT)
def syncretone_pass(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """The Syncretone (PAX): ships may move through other players' ships this action."""
    return True


# ============================================================ The Quantumcore


@on_event(
    GameEvent.COMPONENT_GAINED,
    Moment.WHEN,
    _src("quantumcore"),
    where={"component": "relics:quantumcore"},
    condition=_own,
    covers="relics:quantumcore",
    label="The Quantumcore: gain the Quantumcore technology",
    variant=_QUANTUMCORE,
)
def quantumcore_gained_pax(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Quantumcore (PAX): Gain the following technology immediately: [Cybernetic][Warfare] ...

    The printed text is the Absol technology Quantumcore; its abilities are registered on the
    technology below. A purged copy cannot be gained again.
    """
    player = state.players[player_id]
    if _QUANTUMCORE_TECH not in player.purged_technologies:
        technology.grant_technology(state, player_id, _QUANTUMCORE_TECH)


def _tech_src() -> HookSource:
    return HookSource(SOURCE_TECHNOLOGY, _QUANTUMCORE_TECH)


@register(
    POINT_TECHNOLOGY_VIRTUAL_PREREQUISITES, _tech_src(), HookKind.MODIFY,
    covers=f"technologies:{_QUANTUMCORE_TECH}", variant=_QUANTUMCORE_TECH_SOURCE,
)
def quantumcore_virtual_prerequisite(
    _state: GameState, _player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Quantumcore (PAX): one technology that is both red and yellow (C_relics/quantumcore/2).

    ``technology.owned_colors`` counts the technology once, under ``tech_color`` (its first
    printed colour); this supplies each remaining printed colour of its ``types`` as a virtual
    prerequisite, so a later research sees one prerequisite of each colour while generic
    technology counts (``owned_colors``, objectives) still see ONE technology.
    """
    registry = rules_hooks.bound_registry()
    tech = registry.technologies.get(_QUANTUMCORE_TECH) if registry is not None else None
    if tech is None:
        return 0
    color = ctx.get("color")
    if color not in technology.COLORS or color not in tech.types:
        return 0
    if color == technology.tech_color(tech):
        return 0  # already counted by owned_colors
    return 1


def _movable_structures() -> list[str]:
    """Structure base types the Quantumcore may move: the printed ones plus every space dock
    (the Plenary Orbital counts as one; C_relics "The Quantumcore": any structure)."""
    found = set(structures.STRUCTURE_LIMIT_PER_PLANET)
    registry = rules_hooks.bound_registry()
    if registry is not None:
        found.update(space_dock_base_types(registry))
    return sorted(found)


def _structure_sources(
    state: GameState, player_id: str
) -> list[tuple[str, str, str]]:
    """``(position, zone, base type)`` of the player's structures in systems WITHOUT their
    command token (the Quantumcore's move source)."""
    movable = set(_movable_structures())
    result: list[tuple[str, str, str]] = []
    for position, system in sorted(state.systems.items()):
        if player_id in system.command_tokens:
            continue
        for base_type, count in sorted(system.space_units.get(player_id, {}).items()):
            if count > 0 and base_type in movable:
                result.append((position, "space", base_type))
        for planet, by_player in sorted(system.planet_units.items()):
            for base_type, count in sorted(by_player.get(player_id, {}).items()):
                if count > 0 and base_type in movable:
                    result.append((position, planet, base_type))
    return result


def _structure_targets(state: GameState, player_id: str) -> list[tuple[str, str]]:
    """``(planet, base type)`` you control in the active system where that structure fits.

    The Plenary Orbital only moves to a planet that satisfies its DEPLOY conditions
    (C_relics "The Quantumcore": non-home, not Mecatol Rex, no space dock - the same list the
    DEPLOY offer uses), so the two routes never disagree.
    """
    system = state.systems.get(state.active_system or "")
    if system is None:
        return []
    orbital_planets = set(_orbital_planets(state, player_id))
    result: list[tuple[str, str]] = []
    for planet, owner in sorted(system.planet_owners.items()):
        if owner != player_id:
            continue
        for base_type in _movable_structures():
            if base_type == _ORBITAL:
                if planet not in orbital_planets:
                    continue
            elif structures.structure_problem(
                state, player_id, planet, base_type, from_board=True
            ) is not None:
                continue
            result.append((planet, base_type))
    return result


def _quantumcore_moves(state: GameState, player_id: str) -> bool:
    movable = {base_type for _pos, _zone, base_type in _structure_sources(state, player_id)}
    return any(base_type in movable for _planet, base_type in _structure_targets(state, player_id))


def quantumcore_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    sources = [
        oi.option(
            f"{position}|{zone}|{base_type}",
            f"{base_type.upper()} from {card_labels.describe_system(state, registry, position)}",
        )
        for position, zone, base_type in _structure_sources(state, player_id)
    ]
    targets_ = [
        oi.option(
            f"{planet}|{base_type}",
            f"{base_type.upper()} on {card_labels.planet_name(registry, planet)}",
        )
        for planet, base_type in _structure_targets(state, player_id)
    ]
    return [
        oi.choice("source", "Structure to move", sources),
        oi.choice("target", "Planet in the active system", targets_),
    ]


@on_event(
    GameEvent.SYSTEM_ACTIVATED,
    Moment.AFTER,
    _tech_src(),
    optional=True,
    condition=lambda s, pid, ctx: ctx.get("player") == pid and _quantumcore_moves(s, pid),
    covers=f"technologies:{_QUANTUMCORE_TECH}",
    label="Quantumcore: move 1 structure into the active system",
    inputs=quantumcore_inputs,
    variant=_QUANTUMCORE_TECH_SOURCE,
)
def quantumcore_move(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Quantumcore (PAX): During the movement step of your tactical actions, you may move 1 of
    your structures from a system that does not contain 1 of your command tokens to a planet you
    control in the active system."""
    params = ctx.get("params", {})
    source = params.get("source")
    target = params.get("target")
    if not isinstance(source, str) or not isinstance(target, str):
        raise ValueError("Choose a structure and its planet ('source', 'target').")
    parts = source.split("|")
    if len(parts) != 3 or tuple(parts) not in _structure_sources(state, player_id):
        raise ValueError("That structure cannot move ('source').")
    position, zone, base_type = parts
    planet = target.split("|", 1)[0]
    if (planet, base_type) not in _structure_targets(state, player_id):
        raise ValueError("Choose a planet you control in the active system ('target').")
    active = state.systems.get(state.active_system or "")
    if active is None:
        raise ValueError("There is no active system for the structure.")
    unit_ops.remove_units(
        state, state.systems[position], zone, player_id, base_type, 1, UnitCause.MOVED
    )
    unit_ops.place_units(state, active, planet, player_id, base_type, 1, UnitCause.MOVED)


def _units_on(system: SystemState, planet: str, player_id: str) -> dict[str, int]:
    return system.planet_units.get(planet, {}).get(player_id, {})


def _return_choices(state: GameState, player_id: str) -> list[tuple[str, str]]:
    """``(planet, structure)``: planets an opponent just committed to that hold your structures."""
    inv = state.invasion
    if inv is None or inv.attacker == player_id:
        return []
    system = state.systems.get(inv.position)
    if system is None:
        return []
    structures_here = set(_movable_structures())
    return [
        (planet, base_type)
        for planet in sorted(inv.last_commit)
        for base_type, count in sorted(_units_on(system, planet, player_id).items())
        if count > 0 and base_type in structures_here
    ]


def quantumcore_return_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [
        oi.choice(
            "structure", "Structure to destroy",
            [
                oi.option(
                    f"{planet}|{base_type}",
                    f"{base_type.upper()} on {card_labels.planet_name(registry, planet)}",
                )
                for planet, base_type in _return_choices(state, player_id)
            ],
        )
    ]


@on_event(
    GameEvent.UNITS_COMMITTED,
    Moment.AFTER,
    _tech_src(),
    optional=True,
    condition=lambda s, pid, ctx: ctx.get("player") != pid and bool(_return_choices(s, pid)),
    covers=f"technologies:{_QUANTUMCORE_TECH}",
    label="Quantumcore: destroy a structure to return the committed units to space",
    inputs=quantumcore_return_inputs,
    variant=_QUANTUMCORE_TECH_SOURCE,
)
def quantumcore_return(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Quantumcore (PAX): When an opponent commits ground forces to a planet that contains 1 or
    more of your structures, you may destroy 1 structure on that planet to return the committed
    units to the space area. If you do, purge this card.

    The return is the central Parley one (``invasion.parley_return``): the closest official
    ruling, so the returned units cannot land on another planet in this invasion. "This card" is
    the technology and the relic that granted it.
    """
    planet, _sep, base_type = str(ctx.get("params", {}).get("structure", "")).partition("|")
    if (planet, base_type) not in _return_choices(state, player_id):
        raise ValueError(
            "Choose one of your structures on a planet just committed to ('structure')."
        )
    inv = state.invasion
    assert inv is not None
    unit_ops.remove_units(
        state, state.systems[inv.position], planet, player_id, base_type, 1, UnitCause.DESTROYED
    )
    invasion.parley_return(state, planet)
    technology.purge_technology(state, player_id, _QUANTUMCORE_TECH)
    if "quantumcore" in state.players[player_id].relics:
        relics.purge_relic(state, player_id, "quantumcore")


# ============================================================ Plenary Orbital


def _orbital_position(state: GameState, player_id: str) -> str | None:
    for position, system in state.systems.items():
        if system.space_units.get(player_id, {}).get(_ORBITAL, 0) > 0:
            return position
        for by_player in system.planet_units.values():
            if by_player.get(player_id, {}).get(_ORBITAL, 0) > 0:
                return position
    return None


def _orbital_value(field: str) -> int:
    """A number of the orbital's own unit card (``assets/data/units/absol.json``)."""
    registry = rules_hooks.bound_registry()
    unit = registry.units.get(_ORBITAL) if registry is not None else None
    return int(getattr(unit, field) or 0) if unit is not None else 0


def _orbital_planets(state: GameState, player_id: str) -> list[str]:
    """Controlled planets of the active system other than a home planet, Mecatol Rex, one with a
    space dock, or a planet where a structure may not be placed."""
    from src.core import planet_stats, rules_hooks
    from src.core.strategy_cards.common import DMZ_ATTACHMENT

    registry = rules_hooks.bound_registry()
    position = state.active_system
    system = state.systems.get(position) if position is not None else None
    if system is None or registry is None:
        return []
    homes = targets.home_planet_ids(state, registry)
    result: list[str] = []
    for planet, owner in sorted(system.planet_owners.items()):
        if owner != player_id or planet in homes or planet in MECATOL_PLANETS:
            continue
        if custodians.is_mecatol_position(state, position or ""):
            continue
        if planet_stats.is_space_station(registry, planet):
            continue
        if DMZ_ATTACHMENT in state.planet_attachments.get(planet, []):
            continue
        units = system.planet_units.get(planet, {})

        reg = rules_hooks.bound_registry()
        if reg is None:
            has_dock = any(
                count > 0 and bt == "spacedock"
                for by_player in units.values()
                for bt, count in by_player.items()
            )
        else:
            has_dock = any(
                count > 0 and is_space_dock(bt, reg)
                for by_player in units.values()
                for bt, count in by_player.items()
            )
        if has_dock:
            continue
        result.append(planet)
    return result


def _orbital_can_deploy(state: GameState, player_id: str) -> bool:
    return (
        _ORBITAL_RELIC in state.players[player_id].relics
        and _orbital_position(state, player_id) is None
        and bool(_orbital_planets(state, player_id))
    )


def orbital_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [
        oi.choice(
            "planet", "Planet for the Plenary Orbital",
            [
                oi.option(planet, card_labels.describe_planet(state, registry, planet))
                for planet in _orbital_planets(state, player_id)
            ],
        )
    ]


@on_event(
    GameEvent.SYSTEM_ACTIVATED,
    Moment.AFTER,
    _src(_ORBITAL_RELIC),
    optional=True,
    condition=lambda s, pid, ctx: ctx.get("player") == pid and _orbital_can_deploy(s, pid),
    covers=f"relics:{_ORBITAL_RELIC}",
    label="Plenary Orbital: DEPLOY",
    inputs=orbital_inputs,
    variant=_PLENARY,
)
def plenary_deploy(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Plenary Orbital (PAX): DEPLOY: After you activate a system, you may place this space dock on
    a non-home planet you control in that system other than Mecatol Rex and which does not contain
    a space dock."""
    planet = ctx.get("params", {}).get("planet")
    if not isinstance(planet, str) or planet not in _orbital_planets(state, player_id):
        raise ValueError("Choose a legal planet in the active system ('planet').")
    position = state.active_system
    system = state.systems.get(position or "")
    if system is None:
        raise ValueError("There is no active system to deploy into.")
    unit_ops.place_units(state, system, planet, player_id, _ORBITAL, 1, UnitCause.PLACED)


@register(
    POINT_FLEET_POOL_CAPACITY, _src(_ORBITAL_RELIC), HookKind.MODIFY,
    covers=f"relics:{_ORBITAL_RELIC}", variant=_PLENARY,
)
def orbital_fleet(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """Plenary Orbital (PAX): Up to 2 non-fighter ships in this system do not count against your
    fleet pool (the pool is raised by the non-fighter ships present, at most 2)."""
    position = str(ctx.get("position") or "")
    if _orbital_position(state, player_id) != position:
        return 0
    return min(
        _orbital_value("fleet_supply_bonus"),
        fleet_pool.non_fighter_ships(state, position, player_id),
    )


def _purge_on_loss(state: GameState, player_id: str, relic_id: str) -> None:
    if relic_id in state.players[player_id].relics:
        relics.purge_relic(state, player_id, relic_id)


def _orbital_lost(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    _purge_on_loss(state, player_id, _ORBITAL_RELIC)


def _lament_lost(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    _purge_on_loss(state, player_id, _LAMENT_RELIC)


for _event in (GameEvent.UNIT_DESTROYED, GameEvent.UNIT_REMOVED):
    on_event(
        _event,
        Moment.AFTER,
        _src(_ORBITAL_RELIC),
        where={"base_type": _ORBITAL},
        condition=_own,
        covers=f"relics:{_ORBITAL_RELIC}",
        label="Plenary Orbital: purge this card when the unit is destroyed or removed",
        variant=_PLENARY,
    )(_orbital_lost)


@register(
    POINT_UNIT_IMMUNITY, _src(_ORBITAL_RELIC), HookKind.PERMIT,
    covers=f"relics:{_ORBITAL_RELIC}", variant=_PLENARY,
)
def orbital_card_immunity(
    _state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Plenary Orbital (PAX): this unit cannot be affected by an opponent's action cards or an
    opponent's faction abilities (plots included).

    User decision 2026-12-07: "opponent" outside combat is any player other than the owner, so the
    owner's own cards and faction abilities affect the orbital normally. A card with no known
    source player is treated as an opponent's (the safe reading).
    """
    return (
        ctx.get("base_type") == _ORBITAL
        and ctx.get("kind") in (
            unit_immunity.ACTION_CARD, unit_immunity.OPPONENT_FACTION_ABILITY,
        )
        and ctx.get("source_player") != player_id
    )


# ============================================================ Tyrant's Lament


def _lament_systems(state: GameState, player_id: str) -> list[str]:
    return sorted(
        position
        for position, system in state.systems.items()
        if any(count > 0 for count in system.space_units.get(player_id, {}).values())
    )


def _lament_can_deploy(state: GameState, player_id: str) -> bool:
    return (
        _LAMENT_RELIC in state.players[player_id].relics
        and not _lament_deployed(state, player_id)
        and bool(_lament_systems(state, player_id))
    )


def _lament_deployed(state: GameState, player_id: str) -> bool:
    for system in state.systems.values():
        if system.space_units.get(player_id, {}).get(_LAMENT, 0) > 0:
            return True
        for by_player in system.planet_units.values():
            if by_player.get(player_id, {}).get(_LAMENT, 0) > 0:
                return True
    return False


def lament_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [
        oi.choice(
            "position", "System for Tyrant's Lament",
            [
                oi.option(position, card_labels.describe_system(state, registry, position))
                for position in _lament_systems(state, player_id)
            ],
        )
    ]


@on_event(
    GameEvent.TURN,
    Moment.END,
    _src(_LAMENT_RELIC),
    optional=True,
    condition=lambda s, pid, ctx: (
        ctx.get("player") == pid and not _lament_deployed(s, pid) and _lament_can_deploy(s, pid)
    ),
    covers=f"relics:{_LAMENT_RELIC}",
    label="Tyrant's Lament: DEPLOY",
    inputs=lament_inputs,
    variant=_TYRANT,
)
def lament_deploy(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Tyrant's Lament (PAX): DEPLOY: At the end of your turn, you may place this unit in any system
    that contains your ships."""
    position = ctx.get("params", {}).get("position")
    if not isinstance(position, str) or position not in _lament_systems(state, player_id):
        raise ValueError("Choose a system that contains your ships ('position').")
    system = state.systems[position]
    unit_ops.place_units(state, system, "space", player_id, _LAMENT, 1, UnitCause.PLACED)


@register(
    POINT_UNIT_IMMUNITY, _src(_LAMENT_RELIC), HookKind.PERMIT,
    covers=f"relics:{_LAMENT_RELIC}", variant=_TYRANT,
)
def lament_immunity(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Tyrant's Lament (PAX): not affected by action cards, anomalies, or the owner's own faction
    abilities and technologies, and not by plots (a plot counts as a faction ability).

    Asked of the unit's owner, so ``source_player`` is that owner for faction/tech effects; any
    other player's ability or technology reaches the ship normally (user decision 2026-12-07).
    "Action cards" has no "opponent's" qualifier, so cards of every player are blocked.
    """
    if ctx.get("base_type") != _LAMENT:
        return False
    kind = ctx.get("kind")
    if kind in (
        unit_immunity.ACTION_CARD, unit_immunity.ANOMALY,
        unit_immunity.OPPONENT_FACTION_ABILITY,
    ):
        return True
    return kind == unit_immunity.OWNER_ABILITY and ctx.get("source_player") == player_id


for _event in (GameEvent.UNIT_DESTROYED, GameEvent.UNIT_REMOVED):
    on_event(
        _event,
        Moment.AFTER,
        _src(_LAMENT_RELIC),
        where={"base_type": _LAMENT},
        condition=_own,
        covers=f"relics:{_LAMENT_RELIC}",
        label="Tyrant's Lament: purge this card when the unit is destroyed or removed",
        variant=_TYRANT,
    )(_lament_lost)


# ============================================================ The Silver Flame (PAX, T-0241)


@register(
    POINT_TRANSACTION_TRADABLE_RELICS, _src(_SILVER_RELIC), HookKind.FORBID,
    covers=f"relics:{_SILVER_RELIC}", variant=_SILVER_FLAME,
)
def silver_flame_tradable_pax(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> set[str]:
    """The Silver Flame (PAX): "The Silver Flame may be exchanged as part of a transaction" -
    the clause the official text still keeps, registered again for the PAX version."""
    return {_SILVER_RELIC} if _SILVER_RELIC in state.players[player_id].relics else set()


@register_effect(f"relics:{_SILVER_RELIC}", variant=_SILVER_FLAME)
def silver_flame_pax(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    params: Mapping[str, Any],
) -> None:
    """The Silver Flame (PAX): ACTION: Roll 1 die. If the result is a 10, gain 1 victory point and
    purge this card. Otherwise, purge your home system and all units in it and place this card
    next to the game board; you cannot score public objectives. Put The Fracture into play if it
    is not already. You may score public objectives while you control a planet in a player's home
    system.

    The card next to the board belongs to nobody (user 2026-12-08): it leaves
    ``player.relics`` for ``player.placed_relics`` (``relics.place_out_of_play``), so no trade, no
    relic effect and no Neuraloop/Siphon offer can reach it; it only records the restriction,
    modelled by the permanent ``_SILVER_SCORING`` effect.
    """
    del params
    player = state.players[player_id]
    result = next_rng(state).randint(1, DIE_SIDES)
    won = result == _SILVER_FLAME_WIN
    record_table_roll(
        state, player_id, "relic", "The Silver Flame", [result],
        hit_values=[_SILVER_FLAME_WIN],
        summary=(
            "A 10! The Silver Flame grants 1 victory point."
            if won
            else "The Silver Flame consumes your home system."
        ),
    )
    ability_notes.note(
        state, player_id, f"relics:{_SILVER_RELIC}", f"rolled {result}",
        position=player.home_position,
    )
    if won:
        relics.purge_relic(state, player_id, _SILVER_RELIC, registry=registry)
        objectives.award_points(state, player_id, 1, source=f"relics:{_SILVER_RELIC}")
    else:
        if _SILVER_RELIC not in player.placed_relics:
            relics.place_out_of_play(state, player_id, _SILVER_RELIC, registry=registry)
        active_effects.add_effect(state, _SILVER_SCORING, Duration.GAME, owner=player_id)
        home = player.home_position
        if home in state.systems:
            # R_purge 1: the home system tile itself leaves the game, with all units in it.
            tile_swap.purge_tile(state, registry, home)
    grid = grid_from_state(state, registry)
    fracture.put_into_play(state, registry, grid, player_id)


@register(
    POINT_OBJECTIVES_IGNORE_HOME_CONTROL, HookSource(SOURCE_EFFECT, _SILVER_SCORING),
    HookKind.PERMIT, covers=f"relics:{_SILVER_RELIC}", variant=_SILVER_FLAME,
)
def silver_flame_scoring(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """The Silver Flame (PAX): "You may score public objectives while you control a planet in a
    player's home system" - the one permanent exception the card next to the board grants.

    The effect exists only after the failure branch, so this PERMIT answers only for a player
    whose card is next to the board; without the required planet it stays ``False`` and the
    normal home-control requirement denies public scoring (``objectives.controls_home_planets``).
    """
    registry = rules_hooks.bound_registry()
    return (
        registry is not None
        and objectives.controls_planet_in_players_home(state, registry, player_id)
    )


# ==================================================== Metali Void Armaments (PAX, T-0241)


def _space_combatant(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("kind") == "space" and player_id in (
        ctx.get("attacker"), ctx.get("defender"),
    )


def _armaments_first_round(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Round 1: the card belongs to the start-of-combat window (R_space_combat 11-12, 48)."""
    combat = state.active_combat
    return (
        combat is not None
        and combat.round == 1
        and _space_combatant(state, player_id, ctx)
    )


def _armaments_later_round(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Rounds 2+: the regular start-of-round window (round 1 already had its offer)."""
    combat = state.active_combat
    return (
        combat is not None
        and combat.round > 1
        and _space_combatant(state, player_id, ctx)
    )


def _barrage_systems(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Real board systems with no planets and no frontier token (user 2026-12-08).

    Reuses ``empyrean.planetless_systems`` (real tiles only, a destroyed planet counts as absent);
    a frontier token in the system excludes it.
    """
    from src.core.hooks.factions import empyrean  # local: factions import the hooks package

    return [
        position
        for position in empyrean.planetless_systems(state, registry)
        if not (state.systems.get(position) and state.systems[position].frontier_token)
    ]


def _non_fighter_ships(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Any]:
    """The player's ships in the active combat that cannot soak these hits with fighters."""
    from src.core import battle  # local: battle imports the hooks package indirectly

    grid = grid_from_state(state, registry)
    return [
        unit
        for unit in battle.side_units(state, grid, registry, player_id)
        if is_space_unit(unit.base_type) and unit.base_type != _FIGHTER
    ]


def _absorbable_hits(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> int:
    """Hits the player's non-fighter ships can absorb (SUSTAIN DAMAGE allowed)."""
    from src.core import battle

    ships = _non_fighter_ships(state, registry, player_id)
    return battle.absorbable_hits(ships, battle.sustain_cancels(state, player_id))


@on_event(
    GameEvent.COMBAT,
    Moment.START,
    _src(_ARMAMENTS_RELIC),
    optional=True,
    condition=_armaments_first_round,
    covers=f"relics:{_ARMAMENTS_RELIC}",
    label="Metali Void Armaments: purge to roll 1 die per planetless system",
    variant=_ARMAMENTS,
)
@on_event(
    GameEvent.COMBAT_ROUND,
    Moment.START,
    _src(_ARMAMENTS_RELIC),
    optional=True,
    condition=_armaments_later_round,
    covers=f"relics:{_ARMAMENTS_RELIC}",
    label="Metali Void Armaments: purge to roll 1 die per planetless system",
    variant=_ARMAMENTS,
)
def metali_void_armaments_pax(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> None:
    """Metali Void Armaments (PAX): At the start of a round of space combat, you may purge this card
    to roll 1 die for each system on the game board that contains no planets and no frontier
    token. On a 3-10, your opponent must immediately assign 1 hit to their non-fighter ships.
    Assign any excess hits to your non-fighter ships.

    Round 1 occurs in the START-OF-COMBAT window, together with every other start-of-combat
    ability and before ANTI-FIGHTER BARRAGE (R_space_combat 11-12, 48); the offer therefore fires
    on ``COMBAT/START`` in round 1 and on ``COMBAT_ROUND/START`` from round 2 on. Its hits are
    assigned before AFB in round 1 (``_after_start``), as a "start of combat" ability.

    Excess = hits the opponent cannot absorb with their non-fighter ships (they assign normally,
    SUSTAIN DAMAGE allowed); a hit the owner cannot assign either is lost (user 2026-12-08). The
    official ANTI-FIGHTER BARRAGE clause stays: this component is ``inherit_official``.
    """
    registry = rules_hooks.bound_registry()
    combat = state.active_combat
    if registry is None or combat is None:
        raise ValueError("Metali Void Armaments needs an active combat.")
    from src.core import battle  # local: battle imports the hooks package indirectly

    positions = _barrage_systems(state, registry)
    rng = next_rng(state)
    results = [rng.randint(1, DIE_SIDES) for _ in positions]
    hits = sum(1 for value in results if value >= _ARMAMENTS_HITS_ON)
    relics.purge_relic(state, player_id, _ARMAMENTS_RELIC, registry=registry)
    opponent = combat.defender if player_id == combat.attacker else combat.attacker
    if results:
        record_table_roll(
            state, player_id, "relic", "Metali Void Armaments", results,
            hits_on=_ARMAMENTS_HITS_ON, hits=hits,
            summary=f"{hits} hit(s) from {len(results)} planetless system(s)",
        )
    to_opponent = min(hits, _absorbable_hits(state, registry, opponent))
    to_owner = min(hits - to_opponent, _absorbable_hits(state, registry, player_id))
    label = "Metali Void Armaments"
    if to_opponent > 0:
        targets = [u.base_type for u in _non_fighter_ships(state, registry, opponent)]
        battle.add_round_start_hits(
            state, opponent, to_opponent, only=targets, label=label
        )
    if to_owner > 0:
        own = [u.base_type for u in _non_fighter_ships(state, registry, player_id)]
        battle.add_round_start_hits(state, player_id, to_owner, only=own, label=label)
    ability_notes.note(
        state, player_id, f"relics:{_ARMAMENTS_RELIC}",
        f"{hits} hit(s) from {len(positions)} system(s)", position=combat.position,
        victim=opponent,
    )


# --- Metali Void Shielding (T-0242) ----------------------------------------------------------


def _shielding_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """"When 1 of your non-fighter ships would be destroyed due to any hit or effect"."""
    if ctx.get("player") != player_id or not _ready(state, player_id, _SHIELDING_RELIC):
        return False
    if ctx.get("kind") != destruction.SHIP or int(ctx.get("destroyed") or 0) <= 0:
        return False
    return any(
        str(loss.get("base_type") or "") != _FIGHTER
        and is_space_unit(str(loss.get("base_type") or ""))
        for loss in ctx.get("losses") or ()
        if isinstance(loss, Mapping)
    )


def _shielding_form(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """One option per non-fighter ship that would be destroyed - the owner keeps exactly 1."""
    return destruction.survivors_form(state, registry, player_id, ctx)


@on_event(
    GameEvent.UNITS_WOULD_BE_DESTROYED,
    Moment.WHEN,
    _src(_SHIELDING_RELIC),
    kind=HookKind.REPLACE,
    optional=True,
    condition=_shielding_ready,
    covers=f"relics:{_SHIELDING_RELIC}",
    label="Metali Void Shielding: purge to cancel a ship's destruction",
    inputs=_shielding_form,
    variant=_SHIELDING,
)
def metali_void_shielding_pax(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Metali Void Shielding (PAX): when 1 of your non-fighter ships would be destroyed due to any
    hit or effect, you may purge this card to cancel that ship's destruction.

    One hook for every destruction site (``core/destruction``, ``kind="ship"``): combat hits,
    Direct Hit (also after the ship used SUSTAIN DAMAGE), SPACE CANNON, action cards and
    abilities. The point supplies the planned ships; the owner picks the one that survives and
    the removal leaves it in its current state. The official SUSTAIN DAMAGE grant stays
    (``relics_combat.metali_void_shielding``, ``inherit_official``).
    """
    # Validate first: a malformed answer must not burn the card (T-0242 review).
    destruction.prevent(state, player_id, ctx)
    relics.purge_relic(
        state, player_id, _SHIELDING_RELIC, registry=rules_hooks.bound_registry()
    )
    return True

