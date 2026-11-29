"""Start-of-combat abilities before an opponent's Assault Cannon (RULES.md 56.5).

C_technology assault-cannon 3.1: "Each other player may use one ability after that player has
gained ships, and before that player has the opportunity to use the Assault Cannon ability."

``battle.start_combat`` resolves every start-of-combat ability except Assault Cannon first
(ships gained there count toward its requirement), then the Assault Cannon stage. A player whose
opponent holds Assault Cannon may use only ONE start-of-combat ability in that first stage: once
they use one, their other start-of-combat offers are parked in
``ActiveCombat.after_assault_offers`` and offered again right after the Assault Cannon stage
(still the start of the combat; a parked ability whose condition no longer holds is dropped).
Declining an offer is not using an ability - nothing is parked.
"""

from __future__ import annotations

from src.core import rules_hooks, triggers
from src.core.game_events import GameEvent, Moment, event_point
from src.core.game_state import CombatStep, GameState, PendingOffer

# Assault Cannon (``hooks/technologies_combat``) - its own stage of the combat start.
ASSAULT_CANNON_COVERS = "technologies:asc"
RESUME_START = "start"  # combat parked on the first stage of start-of-combat decisions

_START = (GameEvent.COMBAT.value, Moment.START.value)


def holds_assault_cannon(state: GameState, player_id: str) -> bool:
    """The player owns the Assault Cannon ability (a start-of-combat hook)."""
    point = event_point(GameEvent.COMBAT, Moment.START)
    return any(
        h.covers == ASSAULT_CANNON_COVERS for h in rules_hooks.hooks_at(point, state, player_id)
    )


def note_ability_used(state: GameState, used: PendingOffer) -> None:
    """After ``used`` (an accepted offer) resolved: park its player's other start-of-combat
    offers until Assault Cannon when an opponent holds it (MUTATES ``state``)."""
    combat = state.active_combat
    if (
        combat is None
        or combat.kind != "space"
        or combat.step is not CombatStep.TRIGGERS
        or combat.resume != RESUME_START
        or (used.event, used.moment) != _START
    ):
        return
    player = used.player_id
    opponents = [pid for pid in (combat.attacker, combat.defender) if pid != player]
    if not any(holds_assault_cannon(state, pid) for pid in opponents):
        return
    parked = [
        o for o in state.pending_offers
        if o.player_id == player and (o.event, o.moment) == _START and not o.mandatory
    ]
    if not parked:
        return
    triggers.park_offers(state, parked)
    combat.after_assault_offers = [*combat.after_assault_offers, *parked]
    triggers.advance_window(state, player)


def restore_parked(state: GameState) -> None:
    """Offers the parked start-of-combat abilities again (after Assault Cannon; MUTATES)."""
    combat = state.active_combat
    if combat is None or not combat.after_assault_offers:
        return
    parked, combat.after_assault_offers = combat.after_assault_offers, []
    triggers.restore_offers(state, parked, GameEvent.COMBAT, Moment.START)
