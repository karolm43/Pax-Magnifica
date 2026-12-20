"""Router okna produkcji (RULES.md 33.3): widok liczbowy kroku PRODUCTION.

Cienka warstwa nad ``core.production``: odczyt stanu → obliczenia → słownik dla okna.
Samo zamawianie idzie przez ``POST /tactical/produce`` (router taktyczny).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from src.api.actor import ActorId
from src.api.commits import commit_state
from src.api.context import AppContext, get_ctx
from src.api.schemas import StateEnvelope
from src.core import actor as actor_rules
from src.core import (
    board_reinforcements,
    economy,
    invasion,
    payment,
    production,
    relic_planets,
    rules_hooks,
    strategic_action,
    tactical,
)
from src.core.component_text import component_name
from src.core.planet_stats import influence_of, resources_of
from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE

router = APIRouter()


def _relic_name(registry: Any, relic_id: str) -> str:
    """Relic card name (a pseudo-planet is shown by name, never by its raw id)."""
    from src.core.hooks.card_labels import relic_name  # lokalnie: hooki ładują się leniwie

    return relic_name(registry, relic_id)


@router.get("/tactical/production/view")
async def get_production_view(ctx: AppContext = Depends(get_ctx)) -> dict[str, Any]:
    """Wszystko, czego okno produkcji potrzebuje: limit, producenci, planety, jednostki."""
    state = ctx.service.current_state()
    # Produkcja z karty strategii (standalone) może toczyć się poza akcją taktyczną i dla
    # gracza, który NIE jest aktywny (Warfare, secondary) - wtedy bierzemy ją z granta.
    player_id = production.production_player(state)
    position = production.production_system(state)
    if player_id is None or position is None or player_id not in state.players:
        return {"active": False}
    registry = ctx.registry
    player = state.players[player_id]

    grant = production.active_grant(state, player_id)
    limit = (
        grant.units
        if grant is not None
        else production.production_limit(state, ctx.current_grid, registry, player_id)
    )
    remaining = production.remaining_production(state, ctx.current_grid, registry, player_id)
    producers = []
    for p in production.producers(state, registry, player_id, position):
        variant = invasion.unit_variant(state, registry, player_id, p.base_type)
        # Producent może być planetą z darem legendarnym (Mecatol Rex po Custodian's Favour).
        planet = registry.planets.get(p.base_type)
        fallback = (
            (planet.legendary_ability_name if planet is not None else None)
            or (planet.name if planet is not None else None)
            or p.base_type
        )
        # Rodzaj producenta decyduje o ikonie w oknie: sprite jednostki, karta planety albo
        # technologia (Magmus Reactor: supernowa produkuje „jak jednostka”).
        kind = "unit" if variant is not None else ("planet" if planet is not None else "other")
        source_id: str | None = None
        if p.source is not None:
            kind = p.source.kind
            source_id = p.source.component_id
            fallback = component_name(registry, kind, source_id) or source_id
        producers.append(
            {
                "zone": p.zone,
                "baseType": p.base_type,
                "asyncId": ASYNC_ID_BY_BASE_TYPE.get(p.base_type, p.base_type),
                "kind": kind,
                "sourceId": source_id,
                "name": variant.name if variant is not None else fallback,
                "count": p.count,
                "value": p.value,
                "perUnit": p.per_unit,
                "forbids": list(p.forbids),
            }
        )

    exhausted = set(player.exhausted_planets)
    exhausted_relics = set(player.exhausted_relics)
    planets = []
    for pos, system in state.systems.items():
        for planet_id, owner in system.planet_owners.items():
            if owner != player_id:
                continue
            info = registry.planets.get(planet_id)
            res = resources_of(state, registry, planet_id)
            planets.append(
                {
                    "planet": planet_id,
                    "name": info.name if info is not None else planet_id,
                    "position": pos,
                    "resources": res,
                    "influence": influence_of(state, registry, planet_id),
                    # Ile planeta wnosi do płatności (Freelancers: wpływ liczy się jak zasoby).
                    "payValue": production.pay_value(state, registry, planet_id, player_id),
                    "planetType": info.planet_type if info is not None else None,
                    "exhausted": planet_id in exhausted,
                    "inActiveSystem": pos == position,
                }
            )

    for planet_id, owner in sorted(state.offboard_planets.items()):  # Custodia Vigilia (62.25)
        if owner != player_id:
            continue
        info = registry.planets.get(planet_id)
        planets.append(
            {
                "planet": planet_id,
                "name": info.name if info is not None else planet_id,
                "position": "",
                "resources": resources_of(state, registry, planet_id),
                "influence": influence_of(state, registry, planet_id),
                "payValue": production.pay_value(state, registry, planet_id, player_id),
                "planetType": info.planet_type if info is not None else None,
                "exhausted": planet_id in exhausted,
                "inActiveSystem": False,
            }
        )

    for card in player.ocean_cards:  # spent like planet cards (RULES.md 62.26); not on the map
        info = registry.planets.get(card)
        planets.append(
            {
                "planet": card,
                "name": info.name if info is not None else card,
                "position": "",
                "resources": resources_of(state, registry, card),
                "influence": influence_of(state, registry, card),
                "payValue": production.pay_value(state, registry, card, player_id),
                "planetType": None,
                "exhausted": card in exhausted,
                "inActiveSystem": False,
            }
        )

    # Relic pseudo-planets (The Triad): a planet card for spending, but no system and no control.
    # All spendable ones are listed (ready and exhausted) - the card shows its state.
    for pseudo, value in sorted(
        relic_planets.values(
            state, registry, player_id, spendable_only=True
        ).items()
    ):
        relic = relic_planets.relic_of(pseudo)
        planets.append(
            {
                "planet": pseudo,
                "name": _relic_name(registry, relic),
                "position": "",
                "resources": value,
                "influence": value,
                "payValue": production.pay_value(state, registry, pseudo, player_id),
                "planetType": None,
                "exhausted": relic in exhausted_relics,
                "inActiveSystem": False,
            }
        )

    units = []
    for u in tactical.production_help(state, registry, player_id).units:
        if u.base_type in production.STRUCTURES:
            continue
        units.append(
            {
                "baseType": u.base_type,
                "asyncId": u.async_id,
                "name": u.name,
                "cost": u.cost,
                "unitsPerCost": u.units_per_cost,
                "capacity": u.capacity,
                "placement": u.placement,
                "reinforcements": production.reinforcements_left(
                    state, player_id, u.base_type
                ),
                "onBoard": production.deployed_count(state, player_id, u.base_type),
                # Gdy rezerwy zabraknie: jednostki do zdjęcia z systemów bez żetonu gracza.
                "boardSources": [
                    {"value": value, "label": label}
                    for value, label in board_reinforcements.source_options(
                        state, registry, player_id, u.base_type
                    )
                ]
                if production.reinforcements_left(state, player_id, u.base_type) is not None
                else [],
            }
        )

    return {
        "active": True,
        "grant": (
            {
                "source": grant.source,
                "units": grant.units,
                "influenceAsResources": grant.influence_as_resources,
                # Integrated Economy: brak limitu liczby sztuk, jest limit łącznego kosztu.
                "maxCost": grant.max_cost,
                "shipsOnly": grant.ships_only,
                "allowedTypes": list(grant.allowed_types),
                # T-0805: price/limit units like order_cost and validate_production.
                "costMultiplier": grant.cost_multiplier,
                "costOverride": grant.cost_override,
                "typeLimits": dict(grant.type_limits),
                "maxUnitCost": grant.max_unit_cost,
            }
            if grant is not None
            else None
        ),
        "position": position,
        # Zniżki kosztu: hooki (np. Sarween Tools) i the grant's own flat discount (The
        # Forgotten), so the window shows the price ``order_cost`` charges. AI Development
        # Algorithm stays a voluntary toggle (RULES.md 57).
        "costReduction": production.cost_reduction(state, player_id),
        # Skąd zniżka (nazwy z assetów) - UI podpisuje nią obniżony koszt.
        "costReductionSources": [
            {"name": name, "amount": amount}
            for name, amount in production.cost_reduction_sources(state, registry, player_id)
        ],
        # Unit types produced without spending resources (Navarch Feng, RULES.md 62.21).
        "freeTypes": [
            {"baseType": bt, "name": name}
            for bt, name in production.free_type_sources(state, registry, player_id)
        ],
        # Harrugh Gefhara (T-0805): the order costs 0 in this PRODUCTION use (limits stay).
        "freeCost": rules_hooks.permits(
            rules_hooks.POINT_PRODUCTION_FREE, state, player_id
        ),
        "aida": {
            "ready": production.aida_ready(state, player_id) and grant is None,
            "discount": production.aida_discount(state, registry, player_id),
        },
        # PAX Sarween Tools second clause: exhaust for -1 per home-system dock. The toggle only
        # appears when a home-system dock is using PRODUCTION and the card is ready; a standalone
        # strategy-card grant is a regular dock PRODUCTION use (R55 §55.4).
        "sarween": {
            "ready": (grant is None or grant.standalone) and production.sarween_can_exhaust(
                state, registry, player_id
            ),
            "discount": production.sarween_discount(state, registry, player_id),
        },
        "standalone": production.standalone_grant(state) is not None,
        # PAX Integrated Economy (T-0206): how many produced units may go to an adjacent system
        # (floor(structures / 2)) and where - the placement field of the production window.
        # ``placed``: the whole PRODUCTION use, so an earlier order's sends are subtracted there
        # and the next order offers only what is still allowed (T-0231).
        "integratedEconomy": {
            "allowance": production.integrated_economy_allowance(state, registry, player_id),
            "placed": production.adjacent_placed(state),
            "destinations": production.integrated_economy_destinations(
                state, ctx.current_grid, registry, player_id
            ),
        },
        "playerId": player_id,
        "faction": player.faction,
        "limit": limit,
        "used": 0 if grant is not None else state.production_used,
        "usedByType": production.used_by_type(state),
        "remaining": remaining,
        # Bellum Gloriosum: ładunek do capacity produkowanych statków poza limitem (RULES.md 62.4).
        "freeCargo": production.has_free_cargo(state, player_id) and grant is None,
        # That Which Molds Flesh: ile myśliwców/piechoty jeszcze poza limitem (RULES.md 62.17).
        "freeSmallUnits": 0 if grant is not None else production.free_small_left(
            state, player_id
        ),
        # Amalgamation: przechwycone jednostki do zwrotu zamiast zasobów (RULES.md 62.17).
        "captured": production.captured_view(state, player_id),
        # Tungstantus: przełącznik „gain 1 trade good” (RULES.md 62.18) - nazwa źródła albo None.
        "commanderTradeGood": production.commander_trade_good_name(state, registry, player_id),
        "blockaded": production.is_blockaded(state, player_id, position),
        "producers": producers,
        "groundZones": production.allowed_ground_zones(
            state, registry, player_id, position
        ),
        "planets": planets,
        "tradeGoods": player.trade_goods,
        "commodities": economy.lendable_commodities(state, player_id),
        "tradeGoodValue": payment.trade_good_value(state, player_id),
        "units": units,
    }


@router.post("/tactical/production/skip-grant", response_model=StateEnvelope)
async def post_skip_grant(actor: ActorId, ctx: AppContext = Depends(get_ctx)) -> StateEnvelope:
    """Rezygnacja z jednorazowej produkcji z karty (np. Freelancers)."""
    actor_rules.check(
        ctx.service.current_state(), actor, None, actor_rules.production_grantee, "Skip production"
    )
    try:
        new_state = production.skip_grant(ctx.service.current_state())
        # Koniec produkcji z karty strategii (Construction / Warfare) wznawia jej przepływ.
        new_state = strategic_action.after_standalone_production(new_state)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(
        ctx, new_state, "production:skip-grant", broadcast_map=False
    )
