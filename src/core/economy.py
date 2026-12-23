"""Ekonomia gracza: trade goods i commodities — JEDYNE miejsce zmiany tych liczników.

RULES.md 43.1a (punkty centralne): każda zmiana ``PlayerState.trade_goods`` i
``PlayerState.commodities`` w ``core/`` idzie przez funkcje tego modułu (wyjątek: God-Mode
w ``core/board_edit.py``). Dzięki temu efekt kart/zdolności wpływający na ekonomię (np. „wydawaj
commodities jak trade goods", zmiana liczby zdobywanych TG) dopisujemy w JEDNYM miejscu, a nie
w każdym wydarzeniu, w którym gracz wydaje albo zdobywa trade goods.

Źródło reguł: ``docs/rules_tirules/R_trade_goods.md``, ``R_commodities.md``,
``R_transactions.md``. Wartości liczbowe (np. commodity value) pochodzą ze stanu gracza
(``commodity_value`` ustawione z danych frakcji w setupie), nie z kodu.

Wszystkie funkcje są małymi operacjami na STANIE przekazanym przez wołającego (``state`` to
KLON roboczy — tak samo jak ``payment.apply_payment``); nie klonują go same.
"""

from __future__ import annotations

from src.core import bot_seat, exhaust, planet_stats, rules_hooks, spend_scope, triggers
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, PlayerState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry

# Commodity value SET to a value (Absol Economic Equality: "all players have a commodity value of
# 3"): a FORBID point read by :func:`commodity_value`; modifiers stop applying while the source is
# in play. Defined next to its reader; hooks register against this constant.
COMMODITY_VALUE_SET = "economy.commodity_value_set"


def _player(state: GameState, player_id: str) -> PlayerState:
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    return player


def gain_trade_goods(
    state: GameState, player_id: str, amount: int, *, cause: str = "", from_supply: bool = True
) -> None:
    """Gracz zdobywa ``amount`` trade goods (R_trade_goods).

    ``cause`` trafia do zdarzenia ``TRADE_GOODS_GAINED``: ``"transaction"`` (TG z transakcji -
    Pillage reaguje raz na samą transakcję), ``"convert"`` (zamiana commodities - to nie jest
    „zdobycie” dla Pillage, F_mentak), ``"pillage"`` (RULES.md 62.8).
    ``from_supply=False``: the trade goods come from another player, a strategy card or a leader
    card - not from the supply (Artuno the Betrayer reacts only to the supply, RULES.md 62.21).
    """
    if amount < 0:
        raise ValueError("The amount of trade goods to gain cannot be negative.")
    _player(state, player_id).trade_goods += amount
    if amount > 0:
        triggers.fire(
            state, GameEvent.TRADE_GOODS_GAINED, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "amount": amount, "cause": cause,
                 "from_supply": from_supply and cause != "convert"},
        )


def stash_on_leader(state: GameState, player_id: str, leader_id: str, amount: int) -> None:
    """Places ``amount`` trade goods from the supply onto the player's leader card (Artuno the
    Betrayer: "place an equal number of trade goods on this card", RULES.md 62.21). The player
    keeps the trade goods they gained - the card holds an equal number on top of them."""
    if amount < 0:
        raise ValueError("The amount of trade goods to place cannot be negative.")
    player = _player(state, player_id)
    player.leader_trade_goods = {
        **player.leader_trade_goods,
        leader_id: player.leader_trade_goods.get(leader_id, 0) + amount,
    }


def release_from_leader(state: GameState, player_id: str, leader_id: str) -> int:
    """The player gains every trade good lying on their leader card (not from the supply -
    F_nomad artuno 3). Returns the amount."""
    player = _player(state, player_id)
    amount = player.leader_trade_goods.get(leader_id, 0)
    if amount <= 0:
        return 0
    player.leader_trade_goods = {
        k: v for k, v in player.leader_trade_goods.items() if k != leader_id
    }
    gain_trade_goods(state, player_id, amount, cause="leader_card", from_supply=False)
    return amount


def spend_trade_goods(
    state: GameState, player_id: str, amount: int, *, taken: bool = False,
    spent: bool = True,
) -> None:
    """Gracz traci ``amount`` trade goods (wydaje je); za mało → ``ValueError``.

    ``taken=True``: another player's effect takes them (Pillage) - not the player spending, so a
    pending Pillage decision does not block it (F_mentak pillage: one Pillage per trade good
    gained one at a time). ``spent=False``: a hand-over to another player (a transaction gift),
    which is not spending them as a cost (R_trade_goods, PAX L4 Disruptors)."""
    if amount < 0:
        raise ValueError("The amount of trade goods to spend cannot be negative.")
    player = _player(state, player_id)
    if amount > 0 and not taken and any(
        o.event == GameEvent.TRADE_GOODS_GAINED.value and o.label == "Pillage"
        and o.ctx.get("player") == player_id
        for o in state.pending_offers
    ):  # F_mentak pillage 11: no spending between the Pillage conditions and its resolution
        raise ValueError("Trade goods cannot be spent while a Pillage decision is pending.")
    if amount > player.trade_goods:
        raise ValueError(f"Not enough trade goods: {amount} > {player.trade_goods}.")
    player.trade_goods -= amount
    if amount > 0 and not taken and spent:
        # "After you spend N trade goods" (PAX L4 Disruptors): the ONE place trade goods are paid
        # as a cost. A gift (``spent=False``) or a take (``taken``) is not a spend (R_trade_goods).
        rules_hooks.run_persistent(
            rules_hooks.POINT_PAYMENT_TRADE_GOODS_PAID, state, player_id,
            {"player": player_id, "amount": amount},
        )


def refund_trade_goods(state: GameState, player_id: str, amount: int) -> None:
    """Zwrot WYDANYCH trade goods (cofnięcie części zapłaty, np. Doctor Sucaban po zapłacie).

    To nie jest „zdobycie" TG (R_trade_goods) - bez zdarzenia ``TRADE_GOODS_GAINED``.
    """
    if amount < 0:
        raise ValueError("The amount of trade goods to refund cannot be negative.")
    _player(state, player_id).trade_goods += amount


def refund_spent(
    state: GameState, player_id: str, amount: int, *, spent: int, commodities: int
) -> None:
    """Refunds ``amount`` of a payment of ``spent`` trade goods, ``commodities`` of which were
    commodities (RULES.md 62.25): trade goods come back first, a commodity never comes back as a
    trade good. A refund is capped like every other commodity write: the value may have dropped
    since the payment (``R_commodities/rules-reference/2``)."""
    back = min(amount, spent - commodities)
    refund_trade_goods(state, player_id, back)
    _add_capped(state, player_id, amount - back)


def commodity_lender(state: GameState, player_id: str) -> str | None:
    """The player whose component lets ``player_id`` spend commodities as trade goods in ONE spend
    (PERMIT hook of ``payment.commodities_as_trade_goods``, ctx ``spender``) - the spender's own
    first, then in seat id order; ``None`` = nobody (Xander Alexin Victori III, RULES.md 62.25).

    Availability only - nothing is exhausted here; the spend itself is opt-in (``spend_scope``).
    """
    if player_id not in state.players:
        return None
    ctx = {"spender": player_id}
    for owner in [player_id, *sorted(p for p in state.players if p != player_id)]:
        if rules_hooks.permits(rules_hooks.POINT_PAYMENT_COMMODITIES_AS_TG, state, owner, ctx):
            return owner
    return None


def lendable_commodities(state: GameState, player_id: str) -> int:
    """Commodities the player could add to a payment by opting in (0 = no lender / none held).

    Also 0 for a passive bot seat, which never opts in. Exception, made by the bot's move list
    (``legal_tactical.production_orders``) and not here: a mandatory production grant that no
    ordinary order can pay is still answered with commodities a lender allows, because it cannot
    be skipped.
    """
    player = _player(state, player_id)
    # ⚠️ ASSUMPTION (RULES.md 62.25): a passive bot never opts in, so nothing is offered to it.
    # An autonomous bot seat is asked like a person (RULES.md 65.9).
    if player.commodities <= 0 or bot_seat.engine_decides(player):
        return 0
    return player.commodities if commodity_lender(state, player_id) is not None else 0


def affordable_trade_goods(state: GameState, player_id: str) -> int:
    """What the player could spend as trade goods WITH the opt-in (views, "can you afford it?")."""
    return _player(state, player_id).trade_goods + lendable_commodities(state, player_id)


def spendable_trade_goods(state: GameState, player_id: str) -> int:
    """Ile TG-ekwiwalentów gracz może wydać: trade goods (+ commodities w ramach opt-in).

    Commodities liczą się tylko w zakresie ``spend_scope.commodities_as_trade_goods`` (gracz
    zaznaczył w płatności „spend commodities as trade goods") i gdy hook PERMIT punktu
    ``payment.commodities_as_trade_goods`` któregoś gracza na to pozwala (Xander - RULES.md 62.25).
    """
    player = _player(state, player_id)
    if spend_scope.opted_in(player_id) and commodity_lender(state, player_id) is not None:
        return player.trade_goods + player.commodities
    if spend_scope.is_potential():  # "could they pay?" - never a payment itself
        return affordable_trade_goods(state, player_id)
    return player.trade_goods


def spend_as_trade_goods(state: GameState, player_id: str, amount: int) -> int:
    """Wydaje ``amount`` TG-ekwiwalentów: najpierw trade goods, resztę commodities (hook).

    Raises:
        ValueError: Gdy ``amount`` przekracza ``spendable_trade_goods``.
    """
    if amount < 0:
        raise ValueError("The amount of trade goods to spend cannot be negative.")
    with spend_scope.potential(False):
        spendable = spendable_trade_goods(state, player_id)
    if amount > spendable:
        raise ValueError(f"Not enough trade goods: {amount} > {spendable}.")
    from_trade_goods = min(amount, _player(state, player_id).trade_goods)
    from_commodities = amount - from_trade_goods
    # The lender pays its cost NOW - when commodities are actually spent as trade goods, for this
    # single instance only (Xander exhausts here - F_keleres xander 1, RULES.md 62.25).
    lender = commodity_lender(state, player_id) if from_commodities > 0 else None
    spend_trade_goods(state, player_id, from_trade_goods)
    spend_commodities(state, player_id, from_commodities)
    if lender is not None:
        rules_hooks.run_persistent(
            rules_hooks.POINT_PAYMENT_TRADE_GOODS_SPENT, state, lender,
            {"spender": player_id, "amount": amount, "commodities": from_commodities},
        )
    return from_commodities


def commodity_value(state: GameState, player_id: str) -> int:
    """Commodity value gracza = wartość z arkusza frakcji + modyfikatory (Dynamis Core: +2).

    JEDYNE miejsce odczytu commodity value w regułach (RULES.md 43.1a); modyfikatory to hooki
    MODIFY punktu ``economy.commodity_value``. Hook FORBID ``economy.commodity_value_set``
    USTAWIA wartość (Absol Economic Equality: „all players have a commodity value of 3”);
    ustawiona wartość ignoruje modyfikatory, dopóki źródło jest w grze.
    """
    pinned = rules_hooks.forbidden(COMMODITY_VALUE_SET, state, player_id)
    if pinned:
        return max(0, min(int(value) for value in pinned))
    base = _player(state, player_id).commodity_value
    return max(0, rules_hooks.modify(rules_hooks.POINT_COMMODITY_VALUE, state, player_id, base))


def cap_commodities(state: GameState, player_id: str) -> None:
    """Zwraca do puli commodities ponad commodity value (po utracie modyfikatora; mutuje)."""
    player = _player(state, player_id)
    player.commodities = min(player.commodities, commodity_value(state, player_id))


def settle_commodities(state: GameState) -> None:
    """Returns EVERY player's excess commodities to the supply (mutates).

    The commodity value is a maximum (``R_commodities/rules-reference/2``). Whenever it drops -
    a law repealed or blanked for a turn (Law's Order), Dynamis Core lost, a station changing
    hands - the excess returns at once (``C_relics/dynamis-core/1``) and is NOT restored when the
    value rises again (user decision 2026-12-09). ``step_settle`` calls this after every step, the
    ONE post-action path for the whole engine (RULES.md 43.1a, 65.1).
    """
    for player_id in list(state.players):
        cap_commodities(state, player_id)


def commodity_gap(state: GameState, player_id: str) -> int:
    """Ile commodities brakuje graczowi do commodity value (nie można mieć więcej)."""
    player = _player(state, player_id)
    return max(0, commodity_value(state, player_id) - player.commodities)


def _add_capped(state: GameState, player_id: str, amount: int) -> int:
    """Adds ``amount`` commodities, never above the value; returns what really arrived.

    The ONE capped commodity write (refund, gain). No event: ``gain_commodities`` announces its
    own gain; a refund is not a gain (``refund_trade_goods``).
    """
    gained = min(amount, commodity_gap(state, player_id))
    _player(state, player_id).commodities += gained
    return gained


def gain_commodities(state: GameState, player_id: str, amount: int) -> int:
    """Gracz zdobywa do ``amount`` commodities, nie przekraczając commodity value.

    Returns:
        Ile commodities faktycznie przybyło (0, gdy gracz jest już na maksimum).
    """
    if amount < 0:
        raise ValueError("The amount of commodities to gain cannot be negative.")
    gained = _add_capped(state, player_id, amount)
    _announce_gain(state, player_id, gained)
    return gained


def _announce_gain(state: GameState, player_id: str, gained: int) -> None:
    """"When <player> gains commodities" (Siphon, RULES.md 62.30) - only a real gain."""
    if gained > 0:
        triggers.fire(
            state, GameEvent.COMMODITIES_GAINED, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "amount": gained},
        )


def replenish_commodities(state: GameState, player_id: str, *, open_window: bool = True) -> None:
    """Uzupełnia commodities gracza do wartości z jego arkusza frakcji (nie więcej).

    ``open_window=False``: oferty „after replenishes” (The Stillness of Stars) nie otwierają
    własnego okna - czekają w oknie secondary karty strategii (primary Trade, RULES.md 62.9).
    """
    player = _player(state, player_id)
    before = player.commodities
    player.commodities = max(player.commodities, commodity_value(state, player_id))
    _announce_gain(state, player_id, player.commodities - before)
    state.replenish_seq = {
        **state.replenish_seq, player_id: state.replenish_seq.get(player_id, 0) + 1
    }
    if player_id not in state.last_replenished:
        state.last_replenished = [*state.last_replenished, player_id]
    triggers.fire(
        state, GameEvent.COMMODITIES_REPLENISHED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id}, open_window=open_window,
    )


def spend_commodities(state: GameState, player_id: str, amount: int) -> None:
    """Gracz traci ``amount`` commodities (wydaje je); za mało → ``ValueError``."""
    if amount < 0:
        raise ValueError("The amount of commodities to spend cannot be negative.")
    player = _player(state, player_id)
    if amount > player.commodities:
        raise ValueError(f"Not enough commodities: {amount} > {player.commodities}.")
    player.commodities -= amount


def convert_commodities_to_trade_goods(state: GameState, player_id: str, amount: int) -> None:
    """Zamienia ``amount`` własnych commodities na tyle samo trade goods (R_commodities)."""
    spend_commodities(state, player_id, amount)
    gain_trade_goods(state, player_id, amount, cause="convert")


def convert_station_commodities(
    state: GameState, registry: StaticDataRegistry, player_id: str, station: str
) -> int:
    """Exhausts a controlled READY space station to convert ALL commodities into trade goods.

    ``R_space_stations`` notes/6, ``R_commodities`` notes/4: "A player may exhaust a space station
    at any time to convert any commodities that they have into trade goods." The station is a
    planet card for exhaustion (notes 5), but not a planet, so the conversion is a plain
    "convert" (``R_commodities`` rules-reference/5.3: those trade goods are not gained for the
    purpose of triggering other abilities). Player-initiated at any time - ``POST
    /stations/convert-commodities``.

    Returns:
        The number of commodities converted.

    Raises:
        ValueError: Unknown player, not a space station, not controlled by that player, the
            station is exhausted, or the player has no commodities to convert.
    """
    player = _player(state, player_id)
    if not planet_stats.is_space_station(registry, station):
        raise ValueError(f"{station} is not a space station.")
    if not any(
        system.planet_owners.get(station) == player_id for system in state.systems.values()
    ):
        raise ValueError("You do not control that space station.")
    if station in player.exhausted_planets:
        raise ValueError("That space station is already exhausted.")
    if player.commodities <= 0:
        raise ValueError("You have no commodities to convert.")
    exhaust.exhaust_planets(state, player_id, [station])
    amount = player.commodities
    convert_commodities_to_trade_goods(state, player_id, amount)
    return amount


def give_to_player(
    state: GameState,
    giver_id: str,
    receiver_id: str,
    *,
    trade_goods: int = 0,
    commodities: int = 0,
    cause: str = "",
    taken: bool = False,
) -> None:
    """Przekazuje trade goods i commodities innemu graczowi (transakcja, R_transactions).

    R_commodities: commodity oddana innemu graczowi staje się u odbiorcy trade good.
    ``taken=True``: the receiver takes them (Pillage - see ``spend_trade_goods``).
    """
    # Validate BOTH amounts before mutating anything: a failed transfer must not burn TG.
    giver = _player(state, giver_id)
    _player(state, receiver_id)
    if trade_goods < 0 or commodities < 0:
        raise ValueError("The amount to give cannot be negative.")
    if trade_goods > giver.trade_goods:
        raise ValueError(f"Not enough trade goods: {trade_goods} > {giver.trade_goods}.")
    if commodities > giver.commodities:
        raise ValueError(f"Not enough commodities: {commodities} > {giver.commodities}.")
    spend_trade_goods(state, giver_id, trade_goods, taken=taken, spent=False)
    spend_commodities(state, giver_id, commodities)
    gain_trade_goods(
        state, receiver_id, trade_goods + commodities, cause=cause, from_supply=False
    )
    if commodities > 0:
        # "When you give a number of commodities to ..." (Dark Pact, RULES.md 62.20): the ONE
        # place every commodity hand-over goes through (transactions, Trade Agreement).
        triggers.fire(
            state, GameEvent.COMMODITIES_GIVEN, Moment.AFTER, subject=giver_id,
            ctx={"player": giver_id, "to": receiver_id, "commodities": commodities,
                 "cause": cause},
        )
