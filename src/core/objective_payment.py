"""Wydanie kosztu celów typu „Spend…" przy ich zdobywaniu (RULES.md 41.4).

R_objective_cards: cel wymagający wydania zasobów/żetonów trzeba opłacić w chwili
punktowania (w fazie statusu albo przy Imperial). Gracz może JAWNIE wskazać płatność
(``ObjectivePayment``: planety, trade goods, pule żetonów, karty, fragmenty); bez wskazania
silnik dobiera ją sam (``auto_payment``): najpierw wyczerpuje planety, brak dopłaca trade goods;
żetony dowodzenia schodzą najpierw z puli taktycznej, potem strategicznej.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from src.core import card_amounts, card_draw, command_tokens, economy, relic_fragments, spend_scope
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.objective_progress import (
    SPEND_OBJECTIVES,
    View,
    controlled_ready_planets,
    diversify_plan,
    fragment_matches_planet,
    has_tech_specialty,
    logic_for,
    mixed_spend_plan,
    planet_traits,
    spend_planets,
    threshold,
)
from src.core.payment import (
    apply_payment,
    ready_planet_values,
    trade_good_value,
    validate_payment,
)
from src.core.registry import StaticDataRegistry

_TRADE_GOODS = {"trade_routes", "centralize_trade"}
_TOKENS = {"lead", "galvanize"}
_RESOURCES = {"monument", "golden_age"}
_INFLUENCE = {"sway_council", "manipulate_law"}
_FRAGMENTS = {"dhw"}
_CARDS = {"fsn"}
_MIXED = card_amounts.MIXED_OBJECTIVES
_DW_FRAGMENTS = 2
_DW_PLANETS = 1


class ObjectivePayment(BaseModel):
    """Płatność za cel „Spend…": które zasoby gracz wydaje (puste pola = nie dotyczy celu)."""

    model_config = ConfigDict(extra="forbid")

    # Cele „X resources/influence": planety do wyczerpania + trade goods w zastępstwie.
    planets: list[str] = Field(default_factory=list)
    trade_goods: int = 0
    # Cele mieszane (Amass Wealth / Vast Reserves): planety osobno na zasoby i na wpływ.
    resource_planets: list[str] = Field(default_factory=list)
    influence_planets: list[str] = Field(default_factory=list)
    # Cele z żetonami dowodzenia: ile z której puli (tactical / fleet / strategic).
    tokens: dict[str, int] = Field(default_factory=dict)
    # Scepter of Emelpar (C_relics): 1 żeton „strategic" schodzi z rezerwy zamiast z puli.
    scepter: bool = False
    # Opt-in: commodities spent as trade goods for this payment (Xander, RULES.md 62.25).
    commodities_as_trade_goods: bool = False
    # Fire Shield Network: odrzucane karty akcji; Destroy Heretical Works: purgowane fragmenty.
    cards: list[str] = Field(default_factory=list)
    fragments: list[str] = Field(default_factory=list)


def spend_goal(objective_id: str, state: GameState, registry: StaticDataRegistry) -> int:
    """Ile trzeba wydać: przy celach mieszanych to próg KAŻDEJ części (Amass Wealth: po 3 zasoby,
    wpływ i TG), a nie suma postępu (``threshold`` = 9 liczy wszystkie trzy części razem).
    The number comes from the card text of ``registry`` (PAX erratum or official card); an
    objective not coded for the content set spends nothing (0, inert)."""
    if logic_for(registry, objective_id) is None:
        return 0
    if objective_id in _MIXED:
        return card_amounts.spend_amount(registry, objective_id)
    return threshold(objective_id, state, registry)


def spend_kind(objective_id: str, registry: StaticDataRegistry) -> str | None:
    """Rodzaj kosztu celu: trade_goods / tokens / resources / influence / mixed / cards /
    fragments; ``None`` gdy cel niczego nie kosztuje albo jest niezakodowany dla zestawu treści.

    ``registry`` is required: the active version decides whether the objective costs anything
    (R67 §67.8 point 7). A replaced objective with no variant declaration is inert, so no
    payment is offered; there is no official fallback in a PAX game.
    """
    logic = logic_for(registry, objective_id)
    if logic is None:
        return None
    if logic.spend_kind is not None:
        return logic.spend_kind
    if not logic.keeps_official_spend:
        return None
    if objective_id not in SPEND_OBJECTIVES:
        return None
    if objective_id in _TRADE_GOODS:
        return "trade_goods"
    if objective_id in _TOKENS:
        return "tokens"
    if objective_id in _FRAGMENTS:
        return "fragments"
    if objective_id in _CARDS:
        return "cards"
    if objective_id in _MIXED:
        return "mixed"
    return "resources" if objective_id in _RESOURCES else "influence"


def _pick_planets(
    candidates: list[tuple[str, int]], need: int
) -> tuple[list[str], int]:
    """Dobiera planety (id, wartość) tak, by pokryć ``need``; zwraca (id…, reszta do TG)."""
    chosen: list[str] = []
    remaining = need
    pool = sorted((c for c in candidates if c[1] > 0), key=lambda c: -c[1])
    while remaining > 0 and pool:
        fitting = [c for c in pool if c[1] <= remaining]
        pick = fitting[0] if fitting else min(pool, key=lambda c: c[1])
        pool.remove(pick)
        chosen.append(pick[0])
        remaining -= pick[1]
    return chosen, max(remaining, 0)


def auto_payment(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    player_id: str,
    objective_id: str,
) -> ObjectivePayment:
    """Płatność dobrana przez silnik (domyślna i podpowiedź w UI).

    Raises:
        ValueError: Gdy gracza nie stać.
    """
    kind = spend_kind(objective_id, registry)
    player = state.players[player_id]
    goal = spend_goal(objective_id, state, registry)
    if kind is None or kind == "trade_goods":
        return ObjectivePayment(trade_goods=goal if kind else 0)
    if kind == "planet_traits":
        trait_plan = diversify_plan(
            state, registry, controlled_ready_planets(state, registry, player_id)
        )
        if trait_plan is None:
            raise ValueError("You cannot afford this objective.")
        traits, specialty = trait_plan
        return ObjectivePayment(planets=[*traits, specialty])
    if kind == "tokens":
        from_tactical = min(command_tokens.pool_count(state, player_id, "tactical"), goal)
        strategic = goal - from_tactical
        # Scepter tylko gdy bez niego nie starcza (wyczerpanie reliktu to koszt).
        short = strategic > command_tokens.pool_count(state, player_id, "strategic")
        return ObjectivePayment(
            tokens={"tactical": from_tactical, "strategic": strategic},
            scepter=short
            and command_tokens.SOURCE_SCEPTER
            in command_tokens.strategy_token_sources(state, player_id),
        )
    if kind == "fragments":
        return ObjectivePayment(fragments=list(player.relic_fragments[:goal]))
    if kind == "fragments_planet":
        fragment_plan = _fragments_planet_plan(state, registry, player_id)
        if fragment_plan is None:
            raise ValueError("You cannot afford this objective.")
        fragments, planet = fragment_plan
        return ObjectivePayment(fragments=fragments, planets=[planet])
    if kind == "cards":
        return ObjectivePayment(cards=list(player.private.action_cards[:goal]))
    ready = View(state, registry, grid, player_id).ready_planets()
    if kind == "mixed":
        plan = mixed_spend_plan(
            ready, spend_planets(state, registry, player_id), player.trade_goods,
            goal,
        )
        if plan is None:
            raise ValueError("You cannot afford this objective.")
        res_planets, inf_planets, tg_spent = plan
        return ObjectivePayment(
            resource_planets=res_planets, influence_planets=inf_planets, trade_goods=tg_spent
        )
    spendable = spend_planets(state, registry, player_id).planets  # Archon's Gift (F_xxcha)
    values = [
        (p, (spendable[p].resources if kind == "resources" else spendable[p].influence))
        for p in ready
        if p in spendable
    ]
    spent, rest = _pick_planets(values, goal)
    rest = -(-rest // trade_good_value(state, player_id))
    if rest > player.trade_goods:
        raise ValueError("You cannot afford this objective.")
    return ObjectivePayment(planets=spent, trade_goods=rest)


def _validate_tokens(
    state: GameState, player_id: str, tokens: dict[str, int], goal: int, scepter: bool = False
) -> None:
    if scepter:
        if tokens.get("strategic", 0) < 1:
            raise ValueError("The Scepter of Emelpar replaces a token from your strategy pool.")
        if command_tokens.SOURCE_SCEPTER not in command_tokens.strategy_token_sources(
            state, player_id
        ):
            raise ValueError(
                "You cannot use the Scepter of Emelpar now (exhausted, or no token in your "
                "reinforcements)."
            )
    for pool, amount in tokens.items():
        if pool not in command_tokens.POOLS:
            raise ValueError("That command token pool is not known.")
        if amount < 0:
            raise ValueError("The number of command tokens cannot be negative.")
        from_sheet = amount - (1 if scepter and pool == "strategic" else 0)
        if from_sheet > command_tokens.pool_count(state, player_id, pool):
            raise ValueError(f"Not enough command tokens in the {pool} pool.")
    if sum(tokens.values()) != goal:
        raise ValueError(f"You must spend exactly {goal} command tokens.")


def _fragments_planet_plan(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
) -> tuple[list[str], str] | None:
    """Pick 2 distinct fragments and a ready planet matching one of them (PAX DHW)."""
    player = state.players.get(player_id)
    if player is None:
        return None
    fragments = list(dict.fromkeys(player.relic_fragments))
    if len(fragments) < _DW_FRAGMENTS:
        return None
    ready = controlled_ready_planets(state, registry, player_id)
    for planet_id in ready:
        for index, first in enumerate(fragments):
            for second in fragments[index + 1:]:
                if fragment_matches_planet(
                    state, registry, first, planet_id
                ) or fragment_matches_planet(state, registry, second, planet_id):
                    return [first, second], planet_id
    return None


def _validate_fragments_planet(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    payment: ObjectivePayment,
) -> None:
    """PAX Destroy Heretical Works: 2 fragments plus 1 matching ready controlled planet."""
    if (
        len(payment.fragments) != _DW_FRAGMENTS
        or len(set(payment.fragments)) != _DW_FRAGMENTS
    ):
        raise ValueError(f"You must purge exactly {_DW_FRAGMENTS} relic fragments.")
    player = state.players.get(player_id)
    owned = set(player.relic_fragments) if player is not None else set()
    for fragment_id in payment.fragments:
        if fragment_id not in owned:
            raise ValueError(f"You do not have the relic fragment '{fragment_id}'.")
    if len(payment.planets) != _DW_PLANETS:
        raise ValueError(f"You must exhaust exactly {_DW_PLANETS} planet.")
    planet_id = payment.planets[0]
    if planet_id not in set(controlled_ready_planets(state, registry, player_id)):
        raise ValueError(f"Planet {planet_id} is not yours or is already exhausted.")
    if not any(
        fragment_matches_planet(state, registry, fragment_id, planet_id)
        for fragment_id in payment.fragments
    ):
        raise ValueError(
            "That planet's trait does not match any purged relic fragment."
        )


def _validate_mixed(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    payment: ObjectivePayment,
    goal: int,
) -> None:
    if set(payment.resource_planets) & set(payment.influence_planets):
        raise ValueError("A planet cannot pay for both resources and influence.")
    resources = validate_payment(
        state, registry, player_id, "resources", payment.resource_planets, 0
    )
    influence = validate_payment(
        state, registry, player_id, "influence", payment.influence_planets, 0
    )
    # Wymóg „N trade goods” liczy TG sztukami; braki wpływu/zasobów pokrywa TG po swojej wartości
    # w płatności (Mirror Computing, RULES.md 62.8).
    worth = trade_good_value(state, player_id)
    needed = (
        goal + -(-max(0, goal - resources) // worth) + -(-max(0, goal - influence) // worth)
    )
    if payment.trade_goods < needed:
        raise ValueError(
            f"Payment too low: {payment.trade_goods} trade goods, {needed} needed."
        )
    if payment.trade_goods > economy.spendable_trade_goods(state, player_id):
        raise ValueError("Not enough trade goods.")


def _validate_planet_traits(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    payment: ObjectivePayment,
    goal: int,
) -> None:
    """PAX planet-exhaust cost: 3 different traits + 1 other planet with a specialty."""
    if len(payment.planets) != goal or len(set(payment.planets)) != goal:
        raise ValueError(f"You must exhaust exactly {goal} planets.")
    ready = set(controlled_ready_planets(state, registry, player_id))
    for planet_id in payment.planets:
        if planet_id not in ready:
            raise ValueError(f"Planet {planet_id} is not yours or is already exhausted.")
    if diversify_plan(state, registry, payment.planets) is None:
        raise ValueError(
            "This objective needs 3 planets with different traits and 1 other planet "
            "with a technology specialty."
        )


def _validate(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    objective_id: str,
    kind: str,
    payment: ObjectivePayment,
) -> None:
    """Sprawdza jawną płatność gracza względem kosztu celu (``ValueError`` = 422)."""
    goal = spend_goal(objective_id, state, registry)
    if kind == "tokens":
        _validate_tokens(state, player_id, payment.tokens, goal, payment.scepter)
    elif kind == "fragments":
        if len(payment.fragments) != goal or len(set(payment.fragments)) != goal:
            raise ValueError(f"You must purge exactly {goal} relic fragments.")
    elif kind == "fragments_planet":
        _validate_fragments_planet(state, registry, player_id, payment)
    elif kind == "cards":
        if len(payment.cards) != goal or len(set(payment.cards)) != goal:
            raise ValueError(f"You must discard exactly {goal} action cards.")
    elif kind == "mixed":
        _validate_mixed(state, registry, player_id, payment, goal)
    elif kind == "planet_traits":
        _validate_planet_traits(state, registry, player_id, payment, goal)
    elif kind in ("resources", "influence"):
        total = validate_payment(
            state, registry, player_id, kind, payment.planets, payment.trade_goods  # type: ignore[arg-type]
        )
        if total < goal:
            raise ValueError(f"Payment too low: {total}/{goal} {kind}.")


def pay_for_objective(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    player_id: str,
    objective_id: str,
    payment: ObjectivePayment | None = None,
) -> GameState:
    """Zwraca NOWY stan po opłaceniu celu; cele bez kosztu zwraca bez zmian (klon).

    ``payment=None`` => płatność dobiera silnik (``auto_payment``); w przeciwnym razie
    wykonuje się dokładnie wskazana płatność gracza (po walidacji).

    Raises:
        ValueError: Gdy gracza nie stać albo wskazana płatność jest nielegalna.
    """
    opted = spend_scope.opted_in(player_id) or (
        payment is not None and payment.commodities_as_trade_goods
    )
    with spend_scope.commodities_as_trade_goods(player_id, opted):
        return _pay_for_objective(state, registry, grid, player_id, objective_id, payment)


def _pay_for_objective(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    player_id: str,
    objective_id: str,
    payment: ObjectivePayment | None,
) -> GameState:
    new_state = state.clone()
    kind = spend_kind(objective_id, registry)
    if kind is None:
        return new_state
    pay = (
        payment
        if payment is not None
        else auto_payment(new_state, registry, grid, player_id, objective_id)
    )
    if payment is not None:
        _validate(new_state, registry, player_id, objective_id, kind, pay)
    goal = spend_goal(objective_id, new_state, registry)
    if kind == "trade_goods":
        economy.spend_as_trade_goods(new_state, player_id, goal)
    elif kind == "tokens":
        # Żetony z wybranych pul wracają do rezerwy; „strategic" przez centralny punkt
        # (Scepter of Emelpar: jeden z nich może zejść z rezerwy - C_relics).
        for pool, amount in pay.tokens.items():
            if pool != "strategic":
                command_tokens.spend_to_reinforcements(new_state, player_id, pool, amount)
                continue
            for index in range(amount):
                source = (
                    command_tokens.SOURCE_SCEPTER
                    if pay.scepter and index == 0
                    else command_tokens.SOURCE_POOL
                )
                command_tokens.spend_strategy_token(new_state, player_id, source=source)
    elif kind == "fragments":
        relic_fragments.purge_chosen(new_state, player_id, pay.fragments)
    elif kind == "fragments_planet":
        relic_fragments.purge_chosen(new_state, player_id, pay.fragments)
        apply_payment(new_state, player_id, pay.planets, 0)
    elif kind == "cards":
        card_draw.discard_chosen_action_cards(new_state, player_id, pay.cards)
    elif kind == "mixed":
        apply_payment(
            new_state, player_id, [*pay.resource_planets, *pay.influence_planets], pay.trade_goods
        )
    elif kind == "planet_traits":
        apply_payment(new_state, player_id, pay.planets, 0)
    else:
        apply_payment(new_state, player_id, pay.planets, pay.trade_goods)
    return new_state


def spend_spec(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    player_id: str,
    objective_id: str,
) -> dict[str, Any] | None:
    """Opis kosztu celu dla UI (camelCase): co można wydać + podpowiedź silnika.

    ``None`` dla celów bez kosztu. ``suggested`` bywa ``None``, gdy gracza nie stać.
    """
    kind = spend_kind(objective_id, registry)
    player = state.players.get(player_id)
    if kind is None or player is None:
        return None
    spec: dict[str, Any] = {
        "kind": kind,
        "goal": spend_goal(objective_id, state, registry),
        "tradeGoods": economy.spendable_trade_goods(state, player_id),
        "commodities": economy.lendable_commodities(state, player_id),
        "tradeGoodValue": trade_good_value(state, player_id),
    }
    if kind in ("resources", "influence"):
        spec["planets"] = ready_planet_values(state, registry, player_id, kind)  # type: ignore[arg-type]
    elif kind == "planet_traits":
        spec["planets"] = {
            planet_id: {
                "traits": sorted(planet_traits(state, registry, planet_id)),
                "specialty": has_tech_specialty(state, registry, planet_id),
            }
            for planet_id in controlled_ready_planets(state, registry, player_id)
        }
    elif kind == "mixed":
        spec["resourcePlanets"] = ready_planet_values(state, registry, player_id, "resources")
        spec["influencePlanets"] = ready_planet_values(state, registry, player_id, "influence")
    elif kind == "tokens":
        spec["pools"] = {
            p: command_tokens.pool_count(state, player_id, p) for p in command_tokens.POOLS
        }
        # Scepter of Emelpar gotowy i żeton w rezerwie: UI pokazuje przełącznik (C_relics).
        spec["scepter"] = command_tokens.SOURCE_SCEPTER in command_tokens.strategy_token_sources(
            state, player_id
        )
    elif kind == "cards":
        spec["cards"] = list(player.private.action_cards)
    elif kind == "fragments":
        spec["fragments"] = list(player.relic_fragments)
    elif kind == "fragments_planet":
        spec["fragments"] = list(player.relic_fragments)
        spec["planets"] = {
            planet_id: {
                "traits": sorted(planet_traits(state, registry, planet_id)),
                "specialty": has_tech_specialty(state, registry, planet_id),
            }
            for planet_id in controlled_ready_planets(state, registry, player_id)
        }
    try:
        suggested = auto_payment(state, registry, grid, player_id, objective_id)
        spec["suggested"] = suggested.model_dump()
    except ValueError:
        spec["suggested"] = None
    return spec
