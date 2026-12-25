"""PAX (Absol) agenda outcomes - batch 1: directives and revotes (R67 §67.8, T-0123).

The second slice of the Absol agenda deck. Every card replaces an official namesake in
place, so the official hook of that card is off and this module registers the Absol text as
``variant=absol`` (R67 §67.8 point 7). An official game never sees these registrations.

Cards: Arms Reduction, Clandestine Operations, Classified Document Leak, Ixthian Artifact,
Judicial Abolishment, Mutiny, New Constitution, Miscount Disclosed, Regulated Conscription,
Prophecy of Ixth, Publicize Weapon Schematics, Conventions of War.

Card texts: ``assets/data/agendas/absol.json``; sources: ``docs/rules/R51.md`` §51.8 and the
official rulings in ``docs/rules_tirules/C_agendas.md``. Mechanics: ``core.agenda_tally``
("the player who cast the most votes", notes in vote order) and the revote primitive of
``core.agenda_phase`` (``schedule_revote``).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    agenda_phase,
    agenda_tally,
    card_draw,
    command_tokens,
    custodians,
    economy,
    exhaust,
    exploration,
    objectives,
    payment,
    promissory_notes,
    research_offer,
    rules_hooks,
    state_grid,
    strategy_phase,
    technology,
    variants,
)
from src.core.agenda_tally import RESOLVED, TopVoterQuery
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState
from src.core.hooks import agendas_directives as official
from src.core.hooks.action_card_inputs import (
    Input,
    _choice,
    _option,
    _player_label,
)
from src.core.hooks.agendas_common import (
    agenda_source,
    bound_registry,
    chosen_units,
    covers,
    destroy_choice_input,
    destroy_units,
    effect_key,
    effect_source,
    elected,
    finish,
    fire_followup,
    is_elected,
    lose_points,
    on_outcome,
    schedule,
    unit_instances,
)
from src.core.hooks.card_helpers import (
    place_from_reinforcements,
    with_trait,
)
from src.core.offer_inputs import multi
from src.core.production import reinforcements_left
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, on_event, register

PAX = variants.ABSOL

# One rule source for the internal follow-up decisions (owned by every player; the condition on
# each hook names the one who answers). These events are never fired by an official card.
_RULE = rules_hooks.declare_rule_source("agendas:pax:batch1")

# Internal abilities of the multi-step cards.
ARMS_RESEARCH = "agendas:arms_reduction:pax:research"
ARMS_PLACE = "agendas:arms_reduction:pax:place"
CLAND_TOKENS = "agendas:cladenstine:pax:tokens"
CLAND_REMOVE = "agendas:cladenstine:pax:remove"
ABOLISH_OUTCOME = "agendas:abolishment:pax:outcome"
CONSTITUTION_NOTE = "agendas:constitution:pax:note"
SCHEMATICS_GAIN = "agendas:schematics:pax:gain"
PROPHECY_TAKE = "agendas:prophecy:pax:take"
MOST_CHOOSE = "agendas:most_planets:pax:choose"

# Effect keys (deferred state of a card; the attachment effect keeps the Ixthian hooks owned).
MISCOUNT_EXTRA = effect_key("miscount", "pax")
ARTIFACT_ATTACH = effect_key("artifact", "pax_attach")
CONSCRIPTION_EXHAUST = effect_key("conscription", "pax")

# Card numbers (texts: assets/data/agendas/absol.json).
_ARMS_DREADNOUGHT_TG = 2  # "2 trade goods for each dreadnought"
_ARMS_CRUISER_TG = 1  # "1 trade good for each cruiser"
_LEAK_CARDS = 2  # "or draw 2 action cards if they do not"
_ABOLISH_COST = 6  # "may spend 6 influence"
_CLAND_TOKENS = 2  # "gains 2 command tokens"
_POLITICS = "Politics"  # the strategy card both directives exhaust
_PROPHECY_RETURN = 2  # "unless they produce 2 or more fighters"
_PROPHECY_TAKE = 4  # "if they produce 4 or more fighters"
_CONSCRIPTION_TG = 1  # "1 trade good for every industrial planet"
_CONVENTIONS_TG = 1  # "1 trade good for each of their cultural planets"
_ARMS_PLACE = {"dreadnought": 1, "cruiser": 2}  # "place 1 dreadnought or 2 cruisers"


def _registry() -> StaticDataRegistry:
    return bound_registry()


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _effect(state: GameState, key: str, owner: str | None = None) -> Any:
    for effect in state.active_effects:
        if effect.key == key and (owner is None or effect.owner == owner):
            return effect
    return None


def _law(state: GameState, card: str) -> str | None:
    """The law's value in play (``for`` / a player / the elected component), blank-aware."""
    if rules_hooks.laws_blank(state):  # Law's Order blanks every law this turn (RULES.md 62.25)
        return None
    return agenda_phase.law_outcome(state, card)


def _law_for(state: GameState, card: str) -> bool:
    return _law(state, card) == "for"


def _unit_upgrade_base_type(registry: StaticDataRegistry, tech_id: str) -> str | None:
    """Base unit type a unit upgrade technology upgrades (registry data, never a name)."""
    for unit in registry.units.values():
        if unit.required_tech_id == tech_id:
            return str(unit.base_type)
    return None


def _unit_upgrades(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Any]:
    """Unit upgrade technologies in the deck the player can RESEARCH now.

    ``technology.plan_with_skips`` decides it with the player's available (free) skips, so every
    technology the offer lists is a legal answer and picking one never fails.
    """
    owned = set(state.players[player_id].technologies)
    skips = [value for value, _label in technology.skip_choices(state, registry, player_id)]
    return [
        tech
        for tech in technology.tech_pool(state, registry, player_id).values()
        if technology.UNIT_UPGRADE in tech.types
        and tech.id not in owned
        and technology.plan_with_skips(state, registry, player_id, tech.id, skips) is not None
    ]


def _research_offer(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    candidates: list[Any],
    label: str,
) -> list[Input]:
    """Form "research 1 technology" over ``candidates`` (the researchable ones first).

    The technology is optional (the Absol "may research"): confirming with nothing selected
    skips the research, so the caller's next step always follows.
    """
    if not candidates:
        return []
    if technology.research_replaced(state, player_id):
        return [
            research_offer.replaced_researches_input(
                state, registry, player_id, minimum=0, maximum=1
            )
        ]
    researchable = {
        tech.id for tech in technology.researchable_techs(state, registry, player_id)
    }
    ordered = sorted(candidates, key=lambda t: (t.id not in researchable, str(t.id)))
    options = [_option(tech.id, str(tech.name or tech.id)) for tech in ordered]
    inputs: list[Input] = [
        multi(
            "techs", label, options, 0, 1,
            hint="Pick a technology, or confirm with none selected to skip the research.",
        )
    ]
    skips = [
        _option(value, text)
        for value, text in technology.skip_choices(state, registry, player_id)
    ]
    if skips:
        inputs.append(
            multi(
                "skips",
                "Exhaust to ignore prerequisites (optional)",
                skips,
                0,
                len(skips),
                hint="A planet with a technology specialty ignores 1 prerequisite of its colour.",
            )
        )
    return inputs


def _politics_initiative(registry: StaticDataRegistry) -> int | None:
    """Initiative of the Politics strategy card (the number lives in the assets)."""
    for card in registry.strategy_card_set():
        if str(card.name or "").strip().lower() == _POLITICS.lower():
            return int(card.initiative)
    return None


def _exhaust_politics(state: GameState) -> None:
    initiative = _politics_initiative(_registry())
    if initiative is not None:
        exhaust.exhaust_strategy_card_by_initiative(state, initiative)


def _left_of(state: GameState, player_id: str) -> str | None:
    """The player on ``player_id``'s left (next seat clockwise; seats are stored clockwise)."""
    order = [pid for pid in state.seating_order if pid in state.players]
    if len(order) < 2 or player_id not in order:
        return None
    return order[(order.index(player_id) + 1) % len(order)]


def _most_with(
    state: GameState, registry: StaticDataRegistry, exclude: str, trait: str
) -> list[str]:
    """Every player with the most planets of ``trait``, in speaker order, ``exclude`` dropped.

    An empty list = nobody controls such a planet; several names = a tie the speaker settles
    (C_agendas, the general "ties go to the speaker" point).
    """
    order = strategy_phase.speaker_order(state)
    counts = {
        pid: len(with_trait(state, registry, pid, trait))
        for pid in order
        if pid != exclude
    }
    if not counts or max(counts.values(), default=0) == 0:
        return []
    best = max(counts.values())
    return [pid for pid in order if counts.get(pid) == best]


def _most_with_inputs(
    state: GameState, registry: StaticDataRegistry, _pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    tied = [str(p) for p in ctx.get("tied") or [] if str(p) in state.players]
    options = [_option(p, _player_label(state, registry, p)) for p in tied]
    if not options:
        return []
    return [_choice("player", str(ctx.get("label") or "Speaker: who is the leader?"), options)]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": MOST_CHOOSE},
    condition=lambda _s, p, c: p == c.get("speaker"),
    decide=True,
    decider=lambda _s, _o, c: str(c.get("speaker") or ""),
    inputs=_most_with_inputs,
    label="Speaker breaks the tie for the most planets",
)
def most_with_choose(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The speaker picks one of the tied players: that player receives the note.

    C_agendas "Conventions of War" and "Regulated Conscription": the other player with the most
    planets of the trait, ties settled by the speaker.
    """
    receiver = _params(ctx).get("player")
    if not isinstance(receiver, str) or receiver not in state.players:
        return
    card = str(ctx.get("card") or "")
    giver = str(ctx.get("giver") or "")
    if not card or giver not in state.players:
        return
    if not promissory_notes.giveable(state, giver, receiver):
        return
    agenda_tally.queue_notes(state, card, giver, [receiver])
    # Visible effect: the feed shows whose tie the speaker settled (RULES.md 54.8).
    ability_notes.note(
        state,
        pid,
        covers(card),
        "the speaker settles the tie for the player with the most planets",
        victim=receiver,
    )


def _give_most_planet_note(
    state: GameState, card: str, giver: str, trait: str, label: str
) -> None:
    """Give the "most planets" note; a tie goes to the speaker's decision, not to speaker order."""
    tied = _most_with(state, _registry(), giver, trait)
    if not tied:
        return
    if len(tied) == 1:
        agenda_tally.queue_notes(state, card, giver, tied)
        return
    # Only tied players who can actually receive a note are legal picks for the speaker.
    options = [pid for pid in tied if promissory_notes.giveable(state, giver, pid)]
    if not options:
        return
    if len(options) == 1:
        agenda_tally.queue_notes(state, card, giver, options)
        return
    speaker = agenda_phase.agenda_speaker(state)
    if speaker is None:
        return
    fire_followup(
        state,
        MOST_CHOOSE,
        speaker,
        {"speaker": speaker, "card": card, "giver": giver, "tied": options, "label": label},
    )


def _hand_size(state: GameState, player_id: str) -> int:
    return len(state.players[player_id].private.action_cards)


def _note_hand(state: GameState, player_id: str) -> int:
    return len(state.players[player_id].private.promissory_notes)


def _discard_hand(state: GameState, player_id: str) -> None:
    count = _hand_size(state, player_id)
    if count:
        card_draw.discard_action_cards(state, player_id, count)


def _mecatol_planet(state: GameState) -> str | None:
    """The Mecatol Rex planet card (registry data; falls back to the owner of the tile)."""
    registry = rules_hooks.bound_registry()
    for position in sorted(state.systems):
        if not custodians.is_mecatol_position(state, position):
            continue
        planets = (
            custodians.mecatol_planets(state, registry, position)
            if registry is not None
            else list(state.systems[position].planet_owners)
        )
        if not planets:
            planets = list(state.systems[position].planet_owners)
        owners = state.systems[position].planet_owners
        for planet in planets:
            if planet in owners:
                return planet
        if planets:
            return planets[0]
    return None


def _is_law(registry: StaticDataRegistry, card: str) -> bool:
    definition = agenda_phase.agenda_def(registry, card)
    return definition is not None and str(definition.type or "").strip().lower() == "law"


def _reveal_law_from_bottom(
    state: GameState,
    registry: StaticDataRegistry,
    card: str,
    actor: str,
    *,
    mode: str = "bottom",
) -> tuple[str | None, list[str]]:
    """Draw from the bottom until a law; return ``(law, other cards)`` (MUTATES ``state``).

    ``mode="bottom"`` (Judicial Abolishment reading: the text is silent) sends the other revealed
    agendas back under the deck; ``mode="deck"`` shuffles them into the deck (New Constitution:
    "shuffle the other revealed agendas back into the agenda deck"). When the deck holds no law at
    all the search gives up and leaves a public note, because the card then does nothing.
    """
    others: list[str] = []
    law: str | None = None
    for _ in range(64):  # guard: a deck of agendas, never more
        drawn = card_draw.draw_agenda(state, registry, bottom=True)
        if drawn is None:
            break
        if _is_law(registry, drawn):
            law = drawn
            break
        others.append(drawn)
    if mode == "deck":
        card_draw.shuffle_agendas_into_deck(state, others)
    else:
        card_draw.return_agendas_to_bottom(state, others)
    if law is None:
        ability_notes.note(
            state,
            actor,
            covers(card),
            "no law left in the agenda deck to reveal",
        )
    return law, others


def _put_law_in_play(state: GameState, law: str, outcome: str) -> None:
    """Place a revealed law in play with ``outcome`` (the "considered to have the most votes")."""
    state.decks.agenda_laws[law] = outcome
    card_draw.take_agenda_from_discard(state, law)


# The "most votes" reads of the twelve cards (R67 67.7). Only these cards ask the speaker to
# break a tie; an official game and every other card stay silent.
def _only_for(_state: GameState, outcome: str) -> bool:
    return outcome == "for"


def _only_against(_state: GameState, outcome: str) -> bool:
    return outcome == "against"


agenda_tally.declare_top_voter(
    "arms_reduction",
    [
        TopVoterQuery("for", applies=_only_for),
        TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "cladenstine", [TopVoterQuery("for", applies=_only_for)], variant=PAX
)
agenda_tally.declare_top_voter("classified", [TopVoterQuery(RESOLVED)], variant=PAX)
agenda_tally.declare_top_voter(
    "abolishment", [TopVoterQuery("against", applies=_only_against)], variant=PAX
)
agenda_tally.declare_top_voter(
    "mutiny",
    [
        TopVoterQuery("for", applies=_only_for),
        TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "constitution", [TopVoterQuery("for", applies=_only_for)], variant=PAX
)
agenda_tally.declare_top_voter("miscount", [TopVoterQuery(RESOLVED)], variant=PAX)
agenda_tally.declare_top_voter(
    "conscription",
    [
        TopVoterQuery("for", applies=_only_for),
        TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter("schematics", [TopVoterQuery(RESOLVED)], variant=PAX)
agenda_tally.declare_top_voter(
    "conventions",
    [
        TopVoterQuery("for", applies=_only_for),
        TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)


# =========================================================================================
# Arms Reduction - all dreadnoughts + half cruisers (round up), TG each; top voter: token
# =========================================================================================


def _arms_ships(
    state: GameState, player_id: str, base_type: str
) -> list[tuple[str, str, str]]:
    return unit_instances(
        state, player_id, base_types=(base_type,), zone_filter=lambda z: z == "space"
    )


def _arms_cruisers_to_destroy(state: GameState, player_id: str) -> int:
    return math.ceil(len(_arms_ships(state, player_id, "cruiser")) / 2)


def _arms_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    cruisers = _arms_ships(state, player_id, "cruiser")
    return destroy_choice_input(
        state,
        registry,
        cruisers,
        _arms_cruisers_to_destroy(state, player_id),
        player_id,
        key="cruisers",
        label="Cruisers to destroy (half, rounding up)",
    )


@on_outcome(
    "arms_reduction", outcome="for", decide=True, inputs=_arms_inputs,
    variant=PAX, label="Arms Reduction",
)
def arms_reduction_for(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Each player destroys all dreadnoughts and half their cruisers; 2 / 1 TG each."""
    dreadnoughts = _arms_ships(state, pid, "dreadnought")
    cruisers = _arms_ships(state, pid, "cruiser")
    kill = _arms_cruisers_to_destroy(state, pid)
    picks = chosen_units(_params(ctx), cruisers, kill, key="cruisers")
    destroyed = destroy_units(state, pid, [*dreadnoughts, *picks])
    tgs = _ARMS_DREADNOUGHT_TG * len(dreadnoughts) + _ARMS_CRUISER_TG * min(kill, len(cruisers))
    if tgs and destroyed:
        economy.gain_trade_goods(state, pid, tgs, cause="agenda")


@on_outcome("arms_reduction", outcome="for", once=True, variant=PAX, label="Arms Reduction")
def arms_reduction_token(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter adds 1 command token to their strategy pool from reinforcements."""
    top = agenda_tally.top_voter(state, "for")
    if top is None or command_tokens.reinforcements(state, top) < 1:
        return
    try:
        command_tokens.gain_from_reinforcements(state, top, {"strategic": 1})
    except ValueError:  # pragma: no cover - a strategy pool has no cap
        return


def _only_units_systems(state: GameState, player_id: str) -> list[str]:
    """Systems that hold only ``player_id``'s units (and at least one of their ships)."""
    found: list[str] = []
    for position, system in sorted(state.systems.items()):
        owners = {
            owner for owner, units in system.space_units.items() if sum(units.values())
        }
        for by_player in system.planet_units.values():
            owners.update(owner for owner, units in by_player.items() if sum(units.values()))
        if owners == {player_id} and system.space_units.get(player_id):
            found.append(position)
    return found


def _arms_research_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    return _research_offer(
        state, registry, player_id,
        _unit_upgrades(state, registry, player_id),
        "Unit upgrade technology to research",
    )


def _arms_place_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    del registry
    systems = _only_units_systems(state, player_id)
    if not systems:
        return []
    units = []
    for base, count in _ARMS_PLACE.items():
        left = reinforcements_left(state, player_id, base)
        if left is None or left >= count:
            units.append(_option(base, f"{count} {base}{'s' if count > 1 else ''}"))
    if not units:
        return []
    options = [_option(p, f"System {p}") for p in systems]
    return [
        _choice("position", "System that contains only your units", options),
        _choice("units", "Units to place", units),
    ]


def _arms_can_research(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """A real choice: the voter has a unit upgrade in their deck to research (no dead "may")."""
    registry = rules_hooks.bound_registry()
    return (
        player_id == ctx.get("player")
        and registry is not None
        and bool(_unit_upgrades(state, registry, player_id))
    )


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": ARMS_RESEARCH},
    condition=_arms_can_research,
    decide=True,
    inputs=_arms_research_inputs,
    label="Arms Reduction: research a unit upgrade (or none)",
)
def arms_research(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Research a unit upgrade, then the placement follows; "none" skips only the research."""
    params = _params(ctx)
    if technology.research_replaced(state, pid):
        count = research_offer.researches_from_params(params, legacy_key="techs")
        if count > 1:
            raise ValueError("Choose at most 1 research.")
        if count:
            official.research_chosen(  # noqa: SLF001 (same research path as the official card)
                state, pid, [], [], replaced_count=count
            )
    else:
        techs = [str(t) for t in params.get("techs") or []]
        if techs:
            official.research_chosen(  # noqa: SLF001 (same research path as the official card)
                state, pid, techs, [str(x) for x in params.get("skips") or []]
            )
    fire_followup(state, ARMS_PLACE, pid, {"player": pid})


def _arms_can_place(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """A real choice: a system with only their units and ships left in their reinforcements."""
    if player_id != ctx.get("player"):
        return False
    if not _only_units_systems(state, player_id):
        return False
    return any(
        (left := reinforcements_left(state, player_id, base)) is None or left >= count
        for base, count in _ARMS_PLACE.items()
    )


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": ARMS_PLACE},
    condition=_arms_can_place,
    optional=True,
    inputs=_arms_place_inputs,
    label="Arms Reduction: place the ships",
)
def arms_place(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    params = _params(ctx)
    position = str(params.get("position") or "")
    base_type = str(params.get("units") or "")
    system = state.systems.get(position)
    if system is None or base_type not in _ARMS_PLACE:
        raise ValueError("Choose a system and the units to place ('position', 'units').")
    place_from_reinforcements(
        state, system, "space", pid, base_type, _ARMS_PLACE[base_type]
    )


@on_outcome(
    "arms_reduction", outcome="against", once=True, variant=PAX, label="Arms Reduction"
)
def arms_reduction_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "Against" voter researches an optional unit upgrade, then places ships."""
    top = agenda_tally.top_voter(state, "against")
    if top is None:
        return
    # The placement is its own step: it follows the (optional) research, and happens even when
    # no research offer exists at all (no unit upgrade left in the voter's deck).
    if not fire_followup(state, ARMS_RESEARCH, top, {"player": top}):
        fire_followup(state, ARMS_PLACE, top, {"player": top})


# =========================================================================================
# Clandestine Operations - top voter: 2 tokens + speaker; then everyone takes 1 from left
# =========================================================================================


def _token_distributions(count: int) -> list[dict[str, int]]:
    """Every way to split ``count`` command tokens across the three pools."""
    found: list[dict[str, int]] = []
    for tactical in range(count, -1, -1):
        for fleet in range(count - tactical, -1, -1):
            strategic = count - tactical - fleet
            found.append({"tactical": tactical, "fleet": fleet, "strategic": strategic})
    return found


def _cland_token_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    del registry
    take = min(_CLAND_TOKENS, command_tokens.reinforcements(state, player_id))
    if take <= 0:
        return []
    options = []
    for pools in _token_distributions(take):
        label = ", ".join(f"{n} {pool}" for pool, n in pools.items() if n)
        options.append(_option("|".join(f"{k}:{v}" for k, v in pools.items()), label))
    return [_choice("tokens", "Command tokens to gain", options)]


def _parse_pools(value: str) -> dict[str, int]:
    pools: dict[str, int] = {}
    for part in value.split("|"):
        pool, _, amount = part.partition(":")
        if pool and amount.isdigit():
            pools[pool] = int(amount)
    return pools


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": CLAND_TOKENS},
    condition=lambda s, p, c: p == c.get("player")
    and command_tokens.reinforcements(s, p) > 0,
    decide=True,
    inputs=_cland_token_inputs,
    label="Clandestine Operations: gain 2 command tokens",
)
def clandestine_tokens(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    pools = _parse_pools(str(_params(ctx).get("tokens") or ""))
    if not pools:
        raise ValueError("Choose how to split the 2 command tokens ('tokens').")
    command_tokens.gain_from_reinforcements(state, pid, pools)


def _cland_remove_inputs(
    state: GameState, registry: StaticDataRegistry, _player_id: str, ctx: Mapping[str, Any]
) -> list[Input]:
    left = str(ctx.get("left") or "")
    if left not in state.players:
        return []
    options = []
    for pool in command_tokens.POOLS:
        count = command_tokens.pool_count(state, left, pool)
        if count > 0:
            who = _player_label(state, registry, left)
            options.append(_option(pool, f"{count} in the {pool} pool of {who}"))
    if not options:
        return []
    return [
        _choice(
            "pool",
            f"Token to remove from {_player_label(state, registry, left)}'s sheet",
            options,
        )
    ]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": CLAND_REMOVE},
    condition=lambda _s, p, c: p == c.get("player"),
    decide=True,
    inputs=_cland_remove_inputs,
    label="Clandestine Operations: remove a token from the player on your left",
)
def clandestine_remove(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    effect = _effect(state, effect_key("cladenstine", "pax"))
    if effect is None:
        return
    left = str(effect.data.get("left") or "")
    pool = str(_params(ctx).get("pool") or "")
    if left in state.players and pool in command_tokens.POOLS:
        if command_tokens.pool_count(state, left, pool) > 0:
            command_tokens.spend_to_reinforcements(state, left, pool, 1)
    queue = [str(p) for p in effect.data.get("queue") or []]
    rest = queue[1:]
    if not rest:
        active_effects.remove_effect(state, effect.id)
        return
    effect.data["queue"] = rest
    next_left = _left_of(state, rest[0])
    if next_left is None:
        active_effects.remove_effect(state, effect.id)
        return
    effect.data["left"] = next_left
    pending = fire_followup(
        state, CLAND_REMOVE, rest[0], {"player": rest[0], "left": next_left}
    )
    if not pending:  # pragma: no cover - the offer always exists for a token
        active_effects.remove_effect(state, effect.id)


@on_outcome(
    "cladenstine", outcome="for", once=True, variant=PAX, label="Clandestine Operations"
)
def clandestine_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Top "For": 2 tokens and the speaker token; then each player's left neighbour pays 1."""
    top = agenda_tally.top_voter(state, "for")
    if top is None:
        return
    strategy_phase.set_speaker(state, top)
    fire_followup(state, CLAND_TOKENS, top, {"player": top})
    queue = [
        pid for pid in strategy_phase.speaker_order(state) if _left_of(state, pid) is not None
    ]
    if not queue:
        return
    first_left = _left_of(state, queue[0])
    effect = active_effects.add_effect(
        state,
        effect_key("cladenstine", "pax"),
        Duration.PHASE,
        data={"queue": queue, "left": first_left},
    )
    fire_followup(
        state, CLAND_REMOVE, queue[0], {"player": queue[0], "left": first_left, "effect": effect.id}
    )


@on_outcome(
    "cladenstine", outcome="against", once=True, variant=PAX, label="Clandestine Operations"
)
def clandestine_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Each player removes 1 token from their fleet pool; the Politics card is exhausted."""
    for player in strategy_phase.speaker_order(state):
        if command_tokens.fleet_pool_count(state, player) > 0:
            command_tokens.remove_fleet_tokens(state, player, 1, "Clandestine Operations")
    _exhaust_politics(state)


# =========================================================================================
# Classified Document Leak - the elected secret becomes public; its top voter scores
# =========================================================================================


@on_outcome("classified", once=True, variant=PAX, label="Classified Document Leak")
def classified_leak(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """Make the objective public, then its top voter scores it or draws 2 action cards."""
    objective = elected(ctx)
    objectives.make_secret_public(state, objective)
    top = agenda_tally.top_voter(state, objective)
    if top is None:
        return
    registry = _registry()
    grid = state_grid.grid_from_state(state, registry)
    try:
        scored = objectives.score_public(
            state, registry, grid, top, objective, ignore_phase=True
        )
    except ValueError:  # requirements not met / the original owner already scored it
        card_draw.draw_action_cards(state, top, _LEAK_CARDS)
    else:
        state.adopt(scored)


@on_event(
    GameEvent.LAW_DISCARDED,
    Moment.WHEN,
    agenda_source("classified"),
    where={"law": "classified"},
    condition=lambda s, p, c: p == s.speaker_id,
    covers=covers("classified"),
    variant=PAX,
    label="Classified Document Leak",
)
def classified_discarded(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """The objective stays in play but can no longer be scored (C_agendas classified 5)."""
    objective = str(ctx.get("outcome") or "")
    if objective in state.objectives.revealed:
        objectives.retire(state, objective)


# =========================================================================================
# Ixthian Artifact - speaker rolls (threshold from the card text); Against: attach to Mecatol
# =========================================================================================


@on_outcome("artifact", outcome="for", once=True, variant=PAX, label="Ixthian Artifact")
def artifact_for(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """The Absol "For" effect is the official one with its threshold read from the card text."""
    official.artifact_outcome(  # noqa: SLF001 (the ONE implemented roll / research / disaster)
        state, pid, official.artifact_hit_threshold(_registry())  # noqa: SLF001
    )


# The research / losses follow-ups are the official steps - their hooks are off in PAX because
# the card is replaced, so register the same functions for the Absol version.
on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER, effect_source("artifact", "research"),
    where={"agenda": "artifact"}, covers=covers("artifact"), optional=True,
    inputs=official._artifact_research_inputs,  # noqa: SLF001 (shared official step)
    variant=PAX, label="Ixthian Artifact: research 2 technologies",
)(official._artifact_research)  # noqa: SLF001
on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER, effect_source("artifact", "losses"),
    where={"agenda": "artifact"}, covers=covers("artifact"), decide=True,
    inputs=official._artifact_losses_inputs,  # noqa: SLF001 (shared official step)
    variant=PAX, label="Ixthian Artifact: destroy units next to Mecatol Rex",
)(official._artifact_losses)  # noqa: SLF001


def _artifact_attached(state: GameState) -> bool:
    mecatol = _mecatol_planet(state)
    return (
        mecatol is not None
        and "artifact" in state.planet_attachments.get(mecatol, [])
        and _effect(state, ARTIFACT_ATTACH) is not None
    )


@on_outcome("artifact", outcome="against", once=True, variant=PAX, label="Ixthian Artifact")
def artifact_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Attach the card to Mecatol Rex; its controller gains 1 VP (and loses it with control)."""
    mecatol = _mecatol_planet(state)
    if mecatol is None:
        return
    cards = list(state.planet_attachments.get(mecatol, []))
    if "artifact" not in cards:
        exploration.attach_to_planet(state, mecatol, "artifact")
    if _effect(state, ARTIFACT_ATTACH) is None:
        active_effects.add_effect(state, ARTIFACT_ATTACH, Duration.GAME)
    owner = objectives.planet_owners(state).get(mecatol)
    if owner in state.players:
        objectives.award_points(state, owner, 1, source="agendas:artifact")


def _mecatol_control(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    return (
        _artifact_attached(state)
        and ctx.get("planet") == _mecatol_planet(state)
        and ctx.get("player") == player_id
    )


@on_event(
    GameEvent.PLANET_CONTROL_GAINED,
    Moment.AFTER,
    effect_source("artifact", "pax_attach"),
    condition=_mecatol_control,
    covers=covers("artifact"),
    variant=PAX,
    label="Ixthian Artifact: gain 1 victory point",
)
def artifact_control_gained(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    objectives.award_points(state, pid, 1, source="agendas:artifact")


@on_event(
    GameEvent.PLANET_CONTROL_LOST,
    Moment.WHEN,
    effect_source("artifact", "pax_attach"),
    condition=_mecatol_control,
    covers=covers("artifact"),
    variant=PAX,
    label="Ixthian Artifact: lose 1 victory point",
)
def artifact_control_lost(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    lose_points(state, pid, 1, source="agendas:artifact")


# =========================================================================================
# Judicial Abolishment - For: speaker spends 6 influence to discard a law; Against: reveal
# =========================================================================================


def _abolish_ready(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> bool:
    return (
        _law_for(state, "abolishment")
        and pid == state.speaker_id
        and bool(state.decks.agenda_laws)
        and payment.can_pay(state, _registry(), pid, "influence", _ABOLISH_COST)
    )


def _abolish_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    laws = sorted(state.decks.agenda_laws)
    if not laws:
        return []
    options = [
        _option(law, _agenda_name(registry, law), ref=("agenda", law)) for law in laws
    ]
    choice = _choice("law", "Law to discard", options)
    return [choice, *payment.payment_inputs(state, registry, pid, "influence", _ABOLISH_COST)]


def _agenda_name(registry: StaticDataRegistry, card: str) -> str:
    definition = agenda_phase.agenda_def(registry, card)
    return str(definition.name) if definition is not None and definition.name else card


@on_event(
    GameEvent.PHASE,
    Moment.START,
    agenda_source("abolishment"),
    where={"phase": "agenda"},
    condition=_abolish_ready,
    optional=True,
    inputs=_abolish_inputs,
    covers=covers("abolishment"),
    variant=PAX,
    label="Judicial Abolishment: spend 6 influence to discard a law",
)
def abolishment_repeal(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    registry = _registry()
    law = str(_params(ctx).get("law") or "")
    if law not in state.decks.agenda_laws:
        raise ValueError("Choose a law in play to discard ('law').")
    payment.pay_cost(state, registry, pid, _params(ctx), "influence", _ABOLISH_COST)
    agenda_phase.remove_law(state, law)


def _abolish_outcome_inputs(
    state: GameState, registry: StaticDataRegistry, _pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    law = str(ctx.get("law") or "")
    definition = agenda_phase.agenda_def(registry, law)
    kind = agenda_phase.classify_target(definition.target if definition else None)
    outcomes = agenda_phase.candidate_outcomes(state, registry, kind)
    if not outcomes:
        return []
    options = [_option(o, f"Outcome: {o}") for o in outcomes]
    return [_choice("outcome", f"Outcome elected for {_agenda_name(registry, law)}", options)]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": ABOLISH_OUTCOME},
    condition=lambda _s, p, c: p == c.get("player"),
    decide=True,
    inputs=_abolish_outcome_inputs,
    label="Judicial Abolishment: choose the new law's outcome",
)
def abolishment_outcome(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "Against" voter picks the revealed law's outcome; the law enters play with it."""
    law = str(ctx.get("law") or "")
    outcome = str(_params(ctx).get("outcome") or "")
    effect = _effect(state, effect_key("abolishment", "pax"))
    if effect is not None:
        active_effects.remove_effect(state, effect.id)
    if not outcome or not law:
        return
    _put_law_in_play(state, law, outcome)
    # "considered to have cast the most votes for that law": the law resolves against its own
    # one-vote tally (never the Abolishment tally), that player acting as its winner.
    agenda_phase.resolve_revealed_law(state, law, outcome, pid)


@on_outcome(
    "abolishment", outcome="against", once=True, variant=PAX, label="Judicial Abolishment"
)
def abolishment_against(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """Reveal from the bottom until a law; the top "Against" voter picks its outcome."""
    del ctx
    registry = _registry()
    top = agenda_tally.top_voter(state, "against")
    law, _others = _reveal_law_from_bottom(
        state, registry, "abolishment", top or state.speaker_id or ""
    )
    if law is None:
        return
    definition = agenda_phase.agenda_def(registry, law)
    kind = agenda_phase.classify_target(definition.target if definition else None)
    if top is None or not agenda_phase.candidate_outcomes(state, registry, kind):
        _put_law_in_play(state, law, "for")  # nobody to choose / no outcome model
        return
    active_effects.add_effect(
        state, effect_key("abolishment", "pax"), Duration.PHASE, data={"law": law}
    )
    fire_followup(state, ABOLISH_OUTCOME, top, {"player": top, "law": law})


# =========================================================================================
# Mutiny - For: exhaust Politics, top voter takes the speaker, "For" voters gain 1 VP
# =========================================================================================


@on_outcome("mutiny", once=True, variant=PAX, label="Mutiny")
def mutiny(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """For: speaker + VP to the "For" voters. Against: VP loss and notes to the speaker."""
    outcome = str(ctx.get("outcome") or "")
    voters_for = agenda_phase.voters_for(state, "for")
    if outcome == "for":
        _exhaust_politics(state)
        top = agenda_tally.top_voter(state, "for")
        if top is not None:
            strategy_phase.set_speaker(state, top)
        for player in strategy_phase.speaker_order(state):
            if player in voters_for:
                objectives.award_points(state, player, 1, source="agendas:mutiny")
        if voters_for and len(voters_for) == len(
            agenda_phase.counted_voters(state, _registry())
        ):
            speaker = agenda_phase.agenda_speaker(state)
            if speaker in state.players:
                objectives.award_points(state, speaker, 1, source="agendas:mutiny")
        return
    speaker = agenda_phase.agenda_speaker(state)
    for player in strategy_phase.speaker_order(state):
        if player not in voters_for:
            continue
        lose_points(state, player, 1, source="agendas:mutiny")
        if speaker in state.players and speaker != player:
            agenda_tally.queue_notes(state, "mutiny", player, [speaker])
    if voters_for:
        return
    # Nobody voted "For": the speaker and the other top "Against" voter gain 1 VP.
    if speaker in state.players:
        objectives.award_points(state, speaker, 1, source="agendas:mutiny")
    top = agenda_tally.top_voter(state, "against", exclude=(speaker,) if speaker else ())
    if top is not None:
        objectives.award_points(state, top, 1, source="agendas:mutiny")


# =========================================================================================
# New Constitution - discard laws, top "For" takes the speaker, revote a law from the bottom
# =========================================================================================


@on_outcome(
    "constitution", outcome="for", once=True, variant=PAX, label="New Constitution"
)
def constitution_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Discard every law, the top "For" takes the speaker, then vote on a fresh law."""
    for card in list(state.decks.agenda_laws):
        agenda_phase.remove_law(state, card)
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        strategy_phase.set_speaker(state, top)
    speaker = agenda_phase.agenda_speaker(state) or ""
    law, _others = _reveal_law_from_bottom(
        state, _registry(), "constitution", top or speaker, mode="deck"
    )
    if law is None:
        return
    # Not in play yet: the vote decides whether it enters play (R_agenda_card).
    agenda_phase.schedule_revote(state, law, new_law=True)


def _constitution_note_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[Input]:
    receivers = [str(p) for p in ctx.get("receivers") or [] if str(p) in state.players]
    options: list[dict[str, Any]] = []
    for receiver in receivers:
        for note in _giveable_notes(state, registry, player_id, receiver):
            options.append(
                _option(
                    f"{receiver}|{note}",
                    f"{note} to {_player_label(state, registry, receiver)}",
                )
            )
    if not options:
        return []
    return [_choice("gift", "Promissory note and the player who voted For", options)]


def _giveable_notes(
    state: GameState, registry: StaticDataRegistry, giver: str, receiver: str
) -> list[str]:

    return list(promissory_notes.giveable(state, giver, receiver))


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": CONSTITUTION_NOTE},
    condition=lambda _s, p, c: p == c.get("giver"),
    decide=True,
    inputs=_constitution_note_inputs,
    label="New Constitution: give a note to a player who voted For",
)
def constitution_note(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:

    gift = str(_params(ctx).get("gift") or "")
    receiver, _, note = gift.partition("|")
    if receiver not in state.players or not note:
        raise ValueError("Choose a note and a receiver ('gift').")
    promissory_notes.transfer(state, pid, receiver, note)


@on_outcome(
    "constitution", outcome="against", once=True, variant=PAX, label="New Constitution"
)
def constitution_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Every "Against" / abstaining player gives a note to a player who voted "For"."""
    voters_for = [p for p in agenda_phase.voters_for(state, "for") if p in state.players]
    if not voters_for:
        return
    abstained = [
        p for p in (state.agenda.abstained if state.agenda else []) if p in state.players
    ]
    against = agenda_phase.voters_for(state, "against")
    givers = [
        p for p in strategy_phase.speaker_order(state) if p in against or p in abstained
    ]
    for giver in givers:
        if _note_hand(state, giver) == 0:
            continue  # "if possible"
        fire_followup(
            state, CONSTITUTION_NOTE, giver, {"giver": giver, "receivers": voters_for}
        )


# =========================================================================================
# Miscount Disclosed - revote the elected law; its top voter casts 1 extra vote per player
# =========================================================================================


@on_outcome("miscount", once=True, variant=PAX, label="Miscount Disclosed")
def miscount(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """Revote the elected law; its top voter gains 1 vote per player for that revote."""
    law = elected(ctx)
    if law not in state.decks.agenda_laws:
        return
    top = agenda_tally.top_voter(state, law)
    if top is not None:
        active_effects.add_effect(
            state, MISCOUNT_EXTRA, Duration.PHASE, owner=top, data={"law": law}
        )
    agenda_phase.schedule_revote(state, law)


@register(
    rules_hooks.POINT_AGENDA_VOTE_MODIFIER,
    effect_source("miscount", "pax"),
    HookKind.MODIFY,
    covers=covers("miscount"),
    variant=PAX,
)
def miscount_extra_votes(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Absol: the top voter of the elected law casts 1 additional vote per player."""
    effect = _effect(state, MISCOUNT_EXTRA, player_id)
    if effect is None:
        return 0
    if ctx.get("agenda_id") != effect.data.get("law"):
        return 0
    return len(state.players)


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.AFTER,
    effect_source("miscount", "pax"),
    covers=covers("miscount"),
    variant=PAX,
    label="Miscount Disclosed: extra votes spent",
)
def miscount_revote_done(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The elected law resolved: its top voter's extra votes are used up."""
    effect = _effect(state, MISCOUNT_EXTRA, pid)
    if effect is not None and ctx.get("agenda") == effect.data.get("law"):
        active_effects.remove_effect(state, effect.id)


# =========================================================================================
# Regulated Conscription - For: TG for industrial planets + 1 unit per cost
# =========================================================================================


@on_outcome("conscription", outcome="for", once=True, variant=PAX, label="Regulated Conscription")
def conscription_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter gains 1 TG per industrial planet; 1 fighter / infantry per cost."""
    top = agenda_tally.top_voter(state, "for")
    if top is None:
        return
    planets = with_trait(state, _registry(), top, "industrial")
    if planets:
        economy.gain_trade_goods(
            state, top, _CONSCRIPTION_TG * len(planets), cause="agenda"
        )


@register(
    rules_hooks.POINT_PRODUCTION_UNITS_PER_COST,
    agenda_source("conscription"),
    HookKind.MODIFY,
    covers=covers("conscription"),
    variant=PAX,
)
def conscription_production(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> int:
    """While the law is For: 1 fighter or infantry for its cost instead of 2."""
    return -1 if _law_for(state, "conscription") else 0


@on_outcome(
    "conscription", outcome="against", once=True, variant=PAX, label="Regulated Conscription"
)
def conscription_against(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """Top "Against" gives a note to the other industrial leader; the voters exhaust later."""
    top = agenda_tally.top_voter(state, "against")
    if top is not None:
        _give_most_planet_note(
            state, "conscription", top, "industrial",
            "Speaker: who has the most industrial planets?",
        )
    abstained = state.agenda.abstained if state.agenda is not None else []
    against = agenda_phase.voters_for(state, "against")
    for player in strategy_phase.speaker_order(state):
        if player in against or player in abstained:
            schedule(state, "conscription", "pax", player)


@on_event(
    GameEvent.PHASE,
    Moment.START,
    effect_source("conscription", "pax"),
    where={"phase": "strategy"},
    covers=covers("conscription"),
    variant=PAX,
    label="Regulated Conscription: exhaust industrial planets",
)
def conscription_exhaust(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """Start of the next strategy phase: the "Against" / abstaining players exhaust industrial."""
    if _effect(state, CONSCRIPTION_EXHAUST, pid) is None:
        return
    planets = with_trait(state, _registry(), pid, "industrial")
    exhausted = state.players[pid].exhausted_planets
    exhaust.exhaust_planets(state, pid, [p for p in planets if p not in exhausted])
    finish(state, "conscription", "pax", pid)


# =========================================================================================
# Prophecy of Ixth - the elected player owns the law and its fighter bonuses
# =========================================================================================


@on_outcome("prophecy", condition=is_elected, variant=PAX, label="Prophecy of Ixth")
def prophecy(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """The elected player gains the card (the law's value is its owner)."""
    state.decks.agenda_laws["prophecy"] = pid


@register(
    rules_hooks.POINT_COMBAT_ROLL_MODIFIER,
    agenda_source("prophecy"),
    HookKind.MODIFY,
    covers=covers("prophecy"),
    variant=PAX,
)
def prophecy_fighters(state: GameState, pid: str, ctx: Mapping[str, Any]) -> int:
    """The owner applies +1 to their fighters' combat rolls."""
    return 1 if _law(state, "prophecy") == pid and ctx.get("base_type") == "fighter" else 0


@register(
    rules_hooks.POINT_TECHNOLOGY_FREE_IGNORES,
    agenda_source("prophecy"),
    HookKind.MODIFY,
    covers=covers("prophecy"),
    variant=PAX,
)
def prophecy_prerequisites(
    state: GameState, pid: str, ctx: Mapping[str, Any]
) -> int:
    """The owner ignores the prerequisites of fighter unit upgrade technologies."""
    if _law(state, "prophecy") != pid:
        return 0
    registry = rules_hooks.bound_registry()
    tech_id = str(ctx.get("technology") or "")
    tech = registry.technologies.get(tech_id) if registry is not None else None
    if tech is None or technology.UNIT_UPGRADE not in tech.types:
        return 0
    if _unit_upgrade_base_type(registry, tech_id) != "fighter":
        return 0
    return sum(technology.prerequisites(tech).values())


@register(
    rules_hooks.POINT_COMBAT_HITS_TO_NON_FIGHTERS,
    agenda_source("prophecy"),
    HookKind.FORBID,
    covers=covers("prophecy"),
    variant=PAX,
)
def prophecy_hits(state: GameState, pid: str, ctx: Mapping[str, Any]) -> set[str]:
    """Hits produced by the owner's fighters must be assigned to non-fighter ships, if able."""
    if _law(state, "prophecy") != pid:
        return set()
    system = state.systems.get(str(ctx.get("position") or ""))
    if system is None or system.space_units.get(pid, {}).get("fighter", 0) <= 0:
        return set()
    return {"fighter"}


def _produced_fighters(ctx: Mapping[str, Any]) -> int:
    units = ctx.get("units")
    return int(units.get("fighter", 0)) if isinstance(units, Mapping) else 0


@on_event(
    GameEvent.PRODUCTION_USED,
    Moment.AFTER,
    agenda_source("prophecy"),
    condition=lambda s, p, c: _law(s, "prophecy") == p,
    covers=covers("prophecy"),
    variant=PAX,
    label="Prophecy of Ixth: return the card",
)
def prophecy_return(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The owner returns the card to the common play area unless they produced 2+ fighters."""
    if _produced_fighters(ctx) >= _PROPHECY_RETURN:
        return
    if _law(state, "prophecy") == pid:
        state.decks.agenda_laws["prophecy"] = "for"  # common play area


def _prophecy_can_take(state: GameState, pid: str, ctx: Mapping[str, Any]) -> bool:
    return (
        _law(state, "prophecy") not in state.players
        and _produced_fighters(ctx) >= _PROPHECY_TAKE
        and pid in state.players
    )


@on_event(
    GameEvent.PRODUCTION_USED,
    Moment.AFTER,
    agenda_source("prophecy"),
    condition=_prophecy_can_take,
    covers=covers("prophecy"),
    optional=True,
    variant=PAX,
    label="Prophecy of Ixth: take the card",
)
def prophecy_take(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """A player who produced 4+ fighters takes the card from the common play area."""
    if _law(state, "prophecy") not in state.players:
        state.decks.agenda_laws["prophecy"] = pid


# =========================================================================================
# Publicize Weapon Schematics - the elected unit upgrade loses SUSTAIN DAMAGE; its type
# becomes prerequisite-free for everyone; the top voter gains such an upgrade
# =========================================================================================


@on_outcome("schematics", once=True, variant=PAX, label="Publicize Weapon Schematics")
def schematics(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """Resolve the elected unit upgrade, then its top voter may gain one of that type."""
    registry = _registry()
    tech_id = elected(ctx)
    tech = registry.technologies.get(tech_id)
    if tech is None or tech.faction or technology.UNIT_UPGRADE not in tech.types:
        return  # the card elects a non-faction unit upgrade technology
    top = agenda_tally.top_voter(state, tech_id)
    if top is None:
        return
    base = _unit_upgrade_base_type(registry, tech_id)
    if base is None:
        return
    candidates = [
        tech for tech in _unit_upgrades(state, registry, top)
        if _unit_upgrade_base_type(registry, tech.id) == base
    ]
    if not candidates:
        return
    options = [_option(tech.id, str(tech.name or tech.id)) for tech in candidates]
    fire_followup(
        state,
        SCHEMATICS_GAIN,
        top,
        {
            "player": top,
            "technology": tech_id,
            "options": [opt["value"] for opt in options],
        },
    )


def _schematics_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    allowed = {str(t) for t in ctx.get("options") or []}
    options = [
        _option(tech.id, str(tech.name or tech.id))
        for tech in _unit_upgrades(state, registry, pid)
        if tech.id in allowed
    ]
    if not options:
        return []
    return [_choice("technology", "Unit upgrade technology to gain", options)]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": SCHEMATICS_GAIN},
    condition=lambda _s, p, c: p == c.get("player") and bool(c.get("options")),
    optional=True,
    inputs=_schematics_inputs,
    label="Publicize Weapon Schematics: gain a unit upgrade",
)
def schematics_gain(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    tech_id = str(_params(ctx).get("technology") or "")
    allowed = {str(t) for t in ctx.get("options") or []}
    if tech_id not in allowed:
        raise ValueError("Choose one of the offered unit upgrade technologies.")
    technology.grant_technology(state, pid, tech_id)


@register(
    rules_hooks.POINT_UNIT_SUSTAIN_LOST,
    agenda_source("schematics"),
    HookKind.FORBID,
    covers=covers("schematics"),
    variant=PAX,
)
def schematics_sustain(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> set[str]:
    """The elected unit upgrade loses SUSTAIN DAMAGE while the law is in play."""
    elected_tech = _law(state, "schematics")
    registry = rules_hooks.bound_registry()
    if elected_tech is None or registry is None:
        return set()
    base = _unit_upgrade_base_type(registry, elected_tech)
    return {base} if base is not None else set()


@register(
    rules_hooks.POINT_TECHNOLOGY_FREE_IGNORES,
    agenda_source("schematics"),
    HookKind.MODIFY,
    covers=covers("schematics"),
    variant=PAX,
)
def schematics_prerequisites(
    state: GameState, _pid: str, ctx: Mapping[str, Any]
) -> int:
    """Every player ignores the prerequisites of unit upgrades of the elected technology's type."""
    elected_tech = _law(state, "schematics")
    registry = rules_hooks.bound_registry()
    if elected_tech is None or registry is None:
        return 0
    base = _unit_upgrade_base_type(registry, elected_tech)
    tech_id = str(ctx.get("technology") or "")
    tech = registry.technologies.get(tech_id)
    if base is None or tech is None:
        return 0
    if _unit_upgrade_base_type(registry, tech_id) != base:
        return 0
    return sum(technology.prerequisites(tech).values())


# =========================================================================================
# Conventions of War - For: TG for cultural planets + no bombardment; Against: hands and a
# note to the other cultural leader
# =========================================================================================


@on_outcome("conventions", outcome="for", once=True, variant=PAX, label="Conventions of War")
def conventions_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter gains 1 TG per cultural planet they control."""
    top = agenda_tally.top_voter(state, "for")
    if top is None:
        return
    planets = with_trait(state, _registry(), top, "cultural")
    if planets:
        economy.gain_trade_goods(state, top, _CONVENTIONS_TG * len(planets), cause="agenda")


@register(
    rules_hooks.POINT_BOMBARDMENT_FORBIDDEN_TRAITS,
    agenda_source("conventions"),
    HookKind.FORBID,
    covers=covers("conventions"),
    variant=PAX,
)
def conventions_bombardment(
    state: GameState, _pid: str, _ctx: Mapping[str, Any]
) -> set[str]:
    """While the law is For, BOMBARDMENT cannot target cultural planets."""
    return {"cultural"} if _law_for(state, "conventions") else set()


@on_outcome(
    "conventions", outcome="against", once=True, variant=PAX, label="Conventions of War"
)
def conventions_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Voters "Against" / abstaining discard their action cards; the top one gives a note."""
    abstained = state.agenda.abstained if state.agenda is not None else []
    against = agenda_phase.voters_for(state, "against")
    for player in strategy_phase.speaker_order(state):
        if player in against or player in abstained:
            _discard_hand(state, player)
    top = agenda_tally.top_voter(state, "against")
    if top is not None:
        _give_most_planet_note(
            state, "conventions", top, "cultural",
            "Speaker: who has the most cultural planets?",
        )
