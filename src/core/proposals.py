"""Chat proposals (RULES.md 47.9): "I give ... / You give ..." with Agree, Decline and Change.

The chat message announces a proposal; ``GameState.proposals`` holds its terms and says whether
it is still open, so an Undo of the agreement opens it again. The number of a proposal is the
``seq`` of its chat message: the chat survives Undo, therefore a number is never used twice.

Anything may be proposed at any time. Whether it is possible is checked on Agree, which then
creates the promises and opens one filled-in transaction table for the components; the
transaction rules (47.1, 47.1c, 47.5) do not change. Pure functions.
"""

from __future__ import annotations

from contextlib import suppress
from typing import Any

from src.core import bot_seat, promises, transaction, transaction_table
from src.core.game_state import GameState, Proposal, ProposalSide
from src.core.hex_grid import HexGrid
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.transaction import TransactionSide

MAX_OPEN = 5
"""Open proposals between two players (both directions together)."""
MAX_PROMISES = 10
"""Promises in one proposal (both sides together)."""

NOT_OPEN_MESSAGE = "There is no open proposal with this number for you."
NOT_NOW_MESSAGE = (
    "You cannot make a transaction with this player now. "
    "The proposal stays open - agree to it when you can."
)
NOT_POSSIBLE_MESSAGE = "This proposal is not possible now. It stays open."
GONE_MESSAGE = "One of the two players is out of the game, so nobody can agree to this proposal."


def find(state: GameState, proposal_id: int) -> Proposal | None:
    """The proposal with this number (``None`` also after its creation was undone)."""
    return next((p for p in state.proposals if p.id == proposal_id), None)


def next_id(state: GameState, last_message: int) -> int:
    """A number larger than any in the state and in the chat.

    A loaded bug report has its proposals but no chat, so the chat alone does not decide.
    """
    return max((last_message, *(p.id for p in state.proposals))) + 1


def forget_old(state: GameState, oldest_message: int) -> None:
    """Drops closed proposals whose message left the capped chat (MUTATES the caller's clone)."""
    state.proposals = [
        p for p in state.proposals if p.state == "open" or p.id >= oldest_message
    ]


def create(
    state: GameState,
    grid: HexGrid,
    proposal_id: int,
    author: str,
    recipient: str,
    give: ProposalSide,
    get: ProposalSide,
    *,
    private: bool = False,
) -> GameState:
    """``author`` offers ``give`` for ``get``, in any phase and turn. A bot seat answers at once."""
    new_state = state.clone()
    _add(
        new_state,
        Proposal(
            id=proposal_id, author=author, recipient=recipient, private=private,
            give=give, get=get,
        ),
    )
    return _bot_answer(new_state, grid, proposal_id)


def change(
    state: GameState,
    grid: HexGrid,
    player_id: str,
    proposal_id: int,
    new_id: int,
    give: ProposalSide,
    get: ProposalSide,
    *,
    private: bool = False,
) -> GameState:
    """The recipient answers with a counter-proposal; a private talk stays private."""
    new_state = state.clone()
    old = _answerable(new_state, player_id, proposal_id)
    old.state = "changed"
    _add(
        new_state,
        Proposal(
            id=new_id, author=player_id, recipient=old.author, private=old.private or private,
            give=give, get=get, replaces=proposal_id,
        ),
    )
    return _bot_answer(new_state, grid, new_id)


def decline(state: GameState, player_id: str, proposal_id: int) -> GameState:
    """The recipient refuses, or the author takes the open proposal back."""
    new_state = state.clone()
    proposal = find(new_state, proposal_id)
    if (
        proposal is None
        or proposal.state != "open"
        or player_id not in (proposal.author, proposal.recipient)
    ):
        raise ValueError(NOT_OPEN_MESSAGE)
    proposal.state = "declined"
    return new_state


def agree(state: GameState, grid: HexGrid, player_id: str, proposal_id: int) -> GameState:
    """The recipient accepts: all promises and one filled-in table, or nothing at all.

    Raises:
        ValueError: Something is not possible now; the proposal stays open. A reason is named
            only when it is public or about ``player_id``, never what the author holds.
    """
    new_state = state.clone()
    _carry_out(new_state, grid, _answerable(new_state, player_id, proposal_id))
    return new_state


def chat_params(proposal: Proposal) -> dict[str, Any]:
    """The copy the chat message carries; ``chat.visible`` cuts it for third players."""
    return proposal.model_dump(
        mode="json",
        include={"id", "author", "recipient", "private", "give", "get", "replaces"},
    )


def _components(side: ProposalSide) -> TransactionSide:
    return TransactionSide.from_dict(side.components)


def _checked(side: ProposalSide) -> ProposalSide:
    """The side with only its filled fields; refuses what a proposal cannot hold (47.9)."""
    components = _components(side)
    transaction.validate_amounts(components)
    if components != components.components():
        raise ValueError(
            "A proposal holds components and promises only - use the trading table for the rest."
        )
    return ProposalSide(
        components={name: value for name, value in components.to_dict().items() if value},
        promises=[promises.check_terms(terms) for terms in side.promises],
    )


def _add(state: GameState, proposal: Proposal) -> None:
    """Checks the content and adds the proposal (MUTATES)."""
    author, recipient = proposal.author, proposal.recipient
    if author not in state.players or recipient not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if author == recipient:
        raise ValueError("A proposal goes to another player.")
    if len(proposal.give.promises) + len(proposal.get.promises) > MAX_PROMISES:
        raise ValueError(f"A proposal can hold {MAX_PROMISES} promises at most.")
    proposal.give, proposal.get = _checked(proposal.give), _checked(proposal.get)
    mine, theirs = _components(proposal.give), _components(proposal.get)
    if not (
        proposal.give.promises or proposal.get.promises
        or mine.has_components() or theirs.has_components()
    ):
        raise ValueError("The proposal is empty - add something to it first.")
    if any(name not in transaction_table.PARTNER_FIELDS for name in proposal.get.components):
        raise ValueError(transaction_table.PARTNER_FIELDS_MESSAGE)
    if (
        theirs.promissory_note is not None
        and theirs.promissory_note not in transaction_table.note_catalog(state, recipient)
    ):
        raise ValueError("You can only request a promissory note that player could own.")
    waiting = [
        p for p in state.proposals
        if p.state == "open" and {p.author, p.recipient} == {author, recipient}
    ]
    if len(waiting) >= MAX_OPEN:
        raise ValueError(
            f"You two already have {MAX_OPEN} open proposals - answer or take back one first."
        )
    state.proposals.append(proposal)


def _bot_answer(state: GameState, grid: HexGrid, proposal_id: int) -> GameState:
    """A bot recipient answers at once; for a person the state comes back as it is.

    Every bot seat answers here, autonomous or covering (65.10): the engine catalogue has no
    proposals. What is not possible now is declined: a bot does not come back to it later.
    ``agree`` works on its own clone, so a refusal half-way leaves nothing behind.
    """
    proposal = find(state, proposal_id)
    assert proposal is not None  # added just before
    if not bot_seat.is_bot_seat(state.players[proposal.recipient]):
        return state
    # Promises are worth 0 to a bot (47.1c).
    if transaction.bot_accepts(_components(proposal.give), _components(proposal.get)):
        with suppress(ValueError):
            return agree(state, grid, proposal.recipient, proposal_id)
    return decline(state, proposal.recipient, proposal_id)


def _answerable(state: GameState, player_id: str, proposal_id: int) -> Proposal:
    proposal = find(state, proposal_id)
    if proposal is None or proposal.state != "open" or proposal.recipient != player_id:
        raise ValueError(NOT_OPEN_MESSAGE)
    return proposal


def _carry_out(state: GameState, grid: HexGrid, proposal: Proposal) -> None:
    """Checks the whole proposal, then makes it agreed (MUTATES only after every check)."""
    author, recipient = proposal.author, proposal.recipient
    if author not in state.players or recipient not in state.players:
        raise ValueError(GONE_MESSAGE)
    sides = {author: _components(proposal.give), recipient: _components(proposal.get)}
    exchange = any(side.has_components() for side in sides.values())
    if exchange:
        if not transaction.components_allowed(state, grid, author, recipient):
            raise ValueError(NOT_NOW_MESSAGE)
        transaction.validate_side(state, recipient, author, sides[recipient], "You")
        try:
            transaction.validate_side(state, author, recipient, sides[author], "The player")
        except ValueError:
            raise ValueError(NOT_POSSIBLE_MESSAGE) from None
    proposal.state = "agreed"
    for giver, holder, side in (
        (author, recipient, proposal.give), (recipient, author, proposal.get)
    ):
        for terms in side.promises:
            promises.add(state, giver, holder, terms, private=proposal.private)
    if exchange:
        transaction_table.open_filled_table(state, author, recipient, sides)
