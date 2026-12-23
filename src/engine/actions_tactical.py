"""Katalog akcji bota B5: akcja taktyczna, walka, Space Cannon, inwazja, eksploracja, karty akcji.

Każda akcja woła DOKŁADNIE tę funkcję ``core/`` i tę samą kontrolę aktora, co odpowiadający
endpoint (``api/routers/tactical|battle|space_cannon|capacity|invasion|exploration|action_cards``).
Mapa HTTP: ``api/bot_http``; zgodność katalog ↔ HTTP sprawdza fuzzer (``tests/engine``).
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.core import (
    action_cards,
    battle,
    capacity,
    exploration,
    invasion,
    movement,
    production,
    space_cannon,
    spend_scope,
    tactical,
)
from src.core import actor as actor_rules
from src.core.game_state import GameState
from src.engine.action_base import (
    ActionBase,
    Apply,
    EngineContext,
    Guard,
    checked,
    claimed,
)

# --- Akcja taktyczna (RULES.md 31-33) --------------------------------------------------------


class TacticalActivate(ActionBase):
    kind: Literal["tactical_activate"] = "tactical_activate"
    position: str


class _Item(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CargoItem(_Item):
    """Ładunek ruchu: typ, liczba i strefa w systemie źródłowym (``space`` albo planeta)."""

    base_type: str
    count: int
    from_zone: str = "space"
    # Ile z tych jednostek jest galvanized - wybór właściciela (RULES.md 62.27).
    galvanized: int | None = None


class TacticalMove(ActionBase):
    kind: Literal["tactical_move"] = "tactical_move"
    from_position: str
    ships: dict[str, int]
    cargo: tuple[CargoItem, ...] = ()
    # Opcjonalne premie +1 do ruchu, które przyjmuje ``POST /tactical/move`` (RULES 32, 62.2):
    # bez pól = dzisiejszy ruch (najkrótsza legalna trasa, bez premii).
    gravity_drive: bool = False
    tempesta: bool = False
    imperator: bool = False
    route: tuple[str, ...] | None = None
    ion_storm_token: bool | None = None


class TacticalNext(ActionBase):
    kind: Literal["tactical_next"] = "tactical_next"


class ProduceItem(_Item):
    """Pozycja produkcji: typ, liczba sztuk i strefa (``space`` albo planeta)."""

    base_type: str
    count: int
    zone: str
    # Empty reinforcement pool (R_component_limitations): the board units this order takes,
    # ``"<position>|<zone>"`` from ``core.board_reinforcements``.
    sources: tuple[str, ...] = ()


class TacticalProduce(ActionBase):
    """Produkcja z płatnością (``spend`` pominięty — jak przycisk „Auto”)."""

    kind: Literal["tactical_produce"] = "tactical_produce"
    orders: tuple[ProduceItem, ...]
    # Jawna płatność (``/tactical/produce``): planety do wyczerpania + TG; brak = automatyczna.
    spend_planets: tuple[str, ...] = ()
    spend_trade_goods: int = 0
    commodities_as_trade_goods: bool = False


class CapacityResolve(ActionBase):
    kind: Literal["capacity_resolve"] = "capacity_resolve"
    remove: dict[str, int] = Field(default_factory=dict)


# --- Walka (RULES.md 39) ---------------------------------------------------------------------


class BattleStart(ActionBase):
    kind: Literal["battle_start"] = "battle_start"
    planet: str | None = None


class BattleAfb(ActionBase):
    kind: Literal["battle_afb"] = "battle_afb"


class BattleRoll(ActionBase):
    kind: Literal["battle_roll"] = "battle_roll"


class BattleClose(ActionBase):
    kind: Literal["battle_close"] = "battle_close"


class BattleAnnounceRetreat(ActionBase):
    kind: Literal["battle_announce_retreat"] = "battle_announce_retreat"
    announce: bool = False


class RetreatCargoItem(_Item):
    """Cargo declared for a retreat: type, count, source zone and galvanized count."""

    base_type: str
    count: int
    from_zone: str = "space"
    galvanized: int | None = None


class BattleRetreat(ActionBase):
    kind: Literal["battle_retreat"] = "battle_retreat"
    destination: str
    # None = no cargo choice; the bot's generator always sends the engine's default explicitly
    # when the route requires the decision.
    cargo: tuple[RetreatCargoItem, ...] | None = None
    token_pool: str | None = None
    # The Ion Storm wormhole choice (``POST /tactical/battle/retreat``): both values are
    # offered when the destination goes through a storm system with its own wormhole.
    ion_storm_token: bool | None = None


# --- Space Cannon Offense (RULES.md 38) ------------------------------------------------------


class SpaceCannonFire(ActionBase):
    kind: Literal["space_cannon_fire"] = "space_cannon_fire"
    target: str | None = None
    # Opcjonalne dodatkowe kości (Plasma Scoring) i Graviton Laser System - trasa je przyjmuje.
    exhaust_gls: bool = False
    plasma_unit: str | None = None
    extra_picks: dict[str, str] = Field(default_factory=dict)


class SpaceCannonPass(ActionBase):
    kind: Literal["space_cannon_pass"] = "space_cannon_pass"


class SpaceCannonAssign(ActionBase):
    kind: Literal["space_cannon_assign"] = "space_cannon_assign"
    # Whose units take the hits; ``None`` = the actor's own seat (the pending target). Neutral
    # units have no owner - their group is ``"neutral"`` and the SPEAKER sends the action, so the
    # target must be nameable (R_neutral_units notes/10.1, T-0028).
    target: str | None = None
    sustain: dict[str, int] = Field(default_factory=dict)
    destroy: dict[str, int] = Field(default_factory=dict)
    destroy_damaged: dict[str, int] = Field(default_factory=dict)


# --- Inwazja (RULES.md 40) -------------------------------------------------------------------


class InvasionBegin(ActionBase):
    kind: Literal["invasion_begin"] = "invasion_begin"


class InvasionBombard(ActionBase):
    kind: Literal["invasion_bombard"] = "invasion_bombard"
    # (base_type, planeta, liczba, gracz-cel) - każda jednostka z Bombardment musi dostać
    # planetę; ``None`` = jedyny obrońca, w koegzystencji (kilku obrońców) cel jest obowiązkowy
    # (R_coexistence 11, ``invasion.BombardAssignment``).
    assignments: tuple[tuple[str, str, int, str | None], ...]
    # Opcjonalne dodatkowe kości (Plasma Scoring i podobne) - trasa przyjmuje oba pola.
    plasma_unit: str | None = None
    extra_dice: dict[str, str] = Field(default_factory=dict)


class InvasionBombardAssign(ActionBase):
    kind: Literal["invasion_bombard_assign"] = "invasion_bombard_assign"
    # Whose units take the hits; ``None`` = the actor's own group. Neutral ground forces have no
    # owner - their group is ``"neutral"`` and the SPEAKER sends the action (R_neutral_units
    # notes/10.1), so the target must be nameable (T-0040).
    target: str | None = None
    planet: str
    sustain: dict[str, int] = Field(default_factory=dict)
    destroy: dict[str, int] = Field(default_factory=dict)
    destroy_damaged: dict[str, int] = Field(default_factory=dict)


class InvasionCommit(ActionBase):
    kind: Literal["invasion_commit"] = "invasion_commit"
    commits: dict[str, dict[str, int]]


class InvasionCustodians(ActionBase):
    kind: Literal["invasion_custodians"] = "invasion_custodians"
    planets: tuple[str, ...]
    trade_goods: int = 0


class InvasionDefenseFire(ActionBase):
    kind: Literal["invasion_defense_fire"] = "invasion_defense_fire"
    planet: str
    # Opcjonalne dodatkowe kości Space Cannon (Plasma Scoring) - trasa je przyjmuje.
    plasma_unit: str | None = None
    extra_dice: dict[str, str] = Field(default_factory=dict)


class InvasionDefensePass(ActionBase):
    kind: Literal["invasion_defense_pass"] = "invasion_defense_pass"
    planet: str


class InvasionDefenseAssign(ActionBase):
    kind: Literal["invasion_defense_assign"] = "invasion_defense_assign"
    planet: str
    sustain: dict[str, int] = Field(default_factory=dict)
    destroy: dict[str, int] = Field(default_factory=dict)
    destroy_damaged: dict[str, int] = Field(default_factory=dict)


class InvasionNext(ActionBase):
    kind: Literal["invasion_next"] = "invasion_next"


# --- Eksploracja (RULES.md 46) ---------------------------------------------------------------


class ExplorationDraw(ActionBase):
    kind: Literal["exploration_draw"] = "exploration_draw"
    planet: str
    deck: str | None = None
    extra: bool = False  # Distant Suns: dodatkowa karta


class ExplorationChoose(ActionBase):
    """Distant Suns: karta wybrana do rozstrzygnięcia spośród dobranych."""

    kind: Literal["exploration_choose"] = "exploration_choose"
    card: str


class ExplorationResolve(ActionBase):
    kind: Literal["exploration_resolve"] = "exploration_resolve"
    option: str
    param: str | None = None


class ExplorationFinish(ActionBase):
    kind: Literal["exploration_finish"] = "exploration_finish"


# --- Karty akcji (RULES.md 53) ---------------------------------------------------------------


class ActionCardPlay(ActionBase):
    kind: Literal["action_card_play"] = "action_card_play"
    card_id: str
    params: dict[str, Any] = Field(default_factory=dict)


TacticalAction = Annotated[
    TacticalActivate
    | TacticalMove
    | TacticalNext
    | TacticalProduce
    | CapacityResolve
    | BattleStart
    | BattleAfb
    | BattleRoll
    | BattleClose
    | BattleAnnounceRetreat
    | BattleRetreat
    | SpaceCannonFire
    | SpaceCannonPass
    | SpaceCannonAssign
    | InvasionBegin
    | InvasionBombard
    | InvasionBombardAssign
    | InvasionCommit
    | InvasionCustodians
    | InvasionDefenseFire
    | InvasionDefensePass
    | InvasionDefenseAssign
    | InvasionNext
    | ExplorationDraw
    | ExplorationChoose
    | ExplorationResolve
    | ExplorationFinish
    | ActionCardPlay,
    Field(discriminator="kind"),
]


# --- Zastosowanie ----------------------------------------------------------------------------


def _move(s: GameState, c: EngineContext, a: TacticalMove) -> GameState:
    cargo = [
        movement.CargoPickup(
            base_type=i.base_type, count=i.count, from_zone=i.from_zone,
            galvanized=i.galvanized,
        )
        for i in a.cargo
        if i.count > 0
    ]
    return movement.move_fleet(
        s, c.grid, c.registry, a.from_position, dict(a.ships), cargo, a.player_id,
        gravity_drive=a.gravity_drive, tempesta=a.tempesta, imperator=a.imperator,
        route=list(a.route) if a.route is not None else None,
        ion_storm_token=a.ion_storm_token,
    )


def _produce(s: GameState, c: EngineContext, a: TacticalProduce) -> GameState:
    orders = [
        production.ProductionOrder(
            base_type=o.base_type, count=o.count, zone=o.zone, sources=tuple(o.sources)
        )
        for o in a.orders
    ]
    spend = (
        production.Spend(planets=a.spend_planets, trade_goods=a.spend_trade_goods)
        if a.spend_planets or a.spend_trade_goods
        else None
    )
    with spend_scope.commodities_as_trade_goods(a.player_id, a.commodities_as_trade_goods):
        return production.produce(s, c.grid, c.registry, a.player_id, orders, spend)


def _activate(s: GameState, c: EngineContext, a: TacticalActivate) -> GameState:
    return tactical.activate_system(s, c.grid, a.position)


def _sc_fire(s: GameState, c: EngineContext, a: SpaceCannonFire) -> GameState:
    return space_cannon.fire_offense(
        s, c.grid, c.registry, a.player_id, a.target,
        exhaust_gls=a.exhaust_gls, plasma_unit=a.plasma_unit,
        extra_picks=dict(a.extra_picks) or None,
    )


def _sc_assign(s: GameState, c: EngineContext, a: SpaceCannonAssign) -> GameState:
    # The hits belong to the pending target; the actor may be the speaker deciding for neutral
    # units (``decider``), which core checks against ``neutral.decision_maker`` (T-0028).
    return space_cannon.assign_hits(
        s, a.target or a.player_id, dict(a.destroy), sustain=dict(a.sustain),
        destroy_damaged=dict(a.destroy_damaged), registry=c.registry, decider=a.player_id,
    )


def _bombard(s: GameState, c: EngineContext, a: InvasionBombard) -> GameState:
    return invasion.bombard(
        s, c.grid, c.registry,
        [
            invasion.BombardAssignment(bt, planet, n, target)
            for bt, planet, n, target in a.assignments
        ],
        a.plasma_unit, dict(a.extra_dice) or None,
    )


def _bombard_assign(s: GameState, c: EngineContext, a: InvasionBombardAssign) -> GameState:
    # The hits belong to ``target`` (the neutral group when the speaker decides for it); core
    # checks the decider against ``neutral.decision_maker`` (T-0040).
    return invasion.assign_bombard_hits(
        s, c.grid, c.registry, a.planet, a.target or a.player_id, sustain=dict(a.sustain),
        destroy=dict(a.destroy), destroy_damaged=dict(a.destroy_damaged), decider=a.player_id,
    )


def _defense_assign(s: GameState, c: EngineContext, a: InvasionDefenseAssign) -> GameState:
    return invasion.assign_defense_hits(
        s, c.grid, c.registry, a.planet, sustain=dict(a.sustain), destroy=dict(a.destroy),
        destroy_damaged=dict(a.destroy_damaged),
    )


def _defense_fire(s: GameState, c: EngineContext, a: InvasionDefenseFire) -> GameState:
    return invasion.defense_fire(
        s, c.grid, c.registry, a.planet, a.plasma_unit, dict(a.extra_dice) or None
    )


def _play_card(s: GameState, c: EngineContext, a: ActionCardPlay) -> GameState:
    new_state, _implemented = action_cards.play_action_card(
        s, c.registry, a.player_id, a.card_id, dict(a.params), actor_id=a.player_id, now=c.now
    )
    return new_state


_TURN = actor_rules.turn_player
_SIDES = actor_rules.combat_sides
_ATTACKER = actor_rules.invasion_attacker
_PARTIES = actor_rules.invasion_parties
_EXPLORER = actor_rules.exploring_player

HANDLERS: dict[str, tuple[Guard | None, Apply]] = {
    "tactical_activate": (checked(_TURN, "Activate system"), _activate),
    "tactical_move": (claimed("Move ships"), _move),
    "tactical_next": (
        checked(_TURN, "Next tactical step"),
        lambda s, c, a: tactical.advance_guided(s, c.grid, c.registry)[0],
    ),
    "tactical_produce": (claimed("Produce"), _produce),
    "capacity_resolve": (
        claimed("Resolve capacity"),
        lambda s, c, a: capacity.resolve_capacity(s, c.registry, a.player_id, dict(a.remove)),
    ),
    "battle_start": (
        checked(_TURN, "Start combat"),
        lambda s, c, a: battle.start_combat(s, c.grid, c.registry, a.planet),
    ),
    "battle_afb": (
        checked(_SIDES, "Anti-Fighter Barrage"),
        lambda s, c, a: battle.resolve_afb(s, c.grid, c.registry),
    ),
    "battle_roll": (
        checked(_SIDES, "Combat roll"),
        lambda s, c, a: battle.roll_round(s, c.grid, c.registry, a.player_id),
    ),
    "battle_close": (checked(_SIDES, "Close combat"), lambda s, c, a: battle.close_combat(s)),
    "battle_announce_retreat": (
        claimed("Announce retreat"),
        lambda s, c, a: battle.announce_retreat(s, c.grid, a.player_id, announce=a.announce),
    ),
    "battle_retreat": (
        claimed("Retreat"),
        lambda s, c, a: battle.retreat_from_combat(
            s, c.grid, c.registry, a.player_id, a.destination,
            cargo=(
                [
                    movement.CargoPickup(
                        base_type=item.base_type, count=item.count,
                        from_zone=item.from_zone, galvanized=item.galvanized,
                    )
                    for item in a.cargo
                ]
                if a.cargo is not None
                else None
            ),
            token_pool=a.token_pool,
            ion_storm_token=a.ion_storm_token,
        ),
    ),
    "space_cannon_fire": (claimed("Space Cannon fire"), _sc_fire),
    "space_cannon_pass": (
        claimed("Space Cannon pass"),
        lambda s, c, a: space_cannon.pass_offense(s, a.player_id),
    ),
    "space_cannon_assign": (claimed("Assign Space Cannon hits"), _sc_assign),
    "invasion_begin": (
        checked(_ATTACKER, "Begin invasion"),
        lambda s, c, a: _begin_invasion(s, c),
    ),
    "invasion_bombard": (checked(_ATTACKER, "Bombardment"), _bombard),
    "invasion_bombard_assign": (claimed("Assign bombardment hits"), _bombard_assign),
    "invasion_commit": (
        checked(_ATTACKER, "Commit ground forces"),
        lambda s, c, a: invasion.commit_ground_forces(
            s, c.registry, {p: dict(u) for p, u in a.commits.items()}
        ),
    ),
    "invasion_custodians": (
        checked(_ATTACKER, "Remove Custodians"),
        lambda s, c, a: invasion.claim_custodians(
            s, c.registry, list(a.planets), a.trade_goods
        ),
    ),
    "invasion_defense_fire": (checked(_PARTIES, "Space Cannon Defense"), _defense_fire),
    "invasion_defense_pass": (
        checked(_PARTIES, "Space Cannon Defense"),
        lambda s, c, a: invasion.defense_pass(s, c.registry, a.planet),
    ),
    "invasion_defense_assign": (claimed("Assign defense hits"), _defense_assign),
    "invasion_next": (
        checked(_ATTACKER, "Next invasion step"),
        lambda s, c, a: invasion.advance(s, c.grid, c.registry),
    ),
    "exploration_draw": (
        checked(_EXPLORER, "Explore"),
        lambda s, c, a: exploration.draw(s, c.registry, a.planet, a.deck, extra=a.extra),
    ),
    "exploration_choose": (
        checked(_EXPLORER, "Choose exploration card"),
        lambda s, c, a: exploration.choose(s, a.card),
    ),
    "exploration_resolve": (
        checked(_EXPLORER, "Resolve exploration"),
        lambda s, c, a: exploration.resolve(s, c.registry, a.option, a.param),
    ),
    "exploration_finish": (
        checked(_EXPLORER, "Finish exploration"),
        lambda s, c, a: exploration.finish(s),
    ),
    # Router uzgadnia aktora z treścią (merge_claimed); tożsamość waliduje core.
    "action_card_play": (None, _play_card),
}


def _begin_invasion(s: GameState, c: EngineContext) -> GameState:
    """Jak router: ``begin_invasion`` bez okna inwazji (nic do zrobienia) = 422."""
    new_state = invasion.begin_invasion(s, c.grid, c.registry)
    if new_state.invasion is None:
        raise ValueError("Nothing to bombard or land - no ground forces in orbit.")
    return new_state
