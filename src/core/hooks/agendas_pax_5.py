"""PAX (Absol) agendas - batch 5: the three cards that resolved as text only (R67 §67.8, T-0196).

Every card replaces an official namesake in place, so the official hook of that card is off and
this module registers the Absol text as ``variant=absol`` (R67 §67.8 point 7). An official game
never sees these registrations.

Cards: Unconventional Measures (``unconventional``), Wormhole Reconstruction
(``wormhole_recon``, a law) and Wormhole Research (``wormhole_research``).

Card texts: the Absol agenda cards (registry catalog); numbers through ``core.card_amounts``.
Sources: ``docs/rules_pax/C_agendas.md`` (sections Unconventional Measures / Wormhole
Reconstruction / Wormhole Research), ``docs/rules_pax/SOURCE_absol_faq.md`` and the official
rulings ``docs/rules_tirules/C_agendas.md``. The swap clause of Wormhole Reconstruction is a
movement effect (``POINT_MOVEMENT_ALPHA_BETA_ADJACENT``), not a map-graph adjacency: the PAX text
swaps the wormhole TYPES "during movement", so Enforced Travel Ban keeps working and makes the
swap moot (C_agendas, Wormhole Reconstruction). The nexus laws need the PAIR (``position`` and
``neighbor``), which the movement permit has no way to know, so the refused swapped edges are cut
per pair one layer lower (``recon_swap_cut``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from src.core import (
    ability_notes,
    active_effects,
    agenda_phase,
    agenda_tally,
    board_graph,
    card_amounts,
    card_draw,
    command_tokens,
    economy,
    exhaust,
    law_tokens,
    movement_paths,
    research_offer,
    rules_hooks,
    technology,
    variants,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import ActiveEffect, GameState
from src.core.hooks import agendas_directives as official
from src.core.hooks.action_card_inputs import (
    Input,
    _choice,
    _option,
    _player_label,
)
from src.core.hooks.agendas_common import (
    agenda_source,
    chosen_units,
    covers,
    destroy_choice_input,
    destroy_units,
    fire_followup,
    on_outcome,
    unit_instances,
)
from src.core.hooks.card_labels import describe_system, strategy_card_name
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, on_event, register
from src.core.unit_catalog import is_space_unit

PAX = variants.ABSOL

# The rule source of the internal follow-up decisions (owned by every player; the condition on
# each hook names who answers). These events are never fired by an official card.
_RULE = rules_hooks.declare_rule_source("agendas:pax:batch5")

_MEASURES = "unconventional"
_RECON = "wormhole_recon"
_WHRESEARCH = "wormhole_research"

# Internal abilities of the multi-step cards. The two pairs are the alternating abilities of the
# chains (a hook never fires itself; same pattern as Discretionary Spending).
_RECON_PLACE_A = "agendas:wormhole_recon:pax:place_a"
_RECON_PLACE_B = "agendas:wormhole_recon:pax:place_b"
_WH_RESEARCH_A = "agendas:wormhole_research:pax:research_a"
_WH_RESEARCH_B = "agendas:wormhole_research:pax:research_b"
_WH_GAIN = "agendas:wormhole_research:pax:gain"
# Effect keys of the multi-step chains (deferred state of a card).
_RECON_TOKENS_KEY = "agendas:wormhole_recon:pax:tokens"
_WH_CHAIN_KEY = "agendas:wormhole_research:pax"

# ALPHA and BETA: the first two of the central wormhole list (``movement_paths.WORMHOLE_TYPES``).
_ALPHA_BETA = frozenset(movement_paths.WORMHOLE_TYPES[:2])
_NONE = "none"


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data is not bound.")
    return cast(StaticDataRegistry, registry)


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _law(state: GameState, card: str) -> str | None:
    """The law's value in play, blank-aware (Law's Order, RULES.md 62.25)."""
    if rules_hooks.laws_blank(state):
        return None
    return state.decks.agenda_laws.get(card)


def _law_for(state: GameState, card: str) -> bool:
    return _law(state, card) == "for"


def _only_for(_state: GameState, outcome: str) -> bool:
    return outcome == "for"


def _only_against(_state: GameState, outcome: str) -> bool:
    return outcome == "against"


def _voted_for(state: GameState, pid: str) -> bool:
    return pid in agenda_phase.voters_for(state, "for")


def _voted_against(state: GameState, pid: str) -> bool:
    return pid in agenda_phase.voters_for(state, "against")


def _abstained(state: GameState, pid: str) -> bool:
    agenda = state.agenda
    return agenda is not None and pid in agenda.abstained


def _voted_against_or_abstained(state: GameState, pid: str) -> bool:
    return _voted_against(state, pid) or _abstained(state, pid)


def _vote_order(state: GameState) -> list[str]:
    """Players in this agenda's voting order (the cards read voters, not seats)."""
    agenda = state.agenda
    order = agenda.vote_order if agenda is not None and agenda.vote_order else []
    return [pid for pid in (order or list(state.players)) if pid in state.players]


def _note(state: GameState, player_id: str, card: str, detail: str, **kw: Any) -> None:
    ability_notes.note(state, player_id, covers(card), detail, **kw)


def _chain(state: GameState, key: str) -> ActiveEffect | None:
    return next((effect for effect in state.active_effects if effect.key == key), None)


def _chain_current(effect: ActiveEffect) -> str | None:
    order = [str(pid) for pid in effect.data.get("order") or []]
    index = int(effect.data.get("index") or 0)
    return order[index] if index < len(order) else None


# The "most votes" reads of the cards (R67 67.7, M1). Only these cards ask the speaker to break a
# tie; an official game and every other card stay silent.
agenda_tally.declare_top_voter(
    _MEASURES, [agenda_tally.TopVoterQuery("for", applies=_only_against)], variant=PAX
)
agenda_tally.declare_top_voter(
    _RECON, [agenda_tally.TopVoterQuery("for")], variant=PAX
)
agenda_tally.declare_top_voter(
    _WHRESEARCH, [agenda_tally.TopVoterQuery("for", applies=_only_for)], variant=PAX
)


# =========================================================================================
# Unconventional Measures - For: 2 action cards / 1 command token; Against: discard and exhaust
# =========================================================================================


@on_outcome(
    _MEASURES, outcome="for",
    condition=lambda s, p, _c: _voted_for(s, p),
    variant=PAX, label=_MEASURES,
)
def measures_for_draw(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """Each "For" voter draws the card's action cards."""
    amount = card_amounts.law_draw_amount(_registry(), _MEASURES)
    if amount > 0 and card_draw.draw_action_cards(state, pid, amount):
        _note(state, pid, _MEASURES, f"draws {amount} action cards")


def _measures_token_inputs(
    state: GameState, _registry_arg: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if not _voted_against(state, pid):
        return []
    amount = min(
        card_amounts.law_token_gain(_registry(), _MEASURES),
        command_tokens.reinforcements(state, pid),
    )
    return command_tokens.pool_choice_inputs(
        state, pid, amount, label="Unconventional Measures: pools for the command token"
    )


@on_outcome(
    _MEASURES, outcome="for", decide=True, inputs=_measures_token_inputs,
    condition=lambda s, p, _c: (
        _voted_against(s, p)
        and command_tokens.reinforcements(s, p) > 0
        and card_amounts.law_token_gain(_registry(), _MEASURES) > 0
    ),
    variant=PAX, label="Unconventional Measures: gain a command token",
)
def measures_for_token(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Each "Against" voter gains the card's command tokens from reinforcements, choosing pools."""
    amount = min(
        card_amounts.law_token_gain(_registry(), _MEASURES),
        command_tokens.reinforcements(state, pid),
    )
    picks = list(_params(ctx).get("pools") or [])
    command_tokens.apply_pool_choice(state, pid, amount, picks)
    _note(state, pid, _MEASURES, f"gains {amount} command token(s) from reinforcements")


@on_outcome(
    _MEASURES, outcome="against",
    condition=lambda s, p, _c: _voted_against_or_abstained(s, p),
    variant=PAX, label=_MEASURES,
)
def measures_against_discard(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """Each "Against" voter / abstainer discards their action cards."""
    hand = len(state.players[pid].private.action_cards)
    if hand <= 0:
        return
    card_draw.discard_action_cards(state, pid, hand)
    _note(state, pid, _MEASURES, "discards their action cards")


def _strategy_card_options(registry: StaticDataRegistry) -> list[dict[str, Any]]:
    return [
        _option(str(card.initiative), strategy_card_name(registry, int(card.initiative)))
        for card in registry.strategy_card_set()
    ]


def _measures_exhaust_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if pid != agenda_tally.top_voter(state, "for"):
        return []
    options = _strategy_card_options(registry)
    if not options:
        return []
    return [_choice("card", "Unconventional Measures: strategy card to exhaust", options)]


@on_outcome(
    _MEASURES, outcome="against", decide=True, inputs=_measures_exhaust_inputs,
    condition=lambda s, p, _c: p == agenda_tally.top_voter(s, "for"),
    variant=PAX, label="Unconventional Measures: exhaust a strategy card",
)
def measures_against_exhaust(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "For" voter exhausts one strategy card (PAX 8.23 returns its trade goods first)."""
    registry = _registry()
    chosen = str(_params(ctx).get("card") or "")
    initiatives = {int(card.initiative) for card in registry.strategy_card_set()}
    if not chosen.isdigit() or int(chosen) not in initiatives:
        raise ValueError("Choose the strategy card to exhaust ('card').")
    initiative = int(chosen)
    exhaust.exhaust_strategy_card_by_initiative(state, initiative)
    _note(state, pid, _MEASURES, f"exhausts {strategy_card_name(registry, initiative)}")


# =========================================================================================
# Wormhole Reconstruction - For: control token + type swap during movement + commodities
# =========================================================================================


@on_outcome(_RECON, outcome="for", once=True, variant=PAX, label=_RECON)
def recon_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter places the card's control token on this law."""
    top = agenda_tally.top_voter(state, "for")
    if top is None:
        return
    amount = card_amounts.law_control_token_count(_registry(), _RECON)
    law_tokens.place(state, _RECON, top, amount)
    _note(state, top, _RECON, "places a control token on the law")


@register(
    rules_hooks.POINT_MOVEMENT_ALPHA_BETA_ADJACENT,
    agenda_source(_RECON),
    HookKind.PERMIT,
    covers=covers(_RECON),
    variant=PAX,
)
def recon_swap(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Players treat alpha wormholes as beta (and the reverse) during movement.

    Enforced Travel Ban removes the movement effect of both types, so the swap gains nothing and
    the permission stays off (C_agendas, Wormhole Reconstruction; the central blocked point is
    the ONE reader of that law). A law that shuts wormholes down only LOCALLY (Nexus Sovereignty)
    cannot be read here - this point has no pair - so ``recon_swap_cut`` removes those pairs.
    """
    if not _law_for(state, _RECON):
        return False
    blocked = {
        str(kind).upper()
        for kind in rules_hooks.forbidden(
            rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, player_id
        )
    }
    return not blocked & _ALPHA_BETA


@register(
    rules_hooks.POINT_ADJACENCY_CUT_FOR_PLAYER,
    agenda_source(_RECON),
    HookKind.FORBID,
    covers=covers(_RECON),
    variant=PAX,
)
def recon_swap_cut(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> frozenset[str]:
    """Swapped wormholes that a law shuts down give this player no movement neighbour.

    This is the pair half of the movement-only swap above: the two nexus hooks answer
    ``POINT_MOVEMENT_WORMHOLES_BLOCKED`` only with ``position`` / ``neighbor`` in the ctx
    (C_agendas, Nexus Sovereignty), so the edges are asked one by one and the refused ones are
    cut. Only edges the swap itself makes are cut - map adjacency and another effect's edge
    (Lost Star Chart, Spatial Conduit Cylinder, Quantum Entanglement) are never touched.
    """
    if not _law_for(state, _RECON):
        return frozenset()
    position = str(ctx.get("position") or "")
    grid = ctx.get("grid")
    if not position or grid is None:
        return frozenset()
    alpha, beta = grid.wormhole_positions("ALPHA"), grid.wormhole_positions("BETA")
    # Exactly the partners ``_neighbors_for_move`` adds for the swap (alpha treated as beta).
    reach = (beta if position in alpha else set()) | (alpha if position in beta else set())
    elsewhere = frozenset(rules_hooks.forbidden(
        rules_hooks.POINT_MOVEMENT_EXTRA_ADJACENT, state, player_id, {"position": position}
    )) | board_graph.extra_adjacent_for_player(state, player_id, position, grid)
    found: set[str] = set()
    for neighbour in reach - {position}:
        if grid.are_adjacent(position, neighbour) or neighbour in elsewhere:
            continue
        blocked = {
            str(kind).upper()
            for kind in rules_hooks.forbidden(
                rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED, state, player_id,
                {"position": position, "neighbor": neighbour},
            )
        }
        if blocked & _ALPHA_BETA:
            found.add(neighbour)
    return frozenset(found)


def _alpha_beta_hit(
    state: GameState, registry: StaticDataRegistry, a: str, b: str
) -> bool:
    """Do the two systems connect through an alpha or beta wormhole hop?"""
    first = board_graph.wormholes_at(state, registry, a) & _ALPHA_BETA
    second = board_graph.wormholes_at(state, registry, b) & _ALPHA_BETA
    return bool(first and second)


def _crossed_wormhole(
    state: GameState, registry: StaticDataRegistry, ctx: Mapping[str, Any]
) -> bool:
    route = [str(node) for node in ctx.get("route") or []]
    if len(route) < 2:
        route = [str(ctx.get("from") or ""), str(ctx.get("position") or "")]
    return any(
        a and b and _alpha_beta_hit(state, registry, a, b)
        for a, b in zip(route, route[1:], strict=False)
    )


@on_event(
    GameEvent.SHIPS_MOVED,
    Moment.AFTER,
    agenda_source(_RECON),
    condition=lambda s, p, c: (
        _law_for(s, _RECON)
        and p != (c.get("mover") or c.get("player"))
        and law_tokens.count(s, _RECON, p) > 0
        and _crossed_wormhole(s, _registry(), c)
    ),
    variant=PAX,
    covers=covers(_RECON),
    label=_RECON,
)
def recon_commodity(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """The control-token holder gains the card's commodity when another player's ships use a
    wormhole."""
    amount = card_amounts.law_commodity_gain(_registry(), _RECON)
    if economy.gain_commodities(state, pid, amount):
        _note(state, pid, _RECON, "gains a commodity (ships moved through a wormhole)")


def _recon_token_owners(state: GameState) -> list[str]:
    """Players who give a command token: "Against" voters / abstainers with a token to give."""
    return [
        pid
        for pid in _vote_order(state)
        if _voted_against_or_abstained(state, pid)
        and command_tokens.reinforcements(state, pid) > 0
    ]


def _recon_targets(state: GameState, owner: str) -> list[str]:
    """Systems with an alpha / beta wormhole that do not already hold the owner's token."""
    registry = _registry()
    found = []
    for position in board_graph.board_positions(state):
        if not board_graph.wormholes_at(state, registry, position) & _ALPHA_BETA:
            continue
        system = state.systems.get(position)
        if system is not None and owner in system.command_tokens:
            continue
        found.append(position)
    return found


def _recon_place_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    effect = _chain(state, _RECON_TOKENS_KEY)
    if effect is None or pid != ctx.get("player") or _chain_current(effect) != ctx.get("owner"):
        return []
    owner = str(ctx.get("owner") or "")
    options = [
        _option(position, describe_system(state, registry, position))
        for position in _recon_targets(state, owner)
    ]
    if not options:
        return []
    label = f"System for the command token of {_player_label(state, registry, owner)}"
    return [_choice("system", label, options)]


# Two alternating abilities carry the token chain: a hook that fires ITSELF again is skipped as
# "the window was created by this ability" (``triggers.fire`` re-entry guard), so each step names
# the other one (the Discretionary Spending pattern).
def _recon_place_step(
    state: GameState, pid: str, ctx: Mapping[str, Any], *next_abilities: str
) -> None:
    effect = _chain(state, _RECON_TOKENS_KEY)
    if effect is None:
        return
    owner = _chain_current(effect) or ""
    position = str(_params(ctx).get("system") or "")
    if position not in _recon_targets(state, owner):
        raise ValueError(
            "Choose a system that contains an alpha or beta wormhole and does not already "
            "hold that player's command token ('system')."
        )
    system = board_graph.ensure_system(state, position)
    if command_tokens.place_on_board_from_reinforcements(state, system, owner):
        _note(
            state, pid, _RECON, "places a command token in a system",
            position=position, victim=owner,
        )
    _recon_advance(state, *next_abilities)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _RECON_PLACE_A},
    condition=lambda s, p, c: p == c.get("player") and _chain(s, _RECON_TOKENS_KEY) is not None,
    decide=True,
    inputs=_recon_place_inputs,
    label="Wormhole Reconstruction: place a command token",
)
def recon_place_a(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "For" voter places one taken command token in a system with a wormhole."""
    _recon_place_step(state, pid, ctx, _RECON_PLACE_B)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _RECON_PLACE_B},
    condition=lambda s, p, c: p == c.get("player") and _chain(s, _RECON_TOKENS_KEY) is not None,
    decide=True,
    inputs=_recon_place_inputs,
    label="Wormhole Reconstruction: place a command token",
)
def recon_place_b(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The next token of the chain (the alternating duplicate keeps the chain advanceable)."""
    _recon_place_step(state, pid, ctx, _RECON_PLACE_A)


def _recon_advance(state: GameState, *next_abilities: str) -> None:
    effect = _chain(state, _RECON_TOKENS_KEY)
    if effect is None:
        return
    order = [str(pid) for pid in effect.data.get("order") or []]
    index = int(effect.data.get("index") or 0) + 1
    while index < len(order) and not _recon_targets(state, order[index]):
        index += 1
    if index >= len(order):
        active_effects.remove_effect(state, effect.id)
        return
    effect.data["index"] = index
    next_ability = next_abilities[0] if next_abilities else _RECON_PLACE_A
    fire_followup(
        state, next_ability, str(effect.data.get("chooser") or ""),
        {"player": effect.data.get("chooser"), "owner": order[index]},
    )


@on_outcome(
    _RECON, outcome="against",
    condition=lambda s, p, _c: (
        p == agenda_tally.top_voter(s, "for") and bool(_recon_token_owners(s))
    ),
    variant=PAX, label="Wormhole Reconstruction: take command tokens",
)
def recon_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter takes 1 token from each "Against" voter / abstainer and places them."""
    top = agenda_tally.top_voter(state, "for")
    owners = [pid for pid in _recon_token_owners(state) if _recon_targets(state, pid)]
    if top is None or not owners:
        return
    effect = active_effects.add_effect(
        state, _RECON_TOKENS_KEY, Duration.PHASE,
        data={"order": owners, "index": 0, "chooser": top},
    )
    fire_followup(
        state, _RECON_PLACE_A, top,
        {"player": top, "owner": owners[0], "effect": effect.id},
    )


# =========================================================================================
# Wormhole Research - For: capped research + top voter gains one; Against: losses
# =========================================================================================


def _wormhole_systems_with_ships(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> list[str]:
    """Systems holding the player's ships and 1 or more wormholes (any type)."""
    found = []
    for position, system in sorted(state.systems.items()):
        if not any(
            count > 0 and is_space_unit(base_type)
            for base_type, count in system.space_units.get(pid, {}).items()
        ):
            continue
        if board_graph.wormholes_at(state, registry, position):
            found.append(position)
    return found


def _wormhole_prereq_cap(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> int:
    """One prerequisite per wormhole TYPE present in the systems with the player's ships."""
    types: set[str] = set()
    for position in _wormhole_systems_with_ships(state, registry, pid):
        types |= board_graph.wormholes_at(state, registry, position)
    per_type = card_amounts.law_prerequisites_per_wormhole_type(registry, _WHRESEARCH)
    return per_type * len(types)


def _wh_techs(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> list[str]:
    """Technologies the card lets the player research here (prerequisite cap from the card)."""
    cap = _wormhole_prereq_cap(state, registry, pid)
    if cap <= 0:
        return []
    owned = set(state.players[pid].technologies)
    return sorted(
        tech_id
        for tech_id, tech in technology.tech_pool(state, registry, pid).items()
        if tech_id not in owned
        and sum(technology.prerequisites(tech).values()) <= cap
    )


def _wh_research_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    techs = _wh_techs(state, registry, pid)
    if not techs:
        return []
    return [
        research_offer.research_input(
            state, registry, pid, 0, allowed=techs,
            label="Wormhole Research: research a technology",
        )
    ]


def _wh_gainable(
    state: GameState, registry: StaticDataRegistry, pid: str, researched: list[str]
) -> list[str]:
    """Non-faction technologies researched this way that the top voter does not own yet."""
    found: list[str] = []
    for tech_id in researched:
        tech = registry.technologies.get(tech_id)
        if tech is None or tech.faction or tech_id in state.players[pid].technologies:
            continue
        if tech_id not in found:
            found.append(tech_id)
    return found


def _wh_advance(state: GameState, *next_abilities: str) -> None:
    effect = _chain(state, _WH_CHAIN_KEY)
    if effect is None:
        return
    registry = _registry()
    order = [str(pid) for pid in effect.data.get("order") or []]
    index = int(effect.data.get("index") or 0) + 1
    while index < len(order) and not _wh_techs(state, registry, order[index]):
        index += 1
    if index < len(order):
        effect.data["index"] = index
        next_ability = next_abilities[0] if next_abilities else _WH_RESEARCH_A
        fire_followup(
            state, next_ability, order[index],
            {"player": order[index], "effect": effect.id},
        )
        return
    _wh_offer_gain(state, effect)


def _wh_offer_gain(state: GameState, effect: ActiveEffect) -> None:
    registry = _registry()
    top = agenda_tally.top_voter(state, "for")
    researched = [str(tech_id) for tech_id in effect.data.get("researched") or []]
    options = _wh_gainable(state, registry, top, researched) if top is not None else []
    if top is None or not options:
        active_effects.remove_effect(state, effect.id)
        return
    effect.data["chooser"] = top
    fire_followup(
        state, _WH_GAIN, top, {"player": top, "effect": effect.id, "card": _WHRESEARCH}
    )


def _wh_gain_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    effect = _chain(state, _WH_CHAIN_KEY)
    if effect is None or pid != ctx.get("player"):
        return []
    researched = [str(tech_id) for tech_id in effect.data.get("researched") or []]
    options = [
        _option(
            tech_id,
            str(
                registry.technologies[tech_id].name
                if tech_id in registry.technologies
                else tech_id
            ),
        )
        for tech_id in _wh_gainable(state, registry, pid, researched)
    ]
    if not options:
        return []
    return [
        _choice(
            "tech",
            "Wormhole Research: technology to gain",
            [*options, _option(_NONE, "Gain no technology")],
        )
    ]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _WH_GAIN},
    condition=lambda s, p, c: p == c.get("player") and _chain(s, _WH_CHAIN_KEY) is not None,
    decide=True,
    inputs=_wh_gain_inputs,
    label="Wormhole Research: gain a researched technology",
)
def wh_gain(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "For" voter gains 1 non-faction technology researched this way (no prerequisites)."""
    effect = _chain(state, _WH_CHAIN_KEY)
    if effect is None:
        return
    chosen = str(_params(ctx).get("tech") or _NONE)
    if chosen != _NONE:
        researched = [str(tech_id) for tech_id in effect.data.get("researched") or []]
        if chosen not in _wh_gainable(state, _registry(), pid, researched):
            raise ValueError("Choose a non-faction technology researched by this card.")
        technology.grant_technology(state, pid, chosen)
        _note(state, pid, _WHRESEARCH, "gains a technology researched this way")
    active_effects.remove_effect(state, effect.id)


def _wh_research_step(
    state: GameState, pid: str, ctx: Mapping[str, Any], *next_abilities: str
) -> None:
    effect = _chain(state, _WH_CHAIN_KEY)
    if effect is None:
        return
    params = _params(ctx)
    tech = research_offer.chosen_tech(params)
    if tech is not None:
        registry = _registry()
        # The card's prerequisite cap is the ONE research gate (``resolve``), not a second check.
        researched = research_offer.resolve(
            state, registry, pid, {"params": params},
            allowed=_wh_techs(state, registry, pid),
        )
        if researched is not None:
            recorded = [str(tech_id) for tech_id in effect.data.get("researched") or []]
            if researched not in recorded:
                effect.data["researched"] = [*recorded, researched]
            _note(state, pid, _WHRESEARCH, "researches a technology")
    _wh_advance(state, *next_abilities)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _WH_RESEARCH_A},
    condition=lambda s, p, c: (
        p == c.get("player") and _chain(s, _WH_CHAIN_KEY) is not None
    ),
    decide=True,
    inputs=_wh_research_inputs,
    label="Wormhole Research: research a technology",
)
def wh_research_a(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """One player researches a technology within the card's prerequisite cap, or declines."""
    _wh_research_step(state, pid, ctx, _WH_RESEARCH_B)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _WH_RESEARCH_B},
    condition=lambda s, p, c: (
        p == c.get("player") and _chain(s, _WH_CHAIN_KEY) is not None
    ),
    decide=True,
    inputs=_wh_research_inputs,
    label="Wormhole Research: research a technology",
)
def wh_research_b(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The next player of the research chain (the alternating duplicate)."""
    _wh_research_step(state, pid, ctx, _WH_RESEARCH_A)


@on_outcome(_WHRESEARCH, outcome="for", once=True, variant=PAX, label=_WHRESEARCH)
def wh_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Players with ships in wormhole systems research in voting order; the top voter may gain."""
    registry = _registry()
    order = [
        pid
        for pid in _vote_order(state)
        if _wh_techs(state, registry, pid)
    ]
    if not order:
        return
    active_effects.add_effect(
        state, _WH_CHAIN_KEY, Duration.PHASE,
        data={"order": order, "index": 0, "researched": []},
    )
    fire_followup(
        state, _WH_RESEARCH_A, order[0], {"player": order[0]}
    )


def _wh_destroy_positions(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> list[str]:
    """Systems with the player's ships and an alpha or beta wormhole."""
    return [
        position
        for position in _wormhole_systems_with_ships(state, registry, pid)
        if board_graph.wormholes_at(state, registry, position) & _ALPHA_BETA
    ]


def _wh_destroy_count(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> int:
    """1 non-fighter ship per alpha or beta wormhole in the systems with the player's ships."""
    per_wormhole = card_amounts.law_destroyed_ships_per_wormhole(registry, _WHRESEARCH)
    total = 0
    for position in _wh_destroy_positions(state, registry, pid):
        wormholes = [
            kind.upper()
            for kind in board_graph.wormhole_list(state, registry, position)
            if kind.upper() in _ALPHA_BETA
        ]
        total += per_wormhole * len(wormholes)
    return total


def _wh_ships(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> list[tuple[str, str, str]]:
    """Non-fighter ships of the player in the systems the Against clause reaches."""
    positions = _wh_destroy_positions(state, registry, pid)
    return [
        unit
        for unit in unit_instances(state, pid, positions=positions,
                                   zone_filter=lambda zone: zone == "space")
        if unit[2] != "fighter" and is_space_unit(unit[2])
    ]


def _wh_destroy_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if not _voted_for(state, pid):
        return []
    units = _wh_ships(state, registry, pid)
    count = min(_wh_destroy_count(state, registry, pid), len(units))
    return destroy_choice_input(
        state, registry, units, count, pid,
        key="ships", label="Wormhole Research: non-fighter ships to destroy",
    )


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.DURING,
    agenda_source(_WHRESEARCH),
    where={"agenda": _WHRESEARCH, "outcome": "against"},
    condition=lambda s, p, _c: _voted_for(s, p) and _wh_destroy_count(s, _registry(), p) > 0,
    decide=True,
    inputs=_wh_destroy_inputs,
    variant=PAX,
    covers=covers(_WHRESEARCH),
    label="Wormhole Research: destroy non-fighter ships",
)
def wh_destroy(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Each "For" voter destroys non-fighter ships, one per alpha or beta wormhole.

    Cargo left over capacity by the destruction (C_agendas ``wormhole-research/4``) is
    dealt with by the central post-step settle - ``step_settle`` -> ``limits.enforce_limits``
    -> ``capacity.open_capacity_check`` - once this offer's reaction window closes. The
    hook must not open a limit window itself: it fires DURING outcome resolution, and an
    in-hook interrupt would strand the suspended reaction queue (the responder who
    answered would still be current with no offers left).
    """
    registry = _registry()
    units = _wh_ships(state, registry, pid)
    if not units:
        return
    count = min(_wh_destroy_count(state, registry, pid), len(units))
    picks = chosen_units(_params(ctx), units, count, key="ships")
    destroyed = destroy_units(state, pid, picks)
    if destroyed:
        _note(state, pid, _WHRESEARCH, f"destroys {destroyed} non-fighter ship(s)")


def _wh_returned_tokens(registry: StaticDataRegistry) -> int:
    """Command tokens the "Against" clause returns, from the card text."""
    return card_amounts.law_returned_command_tokens(registry, _WHRESEARCH)


def _wh_sheet_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    """The shared "remove N command tokens from the sheet" form, N from the card text."""
    form = official._sheet_inputs(  # noqa: SLF001 (shared "remove N tokens" form)
        _wh_returned_tokens(registry)
    )
    return cast(list[Input], form(state, registry, pid, ctx))


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.DURING,
    agenda_source(_WHRESEARCH),
    where={"agenda": _WHRESEARCH, "outcome": "against"},
    condition=lambda s, p, _c: _voted_against_or_abstained(s, p),
    decide=True,
    inputs=_wh_sheet_inputs,
    variant=PAX,
    covers=covers(_WHRESEARCH),
    label="Wormhole Research: return a command token",
)
def wh_against_token(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Each "Against" voter / abstainer returns the card's command token from their sheet."""
    amount = _wh_returned_tokens(_registry())
    before = command_tokens.sheet_total(state, pid)
    official._remove_from_sheet(  # noqa: SLF001 (the ONE command-sheet removal)
        state, pid, amount, _params(ctx)
    )
    if command_tokens.sheet_total(state, pid) < before:
        _note(state, pid, _WHRESEARCH, "returns a command token to reinforcements")
