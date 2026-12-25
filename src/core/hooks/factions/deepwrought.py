"""The Deepwrought Scholarate - every faction component (RULES.md 62.26).

Texts in docstrings are quotes from the assets (``catalog.faction_bundle("deepwrought")``, units
``deepwrought_flagship`` / ``deepwrought_mech``, breakthrough ``deepwroughtbt``). Rulings:
``docs/rules_tirules/F_deepwrought.md`` (cross-checked: ``R_coexistence``, ``R_agenda_phase``,
``F_nekro``, ``F_argent``).

Engine points used/added: ocean cards (``core/oceans``, PERMIT ``coexistence.ocean_cards``),
``invasion.coexist_planets`` / ``invasion.HOLDS_INVASION`` (Research Team), granted prerequisite
ignores (``technology.RESEARCH_GRANT``, Doctor Carrina), ``technology.cost_discounts`` (Aello),
``technology.replace_technology`` / ``purge_from_deck``, route-based move value
(``movement.route_bonus``, D.W.S. Luminous). No "Auto" anywhere (user decision 2026-11-27).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    board_graph,
    coexistence,
    cooperative,
    economy,
    faction_components,
    invasion,
    leaders,
    oceans,
    production,
    promissory_notes,
    promissory_play,
    research_offer,
    rules_hooks,
    technology,
    triggers,
    unit_ops,
)
from src.core import offer_inputs as oi
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, WindowType
from src.core.hooks import card_labels
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_COEXISTENCE_OCEAN_CARDS,
    POINT_MOVEMENT_PASS_FOREIGN_SHIPS,
    POINT_MOVEMENT_ROUTE_BONUS,
    POINT_TECHNOLOGY_COST_DISCOUNTS,
    SOURCE_FACTION,
    SOURCE_LEADER,
    SOURCE_PROMISSORY,
    SOURCE_TECHNOLOGY,
    SOURCE_UNIT,
    HookKind,
    HookSource,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)

FACTION = "deepwrought"
RESEARCH_TEAM = "researchteam"
OCEANBOUND = "oceanbound"
HYDROTHERMAL = "hydrothermal"
RADICAL = "radical"
AGENT = "deepwroughtagent"
COMMANDER = "deepwroughtcommander"
HERO = "deepwroughthero"
SHARE = "shareknowledge"
FLAGSHIP = "deepwrought_flagship"
MECH = "deepwrought_mech"
BREAKTHROUGH = "deepwroughtbt"

# ``FACTION_ABILITY_USED`` abilities of the follow-up decisions (ctx ``ability``):
SETUP_RESEARCH = f"abilities:{RESEARCH_TEAM}:setup"  # the second starting research
TEAM_CHOICE = f"abilities:{RESEARCH_TEAM}:choice"  # coexist / do not
END_CHOICE = f"abilities:{RESEARCH_TEAM}:end"  # the invader: end another coexistence
JOIN_CHOICE = "coexistence:commit"  # an already coexisting attacker: join / fight
CARRINA_PLACE = f"leaders:{AGENT}:place"
AELLO_PICK = f"leaders:{COMMANDER}:pick"
WAVE_RESEARCH = f"leaders:{HERO}:research"
SELECT_JOIN = f"breakthroughs:{BREAKTHROUGH}:join"
SELECT_RESEARCH = f"breakthroughs:{BREAKTHROUGH}:research"

# Active effects:
SHARED = f"promissory_notes:{SHARE}:held"  # data: tech, note, owner
WAVE_QUEUE = f"leaders:{HERO}:queue"
WAVE_AREAS = f"leaders:{HERO}"  # KeyMoment areas
SELECT_QUEUE = f"breakthroughs:{BREAKTHROUGH}:queue"
MECH_MOVE = f"units:{MECH}:move"  # KeyMoment-style areas: from / to systems

_SPACE = "space"
_UNIT_UPGRADE = "UNITUPGRADE"
_STARTING_TECHS = 2  # data: startingTechAmount
_SELECT_COST = 3  # "spend 3 trade goods"
_COEXIST, _FIGHT = "coexist", "fight"
_END, _LEAVE = "end", "leave"
_GAIN, _CONVERT = "gain", "convert"
_DECLINE = "decline"


# Owned by every player: follow-up decisions of players without a Deepwrought component, and
# the general coexisting-commit choice. Each hook's condition picks the one player concerned.
_ANY_PLAYER = rules_hooks.declare_rule_source("deepwrought:any_player")


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data registry is not bound.")
    return registry  # type: ignore[no-any-return]


def _fire(
    state: GameState, player_id: str, ctx: dict[str, Any], *, window: bool = True
) -> None:
    """Fires a follow-up decision. ``window=False``: it only waits in the offers - used while a
    strategy card step is resolving, which opens its own timing window afterwards."""
    triggers.fire(state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
                  ctx={"player": player_id, **ctx}, open_window=window)


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _decider(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


def _is_target(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("target") == player_id


def _name(state: GameState, player_id: str) -> str:
    player = state.players.get(player_id)
    faction = _registry().factions.get(player.faction or "") if player is not None else None
    return faction.name if faction is not None else player_id


def _planet(planet: str) -> str:
    return card_labels.planet_name(_registry(), planet)


def _tech(tech_id: str) -> str:
    tech = _registry().technologies.get(tech_id)
    return tech.name if tech is not None else tech_id


def _tech_option(tech_id: str) -> dict[str, Any]:
    return oi.option(tech_id, _tech(tech_id), ref=("tech", tech_id))


def _is_upgrade(tech_id: str) -> bool:
    tech = _registry().technologies.get(tech_id)
    return tech is not None and _UNIT_UPGRADE in tech.types


def _has_units(state: GameState, player_id: str, position: str) -> bool:
    system = state.systems.get(position)
    if system is None:
        return False
    zones = [system.space_units, *system.planet_units.values()]
    return any(n > 0 for zone in zones for n in zone.get(player_id, {}).values())


def _in_order(state: GameState, players: set[str]) -> list[str]:
    return [p for p in triggers.resolution_order(state) if p in players]


# ================================================================== starting technologies (16a)


def starting_options(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    """Technologies of the deck whose prerequisites the player meets without any skip."""
    owned = set(state.players[player_id].technologies)
    return [
        tech_id for tech_id, tech in technology.tech_pool(state, registry, player_id).items()
        if tech_id not in owned
        and not technology.missing_prerequisites(state, registry, player_id, tech)
    ]


def starting_inputs(
    state: GameState, registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    number = len(state.players[decider].technologies) + 1
    options = [_tech_option(t) for t in starting_options(state, registry, decider)]
    return [oi.choice("technology", f"Starting research {number} of {_STARTING_TECHS}", options,
                      always=True, hint="Prerequisites apply; no cost.")]


def _research_start(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    registry = _registry()
    options = starting_options(state, registry, player_id)
    tech_id = str(_params(ctx).get("technology") or (options[0] if options else ""))
    if tech_id not in options:
        raise ValueError("Research a technology whose prerequisites you meet.")
    technology.add_setup_technologies(state, player_id, [tech_id])
    ability_notes.note(state, player_id, f"abilities:{RESEARCH_TEAM}",
                       f"starts with {_tech(tech_id)}")
    if len(state.players[player_id].technologies) < _STARTING_TECHS:
        _fire(state, player_id, {"ability": SETUP_RESEARCH, "target": player_id})
    else:  # the Keleres choose after everybody else has their technologies (RULES.md 16a)
        triggers.fire(state, GameEvent.SETUP, Moment.DURING, ctx={"deferred": "keleres"},
                      hook_filter=lambda h: h.source.component_id == "keleres")


@on_event(
    GameEvent.SETUP, Moment.DURING, HookSource(SOURCE_FACTION, FACTION), decide=True,
    inputs=starting_inputs, label="Deepwrought: starting research",
    condition=lambda state, player_id, ctx: not ctx.get("deferred")
    and len(state.players[player_id].technologies) < _STARTING_TECHS,
)
def starting_research(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Starting technologies (data: 2, no fixed list): researched one after the other at setup."""
    _research_start(state, player_id, ctx)


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
    where={"ability": SETUP_RESEARCH}, condition=_is_target, decide=True, inputs=starting_inputs,
    label="Deepwrought: starting research",
)
def starting_research_second(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    _research_start(state, player_id, ctx)


def starting_research_pending(state: GameState) -> bool:
    """A Deepwrought player still has starting technologies to research (the Keleres wait)."""
    registry = rules_hooks.bound_registry()
    if registry is None or state.setup is None:
        return False
    for player in state.players.values():
        faction = registry.factions.get(player.faction or "")
        if faction is not None and faction.id == FACTION:
            return len(player.technologies) < _STARTING_TECHS
    return False


# ============================================================================== Research Team


def _commit_planets(state: GameState) -> tuple[str, list[str]]:
    inv = state.invasion
    if inv is None:
        return "", []
    return inv.position, sorted(p for p, units in inv.last_commit.items() if any(units.values()))


def record_decline(state: GameState, planet: str, player_id: str) -> None:
    """Remember a declined "choose to coexist" for the rest of this invasion (MUTATES ``state``).

    User decision 2026-12-16 (RULES.md 40.1 I7b): the choice is made once per planet per invasion;
    after a decline, further landings on that planet fight without a new prompt.
    """
    if state.invasion is None:
        return
    pair = (planet, player_id)
    if pair not in state.invasion.coexist_declined:
        state.invasion.coexist_declined = sorted({*state.invasion.coexist_declined, pair})


def team_planets(state: GameState, player_id: str, attacker: str) -> list[str]:
    """Planets of this commit where Research Team may be used by ``player_id``."""
    position, planets = _commit_planets(state)
    system = state.systems.get(position)
    if system is None:
        return []
    declined = set(state.invasion.coexist_declined) if state.invasion is not None else set()
    found: list[str] = []
    for planet in planets:
        present = coexistence.players_on(system, planet)
        already = player_id in system.coexisting.get(planet, [])
        owner = system.planet_owners.get(planet)
        if player_id not in present or already or (planet, player_id) in declined:
            continue
        if attacker == player_id:
            if present - {player_id} and owner != player_id:
                found.append(planet)
        elif owner == player_id:
            found.append(planet)
    return found


@on_event(
    GameEvent.UNITS_COMMITTED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
    label="Research Team",
)
def research_team(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Research Team: When ground forces are committed: If your units on that planet are not
    already coexisting, you may choose for your units to coexist. (One choice per planet; the
    invasion waits for it.)"""
    attacker = str(ctx.get("player") or "")
    position = _commit_planets(state)[0]
    for planet in team_planets(state, player_id, attacker):
        _fire(state, player_id, {
            "ability": TEAM_CHOICE, "target": player_id, "planet": planet, "position": position,
            "attacker": attacker, invasion.HOLDS_INVASION: True,
        })


def _coexist_options(ctx: Mapping[str, Any], label: str) -> list[dict[str, Any]]:
    planet = _planet(str(ctx.get("planet")))
    return [oi.choice("choice", label, [
        oi.option(_COEXIST, f"Coexist on {planet} (no ground combat)", ref=("planet",
                  str(ctx.get("planet")))),
        oi.option(_FIGHT, f"Do not coexist on {planet}"),
    ], always=True)]


def team_inputs(
    _state: GameState, _registry_: Any, _decider_: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return _coexist_options(ctx, "Research Team")


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
    where={"ability": TEAM_CHOICE}, condition=_is_target, decide=True, inputs=team_inputs,
    covers=f"abilities:{RESEARCH_TEAM}", label="Research Team",
)
def research_team_choice(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    if state.invasion is None:
        return
    planet = str(ctx.get("planet") or "")
    if str(_params(ctx).get("choice") or _FIGHT) != _COEXIST:
        record_decline(state, planet, player_id)
        return
    position = str(ctx["position"])
    attacker = str(ctx["attacker"])
    if attacker == player_id:
        state.invasion.coexist_planets = sorted({*state.invasion.coexist_planets, planet})
    coexistence.choose(state, position, planet, player_id)
    ability_notes.note(state, player_id, f"abilities:{RESEARCH_TEAM}",
                       f"chooses to coexist on {_planet(planet)}")
    if attacker == player_id:
        return
    # F_deepwrought research-team 3: the invader may end another player's coexistence instead.
    others = coexistence.peaceful(state, position, planet) - {player_id, attacker}
    for other in sorted(others):
        _fire(state, attacker, {
            "ability": END_CHOICE, "target": attacker, "planet": planet, "position": position,
            "other": other, invasion.HOLDS_INVASION: True,
        })


def end_inputs(
    state: GameState, _registry_: Any, _decider_: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    other = _name(state, str(ctx.get("other")))
    return [oi.choice("choice", f"{other} coexists on {_planet(str(ctx.get('planet')))}", [
        oi.option(_END, f"Fight {other} (end their coexistence)"),
        oi.option(_LEAVE, "Leave them coexisting"),
    ], always=True)]




@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _ANY_PLAYER, where={"ability": END_CHOICE},
    condition=_is_target, decide=True, inputs=end_inputs, label="Coexisting player",
)
def end_coexistence_choice(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    if str(_params(ctx).get("choice") or _LEAVE) != _END:
        return
    coexistence.end(state, str(ctx["position"]), [str(ctx["planet"])], str(ctx["other"]))


@on_event(GameEvent.UNITS_COMMITTED, Moment.AFTER, _ANY_PLAYER, label="Coexisting forces")
def coexisting_commit(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """R_coexistence notes 3, 10-11: units added to coexisting units coexist at once; the
    coexisting player MAY start a ground combat (any faction, RULES.md 62.26)."""
    if ctx.get("player") != player_id or state.invasion is None:
        return
    position, planets = _commit_planets(state)
    system = state.systems[position]
    for planet in planets:
        if player_id not in coexistence.peaceful(state, position, planet):
            continue
        if system.planet_owners.get(planet) in (player_id, None):
            continue
        _fire(state, player_id, {
            "ability": JOIN_CHOICE, "target": player_id, "planet": planet, "position": position,
            invasion.HOLDS_INVASION: True,
        })


def join_inputs(
    _state: GameState, _registry_: Any, _decider_: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    planet = _planet(str(ctx.get("planet")))
    return [oi.choice("choice", f"Your forces join your coexisting units on {planet}", [
        oi.option(_COEXIST, "Keep coexisting (no ground combat)"),
        oi.option(_FIGHT, "Start a ground combat"),
    ], always=True)]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _ANY_PLAYER, where={"ability": JOIN_CHOICE},
    condition=_is_target, decide=True, inputs=join_inputs, label="Coexisting forces",
)
def join_choice(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    if state.invasion is None:
        return
    planet = str(ctx["planet"])
    if str(_params(ctx).get("choice") or _COEXIST) == _COEXIST:
        state.invasion.coexist_planets = sorted({*state.invasion.coexist_planets, planet})
    else:
        coexistence.end(state, str(ctx["position"]), [planet], player_id)


# ================================================================================= Oceanbound


@register(POINT_COEXISTENCE_OCEAN_CARDS, HookSource(SOURCE_FACTION, FACTION), HookKind.PERMIT,
          covers=f"abilities:{OCEANBOUND}")
def oceanbound(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Oceanbound: When your units begin coexisting on a planet: gain an ocean card and ready it.
    Any time you have more ocean cards than there are planets that contain your coexisting units,
    discard ocean cards until you do not. (``core/oceans.sync`` after every step.)"""
    return True


# ========================================================================== Hydrothermal Mining


@on_event(
    GameEvent.PHASE, Moment.START, HookSource(SOURCE_TECHNOLOGY, HYDROTHERMAL),
    where={"phase": "status"}, covers=f"technologies:{HYDROTHERMAL}",
    label="Hydrothermal Mining",
)
def hydrothermal_mining(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Hydrothermal Mining: At the start of the status phase, gain 1 trade good for each ocean
    card in play."""
    amount = sum(len(p.ocean_cards) for p in state.players.values())
    if amount:
        economy.gain_trade_goods(state, player_id, amount)
        ability_notes.note(state, player_id, f"technologies:{HYDROTHERMAL}",
                           f"gains {amount} trade good(s) from ocean cards")


# ========================================================================== Radical Advancement


def radical_pairs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, list[str]]:
    """``{owned technology: legal replacements}``: same colour, exactly 1 more prerequisite."""
    owned = state.players[player_id].technologies
    pool = technology.tech_pool(state, registry, player_id)
    skip = {*technology.ASSIMILATORS, *state.players[player_id].assimilated.values()}
    found: dict[str, list[str]] = {}
    for old_id in owned:
        old = registry.technologies.get(old_id)
        if old is None or old_id in skip or _is_upgrade(old_id) or not old.types:
            continue
        count = sum(technology.prerequisites(old).values()) + 1
        options = [
            new.id for new in pool.values()
            if new.id not in owned and _UNIT_UPGRADE not in new.types
            and set(new.types) & set(old.types)
            and sum(technology.prerequisites(new).values()) == count
        ]
        if options:
            found[old_id] = options
    return found


def _radical_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return bool(radical_pairs(state, _registry(), player_id))


def radical_inputs(
    state: GameState, registry: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    pairs = radical_pairs(state, registry, player_id)
    fields = [oi.choice("old", "Technology to replace", [_tech_option(t) for t in pairs],
                        always=True)]
    fields += [
        oi.choice(f"new_{old}", f"Replacement for {_tech(old)}",
                  [_tech_option(t) for t in new], always=True, when=oi.when_in("old", old))
        for old, new in pairs.items()
    ]
    return fields


@on_event(
    GameEvent.PHASE, Moment.START, HookSource(SOURCE_TECHNOLOGY, RADICAL),
    where={"phase": "status"}, optional=True, condition=_radical_ready, inputs=radical_inputs,
    covers=f"technologies:{RADICAL}", label="Radical Advancement",
)
def radical_advancement(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Radical Advancement: At the start of the status phase, you may replace one of your non-unit
    upgrade technologies with a technology of the same color that has exactly 1 more
    prerequisite. (Not a gain and not research - radical 3.)"""
    pairs = radical_pairs(state, _registry(), player_id)
    params = _params(ctx)
    old = str(params.get("old") or "")
    new = str(params.get(f"new_{old}") or "")
    if new not in pairs.get(old, []):
        raise ValueError("Choose a technology and a replacement of the same colour with exactly "
                         "1 more prerequisite.")
    technology.replace_technology(state, player_id, old, new)
    ability_notes.note(state, player_id, f"technologies:{RADICAL}",
                       f"replaces {_tech(old)} with {_tech(new)}")


# ============================================================================== Doctor Carrina


def researching_player(state: GameState) -> str | None:
    """Who is researching right now (Technology card steps, secondary, component research)."""
    payer = research_offer.pending_payer(state)
    if payer is not None:
        return payer
    pending = state.pending_strategy
    if pending is not None and pending.initiative == _TECHNOLOGY_CARD:
        return pending.owner_id
    window = state.pending_window
    if (
        window is not None
        and window.window_type is WindowType.STRATEGY_SECONDARY
        and int(window.context.get("initiative", 0)) == _TECHNOLOGY_CARD
    ):
        return window.current_responder
    return None


_TECHNOLOGY_CARD = 7


def _carrina_reason(state: GameState, player_id: str) -> str | None:
    target = researching_player(state)
    if target is None or target == player_id:
        return "Use Doctor Carrina while another player researches a technology."
    if technology.research_replaced(state, target):
        return "That player cannot ignore a prerequisite."  # F_deepwrought doctor-carrina 2
    if technology.granted_ignores(state, target):
        return "That research may already ignore a prerequisite."
    return None


@faction_components.window_use("leader", AGENT)
def _agent_window(state: GameState, _registry_: StaticDataRegistry, player_id: str) -> str | None:
    return _carrina_reason(state, player_id)


def _carrina_helps(state: GameState, owner: str) -> list[str]:
    return [str(researching_player(state))] if _carrina_reason(state, owner) is None else []


cooperative.register_pull_component("leader", AGENT, _carrina_helps)


@register_effect(f"leaders:{AGENT}")
def doctor_carrina(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _params_: Mapping[str, Any]
) -> None:
    """Doctor Carrina: When another player researches a technology: You may exhaust this card to
    allow that player to ignore 1 prerequisite; if they do, you may place 1 infantry from your
    reinforcements into coexistence on a non-home planet they control."""
    reason = _carrina_reason(state, player_id)
    if reason is not None:
        raise ValueError(reason)
    target = str(researching_player(state))
    active_effects.add_effect(state, technology.RESEARCH_GRANT, Duration.TURN, owner=target,
                              data={"source": f"leaders:{AGENT}", "by": player_id})
    ability_notes.note(state, player_id, f"leaders:{AGENT}",
                       f"{_name(state, target)} may ignore 1 prerequisite of this research")


def carrina_planets(
    state: GameState, registry: StaticDataRegistry, player_id: str, researcher: str
) -> list[tuple[str, str]]:
    """``(position, planet)``: non-home planets ``researcher`` controls with their units.

    "Non-home" = a planet on the board outside every home system; off-board planet cards
    (Custodia Vigilia - ``state.offboard_planets``) are in no system, so they never qualify
    (user decision 2026-11-30)."""
    return [
        (position, planet)
        for position, system in sorted(state.systems.items())
        if not board_graph.is_home_system(state, registry, position)
        for planet, owner in sorted(system.planet_owners.items())
        if owner == researcher and researcher in coexistence.players_on(system, planet)
    ]


def _can_place_infantry(state: GameState, player_id: str) -> bool:
    left = production.reinforcements_left(state, player_id, "infantry")
    return (left is None or left > 0) and not unit_ops.place_forbidden(state, player_id,
                                                                       "infantry")


def _granted_by(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    by = ctx.get("granted_by")
    return isinstance(by, Mapping) and by.get(f"leaders:{AGENT}") == player_id


@on_event(
    GameEvent.TECHNOLOGY_RESEARCH, Moment.AFTER, _ANY_PLAYER, condition=_granted_by,
    label="Doctor Carrina",
)
def carrina_used(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    researcher = str(ctx.get("player"))
    if _can_place_infantry(state, player_id) and carrina_planets(
        state, _registry(), player_id, researcher
    ):
        _fire(state, player_id, {"ability": CARRINA_PLACE, "target": player_id,
                                 "researcher": researcher}, window=False)


def carrina_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The planet on the MAP, or none (the placement is optional)."""
    options = [
        oi.option(planet, _planet(planet), ref=("planet", planet))
        for _position, planet in carrina_planets(state, registry, decider, str(ctx["researcher"]))
    ]
    options.append(oi.option(_DECLINE, "Do not place infantry"))
    return [oi.choice("planet", "Planet for 1 coexisting infantry", options, always=True)]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _ANY_PLAYER,
    where={"ability": CARRINA_PLACE}, condition=_is_target, decide=True, inputs=carrina_inputs,
    covers=f"leaders:{AGENT}", label="Doctor Carrina: coexisting infantry",
)
def carrina_place(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    planet = str(_params(ctx).get("planet") or _DECLINE)
    if planet == _DECLINE:
        return
    found = dict(
        (p, pos) for pos, p in carrina_planets(state, _registry(), player_id,
                                               str(ctx["researcher"]))
    )
    if planet not in found:
        raise ValueError("Choose a non-home planet that player controls with their units.")
    position = found[planet]
    unit_ops.place_units(state, state.systems[position], planet, player_id, "infantry", 1)
    coexistence.choose(state, position, planet, player_id)
    ability_notes.note(state, player_id, f"leaders:{AGENT}",
                       f"places 1 coexisting infantry on {_planet(planet)}")


# ====================================================================================== Aello


@leaders.register_unlock(COMMANDER)
def _aello_unlocked(state: GameState, _registry_: StaticDataRegistry, player_id: str) -> bool:
    """Unlock: Have an ocean card in play."""
    return bool(oceans.held(state, player_id))


@register(POINT_TECHNOLOGY_COST_DISCOUNTS, _ANY_PLAYER, HookKind.FORBID,
          covers=f"leaders:{COMMANDER}")
def aello_holders(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> frozenset[str]:
    """Aello: When another player spends resources to research a technology: That player may
    reduce the cost by 1; if they do, gain 1 commodity or convert 1 of your commodities to a trade
    good. (Every OTHER holder of the ability - owner, Alliance, Imperia.)"""
    source = HookSource(SOURCE_LEADER, COMMANDER)
    return frozenset(
        other for other in state.players
        if other != player_id and source in rules_hooks.owned_sources(state, other)
    )


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _ANY_PLAYER,
    where={"ability": technology.DISCOUNT_USED}, condition=_is_target, label="Aello",
)
def aello_used(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    researcher = str(ctx.get("player"))
    ability_notes.note(state, player_id, f"leaders:{COMMANDER}",
                       f"{_name(state, researcher)} pays 1 resource less")
    _fire(state, player_id, {"ability": AELLO_PICK, "target": player_id}, window=False)


def aello_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Gain or convert - no "Auto" (user decision 2026-11-27)."""
    options = [oi.option(_GAIN, "Gain 1 commodity")]
    if state.players[decider].commodities > 0:
        options.append(oi.option(_CONVERT, "Convert 1 commodity to a trade good"))
    return [oi.choice("pick", "Aello", options, always=True)]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _ANY_PLAYER, where={"ability": AELLO_PICK},
    condition=_is_target, decide=True, inputs=aello_inputs, covers=f"leaders:{COMMANDER}",
    label="Aello: gain or convert",
)
def aello_pick(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    if str(_params(ctx).get("pick") or _GAIN) == _CONVERT:
        economy.convert_commodities_to_trade_goods(state, player_id, 1)
        detail = "converts 1 commodity to a trade good"
    else:
        economy.gain_commodities(state, player_id, 1)
        detail = "gains 1 commodity"
    ability_notes.note(state, player_id, f"leaders:{COMMANDER}", detail)


# ======================================================== component research queues (hero, bt)


def _queue(state: GameState, key: str) -> list[str]:
    effect = next((e for e in state.active_effects if e.key == key), None)
    return [str(p) for p in effect.data.get("queue", [])] if effect is not None else []


def _set_queue(state: GameState, key: str, owner: str, queue: list[str]) -> None:
    active_effects.remove_by_key(state, key)
    if queue:
        active_effects.add_effect(state, key, Duration.TURN, owner=owner, data={"queue": queue})


def _research_view(
    state: GameState, registry: StaticDataRegistry, decider: str, allowed: list[str] | None
) -> list[dict[str, Any]]:
    return [research_offer.research_input(state, registry, decider, 0, allowed=allowed,
                                          label="Research 1 technology")]


# ====================================================================== Ta Zern (hero)


def wave_options(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    """Non-unit upgrade technologies the player owns or has in the deck."""
    player = state.players[player_id]
    skip = {*technology.ASSIMILATORS, *player.assimilated.values()}
    cards = [*player.technologies, *technology.tech_pool(state, registry, player_id)]
    return [t for t in dict.fromkeys(cards) if t not in skip and not _is_upgrade(t)]


@faction_components.blocker("leader", HERO)
def _hero_blocker(state: GameState, registry: StaticDataRegistry, player_id: str) -> str | None:
    if not wave_options(state, registry, player_id):
        return "There is no non-unit upgrade technology to purge."
    return None


@register_effect_inputs(f"leaders:{HERO}")
def hero_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """The technology in the TechnologyOverlay - no "Auto" (user decision 2026-11-27)."""
    options = [_tech_option(t) for t in wave_options(state, registry, player_id)]
    return [oi.choice("technology", "Technology to purge from every deck", options, always=True)]


def _same_name(registry: StaticDataRegistry, cards: list[str], name: str) -> list[str]:
    return [
        t for t in cards
        if t in registry.technologies and registry.technologies[t].name == name
        and not _is_upgrade(t)
    ]


@register_effect(f"leaders:{HERO}")
def wave_function_collapse(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Ta Zern - Wave Function Collapse - The Laws Unwritten: ACTION: Purge this card and a
    non-unit upgrade technology you own or from your deck; then, purge all cards with the same
    name owned by other players and in other players' decks. Then, each player that purged a
    technology they owned researches another technology. (The card is purged by its cost.)"""
    options = wave_options(state, registry, player_id)
    chosen = str(params.get("technology") or "")
    if chosen not in options:
        raise ValueError("Choose a non-unit upgrade technology you own or have in your deck.")
    name = registry.technologies[chosen].name
    losers: set[str] = set()
    for pid, player in state.players.items():
        skip = {*technology.ASSIMILATORS, *player.assimilated.values()}  # copies are no cards
        deck = list(technology.tech_pool(state, registry, pid))
        for tech_id in _same_name(registry, list(player.technologies), name):
            if tech_id in skip:
                continue
            technology.purge_technology(state, pid, tech_id)
            losers.add(pid)
        for tech_id in _same_name(registry, deck, name):
            technology.purge_from_deck(state, pid, tech_id)
    # A Valefar Assimilator copying the purged card is not a card of that name: the token stays,
    # but loses the copy until the Nekro places it again (user decision 2026-11-30). Not an
    # owned technology, so no replacement research / tokens for it.
    for pid, player in state.players.items():
        for token, copied in list(player.assimilated.items()):
            if _same_name(registry, [copied], name):
                technology.release_assimilated(state, pid, token)
                ability_notes.note(state, pid, f"technologies:{token}",
                                   f"loses its copy of {name}")
    ability_notes.note(
        state, player_id, f"leaders:{HERO}",
        f"purges {name} from every deck; "
        + (", ".join(_name(state, p) for p in _in_order(state, losers)) or "nobody")
        + " lost it",
    )
    homes = board_graph.home_positions_by_player(state, registry)
    areas = {pos: "deepwroughtwave" for pid in {*losers, player_id} for pos in homes.get(pid, [])}
    active_effects.add_effect(state, WAVE_AREAS, Duration.TURN, owner=player_id,
                              data={"areas": areas, "silent": True})
    _set_queue(state, WAVE_QUEUE, player_id, _in_order(state, losers))
    _next_wave(state)


def _next_wave(state: GameState) -> None:
    queue = _queue(state, WAVE_QUEUE)
    registry = _registry()
    while queue:
        target, queue = queue[0], queue[1:]
        _set_queue(state, WAVE_QUEUE, target, queue)
        if technology.researchable_techs(state, registry, target):
            _fire(state, target, {"ability": WAVE_RESEARCH, "target": target,
                                  **research_offer.offer_ctx(0)})
            return


def wave_research_inputs(
    state: GameState, registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return _research_view(state, registry, decider, None)


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _ANY_PLAYER,
    where={"ability": WAVE_RESEARCH}, condition=_is_target, decide=True,
    inputs=wave_research_inputs, covers=f"leaders:{HERO}",
    label="Wave Function Collapse: research",
)
def wave_research(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    registry = _registry()
    params = ctx.get("params") or {}
    tech_id = research_offer.resolve(state, registry, player_id, ctx)
    if (
        tech_id is None
        and research_offer.declined(state, player_id, params)
        and technology.researchable_techs(state, registry, player_id)
    ):
        raise ValueError("You must research another technology.")
    _next_wave(state)


# ========================================================================= Share Knowledge (PN)


def _deepwrought_player(state: GameState) -> str | None:
    registry = rules_hooks.bound_registry()
    if registry is None:
        return None
    for pid, player in state.players.items():
        faction = registry.factions.get(player.faction or "")
        if faction is not None and faction.id == FACTION:
            return pid
    return None


def shareable(state: GameState, registry: StaticDataRegistry, holder: str) -> list[str]:
    """Non-faction, non-unit upgrade technologies the Deepwrought owns and the holder may gain."""
    owner = _deepwrought_player(state)
    if owner is None or owner == holder:
        return []
    pool = technology.tech_pool(state, registry, holder)
    return [
        t for t in state.players[owner].technologies
        if t in pool and not pool[t].faction and not _is_upgrade(t)
        and t not in state.players[holder].technologies
    ]


@promissory_play.action_blocker(SHARE)
def _share_blocker(state: GameState, registry: StaticDataRegistry, holder: str) -> str | None:
    if not shareable(state, registry, holder):
        return "The Deepwrought player owns no technology you could gain with this note."
    return None


@register_effect_inputs(f"promissory_notes:{SHARE}")
def share_inputs(
    state: GameState, registry: StaticDataRegistry, holder: str
) -> list[dict[str, Any]]:
    """The technology in the TechnologyOverlay - no "Auto" (user decision 2026-11-27)."""
    options = [_tech_option(t) for t in shareable(state, registry, holder)]
    return [oi.choice("technology", "Technology to gain until the end of the status phase",
                      options, always=True)]


@register_effect(f"promissory_notes:{SHARE}")
def share_knowledge(
    state: GameState, registry: StaticDataRegistry, holder: str, params: Mapping[str, Any]
) -> None:
    """Share Knowledge: ACTION: Place this card faceup in your play area and gain 1 non-faction,
    non-unit upgrade technology that the Deepwrought player owns; place that technology on this
    card. Return that technology to the deck and this card to the Deepwrought player at the end
    of the status phase."""
    tech_id = str(params.get("technology") or "")
    if tech_id not in shareable(state, registry, holder):
        raise ValueError("Choose a technology the Deepwrought player shares with this note.")
    technology.grant_technology(state, holder, tech_id)
    active_effects.add_effect(
        state, SHARED, Duration.GAME, owner=holder,
        data={"tech": tech_id, "note": str(params.get("__note")),
              "from": str(params.get("__owner"))},
    )
    ability_notes.note(state, holder, f"promissory_notes:{SHARE}",
                       f"gains {_tech(tech_id)} until the end of the status phase")


def _holds_shared(state: GameState, holder: str, _ctx: Mapping[str, Any]) -> bool:
    return bool(active_effects.effects_for(state, holder, SHARED))


@on_event(
    GameEvent.PHASE, Moment.END, HookSource(SOURCE_PROMISSORY, SHARE),
    where={"phase": "status"}, condition=_holds_shared, covers=f"promissory_notes:{SHARE}",
    label="Share Knowledge returns",
)
def share_returns(state: GameState, holder: str, _ctx: Mapping[str, Any]) -> None:
    for effect in active_effects.effects_for(state, holder, SHARED):
        tech_id, note = str(effect.data["tech"]), str(effect.data["note"])
        owner = str(effect.data["from"])
        if tech_id in state.players[holder].technologies:
            technology.return_technology(state, holder, tech_id)
        if note in state.players[holder].promissory_notes_in_play:
            if owner in state.players:
                promissory_notes.return_from_play(state, holder, owner, note)
            else:  # eliminated: the note goes back to the box (share-knowledge 2)
                promissory_notes.remove_from_play(state, holder, note)
        active_effects.remove_effect(state, effect.id)
        ability_notes.note(state, holder, f"promissory_notes:{SHARE}",
                           f"returns {_tech(tech_id)} and Share Knowledge")


promissory_play.stays_after_elimination(SHARE)


# ============================================================================= D.W.S. Luminous


@register(POINT_MOVEMENT_PASS_FOREIGN_SHIPS, HookSource(SOURCE_UNIT, FLAGSHIP), HookKind.PERMIT,
          covers=f"units:{FLAGSHIP}")
def luminous_passes(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """D.W.S. Luminous: This ship can move through systems that contain your units, even if other
    players' units are present; if it would, apply +1 to its move value for each of those
    systems."""
    return ctx.get("base_type") == "flagship" and _has_units(
        state, player_id, str(ctx.get("position"))
    )


@register(POINT_MOVEMENT_ROUTE_BONUS, HookSource(SOURCE_UNIT, FLAGSHIP), HookKind.MODIFY)
def luminous_range(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """+1 per system the route passes THROUGH that contains your units (d-w-s-luminous 1)."""
    if ctx.get("base_type") != "flagship":
        return 0
    passed = set(ctx.get("route", [])[1:-1])
    return sum(1 for position in passed if _has_units(state, player_id, str(position)))


# ==================================================================================== Eanautic


def mech_planets(state: GameState, player_id: str, position: str) -> list[str]:
    """Planets of the system where the player's mech is coexisting."""
    system = state.systems.get(position)
    if system is None:
        return []
    return [
        planet for planet in sorted(system.planet_units)
        if unit_ops.count_in_zone(system, planet, player_id, "mech") > 0
        and coexistence.is_coexisting(state, position, planet, player_id)
    ]


def home_destinations(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str]]:
    homes = board_graph.home_positions_by_player(state, registry).get(player_id, [])
    return [
        (position, planet) for position in sorted(homes) if position in state.systems
        for planet, owner in sorted(state.systems[position].planet_owners.items())
        if owner == player_id
    ]


def _eanautic_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    position = str(ctx.get("position"))
    return (
        ctx.get("player") != player_id
        and bool(mech_planets(state, player_id, position))
        and any(pos != position for pos, _p in home_destinations(state, _registry(), player_id))
    )


def eanautic_inputs(
    state: GameState, registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Planet and destination on the MAP, how many mechs and infantry move."""
    position = str(ctx.get("position"))
    system = state.systems[position]
    planets = mech_planets(state, player_id, position)
    destinations = [
        p for pos, p in home_destinations(state, registry, player_id) if pos != position
    ]
    fields = [oi.choice("planet", "Planet your units leave", [
        oi.option(p, _planet(p), ref=("planet", p)) for p in planets
    ])]
    for planet in planets:
        when = oi.when_in("planet", planet)
        mechs = unit_ops.count_in_zone(system, planet, player_id, "mech")
        infantry = unit_ops.count_in_zone(system, planet, player_id, "infantry")
        fields.append(oi.number(f"mech_{planet}", f"Mechs from {_planet(planet)}", 1, mechs,
                                when=when))
        if infantry:
            fields.append(oi.number(f"infantry_{planet}", f"Infantry from {_planet(planet)}", 0,
                                    infantry, when=when))
    fields.append(oi.choice("destination", "Planet in your home system", [
        oi.option(p, _planet(p), ref=("planet", p)) for p in destinations
    ]))
    return fields


@on_event(
    GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, HookSource(SOURCE_UNIT, MECH), optional=True,
    condition=_eanautic_ready, inputs=eanautic_inputs, covers=f"units:{MECH}",
    label="Eanautic: return home",
)
def eanautic(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Eanautic: When another player activates this system, if this unit is coexisting, you may
    move it and any of your infantry on its planet to a planet you control in your home
    system."""
    position = str(ctx["position"])
    params = _params(ctx)
    planets = mech_planets(state, player_id, position)
    planet = str(params.get("planet") or (planets[0] if planets else ""))
    homes = dict(
        (p, pos) for pos, p in home_destinations(state, _registry(), player_id)
        if pos != position
    )
    destination = str(params.get("destination") or next(iter(homes), ""))
    if planet not in planets or destination not in homes:
        raise ValueError("Choose a planet with your coexisting mech and a home planet you control.")
    system, target = state.systems[position], state.systems[homes[destination]]
    mechs = int(params.get(f"mech_{planet}") or 1)
    infantry = int(params.get(f"infantry_{planet}") or 0)
    for base_type, count in (("mech", mechs), ("infantry", infantry)):
        have = unit_ops.count_in_zone(system, planet, player_id, base_type)
        if count < 0 or count > have:
            raise ValueError(f"You have {have} {base_type} on {_planet(planet)}.")
        if count:
            unit_ops.transfer_units(state, system, planet, target, destination, player_id,
                                    base_type, count)
    active_effects.add_effect(
        state, MECH_MOVE, Duration.TURN, owner=player_id,
        data={"areas": {position: "eanautic_from", homes[destination]: "eanautic_to"},
              "silent": True},
    )
    ability_notes.note(state, player_id, f"units:{MECH}",
                       f"moves {mechs} mech(s) and {infantry} infantry from {_planet(planet)} to "
                       f"{_planet(destination)}")
    triggers.repeat_offer(state, player_id, f"units:{MECH}", ctx)


# =========================================================================== Visionaria Select


def can_join(state: GameState, owner: str, player_id: str) -> bool:
    return (
        economy.spendable_trade_goods(state, player_id) >= _SELECT_COST
        and bool(promissory_notes.giveable(state, player_id, owner))
    )


def _select_helps(state: GameState, owner: str) -> list[str]:
    """Other players able to take part (3 trade goods and a note to give) may ask for it."""
    return [p for p in state.players if p != owner and can_join(state, owner, p)]


# Cooperative ACTION (RULES.md 54.15 e): another player may ask / pay the Deepwrought to play it
# on the Deepwrought's turn; mutual - the Deepwrought gains the researched technologies too. Every
# other player still decides on their own whether to take part (select_join).
cooperative.register_pull_component("breakthrough", BREAKTHROUGH, _select_helps, mutual=True)


@faction_components.blocker("breakthrough", BREAKTHROUGH)
def _select_blocker(state: GameState, _registry_: StaticDataRegistry, player_id: str
                    ) -> str | None:
    if not any(can_join(state, player_id, p) for p in state.players if p != player_id):
        return "No other player has 3 trade goods and a promissory note to give."
    return None


@register_effect(f"breakthroughs:{BREAKTHROUGH}")
def visionaria_select(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _params_: Mapping[str, Any]
) -> None:
    """Visionaria Select: ACTION: Exhaust this card to allow each other player to spend 3 trade
    goods and give you 1 promissory note. Each player that does may research a non-faction,
    non-unit upgrade technology. You also gain each technology researched in this way."""
    others = _in_order(state, set(state.players) - {player_id})
    _set_queue(state, SELECT_QUEUE, player_id, others)
    _next_participant(state, player_id)


def _next_participant(state: GameState, owner: str) -> None:
    queue = _queue(state, SELECT_QUEUE)
    while queue:
        target, queue = queue[0], queue[1:]
        _set_queue(state, SELECT_QUEUE, owner, queue)
        if can_join(state, owner, target):
            _fire(state, target, {"ability": SELECT_JOIN, "target": target, "owner": owner})
            return


def _note_option(state: GameState, registry: StaticDataRegistry, note: str) -> dict[str, Any]:
    name, _text = promissory_play.note_text(state, registry, note)
    return oi.option(note, name, ref=("promissory", note))


def join_select_inputs(
    state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The participant chooses the note (visionaria-select 2) - or declines."""
    options = [
        _note_option(state, registry, n)
        for n in promissory_notes.giveable(state, decider, str(ctx["owner"]))
    ]
    options.append(oi.option(_DECLINE, "Do not take part"))
    return [oi.choice(
        "note", f"Spend {_SELECT_COST} trade goods and give 1 promissory note", options,
        always=True,
    )]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _ANY_PLAYER, where={"ability": SELECT_JOIN},
    condition=_is_target, decide=True, inputs=join_select_inputs,
    covers=f"breakthroughs:{BREAKTHROUGH}", label="Visionaria Select: take part",
)
def select_join(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    owner = str(ctx["owner"])
    note = str(_params(ctx).get("note") or _DECLINE)
    if note == _DECLINE:
        _next_participant(state, owner)
        return
    if not can_join(state, owner, player_id) or note not in promissory_notes.giveable(
        state, player_id, owner
    ):
        raise ValueError("You cannot take part with that note.")
    economy.spend_as_trade_goods(state, player_id, _SELECT_COST)
    promissory_notes.transfer(state, player_id, owner, note)  # no transaction (select 3)
    ability_notes.note(state, player_id, f"breakthroughs:{BREAKTHROUGH}",
                       f"spends {_SELECT_COST} trade goods and gives a promissory note",
                       position=state.players[player_id].home_position)
    if select_researchable(state, _registry(), player_id):
        _fire(state, player_id, {"ability": SELECT_RESEARCH, "target": player_id,
                                 "owner": owner, **research_offer.offer_ctx(0)})
    else:
        _next_participant(state, owner)


def select_researchable(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[str]:
    return [
        t.id for t in technology.researchable_techs(state, registry, player_id)
        if not t.faction and _UNIT_UPGRADE not in t.types
    ]


def select_research_inputs(
    state: GameState, registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return _research_view(state, registry, decider, select_researchable(state, registry, decider))


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _ANY_PLAYER,
    where={"ability": SELECT_RESEARCH}, condition=_is_target, decide=True,
    inputs=select_research_inputs, label="Visionaria Select: research",
)
def select_research(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    registry = _registry()
    owner = str(ctx["owner"])
    allowed = select_researchable(state, registry, player_id)
    tech_id = research_offer.resolve(
        state, registry, player_id, {**ctx, research_offer.ALLOWED_KEY: allowed}
    )
    if (
        tech_id is not None
        and not technology.research_replaced(state, player_id)  # the Nekro (select 5)
        and owner in state.players
        and tech_id not in state.players[owner].technologies  # (select 4)
        and tech_id in technology.tech_pool(state, registry, owner)
    ):
        technology.grant_technology(state, owner, tech_id)
        ability_notes.note(state, owner, f"breakthroughs:{BREAKTHROUGH}",
                           f"also gains {_tech(tech_id)}")
    _next_participant(state, owner)

