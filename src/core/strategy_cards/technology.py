"""Technology (inicjatywa 7, base) — RULES.md 49.2, R_technology_sc + R_technology.

Primary: zbadaj 1 technologię (za darmo); potem MOŻESZ zbadać drugą, wydając 6 zasobów.
Secondary (1 żeton ze strategy pool): wydaj 4 zasoby i zbadaj 1 technologię. Prerekwizyty
obowiązują zawsze; druga technologia primary może korzystać z pierwszej. Planety wyczerpane
na specjalność (skip prerekwizytu) nie mogą jednocześnie płacić zasobami - są już wyczerpane.
"""

from __future__ import annotations

from typing import Any

from src.core import (
    ability_notes,
    economy,
    exhaust,
    payment,
    rules_hooks,
    spend_scope,
    technology,
)
from src.core.component_text import component_name
from src.core.game_state import GameState
from src.core.payment import parse_payment, ready_planet_values
from src.core.planet_stats import planet_stats
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards.base import CardContext, CardSpec, Draft
from src.core.strategy_cards.common import str_list

INITIATIVE = 7
SECOND_RESEARCH_COST = 6  # primary: „spending six resources"
SECONDARY_COST = 4  # secondary: „one command token … and four resources"

STEP_FREE = "research"
STEP_PAID = "research_paid"
_SECOND_DONE = "second_done"  # draft: the paid research came with the free one (one window)


def _next_step(step: str, draft: Draft) -> str | None:
    if step == STEP_FREE and not draft.get(_SECOND_DONE):
        return STEP_PAID
    return None


def _research_with_cost(
    state: GameState, ctx: CardContext, player_id: str, payload: dict[str, Any], cost: int
) -> str:
    """Bada technologię z payloadu i pobiera ``cost`` zasobów (mutuje klon). Zwraca id."""
    cost = _card_cost(state, player_id, cost)
    tech_id = payload.get("tech")
    if not isinstance(tech_id, str):
        raise ValueError("Choose a technology to research.")
    skips = str_list(payload, "skips")
    plan = technology.plan_research(state, ctx.registry, player_id, tech_id, skips)
    compound = payload.get("compound_planet")
    if cost > 0 and isinstance(compound, str) and compound:
        # Specialist Compounds: planeta ze specjalnością zamiast zasobów (RULES.md 62.3).
        technology.validate_specialty_payment(state, ctx.registry, player_id, plan, compound)
        exhaust.exhaust_planets(state, player_id, (compound,))
        cost = 0
    elif cost > 0:
        # Centralna zapłata (zniżka Doctor Sucaban, ślad dla okien po zapłacie - RULES.md 62.3).
        planets, trade_goods = parse_payment(payload)
        with spend_scope.commodities_as_trade_goods(player_id, spend_scope.chosen(payload)):
            technology.pay_research(
                state, ctx.registry, player_id, cost, planets, trade_goods,
                skip_planets=plan.reserved_planets,
                discounts=str_list(payload, "discounts"),
            )
    technology.apply_research(state, player_id, plan)
    return tech_id


def _on_step(
    state: GameState,
    ctx: CardContext,
    owner_id: str,
    step: str,
    draft: Draft,
    payload: dict[str, Any],
) -> None:
    if step == STEP_FREE:
        second = payload.get("second")
        if payload.get("tech") is None:
            draft["researched"] = []  # „can research" - wolno zrezygnować
            technology.consume_research_grants(state, owner_id)
            if isinstance(second, dict) and second.get("tech") is None:
                draft[_SECOND_DONE] = True  # "Don't research" in the one window: both declined
            return
        draft["researched"] = [_research_with_cost(state, ctx, owner_id, payload, 0)]
        if isinstance(second, dict):
            # Both researches chosen in one window: the paid step resolves right here.
            draft[_SECOND_DONE] = True
            _on_step(state, ctx, owner_id, STEP_PAID, draft, second)
    elif step == STEP_PAID:
        if payload.get("tech") is None:
            technology.consume_research_grants(state, owner_id)
            return  # druga technologia jest opcjonalna
        tech_id = _research_with_cost(state, ctx, owner_id, payload, SECOND_RESEARCH_COST)
        draft["researched"] = [*draft.get("researched", []), tech_id]
    else:
        raise ValueError(f"Unknown Technology step: {step}")


def as_primary(state: GameState, player_id: str) -> bool:
    """Czy secondary gracza rozstrzyga się jak primary (hook PERMIT, Brilliant - RULES.md 62.3)."""
    return rules_hooks.permits(
        rules_hooks.POINT_STRATEGY_SECONDARY_AS_PRIMARY, state, player_id,
        {"initiative": INITIATIVE},
    )


def _secondary(
    state: GameState, ctx: CardContext, player_id: str, payload: dict[str, Any]
) -> None:
    if as_primary(state, player_id):
        # Primary zamiast secondary: 1 technologia za darmo, potem opcjonalnie druga za 6.
        ability_notes.note_point(
            state, player_id, rules_hooks.POINT_STRATEGY_SECONDARY_AS_PRIMARY,
            "resolved the Technology primary ability instead of the secondary",
        )
        if payload.get("tech") is not None:
            _research_with_cost(state, ctx, player_id, payload, 0)
        second = payload.get("second")
        if isinstance(second, dict) and second.get("tech") is not None:
            _research_with_cost(state, ctx, player_id, second, SECOND_RESEARCH_COST)
        return
    _research_with_cost(state, ctx, player_id, payload, SECONDARY_COST)


def _card_cost(state: GameState, player_id: str, cost: int) -> int:
    """Koszt badania kartą Technology (Minister of Sciences: bez zasobów - RULES.md 51.6)."""
    if cost > 0 and rules_hooks.permits(rules_hooks.POINT_TECHNOLOGY_SC_FREE, state, player_id):
        return 0
    return cost


def research_options(
    state: GameState, ctx: CardContext, player_id: str, cost: int
) -> dict[str, Any]:
    """Wszystko, czego okno badania potrzebuje (drzewo, specjalności, płatność, koszt)."""
    return research_view(state, ctx.registry, player_id, _card_cost(state, player_id, cost))


def _source_name(registry: StaticDataRegistry, component: str) -> str:
    """Name of the leader behind a granted skip (``leaders:<id>``)."""
    leader = registry.leaders.get(component.partition(":")[2])
    return leader.name if leader is not None else component


def _holder(state: GameState, registry: StaticDataRegistry, player_id: str) -> dict[str, Any]:
    """A holder of a research discount, for the toggle in the research window."""
    faction = registry.factions.get(state.players[player_id].faction or "")
    return {
        "player": player_id,
        "faction": state.players[player_id].faction,
        "name": faction.name if faction is not None else player_id,
    }


def _research_commodities(state: GameState, player_id: str) -> int:
    """Commodities the player may spend as resources in THIS research payment (T-0114).

    ``economy.lendable_commodities`` asks the lender hook; a card whose text is tied to research
    (PAX Yin Spinner) answers only inside the research purpose scope.
    """
    with spend_scope.research():
        return economy.lendable_commodities(state, player_id)


def _symbol_sources(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, list[dict[str, Any]]]:
    """Every source of technology symbols per colour, for the research window.

    Technologies (one entry per coloured technology owned), planets with a technology
    specialty (ONE entry per specialty - a two-specialty planet appears twice, possibly under
    two colours; ``usable`` is exactly membership in ``technology.specialty_skip_options``,
    so an exhausted planet is unusable unless Psychoarchaeology lets it give its specialty),
    and other effects granting virtual prerequisites (``technology.virtual_prerequisites`` -
    Brother Omar, the PAX Quantumcore's second colour) named after their component.
    ``owned_colors`` keeps counting technologies only; this is display data on top of it.
    """
    player = state.players[player_id]
    sources: dict[str, list[dict[str, Any]]] = {}

    def add(color: str, entry: dict[str, Any]) -> None:
        if color in technology.COLORS:
            sources.setdefault(color, []).append(entry)

    for tech_id in player.technologies:
        tech = registry.technologies.get(tech_id)
        color = technology.tech_color(tech) if tech is not None else None
        if tech is not None and color is not None:
            add(color, {"kind": "technology", "id": tech_id, "name": tech.name})
    usable_planets = set(technology.specialty_skip_options(state, registry, player_id))
    for position in sorted(state.systems):
        owners = state.systems[position].planet_owners
        for planet_id in sorted(owners):
            if owners[planet_id] != player_id:
                continue
            stats = planet_stats(state, registry, planet_id)
            if stats is None:
                continue
            planet = registry.planets.get(planet_id)
            usable = planet_id in usable_planets
            for specialty in stats.tech_specialties:
                add(
                    specialty.upper(),
                    {
                        "kind": "planet",
                        "id": planet_id,
                        "name": planet.name if planet is not None else planet_id,
                        "usable": usable,
                    },
                )
    for hook in rules_hooks.hooks_at(
        rules_hooks.POINT_TECHNOLOGY_VIRTUAL_PREREQUISITES, state, player_id
    ):
        if hook.kind is not rules_hooks.HookKind.MODIFY:
            continue
        for color in technology.COLORS:
            amount = int(hook.fn(state, player_id, {"color": color}) or 0)
            for _ in range(max(0, amount)):
                add(
                    color,
                    {
                        "kind": "effect",
                        "id": hook.covers
                        or f"{hook.source.kind}:{hook.source.component_id}",
                        "name": component_name(registry, hook.source.kind, hook.source.component_id)
                        or hook.source.component_id,
                    },
                )
    return sources


def research_view(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    cost: int,
    *,
    trade_goods_only: bool = False,
) -> dict[str, Any]:
    """Opis okna badania (``TechnologyOverlay``) - wspólny dla karty Technology i komponentów
    badających jednym ruchem (karta akcji, frontier: ``core/research_offer.py``).

    ``trade_goods_only`` (Focused Research): płaci się wyłącznie TG - bez planet i specjalności.
    """
    player = state.players[player_id]
    discount = technology.research_discount(state, player_id)
    relic_skips = technology.ignore_prerequisite_relics(state, player_id)
    return {
        "tree": technology.tree_view(state, registry, player_id),
        "owned_colors": dict(technology.owned_colors(state, registry, player_id)),
        "symbol_sources": _symbol_sources(state, registry, player_id),
        # Przełom frakcji: synergia dwóch kolorów, aktywna tylko gdy przełom odblokowany.
        "breakthrough": technology.breakthrough_view(state, registry, player_id),
        "specialties": technology.specialty_planets(state, registry, player_id),
        # Per-specialty colours: ONE entry per technology specialty of the planet, so the window
        # can cover as many symbols as the planet has (two specialties -> both, R_planets 4.1 /
        # R_technology 12.1). ``specialties`` above stays the unique-colour hint.
        "specialty_options": {
            planet: [list(choices) for choices in sets]
            for planet, sets in technology.specialty_skip_options(
                state, registry, player_id
            ).items()
        },
        "aida": technology.aida_ready(state, player_id),
        # Gotowe relikty ignorujące 1 prerekwizyt (Prophet's Tears) - skip ``relic:<id>``.
        "relic_skips": relic_skips,
        # Relics whose ignore is PASSIVE and never exhausts (PAX Prophet's Tears, PERMIT
        # ``technology.ignore_prerequisite_passive``): the second research of one window may
        # use them again, unlike an official relic exhausted by the first skip.
        "passive_relic_skips": [
            relic_id
            for relic_id in relic_skips
            if rules_hooks.permits(
                rules_hooks.POINT_TECHNOLOGY_IGNORE_PREREQUISITE_PASSIVE,
                state, player_id, {"relic": relic_id},
            )
        ],
        # Psychoarchaeology (PERMIT ``technology.specialty_without_exhaust``): specialties do
        # not exhaust planets, so a specialty planet spent on the first research of one window
        # stays usable for the second.
        "specialty_without_exhaust": rules_hooks.permits(
            rules_hooks.POINT_TECHNOLOGY_SPECIALTY_FREE, state, player_id
        ),
        # Brother Omar: skąd zwrócić 1 piechotę (skip ``infantry:<pozycja>|<strefa>``, RULES 62.10).
        "infantry_skips": [
            {"value": value, "label": label}
            for value, label in technology.skip_choices(state, registry, player_id)
            if value.startswith(technology.INFANTRY_SKIP_PREFIX)
        ],
        # Inheritance Systems: wyczerpanie karty + OSOBNA zapłata ignoruje wszystkie prerekwizyty
        # (skip ``paid:<karta>|<planety>|<tg>``, RULES.md 62.12).
        "paid_skips": [
            {
                "card": card,
                "name": registry.technologies[card].name if card in registry.technologies
                else card,
                "cost": cost,
            }
            for card, cost in technology.paid_ignore_cards(state, player_id).items()
        ],
        "planets": (
            {} if trade_goods_only
            else ready_planet_values(state, registry, player_id, "resources")
        ),
        "trade_goods": player.trade_goods,
        # Research is the purpose of this payment: a card that lets the player spend commodities
        # as resources WHEN RESEARCHING (PAX Yin Spinner) answers the lender hook here (T-0114).
        "commodities": _research_commodities(state, player_id),
        "trade_good_value": payment.trade_good_value(state, player_id),
        "trade_goods_only": trade_goods_only,
        # Zniżka z Doctor Sucaban (już odjęta od ``cost``) i planety płacące specjalnością.
        "discount": min(cost, discount) if cost else 0,
        "compound_planets": (
            technology.specialty_payment_planets(state, registry, player_id)
            if cost and not trade_goods_only else {}
        ),
        "cost": max(0, cost - discount),
        "needs_input": True,
        # Granted "ignore 1 prerequisite" (Doctor Carrina) - skip ``grant:<component>``.
        "grant_skips": [
            {"value": f"{technology.GRANT_SKIP_PREFIX}{key}", "label": _source_name(registry, key)}
            for key in technology.granted_ignores(state, player_id)
        ],
        # "-1 resource" holders (Aello) - payload ``discounts``; not for TG-only payments.
        "cost_discounts": [
            _holder(state, registry, holder)
            for holder in (
                technology.cost_discounts(state, player_id) if cost - discount > 0 else []
            )
        ],
        # Propagation (RULES.md 62.24): the pick is what the player "would research" - they gain
        # 3 command tokens instead (banner in the TechnologyOverlay).
        "propagation": technology.research_replaced(state, player_id),
    }


def _options(
    state: GameState,
    ctx: CardContext,
    player_id: str,
    step: str | None,
    draft: Draft,
) -> dict[str, Any]:
    brilliant = step is None and as_primary(state, player_id)
    default = 0 if brilliant else SECONDARY_COST
    cost = {STEP_FREE: 0, STEP_PAID: SECOND_RESEARCH_COST}.get(step or "", default)
    result = research_options(state, ctx, player_id, cost)
    result["researched"] = list(draft.get("researched", []))
    if brilliant or step == STEP_FREE:
        # The second technology for 6 resources is chosen in the same window (primary, and
        # Brilliant: secondary as primary); the free step accepts it as ``second``.
        result["as_primary"] = brilliant
        result["second_cost"] = SECOND_RESEARCH_COST
        result["second"] = research_options(state, ctx, player_id, SECOND_RESEARCH_COST)
    elif step is None:
        # Secondary: "follow" the player cannot pay for is a dead end (RULES.md 49.2).
        result["follow_blocked"] = _follow_blocked(state, player_id, result)
    return result


def _follow_blocked(state: GameState, player_id: str, view: dict[str, Any]) -> str | None:
    """Why the secondary cannot be paid (None = it can): the cost after discounts (Doctor
    Sucaban, Minister of Sciences) against ready planets' resources, spendable trade goods and
    "-1 resource" holders (Aello). A planet paying with its specialty (Specialist Compounds)
    covers any cost. A UI hint - the payment itself still validates."""
    cost = int(view["cost"])
    if cost <= 0 or view["compound_planets"]:
        return None
    with spend_scope.research():
        affordable = economy.affordable_trade_goods(state, player_id)
    available = (
        sum(view["planets"].values())
        + affordable * int(view["trade_good_value"])
        + len(view["cost_discounts"])
    )
    if available >= cost:
        return None
    return f"You need {cost} resources to follow Technology (you have {available})."


SPEC = CardSpec(
    primary_steps=(STEP_FREE, STEP_PAID),
    next_step=_next_step,
    on_step=_on_step,
    secondary=_secondary,
    secondary_costs_token=True,
    options=_options,
)
