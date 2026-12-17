"""Katalog akcji bota B9: komponenty, których używa człowiek (relics, leaders, notes, techs...).

Każda akcja woła DOKŁADNIE tę funkcję ``core/`` i tę samą kontrolę aktora, co odpowiadający
endpoint (``api/routers/{relics,frontier_cards,faction_components,promissory,technology,
thunders_edge,stations,capture,battle,tactical}``). Mapa HTTP: ``api/bot_http``; zgodność
katalog ↔ HTTP sprawdza fuzzer (``tests/engine``).

Zakres (RULES.md 61.1-61.3, 50, 59, 57, 23, 61.5):
relikty i fragmenty, karty frontier, komponenty frakcji (liderzy, zdolności, przełom, jednostki
z „ACTION:” i oknem użycia), promissory notes, technologie („ACTION:” i zdolności poza akcją),
legendarne planety, stacje kosmiczne, przechwycone jednostki, ekspedycje Thunder's Edge
(plaster, położenie Thunder's Edge, ingress The Fracture) oraz kości reliktów w walce.

Zasada: tylko komponenty z ``implemented=True`` (akcja bez efektu w silniku spaliłaby turę bota).
Wszystkie modele są opcjonalne tam, gdzie trasa ma wartości domyślne - brak pola = zachowanie
dzisiejsze.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.core import (
    battle,
    battle_rerolls,
    capture,
    economy,
    expeditions,
    faction_components,
    fracture,
    frontier_cards,
    promissory_play,
    relic_actions,
    relic_cards,
    relic_forge,
    technology_abilities,
)
from src.core.component_action import play_component_action
from src.core.game_state import GameState
from src.engine.action_base import (
    ActionBase,
    Apply,
    EngineContext,
    Guard,
    claimed,
)

# --- Modele ------------------------------------------------------------------------------------


class RelicPlay(ActionBase):
    """Zagranie „ACTION:” reliktu (``/relic/play``); relikt zostaje u gracza (RULES.md 59)."""

    kind: Literal["relic_play"] = "relic_play"
    relic_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class RelicUse(ActionBase):
    """Use an "at any time" relic (``/relic/use``; PAX Lightrail Ordnance) - no turn spent."""

    kind: Literal["relic_use"] = "relic_use"
    relic_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class RelicForge(ActionBase):
    """Połączenie fragmentów w relikt (``/relic/forge``, RULES.md 59.7)."""

    kind: Literal["relic_forge"] = "relic_forge"
    fragments: tuple[str, ...]


class FrontierCardPlay(ActionBase):
    """Zagranie „ACTION:” karty frontier z ręki (``/frontier-card/play``)."""

    kind: Literal["frontier_card_play"] = "frontier_card_play"
    card_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class FactionComponentPlay(ActionBase):
    """Lider / zdolność / przełom / jednostka (``/faction-component/play``, RULES 61.3)."""

    kind: Literal["faction_component_play"] = "faction_component_play"
    component_kind: str  # "leader" | "ability" | "breakthrough" | "technology" | "unit"
    component_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class PromissoryPlay(ActionBase):
    """Zagranie promissory note z ręki (``/promissory/play``, RULES.md 61.2)."""

    kind: Literal["promissory_play"] = "promissory_play"
    note_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class TechnologyAbility(ActionBase):
    """Zdolność technologii poza akcją (``/technology/ability``, RULES 57 - Psychoarchaeology)."""

    kind: Literal["technology_ability"] = "technology_ability"
    tech_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class ComponentAction(ActionBase):
    """Akcja komponentu tury z prawdziwym id: „ACTION:” technologii / legendarnej planety.

    Trasa ``/tactical/component-action``; ``component_id`` steruje efektem (technologia albo
    ``planet:<id>``), a wybory gracza idą w ``params`` (RULES.md 31.8).
    """

    kind: Literal["component_action"] = "component_action"
    component_id: str
    params: dict[str, Any] = Field(default_factory=dict)


class StationConvert(ActionBase):
    """Wyczerpanie stacji: wszystkie commodity gracza -> trade goods (R_space_stations 6)."""

    kind: Literal["station_convert"] = "station_convert"
    station: str


class ExpeditionPerform(ActionBase):
    """Wykonanie ekspedycji na koniec tury (``/expeditions/perform``, RULES.md 50)."""

    kind: Literal["expedition_perform"] = "expedition_perform"
    slice: str
    planets: tuple[str, ...] = ()
    trade_goods: int = 0
    action_cards: tuple[str, ...] = ()
    secret: str | None = None
    tech_planet: str | None = None
    commodities_as_trade_goods: bool = False


class ThundersEdgePlace(ActionBase):
    """Położenie Thunder's Edge: system + (przy remisie) gracz stawiający piechotę."""

    kind: Literal["thunders_edge_place"] = "thunders_edge_place"
    position: str
    infantry_player_id: str | None = None


class FractureIngress(ActionBase):
    """Położenie żetonu ingress The Fracture (kolor + system, R_fracture)."""

    kind: Literal["fracture_ingress"] = "fracture_ingress"
    color: str
    position: str


class CaptureReturnOwn(ActionBase):
    """Zwrot WŁASNYCH przechwyconych jednostek do rezerwy (``/capture/return-own``)."""

    kind: Literal["capture_return_own"] = "capture_return_own"
    base_type: str
    count: int = 1


class AfbExtraDice(ActionBase):
    """Przypisanie dodatkowych kości AFB przed rzutem (RULES.md 62.11)."""

    kind: Literal["afb_extra_dice"] = "afb_extra_dice"
    picks: dict[str, str] = Field(default_factory=dict)


class RelicRerollPick(BaseModel):
    """Wybrane kości jednego wpisu rzutu do przerzutu reliktem."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    entry: int
    dice: tuple[int, ...]


class RelicReroll(ActionBase):
    """Przerzut kości z +1 (Crown of Thalnos) - ``/tactical/battle/relic-reroll``."""

    kind: Literal["relic_reroll"] = "relic_reroll"
    picks: tuple[RelicRerollPick, ...]


class RelicAdjust(ActionBase):
    """Zmiana wyniku jednej kości o ±1 (Heart of Ixth) - ``/tactical/battle/relic-adjust``."""

    kind: Literal["relic_adjust"] = "relic_adjust"
    target: str
    entry: int
    die: int
    delta: int



# --- Zastosowanie: te same funkcje core/ i ta sama kontrola aktora co routery ------------------


def _play_relic(s: GameState, c: EngineContext, a: RelicPlay) -> GameState:
    new_state, _implemented = relic_cards.play_relic(
        s, c.registry, a.player_id, a.relic_id, dict(a.params), actor_id=a.player_id
    )
    return new_state


def _use_relic(s: GameState, c: EngineContext, a: RelicUse) -> GameState:
    # Same path as the route: actor check (the ``claimed`` guard), then the effect on a clone.
    new_state = s.clone()
    implemented = relic_actions.run_any_time_effect(
        new_state, c.registry, a.player_id, a.relic_id, dict(a.params)
    )
    if not implemented:
        raise ValueError("That relic has no 'at any time' ability in this game.")
    return new_state


def _forge(s: GameState, c: EngineContext, a: RelicForge) -> GameState:
    return relic_forge.forge(
        s, c.registry, a.player_id, list(a.fragments), actor_id=a.player_id
    )


def _play_frontier(s: GameState, c: EngineContext, a: FrontierCardPlay) -> GameState:
    new_state, _implemented = frontier_cards.play_frontier_card(
        s, c.registry, a.player_id, a.card_id, dict(a.params), actor_id=a.player_id
    )
    return new_state


def _play_faction_component(
    s: GameState, c: EngineContext, a: FactionComponentPlay
) -> GameState:
    new_state, _implemented = faction_components.play(
        s, c.registry, a.player_id, a.component_kind, a.component_id, dict(a.params),
        actor_id=a.player_id,
    )
    return new_state


def _play_promissory(s: GameState, c: EngineContext, a: PromissoryPlay) -> GameState:
    new_state, _implemented = promissory_play.play(
        s, c.registry, a.player_id, a.note_id, dict(a.params), actor_id=a.player_id
    )
    return new_state


def _use_technology(s: GameState, c: EngineContext, a: TechnologyAbility) -> GameState:
    return technology_abilities.use_free_ability(
        s, c.registry, a.player_id, a.tech_id, dict(a.params)
    )


def _run_component_action(s: GameState, c: EngineContext, a: ComponentAction) -> GameState:
    return play_component_action(
        s, a.player_id, a.component_id, params=dict(a.params)
    )


def _convert_station(s: GameState, c: EngineContext, a: StationConvert) -> GameState:
    # Router pracuje na klonie i zwraca go po konwersji (economy mutuje ``state``).
    new_state = s.clone()
    economy.convert_station_commodities(new_state, c.registry, a.player_id, a.station)
    return new_state


def _perform_expedition(s: GameState, c: EngineContext, a: ExpeditionPerform) -> GameState:
    pay = expeditions.ExpeditionPayment(
        planets=list(a.planets),
        trade_goods=a.trade_goods,
        action_cards=list(a.action_cards),
        secret=a.secret,
        tech_planet=a.tech_planet,
    )
    return expeditions.perform_expedition(s, c.registry, c.grid, a.player_id, a.slice, pay)


def _place_thunders_edge(s: GameState, c: EngineContext, a: ThundersEdgePlace) -> GameState:
    return expeditions.place_thunders_edge(
        s, c.registry, c.grid, a.player_id, a.position, a.infantry_player_id
    )


def _place_ingress(s: GameState, c: EngineContext, a: FractureIngress) -> GameState:
    return fracture.choose_ingress(
        s, c.registry, c.grid, a.player_id, a.color, a.position
    )


def _return_own(s: GameState, c: EngineContext, a: CaptureReturnOwn) -> GameState:
    return capture.return_own(s, a.player_id, a.base_type, a.count)


def _afb_extra_dice(s: GameState, c: EngineContext, a: AfbExtraDice) -> GameState:
    return battle.set_afb_picks(
        s, c.grid, c.registry, a.player_id, dict(a.picks)
    )


def _relic_reroll(s: GameState, c: EngineContext, a: RelicReroll) -> GameState:
    return battle_rerolls.reroll_with_relic(
        s, c.grid, c.registry, a.player_id,
        {pick.entry: list(pick.dice) for pick in a.picks},
    )


def _relic_adjust(s: GameState, c: EngineContext, a: RelicAdjust) -> GameState:
    return battle_rerolls.adjust_die_with_relic(
        s, c.grid, c.registry, a.player_id,
        target=a.target, entry_index=a.entry, die_index=a.die, delta=a.delta,
    )


HANDLERS: dict[str, tuple[Guard | None, Apply]] = {
    # Routery tych tras tylko uzgadniają aktora z treścią (``merge_claimed``); tożsamość
    # decydenta waliduje core (``component_action`` / właściciel komponentu).
    "relic_play": (None, _play_relic),
    "relic_use": (claimed("Use a relic"), _use_relic),
    "relic_forge": (None, _forge),
    "frontier_card_play": (None, _play_frontier),
    "faction_component_play": (None, _play_faction_component),
    "promissory_play": (None, _play_promissory),
    "technology_ability": (None, _use_technology),
    # ``/tactical/component-action`` sprawdza tylko zgodność aktora z ``player_id`` (bez tury:
    # tę waliduje ``core.component_action``), więc guard katalogu nie dokłada warunku.
    "component_action": (None, _run_component_action),
    "station_convert": (claimed("Exhaust a space station"), _convert_station),
    "expedition_perform": (None, _perform_expedition),
    "thunders_edge_place": (None, _place_thunders_edge),
    "fracture_ingress": (None, _place_ingress),
    "capture_return_own": (claimed("Return captured units"), _return_own),
    "afb_extra_dice": (claimed("Assign extra dice"), _afb_extra_dice),
    "relic_reroll": (claimed("Relic reroll"), _relic_reroll),
    "relic_adjust": (claimed("Relic die change"), _relic_adjust),
}

KINDS: frozenset[str] = frozenset(HANDLERS)
"""Rodzaje akcji tego modułu (``actions`` dokłada je do unii i do ``_HANDLERS``)."""
