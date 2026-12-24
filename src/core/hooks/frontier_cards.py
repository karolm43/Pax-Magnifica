"""Efekty kart frontier zagrywanych z ręki (zakładka Action cards): Enigmatic Device.

The same card also exists as a relic (``relics:enigmaticdevice`` - AsyncTI4 "fake relic" with an
identical text); it is played from the Relics tab, purges the relic and opens the same research
window (own decision id, so the coverage report attributes it to the relic).

Enigmatic Device (ed1/ed2): ACTION: You may spend 6 resources and purge this card to research 1
technology. Wzorzec płatności + badania jak Reveal Prototype (``reactions_combat``): najpierw
walidacja planu badania (bez mutacji), potem płatność, potem badanie. Błąd na dowolnym etapie
cofa całą akcję (efekt pracuje na klonie). Źródło: ``C_exploration_cards.md`` (Enigmatic Device:
nie da się zagrać bez 6 dostępnych zasobów).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    economy,
    frontier_cards,
    payment,
    relic_actions,
    relics,
    research_offer,
    technology,
)
from src.core import offer_inputs as oi
from src.core.game_state import GameState
from src.core.hooks.action_card_inputs import (
    Input,
    _option,
)
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import declare_data_driven, register_effect, register_effect_inputs

# Karty działające w regule bazowej, bez hooka (RULES.md 54.8): Ion Storm - żeton wormhole
# obracany po ruchu (``core/ion_storm.py``); Demilitarized Zone - czyszczenie planety przy
# dołączeniu (``exploration._apply_attach``) i zakaz stawiania jednostek (karty strategii/akcji).
declare_data_driven("explores:ion", "explores:dmz")

ENIGMATIC_DEVICE_IDS = ("ed1", "ed2")
_COST = 6  # „spend 6 resources"


def can_pay(state: GameState, registry: StaticDataRegistry, player_id: str) -> bool:
    """Czy gracz ma dostępne 6 zasobów (gotowe planety + TG, z możliwą zniżką Doctor Sucaban
    przed zapłatą - ``research_offer.potential_discount``) - wymóg zagrania."""
    ready = payment.ready_planet_values(state, registry, player_id, "resources")
    need = max(0, _COST - research_offer.potential_discount(state, registry, player_id))
    # Not ``payment.can_pay``: that counts ``spendable_trade_goods`` in the CURRENT scope,
    # but the research window asks for the payment (and its commodities opt-in) later, so
    # this gate must count affordable trade goods (owned + lendable) at their value.
    return sum(ready.values()) + economy.affordable_trade_goods(
        state, player_id
    ) * payment.trade_good_value(state, player_id) >= need


def _inputs(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[Input]:
    affordable = can_pay(state, registry, player_id)
    techs = technology.researchable_techs(state, registry, player_id) if affordable else []
    return [
        oi.info(
            "research_after",
            "After playing, choose the technology in the research window.",
            [_option(t.id, t.name or t.id) for t in techs],
            hint=f"Costs {_COST} resources (Doctor Sucaban can lower it before you pay).",
        )
    ]


def _action(
    state: GameState, registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any],
    card_id: str,
) -> None:
    """Zużywa kartę i otwiera okno badania (technologia i zapłata - ``core/research_offer``)."""
    if not can_pay(state, registry, player_id) or not technology.researchable_techs(
        state, registry, player_id
    ):
        raise ValueError(f"You need {_COST} resources and a technology you can research.")
    frontier_cards.purge_card(state, player_id, card_id)
    research_offer.begin(state, player_id, _DECISION, _COST)


_DECISION = "enigmatic_device"
research_offer.register_decision(
    _DECISION, "Enigmatic Device: research 1 technology", frontier_cards.effect_key("ed1")
)


def _register(card_id: str) -> None:
    key = frontier_cards.effect_key(card_id)

    def effect(
        state: GameState, registry: StaticDataRegistry, player_id: str,
        params: Mapping[str, Any],
    ) -> None:
        """Enigmatic Device: ACTION: spend 6 resources and purge this card to research 1
        technology.
        """
        _action(state, registry, player_id, params, card_id)

    register_effect(key)(effect)
    register_effect_inputs(key)(_inputs)


for _card_id in ENIGMATIC_DEVICE_IDS:
    _register(_card_id)


# --- Enigmatic Device as a relic (relics:enigmaticdevice) -----------------------------------

ENIGMATIC_DEVICE_RELIC = "enigmaticdevice"
_RELIC_DECISION = "enigmatic_device_relic"
research_offer.register_decision(
    _RELIC_DECISION, "Enigmatic Device: research 1 technology",
    relic_actions.effect_key(ENIGMATIC_DEVICE_RELIC),
)


def _block(state: GameState, registry: StaticDataRegistry, player_id: str) -> str | None:
    """Shared play condition (C_exploration_cards enigmatic-device 1: at least 6 resources
    available) plus a technology to research."""
    if not can_pay(state, registry, player_id):
        return f"Enigmatic Device needs {_COST} resources available."
    if not technology.researchable_techs(state, registry, player_id):
        return "There is no technology you can research."
    return None


@relic_actions.blocker(ENIGMATIC_DEVICE_RELIC)
def _relic_blocker(state: GameState, registry: StaticDataRegistry, player_id: str) -> str | None:
    return _block(state, registry, player_id)


@register_effect_inputs(relic_actions.effect_key(ENIGMATIC_DEVICE_RELIC))
def _relic_inputs(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[Input]:
    return _inputs(state, registry, player_id)


@register_effect(relic_actions.effect_key(ENIGMATIC_DEVICE_RELIC))
def enigmatic_device_relic(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Enigmatic Device: ACTION: You may spend 6 resources and purge this card to research 1
    technology.

    Purge first, then the research window (technology in ``TechnologyOverlay`` + payment of 6
    resources, Doctor Sucaban discount before paying - ``core/research_offer``).
    """
    del params
    reason = _block(state, registry, player_id)
    if reason is not None:
        raise ValueError(reason)
    relics.purge_relic(state, player_id, ENIGMATIC_DEVICE_RELIC)
    research_offer.begin(state, player_id, _RELIC_DECISION, _COST)
