"""PAX (Absol) agendas - batch 2: ministers, Galactic Crisis Pact, Imperial Arbiter and
Absol's Political Secret (R67 §67.8, R51 §51.9, T-0124).

Every card replaces an official namesake in place, so the official hook is off and this module
registers the Absol text as ``variant=absol`` (R67 §67.8 point 7). An official game never sees
these registrations.

What the batch adds beyond the card texts:

- the shared "resolve the secondary of a strategy card without a command token" is the existing
  ``POINT_STRATEGY_SECONDARY_FREE`` hook (the one official Crisis used through the window
  context); each minister owns it for exactly its strategy card;
- Absol's Political Secret needs the M7 vote: ``core.agenda_phase`` lists the giver's planets on
  the holder's ballot and exhausts them as the giver's (the cap and marker key live there);
- the ministers' extra clauses use the existing central points: PRODUCTION value, the strategy
  token spend, exploration windows, promissory-note transfer and the action budget.

Card texts: ``assets/data/agendas/absol.json``; rulings ``docs/rules_tirules/C_agendas.md`` and
``C_promissory_notes.md``; sources ``docs/rules/R51.md`` §51.9 and ``R67.md`` §67.8.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    action_budget,
    active_effects,
    agenda_phase,
    agenda_tally,
    card_amounts,
    card_draw,
    command_tokens,
    deck_piles,
    exploration,
    exploration_frontier,
    payment,
    promissory_notes,
    promissory_play,
    rules_hooks,
    status_phase,
    strategic_action,
    strategy_phase,
    tactical,
    triggers,
    unit_catalog,
    variants,
)
from src.core.agenda_tally import RESOLVED, TopVoterQuery
from src.core.components import ComponentCategory
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, Phase
from src.core.hooks import agendas_laws as official_laws
from src.core.hooks.action_card_inputs import (
    Input,
    _choice,
    _number,
    _option,
    _player_label,
    _system_label,
)
from src.core.hooks.agendas_common import (
    agenda_source,
    bound_registry,
    covers,
    effect_key,
    effect_source,
    fire_followup,
    is_elected,
    on_outcome,
)
from src.core.hooks.agendas_directives import _crisis as _official_crisis
from src.core.offer_inputs import multi, pairs, when_in
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, on_event, register, register_effect

PAX = variants.ABSOL
_TEMPLATE = "<color>_ps"  # the generic Political Secret template both decks share

# One rule source for the internal follow-up decisions (owned by every player; the condition on
# each hook names who answers). These events are never fired by an official card.
_RULE = rules_hooks.declare_rule_source("agendas:pax:batch2")

# Internal abilities of the multi-step cards.
CRISIS_PRIMARY = "agendas:crisis:pax:primary"

# Effect keys (deferred/used markers of a card).
ARBITER_USED = effect_key("arbiter", "pax_used")
CRISIS_PACT = effect_key("crisis", "pax_pact")


def _war_used_key() -> str:
    return effect_key("minister_war", "pax_action")


WAR_USED = _war_used_key()

# The card numbers are read from the card text (``core.card_amounts``), never kept here.

# The strategy card each minister follows for free (action names from the assets).
_FREE_CARDS: tuple[tuple[str, str], ...] = (
    ("minister_antiquities", "Imperial"),
    ("minister_commerce", "Trade"),
    ("minister_exploration", "Leadership"),
    ("minister_industry", "Construction"),
    ("minister_peace", "Diplomacy"),
    ("minister_policy", "Politics"),
    ("minister_sciences", "Technology"),
    ("minister_war", "Warfare"),
)


def _registry() -> StaticDataRegistry:
    return bound_registry()


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _owner(state: GameState, card: str) -> str | None:
    """The owner of an owner-law (``decks.agenda_laws[card]``), blank-aware."""
    if rules_hooks.laws_blank(state):  # Law's Order blanks every law this turn (RULES.md 62.25)
        return None
    outcome = state.decks.agenda_laws.get(card)
    return outcome if outcome in state.players else None


def _initiative(name: str) -> int:
    """Initiative of a strategy card by its data name (the number lives in the assets)."""
    for card in _registry().strategy_card_set():
        if str(card.name or "").strip().lower() == name.lower():
            return int(card.initiative)
    raise ValueError(f"Unknown strategy card: {name}")  # pragma: no cover - data holds every card


def _card_label(registry: StaticDataRegistry, initiative: int) -> str:
    for card in registry.strategy_card_set():
        if int(card.initiative) == initiative:
            return f"{initiative} {card.name}" if card.name else str(initiative)
    return str(initiative)


# =========================================================================================
# Free secondary of the owner's strategy card (M4, the permit the official Crisis also used)
# =========================================================================================


def _register_free_secondary(card: str, strategy_name: str) -> None:
    def free(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        initiative = int(ctx.get("initiative") or 0)
        return _owner(state, card) == player_id and initiative == _initiative(strategy_name)

    register(
        rules_hooks.POINT_STRATEGY_SECONDARY_FREE,
        agenda_source(card),
        HookKind.PERMIT,
        covers=covers(card),
        variant=PAX,
    )(free)


for _minister, _strategy in _FREE_CARDS:
    _register_free_secondary(_minister, _strategy)


# The only card in this batch that reads "the player who cast the most votes for the elected
# strategy card": a tie goes to the speaker (R67 67.7), like every other PAX "most votes" read.
agenda_tally.declare_top_voter("crisis", [TopVoterQuery(RESOLVED)], variant=PAX)


# =========================================================================================
# Minister of Antiquities - free Imperial secondary; a relic instead of a public objective
# =========================================================================================
# "Whenever the owner of this card may score a public objective, they may choose to draw a relic
# instead." The alternative is a PERMIT read by ``core.status_phase`` (the status step) and by
# the Imperial primary (``strategy_cards.imperial``), so core never names the card.


def antiquities_relic_instead(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """The owner may draw a relic instead of scoring a public objective."""
    return _owner(state, "minister_antiquities") == player_id


# Registered through ``status_phase.SCORE_RELIC_INSTEAD`` (the point lives next to its reader).
register(
    status_phase.SCORE_RELIC_INSTEAD,
    agenda_source("minister_antiquities"),
    HookKind.PERMIT,
    covers=covers("minister_antiquities"),
    variant=PAX,
)(antiquities_relic_instead)


# =========================================================================================
# Minister of Commerce - free Trade secondary; the official TG-per-neighbour clause is kept
# =========================================================================================


def _commerce_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return _owner(state, "minister_commerce") == player_id == ctx.get("player")


on_event(
    GameEvent.COMMODITIES_REPLENISHED,
    Moment.AFTER,
    agenda_source("minister_commerce"),
    condition=_commerce_ready,
    covers=covers("minister_commerce"),
    variant=PAX,
    label="Minister of Commerce",
)(official_laws._commerce)  # noqa: SLF001 (the ONE TG-per-neighbour implementation)


# =========================================================================================
# Minister of Exploration - free Leadership secondary; +1 token on it; explore after a tactic
# =========================================================================================


def _exploration_token_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    return (
        _owner(state, "minister_exploration") == player_id
        and ctx.get("player") == player_id
        and ctx.get("ability") == "secondary"
        and int(ctx.get("initiative") or 0) == _initiative("Leadership")
        and command_tokens.reinforcements(state, player_id) > 0
    )


def _exploration_token_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    del registry
    amount = min(1, command_tokens.reinforcements(state, player_id))
    if amount <= 0:
        return []
    return [
        multi(
            "pools",
            "Pool for the additional command token",
            command_tokens.pool_choice_options(amount),
            amount,
            amount,
        )
    ]


@on_event(
    GameEvent.STRATEGIC_ACTION,
    Moment.AFTER,
    agenda_source("minister_exploration"),
    condition=_exploration_token_ready,
    decide=True,
    inputs=_exploration_token_inputs,
    covers=covers("minister_exploration"),
    variant=PAX,
    label="Minister of Exploration: 1 additional command token",
)
def exploration_extra_token(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """The owner gains 1 additional command token when following Leadership."""
    picks = [str(p) for p in _params(ctx).get("pools") or []]
    command_tokens.apply_pool_choice(state, player_id, 1, picks)
    ability_notes.note(
        state,
        player_id,
        covers("minister_exploration"),
        "gains 1 additional command token from the Leadership secondary",
    )


def _explore_options(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str
) -> list[dict[str, Any]]:
    system = state.systems.get(position)
    if system is None:
        return []
    options: list[dict[str, Any]] = []
    if exploration_frontier.can_explore_frontier(state, player_id, position):
        options.append(_option("frontier", "The frontier token in the active system"))
    for planet, by_player in sorted(system.planet_units.items()):
        if not any(by_player.get(player_id, {}).values()):
            continue
        if not exploration.explorable(registry, planet, state):
            continue
        options.append(_option(
            f"planet:{planet}", f"Planet {planet} (contains your units)",
            ref=("planet", planet),
        ))
    return options


def _explore_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        _owner(state, "minister_exploration") == player_id
        and state.exploration is None
        and ctx.get("player") == player_id
        and bool(
            _explore_options(
                state, _registry(), player_id, str(ctx.get("position") or "")
            )
        )
    )


def _explore_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[Input]:
    options = _explore_options(
        state, registry, player_id, str(ctx.get("position") or "")
    )
    if not options:
        return []
    return [_choice("target", "Planet or frontier token to explore", options)]


@on_event(
    GameEvent.TACTICAL_ACTION,
    Moment.END,
    agenda_source("minister_exploration"),
    condition=_explore_ready,
    optional=True,
    inputs=_explore_inputs,
    covers=covers("minister_exploration"),
    variant=PAX,
    label="Minister of Exploration: explore the active system",
)
def exploration_after_tactical(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """After a tactical action the owner may explore 1 frontier token / their planet."""
    position = str(ctx.get("position") or "")
    target = str(_params(ctx).get("target") or "")
    if target == "frontier":
        exploration_frontier.start_frontier(state, _registry(), player_id, position)
    elif target.startswith("planet:"):
        planet = target.partition(":")[2]
        exploration.start_exploration(state, _registry(), player_id, position, [planet])
    else:
        raise ValueError("Choose a planet or the frontier token ('target').")
    ability_notes.note(
        state,
        player_id,
        covers("minister_exploration"),
        "explores the active system after a tactical action",
        position=position,
    )


# =========================================================================================
# Minister of Industry - free Construction secondary (no token, no placement); docks +4
# =========================================================================================


@register(
    rules_hooks.POINT_PRODUCTION_VALUE,
    agenda_source("minister_industry"),
    HookKind.MODIFY,
    covers=covers("minister_industry"),
    variant=PAX,
)
def industry_production(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """The owner's space docks have PRODUCTION +4 (the PAX dock variants included)."""
    if _owner(state, "minister_industry") != player_id:
        return 0
    return (
        card_amounts.industry_production_bonus(_registry(), "minister_industry")
        if unit_catalog.is_space_dock(str(ctx.get("base_type") or ""), _registry())
        else 0
    )


# =========================================================================================
# Minister of Peace - free Diplomacy secondary; a strategy token + a note to end the turn
# =========================================================================================


def _peace_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    active = state.active_player_id
    if _owner(state, "minister_peace") != player_id or active in (None, player_id):
        return False
    if not official_laws._peace_ready(state, player_id, ctx):  # noqa: SLF001
        return False
    return command_tokens.can_spend_strategy_token(state, player_id) and bool(
        promissory_notes.giveable(state, player_id, active)
    )


def _peace_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    active = state.active_player_id or ""
    inputs = agenda_tally.note_choice(state, registry, player_id, active)
    if not inputs:
        return []
    return [*inputs, *command_tokens.strategy_token_input(state, player_id)]


@on_event(
    GameEvent.SYSTEM_ACTIVATED,
    Moment.AFTER,
    agenda_source("minister_peace"),
    condition=_peace_ready,
    optional=True,
    inputs=_peace_inputs,
    covers=covers("minister_peace"),
    variant=PAX,
    label="Minister of Peace: end the active player's turn",
)
def peace_end_turn(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Spend a strategy token and give the active player a note to end their turn."""
    active = state.active_player_id
    if active is None or active == player_id:
        raise ValueError("The Minister can only end another player's turn.")
    note = str(_params(ctx).get("note") or "")
    if not note:
        raise ValueError("Choose a promissory note to give the active player ('note').")
    source = _params(ctx).get("token_source") or command_tokens.SOURCE_POOL
    command_tokens.spend_strategy_token(state, player_id, source=source)
    promissory_notes.transfer(state, player_id, active, note)
    if action_budget.outside_turn(state, active):
        # C_action_cards/puppets-on-a-string/4: there is no turn to end; the cost is paid.
        return
    ended = tactical.end_tactical_action(state)
    state.adopt(ended)
    action_budget.mark_turn_ended(state)
    ability_notes.note(
        state,
        player_id,
        covers("minister_peace"),
        "ends the active player's turn",
        victim=active,
    )


# =========================================================================================
# Minister of Policy - free Politics secondary; the status-phase action-card deal
# =========================================================================================
# "During the draw action cards step of the status phase, instead of players drawing randomly,
# the owner looks at players + 1 cards, adds 2 to their hand, then gives one to each other
# player. Players that are able to draw more than 1 action card may then draw additional cards,
# as normal." Core offers the deal to the card layer (``status_phase.ACTION_CARD_DEAL``) and
# pauses steps 4-5 until the owner answers; the answer resumes through the ONE public
# ``status_phase.finish_after_action_card_deal``. Cards move through ``core.card_draw`` only, and
# the offer form is shown to the owner alone (the peek), while the status log and the Activity
# feed carry counts, never card ids.
#
# The deal is ONE ``pairs`` form ("take this card, give it to this player"): the minimal answer
# is the full legal assignment (one card per recipient, distinct cards) and every variant the bot
# generator produces is legal, so an all-bot game never stalls (the earlier shape repeated the
# whole pool per recipient and rejected duplicates only on submit).

POLICY_DEAL = status_phase.ACTION_CARD_DEAL  # the core offers the step; one name only


def _policy_owner(state: GameState) -> str | None:
    return _owner(state, "minister_policy")


def _policy_pool_size(state: GameState) -> int:
    """Players + 1 cards: the cards the owner looks at (card text, not a code constant)."""
    return len(state.players) + 1


def _policy_prepare_deck(state: GameState, registry: StaticDataRegistry) -> None:
    """User ruling 2026-12-12: a deck too short to deal is topped up from the discard pile first.

    "If the action deck cannot deal players + 1 cards, shuffle the action card discard pile into
    the deck first, then deal." ``card_draw.reshuffle_action_deck_if_empty`` is THE action-card
    reshuffle, but it only fires on an empty deck, so a short non-empty deck joins the discard
    pile first and the central reshuffle then shuffles deck + discard together - no second
    shuffle implementation. The move goes through the owner API
    (``deck_piles.move_card``/``action_piles``, RULES 43.1a: only the deck modules may write the
    piles); ``move_card`` is pure, so each result is taken over in place via ``state.adopt``.
    Cards move in deck order, so the discard list the reshuffle shuffles is exactly the old
    discard pile followed by the short deck. Idempotent: once prepared the deck holds every
    remaining card, so a second call (the offer form is rebuilt at answer time) does nothing.
    """
    piles = deck_piles.action_piles(state)
    if len(piles.deck) >= _policy_pool_size(state) or not piles.discard:
        return
    for card in piles.deck:
        state.adopt(deck_piles.move_card(state, registry, card, "discard"))
    card_draw.reshuffle_action_deck_if_empty(state)


def _policy_deal_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Only the owner answers."""
    return _policy_owner(state) == player_id


def _policy_deal_owner(state: GameState, _pid: str, _ctx: Mapping[str, Any]) -> str:
    return _policy_owner(state) or ""


def _policy_pool(state: GameState) -> list[str]:
    return list(state.decks.action_card_deck[: _policy_pool_size(state)])


def _action_card_label(registry: StaticDataRegistry, card: str) -> str:
    definition = registry.catalog.get(ComponentCategory.ACTION_CARD, card)
    name = getattr(definition, "name", None) if definition is not None else None
    return str(name) if name else card


def _policy_others(state: GameState, owner: str) -> list[str]:
    return [pid for pid in strategy_phase.speaker_order(state) if pid != owner]


def _policy_deal_inputs(
    state: GameState, registry: StaticDataRegistry, owner: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    # The reshuffle belongs here, before the pool is shown: ``triggers`` builds the form on the
    # live state when the deal is offered (and rebuilds it on a clone at answer time, where the
    # preparation is already done), so the owner peeks at the reshuffled pool and the reshuffle
    # lands in this commit's Activity diff as its own ``deck_reshuffled`` fact.
    _policy_prepare_deck(state, registry)
    pool = _policy_pool(state)
    recipients = _policy_others(state, owner)
    if not recipients:
        return []
    # Deck + discard together may still be short: deal what exists - one card to as many other
    # players as the pool reaches, the owner keeps the rest (possibly none).
    gives = min(len(recipients), len(pool))
    hint = (
        "The deck and discard pile together hold fewer than players + 1 cards: deal what exists."
        if len(pool) < _policy_pool_size(state)
        else ""
    )
    return [
        pairs(
            "deal",
            "Give one action card to each other player",
            [
                _option(card, _action_card_label(registry, card), ref=("actionCard", card))
                for card in pool
            ],
            [_option(pid, _player_label(state, registry, pid)) for pid in recipients],
            gives,
            gives,
            source_label="Action card",
            target_label="Player",
            hint=hint,
        )
    ]


def _policy_assignment(params: Mapping[str, Any]) -> list[tuple[str, str]]:
    """``[(card, receiver)]`` from the form; the values are ``"<card>><receiver>"``."""
    raw = params.get("deal")
    if not isinstance(raw, list):
        return []
    pairs_out: list[tuple[str, str]] = []
    for value in raw:
        card, separator, receiver = str(value).partition(">")
        if not separator or not card or not receiver:
            raise ValueError("Choose one action card and the player it goes to ('deal').")
        pairs_out.append((card, receiver))
    return pairs_out


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": POLICY_DEAL},
    condition=_policy_deal_ready,
    decide=True,
    decider=_policy_deal_owner,
    inputs=_policy_deal_inputs,
    label="Minister of Policy: deal the action cards",
)
def policy_deal(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Deal players + 1 cards: 2 to the owner, one to each other player (one form, one answer)."""
    from src.core import status_phase  # local: status_phase -> strategy_phase -> this module's card

    registry = _registry()
    if _policy_owner(state) != player_id:
        return
    params = _params(ctx)
    _policy_prepare_deck(state, registry)  # already done for the form; idempotent
    pool = _policy_pool(state)
    recipients = _policy_others(state, player_id)
    assignment = _policy_assignment(params)
    given: dict[str, str] = {}
    for card, receiver in assignment:
        if receiver not in recipients:
            raise ValueError("Give a card only to another player ('deal').")
        if card not in pool:
            raise ValueError("Choose one of the dealt action cards ('deal').")
        if receiver in given:
            raise ValueError("Each other player gets exactly one card ('deal').")
        if card in given.values():
            raise ValueError("Each dealt action card goes to one player only ('deal').")
        given[receiver] = card
    expected = min(len(recipients), len(pool))
    if len(given) != expected:
        raise ValueError("Give one action card to every other player ('deal').")
    card_draw.draw_action_cards(state, player_id, len(pool))
    for receiver, card in given.items():
        card_draw.give_action_card(state, player_id, receiver, card)
    left = [card for card in pool if card not in given.values()]
    # "Players that are able to draw more than 1 action card may then draw additional cards."
    dealt: dict[str, int] = {pid: 1 for pid in given}
    dealt[player_id] = len(left)
    for pid in state.players:
        extra = max(
            0,
            rules_hooks.modify(rules_hooks.POINT_STATUS_ACTION_CARDS, state, pid, 1) - 1,
        )
        if extra:
            got = card_draw.draw_action_cards(state, pid, extra)
            if got:
                dealt[pid] = dealt.get(pid, 0) + got
    short = len(pool) < _policy_pool_size(state)
    ability_notes.note(
        state,
        player_id,
        covers("minister_policy"),
        f"deals {len(pool)} action cards instead of the random draw"
        + (
            " (deck and discard pile too short for players + 1: deals what exists)" if short else ""
        ),
    )
    status_phase.finish_after_action_card_deal(state, registry, dealt)


# =========================================================================================
# Minister of Sciences - free Technology secondary; the official no-resources clause is kept
# =========================================================================================

register(
    rules_hooks.POINT_TECHNOLOGY_SC_FREE,
    agenda_source("minister_sciences"),
    HookKind.PERMIT,
    covers=covers("minister_sciences"),
    variant=PAX,
)(official_laws._sciences)  # noqa: SLF001 (the ONE Technology-card no-resources point)


# =========================================================================================
# Minister of War - free Warfare secondary; ACTION: exhaust + a strategy token to lift a token
# =========================================================================================


def _war_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        state.phase is Phase.ACTION
        and state.active_player_id == player_id == ctx.get("player")
        and _owner(state, "minister_war") == player_id
        and not active_effects.has_effect(state, player_id, WAR_USED)
        and command_tokens.can_spend_strategy_token(state, player_id)
        and any(player_id in system.command_tokens for system in state.systems.values())
    )


def _war_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    options = [
        _option(position, _system_label(registry, system))
        for position, system in sorted(state.systems.items())
        if player_id in system.command_tokens
    ]
    if not options:
        return []
    return [
        _choice("position", "System with your command token", options),
        *command_tokens.strategy_token_input(state, player_id),
    ]


@on_event(
    GameEvent.TURN,
    Moment.START,
    agenda_source("minister_war"),
    condition=_war_ready,
    optional=True,
    inputs=_war_inputs,
    covers=covers("minister_war"),
    variant=PAX,
    label="Minister of War: remove one of your command tokens",
)
def war_action(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """ACTION: exhaust the law and spend a strategy token to lift one of your board tokens."""
    position = str(_params(ctx).get("position") or "")
    system = state.systems.get(position)
    if system is None or player_id not in system.command_tokens:
        raise ValueError("Choose a system with your command token ('position').")
    source = _params(ctx).get("token_source") or command_tokens.SOURCE_POOL
    action_budget.require_free_action(state, player_id)
    command_tokens.spend_strategy_token(state, player_id, source=source)
    # The card is a component action: it consumes the player's action for this turn.
    action_budget.register_action(state, player_id, component="agendas:minister_war")
    triggers.fire(
        state,
        GameEvent.COMPONENT_ACTION,
        Moment.AFTER,
        subject=player_id,
        ctx={"player": player_id, "component": "agendas:minister_war"},
    )
    command_tokens.remove_from_board(state, state.systems[position], player_id)
    active_effects.add_effect(state, WAR_USED, Duration.ROUND, owner=player_id)
    ability_notes.note(
        state,
        player_id,
        covers("minister_war"),
        "removes one of their command tokens from the board",
        position=position,
    )


# =========================================================================================
# Galactic Crisis Pact - free secondary of the elected card; the top voter may buy the primary
# =========================================================================================

@on_outcome("crisis", once=True, variant=PAX, label="Galactic Crisis Pact")
def crisis_pact(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The official free-secondary window, plus the top voter's alternative primary.

    The marker remembers who the top voter is and whether they already followed the secondary;
    the primary offer is created only when the secondary window closes (T-0124 review).
    """
    _official_crisis(state, player_id, ctx)  # noqa: SLF001
    initiative = int(ctx.get("outcome") or 0)
    if not initiative:
        return
    top = agenda_tally.top_voter(state, str(initiative))
    if top is None:
        return
    active_effects.add_effect(
        state,
        CRISIS_PACT,
        Duration.PHASE,
        data={"initiative": initiative, "top": top, "followed": ""},
    )


def _crisis_effect(state: GameState) -> Any:
    for effect in state.active_effects:
        if effect.key == CRISIS_PACT:
            return effect
    return None


@on_event(
    GameEvent.STRATEGIC_ACTION,
    Moment.AFTER,
    effect_source("crisis", "pax_pact"),
    condition=lambda s, p, c: _is_top_follower(s, p, c),
    covers=covers("crisis"),
    variant=PAX,
    label="Galactic Crisis Pact: the top voter followed",
)
def crisis_followed(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Remember that the top voter resolved the free secondary (no primary for them then)."""
    del ctx
    effect = _crisis_effect(state)
    if effect is not None:
        effect.data["followed"] = player_id


def _is_top_follower(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if ctx.get("ability") != "secondary" or ctx.get("player") != player_id:
        return False
    effect = _crisis_effect(state)
    if effect is None:
        return False
    return (
        str(effect.data.get("top")) == player_id
        and int(ctx.get("initiative") or 0) == int(effect.data.get("initiative") or 0)
    )


def _crisis_close_applies(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    del player_id
    effect = _crisis_effect(state)
    if effect is None:
        return False
    return int(ctx.get("initiative") or 0) == int(effect.data.get("initiative") or 0)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": strategic_action.SECONDARY_CLOSED},
    condition=_crisis_close_applies,
    label="Galactic Crisis Pact: the top voter may resolve the primary",
)
def crisis_close(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The secondary window closed: the top voter (who did not follow) may buy the primary."""
    del ctx
    effect = _crisis_effect(state)
    if effect is None:
        return
    top = str(effect.data.get("top") or "")
    initiative = int(effect.data.get("initiative") or 0)
    followed = bool(effect.data.get("followed"))
    # The marker lives only for its own secondary window: remove it even when the top voter
    # followed, so a later agenda's Crisis Pact is never read against a stale marker.
    active_effects.remove_effect(state, effect.id)
    if (
        not followed
        and top in state.players
        and command_tokens.can_spend_strategy_token(state, top)
    ):
        fire_followup(
            state, CRISIS_PRIMARY, top, {"player": top, "initiative": initiative}
        )


def _crisis_primary_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    return (
        player_id == ctx.get("player")
        and command_tokens.can_spend_strategy_token(state, player_id)
    )


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _RULE,
    where={"ability": CRISIS_PRIMARY},
    condition=_crisis_primary_ready,
    optional=True,
    inputs=lambda state, _registry, player_id, _ctx: command_tokens.strategy_token_input(
        state, player_id
    ),
    label="Galactic Crisis Pact: resolve the primary instead",
)
def crisis_primary(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Spend 1 strategy token and resolve the elected strategy card's primary ability."""
    initiative = int(ctx.get("initiative") or 0)
    if not initiative:
        raise ValueError("No elected strategy card to resolve.")
    if state.pending_strategy is not None:
        raise ValueError("Another primary ability is already being resolved.")
    source = _params(ctx).get("token_source") or command_tokens.SOURCE_POOL
    command_tokens.spend_strategy_token(state, player_id, source=source)
    strategic_action.begin_overrule_primary(
        state, _registry(), player_id, initiative
    )
    ability_notes.note(
        state,
        player_id,
        covers("crisis"),
        "pays a strategy token and resolves the elected primary ability",
    )


# =========================================================================================
# Imperial Arbiter - the elected player gains the card and gives notes in vote order
# =========================================================================================


@on_outcome(
    "arbiter", condition=is_elected, variant=PAX, label="Imperial Arbiter"
)
def arbiter_elected(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Give one note (from most votes to least) to every other player who voted for them."""
    voters = [
        pid
        for pid in agenda_tally.voters_ranked(state, player_id)
        if pid != player_id
    ]
    agenda_tally.queue_notes(state, "arbiter", player_id, voters)


def _arbiter_targets(state: GameState, player_id: str) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for other, player in sorted(state.players.items()):
        if other == player_id:
            continue
        found.extend((int(card), other) for card in player.strategy_cards)
    return found


def _arbiter_limits() -> tuple[int, int]:
    """``(command token cost, influence cap)`` from the Arbiter card text."""
    return card_amounts.arbiter_swap_amounts(_registry(), "arbiter")


def _arbiter_pax_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    if not official_laws._arbiter_ready(state, player_id, ctx):  # noqa: SLF001
        return False
    if active_effects.has_effect(state, player_id, ARBITER_USED):
        return False
    targets = _arbiter_targets(state, player_id)
    if not targets:
        return False
    _token_cost, max_influence = _arbiter_limits()
    cheapest = min(initiative for initiative, _owner_id in targets)
    return (
        command_tokens.can_spend_strategy_token(state, player_id)
        and cheapest <= max_influence
        and payment.can_pay(state, _registry(), player_id, "influence", cheapest)
    )


def _arbiter_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    _token_cost, max_influence = _arbiter_limits()
    own = sorted(state.players[player_id].strategy_cards)
    targets = [
        (initiative, owner)
        for initiative, owner in _arbiter_targets(state, player_id)
        if initiative <= max_influence
        and payment.can_pay(state, registry, player_id, "influence", initiative)
    ]
    if not own or not targets:
        return []
    cheapest = min(initiative for initiative, _owner in targets)
    inputs: list[Input] = [
        _choice(
            "mine",
            "Your strategy card to swap out",
            [_option(str(card), _card_label(registry, card)) for card in own],
        ),
        _number(
            "influence",
            f"Influence to spend ({cheapest}-{max_influence}; caps the other card's initiative)",
            cheapest,
            max_influence,
        ),
        _choice(
            "swap",
            "Strategy card to take",
            [
                _option(
                    f"{initiative}|{owner}",
                    f"{_card_label(registry, initiative)} - "
                    f"{_player_label(state, registry, owner)}",
                )
                for initiative, owner in sorted(targets)
            ],
        ),
    ]
    # One payment block per possible amount; only the chosen amount's block applies.
    for amount in range(cheapest, max_influence + 1):
        inputs += payment.payment_inputs(
            state, registry, player_id, "influence", amount,
            when=when_in("influence", amount),
        )
    inputs += command_tokens.strategy_token_input(state, player_id)
    return inputs


@on_event(
    GameEvent.STRATEGY_CARD_CHOSEN,
    Moment.AFTER,
    agenda_source("arbiter"),
    condition=_arbiter_pax_ready,
    optional=True,
    inputs=_arbiter_inputs,
    covers=covers("arbiter"),
    variant=PAX,
    label="Imperial Arbiter",
)
def arbiter_swap(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Spend 1 token + up to 8 influence to take a strategy card by its initiative."""
    token_cost, max_influence = _arbiter_limits()
    params = _params(ctx)
    mine = int(str(params.get("mine") or 0))
    influence = int(params.get("influence") or 0)
    raw = str(params.get("swap") or "")
    initiative_raw, _, other = raw.partition("|")
    initiative = int(initiative_raw or 0)
    if not 1 <= influence <= max_influence:
        raise ValueError(f"Spend 1-{max_influence} influence ('influence').")
    if initiative < 1 or initiative > influence:
        raise ValueError(
            "Choose a strategy card with an initiative no higher than the influence spent."
        )
    them = state.players.get(other)
    if them is None or other == player_id:
        raise ValueError("Choose another player's strategy card ('swap').")
    if mine not in state.players[player_id].strategy_cards or initiative not in them.strategy_cards:
        raise ValueError("Choose strategy cards you both currently hold ('mine', 'swap').")
    planets = [str(p) for p in params.get("planets") or ()]
    trade_goods = int(params.get("trade_goods") or 0)
    paid = payment.validate_payment(
        state, _registry(), player_id, "influence", planets, trade_goods
    )
    if paid < influence or paid > max_influence:
        raise ValueError(
            f"Spend {influence}-{max_influence} influence (you chose {paid})."
        )
    if initiative > paid:
        raise ValueError(
            "Choose a strategy card with an initiative no higher than the influence spent."
        )
    source = params.get("token_source") or command_tokens.SOURCE_POOL
    for _ in range(token_cost):
        command_tokens.spend_strategy_token(state, player_id, source=source)
    payment.apply_payment(state, player_id, planets, trade_goods)
    official_laws.swap_strategy_cards(  # noqa: SLF001 (the ONE swap both cards use)
        state, player_id, mine, other, initiative
    )
    active_effects.add_effect(state, ARBITER_USED, Duration.PHASE, owner=player_id)
    ability_notes.note(
        state,
        player_id,
        covers("arbiter"),
        "swaps a strategy card with a strategy token and influence",
        victim=other,
    )


# =========================================================================================
# Absol's Political Secret (promissory note) - vote with up to 3 of the giver's planets
# =========================================================================================


def _pax_political_secret_note(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> tuple[str, str] | None:
    """``(note id, giver)`` of a held Absol's Political Secret whose giver has a planet to use."""
    player = state.players.get(player_id)
    if player is None:
        return None
    for note_id in player.private.promissory_notes:
        try:
            template, owner = promissory_play.resolve(state, registry, note_id)
        except ValueError:  # pragma: no cover - ids in a hand always resolve
            continue
        if template != _TEMPLATE or owner not in state.players:
            continue
        if any(
            not row["exhausted"]
            for row in agenda_phase.voting_planets(state, registry, owner)
        ):
            return note_id, owner
    return None


@promissory_play.condition(_TEMPLATE, variant=PAX)
def _political_secret_condition(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    _window: Any,
) -> str | None:
    """A real choice: the giver owns at least 1 ready planet with influence."""
    if _pax_political_secret_note(state, registry, player_id) is None:
        return "The other player has no readied planet that could vote."
    return None


@register_effect(f"promissory_notes:{_TEMPLATE}", variant=PAX)
def absol_political_secret(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    params: Mapping[str, Any],
) -> None:
    """When you cast votes: exhaust up to 3 of the giver's planets and vote as if you held them."""
    owner = params.get("__owner")
    if owner not in state.players or owner == player_id:
        raise ValueError("The other player of this note is not in the game.")
    if not any(
        not row["exhausted"]
        for row in agenda_phase.voting_planets(state, registry, str(owner))
    ):
        raise ValueError("The other player has no readied planet that could vote.")
    active_effects.add_effect(
        state,
        promissory_play.effect_key(_TEMPLATE),
        Duration.AGENDA,
        owner=player_id,
        data={"giver": owner},
    )
    ability_notes.note(
        state,
        player_id,
        f"promissory_notes:{_TEMPLATE}",
        "plays Political Secret",
        victim=str(owner),
    )
