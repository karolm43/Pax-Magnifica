"""Sigma relic of the PAX 1.0 deck: The Forgotten (T-0246, R67.8).

The card joins PAX from a source the rest of the manifest does not use (``sigma``), so every
registration here is the card's only version and is gated to that source
(``variants.required_entry_source`` - never a literal). An official game never loads the card,
so no official registration exists and no gate is needed on that side.

Text (``assets/data/relics/sigma.json``): "ACTION: Exhaust this card to produce up to 2 units in
any system that contains 1 of your space docks. Reduce the combined cost of the produced units
by 4. Then, give this card to the player other than you with the fewest victory points (ties are
broken by initiative order)."

Rules and the production path:

- the action opens the ordinary production window through ``ProductionGrant`` (``free=True``:
  the units are produced without a PRODUCTION ability, paid normally). ``units`` is the "up to 2
  units" limit and ``cost_delta`` is the combined-cost reduction - both read from the card text
  (``core/card_amounts.card_amount``), the same discount field PAX Freelancers uses, so there is
  no second payment path;
- the system must contain one of the owner's space docks, which is one central scan
  (``unit_catalog.dock_systems``; the Plenary Orbital counts as a dock for every rule);
- fighters and infantry come in pairs: each physical unit counts toward the limit
  (``R_producing_units``), which the order count already models;
- the give happens AFTER the production resolves, produced or skipped: ``production`` announces
  ``POINT_PRODUCTION_FINISHED`` for every card-granted window that carries a source, and this
  module's persistent hook transfers the card then. The receiver is the other player with the
  fewest victory points, ties broken by initiative order (``core/turn_flow.turn_order``); the
  owner is never picked, even when the owner has fewer victory points than everyone else;
- the card is given away exhausted: ``relics.transfer`` hands it over ready, so the hook
  exhausts it for the new owner right after the transfer. It readies in the status phase like
  every other relic (``core/exhaust.ready_all_relics``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import exhaust, relic_actions, relics, rules_hooks, turn_flow, variants
from src.core import offer_inputs as oi
from src.core.card_amounts import card_amount
from src.core.game_state import GameState, ProductionGrant
from src.core.hooks import card_labels
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_PRODUCTION_FINISHED,
    SOURCE_RELIC,
    HookKind,
    HookSource,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.unit_catalog import dock_systems

# Manifest source of the card - never a literal (R67.8; T-0120 review rule).
_SIGMA = variants.required_entry_source("sigma_forgotten")

_RELIC = "sigma_forgotten"
_NAME = "The Forgotten"
_KEY = f"relics:{_RELIC}"


def _receiver(state: GameState, player_id: str) -> str | None:
    """The other player with the fewest victory points; a tie goes to initiative order.

    ``turn_flow.turn_order`` is the game's initiative order (Naalu's "0" token included), so
    walking it and taking the first player with the lowest score breaks ties correctly. The
    owner is excluded before the minimum is taken: the card never returns to its owner, even
    when the owner is behind everyone else.
    """
    order = [pid for pid in turn_flow.turn_order(state) if pid != player_id]
    if not order:
        return None
    fewest = min(state.players[pid].victory_points for pid in order)
    return next(pid for pid in order if state.players[pid].victory_points == fewest)


def _forgotten_blocker(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> str | None:
    """Playability: the card is ready, a space dock is on the board and somebody can take it."""
    if not relics.is_ready(state, player_id, _RELIC):
        return f"{_NAME} is exhausted."
    if not dock_systems(state, registry, player_id):
        return "You have no space dock on the game board to produce in."
    if _receiver(state, player_id) is None:
        return "There is no other player to give the card to."
    if state.production_grant is not None:
        return "Finish the current production window first."
    return None


relic_actions.blocker(_RELIC, variant=_SIGMA)(_forgotten_blocker)


@register_effect_inputs(_KEY, variant=_SIGMA)
def the_forgotten_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    """The system to produce in: one option per system with one of the owner's docks."""
    return [
        oi.choice(
            "system",
            "System with one of your space docks",
            [
                oi.option(position, card_labels.describe_system(state, registry, position))
                for position in dock_systems(state, registry, player_id)
            ],
        )
    ]


@register_effect(_KEY, variant=_SIGMA)
def the_forgotten(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    params: Mapping[str, Any],
) -> None:
    """The Forgotten: exhaust, open a 2-unit production at the card's discount, then give away.

    The give is not part of this function: it waits for the production window to end (produced
    or skipped), so the receiver gains the card after the units exist (``_grant_finished``).
    """
    system = params.get("system")
    if not isinstance(system, str) or system not in dock_systems(
        state, registry, player_id
    ):
        raise ValueError("Choose a system that contains one of your space docks ('system').")
    if _receiver(state, player_id) is None:
        raise ValueError("There is no other player to give The Forgotten to.")
    if state.production_grant is not None:
        raise ValueError("Another production is still open - finish it first.")

    exhaust.exhaust_relic(state, player_id, _RELIC)
    state.production_grant = ProductionGrant(
        player_id=player_id,
        position=system,
        units=card_amount(registry, _KEY, "units"),
        free=True,
        cost_delta=-float(card_amount(registry, _KEY, "cost_reduction")),
        source=_NAME,
    )


@register(
    POINT_PRODUCTION_FINISHED,
    HookSource(SOURCE_RELIC, _RELIC),
    HookKind.PERSISTENT,
    covers=_KEY,
    variant=_SIGMA,
)
def the_forgotten_give(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The production window just ended (produced or skipped): give the exhausted card away.

    "Then, give this card ..." - the transfer runs after the standard window closes, so the
    receiver's "when you gain" triggers see the new units already placed. The owner keeps the
    card to pay the action's exhaust cost; until this point it sits exhausted in their play area.
    """
    if str(ctx.get("source") or "") != _NAME:
        return
    player = state.players.get(player_id)
    if player is None or _RELIC not in player.relics:
        return
    receiver = _receiver(state, player_id)
    if receiver is None:
        return
    relics.transfer(
        state, player_id, receiver, _RELIC, registry=rules_hooks.bound_registry()
    )
    exhaust.exhaust_relic(state, receiver, _RELIC)
