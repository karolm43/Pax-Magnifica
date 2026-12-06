"""Wydawanie wpływu / zasobów z planet i trade goods (wspólne dla kart strategii).

R_influence / R_resources / R_trade_goods: wartość planety wydaje się, WYCZERPUJĄC jej kartę;
trade good może zastąpić 1 wpływ lub 1 zasób. Wydanie jest dobrowolnie nadpłacalne
(nadwyżka przepada). Funkcje są CZYSTE; ``apply_payment`` mutuje przekazany KLON.

Produkcja (``core/production.py``: ``Spend``, ``auto_pay``) dobiera płatność po swojemu, ale
samo WYDANIE (wyczerpanie planet + zdjęcie TG) idzie tą samą funkcją ``apply_payment``, tak jak
płatności za cele (``core/objective_payment.py``); ten moduł obsługuje też karty strategii
(Leadership — wpływ, Technology — zasoby), gdzie gracz JAWNIE wskazuje planety. Trade goods
zmienia wyłącznie ``core/economy.py`` (RULES.md 43.1a).
"""

from __future__ import annotations

from typing import Any, Literal

from src.core import economy, exhaust, relic_planets, rules_hooks
from src.core import offer_inputs as oi
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.planet_stats import influence_of, resources_of
from src.core.registry import StaticDataRegistry

Kind = Literal["influence", "resources"]


def ready_planet_values(
    state: GameState, registry: StaticDataRegistry, player_id: str, kind: Kind
) -> dict[str, int]:
    """Planety gracza GOTOWE do wydania → ich wartość (wpływ lub zasoby)."""
    player = state.players.get(player_id)
    if player is None:
        return {}
    exhausted = set(player.exhausted_planets)
    flex = flex_spend(state, player_id)
    value_of = influence_of if kind == "influence" else resources_of
    values: dict[str, int] = {}
    owners = [(p, o) for system in state.systems.values() for p, o in system.planet_owners.items()]
    owners += list(state.offboard_planets.items())  # Custodia Vigilia (RULES.md 62.25)
    owners += [(card, player_id) for card in player.ocean_cards]  # ocean cards (62.26)
    for planet_id, owner in owners:
        if owner == player_id and planet_id not in exhausted:
            value = value_of(state, registry, planet_id)
            if flex:  # Archon's Gift: jedna albo druga wartość, nie obie (F_xxcha)
                value = max(
                    resources_of(state, registry, planet_id),
                    influence_of(state, registry, planet_id),
                )
            values[planet_id] = value
    # Relikty działające jak karta planety (The Triad): zasoby i wpływ równe, gdy gotowe.
    # The Syncretone is registered for VOTING only (``spendable`` False): never a payment.
    for pseudo, value in relic_planets.values(state, registry, player_id).items():
        if not relic_planets.spendable(registry, relic_planets.relic_of(pseudo)):
            continue
        if relic_planets.relic_of(pseudo) not in player.exhausted_relics:
            values[pseudo] = value
    return values


def flex_spend(state: GameState, player_id: str) -> bool:
    """Czy gracz wydaje wpływ jak zasoby i zasoby jak wpływ (Archon's Gift, RULES.md 62.9).

    JEDYNE miejsce tej decyzji: hook PERMIT ``payment.flex_spend``. Dotyczy tylko wydawania
    (płatności, produkcja), nie wartości planety w innych efektach (F_xxcha).
    """
    return rules_hooks.permits(
        rules_hooks.POINT_PAYMENT_FLEX_SPEND, state, player_id
    ) or planet_swap(state, player_id)


def planet_swap(state: GameState, player_id: str) -> bool:
    """May the player swap a planet's resource and influence values when exhausting it (PAX
    Archon's Gift)? The swap only ever helps, so the larger value is used - for spending
    (``flex_spend``) and for agenda votes (``agenda_phase._planets_of``)."""
    return rules_hooks.permits(rules_hooks.POINT_PAYMENT_PLANET_SWAP, state, player_id)


def trade_good_value(state: GameState, player_id: str) -> int:
    """Ile zasobów albo wpływu jest wart 1 trade good gracza w płatności (bazowo 1).

    JEDYNE miejsce tej wartości (RULES.md 43.1a): hook MODIFY ``payment.trade_good_value``
    (Mirror Computing: +1, RULES.md 62.8). Wymóg wydania samych TG (cel „spend N trade goods”)
    liczy TG sztukami, nie tą wartością.
    """
    bonus = rules_hooks.modify(rules_hooks.POINT_PAYMENT_TRADE_GOOD_VALUE, state, player_id, 0)
    return 1 + max(0, bonus)


def parse_payment(payload: dict[str, Any]) -> tuple[list[str], int]:
    """Wyciąga z payloadu ``planets`` (lista id) i ``trade_goods`` (int ≥ 0)."""
    planets = payload.get("planets", [])
    if not isinstance(planets, list) or not all(isinstance(p, str) for p in planets):
        raise ValueError("'planets' must be a list of planet ids.")
    tg = payload.get("trade_goods", 0)
    if isinstance(tg, bool) or not isinstance(tg, int) or tg < 0:
        raise ValueError("'trade_goods' must be a non-negative integer.")
    return list(planets), tg


def validate_payment(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    kind: Kind,
    planets: list[str],
    trade_goods: int,
) -> int:
    """Sprawdza legalność płatności i zwraca wydaną wartość (planety + TG).

    Raises:
        ValueError: Duplikat planety, planeta nie gotowa / nie gracza, za mało TG.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(f"Unknown player: {player_id}")
    if len(set(planets)) != len(planets):
        raise ValueError("The same planet was selected twice.")
    ready = ready_planet_values(state, registry, player_id, kind)
    for planet_id in planets:
        if planet_id not in ready:
            raise ValueError(f"Planet {planet_id} is not yours or is already exhausted.")
    spendable = economy.spendable_trade_goods(state, player_id)
    if trade_goods > spendable:
        raise ValueError(f"Not enough trade goods: {trade_goods} > {spendable}.")
    return sum(ready[p] for p in planets) + trade_goods * trade_good_value(state, player_id)


def apply_payment(state: GameState, player_id: str, planets: list[str], trade_goods: int) -> None:
    """Wyczerpuje planety i zabiera TG (mutuje klon; zakłada wcześniejszą walidację).

    Central spend point (RULES.md 43.1a): emits ``RESOURCES_SPENT``/WHEN (Aello, Doctor Sucaban,
    Mirror Computing - RULES.md 54)."""
    if planets or trade_goods:
        from src.core import triggers  # local: triggers imports hooks that import this module

        triggers.fire(state, GameEvent.RESOURCES_SPENT, Moment.WHEN, subject=player_id,
                      ctx={"player": player_id, "planets": list(planets),
                           "trade_goods": trade_goods})
    exhaust.exhaust_planets(state, player_id, planets)
    economy.spend_as_trade_goods(state, player_id, trade_goods)


def payment_inputs(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    kind: Kind,
    cost: int,
    *,
    hint: str = "",
    trade_goods_key: str = "trade_goods",
    required: bool = False,
    auto_trade_goods: bool = True,
    when: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Form fields for spending ``cost`` influence/resources (ready planets + trade goods).

    ONE implementation for every card that asks the player to pay a fixed amount (Firmament
    plots, Sol/Letnev/Keleres DEPLOY, PAX Duranium Armor / Gravity Drive). ``kind`` picks the
    planet value; trade goods are always 1 each. ``auto_trade_goods`` fills the gap with trade
    goods for the "Auto" answer; ``required`` marks a mandatory cost decision. ``when`` makes the
    fields depend on an earlier answer (``offer_inputs.when_in``), so a payment block can match
    the CHOSEN option's cost (PAX Fleet Logistics / Psychoarchaeology, T-0111).
    """
    from src.core.hooks.card_labels import planet_name  # local: avoids a hooks import cycle

    ready = ready_planet_values(state, registry, player_id, kind)
    planets = [
        (planet_id, planet_name(registry, planet_id), value)
        for planet_id, value in sorted(ready.items())
    ]
    spendable = economy.spendable_trade_goods(state, player_id)
    auto = (
        max(0, min(spendable, cost - sum(ready.values())))
        if auto_trade_goods
        else None
    )
    items = [
        oi.payment_planets(
            planets, kind, cost, hint=hint, trade_goods_key=trade_goods_key,
            required=required,
        ),
        oi.number(
            trade_goods_key,
            "Trade goods to spend",
            0,
            min(spendable, cost),
            auto=auto,
        ),
    ]
    if when is not None:
        for item in items:
            item["when"] = dict(when)
    return items


def can_pay(
    state: GameState, registry: StaticDataRegistry, player_id: str, kind: Kind, cost: int
) -> bool:
    """Can the player cover ``cost`` with ready planets and trade goods?"""
    ready = ready_planet_values(state, registry, player_id, kind)
    return sum(ready.values()) + economy.spendable_trade_goods(state, player_id) >= cost


def pay_cost(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    params: Any,
    kind: Kind,
    cost: int,
    *,
    trade_goods_key: str = "trade_goods",
) -> None:
    """Validate and apply a fixed payment from offer/form params (MUTATES the clone).

    Raises:
        ValueError: The chosen planets/trade goods do not cover ``cost``.
    """
    planets = [str(p) for p in params.get("planets") or ()]
    trade_goods = int(params.get(trade_goods_key) or 0)
    paid = validate_payment(state, registry, player_id, kind, planets, trade_goods)
    if paid < cost:
        raise ValueError(f"Spend {cost} {kind} (you chose {paid}).")
    apply_payment(state, player_id, planets, trade_goods)


# --- Ready-cost payment (PAX Hyper Metabolism, T-0111) ----------------------------------------


def can_ready_tech(
    state: GameState, registry: StaticDataRegistry, player_id: str, tech_id: str
) -> bool:
    """Can the player pay what a game effect asks to ready ``tech_id`` (0 = always)?"""
    cost = exhaust.ready_cost(state, player_id, tech_id)
    return not cost or can_pay(state, registry, player_id, "influence", cost)


def ready_payment_inputs(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    tech_ids: list[str],
    *,
    when: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Payment fields for the largest ready cost among ``tech_ids`` (one block per group).

    The caller groups the card's ``tech`` options by their ``exhaust.ready_cost`` and conditions
    each block on those options (``offer_inputs.when_in``), so the form shows the cost of the
    CHOSEN technology (PAX Hyper Metabolism, T-0111).
    """
    cost = max((exhaust.ready_cost(state, player_id, tech_id) for tech_id in tech_ids), default=0)
    if not cost:
        return []
    return payment_inputs(
        state, registry, player_id, "influence", cost,
        hint=f"Spend {cost} influence to ready the technology.",
        when=when,
    )


def pay_ready_cost(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    params: Any,
    tech_id: str,
) -> int:
    """Pay the card's ready cost through the central payment point; returns the amount paid.

    The value feeds ``exhaust.ready_technology(..., paid=...)`` so the effect cannot ready a
    costly card for free.
    """
    cost = exhaust.ready_cost(state, player_id, tech_id)
    if cost:
        pay_cost(state, registry, player_id, params, "influence", cost)
    return cost
