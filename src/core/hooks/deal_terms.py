"""Binding deal terms made at the moment of a decision (RULES.md 47.7, ``R_deals`` notes 3.2).

``R_deals``: "Making a deal to not make use of a unit's Space Cannon ability, at the moment that
player decides whether to use it" is BINDING; the same promise made earlier is non-binding
(notes 2.2). Voting deals are NOT binding in this engine (user decision 2026-11-30): players
agree on votes verbally (``deals.NON_BINDING["vote"]``).

So the dry run (``deals.validate`` on placement and again at Ready) requires that the giver is at
that decision RIGHT NOW: the current Space Cannon Offense responder. Performing the term = making
the decision through the same central function the player's own button uses
(``space_cannon.pass_offense`` / ``fire_offense``), atomically before the table's components
change hands.

Term shapes:
* ``{"kind": "space_cannon", "fire": False}`` - do not fire Space Cannon now;
* ``{"kind": "space_cannon", "fire": True, "target": <player>}`` - fire at that player now.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import board_graph, deals, space_cannon
from src.core.game_state import GameState

DEAL_SPACE_CANNON = "space_cannon"


def _player_name(state: GameState, registry: Any, pid: str) -> str:
    faction = state.players[pid].faction if pid in state.players else None
    definition = registry.factions.get(faction) if faction else None
    return definition.name if definition is not None else (faction or pid)


# ----------------------------------------------------------------- Space Cannon (notes 3.2)


def _require_cannon_decision(state: GameState, giver: str) -> None:
    if not space_cannon.is_open(state):
        raise ValueError(
            "A deal about Space Cannon is binding only at the moment you decide whether to use "
            "it - there is no Space Cannon Offense step now."
        )
    window = state.pending_window
    if window is None or window.current_responder != giver:
        raise ValueError(
            "A deal about Space Cannon is binding only at the moment you decide whether to use "
            "it - it is not your Space Cannon decision now."
        )
    # T-0558: pending_hits is also None while an assignment pauses at the destruction point;
    # the step is mid-assignment then, so no Space Cannon deal term may fire or pass either.
    if space_cannon.pending_hits(state) is not None or state.pending_destruction is not None:
        raise ValueError("Assign the pending Space Cannon hits first.")


@deals.register_term(DEAL_SPACE_CANNON)
def space_cannon_term(
    state: GameState, registry: Any, giver: str, _partner: str, term: Mapping[str, Any]
) -> GameState:
    """The giver makes their Space Cannon Offense decision now (R_deals notes 3.2): pass, or fire
    at the agreed player. ⚠️ ASSUMPTION (RULES.md 47.7): a shot agreed in a deal uses no optional
    extras (Plasma Scoring, Graviton Laser System, extra-dice picks) - the player who wants them
    fires with the Space Cannon panel instead."""
    _require_cannon_decision(state, giver)
    if not term.get("fire"):
        return space_cannon.pass_offense(state, giver)
    grid = board_graph.bound_grid()
    if grid is None:
        raise ValueError("The game board is not available.")
    target = str(term.get("target") or "")
    if not target:
        raise ValueError("Name the player your Space Cannon fires at.")
    return space_cannon.fire_offense(state, grid, registry, giver, target)


@deals.register_term_offers(DEAL_SPACE_CANNON)
def space_cannon_offers(
    state: GameState, registry: Any, giver: str, _partner: str
) -> list[dict[str, Any]]:
    """Only while the giver is the current Space Cannon responder: "do not fire" and "fire at X"
    for each legal target (the full target pool)."""
    try:
        _require_cannon_decision(state, giver)
    except ValueError:
        return []
    offers: list[dict[str, Any]] = [{
        "kind": DEAL_SPACE_CANNON,
        "label": "Do not fire Space Cannon now",
        "term": {"kind": DEAL_SPACE_CANNON, "fire": False},
    }]
    grid = board_graph.bound_grid()
    if grid is not None and space_cannon.offense_shooters(state, grid, registry, giver):
        for target in space_cannon.offense_targets(state, giver):
            offers.append({
                "kind": DEAL_SPACE_CANNON,
                "label": f"Fire Space Cannon at {_player_name(state, registry, target)} now",
                "term": {"kind": DEAL_SPACE_CANNON, "fire": True, "target": target},
            })
    return offers
