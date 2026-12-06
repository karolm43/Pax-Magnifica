"""Opt-in "spend commodities as if they were trade goods" for ONE payment (RULES.md 62.25).

Nothing is pre-activated in the game state. The choice is part of the payment's own answer (key
``FLAG``): a form / offer answer (kept by ``HeldPlay.params`` while a card waits for Sabotage), a
strategy card's draft, or a field of a payment endpoint. The code that resolves that answer runs
inside ``commodities_as_trade_goods``; only there do ``economy.spendable_trade_goods`` and
``spend_as_trade_goods`` count commodities, and only while a lender (PERMIT hook of
``payment.commodities_as_trade_goods``) allows it.

``potential()`` answers "what could be paid with the opt-in?" for conditions and forms. It is
read-only by contract: ``economy.spend_as_trade_goods`` ignores it, so it never pays anything.

``ContextVar`` (not ``GameState``): the scope cannot linger after the payment or enter a snapshot.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

FLAG = "commodities_as_trade_goods"
YES = "yes"
NO = "no"

_OPTED_IN: ContextVar[frozenset[str]] = ContextVar("commodities_opted_in", default=frozenset())
_POTENTIAL: ContextVar[bool] = ContextVar("commodities_potential", default=False)
# Purpose of the payment in progress ("research"): a card whose text ties a payment to one kind
# of spend ("when you spend resources to research a technology" - PAX Yin Spinner) reads this.
# The scope spends nothing by itself; it only tells a hook what the money is being spent on.
_RESEARCH: ContextVar[bool] = ContextVar("research_spend", default=False)


def chosen(params: Mapping[str, Any] | None) -> bool:
    """Did this answer opt in? (``True`` from an endpoint, ``"yes"`` from a form.)"""
    value = (params or {}).get(FLAG)
    return value is True or value == YES


@contextmanager
def commodities_as_trade_goods(player_id: str, enabled: bool = True) -> Iterator[None]:
    """Resolve ``player_id``'s payment; ``enabled`` = they opted in for it."""
    current = _OPTED_IN.get()
    token = _OPTED_IN.set(current | {player_id} if enabled else current - {player_id})
    try:
        yield
    finally:
        _OPTED_IN.reset(token)


@contextmanager
def potential(enabled: bool = True) -> Iterator[None]:
    """Read-only "what if the player opted in?" (conditions, forms)."""
    token = _POTENTIAL.set(enabled)
    try:
        yield
    finally:
        _POTENTIAL.reset(token)


def opted_in(player_id: str) -> bool:
    return player_id in _OPTED_IN.get()


@contextmanager
def research(enabled: bool = True) -> Iterator[None]:
    """The spend in progress pays a technology's research cost (read by :func:`in_research`)."""
    token = _RESEARCH.set(enabled)
    try:
        yield
    finally:
        _RESEARCH.reset(token)


def in_research() -> bool:
    """Is the payment being resolved a research payment?"""
    return _RESEARCH.get()


def is_potential() -> bool:
    return _POTENTIAL.get()
