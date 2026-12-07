"""Efekty kart akcji z oknem ACTION: technologie, relikty, planety, ekonomia (RULES.md 53).

Zmiany stanu wyłącznie przez funkcje centralne (RULES.md 43.1a): ``technology`` (badanie, zdobycie,
zwrot), ``economy`` (TG), ``payment`` (wpływ), ``exhaust``, ``relic_fragments``, ``exploration``,
``unit_ops``, ``expeditions.gain_breakthrough``. Teksty kart w docstringach to dosłowne cytaty
z ``assets/data/action_cards``; legalne cele liczy ``card_targets_economy`` (te same listy
pokazuje formularz). Reguły: ``docs/rules/R53.md`` (podsekcja „grupa ekonomia").
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    active_effects,
    dice,
    economy,
    exhaust,
    expeditions,
    exploration,
    exploration_frontier,
    payment,
    reaction_cards,
    relic_fragments,
    research_offer,
    technology,
    timing,
    triggers,
    unit_immunity,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState
from src.core.hooks import card_labels
from src.core.hooks import card_targets_economy as targets
from src.core.hooks.card_helpers import system_of_planet, system_param
from src.core.planet_stats import resources_of
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import on_event, register_effect, register_effect_inputs
from src.core.state_grid import grid_from_state
from src.core.unit_catalog import is_space_dock
from src.core.unit_ops import UnitCause

_REVEAL = 3  # „Reveal the top 3 cards”
_FOCUSED_COST = 4  # „Spend 4 trade goods”
# Krok „zbadaj” Focused Research: decyzja gracza po zagraniu karty (okno badania).
_FOCUSED_RESEARCH = "f_researched"
_DIVERT_RESEARCH = "divert_funding"
_PLAGIARIZE_COST = 5  # „Spend 5 influence”
_UNSTABLE_MAX = 3  # „up to 3 infantry”


def _text(params: Mapping[str, Any], key: str, message: str) -> str:
    value = params.get(key)
    if not isinstance(value, str):
        raise ValueError(message)
    return value


def _str_list(params: Mapping[str, Any], key: str) -> list[str]:
    value = params.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"'{key}' must be a list of ids.")
    return list(value)


@register_effect("action_cards:arch_expedition")
def archaeological_expedition(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Archaeological Expedition: Reveal the top 3 cards of an exploration deck that matches a
    planet you control; gain any relic fragments that you reveal and discard the rest.
    """
    deck = _text(params, "deck", "Choose an exploration deck that matches a planet you control.")
    if deck not in targets.matching_decks(state, registry, player_id):
        raise ValueError("Choose an exploration deck that matches a planet you control ('deck').")
    # The revealed cards and the fate of each go public (``card_reveal`` - Activity + banner).
    exploration.reveal_fragments(
        state, registry, player_id, deck, _REVEAL, source="action_card:arch_expedition"
    )


@register_effect("action_cards:brilliance")
def brilliance(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Brilliance: Ready 1 of your planets that has a technology specialty or choose 1 player to
    gain their breakthrough.

    ``mode`` = ``ready_planet`` (+ ``planet``) albo ``breakthrough`` (+ ``player``, może być sam
    grający - C_action_cards). Bez ``mode`` decyduje to, co gracz wskazał w formularzu: planeta
    (mapa) ALBO gracz - dokładnie jedno. Zdobycie przełomu robi też rzut na The Fracture.
    """
    mode = params.get("mode")
    if mode is None:
        picked_planet = bool(params.get("planet"))
        picked_player = bool(params.get("player"))
        if picked_planet and picked_player:
            raise ValueError("Brilliance: ready a planet OR give a breakthrough, not both.")
        mode = "ready_planet" if picked_planet else "breakthrough" if picked_player else None
    if mode == "ready_planet":
        planet = _text(params, "planet", "Choose 1 of your planets with a technology specialty.")
        if planet not in targets.specialty_planets_owned(state, registry, player_id):
            raise ValueError("Choose 1 of your planets with a technology specialty ('planet').")
        exhaust.ready_planets(state, player_id, [planet])
    elif mode == "breakthrough":
        target = _text(params, "player", "Choose 1 player to gain their breakthrough.")
        if target not in targets.breakthrough_targets(state, registry):
            raise ValueError(
                "Choose a player whose faction has a breakthrough they have not gained ('player')."
            )
        expeditions.gain_breakthrough(state, registry, grid_from_state(state, registry), target)
    else:
        raise ValueError("Choose 'ready_planet' or 'breakthrough' ('mode').")


@register_effect("action_cards:divert_funding")
def divert_funding(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Divert Funding: Return a non-unit upgrade, non-faction technology that you own to your
    technology deck. Then, research another technology.

    Zwrócona technologia nie liczy się do prerekwizytów i nie może być badana ponownie. Badaną
    technologię gracz wybiera PO zagraniu, w oknie badania (``core/research_offer``) - F_xxcha:
    „If an action card instructs a player to research a technology, that player need not announce
    what technology they are researching until all other players has declined to play Instinct
    Training”.
    """
    returned = _text(params, "return_technology", "Choose a technology to return.")
    if returned not in {t.id for t in targets.returnable_techs(state, registry, player_id)}:
        raise ValueError(
            "Choose a non-unit upgrade, non-faction technology you own ('return_technology')."
        )
    allowed = [
        tech.id
        for tech in technology.researchable_techs(state, registry, player_id, without=returned)
        if tech.id != returned
    ]
    if not allowed:
        raise ValueError("There is no other technology you could research after returning it.")
    technology.return_technology(state, player_id, returned)
    research_offer.begin(state, player_id, _DIVERT_RESEARCH, 0, allowed=allowed)


research_offer.register_decision(
    _DIVERT_RESEARCH, "Divert Funding: research another technology", "action_cards:divert_funding"
)


@register_effect("action_cards:f_researched")
def focused_research(
    state: GameState, registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Focused Research: Spend 4 trade goods to research 1 technology

    Technologię i zapłatę wybiera się PO zagraniu, w oknie badania (``core/research_offer``):
    w tym czasie Doctor Sucaban obniża koszt przed zapłatą (RULES.md 62.3), dlatego kartę wolno
    zagrać także z mniej niż 4 TG, gdy zniżka może pokryć różnicę.
    """
    if not targets.focused_research_options(state, registry, player_id):
        raise ValueError(
            f"You need {_FOCUSED_COST} trade goods and a technology you can research."
        )
    research_offer.begin(state, player_id, _FOCUSED_RESEARCH, _FOCUSED_COST, trade_goods_only=True)


research_offer.register_decision(
    _FOCUSED_RESEARCH, "Focused Research: research 1 technology", "action_cards:f_researched"
)


@register_effect("action_cards:plagiarize")
def plagiarize(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Plagiarize: Spend 5 influence and choose a non-faction technology owned by 1 of your
    neighbors. Gain that technology.

    Zdobycie ignoruje prerekwizyty (C_action_cards).
    """
    tech_id = _text(params, "technology", "Choose a technology owned by a neighbor.")
    if tech_id not in targets.plagiarize_options(state, registry, player_id):
        raise ValueError(
            "Choose a non-faction technology owned by one of your neighbors ('technology')."
        )
    planets, trade_goods = payment.parse_payment(dict(params))
    paid = payment.validate_payment(state, registry, player_id, "influence", planets, trade_goods)
    if paid < _PLAGIARIZE_COST:
        raise ValueError(f"Spend at least {_PLAGIARIZE_COST} influence (you chose {paid}).")
    payment.apply_payment(state, player_id, planets, trade_goods)
    technology.grant_technology(state, player_id, tech_id)


@register_effect("action_cards:seize")
def seize_artifact(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Seize Artifact: Choose 1 of your neighbors that has 1 or more relic fragments. That player
    must give you 1 relic fragment of your choice.
    """
    target = _text(params, "player", "Choose 1 of your neighbors that has a relic fragment.")
    if target not in targets.neighbor_ids(state, registry, player_id):
        raise ValueError("Choose 1 of your neighbors ('player').")
    fragment = _text(params, "fragment", "Choose 1 relic fragment of that player.")
    relic_fragments.transfer(state, target, player_id, fragment)


@register_effect("action_cards:uprising")
def uprising(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Uprising: Exhaust 1 non-home planet controlled by another player. Then gain trade goods
    equal to its resource value.
    """
    planet = _text(params, "planet", "Choose 1 non-home planet controlled by another player.")
    owners = dict(targets.uprising_targets(state, registry, player_id))
    if planet not in owners:
        raise ValueError(
            "Choose 1 ready, non-home planet controlled by another player ('planet')."
        )
    exhaust.exhaust_planets(state, owners[planet], [planet])
    economy.gain_trade_goods(state, player_id, resources_of(state, registry, planet))


@register_effect("action_cards:probe")
def exploration_probe(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Exploration Probe: Explore a frontier token that is in or adjacent to a system that
    contains 1 or more of your ships.

    Karta z talii frontier otwiera okno eksploracji (jak Dark Energy Tap).
    """
    position = _text(params, "position", "Choose a system with a frontier token.")
    if position not in targets.probe_systems(state, registry, player_id):
        raise ValueError(
            "Choose a frontier token in or adjacent to a system with your ships ('position')."
        )
    exploration_frontier.start_frontier(state, registry, player_id, position)


@register_effect("action_cards:unstable")
def unstable_planet(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Unstable Planet: Choose 1 hazardous planet. Exhaust that planet and destroy up to 3
    infantry on it.

    ⚠ ZAŁOŻENIE: giną piechoty kontrolera planety; ``count`` to wybór gracza (0..3, nie więcej
    niż stoi na planecie).
    """
    planet = _text(params, "planet", "Choose 1 hazardous planet.")
    owners = dict(targets.hazardous_planets(state, registry))
    if planet not in owners:
        raise ValueError("Choose 1 hazardous planet controlled by a player ('planet').")
    count = params.get("count", 0)
    if isinstance(count, bool) or not isinstance(count, int) or not 0 <= count <= _UNSTABLE_MAX:
        raise ValueError(f"'count' must be a number from 0 to {_UNSTABLE_MAX}.")
    owner = owners[planet]
    system = system_of_planet(state, planet)
    have = unit_ops.count_in_zone(system, planet, owner, "infantry")
    if count > have:
        raise ValueError(f"There are only {have} infantry on that planet ('count').")
    exhaust.exhaust_planets(state, owner, [planet])
    if count and not unit_immunity.immune_to_action_card(state, owner, "infantry", player_id):
        unit_ops.remove_units(state, system, planet, owner, "infantry", count, UnitCause.DESTROYED)


@register_effect("action_cards:tactical")
def tactical_bombardment(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Tactical Bombardment: Choose 1 system that contains 1 or more of your units that have
    BOMBARDMENT. Exhaust each planet controlled by other players in that system.

    Można wybrać system bez gotowych cudzych planet (C_action_cards).
    """
    system = system_param(state, params)
    if system.position not in {
        s.position for s in targets.bombardment_systems(state, registry, player_id)
    }:
        raise ValueError("Choose a system with 1 or more of your units with Bombardment.")
    for planet, owner in system.planet_owners.items():
        if owner != player_id and owner in state.players:
            exhaust.exhaust_planets(state, owner, [planet])


# --- PAX Tactical Bombardment (R67 §67.8 point 7, R53 53.5.e) ---------------------------------
# Replacement text: "Choose a system that contains another player's ready planet and is adjacent
# to or contains 1 or more of your units that have BOMBARDMENT. Roll for each BOMBARDMENT ability
# of these units. For each hit, exhaust 1 planet controlled by another player in that system."
# The roll is a physical d10 outside any InvasionState (``dice.record_table_roll``); the planet
# OWNER assigns the hits, as for bombardment (user decision 2026-12-05) - an offer per owner in
# seating order, each choosing up to the hits still left.

_PAX = variants.BLACK_SPECTRUM
_TACTICAL_PICK = "tactical_pick"  # effect/hook of the owner's "which planets" decision
_TACTICAL_ROLL = "tactical_bombardment"  # table-roll kind (UI animation)


def _pax_bombard_rolls(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str
) -> tuple[list[int], int, int]:
    """Roll one die per BOMBARDMENT ability of the units in or next to the system.

    ``(results, hits, lowest hit value)``. The dice come from ``dice.roll_dice`` (one seeded
    stream for the whole card) and the table roll is recorded by the caller.
    """
    groups = targets.bombardment_groups_in(state, registry, player_id, position)
    if not groups:
        raise ValueError("Choose a system with 1 or more of your units with Bombardment.")
    total = sum(group.count * group.dice_per_unit for group in groups)
    rolled, results = dice.roll_dice(state, total)
    state.adopt(rolled)
    hits = 0
    start = 0
    for group in groups:
        count = group.count * group.dice_per_unit
        hits += dice.count_hits(results[start:start + count], group.hits_on)
        start += count
    return results, hits, min(group.hits_on for group in groups)


def _tactical_effect(state: GameState, player_id: str) -> Any:
    return next(
        (
            effect
            for effect in state.active_effects
            if effect.key == f"action_cards:{_TACTICAL_PICK}" and effect.owner == player_id
        ),
        None,
    )


def _open_tactical_owner(state: GameState, player_id: str) -> None:
    """Offer the next other player the choice of which of THEIR ready planets to exhaust."""
    effect = _tactical_effect(state, player_id)
    if effect is None:
        return
    owners = [str(pid) for pid in effect.data.get("owners", [])]
    remaining = int(effect.data.get("remaining", 0))
    while owners and remaining > 0:
        owner_id = owners[0]
        effect.data["owners"] = owners[1:]
        ready = targets.battle_ready_planets(
            state, str(effect.data.get("position")), player_id
        ).get(owner_id, [])
        if not ready:
            owners = [str(pid) for pid in effect.data["owners"]]
            continue
        triggers.fire(
            state, GameEvent.ACTION_CARD_PLAYED, Moment.AFTER, subject=player_id,
            ctx={
                "player": player_id, "card": _TACTICAL_PICK, "target": owner_id,
                "position": effect.data.get("position"), "hits": remaining,
            },
        )
        return
    active_effects.remove_effect(state, effect.id)


def _tactical_decider(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


@register_effect("action_cards:tactical", variant=_PAX)
def tactical_bombardment_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """PAX Tactical Bombardment: roll the BOMBARDMENT abilities, then the owners assign hits."""
    system = system_param(state, params)
    if system.position not in {
        s.position for s in targets.tactical_bombardment_systems(state, registry, player_id)
    }:
        raise ValueError(
            "Choose a system with another player's ready planet that is adjacent to or "
            "contains your units with Bombardment."
        )
    results, hits, hits_on = _pax_bombard_rolls(state, registry, player_id, system.position)
    dice.record_table_roll(
        state, player_id, _TACTICAL_ROLL, "Tactical Bombardment", results,
        hits_on=hits_on,
        summary=f"{hits} planet(s) exhausted" if hits else "No hits.",
    )
    owners = [
        pid
        for pid in timing.build_response_queue(state, player_id)
        if pid in targets.battle_ready_planets(state, system.position, player_id)
    ]
    if hits <= 0 or not owners:
        return
    active_effects.add_effect(
        state, f"action_cards:{_TACTICAL_PICK}", Duration.TURN, owner=player_id,
        data={"position": system.position, "owners": owners, "remaining": hits},
    )
    _open_tactical_owner(state, player_id)


def tactical_pick_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str,
    ctx: Mapping[str, Any],
) -> list[Any]:
    """Form of the planet owner: which of their ready planets in the system to exhaust."""
    owner = str(ctx.get("player") or "")
    effect = _tactical_effect(state, owner)
    if effect is None:
        return []
    position = str(effect.data.get("position"))
    ready = targets.battle_ready_planets(state, position, owner).get(decider, [])
    remaining = int(effect.data.get("remaining", 0))
    labels = {
        planet: (registry.planets[planet].name if planet in registry.planets else planet)
        for planet in ready
    }
    return [oi.multi(
        "planets",
        f"Tactical Bombardment: {remaining} planet(s) to exhaust",
        [oi.option(p, labels[p]) for p in ready],
        0,
        min(remaining, len(ready)),
        "Choose the planets that become exhausted (the hits are assigned by their owner).",
    )]


@on_event(
    GameEvent.ACTION_CARD_PLAYED,
    Moment.AFTER,
    reaction_cards.card_effect_source(_TACTICAL_PICK),
    where={"card": _TACTICAL_PICK},
    inputs=tactical_pick_inputs,
    decide=True,
    decider=_tactical_decider,
    covers="action_cards:tactical",
    variant=_PAX,
    label="Tactical Bombardment: planets to exhaust",
)
def _tactical_planet_offer(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Answer of the planet owner: ``params['planets']`` (the effect validates and applies)."""
    effect = _tactical_effect(state, player_id)
    if effect is None:
        raise ValueError("Tactical Bombardment is not waiting for planets.")
    owner_id = str(ctx.get("decider") or "")
    position = str(effect.data.get("position"))
    ready = targets.battle_ready_planets(state, position, player_id).get(owner_id, [])
    picked = (ctx.get("params") or {}).get("planets", [])
    if not isinstance(picked, list):
        raise ValueError("'planets' must be a list of planet ids.")
    if len(set(picked)) != len(picked) or any(p not in ready for p in picked):
        raise ValueError("Choose ready planets of that player in the bombarded system.")
    remaining = int(effect.data.get("remaining", 0))
    if len(picked) > remaining:
        raise ValueError(f"Only {remaining} hit(s) are left to assign.")
    exhaust.exhaust_planets(state, owner_id, picked)
    effect.data["remaining"] = remaining - len(picked)
    _open_tactical_owner(state, player_id)


@register_effect_inputs("action_cards:tactical", variant=_PAX)
def tactical_pax_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Any]:
    options = [
        oi.option(
            system.position, card_labels.describe_system(state, registry, system.position)
        )
        for system in targets.tactical_bombardment_systems(state, registry, player_id)
    ]
    return [oi.choice("position", "System with another player's ready planet", options)]


@register_effect("action_cards:meltdown")
def reactor_meltdown(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Reactor Meltdown: Destroy 1 space dock in a non-home system.

    Nie wolno zniszczyć własnego doku ani doku w cudzym systemie domowym (C_action_cards).
    """
    planet = _text(params, "planet", "Choose the planet with a space dock to destroy.")
    owner = _text(params, "owner", "Choose the owner of the space dock.")
    if (planet, owner) not in targets.meltdown_targets(state, registry, player_id):
        raise ValueError("Choose another player's space dock in a non-home system.")
    system = system_of_planet(state, planet)
    docks = [
        base_type
        for base_type, count in system.planet_units.get(planet, {}).get(owner, {}).items()
        if count > 0 and is_space_dock(base_type, registry)
    ]
    docks = [
        base_type for base_type in docks
        if not unit_immunity.immune_to_action_card(state, owner, base_type, player_id)
    ]
    if not docks:
        raise ValueError("That space dock cannot be affected by this action card.")
    unit_ops.remove_units(state, system, planet, owner, docks[0], 1, UnitCause.DESTROYED)
