"""PAX 1.0 heavy relics (T-0121, R67.8): Maw, Nanoforge, Quantumcore and the rest.

Every registration is the PAX version of the relic; the official hooks are off under PAX text
(no ``inherit_official`` for relics), so each clause is registered again for the manifest source
(``variants.required_entry_source`` - never a literal). Official games never see these hooks:
``variants.entry_active`` gates each registration by the component version.

Cards with a clause that has no engine mechanism are declared ``partial`` (R67.8); the gaps are
listed in ``docs/rules/R59.md`` (§59.10) and in the ticket's ``## Decisions for review``:

- Maw of Worlds: "When you would exhaust a technology or legendary planet card, you may exhaust
  this card instead" has no "would exhaust" decision window in ``core/exhaust.py``;
- The Quantumcore: the technology printed with two prerequisite icons is not named in the asset
  text, and returning committed ground forces from a planet to space is not modelled;
- Lightrail Ordnance: "purge this card at any time" needs an at-any-time player action;
- Plenary Orbital and Tyrant's Lament: no per-unit effect-immunity point exists for "cannot be
  affected by opponent's action cards" / "not affected by anomalies, faction abilities or
  technologies".
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    active_effects,
    board_graph,
    capacity,
    custodians,
    exhaust,
    relic_actions,
    relic_planets,
    relics,
    rules_hooks,
    technology,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState
from src.core.hooks import card_helpers, card_labels, relics_actions
from src.core.hooks import card_targets_economy as targets
from src.core.legendary_planets import MECATOL_PLANETS
from src.core.map_anomalies import SUPERNOVA
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_AGENDA_VOTE_UNBLOCKABLE,
    POINT_CAPACITY_SYSTEM_BONUS,
    POINT_COMBAT_ROLL_MODIFIER,
    POINT_FLEET_POOL_CAPACITY,
    POINT_FLEET_POOL_UNLIMITED,
    POINT_MOVEMENT_PASS_FOREIGN_SHIPS,
    POINT_MOVEMENT_ROUTE_BONUS,
    POINT_MOVEMENT_THROUGH_SUPERNOVA,
    POINT_STRATEGY_TOKEN_FROM_REINFORCEMENTS,
    POINT_TACTICAL_ACTIVATE_OWN_TOKEN_NORMAL,
    SOURCE_EFFECT,
    SOURCE_RELIC,
    HookKind,
    HookSource,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.state_grid import grid_from_state
from src.core.system_planets import board_planets
from src.core.unit_ops import UnitCause

# Manifest sources - never a literal (R67.8; T-0120 review fix).
_MAW = variants.required_entry_source("absol_mawofworlds")
_NANOFORGE = variants.required_entry_source("absol_nanoforge")
_QUANTUMCORE = variants.required_entry_source("absol_quantumcore")
_EMELPAR = variants.required_entry_source("absol_emelpar")
_CONVERTER = variants.required_entry_source("absol_stellarconverter")
_THALNOS = variants.required_entry_source("absol_thalnos")
_LIGHTRAIL = variants.required_entry_source("bsp_lightrailordnance")
_LUXARCH = variants.required_entry_source("absol_luxarchtreatise")
_SYNCRETONE = variants.required_entry_source("absol_syncretone")
_PLENARY = variants.required_entry_source("absol_plenaryorbital")
_TYRANT = variants.required_entry_source("absol_tyrantslament")

_LUXARCH_COMBAT = "relics:absol_luxarchtreatise:combat"
_LUXARCH_FLEET = "relics:absol_luxarchtreatise:fleet"
_SYNCRETONE_PASS = "relics:absol_syncretone:pass"
_LUXARCH_BONUS = 2  # "add +2 to the results of your ships' combat rolls"
_ORBITAL = "plenaryorbital"  # unit base type (assets/data/units/absol.json)
_ORBITAL_RELIC = "absol_plenaryorbital"
_ORBITAL_CAPACITY = 8  # "Up to 8 fighters ... do not count against your ships' capacity"
_ORBITAL_FLEET = 2  # "Up to 2 non-fighter ships ... do not count against your fleet pool"
_LAMENT = "tyrantslament"
_LAMENT_RELIC = "absol_tyrantslament"
_THALNOS_HIT = 5  # "For each result of 5-10, you produce 1 additional hit"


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


def _position_of_planet(state: GameState, planet: str) -> str | None:
    for position, system in state.systems.items():
        if planet in system.planet_owners:
            return position
    return None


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


# ============================================================ Maw of Worlds (partial)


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
    return (
        ctx.get("player") == player_id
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


rules_hooks.declare_partial(
    "relics:mawofworlds",
    "No 'would exhaust a technology or legendary planet card' decision window exists; the "
    "agenda-phase clause is coded.",
    variant=_MAW,
)


# ============================================================ Nano-Forge


def _nanoforge_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[str]:
    return relics_actions._nanoforge_planets(state, registry, player_id)  # noqa: SLF001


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
                for planet in _nanoforge_planets(state, registry, player_id)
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
    if not isinstance(planet, str) or planet not in _nanoforge_planets(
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


@on_event(
    GameEvent.PLANETS_EXHAUSTED,
    Moment.WHEN,
    _src("nanoforge"),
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
    if state.players[player_id].strategic_cc < 1:
        return "You need 1 command token in your strategy pool."
    return None


relic_actions.blocker("emelpar", variant=_EMELPAR)(_scepter_blocker)


@register_effect("relics:emelpar", variant=_EMELPAR)
def scepter_action(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Scepter of Emelpar (PAX): ACTION: Spend a token from your strategy pool and purge this card
    to ready your strategy card.

    The token goes through the ONE central spend (``command_tokens.spend_strategy_token``), so
    "after you spend a token from your strategy pool" effects (PAX Magmus) resolve as usual.
    """
    del registry, params
    from src.core import command_tokens

    card = _own_strategy_card(state, player_id)
    if card is None:
        raise ValueError("You have no strategy card to ready.")
    command_tokens.spend_strategy_token(state, player_id)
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
    """Capacity of the player's ships in the active system ("a number of dice up to ...")."""
    position = state.active_system
    if position is None or position not in state.systems:
        return 0
    report = capacity.capacity_report(state, registry, position, player_id)
    return report.general + report.fighter_only


def _thalnos_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("kind") == "space"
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
    "space_cannon.granted", _src("lightrailordnance"), HookKind.FORBID,
    covers="relics:lightrailordnance", variant=_LIGHTRAIL,
)
def lightrail_grant(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> set[str]:
    """Lightrail Ordnance (PAX): Your space docks gain SPACE CANNON 5 (x2). You may use your space
    docks' SPACE CANNON against ships that are adjacent to their systems."""
    return {"spacedock:5:2"}


rules_hooks.declare_partial(
    "relics:lightrailordnance",
    "The passive re-registered; 'purge this card at any time to destroy 1 of your space docks' "
    "needs an at-any-time player action that the engine does not have.",
    variant=_LIGHTRAIL,
)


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

    The card stays in the play area until the end of the action (state-wise the same thing: its
    two effects are scoped to the tactical action).
    """
    if state.active_system is None:
        raise ValueError("There is no active system to apply the Luxarch Treatise to.")
    active_effects.add_effect(
        state, _LUXARCH_COMBAT, Duration.TACTICAL_ACTION, owner=player_id
    )
    active_effects.add_effect(
        state, _LUXARCH_FLEET, Duration.TACTICAL_ACTION, owner=player_id
    )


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
    if "absol_luxarchtreatise" in state.players[player_id].relics:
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


# ============================================================ The Quantumcore (partial)


def _structure_sources(
    state: GameState, player_id: str
) -> list[tuple[str, str, str]]:
    """``(position, zone, base type)`` of the player's structures in systems WITHOUT their
    command token (the Quantumcore's move source)."""
    result: list[tuple[str, str, str]] = []
    for position, system in sorted(state.systems.items()):
        if player_id in system.command_tokens:
            continue
        for base_type, count in sorted(system.space_units.get(player_id, {}).items()):
            if count > 0 and base_type in ("spacedock", "pds"):
                result.append((position, "space", base_type))
        for planet, by_player in sorted(system.planet_units.items()):
            for base_type, count in sorted(by_player.get(player_id, {}).items()):
                if count > 0 and base_type in ("spacedock", "pds"):
                    result.append((position, planet, base_type))
    return result


def _slot_problem(state: GameState, registry: StaticDataRegistry, player_id: str,
                  planet: str, base_type: str) -> str | None:
    """Can one more ``base_type`` structure be placed on ``planet`` if the piece comes from the
    board (a MOVE)? Limits and placement bans only - the reinforcements are not the source."""
    from src.core import planet_stats
    from src.core.strategy_cards.common import DMZ_ATTACHMENT, STRUCTURE_LIMIT_PER_PLANET

    position = _position_of_planet(state, planet)
    if position is None or state.systems[position].planet_owners.get(planet) != player_id:
        return f"You do not control {planet}."
    if planet_stats.is_space_station(registry, planet):
        return "Structures cannot be placed on a space station."
    if DMZ_ATTACHMENT in state.planet_attachments.get(planet, []):
        return "Structures cannot be placed on a planet with the Demilitarized Zone."
    system = state.systems[position]
    owner_units: dict[str, dict[str, int]] = system.planet_units.get(planet, {})
    count = owner_units.get(player_id, {}).get(base_type, 0)
    if count >= STRUCTURE_LIMIT_PER_PLANET.get(base_type, 1):
        return f"{planet} already has the maximum number of {base_type}."
    return None


def _structure_targets(state: GameState, player_id: str) -> list[tuple[str, str]]:
    """``(planet, base type)`` you control in the active system where that structure fits."""
    registry = rules_hooks.bound_registry()
    position = state.active_system
    system = state.systems.get(position) if position is not None else None
    if system is None or registry is None:
        return []
    result: list[tuple[str, str]] = []
    for planet, owner in sorted(system.planet_owners.items()):
        if owner != player_id:
            continue
        for base_type in ("spacedock", "pds"):
            if _slot_problem(state, registry, player_id, planet, base_type) is None:
                result.append((planet, base_type))
    return result


def _quantumcore_legal(state: GameState, player_id: str) -> bool:
    return bool(_structure_sources(state, player_id)) and bool(
        _structure_targets(state, player_id)
    )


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
    targets = [
        oi.option(
            f"{planet}|{base_type}",
            f"{base_type.upper()} on {card_labels.planet_name(registry, planet)}",
        )
        for planet, base_type in _structure_targets(state, player_id)
    ]
    return [
        oi.choice("source", "Structure to move", sources),
        oi.choice("target", "Planet in the active system", targets),
    ]


@on_event(
    GameEvent.SYSTEM_ACTIVATED,
    Moment.AFTER,
    _src("quantumcore"),
    optional=True,
    condition=lambda s, pid, ctx: (
        ctx.get("player") == pid
        and "quantumcore" in s.players[pid].relics
        and _quantumcore_legal(s, pid)
    ),
    covers="relics:quantumcore",
    label="The Quantumcore: move 1 structure into the active system",
    inputs=quantumcore_inputs,
    variant=_QUANTUMCORE,
)
def quantumcore_move(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The Quantumcore (PAX): During the movement step of your tactical actions, you may move 1 of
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
    if "|" not in target:
        raise ValueError("Choose a planet and the structure slot ('target').")
    planet, _slot = target.split("|", 1)
    if (planet, base_type) not in _structure_targets(state, player_id):
        raise ValueError("Choose a planet you control in the active system ('target').")
    system = state.systems[position]
    unit_ops.remove_units(
        state, system, zone, player_id, base_type, 1, UnitCause.MOVED
    )
    active = state.systems.get(state.active_system or "")
    if active is None:
        raise ValueError("There is no active system for the structure.")
    unit_ops.place_units(state, active, planet, player_id, base_type, 1, UnitCause.MOVED)


rules_hooks.declare_partial(
    "relics:quantumcore",
    "The technology printed with the prerequisite icons is not named in the card data (the user "
    "must rule which one); 'return the committed units to the space area' has no invasion model. "
    "The structure move is coded.",
    variant=_QUANTUMCORE,
)


# ============================================================ Plenary Orbital (partial)


def _orbital_position(state: GameState, player_id: str) -> str | None:
    for position, system in state.systems.items():
        if system.space_units.get(player_id, {}).get(_ORBITAL, 0) > 0:
            return position
        for by_player in system.planet_units.values():
            if by_player.get(player_id, {}).get(_ORBITAL, 0) > 0:
                return position
    return None


def _orbital_planets(state: GameState, player_id: str) -> list[str]:
    """Controlled planets of the active system other than a home planet, Mecatol Rex, one with a
    space dock, or a planet where a structure may not be placed."""
    from src.core import planet_stats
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
        has_dock = any(
            by_player.get("spacedock", 0) or by_player.get(_ORBITAL, 0)
            for by_player in units.values()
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
    POINT_CAPACITY_SYSTEM_BONUS, _src(_ORBITAL_RELIC), HookKind.MODIFY,
    covers=f"relics:{_ORBITAL_RELIC}", variant=_PLENARY,
)
def orbital_capacity(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """Plenary Orbital (PAX): Up to 8 fighters in this system do not count against your ships'
    capacity."""
    if _orbital_position(state, player_id) != ctx.get("position"):
        return 0
    return _ORBITAL_CAPACITY


@register(
    POINT_FLEET_POOL_CAPACITY, _src(_ORBITAL_RELIC), HookKind.MODIFY,
    covers=f"relics:{_ORBITAL_RELIC}", variant=_PLENARY,
)
def orbital_fleet(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """Plenary Orbital (PAX): Up to 2 non-fighter ships in this system do not count against your
    fleet pool (the pool is raised by the ships present, at most 2)."""
    position = str(ctx.get("position") or "")
    if _orbital_position(state, player_id) != position:
        return 0
    system = state.systems.get(position)
    if system is None:
        return 0
    return min(
        _ORBITAL_FLEET,
        sum(count for count in system.space_units.get(player_id, {}).values() if count > 0),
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


rules_hooks.declare_partial(
    f"relics:{_ORBITAL_RELIC}",
    "The deploy, capacity, fleet-pool and purge-on-loss clauses are coded; 'this unit cannot be "
    "affected by opponent's action cards' has no per-unit effect-immunity point.",
    variant=_PLENARY,
)


# ============================================================ Tyrant's Lament (partial)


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


rules_hooks.declare_partial(
    f"relics:{_LAMENT_RELIC}",
    "The deploy and purge-on-loss clauses are coded; 'not affected by action cards, anomalies, or "
    "your faction abilities or technologies' has no per-unit effect-immunity point.",
    variant=_TYRANT,
)
