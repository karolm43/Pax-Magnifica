"""Social decisions of an autonomous bot seat (RULES.md 65.9): table, debt, boosts, vote.

Every action calls EXACTLY the ``core/`` function of the matching endpoint
(``api/routers/transactions.py``, ``boosts.py``, ``reaction_pause.py``, ``epilogue.py``); the
HTTP map is ``api/bot_http`` and the catalog <-> HTTP agreement is guarded by
``tests/engine/test_actions_parity.py``. A passive bot (``core.bot_seat.engine_decides``)
never uses these actions: the engine still decides for it.

Scope: the transaction table (open / side / ready / close), debt tokens, a cooperative boost
request (and its withdrawal), passing a protective reaction pause, and the epilogue vote. The
side of a table mirrors the HTTP DTO field for field (``api.schemas.cards.TransactionSideRequest``)
so a candidate can be sent by the same request a person's UI sends.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.core import cooperative, debt, epilogue, reaction_pause, transaction, transaction_table
from src.core.game_state import GameState
from src.engine.action_base import ActionBase, Apply, EngineContext, Guard, claimed


class SocialSide(BaseModel):
    """One side of the transaction table: what the seat GIVES the partner (RULES.md 47.1b).

    Field for field the HTTP ``TransactionSideRequest``; the bot generator fills in only the
    simple shapes it proposes, but every field is available so a state can be replayed.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    trade_goods: int = 0
    commodities: int = 0
    promissory_note: str | None = None
    relic_fragments: tuple[str, ...] = ()
    action_cards: tuple[str, ...] = ()
    relics: tuple[str, ...] = ()
    secret_objectives: tuple[str, ...] = ()
    planets: tuple[str, ...] = ()
    captured_units: tuple[str, ...] = ()
    debt_tokens: int = 0
    promised_tg: int = 0
    promised_commodities: int = 0
    trade_secondary: bool = False
    wash: int | None = None

    def to_side(self) -> transaction.TransactionSide:
        """The ``core.transaction`` value of this side."""
        return transaction.TransactionSide(
            trade_goods=self.trade_goods,
            commodities=self.commodities,
            promissory_note=self.promissory_note,
            relic_fragments=self.relic_fragments,
            action_cards=self.action_cards,
            relics=self.relics,
            secret_objectives=self.secret_objectives,
            planets=self.planets,
            captured_units=self.captured_units,
            debt_tokens=self.debt_tokens,
            promised_tg=self.promised_tg,
            promised_commodities=self.promised_commodities,
            trade_secondary=self.trade_secondary,
            wash=self.wash,
        )

    def body(self) -> dict[str, Any]:
        """The HTTP body of this side: only fields explicitly set (per-field merge)."""
        raw = self.model_dump()
        return {
            key: (list(value) if isinstance(value, tuple) else value)
            for key, value in raw.items()
            if key in self.model_fields_set
        }

    @classmethod
    def from_side(cls, side: transaction.TransactionSide) -> SocialSide:
        """Build the social side from a core side without copying fields by hand."""
        return cls.model_validate(
            {name: getattr(side, name) for name in cls.model_fields}
        )


class TableOpen(ActionBase):
    """Sit at a table with a partner (``/transactions/table/open``); either side may start."""

    kind: Literal["table_open"] = "table_open"
    partner_id: str


class TableSide(ActionBase):
    """Set a side on the table (``/transactions/table/side``), clearing both Readies.

    ``target_player_id`` = the side owner (None = this seat's own side; RULES.md 47.1c).
    """

    kind: Literal["table_side"] = "table_side"
    partner_id: str
    side: SocialSide = Field(default_factory=SocialSide)
    target_player_id: str | None = None


class TableReady(ActionBase):
    """Give (or take back) Ready at the table (``/transactions/table/ready``); two Readies trade."""

    kind: Literal["table_ready"] = "table_ready"
    partner_id: str
    ready: bool = True
    stamp: int


class TableClose(ActionBase):
    """Leave the table - nothing is exchanged (``/transactions/table/close``)."""

    kind: Literal["table_close"] = "table_close"
    partner_id: str


class DebtGive(ActionBase):
    """Put this seat's debt tokens in a holder's hand (``/debt/give``, RULES.md 47.3)."""

    kind: Literal["debt_give"] = "debt_give"
    holder_id: str
    count: int = 1
    debt_kind: Literal["tg", "commodities"] = "tg"


class DebtReturn(ActionBase):
    """Give an issuer their debt tokens back (``/debt/return``, RULES.md 47.3)."""

    kind: Literal["debt_return"] = "debt_return"
    issuer_id: str
    count: int = 1
    debt_kind: Literal["tg", "commodities"] = "tg"


class BoostRequest(ActionBase):
    """Ask a cooperative effect's owner (``/boosts/request``, RULES.md 54.15)."""

    kind: Literal["boost_request"] = "boost_request"
    boost_id: str
    trade_goods: int = 0
    commodities: int = 0
    debt_tokens: int = 0


class BoostWithdraw(ActionBase):
    """Withdraw this seat's boost request (``/boosts/withdraw``, RULES.md 54.15)."""

    kind: Literal["boost_withdraw"] = "boost_withdraw"
    offer_id: str


class ReactionPausePass(ActionBase):
    """Pass the protective reaction pause (``/reaction-pause/pass``, RULES.md 54.11)."""

    kind: Literal["reaction_pause_pass"] = "reaction_pause_pass"


class EpilogueVote(ActionBase):
    """Vote whether the victory was honorable (``/epilogue/vote``)."""

    kind: Literal["epilogue_vote"] = "epilogue_vote"
    choice: str


# --- Zastosowanie: te same funkcje core/ co routery ---------------------------------------------


def _open_table(s: GameState, c: EngineContext, a: TableOpen) -> GameState:
    return transaction_table.open_table(s, a.player_id, a.partner_id)


def _set_side(s: GameState, c: EngineContext, a: TableSide) -> GameState:
    return transaction_table.set_side(
        s, c.grid, a.player_id, a.partner_id, a.side.to_side(), a.target_player_id,
        frozenset(a.side.model_fields_set),
    )


def _set_ready(s: GameState, c: EngineContext, a: TableReady) -> GameState:
    return transaction_table.set_ready(
        s, c.grid, a.player_id, a.partner_id, a.ready, a.stamp
    )


def _close_table(s: GameState, c: EngineContext, a: TableClose) -> GameState:
    return transaction_table.close_table(s, a.player_id, a.partner_id)


def _give_debt(s: GameState, c: EngineContext, a: DebtGive) -> GameState:
    return debt.give_debt_tokens(s, a.player_id, a.holder_id, a.count, a.debt_kind)


def _return_debt(s: GameState, c: EngineContext, a: DebtReturn) -> GameState:
    return debt.return_debt_tokens(s, a.player_id, a.issuer_id, a.count, a.debt_kind)


def _request_boost(s: GameState, c: EngineContext, a: BoostRequest) -> GameState:
    return cooperative.request(
        s, c.registry, c.grid, a.player_id, a.boost_id,
        trade_goods=a.trade_goods, commodities=a.commodities,
        debt_tokens=a.debt_tokens, now=c.now,
    )


def _withdraw_boost(s: GameState, c: EngineContext, a: BoostWithdraw) -> GameState:
    return cooperative.decline(s, a.player_id, a.offer_id)


def _pass_pause(s: GameState, c: EngineContext, a: ReactionPausePass) -> GameState:
    return reaction_pause.pass_pause(s, a.player_id)


def _cast_vote(s: GameState, c: EngineContext, a: EpilogueVote) -> GameState:
    return epilogue.cast_vote(s, a.player_id, a.choice)


HANDLERS: dict[str, tuple[Guard | None, Apply]] = {
    # Routery tych tras tylko uzgadniają aktora z treścią (``merge_claimed``); reguły
    # (posiadanie, sąsiedztwo, faza, uprawnienie w oknie) waliduje ``core``.
    "table_open": (None, _open_table),
    "table_side": (None, _set_side),
    "table_ready": (None, _set_ready),
    "table_close": (None, _close_table),
    "debt_give": (None, _give_debt),
    "debt_return": (None, _return_debt),
    "boost_request": (None, _request_boost),
    "boost_withdraw": (None, _withdraw_boost),
    # Actor checks in the routers: the seat must be the claimed actor (``merge_claimed``) or
    # pass ``actor_rules.check(actor, player_id)`` - both are the identity of the bot's own seat.
    "reaction_pause_pass": (claimed("Pass the reaction window"), _pass_pause),
    "epilogue_vote": (claimed("Epilogue vote"), _cast_vote),
}

KINDS: frozenset[str] = frozenset(HANDLERS)
"""Kinds of this module (``actions`` adds them to the union and to ``_HANDLERS``)."""
