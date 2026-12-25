"""Web-data fragments for starting setup (RULES.md 45, §45.4).

``build_setup_payload`` feeds the setup window on the frontend (``gameState.setup``);
``custodian_on_board`` says whether the Custodians token should be drawn on Mecatol Rex.
The setup payload is computed from the full state (the projection strips other players'
hands, so it could not tell who is still choosing), and private data (secret objective
candidates, the ``home`` block) goes to only one player at a time.
"""

from __future__ import annotations

from typing import Any

from src.core import board_graph, custodians, faction_setup, game_setup, rules_hooks
from src.core.game_state import ControlType, GameState
from src.core.models import FactionDef
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards.common import STRUCTURE_LIMIT_PER_PLANET
from src.core.unit_catalog import FLEET_CODE_TO_BASE_TYPE, Placement, placement_of

# Unit types a player may place on their home planets (R45 §45.4): starting-fleet codes
# whose unit placement is planet-side.
_HOME_PLACEMENT_KEYS = tuple(
    sorted(
        {
            base_type
            for base_type in FLEET_CODE_TO_BASE_TYPE.values()
            if placement_of(base_type) is Placement.PLANET
        }
    )
)


def custodian_on_board(state: GameState) -> bool:
    """Whether the Custodians token lies on Mecatol Rex.

    It lies there from placement at setup until removal (``custodians_removed``). States
    without setup (tests, God-Mode, older snapshots) are treated as ready - the token is
    on the board.
    """
    return custodians.on_board(state)


def _registry() -> StaticDataRegistry | None:
    """Static game data (``None`` in tests without a registry)."""
    bound = rules_hooks.bound_registry()
    return bound if isinstance(bound, StaticDataRegistry) else None


def _player_faction(
    state: GameState, registry: StaticDataRegistry | None, player_id: str
) -> FactionDef | None:
    """Player's faction from the registry or ``None`` (missing player/faction/registry)."""
    player = state.players.get(player_id)
    if registry is None or player is None or not player.faction:
        return None
    return registry.factions.get(player.faction)


def _home_system_position(
    state: GameState, registry: StaticDataRegistry | None, player_id: str
) -> str | None:
    """Position of the player's home system (off-board corner for Ghost/Crimson)."""
    if registry is None:
        player = state.players.get(player_id)
        return player.home_position if player is not None else None
    positions = board_graph.home_positions_by_player(state, registry).get(player_id, [])
    return positions[0] if positions else None


def _home_planets(
    state: GameState, registry: StaticDataRegistry | None, player_id: str
) -> list[str]:
    """Player's home planets: from faction data, falling back to controlled planets."""
    player = state.players.get(player_id)
    if player is None:
        return []
    faction = _player_faction(state, registry, player_id)
    if faction is not None:
        return list(faction.home_planets)
    return list(player.controlled_planets)


def _space_only_units(
    state: GameState,
    player_id: str,
    faction: FactionDef | None,
    system_position: str | None,
) -> list[str]:
    """Starting unit types that stay in space (ships, floating structures)."""
    if faction is not None:
        _planet_plan, space_plan = game_setup.expected_home_plan(
            state, player_id, faction
        )
        return sorted(space_plan)
    system = state.systems.get(system_position) if system_position is not None else None
    if system is None:
        return []
    return sorted(system.space_units.get(player_id, {}))


def _placement(
    state: GameState,
    registry: StaticDataRegistry | None,
    player_id: str,
    home_planets: list[str],
    system_position: str | None,
) -> dict[str, dict[str, int]]:
    """Current ground forces and structures placement on the player's home planets."""
    system = state.systems.get(system_position) if system_position is not None else None
    default: dict[str, dict[str, int]] = {}
    if system is None and registry is not None:
        try:
            default = game_setup.default_home_placement(state, registry, player_id)
        except ValueError:
            default = {}
    placement: dict[str, dict[str, int]] = {}
    for planet in home_planets:
        if system is not None:
            units = system.planet_units.get(planet, {}).get(player_id, {})
        else:
            units = default.get(planet, {})
        placement[planet] = {
            key: int(units.get(key, 0)) for key in _HOME_PLACEMENT_KEYS
        }
    return placement


def _home_payload(
    state: GameState, registry: StaticDataRegistry | None, player_id: str
) -> dict[str, Any] | None:
    """Private ``home`` block of one player (planets, placement, tech, readiness)."""
    player = state.players.get(player_id)
    setup = state.setup
    if player is None or setup is None:
        return None
    faction = _player_faction(state, registry, player_id)
    home_planets = _home_planets(state, registry, player_id)
    planets = []
    for planet_id in home_planets:
        definition = registry.planets.get(planet_id) if registry is not None else None
        planets.append(
            {
                "id": planet_id,
                "name": definition.name if definition is not None else planet_id,
            }
        )
    system_position = _home_system_position(state, registry, player_id)
    tech_options: list[str] = []
    tech_chosen: list[str] = []
    if faction is not None and faction_setup.needs_starting_tech(faction):
        tech_options = list(faction.starting_tech_options)
        allowed = set(tech_options)
        tech_chosen = [tech for tech in player.technologies if tech in allowed]
    # Remaining tech choices are authoritative on the setup state (see default_starting_tech).
    tech_amount = setup.tech_pending.get(player_id, 0)
    return {
        "planets": planets,
        "placement": _placement(
            state, registry, player_id, home_planets, system_position
        ),
        "placementKeys": list(_HOME_PLACEMENT_KEYS),
        "structureLimits": dict(STRUCTURE_LIMIT_PER_PLANET),
        "spaceOnly": _space_only_units(
            state, player_id, faction, system_position
        ),
        "techOptions": tech_options,
        "techAmount": tech_amount,
        "techChosen": tech_chosen,
        "ready": player_id in setup.home_ready,
    }


def build_setup_payload(
    state: GameState, viewer: str | None = None, *, own_only: bool = False
) -> dict[str, Any] | None:
    """Setup state for the frontend, or ``None`` once setup is finished.

    Computed from the FULL state (who is still choosing is public), but private parts
    are disclosed to only one player (``candidatesFor``, ``home``):

    * ``own_only`` (network game, RULES.md 44.3) - only ``viewer`` and only while they
      are still choosing; everyone chooses simultaneously;
    * otherwise (single screen / host-operator) - the player whose turn it is
      (``chooserId`` / active player), behind the "pass the screen" gate on the
      frontend (no gate for one person against bots in local mode, RULES.md 45.3).
      An explicit ``viewer`` takes precedence.
    """
    setup = state.setup
    if setup is None:
        return None
    chooser = game_setup.current_chooser(state)
    pending = game_setup.pending_choosers(state)
    shown = (viewer if viewer in pending else None) if own_only else chooser
    candidates: list[str] = []
    if shown is not None:
        candidates = list(state.players[shown].private.secret_candidates)
    subject = viewer if viewer in state.players else None
    if subject is None and not own_only:
        subject = chooser or state.active_player_id
    if subject not in state.players:
        subject = None
    registry = _registry()
    players = [
        {
            "id": player_id,
            "name": player.display_name or player_id,
            "color": player.color,
            "faction": player.faction,
            "isBot": player.control_type is ControlType.BOT,
            "chosen": player_id in setup.secrets_chosen,
        }
        for player_id in state.seating_order
        if (player := state.players.get(player_id)) is not None
    ]
    ready = [
        player_id
        for player_id in state.seating_order
        if player_id in state.players and player_id in setup.home_ready
    ]
    return {
        "stage": setup.stage.value,
        "speakerId": state.speaker_id,
        "chooserId": chooser,
        "pending": pending,
        "simultaneous": own_only,
        "candidatesFor": shown,
        "players": players,
        "candidates": candidates,
        "home": _home_payload(state, registry, subject) if subject is not None else None,
        "ready": ready,
    }
