"""A player's faction is replaced by another one mid-game (RULES.md 62.30) - THE flip point.

The Firmament's Puppets of the Blade: "Purge The Firmament's faction sheet, leaders, planet cards,
and promissory note. Then, gain all of the faction components for The Obsidian." and the
Obsidian's The Blade's Orchestra: "flip your home system, double-sided faction components ...".

Everything here is generic and read from the data of both factions (never ``if faction == ...``):

* leaders of the old faction leave with its faction sheet: ``leaders.leaders_of`` reads the new
  faction, so they are no longer the player's (their old states stay only as history - no
  "hero purged" fact, no hero cinematic); the new ones start in their default state (agent
  unlocked, commander / hero locked - F_firmament puppets-of-the-blade 2: Sharsiss Hollow is gained
  even when Sharsiss was purged);
* the old faction's promissory notes leave the game, the new ones enter its owner's hand;
* the home tile flips to the new faction's home system: planets pair up in data order
  (``home_planets``), units / control / exhausted state / attachments stay (``nexus.flip_tile``,
  F_firmament puppets-of-the-blade 1); the space area is unchanged;
* faction technologies flip in data order (``faction_tech``), keeping the exhausted state;
* the breakthrough, flagship and mech are the new faction's by ``player.faction`` (breakthrough
  state and its trade goods stay - F_firmament x-the-reaping 1);
* a Nekro copy of the old flagship moves to the new one (F_nekro valefar-assimilator-z 7).

Then ``FACTION_IN_PLAY`` fires: the new faction's "When this faction comes into play" abilities
(The Blade's Orchestra) resolve in their hooks. MUTATES ``state``.
"""

from __future__ import annotations

from src.core import nexus, promissory_notes, technology, triggers
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry


def home_position(state: GameState, registry: StaticDataRegistry, player_id: str) -> str | None:
    """Position of the player's home tile (the system showing their faction's home system)."""
    player = state.players[player_id]
    faction = registry.factions.get(player.faction or "")
    if faction is not None and faction.home_system:
        for position, system in sorted(state.systems.items()):
            if system.system_id == faction.home_system:
                return position
    return player.home_position


def become(
    state: GameState, registry: StaticDataRegistry, player_id: str, faction_id: str
) -> None:
    """The player's faction becomes ``faction_id`` (purge the old, gain the new, flip).

    Raises:
        ValueError: Unknown player or faction, or the player already is that faction.
    """
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    old = registry.factions.get(player.faction or "")
    new = registry.factions.get(faction_id)
    if old is None or new is None:
        raise ValueError(f"Unknown faction: {faction_id}")
    if old.id == new.id:
        raise ValueError(f"You already are {new.name}.")
    previous = old.id
    home = home_position(state, registry, player_id)

    for note_id in old.promissory_notes:
        promissory_notes.purge_everywhere(state, note_id)
    if home is not None and new.home_system and home in state.systems:
        planets = dict(zip(old.home_planets, new.home_planets, strict=False))
        nexus.flip_tile(state, home, new.home_system, planets)
    for old_tech, new_tech in zip(old.faction_tech, new.faction_tech, strict=False):
        technology.flip_technology(state, player_id, old_tech, new_tech)

    player.faction = new.id
    for note_id in new.promissory_notes:
        promissory_notes.gain_into_hand(state, player_id, note_id)
    for other in state.players.values():
        if previous in other.assimilated_flagships:
            other.assimilated_flagships = [
                new.id if f == previous else f for f in other.assimilated_flagships
            ]
    triggers.fire(
        state, GameEvent.FACTION_IN_PLAY, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "faction": new.id, "previous": previous,
             "position": home or ""},
    )
