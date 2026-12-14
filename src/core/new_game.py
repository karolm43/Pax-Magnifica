"""New-game factory (core): assemble a ready-to-play game from a seed.

This module owns the "New game" assembly that used to live in the HTTP route
(``api/routers/game.py::post_new_game``): build the map (optionally random), resolve and
seat the players, place home tiles (including the off-board homes of Ghosts of Creuss and
the Crimson Order), deal decks and objectives, draw the speaker and apply the optional
game settings. The result is ``(GameState, HexGrid)`` — pure ``state -> state``, no HTTP.

The route keeps only the wiring: variant resolution, the seed, ``ctx.start_new_save`` and
broadcasting. The bot arena uses the same function, so bots train on the very same games
people play.

Rules sources: map/setup RULES.md 2/2a/2c/17/24, player validation R7-R11 (delegated to
``core/setup_service.resolve_players``), home positions R14.3/R14.4, objectives and decks
R41.1, chess clock R58, reaction windows R54.11-R54.13.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, cast

from src.core import (
    bot_seat,
    chronicle_log,
    game_clock,
    reaction_window,
    rules_hooks,
    strategy_phase,
)
from src.core.faction_setup import (
    OFF_BOARD_HOME,
    apply_setup_to_state,
    off_board_corner,
)
from src.core.game_setup import begin_setup, place_frontier_tokens
from src.core.game_state import GameState
from src.core.hex_grid import Hex, HexGrid
from src.core.home_slots import HOME_SLOT_COLORS_6P, seating_by_seats
from src.core.map_string import (
    HOME_SLOT_SYSTEM_ID,
    build_grid_from_map_string,
    map_seats,
    random_map_string,
    unknown_tiles,
)
from src.core.models import FactionDef
from src.core.player_colors import all_color_aliases, canonical_color
from src.core.registry import StaticDataRegistry
from src.core.setup_service import (
    PlayerSetupInput,
    ResolvedPlayer,
    resolve_players,
)
from src.core.sources import AGENDA_STANDARD
from src.core.variants import (
    OFFICIAL,
    PAX,
    validate_content_set,
    validate_shard_copies,
)

# Default map string (6-player board) used when the request carries no map of its own.
DEFAULT_MAP_STRING = (
    "23 49 77 66 71 39 64 31 35 76 50 37 73 46 34 75 47 65 "
    "0 59 79 0 25 28 0 26 42 0 40 41 0 45 69 0 62 44"
)

# Automatic colour/home-slot assignment order by player order (player 1 -> red/301,
# 2 -> green/304, ...). Source: HOME_SLOT_COLORS_6P. ⚠️ ASSUMPTION: corner colours are a
# display convention, not a TI4 rule (RULES.md 2a).
AUTO_SLOT_ORDER: list[tuple[str, str]] = [
    (position, color) for position, color in sorted(HOME_SLOT_COLORS_6P.items())
]

# Synthetic hexes for the off-board home corners — far from the rings so they never collide
# geometrically with board tiles. Adjacency to the gate goes through a wormhole
# (Delta/Epsilon), not through geometry. See RULES.md 17.
OFF_BOARD_HEX: dict[str, Hex] = {
    "tr": Hex(40, -20, -20),
    "br": Hex(40, 0, -40),
    "bl": Hex(-40, 40, 0),
    "tl": Hex(-40, 20, 20),
}


@dataclass(frozen=True)
class NewGameOptions:
    """Everything ``create_game`` needs from a "New game" request.

    ``players`` follows the ``core/setup_service.PlayerSetupInput`` protocol, so the API
    DTO (``NewGamePlayer``) and the bot's own seat data both fit without ``core`` importing
    ``api``. ``chess_clock`` is ``(total_minutes, increment_seconds)`` or ``None`` for a game
    without a clock (RULES.md 58). ``content_set`` is ``official`` or ``pax-1.0`` — the
    caller builds the matching registry (``core/variants.py``), core does not re-read pax.json.
    """

    players: Sequence[PlayerSetupInput]
    map_string: str | None = None
    random_map: bool = False
    include_center: bool = True
    # Content set of the game (``official`` or ``pax-1.0``) and the PAX relic copy count.
    # ``pax_shard_copies`` is ``None`` for an official game (no PAX-only value in the state).
    content_set: str = "official"
    pax_shard_copies: int | None = None
    # Deprecated legacy fields kept for the arena (T-0079 removes them): a non-empty
    # ``variant_ids`` means the PAX content set, because the eight modules are gone.
    variant_ids: Sequence[str] = ()
    agenda_variant: str = AGENDA_STANDARD
    chess_clock: tuple[int, int] | None = None
    board_edge_ring: int | None = None
    reaction_window_seconds: int | None = None
    quick_reaction_windows: bool | None = None
    reaction_bluff_seconds: float | None = None
    # Seat autonomy (RULES.md 65.9): BOT seats are asked like people. Only BOT seats get it;
    # ``arena`` turns it on by default, a live game reads ``BotConfig.autonomy``.
    bot_autonomy: bool = False
    # Victory-point target (R41.1a): 10 (official, default), 12 (house option) or 14.
    vps_to_win: Literal[10, 12, 14] = 10
    # First speaker (R24): index into the seating order (clockwise from player 1,
    # T-0512); None = random draw.
    speaker_index: int | None = None
    # Per-game undo policy (R44.7): "everyone" (default), "host" (only the host's own seat)
    # or "off" (no player undo; host full-history /undo stays).
    undo_policy: Literal["everyone", "host", "off"] = "everyone"


@dataclass
class _MutablePlayer:
    """Disposable mutable copy of one input player.

    The setup helpers fill in auto factions/colours, so they need writable fields; copying
    keeps the caller's player objects untouched (a request DTO must stay as sent).
    """

    faction_id: str | None
    player_id: str | None
    name: str | None
    color: str | None
    control_type: str
    difficulty: str | None
    personality: str | None
    home_position: str | None
    starting_tech: list[str] | None


def _copy_players(players: Sequence[PlayerSetupInput]) -> list[_MutablePlayer]:
    """Copy the input seats into fresh mutable objects."""
    return [
        _MutablePlayer(
            faction_id=player.faction_id,
            player_id=player.player_id,
            name=player.name,
            color=player.color,
            control_type=player.control_type,
            difficulty=player.difficulty,
            personality=player.personality,
            home_position=player.home_position,
            starting_tech=player.starting_tech,
        )
        for player in players
    ]


def create_game(
    registry: StaticDataRegistry,
    options: NewGameOptions,
    rng: random.Random,
) -> tuple[GameState, HexGrid]:
    """Assemble a complete game from ``options``, drawing randomness from ``rng``.

    This performs what the HTTP route did between variant resolution and
    ``ctx.start_new_save``, in the same order and drawing from ``rng`` in the same order, so
    an existing seed still produces the identical game. It also records the deterministic
    starting chronicle entry that the server's commit adds, so the returned state equals the
    server's new game exactly.

    Args:
        registry: Ready registry with the game's variant modules already overlaid.
        options: Seats, map choice and optional game settings.
        rng: Seeded randomness (random map, factions, difficulties, speaker, decks).

    Returns:
        The starting state and the grid with every home tile placed.

    Raises:
        ValueError: First validation/configuration problem; the message is the same text the
            route used to send as an HTTP 422 detail.
    """
    # Card/asymmetry lookups during setup go through hooks bound to this registry.
    rules_hooks.bind_registry(registry)

    # Per-game settings (R41.1a, R24): validated before any RNG is drawn so an illegal
    # request fails without consuming the setup sequence.
    if options.vps_to_win not in (10, 12, 14):
        raise ValueError(
            f"Invalid vps_to_win {options.vps_to_win!r}. Allowed values: 10, 12, 14."
        )
    if options.speaker_index is not None and not (
        0 <= options.speaker_index < len(options.players)
    ):
        raise ValueError(
            f"speaker_index {options.speaker_index} is out of range for "
            f"{len(options.players)} players."
        )
    if options.undo_policy not in ("everyone", "host", "off"):
        raise ValueError(
            f"Invalid undo_policy {options.undo_policy!r}. "
            "Allowed values: everyone, host, off."
        )

    players = _copy_players(options.players)
    map_string = options.map_string or DEFAULT_MAP_STRING
    if options.random_map:
        map_string = random_map_string(registry, rng)
    grid = build_grid_from_map_string(
        map_string, registry, include_center=options.include_center
    )
    if not grid.positions:
        raise ValueError(
            "The map string produced no known system (check IDs and sources)."
        )
    reject_unknown_tiles(map_string, registry)

    # Ready map with homes (e.g. from a Milty draft): a player without an explicit faction
    # seated on a home tile gets that faction ("Auto", RULES.md 2a); unseated homes go back
    # to empty slots further below.
    seat_factions = {
        seat.position: seat.faction_id
        for seat in map_seats(map_string, registry)
        if seat.faction_id is not None
    }
    default_factions_from_seats(players, seat_factions)

    # All player validation/normalisation is delegated to core (R11.1-R11.6, R8.5).
    canonicalize_colors(players)
    resolved_players = resolve_players(
        players,
        registry,
        available_colors=available_colors(),
        max_players=len(AUTO_SLOT_ORDER),
        valid_difficulties=registry.valid_difficulties(),
        valid_personalities=registry.valid_personalities(),
        rng=rng,
    )

    place_locked_mallice(grid, registry)

    new_state = GameState()
    new_state.vps_to_win = options.vps_to_win
    new_state.undo_policy = options.undo_policy
    # Legacy arena callers pass module ids; the only non-official set left is PAX.
    content_set = validate_content_set(
        PAX if options.variant_ids else (options.content_set or OFFICIAL)
    )
    # PAX-only values: the copy count comes from pax.json and an official game stores None.
    copies = validate_shard_copies(options.pax_shard_copies) if content_set == PAX else None
    new_state.decks.content_set = cast(
        "Literal['official', 'pax-1.0']", content_set
    )
    new_state.decks.pax_shard_copies = copies
    seating: list[str] = []  # seat order at the table (RULES.md 24)
    taken_corners: set[str] = set()  # off-board corners used by Ghost/Crimson
    taken_homes: set[str] = set()  # occupied home positions (R14.4)
    for index, resolved in enumerate(resolved_players):
        faction = registry.factions[resolved.faction_id]
        # home_position optional (R14.3): given -> validated against the map (R14.4),
        # omitted -> auto from the slot by player order (AUTO_SLOT_ORDER).
        slot_position = AUTO_SLOT_ORDER[index][0]
        home_position = resolved.home_position or slot_position
        validate_home_position(grid, home_position, resolved.player_id, taken_homes)
        taken_homes.add(home_position)
        seating.append(resolved.player_id)
        # Place home tiles (off-board for Ghost/Crimson) and pick the fleet position.
        unit_position, unit_system_id = setup_home_tiles(
            grid, faction, home_position, registry, taken_corners
        )
        new_state = apply_resolved_player(
            new_state,
            resolved,
            faction,
            home_position=home_position,
            unit_position=unit_position,
            unit_system_id=unit_system_id,
        )
    for position in set(seat_factions) - taken_homes:
        place_tile_on_slot(grid, HOME_SLOT_SYSTEM_ID, position, registry)
    grid.build_edges()
    # Seat autonomy (RULES.md 65.9) belongs to BOT seats only; a person is never "autonomous".
    bot_seat.apply_autonomy(new_state, options.bot_autonomy)

    # Seat order + speaker (RULES.md 24): the order follows the seats clockwise, the first
    # player keeps the turn order. A new game starts in the strategy phase, so the active
    # player is the first picker (the speaker).
    new_state.seating_order = seating_by_seats(
        seating,
        {pid: p.home_position for pid, p in new_state.players.items() if p.home_position},
    )
    # A random player gains the speaker token during setup (R_speaker/rules-reference/5).
    # The draw uses the setup RNG, so a seeded game keeps the same speaker on replay.
    # A host-fixed ``speaker_index`` (R24 house option) names a position in the
    # SEATING order (T-0512: clockwise from player 1, not request order — the
    # two differ when home positions are given out of order) instead and does
    # not consume the draw; ``None`` keeps the seeded draw unchanged.
    speaker_id: str | None
    if options.speaker_index is not None:
        speaker_id = new_state.seating_order[options.speaker_index]
    else:
        speaker_id = strategy_phase.draw_speaker(new_state.seating_order, rng)
    strategy_phase.set_speaker(new_state, speaker_id)
    new_state.active_player_id = strategy_phase.next_strategy_picker(new_state)
    # Objectives and decks (RULES.md 41.1): 5+5 public objectives, two stage I revealed, one
    # secret objective per player, shuffled action deck. Players, speaker and the Custodians
    # token finish setup in the UI (``/setup/*``); strategy cards stay locked until then
    # (RULES.md 45).
    new_state = begin_setup(new_state, registry, rng)
    # Frontier tokens on systems without planets (including Creuss Gate / The Sorrow).
    new_state = place_frontier_tokens(new_state, grid, registry)
    if options.chess_clock is not None:
        # Chess clock (RULES.md 58): starts on commit, when a holder appears.
        total_minutes, increment_seconds = options.chess_clock
        new_state = game_clock.configure(
            new_state,
            initial_ms=total_minutes * 60_000,
            increment_ms=increment_seconds * 1000,
        )
    if options.board_edge_ring is not None:
        # Seven-/eight-player alternate setups: designated board edge (RULES.md 2).
        new_state = new_state.model_copy(
            update={"board_edge_ring": options.board_edge_ring}
        )
    if options.reaction_window_seconds is not None:
        # Fixed reaction-window length set by the host (RULES.md 54.11).
        new_state = reaction_window.configure(new_state, options.reaction_window_seconds)
    if options.quick_reaction_windows is not None:
        # Quick windows with bluff auto-pass (RULES.md 54.13).
        new_state = reaction_window.configure_quick(
            new_state, options.quick_reaction_windows
        )
    if options.reaction_bluff_seconds is not None:
        new_state = reaction_window.configure_jitter(
            new_state, options.reaction_bluff_seconds
        )
    # The server commits the new game through ``step_settle``, which records the starting
    # speaker in the chronicle (``chronicle_log.record_step``); do it here too so the factory
    # returns the very state a game actually starts with (same snapshot as ``POST /game/new``).
    chronicle_log.record_step(new_state, new_state, "game:new")
    return new_state, grid


def reject_unknown_tiles(map_string: str, registry: StaticDataRegistry) -> None:
    """Unknown tiles in the map string -> ``ValueError`` (instead of silent map holes)."""
    unknown = unknown_tiles(map_string, registry)
    if unknown:
        raise ValueError(
            f"Unknown tiles in the map string: {', '.join(unknown)} "
            "(not in the enabled sources)."
        )


def default_factions_from_seats(
    players: Sequence[PlayerSetupInput], seat_factions: dict[str, str]
) -> None:
    """A player without a faction on a home tile takes that home's faction (Auto).

    The player's seat is the explicit ``home_position`` or the auto slot by order. A faction
    explicitly chosen by anyone is never assigned twice.
    """
    taken = {p.faction_id for p in players if p.faction_id}
    for index, player in enumerate(players):
        if player.faction_id or index >= len(AUTO_SLOT_ORDER):
            continue
        position = player.home_position or AUTO_SLOT_ORDER[index][0]
        faction_id = seat_factions.get(position)
        if faction_id and faction_id not in taken:
            player.faction_id = faction_id
            taken.add(faction_id)


def place_tile_on_slot(
    grid: HexGrid, system_id: str, position: str, registry: StaticDataRegistry
) -> None:
    """Place tile ``system_id`` on a slot position (keeping the slot's coordinates)."""
    sys_def = registry.systems.get(system_id)
    grid.place_system(
        position=position,
        system_id=system_id,
        wormholes=list(sys_def.wormholes) if sys_def else None,
        anomalies=set(sys_def.anomalies) if sys_def else None,
        hex_override=Hex(*grid.coordinates(position)),
    )


def place_off_board_home(
    grid: HexGrid, system_id: str, corner: str, registry: StaticDataRegistry
) -> None:
    """Place the real off-board home (``tr``/``br``/``bl`` corner) with a synthetic hex."""
    sys_def = registry.systems.get(system_id)
    grid.place_system(
        position=corner,
        system_id=system_id,
        wormholes=list(sys_def.wormholes) if sys_def else None,
        anomalies=set(sys_def.anomalies) if sys_def else None,
        hex_override=OFF_BOARD_HEX.get(corner, Hex(40, -20, -20)),
    )


def place_locked_mallice(grid: HexGrid, registry: StaticDataRegistry) -> None:
    """Place Wormhole Nexus inactive side (82a, gamma only) beside the map.

    The tile lies outside the rings in the ``tl`` corner (as in AsyncTI4). Skipped when the
    corner is already occupied or the tile is not loaded (disabled source).
    """
    if "tl" in grid.positions or "82a" not in registry.systems:
        return
    place_off_board_home(grid, "82a", "tl", registry)


def setup_home_tiles(
    grid: HexGrid,
    faction: FactionDef,
    home_position: str,
    registry: StaticDataRegistry,
    taken_corners: set[str],
) -> tuple[str, str]:
    """Place the faction's home tile(s) and return ``(unit_position, unit_system_id)``.

    Normal faction: the real home tile on the slot -> units there.
    Ghost/Crimson (RULES.md 17): the gate on the slot + the real home off-board -> units
    off-board.
    """
    if not faction.home_system or home_position not in grid.positions:
        return home_position, faction.home_system or ""

    real_home = OFF_BOARD_HOME.get(faction.id)
    if real_home is None:
        # Regular faction: the real home tile on the slot.
        place_tile_on_slot(grid, faction.home_system, home_position, registry)
        return home_position, faction.home_system

    # Off-board: the gate on the slot, the home in a corner.
    place_tile_on_slot(grid, faction.home_system, home_position, registry)
    corner = off_board_corner(home_position, taken_corners)
    taken_corners.add(corner)
    place_off_board_home(grid, real_home, corner, registry)
    return corner, real_home


def available_colors() -> list[str]:
    """Allowed player colours (R7.7) — every AsyncTI4 colour.

    The home-corner colours (``AUTO_SLOT_ORDER``) come first so auto-assignment yields the
    same colours as before; the rest of the palette (solid / split / gradient) from
    ``assets/data/colors`` follows. Everything is a canonical alias, because that is how the
    unit sprites are named (``units/lgy_gf.png``). Injected into ``resolve_players`` instead
    of hard-coding the list in core.
    """
    ordered = [canonical_color(color) for _position, color in AUTO_SLOT_ORDER]
    ordered.extend(alias for alias in all_color_aliases() if alias not in ordered)
    return ordered


def canonicalize_colors(players: Sequence[PlayerSetupInput]) -> None:
    """Rewrite explicit colours to canonical aliases (``white`` -> ``lgy``).

    Then ``white`` and ``lgy`` are the same colour for duplicate detection. An unknown
    colour is left as-is and rejected by validation.
    """
    for player in players:
        if player.color is not None:
            player.color = canonical_color(player.color)


def validate_home_position(
    grid: HexGrid, home_position: str, player_id: str, taken: set[str]
) -> None:
    """Validate a home position against the map (R14.4).

    The position must EXIST on the map (otherwise the fleet does not render — Bug 8) and
    must not already be ASSIGNED to another player. A violation raises ``ValueError`` with a
    message naming the player; the setup state stays unchanged.
    """
    if home_position not in grid.positions:
        raise ValueError(
            f"Home position {home_position!r} of player {player_id!r} does not "
            f"exist on this map. Provide a home_position matching the map_string."
        )
    if home_position in taken:
        raise ValueError(
            f"Home position {home_position!r} of player {player_id!r} is already "
            f"przypisana innemu graczowi."
        )


def apply_resolved_player(
    state: GameState,
    resolved: ResolvedPlayer,
    faction: FactionDef,
    *,
    home_position: str,
    unit_position: str,
    unit_system_id: str,
) -> GameState:
    """Apply one ``ResolvedPlayer`` to the state and set the new ``PlayerState`` fields.

    Calls ``apply_setup_to_state`` (fleet, planet control, technologies), then fills the
    setup fields of the player model: ``display_name``, ``control_type``, ``difficulty``
    (R11.1/R11.2). Validation already happened in ``resolve_players``, so no checks here.
    """
    new_state = apply_setup_to_state(
        state,
        player_id=resolved.player_id,
        color=resolved.color,
        faction=faction,
        home_position=home_position,
        chosen_tech=resolved.starting_tech,
        unit_position=unit_position,
        unit_system_id=unit_system_id,
    )
    player = new_state.players[resolved.player_id]
    player.display_name = resolved.display_name
    player.control_type = resolved.control_type
    player.difficulty = resolved.difficulty
    player.personality = resolved.personality
    return new_state
