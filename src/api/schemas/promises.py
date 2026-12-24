"""API DTOs: promise cards and chat proposals (RULES.md 47.9)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.api.schemas.cards import TransactionSideRequest
from src.core.game_state import PromiseTerms


class PromiseGiveRequest(PromiseTerms):
    """``giver_id`` promises ``holder_id`` something: a text and / or debt tokens."""

    giver_id: str
    holder_id: str
    private: bool = False


class PromiseRequest(BaseModel):
    """The holder points at one promise (``id`` from web-data ``promises``)."""

    model_config = ConfigDict(extra="forbid")

    holder_id: str
    promise_id: int


class PromiseCloseRequest(PromiseRequest):
    """The holder ends a promise."""

    result: Literal["kept", "broken"]


class ProposalSideRequest(BaseModel):
    """One side of a proposal: components (as on the trading table) and promises."""

    model_config = ConfigDict(extra="forbid")

    components: TransactionSideRequest = Field(default_factory=TransactionSideRequest)
    promises: list[PromiseTerms] = Field(default_factory=list)


class ProposalContentRequest(BaseModel):
    """``give`` = what ``player_id`` gives, ``get`` = what they ask for."""

    model_config = ConfigDict(extra="forbid")

    player_id: str
    give: ProposalSideRequest = Field(default_factory=ProposalSideRequest)
    get: ProposalSideRequest = Field(default_factory=ProposalSideRequest)
    private: bool = False


class ProposalCreateRequest(ProposalContentRequest):
    """A new proposal to ``recipient_id``."""

    recipient_id: str


class ProposalChangeRequest(ProposalContentRequest):
    """A counter-proposal that replaces ``proposal_id``."""

    proposal_id: int


class ProposalAnswerRequest(BaseModel):
    """Agree or Decline (the author declines to take the proposal back)."""

    model_config = ConfigDict(extra="forbid")

    player_id: str
    proposal_id: int


__all__ = [
    "PromiseCloseRequest",
    "PromiseGiveRequest",
    "PromiseRequest",
    "ProposalAnswerRequest",
    "ProposalChangeRequest",
    "ProposalCreateRequest",
    "ProposalSideRequest",
]
