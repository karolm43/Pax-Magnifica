"""Social candidates of an autonomous bot seat (RULES.md 65.9): reactions, tables, boosts, vote.

Same contract as ``legal``: candidates come ONLY from the seat's own projection (``obs.view``),
the FIRST one is the safe default, and the final word belongs to the Referee (``apply_action``).
The module knows no rules: it asks ``core`` enumerators (``cooperative.available``,
``transaction_table.tables_of``, ``transaction.trade_partners``, ``epilogue.voters``,
``promissory_play.playability``) and composes payloads.

Families and their place in ``legal_actions`` (autonomous seats only):

* ``reactions`` - the protective reaction pause: pass first, then every playable reaction card
  and reaction promissory note; nothing once the seat has passed, so the table knows the bot is
  done (RULES.md 54.11, 65.9). A seat with nothing playable is passed by the engine at once
  (``reaction_window.auto_passers``); in network play it still clicks Pass (:func:`may_pass`).
* ``tables`` - a table this seat sits at: Ready when ``bot_accepts`` says yes, otherwise close
  (then the opposite), and filling the seat's own newly opened table with one simple trade. A
  table the other side has not touched yet is waited out, never closed - that is what keeps two
  bots from opening and closing tables forever.
* ``proposals`` - one table opening per legal neighbour in the seat's own turn, AFTER the safe
  default.
* ``boosts`` - every cooperative effect ``core`` lists as available, each affordable price once.
* ``epilogue`` - the honor vote, as for a person.
* ``asked_component`` - one filter for the shared faction-component families: a BOT seat does not
  repeat a free window use that only asks another player to decide (Slumberstate Computing) when
  ``core.asks`` recorded that ask this round.

Documented limit (⚠️ ASSUMPTION, RULES.md 65.9): every such request is recorded in
``GameState.asks`` by ``core`` (public, round-scoped, written also for people) and a BOT seat asks
for the same ``(kind, target, subject)`` at most once per round. A completed transaction still
blocks a repeat through ``PlayerState.transacted_with``; people are never refused.
"""

from __future__ import annotations

from typing import Any

from src.core import (
    asks,
    bot_seat,
    cooperative,
    epilogue,
    faction_components,
    promissory_play,
    queued_plays,
    reaction_window,
    rules_hooks,
    transaction,
    transaction_table,
)
from src.core.game_state import GameState, HeldPlay, Phase, ReactionPause
from src.engine import actions_components as cmp
from src.engine import actions_social as social
from src.engine import legal_components as lc
from src.engine import legal_tactical as lt
from src.engine.actions import Action

_MAX_PER_FAMILY = 12  # warianty odpowiedzi formularza (jak ``legal_components``)
_MAX_TRADE = 3  # do tylu commodities/trade goods w jednej propozycji (prosty handel)
_MAX_COUNTER = 3  # equal-value counter-sides offered to a table partner
_MAX_BOOST_PRICES = 3  # warianty zapłaty za jeden boost (progowany)
_MAX_PARTNERS = 5  # tylu partnerów-handlowych w jednej turze (3-6 graczy)


# --- Reakcje -----------------------------------------------------------------------------------


def may_pass(state: GameState, window: HeldPlay | ReactionPause, player_id: str) -> bool:
    """Is this seat still to click Pass?

    In network play a bot the engine has passed for clicks too: the table sees the pass commits,
    so a bot that stayed silent would show that it holds nothing (RULES.md 54.11).
    """
    clicks = not reaction_window.unlimited(state) and bot_seat.autonomous(
        state.players.get(player_id)
    )
    done = window.answered if clicks else window.passed
    return player_id in window.eligible and player_id not in done


def reaction_actions(scan: lc.Scan) -> list[Action]:
    """Pass the protective pause first; nothing at all once this seat has passed."""
    pause = scan.s.reaction_pause
    if pause is None or not may_pass(scan.s, pause, scan.pid):
        return []
    return [social.ReactionPausePass(player_id=scan.pid)]


def reaction_plays(scan: lc.Scan) -> list[Action]:
    """Reaction action cards and reaction promissory notes playable right now (own hand only).

    A seat with a pending queued play (RULES.md 54.17) offers nothing more: its play is already
    submitted, a second one would only be refused by core, and the seat passes the pause instead
    (one pending queued play per player).
    """
    if queued_plays.pending_for(scan.s, scan.pid) is not None:
        return []
    return [*lt.reaction_card_plays(scan.obs, scan.ctx), *_promissory_reactions(scan)]


def _promissory_reactions(scan: lc.Scan) -> list[Action]:
    if not scan.player.private.promissory_notes:
        return []
    from src.engine import legal  # local: ``legal`` imports this module

    result: list[Action] = []
    for row in promissory_play.playability(scan.s, scan.ctx.registry, scan.pid):
        if not row["reaction"] or not row["playable"] or not row["implemented"]:
            continue
        note_id = str(row["note_id"])
        inputs = promissory_play.form(scan.s, scan.ctx.registry, scan.pid, note_id)["inputs"]
        result.extend(
            cmp.PromissoryPlay(player_id=scan.pid, note_id=note_id, params=params)
            for params in legal.offer_param_variants(inputs)[:_MAX_PER_FAMILY]
        )
    return result


# --- Stół transakcji ---------------------------------------------------------------------------


def _autonomous(scan: lc.Scan) -> bool:
    return bot_seat.autonomous(scan.s.players.get(scan.pid))


def accepts(
    give: transaction.TransactionSide, receive: transaction.TransactionSide
) -> bool:
    """The seat's judgement of a table: it accepts when it gets at least what it gives.

    The SAME judgement the engine uses for a passive bot (``transaction.bot_accepts``,
    RULES.md 47.1b) - one implementation, two callers (RULES.md 65.9). Binding deal terms stay
    off for bots (RULES.md 47.7).
    """
    return transaction.bot_accepts(give, receive)


def table_actions(scan: lc.Scan) -> list[Action]:
    """Decisions at the tables this seat sits at (empty = nothing to do there now)."""
    if not _autonomous(scan):
        return []
    result: list[Action] = []
    for table in transaction_table.tables_of(scan.s, scan.pid):
        result.extend(_one_table(scan, table))
    return result


def _judged(
    table: Any, pid: str, other: str, theirs: transaction.TransactionSide,
    mine: transaction.TransactionSide,
) -> list[Action]:
    """Ready/Close by the judgement: giving more than getting puts Close first.

    Used for EVERY decision of a seat with goods on the table, so a partner's Ready on an empty
    side can never make the seat hand its goods over (free gifts): if it would give more than it
    gets, ``TableClose`` is the default and ``TableReady`` the other candidate.
    """
    ready = social.TableReady(
        player_id=pid, partner_id=other, ready=True, stamp=table.stamp
    )
    close = social.TableClose(player_id=pid, partner_id=other)
    return [ready, close] if accepts(theirs, mine) else [close, ready]


def _counter_side(
    scan: lc.Scan, mine: transaction.TransactionSide, other: str
) -> social.SocialSide | None:
    """Counter a request on this seat's own side that it cannot fulfil (RULES.md 47.1c).

    Uses the shared core helper (the same drop-what-you-do-not-hold treatment the passive bot
    gets at Ready); None when the side is already valid. The result carries only the changed
    fields (per-field merge).
    """
    cleaned, changed = transaction.drop_unheld_components(
        scan.s, scan.pid, other, mine
    )
    if not changed:
        return None
    updates = {name: getattr(cleaned, name) for name in changed}
    return social.SocialSide.model_validate(updates)


def _one_table(scan: lc.Scan, table: Any) -> list[Action]:
    pid = scan.pid
    other = transaction_table.other_of(table, pid)
    if other not in scan.s.players:
        return []
    if pid in table.ready:
        return []  # the seat already confirmed; the other side decides now
    mine = transaction_table.side_of(table, pid)
    theirs = transaction_table.side_of(table, other)
    counter = _counter_side(scan, mine, other)
    if counter is not None:
        # Answer an impossible request with a counter-offer instead of stalling (47.1c).
        return [social.TableSide(player_id=pid, partner_id=other, side=counter)]
    if theirs.is_empty():
        if mine.is_empty():
            if table.opener != pid:
                return []  # the opener has not put anything yet - wait, never close it
            return [
                social.TableSide(player_id=pid, partner_id=other, side=shape)
                for shape in trade_shapes(scan, other)
            ]
        if other in table.ready:
            # The partner readied with nothing on its side: the seat would give its goods for
            # nothing. NEVER a lone Ready - the judgement puts Close first in that case.
            return _judged(table, pid, other, theirs, mine)
        return []  # the partner has not answered yet - wait
    if mine.is_empty():
        # The partner offers goods and this seat has put nothing: counter with an equal-value
        # side (the fair default), then the judgement (Ready when taking a gift is fine).
        counters = [
            social.TableSide(player_id=pid, partner_id=other, side=shape)
            for shape in counter_shapes(scan, theirs)
        ]
        return [*counters, *_judged(table, pid, other, theirs, mine)]
    # Both sides on the table: the judgement decides, the opposite follows.
    return _judged(table, pid, other, theirs, mine)


def trade_shapes(scan: lc.Scan, partner_id: str) -> list[social.SocialSide]:
    """A small set of simple trades this seat can offer a partner (⚠️ ASSUMPTION, RULES.md 65.9).

    Only the seat's OWN side can be placed by the seat (RULES.md 47.1b), so a shape is what the
    seat gives: commodities for the partner's commodities (min of both, commodities are public),
    trade goods for a promissory note, commodities for the partner's trade goods.
    """
    me = scan.s.players[scan.pid]
    other = scan.s.players[partner_id]
    shapes: list[social.SocialSide] = []
    commodities = min(me.commodities, other.commodities, _MAX_TRADE)
    if commodities > 0:
        shapes.append(social.SocialSide(commodities=commodities))
    # How many notes a player holds is public (RULES.md 65.2); their identity is not, so the
    # projection keeps the count, not the hand.
    notes = other.hidden_card_counts.get("promissory_notes", 0)
    notes = notes or len(other.private.promissory_notes)  # a state that is not a projection
    if me.trade_goods > 0 and notes > 0:
        shapes.append(social.SocialSide(trade_goods=min(me.trade_goods, 1)))
    goods = min(me.commodities, other.trade_goods, _MAX_TRADE)
    if goods > 0:
        shape = social.SocialSide(commodities=goods)
        if shape not in shapes:
            shapes.append(shape)
    return shapes


def counter_shapes(
    scan: lc.Scan, offered: transaction.TransactionSide
) -> list[social.SocialSide]:
    """Equal-value sides this seat can place against what the partner put on the table.

    The responder used to answer an offer of goods with only Ready/Close, so "commodities for
    commodities" never happened and a human could make a bot accept a gift-shaped table after
    putting nothing there. Simple shapes of the SAME value (``transaction.side_value``): the
    seat's commodities for the offer, its trade goods for the offer, or a commodity+trade-good
    mix; a best-effort side smaller than the offer only when nothing equal is affordable. Bounded
    (⚠️ ASSUMPTION, RULES.md 65.9); the seat places a side at most once (only while its own side
    is empty), so the candidates cannot loop.
    """
    target = transaction.side_value(offered)
    if target <= 0:
        return []
    me = scan.s.players[scan.pid]
    shapes: list[social.SocialSide] = []

    def add(shape: social.SocialSide) -> None:
        if not shape.model_dump(exclude_defaults=True) or shape in shapes:
            return
        shapes.append(shape)

    if me.commodities >= target:
        add(social.SocialSide(commodities=target))
    if me.trade_goods >= target:
        add(social.SocialSide(trade_goods=target))
    # A mixture that adds up exactly (commodities first): as many as fit, the rest in TG.
    commodities = min(me.commodities, target)
    rest = target - commodities
    if commodities > 0 and 0 < rest <= me.trade_goods:
        add(social.SocialSide(commodities=commodities, trade_goods=rest))
    if not shapes:
        # Nothing equals the offer: give what is affordable (the judgement then prefers Ready
        # when the seat still gets at least what it gives).
        commodities = min(me.commodities, target)
        trade_goods = min(me.trade_goods, target - commodities)
        add(social.SocialSide(commodities=commodities, trade_goods=trade_goods))
    return shapes[:_MAX_COUNTER]


def proposals(scan: lc.Scan) -> list[Action]:
    """Open one table with each legal partner in the seat's own turn (after the safe default)."""
    s = scan.s
    if not _autonomous(scan) or s.phase is not Phase.ACTION or s.active_player_id != scan.pid:
        return []
    if transaction_table.tables_of(s, scan.pid):
        return []  # one table at a time
    result: list[Action] = []
    for partner in sorted(transaction.trade_partners(s, scan.ctx.grid, scan.pid)):
        if len(result) >= _MAX_PARTNERS:
            break
        if partner in scan.player.transacted_with:
            continue  # a completed transaction already used the one this turn (RULES.md 47)
        if asks.recorded(s, scan.pid, asks.TABLE_OPEN, target=partner):
            # Already asked this partner this round (also when a table was closed after the ask):
            # one mechanism for tables, boosts and free window asks (RULES.md 65.9).
            continue
        if not transaction.components_allowed(s, scan.ctx.grid, scan.pid, partner):
            continue
        if not trade_shapes(scan, partner):
            continue
        result.append(social.TableOpen(player_id=scan.pid, partner_id=partner))
    return result


# --- Boosty kooperacyjne -----------------------------------------------------------------------


def boosts(scan: lc.Scan) -> list[Action]:
    """Every cooperative effect ``core`` lists as available, each affordable price once.

    A boost asks its owner (a component-based entry is rebuilt on every read), so the round record
    from ``core.asks`` is what keeps two autonomous seats from asking and declining for ever:
    the same boost id is requested at most once per round (⚠️ ASSUMPTION, RULES.md 65.9).
    """
    if not _autonomous(scan):
        return []
    s = scan.s
    me = scan.player
    result: list[Action] = []
    for row in cooperative.available(s, scan.ctx.registry, scan.ctx.grid, scan.pid):
        if row.get("pending") is not None:
            continue  # a request for it is already open
        if asks.recorded(s, scan.pid, asks.BOOST_REQUEST, target=str(row["owner"]),
                         subject=str(row["id"])):
            continue  # already asked its owner this round
        owner = s.players.get(str(row["owner"]))
        payable = bool(row.get("payable"))
        prices: list[tuple[int, int, int]] = []
        if bot_seat.engine_decides(owner):
            # A passive bot owner accepts from ``BOT_MIN_PAYMENT`` (or debt tokens) only.
            if payable and me.trade_goods >= cooperative.BOT_MIN_PAYMENT:
                prices.append((cooperative.BOT_MIN_PAYMENT, 0, 0))
            elif not payable:
                prices.append((0, 0, 1))
        else:
            prices.append((0, 0, 0))
        price = row.get("price")
        if price is not None and payable and 0 < int(price) <= me.trade_goods:
            prices.append((int(price), 0, 0))
        seen: set[tuple[int, int, int]] = set()
        for trade_goods, commodities, debt_tokens in prices[:_MAX_BOOST_PRICES]:
            key = (trade_goods, commodities, debt_tokens)
            if key in seen:
                continue
            seen.add(key)
            result.append(
                social.BoostRequest(
                    player_id=scan.pid, boost_id=str(row["id"]),
                    trade_goods=trade_goods, commodities=commodities, debt_tokens=debt_tokens,
                )
            )
    return result


# --- Epilog ------------------------------------------------------------------------------------


def epilogue_actions(scan: lc.Scan) -> list[Action]:
    """The honor vote after the game ended: as for a person (RULES.md 65.9)."""
    s: GameState = scan.s
    if not _autonomous(scan) or s.winner_id is None:
        return []
    if scan.pid not in epilogue.voters(s):
        return []
    votes = s.epilogue.votes if s.epilogue is not None else {}
    if scan.pid in votes or (s.epilogue is not None and s.epilogue.result is not None):
        return []
    return [
        social.EpilogueVote(player_id=scan.pid, choice=epilogue.HONORABLE),
        social.EpilogueVote(player_id=scan.pid, choice=epilogue.DISHONORABLE),
    ]


# --- Free window uses that only ask another player ---------------------------------------------


def _decider_keys() -> frozenset[str]:
    """Component keys with a hook that creates a decision for another player (``decider``)."""
    keys = (
        rules_hooks.hook_component_key(hook)
        for hook in rules_hooks.all_hooks()
        if hook.decider is not None
    )
    return frozenset(key for key in keys if key)


def asks_another(scan: lc.Scan, kind: str, component: str) -> bool:
    """Does using this component create a decision for ANOTHER player (a request, not a choice)?

    Generic on purpose (RULES.md 65.9): a hook with a ``decider`` different from its owner
    (``decide=True`` / optional offers, e.g. Slumberstate Computing) or a mutual cooperative
    component (``cooperative.register_pull_component(..., mutual=True)``). Such a use is free to
    repeat and only asks somebody else - exactly what the round record bounds.
    """
    key = faction_components.effect_key(kind, component)
    # ``all_hooks`` loads the hook package, which also fills the cooperative registrations;
    # ask it first so the mutual check below sees every component.
    if key in scan.get("decider_keys", _decider_keys):
        return True
    spec = cooperative.spec_for(key, component=True, registry=scan.ctx.registry)
    return spec is not None and spec.mutual


def _asked_target(state: GameState, action: cmp.FactionComponentPlay) -> str | None:
    """Who this component use asks, when the action's params say so (public info only).

    Slumberstate Computing names the planet; its controller is the decider recorded in
    ``core.asks``. A ``target`` param naming a player is the fallback. ``None`` = not derivable
    generically, and the filter then bounds the component as a whole (documented).
    """
    planet = action.params.get("planet")
    if isinstance(planet, str):
        for system in state.systems.values():
            owner = system.planet_owners.get(planet)
            if owner:
                return owner
    target = action.params.get("target")
    if isinstance(target, str) and target in state.players:
        return target
    return None


def recorded_ask(state: GameState, player_id: str, action: Action) -> bool:
    """Did ``player_id`` already make this free request in the current round (``core.asks``)?

    The bound ``asked_component`` gives a BOT seat; exposed on its own so the fuzzer can apply the
    same bound to the HUMAN seats it drives (a simulated human is never a griefing one: repeating
    a request that only asks another player is legal and bounded only by this record, RULES.md
    65.9). Never used by the UI: a person may ask as often as they like.
    """
    if not isinstance(action, cmp.FactionComponentPlay):
        return False
    key = faction_components.effect_key(action.component_kind, action.component_id)
    return asks.recorded(
        state, player_id, asks.FACTION_COMPONENT,
        target=_asked_target(state, action), subject=key,
    )


def asked_component(scan: lc.Scan, action: Action) -> bool:
    """Should a BOT seat be offered this ``faction_component_play`` at all this round?

    ``True`` = the same free ask was already made this round (``core.asks``); the generator skips
    it. The bound is per ASKED PLAYER (the planet's controller from the params) when the target is
    derivable, per component otherwise. Applies to passive and autonomous BOT seats alike (the
    passive bot used to loop too); people's requests are recorded but never filtered.
    """
    if not isinstance(action, cmp.FactionComponentPlay):
        return False
    if not asks_another(scan, action.component_kind, action.component_id):
        return False
    return recorded_ask(scan.s, scan.pid, action)


__all__ = [
    "accepts",
    "asked_component",
    "asks_another",
    "boosts",
    "epilogue_actions",
    "proposals",
    "reaction_actions",
    "reaction_plays",
    "recorded_ask",
    "table_actions",
    "trade_shapes",
]
