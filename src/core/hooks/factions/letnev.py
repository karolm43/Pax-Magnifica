"""Barony of Letnev — komplet komponentów frakcji (RULES.md 62.2).

Teksty w docstringach to cytaty z assetów (``catalog.faction_bundle("letnev")``, ``units``).
Rulingi: ``docs/rules_tirules/F_letnev.md``. Gracz decyduje sam (RULES.md 56).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    battle_rerolls,
    card_amounts,
    command_tokens,
    cooperative,
    economy,
    faction_components,
    faction_units,
    leaders,
    payment,
    promissory_play,
    rules_hooks,
    unit_abilities,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.damage import set_damaged
from src.core.fleet_pool import fleet_report, unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import CombatStep, GameState, WindowType
from src.core.hooks import card_labels
from src.core.production import reinforcements_left
from src.core.reaction_cards import OpenWindow
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_COMBAT_BONUS_DICE,
    POINT_COMBAT_SINGLE_UNIT_BONUS,
    POINT_COMBAT_SUSTAIN_CANCELS,
    POINT_FLEET_POOL_CAPACITY,
    POINT_FLEET_POOL_UNLIMITED,
    POINT_MOVEMENT_MATCH_HIGHEST,
    POINT_PAYMENT_TRADE_GOODS_PAID,
    POINT_SPACE_CANNON_DEFENSE_IMMUNE,
    POINT_STRIPS_PLANETARY_SHIELD,
    SOURCE_BREAKTHROUGH,
    SOURCE_EFFECT,
    SOURCE_FACTION,
    SOURCE_LEADER,
    SOURCE_TECHNOLOGY,
    SOURCE_UNIT,
    HookKind,
    HookSource,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

FACTION = "letnev"
AGENT = "letnevagent"
COMMANDER = "letnevcommander"
HERO = "letnevhero"
FLAGSHIP = "letnev_flagship"
MECH = "letnev_mech"
WAR_FUNDING = "war_funding"
BREAKTHROUGH = "letnevbt"

MUNITIONS_PAID = "abilities:munitions"  # 2 TG zapłacone w tej rundzie walki
AGENT_DIE = f"leaders:{AGENT}:die"  # +1 kość dla wskazanego statku (data: base_type)
HERO_EFFECT = leaders.in_play_key(HERO)  # bez limitu floty do końca rundy gry; "in play" marker
# War Funding zagrana w tej rundzie walki (globalnie): raz na okno, także po odzyskaniu notki
# transakcją albo przez drugą stronę walki (F_letnev/war-funding-omega/1.3, 1.4).
WAR_FUNDING_PLAYED = f"promissory_notes:{WAR_FUNDING}:played"
GRAVLEASH = f"breakthroughs:{BREAKTHROUGH}:ship"  # data: base_type
_ARMADA_BONUS = 2  # „2 more than the number of tokens in your fleet pool”
_MUNITIONS_COST = 2  # „spend 2 trade goods”
_DEPLOY_COST = 2  # „spend 2 resources”
_COMMANDER_SHIPS = 5  # „Have 5 non-fighter ships in 1 system.”
_YES = "yes"
_NO = "no"


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data registry is not bound.")
    return registry  # type: ignore[no-any-return]


def _participant(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return player_id in (ctx.get("attacker"), ctx.get("defender"))


def _opponent_of(state: GameState, player_id: str) -> str | None:
    combat = state.active_combat
    if combat is None or player_id not in (combat.attacker, combat.defender):
        return None
    return combat.defender if combat.attacker == player_id else combat.attacker


def _dice_window_open(state: GameState) -> bool:
    """Rzuty rundy walki leżą na stole, nikt nie przypisał strat (jak narzędzia reliktów)."""
    combat = state.active_combat
    window = state.pending_window
    return (
        combat is not None
        and combat.step is CombatStep.ASSIGN
        and window is not None
        and window.window_type is WindowType.COMBAT_ASSIGN_HITS
        and window.cursor == 0
        and not combat.afb_assign
        and bool(combat.log)
        and combat.log[-1].get("phase") == "COMBAT"
        and not combat.log[-1].get("losses")
    )


def _dice_options(state: GameState, owner: str) -> list[dict[str, Any]]:
    combat = state.active_combat
    rolls = combat.rolls.get(owner, []) if combat is not None else []
    options: list[dict[str, Any]] = []
    for index, entry in enumerate(rolls):
        for die, value in enumerate(entry["dice"]):
            meta = oi.die_meta(value, int(entry.get("hitsOn", 0)), str(entry.get("baseType", "")))
            options.append(oi.option(f"{index}:{die}", f"{entry['name']}: {value}", meta=meta))
    return options


def _chosen(values: Any) -> set[tuple[int, int]]:
    chosen: set[tuple[int, int]] = set()
    for token in values or []:
        left, right = str(token).split(":")
        chosen.add((int(left), int(right)))
    return chosen


# ------------------------------------------------------------------------------------- Armada


@register(
    POINT_FLEET_POOL_CAPACITY, HookSource(SOURCE_FACTION, FACTION), HookKind.MODIFY,
    covers="abilities:armada",
)
def armada(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
    """Armada: The maximum number of non-fighter ships you can have in each system is equal to 2
    more than the number of tokens in your fleet pool."""
    return _ARMADA_BONUS


# -------------------------------------------------------------------------- Munitions Reserves


def _munitions_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("kind") == "space"
        and _participant(state, player_id, ctx)
        and economy.spendable_trade_goods(state, player_id) >= _MUNITIONS_COST
        and not active_effects.has_effect(state, player_id, MUNITIONS_PAID)
    )


@on_event(
    GameEvent.COMBAT_ROUND, Moment.START, HookSource(SOURCE_FACTION, FACTION),
    optional=True, condition=_munitions_ready, covers="abilities:munitions",
    label="Munitions Reserves: spend 2 TG to reroll this round",
)
def munitions_pay(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Munitions Reserves: At the start of each round of space combat: You may spend 2 trade goods
    to re-roll any number of your dice during that combat round."""
    economy.spend_as_trade_goods(state, player_id, _MUNITIONS_COST)
    active_effects.add_effect(state, MUNITIONS_PAID, Duration.COMBAT_ROUND, owner=player_id)


@faction_components.window_use("ability", "munitions")
def _munitions_window(
    state: GameState, _registry: StaticDataRegistry, player_id: str
) -> str | None:
    if not active_effects.has_effect(state, player_id, MUNITIONS_PAID):
        return "Pay 2 trade goods at the start of the space combat round first."
    if not _dice_window_open(state):
        return "Reroll after the combat roll, before hits are assigned."
    return None


@register_effect_inputs("abilities:munitions")
def munitions_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    options = _dice_options(state, player_id)
    inputs = [oi.multi("dice", "Dice to reroll", options, 1, max(1, len(options)))]
    return [*inputs, *_gravleash_reassign_inputs(state, registry, player_id)]


@register_effect("abilities:munitions")
def munitions_reroll(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    reassign_gravleash(state, registry, player_id, str(params.get("gravleash_ship") or ""))
    dice = _chosen(params.get("dice"))
    battle_rerolls.reroll_combat_dice(
        state, player_id, dice, "munitions", "Munitions Reserves"
    )
    # Public note for the faction signature (RULES.md 64.5): the re-thrown dice happen in the
    # combat system the player is fighting in.
    combat = state.active_combat
    ability_notes.note(
        state, player_id, MUNITIONS_PAID, f"{len(dice)} dice re-rolled",
        position=combat.position if combat else None,
    )
    active_effects.remove_by_key(state, MUNITIONS_PAID, owner=player_id)  # raz na rundę


# ------------------------------------------------------------------- technologie frakcyjne


@register(
    POINT_COMBAT_SUSTAIN_CANCELS, HookSource(SOURCE_TECHNOLOGY, "nes"), HookKind.MODIFY,
    covers="technologies:nes",
)
def non_euclidean_shielding(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
    """Non-Euclidean Shielding: When 1 of your units uses SUSTAIN DAMAGE, cancel 2 hits instead
    of 1."""
    return 1


@register(
    POINT_SPACE_CANNON_DEFENSE_IMMUNE, HookSource(SOURCE_TECHNOLOGY, "l4"), HookKind.PERMIT,
    covers="technologies:l4",
)
def l4_disruptors(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """L4 Disruptors: During an invasion, units cannot use SPACE CANNON against your units."""
    return True


# -------------------------------------------------------------- L4 Disruptors PAX (T-0114)
# PAX text: "After you spend 2 or more trade goods, gain 1 trade good." The official SPACE CANNON
# clause is gone (the official hook is off under the replaced component).

_PAX_L4 = variants.BLACK_SPECTRUM


@register(
    POINT_PAYMENT_TRADE_GOODS_PAID, HookSource(SOURCE_TECHNOLOGY, "l4"), HookKind.PERSISTENT,
    covers="technologies:l4", variant=_PAX_L4,
)
def l4_disruptors_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """L4 Disruptors PAX: after you spend 2 or more trade goods, gain 1 trade good.

    One gain per spend (a payment of 4 trade goods is one spend), and only for trade goods paid as
    a cost - a gift in a transaction is not a spend. The numbers come from the card text.
    """
    if ctx.get("player") != player_id:
        return
    registry = rules_hooks.bound_registry()
    if registry is None or int(ctx.get("amount") or 0) < card_amounts.technology_amount(
        registry, "l4", "spent"
    ):
        return
    gain = card_amounts.technology_amount(registry, "l4", "gain")
    economy.gain_trade_goods(state, player_id, gain)
    ability_notes.note(state, player_id, "technologies:l4",
                       f"spent trade goods: gained {gain} trade good")


# ---------------------------------------------------------------------------- Arc Secundus


@register(
    POINT_STRIPS_PLANETARY_SHIELD, HookSource(SOURCE_UNIT, FLAGSHIP), HookKind.PERMIT,
    covers=f"units:{FLAGSHIP}",
)
def arc_secundus_shields(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Arc Secundus: Other player's units in this system lose PLANETARY SHIELD."""
    position = str(ctx.get("position"))
    return faction_units.has_unit_in(state, _registry(), player_id, FLAGSHIP, position)


def _flagship_in_combat(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if ctx.get("kind") != "space" or not _participant(state, player_id, ctx):
        return False
    position = str(ctx.get("position"))
    return faction_units.has_unit_in(state, _registry(), player_id, FLAGSHIP, position)


@on_event(
    GameEvent.COMBAT_ROUND, Moment.START, HookSource(SOURCE_UNIT, FLAGSHIP),
    condition=_flagship_in_combat, label="Arc Secundus: repair",
)
def arc_secundus_repair(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Arc Secundus: At the start of each space combat round, repair this ship."""
    set_damaged(state.systems[str(ctx["position"])], "space", player_id, "flagship", 0)


# --------------------------------------------------------------------------- Dunlain Reaper


def _deploy_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if ctx.get("kind") != "ground" or not _participant(state, player_id, ctx):
        return False
    if unit_abilities.blocked(state, player_id, str(ctx.get("position"))):
        return False  # DEPLOY nie działa w bliźnie entropicznej (RULES.md 1.5)
    if faction_units.variant_of(state, _registry(), player_id, "mech") != MECH:
        return False
    system = state.systems.get(str(ctx.get("position")))
    planet = str(ctx.get("planet") or "")
    infantry = system.planet_units.get(planet, {}).get(player_id, {}).get("infantry", 0) if (
        system is not None
    ) else 0
    left = reinforcements_left(state, player_id, "mech")
    ready = payment.ready_planet_values(state, _registry(), player_id, "resources")
    funds = sum(ready.values()) + economy.spendable_trade_goods(state, player_id)
    return infantry > 0 and (left is None or left > 0) and funds >= _DEPLOY_COST


def deploy_inputs(
    state: GameState, registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Płatność 2 zasobów: planety do wyczerpania + TG (jeden widżet płatności w UI)."""
    where = card_labels.planet_name(registry, str(ctx.get("planet") or ""))
    return payment.payment_inputs(
        state, registry, player_id, "resources", _DEPLOY_COST,
        hint=f"Replace 1 infantry on {where} with 1 mech: pay {_DEPLOY_COST} resources.",
        auto_trade_goods=False,
    )


@on_event(
    GameEvent.COMBAT_ROUND, Moment.START, HookSource(SOURCE_UNIT, MECH),
    optional=True, condition=_deploy_ready, inputs=deploy_inputs,
    covers=f"units:{MECH}", label="Dunlain Reaper: DEPLOY",
)
def dunlain_reaper(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Dunlain Reaper — DEPLOY: At the start of a round of ground combat, you may spend 2
    resources to replace 1 of your infantry in that combat with 1 mech."""
    registry = _registry()
    payment.pay_cost(
        state, registry, player_id, ctx.get("params", {}), "resources", _DEPLOY_COST
    )
    system = state.systems[str(ctx["position"])]
    planet = str(ctx["planet"])
    unit_ops.remove_units(state, system, planet, player_id, "infantry", 1, UnitCause.REMOVED)
    unit_ops.place_units(state, system, planet, player_id, "mech", 1, UnitCause.PLACED)


# ----------------------------------------------------------------------------- War Funding

promissory_play.any_subject(WAR_FUNDING)


@promissory_play.condition(WAR_FUNDING)
def _war_funding_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> str | None:
    combat = state.active_combat
    if combat is None or combat.kind != "space" or _opponent_of(state, player_id) is None:
        return "War Funding is played in your space combat."
    if not _dice_window_open(state):
        return "Play it after both players roll, before hits are assigned."
    if active_effects.has_effect(state, player_id, WAR_FUNDING_PLAYED):
        return "War Funding was already played this combat round."
    return None


@register_effect_inputs(f"promissory_notes:{WAR_FUNDING}")
def war_funding_inputs(
    state: GameState, _registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    own = _dice_options(state, player_id)
    return [
        oi.choice(
            "opponent", "Reroll all of your opponent's dice?",
            [oi.option(_YES, "Yes"), oi.option(_NO, "No")], always=True,
        ),
        oi.multi("dice", "Your dice to reroll", own, 0, len(own)),
    ]


@register_effect(f"promissory_notes:{WAR_FUNDING}")
def war_funding(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """War Funding: After you and your opponent roll dice during space combat: You may reroll all
    of your opponent's dice. You may reroll any number of your dice. Then, return this card."""
    opponent = _opponent_of(state, player_id)
    combat = state.active_combat
    if opponent is None or combat is None:
        raise ValueError("War Funding is played in your space combat.")
    if params.get("opponent") == _YES:
        everything = {
            (index, die)
            for index, entry in enumerate(combat.rolls.get(opponent, []))
            for die in range(len(entry["dice"]))
        }
        if everything:
            battle_rerolls.reroll_combat_dice(
                state, opponent, everything, "war_funding", "War Funding", roller=player_id
            )
    own = _chosen(params.get("dice"))
    if own:
        battle_rerolls.reroll_combat_dice(state, player_id, own, "war_funding", "War Funding")
    active_effects.add_effect(state, WAR_FUNDING_PLAYED, Duration.COMBAT_ROUND)


# --------------------------------------------------------------------------- Viscount Unlenn


def _agent_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("kind") == "space" and leaders.is_ready(state, _registry(), player_id, AGENT)


def agent_inputs(
    state: GameState, registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    system = state.systems.get(str(ctx.get("position")))
    options: list[dict[str, Any]] = []
    # Najpierw własne statki (najczęstszy wybór), potem przeciwnika.
    owners = sorted(
        (system.space_units if system is not None else {}).items(),
        key=lambda item: (item[0] != player_id, item[0]),
    )
    for owner, units in owners:
        player = state.players.get(owner)
        if player is None:
            continue
        faction = registry.factions.get(player.faction or "")
        who = faction.name if faction is not None else owner
        for base_type, count in sorted(units.items()):
            if count > 0 and is_space_unit(base_type):
                label = f"{unit_name(state, registry, owner, base_type)} - {who}"
                meta = oi.unit_meta(base_type, owner, player.faction, player.color, count)
                options.append(oi.option(f"{owner}|{base_type}", label, meta=meta))
    return [oi.choice("ship", "Ship that rolls 1 additional die", options, always=True)]


# Cooperative agent (RULES.md 54.15): helps "that player" - requested, not pushed.
cooperative.register_pull(f"leaders:{AGENT}", cooperative.combatants)


@on_event(
    GameEvent.COMBAT_ROUND, Moment.START, HookSource(SOURCE_LEADER, AGENT),
    optional=True, condition=_agent_ready, inputs=agent_inputs,
    covers=f"leaders:{AGENT}", label="Viscount Unlenn",
)
def viscount_unlenn(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Viscount Unlenn: At the start of a space combat round: You may exhaust this card to choose 1
    ship in the active system: that ship rolls 1 additional die during this combat round."""
    choice = str(ctx.get("params", {}).get("ship") or "")
    owner, _, base_type = choice.partition("|")
    if owner not in state.players or not base_type:
        raise ValueError("Choose a ship in the active system.")
    faction_components.pay_cost(state, _registry(), player_id, "leader", AGENT)
    active_effects.add_effect(
        state, AGENT_DIE, Duration.COMBAT_ROUND, owner=owner, data={"base_type": base_type}
    )


@register(POINT_COMBAT_BONUS_DICE, HookSource(SOURCE_EFFECT, AGENT_DIE), HookKind.MODIFY)
def viscount_die(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    if ctx.get("kind") != "space":
        return 0
    return sum(
        1
        for e in active_effects.effects_for(state, player_id, AGENT_DIE)
        if e.data.get("base_type") == ctx.get("base_type")
    )


# ------------------------------------------------------------ Viscount Unlenn PAX (T-0117)

_PAX_AGENT_DIE = f"leaders:{AGENT}:pax_die"
_PAX_AGENT_TRACK = f"leaders:{AGENT}:pax_track"


def _pax_agent_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("kind") == "space"
        and leaders.is_ready(state, _registry(), player_id, AGENT)
        and bool(_pax_agent_ships(state, ctx))
    )


def _pax_agent_ships(
    state: GameState, ctx: Mapping[str, Any]
) -> list[tuple[str, str, int]]:
    """``(owner, base_type, count)`` non-fighter ships in the active system."""
    system = state.systems.get(str(ctx.get("position")))
    if system is None:
        return []
    found: list[tuple[str, str, int]] = []
    for owner, units in sorted(system.space_units.items()):
        for base_type, count in sorted(units.items()):
            if count > 0 and is_space_unit(base_type) and base_type != "fighter":
                found.append((owner, base_type, count))
    return found


def _pax_agent_inputs(
    state: GameState, registry: Any, _player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options: list[dict[str, Any]] = []
    for owner, base_type, count in _pax_agent_ships(state, ctx):
        player = state.players.get(owner)
        if player is None:
            continue
        faction = registry.factions.get(player.faction or "")
        who = faction.name if faction is not None else owner
        label = f"{unit_name(state, registry, owner, base_type)} - {who}"
        meta = oi.unit_meta(base_type, owner, player.faction, player.color, count)
        options.append(oi.option(f"{owner}|{base_type}", label, meta=meta))
    return [oi.choice("ship", "Non-fighter ship that rolls 1 additional die", options,
                      always=True)]


cooperative.register_pull(
    f"leaders:{AGENT}", cooperative.combatants, variant=variants.BLACK_SPECTRUM
)


@on_event(
    GameEvent.COMBAT_ROUND, Moment.START, HookSource(SOURCE_LEADER, AGENT),
    optional=True, condition=_pax_agent_ready, inputs=_pax_agent_inputs,
    covers=f"leaders:{AGENT}", variant=variants.BLACK_SPECTRUM, label="Viscount Unlenn",
)
def viscount_unlenn_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Viscount Unlenn PAX: At the start of a space combat round: You may exhaust this card to
    choose 1 non-fighter ship of that player; that ship rolls 1 additional die during this combat
    round."""
    choice = str(ctx.get("params", {}).get("ship") or "")
    owner, _, base_type = choice.partition("|")
    if owner not in state.players or not base_type or base_type == "fighter":
        raise ValueError("Choose a non-fighter ship in the active system.")
    faction_components.pay_cost(state, _registry(), player_id, "leader", AGENT)
    active_effects.add_effect(
        state, _PAX_AGENT_DIE, Duration.COMBAT_ROUND, owner=owner,
        data={"base_type": base_type},
    )
    # The end-of-round trade goods belong to the agent's owner: this hook reads only this effect.
    active_effects.add_effect(
        state, _PAX_AGENT_TRACK, Duration.COMBAT_ROUND, owner=player_id,
        data={"owner": owner, "base_type": base_type},
    )


@register(POINT_COMBAT_BONUS_DICE, HookSource(SOURCE_EFFECT, _PAX_AGENT_DIE),
          HookKind.MODIFY, covers=f"leaders:{AGENT}", variant=variants.BLACK_SPECTRUM)
def _viscount_die_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    if ctx.get("kind") != "space":
        return 0
    return sum(
        1
        for effect in active_effects.effects_for(state, player_id, _PAX_AGENT_DIE)
        if effect.data.get("base_type") == ctx.get("base_type")
    )


def _pax_viscount_bonus_ready(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    return bool(active_effects.effects_for(state, player_id, _PAX_AGENT_TRACK))


@on_event(
    GameEvent.COMBAT_ROUND, Moment.END, HookSource(SOURCE_LEADER, AGENT),
    condition=_pax_viscount_bonus_ready, covers=f"leaders:{AGENT}",
    variant=variants.BLACK_SPECTRUM, label="Viscount Unlenn: trade goods",
)
def viscount_unlenn_pax_trade_goods(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """After that combat round: if any of that player's ships of the chosen type produced at
    least 1 hit, that player gains trade goods equal to the number of their ships of that type in
    the active system."""
    effect = next(
        iter(active_effects.effects_for(state, player_id, _PAX_AGENT_TRACK)), None
    )
    if effect is None:
        return
    owner = str(effect.data.get("owner") or "")
    base_type = str(effect.data.get("base_type") or "")
    if owner not in state.players:
        return
    combat = state.active_combat
    position = str(ctx.get("position") or "")
    system = state.systems.get(position)
    if combat is None or system is None:
        return
    last: dict[str, Any] = next(
        (entry for entry in reversed(combat.log) if entry.get("phase") != "RETREAT"), {}
    )
    hits = sum(
        int(entry.get("hits") or 0)
        for entry in (last.get("rolls") or {}).get(owner, [])
        if entry.get("baseType") == base_type
    )
    count = int(system.space_units.get(owner, {}).get(base_type, 0))
    if hits > 0 and count > 0:
        economy.gain_trade_goods(state, owner, count)
        ability_notes.note(
            state, owner, f"leaders:{AGENT}", f"gained {count} trade goods"
        )


# ------------------------------------------------------------------------ Rear Admiral Farran


@leaders.register_unlock_condition("Have 5 non-fighter ships in 1 system.")
@leaders.register_unlock(COMMANDER)
def _commander_unlocked(state: GameState, registry: StaticDataRegistry, player_id: str) -> bool:
    """Unlock: Have 5 non-fighter ships in 1 system.

    The same condition text is printed on the PAX card (T-0117).

    System z nadwyżką puli floty się nie liczy: najpierw trzeba usunąć statki ponad pulę + Armada
    (F_letnev/rear-admiral-farran/1) - inaczej okno usuwania otwarte przez ``enforce_limits`` i tak
    przegrywa z ``refresh_unlocks`` w tym samym commicie.
    """
    for position, system in state.systems.items():
        ships = system.space_units.get(player_id, {})
        if fleet_report(state, position, player_id, registry).excess > 0:
            continue
        if sum(n for bt, n in ships.items() if is_space_unit(bt) and bt != "fighter") >= (
            _COMMANDER_SHIPS
        ):
            return True
    return False


def _own_sustain(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id


@on_event(
    GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, HookSource(SOURCE_LEADER, COMMANDER),
    optional=True, condition=_own_sustain, covers=f"leaders:{COMMANDER}",
    label="Rear Admiral Farran: gain trade goods",
)
def rear_admiral_farran(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Rear Admiral Farran: After 1 of your units uses SUSTAIN DAMAGE: You may gain 1 trade good
    (po 1 TG na każde użycie, zdobywane pojedynczo - F_letnev/rear-admiral-farran/4)."""
    for _ in range(max(1, int(ctx.get("count", 1)))):
        economy.gain_trade_goods(state, player_id, 1)


# ------------------------------------------------- Rear Admiral Farran PAX (trade-good pool)

_PAX_COMMANDER_POOL = f"leaders:{COMMANDER}:pax_pool"


def _pax_farran_pool(state: GameState, player_id: str) -> int:
    return sum(
        int(effect.data.get("tg") or 0)
        for effect in active_effects.effects_for(state, player_id, _PAX_COMMANDER_POOL)
    )


def _pax_farran_start_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    if ctx.get("kind") != "space":
        return False
    system = state.systems.get(str(ctx.get("position") or ""))
    if system is None:
        return False
    return _pax_non_fighter_ships(system.space_units.get(player_id, {})) > 0


def _pax_non_fighter_ships(units: Mapping[str, int]) -> int:
    return sum(
        count for base_type, count in units.items()
        if count > 0 and is_space_unit(base_type) and base_type != "fighter"
    )


@on_event(
    GameEvent.COMBAT, Moment.START, HookSource(SOURCE_LEADER, COMMANDER),
    condition=_pax_farran_start_ready, covers=f"leaders:{COMMANDER}",
    variant=variants.BLACK_SPECTRUM, label="Rear Admiral Farran: place trade goods",
)
def rear_admiral_farran_pax_start(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """PAX Rear Admiral Farran: At the start of a space combat: Place on this card a number of
    trade goods equal to twice the number of your non-fighter ships in this system."""
    system = state.systems[str(ctx["position"])]
    ships = _pax_non_fighter_ships(system.space_units.get(player_id, {}))
    active_effects.add_effect(
        state, _PAX_COMMANDER_POOL, Duration.COMBAT, owner=player_id,
        data={"tg": 2 * ships},
    )
    ability_notes.note(
        state, player_id, f"leaders:{COMMANDER}", f"placed {2 * ships} trade goods"
    )


def _pax_farran_gain_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    return ctx.get("player") == player_id and _pax_farran_pool(state, player_id) > 0


@on_event(
    GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, HookSource(SOURCE_LEADER, COMMANDER),
    optional=True, condition=_pax_farran_gain_ready, covers=f"leaders:{COMMANDER}",
    variant=variants.BLACK_SPECTRUM, label="Rear Admiral Farran: gain trade good",
)
def rear_admiral_farran_pax_gain(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> None:
    """PAX Rear Admiral Farran: During this combat, each time 1 of your units uses SUSTAIN
    DAMAGE, you may gain 1 trade good from this card."""
    effect = next(
        e for e in active_effects.effects_for(state, player_id, _PAX_COMMANDER_POOL)
    )
    remaining = max(0, int(effect.data.get("tg") or 0) - 1)
    active_effects.remove_effect(state, effect.id)
    active_effects.add_effect(
        state, _PAX_COMMANDER_POOL, Duration(effect.scope), owner=player_id,
        data={**effect.data, "tg": remaining},
    )
    economy.gain_trade_goods(state, player_id, 1)


# -------------------------------------------------------------------------- Darktalon Treilla


@register_effect(f"leaders:{HERO}")
def dark_matter_affinity(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Darktalon Treilla: ACTION: Place this card near the game board; the number of non-fighter
    ships you can have in systems is not limited by laws or by the number of command tokens in your
    fleet pool during this game round. At the end of that game round, purge this card."""
    active_effects.add_effect(state, HERO_EFFECT, Duration.ROUND, owner=player_id)


@register(POINT_FLEET_POOL_UNLIMITED, HookSource(SOURCE_EFFECT, HERO_EFFECT), HookKind.PERMIT)
def hero_no_fleet_limit(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return True


def _hero_in_play(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return active_effects.has_effect(state, player_id, HERO_EFFECT)


@on_event(
    GameEvent.ROUND, Moment.END, HookSource(SOURCE_LEADER, HERO),
    condition=_hero_in_play, covers=f"leaders:{HERO}", purges_leader=HERO,
    label="Darktalon Treilla: end of round",
)
def darktalon_treilla_end(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Darktalon Treilla: At the end of that game round, purge this card (it stayed near the game
    board; the effect itself was its in-play marker - RULES.md 62.2)."""
    if HERO in leaders.leaders_of(_registry(), state.players[player_id]):
        leaders.purge(state, player_id, HERO)


# ----------------------------------------------------------- Darktalon Treilla PAX (T-0117)

_PAX_HERO_TOKENS = 2


@register_effect(f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM)
def dark_matter_affinity_pax(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """PAX Darktalon Treilla: ACTION: place this card near the board; the number of non-fighter
    ships you can have in systems is not limited by laws or the fleet pool during this game round.
    At the end of that round, gain 2 command tokens, purge the card and gain 1 trade good per ship
    removed for excess fleet."""
    active_effects.add_effect(state, HERO_EFFECT, Duration.ROUND, owner=player_id)


@register(POINT_FLEET_POOL_UNLIMITED, HookSource(SOURCE_EFFECT, HERO_EFFECT), HookKind.PERMIT,
          covers=f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM)
def hero_no_fleet_limit_pax(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """PAX Darktalon Treilla: ships are not limited by laws or the fleet pool this round."""
    return True


_PAX_HERO_REFUND = f"leaders:{HERO}:pax_refund"


@on_event(
    GameEvent.ROUND, Moment.END, HookSource(SOURCE_LEADER, HERO),
    condition=_hero_in_play, covers=f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM,
    purges_leader=HERO,
    label="Darktalon Treilla: end of round",
)
def darktalon_treilla_pax_end(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """PAX Darktalon Treilla: At the end of that game round, gain 2 command tokens and purge this
    card. The trade goods are paid when the ships are ACTUALLY removed by the fleet-pool check
    (``_pax_hero_refund``) - the effect is gone only after this event."""
    active_effects.add_effect(state, _PAX_HERO_REFUND, Duration.GAME, owner=player_id)
    if HERO in leaders.leaders_of(_registry(), state.players[player_id]):
        leaders.purge(state, player_id, HERO)


def _pax_hero_refund_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    window = state.pending_window
    return (
        ctx.get("player") == player_id
        and window is not None
        and window.window_type is WindowType.FLEET_POOL
        and active_effects.has_effect(state, player_id, _PAX_HERO_REFUND)
    )


def _pax_hero_excess_left(state: GameState, player_id: str) -> bool:
    return any(
        fleet_report(state, position, player_id, _registry()).excess > 0
        for position in state.systems
    )


@on_event(
    GameEvent.UNIT_REMOVED, Moment.AFTER, HookSource(SOURCE_EFFECT, _PAX_HERO_REFUND),
    condition=_pax_hero_refund_ready, covers=f"leaders:{HERO}",
    variant=variants.BLACK_SPECTRUM, label="Darktalon Treilla: trade goods for removed ships",
)
def _pax_hero_refund(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """For each ship removed by the excess-fleet decision, gain 1 trade good (the cards says so
    only for ships actually removed, not for the predicted excess)."""
    economy.gain_trade_goods(state, player_id, max(1, int(ctx.get("count", 1))))
    if not _pax_hero_excess_left(state, player_id):
        for effect in [
            e for e in state.active_effects
            if e.key == _PAX_HERO_REFUND and e.owner == player_id
        ]:
            active_effects.remove_effect(state, effect.id)


def _pax_hero_pool_inputs(
    state: GameState, _registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    amount = min(_PAX_HERO_TOKENS, command_tokens.reinforcements(state, decider))
    return command_tokens.pool_choice_inputs(state, decider, amount)


@on_event(
    GameEvent.ROUND, Moment.END, HookSource(SOURCE_LEADER, HERO),
    condition=_hero_in_play, covers=f"leaders:{HERO}", variant=variants.BLACK_SPECTRUM,
    inputs=_pax_hero_pool_inputs, decide=True, label="Darktalon Treilla: gain 2 tokens",
)
def darktalon_treilla_pax_tokens(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Pool choice for the 2 command tokens gained at the end of the round."""
    amount = min(_PAX_HERO_TOKENS, command_tokens.reinforcements(state, player_id))
    command_tokens.apply_pool_choice(
        state, player_id, amount, list(ctx.get("params", {}).get("pools", []))
    )


# --------------------------------------------------------------------- Gravleash Maneuvers


def _ship_types(state: GameState, player_id: str, position: str) -> list[str]:
    system = state.systems.get(position)
    ships = system.space_units.get(player_id, {}) if system is not None else {}
    return sorted(bt for bt, n in ships.items() if n > 0 and is_space_unit(bt))


def _gravleash_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("kind") == "space"
        and _participant(state, player_id, ctx)
        and bool(_ship_types(state, player_id, str(ctx.get("position"))))
    )


def gravleash_inputs(
    state: GameState, registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    position = str(ctx.get("position"))
    types = _ship_types(state, player_id, position)
    player = state.players[player_id]
    ships = state.systems[position].space_units.get(player_id, {})
    options = [
        oi.option(
            bt, unit_name(state, registry, player_id, bt),
            meta=oi.unit_meta(bt, player_id, player.faction, player.color, ships.get(bt, 0)),
        )
        for bt in types
    ]
    return [
        oi.choice(
            "ship", f"Ship that gets +{len(types)} to its roll", options,
            hint=f"+{len(types)} = number of your ship types in this combat.",
        )
    ]


@on_event(
    GameEvent.COMBAT_ROUND, Moment.START, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH),
    condition=_gravleash_ready, decide=True, inputs=gravleash_inputs,
    covers=f"breakthroughs:{BREAKTHROUGH}", label="Gravleash Maneuvers",
)
def gravleash(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Gravleash Maneuvers: Before you roll dice during space combat, apply +X to the results of 1
    of your ship's rolls, where X is the number of ship types you have in the combat.

    Druga klauzula (ruch): PERMIT ``movement.match_highest`` niżej.
    """
    base_type = str(ctx.get("params", {}).get("ship") or "")
    active_effects.add_effect(
        state, GRAVLEASH, Duration.COMBAT_ROUND, owner=player_id,
        data={"base_type": base_type, "position": str(ctx.get("position"))},
    )
    ability_notes.note(
        state, player_id, f"breakthroughs:{BREAKTHROUGH}", f"bonus on {base_type}",
        position=str(ctx.get("position")), units={base_type: 1},
    )


def _gravleash_effect(state: GameState, player_id: str) -> Any:
    found = active_effects.effects_for(state, player_id, GRAVLEASH)
    return found[0] if found else None


def _gravleash_reassign_inputs(
    state: GameState, registry: Any, player_id: str
) -> list[dict[str, Any]]:
    """Optional "move the Gravleash bonus" choice offered with a reroll (F_letnev gravleash 7)."""
    effect = _gravleash_effect(state, player_id)
    combat = state.active_combat
    if effect is None or combat is None:
        return []
    current = str(effect.data.get("base_type") or "")
    types = _ship_types(state, player_id, combat.position)
    if current not in types:
        return []
    player = state.players[player_id]
    ships = state.systems[combat.position].space_units.get(player_id, {})
    options = [
        oi.option(
            bt, unit_name(state, registry, player_id, bt),
            meta=oi.unit_meta(bt, player_id, player.faction, player.color, ships.get(bt, 0)),
        )
        for bt in [current, *[t for t in types if t != current]]
    ]
    return [oi.choice(
        "gravleash_ship", "Ship that keeps the Gravleash Maneuvers bonus", options,
        hint="Rerolling lets you assign the bonus to a different ship; the original ship loses it.",
        auto=current,
    )]


def reassign_gravleash(
    state: GameState, registry: Any, player_id: str, ship: str
) -> None:
    """Move the Gravleash Maneuvers combat bonus to ``ship`` (MUTUJE ``state``).

    F_letnev gravleash-maneuvers 7: when the Letnev player rerolls their combat dice they may
    assign the bonus to a different ship; the original ship loses the bonus. Call BEFORE the
    reroll so ``reroll_combat_dice`` recounts hits with the moved bonus. Empty / same ship = keep.
    """
    from src.core.battle_units import combat_units

    effect = _gravleash_effect(state, player_id)
    combat = state.active_combat
    if not ship or effect is None or combat is None:
        return
    old = str(effect.data.get("base_type") or "")
    if ship == old:
        return
    if ship not in _ship_types(state, player_id, combat.position):
        raise ValueError("Choose one of your ships in this combat for the Gravleash bonus.")
    bonus_value = len(_ship_types(state, player_id, combat.position))
    per = {
        u.base_type: u.dice_per_unit
        for u in combat_units(
            state, None, registry, kind="space", position=combat.position, planet=None,
            player_id=player_id, defender=player_id == combat.defender,
        )
    }
    for entry in combat.rolls.get(player_id, []):
        base_type = entry.get("baseType")
        if base_type not in (old, ship):
            continue
        bonus = list(entry.get("bonus") or [0] * len(entry["dice"]))
        span = per.get(str(base_type), 1)
        sign = -1 if base_type == old else 1
        for i in range(min(span, len(bonus))):
            bonus[i] = max(0, bonus[i] + sign * bonus_value)
        if any(bonus):
            entry["bonus"] = bonus
        else:
            entry.pop("bonus", None)
    effect.data = {**effect.data, "base_type": ship}


def _gravleash_again(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return bool(ctx.get("rewound")) and len(_ship_types(
        state, player_id, str(ctx.get("position"))
    )) > 1 and _gravleash_effect(state, player_id) is not None


def _gravleash_again_inputs(
    state: GameState, registry: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return _gravleash_reassign_inputs(state, registry, player_id)


@on_event(
    GameEvent.COMBAT_STEP, Moment.START, HookSource(SOURCE_EFFECT, GRAVLEASH),
    where={"step": "roll_dice"}, condition=_gravleash_again, decide=True,
    inputs=_gravleash_again_inputs, label="Gravleash Maneuvers: ship for the new roll",
)
def gravleash_again(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """F_letnev gravleash-maneuvers 8: after The Thundarian the Letnev player may assign the bonus
    to a different ship; the original ship loses it (no dice on the table yet)."""
    ship = str((ctx.get("params") or {}).get("gravleash_ship") or "")
    reassign_gravleash(state, rules_hooks.bound_registry(), player_id, ship)


@register(POINT_COMBAT_SINGLE_UNIT_BONUS, HookSource(SOURCE_EFFECT, GRAVLEASH), HookKind.MODIFY)
def gravleash_bonus(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    if ctx.get("kind") != "space":
        return 0
    for effect in active_effects.effects_for(state, player_id, GRAVLEASH):
        if effect.data.get("base_type") == ctx.get("base_type"):
            return len(_ship_types(state, player_id, str(ctx.get("position"))))
    return 0


@register(
    POINT_MOVEMENT_MATCH_HIGHEST, HookSource(SOURCE_BREAKTHROUGH, BREAKTHROUGH), HookKind.PERMIT
)
def gravleash_movement(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Gravleash Maneuvers: During movement, your non-fighter ships' move values are equal to the
    highest move value amongst moving ships in the system they started in."""
    return True
