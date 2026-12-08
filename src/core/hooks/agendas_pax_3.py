"""PAX (Absol) agendas - batch 3: laws with control tokens and voting changes (R67 §67.8, T-0125).

The fourth slice of the Absol agenda deck. Every card replaces an official namesake in place, so
its official hook is off and this module registers the Absol text as ``variant=absol`` (R67
§67.8 point 7). An official game never sees these registrations.

Cards: Articles of War, Checks and Balances, Committee Formation, Enforced Travel Ban, Executive
Sanctions, Fleet Regulations, Nexus Sovereignty, Political Censure, Representative Government,
Search Warrant, Shared Research, Term Limits.

The shared machinery lives in ``core.law_tokens`` (control tokens on a law, the ignore markers,
the spend route) and ``core.agenda_phase`` (the planet-count vote of Representative Government,
the deemed top voter of Committee Formation). Card texts: the Absol agenda cards (registry catalog);
sources: ``docs/rules/R51.md`` §51.10, ``docs/rules/R67.md`` §67.8, rulings ``C_agendas.md``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    agenda_phase,
    agenda_tally,
    board_graph,
    card_amounts,
    command_tokens,
    economy,
    exhaust,
    exploration,
    exploration_frontier,
    law_tokens,
    neighbors,
    objectives,
    plots,
    promissory_notes,
    rules_hooks,
    secret_objectives,
    strategy_phase,
    unit_ops,
    variants,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import AgendaStep, GameState
from src.core.hooks import agendas_directives as official
from src.core.hooks import agendas_laws as official_laws
from src.core.hooks.action_card_inputs import (
    Input,
    _choice,
    _option,
    _player_label,
    _system_label,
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
    on_outcome,
    unit_instances,
)
from src.core.hooks.card_helpers import (
    controlled,
    place_from_reinforcements,
    system_of_planet,
)
from src.core.offer_inputs import multi
from src.core.production import reinforcements_left
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, on_event, register
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

PAX = variants.ABSOL

# One rule source for the internal follow-up decisions (owned by every player; the condition on
# each hook names who answers). These events are never fired by an official card.
_RULE = rules_hooks.declare_rule_source("agendas:pax:batch3")

# Internal abilities of the multi-step cards.
ARTICLES_PLACE = "agendas:articles_war:pax:place"
NEXUS_DESTROY = "agendas:nexus:pax:destroy"
LIMITS_NOTE = "agendas:limits:pax:note"
SHARED_PLACE = "agendas:shared_research:pax:place"
SHARED_EXPLORE = "agendas:shared_research:pax:explore"
# Checks and Balances "Against": the ledger key of the points whose card records were cleared
# (``point_sources``: one row per player, value = public + secret VP kept; T-0190).
CHECKS_VP_SOURCE = "agendas:checks"

# Effect keys (deferred state of a multi-step card).
REP_GOVT_KEY = strategy_phase.REP_GOVT_BLOCK_KEY
LIMITS_ALL_KEY = "agendas:limits:pax_all"
_POLITICS = "Politics"
_ARTICLES = "articles_war"
_WARRANT = "warrant"
_SHARED = "shared_research"


def _registry() -> StaticDataRegistry:
    return bound_registry()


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


def _elected_is_speaker(state: GameState, outcome: str) -> bool:
    return state.speaker_id == outcome


def _place_tokens(state: GameState, card: str, player_id: str) -> None:
    """Places the card's control tokens on ``card`` for its winning voter (from reinforcements)."""
    amount = card_amounts.law_control_token_count(_registry(), card)
    law_tokens.place(state, card, player_id, amount)
    ability_notes.note(
        state, player_id, covers(card), f"places {amount} control token(s) on the law"
    )


def _politics_initiative(registry: StaticDataRegistry) -> int | None:
    for card in registry.strategy_card_set():
        if str(card.name or "").strip().lower() == _POLITICS.lower():
            return int(card.initiative)
    return None


def _exhaust_politics(state: GameState) -> None:
    initiative = _politics_initiative(_registry())
    if initiative is not None:
        exhaust.exhaust_strategy_card_by_initiative(state, initiative)


def _units_somewhere(state: GameState, player_id: str, system: Any) -> bool:
    if any(count > 0 for count in system.space_units.get(player_id, {}).values()):
        return True
    return any(
        by_player.get(player_id, {}).get(base, 0) > 0
        for by_player in system.planet_units.values()
        for base in by_player.get(player_id, {})
    )


def _non_fighter_ships(state: GameState, player_id: str, position: str) -> list[
    tuple[str, str, str]
]:
    return [
        unit
        for unit in unit_instances(
            state, player_id, positions=[position], zone_filter=lambda z: z == "space"
        )
        if is_space_unit(unit[2]) and unit[2] != "fighter"
    ]


# The "most votes" reads of the twelve cards (R67 67.7, M1). Only these ask the speaker to break
# a tie; an official game and every other card stay silent.
agenda_tally.declare_top_voter(
    _ARTICLES,
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "checks", [agenda_tally.TopVoterQuery("for", applies=_only_for)], variant=PAX
)
agenda_tally.declare_top_voter(
    "travel_ban",
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "sanctions",
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "regulations",
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "nexus", [agenda_tally.TopVoterQuery("against", applies=_only_against)], variant=PAX
)
agenda_tally.declare_top_voter(
    "censure",
    [
        agenda_tally.TopVoterQuery(
            agenda_tally.ELECTED, exclude_elected=True, applies=_elected_is_speaker
        )
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "rep_govt", [agenda_tally.TopVoterQuery("for", applies=_only_for)], variant=PAX
)
agenda_tally.declare_top_voter(
    _WARRANT, [agenda_tally.TopVoterQuery(agenda_tally.ELECTED, exclude_elected=True)],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    _SHARED,
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        # Against: "The player who cast the most votes For takes ..."
        agenda_tally.TopVoterQuery("for", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    "absol_limits", [agenda_tally.TopVoterQuery("against", applies=_only_against)], variant=PAX
)


# =========================================================================================
# Articles of War - 3 tokens; mechs lose abilities; a token ignores the law in one action
# =========================================================================================


@on_outcome(_ARTICLES, outcome="for", once=True, variant=PAX, label="Articles of War")
def articles_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter places the card's control tokens on it."""
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        _place_tokens(state, _ARTICLES, top)


def _articles_place_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    planets = [
        planet for planet in controlled(state, player_id)
        if not _is_demilitarized(state, planet)
    ]
    if not planets:
        return []
    return [
        _choice(
            "planet",
            "Planet for the mech",
            [_option(p, _planet_name(state, registry, p)) for p in planets],
        )
    ]


def _is_demilitarized(state: GameState, planet: str) -> bool:
    from src.core import planet_stats

    return planet_stats.is_demilitarized(state, planet)


def _planet_name(state: GameState, registry: StaticDataRegistry, planet: str) -> str:
    definition = registry.planets.get(planet)
    return str(definition.name) if definition is not None and definition.name else planet


def _articles_can_place(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if player_id != ctx.get("player"):
        return False
    left = reinforcements_left(state, player_id, "mech")
    if left is not None and left <= 0:
        return False
    return any(
        not _is_demilitarized(state, planet) for planet in controlled(state, player_id)
    )


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": ARTICLES_PLACE},
    condition=_articles_can_place,
    optional=True,
    inputs=_articles_place_inputs,
    label="Articles of War: place 1 mech",
)
def articles_place(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "Against" voter places 1 mech in reinforcements on a planet they control."""
    planet = str(_params(ctx).get("planet") or "")
    if planet not in controlled(state, pid) or _is_demilitarized(state, planet):
        raise ValueError("Choose a planet you control ('planet').")
    place_from_reinforcements(state, system_of_planet(state, planet), planet, pid, "mech", 1)


@on_outcome(_ARTICLES, outcome="against", once=True, variant=PAX, label="Articles of War")
def articles_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Every "For" voter / abstainer swaps each mech for an infantry; the top "Against" places."""
    abstained = set(state.agenda.abstained if state.agenda is not None else [])
    for player in strategy_phase.speaker_order(state):
        if player not in agenda_phase.voters_for(state, "for") and player not in abstained:
            continue
        for _position, system in sorted(state.systems.items()):
            for planet, by_player in sorted(system.planet_units.items()):
                mechs = int(by_player.get(player, {}).get("mech", 0))
                if not mechs:
                    continue
                left = reinforcements_left(state, player, "infantry")
                place = mechs if left is None else min(mechs, left)
                unit_ops.remove_units(
                    state, system, planet, player, "mech", mechs, UnitCause.REMOVED,
                    settle=False,
                )
                if place:
                    try:
                        place_from_reinforcements(
                            state, system, planet, player, "infantry", place
                        )
                    except ValueError:  # pragma: no cover - DMZ / a placement ban
                        continue
    top = agenda_tally.top_voter(state, "against")
    if top is None:
        return
    # "Any number of mechs": one optional placement per mech in reinforcements. The steps are
    # fired HERE, side by side - a hook that is resolving is skipped by a nested fire of itself.
    left = reinforcements_left(state, top, "mech")
    slots = len(controlled(state, top)) if left is None else left
    for _ in range(slots):
        fire_followup(state, ARTICLES_PLACE, top, {"player": top})


# =========================================================================================
# Checks and Balances - token; giving the chosen card; Against wipes objective tokens
# =========================================================================================


@on_outcome("checks", outcome="for", once=True, variant=PAX, label="Checks and Balances")
def checks_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter places a control token; the official give-chosen clause stays."""
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        _place_tokens(state, "checks", top)


register(
    rules_hooks.POINT_STRATEGY_GIVE_CHOSEN,
    agenda_source("checks"),
    HookKind.PERMIT,
    covers=covers("checks"),
    variant=PAX,
)(official_laws._checks)  # noqa: SLF001 (the ONE give-chosen permit)


@on_outcome("checks", outcome="against", once=True, variant=PAX, label="Checks and Balances")
def checks_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Remove the control tokens from the public objectives; scored secret objectives go back.

    The players do not gain or lose victory points (the card's own text, RULES.md 51.10), but the
    card records that kept the points disappear - so the kept points move to the
    ``point_sources`` ledger under ``CHECKS_VP_SOURCE`` (bookkeeping only, like the Custodians
    token and ``agendas:mutiny``): the panel and the fuzzer's ``recomputed_vp`` must still find
    every point (T-0190, fuzz combat seed 14).
    """
    public = objectives.clear_public_scores(state)
    # A Firmament control token is a scorer WITHOUT a victory point (RULES.md 62.30): snapshot it
    # before the tokens are cleared, then mirror the VP only (``recomputed_vp`` skips the same
    # players).
    plot_only = {
        objective_id: set(state.objectives.plot_scored.get(objective_id, ()))
        for objective_id in public
    }
    returned = {
        player: secret_objectives.return_scored_to_deck(state, player)
        for player in strategy_phase.speaker_order(state)
    }
    plots.clear_all_tokens(state)  # the Firmament tokens lay on the scored secrets that return
    if not public and not any(returned.values()):
        return
    registry = _registry()  # only when a point record actually disappeared
    kept: dict[str, int] = {}
    for objective_id, scorers in public.items():
        worth = objectives.objective_worth(registry, objective_id)
        for pid in scorers:
            if pid in plot_only[objective_id]:
                continue
            kept[pid] = kept.get(pid, 0) + worth
    for player, objective_ids in returned.items():
        for objective_id in objective_ids:
            kept[player] = kept.get(player, 0) + objectives.objective_worth(
                registry, objective_id
            )
    for pid, points in kept.items():
        objectives.record_point_source(state, pid, points, source=CHECKS_VP_SOURCE)


# =========================================================================================
# Committee Formation - the owner chooses without a vote; notes in vote order
# =========================================================================================


@on_outcome("committee", condition=is_elected, variant=PAX, label="Committee Formation")
def committee_elected(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """The elected player gives each voter 1 note, most votes first ("if able")."""
    voters = [
        voter for voter in agenda_tally.voters_ranked(state, pid) if voter != pid
    ]
    if voters:
        agenda_tally.queue_notes(state, "committee", pid, voters)


def _committee_ready(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    return (
        _owner(state, "committee") == player_id
        and agenda_phase.is_player_election(state)
        and state.agenda is not None
        and not state.agenda.votes
        and state.agenda.step is AgendaStep.VOTE
    )


def _owner(state: GameState, card: str) -> str | None:
    outcome = _law(state, card)
    return outcome if outcome in state.players else None


@on_event(
    GameEvent.AGENDA_REVEALED,
    Moment.AFTER,
    agenda_source("committee"),
    condition=_committee_ready,
    optional=True,
    inputs=official_laws._committee_inputs,  # noqa: SLF001 (shared Elect Player form)
    covers=covers("committee"),
    variant=PAX,
    label="Committee Formation: choose the elected player",
)
def committee_choose(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Discard the law to elect a player without a vote; the owner counts as the top voter."""
    chosen = str(_params(ctx).get("player") or "")
    if chosen not in state.players or _owner(state, "committee") != pid:
        raise ValueError("Choose a player to elect ('player').")
    agenda_phase.remove_law(state, "committee")
    agenda_phase.elect_without_vote(state, _registry(), chosen, deemed_top=pid)


# =========================================================================================
# Enforced Travel Ban - 3 tokens; wormholes off; a token ignores the law for a turn
# =========================================================================================


@on_outcome("travel_ban", outcome="for", once=True, variant=PAX, label="Enforced Travel Ban")
def travel_ban_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        _place_tokens(state, "travel_ban", top)


@register(
    rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED,
    agenda_source("travel_ban"),
    HookKind.FORBID,
    covers=covers("travel_ban"),
    variant=PAX,
)
def travel_ban_blocked(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> frozenset[str]:
    """Alpha/beta wormholes have no effect in movement, unless the player ignores the law."""
    if not _law_for(state, "travel_ban"):
        return frozenset()
    if official_laws._wormhole_law_immune(state, player_id):  # noqa: SLF001 (Creuss)
        return frozenset()
    # C_agendas (Wormhole Reconstruction): the PAX swap only treats alpha as beta "during
    # movement", so this law keeps both types dead and the swap gains nothing. Wormhole
    # Reconstruction's own hook asks this point before it permits the swap.
    if law_tokens.ignores(state, "travel_ban", player_id):
        return frozenset()  # PAX: a token spent at any time allows the active player's turn
    return frozenset({"ALPHA", "BETA"})


@on_outcome("travel_ban", outcome="against", once=True, variant=PAX, label="Enforced Travel Ban")
def travel_ban_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Each "Against" voter gains 1 TG per wormhole in a system holding their units, then
    commodities per neighbour."""
    registry = _registry()
    grid = board_graph.bound_grid()
    for player in strategy_phase.speaker_order(state):
        if player not in agenda_phase.voters_for(state, "against"):
            continue
        wormholes = 0
        for position, system in state.systems.items():
            if _units_somewhere(state, player, system):
                wormholes += len(board_graph.wormhole_list(state, registry, position))
        if not wormholes:
            continue
        economy.gain_trade_goods(state, player, wormholes, cause="agenda")
        if grid is not None:
            count = len(neighbors.neighbors_of(player, state, grid))
            if count:
                economy.gain_commodities(state, player, count)


# =========================================================================================
# Executive Sanctions - a token holder may hold 5 cards, everyone else 3
# =========================================================================================


@on_outcome("sanctions", outcome="for", once=True, variant=PAX, label="Executive Sanctions")
def sanctions_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        _place_tokens(state, "sanctions", top)


@register(
    rules_hooks.POINT_HAND_LIMIT,
    agenda_source("sanctions"),
    HookKind.MODIFY,
    covers=covers("sanctions"),
    variant=PAX,
)
def sanctions_limit(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """The card's own holder limit for a token holder, the other limit for everyone else."""
    if not _law_for(state, "sanctions"):
        return 0
    if rules_hooks.permits(rules_hooks.POINT_HAND_LIMIT_UNLIMITED, state, player_id):
        return 0  # Crafty: no game effect can impose a limit (RULES.md 62.22)
    holder, others = card_amounts.law_hand_limits(_registry(), "sanctions")
    limit = holder if law_tokens.count(state, "sanctions", player_id) > 0 else others
    return min(0, limit - int(ctx.get("base", 0)))


@on_outcome("sanctions", outcome="against", once=True, variant=PAX, label="Executive Sanctions")
def sanctions_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    top = agenda_tally.top_voter(state, "against")
    if top is not None:
        from src.core import card_draw

        card_draw.draw_action_cards(
            state, top, card_amounts.law_draw_amount(_registry(), "sanctions")
        )


# =========================================================================================
# Fleet Regulations - a token holder may keep 5 tokens in the fleet pool, everyone else 4
# =========================================================================================


@on_outcome("regulations", outcome="for", once=True, variant=PAX, label="Fleet Regulations")
def regulations_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter places a token, then every pool is trimmed to its new cap."""
    registry = _registry()
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        _place_tokens(state, "regulations", top)
    holder, others = card_amounts.law_fleet_limits(registry, "regulations")
    for player in strategy_phase.speaker_order(state):
        cap = holder if law_tokens.count(state, "regulations", player) > 0 else others
        excess = command_tokens.fleet_pool_count(state, player) - cap
        if excess > 0:
            command_tokens.remove_fleet_tokens(state, player, excess, "Fleet Regulations")


@register(
    rules_hooks.POINT_FLEET_POOL_TOKEN_CAP,
    agenda_source("regulations"),
    HookKind.MODIFY,
    covers=covers("regulations"),
    variant=PAX,
)
def regulations_cap(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> int:
    """The holder's cap, or the other players' cap, while the law is For."""
    if not _law_for(state, "regulations"):
        return 0
    holder, others = card_amounts.law_fleet_limits(_registry(), "regulations")
    return holder if law_tokens.count(state, "regulations", player_id) > 0 else others


@on_outcome("regulations", outcome="against", once=True, variant=PAX, label="Fleet Regulations")
def regulations_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    top = agenda_tally.top_voter(state, "against")
    if top is None:
        return
    left = command_tokens.reinforcements(state, top)
    amount = card_amounts.law_command_tokens(_registry(), "regulations")
    for _ in range(min(amount, left)):
        try:
            command_tokens.gain_from_reinforcements(state, top, {"fleet": 1})
        except ValueError:  # fleet cap / no token left
            return


# =========================================================================================
# Nexus Sovereignty - the Mallice owner pays influence; the top "Against" loses ships
# =========================================================================================


@register(
    rules_hooks.POINT_MOVEMENT_WORMHOLES_BLOCKED,
    agenda_source("nexus"),
    HookKind.FORBID,
    covers=covers("nexus"),
    variant=PAX,
)
def nexus_blocked(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> frozenset[str]:
    """Alpha/beta wormholes in the nexus have no movement effect, unless the turn is ignored."""
    if not _law_for(state, "nexus"):
        return frozenset()
    if official_laws._wormhole_law_immune(state, player_id):  # noqa: SLF001 (Creuss)
        return frozenset()
    if law_tokens.ignores(state, "nexus", player_id):
        return frozenset()
    nexus = official_laws._nexus_positions(state)  # noqa: SLF001 (the ONE nexus lookup)
    if ctx.get("position") in nexus or ctx.get("neighbor") in nexus:
        return frozenset({"ALPHA", "BETA"})
    return frozenset()


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": NEXUS_DESTROY},
    condition=lambda s, p, c: p == c.get("player")
    and bool(_non_fighter_ships(s, p, str(c.get("position") or ""))),
    decide=True,
    inputs=lambda state, registry, player_id, ctx: destroy_choice_input(
        state,
        registry,
        _non_fighter_ships(state, player_id, str(ctx.get("position") or "")),
        1,
        player_id,
        label="Non-fighter ship to destroy",
    ),
    label="Nexus Sovereignty: destroy a non-fighter ship",
)
def nexus_destroy(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Destroys 1 non-fighter ship of the player in one system of the nexus + adjacent systems."""
    position = str(ctx.get("position") or "")
    ships = _non_fighter_ships(state, pid, position)
    destroy_units(state, pid, chosen_units(_params(ctx), ships, 1))


@on_outcome("nexus", outcome="against", once=True, variant=PAX, label="Nexus Sovereignty")
def nexus_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Place the gamma wormhole, then the top "Against" destroys 1 ship in nexus + adjacent."""
    official._nexus_against(state, _pid, _ctx)  # noqa: SLF001 (the ONE gamma token placement)
    top = agenda_tally.top_voter(state, "against")
    if top is None:
        return
    nexus = official_laws._nexus_positions(state)  # noqa: SLF001
    positions = {
        position
        for position in nexus
        for position in [position, *board_graph.adjacent_positions(position)]
        if position in state.systems
    }
    # One destroy step per system, fired side by side (a nested fire of the resolving hook is
    # skipped); the ships of different systems are different units.
    for position in sorted(positions):
        if _non_fighter_ships(state, top, position):
            fire_followup(state, NEXUS_DESTROY, top, {"player": top, "position": position})


# =========================================================================================
# Political Censure - +1 VP and the speaker; no action cards, no speaker token
# =========================================================================================


@on_outcome("censure", once=True, variant=PAX, label="Political Censure")
def censure(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The elected player gains the card and 1 VP; a censured speaker hands the token on."""
    official._censure(state, pid, ctx)  # noqa: SLF001 (the ONE VP/previous-owner step)
    target = elected(ctx)
    if target not in state.players:
        return
    if state.speaker_id == target:
        other = agenda_tally.other_top_voter_for(state, target)
        if other is not None:
            strategy_phase.set_speaker(state, other)


@register(
    rules_hooks.POINT_ACTION_CARDS_FORBIDDEN,
    agenda_source("censure"),
    HookKind.FORBID,
    covers=covers("censure"),
    variant=PAX,
)
def censure_ban(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
    if _owner(state, "censure") == player_id:
        return {"Political Censure: you cannot play action cards."}
    return set()


@register(
    rules_hooks.POINT_CANNOT_TAKE_SPEAKER,
    agenda_source("censure"),
    HookKind.FORBID,
    covers=covers("censure"),
    variant=PAX,
)
def censure_speaker(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
    if _owner(state, "censure") == player_id:
        return {"Political Censure: you cannot take or receive the speaker token."}
    return set()


@on_event(
    GameEvent.LAW_DISCARDED,
    Moment.WHEN,
    agenda_source("censure"),
    where={"law": "censure"},
    condition=lambda s, p, c: p == c.get("outcome"),
    covers=covers("censure"),
    variant=PAX,
    label="Political Censure",
)
def censure_lost(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    from src.core.hooks.agendas_common import lose_points

    lose_points(state, pid, 1, source="agendas:censure")


# =========================================================================================
# Representative Government - planets vote 1 (Mecatol more), no extra votes; Politics block
# =========================================================================================


@on_outcome("rep_govt", outcome="for", once=True, variant=PAX, label="Representative Government")
def rep_govt_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        strategy_phase.set_speaker(state, top)


@register(
    rules_hooks.POINT_AGENDA_PLANET_COUNT_VOTES,
    agenda_source("rep_govt"),
    HookKind.PERMIT,
    covers=covers("rep_govt"),
    variant=PAX,
)
def rep_govt_votes(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> bool:
    """While the law is For every player votes by the number of planets they exhaust."""
    return _law_for(state, "rep_govt")


@on_outcome(
    "rep_govt", outcome="against", once=True, variant=PAX, label="Representative Government"
)
def rep_govt_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Voters "Against" / abstaining exhaust cultural planets and cannot pick Politics next."""
    initiative = _politics_initiative(_registry())
    forbidden = [str(initiative)] if initiative is not None else []
    abstained = set(state.agenda.abstained if state.agenda is not None else [])
    for player in strategy_phase.speaker_order(state):
        if player not in agenda_phase.voters_for(state, "against") and player not in abstained:
            continue
        active_effects.add_effect(
            state, REP_GOVT_KEY, Duration.GAME, owner=player,
            data={"forbidden": forbidden, "silent": True},
        )


@on_event(
    GameEvent.PHASE,
    Moment.START,
    effect_source("rep_govt", "pax"),
    where={"phase": "strategy"},
    covers=covers("rep_govt"),
    variant=PAX,
    label="Representative Government: exhaust cultural planets",
)
def rep_govt_exhaust(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    if not active_effects.has_effect(state, pid, REP_GOVT_KEY):
        return
    from src.core.hooks.card_helpers import with_trait

    planets = with_trait(state, _registry(), pid, "cultural")
    exhaust.exhaust_planets(
        state, pid, [p for p in planets if p not in state.players[pid].exhausted_planets]
    )


@on_event(
    GameEvent.PHASE,
    Moment.END,
    effect_source("rep_govt", "pax"),
    where={"phase": "strategy"},
    covers=covers("rep_govt"),
    variant=PAX,
    label="Representative Government: Politics restriction over",
)
def rep_govt_end(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    active_effects.remove_by_key(state, REP_GOVT_KEY, owner=pid)


# =========================================================================================
# Search Warrant - a token for the "other" top voter; the elected draws 2; the token holder
# may take a secret objective the owner would discard (T-0198)
# =========================================================================================

# Internal ability of the multi-step take-over: the player whose control token lies on the law
# answers whether they take the card(s) the owner is about to return to the deck.
WARRANT_TAKE_A = "agendas:warrant:pax:take_a"
WARRANT_TAKE_B = "agendas:warrant:pax:take_b"


@on_outcome(_WARRANT, condition=is_elected, variant=PAX, label="Search Warrant")
def warrant_elected(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """The elected player draws the card's secret objectives; the other top voter places a token."""
    official._draw_revealed(  # noqa: SLF001 (the ONE revealed secret draw)
        state, _WARRANT, pid, card_amounts.law_secret_objectives(_registry(), _WARRANT)
    )
    other = agenda_tally.other_top_voter_for(state, pid)
    if other is not None:
        _place_tokens(state, _WARRANT, other)


def _warrant_takers(state: GameState, owner: str) -> list[str]:
    """Token holders in initiative order from the speaker - first refusal to the earliest one."""
    holders = set(law_tokens.holders(state, _WARRANT)) - {owner}
    return [player for player in strategy_phase.speaker_order(state) if player in holders]


def _warrant_returned(picks: list[str], count: int, hand: list[str]) -> list[str]:
    """The objectives the owner returns: the answer first, then the newest hand cards."""
    chosen = picks[:count]
    if len(chosen) < count:
        chosen += [o for o in reversed(hand) if o not in chosen][: count - len(chosen)]
    return chosen


def _warrant_take_effect(state: GameState) -> Any:
    for effect in state.active_effects:
        if effect.key == effect_key(_WARRANT, "pax_take"):
            return effect
    return None


def _warrant_return(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The owner returns excess secret objectives; each token holder may take them instead.

    C_agendas (Search Warrant): "When the owner of this card would discard a secret objective, a
    player whose control token is on this card may take that secret objective instead." The card
    stays in the owner's hand until the token holders answer. ⚠️ ASSUMPTION: with several holders
    they are asked in initiative order from the speaker, first refusal to the earliest; each card
    not taken goes to the next holder, and the rest returns to the deck
    (``secret_objectives.discard_unscored``).
    """
    finish(state, _WARRANT, "return", pid)
    count = secret_objectives.excess(state, pid)
    hand = list(state.players[pid].private.secret_objectives)
    picks = _warrant_returned(
        [str(o) for o in _params(ctx).get("objectives", [])], count, hand
    )
    takers = _warrant_takers(state, pid)
    if not takers or not picks:
        for objective in picks:
            secret_objectives.discard_unscored(state, pid, objective)
        return
    active_effects.add_effect(
        state,
        effect_key(_WARRANT, "pax_take"),
        Duration.PHASE,
        owner=takers[0],
        data={"owner": pid, "holders": takers, "queue": picks},
    )
    fire_followup(state, WARRANT_TAKE_A, takers[0], {"holder": takers[0], "owner": pid})


def _warrant_take_inputs(
    state: GameState, registry: StaticDataRegistry, holder: str, ctx: Mapping[str, Any]
) -> list[Input]:
    effect = _warrant_take_effect(state)
    if effect is None or str(ctx.get("holder") or "") != holder:
        return []
    queue = [str(o) for o in effect.data.get("queue") or []]
    options = []
    for objective in queue:
        definition = objectives.objective_def(registry, objective)
        options.append(_option(objective, getattr(definition, "name", None) or objective))
    if not options:
        return []
    return [
        multi(
            "objectives",
            "Secret objectives to take instead of discarding them",
            options,
            0,
            len(options),
        )
    ]


def _warrant_take(state: GameState, holder: str, ctx: Mapping[str, Any]) -> None:
    """The current holder takes any of the returned objectives; the rest wait for the next."""
    effect = _warrant_take_effect(state)
    if effect is None or str(ctx.get("holder") or "") != holder:
        return
    owner = str(effect.data.get("owner") or "")
    holders = [str(p) for p in effect.data.get("holders") or []]
    queue = [str(o) for o in effect.data.get("queue") or []]
    wanted = {str(o) for o in _params(ctx).get("objectives") or []}
    if not holders or holders[0] != holder:
        return  # this holder's turn has not come yet
    active_effects.remove_effect(state, effect.id)
    if owner not in state.players:
        return
    left: list[str] = []
    taken: list[str] = []
    for objective in queue:
        if objective not in state.players[owner].private.secret_objectives:
            continue  # already scored or handed over inside the same pause
        if objective in wanted:
            secret_objectives.transfer(state, owner, holder, objective)
            taken.append(objective)
        else:
            left.append(objective)
    if taken:
        ability_notes.note(
            state,
            holder,
            covers(_WARRANT),
            f"takes {len(taken)} secret objective(s) the owner would discard",
            victim=owner,
        )
    rest = holders[1:]
    if rest and left:
        active_effects.add_effect(
            state,
            effect_key(_WARRANT, "pax_take"),
            Duration.PHASE,
            owner=rest[0],
            data={"owner": owner, "holders": rest, "queue": left},
        )
        next_ability = WARRANT_TAKE_B if ctx.get("ability") == WARRANT_TAKE_A else WARRANT_TAKE_A
        fire_followup(state, next_ability, rest[0], {"holder": rest[0], "owner": owner})
        return
    for objective in left:
        secret_objectives.discard_unscored(state, owner, objective)


# Two alternating abilities: the same hook cannot be triggered by its own answer (R_abilities
# notes/7), so the next token holder's decision is a separate internal ability.
def _register_warrant_take(ability: str) -> None:
    @on_event(
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        _RULE,
        where={"ability": ability},
        condition=lambda _s, p, c: p == c.get("holder"),
        decide=True,
        inputs=_warrant_take_inputs,
        label="Search Warrant: take the discarded secret objective",
    )
    def warrant_take(state: GameState, holder: str, ctx: Mapping[str, Any]) -> None:
        _warrant_take(state, holder, ctx)


for _warrant_ability in (WARRANT_TAKE_A, WARRANT_TAKE_B):
    _register_warrant_take(_warrant_ability)


# The revealed-secret draw schedules its "return the excess" step; the official hook is off in
# PAX (the card is replaced), so the same official step is re-registered for the Absol version.
on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.AFTER,
    effect_source(_WARRANT, "return"),
    where={"agenda": _WARRANT},
    covers=covers(_WARRANT),
    decide=True,
    inputs=official._return_inputs,  # noqa: SLF001 (shared over-the-limit form)
    variant=PAX,
    label="Search Warrant: return secret objectives over the limit",
)(_warrant_return)


# =========================================================================================
# Shared Research - frontier tokens in anomalies; anomalies ignored; tokens on anomalies
# (PARTIAL: one exploration window / the frontier-token exception)
# =========================================================================================


@register(
    rules_hooks.POINT_MOVEMENT_IGNORE_ANOMALIES,
    agenda_source(_SHARED),
    HookKind.PERMIT,
    covers=covers(_SHARED),
    variant=PAX,
)
def shared_ignore_anomalies(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """During a tactical action the active player waives anomalies with NO frontier token.

    C_agendas: "The active player decides during their own tactical action whether an anomaly
    affects their movement, and an anomaly that contains a frontier token still does." The
    decision is the player's route (as with Nav Suite); ``ctx["position"]`` names the system
    being crossed, and a route-level question (no position) answers for the whole waiver.
    """
    if not (
        _law_for(state, _SHARED)
        and state.tactical_step is not None
        and state.active_player_id == player_id
    ):
        return False
    position = str(ctx.get("position") or "")
    if not position:
        return True
    system = state.systems.get(position)
    return system is not None and not system.frontier_token


def _shared_frontier_targets(state: GameState, top: str) -> list[str]:
    """Frontier tokens in anomaly systems holding the top "For" voter's ships."""
    grid = board_graph.bound_grid()
    if grid is None:
        return []
    return [
        position
        for position in sorted(state.systems)
        if state.systems[position].frontier_token
        and grid.anomalies_at(position)
        and exploration_frontier.can_explore_frontier(state, top, position)
    ]


@on_outcome(_SHARED, outcome="for", once=True, variant=PAX, label="Shared Research")
def shared_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter may explore ANY frontier token in an anomaly system holding ships."""
    top = agenda_tally.top_voter(state, "for")
    if top is None:
        return
    targets = _shared_frontier_targets(state, top)
    if not targets:
        return
    fire_followup(state, SHARED_EXPLORE, top, {"player": top, "positions": targets})


def _shared_explore_inputs(
    state: GameState, registry: StaticDataRegistry, _pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    options = [
        _option(
            position,
            f"Frontier token in {_system_label(registry, state.systems[position])}",
        )
        for position in (str(p) for p in ctx.get("positions") or [])
        if position in state.systems
    ]
    if not options:
        return []
    return [multi("positions", "Frontier tokens to explore (any number)", options, 0, len(options))]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": SHARED_EXPLORE},
    condition=lambda _s, p, c: p == c.get("player"),
    decide=True,
    inputs=_shared_explore_inputs,
    label="Shared Research: frontier tokens to explore",
)
def shared_explore(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Explores the chosen frontier tokens one after another (the central exploration queue)."""
    positions = [str(p) for p in _params(ctx).get("positions") or []]
    if not positions:
        return
    exploration.queue_frontiers(state, _registry(), pid, positions)
    ability_notes.note(
        state,
        pid,
        covers(_SHARED),
        f"explores {len(positions)} frontier token(s) in anomaly systems",
    )


def _shared_givers(state: GameState) -> list[str]:
    abstained = set(state.agenda.abstained if state.agenda is not None else [])
    against = set(agenda_phase.voters_for(state, "against"))
    return [
        player
        for player in strategy_phase.speaker_order(state)
        if (player in against or player in abstained)
        and command_tokens.reinforcements(state, player) > 0
    ]


def _anomaly_positions(state: GameState) -> list[str]:
    grid = board_graph.bound_grid()
    if grid is None:
        return []
    return sorted(position for position in state.systems if grid.anomalies_at(position))


def _shared_place_inputs(
    state: GameState, registry: StaticDataRegistry, _pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    options = [
        _option(position, f"Anomaly system {position}")
        for position in _anomaly_positions(state)
    ]
    if not options:
        return []
    return [_choice("position", "Anomaly system for the command token", options)]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": SHARED_PLACE},
    condition=lambda s, p, c: p == c.get("player")
    and bool(_anomaly_positions(s))
    and command_tokens.reinforcements(s, str(c.get("giver") or p)) > 0,
    decide=True,
    inputs=_shared_place_inputs,
    label="Shared Research: place a command token in an anomaly",
)
def shared_place(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Places the token taken from ``giver`` in an anomaly system the top "For" voter chose."""
    position = str(_params(ctx).get("position") or "")
    giver = str(ctx.get("giver") or "")
    if position not in _anomaly_positions(state) or giver not in state.players:
        raise ValueError("Choose an anomaly system ('position').")
    command_tokens.place_on_board_from_reinforcements(state, state.systems[position], giver)


@on_outcome(_SHARED, outcome="against", once=True, variant=PAX, label="Shared Research")
def shared_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter takes 1 token from each "Against"/abstaining player and places them."""
    top = agenda_tally.top_voter(state, "for")
    if top is None:
        return
    if not _anomaly_positions(state):
        return
    # One placement per giver, fired side by side (a nested fire of the resolving hook is skipped).
    for giver in _shared_givers(state):
        fire_followup(state, SHARED_PLACE, top, {"player": top, "giver": giver})




# =========================================================================================
# Term Limits - control tokens lock the speaker token; Against: cards and notes
# =========================================================================================


def _limits_all_players(state: GameState) -> bool:
    return set(law_tokens.holders(state, "absol_limits")) >= set(state.players)


def _limits_claim(state: GameState, player_id: str) -> None:
    """Places 1 token on the law; once every player has one, all of them are removed."""
    law_tokens.place(state, "absol_limits", player_id, 1)
    ability_notes.note(
        state, player_id, covers("absol_limits"), "places a control token on Term Limits"
    )
    if _limits_all_players(state):
        law_tokens.clear(state, "absol_limits")
        ability_notes.note(
            state,
            player_id,
            covers("absol_limits"),
            "Term Limits holds every player's token: all removed",
        )


@on_outcome("absol_limits", outcome="for", once=True, variant=PAX, label="Term Limits")
def limits_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    speaker = agenda_phase.agenda_speaker(state)
    if speaker in state.players:
        _limits_claim(state, speaker)


@on_event(
    GameEvent.SPEAKER_CHANGED,
    Moment.AFTER,
    agenda_source("absol_limits"),
    condition=lambda s, p, c: _law_for(s, "absol_limits")
    and c.get("subject") == p
    and p in s.players,
    covers=covers("absol_limits"),
    variant=PAX,
    label="Term Limits: the new speaker places a token",
)
def limits_speaker_changed(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    _limits_claim(state, pid)


@register(
    rules_hooks.POINT_CANNOT_TAKE_SPEAKER,
    agenda_source("absol_limits"),
    HookKind.FORBID,
    covers=covers("absol_limits"),
    variant=PAX,
)
def limits_block_speaker(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
    if not _law_for(state, "absol_limits"):
        return set()
    if law_tokens.count(state, "absol_limits", player_id) > 0:
        return {"Term Limits: your control token is on the law, so you cannot take the speaker."}
    return set()


@on_outcome("absol_limits", outcome="against", once=True, variant=PAX, label="Term Limits")
def limits_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "Against" draws; Politics is exhausted; voters give notes to "For" voters."""
    top = agenda_tally.top_voter(state, "against")
    if top is not None:
        from src.core import card_draw

        card_draw.draw_action_cards(
            state, top, card_amounts.law_draw_amount(_registry(), "absol_limits")
        )
    _exhaust_politics(state)
    receivers = [
        player for player in agenda_phase.voters_for(state, "for") if player in state.players
    ]
    if not receivers:
        return
    abstained = set(state.agenda.abstained if state.agenda is not None else [])
    against = set(agenda_phase.voters_for(state, "against"))
    for giver in strategy_phase.speaker_order(state):
        if giver not in against and giver not in abstained:
            continue
        if not any(promissory_notes.giveable(state, giver, r) for r in receivers):
            continue
        fire_followup(state, LIMITS_NOTE, giver, {"giver": giver, "receivers": receivers})


def _limits_note_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[Input]:
    receivers = [str(p) for p in ctx.get("receivers") or [] if str(p) in state.players]
    options: list[dict[str, Any]] = []
    for receiver in receivers:
        for note in promissory_notes.giveable(state, player_id, receiver):
            options.append(
                _option(
                    f"{receiver}|{note}",
                    f"{note} -> {_player_label(state, registry, receiver)}",
                )
            )
    if not options:
        return []
    return [_choice("gift", "Promissory note and the player who voted For", options)]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": LIMITS_NOTE},
    condition=lambda _s, p, c: p == c.get("giver"),
    decide=True,
    inputs=_limits_note_inputs,
    label="Term Limits: give a note to a player who voted For",
)
def limits_note(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    gift = str(_params(ctx).get("gift") or "")
    receiver, _, note = gift.partition("|")
    if receiver not in state.players or not note:
        raise ValueError("Choose a note and a receiver ('gift').")
    promissory_notes.transfer(state, pid, receiver, note)
