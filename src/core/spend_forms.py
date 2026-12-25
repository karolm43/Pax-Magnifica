"""The "spend commodities as trade goods" toggle in forms and offers (RULES.md 62.25).

``rules_hooks`` wraps every effect, form and condition at registration and ``triggers`` runs event
hooks in ``answer_scope``, so a card that spends trade goods needs no code of its own:

* a form is built twice - as it is and with ``spend_scope.potential()``. When lent commodities
  change it, the player gets the second form plus the toggle (``spend_scope.FLAG``). Without the
  toggle the old limits still hold (``baseMax``) and "Auto" never uses commodities;
* a condition passes when the cost can be paid with or without lent commodities; when it can be
  paid only with them, the toggle is the only answer (an optional offer can still be declined);
* the effect runs in the scope of the answer's toggle - also when a held card resolves later.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from typing import Any

from src.core import offer_inputs as oi
from src.core import spend_scope
from src.core.game_state import GameState

Inputs = list[dict[str, Any]]


def toggle(
    commodities: int, *, required: bool = False, when: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The toggle: never preselected; ``required`` = the cost cannot be paid without it;
    ``when`` = shown only after the earlier answer named by a condition."""
    options = [oi.option(spend_scope.YES, f"Use commodities (up to {commodities})")]
    if not required:
        options.insert(0, oi.option(spend_scope.NO, "Do not use"))
    return oi.choice(
        spend_scope.FLAG, "Spend commodities as trade goods", options,
        "Trade goods are spent first. Xander Alexin Victori III is exhausted only if commodities "
        "are spent, and only for this payment.",
        always=True, optional=not required, when=when,
    )


def _slot(item: Mapping[str, Any]) -> str:
    """A form may repeat a key under different conditions (one payment block per cost)."""
    return repr((item["key"], item.get("when")))


def _payer_marks(inputs: Inputs) -> dict[str, tuple[str, str]]:
    """``{trade goods key: (payer id, payer choice key)}`` for per-payer payment markers."""
    marks: dict[str, tuple[str, str]] = {}
    for item in inputs:
        marker = item.get("payment")
        if not marker or "payer" not in marker:
            continue
        entry = (str(marker["payer"]), str(marker["payerKey"]))
        key = str(marker["tradeGoods"])
        if key in marks and marks[key] != entry:
            raise ValueError(f"Payment field {key!r} is shared by different payers.")
        marks[key] = entry
    return marks


def _merge(strict: Inputs, loose: Inputs, owned: int | Mapping[str, int]) -> Inputs:
    """``loose`` with the limits and defaults of ``strict`` for an answer without the toggle.
    ``owned`` = what that answer may spend in a payment block only the loose form has (one
    amount, or one per trade goods field for a chosen-payer form)."""
    base = {_slot(item): item for item in strict}
    paid_with = {str(item["payment"]["tradeGoods"]) for item in loose if "payment" in item}
    merged: Inputs = []
    for source in loose:
        item = dict(source)
        old = base.get(_slot(item))
        if old is None and item["key"] in paid_with:
            limit = owned.get(item["key"], 0) if isinstance(owned, Mapping) else owned
            old = {name: min(int(item[name]), limit) for name in ("max", "auto") if name in item}
        if old is not None and item.get("kind") in ("number", "multi"):
            if int(old.get("max", 0)) < int(item.get("max", 0)):
                item["baseMax"] = int(old.get("max", 0))
            if "auto" in old:
                item["auto"] = old["auto"]
        merged.append(item)
    return merged


def build(
    state: GameState,
    player_id: str,
    make: Callable[[], Inputs],
    payable: Callable[[], bool] | None = None,
) -> Inputs:
    """The form of ``make`` with the toggle when lent commodities matter. ``payable`` = the
    ability's own condition (a fixed cost changes the condition, not the form).

    Per-payer payment markers (``as_payment(..., payer=..., payer_key=...)``) read the chosen
    answer's player instead of the actor: one toggle per payer with lendable commodities,
    conditioned on the payer choice, and each payment block keeps its own payer's limit."""
    from src.core import economy  # local: economy imports rules_hooks

    strict = make()
    if player_id not in state.players:
        return strict
    marks = _payer_marks(strict)
    commodities = 0
    payer_key = ""
    lenders: dict[str, int] = {}
    owned: int | Mapping[str, int]
    if marks:
        payer_keys = {key for _, key in marks.values()}
        if len(payer_keys) != 1:
            raise ValueError("A per-payer payment form has one payer choice field.")
        payer_key = next(iter(payer_keys))
        lenders = {
            tg_key: economy.lendable_commodities(state, pid)
            for tg_key, (pid, _key) in marks.items()
        }
        owned = {
            tg_key: economy.spendable_trade_goods(state, pid)
            for tg_key, (pid, _key) in marks.items()
        }
        if not any(lenders.values()):
            return strict
    else:
        commodities = economy.lendable_commodities(state, player_id)
        owned = economy.spendable_trade_goods(state, player_id)
        if commodities <= 0:
            return strict
    with spend_scope.potential():
        loose = make()
        payable_with = payable is not None and payable()
    required = payable_with and payable is not None and not payable()
    if loose == strict and not required:
        return strict
    required = required or (oi.has_legal_answer(loose) and not oi.has_legal_answer(strict))
    if marks:
        # shortcut: the conditional toggles share the form-wide required flag (the chosen-payer
        # form has a decline); compute it per payer when a form without one needs it.
        toggles = [
            toggle(count, required=required, when=oi.when_in(payer_key, pid))
            for tg_key, (pid, _key) in marks.items()
            if (count := lenders[tg_key]) > 0
        ]
        merged = _merge(strict, loose, owned)
        at = next(i for i, item in enumerate(merged) if item.get("key") == payer_key) + 1
        return [*merged[:at], *toggles, *merged[at:]]
    return [toggle(commodities, required=required), *_merge(strict, loose, owned)]


def wrap_effect(fn: Callable[..., None]) -> Callable[..., None]:
    """The effect pays in the scope of its own answer."""

    @functools.wraps(fn)
    def run(state: GameState, registry: Any, player_id: str, params: Mapping[str, Any]) -> None:
        with spend_scope.commodities_as_trade_goods(player_id, spend_scope.chosen(params)):
            fn(state, registry, player_id, params)

    return run


def wrap_inputs(fn: Callable[..., Inputs]) -> Callable[..., Inputs]:
    """The effect's form, with the toggle when it matters."""

    @functools.wraps(fn)
    def run(state: GameState, registry: Any, player_id: str) -> Inputs:
        return build(state, player_id, lambda: fn(state, registry, player_id))

    return run


@contextmanager
def payer_scope(actor_id: str, payer_id: str, params: Mapping[str, Any]) -> Iterator[None]:
    """Scope of a payment made by the answer's chosen ``payer_id`` on the actor's action.

    The registered effect wrapper opened ``actor_id``'s scope; this drops it and opts in the
    chosen payer instead of the actor (Titan Prototype)."""
    with spend_scope.commodities_as_trade_goods(actor_id, False):
        with spend_scope.commodities_as_trade_goods(payer_id, spend_scope.chosen(params)):
            yield


def wrap_condition(fn: Callable[..., bool] | None) -> Callable[..., bool] | None:
    """The hook is offered also when only lent commodities cover its cost."""
    if fn is None:
        return None

    @functools.wraps(fn)
    def run(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        with spend_scope.potential():
            return fn(state, player_id, ctx)

    return run


def wrap_blocker(fn: Callable[..., str | None]) -> Callable[..., str | None]:
    """A window use is open also when only lent commodities cover its cost (its form asks)."""

    @functools.wraps(fn)
    def run(state: GameState, registry: Any, player_id: str) -> str | None:
        with spend_scope.potential():
            return fn(state, registry, player_id)

    return run


def wrap_offer_inputs(
    fn: Callable[..., Inputs] | None, condition: Callable[..., bool] | None
) -> Callable[..., Inputs] | None:
    """The hook's form; ``condition`` = its UNWRAPPED condition (fixed costs)."""
    if fn is None and condition is None:
        return None

    def run(state: GameState, registry: Any, player_id: str, ctx: Mapping[str, Any]) -> Inputs:
        return build(
            state,
            player_id,
            lambda: fn(state, registry, player_id, ctx) if fn is not None else [],
            (lambda: bool(condition(state, player_id, ctx))) if condition is not None else None,
        )

    return run


def answer_scope(player_id: str, ctx: Mapping[str, Any]) -> AbstractContextManager[None]:
    """Scope in which ``triggers`` runs an event hook: the decider's answer decides (no answer =
    no opt-in, also for a hook fired inside another payment). ``Hook.fn`` itself stays unwrapped -
    callers select hooks by function identity (``hook_filter``)."""
    params = ctx.get("params")
    return spend_scope.commodities_as_trade_goods(
        str(ctx.get("decider") or player_id),
        isinstance(params, Mapping) and spend_scope.chosen(params),
    )
