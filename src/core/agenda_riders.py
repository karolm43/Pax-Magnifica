"""Successful agenda riders: who resolves first, and settling them one at a time.

``R_agenda_phase`` notes/8-9: riders resolve AFTER the agenda is fully resolved, in speaker
order; if one player predicted several riders correctly, that player chooses the order in which
they resolve, one at a time, and every other player has the opportunity to resolve an ability
between each of them.

The prediction itself is a persistent effect (``ActiveEffect`` with ``data["outcome"]``) created
by the rider's component (``core/hooks/reactions_agenda.py`` for action cards and the Keleres
Rider promissory note). This module:

* keeps the ``effect key -> settle callback`` registry (the hook layer registers, the agenda
  phase calls - the same direction as ``reactions_agenda.register_prediction``);
* queues the predictions of the resolved agenda (``collect``);
* settles the ones whose order needs no choice (``settle_available``) and leaves the state
  waiting for the chooser when a player has 2+ successful riders left (``options`` / ``choose``).

The module is pure (``state -> state``) and knows nothing about HTTP or specific cards; the
reward (the card text) stays in the hook modules.

Between two riders the game holds a committed state (one rider per call), so any ability that
reacts to a rider's effect is resolved before the chooser picks the next one: the choice is
blocked while a timing window is open (``timing.require_no_open_window``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from src.core import active_effects, timing, triggers, variants
from src.core.game_state import ActiveEffect, GameState, PendingRider

if TYPE_CHECKING:  # pragma: no cover - typing only
    from src.core.registry import StaticDataRegistry

# Resolves ONE rider: ``(state, registry, player_id, effect data, resolved outcome)``.
SettleFn = Callable[
    [GameState, "StaticDataRegistry", str, Mapping[str, Any], str], None
]

# effect key -> card id (``action_cards:imp_rider`` -> ``imp_rider``; the Keleres Rider note
# ``promissory_notes:ridera:prediction`` -> ``ridera``).
_CARDS: dict[str, str] = {}
_SETTLERS: dict[str, SettleFn] = {}
# PAX versions: (źródło modułu, effect key) -> card id / settle callback (R67.8).
_VARIANT_CARDS: dict[tuple[str, str], str] = {}
_VARIANT_SETTLERS: dict[tuple[str, str], SettleFn] = {}


def _active[V](
    official: Mapping[str, V],
    by_variant: Mapping[tuple[str, str], V],
    registry: StaticDataRegistry | None,
    effect_key: str,
) -> list[V]:
    """Registrations in play for an effect key (official first, then the variant delta)."""
    if registry is None:
        from src.core import rules_hooks  # call sites without a registry

        registry = rules_hooks.bound_registry()
    if registry is None:
        entry = official.get(effect_key)
        return [entry] if entry is not None else []
    # The rider's component key IS the effect key (``action_cards:const_rider``).
    return variants.active_entries(
        registry, effect_key, official.get(effect_key), by_variant, effect_key
    )


def register(
    effect_key: str, card_id: str, settle: SettleFn, *, variant: str | None = None
) -> None:
    """Registers a prediction component: its public card id and how its reward is settled.

    ``variant`` = źródło modułu wariantu (``variants.entry_active``, R67.8).
    """
    if variant is None:
        _CARDS[effect_key] = card_id
        _SETTLERS[effect_key] = settle
    else:
        _VARIANT_CARDS[(variant, effect_key)] = card_id
        _VARIANT_SETTLERS[(variant, effect_key)] = settle


def card_for(registry: StaticDataRegistry | None, effect_key: str) -> str | None:
    """Effective public card id of a prediction (``None`` = not a rider / replaced in PAX)."""
    entries = _active(_CARDS, _VARIANT_CARDS, registry, effect_key)
    return entries[-1] if entries else None


def _active_keys(registry: StaticDataRegistry | None) -> set[str]:
    """Effect keys of prediction components in play."""
    keys = set(_CARDS) | {key for _variant, key in _VARIANT_CARDS}
    return {key for key in keys if card_for(registry, key) is not None}


def withhold(
    state: GameState, registry: StaticDataRegistry | None = None
) -> list[ActiveEffect]:
    """Takes the prediction effects out of ``active_effects`` (MUTATES).

    ``AGENDA_OUTCOME_RESOLVED``/AFTER expires every ``AGENDA`` effect, and riders are settled
    after that pass - the caller holds them with :func:`restore` so the successful predictions
    survive until their settlement step (and a player may still pick their order).
    ``registry`` = the game's static data (omitted = the hooks' bound one).
    """
    return active_effects.take_by_keys(state, _active_keys(registry))


def restore(state: GameState, held: list[ActiveEffect]) -> None:
    """Puts the withheld prediction effects back into the state (MUTATES)."""
    active_effects.put_back(state, held)


def collect(
    state: GameState, registry: StaticDataRegistry | None = None
) -> None:
    """Queues every prediction of the resolved agenda in speaker order (MUTATES).

    Within one player the played order is the default order (the player may change it with
    :func:`choose`); the queue keeps the speaker order of R_agenda_phase notes/8. Missed
    predictions are queued too: they resolve with no reward and leave their public note.
    ``registry`` = the game's static data (omitted = the hooks' bound one).
    """
    agenda = state.agenda
    if agenda is None:
        return
    order = triggers.resolution_order(state)
    by_player: dict[str, list[PendingRider]] = {}
    for effect in state.active_effects:
        card = card_for(registry, effect.key)
        if effect.owner is None or card is None:
            continue
        by_player.setdefault(effect.owner, []).append(
            PendingRider(
                effect_id=effect.id,
                player=effect.owner,
                card=card,
                predicted=str(effect.data.get("outcome")),
            )
        )
    queued = [rider for pid in order for rider in by_player.pop(pid, [])]
    # A player missing from the order (hand-built state) still gets their riders resolved.
    for riders in by_player.values():
        queued.extend(riders)
    agenda.pending_riders = queued


def options(state: GameState) -> list[PendingRider]:
    """The SUCCESSFUL riders of the player whose order is being chosen (else empty).

    Only a player with 2+ successful riders has a choice (R_agenda_phase notes/9); a missed
    prediction has no order to choose.
    """
    agenda = state.agenda
    if agenda is None or not agenda.pending_riders:
        return []
    head = agenda.pending_riders[0].player
    mine = [
        rider
        for rider in agenda.pending_riders
        if rider.player == head and rider.predicted == agenda.resolved_outcome
    ]
    return mine if len(mine) > 1 else []


def chooser(state: GameState) -> str | None:
    """The player who must say which of their riders resolves next (``None`` = no choice)."""
    pending = options(state)
    return pending[0].player if pending else None


def settle(state: GameState, registry: StaticDataRegistry, rider: PendingRider) -> None:
    """Resolves ONE rider: its effect (reward, history note) and its prediction effect (MUTATES)."""
    agenda = state.agenda
    if agenda is None:
        return
    agenda.pending_riders = [
        queued for queued in agenda.pending_riders if queued.effect_id != rider.effect_id
    ]
    effect = next((e for e in state.active_effects if e.id == rider.effect_id), None)
    if effect is None:  # the effect is gone (state edited): nothing can pay out
        return
    settlers = _active(_SETTLERS, _VARIANT_SETTLERS, registry, effect.key)
    if settlers:
        settle_fn = settlers[-1]
        settle_fn(
            state, registry, rider.player, dict(effect.data),
            str(agenda.resolved_outcome or ""),
        )
    active_effects.remove_effect(state, effect.id)


def settle_available(state: GameState, registry: StaticDataRegistry) -> None:
    """Settles every rider whose order needs no choice, until one player must choose (MUTATES)."""
    while not options(state):
        agenda = state.agenda
        if agenda is None or not agenda.pending_riders:
            return
        settle(state, registry, agenda.pending_riders[0])


def choose(
    state: GameState, registry: StaticDataRegistry, player_id: str, card: str
) -> GameState:
    """The chooser picks which of their riders resolves next (new state).

    Raises:
        ValueError: No order to choose now, it is another player's choice, the agenda's own
            decision is still open, a reaction window is still open (players act between
            riders), or ``card`` is not one of the chooser's pending riders.
    """
    from src.core import turn_flow  # local: turn_flow imports triggers

    # The agenda's own decisions (an outcome offer, hand limit, standalone production, ...)
    # finish before any rider (R51, R_agenda_phase 58). A plain reaction window between two
    # riders keeps its own message - an open outcome offer (or any other agenda decision) does
    # not. ``pending_strategy`` is included on purpose (RULES.md 30.5): no phase or round may
    # begin around an unresolved card primary, so rider choice waits for it.
    reason = turn_flow.agenda_decisions_reason(state)
    between_riders = state.held_play is not None or (
        state.pending_window is not None and not state.pending_offers
    )
    if reason is not None and not between_riders:
        raise ValueError(f"Finish the agenda's own decisions first - {reason}")
    if between_riders:
        raise ValueError(
            "Resolve the open reaction window first - players may react between two riders."
        )
    timing.require_no_reaction_pause(state)
    pending = options(state)
    if not pending:
        raise ValueError("No rider order to choose right now.")
    if player_id != pending[0].player:
        raise ValueError(f"It is {pending[0].player}'s choice which rider resolves next.")
    rider = next((r for r in pending if r.card == card), None)
    if rider is None:
        raise ValueError("Choose one of your successful riders ('card').")
    work = state.clone()
    settle(work, registry, rider)
    settle_available(work, registry)
    return work
