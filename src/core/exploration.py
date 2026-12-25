"""Eksploracja planet po przejęciu kontroli (RULES.md 46).

Gdy gracz przejmie planetę, która nie była kontrolowana przez nikogo, EKSPLORUJE ją: dobiera
kartę z talii odpowiadającej cesze planety (cultural / hazardous / industrial) i rozstrzyga
ją w całości, zanim zacznie następną. Wiele planet naraz → gracz wybiera kolejność; planeta
z kilkoma cechami → gracz wybiera talię.

Funkcje CZYSTE (``state -> state``), tasowanie przez ``core/dice.next_rng`` (seedowalne).
Twarda walidacja: ``ValueError`` → HTTP 422. Treść i typ kart wyłącznie z katalogu
komponentów (``registry.catalog``); tu modelujemy tylko ich skutki. Zakres: talie planetarne
(frontier / Dark Energy Tap — poza zakresem, patrz RULES.md 46.3).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from src.core import (
    board_reinforcements,
    bot_seat,
    card_reveal,
    command_tokens,
    economy,
    entropic_scar,
    exhaust,
    relic_fragments,
    rules_hooks,
    triggers,
    unit_ops,
    variants,
)
from src.core.card_draw import draw_action_card
from src.core.components import ComponentCategory, ExplorationDef
from src.core.damage import clear_zone_damage
from src.core.dice import next_rng
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    ProductionGrant,
    RevealedCard,
    SystemState,
    WindowType,
)
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.production import reinforcements_left
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

# Talie planetarne = cechy planet (R_exploration). Planeta bez żadnej z nich (Mecatol Rex,
# planety domowe, stacje kosmiczne) nie podlega eksploracji.
PLANET_DECKS: tuple[str, ...] = ("cultural", "hazardous", "industrial")

# Siły naziemne (mogą stać na planecie); reszta jednostek na planecie to struktury.
_GROUND = frozenset({"infantry", "mech"})
# Internal ability fired by ``start_exploration`` when a planet costs influence to explore: a
# component that adds the cost offers the player "explore and pay" or "do not explore".
PAY_TO_EXPLORE = "exploration:paid:choose"
# The same decision about the planet AFTER an answered one: an ability that is still resolving is
# never triggered again (``triggers.is_resolving``), so the two names take turns (T-0929).
PAY_TO_EXPLORE_NEXT = "exploration:paid:choose_next"
# Pule żetonów dowodzenia, do których można dobrać żeton (Volatile Fuel Source).
_CC_POOLS: tuple[tuple[str, str], ...] = (
    ("tactical", "Tactic"),
    ("fleet", "Fleet"),
    ("strategic", "Strategy"),
)


@dataclass(frozen=True)
class ExploreOption:
    """Wybór dostępny przy rozstrzyganiu karty (``params`` = dodatkowy wybór, np. pula)."""

    id: str
    label: str
    enabled: bool = True
    reason: str = ""
    params: tuple[tuple[str, str], ...] = field(default=())


# ------------------------------------------------------------------------------ pomocnicze


def _exp(state: GameState) -> ExplorationState:
    if state.exploration is None:
        raise ValueError("There is no exploration to resolve right now.")
    return state.exploration


def _card_def(registry: StaticDataRegistry, card_id: str) -> ExplorationDef:
    card = registry.catalog.get(ComponentCategory.EXPLORATION, card_id)
    if not isinstance(card, ExplorationDef):
        raise ValueError(f"Unknown exploration card: {card_id}.")
    return card


def card_def(registry: StaticDataRegistry, card_id: str) -> ExplorationDef:
    """Definicja karty eksploracji z katalogu (``ValueError``, gdy nieznana)."""
    return _card_def(registry, card_id)


def planet_traits(
    registry: StaticDataRegistry, planet_id: str, state: GameState | None = None
) -> list[str]:
    """Talie, z których można eksplorować planetę (kolejność jak w danych); pusta = nie można.

    ``state`` dokłada cechy z attachmentów (Terraform: wszystkie 3 cechy - RULES.md 62.18).
    """
    from src.core import planet_stats  # lokalnie: planet_stats jest liściem, bez cyklu

    if state is not None:
        raw = planet_stats.traits(state, registry, planet_id)
    else:
        planet = registry.planets.get(planet_id)
        if planet is None:
            return []
        raw = [*(planet.planet_types or []), *([planet.planet_type] if planet.planet_type else [])]
    traits: list[str] = []
    for item in raw:
        trait = item.lower()
        if trait in PLANET_DECKS and trait not in traits:
            traits.append(trait)
    return traits


def explorable(
    registry: StaticDataRegistry, planet_id: str, state: GameState | None = None
) -> bool:
    """Czy planeta ma cechę, a więc podlega eksploracji (``state`` dolicza attachmenty)."""
    return bool(planet_traits(registry, planet_id, state))


def exploration_cost(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    planet_id: str,
) -> int:
    """Influence the player must spend to explore ``planet_id`` (0 unless a hook adds it).

    Hook MODIFY ``exploration.planet_cost`` per trait (PAX Preservation of Historical Sites: 1 for
    industrial, 2 for cultural planets, R51 §51.11). The numbers come from the card text at the
    registration; this gate only asks the hook.
    """
    from src.core import rules_hooks  # lokalnie: rules_hooks importuje exploration przez hooki

    total = 0
    for trait in planet_traits(registry, planet_id, state):
        total += int(
            rules_hooks.modify(
                rules_hooks.POINT_EXPLORATION_PLANET_COST,
                state,
                player_id,
                0,
                {"planet": planet_id, "trait": trait},
            )
        )
    return max(0, total)


def _payment_plan(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    planet_id: str,
) -> tuple[list[str], int] | None:
    """Plan of the exploration payment (ready planets, trade goods); ``None`` = cannot pay."""
    from src.core import economy, payment  # lokalnie: unika cyklu importów

    cost = exploration_cost(state, registry, player_id, planet_id)
    if cost <= 0:
        return [], 0
    ready = payment.ready_planet_values(state, registry, player_id, "influence")
    worth = payment.trade_good_value(state, player_id)
    chosen, trade_goods = payment.pick_payment(
        ready, cost, economy.spendable_trade_goods(state, player_id), worth
    )
    if sum(ready[pid] for pid in chosen) + trade_goods * worth < cost:
        return None
    return chosen, trade_goods


def can_pay_exploration_cost(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    planet_id: str,
) -> bool:
    """Whether the player can cover the planet's exploration cost (0 cost = always able)."""
    return _payment_plan(state, registry, player_id, planet_id) is not None


def pay_exploration_cost(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    planet_id: str,
) -> bool:
    """Charge the planet's exploration cost from ready planets, then trade goods (MUTATES).

    Spending is the only place the engine may pick for the player ("Auto", user decision): the
    central ``payment.pick_payment`` takes the ready influence planets losing the least, then
    trade goods for the remainder. ``False`` = cannot pay, so the planet is not explored
    ("Players must spend ... to explore").
    """
    from src.core import payment  # lokalnie: unika cyklu importów

    plan = _payment_plan(state, registry, player_id, planet_id)
    if plan is None:
        return False
    chosen, trade_goods = plan
    if not chosen and not trade_goods:
        return True  # nothing to pay (the planet has no cost)
    payment.apply_payment(state, player_id, chosen, trade_goods)
    return True


def _system(state: GameState, ex: ExplorationState) -> SystemState:
    system = state.systems.get(ex.position)
    if system is None:
        raise ValueError(
            "The explored system is missing from the board - ask the host to check the map."
        )
    return system


def _count(system: SystemState, planet: str, player_id: str, base_type: str) -> int:
    return system.planet_units.get(planet, {}).get(player_id, {}).get(base_type, 0)


def _remove_unit(
    state: GameState, system: SystemState, planet: str, player_id: str, base_type: str
) -> None:
    unit_ops.remove_units(state, system, planet, player_id, base_type, 1, UnitCause.REMOVED)


def _add_unit(
    state: GameState, system: SystemState, planet: str, player_id: str, base_type: str
) -> None:
    unit_ops.place_units(state, system, planet, player_id, base_type, 1, UnitCause.PLACED)


def deck_card_ids(
    registry: StaticDataRegistry, deck: str, state: GameState | None = None
) -> list[str]:
    """Wszystkie karty talii eksploracji (posortowane) wg typu karty w katalogu.

    Moduły wariantów gry są w rejestrze (``core/variants.explore_deck_ids``); ``state``
    zostaje w sygnaturze dla czytelności wywołań (talia W GRZE).
    """
    del state
    return variants.explore_deck_ids(registry, deck)


def seed_deck(state: GameState, registry: StaticDataRegistry, deck: str) -> None:
    """Zasiewa (tasuje) talię eksploracji, jeśli jeszcze nie istnieje — MUTUJE ``state``."""
    decks = state.decks
    if deck not in decks.exploration_deck:
        ids = deck_card_ids(registry, deck, state)
        next_rng(state).shuffle(ids)
        decks.exploration_deck[deck] = ids
        decks.exploration_discard.setdefault(deck, [])


def _draw_card(state: GameState, registry: StaticDataRegistry, deck: str) -> str:
    """Dobiera wierzchnią kartę talii (leniwy setup; pusta talia → tasowanie odrzuconych)."""
    decks = state.decks
    seed_deck(state, registry, deck)
    if not decks.exploration_deck[deck]:
        discard = list(decks.exploration_discard.get(deck, []))
        if not discard:
            raise ValueError(
                f"The {deck} exploration deck and its discard pile are both empty."
            )
        next_rng(state).shuffle(discard)
        decks.exploration_deck[deck] = discard
        decks.exploration_discard[deck] = []
    return decks.exploration_deck[deck].pop(0)


def draw_card(state: GameState, registry: StaticDataRegistry, deck: str) -> str:
    """Dobiera wierzchnią kartę talii eksploracji (publiczne wejście dla frontier)."""
    return _draw_card(state, registry, deck)


def reveal_fragments(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    deck: str,
    count: int,
    source: str | None = None,
) -> list[str]:
    """Ujawnia ``count`` wierzchnich kart talii, NIE rozstrzygając ich (Archaeological Expedition).

    Fragmenty reliktów trafiają do strefy gracza (``relic_fragments.gain``), pozostałe karty na
    stos odrzuconych talii dopiero PO ujawnieniu wszystkich (nie tasują się z powrotem w trakcie).
    Pusta talia (wraz ze stosem odrzuconych) kończy ujawnianie wcześniej. MUTUJE ``state``.

    Returns:
        Identyfikatory ujawnionych kart w kolejności ujawniania.

    Raises:
        ValueError: Nieznany gracz albo talia, której nie ma wśród talii planetarnych.
    """
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if deck not in PLANET_DECKS:
        raise ValueError(f"Unknown exploration deck: {deck}.")
    revealed: list[str] = []
    rest: list[str] = []
    shown: list[RevealedCard] = []
    for _ in range(count):
        try:
            card_id = _draw_card(state, registry, deck)
        except ValueError:
            break  # talia i jej stos odrzuconych są puste
        revealed.append(card_id)
        if (_card_def(registry, card_id).resolution or "").lower() == "fragment":
            relic_fragments.gain(state, player_id, card_id)
            outcome = card_reveal.RELIC_FRAGMENT
        else:
            rest.append(card_id)
            outcome = card_reveal.DISCARDED
        shown.append(RevealedCard(card=card_id, deck=deck, outcome=outcome))
    discard_cards(state, deck, rest)
    # Public: every player sees the revealed cards and the fate of each (Activity + banner).
    card_reveal.record(state, player_id, shown, source=source)
    return revealed


def discard_cards(state: GameState, deck: str, card_ids: list[str]) -> None:
    """Karty eksploracji na stos odrzuconych talii ``deck`` (np. fragmenty wyeliminowanego)."""
    state.decks.exploration_discard.setdefault(deck, []).extend(card_ids)


def bound_registry() -> StaticDataRegistry:
    """Rejestr danych statycznych związany z silnikiem (dla efektów kart bez ``registry``)."""
    from src.core import rules_hooks

    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("The static data registry is not available.")
    return registry  # type: ignore[no-any-return]


def _draw_action_card(state: GameState, player_id: str) -> bool:
    """Dobiera kartę akcji (pusta talia → tasuje odrzucone); False, gdy nie ma żadnej."""
    return draw_action_card(state, player_id)


# ------------------------------------------------------------------------- opcje kart (Instant)

Options = Callable[[GameState, ExplorationState, ExploreCurrent], list[ExploreOption]]
Apply = Callable[[GameState, ExplorationState, ExploreCurrent, str, str | None], str]
_Options = Options
_Apply = Apply

_SKIP = ExploreOption("skip", "Decline")
MANUAL_OPTION = "manual"  # the God-Mode "resolve by hand" option - never auto-resolved (T-0906)


def _gap(state: GameState, player_id: str) -> int:
    """Ile commodities brakuje graczowi do commodity value (nie można mieć więcej)."""
    return economy.commodity_gap(state, player_id)


def _controlled_planets(state: GameState, player_id: str) -> list[str]:
    """Planets the player controls (central ``card_helpers.controlled``)."""
    from src.core.hooks.card_helpers import controlled  # local: hooks import exploration

    return controlled(state, player_id)


def _planet_name(registry: StaticDataRegistry, planet: str) -> str:
    """Planet name for a choice label (the id when the catalog does not know it)."""
    from src.core.hooks import card_labels  # local: hooks import exploration

    return card_labels.planet_name(registry, planet)


def _industrial_planets(state: GameState, registry: StaticDataRegistry, player_id: str) -> int:
    """Controlled planets with the industrial trait (attachments included)."""
    from src.core.hooks.card_helpers import with_trait  # local: hooks import exploration

    return len(with_trait(state, registry, player_id, "industrial"))


def _opts_mercenary(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    left = reinforcements_left(state, ex.player_id, "infantry")
    ok = left is None or left > 0
    return [
        ExploreOption(
            "place_infantry",
            "Place 1 infantry on this planet",
            ok,
            "" if ok else "No infantry in reinforcements.",
        ),
        _SKIP,
    ]


def _apply_mercenary(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    if option == "skip":
        return "Declined."
    _add_unit(state, _system(state, ex), cur.planet, ex.player_id, "infantry")
    return "Placed 1 infantry on the planet."


def _opts_freelancers(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    # "Produce 1 unit in THIS system" = the explored planet's system, not the active one: an
    # exploration outside the active system or on another player's turn (Naaz-Rokha agent,
    # Dark Energy Tap...) still produces there (RULES.md 46).
    return [
        ExploreOption(
            "produce", "Produce 1 unit in this system (influence counts as resources)", True, ""
        ),
        _SKIP,
    ]


def _grant_detached(state: GameState, ex: ExplorationState) -> bool:
    """Whether a card's "produce in this system" runs outside the current tactical action.

    Inside it (the explorer is the active player and the explored system is active) the grant
    is tied to the active system; otherwise it is a ``free`` grant at the explored system.
    """
    return not (
        state.active_system == ex.position and state.active_player_id == ex.player_id
    )


def _apply_freelancers(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    if option == "skip":
        return "Declined."
    state.production_grant = ProductionGrant(
        player_id=ex.player_id,
        position=ex.position,
        units=1,
        influence_as_resources=True,
        source="Freelancers",
        free=_grant_detached(state, ex),
    )
    return "Production opened: 1 unit in this system, influence counts as resources."


def _opts_freelancers_pax(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    """PAX Freelancers: the same production, one cheaper ("its cost reduced by 1")."""
    return [
        ExploreOption(
            "produce",
            "Produce 1 unit in this system at cost -1 (influence counts as resources)",
            True,
            "",
        ),
        _SKIP,
    ]


def _apply_freelancers_pax(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    if option == "skip":
        return "Declined."
    state.production_grant = ProductionGrant(
        player_id=ex.player_id,
        position=ex.position,
        units=1,
        influence_as_resources=True,
        source="Freelancers",
        free=_grant_detached(state, ex),
        cost_delta=-1.0,
    )
    return "Production opened: 1 unit in this system at cost -1, influence counts as resources."


def _opts_warehouses_pax(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    """PAX Abandoned Warehouses: 1 TG, optional 1 commodity converted, then 1 per industrial."""
    player = state.players[ex.player_id]
    convertible = player.commodities > 0
    return [
        ExploreOption(
            "resolve",
            "Gain 1 trade good, then 1 commodity per industrial planet you control",
            True,
            "",
        ),
        ExploreOption(
            "convert",
            "Gain 1 trade good, convert 1 commodity to a trade good, then the industrial "
            "commodities",
            convertible,
            "" if convertible else "You have no commodities.",
        ),
    ]


def _apply_warehouses_pax(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    del param
    registry = bound_registry()
    economy.gain_trade_goods(state, ex.player_id, 1)
    converted = False
    if option == "convert":
        if state.players[ex.player_id].commodities <= 0:
            raise ValueError("You have no commodities to convert.")
        economy.convert_commodities_to_trade_goods(state, ex.player_id, 1)
        converted = True
    count = _industrial_planets(state, registry, ex.player_id)
    gained = economy.gain_commodities(state, ex.player_id, count)
    lead = "Gained 1 trade good"
    if converted:
        lead += ", converted 1 commodity"
    return f"{lead}; gained {gained} commodit{'y' if gained == 1 else 'ies'} ({count} industrial)."


def _opts_enigmatic(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    return [
        ExploreOption(
            "keep",
            "Keep in your play area (Action cards tab; ACTION: spend 6 resources, purge, "
            "research 1 technology)",
        )
    ]


def _apply_enigmatic(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    player = state.players[ex.player_id]
    player.frontier_cards = [*player.frontier_cards, cur.card_id]
    return "Enigmatic Device placed face-up in your play area (Action cards tab)."


def _apply_manual(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    return "Declined." if option == "skip" else "Resolved by hand."


def _hazard_options(
    state: GameState,
    ex: ExplorationState,
    cur: ExploreCurrent,
    *,
    needs_pool: bool,
) -> list[ExploreOption]:
    system = _system(state, ex)
    mechs = _count(system, cur.planet, ex.player_id, "mech")
    infantry = _count(system, cur.planet, ex.player_id, "infantry")
    pools: tuple[tuple[str, str], ...] = ()
    reason_pool = ""
    if needs_pool:
        pools = _CC_POOLS
        if state.players[ex.player_id].cc_reinf <= 0:
            reason_pool = "No command tokens in reinforcements."
    return [
        ExploreOption(
            "mech",
            "You have a mech here",
            mechs > 0 and not reason_pool,
            reason_pool or ("" if mechs > 0 else "No mech on this planet."),
            pools,
        ),
        ExploreOption(
            "infantry",
            "Remove 1 infantry from this planet",
            infantry > 0 and not reason_pool,
            reason_pool or ("" if infantry > 0 else "No infantry on this planet."),
            pools,
        ),
        _SKIP,
    ]


def _opts_volatile(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    return _hazard_options(state, ex, cur, needs_pool=True)


def _opts_hazard_plain(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    return _hazard_options(state, ex, cur, needs_pool=False)


def _hazard_apply(
    state: GameState,
    ex: ExplorationState,
    cur: ExploreCurrent,
    option: str,
    param: str | None,
    reward: Callable[[GameState, ExplorationState, ExploreCurrent, str | None], str],
) -> str:
    if option == "skip":
        return "Declined."
    if option == "infantry":
        _remove_unit(state, _system(state, ex), cur.planet, ex.player_id, "infantry")
        paid = "Removed 1 infantry. "
    else:
        paid = "Has a mech here. "
    return paid + reward(state, ex, cur, param)


def _reward_command_token(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, param: str | None
) -> str:
    command_tokens.gain_from_reinforcements(state, ex.player_id, {param or "": 1})
    return f"Gained 1 command token ({dict(_CC_POOLS)[param or '']} pool)."


def _reward_ready(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, param: str | None
) -> str:
    exhaust.ready_planets(state, ex.player_id, [cur.planet])
    return "The planet is ready."


def _reward_trade_good(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, param: str | None
) -> str:
    economy.gain_trade_goods(state, ex.player_id, 1)
    return "Gained 1 trade good."


def _apply_volatile(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    return _hazard_apply(state, ex, cur, option, param, _reward_command_token)


def _apply_expedition(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    return _hazard_apply(state, ex, cur, option, param, _reward_ready)


def _apply_core_mine(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    return _hazard_apply(state, ex, cur, option, param, _reward_trade_good)


def _opts_warehouses(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    player = state.players[ex.player_id]
    gap = _gap(state, ex.player_id)
    convertible = min(2, player.commodities)
    return [
        ExploreOption(
            "gain",
            "Gain 2 commodities",
            gap > 0,
            "" if gap > 0 else "Commodities are already at the maximum.",
        ),
        ExploreOption(
            "convert",
            "Convert up to 2 commodities to trade goods",
            convertible > 0,
            "" if convertible > 0 else "You have no commodities.",
            tuple((str(n), f"{n}") for n in range(1, convertible + 1)),
        ),
        _SKIP,
    ]


def _apply_warehouses(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    if option == "gain":
        gained = economy.gain_commodities(state, ex.player_id, 2)
        return f"Gained {gained} commodities."
    if option == "convert":
        amount = int(param or "0")
        economy.convert_commodities_to_trade_goods(state, ex.player_id, amount)
        return f"Converted {amount} commodities to trade goods."
    return "Declined."


def _pay_options(
    state: GameState, ex: ExplorationState, *, prefix: str, label: str, extra_ok: bool,
    extra_reason: str, params: tuple[tuple[str, str], ...] = (),
) -> list[ExploreOption]:
    player = state.players[ex.player_id]
    return [
        ExploreOption(
            f"{prefix}_tg",
            f"Spend 1 trade good: {label}",
            player.trade_goods > 0 and extra_ok,
            extra_reason or ("" if player.trade_goods > 0 else "You have no trade goods."),
            params,
        ),
        ExploreOption(
            f"{prefix}_commodity",
            f"Spend 1 commodity: {label}",
            player.commodities > 0 and extra_ok,
            extra_reason or ("" if player.commodities > 0 else "You have no commodities."),
            params,
        ),
    ]


def _gain_commodity_option(state: GameState, ex: ExplorationState) -> ExploreOption:
    ok = _gap(state, ex.player_id) > 0
    return ExploreOption(
        "gain", "Gain 1 commodity", ok, "" if ok else "Commodities are already at the maximum."
    )


def _opts_functioning_base(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    deck_ok = bool(state.decks.action_card_deck or state.decks.action_card_discard)
    return [
        _gain_commodity_option(state, ex),
        *_pay_options(
            state, ex, prefix="draw", label="draw 1 action card", extra_ok=deck_ok,
            extra_reason="" if deck_ok else "The action card deck is empty.",
        ),
        _SKIP,
    ]


def _opts_fabricators(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent
) -> list[ExploreOption]:
    # C_exploration_cards: pusta rezerwa -> mech zdjęty z systemu bez żetonu gracza (wybór).
    sources: tuple[tuple[str, str], ...] = ()
    if board_reinforcements.needs_board_source(state, ex.player_id, "mech"):
        sources = tuple(board_reinforcements.source_options(
            state, bound_registry(), ex.player_id, "mech"
        ))
    ok = not board_reinforcements.needs_board_source(state, ex.player_id, "mech") or bool(sources)
    return [
        _gain_commodity_option(state, ex),
        *_pay_options(
            state, ex, prefix="mech", label="place 1 mech on this planet", extra_ok=ok,
            extra_reason="" if ok else "No mech in reinforcements.", params=sources,
        ),
        _SKIP,
    ]


def _apply_pay(
    state: GameState, ex: ExplorationState, cur: ExploreCurrent, option: str, param: str | None
) -> str:
    """Wspólne: gain / <akcja>_tg / <akcja>_commodity / skip dla Functioning Base i Fabricators."""
    if option == "skip":
        return "Declined."
    if option == "gain":
        economy.gain_commodities(state, ex.player_id, 1)
        return "Gained 1 commodity."
    action, _, currency = option.partition("_")
    if currency == "tg":
        economy.spend_trade_goods(state, ex.player_id, 1)
        paid = "1 trade good"
    else:
        economy.spend_commodities(state, ex.player_id, 1)
        paid = "1 commodity"
    if action == "draw":
        _draw_action_card(state, ex.player_id)
        return f"Spent {paid} and drew 1 action card."
    board_reinforcements.place_unit(
        state, _system(state, ex), cur.planet, ex.player_id, "mech", source=param
    )
    return f"Spent {paid} and placed 1 mech on the planet."


_INSTANT_OPTIONS: dict[str, _Options] = {
    "mercenary outfit": _opts_mercenary,
    "freelancers": _opts_freelancers,
    "volatile fuel source": _opts_volatile,
    "expedition": _opts_hazard_plain,
    "core mine": _opts_hazard_plain,
    "abandoned warehouses": _opts_warehouses,
    "functioning base": _opts_functioning_base,
    "local fabricators": _opts_fabricators,
    "enigmatic device": _opts_enigmatic,
}
_INSTANT_APPLY: dict[str, _Apply] = {
    "mercenary outfit": _apply_mercenary,
    "freelancers": _apply_freelancers,
    "volatile fuel source": _apply_volatile,
    "expedition": _apply_expedition,
    "core mine": _apply_core_mine,
    "abandoned warehouses": _apply_warehouses,
    "functioning base": _apply_pay,
    "local fabricators": _apply_pay,
    "enigmatic device": _apply_enigmatic,
}
# PAX registrations, key ``(source, card name lower-case)``: the official handler must not serve a
# replaced card (R67 §67.8 point 7). The table is keyed by name because one card has many copies
# with different ids (frln1/2/3); the version in play is decided by the card id, see below.
_VARIANT_INSTANT: dict[tuple[str, str], tuple[_Options, _Apply]] = {}
# PAX attach handlers: (source, card name lower-case) whose "Attach" resolution has its own
# clause (Demilitarized Zone). The handler lives in ``_apply_attach``; the declaration makes the
# card "coded" for the PAX gate (``variants.pax_registered``).
_VARIANT_ATTACH: set[tuple[str, str]] = set()


def register_attach(name: str, *, variant: str) -> None:
    """Declares the PAX version of an ``Attach`` exploration card (R67.8)."""
    _VARIANT_ATTACH.add((variant, name.lower()))


def variant_attach_registered(variant: str, name: str) -> bool:
    """Is a PAX ``Attach`` handler declared for this card name?"""
    return (variant, name.lower()) in _VARIANT_ATTACH


def register_instant(
    name: str, options: Options, apply: Apply | None = None, *, variant: str | None = None
) -> None:
    """Register the handler of an instant exploration card (by name, lower-case) - e.g. frontier.

    ``variant`` = PAX source (e.g. ``"black_spectrum"``): such a registration is active only when
    the content set put that version of the card in play (``variants.entry_active``). Options
    without an apply handler are rejected: a card must never show a choice it cannot resolve.
    """
    if apply is None:
        raise ValueError("An instant exploration handler needs both options and apply.")
    key = name.lower()
    if variant is None:
        _INSTANT_OPTIONS[key] = options
        _INSTANT_APPLY[key] = apply
        return
    _VARIANT_INSTANT[(variant, key)] = (options, apply)


# PAX Black Spectrum cards (the official ids keep the PAX text, so the name in the merged entry
# carries the copy suffix). One handler serves every copy; the source comes from the manifest.
_WAREHOUSES_SOURCE = variants.required_entry_source("bsp_abandoned_warehouses1")
_FREELANCERS_SOURCE = variants.required_entry_source("bsp_freelancers1")
_DMZ_SOURCE = variants.required_entry_source("bsp_demilitarized_zone")
for _copy in range(1, 5):
    register_instant(
        f"abandoned warehouses ({_copy})",
        _opts_warehouses_pax,
        _apply_warehouses_pax,
        variant=_WAREHOUSES_SOURCE,
    )
for _copy in range(1, 4):
    register_instant(
        f"freelancers ({_copy})",
        _opts_freelancers_pax,
        _apply_freelancers_pax,
        variant=_FREELANCERS_SOURCE,
    )
register_attach("Demilitarized Zone", variant=_DMZ_SOURCE)


def _card_key(card_id: str) -> str:
    return f"explores:{card_id}"


def _chain_apply(first: _Apply | None, second: _Apply | None) -> _Apply | None:
    """Official handler first, the variant delta second (``inherit_official``, R67 §67.8)."""

    if first is None:
        return second
    if second is None:
        return first

    def chained(
        state: GameState,
        ex: ExplorationState,
        cur: ExploreCurrent,
        option: str,
        param: str | None,
    ) -> str:
        first(state, ex, cur, option, param)
        return second(state, ex, cur, option, param)

    return chained


def _instant_handler(
    registry: StaticDataRegistry, card: ExplorationDef
) -> tuple[_Options | None, _Apply | None]:
    """``(options, apply)`` of the card version(s) in play; ``(None, None)`` = no handler.

    The official table is keyed by the card NAME while a content-set card keeps the official id
    (``explores:<id>``), so the version in play is chosen by the card id, never by the name: an
    uncoded PAX card stays inert even if its name matches an official card. With
    ``inherit_official`` both registrations apply, official first and the variant as its delta.
    """
    key = _card_key(card.id)
    name = (card.name or "").lower()
    variant = registry.variant_replaced.get(key)
    official: tuple[_Options | None, _Apply | None] = (
        (_INSTANT_OPTIONS.get(name), _INSTANT_APPLY.get(name))
        if variants.entry_active(registry, key, None)
        else (None, None)
    )
    variant_pair = (
        _VARIANT_INSTANT.get((variant, name))
        if variant is not None and variants.entry_active(registry, key, variant)
        else None
    )
    if variant_pair is None:
        return official
    options, apply = variant_pair
    return (
        options if options is not None else official[0],
        _chain_apply(official[1], apply),
    )


def _replaced(registry: StaticDataRegistry, card_id: str) -> bool:
    """Did the content set replace this card in place (``explores:<id>`` is owned by a variant)?"""
    return registry.variant_replaced.get(_card_key(card_id)) is not None


def _official_card(registry: StaticDataRegistry, card_id: str) -> bool:
    """Is the official version of this exploration card in play (R67 §67.8 point 7)?"""
    return variants.official_active(registry, _card_key(card_id))


def _apply_inert(
    state: GameState,
    ex: ExplorationState,
    cur: ExploreCurrent,
    option: str,
    param: str | None,
) -> str:
    """An uncoded PAX card has no effect; it is discarded so the game cannot stall."""
    return "No effect - this PAX card is inert until its PAX stage ticket."


# --------------------------------------------------------------------------- skutki per rodzaj


def _apply_attach(
    state: GameState, registry: StaticDataRegistry, ex: ExplorationState, cur: ExploreCurrent,
    card: ExplorationDef, option: str = "attach", param: str | None = None,
) -> str:
    """Attach: karta zostaje przy planecie. Oficjalny DMZ dodatkowo czyści planetę.

    PAX DMZ (Absol text): remove the units from this planet and place them on another planet you
    control; ground forces may instead go to the space area of this system.
    """
    state.planet_attachments.setdefault(cur.planet, []).append(cur.card_id)
    if card.attachment_id != "dmz":
        return "Attached to the planet."
    if not _official_card(registry, card.id):
        return _apply_pax_dmz(state, ex, cur, option, param)
    system = _system(state, ex)
    for player_id in list(system.planet_units.get(cur.planet, {})):
        units = system.planet_units[cur.planet][player_id]
        for base_type, count in list(units.items()):
            if count > 0 and base_type in _GROUND:
                # Siły naziemne wychodzą na orbitę; uszkodzenia planety i tak kasujemy niżej.
                unit_ops.take_units(
                    state, system, cur.planet, player_id, base_type, count, UnitCause.MOVED
                )
                unit_ops.place_units(
                    state, system, "space", player_id, base_type, count, UnitCause.MOVED
                )
            elif base_type in _GROUND or not is_space_unit(base_type):
                unit_ops.take_units(
                    state, system, cur.planet, player_id, base_type, count, UnitCause.REMOVED
                )
    clear_zone_damage(system, cur.planet)
    return "Attached. Structures returned to reinforcements, ground forces moved to orbit."


def _pax_dmz_destinations(state: GameState, player_id: str, planet: str) -> list[str]:
    """PAX DMZ: planets the explorer controls, other than the explored one.

    A Demilitarized Zone planet cannot receive units, and a space station is not a planet
    (R_space_stations notes/12), so neither is a legal destination.
    """
    from src.core import planet_stats  # local: avoids a package-startup cycle

    registry = rules_hooks.bound_registry()
    return [
        candidate
        for candidate in _controlled_planets(state, player_id)
        if candidate != planet
        and not planet_stats.is_demilitarized(state, candidate)
        and not (registry is not None and planet_stats.is_space_station(registry, candidate))
    ]


def _apply_pax_dmz(
    state: GameState,
    ex: ExplorationState,
    cur: ExploreCurrent,
    option: str,
    param: str | None,
) -> str:
    """PAX DMZ: move the removed units to another controlled planet / ground forces to space."""
    system = _system(state, ex)
    destinations = _pax_dmz_destinations(state, ex.player_id, cur.planet)
    to_space = option == "attach_space"
    if destinations:
        if param not in destinations:
            raise ValueError("Choose another planet you control for the removed units.")
        destination = param
    else:
        # C_exploration_cards: ground forces may ALWAYS go to the space area, so the space
        # option never needs another planet; anything else has nowhere to go.
        if param is not None:
            raise ValueError("You control no other planet, so the units cannot be placed.")
        destination = None
    dest_system = None
    if destination is not None:
        from src.core.hooks.card_helpers import system_of_planet_or_none  # local cycle

        dest_system = system_of_planet_or_none(state, destination)
        if dest_system is None:
            raise ValueError(f"Planet {destination} is not on the board.")
    for owner in list(system.planet_units.get(cur.planet, {})):
        units = system.planet_units[cur.planet][owner]
        for base_type, count in list(units.items()):
            if count <= 0:
                continue
            if to_space and base_type in _GROUND:
                unit_ops.take_units(
                    state, system, cur.planet, owner, base_type, count, UnitCause.MOVED
                )
                unit_ops.place_units(
                    state, system, "space", owner, base_type, count, UnitCause.MOVED
                )
            elif dest_system is not None and destination is not None:
                unit_ops.take_units(
                    state, system, cur.planet, owner, base_type, count, UnitCause.MOVED
                )
                unit_ops.place_units(
                    state, dest_system, destination, owner, base_type, count, UnitCause.MOVED
                )
            else:
                unit_ops.take_units(
                    state, system, cur.planet, owner, base_type, count, UnitCause.REMOVED
                )
    clear_zone_damage(system, cur.planet)
    if to_space and destination is not None:
        return f"Attached. Ground forces moved to space; other units to {destination}."
    if to_space:
        return "Attached. Ground forces moved to space; structures returned to reinforcements."
    if destination is not None:
        return f"Attached. Units moved to {destination}."
    return "Attached. The units had nowhere to go and were removed."


_ION_STORM_ATTACHMENTS = frozenset({"ionalpha", "ionbeta"})


def _apply_token(
    state: GameState,
    registry: StaticDataRegistry,
    ex: ExplorationState,
    cur: ExploreCurrent,
    card: ExplorationDef,
    param: str | None,
) -> tuple[str, str]:
    """Karty z żetonem (Gamma Relay, Ion Storm, Mirage) - zwraca ``(opis, los karty)``.

    Gamma i Mirage: karta idzie do purge (≠ odrzucenie, RULES.md 46 X3). Ion Storm: karta leży we
    wspólnej strefie gry (``DecksState.common_play_area``), żeton w systemie.
    """
    system = _system(state, ex)
    if card.attachment_id == "gamma":
        state.decks.purged.append(cur.card_id)
        if not entropic_scar.accepts_wormhole_token(state, ex.position, registry):
            # R_entropic_scars: żeton wormhole w bliźnie wraca do puli (karta i tak do purge).
            return (
                "The Gamma wormhole token returns to the supply - the system is an entropic "
                "scar; the card is purged.",
                "purged",
            )
        if "GAMMA" not in system.wormhole_tokens:
            system.wormhole_tokens.append("GAMMA")
        return "Gamma wormhole token placed in the system; the card is purged.", "purged"
    if card.attachment_id == "mirage":
        from src.core import control  # lokalnie: control importuje triggers/hooki

        state.decks.purged.append(cur.card_id)
        if "mirage" in system.added_planets:
            raise ValueError("The Mirage planet is already in play.")
        system.added_planets = [*system.added_planets, "mirage"]
        control.set_planet_control(state, ex.position, "mirage", ex.player_id, registry)
        # R_exploration: gracz, który przejmuje niczyją planetę, ją eksploruje (Mirage: cultural).
        if "mirage" not in ex.queue and explorable(registry, "mirage"):
            ex.queue = [*ex.queue, "mirage"]
            ex.planet_positions["mirage"] = ex.position
        return (
            "Mirage placed in the system; you gained it, ready, and now explore it. "
            "The card is purged.",
            "purged",
        )
    if card.attachment_id in _ION_STORM_ATTACHMENTS:
        if any(s.ion_storm for s in state.systems.values()):
            raise ValueError("The Ion Storm token is already on the board.")
        state.decks.common_play_area.append(cur.card_id)
        if not entropic_scar.accepts_wormhole_token(state, ex.position, registry):
            # R_entropic_scars: the token is discarded, the card still goes to the common area.
            return (
                "The Ion Storm token is discarded - the system is an entropic scar; the card "
                "stays in the common play area.",
                "common",
            )
        system.ion_storm = param
        return (
            f"Ion Storm placed in the system, {param} side up; the card stays in the common "
            "play area.",
            "common",
        )
    state.decks.purged.append(cur.card_id)
    return "Place the token by hand; the card is purged.", "purged"


def options_for(
    state: GameState, registry: StaticDataRegistry
) -> list[ExploreOption]:
    """Opcje rozstrzygnięcia ujawnionej karty (puste, gdy żadnej nie odkryto)."""
    ex = _exp(state)
    cur = ex.current
    if cur is None or cur.candidates:
        return []
    card = _card_def(registry, cur.card_id)
    kind = (card.resolution or "").lower()

    if kind == "attach":
        if card.attachment_id == "dmz" and _replaced(registry, card.id):
            destinations = _pax_dmz_destinations(state, ex.player_id, cur.planet)
            params = tuple(
                (planet, _planet_name(registry, planet)) for planet in destinations
            )
            choices = [
                ExploreOption(
                    "attach_space",
                    "Attach; ground forces to space"
                    + (", other units to another planet you control" if params else
                       ", other units returned to reinforcements"),
                    params=params,
                )
            ]
            if destinations:
                choices.insert(
                    0,
                    ExploreOption(
                        "attach",
                        "Attach; move the units to another planet you control",
                        params=params,
                    ),
                )
            return choices
        return [ExploreOption("attach", "Attach to the planet")]
    if kind == "fragment":
        return [ExploreOption("keep", "Place in your play area")]
    if kind == "token":
        if card.attachment_id == "gamma":
            return [ExploreOption("place", "Place a gamma wormhole token in this system")]
        if card.attachment_id == "mirage":
            return [
                ExploreOption(
                    "place", "Place the Mirage planet in this system and gain it (ready)"
                )
            ]
        if card.attachment_id in _ION_STORM_ATTACHMENTS:
            return [
                ExploreOption(
                    "place",
                    "Place the Ion Storm token in this system (choose the face-up side)",
                    params=(("ALPHA", "Alpha wormhole side"), ("BETA", "Beta wormhole side")),
                )
            ]
        return [
            ExploreOption(MANUAL_OPTION, "Place the token by hand (God-Mode); the card is purged")
        ]
    options, _ = _instant_handler(registry, card)
    if options is not None:
        return options(state, ex, cur)
    if _replaced(registry, cur.card_id):
        # An uncoded PAX card is inert, not a manual official resolution (user decision).
        return [ExploreOption("inert", "No effect yet (this PAX card is not implemented)")]
    return [ExploreOption(MANUAL_OPTION, "Resolve by hand"), _SKIP]


# ------------------------------------------------------------------------------- przepływ


def extra_draw_allowed(state: GameState, player_id: str, planet: str) -> bool:
    """Czy gracz może dobrać 1 dodatkową kartę przy eksploracji planety (Distant Suns - hook
    ``exploration.extra_draw``; decyzja PRZED ujawnieniem pierwszej karty, F_naaz_rokha 2)."""
    return player_id in state.players and rules_hooks.permits(
        rules_hooks.POINT_EXPLORATION_EXTRA_DRAW, state, player_id, {"planet": planet}
    )


_MAY = re.compile(r"\bmay\b", re.IGNORECASE)


def _only_option(state: GameState, registry: StaticDataRegistry) -> str | None:
    """The one option of a revealed card with nothing to choose (UI_DECISIONS (g); T-0906 - the
    bot goes through the same core functions, so it sees the same path), else ``None``.

    Exactly one ENABLED option, without parameters and without a "may" on the card, is no
    decision. A skip next to an effect is a choice (two options), as is any parameter (a pool,
    a side, a planet) or a disabled-only list. The ``manual`` (God-Mode) option never counts:
    placing that token by hand is the point of it.
    """
    ex = state.exploration
    if ex is None or ex.current is None or ex.current.candidates:
        return None
    options = [o for o in options_for(state, registry) if o.enabled]
    if len(options) != 1 or options[0].params or options[0].id == MANUAL_OPTION:
        return None
    card = _card_def(registry, ex.current.card_id)
    if _MAY.search(" ".join([*(card.texts or {}).values(), card.notes or ""])):
        return None
    return options[0].id


def _nothing_owed(state: GameState) -> bool:
    """The ONE condition for everything an exploration does without the player's click (reveal
    the next card, resolve a card without a choice): nothing else is open or owed (T-0906).

    Offers that themselves wait for this exploration ("after you gain control",
    ``triggers.waits_for_exploration``) do not hold it back - each would wait for the other.
    In a REACTION window only the current responder can answer, so only their offers count; when
    they have none left (their last one is resolving now and explores) the others' come next.
    ``pending_strategy`` does not hold it back either: during the tactical action of Warfare it
    stays open until that action ends, and the action waits for its exploration.
    """
    if (
        state.production_grant is not None
        or state.held_play is not None
        or state.reaction_pause is not None
    ):
        return False
    offers = state.pending_offers
    window = state.pending_window
    if window is not None:
        if window.window_type is not WindowType.REACTION:
            return False
        offers = [o for o in offers if o.player_id == window.current_responder] or offers
    return all(triggers.waits_for_exploration(state, offer) for offer in offers)


def human_explorer(state: GameState) -> bool:
    """Whether the explorer is a person sitting at the table (RULES.md 46, T-0929).

    The ONE condition for the manual flow: a person draws every card and closes the window by
    hand; a bot seat and a person's seat covered by a bot (``bot_seat.is_bot_seat``) keep the
    automatic flow (draw with no choice, resolve with no choice, close when nothing is left).
    """
    ex = state.exploration
    if ex is None:
        return False
    player = state.players.get(ex.player_id)
    return player is not None and not bot_seat.is_bot_seat(player)


def draws_itself(state: GameState, registry: StaticDataRegistry) -> bool:
    """Whether the next card has no choice before it: the last frontier token, or one planet
    left, one trait, no extra card (Distant Suns). Anything else is the player's own draw.

    A person at the table always draws by hand (T-0929); a bot seat (including a covered one)
    keeps the automatic draw when no choice comes before it.
    """
    ex = _exp(state)
    if ex.current is not None or human_explorer(state):
        return False
    if ex.frontier_queue:
        return len(ex.frontier_queue) == 1
    if len(ex.queue) != 1:
        return False
    planet = ex.queue[0]
    return len(planet_traits(registry, planet, state)) == 1 and not extra_draw_allowed(
        state, ex.player_id, planet
    )


def _auto(state: GameState, registry: StaticDataRegistry) -> None:
    """Dobiera kartę sama, gdy nie ma żadnego wyboru (jedna planeta, jedna cecha, bez Distant
    Suns - dodatkowa karta to decyzja gracza przed ujawnieniem); rozwiązuje kartę bez wyboru
    sama i zamyka eksplorację, gdy nie zostało nic do zdecydowania (T-0906).

    A human explorer draws and closes by hand (T-0929); a bot seat (also a covered one) keeps
    the old automatic flow: the last waiting frontier token opens by itself (``draws_itself``),
    a card with nothing to choose resolves, and the window ends when nothing is left. Every
    automatic step happens only while ``_nothing_owed`` holds; a planet, token or card held back
    here, and whatever is left after this one card, goes on in ``step_settle``."""
    if (
        state.exploration is not None
        and state.exploration.player_id not in state.players
    ):
        # The explorer left the game: close the window without drawing or gaining anything.
        state.exploration = None
        return
    if _nothing_owed(state) and draws_itself(state, registry):
        ex = _exp(state)
        if ex.frontier_queue:
            _open_frontier(state, registry, ex.frontier_queue[0])
        else:
            planet = ex.queue[0]
            _draw_for(state, registry, planet, planet_traits(registry, planet, state)[0])
    if human_explorer(state) and _nothing_owed(state):
        ex = _exp(state)
        if ex.current is None and not ex.queue and ex.frontier_queue:
            # A person picks the next (or last) frontier token on the map after the previous
            # order decision has finished resolving (T-0929).
            _next_frontier(state, ex)
    # Asked again: gaining the planet right before its draw may have opened an offer.
    option = _only_option(state, registry)
    if option is not None and _nothing_owed(state):
        state.adopt(resolve(state, registry, option))
    _finish_when_empty(state)


def _finish_when_empty(state: GameState) -> None:
    """Ends an exploration with nothing left to reveal (MUTATES ``state``).

    On purpose also over other open decisions (an offer after the last planet, a window): they
    carry their own context and need no exploration, while an exploration kept open would hold
    back the capacity check (``limits.enforce_limits``). Only its own card's production waits.

    A person closes the window by hand (``exploration.finish``, T-0929); a bot seat still ends
    it here with nothing left.
    """
    ex = state.exploration
    if human_explorer(state):
        return
    if (
        ex is not None
        and ex.current is None
        and not ex.queue
        and not ex.frontier_queue
        and state.production_grant is None
    ):
        state.adopt(finish(state))


def _require_no_grant(state: GameState) -> None:
    """Karta z produkcją (Freelancers) jest rozstrzygnięta dopiero po produkcji / rezygnacji."""
    if state.production_grant is not None:
        source = state.production_grant.source or "card"
        raise ValueError(f"Finish the {source} production first (or skip it).")


def _draw_for(
    state: GameState, registry: StaticDataRegistry, planet: str, deck: str, extra: bool = False
) -> None:
    ex = _exp(state)
    ex.position = ex.planet_positions.get(planet, ex.position)
    _gain_pending(state, registry, planet)
    card_id = _draw_card(state, registry, deck)
    candidates: list[str] = []
    if extra:
        # Distant Suns: druga karta z TEJ SAMEJ talii (planeta z kilkoma cechami - 1.3); jedna
        # dodatkowa niezależnie od liczby mechów (1.1). Pusta talia = brak drugiej karty.
        try:
            candidates = [card_id, _draw_card(state, registry, deck)]
        except ValueError:
            candidates = []
    ex.queue = [p for p in ex.queue if p != planet]
    ex.current = ExploreCurrent(planet=planet, deck=deck, card_id=card_id, candidates=candidates)


def begin_exploration(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    planets: list[str],
) -> GameState:
    """Otwiera eksplorację dla ``planets`` (pomija planety bez cech); gracz = eksplorujący."""
    new_state = state.clone()
    start_exploration(new_state, registry, player_id, position, planets)
    return new_state


def start_exploration(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    planets: list[str],
    *,
    gain: dict[str, bool] | None = None,
    positions: Mapping[str, str] | None = None,
) -> None:
    """Jak ``begin_exploration``, ale MUTUJE ``state`` (dla kodu pracującego na swoim klonie).

    ``gain`` = planets not yet gained (``{planet: exhaust}``): each is gained right before its
    exploration card is drawn (R_exploration: one at a time, in the player's order).
    ``positions`` = system of every planet when the window spans several systems (Swords to
    Plowshares, PAX); planets not listed use ``position``.
    """
    targets = [p for p in planets if explorable(registry, p, state)]
    if not targets:
        return
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    queued = (
        set(state.exploration.queue)
        if state.exploration is not None and state.exploration.player_id == player_id
        else set()
    )
    targets = [planet for planet in targets if planet not in queued]
    _continue(state, registry, player_id, position, targets, gain=gain, positions=positions)


def resume_exploration(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    planets: list[str],
    *,
    gain: dict[str, bool] | None = None,
    positions: Mapping[str, str] | None = None,
    ability: str = PAY_TO_EXPLORE,
) -> None:
    """Continue a ``start_exploration`` paused at a paid planet's decision (MUTATES).

    Called by the component that answered the decision (PAX Preservation of Historical Sites);
    the remaining planets keep the caller's original order. ``ability`` = the name that asks
    about the next paid planet (not the one resolving now, see ``PAY_TO_EXPLORE_NEXT``).
    """
    _continue(
        state, registry, player_id, position, planets,
        gain=gain, positions=positions, ability=ability,
    )


def _continue(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    planets: list[str],
    *,
    gain: dict[str, bool] | None = None,
    positions: Mapping[str, str] | None = None,
    ability: str = PAY_TO_EXPLORE,
) -> None:
    """Queue ``planets`` in the CALLER'S order; a costed planet waits for its decision (MUTATES).

    "Players must spend ... to explore": the player decides each time whether to explore and pay
    (user decision 2026-12-08; the opposite of the mandatory exploration in
    ``docs/rules_tirules/R_invasion.md``). The queue pauses at that planet - later planets are
    queued only after the answer, so the caller's order holds. Without a component that offers
    the choice the engine pays automatically, as before.
    """
    from src.core import triggers  # local: triggers loads the hooks that import this module

    def costed(planet: str) -> bool:
        return exploration_cost(state, registry, player_id, planet) > 0

    index = 0
    while index < len(planets):
        if not costed(planets[index]):
            # A run of free planets is queued together: the player still picks their order
            # (``_auto`` must see the whole run, as before the law).
            run: list[str] = []
            while index < len(planets) and not costed(planets[index]):
                run.append(planets[index])
                index += 1
            _queue(state, registry, player_id, position, run, gain=gain, positions=positions)
            continue
        planet = planets[index]
        rest = planets[index + 1:]
        fired = triggers.fire(
            state,
            GameEvent.FACTION_ABILITY_USED,
            Moment.AFTER,
            subject=player_id,
            ctx={
                "ability": ability,
                "player": player_id,
                "position": (positions or {}).get(planet, position),
                "planet": planet,
                "gain": planet in (gain or {}),
                "exhausted": bool((gain or {}).get(planet)),
                "remaining": list(rest),
                "remaining_positions": {
                    p: (positions or {}).get(p, position) for p in rest
                },
                "remaining_gain": {p: bool((gain or {}).get(p)) for p in rest},
            },
        )
        index += 1
        if fired.offers:
            return  # the answer resumes the rest of the list (``resume_exploration``)
        if fired.ran:
            continue  # no real choice (cannot pay): the decision ran on the spot
        _queue(
            state, registry, player_id, position, [planet],
            gain=gain, positions=positions, pay=True,
        )


def _queue(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    planets: list[str],
    *,
    gain: dict[str, bool] | None = None,
    positions: Mapping[str, str] | None = None,
    pay: bool = False,
) -> None:
    """Queue ``planets`` for exploration (``pay`` = charge their cost first; MUTATES)."""
    if pay:
        planets = [p for p in planets if pay_exploration_cost(state, registry, player_id, p)]
    if not planets:
        return
    if state.exploration is None:
        state.exploration = ExplorationState(player_id=player_id, position=position)
    elif state.exploration.player_id != player_id:
        raise ValueError("Another player's exploration must be finished first.")
    ex = state.exploration
    ex.queue = [*ex.queue, *(p for p in planets if p not in ex.queue)]
    for planet in planets:
        ex.planet_positions[planet] = (positions or {}).get(planet, position)
    for planet, exhausted in (gain or {}).items():
        if planet in planets:
            ex.pending_gain[planet] = exhausted
    _auto(state, registry)


def explore_paying(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    planet: str,
    *,
    gain: bool = False,
    exhausted: bool = False,
) -> None:
    """The answer to the paid-exploration decision: pay the influence and queue the planet.

    ``False`` from ``pay_exploration_cost`` = the player cannot pay after all, so the planet is
    not explored (its deferred GAIN still happens: the gain is never optional).
    """
    if pay_exploration_cost(state, registry, player_id, planet):
        _queue(
            state, registry, player_id, position, [planet],
            gain={planet: exhausted} if gain else None,
        )
    elif gain:
        grant_planet(state, registry, player_id, position, planet, exhausted=exhausted)


def grant_planet(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    position: str,
    planet: str,
    *,
    exhausted: bool = False,
) -> None:
    """Gain a planet whose exploration was declined (the control gain itself is not optional)."""
    from src.core import control  # local: control -> hooks -> exploration

    control.set_planet_control(
        state, position, planet, player_id, registry, exhausted=exhausted
    )


def _gain_pending(state: GameState, registry: StaticDataRegistry, planet: str) -> None:
    """Gains ``planet`` now if it waits to be gained before its exploration (mutates)."""
    ex = _exp(state)
    if planet not in ex.pending_gain:
        return
    exhausted = ex.pending_gain.pop(planet)
    position = ex.planet_positions.get(planet, ex.position)
    grant_planet(state, registry, ex.player_id, position, planet, exhausted=exhausted)


def draw(
    state: GameState,
    registry: StaticDataRegistry,
    planet: str,
    deck: str | None = None,
    *,
    extra: bool = False,
) -> GameState:
    """Gracz wybiera planetę (kolejność) i — przy kilku cechach — talię; ujawnia kartę.

    ``extra=True`` (Distant Suns): dobiera 1 dodatkową kartę; gracz wybiera jedną (``choose``).
    """
    ex = _exp(state)
    if extra and not extra_draw_allowed(state, ex.player_id, planet):
        raise ValueError("You cannot draw an additional exploration card for this planet.")
    _require_no_grant(state)
    if ex.current is not None:
        raise ValueError("Resolve the revealed exploration card first, then draw the next one.")
    if planet not in ex.queue:
        raise ValueError(
            "This planet is not waiting to be explored "
            "(it was already explored or is not part of this exploration)."
        )
    traits = planet_traits(registry, planet, state)
    if deck is None:
        if len(traits) != 1:
            raise ValueError("Choose which exploration deck to draw from.")
        deck = traits[0]
    if deck not in traits:
        raise ValueError(
            f"This planet has no {deck} trait, so you cannot draw from the {deck} exploration deck."
        )
    new_state = state.clone()
    if extra:
        # A paid extra draw ("you may exhaust this card to draw 1 additional card", PAX Scanlink
        # Drone Network, T-0111): PERSISTENT hooks of the point commit their cost before the draw.
        rules_hooks.run_persistent(
            rules_hooks.POINT_EXPLORATION_EXTRA_DRAW, new_state, ex.player_id,
            {"planet": planet, "extra": True},
        )
    _draw_for(new_state, registry, planet, deck, extra)
    _auto(new_state, registry)  # T-0906: a card with nothing to choose resolves itself
    return new_state


def choose(state: GameState, card_id: str) -> GameState:
    """Distant Suns: gracz wybiera 1 z dobranych kart do rozstrzygnięcia, resztę odrzuca."""
    ex = _exp(state)
    cur = ex.current
    if cur is None or not cur.candidates:
        raise ValueError("There is no choice between exploration cards right now.")
    if card_id not in cur.candidates:
        raise ValueError("Choose 1 of the drawn exploration cards.")
    new_state = state.clone()
    new_cur = _exp(new_state).current
    assert new_cur is not None
    discard_cards(new_state, new_cur.deck, [c for c in new_cur.candidates if c != card_id])
    new_cur.card_id = card_id
    new_cur.candidates = []
    registry = rules_hooks.bound_registry()
    if registry is not None:
        _auto(new_state, registry)  # T-0906: the chosen card may leave nothing to decide
    return new_state


def resolve(
    state: GameState, registry: StaticDataRegistry, option_id: str, param: str | None = None
) -> GameState:
    """Rozstrzyga ujawnioną kartę wybraną opcją; kartę odkłada wg jej rodzaju."""
    ex = _exp(state)
    cur = ex.current
    if cur is None:
        raise ValueError("No exploration card has been revealed.")
    if cur.candidates:
        raise ValueError("Choose which of the drawn exploration cards to resolve first.")
    chosen = next((o for o in options_for(state, registry) if o.id == option_id), None)
    if chosen is None:
        raise ValueError(
            "That choice is not available for this card - pick one of the listed options."
        )
    if not chosen.enabled:
        raise ValueError(chosen.reason or "This option is not available.")
    if chosen.params and param not in {pid for pid, _ in chosen.params}:
        raise ValueError(
            "Choose a value for this option (for example the command token pool), then confirm."
        )

    new_state = state.clone()
    new_ex = _exp(new_state)
    new_cur = new_ex.current
    assert new_cur is not None
    card = _card_def(registry, new_cur.card_id)
    card_position = new_ex.position
    kind = (card.resolution or "").lower()

    if kind == "attach":
        summary = _apply_attach(
            new_state, registry, new_ex, new_cur, card, option_id, param
        )
        fate = "attached"
    elif kind == "fragment":
        relic_fragments.gain(new_state, new_ex.player_id, new_cur.card_id)
        summary = "Placed face-up in the play area."
        fate = "kept"
    elif kind == "token":
        summary, fate = _apply_token(new_state, registry, new_ex, new_cur, card, param)
    else:
        _, handler = _instant_handler(registry, card)
        if handler is not None:
            summary = handler(new_state, new_ex, new_cur, option_id, param)
        elif _replaced(registry, card.id):
            # Uncoded PAX card: inert until its PAX stage ticket (still discarded - no stall).
            summary = _apply_inert(new_state, new_ex, new_cur, option_id, param)
        else:
            summary = _apply_manual(new_state, new_ex, new_cur, option_id, param)
        if new_cur.card_id in new_state.players[new_ex.player_id].frontier_cards:
            fate = "kept"  # Enigmatic Device: leży u gracza, nie na stosie odrzuconych
        else:
            new_state.decks.exploration_discard.setdefault(new_cur.deck, []).append(
                new_cur.card_id
            )
            fate = "discarded"

    outcome = {
        "planet": new_cur.planet,
        "deck": new_cur.deck,
        "cardId": new_cur.card_id,
        "name": card.name,
        "option": option_id,
        "summary": summary,
        "fate": fate,
    }
    new_ex.log.append(outcome)
    # T-0906 attempt 2: the same resolution also lands in the GameState-level outcomes, which
    # survive ``finish`` - ``core/activity`` reads them when the window is already gone in the
    # same commit (a self-resolved card). Public facts only (see ``GameState``).
    new_state.exploration_outcome_seq += 1
    new_state.exploration_outcomes = [
        *new_state.exploration_outcomes[-29:],
        {
            **outcome,
            "seq": new_state.exploration_outcome_seq,
            "player": new_ex.player_id,
            "position": new_ex.position,
        },
    ]
    new_ex.current = None
    _next_frontier(new_state, new_ex)
    if new_cur.planet:
        # „Po zbadaniu planety” (hooki frakcji/kart); frontier nie ma planety, więc nie emituje.
        explored = {"player": new_ex.player_id, "planet": new_cur.planet, "deck": new_cur.deck,
                    "card": new_cur.card_id}
        if new_state.production_grant is not None and state.production_grant is None:
            # Karta otworzyła produkcję (Freelancers): eksploracja trwa do jej końca (F_naaz_rokha
            # pre-fab-arcologies 1) - zdarzenie po ``after_grant``.
            new_ex.deferred_explored = [*new_ex.deferred_explored, explored]
        else:
            _fire_explored(new_state, explored)
    if (
        kind == "attach"
        and card.attachment_id == "dmz"
        and card_position in new_state.systems
    ):
        # C_exploration_cards: siły zawrócone na orbitę bez miejsca -> usunięcie nadwyżki.
        from src.core import capacity  # lokalnie: capacity jest wyżej w zależnościach

        new_state = capacity.open_capacity_check(new_state, registry, card_position)
    # The next card is NOT revealed here: what this one opened ("after you explore" offers, the
    # excess removal, a reaction pause) comes first, and ``step_settle`` goes on after it.
    _finish_when_empty(new_state)
    return new_state


FRONTIER_ORDER_DECISION = "frontier_order"


def needs_frontier_order(state: GameState, player_id: str | None = None) -> bool:
    """Whether the waiting frontier tokens need the player's pick on the map: two or more, or
    the single last token of a person (T-0929). The ONE condition for both the decision
    (``_next_frontier``) and its hook (``hooks/explores.frontier_order``)."""
    ex = state.exploration
    if ex is None or ex.current is not None:
        return False
    if player_id is not None and ex.player_id != player_id:
        return False
    waiting = [
        p for p in ex.frontier_queue
        if (s := state.systems.get(p)) is not None and s.frontier_token
    ]
    return len(waiting) > 1 or (len(waiting) == 1 and human_explorer(state))


def _next_frontier(state: GameState, ex: ExplorationState) -> None:
    """Prepares the next queued frontier token (Multiverse Shift, RULES.md 62.20) - MUTATES
    ``state``.

    Tokens that left meanwhile (an earlier card removed them) are skipped. The PLAYER picks the
    next one on the map (R_exploration rules-reference/2.4: they choose the order) - a mandatory
    ``COMPONENT_DECISION`` (``hooks/explores.frontier_order``). A person also picks the last
    token on the map (T-0929); a bot seat opens the last token by itself (``draws_itself``)."""
    if ex.current is not None:
        return
    ex.frontier_queue = [
        p for p in ex.frontier_queue
        if (s := state.systems.get(p)) is not None and s.frontier_token
    ]
    if needs_frontier_order(state):
        triggers.fire(
            state, GameEvent.COMPONENT_DECISION, Moment.AFTER, subject=ex.player_id,
            ctx={"player": ex.player_id, "decision": FRONTIER_ORDER_DECISION},
        )


def queue_frontiers(
    state: GameState, registry: StaticDataRegistry, player_id: str, positions: list[str]
) -> None:
    """Explores several frontier tokens one after another (MUTATES ``state``): every token
    waits for the player's choice of order (picked on the map); a bot seat opens the last one
    by itself (``_auto``).

    A token may wait: while something else is open or owed (``_nothing_owed``) it stays in
    ``frontier_queue`` with its token on the map, and ``step_settle`` opens it later."""
    if not positions:
        return
    if state.exploration is None:
        state.exploration = ExplorationState(player_id=player_id, position=positions[0])
    ex = state.exploration
    ex.frontier_queue = [*ex.frontier_queue, *(p for p in positions if p not in ex.frontier_queue)]
    _next_frontier(state, ex)
    _auto(state, registry)


def explore_next_frontier(state: GameState, registry: StaticDataRegistry, position: str) -> None:
    """Explores the queued frontier token at ``position`` now (MUTATES ``state``).

    Raises:
        ValueError: The token is not waiting in this exploration, or a card is still revealed.
    """
    ex = _exp(state)
    if ex.current is not None:
        raise ValueError("Resolve the revealed exploration card first.")
    if position not in ex.frontier_queue:
        raise ValueError("Choose a system whose frontier token waits to be explored.")
    _open_frontier(state, registry, position)
    _auto(state, registry)  # T-0906: same no-choice resolution as a planet card


def _open_frontier(state: GameState, registry: StaticDataRegistry, position: str) -> None:
    ex = _exp(state)
    ex.frontier_queue = [p for p in ex.frontier_queue if p != position]
    system = state.systems.get(position)
    if system is None or not system.frontier_token:
        return  # the token left while its exploration waited
    ex.position = position
    exploration_frontier.start_frontier(state, registry, ex.player_id, position)


def _fire_explored(state: GameState, explored: dict[str, str]) -> None:
    triggers.fire(
        state, GameEvent.PLANET_EXPLORED, Moment.AFTER, subject=explored["player"], ctx=explored
    )


def ready_to_resume(state: GameState, registry: StaticDataRegistry) -> bool:
    """Whether a waiting exploration goes on by itself now (T-0906, T-0929): its last card is
    resolved, or nothing else is owed (``_nothing_owed``) and the revealed card has nothing to
    choose or the next one has no choice before it.

    A person's exploration never draws the next card by itself and never closes by itself here:
    only a revealed card with nothing to choose still resolves. A bot seat keeps the full
    automatic flow.
    """
    ex = state.exploration
    if ex is None:
        return False
    if ex.player_id not in state.players:
        return True  # closes in ``_auto`` without drawing or gaining anything
    if ex.current is None and not ex.queue and not ex.frontier_queue:
        if human_explorer(state):
            return False
        return state.production_grant is None  # just ends (``_finish_when_empty``)
    if human_explorer(state):
        if not _nothing_owed(state):
            return False
        if _only_option(state, registry) is not None:
            return True
        # Nothing revealed but frontier tokens wait: the next order decision opens on the map.
        return ex.current is None and not ex.queue and bool(ex.frontier_queue)
    return _nothing_owed(state) and (
        _only_option(state, registry) is not None or draws_itself(state, registry)
    )


def resume(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Continue an exploration that is ``ready_to_resume`` (new state). The one caller is
    ``step_settle``, after the rules of every step."""
    new_state = state.clone()
    _auto(new_state, registry)
    return new_state


def after_grant(state: GameState) -> None:
    """A card-granted production ended: the deferred "planet explored" events (MUTATES ``state``).

    Called by ``production`` (produced or skipped) once the grant is gone. The next card
    is not drawn here but by ``resume``, after the limits and offers of the production."""
    ex = state.exploration
    if ex is None or not ex.deferred_explored or state.production_grant is not None:
        return
    waiting = list(ex.deferred_explored)
    ex.deferred_explored = []
    for explored in waiting:
        _fire_explored(state, explored)


def finish(state: GameState) -> GameState:
    """Zamyka okno eksploracji (dozwolone dopiero, gdy wszystko rozstrzygnięto)."""
    ex = _exp(state)
    _require_no_grant(state)
    if ex.current is not None or ex.queue or ex.frontier_queue:
        raise ValueError("Finish exploring every planet first.")
    new_state = state.clone()
    registry = rules_hooks.bound_registry()
    for planet in list(_exp(new_state).pending_gain):  # never explored (no card): still gained
        if registry is not None:
            _gain_pending(new_state, registry, planet)
    new_state.exploration = None
    return new_state


def attach_to_planet(state: GameState, planet: str, card_id: str) -> None:
    """Attaches a card (exploration card, the Nano-Forge relic, the Terraform note, the
    Geoform hero) to a planet - mutates ``state``.

    The card stays with the planet regardless of a change of control (R_attach); values come
    from ``planet_stats`` reading the attachment with the same id. A space station is not a
    planet, so it accepts no attachments (R_space_stations notes/10).

    Raises:
        ValueError: The planet is a space station.
    """
    registry = rules_hooks.bound_registry()
    from src.core import planet_stats  # local: planet_stats is a leaf, no cycle

    if registry is not None and planet_stats.is_space_station(registry, planet):
        raise ValueError(f"{planet} is a space station and cannot have attachments.")
    state.planet_attachments.setdefault(planet, []).append(card_id)


def purge_cards(state: GameState, card_ids: list[str]) -> None:
    """Purge kart na wspólny stos (nie wracają do talii) - jedyne miejsce dopisu poza relikami."""
    state.decks.purged = [*state.decks.purged, *card_ids]


def purge_attachment(state: GameState, planet: str, card_id: str) -> None:
    """Purge JEDNEGO attachmentu planety (np. Nano-Forge przez Neuraloop) - mutuje ``state``.

    Raises:
        ValueError: Planeta nie ma tego attachmentu.
    """
    cards = state.planet_attachments.get(planet, [])
    if card_id not in cards:
        raise ValueError(f"{planet} has no attachment {card_id}.")
    cards.remove(card_id)
    if not cards:
        state.planet_attachments.pop(planet, None)
    state.decks.purged.append(card_id)


def purge_planet_attachments(state: GameState, planet: str) -> list[str]:
    """Purge wszystkich attachmentów planety (Stellar Converter) - mutuje ``state``.

    Returns:
        Id purge'owanych kart (idą na wspólny ``DecksState.purged``, nie wracają do talii).
    """
    cards = state.planet_attachments.pop(planet, [])
    state.decks.purged.extend(cards)
    return cards

# Obsługa żetonu frontier rejestruje swoje karty natychmiastowe (import na końcu - bez cyklu).
from src.core import exploration_frontier  # noqa: E402,F401
