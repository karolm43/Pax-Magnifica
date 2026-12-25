"""PAX (Absol) agendas - batch 4: the heavy cards (R67 §67.8, T-0126).

The last slice of the Absol agenda deck. Every card replaces an official namesake in place - its
official hook is off and this module registers the Absol text as ``variant=absol`` (R67 §67.8
point 7) - or is an Absol-only card under its own id. An official game never sees these
registrations.

Cards: Anti-Intellectual Revolution (``revolution``), Affirmation of Divine Right
(``absol_affirmation``), Discretionary Spending (``absol_spending``), Emergency Session
(``absol_emergency1..4``, rule in ``core.agenda_phase``), Hyperlane Development Program
(``absol_hyperlane``), Pax Magnifica, Bellum Gloriosum (``absol_pax``), Preservation of
Historical Sites (``absol_sites``), Homeland Defense Act (``defense_act``), Rearmament
Agreement (``rearmament``).

Card texts: the Absol agenda cards (registry catalog). Sources: ``docs/rules/R51.md`` §51.11,
``docs/rules/R67.md`` §67.8, rulings ``C_agendas.md``. Clauses this batch does not automate are
declared with ``rules_hooks.declare_partial`` and explained in R51 §51.11 and the ticket.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from src.core import (
    ability_notes,
    active_effects,
    agenda_phase,
    agenda_tally,
    board_reinforcements,
    card_amounts,
    card_draw,
    command_tokens,
    destruction,
    economy,
    exhaust,
    exploration,
    exploration_frontier,
    fleet_pool,
    objectives,
    planet_stats,
    production,
    promissory_notes,
    research_offer,
    rules_hooks,
    technology,
    unit_ops,
    variants,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import ActiveEffect, GameState, ProductionGrant
from src.core.hex_grid import HexGrid
from src.core.hooks import agendas_directives as official
from src.core.hooks.action_card_inputs import (
    Input,
    _choice,
    _option,
    _planet_label,
    _player_label,
    _system_label,
)
from src.core.hooks.agendas_common import (
    GROUND_FORCES,
    agenda_source,
    chosen_units,
    covers,
    destroy_ground,
    destroyed_group,
    int_map,
    lose_points,
    on_outcome,
    unit_instances,
    unit_options,
)
from src.core.hooks.card_helpers import controlled, place_from_reinforcements, system_of_planet
from src.core.offer_inputs import choice, multi, when_in, when_not_in
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, on_event, register
from src.core.ship_roles import ground_types
from src.core.strategy_cards.common import structure_problem
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

PAX = variants.ABSOL

# The rule source of the internal follow-up decisions (owned by every player; the condition on
# each hook names who answers). These events are never fired by an official card.
_RULE = rules_hooks.declare_rule_source("agendas:pax:batch4")

_REVOLUTION = "revolution"
_AFFIRMATION = "absol_affirmation"
_SPENDING = "absol_spending"
_HYPERLANE = "absol_hyperlane"
_PAX = "absol_pax"
_SITES = "absol_sites"
_DEFENSE = "defense_act"
_REARMAMENT = "rearmament"

# The four deck entries of Emergency Session (R67 67.2). The rule is in ``core.agenda_phase``
# (an "Agenda Phase" card: common play area, no vote, 1 additional agenda); these declarations
# only make the four component ids count as coded (R67 §67.8).
_EMERGENCIES = ("absol_emergency1", "absol_emergency2", "absol_emergency3", "absol_emergency4")

# Internal abilities of the multi-step cards.
_GIVE_CEASEFIRE = "agendas:pax:pax:ceasefire"
_AFFIRMATION_NOTE = "agendas:affirmation:note"
_PAX_PROD_A = "agendas:pax:production_a"
_PAX_PROD_B = "agendas:pax:production_b"
_MENU_A = "agendas:spending:menu_a"
_MENU_B = "agendas:spending:menu_b"

# Effect keys of the multi-step chains (deferred state of a card).
_CEASEFIRE_KEY = "agendas:absol_pax:ceasefire"
_PAX_PROD_KEY = "agendas:absol_pax:production"
_SPENDING_MENU_KEY = "agendas:absol_spending:menu"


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


# The "most votes" reads of the cards (R67 67.7, M1). Only these cards ask the speaker to break a
# tie; an official game and every other card stay silent.
agenda_tally.declare_top_voter(
    _REVOLUTION,
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    _SPENDING,
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    _HYPERLANE,
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    _PAX,
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    _SITES,
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)
agenda_tally.declare_top_voter(
    _DEFENSE, [agenda_tally.TopVoterQuery("for", applies=_only_for)], variant=PAX
)
agenda_tally.declare_top_voter(
    _REARMAMENT,
    [
        agenda_tally.TopVoterQuery("for", applies=_only_for),
        agenda_tally.TopVoterQuery("against", applies=_only_against),
    ],
    variant=PAX,
)


# --- Small helpers -----------------------------------------------------------------------------


def _voted(state: GameState, outcome: str) -> list[str]:
    return agenda_phase.voters_for(state, outcome)


def _abstainers(state: GameState) -> list[str]:
    agenda = state.agenda
    if agenda is None:
        return []
    return [pid for pid in agenda.abstained if pid in state.players]


def _voted_for_or_abstained(state: GameState, pid: str) -> bool:
    return pid in _voted(state, "for") or pid in _abstainers(state)


def _voted_against_or_abstained(state: GameState, pid: str) -> bool:
    return pid in _voted(state, "against") or pid in _abstainers(state)


def _vote_order(state: GameState) -> list[str]:
    """Players in this agenda's voting order (the card texts say "in voting order")."""
    agenda = state.agenda
    order = agenda.vote_order if agenda is not None and agenda.vote_order else []
    return [pid for pid in (order or list(state.players)) if pid in state.players]


def _initiative(registry: StaticDataRegistry, name: str) -> int | None:
    for card in registry.strategy_card_set():
        if str(card.name or "").strip().lower() == name.strip().lower():
            return int(card.initiative)
    return None


def _exhaust_by_name(state: GameState, name: str) -> None:
    initiative = _initiative(_registry(), name)
    if initiative is not None:
        exhaust.exhaust_strategy_card_by_initiative(state, initiative)


def _note(state: GameState, player_id: str, card: str, detail: str, **kw: Any) -> None:
    ability_notes.note(state, player_id, covers(card), detail, **kw)


def _gain_tokens(state: GameState, player_id: str, pool: str, amount: int) -> int:
    """Moves up to ``amount`` tokens from reinforcements into ``pool``; returns the moved count."""
    moved = min(amount, command_tokens.reinforcements(state, player_id))
    if moved > 0:
        command_tokens.gain_from_reinforcements(state, player_id, {pool: moved})
    return moved


def _empty_system(registry: StaticDataRegistry, state: GameState, position: str) -> bool:
    """A system with no planets and no anomaly (Hyperlane Development Program, card text)."""
    system = state.systems.get(position)
    if system is None:
        return False
    tile = registry.systems.get(system.system_id)
    if tile is None:
        return False
    return not tile.planets and not tile.anomalies


def _tech_label(registry: StaticDataRegistry, tech_id: str) -> str:
    tech = registry.technologies.get(tech_id)
    name = tech.name if tech is not None else tech_id
    count = _prerequisites(registry, tech_id)
    return f"{name} ({count} prerequisite{'s' if count != 1 else ''})"


def _prerequisites(registry: StaticDataRegistry, tech_id: str) -> int:
    tech = registry.technologies.get(tech_id)
    return sum(technology.prerequisites(tech).values()) if tech is not None else 0


# =========================================================================================
# Emergency Session - the rule lives in ``core.agenda_phase`` (M6)
# =========================================================================================

rules_hooks.declare_core_rule(*(f"agendas:{card}" for card in _EMERGENCIES), variant=PAX)

# Covert Legislation keeps the official hidden draw (``inherit_official``) and adds one sentence:
# "If it is Emergency Session, it is played as normal and the speaker draws the next card." That
# delta is the rule in ``core.agenda_phase`` (a hidden Emergency Session is placed, or discarded
# under an Executive Order, and the speaker draws again, still hidden), so the card registers it
# as a core rule of the PAX version (R51 §51.11, T-0191).
rules_hooks.declare_core_rule(covers("covert"), variant=PAX)


# =========================================================================================
# Anti-Intellectual Revolution - return a technology, double prerequisites; Against: destroy
# units worth 6 resources (PARTIAL: doubling the prerequisites needs the research gate)
# =========================================================================================


def _returns_tech(state: GameState, registry: StaticDataRegistry, pid: str) -> list[str]:
    """Owned technologies with the most prerequisites (the card's candidates)."""
    owned = list(state.players[pid].technologies)
    if not owned:
        return []
    best = max(_prerequisites(registry, tech) for tech in owned)
    return [tech for tech in owned if _prerequisites(registry, tech) == best]


def _revolution_for_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if pid not in state.players or not _voted_for_or_abstained(state, pid):
        return []
    candidates = _returns_tech(state, registry, pid)
    if len(candidates) <= 1:
        return []
    options = [_option(tech, _tech_label(registry, tech)) for tech in candidates]
    return [_choice("tech", "Technology to return to your technology deck", options)]


@on_outcome(
    _REVOLUTION,
    outcome="for",
    decide=True,
    inputs=_revolution_for_inputs,
    condition=lambda s, p, _c: _voted_for_or_abstained(s, p),
    variant=PAX,
    label="Anti-Intellectual Revolution",
)
def revolution_for(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Each "For" voter / abstainer returns 1 of the technologies with the most prerequisites."""
    registry = _registry()
    candidates = _returns_tech(state, registry, pid)
    if not candidates:
        return
    chosen = str(_params(ctx).get("tech") or "")
    if chosen not in candidates:
        chosen = candidates[0]
    technology.return_technology(state, pid, chosen)
    _note(state, pid, _REVOLUTION, "returns a technology to their technology deck")


def _units_cost(state: GameState, pid: str, units: list[tuple[str, str, str]]) -> float:
    registry = _registry()
    return sum(fleet_pool.unit_cost(state, registry, pid, unit[2]) for unit in units)


def _revolution_threshold() -> int:
    return card_amounts.law_revolution_units(_registry(), _REVOLUTION)


def _revolution_against_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if pid not in state.players or not _voted_against_or_abstained(state, pid):
        return []
    units = unit_instances(state, pid)
    threshold = _revolution_threshold()
    if not units or _units_cost(state, pid, units) < threshold:
        return []
    options = unit_options(state, registry, units, pid)
    return [
        multi(
            "units",
            f"Units to destroy (combined cost at least {threshold} resources)",
            options, 1, len(options),
            hint=f"Pick any units; the engine adds the cheapest ones until {threshold} "
                 "resources are gone.",
        )
    ]


def _destroy_to_worth_six(state: GameState, pid: str, ctx: Mapping[str, Any]) -> float:
    """Destroy the picked units, then the cheapest remaining ones until the card's value."""
    units = unit_instances(state, pid)
    if not units:
        return 0.0
    threshold = _revolution_threshold()
    ordered = sorted(units, key=lambda unit: (fleet_pool.unit_cost(state, _registry(), pid,
                                                                   unit[2]), unit))
    picks = chosen_units(_params(ctx), units, 0)
    total = sum(fleet_pool.unit_cost(state, _registry(), pid, pick[2]) for pick in picks)
    if total < threshold:
        rest = [unit for unit in ordered if unit not in picks]
        for unit in rest:
            if total >= threshold:
                break
            picks.append(unit)
            total += fleet_pool.unit_cost(state, _registry(), pid, unit[2])
    if total < threshold:
        picks = list(units)  # cannot reach the value: everything goes
        total = _units_cost(state, pid, units)
    _worth_six_run(state, {"player": pid, "picks": [[*pick] for pick in picks]})
    return total


_WORTH_SIX_TAG = "agenda_pax_worth_six"
_WORTH_SIX_EFFECT = "agenda:absol:revolution"


def _worth_six_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Destroys the picked units; ground forces on a planet ask X-89 first (T-0239).

    A pause stores the remaining planet groups in ``resume``; the continuation re-enters here
    and notes the loss once, after every group is done. X-89 REPLACES the destruction, so the
    card does not pick again to reach its value (user 2026-12-08) - the note states the units and
    the value that really left the board.
    """
    plan = dict(resume)
    player = str(plan.get("player") or "")
    groups = plan.get("groups")
    direct: list[dict[str, Any]]
    if groups is None:
        ground = ground_types(state, player)
        grouped: dict[tuple[str, str], dict[str, int]] = {}
        removed: dict[tuple[str, str, str], int] = {}
        for position, zone, base_type in (
            (str(p), str(z), str(b)) for p, z, b in plan.get("picks") or []
        ):
            if (zone != "space" and base_type in ground) or (
                zone == "space" and is_space_unit(base_type)
            ):
                counts = grouped.setdefault((position, zone), {})
                counts[base_type] = counts.get(base_type, 0) + 1
            else:
                key = (position, zone, base_type)
                removed[key] = removed.get(key, 0) + 1
        for (position, zone, base_type), count in sorted(removed.items()):
            system = state.systems.get(position)
            if system is not None:
                unit_ops.remove_units(state, system, zone, player, base_type, count,
                                      UnitCause.DESTROYED)
        groups = [
            {
                "position": position,
                "zone": zone,
                "counts": counts,
                "ships": zone == "space",
                "before": {
                    base_type: unit_ops.count_in_zone(
                        state.systems.get(position), zone, player, base_type
                    )
                    for base_type in counts
                },
            }
            for (position, zone), counts in sorted(grouped.items())
        ]
        direct = [
            {"base_type": base_type, "count": count}
            for (_position, _zone, base_type), count in sorted(removed.items())
        ]
    else:
        direct = [dict(item) for item in plan.get("direct") or ()]
    todo: list[dict[str, Any]] = [
        {"position": str(item.get("position") or ""),
         "zone": str(item.get("zone") or ""),
         "counts": int_map(item.get("counts")),
         "ships": bool(item.get("ships")),
         "before": int_map(item.get("before"))}
        for item in groups
    ]
    index = int(plan.get("index") or 0)
    if plan.get("paused"):
        index += 1  # the paused planet's removal was applied before this continuation
    for spot in range(index, len(todo)):
        entry = todo[spot]
        step = {
            "tag": _WORTH_SIX_TAG,
            "player": player,
            "groups": [dict(item) for item in todo],
            "direct": direct,
            "index": spot,
            "paused": True,
        }
        if entry.get("ships"):
            if destruction.destroy(
                state,
                str(entry.get("position") or ""),
                "space",
                player,
                int_map(entry.get("counts")),
                ships=True,
                resume=step,
                queue=True,
                effect=_WORTH_SIX_EFFECT,
            ):
                return True
        elif destroy_ground(
            state,
            str(entry.get("position") or ""),
            str(entry.get("zone") or ""),
            player,
            int_map(entry.get("counts")),
            resume=step,
            queue=True,
            effect=_WORTH_SIX_EFFECT,
        ):
            return True
    registry = _registry()
    units = 0
    value = 0.0
    lost_units: dict[str, int] = {}
    for item in direct:
        count = int(item.get("count") or 0)
        base_type = str(item.get("base_type") or "")
        units += count
        value += count * fleet_pool.unit_cost(state, registry, player, base_type)
        lost_units[base_type] = lost_units.get(base_type, 0) + count
    for entry in todo:
        lost = destroyed_group(
            state,
            str(entry.get("position") or ""),
            str(entry.get("zone") or ""),
            player,
            int_map(entry.get("before")),
        )
        for base_type, count in lost.items():
            units += count
            value += count * fleet_pool.unit_cost(state, registry, player, base_type)
            lost_units[base_type] = lost_units.get(base_type, 0) + count
    _note(state, player, _REVOLUTION,
          f"destroys {units} unit(s) worth {value:g} resources",
          lost=lost_units, victim=player)
    return False


@destruction.register_continuation(_WORTH_SIX_TAG)
def _continue_worth_six(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes the Absol Anti-Intellectual Revolution losses (T-0239)."""
    _worth_six_run(state, resume)
    return state


@on_outcome(
    _REVOLUTION,
    outcome="against",
    once=True,
    variant=PAX,
    label="Anti-Intellectual Revolution",
)
def revolution_against_exhaust(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Against: exhaust the Technology strategy card (once, not per player)."""
    _exhaust_by_name(state, "Technology")


@on_outcome(
    _REVOLUTION,
    outcome="against",
    decide=True,
    inputs=_revolution_against_inputs,
    condition=lambda s, p, _c: _voted_against_or_abstained(s, p),
    variant=PAX,
    label="Anti-Intellectual Revolution",
)
def revolution_against(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Each "Against" voter / abstainer destroys units worth 6+ resources."""
    _destroy_to_worth_six(state, pid, ctx)


@register(
    rules_hooks.POINT_TECHNOLOGY_PREREQUISITE_MULTIPLIER,
    agenda_source(_REVOLUTION),
    HookKind.MODIFY,
    covers=covers(_REVOLUTION),
    variant=PAX,
)
def revolution_double_prerequisites(
    state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> int:
    """"Double the prerequisites on all technologies" while the For law is in play."""
    return 1 if _law_for(state, _REVOLUTION) else 0


# =========================================================================================
# Affirmation of Divine Right - Mecatol notes each strategy phase; Against keeps the card with
# the Custodians token (PARTIAL: legendary Mecatol / Imperial VP need base-rule hooks)
# =========================================================================================


def _mecatol_controller(state: GameState) -> str | None:
    from src.core.strategy_cards import imperial

    return next(
        (pid for pid in state.players if imperial.controls_mecatol(state, pid)), None
    )


def _custodians_scorer(state: GameState) -> str | None:
    from src.core import custodians

    scorers = state.objectives.scored.get(custodians.SCORE_KEY) or []
    return scorers[-1] if scorers else None


@on_outcome(_AFFIRMATION, outcome="for", once=True, variant=PAX, label=_AFFIRMATION)
def affirmation_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Nothing at resolution: the note hand-over happens at the end of every strategy phase."""
    if state.speaker_id:
        _note(state, state.speaker_id, _AFFIRMATION, "Mecatol Rex is a legendary planet")


@on_event(
    GameEvent.PHASE,
    Moment.END,
    agenda_source(_AFFIRMATION),
    where={"phase": "strategy"},
    condition=lambda s, p, _c: _law_for(s, _AFFIRMATION) and p == _mecatol_controller(s),
    variant=PAX,
    covers=covers(_AFFIRMATION),
    label=_AFFIRMATION,
)
def affirmation_strategy_end(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """Every other player gives the Mecatol Rex controller 1 promissory note, if able."""
    from src.core import triggers

    for giver in list(state.players):
        if giver == pid or not promissory_notes.giveable(state, giver, pid):
            continue
        triggers.fire(
            state,
            GameEvent.FACTION_ABILITY_USED,
            Moment.AFTER,
            subject=giver,
            ctx={
                "ability": _AFFIRMATION_NOTE, "giver": giver, "receiver": pid,
                "card": _AFFIRMATION,
            },
        )


def _affirmation_note_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    receiver = str(ctx.get("receiver") or "")
    if pid not in state.players or receiver not in state.players:
        return agenda_tally.no_note_inputs()
    return agenda_tally.note_choice(state, registry, pid, receiver) or agenda_tally.no_note_inputs()


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _AFFIRMATION_NOTE},
    condition=lambda _s, p, c: p == c.get("giver"),
    decide=True,
    inputs=_affirmation_note_inputs,
    label="Affirmation of Divine Right: give a promissory note",
)
def affirmation_note(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The giver picks the note handed to the Mecatol Rex controller."""
    receiver = str(ctx.get("receiver") or "")
    note = str(_params(ctx).get("note") or "")
    if receiver not in state.players:
        return
    if note not in promissory_notes.giveable(state, pid, receiver):
        return
    promissory_notes.transfer(state, pid, receiver, note)
    _note(state, pid, _AFFIRMATION, "gives a promissory note", victim=receiver)


@on_outcome(_AFFIRMATION, outcome="against", once=True, variant=PAX, label=_AFFIRMATION)
def affirmation_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The card stays with the laws and holds the Custodians token; its holder loses 1 VP."""
    from src.core import objective_events

    _exhaust_by_name(state, "Imperial")
    state.decks.agenda_laws[_AFFIRMATION] = "against"
    card_draw.take_agenda_from_discard(state, _AFFIRMATION)
    objective_events.on_laws_changed(state)  # the law really is in play now (Dictate Policy)
    holder = _custodians_scorer(state)
    if holder is not None:
        lose_points(state, holder, 1, source=covers(_AFFIRMATION))
        _note(state, holder, _AFFIRMATION, "loses 1 victory point (Custodians token)",
              victim=holder)


@on_event(
    GameEvent.LAW_DISCARDED,
    Moment.WHEN,
    agenda_source(_AFFIRMATION),
    where={"law": _AFFIRMATION},
    condition=lambda s, p, _c: p == s.speaker_id,
    variant=PAX,
    covers=covers(_AFFIRMATION),
    label=_AFFIRMATION,
)
def affirmation_discarded(state: GameState, _pid: str, ctx: Mapping[str, Any]) -> None:
    """The law leaves play: the Mecatol Rex controller gains the Custodians token and 1 VP."""
    if ctx.get("outcome") != "against":
        return  # only the "Against" branch carried the token
    owner = _mecatol_controller(state)
    if owner is None:
        return
    state.custodians_removed = False  # the token is back on Mecatol Rex
    objectives.award_points(state, owner, 1, source=covers(_AFFIRMATION))
    _note(state, owner, _AFFIRMATION, "gains the Custodians token and 1 victory point")


@register(
    rules_hooks.POINT_IMPERIAL_MECATOL_VP,
    agenda_source(_AFFIRMATION),
    HookKind.FORBID,
    covers=covers(_AFFIRMATION),
    variant=PAX,
)
def affirmation_blocks_imperial_vp(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> set[str]:
    """While the law is in play with the Custodians token, no Imperial VP for Mecatol Rex."""
    if _law(state, _AFFIRMATION) != "against":
        return set()
    from src.core.strategy_cards import imperial

    return {"imperial"} if imperial.controls_mecatol(state, player_id) else set()


@register(
    rules_hooks.POINT_PLANET_LEGENDARY,
    agenda_source(_AFFIRMATION),
    HookKind.PERMIT,
    covers=covers(_AFFIRMATION),
    variant=PAX,
)
def affirmation_mecatol_legendary(
    state: GameState, _player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """"Mecatol Rex is a legendary planet" while the law's For is in play."""
    if not _law_for(state, _AFFIRMATION):
        return False
    from src.core.legendary_planets import MECATOL_PLANETS

    planet_id = str(ctx.get("planet") or "")
    planet = _registry().planets.get(planet_id)
    name = (planet.name or "").strip().lower() if planet is not None else ""
    return planet_id in MECATOL_PLANETS or name == "mecatol rex"


# =========================================================================================
# Discretionary Spending - trade goods per planet, top voter replenishes; the paid menu
# =========================================================================================

# The paid menu of the For clause: one purchase per decision, again and again in voting order.
_SPENDING_MENU_KEY = "agendas:absol_spending:menu"
_MENU_A = "agendas:spending:menu_a"
_MENU_B = "agendas:spending:menu_b"
# Internal follow-up fired once the whole spending chain has closed, for every player who used
# a PRODUCTION purchase during the agenda: Agency Supply Network may only be offered then, for
# a unit that did not produce during the agenda (C_agendas discretionary-spending/2).
SPENDING_ASN_AFTER = "agendas:spending:asn_after"


def _chain(state: GameState, key: str) -> ActiveEffect | None:
    owner = next(iter(state.players), "")
    if not owner:
        return None
    return next(iter(active_effects.effects_for(state, owner, key)), None)


def _chain_current(state: GameState, key: str) -> str | None:
    effect = _chain(state, key)
    if effect is None:
        return None
    order = [str(pid) for pid in effect.data.get("order") or []]
    index = int(effect.data.get("index") or 0)
    return order[index] if index < len(order) else None


def discretionary_chain_open(state: GameState) -> bool:
    """True while the Discretionary Spending menu chain is still open (any player to move).

    Public for the Agency Supply Network hook (``hooks/factions/keleres.py``): during the
    agenda ASN must wait until every purchase is finished (C_agendas
    discretionary-spending/2), so its ``PRODUCTION_USED`` offer is suppressed while this
    holds and re-offered once the chain closes (``SPENDING_ASN_AFTER``).
    """
    return _chain(state, _SPENDING_MENU_KEY) is not None


def _fire_chain(state: GameState, ability: str, pid: str) -> None:
    from src.core import triggers

    triggers.fire(
        state,
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        subject=pid,
        ctx={"ability": ability, "player": pid},
    )


def _chain_used(effect: ActiveEffect, pid: str) -> set[str]:
    return {str(key) for key in (effect.data.get("used") or {}).get(pid) or []}


def _store_used(effect: ActiveEffect, pid: str, used: set[str]) -> None:
    data = dict(effect.data.get("used") or {})
    data[pid] = sorted(used)
    effect.data["used"] = data


def _menu_systems(state: GameState, pid: str) -> list[str]:
    registry = _registry()
    return [
        position
        for position in sorted(state.systems)
        if production.producers(state, registry, pid, position)
    ]


def _researchable_techs(
    state: GameState,
    registry: StaticDataRegistry,
    pid: str,
    *,
    color: str | None = None,
) -> list[str]:
    """Technologies a game effect may instruct ``pid`` to research now (R_technology 58)."""
    found: list[str] = []
    for tech in technology.researchable_techs(state, registry, pid):
        if color is not None and technology.tech_color(tech) != color:
            continue
        try:
            technology.plan_research(state, registry, pid, tech.id, [])
        except ValueError:
            continue
        found.append(tech.id)
    return sorted(found)


def _skip_options(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> list[dict[str, Any]]:
    return [
        _option(value, label)
        for value, label in technology.skip_choices(state, registry, pid)
    ]


def _research_candidates(
    state: GameState, registry: StaticDataRegistry, pid: str, *, color: str | None = None
) -> list[str]:
    """The form's technologies: researchable now, plus (with skips) the rest of the pool."""
    ready = _researchable_techs(state, registry, pid, color=color)
    if not _skip_options(state, registry, pid):
        return ready
    extra = [
        tech_id
        for tech_id, tech in technology.tech_pool(state, registry, pid).items()
        if tech_id not in state.players[pid].technologies
        and tech_id not in ready
        and (color is None or technology.tech_color(tech) == color)
    ]
    return sorted([*ready, *extra])


def _menu_techs(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> list[str]:
    return _research_candidates(state, registry, pid)


def _menu_structure_planets(state: GameState, pid: str, used: set[str]) -> list[str]:
    return [
        planet
        for planet in controlled(state, pid)
        if not planet_stats.is_demilitarized(state, planet)
        and f"planet:{planet}" not in used
    ]


def _menu_explore_targets(
    state: GameState, registry: StaticDataRegistry, pid: str, used: set[str]
) -> list[str]:
    targets = [
        f"planet:{planet}"
        for planet in controlled(state, pid)
        if exploration.explorable(registry, planet, state)
        and f"planet:{planet}" not in used
    ]
    for position in sorted(state.systems):
        if f"frontier:{position}" in used:
            continue
        if exploration_frontier.can_explore_frontier(state, pid, position):
            targets.append(f"frontier:{position}")
    return targets


def _menu_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    effect = _chain(state, _SPENDING_MENU_KEY)
    if effect is None or _chain_current(state, _SPENDING_MENU_KEY) != pid:
        return []
    if pid not in state.players:
        return []
    costs = card_amounts.law_spending_menu(registry, _SPENDING)
    tg = state.players[pid].trade_goods
    used = _chain_used(effect, pid)
    systems = [p for p in _menu_systems(state, pid) if f"system:{p}" not in used]
    techs = _menu_techs(state, registry, pid)
    planets = _menu_structure_planets(state, pid, used)
    targets = _menu_explore_targets(state, registry, pid, used)
    options = [_option("done", "Done")]
    if systems:
        options.append(
            _option("production", "Use the PRODUCTION ability of your units in a system")
        )
    max_techs = min(costs["max_techs"], len(techs), tg // costs["tech_cost"])
    if max_techs > 0:
        options.append(
            _option("research", f"Research up to {max_techs} technologies "
                                f"({costs['tech_cost']} TG each)")
        )
    if tg >= costs["structure_cost"] and planets:
        options.append(
            _option("structure", f"Place 1 structure ({costs['structure_cost']} TG)")
        )
    if tg >= costs["card_cost"] and state.decks.action_card_deck:
        options.append(_option("card", f"Draw 1 action card ({costs['card_cost']} TG)"))
    if tg >= costs["explore_cost"] and targets:
        options.append(_option("explore", f"Explore ({costs['explore_cost']} TG)"))
    inputs = [_choice("item", "Discretionary Spending: spend trade goods", options)]
    if max_techs > 0 and technology.research_replaced(state, pid):
        inputs.append(
            research_offer.replaced_researches_input(
                state, registry, pid, minimum=1, maximum=max_techs,
                when=when_in("item", "research"),
            )
        )
    elif max_techs > 0:
        inputs.append(
            multi(
                "techs",
                "Technologies to research",
                [_option(tech, _tech_label(registry, tech)) for tech in techs],
                1,
                max_techs,
                when=when_in("item", "research"),
            )
        )
        skips = _skip_options(state, registry, pid)
        if skips:
            inputs.append(
                multi(
                    "skips", "Exhaust to ignore prerequisites (optional)", skips, 0,
                    len(skips),
                    when=when_in("item", "research"),
                    hint="A planet with a technology specialty ignores 1 prerequisite.",
                )
            )
    if tg >= costs["structure_cost"] and planets:
        inputs.append(
            choice(
                "structure", "Structure to place",
                [_option("pds", "PDS"), _option("spacedock", "Space dock")],
                when=when_in("item", "structure"),
            )
        )
        inputs.append(
            choice(
                "structure_planet", "Planet for the structure",
                [_option(p, _planet_label(state, registry, p)) for p in planets],
                when=when_in("item", "structure"),
            )
        )
    if tg >= costs["explore_cost"] and targets:
        inputs.append(
            choice(
                "explore_target", "Planet or frontier token to explore",
                [_option(target, target) for target in targets],
                when=when_in("item", "explore"),
            )
        )
    if systems:
        inputs.append(
            choice(
                "production_position", "System for the production",
                [_option(p, _system_label(registry, state.systems[p])) for p in systems],
                when=when_in("item", "production"),
            )
        )
    return inputs


def _exploration_decision_pending(state: GameState, pid: str) -> bool:
    """Does ``pid`` still owe an answer to a paid-exploration decision?"""
    return any(
        offer.player_id == pid
        and offer.ctx.get("ability")
        in (exploration.PAY_TO_EXPLORE, exploration.PAY_TO_EXPLORE_NEXT)
        for offer in state.pending_offers
    )


def _resume_spending_menu(state: GameState, pid: str) -> None:
    """A Discretionary Spending menu waiting for this exploration answer continues."""
    if _chain_current(state, _SPENDING_MENU_KEY) != pid:
        return
    if _exploration_decision_pending(state, pid):
        return  # another planet of the same exploration is still being decided
    _fire_chain(state, _MENU_A, pid)


def _fire_spending_asn_after(state: GameState, pid: str, positions: list[str]) -> None:
    """Offer a deferred Agency Supply Network once the spending chain has closed.

    ``exclude_positions`` are the systems where the player used PRODUCTION during the
    agenda; the ASN hook excludes those units (C_agendas discretionary-spending/2).
    The event is specific to this follow-up so no other ``PRODUCTION_USED`` reaction
    (Prophecy of Ixth, ...) is fired a second time.
    """
    from src.core import triggers

    triggers.fire(
        state,
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        subject=pid,
        ctx={
            "ability": SPENDING_ASN_AFTER,
            "player": pid,
            "position": positions[0],
            "exclude_positions": positions,
        },
    )


def _menu_advance(state: GameState) -> None:
    effect = _chain(state, _SPENDING_MENU_KEY)
    if effect is None:
        return
    order = [str(pid) for pid in effect.data.get("order") or []]
    index = int(effect.data.get("index") or 0) + 1
    if index >= len(order):
        # Capture the agenda productions before the chain effect goes away: each player
        # who produced during the agenda gets the deferred ASN offer afterwards.
        deferred = [
            (
                pid,
                sorted(
                    {
                        key.partition(":")[2]
                        for key in _chain_used(effect, pid)
                        if key.startswith("system:")
                    }
                ),
            )
            for pid in order
        ]
        active_effects.remove_effect(state, effect.id)
        for pid, positions in deferred:
            if positions and pid in state.players:
                _fire_spending_asn_after(state, pid, positions)
        return
    effect.data["index"] = index
    _fire_chain(state, _MENU_A, order[index])


def _menu_buy(
    state: GameState, pid: str, ctx: Mapping[str, Any], next_ability: str
) -> None:
    effect = _chain(state, _SPENDING_MENU_KEY)
    if effect is None or _chain_current(state, _SPENDING_MENU_KEY) != pid:
        return
    registry = _registry()
    costs = card_amounts.law_spending_menu(registry, _SPENDING)
    params = _params(ctx)
    item = str(params.get("item") or "done")
    used = _chain_used(effect, pid)
    if item == "research":
        if technology.research_replaced(state, pid):
            cap = min(
                costs["max_techs"],
                len(_menu_techs(state, registry, pid)),
                state.players[pid].trade_goods // costs["tech_cost"],
            )
            count = research_offer.researches_from_params(params, legacy_key="techs")
            if count < 1:
                raise ValueError("Choose at least 1 research ('researches').")
            if count > cap:
                raise ValueError("That technology cannot be researched now.")
            economy.spend_trade_goods(state, pid, count * costs["tech_cost"])
            official.research_chosen(  # noqa: SLF001 (the ONE research path)
                state, pid, [], [], replaced_count=count
            )
            _note(state, pid, _SPENDING, "researches technologies")
        else:
            cap = min(costs["max_techs"], state.players[pid].trade_goods // costs["tech_cost"])
            picks = [str(tech) for tech in params.get("techs") or []][:cap]
            skips = [str(skip) for skip in params.get("skips") or []]
            if not picks:
                raise ValueError("Choose at least 1 technology ('techs').")
            if any(tech not in _menu_techs(state, registry, pid) for tech in picks):
                raise ValueError("That technology cannot be researched now.")
            economy.spend_trade_goods(state, pid, len(picks) * costs["tech_cost"])
            official.research_chosen(  # noqa: SLF001 (the ONE research path: prerequisites apply)
                state, pid, picks, skips
            )
            _note(state, pid, _SPENDING, "researches technologies")
    elif item == "structure":
        structure = str(params.get("structure") or "")
        planet = str(params.get("structure_planet") or "")
        if structure not in ("pds", "spacedock"):
            raise ValueError("Choose a structure: 'pds' or 'spacedock'.")
        if planet not in _menu_structure_planets(state, pid, used):
            raise ValueError("Choose a planet you control without a structure yet.")
        problem = structure_problem(state, pid, planet, structure)
        if problem is not None:
            raise ValueError(problem)
        economy.spend_trade_goods(state, pid, costs["structure_cost"])
        place_from_reinforcements(
            state, system_of_planet(state, planet), planet, pid, structure, 1
        )
        used.add(f"planet:{planet}")
        _note(state, pid, _SPENDING, f"places a {structure}", planet=planet)
    elif item == "card":
        economy.spend_trade_goods(state, pid, costs["card_cost"])
        card_draw.draw_action_card(state, pid)
        _note(state, pid, _SPENDING, "draws an action card")
    elif item == "explore":
        target = str(params.get("explore_target") or "")
        if target not in _menu_explore_targets(state, registry, pid, used):
            raise ValueError("Choose a planet or frontier token you may explore.")
        economy.spend_trade_goods(state, pid, costs["explore_cost"])
        if target.startswith("frontier:"):
            exploration_frontier.start_frontier(
                state, registry, pid, target.partition(":")[2]
            )
        else:
            planet = target.partition(":")[2]
            exploration.start_exploration(
                state, registry, pid, system_of_planet(state, planet).position, [planet]
            )
        used.add(target)
        _note(state, pid, _SPENDING, "explores")
    elif item == "production":
        position = str(params.get("production_position") or "")
        if position not in [
            p for p in _menu_systems(state, pid) if f"system:{p}" not in used
        ]:
            raise ValueError("Choose a system with your units that use PRODUCTION.")
        if state.production_grant is not None:
            raise ValueError("Finish the current production window first.")
        state.production_grant = ProductionGrant(
            player_id=pid, position=position, standalone=True, source=covers(_SPENDING)
        )
        used.add(f"system:{position}")
        _store_used(effect, pid, used)
        return  # the production window resumes the menu (POINT_PRODUCTION_FINISHED)
    else:
        _menu_advance(state)
        return
    _store_used(effect, pid, used)
    if _exploration_decision_pending(state, pid):
        return  # the exploration answer resumes this menu (``_resume_spending_menu``)
    _fire_chain(state, next_ability, pid)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _MENU_A},
    condition=lambda s, p, _c: _chain_current(s, _SPENDING_MENU_KEY) == p,
    decide=True,
    inputs=_menu_inputs,
    label="Discretionary Spending: spend trade goods",
)
def spending_menu_a(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    _menu_buy(state, pid, ctx, _MENU_B)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _MENU_B},
    condition=lambda s, p, _c: _chain_current(s, _SPENDING_MENU_KEY) == p,
    decide=True,
    inputs=_menu_inputs,
    label="Discretionary Spending: spend trade goods",
)
def spending_menu_b(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    _menu_buy(state, pid, ctx, _MENU_A)


@register(
    rules_hooks.POINT_PRODUCTION_FINISHED,
    agenda_source(_SPENDING),
    HookKind.PERSISTENT,
    covers=covers(_SPENDING),
    variant=PAX,
)
def spending_production_finished(
    state: GameState, pid: str, ctx: Mapping[str, Any]
) -> None:
    """The production purchase's window is over: the same player's menu continues."""
    if str(ctx.get("source") or "") != covers(_SPENDING):
        return
    if _chain_current(state, _SPENDING_MENU_KEY) != pid:
        return
    _note(state, pid, _SPENDING, "finishes the production window")
    _fire_chain(state, _MENU_A, pid)


@on_outcome(_SPENDING, outcome="for", once=True, variant=PAX, label=_SPENDING)
def spending_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Every player gains 1 trade good per planet they control; the top "For" voter replenishes."""
    for pid in list(state.players):
        planets = len(controlled(state, pid))
        if planets:
            economy.gain_trade_goods(state, pid, planets, cause="agenda")
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        economy.replenish_commodities(state, top)
        _note(state, top, _SPENDING, "replenishes commodities")
    order = _vote_order(state)
    active_effects.add_effect(
        state, _SPENDING_MENU_KEY, Duration.PHASE,
        data={"order": order, "index": 0, "used": {}},
    )
    if order:
        _fire_chain(state, _MENU_A, order[0])


@on_outcome(_SPENDING, outcome="against", once=True, variant=PAX, label=_SPENDING)
def spending_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Everyone except the top "Against" voter loses half their trade goods, rounded up."""
    spared = agenda_tally.top_voter(state, "against")
    for pid in list(state.players):
        if pid == spared:
            continue
        lost = (state.players[pid].trade_goods + 1) // 2
        if lost:
            economy.spend_trade_goods(state, pid, lost, taken=True)


# =========================================================================================
# Hyperlane Development Program - propulsion research, empty systems free to pass through
# =========================================================================================


def _propulsion_techs(
    state: GameState, registry: StaticDataRegistry, pid: str
) -> list[str]:
    return _research_candidates(state, registry, pid, color="PROPULSION")


def _hyperlane_research_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if pid != agenda_tally.top_voter(state, "for") or pid not in state.players:
        return []
    if technology.research_replaced(state, pid):
        if not _propulsion_techs(state, registry, pid):
            return []
        return [
            research_offer.replaced_researches_input(
                state, registry, pid, minimum=1, maximum=1
            )
        ]
    options = [
        _option(tech, _tech_label(registry, tech))
        for tech in _propulsion_techs(state, registry, pid)
    ]
    if not options:
        return []
    inputs: list[Input] = [
        _choice("tech", "Propulsion technology to research", options)
    ]
    skips = _skip_options(state, registry, pid)
    if skips:
        inputs.append(
            multi(
                "skips", "Exhaust to ignore prerequisites (optional)", skips, 0, len(skips),
                hint="A planet with a technology specialty ignores 1 prerequisite.",
            )
        )
    return inputs


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.DURING,
    agenda_source(_HYPERLANE),
    where={"agenda": _HYPERLANE, "outcome": "for"},
    condition=lambda s, p, _c: p == agenda_tally.top_voter(s, "for"),
    optional=True,
    inputs=_hyperlane_research_inputs,
    variant=PAX,
    covers=covers(_HYPERLANE),
    label="Hyperlane Development Program: research a propulsion technology",
)
def hyperlane_research(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "For" voter may research 1 propulsion technology (prerequisites apply)."""
    params = _params(ctx)
    if technology.research_replaced(state, pid):
        if not _propulsion_techs(state, _registry(), pid):
            return
        count = research_offer.researches_from_params(
            params, legacy_key="tech", legacy_single=True, default=1
        )
        if count:
            official.research_chosen(  # noqa: SLF001 (the ONE research path)
                state, pid, [], [], replaced_count=count
            )
            _note(state, pid, _HYPERLANE, "researches a propulsion technology")
        return
    chosen = str(params.get("tech") or "")
    if chosen not in _propulsion_techs(state, _registry(), pid):
        return
    skips = [str(skip) for skip in params.get("skips") or []]
    official.research_chosen(  # noqa: SLF001 (the ONE research path: prerequisites apply)
        state, pid, [chosen], skips
    )
    _note(state, pid, _HYPERLANE, "researches a propulsion technology")


@register(
    rules_hooks.POINT_MOVEMENT_ROUTE_BONUS,
    agenda_source(_HYPERLANE),
    HookKind.MODIFY,
    covers=covers(_HYPERLANE),
    variant=PAX,
)
def hyperlane_route_bonus(
    state: GameState, _player_id: str, ctx: Mapping[str, Any]
) -> int:
    """Each empty, non-anomaly system passed THROUGH costs no movement (card text)."""
    if not _law_for(state, _HYPERLANE):
        return 0
    registry = _registry()
    route = [str(node) for node in (ctx.get("route") or [])]
    return sum(1 for node in route[1:-1] if _empty_system(registry, state, node))


@register(
    rules_hooks.POINT_MOVEMENT_PASS_FOREIGN_SHIPS,
    agenda_source(_HYPERLANE),
    HookKind.PERMIT,
    covers=covers(_HYPERLANE),
    variant=PAX,
)
def hyperlane_pass_foreign(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Ships may pass through another player's ships in an empty system if THAT player allows it."""
    if not _law_for(state, _HYPERLANE):
        return False
    position = str(ctx.get("position") or "")
    if not _empty_system(_registry(), state, position):
        return False
    system = state.systems.get(position)
    if system is None:
        return False
    foreign = [
        owner
        for owner, units in system.space_units.items()
        if owner != player_id and owner in state.players
        and any(count > 0 for count in units.values())
    ]
    return all(
        active_effects.has_effect(state, owner, _HYPERLANE_PASS_KEY) for owner in foreign
    )


_HYPERLANE_PASS_KEY = "agendas:absol_hyperlane:pass"
_HYPERLANE_PASS_ABILITY = "agendas:hyperlane:pass"


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _HYPERLANE_PASS_ABILITY},
    condition=lambda s, p, c: p == c.get("player") and _law_for(s, _HYPERLANE),
    optional=True,
    covers=covers(_HYPERLANE),
    label="Hyperlane: allow other ships through yours",
    variant=PAX,
)
def hyperlane_allow_pass(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """A player grants the standing permission to pass through their ships in empty systems."""
    if not active_effects.has_effect(state, pid, _HYPERLANE_PASS_KEY):
        active_effects.add_effect(state, _HYPERLANE_PASS_KEY, Duration.GAME, owner=pid)
    _note(state, pid, _HYPERLANE, "allows other ships to pass through theirs")


@on_outcome(_HYPERLANE, outcome="for", once=True, variant=PAX, label=_HYPERLANE)
def hyperlane_for_permissions(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Every player may allow other players' ships through their ships in those systems."""
    from src.core import triggers

    for pid in list(state.players):
        triggers.fire(
            state,
            GameEvent.FACTION_ABILITY_USED,
            Moment.AFTER,
            subject=pid,
            ctx={
                "ability": _HYPERLANE_PASS_ABILITY,
                "player": pid,
                # The consent names the systems it concerns: this player's ships in empty systems.
                "systems": _hyperlane_place_systems(state, pid),
            },
        )


@on_event(
    GameEvent.LAW_DISCARDED,
    Moment.AFTER,
    agenda_source(_HYPERLANE),
    where={"law": _HYPERLANE},
    condition=lambda s, p, _c: p == s.speaker_id,
    variant=PAX,
    covers=covers(_HYPERLANE),
    label=_HYPERLANE,
)
def hyperlane_permissions_end(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The law leaves play: the standing permissions go with it."""
    active_effects.remove_by_key(state, _HYPERLANE_PASS_KEY)


@on_outcome(_HYPERLANE, outcome="against", once=True, variant=PAX, label=_HYPERLANE)
def hyperlane_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Exhaust Trade; everyone returns the card's trade goods (or all they have)."""
    _exhaust_by_name(state, "Trade")
    returned = card_amounts.law_hyperlane_trade_goods(_registry(), _HYPERLANE)
    for pid in list(state.players):
        amount = min(returned, state.players[pid].trade_goods)
        if amount:
            economy.spend_trade_goods(state, pid, amount, taken=True)


def _hyperlane_place_systems(state: GameState, pid: str) -> list[str]:
    registry = _registry()
    return [
        position
        for position, system in state.systems.items()
        if any(count > 0 for count in system.space_units.get(pid, {}).values())
        and _empty_system(registry, state, position)
    ]


def _hyperlane_place_inputs(
    state: GameState, _registry_arg: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if pid != agenda_tally.top_voter(state, "against"):
        return []
    if not _hyperlane_place_systems(state, pid):
        return []
    options = []
    for unit in ("cruiser", "destroyer"):
        left = production.reinforcements_left(state, pid, unit)
        if left is None or left > 0:
            options.append(_option(unit, f"{unit.capitalize()} in each such system"))
    if not options:
        return []
    return [_choice("unit", "Ship to place in each empty system with your ships", options)]


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.DURING,
    agenda_source(_HYPERLANE),
    where={"agenda": _HYPERLANE, "outcome": "against"},
    condition=lambda s, p, _c: p == agenda_tally.top_voter(s, "against"),
    optional=True,
    inputs=_hyperlane_place_inputs,
    variant=PAX,
    covers=covers(_HYPERLANE),
    label="Hyperlane Development Program: place ships",
)
def hyperlane_place(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "Against" voter may place 1 cruiser or destroyer in each such system."""
    unit = str(_params(ctx).get("unit") or "")
    if unit not in ("cruiser", "destroyer"):
        return
    placed = 0
    for position in _hyperlane_place_systems(state, pid):
        try:
            place_from_reinforcements(state, state.systems[position], "space", pid, unit, 1)
            placed += 1
        except ValueError:
            break  # reinforcements empty
    if placed:
        _note(state, pid, _HYPERLANE, f"places a {unit} in each empty system with their ships")


# =========================================================================================
# Pax Magnifica, Bellum Gloriosum - Ceasefires; Against: production then Ready Planets
# =========================================================================================


def _ceasefire_notes(state: GameState, pid: str) -> list[str]:
    """The Ceasefires in the player's hand that belong to their own colour.

    ``promissory_play.resolve`` names the owner from the note id; when the colour names no seat
    (a save/test whose colour labels differ from the dealt notes) the note is still the player's
    own by dealing, so an unknown owner counts as their own.
    """
    from src.core import promissory_play

    found: list[str] = []
    for note in state.players[pid].private.promissory_notes:
        if not note.endswith("_cf"):
            continue
        try:
            _template, owner = promissory_play.resolve(state, _registry(), note)
        except ValueError:
            continue
        if owner is None or owner == pid:
            found.append(note)
    return found


def _ceasefire_effect(state: GameState) -> ActiveEffect:
    effect = active_effects.add_effect(state, _CEASEFIRE_KEY, Duration.PHASE, data={"queue": []})
    return effect


def _ceasefire_queue(state: GameState) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    owner = next(iter(state.players), "")
    if not owner:
        return found
    for effect in active_effects.effects_for(state, owner, _CEASEFIRE_KEY):
        for item in effect.data.get("queue") or []:
            found.append((str(item[0]), str(item[1])))
    return found


def _ceasefire_head(state: GameState, pid: str) -> str | None:
    for giver, note in _ceasefire_queue(state):
        if giver == pid:
            return note
    return None


@on_outcome(_PAX, outcome="for", once=True, variant=PAX, label=_PAX)
def pax_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Exhaust Warfare; top For gains the card's strategy tokens; Ceasefires are given."""
    _exhaust_by_name(state, "Warfare")
    for_tokens, _against_tokens = card_amounts.law_pax_tokens(_registry(), _PAX)
    top = agenda_tally.top_voter(state, "for")
    if top is not None:
        moved = _gain_tokens(state, top, "strategic", for_tokens)
        _note(state, top, _PAX, f"adds {moved} command tokens to their strategy pool")
    queue: list[tuple[str, str]] = []
    for pid in _vote_order(state):
        for note in state.players[pid].private.promissory_notes:
            if note.endswith("_cf"):
                _note(state, pid, _PAX, "reveals a Ceasefire promissory note")
        for note in _ceasefire_notes(state, pid):
            queue.append((pid, note))
    if not queue:
        return
    effect = _ceasefire_effect(state)
    effect.data["queue"] = [[giver, note] for giver, note in queue]
    from src.core import triggers

    for giver, _note_id in queue:
        triggers.fire(
            state,
            GameEvent.FACTION_ABILITY_USED,
            Moment.AFTER,
            subject=giver,
            ctx={
                "ability": _GIVE_CEASEFIRE,
                "giver": giver,
                "card": _PAX,
                "effect": effect.id,
            },
        )


def _ceasefire_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    note = _ceasefire_head(state, pid)
    if note is None or pid not in state.players:
        return []
    options = [
        _option(other, _player_label(state, registry, other))
        for other in state.players
        if other != pid and promissory_notes.can_receive(state, other, note)
    ]
    if not options:
        return []
    return [_choice("receiver", "Player who receives the Ceasefire", options)]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _GIVE_CEASEFIRE},
    condition=lambda _s, p, c: p == c.get("giver"),
    decide=True,
    inputs=_ceasefire_inputs,
    label="Give a Ceasefire promissory note",
)
def pax_give_ceasefire(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The giver picks the receiver of their own Ceasefire; the queue advances."""
    note = _ceasefire_head(state, pid)
    if note is None:
        return
    receiver = str(_params(ctx).get("receiver") or "")
    if receiver not in state.players or not promissory_notes.can_receive(state, receiver, note):
        return
    promissory_notes.transfer(state, pid, receiver, note)
    _note(state, pid, _PAX, "gives a Ceasefire promissory note", victim=receiver)
    for effect in active_effects.effects_for(state, pid, _CEASEFIRE_KEY):
        effect.data["queue"] = [
            item for item in effect.data.get("queue") or []
            if not (str(item[0]) == pid and str(item[1]) == note)
        ]


@register(
    rules_hooks.POINT_PROMISSORY_CANNOT_RECEIVE,
    agenda_source(_PAX),
    HookKind.FORBID,
    covers=covers(_PAX),
    variant=PAX,
)
def pax_no_own_ceasefire(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> set[str]:
    """While the law is "For", a player cannot RECEIVE their own colour's Ceasefire in a deal."""
    if not _law_for(state, _PAX):
        return set()
    if not ctx.get("transaction"):
        return set()  # the ban covers transaction receipts only (user decision 2026-12-08)
    note = str(ctx.get("note") or "")
    if not note.endswith("_cf"):
        return set()
    owner = str(ctx.get("owner") or "")
    if owner != player_id:
        return set()
    from src.core import promissory_play

    try:
        template, _owner = promissory_play.resolve(state, _registry(), note)
    except ValueError:
        return set()
    return {template}


@on_outcome(_PAX, outcome="against", once=True, variant=PAX, label=_PAX)
def pax_against(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """Exhaust Diplomacy; top Against gains the card's fleet tokens; every player may PRODUCE."""
    _exhaust_by_name(state, "Diplomacy")
    _for_tokens, against_tokens = card_amounts.law_pax_tokens(_registry(), _PAX)
    top = agenda_tally.top_voter(state, "against")
    if top is not None:
        moved = _gain_tokens(state, top, "fleet", against_tokens)
        _note(state, top, _PAX, f"adds {moved} command tokens to their fleet pool")
    order = [pid for pid in _vote_order(state) if pid in state.players]
    active_effects.add_effect(
        state, _PAX_PROD_KEY, Duration.PHASE, data={"order": order, "index": 0}
    )
    if order:
        _fire_chain(state, _PAX_PROD_A, order[0])
    agenda_phase.skip_to_ready_planets(state)


def _pax_produce_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if _chain_current(state, _PAX_PROD_KEY) != pid or pid not in state.players:
        return []
    options = [_option("none", "Do not use PRODUCTION")]
    options += [
        _option(position, _system_label(registry, state.systems[position]))
        for position in _menu_systems(state, pid)
    ]
    return [_choice("position", "Use the PRODUCTION ability of any of your units", options)]


def _pax_produce(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    position = str(_params(ctx).get("position") or "none")
    if position == "none":
        return
    if position not in _menu_systems(state, pid):
        raise ValueError("Choose a system that contains your units with PRODUCTION.")
    if state.production_grant is not None:
        raise ValueError("Finish the current production window first.")
    state.production_grant = ProductionGrant(
        player_id=pid, position=position, standalone=True, source=covers(_PAX)
    )


def _pax_advance(state: GameState) -> None:
    effect = _chain(state, _PAX_PROD_KEY)
    if effect is None:
        return
    order = [str(pid) for pid in effect.data.get("order") or []]
    index = int(effect.data.get("index") or 0) + 1
    if index >= len(order):
        active_effects.remove_effect(state, effect.id)
        return
    effect.data["index"] = index
    _fire_chain(state, _PAX_PROD_A, order[index])


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _PAX_PROD_A},
    condition=lambda s, p, _c: _chain_current(s, _PAX_PROD_KEY) == p,
    decide=True,
    inputs=_pax_produce_inputs,
    label="Pax Magnifica: use PRODUCTION",
)
def pax_produce_a(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    if str(_params(ctx).get("position") or "none") == "none":
        _pax_advance(state)
    else:
        _pax_produce(state, pid, ctx)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _PAX_PROD_B},
    condition=lambda s, p, _c: _chain_current(s, _PAX_PROD_KEY) == p,
    decide=True,
    inputs=_pax_produce_inputs,
    label="Pax Magnifica: use PRODUCTION",
)
def pax_produce_b(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    if str(_params(ctx).get("position") or "none") == "none":
        _pax_advance(state)
    else:
        _pax_produce(state, pid, ctx)


@register(
    rules_hooks.POINT_PRODUCTION_FINISHED,
    agenda_source(_PAX),
    HookKind.PERSISTENT,
    covers=covers(_PAX),
    variant=PAX,
)
def pax_production_finished(
    state: GameState, pid: str, ctx: Mapping[str, Any]
) -> None:
    """A player's production window is over: the next player is asked."""
    if str(ctx.get("source") or "") != covers(_PAX):
        return
    if _chain_current(state, _PAX_PROD_KEY) != pid:
        return
    _note(state, pid, _PAX, "finishes the production window")
    _pax_advance(state)


# =========================================================================================
# Preservation of Historical Sites - TG per legendary / attachment planet; explore a system
# (PARTIAL: the 1/2 influence exploration cost needs the exploration gate)
# =========================================================================================


def _rated_planets(state: GameState, pid: str) -> int:
    registry = _registry()
    count = 0
    for planet in controlled(state, pid):
        if planet_stats.is_legendary(state, registry, planet):
            count += 1
        elif state.planet_attachments.get(planet):
            count += 1
    return count


@on_outcome(_SITES, outcome="for", once=True, variant=PAX, label=_SITES)
def sites_for(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "For" voter gains the card's trade goods per legendary / attachment planet."""
    top = agenda_tally.top_voter(state, "for")
    if top is None:
        return
    planets = _rated_planets(state, top)
    if planets:
        per_planet = card_amounts.law_sites_trade_goods(_registry(), _SITES)
        economy.gain_trade_goods(state, top, per_planet * planets, cause="agenda")


def _sites_against_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if pid != agenda_tally.top_voter(state, "against") or pid not in state.players:
        return []
    positions = sorted({
        system_of_planet(state, planet).position
        for planet in controlled(state, pid)
        if exploration.explorable(registry, planet, state)
    })
    options = [_option(position, _system_label(registry, state.systems[position]))
               for position in positions if position in state.systems]
    if not options:
        return []
    return [_choice("position", "System whose planets you explore", options)]


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.DURING,
    agenda_source(_SITES),
    where={"agenda": _SITES, "outcome": "against"},
    condition=lambda s, p, _c: p == agenda_tally.top_voter(s, "against"),
    optional=True,
    inputs=_sites_against_inputs,
    variant=PAX,
    covers=covers(_SITES),
    label="Preservation of Historical Sites: explore a system",
)
def sites_against(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "Against" voter may explore each planet they control in 1 system."""
    position = str(_params(ctx).get("position") or "")
    if position not in state.systems:
        return
    registry = _registry()
    planets = [
        planet
        for planet in controlled(state, pid)
        if system_of_planet(state, planet).position == position
        and exploration.explorable(registry, planet, state)
    ]
    if planets:
        exploration.start_exploration(state, registry, pid, position, planets)


@register(
    rules_hooks.POINT_EXPLORATION_PLANET_COST,
    agenda_source(_SITES),
    HookKind.MODIFY,
    covers=covers(_SITES),
    variant=PAX,
)
def sites_exploration_cost(
    state: GameState, _player_id: str, ctx: Mapping[str, Any]
) -> int:
    """"1 influence to explore industrial, 2 to explore cultural planets" while the law is For."""
    if not _law_for(state, _SITES):
        return 0
    industrial, cultural = card_amounts.law_exploration_costs(_registry(), _SITES)
    trait = str(ctx.get("trait") or "")
    if trait == "industrial":
        return industrial
    if trait == "cultural":
        return cultural
    return 0


def _sites_pay_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    """Explore-and-pay or decline: offered only when the player can actually pay."""
    planet = str(ctx.get("planet") or "")
    if not planet or planet not in registry.planets:
        return []
    if not exploration.can_pay_exploration_cost(state, registry, pid, planet):
        return []
    cost = exploration.exploration_cost(state, registry, pid, planet)
    return [
        _choice(
            "explore",
            f"Explore {_planet_label(state, registry, planet)} for {cost} influence?",
            [_option("yes", "Explore and pay"), _option("no", "Do not explore")],
        )
    ]


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    agenda_source(_SITES),
    where={"ability": exploration.PAY_TO_EXPLORE},
    condition=lambda _s, p, c: p == c.get("player"),
    decide=True,
    inputs=_sites_pay_inputs,
    variant=PAX,
    covers=covers(_SITES),
    label="Preservation of Historical Sites: explore and pay, or decline",
)
def sites_paid_exploration(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The player decides each time whether to explore and pay (user decision 2026-12-08)."""
    _sites_answer(state, pid, ctx, exploration.PAY_TO_EXPLORE_NEXT)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    agenda_source(_SITES),
    where={"ability": exploration.PAY_TO_EXPLORE_NEXT},
    condition=lambda _s, p, c: p == c.get("player"),
    decide=True,
    inputs=_sites_pay_inputs,
    variant=PAX,
    covers=covers(_SITES),
    label="Preservation of Historical Sites: explore and pay, or decline",
)
def sites_paid_exploration_next(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The same decision about the next paid planet (as the A/B pair of the spending menu)."""
    _sites_answer(state, pid, ctx, exploration.PAY_TO_EXPLORE)


def _sites_answer(
    state: GameState, pid: str, ctx: Mapping[str, Any], next_ability: str
) -> None:
    """Explore and pay, or decline; then the rest of the same exploration goes on."""
    planet = str(ctx.get("planet") or "")
    position = str(ctx.get("position") or "")
    registry = _registry()
    if not planet or position not in state.systems or planet not in registry.planets:
        return
    gain = bool(ctx.get("gain"))
    exhausted = bool(ctx.get("exhausted"))
    answer = _params(ctx).get("explore")
    if answer == "yes":
        exploration.explore_paying(
            state, registry, pid, position, planet, gain=gain, exhausted=exhausted
        )
        _note(state, pid, _SITES, "explores a planet for influence", planet=planet)
    else:
        if gain:
            # Declining the exploration never gives up the planet itself (invasion control gain).
            exploration.grant_planet(state, registry, pid, position, planet, exhausted=exhausted)
        _note(state, pid, _SITES, "declines to explore a planet", planet=planet)
    if answer is None:
        return  # cannot pay, nothing was asked: the caller's own loop goes on with the rest
    rest = [str(p) for p in ctx.get("remaining") or []]
    if rest:
        positions_map = {
            str(key): str(value)
            for key, value in (ctx.get("remaining_positions") or {}).items()
        }
        gain_map = {
            str(key): bool(value)
            for key, value in (ctx.get("remaining_gain") or {}).items()
        }
        exploration.resume_exploration(
            state, registry, pid, position, rest,
            gain=gain_map or None, positions=positions_map or None, ability=next_ability,
        )
    _resume_spending_menu(state, pid)


# =========================================================================================
# Homeland Defense Act - top For places a PDS; Against: destroy 1 PDS + notes to For voters
# (PARTIAL: the extra PDS on placement needs the production/placement hook)
# =========================================================================================


def _pds_planets(state: GameState, pid: str) -> list[str]:
    return [
        planet for planet in controlled(state, pid)
        if not planet_stats.is_demilitarized(state, planet)
    ]


def _defense_for_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if pid != agenda_tally.top_voter(state, "for"):
        return []
    planets = _pds_planets(state, pid)
    if not planets:
        return []
    options = [_option(p, _planet_label(state, registry, p)) for p in planets]
    return [_choice("planet", "Planet for the additional PDS", options)]


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.DURING,
    agenda_source(_DEFENSE),
    where={"agenda": _DEFENSE, "outcome": "for"},
    condition=lambda s, p, _c: p == agenda_tally.top_voter(s, "for"),
    optional=True,
    inputs=_defense_for_inputs,
    variant=PAX,
    covers=covers(_DEFENSE),
    label="Homeland Defense Act: place a PDS",
)
def defense_for(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "For" voter may place 1 PDS on a planet they control."""
    planet = str(_params(ctx).get("planet") or "")
    if planet not in _pds_planets(state, pid):
        return
    problem = structure_problem(state, pid, planet, "pds")
    if problem is not None:
        return
    try:
        place_from_reinforcements(state, system_of_planet(state, planet), planet, pid, "pds", 1)
    except ValueError:
        return
    _note(state, pid, _DEFENSE, "places a PDS", planet=planet)


# The note is chosen AFTER the receiver (the receiver's hand decides what may be given).
_DEFENSE_NOTE_CHOICE = "agendas:defense:note"


def _defense_note_choice_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, ctx: Mapping[str, Any]
) -> list[Input]:
    receiver = str(ctx.get("receiver") or "")
    if receiver not in state.players or pid not in state.players:
        return agenda_tally.no_note_inputs()
    return agenda_tally.note_choice(state, registry, pid, receiver) or agenda_tally.no_note_inputs()


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": _DEFENSE_NOTE_CHOICE},
    condition=lambda _s, p, c: p == c.get("giver"),
    decide=True,
    inputs=_defense_note_choice_inputs,
    label="Homeland Defense Act: give a promissory note",
)
def defense_note_choice(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The giver picks the note handed to the chosen "For" voter."""
    receiver = str(ctx.get("receiver") or "")
    note = str(_params(ctx).get("note") or "")
    if receiver not in state.players:
        return
    if note not in promissory_notes.giveable(state, pid, receiver):
        return
    promissory_notes.transfer(state, pid, receiver, note)
    _note(state, pid, _DEFENSE, "gives a promissory note", victim=receiver)


def _defense_notes(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if pid not in state.players or not _voted_against_or_abstained(state, pid):
        return []
    options = []
    for receiver in _voted(state, "for"):
        if receiver in state.players and promissory_notes.giveable(state, pid, receiver):
            options.append(_option(receiver, _player_label(state, registry, receiver)))
    if not options:
        return []
    return [_choice("receiver", "Player who voted For to receive a promissory note", options)]


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.DURING,
    agenda_source(_DEFENSE),
    where={"agenda": _DEFENSE, "outcome": "against"},
    condition=lambda s, p, _c: _voted_against_or_abstained(s, p),
    decide=True,
    inputs=_defense_notes,
    variant=PAX,
    covers=covers(_DEFENSE),
    label="Homeland Defense Act: choose the receiver",
)
def defense_note(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """Each "Against" voter / abstainer gives 1 note from their hand to a "For" voter."""
    receiver = str(_params(ctx).get("receiver") or "")
    if receiver not in state.players:
        return
    if not promissory_notes.giveable(state, pid, receiver):
        return
    from src.core import triggers

    triggers.fire(
        state,
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        subject=pid,
        ctx={"ability": _DEFENSE_NOTE_CHOICE, "giver": pid, "receiver": receiver},
    )


# The official "each player destroys 1 of their PDS" is the Absol text's first clause too: reuse
# the official form/effect as a PAX registration (the official hook is off under PAX).
on_outcome(
    _DEFENSE,
    outcome="against",
    decide=True,
    inputs=official._pds_inputs,  # noqa: SLF001 (shared PDS destruction)
    variant=PAX,
    label=_DEFENSE,
)(official._defense_against)  # noqa: SLF001 (shared PDS destruction)


@on_event(
    GameEvent.UNIT_PLACED,
    Moment.AFTER,
    agenda_source(_DEFENSE),
    where={"base_type": "pds"},
    condition=lambda s, p, c: (
        p == c.get("player")
        and _law_for(s, _DEFENSE)
        and str(c.get("zone") or "") != "space"
    ),
    optional=True,
    covers=covers(_DEFENSE),
    variant=PAX,
    label="Homeland Defense Act: place an additional PDS",
)
def defense_extra_pds(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """For: whenever a PDS is placed on a planet, its placer may place one more there."""
    planet = str(ctx.get("zone") or "")
    system = state.systems.get(str(ctx.get("position") or ""))
    if system is None or planet not in system.planet_units:
        return
    if planet_stats.is_demilitarized(state, planet):
        return
    if structure_problem(state, pid, planet, "pds") is not None:
        return
    try:
        place_from_reinforcements(state, system, planet, pid, "pds", 1)
    except ValueError:
        return
    _note(state, pid, _DEFENSE, "places an additional PDS", planet=planet)


# =========================================================================================
# Rearmament Agreement - the official mech clause, plus the top voter's extras
# =========================================================================================


on_outcome(
    _REARMAMENT,
    outcome="for",
    decide=True,
    inputs=official._rearm_inputs,  # noqa: SLF001 (shared mech placement)
    variant=PAX,
    label="Rearmament Agreement: place a mech",
)(official._rearm_for)  # noqa: SLF001

on_outcome(
    _REARMAMENT,
    outcome="against",
    variant=PAX,
    label=_REARMAMENT,
)(official._rearm_against)  # noqa: SLF001


def _rearm_extra_inputs(
    state: GameState, registry: StaticDataRegistry, pid: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    if pid != agenda_tally.top_voter(state, "for"):
        return []
    planets = [
        _option(p, _planet_label(state, registry, p))
        for p in controlled(state, pid)
        if not planet_stats.is_demilitarized(state, p)
    ]
    if not planets:
        return []
    planet = choice("planet", "Planet for the additional mech", planets)
    if board_reinforcements.needs_board_source(state, pid, "mech"):
        sources = board_reinforcements.map_source_options(state, registry, pid, "mech")
        if sources:
            planet["when"] = when_not_in("source", "none")
            return [
                choice(
                    "source",
                    "No mech in your reinforcements - take one from the board?",
                    [_option("none", "Do not place a mech"), *sources],
                    "Click your mech on the map (systems without your command token).",
                ),
                planet,
            ]
    return [planet]


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.DURING,
    agenda_source(_REARMAMENT),
    where={"agenda": _REARMAMENT, "outcome": "for"},
    condition=lambda s, p, _c: p == agenda_tally.top_voter(s, "for"),
    optional=True,
    inputs=_rearm_extra_inputs,
    variant=PAX,
    covers=covers(_REARMAMENT),
    label="Rearmament Agreement: place an additional mech",
)
def rearm_extra(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
    """The top "For" voter places an additional mech on any planet they control."""
    source = str(_params(ctx).get("source") or "none")
    if board_reinforcements.needs_board_source(state, pid, "mech") and source == "none":
        return  # empty reinforcements and the player takes no mech from the board
    planet = str(_params(ctx).get("planet") or "")
    if planet not in controlled(state, pid):
        return
    board_reinforcements.place_unit(
        state, system_of_planet(state, planet), planet, pid, "mech",
        source=None if source == "none" else source,
    )
    moved = _gain_tokens(state, pid, "fleet", 1)
    _note(state, pid, _REARMAMENT, f"places an additional mech and {moved} fleet token(s)",
          planet=planet)


def _rearm_against_tokens(state: GameState, pid: str) -> int:
    without = 0
    for planet in controlled(state, pid):
        system = system_of_planet(state, planet)
        forces = system.planet_units.get(planet, {})
        if not any(
            by_player.get(base, 0) > 0
            for by_player in forces.values()
            for base in GROUND_FORCES
        ):
            without += 1
    return without // 2  # 1 token for every 2 such planets


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED,
    Moment.DURING,
    agenda_source(_REARMAMENT),
    where={"agenda": _REARMAMENT, "outcome": "against"},
    condition=lambda s, p, _c: (
        p == agenda_tally.top_voter(s, "against") and _rearm_against_tokens(s, p) > 0
    ),
    variant=PAX,
    covers=covers(_REARMAMENT),
    label=_REARMAMENT,
)
def rearm_against_tokens(state: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
    """The top "Against" voter adds 1 strategy token per 2 planets without ground forces."""
    moved = _gain_tokens(state, pid, "strategic", _rearm_against_tokens(state, pid))
    if moved:
        _note(state, pid, _REARMAMENT, f"adds {moved} command token(s) to their strategy pool")
