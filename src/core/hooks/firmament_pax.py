"""PAX clauses of the Firmament plot cards (R67 §67.8 point 7, R62 62.30, T-0115).

In a PAX game the five plots are replaced in place (``genericcards:<id>`` in
``registry.variant_replaced``), so every official plot hook is off (``tests/test_pax_gate_plots``)
and each clause comes back here for the replacement source (``variant="black_spectrum"``).
Clauses whose text is unchanged call the official function; only the difference is new code.
Seethe has its own ticket (T-0112).

Texts: the Black Spectrum plot cards from ``registry.catalog`` (``genericcards``, source
``black_spectrum``).

Decisions recorded in the ticket's ``## Decisions for review``:
* Assail's "treat your flagship as if it had the text ability of a puppeted flagship" has no
  ability-copy mechanism in ``core/`` - the card is declared PARTIAL (``declare_partial``).
* "When this card is revealed" resolves once per puppeted player (R62 62.30 assumption); the
  Enervate strategic action is the exception: only the first puppeted player with a READY
  strategy card is offered (two primary resolutions cannot be open at once).
* The puppeted player's ships destroyed by Assail are taken from systems in map order (no form
  for another player's unit removal in a plot decision).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from src.core import (
    ability_notes,
    payment,
    relics,
    rules_hooks,
    strategic_action,
    technology,
    triggers,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.hooks.factions import firmament as fm
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import SOURCE_FACTION, HookKind, HookSource, on_event, register
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

PAX = variants.BLACK_SPECTRUM
OBSIDIAN = fm.OBSIDIAN

# Ability events of the reveal decisions (the Obsidian's own, like Seethe's).
ASSAIL_REVEAL = "pax_assail_reveal"
ENERVATE_REVEAL = "pax_enervate_reveal"
SIPHON_REVEAL = "pax_siphon_reveal"
EXTRACT_REVEAL = fm.EXTRACT_REVEAL  # already fired by The Blade's Orchestra

_EXTRACT_COST = 4  # "you may spend 4 resources to gain that technology"
_FIGHTER = "fighter"


def _src() -> HookSource:
    return HookSource(SOURCE_FACTION, OBSIDIAN)


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("The static data registry is not bound.")
    return cast(StaticDataRegistry, registry)


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _is_target(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("target") == player_id


def _entered(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(ctx.get("previous"))


def _fire(state: GameState, player_id: str, ability: str, puppet: str) -> None:
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "ability": ability, "target": player_id, "puppet": puppet},
    )


def _player_name(state: GameState, player_id: str) -> str:
    player = state.players.get(player_id)
    color = player.color if player is not None else None
    return str(color).title() if color else player_id


def _unit_label(state: GameState, registry: StaticDataRegistry, player_id: str, base_type: str
                ) -> str:
    from src.core.combat import resolve_unit_variant  # local: avoids an import cycle

    player = state.players[player_id]
    unit = resolve_unit_variant(
        registry, player.faction, player.technologies, base_type,
        player.breakthrough_unlocked, player.breakthrough_flipped,
    )
    return unit.name if unit is not None else base_type


# ===================================================================================== Assail


def assail_ship_types(state: GameState, puppet: str) -> list[str]:
    """Non-fighter ship types the puppeted player has on the board."""
    found: dict[str, int] = {}
    for system in state.systems.values():
        for base_type, count in system.space_units.get(puppet, {}).items():
            if count > 0 and base_type != _FIGHTER and is_space_unit(base_type):
                found[base_type] = found.get(base_type, 0) + count
    return sorted(found)


def _assail_inputs(
    state: GameState, registry: StaticDataRegistry, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    return [oi.choice(
        "ship_type",
        f"Assail: a ship type of {_player_name(state, puppet)} - half of them are destroyed",
        [
            oi.option(base_type, _unit_label(state, registry, puppet, base_type))
            for base_type in assail_ship_types(state, puppet)
        ],
        always=True,
    )]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": ASSAIL_REVEAL}, covers=f"genericcards:{fm.ASSAIL}",
    condition=_is_target, decide=True, inputs=_assail_inputs, variant=PAX, label="Assail",
)
def assail_reveal(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Assail: the puppeted player destroys half (rounded up) of one non-fighter ship type."""
    puppet = str(ctx.get("puppet"))
    base_type = str(_params(ctx).get("ship_type") or "")
    if base_type not in assail_ship_types(state, puppet):
        raise ValueError("Choose a non-fighter ship type the puppeted player has on the board.")
    ships: list[tuple[str, int]] = [
        (position, count)
        for position, system in sorted(state.systems.items())
        for count in [system.space_units.get(puppet, {}).get(base_type, 0)]
        if count > 0
    ]
    total = sum(count for _, count in ships)
    to_destroy = (total + 1) // 2
    for position, count in ships:
        if to_destroy <= 0:
            break
        take = min(count, to_destroy)
        unit_ops.remove_units(
            state, state.systems[position], "space", puppet, base_type, take,
            UnitCause.DESTROYED,
        )
        to_destroy -= take
    ability_notes.note(
        state, player_id, f"abilities:{fm.MARIONETTES}",
        f"Assail: {_player_name(state, puppet)} destroys {(total + 1) // 2} "
        f"{_unit_label(state, _registry(), puppet, base_type)}",
    )


@on_event(
    GameEvent.FACTION_IN_PLAY, Moment.AFTER, _src(),
    covers=f"genericcards:{fm.ASSAIL}", condition=_entered, variant=PAX, label="Assail",
)
def assail_reveal_trigger(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Blade's Orchestra revealed Assail: each puppeted player resolves its reveal clause."""
    for puppet in fm.puppeted(state, player_id, fm.ASSAIL):
        if assail_ship_types(state, puppet):
            _fire(state, player_id, ASSAIL_REVEAL, puppet)


# "Apply +1 to the results of each of your combat and unit ability rolls against the puppeted
# player" is the official hook: register it for the PAX version.
register(
    rules_hooks.POINT_ROLL_VS_PLAYER, _src(), HookKind.MODIFY,
    covers=f"genericcards:{fm.ASSAIL}", variant=PAX,
)(fm.assail)

rules_hooks.declare_partial(
    f"genericcards:{fm.ASSAIL}",
    "flagship ability copy ('treat your flagship as if it had the text ability of a puppeted "
    "flagship') has no unit-ability proxy in core",
)


# =================================================================================== Enervate


def enervate_cards(state: GameState, puppet: str) -> list[int]:
    """The puppeted player's READY strategy cards."""
    player = state.players.get(puppet)
    if player is None:
        return []
    return [
        initiative
        for initiative in player.strategy_cards
        if initiative not in player.exhausted_strategy_cards
    ]


def _enervate_inputs(
    state: GameState, registry: StaticDataRegistry, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    return [oi.choice(
        "initiative",
        f"Enervate: {_player_name(state, puppet)}'s readied strategy card",
        [
            oi.option(
                initiative,
                registry_strategy_name(registry, initiative),
                ref=("strategy", initiative),
            )
            for initiative in enervate_cards(state, puppet)
        ],
        always=True,
    )]


def registry_strategy_name(registry: StaticDataRegistry, initiative: int) -> str:
    """Strategy card name from the registry (data, never a table in this module)."""
    from src.core.hooks import card_labels

    return card_labels.strategy_card_name(registry, initiative)


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": ENERVATE_REVEAL}, covers=f"genericcards:{fm.ENERVATE}",
    condition=_is_target, decide=True, inputs=_enervate_inputs, variant=PAX, label="Enervate",
)
def enervate_reveal(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Enervate: perform the puppeted player's readied strategy card; exhaust it; secondaries."""
    puppet = str(ctx.get("puppet"))
    initiative = _params(ctx).get("initiative")
    if isinstance(initiative, bool) or not isinstance(initiative, int):
        raise ValueError("Choose a readied strategy card ('initiative').")
    if initiative not in enervate_cards(state, puppet):
        raise ValueError("Choose a READY strategy card of the puppeted player.")
    strategic_action.begin_borrowed_primary(
        state, _registry(), player_id, initiative, card_owner=puppet,
    )


@on_event(
    GameEvent.FACTION_IN_PLAY, Moment.AFTER, _src(),
    covers=f"genericcards:{fm.ENERVATE}", condition=_entered, variant=PAX, label="Enervate",
)
def enervate_reveal_trigger(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Only the first puppeted player with a readied card (a primary cannot be doubled)."""
    for puppet in fm.puppeted(state, player_id, fm.ENERVATE):
        if enervate_cards(state, puppet):
            _fire(state, player_id, ENERVATE_REVEAL, puppet)
            return


# "perform the secondary without a token; Leadership: the primary instead" - official hooks.
register(
    rules_hooks.POINT_STRATEGY_SECONDARY_FREE, _src(), HookKind.PERMIT,
    covers=f"genericcards:{fm.ENERVATE}", variant=PAX,
)(fm.enervate_free)
register(
    rules_hooks.POINT_STRATEGY_SECONDARY_AS_PRIMARY, _src(), HookKind.PERMIT,
    covers=f"genericcards:{fm.ENERVATE}", variant=PAX,
)(fm.enervate_leadership)


# ===================================================================================== Siphon


def _siphon_inputs(
    state: GameState, registry: StaticDataRegistry, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    return [oi.choice(
        "relic",
        f"Siphon: take 1 of {_player_name(state, puppet)}'s relics",
        [oi.option(relic, relics.relic_label(relic)) for relic in state.players[puppet].relics],
        always=True,
    )]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": SIPHON_REVEAL}, covers=f"genericcards:{fm.SIPHON}",
    condition=_is_target, decide=True, inputs=_siphon_inputs, variant=PAX, label="Siphon",
)
def siphon_reveal(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Siphon: take 1 of the puppeted player's relics."""
    puppet = str(ctx.get("puppet"))
    relic = str(_params(ctx).get("relic") or "")
    if relic not in state.players[puppet].relics:
        raise ValueError("Choose a relic the puppeted player has.")
    relics.transfer(state, puppet, player_id, relic, registry=_registry())


@on_event(
    GameEvent.FACTION_IN_PLAY, Moment.AFTER, _src(),
    covers=f"genericcards:{fm.SIPHON}", condition=_entered, variant=PAX, label="Siphon",
)
def siphon_reveal_trigger(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    for puppet in fm.puppeted(state, player_id, fm.SIPHON):
        if state.players[puppet].relics:
            _fire(state, player_id, SIPHON_REVEAL, puppet)


# "When the puppeted player gains commodities, you gain an equal number of trade goods" - the
# official hook with the same condition, registered for the PAX version.
def _siphon_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    return str(ctx.get("player")) in fm.puppeted(state, player_id, fm.SIPHON)


on_event(
    GameEvent.COMMODITIES_GAINED, Moment.AFTER, _src(),
    condition=_siphon_ready, covers=f"genericcards:{fm.SIPHON}", variant=PAX, label="Siphon",
)(fm.siphon)


# ==================================================================================== Extract


def extract_pax_options(
    state: GameState, player_id: str, puppet: str
) -> list[str]:
    """Non-unit-upgrade, non-faction technologies of the puppeted player the Obsidian can gain."""
    registry = _registry()
    owned = set(state.players[player_id].technologies) | set(
        state.players[player_id].purged_technologies
    )
    options: list[str] = []
    for tech_id in state.players[puppet].technologies:
        tech = registry.technologies.get(tech_id)
        if tech is None or tech.faction or not tech.types or tech_id in owned:
            continue
        options.append(tech_id)
    return options


def _extract_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    return [oi.choice(
        "technology",
        f"Extract: a technology of {_player_name(state, puppet)} to return and gain",
        [
            oi.option(
                tech_id,
                registry.technologies[tech_id].name
                if tech_id in registry.technologies else tech_id,
            )
            for tech_id in extract_pax_options(state, player_id, puppet)
        ],
        always=True,
    )]


@on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _src(),
    where={"ability": EXTRACT_REVEAL}, covers=f"genericcards:{fm.EXTRACT}",
    condition=_is_target, decide=True, inputs=_extract_inputs, variant=PAX, label="Extract",
)
def extract_reveal_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Extract: the puppet returns 1 technology to its deck, then the Obsidian gains it."""
    puppet = str(ctx.get("puppet"))
    tech_id = str(_params(ctx).get("technology") or "")
    if tech_id not in extract_pax_options(state, player_id, puppet):
        raise ValueError(
            "Choose a non-unit-upgrade, non-faction technology the puppeted player owns."
        )
    technology.return_technology(state, puppet, tech_id)
    technology.grant_technology(state, player_id, tech_id)


def _extract_gain_ready(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    registry = _registry()
    tech_id = str(ctx.get("technology") or "")
    owner = str(ctx.get("player") or "")
    tech = registry.technologies.get(tech_id)
    player = state.players.get(player_id)
    return (
        player is not None
        and owner in fm.puppeted(state, player_id, fm.EXTRACT)
        and tech is not None
        and not tech.faction
        and tech_id not in player.technologies
        and tech_id not in player.purged_technologies
        and payment.can_pay(state, registry, player_id, "resources", _EXTRACT_COST)
    )


on_event(
    GameEvent.TECHNOLOGY_GAINED, Moment.AFTER, _src(),
    optional=True, condition=_extract_gain_ready, inputs=fm.extract_gain_inputs,
    covers=f"genericcards:{fm.EXTRACT}", variant=PAX, label="Extract: gain that technology",
)(fm.extract_gain)
