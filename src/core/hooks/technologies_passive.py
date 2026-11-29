"""Hooki technologii pasywnych i obowiązkowych (bez wyboru gracza) — RULES.md 55.8.

Części „you may” tych samych kart (np. Self-Assembly: postawienie mecha) wymagają okna wyboru;
dopóki go nie ma, kart z niezamodelowaną częścią NIE oznaczamy jako pokrytych (brak ``covers``),
mimo że część pasywna działa.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from src.core import active_effects, dice, economy, rules_hooks, unit_ops
from src.core import offer_inputs as oi
from src.core.dice import DIE_SIDES, count_hits
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState
from src.core.rules_hooks import (
    POINT_RETREAT_ANYWHERE,
    POINT_TECHNOLOGY_SPECIALTY_FREE,
    SOURCE_TECHNOLOGY,
    ConditionFn,
    HookKind,
    HookSource,
    on_event,
    register,
)

DARK_ENERGY_TAP_ALIAS = "det"
PSYCHOARCHAEOLOGY_ALIAS = "pa"
SELF_ASSEMBLY_ALIAS = "sar"
INFANTRY_II_ALIAS = "inf2"
SPEC_OPS_II_ALIAS = "so2"  # piechota Sol - ten sam mechanizm, inny próg (RULES.md 62.4)
LETANI_WARRIOR_II_ALIAS = "lw2"  # piechota Arborec (RULES.md 62.5)
REVIVE_ALIASES = (INFANTRY_II_ALIAS, SPEC_OPS_II_ALIAS, LETANI_WARRIOR_II_ALIAS)

# Próg odrodzenia: „If the result is 6 or greater" (tekst karty w assetach); zapas bez danych.
_INFANTRY_II_REVIVE_ON = 6
_REVIVE_PATTERN = re.compile(r"result is (\d+) or greater", re.IGNORECASE)


def revive_threshold(alias: str) -> int:
    """Próg odrodzenia piechoty z tekstu karty technologii (Infantry II: 6, Spec Ops II: 5)."""
    registry = rules_hooks.bound_registry()
    tech = registry.technologies.get(alias) if registry is not None else None
    match = _REVIVE_PATTERN.search(tech.text or "") if tech is not None else None
    return int(match.group(1)) if match is not None else _INFANTRY_II_REVIVE_ON

rules_hooks.declare_data_driven("technologies:sd2", "technologies:dn2")


def _source(alias: str) -> HookSource:
    return HookSource(SOURCE_TECHNOLOGY, alias)


def _own_event(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Warunek: zdarzenie dotyczy gracza-właściciela hooka (ctx['player'])."""
    return ctx.get("player") == player_id


# --- Dark Energy Tap: odwrót ---------------------------------------------------------------


@register(POINT_RETREAT_ANYWHERE, _source(DARK_ENERGY_TAP_ALIAS), HookKind.PERMIT)
def dark_energy_tap_retreat(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """Dark Energy Tap: statki mogą wycofać się do sąsiedniego systemu bez cudzych jednostek.

    ⚠ Część „zbadaj żeton frontier po akcji taktycznej” wymaga eksploracji frontier (RULES.md
    46.3 - poza zakresem), więc karta NIE jest oznaczona jako pokryta.
    """
    return True


# --- Psychoarchaeology: specjalności -----------------------------------------------------


@register(POINT_TECHNOLOGY_SPECIALTY_FREE, _source(PSYCHOARCHAEOLOGY_ALIAS), HookKind.PERMIT)
def psychoarchaeology_specialties(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """Psychoarchaeology: specjalności technologii działają bez wyczerpywania planet, także
    wyczerpanych. ⚠ Część „wyczerp planetę → 1 TG w fazie akcji” wymaga akcji gracza (UI).
    """
    return True


# --- Self-Assembly Routines: handel za mecha -----------------------------------------------


@on_event(
    GameEvent.UNIT_DESTROYED,
    Moment.AFTER,
    _source(SELF_ASSEMBLY_ALIAS),
    where={"base_type": "mech"},
    condition=_own_event,
    label="Self-Assembly Routines: trade good",
)
def self_assembly_trade_good(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Self-Assembly Routines: po zniszczeniu Twojego mecha zdobywasz 1 TG (za każdego mecha;
    także gdy karta jest wyczerpana - C_technology). Kilka mechów = TG po jednym (C_technology).

    Część „postaw mecha po PRODUCTION (wyczerp kartę)” -
    ``technologies_actions.self_assembly_mech``.
    """
    for _ in range(int(ctx.get("count", 1))):
        economy.gain_trade_goods(state, player_id, 1)


# --- Infantry II: odrodzenie ----------------------------------------------------------------

# An infantry upgrade gained after a unit destroyed by a simultaneous hit assignment (Technological
# Singularity): the owner's infantry destroyed by THAT Assign Hits step do not roll (F_nekro
# technological-singularity 6). Data: the combat round and log phase of that step.
GAINED_AFTER_ASSIGNED = "infantry_upgrade_after_assigned_losses"


def card_in_effect(state: GameState, player_id: str, alias: str) -> bool:
    """The infantry upgrade ``alias`` is the one in effect (a faction upgrade before the generic
    one - F_nekro valefar-assimilator 6): only its text rolls and returns units."""
    from src.core.combat import resolve_unit_variant  # local: combat imports rules_hooks

    registry = rules_hooks.bound_registry()
    player = state.players.get(player_id)
    if registry is None or player is None:
        return False
    unit = resolve_unit_variant(
        registry, player.faction, player.technologies, "infantry",
        player.breakthrough_unlocked, player.breakthrough_flipped,
    )
    return unit is not None and unit.required_tech_id == alias


def _assign_step(state: GameState) -> dict[str, Any] | None:
    """``{"round", "phase"}`` of the Assign Hits step of the combat now running, else None."""
    combat = state.active_combat
    if combat is None or not combat.log:
        return None
    return {"round": combat.round, "phase": str(combat.log[-1].get("phase") or "")}


def block_same_step_rolls(state: GameState, player_id: str) -> None:
    """Marks that the player's infantry upgrade came after this step's simultaneous losses: their
    infantry destroyed by the same step do not roll (MUTATES; singularity 6)."""
    step = _assign_step(state)
    if step is not None:
        active_effects.add_effect(state, GAINED_AFTER_ASSIGNED, Duration.COMBAT_ROUND,
                                  owner=player_id, data=step)


def _same_step_blocked(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    step = _assign_step(state)
    return bool(ctx.get("assigned")) and step is not None and any(
        e.data == step for e in active_effects.effects_for(state, player_id, GAINED_AFTER_ASSIGNED)
    )


def _revive_ready(alias: str) -> ConditionFn:
    def condition(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        return (
            _own_event(state, player_id, ctx) and card_in_effect(state, player_id, alias)
            and not _same_step_blocked(state, player_id, ctx)
        )

    return condition


def revive(state: GameState, player_id: str, alias: str, count: int) -> None:
    """Rolls ``count`` revive dice of the card ``alias`` for destroyed infantry (MUTATES) - also
    for infantry destroyed earlier in an Assign Hits step when the card was gained after a Direct
    Hit in that step (F_nekro technological-singularity 6.1)."""
    _revive_roll(alias)(state, player_id, {"count": count})


def _revive_roll(alias: str) -> Any:
    """Hook „po zniszczeniu piechoty rzuć kością” dla karty ``alias`` (próg z jej tekstu)."""

    def revive_roll(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
        """Infantry II / Spec Ops II: po zniszczeniu piechoty rzuć kością; przy progu+ jednostka
        trafia na kartę. Rzut jest fizyczną kością na stole (``dice.record_table_roll``)."""
        registry = rules_hooks.bound_registry()
        tech = registry.technologies.get(alias) if registry is not None else None
        name = tech.name if tech is not None else alias
        threshold = revive_threshold(alias)
        rolls = int(ctx.get("count", 1))
        rng = dice.next_rng(state)
        results = [rng.randint(1, DIE_SIDES) for _ in range(rolls)]
        revived = count_hits(results, threshold)
        state.players[player_id].infantry_ii_on_card += revived
        dice.record_table_roll(
            state, player_id, "infantry_ii", name, results,
            hits_on=threshold,
            summary=f"{revived} infantry placed on the {name} card" if revived else "",
        )

    return revive_roll


for _alias in REVIVE_ALIASES:
    on_event(
        GameEvent.UNIT_DESTROYED, Moment.AFTER, _source(_alias),
        where={"base_type": "infantry"}, condition=_revive_ready(_alias),
        covers=f"technologies:{_alias}", label="Infantry II: revive roll",
    )(_revive_roll(_alias))


def _home_planets(state: GameState, player_id: str) -> list[str]:
    """Planety kontrolowane przez gracza w jego systemie domowym."""
    player = state.players[player_id]
    home = state.systems.get(player.home_position or "")
    if home is None:
        return []
    return sorted(p for p, owner in home.planet_owners.items() if owner == player_id)


def _in_effect(alias: str, condition: ConditionFn) -> ConditionFn:
    """Only the infantry upgrade in effect places the units on the card (one pool per player -
    F_nekro valefar-assimilator 6.2)."""

    def check(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        return card_in_effect(state, player_id, alias) and condition(state, player_id, ctx)

    return check


def _returns_now(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return state.players[player_id].infantry_ii_on_card > 0 and bool(
        _home_planets(state, player_id)
    )


def _no_home_planet(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return state.players[player_id].infantry_ii_on_card > 0 and not _home_planets(
        state, player_id
    )


def infantry_ii_inputs(
    state: GameState, registry: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Wybór gracza: planeta w systemie domowym dla KAŻDEJ sztuki z karty osobno („place each
    unit … on a planet you control in your home system”) - jednakowe sloty, klik na mapie."""
    options = [
        oi.option(p, registry.planets[p].name if p in registry.planets else p)
        for p in _home_planets(state, player_id)
    ]
    waiting = state.players[player_id].infantry_ii_on_card
    return [
        oi.choice(f"planet_{i}", f"Infantry {i} returns to", options)
        for i in range(1, waiting + 1)
    ]


def infantry_ii_place(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Każda piechota z karty Infantry II trafia na wybraną planetę w systemie domowym."""
    player = state.players[player_id]
    params = ctx.get("params", {})
    home = state.systems.get(player.home_position or "")
    if home is None or player.infantry_ii_on_card <= 0:
        return
    legal = set(_home_planets(state, player_id))
    targets = [params.get(f"planet_{i}") for i in range(1, player.infantry_ii_on_card + 1)]
    if any(planet not in legal for planet in targets):
        raise ValueError("Choose a planet you control in your home system for each infantry.")
    player.infantry_ii_on_card = 0
    for planet in sorted(set(targets)):
        unit_ops.place_units(
            state, home, str(planet), player_id, "infantry", targets.count(planet)
        )


def infantry_ii_to_reserve(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Bez kontrolowanej planety w systemie domowym piechota z karty wraca do rezerwy
    (C_units: Infantry)."""
    state.players[player_id].infantry_ii_on_card = 0


def _first_action_turn(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return state.active_player_id == player_id


def _both(first: ConditionFn, second: ConditionFn) -> ConditionFn:
    """Warunek hooka: oba warunki naraz."""

    def condition(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        return first(state, player_id, ctx) and second(state, player_id, ctx)

    return condition


# Początek Twojej tury (TURN START) oraz początek pierwszej tury fazy akcji (PHASE START - tam
# nie odpala się TURN START). Obie ścieżki: wybór planety przez gracza / zwrot do rezerwy.
for _event, _moment, _where, _owns_turn in (
    (GameEvent.TURN, Moment.START, None, _own_event),
    (
        GameEvent.PHASE,
        Moment.START,
        {"phase": "action"},
        _first_action_turn,
    ),
):
    for _alias in REVIVE_ALIASES:
        on_event(
            _event, _moment, _source(_alias), where=_where,
            condition=_in_effect(_alias, _both(_owns_turn, _returns_now)),
            covers=f"technologies:{_alias}", label="Infantry II: return",
            inputs=infantry_ii_inputs, decide=True,
        )(infantry_ii_place)
        on_event(
            _event, _moment, _source(_alias), where=_where,
            condition=_in_effect(_alias, _both(_owns_turn, _no_home_planet)),
            covers=f"technologies:{_alias}", label="Infantry II: reserve",
        )(infantry_ii_to_reserve)
