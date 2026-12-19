"""Move signatures for novelty search (RULES.md 65.8; T-0732).

A signature is a short stable string built ONLY from data the bot may see:

* the decision context: the type of the open ``pending_window`` when one is open, otherwise
  the game ``phase`` (so the same action offered in a reaction window and in the action phase
  counts as two different moves for the novelty memory);
* the action ``kind``;
* the id of the component the action names (card / objective / relic / tech / promissory note /
  law / leader or ability / ...), looked up through ONE table, ``COMPONENT_ID_FIELDS``.

Unit ids, coordinates, counts and payment splits are deliberately NOT part of the signature:
two tactical moves with different fleets are the same KIND of move, while two different action
cards are not. ``action_signature`` is pure (``observation`` is read, never mutated) and returns
picklable data, so a caller can keep the strings in ``params["seen"]`` across decisions
(including worker processes) and greedy can stay a module-level function.
"""

from __future__ import annotations

from src.engine.actions import Action
from src.engine.observation import Observation

COMPONENT_ID_FIELDS: dict[str, str] = {
    # action field name -> stable label in the signature
    "card": "card",
    "card_id": "card",
    "component_id": "component",
    "law": "law",
    "note_id": "promissory",
    "objective_id": "objective",
    "relic_id": "relic",
    "tech_id": "tech",
}
"""The ONE table of action fields that carry a component id. A field not listed here
(coordinates, unit ids, counts, payment splits, ...) stays out of the signature."""


def decision_context(observation: Observation) -> str:
    """The decision context part: the open timing window type, else the game phase."""
    window = observation.view.pending_window
    if window is not None:
        return f"window:{window.window_type.value}"
    return f"phase:{observation.view.phase.value}"


def action_signature(action: Action, observation: Observation) -> str:
    """A stable string identifying the kind and named component of ``action`` in this context."""
    parts = [decision_context(observation), action.kind]
    for field, label in COMPONENT_ID_FIELDS.items():
        value = getattr(action, field, None)
        if isinstance(value, str) and value:
            parts.append(f"{label}:{value}")
    return "|".join(parts)


__all__ = ["COMPONENT_ID_FIELDS", "action_signature", "decision_context"]
