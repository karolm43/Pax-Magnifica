"""Badanie z komponentu jako decyzja w oknie badania (RULES.md 62.3, 53 - Focused Research).

Komponent „spend X … to research 1 technology” (karta akcji, frontier) NIE pyta o technologię
przy zagraniu: po zagraniu powstaje obowiązkowa decyzja gracza z wejściem ``research``, którą UI
pokazuje tym samym pełnym oknem badania co karta Technology (drzewo + płatność). Dopóki ta decyzja
czeka, gracz „wydaje zasoby na badanie” - zdolności z tym oknem (Doctor Sucaban) działają PRZED
zapłatą i obniżają koszt (zniżka ``technology.RESEARCH_DISCOUNT``), a nie jako zwrot po fakcie.

Marker w ``PendingOffer.ctx``: ``research_cost`` (koszt przed zniżką), ``trade_goods_only`` i
``research_allowed`` (tylko te technologie; Reveal Prototype - ulepszenia typów z walki).

Komponent rejestruje decyzję raz (``register_decision``), a w efekcie woła ``begin``: efekt trwały
``research:<id>`` jest źródłem hooka do czasu odpowiedzi.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from src.core import (
    active_effects,
    economy,
    offer_inputs,
    rules_hooks,
    spend_scope,
    technology,
    triggers,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry

RESEARCH_KEY = "research"
RESEARCHES_KEY = "researches"
COST_KEY = "research_cost"
TG_ONLY_KEY = "trade_goods_only"
ALLOWED_KEY = "research_allowed"

# Dostawcy MOŻLIWEJ zniżki przed zapłatą (np. Doctor Sucaban: tyle, ile piechoty ma płacący).
# HOOK-CANDIDATE: zniżka należy do komponentu INNEGO gracza niż płacący, więc punkt MODIFY
# (źródła płacącego) jej nie widzi; rejestracja w module frakcji (``hooks/factions/jolnar.py``).
DiscountFn = Callable[[GameState, StaticDataRegistry, str], int]
_discounts: list[DiscountFn] = []


def register_potential_discount(fn: DiscountFn) -> DiscountFn:
    """Rejestruje dostawcę możliwej zniżki badania (do bramki zagrywalności)."""
    _discounts.append(fn)
    return fn


def potential_discount(state: GameState, registry: StaticDataRegistry, payer: str) -> int:
    """Najwyższa możliwa zniżka badania płacącego: już przyznana + dostępne zdolności."""
    granted = technology.research_discount(state, payer)
    offered = max((fn(state, registry, payer) for fn in _discounts), default=0)
    return granted + offered + len(technology.cost_discounts(state, payer))


def can_afford_trade_goods(
    state: GameState, registry: StaticDataRegistry, player_id: str, cost: int
) -> bool:
    """Czy gracz pokryje koszt w TG (Focused Research), licząc możliwą zniżkę przed zapłatą."""
    need = max(0, cost - potential_discount(state, registry, player_id))
    return economy.affordable_trade_goods(state, player_id) >= need


def research_input(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    cost: int,
    *,
    trade_goods_only: bool = False,
    allowed: list[str] | None = None,
    label: str = "Research 1 technology",
) -> offer_inputs.Input:
    """Wejście ``research`` z pełnym widokiem okna badania (koszt już po zniżce).

    ``allowed`` - tylko te technologie (pozostałe kafle drzewa są zablokowane)."""
    from src.core.strategy_cards.technology import research_view  # lokalnie: bez cyklu importów

    view = research_view(state, registry, player_id, cost, trade_goods_only=trade_goods_only)
    if allowed is not None:
        keep = set(allowed)
        for row in view["tree"]:
            if row["id"] not in keep and row["status"] in {"available", "skippable"}:
                row["status"] = "locked"
    unit = "trade goods" if trade_goods_only else "resources"
    return offer_inputs.research(
        RESEARCH_KEY, label, view, hint=f"Costs {view['cost']} {unit}."
    )


def gain_input(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    *,
    label: str,
    token_pool: str | None = None,
    hint: str = "",
) -> offer_inputs.Input:
    """Wejście ``research`` w trybie „GAIN”: to samo okno drzewa, ale technologia przychodzi
    bez płatności i BEZ prerekwizytów (Research Grant Reallocation - „gains any 1 technology”).

    ``token_pool`` - pula żetonów, z której zdejmuje się 1 żeton za każdy prerekwizyt
    (koszt na kaflu: ``tokenCost``); widok dostaje ``gain`` z opisem dla UI (bez rezygnacji).
    """
    from src.core import command_tokens  # lokalnie: lekki moduł, bez cyklu importów
    from src.core.strategy_cards.technology import research_view

    view = research_view(state, registry, player_id, 0, gain=True)
    for row in view["tree"]:
        if row["status"] in {"available", "skippable", "locked"}:
            row["status"] = "available"
            row["missing"] = {}
        if token_pool is not None:
            row["tokenCost"] = len(row["prerequisites"])
    # Bez skipów i płatności: nic nie trzeba wyczerpywać.
    view.update(
        specialties={}, specialty_options={}, aida=False, relic_skips=[], infantry_skips=[],
        paid_skips=[], planets={}, compound_planets={}, grant_skips=[], cost_discounts=[],
    )
    view["gain"] = {
        "mandatory": True,
        "tokenPool": token_pool,
        "tokens": command_tokens.pool_count(state, player_id, token_pool) if token_pool else 0,
        "note": hint,
    }
    return offer_inputs.research(RESEARCH_KEY, label, view, hint=hint)


def chosen_tech(params: Mapping[str, Any]) -> str | None:
    """Id technologii z odpowiedzi okna badania (``{research: {tech: ...}}``) albo ``None``."""
    payload = params.get(RESEARCH_KEY)
    if not isinstance(payload, Mapping):
        return None
    tech = payload.get("tech")
    return tech if isinstance(tech, str) and tech else None


def declined_payload(
    state: GameState, player_id: str, payload: Mapping[str, Any]
) -> bool:
    """Did a flat research payload decline the research? A replaced research (Propagation)
    needs no technology, so an answer without the ``tech`` key is NOT a decline there; an
    explicit ``tech: None`` still is."""
    if payload.get("tech") is not None:
        return False
    return not technology.research_replaced(state, player_id) or "tech" in payload


def declined(state: GameState, player_id: str, params: Mapping[str, Any]) -> bool:
    """The answer declined the research window ("Don't research"): unwraps the ``research``
    payload and applies :func:`declined_payload`."""
    payload = params.get(RESEARCH_KEY)
    if not isinstance(payload, Mapping):
        return False
    return declined_payload(state, player_id, payload)


def replaced_researches_input(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    *,
    minimum: int,
    maximum: int,
    hint: str = "",
    when: offer_inputs.Condition | None = None,
) -> offer_inputs.Input:
    """The question for a research replaced by command tokens (Propagation): no technology
    pick, only how many researches to replace and how many tokens that really gains."""
    found = technology.enabled_replacement_grant(state, registry, player_id)
    if found is None:
        raise ValueError("This player's research is not replaced.")
    name, _per = found
    options: list[dict[str, Any]] = []
    for count in range(minimum, maximum + 1):
        if count == 0:
            label = "No research"
        else:
            tokens = sum(
                technology.replaced_research_tokens(state, registry, player_id, prior=i)
                for i in range(count)
            )
            unit = "command token" if tokens == 1 else "command tokens"
            label = f"{count} research{'es' if count != 1 else ''}: gain {tokens} {unit}"
        options.append(offer_inputs.option(count, label))
    return offer_inputs.choice(
        RESEARCHES_KEY,
        f"{name}: researches to replace",
        options,
        hint=hint or "Each research gains its command tokens from your reinforcements.",
        always=True,
        when=when,
    )


def researches_from_params(
    params: Mapping[str, Any],
    *,
    legacy_key: str | None = None,
    legacy_single: bool = False,
    default: int = 0,
) -> int:
    """How many researches a replaced-research answer chooses. Accepts the new
    ``researches`` count and an old payload's technology list/name."""
    raw = params.get(RESEARCHES_KEY)
    if raw is None:
        legacy = params.get(legacy_key) if legacy_key is not None else None
        if legacy is None:
            return default
        if legacy_single:
            raw = 1 if isinstance(legacy, str) and legacy else 0
        elif isinstance(legacy, list):
            raw = len(legacy)
        else:
            raise ValueError("Expected a number of researches.")
    if isinstance(raw, bool):
        raise ValueError("Expected a number of researches.")
    if isinstance(raw, str) and raw.isdigit():
        raw = int(raw)
    if not isinstance(raw, int) or raw < 0:
        raise ValueError("Expected a number of researches.")
    return raw


def offer_ctx(
    cost: int, *, trade_goods_only: bool = False, allowed: list[str] | None = None
) -> dict[str, Any]:
    """Kontekst zdarzenia tworzącego decyzję badania (marker dla ``pending_payer``)."""
    ctx: dict[str, Any] = {COST_KEY: cost, TG_ONLY_KEY: trade_goods_only}
    if allowed is not None:
        ctx[ALLOWED_KEY] = list(allowed)
    return ctx


def effect_key(decision_id: str) -> str:
    """Klucz efektu trwałego (= źródła hooka) decyzji badania komponentu."""
    return f"research:{decision_id}"


def register_decision(decision_id: str, label: str, covers: str) -> None:
    """Rejestruje decyzję badania komponentu (hook ``decide``: pełne okno badania w UI).

    ``covers`` - komponent, którego efekt realizuje decyzja (raport pokrycia, opis w UI).
    """
    key = effect_key(decision_id)

    def inputs(
        state: GameState, registry: Any, decider: str, ctx: Mapping[str, Any]
    ) -> list[offer_inputs.Input]:
        allowed = ctx.get(ALLOWED_KEY)
        return [
            research_input(
                state, registry, decider, int(ctx.get(COST_KEY, 0)),
                trade_goods_only=bool(ctx.get(TG_ONLY_KEY)),
                allowed=list(allowed) if isinstance(allowed, list) else None,
                label=label,
            )
        ]

    def answer(state: GameState, owner_id: str, ctx: Mapping[str, Any]) -> None:
        resolve(state, rules_hooks.bound_registry(), owner_id, ctx)
        active_effects.remove_by_key(state, key, owner=owner_id)

    rules_hooks.on_event(
        GameEvent.COMPONENT_DECISION, Moment.AFTER,
        rules_hooks.HookSource(rules_hooks.SOURCE_EFFECT, key),
        where={"decision": decision_id}, inputs=inputs, decide=True, label=label, covers=covers,
    )(answer)


def begin(
    state: GameState,
    player_id: str,
    decision_id: str,
    cost: int,
    *,
    trade_goods_only: bool = False,
    allowed: list[str] | None = None,
) -> None:
    """Otwiera decyzję badania gracza (MUTUJE klon) - wołane z efektu komponentu."""
    active_effects.add_effect(state, effect_key(decision_id), Duration.TURN, owner=player_id)
    triggers.fire(
        state, GameEvent.COMPONENT_DECISION, Moment.AFTER, subject=player_id,
        ctx={
            "player": player_id, "decision": decision_id,
            **offer_ctx(cost, trade_goods_only=trade_goods_only, allowed=allowed),
        },
    )


def pending_payer(state: GameState) -> str | None:
    """Gracz, którego decyzja badania z komponentu czeka (płaci TERAZ), albo ``None``."""
    for offer in state.pending_offers:
        if COST_KEY in offer.ctx:
            return offer.player_id
    return None


def resolve(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    ctx: Mapping[str, Any],
    *,
    allowed: list[str] | None = None,
) -> str | None:
    """Rozstrzyga odpowiedź z okna badania (MUTUJE klon). Zwraca id technologii albo ``None``,
    gdy gracz zrezygnował (``tech: None``) - komponent i tak został zużyty.

    ``allowed`` = the technologies the component permits. It is THE one gate: a card that caps
    what may be researched passes its list here (and to ``begin``/``research_input`` so the window
    locks the rest), never re-implements the check. ``None`` keeps the ctx value, so
    ``begin(..., allowed=...)`` and ``register_decision`` carry it as before.

    Raises:
        ValueError: Zły format, technologia spoza ``allowed``, brak prerekwizytów albo za mało
            zasobów / TG.
    """
    params = ctx.get("params") or {}
    payload = params.get(RESEARCH_KEY)
    if not isinstance(payload, Mapping):
        raise ValueError("Choose a technology to research.")
    replaced = technology.research_replaced(state, player_id)
    tech_id = payload.get("tech")
    if declined(state, player_id, params):
        technology.consume_research_discount(state, player_id)  # niewykorzystana zniżka przepada
        technology.consume_research_grants(state, player_id)
        return None
    if tech_id is not None and not isinstance(tech_id, str):
        raise ValueError("Choose a technology to research.")
    if not replaced:
        permitted = ctx.get(ALLOWED_KEY) if allowed is None else list(allowed)
        if isinstance(permitted, list) and tech_id not in permitted:
            raise ValueError("That technology cannot be researched with this component.")
    skips = _str_list(payload.get("skips"))
    trade_goods_only = bool(ctx.get(TG_ONLY_KEY))
    planets = [] if trade_goods_only else _str_list(payload.get("planets"))
    trade_goods = payload.get("trade_goods", 0)
    if not isinstance(trade_goods, int) or isinstance(trade_goods, bool):
        raise ValueError("'trade_goods' must be a number.")
    with spend_scope.commodities_as_trade_goods(player_id, spend_scope.chosen(payload)):
        technology.research_with_cost(
            state, registry, player_id, tech_id, skips, cost=int(ctx.get(COST_KEY, 0)),
            planets=planets, trade_goods=trade_goods, trade_goods_only=trade_goods_only,
            discounts=_str_list(payload.get("discounts")), consume_discount_when_free=True,
        )
    return None if replaced else tech_id


def _str_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
        raise ValueError("Expected a list of ids.")
    return list(raw)
