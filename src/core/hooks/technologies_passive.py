"""Hooki technologii pasywnych i obowiązkowych (bez wyboru gracza) — RULES.md 55.8.

Części „you may” tych samych kart (np. Self-Assembly: postawienie mecha) wymagają okna wyboru;
dopóki go nie ma, kart z niezamodelowaną częścią NIE oznaczamy jako pokrytych (brak ``covers``),
mimo że część pasywna działa.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from src.core import active_effects, dice, economy, rules_hooks, unit_ops, variants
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

# Próg odrodzenia: „If the result is 6 or greater" (official) or „If the result is 6-10" (PAX);
# the number always comes from the card text in ``assets/``.
_INFANTRY_II_REVIVE_ON = 6
_REVIVE_PATTERN = re.compile(r"result is (\d+)(?:-10|\s+or greater)", re.IGNORECASE)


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


def _revive_roll(alias: str, *, captured: bool = False) -> Any:
    """Hook „po zniszczeniu piechoty rzuć kością” dla karty ``alias`` (próg z jej tekstu).

    ``captured`` (PAX Infantry II family): the successful units are CAPTURED into the capture pool
    (R_capture; the ticket's Reanimator model) instead of the official ``infantry_ii_on_card``
    counter.
    """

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
        if captured:
            from src.core import capture  # lokalnie: capture importuje ten moduł (on_destroyed)

            capture.capture_removed(state, player_id, player_id, "infantry", revived)
        else:
            state.players[player_id].infantry_ii_on_card += revived
        what = "captured" if captured else f"placed on the {name} card"
        dice.record_table_roll(
            state, player_id, "infantry_ii", name, results,
            hits_on=threshold,
            summary=f"{revived} infantry {what}" if revived else "",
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


# ============================================================================ PAX infantry family
# The PAX unit upgrades (bsp_infantry2, bsp_arborec_infantry2, bsp_sol_infantry2, bsp_cl2) replace
# the official unit and technology in place, so the official hooks above are OFF and the version in
# play is registered here for the replacement source (R67 §67.8 point 7). Text differences:
# a successful revive roll CAPTURES the unit, and placement may target a war sun / flagship / a
# planet with a structure (destinations read from the card text in ``assets/``).

PAX = variants.BLACK_SPECTRUM
MAHACT_INFANTRY_II_ALIAS = "cl2"

# Destinations named by the PAX text (parsed, never a table copied from the plans).
_DEST_HOME = "home"
_DEST_STRUCTURE = "structure"
_DEST_WARSUN = "warsun"
_DEST_FLAGSHIP = "flagship"


def pax_destinations(state: GameState, player_id: str, alias: str) -> list[tuple[str, str]]:
    """Legal destinations for captured infantry: ``(value, label)``.

    Value ``"<position>|<zone>"`` (``zone`` = ``"space"`` or a planet id). Read from the card text:
    home system, a planet the player controls with a structure, a space area with a war sun or a
    flagship. Home systems go through ``board_graph.is_home_for_player`` (a PAX dock may make its
    planet home - R67.7 / T-0113).
    """
    from src.core import board_graph  # lokalnie: board_graph importuje rules_hooks

    registry = rules_hooks.bound_registry()
    player = state.players.get(player_id)
    if registry is None or player is None:
        return []
    tech = registry.technologies.get(alias)
    text = (tech.text or "").casefold() if tech is not None else ""
    kinds: set[str] = set()
    if "in your home system" in text:
        kinds.add(_DEST_HOME)
    if "with a structure" in text:
        kinds.add(_DEST_STRUCTURE)
    if "a war sun" in text:
        kinds.add(_DEST_WARSUN)
    if "a flagship" in text:
        kinds.add(_DEST_FLAGSHIP)
    found: list[tuple[str, str]] = []
    if _DEST_HOME in kinds:
        homes = board_graph.home_positions_by_player(state, registry, treated=True).get(
            player_id, []
        )
        for position in homes:
            system = state.systems.get(position)
            if system is None:
                continue
            for planet, owner in sorted(system.planet_owners.items()):
                if owner == player_id and board_graph.is_home_for_player(
                    state, registry, player_id, position=position, planet=planet
                ):
                    found.append((f"{position}|{planet}", _planet_label(registry, planet)))
    if _DEST_STRUCTURE in kinds:
        for position, system in sorted(state.systems.items()):
            for planet, owner in sorted(system.planet_owners.items()):
                if owner != player_id:
                    continue
                units = system.planet_units.get(planet, {}).get(player_id, {})
                if _has_structure(state, player_id, units):
                    found.append((f"{position}|{planet}", _planet_label(registry, planet)))
    for position, system in sorted(state.systems.items()):
        space = system.space_units.get(player_id, {})
        if _DEST_WARSUN in kinds and space.get("warsun", 0) > 0:
            found.append((f"{position}|space", f"war sun in system {position}"))
        if _DEST_FLAGSHIP in kinds and space.get("flagship", 0) > 0:
            found.append((f"{position}|space", f"flagship in system {position}"))
    unique: dict[str, str] = {}
    for value, label in found:
        unique.setdefault(value, label)
    return list(unique.items())


def _planet_label(registry: Any, planet: str) -> str:
    entry = registry.planets.get(planet)
    return entry.name if entry is not None and entry.name else planet


def _has_structure(state: GameState, player_id: str, units: Mapping[str, int]) -> bool:
    from src.core.combat import resolve_unit_variant  # lokalnie: combat importuje rules_hooks

    registry = rules_hooks.bound_registry()
    player = state.players.get(player_id)
    if registry is None or player is None:
        return False
    for base_type, count in units.items():
        if count <= 0:
            continue
        unit = resolve_unit_variant(
            registry, player.faction, player.technologies, base_type,
            player.breakthrough_unlocked, player.breakthrough_flipped,
        )
        if unit is not None and unit.is_structure:
            return True
    return False


def _pax_source(alias: str) -> HookSource:
    return HookSource(SOURCE_TECHNOLOGY, alias)


def _pax_place_ready(alias: str, owns_turn: ConditionFn) -> ConditionFn:
    def condition(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        return (
            owns_turn(state, player_id, ctx)
            and card_in_effect(state, player_id, alias)
            and state.players[player_id].captured_tokens.get("infantry", 0) > 0
            and bool(pax_destinations(state, player_id, alias))
        )

    return condition


def pax_infantry_ii_inputs(
    state: GameState, _registry: Any, player_id: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """One destination per captured infantry piece (the card's own pieces, Reanimator pool)."""
    alias = _pax_alias_in_effect(state, player_id)
    options = [oi.option(value, label) for value, label in pax_destinations(
        state, player_id, alias
    )]
    waiting = state.players[player_id].captured_tokens.get("infantry", 0)
    return [
        oi.choice(f"infantry_{i}", f"Captured Infantry {i} returns to", options)
        for i in range(1, waiting + 1)
    ]


def _pax_alias_in_effect(state: GameState, player_id: str) -> str:
    for alias in (*REVIVE_ALIASES, MAHACT_INFANTRY_II_ALIAS):
        if card_in_effect(state, player_id, alias):
            return alias
    return ""


def pax_infantry_ii_place(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Places every captured infantry piece on the destination the player chose."""
    from src.core import capture  # lokalnie: capture importuje ten moduł

    alias = _pax_alias_in_effect(state, player_id)
    legal = dict(pax_destinations(state, player_id, alias))
    waiting = state.players[player_id].captured_tokens.get("infantry", 0)
    params = ctx.get("params", {})
    targets = [params.get(f"infantry_{i}") for i in range(1, waiting + 1)]
    if any(target not in legal for target in targets):
        raise ValueError("Choose a legal destination for each captured infantry.")
    grouped: dict[str, int] = {}
    for target in targets:
        grouped[str(target)] = grouped.get(str(target), 0) + 1
    from src.core import ability_notes  # lokalnie: unika cyklu importów

    for target, count in sorted(grouped.items()):
        position, _, zone = target.partition("|")
        capture.place_captured(state, player_id, "infantry", position, zone, count)
        ability_notes.note(
            state, player_id, f"technologies:{alias}",
            f"places {count} captured infantry", position=position,
            planet=None if zone == "space" else zone, units={"infantry": count},
        )


for _event, _moment, _where, _owns_turn in (
    (GameEvent.TURN, Moment.START, None, _own_event),
    (GameEvent.PHASE, Moment.START, {"phase": "action"}, _first_action_turn),
):
    for _alias in REVIVE_ALIASES:
        on_event(
            _event, _moment, _pax_source(_alias), where=_where,
            condition=_pax_place_ready(_alias, _owns_turn),
            covers=f"technologies:{_alias}", label="Infantry II: captured units return",
            inputs=pax_infantry_ii_inputs, decide=True, variant=PAX,
        )(pax_infantry_ii_place)


# --- Revive roll: a success CAPTURES the infantry (Reanimator model) --------------------------


def _pax_revive_ready(alias: str) -> ConditionFn:
    def condition(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        return (
            _own_event(state, player_id, ctx)
            and card_in_effect(state, player_id, alias)
            and not _same_step_blocked(state, player_id, ctx)
        )

    return condition


for _alias in REVIVE_ALIASES:
    on_event(
        GameEvent.UNIT_DESTROYED, Moment.AFTER, _pax_source(_alias),
        where={"base_type": "infantry"}, condition=_pax_revive_ready(_alias),
        covers=f"technologies:{_alias}", label="Infantry II: capture roll", variant=PAX,
    )(_revive_roll(_alias, captured=True))


# --- "Gain that planet readied" ---------------------------------------------------------------


def _pax_readied_compare_influence(alias: str) -> bool:
    registry = rules_hooks.bound_registry()
    tech = registry.technologies.get(alias) if registry is not None else None
    return "resource or influence" in (tech.text or "").casefold() if tech is not None else False


def _pax_readied_ready(alias: str) -> ConditionFn:
    def condition(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        return ctx.get("player") == player_id and bool(
            card_in_effect(state, player_id, alias)
        )

    return condition


def _pax_readied(alias: str) -> Any:
    from src.core import capture  # lokalnie: capture importuje ten moduł

    def effect(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
        position = str(ctx.get("position") or "")
        planet = str(ctx.get("planet") or "")
        if not position or not planet:
            return
        # Read the card text NOW: at registration time no registry is bound yet.
        compare = _pax_readied_compare_influence(alias)
        if capture.ready_gained_planet(
            state, player_id, position, planet, compare_influence=compare
        ):
            from src.core import ability_notes  # lokalnie: unika cyklu importów

            registry = rules_hooks.bound_registry()
            label = _planet_label(registry, planet) if registry is not None else planet
            ability_notes.note(
                state, player_id, f"technologies:{alias}", f"readies {label}",
                position=position, planet=planet, units={},
            )

    return effect


for _alias in REVIVE_ALIASES:
    on_event(
        GameEvent.PLANET_CONTROL_GAINED, Moment.AFTER, _pax_source(_alias),
        condition=_pax_readied_ready(_alias), covers=f"technologies:{_alias}",
        label="Infantry II: gained planet readied", variant=PAX,
    )(_pax_readied(_alias))


# --- Self-Assembly Routines (PAX text) --------------------------------------------------------
# "After 1 of your units is destroyed, you may exhaust this card to capture that unit. / At the end
# of a combat round, you may return 1 captured unit to produce a unit of the same type and place it
# with your units participating in the combat. This effect may only be used once per combat."

SELF_ASSEMBLY_USED = f"technologies:{SELF_ASSEMBLY_ALIAS}:used"


def _sar_capture(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    from src.core import capture  # lokalnie

    player = state.players.get(player_id)
    return (
        ctx.get("player") == player_id
        and player is not None
        and SELF_ASSEMBLY_ALIAS in player.technologies
        and SELF_ASSEMBLY_ALIAS not in player.exhausted_technologies
        and capture.capturable(str(ctx.get("base_type") or ""))
    )


# The capture itself is automatic (the existing one-capture chain, ``capture.on_destroyed``); the
# exhaust is paid after it, and only when THIS card captured the unit (``captured_with``).
@register(
    rules_hooks.POINT_CAPTURE_DESTROYED, _source(SELF_ASSEMBLY_ALIAS), HookKind.PERMIT,
    covers=f"technologies:{SELF_ASSEMBLY_ALIAS}", variant=PAX,
)
def self_assembly_capture(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Self-Assembly Routines: your destroyed unit is captured (re-registered for PAX)."""
    return _sar_capture(state, player_id, ctx)


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, _source(SELF_ASSEMBLY_ALIAS),
    condition=lambda state, pid, ctx: ctx.get("captured_with") == (
        f"technologies:{SELF_ASSEMBLY_ALIAS}"
    ) and ctx.get("captured_by") == pid,
    covers=f"technologies:{SELF_ASSEMBLY_ALIAS}", label="Self-Assembly Routines: exhaust",
    variant=PAX,
)
def self_assembly_exhaust(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> None:
    """Self-Assembly Routines: using the capture clause exhausts the card."""
    from src.core import ability_notes, exhaust  # lokalnie: unika cyklu importów

    exhaust.exhaust_technology(state, player_id, SELF_ASSEMBLY_ALIAS)
    ability_notes.note(
        state, player_id, f"technologies:{SELF_ASSEMBLY_ALIAS}",
        "captures a destroyed unit",
    )


def _sar_combat_zone(ctx: Mapping[str, Any]) -> tuple[str, str] | None:
    """``(position, zone)`` of the combat: ships in space, ground forces on the planet."""
    position = str(ctx.get("position") or "")
    if not position:
        return None
    if ctx.get("kind") == "ground" and ctx.get("planet"):
        return position, str(ctx["planet"])
    return position, "space"


def _sar_captured_types(state: GameState, player_id: str, zone: str) -> list[str]:
    from src.core.unit_catalog import is_space_unit

    player = state.players.get(player_id)
    if player is None:
        return []
    types: set[str] = set()
    for units in player.captured_units.values():
        for base_type, count in units.items():
            if count > 0 and is_space_unit(base_type) == (zone == "space"):
                types.add(base_type)
    for base_type, count in player.captured_tokens.items():
        if count > 0 and is_space_unit(base_type) == (zone == "space"):
            types.add(base_type)
    return sorted(types)


def _sar_produce_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    from src.core import active_effects, capture  # lokalnie

    if ctx.get("phase") != "combat":
        return False
    if player_id not in (ctx.get("attacker"), ctx.get("defender")):
        return False
    zone_info = _sar_combat_zone(ctx)
    if zone_info is None:
        return False
    if active_effects.has_effect(state, player_id, SELF_ASSEMBLY_USED):
        return False
    zone = zone_info[1]
    player = state.players.get(player_id)
    if player is None:
        return False
    for base_type in _sar_captured_types(state, player_id, zone):
        owners = (
            [capture.TOKEN]
            if capture.is_token(base_type)
            else [owner for owner, units in player.captured_units.items()
                  if units.get(base_type, 0) > 0]
        )
        if any(
            capture.can_produce_from_captured(state, player_id, base_type, owner=owner)
            for owner in owners
        ):
            return True
    return False


def sar_produce_inputs(
    state: GameState, _registry: Any, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """One captured unit to return; a unit of the same type is produced in this combat."""
    from src.core import capture  # lokalnie

    zone_info = _sar_combat_zone(ctx)
    if zone_info is None:
        return []
    zone = zone_info[1]
    player = state.players[player_id]
    options: list[dict[str, Any]] = []
    for base_type in _sar_captured_types(state, player_id, zone):
        if capture.is_token(base_type):
            if capture.can_produce_from_captured(state, player_id, base_type):
                options.append(oi.option(f"{capture.TOKEN}|{base_type}", base_type))
            continue
        for owner, units in sorted(player.captured_units.items()):
            if units.get(base_type, 0) > 0 and capture.can_produce_from_captured(
                state, player_id, base_type, owner=owner
            ):
                options.append(oi.option(f"{owner}|{base_type}", base_type))
    return [oi.choice("unit", "Captured unit to return and reproduce", options)]


@on_event(
    GameEvent.COMBAT_ROUND, Moment.END, _source(SELF_ASSEMBLY_ALIAS),
    where={"phase": "combat"}, condition=_sar_produce_ready,
    covers=f"technologies:{SELF_ASSEMBLY_ALIAS}",
    label="Self-Assembly Routines: reproduce a unit", optional=True,
    inputs=sar_produce_inputs, variant=PAX,
)
def self_assembly_produce(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Self-Assembly Routines: return 1 captured unit, produce a unit of the same type."""
    from src.core import ability_notes, active_effects, capture  # lokalnie

    zone_info = _sar_combat_zone(ctx)
    params = ctx.get("params", {})
    raw = str(params.get("unit") or "")
    owner, _, base_type = raw.partition("|")
    if zone_info is None or not base_type:
        raise ValueError("Choose a captured unit to reproduce.")
    position, zone = zone_info
    capture.produce_from_captured(
        state, player_id, base_type, position, zone,
        owner=None if owner == capture.TOKEN else owner,
    )
    active_effects.add_effect(
        state, SELF_ASSEMBLY_USED, Duration.COMBAT, owner=player_id
    )
    ability_notes.note(
        state, player_id, f"technologies:{SELF_ASSEMBLY_ALIAS}",
        f"returns a captured {base_type} and produces one in the combat",
        position=position, planet=None if zone == "space" else zone, units={base_type: 1},
    )


# --- UI windows (R67 §67.8 point 7) -----------------------------------------------------------


def _register_pax_contexts() -> None:
    from src.core import tech_effects  # lokalnie: unika ciężkiego importu na starcie

    # The unit stats (cost, combat, PRODUCTION) come from the PAX unit data; its ability text is
    # served by the hooks above, so the unit entries are data-driven (no second copy of a number).
    rules_hooks.declare_data_driven(
        "units:infantry2", "units:sol_infantry2", "units:arborec_infantry2",
        "units:mahact_infantry2", variant=PAX,
    )
    for alias in (*REVIVE_ALIASES, MAHACT_INFANTRY_II_ALIAS):
        tech_effects.register_contexts(
            alias, tech_effects.TechContexts(("turn", "invasion")), variant=PAX
        )
    tech_effects.register_contexts(
        SELF_ASSEMBLY_ALIAS, tech_effects.TechContexts(("combat", "invasion"), exhausts=True),
        variant=PAX,
    )


_register_pax_contexts()
