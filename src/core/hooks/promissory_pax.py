"""PAX (Black Spectrum) promissory notes (R67 §67.8 point 7, T-0119).

In a PAX game the fifteen Black Spectrum promissory notes replace their official namesakes
(``registry.variant_replaced``), so every official evaluator is off and each clause comes back
here for the replacement source (``variant="black_spectrum"``). The texts live in
the Black Spectrum promissory-note data (source ``black_spectrum``); the timing and the return of a
note are
handled by ``core/promissory_play.py``.

Clauses whose text repeats an official mechanism call the official function; only the
difference is new code (the same shape as ``firmament_pax.py``). Decisions recorded in the
ticket's ``## Decisions for review``:

* Support for the Throne keeps its control tokens in ``GameState.promissory_tokens`` (keyed by
  the note copy); a VP lost to an Absol agenda never touches them (user decision 2026-12-06).
* Military Support is offered at the strategy-card declaration window (primary) and at the
  ``STRATEGY_SECONDARY`` window (secondary), through the ``ms_secondary_window`` provider.
* Promise of Protection lets the note's holder name the exact Mentak cruiser/destroyer removed
  (there is no form for another player's unit removal in a note decision); it triggers against a
  player other than the Mentak.
* Ragh's Call lets the holder pick their own space dock (fallback: structure limits apply).
* Trade Convoys reduces the PRODUCTION total through the existing ``production.total_value``
  point; the product order itself is unchanged.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any, cast

from src.core import (
    ability_notes,
    active_effects,
    agenda_phase,
    board_graph,
    board_reinforcements,
    card_amounts,
    card_draw,
    command_tokens,
    economy,
    initiative_zero,
    map_string,
    objectives,
    production,
    promissory_notes,
    promissory_play,
    rules_hooks,
    technology,
    triggers,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState, Phase, WindowType
from src.core.hooks import promissory_generic
from src.core.hooks.factions import argent, firmament, letnev
from src.core.reaction_cards import OpenWindow, window_provider
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    HookKind,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.strategy_cards import common as strategy_common
from src.core.unit_catalog import is_space_dock
from src.core.unit_ops import UnitCause

PAX = variants.BLACK_SPECTRUM

# The overlay replaces the official note IN PLACE, so the template in play is the official id
# (``registry.variant_replaced`` holds ``promissory_notes:antivirus`` -> black_spectrum); the
# ``bsp_*`` ids are only the data entries. All registrations are variant-gated (R67.8).
ANTIVIRUS = "antivirus"
IFF = "iff"
FIRES = "fires"
GIFT = "gift"
MALEVOLENCY = "malevolency"
MS = "ms"
FAVOR = "favor"
POP = "pop"
RAGH = "ragh"
SPY_NET = "spynet"
AMBUSCADE = "ambuscade"
SUPPORT = "<color>_sftt"
TEKKLAR = "tekklar"
CONVOYS = "convoys"
WAR_FUNDING = "war_funding"

NOTES = (
    ANTIVIRUS, IFF, FIRES, GIFT, MALEVOLENCY, MS, FAVOR, POP, RAGH, SPY_NET, AMBUSCADE,
    SUPPORT, TEKKLAR, CONVOYS, WAR_FUNDING,
)

# Support for the Throne (PAX text): placed faceup only when received from the [color] player.
promissory_play.receive_from_owner(SUPPORT, variant=PAX)

# Global note effects that must run for EVERY player (the holder is not the source owner:
# Support for the Throne's colour, a returned note, the highest-initiative turn...).
_RULE = rules_hooks.declare_rule_source("pax:promissory_notes")

ANTIVIRUS_BAN = "promissory_notes:bsp_antivirus:ban"
TEKKLAR_BONUS = "promissory_notes:bsp_tekklar:bonus"
CONVOYS_REDUCE = "promissory_notes:bsp_convoys:reduce"
FAVOR_PREDICTION = "promissory_notes:bsp_favor:prediction"
FAVOR_PRODUCE = "pax_promissory_favor_produce"
SPY_SHOW = "pax_promissory_spynet_show"
SPY_PICK = "pax_promissory_spynet_pick"

_GROUND = frozenset({"infantry", "mech"})
_CRUISERS = ("cruiser", "destroyer")
_YES, _NO = "yes", "no"
_NONE = "none"


# --------------------------------------------------------------------------------- helpers


def _key(template: str) -> str:
    return promissory_play.effect_key(template)


def _amount(template: str, field: str) -> int:
    """A number printed on the note (``core.card_amounts`` - never a Python constant)."""
    return card_amounts.card_amount(_registry(), f"promissory_notes:{template}", field)


def _registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("The static data registry is not bound.")
    return cast(StaticDataRegistry, registry)


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _actor_is_source(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """A rule-source decision hook creates ONE offer: for the player named in the event."""
    del state
    return ctx.get("player") == player_id


def _player_name(state: GameState, player_id: str) -> str:
    player = state.players.get(player_id)
    return str(player.color) if player is not None and player.color else player_id


def _owner(params: Mapping[str, Any]) -> str:
    owner = params.get("__owner")
    if not isinstance(owner, str):
        raise ValueError("The owner of this promissory note is not in the game.")
    return owner


def _held(state: GameState, player_id: str, template: str) -> str | None:
    """Id of the copy of ``template`` in the player's hand, or ``None``."""
    player = state.players.get(player_id)
    if player is None:
        return None
    registry = _registry()
    for note_id in player.private.promissory_notes:
        try:
            found, _owner_id = promissory_play.resolve(state, registry, note_id)
        except ValueError:  # pragma: no cover - ids in a hand always resolve
            continue
        if found == template:
            return note_id
    return None


def _in_play(
    state: GameState,
    player_id: str,
    template: str,
    registry: StaticDataRegistry | None = None,
) -> list[tuple[str, str | None]]:
    return promissory_play.notes_in_play(
        state, registry or _registry(), player_id, template
    )


def _combat_opponent(state: GameState, player_id: str) -> str | None:
    combat = state.active_combat
    if combat is None:
        return None
    if combat.attacker == player_id:
        return combat.defender
    if combat.defender == player_id:
        return combat.attacker
    return None


def _note(state: GameState, player_id: str, template: str, detail: str, **kwargs: Any) -> None:
    ability_notes.note(state, player_id, _key(template), detail, **kwargs)


def _planet_name(registry: StaticDataRegistry, planet: str) -> str:
    card = registry.planets.get(planet)
    return card.name if card is not None and card.name else planet


def _planet_option(
    state: GameState, registry: StaticDataRegistry, planet: str
) -> dict[str, Any]:
    return oi.option(planet, _planet_name(registry, planet), ref=("planet", planet))


def _controlled_planets(state: GameState, player_id: str) -> list[str]:
    return sorted(
        planet
        for system in state.systems.values()
        for planet, owner in system.planet_owners.items()
        if owner == player_id
    )


def _system_of(state: GameState, planet: str) -> tuple[str, Any] | tuple[None, None]:
    for position, system in state.systems.items():
        if planet in system.planet_owners or planet in system.planet_units:
            return position, system
    return None, None


# ================================================================================= Antivirus
# "At the start of a combat round against a player other than the Nekro: Your opponent cannot
# play action cards during this combat round. Then, return this card to the Nekro player."


@promissory_play.condition(ANTIVIRUS, variant=PAX)
def _antivirus_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> str | None:
    combat = state.active_combat
    if combat is None or player_id not in (combat.attacker, combat.defender):
        return "Play Antivirus at the start of a combat round you fight in."
    opponent = _combat_opponent(state, player_id)
    if opponent is None:
        return "You have no opponent in this combat."
    if opponent == _owner_of(state, ANTIVIRUS):
        return "Antivirus is played against a player other than the Nekro."
    return None


@register_effect(_key(ANTIVIRUS), variant=PAX)
def antivirus(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Antivirus: the opponent cannot play action cards during this combat round."""
    opponent = _combat_opponent(state, player_id)
    if opponent is None:
        raise ValueError("Antivirus is played at the start of a combat round you fight in.")
    owner = _owner(params)
    active_effects.add_effect(
        state, ANTIVIRUS_BAN, Duration.COMBAT_ROUND, owner=opponent,
        data={"by": player_id},
    )
    _note(state, player_id, ANTIVIRUS, f"locks {_player_name(state, opponent)} out of action cards")
    note_id = str(params.get("__note") or "")
    if note_id:
        promissory_notes.return_from_hand(state, player_id, owner, note_id)


@register(rules_hooks.POINT_ACTION_CARDS_FORBIDDEN, _RULE,
          HookKind.FORBID, covers=_key(ANTIVIRUS), variant=PAX)
def _antivirus_ban(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> frozenset[str]:
    if active_effects.has_effect(state, player_id, ANTIVIRUS_BAN):
        return frozenset({"Antivirus: your opponent cannot play action cards this round."})
    return frozenset()


# ================================================================================= Creuss IFF
# "After you activate a system: During this tactical action, you treat systems that contain a
# non-delta wormhole as adjacent to each other; game effects cannot prevent you from using this
# ability. Apply +1 to the move value of each of your ships that starts its movement in a system
# that contains a wormhole. Then, return this card to the Creuss player."

IFF_ACTIVE = "promissory_notes:bsp_iff:active"


@promissory_play.condition(IFF, variant=PAX)
def _iff_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    if window.subject != player_id:
        return "Creuss Iff is played after you activate a system."
    if active_effects.has_effect(state, player_id, IFF_ACTIVE):
        return "Creuss Iff is already in effect for this tactical action."
    if _owner_of(state, IFF) is None:
        return "The Creuss player is not in the game."
    return None


@register_effect(_key(IFF), variant=PAX)
def creuss_iff(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Creuss Iff: wormhole systems are adjacent this action; +1 move from a wormhole system."""
    if state.active_player_id != player_id:
        raise ValueError("Creuss Iff is played during your own tactical action.")
    active_effects.add_effect(state, IFF_ACTIVE, Duration.TACTICAL_ACTION, owner=player_id)
    _note(state, player_id, IFF, "treats wormhole systems as adjacent this action")
    note_id = str(params.get("__note") or "")
    if note_id:
        promissory_notes.return_from_hand(state, player_id, _owner(params), note_id)


def _wormhole_systems(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Systems with a non-delta wormhole (Creuss' own delta wormholes do not count)."""
    return [
        position for position in state.systems
        if any(kind != "DELTA" for kind in board_graph.wormholes_at(state, registry, position))
    ]


@register(rules_hooks.POINT_MOVEMENT_EXTRA_ADJACENT, _RULE,
          HookKind.FORBID, covers=_key(IFF), variant=PAX)
def _iff_adjacent(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> frozenset[str]:
    """Every system with a NON-delta wormhole is adjacent to every other one - across types
    (the card says "systems that contain a non-delta wormhole", not "of the same type")."""
    if not active_effects.has_effect(state, player_id, IFF_ACTIVE):
        return frozenset()
    registry = _registry()
    position = str(ctx.get("position") or "")
    if not any(kind != "DELTA" for kind in board_graph.wormholes_at(state, registry, position)):
        return frozenset()
    return frozenset(
        other for other in _wormhole_systems(state, registry) if other != position
    )


@register(rules_hooks.POINT_MOVEMENT_MOVE_VALUE, _RULE,
          HookKind.MODIFY, covers=_key(IFF), variant=PAX)
def _iff_move(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """+1 for a ship that starts its movement in a system containing a wormhole."""
    if not active_effects.has_effect(state, player_id, IFF_ACTIVE):
        return 0
    position = str(ctx.get("from") or "")
    return 1 if board_graph.wormholes_at(state, _registry(), position) else 0


@register(rules_hooks.POINT_MOVEMENT_WORMHOLE_LAWS_IMMUNE, _RULE,
          HookKind.PERMIT, covers=_key(IFF), variant=PAX)
def _iff_unstoppable(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """"Game effects cannot prevent you from using this ability."""
    return active_effects.has_effect(state, player_id, IFF_ACTIVE)


# ==================================================================== Fires of the Gashlai
# "When you research the war sun unit upgrade technology: Ignore all of that technology's
# prerequisites. Then, return this card to the Muaat player."


def _is_war_sun_upgrade(registry: StaticDataRegistry, tech_id: str) -> bool:
    tech = registry.technologies.get(tech_id)
    return tech is not None and technology.upgraded_base_type(tech) == "warsun"


@promissory_play.condition(FIRES, variant=PAX)
def _fires_condition(
    state: GameState, registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    tech_id = str(window.ctx.get("technology") or "")
    if window.subject != player_id or not _is_war_sun_upgrade(registry, tech_id):
        return "Fires of the Gashlai is played when you research the war sun unit upgrade."
    if _held(state, player_id, FIRES) is None:
        return "You do not hold this note."
    return None


@register(rules_hooks.POINT_TECHNOLOGY_FREE_IGNORES, _RULE,
          HookKind.MODIFY, covers=_key(FIRES), variant=PAX)
def _fires_ignores(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """All missing prerequisite symbols of the war sun unit upgrade are ignored."""
    registry = _registry()
    tech_id = str(ctx.get("technology") or "")
    if not _is_war_sun_upgrade(registry, tech_id) or _held(state, player_id, FIRES) is None:
        return 0
    tech = registry.technologies[tech_id]
    return sum(technology.missing_prerequisites(state, registry, player_id, tech).values())


@on_event(GameEvent.TECHNOLOGY_RESEARCH, Moment.AFTER, _RULE, variant=PAX,
          covers=_key(FIRES), label="Fires of the Gashlai: return")
def fires_returns(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The note is spent by a real research of the war sun unit upgrade (not by gaining it)."""
    registry = _registry()
    if ctx.get("player") != player_id or not _is_war_sun_upgrade(
        registry, str(ctx.get("technology") or "")
    ):
        return
    note_id = _held(state, player_id, FIRES)
    if note_id is None:
        return
    template, owner = promissory_play.resolve(state, registry, note_id)
    if owner is not None and owner != player_id:
        promissory_notes.return_from_hand(state, player_id, owner, note_id)
        _note(state, player_id, template, "ignored the war sun upgrade's prerequisites")


# ============================================================================= Gift of Prescience
# "When you receive this card and you are not the Naalu player, place it faceup in your play area.
# At the end of the strategy phase, or after the turn of the highest-initiative player during the
# action phase, place the Naalu "0" token on your strategy card. You are first in the initiative
# order. The Naalu player cannot use their TELEPATHIC faction ability during this game round.
# Return this card to the Naalu player at the end of the status phase."

promissory_play.place_on_receive(GIFT, variant=PAX)
promissory_play.window_override(GIFT, [], variant=PAX)


def _gift_holders(
    state: GameState, exclude: str | None = None
) -> list[tuple[str, str, str | None]]:
    """``(holder, note id, owner)`` of every Gift of Prescience in a play area."""
    found: list[tuple[str, str, str | None]] = []
    for player_id in sorted(state.players):
        if player_id == exclude:
            continue
        for note_id, owner in _in_play(state, player_id, GIFT):
            found.append((player_id, note_id, owner))
    return found


def _gift_place(state: GameState, player_id: str) -> None:
    initiative_zero.place(state, player_id)


def _gift_holder(state: GameState) -> str | None:
    """The (single) holder of Gift of Prescience; deterministic if a save holds two copies."""
    holders = _gift_holders(state)
    return min((row[0] for row in holders), default=None)


@on_event(GameEvent.PHASE, Moment.END, _RULE, where={"phase": "strategy"}, variant=PAX,
          covers=_key(GIFT), label="Gift of Prescience")
def gift_strategy_phase(state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> None:
    """At the end of the strategy phase: the holder places the Naalu "0" token.

    ``initiative_zero.place`` moves the single token, so a token the Naalu placed with
    Telepathic earlier in the round comes to the Gift's holder (F_naalu telepathic; C_notes).
    """
    if state.phase is not Phase.STRATEGY:
        return
    holder = _gift_holder(state)
    if holder is None or initiative_zero.holder(state) == holder:
        return  # already first: no re-placement and no repeated feed note
    _gift_place(state, holder)
    _note(state, holder, GIFT, "is first in the initiative order")


@on_event(GameEvent.COMPONENT_GAINED, Moment.WHEN, _RULE, variant=PAX, covers=_key(GIFT),
          label="Gift of Prescience: received")
def gift_received_action_phase(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Received during the action phase: the gift applies at once (the only way to get it
    mid-action); the "0" token is placed when the card enters the play area."""
    if ctx.get("player") != player_id or state.phase is not Phase.ACTION:
        return
    if ctx.get("component") != _key(GIFT):
        return
    note_id = _held(state, player_id, GIFT)
    template, owner = (None, None)
    if note_id is not None:
        template, owner = promissory_play.resolve(state, _registry(), note_id)
    if template != GIFT or owner is None or owner == player_id:
        return
    if initiative_zero.holder(state) == player_id:
        return
    _gift_place(state, player_id)
    _note(state, player_id, GIFT, "is first in the initiative order")


def _highest_initiative(state: GameState, player_id: str) -> bool:
    """Highest initiative = the lowest number, the Naalu "0" token included."""
    mine = initiative_zero.initiative(state, player_id)
    if mine is None:
        return False
    others = [
        initiative_zero.initiative(state, pid)
        for pid in state.players if pid != player_id
    ]
    return all(value is None or mine <= value for value in others)


@on_event(GameEvent.TURN, Moment.END, _RULE, variant=PAX,
          covers=_key(GIFT), label="Gift of Prescience")
def gift_highest_turn(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """After the turn of the highest-initiative player (action phase): the same placement.

    TURN/END has no ``phase`` in its context (``turn_flow`` sends player/position), so the
    phase is read from the state, not from a ``where`` filter.
    """
    if state.phase is not Phase.ACTION:
        return
    if ctx.get("player") != player_id or not _highest_initiative(state, player_id):
        return
    holder = _gift_holder(state)
    if holder is None or initiative_zero.holder(state) == holder:
        return  # already first: no re-placement and no repeated feed note
    _gift_place(state, holder)
    _note(state, holder, GIFT, "is first in the initiative order")


@on_event(GameEvent.PHASE, Moment.END, _RULE, where={"phase": "status"}, variant=PAX,
          covers=_key(GIFT), label="Gift of Prescience: return")
def gift_returns(state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Return this card to the Naalu player at the end of the status phase."""
    for holder, note_id, owner in _gift_holders(state):
        if owner is None or owner == holder:
            promissory_notes.remove_from_play(state, holder, note_id)
        else:
            promissory_notes.return_from_play(state, holder, owner, note_id)


# ================================================================================= Malevolency
# "At the end of your tactical action:
# Spend 1 influence to give this card to your neighbor; you can use this ability even if you are
# the Obsidian player.
# At the end of the status phase, if this card is in your hand and you are not the Obsidian
# player, you must reveal it and remove 1 command token from your fleet pool. Then, take it back
# to your hand."

@promissory_play.condition(MALEVOLENCY, variant=PAX)
def _malevolency_condition_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    if window.ctx.get("player") != player_id:
        return "Malevolency is played at the end of your own tactical action."
    return firmament._malevolency_condition(state, registry, player_id, window)


@register_effect_inputs(_key(MALEVOLENCY), variant=PAX)
def malevolency_inputs_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    return firmament.malevolency_inputs(state, registry, player_id)


@register_effect(_key(MALEVOLENCY), variant=PAX)
def malevolency_give_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    firmament.malevolency_give(state, registry, player_id, params)


@on_event(GameEvent.PHASE, Moment.END, _RULE, where={"phase": "status"}, variant=PAX,
          covers=_key(MALEVOLENCY), label="Malevolency",
          condition=lambda state, pid, ctx: firmament._malevolency_holder(state, pid, ctx))
def malevolency_status(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Reveal the card, remove 1 fleet-pool token, keep it in your own hand.

    The holder test (in hand, not Obsidian) is the official ``firmament._malevolency_holder``,
    not a second copy here. The reveal is mandatory and public, so the note reports the number of
    tokens really removed (0 with an empty fleet pool, F_firmament x-malevolency 3).
    """
    wanted = _amount(MALEVOLENCY, "fleet_tokens")
    removed = min(wanted, command_tokens.fleet_pool_count(state, player_id))
    command_tokens.remove_fleet_tokens(state, player_id, wanted, "Malevolency")
    _note(
        state, player_id, MALEVOLENCY,
        f"revealed it and removed {removed} fleet-pool token(s)",
    )


# =============================================================================== Military Support
# "When the Sol player performs the primary or secondary ability of a strategy card: Place 2
# infantry from your reinforcements on any planet you control. Then, return this card to the Sol
# player."

promissory_play.any_subject(MS, variant=PAX)

MS_PLAYED = "promissory_notes:bsp_ms:played"


@promissory_play.condition(MS, variant=PAX)
def _ms_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    if window.subject != _owner_of(state, MS):
        return "Military Support is played when the Sol player performs a strategy card ability."
    if window.ctx.get("ability") not in (None, "primary", "secondary"):
        return "Military Support is played when the Sol player performs a strategy card ability."
    if active_effects.has_effect(state, player_id, MS_PLAYED):
        return "Military Support was already played in this timing window."
    if not _controlled_planets(state, player_id):
        return "You control no planet to place the infantry on."
    return None


def _owner_of(state: GameState, template: str) -> str | None:
    try:
        _template, owner = promissory_play.resolve(state, _registry(), template)
    except ValueError:
        return None
    return owner


@register_effect_inputs(_key(MS), variant=PAX)
def ms_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    planets = [
        _planet_option(state, registry, p) for p in _controlled_planets(state, player_id)
    ]
    return [
        oi.choice("planet", f"Planet for {_amount(MS, 'infantry')} infantry", planets,
                  always=True)
    ]


@window_provider
def ms_secondary_window(state: GameState) -> list[OpenWindow]:
    """The secondary ability of a strategy card is being resolved: "performs the secondary"."""
    registry = rules_hooks.bound_registry()
    if registry is None or registry.content_set != variants.PAX:
        return []  # no PAX window in an official game
    window = state.pending_window
    if window is None or window.window_type is not WindowType.STRATEGY_SECONDARY:
        return []
    player = window.current_responder
    if player not in state.players:
        return []
    return [
        OpenWindow(
            GameEvent.STRATEGIC_ACTION, Moment.WHEN,
            {"player": player, "ability": "secondary",
             "initiative": window.context.get("initiative", 0)},
        )
    ]


@register_effect(_key(MS), variant=PAX)
def military_support(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Military Support: place the card's infantry from reinforcements on a planet you control."""
    planet = str(params.get("planet") or "")
    if planet not in _controlled_planets(state, player_id):
        raise ValueError("Choose a planet you control.")
    position, system = _system_of(state, planet)
    if system is None:
        raise ValueError("Choose a planet you control.")
    amount = _amount(MS, "infantry")
    unit_ops.place_units(state, system, planet, player_id, "infantry", amount)
    active_effects.add_effect(state, MS_PLAYED, Duration.TURN, owner=player_id)
    _note(state, player_id, MS, f"placed {amount} infantry on {_planet_name(registry, planet)}",
          position=str(position), planet=planet, units={"infantry": amount})
    note_id = str(params.get("__note") or "")
    if note_id:
        promissory_notes.return_from_hand(state, player_id, _owner(params), note_id)


# =============================================================================== Political Favor
# "After an agenda is revealed: You cannot vote on this agenda. Predict aloud an outcome of this
# agenda. If your prediction is correct, you may produce 1 ship in any system that contains 1 or
# more of your space docks. Then, return this card to the Xxcha player."

promissory_play.any_subject(FAVOR, variant=PAX)


def _agenda_outcomes(state: GameState, registry: StaticDataRegistry) -> list[str]:
    agenda = state.agenda
    if agenda is None or agenda.agenda_id is None:
        return []
    return agenda_phase.candidate_outcomes(state, registry, agenda.kind)


@promissory_play.condition(FAVOR, variant=PAX)
def _favor_condition(
    state: GameState, registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    if window.event is not GameEvent.AGENDA_REVEALED:
        return "Political Favor is played after an agenda is revealed."
    if _agenda_outcomes(state, registry) == []:
        return "The agenda has no outcome to predict."
    if _owner_of(state, FAVOR) is None:
        return "The Xxcha player is not in the game."
    # No legal target (user 2026-12-08): the production clause names a system with the holder's
    # space dock, so a holder with no dock cannot be served by the note at all.
    if not _dock_systems(state, registry, player_id):
        return "You have no space dock in play to produce a ship in."
    return None


@register_effect_inputs(_key(FAVOR), variant=PAX)
def favor_inputs(
    state: GameState, registry: StaticDataRegistry, _player_id: str
) -> list[dict[str, Any]]:
    outcomes = [
        oi.option(outcome, _outcome_label(state, registry, outcome))
        for outcome in _agenda_outcomes(state, registry)
    ]
    return [oi.choice("outcome", "Outcome you predict", outcomes, always=True)]


def _outcome_label(state: GameState, registry: StaticDataRegistry, outcome: str) -> str:
    if outcome in state.players:
        return _player_name(state, outcome)
    planet = registry.planets.get(outcome)
    if planet is not None and planet.name:
        return planet.name
    return outcome.title()


@register_effect(_key(FAVOR), variant=PAX)
def political_favor(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Political Favor: cannot vote on this agenda; predicts an outcome (may produce if right)."""
    outcome = str(params.get("outcome") or "")
    if outcome not in _agenda_outcomes(state, registry):
        raise ValueError("Predict one of the agenda's outcomes.")
    owner = _owner(params)
    if owner not in state.players:
        raise ValueError("The Xxcha player is not in the game.")
    agenda_phase.block_voter(state, registry, player_id)
    active_effects.add_effect(
        state, FAVOR_PREDICTION, Duration.AGENDA, owner=player_id,
        data={"outcome": outcome},
    )
    _note(state, player_id, FAVOR, f"predicts {_outcome_label(state, registry, outcome)}")
    note_id = str(params.get("__note") or "")
    if note_id:
        promissory_notes.return_from_hand(state, player_id, owner, note_id)


def _dock_systems(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    return sorted(
        position
        for position, system in state.systems.items()
        if any(
            is_space_dock(base_type, registry) and count > 0
            for by_type in system.planet_units.values()
            for base_type, count in by_type.get(player_id, {}).items()
        )
    )


def _favor_decider(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


@on_event(GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING, _RULE, variant=PAX,
          covers=_key(FAVOR), label="Political Favor")
def favor_outcome(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The prediction is correct: the holder may produce 1 ship in a system with their dock."""
    if ctx.get("player") not in (None, player_id):
        return
    for effect in list(active_effects.effects_for(state, player_id, FAVOR_PREDICTION)):
        if effect.data.get("outcome") != ctx.get("outcome"):
            continue
        active_effects.remove_effect(state, effect.id)
        if not _dock_systems(state, _registry(), player_id):
            continue
        triggers.fire(
            state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
            ctx={"player": player_id, "ability": FAVOR_PRODUCE, "target": player_id},
        )


def favor_produce_inputs(
    state: GameState, registry: StaticDataRegistry, _decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    positions = _dock_systems(state, registry, _decider)
    options = [oi.option(pos, f"System {pos}") for pos in positions]
    options.append(oi.option(_NONE, "Do not produce"))
    return [oi.choice("position", "System with your space dock", options, always=True)]


def _favor_produce(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Open a free one-ship production in the chosen system (paid normally)."""
    if ctx.get("player") != player_id:
        return
    position = str(_params(ctx).get("position") or _NONE)
    if position == _NONE:
        return
    if position not in _dock_systems(state, _registry(), player_id):
        raise ValueError("Choose a system that contains 1 or more of your space docks.")
    from src.core.game_state import ProductionGrant  # local: avoids the state import cycle

    state.production_grant = ProductionGrant(
        player_id=player_id, position=position, units=_amount(FAVOR, "ships"), free=True,
        ships_only=True, source="Political Favor",
    )


on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _RULE,
    where={"ability": FAVOR_PRODUCE}, variant=PAX, covers=_key(FAVOR),
    decide=True, decider=_favor_decider, inputs=favor_produce_inputs,
    condition=_actor_is_source,
    label="Political Favor: produce",
)(_favor_produce)


# ============================================================================ Promise of Protection
# "At the start of a round of space combat against a player other than the Mentak: The Mentak
# player must remove 1 of their cruisers or destroyers from the game board. Then, you place 1
# ship of that type from your reinforcements in the active system. Then, return this card to the
# Mentak player."

POP_ACTIVE = "promissory_notes:bsp_pop:active"


def _mentak_ships(state: GameState, owner: str) -> list[tuple[str, str, str]]:
    """``(system, zone, base type)`` of the owner's cruisers and destroyers on the board."""
    found: list[tuple[str, str, str]] = []
    for position, system in sorted(state.systems.items()):
        zones: list[tuple[str, str, dict[str, int]]] = [
            (position, "space", system.space_units.get(owner, {}))
        ]
        zones += [
            (position, planet, by_player.get(owner, {}))
            for planet, by_player in system.planet_units.items()
        ]
        for pos, zone, units in zones:
            for base_type in _CRUISERS:
                if units.get(base_type, 0) > 0:
                    found.append((pos, zone, base_type))
    return found


def _mentak_ship_options(
    state: GameState, owner: str, *, holder: str | None = None
) -> list[dict[str, Any]]:
    """The owner's cruisers/destroyers; ``holder`` keeps only the types that player can place.

    A type the holder cannot place (no ship in reinforcements and none on the board) cannot be
    chosen, but the condition still names it differently from a Mentak player with no ship at all.
    """
    options: list[dict[str, Any]] = []
    for pos, zone, base_type in _mentak_ships(state, owner):
        if holder is not None and not board_reinforcements.can_place(state, holder, base_type):
            continue
        label = f"{base_type.title()} in {pos}" + (f"/{zone}" if zone != "space" else "")
        options.append(
            oi.option(f"{pos}|{zone}|{base_type}", label,
                      meta=oi.unit_meta(base_type, owner, None, None, 1))
        )
    return options


@promissory_play.condition(POP, variant=PAX)
def _pop_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> str | None:
    combat = state.active_combat
    if combat is None or combat.kind != "space":
        return "Promise of Protection is played at the start of a space combat round."
    opponent = _combat_opponent(state, player_id)
    owner = _owner_of(state, POP)
    if opponent is None or owner is None:
        return "You have no opponent in this combat."
    if opponent == owner:
        return "Promise of Protection is played against a player other than the Mentak."
    if not _mentak_ship_options(state, owner):
        return "The Mentak player has no cruiser or destroyer on the board."
    if not _mentak_ship_options(state, owner, holder=player_id):
        return (
            "You cannot place a cruiser or destroyer: none is left in your reinforcements and "
            "none can be taken from the board."
        )
    return None


@register_effect_inputs(_key(POP), variant=PAX)
def pop_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    owner = _owner_of(state, POP)
    if owner is None:
        return []
    ships = _mentak_ship_options(state, owner, holder=player_id)
    inputs = [
        oi.choice("ship", "Mentak cruiser or destroyer to remove", ships, always=True)
    ]
    for base_type in _CRUISERS:
        # The board swap is a choice, never forced (R_component_limitations): the field appears
        # only for the chosen type, and only when the pool is empty.
        values = [str(o["value"]) for o in ships if str(o["value"]).endswith(f"|{base_type}")]
        if not values or not board_reinforcements.needs_board_source(
            state, player_id, base_type
        ):
            continue
        sources = board_reinforcements.source_options(state, registry, player_id, base_type)
        if not sources:
            continue
        inputs.append(
            oi.choice(
                f"source_{base_type}",
                f"No {base_type} in your reinforcements - take one from the board?",
                [oi.option(_NONE, "Do not place it")]
                + [oi.option(value, label) for value, label in sources],
                when=oi.when_in("ship", *values),
            )
        )
    return inputs


@register_effect(_key(POP), variant=PAX)
def promise_of_protection(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Promise of Protection: the Mentak removes a cruiser/destroyer; you place one of that type.

    With the holder's pool empty the ship comes from their own board if they choose so; the
    removal+placement swap is never forced (R_component_limitations).
    """
    combat = state.active_combat
    owner = _owner(params)
    opponent = _combat_opponent(state, player_id)
    if combat is None or combat.kind != "space" or opponent is None or opponent == owner:
        raise ValueError(
            "Promise of Protection is played in a space combat against a player other than "
            "the Mentak."
        )
    raw = str(params.get("ship") or "")
    ship_position, _, rest = raw.partition("|")
    zone, _, base_type = rest.partition("|")
    system = state.systems.get(ship_position)
    if system is None or base_type not in _CRUISERS:
        raise ValueError("Choose one of the Mentak player's cruisers or destroyers.")
    active_system = state.systems.get(combat.position)
    if active_system is None:
        raise ValueError("The combat system is not on the map.")
    empty = board_reinforcements.needs_board_source(state, player_id, base_type)
    source = _NONE
    if empty:
        source = str(params.get(f"source_{base_type}") or _NONE)
        if source != _NONE and source not in board_reinforcements.board_sources(
            state, player_id, base_type
        ):
            raise ValueError(
                f"Choose one of your own {base_type}s from the board, or 'Do not place it'."
            )
    unit_ops.remove_units(state, system, zone, owner, base_type, 1, UnitCause.REMOVED)
    placed = 0
    note_position = ship_position  # the system the removed unit left
    detail = f"removed a Mentak {base_type} in {ship_position}"
    if not empty:
        board_reinforcements.place_unit(
            state, active_system, "space", player_id, base_type
        )
        placed = 1
        note_position = combat.position
        detail += f"; placed 1 {base_type}"
    elif source != _NONE:
        board_reinforcements.place_unit(
            state, active_system, "space", player_id, base_type, source=source
        )
        placed = 1
        note_position = source.partition("|")[0]
        detail += f"; took your {base_type} from {note_position}"
    active_effects.add_effect(state, POP_ACTIVE, Duration.COMBAT_ROUND, owner=player_id)
    _note(state, player_id, POP, detail, position=note_position, victim=owner,
          lost={base_type: 1}, units={base_type: 1} if placed else {})
    note_id = str(params.get("__note") or "")
    if note_id:
        promissory_notes.return_from_hand(state, player_id, owner, note_id)


# ================================================================================= Ragh's Call
# "After you gain control of a planet other than Mecatol Rex that is not controlled by the Saar
# player: Remove 1 of your space docks from the game board and place it on that planet. Then,
# return this card to the Saar player."


def _own_docks(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[str]:
    return sorted(
        planet
        for system in state.systems.values()
        for planet, by_player in system.planet_units.items()
        if any(
            is_space_dock(base_type, registry) and count > 0
            for base_type, count in by_player.get(player_id, {}).items()
        )
    )


@promissory_play.condition(RAGH, variant=PAX)
def _ragh_condition(
    state: GameState, registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    planet = str(window.ctx.get("planet") or "")
    position = str(window.ctx.get("position") or "")
    system = state.systems.get(position)
    owner = _owner_of(state, RAGH)
    if window.subject != player_id or system is None or planet not in system.planet_owners:
        return "Ragh's Call is played after you gain control of a planet."
    if map_string.is_mecatol_system(state.systems[position].system_id if position else None):
        return "Ragh's Call does not work on Mecatol Rex."
    previous = window.ctx.get("previous")
    if owner is not None and previous == owner:
        return "Ragh's Call does not work on a planet controlled by the Saar player."
    docks = [dock for dock in _own_docks(state, registry, player_id) if dock != planet]
    if not docks:
        return "You have no space dock on the board to move."
    problem = strategy_common.structure_problem(
        state, player_id, planet, "spacedock", from_board=True
    )
    if problem is not None:
        return problem
    return None


def _control_window(state: GameState) -> dict[str, Any]:
    """Context of the open "you gained control of a planet" window (the note's form input)."""
    from src.core import reaction_cards

    for window in reaction_cards.open_windows(state):
        if window.event is GameEvent.PLANET_CONTROL_GAINED:
            return dict(window.ctx)
    return {}


@register_effect_inputs(_key(RAGH), variant=PAX)
def ragh_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    planet = str(_control_window(state).get("planet") or "")
    docks = [dock for dock in _own_docks(state, registry, player_id) if dock != planet]
    return [
        oi.choice("dock", "Your space dock to move",
                  [_planet_option(state, registry, p) for p in docks], always=True)
    ]


@register_effect(_key(RAGH), variant=PAX)
def ragh_call(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Ragh's Call: move one of your space docks onto the planet you just gained."""
    window = params.get("__window")
    ctx: Mapping[str, Any] = window.get("ctx", {}) if isinstance(window, Mapping) else {}
    planet = str(ctx.get("planet") or "")
    position = str(ctx.get("position") or "")
    if planet not in _controlled_planets(state, player_id):
        raise ValueError("Ragh's Call works on a planet you just gained control of.")
    dock = str(params.get("dock") or "")
    docks = [d for d in _own_docks(state, registry, player_id) if d != planet]
    if dock not in docks:
        raise ValueError("Choose one of your space docks on the game board.")
    source_position, source_system = _system_of(state, dock)
    dest_system = state.systems.get(position)
    if source_system is None or dest_system is None:
        raise ValueError("Choose one of your space docks on the game board.")
    problem = strategy_common.structure_problem(
        state, player_id, planet, "spacedock", from_board=True
    )
    if problem is not None:
        raise ValueError(problem)
    unit_ops.transfer_units(
        state, source_system, dock, dest_system, planet, player_id, "spacedock", 1,
        UnitCause.MOVED,
    )
    _note(state, player_id, RAGH, f"moved a space dock to {_planet_name(registry, planet)}",
          position=position, planet=planet)
    note_id = str(params.get("__note") or "")
    if note_id:
        promissory_notes.return_from_hand(state, player_id, _owner(params), note_id)


# =================================================================================== Spy Net
# "At the start of your turn: The Yssaril player shows you 2 action cards from their hand. Take 1
# of those cards and discard the other. Then, return this card to the Yssaril player."

SPY_PLAYED = "promissory_notes:bsp_spynet:played"


@promissory_play.condition(SPY_NET, variant=PAX)
def _spy_condition(
    state: GameState, registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    if window.subject != player_id:
        return "Spy Net is played at the start of your turn."
    if active_effects.has_effect(state, player_id, SPY_PLAYED):
        return "Spy Net was already played in this timing window."
    owner = _owner_of(state, SPY_NET)
    if owner is None:
        return "The Yssaril player is not in the game."
    amount = _amount(SPY_NET, "cards")
    if len(state.players[owner].private.action_cards) < amount:
        return f"The Yssaril player has fewer than {amount} action cards."
    del registry
    return None


@register_effect(_key(SPY_NET), variant=PAX)
def spy_net(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Spy Net: the Yssaril chooses 2 cards to show; the holder takes 1 and the other is discarded.

    Step 1: the Yssaril's decision (``SPY_SHOW``, decider = the note owner).
    Step 2: the holder's pick of the 2 shown cards (``SPY_PICK``).
    """
    owner = _owner(params)
    if owner not in state.players:
        raise ValueError("The Yssaril player is not in the game.")
    amount = _amount(SPY_NET, "cards")
    if len(state.players[owner].private.action_cards) < amount:
        raise ValueError(f"The Yssaril player has fewer than {amount} action cards.")
    active_effects.add_effect(state, SPY_PLAYED, Duration.TURN, owner=player_id)
    _note(state, player_id, SPY_NET, f"sees {amount} action cards of {_player_name(state, owner)}")
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=owner,
        ctx={"player": owner, "ability": SPY_SHOW, "target": player_id,
             "holder": player_id, "owner": owner},
    )


def _spy_show_decider(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["owner"])


def spy_show_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    owner = str(ctx.get("owner") or decider)
    if owner not in state.players:
        return []
    amount = _amount(SPY_NET, "cards")
    # Every card counts, so two copies of one action card are two showable cards (C_notes). Each
    # copy gets its own option id (``offer_inputs.option`` needs unique ids); the value stays the
    # card id, which is what the effect reads.
    seen: Counter[str] = Counter()
    cards = []
    for card in state.players[owner].private.action_cards:
        seen[card] += 1
        cards.append(_action_card_option(registry, card, option_id=f"{card}#{seen[card]}"))
    return [
        oi.multi("cards", f"{_player_name(state, owner)}: choose {amount} cards to show",
                 cards, amount, amount)
    ]


@on_event(GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _RULE,
          where={"ability": SPY_SHOW}, variant=PAX, covers=_key(SPY_NET),
          decide=True, decider=_spy_show_decider, inputs=spy_show_inputs,
          condition=_actor_is_source,
          label="Spy Net: show 2 action cards")
def spy_net_show(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The Yssaril player chooses the two cards that are shown."""
    if ctx.get("player") != player_id:
        return
    owner = str(ctx.get("owner") or player_id)
    amount = _amount(SPY_NET, "cards")
    chosen = [str(card) for card in _params(ctx).get("cards") or ()]
    if len(chosen) != amount:
        raise ValueError(f"Choose exactly {amount} action cards to show.")
    # Cards, not names: showing two copies of one action card takes two cards from the hand.
    left = Counter(state.players[owner].private.action_cards)
    for card in chosen:
        if left[card] <= 0:
            raise ValueError("Choose action cards from your hand.")
        left[card] -= 1
    holder = str(ctx.get("holder") or ctx.get("target") or "")
    triggers.fire(
        state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=holder,
        ctx={"player": holder, "ability": SPY_PICK, "target": holder,
             "owner": owner, "cards": chosen},
    )


def _spy_decider(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


def _action_card_option(
    registry: StaticDataRegistry, card: str, *, option_id: str | None = None
) -> dict[str, Any]:
    from src.core.components import ComponentCategory

    card_def = registry.catalog.get(ComponentCategory.ACTION_CARD, card)
    name = getattr(card_def, "name", None)
    return oi.option(card, str(name or card), option_id=option_id, ref=("actionCard", card))


def spy_pick_inputs(
    state: GameState, registry: StaticDataRegistry, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    owner = str(ctx.get("owner") or "")
    hand = (
        state.players[owner].private.action_cards if owner in state.players else []
    )
    cards = [str(card) for card in ctx.get("cards") or () if card in hand]
    # Two shown copies of one card are one choice: taking "that card" is the same card either way.
    options = [_action_card_option(registry, card) for card in dict.fromkeys(cards)]
    return [oi.choice("card", f"{_player_name(state, owner)}'s shown action cards: take 1",
                      options, always=True)]


@on_event(GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _RULE,
          where={"ability": SPY_PICK}, variant=PAX, covers=_key(SPY_NET),
          decide=True, decider=_spy_decider, inputs=spy_pick_inputs,
          condition=_actor_is_source,
          label="Spy Net: take 1 action card")
def spy_net_pick(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Take one of the two shown cards; the other is discarded."""
    if ctx.get("player") != player_id:
        return
    owner = str(ctx.get("owner") or "")
    shown = [str(card) for card in ctx.get("cards") or ()]
    card = str(_params(ctx).get("card") or "")
    if card not in shown or card not in state.players[owner].private.action_cards:
        raise ValueError("Take one of the two shown action cards.")
    card_draw.transfer_action_card(state, owner, player_id, card)
    other = list(shown)
    other.remove(card)  # one copy taken; every other shown card (even a duplicate) is discarded
    if other:
        card_draw.discard_chosen_action_cards(state, owner, other)


# ========================================================================= Strike Wing Ambuscade
# The official effect text is unchanged; the PAX clause only limits the target to units not
# controlled by the Argent player.

def _ambuscade_opponent(state: GameState, player_id: str) -> str | None:
    """The player whose units the roll is made against, when the engine knows it."""
    combat = state.active_combat
    if combat is not None and player_id in (combat.attacker, combat.defender):
        return _combat_opponent(state, player_id)
    invasion = state.invasion
    if invasion is not None:
        system = state.systems.get(invasion.position)
        owners = {
            owner for owner in (system.planet_owners.values() if system is not None else ())
            if owner != invasion.attacker
        }
        if len(owners) == 1:
            return next(iter(owners))
    return None


def ambuscade_pax_blocked(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> bool:
    """PAX Ambuscade cannot react for ``player_id``'s roll when the units it is made
    against are controlled by the Argent player (the PAX clause). The opponent is read
    from public state (the combat's other side, or the single invasion planet owner
    other than the attacker); ``None`` (unknown) never blocks. Shared by the note's
    condition and the protective-pause public filter (T-0401)."""
    try:
        _template, owner = promissory_play.resolve(state, registry, AMBUSCADE)
    except (KeyError, ValueError):
        return False
    return owner is not None and _ambuscade_opponent(state, player_id) == owner


@promissory_play.condition(AMBUSCADE, variant=PAX)
def _ambuscade_condition_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    refusal = argent._ambuscade_condition(state, registry, player_id, window)
    if refusal is not None:
        return refusal
    if ambuscade_pax_blocked(state, registry, player_id):
        return "Strike Wing Ambuscade is played against units not controlled by the Argent player."
    return None


@register_effect(_key(AMBUSCADE), variant=PAX)
def strike_wing_ambuscade_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    argent.strike_wing_ambuscade(state, registry, player_id, params)


# ================================================================================= Tekklar Legion
# "At the start of a ground combat against a player other than the N'orr: Apply +1 to the result
# of each of your units' combat rolls during this combat. If you are the active player, apply an
# additional +1. Then, return this card to the N'orr player."


@promissory_play.condition(TEKKLAR, variant=PAX)
def _tekklar_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> str | None:
    combat = state.active_combat
    if combat is None or combat.kind != "ground":
        return "Tekklar Legion is played at the start of an invasion (ground) combat."
    if player_id not in (combat.attacker, combat.defender):
        return "You are not in this ground combat."
    opponent = _combat_opponent(state, player_id)
    if opponent is None:
        return "You have no opponent in this ground combat."
    if opponent == _owner_of(state, TEKKLAR):
        return "Tekklar Legion is played against a player other than the N'orr."
    return None


@register_effect(_key(TEKKLAR), variant=PAX)
def tekklar_legion(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Tekklar Legion PAX: +1 to your rolls; +1 more while you are the active player."""
    active_effects.add_effect(
        state, TEKKLAR_BONUS, Duration.COMBAT, owner=player_id,
        data={"extra": state.active_player_id == player_id},
    )
    extra = " (+1 more: active player)" if state.active_player_id == player_id else ""
    _note(state, player_id, TEKKLAR, f"+1 to your combat rolls{extra}")
    note_id = str(params.get("__note") or "")
    if note_id:
        promissory_notes.return_from_hand(state, player_id, _owner(params), note_id)


@register(rules_hooks.POINT_COMBAT_ROLL_MODIFIER, _RULE,
          HookKind.MODIFY, covers=_key(TEKKLAR), variant=PAX)
def _tekklar_modifier(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> int:
    base = _amount(TEKKLAR, "bonus")
    active = _amount(TEKKLAR, "active_bonus")
    total = 0
    for effect in active_effects.effects_for(state, player_id, TEKKLAR_BONUS):
        total += base + (active if effect.data.get("extra") else 0)
    return total


# ================================================================================= Trade Convoys
# "When 1 or more of your units use PRODUCTION: You may reduce the combined PRODUCTION value of
# these units by up to 3, to a minimum of 0. For each point reduced, gain 1 commodity. Then,
# return this card to the Hacan player."


@promissory_play.condition(CONVOYS, variant=PAX)
def _convoys_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, window: OpenWindow
) -> str | None:
    if window.subject != player_id or window.event is not GameEvent.PRODUCTION_USED:
        return "Trade Convoys is played when your units use PRODUCTION."
    if state.production_used > 0 or active_effects.has_effect(state, player_id, CONVOYS_REDUCE):
        return "Trade Convoys is played before the first unit of this production."
    if production.production_limit(state, None, _registry(), player_id) <= 0:
        return "You have no PRODUCTION to reduce."
    return None


@register_effect_inputs(_key(CONVOYS), variant=PAX)
def convoys_inputs(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    limit = production.production_limit(state, None, _registry(), player_id)
    amount = _amount(CONVOYS, "reduction")
    return [
        oi.number("reduce", "PRODUCTION to give up (1 commodity each)", 0, min(amount, limit),
                  hint="The units produce that much less; each point gives 1 commodity.")
    ]


@register_effect(_key(CONVOYS), variant=PAX)
def trade_convoys(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Trade Convoys: trade up to the card's PRODUCTION amount for commodities."""
    limit = production.production_limit(state, None, registry, player_id)
    chosen = int(params.get("reduce") or 0)
    amount = _amount(CONVOYS, "reduction")
    reduced = max(0, min(chosen, limit, amount))
    # A 0 reduction is a legal play: the card returns and no commodity is gained (C_notes).
    # The reduction belongs to THIS production: it must survive every split order of the same
    # step (the capacity is consumed, not refunded) and end with it - a tactical production at
    # the end of the action, a card-granted one at "finish" (``_convoys_grant_finished``).
    active_effects.add_effect(
        state, CONVOYS_REDUCE, Duration.TACTICAL_ACTION, owner=player_id,
        data={"amount": reduced},
    )
    gained = economy.gain_commodities(
        state, player_id, reduced * _amount(CONVOYS, "commodity")
    )
    _note(state, player_id, CONVOYS, f"-{reduced} PRODUCTION, +{gained} commodities")
    note_id = str(params.get("__note") or "")
    if note_id:
        promissory_notes.return_from_hand(state, player_id, _owner(params), note_id)


@register(rules_hooks.POINT_PRODUCTION_TOTAL_VALUE, _RULE,
          HookKind.MODIFY, covers=_key(CONVOYS), variant=PAX)
def _convoys_reduction(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> int:
    return -sum(
        int(effect.data.get("amount") or 0)
        for effect in active_effects.effects_for(state, player_id, CONVOYS_REDUCE)
    )


@register(rules_hooks.POINT_PRODUCTION_FINISHED, _RULE, HookKind.PERSISTENT,
          covers=_key(CONVOYS), variant=PAX)
def _convoys_grant_finished(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The card-granted production window ends (produced or skipped): the reduction ends too."""
    active_effects.remove_by_key(state, CONVOYS_REDUCE, owner=player_id)


# ================================================================================= War Funding
# "After you roll dice during space combat against a player other than the Letnev: You may reroll
# any number of your dice. Then, return this card to the Letnev player."

promissory_play.any_subject(WAR_FUNDING, variant=PAX)


@promissory_play.condition(WAR_FUNDING, variant=PAX)
def _war_funding_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> str | None:
    combat = state.active_combat
    if combat is None or combat.kind != "space":
        return "War Funding is played in your space combat."
    opponent = _combat_opponent(state, player_id)
    if opponent is None:
        return "War Funding is played in your space combat."
    if opponent == _owner_of(state, WAR_FUNDING):
        return "War Funding is played against a player other than the Letnev."
    if not letnev._dice_window_open(state):
        return "Play it after you roll, before hits are assigned."
    if active_effects.has_effect(state, player_id, letnev.WAR_FUNDING_PLAYED):
        return "War Funding was already played this combat round."
    return None


@register_effect_inputs(_key(WAR_FUNDING), variant=PAX)
def war_funding_inputs(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    own = letnev._dice_options(state, player_id)
    return [oi.multi("dice", "Your dice to reroll", own, 0, len(own))]


@register_effect(_key(WAR_FUNDING), variant=PAX)
def war_funding_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    letnev.war_funding(state, registry, player_id, params)


# ==================================================================== Support for the Throne
# "When you receive this card from the [color] player, place it faceup in your play area.
# After the "Score Objectives" step, if this card has no tokens and your own "Support for the
# Throne" is not in the [color] player's play area, place 1 of your control tokens on it, or 2
# if no other "Support for the Throne" has a token.
# This card gives you 1 victory point for each token.
# If the [color] player is eliminated, or if you activate a system that contains any of their
# units, discard the tokens and return this card to that player."


def _sftt_holders(
    state: GameState, registry: StaticDataRegistry | None = None
) -> list[tuple[str, str, str | None]]:
    found: list[tuple[str, str, str | None]] = []
    for player_id in sorted(state.players):
        for note_id, owner in _in_play(state, player_id, SUPPORT, registry):
            found.append((player_id, note_id, owner))
    return found


def _sftt_tokens(state: GameState, note_id: str) -> list[str]:
    return list(state.promissory_tokens.get(note_id, []))


def _set_sftt_tokens(state: GameState, note_id: str, tokens: list[str]) -> None:
    if tokens:
        state.promissory_tokens = {**state.promissory_tokens, note_id: tokens}
    else:
        state.promissory_tokens = {
            key: value for key, value in state.promissory_tokens.items() if key != note_id
        }


def _own_sftt_given_away(state: GameState, holder: str, owner: str) -> bool:
    """Is the holder's OWN Support for the Throne in the owner's play area (mutual exchange)?"""
    if holder == owner:
        return False
    return any(
        note_owner == holder for _note_id, note_owner in _in_play(state, owner, SUPPORT)
    )


def _other_copy_has_token(state: GameState, note_id: str) -> bool:
    """Does any OTHER Support for the Throne copy have a control token (P18)?

    Every copy counts, including other copies in the holder's own play area.
    """
    registry = _registry()
    for other_id, tokens in state.promissory_tokens.items():
        if other_id == note_id or not tokens:
            continue
        try:
            template, _owner = promissory_play.resolve(state, registry, other_id)
        except ValueError:
            continue
        if template == SUPPORT:
            return True
    return False


@on_event(GameEvent.STATUS_STEP, Moment.WHEN, _RULE,
          where={"step": "reveal_public_objective"}, variant=PAX, covers=_key(SUPPORT),
          label="Support for the Throne")
def support_tokens(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """After the Score Objectives step: place control tokens and gain 1 VP per token."""
    if player_id not in state.players:
        return
    for holder, note_id, owner in _sftt_holders(state):
        if holder != player_id or owner is None or owner not in state.players:
            continue
        if _sftt_tokens(state, note_id):
            continue
        if _own_sftt_given_away(state, holder, owner):
            continue  # your own SftT in the colour player's area blocks the tokens
        tokens = _sftt_tokens(state, note_id)
        tokens.append(holder)
        if not _other_copy_has_token(state, note_id):
            tokens.append(holder)
        _set_sftt_tokens(state, note_id, tokens)
        objectives.award_points(state, holder, len(tokens), source=objectives.SOURCE_SFTT)
        _note(state, holder, SUPPORT, f"placed {len(tokens)} control token(s), +{len(tokens)} VP")


def _sftt_lose(state: GameState, holder: str, note_id: str, owner: str | None) -> None:
    tokens = _sftt_tokens(state, note_id)
    if tokens:
        objectives.award_points(state, holder, -len(tokens), source=objectives.SOURCE_SFTT)
        _note(
            state, holder, SUPPORT,
            f"discarded {len(tokens)} control token(s), lost {len(tokens)} VP",
        )
    _set_sftt_tokens(state, note_id, [])
    if note_id in state.players[holder].promissory_notes_in_play:
        if owner is None or owner not in state.players:
            promissory_notes.remove_from_play(state, holder, note_id)
        else:
            promissory_notes.return_from_play(state, holder, owner, note_id)


@on_event(GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, _RULE, variant=PAX, covers=_key(SUPPORT),
          label="Support for the Throne: lost on activation")
def support_activation(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Activating a system with the colour player's units loses the VPs and returns the card."""
    if ctx.get("player") != player_id:
        return
    system = state.systems.get(str(ctx.get("position") or ""))
    for holder, note_id, owner in _sftt_holders(state):
        if holder != player_id or owner is None:
            continue
        if not promissory_generic.has_units(system, owner):
            continue
        _sftt_lose(state, holder, note_id, owner)


def settle_eliminated(
    state: GameState, registry: StaticDataRegistry, owner_id: str
) -> None:
    """The colour player is eliminated: every holder loses the tokens and the card (R67.5 D1).

    Called by ``elimination._settle_notes`` BEFORE the card is moved, so the holder is found and
    loses VP equal to the tokens. A no-op outside PAX (no tokens exist) and for other owners.
    """
    if registry.variant_replaced.get(_key(SUPPORT)) != PAX:
        return
    for holder, note_id, owner in _sftt_holders(state, registry):
        if owner == owner_id:
            _sftt_lose(state, holder, note_id, owner_id)
    # Safety: a token entry whose card is already gone still costs its holder the VPs.
    for note_id, tokens in list(state.promissory_tokens.items()):
        if not tokens:
            continue
        try:
            template, owner = promissory_play.resolve(state, registry, note_id)
        except ValueError:  # pragma: no cover - token entries always name a real note
            continue
        if template != SUPPORT or owner != owner_id:
            continue
        lost = len(tokens)
        for token_holder in dict.fromkeys(tokens):
            objectives.award_points(
                state, token_holder, -lost, source=objectives.SOURCE_SFTT
            )
            _note(
                state, token_holder, SUPPORT,
                f"discarded {lost} control token(s), lost {lost} VP",
            )
        _set_sftt_tokens(state, note_id, [])




