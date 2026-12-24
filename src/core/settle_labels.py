"""Central builders for commit / settle step labels (RULES.md 65.1).

A step label is part of the settlement contract: ``step_settle`` classifies it by prefix
(``LIMITS_EXEMPT_LABELS``, chronicle) and ``cooperative.prune`` keeps boosts on keep-label
prefixes. HTTP routers and the bot action catalog (``engine.actions.step_label``) must build
the same strings from one place; values are byte-identical to the historical literals.
"""

from __future__ import annotations

from typing import Literal

from src.core.game_state import GameState

SEAT_COVERED_PREFIX = "seat-covered:"
SEAT_RETURNED_PREFIX = "seat-returned:"


def seat_covered_label(player_id: str) -> str:
    """Disconnect hand-over (RULES 65.10): an autonomous bot took this person's seat."""
    return f"{SEAT_COVERED_PREFIX}{player_id}"


def seat_returned_label(player_id: str) -> str:
    """Disconnect hand-over (RULES 65.10): the person is back in their own seat."""
    return f"{SEAT_RETURNED_PREFIX}{player_id}"


SEAT_RETURN_WALL_REASON = "A bot played your seat while you were away"
"""Why Undo / hold-rewind may not cross the player's own return (RULES 65.10, plain English)."""


def reaction_pause_pass(player_id: str) -> str:
    """A pass - and a play QUEUED in the protective pause (indistinguishable from a pass)."""
    return f"reaction-pause:pass:{player_id}"


def public_label(label: str) -> str:
    """A step label as it may leave the server (54.11): a pass - or a play queued in the pause,
    which commits under the pass label - must not name who clicked, and must not differ between
    a click of one's own and the engine's pass. Other labels are public by design."""
    if label.startswith("reaction-pause:pass:"):
        return "reaction-pause:pass"
    # No ``player-undo:`` branch: ``player_undo._BLOCKED_PREFIXES`` includes ``reaction-pause``,
    # so an undone step's label can never be a pass label to nest inside it.
    return label


def action_card_play(card_id: str, *, held: bool = False) -> str:
    """An action-card play commit (``:held`` while the Sabotage hold-play is open)."""
    return f"action-card:{card_id}" + (":held" if held else "")


def promissory_play(player_id: str, note_id: str) -> str:
    """A promissory-note play commit."""
    return f"promissory:{player_id}:{note_id}"


def component_use(kind: str, component_id: str, player_id: str) -> str:
    """A faction-component play commit (``kind``: leader / ability / breakthrough / ...)."""
    return f"component-use:{kind}:{component_id}:{player_id}"


def boost_request(player_id: str, boost_id: str, paid: int) -> str:
    """A cooperative boost request with its total offered payment."""
    return f"boost:request:{player_id}:{boost_id}:{paid}"


def boost_withdraw(player_id: str) -> str:
    """Withdrawal of a cooperative boost request."""
    return f"boost:withdraw:{player_id}"


def debt_give(issuer_id: str, holder_id: str) -> str:
    """Debt tokens given from issuer to holder."""
    return f"debt:give:{issuer_id}->{holder_id}"


def debt_return(holder_id: str, issuer_id: str) -> str:
    """Debt tokens returned from holder to issuer."""
    return f"debt:return:{holder_id}->{issuer_id}"


def deal_step(
    kind: Literal["promise", "proposal"], verb: str, actor: str, other: str, *, private: bool
) -> str:
    """A promise or proposal step (RULES.md 47.9).

    Promise: ``give`` / ``kept`` / ``broken`` / ``reveal`` / ``settle`` (private debt tokens
    returned by hand). Proposal: ``create`` / ``change`` / ``agree`` / ``decline``. Labels are
    public (``/history``, Activity): the two players and the word ``private``, never a text or
    an amount.
    """
    tail = f"{verb}:{actor}:{other}" + (":private" if private else "")
    return f"promise:{tail}" if kind == "promise" else f"proposal:{tail}"


def setup_home(player_id: str) -> str:
    """A player's home placement + starting-tech commit during the setup window."""
    return f"setup:home:{player_id}"


def transaction_table_commit(
    before: GameState, after: GameState, player: str, partner: str, what: str
) -> str:
    """Label of a transaction-table commit: exchange (agenda), deal or table move."""
    from src.core import transaction, transaction_table

    if transaction.agenda_window(before):
        # Faza agendy (RULES.md 47.5): wymiana = przybył wpis w ``transacted_with`` pary.
        if len(after.players[player].transacted_with) > len(
            before.players[player].transacted_with
        ):
            return f"transaction:{partner}:{player}"
    active = before.active_player_id
    if active is not None and active in (player, partner):
        other = partner if active == player else player
        if len(after.players[active].transacted_with) > len(
            before.players[active].transacted_with
        ):
            return f"transaction:{other}"
    agreed = (
        what == "ready"
        and transaction_table.find_table(before, player, partner) is not None
        and transaction_table.find_table(after, player, partner) is None
    )
    return f"transaction-table:{'agreed' if agreed else what}:{player}:{partner}"
