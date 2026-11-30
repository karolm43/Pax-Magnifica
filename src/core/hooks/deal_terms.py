"""Binding deal terms made at the moment of a decision (RULES.md 47.7, ``R_deals`` notes 3.2/3.4).

``R_deals``: "Making a deal to not make use of a unit's Space Cannon ability, at the moment that
player decides whether to use it" and "Making a deal for a player to vote on an agenda in a certain
way, when that player is about to cast their votes" are BINDING; the same promises made earlier
are non-binding (notes 2.2, 2.4 - ``deals.NON_BINDING["future"]``).

So each kind's dry run (``deals.validate`` on placement and again at Ready) requires that the giver
is at that decision RIGHT NOW: the current Space Cannon Offense responder, or the current voter.
Performing the term = making the decision through the same central function the player's own
button uses (``space_cannon.pass_offense`` / ``fire_offense``, ``agenda_phase.cast_vote`` /
``abstain``), atomically before the table's components change hands.

Term shapes:
* ``{"kind": "space_cannon", "fire": False}`` - do not fire Space Cannon now;
* ``{"kind": "space_cannon", "fire": True, "target": <player>}`` - fire at that player now;
* ``{"kind": "vote", "agenda": <id>, "abstain": True}`` - abstain now;
* ``{"kind": "vote", "agenda": <id>, "outcome_kind": <kind>, "outcome": <outcome>}`` - cast votes
  for ``outcome`` now (a planet outcome is picked on the map: the UI puts it under ``"planet"``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import agenda_phase, board_graph, deals, space_cannon
from src.core.components import ComponentCategory
from src.core.game_state import GameState
from src.core.hooks.card_labels import strategy_card_name
from src.core.reaction_window import card_name

DEAL_SPACE_CANNON = "space_cannon"
DEAL_VOTE = "vote"

_PLANET_KINDS = ("planet", "planet_non_home", "planet_non_home_not_mecatol")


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
    if space_cannon.pending_hits(state) is not None:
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


# --------------------------------------------------------------------- votes (notes 3.4)


def _require_vote_decision(state: GameState, giver: str, term: Mapping[str, Any]) -> None:
    if agenda_phase.current_voter(state) != giver:
        raise ValueError(
            "A deal about your votes is binding only when you are about to cast them - "
            "it is not your turn to vote now."
        )
    agenda = state.agenda
    assert agenda is not None
    if term.get("agenda") and term.get("agenda") != agenda.agenda_id:
        raise ValueError("This deal was made about a different agenda.")
    if term.get("outcome_kind") and term.get("outcome_kind") != agenda.kind:
        raise ValueError("This deal was made about a different agenda.")


def _vote_planets(state: GameState, registry: Any, giver: str) -> list[str]:
    """⚠️ ASSUMPTION (RULES.md 47.7): a vote agreed in a deal spends ALL the giver's ready planets
    with influence ("Auto" for spending - user decision 2026-11-27); Predictive Intelligence is not
    used. Representative Government: exactly 1 vote, no planets."""
    if agenda_phase.single_vote(state, giver):
        return []
    return [
        str(row["planet"])
        for row in agenda_phase.voting_planets(state, registry, giver)
        if not row["exhausted"] and int(row["influence"]) > 0
    ]


@deals.register_term(DEAL_VOTE)
def vote_term(
    state: GameState, registry: Any, giver: str, _partner: str, term: Mapping[str, Any]
) -> GameState:
    """The giver casts (or withholds) their votes now as agreed (R_deals notes 3.4)."""
    _require_vote_decision(state, giver, term)
    if term.get("abstain"):
        return agenda_phase.abstain(state, registry, giver)
    outcome = str(term.get("outcome") or term.get("planet") or "")
    if not outcome:
        raise ValueError("Name the outcome you will vote for.")
    planets = _vote_planets(state, registry, giver)
    return agenda_phase.cast_vote(state, registry, giver, outcome, planets)


@deals.register_term_offers(DEAL_VOTE)
def vote_offers(
    state: GameState, registry: Any, giver: str, partner: str
) -> list[dict[str, Any]]:
    """Only while the giver is the current voter: abstain, or vote for each legal outcome (planet
    outcomes picked on the map). Each offer passes the dry run."""
    agenda = state.agenda
    if agenda is None or agenda_phase.current_voter(state) != giver:
        return []
    base = {"kind": DEAL_VOTE, "agenda": agenda.agenda_id or "", "outcome_kind": agenda.kind}
    offers: list[dict[str, Any]] = []

    def legal(term: dict[str, Any]) -> bool:
        try:
            deals.perform(state, giver, partner, [term])
        except ValueError:
            return False
        return True

    abstain = {**base, "abstain": True}
    if legal(abstain):
        offers.append({"kind": DEAL_VOTE, "label": "Abstain from voting now", "term": abstain})
    outcomes = list(agenda.outcomes)  # frozen at reveal = the full legal pool
    if agenda.kind in _PLANET_KINDS:
        targets = [p for p in outcomes if legal({**base, "outcome": p})]
        if targets:
            offers.append({
                "kind": DEAL_VOTE, "label": "Cast all your votes now for a planet",
                "term": base, "pick": "planet", "targets": targets,
            })
        return offers
    for outcome in outcomes:
        term = {**base, "outcome": outcome}
        if legal(term):
            offers.append({
                "kind": DEAL_VOTE,
                "label": f"Cast all your votes now for {_outcome_label(state, registry, outcome)}",
                "term": term,
            })
    return offers


_OUTCOME_CATEGORY = {
    "law": ComponentCategory.AGENDA,
    "secret_objective": ComponentCategory.SECRET_OBJECTIVE,
    "public_objective": ComponentCategory.PUBLIC_OBJECTIVE,
}


def _outcome_label(state: GameState, registry: Any, outcome: str) -> str:
    """Full name of an outcome (same naming as the agenda window - never a raw id)."""
    kind = state.agenda.kind if state.agenda is not None else ""
    if outcome in ("for", "against"):
        return outcome.capitalize()
    if outcome in state.players:
        return _player_name(state, registry, outcome)
    if kind == "strategy_card" and outcome.isdigit():
        return strategy_card_name(registry, int(outcome))
    if kind in _OUTCOME_CATEGORY:
        return card_name(registry, _OUTCOME_CATEGORY[kind], outcome)
    return outcome.replace("_", " ").capitalize()
