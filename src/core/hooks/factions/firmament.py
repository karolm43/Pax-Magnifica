"""The Firmament / The Obsidian - every faction component of both sides (RULES.md 62.30).

One module serves both factions (``faction_support.MODULE_VARIANTS``): the Firmament becomes the
Obsidian mid-game (Puppets of the Blade -> ``core/faction_flip.become`` -> The Blade's
Orchestra). Texts in docstrings are quotes from the assets (``catalog.faction_bundle("firmament")``
/ ``("obsidian")``, plot cards = generic cards ``cardType: plot``). Rulings:
``docs/rules_tirules/F_firmament.md``.

Engine points used/added: plot cards ``core/plots.py`` (hand / play area / control tokens /
reveal), PERMIT ``objectives.foreign_secrets`` (``objectives.foreign_secret_owner``, status kind
``plot``, action-phase claims), FORBID ``objectives.secret_planets`` (``objective_progress.View``),
MODIFY ``combat.roll_vs_player`` (combat, AFB, SPACE CANNON, BOMBARDMENT), ``COMMODITIES_GAINED``,
the ``transporting`` flag of ``movement.pass_foreign_ships``, ``strategy.secondary_as_primary``
for Leadership, ``fracture.move_ingress``, ``breakthrough.add_trade_goods``, unresearchable
technologies (``technology.is_unresearchable``). "Auto" only for payments (user decision
2026-11-27).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any, Literal

from src.core import (
    ability_notes,
    active_effects,
    board_graph,
    breakthrough,
    card_amounts,
    coexistence,
    command_tokens,
    control,
    destruction,
    economy,
    exhaust,
    faction_components,
    faction_flip,
    fracture,
    invasion,
    leaders,
    objectives,
    payment,
    plots,
    promissory_notes,
    promissory_play,
    rules_hooks,
    ship_roles,
    technology,
    triggers,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.activity import ORCHESTRA_EFFECT, SEETHE_EFFECT
from src.core.damage import damaged_count, set_damaged
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.hooks import card_labels
from src.core.hooks.card_helpers import place_from_reinforcements
from src.core.neighbors import neighbors_of
from src.core.production import reinforcements_left
from src.core.reaction_cards import OpenWindow
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_COMBAT_ROLL_MODIFIER,
    POINT_MOVEMENT_MOVE_VALUE,
    POINT_MOVEMENT_PASS_FOREIGN_SHIPS,
    POINT_OBJECTIVES_FOREIGN_SECRETS,
    POINT_OBJECTIVES_SECRET_PLANETS,
    POINT_ROLL_VS_PLAYER,
    POINT_SPACE_CANNON_OFFENSE_IMMUNE,
    POINT_STRATEGY_SECONDARY_AS_PRIMARY,
    POINT_STRATEGY_SECONDARY_FREE,
    SOURCE_BREAKTHROUGH,
    SOURCE_EFFECT,
    SOURCE_FACTION,
    SOURCE_LEADER,
    SOURCE_TECHNOLOGY,
    SOURCE_UNIT,
    HookKind,
    HookSource,
    declare_rule_source,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.state_grid import grid_from_state
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

FACTION = "firmament"
OBSIDIAN = "obsidian"
# abilities
PLOTS_WITHIN = "plotsplots"
PUPPETS = "puppetsoftheblade"
NOCTURNE = "nocturne"
ORCHESTRA = "bladesorchestra"
MARIONETTES = "marionettes"
# technologies (double-sided)
SPLITTER_F, SPLITTER_O = "planesplitter-firm", "planesplitter-obs"
PARASITE_F, PARASITE_O = "parasite-firm", "parasite-obs"
# leaders
AGENT_F, COMMANDER_F, HERO_F = "firmamentagent", "firmamentcommander", "firmamenthero"
AGENT_O, COMMANDER_O, HERO_O = "obsidianagent", "obsidiancommander", "obsidianhero"
# promissory notes
BLACK_OPS, MALEVOLENCY = "blackops", "malevolency"
# units / breakthroughs
FLAGSHIP_F, FLAGSHIP_O = "firmament_flagship", "obsidian_flagship"
MECH_F, MECH_O = "firmament_mech", "obsidian_mech"
SOWING, REAPING = "firmamentbt", "obsidianbt"
# plot cards (generic cards, ``core/plots.plot_deck``)
ENERVATE, SIPHON, SEETHE, ASSAIL, EXTRACT = "enervate", "siphon", "seethe", "assail", "extract"

# follow-up decisions (FACTION_ABILITY_USED ``ability``)
PLACE_PLOT = "firmament:place_plot"
BLACK_OPS_TOKENS = "firmament:black_ops_tokens"
SEETHE_REVEAL = "obsidian:seethe_reveal"
SEETHE_STATUS = "obsidian:seethe_status"
EXTRACT_REVEAL = "obsidian:extract_reveal"
VIPER_CHOICE = "firmament:viper_coexist"

MYRU_EFFECT = f"leaders:{AGENT_F}:moving"  # Myru Vos: the active player's moving ships
HERO_AREAS = f"leaders:{HERO_F}"  # KeyMoment areas (``firmament_coil``)
ORCHESTRA_AREAS = ORCHESTRA_EFFECT  # board FX areas (``obsidian_orchestra`` / ``_marionette``)
HOLLOW_AREAS = f"leaders:{HERO_O}"  # KeyMoment areas (``obsidian_eternity``)

_ANY_PLAYER = declare_rule_source("firmament:any_player")
_SKIP = "none"  # Black Ops: the Firmament places no plot (ruling o-black-ops 1)
_NEW = "new"  # Sharsiss: the plot card just placed
_SPACE = "space"
_SOWING_MAX = 3  # "up to 3 of your trade goods"
_BLACK_OPS_TG = 2  # "gain 2 trade goods"
_BLACK_OPS_TOKENS = 2  # "gain 2 command tokens"
_EXTRACT_COST = 4  # "spend 4 resources"
_MALEVOLENCY_COST = 1  # "Spend 1 influence"
_POOL_NAMES = {"tactical": "Tactic", "fleet": "Fleet", "strategic": "Strategy"}


def _registry() -> StaticDataRegistry:
    registry: StaticDataRegistry | None = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data is not loaded.")
    return registry


def _grid(state: GameState) -> HexGrid:
    return board_graph.bound_grid() or grid_from_state(state, _registry())


def _params(ctx: Mapping[str, Any]) -> Mapping[str, Any]:
    params = ctx.get("params")
    return params if isinstance(params, Mapping) else {}


def _fire(state: GameState, player_id: str, ctx: dict[str, Any]) -> None:
    """A follow-up decision of ``ctx["target"]`` (FACTION_ABILITY_USED, decide)."""
    triggers.fire(state, GameEvent.FACTION_ABILITY_USED, Moment.AFTER, subject=player_id,
                  ctx={"player": player_id, **ctx})


def _is_target(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("target") == player_id


def _player_name(state: GameState, player_id: str) -> str:
    return card_labels.describe_player(state, _registry(), player_id)


def _planet_name(planet: str) -> str:
    return card_labels.planet_name(_registry(), planet)


def _player_option(state: GameState, player_id: str) -> dict[str, Any]:
    return oi.option(player_id, _player_name(state, player_id))


def _plot_option(plot: str) -> dict[str, Any]:
    return oi.option(plot, plots.plot_name(_registry(), plot), ref=("plot", plot))


def _tech_option(tech_id: str) -> dict[str, Any]:
    tech = _registry().technologies.get(tech_id)
    return oi.option(tech_id, tech.name if tech is not None else tech_id, ref=("tech", tech_id))


def faction_player(state: GameState, faction: str = FACTION) -> str | None:
    return next((p for p, ps in sorted(state.players.items()) if ps.faction == faction), None)


def _planet_position(state: GameState, planet: str) -> str | None:
    return next((p for p, s in state.systems.items() if planet in s.planet_owners), None)


def _home_systems(state: GameState) -> set[str]:
    return {
        positions[0] for positions in board_graph.home_positions_by_player(
            state, _registry()
        ).values() if positions
    }


def _ships_in(state: GameState, player_id: str, position: str) -> bool:
    system = state.systems.get(position)
    return system is not None and any(
        n > 0 and is_space_unit(bt) for bt, n in system.space_units.get(player_id, {}).items()
    )


def _has_units(state: GameState, player_id: str, position: str) -> bool:
    system = state.systems.get(position)
    if system is None:
        return False
    if any(n > 0 for n in system.space_units.get(player_id, {}).values()):
        return True
    return any(n > 0 for by in system.planet_units.values() for n in by.get(player_id, {}).values())


_Kind = Literal["influence", "resources"]


def _pay_inputs(
    state: GameState, player_id: str, kind: _Kind, cost: int, hint: str
) -> list[dict[str, Any]]:
    """A payment (planets + trade goods); "Auto" is allowed for spending (2026-11-27)."""
    return payment.payment_inputs(
        state, _registry(), player_id, kind, cost, hint=hint
    )


def _can_pay(state: GameState, player_id: str, kind: _Kind, cost: int) -> bool:
    return payment.can_pay(state, _registry(), player_id, kind, cost)


def _pay(state: GameState, player_id: str, params: Mapping[str, Any], kind: _Kind, cost: int
         ) -> None:
    payment.pay_cost(state, _registry(), player_id, params, kind, cost)


# ================================================================================== Setup


@on_event(GameEvent.FACTION_IN_PLAY, Moment.WHEN, HookSource(SOURCE_FACTION, FACTION),
          label="Plots Within Plots: plot cards")
def deal_plots(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Setup: the Firmament takes its plot cards (hidden - plots-within-plots/4)."""
    player = state.players[player_id]
    if ctx.get("player") != player_id or player.private.plot_hand or player.plots:
        return
    plots.deal_hand(state, _registry(), player_id)


# ====================================================================== Plots Within Plots


@register(POINT_OBJECTIVES_FOREIGN_SECRETS, HookSource(SOURCE_FACTION, FACTION), HookKind.PERMIT,
          covers=f"abilities:{PLOTS_WITHIN}")
def score_foreign(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    """Plots Within Plots: You can score secret objectives already scored by other players if you
    fulfill their requirements; this does not count against your secret objective limit or the
    number you can score in a round. (User decision 2026-12-07, F_firmament plots-within-plots 4:
    the plot card goes into the play area, so the player needs one in its hand.)"""
    return bool(state.players[player_id].private.plot_hand)


def _foreign_scored(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(ctx.get("foreign"))


@on_event(GameEvent.OBJECTIVE_SCORED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
          condition=_foreign_scored, covers=f"abilities:{PLOTS_WITHIN}",
          label="Plots Within Plots")
def plots_within_plots(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Plots Within Plots: When you score another player's secret objective: Do not gain a
    victory point; instead, place a facedown plot card into your play area with that player's
    control token on it. (The plot is the Firmament's choice from the hand.)"""
    owner = str(ctx.get("foreign"))
    ability_notes.note(state, player_id, f"abilities:{PLOTS_WITHIN}",
                       f"scores {_player_name(state, owner)}'s secret objective")
    if plots.hand(state, player_id):
        _fire(state, player_id, {"ability": PLACE_PLOT, "target": player_id, "token": owner,
                                 "source": f"abilities:{PLOTS_WITHIN}"})


def place_inputs(
    state: GameState, _registry_: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = [_plot_option(p) for p in plots.hand(state, decider)]
    token = _player_name(state, str(ctx.get("token")))
    if ctx.get("optional"):
        options.append(oi.option(_SKIP, "Do not place a plot"))
    return [oi.choice("plot", f"Plot card to place facedown with {token}'s control token",
                      options, always=True)]


@on_event(GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_FACTION, FACTION),
          where={"ability": PLACE_PLOT}, condition=_is_target, decide=True, inputs=place_inputs,
          label="Place a plot card")
def place_plot(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    plot = str(_params(ctx).get("plot") or "")
    if plot == _SKIP and ctx.get("optional"):
        ability_notes.note(state, player_id, str(ctx.get("source")), "places no plot card")
        return
    token = str(ctx.get("token"))
    plots.place(state, player_id, plot, token)
    # Public note for the faction signature (RULES.md 64.5): which plot stays hidden - only the
    # pinned player's home is named (where the rival's control token comes from).
    pinned = state.players.get(token)
    ability_notes.note(state, player_id, str(ctx.get("source")), "places a plot card",
                       position=pinned.home_position if pinned is not None else None)


# ===================================================================== Puppets of the Blade


@faction_components.blocker("ability", PUPPETS)
def _puppets_blocker(state: GameState, _registry_: StaticDataRegistry, player_id: str
                     ) -> str | None:
    if not plots.in_play(state, player_id):
        return "You need at least 1 plot card in your play area."
    return None


@register_effect(f"abilities:{PUPPETS}")
def puppets_of_the_blade(
    state: GameState, registry: StaticDataRegistry, player_id: str, _params_: Mapping[str, Any]
) -> None:
    """Puppets of the Blade: If you have at least 1 plot card in your play area, gain the
    following ability: ACTION: Purge The Firmament's faction sheet, leaders, planet cards, and
    promissory note. Then, gain all of the faction components for The Obsidian."""
    if _puppets_blocker(state, registry, player_id) is not None:
        raise ValueError("You need at least 1 plot card in your play area.")
    faction_flip.become(state, registry, player_id, OBSIDIAN)
    ability_notes.note(state, player_id, f"abilities:{PUPPETS}", "becomes The Obsidian")


# ==================================================================== The Blade's Orchestra


def _entered(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(ctx.get("previous"))


@on_event(GameEvent.FACTION_IN_PLAY, Moment.AFTER, HookSource(SOURCE_FACTION, OBSIDIAN),
          condition=_entered, covers=f"abilities:{ORCHESTRA}", label="The Blade's Orchestra")
def blades_orchestra(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The Blade's Orchestra: When this faction comes into play: Flip your home system,
    double-sided faction components, and all of your in-play plot cards. Then, ready Cronos
    Hollow and Tallin Hollow if you control them. (Home system and components: ``faction_flip``;
    "When this card is revealed" plots resolve as the Obsidian's decisions.)"""
    registry = _registry()
    revealed = plots.reveal_all(state, player_id)
    faction = registry.factions[OBSIDIAN]
    player = state.players[player_id]
    exhaust.ready_planets(
        state, player_id, [p for p in faction.home_planets if p in player.controlled_planets]
    )
    areas = {str(ctx.get("position") or player.home_position or ""): "obsidian_orchestra"}
    for card in revealed:
        for pid in card.tokens:
            home = state.players[pid].home_position if pid in state.players else None
            if home:
                areas.setdefault(home, "obsidian_marionette")
        if card.plot == SEETHE:
            for pid in card.tokens:
                if seethe_planets(state, pid):
                    _fire(state, player_id, {"ability": SEETHE_REVEAL, "target": player_id,
                                             "puppet": pid})
        elif card.plot == EXTRACT:
            for pid in card.tokens:
                if extract_options(state, player_id, pid):
                    _fire(state, player_id, {"ability": EXTRACT_REVEAL, "target": player_id,
                                             "puppet": pid})
    areas.pop("", None)
    active_effects.add_effect(state, ORCHESTRA_AREAS, Duration.TURN, owner=player_id,
                              data={"areas": areas, "silent": True})


# ============================================================================= Marionettes


def puppeted(state: GameState, player_id: str, plot: str) -> list[str]:
    """Marionettes: The player or players whose control tokens are on each plot card are the
    puppeted players for that plot. (Only revealed plots have effects.)"""
    # A plot's owner is always a real player (user decision 2026-12-14, T-0556): a side that is
    # not in ``state.players`` (the neutral units) can never own a plot.
    player = state.players.get(player_id)
    if player is None or player.faction != OBSIDIAN:
        return []
    return plots.puppeted(state, player_id, plot)


rules_hooks.declare_data_driven(f"abilities:{MARIONETTES}")
rules_hooks.declare_data_driven(f"abilities:{NOCTURNE}")  # setup filter (FactionDef.is_playable)


# --- Enervate


@register(POINT_STRATEGY_SECONDARY_FREE, HookSource(SOURCE_FACTION, OBSIDIAN), HookKind.PERMIT,
          covers=f"genericcards:{ENERVATE}")
def enervate_free(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Enervate: You can perform the secondary abilities of the puppeted player's strategy cards
    without spending command tokens."""
    return str(ctx.get("owner") or "") in puppeted(state, player_id, ENERVATE)


@register(POINT_STRATEGY_SECONDARY_AS_PRIMARY, HookSource(SOURCE_FACTION, OBSIDIAN),
          HookKind.PERMIT, covers=f"genericcards:{ENERVATE}")
def enervate_leadership(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Enervate: for "Leadership," you can perform the primary ability instead."""
    return int(ctx.get("initiative") or 0) == 1 and (
        str(ctx.get("owner") or "") in puppeted(state, player_id, ENERVATE)
    )


# --- Siphon


def _siphon_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return str(ctx.get("player")) in puppeted(state, player_id, SIPHON)


@on_event(GameEvent.COMMODITIES_GAINED, Moment.AFTER, HookSource(SOURCE_FACTION, OBSIDIAN),
          condition=_siphon_ready, covers=f"genericcards:{SIPHON}", label="Siphon")
def siphon(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Siphon: When the puppeted player gains commodities, you gain an equal number of trade
    goods."""
    amount = int(ctx.get("amount") or 0)
    economy.gain_trade_goods(state, player_id, amount)
    ability_notes.note(state, player_id, f"abilities:{MARIONETTES}",
                       f"Siphon: gains {amount} trade good(s)")


# --- Seethe


def seethe_planets(state: GameState, puppet: str) -> list[str]:
    """Non-home planets the puppeted player controls (with units on them to destroy)."""
    homes = _home_systems(state)
    found: list[str] = []
    for position, system in sorted(state.systems.items()):
        if position in homes:
            continue
        for planet, owner in sorted(system.planet_owners.items()):
            if owner == puppet and any(
                n > 0 for by in system.planet_units.get(planet, {}).values() for n in by.values()
            ):
                found.append(planet)
    return found


def seethe_inputs(
    state: GameState, _registry_: Any, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    options = [
        oi.option(p, card_labels.describe_planet(state, _registry(), p), meta={"planet": p})
        for p in seethe_planets(state, puppet)
    ]
    return [oi.choice("planet", f"Seethe: {_player_name(state, puppet)}'s planet - destroy all "
                      "units on it (click a planet)", options, always=True)]


_SEETHE_REVEAL_TAG = "obsidian_seethe_reveal"
_SEETHE_STATUS_TAG = "obsidian_seethe_status"
_PARASITE_O_TAG = "obsidian_neural_parasite"


def _planet_counts(state: GameState, position: str, planet: str) -> dict[str, dict[str, int]]:
    """Every player's units on the planet (base type -> count, empty types dropped)."""
    system = state.systems.get(position)
    if system is None:
        return {}
    return {
        holder: {base_type: n for base_type, n in sorted(units.items()) if n > 0}
        for holder, units in sorted(system.planet_units.get(planet, {}).items())
    }


@on_event(GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_FACTION, OBSIDIAN),
          where={"ability": SEETHE_REVEAL}, condition=_is_target, decide=True,
          inputs=seethe_inputs, covers=f"genericcards:{SEETHE}", label="Seethe")
def seethe_reveal(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Seethe: When this card is revealed, destroy all units on a non-home planet controlled by
    the puppeted player. (⚠️ ASSUMPTION 62.30: every player's units on it.)"""
    planet = str(_params(ctx).get("planet") or "")
    if planet not in seethe_planets(state, str(ctx.get("puppet"))):
        raise ValueError("Choose a non-home planet the puppeted player controls.")
    position = _planet_position(state, planet)
    assert position is not None
    _seethe_reveal_run(state, {"planet": planet, "position": position, "owner": player_id})


def _seethe_reveal_run(state: GameState, resume: Mapping[str, Any]) -> bool:
    """Destroys every unit on the planet, one owner at a time; each owner's ground forces ask the
    one destruction point first, so a PAX X-89 may keep half of them (T-0240).

    ``resume["done"]`` = owners whose removals are finished (the paused one included), so the
    continuation re-enters the loop after the answer. The effect's ``units`` are measured from the
    board (before minus now), so a unit X-89 saved is not named as destroyed.
    """
    planet = str(resume.get("planet") or "")
    position = str(resume.get("position") or "")
    owner_id = str(resume.get("owner") or "")
    if state.systems.get(position) is None or not planet:
        return False
    before = {
        str(holder): {str(base_type): int(n) for base_type, n in units.items()}
        for holder, units in (resume.get("before") or {}).items()
    } or _planet_counts(state, position, planet)
    done = [str(holder) for holder in resume.get("done") or ()]
    paused = str(resume.get("paused") or "")
    if paused and paused not in done:  # the pause's removals ran before this continuation
        done.append(paused)
    for holder in sorted(before):
        if holder in done:
            continue
        system = state.systems.get(position)
        if system is None:
            return False
        units = {
            base_type: n
            for base_type, n in system.planet_units.get(planet, {}).get(holder, {}).items()
            if n > 0
        }
        ground_types = ship_roles.ground_types(state, holder)
        ground = {bt: n for bt, n in sorted(units.items()) if bt in ground_types}
        for base_type, count in sorted(units.items()):
            if base_type in ground_types:
                continue
            unit_ops.remove_units(
                state, system, planet, holder, base_type, count, UnitCause.DESTROYED
            )
        if ground:
            step = {
                "tag": _SEETHE_REVEAL_TAG,
                "planet": planet,
                "position": position,
                "owner": owner_id,
                "before": before,
                "done": list(done),
                "paused": holder,
            }
            if destruction.destroy(state, position, planet, holder, ground, resume=step):
                return True
        done.append(holder)
    lost = _seethe_lost(state, position, planet, before)
    # Public facts (RULES.md 62.30/64.4): the burnt planet and the units that vanished.
    active_effects.add_effect(
        state, SEETHE_EFFECT, Duration.TURN, owner=owner_id,
        data={"areas": {position: "obsidian_seethe"}, "planets": [planet], "units": lost,
              "silent": True},
    )
    ability_notes.note(state, owner_id, f"abilities:{MARIONETTES}",
                       f"destroys {sum(lost.values())} unit(s) on {_planet_name(planet)}",
                       planet=planet, lost=lost)
    return False


def _seethe_lost(
    state: GameState, position: str, planet: str, before: Mapping[str, Mapping[str, int]]
) -> dict[str, int]:
    """What really left the planet (``before`` minus the board), per base type."""
    system = state.systems.get(position)
    lost: dict[str, int] = {}
    for holder, units in before.items():
        for base_type, count in units.items():
            left = unit_ops.count_in_zone(system, planet, holder, base_type)
            gone = max(0, int(count) - left)
            if gone:
                lost[base_type] = lost.get(base_type, 0) + gone
    return lost


@destruction.register_continuation(_SEETHE_REVEAL_TAG)
def _continue_seethe_reveal(
    state: GameState, _grid: HexGrid, _registry_: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes Seethe on reveal after an X-89 owner's answer (T-0240)."""
    _seethe_reveal_run(state, resume)
    return state


def infantry_targets(state: GameState, puppet: str) -> list[tuple[str, str]]:
    """``(position, zone)`` with the puppeted player's infantry (any system)."""
    found: list[tuple[str, str]] = []
    for position, system in sorted(state.systems.items()):
        if system.space_units.get(puppet, {}).get("infantry", 0) > 0:
            found.append((position, _SPACE))
        for planet, by in sorted(system.planet_units.items()):
            if by.get(puppet, {}).get("infantry", 0) > 0:
                found.append((position, planet))
    return found


def _infantry_options(state: GameState, owner: str, targets: list[tuple[str, str]]
                      ) -> list[dict[str, Any]]:
    return [
        oi.option(f"{position}|{zone}", f"{unit_name(state, _registry(), owner, 'infantry')} - "
                  f"{_planet_name(zone) if zone != _SPACE else position}",
                  meta=oi.unit_at(state, owner, "infantry", position=position,
                                  planet=None if zone == _SPACE else zone))
        for position, zone in targets
    ]


def _destroy_infantry(
    state: GameState,
    owner: str,
    value: str,
    allowed: list[tuple[str, str]],
    *,
    resume: Mapping[str, Any],
) -> bool:
    """Destroys 1 infantry of ``owner`` in ``value`` = ``"<system>|<zone>"``; ``True`` = paused.

    On a planet the ground force asks the one destruction point first, so a PAX X-89 owner may keep
    it (T-0240); in space nothing asks. The caller writes its note only when this returns False -
    after the answer at a paused site, through its continuation.
    """
    position, _, zone = value.partition("|")
    if (position, zone) not in allowed:
        raise ValueError("Choose one of the infantry shown on the map.")
    system = state.systems.get(position)
    if system is None:
        return False
    if zone == _SPACE:
        unit_ops.remove_units(state, system, zone, owner, "infantry", 1, UnitCause.DESTROYED)
        return False
    return destruction.destroy(state, position, zone, owner, {"infantry": 1}, resume=resume)


def _seethe_status_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return any(infantry_targets(state, p) for p in puppeted(state, player_id, SEETHE))


@on_event(GameEvent.PHASE, Moment.START, HookSource(SOURCE_FACTION, OBSIDIAN),
          where={"phase": "status"}, condition=_seethe_status_ready,
          covers=f"genericcards:{SEETHE}", label="Seethe")
def seethe_status(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Seethe: At the start of the status phase, destroy 1 of the puppeted player's infantry in
    any system. (One per puppeted player; the infantry is the Obsidian's map pick.)"""
    for pid in puppeted(state, player_id, SEETHE):
        if infantry_targets(state, pid):
            _fire(state, player_id, {"ability": SEETHE_STATUS, "target": player_id,
                                     "puppet": pid})


def seethe_status_inputs(
    state: GameState, _registry_: Any, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    options = _infantry_options(state, puppet, infantry_targets(state, puppet))
    return [oi.choice("unit", f"Seethe: {_player_name(state, puppet)}'s infantry to destroy",
                      options, always=True)]


@on_event(GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_FACTION, OBSIDIAN),
          where={"ability": SEETHE_STATUS}, condition=_is_target, decide=True,
          inputs=seethe_status_inputs, covers=f"genericcards:{SEETHE}", label="Seethe")
def seethe_destroy(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    puppet = str(ctx.get("puppet"))
    _seethe_status_run(state, {
        "owner": player_id,
        "puppet": puppet,
        "unit": str(_params(ctx).get("unit") or ""),
        "allowed": [f"{p}|{z}" for p, z in infantry_targets(state, puppet)],
    })


def _seethe_status_run(state: GameState, resume: Mapping[str, Any]) -> None:
    """Destroys 1 of the puppeted player's infantry; on a planet a PAX X-89 may keep it (T-0240).

    The note is written ONCE, after the removal: when the point pauses, the head returns right
    away and the continuation writes it. ``before`` - the count at the pause - is stored in the
    resume, so a declined answer (one unit gone) and an answer that keeps the unit are told apart.
    """
    owner_id = str(resume.get("owner") or "")
    puppet = str(resume.get("puppet") or "")
    value = str(resume.get("unit") or "")
    allowed: list[tuple[str, str]] = []
    for item in resume.get("allowed") or ():
        picked_position, _, picked_zone = str(item).partition("|")
        allowed.append((picked_position, picked_zone))
    position, _, zone = value.partition("|")
    if resume.get("paused"):  # the pause's removal ran before this continuation
        before = int(resume.get("before") or 0)
    else:
        before = unit_ops.count_in_zone(state.systems.get(position), zone, puppet, "infantry")
        step = {
            "tag": _SEETHE_STATUS_TAG,
            "owner": owner_id,
            "puppet": puppet,
            "unit": value,
            "allowed": [f"{p}|{z}" for p, z in allowed],
            "before": before,
            "paused": True,
        }
        if _destroy_infantry(state, puppet, value, allowed, resume=step):
            return  # the continuation writes the note after the answer
    left = unit_ops.count_in_zone(state.systems.get(position), zone, puppet, "infantry")
    if left < before:
        detail = f"destroys 1 of {_player_name(state, puppet)}'s infantry"
    else:
        detail = f"{_player_name(state, puppet)}'s infantry survives (X-89 Bacterial Weapon)"
    ability_notes.note(state, owner_id, f"abilities:{MARIONETTES}", detail,
                       planet=None if zone == _SPACE else zone)


@destruction.register_continuation(_SEETHE_STATUS_TAG)
def _continue_seethe_status(
    state: GameState, _grid: HexGrid, _registry_: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes Seethe's status-phase infantry after an X-89 owner's answer (T-0240)."""
    _seethe_status_run(state, resume)
    return state


# --- Assail


@register(POINT_ROLL_VS_PLAYER, HookSource(SOURCE_FACTION, OBSIDIAN), HookKind.MODIFY,
          covers=f"genericcards:{ASSAIL}")
def assail(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """Assail: Apply +1 to the results of each of your combat and unit ability rolls against the
    puppeted player."""
    return 1 if str(ctx.get("opponent") or "") in puppeted(state, player_id, ASSAIL) else 0


def assail_modifier(
    state: GameState,
    roller: str,
    opponent: str | None,
    *,
    without_owner_unit_sources: bool = False,
) -> int:
    """Assail's own share of a ``roll_vs`` sum (T-0448 review): the pure hook's value, or 0
    when the rolling unit ignores its owner's faction abilities (PAX Tyrant's Lament)."""
    # Assail only ever applies between two real players: the neutral side can never own a
    # plot and can never be a puppeted player (user decision 2026-12-14, T-0556).
    if (
        without_owner_unit_sources or not opponent
        or roller not in state.players or opponent not in state.players
    ):
        return 0
    return int(assail(state, roller, {"opponent": opponent}))


_ASSAIL_ROLL_LABELS = {
    "combat": "combat",
    "afb": "AFB",
    "space_cannon": "Space Cannon",
    "bombardment": "Bombardment",
}


def note_assail(
    state: GameState,
    roller: str,
    opponent: str | None,
    roll_kind: str,
    count: int,
    modifier: int,
) -> None:
    """One Activity note for a roll group Assail's +1 touched (T-0448, user decision 2026-12-13).

    Called once per roll group AFTER its dice are rolled, with the group's dice count and
    Assail's own share of the modifier actually applied (``assail_modifier``; 0 when a unit
    ignores the owner's faction abilities). The MODIFY hook above stays pure; this writes the public
    ``genericcards:assail`` ability note (both content sets register the same hook).
    """
    if (
        modifier <= 0 or count <= 0 or not opponent
        or roller not in state.players or opponent not in state.players
    ):
        return
    if opponent not in puppeted(state, roller, ASSAIL):
        return
    label = _ASSAIL_ROLL_LABELS.get(roll_kind, roll_kind)
    noun = "roll" if count == 1 else "rolls"
    ability_notes.note(
        state, roller, f"genericcards:{ASSAIL}",
        f"+1 to {count} {label} {noun} against {_player_name(state, opponent)}",
    )


# --- Extract


def _non_faction(tech_id: str) -> bool:
    tech = _registry().technologies.get(tech_id)
    return tech is not None and not tech.faction


def extract_options(state: GameState, player_id: str, puppet: str) -> list[str]:
    """Non-faction technologies the puppeted player owns that the Obsidian does not."""
    own = set(state.players[player_id].technologies) | set(
        state.players[player_id].purged_technologies
    )
    return [t for t in state.players[puppet].technologies if _non_faction(t) and t not in own]


def extract_inputs(
    state: GameState, _registry_: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    puppet = str(ctx.get("puppet"))
    options = [_tech_option(t) for t in extract_options(state, decider, puppet)]
    return [oi.choice("technology", f"Extract: gain 1 of {_player_name(state, puppet)}'s "
                      "technologies", options, always=True)]


@on_event(GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_FACTION, OBSIDIAN),
          where={"ability": EXTRACT_REVEAL}, condition=_is_target, decide=True,
          inputs=extract_inputs, covers=f"genericcards:{EXTRACT}", label="Extract")
def extract_reveal(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Extract: When this card is revealed, gain 1 non-faction technology owned by the puppeted
    player."""
    tech = str(_params(ctx).get("technology") or "")
    if tech not in extract_options(state, player_id, str(ctx.get("puppet"))):
        raise ValueError("Choose a non-faction technology the puppeted player owns.")
    technology.grant_technology(state, player_id, tech)


def _extract_gain_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    tech = str(ctx.get("technology") or "")
    owner = str(ctx.get("player") or "")
    return (
        owner in puppeted(state, player_id, EXTRACT) and _non_faction(tech)
        and tech not in state.players[player_id].technologies
        and tech not in state.players[player_id].purged_technologies
        and _can_pay(state, player_id, "resources", _EXTRACT_COST)
    )


def extract_gain_inputs(
    state: GameState, _registry_: Any, decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    tech = _registry().technologies.get(str(ctx.get("technology")))
    name = tech.name if tech is not None else str(ctx.get("technology"))
    return _pay_inputs(state, decider, "resources", _EXTRACT_COST,
                       f"Extract: spend {_EXTRACT_COST} resources to gain {name}.")


@on_event(GameEvent.TECHNOLOGY_GAINED, Moment.AFTER, HookSource(SOURCE_FACTION, OBSIDIAN),
          optional=True, condition=_extract_gain_ready, inputs=extract_gain_inputs,
          covers=f"genericcards:{EXTRACT}", label="Extract: gain that technology")
def extract_gain(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Extract: When the puppeted player gains a non-faction technology, you may spend 4
    resources to gain that technology."""
    _pay(state, player_id, _params(ctx), "resources", _EXTRACT_COST)
    technology.grant_technology(state, player_id, str(ctx.get("technology")))


# ============================================================================ Planesplitter


def _splitter_gained(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and ctx.get("technology") == SPLITTER_F


@on_event(GameEvent.TECHNOLOGY_GAINED, Moment.AFTER, HookSource(SOURCE_TECHNOLOGY, SPLITTER_F),
          condition=_splitter_gained, covers=f"technologies:{SPLITTER_F}",
          label="Planesplitter")
def planesplitter_firmament(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Planesplitter (Firmament): When you gain this card, put The Fracture into play. Flip this
    card if the Obsidian faction is in play. (Already in play - no effect, o-planesplitter 1;
    no breakthrough synergy: 1 ingress per colour.)"""
    fracture.put_into_play(state, _registry(), _grid(state), player_id, None)


def ingress_sources(state: GameState) -> list[str]:
    return sorted(p for p, s in state.systems.items() if s.ingress_token)


def ingress_targets(state: GameState, player_id: str) -> list[str]:
    """Systems that contain or are adjacent to the player's units, without an ingress token and
    not in The Fracture (x-planesplitter 2-3)."""
    grid = _grid(state)
    near: set[str] = set()
    for position in state.systems:
        if _has_units(state, player_id, position):
            near.add(position)
            near |= board_graph.neighbors_for_player(state, grid, player_id, position)
    return sorted(
        p for p in near
        if p in state.systems and not state.systems[p].ingress_token
        and not fracture.is_fracture_position(p)
    )


def _splitter_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id and bool(ingress_sources(state))
        and bool(ingress_targets(state, player_id))
    )


def splitter_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    def system(p: str) -> dict[str, Any]:
        return oi.option(p, card_labels.describe_system(state, _registry(), p),
                         meta={"position": p})

    return [
        oi.choice("from", "Ingress token to move (click a system)",
                  [system(p) for p in ingress_sources(state)]),
        oi.choice("to", "System to move it into (click a system)",
                  [system(p) for p in ingress_targets(state, decider)]),
    ]


@on_event(GameEvent.STRATEGIC_ACTION, Moment.START, HookSource(SOURCE_TECHNOLOGY, SPLITTER_O),
          where={"ability": "primary"}, optional=True, condition=_splitter_ready,
          inputs=splitter_inputs, covers=f"technologies:{SPLITTER_O}",
          label="Planesplitter: move an ingress token")
def planesplitter_obsidian(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Planesplitter (Obsidian): At the start of your strategic actions, you may move an ingress
    token into a system that contains or is adjacent to your units. (Before any secondary -
    x-planesplitter 1, 4.)"""
    params = _params(ctx)
    source, target = str(params.get("from") or ""), str(params.get("to") or "")
    if source not in ingress_sources(state) or target not in ingress_targets(state, player_id):
        raise ValueError("Choose an ingress token and a system next to your units.")
    fracture.move_ingress(state, source, target)
    ability_notes.note(state, player_id, f"technologies:{SPLITTER_O}",
                       f"moves an ingress token from {source} to {target}")


# =========================================================================== Neural Parasite


def parasite_planets(state: GameState, player_id: str) -> list[str]:
    """Planets the player controls in their home system."""
    registry = _registry()
    faction = registry.factions.get(state.players[player_id].faction or "")
    home = faction_flip.home_position(state, registry, player_id)
    system = state.systems.get(home or "")
    if faction is None or system is None:
        return []
    return sorted(p for p, o in system.planet_owners.items() if o == player_id)


def _parasite_f_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    left = reinforcements_left(state, player_id, "infantry")
    return (left is None or left > 0) and bool(parasite_planets(state, player_id))


def parasite_f_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = [
        oi.option(p, card_labels.describe_planet(state, _registry(), p), meta={"planet": p})
        for p in parasite_planets(state, decider)
    ]
    return [oi.choice("planet", "Planet for 1 infantry (click a planet)", options)]


@on_event(GameEvent.PHASE, Moment.START, HookSource(SOURCE_TECHNOLOGY, PARASITE_F),
          where={"phase": "status"}, optional=True, condition=_parasite_f_ready,
          inputs=parasite_f_inputs, covers=f"technologies:{PARASITE_F}",
          label="Neural Parasite: place 1 infantry")
def neural_parasite_firmament(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Neural Parasite (Firmament): At the start of the status phase, you may place 1 infantry
    from your reinforcements on a planet you control in your home system."""
    planet = str(_params(ctx).get("planet") or "")
    if planet not in parasite_planets(state, player_id):
        raise ValueError("Choose a planet you control in your home system.")
    position = _planet_position(state, planet)
    assert position is not None
    unit_ops.place_units(state, state.systems[position], planet, player_id, "infantry", 1,
                         UnitCause.PLACED)


def parasite_targets(state: GameState, player_id: str) -> list[tuple[str, str, str]]:
    """``(owner, position, zone)`` of other players' infantry in or adjacent to a system with the
    player's infantry."""
    grid = _grid(state)
    near: set[str] = set()
    for position, system in state.systems.items():
        own = system.space_units.get(player_id, {}).get("infantry", 0) + sum(
            by.get(player_id, {}).get("infantry", 0) for by in system.planet_units.values()
        )
        if own > 0:
            near.add(position)
            near |= board_graph.neighbors_for_player(state, grid, player_id, position)
    found: list[tuple[str, str, str]] = []
    for position in sorted(near):
        if position not in state.systems:
            continue
        for owner in sorted(state.players):
            if owner == player_id:
                continue
            found += [(owner, position, zone) for p, zone in infantry_targets(state, owner)
                      if p == position]
    return found


def _parasite_o_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(parasite_targets(state, player_id))


def parasite_o_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = [
        oi.option(f"{owner}|{position}|{zone}",
                  f"{unit_name(state, _registry(), owner, 'infantry')} "
                  f"({_player_name(state, owner)})",
                  meta=oi.unit_at(state, owner, "infantry", position=position,
                                  planet=None if zone == _SPACE else zone))
        for owner, position, zone in parasite_targets(state, decider)
    ]
    return [oi.choice("unit", "Neural Parasite: infantry to destroy", options, always=True)]


@on_event(GameEvent.TURN, Moment.START, HookSource(SOURCE_TECHNOLOGY, PARASITE_O),
          condition=_parasite_o_ready, decide=True, inputs=parasite_o_inputs,
          covers=f"technologies:{PARASITE_O}", label="Neural Parasite")
def neural_parasite_obsidian(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Neural Parasite (Obsidian): At the start of your turn, destroy 1 of another player's
    infantry in or adjacent to a system that contains your infantry."""
    value = str(_params(ctx).get("unit") or "")
    owner, _, rest = value.partition("|")
    system, _, zone = rest.partition("|")
    allowed = [(p, z) for o, p, z in parasite_targets(state, player_id) if o == owner]
    step = {
        "tag": _PARASITE_O_TAG,
        "owner": player_id,
        "victim": owner,
        "unit": rest,
        "allowed": [f"{p}|{z}" for p, z in allowed],
        "before": unit_ops.count_in_zone(state.systems.get(system), zone, owner, "infantry"),
    }
    # A ground force on a planet asks X-89 first (T-0240): the note waits for the answer.
    if _destroy_infantry(state, owner, rest, allowed, resume=step):
        return
    _neural_parasite_note(state, step)


def _neural_parasite_note(state: GameState, resume: Mapping[str, Any]) -> None:
    """The Obsidian's Neural Parasite note: what the infantry on the planet really lost."""
    owner_id = str(resume.get("owner") or "")
    victim = str(resume.get("victim") or "")
    system, _, zone = str(resume.get("unit") or "").partition("|")
    before = int(resume.get("before") or 0)
    left = unit_ops.count_in_zone(state.systems.get(system), zone, victim, "infantry")
    if left < before:
        detail = f"destroys 1 of {_player_name(state, victim)}'s infantry"
        lost: dict[str, int] = {"infantry": 1}
    else:
        detail = f"{_player_name(state, victim)}'s infantry survives (X-89 Bacterial Weapon)"
        lost = {}
    ability_notes.note(state, owner_id, f"technologies:{PARASITE_O}", detail,
                       position=system or None,
                       planet=None if zone in ("", _SPACE) else zone,
                       victim=victim, lost=lost)


@destruction.register_continuation(_PARASITE_O_TAG)
def _continue_neural_parasite(
    state: GameState, _grid: HexGrid, _registry_: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """Finishes the Obsidian's Neural Parasite after an X-89 owner's answer (T-0240)."""
    _neural_parasite_note(state, resume)
    return state


# ===================================================================== Myru Vos (agent)


def _myru_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        bool(ctx.get("player")) and leaders.is_ready(state, _registry(), player_id, AGENT_F)
        and not any(e.key == MYRU_EFFECT for e in state.active_effects)
    )


@on_event(GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT_F),
          optional=True, condition=_myru_ready, covers=f"leaders:{AGENT_F}",
          label="Myru Vos: the moving ships slip through")
def myru_vos(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Myru Vos: When a player moves ships You may exhaust this card; if you do, SPACE CANNON
    cannot be used against those ships. If they are not transporting units, they can also move
    through other players' ships. (Offered when the active player activates the system - before
    their ships move; ⚠️ ASSUMPTION 62.30.)"""
    mover = str(ctx.get("player"))
    faction_components.pay_cost(state, _registry(), player_id, "leader", AGENT_F, ctx)
    active_effects.add_effect(state, MYRU_EFFECT, Duration.TACTICAL_ACTION, owner=mover,
                              data={"by": player_id, "ships": {}})
    ability_notes.note(state, player_id, f"leaders:{AGENT_F}",
                       f"hides {_player_name(state, mover)}'s moving ships")


@on_event(GameEvent.SHIPS_MOVED, Moment.AFTER, HookSource(SOURCE_EFFECT, MYRU_EFFECT),
          label="Myru Vos: the moving ships")
def myru_record_moved(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Remember WHICH ships moved: the immunity covers only those (F_firmament myru-vos 2).

    The effect is created on activation, before the move, so the list is filled here; several
    moves in one tactical action add up (each separate move is protected).
    """
    ships = ctx.get("ships") or {}
    moved = {str(bt): int(n) for bt, n in ships.items() if int(n) > 0}
    if not moved:
        return
    for effect in active_effects.effects_for(state, player_id, MYRU_EFFECT):
        total = dict(effect.data.get("ships") or {})
        for base_type, count in moved.items():
            total[base_type] = int(total.get(base_type, 0)) + count
        active_effects.amend(state, effect.id, data={"ships": total})


@register(POINT_SPACE_CANNON_OFFENSE_IMMUNE, HookSource(SOURCE_EFFECT, MYRU_EFFECT),
          HookKind.PERMIT)
def myru_cannon(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Space Cannon cannot touch the ships that MOVED, not the whole fleet: a ship of the mover
    already in the active system can still be shot at (myru-vos 2).

    The point is always asked per ship type (``space_cannon.cannon_immunity`` passes
    ``base_type``); a missing type matches nothing, so the answer can never become whole-fleet.
    """
    moved = {
        str(base_type)
        for effect in active_effects.effects_for(state, player_id, MYRU_EFFECT)
        for base_type, count in (effect.data.get("ships") or {}).items()
        if int(count) > 0
    }
    return str(ctx.get("base_type") or "") in moved


@register(POINT_MOVEMENT_PASS_FOREIGN_SHIPS, HookSource(SOURCE_EFFECT, MYRU_EFFECT),
          HookKind.PERMIT)
def myru_pass(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> bool:
    return not ctx.get("transporting")


# ============================================================== Captain Aroz (commander)


@leaders.register_unlock_condition("Have a plot card in play")
def _plot_in_play(state: GameState, _registry_: StaticDataRegistry, player_id: str) -> bool:
    return bool(state.players[player_id].plots)


@register(POINT_OBJECTIVES_SECRET_PLANETS, HookSource(SOURCE_LEADER, COMMANDER_F),
          HookKind.FORBID, covers=f"leaders:{COMMANDER_F}")
def captain_aroz(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> set[str]:
    """Captain Aroz: You may treat planets in systems that contain your ships as if you
    controlled them for the purpose of scoring secret objectives."""
    return {
        planet for position, system in state.systems.items()
        if _ships_in(state, player_id, position) for planet in system.planet_owners
    }


# ======================================================================= Sharsiss (hero)


def _others(state: GameState, player_id: str) -> list[str]:
    return [p for p in sorted(state.players) if p != player_id]


@faction_components.blocker("leader", HERO_F)
def _hero_blocker(state: GameState, _registry_: StaticDataRegistry, player_id: str
                  ) -> str | None:
    if not plots.hand(state, player_id):
        return "You have no plot card left in your hand."
    if not _others(state, player_id):
        return "There is no other player."
    return None


@register_effect_inputs(f"leaders:{HERO_F}")
def hero_inputs(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    others = [_player_option(state, p) for p in _others(state, player_id)]
    targets = [oi.option(_NEW, "The plot card placed now")] + [
        oi.option(str(c.identifier), f"Plot #{c.identifier}")
        for c in plots.in_play(state, player_id)
    ]
    return [
        oi.choice("plot", "Plot card to place in play", [
            _plot_option(p) for p in plots.hand(state, player_id)
        ], always=True),
        oi.choice("player", "Player whose control token goes on it", others, always=True),
        oi.choice("extra_plot", "Then: another control token on an in-play plot (optional)",
                  targets, optional=True),
        oi.choice("extra_player", "Player whose control token goes there", others,
                  optional=True, when=oi.when_in("extra_plot", *[t["value"] for t in targets])),
    ]


@register_effect(f"leaders:{HERO_F}")
def knife_in_the_back(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Sharsiss - The Blade Beckons - Knife in the Back: ACTION: Place 1 of your plot cards in
    play with any other player's control token on it. Then, you may place any player's control
    token on 1 of your in-play plot cards; one plot cannot have two of the same player's tokens.
    Then, purge this card. (The card is purged by its cost.)"""
    token = str(params.get("player") or "")
    if token not in _others(state, player_id):
        raise ValueError("Choose another player's control token.")
    card = plots.place(state, player_id, str(params.get("plot") or ""), token)
    holders = [token]
    extra_plot = params.get("extra_plot")
    if extra_plot not in (None, ""):
        extra = str(params.get("extra_player") or "")
        identifier = card.identifier if extra_plot == _NEW else int(str(extra_plot))
        plots.add_token(state, player_id, identifier, extra)
        holders.append(extra)
    areas = {
        state.players[p].home_position or "": "firmament_coil" for p in holders
        if state.players[p].home_position
    }
    active_effects.add_effect(state, HERO_AREAS, Duration.TURN, owner=player_id,
                              data={"areas": areas, "silent": True})


# ======================================================= Heaven's Eye (flagship)


def _eye_active(state: GameState, player_id: str) -> bool:
    """The active system contains units of a player with a control token on 1 of your plots.
    A Nekro copy reads the Firmament's plots (F_nekro valefar-assimilator-z 6)."""
    active = state.active_system
    if active is None:
        return False
    owner = player_id if state.players[player_id].faction == FACTION else faction_player(state)
    holders = plots.token_holders(state, owner) if owner is not None else set()
    return any(_has_units(state, pid, active) for pid in holders)


@register(POINT_MOVEMENT_MOVE_VALUE, HookSource(SOURCE_UNIT, FLAGSHIP_F), HookKind.MODIFY,
          covers=f"units:{FLAGSHIP_F}")
def heavens_eye_move(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> int:
    """Heaven's Eye: If the active system contains units that belong to a player who has a
    control token on 1 of your plots, apply +1 to this ship's move value and repair it at the
    end of every combat round."""
    return 1 if ctx.get("base_type") == "flagship" and _eye_active(state, player_id) else 0


def _eye_repair_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    position = str(ctx.get("position") or "")
    system = state.systems.get(position)
    return (
        system is not None and position == state.active_system
        and damaged_count(system, _SPACE, player_id, "flagship") > 0
        and _eye_active(state, player_id)
    )


@on_event(GameEvent.COMBAT_ROUND, Moment.END, HookSource(SOURCE_UNIT, FLAGSHIP_F),
          condition=_eye_repair_ready, label="Heaven's Eye: repair")
def heavens_eye_repair(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    system = state.systems[str(ctx.get("position"))]
    set_damaged(system, _SPACE, player_id, "flagship",
                damaged_count(system, _SPACE, player_id, "flagship") - 1)
    ability_notes.note(state, player_id, f"units:{FLAGSHIP_F}", "repairs Heaven's Eye")


# ============================================================ Viper EX-23 / Viper Hollow (mech)


def viper_planets(state: GameState, player_id: str, attacker: str) -> list[str]:
    """Planets of this commit with a Firmament mech where its units may start coexisting."""
    from src.core.hooks.factions import deepwrought  # local: shared Research Team rule

    position = state.invasion.position if state.invasion is not None else ""
    system = state.systems.get(position)
    if system is None:
        return []
    return [
        p for p in deepwrought.team_planets(state, player_id, attacker)
        if system.planet_units.get(p, {}).get(player_id, {}).get("mech", 0) > 0
    ]


@on_event(GameEvent.UNITS_COMMITTED, Moment.AFTER, HookSource(SOURCE_UNIT, MECH_F),
          label="Viper EX-23")
def viper_commit(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Viper EX-23: When ground forces are committed to this planet, you may choose for your
    units to coexist, if they were not already. (Also as the active player - viper-ex23 1.)"""
    attacker = str(ctx.get("player") or "")
    position = state.invasion.position if state.invasion is not None else ""
    for planet in viper_planets(state, player_id, attacker):
        _fire(state, player_id, {
            "ability": VIPER_CHOICE, "target": player_id, "planet": planet,
            "position": position, "attacker": attacker, invasion.HOLDS_INVASION: True,
        })


def viper_inputs(
    _state: GameState, _registry_: Any, _decider: str, ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    planet = _planet_name(str(ctx.get("planet")))
    return [oi.choice("choice", "Viper EX-23", [
        oi.option("coexist", f"Coexist on {planet} (no ground combat)",
                  ref=("planet", str(ctx.get("planet")))),
        oi.option("fight", f"Do not coexist on {planet}"),
    ], always=True)]


@on_event(GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_UNIT, MECH_F),
          where={"ability": VIPER_CHOICE}, condition=_is_target, decide=True,
          inputs=viper_inputs, covers=f"units:{MECH_F}", label="Viper EX-23")
def viper_choice(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    if state.invasion is None:
        return
    planet = str(ctx.get("planet") or "")
    if str(_params(ctx).get("choice") or "fight") != "coexist":
        from src.core.hooks.factions import deepwrought  # local: shared Research Team rule

        deepwrought.record_decline(state, planet, player_id)
        return
    position = str(ctx["position"])
    if str(ctx.get("attacker")) == player_id:
        state.invasion.coexist_planets = sorted({*state.invasion.coexist_planets, planet})
    coexistence.choose(state, position, planet, player_id)
    ability_notes.note(state, player_id, f"units:{MECH_F}",
                       f"chooses to coexist on {_planet_name(planet)}")


def _hollow_ready(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return ctx.get("player") == player_id and bool(ctx.get("previous"))


def _hollow_take(state: GameState, player_id: str) -> list[str]:
    """Viper Hollow's shared clause: for each planet where the player's mech was coexisting, gain
    control of it and make the former controller coexist. Returns the planets gained."""
    registry = _registry()
    gained: list[str] = []
    for position, system in sorted(state.systems.items()):
        for planet, by in sorted(system.planet_units.items()):
            if by.get(player_id, {}).get("mech", 0) <= 0:
                continue
            owner = system.planet_owners.get(planet)
            if owner in (None, player_id):
                continue
            control.set_planet_control(state, position, planet, player_id, registry)
            coexistence.drop(system, planet, player_id)
            coexistence.choose(state, position, planet, owner)
            ability_notes.note(state, player_id, f"units:{MECH_O}",
                               f"gains control of {_planet_name(planet)}")
            gained.append(planet)
    return gained


@on_event(GameEvent.FACTION_IN_PLAY, Moment.AFTER, HookSource(SOURCE_UNIT, MECH_O),
          condition=_hollow_ready, covers=f"units:{MECH_O}", label="Viper Hollow")
def viper_hollow(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Viper Hollow: If this unit was coexisting when this card flipped to this side, gain control
    of its planet; the other player's units are now coexisting."""
    _hollow_take(state, player_id)


# ======================================================================= The Sowing / Reaping


def _sowing_gained(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id and ctx.get("component") == f"breakthroughs:{SOWING}"
        # Places the player's trade goods as pieces: raw owned trade goods, never commodities.
        and state.players[player_id].trade_goods > 0
    )


def _sowing_status(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return state.players[player_id].trade_goods > 0


def sowing_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    most = min(_SOWING_MAX, state.players[decider].trade_goods)
    return [oi.number("amount", "Trade goods to place on The Sowing", 1, most)]


def _sow(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The Sowing: When you gain this card and at the start of the status phase, you may place
    up to 3 of your trade goods on this card. Flip this card if you become the Obsidian faction.
    (No "Auto": not a payment.)"""
    amount = int(_params(ctx).get("amount") or 0)
    if not 1 <= amount <= min(_SOWING_MAX, state.players[player_id].trade_goods):
        raise ValueError(f"Place 1 to {_SOWING_MAX} of your trade goods.")
    economy.spend_trade_goods(state, player_id, amount)
    breakthrough.add_trade_goods(state, player_id, amount)
    ability_notes.note(state, player_id, f"breakthroughs:{SOWING}",
                       f"places {amount} trade good(s) on The Sowing")


_SOW = HookSource(SOURCE_BREAKTHROUGH, SOWING)
on_event(GameEvent.COMPONENT_GAINED, Moment.WHEN, _SOW, optional=True, condition=_sowing_gained,
         inputs=sowing_inputs, covers=f"breakthroughs:{SOWING}",
         label="The Sowing: place trade goods")(_sow)
on_event(GameEvent.PHASE, Moment.START, _SOW, where={"phase": "status"}, optional=True,
         condition=_sowing_status, inputs=sowing_inputs,
         label="The Sowing: place trade goods")(_sow)


def _all_puppets(state: GameState, player_id: str) -> set[str]:
    if state.players[player_id].faction != OBSIDIAN:
        return set()
    return plots.token_holders(state, player_id)


def _reaping_win(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    if ctx.get("winner") != player_id:
        return False
    opponent = ctx.get("defender") if ctx.get("attacker") == player_id else ctx.get("attacker")
    return str(opponent) in _all_puppets(state, player_id)


@on_event(GameEvent.COMBAT_WON, Moment.AFTER, HookSource(SOURCE_BREAKTHROUGH, REAPING),
          condition=_reaping_win, covers=f"breakthroughs:{REAPING}", label="The Reaping")
def reaping_win(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Reaping: Place 1 trade good from the supply onto this card each time you win a combat
    against a puppeted player."""
    breakthrough.add_trade_goods(state, player_id, 1)


def _reaping_status(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return state.players[player_id].breakthrough_tg > 0


@on_event(GameEvent.PHASE, Moment.START, HookSource(SOURCE_BREAKTHROUGH, REAPING),
          where={"phase": "status"}, condition=_reaping_status, label="The Reaping")
@on_event(GameEvent.PHASE, Moment.START, HookSource(SOURCE_BREAKTHROUGH, REAPING),
          where={"phase": "status"}, condition=_reaping_status, label="The Reaping",
          covers=f"breakthroughs:{REAPING}", variant=variants.BLACK_SPECTRUM)
def reaping_harvest(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Reaping: At the start of the status phase, gain all trade goods on this card, then gain
    an equal number of trade goods from the supply. (Two separate gains - x-the-reaping 2.)"""
    amount = breakthrough.take_trade_goods(state, player_id)
    economy.gain_trade_goods(state, player_id, amount)
    economy.gain_trade_goods(state, player_id, amount)
    ability_notes.note(state, player_id, f"breakthroughs:{REAPING}",
                       f"gains {2 * amount} trade goods")


# ================================================================ Vos Hollow (Obsidian agent)


def _combat_opponent(state: GameState, owner: str) -> str | None:
    combat = state.active_combat
    if combat is None:
        return None
    if owner == combat.attacker:
        return combat.defender
    if owner == combat.defender:
        return combat.attacker
    return None


def _vos_ready(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    base_type = str(ctx.get("base_type") or "")
    owner = str(ctx.get("player") or "")
    opponent = _combat_opponent(state, owner)
    combat = state.active_combat
    return (
        opponent is not None and combat is not None and is_space_unit(base_type)
        and leaders.is_ready(state, _registry(), player_id, AGENT_O)
        and state.systems[combat.position].space_units.get(opponent, {}).get(base_type, 0) > 0
    )


_VOS_TAG = "firmament:vos_hollow"


@on_event(GameEvent.UNIT_DESTROYED, Moment.AFTER, HookSource(SOURCE_LEADER, AGENT_O),
          optional=True, condition=_vos_ready, covers=f"leaders:{AGENT_O}",
          label="Vos Hollow: a ship for a ship")
def vos_hollow(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Vos Hollow: When a player's ship is destroyed during any combat You may exhaust this card;
    if you do, that player's opponent must destroy 1 of their ships of the same type in the
    active system. (⚠️ ASSUMPTION 62.30: a damaged copy goes first - combat "Auto".)"""
    base_type = str(ctx.get("base_type"))
    opponent = _combat_opponent(state, str(ctx.get("player")))
    combat = state.active_combat
    assert opponent is not None and combat is not None
    faction_components.pay_cost(state, _registry(), player_id, "leader", AGENT_O, ctx)
    system = state.systems[combat.position]
    damaged = damaged_count(system, _SPACE, opponent, base_type)
    # The one destruction point (T-0242): the owner's Metali Void Shielding may keep the ship.
    if destruction.destroy(
        state, combat.position, _SPACE, opponent, {base_type: 1}, ships=True,
        resume={
            "tag": _VOS_TAG, "player": player_id, "opponent": opponent,
            "base_type": base_type, "position": combat.position, "damaged": damaged,
        },
    ):
        return
    _vos_tail(state, player_id, opponent, base_type, combat.position, damaged)


@destruction.register_continuation(_VOS_TAG)
def _vos_continuation(
    state: GameState, _grid: HexGrid, _registry: StaticDataRegistry, resume: Mapping[str, Any]
) -> GameState:
    """The Vos Hollow note/damage adjustment after the destruction answer (new state)."""
    base_type = str(resume.get("base_type") or "")
    removed = (resume.get(destruction.REMOVED_KEY) or {}).get(base_type) or {}
    if sum(int(n or 0) for n in removed.values()) > 0:
        _vos_tail(
            state, str(resume.get("player") or ""), str(resume.get("opponent") or ""),
            base_type, str(resume.get("position") or ""), int(resume.get("damaged") or 0),
        )
    return state


def _vos_tail(
    state: GameState, player_id: str, opponent: str, base_type: str, position: str,
    damaged: int,
) -> None:
    system = state.systems.get(position)
    if system is None:
        return
    if damaged:
        set_damaged(system, _SPACE, opponent, base_type,
                    min(damaged - 1, damaged_count(system, _SPACE, opponent, base_type)))
    ability_notes.note(state, player_id, f"leaders:{AGENT_O}",
                       f"{_player_name(state, opponent)} destroys 1 {base_type}")


# =========================================================== Aroz Hollow (Obsidian commander)


@leaders.register_unlock_condition("Have units in The Fracture.")
def _units_in_fracture(state: GameState, _registry_: StaticDataRegistry, player_id: str) -> bool:
    return any(
        fracture.is_fracture_position(p) and _has_units(state, player_id, p)
        for p in state.systems
    )


@register(POINT_COMBAT_ROLL_MODIFIER, HookSource(SOURCE_LEADER, COMMANDER_O), HookKind.MODIFY,
          covers=f"leaders:{COMMANDER_O}")
def aroz_hollow(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> int:
    """Aroz Hollow: Apply +1 to the result of each of your units' combat rolls in The Fracture."""
    return 1 if fracture.is_fracture_position(str(ctx.get("position") or "")) else 0


# ============================================================ Sharsiss Hollow (Obsidian hero)


@register_effect(f"leaders:{HERO_O}")
def eternitys_end(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _params_: Mapping[str, Any]
) -> None:
    """Sharsiss Hollow - The Blade Revealed - Eternity's End: ACTION: Ready all of your planets.
    Then, purge this card. (The card is purged by its cost.)"""
    player = state.players[player_id]
    exhausted = [p for p in player.exhausted_planets if p in player.controlled_planets]
    exhaust.ready_planets(state, player_id, exhausted)
    areas = {
        position: "obsidian_eternity" for position, system in state.systems.items()
        if any(o == player_id for o in system.planet_owners.values())
    }
    active_effects.add_effect(state, HOLLOW_AREAS, Duration.TURN, owner=player_id,
                              data={"areas": areas, "silent": True})
    ability_notes.note(state, player_id, f"leaders:{HERO_O}",
                       f"readies {len(exhausted)} planet(s)")


# =========================================================================== Black Ops (PN)


def _black_ops_received(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return (
        ctx.get("player") == player_id
        and ctx.get("component") == f"promissory_notes:{BLACK_OPS}"
        and state.players[player_id].faction != FACTION
    )


@on_event(GameEvent.COMPONENT_GAINED, Moment.WHEN, _ANY_PLAYER, condition=_black_ops_received,
          covers=f"promissory_notes:{BLACK_OPS}", label="Black Ops")
def black_ops(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Black Ops: When you receive this card, if you are not the Firmament: The Firmament may
    place 1 facedown plot card in their play area with your control token on it. Then, gain 2
    command tokens, gain 2 trade goods, and purge this card. (The rest resolves even without a
    plot - o-black-ops 1.)"""
    firmament = faction_player(state)
    if firmament is not None and plots.hand(state, firmament):
        _fire(state, firmament, {"ability": PLACE_PLOT, "target": firmament, "token": player_id,
                                 "optional": True, "source": f"promissory_notes:{BLACK_OPS}"})
    economy.gain_trade_goods(state, player_id, _BLACK_OPS_TG)
    promissory_notes.purge_from_hand(state, player_id, BLACK_OPS)
    if command_tokens.reinforcements(state, player_id) > 0:
        _fire(state, player_id, {"ability": BLACK_OPS_TOKENS, "target": player_id})


def black_ops_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    amount = min(_BLACK_OPS_TOKENS, command_tokens.reinforcements(state, decider))
    options = [
        oi.option(pool, f"{_POOL_NAMES[pool]} pool", f"{pool}#{index}")
        for pool in command_tokens.POOLS for index in range(amount)
    ]
    return [oi.multi("pools", f"Pools for the {amount} command token(s)", options, amount,
                     amount)]


@on_event(GameEvent.FACTION_ABILITY_USED, Moment.AFTER, _ANY_PLAYER,
          where={"ability": BLACK_OPS_TOKENS}, condition=_is_target, decide=True,
          inputs=black_ops_inputs, label="Black Ops: command tokens",
          covers=f"promissory_notes:{BLACK_OPS}")
def black_ops_tokens(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    amount = min(_BLACK_OPS_TOKENS, command_tokens.reinforcements(state, player_id))
    pools = [str(p) for p in _params(ctx).get("pools") or ()]
    if len(pools) != amount or any(p not in command_tokens.POOLS for p in pools):
        raise ValueError(f"Choose a pool for each of the {amount} command tokens.")
    command_tokens.gain_from_reinforcements(state, player_id, dict(Counter(pools)))


# ========================================================================= Malevolency (PN)


def _malevolency_neighbors(state: GameState, player_id: str) -> list[str]:
    return sorted(neighbors_of(player_id, state, _grid(state)))


@promissory_play.condition(MALEVOLENCY)
def _malevolency_condition(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> str | None:
    if not _malevolency_neighbors(state, player_id):
        return "You have no neighbors to give Malevolency to."
    if not _can_pay(state, player_id, "influence", _MALEVOLENCY_COST):
        return "You cannot spend 1 influence."
    return None


@register_effect_inputs(f"promissory_notes:{MALEVOLENCY}")
def malevolency_inputs(
    state: GameState, _registry_: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    neighbors = [_player_option(state, p) for p in _malevolency_neighbors(state, player_id)]
    if not _can_pay(state, player_id, "influence", _MALEVOLENCY_COST):
        return [
            oi.choice("player", "Neighbor to give Malevolency to", neighbors, always=True),
            oi.blocked_payment("influence", _MALEVOLENCY_COST),
        ]
    return [
        oi.choice("player", "Neighbor to give Malevolency to", neighbors, always=True),
        *_pay_inputs(state, player_id, "influence", _MALEVOLENCY_COST,
                     "Malevolency: spend 1 influence."),
    ]


@register_effect(f"promissory_notes:{MALEVOLENCY}")
def malevolency_give(
    state: GameState, _registry_: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Malevolency: At the end of one of your tactical actions: Spend 1 influence to give this
    card to one of your neighbors; you can use this ability even if you are the Obsidian player.
    (It stays in the receiver's hand - x-malevolency 1.)"""
    receiver = str(params.get("player") or "")
    if receiver not in _malevolency_neighbors(state, player_id):
        raise ValueError("Choose one of your neighbors.")
    _pay(state, player_id, params, "influence", _MALEVOLENCY_COST)
    promissory_notes.transfer(state, player_id, receiver, str(params.get("__note") or MALEVOLENCY))


def _malevolency_holder(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    player = state.players[player_id]
    # Mandatory even with an empty fleet pool: the card is REVEALED and removes nothing
    # (F_firmament x-malevolency 3, user decision 2026-12-07).
    return MALEVOLENCY in player.private.promissory_notes and player.faction != OBSIDIAN


@on_event(GameEvent.PHASE, Moment.END, _ANY_PLAYER, where={"phase": "status"},
          condition=_malevolency_holder, covers=f"promissory_notes:{MALEVOLENCY}",
          label="Malevolency")
def malevolency_status(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Malevolency: At the end of the status phase, if you are not the Obsidian player, remove 1
    command token from your fleet pool and return it to your reinforcements. (Mandatory, from the
    hand - x-malevolency 1; the resolution is public, so an empty pool still writes a note.)"""
    fleet = command_tokens.fleet_pool_count(state, player_id)
    command_tokens.remove_fleet_tokens(state, player_id, 1, "Malevolency")
    detail = (
        "removes 1 command token from the fleet pool"
        if fleet > 0
        else "the fleet pool is empty - nothing is removed"
    )
    ability_notes.note(state, player_id, f"promissory_notes:{MALEVOLENCY}", detail)

# --- PAX mechs/breakthroughs (T-0116) ---------------------------------------------------------
# Viper EX-23 / Viper Hollow / The Sowing / The Reaping: the official clauses re-register for the
# Black Spectrum card, the deltas follow. Every number comes from the PAX card text
# (``card_amounts``).
_PAX = variants.BLACK_SPECTRUM

# Viper EX-23: "When ground forces are committed to this planet, you may choose for your units to
# coexist ..." is the official clause.
on_event(
    GameEvent.UNITS_COMMITTED, Moment.AFTER, HookSource(SOURCE_UNIT, MECH_F),
    covers=f"units:{MECH_F}", variant=_PAX, label="Viper EX-23",
)(viper_commit)
on_event(
    GameEvent.FACTION_ABILITY_USED, Moment.AFTER, HookSource(SOURCE_UNIT, MECH_F),
    where={"ability": VIPER_CHOICE}, condition=_is_target, decide=True,
    inputs=viper_inputs, covers=f"units:{MECH_F}", variant=_PAX, label="Viper EX-23",
)(viper_choice)


def viper_deploy_targets(state: GameState, player_id: str) -> list[tuple[str, str]]:
    """``(position, planet)`` a Viper EX-23 may be deployed onto at the end of the status phase:
    "a non-home planet controlled by another player who has no secret objectives scored". A home
    system is any player's, an eliminated one too (R_elimination notes)."""
    registry = _registry()
    found: list[tuple[str, str]] = []
    for position, system in sorted(state.systems.items()):
        if board_graph.is_home_system(state, registry, position):
            continue
        for planet, owner in sorted(system.planet_owners.items()):
            other = state.players.get(owner) if owner is not None else None
            if other is not None and owner != player_id and not other.scored_secrets:
                found.append((position, planet))
    return found


def _viper_deploy_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return (
        state.players[player_id].faction == FACTION
        and reinforcements_left(state, player_id, "mech") != 0
        and bool(viper_deploy_targets(state, player_id))
    )


def viper_deploy_inputs(
    state: GameState, registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [oi.choice("planet", "Planet to place the Viper EX-23 on (it coexists there)", [
        oi.option(f"{position}|{planet}", _planet_name(planet), ref=("planet", planet))
        for position, planet in viper_deploy_targets(state, decider)
    ])]


@on_event(
    GameEvent.PHASE, Moment.END, HookSource(SOURCE_UNIT, MECH_F), where={"phase": "status"},
    optional=True, condition=_viper_deploy_ready, inputs=viper_deploy_inputs,
    covers=f"units:{MECH_F}", variant=_PAX, label="Viper EX-23: DEPLOY",
)
def viper_deploy(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """Viper EX-23 PAX - DEPLOY: At the end of the status phase, you may place this unit into
    coexistence on a non-home planet controlled by another player who has no secret objectives
    scored. The planet's controller keeps it and the mech coexists at once (R_coexistence 14,
    17)."""
    position, _, planet = str(_params(ctx).get("planet") or "").partition("|")
    if (position, planet) not in viper_deploy_targets(state, player_id):
        raise ValueError("Choose a non-home planet of a player with no scored secret objectives.")
    place_from_reinforcements(state, state.systems[position], planet, player_id, "mech", 1)
    coexistence.choose(state, position, planet, player_id)
    ability_notes.note(
        state, player_id, f"units:{MECH_F}", f"deployed into coexistence on {_planet_name(planet)}",
        position=position, planet=planet, units={"mech": 1},
    )


# Viper Hollow PAX: "... gain control of its planet and ready it; the other player's units are now
# coexisting." The official clause (``_hollow_take``) already gains the planet READIED:
# ``control.set_planet_control`` only exhausts a planet when the caller says so (invasion), so
# "and ready it" adds no second step (T-0116 fix round 3; R67 §67.12).
@on_event(
    GameEvent.FACTION_IN_PLAY, Moment.AFTER, HookSource(SOURCE_UNIT, MECH_O),
    condition=_hollow_ready, covers=f"units:{MECH_O}", variant=_PAX, label="Viper Hollow",
)
def viper_hollow_pax(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """Viper Hollow PAX: If this unit was coexisting when this card flipped to this side, gain
    control of its planet and ready it; the other player's units are now coexisting. The shared
    clause already transfers the planet readied, so no extra step is needed."""
    _hollow_take(state, player_id)


# The Sowing PAX: "At the end of the status phase, place 1 trade good from the supply on this card
# for each secret objective you have scored that another player has also scored. Then, you may
# place up to three of your trade goods on this card." (No "when you gain this card" clause.)
def _shared_secrets(state: GameState, player_id: str) -> int:
    """Secret objectives the player scored that another player has also scored (same card).

    A foreign secret scored through Plots Within Plots counts: the Firmament has scored it
    (F_firmament o-the-sowing 3), so the read goes through ``objectives.secrets_scored``.
    """
    others = {
        secret for pid, other in state.players.items() if pid != player_id
        for secret in other.scored_secrets
    }
    return sum(1 for secret in objectives.secrets_scored(state, player_id) if secret in others)


def _sowing_supply_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return _shared_secrets(state, player_id) > 0


@on_event(
    GameEvent.PHASE, Moment.END, _SOW, where={"phase": "status"},
    condition=_sowing_supply_ready, covers=f"breakthroughs:{SOWING}", variant=_PAX,
    label="The Sowing: trade goods from the supply",
)
def sowing_supply(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> None:
    """The Sowing PAX, sentence 1: 1 trade good from the supply per shared scored secret."""
    each = card_amounts.card_amount(_registry(), f"breakthroughs:{SOWING}", "per_secret")
    amount = each * _shared_secrets(state, player_id)
    breakthrough.add_trade_goods(state, player_id, amount)
    ability_notes.note(state, player_id, f"breakthroughs:{SOWING}",
                       f"{amount} trade good(s) from the supply onto The Sowing")


def _sowing_most(state: GameState, player_id: str) -> int:
    most = card_amounts.card_amount(_registry(), f"breakthroughs:{SOWING}", "placed")
    return min(most, state.players[player_id].trade_goods)


def sowing_pax_inputs(
    state: GameState, _registry_: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    return [oi.number("amount", "Trade goods to place on The Sowing", 1,
                      _sowing_most(state, decider))]


def _sowing_pax_ready(state: GameState, player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return _sowing_most(state, player_id) > 0


@on_event(
    GameEvent.PHASE, Moment.END, _SOW, where={"phase": "status"}, optional=True,
    condition=_sowing_pax_ready, inputs=sowing_pax_inputs, covers=f"breakthroughs:{SOWING}",
    variant=_PAX, label="The Sowing: place trade goods",
)
def sowing_place(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    """The Sowing PAX, sentence 2: you may place up to three of your trade goods on this card."""
    amount = int(_params(ctx).get("amount") or 0)
    if not 1 <= amount <= _sowing_most(state, player_id):
        raise ValueError("Place 1 to 3 of your trade goods on The Sowing.")
    economy.spend_trade_goods(state, player_id, amount)
    breakthrough.add_trade_goods(state, player_id, amount)
    ability_notes.note(state, player_id, f"breakthroughs:{SOWING}",
                       f"places {amount} trade good(s) on The Sowing")


# The Reaping PAX: "After you win a combat against a puppeted player, place 1 trade good from the
# supply on this card for each control token of that player on a plot card." The harvest at the
# start of the status phase is the official clause (stacked on ``reaping_harvest``).
@on_event(
    GameEvent.COMBAT_WON, Moment.AFTER, HookSource(SOURCE_BREAKTHROUGH, REAPING),
    condition=_reaping_win, covers=f"breakthroughs:{REAPING}", variant=_PAX,
    label="The Reaping",
)
def reaping_win_pax(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    opponent = str(ctx.get("defender") if ctx.get("attacker") == player_id else ctx.get("attacker"))
    each = card_amounts.card_amount(_registry(), f"breakthroughs:{REAPING}", "per_token")
    amount = each * plots.token_count(state, player_id, opponent)
    if amount > 0:
        breakthrough.add_trade_goods(state, player_id, amount)
        ability_notes.note(state, player_id, f"breakthroughs:{REAPING}",
                           f"{amount} trade good(s) from the supply onto The Reaping")
