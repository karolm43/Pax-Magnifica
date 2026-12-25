"""The Council Keleres - every faction component of the three variants (RULES.md 62.25).

One module for ``keleresa`` / ``keleresm`` / ``keleresx`` (family ``keleres``: abilities,
technologies, agent, commander, flagship, mech and breakthrough are shared; each variant has its
own hero and its own copy of the Keleres Rider). Texts in docstrings are quotes from the assets
(``catalog.faction_bundle("keleresa")`` etc.). Rulings: ``docs/rules_tirules/F_keleres.md``
(cross-checked: ``R_agenda_phase``, ``R_agenda_card``, ``C_agendas``, ``C_action_cards``,
``R_promissory_notes``, ``R_neighbors``, ``R_legendary_planets``, ``R_component_limitations``).

Engine points used/added for the Keleres: law blanking (``rules_hooks.laws_blank`` - effect data
flag), the Executive Order agenda (``agenda_phase.open_executive_agenda`` / ``agenda_speaker``),
off-board planet cards (``GameState.offboard_planets``, ``control.gain_offboard_planet``),
``neighbors.extra``, ``invasion.commit_blocked``, ``payment.trade_goods_spent``,
``agenda.voided``, ``ProductionGrant.restore_used`` and the Council's predictions registry
(``reactions_agenda.register_prediction``).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    agenda_phase,
    agenda_riders,
    board_reinforcements,
    card_draw,
    card_reveal,
    command_tokens,
    control,
    cooperative,
    economy,
    exhaust,
    faction_components,
    leaders,
    payment,
    production,
    promissory_notes,
    promissory_play,
    rules_hooks,
    technology,
    triggers,
    unit_ops,
)
from src.core import offer_inputs as oi
from src.core.components import ComponentCategory, ComponentRef
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import AgendaStep, GameState, Phase, ProductionGrant, RevealedCard
from src.core.hooks import card_labels
from src.core.hooks.factions import deepwrought
from src.core.hooks.reactions_agenda import register_prediction
from src.core.legendary_planets import CUSTODIAN_FAVOUR_PLANET, MECATOL_PLANETS
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    LAWS_BLANK_FLAG,
    POINT_AGENDA_VOIDED,
    POINT_AGENDA_VOTE_MODIFIER,
    POINT_INVASION_COMMIT_BLOCKED,
    POINT_NEIGHBORS_EXTRA,
    POINT_PAYMENT_COMMODITIES_AS_TG,
    POINT_PAYMENT_TRADE_GOODS_SPENT,
    POINT_TACTICAL_ACTIVATION_BLOCKED,
    POINT_TURN_ACTIONS,
    SOURCE_BREAKTHROUGH,
    SOURCE_EFFECT,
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
from src.core.system_planets import planets_of_system
from src.core.timing_spec import TriggerKind
from src.core.unit_ops import UnitCause

FACTION = "keleres"  # family of keleresa / keleresm / keleresx
TRIBUNI = "the_tribuni"
PATRONAGE = "council_patronage"
LAWS_ORDER = "laws_order"
EXECUTIVE_ORDER = "executiveorder"
ASN = "asn"
AGENT = "keleresagent"
COMMANDER = "kelerescommander"
KUUASI = "keleresherokuuasi"
HARKA = "keleresheroharka"
ODLYNN = "keleresheroodlynn"
RIDERS = ("ridera", "riderm", "riderx")
FLAGSHIP = "keleres_flagship"
MECH = "keleres_mech"
BREAKTHROUGH = "keleresbt"

# Active effects (keys "<category>:<component>[:<what>]" so the Activity feed names the card).
LAWS_BLANK = f"abilities:{LAWS_ORDER}"  # data: laws_blank, by (global, until the turn ends)
AGENT_GRANT = f"leaders:{AGENT}:commodities"  # owner = player approved to use Xander (data: by)
SUFFI = f"leaders:{COMMANDER}:actions"  # data: count (additional actions this turn)
ASN_USED = f"technologies:{ASN}:used"  # data: action (the action number it was used in)
ARCHON = f"leaders:{ODLYNN}:prediction"  # data: votes, outcome, agenda, done
OVERWING = f"leaders:{KUUASI}:overwing"  # KeyMoment area (the combat system)
COVENANT = f"leaders:{HARKA}:covenant"  # KeyMoment area (the Keleres home)
ARCHON_AREA = f"leaders:{ODLYNN}:archon"  # KeyMoment area (Mecatol Rex)
ARTEMIRIS_TOLL = f"units:{FLAGSHIP}:toll"
OMNIOPIARES_TOLL = f"units:{MECH}:toll"
TOLL_PAID = f"units:{MECH}:paid"  # owner = committer, data: planets paid this invasion

# Follow-up decisions (``FACTION_ABILITY_USED`` ctx ``ability``).
ARCHON_TOKENS = f"leaders:{ODLYNN}:tokens"  # Operation Archon: pools of the command tokens

# Numbers from the card texts (assets).
# The Tribunii, technologies half: docs/rules/R16.md 16a fixes the amount at exactly 2 -
# the user's decision of 2026-11-30 (docs/rules/R16.md:46), fewer only when fewer unique
# technologies exist (F_keleres the-tribunii 2). Not an assumption.
TRIBUNI_TECHS = 2  # docs/rules/R16.md 16a - user decision 2026-11-30 (R16.md:46)
PATRONAGE_TRADE_GOODS = 1  # "then gain 1 trade good"
LAWS_ORDER_COST = 1  # "spend 1 trade good or 1 commodity"
SUFFI_UNLOCK_COST = 1  # "Spend 1 trade good after you play an action card..."
OVERWING_SHIPS = 2  # "any combination of up to 2 cruisers or destroyers"
ARCHON_MAX_VOTES = 6  # "cast up to 6 additional votes"
RIDER_ACTION_CARDS = 1  # "draw 1 action card"
RIDER_TRADE_GOODS = 2  # "and gain 2 trade goods"
ARTEMIRIS_INFLUENCE = 2  # "Other players must spend 2 influence to activate..."
OMNIOPIARES_INFLUENCE = 1  # "...must spend 1 influence to commit ground forces..."
HARKA_CARDS = 3  # "until you reveal 3 action cards that have component actions"


# ================================================================================ helpers


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data registry is not bound.")
    return registry  # type: ignore[no-any-return]


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    return ctx.get("params") or {}


def _name(state: GameState, player_id: str) -> str:
    return card_labels.describe_player(state, _registry(), player_id)


def _tech_name(registry: StaticDataRegistry, tech_id: str) -> str:
    tech = registry.technologies.get(tech_id)
    return tech.name if tech is not None and tech.name else tech_id


def _fire(state: GameState, player_id: str, ctx: dict[str, Any]) -> None:
    triggers.fire(state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
                  ctx={"player": player_id, **ctx})


def _family(state: GameState, player_id: str) -> str | None:
    registry = rules_hooks.bound_registry()
    player = state.players.get(player_id)
    if registry is None or player is None or player.faction is None:
        return None
    faction = registry.factions.get(player.faction)
    return registry.faction_family(faction) if faction is not None else None


def keleres_player(state: GameState) -> str | None:
    """The Keleres player at the table (any variant), or None."""
    return next((p for p in sorted(state.players) if _family(state, p) == FACTION), None)


def _decider(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


def _influence_available(state: GameState, registry: StaticDataRegistry, player_id: str) -> int:
    """Influence ``player_id`` could spend right now (ready planets + trade goods)."""
    ready = payment.ready_planet_values(state, registry, player_id, "influence")
    tg = economy.spendable_trade_goods(state, player_id) * payment.trade_good_value(
        state, player_id
    )
    return sum(ready.values()) + tg


def _influence_payment(
    state: GameState, registry: StaticDataRegistry, payer: str, cost: int, hint: str
) -> list[dict[str, Any]]:
    """Payment form: planets on the payment widget + trade goods ("Auto" - spending only)."""
    return payment.payment_inputs(state, registry, payer, "influence", cost, hint=hint)


def _pay_influence(
    state: GameState, registry: StaticDataRegistry, payer: str, cost: int,
    params: Mapping[str, Any],
) -> None:
    payment.pay_cost(state, registry, payer, params, "influence", cost)


def _mecatol_position(state: GameState, registry: StaticDataRegistry) -> str | None:
    for position in sorted(state.systems):
        if any(p in MECATOL_PLANETS for p in planets_of_system(state, registry, position)):
            return position
    return None


def _outcome_option(state: GameState, registry: StaticDataRegistry, outcome: str
                    ) -> dict[str, Any]:
    if outcome in state.players:
        return oi.option(outcome, _name(state, outcome))
    if outcome in registry.planets:
        return oi.option(outcome, card_labels.planet_name(registry, outcome),
                         ref=("planet", outcome))
    return oi.option(outcome, outcome.replace("_", " ").capitalize())


def _outcomes(state: GameState) -> list[str]:
    agenda = state.agenda
    return list(agenda.outcomes) if agenda is not None else []


def _effect(state: GameState, player_id: str, key: str) -> Any:
    found = active_effects.effects_for(state, player_id, key)
    return found[0] if found else None


# ============================================================================ The Tribunii
#
# One component (``abilities:the_tribuni``, asset text assets/data/abilities/other.json),
# two halves:
# - setup half (hero / home systems / tokens): NOT this hook - in ``core/setup_service.py``
#   (``variant_mentor`` / ``_require_unused_mentors`` / ``_fitting_variant``) plus the faction
#   data (each variant carries exactly one hero and the mentor faction's home system).
# - starting-technology half: the SETUP hook below (this section).
# Both halves are tested together in tests/factions/test_keleres.py (the-tribunii rulings).


def tribuni_options(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    """Non-faction technologies owned by other players that the Keleres does not own yet
    (the technologies half of The Tribunii - see the section header above)."""
    owned = set(state.players[player_id].technologies)
    found: set[str] = set()
    for other, player in state.players.items():
        if other == player_id:
            continue
        for tech_id in player.technologies:
            tech = registry.technologies.get(tech_id)
            if tech is not None and not tech.faction and tech_id not in owned:
                found.add(tech_id)
    return sorted(found)


def _tribuni_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    if deepwrought.starting_research_pending(state):  # their technologies come first (16a)
        return False
    return bool(tribuni_options(state, _registry(), player_id))


def tribuni_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Technologies in the TechnologyOverlay - no "Auto" (user decision 2026-11-27)."""
    options = tribuni_options(state, registry, decider)
    amount = min(TRIBUNI_TECHS, len(options))
    return [oi.multi(
        "technologies", "Your starting technologies (owned by other players)",
        [oi.option(t, _tech_name(registry, t)) for t in options], amount, amount,
        hint="The Tribunii: choose non-faction technologies that other players own.",
    )]


@on_event(
    GameEvent.SETUP, Moment.DURING, HookSource(SOURCE_FACTION, FACTION), decide=True,
    condition=_tribuni_ready, inputs=tribuni_inputs, covers=f"abilities:{TRIBUNI}",
    label="The Tribunii: starting technologies",
)
def the_tribunii(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The Tribunii (RULES.md 16a): after every other player gained their starting technologies,
    the Keleres player takes non-faction technologies owned by them (fewer when fewer unique
    ones exist - the-tribunii 2). Setup, not a gain.

    This is the starting-technology half of ``abilities:the_tribuni``; the setup half (choose
    the hero of an unused faction, take its home system, command tokens and control tokens)
    lives in ``core/setup_service.py`` (``variant_mentor`` and friends) - see the section
    header above. The amount is ``TRIBUNI_TECHS`` (user decision 2026-11-30, R16.md:46)."""
    registry = _registry()
    options = tribuni_options(state, registry, player_id)
    amount = min(TRIBUNI_TECHS, len(options))
    chosen = [str(t) for t in _params(ctx).get("technologies") or []]
    if len(set(chosen)) != amount or any(t not in options for t in chosen):
        raise ValueError(f"Choose {amount} technologies owned by other players.")
    technology.add_setup_technologies(state, player_id, chosen)
    ability_notes.note(state, player_id, f"abilities:{TRIBUNI}",
                       "starts with " + ", ".join(_tech_name(registry, t) for t in chosen))


# ======================================================================= Council Patronage


@on_event(
    GameEvent.PHASE, Moment.START, HookSource(SOURCE_FACTION, FACTION),
    where={"phase": "strategy"}, covers=f"abilities:{PATRONAGE}",
    label="Council Patronage",
)
def council_patronage(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Council Patronage: At the start of the strategy phase: Replenish your commodities, then
    gain 1 trade good. Mandatory; replenishing at the maximum still counts (council-patronage
    1, 2)."""
    economy.replenish_commodities(state, player_id)
    economy.gain_trade_goods(state, player_id, PATRONAGE_TRADE_GOODS, cause=PATRONAGE)
    ability_notes.note(state, player_id, f"abilities:{PATRONAGE}",
                       "replenishes commodities and gains 1 trade good")


# ============================================================================= Law's Order


def _laws_order_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    player = state.players[player_id]
    return (
        state.phase is Phase.ACTION
        and bool(state.decks.agenda_laws)
        and not rules_hooks.laws_blank(state)
        and (player.trade_goods >= LAWS_ORDER_COST or player.commodities >= LAWS_ORDER_COST)
    )


def laws_order_inputs(
    state: GameState, _registry_: StaticDataRegistry, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """What to spend - a payment, so "Auto" (a commodity first: it is worth less)."""
    player = state.players[decider]
    options = []
    if player.commodities >= LAWS_ORDER_COST:
        options.append(oi.option("commodity", "Spend 1 commodity"))
    if player.trade_goods >= LAWS_ORDER_COST:
        options.append(oi.option("trade_good", "Spend 1 trade good"))
    return [oi.choice("pay", "Pay for Law's Order with", options, auto=options[0]["value"]
                      if options else None)]


@on_event(
    GameEvent.TURN, Moment.START, HookSource(SOURCE_FACTION, FACTION), optional=True,
    condition=_laws_order_ready, inputs=laws_order_inputs, covers=f"abilities:{LAWS_ORDER}",
    label="Law's Order: treat all laws as blank this turn",
)
def laws_order(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Law's Order: At the start of any player's turn: You may spend 1 trade good or 1 commodity
    to treat all laws as blank until the end of that turn (all laws, for everyone - laws-order
    1, 2; back in effect when the turn ends - 3)."""
    params = _params(ctx)
    player = state.players[player_id]
    pay = str(params.get("pay") or ("commodity" if player.commodities else "trade_good"))
    if pay == "commodity":
        economy.spend_commodities(state, player_id, LAWS_ORDER_COST)
    elif pay == "trade_good":
        economy.spend_trade_goods(state, player_id, LAWS_ORDER_COST)
    else:
        raise ValueError("Pay with 1 commodity or 1 trade good ('pay').")
    active_effects.add_effect(state, LAWS_BLANK, Duration.TURN,
                              data={LAWS_BLANK_FLAG: True, "by": player_id})
    ability_notes.note(state, player_id, f"abilities:{LAWS_ORDER}",
                       "all laws are blank until the end of this turn")


# ========================================================================= Executive Order


def _tech_ready(state: GameState, player_id: str, tech_id: str) -> bool:
    player = state.players[player_id]
    return tech_id in player.technologies and tech_id not in player.exhausted_technologies


@register_effect_inputs(f"technologies:{EXECUTIVE_ORDER}")
def executive_order_inputs(
    _state: GameState, _registry_: StaticDataRegistry, _player_id: str
) -> list[dict[str, Any]]:
    """Top or bottom of the agenda deck - an explicit choice, no "Auto"."""
    return [oi.choice("card", "Draw the agenda from the", [
        oi.option("top", "Top of the agenda deck"),
        oi.option("bottom", "Bottom of the agenda deck"),
    ], always=True)]


@register_effect(f"technologies:{EXECUTIVE_ORDER}")
def executive_order(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Executive Order: ACTION: Exhaust this card and draw the top or bottom card of the agenda
    deck. Players immediately vote on this agenda as if you were the speaker; you can spend trade
    goods and resources on this agenda as if they were votes (``agenda_phase`` executive mode)."""
    if not _tech_ready(state, player_id, EXECUTIVE_ORDER):
        raise ValueError("Executive Order is not ready.")
    side = str(params.get("card") or "")
    if side not in ("top", "bottom"):
        raise ValueError("Draw the top or the bottom card of the agenda deck ('card').")
    exhaust.exhaust_technology(state, player_id, EXECUTIVE_ORDER)
    ability_notes.note(state, player_id, f"technologies:{EXECUTIVE_ORDER}",
                       f"draws the {side} card of the agenda deck - players vote now")
    agenda_phase.open_executive_agenda(
        state, registry, player_id, bottom=side == "bottom", source=EXECUTIVE_ORDER
    )


# ================================================================ Agency Supply Network


def _asn_used(state: GameState, player_id: str) -> bool:
    effect = _effect(state, player_id, ASN_USED)
    actions = state.players[player_id].actions_this_turn
    return effect is not None and int(effect.data.get("action", -1)) == actions


def asn_units(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> dict[str, tuple[str, production.Producer]]:
    """``"position|zone|base type" -> (position, producer)``: units whose PRODUCTION may follow.

    Never the unit that just produced (2). A tactical action used every PRODUCTION of the active
    system, so none of its units qualify (2.1); a strategy card used only its own producers
    (``ctx["producers"]``). Mecatol Rex with Custodia Vigilia counts as a unit (3)."""
    # An open strategy-card grant narrows its system to its own producers: look past it.
    view = state.model_copy(update={"production_grant": None})
    origin = str(ctx.get("position") or "")
    used = ctx.get("producers")
    # Deferred ASN after PAX Discretionary Spending: every system where the player
    # produced during the agenda is excluded (C_agendas discretionary-spending/2).
    excluded = {str(position) for position in ctx.get("exclude_positions") or []}
    found: dict[str, tuple[str, production.Producer]] = {}
    for position in sorted(state.systems):
        if position in excluded:
            continue
        for producer in production.producers(view, registry, player_id, position):
            key = f"{producer.zone}|{producer.base_type}"
            if position == origin and (used is None or key in used):
                continue
            found[f"{position}|{key}"] = (position, producer)
    return found


def _asn_grant_free(state: GameState, player_id: str) -> bool:
    """No other production is open, or only the player's own finished strategy-card one."""
    grant = state.production_grant
    return grant is None or (
        grant.standalone and grant.player_id == player_id and not grant.queue
    )


def _asn_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    # Local import: the PAX agenda module must not be pulled in at this module's top
    # level (keeps the usual import direction, no cycle risk).
    from src.core.hooks import agendas_pax_4

    return (
        ctx.get("player") == player_id
        and not _asn_used(state, player_id)
        and _asn_grant_free(state, player_id)
        # PAX Discretionary Spending: ASN waits until the whole spending menu is
        # finished; ``agendas_pax_4`` re-offers it once the chain closes
        # (C_agendas discretionary-spending/2).
        and not agendas_pax_4.discretionary_chain_open(state)
        and bool(asn_units(state, _registry(), player_id, ctx))
    )


def asn_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The unit, clicked where it stands on the MAP - no "Auto"."""
    options = []
    for value, (position, producer) in asn_units(state, registry, decider, ctx).items():
        where = card_labels.describe_system(state, registry, position)
        planet = None if producer.zone == "space" else producer.zone
        if producer.base_type in registry.planets:  # Mecatol Rex (Custodia Vigilia)
            options.append(oi.option(
                value, f"{card_labels.planet_name(registry, producer.base_type)} "
                       f"(PRODUCTION {producer.per_unit})",
                meta={"position": position, "planet": producer.base_type},
            ))
            continue
        name = unit_name(state, registry, decider, producer.base_type)
        options.append(oi.option(
            value, f"{name} (PRODUCTION {producer.per_unit}) - {where}",
            meta=oi.unit_at(state, decider, producer.base_type, position=position, planet=planet),
        ))
    return [oi.choice("unit", "Unit whose PRODUCTION you resolve", options, always=True)]


@on_event(
    GameEvent.PRODUCTION_USED, Moment.AFTER, HookSource(SOURCE_TECHNOLOGY, ASN), optional=True,
    condition=_asn_ready, inputs=asn_inputs, covers=f"technologies:{ASN}",
    label="Agency Supply Network: resolve another PRODUCTION",
)
def agency_supply_network(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Agency Supply Network: When you resolve a unit's PRODUCTION ability, you may resolve
    another of your unit's PRODUCTION abilities in any system; this ability can be used only once
    per action. Using it means the original PRODUCTION is fully resolved (4, 4.1): an own
    strategy-card production still open is finished by it."""
    registry = _registry()
    chosen = asn_units(state, registry, player_id, ctx).get(str(_params(ctx).get("unit") or ""))
    if chosen is None:
        raise ValueError("Choose another of your units that has PRODUCTION.")
    if not _asn_grant_free(state, player_id):
        raise ValueError("Finish the current production first.")
    if _asn_used(state, player_id):
        raise ValueError("Agency Supply Network can be used only once per action.")
    position, producer = chosen
    active_effects.remove_by_key(state, ASN_USED, owner=player_id)
    active_effects.add_effect(state, ASN_USED, Duration.TURN, owner=player_id, data={
        "action": state.players[player_id].actions_this_turn, "silent": True,
    })
    state.production_grant = ProductionGrant(
        player_id=player_id, position=position, standalone=True, zone=producer.zone,
        producer_types=[producer.base_type], single_unit=True,
        source="Agency Supply Network", restore_used=state.production_used,
    )
    state.production_used = 0
    where = card_labels.describe_system(state, registry, position)
    ability_notes.note(state, player_id, f"technologies:{ASN}", f"resolves PRODUCTION in {where}")


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_TECHNOLOGY, ASN),
    # Literal = ``agendas_pax_4.SPENDING_ASN_AFTER`` (the decorator is evaluated at
    # import time, so it cannot do the local import ``_asn_ready`` does).
    where={"ability": "agendas:spending:asn_after"}, optional=True,
    condition=_asn_ready, inputs=asn_inputs, covers=f"technologies:{ASN}",
    label="Agency Supply Network: resolve another PRODUCTION",
)
def agency_supply_network_after_spending(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """The deferred ASN offer after PAX Discretionary Spending (``agendas_pax_4`` fires it
    once the spending chain has closed, with the agenda's production systems excluded)."""
    agency_supply_network(state, player_id, ctx)


# ============================================================ Xander Alexin Victori III (agent)


@faction_components.window_use("leader", AGENT, standing=True, deferred_cost=True)
def _agent_window(state: GameState, registry: StaticDataRegistry, player_id: str
                  ) -> str | None:
    """Approving another player (RULES.md 62.25): the owner itself just ticks the toggle in its
    payment - the card is exhausted at the spend, not here (F_keleres xander 1)."""
    if state.setup is not None:
        return "Xander Alexin Victori III is used once the game has started."
    if not leaders.is_ready(state, registry, player_id, AGENT):
        return "Xander Alexin Victori III is exhausted."
    return None  # "At any time"


def _everyone(state: GameState, owner: str) -> list[str]:
    return [p for p in state.players if p != owner]


cooperative.register_pull_component("leader", AGENT, _everyone, target="target")


@register_effect_inputs(f"leaders:{AGENT}")
def agent_inputs(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """The player as a chip - no "Auto" (user decision 2026-11-27). The owner is not an option:
    its own payments offer the toggle directly."""
    order = [p for p in state.seating_order if p in state.players] or sorted(state.players)
    return [oi.choice("target", "Player who may spend commodities as trade goods",
                      [oi.option(p, _name(state, p)) for p in order if p != player_id],
                      always=True)]


@register_effect(f"leaders:{AGENT}")
def xander_alexin_victori(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Xander Alexin Victori III: At any time: You may exhaust this card to allow any player to
    spend commodities as if they were trade goods.

    Agreeing to another player's request (boost) only APPROVES that player: Xander stays ready,
    their next payment shows the toggle, and the card is exhausted at the moment they actually
    spend commodities as trade goods - for that single spend only (xander 1, RULES.md 62.25).
    """
    target = str(params.get("target") or "")
    if target not in state.players or target == player_id:
        raise ValueError("Choose another player.")
    active_effects.remove_by_key(state, AGENT_GRANT, owner=target)
    # ⚠️ ASSUMPTION (RULES.md 62.25): an unused approval lapses at the end of the phase.
    active_effects.add_effect(state, AGENT_GRANT, Duration.PHASE, owner=target,
                              data={"by": player_id, "commodities_as_trade_goods": True})
    ability_notes.note(state, player_id, f"leaders:{AGENT}",
                       f"{_name(state, target)} may spend commodities as trade goods "
                       "in their next payment")


def _approved(state: GameState, owner: str, spender: str) -> bool:
    return any(e.key == AGENT_GRANT and e.owner == spender and e.data.get("by") == owner
               for e in state.active_effects)


@register(POINT_PAYMENT_COMMODITIES_AS_TG, HookSource(SOURCE_LEADER, AGENT),
          HookKind.PERMIT, covers=f"leaders:{AGENT}")
def _agent_lends(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Xander is ready and the spender is its owner or a player the owner approved."""
    spender = str(ctx.get("spender") or "")
    if state.setup is not None or not leaders.is_ready(state, _registry(), player_id, AGENT):
        return False
    return spender == player_id or _approved(state, player_id, spender)


@register(POINT_PAYMENT_TRADE_GOODS_SPENT, HookSource(SOURCE_LEADER, AGENT),
          HookKind.PERSISTENT, covers=f"leaders:{AGENT}")
def _agent_spent(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Commodities were just spent as trade goods: Xander is exhausted NOW, for this single
    instance of spending (xander 1); the approval is used up."""
    spender = str(ctx.get("spender") or player_id)
    faction_components.pay_cost(state, _registry(), player_id, "leader", AGENT,
                                {"target": spender})
    # Every approval this Xander gave is used up with the card - also another player's, when the
    # owner spent it themselves (a readied Xander must not revive a stale approval).
    for effect in [
        e for e in state.active_effects
        if e.key == AGENT_GRANT and (e.owner == spender or e.data.get("by") == player_id)
    ]:
        active_effects.remove_effect(state, effect.id)
    who = "" if spender == player_id else f"{_name(state, spender)} "
    ability_notes.note(state, player_id, f"leaders:{AGENT}",
                       f"{who}spent {ctx.get('commodities', 0)} commodities as trade goods")


# ======================================================================= Suffi An (commander)


def _action_card(registry: StaticDataRegistry, card_id: str) -> bool:
    """An action card with a component action ("ACTION:" timing)."""
    spec = registry.catalog.timing_spec(ComponentRef(ComponentCategory.ACTION_CARD, card_id))
    return spec is not None and spec.trigger is TriggerKind.ACTION


def _unlock_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    registry = _registry()
    player = state.players[player_id]
    return (
        ctx.get("player") == player_id
        and COMMANDER in leaders.leaders_of(registry, player)
        and leaders.state_of(state, registry, player_id, COMMANDER) == leaders.LOCKED
        and _action_card(registry, str(ctx.get("component") or ""))
        # Spends 1 trade good as such: raw owned trade goods, never lent commodities.
        and state.players[player_id].trade_goods >= SUFFI_UNLOCK_COST
    )


@on_event(
    GameEvent.COMPONENT_ACTION, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
    optional=True, condition=_unlock_ready, covers=f"unlocks:{COMMANDER}",
    label="Suffi An: spend 1 trade good to unlock",
)
def suffi_an_unlock(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Unlock: Spend 1 trade good after you play an action card that has a component action
    (independent of the card's own costs - suffi-an 1)."""
    economy.spend_as_trade_goods(state, player_id, SUFFI_UNLOCK_COST)
    leaders.unlock(state, _registry(), player_id, COMMANDER)


def _suffi_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id
        and state.phase is Phase.ACTION
        and state.active_player_id == player_id
    )


@on_event(
    GameEvent.COMPONENT_ACTION, Moment.AFTER, HookSource(SOURCE_LEADER, COMMANDER),
    optional=True, condition=_suffi_ready, covers=f"leaders:{COMMANDER}",
    label="Suffi An: perform an additional action",
)
def suffi_an(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Suffi An: After you perform a component action: You may perform an additional action
    (any number of times in a turn - suffi-an 2; dies with the turn - 4)."""
    effect = _effect(state, player_id, SUFFI)
    if effect is None:
        active_effects.add_effect(state, SUFFI, Duration.TURN, owner=player_id,
                                  data={"count": 1})
    else:
        effect.data = {**effect.data, "count": int(effect.data.get("count", 0)) + 1}
    ability_notes.note(state, player_id, f"leaders:{COMMANDER}", "may perform an additional action")


@register(POINT_TURN_ACTIONS, HookSource(SOURCE_EFFECT, SUFFI), HookKind.MODIFY,
          covers=f"leaders:{COMMANDER}")
def _suffi_actions(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> int:
    effect = _effect(state, player_id, SUFFI)
    return int(effect.data.get("count", 0)) if effect is not None else 0


# ======================================================= Kuuasi Aun Jalatai (hero, keleresa)


def _space_combat_side(state: GameState, player_id: str) -> str | None:
    combat = state.active_combat
    if combat is None or combat.kind != "space" or player_id not in (
        combat.attacker, combat.defender
    ):
        return None
    return combat.position


def _controls_planet_in(state: GameState, player_id: str, position: str) -> bool:
    system = state.systems.get(position)
    return system is not None and player_id in system.planet_owners.values()


def _overwing_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    position = _space_combat_side(state, player_id)
    return (
        ctx.get("kind") == "space"
        and position is not None
        and position == str(ctx.get("position") or "")
        and leaders.is_ready(state, _registry(), player_id, KUUASI)
        and _controls_planet_in(state, player_id, position)
    )


_KEEP_FLAGSHIP = "none"
_ESCORTS = ("cruiser", "destroyer")


def _left(state: GameState, player_id: str, base_type: str) -> int:
    left = production.reinforcements_left(state, player_id, base_type)
    return OVERWING_SHIPS if left is None else max(0, min(OVERWING_SHIPS, left))


def _escort_sources(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str
) -> list[dict[str, Any]]:
    """Cruisers / destroyers on the board, for a type with fewer than 2 in reinforcements.
    Value = ``"<base type>|<position>|space"``, one option per ship."""
    options: list[dict[str, Any]] = []
    for base_type in _ESCORTS:
        if _left(state, player_id, base_type) >= OVERWING_SHIPS:
            continue
        for found in board_reinforcements.map_source_options(
            state, registry, player_id, base_type, exclude=f"{position}|space",
        ):
            source = str(found["value"])
            where, _, zone = source.partition("|")
            count = unit_ops.count_in_zone(state.systems[where], zone, player_id, base_type)
            options += [
                oi.option(f"{base_type}|{source}", str(found["label"]),
                          f"{base_type}|{source}#{index}", meta=found.get("meta"))
                for index in range(min(OVERWING_SHIPS, count))
            ]
    return options


def overwing_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Cruisers / destroyers from reinforcements (0-2 together) and - when a type runs out -
    ships clicked on the MAP (overwing 4). Unit choices: no "Auto"."""
    position = str(ctx.get("position") or "")
    fields = [
        oi.number(bt, f"{bt.capitalize()}s from your reinforcements", 0, _left(state, decider, bt))
        for bt in _ESCORTS
    ]
    escorts = _escort_sources(state, registry, decider, position)
    if escorts:
        fields.append(oi.multi(
            "from_board", "Cruisers or destroyers to take from the board", escorts,
            0, OVERWING_SHIPS, hint="Click your ships in systems without your command token.",
        ))
    if board_reinforcements.needs_board_source(state, decider, "flagship"):
        sources = board_reinforcements.map_source_options(
            state, registry, decider, "flagship", exclude=f"{position}|space",
        )
        if sources:
            fields.append(oi.choice(
                "flagship_source", "No flagship in your reinforcements - take it from the board?",
                [oi.option(_KEEP_FLAGSHIP, "Do not move your flagship"), *sources],
                "Click your flagship on the map (system without your command token).",
                always=True,
            ))
    return fields


@on_event(
    GameEvent.COMBAT_ROUND, Moment.START, HookSource(SOURCE_LEADER, KUUASI), optional=True,
    condition=_overwing_ready, inputs=overwing_inputs, covers=f"leaders:{KUUASI}",
    label="Overwing Zeta: place your flagship and up to 2 cruisers or destroyers",
)
def overwing_zeta(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Kuuasi Aun Jalatai - Overwing Zeta: At the start of a round of space combat in a system
    that contains a planet you control: Place your flagship and any combination of up to 2
    cruisers or destroyers from your reinforcements into the active system. Then, purge this
    card. Only while participating (overwing 1), any round (2); the fleet pool counts at once
    (3); an empty reinforcement = a ship from a system without your command token (4)."""
    registry = _registry()
    position = str(ctx.get("position") or "")
    params = _params(ctx)
    counts = {bt: int(params.get(bt) or 0) for bt in _ESCORTS}
    taken = [str(v).partition("|")[::2] for v in params.get("from_board") or []]
    if any(n < 0 for n in counts.values()) or (
        sum(counts.values()) + len(taken) > OVERWING_SHIPS
    ):
        raise ValueError(f"Place up to {OVERWING_SHIPS} cruisers or destroyers in total.")
    for base_type, count in counts.items():
        if count > _left(state, player_id, base_type):
            raise ValueError(f"Not enough {base_type}s in your reinforcements.")
    for base_type, _source in taken:  # only when that type has run out of reinforcements
        if counts.get(base_type, 0) < _left(state, player_id, base_type):
            raise ValueError(f"Place the {base_type}s from your reinforcements first.")
    system = state.systems[position]
    faction_components.pay_cost(state, registry, player_id, "leader", KUUASI)
    placed: Counter[str] = Counter()
    source = str(params.get("flagship_source") or _KEEP_FLAGSHIP)
    if not board_reinforcements.needs_board_source(state, player_id, "flagship"):
        board_reinforcements.place_unit(state, system, "space", player_id, "flagship")
        placed["flagship"] += 1
    elif source != _KEEP_FLAGSHIP:
        board_reinforcements.place_unit(
            state, system, "space", player_id, "flagship", source=source
        )
        placed["flagship"] += 1
    for base_type, count in counts.items():
        if count:
            unit_ops.place_units(state, system, "space", player_id, base_type, count,
                                 UnitCause.PLACED)
            placed[base_type] += count
    for base_type, ship_source in taken:
        board_reinforcements.place_unit(
            state, system, "space", player_id, base_type, source=ship_source
        )
        placed[base_type] += 1
    active_effects.add_effect(state, OVERWING, Duration.TURN, owner=player_id,
                              data={"areas": {position: "keleres_overwing"}, "silent": True})
    ships = ", ".join(
        f"{n} {unit_name(state, registry, player_id, bt)}" for bt, n in placed.items()
    )
    ability_notes.note(state, player_id, f"leaders:{KUUASI}", f"places {ships or 'no ships'}")


# ============================================================ Harka Leeds (hero, keleresm)


@register_effect(f"leaders:{HARKA}")
def erwans_covenant(
    state: GameState, registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Harka Leeds - Erwan's Covenant: ACTION: Reveal cards from the action card deck until you
    reveal 3 action cards that have component actions. Draw those cards and shuffle the rest
    back into the action card deck. Then, purge this card (purge = the leader's cost)."""
    found, _rest = card_draw.reveal_and_draw_matching(
        state, player_id, lambda card: _action_card(registry, card), HARKA_CARDS
    )
    # Only the cards that were DRAWN are public knowledge worth showing; the others go back into
    # the shuffled deck, so listing them in the reveal banner would be noise (user decision
    # 2026-12-01). Other reveals (e.g. Archaeological Expedition) still list what was discarded.
    card_reveal.record(
        state, player_id,
        [RevealedCard(card=c, deck="action", outcome=card_reveal.DRAWN) for c in found],
        source=f"leaders:{HARKA}",
    )
    home = state.players[player_id].home_position
    if home:
        active_effects.add_effect(state, COVENANT, Duration.TURN, owner=player_id,
                                  data={"areas": {str(home): "keleres_covenant"}, "silent": True})
    ability_notes.note(state, player_id, f"leaders:{HARKA}",
                       f"draws {len(found)} action cards with component actions")


# =========================================================== Odlynn Myrr (hero, keleresx)


def _archon_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    agenda = state.agenda
    return (
        agenda_phase.voting_open(state)
        and agenda is not None
        and agenda.step is AgendaStep.VOTE
        and bool(agenda.outcomes)
        and leaders.is_ready(state, _registry(), player_id, ODLYNN)
    )


def archon_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Additional votes and the predicted outcome - no "Auto".

    Representative Government "For": the player cannot cast additional votes, so the form asks only
    for the prediction (user decision 2026-12-03; R62 Odlynn Myrr).
    """
    inputs: list[dict[str, Any]] = []
    if not agenda_phase.no_additional_votes(state, decider):
        inputs.append(
            oi.number("votes", "Additional votes (cast when you vote)", 0, ARCHON_MAX_VOTES)
        )
    inputs.append(
        oi.choice("outcome", "Your prediction",
                  [_outcome_option(state, registry, o) for o in _outcomes(state)], always=True)
    )
    return inputs


@on_event(
    GameEvent.AGENDA_REVEALED, Moment.AFTER, HookSource(SOURCE_LEADER, ODLYNN), optional=True,
    condition=_archon_ready, inputs=archon_inputs, covers=f"leaders:{ODLYNN}",
    label="Operation Archon: additional votes and a prediction",
)
def operation_archon(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Odlynn Myrr - Operation Archon: After an agenda is revealed: You may cast up to 6
    additional votes on this agenda. Predict aloud an outcome of this agenda. For each player
    that abstains or votes for another outcome, gain 1 trade good and 1 command token. Then,
    purge this card.

    Representative Government "For": the votes are 0 (the form has no votes field), the prediction
    and the payout (per player, not per vote) stay - user decision 2026-12-03.
    """
    registry = _registry()
    params = _params(ctx)
    votes = int(params.get("votes") or 0)
    if not 0 <= votes <= ARCHON_MAX_VOTES:
        raise ValueError(f"Cast 0-{ARCHON_MAX_VOTES} additional votes.")
    if agenda_phase.no_additional_votes(state, player_id):
        # Representative Government "For": the form has no votes field; a stale request that still
        # sends one is validated away by `offer_inputs.validate_params` and counts as 0.
        votes = 0
    outcome = str(params.get("outcome") or "")
    if outcome not in _outcomes(state):
        raise ValueError("Predict one of the outcomes of this agenda.")
    faction_components.pay_cost(state, registry, player_id, "leader", ODLYNN)
    agenda = state.agenda
    active_effects.add_effect(state, ARCHON, Duration.AGENDA, owner=player_id, data={
        "votes": votes, "outcome": outcome,
        "agenda": agenda.agenda_id if agenda is not None else "",
    })
    mecatol = _mecatol_position(state, registry)
    if mecatol is not None:
        active_effects.add_effect(state, ARCHON_AREA, Duration.TURN, owner=player_id,
                                  data={"areas": {mecatol: "keleres_archon"}, "silent": True})
    label = _outcome_option(state, registry, outcome)["label"]
    ability_notes.note(state, player_id, f"leaders:{ODLYNN}",
                       f"predicts {label}; {votes} additional votes")


@register(POINT_AGENDA_VOTE_MODIFIER, HookSource(SOURCE_EFFECT, ARCHON), HookKind.MODIFY,
          covers=f"leaders:{ODLYNN}")
def _archon_votes(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """The additional votes are cast together with the Keleres' normal votes (odlynn 1)."""
    effect = _effect(state, player_id, ARCHON)
    if effect is None or int(ctx.get("base_votes") or 0) <= 0:
        return 0
    return int(effect.data.get("votes", 0))


def archon_payout(state: GameState, player_id: str) -> int:
    """Players that abstained or voted for another outcome than predicted (the Keleres too -
    odlynn 2; ⚠️ ASSUMPTION: a player who could not vote counts as abstaining)."""
    effect = _effect(state, player_id, ARCHON)
    agenda = state.agenda
    if effect is None or effect.data.get("done") or agenda is None:
        return 0
    predicted = str(effect.data.get("outcome"))
    return sum(
        1 for pid in state.players
        if not (pid in agenda.votes and agenda.votes[pid].outcome == predicted)
    )


def _archon_pay(state: GameState, player_id: str) -> None:
    count = archon_payout(state, player_id)
    effect = _effect(state, player_id, ARCHON)
    if effect is None or effect.data.get("done"):
        return
    effect.data = {**effect.data, "done": True}
    if count <= 0:
        ability_notes.note(state, player_id, f"leaders:{ODLYNN}", "every player voted as predicted")
        return
    economy.gain_trade_goods(state, player_id, count, cause=ODLYNN)
    tokens = min(count, command_tokens.reinforcements(state, player_id))
    ability_notes.note(state, player_id, f"leaders:{ODLYNN}",
                       f"{count} players did not vote as predicted: {count} trade goods")
    if tokens:
        _fire(state, player_id, {"ability": ARCHON_TOKENS, "target": player_id, "amount": tokens})


def _archon_due(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    effect = _effect(state, player_id, ARCHON)
    return effect is not None and not effect.data.get("done")


@on_event(
    GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER, HookSource(SOURCE_EFFECT, ARCHON),
    condition=_archon_due, covers=f"leaders:{ODLYNN}", label="Operation Archon: payout",
)
def archon_resolved(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    _archon_pay(state, player_id)


@register(POINT_AGENDA_VOIDED, HookSource(SOURCE_EFFECT, ARCHON), HookKind.PERSISTENT,
          covers=f"leaders:{ODLYNN}")
def _archon_voided(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Deadly Plot discards the agenda: the Keleres still gains (odlynn 3)."""
    _archon_pay(state, player_id)


def archon_token_inputs(
    state: GameState, _registry_: StaticDataRegistry, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    amount = min(int(ctx.get("amount") or 0), command_tokens.reinforcements(state, decider))
    return command_tokens.pool_choice_inputs(state, decider, amount)


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
    where={"ability": ARCHON_TOKENS}, decide=True, decider=_decider,
    inputs=archon_token_inputs, label="Operation Archon: command tokens",
)
def archon_tokens(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    amount = min(int(ctx.get("amount") or 0), command_tokens.reinforcements(state, player_id))
    command_tokens.apply_pool_choice(
        state, player_id, amount, [str(p) for p in _params(ctx).get("pools") or []]
    )


# ========================================================================== Keleres Rider


def _rider_key(template: str) -> str:
    return f"promissory_notes:{template}:prediction"


def rider_inputs(
    state: GameState, registry: StaticDataRegistry, _player_id: str
) -> list[dict[str, Any]]:
    return [oi.choice("outcome", "Predicted outcome",
                      [_outcome_option(state, registry, o) for o in _outcomes(state)],
                      always=True)]


def _make_rider(template: str) -> None:
    key = _rider_key(template)
    effect_name = f"promissory_notes:{template}"

    def rider(state: GameState, registry: StaticDataRegistry, player_id: str,
              params: Mapping[str, Any]) -> None:
        """Keleres Rider: After an agenda is revealed: You cannot vote on this agenda. Predict
        aloud an outcome of this agenda. If your prediction is correct, draw 1 action card and
        gain 2 trade goods. Then, return this card to the Keleres player."""
        outcome = str(params.get("outcome") or "")
        if not agenda_phase.voting_open(state) or outcome not in _outcomes(state):
            raise ValueError("Predict one of the outcomes of the agenda being voted on.")
        active_effects.add_effect(state, key, Duration.AGENDA, owner=player_id,
                                  data={"outcome": outcome})
        note = str(params.get("__note") or template)
        promissory_notes.place_in_play(state, player_id, note)  # until the payout
        agenda_phase.block_voter(state, registry, player_id)

    def settle(
        state: GameState,
        registry: StaticDataRegistry,
        player_id: str,
        data: Mapping[str, Any],
        resolved: str,
    ) -> None:
        del registry  # the reward needs no registry lookup
        if str(data.get("outcome")) == resolved:
            card_draw.draw_action_cards(state, player_id, RIDER_ACTION_CARDS)
            economy.gain_trade_goods(state, player_id, RIDER_TRADE_GOODS, cause=template)
            ability_notes.note(state, player_id, effect_name, "the prediction is correct")
        else:
            ability_notes.note(state, player_id, effect_name, "the prediction is wrong")
        _return_rider(state, player_id, template)

    def voided(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
        _return_rider(state, player_id, template)

    def stale(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
        """A new agenda is revealed (Veto) while the note still lies in play: it returns."""
        if _effect(state, player_id, key) is None:
            _return_rider(state, player_id, template)

    register_effect_inputs(effect_name)(rider_inputs)
    register_effect(effect_name)(rider)
    register_prediction(key, template)
    # R_agenda_phase notes/8-9: the rider settles after the agenda effect, in speaker order; a
    # player with several successful riders picks their order (``core.agenda_riders``).
    agenda_riders.register(key, template, settle)
    source = HookSource(SOURCE_PROMISSORY, template)
    register(POINT_AGENDA_VOIDED, source, HookKind.PERSISTENT, covers=effect_name)(voided)
    on_event(GameEvent.AGENDA_REVEALED, Moment.WHEN, source, covers=effect_name,
             label="Keleres Rider: returned")(stale)


def _return_rider(state: GameState, holder: str, template: str) -> None:
    owner = keleres_player(state)
    if template in state.players[holder].promissory_notes_in_play and owner is not None:
        promissory_notes.return_from_play(state, holder, owner, template)


for _template in RIDERS:
    _make_rider(_template)
    promissory_play.any_subject(_template)


# ====================================================================== Artemiris (flagship)


def _flagship_at(state: GameState, player_id: str, position: str) -> bool:
    system = state.systems.get(position)
    return system is not None and system.space_units.get(player_id, {}).get("flagship", 0) > 0


@register(POINT_TACTICAL_ACTIVATION_BLOCKED, HookSource(SOURCE_UNIT, FLAGSHIP),
          HookKind.PERMIT, covers=f"units:{FLAGSHIP}")
def artemiris_blocks(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """A player who cannot spend 2 influence cannot activate the system (artemiris 1)."""
    activator = str(ctx.get("activator") or "")
    return (
        activator != player_id
        and _flagship_at(state, player_id, str(ctx.get("position") or ""))
        and _influence_available(state, _registry(), activator) < ARTEMIRIS_INFLUENCE
    )


def _artemiris_due(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") != player_id and _flagship_at(
        state, player_id, str(ctx.get("position") or "")
    )


@on_event(
    GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, HookSource(SOURCE_UNIT, FLAGSHIP),
    condition=_artemiris_due, covers=f"units:{FLAGSHIP}", label="Artemiris",
)
def artemiris(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Artemiris: Other players must spend 2 influence to activate the system that contains this
    ship. The cost decision stops the action until it is paid (``triggers.unpaid_toll``)."""
    _fire(state, player_id, {
        "ability": ARTEMIRIS_TOLL, "target": str(ctx["player"]), "cost": ARTEMIRIS_INFLUENCE,
        triggers.TOLL: True,
    })


def toll_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    cost = int(ctx.get("cost") or 0)
    return _influence_payment(state, registry, decider, cost, f"Spend {cost} influence.")


def _own_fire(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id


def _pay_toll(state: GameState, ctx: Mapping[str, Any], component: str) -> None:
    payer, cost = str(ctx["target"]), int(ctx["cost"])
    _pay_influence(state, _registry(), payer, cost, _params(ctx))
    ability_notes.note(state, payer, component, f"pays {cost} influence",
                       position=state.active_system)


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_UNIT, FLAGSHIP),
    where={"ability": ARTEMIRIS_TOLL}, decide=True, decider=_decider, condition=_own_fire,
    inputs=toll_inputs, covers=f"units:{FLAGSHIP}", label="Artemiris: spend 2 influence",
)
def artemiris_toll(state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> None:
    _pay_toll(state, ctx, f"units:{FLAGSHIP}")


# ======================================================================= Omniopiares (mech)


def _mechs_on(state: GameState, owner: str, position: str, planet: str) -> int:
    system = state.systems.get(position)
    if system is None:
        return 0
    return int(system.planet_units.get(planet, {}).get(owner, {}).get("mech", 0))


def _paid_planets(state: GameState, committer: str) -> set[str]:
    effect = _effect(state, committer, TOLL_PAID)
    return set(effect.data.get("planets", [])) if effect is not None else set()


def _separate_payments(state: GameState, registry: StaticDataRegistry, player_id: str) -> int:
    """How many SEPARATE payments of 1 influence the player can make (omniopiares 1): each takes
    its own planet or trade good, whatever more it is worth."""
    ready = payment.ready_planet_values(state, registry, player_id, "influence")
    return sum(1 for v in ready.values() if v >= OMNIOPIARES_INFLUENCE) + (
        economy.spendable_trade_goods(state, player_id)
    )


def _mech_payments(
    state: GameState, owner: str, committer: str, position: str, planets: Iterable[str]
) -> dict[str, int]:
    """Planets with the owner's mechs the committer has not paid for yet -> number of mechs."""
    paid = _paid_planets(state, committer)
    return {
        planet: count for planet in sorted(planets)
        if planet not in paid and (count := _mechs_on(state, owner, position, planet)) > 0
    }


@register(POINT_INVASION_COMMIT_BLOCKED, HookSource(SOURCE_UNIT, MECH), HookKind.PERMIT,
          covers=f"units:{MECH}")
def omniopiares_blocks(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """The committer must be able to pay for EVERY planet of this commit."""
    committer = str(ctx.get("committer") or "")
    due = _mech_payments(state, player_id, committer, str(ctx.get("position") or ""),
                         ctx.get("planets") or [])
    return bool(due) and _separate_payments(state, _registry(), committer) < sum(due.values())


def _toll_due(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    # Only a regular Commit Ground Forces: a component invasion (``inv.source``) places its
    # units without that step, so no toll (RULES.md 62.25, user decision 2026-11-30).
    inv = state.invasion
    return inv is not None and not inv.source and inv.attacker != player_id and bool(
        _mech_payments(state, player_id, inv.attacker, inv.position, inv.last_commit)
    )


@on_event(
    GameEvent.UNITS_COMMITTED, Moment.AFTER, HookSource(SOURCE_UNIT, MECH),
    condition=_toll_due, covers=f"units:{MECH}", label="Omniopiares",
)
def omniopiares(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Omniopiares: Other players must spend 1 influence to commit ground forces to the planet
    that contains this unit - one separate payment per mech (omniopiares 1), once per planet and
    invasion. Units a component places without the Commit Ground Forces step pay nothing
    (``_toll_due``)."""
    inv = state.invasion
    if inv is None:
        return
    due = _mech_payments(state, player_id, inv.attacker, inv.position, inv.last_commit)
    planets = sorted(_paid_planets(state, inv.attacker) | set(due))
    active_effects.remove_by_key(state, TOLL_PAID, owner=inv.attacker)
    active_effects.add_effect(state, TOLL_PAID, Duration.INVASION, owner=inv.attacker,
                              data={"planets": planets, "silent": True})
    payments = min(sum(due.values()), _separate_payments(state, _registry(), inv.attacker))
    # All decisions at once: a hook that is being resolved cannot trigger itself again.
    for index in range(payments):
        _fire(state, player_id, {
            "ability": OMNIOPIARES_TOLL, "target": inv.attacker, "cost": OMNIOPIARES_INFLUENCE,
            "mech": index + 1, triggers.TOLL: True,
        })


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_UNIT, MECH),
    where={"ability": OMNIOPIARES_TOLL}, decide=True, decider=_decider, condition=_own_fire,
    inputs=toll_inputs, covers=f"units:{MECH}", label="Omniopiares: spend 1 influence",
)
def omniopiares_toll(state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> None:
    params = _params(ctx)
    if len(params.get("planets") or []) + int(params.get("trade_goods") or 0) > 1:
        raise ValueError("Each Omniopiares is a separate payment: 1 planet or 1 trade good.")
    _pay_toll(state, ctx, f"units:{MECH}")


# ======================================================= I.I.H.Q. Modernization (breakthrough)


def _gained_breakthrough(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    gained = ctx.get("component") == f"breakthroughs:{BREAKTHROUGH}"
    return gained and ctx.get("player") == player_id


@on_event(
    GameEvent.COMPONENT_GAINED, Moment.WHEN, HookSource(SOURCE_FACTION, FACTION),
    condition=_gained_breakthrough, covers=f"breakthroughs:{BREAKTHROUGH}",
    label="I.I.H.Q. Modernization: Custodia Vigilia",
)
def iihq_custodia_vigilia(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """When you gain this card, gain the Custodia Vigilia planet card and its legendary planet
    ability card (the planet card is gained exhausted - custodia-vigilia 1)."""
    control.gain_offboard_planet(state, CUSTODIAN_FAVOUR_PLANET, player_id, exhausted=True)
    ability_notes.note(state, player_id, f"breakthroughs:{BREAKTHROUGH}",
                       "gains the Custodia Vigilia planet card",
                       position=_mecatol_position(state, _registry()),
                       planet=CUSTODIAN_FAVOUR_PLANET)


@register(POINT_NEIGHBORS_EXTRA, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH), HookKind.FORBID,
          covers=f"breakthroughs:{BREAKTHROUGH}")
def iihq_neighbors(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> set[str]:
    """You are neighbors with all players that have units or control planets in or adjacent to
    the Mecatol Rex system (symmetric - iihq 1)."""
    registry = rules_hooks.bound_registry()
    grid = ctx.get("grid")
    presence: Mapping[str, set[str]] = ctx.get("presence") or {}
    mecatol = _mecatol_position(state, registry) if registry is not None else None
    if mecatol is None or grid is None:
        return set()
    found: set[str] = set()
    for position, players in presence.items():
        if position == mecatol or grid.are_adjacent(position, mecatol):
            found |= set(players)
    found.discard(player_id)
    return found
