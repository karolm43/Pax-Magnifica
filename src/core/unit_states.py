"""The four states of identical units: damaged / galvanized (RULES.md 62.27, 39.3).

A group (zone, player, unit type) is stored as counts: units, damaged, galvanized and how many are
BOTH (``SystemState.galvanized_damaged``). Together they give four groups of interchangeable units
(:class:`States`). Readers go through :func:`read`, which clips the stored numbers (God-Mode may
change unit counts without knowing the rest); :func:`write` stores all three.

The owner decides which of the identical units is destroyed, moved or removed: callers pass
``galvanized`` = how many of the units are galvanized. ``None`` = no choice was made: removing
keeps the galvanized units longest, moving takes them first. Within a group undamaged units go
first (RULES.md 39.3). Leaf module (state only); functions MUTATE the passed system.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.core.game_state import SystemState

_NOT_THERE = "Choose which units are galvanized: that many are not there."
Store = dict[str, dict[str, dict[str, int]]]


@dataclass(frozen=True)
class States:
    """Units of one group by state (also "which of them" = a part of a group)."""

    plain: int = 0
    damaged: int = 0
    galvanized: int = 0  # galvanized and undamaged
    both: int = 0  # galvanized and damaged

    @property
    def total(self) -> int:
        return self.plain + self.damaged + self.galvanized + self.both

    @property
    def all_damaged(self) -> int:
        return self.damaged + self.both

    @property
    def all_galvanized(self) -> int:
        return self.galvanized + self.both

    @property
    def valid(self) -> bool:
        return min(self.plain, self.damaged, self.galvanized, self.both) >= 0

    def __add__(self, other: States) -> States:
        return States(
            self.plain + other.plain, self.damaged + other.damaged,
            self.galvanized + other.galvanized, self.both + other.both,
        )

    def __sub__(self, other: States) -> States:
        return States(
            self.plain - other.plain, self.damaged - other.damaged,
            self.galvanized - other.galvanized, self.both - other.both,
        )


def store_count(store: Store, zone: str, player_id: str, base_type: str, value: int) -> None:
    """Writes one number of a ``{zone: {player: {type: n}}}`` store (zero drops empty entries)."""
    if value > 0:
        store.setdefault(zone, {}).setdefault(player_id, {})[base_type] = value
        return
    by_player = store.get(zone, {})
    by_player.get(player_id, {}).pop(base_type, None)
    if not by_player.get(player_id):
        by_player.pop(player_id, None)
    if not by_player:
        store.pop(zone, None)


def _raw(store: Store, zone: str, player_id: str, base_type: str) -> int:
    return store.get(zone, {}).get(player_id, {}).get(base_type, 0)


def read(system: SystemState | None, zone: str, player_id: str, base_type: str) -> States:
    """The group's units by state (clipped to the units in the zone)."""
    if system is None:
        return States()
    units = system.space_units if zone == "space" else system.planet_units.get(zone, {})
    count = max(0, units.get(player_id, {}).get(base_type, 0))
    damaged = max(0, min(count, _raw(system.damaged_units, zone, player_id, base_type)))
    galvanized = max(0, min(count, _raw(system.galvanized_units, zone, player_id, base_type)))
    overlap = _raw(system.galvanized_damaged, zone, player_id, base_type)
    both = min(damaged, galvanized, max(0, overlap, damaged + galvanized - count))
    return States(count - damaged - galvanized + both, damaged - both, galvanized - both, both)


def write(
    system: SystemState, zone: str, player_id: str, base_type: str, states: States
) -> None:
    """Stores the group's damage and tokens (the unit count itself belongs to ``unit_ops``)."""
    store_count(system.damaged_units, zone, player_id, base_type, states.all_damaged)
    store_count(system.galvanized_units, zone, player_id, base_type, states.all_galvanized)
    store_count(system.galvanized_damaged, zone, player_id, base_type, states.both)


def normalize(system: SystemState, zone: str, player_id: str, base_type: str) -> None:
    """Re-stores the overlap after one number changed, so no stale value can come back later."""
    both = read(system, zone, player_id, base_type).both
    store_count(system.galvanized_damaged, zone, player_id, base_type, both)


def pick(
    states: States,
    count: int,
    galvanized: int | None = None,
    *,
    galvanized_first: bool = False,
    damaged: bool | None = None,
) -> States:
    """Which ``count`` units of the group are meant (at most the whole group).

    ``galvanized`` = the owner's choice (how many of them are galvanized). ``damaged`` = the
    effect names a damaged (``True``) / an undamaged (``False``) unit - those are taken first.

    Raises:
        ValueError: The choice does not fit the group.
    """
    count = max(0, min(count, states.total))
    if galvanized is None and damaged is not None:
        hurt = States(damaged=states.damaged, both=states.both)
        named = hurt if damaged else states - hurt
        first = pick(named, count, galvanized_first=galvanized_first)
        rest = pick(states - named, count - first.total, galvanized_first=galvanized_first)
        return first + rest
    if galvanized is None:
        bare = states.total - states.all_galvanized
        galvanized = (
            min(count, states.all_galvanized) if galvanized_first else max(0, count - bare)
        )
    others = count - galvanized
    if not 0 <= galvanized <= min(count, states.all_galvanized) or (
        others > states.plain + states.damaged
    ):
        raise ValueError(_NOT_THERE)
    plain = min(others, states.plain)
    token = min(galvanized, states.galvanized)
    return States(plain, others - plain, token, galvanized - token)


def split(count: int, galvanized: int | None, part: int) -> int | None:
    """Galvanized units among ``part`` lost from ``count`` chosen units (plain ones first)."""
    return None if galvanized is None else max(0, part - (count - galvanized))


def assign_hits(
    states: States,
    sustain: int,
    destroy: int,
    destroy_damaged: int,
    galvanized: tuple[int | None, int | None, int | None] = (None, None, None),
) -> tuple[States, States]:
    """Hit assignment in one group -> ``(sustained, destroyed)``.

    ``sustain`` undamaged units become damaged first, then ``destroy`` undamaged and
    ``destroy_damaged`` damaged ones (also those just damaged) are destroyed. ``galvanized`` = the
    owner's numbers for the three parts; ``None`` ("Auto") loses galvanized units last.
    ``sustained`` = the units that used it (still undamaged), ``destroyed`` = the destroyed ones.

    Raises:
        ValueError: The choice does not fit the group.
    """
    sustain_g, destroy_g, hurt_g = galvanized
    if destroy_g is None:
        free = states.plain - (0 if sustain_g is None else sustain - sustain_g)
        destroy_g = max(0, destroy - max(0, free))
    if sustain_g is None:
        sustain_g = max(0, sustain - max(0, states.plain - (destroy - destroy_g)))
    if hurt_g is None:
        hurt_g = max(0, destroy_damaged - (states.damaged + sustain - sustain_g))
    sustained = States(plain=sustain - sustain_g, galvanized=sustain_g)
    destroyed = States(destroy - destroy_g, destroy_damaged - hurt_g, destroy_g, hurt_g)
    left = after_sustain(states, sustained) - destroyed
    if not (sustained.valid and destroyed.valid and (states - sustained).valid and left.valid):
        raise ValueError(_NOT_THERE)
    return sustained, destroyed


def participating(states: States, count: int) -> States:
    """``count`` units of the zone that take part in the combat (The Alastor may send only some):
    galvanized and damaged ones are counted first."""
    both = min(count, states.both)
    damaged = min(count - both, states.damaged)
    token = min(count - both - damaged, states.galvanized)
    return States(
        min(count - both - damaged - token, states.plain), damaged, token, both
    )


def overlap(states: States, wanted: States) -> States:
    """The part of ``wanted`` that this group can provide."""
    return States(
        min(states.plain, wanted.plain), min(states.damaged, wanted.damaged),
        min(states.galvanized, wanted.galvanized), min(states.both, wanted.both),
    )


def exact(states: States, *, galvanized: bool, damaged: bool) -> States:
    """One particular unit (Direct Hit: the ship that used SUSTAIN DAMAGE); when no unit is in
    that state any more, one with the same damage state if there is one."""
    one = States(**{
        (("both" if damaged else "galvanized") if galvanized
         else ("damaged" if damaged else "plain")): 1
    })
    return one if (states - one).valid else pick(states, 1, damaged=damaged)


def after_sustain(states: States, sustained: States) -> States:
    """The group once ``sustained`` (undamaged units) became damaged."""
    hurt = States(damaged=sustained.plain, both=sustained.galvanized)
    return states - sustained + hurt
