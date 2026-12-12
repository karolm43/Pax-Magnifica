"""Ekspedycje Thunder's Edge — plastry żetonu, przełom, wejście The Fracture i Thunder's Edge.

Reguły: ``docs/rules_tirules/R_expedition.md``, ``R_breakthroughs.md``, ``R_fracture.md``
(RULES.md 50). Zakres: KOSZTY i skutki układowe (zajęcie plastra, zdobycie przełomu, rzut na
Fracture, położenie Thunder's Edge). Zdolności przełomów NIE są kodowane — to osobny etap;
legendarna zdolność Thunder's Edge (Jupiter Brain) jest w ``core/hooks/planets_legendary.py``.

Funkcje zwracają NOWY ``GameState`` (klon) albo rzucają ``ValueError`` (HTTP 422).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.core import (
    action_budget,
    card_draw,
    control,
    economy,
    exhaust,
    fracture,
    messages,
    payment,
    rules_hooks,
    secret_objectives,
    unit_ops,
)
from src.core import technology as tech
from src.core.breakthrough import unlock_breakthrough
from src.core.expedition_state import EXPEDITION_SLICES, ThundersEdgePlacement
from src.core.game_state import GameState, Phase, SystemState
from src.core.hex_grid import HexGrid
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry
from src.core.system_planets import planets_of_system

THUNDERS_EDGE_PLANET = "thundersedge"

# Koszty plastrów wyrażone liczbą (R_expedition): zasoby/wpływ/TG/karty akcji.
RESOURCES_COST = 5
INFLUENCE_COST = 5
TRADE_GOODS_COST = 3
ACTION_CARDS_COST = 2


@dataclass
class ExpeditionPayment:
    """Czym gracz płaci za plaster (używane pola zależą od plastra)."""

    planets: list[str] = field(default_factory=list)  # fiveRes / fiveInf
    trade_goods: int = 0  # fiveRes / fiveInf (TG zastępują zasób/wpływ)
    action_cards: list[str] = field(default_factory=list)  # actionCards (dokładnie 2)
    secret: str | None = None  # secret
    tech_planet: str | None = None  # techSkip


def free_slices(state: GameState) -> list[str]:
    """Wolne plastry w kolejności zegarowej od góry."""
    return [s for s in EXPEDITION_SLICES if s not in state.expeditions.claims]


def expedition_block_reason(state: GameState, actor_id: str | None) -> str:
    """Why the player may NOT perform an expedition now (empty = they may).

    An expedition is performed at the END of the player's own turn (R_expedition notes/2, 5.1):
    after the turn's last action (both, with Fleet Logistics) or after passing, and with no
    tactical action in progress.
    """
    if not free_slices(state):
        return "All expedition slices have been claimed."
    if state.phase is not Phase.ACTION:
        return "An expedition can only be performed in the action phase."
    if actor_id is None or state.active_player_id != actor_id:
        return f"It is not {actor_id}'s turn (active: {state.active_player_id})."
    player = state.players.get(actor_id)
    if player is None:
        return UNKNOWN_PLAYER_MESSAGE
    # The end of a tactical action is not the end of the turn (RULES.md 31.9): the activation
    # counts as an action, so the ``actions_left`` gate alone would let this moment through.
    if state.active_system is not None:
        return (
            "An expedition is performed at the END of your turn - finish your tactical action "
            "first."
        )
    # ``actions_left`` is 0 after a pass too (``blocked_by_pass``) - one source of truth for the
    # turn's actions (RULES.md 31.7, 43.1a); Fleet Logistics leaves the second action and blocks
    # the expedition.
    if action_budget.actions_left(state, actor_id) > 0:
        return (
            "An expedition is performed at the END of your turn - take your remaining actions "
            "or pass first."
        )
    blockers = {
        "a timing window is open": state.pending_window is not None,
        "a strategy card is still being resolved": state.pending_strategy is not None,
        "a combat is in progress": state.active_combat is not None,
        "an invasion is in progress": state.invasion is not None,
        "an exploration is in progress": state.exploration is not None,
        "ingress tokens are waiting to be placed": bool(state.fracture.pending),
        "Thunder's Edge is waiting to be placed": state.expeditions.pending_placement is not None,
    }
    for reason, blocked in blockers.items():
        if blocked:
            return f"Cannot perform an expedition: {reason}."
    if state.expeditions.performed_by == actor_id:
        return "You already performed an expedition this turn."
    return ""


def _require_expedition_moment(state: GameState, actor_id: str) -> None:
    reason = expedition_block_reason(state, actor_id)
    if reason:
        raise ValueError(reason)


def _pay(
    state: GameState,
    registry: StaticDataRegistry,
    actor_id: str,
    slice_id: str,
    pay: ExpeditionPayment,
) -> None:
    """Pobiera koszt plastra z gracza — MUTUJE ``state`` (klon). Waliduje przed zmianą."""
    if slice_id == "fiveRes":
        _pay_value(state, registry, actor_id, "resources", RESOURCES_COST, pay)
    elif slice_id == "fiveInf":
        _pay_value(state, registry, actor_id, "influence", INFLUENCE_COST, pay)
    elif slice_id == "tradeGoods":
        if economy.spendable_trade_goods(state, actor_id) < TRADE_GOODS_COST:
            raise ValueError(f"You need {TRADE_GOODS_COST} trade goods.")
        economy.spend_as_trade_goods(state, actor_id, TRADE_GOODS_COST)
    elif slice_id == "actionCards":
        if len(pay.action_cards) != ACTION_CARDS_COST:
            raise ValueError(f"Choose exactly {ACTION_CARDS_COST} action cards to discard.")
        card_draw.discard_specific_action_cards(state, actor_id, pay.action_cards)
    elif slice_id == "secret":
        if pay.secret is None:
            raise ValueError("Choose an unscored secret objective to discard.")
        secret_objectives.discard_unscored(state, actor_id, pay.secret)
    elif slice_id == "techSkip":
        ready = tech.specialty_planets(state, registry, actor_id)
        if pay.tech_planet is None or pay.tech_planet not in ready:
            raise ValueError(
                "Choose a ready planet of yours that has a technology specialty to exhaust."
            )
        exhaust.exhaust_planets(state, actor_id, [pay.tech_planet])
    else:  # pragma: no cover - slice_id jest walidowany wcześniej
        raise ValueError("That expedition slice is not known.")


def _pay_value(
    state: GameState,
    registry: StaticDataRegistry,
    actor_id: str,
    kind: payment.Kind,
    needed: int,
    pay: ExpeditionPayment,
) -> None:
    spent = payment.validate_payment(state, registry, actor_id, kind, pay.planets, pay.trade_goods)
    if spent < needed:
        raise ValueError(f"You must spend at least {needed} {kind} (selected {spent}).")
    payment.apply_payment(state, actor_id, pay.planets, pay.trade_goods)


def gain_breakthrough(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    player_id: str,
) -> None:
    """Gracz zdobywa przełom swojej frakcji i robi rzut na The Fracture — MUTUJE ``state``.

    Nic nie robi, gdy frakcja nie ma przełomu w danych albo gracz już go ma. Zdolności
    przełomu NIE są wykonywane (tylko odblokowanie i rzut — R_breakthroughs).
    """
    breakthrough = unlock_breakthrough(state, registry, player_id)
    if breakthrough is None:
        return
    if rules_hooks.permits(rules_hooks.POINT_BREAKTHROUGH_FRACTURE_NO_ROLL, state, player_id):
        # Al'raith Ix Ianovar (RULES.md 62.17): Fracture wchodzi bez rzutu, z synergią przełomu.
        if state.fracture.in_play:
            # „if it is not already in play” - Fracture już jest: przesunięcie ingressów od razu
            # (albo po rozłożeniu ingressów, gdy ktoś jeszcze je kładzie).
            fracture.announce_ingress_placed(state)
        else:
            fracture.put_into_play(state, registry, grid, player_id, breakthrough.id)
        return
    fracture.roll_for_fracture(state, registry, grid, player_id, breakthrough.id)


def perform_expedition(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    actor_id: str,
    slice_id: str,
    pay: ExpeditionPayment,
) -> GameState:
    """Gracz wykonuje ekspedycję: płaci, zajmuje plaster, zdobywa przełom (+ rzut na Fracture).

    Sześć plastrów: pięć zasobów, 2 karty akcji, pięć wpływu, 1 niepunktowany tajny cel,
    wyczerpanie planety ze specjalnością, trzy trade goods. Maks. jeden plaster na turę;
    plaster raz zajęty nie wraca. Szósty plaster wprowadza Thunder's Edge (oczekujące
    położenie — :func:`place_thunders_edge`).

    Raises:
        ValueError: Zły moment, plaster zajęty / nieznany, niewystarczający koszt.
    """
    if slice_id not in EXPEDITION_SLICES:
        raise ValueError("That expedition slice is not known.")
    _require_expedition_moment(state, actor_id)
    if slice_id in state.expeditions.claims:
        raise ValueError("That expedition slice has already been claimed.")

    new_state = state.clone()
    _pay(new_state, registry, actor_id, slice_id, pay)
    new_state.expeditions.claims[slice_id] = actor_id
    new_state.expeditions.performed_by = actor_id

    # Thunder's Edge placement is pending BEFORE the breakthrough roll: if The Fracture enters
    # play now, its final ingress waits for Thunder's Edge (R_fracture notes/5).
    if not free_slices(new_state):
        counts: dict[str, int] = {}
        for owner in new_state.expeditions.claims.values():
            counts[owner] = counts.get(owner, 0) + 1
        most = max(counts.values())
        new_state.expeditions.pending_placement = ThundersEdgePlacement(
            player_id=actor_id,
            counts=counts,
            leaders=sorted(p for p, n in counts.items() if n == most),
        )
    gain_breakthrough(new_state, registry, grid, actor_id)
    return new_state


# ------------------------------------------------------------------------------ Thunder's Edge


def _thunders_edge_tiers(
    state: GameState, registry: StaticDataRegistry, grid: HexGrid
) -> tuple[list[str], list[str], list[str]]:
    """``(preferred, wormhole, supernova)`` placement systems (R_expedition notes/6.2-6.3).

    All tiers are outside The Fracture and hold no planet; the preferred tier has no printed
    wormhole either, the second tier is a printed-wormhole system, the last one a supernova.
    """
    preferred: list[str] = []
    wormhole: list[str] = []
    supernova: list[str] = []
    for position in sorted(grid.positions):
        if fracture.is_fracture_position(position):
            continue
        definition = registry.systems.get(grid.system_id_at(position))
        if definition is None or "hyperlane" in (definition.name or "").lower():
            continue
        if planets_of_system(state, registry, position, grid):
            continue
        if "SUPERNOVA" in definition.anomalies:
            supernova.append(position)
        elif definition.wormholes:
            wormhole.append(position)
        else:
            preferred.append(position)
    return preferred, wormhole, supernova


def thunders_edge_targets(
    state: GameState, registry: StaticDataRegistry, grid: HexGrid
) -> list[str]:
    """Systemy, w których wolno położyć Thunder's Edge (w kolejności pierwszeństwa).

    R_expedition notes/6.2: system bez planety, bez supernowy i bez wydrukowanego wormhole, poza
    The Fracture. Notes/6.3: gdy takich nie ma - system z wydrukowanym wormhole (bez planety,
    poza The Fracture), a gdy i to niemożliwe - supernowa. Żeton frontier nie przeszkadza
    (zostaje w systemie). Zwracana jest tylko najwyższa dostępna grupa.
    """
    preferred, wormhole, supernova = _thunders_edge_tiers(state, registry, grid)
    if preferred:
        return preferred
    if wormhole:
        return wormhole
    return supernova


def place_thunders_edge(
    state: GameState,
    registry: StaticDataRegistry,
    grid: HexGrid,
    actor_id: str,
    position: str,
    infantry_player_id: str | None = None,
) -> GameState:
    """Kładzie Thunder's Edge w systemie ``position`` i stawia na nim piechotę.

    Piechotę (tyle sztuk, ile plastrów) stawia gracz z NAJWIĘKSZĄ liczbą plastrów; przy remisie
    wybiera go gracz kładący Thunder's Edge (``infantry_player_id``, może wskazać siebie).
    Stawiający piechotę przejmuje kontrolę nad Thunder's Edge. Zdolność legendarna — poza zakresem.

    Raises:
        ValueError: Brak oczekującego położenia, zły gracz, zły system, zły wybór przy remisie.
    """
    placement = state.expeditions.pending_placement
    if placement is None:
        raise ValueError("Thunder's Edge is not waiting to be placed.")
    if actor_id != placement.player_id:
        who = messages.player_name(state, registry, placement.player_id)
        raise ValueError(f"Only {who} places Thunder's Edge.")
    if position not in thunders_edge_targets(state, registry, grid):
        where = messages.system_name(state, registry, position)
        raise ValueError(
            f"{where} cannot hold Thunder's Edge. Choose a system with no planet "
            "outside The Fracture."
        )
    if len(placement.leaders) == 1:
        infantry_player = placement.leaders[0]
    elif infantry_player_id in placement.leaders:
        infantry_player = str(infantry_player_id)
    else:
        names = ", ".join(
            messages.player_name(state, registry, leader) for leader in placement.leaders
        )
        raise ValueError(f"Several players tie for the most slices. Choose one of: {names}.")

    new_state = state.clone()
    system = new_state.systems.get(position)
    if system is None:
        system = SystemState(position=position, system_id=grid.system_id_at(position))
        new_state.systems[position] = system
    system.added_planets = [*system.added_planets, THUNDERS_EDGE_PLANET]
    unit_ops.place_units(
        new_state,
        system,
        THUNDERS_EDGE_PLANET,
        infantry_player,
        "infantry",
        placement.counts[infantry_player],
        unit_ops.UnitCause.PLACED,
    )
    control.set_planet_control(new_state, position, THUNDERS_EDGE_PLANET, infantry_player)
    new_state.expeditions.thunders_edge_position = position
    new_state.expeditions.pending_placement = None
    fracture.place_deferred_extra_ingress(new_state, grid)
    return new_state
