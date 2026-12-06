"""Control tokens on a law in play (PAX Absol, T-0125) - THE one place they change.

Some Absol laws (``articles_war``, ``checks``, ``travel_ban``, ``sanctions``, ``regulations``,
``warrant``, ``limits``) place a player's **control tokens** on the law card and read them later.
The engine has no control-token inventory anywhere (the Firmament plot cards keep seats, not
counts), so this module records only what the cards need:

- ``DecksState.agenda_law_tokens`` = ``{law id: {player id: count}}``. A token is placed "from
  reinforcements" and comes back to the player when it is spent or when the law leaves play
  (``clear`` from ``agenda_phase.remove_law``); no per-player supply is tracked anywhere, so the
  bookkeeping is exactly the tokens lying on law cards.
- A card may let a token holder **ignore the law** for a while (Articles of War during a tactical
  action, Enforced Travel Ban / Nexus Sovereignty for the active player's turn); that is a normal
  ``ActiveEffect`` owned by the ignoring player, read here by ``ignores``.
- Checks and Balances lets the holder discard a token to **keep a strategy card** they would
  otherwise give away; the marker is read by ``strategy_phase.pick_strategy_card``.

The card texts are the Absol agenda cards read through the registry catalog (R51 §51.10); the
spends are the same ``POST /agenda/law-token/spend`` route the bot uses. An official game never
creates any of these records or effects.
"""

from __future__ import annotations

from src.core import ability_notes, active_effects, agenda_tally, nexus, payment, variants
from src.core.game_events import Duration
from src.core.game_state import GameState, Phase
from src.core.registry import StaticDataRegistry

# Ignore marker of a law (effect owner = the player who ignores it).
_IGNORE_SUFFIX = ":pax_ignore"
# Checks and Balances: the marker that keeps the next chosen strategy card.
CHECKS_KEEP_KEY = "agendas:checks:pax_keep"

# The laws whose "For" outcome places control tokens (the number lives in ``card_amounts``).
TOKEN_LAWS: frozenset[str] = frozenset(
    {
        "articles_war",
        "checks",
        "travel_ban",
        "sanctions",
        "regulations",
        "warrant",
        "absol_limits",
    }
)

# Influence clause of Nexus Sovereignty ("spend 1 influence at any time").
_NEXUS = "nexus"


def _law_in_play(state: GameState, law: str) -> bool:
    return law in state.decks.agenda_laws


def _record(state: GameState, law: str) -> dict[str, int]:
    """The token record of ``law``; a law not in play reads empty (stale saves stay silent)."""
    if not _law_in_play(state, law):
        return {}
    return state.decks.agenda_law_tokens.get(law, {})


def tokens(state: GameState, law: str) -> dict[str, int]:
    """``{player id: count}`` of the control tokens on ``law`` (empty when it is not in play)."""
    return dict(_record(state, law))


def count(state: GameState, law: str, player_id: str) -> int:
    """How many control tokens ``player_id`` has on ``law``."""
    return int(_record(state, law).get(player_id, 0))


def holders(state: GameState, law: str) -> list[str]:
    """Players with at least 1 control token on ``law`` (player id order, deterministic)."""
    return sorted(pid for pid, n in _record(state, law).items() if n > 0)


def place(state: GameState, law: str, player_id: str, amount: int = 1) -> None:
    """Places ``amount`` of ``player_id``'s control tokens on ``law`` (MUTATES).

    Raises:
        ValueError: The law is not in play or the amount is not positive.
    """
    if amount <= 0:
        raise ValueError("A law token placement must be positive.")
    if not _law_in_play(state, law):
        raise ValueError(f"{law} is not a law in play.")
    record = dict(state.decks.agenda_law_tokens.get(law, {}))
    record[player_id] = int(record.get(player_id, 0)) + amount
    state.decks.agenda_law_tokens = {**state.decks.agenda_law_tokens, law: record}


def discard(state: GameState, law: str, player_id: str, amount: int = 1) -> int:
    """Takes ``amount`` tokens off ``law`` back to the player; returns how many really left.

    A token spent when the player has none is refused with ``ValueError`` (the caller checks
    first; this keeps a wrong route answer out of the state).
    """
    if amount <= 0:
        raise ValueError("A law token discard must be positive.")
    record = dict(_record(state, law))
    have = int(record.get(player_id, 0))
    if have < amount:
        raise ValueError(f"{player_id} has no control token on {law} to discard.")
    left = have - amount
    if left:
        record[player_id] = left
    else:
        record.pop(player_id, None)
    laws = dict(state.decks.agenda_law_tokens)
    if record:
        laws[law] = record
    else:
        laws.pop(law, None)
    state.decks.agenda_law_tokens = laws
    return amount


def clear(state: GameState, law: str) -> None:
    """Returns every control token of ``law`` (the law left play; MUTATES)."""
    if law in state.decks.agenda_law_tokens:
        state.decks.agenda_law_tokens = {
            key: value
            for key, value in state.decks.agenda_law_tokens.items()
            if key != law
        }


def ignore_key(law: str) -> str:
    """Effect key of "this player ignores ``law``" (``agendas:<id>:pax_ignore``)."""
    return f"agendas:{law}{_IGNORE_SUFFIX}"


def ignores(state: GameState, law: str, player_id: str | None) -> bool:
    """Does ``player_id`` ignore ``law`` right now (a token / influence was spent)?"""
    if player_id is None:
        return False
    return active_effects.has_effect(state, player_id, ignore_key(law))


def ignore(
    state: GameState,
    law: str,
    player_id: str,
    scope: Duration,
    *,
    spender: str | None = None,
) -> None:
    """Marks ``player_id`` as ignoring ``law`` for ``scope`` (MUTATES)."""
    active_effects.add_effect(
        state,
        ignore_key(law),
        scope,
        owner=player_id,
        data={"silent": True, "spender": spender or player_id},
    )


def keeps_chosen_card(state: GameState, player_id: str) -> bool:
    """Did ``player_id`` spend a Checks and Balances token to keep the next chosen card?"""
    return active_effects.has_effect(state, player_id, CHECKS_KEEP_KEY)


def take_keep_chosen_card(state: GameState, player_id: str) -> bool:
    """Consumes the Checks and Balances keep marker; ``True`` when it was there (MUTATES)."""
    held = active_effects.effects_for(state, player_id, CHECKS_KEEP_KEY)
    for effect in held:
        active_effects.remove_effect(state, effect.id)
    return bool(held)


# --- The spend action -------------------------------------------------------------------------


def _require_token(state: GameState, law: str, player_id: str) -> None:
    if not _law_in_play(state, law):
        raise ValueError(f"{law} is not a law in play.")
    if count(state, law, player_id) <= 0:
        raise ValueError(f"You have no control token on {law}.")


def _articles_ready(state: GameState, _law: str, _player: str) -> bool:
    """A token holder may ignore Articles of War during a running tactical action."""
    return state.tactical_step is not None


def _articles_apply(state: GameState, law: str, player_id: str) -> None:
    # "ignore the effects of this law during that tactical action": it ends for EVERY player
    # whose mechs fight in it, not only for the spender.
    for pid in state.players:
        ignore(state, law, pid, Duration.TACTICAL_ACTION, spender=player_id)


def _travel_ready(state: GameState, _law: str, _player: str) -> bool:
    """Enforced Travel Ban: at any time of an ACTION turn."""
    return state.phase is Phase.ACTION and state.active_player_id in state.players


def _travel_apply(state: GameState, law: str, player_id: str) -> None:
    active = state.active_player_id or player_id
    ignore(state, law, active, Duration.TURN, spender=player_id)


def _checks_ready(state: GameState, _law: str, player_id: str) -> bool:
    """Checks and Balances: only on the pick of a player who has no strategy card yet."""
    from src.core import strategy_phase  # local: strategy_phase imports this module

    return (
        state.phase is Phase.STRATEGY
        and strategy_phase.next_strategy_picker(state) == player_id
        and not state.players[player_id].strategy_cards
        and not keeps_chosen_card(state, player_id)
    )


def _checks_apply(state: GameState, _law: str, player_id: str) -> None:
    active_effects.add_effect(
        state, CHECKS_KEEP_KEY, Duration.PHASE, owner=player_id, data={"silent": True}
    )


# (law -> (can spend now, effect the spend creates)). One table so the route and the bot agree.
_TOKEN_SPENDS = {
    "articles_war": (_articles_ready, _articles_apply),
    "travel_ban": (_travel_ready, _travel_apply),
    "checks": (_checks_ready, _checks_apply),
}


def can_spend(state: GameState, law: str, player_id: str) -> bool:
    """Is the control-token spend of ``law`` legal for ``player_id`` right now?"""
    rule = _TOKEN_SPENDS.get(law)
    registry = _registry()
    return (
        rule is not None
        and registry is not None
        # The tokens exist only under the Absol text of the card (R67 §67.8 point 7).
        and agenda_tally.card_variant_active(registry, law, variants.ABSOL)
        and count(state, law, player_id) > 0
        and rule[0](state, law, player_id)
    )


def spendable(state: GameState, player_id: str) -> list[str]:
    """Laws whose control-token spend ``player_id`` may use right now (sorted, for the bot)."""
    return sorted(
        law for law in TOKEN_LAWS if can_spend(state, law, player_id)
    )


def spend(
    state: GameState, law: str, player_id: str
) -> None:
    """Discards 1 control token of ``player_id`` from ``law`` and applies the ignore/keep step.

    The card text of each law names what the token buys; this is the ONE dispatch. Mutates
    ``state`` (the caller works on a clone) and leaves an Activity note.

    Raises:
        ValueError: The law does not use a token spend, no token is held, or the law cannot be
            ignored now.
    """
    rule = _TOKEN_SPENDS.get(law)
    if rule is None:
        raise ValueError(f"{law} has no control-token spend.")
    _require_token(state, law, player_id)
    _, apply = rule
    if not can_spend(state, law, player_id):
        raise ValueError(f"You cannot spend a control token on {law} right now.")
    discard(state, law, player_id)
    apply(state, law, player_id)
    ability_notes.note(
        state,
        player_id,
        f"agendas:{law}",
        "discards a control token on the law",
    )


# --- Nexus Sovereignty: the Mallice owner spends influence ------------------------------------

_MALLICE = nexus.ACTIVE_PLANET_ID


def mallice_owner(state: GameState) -> str | None:
    """The player who controls Mallice (Nexus Sovereignty's influence clause), if any."""
    for system in state.systems.values():
        owner = system.planet_owners.get(_MALLICE)
        if owner in state.players:
            return owner
    return None


def can_spend_nexus(state: GameState, player_id: str) -> bool:
    """May ``player_id`` pay 1 influence for the active player to ignore Nexus Sovereignty?"""
    registry = _registry()
    if registry is None or state.active_player_id not in state.players:
        return False
    # Official Nexus Sovereignty has no influence clause: only the Absol card is spendable.
    if not agenda_tally.card_variant_active(registry, _NEXUS, variants.ABSOL):
        return False
    if mallice_owner(state) != player_id:
        return False
    if state.decks.agenda_laws.get(_NEXUS) != "for":
        return False
    from src.core import card_amounts

    cost = card_amounts.law_influence_cost(registry, _NEXUS)
    return payment.can_pay(state, registry, player_id, "influence", cost)


def spend_nexus(
    state: GameState, player_id: str, params: dict[str, object]
) -> None:
    """Mallice's owner pays the card's influence; the active player ignores the law this turn."""
    registry = _registry()
    if registry is None or not can_spend_nexus(state, player_id):
        raise ValueError("Only the controller of Mallice can pay to ignore Nexus Sovereignty now.")
    from src.core import card_amounts

    cost = card_amounts.law_influence_cost(registry, _NEXUS)
    payment.pay_cost(state, registry, player_id, params, "influence", cost)
    active = state.active_player_id
    if active not in state.players:  # pragma: no cover - guarded above
        raise ValueError("There is no active player to protect.")
    ignore(state, _NEXUS, active, Duration.TURN, spender=player_id)
    ability_notes.note(
        state,
        player_id,
        f"agendas:{_NEXUS}",
        "pays influence so the active player ignores Nexus Sovereignty",
        victim=active,
    )


def _registry() -> StaticDataRegistry | None:
    from typing import cast

    from src.core import rules_hooks

    return cast("StaticDataRegistry | None", rules_hooks.bound_registry())


def spend_law(
    state: GameState,
    player_id: str,
    law: str,
    params: dict[str, object] | None = None,
) -> GameState:
    """The ONE spend entry point of the route and the bot (MUTATES ``state`` and returns it).

    ``nexus`` pays its influence (``params`` = the payment form); every other card discards a
    control token. Raises ``ValueError`` when the spend is not legal now.
    """
    if law == _NEXUS:
        spend_nexus(state, player_id, dict(params or {}))
        return state
    spend(state, law, player_id)
    return state
